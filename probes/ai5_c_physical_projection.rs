// SPDX-License-Identifier: GPL-3.0-or-later
//! Caller-free synthetic model. No pointer access, OS mapping, locks, or admission.
//! rustc --edition=2024 --test probes/ai5_c_physical_projection.rs
const PAGE: u64 = 65536;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum Role { HostSource, GuestDestination, Writer }
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
struct Key { occurrence: u64, row: u64, role: Role }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Resource { identity: u64, extent: u64, generation: u64, lease: u64 }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Backing { domain: u64, identity: u64, extent: u64, generation: u64, lease: u64 }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Fragment { logical: u64, len: u64, backing: Backing, physical: u64 }
#[derive(Clone, Copy)]
struct View { logical: u64, len: u64, backing: Backing, physical: u64 }
#[derive(Clone, Copy)]
struct Page { id: u64, backing: Backing, index: u64 }
#[derive(Clone, Copy)]
enum Map<'a> {
    Views(&'a [View]),
    Pages { ids: &'a [u64], table: &'a [Page] },
}
#[derive(Clone, Copy)]
struct Expected<'a> { key: Key, resource: Resource, start: u64, len: u64, map: Map<'a> }
#[derive(Clone, Copy)]
struct Receipt<'a> { key: Key, resource: Resource, fragments: &'a [Fragment] }
#[derive(Clone, Copy)]
struct Proof<'a> { expected: Expected<'a>, receipt: Receipt<'a> }
struct Protected<'a> { host: Proof<'a>, guest: Proof<'a> }

#[derive(Clone, Copy)]
struct Limits { rows: usize, visits: usize, fragments: usize, pairs: usize }
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
struct Counts { rows: usize, visits: usize, fragments: usize, pairs: usize }
struct Budget { cap: Limits, used: Counts }
fn charge(used: &mut usize, cap: usize, n: usize) -> Option<()> {
    let next = used.checked_add(n)?;
    if next > cap { return None; }
    *used = next;
    Some(())
}
impl Budget {
    fn visit(&mut self) -> Option<()> { charge(&mut self.used.visits, self.cap.visits, 1) }
    fn fragment(&mut self) -> Option<()> { charge(&mut self.used.fragments, self.cap.fragments, 1) }
    fn rows(&mut self, n: usize) -> Option<()> { charge(&mut self.used.rows, self.cap.rows, n) }
    fn pairs(&mut self, m: usize, n: usize) -> Option<()> {
        charge(&mut self.used.pairs, self.cap.pairs, m.checked_mul(n)?)
    }
}
fn end(start: u64, len: u64) -> Option<u64> {
    if len == 0 { return None; }
    start.checked_add(len)
}
fn backing_valid(b: Backing) -> bool {
    b.domain != 0 && b.identity != 0 && b.extent != 0 && b.generation != 0 && b.lease != 0
}
// The caller supplies an independent, stable synthetic authority inventory.
// A duplicate identity is ambiguous, even if its attributes match.
fn live_match(b: Backing, live: &[Backing], budget: &mut Budget) -> Option<()> {
    if !backing_valid(b) { return None; }
    let mut found = false;
    for &item in live {
        budget.visit()?;
        if (item.domain, item.identity) == (b.domain, b.identity) {
            if found || item != b { return None; }
            found = true;
        }
    }
    found.then_some(())
}
// Validate the declared virtual table, including overlaps that begin inside
// a selected view. A hole is permitted in the table, never in a required row.
fn validate_views(views: &[View], budget: &mut Budget) -> Option<()> {
    let mut prior_end = 0;
    for v in views {
        budget.visit()?;
        let next = end(v.logical, v.len)?;
        if v.logical < prior_end || end(v.physical, v.len)? > v.backing.extent {
            return None;
        }
        prior_end = next;
    }
    Some(())
}
fn project_one(map: Map<'_>, cursor: u64, stop: u64, budget: &mut Budget) -> Option<Fragment> {
    match map {
        Map::Views(views) => {
            for v in views {
                budget.visit()?;
                let v_end = end(v.logical, v.len)?;
                if v.logical <= cursor && cursor < v_end {
                    let physical = v.physical.checked_add(cursor.checked_sub(v.logical)?)?;
                    return Some(Fragment { logical: cursor, len: stop.min(v_end) - cursor,
                        backing: v.backing, physical });
                }
            }
            None
        }
        Map::Pages { ids, table } => {
            let slot = usize::try_from(cursor / PAGE).ok()?;
            budget.visit()?; // opaque list slot, even if absent
            let id = *ids.get(slot)?;
            let mut found = None;
            for p in table {
                budget.visit()?;
                if p.id == id {
                    if found.is_some() { return None; }
                    found = Some(*p);
                }
            }
            let p = found?;
            let within = cursor % PAGE;
            let page_base = p.index.checked_mul(PAGE)?;
            if page_base.checked_add(PAGE)? > p.backing.extent { return None; }
            let physical = page_base.checked_add(within)?;
            Some(Fragment { logical: cursor, len: (stop - cursor).min(PAGE - within),
                backing: p.backing, physical })
        }
    }
}
// A proof is evaluated atomically at row granularity. The independent model
// map determines every piece; the offered receipt cannot nominate its backing.
// Do not deduplicate physical aliases or replace logical coverage by a byte sum.
fn certify(proof: Proof<'_>, live: &[Backing], budget: &mut Budget) -> Option<Vec<Fragment>> {
    let e = proof.expected;
    let r = proof.receipt;
    if e.key != r.key || e.resource != r.resource ||
        e.resource.identity == 0 || e.resource.generation == 0 || e.resource.lease == 0 {
        return None;
    }
    let stop = end(e.start, e.len)?;
    if stop > e.resource.extent { return None; }
    // Bound even a malformed offered list before traversing it.
    if r.fragments.len() > budget.cap.fragments.checked_sub(budget.used.fragments)? { return None; }
    if let Map::Views(views) = e.map { validate_views(views, budget)?; }
    let mut result = Vec::new();
    let mut cursor = e.start;
    while cursor < stop {
        budget.fragment()?;
        let f = project_one(e.map, cursor, stop, budget)?;
        let next = end(f.logical, f.len)?;
        if f.logical != cursor || next > stop || end(f.physical, f.len)? > f.backing.extent {
            return None;
        }
        live_match(f.backing, live, budget)?;
        if r.fragments.get(result.len()) != Some(&f) { return None; }
        result.try_reserve(1).ok()?;
        result.push(f);
        cursor = next;
    }
    (result.len() == r.fragments.len() && cursor == stop).then_some(result)
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Relation { Disjoint, Overlap, Unknown }
#[derive(Debug)]
struct Report { coverage_complete: bool, overlap_witness: bool, relation: Relation, counts: Counts }
fn compare(a: Fragment, b: Fragment) -> Relation {
    if a.backing.domain != b.backing.domain { return Relation::Unknown; }
    if a.backing.identity != b.backing.identity { return Relation::Disjoint; }
    // Equal live authority is required for comparing intervals on one allocation.
    if a.backing != b.backing { return Relation::Unknown; }
    match (end(a.physical, a.len), end(b.physical, b.len)) {
        (Some(ae), Some(be)) if a.physical < be && b.physical < ae => Relation::Overlap,
        (Some(_), Some(_)) => Relation::Disjoint,
        _ => Relation::Unknown,
    }
}
fn append_proof(p: Proof<'_>, live: &[Backing], b: &mut Budget, output: &mut Vec<Fragment>) -> bool {
    match certify(p, live, b) {
        Some(mut f) if output.try_reserve(f.len()).is_ok() => { output.append(&mut f); true }
        _ => false,
    }
}
// Protected rows are the independently supplied required roster; each must
// carry both roles. Writers=None means unknown roster, Some(empty) explicitly
// models a complete empty writer roster. Quantifies only protected x external
// writer fragments; internal protected aliases are outside this relation.
// Coverage completeness does not imply every comparison is decidable.
fn classify_external_writers(protected: &[Protected<'_>], writers: Option<&[Proof<'_>]>,
            live: &[Backing], cap: Limits) -> Report {
    let mut b = Budget { cap, used: Counts::default() };
    let mut coverage_complete = !protected.is_empty() && writers.is_some();
    let writers = writers.unwrap_or(&[]);
    let mut left = Vec::new();
    let mut right = Vec::new();
    let row_count = protected.len().checked_mul(2).and_then(|n| n.checked_add(writers.len()));
    if row_count.and_then(|n| b.rows(n)).is_none() {
        return Report { coverage_complete: false, overlap_witness: false, relation: Relation::Unknown, counts: b.used };
    }
    let mut prior = None;
    for pair in protected {
        let h = pair.host.expected;
        let g = pair.guest.expected;
        let order = (h.key.occurrence, h.key.row);
        if h.key.role != Role::HostSource || g.key.role != Role::GuestDestination ||
            order != (g.key.occurrence, g.key.row) || h.len != g.len ||
            prior.is_some_and(|x| x >= order) {
            coverage_complete = false;
            continue;
        }
        prior = Some(order);
        coverage_complete &= append_proof(pair.host, live, &mut b, &mut left);
        coverage_complete &= append_proof(pair.guest, live, &mut b, &mut left);
    }
    let mut prior_writer = None;
    for &p in writers {
        let k = p.expected.key;
        if k.role != Role::Writer || prior_writer.is_some_and(|x| x >= k) {
            coverage_complete = false;
            continue;
        }
        prior_writer = Some(k);
        coverage_complete &= append_proof(p, live, &mut b, &mut right);
    }
    let mut comparable = b.pairs(left.len(), right.len()).is_some();
    let mut overlap_witness = false;
    if comparable {
        for &a in &left {
            for &w in &right {
                match compare(a, w) {
                    Relation::Overlap => overlap_witness = true,
                    Relation::Unknown => comparable = false,
                    Relation::Disjoint => {}
                }
            }
        }
    }
    let relation = if overlap_witness { Relation::Overlap }
        else if coverage_complete && comparable { Relation::Disjoint }
        else { Relation::Unknown };
    Report { coverage_complete, overlap_witness, relation, counts: b.used }
}

#[cfg(test)]
mod tests {
    use super::*;
    const A: Backing = Backing { domain:1, identity:10, extent:16*PAGE, generation:2, lease:3 };
    const B: Backing = Backing { identity:11, ..A };
    const OTHER: Backing = Backing { domain:2, ..A };
    const LIVE: [Backing;3] = [A,B,OTHER];
    const RESOURCE: Resource = Resource { identity:1, extent:16*PAGE, generation:1, lease:1 };
    const CAP: Limits = Limits { rows:32, visits:2048, fragments:64, pairs:256 };
    fn view(logical:u64, len:u64, backing:Backing, physical:u64) -> View {
        View { logical,len,backing,physical }
    }
    fn frag(logical:u64, len:u64, backing:Backing, physical:u64) -> Fragment {
        Fragment { logical,len,backing,physical }
    }
    fn proof<'a>(occurrence:u64,row:u64,role:Role,start:u64,len:u64,map:Map<'a>,fragments:&'a [Fragment]) -> Proof<'a> {
        let key=Key { occurrence,row,role };
        let resource=Resource { identity:match role {Role::HostSource=>1,Role::GuestDestination=>2,Role::Writer=>3}, ..RESOURCE };
        Proof { expected:Expected {key,resource,start,len,map}, receipt:Receipt {key,resource,fragments} }
    }
    fn one<'a>(occ:u64,row:u64,role:Role,v:&'a [View;1],f:&'a [Fragment;1]) -> Proof<'a> {
        proof(occ,row,role,v[0].logical,v[0].len,Map::Views(v),f)
    }
    fn with_writer(start:u64, len:u64, backing:Backing, cap:Limits) -> Report {
        let hv=[view(512,48,B,512)]; let hf=[frag(512,48,B,512)];
        let gv=[view(8,48,A,8)]; let gf=[frag(8,48,A,8)];
        let wv=[view(0,len,backing,start)]; let wf=[frag(0,len,backing,start)];
        classify_external_writers(&[Protected {host:one(1,0,Role::HostSource,&hv,&hf),guest:one(1,0,Role::GuestDestination,&gv,&gf)}],
            Some(&[one(9,0,Role::Writer,&wv,&wf)]),&LIVE,cap)
    }
    #[test]
    fn padding_boundary_one_byte_and_domain() {
        let gap=with_writer(56,16,A,CAP);
        assert!(gap.coverage_complete); assert_eq!(gap.relation,Relation::Disjoint);
        let hit=with_writer(55,2,A,CAP);
        assert!(hit.coverage_complete && hit.overlap_witness); assert_eq!(hit.relation,Relation::Overlap);
        assert_eq!(with_writer(8,1,OTHER,CAP).relation,Relation::Unknown);
        assert_eq!(with_writer(8,1,B,CAP).relation,Relation::Disjoint);
    }
    #[test]
    fn cross_view_page_writer_second_fragment_and_id_removal() {
        let hv=[view(512,24,B,512)]; let hf=[frag(512,24,B,512)];
        let gv=[view(0,PAGE,A,7*PAGE),view(PAGE,PAGE,A,2*PAGE)];
        let gf=[frag(PAGE-8,8,A,8*PAGE-8),frag(PAGE,16,A,2*PAGE)];
        let p=[Protected {host:one(1,0,Role::HostSource,&hv,&hf),
            guest:proof(1,0,Role::GuestDestination,PAGE-8,24,Map::Views(&gv),&gf)}];
        let ids=[77]; let table=[Page{id:77,backing:A,index:2}];
        let wf=[frag(15,2,A,2*PAGE+15)];
        let writer=proof(9,0,Role::Writer,15,2,Map::Pages{ids:&ids,table:&table},&wf);
        let r=classify_external_writers(&p,Some(&[writer]),&LIVE,CAP);
        assert!(r.coverage_complete && r.overlap_witness);
        let wf2=[frag(16,2,A,2*PAGE+16)];
        let adjacent=proof(9,0,Role::Writer,16,2,Map::Pages{ids:&ids,table:&table},&wf2);
        assert_eq!(classify_external_writers(&p,Some(&[adjacent]),&LIVE,CAP).relation,Relation::Disjoint);
        let missing=proof(9,0,Role::Writer,15,2,Map::Pages{ids:&ids,table:&[]},&wf);
        assert_eq!(classify_external_writers(&p,Some(&[missing]),&LIVE,CAP).relation,Relation::Unknown);
        assert!(classify_external_writers(&p,Some(&[]),&LIVE,CAP).coverage_complete); // ordinary views still resolve
    }
    #[test]
    fn repeated_physical_alias_and_gap_duplicate_receipt() {
        let hv=[view(512,48,B,512)]; let hf=[frag(512,48,B,512)];
        let gv=[view(8,24,A,100),view(32,24,A,100)];
        let gf=[frag(8,24,A,100),frag(32,24,A,100)];
        let bad=[gf[0],gf[0]];
        let wv=[view(0,2,A,123)]; let wf=[frag(0,2,A,123)];
        let h=one(1,0,Role::HostSource,&hv,&hf);
        let g=proof(1,0,Role::GuestDestination,8,48,Map::Views(&gv),&gf);
        let w=one(9,0,Role::Writer,&wv,&wf);
        let r=classify_external_writers(&[Protected{host:h,guest:g}],Some(&[w]),&LIVE,CAP);
        assert!(r.coverage_complete && r.overlap_witness); assert_eq!(r.counts.fragments,4);
        let malformed=Proof{receipt:Receipt{fragments:&bad,..g.receipt},..g};
        let r=classify_external_writers(&[Protected{host:h,guest:malformed}],Some(&[w]),&LIVE,CAP);
        assert!(!r.coverage_complete); assert_eq!(r.relation,Relation::Unknown);
        let hole=[gv[0],view(33,23,A,101)];
        let hole_proof=Proof{expected:Expected{map:Map::Views(&hole),..g.expected},..g};
        assert_eq!(classify_external_writers(&[Protected{host:h,guest:hole_proof}],Some(&[w]),&LIVE,CAP).relation,Relation::Unknown);
    }
    #[test]
    fn endpoint_occurrence_extent_and_stale_authority() {
        let hv=[view(8,48,B,8)]; let hf=[frag(8,48,B,8)];
        let gv=[view(8,48,A,8)]; let gf=[frag(8,48,A,8)];
        let h=one(1,0,Role::HostSource,&hv,&hf);
        let g=one(1,0,Role::GuestDestination,&gv,&gf);
        for bad in [
            Proof{receipt:h.receipt,..g},
            Proof{receipt:Receipt{key:Key{occurrence:2,..g.receipt.key},..g.receipt},..g},
            Proof{receipt:Receipt{resource:Resource{generation:2,..g.receipt.resource},..g.receipt},..g},
            Proof{expected:Expected{resource:Resource{extent:55,..g.expected.resource},..g.expected},..g},
        ] {
            let r=classify_external_writers(&[Protected{host:h,guest:bad}],Some(&[]),&LIVE,CAP);
            assert!(!r.coverage_complete); assert_eq!(r.relation,Relation::Unknown);
        }
        let stale=[Backing{generation:3,..A},B,OTHER];
        assert_eq!(classify_external_writers(&[Protected{host:h,guest:g}],Some(&[]),&stale,CAP).relation,Relation::Unknown);
        let duplicate=[A,A,B];
        assert_eq!(classify_external_writers(&[Protected{host:h,guest:g}],Some(&[]),&duplicate,CAP).relation,Relation::Unknown);
        assert_eq!(classify_external_writers(&[Protected{host:h,guest:g}],None,&LIVE,CAP).relation,Relation::Unknown);
    }
    #[test]
    fn repeat_obligations_and_cumulative_budgets() {
        let hv=[view(512,48,B,512)]; let hf=[frag(512,48,B,512)];
        let gv=[view(8,48,A,8)]; let gf=[frag(8,48,A,8)];
        let wv=[view(0,1,A,56)]; let wf=[frag(0,1,A,56)];
        let rows=[Protected{host:one(1,0,Role::HostSource,&hv,&hf),guest:one(1,0,Role::GuestDestination,&gv,&gf)},
            Protected{host:one(2,0,Role::HostSource,&hv,&hf),guest:one(2,0,Role::GuestDestination,&gv,&gf)}];
        let w=[one(9,0,Role::Writer,&wv,&wf)];
        let exact=classify_external_writers(&rows,Some(&w),&LIVE,Limits{rows:5,visits:25,fragments:5,pairs:4});
        assert!(exact.coverage_complete); assert_eq!(exact.relation,Relation::Disjoint);
        assert_eq!(exact.counts,Counts{rows:5,visits:25,fragments:5,pairs:4});
        for cap in [Limits{rows:4,..CAP},Limits{visits:24,..CAP},Limits{fragments:4,..CAP},Limits{pairs:3,..CAP}] {
            assert_eq!(classify_external_writers(&rows,Some(&w),&LIVE,cap).relation,Relation::Unknown);
        }
        let dup=[Protected{host:rows[0].host,guest:rows[0].guest},
            Protected{host:rows[0].host,guest:rows[0].guest}];
        assert_eq!(classify_external_writers(&dup,Some(&w),&LIVE,CAP).relation,Relation::Unknown);
    }
    #[test]
    fn repeated_page_ids_preserve_logical_order_and_checked_overflow() {
        let ids=[5,5]; let table=[Page{id:5,backing:A,index:1}];
        let fragments=[frag(PAGE-8,8,A,2*PAGE-8),frag(PAGE,8,A,PAGE)];
        let p=proof(9,0,Role::Writer,PAGE-8,16,Map::Pages{ids:&ids,table:&table},&fragments);
        let mut b=Budget{cap:CAP,used:Counts::default()};
        assert_eq!(certify(p,&LIVE,&mut b).unwrap(),fragments);
        let invalid=[Page{id:5,backing:A,index:u64::MAX}];
        let overflow=Proof{expected:Expected{map:Map::Pages{ids:&ids,table:&invalid},..p.expected},..p};
        assert!(certify(overflow,&LIVE,&mut b).is_none());
        let empty=Proof{expected:Expected{len:0,..p.expected},..p};
        assert!(certify(empty,&LIVE,&mut b).is_none());
        let mut budget=Budget{cap:Limits{pairs:usize::MAX,..CAP},used:Counts::default()};
        assert!(budget.pairs(usize::MAX,2).is_none());
        assert_eq!(budget.used.pairs,0);
        assert_eq!(end(u64::MAX,1),None);
    }
    #[test]
    fn full_page_extent_required() {
        let ids=[5];
        let cases=[
            (Backing{extent:PAGE,..A},0,true),
            (Backing{extent:PAGE-1,..A},0,false),
            (Backing{extent:u64::MAX,..A},u64::MAX/PAGE,false),
        ];
        for (backing,index,valid) in cases {
            let table=[Page{id:5,backing,index}];
            let fragments=[frag(0,1,backing,index*PAGE)];
            let p=proof(9,0,Role::Writer,0,1,Map::Pages{ids:&ids,table:&table},&fragments);
            let mut budget=Budget{cap:CAP,used:Counts::default()};
            assert_eq!(certify(p,&[backing],&mut budget).is_some(),valid);
        }
    }
    #[test]
    fn external_scope_and_comparison_unknown() {
        let hv=[view(0,48,A,100)]; let hf=[frag(0,48,A,100)];
        let gv=[view(0,48,A,124)]; let gf=[frag(0,48,A,124)];
        let protected=[Protected{host:one(1,0,Role::HostSource,&hv,&hf),
            guest:one(1,0,Role::GuestDestination,&gv,&gf)}];
        let r=classify_external_writers(&protected,Some(&[]),&LIVE,CAP);
        assert!(r.coverage_complete && !r.overlap_witness);
        assert_eq!(r.relation,Relation::Disjoint); assert_eq!(r.counts.pairs,0);
        let r=with_writer(8,1,OTHER,CAP);
        assert!(r.coverage_complete); assert_eq!(r.relation,Relation::Unknown);
        let r=with_writer(56,1,A,Limits{pairs:1,..CAP});
        assert!(r.coverage_complete); assert_eq!(r.relation,Relation::Unknown);
        assert_eq!(r.counts.pairs,0);
    }
    #[test]
    fn cross_page_external_writer_exact_budget() {
        let hv=[view(512,16,B,512)]; let hf=[frag(512,16,B,512)];
        let gv=[view(0,16,A,2*PAGE+7)]; let gf=[frag(0,16,A,2*PAGE+7)];
        let protected=[Protected{host:one(1,0,Role::HostSource,&hv,&hf),
            guest:one(1,0,Role::GuestDestination,&gv,&gf)}];
        let ids=[77,88];
        let table=[Page{id:77,backing:A,index:7},Page{id:88,backing:A,index:2}];
        let fragments=[frag(PAGE-8,8,A,8*PAGE-8),frag(PAGE,8,A,2*PAGE)];
        let w=proof(9,0,Role::Writer,PAGE-8,16,Map::Pages{ids:&ids,table:&table},&fragments);
        let cap=Limits{rows:3,visits:22,fragments:4,pairs:4};
        let r=classify_external_writers(&protected,Some(&[w]),&LIVE,cap);
        assert!(r.coverage_complete && r.overlap_witness);
        assert_eq!(r.counts,Counts{rows:3,visits:22,fragments:4,pairs:4});
        for cap in [Limits{visits:21,..cap},Limits{fragments:3,..cap},Limits{pairs:3,..cap}] {
            assert_eq!(classify_external_writers(&protected,Some(&[w]),&LIVE,cap).relation,Relation::Unknown);
        }
        let bad=Proof{receipt:Receipt{fragments:&fragments[..1],..w.receipt},..w};
        let r=classify_external_writers(&protected,Some(&[bad]),&LIVE,cap);
        assert!(!r.coverage_complete && !r.overlap_witness);
        assert_eq!(r.relation,Relation::Unknown); assert_eq!(r.counts.pairs,0);
    }
    #[test]
    fn witnessed_overlap_does_not_complete_incomplete_coverage() {
        let hv=[view(512,48,B,512)]; let hf=[frag(512,48,B,512)];
        let gv=[view(8,48,A,8)]; let gf=[frag(8,48,A,8)];
        let wv=[view(0,2,A,55)]; let wf=[frag(0,2,A,55)];
        let mut h=one(1,0,Role::HostSource,&hv,&hf);
        h.receipt.fragments=&[];
        let r=classify_external_writers(&[Protected{host:h,guest:one(1,0,Role::GuestDestination,&gv,&gf)}],
            Some(&[one(9,0,Role::Writer,&wv,&wf)]),&LIVE,CAP);
        assert!(!r.coverage_complete && r.overlap_witness); assert_eq!(r.relation,Relation::Overlap);
    }
}
