#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Raw source-only bridge for the exact accepted Linux composition.

Use trusted quiescent disposable inputs, not an arbitrary archive. Transport
and Windows test registration are separate reviewed steps. No .git metadata,
newline conversion, compiler invocation, or title access. Dry run by default;
discard the entire source tree if any apply step fails.
"""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys

RECEIVER = "crates/victory-gpu/src/backing_retirement.rs"
BEFORE = "d6c8b1bf8d0ece59f3d57bbfcef97721915349dd8c4ba5bb831335df88a52824"
AFTER = "0a3de64592997b30c355ea8eb20818ce0d3d8e943fe41cf99f2a30f766b29a8c"
RECEIVER_PIN = ("100644", "f615531978ec7e293329cc13ff52a22c1ec97c01",
                "48ab9efd8d2556f811be80066d3ec423fd0cf725b12391e2e4a19f49d8a0ccd9")
FIXTURE_PIN = ("100644", "ff510b7a598120f8eed904e19dd84cab178f4e11",
               "b87ae488e7b7b94a828107d6902f2bbe3e97db2219ba5e7d559b2e874e001631")
APPENDED_PIN = ("100644", "4ad54b973d7fc8ae559ff141335d538d421d163a",
                "797f870cc3b1330b67d3db2081692b94e877d88d5bd49682bf77445301c04deb")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ordinary(path, directory):
    info = path.lstat()
    require(path.resolve(strict=True) == path and not path.is_symlink()
            and not getattr(info, "st_file_attributes", 0) & 0x400,
            "redirected or reparse input")
    require(stat.S_ISDIR(info.st_mode) if directory else
            stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "nonordinary input")
    return info


def absolute(path, directory):
    path = path.absolute()
    require(".." not in path.parts, "parent traversal")
    # Check original path components rather than resolving away a junction.
    for parent in reversed(path.parents):
        ordinary(parent, True)
    ordinary(path, directory)
    return path


def read(path):
    info = ordinary(path, False)
    data = path.read_bytes()
    require(len(data) == info.st_size, "size changed")
    return data


def row(data):
    # The accepted 194-entry inventory consists entirely of Git mode 100644.
    # This is logical source mode, NOT Windows filesystem permission bits.
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return "100644", hashlib.sha1(header + data).hexdigest(), hashlib.sha256(data).hexdigest()


def inventory(root):
    rows = {}
    folded = set()

    def visit(directory):
        ordinary(directory, True)
        for p in sorted(directory.iterdir()):
            name = p.relative_to(root).as_posix()
            require(name.isascii() and p.name.casefold() != ".git",
                    "unsupported source path")
            require(name.casefold() not in folded, "case collision")
            folded.add(name.casefold())
            info = p.lstat()
            if stat.S_ISDIR(info.st_mode):
                visit(p)
            else:
                rows[name] = row(read(p))

    visit(root)
    return rows


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def prepare(source, fixture, apply):
    source = absolute(source, True)
    fixture = absolute(fixture, False)
    require(source not in fixture.parents, "fixture inside source")
    before = inventory(source)
    require(len(before) == 194 and digest(before) == BEFORE,
            "accepted composition inventory mismatch")
    path = source / RECEIVER
    original = read(path)
    suffix = read(fixture)
    require(len(original) == 21250 and row(original) == RECEIVER_PIN,
            "receiver pin mismatch")
    require(len(suffix) == 10481 and row(suffix) == FIXTURE_PIN,
            "fixture pin mismatch")
    require(original.endswith(b"\n") and suffix.endswith(b"\n"),
            "source newline mismatch")
    output = original + suffix
    require(len(output) == 31731 and row(output) == APPENDED_PIN,
            "appended receiver pin mismatch")
    expected = dict(before)
    expected[RECEIVER] = APPENDED_PIN
    require(digest(expected) == AFTER, "expected inventory mismatch")
    require(inventory(source) == before and read(fixture) == suffix,
            "input changed before apply")
    if apply:
        path.write_bytes(output)
        require(inventory(source) == expected and read(fixture) == suffix,
                "post-apply inventory mismatch; discard source")
    else:
        require(inventory(source) == before, "dry run mutated source")
    print(f"before_inventory={BEFORE} entries=194")
    print(f"receiver={RECEIVER} blob={APPENDED_PIN[1]} sha256={APPENDED_PIN[2]} bytes=31731")
    print(f"expected_inventory={AFTER} entries=194")
    if apply:
        print(f"actual_inventory={AFTER} entries=194")
        for name, entry in sorted(expected.items()):
            print("native_source_leaf=" + json.dumps([name, *entry], separators=(",", ":")))
    print("TYPED_FIXTURE_APPLIED_ONLY" if apply else "TYPED_FIXTURE_DRY_RUN_ONLY")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        prepare(args.source, args.fixture, args.apply)
    except (OSError, ValueError) as exc:
        print(f"typed source preparation refused ({type(exc).__name__}); discard source after apply failure",
              file=sys.stderr)
        if isinstance(exc, ValueError):
            print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
