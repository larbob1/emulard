# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated actual storage scheduler status order gate."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
BUILDER = "31bc201ad006b304542e8b03405c1a9090d76804"

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def git(path, *args):
    return subprocess.check_output(["git", *args], cwd=path)

def build(target, output, release, package_id, source_path):
    args = ["cargo", "test", "--locked", "-p", "victory-hle", "--lib", "--features",
            "diagnostics", "--no-run", "--message-format=json", "--target",
            "x86_64-pc-windows-msvc", "--target-dir", str(output)]
    if release:
        args.append("--release")
    print("cargo_args=" + json.dumps(args), flush=True)
    try:
        r = subprocess.run(args, cwd=target, capture_output=True, text=True,
                           errors="replace", timeout=2400, env=clean_env())
    except subprocess.TimeoutExpired as exc:
        for label, stream in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            print(label + " (partial compile):", flush=True)
            if stream:
                print(stream.decode("utf-8", errors="replace") if isinstance(stream, bytes) else stream, flush=True)
        raise
    if r.returncode:
        print((r.stdout + "\n" + r.stderr)[-20000:], flush=True)
        raise ValueError("test compile failed")
    artifacts = []
    for line in r.stdout.splitlines():
        obj = json.loads(line)
        if (obj.get("reason") == "compiler-artifact" and obj.get("executable")
                and obj.get("package_id") == package_id
                and obj.get("target", {}).get("name") == "victory_hle"
                and Path(obj.get("target", {}).get("src_path", "")).resolve() == source_path
                and obj.get("profile", {}).get("test") is True):
            t = obj["target"]
            p = obj["profile"]
            features = obj.get("features", [])
            if ("lib" not in t.get("kind", []) or "diagnostics" not in features
                    or p.get("opt_level") != ("3" if release else "0")):
                raise ValueError("unexpected actual HLE artifact profile/features/kind")
            print("hle_artifact=" + json.dumps({"features": sorted(features),
                  "profile": p, "kind": t["kind"], "name": t["name"]},
                  sort_keys=True), flush=True)
            artifacts.append(Path(obj["executable"]).resolve())
    if len(artifacts) != 1 or not artifacts[0].is_file() or not artifacts[0].is_relative_to(output.resolve()):
        raise ValueError(f"unexpected test executables: {artifacts}")
    return artifacts[0]

REVIEWED = "9c6b094daca58e3004ef3791badc467d2bb68f91"
PINS = {
    "tools/prepare_storage_status_order_native.py": "ae25d229bd84cafb863d132ddd369e1ab737d023",
    "probes/storage_status_order_native.rs": "169eb272c6b34150dfbbea345a6f21583ca0ec36",
    "docs/storage-status-order-native.md": "2af3522b8fd41a0ad61db35f284d788679e98f91",
    "tools/build_runtime.py": BUILDER,
}
POST = {"crates/victory-hle/src/modules/dstorage.rs": "80c3a6bf8d9424ca756a276aa9edd943f147f6c3"}
MANIFESTS = {
    "crates/victory-hle/Cargo.toml": "a2fa943c5095cfd8256ee3e9a7c5d2a51cde6ac7",
    "Cargo.toml": "4e21b692d66103d990003164b6f1e4f700bc4086",
    "Cargo.lock": "29bab8c72233fbd9552e646c79316bc9439df0d7",
    "rust-toolchain.toml": "080921b01e3424fe578ea90aaea25d16c70af919",
    ".cargo/config.toml": "9741f113e7d9232f8ce681fe876bc3f6105d81ad",
}
CASES = ("B0", "B1", "B2")
NAMES = (
    "modules::dstorage::tests::storage_status_order_b0",
    "modules::dstorage::tests::storage_status_order_b1",
    "modules::dstorage::tests::storage_status_order_b2",
)
RECEIPTS = (
    "storage_status_order mode=0 phases=6 markers=1 page_result=00000000 ordinary_result=00000000 after_page_m0=00000000 m0=00000000 m1=8000000a expected_m0=00000000 expected_m1=8000000a lanes=0 staged=0 released=0",
    "storage_status_order mode=1 phases=6 markers=1 page_result=8007000d ordinary_result=80070026 after_page_m0=80070026 m0=80070026 m1=8000000a expected_m0=8007000d expected_m1=8000000a lanes=0 staged=0 released=0",
    "storage_status_order mode=2 phases=6 markers=2 page_result=00000000 ordinary_result=80070026 after_page_m0=8000000a m0=80070026 m1=00000000 expected_m0=00000000 expected_m1=80070026 lanes=0 staged=0 released=0",
)

# Derived from all four exact #147 native discovery receipts (job 140868870330),
# replacing the two isolated lifetime cases with the three #149 cases.
# This is an expectation, not a claim that #174 has run.
EXPECTED_FULL = frozenset("""modules::apu::tests::decodes_opus_as_the_title_drives_it: test
modules::audio::tests::full_message_queues_count_drops: test
modules::audio::tests::heap_maps_every_byte_of_a_block: test
modules::audio::tests::heap_reuses_freed_addresses: test
modules::audio::tests::startup_as_fmod_does_it: test
modules::audio::tests::xma_contexts_decode_into_their_output_rings: test
modules::d3d12x::tests::the_interface_id_import_is_bound_to_data: test
modules::display::tests::sdr_and_display_deferrals: test
modules::dsp::tests::convolution_stream_as_the_title_drives_it: test
modules::dstorage::perf6_worker_tests::cap_does_not_expand_or_disable_workers: test
modules::dstorage::tests::a_closed_queue_completes_nothing: test
modules::dstorage::tests::a_page_list_the_title_changes_before_its_submit: test
modules::dstorage::tests::a_queue_that_submits_itself_holds_reads_into_pages: test
modules::dstorage::tests::a_status_waits_for_every_earlier_read: test
modules::dstorage::tests::bcpack_requests_unpack_into_the_destination: test
modules::dstorage::tests::half_a_queue_submits_itself: test
modules::dstorage::tests::memory_sources_inflate_too: test
modules::dstorage::tests::physical_page_destinations: test
modules::dstorage::tests::priorities_share_by_bytes_about_tenfold: test
modules::dstorage::tests::raw_and_zlib_reads_from_a_file: test
modules::dstorage::tests::request_layout_is_the_titles: test
modules::dstorage::tests::staging_bounds_compressed_bytes_in_flight: test
modules::dstorage::tests::statuses_complete_in_order_with_the_first_failure: test
modules::dstorage::tests::storage_status_order_b0: test
modules::dstorage::tests::storage_status_order_b1: test
modules::dstorage::tests::storage_status_order_b2: test
modules::dstorage::tests::zlib_inflate_handles_short_exact_empty_and_bad_streams: test
modules::dstorage::tests::zlib_into_pages_in_place_and_across_allocations: test
modules::dstorage::tests::zlib_then_bcpack: test
modules::files::tests::fread_reads_beside_in_chunks: test
modules::files::tests::kernel_reads_reach_the_buffer: test
modules::files::tests::long_title_paths_work_on_the_host: test
modules::files::tests::narrow_paths_are_rewritten_once: test
modules::files::tests::rewrites_only_paths_on_mounted_drives: test
modules::files::tests::title_file_calls_land_in_the_host_folder: test
modules::gameinput::host::host_pads_convert_to_console_pads: test
modules::gameinput::tests::async_enumeration_waits_for_the_poll_and_unregistering_stops_callbacks: test
modules::gameinput::tests::devices_are_found_by_id_and_rumble_reaches_the_host: test
modules::gameinput::tests::keys_feed_the_keyboard_and_the_stand_in_pad: test
modules::gameinput::tests::ordinal_one_resolves_to_create: test
modules::gameinput::tests::pads_connect_report_and_disconnect: test
modules::gameinput::tests::unregistering_waits_for_a_running_callback: test
modules::kernel::tests::host_lookups_by_name_get_our_overrides: test
modules::kernel::tests::title_dlls_and_pseudo_modules_are_found_by_name: test
modules::kernel::tests::title_images_report_their_original_path: test
modules::lifecycle::tests::hooked_windows_still_reach_the_title_procedure: test
modules::lifecycle::tests::oversized_windows_shrink_to_the_screen: test
modules::lifecycle::tests::registrations_come_and_go: test
modules::lifecycle::tests::the_keyboard_menu_never_reaches_the_title: test
modules::media::tests::interface_ids_are_the_resolvers: test
modules::media::tests::only_local_files_reach_the_host: test
modules::net::tests::only_loopback_is_reachable: test
modules::speech::tests::streams_are_empty_wave_files: test
modules::storage::tests::serves_a_drive_over_the_title_folder_and_its_quota: test
modules::xasync::tests::a_nonnegative_completion_still_returns_its_payload: test
modules::xasync::tests::async_calls_complete_and_return_results: test
modules::xasync::tests::manual_ports_run_callbacks_when_dispatched: test
modules::xasync::tests::pool_callbacks_may_wait_for_each_other: test
modules::xasync::tests::run_returns_the_work_result: test
modules::xasync::tests::terminate_cancels_what_is_queued: test
modules::xasync::tests::terminate_ends_a_waiting_dispatch: test
modules::xg::tests::bad_descriptions_fail: test
modules::xg::tests::element_offsets_follow_the_layout: test
modules::xg::tests::layout_and_copies_through_the_object: test
modules::xg::tests::suggestions_follow_the_use: test
modules::xgame::tests::a_relaunch_keeps_our_options: test
modules::xgame::tests::served_areas_are_available_others_not: test
modules::xgameruntime::tests::title_stub_loads_the_runtime_dynamically: test
modules::xgamesave::tests::a_full_disk_is_not_the_quota: test
modules::xgamesave::tests::a_kill_at_any_step_leaves_old_or_new: test
modules::xgamesave::tests::an_empty_configuration_id_is_the_default_one: test
modules::xgamesave::tests::crash_child: test
modules::xgamesave::tests::names_are_exact: test
modules::xgamesave::tests::saves_persist_across_providers: test
modules::xgamesave::tests::the_old_layout_moves_over: test
modules::xgameui::tests::dialogs_end_with_what_was_typed: test
modules::xmem::tests::a_read_in_place_never_meets_the_gap_of_a_remapping: test
modules::xmem::tests::alloc_honours_alignment_and_frees: test
modules::xmem::tests::commit_limit_report_includes_request_and_system_commit: test
modules::xmem::tests::mapping_no_pages_changes_nothing: test
modules::xmem::tests::page_windows_cover_one_run_in_place: test
modules::xmem::tests::pages_say_where_they_are_mapped: test
modules::xmem::tests::physical_pages_map_alias_and_unmap: test
modules::xmem::tests::runs_group_consecutive_pages_of_one_allocation: test
modules::xmem::tests::statistics_have_the_console_layout: test
modules::xmem::tests::transfers_shrink_the_title_budget: test
modules::xmem::tests::virtual_alloc_meets_console_constraints: test
modules::xmem::tests::writes_cross_runs_and_allocations: test
modules::xmem::tile_replay::tile_replay_captured_ranges: test
modules::xmem::tile_replay::tile_replay_checks_remaps_aliases_and_cross_page_reads: test
modules::xnetworking::tests::offline_but_initialized: test
modules::xpackage::tests::the_installation_is_complete_and_alone: test
modules::xstore::tests::the_game_is_licensed_and_the_store_is_offline: test
modules::xsystem::device_type::tests::other_keys_reach_the_host: test
modules::xsystem::device_type::tests::titles_read_the_chosen_model: test
modules::xsystem::tests::analytics_info_comes_back_through_the_buffer: test
modules::xsystem::tests::identity_strings_fit_the_documented_sizes: test
modules::xuser::tests::a_gamertag_without_a_suffix_has_an_empty_modern_suffix: test
modules::xuser::tests::startup_adds_the_user_and_reads_its_id: test
registry::tests::api_set_prefix_matching: test
registry::tests::export_names_are_unique_per_dll_pattern: test
runtime::tests::reads_title_id_store_id_and_storage_quota: test
tests::console_api_resolves_to_hle: test
tests::overrides_win_over_host: test
tests::shared_api_sets_pass_through_to_host: test
tests::strict_policy_reports_missing: test""".splitlines())
EXPECTED_IGNORED = frozenset("""modules::dstorage::tests::storage_status_order_b0: test
modules::dstorage::tests::storage_status_order_b1: test
modules::dstorage::tests::storage_status_order_b2: test
modules::xmem::tile_replay::tile_replay_captured_ranges: test""".splitlines())

def lf(data):
    return data.replace(b"\r\n", b"\n")

def rooted_absolute(path):
    # Windows pathlib can classify incomplete UNC/device anchors as absolute
    # even though they have no root. Do not resolve such ambiguous overrides.
    return path.is_absolute() and bool(path.root)


def cargo_home():
    # Relative paths resolve against Cargo's subprocess cwd, not this
    # runner's cwd. Reject ambiguous explicit overrides before invocation.
    configured = os.environ.get("CARGO_HOME")
    if configured is None:
        home = Path.home() / ".cargo"
    else:
        if not configured or not rooted_absolute(Path(configured)):
            raise ValueError("CARGO_HOME must be an absolute nonempty path")
        home = Path(configured)
    if not rooted_absolute(home):
        raise ValueError("Cargo home must be absolute and rooted")
    resolved = home.resolve()
    if not rooted_absolute(resolved):
        raise ValueError("Resolved Cargo home must be absolute and rooted")
    return resolved


def clean_env():
    home = cargo_home()
    # Reject ambient build overrides instead of silently certifying an unknown profile.
    explicit = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTC_WRAPPER",
                "RUSTC_WORKSPACE_WRAPPER", "RUSTUP_TOOLCHAIN", "CARGO_INCREMENTAL",
                "CARGO_BUILD_INCREMENTAL", "CARGO_BUILD_TARGET", "CARGO_BUILD_RUSTC",
                "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                "CARGO_BUILD_RUSTFLAGS"}
    if any(k.upper() in explicit or k.upper().startswith(("CARGO_PROFILE_", "CARGO_TARGET_"))
           for k in os.environ if k.upper() not in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR")):
        raise ValueError("unexpected ambient compiler/profile/target override")
    env = {k:v for k,v in os.environ.items()
           if not k.upper().startswith(("VICTORY_", "RUST_TEST_", "AI5_", "AI6_"))
           and k.upper() not in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR", "CARGO_HOME")}
    env["CARGO_HOME"] = str(home)
    return env

def verify_cargo_config(target):
    # Cargo searches ancestor .cargo directories and CARGO_HOME. The only
    # permitted config file here is the already pinned checkout config.toml.
    home = cargo_home()
    allowed = (target / ".cargo/config.toml").resolve()
    directories = {home, *(p / ".cargo" for p in (target, *target.parents))}
    for directory in directories:
        for name in ("config", "config.toml"):
            candidate = directory / name
            if candidate.exists() or candidate.is_symlink():
                if candidate.resolve() != allowed or candidate.is_symlink():
                    raise ValueError("unexpected Cargo configuration source")
    if blob(lf(allowed.read_bytes())) != MANIFESTS[".cargo/config.toml"]:
        raise ValueError("Cargo configuration identity")
    print("cargo_config=checkout-only pinned; environment override checks applied", flush=True)

def inventory_digest(value):
    return hashlib.sha256(json.dumps(sorted(value.items()), separators=(",", ":"),
                                    ensure_ascii=True).encode()).hexdigest()

def inventory(root):
    result = {}
    def walk(directory):
        for p in sorted(directory.iterdir()):
            rel = p.relative_to(root).as_posix()
            if rel == ".git":
                continue
            if p.is_symlink() or p.is_junction():
                raise ValueError("unexpected link in disposable checkout: " + rel)
            if p.is_dir():
                result[rel] = ("dir",)
                walk(p)
            elif p.is_file():
                with p.open("rb") as f:
                    result[rel] = ("file", hashlib.file_digest(f, "sha256").hexdigest())
            else:
                raise ValueError("unexpected path type: " + rel)
    walk(root)
    return result

def direct(args, target, env):
    try:
        p = subprocess.run(args, cwd=target, env=env, capture_output=True,
                           text=True, errors="replace", timeout=60)
    except subprocess.TimeoutExpired as exc:
        for label, stream in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            print(label + " (partial):", flush=True)
            if stream:
                print(stream.decode("utf-8", errors="replace") if isinstance(stream, bytes) else stream, flush=True)
        raise
    print("stdout:\n" + p.stdout, flush=True)
    print("stderr:\n" + p.stderr, flush=True)
    return p

def verify_case(stdout, stderr, code, case, total):
    if case not in range(len(CASES)) or total < len(CASES):
        raise ValueError("unsupported case or discovery")
    out = stdout.splitlines()
    err = stderr.splitlines()
    if any(re.search(r"\bpanicked at\b|\bthread .* panicked\b", l, re.IGNORECASE) for l in out + err):
        raise ValueError("unexpected panic")
    def framing(line):
        return ("test result:" in line
                or re.search(r"\btest\s+\S+\s+\.\.\.", line)
                or re.match(r"^\s*test\s", line)
                or re.search(r"\brunning\s+\d+\s+tests?\b", line))
    if any(framing(l) for l in err):
        raise ValueError("unexpected libtest framing in stderr")
    frames = [l for l in out if framing(l)]
    name_line = f"test {NAMES[case]} ... ok"
    summary = r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; " + str(total - 1) + r" filtered out; finished in [0-9]+(?:\.[0-9]+)?s"
    if (code != 0 or len(frames) != 3
            or frames[:2] != ["running 1 test", name_line]
            or not re.fullmatch(summary, frames[2])):
        raise ValueError("missing exact normal receipt")
    if any("storage_status_order" in l and l != name_line for l in out):
        raise ValueError("receipt or unexpected name in stdout")
    rows = [l for l in err if "storage_status_order" in l]
    if rows != [RECEIPTS[case]]:
        raise ValueError("missing, duplicate, displaced or incorrect receipt")

def run_exact(exe, target, release, case):
    profile = "release" if release else "debug"
    env = clean_env()
    print(f"profile={profile} case={CASES[case]} executable_sha256={hashlib.sha256(exe.read_bytes()).hexdigest()}", flush=True)
    print("fixture env=all inherited VICTORY_ flags absent", flush=True)
    def discover(ignored):
        args = [str(exe), "--list"] + (["--ignored"] if ignored else [])
        p = direct(args, target, env)
        if p.returncode or any(re.search(
                r"\b\S+: (?:test|benchmark)\b|\b\d+ tests?, \d+ benchmarks?\b|\bpanicked at\b",
                line, re.IGNORECASE) for line in p.stderr.splitlines()):
            raise ValueError("discovery exit or contradictory stderr")
        lines = [l for l in p.stdout.splitlines() if l]
        if not lines:
            raise ValueError("empty discovery")
        m = re.fullmatch(r"(0|[1-9][0-9]*) tests?, (0|[1-9][0-9]*) benchmarks?", lines[-1])
        if not m or int(m[2]) != 0:
            raise ValueError("unexpected discovery summary")
        tests = lines[:-1]
        if len(tests) != int(m[1]) or len(set(tests)) != len(tests) or any(not re.fullmatch(r"\S+: test", l) for l in tests):
            raise ValueError("inconsistent discovery inventory")
        if any(tests.count(n + ": test") != 1 for n in NAMES):
            raise ValueError("missing exact case")
        return set(tests)
    full = discover(False)
    ignored = discover(True)
    if full != EXPECTED_FULL or ignored != EXPECTED_IGNORED:
        raise ValueError("discovery differs from exact #147-derived roster: "
                         + repr({"full_missing": sorted(EXPECTED_FULL - full),
                                 "full_extra": sorted(full - EXPECTED_FULL),
                                 "ignored_missing": sorted(EXPECTED_IGNORED - ignored),
                                 "ignored_extra": sorted(ignored - EXPECTED_IGNORED)}))
    print(f"discovered_total={len(full)} ignored_total={len(ignored)}", flush=True)
    p = direct([str(exe), NAMES[case], "--exact", "--ignored", "--test-threads=1",
                "--format", "pretty", "--nocapture"], target, env)
    print(f"child_exit case={CASES[case]} code={p.returncode}", flush=True)
    verify_case(p.stdout, p.stderr, p.returncode, case, len(full))
    print(f"accepted case={CASES[case]} exit={p.returncode} kind=normal", flush=True)
    return full, ignored

def verify_registration_delta(raw):
    expected = {
        "A\ttools/validate_ai1_storage_status_order_native.py",
        "A\t.github/workflows/ai1-storage-status-order-native.yml",
        "A\ttools/test_validate_ai1_storage_status_order_native.py",
    }
    observed = raw.decode("utf-8").splitlines()
    if len(observed) != len(expected) or set(observed) != expected:
        raise ValueError("registration delta must be exactly three additive paths")


def main():
    if os.name != "nt":
        raise SystemExit("Windows native execution required")
    subprocess.run(["git", "merge-base", "--is-ancestor", REVIEWED, "HEAD"],
                   cwd=ROOT, check=True)
    verify_registration_delta(git(ROOT, "diff", "--name-status", REVIEWED, "HEAD"))
    print("candidate_head=" + git(ROOT, "rev-parse", "HEAD").decode().strip(), flush=True)
    clean_env()
    for path, expected in PINS.items():
        if blob(git(ROOT, "show", f"{REVIEWED}:{path}")) != expected or blob(git(ROOT, "show", f"HEAD:{path}")) != expected or blob(lf((ROOT/path).read_bytes())) != expected:
            raise ValueError("reviewed input identity: " + path)
    with tempfile.TemporaryDirectory(prefix="ai1-storage-status-order-") as tmp:
        owned = Path(tmp).absolute()
        if owned.is_symlink() or owned.is_junction() or not owned.is_dir():
            raise ValueError("unexpected temporary root type")
        canonical = owned.resolve(strict=True)
        if not owned.samefile(canonical) or canonical == ROOT or ROOT in canonical.parents or canonical in ROOT.parents:
            raise ValueError("temporary root identity or overlap")
        target = canonical / "runtime"
        if target.exists() or target.is_symlink() or target.is_junction():
            raise ValueError("runtime child must be absent")
        subprocess.run([sys.executable, str(ROOT / "tools/build_runtime.py"), str(target),
                        "--paired-wave-refresh"], check=True, timeout=900, env=clean_env())
        if (target.is_symlink() or target.is_junction() or not target.is_dir()
                or target.resolve(strict=True) != target or not owned.samefile(canonical)
                or not target.parent.samefile(canonical)):
            raise ValueError("runtime child identity")
        if git(target, "rev-parse", "HEAD").decode().strip() != UPSTREAM:
            raise ValueError("upstream identity")
        before = inventory(target)
        for path, expected in MANIFESTS.items():
            if blob(git(target, "show", f"HEAD:{path}")) != expected or blob(lf((target/path).read_bytes())) != expected:
                raise ValueError("raw/prepared manifest identity: " + path)
            print(f"manifest={path} raw={expected} prepared={expected}", flush=True)
        cmd = [sys.executable, str(ROOT / "tools/prepare_storage_status_order_native.py"), str(target)]
        subprocess.run(cmd, check=True, timeout=120, env=clean_env())
        if inventory(target) != before:
            raise ValueError("dry run changed checkout")
        subprocess.run(cmd + ["--apply"], check=True, timeout=120, env=clean_env())
        after = inventory(target)
        if before.keys() != after.keys() or {k for k in before if before[k] != after[k]} != set(POST):
            raise ValueError("unexpected full checkout delta")
        for path, expected in POST.items():
            if blob(lf((target/path).read_bytes())) != expected:
                raise ValueError("actual postimage identity: " + path)
        # Raw-byte/path/type digest: within-run consistency, not prior run
        # parity or a Git file-mode attestation.
        print(f"inventory_entries={len(before)} changed=1 upstream={UPSTREAM}", flush=True)
        print(f"within_run_prepared_sha256={inventory_digest(before)} "
              f"within_run_postimage_sha256={inventory_digest(after)}", flush=True)
        verify_cargo_config(target)
        subprocess.run(["git", "diff", "--check"], cwd=target, check=True)
        # Keep all Cargo outputs outside the pinned source tree.
        output = canonical / "build-output"
        if output.exists() or output.is_symlink() or output.is_junction():
            raise ValueError("build output must be absent")
        for command, prefix in ((["rustc", "--version"], "rustc 1.98.1 "),
                                (["cargo", "--version"], "cargo 1.98.1 ")):
            version = subprocess.check_output(command, cwd=target, env=clean_env(),
                                              timeout=120, text=True).strip()
            if not version.startswith(prefix):
                raise ValueError("toolchain version mismatch")
            print(version, flush=True)
        meta = json.loads(subprocess.check_output(
            ["cargo", "metadata", "--locked", "--no-deps", "--format-version", "1"],
            cwd=target, env=clean_env(), timeout=180))
        packages = [p for p in meta["packages"] if p["name"] == "victory-hle"
                    and Path(p["manifest_path"]).resolve() == target / "crates/victory-hle/Cargo.toml"]
        if len(packages) != 1:
            raise ValueError("unexpected HLE package identity")
        package = packages[0]
        source_path = target / "crates/victory-hle/src/lib.rs"
        if len([t for t in package["targets"] if t["name"] == "victory_hle"
                and Path(t["src_path"]).resolve() == source_path and "lib" in t["kind"]]) != 1:
            raise ValueError("unexpected HLE library target")
        if inventory(target) != after:
            raise ValueError("metadata changed prepared source inventory")
        digests = set()
        baseline = None
        for release in (False, True):
            verify_cargo_config(target)
            exe = build(target, output, release, package["id"], source_path)
            verify_cargo_config(target)
            if inventory(target) != after:
                raise ValueError("compile changed prepared source inventory")
            print(f"profile={'release' if release else 'debug'} executable_bytes={exe.stat().st_size}", flush=True)
            digest = hashlib.sha256(exe.read_bytes()).hexdigest()
            if digest in digests:
                raise ValueError("debug and release executable identities must differ")
            digests.add(digest)
            for case in range(len(CASES)):
                if hashlib.sha256(exe.read_bytes()).hexdigest() != digest:
                    raise ValueError("profile executable changed before case")
                observed = run_exact(exe, target, release, case)
                if baseline is None:
                    baseline = observed
                elif observed != baseline:
                    raise ValueError("discovery changed across cases")
                if hashlib.sha256(exe.read_bytes()).hexdigest() != digest:
                    raise ValueError("profile executable changed after case")
                if inventory(target) != after:
                    raise ValueError("case changed prepared source inventory")
                verify_cargo_config(target)
    print("Six exact storage status order normal cases passed.")

if __name__ == "__main__":
    main()
