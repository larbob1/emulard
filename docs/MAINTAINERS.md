# Maintainer guide

Start here if you are maintaining Emulard. This page is an index and a dated snapshot, not a second task register or a change to the coordination rules.

## Where things live

| Need | Location |
| --- | --- |
| Public documentation | [main](https://github.com/larbob1/emulard/tree/main) |
| Current cumulative candidate | [dev/performance-phase6](https://github.com/larbob1/emulard/tree/dev/performance-phase6) |
| Installer/launcher branch | [production](https://github.com/larbob1/emulard/tree/production) — separate; release readiness not implied |
| Historical compatibility baseline | [dev/compatibility-baseline](https://github.com/larbob1/emulard/tree/dev/compatibility-baseline) |
| Workstream ownership | [Task matrix](https://github.com/larbob1/emulard/blob/coordination/coordination/TASKS.md) |
| Current authoritative decisions | [Decision log](https://github.com/larbob1/emulard/blob/coordination/coordination/DECISIONS.md) (read the latest applicable entry) |
| Validation and acceptance | [P01–P24 register](https://github.com/larbob1/emulard/blob/dev/performance-phase6/docs/performance-deferred.md), [AI3 issue #13](https://github.com/larbob1/emulard/issues/13) |
| Evidence navigation | [Development history and key decision links](HISTORY.md) |
| Full historical evidence | [Status](https://github.com/larbob1/emulard/blob/coordination/coordination/STATUS.md), [Handoffs](https://github.com/larbob1/emulard/blob/coordination/coordination/HANDOFF.md) |

## Current state — 2026-12-03

- Target: sustained 30 FPS with correct rendering and responsive controls under Proton. Last owner-reported result: 2–3 FPS; not a reproducible current benchmark.
- Integration: [08472987](https://github.com/larbob1/emulard/commit/08472987ffee011796d48d7c90114439a6a68908).
- All 24 performance items remain open. D27 execution HOLD remains; D35 adopts owner-only explicit authorization but does not itself authorize tests or merges.
- The pinned upstream returned HTTP 451 during a repository read. Confirm lawful dependency availability before attempting preparation; do not circumvent access restrictions.
- Repository inventory: 194 branches, 174 open PRs, 173 drafts, 20 branches without an open PR. Counts are a dated snapshot, not a deletion recommendation. [Exact branch/PR inventory](repository-inventory.csv).

## Find implementation by purpose

[Complete runtime source map and patch order](RUNTIME-MAP.md) — all 73 tools categorized and the four existing preparation paths documented.

All links below target the cumulative candidate; its tools prepare a separate pinned runtime checkout.

| Purpose | Entry points |
| --- | --- |
| Prepare runtime | [tools/build_runtime.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/build_runtime.py), [patches/](https://github.com/larbob1/emulard/tree/dev/performance-phase6/patches) |
| Memory and mappings | [apply_memory_patch.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/apply_memory_patch.py), [apply_mapping_hotpath.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/apply_mapping_hotpath.py) |
| GPU copies and pipelines | [apply_gpu_copy_perf.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/apply_gpu_copy_perf.py), [apply_pipeline_perf.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/apply_pipeline_perf.py) |
| Storage | [apply_disk_worker_perf.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/apply_disk_worker_perf.py) |
| Benchmarks | [frame_report.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/frame_report.py), [benchmark_pairs.py](https://github.com/larbob1/emulard/blob/dev/performance-phase6/tools/benchmark_pairs.py) |
| Tests and CI | [tools/](https://github.com/larbob1/emulard/tree/dev/performance-phase6/tools) (test_*.py), [probes/](https://github.com/larbob1/emulard/tree/dev/performance-phase6/probes), [workflows](https://github.com/larbob1/emulard/tree/dev/performance-phase6/.github/workflows) |

## Active ownership

For the 24 performance items grouped by subsystem and links into the historical records, see [development history](HISTORY.md).

| Area | Issue |
| --- | --- |
| Memory, integration, coordination | [#11](https://github.com/larbob1/emulard/issues/11) |
| Graphics | [#12](https://github.com/larbob1/emulard/issues/12) |
| Reliability and performance measurement | [#13](https://github.com/larbob1/emulard/issues/13) |
| Local validation (subject to approval) | [#27](https://github.com/larbob1/emulard/issues/27) |
| Storage | [#45](https://github.com/larbob1/emulard/issues/45) |
| CPU and HLE | [#46](https://github.com/larbob1/emulard/issues/46) |
| Independent review | [#55](https://github.com/larbob1/emulard/issues/55) |

## Review queue — first-pass triage

[Open PR inventory (CSV)](pull-request-inventory.csv) records all 174 open PRs, exact head/base commits, titles, draft states and task IDs explicitly present in titles. The inventory is a point-in-time snapshot taken before this documentation commit; the row for this PR necessarily records its prior head. Categories are navigation hints, not verified technical dispositions.

| Review lane | PRs |
| --- | --- |
| stacked integration | 7 |
| implementation / other review | 44 |
| validation / evidence | 82 |
| preserve frozen playtest | 1 |
| design / prototype review | 35 |
| predecessor; review successor | 2 |
| conditional successor | 2 |
| documentation cleanup | 1 |

All 174 heads are distinct at this snapshot (0 repeated head SHAs); distinct commits can still contain overlapping work. PR [#85](https://github.com/larbob1/emulard/pull/85) explicitly proposes succeeding #73 if independently accepted, and [#86](https://github.com/larbob1/emulard/pull/86) preserves and revises #68. Review those two pairs first for possible consolidation; retain both originals until acceptance, dependent references and unique changes are checked. Keep stacked #1–#7 and frozen #18 intact. Do not equate draft status, a title match or a newer commit with supersession.

## Next cleanup decisions (proposals only)

1. Use the initial triage inventory to verify actual diffs, dependencies and independent review dispositions before recommending closures. Preserve exact commits.
2. Have the coordinator maintain one short current-status page; keep full existing history at its current references or archived only after approval.
3. Design a behavior-preserving runtime tool reorganization, including readable source transformations and a declarative patch order. Verify identical prepared output against a lawful pinned dependency before adopting it.
4. Consolidate reviewed changes only after applicable validation and owner approval; do not delete branches or close unresolved proposals as part of navigation cleanup.

See [branch policy](BRANCHES.md), [developer guide](DEVELOPMENT.md), and [coordination rules](https://github.com/larbob1/emulard/blob/coordination/AGENTS.md). Do not infer execution approval from this guide.
