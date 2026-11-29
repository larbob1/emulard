# SPDX-License-Identifier: GPL-3.0-or-later
"""Review-only matched R2 scratch native rehearsal; never launch or install a title."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import stat
import shutil

ROOT = Path(__file__).resolve().parent.parent
BUILDER = "31bc201ad006b304542e8b03405c1a9090d76804"
HELPER_HEAD = "5c961054125590ab0ece0484154602a235f0f81c"
HELPER_PATH = "tools/validate_ai1_production_only.py"
HELPER_BLOB = "a9a769feb8a63b662f9a5c515ea1241f39065124"
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
HOST = "crates/victory-gpu/src/host.rs"
TEXBACK = "crates/victory-gpu/src/texback.rs"
R2_PATCH = "patches/paired-wave-texback-selection-r2.patch"
R2_BLOB = "57431b71dc138f7f82c82ea97dd60977530ffeda"
R2_BEFORE = {HOST: "88acbb3b2cf550cdf2303685fcc32249f9e46328",
             TEXBACK: "3102a4f9ed2f80c86a28fcc5070b855143279574"}
R2_AFTER = {HOST: "031a65c12bbab967759383b2a75a3be46c46bbde",
            TEXBACK: "a17dfb5f693163d64ab8f4a60ede71e52c2f596a"}
SHADOW = "crates/victory-gpu/src/shadow.rs"
TEXTURE = "crates/victory-gpu/src/texture.rs"
FORMATS = "crates/victory-formats/src/texture.rs"
EXPECTED = {
    HOST: "88acbb3b2cf550cdf2303685fcc32249f9e46328",
    TEXTURE: "fe0526831acf2b0f68caa4163fda83b251c22bb0",
}
ROUTES = {
    HOST: ("timing", "late_stage", "relay"),
    SHADOW: ("cards", "relay", "wide_back"),
    TEXTURE: ("staging_pool",),
}

def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd)

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def digest(inventory):
    raw = json.dumps(inventory, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True).encode()
    return hashlib.sha256(raw).hexdigest()

def helper(checkout):
    if git(checkout, "rev-parse", "HEAD").decode().strip() != HELPER_HEAD:
        raise ValueError("helper checkout identity")
    raw = git(checkout, "show", "HEAD:" + HELPER_PATH)
    if blob(raw) != HELPER_BLOB:
        raise ValueError("helper blob identity")
    scope = {"__name__": "pinned_ai1_rehearsal", "__file__": str(checkout / HELPER_PATH)}
    exec(compile(raw, HELPER_PATH, "exec"), scope)
    return scope

def route_blocks(target, lf):
    out = {}
    for path, names in ROUTES.items():
        source = lf((target / path).read_bytes()).decode()
        for name in names:
            # These pinned module-level definitions end at column-zero }.
            # Fail closed on missing or repeated anchors; do not guess.
            pattern = rf"^(?:pub(?:\(crate\))? )?fn {name}\(\)[^\n]*\{{\n.*?^\}}"
            matches = re.findall(pattern, source, re.M | re.S)
            if len(matches) != 1:
                raise ValueError(f"route anchor {path}:{name}")
            out[f"{path}:{name}"] = matches[0]
    return out


BASE = "08472987ffee011796d48d7c90114439a6a68908"
TARGET = "x86_64-pc-windows-msvc"
TOOLCHAIN = "1.98.1-" + TARGET
SELF = "tools/validate_ai1_r2_matched_native.py"
WORKFLOW = ".github/workflows/ai1-r2-matched-native.yml"
INPUT_PINS = {
    "patches/belobug-integer-blend-fxceless.patch": "7b67c97dca511497d514be8e0f9476adac2782b6",
    "patches/wine-disk-backed-memory.patch": "4d31f3ac0d671a87e3618ef8d05ee24476e88212",
    "patches/paired-wave-presentx.patch": "5e83baa1b3dd25eac4906ae2150fd684e5c9a411",
    "patches/paired-wave-accc.patch": "672effe4032a7190f0e81e935c15624e083578a0",
    "patches/paired-wave-loop-latches.patch": "4ef8d92155b7a6bbe8fc55f09f8eedd3d028edc1",
    "patches/paired-wave-map-runs.patch": "2ae3746e7bc095b0edd87e2863b6af650cb4208c",
    "patches/paired-wave-placed-uav.patch": "ac89081b96fa3f9170c5c2736568876fdf2ead28",
    "patches/paired-wave-present-capture.patch": "7c56843d6237cd2415c70a94c535bee48525f836",
    "patches/paired-wave-graphics-priority.patch": "d9e7b15639dc543838cfd03d062e64ce5baf0891",
    "patches/paired-wave-dropped-scene-draws.patch": "63a89a376c8c54829273919a01f0a87e1d1213d2",
    "patches/paired-wave-native-upscaler.patch": "a6a1c344c5395e0e5131e62d55271cb0459fdd66",
    "patches/paired-wave-remap-timing.patch": "f8f2f0655d5faebf75981359a2bd2fcb1e6a3da0",
    "patches/paired-wave-wine-placeholder-reuse.patch": "16674402971dbaf0ac274e10f712e9361fde963f",
    "patches/paired-wave-worker-tracing.patch": "f41f87c52fc671f384837693564b1337a18ce5bb",
    "tools/apply_pipeline_stack_patch.py": "7fc94e1376c87b66a1de6de460efe85958760d12",
    "tools/apply_mapping_fastpath.py": "6dc9e80849687f83285029ccd0b8ea7871420695",
    "tools/apply_mapping_diff.py": "d773a3852e29330b445c60f3db45adcaf57542d3",
    "tools/apply_texture_snapshot.py": "28e291dd040364f35f230580a1da2c3aafc57fbb",
    "tools/apply_gpu_copy_perf.py": "ca74c78c0eb9c32529c4c941a526ecb78a995801",
    "tools/apply_pipeline_perf.py": "09a830f0e0cdc9d6f3c1383d4ab0c797b331b6e6",
    "tools/apply_disk_worker_perf.py": "1fae3ab50c31ed8a3d77bf4cd063d5d8aca66d37",
    "tools/apply_paired_tile_replay.py": "67db0a4cf6a6ba57c609c4c2604c3a51c9c69783",
    "tools/apply_checked_unmap.py": "d0c1d080487be1dde4eba834ad06e2e50e2a9d63",
    "tools/apply_mapping_preflight.py": "e7f4854ba945216b02f8f840718f46c551ee996a",
    "tools/apply_mapping_hotpath.py": "66d7e80930e5104fcd2cb02e609b83ef5ed5b1af",
    "tools/apply_alias_direct_run.py": "eb5bd1769fdc56f9bc67ddcd4118b3e41bb65cec",
    "tools/build_runtime.py": "31bc201ad006b304542e8b03405c1a9090d76804",
    "tools/ci_paired_tests.py": "4e0680574812212f9b43a51172d3f61d11f18cc1"
}
ROUTE_PINS = {
    "crates/victory-gpu/src/host.rs:late_stage": "74c9088e4d8397d295c614f33a060eba7cfcf6b4",
    "crates/victory-gpu/src/host.rs:relay": "c08ab1329c5e104fefc4359341ca0c69c1e9b242",
    "crates/victory-gpu/src/host.rs:timing": "81be2e4a20a7de95f666e46696c4ba42f8a144ac",
    "crates/victory-gpu/src/shadow.rs:cards": "8d467ce48e515483c9846ad3b53150ceb32712a5",
    "crates/victory-gpu/src/shadow.rs:relay": "61259fd289704e344398451e0a4e53d700000b5c",
    "crates/victory-gpu/src/shadow.rs:wide_back": "d86e2cc1b15b0a8597dfadd9f479616cfafa47e9",
    "crates/victory-gpu/src/texture.rs:staging_pool": "c41847ef00f9396261067cb2cba89ab32a16b262"
}
PLAN = json.loads(r'''[
  {
    "pkg": "victory-hle",
    "filter": "physical_pages_map_alias_and_unmap",
    "names": [
      "modules::xmem::tests::physical_pages_map_alias_and_unmap"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "0",
      "VICTORY_MAP_RUNS": "0"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "physical_pages_map_alias_and_unmap",
    "names": [
      "modules::xmem::tests::physical_pages_map_alias_and_unmap"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "1",
      "VICTORY_MAP_DIFF": "0",
      "VICTORY_MAP_RUNS": "0"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "physical_pages_map_alias_and_unmap",
    "names": [
      "modules::xmem::tests::physical_pages_map_alias_and_unmap"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "0"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "a_read_in_place_never_meets_the_gap_of_a_remapping",
    "names": [
      "modules::xmem::tests::a_read_in_place_never_meets_the_gap_of_a_remapping"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "0"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "physical_pages_map_alias_and_unmap",
    "names": [
      "modules::xmem::tests::physical_pages_map_alias_and_unmap"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "a_read_in_place_never_meets_the_gap_of_a_remapping",
    "names": [
      "modules::xmem::tests::a_read_in_place_never_meets_the_gap_of_a_remapping"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "tile_replay_checks",
    "names": [
      "modules::xmem::tile_replay::tile_replay_checks_remaps_aliases_and_cross_page_reads"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "0",
      "VICTORY_MAP_RUNS": "0"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "tile_replay_checks",
    "names": [
      "modules::xmem::tile_replay::tile_replay_checks_remaps_aliases_and_cross_page_reads"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "1",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "perf6_worker_tests",
    "names": [
      "modules::dstorage::perf6_worker_tests::cap_does_not_expand_or_disable_workers"
    ],
    "env": {},
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-gpu",
    "filter": "mapping_tests",
    "names": [
      "watch::mapping_tests::mapping_epoch_changes_at_writer_boundaries",
      "watch::mapping_tests::reads_in_place_and_remappings_wait_for_each_other"
    ],
    "env": {},
    "diag": false,
    "filtered": 198
  },
  {
    "pkg": "victory-gpu",
    "filter": "perf_hotpath_coverage_tests",
    "names": [
      "inplace::perf_hotpath_coverage_tests::agrees_with_existing_cover_for_valid_view_tables",
      "inplace::perf_hotpath_coverage_tests::handles_contiguous_scattered_holes_and_boundaries"
    ],
    "env": {},
    "diag": false,
    "filtered": 198
  },
  {
    "pkg": "victory-hle",
    "filter": "physical_pages_map_alias_and_unmap",
    "names": [
      "modules::xmem::tests::physical_pages_map_alias_and_unmap"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "0",
      "VICTORY_MAP_DIFF_RUNS": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "tile_replay_checks",
    "names": [
      "modules::xmem::tile_replay::tile_replay_checks_remaps_aliases_and_cross_page_reads"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "0",
      "VICTORY_MAP_DIFF_RUNS": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "physical_pages_map_alias_and_unmap",
    "names": [
      "modules::xmem::tests::physical_pages_map_alias_and_unmap"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "1",
      "VICTORY_MAP_DIFF_RUNS": "1",
      "VICTORY_MAP_ALIAS_DIRECT": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "a_read_in_place_never_meets_the_gap_of_a_remapping",
    "names": [
      "modules::xmem::tests::a_read_in_place_never_meets_the_gap_of_a_remapping"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "1",
      "VICTORY_MAP_DIFF_RUNS": "1",
      "VICTORY_MAP_ALIAS_DIRECT": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-hle",
    "filter": "tile_replay_checks",
    "names": [
      "modules::xmem::tile_replay::tile_replay_checks_remaps_aliases_and_cross_page_reads"
    ],
    "env": {
      "VICTORY_MAP_SKIP_SAME": "0",
      "VICTORY_MAP_DIFF": "1",
      "VICTORY_MAP_RUNS": "1",
      "VICTORY_MAP_DIFF_RUNS": "1",
      "VICTORY_MAP_ALIAS_DIRECT": "1"
    },
    "diag": false,
    "filtered": 102
  },
  {
    "pkg": "victory-gpu",
    "filter": "perf4_tests",
    "names": [
      "shadow::perf4_tests::avx2_matches_scalar_unaligned_and_partial",
      "shadow::perf4_tests::idle_pool_hard_cap",
      "shadow::perf4_tests::sparse_merge_matches_dense_for_conflicts_and_tails"
    ],
    "env": {},
    "diag": false,
    "filtered": 197
  },
  {
    "pkg": "victory-gpu",
    "filter": "difference_tests",
    "names": [
      "shadow::difference_tests::differences_are_found_as_byte_by_byte",
      "shadow::difference_tests::differences_ignore_bytes_past_the_shorter_slice"
    ],
    "env": {
      "VICTORY_BACK_AVX2": "0",
      "VICTORY_BACK_SPARSE_MERGE": "0"
    },
    "diag": false,
    "filtered": 198
  },
  {
    "pkg": "victory-gpu",
    "filter": "merge_tests",
    "names": [
      "shadow::card_merge_tests::a_title_byte_sent_after_a_flight_survives_its_slot",
      "shadow::merge_tests::a_byte_both_changed_keeps_the_titles_and_only_gpu_bytes_are_written",
      "shadow::merge_tests::a_piece_put_back_reads_only_its_stretch",
      "shadow::merge_tests::changed_chunks_hold_every_changed_byte",
      "shadow::merge_tests::changed_runs_are_exactly_the_bytes_that_differ",
      "shadow::merge_tests::changed_runs_are_the_ones_a_walk_byte_by_byte_finds"
    ],
    "env": {
      "VICTORY_BACK_AVX2": "0",
      "VICTORY_BACK_SPARSE_MERGE": "0"
    },
    "diag": false,
    "filtered": 194
  },
  {
    "pkg": "victory-gpu",
    "filter": "difference_tests",
    "names": [
      "shadow::difference_tests::differences_are_found_as_byte_by_byte",
      "shadow::difference_tests::differences_ignore_bytes_past_the_shorter_slice"
    ],
    "env": {
      "VICTORY_BACK_AVX2": "1",
      "VICTORY_BACK_SPARSE_MERGE": "1"
    },
    "diag": false,
    "filtered": 198
  },
  {
    "pkg": "victory-gpu",
    "filter": "merge_tests",
    "names": [
      "shadow::card_merge_tests::a_title_byte_sent_after_a_flight_survives_its_slot",
      "shadow::merge_tests::a_byte_both_changed_keeps_the_titles_and_only_gpu_bytes_are_written",
      "shadow::merge_tests::a_piece_put_back_reads_only_its_stretch",
      "shadow::merge_tests::changed_chunks_hold_every_changed_byte",
      "shadow::merge_tests::changed_runs_are_exactly_the_bytes_that_differ",
      "shadow::merge_tests::changed_runs_are_the_ones_a_walk_byte_by_byte_finds"
    ],
    "env": {
      "VICTORY_BACK_AVX2": "1",
      "VICTORY_BACK_SPARSE_MERGE": "1"
    },
    "diag": false,
    "filtered": 194
  },
  {
    "pkg": "victory-gpu",
    "filter": "perf5_queue_tests",
    "names": [
      "pipeline::make::perf5_queue_tests::bounded_burst_yields_to_requested_other_work",
      "pipeline::make::perf5_queue_tests::bounded_worker_settings"
    ],
    "env": {},
    "diag": false,
    "filtered": 198
  },
  {
    "pkg": "victory-gpu",
    "filter": "draws_promote_early_pipelines_without_claiming_them_twice",
    "names": [
      "pipeline::make::tests::draws_promote_early_pipelines_without_claiming_them_twice"
    ],
    "env": {},
    "diag": false,
    "filtered": 199
  },
  {
    "pkg": "victory-gpu",
    "filter": "names_change_with_what_goes_into_the_pipeline",
    "names": [
      "pipeline::library::tests::names_change_with_what_goes_into_the_pipeline"
    ],
    "env": {},
    "diag": false,
    "filtered": 199
  },
  {
    "pkg": "victory-gpu",
    "filter": "translations_come_back_from_the_cache",
    "names": [
      "shader_cache::tests::translations_come_back_from_the_cache"
    ],
    "env": {},
    "diag": false,
    "filtered": 199
  },
  {
    "pkg": "victory-shader",
    "filter": "wave64_tests",
    "names": [
      "emit::wave64_tests::a_16_bit_sum_rounds_to_nearest_when_asked_to",
      "emit::wave64_tests::a_lane_mask_joined_with_a_number_is_read_as_the_number_it_is",
      "emit::wave64_tests::a_sum_of_halves_over_the_wave_is_the_consoles_tree_bit_for_bit",
      "emit::wave64_tests::a_sum_of_halves_where_lanes_have_left_is_the_consoles_tree_bit_for_bit",
      "emit::wave64_tests::a_wave_or_inside_a_lane_branch_needs_the_branch_wave_wide",
      "emit::wave64_tests::a_wave_sum_of_doubles_is_the_consoles",
      "emit::wave64_tests::a_wave_value_used_past_a_lane_branch_takes_the_paired_form_not_an_approximate_one",
      "emit::wave64_tests::an_allocation_in_units_of_a_size_is_the_idiom",
      "emit::wave64_tests::paired_lanes_loop_apart_and_meet_the_other_wave_at_the_barrier",
      "emit::wave64_tests::paired_lanes_or_a_wave_inside_a_lane_branch",
      "emit::wave64_tests::paired_lanes_permute_shift_and_write_lanes_of_both_halves",
      "emit::wave64_tests::paired_lanes_share_lds_and_lanes_across_halves_without_barriers",
      "emit::wave64_tests::paired_lanes_sum_halves_as_the_consoles_tree",
      "emit::wave64_tests::scc_of_a_mask_operation_joined_with_a_scalar_test_needs_the_skip_wave_wide",
      "emit::wave64_tests::two_reductions_that_share_their_end_translate_as_two_sections"
    ],
    "env": {},
    "diag": false,
    "filtered": 235
  },
  {
    "pkg": "victory-gpu",
    "filter": "compositor",
    "names": [
      "host::present_plane_tests::compositor_failure_preserves_single_plane_presentation",
      "host::tests::present_compositor_builds_both_pipeline_states"
    ],
    "env": {},
    "diag": true,
    "filtered": 217
  }
]''')

CONFIG_KEYS = (
    "VICTORY_GPU_TIMING", "VICTORY_LATE_WAIT", "VICTORY_RELAY",
    "VICTORY_CARD_BUFFERS", "VICTORY_WIDE_BACK", "VICTORY_STAGING_POOL",
    "VICTORY_PIPELINE_WORKERS", "VICTORY_PIPELINE_GRAPHICS_BURST",
    "VICTORY_DISK_WORKERS", "VICTORY_MAP_SKIP_SAME", "VICTORY_MAP_DIFF",
    "VICTORY_MAP_RUNS", "VICTORY_MAP_DIFF_RUNS", "VICTORY_MAP_ALIAS_DIRECT",
    "VICTORY_BACK_AVX2", "VICTORY_BACK_SPARSE_MERGE",
    "VICTORY_TEXTURE_VIEW_ESTIMATE", "VICTORY_TEXTURE_BACK",
    "VICTORY_KEEP_SNAPSHOTS", "VICTORY_LATE_WAIT_WRITES", "VICTORY_LATE_WAIT_LISTS",
    "VICTORY_CARD_FETCH_INFLIGHT", "VICTORY_QUEUE_WAIT", "VICTORY_SPLIT_WAITS",
    "VICTORY_CUT_WAITS", "VICTORY_WAIT_FORCE", "VICTORY_WAIT_ASK",
    "VICTORY_ASYNC_SUBMIT", "VICTORY_JOIN_PARTS", "VICTORY_ASYNC_PRESENT",
    "VICTORY_JOIN_MOST", "VICTORY_JOIN_LISTS", "VICTORY_XMEM_BACKING_DIR",
    "VICTORY_BACK_OWN_VIEW", "VICTORY_INPLACE", "VICTORY_DIRECT_WRITES",
    "VICTORY_PAGE_WRITES", "VICTORY_BACK_REHASH", "VICTORY_SNAPSHOT_CAP",
    "VICTORY_DISK_CORES", "VICTORY_DSTORAGE_RETRIES", "VICTORY_WALLS_TRACE",
    "VICTORY_REFRESH_ONCE", "VICTORY_CARD_BUFFERS_MIN_MB",
    "VICTORY_CARD_BUFFERS_MIN_KB", "VICTORY_CARD_BUFFERS_MB",
    "VICTORY_CARD_ROOM_FOR_BUFFERS", "VICTORY_CARD_WINDOWS_MB",
    "VICTORY_WINDOW_UPLOAD", "VICTORY_CARD_REHASH_RUNS",
    "VICTORY_CARD_FETCH_INFLIGHT_MB", "VICTORY_KEEP_SNAPSHOTS_MB",
    "VICTORY_CARD_HASH_LEN",
)

APP_PINS = {
    "Cargo.toml": "4e21b692d66103d990003164b6f1e4f700bc4086",
    "apps/victory/Cargo.toml": "5fddd5b226721a3046e2c8ed8fc2c10403ee2925",
    "apps/victory/src/main.rs": "ead9f7c88f11e84ee0541120f706ee214334a9f5",
}
EXPECTED_BIN = "victory"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def emit(kind, **data):
    print(kind + " " + json.dumps(data, sort_keys=True, ensure_ascii=True), flush=True)


def clean_env(git_config):
    # Title-free CI default request; preserve only the explicitly supplied
    # toolchain homes, never ambient runtime flags or compiler overrides.
    deny = ("VICTORY_", "GIT_", "CARGO_", "RUST", "PYTHON", "AI0_", "AI1_", "AI2_",
            "AI3_", "AI4_", "AI5_", "AI6_")
    keep = {"CARGO_HOME", "RUSTUP_HOME"}
    env = {k: v for k, v in os.environ.items()
           if k.upper() in keep or not k.upper().startswith(deny)}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = str(git_config)
    env["GIT_CONFIG_SYSTEM"] = str(git_config)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def bind_process_env(env):
    # The frozen helper uses subprocesses without an env argument.
    # Mutate only this isolated runner process before loading that helper.
    os.environ.clear()
    os.environ.update(env)
    need(dict(os.environ) == env, "process environment binding mismatch")


def checked_git_config(root):
    # Reject local config include/command/filter rewriting; global/system
    # config are disabled or explicitly empty in the common process env.
    keys = git(root, "config", "--local", "--no-includes", "--name-only", "--list")
    blocked = ("include.", "includeif.", "filter.", "url.", "credential.",
               "alias.", "diff.", "merge.", "core.fsmonitor", "core.hookspath",
               "core.sshcommand", "core.attributesfile", "core.worktree",
               "core.excludesfile")
    names = keys.decode("utf-8", "strict").lower().splitlines()
    need(not any(k.startswith(blocked) for k in names), "unsafe local Git config")


def check_cargo_config(work, env):
    # Homes provisioned by the later registered workflow; no ambient
    # ancestor or user Cargo config. The prepared source's tracked config
    # is separately covered by its complete source inventory.
    for key in ("CARGO_HOME", "RUSTUP_HOME"):
        path = Path(env[key])
        need(path.is_absolute(), "toolchain home must be absolute")
        ordinary(path, True)
        need(not path.is_relative_to(work) and not work.is_relative_to(path),
             "toolchain home must be separate from rehearsal workspace")
    roots = [Path(env["CARGO_HOME"]), work, *work.parents]
    for root in roots:
        for config in (root / "config", root / "config.toml") if root == roots[0] else (
                root / ".cargo" / "config", root / ".cargo" / "config.toml"):
            need(not os.path.lexists(config), "ambient Cargo configuration")


def command(args, cwd, env, timeout=1800, *, payload=None, capture=False):
    p = subprocess.run([str(a) for a in args], cwd=cwd, env=env,
                       input=payload, capture_output=capture, timeout=timeout)
    if p.returncode:
        if capture:
            print(p.stdout.decode("utf-8", "backslashreplace"), flush=True)
            print(p.stderr.decode("utf-8", "backslashreplace"), flush=True)
        p.check_returncode()
    return p


def ordinary(path, directory):
    info = path.lstat()
    need(path.resolve(strict=True) == path and not path.is_symlink()
         and not path.is_junction()
         and not getattr(info, "st_file_attributes", 0) & 0x400,
         "nonordinary path: " + str(path))
    need(stat.S_ISDIR(info.st_mode) if directory else
         stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
         "unexpected path kind: " + str(path))
    need(info.st_ino != 0, "missing file identity")
    return info


def raw_child(root, value, directory=False):
    # Inspect the original spelling before any resolution can conceal a
    # reparse point or symlink. Refuse traversal and alternate spellings.
    path = Path(value)
    need(path.is_absolute() and ".." not in path.parts and
         path.is_relative_to(root) and path != root, "raw path outside root")
    ordinary(root, True)
    for ancestor in reversed(path.parents):
        if ancestor != root and ancestor.is_relative_to(root):
            ordinary(ancestor, True)
    info = ordinary(path, directory)
    return path, info


def full_inventory(root):
    # Include ignored files and directories; only root .git is excluded.
    # No build output is permitted under either runtime source root.
    result = {}
    seen = set()
    def walk(path):
        info = ordinary(path, True)
        key = (info.st_dev, info.st_ino)
        need(key not in seen, "aliased directory")
        seen.add(key)
        for item in sorted(path.iterdir()):
            name = item.relative_to(root).as_posix()
            if name == ".git":
                ordinary(item, True)
                continue
            if item.is_dir():
                result[name] = ("dir", stat.S_IMODE(ordinary(item, True).st_mode))
                walk(item)
            else:
                info = ordinary(item, False)
                key = (info.st_dev, info.st_ino)
                need(key not in seen, "aliased file")
                seen.add(key)
                result[name] = ("file", stat.S_IMODE(info.st_mode),
                                hashlib.sha256(item.read_bytes()).hexdigest())
    walk(root)
    return result


def delta(before, after):
    need(before.keys() == after.keys(), "source entry roster drift")
    return {n for n in before if before[n] != after[n]}


def raw_meta(path, lf):
    info = ordinary(path, False)
    data = path.read_bytes()
    canonical = lf(data)
    crlf = data.count(b"\r\n")
    plain = canonical.count(b"\n") - crlf
    need(not (crlf and plain) and (crlf or plain), "not uniform newline text")
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "blob_lf": blob(canonical), "mode": stat.S_IMODE(info.st_mode),
            "crlf": crlf, "lf": plain}


def verify_inputs(expected_head, lf):
    need(re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None,
         "invalid expected head")
    need(git(ROOT, "rev-parse", "HEAD").decode().strip() == expected_head,
         "candidate head mismatch")
    need(git(ROOT, "merge-base", BASE, expected_head).decode().strip() == BASE,
         "unexpected base")
    checked_git_config(ROOT)
    changes = git(ROOT, "diff", "--name-status", "--no-renames", BASE, expected_head)
    need(sorted(changes.decode().splitlines()) ==
         sorted(["A\t" + R2_PATCH, "A\t" + SELF, "A\t" + WORKFLOW]),
         "candidate additive scope")
    need(git(ROOT, "status", "--porcelain", "--untracked-files=all") == b"",
         "dirty candidate checkout")
    for path, pin in {**INPUT_PINS, R2_PATCH: R2_BLOB}.items():
        data = git(ROOT, "show", "HEAD:" + path)
        need(blob(data) == pin and lf((ROOT / path).read_bytes()) == data,
             "input pin mismatch: " + path)
    emit("candidate_receipt", head=expected_head, base=BASE, upstream=UPSTREAM,
         input_count=len(INPUT_PINS), input_pins=INPUT_PINS, r2=R2_BLOB)


def checked_routes(root, lf):
    routes = route_blocks(root, lf)
    need({name: blob(text.encode()) for name, text in routes.items()} ==
         ROUTE_PINS, "route pin mismatch")
    return routes


def patch_stage(target, scope, patch, reverse, style, expected, env):
    lf = scope["lf"]
    for name in R2_BEFORE:
        path = target / name
        # Explicitly normalize only the two pinned files for Git apply.
        # Restore their original uniform raw newline convention afterwards.
        path.write_bytes(lf(path.read_bytes()))
    args = ["git", "apply"]
    if reverse:
        args.append("--reverse")
    for tail in (["--check", "-"], ["-"]):
        p = command(args + tail, target, env, timeout=60, payload=patch, capture=True)
        need(p.stdout == b"" and p.stderr == b"", "unexpected patch output")
    for name, pin in expected.items():
        path = target / name
        data = lf(path.read_bytes())
        need(blob(data) == pin, "common repair blob mismatch: " + name)
        if style[name]["crlf"]:
            data = data.replace(b"\n", b"\r\n")
        path.write_bytes(data)
        meta = raw_meta(path, lf)
        need(meta["mode"] == style[name]["mode"]
             and bool(meta["crlf"]) == bool(style[name]["crlf"]),
             "raw mode/newline drift")


def common_repair(target, scope, pristine, env):
    lf = scope["lf"]
    patch = git(ROOT, "show", "HEAD:" + R2_PATCH)
    style = {n: raw_meta(target / n, lf) for n in R2_BEFORE}
    need({n: m["blob_lf"] for n, m in style.items()} == R2_BEFORE,
         "R2 preimage mismatch")
    checked_routes(target, lf)
    patch_stage(target, scope, patch, False, style, R2_AFTER, env)
    forward = full_inventory(target)
    need(delta(pristine, forward) == set(R2_AFTER), "R2 forward footprint")
    post = {n: raw_meta(target / n, lf) for n in R2_AFTER}
    patch_stage(target, scope, patch, True, style, R2_BEFORE, env)
    inverse = full_inventory(target)
    need(inverse == pristine, "R2 inverse raw inventory mismatch")
    need({n: raw_meta(target / n, lf) for n in R2_BEFORE} == style,
         "R2 inverse raw receipt mismatch")
    patch_stage(target, scope, patch, False, style, R2_AFTER, env)
    need(full_inventory(target) == forward, "R2 reapply raw inventory mismatch")
    need({n: raw_meta(target / n, lf) for n in R2_AFTER} == post,
         "R2 reapply raw receipt mismatch")
    checked_routes(target, lf)
    emit("common_r2_receipt", before=style, after=post,
         pristine=digest(pristine), inverse=digest(inverse),
         forward=digest(forward), reapply=digest(forward))
    return forward


def prepare(target, scope, calculate, combined, env):
    command([sys.executable, "-B", ROOT / "tools/build_runtime.py",
             target, "--paired-wave-refresh"], ROOT, env, timeout=900)
    target = target.resolve(strict=True)
    need(git(target, "rev-parse", "HEAD").decode().strip() == UPSTREAM,
         "runtime revision mismatch")
    checked_git_config(target)
    lf = scope["lf"]
    for name, pin in APP_PINS.items():
        path, _ = raw_child(target, str(target / name))
        need(blob(lf(path.read_bytes())) == pin, "app/workspace source pin: " + name)
    pristine = full_inventory(target)
    historical = scope["source_inventory"](target)
    need(len(historical) == 192, "historical source roster count")
    for name, expected in {**EXPECTED, **scope["BEFORE"]}.items():
        need(blob(lf((target / name).read_bytes())) == expected,
             "prepared identity mismatch: " + name)
    # The builder's final diff --check already ran. Capture the baseline
    # diagnostics; no allowance for novel warnings from the R2 stage.
    baseline_check = command(["git", "diff", "--check"], target, env, capture=True)
    need(baseline_check.stdout == b"", "baseline diff stdout")
    before = common_repair(target, scope, pristine, env)
    originals = {n: (target / n).read_bytes() for n in scope["BEFORE"]}
    result, receipt = calculate(originals, combined, combined, combined)
    expected = scope["AFTER"] if combined else scope["BEFORE"]
    need(set(result) == set(expected)
         and all(blob(result[n]) == h for n, h in expected.items()),
         "selected postimage mismatch")
    wanted = set(expected) if combined else set()
    need(set(receipt["would_change"]) == wanted, "selection receipt mismatch")
    for name in sorted(wanted):
        path = target / name
        prior = raw_meta(path, lf)
        data = result[name]
        path.write_bytes(data.replace(b"\n", b"\r\n") if prior["crlf"] else data)
        after_meta = raw_meta(path, lf)
        need(after_meta["mode"] == prior["mode"] and
             bool(after_meta["crlf"]) == bool(prior["crlf"]),
             "selected raw mode/newline mismatch")
    after = full_inventory(target)
    need(delta(before, after) == wanted, "selected source footprint")
    for name, h in expected.items():
        need(blob(lf((target / name).read_bytes())) == h, "materialized selection mismatch")
    routes = checked_routes(target, lf)
    final_check = command(["git", "diff", "--check"], target, env, capture=True)
    need(final_check.stdout == b"" and final_check.stderr == baseline_check.stderr,
         "new or missing final Git diagnostics")
    need(full_inventory(target) == after, "source changed during diff check")
    emit("source_arm", arm="111" if combined else "000", changed=sorted(wanted),
         full_entries=len(after), full_digest=digest(after),
         tracked_nonignored_entries=len(scope["source_inventory"](target)),
         tracked_nonignored_digest=digest(scope["source_inventory"](target)),
         git_diff_stderr=final_check.stderr.decode("ascii", "strict"))
    return pristine, before, after, routes


def rust_command(kind, args):
    return ["rustup", "run", TOOLCHAIN, kind, *args]


def parse_native(output, row):
    n = len(row["names"])
    header = f"running {n} " + ("test" if n == 1 else "tests")
    expected = (rf"test result: ok\. {n} passed; 0 failed; 0 ignored; "
                rf"0 measured; {row['filtered']} filtered out; finished in [0-9]+\.[0-9]{{2}}s")
    state = 0
    names = []
    for line in output.splitlines():
        probe = line.strip()
        if re.match(r"^running\s+\d+\s+tests?\b", probe):
            need(state == 0 and line == header, "unexpected native header")
            state = 1
        elif re.match(r"^test\s+result\s*:", probe):
            need(state == 1 and re.fullmatch(expected, line) is not None
                 and sorted(names) == row["names"], "native aggregate/order")
            state = 2
        elif re.match(r"^test\s+\S+\s*\.{2,}", probe):
            m = re.fullmatch(r"test (\S+) \.\.\. ok", line)
            need(state == 1 and m is not None, "native record/order")
            names.append(m[1])
            need(len(names) <= n and m[1] in row["names"]
                 and len(set(names)) == len(names), "unexpected native name")
    need(state == 2 and sorted(names) == row["names"], "incomplete native transcript")
    return names


def native_suite(root, target, row, env, arm, ordinal):
    local = dict(env, **row["env"])
    args = ["test", "--locked", "-p", row["pkg"], "--lib"]
    if row["diag"]:
        args += ["--features", "diagnostics"]
    args += ["--target", TARGET, "--target-dir", str(target), row["filter"]]
    # Compiler diagnostics may be interleaved; parse every actual libtest
    # result record, reject contradictory summaries and non-ok named tests.
    result = subprocess.run(rust_command("cargo", args), cwd=root, env=local,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=1800)
    output = result.stdout.decode("utf-8", "backslashreplace")
    print(output, end="", flush=True)
    result.check_returncode()
    names = parse_native(output, row)
    emit("native_suite_receipt", arm=arm, ordinal=ordinal, args=args,
         requested={k: local.get(k) for k in CONFIG_KEYS},
         names=sorted(names), filtered=row["filtered"], exit=0)


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def eligible_binary(package, root, profile):
    need(profile in ("release", "diag"), "unexpected profile")
    manifest, _ = raw_child(root, package["manifest_path"])
    need(manifest == root / "apps/victory/Cargo.toml" and
         package["name"] == "victory" and package["version"] == "0.1.0",
         "unexpected package")
    need(set(package["features"]) == {"diagnostics"} and
         package.get("default_run") is None, "unexpected feature/default-run contract")
    need(package["features"]["diagnostics"] == [
         "victory-core/diagnostics", "victory-hle/diagnostics",
         "victory-loader/diagnostics", "victory-shader/diagnostics"],
         "diagnostic feature definition")
    features = ["diagnostics"] if profile == "diag" else []
    bins = [t for t in package["targets"] if "bin" in t["kind"]]
    need(len(bins) == 1 and bins[0]["name"] == EXPECTED_BIN,
         "unexpected declared binary roster")
    spec = bins[0]
    src, _ = raw_child(root, spec["src_path"])
    need(src == root / "apps/victory/src/main.rs" and
         spec["kind"] == ["bin"] and spec["crate_types"] == ["bin"] and
         not spec.get("required-features", []) and
         not spec.get("required_features", []),
         "unexpected binary target contract")
    return spec, features


def select_binary_receipt(objects, package_id, spec, features):
    finals = [i for i, obj in enumerate(objects)
              if obj.get("reason") == "build-finished"]
    need(finals == [len(objects) - 1] and
         objects[finals[0]].get("success") is True, "Cargo final receipt")
    matches = [obj for obj in objects[:-1]
               if obj.get("reason") == "compiler-artifact" and
               obj.get("package_id") == package_id and
               "bin" in obj.get("target", {}).get("kind", [])]
    need(len(matches) == 1, "incomplete/duplicate binary roster")
    obj = matches[0]
    actual = obj["target"]
    actual_features = obj.get("features")
    actual_profile = obj.get("profile")
    need(isinstance(actual_features, list)
         and all(isinstance(f, str) for f in actual_features)
         and sorted(actual_features) == features, "binary features")
    # Cargo 797e8a9bc machine_message::ArtifactProfile and compiler/mod.rs:
    # line-tables-only serializes as a string; diag inherits release.
    need(isinstance(actual_profile, dict)
         and set(actual_profile) == {"opt_level", "debuginfo", "debug_assertions",
                                     "overflow_checks", "test"}
         and actual_profile["opt_level"] == "3"
         and actual_profile["debuginfo"] == "line-tables-only"
         and all(actual_profile[k] is False for k in
                 ("debug_assertions", "overflow_checks", "test")),
         "binary Cargo profile")
    need(all(actual.get(k) == spec.get(k)
             for k in ("name", "kind", "crate_types", "src_path")) and
         obj.get("fresh") is False and
         isinstance(obj.get("executable"), str) and bool(obj["executable"]),
         "unexpected binary identity/feature/profile receipt")
    return obj


def cargo_output_stat(path):
    info = path.lstat()
    need(path.resolve(strict=True) == path and not path.is_symlink()
         and not path.is_junction()
         and not getattr(info, "st_file_attributes", 0) & 0x400,
         "nonordinary Cargo output")
    # This exception applies only to the exact Cargo-produced executable
    # and its verified same-profile deps alias, never to source or staging.
    need(stat.S_ISREG(info.st_mode) and info.st_ino != 0
         and info.st_size > 0 and info.st_nlink in (1, 2),
         f"unexpected Cargo output stat: mode={info.st_mode} nlink={info.st_nlink} size={info.st_size}")
    return info


def output_signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mode,
            info.st_nlink, info.st_mtime_ns)


def cargo_output(target, profile, value):
    need(profile in ("release", "diag"), "unexpected Cargo profile")
    path = Path(value)
    expected = target / TARGET / profile / "victory.exe"
    need(path.is_absolute() and ".." not in path.parts and path == expected,
         "unexpected Cargo executable path")
    ordinary(target, True)
    ordinary(target / TARGET, True)
    ordinary(expected.parent, True)
    info = cargo_output_stat(path)
    alias = None
    if info.st_nlink == 2:
        deps = expected.parent / "deps"
        ordinary(deps, True)
        matches = []
        for item in deps.iterdir():
            if item.name == "victory.exe" or re.fullmatch(r"victory-[0-9a-f]+\.exe", item.name):
                other = item.lstat()
                if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):
                    matches.append(item)
        need(len(matches) == 1, "missing or ambiguous Cargo deps hardlink")
        alias = matches[0]
        need(output_signature(cargo_output_stat(alias)) == output_signature(info),
             "Cargo deps alias stat mismatch")
    sha = file_hash(path)
    need(output_signature(cargo_output_stat(path)) == output_signature(info),
         "Cargo output changed while hashing")
    if alias is not None:
        need(file_hash(alias) == sha and
             output_signature(cargo_output_stat(alias)) == output_signature(info)
             and output_signature(cargo_output_stat(path)) == output_signature(info),
             "Cargo deps alias changed while hashing")
    return {"path": str(path), "alias": str(alias) if alias else None,
            "identity": [info.st_dev, info.st_ino], "size": info.st_size,
            "mode": info.st_mode, "nlink": info.st_nlink,
            "mtime_ns": info.st_mtime_ns, "sha256": sha}


def check_open_cargo(info, before):
    # CPython on Windows adds executable permission bits to path stat
    # based on .exe suffix; fstat has no filename. Compare the type and
    # identity metadata, not those synthetic permissions.
    need(stat.S_ISREG(info.st_mode)
         and [info.st_dev, info.st_ino] == before["identity"]
         and info.st_size == before["size"] and info.st_nlink == before["nlink"]
         and info.st_mtime_ns == before["mtime_ns"], "opened Cargo source identity mismatch")


def copy_cargo_output(target, profile, value, dest):
    before = cargo_output(target, profile, value)
    ordinary(dest.parent, True)
    with Path(before["path"]).open("rb") as src, dest.open("xb") as dst:
        check_open_cargo(os.fstat(src.fileno()), before)
        shutil.copyfileobj(src, dst, 1024 * 1024)
        check_open_cargo(os.fstat(src.fileno()), before)
    after = cargo_output(target, profile, value)
    need(after == before, "Cargo source changed during copy")
    copied, info = raw_child(dest.parent, str(dest))
    sha = file_hash(copied)
    need(info.st_size == before["size"] and sha == before["sha256"]
         and [info.st_dev, info.st_ino] != before["identity"]
         and output_signature(ordinary(copied, False)) == output_signature(info),
         "independent Cargo evidence copy mismatch")
    emit("cargo_output_provenance", profile=profile, output=before,
         independent_path=str(copied), independent_identity=[info.st_dev, info.st_ino],
         sha256=sha, size=info.st_size)
    return before, copied, info


def verify_cargo_origin(work, artifact):
    target = work / (artifact["arm"] + "-" + artifact["profile"])
    origin = artifact["cargo_output"]
    need(cargo_output(target, artifact["profile"], origin["path"]) == origin,
         "final Cargo origin drift")


def build_profile(root, target, profile, env, arm, source_digest):
    need(not target.exists(), "build target already exists")
    feature_args = ["--features", "diagnostics"] if profile == "diag" else []
    metadata = command(rust_command("cargo", ["metadata", "--locked", "--no-deps",
                       "--format-version", "1", *feature_args]),
                       root, env, capture=True)
    doc = json.loads(metadata.stdout)
    need(Path(doc["workspace_root"]) == root, "workspace identity")
    packages = [p for p in doc["packages"] if p["name"] == "victory"]
    need(len(packages) == 1 and packages[0]["id"] in doc["workspace_members"],
         "victory package identity")
    package = packages[0]
    spec, features = eligible_binary(package, root, profile)
    args = ["build", "--locked", "-p", "victory",
            "--release" if profile == "release" else "--profile"]
    if profile == "diag":
        args.append("diag")
    args += feature_args + ["--target", TARGET, "--target-dir", str(target),
                            "--message-format=json"]
    p = command(rust_command("cargo", args), root, env, capture=True)
    print(p.stderr.decode("utf-8", "backslashreplace"), flush=True)
    objects = [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
    obj = select_binary_receipt(objects, package["id"], spec, features)
    copy_root = target.parent / "verified-outputs"
    copy_root.mkdir(exist_ok=True)
    ordinary(copy_root, True)
    arm_root = copy_root / arm
    arm_root.mkdir(exist_ok=True)
    ordinary(arm_root, True)
    profile_root = arm_root / profile
    profile_root.mkdir()
    origin, path, info = copy_cargo_output(target, profile, obj["executable"],
                                           profile_root / "victory.exe")
    sha = origin["sha256"]
    artifact = {"name": EXPECTED_BIN, "arm": arm, "profile": profile,
                "source_digest": source_digest, "path": str(path), "sha256": sha,
                "size": info.st_size, "identity": [info.st_dev, info.st_ino],
                "features": features, "cargo_profile": obj["profile"],
                "cargo_output": origin}
    emit("binary_receipt", arm=arm, profile=profile, args=args,
         package=package["id"], declared_bins=[EXPECTED_BIN],
         source_digest=source_digest, artifacts=[artifact], toolchain=TOOLCHAIN,
         requested={k: env.get(k) for k in CONFIG_KEYS},
         effective_gameplay="not observed", configured_workers="not observed",
         started_workers="not observed")
    return [artifact]


def stage_manifest(work, artifacts, head, sources, env):
    expected = [(arm, profile) for arm in ("000", "111")
                for profile in ("release", "diag")]
    need([(a["arm"], a["profile"]) for a in artifacts] == expected,
         "final artifact roster/order")
    stage = work / "retained"
    stage.mkdir()
    records = []
    for artifact in artifacts:
        arm, profile = artifact["arm"], artifact["profile"]
        need(artifact["source_digest"] == sources[arm], "final source binding")
        rel = f"{arm}/{profile}/victory.exe"
        dest = stage / rel
        dest.parent.mkdir(parents=True)
        verify_cargo_origin(work, artifact)
        source, info = raw_child(work, artifact["path"])
        need([info.st_dev, info.st_ino] == artifact["identity"]
             and info.st_size == artifact["size"]
             and file_hash(source) == artifact["sha256"], "prestage artifact drift")
        with source.open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        verify_cargo_origin(work, artifact)
        staged, statinfo = raw_child(stage, str(dest))
        need(statinfo.st_size == artifact["size"]
             and file_hash(staged) == artifact["sha256"], "staged bytes mismatch")
        records.append({"path": rel, "arm": arm, "profile": profile,
                        "source_digest": sources[arm], "sha256": artifact["sha256"],
                        "size": artifact["size"], "features": artifact["features"],
                        "cargo_profile": artifact["cargo_profile"]})
    for row in records:
        staged, info = raw_child(stage, str(stage / row["path"]))
        need(info.st_size == row["size"] and file_hash(staged) == row["sha256"],
             "final staged drift")
    manifest = {"schema": 1, "head": head, "base": BASE, "upstream": UPSTREAM,
                "target": TARGET, "toolchain": TOOLCHAIN, "sources": sources,
                "requested": {k: env.get(k) for k in CONFIG_KEYS},
                "effective_gameplay": "not observed", "configured_workers": "not observed",
                "started_workers": "not observed", "rollback": "separate-unverified",
                "artifacts": records, "scope": "scratch-not-gameplay-freeze"}
    payload = (json.dumps(manifest, sort_keys=True, ensure_ascii=True, indent=2) + "\n").encode()
    path = stage / "manifest.json"
    with path.open("xb") as handle:
        handle.write(payload)
    need(path.read_bytes() == payload, "manifest readback")
    inv = full_inventory(stage)
    need({k for k,v in inv.items() if v[0] == "file"} ==
         {"manifest.json", *(r["path"] for r in records)}, "staged file roster")
    emit("retained_manifest", sha256=hashlib.sha256(payload).hexdigest(),
         size=len(payload), records=records)
    return hashlib.sha256(payload).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected-head", required=True)
    p.add_argument("--helper", type=Path, required=True)
    p.add_argument("--preview", type=Path, required=True)
    p.add_argument("--workspace", type=Path, required=True)
    a = p.parse_args()
    need(os.name == "nt" and sys.version_info >= (3, 12), "Windows Python 3.12+ only")
    work = a.workspace.absolute()
    need(work == work.resolve() and not work.exists() and
         not work.is_relative_to(ROOT) and not ROOT.is_relative_to(work),
         "fresh ordinary external workspace required")
    ordinary(work.parent, True)
    work.mkdir()
    git_config = work / "empty.gitconfig"
    with git_config.open("xb"):
        pass
    env = clean_env(git_config)
    bind_process_env(env)
    check_cargo_config(work, env)
    helper_root = a.helper.absolute()
    preview_root = a.preview.absolute()
    ordinary(helper_root, True)
    ordinary(preview_root, True)
    checked_git_config(helper_root)
    checked_git_config(preview_root)
    scope = helper(helper_root)
    calculate = scope["load_preview"](preview_root)
    verify_inputs(a.expected_head, scope["lf"])
    # Retain all outputs in the external scratch workspace; no install,
    # title launch, owner filesystem, or automatic deletion of receipts.
    rust = command(rust_command("rustc", ["--version", "--verbose"]),
                   work, env, capture=True).stdout.decode("ascii").splitlines()
    need(rust[0].startswith("rustc 1.98.1 ") and f"host: {TARGET}" in rust,
         "unexpected Rust toolchain")
    cargo = command(rust_command("cargo", ["--version"]), work, env,
                    capture=True).stdout.decode("ascii").strip()
    need(cargo.startswith("cargo 1.98.1 "), "unexpected Cargo toolchain")
    emit("toolchain_receipt", rust=rust, cargo=cargo,
         requested={k: env.get(k) for k in CONFIG_KEYS},
         effective_gameplay="not observed", configured_workers="not observed",
         started_workers="not observed")
    control = work / "control"
    candidate = work / "candidate"
    pristine0, common0, source0, routes0 = prepare(control, scope, calculate, False, env)
    pristine1, common1, source1, routes1 = prepare(candidate, scope, calculate, True, env)
    need(pristine0 == pristine1 and common0 == common1, "independent common mismatch")
    changed = delta(source0, source1)
    need(changed == {SHADOW, FORMATS} and routes0 == routes1,
         "cross-arm parity mismatch")
    nonselected = {n:v for n,v in source0.items() if n not in changed}
    need(nonselected == {n:v for n,v in source1.items() if n not in changed},
         "nonselected parity mismatch")
    emit("matched_source_receipt", control=digest(source0), candidate=digest(source1),
         nonselected=digest(nonselected), changed=sorted(changed), routes=ROUTE_PINS)
    artifacts = []
    for arm, root, source in (("000", control, source0), ("111", candidate, source1)):
        test_target = work / (arm + "-tests")
        need(not test_target.exists(), "test target not fresh")
        for ordinal, row in enumerate(PLAN, 1):
            native_suite(root, test_target, row, env, arm, ordinal)
            need(full_inventory(root) == source, "native suite source drift")
        for profile in ("release", "diag"):
            artifacts.extend(build_profile(root, work / (arm + "-" + profile),
                                           profile, env, arm, digest(source)))
            need(full_inventory(root) == source, "build source drift")
        emit("arm_complete", arm=arm, suites=len(PLAN),
             named_passes=sum(len(row["names"]) for row in PLAN), builds=2)
    need(len(artifacts) == 4 and
         len({tuple(identity) for a in artifacts
              for identity in (a["identity"], a["cargo_output"]["identity"])}) == 2 * len(artifacts)
         and len({a["path"] for a in artifacts}) == len(artifacts),
         "aliased build artifacts")
    for artifact in artifacts:
        verify_cargo_origin(work, artifact)
        path = Path(artifact["path"])
        info = ordinary(path, False)
        need([info.st_dev, info.st_ino] == artifact["identity"]
             and info.st_size == artifact["size"] and
             file_hash(path) == artifact["sha256"], "final artifact drift")
    need(full_inventory(control) == source0 and full_inventory(candidate) == source1,
         "final source drift")
    verify_inputs(a.expected_head, scope["lf"])
    manifest = stage_manifest(work, artifacts, a.expected_head,
                              {"000": digest(source0), "111": digest(source1)}, env)
    need(full_inventory(control) == source0 and full_inventory(candidate) == source1,
         "source changed during artifact staging")
    emit("matched_rehearsal_complete", arms=2, suites=54, named_passes=118,
         builds=4, manifest_sha256=manifest, scope="scratch-not-gameplay-freeze")


if __name__ == "__main__":
    main()
