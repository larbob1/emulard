    // SPDX-License-Identifier: GPL-3.0-or-later
    // C0–C3: disposable scheduler-only reference. No worker, I/O, or
    // public-admission/wait/allocator/close-path coverage.
    fn correction_array(l: &mut Lanes, markers: u32) -> Array {
        let array = status_array(markers).cast::<Instance<StatusArray>>();
        assert!(!array.is_null());
        assert_eq!(unsafe { &*array }.refs.load(Ordering::Acquire), 1);
        let lane = l.lanes.get_mut(&0).unwrap();
        assert!(lane.reference_publications.is_none());
        // Transfer the factory's original reference to the observer. The
        // returned pointer is a borrowed handle used only until terminal.
        lane.reference_publications = Some(ReferenceObserver {
            array: Some(array),
            events: Vec::with_capacity(markers as usize),
        });
        array
    }

    fn correction_marker(l: &mut Lanes, array: Array, index: u32) {
        let status = Status { array, index };
        add_ref_instance(array);
        status.entry().store(E_PENDING, Ordering::Release);
        l.lanes.get_mut(&0).unwrap().reference_admit(Command::Status(status));
    }

    fn correction_snapshot(
        l: &Lanes, array: Array, case: u32, phase: u32,
        held: &[u8], reads: &[(u64, u64)], running: &[u64],
        markers: &[(u64, u32)], staged: u64, refs: u32,
        values: &[HRESULT], publications: &[(u32, HRESULT, u32, u32)],
    ) {
        let lane = &l.lanes[&0];
        assert_eq!(l.lanes.len(), 1);
        assert!(!lane.closed);
        assert!(lane.unsubmitted.is_empty());
        let held_actual: Vec<u8> = lane.held.iter().map(|c| match &c.command {
            Command::Read(r) => {
                assert_eq!(r.options, PAGE_DESTINATION);
                assert_eq!((r.source_size, r.destination_size), (16, 16));
                0
            }
            Command::Status(s) => { assert_eq!(s.array, array); assert_eq!(s.index, 0); 1 }
        }).collect();
        let reads_actual: Vec<_> = lane.reads.iter().map(|(seq, r, _)| {
            assert_eq!((r.source_size, r.destination_size), (16, 16));
            (*seq, r.options)
        }).collect();
        let running_actual: Vec<_> = lane.running.keys().copied().collect();
        let markers_actual: Vec<_> = lane.statuses.iter().map(|(seq, s, _)| {
            assert_eq!(s.array, array);
            (*seq, s.index)
        }).collect();
        assert_eq!(held_actual.as_slice(), held);
        assert_eq!(reads_actual.as_slice(), reads);
        assert_eq!(running_actual.as_slice(), running);
        assert_eq!(markers_actual.as_slice(), markers);
        assert_eq!(l.staged, staged);
        assert_eq!(unsafe { &*array }.refs.load(Ordering::Acquire), refs);
        let actual: Vec<_> = (0..values.len()).map(|i| result(array.cast(), i as u32)).collect();
        assert_eq!(actual.as_slice(), values);
        let observer = lane.reference_publications.as_ref().unwrap();
        assert_eq!(observer.array, Some(array));
        assert_eq!(observer.events.as_slice(), publications);
        let live_reads = lane.reference_reads.iter().filter(|r| r.is_some()).count();
        let live_intervals = lane.reference_intervals.iter().filter(|i| i.is_some()).count();
        assert_eq!(live_reads, lane.reference_order.len());
        assert_eq!(live_intervals, lane.reference_interval_order.len());
        assert_eq!(live_reads + live_intervals, lane.entries() + 1);
        assert!(live_reads < lane.capacity.max(2));
        assert!(live_intervals <= lane.capacity.max(2));
        eprintln!("storage_correction_phase case={} phase={} held={:?} reads={:?} running={:?} markers={:?} staged={} refs={} values={:?} publications={:?} live_reads={} live_intervals={}",
            case, phase, held_actual, reads_actual, running_actual, markers_actual,
            staged, refs, actual, publications, live_reads, live_intervals);
    }

    fn correction_terminal(l: &mut Lanes, array: Array, case: u32, phases: u32) {
        let lane = &l.lanes[&0];
        assert_eq!(lane.entries(), 0);
        assert!(lane.reference_order.is_empty());
        assert!(lane.reference_reads.iter().all(Option::is_none));
        assert_eq!(lane.reference_interval_order.len(), 1);
        let tail = lane.reference_intervals[*lane.reference_interval_order.back().unwrap()].unwrap();
        assert!(!tail.submitted && tail.failure.is_none());
        assert_eq!(l.staged, 0);
        assert_eq!(unsafe { &*array }.refs.load(Ordering::Acquire), 1);
        // Disable the observer before releasing its original external ref.
        let mut observer = l.lanes.get_mut(&0).unwrap().reference_publications.take().unwrap();
        assert_eq!(observer.array, Some(array));
        l.lanes.remove(&0).unwrap();
        let released = release(observer.array.take().unwrap());
        assert_eq!(released, 0);
        eprintln!("storage_correction_terminal case={} phases={} lanes={} staged={} released={}",
            case, phases, l.lanes.len(), l.staged, released);
    }

    fn correction_order(case: u32) {
        assert!(case <= 2);
        let cross = case == 2;
        let mut l = lanes(STAGING);
        l.lanes.insert(0, Lane::new(0, 6));
        let array = correction_array(&mut l, if cross { 2 } else { 1 });
        read(&mut l, 0, PAGE_DESTINATION, 16);
        if cross { correction_marker(&mut l, array, 0); }
        read(&mut l, 0, 0, 16);
        if !cross { correction_marker(&mut l, array, 0); }
        assert_eq!(l.lanes[&0].unsubmitted.len(), 3);
        l.submit_as(0, false);
        // In C2 phases 1 and 2 only M0 has been admitted. M1 is not
        // observed or asserted pending until its separate admission.
        correction_snapshot(&l, array, case, 1, &[0,1], &[(0,0)], &[], &[], 0, 2, &[E_PENDING], &[]);
        let ordinary = l.start().unwrap();
        assert_eq!((ordinary.lane, ordinary.seq, ordinary.request.options, ordinary.staging), (0,0,0,0));
        correction_snapshot(&l, array, case, 2, &[0,1], &[], &[0], &[], 0, 2, &[E_PENDING], &[]);
        assert!(l.start().is_none());
        let ordinary_result = if case == 0 { Ok(()) } else { Err(END_OF_FILE) };
        let page_result = if case == 1 { Err(INVALID_DATA) } else { Ok(()) };
        let mut ordinary = Some(ordinary);
        if !cross {
            l.finish(ordinary.take().unwrap(), ordinary_result);
            correction_snapshot(&l, array, case, 3, &[0,1], &[], &[], &[], 0, 2, &[E_PENDING], &[]);
            let lane = &l.lanes[&0];
            let slot = *lane.reference_interval_order.front().unwrap();
            assert_eq!(lane.reference_intervals[slot].unwrap().failure,
                if case == 1 { Some((END_OF_FILE, 1)) } else { None });
        } else {
            correction_marker(&mut l, array, 1);
            assert_eq!(l.lanes[&0].unsubmitted.len(), 1);
        }
        l.submit(0);
        let two = [(2,0),(3,1)];
        let one = [(2,0)];
        let markers: &[(u64,u32)] = if cross { &two } else { &one };
        let pending: &[HRESULT] = if cross { &[E_PENDING,E_PENDING] } else { &[E_PENDING] };
        let refs = if cross { 3 } else { 2 };
        correction_snapshot(&l, array, case, if cross { 3 } else { 4 }, &[], &[(1,PAGE_DESTINATION)],
            if cross { &[0] } else { &[] }, markers, 0, refs, pending, &[]);
        let page = l.start().unwrap();
        assert_eq!((page.lane, page.seq, page.request.options, page.staging), (0,1,PAGE_DESTINATION,16));
        correction_snapshot(&l, array, case, if cross { 4 } else { 5 }, &[], &[],
            if cross { &[0,1] } else { &[1] }, markers, 16, refs, pending, &[]);
        l.finish(page, page_result);
        if cross {
            correction_snapshot(&l, array, case, 5, &[], &[], &[0], &[(3,1)],
                0, 2, &[S_OK,E_PENDING], &[(0,S_OK,3,2)]);
            l.finish(ordinary.take().unwrap(), ordinary_result);
            correction_snapshot(&l, array, case, 6, &[], &[], &[], &[],
                0, 1, &[S_OK,END_OF_FILE], &[(0,S_OK,3,2),(1,END_OF_FILE,2,1)]);
        } else {
            let hr = if case == 1 { INVALID_DATA } else { S_OK };
            correction_snapshot(&l, array, case, 6, &[], &[], &[], &[],
                0, 1, &[hr], &[(0,hr,2,1)]);
        }
        assert!(ordinary.is_none());
        assert_eq!(l.next_seq, if cross { 4 } else { 3 });
        assert!(!l.starved);
        assert_eq!(l.refused, 0);
        correction_terminal(&mut l, array, case, 6);
    }

    #[test]
    #[ignore = "isolated corrected scheduler positive control"]
    fn storage_status_correction_c0() { correction_order(0); }

    #[test]
    #[ignore = "isolated corrected first-error ordering"]
    fn storage_status_correction_c1() { correction_order(1); }

    #[test]
    #[ignore = "isolated corrected cross-marker intermediate publication"]
    fn storage_status_correction_c2() { correction_order(2); }

    #[test]
    #[ignore = "isolated corrected open-tail and empty-marker controls"]
    fn storage_status_correction_c3() {
        let mut l = lanes(STAGING);
        l.lanes.insert(0, Lane::new(0, 8));
        let array = correction_array(&mut l, 5);
        read(&mut l, 0, 0, 16);
        l.submit(0);
        let early = l.start().unwrap();
        assert_eq!(early.seq, 0);
        l.finish(early, Err(INVALID_DATA));
        let slot = *l.lanes[&0].reference_interval_order.front().unwrap();
        assert_eq!(l.lanes[&0].reference_intervals[slot].unwrap().failure, Some((INVALID_DATA,0)));
        for index in 0..3 { correction_marker(&mut l, array, index); }
        read(&mut l, 0, 0, 16);
        correction_marker(&mut l, array, 3);
        assert_eq!(l.lanes[&0].unsubmitted.len(), 5);
        assert_eq!(unsafe { &*array }.refs.load(Ordering::Acquire), 5);
        for index in 0..4 { assert_eq!(result(array.cast(), index), E_PENDING); }
        assert!(l.lanes[&0].reference_publications.as_ref().unwrap().events.is_empty());
        // A flush without marker promotion must not consume the open-tail error.
        l.lanes.get_mut(&0).unwrap().flush();
        let lane = &l.lanes[&0];
        let first = *lane.reference_interval_order.front().unwrap();
        let interval = lane.reference_intervals[first].unwrap();
        let values: Vec<_> = (0..4).map(|index| result(array.cast(), index)).collect();
        let refs = unsafe { &*array }.refs.load(Ordering::Acquire);
        let observer = lane.reference_publications.as_ref().unwrap();
        assert_eq!(observer.array, Some(array));
        assert_eq!(values, vec![E_PENDING; 4]);
        assert_eq!(refs, 5);
        assert_eq!(lane.unsubmitted.len(), 5);
        assert!(lane.held.is_empty() && lane.reads.is_empty() && lane.running.is_empty());
        assert!(lane.statuses.is_empty());
        assert!(!interval.submitted);
        assert_eq!(interval.failure, Some((INVALID_DATA, 0)));
        assert!(observer.events.is_empty());
        eprintln!("storage_correction_phase case=3 phase=1 unsubmitted={} refs={} values={:?} markers={} submitted={} failure={:?} publications={:?}",
            lane.unsubmitted.len(), refs, values, lane.statuses.len(),
            interval.submitted, interval.failure, observer.events);
        l.submit(0);
        let published = [(0,INVALID_DATA,5,4),(1,S_OK,4,3),(2,S_OK,3,2)];
        correction_snapshot(&l, array, 3, 2, &[], &[(4,0)], &[], &[(5,3)], 0, 2,
            &[INVALID_DATA,S_OK,S_OK,E_PENDING], &published);
        let later = l.start().unwrap();
        assert_eq!(later.seq, 4);
        correction_snapshot(&l, array, 3, 3, &[], &[], &[4], &[(5,3)], 0, 2,
            &[INVALID_DATA,S_OK,S_OK,E_PENDING], &published);
        l.finish(later, Err(END_OF_FILE));
        correction_snapshot(&l, array, 3, 4, &[], &[], &[], &[], 0, 1,
            &[INVALID_DATA,S_OK,S_OK,END_OF_FILE],
            &[(0,INVALID_DATA,5,4),(1,S_OK,4,3),(2,S_OK,3,2),(3,END_OF_FILE,2,1)]);
        assert_eq!(l.next_seq, 6);

        // Additional C3 control: later failure, then earlier success. The
        // earlier successful retirement must decrement the frontier, not
        // replace the retained failure. Reuse the empty open tail.
        read(&mut l, 0, 0, 16);
        read(&mut l, 0, 0, 16);
        correction_marker(&mut l, array, 4);
        l.submit(0);
        let first = l.start().unwrap();
        let second = l.start().unwrap();
        assert_eq!((first.seq, second.seq), (6, 7));
        let prior = [(0,INVALID_DATA,5,4),(1,S_OK,4,3),(2,S_OK,3,2),(3,END_OF_FILE,2,1)];
        let pending = [INVALID_DATA,S_OK,S_OK,END_OF_FILE,E_PENDING];
        correction_snapshot(&l, array, 3, 5, &[], &[], &[6,7], &[(8,4)], 0, 2, &pending, &prior);
        l.finish(second, Err(END_OF_FILE));
        let lane = &l.lanes[&0];
        let front = *lane.reference_interval_order.front().unwrap();
        assert_eq!(lane.reference_intervals[front].unwrap().failure, Some((END_OF_FILE,1)));
        correction_snapshot(&l, array, 3, 6, &[], &[], &[6], &[(8,4)], 0, 2, &pending, &prior);
        // The real reference flush requires frontier==0 before publication.
        l.finish(first, Ok(()));
        correction_snapshot(&l, array, 3, 7, &[], &[], &[], &[], 0, 1,
            &[INVALID_DATA,S_OK,S_OK,END_OF_FILE,END_OF_FILE],
            &[(0,INVALID_DATA,5,4),(1,S_OK,4,3),(2,S_OK,3,2),(3,END_OF_FILE,2,1),(4,END_OF_FILE,2,1)]);
        assert_eq!(l.next_seq, 9);
        correction_terminal(&mut l, array, 3, 7);
    }
