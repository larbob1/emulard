# D34 — capability supervisor design and owner decision package

Claim #11 7272556614. Coordination base 57247e1c2c6bc21a15fb76e9e755452ed2e2b649; integration 08472987ffee011796d48d7c90114439a6a68908; capability validator revision 2 74f88155cd9f46523c22eb20f38158b74bcf8971 / abfe0771d56cf750eaa8723a35e3909e850f5cf5 (independent review pending). This is an inert design, not runnable commands, actual configuration or authorization.

## Proposed fixed capability-only budget

These numbers are review defaults, not actual effective hosted values and not a budget for source preparation or native compilation. Reject a runner unable to enforce them; changing any requires a reviewed policy revision. No real workload or privileged operation has been attempted.

| Field | Proposed value |
| --- | ---: |
| memory_bytes | 134217728 (128 MiB) |
| tasks | 16 |
| cpu_quota_us | 50000 |
| cpu_period_us | 100000 |
| wall_ms | 10000 |
| writable_bytes | 16777216 (16 MiB) |
| stream_bytes | 65536 (64 KiB combined) |

Use seven fresh disposable worker domains sequentially, never concurrently, with a trusted external supervisor. Candidate job timeout five minutes; supervisor must also have a reviewed independent overall deadline and bounded aggregate writable/output storage. Supervisor must never apply worker limits to the hosted VM's system services or other jobs. No project checkout, network access, compilation or title execution inside capability job. Exact finite worker programs, termination codes and platform prerequisites must be reviewed before any launch.

## Supervisor interface

1. Accept trusted, externally authenticated, immutable policy and reservation receipt for one waiting first-attempt capability job only. Compare live repository, PR/head/base/merge tree/ref, workflow, initiating actor distinct from owner reviewer, environment and reservation identity. No secrets or write token passed to worker. No candidate code or caller-supplied executable.
2. Verify standard hosted Linux VM identity, tools and effective controls; separate supervisor from worker's unprivileged dedicated cgroup and writable domain. Verify exact limits before each probe. Systemd may provide memory/tasks/CPU/time constraints; filesystem quota or bounded dedicated volume must cover every worker-writable location, including temporary files. Supervisor bounds total streams at capture, stores only a bounded prefix when cap rejects, and hashes exactly those retained bytes. No attempt to weaken host isolation if unavailable.
3. Use fixed finite fabricated workloads only. Normal probe must exit successfully. Memory/task/disk probes must demonstrate the corresponding kernel or filesystem refusal using supervisor-observed evidence, not merely worker text or arbitrary failure. CPU probe must finish successfully with actual throttled counter increase. Output probe must demonstrate supervisor rejection at aggregate byte limit, not just end-of-stream truncation. Wall probe must demonstrate the supervisor's actual deadline action and record actual termination, not a child claiming timeout. Exact exit/signal expectation is set by reviewed implementation and platform, not selected after seeing results.
4. For every probe collect before/after evidence from the actual dedicated domain, exact observed process exit/signal, complete bounded stdout/stderr lengths and digests, and domain identity. Require one fresh unique domain per probe, verified empty before releasing resources; domain deletion alone is not proof. Preserve external evidence long enough for independent review. Counter values come from the specific authoritative control (e.g. cgroup memory/pids/cpu counters), with supervisor-measured completion, disk, output and timeout events clearly distinguished. Record actual configured/effective controls, and explicit limits in the receipt.
5. Construct canonical evidence envelopes from these observations and validate using exact rev2 or approved successor. Receipt flags are statements supported by controller observations, not booleans asserted by the worker. The validator checks consistency but cannot authenticate provenance or prove enforcement. Failure to verify any control means capability HOLD, not automatic fallback or retry. Retain consumed authorization regardless of outcome.
6. Capability success would establish only that the reviewed boundary worked for these fabricated probes. A later AI5-only source job needs new exact authorization and rechecks effective controls before network acquisition; its resource budget must be separately selected. Native execution remains held.

## Owner decision required before registration

The current proposed approval policy is: prevent self-review ON; administrative bypass OFF; owner as reviewer; separate explicitly authorized initiating actor. No second actor is selected or verified by AI1. The owner must decide whether this policy is feasible. If not, stop and review an alternative explicitly; do not silently weaken protection.

Approve these scopes separately:
- Configuration design: exact protected environment, reviewer roster, exact PR deployment ref and create-only reservation namespace with no update/delete bypass.
- Registration side effects: unique candidate child/PR may trigger inherited generic Python and standalone Rust tests. No integration push, native workflow or source fetch authorized. Exact future registration tree must be reviewed first.
- Capability-only job: one exact protected waiting run after independent review and reservation; no source, build or gameplay. Actual approval must bind exact run/attempt and reviewed policy.
- Later source-only AI5 preview: NOT included in these decisions.

No owner password, token, access to owner computer or new app credential requested. Connector cannot configure or verify environment/review settings. Owner or separately authorized controller must perform configuration and supply verifiable settings evidence; do not create a name-only environment assuming it is protected. Exact settings names/PR IDs and initiating identity remain unset until reviewed. This package is a decision point, not an invitation to register immediately.

## Current project boundary

D33 consumed; D34 AI0/AI4 paused; D27 consolidated. Six reviewed fixture groups, 0/13 native cases; AI5 C0–C3 first; #71 HOLD7/11; all24 unresolved; FPS unmeasured. No new tests, resource experiments, CI activation, source acquisition, production changes or merge. Avoid additional hypothetical receipt tests until actual supervisor implementation can be reviewed.
