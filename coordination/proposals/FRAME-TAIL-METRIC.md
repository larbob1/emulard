# P02/P03/P20 — Slowest-one-percent presentation diagnostic

Static proposal, not registered or executed. Review base:
reliability d0c19bf39f76ffb6c89bb04fb3981d3ec047a970,
tools/frame_report.py blob 269662dd42f468ad8d71477e7988c3de182f2696,
tools/benchmark_pairs.py blob b2a7136d0dca04bd2091dd30a3af9e6a3e1d4e30.
The current individual_frame_times report includes sample count,
rounded duration sum, approximate presentation rate and p50/90/95/99,
but no explicit slowest-1% mean-rate diagnostic. The current M5
acceptance gate is unchanged: owner-attested displayed FPS, correctness,
trial duration, p95/p99, and existing complete evidence requirements.

## Definition and proposed implementation

For N >= 100 valid individual rounded present durations in the selected
post-warmup population, choose K = ceil(N/100), sum the K largest
durations S, and report 1000*K/S FPS if S > 0. This is reciprocal
mean duration of the slowest 1% (rounded sample count), not the
reciprocal p99, not the arithmetic mean of instantaneous FPS, and not
independently measured visible gameplay. For fewer than 100 frames,
zero tail duration, or any invalid batch, return unavailable with a
fixed reason. Preserve existing invalid-batch semantics, including
invalid batches encountered before the warmup cutoff. Missing whole
records cannot be detected by this metric.

Proposed pure helper for the already validated internal integer sample
population (review text only; no executable file or invocation):

```python
def slowest_one_percent(frames, invalid_batches):
    if invalid_batches:
        return {"status": "invalid_batches", "tail_samples": None,
                "tail_duration_ms": None, "approx_present_fps": None}
    n = len(frames)
    if n < 100:
        return {"status": "insufficient_samples", "tail_samples": None,
                "tail_duration_ms": None, "approx_present_fps": None}
    k = (n + 99) // 100
    tail_ms = sum(sorted(frames)[-k:])
    return {"status": "available" if tail_ms > 0 else "zero_duration",
            "tail_samples": k, "tail_duration_ms": tail_ms,
            "approx_present_fps": round(1000 * k / tail_ms, 3)
            if tail_ms > 0 else None}
```

Add an optional nested slowest_one_percent field under
individual_frame_times in summarize. Do not reinterpret old reports
without the field as zero, and do not change the current compare or
milestone gating. benchmark_pairs already carries both individual
reports; per-trial fields stay separate; do not pool trials or use
the ratio of rounded display values. If implementation is accepted,
reuse an already sorted frame population for percentile and tail
statistics rather than adding an extra sort; measure any offline
reporting overhead separately. No gameplay/runtime hot-path work.

## Paper regression cases (not executed)

| Samples | Expected |
| --- | --- |
| 99 frames of 33 ms | insufficient_samples, rate null |
| 100 frames of 33 ms | K=1, S=33, 30.303 FPS |
| 99 frames of 33 ms plus one 100 ms frame | K=1, S=100, 10 FPS |
| 99 frames of 33 ms plus 100 and 200 ms | K=2, S=300, 6.667 FPS |
| 100 frames of 0 ms | zero_duration, rate null |
| 100 valid frames and one invalid batch | invalid_batches, rate null |
| 100 retained frames plus an excluded warmup batch | retained population only |
| Same valid multiset with different sample order | identical result |
| Existing report with metric absent | unknown, not zero |

The 99*33 + 100 ms case illustrates why a near-30 average can hide
a 100 ms hitch; it is a fictional sample, not an Emulard benchmark.
The 101-frame case distinguishes reciprocal mean from p99 and
instantaneous-rate averaging. Validate JSON finite-or-null output,
all existing report keys and acceptance tests unchanged, and compare
raw exact counts across equivalent permutations. No raw log text,
paths, private identifiers or title assets in output.

## Review and disposition

Requires exact reliability-owner/coordinator review (a unified-session
self-review is not independent concurrence), separately permitted
implementation branch and test execution if needed. No upstream source,
native build, CI trigger, local gameplay, acceptance or merge approval
is requested or implied. Existing D27/D35 safeguards remain intact.
