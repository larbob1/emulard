# P23/P18 — Storage startup evidence correction

Review-only, 2026-12-04. Reliability base d0c19bf39f76ffb6c89bb04fb3981d3ec047a970.
Exact tools/storage_report.py blob 44e00af5e5865824c5d02fe5dce0619082d52814;
tests 6b3c9a492eb55b2ff00085a4f3e6fbc82a0b764c. D34 already records
these limitations in docs/performance-storage-comparison.md. This
proposal converts them into explicit reporting rather than another
general audit. No execution, source application or runtime changes.

## Storage candidate disposition

- #48 exact 59aad1a382c916c588b3eb22aa2981c3178d357c and #121:
  scratch reuse can reduce allocation calls, but raw/codec correctness,
  actual worker lifetime, retained memory and request/error order
  are separate gates. No cap selection or successful-byte throughput claim.
- #149 9c6b094daca58e3004ef3791badc467d2bb68f91 and #174
  dc684cf44b15abfbe2f3486681ff5204675ca332: historical six B0/B1/B2
  debug/release receipts, as recorded by #45 7302018015. B1/B2 witness
  baseline status-order discrepancies, not corrected behavior. Do not
  optimize through a correctness discrepancy or count these as storage0/8.
- Existing close-clear notification-only witness remains deferred.
  No empty public Submit or scheduler change; existing activity windows,
  staging counts and completion records cannot attribute its duration or
  critical-path impact. No repeated audit or duplicate fixture.
- Prioritize exact storage correctness and lifetime proof before
  worker-count tuning or reusable buffer selection.

## Narrow reporting delta

The current parser counts startup messages via if/elif and can accept
a line containing both startup markers as a valid configuration. A
repeated marker on a single line is also ambiguous. Count ambiguous
startup lines, including a combined activity-window marker; do not
certify configuration for the capture if any occur. Retain exploratory
activity-window observations, existing ratio/delta rules and the
physical destination failure gate.

A positive successful-spawn count below configured is not the configured
worker count and neither proves alive or healthy workers. Add a
three-state count status. Expose a separate signed successful-spawn
count contrast (null when unknown) and nullable boolean; equal counts
are not a worker-count contrast even when requested settings differ.
Do not make equal counts invalidate exploratory page-lookup or other
comparisons. Do not infer source chronology, provenance or health.

Zero-context exact-preimage review patch; generated from pinned
source with unique anchors and reconstruction verified. Not applied,
not executed, independent review and permitted isolated work required.

```diff
diff --git a/tools/storage_report.py b/tools/storage_report.py
--- a/tools/storage_report.py
+++ b/tools/storage_report.py
@@ -48,1 +48,2 @@
-    configs, started, rows = [], [], []
+    configs, started, rows = [], [], []
+    ambiguous_startup = 0
@@ -55,7 +56,13 @@
-        if "dstorage: worker configuration" in line:
-            workers = numeric_field(line, "workers", True)
-            default = numeric_field(line, "default", True)
-            configs.append({"configured": workers, "automatic": default}
-                           if workers is not None and default is not None and 0 < workers <= default else None)
-        elif "dstorage: workers" in line:
-            started.append(numeric_field(line, "workers", True))
+        config_markers = line.count("dstorage: worker configuration")
+        start_markers = line.count("dstorage: workers")
+        if config_markers or start_markers:
+            if config_markers + start_markers != 1 or WINDOW_MARKER.search(line):
+                ambiguous_startup += 1
+            elif config_markers:
+                workers = numeric_field(line, "workers", True)
+                default = numeric_field(line, "default", True)
+                configs.append({"configured": workers, "automatic": default}
+                               if workers is not None and default is not None
+                               and 0 < workers <= default else None)
+            else:
+                started.append(numeric_field(line, "workers", True))
@@ -84,1 +91,2 @@
-                    and 0 < actual <= configuration["configured"])
+                    and 0 < actual <= configuration["configured"]
+                    and not ambiguous_startup)
@@ -98,1 +106,5 @@
-        "worker_configuration_verified": valid_config,
+        "worker_configuration_verified": valid_config,
+        "ambiguous_startup_lines": ambiguous_startup,
+        "worker_start_status": ("unverified" if not valid_config else
+                                "partial_spawn" if actual < configuration["configured"]
+                                else "configured_spawn_count_matched"),
@@ -122,1 +134,5 @@
-    a, b = (report["weighted_destination_mb_per_s"] for report in (baseline, candidate))
+    a, b = (report["weighted_destination_mb_per_s"] for report in (baseline, candidate))
+    starts_verified = all(report["worker_configuration_verified"]
+                          for report in (baseline, candidate))
+    contrast = (candidate["workers_started"] - baseline["workers_started"]
+                if starts_verified else None)
@@ -124,1 +140,4 @@
-        "comparison_usable": usable,
+        "comparison_usable": usable,
+        "successful_spawn_count_difference": contrast,
+        "successful_spawn_count_contrast_observed": (
+            contrast != 0 if contrast is not None else None),
```

## Paper regression cases (not executed)

Use existing configuration() and window() fixtures. Each ambiguity
case includes the ordinary valid startup pair and one extra malformed
line (or replaces one startup line); assert ambiguous_startup_lines=1,
worker_configuration_verified=false and no destination rate ratio
despite valid activity rows.

| Case | Expected |
| --- | --- |
| ordinary config=4, spawned=4 | matched count, verified |
| config=4, spawned=2 | partial_spawn, verified exploratory |
| config=4, spawned=0 | unverified, numeric zero retained |
| config=4, spawned=5 | unverified |
| one line includes configuration and start markers | ambiguous |
| two configuration markers in one line | ambiguous |
| two start markers in one line | ambiguous |
| one startup marker plus activity-window marker | ambiguous |
| valid arms spawned 4 versus 2 | contrast=-2, observed true |
| valid arms configured 4 versus 2, both spawned 2 | contrast=0, observed false |
| one arm unverified | contrast and observed null |

Preserve existing fixture expectations, numeric-only output, duplicate
assignment/record refusal and failure suppression. No new runtime
producer, flags, cap, scheduler, CI, acceptance requirement or merge
approval. Storage0/8, native0/13 current gates remain unchanged.
