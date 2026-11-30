// Draft only: appended as a cfg(test) child of xasync by the reviewed preparer.
// Never execute in a shared process. No candidate repair or address reuse.
#[cfg(test)]
mod ai6_pending_worker_baseline {
    use super::*;
    use std::cell::RefCell;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::sync::{mpsc, Arc, Mutex};
    use std::thread::{self, JoinHandle};
    use std::time::{Duration, Instant};

    const LIMIT: Duration = Duration::from_secs(5);
    const CAP: usize = 64;
    const EXPECT_OK: usize = 1;
    const EXPECT_ERR: usize = 2;
    pub(super) const CLEANUP_ENTER: usize = 1;
    pub(super) const DROP_DONE: usize = 2;
    pub(super) const GET_RESULT: usize = 3;
    pub(super) const PUBLISH: usize = 4;
    pub(super) const SUBMIT_OK_MANUAL: usize = 5;
    pub(super) const SUBMIT_OK_OTHER: usize = 6;
    pub(super) const INLINE_FALLBACK: usize = 7;
    const CALLBACK_ENTER: usize = 8;
    const CALLBACK_EXIT: usize = 9;
    const WORK_ENTER: usize = 10;
    const WORK_RETURN: usize = 11;
    const ATTEMPT_OK: usize = 12;
    const ATTEMPT_ERR: usize = 13;
    const EXPECTED_SUPPRESSION: usize = 14;
    const UNEXPECTED_SUPPRESSION: usize = 15;
    const DISPATCH_TRUE: usize = 16;
    const DISPATCH_EMPTY: usize = 17;
    pub(super) const REGISTRY_REMOVED: usize = 18;
    pub(super) const CANCEL_PROVIDER: usize = 19;
    const WORKER_JOINED: usize = 20;
    const GATE_RELEASE_REQUEST: usize = 21;
    const GATE_RECEIVED: usize = 22;
    const FINAL_EMPTY: usize = 23;
    const LIVE_BEFORE_DISPATCH: usize = 24;
    const LIVE_EMPTY_BEFORE: usize = 25;
    const LIVE_EMPTY_AFTER: usize = 26;
    const LIVE_FINAL_BEFORE: usize = 27;
    const LIVE_FINAL_AFTER: usize = 28;

    // Non-owning identities only; the original queue handle remains open
    // throughout the fixture. Never print identities or acquire new refs.
    #[derive(Clone, Copy)]
    struct QueueIdentity { queue: usize, work: usize, completion: usize }
    impl QueueIdentity {
        fn from_owned_handle(q: *const Queue) -> Self {
            require(!q.is_null());
            // SAFETY: the harness owns this open handle from Create.
            let queue = unsafe { &*q };
            let id = Self { queue: q as usize,
                work: Arc::as_ptr(&queue.ports[WORK as usize]) as usize,
                completion: Arc::as_ptr(&queue.ports[COMPLETION as usize]) as usize };
            require(id.work != id.completion);
            id
        }
        fn matches(&self, queue: &Queue) -> bool {
            std::ptr::from_ref(queue) as usize == self.queue
                && Arc::as_ptr(&queue.ports[WORK as usize]) as usize == self.work
                && Arc::as_ptr(&queue.ports[COMPLETION as usize]) as usize == self.completion
                && self.work != self.completion
                && queue.ports[WORK as usize].mode == Mode::Manual
                && queue.ports[COMPLETION as usize].mode == Mode::Manual
                && !queue.terminated.load(Ordering::Acquire)
        }
        fn check(&self, q: *const Queue, empty: bool) {
            require(!q.is_null() && q as usize == self.queue);
            // SAFETY: only the original owned handle, not closed yet.
            let queue = unsafe { &*q };
            require(self.matches(queue));
            let no_monitors = { lock(&queue.monitors).is_empty() };
            require(no_monitors);
            // Only after confirmed producer retirement. No guard spans dispatch.
            if empty {
                let work_empty = { lock(&queue.ports[WORK as usize].tasks).is_empty() };
                let completion_empty = { lock(&queue.ports[COMPLETION as usize].tasks).is_empty() };
                require(work_empty && completion_empty);
            }
        }
    }

    // Reservation is not publication: zero is uncommitted. Readers only
    // sample after join or while the only worker is proven gated and the
    // harness has returned from synchronous cancel and manual dispatch.
    pub(super) struct Sidecar {
        expected: usize,
        expected_block: usize,
        queue_identity: QueueIdentity,
        next: AtomicUsize,
        slots: [AtomicUsize; CAP],
        overflow: AtomicBool,
        dropped: AtomicBool,
        worker: Mutex<Option<JoinHandle<()>>>,
    }
    impl Sidecar {
        fn new(expected: usize, expected_block: usize, queue_identity: QueueIdentity) -> Arc<Self> {
            Arc::new(Self {
                expected, expected_block, queue_identity, next: AtomicUsize::new(0),
                slots: std::array::from_fn(|_| AtomicUsize::new(0)),
                overflow: AtomicBool::new(false), dropped: AtomicBool::new(false),
                worker: Mutex::new(None),
            })
        }
        pub(super) fn event(&self, event: usize) {
            let slot = self.next.fetch_add(1, Ordering::Relaxed);
            if let Some(cell) = self.slots.get(slot) {
                cell.store(event, Ordering::Release);
            } else {
                self.overflow.store(true, Ordering::Release);
            }
        }
        pub(super) fn dropped(&self) {
            self.event(DROP_DONE);
            self.dropped.store(true, Ordering::Release);
        }
        pub(super) fn guard(&self, boundary: usize) -> bool {
            let dropped = self.dropped.load(Ordering::Acquire);
            if !dropped && self.expected == 0 {
                return false;
            }
            self.event(if boundary == EXPECT_OK { ATTEMPT_OK } else { ATTEMPT_ERR });
            self.event(if dropped && self.expected == boundary {
                EXPECTED_SUPPRESSION
            } else {
                UNEXPECTED_SUPPRESSION
            });
            true
        }
        pub(super) fn keep_worker(&self, worker: JoinHandle<()>) {
            let mut slot = self.worker.lock().unwrap_or_else(|_| fatal());
            require(slot.is_none());
            *slot = Some(worker);
        }
        fn join_worker(&self) {
            let Some(worker) = self.worker.lock().unwrap_or_else(|_| fatal()).take() else { fatal() };
            let until = Instant::now() + LIMIT;
            while !worker.is_finished() {
                if Instant::now() >= until { fatal(); }
                thread::yield_now();
            }
            if worker.join().is_err() { fatal(); }
        }
        fn journal(&self) -> Vec<usize> {
            let n = self.next.load(Ordering::Acquire);
            require(n <= CAP && !self.overflow.load(Ordering::Acquire));
            let events: Vec<_> = self.slots[..n].iter()
                .map(|s| s.load(Ordering::Acquire)).collect();
            require(events.iter().all(|e| *e != 0));
            events
        }
    }

    thread_local! { static ACTIVE: RefCell<Option<Arc<Sidecar>>> = const { RefCell::new(None) }; }
    pub(super) fn current() -> Option<Arc<Sidecar>> {
        ACTIVE.with(|a| a.borrow().clone())
    }
    pub(super) fn event(kind: usize) {
        if let Some(s) = current() { s.event(kind); }
    }
    pub(super) fn dropped() {
        if let Some(s) = current() { s.dropped(); }
    }
    // Actual successful submit target. Borrow TLS without Arc ref churn;
    // no extra mutex, diagnostics, or wait inside the runtime hook.
    pub(super) fn submitted(queue: &Queue) {
        ACTIVE.with(|a| {
            if let Some(s) = a.borrow().as_ref() {
                s.event(if s.queue_identity.matches(queue) { SUBMIT_OK_MANUAL } else { SUBMIT_OK_OTHER });
            }
        });
    }
    pub(super) struct Scope(Option<Arc<Sidecar>>);
    impl Scope {
        pub(super) fn enter(sidecar: Option<Arc<Sidecar>>) -> Self {
            Self(ACTIVE.with(|a| a.replace(sidecar)))
        }
    }
    impl Drop for Scope {
        fn drop(&mut self) { ACTIVE.with(|a| { a.replace(self.0.take()); }); }
    }
    // Future individually selected disposable-process fixture only. Fail
    // closed before unwinding any live block or callback context.
    #[track_caller]
    fn fatal() -> ! {
        // Best-effort diagnostics; never a runtime/title terminal policy.
        eprintln!("AI6_BASELINE_FAILURE at {}", std::panic::Location::caller());
        std::process::abort()
    }
    #[track_caller]
    fn require(ok: bool) { if !ok { fatal(); } }

    extern "system" fn completed(block: *mut AsyncBlock) {
        let Some(s) = current() else { fatal() };
        require(block as usize == s.expected_block);
        s.event(CALLBACK_ENTER);
        s.event(CALLBACK_EXIT);
    }
    static IDENTITY: u8 = 0;
    fn count(events: &[usize], kind: usize) -> usize {
        events.iter().filter(|&&e| e == kind).count()
    }
    fn once(events: &[usize], kind: usize) { require(count(events, kind) == 1); }
    fn before(events: &[usize], a: usize, b: usize) {
        let x = events.iter().position(|&e| e == a);
        let y = events.iter().position(|&e| e == b);
        require(matches!((x,y), (Some(x),Some(y)) if x < y));
    }

    fn run(expected: usize, result: Result<Vec<u8>, HRESULT>, wanted: HRESULT, payload: &[u8]) {
        // A panic cannot reclaim the live block: run_inner holds a raw Box
        // until confirmed join and final drain. An isolated-process runner
        // must enforce an external deadline, including synchronous APIs.
        if std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            run_inner(expected, result, wanted, payload)
        })).is_err() { fatal(); }
    }

    fn run_inner(expected: usize, result: Result<Vec<u8>, HRESULT>, wanted: HRESULT, payload: &[u8]) {
        let mut q = std::ptr::null();
        require(XTaskQueueCreate(0, 0, &mut q) == S_OK && !q.is_null());
        let ptr = Box::into_raw(Box::new(AsyncBlock {
            queue: q, context: std::ptr::null_mut(), callback: Some(completed), internal: [0;4],
        }));
        let queue_identity = QueueIdentity::from_owned_handle(q);
        queue_identity.check(q, false);
        let sidecar = Sidecar::new(expected, ptr as usize, queue_identity);
        let _scope = Scope::enter(Some(sidecar.clone()));
        let id = (&raw const IDENTITY).cast();
        let (entered_tx, entered_rx) = mpsc::sync_channel(1);
        let (go_tx, go_rx) = mpsc::sync_channel(1);
        require(pending_with(ptr, id, move || {
            event(WORK_ENTER);
            if entered_tx.send(()).is_err() || go_rx.recv_timeout(LIMIT).is_err() { fatal(); }
            event(GATE_RECEIVED);
            event(WORK_RETURN);
            result
        }) == S_OK);
        require(entered_rx.recv_timeout(LIMIT).is_ok());
        require(XAsyncGetStatus(ptr, false) == E_PENDING);
        if expected != 0 {
            XAsyncCancel(ptr);
            require(XAsyncGetStatus(ptr, false) == E_ABORT);
            require(sidecar.dropped.load(Ordering::Acquire));
            require(call(ptr).is_none());
            // Old abort callback must EXIT while the worker is still gated.
            queue_identity.check(q, false);
            event(LIVE_BEFORE_DISPATCH);
            require(XTaskQueueDispatch(q, COMPLETION, 0));
            event(DISPATCH_TRUE);
            let gated = sidecar.journal();
            for kind in [SUBMIT_OK_MANUAL, LIVE_BEFORE_DISPATCH, CALLBACK_ENTER, CALLBACK_EXIT, DISPATCH_TRUE] {
                once(&gated, kind);
            }
            require(count(&gated, WORK_RETURN) == 0 && count(&gated, GATE_RECEIVED) == 0);
            require(count(&gated, SUBMIT_OK_OTHER) == 0 && count(&gated, INLINE_FALLBACK) == 0);
        }
        event(GATE_RELEASE_REQUEST);
        require(go_tx.send(()).is_ok());
        sidecar.join_worker(); // actual thread retirement, not suppression
        event(WORKER_JOINED);
        require(XAsyncGetStatus(ptr, false) == wanted);
        if expected == 0 {
            queue_identity.check(q, false);
            event(LIVE_BEFORE_DISPATCH);
            require(XTaskQueueDispatch(q, COMPLETION, 0));
            event(DISPATCH_TRUE);
        }
        // No monitors, other dispatchers, shared ports, or outstanding
        // producers. Queue remains live and not terminated.
        queue_identity.check(q, true);
        event(LIVE_EMPTY_BEFORE);
        require(!XTaskQueueDispatch(q, COMPLETION, 0));
        event(DISPATCH_EMPTY);
        queue_identity.check(q, true);
        event(LIVE_EMPTY_AFTER);
        let mut size = usize::MAX;
        let mut used = usize::MAX - 1;
        let mut output = [0xa5u8; 16];
        require(XAsyncGetResultSize(ptr, &mut size) == wanted);
        if wanted < 0 {
            require(size == usize::MAX);
        } else {
            require(size == payload.len());
            if !payload.is_empty() {
                require(!sidecar.dropped.load(Ordering::Acquire));
            }
        }
        require(XAsyncGetResult(ptr, id, output.len(), output.as_mut_ptr().cast(), &mut used) == wanted);
        if wanted < 0 {
            require(used == usize::MAX - 1 && output == [0xa5;16]);
        } else {
            require(used == payload.len() && &output[..used] == payload);
            require(output[used..].iter().all(|&v| v == 0xa5));
        }
        require(call(ptr).is_none());
        // Distinct final observation after result retrieval/cleanup.
        queue_identity.check(q, true);
        event(LIVE_FINAL_BEFORE);
        require(!XTaskQueueDispatch(q, COMPLETION, 0));
        event(FINAL_EMPTY);
        queue_identity.check(q, true);
        event(LIVE_FINAL_AFTER);
        let events = sidecar.journal();
        for kind in [WORK_ENTER, GATE_RELEASE_REQUEST, GATE_RECEIVED, WORK_RETURN,
                     WORKER_JOINED, REGISTRY_REMOVED, CLEANUP_ENTER, DROP_DONE,
                     PUBLISH, SUBMIT_OK_MANUAL, CALLBACK_ENTER, CALLBACK_EXIT,
                     DISPATCH_TRUE, DISPATCH_EMPTY, FINAL_EMPTY, LIVE_BEFORE_DISPATCH,
                     LIVE_EMPTY_BEFORE, LIVE_EMPTY_AFTER, LIVE_FINAL_BEFORE, LIVE_FINAL_AFTER] {
            once(&events, kind);
        }
        for kind in [SUBMIT_OK_OTHER, INLINE_FALLBACK, UNEXPECTED_SUPPRESSION] {
            require(count(&events, kind) == 0);
        }
        before(&events, REGISTRY_REMOVED, CLEANUP_ENTER);
        before(&events, CLEANUP_ENTER, DROP_DONE);
        before(&events, WORK_ENTER, GATE_RELEASE_REQUEST);
        before(&events, GATE_RELEASE_REQUEST, GATE_RECEIVED);
        before(&events, GATE_RECEIVED, WORK_RETURN);
        before(&events, WORK_RETURN, WORKER_JOINED);
        before(&events, PUBLISH, SUBMIT_OK_MANUAL);
        before(&events, WORKER_JOINED, LIVE_EMPTY_BEFORE);
        before(&events, LIVE_EMPTY_BEFORE, DISPATCH_EMPTY);
        before(&events, DISPATCH_EMPTY, LIVE_EMPTY_AFTER);
        before(&events, LIVE_EMPTY_AFTER, LIVE_FINAL_BEFORE);
        before(&events, LIVE_FINAL_BEFORE, FINAL_EMPTY);
        before(&events, FINAL_EMPTY, LIVE_FINAL_AFTER);
        before(&events, DROP_DONE, LIVE_FINAL_BEFORE);
        before(&events, LIVE_BEFORE_DISPATCH, CALLBACK_ENTER);
        before(&events, SUBMIT_OK_MANUAL, LIVE_BEFORE_DISPATCH);
        if wanted < 0 || payload.is_empty() {
            before(&events, DROP_DONE, PUBLISH);
        }
        require(count(&events, CANCEL_PROVIDER) == if expected == 0 { 0 } else { 1 });
        before(&events, CALLBACK_ENTER, CALLBACK_EXIT);
        before(&events, SUBMIT_OK_MANUAL, CALLBACK_ENTER);
        before(&events, CALLBACK_EXIT, DISPATCH_TRUE);
        require(count(&events, GET_RESULT) == usize::from(wanted >= 0 && !payload.is_empty()));
        if expected != 0 {
            once(&events, EXPECTED_SUPPRESSION);
            let attempt = if expected == EXPECT_OK { ATTEMPT_OK } else { ATTEMPT_ERR };
            once(&events, attempt);
            require(count(&events, if expected == EXPECT_OK { ATTEMPT_ERR } else { ATTEMPT_OK }) == 0);
            before(&events, CANCEL_PROVIDER, REGISTRY_REMOVED);
            before(&events, DROP_DONE, WORK_RETURN);
            before(&events, CALLBACK_EXIT, GATE_RELEASE_REQUEST);
            before(&events, DISPATCH_TRUE, GATE_RELEASE_REQUEST);
            before(&events, WORK_RETURN, attempt);
            before(&events, attempt, EXPECTED_SUPPRESSION);
            before(&events, EXPECTED_SUPPRESSION, WORKER_JOINED);
        } else {
            for kind in [EXPECTED_SUPPRESSION, ATTEMPT_OK, ATTEMPT_ERR] {
                require(count(&events, kind) == 0);
            }
            before(&events, WORKER_JOINED, CALLBACK_ENTER);
            if !payload.is_empty() {
                before(&events, CALLBACK_EXIT, GET_RESULT);
                before(&events, GET_RESULT, REGISTRY_REMOVED);
            }
        }
        XTaskQueueCloseHandle(q);
        // No workers, registry entry or queued callback remains.
        // SAFETY: this is the original private Box; registry absent,
        // actual worker joined, callback dispatched and final drain empty.
        unsafe { drop(Box::from_raw(ptr)); }
        eprintln!("AI6_BASELINE_WITNESS expected={expected} status={wanted:#x} size={size} used={used} output={output:02x?} worker_joined=true journal={events:?}");
    }

    // Draft names only; intentionally ignored until separate authorization.
    #[test] #[ignore = "isolated AI6 baseline draft; not authorized to execute"]
    fn ai6_b_n1_bytes() { run(0, Ok(vec![1,2,3]), S_OK, &[1,2,3]); }
    #[test] #[ignore = "isolated AI6 baseline draft; not authorized to execute"]
    fn ai6_b_n2_error() { run(0, Err(E_INVALIDARG), E_INVALIDARG, &[]); }
    #[test] #[ignore = "isolated AI6 baseline draft; not authorized to execute"]
    fn ai6_b_n3_zero() { run(0, Ok(vec![]), S_OK, &[]); }
    #[test] #[ignore = "isolated AI6 baseline draft; not authorized to execute"]
    fn ai6_b_c1_cancel_ok() { run(EXPECT_OK, Ok(vec![1,2,3]), E_ABORT, &[]); }
    #[test] #[ignore = "isolated AI6 baseline draft; not authorized to execute"]
    fn ai6_b_c2_cancel_err() { run(EXPECT_ERR, Err(E_INVALIDARG), E_ABORT, &[]); }
}
