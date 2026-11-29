# AI5 Gate C physical projection preview (P23)

Scope: separate caller-free synthetic fixture approved in #45 comment 7259558483 and claimed in #45 comment 7259567909. Base 08472987ffee011796d48d7c90114439a6a68908; upstream context 51700c6d43a3507fa65e50fe4bb64074ce706cd4 (not built). No dependencies on #157/#158 or runtime code.

## Contract and limitations

The required roster is an independent **synthetic premise**, not inferred from the offered receipts. Each protected row has a host-source and guest-destination role with the same occurrence, row ordinal and active length, each with its own resource identity, extent, generation, lease and relative interval. The caller supplies the complete required roster and stable authoritative map and backing inventory. The model rejects repeated or out-of-order row keys and mismatched endpoint receipts; it does not discover omitted rows or prove that caller-provided identities or the roster are real, unique in a live system, or complete. Writer roster None is unknown; Some(empty) means explicitly known empty in the model only. No runtime writer enumeration or synchronization is implied.

Virtual views are sorted nonoverlapping logical intervals; verify the table before projection, then walk the required interval in order. Page lists instead resolve opaque IDs by slot against a separate page table. Repeated IDs are legal, missing IDs are not; removing a page ID does not remove an independently retained view in the synthetic model. For each nonempty fragment require exact logical start at cursor, checked logical and physical ends, live backing identity/extent/generation/lease agreement with the independent inventory, and byte-for-byte field equality with the corresponding offered receipt. Every required logical byte must be covered exactly once. Equal physical offsets or repeated physical spans are legal aliases; no coalescing or deduplication occurs.

Within a proven common synthetic backing domain, distinct authoritative allocation identities are disjoint; same identity requires the same live backing stamp and uses half-open physical intervals. Different domains are incomparable, not presumed disjoint. Compare only complete certified rows. An overlap witness may survive another incomplete row; report it separately from coverage completeness. If a row is malformed it contributes no certified fragments. No overlap found plus incomplete coverage, unknown comparison domain or exhausted pair budget yields Unknown, never Disjoint. Complete Disjoint is a classification of supplied synthetic snapshots, not permission to dispatch, publish, admit or release a real writer.

Rows are precharged with checked count before traversal; every actual lookup/table visit and generated fragment is charged cumulatively across both sides and writers; oversized offered lists refuse before traversal. Check the total Cartesian pair product before comparison. Charge before allocation or scanning; allocation failure refuses the row. Temporary row/output vectors can coexist and allocator capacity is not measured; counts are logical work units, not bytes, RSS, wall-time, or a production policy. This model deliberately uses bounded linear lookup, no performance claim and no production cap selection.

Padding is excluded only because the supplied required intervals model active bytes; any real operation reading/writing/preserving padding needs a separate certified footprint. Real mapping changes, partial writes, retry, publication, backing retention, lease acquisition, atomic writer exclusion, lock order, queue retirement and semantic delivery remain outside this fixture. No OS, raw pointer, live caller or runtime mutation.

## Authored controls (not executed)

Seven standalone Rust tests:
- padding_boundary_one_byte_and_domain: boundary vs one-byte overlap; same-domain distinct backing; incomparable domain.
- cross_view_page_writer_second_fragment_and_id_removal: noncontiguous physical second-fragment hit, adjacent miss, missing page ID vs retained ordinary view.
- repeated_physical_alias_and_gap_duplicate_receipt: legal physical duplicate, equal-size logical duplicate and table hole refused.
- endpoint_occurrence_extent_and_stale_authority: endpoint swap, wrong occurrence/resource generation, mismatched extent, stale/duplicate backing authority, unknown writer roster.
- repeat_obligations_and_cumulative_budgets: repeated equal geometry with separate occurrence keys; exact cumulative rows/visits/fragments/pairs and cap-minus-one, duplicate row refused.
- repeated_page_ids_preserve_logical_order_and_checked_overflow: repeated page ID, page-index and interval overflow, empty row, pair-product overflow.
- witnessed_overlap_does_not_complete_incomplete_coverage: valid overlap witness does not turn missing coverage into completeness.

At authoring, isolated Linux x86_64 command lookup for rustc and cargo plus standard compiler paths returned no compiler. No Rust compile, discovery or execution; **0/7 verified**. Generic CI, if triggered by opening the draft, is not proof that this probe ran. No native execution or title/owner-machine access. Request AI3 exact source/oracle review first. Later standalone execution requires an authorized isolated compiler, exact source blob, unfiltered discovery and named test receipts; shared CI registration belongs to AI1. No gameplay prerequisite added.

Standalone command from a reviewed checkout (not executed here): `rustc --edition=2024 --test probes/ai5_c_physical_projection.rs -o /tmp/ai5_c_projection_test`, then `/tmp/ai5_c_projection_test --list` and `/tmp/ai5_c_projection_test --test-threads=1`.
