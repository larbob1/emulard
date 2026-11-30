# AI2 synchronous delivery: exact-preimage preparation (review only)

P13/P14/P21; claim #12 7269321328 / 7269355531. Owner assent is preparation only. Integration 08472987ffee011796d48d7c90114439a6a68908, upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4, matched #162 d9832847db1ceb5c7e5161a31366c9e867002ea7. This is not a runtime patch or an implementation approval. Do not merge this review packet as production functionality.

## Actual source receipt

Downloaded #173 source-only run 46326586281 artifact 15333790150 in isolated environment; ZIP SHA256 5aa44cec187d61b7ef473e4ced6273baf15918570c605d3346a6acc7056813b0 matches historical #11 7264988367. Single source.json, typed-source-v1 (full schema name emulard-typed-source-v1), 194 unique path records. Decoded selected files only, recomputed Git blob identities. Applied the exact three unique textual replacements from #162 patches/paired-wave-texback-selection-r2.patch (blob 57431b71dc138f7f82c82ea97dd60977530ffeda) in memory, reversed them to exact original bytes. Outputs match prior actual #162 receipts. Other selected leaves are from #173 transport and prior prepared pins; do not infer whole-tree #162 parity from this selected set.

| Leaf under crates/victory-gpu/src | Transport blob | R2 review preimage |
| --- | --- | --- |
| host.rs | 88acbb3b2cf550cdf2303685fcc32249f9e46328 | 031a65c12bbab967759383b2a75a3be46c46bbde |
| texback.rs | 3102a4f9ed2f80c86a28fcc5070b855143279574 | a17dfb5f693163d64ab8f4a60ede71e52c2f596a |
| queue.rs | af59e827f75e050e3be49722ab0a704c0ec6cbb6 | unchanged selected leaf |
| list.rs | 3bf89f3c9b17f14c2ec4fa4480e3378e6ac8857e | unchanged selected leaf |
| shadow.rs | 40f1ae02506de251d51e00ebfd36f58e58e7621b | unchanged selected leaf |
| queue2.rs | 6d016d270e6de310231f7cbc4c470c3373910c79 | unchanged selected leaf |

## Scope proposed for agreement

Direct execute_now 1045–1107 and fully immediate synchronous cut 254–307 are **different entry routes**. With unset flags cuts defaults on; direct-only is not normal-route coverage. Immediate cut requires first == lists.len(), !behind(), held empty and !host::late(); these predicates are necessary, not a guarantee of complete ownership or no other work. Do not force flags. No partial prefix, held, late, joined or null queue coverage claimed. Host execute 5168–5173 calls before_sync even for immediate routes; need disposition of that drain and preceding flights. If nested route or card/shadow dependency cannot be proved, do not admit as covered. No change to legacy paths proposed until explicit owner agreement.

## Proposed private seam (pseudocode, not Rust compilation)

    reserve_original_request(queue_incarnation, checked_call_sequence,
                             ordered_occurrences, recording_attempts,
                             exact_predecessors, retained_owners,
                             terminal_capacity)
      -> Ready | RefusedBeforeDispatch

    execute_guarded(Ready)
      -> NoDispatch | DispatchedUnretired(retained_owners, registration)
       | RetiredIncomplete(per_occurrence_delivery)
       | RetiredDelivered(per_occurrence_delivery)

    publish(notification, exact_predecessor_receipts)
      -> ReadyOnce | Withheld | AlreadyPublished

These are proposed interfaces only. No new guest ABI, exception, error code, production cap or policy is chosen. RefusedBeforeDispatch must use a reviewed terminal contract, not silently fall back and not pretend success. A dispatched request cannot be retried. DispatchedUnretired must keep owners in preallocated retention and not advance FINISHED/bury/tables_done. RetiredIncomplete separates safe GPU retirement from undelivered required bytes. Byte-complete is not semantic delivery without exact backing, ordering and writer exclusion. Publication requires proven predecessors rather than a global aggregate boolean; independent notifications must retain eligibility. Signal's HRESULT ABI is distinct from void execute. Keep existing late Option contract.

## Exact review anchors and proposed changes

| Prepared anchor | Obligation of future patch |
| --- | --- |
| queue.rs 254–307, 1045–1107 | Capture original multiplicity before filter_map; reserve before ownership movement or dispatch. Full cut and direct each need explicit admission. Do not repeat waits. |
| list.rs 376–452, 458–499 | Keep execution occurrence distinct from detached storage and recording identity; refuse missing required host side before irreversible action. |
| host.rs 5168–5173, 5435, 5519+ | Account for nested before_sync and deferred preparations; private synchronous result must propagate rather than discarded Option. |
| host.rs 5612–5631, 5660–5661, 5683 | Reserve owners/target/registration before dispatch; checked non-sentinel target, exact fence domain, Signal/registration/wait/completion/device health; do not retire on warning or wake alone. |
| host.rs 5699–5705, shadow.rs 1762–1775, 3190–3249, 3397–3432 | Synchronous card/ordinary handback remains explicit required route disposition. Prepared shadow absent snapshot collapses to empty scan, merge returns length and final snapshot may be pooled; cannot infer semantic delivery. |
| host.rs 3668–3702, texback.rs 152/209 | Texture land is unit-returning; ordinary pitched Map/null refusal has no outcome. Exact checked geometry, map/unmap, stable backing and complete per-row delivery needed. |
| host.rs 6390+ (R2), texture_backs | Capture attempt before wanted, dedup and target acquisition; preserve R2 replacement and drop outside lock. Failed replacement must retain adverse attempt, not imply current old target. |
| host.rs 5721–5728, queue.rs 1103–1107, 1146–1164 | Precompute causal edges before any notification; account for cross-list predecessor, direct signal, held/late signal classification and release_held. Do not publish then try to retract. |

## Proposed adverse/positive matrix (not run)

| Case | Expected disposition |
| --- | --- |
| Missing required host occurrence / failed reservation | No dispatch; original ownership untouched; reviewed terminal handling |
| Repeated storage, distinct requested occurrences | Both identities retained; no dedup by pointer |
| Fully immediate cut and direct, complete prerequisites | Same guarded private receipt semantics, separate route evidence |
| Partial cut or nested unresolved drain | Outside first slice, explicit unresolved scope, not forced direct |
| Signal fails after ExecuteCommandLists, event registration fails, unexpected OS wait, wrong domain, UINT64_MAX | DispatchedUnretired; retain owners and registration; no reuse or dependent signal |
| Retired required pitched Map/null refusal or incomplete rows | RetiredIncomplete, no dependent publication; no automatic replay |
| Required ordinary snapshot missing / placed shared backing proven | Distinct refusal vs proven no-obligation; do not classify via empty scan alone |
| Later required occurrence fails, earlier notification depends on it | Withhold dependent earlier notification; independent one stays eligible |
| Successful exact delivery with stable backing and all predecessors | Publish once; preserve safe retirement and normal release |

Before source changes: AI1 exact route/terminal and shared anchors approval; AI6 queue owner/lock/event/notification review; AI3 evidence disposition (no new schema or acceptance policy without agreement); AI5 only if storage writer dependency reachable. No new required readiness gate. No native execution, CI activation, source modifications, local access, performance measurements or production release. #71 HOLD7/11; all24 open. Existing #157/#158 8/8 model and #162 native receipts are historical scoped evidence, not this preview's test results.
