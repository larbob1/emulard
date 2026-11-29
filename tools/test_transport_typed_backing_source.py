#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Title-free tests of the exact transport helper, not real composition evidence."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        module = runpy.run_path(str(HERE / "transport_typed_backing_source.py"))
        self.api = module["bridge"]()  # Verify the unmodified bridge pin first.
        self.ns = module["pack"].__globals__
        self.entries = sorted([(".gitattributes", b"* -text\n"),
                               ("nested/binary.bin", bytes(range(256))),
                               ("nested/crlf.txt", b"a\r\nb\x00\xff"),
                               ("empty.txt", b"")] +
                              [(f"src/file{i:03}.rs", f"// {i}\n".encode())
                               for i in range(190)])
        self.rows = {name: self.api["row"](data) for name, data in self.entries}
        self.source = self.root / "source"
        self.source.mkdir()
        for name, data in self.entries:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.bundle = self.root / "bundle.json"
        self.dest = self.root / "destination"
        # Only the expected digest is substituted in this in-process model.
        # The production helper on disk and its fixed count are unchanged.
        self.real_expected = self.ns["EXPECTED"]
        self.synthetic_expected = self.api["digest"](self.rows)

    def synthetic(self):
        self.ns["EXPECTED"] = self.synthetic_expected

    def call(self, name, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.ns[name](*args, self.api)
        return out.getvalue().splitlines()

    def refuse_pack(self):
        with self.assertRaises((ValueError, OSError)):
            self.call("pack", self.source, self.bundle)
        self.assertFalse(self.bundle.exists())

    def refuse_unpack(self, payload, digest=None):
        self.bundle.write_bytes(payload)
        with self.assertRaises((ValueError, OSError)):
            self.call("unpack", self.bundle, self.dest,
                      digest if digest is not None else hashlib.sha256(payload).hexdigest())
        self.assertFalse(self.dest.exists())

    def test_real_digest_refuses_synthetic_source(self):
        self.assertNotEqual(self.real_expected, self.synthetic_expected)
        self.refuse_pack()
        self.refuse_unpack(self.ns["encode"](self.entries))

    def test_roundtrip_raw_binary_and_git_exclusion(self):
        self.synthetic()
        git = self.source / ".git"
        git.mkdir()
        (git / "ignored").write_bytes(b"synthetic metadata")
        packed = self.call("pack", self.source, self.bundle)
        payload = self.bundle.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        unpacked = self.call("unpack", self.bundle, self.dest, digest)
        self.assertEqual(packed[-1], "TYPED_SOURCE_PACKED_ONLY")
        self.assertEqual(unpacked[-1], "TYPED_SOURCE_UNPACKED_ONLY")
        self.assertEqual(packed[:2], unpacked[-3:-1])
        actual = [json.loads(line.split("=", 1)[1]) for line in unpacked[:-3]]
        self.assertEqual(actual, [[name, *self.rows[name]] for name, _ in self.entries])
        self.assertEqual(self.api["inventory"](self.dest), self.rows)
        self.assertFalse((self.dest / ".git").exists())
        for name, data in self.entries:
            self.assertEqual((self.dest / name).read_bytes(), data)
            self.assertEqual((self.source / name).read_bytes(), data)
        self.assertEqual((git / "ignored").read_bytes(), b"synthetic metadata")

    def test_bad_digest(self):
        self.synthetic()
        self.refuse_unpack(self.ns["encode"](self.entries), "0" * 64)

    def test_noncanonical_json(self):
        self.synthetic()
        self.refuse_unpack(self.ns["encode"](self.entries) + b"\n")

    def test_invalid_base64(self):
        self.synthetic()
        obj = json.loads(self.ns["encode"](self.entries))
        obj[1][0][1] = "!"
        self.refuse_unpack(json.dumps(obj, separators=(",", ":")).encode())

    def test_member_mutations(self):
        self.synthetic()
        for name in ("../escape", "/absolute", "C:/drive", "nested\\file",
                     "nested/file:stream", "nested/NUL.txt", "nested/.git/file",
                     "nested/trailing.", "nested/space ", "nested/é", "nested/~alias"):
            with self.subTest(name=name):
                self.refuse_unpack(self.ns["encode"](sorted([(name, b"x")] + self.entries[1:])))
        for entries in (self.entries[:-1], self.entries + [("extra", b"x")],
                        self.entries[::-1], [self.entries[1]] + self.entries[1:],
                        sorted([("NESTED/other", b"x")] + self.entries[1:]),
                        sorted([("nested", b"x")] + self.entries[1:]),
                        [(self.entries[0][0], b"changed")] + self.entries[1:]):
            self.refuse_unpack(self.ns["encode"](entries))

    def test_extra_empty_directory(self):
        self.synthetic()
        (self.source / "empty-dir").mkdir()
        self.refuse_pack()

    def test_extra_leaf(self):
        self.synthetic()
        (self.source / "extra").write_bytes(b"x")
        self.refuse_pack()

    def test_git_file_refused(self):
        self.synthetic()
        (self.source / ".git").write_bytes(b"gitdir: elsewhere")
        self.refuse_pack()

    def test_symlink_and_hardlink(self):
        self.synthetic()
        p = self.source / "empty.txt"
        p.unlink()
        external = self.root / "external"
        external.write_bytes(b"")
        p.symlink_to(external)
        self.refuse_pack()
        p.unlink()
        os.link(external, p)
        self.refuse_pack()

    def test_existing_outputs_preserved(self):
        self.synthetic()
        self.bundle.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            self.call("pack", self.source, self.bundle)
        self.assertEqual(self.bundle.read_bytes(), b"existing")
        payload = self.ns["encode"](self.entries)
        self.bundle.write_bytes(payload)
        self.dest.mkdir()
        marker = self.dest / "marker"
        marker.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            self.call("unpack", self.bundle, self.dest, hashlib.sha256(payload).hexdigest())
        self.assertEqual(list(self.dest.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"existing")

    def test_bounds(self):
        self.synthetic()
        original = self.ns["MAX_FILE"], self.ns["MAX_TOTAL"], self.ns["MAX_BUNDLE"]
        for key, limit in (("MAX_FILE", 1), ("MAX_TOTAL", 1), ("MAX_BUNDLE", 1)):
            with self.subTest(key=key):
                try:
                    self.ns[key] = limit
                    self.refuse_pack()
                    self.refuse_unpack(self.ns["encode"](self.entries))
                finally:
                    self.bundle.unlink(missing_ok=True)
                    self.ns["MAX_FILE"], self.ns["MAX_TOTAL"], self.ns["MAX_BUNDLE"] = original


if __name__ == "__main__":
    unittest.main(verbosity=2)
