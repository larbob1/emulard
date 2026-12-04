# Build and compilation tools

- `build_runtime.py`: ordered runtime source preparation and validation planning.
- `ci_compile.py`: existing compilation and CI reporting orchestration.
- `cross_build.py`: cross-build command construction and entry point.

Edit implementations here. Use the original `tools/<filename>.py` entry points for existing imports and commands. The compatibility loader preserves the original module globals and `__file__`, including repository-root and sibling resolution. Implementation bytes are unchanged from the preceding maintenance revision. Direct invocation of relocated implementations is not an independently supported entry point. No execution, workflow, approval or validation policy is changed; compatibility requires separately authorized testing.
