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


def load_tool(namespace):
    tools = Path(__file__).resolve().parent
    legacy = Path(namespace["__file__"]).resolve()
    directory = _LOCATIONS.get(legacy.name)
    if legacy.parent != tools or directory is None:
        raise ValueError("Unexpected legacy tool entry point")
    source = tools / directory / legacy.name
    if source.resolve() != source or not source.is_file():
        raise ValueError("Missing or redirected tool source")
    # Retain historical module globals, imports and __file__.
    exec(compile(source.read_bytes(), str(source), "exec", dont_inherit=True), namespace)
