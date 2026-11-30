"""Inert P13/P14/P21 Q5 proposal. Not registered, applied, compiled or run.

Review-only: once separately authorized, read the exact chosen prepared queue.rs,
check full byte identity and unique hold anchor, and print a candidate diff.
Never writes to a runtime tree. No fixture execution or CI registration.
The historical pin does not itself authorize application to another build.
Q0/Q1 observation hooks and any real dispatch remain outside this draft.
"""
import difflib
import hashlib
import pathlib
import sys

PRE_SHA256 = "9a89d6e7ae6278f7801a9b57787c343a0976fdd0693df537343fa7685ca8ccf5"
PRE_GIT = "af59e827f75e050e3be49722ab0a704c0ec6cbb6"
HOLD = b"""fn hold(this: This, what: impl FnOnce() -> Held) -> bool {
    if this.is_null() {
        return false;
    }
    let mut held = lock(&queue(this).held);
    if held.is_empty() {
        return false;
    }
    held.push(what());
    true
}
"""
# Only a test module is appended. No existing function is modified.
FIXTURE = r"""
#[cfg(all(test, windows))]
mod ai2_q5_hold_draft {
    use super::*;

    // MUST run only in a separately authorized fresh test process, with
    // this exact ignored test selected and no live scanner/other workers.
    // Never invoke release_held, host dispatch, or a title/API route here.
    #[test]
    #[ignore = "AI2 review draft: isolated process and explicit activation required"]
    fn q5_private_hold_null_empty_and_tail() {
        let mut null_calls = 0;
        let null_result = hold(std::ptr::null(), || {
            null_calls += 1;
            Held::Running
        });
        assert!(!null_result);
        assert_eq!(null_calls, 0);

        // A test-owned, never-published private queue. Retain ownership
        // across all observations. On panic, leave it alive until isolated
        // process exit rather than reclaim a potentially published pointer.
        let q = Box::into_raw(Box::new(Queue {
            object: Object::new(&FUNCTIONS),
            kind: 0,
            desc: QueueDesc { kind: 0, priority: 0, flags: 0, nodes: 1 },
            held: Default::default(),
        }));
        let this: This = q.cast::<Object>();
        let initial_members = {
            let waiting = lock(&WAITING);
            waiting.iter().filter(|&&p| p == this as usize).count()
        };
        assert_eq!(initial_members, 0);

        let mut empty_calls = 0;
        let empty_result = hold(this, || {
            empty_calls += 1;
            Held::Running
        });
        let empty_after = {
            let held = lock(&queue(this).held);
            held.is_empty()
        };
        let empty_members = {
            let waiting = lock(&WAITING);
            waiting.iter().filter(|&&p| p == this as usize).count()
        };
        assert!(!empty_result);
        assert_eq!(empty_calls, 0);
        assert!(empty_after);
        assert_eq!(empty_members, 0);

        // Synthetic preseed only: not evidence of actual Running ownership
        // or of a real producer's registration/handoff.
        {
            let mut held = lock(&queue(this).held);
            held.push(Held::Running);
        }
        let mut tail_calls = 0;
        let tail_result = hold(this, || {
            tail_calls += 1;
            Held::Run(Vec::new(), Vec::new())
        });
        let exact_tail = {
            let held = lock(&queue(this).held);
            matches!(held.as_slice(), [Held::Running, Held::Run(lists, order)]
                if lists.is_empty() && order.is_empty())
        };
        let final_members = {
            let waiting = lock(&WAITING);
            waiting.iter().filter(|&&p| p == this as usize).count()
        };
        assert!(tail_result);
        assert_eq!(tail_calls, 1);
        assert!(exact_tail);
        assert_eq!(final_members, 0);

        // SAFETY: the only owner is the raw Box above; all private guard
        // scopes have ended, the queue was never registered, and the
        // required isolated process has no scanner or competing workers.
        // No COM final-release path is exercised by this fixture.
        unsafe { drop(Box::from_raw(q)); }

        // Emit only observed scalar facts after all guards and Box drop.
        // No address output, no post-free pointer use, no COM claim.
        println!("AI2_Q5 null_result={} null_calls={} empty_result={} empty_calls={} empty_after={} tail_result={} tail_calls={} exact_tail={} initial_members={} empty_members={} final_members={} raw_box_drop_complete=1",
            u8::from(null_result), null_calls, u8::from(empty_result), empty_calls,
            u8::from(empty_after), u8::from(tail_result), tail_calls,
            u8::from(exact_tail), initial_members, empty_members, final_members);
    }
}
"""


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def proposed_bytes(source):
    if hashlib.sha256(source).hexdigest() != PRE_SHA256 or git_blob(source) != PRE_GIT:
        raise ValueError("exact chosen prepared queue.rs pin mismatch")
    if not source.endswith(b"\n") or b"\r" in source or source.count(HOLD) != 1:
        raise ValueError("unexpected line endings or ambiguous hold anchor")
    if b"mod ai2_q5_hold_draft" in source:
        raise ValueError("already contains fixture")
    source.decode("utf-8", errors="strict")
    candidate = source + FIXTURE.encode("utf-8")
    if not candidate.startswith(source) or candidate.count(b"mod ai2_q5_hold_draft") != 1:
        raise ValueError("not an append-only single-fixture proposal")
    appended = candidate[len(source):]
    if appended.count(b"#[test]") != 1 or appended.count(b"#[ignore =") != 1:
        raise ValueError("unexpected ignored test roster")
    return candidate


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: queue_q5_fixture_preparer.py CHOSEN_PREPARED_QUEUE_RS")
    source = pathlib.Path(argv[1]).read_bytes()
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
