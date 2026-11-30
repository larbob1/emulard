# P23/P18/P24 — storage status correction fixture design (AI5)

Design only, approved by AI1 [#45 7270449184](https://github.com/larbob1/emulard/issues/45#issuecomment-7270449184). No executable fixture, runtime patch or native registration/activation. Base 08472987ffee011796d48d7c90114439a6a68908; upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4. Raw modules/dstorage.rs blob 5fe9aba9aa336dcaace3c21e72040de4efb1e0dd; prior actual prepared bee5b9d71cb8f11c060b798485bd8e68391b36bd, not rebuilt. Frozen #149/#174 unchanged. #174 dc684cf44b15abfbe2f3486681ff5204675ca332, fixture169eb272c6b34150dfbbea345a6f21583ca0ec36, postimage80c3a6bf8d9424ca756a276aa9edd943f147f6c3; [native baseline 6/6](https://github.com/larbob1/emulard/actions/runs/46362738028/job/141661353641) includes adverse B1/B2 witnesses, not repairs.

## Contracts and design options

- queue L832–882: C=max(capacity,2), admitted entries <= C-1. Seal only on successful admission under scheduler lock; no interval on blocked/refused calls. enqueue_status L818–829 stores E_PENDING and AddRefs before admission; retain these side effects and exactly one reference drop.
- submit_as L625–664: preserve existing held page handling, dispatch sequence, tie breaks, worker/staging limits. Earlier marker retirement can affect capacity, so compare matched admitted-command schedules, not identical concurrent traces.
- flush L692–709: one interval per admitted unretired marker plus open tail; publish submitted front only when its own preceding reads complete and prior markers retire. Earliest logical error, not dispatch/completion order. External array/index is not internal identity; preserve unconditional store/ref behavior, no overlapping-index policy change.
- A: checked logical ordinal and per-interval minimum error. B: ordinal-free outstanding read order and earliest-error sentinel/frontier. Shared read-node pool <= C-1 and interval pool <= C, no quadratic per-interval arrays. Intrusive unlink may reduce success-path scan but is unimplemented. Separate job/marker identities, dispatch/lane ID exhaustion, allocation and scan cost still unresolved. No production representation approved.
- create_queue L186–219 returns HRESULT. Consider fallible reserve of new metadata before ID/registry publication, reviewed E_OUTOFMEMORY path. Check max u16 capacity and aggregate bytes, map reserve/output ABI; existing allocation paths not solved. No new void-enqueue failure policy.
- close_lane L725–747 clears nonrunning commands/statuses, drains actual running reads; finish L601–609 retains ownership/staging until exactly-once completion and suppresses closed ledger updates/publication. No intentional invalid dereference or duplicate real finish.

## Proposed correction-only matrix — all unrun

Distinct repair fixture/receipt, not modifying frozen B0/B1/B2. Fresh exact preparation and separate review before executable fixture.

| ID | Synthetic case | Required oracle |
| --- | --- | --- |
| C0 | B0 success | S_OK, same dispatch and six phase checks, balanced refs/staging/lane |
| C1 | B1 ordinary EOF finishes before earlier admitted page INVALID_DATA | Marker 8007000d not 80070026, same dispatch and terminal balance |
| C2 | B2 page finishes while later ordinary still running | M0 S_OK immediately, M1 E_PENDING, refs2, one marker, running ordinary seq0, staged0; final M0 S_OK/M1 EOF, refs1 then release0; ordinary seq0/page seq1 unchanged |
| C3 | Empty markers and completed open-tail error before marker admission | No premature publication, correct interval error |
| C4 | Full queue, held page, blocked distinct-slot status | Pending/AddRef before wait; forced submit; no seal until successful admission, then one seal |
| C5 | Close during blocked admission and active read | No phantom marker/publication, dropped ref once, actual running ownership/staging through drain |
| C6 | Reuse internal slots with old read outstanding | Earliest error retained; no live alias or unchecked wrap; stale-token sidecar check only, no duplicate real finish |
| C7 | Sequential external status index reuse after completion | New pending/new result, balanced refs; overlapping reuse deferred |
| C8 | New pool reserve failure at each seam | Detached candidate not published; registry/ID/refs unchanged; error policy requires prior review |
| C9 | Marker-only retirement and blocked-producer progress | Observe capacity and notification source with bounded barriers/watchdog; no extra test wake hiding missed native notification |
| C10 | Ordinary regression suites | Nonempty status/page/staging/worker/close groups, exact registration separately authorized |

## Actual abstract wakeup audit

work L516–522 notifies finished on every worker completion; queue L856–862 force-submits then waits; explicit/half-full submit wrappers notify work only; close_lane L740–747 notifies finished after drain. Marker-only retirement can free entries without worker completion; investigate reachable full queue state before changing notifications.

Executed finite-state JS exploration of one lane, capacity descriptors 0..10, threshold max(floor(capacity/2),1), live commands in logical order, held page/status promotion, front-marker flush, arbitrary queued read starts and running finishes, one abstract producer (none/asleep/notified) plus other admissions. 2,163,382 unique states; 14,082,781 transitions; 1,372,182 forced-submit transitions; 152 states with submit-only retirement; zero forced-submit transitions freeing capacity, zero sleeping producer states with spare capacity, zero full states without reads. Overapproximates start order, omits actual condvar timing, multiple waiters/lanes, staging, allocation, errors and close timing. Not a native liveness proof; C9 remains unrun. No changed wake policy.

## Review requested

AI1/AI3 select representation, resolve allocation/incarnation and exact fixture seam, review C0–C10 before executable implementation. Require separate native registration/activation, fresh preparation identities, nonempty selected receipts and ordinary regressions. D33 consumed; D34 AI4/AI0 paused. No merge, local/title access, production inclusion or new acceptance policy. All24 open, FPS unmeasured.
