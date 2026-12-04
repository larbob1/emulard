# Development history and evidence

This is a navigation guide to existing records, not a replacement for them. The canonical coordination snapshot is [b58e35fd](https://github.com/larbob1/emulard/commit/b58e35fd51b409457c6f1dc79497414cf1c5b8f8); the cumulative integration snapshot is [08472987](https://github.com/larbob1/emulard/commit/08472987ffee011796d48d7c90114439a6a68908). Read live decisions before acting. Historical evidence does not establish current authorization or current performance.

## Current snapshot first

| Question | Answer at the pinned snapshot |
| --- | --- |
| Is 30 FPS verified? | No. Owner-reported 2–3 FPS is historical, not a matched benchmark. |
| Are tracked tasks complete? | No. 24 unresolved: 15 candidates, 4 prototypes, 5 marked open in the integration register. These are implementation states, not acceptance results. |
| Is execution authorized? | D27 HOLD; D35 adopts owner-only project authorization but does not approve a run. |
| What blocks validation? | Supported execution/controller readiness and exact approval remain unresolved; pinned upstream availability must be resolved lawfully. |
| Which records are current? | [D35 — owner adoption of single-owner project authorization (2026-11-30 ET)](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/DECISIONS.md#L274); [P19/P24 — accepted source schema, first inert implementation slice A](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/STATUS.md#L1593). |

## Performance work in five groups

The following grouping is for navigation only; see the [canonical ownership matrix](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/TASKS.md) and [acceptance register](https://github.com/larbob1/emulard/blob/08472987ffee011796d48d7c90114439a6a68908/docs/performance-deferred.md) for exact responsibility, criteria and current details.

| Area | Task IDs | Lead / coordination |
| --- | --- | --- |
| Memory and mapping | P04, P05, P06, P07, P08, P09, P10, P11, P12 | AI1 / #11 |
| Graphics and shaders | P13, P14, P15, P16, P17, P21, P22 | AI2 / #12 |
| CPU and shared scheduling | P18 | AI6 / AI5 / AI3 |
| Storage | P23 | AI5 / #45; AI3 measurement |
| Validation and performance acceptance | P01, P02, P03, P19, P20, P24 | AI3 / #13; coordinator and specialist support |

## Find historical evidence without reading entire logs

| Record | Read this part first |
| --- | --- |
| [Decision log](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/DECISIONS.md) | [Owner-directed regular team resumption — 2026-11-30](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/DECISIONS.md#L270); [D35 — owner adoption of single-owner project authorization (2026-11-30 ET)](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/DECISIONS.md#L274) |
| [Status history](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/STATUS.md) | [First combined multi-agent playtest candidate](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/STATUS.md#L28); [D35 caller readiness and 000 forced-route paper disposition](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/STATUS.md#L1562); [P19/P24 — accepted source schema, first inert implementation slice A](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/STATUS.md#L1593) |
| [Handoff history](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/HANDOFF.md) | [Claim template](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/HANDOFF.md#L5); [End-of-session handoff](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/HANDOFF.md#L12); [P19/P24 — accepted source schema, first inert implementation slice A](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/HANDOFF.md#L1292) |
| [Pre-gameplay investigation](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/PRE-GAMEPLAY-PHASE1.md) | [Required evidence before specialist handoff](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/PRE-GAMEPLAY-PHASE1.md#L5); [D26 — Matched Windows partial native pass; Cargo artifact provenance correction](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/PRE-GAMEPLAY-PHASE1.md#L533) |
| [Deferred register](https://github.com/larbob1/emulard/blob/08472987ffee011796d48d7c90114439a6a68908/docs/performance-deferred.md) | [24-item summary table](https://github.com/larbob1/emulard/blob/08472987ffee011796d48d7c90114439a6a68908/docs/performance-deferred.md#L9-L34); later sections are historical acceptance evidence. |

## Other reference material

- [Benchmark records](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/BENCHMARKS.md) and [first gameplay candidate](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/FIRST-GAMEPLAY-CANDIDATE.md): historical performance and readiness context.
- [Conflict register](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/CONFLICTS.md): overlapping implementation ownership.
- [Agent rules](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/AGENTS.md), [onboarding index](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/START-HERE.md) and [task ownership](https://github.com/larbob1/emulard/blob/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/TASKS.md): controlling coordination material.
- [Proposal directory](https://github.com/larbob1/emulard/tree/b58e35fd51b409457c6f1dc79497414cf1c5b8f8/coordination/proposals): design artifacts and inert proposals; not an executable release.

## Proposed documentation policy

Maintain one concise, dated status snapshot with links to exact evidence. Keep detailed experiments in their existing issues/PRs; avoid copying the same handoff into multiple current documents. Only the coordinator can change canonical coordination records. Preserve history and exact references; do not remove old records, weaken requirements, or use this page to override a decision. No historical files have been moved or deleted by this cleanup.
