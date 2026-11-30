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

## Revision 2 — exact proposed test-only seam (not executable)

AI1 scoped preparation disposition [#45 7270669568](https://github.com/larbob1/emulard/issues/45#issuecomment-7270669568), [#11 7270674737](https://github.com/larbob1/emulard/issues/11#issuecomment-7270674737); AI3 oracle review [#13 7270551381](https://github.com/larbob1/emulard/issues/13#issuecomment-7270551381). Parent 5ffe869999c592df1796fa885ecca7b005f7ade6. The following supersedes tentative representation options for a **reference fixture proposal only**, not production representation selection. No executable patch, fixture, build or registration in this revision.

### Exact preimage and preparation

Repository integration base 08472987ffee011796d48d7c90114439a6a68908, upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4; target crates/victory-hle/src/modules/dstorage.rs. Frozen #174 dc684cf44b15abfbe2f3486681ff5204675ca332: builder 31bc201ad006b304542e8b03405c1a9090d76804, worker preparer 1fae3ab50c31ed8a3d77bf4cd063d5d8aca66d37, baseline fixture preparer ae25d229bd84cafb863d132ddd369e1ab737d023, fixture 169eb272c6b34150dfbbea345a6f21583ca0ec36, baseline postimage 80c3a6bf8d9424ca756a276aa9edd943f147f6c3. In-memory reconstruction from exact fetched raw text: computed Git blob 5fe9aba9aa336dcaace3c21e72040de4efb1e0dd; parsed two worker-preparer replacement pairs, each occurred once, applied only those historical transformations in memory; computed prepared Git blob bee5b9d71cb8f11c060b798485bd8e68391b36bd, inverse restored raw exactly. This is a single-file reconstruction, not a fresh full builder run or candidate correction application.

Proposed future files (not created): tools/prepare_storage_status_correction_native.py and probes/storage_status_correction_native.rs, with separate reference transform data as necessary. Use frozen builder/worker identity and disposable canonical checkout; require exact upstream HEAD, raw and prepared blobs, fixture and replacement manifest identities, unique full-span anchors, reversible edits, expected postimage hash, no unrelated changed paths. Dry-run and inverse before any apply; verify bytes again before write; preserve original line endings; fail closed on mismatch. No baseline preparer/fixture or shared build/CI file edits. Candidate postimage and fixture hashes deliberately unset until actual authorized implementation; no claim of prepared candidate parity.

### Reference representation

For C=max(capacity,2), separately preallocate read records C-1 and interval records C; bounded ordered index rosters may be additional O(C) storage, no per-interval C-length arrays. Each interval owns its earliest failure sentinel (HRESULT plus count of live preceding reads), **not a separately charged read record**. This addresses AI1 C=2 counterexample: failed tail followed by one pending read needs one read record and one embedded sentinel, never two read records. Use stable internal slot indices carried through admitted, held, queued and running phases; per-interval order can be a simple scan of a bounded lane-level roster. Append admissions after successful capacity check; seal current tail on marker admission, create next tail; marker identity is interval slot, not external array/index. On read finish, find its live position within interval; if no prior error or position is before sentinel frontier, record earlier error and frontier; otherwise retain error; remove read and adjust predecessor count. Publish submitted front interval only after its own outstanding reads zero and earlier markers retired; free interval only after publication or closed-lane discard with no live access. Do not retain failure history beyond earliest error. O(C) reference scans are acceptable for correctness fixture, not a performance optimization claim. No generation wrap or silent void-enqueue refusal. Existing lane/dispatch ID exhaustion and actual Rust allocation policy remain separate review items. Fixed records are theoretical counts, not measured memory/RSS; shared C-layout prototype not selected.

Non-Copy completion permit consumed once by reference finish (proposal: take owned Job by value; capture only destination_size/options measurement snapshot before move, call count with snapshot in same original finish→count→notify order). Check matched live lane, running seq and exact slot owner under scheduler lock before release/reclaim; no duplicate real finish or invented recovery for an impossible ownership mismatch. All existing direct test finish calls must be adapted in disposable reference only, using owned jobs rather than borrowed indexed jobs (move into ordered local variables). Keep existing dispatch seq allocation, queue selection, staging charge, worker counts, clocks, external pending/AddRef/Drop, telemetry timing and notifications. No change to public ABI or worker startup behavior. On close, clear admitted non-running owners/statuses; running owners retain slot/charge until finish; suppress closed-lane publication, drain before lane removal. A blocked-unadmitted command owns no ledger slot.

### Prepared anchor inventory and requested replacements

All listed prepared anchors below occur once, except bare 'fn enqueue_status(' (two occurrences: public and test helper); require full extern signature for public anchor, not the ambiguous substring. Prepared line positions are audit aids, not patch offsets. Full-span preimages must be pinned in the subsequent executable proposal.

| Anchor (prepared) | Line | Proposed disposable change |
| --- | ---: | --- |
| struct Lane { | 364 | add bounded reference metadata, replace failures map only in candidate arm |
| struct Job { | 389 | carry exact read slot/owned completion |
| extern system create_queue | 186 | reserve new metadata before registry/ID mutation; C8 seam only, not whole-factory repair |
| worker lanes.finish(&job, result) / count(&job, started) | 539–540 | consumed completion then snapshot count; preserve actual wake sites |
| fn start(&mut self) -> Option<Job> | 592 | transfer admitted read slot through dispatch to running job |
| fn finish(&mut self, job: &Job, result: Result<(), HRESULT>) | 623 | validate live ownership, release once, update own interval then flush |
| fn submit_as(&mut self, id: u64, explicit: bool) | 647 | carry metadata through held/promotion; mark submitted only on actual promotion |
| fn new(priority: i8, capacity: u16) -> Lane | 690 | bounded reference pool construction; fallible metadata reserve seam distinct |
| fn flush(&mut self) | 715 | logical front-marker publication, no dispatch-sequence barrier |
| fn close_lane(id: u64) | 749 | retire dropped nonrunning records; preserve running drain |
| enum Command { | 807 | carry admitted identities separately from raw public commands |
| extern system enqueue_status | 840 | observe pre-lock pending/ref, no movement of those side effects |
| fn queue(this: QueueRef, command: Command) | 856 | successful admission shared helper, no allocation/ordinal before wait |
| lane.unsubmitted.push(command) | 889 | single ledger admission point under lock |
| fn a_queue_that_submits_itself_holds_reads_into_pages() | 1761 | insert distinct ignored correction fixture within existing tests module |

Raw direct test bypass inventory (line numbers before worker preparation): 
- 517: lanes.finish(&job, result);
- 528: fn count(&mut self, job: &Job, started: std::time::Instant) {
- 818: extern "system" fn enqueue_status(this: QueueRef, array: Array, index: u32) {
- 867: lane.unsubmitted.push(command);
- 1524: fn read(lanes: &mut Lanes, id: u64, options: u64, size: u32) {
- 1528: lane.unsubmitted.push(Command::Read(r));
- 1547: l.finish(&job, Ok(()));
- 1565: l.finish(&first, Ok(()));
- 1573: l.finish(&second, Ok(()));
- 1588: l.lanes.get_mut(&0).unwrap().unsubmitted.push(status(0));
- 1590: l.lanes.get_mut(&0).unwrap().unsubmitted.push(status(1));
- 1598: l.finish(&jobs[2], Ok(()));
- 1599: l.finish(&jobs[0], Ok(()));
- 1602: l.finish(&jobs[1], Err(INVALID_DATA));
- 1746: l.lanes.get_mut(&0).unwrap().unsubmitted.push(Command::Status(Status { array, index: 0 }));
- 1752: l.finish(&plain, Ok(()));
- 1759: l.finish(&paged, Ok(()));

Test-only scheduler helper must call same reference admission helper as real queue after controlled capacity predicate; direct raw pushes in prior tests are not allowed to bypass ledger. Preserve ordinary tests' schedules and expected results unless the new exact oracle identifies an intentional corrected discrepancy; do not rewrite frozen baseline. C0–C3 scheduler-only scripted results, no actual file/page memory dereference. C4/C5/C9 need separate real public-admission worker/condvar seam with deterministic barriers and actual return acknowledgements, not direct helper-only coverage. No test-only extra notify used as evidence; timeout/incomplete fails, no forced live thread failure. C8 reserve seam uses simulated metadata allocation refusal before publication only, with initialized output sentinel, ID/registry/ref checks; existing null-out side effects and remaining allocator failure not covered. C6 uses safe sidecar identity checks, no duplicate actual finish. C7 sequential external index reuse only.

### Refined exact oracle and receipts

C3: completed open-tail error before first marker, two consecutive empty markers, later failure after previous marker admission; required ordered results [earliest error, S_OK, S_OK, later error], no publication before front submitted, each error consumed once. C4/C5: observe pending/AddRef before wait, distinguish blocked-unadmitted ownership count from admitted slots; capture actual blocked producer return separately from close return (either order permitted), no publication on rejected command despite E_PENDING, observer retained until both returns and final ref balance; running staging released once. C8: scope to prepublication new metadata reserve seams, no whole-factory transaction claim. C9: separate actual wait-entry/predicate, capacity release cause, production notification, wake/predicate recheck and producer return; separately identify close wake and any harness signal. C0–C2 bind exact corrected B2 intermediate status/ref/roster, unchanged matched dispatch order, preserve original frozen adverse fixture. C10 actual nonempty selected test roster and per-profile counts required after registration review.

Per-case receipts bind arm, exact fixture/preparer/raw/prepared/postimage, profile, case and phase IDs, actual admission/dispatch/finish identities, running/status/ref/staging/ledger snapshots, expected publication, return and terminal balance. Missing/duplicate/timeout/guard intervention is incomplete/failure, not success. Separate debug/release and baseline/candidate receipts. All 11 groups remain unrun, no native/CI activation or production policy approved. Request AI1/AI3 exact revised proposal review before executable changes. D33 consumed, D34 AI4/AI0 paused, all24 open; FPS unmeasured.
