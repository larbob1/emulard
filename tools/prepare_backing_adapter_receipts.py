#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Review-only Linux receipt runner; no compile, runtime adapter or title use.

Requires trusted, quiescent agent-owned checkouts and a fresh scratch path.
Two actual pinned builder runs are compared; this is not hostile filesystem
isolation, a native test, or proof of semantic correctness.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

BASE = "08472987ffee011796d48d7c90114439a6a68908"
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
FIXTURE = "cde6fce594d5487b9fa5417505785c84f3adc6d4"
VERIFIER = "ca312433cc4519ad24a7b5ea12653f8e5b944d18"
VERIFIER_PATH = "tools/verify_backing_adapter_preimages.py"


def controlled_env():
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "PYTHON"))}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    return env


def git(root, env, *args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", str(root), *args], env=env)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git_tree(root, env, head):
    require(git(root, env, "rev-parse", "HEAD").strip() == head.encode(),
            "checkout head mismatch")
    require(Path(os.fsdecode(git(root, env, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve()
            == root, "checkout root mismatch")
    rows = {}
    for record in git(root, env, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        require(kind == "blob" and mode in ("100644", "100755", "120000"),
                "unsupported Git tree entry")
        path = os.fsdecode(name)
        require(path not in rows, "duplicate Git tree entry")
        rows[path] = (mode, oid)
    require(bool(rows), "empty Git tree")
    return rows


def file_row(path):
    st = path.lstat()
    if stat.S_ISLNK(st.st_mode):
        data = os.fsencode(os.readlink(path))
        mode = "120000"
    elif stat.S_ISREG(st.st_mode):
        data = path.read_bytes()
        require(len(data) == st.st_size, "file changed while reading")
        mode = "100755" if st.st_mode & stat.S_IXUSR else "100644"
    else:
        raise ValueError("unsupported filesystem entry")
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return mode, hashlib.sha1(header + data).hexdigest(), hashlib.sha256(data).hexdigest()


def inventory(root):
    rows = {}

    def visit(directory):
        for path in sorted(directory.iterdir()):
            if directory == root and path.name == ".git":
                continue
            if stat.S_ISDIR(path.lstat().st_mode):
                visit(path)
            else:
                name = path.relative_to(root).as_posix()
                require(name not in rows, "duplicate inventory path")
                rows[name] = file_row(path)

    visit(root)
    require(bool(rows), "empty filesystem inventory")
    return rows


def project(rows):
    return {name: row[:2] for name, row in rows.items()}


def digest(rows):
    encoded = json.dumps(rows, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def clean_checkout(root, env, head):
    tree = git_tree(root, env, head)
    rows = inventory(root)
    require(project(rows) == tree, "checkout raw inventory differs from pinned Git tree")
    return rows


def run(base, fixtures, verifier, scratch, env):
    require(sys.platform.startswith("linux"), "Linux raw-LF receipt only")
    base, fixtures = (p.resolve(strict=True) for p in (base, fixtures))
    verifier = verifier.absolute()
    require(not verifier.is_symlink() and verifier.resolve(strict=True) == verifier,
            "verifier path redirected")
    require(file_row(verifier)[:2] == ("100644", VERIFIER), "verifier blob/mode mismatch")
    require(not scratch.exists() and not scratch.is_symlink(), "scratch already exists")
    scratch = scratch.parent.resolve(strict=True) / scratch.name
    roots = (base, fixtures, scratch)
    for i, a in enumerate(roots):
        for b in roots[i + 1:]:
            require(a != b and a not in b.parents and b not in a.parents,
                    "checkout/scratch overlap")
    require(not any(root == verifier or root in verifier.parents for root in roots),
            "verifier must be in a separate reviewed checkout")
    baseline = clean_checkout(base, env, BASE)
    frozen = clean_checkout(fixtures, env, FIXTURE)
    scratch.mkdir()
    arms = []
    receipts = []
    raw_trees = []
    for name in ("first", "second"):
        target = scratch / name
        subprocess.run([sys.executable, "-I", str(base / "tools/build_runtime.py"),
                        str(target), "--paired-wave-refresh"],
                       cwd=base, env=env, check=True)
        raw_trees.append(git_tree(target, env, UPSTREAM))
        result = subprocess.run([sys.executable, "-I", str(verifier),
                                 str(base), str(target), str(fixtures)],
                                env=env, check=True, stdout=subprocess.PIPE)
        receipts.append(result.stdout)
        arms.append(inventory(target))
    # Both builders have exited. Recheck the earlier snapshot, not just
    # equality of two observations taken at different times.
    require(file_row(verifier)[:2] == ("100644", VERIFIER), "verifier changed")
    for i, name in enumerate(("first", "second")):
        target = scratch / name
        require(git_tree(target, env, UPSTREAM) == raw_trees[i],
                f"final upstream tree changed: {name}")
        result = subprocess.run([sys.executable, "-I", str(verifier),
                                 str(base), str(target), str(fixtures)],
                                env=env, check=True, stdout=subprocess.PIPE)
        require(result.stdout == receipts[i], f"final six-pin receipt changed: {name}")
        require(inventory(target) == arms[i], f"final prepared inventory changed: {name}")
    require(raw_trees[0] == raw_trees[1], "upstream tree mismatch")
    require(arms[0] == arms[1], "independent prepared inventories differ")
    require(receipts[0] == receipts[1], "six-pin receipts differ")
    require(clean_checkout(base, env, BASE) == baseline, "base changed")
    require(clean_checkout(fixtures, env, FIXTURE) == frozen, "fixture changed")
    require(file_row(verifier)[:2] == ("100644", VERIFIER), "verifier changed")
    before, after = raw_trees[0], project(arms[0])
    changed = sorted(name for name in before.keys() | after.keys()
                     if before.get(name) != after.get(name))
    require(bool(changed), "builder produced no changes")
    print(receipts[0].decode("ascii"), end="")
    print(f"base_inventory={digest(baseline)} entries={len(baseline)}")
    print(f"fixture_inventory={digest(frozen)} entries={len(frozen)}")
    print(f"raw_upstream_tree={digest(before)} entries={len(before)}")
    print(f"prepared_inventory={digest(arms[0])} entries={len(arms[0])}")
    # The raw upstream tree is Git HEAD metadata, not an independently
    # sampled pristine filesystem. These final matched leaf rows allow
    # separate review of each prepared file, without asserting a whitelist.
    for name, (mode, oid, sha256) in sorted(arms[0].items()):
        print("prepared_leaf=" + json.dumps([name, mode, oid, sha256],
                                            ensure_ascii=True, separators=(",", ":")))
    print("changed_paths=" + json.dumps(changed, ensure_ascii=True))
    print("MATCHED_LINUX_PREPARATION_ONLY; no adapter, native build or gameplay proof")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "fixtures", "verifier", "scratch"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    try:
        run(args.base, args.fixtures, args.verifier, args.scratch, controlled_env())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"preparation refused ({type(exc).__name__})", file=sys.stderr)
        if isinstance(exc, ValueError):
            print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
