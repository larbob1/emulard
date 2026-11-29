#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Disposable Windows debug library tests; no title or production executable."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

TOOLCHAIN = "1.98.1-x86_64-pc-windows-msvc"
TARGET = "x86_64-pc-windows-msvc"
BEFORE = "d6c8b1bf8d0ece59f3d57bbfcef97721915349dd8c4ba5bb831335df88a52824"
AFTER = "0a3de64592997b30c355ea8eb20818ce0d3d8e943fe41cf99f2a30f766b29a8c"
BUNDLE = "8399293647b426e0b9ba5d1141988004fadca6b903cff557cb8412e658208c0f"
PINS = {
    "transport_typed_backing_source.py": "375310caa202122e8992a3609fd6968996375fdc",
    "prepare_typed_backing_native.py": "f09e4330e1bae1567033aaab2619ac672101d7f4",
    "backing_adapter_fixture.rs": "ff510b7a598120f8eed904e19dd84cab178f4e11",
}
PREFIX = "backing_retirement::typed_witness_fixture::"
NAMES = [PREFIX + n for n in (
    "typed_refusal_slot_and_normal_retirement",
    "typed_foreign_receiver_and_zero_credit_drain",
    "typed_incomplete_sentinel_and_explicit_revoke",
)]


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def run(args, cwd, env, seconds):
    result = subprocess.run([str(x) for x in args], cwd=cwd, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=seconds)
    if result.returncode:
        print(result.stdout.decode("utf-8", "replace")[-16000:], flush=True)
        print(result.stderr.decode("utf-8", "replace")[-16000:], flush=True)
        raise RuntimeError(f"child failed: {result.returncode}")
    return result.stdout.decode("utf-8", "strict"), result.stderr.decode("utf-8", "replace")


def verify_source(api, source, expected):
    rows = api["inventory"](source)
    require(len(rows) == 194 and api["digest"](rows) == expected, "source identity")
    return rows


def select_exe(stdout, deps):
    candidates = []
    for line in stdout.splitlines():
        event = json.loads(line)
        target = event.get("target", {})
        if (event.get("reason") == "compiler-artifact"
                and target.get("name") == "victory_gpu"
                and target.get("kind") == ["lib"]
                and event.get("profile", {}).get("test") is True
                and event.get("executable")):
            candidates.append(Path(event["executable"]))
    require(len(candidates) == 1, "ambiguous library test artifact")
    exe = candidates[0]
    require(exe.parent == deps and re.fullmatch(r"victory_gpu-[a-f0-9]+\.exe", exe.name),
            "unexpected test executable path")
    return exe


def list_names(text):
    return [line[:-6] for line in text.splitlines() if line.endswith(": test")]


def validate_test(text, name, total):
    lines = text.splitlines()
    require(lines.count("running 1 test") == 1, "wrong selected test count")
    require(lines.count(f"test {name} ... ok") == 1, "missing exact pass")
    summaries = [line for line in lines if line.startswith("test result:")]
    require(len(summaries) == 1 and re.fullmatch(
        rf"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; {total-1} filtered out; finished in [0-9.]+s",
        summaries[0]) is not None, "unexpected test summary")
    return summaries[0]


def main():
    require(os.name == "nt" and sys.flags.isolated and not sys.flags.optimize
            and sys.version_info[:2] == (3, 12), "unexpected runner")
    workspace = Path(os.environ["GITHUB_WORKSPACE"])
    scratch = Path(os.environ["RUNNER_TEMP"]) / "typed-native"
    target_checkout = workspace / "target"
    incoming = workspace / "incoming"
    bundle = incoming / "source.json"
    require(set(incoming.iterdir()) == {bundle} and bundle.is_file()
            and not bundle.is_symlink(), "unexpected bundle layout")
    require(bundle.stat().st_size == 7798752 and sha(bundle.read_bytes()) == BUNDLE,
            "wrong source payload")
    scratch.mkdir(exist_ok=False)
    for name, pin in PINS.items():
        data = subprocess.check_output(["git", "-C", str(target_checkout), "cat-file", "blob", pin])
        require(blob(data) == pin, "helper blob mismatch")
        with (scratch / name).open("xb") as handle:
            handle.write(data)
    api = runpy.run_path(str(scratch / "prepare_typed_backing_native.py"))
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("VICTORY_") and k.upper() not in (
               "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTC_WRAPPER",
               "RUSTC_WORKSPACE_WRAPPER", "CARGO_TARGET_DIR", "RUSTUP_TOOLCHAIN")}
    source = scratch / "source"
    for cmd in (
        [scratch / "transport_typed_backing_source.py", "unpack", bundle, source, "--expected-sha256", BUNDLE],
        [scratch / "prepare_typed_backing_native.py", source, scratch / "backing_adapter_fixture.rs"],
        [scratch / "prepare_typed_backing_native.py", source, scratch / "backing_adapter_fixture.rs", "--apply"],
    ):
        out, err = run([sys.executable, "-I", "-B", *cmd], scratch, env, 180)
        print(out, end="", flush=True)
        require(not err, "source helper stderr")
        expected = AFTER if "--apply" in cmd else BEFORE
        verify_source(api, source, expected)
    print(f"native_source={AFTER} entries=194 bundle={BUNDLE}", flush=True)
    rustc, _ = run(["rustc", "+" + TOOLCHAIN, "-vV"], source, env, 30)
    cargo, _ = run(["cargo", "+" + TOOLCHAIN, "--version"], source, env, 30)
    require("release: 1.98.1" in rustc.splitlines() and f"host: {TARGET}" in rustc.splitlines()
            and cargo.startswith("cargo 1.98.1 "), "toolchain mismatch")
    print(rustc + cargo, end="", flush=True)
    target_dir = scratch / "build"
    command = ["cargo", "+" + TOOLCHAIN, "test", "--locked", "-p", "victory-gpu",
               "--lib", "--target", TARGET, "--target-dir", target_dir,
               "--no-run", "--message-format=json"]
    print("native_build_command=" + json.dumps(list(map(str, command))), flush=True)
    out, err = run(command, source, env, 1200)
    print(err, end="", flush=True)
    exe = select_exe(out, target_dir / TARGET / "debug" / "deps")
    initial = api["read"](exe)
    digest = sha(initial)
    print(f"native_executable={exe.name} profile=debug bytes={len(initial)} sha256={digest}", flush=True)
    verify_source(api, source, AFTER)
    all_text, _ = run([exe, "--list"], source, env, 60)
    ignored_text, _ = run([exe, "--list", "--ignored"], source, env, 60)
    names, ignored = list_names(all_text), list_names(ignored_text)
    require(len(names) == len(set(names)) and len(ignored) == len(set(ignored))
            and set(ignored) <= set(names), "invalid test listing")
    require({n for n in names if n.startswith(PREFIX)} == set(NAMES)
            and set(NAMES) <= set(ignored), "typed tests missing or not ignored")
    print(f"native_discovery total={len(names)} ignored={len(ignored)} typed=3", flush=True)
    for ordinal, name in enumerate(NAMES, 1):
        require(sha(api["read"](exe)) == digest, "binary changed before test")
        args = [exe, "--ignored", "--exact", "--test-threads=1", name]
        out, err = run(args, source, env, 90)
        print(out, end="", flush=True)
        print(err, end="", flush=True)
        summary = validate_test(out, name, len(names))
        require(sha(api["read"](exe)) == digest, "binary changed after test")
        verify_source(api, source, AFTER)
        print("native_case=" + json.dumps({"ordinal": ordinal, "name": name,
              "sha256": digest, "profile": "debug", "summary": summary, "exit": 0}), flush=True)
    print("TYPED_NATIVE_FIXTURES_ONLY cases=3; no production caller or gameplay proof", flush=True)


if __name__ == "__main__":
    main()
