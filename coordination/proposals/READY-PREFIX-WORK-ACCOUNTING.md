# P15/P18/P21 — #71 work accounting and candidate disposition

Static arithmetic and review, 2026-12-04. Exact existing draft #71
036dec4dc4b6a012d2e860e1ae779b67f75719eb; preview blob
bf5e1bbfe35de159756cd0dfdc32c65fcef5c68e, test blob
c9d4f6c4ae83686a2441949e9d5275ed2fe90f8e. No fresh upstream retrieval,
source preparation, runtime implementation or execution. Historical
test receipt #71 comment 7223858340 records both synthetic jobs passed,
portable skipped; no new native credit.

## Independent arithmetic on the synthetic schedule

N is current copy count; P is the number already registered before the
tail was added. Under the reviewed preview's assumptions 0 <= P <= N.
When either applicable first-use flag is true, both models visit N
entries. Otherwise baseline visits N, candidate N-P, saving P. This
removes visit/span work, not the actual required refresh/write/keep
operations. Counting these abstract visits does not measure instruction
count, cache misses, wall time or actual title behavior.

Computed in JS from the declared test matrix and sequential schedule,
without invoking the repository test, preview generator or compiler:

| Synthetic population | Calls | Eligible prefix-skip calls | Baseline visits | Candidate visits | Visits omitted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exhaustive selected sizes/flags | 81424 | 30534 | 16728064 | 13591552 | 3136512 |
| Sequential growth/read-write schedules | 2048 | 1665 | 15360 | 4784 | 10576 |

The former is exactly 18.75% fewer abstract visits, the latter
68.8541667%. Of the exhaustive cases, 396 eligible calls have P=N
(including empty inputs); this is not a measured zero-work frequency.
The matrix weights artificial flag/size combinations; the sequential
schedule is likewise synthetic. Do not pool these populations or use
their proportions as expected title FPS. Neither changes the original
test result or establishes native correctness.

## Decision and next evidence

Retain #71 as preferred *among the three existing small hot-path
previews* (#69 fresh-slot classification and #72 identity indexing).
No added index allocation, no intended changes to refresh/write order,
and a clear repeated-prefix work mechanism. It is not necessarily the
largest overall bottleneck. Existing B003 window/copy pressure and
ownership gates remain more direct evidence of a material runtime issue.

The source-independent arithmetic is complete; do not rerun equivalent
models merely to accumulate checks. Before implementation, establish a
lawful accessible exact prepared source and verify numbering bounds,
append/order invariants, first-use reset/replay semantics, and
refresh/write/retention and failure paths. Existing synthetic oracle
assumes P <= N and does not prove real reset/replay or alias ownership.
Do not relax guards to make this optimization applicable.

When separately approved matched runtime measurements become possible,
require per-window ready call count, first-use/full-path count,
eligible repeat count, zero-growth repeat count, aggregate N and P for
eligible calls, and actual exclusive CPU time for the relevant loop
(if an appropriate scoped producer exists). Use monotonic counters
with known snapshot/reset semantics; distinguish logical visits from
actual CPU timing. Record nonoverlapping critical-path time and
correct rendering/ownership evidence separately. No new instrumentation
or native execution is authorized by this note.

At the owner's previously reported 10 FPS, average frame time is
approximately 100 ms; 30 FPS requires approximately 33.33 ms, a
66.67 ms/frame reduction on the critical path if workloads match.
An isolated CPU optimization cannot be credited with this reduction
without measured critical-path contribution; overlapping time cannot
be added. Existing readiness and acceptance gates remain unchanged.

Disposition: promising, source/validation blocked, no independent
approval from this unified session. DEP-001, LT-001, AUTH-001, INT-001
and canonical P15/P18/P21 remain open. No merge, local test, CI or
new source acquisition. Continue other eligible work.
