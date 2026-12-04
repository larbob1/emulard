# Source transformations

The 24 original transformation implementations live in this directory. Their
source bytes match the corresponding files at the preceding maintenance
revision, including the earlier formatting-only cleanup.

Edit implementations here. Keep the matching legacy entry points in
`tools/apply_*.py`: existing builder commands, imports, test mocks and
script paths use these names. The loader preserves the legacy module
namespace and script identity while compiling the relocated source for
traceback locations. Direct execution of relocated files is not a supported
replacement for the legacy entry points.

The relocation changes file paths and introduces a compatibility loader;
consumers that inspect source bytes or pin source hashes must use the new
implementation locations and review the revised commit. No transformation
order, flags, build scripts, workflows or execution permissions change.
Runtime and import compatibility require separately authorized validation.
