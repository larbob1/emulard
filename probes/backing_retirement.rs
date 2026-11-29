// SPDX-License-Identifier: GPL-3.0-or-later
//! Review-only retirement receiver using the accepted caller-free model.
//! This is not a runtime adapter, mapping witness, poison protocol or writer lease.
//! The caller must create Batch before acquiring PHYSICAL/MAPPING and release
//! it only after all guards; do not call begin on the disabled runtime path.
//! Single domain, no reset/re-enable. One emergency detach per domain lifetime.
#[path = "backing_identity.rs"]
mod backing_identity;

use backing_identity::{Limits, Mirror, Retired, State};
use std::sync::{Arc, atomic::{AtomicUsize, Ordering}};

struct Ledger {
    cap: usize,
    reserved: AtomicUsize,
}

#[derive(Clone)]
struct Pool(Arc<Ledger>);

// Reservation is conservative: unused slots remain charged through batch drop.
struct Credit {
    ledger: Arc<Ledger>,
    slots: usize,
}

impl Drop for Credit {
    fn drop(&mut self) {
        if self.slots != 0 {
            self.ledger.reserved.fetch_sub(self.slots, Ordering::AcqRel);
        }
    }
}

#[must_use = "declare before guards; retire only after guards release"]
struct Batch<T: ?Sized> {
    // Rust drops fields in declaration order, including during unwinding.
    // Credit must outlive the owned records (not release in Batch::drop).
    normal: Vec<Retired<T>>,
    emergency: Option<Retired<T>>,
    credit: Credit,
}

impl Pool {
    // Must run outside existing runtime locks. Single CAS: contention can
    // decline normal admission instead of waiting; no strict timing claim.
    fn begin<T: ?Sized>(&self, local_cap: usize) -> Batch<T> {
        let before = self.0.reserved.load(Ordering::Acquire);
        let want = local_cap.min(self.0.cap.saturating_sub(before));
        let slots = if want != 0 && self.0.reserved.compare_exchange(
            before, before + want, Ordering::AcqRel, Ordering::Acquire
        ).is_ok() { want } else { 0 };
        let mut credit = Credit { ledger: Arc::clone(&self.0), slots };
        let mut normal = Vec::new();
        if normal.try_reserve_exact(slots).is_err() {
            // No records exist and no guards are held yet.
            credit.ledger.reserved.fetch_sub(slots, Ordering::AcqRel);
            credit.slots = 0;
        }
        Batch { normal, emergency: None, credit }
    }
}

#[derive(Debug, PartialEq, Eq)]
struct WrongDomain;

// Only this domain can call its private mirror. No independent access/reset.
// In a real adapter this needs actual mapping witnesses and a health protocol.
struct Domain<T: ?Sized> {
    mirror: Mirror<T>,
    pool: Pool,
}

impl<T: ?Sized> Domain<T> {
    fn new(enabled: bool, limits: Limits, normal_cap: usize) -> Self {
        Self {
            mirror: Mirror::new(enabled, limits),
            pool: Pool(Arc::new(Ledger { cap: normal_cap, reserved: AtomicUsize::new(0) })),
        }
    }

    fn pool(&self) -> Pool { self.pool.clone() }

    fn check(&self, b: &Batch<T>) -> Result<(), WrongDomain> {
        if Arc::ptr_eq(&self.pool.0, &b.credit.ledger) { Ok(()) } else { Err(WrongDomain) }
    }

    // Called only on Complete -> Unknown. All events may detach the full
    // indexed map on this transition. The pre-existing Option slot receives
    // it by move without allocation; sticky state means no second assignment.
    fn uncertain(&mut self, b: &mut Batch<T>) -> Result<(), WrongDomain> {
        self.check(b)?;
        if self.mirror.state() == State::Complete {
            b.emergency = Some(self.mirror.uncertain());
        }
        Ok(())
    }

    fn attempt(&mut self, b: &mut Batch<T>) -> Result<(), WrongDomain> {
        self.check(b)?;
        if self.mirror.state() == State::Complete {
            let retired = self.mirror.attempt();
            // Accepted model: Complete => empty; Unknown => whole detach.
            if self.mirror.state() == State::Unknown {
                b.emergency = Some(retired);
            }
        }
        Ok(())
    }

    fn insert(&mut self, b: &mut Batch<T>, at: usize, len: usize,
              owner: &Arc<T>, offset: usize, extent: usize) -> Result<(), WrongDomain> {
        self.check(b)?;
        if self.mirror.state() == State::Complete {
            let retired = self.mirror.insert(at, len, owner, offset, extent);
            if self.mirror.state() == State::Unknown {
                b.emergency = Some(retired);
            }
        }
        Ok(())
    }

    fn remove(&mut self, b: &mut Batch<T>, at: usize, len: usize) -> Result<(), WrongDomain> {
        self.check(b)?;
        if self.mirror.state() != State::Complete { return Ok(()); }
        // Before detaching: reserve one infallible receiver slot, or disable
        // observation. A legacy mapping operation must not fail for this.
        if b.normal.len() == b.credit.slots {
            return self.uncertain(b);
        }
        let retired = self.mirror.remove(at, len);
        if self.mirror.state() == State::Unknown {
            b.emergency = Some(retired);
        } else {
            // Capacity was reserved outside guards and never shrinks.
            b.normal.push(retired);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{panic::{catch_unwind, AssertUnwindSafe}, sync::atomic::AtomicBool};

    fn limits() -> Limits { Limits { views: 3, visits: 3, spans: 3, plans: 2 } }
    fn insert(d: &mut Domain<u8>, b: &mut Batch<u8>, at: usize, owner: &Arc<u8>) {
        d.insert(b, at, 4, owner, 0, 4).unwrap();
        assert_eq!(d.mirror.state(), State::Complete);
    }

    #[test]
    fn overlapping_reservations_and_sticky_emergency() {
        let mut d = Domain::new(true, limits(), 1);
        let pool = d.pool();
        let owner = Arc::new(1u8);
        let mut first = pool.begin(1);
        insert(&mut d, &mut first, 100, &owner);
        insert(&mut d, &mut first, 200, &owner);
        let plan = d.mirror.resolve(100, 4).unwrap();
        d.remove(&mut first, 100, 4).unwrap();
        assert_eq!(first.normal.len(), 1);
        insert(&mut d, &mut first, 100, &owner);
        let mut second = pool.begin(1);
        assert_eq!(second.credit.slots, 0);
        d.remove(&mut second, 200, 4).unwrap();
        assert_eq!(d.mirror.state(), State::Unknown);
        assert_eq!(second.emergency.as_ref().unwrap().len(), 2);
        assert!(!d.mirror.current(&plan));
        d.uncertain(&mut second).unwrap();
        d.remove(&mut second, 100, 4).unwrap();
        assert_eq!(second.emergency.as_ref().unwrap().len(), 2);
        assert_eq!(Arc::strong_count(&owner), 5);
        drop(first);
        assert_eq!(pool.0.reserved.load(Ordering::Acquire), 0);
        drop(second);
        assert_eq!(Arc::strong_count(&owner), 2);
        drop(plan);
        assert_eq!(Arc::strong_count(&owner), 1);
    }

    #[test]
    fn attempt_refusal_and_insert_mismatch_use_emergency_without_normal_slots() {
        let mut d = Domain::new(true, limits(), 0);
        let mut b = d.pool().begin(1);
        let a = Arc::new(1u8);
        insert(&mut d, &mut b, 100, &a);
        let p = d.mirror.resolve(100, 4).unwrap();
        d.attempt(&mut b).unwrap(); // simulate known host refusal
        assert_eq!(d.mirror.state(), State::Complete);
        assert!(!d.mirror.current(&p));
        assert!(d.mirror.resolve(100, 4).is_some());
        assert!(b.emergency.is_none());
        d.insert(&mut b, 101, 4, &a, 0, 4).unwrap();
        assert_eq!(d.mirror.state(), State::Unknown);
        assert_eq!(b.emergency.as_ref().unwrap().len(), 1);
    }

    #[test]
    fn wrong_domain_rejected_before_mutation() {
        let mut a = Domain::<u8>::new(true, limits(), 2);
        let mut b = Domain::<u8>::new(true, limits(), 2);
        let pa = a.pool();
        let pb = b.pool();
        let mut ba = pa.begin(2);
        let mut bb = pb.begin(2);
        let oa = Arc::new(1u8);
        let ob = Arc::new(2u8);
        insert(&mut a, &mut ba, 100, &oa);
        insert(&mut a, &mut ba, 200, &oa);
        a.remove(&mut ba, 200, 4).unwrap();
        insert(&mut b, &mut bb, 100, &ob);
        insert(&mut b, &mut bb, 200, &ob);
        b.remove(&mut bb, 200, 4).unwrap();
        let ap = a.mirror.resolve(100, 4).unwrap();
        let bp = b.mirror.resolve(100, 4).unwrap();
        let ac = Arc::strong_count(&oa);
        let bc = Arc::strong_count(&ob);
        assert_eq!((ac, bc), (4, 4));

        // Keep one spare normal slot: otherwise remove could reject via
        // uncertain's guard even if its own domain check were absent.
        for batch in [&ba, &bb] {
            assert_eq!(batch.normal.len(), 1);
            assert_eq!(batch.credit.slots, 2);
            assert!(batch.normal.len() < batch.credit.slots);
        }

        // Nonempty receivers and live plans detect epoch changes and
        // accidental owner/credit/retirement mutations on each entry.
        for event in 0..4 {
            let result = match event {
                0 => a.attempt(&mut bb),
                1 => a.insert(&mut bb, 300, 4, &ob, 0, 4),
                2 => a.remove(&mut bb, 100, 4),
                3 => a.uncertain(&mut bb),
                _ => unreachable!(),
            };
            assert_eq!(result, Err(WrongDomain));
            assert_eq!(a.mirror.state(), State::Complete);
            assert_eq!(b.mirror.state(), State::Complete);
            assert!(a.mirror.current(&ap));
            assert!(b.mirror.current(&bp));
            for d in [&a, &b] {
                let fresh = d.mirror.resolve(100, 4).unwrap();
                assert_eq!(fresh.span_count(), 1);
                assert_eq!(fresh.extent_at(0), Some((0, 4, 4)));
                drop(fresh); // free the second plan slot before probing holes
                assert!(d.mirror.resolve(200, 4).is_none());
                assert!(d.mirror.resolve(300, 4).is_none());
            }
            assert_eq!(Arc::strong_count(&oa), ac);
            assert_eq!(Arc::strong_count(&ob), bc);
            for batch in [&ba, &bb] {
                assert_eq!(batch.normal.len(), 1);
                assert_eq!(batch.normal[0].len(), 1);
                assert!(batch.emergency.is_none());
                assert_eq!(batch.credit.slots, 2);
                assert!(batch.normal.len() < batch.credit.slots);
            }
            assert_eq!(pa.0.reserved.load(Ordering::Acquire), 2);
            assert_eq!(pb.0.reserved.load(Ordering::Acquire), 2);
        }

        // Positive control: a correct receiver may invalidate A, not B.
        a.attempt(&mut ba).unwrap();
        assert!(!a.mirror.current(&ap));
        assert!(b.mirror.current(&bp));
        assert_eq!(a.mirror.state(), State::Complete);
        assert_eq!(a.mirror.resolve(100, 4).unwrap().extent_at(0), Some((0, 4, 4)));
        assert_eq!(Arc::strong_count(&oa), ac);
        assert_eq!(Arc::strong_count(&ob), bc);
        assert_eq!(ba.normal.len(), 1);
        assert_eq!(bb.normal.len(), 1);
        assert!(ba.emergency.is_none() && bb.emergency.is_none());
    }

    struct DropReceipt {
        pool: Pool,
        guarded: Arc<AtomicBool>,
        observed: Arc<AtomicUsize>,
    }
    impl Drop for DropReceipt {
        fn drop(&mut self) {
            // Encode credit and guard state at last owner release.
            let credits = self.pool.0.reserved.load(Ordering::Acquire);
            let guarded = self.guarded.load(Ordering::Acquire);
            self.observed.store(1 + credits + if guarded { 100 } else { 0 }, Ordering::Release);
        }
    }
    struct MockGuard(Arc<AtomicBool>);
    impl Drop for MockGuard {
        fn drop(&mut self) { self.0.store(false, Ordering::Release); }
    }

    #[test]
    fn lexical_unwind_releases_guard_then_owner_then_credit() {
        let mut d = Domain::new(true, limits(), 1);
        let pool = d.pool();
        let guarded = Arc::new(AtomicBool::new(false));
        let observed = Arc::new(AtomicUsize::new(0));
        let owner = Arc::new(DropReceipt {
            pool: pool.clone(), guarded: guarded.clone(), observed: observed.clone()
        });
        let result = catch_unwind(AssertUnwindSafe(|| {
            let mut b = pool.begin(1); // before mock guard
            guarded.store(true, Ordering::Release);
            let _guard = MockGuard(guarded.clone());
            d.insert(&mut b, 100, 4, &owner, 0, 4).unwrap();
            drop(owner); // mirror still owns it
            d.remove(&mut b, 100, 4).unwrap();
            panic!("synthetic unwind after transfer");
        }));
        assert!(result.is_err());
        assert_eq!(observed.load(Ordering::Acquire), 2);
        assert_eq!(pool.0.reserved.load(Ordering::Acquire), 0);
    }
}
