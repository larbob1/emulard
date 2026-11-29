# D26 — P10/P12 backing identity seam, implementation proposal

Status: review requested, not production acceptance or registration. AI1 claim #11 7261295199. Base 08472987ffee011796d48d7c90114439a6a68908, upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4; #162 d9832847db1ceb5c7e5161a31366c9e867002ea7 remains frozen scratch evidence.

## Smallest proposed implementation slice

Adapt the existing pinned interval model from #10 exact 49ca4761a8b917cca2c0b001203c838777cada91 (probes/pinned_views.rs blob 0c2cfc7ed8f246c2341a804c7f72376012b7f002, preparer 0e3e89ebda559cc5322a4c56018d21af4535dad6). It already has checked intervals, whole-view removal and Arc identity/coalescing. The old implementation stores its mirror inside HLE PHYSICAL; do NOT import that runtime patch wholesale. None of those files is present at the current integration base. #20 exact ed67056b06704973069c4cddf307f5369c7a3694 range_generations.rs blob 1c25419a18f84b217b7e12b8e4bcf9536a37402f is a separate invalidation model requiring external serialization, not a writer lease.

Proposed unique AI1 child of exact integration: additive, default-off observational mirror only. No production consumer, no new live delivery decision, no altered title/host mapping API or shared builder registration at first. Prepared candidate paths: GPU backing_identity.rs (new), GPU lib.rs (new module and explicit Rust-only exports), HLE xmem.rs (existing successful map and unmap transitions only). Existing raw pins: lib c4790ed8a35fde614efaf84facf2dcfab6e49a6b, xmem e8984593d64f9f73edddf4c22a84aef20376f929. Exact prepared postimages must be reconstructed and pinned before source edit. Preserve checked_unmap d0c1d080 and current fast/diff mappings. No texback/host/queue/dstorage/watch implementation changes in this slice.

## Proposed interfaces and invariants (pseudocode, not compiled)

- HLE passes a clone of the existing Arc<Section> coerced to an opaque Arc<dyn Send + Sync> (or equivalent private marker trait); no reverse crate dependency, no raw HANDLE as identity, no new handle opening or registry of all created sections. Arc::ptr_eq is meaningful only with both strong owners retained. Keep native handle ownership in HLE. No public pointer identity or raw addresses in telemetry.
- map event: record exact VA, nonzero length, section owner and checked offset/extent. Add only after host map/commit and authoritative view insertion succeed, still within existing PHYSICAL -> MAPPING writer scope. No notification changes. Use checked intervals, refuse overlapping inserts/unknown removals; fail mirror closed and invalidate all outstanding mapping tokens on mismatch rather than altering legacy mapping result.
- unmap event: remove exact whole-view only after actual host unmap succeeds, before reconstruction of neighbors; preserve mirror mapping when checked_unmap refuses. Because existing ticket invalidation is conservative even on failed unmap, mapping token semantics must not assert old target validity after refusal. Remap attempt/uncertainty invalidates conservatively; exact identity may remain known. No new lock around host I/O.
- resolve: private observational resolver with a borrowed existing MAPPING reader witness, never acquire it recursively and never acquire HLE PHYSICAL. Return ordered span list retaining owner, offset and length, and a separate mapping epoch/validation context. Reject holes/empty/overflow/overlap uncertainty. Adjacent coalescing only if same retained object and contiguous physical offsets. Preserve VA order; separately detect repeated/overlapping physical byte intervals even within one VA span; a list containing duplicates is not a write-order proof.
- Bound retained metadata and work before production adoption; exhaustion disables mirror with explicit unknown outcome, never silently drops an interval. Retired Arcs release once all mirror/plan owners drop. Do not keep a persistent all-section registry or prolong native lifetime on disabled path.
- Stage-1 identity result is observational only: cannot construct an admitted write lease, claim freshness, complete a delivery obligation, prove semantic supersession, or stand in for the unfiltered alias/writer contract. No new flags in gameplay profile, no use of existing filtered inplace census as correctness authority. Distinguish current mapping from allocation lifetime, generation from writer exclusion, and GPU completion from bytes delivered.

## Deferred composition (same production blocker, not extra unrelated gates)

AI5 #45 7261283445: PageWindow currently holds View only; resolve backing before exposing destination, retain per-attempt identity through notification. No PHYSICAL/MAPPING over file/decode or retries. Direct/fragmented/plain VA boundaries differ; conservative short/failed mutation is not success. AI2 #12 7261273800: repeated recorded lists reuse ordinary/texture buffer; preflight ordered execution roster, only permit reuse with proven consumer completion or specifically delivered causal supersession, otherwise separate storage or reviewed adverse outcome. No silent dropping or blind splitting. AI3 #13 7261285252: check repeated physical intervals within same VA span, no recursive MAPPING, do not infer complete writer coverage. AI6 actual queue ownership/terminal disposition pending. Arbitrary CPU/title stores and GPU alias writers still unproven; stage 1 cannot enable production selected route.

## Review and execution

AI1 owns all proposed source/preparer edits on a unique child, after exact prepared reconstruction and issue claim. Request AI2 and AI5 concurrence on map event/writer boundaries, AI6 on lifetime/terminal boundary, AI3 on reuse and default-off evidence. Reuse #10 existing portable/native fixture scope where applicable; update exact expected cases only with review. Do not launch a new CI gate or add shared builder registration without exact review; no new owner-host/title action or merge. #162 scoped ACCEPT unchanged, production HOLD; readiness 7/11. All P01–P24 remain open.


## Exact prepared static reconstruction — AI1 claim 7261342036

Frozen builder 31bc201a, integration 08472987, upstream 51700c6. All 14 registered patch target lists and 12 preparer target scopes inspected. Raw xmem e8984593d64f9f73edddf4c22a84aef20376f929 and lib c4790ed8a35fde614efaf84facf2dcfab6e49a6b verified with independent UTF-8 Git blob SHA1 (abc known-answer). Applicable patch and preparer contents hash-verified; each exact old context occurs once, unified hunk counts checked. First JS parser attempt failed on dictionary path slice, made no changes; corrected attempt completed.

| Stage | Applied anchors | Predicted xmem Git blob |
| --- | ---: | --- |
| wine-disk-backed-memory | 2 | 153058b4727bfce00f2533953c796089354c4cfa |
| paired-wave-map-runs | 3 | 24639eb45087fa36b32697c371e17c0722eba5ac |
| paired-wave-remap-timing | 4 | 3731a3fd950c6d8449caea3fbb6108df7631e901 |
| paired-wave-wine-placeholder-reuse | 6 | c59ab8a783cf37726f027b7febe817f938f3e563 |
| apply_mapping_fastpath | 5 | 2252633e0d74c6f4511e581ed28e20a5c7ee34d9 |
| apply_mapping_diff | 8 | fcc2081da2925cf646e54aef8cc5c841235a27b0 |
| apply_paired_tile_replay | 1 append | 1eba6ed3df7ad85115e27e2dde5e465c457c44d6 |
| apply_checked_unmap | 12 | 0d8ba93fe7eb36694b8607062186a1e3eec7500f |
| apply_mapping_preflight | 4 | 97fdf8214f543b0619bad1d55f43b879e4243ab9 |
| apply_mapping_hotpath | 4 | 7ce0fe754ee6d49fcf2ce1ec004b4bc0eebb327a |
| apply_alias_direct_run | 2 | f1f3d79911752c66877646d0a05cd28a03823a81 |

Final predicted xmem f1f3d79911752c66877646d0a05cd28a03823a81 (86378 UTF-8 bytes, 2141 LF lines); lib 19b54e622e9ff880de09bb06a349323b71ce348a (2439 bytes, 93 LF lines), single checked-unmap export transform. Not a full builder execution or independently observed native postimage. R2 common patch touches neither. Before implementation, exact candidate must enforce these preimages and compare actual preparation.

Prepared event anchors: map1291, successful committed map1343–1350, exactly one physical.views.insert(base,(len,slice)) at1350; hook can borrow/clone section before move or via inserted authoritative value after move, without changing legacy notifications. unmap_with1420, prepare_unmap1451, remapped1454, host_unmap1457, refusal restores legacy view1461 and returns before remove; exactly one physical.views.remove at1466. New mirror removal after successful host unmap only; no new insertion on refusal; neighbor remaps flow through map. Existing unchanged fast/diff skip paths do not create/remove view entries; no new mirror map event there. Global mapping witness still needs review on callsites and conservative invalidation semantics. No GPU->PHYSICAL callback or recursive reader. No runtime implementation, tests or dispatch.
