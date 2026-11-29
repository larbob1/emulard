#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact source-only transport for the accepted paired Linux composition.

Trusted, quiescent, disposable CI paths only. No general archive extraction,
.git transfer, title data, newline conversion, compilation or test activation.
A failed write invalidates the entire disposable destination.
"""
import argparse
import base64
import binascii
import hashlib
import json
from pathlib import Path
import re
import runpy
import stat
import sys

COUNT = 194
EXPECTED = "d6c8b1bf8d0ece59f3d57bbfcef97721915349dd8c4ba5bb831335df88a52824"
BRIDGE_BLOB = "f09e4330e1bae1567033aaab2619ac672101d7f4"
SCHEMA = "emulard-typed-source-v1"
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_BUNDLE = 48 * 1024 * 1024
COMPONENT = re.compile(r"[A-Za-z0-9_.-]+", re.ASCII)
RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.IGNORECASE)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def bridge():
    path = Path(__file__).absolute().with_name("prepare_typed_backing_native.py")
    require(path.is_file() and not path.is_symlink(), "missing ordinary bridge")
    data = path.read_bytes()
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    require(hashlib.sha1(header + data).hexdigest() == BRIDGE_BLOB,
            "bridge pin mismatch")
    api = runpy.run_path(str(path))
    require(api["BEFORE"] == EXPECTED, "bridge inventory mismatch")
    return api


def validate_name(name):
    require(isinstance(name, str) and 0 < len(name) <= 100,
            "unsupported member name")
    parts = name.split("/")
    for part in parts:
        require(COMPONENT.fullmatch(part) is not None
                and part not in (".", "..")
                and not part.endswith(".")
                and part.casefold() != ".git"
                and RESERVED.fullmatch(part.split(".")[0]) is None,
                "unsafe member component")
    return parts


def validated_rows(entries, api):
    require(len(entries) == COUNT, "wrong leaf count")
    rows, aliases, directories = {}, {}, set()
    total = 0
    previous = ""
    for name, data in entries:
        parts = validate_name(name)
        require(previous < name, "unsorted or duplicate leaf")
        previous = name
        for i in range(1, len(parts) + 1):
            prefix = "/".join(parts[:i])
            folded = prefix.casefold()
            require(aliases.setdefault(folded, prefix) == prefix,
                    "case alias")
            if i < len(parts):
                directories.add(prefix)
        require(isinstance(data, bytes) and len(data) <= MAX_FILE,
                "invalid or oversized leaf")
        total += len(data)
        require(total <= MAX_TOTAL, "source size limit")
        rows[name] = api["row"](data)
    require(not directories.intersection(rows), "file used as directory")
    require(api["digest"](rows) == EXPECTED, "source inventory mismatch")
    return rows, directories


def collect(root, api, allow_root_git):
    root = api["absolute"](root, True)
    entries, directories = [], set()
    total = 0

    def visit(directory):
        nonlocal total
        api["ordinary"](directory, True)
        for p in sorted(directory.iterdir()):
            if allow_root_git and directory == root and p.name == ".git":
                api["ordinary"](p, True)
                continue
            name = p.relative_to(root).as_posix()
            validate_name(name)
            info = p.lstat()
            if stat.S_ISDIR(info.st_mode):
                directories.add(name)
                require(len(directories) <= COUNT * 10, "directory limit")
                visit(p)
            else:
                require(len(entries) < COUNT and info.st_size <= MAX_FILE
                        and total + info.st_size <= MAX_TOTAL, "source size limit")
                data = api["read"](p)
                total += len(data)
                require(len(data) <= MAX_FILE and total <= MAX_TOTAL,
                        "source size changed")
                entries.append((name, data))

    visit(root)
    entries.sort(key=lambda item: item[0])
    rows, expected_dirs = validated_rows(entries, api)
    require(directories == expected_dirs, "unexpected or missing directory")
    return entries, rows


def encode(entries):
    return json.dumps([SCHEMA, [[name, base64.b64encode(data).decode("ascii")]
                               for name, data in entries]],
                      ensure_ascii=True, separators=(",", ":")).encode("ascii")


def decode(payload, api):
    require(len(payload) <= MAX_BUNDLE, "bundle size limit")
    obj = json.loads(payload.decode("ascii"))
    require(isinstance(obj, list) and len(obj) == 2 and obj[0] == SCHEMA
            and isinstance(obj[1], list) and len(obj[1]) == COUNT,
            "bundle schema mismatch")
    entries = []
    total = 0
    for entry in obj[1]:
        require(isinstance(entry, list) and len(entry) == 2
                and isinstance(entry[1], str), "invalid member")
        name, encoded = entry
        validate_name(name)
        require(len(encoded) <= 4 * ((MAX_FILE + 2) // 3),
                "encoded member size limit")
        data = base64.b64decode(encoded, validate=True)
        total += len(data)
        require(total <= MAX_TOTAL, "decoded size limit")
        entries.append((name, data))
    rows, directories = validated_rows(entries, api)
    require(encode(entries) == payload, "noncanonical bundle")
    return entries, rows, directories


def fresh(path, api):
    path = path.absolute()
    require(".." not in path.parts and path.name not in ("", ".", ".."),
            "invalid output path")
    api["absolute"](path.parent, True)
    require(not path.exists() and not path.is_symlink(), "output already exists")
    return path


def receipt(payload, marker):
    print(f"bundle_sha256={hashlib.sha256(payload).hexdigest()} bytes={len(payload)}")
    print(f"transport_inventory={EXPECTED} entries={COUNT}")
    print(marker)


def pack(source, bundle, api):
    source = api["absolute"](source, True)
    bundle = fresh(bundle, api)
    require(bundle != source and source not in bundle.parents, "bundle inside source")
    entries, rows = collect(source, api, True)
    payload = encode(entries)
    require(len(payload) <= MAX_BUNDLE, "bundle size limit")
    require(decode(payload, api)[1] == rows, "bundle roundtrip mismatch")
    require(collect(source, api, True)[0] == entries, "source changed")
    with bundle.open("xb") as stream:
        stream.write(payload)
    require(api["read"](bundle) == payload, "bundle write mismatch")
    receipt(payload, "TYPED_SOURCE_PACKED_ONLY")


def unpack(bundle, destination, expected_sha256, api):
    bundle = api["absolute"](bundle, False)
    destination = fresh(destination, api)
    require(destination not in bundle.parents and destination != bundle,
            "overlapping input/output")
    require(re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None,
            "invalid expected bundle digest")
    require(bundle.stat().st_size <= MAX_BUNDLE, "bundle size limit")
    payload = api["read"](bundle)
    require(hashlib.sha256(payload).hexdigest() == expected_sha256,
            "bundle digest mismatch")
    entries, rows, directories = decode(payload, api)
    # All bytes, path names and the fixed inventory are verified before mkdir.
    destination.mkdir()
    api["ordinary"](destination, True)
    for name in sorted(directories, key=lambda x: (x.count("/"), x)):
        p = destination / name
        api["ordinary"](p.parent, True)
        p.mkdir()
        api["ordinary"](p, True)
    for name, data in entries:
        p = destination / name
        api["ordinary"](p.parent, True)
        with p.open("xb") as stream:
            stream.write(data)
    require(collect(destination, api, False)[1] == rows
            and api["read"](bundle) == payload, "post-transport mismatch")
    require(api["inventory"](destination) == rows, "bridge inventory disagreement")
    for name, entry in sorted(rows.items()):
        print("transport_leaf=" + json.dumps([name, *entry], separators=(",", ":")))
    receipt(payload, "TYPED_SOURCE_UNPACKED_ONLY")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("pack")
    p.add_argument("source", type=Path)
    p.add_argument("bundle", type=Path)
    p = commands.add_parser("unpack")
    p.add_argument("bundle", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    try:
        api = bridge()
        if args.command == "pack":
            pack(args.source, args.bundle, api)
        else:
            unpack(args.bundle, args.destination, args.expected_sha256, api)
    except (OSError, ValueError, binascii.Error, RecursionError) as exc:
        print(f"transport refused ({type(exc).__name__}); discard any output",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
