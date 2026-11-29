#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only preflight for an isolated backing-identity adapter proposal.

Run only on agent-owned disposable repository checkouts. Does not prepare,
patch, compile, register CI, or authorize runtime use. Exact file receipts
are necessary for adapter review, not proof of builder execution or safety.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

BASE = "08472987ffee011796d48d7c90114439a6a68908"
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
FIXTURE_HEAD = "cde6fce594d5487b9fa5417505785c84f3adc6d4"
BUILDER = {"tools/build_runtime.py": "31bc201ad006b304542e8b03405c1a9090d76804"}
PREPARED = {
    "crates/victory-hle/src/modules/xmem.rs": "f1f3d79911752c66877646d0a05cd28a03823a81",
    "crates/victory-gpu/src/lib.rs": "19b54e622e9ff880de09bb06a349323b71ce348a",
    "crates/victory-gpu/src/watch.rs": "66ce0fb3d6f3e8b72b2a9efdca04135222c6eb07",
}
FIXTURES = {
    "probes/backing_identity.rs": "4de0938828ac1514edb15bfe9c72e71e199f7072",
    "probes/backing_retirement.rs": "87a616bbd5886f6fed29148d4a81ee85302b7f37",
}


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def git(root, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", str(root), *args],
        text=True, encoding="utf-8", stderr=subprocess.PIPE,
    ).strip()


def checkout(root, expected):
    root = root.resolve(strict=True)
    if not root.is_dir() or Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("expected an exact checkout root")
    if git(root, "rev-parse", "HEAD") != expected:
        raise ValueError("checkout HEAD mismatch")
    return root


def checked_file(root, name, expected):
    path = root
    for part in Path(name).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"symlink refused: {name}")
    if not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError(f"nonregular or redirected file: {name}")
    data = path.read_bytes()
    # Do not normalize CRLF, encoding, or trailing bytes.
    actual = blob(data)
    if actual != expected:
        raise ValueError(f"blob mismatch: {name}; actual={actual}; expected={expected}")
    return (name, actual, len(data), data.count(b"\n"))


def collect(base, prepared, fixtures):
    roots = (checkout(base, BASE), checkout(prepared, UPSTREAM),
             checkout(fixtures, FIXTURE_HEAD))
    for i, a in enumerate(roots):
        for b in roots[i + 1:]:
            if a == b or a in b.parents or b in a.parents:
                raise ValueError("checkouts must be distinct and nonnested")
    rows = []
    for kind, root, pins in zip(
        ("base", "prepared", "fixture"), roots, (BUILDER, PREPARED, FIXTURES)
    ):
        for name, expected in pins.items():
            rows.append((kind, *checked_file(root, name, expected)))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="exact integration base checkout")
    parser.add_argument("prepared", type=Path, help="already prepared upstream checkout")
    parser.add_argument("fixtures", type=Path, help="exact frozen #164 checkout")
    ns = parser.parse_args()
    try:
        rows = collect(ns.base, ns.prepared, ns.fixtures)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        # Avoid dumping absolute paths, subprocess output, or source contents.
        print(f"preimage verification refused ({type(exc).__name__})", file=sys.stderr)
        if isinstance(exc, ValueError):
            print(str(exc), file=sys.stderr)
        return 1
    # All-or-nothing receipt: never print PASS after a partial match.
    print(f"base={BASE} upstream={UPSTREAM} fixtures={FIXTURE_HEAD}")
    for kind, name, sha, size, lines in rows:
        print(f"{kind} {name} blob={sha} bytes={size} lf={lines}")
    print("PREIMAGE_BYTES_MATCH_ONLY; actual builder provenance and adapter review remain separate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
