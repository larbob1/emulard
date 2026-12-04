"""Load relocated tools using their historical script and module identities."""
from pathlib import Path


_LOCATIONS = {
    "benchmark_pairs.py": "benchmarking",
    "frame_report.py": "benchmarking",
    "readiness_report.py": "benchmarking",
    "build_runtime.py": "build",
    "ci_compile.py": "build",
    "cross_build.py": "build",
    "ci_paired_tests.py": "validation",
    "check_copy_helpers.py": "validation",
    "prepare_tile_replay.py": "validation",
    "first_launch.py": "validation",
    "dirty_policy.py": "validation",
}


def _load_relocated(
    namespace, select_directory, entry_error, source_error, *, dont_inherit=True
):
    """Resolve and load an existing source using the legacy module globals."""
    tools = Path(__file__).resolve().parent
    legacy = Path(namespace["__file__"]).resolve()
    if legacy.parent != tools:
        raise ValueError(entry_error)
    directory = select_directory(tools, legacy.name)
    if directory is None:
        raise ValueError(entry_error)
    source = directory / legacy.name
    if source.resolve() != source or not source.is_file():
        raise ValueError(source_error)
    # Retain historical module identity and __file__, with source tracebacks.
    exec(
        compile(source.read_bytes(), str(source), "exec", dont_inherit=dont_inherit),
        namespace,
    )


def _tool_directory(tools, name):
    directory = _LOCATIONS.get(name)
    return tools / directory if directory is not None else None


def load_tool(namespace):
    _load_relocated(
        namespace,
        _tool_directory,
        "Unexpected legacy tool entry point",
        "Missing or redirected tool source",
    )
