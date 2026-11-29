// SPDX-License-Identifier: GPL-3.0-or-later
//! Caller-free Gate C preview. No runtime integration, pointer access or publication.
//! Standalone: rustc --edition=2024 --test probes/ai2_c_recording_preview.rs

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Refusal {
    Shape, Format, Subresource, Box, Footprint, Overflow, Bounds, Capacity, Transition,
}
type Check<T> = Result<T, Refusal>;

#[derive(Debug, Clone, Copy)]
struct Shape {
    dimension: u32, samples: u32, planes: u32,
    guest_format: u32, host_format: u32, footprint_format: u32,
    width: u64, height: u64, array: u32, mips: u32, sub: u32,
    source_kind: u32, dest_kind: u32, corner: [u32; 3],
    source_box: Option<[u64; 6]>,
    footprint_width: u64, footprint_height: u64, footprint_depth: u64,
    guest_pitch: u64, guest_offset: u64, guest_width: u64,
    host_pitch: u64, host_offset: u64, host_rows: u64, host_row_size: u64,
    host_total: u64, host_width: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Plan {
    sub: u32, row: u64, rows: u64, active: u64,
    guest_pitch: u64, guest_offset: u64, guest_span: u64,
    host_pitch: u64, host_offset: u64, host_end: u64,
}
fn mul(a: u64, b: u64) -> Check<u64> { a.checked_mul(b).ok_or(Refusal::Overflow) }
fn add(a: u64, b: u64) -> Check<u64> { a.checked_add(b).ok_or(Refusal::Overflow) }
fn span(rows: u64, pitch: u64, row: u64) -> Check<u64> {
    add(mul(rows.checked_sub(1).ok_or(Refusal::Shape)?, pitch)?, row)
}
fn geometry(s: Shape) -> Check<Plan> {
    // Deliberately narrow first proof: RGBA32_FLOAT (DXGI 2).
    if s.dimension != 3 || s.samples != 1 || s.planes != 1 ||
        s.width == 0 || s.height == 0 || s.array == 0 || s.mips == 0 ||
        s.source_kind != 0 || s.dest_kind != 1 || s.corner != [0; 3] {
        return Err(Refusal::Shape);
    }
    if [s.guest_format, s.host_format, s.footprint_format] != [2; 3] {
        return Err(Refusal::Format);
    }
    let max_mips = 64 - s.width.max(s.height).leading_zeros();
    if s.mips > max_mips || u64::from(s.sub) >= mul(s.mips.into(), s.array.into())? {
        return Err(Refusal::Subresource);
    }
    let mip = s.sub % s.mips;
    let w = (s.width >> mip).max(1);
    let h = (s.height >> mip).max(1);
    if w > u64::from(u32::MAX) || h > u64::from(u32::MAX) {
        return Err(Refusal::Shape);
    }
    if let Some(b) = s.source_box {
        if b != [0, 0, 0, w, h, 1] { return Err(Refusal::Box); }
    }
    let row = mul(w, 16)?;
    let active = mul(row, h)?;
    if [s.footprint_width, s.footprint_height, s.footprint_depth] != [w,h,1] ||
        s.host_rows != h || s.host_row_size != row || s.guest_pitch < row ||
        s.host_pitch < row || s.host_pitch > u64::from(u32::MAX) ||
        s.host_pitch % 256 != 0 || s.host_offset % 512 != 0 ||
        s.host_total == 0 || s.host_total == u64::MAX {
        return Err(Refusal::Footprint);
    }
    let guest_span = span(h, s.guest_pitch, row)?;
    let guest_end = add(s.guest_offset, guest_span)?;
    let host_end = add(s.host_offset, span(h, s.host_pitch, row)?)?;
    if guest_end > s.guest_width || host_end > s.host_total || s.host_total > s.host_width {
        return Err(Refusal::Bounds);
    }
    // Relative offsets must also fit Rust slice indexing and pointer arithmetic.
    if [guest_end, host_end, s.host_total, active].iter().any(|&n| n > isize::MAX as u64) {
        return Err(Refusal::Overflow);
    }
    Ok(Plan { sub:s.sub, row, rows:h, active, guest_pitch:s.guest_pitch,
        guest_offset:s.guest_offset, guest_span, host_pitch:s.host_pitch,
        host_offset:s.host_offset, host_end })
}
impl Plan {
    fn row_intervals(&self, i: u64) -> Check<([u64;2],[u64;2])> {
        if i >= self.rows { return Err(Refusal::Bounds); }
        let g = add(self.guest_offset, mul(i,self.guest_pitch)?)?;
        let h = add(self.host_offset, mul(i,self.host_pitch)?)?;
        Ok(([g,add(g,self.row)?],[h,add(h,self.row)?]))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Kind { Ordinary, Texture }
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum State { Pending, Recorded { copy: u64 }, Refused(Refusal) }
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Entry { ordinal: u64, kind: Kind, selection: u64, state: State, delivery: Option<u64> }
#[derive(Debug)]
struct Ledger { entries: Vec<Entry>, next: u64, cap: usize, poison: Option<Refusal> }
#[derive(Debug)]
struct Frozen { entries: Vec<Entry>, poison: Option<Refusal> }
impl Ledger {
    fn new(cap: usize) -> Self { Self {entries:Vec::new(),next:0,cap,poison:None} }
    fn fail<T>(&mut self, why: Refusal) -> Check<T> {
        if self.poison.is_none() { self.poison = Some(why); }
        Err(why)
    }
    fn select(&mut self, kind:Kind, selection:u64) -> Check<u64> {
        if let Some(p) = self.poison { return Err(p); }
        if self.entries.last().is_some_and(|e| e.selection >= selection) {
            return self.fail(Refusal::Transition);
        }
        let Some(next) = self.next.checked_add(1) else { return self.fail(Refusal::Overflow); };
        if self.entries.len() >= self.cap || self.entries.try_reserve(1).is_err() {
            return self.fail(Refusal::Capacity);
        }
        let ordinal = self.next;
        self.entries.push(Entry {ordinal,kind,selection,state:State::Pending,delivery:None});
        self.next = next;
        Ok(ordinal)
    }
    fn outcome(&mut self, ordinal:u64, state:State) -> Check<()> {
        if let Some(p) = self.poison { return Err(p); }
        if state == State::Pending || !self.entries.iter().any(|e| e.ordinal == ordinal && e.state == State::Pending) {
            return self.fail(Refusal::Transition);
        }
        if let State::Recorded {copy} = state {
            if self.entries.iter().any(|e| e.state == state && e.ordinal != ordinal) {
                return self.fail(Refusal::Transition);
            }
            // Copy position is supplied by caller; no ordering inference from ordinal.
            let _ = copy;
        }
        self.entries.iter_mut().find(|e| e.ordinal == ordinal).unwrap().state = state;
        Ok(())
    }
    fn delivery_position(&mut self, ordinal:u64, position:u64) -> Check<()> {
        if let Some(p) = self.poison { return Err(p); }
        if self.entries.iter().any(|e| e.delivery == Some(position)) ||
            !self.entries.iter().any(|e| e.ordinal == ordinal && e.delivery.is_none() && matches!(e.state,State::Recorded{..})) {
            return self.fail(Refusal::Transition);
        }
        self.entries.iter_mut().find(|e| e.ordinal == ordinal).unwrap().delivery = Some(position);
        Ok(())
    }
    fn has_obligation(&self) -> bool { self.poison.is_some() || !self.entries.is_empty() }
    // Freeze retains all evidence, even when admission would be refused.
    fn freeze(self) -> Frozen {
        Frozen { entries:self.entries, poison:self.poison }
    }
}
impl Frozen {
    fn admissible_recording(&self) -> bool {
        self.poison.is_none() && self.entries.iter().all(|e|
            matches!(e.state,State::Recorded{..}) && e.delivery.is_some())
    }
    // This is recording-only readiness; not semantic delivery or dispatch authority.
}

#[cfg(test)]
mod tests {
    use super::*;
    fn shape() -> Shape {
        Shape { dimension:3,samples:1,planes:1,guest_format:2,host_format:2,footprint_format:2,
            width:3,height:2,array:1,mips:1,sub:0,source_kind:0,dest_kind:1,corner:[0;3],source_box:None,
            footprint_width:3,footprint_height:2,footprint_depth:1,guest_pitch:64,guest_offset:8,guest_width:128,
            host_pitch:256,host_offset:512,host_rows:2,host_row_size:48,host_total:816,host_width:832 }
    }
    #[test]
    fn geometry_and_independent_ordered_row_oracle() {
        let p = geometry(shape()).unwrap();
        assert_eq!((p.active,p.guest_span,p.host_end),(96,112,816));
        assert_eq!(p.row_intervals(0),Ok(([8,56],[512,560])));
        assert_eq!(p.row_intervals(1),Ok(([72,120],[768,816])));
        assert_eq!(p.row_intervals(2),Err(Refusal::Bounds));
        let mut source = [0xCCu8;832];
        for j in 0..48 { source[512+j] = j as u8; source[768+j] = 128+j as u8; }
        let mut expected = [0xA5u8;128];
        for j in 0..48 { expected[8+j]=j as u8; expected[72+j]=128+j as u8; }
        let mut actual = [0xA5u8;128];
        for i in 0..p.rows {
            let ([g,e],[h,f]) = p.row_intervals(i).unwrap();
            actual[g as usize..e as usize].copy_from_slice(&source[h as usize..f as usize]);
        }
        assert_eq!(actual,expected);
        let mut reversed = actual;
        reversed[8..56].copy_from_slice(&actual[72..120]);
        reversed[72..120].copy_from_slice(&actual[8..56]);
        assert_ne!(reversed,expected);
        let mut duplicate = actual;
        duplicate[72..120].copy_from_slice(&actual[8..56]);
        assert_ne!(duplicate,expected);
        let mut partial = actual; partial[119]=0xA5;
        assert_ne!(partial,expected);
        let mut padding = actual; padding[56]=0;
        assert_ne!(padding,expected);
    }
    #[test]
    fn refusal_controls() {
        let s = shape();
        for bad in [
            Shape{dimension:4,..s},Shape{samples:2,..s},Shape{planes:2,..s},
            Shape{source_kind:2,..s},Shape{dest_kind:0,..s},Shape{corner:[1,0,0],..s},
            Shape{host_format:28,..s},Shape{footprint_format:1,..s},Shape{guest_format:1,..s},
            Shape{mips:0,..s},Shape{mips:4,..s},Shape{sub:1,..s},
            Shape{source_box:Some([0,0,0,2,2,1]),..s},
            Shape{footprint_depth:2,..s},Shape{host_rows:1,..s},Shape{host_row_size:47,..s},
            Shape{guest_pitch:47,..s},Shape{host_pitch:255,..s},Shape{host_offset:1,..s},
            Shape{host_total:u64::MAX,..s},Shape{host_total:815,..s},Shape{host_width:815,..s},
            Shape{guest_width:119,..s},Shape{guest_offset:u64::MAX,..s},Shape{guest_pitch:u64::MAX,..s},
            Shape{height:0,..s},Shape{width:u64::MAX,..s}
        ] { assert!(geometry(bad).is_err(), "{bad:?}"); }
        assert!(geometry(Shape{source_box:Some([0,0,0,3,2,1]),..s}).is_ok());
        let mip = Shape{width:6,height:4,mips:2,sub:1,..s};
        assert_eq!(geometry(mip).unwrap().row,48);
    }
    #[test]
    fn separate_positions_and_refusal_retention() {
        let mut l = Ledger::new(4);
        let t = l.select(Kind::Texture,10).unwrap();
        let o = l.select(Kind::Ordinary,11).unwrap();
        assert!(l.has_obligation());
        l.outcome(o,State::Recorded{copy:20}).unwrap();
        l.outcome(t,State::Recorded{copy:30}).unwrap();
        l.delivery_position(t,0).unwrap();
        l.delivery_position(o,1).unwrap();
        let f = l.freeze();
        assert!(f.admissible_recording());
        assert_eq!(f.entries[0].state,State::Recorded{copy:30});
        assert_eq!(f.entries[1].delivery,Some(1));
        let mut l = Ledger::new(2);
        let o = l.select(Kind::Ordinary,0).unwrap();
        l.outcome(o,State::Refused(Refusal::Shape)).unwrap();
        assert!(l.has_obligation());
        let f = l.freeze();
        assert!(!f.admissible_recording());
        assert_eq!(f.entries[0].state,State::Refused(Refusal::Shape));
    }
    #[test]
    fn pending_poison_and_duplicate_fail_closed() {
        assert!(Ledger::new(0).freeze().admissible_recording());
        let mut l = Ledger::new(0);
        assert_eq!(l.select(Kind::Ordinary,0),Err(Refusal::Capacity));
        assert!(l.has_obligation());
        assert!(!l.freeze().admissible_recording());
        let mut l = Ledger::new(1);
        l.next = u64::MAX;
        assert_eq!(l.select(Kind::Ordinary,0),Err(Refusal::Overflow));
        assert!(!l.freeze().admissible_recording());
        let mut l = Ledger::new(2);
        let a = l.select(Kind::Ordinary,0).unwrap();
        assert!(l.has_obligation());
        l.outcome(a,State::Recorded{copy:0}).unwrap();
        assert_eq!(l.outcome(a,State::Recorded{copy:1}),Err(Refusal::Transition));
        assert!(!l.freeze().admissible_recording());
        let mut l = Ledger::new(2);
        l.select(Kind::Ordinary,0).unwrap();
        assert!(!l.freeze().admissible_recording());
        let mut l = Ledger::new(2);
        let a=l.select(Kind::Ordinary,0).unwrap();
        let b=l.select(Kind::Ordinary,1).unwrap();
        l.outcome(a,State::Recorded{copy:0}).unwrap();
        l.outcome(b,State::Recorded{copy:1}).unwrap();
        l.delivery_position(a,0).unwrap();
        assert_eq!(l.delivery_position(b,0),Err(Refusal::Transition));
        assert!(!l.freeze().admissible_recording());
    }
}
