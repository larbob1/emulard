# Unified reporting regression scope — proposed, not authorized

2026-12-04. Exact reliability baseline d0c19bf39f76ffb6c89bb04fb3981d3ec047a970. Four independent
review branches; no composition or merge. Current D27/D35 holds remain.
This document is a manifest, not a test receipt or authorization.

## Immutable candidates

- TECH-001 frame: `d06ce3325fbc58800745342133d5e96b78f54302`
- TECH-002 memory: `7a6cead0ea7b24ad76a5e6f8029d2798dbc29395`
- TECH-003 trace: `ac05092834c482884b8dcaf3b85d6b1f45224025`
- TECH-004 storage: `2a6587dc2fae22172789dd0bf5c9e4763148208d`

## Exact dependency closure

| Group | File | Baseline Git blob | Candidate Git blob |
| --- | --- | --- | --- |
| TECH-001 frame | tools/frame_report.py | 269662dd42f468ad8d71477e7988c3de182f2696 | b837bc983b3820de526b54ab154594d1609baaea |
| TECH-001 frame | tools/benchmark_pairs.py | b2a7136d0dca04bd2091dd30a3af9e6a3e1d4e30 | b2a7136d0dca04bd2091dd30a3af9e6a3e1d4e30 |
| TECH-001 frame | tools/test_frame_report.py | c288b828b3a5bc41351468a201454f3598a2af3d | 3df78c7bff7a3281498e594de45cacd2978ae413 |
| TECH-001 frame | tools/test_benchmark_pairs.py | f431fcbe515c65f06e629ba10b76967dcd996d28 | 1f46c0fa18ec6757cd316ee76297d78af339ede9 |
| TECH-002 memory | tools/memory_report.py | 84c755923f469dcc5ce1b65f71049a46e2d877ec | 477396de21db89fa9efb459dd7e4e5ee6c1460b3 |
| TECH-002 memory | tools/test_memory_report.py | 5befe38c9fa629ee5d64b31acc638750d91e607d | 836698ce5e5993281908eacc025d27840335d6d1 |
| TECH-003 trace | tools/cpu_trace_report.py | e028814e1e0afa8e0b0332706dfd36aea19d4fc1 | 9879b4cafa5059dda5d5583171e89aa9c29014ab |
| TECH-003 trace | tools/critical_path_report.py | 5a1628fb88464dbaf7de523b734a8bec7bbce25d | e1bcc051c750981239c0a0e1d4fec3aa962d298b |
| TECH-003 trace | tools/test_cpu_trace_report.py | 579cc6d83b67d5a03236fc232050064d09f32914 | e58518541a0f0966fa3bc770620f31056c7371ab |
| TECH-003 trace | tools/test_critical_path_report.py | c3e67292b22f75aad42a9240c3676b1b80c32087 | 70b8c5b6e1a0816aa27de27104339a6740b11f81 |
| TECH-004 storage | tools/storage_report.py | 44e00af5e5865824c5d02fe5dce0619082d52814 | 2286ac1d07dfa380d9d3a408b5cfbbd0620c35ac |
| TECH-004 storage | tools/test_storage_report.py | 6b3c9a492eb55b2ff00085a4f3e6fbc82a0b764c | 1967cf46aefd334634d4cab28e7918d137bed322 |

12 paths, 23 distinct blobs, 277707 unique source bytes before transfer encoding. Each group is staged separately for baseline and candidate. benchmark_pairs.py is unchanged; test_benchmark_pairs imports test_frame_report. All other imports are stdlib or listed sibling modules. Do not substitute newer branch heads.

## Exact declared no-child roster

Exclude six existing CLI test methods that invoke subprocess.run.
No project discovery, CLI children, compile, native code or upstream access.
These counts are from source declarations, not observed unittest discovery.
Run only explicitly reviewed named methods in an appropriately approved
runner; verify actual imported module paths and full method receipt.

### test_frame_report

Both arms (25):
- `test_frame_report.FrameReportTests.test_frame_budget`
- `test_frame_report.FrameReportTests.test_compare_workloads`
- `test_frame_report.FrameReportTests.test_fast_but_incomplete_is_not_clean`
- `test_frame_report.FrameReportTests.test_dropped_draws_not_hidden`
- `test_frame_report.FrameReportTests.test_skip_and_ignore_unknown`
- `test_frame_report.FrameReportTests.test_empty_and_zero`
- `test_frame_report.FrameReportTests.test_long_frame_telemetry_separate_from_intervals`
- `test_frame_report.FrameReportTests.test_interval_percentiles_and_milestones`
- `test_frame_report.FrameReportTests.test_cumulative_counters_not_summed`
- `test_frame_report.FrameReportTests.test_actual_frame_batches`
- `test_frame_report.FrameReportTests.test_30_fps_budget_and_actual_present_rate`
- `test_frame_report.FrameReportTests.test_missing_interval_but_individual_comparison`
- `test_frame_report.FrameReportTests.test_invalid_samples_are_not_zero_or_speedup`
- `test_frame_report.FrameReportTests.test_invalid_frame_batch_suppresses_ratio`
- `test_frame_report.FrameReportTests.test_critical_evidence_separate_populations_and_overlap`
- `test_frame_report.FrameReportTests.test_critical_evidence_missing_fields_and_weighting`
- `test_frame_report.FrameReportTests.test_duplicate_and_inconsistent_detail_records`
- `test_frame_report.FrameReportTests.test_hotpath_counters`
- `test_frame_report.FrameReportTests.test_alias_direct_counters`
- `test_frame_report.FrameReportTests.test_scatter_lock_cumulative_quality`
- `test_frame_report.FrameReportTests.test_exact_placeholder_counter_quality`
- `test_frame_report.FrameReportTests.test_prefix_not_exported`
- `test_frame_report.ShaderWarningTests.test_known_warning_separate_from_interval_drops`
- `test_frame_report.DirtyObservationTests.test_per_path_snapshots_and_noncoherent_fields`
- `test_frame_report.DirtyObservationTests.test_invalid_payloads_are_counted_without_exporting`

Candidate only (2):
- `test_frame_report.FrameReportTests.test_slowest_one_percent_boundaries`
- `test_frame_report.FrameReportTests.test_slowest_one_percent_warmup_invalid_and_order`

### test_benchmark_pairs

Both arms (7):
- `test_benchmark_pairs.BenchmarkPairsTests.test_pairs`
- `test_benchmark_pairs.BenchmarkPairsTests.test_partial_pairs_and_independent_frame_tails`
- `test_benchmark_pairs.BenchmarkPairsTests.test_pairs_preserve_scatter_counter_observations`
- `test_benchmark_pairs.BenchmarkPairsTests.test_pairs_preserve_exact_placeholder_counter`
- `test_benchmark_pairs.BenchmarkPairsTests.test_shader_warning_counts_separate_from_drops`
- `test_benchmark_pairs.BenchmarkPairsTests.test_dirty_observations_remain_separate_in_pair`
- `test_benchmark_pairs.BenchmarkPairsTests.test_empty_input`

Candidate only (1):
- `test_benchmark_pairs.BenchmarkPairsTests.test_slowest_one_percent_per_trial_and_legacy_report`

### test_memory_report

Both arms (14):
- `test_memory_report.MemoryReportTests.test_transition_and_independent_groups`
- `test_memory_report.MemoryReportTests.test_coverage_and_shader_cache`
- `test_memory_report.MemoryReportTests.test_malformed_duplicate_overflow_and_unrelated`
- `test_memory_report.MemoryReportTests.test_truncated_bare_primary_record_is_an_invalid_gap`
- `test_memory_report.MemoryReportTests.test_sweep_and_asked_spans_have_distinct_semantics`
- `test_memory_report.MemoryReportTests.test_recent_observations_preserve_invalid_gap`
- `test_memory_report.MemoryReportTests.test_recent_tail_is_bounded_and_never_references_evicted_row`
- `test_memory_report.MemoryReportTests.test_recent_counter_reset_and_grid_change_suppress_delta`
- `test_memory_report.MemoryReportTests.test_cumulative_decrease_does_not_hide_latest`
- `test_memory_report.GridComparisonTests.test_requires_operator_confirmation`
- `test_memory_report.GridComparisonTests.test_nonboolean_confirmation_does_not_certify_grid_comparison`
- `test_memory_report.GridComparisonTests.test_truncated_primary_record_blocks_grid_comparison`
- `test_memory_report.GridComparisonTests.test_mixed_wrong_missing_and_invalid_grid`
- `test_memory_report.GridComparisonTests.test_missing_coverage_and_invalid_record_refuse_comparison`

Candidate only (3):
- `test_memory_report.GridComparisonTests.test_endpoint_growth_and_unequal_starts`
- `test_memory_report.GridComparisonTests.test_endpoint_growth_requires_two_records_in_both_arms`
- `test_memory_report.GridComparisonTests.test_growth_preserves_rejection_on_unclean_groups`

### test_cpu_trace_report

Both arms (7):
- `test_cpu_trace_report.CpuTraceReportTests.test_elapsed_coverage_and_tails`
- `test_cpu_trace_report.CpuTraceReportTests.test_reject_loss_and_failed_present`
- `test_cpu_trace_report.CpuTraceReportTests.test_reject_span_bounds_and_overlap`
- `test_cpu_trace_report.CpuTraceReportTests.test_schema_not_causal_trace_and_type_checks`
- `test_cpu_trace_report.CpuTraceReportTests.test_sequence_gaps_and_duplicate_windows`
- `test_cpu_trace_report.CpuTraceReportTests.test_capture_limit_and_empty`
- `test_cpu_trace_report.CpuTraceReportTests.test_terminal_receipt_and_truncation`

Candidate only (2):
- `test_cpu_trace_report.CpuTraceReportTests.test_duplicate_decoded_json_keys_rejected`
- `test_cpu_trace_report.CpuTraceReportTests.test_duplicate_terminal_completion_rejected`

### test_critical_path_report

Both arms (10):
- `test_critical_path_report.CriticalPathTests.test_parallel_join_and_unrelated_worker`
- `test_critical_path_report.CriticalPathTests.test_serial_chain`
- `test_critical_path_report.CriticalPathTests.test_tie_not_arbitrarily_attributed`
- `test_critical_path_report.CriticalPathTests.test_bad_edges_or_nested_waits`
- `test_critical_path_report.CriticalPathTests.test_invalid_window_kind_terminal_and_id`
- `test_critical_path_report.CriticalPathTests.test_clock_loss_and_incomplete`
- `test_critical_path_report.CriticalPathTests.test_record_quality_and_privacy`
- `test_critical_path_report.CriticalPathTests.test_contiguous_capture_and_missing_frames`
- `test_critical_path_report.CriticalPathTests.test_boolean_schema_rejected`
- `test_critical_path_report.CriticalPathTests.test_union_and_empty`

Candidate only (1):
- `test_critical_path_report.CriticalPathTests.test_duplicate_decoded_json_keys_rejected`

### test_storage_report

Both arms (8):
- `test_storage_report.StorageReportTests.test_elapsed_weighted_rate`
- `test_storage_report.StorageReportTests.test_missing_malformed_and_warmup`
- `test_storage_report.StorageReportTests.test_ambiguous_assignments_and_window_markers`
- `test_storage_report.StorageReportTests.test_truncated_window_marker_is_counted`
- `test_storage_report.StorageReportTests.test_numeric_limits_refuse_without_losing_valid_rows`
- `test_storage_report.StorageReportTests.test_config_and_zero_denominator`
- `test_storage_report.StorageReportTests.test_physical_destination_evidence_and_failure`
- `test_storage_report.StorageReportTests.test_no_finished_requests_is_not_comparison_evidence`

Candidate only (3):
- `test_storage_report.StorageReportTests.test_worker_spawn_status`
- `test_storage_report.StorageReportTests.test_ambiguous_startup_markers_refuse_comparison`
- `test_storage_report.StorageReportTests.test_worker_spawn_contrast_is_separate_from_activity_comparison`

Total: 71 baseline and 83 candidate method executions across four separate paired groups; 154 expected methods, 12 new methods. Six CLI methods excluded from each arm. Preserve separate old-method parity and new-method results. A failure must not be silently excluded or retried.

## Execution prerequisites and owner decision

Fresh assistant-side capability-only check: Python 3.13.5 and timeout
available, unprivileged user/network namespace probe succeeded, cgroup v2
root nonwritable; zero staged files in /mnt/data. No repository code was
executed. This does not establish enforceable resource limits, cleanup or
trusted controller readiness. Prior maintenance-only authorization covers
different revisions and cannot be reused. Exact byte transfer is pending;
GitHub connector returns file content but has no verified direct staging
route to the assistant runner. Verify bytes with Git blob header SHA-1
before import, and reject missing/extra files. Do not use owner computer.

Request separate owner decision only for these exact title-free revisions
and named methods, after independent exact-head review and a supported
ordinary execution boundary: fresh disposable directories per arm, no
network, no child processes, no external packages, explicit bounded CPU,
wall, memory and output, verified cleanup, durable single-use receipt.
Actual enforceability and exact runner identity must be established before
launch; no implied relaxation of D27/D35. No native, upstream downloads,
CI, gameplay, integration merge, protected settings or title access.

All four implementations remain untested. Existing maintenance 13/113
receipt, current native0/13 and storage0/8 unchanged. This scope is
independent of those gates and cannot grant runtime or FPS credit.
