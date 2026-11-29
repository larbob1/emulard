#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply the caller-free terminal preview to a disposable paired checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
LIB = "crates/victory-gpu/src/lib.rs"
MODULE = "crates/victory-gpu/src/delivery_terminal.rs"
PRE = "19b54e622e9ff880de09bb06a349323b71ce348a"
POST = "bfa6093d3df202ef0eca4d855d86bb424cc47f30"
NEW = "912d6f3a972d0ce6067ee31db30069fcb32a6c8a"
PATCH = "5342aa50c85b607977e25fbcb1fc7c58d4445054"
# Conservative literal screen, not a semantic analysis of exit statuses.
STATUS = re.compile(
    rb"(?i)" + rb"_*".join(bytes([c]) for c in b"e6000001")
    + rb"|" + rb"_*".join(bytes([c]) for c in b"3858759681")
    + rb"|-\s*" + rb"_*".join(bytes([c]) for c in b"436207615")
)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def lf(data):
    return data.replace(b"\r\n", b"\n")


def newline_counts(data):
    crlf = data.count(b"\r\n")
    return crlf, data.count(b"\n") - crlf, data.count(b"\r") - crlf


def uniform_lf(data):
    crlf, lone_lf, bare_cr = newline_counts(data)
    if bare_cr or (crlf and lone_lf):
        raise ValueError("Mixed or bare-CR source newlines; discard checkout")
    return lf(data)


def raw_receipt(stage, name, data):
    crlf, lone_lf, bare_cr = newline_counts(data)
    print(f"newline stage={stage} path={name} raw_sha256={hashlib.sha256(data).hexdigest()} "
          f"canonical_blob={blob(lf(data))} crlf={crlf} lf={lone_lf} bare_cr={bare_cr}",
          flush=True)


def inventory_delta(before, after):
    return {name for name in before.keys() | after.keys()
            if before.get(name) != after.get(name)}


def inventory_digest(entries):
    encoded = json.dumps(entries, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":")).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def inventory_receipt(stage, entries):
    print(f"inventory stage={stage} entries={len(entries)} "
          f"raw_sha256={inventory_digest(entries)}", flush=True)


def inverse_delta_receipt(before, after):
    changed = inventory_delta(before, after)
    print(f"inverse_delta count={len(changed)}", flush=True)
    # Bound output even on unexpected inventory drift; escape control characters.
    for name in sorted(changed)[:8]:
        label = json.dumps(name, ensure_ascii=True)
        if len(label) > 512:
            label = "<overlong relative path>"
        print(f"inverse_delta path={label} before={before.get(name)!r} "
              f"after={after.get(name)!r}", flush=True)
    return changed


def effective_attrs(root):
    names = (LIB, MODULE)
    raw = git(root, "check-attr", "-z", "text", "eol", "--", *names)
    fields = raw.split(b"\0")
    if len(fields) != 13 or fields[-1] != b"":
        raise ValueError("Unexpected Git attribute receipt framing")
    observed = {}
    for i in range(0, 12, 3):
        name, attr, value = fields[i:i+3]
        key = (name, attr)
        if key in observed or not re.fullmatch(rb"[A-Za-z0-9_-]{1,32}", value):
            raise ValueError("Unexpected Git attribute value or duplicate")
        observed[key] = value
    expected = {(name.encode("ascii"), attr) for name in names for attr in (b"text", b"eol")}
    if observed.keys() != expected:
        raise ValueError("Unexpected Git attribute paths")
    for name in names:
        key = name.encode("ascii")
        print(f"attributes path={name} text={observed[key,b'text'].decode('ascii')} "
              f"eol={observed[key,b'eol'].decode('ascii')}", flush=True)


def checked_identity(info):
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Unexpected reparse point")
    if info.st_ino <= 0:
        raise ValueError("Unavailable filesystem identity")
    return info.st_dev, info.st_ino


def inverse_bytes(original, reversed_data):
    canonical = uniform_lf(original)
    if uniform_lf(reversed_data) != canonical or blob(canonical) != PRE:
        raise ValueError("Inverse is not the exact pinned canonical preimage")
    restored = canonical.replace(b"\n", b"\r\n") if newline_counts(original)[0] else canonical
    if restored != original:
        raise ValueError("Inverse newline reconstruction differs from original raw bytes")
    return restored


def git(root, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    return subprocess.run(["git", *args], cwd=root, input=data, check=True,
                          env=env, stdout=subprocess.PIPE).stdout


def ordinary(path, directory):
    if path.is_symlink() or path.is_junction():
        raise ValueError("Unexpected link/junction: " + str(path))
    info = path.lstat()
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Expected ordinary directory: " + str(path))
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected ordinary unaliased file: " + str(path))
    return checked_identity(info)


def root_identity(root):
    for ancestor in (*reversed(root.parents), root):
        ordinary(ancestor, directory=True)
    if root.resolve(strict=True) != root:
        raise ValueError("Checkout path must be canonical")
    root_id = ordinary(root, directory=True)
    gitdir = root / ".git"
    git_id = ordinary(gitdir, directory=True)
    common = gitdir / "commondir"
    if common.exists() or common.is_symlink() or common.is_junction():
        raise ValueError("Shared Git common directory is not allowed")
    for args, expected in [
        (("rev-parse", "--show-toplevel"), root),
        (("rev-parse", "--absolute-git-dir"), gitdir),
        (("rev-parse", "--path-format=absolute", "--git-common-dir"), gitdir),
    ]:
        observed = Path(git(root, *args).decode("utf-8").strip())
        if observed.resolve(strict=True) != expected or not observed.samefile(expected):
            raise ValueError("Unexpected Git checkout identity: " + str(observed))
    if git(root, "rev-parse", "HEAD").decode().strip() != UPSTREAM:
        raise ValueError("Wrong pinned upstream")
    return root_id, git_id


def inventory(root, scan_status=False):
    result = {}
    seen = {ordinary(root, directory=True), ordinary(root / ".git", directory=True)}

    def walk(directory):
        for path in sorted(directory.iterdir()):
            name = path.relative_to(root).as_posix()
            if name == ".git":
                continue
            if path.is_symlink() or path.is_junction():
                raise ValueError("Unexpected link/junction: " + name)
            is_directory = path.is_dir()
            identity = ordinary(path, directory=is_directory)
            if identity in seen:
                raise ValueError("Aliased inventory entry: " + name)
            seen.add(identity)
            if is_directory:
                result[name] = ("dir",)
                walk(path)
            else:
                data = path.read_bytes()
                if scan_status and STATUS.search(data):
                    raise ValueError("Possible status collision: " + name)
                result[name] = ("file", hashlib.sha256(data).hexdigest())
    walk(root)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--apply", action="store_true")
    ns = parser.parse_args()
    try:
        if sys.version_info < (3, 12):
            raise ValueError("Python 3.12+ required for junction checks")
        root = ns.checkout.absolute()
        own = Path(__file__).resolve().parent.parent
        if root == own or own in root.parents or root in own.parents:
            raise ValueError("Use a separate disposable prepared checkout")
        identity = root_identity(root)

        def snapshot(scan_status=False):
            if root_identity(root) != identity:
                raise ValueError("Checkout root identity changed")
            result = inventory(root, scan_status=scan_status)
            if root_identity(root) != identity:
                raise ValueError("Checkout root identity changed")
            return result

        before = snapshot(scan_status=True)
        inventory_receipt("baseline", before)
        effective_attrs(root)
        if before.get(LIB, (None,))[0] != "file" or MODULE in before:
            raise ValueError("Wrong prepared lib or module already exists")
        lib = root / LIB
        original = lib.read_bytes()
        raw_receipt("before", LIB, original)
        if (before[LIB] != ("file", hashlib.sha256(original).hexdigest())
                or blob(uniform_lf(original)) != PRE):
            raise ValueError("Wrong prepared lib or raw inventory identity")
        patch = lf((own / "patches/ai6-delivery-terminal-preview.patch").read_bytes())
        if blob(patch) != PATCH:
            raise ValueError("Wrong canonical patch bytes")
        git(root, "apply", "--check", "-", data=patch)
        if snapshot() != before:
            raise ValueError("Dry check changed checkout; discard checkout")
        if not ns.apply:
            print("Dry check: exact pins, full inventory/status scan unchanged")
            return 0

        def apply_and_verify(stage):
            git(root, "apply", "-", data=patch)
            after = snapshot()
            for name, pin in ((LIB, POST), (MODULE, NEW)):
                if after.get(name, (None,))[0] != "file":
                    raise ValueError("Missing canonical postimage: " + name)
                data = (root / name).read_bytes()
                raw_receipt(stage, name, data)
                if (after[name] != ("file", hashlib.sha256(data).hexdigest())
                        or blob(uniform_lf(data)) != pin
                        or (name == MODULE and data != lf(data))):
                    raise ValueError("Wrong canonical postimage: " + name)
            expected = dict(before)
            expected.update({LIB: after[LIB], MODULE: after[MODULE]})
            if after != expected:
                raise ValueError("Unexpected inventory delta; discard checkout")
            inventory_receipt(stage, after)
            return after

        after = apply_and_verify("forward")
        git(root, "apply", "--reverse", "--check", "-", data=patch)
        if snapshot() != after:
            raise ValueError("Reverse check changed checkout; discard checkout")
        git(root, "apply", "--reverse", "-", data=patch)
        reversed_inventory = snapshot()
        inventory_receipt("reverse", reversed_inventory)
        changed = inverse_delta_receipt(before, reversed_inventory)
        if not changed <= {LIB} or reversed_inventory.get(LIB, (None,))[0] != "file":
            raise ValueError("Unexpected inverse inventory delta; discard checkout")
        reversed_data = lib.read_bytes()
        raw_receipt("reverse", LIB, reversed_data)
        if reversed_inventory[LIB] != ("file", hashlib.sha256(reversed_data).hexdigest()):
            raise ValueError("Inverse raw identity changed")
        restored = inverse_bytes(original, reversed_data)
        if restored != reversed_data:
            # Git may normalize the working-tree newline convention on reverse.
            # Restore ONLY the independently proven original LIB representation,
            # never normalize the full inventory or accept canonical equality alone.
            if snapshot() != reversed_inventory:
                raise ValueError("Inverse inventory changed before restoration")
            lib_id = ordinary(lib, directory=False)
            with lib.open("r+b") as stream:
                info = os.fstat(stream.fileno())
                if (checked_identity(info) != lib_id or info.st_nlink != 1
                        or not stat.S_ISREG(info.st_mode) or stream.read() != reversed_data
                        or ordinary(lib, directory=False) != lib_id
                        or root_identity(root) != identity):
                    raise ValueError("Inverse file identity changed before restoration")
                stream.seek(0)
                stream.write(restored)
                stream.truncate()
                stream.flush()
            if ordinary(lib, directory=False) != lib_id or lib.read_bytes() != restored:
                raise ValueError("Inverse restoration readback mismatch")
            raw_receipt("restored", LIB, restored)
        restored_inventory = snapshot()
        if restored_inventory != before:
            raise ValueError("Compound inverse did not restore exact raw inventory; discard checkout")
        print("inverse_outcome=" + ("restored" if restored != reversed_data else "noop"), flush=True)
        inventory_receipt("inverse_complete", restored_inventory)
        if apply_and_verify("reapply") != after:
            raise ValueError("Reapply did not reproduce exact raw inventory; discard checkout")
        git(root, "diff", "--check")
        if snapshot() != after:
            raise ValueError("Final inventory changed; discard checkout")
        print("Applied preview; exact two-path inventory delta, inverse and reapply verified")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError, UnicodeError) as exc:
        parser.exit(1, f"Terminal preview preparation failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
