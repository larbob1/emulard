#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Disposable enabled-observer HLE fixture; dry run by default."""
import argparse
import hashlib
from pathlib import Path
import runpy
import sys

BEFORE = "27468ea3f3caddee336b4aac7f48c3e52f9b3758e26d3dec8770dcfec3bc2ea4"
BRIDGE = "f09e4330e1bae1567033aaab2619ac672101d7f4"
PINS = {
    "crates/victory-gpu/src/backing_retirement.rs": "11089dcd5d6c5119035ad3fd7d3d4c80ffff26de",
    "crates/victory-gpu/src/lib.rs": "f6fcf8cdacaf1eedf20a65ab3fb5936e1c4a2ded",
    "crates/victory-hle/src/modules/xmem.rs": "0e11aafd1bebfab511fec6a85f5b2395c8c11c81",
}
DIAGNOSTIC = "3043b8a7d364f16b570f6bca618ba9b247b8b603"
FIXTURE = "88b90ba69033f7b40da9dbfe1436eb3ca545b5c3"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def prepare(source, bridge, diagnostic, fixture, apply):
    require(blob(bridge.read_bytes()) == BRIDGE, "bridge identity")
    api = runpy.run_path(str(bridge.absolute()))
    source = api["absolute"](source, True)
    helpers = [api["absolute"](p, False) for p in (bridge, diagnostic, fixture)]
    require(all(source not in p.parents for p in helpers), "helper inside source")
    diag, test = [api["read"](p) for p in helpers[1:]]
    require(blob(diag) == DIAGNOSTIC and blob(test) == FIXTURE, "suffix identity")
    before = api["inventory"](source)
    require(len(before) == 194 and api["digest"](before) == BEFORE, "integrated source identity")
    originals = {name: api["read"](source / name) for name in PINS}
    require(all(blob(originals[name]) == pin for name, pin in PINS.items()), "receiver identity")
    receiver, lib, xmem = PINS
    export = b"\n#[cfg(windows)]\npub use backing_retirement::{FixtureBackingPlan, fixture_backing_resolve, fixture_backing_quiet_drain};\n"
    require(b"FixtureBackingPlan" not in originals[lib], "already exported")
    require(b"mod enabled_backing_fixture" not in originals[xmem], "already appended")
    output = {receiver: originals[receiver] + diag,
              lib: originals[lib] + export,
              xmem: originals[xmem] + test}
    expected = dict(before)
    for name, data in output.items():
        expected[name] = api["row"](data)
        require(expected[name] != before[name], "empty delta")
        print(f"enabled_file={name} blob={expected[name][1]} sha256={expected[name][2]} bytes={len(data)}")
    require(api["inventory"](source) == before, "input changed")
    require(api["read"](helpers[1]) == diag and api["read"](helpers[2]) == test, "suffix changed")
    if apply:
        for name, data in output.items():
            (source / name).write_bytes(data)
        require(api["inventory"](source) == expected, "postimage mismatch; discard source")
    else:
        require(api["inventory"](source) == before, "dry run changed source")
    print(f"enabled_inventory={api['digest'](expected)} entries=194 changed=3")
    print("HLE_ENABLED_FIXTURE_APPLIED_ONLY" if apply else "HLE_ENABLED_FIXTURE_DRY_RUN_ONLY")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "bridge", "diagnostic", "fixture"):
        p.add_argument(name, type=Path)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    try:
        prepare(a.source, a.bridge, a.diagnostic, a.fixture, a.apply)
    except (OSError, ValueError) as exc:
        print(f"enabled fixture preparation refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
