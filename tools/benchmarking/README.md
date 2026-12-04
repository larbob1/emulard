# Benchmarking and reporting

| Implementation | Responsibility |
| --- | --- |
| `frame_report.py` | Frame timing and comparison reports |
| `benchmark_pairs.py` | Matched benchmark-pair aggregation |
| `readiness_report.py` | Readiness and benchmark evidence summaries |

Edit implementations here; retain the original `tools/<name>.py`
entry points for imports, direct script invocation and existing tests.
The implementation files preserve the exact source blobs of the prior
maintenance revision. The legacy loader retains module identity and
original paths in the namespace. The actual implementation filename
appears in tracebacks. Direct invocation from this directory is not
an independently supported entry point.

No reporting formulas, CLI arguments, acceptance criteria, test
coverage or workflow conditions were intentionally changed. Runtime
compatibility remains subject to separately authorized validation.
