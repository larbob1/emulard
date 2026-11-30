"""Inert Q1 draft: read-only exact chosen-source diff emitter, never apply.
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
     "pub(crate) fn release_held(all: bool) {\n    #[cfg(test)]\n    ai2_q1_draft::record(ai2_q1_draft::E(\"request\", u64::from(all), 0, 0));\n    if !all && behind() {"),
    ("    release_held_now(all);\n}\n\n/// Whether a submission is only put",
     "    release_held_now(all);\n    #[cfg(test)]\n    ai2_q1_draft::record(ai2_q1_draft::E(\"return\", u64::from(all), 0, 0));\n}\n\n/// Whether a submission is only put"),
    ("fn release_held_now(all: bool) {\n    // One caller at a time",
     "fn release_held_now(all: bool) {\n    #[cfg(test)]\n    ai2_q1_draft::record(ai2_q1_draft::E(\"entry\", u64::from(all), 0, 0));\n    // One caller at a time"),
    ("        let queues = lock(&WAITING).clone();\n        let mut moved = false;",
     "        let queues = lock(&WAITING).clone();\n        #[cfg(test)]\n        ai2_q1_draft::pass(&queues);\n        let mut moved = false;"),
    ("                    Some(&Held::Wait(fence, value))\n                        if !all && crate::fence::completed(fence as This) < value =>\n                    {\n                        break;\n                    }",
     "                    Some(&Held::Wait(fence, value))\n                        if !all && crate::fence::completed(fence as This) < value =>\n                    {\n                        #[cfg(test)]\n                        ai2_q1_draft::record_for(q, Some(fence),\n                            ai2_q1_draft::E(\"blocked\", value, held.len() as u64, base as u64));\n                        break;\n                    }"),
    ("                    Held::Wait(..) | Held::Running => {}",
     "                    Held::Wait(_fence, _value) => {\n                        #[cfg(test)]\n                        ai2_q1_draft::record_for(q, Some(_fence),\n                            ai2_q1_draft::E(\"drained\", _value, held.len() as u64, base as u64));\n                    }\n                    Held::Running => {}"),
    ("            if held.is_empty() {\n                lock(&WAITING).retain(|&w| w != q);\n            }\n        }\n        if !moved {",
     "            if held.is_empty() {\n                #[cfg(not(test))]\n                lock(&WAITING).retain(|&w| w != q);\n                #[cfg(test)]\n                {\n                    let mut waiting = lock(&WAITING);\n                    let before = waiting.iter().filter(|&&w| w == q).count();\n                    waiting.retain(|&w| w != q);\n                    let after = waiting.iter().filter(|&&w| w == q).count();\n                    ai2_q1_draft::record_for(q, None,\n                        ai2_q1_draft::E(\"retain\", before as u64, after as u64, held.len() as u64));\n                }\n            }\n        }\n        if !moved {"),
    ("            let behind = !held.is_empty() || now < value;\n            if behind && waits() {\n                held.push(Held::Wait(fence as usize, value));\n            }\n            behind",
     "            #[cfg(test)]\n            let q1_before = held.len();\n            let behind = !held.is_empty() || now < value;\n            if behind && waits() {\n                held.push(Held::Wait(fence as usize, value));\n            }\n            #[cfg(test)]\n            ai2_q1_draft::record_for(this as usize, Some(fence as usize),\n                ai2_q1_draft::E(\"admission\", value, q1_before as u64, held.len() as u64));\n            behind"),
    ("                let mut waiting = lock(&WAITING);\n                if !waiting.contains(&(this as usize)) {\n                    waiting.push(this as usize);\n                }\n            }\n            // The fence may have got there meanwhile.",
     "                let mut waiting = lock(&WAITING);\n                #[cfg(test)]\n                let q1_before = waiting.iter().filter(|&&w| w == this as usize).count();\n                if !waiting.contains(&(this as usize)) {\n                    waiting.push(this as usize);\n                }\n                #[cfg(test)]\n                ai2_q1_draft::record_for(this as usize, None,\n                    ai2_q1_draft::E(\"register\", q1_before as u64,\n                        waiting.iter().filter(|&&w| w == this as usize).count() as u64, 0));\n            }\n            // The fence may have got there meanwhile."),
)
FIXTURE = r"""
#[cfg(all(test, windows))]
mod ai2_q1_draft {
    use super::*;
    use std::cell::Cell;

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

    // Phase states are independently sampled after the public operation
    // returns, under their respective existing guards, not atomically.
    // The array stays bounded and no formatting happens under a guard.
    fn finish(phase: &str, q: This, f: This, hr: HRESULT, expected_fence: u64,
        expected_held: &[u64], expected_members: usize, expected: &[E])
    {
        let j = SLOT.with(|s| s.replace(None)).expect("armed journal");
        assert!(!j.overflow);
        assert_eq!(&j.events[..j.len], expected);
        assert_eq!(hr, S_OK);
        let mut values = [0u64; 3];
        let (len, all_waits) = {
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
        assert!(all_waits);
        assert_eq!(&values[..len], expected_held);
        assert_eq!(registry, expected_members);
        assert_eq!(members, expected_members);
        assert_eq!(completed, expected_fence);
        println!("AI2_Q1 phase={} hr={} fence={} held={:?} registry={} members={} events={}",
            phase, hr, completed, &values[..len], registry, members, j.len);
        for (i, e) in j.events[..j.len].iter().enumerate() {
            println!("AI2_Q1_EVENT phase={} ordinal={} kind={} a={} b={} c={}",
                phase, i, e.0, e.1, e.2, e.3);
        }
    }

    // Exact ignored test in a fresh disposable process only. No other
    // tests, host, scanner, workers, title or unrelated tracing. Do not
    // force flags or mutate environment; the future launcher must prove
    // freshness and non-diagnostics profile independently.
    #[test]
    #[ignore = "AI2 Q1 review draft: fresh isolated process and separate approval required"]
    fn q1_wait_only_fifo() {
        assert!(!cfg!(feature = "diagnostics"));
        assert!(std::env::var_os("VICTORY_QUEUE_WAIT").is_none());
        assert!(std::env::var_os("VICTORY_ASYNC_SUBMIT").is_none());
        assert!(!std::env::vars_os().any(|(k, _)| k.to_string_lossy().starts_with("VICTORY_CAPTURE")));
        assert!(waits());
        assert!(!behind());
        assert!(lock(&WAITING).is_empty());

        let mut f: This = std::ptr::null();
        let create_hr = crate::fence::create(std::ptr::null(), 0, 0,
            &crate::fence::FENCE_IIDS[0], &mut f);
        assert_eq!(create_hr, S_OK);
        assert!(!f.is_null());
        assert_eq!(crate::fence::completed(f), 0);
        // Original owned fence ref stays live through every Wait entry
        // and all scan returns. Panic intentionally retains both owners
        // until disposable process exit; no destructor on failure path.
        let raw = Box::into_raw(Box::new(Queue {
            object: Object::new(&FUNCTIONS),
            kind: 0,
            desc: QueueDesc { kind: 0, priority: 0, flags: 0, nodes: 1 },
            held: Default::default(),
        }));
        let q: This = raw.cast::<Object>();
        println!("AI2_Q1_START create_hr={} initial_fence={} waits={} behind={}",
            create_hr, crate::fence::completed(f), u8::from(waits()), u8::from(behind()));
        const REQUEST: E = E("request", 0, 0, 0);
        const ENTRY: E = E("entry", 0, 0, 0);
        const PASS: E = E("pass", 1, 1, 0);
        const RETURN: E = E("return", 0, 0, 0);
        arm(q as usize, f as usize);
        let hr = wait(q, f, 0);
        finish("W0_empty", q, f, hr, 0, &[], 0, &[
            E("admission", 0, 0, 0),
        ]);

        arm(q as usize, f as usize);
        let hr = wait(q, f, 1);
        finish("W1", q, f, hr, 0, &[1], 1, &[
            E("admission", 1, 0, 1), E("register", 0, 1, 0),
            REQUEST, ENTRY, PASS, E("blocked", 1, 1, 0), RETURN,
        ]);

        arm(q as usize, f as usize);
        let hr = wait(q, f, 2);
        finish("W2", q, f, hr, 0, &[1, 2], 1, &[
            E("admission", 2, 1, 2), E("register", 1, 1, 0),
            REQUEST, ENTRY, PASS, E("blocked", 1, 2, 0), RETURN,
        ]);

        arm(q as usize, f as usize);
        let hr = wait(q, f, 0);
        finish("W0_tail", q, f, hr, 0, &[1, 2, 0], 1, &[
            E("admission", 0, 2, 3), E("register", 1, 1, 0),
            REQUEST, ENTRY, PASS, E("blocked", 1, 3, 0), RETURN,
        ]);

        arm(q as usize, f as usize);
        let hr = crate::fence::signal(f, 1);
        finish("S1", q, f, hr, 1, &[2, 0], 1, &[
            REQUEST, ENTRY, PASS, E("drained", 1, 2, 0), E("blocked", 2, 2, 0),
            PASS, E("blocked", 2, 2, 0), RETURN,
        ]);

        arm(q as usize, f as usize);
        let hr = crate::fence::signal(f, 2);
        finish("S2", q, f, hr, 2, &[], 0, &[
            REQUEST, ENTRY, PASS, E("drained", 2, 1, 0), E("drained", 0, 0, 0),
            E("retain", 1, 0, 0), E("pass", 0, 0, 0), RETURN,
        ]);

        assert!(lock(&queue(q).held).is_empty());
        assert!(lock(&WAITING).is_empty());
        // All calls returned, no retained Wait, exclusive private owner.
        // Use actual fence COM release slot, then separate raw queue Box.
        let release = crate::object::slot::<extern "system" fn(This) -> u32>(f, 0x10);
        let refs = release(f);
        assert_eq!(refs, 0);
        unsafe { drop(Box::from_raw(raw)); }
        println!("AI2_Q1_END fence_release_refs={} raw_box_drop_complete=1", refs);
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
    if "mod ai2_q1_draft" in text:
        raise ValueError("fixture already present")
    for old, new in ANCHORS:
        if text.count(old) != 1:
            raise ValueError("ambiguous or missing forward anchor")
        text = text.replace(old, new, 1)
    candidate = text + FIXTURE
    if (candidate.count("mod ai2_q1_draft") != 1
            or FIXTURE.count("#[test]") != 1
            or FIXTURE.count("#[ignore =") != 1
            or FIXTURE.count("fn q1_wait_only_fifo()") != 1):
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
        raise SystemExit("usage: queue_q1_fixture_preparer.py CHOSEN_PREPARED_QUEUE_RS")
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
