# D29 — Prepared HLE observational backing integration boundary

Claim #11 7264188651. Integration 08472987ffee011796d48d7c90114439a6a68908; upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4. #170 typed native fixture PASS 3/3, not caller integration. This is an exact prepared-source audit and implementation boundary, not a runtime patch or new acceptance gate.

## Actual source provenance

Downloaded artifact 15333790150 from #168 run 46319571965 into isolated sandbox, independently verified ZIP length 7798888 and SHA256 5aa44cec187d61b7ef473e4ced6273baf15918570c605d3346a6acc7056813b0. Sole member source.json, payload SHA256 8399293647b426e0b9ba5d1141988004fadca6b903cff557cb8412e658208c0f. Decoded 194 leaves and recomputed logical mode/Git SHA1/byte SHA256 inventory d6c8b1bf8d0ece59f3d57bbfcef97721915349dd8c4ba5bb831335df88a52824. No code execution from archive. Actual prepared xmem f1f3d79911752c66877646d0a05cd28a03823a81 matches earlier predicted preimage, watch 66ce0fb3d6f3e8b72b2a9efdca04135222c6eb07, GPU lib af49745232e3d101f972b52b055d75b596ec4f60 (already includes private backing module), backing_retirement f615531978ec7e293329cc13ff52a22c1ec97c01, HLE lib ed5b6321b5caf940b4cb0afe6c4fcb130efe9a91. Use source-only composition without appended test suffix. No archive or game files committed.

## Actual mutation and callers

| Prepared xmem anchor | Contract |
| --- | --- |
| Section 345, allocation 472–523 | Retain checked allocation extent in Section(handle, extent); exactly one constructor; existing handle and CloseHandle unchanged. |
| XMemMapPhysicalPages 742–841 | Outer receiver before PHYSICAL acquisition; thread borrowed existing writer and mutable receiver into diff, unmap, map and fallback map_run. |
| XMemMapPhysicalPagesScatter 859–914 | Exact unchanged group at 890 does not create/remove topology; changed requests delegate to single-page outer mapping; do not introduce scatter-wide receiver or new writer lock. |
| map_alias 923–986 | Outer receiver before PHYSICAL, existing writer at 928. Thread through diff, alias_in_runs, alias_pages. Existing explicit PHYSICAL drops leave writer alive until scope exit. |
| apply_diff 1015, alias_in_runs 1172, map_run 1224, alias_pages 1261 | Pass same borrowed writer/receiver down all real mapping calls; unchanged branches preserve existing dirty notices; successful prefix events remain individual. |
| map 1291–1352 | Sentinel before host replace; on checked actual success publish after sole views.insert at 1350; obtain extent/offset from retained Slice. Failed commit rollback at 1338 ignores host cleanup result; conservatively revoke on uncertain cleanup, preserve legacy return. Unexpected non-null wrong-address return is not known refusal. |
| unmap 1404, unmap_with 1420–1498 | Borrow same writer/receiver; prepare_unmap failure must not masquerade as a successful removal; host refusal restores only legacy notification, no new mirror insert. Successful views.remove 1466 before neighbor map calls1491/1495; finish each event before borrowing receiver again. |
| injected unmap_with test 1802–1805 | Explicit outer receiver and existing writer; keep injected known refusal test behavior. |

Only one authoritative insertion and one removal found in prepared xmem. Private View::map at 567 and its uses 645/682/2017 are separate storage views, not authoritative title mapping; do not route them as mirror insertions.

## Narrow next implementation boundary

- Keep GPU generic model and internal ownership types private. Add a narrow Rust-only cross-crate facade with opaque retained owner (Arc<dyn Send + Sync>), existing concrete Remapping witness and outer receiver. Current module and every MappingObserver API are crate-private; watch exports constructor functions, not witness type. Avoid exporting mutable domain internals or acquiring locks recursively. Choose exact one process-lifetime observer initialized before first relevant map, immutable default-off decision, no late enable; diagnostic enable/default and caps require explicit review before use. No live consumer yet.
- Declare receiver before both existing guards so reverse lexical drop releases MAPPING, PHYSICAL, then newly retained owners (explicit PHYSICAL drops still leave writer held). Borrow it through helper calls; do not move an owning result into a temporary under guards. Keep legacy Slice/plan lifetimes and notifications unchanged; this does not prove legacy last-owner destruction is lock-neutral.
- On successful map insert use authoritative inserted Slice or retained source before its move; check index*PAGE and extent before erased Arc clone. Record refused only when absence of topology effects is established. Incomplete attempt invokes existing sticky revoke and detach; do not introduce retry or alter host return.
- Prepared watch writer at1093 and readers1109/1116 currently recover poison with into_inner; PHYSICAL at399 does likewise. Thus existing witness type alone does not prove healthy observation. Need explicit sticky revoke on all recovered poison paths, plus lawful eventual writer-side drain even if no new mapping arrives. A reader must not detach/drop owners. No extra global lock or call back into PHYSICAL while mapping held.
- Preserve disabled behavior: no allocation, Arc clone, observer lock or new notification on event path; static opt-in decision may be initialized before first map, no gameplay configuration change. Bound normal/emergency retention; caps not yet chosen. Plan ownership is not generation freshness, writer exclusion or delivery admission.
- Next source implementation should be an isolated exact-preimage preparer on unique branch, with only the facade/watch poison seam and HLE Section/guard/event changes necessary for observational integration. Use already accepted fixture evidence; targeted actual enabled/disabled map parity and guard-neutral retirement are relevant, not more caller-free repetition. No texture/host/queue/dstorage delivery changes in this first slice. Production semantic delivery, writer/alias stability, replay completion and terminal admission remain separate.

No runtime source edits or tests executed during this audit. No merge, owner-host/title launch or FPS. #71 HOLD; readiness 7/11, all24 deferred open.
