# Validation and supporting fixtures

- `ci_paired_tests.py`: paired validation orchestration.
- `check_copy_helpers.py`: existing portable copy helper validation.
- `prepare_tile_replay.py`: tile replay fixture preparation.
- `first_launch.py`: first-launch readiness probe.
- `dirty_policy.py`: supporting dirty tracking policy model.

Edit implementations here. Use the original `tools/<filename>.py` entry points for existing imports and commands. The compatibility loader preserves the original module globals and `__file__`, including repository-root and sibling resolution. Implementation bytes are unchanged from the preceding maintenance revision. Direct invocation of relocated implementations is not an independently supported entry point. No execution, workflow, approval or validation policy is changed; compatibility requires separately authorized testing.
