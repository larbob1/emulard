"""Preserve the historical test loader and unittest discovery interface."""
from pathlib import Path
if __package__:
    from ._tool_compat import _load_relocated
else:
    from _tool_compat import _load_relocated


def _test_directory(tools, name):
    if name.startswith("test_") and Path(name).suffix == ".py":
        return tools.parent / "tests"
    return None


def load_test(namespace):
    _load_relocated(
        namespace,
        _test_directory,
        "Unexpected legacy test entry point",
        "Missing or redirected test source",
        dont_inherit=False,
    )
