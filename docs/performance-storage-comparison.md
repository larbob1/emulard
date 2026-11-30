# P23 — DirectStorage worker comparison (prepared, unmeasured)

The paired-wave worker-cap patch uses `VICTORY_DISK_WORKERS`. Unset preserves automatic sizing. Positive caps are limited to available logical parallelism; invalid/zero settings fall back to automatic. Verify actual started workers from the numeric startup records; a requested cap is not a measurement. Do not alter runtime code, thread affinity, shader worker caps or correctness guards for this test.

## Matched trial matrix

Use the same known-good diagnostic runtime revision, machine, OS/Proton version, resolution, scene, route, cache state and logging configuration. Run Windows and Proton separately. Keep captures off. Record warmup and wall-clock duration; use at least three independent repeats per setting and rotate order (auto/2/4, 2/4/auto, 4/auto/2). Cold-cache loading is a separate workload from warm scene traversal; keep cache conditions identical within a comparison. Exit normally and keep raw logs local.

| Setting | Flag | Required validation |
| --- | --- | --- |
| Automatic | unset | Actual configured and started worker count |
| Two | `VICTORY_DISK_WORKERS=2` | Actual count; no stalled requests or visible regression |
| Four | `VICTORY_DISK_WORKERS=4` | Actual count; same correctness checks |

Keep `VICTORY_FRAME_LOG=1` and the same diagnostic log level in all runs. The pinned `dstorage.rs::Lanes::count` emits debug-level `dstorage: last ... s` summaries after completed requests. Enable the runtime's existing debug logging mechanism if supported, consistently across all runs. Confirm the lines exist locally; do not enable request/file traces, which may expose private data. The new parser consumes the existing plain-text tracing fields; actual live format has not been validated here. Do not change shared logging/build scripts without coordinator approval.

## Local reports

```sh
python3 tools/benchmark_pairs.py --pair auto-1.log two-1.log --pair auto-2.log two-2.log --pair auto-3.log two-3.log --skip 5 --skip-frame-batches 1 --target-fps 30
python3 tools/storage_report.py two-1.log --baseline auto-1.log --skip 1
```

Repeat for cap 4 and the other matched pairs. Exclusions are independent sample counts, not an exact synchronized wall-clock cutoff. Use equal, explicitly documented warmup; if logs do not cover the same scene/time, reject the comparison. Add `--visible-scene-confirmed` only after the operator has verified full scene rendering in every run. Keep distinct logs even when running the same setting twice.

Record per trial: revision, actual worker count, correct visible frames / elapsed wall seconds, p50/p95/p99, reported drops/pending pipelines, approximate present rate, storage finished requests, weighted destination throughput, busy/reading worker averages, staging waits, waiting queue snapshots, CPU/GPU utilization, RAM/VRAM, crashes and request completion/error evidence. Storage rate windows are activity-only and rounded, can omit idle/trailing periods, and count completed requests even if they failed. Queue snapshots do not prove starvation duration; request/service/queue latency and successful-byte throughput need separate runtime instrumentation or platform telemetry. Worker time is aggregate and must not be added to frame duration.

## Interpreting worker-start evidence (D34 documentation clarification)

The pinned scheduler counts successful thread-spawn returns in its `dstorage: workers` message. This is not a worker-entered, alive or healthy count. The worker-cap preparer emits a separate `dstorage: worker configuration` message with configured and automatic counts. Record the requested setting separately; neither a cap nor the configured count alone establishes actual concurrency.

The existing report's `worker_configuration_verified` means one valid configuration record and one numeric start record with a positive successful-spawn count no greater than configured. A partial start (positive but smaller than configured) can still yield an exploratory activity-window ratio. Full successful spawn count is also not a health certificate. Zero starts are retained as numeric zero and suppress the comparison; missing, malformed or duplicate start records yield an unknown count, and invalid or duplicate configuration records prevent verification. A count greater than configured is invalid. The parser does not validate record chronology or independently prove single-process provenance; ambiguous combined markers can be accepted by the current parser. A zero-start receipt accompanied by positive completed-request windows merits a provenance check, not a claim of observed startup failure or successful I/O.

When interpreting a comparison, distinguish requested settings, configured counts, successful-spawn counts and the actual workload. If two arms have the same successful-spawn count, the logs have not demonstrated a worker-count contrast even if the requested caps differ. Partial startup or ambiguous provenance warrants an explicit qualification of the diagnostic ratio rather than attributing a speed change to the requested cap. Retain the activity-window data separately from these qualifications; missing windows are not zero throughput. No report field, parser rule, acceptance threshold, worker policy or readiness gate is changed by this clarification.

## Acceptance and next action

No measured result yet. Do not select a cap merely because it increases destination MB/s. Require safe completion, no visual regressions, repeatable frame-time improvement and no regression in the reference workload. Report any missing sample windows explicitly; if debugging overhead materially changes the workload, repeat timing with matched lower-volume logging. Compare actual results with the coordinator before requesting new instrumentation or changing defaults. P23 remains open until owner-run measurements and correctness evidence are available.

## D17 bounded #29 physical-page lookup comparison

The coordinator permits a conditional protected same-settings #29 test
only after the frozen #18 control and host recovery. Keep the existing
165s ceiling and earlier stop conditions; no repeated retries at RAM limit.
Do not vary worker caps when comparing VICTORY_STORAGE_PAGE_LOOKUP=0/1.
Generic DirectStorage activity does not prove that the changed physical-page
lookup ran: pinned into_destination calls page_window on physical destinations
and queries pages_known on exhausted retry; ordinary successful physical writes
may not log a dedicated marker. The parser now counts exact known retry-success,
retry-exhausted, physical-write-failure and early/half-full queue messages
across all supplied lines including skipped warmup. Queue messages alone
are not proof of a completed physical write. Counts are message lines, not
unique requests; exhausted and failure lines may describe the same request.
No offsets, page identifiers or raw data leave the report. Missing markers
are not evidence of no failures, and never certify fast-path coverage.
Observed exhausted retries or physical write failure suppress throughput
ratios; both sides need positive finished-request counts and valid windows.
CLI rejects repeated paths or identical normalized decoded log contents,
including newline conversions; common concurrent file changes are refused.
Distinct contents do not prove independent trials or matched workloads.
No path-execution proof without separate reviewed instrumentation. This is
an exploratory control, not a gameplay acceptance or a new launch approval.
