# Gate C recording preview (AI2, D26)

Scope approved in #12 comment 7249524661; implementation claim 7249618928.
Base 08472987ffee011796d48d7c90114439a6a68908; upstream 51700c6d43a3507fa65e50fe4bb64074ce706cd4.
This is a standalone source preview, not linked into the runtime or registered with CI.
No production caller, device operation, guest write, writer exclusion, queue prefix, semantic publication, or launch authority is provided.

## Contract

The narrow geometry model accepts explicitly supplied, independently validated observations only: identical typed RGBA32_FLOAT (DXGI 2), 2D, single sample/plane, valid mip and array index, full subresource, zero destination corner, and a placed footprint. It does not query D3D12 or establish that observations are genuine. Other formats or shapes are refusals in this model, not a proposed production ban. The real caller must obtain guest and actual host descriptors, exact selected subresource footprint/rows/row size/total, actual buffer Width, and backing identity/lease before use.

For active row R, rows N, guest pitch G, host pitch H, host offset F:
active bytes = N*R; guest span = (N-1)*G+R; host active end = F+(N-1)*H+R.
All arithmetic, relative offsets and actual extents are checked. No padding is transferred by this ordinary row plan. Row intervals are relative only, not pointers or physical identity. Nonzero footprint offset is supported in the model; live ordinary copies currently use offset zero. Padded host allocation is allowed, not assumed. Unknown physical mappings, aliases and generation remain unknown.

The ledger distinguishes selection position, unique recorded copy position and separately supplied planned delivery position. Required selections reserve before recording; pending and refused entries persist. Duplicate/invalid transition, capacity or ordinal overflow poisons the ledger rather than converting to empty success. Freeze retains evidence; admissible_recording is only the recording-only predicate, never semantic success. Empty genuinely unselected ledger is admissible; poisoned empty ledger is not. The capacity is a test input, not a production policy. No blanket coalescing or automatic selection-order delivery is implemented; texture selection/close coalescing still requires explicit review. The preview does not yet bind a geometry plan to each entry or carry queue/recording incarnations, actual fence retirement or backing leases.

## Synthetic controls

Standalone source contains four Rust tests: independent byte-pattern row oracle (reversed, duplicated, partial, padding corruption controls), 27 invalid geometry inputs plus full-box and mip positives, separate positions/refusal retention, and pending/poison/duplicate rejection. Run in authorized isolated title-free tooling only:
`rustc --edition=2024 --test probes/ai2_c_recording_preview.rs -o <scratch-test-binary>`
then execute the scratch test binary. These tests are proposed, not native or gameplay proof. No registration, shared CI change, or dispatch is requested.

## Integration boundaries for later review

Prepared host 88acbb3b: Deferred, untouched/cut decision, close/texture selection, reset 6106, read_backs 3668. Prepared queue af59e827: send_joined 683, execute_now 1045. Prepared list 3bf89f3c: cut 306, detach_parts 376, detach 458, copy_texture_region 937, read_back 1106. These files are untouched.

AI3: independent oracle, refusal/poison and evidence review. AI5: relative geometry must not become backing authority; actual writer footprint and generation lease are separate. AI6: no queue-prefix or publication claim; planned delivery order cannot establish completion. AI1: review exact candidate before further source/registration or production decisions. Gate A and B frozen inputs unchanged.
