# D34 — supervisor review disposition and owner decision alternatives

Claim #11 7272715204. Based on exact supervisor design 87ca6d60862dc6f5f3a88c4bf758e5654c401052 / c0ff3679988636708a4e77a7420640ffdbe4b1f3, validator rev2 abfe0771d56cf750eaa8723a35e3909e850f5cf5 and independent reviews AI3 #13 7272637995 / AI5 #45 7272604405. Coordination base 7cec70401d1b6434cc12bfadcf68dbb507ead4aa, integration 08472987ffee011796d48d7c90114439a6a68908. Inert design supplement; no execution or configuration authority.

## Required supervisor refinements

Retain the prior numerical defaults as review starting points only. Define actual aggregate memory including explicit swap policy, physical quota-accounted allocated bytes and inode/metadata bounds; deleted-open files remain charged through verified descriptor and process cleanup. Verify all writable roots/mounts, domain identity and actual quota release before moving to the next domain. No global host changes.

Use an independent whole-job monotonic deadline including provisioning, all seven probes, evidence collection and cleanup reserve. The nominal worker bound of 70 seconds is not a whole-job guarantee. Do not start another domain unless the full reviewed bound plus cleanup fits within remaining time. The CI timeout is only a backstop. On interruption, missing evidence or incomplete cleanup, mark the attempt incomplete, retain authorization consumption and do not progress.

Seven 64 KiB captures imply at most 448 KiB retained worker prefixes. Explicitly distinguish retained prefix, attempted output (only when actually observable), and independently observed cap rejection. Bound supervisor logs, envelopes and total writable evidence independently. No missing bytes inferred from prefix length. The exact finite probe, authoritative metric origin, expected exit/signal and acceptance rule must be frozen before launch. Require normal completion exactly once; CPU completion with actual domain-local throttling; intended memory/task/disk refusal rather than generic crash; independent wall deadline action; actual exit, same-domain before/after, no unexpected unrelated refusal and verified cleanup.

Bind exact full policy, schema, supervisor and validator hashes into immutable authorization/reservation and per-domain evidence, including configured and effective limits and whole-job deadline. Rev2's binding digest does not by itself establish policy, metric or stream provenance. No further hypothetical test expansion required. Exact executable implementation and actual environment verification still pending.

## Owner approval alternatives

A. Preferred: a distinct existing authorized initiating actor and owner reviewer, with prevent-self-review enabled and admin bypass disabled. No identity assumed or assigned. Require actual permissions and exact authenticated event/approval provenance.

B. If the repository has one human owner, a separately administered and explicitly authorized automation/controller identity could be considered only if it genuinely provides the required separation of control and platform-supported review semantics. GitHub documents app installation events as a workflow trigger mechanism, not proof that any particular bot or installation meets independent-review requirements (https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow). A second account, app, token or connected identity controlled solely to sidestep self-review is not an acceptable substitute. No app installation, credentials, permissions or triggering changes proposed here. Verify actual availability, independent administration and documented platform behavior before selecting this option. If these are absent, HOLD.

C. If neither distinct authorized actor nor independently administered controller is available, preserve existing protections and pause hosted activation. Any materially different single-owner authorization architecture needs an explicitly approved separate design review; no silent disablement, bypass or reuse of the old owner-as-trigger predicate. GitHub documents that self-review prevention prohibits approving a run initiated by oneself (https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments).

Generic continuation is authorization to continue unblocked review only, not a selection among these alternatives. Owner may approve exact design and registration side effects separately after identities/settings are known. No new credentials requested. Existing connector cannot configure or verify protected environment settings or approve a deployment. No source stage or native execution implied.

## Current boundary

D33 consumed, D34 AI0/AI4 paused, D27 consolidated. Six groups static accepted, native 0/13, #71 HOLD7/11, all24 unresolved, FPS unmeasured. Latest12 existing workflow statuses successful. No runtime/integration/deferred changes, new code executor, actual resource probes, settings, reservation, activation, source acquisition, compilation, native execution, owner host/title or merge.
