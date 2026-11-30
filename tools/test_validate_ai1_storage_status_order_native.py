# SPDX-License-Identifier: GPL-3.0-or-later
"""Title-free tests of actual storage runner helpers; no native execution."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import validate_ai1_storage_status_order_native as runner


class CargoConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.target = self.root / "checkout"
        self.home = self.root / "home"
        self.home.mkdir()
        self.config = self.target / ".cargo" / "config.toml"
        self.config.parent.mkdir(parents=True)
        self.config.write_bytes(b"[build]\n")
        env = patch.dict(os.environ, {"CARGO_HOME": str(self.home)}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        pins = patch.dict(runner.MANIFESTS, {".cargo/config.toml": runner.blob(self.config.read_bytes())})
        pins.start()
        self.addCleanup(pins.stop)

    def test_absolute_home(self):
        with contextlib.redirect_stdout(io.StringIO()):
            runner.verify_cargo_config(self.target)
        self.assertEqual(runner.clean_env()["CARGO_HOME"], str(self.home))

    def test_relative_and_empty(self):
        for value in ("", ".", "relative/home", "../home"):
            with self.subTest(value=value), patch.dict(os.environ, {"CARGO_HOME": value}):
                with self.assertRaisesRegex(ValueError, "absolute"):
                    runner.verify_cargo_config(self.target)
                with self.assertRaisesRegex(ValueError, "absolute"):
                    runner.clean_env()

    def test_unset(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(Path, "home", return_value=self.home):
            with contextlib.redirect_stdout(io.StringIO()):
                runner.verify_cargo_config(self.target)
            self.assertEqual(runner.clean_env()["CARGO_HOME"], str(self.home / ".cargo"))

    def test_home_config(self):
        for name in ("config", "config.toml"):
            with self.subTest(name=name):
                p = self.home / name
                p.write_text("[build]")
                try:
                    with self.assertRaisesRegex(ValueError, "configuration source"):
                        runner.verify_cargo_config(self.target)
                finally:
                    p.unlink()

    def test_ancestor_config(self):
        p = self.root / ".cargo" / "config.toml"
        p.parent.mkdir()
        p.write_text("[build]")
        with self.assertRaisesRegex(ValueError, "configuration source"):
            runner.verify_cargo_config(self.target)

    def test_checkout_identity(self):
        self.config.write_text("[build]\n# changed\n")
        with self.assertRaisesRegex(ValueError, "identity"):
            runner.verify_cargo_config(self.target)

    def test_override(self):
        with patch.dict(os.environ, {"RUSTFLAGS": "-C opt-level=2"}):
            with self.assertRaisesRegex(ValueError, "override"):
                runner.clean_env()


def receipt(case):
    return (f"running 1 test\ntest {runner.NAMES[case]} ... ok\n\n"
            "test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 105 filtered out; finished in 0.00s\n",
            runner.RECEIPTS[case] + "\n")


class ReceiptTests(unittest.TestCase):
    def test_exact(self):
        for case in range(3):
            for sep in ("\n", "\r\n"):
                with self.subTest(case=case, sep=sep):
                    out, err = receipt(case)
                    runner.verify_case(out.replace("\n", sep), err.replace("\n", sep), 0, case, 106)

    def test_adverse(self):
        for case in range(3):
            out, err = receipt(case)
            bad = [
                (out, "", 0), (out, err + err, 0), (out + err, "", 0),
                (out, "prefix " + err, 0), (out, err.replace("mode=", "mode=9"), 0),
                (out.replace("105 filtered", "104 filtered"), err, 0),
                (out, err, 1), (out, err + "thread fixture panicked at x\n", 0),
                (out + "running 1 test\n", err, 0),
                (out, err + "running 1 test\n", 0),
                (out.replace("1 passed", "0 passed"), err, 0),
                (out.replace(runner.NAMES[case], "wrong::case"), err, 0),
                (out, err.replace("8000000a", "00000000"), 0),
            ]
            for i, (stdout, stderr, code) in enumerate(bad):
                with self.subTest(case=case, mutation=i), self.assertRaises(ValueError):
                    runner.verify_case(stdout, stderr, code, case, 106)


class DiscoveryTests(unittest.TestCase):
    @staticmethod
    def discovery(names):
        return "\n".join(sorted(names)) + f"\n\n{len(names)} tests, 0 benchmarks\n"

    def run_mock(self, full, ignored, stderr="", code=0, valid=False):
        out, err = receipt(0)
        results = [subprocess.CompletedProcess([], code, full, stderr),
                   subprocess.CompletedProcess([], 0, ignored, ""),
                   subprocess.CompletedProcess([], 0, out, err)]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "fake"
            exe.write_bytes(b"not executable; direct is mocked")
            with patch.object(runner, "direct", side_effect=results) as direct, \
                    patch.object(runner, "clean_env", return_value={}), \
                    contextlib.redirect_stdout(io.StringIO()):
                try:
                    runner.run_exact(exe, Path(tmp), False, 0)
                finally:
                    self.assertLessEqual(direct.call_count, 3 if valid else 2)
                self.assertEqual(direct.call_count, 3)
                self.assertEqual(direct.call_args_list[0].args[0], [str(exe), "--list"])
                self.assertEqual(direct.call_args_list[1].args[0], [str(exe), "--list", "--ignored"])

    def test_exact(self):
        self.run_mock(self.discovery(runner.EXPECTED_FULL),
                      self.discovery(runner.EXPECTED_IGNORED), valid=True)

    def test_adverse(self):
        full = self.discovery(runner.EXPECTED_FULL)
        ignored = self.discovery(runner.EXPECTED_IGNORED)
        name = sorted(runner.EXPECTED_FULL)[0]
        cases = [
            ("", ignored, "", 0),
            (full.replace("106 tests", "105 tests"), ignored, "", 0),
            (full.replace("0 benchmarks", "1 benchmark"), ignored, "", 0),
            (full.replace(name, "unknown::test: test", 1), ignored, "", 0),
            (name + "\n" + full, ignored, "", 0),
            (full, ignored.replace("4 tests", "3 tests"), "", 0),
            (full, ignored, "wrong::test: test\n", 0),
            (full, ignored, "", 1),
        ]
        for i, (f, g, stderr, code) in enumerate(cases):
            with self.subTest(mutation=i), self.assertRaises(ValueError):
                self.run_mock(f, g, stderr, code)


if __name__ == "__main__":
    unittest.main()
