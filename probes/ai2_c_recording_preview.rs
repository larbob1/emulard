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
    // Normalized absolute exclusive end, NOT the raw API byte count.
    host_limit_end: u64, host_width: u64,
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
        s.host_limit_end == 0 || s.host_limit_end == u64::MAX {
        return Err(Refusal::Footprint);
    }
    let guest_span = span(h, s.guest_pitch, row)?;
    let guest_end = add(s.guest_offset, guest_span)?;
    let host_end = add(s.host_offset, span(h, s.host_pitch, row)?)?;
    if guest_end > s.guest_width || host_end > s.host_limit_end || s.host_limit_end > s.host_width {
        return Err(Refusal::Bounds);
    }
    // Active ranges must fit isize; constructing a whole slice additionally
    // requires independently verified full allocation extent/lifetime.
    if [guest_end, host_end, s.host_limit_end, active].iter().any(|&n| n > isize::MAX as u64) {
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
struct OccurrenceKey { incarnation: u64, ordinal: u64 }
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Entry {
    key: OccurrenceKey, kind: Kind, selection: u64,
    plan: Option<Plan>, state: State, delivery: Option<u64>,
}
#[derive(Debug)]
struct Ledger {
    incarnation: u64, entries: Vec<Entry>, next: u64, cap: usize, poison: Option<Refusal>,
}
#[derive(Debug)]
struct Frozen { incarnation: u64, entries: Vec<Entry>, poison: Option<Refusal> }
impl Ledger {
    fn new(incarnation: u64, cap: usize) -> Self {
        Self { incarnation, entries: Vec::new(), next: 0, cap, poison: None }
    }
    fn fail<T>(&mut self, why: Refusal) -> Check<T> {
        let first = *self.poison.get_or_insert(why);
        Err(first)
    }
    fn select(&mut self, kind: Kind, selection: u64) -> Check<OccurrenceKey> {
        if let Some(p) = self.poison { return Err(p); }
        if self.entries.last().is_some_and(|e| e.selection >= selection) {
            return self.fail(Refusal::Transition);
        }
        let Some(next) = self.next.checked_add(1) else { return self.fail(Refusal::Overflow); };
        if self.entries.len() >= self.cap || self.entries.try_reserve(1).is_err() {
            return self.fail(Refusal::Capacity);
        }
        let key = OccurrenceKey { incarnation: self.incarnation, ordinal: self.next };
        self.entries.push(Entry { key, kind, selection, plan: None, state: State::Pending, delivery: None });
        self.next = next;
        Ok(key)
    }
    fn index(&mut self, key: OccurrenceKey) -> Check<usize> {
        if let Some(p) = self.poison { return Err(p); }
        if key.incarnation != self.incarnation { return self.fail(Refusal::Transition); }
        match self.entries.iter().position(|e| e.key == key) {
            Some(i) => Ok(i),
            None => self.fail(Refusal::Transition),
        }
    }
    // Reserve before calling. Compute the plan internally, never accept a plan
    // produced for another occurrence. Failed geometry retains its exact refusal.
    fn bind_ordinary(&mut self, key: OccurrenceKey, shape: Shape) -> Check<()> {
        let i = self.index(key)?;
        let e = &self.entries[i];
        if e.kind != Kind::Ordinary || e.state != State::Pending || e.plan.is_some() {
            return self.fail(Refusal::Transition);
        }
        match geometry(shape) {
            Ok(plan) => { self.entries[i].plan = Some(plan); Ok(()) }
            Err(why) => { self.entries[i].state = State::Refused(why); Err(why) }
        }
    }
    fn refuse(&mut self, key: OccurrenceKey, why: Refusal) -> Check<()> {
        let i = self.index(key)?;
        if self.entries[i].state != State::Pending { return self.fail(Refusal::Transition); }
        self.entries[i].state = State::Refused(why);
        Ok(())
    }
    fn record(&mut self, key: OccurrenceKey, copy: u64) -> Check<()> {
        let i = self.index(key)?;
        let e = &self.entries[i];
        let state = State::Recorded { copy };
        if e.state != State::Pending || (e.kind == Kind::Ordinary && e.plan.is_none()) ||
            self.entries.iter().any(|other| other.state == state) {
            return self.fail(Refusal::Transition);
        }
        self.entries[i].state = state;
        Ok(())
    }
    fn delivery_position(&mut self, key: OccurrenceKey, position: u64) -> Check<()> {
        let i = self.index(key)?;
        let e = &self.entries[i];
        if !matches!(e.state, State::Recorded { .. }) || e.delivery.is_some() ||
            self.entries.iter().any(|other| other.delivery == Some(position)) {
            return self.fail(Refusal::Transition);
        }
        self.entries[i].delivery = Some(position);
        Ok(())
    }
    fn has_obligation(&self) -> bool { self.poison.is_some() || !self.entries.is_empty() }
    fn freeze(self) -> Frozen {
        Frozen { incarnation: self.incarnation, entries: self.entries, poison: self.poison }
    }
}
impl Frozen {
    // Recording-only predicate. Texture entries remain abstract, with no validated
    // physical geometry. No dispatch, fence, backing or semantic delivery authority.
    fn admissible_recording(&self) -> bool {
        self.poison.is_none() && self.entries.iter().all(|e|
            e.key.incarnation == self.incarnation &&
            matches!(e.state, State::Recorded { .. }) && e.delivery.is_some() &&
            (e.kind != Kind::Ordinary || e.plan.is_some()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn shape() -> Shape {
        Shape { dimension:3,samples:1,planes:1,guest_format:2,host_format:2,footprint_format:2,
            width:3,height:2,array:1,mips:1,sub:0,source_kind:0,dest_kind:1,corner:[0;3],source_box:None,
            footprint_width:3,footprint_height:2,footprint_depth:1,guest_pitch:64,guest_offset:8,guest_width:128,
            host_pitch:256,host_offset:512,host_rows:2,host_row_size:48,host_limit_end:816,host_width:832 }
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
        use Refusal::{Format,Subresource,Box,Footprint,Bounds,Overflow};
        let s = shape();
        for (bad, expected) in [
            (Shape{dimension:4,..s},Refusal::Shape), (Shape{samples:2,..s},Refusal::Shape),
            (Shape{planes:2,..s},Refusal::Shape), (Shape{source_kind:2,..s},Refusal::Shape),
            (Shape{dest_kind:0,..s},Refusal::Shape), (Shape{corner:[1,0,0],..s},Refusal::Shape),
            (Shape{host_format:28,..s},Format), (Shape{footprint_format:1,..s},Format),
            (Shape{guest_format:1,..s},Format), (Shape{mips:0,..s},Refusal::Shape),
            (Shape{mips:4,..s},Subresource), (Shape{sub:1,..s},Subresource),
            (Shape{source_box:Some([0,0,0,2,2,1]),..s},Box),
            (Shape{footprint_depth:2,..s},Footprint), (Shape{host_rows:1,..s},Footprint),
            (Shape{host_row_size:47,..s},Footprint), (Shape{guest_pitch:47,..s},Footprint),
            (Shape{host_pitch:255,..s},Footprint), (Shape{host_offset:1,..s},Footprint),
            (Shape{host_limit_end:u64::MAX,..s},Footprint), (Shape{host_limit_end:815,..s},Bounds),
            (Shape{host_width:815,..s},Bounds), (Shape{guest_width:119,..s},Bounds),
            (Shape{guest_offset:u64::MAX,..s},Overflow), (Shape{guest_pitch:u64::MAX,..s},Overflow),
            (Shape{height:0,..s},Refusal::Shape), (Shape{width:u64::MAX,..s},Refusal::Shape),
        ] { assert_eq!(geometry(bad), Err(expected), "{bad:?}"); }
        assert!(geometry(Shape{source_box:Some([0,0,0,3,2,1]),..s}).is_ok());
    }
    #[test]
    fn array_mip_single_row_and_overflow_boundaries() {
        let s = shape();
        let mip = Shape{width:6,height:4,array:2,mips:2,sub:3,..s};
        let p = geometry(mip).unwrap();
        assert_eq!((p.sub,p.row,p.rows,p.active,p.guest_span,p.host_end),(3,48,2,96,112,816));
        assert_eq!(geometry(Shape{sub:4,..mip}),Err(Refusal::Subresource));
        let one = Shape{height:1,footprint_height:1,host_rows:1,guest_width:56,
            host_limit_end:560,host_width:560,..s};
        let p = geometry(one).unwrap();
        assert_eq!((p.active,p.guest_span,p.host_end),(48,48,560));
        assert_eq!(p.row_intervals(0),Ok(([8,56],[512,560])));
        assert_eq!(p.row_intervals(1),Err(Refusal::Bounds));
        assert_eq!(geometry(Shape{guest_width:55,..one}),Err(Refusal::Bounds));
        assert_eq!(geometry(Shape{host_limit_end:559,..one}),Err(Refusal::Bounds));
        assert_eq!(geometry(Shape{width:u32::MAX.into(),height:u32::MAX.into(),..s}),Err(Refusal::Overflow));
        assert_eq!(geometry(Shape{guest_pitch:u64::MAX,..s}),Err(Refusal::Overflow));
        assert_eq!(geometry(Shape{guest_offset:u64::MAX,..s}),Err(Refusal::Overflow));
        let three = Shape{height:3,footprint_height:3,host_rows:3,guest_width:256,
            host_offset:u64::MAX-511,..s};
        assert_eq!(geometry(three),Err(Refusal::Overflow));
    }
    fn ordinary(l: &mut Ledger, selection: u64) -> OccurrenceKey {
        let k = l.select(Kind::Ordinary,selection).unwrap();
        l.bind_ordinary(k,shape()).unwrap();
        k
    }
    fn entry(key: OccurrenceKey, kind: Kind, selection: u64, plan: Option<Plan>,
        state: State, delivery: Option<u64>) -> Entry {
        Entry { key,kind,selection,plan,state,delivery }
    }
    fn assert_frozen(l: Ledger, incarnation: u64, entries: &[Entry], poison: Option<Refusal>, ready: bool) {
        let f = l.freeze();
        assert_eq!(f.incarnation,incarnation);
        assert_eq!(f.entries.as_slice(),entries);
        assert_eq!(f.poison,poison);
        assert_eq!(f.admissible_recording(),ready);
    }
    #[test]
    fn separate_positions_and_repeated_geometry() {
        let p = Some(geometry(shape()).unwrap());
        let mut l = Ledger::new(7,3);
        let t = l.select(Kind::Texture,10).unwrap();
        let a = ordinary(&mut l,11);
        let b = ordinary(&mut l,12);
        assert_ne!(a,b);
        assert!(l.has_obligation());
        l.record(a,20).unwrap(); l.record(t,30).unwrap(); l.record(b,40).unwrap();
        l.delivery_position(t,0).unwrap(); l.delivery_position(a,1).unwrap(); l.delivery_position(b,2).unwrap();
        assert_frozen(l,7,&[
            entry(t,Kind::Texture,10,None,State::Recorded{copy:30},Some(0)),
            entry(a,Kind::Ordinary,11,p,State::Recorded{copy:20},Some(1)),
            entry(b,Kind::Ordinary,12,p,State::Recorded{copy:40},Some(2)),
        ],None,true);
    }
    #[test]
    fn geometry_refusal_and_pending_are_retained() {
        let mut l = Ledger::new(7,2);
        let a = l.select(Kind::Ordinary,0).unwrap();
        let b = l.select(Kind::Ordinary,1).unwrap();
        assert_eq!(l.bind_ordinary(a,Shape{planes:2,..shape()}),Err(Refusal::Shape));
        assert!(l.has_obligation());
        assert_frozen(l,7,&[
            entry(a,Kind::Ordinary,0,None,State::Refused(Refusal::Shape),None),
            entry(b,Kind::Ordinary,1,None,State::Pending,None),
        ],None,false);
        let mut l=Ledger::new(7,1);
        let a=ordinary(&mut l,0);
        l.refuse(a,Refusal::Bounds).unwrap();
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,Some(geometry(shape()).unwrap()),
            State::Refused(Refusal::Bounds),None)],None,false);
    }
    #[test]
    fn missing_plan_and_wrong_occurrence_fail_closed() {
        for mode in 0..5 {
            let mut l = Ledger::new(7,2);
            let a = l.select(Kind::Ordinary,0).unwrap();
            let wrong = OccurrenceKey{incarnation:8,ordinal:a.ordinal};
            let missing = OccurrenceKey{incarnation:7,ordinal:99};
            let result = match mode {
                0 => l.record(a,0),
                1 => l.bind_ordinary(wrong,shape()),
                2 => l.bind_ordinary(missing,shape()),
                3 => l.record(wrong,0),
                _ => l.delivery_position(missing,0),
            };
            assert_eq!(result,Err(Refusal::Transition));
            assert_eq!(l.select(Kind::Texture,1),Err(Refusal::Transition));
            assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,None,State::Pending,None)],
                Some(Refusal::Transition),false);
        }
        let mut l=Ledger::new(7,1);
        let t=l.select(Kind::Texture,0).unwrap();
        assert_eq!(l.bind_ordinary(t,shape()),Err(Refusal::Transition));
        assert_frozen(l,7,&[entry(t,Kind::Texture,0,None,State::Pending,None)],Some(Refusal::Transition),false);
    }
    #[test]
    fn duplicate_binding_copy_delivery_and_missing_delivery() {
        let p=Some(geometry(shape()).unwrap());
        let mut l=Ledger::new(7,1);
        let a=ordinary(&mut l,0);
        assert_eq!(l.bind_ordinary(a,shape()),Err(Refusal::Transition));
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,p,State::Pending,None)],Some(Refusal::Transition),false);
        let mut l=Ledger::new(7,2);
        let a=ordinary(&mut l,0); let b=l.select(Kind::Texture,1).unwrap();
        l.record(a,4).unwrap();
        assert_eq!(l.record(b,4),Err(Refusal::Transition));
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,p,State::Recorded{copy:4},None),
            entry(b,Kind::Texture,1,None,State::Pending,None)],Some(Refusal::Transition),false);
        let mut l=Ledger::new(7,2);
        let a=ordinary(&mut l,0); let b=ordinary(&mut l,1);
        l.record(a,4).unwrap(); l.record(b,5).unwrap(); l.delivery_position(a,0).unwrap();
        assert_eq!(l.delivery_position(b,0),Err(Refusal::Transition));
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,p,State::Recorded{copy:4},Some(0)),
            entry(b,Kind::Ordinary,1,p,State::Recorded{copy:5},None)],Some(Refusal::Transition),false);
        let mut l=Ledger::new(7,1); let a=ordinary(&mut l,0); l.record(a,4).unwrap();
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,p,State::Recorded{copy:4},None)],None,false);
        let mut l=Ledger::new(7,1); let a=ordinary(&mut l,0); l.record(a,4).unwrap();
        assert_eq!(l.record(a,5),Err(Refusal::Transition));
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,p,State::Recorded{copy:4},None)],Some(Refusal::Transition),false);
    }
    #[test]
    fn first_poison_capacity_and_terminal_refusal() {
        assert_frozen(Ledger::new(7,0),7,&[],None,true);
        let mut l=Ledger::new(7,0);
        assert_eq!(l.select(Kind::Ordinary,0),Err(Refusal::Capacity));
        assert!(l.has_obligation());
        assert_eq!(l.record(OccurrenceKey{incarnation:8,ordinal:0},0),Err(Refusal::Capacity));
        assert_frozen(l,7,&[],Some(Refusal::Capacity),false);
        let mut l=Ledger::new(7,1); l.next=u64::MAX;
        assert_eq!(l.select(Kind::Ordinary,0),Err(Refusal::Overflow));
        assert_frozen(l,7,&[],Some(Refusal::Overflow),false);
        let mut l=Ledger::new(7,1); let a=l.select(Kind::Ordinary,0).unwrap();
        assert_eq!(l.select(Kind::Texture,1),Err(Refusal::Capacity));
        assert_eq!(l.bind_ordinary(a,shape()),Err(Refusal::Capacity));
        assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,None,State::Pending,None)],Some(Refusal::Capacity),false);
        for selection in [4,5] {
            let mut l=Ledger::new(7,2); let a=l.select(Kind::Ordinary,5).unwrap();
            assert_eq!(l.select(Kind::Texture,selection),Err(Refusal::Transition));
            assert_frozen(l,7,&[entry(a,Kind::Ordinary,5,None,State::Pending,None)],Some(Refusal::Transition),false);
        }
        for record in [true,false] {
            let mut l=Ledger::new(7,1); let a=l.select(Kind::Ordinary,0).unwrap();
            assert_eq!(l.bind_ordinary(a,Shape{planes:2,..shape()}),Err(Refusal::Shape));
            let result=if record { l.record(a,0) } else { l.delivery_position(a,0) };
            assert_eq!(result,Err(Refusal::Transition));
            assert_frozen(l,7,&[entry(a,Kind::Ordinary,0,None,State::Refused(Refusal::Shape),None)],Some(Refusal::Transition),false);
        }
    }
}
