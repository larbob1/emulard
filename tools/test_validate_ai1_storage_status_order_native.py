# SPDX-License-Identifier: GPL-3.0-or-later
"""Title-free tests of actual storage runner helpers; no native execution."""
import contextlib
import io
import os
from pathlib import Path, PureWindowsPath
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

    def test_windows_rooted_absolute_lexical_forms(self):
        cases = (
            ("", False), (".", False), ("relative/home", False),
            ("../home", False), ("C:home", False), ("C:", False),
            (r"\home", False), ("/home", False),
            ("C:/home", True), (r"\\server\share\home", True),
            (r"\\?\C:\home", True), (r"\\?\UNC\server\share\home", True),
            (r"\\server", False), (r"\\?\C:", False),
            (r"\\?\UNC\server", False), (r"\\server\share", True),
        )
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(runner.rooted_absolute(PureWindowsPath(value)), expected)

    def test_rootless_windows_anchors_refused_before_resolution(self):
        for value in (r"\\server", r"\\?\C:", r"\\?\UNC\server"):
            with self.subTest(value=value), patch.dict(os.environ, {"CARGO_HOME": value}), \
                    patch.object(runner, "Path", PureWindowsPath):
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
                self.assertEqual(direct.call_args_list[2].args[0],
                                 [str(exe), runner.NAMES[0], "--exact", "--ignored",
                                  "--test-threads=1", "--format", "pretty", "--nocapture"])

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


class RegistrationDeltaTests(unittest.TestCase):
    # Deliberately independent expected roster: do not derive from validator.
    paths = (
        "A\t.github/workflows/ai1-storage-status-order-native.yml",
        "A\ttools/validate_ai1_storage_status_order_native.py",
        "A\ttools/test_validate_ai1_storage_status_order_native.py",
    )

    @staticmethod
    def raw(rows):
        return ("\n".join(rows) + "\n").encode("utf-8")

    def test_exact_three(self):
        runner.verify_registration_delta(self.raw(self.paths))
        runner.verify_registration_delta(self.raw(reversed(self.paths)))

    def test_missing_extra_modified_duplicate(self):
        for rows in (
            self.paths[:2],
            self.paths + ("A\tunexpected.py",),
            (self.paths[0].replace("A\t", "M\t"), *self.paths[1:]),
            self.paths + (self.paths[0],),
            (self.paths[0], self.paths[1], "R100\told.py\t" + self.paths[2][2:]),
        ):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "exactly three"):
                runner.verify_registration_delta(self.raw(rows))

    def test_main_rejects_old_roster_before_preparation(self):
        with patch.object(runner.os, "name", "nt"), \
                patch.object(runner.subprocess, "run") as run, \
                patch.object(runner, "git", return_value=self.raw(self.paths[:2])) as git, \
                patch.object(runner, "clean_env") as env:
            with self.assertRaisesRegex(ValueError, "exactly three"):
                runner.main()
            run.assert_called_once_with(
                ["git", "merge-base", "--is-ancestor", runner.REVIEWED, "HEAD"],
                cwd=runner.ROOT, check=True)
            git.assert_called_once_with(runner.ROOT, "diff", "--name-status", runner.REVIEWED, "HEAD")
            env.assert_not_called()

    def test_main_accepts_exact_roster_before_preparation(self):
        # Stop at clean_env, after the real main gate and head receipt.
        with patch.object(runner.os, "name", "nt"), \
                patch.object(runner.subprocess, "run") as run, \
                patch.object(runner, "git", side_effect=[self.raw(self.paths), b"synthetic-head\n"]) as git, \
                patch.object(runner, "clean_env", side_effect=RuntimeError("fixture stop")) as env, \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "fixture stop"):
                runner.main()
            run.assert_called_once()
            self.assertEqual(git.call_count, 2)
            env.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
