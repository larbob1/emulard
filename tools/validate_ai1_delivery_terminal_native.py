# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated B build gate; no production caller or title execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
BASE = "08472987ffee011796d48d7c90114439a6a68908"
UPSTREAM = "51700c6d43a3507fa65e50fe4bb64074ce706cd4"
FIXTURE = "ba754cae4478275ffc6e1450aba5586f66bef9e3"
RUNNER = "db8a5ce6c2b283b7c3cc4ba5530924ab5b0ad640"
CORRECTION = "a213d63528ce95dc5fc80f6a699449a0c89e8186"
TARGET = "x86_64-pc-windows-msvc"
TOOLCHAIN = "1.98.1-" + TARGET
CORE = "tools/prepare_ai6_delivery_terminal_preview.py"
NATIVE = "tools/prepare_ai6_delivery_terminal_native.py"
PARENT = "tools/run_delivery_terminal.py"
SELF = "tools/validate_ai1_delivery_terminal_native.py"
WORKFLOW = ".github/workflows/ai1-delivery-terminal-native.yml"
BUILDER = "tools/build_runtime.py"
LIB = "crates/victory-gpu/src/lib.rs"
MODULE = "crates/victory-gpu/src/delivery_terminal.rs"
PINS = {
    CORE: (CORRECTION, "cf515100854512744794ecb712f7b1d904366ef6"),
    NATIVE: (CORRECTION, "dd51dd2d25ac79ccf9cb1b09af7e10a356a7af0a"),
    "patches/ai6-delivery-terminal-preview.patch": (FIXTURE, "5342aa50c85b607977e25fbcb1fc7c58d4445054"),
    "probes/ai6_delivery_terminal_native.rs": (FIXTURE, "c68ea7d17541a4d5ffc3c5e178016b06299cd1f0"),
    "docs/ai6-delivery-terminal-preview.md": (FIXTURE, "a16125fa1e6d73c0cd5e82086df0423216e25b90"),
    "docs/ai6-delivery-terminal-native.md": (FIXTURE, "66af1985f6c84d37d2e2fa7ea7e05675160d9b76"),
    PARENT: (RUNNER, "1c1df4dcf5dd75784be0a11c8c11edef5ca42e39"),
    BUILDER: (BASE, "31bc201ad006b304542e8b03405c1a9090d76804"),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def env():
    prefixes = ("GIT_", "VICTORY_", "RUST_TEST_", "RUSTC", "RUSTFLAGS",
                "CARGO_", "RUSTUP_", "AI0_", "AI1_", "AI2_", "AI3_",
                "AI4_", "AI5_", "AI6_")
    keep = {"CARGO_HOME", "RUSTUP_HOME"}
    result = {k: v for k, v in os.environ.items()
              if k.upper() in keep or not k.upper().startswith(prefixes)}
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    return result


def run(args, cwd, timeout, capture=False, strict_stderr=False):
    args = [str(a) for a in args]
    try:
        p = subprocess.run(args, cwd=cwd, env=env(), timeout=timeout,
                           capture_output=capture)
    except subprocess.TimeoutExpired as exc:
        print(f"timeout command={args[0]} stdout={exc.stdout!r} stderr={exc.stderr!r}", flush=True)
        raise
    if p.returncode:
        if capture:
            print(f"command failed stdout={p.stdout!r} stderr={p.stderr!r}", flush=True)
        raise subprocess.CalledProcessError(p.returncode, args)
    if strict_stderr:
        if not capture or p.stderr != b"":
            print(f"parent_rejected_stdout={p.stdout!r} parent_rejected_stderr={p.stderr!r}", flush=True)
            raise ValueError("unexpected parent stderr or missing capture")
    return p.stdout if capture else None


def git(root, *args):
    return run(["git", *args], root, 120, capture=True, strict_stderr=True)


def verify_checkout(expected):
    need(re.fullmatch(r"[0-9a-f]{40}", expected), "expected head required")
    need(git(ROOT, "rev-parse", "HEAD").decode().strip() == expected, "wrong candidate head")
    need(git(ROOT, "merge-base", BASE, expected).decode().strip() == BASE, "wrong integration ancestry")
    expected_paths = set(PINS) - {BUILDER} | {SELF, WORKFLOW}
    raw = git(ROOT, "diff", "--name-status", "--no-renames", BASE, expected)
    rows = raw.decode("utf-8").splitlines()
    need(set(rows) == {"A\t" + p for p in expected_paths} and
         len(rows) == len(expected_paths), "unexpected composition delta")
    need(git(ROOT, "status", "--porcelain", "--untracked-files=all") == b"",
         "dirty candidate checkout")
    for path, (ref, pin) in PINS.items():
        observed = git(ROOT, "show", f"{ref}:{path}")
        exact = blob(observed)
        need(exact == pin, "reviewed pin mismatch: " + path)
        need(blob(git(ROOT, "show", f"HEAD:{path}")) == exact, "candidate pin mismatch: " + path)
        need(blob((ROOT / path).read_bytes().replace(b"\r\n", b"\n")) == exact,
             "worktree pin mismatch: " + path)
    print(f"candidate_head={expected} integration={BASE} fixture={FIXTURE} runner={RUNNER} correction={CORRECTION}", flush=True)


def ordinary(path, directory):
    need(path.resolve(strict=True) == path, "noncanonical path")
    for p in (*reversed(path.parents), path):
        info = p.lstat()
        need(not p.is_symlink() and not p.is_junction() and
             not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
             "linked or reparse path")
        if p == path and not directory:
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "nonregular or aliased file")
        else:
            need(stat.S_ISDIR(info.st_mode), "nonordinary directory")
    return path


def path_identity(path, directory):
    info = ordinary(path, directory).lstat()
    need(info.st_ino != 0, "unavailable file identity")
    return info.st_dev, info.st_ino


def sha256(path):
    with ordinary(path, False).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snap(core, runtime, identity):
    need(core.root_identity(runtime) == identity, "runtime identity changed")
    inv = core.inventory(runtime)
    need(core.root_identity(runtime) == identity, "runtime identity changed")
    return inv


def inv_digest(inv):
    return hashlib.sha256(json.dumps(inv, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


PRE = "19b54e622e9ff880de09bb06a349323b71ce348a"
POST = "bfa6093d3df202ef0eca4d855d86bb424cc47f30"
NEW = "912d6f3a972d0ce6067ee31db30069fcb32a6c8a"


def receipt_lines(raw):
    need(len(raw) <= 65536, "oversize preparer stdout")
    normalized = raw.replace(b"\r\n", b"\n")
    need(normalized.endswith(b"\n") and b"\r" not in normalized,
         "invalid preparer newline framing")
    lines = normalized[:-1].decode("ascii", errors="strict").split("\n")
    need(all(line and all(32 <= ord(c) <= 126 for c in line) for line in lines),
         "invalid preparer receipt characters")
    return lines


def preparer_receipts(cmd, phase, warning_check=None):
    # Capture each invocation separately; no provisional line is proof of success.
    def bounded(data):
        return repr((data or b"")[:4096])
    try:
        p = subprocess.run([str(a) for a in cmd], cwd=ROOT, env=env(),
                           timeout=120, capture_output=True)
    except subprocess.TimeoutExpired as exc:
        print(f"preparer_timeout phase={phase} stdout={bounded(exc.stdout)} "
              f"stderr={bounded(exc.stderr)}", flush=True)
        raise
    if p.returncode:
        print(f"preparer_failed phase={phase} exit={p.returncode} "
              f"stdout={bounded(p.stdout)} stderr={bounded(p.stderr)}", flush=True)
        raise subprocess.CalledProcessError(p.returncode, cmd)
    if p.stderr != b"":
        disposition = "rejected" if warning_check is None else "review_pending"
        print(f"preparer_stderr_{disposition} phase={phase} stdout={bounded(p.stdout)} "
              f"stderr={bounded(p.stderr)}", flush=True)
        if warning_check is None:
            raise ValueError("unexpected successful preparer stderr: " + phase)
        warning_check(p.stderr)
    try:
        return receipt_lines(p.stdout)
    except (ValueError, UnicodeError):
        print(f"preparer_malformed phase={phase} stdout={bounded(p.stdout)} "
              f"stderr={bounded(p.stderr)}", flush=True)
        raise


def require_receipts(actual, alternatives, phase):
    if sum(actual == expected for expected in alternatives) != 1:
        print(f"preparer_rejected phase={phase} "
              f"stdout={repr(chr(10).join(actual)[:4096])}", flush=True)
        raise ValueError("unexpected preparer receipt sequence: " + phase)
    for line in actual:
        print(line, flush=True)


def receipt_child_controls():
    # Actual isolated Python children, no runtime or fixture inputs.
    cases = [
        ("lf", b"control\n", b"", 0, ["control"]),
        ("crlf", b"control\r\n", b"", 0, ["control"]),
        ("stderr", b"control\n", b"unexpected diagnostic\n", 0, ValueError),
        ("warning", b"control\n", b"warning: unexpected\n", 0, ValueError),
        ("whitespace-stderr", b"control\n", b"\n", 0, ValueError),
        ("oversize-stderr", b"control\n", b"x" * 65537, 0, ValueError),
        ("nonzero", b"control\n", b"failure\n", 1, subprocess.CalledProcessError),
        ("missing-lf", b"control", b"", 0, ValueError),
        ("bare-cr", b"control\rcontrol\n", b"", 0, ValueError),
        ("nonascii", b"\xff\n", b"", 0, UnicodeError),
        ("oversize-stdout", b"x" * 65537 + b"\n", b"", 0, ValueError),
    ]
    accepted = rejected = 0
    for name, stdout, stderr, status, expected in cases:
        # Keep child command small on Windows, including oversize controls.
        def expression(data):
            if len(data) > 1024:
                return repr(data[:1]) + "*" + str(len(data) - int(data.endswith(b"\n"))) + (
                    "+b'\\n'" if data.endswith(b"\n") else "")
            return repr(data)
        program = ("import sys; sys.stdout.buffer.write(" + expression(stdout) +
                   "); sys.stderr.buffer.write(" + expression(stderr) +
                   "); sys.exit(" + str(status) + ")")
        try:
            result = preparer_receipts([sys.executable, "-B", "-c", program],
                                       "self-check:" + name)
        except (ValueError, UnicodeError, subprocess.CalledProcessError) as exc:
            need(isinstance(expected, type) and type(exc) is expected
                 or expected is UnicodeError and isinstance(exc, UnicodeError),
                 "wrong child control rejection: " + name)
            rejected += 1
        else:
            need(isinstance(expected, list) and result == expected,
                 "unexpected child control acceptance: " + name)
            accepted += 1
    need((accepted, rejected) == (2, 9), "child control totals")
    print("preparer_child_controls accepted=2 rejected=9; synthetic child processes", flush=True)


def bound_bytes(runtime, inv, name):
    path = ordinary(runtime / name, False)
    identity = path_identity(path, False)
    data = path.read_bytes()
    need(path_identity(path, False) == identity and
         inv.get(name) == ("file", hashlib.sha256(data).hexdigest()),
         "receipt bytes not bound to snapshot: " + name)
    return data


def newline_meta(data):
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n") - crlf
    bare = data.count(b"\r") - crlf
    need(not bare and not (crlf and lf), "mixed or bare CR in receipt bytes")
    return hashlib.sha256(data).hexdigest(), blob(data.replace(b"\r\n", b"\n")), crlf, lf, bare


def raw_line(stage, name, data):
    raw, canonical, crlf, lf, bare = newline_meta(data)
    return (f"newline stage={stage} path={name} raw_sha256={raw} "
            f"canonical_blob={canonical} crlf={crlf} lf={lf} bare_cr={bare}")


def inv_line(stage, inv):
    return f"inventory stage={stage} entries={len(inv)} raw_sha256={inv_digest(inv)}"


def attr_lines(runtime, names=(LIB, MODULE)):
    fields = git(runtime, "check-attr", "-z", "text", "eol", "--", *names).split(b"\0")
    need(len(fields) == 6 * len(names) + 1 and fields[-1] == b"", "attribute framing")
    observed = {}
    for i in range(0, len(fields) - 1, 3):
        name, attr, val = fields[i:i+3]
        key = (name, attr)
        need(key not in observed and re.fullmatch(rb"[A-Za-z0-9_-]{1,32}", val),
             "attribute value or duplicate")
        observed[key] = val.decode("ascii")
    need(set(observed) == {(name.encode("ascii"), attr) for name in names
                           for attr in (b"text", b"eol")}, "attribute key set")
    return [f"attributes path={name} text={observed[name.encode('ascii'), b'text']} "
            f"eol={observed[name.encode('ascii'), b'eol']}" for name in names]


# Only exact paths observed in #160 run46289947942 core:apply.
CORE_WARNING_PATHS = (
    "crates/victory-gpu/src/inplace.rs",
    "crates/victory-gpu/src/pipeline/library.rs",
    "crates/victory-gpu/src/pipeline/make.rs",
    "crates/victory-gpu/src/queue.rs",
    "crates/victory-gpu/src/shadow.rs",
    "crates/victory-gpu/src/texture.rs",
    "crates/victory-gpu/src/watch.rs",
    "crates/victory-hle/src/modules/dstorage.rs",
    "crates/victory-hle/src/modules/xmem.rs",
)


def warning_line(name):
    return (f"warning: in the working copy of '{name}', CRLF will be replaced by LF "
            "the next time Git touches it")


def core_warning_paths(raw):
    need(0 < len(raw) <= 4096 and b"\r" not in raw, "warning length or non-LF framing")
    lines = receipt_lines(raw)
    allowed = {warning_line(name): name for name in CORE_WARNING_PATHS}
    need(len(lines) <= len(allowed) and len(set(lines)) == len(lines) and
         all(line in allowed for line in lines), "unexpected or duplicate core warning")
    return {allowed[line] for line in lines}


def warning_parser_controls():
    first, second = CORE_WARNING_PATHS[:2]
    row = warning_line(first).encode("ascii")
    row2 = warning_line(second).encode("ascii")
    cases = [
        (row + b"\n", {first}),
        (row + b"\n" + row2 + b"\n", {first, second}),
        (row + b"\r\n" + row2 + b"\r\n", None),
        (row + b"\n" + row2 + b"\r\n", None),
        (row + b"\n" + row + b"\n", None),
        (row + b"\nerror: unrelated\n", None),
        (warning_line(LIB).encode("ascii") + b"\n", None),
        (row.replace(b"CRLF", b"LF") + b"\n", None),
        (row, None),
        (row + b"\n\n", None),
        (b"", None),
        (b"x" * 4097, None),
    ]
    accepted = rejected = 0
    for raw, expected in cases:
        try:
            result = core_warning_paths(raw)
        except (ValueError, UnicodeError):
            need(expected is None, "unexpected warning parser rejection")
            rejected += 1
        else:
            need(expected is not None and result == expected, "unexpected warning parser acceptance")
            accepted += 1
    need((accepted, rejected) == (2, 10), "warning parser control totals")
    print("core_warning_controls accepted=2 rejected=10; synthetic framing only", flush=True)


def warning_baseline(runtime, before):
    attrs = dict(zip(CORE_WARNING_PATHS, attr_lines(runtime, CORE_WARNING_PATHS), strict=True))
    return {name: (bound_bytes(runtime, before, name), attrs[name]) for name in CORE_WARNING_PATHS}


def diff_check(runtime):
    p = subprocess.run(["git", "diff", "--check"], cwd=runtime, env=env(),
                       timeout=120, capture_output=True)
    print(f"diff_check exit={p.returncode} stdout={p.stdout[:4096]!r} "
          f"stderr={p.stderr[:4096]!r}", flush=True)
    need(p.returncode == 0 and p.stdout == b"", "diff check exit or stdout")
    return p.stderr


def require_warning_set(observed, expected, phase):
    need(phase in ("native:apply", "final:diff"), "warning set phase not permitted")
    need(observed == expected, "warning set differs from accepted core apply: " + phase)


def warning_set_controls():
    first, second = CORE_WARNING_PATHS[:2]
    one, two = {first}, {first, second}
    accepted = rejected = 0
    for phase in ("native:apply", "final:diff"):
        for observed, expected, valid in (
            (set(), set(), True),
            (one, one, True),
            (two, two, True),
            (set(), one, False),
            (one, set(), False),
            (one, two, False),
            (two, one, False),
            ({second}, one, False),
        ):
            try:
                require_warning_set(observed, expected, phase)
            except ValueError:
                need(not valid, "unexpected warning set refusal")
                rejected += 1
            else:
                need(valid, "unexpected warning set acceptance")
                accepted += 1
    need((accepted, rejected) == (6, 10), "warning set control totals")
    print("warning_set_controls accepted=6 rejected=10; synthetic set policy", flush=True)


def check_warnings(raw, runtime, core, identity, before, evidence, phase,
                   expected=None):
    need(phase in ("core:apply", "native:apply", "final:diff"),
         "warning phase not permitted")
    warned = core_warning_paths(raw)
    if phase != "core:apply":
        require_warning_set(warned, expected, phase)
    after = snap(core, runtime, identity)
    attrs = dict(zip(CORE_WARNING_PATHS, attr_lines(runtime, CORE_WARNING_PATHS), strict=True))
    for name in warned:
        data, old_attr = evidence[name]
        _, _, crlf, lf, bare = newline_meta(data)
        need(crlf > 0 and lf == bare == 0 and
             old_attr == f"attributes path={name} text=auto eol=lf",
             "warning lacks uniform CRLF/attribute evidence: " + name)
        need(attrs[name] == old_attr and before[name] == after.get(name) and
             bound_bytes(runtime, after, name) == data, "warned path changed: " + name)
    # Independently reproduce exact diagnostic bytes, not historical attribution.
    need(diff_check(runtime) == raw, "warning replay bytes differ")
    need(snap(core, runtime, identity) == after and
         attr_lines(runtime, CORE_WARNING_PATHS) == list(attrs.values()),
         "warning replay changed source or attributes")
    for name in sorted(warned):
        print(f"warning_reproduced path={name} scope=provisional-{phase}", flush=True)
    return warned


def warning_replay_controls(core):
    # Real Git, disposable title-free checkout. Only root pin is replaced by a
    # toy identity adapter; actual inventory, attr, byte and replay code runs.
    class Toy:
        inventory = staticmethod(core.inventory)
        root_identity = staticmethod(lambda root: (path_identity(root, True),
                                                    path_identity(root / ".git", True)))

    with tempfile.TemporaryDirectory(prefix="ai1-warning-control-") as tmp:
        root = Path(tmp).resolve(strict=True)
        git(root, "init", "-q", "--template=")
        git(root, "config", "core.autocrlf", "false")
        git(root, "config", "core.safecrlf", "warn")
        (root / ".gitattributes").write_bytes(b"*.rs text=auto eol=lf\n")
        for name in CORE_WARNING_PATHS:
            p = root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"a\nb\n")
        selected = root / "selected.rs"
        selected.write_bytes(b"old\n")
        git(root, "add", "--", ".")
        first, second = CORE_WARNING_PATHS[:2]
        p, q = root / first, root / second
        ident = Toy.root_identity(root)

        def baseline():
            inv = snap(Toy, root, ident)
            return inv, warning_baseline(root, inv)

        def witness(raw, inv, evidence, phase, expected=None):
            return check_warnings(raw, root, Toy, ident, inv, evidence, phase, expected)

        def reject(label, call):
            try:
                call()
            except ValueError:
                print("warning_control rejected=" + label, flush=True)
            else:
                raise ValueError("unexpected warning control acceptance: " + label)

        p.write_bytes(b"a\r\nb\r\n")
        q.write_bytes(b"a\r\nb\r\n")
        inv, evidence = baseline()
        selected.write_bytes(b"new\n")
        raw = diff_check(root)
        wanted = {first, second}
        need(witness(raw, inv, evidence, "core:apply") == wanted, "positive replay")
        need(witness(raw, inv, evidence, "native:apply", wanted) == wanted, "native replay")
        need(witness(raw, inv, evidence, "final:diff", wanted) == wanted, "final replay")
        reject("dry-phase", lambda: witness(raw, inv, evidence, "core:dry"))
        reject("later-unestablished", lambda: witness(raw, inv, evidence, "native:apply", set()))
        reject("reordered", lambda: witness(b"\n".join(reversed(raw.splitlines())) + b"\n",
                                           inv, evidence, "core:apply"))
        reject("missing-path", lambda: witness(raw.splitlines()[0] + b"\n",
                                              inv, evidence, "core:apply"))
        p.write_bytes(b"x\r\nb\r\n")
        reject("changed-bytes", lambda: witness(raw, inv, evidence, "core:apply"))
        p.write_bytes(b"a\r\nb\n")
        mixed_inv, mixed_evidence = baseline()
        reject("mixed", lambda: witness(raw, mixed_inv, mixed_evidence, "core:apply"))
        p.write_bytes(b"a\r\nb\rc\r\n")
        bare_inv, bare_evidence = baseline()
        reject("bare-cr", lambda: witness(raw, bare_inv, bare_evidence, "core:apply"))
        p.write_bytes(b"a\r\nb\r\n")
        (root / ".gitattributes").write_bytes(b"*.rs text eol=lf\n")
        reject("changed-attributes", lambda: witness(raw, inv, evidence, "core:apply"))
        (root / ".gitattributes").write_bytes(b"*.rs text=auto eol=lf\n")
        selected.write_bytes(b"new \n")
        reject("whitespace", lambda: witness(raw, inv, evidence, "core:apply"))
        print("warning_replay_controls accepted=3 rejected=9; disposable Git only", flush=True)


def core_prefix(before, original, attrs):
    need(newline_meta(original)[1] == PRE, "wrong baseline canonical LIB")
    return [inv_line("baseline", before), *attrs, raw_line("before", LIB, original)]


def core_apply_alternatives(before, after, original, post, module, attrs):
    prefix = core_prefix(before, original, attrs)
    need(newline_meta(post)[1] == POST and newline_meta(module)[1] == NEW and
         b"\r" not in module, "wrong core postimage pins or module newlines")
    canonical = original.replace(b"\r\n", b"\n")
    # Candidate lengths are derived from exact bytes, not observed transient lengths.
    candidates = dict.fromkeys((canonical, canonical.replace(b"\n", b"\r\n")))
    alternatives = []
    for reverse in candidates:
        need(len(reverse) - reverse.count(b"\r\n") == len(canonical),
             "invalid inverse length")
        changed = reverse != original
        reverse_inv = dict(before)
        reverse_inv[LIB] = ("file", hashlib.sha256(reverse).hexdigest())
        rows = [*prefix, raw_line("forward", LIB, post),
                raw_line("forward", MODULE, module), inv_line("forward", after),
                inv_line("reverse", reverse_inv), f"inverse_delta count={int(changed)}"]
        if changed:
            rows.append(f"inverse_delta path={json.dumps(LIB, ensure_ascii=True)} "
                        f"before={before[LIB]!r} after={reverse_inv[LIB]!r}")
        rows.append(raw_line("reverse", LIB, reverse))
        if changed:
            rows.append(raw_line("restored", LIB, original))
        rows.extend(["inverse_outcome=" + ("restored" if changed else "noop"),
                     inv_line("inverse_complete", before),
                     raw_line("reapply", LIB, post), raw_line("reapply", MODULE, module),
                     inv_line("reapply", after),
                     "Applied preview; exact two-path inventory delta, inverse and reapply verified"])
        alternatives.append(rows)
    return alternatives


def prepare(runtime, core):
    run([sys.executable, "-B", ROOT / BUILDER, runtime, "--paired-wave-refresh"], ROOT, 900)
    ordinary(runtime, True)
    identity = core.root_identity(runtime)
    before = snap(core, runtime, identity)
    original = bound_bytes(runtime, before, LIB)
    attrs = attr_lines(runtime)
    need(snap(core, runtime, identity) == before, "baseline changed while reading receipts")
    old = before
    core_warned = set()
    for path, delta in ((CORE, {LIB, MODULE}), (NATIVE, {MODULE})):
        cmd = [sys.executable, "-B", ROOT / path, runtime]
        dry = preparer_receipts(cmd, path + ":dry")
        need(snap(core, runtime, identity) == old, "preparer dry changed source")
        if path == CORE:
            need(attr_lines(runtime) == attrs, "attributes changed during dry")
            require_receipts(dry, [core_prefix(before, original, attrs) +
                                  ["Dry check: exact pins, full inventory/status scan unchanged"]],
                             path + ":dry")
        else:
            require_receipts(dry, [["Dry check: exact native fixture pre/post pins and unchanged inventory"]],
                             path + ":dry")
        warning_evidence = warning_baseline(runtime, old)
        need(snap(core, runtime, identity) == old, "apply warning baseline drift")
        phase = "core:apply" if path == CORE else "native:apply"
        observed_warnings = set()

        def warning_check(raw):
            observed_warnings.update(check_warnings(raw, runtime, core, identity, old,
                                                    warning_evidence, phase, core_warned))

        applied = preparer_receipts(cmd + ["--apply"], path + ":apply", warning_check)
        new = snap(core, runtime, identity)
        changed = {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
        need(changed == delta and old.keys() <= new.keys(), "unexpected preparer delta")
        if path == CORE:
            need(set(new) - set(old) == {MODULE}, "unexpected added path")
            post = bound_bytes(runtime, new, LIB)
            module = bound_bytes(runtime, new, MODULE)
            need(attr_lines(runtime) == attrs and snap(core, runtime, identity) == new,
                 "core receipt snapshot or attributes changed")
            require_receipts(applied, core_apply_alternatives(before, new, original, post, module, attrs),
                             path + ":apply")
            core_warned = observed_warnings.copy()
        else:
            require_warning_set(observed_warnings, core_warned, "native:apply")
            need(old.keys() == new.keys(), "native added unexpected path")
            require_receipts(applied, [["Applied native fixture: exact one-path inventory delta and inverse/reapply"]],
                             path + ":apply")
        need(blob(bound_bytes(runtime, new, LIB).replace(b"\r\n", b"\n")) == POST, "lib pin")
        print(f"preparation_receipt path={path} changed={len(changed)} entries={len(new)} "
              f"inventory_sha256={inv_digest(new)}", flush=True)
        old = new
    need(blob(bound_bytes(runtime, old, MODULE)) == "88abde5c80dab3a95de9e9c2986c3b17dc51185f",
         "final module pin")
    need(git(runtime, "rev-parse", "HEAD").decode().strip() == UPSTREAM, "wrong upstream")
    final_evidence = warning_baseline(runtime, old)
    need(snap(core, runtime, identity) == old, "final warning baseline drift")
    final_stderr = diff_check(runtime)
    final_warned = set()
    if final_stderr:
        final_warned = check_warnings(final_stderr, runtime, core, identity, old,
                                      final_evidence, "final:diff", core_warned)
    require_warning_set(final_warned, core_warned, "final:diff")
    need(snap(core, runtime, identity) == old and
         warning_baseline(runtime, old) == final_evidence,
         "source or attributes changed after preparation")
    return identity, old


def cargo(runtime, *args, timeout=120):
    return run(["rustup", "run", TOOLCHAIN, "cargo", *args], runtime, timeout, capture=True)


def package_identity(runtime):
    rust = run(["rustup", "run", TOOLCHAIN, "rustc", "-vV"], runtime, 120, capture=True).decode("ascii")
    need("release: 1.98.1" in rust.splitlines() and ("host: " + TARGET) in rust.splitlines(),
         "wrong compiler identity")
    version = cargo(runtime, "--version").decode("ascii").strip()
    need(re.fullmatch(r"cargo 1\.98\.1(?: .*)?", version), "wrong Cargo version")
    meta = json.loads(cargo(runtime, "metadata", "--locked", "--no-deps", "--format-version", "1"))
    expected_manifest = runtime / "crates/victory-gpu/Cargo.toml"
    found = [p for p in meta["packages"] if p["name"] == "victory-gpu" and
             Path(p["manifest_path"]).resolve(strict=True) == expected_manifest]
    need(len(found) == 1 and found[0]["id"] in meta["workspace_members"], "GPU package identity")
    targets = [t for t in found[0]["targets"] if t["name"] == "victory_gpu" and
               t["kind"] == ["lib"] and t["test"] is True and
               Path(t["src_path"]).resolve(strict=True) == runtime / LIB]
    need(len(targets) == 1, "GPU library target identity")
    print(f"toolchain={TOOLCHAIN} target={TARGET} cargo={version} rustc={rust!r}", flush=True)
    return found[0]["id"], targets[0]


def select_artifact(raw, package, target, output, profile):
    objects = [json.loads(line) for line in raw.splitlines()]
    finished = [o for o in objects if o.get("reason") == "build-finished"]
    need(len(finished) == 1 and finished[0].get("success") is True, "missing successful Cargo finish")
    found = [o for o in objects if o.get("reason") == "compiler-artifact" and
             o.get("package_id") == package and o.get("target") == target and
             o.get("profile", {}).get("test") is True and o.get("executable")]
    need(len(found) == 1 and found[0].get("fresh") is False, "expected one freshly built GPU test artifact")
    need("diagnostics" in found[0].get("features", []), "diagnostics not compiled")
    binary = ordinary(Path(found[0]["executable"]), False)
    expected_dir = output / TARGET / profile
    need(expected_dir in binary.parents and binary.suffix.lower() == ".exe", "wrong profile artifact root")
    return binary


def build(runtime, output, profile, package, target, inventory_pin):
    need(not output.exists(), "output root already exists")
    output.mkdir()
    ordinary(output, True)
    args = ["test", "--locked", "-p", "victory-gpu", "--lib", "--features", "diagnostics",
            "--target", TARGET, "--target-dir", str(output), "--no-run", "--message-format=json"]
    if profile == "release":
        args.append("--release")
    raw = cargo(runtime, *args, timeout=2400)
    exe = select_artifact(raw, package, target, output, profile)
    identity = sha256(exe)
    print("build_receipt " + json.dumps({"profile": profile, "package": package,
          "target": TARGET, "toolchain": TOOLCHAIN, "args": args, "executable": str(exe),
          "sha256": identity, "prepared_inventory_sha256": inventory_pin}, sort_keys=True), flush=True)
    return exe, identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    ns = parser.parse_args()
    need(sys.platform == "win32" and sys.version_info >= (3, 12), "Windows Python 3.12+ required")
    verify_checkout(ns.expected_head)
    receipt_child_controls()
    warning_parser_controls()
    warning_set_controls()
    sys.dont_write_bytecode = True
    import prepare_ai6_delivery_terminal_preview as core
    warning_replay_controls(core)
    run([sys.executable, "-B", ROOT / PARENT, "--self-check"], ROOT, 120)
    with tempfile.TemporaryDirectory(prefix="ai1-delivery-terminal-") as tmp:
        owned = Path(tmp).resolve(strict=True)
        ordinary(owned, True)
        need(ROOT not in owned.parents and owned not in ROOT.parents and ROOT != owned,
             "scratch root overlaps candidate")
        owned_id = path_identity(owned, True)
        runtime = owned / "runtime"
        identity, prepared = prepare(runtime, core)
        runtime_id = path_identity(runtime, True)
        need(runtime.parent.samefile(owned) and runtime_id != owned_id,
             "runtime root identity overlap")
        pin = inv_digest(prepared)
        package, target = package_identity(runtime)
        need(snap(core, runtime, identity) == prepared, "metadata changed source")
        receipts = []
        for profile in ("debug", "release"):
            output = owned / profile
            exe, digest = build(runtime, output, profile, package, target, pin)
            need(snap(core, runtime, identity) == prepared, "build changed source")
            root_id = path_identity(output, True)
            exe_id = path_identity(exe, False)
            need(output.parent.samefile(owned) and root_id not in (owned_id, runtime_id),
                 "output root identity overlap")
            need(all(not output.samefile(r[1]) and not exe.samefile(r[2]) for r in receipts),
                 "aliased profile roots or executables")
            receipts.append((profile, output, exe, digest, root_id, exe_id))
        receipt = {"owned": owned_id, "runtime": runtime_id}
        for profile, _, _, _, root_id, exe_id in receipts:
            receipt[profile + "_root"] = root_id
            receipt[profile + "_exe"] = exe_id
        need(len(set(receipt.values())) == 6, "aliased build identities")
        args = [sys.executable, "-B", ROOT / PARENT, "--runtime", runtime,
                "--identity-receipt", json.dumps(receipt, sort_keys=True)]
        for profile, output, exe, digest, _, _ in receipts:
            args.extend(["--" + profile, exe, "--" + profile + "-root", output,
                         "--" + profile + "-sha256", digest])
        def verify_identities():
            need(path_identity(owned, True) == owned_id and
                 path_identity(runtime, True) == runtime_id and runtime.parent.samefile(owned),
                 "owned/runtime root changed")
            for _, output, exe, digest, root_id, exe_id in receipts:
                need(path_identity(output, True) == root_id and output.parent.samefile(owned),
                     "profile root changed")
                need(path_identity(exe, False) == exe_id and sha256(exe) == digest,
                     "executable identity or bytes changed")
        verify_identities()
        print("build_identity_receipt " + json.dumps(receipt, sort_keys=True), flush=True)
        result = run(args, runtime, 540, capture=True, strict_stderr=True)
        print(result.decode("ascii", errors="strict"), end="", flush=True)
        lines = result.decode("ascii").splitlines()
        need(lines.count("parser_controls valid=8 rejected=49; not native receipts") == 1 and
             lines.count("identity_controls valid=4 rejected=7; synthetic filesystem/launch controls") == 1,
             "missing exact parent self-check totals")
        need(lines.count("runner_complete profiles=2 cases=4") == 1 and
             lines[-1] == "runner_complete profiles=2 cases=4", "missing final parent receipt")
        expected = []
        for profile, _, _, digest, _, _ in receipts:
            prefix = f"case_accepted profile={profile} case="
            tail = f" sha256={digest} discovered=221 ignored=8 "
            expected.extend([
                prefix + "prearm" + tail + "exit=0",
                prefix + "terminal" + tail +
                f"exit=0xe6000001 receipt={(0x41364254, 1, 1, 4, 0x434F4D54, 0, 0, 0)}",
                f"profile_complete profile={profile} cases=2",
            ])
        expected.append("runner_complete profiles=2 cases=4")
        observed = [line for line in lines if line.startswith(
            ("case_accepted", "profile_complete", "runner_complete"))]
        need(observed == expected, "wrong accepted case/profile receipts or order")
        verify_identities()
        need(snap(core, runtime, identity) == prepared, "source changed during parent")
        verify_checkout(ns.expected_head)
    print("gate_complete profiles=2 cases=4 scope=isolated-terminal-fixture", flush=True)


if __name__ == "__main__":
    main()
