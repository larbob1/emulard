#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare and optionally compile a pinned, separate runtime checkout."""
import argparse
import os
import re
from pathlib import Path
import subprocess
import sys

UPSTREAM = "https://github.com/fxceless/victory-fork.git"
REVISION = "2119b0e44c53aa9648307b0c5c73590290305b1f"
FXCELESS_REFRESH = "d510ee4a9b635bcc345207a73ccb4c4fceb8228c"
PAIRED_WAVE_REFRESH = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
PATCHER = Path(__file__).resolve().with_name("apply_memory_patch.py")

def run(args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)

def apply_patch(path, target):
    # Windows can check out patch files as CRLF, while upstream enforces LF.
    # Normalize line endings only; retain exact context validation.
    print(f"Applying patch: {path.name}", flush=True)
    payload = path.read_bytes().replace(b"\r\n", b"\n")
    subprocess.run(["git", "apply", "--check", "-"], cwd=target, input=payload, check=True)
    subprocess.run(["git", "apply", "-"], cwd=target, input=payload, check=True)

def build_binaries(target):
    run(["cargo", "build", "--locked", "--release", "-p", "victory"], target)
    run(["cargo", "build", "--locked", "--profile", "diag", "-p", "victory", "--features", "diagnostics"], target)

def test_result_counts(output):
    return [(int(passed), int(failed)) for passed, failed in
            re.findall(r"test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed;", output)]

def test_suite(target, package, suite, *, env=None, diagnostics=False):
    command = ["cargo", "test", "--locked", "-p", package, "--lib"]
    if diagnostics:
        command.extend(["--features", "diagnostics"])
    command.append(suite)
    print(f"Running runtime test: {package} {suite}", flush=True)
    switches = ("VICTORY_MAP_SKIP_SAME", "VICTORY_MAP_DIFF", "VICTORY_MAP_RUNS",
                "VICTORY_BACK_AVX2", "VICTORY_BACK_SPARSE_MERGE", "VICTORY_MAP_DIFF_RUNS", "VICTORY_TEXTURE_VIEW_ESTIMATE", "VICTORY_MAP_ALIAS_DIRECT")
    if env is not None:
        values = " ".join(f"{key}={env[key]}" for key in switches if env.get(key) in ("0", "1"))
        print("Runtime test switches: " + values, flush=True)
    result = subprocess.run(command, cwd=target, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    # Keep the compiler output available to local callers. CI filters this
    # output and never republishes source or title data.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    print(result.stdout, end="", flush=True)
    result.check_returncode()
    counts = test_result_counts(result.stdout)
    if not counts or sum(passed for passed, _ in counts) == 0 or any(failed for _, failed in counts):
        print(f"Runtime test matched no passing tests: {package} {suite}", flush=True)
        raise subprocess.CalledProcessError(1, command)

def validate_paired(target, *, keep_going=False):
    failures = []

    def attempt(label, action):
        try:
            action()
            print(f"Runtime validation passed: {label}", flush=True)
        except subprocess.CalledProcessError:
            if not keep_going:
                raise
            failures.append(label)
            print(f"Runtime validation failed: {label}", flush=True)

    def suite(package, name, *, env=None, diagnostics=False):
        attempt(f"{package} {name}", lambda: test_suite(target, package, name, env=env, diagnostics=diagnostics))
    for mode in ("0", "1"):
        env = dict(os.environ, VICTORY_MAP_SKIP_SAME=mode, VICTORY_MAP_RUNS="0", VICTORY_MAP_DIFF="0")
        suite("victory-hle", "physical_pages_map_alias_and_unmap", env=env)
    for runs in ("0", "1"):
        env = dict(os.environ, VICTORY_MAP_SKIP_SAME="0", VICTORY_MAP_DIFF="1", VICTORY_MAP_RUNS=runs)
        suite("victory-hle", "physical_pages_map_alias_and_unmap", env=env)
        suite("victory-hle", "a_read_in_place_never_meets_the_gap_of_a_remapping", env=env)
    for mode in ("0", "1"):
        env = dict(os.environ, VICTORY_MAP_SKIP_SAME=mode, VICTORY_MAP_DIFF=mode, VICTORY_MAP_RUNS=mode)
        suite("victory-hle", "tile_replay_checks", env=env)
    suite("victory-hle", "perf6_worker_tests")
    suite("victory-gpu", "mapping_tests")
    suite("victory-gpu", "perf_hotpath_coverage_tests")
    env = dict(os.environ, VICTORY_MAP_SKIP_SAME="0", VICTORY_MAP_DIFF="1", VICTORY_MAP_RUNS="0", VICTORY_MAP_DIFF_RUNS="1")
    suite("victory-hle", "physical_pages_map_alias_and_unmap", env=env)
    suite("victory-hle", "tile_replay_checks", env=env)
    env = dict(os.environ, VICTORY_MAP_SKIP_SAME="0", VICTORY_MAP_DIFF="1", VICTORY_MAP_RUNS="1", VICTORY_MAP_DIFF_RUNS="1", VICTORY_MAP_ALIAS_DIRECT="1")
    suite("victory-hle", "physical_pages_map_alias_and_unmap", env=env)
    suite("victory-hle", "a_read_in_place_never_meets_the_gap_of_a_remapping", env=env)
    suite("victory-hle", "tile_replay_checks", env=env)
    suite("victory-gpu", "perf4_tests")
    for enabled in ("0", "1"):
        env = dict(os.environ, VICTORY_BACK_AVX2=enabled, VICTORY_BACK_SPARSE_MERGE=enabled)
        for name in ("difference_tests", "merge_tests"):
            suite("victory-gpu", name, env=env)
    for name in ("perf5_queue_tests", "draws_promote_early_pipelines_without_claiming_them_twice", "names_change_with_what_goes_into_the_pipeline", "translations_come_back_from_the_cache"):
        suite("victory-gpu", name)
    suite("victory-shader", "wave64_tests")
    suite("victory-gpu", "compositor", diagnostics=True)
    attempt("release build", lambda: run(["cargo", "build", "--locked", "--release", "-p", "victory"], target))
    attempt("diagnostics build", lambda: run(["cargo", "build", "--locked", "--profile", "diag", "-p", "victory", "--features", "diagnostics"], target))
    if failures:
        print(f"Runtime validation failed groups: {len(failures)}", flush=True)
        raise subprocess.CalledProcessError(1, ["paired-wave validation"])

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("checkout", type=Path, help="new directory outside this repository")
    ap.add_argument("--build", action="store_true", help="compile using the Windows toolchain")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--lighting-memory", action="store_true", help="apply the experimental shader page-boundary candidate")
    mode.add_argument("--fxceless-refresh", action="store_true", help="use the newer fxceless renderer with the integer blend and Wine memory fixes")
    mode.add_argument("--paired-wave-refresh", action="store_true", help="use the paired-wave shader translator from fxceless PR #854")
    ns = ap.parse_args()
    target = ns.checkout.resolve()
    own = PATCHER.parent.parent
    if target.exists() or target == own or own in target.parents:
        ap.error("Select a new directory outside this repository.")
    if ns.build and os.name != "nt":
        ap.error("The reviewed runtime currently requires a Windows build host.")
    try:
        run(["git", "clone", "--no-checkout", "--config", "core.autocrlf=false", UPSTREAM, str(target)])
        run(["git", "remote", "set-url", "--push", "origin", "DISABLED"], target)
        if ns.paired_wave_refresh:
            run(["git", "fetch", "--no-tags", "origin", PAIRED_WAVE_REFRESH], target)
            run(["git", "checkout", "--detach", PAIRED_WAVE_REFRESH], target)
            for patch in (
                "belobug-integer-blend-fxceless.patch",
                "wine-disk-backed-memory.patch",
                "paired-wave-presentx.patch",
                "paired-wave-accc.patch",
                "paired-wave-loop-latches.patch",
                "paired-wave-map-runs.patch",
                "paired-wave-placed-uav.patch",
                "paired-wave-present-capture.patch",
                "paired-wave-graphics-priority.patch",
                "paired-wave-dropped-scene-draws.patch",
                "paired-wave-native-upscaler.patch",
                "paired-wave-remap-timing.patch",
                "paired-wave-wine-placeholder-reuse.patch",
            ):
                apply_patch(own / "patches" / patch, target)
            run([sys.executable, str(PATCHER.with_name("apply_pipeline_stack_patch.py")), str(target), "--apply"])
            apply_patch(own / "patches" / "paired-wave-worker-tracing.patch", target)
            for script in (
                "apply_mapping_fastpath.py",
                "apply_mapping_diff.py",
                "apply_texture_snapshot.py",
                "apply_gpu_copy_perf.py",
                "apply_pipeline_perf.py",
                "apply_disk_worker_perf.py",
                "apply_paired_tile_replay.py",
                "apply_checked_unmap.py",
                "apply_mapping_preflight.py",
                "apply_mapping_hotpath.py",
                "apply_alias_direct_run.py",
            ):
                run([sys.executable, str(PATCHER.with_name(script)), str(target)])
            run(["git", "diff", "--check"], target)
            if ns.build:
                validate_paired(target)
            else:
                print("Patched source prepared; compilation not attempted.")
            return 0
        revision = FXCELESS_REFRESH if ns.fxceless_refresh else REVISION
        run(["git", "checkout", "--detach", revision], target)
        if ns.fxceless_refresh:
            for patch in (
                "belobug-integer-blend-fxceless.patch",
                "wine-disk-backed-memory.patch",
                "reuse-page-placeholder.patch",
                "streaming-page-aliases.patch",
                "tile-mapping-replay.patch",
                "texture-table-check.patch",
                "render-target-bind-cache.patch",
                "wave-wide-digest-selection.patch",
                "belobug-wave32-tiled-shadows.patch",
                "texture-view-coverage.patch",
                "reuse-vacant-page-placeholders.patch",
            ):
                apply_patch(own / "patches" / patch, target)
            run(["git", "diff", "--check"], target)
            if ns.build:
                run(["cargo", "test", "--locked", "-p", "victory-hle", "tile_replay_checks"], target)
                run(["cargo", "test", "--locked", "-p", "victory-hle", "vacant_pages_can_be_remapped_after_coalescing"], target)
                build_binaries(target)
            else:
                print("Patched source prepared; compilation not attempted.")
            return 0
        run([sys.executable, str(PATCHER), str(target), "--apply", "--scratch-budget", "--write-index"])
        run([sys.executable, str(PATCHER.with_name("apply_query_patch.py")), str(target), "--apply"])
        if ns.lighting_memory:
            run([sys.executable, str(PATCHER.with_name("apply_lighting_patch.py")), str(target), "--apply"])
            run([sys.executable, str(PATCHER.with_name("apply_fault_bitmap.py")), str(target), "--apply"])
        else:
            run([sys.executable, str(PATCHER.with_name("apply_lighting_patch.py")), str(target), "--apply", "--scalar-only"])
        for script in (
            "apply_wave_patch.py",
            "apply_builder_patch.py",
            "apply_pipeline_stack_patch.py",
        ):
            run([sys.executable, str(PATCHER.with_name(script)), str(target), "--apply"])
        dot = [sys.executable, str(PATCHER.with_name("apply_dot_patch.py")), str(target), "--apply"]
        if ns.lighting_memory:
            dot.append("--lighting-memory")
        run(dot, target)
        heap = [sys.executable, str(PATCHER.with_name("apply_heap_patch.py")), str(target), "--apply"]
        if ns.lighting_memory:
            heap.append("--lighting-memory")
        run(heap, target)
        for script in (
            "apply_relative_patch.py",
            "apply_iterative_bool_patch.py",
        ):
            run([sys.executable, str(PATCHER.with_name(script)), str(target), "--apply"])
        apply_patch(own / "patches" / "predicate-iterative.patch", target)
        run([sys.executable, str(PATCHER.with_name("apply_divergent_wave_retry_patch.py")), str(target), "--apply"])
        for patch in (
            "presentx-multiplane.patch",
            "array-lod.patch",
            "signature-interpolation.patch",
            "indexed-buffer-descriptors.patch",
        ):
            apply_patch(own / "patches" / patch, target)
        # Belobug 8629211 and fxceless 8dd30ab, adapted to the pinned runtime.
        for patch in (
            "belobug-integer-blend.patch",
            "fxceless-shared-exponent-target.patch",
            "wine-disk-backed-memory.patch",
            "wine-reuse-page-placeholders.patch",
            "belobug-wave32-tiled-shadows.patch",
            "pipeline-isolation.patch",
            "pipeline-worker-tracing.patch",
        ):
            apply_patch(own / "patches" / patch, target)
        run(["git", "diff", "--check"], target)
        if ns.build:
            if ns.lighting_memory:
                for package, suite in (
                    ("victory-gpu", "fault_bitmap_tests"),
                    ("victory-gpu", "fault_recovery_batch_tests"),
                    ("victory-gpu", "mapping_retry_tests"),
                    ("victory-gpu", "scoped_fault_bitmap_tests"),
                ):
                    run(["cargo", "test", "--locked", "-p", package, suite], target)
            for package, suite in (
                ("victory-gpu", "raw_copy_progress_tests"),
                ("victory-gpu", "directory_range_tests"),
                ("victory-gpu", "query_range_tests"),
                ("victory-gpu", "scratch_limit_tests"),
                ("victory-gpu", "write_index_tests"),
                ("victory-shader", "wave_retry_policy_tests"),
                ("victory-gpu", "wave_cache_key_tests"),
                ("victory-shader", "raw_scalar_base_global_access_lowers"),
                ("victory-shader", "packed_byte_dot_lowering"),
                ("victory-shader", "signed_mad_result_lowering"),
                ("victory-shader", "accumulating_byte_dot_lowering"),
                ("victory-shader", "accumulating_dot_reads_its_destination_as_an_operand"),
                ("victory-shader", "a_descriptor_of_numbers_is_title_memory_read_through_the_directory"),
                ("victory-shader", "packed_half_dot_lowering"),
                ("victory-shader", "local_relative_index_bounds_are_conservative"),
                ("victory-shader", "raw_compare_exchange_lowering"),
                ("victory-shader", "positive_mask_tests"),
                ("victory-shader", "wave_tail_tests"),
                ("victory-shader", "unpaired_host_wave_lowers_without_partner"),
                ("victory-shader", "split_wave_backward_permute_lowers"),
                ("victory-gpu", "snapshot_reservation_tests"),
                ("victory-gpu", "idle_snapshot_pool_tests"),
                ("victory-gpu", "snapshot_coverage_tests"),
                ("victory-gpu", "worker_limit_tests"),
                ("victory-gpu", "startup_worker_tests"),
                ("victory-gpu", "texture_budget_tests"),
                ("victory-gpu", "integer_blend_tests"),
            ):
                run(["cargo", "test", "--locked", "-p", package, suite], target)
            build_binaries(target)
        else:
            print("Patched source prepared; compilation not attempted.")
    except (OSError, subprocess.CalledProcessError) as exc:
        print("Preparation/build failed; inspect the local checkout and command output.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
