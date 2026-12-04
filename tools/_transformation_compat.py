"""Load a relocated transformation under its original module identity."""
if __package__:
    from ._tool_compat import _load_relocated
else:
    from _tool_compat import _load_relocated


_TRANSFORMATIONS = frozenset((
    "apply_alias_direct_run.py",
    "apply_builder_patch.py",
    "apply_checked_unmap.py",
    "apply_disk_worker_perf.py",
    "apply_divergent_wave_retry_patch.py",
    "apply_dot_patch.py",
    "apply_fault_bitmap.py",
    "apply_gpu_copy_perf.py",
    "apply_heap_patch.py",
    "apply_iterative_bool_patch.py",
    "apply_lighting_patch.py",
    "apply_mapping_diff.py",
    "apply_mapping_fastpath.py",
    "apply_mapping_hotpath.py",
    "apply_mapping_preflight.py",
    "apply_memory_patch.py",
    "apply_paired_tile_replay.py",
    "apply_pipeline_perf.py",
    "apply_pipeline_stack_patch.py",
    "apply_predicate_search_budget_patch.py",
    "apply_query_patch.py",
    "apply_relative_patch.py",
    "apply_texture_snapshot.py",
    "apply_wave_patch.py",
))


def _transformation_directory(tools, name):
    return tools / "transformations" if name in _TRANSFORMATIONS else None


def load_transformation(namespace):
    _load_relocated(
        namespace,
        _transformation_directory,
        "Unexpected transformation entry point",
        "Missing or redirected transformation source",
    )
