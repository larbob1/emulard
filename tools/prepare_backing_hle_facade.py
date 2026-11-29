#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare the narrow HLE backing facade on exact accepted disposable source.

Dry run by default. No HLE callers, enablement, compiler, shared builder or
gameplay. Discard the entire disposable tree after any failed apply.
"""
import argparse
import hashlib
from pathlib import Path
import runpy
import sys

BEFORE = "d6c8b1bf8d0ece59f3d57bbfcef97721915349dd8c4ba5bb831335df88a52824"
AFTER = "c47765192aacc4e507229609664b39ee4894ef0f92d755ec4330cd9ac21e0a5a"
BRIDGE = "f09e4330e1bae1567033aaab2619ac672101d7f4"
SUFFIX = "b781d7f8bbef681662d947a3f494c7266d5c1f95"
RECEIVER = "crates/victory-gpu/src/backing_retirement.rs"
LIB = "crates/victory-gpu/src/lib.rs"
WATCH = "crates/victory-gpu/src/watch.rs"
PINS = {
    RECEIVER: "f615531978ec7e293329cc13ff52a22c1ec97c01",
    LIB: "af49745232e3d101f972b52b055d75b596ec4f60",
    WATCH: "66ce0fb3d6f3e8b72b2a9efdca04135222c6eb07",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def once(data, old, new):
    require(data.count(old) == 1, "missing or ambiguous prepared anchor")
    return data.replace(old, new, 1)


def prepare(source, suffix, bridge, apply):
    bridge = bridge.absolute()
    require(bridge.is_file() and not bridge.is_symlink(), "invalid bridge")
    require(blob(bridge.read_bytes()) == BRIDGE, "bridge identity")
    api = runpy.run_path(str(bridge))
    source = api["absolute"](source, True)
    suffix = api["absolute"](suffix, False)
    require(source not in suffix.parents and source not in bridge.parents,
            "helper inside source")
    extra = api["read"](suffix)
    require(blob(extra) == SUFFIX and extra.startswith(b"\n") and extra.endswith(b"\n"),
            "facade identity")
    before = api["inventory"](source)
    require(len(before) == 194 and api["digest"](before) == BEFORE,
            "accepted composition identity")
    original = {}
    for name, pin in PINS.items():
        data = api["read"](source / name)
        require(blob(data) == pin and data.endswith(b"\n") and b"\r" not in data,
                "prepared preimage identity")
        original[name] = data
    lib = once(original[LIB], b"#[cfg(windows)]\npub use host::on_failure;",
               b"#[cfg(windows)]\npub use backing_retirement::{BackingObservationConfig, BackingOuter, BackingAttempt, configure_backing_observation, revoke_backing_observation};\n#[cfg(windows)]\npub use watch::Remapping;\n#[cfg(windows)]\npub use host::on_failure;")
    watch = once(original[WATCH],
        b"let held = MAPPING.write().unwrap_or_else(|e| e.into_inner());",
        b"let held = MAPPING.write().unwrap_or_else(|e| {\n        crate::backing_retirement::revoke_backing_observation();\n        e.into_inner()\n    });")
    watch = once(watch,
        b"Reading(MAPPING.read().unwrap_or_else(|e| e.into_inner()))",
        b"Reading(MAPPING.read().unwrap_or_else(|e| {\n        crate::backing_retirement::revoke_backing_observation();\n        e.into_inner()\n    }))")
    watch = once(watch,
        b"Err(std::sync::TryLockError::Poisoned(e)) => Some(Reading(e.into_inner())),",
        b"Err(std::sync::TryLockError::Poisoned(e)) => {\n            crate::backing_retirement::revoke_backing_observation();\n            Some(Reading(e.into_inner()))\n        },")
    changed = {RECEIVER: original[RECEIVER] + extra, LIB: lib, WATCH: watch}
    expected = dict(before)
    for name, data in changed.items():
        expected[name] = api["row"](data)
        require(expected[name] != before[name], "empty change")
        print(f"facade_file={name} blob={expected[name][1]} sha256={expected[name][2]} bytes={len(data)}")
    require(api["digest"](expected) == AFTER, "expected postimage identity")
    require(api["inventory"](source) == before and api["read"](suffix) == extra,
            "input changed before apply")
    if apply:
        for name, data in changed.items():
            (source / name).write_bytes(data)
        require(api["inventory"](source) == expected and api["read"](suffix) == extra,
                "postimage mismatch; discard source")
    else:
        require(api["inventory"](source) == before, "dry run mutated source")
    print(f"facade_inventory={api['digest'](expected)} entries=194 changed=3")
    print("HLE_FACADE_APPLIED_ONLY" if apply else "HLE_FACADE_DRY_RUN_ONLY")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("suffix", type=Path)
    p.add_argument("bridge", type=Path)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    try:
        prepare(args.source, args.suffix, args.bridge, args.apply)
    except (OSError, ValueError) as exc:
        print(f"facade preparation refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
