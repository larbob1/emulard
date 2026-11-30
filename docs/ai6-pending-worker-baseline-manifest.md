# AI6 P18/P24 baseline witness — draft manifest

Draft only under AI1 #46 7270878574 / #11 7270885446, claim #46 7270901613. Parent 90f07cbbb95d097f0b54e7f130c45331228d62f8; integration 08472987ffee011796d48d7c90114439a6a68908; upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4. Historical selected source receipt #46 7270845882 / #11 7270885446, not fresh prepared-tree parity.

| Exact draft input | Git blob |
| --- | --- |
| historical/raw xasync.rs (45102 bytes) | 068d75f2a8a50b7a4f0ec7a45e9c849c657bcde1 |
| tools/ai6_pending_worker_baseline_fixture.rs | b657f9907dbfe421ceb739355cf9c001f8081cb6 |
| tools/ai6_prepare_pending_worker_baseline.py | a60a9c2fb9ebe1ad335152a0c68d1b0749b0ffb7 |
| prospective xasync.rs (58318 bytes) | 0a13f97606e2e5a8ad04966ff48653c2ac3d46d3 |

Seven unique exact string replacements and append of the exact fixture. Actual in-memory JavaScript transformation and independent Git blob calculation against connector text (raw/fixture/preparer input hashes verified). No runtime checkout changed, no prospective file written to runtime tree. The Python draft is **read-only**: verifies actual fresh chosen preimage, fixture, each unique anchor and prospective hash, emits a receipt, has no apply/write mode. Python preparer itself not executed; no Rust compilation or execution. Before any separate application approval, verify freshly chosen control preparation, intended mode and exact inputs, review all hunks and hash, and independently validate actual applied postimage/changed paths. Reject drift. Test-only hooks are cfg(test); no non-test binary equivalence proven until separately authorized validation.

## Frozen initial draft roster

| Case | Expected result | Suppression |
| --- | --- | --- |
| ai6_b_n1_bytes | S_OK, payload 010203, size/used 3, one GET_RESULT before removal/cleanup/drop | none |
| ai6_b_n2_error | E_INVALIDARG, untouched size/used/buffer sentinels, zero GET_RESULT | none |
| ai6_b_n3_zero | S_OK size/used 0, untouched unused output, zero GET_RESULT | none |
| ai6_b_c1_cancel_ok | E_ABORT, untouched outputs, old Data dropped before worker closure return | exactly one Ok pre-deref |
| ai6_b_c2_cancel_err | E_ABORT, untouched outputs, old Data dropped before worker closure return | exactly one Err prelookup |

Five proposed ignored test names in an inert fixture file; no actual suite registration or run. R1/R2 reuse cases deferred to separate safe-slot review, R3 excluded pending contract, C4 characterization, C3 result-after-cancel later. No candidate repair, actual invalid dereference, stale pointer reuse, modal UI/title, schedule or wait expansion. B guards suppress the attempted boundary before access, not a corrected candidate result; unexpected suppression fails. Ok interception is not a later lookup observation, Err interception is not a Data attempt.

## Ownership and receipt review

Standalone explicit manual work/completion ports, no other dispatchers/monitor/composite, block and queue live until join/drain and result consumption. Actual worker handle captured outside done/map locks, worker-scoped owned Arc sidecar distinct from provider Data; entered and release channels with bounded timeout; cancel returns and physical drop receipt acquired before release. No worker wait under protected locks. Separate actual worker join confirmation from work closure return; bounded is_finished check then join. Future single-case disposable process required; test-harness abort on failure/timeout prevents unwind while a callback/worker/block is live (not a production terminal mechanism; review this failure disposition before any run). No sleep-as-absence oracle. Explicit manual dispatch once then false on known live nonterminated queue after join and no other producers. Successful immediate submit and fallback are not counted as manual delivery.

Journal pre-reserved 64 atomic slots; reservation count not commitment. Acquire committed slots after join and caller-driven operations; zero/overflow fails. Ordering assertions only on barrier-causal and same-thread edges; no global-order proof. TLS scoped sidecar on harness and worker, no global registry observer or extra lock/allocation inside done/map hooks. Actual registry removal, cancel provider entry, cleanup entry, physical destructor return, publication, submit mode, callback entry/exit, join, output and dispatch receipts separately recorded. Actual normal GET_RESULT invocation counted; nonempty result remains until retrieval. Full journal and bytes/sentinel output printed after all assertions. No claimed runtime pass. Test-only journal clone and guard placement, ignored-case isolation, failure diagnostics, ABI and non-test equivalence require AI1/AI3 code review. No native/CI activation, runtime application, compile, execution, owner host/title, merge or FPS. D27 consolidated, D34 AI0/AI4 paused.
