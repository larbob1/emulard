#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Wire the prepared HLE mapping seam on the exact disposable facade tree.
No startup enablement, consumer, shared builder, compiler or title execution.
Dry run by default; discard the tree on any apply failure.
"""
import argparse
import hashlib
from pathlib import Path
import re
import runpy
import sys

BEFORE = "c47765192aacc4e507229609664b39ee4894ef0f92d755ec4330cd9ac21e0a5a"
BRIDGE = "f09e4330e1bae1567033aaab2619ac672101d7f4"
XMEM = "crates/victory-hle/src/modules/xmem.rs"
OLD = ("100644", "f1f3d79911752c66877646d0a05cd28a03823a81", "bb945a7fbbc8a56f442c925f8ccbaf867d0165476b0ec57922b388ab620a16dd")
NEW = ("100644", "0e11aafd1bebfab511fec6a85f5b2395c8c11c81", "5ecab9586eb2ddf15718a8d5d6b2c285cdce63f2e81a41aefd24328bbc3d97fd")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def transform(data):
    s = data.decode("utf-8")

    def once(old, new):
        nonlocal s
        require(s.count(old) == 1, "missing or ambiguous prepared anchor")
        s = s.replace(old, new, 1)

    once('struct Section(HANDLE);','struct Section(HANDLE, usize);')
    once('Arc::new(Section(handle))','Arc::new(Section(handle, size))')
    once('PHYSICAL.lock().unwrap_or_else(|e| e.into_inner())','PHYSICAL.lock().unwrap_or_else(|e| {\n        victory_gpu::revoke_backing_observation();\n        e.into_inner()\n    })')
    # Provisional per-operation credit for a future diagnostic configuration.
    # The global observer pool limits admission; no enablement in this patch.
    begin='let mut backing = victory_gpu::BackingOuter::begin(64);'
    for anchor,indent in [('let base = address as usize;\n    let mut physical = physical();','    '),('let started = std::time::Instant::now();\n    let mut physical = physical();','    '),('if first % PAGE == 0 && first.checked_add(count * PAGE).is_some() {\n                let physical = physical();','                '),('let mut physical = physical();\n            let _changing = victory_gpu::title_memory_remapping();','            ')]:
        a,b=anchor.split('\n',1)
        if indent=='            ': once(anchor,begin+'\n'+indent+anchor)
        else: once(anchor,a+'\n'+indent+begin+'\n'+b)
    s,n=re.subn(r'(?m)^( +)let _changing = victory_gpu::title_memory_remapping\(\);$',r'\1let _changing = victory_gpu::title_memory_remapping();\n\1backing.drain_revoked(&_changing);',s)
    require(n==6, "writer acquisition roster")
    names='apply_diff|alias_in_runs|map_run|alias_pages|map|unmap|unmap_with'
    s,n=re.subn(r'\b('+names+r')\(&mut physical, ',r'\1(&mut physical, &_changing, &mut backing, ',s)
    require(n==9, "outer caller roster")
    s,n=re.subn(r'\b('+names+r')\(physical, ',r'\1(physical, writer, backing, ',s)
    require(n==16, "inner caller roster")
    s,n=re.subn(r'(fn (?:'+names+r')\((?:\n    )?physical: &mut Physical, )',r'\1writer: &victory_gpu::Remapping, backing: &mut victory_gpu::BackingOuter, ',s)
    require(n==7, "helper signature roster")
    once('let reuse = len == PAGE && physical.vacant_pages.remove(&base) && reuse_placeholders();','let pending = backing.attempt(writer);\n    let reuse = len == PAGE && physical.vacant_pages.remove(&base) && reuse_placeholders();')
    once('add(T::RemapReuseFallback, 1);','add(T::RemapReuseFallback, 1);\n            if !view.Value.is_null() { victory_gpu::revoke_backing_observation(); }')
    once('physical.views.insert(base, (len, slice));','physical.views.insert(base, (len, slice));\n    // Read the authoritative inserted owner; invalid extent leaves the attempt unresolved.\n    if let Some((_, shown)) = physical.views.get(&base) {\n        if let Some(offset) = shown.index.checked_mul(PAGE).filter(|off| off.checked_add(len).is_some_and(|end| end <= shown.section.1)) {\n            pending.inserted(base, len, &shown.section, offset, shown.section.1);\n        }\n    }')
    once('if !victory_gpu::title_memory_prepare_unmap(at, size) {\n            return false;','let pending = backing.attempt(writer);\n        if !victory_gpu::title_memory_prepare_unmap(at, size) {\n            pending.refused();\n            return false;')
    # A false host unmap result keeps the old legacy return path but
    # conservatively drops the unresolved sentinel. No new event on failure.
    once('physical.views.remove(&at);','physical.views.remove(&at);\n        pending.removed(at, size);')
    return s.encode("utf-8")


def prepare(source, bridge, apply):
    bridge = bridge.absolute()
    data = bridge.read_bytes()
    require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == BRIDGE,
            "bridge identity")
    api = runpy.run_path(str(bridge))
    source = api["absolute"](source, True)
    bridge = api["absolute"](bridge, False)
    require(source not in bridge.parents, "helper inside source")
    before = api["inventory"](source)
    require(len(before) == 194 and api["digest"](before) == BEFORE, "facade source identity")
    path = source / XMEM
    original = api["read"](path)
    require(api["row"](original) == OLD, "xmem preimage")
    changed = transform(original)
    require(api["row"](changed) == NEW and len(changed) == 88647, "xmem postimage")
    expected = dict(before)
    expected[XMEM] = NEW
    require(api["inventory"](source) == before, "input changed")
    if apply:
        path.write_bytes(changed)
        require(api["inventory"](source) == expected, "postimage mismatch; discard source")
    else:
        require(api["inventory"](source) == before, "dry run changed source")
    print(f"hle_xmem={NEW[1]} sha256={NEW[2]} bytes={len(changed)}")
    print(f"hle_inventory={api['digest'](expected)} entries=194 changed=1")
    print("HLE_MAPPING_APPLIED_ONLY" if apply else "HLE_MAPPING_DRY_RUN_ONLY")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("bridge", type=Path)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    try:
        prepare(args.source, args.bridge, args.apply)
    except (OSError, ValueError) as exc:
        print(f"HLE mapping preparation refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
