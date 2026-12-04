"""Legacy entry point; implementation lives in tools/transformations/."""
if __package__:
    from ._transformation_compat import load_transformation as _load_transformation
else:
    from _transformation_compat import load_transformation as _load_transformation

_load_transformation(globals())
