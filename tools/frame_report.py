#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Summarize only numerical frame telemetry; never upload or echo source logs."""
import argparse
import json
from math import ceil, isfinite
from pathlib import Path
import re
from statistics import median

HOST_WAIT_WARNING = "host submission not waited for"
ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")

def host_wait_warning(line):
    return HOST_WAIT_WARNING in ANSI_ESCAPE.sub("", line)

def host_wait_evidence(report):
    """Allowlist numeric observed-line counts; never forward malformed payloads."""
    if "host_wait_warning_reports" not in report:
        return None, "missing"
    value = report["host_wait_warning_reports"]
    if type(value) is not int or value < 0:
        return None, "invalid"
    return value, "valid"

NUMBER = r"[0-9]+(?:\.[0-9]+)?"
PATTERN = re.compile(
    rf"(?P<fps>{NUMBER}) fps, (?P<frame>{NUMBER}) ms/frame "
    rf"\((?P<prepare>{NUMBER}) preparing: copies (?P<copy>{NUMBER}) ms "
    rf"(?P<copy_mb>{NUMBER}) MB, textures (?P<texture>{NUMBER}) ms (?P<texture_mb>{NUMBER}) MB; "
    rf"(?P<gpu>{NUMBER}) on the\s+GPU; (?P<back>{NUMBER}) copying back "
    rf"(?P<back_mb>{NUMBER}) MB\), (?P<draws>{NUMBER}) draws/frame, dropped (?P<dropped>{NUMBER}) "
    rf"without a host pipeline \((?P<compiling>[0-9]+) being made\)"
)

# Long-frame diagnostics are a separate population from interval summaries.
# Worker totals overlap; never present them as percentages of wall time.
REMAP_PATTERN = re.compile(
    rf"remapping: (?P<calls>{NUMBER}) calls (?P<total_ms>{NUMBER}) ms "
    rf"\((?P<reader_wait_ms>{NUMBER}) waiting for readers; of it the system's "
    rf"unmapping (?P<unmap_ms>{NUMBER}), its mapping (?P<map_ms>{NUMBER}), "
    rf"committing (?P<commit_ms>{NUMBER}), our own notes of the change "
    rf"(?P<notes_ms>{NUMBER}); (?P<views_cut>{NUMBER}) views cut, "
    rf"(?P<remapped_mb>{NUMBER}) MB of them mapped again"
    rf"(?:; (?P<reused>{NUMBER}) placeholders reused, (?P<fallbacks>{NUMBER}) reuse fallbacks)?\)"
)
REFRESH_RE = re.compile(rf"textures: refresh (?P<refresh_ms>{NUMBER}) ms \((?P<refresh_wait_ms>{NUMBER}) waiting for memory to hold still\)")
ALIAS_RE = re.compile(
    rf"page mappings of the title's queues per second: (?P<calls>{NUMBER}) calls for "
    rf"(?P<pages>{NUMBER}) pages, (?P<same>{NUMBER}) of them as they were, "
    rf"(?P<views>{NUMBER}) views mapped, (?P<ms>{NUMBER}) ms"
)

def numeric_match(pattern, line):
    match = pattern.search(line)
    return {k: float(v) for k, v in match.groupdict().items() if v is not None and isfinite(float(v))} if match else {}

def stats(rows):
    return {key: {"median": round(median(values), 3), "max": max(values), "samples": len(values)}
            for key in sorted({key for row in rows for key in row})
            if (values := [row[key] for row in rows if key in row])}


LONG_FRAME = re.compile(rf"\blong frame (?P<frame_number>[0-9]+) at {NUMBER} s: (?P<ms>{NUMBER}) ms \|")
OMITTED_LONG = re.compile(r"\blong frames: (?P<count>[0-9]+) more in this reading are not listed")

# The upstream framelog emits every rounded frame duration in a batch.
# Match the complete numeric payload and validate its declared count.
FRAME_BATCH = re.compile(
    rf"\bframe times: (?P<count>[0-9]+) frames in {NUMBER} s: shortest {NUMBER} ms, "
    rf"median {NUMBER}, longest {NUMBER}; (?P<long_count>[0-9]+) long \(over {NUMBER} ms, "
    rf"the usual frame of the last [0-9]+ being {NUMBER}\); each: (?P<each>[0-9 ]+)\s*$"
)

def frame_batch(line):
    match = FRAME_BATCH.search(line)
    if not match:
        return None
    values = [int(v) for v in match["each"].split()]
    if not values or len(values) != int(match["count"]) or int(match["long_count"]) > len(values):
        return None
    return values


# Pinned framelog::text emits these numeric groups in both usual (cohort
# mean) and selected long-frame lines. Independent groups allow absent
# fields without synthesizing zeros. No timestamped dependency trace exists.
USUAL_FRAME = re.compile(rf"\busual frame \(the mean of (?P<count>[0-9]+) not long\): (?P<ms>{NUMBER}) ms \|")
DETAIL_PATTERNS = {
    "presenting_thread": (
        re.compile(rf"render thread: ran (?P<render_cpu_ms>{NUMBER}) ms \(user {NUMBER}, kernel {NUMBER}\); in the present call (?P<present_ms>{NUMBER}) \(lines and settling (?P<present_settle_ms>{NUMBER}), copy and show (?P<present_show_ms>{NUMBER})\), in submit calls (?P<render_submit_ms>{NUMBER}), in list calls (?P<render_record_ms>{NUMBER}), paced (?P<render_pace_ms>{NUMBER})"),
    ),
    "overlapping_work": (
        re.compile(rf"submit thread: at work (?P<worker_wall_ms>{NUMBER}) ms \(user (?P<worker_user_ms>{NUMBER}), kernel (?P<worker_kernel_ms>{NUMBER})\); {NUMBER} submissions, preparing (?P<prepare_ms>{NUMBER}), waiting for the card (?P<card_wait_ms>{NUMBER}); copies (?P<copy_ms>{NUMBER}) ms {NUMBER} MB; copy-back (?P<copy_back_ms>{NUMBER}) ms {NUMBER} MB"),
        re.compile(rf"recording, all threads: (?P<all_record_ms>{NUMBER}) ms in {NUMBER} calls; all submit calls (?P<all_submit_ms>{NUMBER}) ms"),
        re.compile(rf"remapping: (?P<remap_calls>{NUMBER}) calls (?P<remap_ms>{NUMBER}) ms \((?P<remap_reader_wait_ms>{NUMBER}) waiting for readers(?:[;)]|$)"),
        REFRESH_RE,
        re.compile(rf"pipelines: {NUMBER} made, {NUMBER} loaded, (?P<pipeline_wait_ms>{NUMBER}) ms waited"),
        re.compile(rf"process: (?P<process_user_ms>{NUMBER}) user (?P<process_kernel_ms>{NUMBER}) kernel ms"),
    ),
    "gpu_delayed": (
        re.compile(rf"card: idle (?P<idle_ms>{NUMBER}) ms \((?P<idle_behind_ms>{NUMBER}) behind us\); by its own clock, of the lists of a moment ago: our send-and-hash lists (?P<sync_ms>{NUMBER}) ms in {NUMBER}, our compare lists (?P<compare_ms>{NUMBER}) ms in {NUMBER}, all other lists (?P<other_ms>{NUMBER}) ms in {NUMBER}"),
    ),
    "storage": (
        re.compile(rf"disk: (?P<reads>{NUMBER}) reads (?P<destination_mb>{NUMBER}) MB (?P<worker_ms>{NUMBER}) worker ms"),
    ),
}


def detail_values(line):
    groups = {}
    for group, patterns in DETAIL_PATTERNS.items():
        values = {}
        for pattern in patterns:
            values.update(numeric_match(pattern, line))
        groups[group] = values
    return groups


def detail_stats(rows, usual=False):
    result = {}
    for group in DETAIL_PATTERNS:
        keys = sorted({key for _, values in rows for key in values[group]})
        metrics = {}
        for key in keys:
            samples = [(weight, values[group][key]) for weight, values in rows if key in values[group]]
            represented = sum(weight for weight, _ in samples)
            metrics[key] = {
                "records": len(samples),
                "represented_frames": represented,
                **({"weighted_mean": round(sum(weight * value for weight, value in samples) / represented, 3)}
                   if usual else {"median": median([value for _, value in samples]),
                                  "max": max(value for _, value in samples)}),
            }
        result[group] = metrics
    return result


def critical_evidence(usual, long, expected_usual, expected_long, unanchored, rejected):
    return {
        "critical_path_status": "not attributable from aggregate counters",
        "expected_usual_frames": expected_usual,
        "represented_usual_frames": sum(weight for weight, _ in usual),
        "expected_long_frames_in_batches": expected_long,
        "listed_long_frame_records": len(long),
        "unanchored_detail_records": unanchored,
        "rejected_detail_records": rejected,
        "usual_frame_cohort_means": detail_stats(usual, usual=True),
        "selected_long_frames": detail_stats(long),
        "note": "Present subfields are nested; presenting-thread CPU, calls, pacing, worker and process totals can overlap. GPU list timings arrive later and cannot be assigned to this frame. Storage worker ms are aggregate service time, not wall time or queue latency. Usual cohorts are weighted by their represented frame count; long frames are selected and may be omitted. No totals, exclusive percentages, or bottleneck ranking are inferred. Missing fields have no metric.",
    }


def percentile(values, fraction):
    """Nearest rank, on the supplied sample population only."""
    return ordered_percentile(sorted(values), fraction)


def ordered_percentile(ordered, fraction):
    """Nearest rank of a population already sorted in ascending order."""
    return ordered[max(0, ceil(len(ordered) * fraction) - 1)] if ordered else None


def slowest_one_percent(ordered, invalid_batches):
    """Reciprocal mean of the slowest ceil(N/100) rounded present durations."""
    unavailable = {"tail_samples": None, "tail_duration_ms": None,
                   "approx_present_fps": None}
    if invalid_batches:
        return {"status": "invalid_batches", **unavailable}
    n = len(ordered)
    if n < 100:
        return {"status": "insufficient_samples", **unavailable}
    k = (n + 99) // 100
    tail_ms = sum(ordered[-k:])
    return {"status": "available" if tail_ms > 0 else "zero_duration",
            "tail_samples": k, "tail_duration_ms": tail_ms,
            "approx_present_fps": round(1000 * k / tail_ms, 3)
            if tail_ms > 0 else None}

# Cumulative power-of-two counters, not per-frame samples. Keep only
# numeric allowlisted fields; output the latest observed record, not sums.
COUNTERS = {
    "mapping diff totals": ("calls", "saved", "mapped", "scatter"),
    "texture short-lock totals": ("calls", "bytes", "copy_us", "unlocked_us", "retries"),
    "unchanged physical mapping requests skipped": ("count",),
    "mapping diff run totals": ("runs", "pages"),
    "texture view estimate hits": ("hits",),
    "alias direct run totals": ("attempts", "hits"),
    "scatter lock batch totals": ("batches", "pages", "failures"),
    "exact placeholder totals": ("attempts", "hits"),
}
def update_counters(latest, line, quality=None):
    for message, fields in COUNTERS.items():
        if message not in line:
            continue
        record = (quality.setdefault(message, {"valid_records": 0, "invalid_records": 0,
                                               "nonmonotonic_records": 0})
                  if quality is not None else None)
        values = {}
        for field in fields:
            matches = re.findall(rf"(?:^|\s){field}=([0-9]+)(?=\s|$)", line)
            if len(matches) == 1:
                values[field] = int(matches[0])
        if len(values) != len(fields):
            if record is not None:
                record["invalid_records"] += 1
            continue
        if record is not None:
            record["valid_records"] += 1
            previous = latest.get(message)
            if previous and any(values[key] < previous[key] for key in fields):
                record["nonmonotonic_records"] += 1
        latest[message] = values


# Review-only AI2 dirty_observe_v1 schema (#28 41e4cbf5).
# Each absolute cap is independent; concurrent relaxed reads are not a
# coherent row and do not support cross-field checks or ratios.
DIRTY_MARKER = re.compile(r"(?:^|\s)dirty_observe_v1(?=\s|$)")
DIRTY_FIELDS = ("path", "samples", "bytes", "chunks", "unequal")
DIRTY_CAPS = (2, 4096, 268435456, 65536, 65536)


def update_dirty_observation(report, line):
    markers = list(DIRTY_MARKER.finditer(line))
    if not markers:
        return
    report["message_lines"] += 1
    if len(markers) != 1:
        report["invalid_records"] += 1
        return
    payload = line[markers[0].end():].split()
    fields = {}
    for token in payload:
        key, sep, raw = token.partition("=")
        # Only the exact proposed numeric payload; fail closed on extras.
        if (not sep or key not in DIRTY_FIELDS or key in fields
                or not re.fullmatch(r"[0-9]{1,10}", raw)):
            report["invalid_records"] += 1
            return
        fields[key] = int(raw)
    if (len(fields) != len(DIRTY_FIELDS) or
            any(fields[k] > cap for k, cap in zip(DIRTY_FIELDS, DIRTY_CAPS))):
        report["invalid_records"] += 1
        return
    path = str(fields.pop("path"))
    row = report["paths"].setdefault(path, {
        "valid_records": 0, "descending_records": 0, "latest": None})
    old = row["latest"]
    if old is not None and any(fields[k] < old[k] for k in fields):
        row["descending_records"] += 1
    row["valid_records"] += 1
    row["latest"] = fields


# AI2 #37: failure-only diagnostic, bounded per-phase storage.
LIBRARY_INIT_MARKER = re.compile(r"(?:^|\s)pipeline_library_init_v1(?=\s|$)")
LIBRARY_INIT_PAYLOAD = re.compile(r"\s+phase=([0-2])\s+hresult=(-?[0-9]{1,10})\s*$")


def update_library_init(report, line):
    markers = list(LIBRARY_INIT_MARKER.finditer(line))
    if not markers:
        return
    report["message_lines"] += 1
    payload = LIBRARY_INIT_PAYLOAD.fullmatch(line[markers[0].end():]) if len(markers) == 1 else None
    if payload is None or not -(2**31) <= int(payload[2]) <= 2**31-1:
        report["invalid_records"] += 1
        return
    row = report["phases"].setdefault(payload[1], {"valid_records": 0, "latest_hresult": None})
    row["valid_records"] += 1
    row["latest_hresult"] = int(payload[2])


# Pinned victory-gpu pipeline.rs translation Err warning. Only count lines;
# shader identities, error payloads and raw text never leave the parser.
SHADER_DROP_WARNING = "shader does not translate; its pipelines' draws are dropped"


def summarize(lines, skip=0, skip_frame_batches=0, target_fps=10):
    if not isfinite(target_fps) or not 0.001 <= target_fps <= 10000:
        raise ValueError("target_fps must be finite and between 0.001 and 10000")
    if skip < 0 or skip_frame_batches < 0:
        raise ValueError("warmup counts must be nonnegative")
    target_ms = 1000 / target_fps
    rows = []
    seen = invalid_intervals = skipped_intervals = 0
    shader_drop_warning_lines = 0
    host_wait_warning_reports = 0
    dirty_observation = {"message_lines": 0, "invalid_records": 0, "paths": {}}
    library_init = {"message_lines": 0, "invalid_records": 0, "phases": {}}
    remaps, aliases, long_frames = [], [], []
    omitted_long = 0
    cumulative = {}
    counter_quality = {}
    individual_frames = []
    batches_seen = invalid_batches = 0
    detail_active = False
    detail_header_seen = False
    usual_details, long_details = [], []
    expected_usual = expected_long = unanchored = rejected = 0
    usual_remaining = long_remaining = 0
    seen_long_numbers = set()
    for line in lines:
        if host_wait_warning(line):
            host_wait_warning_reports += 1
        if SHADER_DROP_WARNING in line:
            shader_drop_warning_lines += 1
        update_dirty_observation(dirty_observation, line)
        update_library_init(library_init, line)
        update_counters(cumulative, line, counter_quality)
        if "frame times:" in line:
            detail_header_seen = True
            detail_active = False
            batch = frame_batch(line)
            if batch is None:
                invalid_batches += 1
            else:
                batches_seen += 1
                if batches_seen > skip_frame_batches:
                    individual_frames.extend(batch)
                    detail_active = True
                    long_count = int(FRAME_BATCH.search(line)["long_count"])
                    expected_long += long_count
                    expected_usual += len(batch) - long_count
                    usual_remaining = len(batch) - long_count
                    long_remaining = min(long_count, 8)  # pinned LONG_MOST
                    seen_long_numbers.clear()
        usual_match = USUAL_FRAME.search(line)
        long_match = LONG_FRAME.search(line)
        if usual_match or long_match:
            if detail_active:
                if usual_match:
                    count = int(usual_match["count"])
                    if count == usual_remaining and count > 0:
                        usual_details.append((count, detail_values(line)))
                        usual_remaining = 0
                    else:
                        rejected += 1
                elif long_match:
                    number = int(long_match["frame_number"])
                    if long_remaining > 0 and number not in seen_long_numbers:
                        long_details.append((1, detail_values(line)))
                        seen_long_numbers.add(number)
                        long_remaining -= 1
                    else:
                        rejected += 1
            elif not detail_header_seen:
                unanchored += 1
        if seen >= skip:
            long = LONG_FRAME.search(line)
            if long:
                long_frames.append(float(long["ms"]))
            omitted = OMITTED_LONG.search(line)
            if omitted:
                omitted_long += int(omitted["count"])
            remap = numeric_match(REMAP_PATTERN, line)
            if remap:
                remap.update(numeric_match(REFRESH_RE, line))
                remaps.append(remap)
            alias = numeric_match(ALIAS_RE, line)
            if alias:
                aliases.append(alias)
        match = PATTERN.search(line)
        if match or re.search(r"\bfps,\s.*\bms/frame\b", line):
            seen += 1
            row = {key: float(value) for key, value in match.groupdict().items()} if match else {}
            valid = bool(row) and row["frame"] > 0 and all(isfinite(v) for v in row.values())
            if seen <= skip:
                skipped_intervals += 1
            elif valid:
                rows.append(row)
            else:
                invalid_intervals += 1
    # Sample order is no longer needed; reuse one sort for all tail metrics.
    individual_frames.sort()
    total_frame_ms = sum(individual_frames)
    actual = {
        "samples": len(individual_frames),
        "duration_ms_rounded_samples": total_frame_ms,
        "approx_present_fps": round(1000 * len(individual_frames) / total_frame_ms, 3) if total_frame_ms else None,
        "frames_within_target_ms": sum(ms <= target_ms for ms in individual_frames),
        "batches_skipped": min(batches_seen, skip_frame_batches),
        "batches_used": max(0, batches_seen - skip_frame_batches),
        "invalid_batches": invalid_batches,
        "frame_ms_percentiles": {f"p{p}": ordered_percentile(individual_frames, p / 100) for p in (50, 90, 95, 99)},
        "max_ms": individual_frames[-1] if individual_frames else None,
        "slowest_one_percent": slowest_one_percent(individual_frames, invalid_batches),
        "note": "Individual present-to-present durations rounded to integer milliseconds. Approximate present FPS is sample count divided by the sum of rounded durations, not verified visible gameplay FPS. Independent of interval warmup and drop counts. Slowest-one-percent FPS is the reciprocal mean of the slowest ceil(N/100) rounded durations (minimum 100 samples); unavailable for invalid batches or zero tail duration, not a gameplay acceptance metric.",
    }
    detailed = {"individual_frame_times": actual,
                "shader_translation_drop_warning_lines": shader_drop_warning_lines,
                "host_wait_warning_reports": host_wait_warning_reports,
                "host_wait_warning_note": "Observed matching lines across all supplied input, including warmup. Zero is not proof of successful retirement; unchecked OS wait results and semantic delivery are not covered. Not a submission count or failure rate.",
                "dirty_observation": dirty_observation,
                "pipeline_library_init": library_init,
                "pipeline_library_init_note": "Diagnostic-only failure records, including warmup. Phase 0 Device1 query, 1 empty library creation, 2 Library1 query. Latest signed i32 code per phase; missing phase unavailable, absence not success. No driver cause or cache behavior inferred.",
                "dirty_observation_note": "Diagnostic only, all supplied lines including warmup. Paths 0/1/2 have independent cumulative snapshots, not coherent or exhaustive samples. Missing paths unavailable; slice-relative chunks are not unique backing pages, unequal is not GPU-only dirtiness. No ratios, deltas, sums, bandwidth or skip eligibility.",
                "shader_translation_warning_note": "Known pinned warning message lines in the entire supplied log, including warmup. Not unique shaders, executed draws, or exit cause. Zero means no matching message observed, not proven translation success.", "latest_cumulative_counters": cumulative,
                "cumulative_counter_observations": counter_quality,
                "cumulative_counter_note": "Latest observed sampled process totals, including warmup; not exact window totals. Missing records are unknown. Nonmonotonic observations may reflect reset or concurrent log order. Scatter batches/pages/failures are logical operations, not host syscalls.",
                "critical_path_evidence": critical_evidence(usual_details, long_details, expected_usual, expected_long, unanchored, rejected),
                "interval_sample_quality": {"seen": seen, "skipped": skipped_intervals,
                    "invalid_after_warmup": invalid_intervals, "used": len(rows)},
                "long_frame_samples": len(remaps), "long_frame_remapping": stats(remaps),
                "alias_rate_samples": len(aliases), "alias_rates_per_second": stats(aliases),
                "reported_long_frames": {"samples": len(long_frames), "max_ms": max(long_frames, default=None),
                    "omitted_count": omitted_long, "note": "Selected slow frames only; not a full distribution."}}
    if not rows:
        return {"samples": 0, "status": "no matching positive frame-time samples", **detailed}
    med = {key: round(median(row[key] for row in rows), 3) for key in rows[0]}
    # Do not round a positive sub-millisecond median to zero before comparison.
    med["frame"] = median(row["frame"] for row in rows)
    frame = med["frame"]
    return {
        "samples": len(rows),
        **detailed,
        "intervals_meeting_target_without_reported_drops": sum(row["frame"] <= target_ms and row["dropped"] == 0 and row["compiling"] == 0 for row in rows),
        "median_reported_interval": med,
        "reported_interval_frame_ms_percentiles": {f"p{p}": percentile([row["frame"] for row in rows], p / 100) for p in (50, 90, 95, 99)},
        "fps_milestones": {str(fps): {"intervals": sum(row["frame"] <= 1000 / fps for row in rows),
            "without_reported_drops_or_pending": sum(row["frame"] <= 1000 / fps and row["dropped"] == 0 and row["compiling"] == 0 for row in rows)} for fps in (5, 10, 20, 30, 60)},
        "target_fps": target_fps,
        "target_frame_ms": round(target_ms, 6),
        "frame_ms_above_target": round(max(0, frame - target_ms), 3),
        "intervals_at_or_below_target": sum(row["frame"] <= target_ms for row in rows),
        "intervals_with_dropped_draws": sum(row["dropped"] > 0 for row in rows),
        "note": "Interval averages, not per-frame percentiles; stage timings can overlap. Visual correctness must be verified separately."
    }

def compare(baseline, candidate):
    """Compare independent interval and individual-frame populations."""
    a, b = (report.get("median_reported_interval") for report in (baseline, candidate))
    base_frames, cand_frames = (report["individual_frame_times"] for report in (baseline, candidate))
    intervals = bool(a and b)
    frame_samples = bool(base_frames["samples"] and cand_frames["samples"]
                         and base_frames["duration_ms_rounded_samples"]
                         and cand_frames["duration_ms_rounded_samples"])
    if not intervals and not frame_samples:
        return {"status": "insufficient samples"}
    interval_clean = intervals and not any(
        report.get("interval_sample_quality", {}).get("invalid_after_warmup", 0)
        for report in (baseline, candidate))
    frame_clean = frame_samples and not any(
        frames["invalid_batches"] for frames in (base_frames, cand_frames))
    ratio = (cand_frames["samples"] * base_frames["duration_ms_rounded_samples"]
             / (base_frames["samples"] * cand_frames["duration_ms_rounded_samples"])
             if frame_clean else None)
    return {
        "status": "both populations available" if interval_clean and frame_clean else "partial samples",
        "baseline_approx_present_fps": base_frames["approx_present_fps"],
        "candidate_approx_present_fps": cand_frames["approx_present_fps"],
        "approx_present_fps_ratio": round(ratio, 3) if ratio is not None else None,
        "baseline_individual_frame_samples": base_frames["samples"],
        "candidate_individual_frame_samples": cand_frames["samples"],
        "baseline_invalid_frame_batches": base_frames["invalid_batches"],
        "candidate_invalid_frame_batches": cand_frames["invalid_batches"],
        "baseline_frame_ms_percentiles": base_frames["frame_ms_percentiles"],
        "candidate_frame_ms_percentiles": cand_frames["frame_ms_percentiles"],
        "baseline_samples": baseline["samples"],
        "candidate_samples": candidate["samples"],
        "interval_comparison_usable": interval_clean,
        "individual_comparison_usable": frame_clean,
        "median_frame_ms_delta": round(b["frame"] - a["frame"], 3) if interval_clean else None,
        "median_frame_speedup": round(a["frame"] / b["frame"], 3) if interval_clean else None,
        "median_copy_back_mb_delta": round(b["back_mb"] - a["back_mb"], 3) if interval_clean else None,
        "median_dropped_draws_delta": round(b["dropped"] - a["dropped"], 3) if interval_clean else None,
        "candidate_clean_target_intervals": candidate.get("intervals_meeting_target_without_reported_drops"),
        "note": "Same scene, settings and warmup required; missing or malformed populations are not zero. Individual durations are rounded. No reported drops does not establish correct rendering."
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--baseline", type=Path, help="optional comparison log for the same workload")
    parser.add_argument("--skip", type=int, default=0, help="ignore initial matching FPS intervals")
    parser.add_argument("--skip-frame-batches", type=int, default=0, help="independently ignore initial detailed frame batches")
    parser.add_argument("--target-fps", type=float, default=10, help="frame budget target (use 30 for the roadmap goal)")
    args = parser.parse_args()
    if not isfinite(args.target_fps) or not 0.001 <= args.target_fps <= 10000:
        parser.error("--target-fps must be finite and between 0.001 and 10000")
    if args.skip < 0 or args.skip_frame_batches < 0:
        parser.error("warmup counts must be nonnegative")
    try:
        with args.log.open(encoding="utf-8", errors="replace") as handle:
            report = summarize(handle, args.skip, args.skip_frame_batches, args.target_fps)
        if args.baseline:
            with args.baseline.open(encoding="utf-8", errors="replace") as handle:
                report["comparison"] = compare(summarize(handle, args.skip, args.skip_frame_batches, args.target_fps), report)
    except OSError:
        print(json.dumps({"samples": 0, "status": "log unavailable"}))
        return 1
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["samples"] or report["individual_frame_times"]["samples"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
