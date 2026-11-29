# Gate C occurrence-bound recording preview (AI2, D26)

Approved in #12 comment 7259378699, claim 7259387850.
Integration 08472987ffee011796d48d7c90114439a6a68908; upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4.
The original draft #155 e0e0e5b5e4179d6480820a244fffce7ae99186e0 is preserved.
This is standalone source only: no live runtime caller, CI registration, backing/lease, GPU completion or semantic delivery authority.

## Geometry contract

Only explicitly supplied identical typed RGBA32_FLOAT (DXGI 2), 2D, single sample/plane, full subresource, valid array/mip, zero destination corner and placed footprint observations are modeled. They are not queried from D3D12 and their provenance is not established. Unsupported inputs are refusals in the model, not proposed production bans.

For active row R, rows N, guest pitch G, host pitch H, host offset F:
active bytes = N*R; guest span = (N-1)*G+R; host active end = F+(N-1)*H+R.
Checked relative row intervals exclude padding. host_limit_end is the normalized absolute exclusive bound in the same buffer-coordinate system as F, NOT the raw API total byte count. A real caller must prove the conversion and actual buffer Width, descriptors and backing identity independently. Nonzero F is modeled; current ordinary copies use offset zero. Active range fitting isize is not sufficient for whole-slice construction: the entire extent, allocation and lifetime must separately be verified. No pointer or slice construction is authorized by this Plan.

## Recording contract

Reserve the required selection first, using a synthetic recording incarnation plus checked ordinal. bind_ordinary accepts only that pending, unbound Ordinary occurrence and computes its Plan internally; it cannot attach a caller-supplied Plan. Invalid geometry retains its exact Refused reason; success retains the immutable Plan but does not mark the copy Recorded. record requires the bound Plan for Ordinary and a unique copy position. Texture is abstract recording-only, not validated physical geometry or admission. Refusal is terminal, and invalid transitions, capacity and ordinal overflow preserve first poison plus all existing evidence. Freeze preserves incarnation, entries, plans, states and planned delivery positions; a genuinely empty inventory differs from an empty poisoned inventory. Identical relative plans remain separate obligations. No blanket texture deduplication or ordering inference.

The supplied incarnation is a synthetic model identifier, not proof of globally unique actual recording identity or freshness. Selection, copy and planned delivery positions are independent; none proves queue retirement, at-most-once publication, backing generation/lease or writer exclusion. A separate causal-prefix fixture and actual backing projection remain necessary.

## Synthetic controls

Eight authored standalone Rust tests cover independent ordered row and sentinel oracle, exact refusal classes, array+mip and single-row extent, independent checked overflow, repeated geometry and separate positions, retained pending/refusal, unbound/wrong-occurrence/wrong-kind refusal, duplicate bind/copy/delivery and missing delivery, first poison/capacity/terminal refusal. Full frozen inventories are checked on adverse paths. Run only in authorized isolated title-free tooling:
`rustc --edition=2024 --test probes/ai2_c_recording_preview.rs -o <scratch-test-binary>`
then list and execute all tests. No compiler was available in the authoring environment; these are uncompiled/unexecuted source controls, not actual passes. Generic CI is not preview execution. No new CI registration or native dispatch.

## Review boundaries

Prepared host 88acbb3b Deferred/untouched/cut/close/reset6106/read_backs3668, list 3bf89f3c cut306/detach376/458/copy_texture_region937/read_back1106, queue af59e827 send_joined683/execute_now1045 remain untouched.
AI3 independent exact source/oracle review; AI5 physical projection, backing leases and writer boundaries; AI6 queue/prefix/causal consumption. AI1 coordinates next steps. Frozen A/B and original #155 remain intact; no production inclusion or performance claim.
