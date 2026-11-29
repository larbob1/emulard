
// Disposable HLE integration fixture. Run exactly this ignored test in a
// fresh process; the observer's startup-only state cannot be reset.
#[cfg(test)]
mod enabled_backing_fixture {
    use super::*;
    use victory_gpu::{
        BackingObservationConfig, configure_backing_observation,
        fixture_backing_quiet_drain, fixture_backing_resolve,
        revoke_backing_observation,
    };

    #[test]
    #[ignore = "requires fresh process and disposable enabled-observer tree"]
    fn actual_hle_mapping_lifetime_and_quiet_drain() {
        assert!(configure_backing_observation(Some(BackingObservationConfig {
            views: 32, visits: 32, spans: 16, plans: 8,
            retirement_slots: 128,
        })));
        assert!(!configure_backing_observation(None));

        let reserve = |n: usize| XMemVirtualAlloc(
            std::ptr::null_mut(), n * PAGE, MEM_RESERVE | PAGES_64K, 0,
            PAGE_READWRITE,
        );
        let mut pages = [0usize; 3];
        let mut n = pages.len();
        assert_eq!(XMemAllocatePhysicalPages(0, &mut n, pages.as_mut_ptr()), 1);
        assert_eq!(n, 3);
        let weak = {
            let p = physical();
            Arc::downgrade(&p.pages.get(&pages[0]).unwrap().section)
        };
        let a = reserve(3);
        assert!(!a.is_null());
        assert!(fixture_backing_resolve(a as usize, PAGE).is_none());
        assert_eq!(XMemMapPhysicalPages(a, 3, pages.as_ptr()), a);
        let initial = fixture_backing_resolve(a as usize, 3 * PAGE).unwrap();
        assert!(initial.current());
        assert_eq!(initial.span_count(), 1);
        assert_eq!(initial.extent_at(0), Some((0, 3 * PAGE, 3 * PAGE)));
        assert!(!initial.repeated_bytes());
        let at = |i: usize| a.wrapping_byte_add(i * PAGE).cast::<u8>();
        // SAFETY: fixture-owned committed read-write views.
        unsafe { at(0).write(11); at(1).write(22); at(2).write(33); }

        let shifted = [pages[0], pages[0], pages[1]];
        assert_eq!(XMemMapPhysicalPages(a, 3, shifted.as_ptr()), a);
        assert!(!initial.current());
        let alias = fixture_backing_resolve(a as usize, 3 * PAGE).unwrap();
        assert!(alias.current());
        assert_eq!(alias.span_count(), 2);
        assert_eq!(alias.extent_at(0), Some((0, PAGE, 3 * PAGE)));
        assert_eq!(alias.extent_at(1), Some((0, 2 * PAGE, 3 * PAGE)));
        assert_eq!(alias.same_owner(0, 1), Some(true));
        assert!(alias.repeated_bytes());
        // SAFETY: the remap succeeded; all three fixture pages remain mapped.
        unsafe {
            assert_eq!([at(0).read(), at(1).read(), at(2).read()], [11, 11, 22]);
            at(1).write(44);
            assert_eq!(at(0).read(), 44);
        }

        // Removing physical page identifiers is not removal of mapped views.
        assert_eq!(XMemFreePhysicalPages(3, pages.as_ptr()), 1);
        {
            let p = physical();
            assert!(pages.iter().all(|id| !p.pages.contains_key(id)));
        }
        assert!(alias.current());
        assert!(weak.strong_count() > 0);
        assert_eq!(unsafe { at(0).read() }, 44);
        assert_eq!(XMemMapPhysicalPages(a, 3, std::ptr::null()), a);
        assert!(!alias.current());
        assert!(fixture_backing_resolve(a as usize, PAGE).is_none());
        assert!(weak.strong_count() > 0, "plans retain their section");
        drop(initial);
        drop(alias);
        assert_eq!(weak.strong_count(), 0, "all section owners released");

        // New allocation: revoke without another mapping operation, then
        // explicitly drain the emergency receiver in a quiet domain.
        let mut page = 0usize;
        let mut one = 1usize;
        assert_eq!(XMemAllocatePhysicalPages(0, &mut one, &mut page), 1);
        assert_eq!(one, 1);
        let weak = {
            let p = physical();
            Arc::downgrade(&p.pages.get(&page).unwrap().section)
        };
        let b = reserve(1);
        assert!(!b.is_null());
        assert_eq!(XMemMapPhysicalPages(b, 1, &page), b);
        let retained = fixture_backing_resolve(b as usize, PAGE).unwrap();
        assert_eq!(retained.extent_at(0), Some((0, PAGE, PAGE)));
        assert!(retained.current());
        assert_eq!(XMemFreePhysicalPages(1, &page), 1);
        let before = weak.strong_count();
        revoke_backing_observation();
        assert!(!retained.current());
        assert!(fixture_backing_resolve(b as usize, PAGE).is_none());
        assert_eq!(weak.strong_count(), before, "revoke alone is non-owning");
        assert_eq!(fixture_backing_quiet_drain(), 1);
        assert_eq!(weak.strong_count(), before - 1);
        assert_eq!(fixture_backing_quiet_drain(), 0, "sticky, one detach");
        assert!(!configure_backing_observation(None));
        assert_eq!(XMemMapPhysicalPages(b, 1, std::ptr::null()), b);
        assert!(weak.strong_count() > 0);
        drop(retained);
        assert_eq!(weak.strong_count(), 0);
        // The process owns both reservations and exits after this exact test.
        // No assertion about placeholder coalescing or arbitrary host cleanup.
        assert_eq!(fixture_backing_quiet_drain(), 0);
        println!("HLE_ENABLED_FIXTURE_ONLY alias=1 stale=1 lifetime=1 quiet_drain=1");
    }
}
