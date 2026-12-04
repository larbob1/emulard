"""Legacy entry point; implementation lives in tools/benchmarking/."""
if __package__:
    from ._tool_compat import load_tool as _load_tool
else:
    from _tool_compat import load_tool as _load_tool

_load_tool(globals())
