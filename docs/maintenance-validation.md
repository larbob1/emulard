# Maintenance review and regression handoff

This is a source-only review packet. It does not grant permission to
execute, dispatch CI, access a local installation, or merge. Existing
coordination decisions and owner authorization requirements apply.

## Reviewed code revisions

- Integration baseline: `08472987ffee011796d48d7c90114439a6a68908`
- Maintenance candidate: `b8d5b2b6cab81330bb5a1184ab4265f6bc69beab`
- Builder command grouping: `292547702c84cfc26380c9bf1f0e3eda59fd2d92`
- Package-import compatibility fix: `b8d5b2b6cab81330bb5a1184ab4265f6bc69beab`

The commit adding this document is documentation-only. Any subsequent
code change requires a revised review of its exact delta.

## Static evidence

All 159 original tracked paths remain. The candidate has 237 tracked
files before this document. All 35 original test implementations have
identical blobs to integration; the 70 relocated implementations are
unchanged by the latest package-import fix. The 20 formatted
transformation implementations have prior restricted data-equivalence
checks. The runtime builder's seven new loops expand to the original 58
commands. All four original workflows remain byte-identical; 56 unique
literal builder patch/script paths resolve.

The latest fix selects relative helper imports in package context and
absolute helper imports in legacy script/discovery context, at 70
entry points and two adapters. This does not repair pre-existing bare
sibling imports inside implementation modules. No runtime pass is
inferred from these observations.

## Deferred validation checklist

Once an exact scope and supported execution environment are separately
authorized, compare the baseline and candidate in isolated checkouts.
Do not change the pinned upstream, workflows, runtime flags or
acceptance requirements for this comparison.

| Review item | Evidence to retain |
| --- | --- |
| Existing unittest discovery under tools/ | Exact discovered test IDs, counts and outcomes for both revisions; no duplicate suite |
| Legacy direct and package invocation | Compare only invocation forms supported by the baseline; classify pre-existing failures separately |
| Module identity and cross-module imports | Module names, mock targets, shared helper resolution and import failures |
| Builder command sequencing | Mocked argument vectors, working directories, mode branches and failure propagation; no clone or build needed for mocked comparison |
| Source and resource lookup | Legacy __file__, sibling and root lookup; relocated source path for file inspection and hashing |
| Failure behavior | Missing source, redirected source and command failures remain fail-closed |
| Reporting | Identical results for existing test inputs and failure handling |

Preserve exact baseline/candidate revisions, environment identity, test
selection, exit status and sanitized results. A count alone is not
equivalence. Record test differences and investigation before integration.
Do not count static checks, synthetic test results or mock calls as
native gameplay validation or FPS evidence.

## Branch and PR disposition

The current coordinator self-review is recorded in issue #11 comment
[7414566132](https://github.com/larbob1/emulard/issues/11#issuecomment-7414566132).
Preserve #68/#73 and their successors #86/#85 pending required review
disposition. The two proposed duplicate refs remain registered/staging
references in coordination records; do not delete them merely because
their current commit hashes match other refs. A single assistant's
self-review is not independent concurrence.

## Outstanding blockers

The initial source-only review preceded the limited ordinary Python
regression authorization recorded in issue #11 comments
[7414685813](https://github.com/larbob1/emulard/issues/11#issuecomment-7414685813)
and [7415014296](https://github.com/larbob1/emulard/issues/11#issuecomment-7415014296).
The actual subsequent receipt
[7415396165](https://github.com/larbob1/emulard/issues/11#issuecomment-7415396165)
covers integration 08472987 and maintenance ae06e6c: 13 matching test
IDs passed on each revision (dirty policy 6, first launch 6, copy helper
extraction 1). The other 100 declared baseline methods remain unrun.
The earlier killed subprocesses did not produce valid test results.
No independent concurrence, full regression, native or gameplay
acceptance is established. The pinned upstream access blocker and
existing execution hold remain. No integration merge is authorized.

## Follow-up static adapter review — 2026-12-04

Reviewed exact maintenance head ae06e6c80319fc893f91b4d86a893eda3756c99e.
The current tree contains 35 relocated tests, all matching the original
tools/ test blobs. Four workflow blobs also match integration.
The legacy loader compiles relocated bytes into the wrapper's existing
globals, retaining the legacy module name and __file__. This supports
historical mock targets and sibling resolution in legacy invocation.
The compiled code filename points at the relocated source: traceback
and inspection behavior may differ. Direct invocation from relocated
directories is not established as equivalent (build_runtime's PATCHER
uses __file__ to locate the historical sibling; ci_compile derives
ROOT from __file__; cross_build imports the historical build_runtime).
Do not advertise relocated paths as new supported CLI entry points.
Package wrappers select relative helper imports but do not eliminate
pre-existing bare sibling imports. Compare baseline behavior, rather
than requiring newly introduced package entry points to succeed.
There are no __init__.py files in either relocated test or tool trees
at the reviewed candidate; discovery behavior must be verified with
exact test IDs, not inferred from directory names. In particular
test_benchmark_pairs imports sample from test_frame_report, so stage
both legacy test entry points and both relocated implementations.

### Proposed next bounded regression batch (not executed)

| Existing suite | Declared methods | Review purpose |
| --- | ---: | --- |
| test_cross_build | 4 | Pure command construction and revision imports |
| test_runtime_suites | 3 | Legacy module mock identity; nonempty result gate |
| test_validation_plan | 2 | Mocked builder sequencing and failure propagation |
| test_validation_summary | 1 | Sanitized summary preserves failed modes |
| test_frame_report | 14 | Frame accounting, timing milestones and output bounds |
| test_readiness_report | 3 | Readiness rejection and sanitized output |
| test_benchmark_pairs | 2 | Cross-test import and paired evidence handling |
| Total | 29 | Proposed, not executed |

Review all transitive imports and exact file manifests before staging.
Run only the selected existing methods, if separately permitted under
the applicable execution scope; no actual compiler, Wine, source
download or title launch. Retain exact discovered IDs and compare
outcomes, not elapsed unittest times. Keep test_patch_line_endings
outside this no-child batch: it explicitly calls git init and the
builder invokes git apply. Direct CLI invocation and new wrapper
failure fixtures require separate review. The 29 are part of the
remaining 100, not additional tests or passes. This note records
static review only and does not grant execution permission.


## Exact selected regression manifest — cycle 3

This is a static preparation record, not a test receipt. The earlier owner
scope identifies integration `08472987ffee011796d48d7c90114439a6a68908` and maintenance
`ae06e6c80319fc893f91b4d86a893eda3756c99e`. Use those immutable code revisions, not the newer
documentation-only branch head, for any subsequently permitted comparison.
The manifest contains 13 baseline paths, 28 maintenance paths and 19 distinct Git blobs.
The roster was read directly from both Git trees; staged bytes have not
been transferred or rehashed in this cycle.

### Baseline

| Path | Git blob SHA-1 |
| --- | --- |
| `tools/benchmark_pairs.py` | `1f0c6f0da279ed58dcc28f16551943863d508902` |
| `tools/build_runtime.py` | `31bc201ad006b304542e8b03405c1a9090d76804` |
| `tools/ci_compile.py` | `ca4364bc49833acb3b2a550c951543c5876c57c9` |
| `tools/cross_build.py` | `e324cbd753b2d00b032ae544d8f8d9dcccdfa3e9` |
| `tools/frame_report.py` | `cf64f24d1a7ad938e254de6ed29f98b2ebe4d93a` |
| `tools/readiness_report.py` | `d18d3ce82eaa35b66493215fab255e5d935a5471` |
| `tools/test_benchmark_pairs.py` | `d1b4c463269fafa7c6ed840cf23bd08a69f30199` |
| `tools/test_cross_build.py` | `acf06fc5053d43f836842c277bc52ae79bf00c17` |
| `tools/test_frame_report.py` | `863f5b2548eedbb101a808b4d6c271cfee623131` |
| `tools/test_readiness_report.py` | `db4da47e83adc93c9ec5cba83f2eb7e757e0cbe8` |
| `tools/test_runtime_suites.py` | `02ec94c434ff8e9da9e2f70e2cd77d06798e2a7a` |
| `tools/test_validation_plan.py` | `6dd9d6ecf627c81bb4f6c6e9d0124127d9b6dc15` |
| `tools/test_validation_summary.py` | `08af297d3c5d5e3f51636d62d79bf8c7d039009d` |

### Maintenance

| Path | Git blob SHA-1 |
| --- | --- |
| `tests/test_benchmark_pairs.py` | `d1b4c463269fafa7c6ed840cf23bd08a69f30199` |
| `tests/test_cross_build.py` | `acf06fc5053d43f836842c277bc52ae79bf00c17` |
| `tests/test_frame_report.py` | `863f5b2548eedbb101a808b4d6c271cfee623131` |
| `tests/test_readiness_report.py` | `db4da47e83adc93c9ec5cba83f2eb7e757e0cbe8` |
| `tests/test_runtime_suites.py` | `02ec94c434ff8e9da9e2f70e2cd77d06798e2a7a` |
| `tests/test_validation_plan.py` | `6dd9d6ecf627c81bb4f6c6e9d0124127d9b6dc15` |
| `tests/test_validation_summary.py` | `08af297d3c5d5e3f51636d62d79bf8c7d039009d` |
| `tools/_test_compat.py` | `4a2eee4f17813b693d6c45df11734d40ade8f5e2` |
| `tools/_tool_compat.py` | `3a16ed1f1f11ba36a2eb42991838a4e55430680c` |
| `tools/benchmark_pairs.py` | `ec1ed9b3fc282c1cf24dabd5603c8ac8dee48e29` |
| `tools/benchmarking/benchmark_pairs.py` | `1f0c6f0da279ed58dcc28f16551943863d508902` |
| `tools/benchmarking/frame_report.py` | `cf64f24d1a7ad938e254de6ed29f98b2ebe4d93a` |
| `tools/benchmarking/readiness_report.py` | `d18d3ce82eaa35b66493215fab255e5d935a5471` |
| `tools/build_runtime.py` | `2875a8a6e3af2a449845aabbc44734865885ffc7` |
| `tools/build/build_runtime.py` | `758698734aa01f806011d51a6cce69ed8e8a863b` |
| `tools/build/ci_compile.py` | `ca4364bc49833acb3b2a550c951543c5876c57c9` |
| `tools/build/cross_build.py` | `e324cbd753b2d00b032ae544d8f8d9dcccdfa3e9` |
| `tools/ci_compile.py` | `2875a8a6e3af2a449845aabbc44734865885ffc7` |
| `tools/cross_build.py` | `2875a8a6e3af2a449845aabbc44734865885ffc7` |
| `tools/frame_report.py` | `ec1ed9b3fc282c1cf24dabd5603c8ac8dee48e29` |
| `tools/readiness_report.py` | `ec1ed9b3fc282c1cf24dabd5603c8ac8dee48e29` |
| `tools/test_benchmark_pairs.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |
| `tools/test_cross_build.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |
| `tools/test_frame_report.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |
| `tools/test_readiness_report.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |
| `tools/test_runtime_suites.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |
| `tools/test_validation_plan.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |
| `tools/test_validation_summary.py` | `f2a634e12f3b00a639e8a4e76c9a593ad0e01d20` |

### Selected call and import review

- Six implementation modules depend only on standard-library imports except
  cross_build -> build_runtime and readiness_report / benchmark_pairs ->
  frame_report. The benchmark test also imports sample from test_frame_report.
  Both legacy wrapper adapters are required in the candidate; no transformation
  adapter or patch payload is imported by these selected test methods.
- build_runtime's PATCHER is a path value at import, not a patcher import or
  read. Its first 115 source lines are identical in the two pinned revisions,
  including the selected test_suite and validate_paired implementations.
  The other five selected implementation blobs match across revisions.
- test_runtime_suites replaces build_runtime.subprocess.run; test_validation_plan
  replaces build_runtime.test_suite and build_runtime.run. The cross-build tests
  construct command vectors without calling the CLI. Reporting tests use supplied
  in-memory fixtures. No real child is expected from these reviewed methods.
- Preserve legacy tools/ import and unittest discovery identity, with both test
  entry points present for the cross-test import. Do not use relocated CLI paths.
- Compare exactly the seven previously listed modules and 29 declared methods
  on each revision. Verify every materialized blob against its pinned hash,
  retain exact observed IDs, direct exits, pass/fail/skip counts and cleanup
  evidence; stop if the observed roster differs or an unexpected child/network
  action occurs. The prior ordinary Python amendment is limited to the exact
  recorded scope and does not authorize native, CI, upstream or local title work.
  Review applicable execution authorization and the actual isolation/transfer
  conditions before starting a further attempt. No additional test credit here.

The selected scope excludes the Git line-ending fixture and all unselected
methods. This partial manifest cannot establish full repository equivalence.
