#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pinned builder preparation and memory budget candidate."""
import argparse
from pathlib import Path
import sys
import subprocess
from apply_query_patch import SOURCE as QUERY_SOURCE, patch_source as query_patch
from apply_memory_patch import blob_hash

SPECS = [
    [
        "crates/victory-gpu/src/pipeline.rs",
        "60ed05c0c9b169535aff1256cc3443c9ada8dbcc",
        [
            [
                (
                    "    static ALLOWED: OnceLock<bool> = OnceLock::new();\n"
                    "    if !*ALLOWED.get_or_init(|| std::env::var_os(\"VICTORY_BVH_BUILDER\").is_som"
                    "e_and(|v| v == \"1\")) {"
                ),
                "    if builder_faulted() || !builder_requested() {",
            ],
            [
                "/// At a dispatch of a builder pipeline: whether the builder runs (see\n/// [`Builder`]).",
                (
                    "/// The existing opt-in also controls early preparation.\n"
                    "#[cfg(windows)]\n"
                    "fn builder_requested() -> bool {\n"
                    "    static ALLOWED: OnceLock<bool> = OnceLock::new();\n"
                    "    *ALLOWED.get_or_init(|| std::env::var_os(\"VICTORY_BVH_BUILDER\").is_some_an"
                    "d(|v| v == \"1\"))\n"
                    "}\n"
                    "\n"
                    "/// Fault completion may run while another thread is compiling a builder\n"
                    "/// pipeline under BUILDER. Publish the failure without taking that lock.\n"
                    "#[cfg(windows)]\n"
                    "static BUILDER_FAULTED: std::sync::atomic::AtomicBool =\n"
                    "    std::sync::atomic::AtomicBool::new(false);\n"
                    "\n"
                    "#[cfg(windows)]\n"
                    "pub(crate) fn builder_faulted() -> bool {\n"
                    "    BUILDER_FAULTED.load(std::sync::atomic::Ordering::Acquire)\n"
                    "}\n"
                    "\n"
                    "#[cfg(windows)]\n"
                    "pub(crate) fn note_builder_memory_fault() {\n"
                    "    if !BUILDER_FAULTED.swap(true, std::sync::atomic::Ordering::AcqRel) {\n"
                    "        tracing::warn!(\"BVH builder raw-memory fault: further builder recordin"
                    "g blocked; no replay or rollback performed\");\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// At a dispatch of a builder pipeline: whether the builder runs (see\n"
                    "/// [`Builder`])."
                ),
            ],
            [
                (
                    "        let mut b = BUILDER.lock().unwrap_or_else(|e| e.into_inner());\n"
                    "        b.pipelines.push(host.clone());\n"
                    "        b.whole = false;"
                ),
                (
                    "        {\n"
                    "            let mut b = BUILDER.lock().unwrap_or_else(|e| e.into_inner());\n"
                    "            b.pipelines.push(host.clone());\n"
                    "            b.whole = false;\n"
                    "        }\n"
                    "        // Queue compilation outside the builder lock; the all-or-none\n"
                    "        // dispatch gate remains authoritative.\n"
                    "        if builder_requested() {\n"
                    "            make::prepare_builder(&host);\n"
                    "        }"
                ),
            ],
            [
                "    let missing = b.pipelines.iter().filter(|p| !make::now(p)).count();",
                (
                    "    let mut missing = 0;\n"
                    "    for p in &b.pipelines {\n"
                    "        if !make::now(p) {\n"
                    "            missing += 1;\n"
                    "            make::report_builder_failure(p);\n"
                    "        }\n"
                    "    }"
                ),
            ],
            [
                "    b.whole = true;\n    true\n}",
                "    b.whole = true;\n    !builder_faulted()\n}",
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/pipeline/make.rs",
        "98624460520e9b66d0691e886620d3d51f71c05f",
        [
            [
                "/// At the title's creation of a pipeline: starts it at once if an earlier",
                (
                    "/// Prepare an opted-in builder stage on an existing compiler worker.\n"
                    "pub(crate) fn prepare_builder(p: &Arc<Pending>) {\n"
                    "    if p.made.get().is_none() {\n"
                    "        start(p, EARLY);\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// Distinguish translation failure from host pipeline rejection without\n"
                    "/// logging source, memory contents or per-user paths.\n"
                    "pub(crate) fn report_builder_failure(p: &Pending) {\n"
                    "    let untranslated = p.shaders.iter()\n"
                    "        .filter(|s| matches!(s.translated.get(), Some(None)))\n"
                    "        .count();\n"
                    "    tracing::warn!(untranslated, stages = p.shaders.len(),\n"
                    "        \"builder pipeline unavailable; safety gate retained\");\n"
                    "}\n"
                    "\n"
                    "/// At the title's creation of a pipeline: starts it at once if an earlier"
                ),
            ],
            [
                (
                    "        let workers = std::thread::available_parallelism().map_or(2, |n| (n.ge"
                    "t() / 2).clamp(2, 8));"
                ),
                (
                    "        let default = std::thread::available_parallelism().map_or(2, |n| (n.ge"
                    "t() / 2).clamp(2, 8));\n"
                    "        let setting = std::env::var(\"EMULARD_PIPELINE_WORKERS\").ok();\n"
                    "        let workers = worker_limit(host_worker_cap(default), setting.as_deref("
                    "));"
                ),
            ],
            [
                "/// Starts the workers (half the logical processors, 2 to 8) on first use.",
                (
                    "/// Conservative startup heuristic, inspired by independent compile-budget\n"
                    "/// work. It does not reserve memory or block a compiler thread.\n"
                    "fn startup_worker_cap(default: usize, available: u64, commit: u64) -> usize {\n"
                    "    const GIB: u64 = 1 << 30;\n"
                    "    let headroom = available.min(commit);\n"
                    "    if headroom < 4 * GIB {\n"
                    "        1\n"
                    "    } else if headroom < 8 * GIB {\n"
                    "        default.min(2)\n"
                    "    } else {\n"
                    "        default\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "fn host_worker_cap(default: usize) -> usize {\n"
                    "    use windows_sys::Win32::System::SystemInformation::{GlobalMemoryStatusEx, "
                    "MEMORYSTATUSEX};\n"
                    "    // SAFETY: plain data with its size set before querying system memory.\n"
                    "    let mut status: MEMORYSTATUSEX = unsafe { std::mem::zeroed() };\n"
                    "    status.dwLength = std::mem::size_of::<MEMORYSTATUSEX>() as u32;\n"
                    "    // SAFETY: valid writable structure of the documented size.\n"
                    "    if unsafe { GlobalMemoryStatusEx(&mut status) } == 0 {\n"
                    "        return default;\n"
                    "    }\n"
                    "    startup_worker_cap(default, status.ullAvailPhys, status.ullAvailPageFile)\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod startup_worker_tests {\n"
                    "    use super::startup_worker_cap;\n"
                    "\n"
                    "    #[test]\n"
                    "    fn physical_and_commit_limits() {\n"
                    "        let gib = 1 << 30;\n"
                    "        assert_eq!(startup_worker_cap(8, 3 * gib, 12 * gib), 1);\n"
                    "        assert_eq!(startup_worker_cap(8, 12 * gib, 6 * gib), 2);\n"
                    "        assert_eq!(startup_worker_cap(4, 8 * gib, 8 * gib), 4);\n"
                    "        assert_eq!(startup_worker_cap(1, 6 * gib, 6 * gib), 1);\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "fn worker_limit(default: usize, setting: Option<&str>) -> usize {\n"
                    "    setting.and_then(|s| s.trim().parse::<usize>().ok())\n"
                    "        .map(|n| n.clamp(1, default))\n"
                    "        .unwrap_or(default)\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod worker_limit_tests {\n"
                    "    use super::worker_limit;\n"
                    "\n"
                    "    #[test]\n"
                    "    fn worker_cap_is_bounded() {\n"
                    "        assert_eq!(worker_limit(4, None), 4);\n"
                    "        assert_eq!(worker_limit(4, Some(\"2\")), 2);\n"
                    "        assert_eq!(worker_limit(4, Some(\"0\")), 1);\n"
                    "        assert_eq!(worker_limit(4, Some(\"99\")), 4);\n"
                    "        assert_eq!(worker_limit(4, Some(\"bad\")), 4);\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// Starts the workers (half the logical processors, 2 to 8) on first use."
                ),
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/resource.rs",
        "2367d8b9943e523f080bbd41581449839512e3d9",
        [
            [
                "        mb.trim().parse::<u64>().ok().map(|mb| mb << 20)",
                "        mb.trim().parse::<u64>().ok().and_then(|mb| mb.checked_mul(1 << 20))",
            ],
            [
                "        return filled < limit;\n    }\n    if filled < FLOOR {",
                (
                    "        let budget = crate::host::host().and_then(|h| h.video_memory());\n"
                    "        return texture_room_with_limit(filled, limit, budget.map(|[total, used"
                    ", ..]| (total, used)));\n"
                    "    }\n"
                    "    if filled < FLOOR {"
                ),
            ],
            [
                "/// Whether more host copies of textures the title fills may be made for",
                (
                    "#[cfg(windows)]\n"
                    "fn texture_room_with_limit(filled: u64, limit: u64, budget: Option<(u64, u64)>"
                    ") -> bool {\n"
                    "    filled < limit && budget.is_none_or(|(total, used)| used < total / 10 * 9)"
                    "\n"
                    "}\n"
                    "\n"
                    "#[cfg(all(test, windows))]\n"
                    "mod texture_budget_tests {\n"
                    "    use super::texture_room_with_limit;\n"
                    "\n"
                    "    #[test]\n"
                    "    fn explicit_cap_and_driver_budget_both_apply() {\n"
                    "        assert!(texture_room_with_limit(10, 20, Some((100, 80))));\n"
                    "        assert!(!texture_room_with_limit(20, 20, Some((100, 80))));\n"
                    "        assert!(!texture_room_with_limit(10, 20, Some((100, 90))));\n"
                    "        assert!(!texture_room_with_limit(10, 20, Some((0, 0))));\n"
                    "        assert!(texture_room_with_limit(10, 20, None));\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// Whether more host copies of textures the title fills may be made for"
                ),
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/draw.rs",
        "aebefdec81c8eee37609b5f04cb1058384de91ec",
        [
            [
                (
                    "    pub(crate) fn execute_indirect(\n"
                    "        &mut self,\n"
                    "        list: &HostList,\n"
                    "        (kind, stride, max): (u32, u32, u32),\n"
                    "        arguments: u64,\n"
                    "        count: Option<u64>,\n"
                    "    ) -> bool {"
                ),
                (
                    "    pub(crate) fn execute_indirect(\n"
                    "        &mut self,\n"
                    "        list: &HostList,\n"
                    "        args: (u32, u32, u32),\n"
                    "        arguments: u64,\n"
                    "        count: Option<u64>,\n"
                    "    ) -> bool {\n"
                    "        let builder = crate::pipeline::is_builder(self.pipeline as This);\n"
                    "        if builder && !crate::pipeline::builder_runs() {\n"
                    "            return false;\n"
                    "        }\n"
                    "        let ran = self.execute_indirect_inner(list, args, arguments, count);\n"
                    "        if builder && !ran {\n"
                    "            crate::pipeline::builder_off(\"one of its indirect dispatches faile"
                    "d\");\n"
                    "        }\n"
                    "        ran\n"
                    "    }\n"
                    "\n"
                    "    fn execute_indirect_inner(\n"
                    "        &mut self,\n"
                    "        list: &HostList,\n"
                    "        (kind, stride, max): (u32, u32, u32),\n"
                    "        arguments: u64,\n"
                    "        count: Option<u64>,\n"
                    "    ) -> bool {"
                ),
            ],
            [
                (
                    "        if crate::pipeline::is_builder(self.pipeline as This) && !crate::pipel"
                    "ine::builder_runs() {\n"
                    "            return false;\n"
                    "        }\n"
                    "        const DRAW: u32 = 0;"
                ),
                "        const DRAW: u32 = 0;",
            ],
            [
                (
                    "    /// Runs a dispatch on the host.\n"
                    "    pub(crate) fn dispatch(&mut self, list: &HostList, x: u32, y: u32, z: u32)"
                    " {\n"
                    "        // It may write the arguments a window holds clamped.\n"
                    "        self.window = None;\n"
                    "        #[cfg(feature = \"diagnostics\")]\n"
                    "        if crate::pipeline::is_skipped(self.pipeline as This) {\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            crate::pipeline::note_drop(self.pipeline as This);\n"
                    "            return;\n"
                    "        }\n"
                    "        // The ray-tracing structure builder's stages run all or none.\n"
                    "        if crate::pipeline::is_builder(self.pipeline as This) && !crate::pipel"
                    "ine::builder_runs() {\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            #[cfg(feature = \"diagnostics\")]\n"
                    "            {\n"
                    "                crate::pipeline::note_why(\"a stage of the ray-tracing structur"
                    "e builder, which is off\".to_owned());\n"
                    "                self.list_dropped_roots([x, y, z]);\n"
                    "            }\n"
                    "            return;\n"
                    "        }\n"
                    "        let Some(p) = crate::pipeline::host_pipeline(self.pipeline as This) el"
                    "se {\n"
                    "            once!(\n"
                    "                pipeline = format_args!(\"{:#x}\", self.pipeline),\n"
                    "                \"a dispatch without a host pipeline dropped\"\n"
                    "            );\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            #[cfg(feature = \"diagnostics\")]\n"
                    "            {\n"
                    "                crate::pipeline::note_drop(self.pipeline as This);\n"
                    "                self.list_dropped_roots([x, y, z]);\n"
                    "            }\n"
                    "            return;\n"
                    "        };\n"
                    "        if !p.compute {\n"
                    "            once!(\"a dispatch with a graphics pipeline\");\n"
                    "            return;\n"
                    "        }\n"
                    "        if !self.bind(list, p, true) {\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            // A stage of the structure builder that cannot be bound is a\n"
                    "            // dropped stage: the others stop too.\n"
                    "            if crate::pipeline::is_builder(self.pipeline as This) {\n"
                    "                crate::pipeline::builder_off(\"one of its dispatches could not "
                    "be bound\");\n"
                    "            }\n"
                    "            return;\n"
                    "        }\n"
                    "        #[cfg(feature = \"diagnostics\")]\n"
                    "        list.note_op(|| self.op_text(format!(\"dispatch {x}x{y}x{z}\"), true));\n"
                    "        // SAFETY: an open list with everything set.\n"
                    "        unsafe { list.list.Dispatch(x, y, z) };\n"
                    "        DISPATCHED.fetch_add(1, Ordering::Relaxed);\n"
                    "    }\n"
                    "\n"
                ),
                (
                    "    /// An indirect dispatch may be rejected before its arguments reach\n"
                    "    /// State::execute_indirect. Retain the all-or-none builder invariant.\n"
                    "    pub(crate) fn reject_builder_dispatch(&self, why: &'static str) {\n"
                    "        if crate::pipeline::is_builder(self.pipeline as This) {\n"
                    "            crate::pipeline::builder_off(why);\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    /// Runs a dispatch on the host.\n"
                    "    pub(crate) fn dispatch(&mut self, list: &HostList, x: u32, y: u32, z: u32)"
                    " {\n"
                    "        // It may write the arguments a window holds clamped.\n"
                    "        self.window = None;\n"
                    "        #[cfg(feature = \"diagnostics\")]\n"
                    "        if crate::pipeline::is_skipped(self.pipeline as This) {\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            crate::pipeline::note_drop(self.pipeline as This);\n"
                    "            self.reject_builder_dispatch(\"a direct dispatch was skipped\");\n"
                    "            return;\n"
                    "        }\n"
                    "        // The ray-tracing structure builder's stages run all or none.\n"
                    "        if crate::pipeline::is_builder(self.pipeline as This) && !crate::pipel"
                    "ine::builder_runs() {\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            #[cfg(feature = \"diagnostics\")]\n"
                    "            {\n"
                    "                crate::pipeline::note_why(\"a stage of the ray-tracing structur"
                    "e builder, which is off\".to_owned());\n"
                    "                self.list_dropped_roots([x, y, z]);\n"
                    "            }\n"
                    "            return;\n"
                    "        }\n"
                    "        let Some(p) = crate::pipeline::host_pipeline(self.pipeline as This) el"
                    "se {\n"
                    "            once!(\n"
                    "                pipeline = format_args!(\"{:#x}\", self.pipeline),\n"
                    "                \"a dispatch without a host pipeline dropped\"\n"
                    "            );\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            #[cfg(feature = \"diagnostics\")]\n"
                    "            {\n"
                    "                crate::pipeline::note_drop(self.pipeline as This);\n"
                    "                self.list_dropped_roots([x, y, z]);\n"
                    "            }\n"
                    "            self.reject_builder_dispatch(\"a direct dispatch lost its host pipe"
                    "line\");\n"
                    "            return;\n"
                    "        };\n"
                    "        if !p.compute {\n"
                    "            once!(\"a dispatch with a graphics pipeline\");\n"
                    "            self.reject_builder_dispatch(\"a direct dispatch had a graphics pip"
                    "eline\");\n"
                    "            return;\n"
                    "        }\n"
                    "        if !self.bind(list, p, true) {\n"
                    "            DROPPED.fetch_add(1, Ordering::Relaxed);\n"
                    "            // A stage of the structure builder that cannot be bound is a\n"
                    "            // dropped stage: the others stop too.\n"
                    "            if crate::pipeline::is_builder(self.pipeline as This) {\n"
                    "                crate::pipeline::builder_off(\"one of its dispatches could not "
                    "be bound\");\n"
                    "            }\n"
                    "            return;\n"
                    "        }\n"
                    "        #[cfg(feature = \"diagnostics\")]\n"
                    "        list.note_op(|| self.op_text(format!(\"dispatch {x}x{y}x{z}\"), true));\n"
                    "        // SAFETY: an open list with everything set.\n"
                    "        unsafe { list.list.Dispatch(x, y, z) };\n"
                    "        DISPATCHED.fetch_add(1, Ordering::Relaxed);\n"
                    "    }\n"
                    "\n"
                ),
            ],
            [
                (
                    "                    crate::indirect::bound(list, (&args.buffer, offset), count"
                    "_arg, (kind, step, records))"
                ),
                (
                    "                    if kind == DISPATCH && crate::pipeline::is_builder(self.pi"
                    "peline as This) {\n"
                    "                        crate::indirect::bound_builder(list, (&args.buffer, of"
                    "fset), count_arg, (kind, step, records))\n"
                    "                    } else {\n"
                    "                        crate::indirect::bound(list, (&args.buffer, offset), c"
                    "ount_arg, (kind, step, records))\n"
                    "                    }"
                ),
            ],
            [
                (
                    "                Some(ready)\n"
                    "            } else {\n"
                    "                None\n"
                    "            };\n"
                    "            if let Some((param, dwords)) = stage.user_data {"
                ),
                (
                    "                if crate::pipeline::is_builder(self.pipeline as This) {\n"
                    "                    list.note_raw_builder();\n"
                    "                }\n"
                    "                Some(ready)\n"
                    "            } else {\n"
                    "                None\n"
                    "            };\n"
                    "            if let Some((param, dwords)) = stage.user_data {"
                ),
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/list.rs",
        "8ce9856899db63109b27ce1017113b665499a20c",
        [
            [
                "    let Some((stride, args)) = crate::signature::layout(signature) else {\n        return;\n    };",
                (
                    "    let Some((stride, args)) = crate::signature::layout(signature) else {\n"
                    "        #[cfg(windows)]\n"
                    "        with_state(this, |_, s| s.reject_builder_dispatch(\"an indirect signatu"
                    "re was unavailable\"));\n"
                    "        return;\n"
                    "    };"
                ),
            ],
            [
                (
                    "    } else {\n"
                    "        #[cfg(all(windows, feature = \"diagnostics\"))]\n"
                    "        crate::pipeline::note_why(format!(\n"
                    "            \"indirect signature"
                ),
                (
                    "    } else {\n"
                    "        #[cfg(windows)]\n"
                    "        with_state(this, |_, s| s.reject_builder_dispatch(\"an indirect argumen"
                    "t or signature was unsupported\"));\n"
                    "        #[cfg(all(windows, feature = \"diagnostics\"))]\n"
                    "        crate::pipeline::note_why(format!(\n"
                    "            \"indirect signature"
                ),
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/indirect.rs",
        "bff1577eb5e3b0e0b4f9620b0e57e43b2a97ffdb",
        [
            [
                "    bool ahead = (has_count & 2u) != 0;",
                (
                    "    bool ahead = (has_count & 2u) != 0;\n"
                    "    bool builder = (has_count & 4u) != 0;\n"
                    "    bool changed = false;"
                ),
            ],
            [
                "        uint3 g = min(src_args.Load3(src_at), uint3(65535u, 65535u, 65535u));",
                (
                    "        uint3 asked = src_args.Load3(src_at);\n"
                    "        uint3 g = min(asked, uint3(65535u, 65535u, 65535u));\n"
                    "        changed = any(asked != g);"
                ),
            ],
            [
                "        if (g.z != 0 && g.x * g.y > GROUPS / g.z) {\n            g = uint3(0, 0, 0);",
                (
                    "        if (g.z != 0 && g.x * g.y > GROUPS / g.z) {\n"
                    "            changed = true;\n"
                    "            g = uint3(0, 0, 0);"
                ),
            ],
            [
                "    if (kind <= 1) {\n        if (over) {",
                (
                    "    // Report a changed builder dispatch, not merely a recorded command.\n"
                    "    // The flag is consumed only when the list budget is recycled.\n"
                    "    if (builder && kind == 2 && (changed || over)) {\n"
                    "        uint ignored;\n"
                    "        budget.InterlockedOr(12, 1u, ignored);\n"
                    "    }\n"
                    "    if (kind <= 1) {\n"
                    "        if (over) {"
                ),
            ],
            [
                "/// [`bound`] for a window of records clamped ahead of the draws that will",
                (
                    "/// Builder dispatches retain the normal limits but report any altered\n"
                    "/// active record, including a record emptied by the list work budget.\n"
                    "pub(crate) fn bound_builder(\n"
                    "    list: &HostList,\n"
                    "    src: (&ID3D12Resource, u64),\n"
                    "    count: Option<(&ID3D12Resource, u64)>,\n"
                    "    spec: (u32, u32, u32),\n"
                    ") -> Option<ID3D12Resource> {\n"
                    "    let bytes = validate_layout(spec, src.1, count.map(|(_, off)| off))?;\n"
                    "    let (c, budget, dst) = (clamp()?, list.budget()?, list.indirect_scratch(by"
                    "tes)?);\n"
                    "    record_clamp_mode(c, &list.list, &dst, budget, src, count, spec, false, tr"
                    "ue).then_some(dst)\n"
                    "}\n"
                    "\n"
                    "/// [`bound`] for a window of records clamped ahead of the draws that will"
                ),
            ],
            [
                (
                    "    (src, src_offset): (&ID3D12Resource, u64),\n"
                    "    count: Option<(&ID3D12Resource, u64)>,\n"
                    "    (kind, stride, records): (u32, u32, u32),\n"
                    "    ahead: bool,\n"
                    ") -> bool {"
                ),
                (
                    "    src: (&ID3D12Resource, u64),\n"
                    "    count: Option<(&ID3D12Resource, u64)>,\n"
                    "    spec: (u32, u32, u32),\n"
                    "    ahead: bool,\n"
                    ") -> bool {\n"
                    "    record_clamp_mode(c, l, dst, budget, src, count, spec, ahead, false)\n"
                    "}\n"
                    "\n"
                    "#[allow(clippy::too_many_arguments)]\n"
                    "fn record_clamp_mode(\n"
                    "    c: &Clamp,\n"
                    "    l: &ID3D12GraphicsCommandList,\n"
                    "    dst: &ID3D12Resource,\n"
                    "    budget: u64,\n"
                    "    (src, src_offset): (&ID3D12Resource, u64),\n"
                    "    count: Option<(&ID3D12Resource, u64)>,\n"
                    "    (kind, stride, records): (u32, u32, u32),\n"
                    "    ahead: bool,\n"
                    "    builder: bool,\n"
                    ") -> bool {"
                ),
            ],
            [
                "has_count | (u32::from(ahead) << 1), count_offset",
                "has_count | (u32::from(ahead) << 1) | (u32::from(builder) << 2), count_offset",
            ],
        ],
    ],
]

def patch_source(data, expected, edits):
    normalized = data.replace(b"\r\n", b"\n")
    if blob_hash(normalized) != expected:
        raise ValueError("Unexpected source revision.")
    text = normalized.decode("utf-8")
    for before, after in edits:
        if text.count(before) != 1:
            raise ValueError("Source anchor differs.")
        text = text.replace(before, after)
    updated = text.encode("utf-8")
    return updated.replace(b"\n", b"\r\n") if b"\r\n" in data else updated

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = args.checkout.resolve()
    try:
        if not (root / ".git").exists():
            raise ValueError("Use a separate Git checkout.")
        pending = {}
        for path, expected, edits in SPECS:
            target = root / path
            if target.resolve() != target or not target.is_file():
                raise ValueError("Invalid source path.")
            data = target.read_bytes()
            if path == QUERY_SOURCE:
                original = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=root)
                predecessor = query_patch(original)
                if data.replace(b"\r\n", b"\n") != predecessor.replace(b"\r\n", b"\n"):
                    raise ValueError("Unexpected query-patched builder predecessor.")
                # The pinned original is verified by query_patch. Preserve its
                # exact predecessor edits and check all builder anchors.
                pending[target] = patch_source(data, blob_hash(predecessor.replace(b"\r\n", b"\n")), edits)
            else:
                pending[target] = patch_source(data, expected, edits)
        if args.apply:
            for target, data in pending.items():
                target.write_bytes(data)
            print("Builder and budget candidate applied.")
        else:
            print("Sources validated; dry run only.")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
