# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest

from benchmark_pairs import aggregate
from frame_report import summarize, host_wait_evidence
from gameplay_acceptance import evaluate
from readiness_report import summarize_readiness
from test_frame_report import sample
from test_gameplay_acceptance import fixture


class HostWaitReportingTests(unittest.TestCase):
    def test_counts_lines_including_warmup_and_no_intervals(self):
        warning = "host submission not waited for"
        lines = [warning + " " + warning + " private-detail",
                 "host submission \x1b[31mnot waited for\x1b[0m",
                 "host submission waited for",
                 "host GPU device removed after a submission"]
        report = summarize(lines)
        self.assertEqual(report["samples"], 0)
        self.assertEqual(report["host_wait_warning_reports"], 2)
        self.assertNotIn("private-detail", json.dumps(report))
        self.assertEqual(summarize([sample(), *lines, sample()], skip=1)
                         ["host_wait_warning_reports"], 2)
        self.assertEqual(summarize([])["host_wait_warning_reports"], 0)

    def test_quality_and_privacy(self):
        self.assertEqual(host_wait_evidence({}), (None, "missing"))
        for bad in (None, False, True, -1, 1.0, "private-invalid", [], {}):
            with self.subTest(value=bad):
                self.assertEqual(host_wait_evidence(
                    {"host_wait_warning_reports": bad}), (None, "invalid"))
        for count in (0, 1, 42):
            self.assertEqual(host_wait_evidence(
                {"host_wait_warning_reports": count}), (count, "valid"))

    def test_readiness_reuses_shared_count(self):
        report = summarize_readiness(["host submission not waited for"])
        self.assertEqual(report["submission"], {"host_wait_warning_reports": 1})
        self.assertEqual(report["frame"]["host_wait_warning_reports"], 1)

    def test_pair_asymmetry_and_unknowns(self):
        a = summarize([sample(300), "host submission not waited for"])
        b = summarize([sample(150)])
        missing = dict(b)
        missing.pop("host_wait_warning_reports")
        invalid = dict(b, host_wait_warning_reports="private-invalid")
        result = aggregate([(a, b), (b, a), (a, missing), (a, invalid)])
        first, second, third, fourth = result["runs"]
        self.assertEqual((first["baseline_host_wait_warning_reports"],
                          first["candidate_host_wait_warning_reports"]), (1, 0))
        self.assertEqual(second["candidate_host_wait_warning_reports"], 1)
        self.assertEqual(third["candidate_host_wait_warning_quality"], "missing")
        self.assertEqual(fourth["candidate_host_wait_warning_quality"], "invalid")
        self.assertIsNone(fourth["candidate_host_wait_warning_reports"])
        self.assertEqual(result["candidate_pairs_with_host_wait_warnings"], 1)
        self.assertEqual(result["candidate_pairs_with_unknown_host_wait_counts"], 2)
        self.assertNotIn("private-invalid", json.dumps(result))

    def test_acceptance_observes_without_changing_policy(self):
        manifest, lines = fixture()
        baseline = summarize(lines)
        observed = summarize([*lines, "host submission not waited for private-detail"])
        missing = dict(baseline)
        missing.pop("host_wait_warning_reports")
        invalid = dict(baseline, host_wait_warning_reports=True)
        original = evaluate(manifest, [baseline] * 3)
        for report, count, quality in ((observed, 1, "valid"),
                                       (missing, None, "missing"),
                                       (invalid, None, "invalid")):
            result = evaluate(manifest, [baseline, baseline, report])
            self.assertEqual(result["milestones"], original["milestones"])
            self.assertEqual(result["runs"][2]["host_wait_warning_reports"], count)
            self.assertEqual(result["runs"][2]["host_wait_warning_quality"], quality)
            self.assertFalse(result["independently_verified_gameplay"])
            self.assertNotIn("private-detail", json.dumps(result))
        manifest["runs"][2]["checks"]["full_scene"] = False
        failed = evaluate(manifest, [baseline, baseline, observed])
        self.assertEqual(failed["milestones"]["30"]["status"], "failed")
