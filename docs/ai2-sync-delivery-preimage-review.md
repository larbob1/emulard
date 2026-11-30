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

## Scope proposed for agreement (revision 3)

AI1 scoped ACCEPT of initial preparation, REQUEST CHANGES before shared source: #11 7269445066 / #12 7269448884; revision claim #12 7269456199. AI6 scoped ACCEPT direction, REQUEST CLARIFICATION on revision 2 (#46 7269509649); revision 3 claim #12 7269534401. AI1/AI3/AI6 exact revised-head disposition still required. No independent certification under D27.

Direct execute_now 1045–1107 and fully immediate synchronous cut 254–307 are different entry routes. With unset flags cuts default on; direct-only is not normal-route coverage. Immediate cut requires first == lists.len(), !behind(), held empty and !host::late(); these are necessary, not sufficient. Verify live queue incarnation/owner, original occurrence roster and outstanding obligations before detach/filtering or any irreversible operation. Do not force flags. Partial prefix, held, late, joined or null queue are outside initial current-request coverage. Their prior obligations are NOT thereby excluded from causal dependencies. Ordinary/card/placed and any external storage writer dependency must be proven reachable and classified, or the affected route stays outside coverage. No silent legacy fallback for a refused admitted request.

## Proposed private seam (pseudocode, not Rust compilation)

    preflight(original_request, live_queue_owner, checked_call_sequence,
              recording_attempts, predecessor_graph, budget)
      -> Reserved | OutsideSlice | RefusedBeforeCurrentDispatch

    drain_prior(Reserved, exact_prior_owner_and_registration_roster)
      -> PriorComplete(receipts) | PriorUnresolved(retention, receipts)

    revalidate(Reserved, prior_receipts, current_owner, current_backing)
      -> Ready | RefusedBeforeCurrentDispatch

    execute_current(Ready)
      -> CurrentNoDispatch
       | DispatchedUnretired(per_target_retirement, retained_gpu_owners,
                              retained_delivery_owners, registrations)
       | RetiredIncomplete(per_occurrence_delivery, retained_delivery_owners)
       | RetiredDelivered(per_occurrence_delivery)

    publish(notification_identity, exact_predecessor_receipts)
      -> PublishedOnce(receipt) | Withheld | AlreadyPublished(receipt)
    release_after_publication(published_receipt, pinned_downstream_owners)
      -> NotInvoked | ReleaseComplete(receipts) | ReleaseUnresolved(retention, receipts)
    outcome = (prior_drain_outcome, current_outcome,
               publication_receipts, downstream_release_outcome)

These are proposed interfaces only; preserve guest ABI and existing late Option contract. No new production cap, flag, error code or terminal policy is approved.

### Admission and prior drain

Preflight is before any irreversible action attributable to the current call, including a before_sync drain that can submit earlier work. Reserve space for both current obligations and any prior obligations needing new retention; prior already-owned records must not be overwritten or silently transferred. Snapshot the live owner/incarnation, original ordered list/part occurrences including repeats, recording attempt/footprint and causal edges. Verify ownership and reservation before detach. If a prior drain was invoked, its dispatch and delivery results are tracked separately even if the current call never dispatches. CurrentNoDispatch is never proof of no GPU work or all predecessors complete.

Revalidate queue incarnation, ownership, original roster, recording/backing identities, writer exclusion, remaining capacity, predecessor state and event availability after the drain, under reviewed lock order, before moving current ownership or dispatching. A failed or unclassified prior drain blocks admission of a dependent current request; any already-dispatched prior owner/registration remains retained. Do not add waits/callbacks under protected locks or wait a second time by default. Independent obligations must not be discarded. Exact lock and admission hooks require AI1/AI6 agreement. The prior-drain case is conditional, not proof of reachability: AI6 reports raw before_sync drain predicates may exclude prior dispatch in the initial fully immediate route, while settling WHY_SYNC is distinct. Establish which prior effects are actually reachable in exact prepared routes and distinguish settling existing flights from launching held work; prove a genuinely absent obligation rather than assume it. Keep adverse fixture symbolic until reachable route and source pins are agreed.

### Separate retirement and delivery retention

Reserve checked count and byte capacity for all simultaneously active occurrence/edge, GPU owner, undelivered source/snapshot/backing lease, event registration and terminal records, including repeats and preexisting in-flight work. Account for lifetime-pinned physical objects separately from metadata; no claim that logical bytes equal RSS. Reject overflow/shortfall before dispatch; failure after dispatch must not allocate to preserve ownership. Proposed reservation transfers into already reserved slots without dropping last owners; exact bounds, backpressure and ownership transfer await review. No eviction of unresolved records to make room.

For each dispatch, bind actual queue/fence identity and exact non-sentinel target before execution. Grouped mode binds the full issued occurrence set to its group target; per-list mode binds individual target and actual dispatch prefix, with unissued suffix separately owned/classified. A completed prefix cannot certify the group or suffix. Check Signal, SetEventOnCompletion, OS wait result, matching completed value and device health. Wake alone, sentinel or another domain's completed value is not retirement. An unresolved prior registration prevents blind reuse/reset/close of its event; preserve registration lifetime and owner until reviewed proof, no standalone two-fence primitive or forced route. Mixed issued/retired/unretired outcomes retain per-target state; aggregate success is insufficient.

DispatchedUnretired retains GPU and delivery ownership for affected occurrences and registrations; no FINISHED/bury/tables_done advancement or recycle on unproved retirement. After healthy retirement, release only GPU-only ownership whose lifetime is proven ended (outside protected locks). RetiredIncomplete MUST retain required undelivered snapshot/source/backing leases, exact footprint and delivery receipt, even if GPU owners can safely retire. Release or transfer these only on proven semantic delivery, proven no-obligation/supersession with correct ordering and writer exclusion, or an explicitly reviewed terminal ownership transfer that preserves the obligation. No pooling the last required snapshot, speculative replay of execution, or treating attempted/byte-complete copy as semantic completion. Card/ordinary/placed need separate proof; unknown or refused required dependency before dispatch is refusal/outside coverage, not empty-success.

### Causal publication and terminal contract (approval pending)

Notification identity includes live queue incarnation, call sequence, notification ordinal/kind and exact predecessor occurrence set across calls. Retain same-queue ordering and held-release/Signal predecessor edges, including prior drain work and per-list/group dispatch state; do not use raw pointer, fence value, FINISHED or line order as the dependency graph. Compute edges before publication and preserve independent eligible notifications; unresolved dependencies withhold only their affected notification(s), without recursive release under held/RELEASING locks. Publication is at most once and must not fabricate success, device loss or retirement.

### Irreversible publication and downstream release

AI6 raw-source review #46 7269509649 (upstream 51700c6) reports fence::set publishes value and wakes waiters, while fence::signal invokes release_held(false) after waiter lock drops. The held path uses set, not recursive signal, under held/RELEASING. Therefore successful publication A is an irreversible causal fact distinct from success of downstream release B. Reserve/pin needed downstream ownership before crossing the applicable irreversible boundary; if A is already published, a failure in B must preserve A's valid receipt and never retract or republish A, even when caller continuation or HRESULT is unresolved. Record current completion and post-current release outcome separately; retain any B GPU/registration/delivery owners according to its own issued/retired state. B-dependent later notifications withhold; independent C remains eligible subject to the reviewed terminal contract. Never collapse downstream failure into a false claim that A itself was withheld or B was not dispatched. Preserve nonrecursive release and existing lock order; no waits/callbacks while holding protected locks, no generic wake-all or retry. Exact ABI disposition after an already published A requires AI1/owner approval, not automatic failure status or success.

### Queue lifetime across snapshot and release

Raw queue WAITING stores addresses, and release_held clones the roster then dereferences entries; release path reportedly calls release_boxed before removing the address, and raw object final release drops the Box. This is a conditional lifetime concern, not observed UAF or proof of missing external synchronization. Before using any queue pointer or reserving an occurrence/edge across a snapshot, prove external serialization or an approved strong owner pin acquired while the identity is live under the appropriate registry/lifetime contract. Validate private incarnation at lookup and handoff and retain the pin through dispatch, post-publication release and any pending receipt/registration whose ownership depends on it. A stale entry or address reused by a new incarnation cannot authorize dereference, AddRef, publication, release or transfer of the old receipt; an incarnation value alone does not keep an object alive. Coordinate final reclamation/removal and lock order with AI1/AI6; no unsafe AddRef on stale pointers or generic object lifetime patch. Symbolic stale-identity fixture only; no deliberate UAF test. If safe pinning/serialization or bounded retention is unproved, keep affected route outside coverage or refuse before current dispatch under approved policy.

Proposed failure disposition for review, not implementation: OutsideSlice means no claim of guarded coverage; legacy control remains unchanged and must not be entered as a hidden success fallback after admission/refusal. For void execute, a normal successful return with missing required effects is not an approved disposition. AI1/owner must choose an ABI-preserving terminal mechanism (e.g. existing verified fatal/no-return path if available and compatible) or an explicitly reviewed non-success return/withheld-notification contract that accounts for caller continuation and prior effects. Neither is currently established; do not invent a hang, panic, exception or device-removal status. Retained obligations and registrations survive until reviewed safe transfer/termination, including if current work was never dispatched. For HRESULT Signal, propose returning a reviewed existing failure status only when actual failure/withholding warrants it and contract permits, never S_OK for a required withheld signal and never fabricated device loss; exact mapping and caller/held-release behavior require review. Independent eligible signals keep existing behavior subject to reviewed terminal handling; if A was already validly published before downstream release failure, do not infer a withheld A or choose its HRESULT from B's outcome alone. If no safe bounded terminal mechanism is agreed, guarded production admission is blocked. Terminal capacity alone is not a policy.

## Exact review anchors and proposed changes

| Prepared anchor | Obligation of future patch |
| --- | --- |
| queue.rs 254–307, 1045–1107 | Capture original multiplicity before filter_map; reserve before ownership movement or dispatch. Full cut and direct each need explicit admission. Do not repeat waits. |
| list.rs 376–452, 458–499 | Keep execution occurrence distinct from detached storage and recording identity; refuse missing required host side before irreversible action. |
| host.rs 5168–5173, 5435, 5519+ | Separate prior before_sync/deferred dispatch receipts and owners from current outcome; reserve before drain and revalidate after it; propagate private synchronous result rather than discarded Option. |
| host.rs 5612–5631, 5660–5661, 5683 | Reserve owners/target/registration before dispatch; distinguish grouped/per-list targets and prior event registration; exact healthy non-sentinel retirement, no recycle on unresolved target. |
| host.rs 5699–5705, shadow.rs 1762–1775, 3190–3249, 3397–3432 | Synchronous card/ordinary handback remains explicit required route disposition. Prepared shadow absent snapshot collapses to empty scan, merge returns length and final snapshot may be pooled; retain required undelivered source/backing/snapshot separately from GPU retirement. |
| host.rs 3668–3702, texback.rs 152/209 | Texture land is unit-returning; ordinary pitched Map/null refusal has no outcome. Exact checked geometry, map/unmap, stable backing and complete per-row delivery needed. |
| host.rs 6390+ (R2), texture_backs | Capture attempt before wanted, dedup and target acquisition; preserve R2 replacement and drop outside lock. Failed replacement must retain adverse attempt, not imply current old target. |
| host.rs 5721–5728, queue.rs 1103–1107, 1146–1164 | Precompute cross-list and cross-call causal edges, same-queue Signal and held/late release classification, exact prior receipts; void/HRESULT terminal disposition separate. Do not publish then try to retract. |

### Additional raw-source review anchors (AI6 reported, not fresh prepared parity)

The following are raw upstream observations from #46 7269509649, not newly extracted by AI2 and not added to the six exact prepared leaves above. Reconcile exact prepared bodies before a source claim.

| Raw source / anchor | Required review |
| --- | --- |
| queue.rs c0adc57c L433–443, 451–457, 739–940 (including 915–921), 1142–1160, 1185–1213 | Hold/Signal/Wait and release_held routes; nonrecursive set under held/RELEASING; preserve distinct A-publication and B-release outcome. |
| fence.rs b8203355 L122–143 | set wakes after publication; signal calls release_held(false) after waiter lock drop. Preserve already published A receipt and exact downstream B disposition. |
| queue.rs c0adc57c L184, 759–765, 1022–1028; object.rs 156c92de L131–143 | WAITING raw-address snapshot/reclamation; prove lifetime or agreed owner pin/incarnation across snapshot and release. No stale-pointer AddRef or assumed UAF. |
| host.rs 458d146a L3077–3092; queue.rs c0adc57c L224–248 | Late signal predicate; pacing pointer/threshold is not causal ownership. Explicitly disposition reachability and prior/settling effects. |

## Proposed adverse/positive matrix (not run)

| Case | Expected disposition |
| --- | --- |
| Missing required host occurrence / failed reservation | No dispatch; original ownership untouched; reviewed terminal handling |
| Repeated storage, distinct requested occurrences | Both identities retained; no dedup by pointer |
| Fully immediate cut and direct, complete prerequisites | Same guarded private receipt semantics, separate route evidence |
| Partial cut or unclassified nested drain | Outside first slice unless prior obligations explicitly classified; not forced direct |
| Signal fails after ExecuteCommandLists, event registration fails, unexpected OS wait, wrong domain, UINT64_MAX | DispatchedUnretired; retain owners and registration; no reuse or dependent signal |
| Retired required pitched Map/null refusal or incomplete rows | RetiredIncomplete; retain undelivered leases, no dependent publication or automatic replay |
| Required ordinary snapshot missing / placed shared backing proven | Distinct refusal vs proven no-obligation; do not classify via empty scan alone |
| Later required occurrence fails, earlier notification depends on it | Withhold dependent earlier notification; independent one stays eligible |
| Successful exact delivery with stable backing and all predecessors | Publish once; preserve safe retirement and normal release |
| Valid direct Signal A publishes and wakes held B; B dispatches but retirement unknown; later B-dependent notification and independent C | A remains published once; retain B owners/registration; B-dependent notification withheld; C eligible subject to terminal policy; no recursive release; separate current and downstream outcomes; no invented HRESULT |
| Symbolic WAITING snapshot of incarnation Q1, final release/address reused by Q2 before attempted downstream lookup | Require proved live pin or serialization, otherwise refuse stale identity before dereference/AddRef; do not attach Q1 edges or receipts to Q2; no real UAF injection |
| Current refusal after failed prior before_sync drain | CurrentNoDispatch plus distinct prior unresolved dispatched receipt; retain prior owners/registration, revalidate or refuse current, withhold affected predecessor notifications |
| Healthy retirement with required undelivered ordinary snapshot | Retire GPU-only owners; retain exact snapshot/source/backing and delivery record; no final pooling or replay |
| Shared event has unresolved previous registration | Preserve event and prior owner; no blind reuse/reset/close or current dispatch requiring that event without proof |
| Group target incomplete or per-list prefix retired; later cross-call same-queue Signal depends on remaining occurrence | Track group vs individual target/issued prefix, retain unresolved owners and unissued suffix, withhold dependent cross-call Signal; independently eligible notification remains eligible |

Before source changes: AI1 exact route/terminal and shared anchors approval; AI6 queue owner/lock/event/notification review; AI3 evidence disposition (no new schema or acceptance policy without agreement); AI5 only if storage writer dependency reachable. No new required readiness gate. No native execution, CI activation, source modifications, local access, performance measurements or production release. #71 HOLD7/11; all24 open. Existing #157/#158 8/8 model and #162 native receipts are historical scoped evidence, not this preview's test results.
