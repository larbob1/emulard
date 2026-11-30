"""Inert Q2 draft: read-only exact chosen-source diff emitter, never apply.
No runtime registration, compilation, execution, or activation authorized.
Historical pins do not establish fresh chosen-control provenance.
"""
import difflib
import hashlib
import pathlib
import sys

PRE_SHA256 = "9a89d6e7ae6278f7801a9b57787c343a0976fdd0693df537343fa7685ca8ccf5"
PRE_GIT = "af59e827f75e050e3be49722ab0a704c0ec6cbb6"
# Independently pin unchanged companion source from historical preparation.
COMPANIONS = {
    "fence.rs": ("b82033550223aa628bd75a700c22465f3a5ca389", "11bf22c74b64b8bf69fd0f042d797fa85ac5c4295ec94254d28d2895e8bda73f"),
    "object.rs": ("156c92ded4c0e72532223dbba2e18643838a062a", "925fd6819ebfdb71b0911f535b1c2f2b7b5af4f50d9489bc4fdeed3fa71d2949"),
    "capture.rs": ("cf43f4f3841bf48c0d2e511357b4a0063ded625a", "0ecb94c1c54e73585b00aad789598ea56b8b02b7d1e888ed7b47a426f244317e"),
}
ANCHORS = (
    ("pub(crate) fn release_held(all: bool) {\n    if !all && behind() {",
     "pub(crate) fn release_held(all: bool) {\n    #[cfg(test)]\n    ai2_q2_draft::record(ai2_q2_draft::E(\"request\", u64::from(all), 0, 0));\n    if !all && behind() {"),
    ("    release_held_now(all);\n}\n\n/// Whether a submission is only put",
     "    release_held_now(all);\n    #[cfg(test)]\n    ai2_q2_draft::record(ai2_q2_draft::E(\"return\", u64::from(all), 0, 0));\n}\n\n/// Whether a submission is only put"),
    ("fn release_held_now(all: bool) {\n    // One caller at a time",
     "fn release_held_now(all: bool) {\n    #[cfg(test)]\n    ai2_q2_draft::record(ai2_q2_draft::E(\"entry\", u64::from(all), 0, 0));\n    // One caller at a time"),
    ("        let queues = lock(&WAITING).clone();\n        let mut moved = false;",
     "        let queues = lock(&WAITING).clone();\n        #[cfg(test)]\n        ai2_q2_draft::pass(&queues);\n        let mut moved = false;"),
    ("                    Some(&Held::Wait(fence, value))\n                        if !all && crate::fence::completed(fence as This) < value =>\n                    {\n                        break;\n                    }",
     "                    Some(&Held::Wait(fence, value))\n                        if !all && crate::fence::completed(fence as This) < value =>\n                    {\n                        #[cfg(test)]\n                        ai2_q2_draft::record_for(q, Some(fence),\n                            ai2_q2_draft::E(\"blocked\", value, held.len() as u64, base as u64));\n                        break;\n                    }"),
    ("                    Held::Wait(..) | Held::Running => {}",
     "                    Held::Wait(_fence, _value) => {\n                        #[cfg(test)]\n                        ai2_q2_draft::record_for(q, Some(_fence),\n                            ai2_q2_draft::E(\"drained\", _value, held.len() as u64, base as u64));\n                    }\n                    Held::Running => {}"),
    ("            if held.is_empty() {\n                lock(&WAITING).retain(|&w| w != q);\n            }\n        }\n        if !moved {",
     "            if held.is_empty() {\n                #[cfg(not(test))]\n                lock(&WAITING).retain(|&w| w != q);\n                #[cfg(test)]\n                {\n                    let mut waiting = lock(&WAITING);\n                    let before = waiting.iter().filter(|&&w| w == q).count();\n                    waiting.retain(|&w| w != q);\n                    let after = waiting.iter().filter(|&&w| w == q).count();\n                    ai2_q2_draft::record_for(q, None,\n                        ai2_q2_draft::E(\"retain\", before as u64, after as u64, held.len() as u64));\n                }\n            }\n        }\n        if !moved {"),
    ("            let behind = !held.is_empty() || now < value;\n            if behind && waits() {\n                held.push(Held::Wait(fence as usize, value));\n            }\n            behind",
     "            #[cfg(test)]\n            let q2_before = held.len();\n            let behind = !held.is_empty() || now < value;\n            if behind && waits() {\n                held.push(Held::Wait(fence as usize, value));\n            }\n            #[cfg(test)]\n            ai2_q2_draft::record_for(this as usize, Some(fence as usize),\n                ai2_q2_draft::E(\"admission\", value, q2_before as u64, held.len() as u64));\n            behind"),
    ("                let mut waiting = lock(&WAITING);\n                if !waiting.contains(&(this as usize)) {\n                    waiting.push(this as usize);\n                }\n            }\n            // The fence may have got there meanwhile.",
     "                let mut waiting = lock(&WAITING);\n                #[cfg(test)]\n                let q2_before = waiting.iter().filter(|&&w| w == this as usize).count();\n                if !waiting.contains(&(this as usize)) {\n                    waiting.push(this as usize);\n                }\n                #[cfg(test)]\n                ai2_q2_draft::record_for(this as usize, None,\n                    ai2_q2_draft::E(\"register\", q2_before as u64,\n                        waiting.iter().filter(|&&w| w == this as usize).count() as u64, 0));\n            }\n            // The fence may have got there meanwhile."),
    ("    if lock(&WAITING).is_empty() {\n        return;\n    }\n    let _one = lock(&RELEASING);",
     "    if lock(&WAITING).is_empty() {\n        #[cfg(test)]\n        ai2_q2_draft::record(ai2_q2_draft::E(\"early_empty\", 0, 0, 0));\n        return;\n    }\n    let _one = lock(&RELEASING);"),
    ("        if behind && waits() {\n            {\n                let mut waiting = lock(&WAITING);",
     "        if behind && waits() {\n            // The held guard has ended; no WAITING guard acquired yet.\n            #[cfg(test)]\n            ai2_q2_draft::gate(this as usize, fence as usize, value);\n            {\n                let mut waiting = lock(&WAITING);"),
)
FIXTURE = r"""
#[cfg(all(test, windows))]
mod ai2_q2_draft {
    use super::*;
    use std::cell::{Cell, RefCell};
    use std::sync::mpsc::{self, Receiver, SyncSender};
    use std::time::Duration;

    // Fixed caller-local journal. An event is a complete Copy value; no
    // allocation, logging, callback, added lock or wait in the hooks.
    // Pointer identities are used only for private equality, never output.
    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub(super) struct E(pub &'static str, pub u64, pub u64, pub u64);
    const CAP: usize = 32;
    const EMPTY: E = E("unused", 0, 0, 0);
    #[derive(Clone, Copy)]
    struct Journal {
        queue: usize,
        fence: usize,
        events: [E; CAP],
        len: usize,
        overflow: bool,
    }
    thread_local! {
        static SLOT: Cell<Option<Journal>> = const { Cell::new(None) };
    }
    fn arm(queue: usize, fence: usize) {
        SLOT.with(|s| {
            assert!(s.get().is_none());
            s.set(Some(Journal {
                queue, fence, events: [EMPTY; CAP], len: 0, overflow: false,
            }));
        });
    }
    fn append(j: &mut Journal, event: E) {
        if j.len == CAP {
            j.overflow = true;
        } else {
            j.events[j.len] = event;
            j.len += 1;
        }
    }
    pub(super) fn record(event: E) {
        let _ = SLOT.try_with(|s| {
            if let Some(mut j) = s.get() {
                append(&mut j, event);
                s.set(Some(j));
            }
        });
    }
    pub(super) fn record_for(queue: usize, fence: Option<usize>, event: E) {
        let _ = SLOT.try_with(|s| {
            if let Some(mut j) = s.get() {
                let observed = if queue == j.queue && fence.is_none_or(|f| f == j.fence) {
                    event
                } else {
                    E("unexpected_identity", 0, 0, 0)
                };
                append(&mut j, observed);
                s.set(Some(j));
            }
        });
    }
    pub(super) fn pass(queues: &[usize]) {
        let _ = SLOT.try_with(|s| {
            if let Some(mut j) = s.get() {
                let members = queues.iter().filter(|&&p| p == j.queue).count();
                append(&mut j, E("pass", queues.len() as u64, members as u64, 0));
                s.set(Some(j));
            }
        });
    }


    // Only the producer thread arms this gate. No pointer is sent in the
    // acknowledgement. Both channels have capacity one and exactly one send.
    // All channel operations occur AFTER the held guard and BEFORE WAITING.
    struct Gate {
        ack: SyncSender<E>,
        resume: Receiver<()>,
    }
    const LIMIT: Duration = Duration::from_secs(5);
    thread_local! {
        static GATE: RefCell<Option<Gate>> = const { RefCell::new(None) };
    }
    pub(super) fn gate(q: usize, f: usize, value: u64) {
        let gate = GATE.try_with(|g| g.borrow_mut().take()).ok().flatten();
        let Some(gate) = gate else { return; };
        let j = SLOT.with(|s| s.get()).expect("armed producer");
        assert!(!j.overflow);
        assert_eq!((j.queue, j.fence), (q, f));
        assert_eq!(j.len, 1);
        let observed = j.events[0];
        assert_eq!(observed.0, "admission");
        assert_eq!(observed.1, value);
        assert_eq!(observed.3, observed.2 + 1);
        record(E("gate_ready", observed.1, observed.2, observed.3));
        gate.ack.try_send(observed).expect("one append acknowledgement");
        gate.resume.recv_timeout(LIMIT).expect("controller resume");
        record(E("gate_resumed", observed.1, observed.2, observed.3));
    }
    fn take() -> Journal {
        let j = SLOT.with(|s| s.replace(None)).expect("armed journal");
        assert!(!j.overflow);
        j
    }
    fn check(j: Journal, expected: &[E]) {
        assert_eq!(&j.events[..j.len], expected);
    }
    fn emit(case: &str, actor: &str, j: Journal) {
        for (i, e) in j.events[..j.len].iter().enumerate() {
            println!("AI2_Q2_EVENT case={} actor={} ordinal={} kind={} a={} b={} c={}",
                case, actor, i, e.0, e.1, e.2, e.3);
        }
    }
    // Caller is either the controller while the producer is gated, or the
    // controller after join. Separate guards, not a joint atomic snapshot.
    fn state(case: &str, stage: &str, q: This, f: This, hr: Option<HRESULT>,
        expected_fence: u64, expected_held: &[u64], expected_members: usize)
    {
        let mut values = [0u64; 2];
        let (len, valid) = {
            let held = lock(&queue(q).held);
            let mut valid = held.len() <= values.len();
            for (i, item) in held.iter().enumerate().take(values.len()) {
                match item {
                    Held::Wait(owner, v) if *owner == f as usize => values[i] = *v,
                    _ => valid = false,
                }
            }
            (held.len(), valid)
        };
        let (registry, members) = {
            let waiting = lock(&WAITING);
            (waiting.len(), waiting.iter().filter(|&&p| p == q as usize).count())
        };
        let completed = crate::fence::completed(f);
        assert!(valid);
        assert_eq!(&values[..len], expected_held);
        assert_eq!(completed, expected_fence);
        assert_eq!(registry, expected_members);
        assert_eq!(members, expected_members);
        if let Some(h) = hr { assert_eq!(h, S_OK); }
        let hr_text = hr.map(|h| h.to_string()).unwrap_or_else(|| "-".into());
        println!("AI2_Q2_STATE case={} stage={} hr={} fence={} held={:?} registry={} members={}",
            case, stage, hr_text, completed, &values[..len], registry, members);
    }

    const REQUEST: E = E("request", 0, 0, 0);
    const ENTRY: E = E("entry", 0, 0, 0);
    const PASS: E = E("pass", 1, 1, 0);
    const RETURN: E = E("return", 0, 0, 0);
    const EMPTY_PASS: E = E("pass", 0, 0, 0);
    const RETAIN: E = E("retain", 1, 0, 0);
    // Each case owns a real original fence reference and a private raw
    // queue Box. On failure (including timeout or panic in the extern
    // call), never reclaim while a producer may still hold the addresses.
    // Disposable process exit is the failure boundary, not a recovery path.
    fn run(case: &str, seed: bool, wanted: u64, signal_value: u64) {
        assert!(lock(&WAITING).is_empty());
        let mut f: This = std::ptr::null();
        let create_hr = crate::fence::create(std::ptr::null(), 0, 0,
            &crate::fence::FENCE_IIDS[0], &mut f);
        assert_eq!(create_hr, S_OK);
        assert!(!f.is_null());
        let raw = Box::into_raw(Box::new(Queue {
            object: Object::new(&FUNCTIONS), kind: 0,
            desc: QueueDesc { kind: 0, priority: 0, flags: 0, nodes: 1 },
            held: Default::default(),
        }));
        let q: This = raw.cast::<Object>();
        state(case, "created", q, f, Some(create_hr), 0, &[], 0);
        if seed {
            arm(q as usize, f as usize);
            let hr = wait(q, f, 1);
            let j = take();
            check(j, &[E("admission", 1, 0, 1), E("register", 0, 1, 0),
                REQUEST, ENTRY, PASS, E("blocked", 1, 1, 0), RETURN]);
            state(case, "seed_returned", q, f, Some(hr), 0, &[1], 1);
            emit(case, "seed", j);
        }

        let (ack_tx, ack_rx) = mpsc::sync_channel(1);
        let (resume_tx, resume_rx) = mpsc::sync_channel(1);
        let (done_tx, done_rx) = mpsc::sync_channel(1);
        // Integer identities cross threads only while controller owns both
        // allocations. No ownership is fabricated by converting pointers.
        let (qa, fa) = (q as usize, f as usize);
        let producer = std::thread::spawn(move || {
            arm(qa, fa);
            GATE.with(|g| {
                assert!(g.borrow().is_none());
                *g.borrow_mut() = Some(Gate { ack: ack_tx, resume: resume_rx });
            });
            let hr = wait(qa as This, fa as This, wanted);
            let j = take();
            assert!(GATE.with(|g| g.borrow().is_none()));
            done_tx.try_send((hr, j)).expect("one producer return receipt");
        });
        let observed = ack_rx.recv_timeout(LIMIT).expect("actual append ack");
        let before = u64::from(seed);
        assert_eq!(observed, E("admission", wanted, before, before + 1));
        println!("AI2_Q2_BARRIER case={} stage=append_ack value={} before={} after={}",
            case, observed.1, observed.2, observed.3);
        let appended: &[u64] = if seed { &[1, 2] } else { &[1] };
        state(case, "gated", q, f, None, 0, appended, usize::from(seed));

        // Signal on controller while producer is stopped. A successful
        // signal return and following samples precede the resume send.
        arm(qa, fa);
        let hr = crate::fence::signal(f, signal_value);
        let sig = take();
        let (mid, members): (&[u64], usize) = match case {
            "A" => {
                check(sig, &[REQUEST, ENTRY, E("early_empty", 0, 0, 0), RETURN]);
                (&[1], 0)
            }
            "B" => {
                check(sig, &[REQUEST, ENTRY, PASS, E("drained", 1, 1, 0),
                    E("drained", 2, 0, 0), RETAIN, EMPTY_PASS, RETURN]);
                (&[], 0)
            }
            "C" => {
                check(sig, &[REQUEST, ENTRY, PASS, E("drained", 1, 1, 0),
                    E("blocked", 2, 1, 0), PASS, E("blocked", 2, 1, 0), RETURN]);
                (&[2], 1)
            }
            _ => unreachable!(),
        };
        state(case, "signal_returned_gated", q, f, Some(hr), signal_value, mid, members);
        emit(case, "signal", sig);
        resume_tx.try_send(()).expect("one resume");
        println!("AI2_Q2_BARRIER case={} stage=resume_sent", case);
        let (hr, prod) = done_rx.recv_timeout(LIMIT).expect("producer return");
        producer.join().expect("producer joined");
        println!("AI2_Q2_BARRIER case={} stage=producer_joined", case);

        // Check actual producer-local journal after join, not timestamps.
        let mut expected = vec![observed,
            E("gate_ready", wanted, before, before + 1),
            E("gate_resumed", wanted, before, before + 1),
            E("register", members as u64, 1, 0), REQUEST, ENTRY, PASS];
        match case {
            "A" => expected.extend([E("drained", 1, 0, 0), RETAIN, EMPTY_PASS, RETURN]),
            "B" => expected.extend([RETAIN, RETURN]),
            "C" => expected.extend([E("blocked", 2, 1, 0), RETURN]),
            _ => unreachable!(),
        }
        check(prod, &expected);
        let final_held: &[u64] = if case == "C" { &[2] } else { &[] };
        state(case, "producer_returned_joined", q, f, Some(hr), signal_value,
            final_held, usize::from(case == "C"));
        emit(case, "producer", prod);
        if case == "C" {
            arm(qa, fa);
            let hr = crate::fence::signal(f, 2);
            let j = take();
            check(j, &[REQUEST, ENTRY, PASS, E("drained", 2, 0, 0),
                RETAIN, EMPTY_PASS, RETURN]);
            state(case, "final_signal_returned", q, f, Some(hr), 2, &[], 0);
            emit(case, "final_signal", j);
        }
        assert!(lock(&queue(q).held).is_empty());
        assert!(lock(&WAITING).is_empty());
        let release = crate::object::slot::<extern "system" fn(This) -> u32>(f, 0x10);
        let refs = release(f);
        assert_eq!(refs, 0);
        unsafe { drop(Box::from_raw(raw)); }
        println!("AI2_Q2_END case={} fence_release_refs={} raw_box_drop_complete=1", case, refs);
    }

    // This ignored test is only for a fresh exclusive disposable process
    // with an external watchdog, no other host/scanner/producer or tracing.
    // The channel deadline does not bound a stuck synchronous signal/join.
    #[test]
    #[ignore = "AI2 Q2 review draft: separate native authorization and watchdog required"]
    fn q2_wait_registration_handoff() {
        assert!(!cfg!(feature = "diagnostics"));
        assert!(!std::env::vars_os().any(|(k, _)| {
            let k = k.to_string_lossy().to_ascii_uppercase();
            k.starts_with("VICTORY_")
        }));
        assert!(waits());
        assert!(!behind());
        println!("AI2_Q2_START waits={} behind={}", u8::from(waits()), u8::from(behind()));
        run("A", false, 1, 1);
        run("B", true, 2, 2);
        run("C", true, 2, 1);
    }
}
"""

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def verify(data, git, sha):
    if git_blob(data) != git or hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("exact chosen prepared source pin mismatch")

def proposed_bytes(source):
    verify(source, PRE_GIT, PRE_SHA256)
    if not source.endswith(b"\n") or b"\r" in source:
        raise ValueError("unexpected line endings")
    text = source.decode("utf-8", errors="strict")
    if "mod ai2_q2_draft" in text:
        raise ValueError("fixture already present")
    for old, new in ANCHORS:
        if text.count(old) != 1:
            raise ValueError("ambiguous or missing forward anchor")
        text = text.replace(old, new, 1)
    candidate = text + FIXTURE
    if (candidate.count("mod ai2_q2_draft") != 1
            or FIXTURE.count("#[test]") != 1
            or FIXTURE.count("#[ignore =") != 1
            or FIXTURE.count("fn q2_wait_registration_handoff()") != 1):
        raise ValueError("unexpected ignored roster")
    reverse = text
    for old, new in reversed(ANCHORS):
        if reverse.count(new) != 1:
            raise ValueError("ambiguous inverse anchor")
        reverse = reverse.replace(new, old, 1)
    if reverse.encode("utf-8") != source:
        raise ValueError("nonreversible proposal")
    return candidate.encode("utf-8")

def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: queue_q2_fixture_preparer.py CHOSEN_PREPARED_QUEUE_RS")
    path = pathlib.Path(argv[1])
    for name, (git, sha) in COMPANIONS.items():
        verify(path.with_name(name).read_bytes(), git, sha)
    source = path.read_bytes()
    candidate = proposed_bytes(source)
    print("pre_sha256=" + PRE_SHA256, file=sys.stderr)
    print("post_sha256=" + hashlib.sha256(candidate).hexdigest(), file=sys.stderr)
    print("post_git_blob=" + git_blob(candidate), file=sys.stderr)
    print("expected_ignored_test_count=1", file=sys.stderr)
    sys.stdout.writelines(difflib.unified_diff(
        source.decode("utf-8").splitlines(keepends=True),
        candidate.decode("utf-8").splitlines(keepends=True),
        fromfile="a/crates/victory-gpu/src/queue.rs",
        tofile="b/crates/victory-gpu/src/queue.rs",
    ))

if __name__ == "__main__":
    main(sys.argv)
