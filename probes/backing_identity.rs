// SPDX-License-Identifier: GPL-3.0-or-later
//! Caller-free P10/P12 observational backing identity prototype.
//! No host calls, runtime flags, lock acquisition, writer admission or delivery.
//! A future adapter must serialize events with the actual mapping writer and
//! resolve/validate with its borrowed reader, and drop retirements outside locks.
//! Limits cap model elements/work, not native allocation bytes or wall time.
//! The adapter must bound outstanding detached retirement batches and promptly
//! release them; the model does not track cumulative retired backing capacity.
use std::{
    collections::BTreeMap,
    sync::{Arc, atomic::{AtomicUsize, Ordering}},
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum State { Disabled, Complete, Unknown }

#[derive(Clone, Copy)]
pub struct Limits {
    pub views: usize,
    pub visits: usize,
    pub spans: usize,
    pub plans: usize,
}

struct Span<T: ?Sized> {
    owner: Arc<T>,
    extent: usize,
    offset: usize,
    len: usize,
}

#[must_use = "retire outside the mapping and mirror critical sections"]
pub struct Retired<T: ?Sized> {
    one: Option<Span<T>>,
    all: BTreeMap<usize, Span<T>>,
}

impl<T: ?Sized> Retired<T> {
    fn empty() -> Self { Self { one: None, all: BTreeMap::new() } }
    pub fn len(&self) -> usize { (if self.one.is_some() { 1 } else { 0 }) + self.all.len() }
    pub fn is_empty(&self) -> bool { self.len() == 0 }
}

// One reservation per plan. The Arc is also a non-recycled mirror identity.
// A plan cannot be cloned or extract its retained owners through public APIs.
struct Reservation(Arc<AtomicUsize>);
impl Drop for Reservation {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::AcqRel);
    }
}

pub struct Plan<T: ?Sized> {
    // Field drop order releases owners before returning the reservation.
    spans: Vec<Span<T>>,
    reservation: Reservation,
    epoch: u64,
    repeated_bytes: bool,
}
impl<T: ?Sized> Plan<T> {
    pub fn span_count(&self) -> usize { self.spans.len() }
    pub fn repeated_bytes(&self) -> bool { self.repeated_bytes }
    pub fn extent_at(&self, i: usize) -> Option<(usize, usize, usize)> {
        self.spans.get(i).map(|s| (s.offset, s.len, s.extent))
    }
    pub fn same_owner(&self, a: usize, b: usize) -> Option<bool> {
        Some(Arc::ptr_eq(&self.spans.get(a)?.owner, &self.spans.get(b)?.owner))
    }
}

pub struct Mirror<T: ?Sized> {
    state: State,
    epoch: u64,
    limits: Limits,
    views: BTreeMap<usize, Span<T>>,
    budget: Option<Arc<AtomicUsize>>,
}

impl<T: ?Sized> Mirror<T> {
    // Startup-only construction. No public enable/reset method.
    pub fn new(enabled: bool, limits: Limits) -> Self {
        let valid = limits.views > 0 && limits.visits > 0
            && limits.spans > 0 && limits.plans > 0;
        let state = if !enabled { State::Disabled }
            else if valid { State::Complete } else { State::Unknown };
        Self {
            state, epoch: 0, limits, views: BTreeMap::new(),
            budget: if state == State::Complete { Some(Arc::new(AtomicUsize::new(0))) } else { None },
        }
    }

    pub fn state(&self) -> State { self.state }

    // Sticky failure: detach, do not destroy retained native owners here.
    pub fn uncertain(&mut self) -> Retired<T> {
        if self.state != State::Complete { return Retired::empty(); }
        self.state = State::Unknown;
        Retired { one: None, all: std::mem::take(&mut self.views) }
    }

    fn advance(&mut self) -> Result<(), Retired<T>> {
        if self.state != State::Complete { return Err(Retired::empty()); }
        match self.epoch.checked_add(1) {
            Some(next) => { self.epoch = next; Ok(()) }
            None => Err(self.uncertain()),
        }
    }

    // Invalidate before an attempted host mutation, even when it refuses.
    // Known refusal requires no further event; uncertain cleanup calls uncertain().
    pub fn attempt(&mut self) -> Retired<T> {
        match self.advance() { Ok(()) => Retired::empty(), Err(r) => r }
    }

    // Only for a successful individual committed host view. Borrow owner so
    // disabled/rejected calls do not clone or consume it. The extent must be
    // immutable authoritative owner metadata: the indexed-alias check cannot
    // detect a conflicting extent after all views of that owner are removed.
    pub fn insert(&mut self, at: usize, len: usize, owner: &Arc<T>,
                  offset: usize, extent: usize) -> Retired<T> {
        if let Err(r) = self.advance() { return r; }
        let Some(end) = at.checked_add(len) else { return self.uncertain(); };
        if len == 0 || offset.checked_add(len).map_or(true, |e| e > extent)
            || self.views.len() >= self.limits.views
            || self.views.range(..=at).next_back()
                .map_or(false, |(&base, s)| base + s.len > at)
            || self.views.range(at..end).next().is_some()
            || self.views.values().any(|s| Arc::ptr_eq(&s.owner, owner) && s.extent != extent)
        { return self.uncertain(); }
        self.views.insert(at, Span { owner: Arc::clone(owner), extent, offset, len });
        Retired::empty()
    }

    // Whole-view removal only, after successful host unmap.
    pub fn remove(&mut self, at: usize, len: usize) -> Retired<T> {
        if let Err(r) = self.advance() { return r; }
        if self.views.get(&at).map_or(true, |s| s.len != len) {
            return self.uncertain();
        }
        Retired { one: self.views.remove(&at), all: BTreeMap::new() }
    }

    // Bounded read-local refusal never pretends to be a complete plan.
    // In contrast to an uncertain event/index failure, an exhausted reader
    // budget or a hole does not mutate the authoritative observation state.
    // None means unknown for this query, not proof of an unmapped range or
    // permission to access it. CAS retry is not a strict time bound.
    pub fn resolve(&self, address: usize, len: usize) -> Option<Plan<T>> {
        if self.state != State::Complete || len == 0 { return None; }
        let end = address.checked_add(len)?;
        let budget = self.budget.as_ref()?;
        budget.fetch_update(Ordering::AcqRel, Ordering::Acquire, |n| {
            if n < self.limits.plans { n.checked_add(1) } else { None }
        }).ok()?;
        let reservation = Reservation(Arc::clone(budget));
        // Reserve before allocating work metadata, bounding concurrent builders too.
        let mut at = address;
        let mut visits = 0usize;
        // First collect borrowed metadata only; no owner clones on refusal.
        let mut parts: Vec<(&Span<T>, usize, usize)> = Vec::new();
        while at < end {
            if visits == self.limits.visits { return None; }
            visits += 1;
            let (&base, s) = self.views.range(..=at).next_back()?;
            let within = at - base;
            if within >= s.len { return None; }
            let count = (s.len - within).min(end - at);
            let off = s.offset.checked_add(within)?;
            if off.checked_add(count)? > s.extent { return None; }
            if let Some(last) = parts.last_mut() {
                if Arc::ptr_eq(&last.0.owner, &s.owner)
                    && last.1.checked_add(last.2) == Some(off)
                {
                    last.2 = last.2.checked_add(count)?;
                    at += count;
                    continue;
                }
            }
            if parts.len() == self.limits.spans { return None; }
            parts.push((s, off, count));
            at += count;
        }
        // Compare retained object identity, not handles, and keep VA order.
        let repeated_bytes = parts.iter().enumerate().any(|(i, (a, off, n))| {
            parts[..i].iter().any(|(b, other, m)| {
                Arc::ptr_eq(&a.owner, &b.owner)
                    && *off < *other + *m && *other < *off + *n
            })
        });
        let spans = parts.into_iter().map(|(s, offset, len)| Span {
            owner: Arc::clone(&s.owner), extent: s.extent, offset, len,
        }).collect();
        Some(Plan { spans, reservation, epoch: self.epoch, repeated_bytes })
    }

    // Observational freshness only, never a writer lease or GPU completion.
    pub fn current(&self, plan: &Plan<T>) -> bool {
        self.state == State::Complete && self.epoch == plan.epoch
            && self.budget.as_ref().map_or(false, |id| Arc::ptr_eq(id, &plan.reservation.0))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn limits() -> Limits { Limits { views: 8, visits: 8, spans: 8, plans: 2 } }
    fn map(m: &mut Mirror<u8>, va: usize, len: usize, a: &Arc<u8>, off: usize) {
        assert!(m.insert(va, len, a, off, 32).is_empty());
        assert_eq!(m.state(), State::Complete); // empty retirement alone is not success
    }

    #[test]
    fn disabled_never_retains_owner() {
        let a = Arc::new(1);
        let mut m = Mirror::new(false, limits());
        assert!(m.attempt().is_empty());
        assert!(m.insert(0, 8, &a, 0, 32).is_empty());
        assert!(m.remove(0, 8).is_empty());
        assert!(m.uncertain().is_empty());
        assert!(m.resolve(0, 8).is_none());
        assert_eq!(m.state(), State::Disabled);
        assert_eq!(Arc::strong_count(&a), 1);
    }

    #[test]
    fn true_extent_and_overflow_fail_closed() {
        let a = Arc::new(1);
        for (va, n, off, extent) in [(0, 2, 31, 32), (usize::MAX, 1, 0, 32),
            (0, 2, usize::MAX, usize::MAX), (0, 0, 0, 32)] {
            let mut m = Mirror::new(true, limits());
            assert!(m.insert(va, n, &a, off, extent).is_empty());
            assert_eq!(m.state(), State::Unknown);
        }
    }

    #[test]
    fn coalesces_contiguous_same_owner_only() {
        let a = Arc::new(1); let b = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 10, 4, &a, 0);
        map(&mut m, 14, 4, &a, 4);
        map(&mut m, 18, 4, &b, 8);
        let p = m.resolve(12, 9).unwrap();
        assert_eq!(p.span_count(), 2);
        assert_eq!(p.extent_at(0), Some((2, 6, 32)));
        assert_eq!(p.extent_at(1), Some((8, 3, 32)));
        assert_eq!(p.same_owner(0, 1), Some(false));
        assert!(!p.repeated_bytes());
    }

    #[test]
    fn aliases_preserve_va_order() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 0, 8, &a, 8);
        map(&mut m, 8, 8, &a, 4);
        let p = m.resolve(0, 16).unwrap();
        assert_eq!(p.extent_at(0), Some((8, 8, 32)));
        assert_eq!(p.extent_at(1), Some((4, 8, 32)));
        assert!(p.repeated_bytes());
    }

    #[test]
    fn zero_hole_and_overflow_never_resolve() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 0, 4, &a, 0);
        map(&mut m, 8, 4, &a, 8);
        assert!(m.resolve(0, 0).is_none());
        assert!(m.resolve(0, 12).is_none());
        assert!(m.resolve(usize::MAX, 1).is_none());
        assert_eq!(m.state(), State::Complete);
    }

    #[test]
    fn refusal_invalidates_but_keeps_exact_view() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 0, 8, &a, 0);
        let p = m.resolve(0, 8).unwrap();
        assert!(m.current(&p));
        assert!(m.attempt().is_empty()); // host refuses
        assert!(!m.current(&p));
        let fresh = m.resolve(0, 8).unwrap();
        assert!(m.current(&fresh));
    }

    #[test]
    fn partial_success_then_uncertainty_detaches() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 0, 4, &a, 0);
        map(&mut m, 4, 4, &a, 4);
        assert_eq!(m.remove(0, 4).len(), 1);
        assert!(m.resolve(0, 4).is_none());
        let p = m.resolve(4, 4).unwrap();
        let retired = m.uncertain();
        assert_eq!(retired.len(), 1);
        assert!(!m.current(&p));
        assert!(m.insert(8, 4, &a, 8, 32).is_empty());
        assert!(m.resolve(4, 4).is_none());
        assert_eq!(m.state(), State::Unknown);
    }

    #[test]
    fn epoch_exhaustion_never_wraps() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 0, 4, &a, 0);
        m.epoch = u64::MAX;
        let p = m.resolve(0, 4).unwrap();
        assert_eq!(m.attempt().len(), 1);
        assert_eq!(m.state(), State::Unknown);
        assert!(!m.current(&p));
    }

    #[test]
    fn view_capacity_and_inconsistent_extent_are_sticky() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, Limits { views: 1, ..limits() });
        map(&mut m, 0, 4, &a, 0);
        assert_eq!(m.insert(8, 4, &a, 8, 32).len(), 1);
        assert_eq!(m.state(), State::Unknown);
        let mut n = Mirror::new(true, limits());
        map(&mut n, 0, 4, &a, 0);
        assert_eq!(n.insert(8, 4, &a, 8, 64).len(), 1);
        assert_eq!(n.state(), State::Unknown);
    }

    #[test]
    fn read_budgets_bound_work_and_outstanding_plans() {
        let a = Arc::new(1); let b = Arc::new(2);
        let mut m = Mirror::new(true, Limits { visits: 1, plans: 1, ..limits() });
        map(&mut m, 0, 4, &a, 0);
        map(&mut m, 4, 4, &a, 4);
        for _ in 0..3 {
            assert!(m.resolve(0, 8).is_none()); // coalescing cannot bypass visit cap
            assert!(m.resolve(12, 1).is_none()); // hole releases reservation too
            assert!(m.resolve(0, 4).is_some()); // no permit leak on refusal
        }
        let mut n = Mirror::new(true, Limits { spans: 1, plans: 1, ..limits() });
        map(&mut n, 0, 4, &a, 0);
        map(&mut n, 4, 4, &b, 0);
        assert!(n.resolve(0, 8).is_none()); // releases builder reservation on refusal
        let p = n.resolve(0, 4).unwrap();
        assert!(n.resolve(4, 4).is_none());
        let retired = n.remove(0, 4);
        drop(retired);
        assert!(!n.current(&p));
        assert!(n.resolve(4, 4).is_none()); // stale plan still holds its permit
        let budget = Arc::clone(n.budget.as_ref().unwrap());
        assert_eq!(budget.load(Ordering::Acquire), 1);
        drop(n.uncertain());
        assert_eq!(n.state(), State::Unknown);
        assert_eq!(budget.load(Ordering::Acquire), 1); // no reset on uncertainty
        drop(p);
        assert_eq!(budget.load(Ordering::Acquire), 0);
        assert!(n.resolve(4, 4).is_none()); // Unknown stays sticky

        let mut fresh = Mirror::new(true, Limits { plans: 1, ..limits() });
        map(&mut fresh, 0, 4, &b, 0);
        let p = fresh.resolve(0, 4).unwrap();
        assert!(fresh.resolve(0, 4).is_none());
        drop(p);
        assert!(fresh.resolve(0, 4).is_some());
    }

    #[test]
    fn retirement_and_plan_pin_independently() {
        for plan_first in [true, false] {
            let a = Arc::new(1);
            let weak = Arc::downgrade(&a);
            let mut m = Mirror::new(true, limits());
            map(&mut m, 0, 4, &a, 0);
            let p = m.resolve(0, 4).unwrap();
            let retired = m.remove(0, 4);
            drop(a);
            if plan_first {
                drop(p);
                assert!(weak.upgrade().is_some()); // retired record alone
                drop(retired);
            } else {
                drop(retired);
                assert!(weak.upgrade().is_some()); // stale plan alone
                drop(p);
            }
            assert!(weak.upgrade().is_none());
        }
    }

    #[test]
    fn distinct_mirror_tokens_and_invalid_remove() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        let mut n = Mirror::new(true, limits());
        map(&mut m, 0, 4, &a, 0);
        map(&mut n, 0, 4, &a, 0);
        let p = m.resolve(0, 4).unwrap();
        assert!(!n.current(&p));
        assert_eq!(m.remove(1, 3).len(), 1);
        assert!(!m.current(&p));
        assert_eq!(m.state(), State::Unknown);
    }

    #[test]
    fn overlapping_virtual_insert_fails_closed() {
        let a = Arc::new(1);
        let mut m = Mirror::new(true, limits());
        map(&mut m, 0, 8, &a, 0);
        assert_eq!(m.insert(4, 8, &a, 8, 32).len(), 1);
        assert_eq!(m.state(), State::Unknown);
    }
}
