# SPDX-License-Identifier: GPL-3.0-or-later
import json
import unittest
from readiness_report import summarize_readiness

class ReadinessReportTests(unittest.TestCase):
    def test_only_known_labels_and_counts_escape(self):
        lines = [
            "private-path hash=deadbeef shader does not translate; its pipelines' draws are dropped error=a wave reduction where not every lane runs",
            "shader does not translate; its pipelines' draws are dropped error=private-reason",
            "the ray-tracing structure builder stays off: not all of its programs have a host pipeline missing=3 of=52",
            "shaders touched pages that had no copy pages=9 first=0xabcdef",
            "completed raw memory feedback missing=2 dirty_pages=4",
        ]
        report = summarize_readiness(iter(lines))
        self.assertEqual(report["translation_warning_counts"]["wave_control_flow"], 1)
        self.assertEqual(report["translation_warning_counts"]["other"], 1)
        self.assertEqual(report["builder"]["last_missing"], 3)
        self.assertEqual(report["builder"]["last_total"], 52)
        self.assertEqual(report["memory"]["reported_missing_pages"], 9)
        self.assertEqual(report["memory"]["reported_dirty_pages"], 4)
        out = json.dumps(report)
        for secret in ("private-path", "deadbeef", "private-reason", "abcdef"):
            self.assertNotIn(secret, out)

    def test_builder_success_does_not_hide_later_failure(self):
        report = summarize_readiness([
            "the ray-tracing structure builder runs: all of its programs have host pipelines pipelines=52",
            "the ray-tracing structure builder is turned off for the rest of the run",
        ])
        self.assertEqual(report["builder"]["ready_reports"], 1)
        self.assertEqual(report["builder"]["disabled_reports"], 1)
        self.assertEqual(report["builder"]["latest_observed_state"], "disabled_unconditional")
        self.assertEqual(report["builder"]["last_numeric_quality"], "not_applicable")
        self.assertIsNone(report["builder"]["last_missing"])
        self.assertIsNone(report["builder"]["last_total"])

    def test_builder_numeric_quality_and_no_stale_counts(self):
        ready = "the ray-tracing structure builder runs: all of its programs have host pipelines"
        disabled = "the ray-tracing structure builder stays off:"
        for fields, quality in [
            ("missing=3 of=2", "invalid"), ("missing=0 of=2", "invalid"),
            ("missing=3 of=52 missing=bad", "invalid"),
            ("missing=3", "missing"), ("missing=3 of=52.5", "invalid"),
        ]:
            report = summarize_readiness([ready + " pipelines=52", disabled + " " + fields])
            builder = report["builder"]
            self.assertEqual(builder["latest_observed_state"], "disabled_missing_pipelines")
            self.assertEqual(builder["last_numeric_quality"], quality)
            self.assertEqual(builder["unusable_numeric_reports"], 1)
            self.assertIsNone(builder["last_missing"])
            self.assertIsNone(builder["last_total"])
        for fields in ("pipelines=52 pipelines=bad", "pipelines=52.5", "pipelines=52x"):
            builder = summarize_readiness([ready + " " + fields])["builder"]
            self.assertEqual(builder["last_numeric_quality"], "invalid")
            self.assertIsNone(builder["last_missing"])
            self.assertIsNone(builder["last_total"])

    def test_builder_fields_before_message(self):
        report = summarize_readiness([
            "missing=3 of=52 the ray-tracing structure builder stays off: not all of its programs have a host pipeline"
        ])
        self.assertEqual(report["builder"]["last_missing"], 3)
        self.assertEqual(report["builder"]["last_total"], 52)
        self.assertEqual(report["builder"]["last_numeric_quality"], "valid")

    def test_fault_numeric_quality_rejects_ambiguous_or_missing_counts(self):
        warning = "shaders touched pages that had no copy"
        for fields, quality in [
            ("", "missing"), (" pages=0", "invalid"),
            (" pages=bad", "invalid"), (" pages=9.5", "invalid"),
            (" pages=9x", "invalid"), (" pages=9 pages=bad", "invalid"),
            (" pages=9 pages=9", "invalid"), (" pages=1000000000000", "invalid"),
            (" pages=-1", "invalid"), (" pages=", "invalid"),
        ]:
            with self.subTest(fields=fields):
                memory = summarize_readiness([warning + fields])["memory"]
                self.assertEqual(memory["fault_reports"], 1)
                self.assertEqual(memory["fault_numeric_reports"][quality], 1)
                self.assertIsNone(memory["reported_missing_pages"])

    def test_fault_counts_require_complete_numeric_observations(self):
        warning = "shaders touched pages that had no copy"
        good = [warning + " pages=9 first=private-address",
                "pages=2 " + warning]
        memory = summarize_readiness(good)["memory"]
        self.assertEqual(memory["reported_missing_pages"], 11)
        self.assertEqual(memory["fault_numeric_reports"],
                         {"valid": 2, "missing": 0, "invalid": 0})
        for lines in ([warning, *good], [*good, warning + " pages=9x"],
                      [good[0], warning, good[1]]):
            report = summarize_readiness(lines)
            memory = report["memory"]
            self.assertEqual(memory["fault_reports"], 3)
            self.assertEqual(memory["fault_numeric_reports"]["valid"], 2)
            self.assertIsNone(memory["reported_missing_pages"])
            self.assertNotIn("private-address", json.dumps(report))

    def test_completed_feedback_dirty_numeric_quality(self):
        marker = "completed raw memory feedback"
        for fields, quality in [
            ("", "missing"), (" dirty_pages=", "invalid"),
            (" dirty_pages=-1", "invalid"), (" dirty_pages=bad", "invalid"),
            (" dirty_pages=4.5", "invalid"), (" dirty_pages=4x", "invalid"),
            (" dirty_pages=4 dirty_pages=bad", "invalid"),
            (" dirty_pages=4 dirty_pages=4", "invalid"),
            (" dirty_pages=2097152", "invalid"),
            (" dirty_pages=1000000000000", "invalid"),
            (" dirty_pages=４", "invalid"),
        ]:
            with self.subTest(fields=fields):
                memory = summarize_readiness([marker + fields])["memory"]
                self.assertEqual(memory["completed_feedback_reports"], 1)
                self.assertEqual(memory["dirty_numeric_reports"][quality], 1)
                self.assertIsNone(memory["reported_dirty_pages"])

    def test_completed_feedback_zero_bound_and_incomplete_aggregate(self):
        marker = "completed raw memory feedback"
        zero = marker + " missing=1 dirty_pages=0"
        maximum = "dirty_pages=2097151 " + marker + " missing=0"
        self.assertEqual(summarize_readiness([zero])["memory"]["reported_dirty_pages"], 0)
        good = [zero, maximum, marker + " missing=0 dirty_pages=3 private=secret-path"]
        report = summarize_readiness(good)
        self.assertEqual(report["memory"]["reported_dirty_pages"], 2097154)
        self.assertEqual(report["memory"]["dirty_numeric_reports"],
                         {"valid": 3, "missing": 0, "invalid": 0})
        self.assertNotIn("secret-path", json.dumps(report))
        for rows in ([marker, *good], [*good, marker + " dirty_pages=1x"],
                     [good[0], marker, *good[1:]]):
            memory = summarize_readiness(rows)["memory"]
            self.assertEqual(memory["completed_feedback_reports"], 4)
            self.assertEqual(memory["dirty_numeric_reports"]["valid"], 3)
            self.assertIsNone(memory["reported_dirty_pages"])

    def test_feedback_joint_receipt_quality(self):
        marker = "completed raw memory feedback"
        cases = [
            ("missing=1 dirty_pages=0", "valid", "valid", 0),
            ("missing=0 dirty_pages=1", "valid", "valid", 1),
            ("missing=2097152 dirty_pages=2097151", "valid", "valid", 2097151),
            ("missing=0 dirty_pages=0", "inconsistent", "valid", 0),
            ("dirty_pages=2", "missing", "valid", 2),
            ("missing=3", "missing", "missing", None),
            ("", "missing", "missing", None),
            ("missing=bad dirty_pages=3", "invalid", "valid", 3),
            ("missing=1 missing=1 dirty_pages=3", "invalid", "valid", 3),
            ("missing=-1 dirty_pages=3", "invalid", "valid", 3),
            ("missing=１ dirty_pages=3", "invalid", "valid", 3),
            ("missing=1000000000000 dirty_pages=3", "invalid", "valid", 3),
            ("missing=0 dirty_pages=2097152", "invalid", "invalid", None),
            ("dirty_pages=bad", "invalid", "invalid", None),
            ("missing=bad", "invalid", "missing", None),
            ("missing=2 dirty_pages=3 dirty_pages=3", "invalid", "invalid", None),
        ]
        for fields, expected, dirty_quality, total in cases:
            with self.subTest(fields=fields):
                memory = summarize_readiness([fields + " " + marker])["memory"]
                counts = dict.fromkeys(("valid", "missing", "invalid", "inconsistent"), 0)
                counts[expected] = 1
                self.assertEqual(memory["feedback_receipt_quality"], counts)
                self.assertEqual(memory["dirty_numeric_reports"][dirty_quality], 1)
                self.assertEqual(memory["reported_dirty_pages"], total)

    def test_feedback_joint_quality_mixed_and_private(self):
        marker = "completed raw memory feedback"
        rows = [
            marker + " missing=2 dirty_pages=0",
            marker + " missing=0 dirty_pages=0",
            marker + " dirty_pages=2 private=secret-path",
            marker + " missing=private-value dirty_pages=3",
        ]
        report = summarize_readiness(rows)
        memory = report["memory"]
        self.assertEqual(memory["completed_feedback_reports"], 4)
        self.assertEqual(memory["feedback_receipt_quality"],
                         {"valid": 1, "missing": 1, "invalid": 1, "inconsistent": 1})
        self.assertEqual(memory["reported_dirty_pages"], 5)
        self.assertEqual(memory["dirty_numeric_reports"],
                         {"valid": 4, "missing": 0, "invalid": 0})
        self.assertNotIn("secret-path", json.dumps(report))
        self.assertNotIn("private-value", json.dumps(report))
        memory = summarize_readiness([*rows, marker + " missing=1"])["memory"]
        self.assertIsNone(memory["reported_dirty_pages"])
        self.assertEqual(memory["feedback_receipt_quality"]["missing"], 2)

    def test_host_wait_warning_counts_only_observed_lines(self):
        marker = "host submission not waited for"
        rows = [
            "WARN victory_gpu::host: " + marker + " error=private-path",
            "\x1b[33m" + marker + "\x1b[0m error=private-error",
            "host submission waited for",
            "host GPU device removed after a submission",
        ]
        report = summarize_readiness(iter(rows), skip=1)
        self.assertEqual(report["submission"], {"host_wait_warning_reports": 2})
        self.assertNotIn("private-path", json.dumps(report))
        self.assertNotIn("private-error", json.dumps(report))
        self.assertIn("does not establish successful host retirement", report["note"])
        self.assertEqual(summarize_readiness(rows[2:])["submission"],
                         {"host_wait_warning_reports": 0})

    def test_empty_log_has_no_inferred_success(self):
        report = summarize_readiness([])
        self.assertIsNone(report["builder"]["last_missing"])
        self.assertEqual(report["builder"]["latest_observed_state"], "unobserved")
        self.assertEqual(report["builder"]["last_numeric_quality"], "unobserved")
        self.assertEqual(report["frame"]["samples"], 0)
        self.assertEqual(report["submission"], {"host_wait_warning_reports": 0})
        self.assertIsNone(report["memory"]["reported_missing_pages"])
        self.assertEqual(report["memory"]["fault_numeric_reports"],
                         {"valid": 0, "missing": 0, "invalid": 0})
        self.assertIsNone(report["memory"]["reported_dirty_pages"])
        self.assertEqual(report["memory"]["dirty_numeric_reports"],
                         {"valid": 0, "missing": 0, "invalid": 0})

        self.assertEqual(report["memory"]["feedback_receipt_quality"],
                         {"valid": 0, "missing": 0, "invalid": 0, "inconsistent": 0})

if __name__ == "__main__":
    unittest.main()
