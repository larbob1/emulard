# D35 — concrete validation and deployment decision

Status: proposed, not approved for execution. Owner adopted D35 project authorization only (#11 7299310036); D27 execution HOLD remains. AI1 claim #11 7299669054.

## Reviewed dependency

Reservation revision 94506dd0c94e8204db17d559956263edca43ae48, blob 3156958068cd1c51b9f9b5e9acb1b2ed2d956b4f, coordination/proposals/d35_reservation_store.py.txt. Independent narrow static acceptances: AI3 #13 7299586369, AI2 #12 7299576666, AI5 #45 7299575742, AI6 #46 7299586107. Static review is not empirical proof.

## First proposed executable check: isolated synthetic SQLite only

Separate owner approval requested for this exact scope, not for CI, deployment, native cases or gameplay. Use only a disposable assistant-side sandbox (not the owner PC), Python >=3.12 and SQLite >=3.37 if already available. If unavailable, stop without installing or substituting. Materialize only the reviewed blob, verify Git blob identity before staging as a module, use a private fresh temporary directory and synthetic records; no credentials, upstream/candidate source, GitHub API from the test process, network, compiler, title, or production store. A reviewed fixed synthetic harness is required before execution. No automatic fallback/retry on timeout or unknown state.

Proposed hard external sandbox cutoff 30 seconds total, at most two concurrent test writers, at most 16 synthetic database cases, at most 1 MiB retained combined output, temporary storage only. Verify the actual external execution mechanism can enforce the approved bounds before launch; if not, stop. No stress or physical crash/durability test. Record exact interpreter/SQLite version, reviewed blob, harness digest, individual observed case outcomes, direct exit, and cleanup disposition. A failed or unrun case is not a pass.

Proposed case roster (12 cases):
1. Exact approved scope consumes one row, subsequent identical request rejects.
2. Different scope bytes/digest reject.
3. Wrong approval identity rejects.
4. Exact expiry mismatch rejects.
5. Already expired record rejects.
6. Revoked record rejects.
7. Duplicate logical repository/run/job/attempt insertion rejects despite different approval ID.
8. Two writers competing for same exact record: at most one success, no busy retry.
9. Wrong connection transaction mode rejects.
10. Nonzero busy timeout or unsuitable journal/sync rejects.
11. Expired monotonic deadline rejects before transaction.
12. Simulated postcommit late observation rejects while the row remains consumed (controlled clock seam, not actual durability/timeout proof).

No cross-run stable approval issuance or authenticated owner identity is implemented here; synthetic tests cannot verify those. No test executed at proposal time.

## Deployment candidate and unresolved infrastructure

Prefer a separately administered Linux controller on existing dedicated infrastructure, with durable protected SQLite store and a separate disposable worker VM; not a self-hosted runner on the gameplay computer. No such actual infrastructure, service/account or access has been confirmed. Do not provision, purchase, create credentials, register workflows or change settings.

- The owner authorization identity must be stable independently of provider run IDs, and linked exactly once to an authenticated run/job/attempt. Unique slot and unique approval constraints must coexist; issuance cannot regenerate identity on a fresh provider run. See AI3 #13 7299634445.
- GitHub OIDC documents signed workflow identity claims including run/attempt and check-run identity; verify exact issuer/audience/subject and relevant claims through the trusted controller, and independently resolve actual job and revision. Do not equate OIDC identity with owner approval or a reusable workflow SHA with actual artifact content. https://docs.github.com/en/actions/reference/security/oidc
- GitHub-hosted jobs generally have a fresh VM, but the VM lifetime/job timeout does not establish the independent subdomain watchdog, physical quota and cleanup receipts required by D35. https://docs.github.com/en/actions/concepts/runners/github-hosted-runners
- An external Linux service manager can supervise a dedicated service with runtime/stop limits. Runtime extension and stop semantics must be explicitly controlled; this is not proof of hypervisor termination, nonrenewable deadline, or physical release. https://freedesktop.org/software/systemd/man/latest/systemd.service.html
- The independent controller must retain durable admission/failure records outside the disposable worker, authenticate clock domain, and deny late/unknown outcomes; the execution domain requires verified effective limits and independently observed terminal/cleanup evidence. No production or native launch from the SQLite result.

Next decisions: review the exact synthetic harness and obtain explicit scoped owner approval before even the synthetic SQLite execution; independently confirm availability of suitable existing isolated controller/worker infrastructure. Registration, configuration, actual capability probe, source preparation, native and gameplay each remain separately gated. No extra standalone supervisor component requested. Integration 08472987ffee011796d48d7c90114439a6a68908 unchanged; priority native 0/13, full B 0/5, all24 open, FPS unmeasured.
