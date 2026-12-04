# P03/P15/P23/P24 — Memory-grid endpoint growth comparison

Inert review delta, 2026-12-04. Reliability head
d0c19bf39f76ffb6c89bb04fb3981d3ec047a970; memory_report.py blob
84c755923f469dcc5ce1b65f71049a46e2d877ec; test_memory_report.py blob
5befe38c9fa629ee5d64b31acc638750d91e607d. No executable source
placement, application, test, upstream retrieval or CI.

## Evidence and candidate priority

Historical B003, issue #27 comment 7210705368, operator-selected 17s
transition: host copies 7 to 4120, capacity 202 to 3703 MiB, windows
6 to 658, capacity 28 to 3000 MiB, working set 3637 to 12430 MiB,
private 2566 to 3191 MiB. Same-field endpoint changes are respectively
4113, 3501 MiB, 652, 2972 MiB, 8793 MiB and 625 MiB. These fields
overlap; no cross-field sum, physical memory reclamation or causal
attribution. B003/B004 were guard-stopped, not completed matched trials.

#35 exact defd471105f90fce0849f15251154135a94e81b4: owner-cache
retention is a hypothesis. Historical recording and ownership evidence
does not establish real bind/replay/in-flight lifetime or safe release
after failure. Preserve global serialization, ownership and fences.
Do not release cache entries on the basis of aggregate holder proxies.

#39 exact 62f827e8e3ceb55f57c11dfe041fd869da257160, historical
run 45949054383/job 140340407121, issue comment 7211301301: eight
window geometry tests and 35 validation groups passed, both profiles.
This is geometry evidence, not resident-memory or FPS evidence.
A smaller grid can help clustered requests but hurt crossing requests.
Prefer #39 as the earlier candidate for an eventual protected matched
comparison after required descriptor/source/validation gates. #35 may
be more consequential but has a larger correctness dependency.
No defaults, flags, guard or candidate contents changed.

## Concrete reporting gap

compare_grids currently reports last and max differences only, although
summarize retains first and endpoint_change. A trial starting with more
memory can end higher while growing less. Report the start difference
and each arm's within-phase endpoint change, without interpreting either
as physical savings. One observed record cannot establish growth; keep
the existing last/max fields for compatibility but mark growth missing.

Proposed replacement for the existing inner `if usable:` block inside
compare_grids (inert code for exact review, not an applied patch):

```python
            if usable:
                left_count = a[group]["valid_records"]
                right_count = b[group]["valid_records"]
                enough = left_count >= 2 and right_count >= 2
                left_growth = left["last"] - left["first"] if enough else None
                right_growth = right["last"] - right["first"] if enough else None
                observations[group]["fields"][field] = {
                    "baseline_last": left["last"], "candidate_last": right["last"],
                    "last_difference": right["last"] - left["last"],
                    "baseline_max": left["max"], "candidate_max": right["max"],
                    "max_difference": right["max"] - left["max"],
                    "baseline_first": left["first"],
                    "candidate_first": right["first"],
                    "first_difference": right["first"] - left["first"],
                    "endpoint_growth_status": (
                        "observed_endpoints" if enough else "insufficient_records"),
                    "baseline_endpoint_change": left_growth,
                    "candidate_endpoint_change": right_growth,
                    "endpoint_change_difference": (
                        right_growth - left_growth if enough else None),
                }
```

Only output on existing usable groups; keep all global and group
validation gates, including mixed-grid, invalid, missing, descending
cumulative and confirmation rejection. Do not change comparison_usable
or accept one-record trials as gameplay proof. Record counts and
observed first/last independently; these are not synchronized, equal
duration or physical-memory observations. No rate calculation.

## Proposed test additions

Use existing memory(), HOLDERS and coverage fixture from
GridComparisonTests.reports; no real logs, source assets or runtime.
Construct clean 4096/2048 grid summaries using summarize as already
done in the test module. Review additions against exact source before
any execution.

| Baseline first/last | Candidate first/last | First diff | Last diff | Growth diff |
| --- | --- | ---: | ---: | ---: |
| 200 / 400 | 350 / 450 | 150 | 50 | -100 |
| 200 / 400 | 200 / 250 | 0 | -150 | -150 |
| 400 / 200 | 350 / 300 | -50 | 100 | 150 |
| 200 / 200 | 200 / 200 | 0 | 0 | 0 |
| one record at 200 | 350 / 450 | 150 | 250 | null |

For each valid pair assert original last/max keys unchanged. Also test
missing/invalid memory group, changed grid, descending cumulative, non-
boolean confirmation and an absent optional sweep; existing refusal
semantics and empty field output must remain. Test identical endpoints
from two observations separately from single observation. Never emit raw
prefix or log content. This proposal does not implement a runtime fix.

Independent review and permitted isolated implementation/testing remain
required; no execution or merge authority implied. DEP-001, AUTH-001,
LT-001, INT-001 and P03/P15/P23/P24 remain open. No new gameplay result.
