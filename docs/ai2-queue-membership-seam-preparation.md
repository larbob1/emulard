# AI2 queue membership / producer handoff — inert test-only seam preparation

P13/P14/P21. Claim #12 7270751898; AI1 scope approval #12 7270729530 / #11 7270734399; AI6 #12 7270651605 accepted revision 7 design only. Parent #175 exact 70d23a9fd1869070f4f352c366093af6a5955230, integration 08472987ffee011796d48d7c90114439a6a68908, upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4. This separate child keeps #175 fixed. Inert proposal only; no fixture implementation, application, execution, registration, production or terminal/ABI policy selection.

## Fresh selected prepared-source receipt

Existing #173 source-only run 46326586281 artifact 15333790150 downloaded and inspected in an isolated agent container. ZIP SHA256 5aa44cec187d61b7ef473e4ced6273baf15918570c605d3346a6acc7056813b0; sole source.json; schema emulard-typed-source-v1, 194 distinct path rows, strict base64 and Git blob SHA1 recomputed for five selected leaves. Under crates/victory-gpu/src:

| Leaf | Bytes | Git blob |
| --- | ---: | --- |
| queue.rs | 70859 | af59e827f75e050e3be49722ab0a704c0ec6cbb6 |
| object.rs | 13179 | 156c92ded4c0e72532223dbba2e18643838a062a |
| fence.rs | 13834 | b82033550223aa628bd75a700c22465f3a5ca389 |
| host.rs | 443939 | 88acbb3b2cf550cdf2303685fcc32249f9e46328 |
| list.rs | 87721 | 3bf89f3c9b17f14c2ec4fa4480e3378e6ac8857e |

Historical selected transport only, not a fresh builder run or whole-tree #162/#175 parity. #175 parent is a review document, not runtime source. R2 host preimage previously verified 031a65c1; R2 hunk outside the host ranges below (prior review), not reapplied here. Before an executable proposal, repin actual chosen control preparation, mode, full leaf hashes and each exact byte range. Refuse drift; don't transplant line numbers into another source.

## Unique byte anchors for review

SHA256 hashes of inclusive line spans using original LF bytes including terminating newline; each exact span occurs once in its selected leaf. These are observation-boundary proposals, not patch hunks or permission to edit runtime.

| Prepared leaf / lines | SHA256 | Intended observation |
| --- | --- | --- |
| queue 322–336 | 461a5cd5316c5adab883e67387b50e6107e13b5a31d1559598bd7eba778f6dfa | cut append under held, separate WAITING registration, release request |
| queue 419–427 | 314be1b53183cc38c1da838f50c6521d4e6be00e3a39da4b2626c2649c8a4c42 | split append / registration / release request |
| queue 433–443 | 52df5b28d7e23b5d8b4b0877eade489e15f72c33936d4383f5ed2904e0207839 | hold false vs append behind nonempty; no new registry insertion |
| queue 451–458 | 6097badaa98f98212bf42ea5197347420c1797583290665b47346ef972598da1 | synchronous scan call vs async wake request |
| queue 715–725 | 6f04c559b01196d5a762c5650a739e945ce05c9368b7ca3e6f11c3e28d990100 | joined marker removal, current emptiness and unlink while held remains locked |
| queue 739–770 | df17fee646c2b2aa63cd0ccbf71129b64ada0bab249301cc8510a3deae700d78 | actual scan/RELEASING and snapshot; safe live test owner before dereference |
| queue 831–843 | fc5d3ea024c84e8aed7a9f23c1949c1fa348517e105dcb1437cfd5c8ba0d4ab7 | joined Running marker and unlocked send boundary |
| queue 905–930 | 6d503bffb12ee73f781455617907a8ac22dd891492da3e13f5a8edf93cfa7dd2 | Running around present, signals, held-drain emptiness and unlink |
| queue 1022–1029 | b6bc39ca59f77535d0b356a52dec18edae630021f14364634939a94da44ca1ef | release_boxed before address-only unlink; symbolic old-slot control only |
| queue 1063–1080 | 0607c3cc3df8e5a87bf844141edd3038f1cebf18b8ba3c2ba0387d9280d32faa | whole-path unmet wait append/register, then separate hold decision |
| queue 1096–1107 | b72a52bb692cba4562f29e237324782f2ac2b57978bba4a27ed2a9385e831d68 | kept return (no explicit release call) vs actual direct execute and release |
| queue 1189–1218 | 7dcef71fbd1f48f56bb48ea1ec76decbeacebaf38f633d3c5623e7e974ff9714 | Wait behind/append, conditional registration, explicit release request |
| object 131–143 | 993f78c1543c3f40f110140751e905ec14bbe197d10fa15d296e7e312684c025 | final Box reclamation boundary; no test dereference after final release |
| fence 122–143 | 0f3757fcc9cdf636b45d3ddc32636f55c7c69e9ad4bf54336214988f31b31603 | commit and waiter attempts vs downstream release request |

Host lock constraints in #175 remain normative; selected host spans also independently fingerprinted in archive: 3220–3236 SHA256 56f2742b4babc861249f2c552ea9b329e966c2c12d9f561c7235ed36cb97a6f4; 3251–3257 e174fec8e50e0a313e87f48af2b5520f590e5b1c70cf55fe535eec1d751db220; 3292–3304 f6dfbc7228b35a8cc697c655f349cf5c273dd41a74146efd3968f41c846e72ae; 4968–4970 fb7f84b9954397a249e13624d14227c4e8e0ffc1e882cb2caf073f5c47ed2869; 5004–5010 f686c9efa0504e4563833c36642336dafc2bfa329d0e1a1d6d3293e7db2363b5; 5409–5426 245b196583dcb14072800cdbff04d3508009afb89e66c0bfed3d1f55fb9edc98; 5444–5458 16cd1fdf00b25c0493d9a59995c78e373acae36725b967ac60c517a6c12b3c71 (all once). No host edits proposed.

## Baseline route and observer design

Baseline joined cleanup and held drain already keep held locked across current emptiness and WAITING removal: the stale-empty schedule is an adverse future-design control, not demonstrated existing race. Preserve held -> WAITING ordering, not WAITING -> held. Cut/split/Wait append and register under separate acquisitions; live producer handoff legitimately bridges this gap. Whole-path unmet waits may drain between registration and subsequent hold; classify kept vs direct route from actual hold result, not from earlier snapshot. hold(false) makes no obligation; hold(true) adds behind an existing nonempty line. Whole kept return has no explicit release request; do not fabricate wake, rely on a modeled publisher, or force flags. Existing effective route and external publisher dependency remain unresolved.

Propose test-only, invocation-private, pre-reserved fixed receipt slots: synthetic owner ID, producer sequence, route, exact pending occurrence roster, event kind, local ordinal, observed membership result/known state, Running/Joined state, handoff begin/end, actual scan/issue and return markers. Reserve exact per-case maximum before entry and mark overflow/incomplete invalid; no global telemetry, allocation, callbacks, IO, blocking or additional lock acquisition inside protected paths. Record facts at the lock boundary using only already-owned locals; do not read both held and WAITING without existing guards or infer a coherent snapshot from independently timed receipts. Do not use a global ordering counter as causality; use explicit per-producer order and deterministic outside-lock barrier acknowledgements. If safe receipt storage/ownership or a needed boundary is not available under the actual guards, keep case unimplemented. Do not use observer flags as substitute for actual membership/dispatch/retirement. No schema change. Before any proposed executable patch, show exact observer placement and no-op non-test compilation/removal; AI1/AI6 lock review and AI3 oracle review.

For safe matched positive controls, retain a separate real live owner for the full case and confirm owner release after producer/scan joins. No final external owner race on a real pointer, no intentional stale dereference or AddRef, no real slot reuse, no raw handle corruption, no deliberately hung lock or GPU work. Final external release/retirement and alternate registry representation remain symbolic pending an approved owner protocol. Avoid fake host/GPU dispatch counted as real; explicit modeled dispatch receipts cannot certify actual GPU issue. Run the narrow membership-only seam only if approved separately, no actual title or new flag forcing; any future actual issue/retirement observation needs separately reviewed route and fixture.

## Proposed initial case roster (all unrun)

| ID | Case | Required matched/adverse receipt |
| --- | --- | --- |
| Q0 | genuinely empty joined and held-drain cleanup | two distinct site receipts, current empty under held through actual removal; no pending or Running; exact membership and subsequent producer return |
| Q1 | cut/split/Wait append before register | separate producer-live, append, registration and actual release request/scan; pending gap not classified as loss when live handoff restores it; actual pending roster and producer return |
| Q2 | drain before delayed registration vs new work inserted before cleanup | baseline current locked recheck and symbolic stale-observation-only negative; no pending abandonment, separate eventual rediscovery from demonstrated progress, match membership and producer return |
| Q3 | Running/Joined mark across unlocked send | exact head mark and tail order, no overtaking; symbolic negative only, no real host dispatch if unavailable |
| Q4 | whole unmet wait append/register, then hold true vs drained-before-hold false | exact hold decision, kept return vs direct path; no invented release request; actual publisher/scan receipt required if claiming progress, otherwise unresolved |
| Q5 | hold behind nonempty vs empty | exact append/false outcomes, no phantom registry admission; separate earlier owner/handoff from this call |
| Q6 | old/new synthetic slot identity cleanup before/after reuse and duplicate cleanup | three site classifications; stale-address-only negative symbolic, matched exact ownership/identity removal; no real pointer or final-owner exercise |
| Q7 | final external owner vs transient live owner | symbolic logical closure/unlink/pin drain/reclamation, no self-pin-only policy, unresolved pending obligation stays unresolved |
| Q8 | A commits, coalesced scan/changed target/WHY_CARD_DONE | modeled distinction commit/scan/request vs zero/one/multiple B issues, no per-A poke requirement; real helper/host route outside initial fixture unless approved |

Nine case groups, not nine tests or a replacement for #175's 44 proposed rows. Exact executable roster, count, safe harness barriers, actual owner representation and progress oracle await review; do not register or run. Terminal/ABI/actual issue closure and effective route remain HOLD. D27 consolidated, D34 AI0/AI4 paused, #71 HOLD7/11, all24 unresolved. No performance claim, native CI, owner host or merge.
