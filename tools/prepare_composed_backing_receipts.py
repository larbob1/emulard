#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Review-only paired Linux composition receipt; no compiler or live adapter.
Trusted, quiescent, disposable checkouts only. Discard both scratch arms on
failure. Uses the accepted preparation inventory convention, not the
composer's internal POSIX-mode inventory serialization.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

PREPARATION = "617518fe402e9717e3998e5b716e90ede083bda4"
COMPOSER = "92a830c8c758b07cd7782b049c7ed8c5f04fb2ef"
WITNESS = "bf2f29ba52b72fb12134ca6afcd0a77177681036"
BASE = "08472987ffee011796d48d7c90114439a6a68908"
FIXTURE = "cde6fce594d5487b9fa5417505785c84f3adc6d4"
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
PREPARED_DIGEST = "52672d831c89c6ed9fe98218658e0ad3d6075af6dd1d275419ca8ce2c2bd40a0"
RUNNER = "tools/prepare_backing_adapter_receipts.py"
VERIFIER = "tools/verify_backing_adapter_preimages.py"
COMPOSE = "tools/compose_backing_adapter.py"
GPU = "crates/victory-gpu/src/"
OUTPUTS = {
    GPU + "backing_identity.rs": ("4de0938828ac1514edb15bfe9c72e71e199f7072", 16210),
    GPU + "backing_retirement.rs": ("f615531978ec7e293329cc13ff52a22c1ec97c01", 21250),
    GPU + "lib.rs": ("af49745232e3d101f972b52b055d75b596ec4f60", 2479),
}
PREP_MARKER = "MATCHED_LINUX_PREPARATION_ONLY; no adapter, native build or gameplay proof"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, expected):
    require(path.resolve(strict=True) == path and path.is_file(), "redirected input")
    data = path.read_bytes()
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    require(hashlib.sha1(header + data).hexdigest() == expected, "script blob mismatch")


def expected_stdout(apply):
    rows = [f"{name} blob={oid} bytes={size}" for name, (oid, size) in sorted(OUTPUTS.items())]
    rows.append("COMPOSITION_APPLIED_ONLY" if apply else "COMPOSITION_DRY_RUN_ONLY")
    return ("\n".join(rows) + "\n").encode("ascii")


def verify_before(rows, digest):
    require(len(rows) == 192 and digest(rows) == PREPARED_DIGEST,
            "prepared inventory differs from accepted #166 receipt")
    require(all(name not in rows for name in OUTPUTS if name != GPU + "lib.rs"),
            "new destination already exists")


def verify_after(before, after, root):
    require(len(after) == 194, "composed inventory count mismatch")
    delta = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    require(delta == set(OUTPUTS), "unexpected composition delta")
    for name, (oid, size) in OUTPUTS.items():
        require(after[name][:2] == ("100644", oid), "output mode/blob mismatch")
        require((root / name).stat().st_size == size, "output size mismatch")


def run(base, fixtures, preparation, composer, witness, scratch):
    require(sys.platform.startswith("linux"), "Linux receipt only")
    roots = tuple(p.resolve(strict=True) for p in (base, fixtures, preparation, composer, witness))
    base, fixtures, preparation, composer, witness = roots
    scratch = scratch.parent.resolve(strict=True) / scratch.name
    require(not scratch.exists() and not scratch.is_symlink(), "scratch already exists")
    all_roots = roots + (scratch,)
    for i, a in enumerate(all_roots):
        for b in all_roots[i+1:]:
            require(a != b and a not in b.parents and b not in a.parents, "overlapping roots")
    pin(preparation / RUNNER, "1afce0897c395177763ad6df3ce4e39689d49937")
    pin(preparation / VERIFIER, "ca312433cc4519ad24a7b5ea12653f8e5b944d18")
    pin(composer / COMPOSE, "4fe69c2522b8da4504e089c351c7dfb19b5bd59b")
    prior = runpy.run_path(str(preparation / RUNNER))
    env = prior["controlled_env"]()
    inventory, digest, clean, tree = (prior[k] for k in ("inventory", "digest", "clean_checkout", "git_tree"))
    pins = (BASE, FIXTURE, PREPARATION, COMPOSER, WITNESS)
    initial = [clean(root, env, head) for root, head in zip(roots, pins, strict=True)]
    result = subprocess.run([sys.executable, "-I", str(preparation / RUNNER),
                             str(base), str(fixtures), str(preparation / VERIFIER), str(scratch)],
                            cwd=preparation, env=env, check=True, stdout=subprocess.PIPE)
    lines = result.stdout.decode("utf-8").splitlines()
    require(lines.count(PREP_MARKER) == 1 and lines[-1] == PREP_MARKER, "preparation marker mismatch")
    require(lines.count("Patched source prepared; compilation not attempted.") == 2,
            "builder marker mismatch")
    print(result.stdout.decode("utf-8"), end="")
    targets = (scratch / "first", scratch / "second")
    before = [inventory(t) for t in targets]
    raw = [tree(t, env, UPSTREAM) for t in targets]
    require(before[0] == before[1] and raw[0] == raw[1], "paired preparation differs")
    after = []
    for i, target in enumerate(targets):
        verify_before(before[i], digest)
        cmd = [sys.executable, "-I", str(composer / COMPOSE), str(base), str(target),
               str(fixtures), str(witness)]
        dry = subprocess.check_output(cmd, env=env, cwd=composer)
        require(dry == expected_stdout(False), "dry-run receipt mismatch")
        require(inventory(target) == before[i], "dry-run changed inventory")
        applied = subprocess.check_output(cmd + ["--apply"], env=env, cwd=composer)
        require(applied == expected_stdout(True), "apply receipt mismatch")
        after.append(inventory(target))
        verify_after(before[i], after[i], target)
        print(f"arm={i+1}\n" + dry.decode("ascii") + applied.decode("ascii"), end="")
    for i, target in enumerate(targets):
        require(tree(target, env, UPSTREAM) == raw[i], "upstream tree changed")
        require(inventory(target) == after[i], "final arm inventory changed")
        verify_after(before[i], after[i], target)
    require(after[0] == after[1], "paired composed inventories differ")
    require([clean(root, env, head) for root, head in zip(roots, pins, strict=True)] == initial,
            "input checkout changed")
    print(f"composed_inventory={digest(after[0])} entries={len(after[0])}")
    for name, (mode, oid, sha256) in sorted(after[0].items()):
        print("composed_leaf=" + json.dumps([name, mode, oid, sha256], ensure_ascii=True, separators=(",", ":")))
    print("MATCHED_LINUX_COMPOSITION_ONLY; no native build or gameplay proof")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "fixtures", "preparation", "composer", "witness", "scratch"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        run(args.base, args.fixtures, args.preparation, args.composer, args.witness, args.scratch)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"paired composition refused ({type(exc).__name__}); discard scratch", file=sys.stderr)
        if isinstance(exc, ValueError):
            print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
