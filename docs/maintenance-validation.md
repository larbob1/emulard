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
