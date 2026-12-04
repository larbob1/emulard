"""Load a relocated transformation under its original module identity."""
from pathlib import Path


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


def load_transformation(namespace):
    tools = Path(__file__).resolve().parent
    legacy = Path(namespace["__file__"]).resolve()
    if legacy.parent != tools or legacy.name not in _TRANSFORMATIONS:
        raise ValueError("Unexpected transformation entry point")
    directory = tools / "transformations"
    source = directory / legacy.name
    if source.resolve() != source or not source.is_file():
        raise ValueError("Missing or redirected transformation source")
    # Keep historical imports, __name__, __file__, and module globals.
    # The actual source filename is retained for diagnostics.
    exec(compile(source.read_bytes(), str(source), "exec", dont_inherit=True), namespace)
