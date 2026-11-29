// SPDX-License-Identifier: GPL-3.0-or-later
// Review-only suffix for composed backing_retirement.rs f6155319.
// Append only in a disposable prepared Windows test checkout after pin checks.
// No HLE, PHYSICAL, actual mapping effects, poison injection, or runtime callers.
// Run each ignored exact name in a fresh test process, with an external watchdog.
#[cfg(test)]
mod typed_witness_fixture {
    use super::*;
    use crate::watch::{title_memory_reading, title_memory_remapping};

    fn limits() -> MappingLimits {
        MappingLimits { views: 4, visits: 4, spans: 4, plans: 4 }
    }

    fn seed(obs: &MappingObserver<u8>, at: usize, owner: &Arc<u8>) {
        let mut batch = obs.begin_outer(1);
        {
            let writer = title_memory_remapping();
            obs.attempt(&writer, &mut batch).inserted(at, 4, owner, 0, 4);
        }
        assert!(obs.healthy.load(Ordering::Acquire));
        assert!(batch.0.normal.is_empty() && batch.0.emergency.is_none());
    }

    #[test]
    #[ignore = "isolated typed witness fixture; exact fresh process only"]
    fn typed_refusal_slot_and_normal_retirement() {
        assert!(MappingObserver::<u8>::startup(false, limits(), 1).is_none());
        let obs = MappingObserver::startup(true, limits(), 1).unwrap();
        let owner = Arc::new(7u8);
        seed(&obs, 100, &owner);
        let other = Arc::new(8u8);
        seed(&obs, 200, &other);
        assert_eq!((Arc::strong_count(&owner), Arc::strong_count(&other)), (2, 2));
        let mut old = None;
        let mut other_plan = None;
        let (resolved, occupied_rejected, still_current, other_resolved, other_current, counts_before, counts_after) = {
            let reader = title_memory_reading();
            let resolved = obs.resolve_into(&reader, 100, 4, &mut old);
            let rejected = !obs.resolve_into(&reader, 200, 4, &mut old);
            let current = old.as_ref().is_some_and(|p| obs.current(&reader, p));
            let counts_before = (Arc::strong_count(&owner), Arc::strong_count(&other));
            let other_resolved = obs.resolve_into(&reader, 200, 4, &mut other_plan);
            let other_current = other_plan.as_ref().is_some_and(|p| obs.current(&reader, p));
            let counts_after = (Arc::strong_count(&owner), Arc::strong_count(&other));
            (resolved, rejected, current, other_resolved, other_current, counts_before, counts_after)
        };
        assert!(resolved && occupied_rejected && still_current && other_resolved && other_current);
        assert_eq!(counts_before, (3, 2));
        assert_eq!(counts_after, (3, 3));
        assert_eq!(old.as_ref().unwrap().0.extent_at(0), Some((0, 4, 4)));
        drop(other_plan);
        assert_eq!((Arc::strong_count(&owner), Arc::strong_count(&other)), (3, 2));

        let mut batch = obs.begin_outer(1);
        {
            let writer = title_memory_remapping();
            obs.attempt(&writer, &mut batch).refused();
        }
        assert!(batch.0.normal.is_empty() && batch.0.emergency.is_none());
        let mut fresh = None;
        let (old_current, resolved, fresh_current) = {
            let reader = title_memory_reading();
            let old_current = obs.current(&reader, old.as_ref().unwrap());
            let resolved = obs.resolve_into(&reader, 100, 4, &mut fresh);
            let current = fresh.as_ref().is_some_and(|p| obs.current(&reader, p));
            (old_current, resolved, current)
        };
        assert!(!old_current && resolved && fresh_current);
        assert_eq!(Arc::strong_count(&owner), 4);

        let count_held = {
            let writer = title_memory_remapping();
            obs.attempt(&writer, &mut batch).removed(100, 4);
            Arc::strong_count(&owner)
        };
        assert_eq!(count_held, 4);
        assert_eq!(batch.0.normal.len(), 1);
        assert!(batch.0.emergency.is_none());
        let mut hole = None;
        let (current, resolved) = {
            let reader = title_memory_reading();
            (obs.current(&reader, fresh.as_ref().unwrap()),
             obs.resolve_into(&reader, 100, 4, &mut hole))
        };
        assert!(!current && !resolved && hole.is_none());
        drop(batch);
        assert_eq!(Arc::strong_count(&owner), 3);
        drop(old);
        drop(fresh);
        assert_eq!(Arc::strong_count(&owner), 1);
        assert_eq!(obs.pool.0.reserved.load(Ordering::Acquire), 0);
        let mut other_batch = obs.begin_outer(1);
        {
            let writer = title_memory_remapping();
            obs.attempt(&writer, &mut other_batch).removed(200, 4);
        }
        assert_eq!(other_batch.0.normal.len(), 1);
        assert_eq!(Arc::strong_count(&other), 2);
        drop(other_batch);
        assert_eq!(Arc::strong_count(&other), 1);
        assert_eq!(obs.pool.0.reserved.load(Ordering::Acquire), 0);
    }

    #[test]
    #[ignore = "isolated typed witness fixture; exact fresh process only"]
    fn typed_foreign_receiver_and_zero_credit_drain() {
        let a = MappingObserver::startup(true, limits(), 0).unwrap();
        let b = MappingObserver::startup(true, limits(), 2).unwrap();
        let oa = Arc::new(1u8);
        let ob = Arc::new(2u8);
        seed(&a, 100, &oa);
        seed(&b, 100, &ob);
        seed(&b, 200, &ob);
        let mut foreign = b.begin_outer(2);
        {
            let writer = title_memory_remapping();
            b.attempt(&writer, &mut foreign).removed(200, 4);
        }
        assert_eq!(foreign.0.normal.len(), 1);
        assert_eq!(foreign.0.credit.slots, 2);
        let mut ap = None;
        let mut bp = None;
        let (ar, br) = {
            let reader = title_memory_reading();
            (a.resolve_into(&reader, 100, 4, &mut ap),
             b.resolve_into(&reader, 100, 4, &mut bp))
        };
        assert!(ar && br);
        let (ac, bc) = (Arc::strong_count(&oa), Arc::strong_count(&ob));
        assert_eq!((ac, bc), (3, 4));
        assert_eq!(b.pool.0.reserved.load(Ordering::Acquire), 2);
        {
            let writer = title_memory_remapping();
            a.attempt(&writer, &mut foreign).refused();
        }
        assert!(!a.healthy.load(Ordering::Acquire));
        assert!(b.healthy.load(Ordering::Acquire));
        assert_eq!(foreign.0.normal.len(), 1);
        assert_eq!(foreign.0.credit.slots, 2);
        assert!(foreign.0.emergency.is_none());
        assert_eq!((Arc::strong_count(&oa), Arc::strong_count(&ob)), (ac, bc));
        assert_eq!(b.pool.0.reserved.load(Ordering::Acquire), 2);
        assert!(a.domain.lock().unwrap().mirror.state() == State::Complete);
        assert!(b.domain.lock().unwrap().mirror.state() == State::Complete);
        let mut rejected = None;
        let mut b_fresh = None;
        let (a_current, b_current, accepted, b_resolved, b_fresh_current) = {
            let reader = title_memory_reading();
            let a_current = a.current(&reader, ap.as_ref().unwrap());
            let b_current = b.current(&reader, bp.as_ref().unwrap());
            let accepted = a.resolve_into(&reader, 100, 4, &mut rejected);
            let b_resolved = b.resolve_into(&reader, 100, 4, &mut b_fresh);
            let b_fresh_current = b_fresh.as_ref().is_some_and(|p| b.current(&reader, p));
            (a_current, b_current, accepted, b_resolved, b_fresh_current)
        };
        assert!(!a_current && b_current && !accepted && rejected.is_none());
        assert!(b_resolved && b_fresh_current);
        assert_eq!(Arc::strong_count(&ob), bc + 1);
        drop(b_fresh);
        assert_eq!(Arc::strong_count(&ob), bc);
        let mut correct = a.begin_outer(1);
        assert_eq!(correct.0.credit.slots, 0);
        {
            let writer = title_memory_remapping();
            a.drain_revoked(&writer, &mut correct);
            a.drain_revoked(&writer, &mut correct);
        }
        assert_eq!(correct.0.emergency.as_ref().unwrap().len(), 1);
        assert!(a.domain.lock().unwrap().mirror.state() == State::Unknown);
        assert!(b.domain.lock().unwrap().mirror.state() == State::Complete);
        assert_eq!(b.pool.0.reserved.load(Ordering::Acquire), 2);
        assert_eq!(Arc::strong_count(&oa), ac);
        drop(correct);
        assert_eq!(Arc::strong_count(&oa), ac - 1);
        drop(ap);
        assert_eq!(Arc::strong_count(&oa), 1);
        drop(foreign);
        drop(bp);
        assert_eq!(b.pool.0.reserved.load(Ordering::Acquire), 0);
        assert_eq!(Arc::strong_count(&ob), 2); // owner and B's live view
        drop(b);
        assert_eq!(Arc::strong_count(&ob), 1);
    }

    #[test]
    #[ignore = "isolated typed witness fixture; exact fresh process only"]
    fn typed_incomplete_sentinel_and_explicit_revoke() {
        // No panic while holding the global writer. Exercise ordinary early
        // drop separately from future actual poison-recovery hook fixtures.
        for explicit in [false, true] {
            let obs = MappingObserver::startup(true, limits(), 0).unwrap();
            let owner = Arc::new(9u8);
            seed(&obs, 100, &owner);
            let mut retained = None;
            let resolved = {
                let reader = title_memory_reading();
                obs.resolve_into(&reader, 100, 4, &mut retained)
            };
            assert!(resolved);
            let mut batch = obs.begin_outer(1);
            if explicit { obs.revoke(); }
            let held_count = {
                let writer = title_memory_remapping();
                if explicit {
                    obs.drain_revoked(&writer, &mut batch);
                } else {
                    drop(obs.attempt(&writer, &mut batch));
                }
                Arc::strong_count(&owner)
            };
            assert_eq!(held_count, 3);
            assert!(!obs.healthy.load(Ordering::Acquire));
            assert_eq!(batch.0.credit.slots, 0);
            assert_eq!(batch.0.emergency.as_ref().unwrap().len(), 1);
            let mut rejected = None;
            let (current, accepted) = {
                let reader = title_memory_reading();
                (obs.current(&reader, retained.as_ref().unwrap()),
                 obs.resolve_into(&reader, 100, 4, &mut rejected))
            };
            assert!(!current && !accepted && rejected.is_none());
            drop(batch);
            assert_eq!(Arc::strong_count(&owner), 2);
            drop(retained);
            assert_eq!(Arc::strong_count(&owner), 1);
        }
    }
}
