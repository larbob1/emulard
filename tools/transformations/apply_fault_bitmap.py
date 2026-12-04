#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional collision-free GPU fault reporting experiment."""
import argparse
from pathlib import Path
import subprocess
import sys
from apply_memory_patch import blob_hash, patch_source as memory_patch
from apply_lighting_patch import patch_source as lighting_patch
from apply_memory_patch import patch_scratch, patch_write_index

SPECS = [
    [
        "crates/victory-gpu/src/memory.rs",
        "c25636783511fdfbf9692fdd36ef150f69ea666e",
        [
            [
                (
                    "        for i in 1..MEMORY_FAULTS as usize {\n"
                    "            // SAFETY: inside the faults' mapping; the GPU may be writing,\n"
                    "            // a number missed now is written again next frame.\n"
                    "            let at = unsafe { self.faults.1.add(i) };\n"
                    "            // SAFETY: as above.\n"
                    "            let page = unsafe { at.read_volatile() };\n"
                    "            if page != 0 {\n"
                    "                pages.push(page);\n"
                    "                // SAFETY: as above.\n"
                    "                unsafe { at.write_volatile(0) };\n"
                    "            }\n"
                    "        }\n"
                ),
                "",
            ],
            [
                "impl Memory {\n",
                (
                    "/// Decode the set bits for one word, excluding the reserved final page.\n"
                    "pub(crate) fn fault_pages(word: u32, mut bits: u32) -> impl Iterator<Item = u3"
                    "2> {\n"
                    "    std::iter::from_fn(move || {\n"
                    "        while bits != 0 {\n"
                    "            let bit = bits.trailing_zeros();\n"
                    "            bits &= bits - 1;\n"
                    "            let page = word * 32 + bit;\n"
                    "            if page < MEMORY_PAGES - 1 {\n"
                    "                return Some(page);\n"
                    "            }\n"
                    "        }\n"
                    "        None\n"
                    "    })\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod fault_bitmap_tests {\n"
                    "    use super::{fault_pages, MEMORY_PAGES};\n"
                    "\n"
                    "    #[test]\n"
                    "    fn each_missing_page_is_retained() {\n"
                    "        assert_eq!(fault_pages(0, 0x8000_0003).collect::<Vec<_>>(), vec![0, 1,"
                    " 31]);\n"
                    "        assert_eq!(fault_pages(1, 1).collect::<Vec<_>>(), vec![32]);\n"
                    "        assert!(fault_pages(2, 0).next().is_none());\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn reserved_page_is_not_mapped() {\n"
                    "        assert_eq!(fault_pages(MEMORY_PAGES / 32 - 1, 0xC000_0000).collect::<V"
                    "ec<_>>(),\n"
                    "                   vec![MEMORY_PAGES - 2]);\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// Bound the mapping work of one preparation pass. Retain all excess\n"
                    "/// completed faults for later passes instead of dropping them.\n"
                    "fn take_fault_batch(pending: &mut std::collections::BTreeSet<u32>, limit: usiz"
                    "e) -> Vec<u32> {\n"
                    "    (0..limit).map_while(|_| pending.pop_first()).collect()\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod fault_recovery_batch_tests {\n"
                    "    use super::take_fault_batch;\n"
                    "    #[test]\n"
                    "    fn pending_faults_are_deduplicated_and_not_lost() {\n"
                    "        let mut pending = [3, 1, 2, 1].into_iter().collect();\n"
                    "        assert_eq!(take_fault_batch(&mut pending, 0), Vec::<u32>::new());\n"
                    "        assert_eq!(take_fault_batch(&mut pending, 2), vec![1, 2]);\n"
                    "        assert_eq!(take_fault_batch(&mut pending, 2), vec![3]);\n"
                    "        assert!(pending.is_empty());\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// A failed mapping can be transient (allocation not committed yet,\n"
                    "/// host budget pressure). Retry on a later frame, never repeatedly in\n"
                    "/// one recording pass. Exhausted retries may be requeued by fresh GPU\n"
                    "/// feedback. No execution of an already submitted list is implied.\n"
                    "#[derive(Default)]\n"
                    "struct MappingRetries {\n"
                    "    pending: std::collections::BTreeMap<u32, u8>,\n"
                    "}\n"
                    "\n"
                    "impl MappingRetries {\n"
                    "    fn failed(&mut self, page: u32, attempts: u8) {\n"
                    "        if attempts < 3 && (self.pending.contains_key(&page) || self.pending.l"
                    "en() < 4096) {\n"
                    "            self.pending.entry(page).and_modify(|n| *n = (*n).max(attempts + 1"
                    "))\n"
                    "                .or_insert(attempts + 1);\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    fn take(&mut self, limit: usize) -> Vec<(u32, u8)> {\n"
                    "        (0..limit).map_while(|_| self.pending.pop_first()).collect()\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod mapping_retry_tests {\n"
                    "    use super::MappingRetries;\n"
                    "    #[test]\n"
                    "    fn retries_are_bounded_and_deduplicated() {\n"
                    "        let mut r = MappingRetries::default();\n"
                    "        r.failed(9, 0);\n"
                    "        r.failed(9, 1);\n"
                    "        r.failed(3, 0);\n"
                    "        assert_eq!(r.take(1), vec![(3, 1)]);\n"
                    "        assert_eq!(r.take(1), vec![(9, 2)]);\n"
                    "        r.failed(9, 2);\n"
                    "        assert_eq!(r.take(1), vec![(9, 3)]);\n"
                    "        r.failed(9, 3);\n"
                    "        assert!(r.take(1).is_empty());\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "impl Memory {\n"
                ),
            ],
            [
                "    faults: (ID3D12Resource, *mut u32, u64),",
                "    completed_faults: std::collections::BTreeSet<u32>,\n    mapping_retries: MappingRetries,",
            ],
            [
                "            faults: make(u64::from(MEMORY_FAULTS), \"faults\")?,",
                (
                    "            completed_faults: Default::default(),\n"
                    "            mapping_retries: Default::default(),"
                ),
            ],
            [
                "        let mut pages = Vec::new();",
                "        let pages = take_fault_batch(&mut self.completed_faults, 256);",
            ],
            [
                "    Some(Ready {\n        directory: m.directory.2,\n        faults: m.faults.2,",
                (
                    "    let faults = list.scoped_fault_bitmap()?;\n"
                    "    Some(Ready {\n"
                    "        directory: m.directory.2,\n"
                    "        faults,"
                ),
            ],
            [
                "static MEMORY: Mutex<Option<Memory>> = Mutex::new(None);",
                (
                    "static MEMORY: Mutex<Option<Memory>> = Mutex::new(None);\n"
                    "\n"
                    "/// Retain completed feedback for the next mapping pass.\n"
                    "pub(crate) fn report_completed_faults(pages: Vec<u32>) {\n"
                    "    if pages.is_empty() {\n"
                    "        return;\n"
                    "    }\n"
                    "    let mut memory = MEMORY.lock().unwrap_or_else(|e| e.into_inner());\n"
                    "    if let Some(m) = memory.as_mut() {\n"
                    "        m.completed_faults.extend(pages);\n"
                    "    }\n"
                    "}"
                ),
            ],
            [
                "        list.keep(&m.faults.0);\n",
                "",
            ],
            [
                (
                    "    if m.frame != frame {\n"
                    "        m.frame = frame;\n"
                    "        m.refused.clear();\n"
                    "        m.take_faults();\n"
                    "    }"
                ),
                (
                    "    if m.frame != frame {\n"
                    "        m.frame = frame;\n"
                    "        m.refused.clear();\n"
                    "        m.retry_faults();\n"
                    "    }\n"
                    "    if !m.completed_faults.is_empty() {\n"
                    "        m.take_faults();\n"
                    "    }"
                ),
            ],
            [
                "        for page in pages {\n            self.map(u64::from(page) * PAGE);\n        }",
                (
                    "        for page in pages {\n"
                    "            self.map_fault(page, 0);\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    fn map_fault(&mut self, page: u32, attempts: u8) {\n"
                    "        if page >= MEMORY_PAGES - 1 { return; }\n"
                    "        self.map(u64::from(page) * PAGE);\n"
                    "        let entry = unsafe { self.directory.1.add(page as usize * 2) };\n"
                    "        if unsafe { entry.read() } == 0 {\n"
                    "            self.mapping_retries.failed(page, attempts);\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    fn retry_faults(&mut self) {\n"
                    "        let batch = self.mapping_retries.take(128);\n"
                    "        for (page, attempts) in batch {\n"
                    "            self.map_fault(page, attempts);\n"
                    "        }"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/lower.rs",
        "600139ae89213d68ea4256d01c5b435e030b0c49",
        [
            [
                (
                    "        let places = k(self, MEMORY_FAULTS - 1);\n"
                    "        let place = self.s.m.bin(c, Bin::URem, page, places);\n"
                    "        let one = k(self, 1);\n"
                    "        let place = self.s.m.bin(c, Bin::Add, place, one);\n"
                    "        let k2 = k(self, 2);\n"
                    "        let place = self.s.m.bin(c, Bin::Shl, place, k2);\n"
                    "        let place = self.s.m.select(c, missing, place, zero);\n"
                    "        let faults = self.s.root_uav_handle(SLOT_FAULTS);\n"
                    "        let void = self.s.t.void;\n"
                    "        let mask = self.s.m.i8(1);\n"
                    "        self.s.op(\n"
                    "            c,\n"
                    "            \"rawBufferStore.i32\",\n"
                    "            Attr::NoUnwind,\n"
                    "            void,\n"
                    "            140,\n"
                    "            &[faults, place, iu, page, iu, iu, iu, mask, align],\n"
                    "        );\n"
                ),
                (
                    "        // Every directory page has its own bit. Atomic OR preserves\n"
                    "        // simultaneous reports for different pages in the same word.\n"
                    "        let k5 = k(self, 5);\n"
                    "        let k31 = k(self, 31);\n"
                    "        let k2 = k(self, 2);\n"
                    "        let word = self.s.m.bin(c, Bin::LShr, page, k5);\n"
                    "        let place = self.s.m.bin(c, Bin::Shl, word, k2);\n"
                    "        let bit = self.s.m.bin(c, Bin::And, page, k31);\n"
                    "        let one = k(self, 1);\n"
                    "        let bit = self.s.m.bin(c, Bin::Shl, one, bit);\n"
                    "        let report = self.s.m.select(c, missing, bit, zero);\n"
                    "        let faults = self.s.root_uav_handle(SLOT_FAULTS);\n"
                    "        let or_op = k(self, 2);\n"
                    "        self.s.op(\n"
                    "            c,\n"
                    "            \"atomicBinOp.i32\",\n"
                    "            Attr::NoUnwind,\n"
                    "            i32t,\n"
                    "            78,\n"
                    "            &[faults, or_op, place, iu, iu, report],\n"
                    "        );\n"
                    "        if writes {\n"
                    "            let mut mapped = self.s.m.cmp(c, pred::NE, copy, zero);\n"
                    "            if let Some(g) = guard {\n"
                    "                mapped = self.s.m.bin(c, Bin::And, mapped, g);\n"
                    "            }\n"
                    "            let dirty_base = k(self, MEMORY_FAULTS * 4);\n"
                    "            let dirty_at = self.s.m.bin(c, Bin::Add, place, dirty_base);\n"
                    "            let dirty = self.s.m.select(c, mapped, bit, zero);\n"
                    "            self.s.op(c, \"atomicBinOp.i32\", Attr::NoUnwind, i32t, 78,\n"
                    "                      &[faults, or_op, dirty_at, iu, iu, dirty]);\n"
                    "        }\n"
                ),
            ],
            [
                "{MEMORY_FAULTS, MEMORY_PAGES, SLOT_FAULTS, SLOT_MEMORY, USER_MEMORY_BASE}",
                "{MEMORY_FAULTS, MEMORY_PAGES, SLOT_FAULTS, SLOT_MEMORY, USER_MEMORY_BASE}",
            ],
            [
                "fn memory(&mut self, lo: V, hi: V, guard: Option<V>) -> (V, V) {",
                "fn memory(&mut self, lo: V, hi: V, guard: Option<V>, writes: bool) -> (V, V) {",
            ],
            [
                "let (h, byte) = self.memory(word_lo, word_hi, guard);",
                "let (h, byte) = self.memory(word_lo, word_hi, guard, false);",
            ],
            [
                "locations.push(self.memory(word_lo, word_hi, guard));",
                "locations.push(self.memory(word_lo, word_hi, guard, true));",
            ],
            [
                "        let (h, byte) = self.memory(lo, hi, guard);\n        // DXIL's atomic operations:",
                "        let (h, byte) = self.memory(lo, hi, guard, true);\n        // DXIL's atomic operations:",
            ],
            [
                "let (h, byte) = self.memory(word_lo, word_hi, None);",
                "let (h, byte) = self.memory(word_lo, word_hi, None, false);",
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/shader.rs",
        "b49bc6def69b7d91d8a90d9fe4d5df6daebe4678",
        [
            [
                (
                    "/// - the root UAV `u<SLOT_FAULTS>` takes the page numbers of accesses that\n"
                    "///   found no copy ([`MEMORY_FAULTS`] dwords, dword 0 a sink), which the\n"
                    "///   host reads afterwards to make those copies for the frames to come."
                ),
                (
                    "/// - the root UAV `u<SLOT_FAULTS>` holds one fault bit per directory page;\n"
                    "///   a second equal-sized bitmap records mapped pages targeted by raw writes."
                    "\n"
                    "///   The host consumes both only after the relevant submission completes."
                ),
            ],
            [
                "pub const MEMORY_FAULTS: u32 = 4096;",
                "pub const MEMORY_FAULTS: u32 = MEMORY_PAGES.div_ceil(32);",
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/host.rs",
        "cb57a59f989dfa21eb6bbd0b60abe2042c5041fe",
        [
            [
                "    budget_zeroed: bool,",
                (
                    "    budget_zeroed: bool,\n"
                    "    /// Experimental per-list feedback, retained until list reset.\n"
                    "    scoped_faults: Option<(ID3D12Resource, usize, u64)>,"
                ),
            ],
            [
                "    /// Keeps `object` alive until the list is reset.",
                (
                    "    /// One two-plane feedback buffer for this list, held through completion.\n"
                    "    pub(crate) fn scoped_fault_bitmap(&self) -> Option<u64> {\n"
                    "        let mut deferred = self.deferred();\n"
                    "        if let Some((_, _, gpu)) = &deferred.scoped_faults {\n"
                    "            return Some(*gpu);\n"
                    "        }\n"
                    "        let bytes = u64::from(victory_shader::emit::MEMORY_FAULTS) * 8;\n"
                    "        let (buffer, data) = host()?.shared_buffer(bytes)?;\n"
                    "        // SAFETY: fresh mapped allocation of bytes bytes.\n"
                    "        unsafe { std::ptr::write_bytes(data, 0, bytes as usize) };\n"
                    "        let gpu = unsafe { buffer.GetGPUVirtualAddress() };\n"
                    "        deferred.scoped_faults = Some((buffer, data as usize, gpu));\n"
                    "        Some(gpu)\n"
                    "    }\n"
                    "\n"
                    "    fn scoped_feedback(&self) -> Option<ScopedFeedback> {\n"
                    "        let deferred = self.deferred();\n"
                    "        let (buffer, data, gpu) = deferred.scoped_faults.clone()?;\n"
                    "        Some(ScopedFeedback { buffer, data, gpu, raw_builder: deferred.raw_bui"
                    "lder })\n"
                    "    }\n"
                    "\n"
                    "    /// Keeps `object` alive until the list is reset."
                ),
            ],
            [
                "        submitting(3, runs.len());\n        // What shaders wrote goes back",
                (
                    "        let completed = unsafe { self.fence.GetCompletedValue() };\n"
                    "        if fault_fence_ready(completed, *submitted) {\n"
                    "            drain_feedback(&submission_feedback(runs));\n"
                    "        }\n"
                    "        submitting(3, runs.len());\n"
                    "        // What shaders wrote goes back"
                ),
            ],
            [
                "/// After `list` has run: the texels its read-backs copied into host",
                (
                    "struct ScopedFeedback {\n"
                    "    // Keep the mapping alive until the completed fence is observed.\n"
                    "    #[allow(dead_code)]\n"
                    "    buffer: ID3D12Resource,\n"
                    "    data: usize,\n"
                    "    #[allow(dead_code)]\n"
                    "    gpu: u64,\n"
                    "    raw_builder: bool,\n"
                    "}\n"
                    "\n"
                    "fn submission_feedback(runs: &[&HostList]) -> Vec<ScopedFeedback> {\n"
                    "    let mut seen = std::collections::HashSet::new();\n"
                    "    runs.iter().filter_map(|list| list.scoped_feedback())\n"
                    "        .filter(|feedback| seen.insert(feedback.data)).collect()\n"
                    "}\n"
                    "\n"
                    "/// Caller verifies the fence. The retained resource owns the mapping.\n"
                    "/// Count dirty targets only: untracked view stores and actual byte\n"
                    "/// differences are not represented by this telemetry.\n"
                    "fn drain_feedback(buffers: &[ScopedFeedback]) {\n"
                    "    let mut missing = Vec::new();\n"
                    "    let mut dirty = std::collections::HashSet::new();\n"
                    "    let words = victory_shader::emit::MEMORY_FAULTS as usize;\n"
                    "    let mut builder_missing = false;\n"
                    "    for feedback in buffers {\n"
                    "        let data = feedback.data;\n"
                    "        for word in 0..words {\n"
                    "            let faults = unsafe { (data as *mut u32).add(word) };\n"
                    "            let writes = unsafe { faults.add(words) };\n"
                    "            let fault_bits = unsafe { faults.read_volatile() };\n"
                    "            let dirty_bits = unsafe { writes.read_volatile() };\n"
                    "            if fault_bits != 0 {\n"
                    "                builder_missing |= builder_fault_observed(feedback.raw_builder"
                    ", fault_bits);\n"
                    "                missing.extend(crate::memory::fault_pages(word as u32, fault_b"
                    "its));\n"
                    "                unsafe { faults.write_volatile(0) };\n"
                    "            }\n"
                    "            if dirty_bits != 0 {\n"
                    "                dirty.extend(crate::memory::fault_pages(word as u32, dirty_bit"
                    "s));\n"
                    "                unsafe { writes.write_volatile(0) };\n"
                    "            }\n"
                    "        }\n"
                    "    }\n"
                    "    if !missing.is_empty() || !dirty.is_empty() {\n"
                    "        tracing::debug!(missing = missing.len(), dirty_pages = dirty.len(),\n"
                    "            \"completed raw memory feedback\");\n"
                    "    }\n"
                    "    crate::memory::report_completed_faults(missing);\n"
                    "    if builder_missing {\n"
                    "        crate::pipeline::note_builder_memory_fault();\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "fn builder_fault_observed(raw_builder: bool, bits: u32) -> bool {\n"
                    "    raw_builder && bits != 0\n"
                    "}\n"
                    "\n"
                    "fn fault_fence_ready(completed: u64, expected: u64) -> bool {\n"
                    "    completed != u64::MAX && completed >= expected\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod scoped_fault_bitmap_tests {\n"
                    "    use super::{fault_fence_ready, builder_fault_observed};\n"
                    "    #[test]\n"
                    "    fn only_faulting_builder_lists_trigger_the_gate() {\n"
                    "        assert!(!builder_fault_observed(false, 1));\n"
                    "        assert!(!builder_fault_observed(true, 0));\n"
                    "        assert!(builder_fault_observed(true, 0x8000_0000));\n"
                    "    }\n"
                    "    #[test]\n"
                    "    fn completion_requires_valid_fence() {\n"
                    "        assert!(!fault_fence_ready(4, 5));\n"
                    "        assert!(fault_fence_ready(5, 5));\n"
                    "        assert!(fault_fence_ready(6, 5));\n"
                    "        assert!(!fault_fence_ready(u64::MAX, 5));\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "/// After `list` has run: the texels its read-backs copied into host"
                ),
            ],
            [
                "struct Sent {\n    /// Its number among the submissions started.",
                (
                    "struct Sent {\n"
                    "    feedback: Vec<ScopedFeedback>,\n"
                    "    /// Its number among the submissions started."
                ),
            ],
            [
                "struct Flight {\n    number: u64,",
                "struct Flight {\n    feedback: Vec<ScopedFeedback>,\n    number: u64,",
            ],
            [
                "            let sent = Sent {\n                number: this_submission,",
                (
                    "            let sent = Sent {\n"
                    "                feedback: submission_feedback(runs),\n"
                    "                number: this_submission,"
                ),
            ],
            [
                "            items.push(Late::Run(Flight {\n                number: sent.number,",
                (
                    "            items.push(Late::Run(Flight {\n"
                    "                feedback: sent.feedback,\n"
                    "                number: sent.number,"
                ),
            ],
            [
                "            items.push(Late::Run(Flight {\n                number,\n",
                (
                    "            items.push(Late::Run(Flight {\n"
                    "                feedback: sent.feedback,\n"
                    "                number,\n"
                ),
            ],
            [
                (
                    "                let plans: Vec<&CardPlan> = flights.iter().filter_map(|f| f.ca"
                    "rd.as_ref()).collect();"
                ),
                (
                    "                let completed = unsafe { self.fence.GetCompletedValue() };\n"
                    "                for flight in &flights {\n"
                    "                    if fault_fence_ready(completed, flight.fence) {\n"
                    "                        drain_feedback(&flight.feedback);\n"
                    "                    }\n"
                    "                }\n"
                    "                let plans: Vec<&CardPlan> = flights.iter().filter_map(|f| f.ca"
                    "rd.as_ref()).collect();"
                ),
            ],
            [
                (
                    "                    if let Some(card) = &flight.card {\n"
                    "                        self.card_back(card, submitted, &mut seen);"
                ),
                (
                    "                    let completed = unsafe { self.fence.GetCompletedValue() };"
                    "\n"
                    "                    if fault_fence_ready(completed, flight.fence) {\n"
                    "                        drain_feedback(&flight.feedback);\n"
                    "                    }\n"
                    "                    if let Some(card) = &flight.card {\n"
                    "                        self.card_back(card, submitted, &mut seen);"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/intersect.rs",
        "78a1d99ed40ac200fd8c227c8c5462506788bf3b",
        [
            [
                "        self.memory(low, high, guard)",
                "        self.memory(low, high, guard, false)",
            ],
        ],
    ],
]

def normalize(data):
    return data.replace(b"\r\n", b"\n")

def transform(data, edits):
    source = normalize(data).decode("utf-8")
    for before, after in edits:
        if source.count(before) != 1:
            raise ValueError("Fault bitmap anchor differs.")
        source = source.replace(before, after)
    updated = source.encode("utf-8")
    return updated.replace(b"\n", b"\r\n") if b"\r\n" in data else updated

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    root = args.checkout.resolve()
    try:
        if not (root / ".git").exists():
            raise ValueError("Separate Git checkout required.")
        pending = {}
        for path, expected, edits in SPECS:
            target = root / path
            if target.resolve() != target or not target.is_file():
                raise ValueError("Invalid source path.")
            original = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=root)
            if blob_hash(normalize(original)) != expected:
                raise ValueError("Pinned source differs.")
            if path == SPECS[0][0]:
                predecessor = memory_patch(path, original)
            elif path == SPECS[1][0]:
                predecessor = lighting_patch(original)
            elif path == SPECS[3][0]:
                predecessor = patch_write_index(patch_scratch(memory_patch(path, original)))
            else:
                predecessor = original
            current = target.read_bytes()
            if normalize(current) != normalize(predecessor):
                raise ValueError("Apply the reviewed memory and lighting candidates first.")
            pending[target] = transform(current, edits)
        if args.apply:
            for target, data in pending.items():
                target.write_bytes(data)
            print("Experimental fault bitmap applied.")
        else:
            print("Fault bitmap source checks passed; dry run only.")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print("Fault bitmap preparation failed.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
