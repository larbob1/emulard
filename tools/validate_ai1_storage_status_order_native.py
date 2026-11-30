# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated actual storage scheduler status order gate."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
BUILDER = "31bc201ad006b304542e8b03405c1a9090d76804"

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def git(path, *args):
    return subprocess.check_output(["git", *args], cwd=path)

def build(target, output, release, package_id, source_path):
    args = ["cargo", "test", "--locked", "-p", "victory-hle", "--lib", "--features",
            "diagnostics", "--no-run", "--message-format=json", "--target",
            "x86_64-pc-windows-msvc", "--target-dir", str(output)]
    if release:
        args.append("--release")
    try:
        r = subprocess.run(args, cwd=target, capture_output=True, text=True,
                           errors="replace", timeout=2400, env=clean_env())
    except subprocess.TimeoutExpired as exc:
        for label, stream in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            print(label + " (partial compile):", flush=True)
            if stream:
                print(stream.decode("utf-8", errors="replace") if isinstance(stream, bytes) else stream, flush=True)
        raise
    if r.returncode:
        print((r.stdout + "\n" + r.stderr)[-20000:], flush=True)
        raise ValueError("test compile failed")
    artifacts = []
    for line in r.stdout.splitlines():
        obj = json.loads(line)
        if (obj.get("reason") == "compiler-artifact" and obj.get("executable")
                and obj.get("package_id") == package_id
                and obj.get("target", {}).get("name") == "victory_hle"
                and Path(obj.get("target", {}).get("src_path", "")).resolve() == source_path
                and obj.get("profile", {}).get("test") is True):
            artifacts.append(Path(obj["executable"]).resolve())
    if len(artifacts) != 1 or not artifacts[0].is_file() or not artifacts[0].is_relative_to(output.resolve()):
        raise ValueError(f"unexpected test executables: {artifacts}")
    return artifacts[0]

REVIEWED = "9c6b094daca58e3004ef3791badc467d2bb68f91"
PINS = {
    "tools/prepare_storage_status_order_native.py": "ae25d229bd84cafb863d132ddd369e1ab737d023",
    "probes/storage_status_order_native.rs": "169eb272c6b34150dfbbea345a6f21583ca0ec36",
    "docs/storage-status-order-native.md": "2af3522b8fd41a0ad61db35f284d788679e98f91",
    "tools/build_runtime.py": BUILDER,
}
POST = {"crates/victory-hle/src/modules/dstorage.rs": "80c3a6bf8d9424ca756a276aa9edd943f147f6c3"}
MANIFESTS = {
    "crates/victory-hle/Cargo.toml": "a2fa943c5095cfd8256ee3e9a7c5d2a51cde6ac7",
    "Cargo.toml": "4e21b692d66103d990003164b6f1e4f700bc4086",
    "Cargo.lock": "29bab8c72233fbd9552e646c79316bc9439df0d7",
    "rust-toolchain.toml": "080921b01e3424fe578ea90aaea25d16c70af919",
    ".cargo/config.toml": "9741f113e7d9232f8ce681fe876bc3f6105d81ad",
}
CASES = ("B0", "B1", "B2")
NAMES = (
    "modules::dstorage::tests::storage_status_order_b0",
    "modules::dstorage::tests::storage_status_order_b1",
    "modules::dstorage::tests::storage_status_order_b2",
)
RECEIPTS = (
    "storage_status_order mode=0 phases=6 markers=1 page_result=00000000 ordinary_result=00000000 after_page_m0=00000000 m0=00000000 m1=8000000a expected_m0=00000000 expected_m1=8000000a lanes=0 staged=0 released=0",
    "storage_status_order mode=1 phases=6 markers=1 page_result=8007000d ordinary_result=80070026 after_page_m0=80070026 m0=80070026 m1=8000000a expected_m0=8007000d expected_m1=8000000a lanes=0 staged=0 released=0",
    "storage_status_order mode=2 phases=6 markers=2 page_result=00000000 ordinary_result=80070026 after_page_m0=8000000a m0=80070026 m1=00000000 expected_m0=00000000 expected_m1=80070026 lanes=0 staged=0 released=0",
)

def lf(data):
    return data.replace(b"\r\n", b"\n")

def clean_env():
    # Reject ambient build overrides instead of silently certifying an unknown profile.
    explicit = {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC", "RUSTC_WRAPPER",
                "RUSTC_WORKSPACE_WRAPPER", "RUSTUP_TOOLCHAIN", "CARGO_INCREMENTAL",
                "CARGO_BUILD_INCREMENTAL", "CARGO_BUILD_TARGET", "CARGO_BUILD_RUSTC",
                "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER",
                "CARGO_BUILD_RUSTFLAGS"}
    if any(k.upper() in explicit or k.upper().startswith(("CARGO_PROFILE_", "CARGO_TARGET_"))
           for k in os.environ if k.upper() not in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR")):
        raise ValueError("unexpected ambient compiler/profile/target override")
    return {k:v for k,v in os.environ.items()
            if not k.upper().startswith(("VICTORY_", "RUST_TEST_", "AI5_", "AI6_"))
            and k.upper() not in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR")}

def inventory(root):
    result = {}
    def walk(directory):
        for p in sorted(directory.iterdir()):
            rel = p.relative_to(root).as_posix()
            if rel == ".git":
                continue
            if p.is_symlink() or p.is_junction():
                raise ValueError("unexpected link in disposable checkout: " + rel)
            if p.is_dir():
                result[rel] = ("dir",)
                walk(p)
            elif p.is_file():
                with p.open("rb") as f:
                    result[rel] = ("file", hashlib.file_digest(f, "sha256").hexdigest())
            else:
                raise ValueError("unexpected path type: " + rel)
    walk(root)
    return result

def direct(args, target, env):
    try:
        p = subprocess.run(args, cwd=target, env=env, capture_output=True,
                           text=True, errors="replace", timeout=60)
    except subprocess.TimeoutExpired as exc:
        for label, stream in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            print(label + " (partial):", flush=True)
            if stream:
                print(stream.decode("utf-8", errors="replace") if isinstance(stream, bytes) else stream, flush=True)
        raise
    print("stdout:\n" + p.stdout, flush=True)
    print("stderr:\n" + p.stderr, flush=True)
    return p

def verify_case(stdout, stderr, code, case, total):
    if case not in range(len(CASES)) or total < len(CASES):
        raise ValueError("unsupported case or discovery")
    out = stdout.splitlines()
    err = stderr.splitlines()
    if any(re.search(r"\bpanicked at\b|\bthread .* panicked\b", l, re.IGNORECASE) for l in out + err):
        raise ValueError("unexpected panic")
    def framing(line):
        return ("test result:" in line
                or re.search(r"\btest\s+\S+\s+\.\.\.", line)
                or re.match(r"^\s*test\s", line)
                or re.search(r"\brunning\s+\d+\s+tests?\b", line))
    if any(framing(l) for l in err):
        raise ValueError("unexpected libtest framing in stderr")
    frames = [l for l in out if framing(l)]
    name_line = f"test {NAMES[case]} ... ok"
    summary = r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; " + str(total - 1) + r" filtered out; finished in [0-9]+(?:\.[0-9]+)?s"
    if (code != 0 or len(frames) != 3
            or frames[:2] != ["running 1 test", name_line]
            or not re.fullmatch(summary, frames[2])):
        raise ValueError("missing exact normal receipt")
    if any("storage_status_order" in l and l != name_line for l in out):
        raise ValueError("receipt or unexpected name in stdout")
    rows = [l for l in err if "storage_status_order" in l]
    if rows != [RECEIPTS[case]]:
        raise ValueError("missing, duplicate, displaced or incorrect receipt")

def run_exact(exe, target, release, case):
    profile = "release" if release else "debug"
    env = clean_env()
    print(f"profile={profile} case={CASES[case]} executable_sha256={hashlib.sha256(exe.read_bytes()).hexdigest()}", flush=True)
    print("fixture env=all inherited VICTORY_ flags absent", flush=True)
    def discover(ignored):
        args = [str(exe), "--list"] + (["--ignored"] if ignored else [])
        p = direct(args, target, env)
        if p.returncode or any(re.search(
                r"\b\S+: (?:test|benchmark)\b|\b\d+ tests?, \d+ benchmarks?\b|\bpanicked at\b",
                line, re.IGNORECASE) for line in p.stderr.splitlines()):
            raise ValueError("discovery exit or contradictory stderr")
        lines = [l for l in p.stdout.splitlines() if l]
        if not lines:
            raise ValueError("empty discovery")
        m = re.fullmatch(r"(0|[1-9][0-9]*) tests?, (0|[1-9][0-9]*) benchmarks?", lines[-1])
        if not m or int(m[2]) != 0:
            raise ValueError("unexpected discovery summary")
        tests = lines[:-1]
        if len(tests) != int(m[1]) or len(set(tests)) != len(tests) or any(not re.fullmatch(r"\S+: test", l) for l in tests):
            raise ValueError("inconsistent discovery inventory")
        if any(tests.count(n + ": test") != 1 for n in NAMES):
            raise ValueError("missing exact case")
        return set(tests)
    full = discover(False)
    ignored = discover(True)
    if not ignored <= full:
        raise ValueError("ignored discovery not subset of full")
    print(f"discovered_total={len(full)} ignored_total={len(ignored)}", flush=True)
    p = direct([str(exe), NAMES[case], "--exact", "--ignored", "--test-threads=1",
                "--format", "pretty", "--nocapture"], target, env)
    print(f"child_exit case={CASES[case]} code={p.returncode}", flush=True)
    verify_case(p.stdout, p.stderr, p.returncode, case, len(full))
    print(f"accepted case={CASES[case]} exit={p.returncode} kind=normal", flush=True)
    return full, ignored

def main():
    if os.name != "nt":
        raise SystemExit("Windows native execution required")
    subprocess.run(["git", "merge-base", "--is-ancestor", REVIEWED, "HEAD"],
                   cwd=ROOT, check=True)
    expected_delta = {"A\ttools/validate_ai1_storage_status_order_native.py",
                      "A\t.github/workflows/ai1-storage-status-order-native.yml"}
    if set(git(ROOT, "diff", "--name-status", REVIEWED, "HEAD").decode().splitlines()) != expected_delta:
        raise ValueError("registration delta must be exactly two additive paths")
    print("candidate_head=" + git(ROOT, "rev-parse", "HEAD").decode().strip(), flush=True)
    clean_env()
    for path, expected in PINS.items():
        if blob(git(ROOT, "show", f"{REVIEWED}:{path}")) != expected or blob(git(ROOT, "show", f"HEAD:{path}")) != expected or blob(lf((ROOT/path).read_bytes())) != expected:
            raise ValueError("reviewed input identity: " + path)
    with tempfile.TemporaryDirectory(prefix="ai1-storage-status-order-") as tmp:
        owned = Path(tmp).absolute()
        if owned.is_symlink() or owned.is_junction() or not owned.is_dir():
            raise ValueError("unexpected temporary root type")
        canonical = owned.resolve(strict=True)
        if not owned.samefile(canonical) or canonical == ROOT or ROOT in canonical.parents or canonical in ROOT.parents:
            raise ValueError("temporary root identity or overlap")
        target = canonical / "runtime"
        if target.exists() or target.is_symlink() or target.is_junction():
            raise ValueError("runtime child must be absent")
        subprocess.run([sys.executable, str(ROOT / "tools/build_runtime.py"), str(target),
                        "--paired-wave-refresh"], check=True, timeout=900, env=clean_env())
        if (target.is_symlink() or target.is_junction() or not target.is_dir()
                or target.resolve(strict=True) != target or not owned.samefile(canonical)
                or not target.parent.samefile(canonical)):
            raise ValueError("runtime child identity")
        if git(target, "rev-parse", "HEAD").decode().strip() != UPSTREAM:
            raise ValueError("upstream identity")
        before = inventory(target)
        for path, expected in MANIFESTS.items():
            if blob(git(target, "show", f"HEAD:{path}")) != expected or blob(lf((target/path).read_bytes())) != expected:
                raise ValueError("raw/prepared manifest identity: " + path)
            print(f"manifest={path} raw={expected} prepared={expected}", flush=True)
        cmd = [sys.executable, str(ROOT / "tools/prepare_storage_status_order_native.py"), str(target)]
        subprocess.run(cmd, check=True, timeout=120, env=clean_env())
        if inventory(target) != before:
            raise ValueError("dry run changed checkout")
        subprocess.run(cmd + ["--apply"], check=True, timeout=120, env=clean_env())
        after = inventory(target)
        if before.keys() != after.keys() or {k for k in before if before[k] != after[k]} != set(POST):
            raise ValueError("unexpected full checkout delta")
        for path, expected in POST.items():
            if blob(lf((target/path).read_bytes())) != expected:
                raise ValueError("actual postimage identity: " + path)
        print(f"inventory_entries={len(before)} changed=1 upstream={UPSTREAM}", flush=True)
        subprocess.run(["git", "diff", "--check"], cwd=target, check=True)
        # Keep all Cargo outputs outside the pinned source tree.
        output = canonical / "build-output"
        if output.exists() or output.is_symlink() or output.is_junction():
            raise ValueError("build output must be absent")
        for command, prefix in ((["rustc", "--version"], "rustc 1.98.1 "),
                                (["cargo", "--version"], "cargo 1.98.1 ")):
            version = subprocess.check_output(command, cwd=target, env=clean_env(),
                                              timeout=120, text=True).strip()
            if not version.startswith(prefix):
                raise ValueError("toolchain version mismatch")
            print(version, flush=True)
        meta = json.loads(subprocess.check_output(
            ["cargo", "metadata", "--locked", "--no-deps", "--format-version", "1"],
            cwd=target, env=clean_env(), timeout=180))
        packages = [p for p in meta["packages"] if p["name"] == "victory-hle"
                    and Path(p["manifest_path"]).resolve() == target / "crates/victory-hle/Cargo.toml"]
        if len(packages) != 1:
            raise ValueError("unexpected HLE package identity")
        package = packages[0]
        source_path = target / "crates/victory-hle/src/lib.rs"
        if len([t for t in package["targets"] if t["name"] == "victory_hle"
                and Path(t["src_path"]).resolve() == source_path and "lib" in t["kind"]]) != 1:
            raise ValueError("unexpected HLE library target")
        if inventory(target) != after:
            raise ValueError("metadata changed prepared source inventory")
        digests = set()
        baseline = None
        for release in (False, True):
            exe = build(target, output, release, package["id"], source_path)
            if inventory(target) != after:
                raise ValueError("compile changed prepared source inventory")
            print(f"profile={'release' if release else 'debug'} executable_bytes={exe.stat().st_size}", flush=True)
            digest = hashlib.sha256(exe.read_bytes()).hexdigest()
            if digest in digests:
                raise ValueError("debug and release executable identities must differ")
            digests.add(digest)
            for case in range(len(CASES)):
                if hashlib.sha256(exe.read_bytes()).hexdigest() != digest:
                    raise ValueError("profile executable changed before case")
                observed = run_exact(exe, target, release, case)
                if baseline is None:
                    baseline = observed
                elif observed != baseline:
                    raise ValueError("discovery changed across cases")
                if hashlib.sha256(exe.read_bytes()).hexdigest() != digest:
                    raise ValueError("profile executable changed after case")
                if inventory(target) != after:
                    raise ValueError("case changed prepared source inventory")
    print("Six exact storage status order normal cases passed.")

if __name__ == "__main__":
    main()
