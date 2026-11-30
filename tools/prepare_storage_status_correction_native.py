# SPDX-License-Identifier: GPL-3.0-or-later
"""C0-C3 draft reference preparer. Preview only; no runtime writes or execution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PATH = "crates/victory-hle/src/modules/dstorage.rs"
MANIFEST = "probes/storage_status_correction_manifest.json"
FIXTURE = "probes/storage_status_correction_native.rs"
MANIFEST_BLOB = "8f47fd2c5baeb79e8b06a89af6519978ecbf1148"
EXPECTED_CASES = ["storage_status_correction_c0", "storage_status_correction_c1",
                  "storage_status_correction_c2", "storage_status_correction_c3"]

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def git(path, *args):
    return subprocess.check_output(["git", *args], cwd=path)

def lf(data):
    return data.replace(b"\r\n", b"\n")

def unique(source, before, after):
    if source.count(before) != 1:
        raise ValueError("nonunique exact span")
    return source.replace(before, after, 1)

def preview(source, fixture, manifest):
    if blob(source) != manifest["prepared"] or blob(fixture) != manifest["fixture"]:
        raise ValueError("prepared/fixture identity")
    if manifest["cases"] != EXPECTED_CASES:
        raise ValueError("fixture roster")
    for case in EXPECTED_CASES:
        if fixture.count(("fn " + case + "()").encode()) != 1:
            raise ValueError("fixture case identity")
    original = source.decode("utf-8")
    changed = original
    inverse = []
    for edit in manifest["edits"]:
        before = edit["before"]
        after = (fixture.decode("utf-8").rstrip() + "\n\n" + before
                 if edit.get("insert_fixture") else edit["after"])
        changed = unique(changed, before, after)
        inverse.append((after, before))
    restored = changed
    for before, after in reversed(inverse):
        restored = unique(restored, before, after)
    if restored != original or blob(changed.encode("utf-8")) != manifest["postimage"]:
        raise ValueError("inverse/postimage identity")
    return changed.encode("utf-8")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    target = args.checkout.absolute()
    if target != target.resolve() or target == ROOT or ROOT in target.parents or target in ROOT.parents:
        raise ValueError("separate canonical checkout required")
    if not Path(git(target, "rev-parse", "--show-toplevel").decode().strip()).samefile(target):
        raise ValueError("checkout root required")
    manifest_bytes = lf((ROOT / MANIFEST).read_bytes())
    if blob(manifest_bytes) != MANIFEST_BLOB:
        raise ValueError("manifest identity")
    manifest = json.loads(manifest_bytes)
    if manifest["schema"] != "storage-correction-reference-v1":
        raise ValueError("manifest schema")
    if git(target, "rev-parse", "HEAD").decode().strip() != manifest["upstream"]:
        raise ValueError("pinned upstream")
    if blob(git(ROOT, "show", "HEAD:tools/build_runtime.py")) != manifest["builder"]:
        raise ValueError("builder identity")
    if blob(git(ROOT, "show", "HEAD:tools/apply_disk_worker_perf.py")) != manifest["worker"]:
        raise ValueError("worker preparation identity")
    if blob(git(target, "show", "HEAD:" + PATH)) != manifest["raw"]:
        raise ValueError("raw identity")
    path = target / PATH
    if path.resolve() != path or not path.is_file():
        raise ValueError("nonsymlink prepared source required")
    post = preview(lf(path.read_bytes()), lf((ROOT / FIXTURE).read_bytes()), manifest)
    print(f"raw={manifest['raw']} prepared={manifest['prepared']} fixture={manifest['fixture']} postimage={blob(post)} edits={len(manifest['edits'])} preview_only=1")

if __name__ == "__main__":
    main()
