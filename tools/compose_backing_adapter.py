#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Review-only composition into a disposable, already prepared Linux checkout.
Dry run by default. On any apply failure discard the entire prepared checkout;
no transactional rollback, runtime execution, builder invocation or CI setup.
Requires trusted quiescent, distinct checkouts and exact raw LF bytes.
"""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys

BASE = "08472987ffee011796d48d7c90114439a6a68908"
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
FIXTURE = "cde6fce594d5487b9fa5417505785c84f3adc6d4"
WITNESS = "bf2f29ba52b72fb12134ca6afcd0a77177681036"
GPU = "crates/victory-gpu/src/"
LIB = GPU + "lib.rs"
MODEL = GPU + "backing_identity.rs"
RECEIVER = GPU + "backing_retirement.rs"
ANCHOR = b"#[cfg(windows)]\nmod watch;\n"
PINS = (
    {"tools/build_runtime.py": "31bc201ad006b304542e8b03405c1a9090d76804"},
    {"crates/victory-hle/src/modules/xmem.rs": "f1f3d79911752c66877646d0a05cd28a03823a81",
     LIB: "19b54e622e9ff880de09bb06a349323b71ce348a",
     GPU + "watch.rs": "66ce0fb3d6f3e8b72b2a9efdca04135222c6eb07"},
    {"probes/backing_identity.rs": "4de0938828ac1514edb15bfe9c72e71e199f7072",
     "probes/backing_retirement.rs": "87a616bbd5886f6fed29148d4a81ee85302b7f37"},
    {"tools/backing_adapter_witness.rs": "4a4d3146b82d69571acdf5484d92b77f8b080906"},
)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *args],
                                   text=True, encoding="utf-8", stderr=subprocess.PIPE).strip()


def checkout(path, expected):
    root = path.resolve(strict=True)
    if not root.is_dir() or Path(git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("not a checkout root")
    if git(root, "rev-parse", "HEAD") != expected:
        raise ValueError("HEAD mismatch")
    return root


def checked(root, name, expected):
    path = root / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"redirected/nonregular input: {name}")
    data = path.read_bytes()
    if blob(data) != expected:
        raise ValueError(f"blob mismatch: {name}")
    return data


def inventory(root):
    result = {}
    def fail(exc):
        raise exc
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
        parent = Path(directory)
        if parent == root:
            dirs[:] = [d for d in dirs if d != ".git"]
            files = [f for f in files if f != ".git"]
        for name in dirs:
            if (parent / name).is_symlink():
                raise ValueError("symlink directory refused")
        for name in files:
            p = parent / name
            mode = p.lstat().st_mode
            if not stat.S_ISREG(mode) or p.stat().st_nlink != 1:
                raise ValueError("nonregular leaf refused")
            result[p.relative_to(root).as_posix()] = (stat.S_IMODE(mode), blob(p.read_bytes()))
    return result


def compose(paths, apply=False):
    roots = tuple(checkout(p, h) for p, h in zip(paths, (BASE, UPSTREAM, FIXTURE, WITNESS), strict=True))
    for i, a in enumerate(roots):
        for b in roots[i + 1:]:
            if a == b or a in b.parents or b in a.parents:
                raise ValueError("checkouts must be distinct and nonnested")
    sources = [{n: checked(root, n, h) for n, h in pins.items()}
               for root, pins in zip(roots, PINS, strict=True)]
    prepared = roots[1]
    before = inventory(prepared)
    for name in (MODEL, RECEIVER):
        p = prepared / name
        if p.exists() or p.is_symlink() or p.parent.resolve(strict=True) != p.parent:
            raise ValueError(f"destination not absent: {name}")
    lib = sources[1][LIB]
    receiver = sources[2]["probes/backing_retirement.rs"]
    suffix = sources[3]["tools/backing_adapter_witness.rs"]
    if lib.count(ANCHOR) != 1 or b"mod backing_retirement" in lib:
        raise ValueError("lib registration anchor mismatch")
    if not receiver.endswith(b"\n") or not suffix.endswith(b"\n"):
        raise ValueError("composition newline mismatch")
    outputs = {MODEL: sources[2]["probes/backing_identity.rs"], RECEIVER: receiver + suffix,
               LIB: lib.replace(ANCHOR, ANCHOR + b"#[cfg(windows)]\nmod backing_retirement;\n", 1)}
    if apply:
        # Trusted quiescent disposable checkout only. Exclusive creation for
        # new files, preserve existing lib mode. Partial failure is fatal.
        for name in (MODEL, RECEIVER):
            with (prepared / name).open("xb") as stream:
                stream.write(outputs[name])
            (prepared / name).chmod(0o644)
        (prepared / LIB).write_bytes(outputs[LIB])
        expected = dict(before)
        for name, data in outputs.items():
            expected[name] = (before[LIB][0] if name == LIB else 0o644, blob(data))
        if inventory(prepared) != expected or git(prepared, "rev-parse", "HEAD") != UPSTREAM:
            raise ValueError("post-apply inventory mismatch; discard checkout")
    elif inventory(prepared) != before:
        raise ValueError("dry-run inventory changed")
    return [(n, blob(data), len(data)) for n, data in sorted(outputs.items())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "prepared", "fixtures", "witness"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--apply", action="store_true")
    ns = parser.parse_args()
    try:
        rows = compose((ns.base, ns.prepared, ns.fixtures, ns.witness), ns.apply)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"composition refused ({type(exc).__name__}); discard prepared checkout after apply failure", file=sys.stderr)
        return 1
    for name, sha, size in rows:
        print(f"{name} blob={sha} bytes={size}")
    print("COMPOSITION_APPLIED_ONLY" if ns.apply else "COMPOSITION_DRY_RUN_ONLY")
    return 0


if __name__ == "__main__":
    sys.exit(main())
