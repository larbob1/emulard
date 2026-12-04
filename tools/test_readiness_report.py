"""Compatibility entry point; test implementation lives in tests/."""
if __package__:
    from ._test_compat import load_test as _load_test
else:
    from _test_compat import load_test as _load_test

_load_test(globals())
