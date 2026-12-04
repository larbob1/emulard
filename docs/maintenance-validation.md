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

No regression execution has been authorized for this cleanup. No
independent concurrence is established. The pinned upstream access
blocker and existing execution hold remain; this document does not
propose an alternate source or bypass. No integration merge is
authorized.
