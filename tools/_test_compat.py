"""Load relocated test source under its legacy module name.

Keep unittest discovery, direct script invocation and test receipt names stable.
Only load the matching tracked source in this repository's tests directory.
"""
from pathlib import Path


def load_test(namespace):
    legacy = Path(namespace["__file__"]).resolve()
    tools = Path(__file__).resolve().parent
    if legacy.parent != tools or not legacy.name.startswith("test_") or legacy.suffix != ".py":
        raise ValueError("Unexpected legacy test entry point")
    source = tools.parent / "tests" / legacy.name
    if source.resolve() != source or not source.is_file():
        raise ValueError("Missing or redirected test source")
    # Preserve the legacy globals, including __name__ and __file__.
    # Compiling with the real source path keeps tracebacks useful.
    exec(compile(source.read_bytes(), str(source), "exec"), namespace)
