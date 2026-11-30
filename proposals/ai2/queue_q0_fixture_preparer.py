"""Inert Q0 draft: emit a diff only; never modify a prepared tree.

P13/P14/P21, historical prepared queue af59e827. Review before any
application, compilation, execution or registration. No new runtime policy.
"""
import difflib
import hashlib
import pathlib
import sys

PRE_SHA = "9a89d6e7ae6278f7801a9b57787c343a0976fdd0693df537343fa7685ca8ccf5"
PRE_GIT = "af59e827f75e050e3be49722ab0a704c0ec6cbb6"

JOINED = """        if matches!(held.first(), Some(Held::Running)) {
            held.remove(0);
        }
        if held.is_empty() {
            lock(&WAITING).retain(|&w| w != q);
        }
"""
JOINED_DRAFT = """        #[cfg(test)]
        let q0_was_running = matches!(held.first(), Some(Held::Running));
        if matches!(held.first(), Some(Held::Running)) {
            held.remove(0);
        }
        if held.is_empty() {
            #[cfg(not(test))]
            lock(&WAITING).retain(|&w| w != q);
            #[cfg(test)]
            {
                let mut waiting = lock(&WAITING);
                let before = waiting.iter().filter(|&&w| w == q).count();
                waiting.retain(|&w| w != q);
                let after = waiting.iter().filter(|&&w| w == q).count();
                ai2_q0_draft::record(q, ai2_q0_draft::Site::Joined,
                    q0_was_running, held.is_empty(), before, after);
            }
        }
"""
DRAIN = """            if held.is_empty() {
                lock(&WAITING).retain(|&w| w != q);
            }
"""
DRAIN_DRAFT = """            if held.is_empty() {
                #[cfg(not(test))]
                lock(&WAITING).retain(|&w| w != q);
                #[cfg(test)]
                {
                    let mut waiting = lock(&WAITING);
                    let before = waiting.iter().filter(|&&w| w == q).count();
                    waiting.retain(|&w| w != q);
                    let after = waiting.iter().filter(|&&w| w == q).count();
                    ai2_q0_draft::record(q, ai2_q0_draft::Site::Drain,
                        false, held.is_empty(), before, after);
                }
            }
"""

FIXTURE = r"""
#[cfg(all(test, windows))]
mod ai2_q0_draft {
    use super::*;
    use std::cell::Cell;

    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    pub(super) enum Site { Joined, Drain }

    #[derive(Clone, Copy, Debug, PartialEq, Eq)]
    struct Receipt {
        site: Site,
        running_removed: bool,
        empty_after: bool,
        before: usize,
        after: usize,
    }

    #[derive(Clone, Copy)]
    struct Slot {
        target: usize,
        committed: Option<Receipt>,
        overflow: bool,
    }

    // One invocation-private slot on the test caller thread. Arm before any
    // protected path. Do not use this as a cross-thread scan observation.
    thread_local! {
        static SLOT: Cell<Option<Slot>> = const { Cell::new(None) };
    }

    fn arm(target: usize) {
        SLOT.with(|s| {
            assert!(s.get().is_none());
            s.set(Some(Slot { target, committed: None, overflow: false }));
        });
    }

    pub(super) fn record(target: usize, site: Site, running_removed: bool,
        empty_after: bool, before: usize, after: usize)
    {
        // No callback, allocation, extra lock or IO. Publish only after
        // writing a complete Copy receipt; not a reservation-as-ready.
        // Inactive/unavailable slots cannot certify a successful case.
        let _ = SLOT.try_with(|s| {
            if let Some(mut slot) = s.get() {
                if slot.target == target {
                    if slot.committed.is_some() {
                        slot.overflow = true;
                    } else {
                        slot.committed = Some(Receipt {
                            site, running_removed, empty_after, before, after,
                        });
                    }
                    s.set(Some(slot));
                }
            }
        });
    }

    fn finish(expected: Option<Receipt>) -> Option<Receipt> {
        let slot = SLOT.with(|s| s.replace(None)).expect("armed receipt slot");
        assert!(!slot.overflow);
        assert_eq!(slot.committed, expected);
        slot.committed
    }

    // Sample independent post-return counts after all actual call guards
    // ended. Each sample has its own existing guard; this is not a joint
    // atomic snapshot or a global quiescence claim.
    fn report(case: &str, q: usize, observed: Option<Receipt>, marked: Option<usize>) {
        let held_len = { lock(&queue(q as This).held).len() };
        let waiting_len = { lock(&WAITING).len() };
        assert_eq!(held_len, 0);
        assert_eq!(waiting_len, 0);
        if let Some(n) = marked {
            assert_eq!(n, 0);
        }
        let marked_text = marked.map(|n| n.to_string()).unwrap_or_else(|| "-".into());
        match observed {
            Some(r) => println!(
                "AI2_Q0 case={} present=1 site={:?} running_removed={} empty_after={} before={} after={} held_len={} waiting_len={} marked_len={}",
                case, r.site, u8::from(r.running_removed), u8::from(r.empty_after),
                r.before, r.after, held_len, waiting_len, marked_text),
            None => println!(
                "AI2_Q0 case={} present=0 site=- running_removed=- empty_after=- before=- after=- held_len={} waiting_len={} marked_len={}",
                case, held_len, waiting_len, marked_text),
        }
    }

    // Requires independently reviewed launcher: exact single ignored
    // test in a fresh disposable process, no initialized host, no queue
    // worker/scanner or other tests. An empty registry is necessary, not
    // proof of isolation. Never register this draft automatically.
    #[test]
    #[ignore = "AI2 Q0 draft: exclusive process and separate approval required"]
    fn q0_joined_and_empty_drain_membership() {
        assert!(lock(&WAITING).is_empty());
        // Deliberately retain this synthetic private allocation for the
        // disposable process lifetime, including failure. No COM final
        // release, reclaim/reuse race or production lifetime claim.
        let q = Box::leak(Box::new(Queue {
            object: Object::new(&FUNCTIONS),
            kind: 0,
            desc: QueueDesc { kind: 0, priority: 0, flags: 0, nodes: 1 },
            held: Default::default(),
        })) as *mut Queue as usize;

        // Synthetic joined mark, no parts/lists/signals or host work.
        // This exercises actual cleanup, not real Joined construction.
        lock(&queue(q as This).held).push(Held::Running);
        lock(&WAITING).push(q);
        let mut joined = Joined::default();
        joined.marked.push(q);
        arm(q);
        send_joined(&mut joined);
        let observed = finish(Some(Receipt {
            site: Site::Joined, running_removed: true,
            empty_after: true, before: 1, after: 0,
        }));
        report("joined_present", q, observed, Some(joined.marked.len()));
        assert!(joined.marked.is_empty());
        assert!(lock(&queue(q as This).held).is_empty());
        assert!(lock(&WAITING).is_empty());

        // Actual joined cleanup with already absent membership.
        // A retain that removes nothing must not count as removal.
        joined.marked.push(q);
        arm(q);
        send_joined(&mut joined);
        let observed = finish(Some(Receipt {
            site: Site::Joined, running_removed: false,
            empty_after: true, before: 0, after: 0,
        }));
        assert!(lock(&queue(q as This).held).is_empty());
        report("joined_absent", q, observed, Some(joined.marked.len()));
        assert!(joined.marked.is_empty());
        assert!(lock(&WAITING).is_empty());

        // Empty line with a synthetic stale registry entry. Invoke the
        // existing all=true scanner only in the reviewed exclusive process.
        // This is a forced-drain characterization, not a normal-route
        // publisher, progress, or GPU issue test. No flag is changed.
        lock(&WAITING).push(q);
        assert!(lock(&queue(q as This).held).is_empty());
        assert_eq!(lock(&WAITING).as_slice(), &[q]);
        arm(q);
        release_held_now(true);
        let observed = finish(Some(Receipt {
            site: Site::Drain, running_removed: false,
            empty_after: true, before: 1, after: 0,
        }));
        report("forced_drain", q, observed, None);
        assert!(lock(&queue(q as This).held).is_empty());
        assert!(lock(&WAITING).is_empty());

        // Empty registry: only no retain observed, not a positive
        // instrumented early-return or global scanner-quiescence witness.
        arm(q);
        release_held_now(true);
        let observed = finish(None);
        assert!(lock(&queue(q as This).held).is_empty());
        assert!(lock(&WAITING).is_empty());
        report("empty_registry", q, observed, None);
    }
}
"""


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def proposed_bytes(source):
    if hashlib.sha256(source).hexdigest() != PRE_SHA or git_blob(source) != PRE_GIT:
        raise ValueError("chosen prepared queue pin mismatch")
    if not source.endswith(b"\n") or b"\r" in source:
        raise ValueError("unexpected line endings")
    text = source.decode("utf-8", errors="strict")
    if "mod ai2_q0_draft" in text:
        raise ValueError("fixture already present")
    anchors = ((JOINED, JOINED_DRAFT), (DRAIN, DRAIN_DRAFT))
    for old, new in anchors:
        if text.count(old) != 1:
            raise ValueError("ambiguous or missing exact anchor")
        text = text.replace(old, new, 1)
    candidate = text + FIXTURE
    if (candidate.count("mod ai2_q0_draft") != 1
            or FIXTURE.count("#[test]") != 1
            or FIXTURE.count("#[ignore =") != 1
            or FIXTURE.count("fn q0_joined_and_empty_drain_membership()") != 1):
        raise ValueError("unexpected fixture roster")
    # Verify exact inverse, including original line endings and bytes.
    reverse = candidate[:-len(FIXTURE)]
    for old, new in reversed(anchors):
        if reverse.count(new) != 1:
            raise ValueError("ambiguous inverse anchor")
        reverse = reverse.replace(new, old, 1)
    if reverse.encode("utf-8") != source:
        raise ValueError("nonreversible fixture proposal")
    return candidate.encode("utf-8")


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: queue_q0_fixture_preparer.py CHOSEN_PREPARED_QUEUE_RS")
    source = pathlib.Path(argv[1]).read_bytes()
    candidate = proposed_bytes(source)
    print("pre_sha256=" + PRE_SHA, file=sys.stderr)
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
