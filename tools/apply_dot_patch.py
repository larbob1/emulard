#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Add shader arithmetic, compare exchange, mask and memory budget fixes."""
import argparse
from pathlib import Path
import subprocess
import sys
from apply_memory_patch import blob_hash
from apply_lighting_patch import patch_source as lighting_patch
from apply_fault_bitmap import SPECS as FEEDBACK_SPECS, transform as feedback_patch

SPECS = [
    [
        "crates/victory-shader/src/emit/lower.rs",
        "600139ae89213d68ea4256d01c5b435e030b0c49",
        [
            [
                (
                    "            \"v_mad_u64_u32\" => {"
                ),
                (
                    "            \"v_dot4c_i32_i8\" => {\n"
                    "                if v.clamp || v.abs != 0 || v.neg != 0 || v.neg_hi != 0\n"
                    "                    || v.omod != 0 || v.sdwa.is_some() || v.dpp.is_some()\n"
                    "                {\n"
                    "                    return Err(\"modifiers on a byte dot accumulator\");\n"
                    "                }\n"
                    "                let Some(Operand::Vector { reg, .. }) = v.dst else {\n"
                    "                    return Err(\"a missing byte dot accumulator\");\n"
                    "                };\n"
                    "                let a = s(self, 0)?;\n"
                    "                let b = s(self, 1)?;\n"
                    "                let mut result = self.i32_of(inst.read(Reg::V(reg)).ok_or(\"a m"
                    "issing byte dot accumulator\")?)?;\n"
                    "                // Extract signed bytes and accumulate with wrapping integer\n"
                    "                // arithmetic, without requiring a native packed-dot intrinsic"
                    ".\n"
                    "                let shift24 = self.s.m.i32(24);\n"
                    "                for lane in 0..4 {\n"
                    "                    let shift = self.s.m.i32(8 * lane);\n"
                    "                    let byte = |l: &mut Self, x| {\n"
                    "                        let x = l.s.m.bin(c, Bin::LShr, x, shift);\n"
                    "                        let x = l.s.m.bin(c, Bin::Shl, x, shift24);\n"
                    "                        l.s.m.bin(c, Bin::AShr, x, shift24)\n"
                    "                    };\n"
                    "                    let x = byte(self, a);\n"
                    "                    let y = byte(self, b);\n"
                    "                    let product = self.s.m.bin(c, Bin::Mul, x, y);\n"
                    "                    result = self.s.m.bin(c, Bin::Add, result, product);\n"
                    "                }\n"
                    "                int(self, result)\n"
                    "            }\n"
                    "            \"v_dot4_i32_i8\" | \"v_dot4_u32_u8\" | \"v_dot2_i32_i16\" | \"v_dot2_u32"
                    "_u16\" => {\n"
                    "                if v.clamp || v.neg != 0 || v.neg_hi != 0 || v.abs != 0\n"
                    "                    || v.omod != 0 || v.sdwa.is_some() || v.dpp.is_some()\n"
                    "                {\n"
                    "                    return Err(\"modifiers on a packed byte dot product\");\n"
                    "                }\n"
                    "                let signed = matches!(name, \"v_dot4_i32_i8\" | \"v_dot2_i32_i16\""
                    ");\n"
                    "                let bits = if name.contains(\"dot2\") { 16u32 } else { 8u32 };\n"
                    "                let mut packed = Vec::with_capacity(2);\n"
                    "                for k in 0..2 {\n"
                    "                    let x = s(self, k)?;\n"
                    "                    let lo_high = v.opsel & (1 << k) != 0;\n"
                    "                    let hi_high = v.opsel_hi & (1 << k) != 0;\n"
                    "                    let shift = self.s.m.i32(16);\n"
                    "                    let mask = self.s.m.i32(0xffff);\n"
                    "                    let lo = self.s.m.bin(c, Bin::And, x, mask);\n"
                    "                    let hi = self.s.m.bin(c, Bin::LShr, x, shift);\n"
                    "                    let upper = self.s.m.bin(c, Bin::Shl, if hi_high { hi } el"
                    "se { lo }, shift);\n"
                    "                    packed.push(self.s.m.bin(c, Bin::Or, if lo_high { hi } els"
                    "e { lo }, upper));\n"
                    "                }\n"
                    "                let mut total = s(self, 2)?;\n"
                    "                for k in 0..(32 / bits) {\n"
                    "                    let shift = self.s.m.i32(bits * k);\n"
                    "                    let mask = self.s.m.i32((1 << bits) - 1);\n"
                    "                    let extend = |l: &mut Self, x: V| {\n"
                    "                        let x = l.s.m.bin(c, Bin::LShr, x, shift);\n"
                    "                        if signed {\n"
                    "                            let shift24 = l.s.m.i32(32 - bits);\n"
                    "                            let x = l.s.m.bin(c, Bin::Shl, x, shift24);\n"
                    "                            l.s.m.bin(c, Bin::AShr, x, shift24)\n"
                    "                        } else {\n"
                    "                            l.s.m.bin(c, Bin::And, x, mask)\n"
                    "                        }\n"
                    "                    };\n"
                    "                    let a = extend(self, packed[0]);\n"
                    "                    let b = extend(self, packed[1]);\n"
                    "                    let product = self.s.m.bin(c, Bin::Mul, a, b);\n"
                    "                    total = self.s.m.bin(c, Bin::Add, total, product);\n"
                    "                }\n"
                    "                int(self, total)\n"
                    "            }\n"
                    "            \"v_mad_u64_u32\" | \"v_mad_i64_i32\" => {"
                ),
            ],
            [
                (
                    "        let d = data.as_ref().ok_or(\"global atomic data\")?;\n"
                    "        let v = self.vgprs(inst, d, 1)?[0];"
                ),
                (
                    "        let d = data.as_ref().ok_or(\"global atomic data\")?;\n"
                    "        let vals = self.vgprs(inst, d, if op == \"cmpswap\" { 2 } else { 1 })?;\n"
                    "        let v = vals[0];"
                ),
            ],
            [
                (
                    "            \"swap\" => Some((8, v)),\n"
                    "            \"fmin\" | \"fmax\" => None,"
                ),
                (
                    "            \"swap\" => Some((8, v)),\n"
                    "            \"cmpswap\" | \"inc\" | \"dec\" | \"csub\" | \"fmin\" | \"fmax\" => None,"
                ),
            ],
            [
                (
                    "        let at = self.begin_guarded(guard);\n"
                    "        let was = match simple {"
                ),
                (
                    "        let guard = if matches!(op, \"inc\" | \"dec\" | \"csub\") {\n"
                    "            let mapped = self.raw_mapping_present.take().expect(\"directory loo"
                    "kup predicate\");\n"
                    "            Some(guard.map_or(mapped, |g| self.s.m.bin(c, Bin::And, mapped, g)"
                    "))\n"
                    "        } else { guard };\n"
                    "        let at = self.begin_guarded(guard);\n"
                    "        let was = match simple {"
                ),
            ],
            [
                (
                    "        let was = match simple {\n"
                    "            Some((code, x)) => {"
                ),
                (
                    "        let was = match simple {\n"
                    "            None if op == \"cmpswap\" => {\n"
                    "                // The decoded data pair is replacement then comparand.\n"
                    "                // The returned dword is the old memory value.\n"
                    "                self.s.op(self.cur, \"atomicCompareExchange.i32\",\n"
                    "                    Attr::NoUnwind, i32t, 79, &[h, byte, iu, iu, vals[1], v])\n"
                    "            }\n"
                    "            None if matches!(op, \"inc\" | \"dec\" | \"csub\") => {\n"
                    "                self.atomic_wrap_counter(h, [byte, iu, iu], v, op)\n"
                    "            }\n"
                    "            Some((code, x)) => {"
                ),
            ],
            [
                (
                    "            st.bools\n"
                    "                .support(b)\n"
                    "                .iter()\n"
                    "                .any(|a| matches!(a, Atom::Lane(v) if firsts.contains(v)))"
                ),
                (
                    "            st.bools.support(b).into_iter().any(|a| {\n"
                    "                matches!(a, Atom::Lane(v) if firsts.contains(&v))\n"
                    "                    && st.bools.requires_positive_atom(b, a)\n"
                    "            })"
                ),
            ],
            [
                (
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
                (
                    "    #[test]\n"
                    "    fn raw_compare_exchange_lowering() {\n"
                    "        for glc in [false, true] {\n"
                    "            let mut words = vec![\n"
                    "                0x7E02_0280, // v1: byte offset zero\n"
                    "                0x7E04_0287, // v2: replacement 7\n"
                    "                0x7E06_0283, // v3: comparand 3\n"
                    "                0xDC00_8000 | (0x31 << 18) | ((glc as u32) << 16),\n"
                    "                0x0400_0201, // v4 result, data v[2:3], base s[0:1], v1\n"
                    "                0xBF8C_0000,\n"
                    "            ];\n"
                    "            if glc {\n"
                    "                words.extend([0xDC70_8004, 0x0000_0401]);\n"
                    "            }\n"
                    "            words.push(S_ENDPGM);\n"
                    "            let layout = vec![root(RootType::Constants, 0, 0), root(RootType::"
                    "Constants, 1, 1)];\n"
                    "            lower_with(&words, layout, vec![]).unwrap();\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
            ],
            [
                (
                    "fn all_lane_blocks(st: &Structured) -> Option<Vec<bool>> {"
                ),
                (
                    "/// The current wave-base allocator reserves 32 consecutive logical\n"
                    "/// lanes for each host wave. A short wave must not reserve a full slot\n"
                    "/// ahead of a full wave, which would produce out-of-range thread IDs.\n"
                    "fn split_group_supported(group: u32) -> bool {\n"
                    "    group != 0 && (group <= 32 || group % 32 == 0)\n"
                    "}\n"
                    "\n"
                    "/// First logical thread index that belongs to an unpaired lower half.\n"
                    "/// None when every emulated console wave has its upper half.\n"
                    "fn lone_half_start(group: u32) -> Option<u32> {\n"
                    "    (group % 64 != 0).then(|| group / 64 * 64)\n"
                    "}\n"
                    "\n"
                    "/// A scalar condition can differ between console waves even when it\n"
                    "/// is uniform within each wave. Until group-uniformity is proven, do not\n"
                    "/// insert group rendezvous into such a multi-wave control-flow program.\n"
                    "fn split_meetings_supported(group: u32, branches: bool, meetings: bool) -> boo"
                    "l {\n"
                    "    group <= 64 || !branches || !meetings\n"
                    "}\n"
                    "\n"
                    "/// Prove group-uniform control, including scalar loop-carried values.\n"
                    "/// Uniformity is inductive: all entry inputs used by the proof are\n"
                    "/// dispatch-wide, all candidate definitions preserve uniformity, and all\n"
                    "/// reachable branch decisions must be uniform. No per-wave mask, load,\n"
                    "/// unknown operand, or unproven branch is accepted by this proof.\n"
                    "fn group_uniform_control(p: &Program, st: &Structured, seeds: impl Iterator<It"
                    "em = Value>) -> bool {\n"
                    "    group_control(p, st, seeds, false)\n"
                    "}\n"
                    "\n"
                    "/// Conservative group reconvergence proof. All reachable paths must\n"
                    "/// terminate at one common exit; conditional single-block loops may\n"
                    "/// use the existing iteration limit, but must contain no rendezvous. Between "
                    "a\n"
                    "/// lane branch and its post-dominator, permit only lane-local operations\n"
                    "/// with no scalar changes, memory effects or cross-lane rendezvous.\n"
                    "fn reconverged_wave_control(p: &Program, st: &Structured, seeds: impl Iterator"
                    "<Item = Value>) -> bool {\n"
                    "    group_control(p, st, seeds, true)\n"
                    "}\n"
                    "\n"
                    "fn group_control(p: &Program, st: &Structured, seeds: impl Iterator<Item = Val"
                    "ue>,\n"
                    "                 reconverged: bool) -> bool {\n"
                    "    let order = crate::ir::reverse_postorder(&p.blocks);\n"
                    "    let mut rank = vec![usize::MAX; p.blocks.len()];\n"
                    "    for (i, &b) in order.iter().enumerate() {\n"
                    "        rank[b] = i;\n"
                    "    }\n"
                    "    if reconverged {\n"
                    "        // A common exit plus forward edges rules out early returns and\n"
                    "        // nonterminating lane paths before a reconvergence point.\n"
                    "        if order.iter().filter(|&&b| matches!(st.exits[b], LaneExit::End)).cou"
                    "nt() != 1 {\n"
                    "            return false;\n"
                    "        }\n"
                    "        let Some(mut all) = all_lane_blocks(st) else { return false };\n"
                    "        // A self-loop can run different numbers of iterations per lane.\n"
                    "        // Treat its entire block as divergent even if all lanes enter it.\n"
                    "        // The existing conditional-backedge limit exits via the other edge.\n"
                    "        for &b in &order {\n"
                    "            if let LaneExit::Branch { taken, not_taken, .. } = st.exits[b] {\n"
                    "                if taken == b || not_taken == b {\n"
                    "                    if b == 0 || taken == not_taken || st.wide.contains(&b) {\n"
                    "                        return false;\n"
                    "                    }\n"
                    "                    all[b] = false;\n"
                    "                }\n"
                    "            }\n"
                    "        }\n"
                    "        for &b in &order {\n"
                    "            let forward = |t: usize| rank.get(t).is_some_and(|&r| r != usize::"
                    "MAX && r > rank[b]);\n"
                    "            match st.exits[b] {\n"
                    "                LaneExit::Jump(t) if !forward(t) => return false,\n"
                    "                LaneExit::Branch { taken, not_taken, .. }\n"
                    "                    if !(forward(taken) || taken == b) || !(forward(not_taken)"
                    " || not_taken == b) => return false,\n"
                    "                LaneExit::Indirect => return false,\n"
                    "                _ => {}\n"
                    "            }\n"
                    "            if !all[b] {\n"
                    "                if st.wide.contains(&b) { return false; }\n"
                    "                for (i, inst) in p.blocks[b].insts.iter().enumerate() {\n"
                    "                    // Keep the accepted set explicit; in particular do\n"
                    "                    // not accept DPP, scalar lane reads, stores or LDS.\n"
                    "                    let compare = matches!(inst.name(),\n"
                    "                        \"v_cmp_eq_u32\" | \"v_cmp_ne_u32\" | \"v_cmp_lt_u32\" |\n"
                    "                        \"v_cmp_le_u32\" | \"v_cmp_gt_u32\" | \"v_cmp_ge_u32\" |\n"
                    "                        \"v_cmp_eq_i32\" | \"v_cmp_ne_i32\" | \"v_cmp_lt_i32\" |\n"
                    "                        \"v_cmp_le_i32\" | \"v_cmp_gt_i32\" | \"v_cmp_ge_i32\");\n"
                    "                    if !(compare || matches!(inst.name(),\n"
                    "                        \"v_mov_b32\" | \"v_add_u32\" | \"v_add_nc_u32\" |\n"
                    "                        \"v_sub_u32\" | \"v_sub_nc_u32\" | \"v_and_b32\" |\n"
                    "                        \"v_or_b32\" | \"v_xor_b32\" | \"v_lshlrev_b32\" |\n"
                    "                        \"v_lshrrev_b32\" | \"v_ashrrev_i32\"))\n"
                    "                        || !matches!(&inst.fields, Fields::Valu(v) if v.dpp.is"
                    "_none())\n"
                    "                        || inst.writes.iter().any(|&(r, v)| {\n"
                    "                            if compare {\n"
                    "                                !matches!(r, Reg::S(_)) || !(st.masks.contains"
                    "_key(&v) || st.highs.contains_key(&v))\n"
                    "                            } else { !matches!(r, Reg::V(_)) }\n"
                    "                        })\n"
                    "                        || inst.reads.iter().any(|&(r, _)| !matches!(r, Reg::V"
                    "(_) | Reg::S(0..=105) | Reg::S(EXEC) | Reg::S(127)))\n"
                    "                        || st.guards[b][i].is_some_and(|g| st.bools.support(g)"
                    ".iter().any(|a| !matches!(a, Atom::Lane(_) | Atom::Constant(_) | Atom::Phi(_))"
                    "))\n"
                    "                    {\n"
                    "                        return false;\n"
                    "                    }\n"
                    "                }\n"
                    "            }\n"
                    "        }\n"
                    "    }\n"
                    "    let plain = |v: Value| {\n"
                    "        !st.masks.contains_key(&v) && !st.highs.contains_key(&v)\n"
                    "            && !st.scc_some.contains_key(&v)\n"
                    "    };\n"
                    "    let scalar = |r: Reg| matches!(r, Reg::S(0..=105) | Reg::Scc);\n"
                    "    let mut uniform: HashSet<Value> = seeds.filter(|&v| plain(v)).collect();\n"
                    "    let mut dependencies: HashMap<Value, Vec<Value>> = HashMap::new();\n"
                    "    for &b in &order {\n"
                    "        let block = &p.blocks[b];\n"
                    "        // The existing lowering aborts an unconditional back edge at\n"
                    "        // its iteration limit. Keep those loops out of this candidate.\n"
                    "        if matches!(block.exit, Exit::Indirect)\n"
                    "            || matches!(block.exit, Exit::Jump(t) if rank[t] <= rank[b])\n"
                    "            || matches!(st.exits[b], LaneExit::Jump(t) if rank[t] <= rank[b]) "
                    "{\n"
                    "            return false;\n"
                    "        }\n"
                    "        for phi in &block.phis {\n"
                    "            // Uniform incoming values alone do not prove a phi uniform\n"
                    "            // when divergent predecessors can select different values.\n"
                    "            if reconverged && scalar(phi.reg) && phi.args.first().is_some_and("
                    "|first| phi.args.iter().any(|v| v != first)) {\n"
                    "                continue;\n"
                    "            }\n"
                    "            if b != 0 && scalar(phi.reg) && plain(phi.value)\n"
                    "                && !phi.args.is_empty() && phi.args.len() == block.preds.len()"
                    "\n"
                    "                && block.preds.iter().all(|&q| rank[q] != usize::MAX) {\n"
                    "                dependencies.insert(phi.value, phi.args.clone());\n"
                    "            }\n"
                    "        }\n"
                    "        for (i, inst) in block.insts.iter().enumerate() {\n"
                    "            let pure = matches!(inst.name(),\n"
                    "                \"s_mov_b32\" | \"s_mov_b64\" | \"s_add_u32\" | \"s_add_i32\" |\n"
                    "                \"s_sub_u32\" | \"s_sub_i32\" | \"s_and_b32\" | \"s_or_b32\" |\n"
                    "                \"s_xor_b32\" | \"s_not_b32\" | \"s_min_u32\" | \"s_max_u32\" |\n"
                    "                \"s_min_i32\" | \"s_max_i32\" | \"s_mul_i32\" | \"s_mulk_i32\" |\n"
                    "                \"s_lshl_b32\" | \"s_lshr_b32\" | \"s_ashr_i32\" |\n"
                    "                \"s_andn2_b32\" | \"s_orn2_b32\" | \"s_nand_b32\" | \"s_nor_b32\" |\n"
                    "                \"s_xnor_b32\" | \"s_bfe_u32\" | \"s_bfe_i32\" | \"s_cselect_b32\" |\n"
                    "                \"s_cmp_eq_u32\" | \"s_cmp_lg_u32\" | \"s_cmp_gt_u32\" |\n"
                    "                \"s_cmp_ge_u32\" | \"s_cmp_lt_u32\" | \"s_cmp_le_u32\" |\n"
                    "                \"s_cmp_eq_i32\" | \"s_cmp_lg_i32\" | \"s_cmp_gt_i32\" |\n"
                    "                \"s_cmp_ge_i32\" | \"s_cmp_lt_i32\" | \"s_cmp_le_i32\");\n"
                    "            let Fields::Sop { src, .. } = &inst.fields else { continue };\n"
                    "            let operands = src.iter().all(|op| match *op {\n"
                    "                Operand::Scalar { code: NULL, .. } => true,\n"
                    "                Operand::Scalar { code, dwords } => {\n"
                    "                    u16::from(code) + u16::from(dwords) <= 106\n"
                    "                        && (0..dwords).all(|k| inst.read(Reg::S(code + k)).is_"
                    "some())\n"
                    "                }\n"
                    "                Operand::Const(k) => (128..=208).contains(&k),\n"
                    "                Operand::Literal(_) => true,\n"
                    "                _ => false,\n"
                    "            });\n"
                    "            if !pure || !operands || st.guards[b][i].is_some()\n"
                    "                || !inst.reads.iter().all(|&(r, _)| scalar(r))\n"
                    "                || !inst.writes.iter().all(|&(r, v)| scalar(r) && plain(v)) {\n"
                    "                continue;\n"
                    "            }\n"
                    "            for &(_, v) in &inst.writes {\n"
                    "                dependencies.insert(v, inst.reads.iter().map(|&(_, v)| v).coll"
                    "ect());\n"
                    "            }\n"
                    "        }\n"
                    "    }\n"
                    "    // Start optimistically with pure definitions, then remove any\n"
                    "    // depending on unknown values. Reverse edges propagate rejection\n"
                    "    // through phi cycles in linear work rather than rescanning the IR.\n"
                    "    uniform.extend(dependencies.keys().copied());\n"
                    "    let mut users: HashMap<Value, Vec<Value>> = HashMap::new();\n"
                    "    let mut reject = Vec::new();\n"
                    "    for (&v, reads) in &dependencies {\n"
                    "        if reads.iter().any(|r| !uniform.contains(r)) {\n"
                    "            reject.push(v);\n"
                    "        }\n"
                    "        for &r in reads {\n"
                    "            users.entry(r).or_default().push(v);\n"
                    "        }\n"
                    "    }\n"
                    "    while let Some(v) = reject.pop() {\n"
                    "        if uniform.remove(&v) {\n"
                    "            if let Some(next) = users.get(&v) {\n"
                    "                reject.extend(next.iter().copied());\n"
                    "            }\n"
                    "        }\n"
                    "    }\n"
                    "    for &b in &order {\n"
                    "        match st.exits[b] {\n"
                    "            LaneExit::Branch { when, .. } => {\n"
                    "                // Scalar conditions must still be group-uniform. Only\n"
                    "                // explicit per-lane predicates may diverge in the\n"
                    "                // lane-local candidate proved above.\n"
                    "                if st.wide.contains(&b) || !st.bools.support(when).iter().all("
                    "|a| {\n"
                    "                    matches!(a, Atom::Uniform(v) if uniform.contains(v))\n"
                    "                        || reconverged && matches!(a, Atom::Lane(_) | Atom::Co"
                    "nstant(_))\n"
                    "                }) {\n"
                    "                    return false;\n"
                    "                }\n"
                    "            }\n"
                    "            LaneExit::Indirect => return false,\n"
                    "            _ => {}\n"
                    "        }\n"
                    "    }\n"
                    "    true\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod wave_tail_tests {\n"
                    "    use super::{lone_half_start, split_group_supported, split_meetings_support"
                    "ed, meeting_mode, group_uniform_control};\n"
                    "\n"
                    "    #[test]\n"
                    "    fn whole_host_waves_or_single_short_wave() {\n"
                    "        for n in [1, 16, 32, 64, 96, 128, 1024] {\n"
                    "            assert!(split_group_supported(n), \"{n}\");\n"
                    "        }\n"
                    "        for n in [0, 33, 48, 63, 65, 95, 97] {\n"
                    "            assert!(!split_group_supported(n), \"{n}\");\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn meetings_require_group_uniform_control() {\n"
                    "        assert_eq!(meeting_mode(), 9);\n"
                    "        assert!(split_meetings_supported(64, true, true));\n"
                    "        assert!(split_meetings_supported(128, false, true));\n"
                    "        assert!(split_meetings_supported(128, true, false));\n"
                    "        assert!(!split_meetings_supported(96, true, true));\n"
                    "        assert!(!split_meetings_supported(128, true, true));\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn group_uniform_proof_distinguishes_dispatch_inputs() {\n"
                    "        let words = [\n"
                    "            0xBF06_0100u32, // scalar compare s0 and s1\n"
                    "            0xBF85_0001, // conditional branch to end\n"
                    "            0x7E02_0280,\n"
                    "            0xBF81_0000,\n"
                    "        ];\n"
                    "        let bytes: Vec<u8> = words.iter().flat_map(|w| w.to_le_bytes()).collec"
                    "t();\n"
                    "        let p = crate::ir::build(&bytes, true, 8).unwrap();\n"
                    "        let st = crate::structure::structure(&p).unwrap();\n"
                    "        assert!(!group_uniform_control(&p, &st, std::iter::empty()));\n"
                    "        let seeds = p.inputs.iter().filter_map(|&(r, v)| {\n"
                    "            matches!(r, crate::ir::Reg::S(0..=1)).then_some(v)\n"
                    "        });\n"
                    "        assert!(group_uniform_control(&p, &st, seeds));\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn group_uniform_proof_accepts_scalar_counter_loop() {\n"
                    "        let words = [\n"
                    "            0xBE80_0380u32, // initialize scalar counter\n"
                    "            0x8000_8100, // increment\n"
                    "            0xBF07_8400, // compare to four\n"
                    "            0xBF85_FFFD, // conditional back edge\n"
                    "            0xBF81_0000,\n"
                    "        ];\n"
                    "        let bytes: Vec<u8> = words.iter().flat_map(|w| w.to_le_bytes()).collec"
                    "t();\n"
                    "        let p = crate::ir::build(&bytes, true, 8).unwrap();\n"
                    "        let st = crate::structure::structure(&p).unwrap();\n"
                    "        assert!(group_uniform_control(&p, &st, std::iter::empty()));\n"
                    "        // Replace the initial constant with an unproven entry SGPR.\n"
                    "        let mut words = words;\n"
                    "        words[0] = 0xBE80_0301;\n"
                    "        let bytes: Vec<u8> = words.iter().flat_map(|w| w.to_le_bytes()).collec"
                    "t();\n"
                    "        let p = crate::ir::build(&bytes, true, 8).unwrap();\n"
                    "        let st = crate::structure::structure(&p).unwrap();\n"
                    "        assert!(!group_uniform_control(&p, &st, std::iter::empty()));\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn group_uniform_proof_refuses_cycles() {\n"
                    "        let words = [0xBF82_FFFFu32];\n"
                    "        let bytes: Vec<u8> = words.iter().flat_map(|w| w.to_le_bytes()).collec"
                    "t();\n"
                    "        // If the builder rejects the nonterminating fixture, it also\n"
                    "        // cannot reach the split-wave lowering path.\n"
                    "        if let Ok(p) = crate::ir::build(&bytes, true, 8)\n"
                    "            && let Ok(st) = crate::structure::structure(&p)\n"
                    "        {\n"
                    "            assert!(!group_uniform_control(&p, &st, std::iter::empty()));\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn identifies_unpaired_lower_half() {\n"
                    "        assert_eq!(lone_half_start(32), Some(0));\n"
                    "        assert_eq!(lone_half_start(64), None);\n"
                    "        assert_eq!(lone_half_start(96), Some(64));\n"
                    "        assert_eq!(lone_half_start(128), None);\n"
                    "        assert_eq!(lone_half_start(160), Some(128));\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "fn all_lane_blocks(st: &Structured) -> Option<Vec<bool>> {"
                ),
            ],
            [
                (
                    "            if wave == 64 && host_max_wave() == 32 && (console_lanes || one_wa"
                    "ve && s.lds_dwords > 0) {"
                ),
                (
                    "            if wave == 64 && host_max_wave() == 32\n"
                    "                && split_group_supported(group)\n"
                    "                && (console_lanes || one_wave && s.lds_dwords > 0)\n"
                    "            {"
                ),
            ],
            [
                (
                    "    fn exchange_halves(&mut self, at: usize, mine: V) -> (V, V) {"
                ),
                (
                    "    fn has_upper_half(&mut self, at: usize) -> V {\n"
                    "        let group = self.s.threads.expect(\"compute\").iter().product::<u32>();\n"
                    "        let Some(start) = lone_half_start(group) else {\n"
                    "            return self.s.m.bool(true);\n"
                    "        };\n"
                    "        let thread = self.console_thread();\n"
                    "        let limit = self.s.m.i32(start);\n"
                    "        self.s.m.cmp(at, pred::IULT, thread, limit)\n"
                    "    }\n"
                    "\n"
                    "    fn exchange_halves(&mut self, at: usize, mine: V) -> (V, V) {"
                ),
            ],
            [
                (
                    "        let p1 = self.s.m.element(at, lds, k1);\n"
                    "        let lo = self.s.m.load(at, p0);\n"
                    "        let hi = self.s.m.load(at, p1);"
                ),
                (
                    "        // The last console wave can have no upper host wave (e.g. 96\n"
                    "        // threads). Read the initialized lower slot in that case, not\n"
                    "        // an unwritten LDS location, then return an empty high mask.\n"
                    "        let has_upper = self.has_upper_half(at);\n"
                    "        let safe_k1 = self.s.m.select(at, has_upper, k1, pair);\n"
                    "        let p1 = self.s.m.element(at, lds, safe_k1);\n"
                    "        let lo = self.s.m.load(at, p0);\n"
                    "        let hi = self.s.m.load(at, p1);\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        let hi = self.s.m.select(at, has_upper, hi, zero);"
                ),
            ],
            [
                (
                    "                    let (lo, hi) = (back(self, lo), back(self, hi));\n"
                    "                    match op {"
                ),
                (
                    "                    let (lo, hi) = (back(self, lo), back(self, hi));\n"
                    "                    let combined = match op {"
                ),
            ],
            [
                (
                    "                            self.s.op(c, &format!(\"binary.{sfx}\"), Attr::ReadN"
                    "one, ty, code, &[lo, hi])\n"
                    "                        }\n"
                    "                    }\n"
                    "                }\n"
                    "            }\n"
                    "        } else {\n"
                    "            r\n"
                    "        };"
                ),
                (
                    "                            self.s.op(c, &format!(\"binary.{sfx}\"), Attr::ReadN"
                    "one, ty, code, &[lo, hi])\n"
                    "                        }\n"
                    "                    };\n"
                    "                    // A missing half contributes no lanes. Zero is not\n"
                    "                    // the identity of AND or of every min/max operation.\n"
                    "                    let has_upper = self.has_upper_half(c);\n"
                    "                    self.s.m.select(c, has_upper, combined, r)\n"
                    "                }\n"
                    "            }\n"
                    "        } else {\n"
                    "            r\n"
                    "        };"
                ),
            ],
            [
                (
                    "/// a wait for the group with a shared-memory fence; the fence alone with\n"
                    "/// `VICTORY_GROUP_SYNC=0` ([`super::group_sync`]).\n"
                    "fn meeting_mode() -> u32 {\n"
                    "    if super::group_sync() == 0 { 8 } else { 1 | 8 }\n"
                    "}"
                ),
                (
                    "/// Translator-inserted meetings are part of the split-wave semantics.\n"
                    "/// A memory fence alone cannot replace the rendezvous.\n"
                    "fn meeting_mode() -> u32 {\n"
                    "    1 | 8\n"
                    "}"
                ),
            ],
            [
                (
                    "    fn run(mut self) -> Result<Lowered, Stop> {\n"
                    "        let p = self.x.p;"
                ),
                (
                    "    fn run(mut self) -> Result<Lowered, Stop> {\n"
                    "        if self.halves.is_some() {\n"
                    "            let group = self.s.threads.expect(\"compute\").iter().product::<u32>"
                    "();\n"
                    "            let meetings = self.split_lds || (!self.local && self.exchange.as_"
                    "ref().is_some_and(|e| !e.1));\n"
                    "            let gather = group > 32 && !self.local && self.exchange.is_some()\n"
                    "                && self.x.p.blocks.iter().flat_map(|b| &b.insts)\n"
                    "                    .any(|i| i.name() == \"ds_bpermute_b32\");\n"
                    "            // New gather path requires a proof even for a single console\n"
                    "            // wave; a per-lane branch must not strand a host barrier.\n"
                    "            if gather || !split_meetings_supported(group, true, meetings) {\n"
                    "                let seeds = self.x.p.inputs.iter().filter_map(|&(r, v)| {\n"
                    "                    (matches!(r, Reg::S(0..=105)) && self.params.contains_key("
                    "&v)).then_some(v)\n"
                    "                }).chain(self.x.io.inputs.iter().filter_map(|&(v, input)| {\n"
                    "                    matches!(input, Input::GroupId(_)).then_some(v)\n"
                    "                }));\n"
                    "                let safe = if gather && !self.split_lds {\n"
                    "                    group_uniform_control(self.x.p, self.x.st, seeds.clone())\n"
                    "                        || reconverged_wave_control(self.x.p, self.x.st, seeds"
                    ")\n"
                    "                } else {\n"
                    "                    group_uniform_control(self.x.p, self.x.st, seeds)\n"
                    "                };\n"
                    "                if !safe {\n"
                    "                    return Err(unsupported(0, \"group-wide meetings in independ"
                    "ently branching console waves\"));\n"
                    "                }\n"
                    "            }\n"
                    "            // D3D12 compute shaders have at most 32 KiB of group shared memor"
                    "y.\n"
                    "            if self.s.lds_dwords > 8192 {\n"
                    "                return Err(unsupported(0, \"split-wave shared memory exceeds th"
                    "e host limit\"));\n"
                    "            }\n"
                    "        }\n"
                    "        let p = self.x.p;"
                ),
            ],
            [
                (
                    "                halves = Some(s.lds_dwords);\n"
                    "                s.lds_dwords += 1;"
                ),
                (
                    "                halves = Some(s.lds_dwords);\n"
                    "                if group > 32 {\n"
                    "                    s.lds_dwords += 1;\n"
                    "                }"
                ),
            ],
            [
                (
                    "        let (e, i32t) = (self.s.entry, self.s.t.i32);\n"
                    "        let lds = self.s.lds();\n"
                    "        let k = self.s.m.i32(slot);\n"
                    "        let ptr = self.s.m.element(e, lds, k);\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        self.s.m.store(e, ptr, zero);\n"
                    "        self.group_sync(e);"
                ),
                (
                    "        let (e, i32t) = (self.s.entry, self.s.t.i32);\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        if self.s.threads.expect(\"compute\").iter().product::<u32>() <= 32 {\n"
                    "            self.wave_base = Some(zero);\n"
                    "            return Some(zero);\n"
                    "        }\n"
                    "        let lds = self.s.lds();\n"
                    "        let k = self.s.m.i32(slot);\n"
                    "        let ptr = self.s.m.element(e, lds, k);\n"
                    "        // All lanes initialize the same counter atomically before the\n"
                    "        // rendezvous. No concurrent non-atomic writes to one location.\n"
                    "        self.s.m.atomic(e, Rmw::Xchg, ptr, zero);\n"
                    "        self.group_sync(e);"
                ),
            ],
            [
                (
                    "                let a = self.s.m.cast(c, Cast::ZExt, a, i64t);\n"
                    "                let b = self.s.m.cast(c, Cast::ZExt, b, i64t);\n"
                    "                let product = self.s.m.bin(c, Bin::Mul, a, b);\n"
                    "                let r = self.s.m.bin(c, Bin::Add, product, x);\n"
                    "                let carry = self.s.m.cmp(c, pred::IULT, r, x);"
                ),
                (
                    "                let signed = name == \"v_mad_i64_i32\";\n"
                    "                if signed && (v.clamp || v.neg != 0 || v.abs != 0 || v.omod !="
                    " 0\n"
                    "                    || v.sdwa.is_some() || v.dpp.is_some()) {\n"
                    "                    return Err(\"modifiers on signed multiply-add\");\n"
                    "                }\n"
                    "                let ext = if signed { Cast::SExt } else { Cast::ZExt };\n"
                    "                let a = self.s.m.cast(c, ext, a, i64t);\n"
                    "                let b = self.s.m.cast(c, ext, b, i64t);\n"
                    "                let product = self.s.m.bin(c, Bin::Mul, a, b);\n"
                    "                let r = self.s.m.bin(c, Bin::Add, product, x);\n"
                    "                // The reference signed implementation does not establish\n"
                    "                // the flag semantics. Do not invent a lane-mask value.\n"
                    "                let carry = (!signed).then(|| self.s.m.cmp(c, pred::IULT, r, x"
                    "));"
                ),
            ],
            [
                (
                    "                if let Some(Operand::Scalar { code, .. }) = v.carry\n"
                    "                    && let Some(w) = inst.write(Reg::S(code))\n"
                    "                {\n"
                    "                    self.lane_bits.insert(w, carry);\n"
                    "                }\n"
                    "                for &(_, w) in &inst.writes {\n"
                    "                    self.vals\n"
                    "                        .entry(w)\n"
                    "                        .or_insert(Val::Missing(\"a lane mask read as data\"));\n"
                    "                }\n"
                    "                Ok(())\n"
                    "            }\n"
                    "            \"v_lshlrev_b64\""
                ),
                (
                    "                if let Some(Operand::Scalar { code, .. }) = v.carry\n"
                    "                    && let Some(w) = inst.write(Reg::S(code))\n"
                    "                {\n"
                    "                    if let Some(carry) = carry {\n"
                    "                        self.lane_bits.insert(w, carry);\n"
                    "                    } else {\n"
                    "                        self.lane_fail.insert(w, \"a signed multiply-add flag\")"
                    ";\n"
                    "                    }\n"
                    "                }\n"
                    "                for &(_, w) in &inst.writes {\n"
                    "                    self.vals\n"
                    "                        .entry(w)\n"
                    "                        .or_insert(Val::Missing(\"a lane mask read as data\"));\n"
                    "                }\n"
                    "                Ok(())\n"
                    "            }\n"
                    "            \"v_lshlrev_b64\""
                ),
            ],
            [
                (
                    "                                s.lds_dwords += 2 * group.div_ceil(64);"
                ),
                (
                    "                                s.lds_dwords += 2 * group.div_ceil(64);\n"
                    "                                // Reuse one dword per logical thread for\n"
                    "                                // cross-half gather permutations.\n"
                    "                                if group > 32 && insts().any(|i| i.name() == \""
                    "ds_bpermute_b32\") {\n"
                    "                                    s.lds_dwords += group;\n"
                    "                                }"
                ),
            ],
            [
                (
                    "            if self.exchange.as_ref().is_some_and(|e| !e.1) {\n"
                    "                // a console wave of 64 run as two host waves: the lane named\n"
                    "                // may be in the other one\n"
                    "                return Err(\"a lane permute across two host waves\");\n"
                    "            }"
                ),
                (
                    "            if self.local && self.exchange.as_ref().is_some_and(|e| !e.1) {\n"
                    "                return Err(\"a lane permute in a half-wave\");\n"
                    "            }"
                ),
            ],
            [
                (
                    "            let r = self.read_lane(x, src);\n"
                    "            let reg = dst_reg.ok_or(\"a permute result\")?;"
                ),
                (
                    "            let r = if let Some((slot, false, _)) = self.exchange.as_ref() {\n"
                    "                let slot = *slot;\n"
                    "                if !self.all_lanes(self.cur_ir) {\n"
                    "                    need(self.cur_ir);\n"
                    "                    return Err(\"a lane permute where not every lane runs\");\n"
                    "                }\n"
                    "                let group = self.s.threads.expect(\"compute\").iter().product::<"
                    "u32>();\n"
                    "                let scratch = self.s.m.i32(slot + 2 * group.div_ceil(64));\n"
                    "                let thread = self.console_thread();\n"
                    "                let own = self.s.m.bin(c, Bin::Add, scratch, thread);\n"
                    "                let lds = self.s.lds();\n"
                    "                let ptr = self.s.m.element(c, lds, own);\n"
                    "                // Each thread owns one scratch dword. Inactive source\n"
                    "                // lanes contribute zero, but still reach both meetings.\n"
                    "                self.s.m.store(c, ptr, x);\n"
                    "                self.group_sync(c);\n"
                    "                let mask = self.s.m.i32(!63);\n"
                    "                let base = self.s.m.bin(c, Bin::And, thread, mask);\n"
                    "                let target = self.s.m.bin(c, Bin::Add, base, src);\n"
                    "                let count = self.s.m.i32(group);\n"
                    "                let present = self.s.m.cmp(c, pred::IULT, target, count);\n"
                    "                let safe = self.s.m.select(c, present, target, thread);\n"
                    "                let at = self.s.m.bin(c, Bin::Add, scratch, safe);\n"
                    "                let ptr = self.s.m.element(c, lds, at);\n"
                    "                let value = self.s.m.load(c, ptr);\n"
                    "                let zero = self.s.m.i32(0);\n"
                    "                let value = self.s.m.select(c, present, value, zero);\n"
                    "                // Finish all reads before any thread reuses scratch.\n"
                    "                self.group_sync(c);\n"
                    "                value\n"
                    "            } else {\n"
                    "                self.read_lane(x, src)\n"
                    "            };\n"
                    "            let reg = dst_reg.ok_or(\"a permute result\")?;"
                ),
            ],
            [
                (
                    "        self.s.m.store(at, ptr, mine);\n"
                    "        self.group_sync(at);"
                ),
                (
                    "        // The value is uniform per host wave, but concurrent ordinary\n"
                    "        // stores to the same LDS location are still a data race.\n"
                    "        self.s.m.atomic(at, Rmw::Xchg, ptr, mine);\n"
                    "        self.group_sync(at);"
                ),
            ],
            [
                (
                    "    wave_base: Option<V>,"
                ),
                (
                    "    wave_base: Option<V>,\n"
                    "    // SSA predicate from the most recent raw directory lookup.\n"
                    "    raw_mapping_present: Option<V>,"
                ),
            ],
            [
                (
                    "            wave_base: None,"
                ),
                (
                    "            wave_base: None,\n"
                    "            raw_mapping_present: None,"
                ),
            ],
            [
                (
                    "        let mut missing = self.s.m.cmp(c, pred::EQ, copy, zero);"
                ),
                (
                    "        self.raw_mapping_present = Some(self.s.m.cmp(c, pred::NE, copy, zero))"
                    ";\n"
                    "        let mut missing = self.s.m.cmp(c, pred::EQ, copy, zero);"
                ),
            ],
            [
                (
                    "        if let Some(rest) = name.strip_prefix(\"global_load_\") {\n"
                    "            let n = count(rest)?;"
                ),
                (
                    "        if let Some(rest) = name.strip_prefix(\"global_load_\") {\n"
                    "            // Raw-address loads of packed flags and indices. Resolve each\n"
                    "            // byte through an aligned dword so an unaligned short can cross\n"
                    "            // a dword, directory page, or 32-bit low address boundary.\n"
                    "            let narrow = match rest {\n"
                    "                \"ubyte\" => Some((1, false)),\n"
                    "                \"sbyte\" => Some((1, true)),\n"
                    "                \"ushort\" => Some((2, false)),\n"
                    "                \"sshort\" => Some((2, true)),\n"
                    "                _ => None,\n"
                    "            };\n"
                    "            if let Some((bytes, signed)) = narrow {\n"
                    "                let Some(Operand::Vector { reg, .. }) = *dst else {\n"
                    "                    return Err(\"a global load result\");\n"
                    "                };\n"
                    "                let not3 = self.s.m.i32(!3);\n"
                    "                let three = self.s.m.i32(3);\n"
                    "                let log2_bits_per_byte = self.s.m.i32(3);\n"
                    "                let byte_mask = self.s.m.i32(255);\n"
                    "                let mut value = self.s.m.i32(0);\n"
                    "                for k in 0..bytes {\n"
                    "                    let (word_lo, word_hi) = self.address_plus(lo, hi, k);\n"
                    "                    let aligned = self.s.m.bin(c, Bin::And, word_lo, not3);\n"
                    "                    let (h, byte) = self.memory(aligned, word_hi, guard);\n"
                    "                    let mask = self.s.m.i8(1);\n"
                    "                    let r = self.s.op(\n"
                    "                        c, \"rawBufferLoad.f32\", Attr::ReadOnly, res, 139,\n"
                    "                        &[h, byte, iu, mask, align],\n"
                    "                    );\n"
                    "                    let x = self.s.m.extract(c, r, 0);\n"
                    "                    let x = self.as_int(x);\n"
                    "                    let index = self.s.m.bin(c, Bin::And, word_lo, three);\n"
                    "                    let shift = self.s.m.bin(c, Bin::Shl, index, log2_bits_per"
                    "_byte);\n"
                    "                    let x = self.s.m.bin(c, Bin::LShr, x, shift);\n"
                    "                    let x = self.s.m.bin(c, Bin::And, x, byte_mask);\n"
                    "                    let shift = self.s.m.i32((8 * k) as u32);\n"
                    "                    let x = self.s.m.bin(c, Bin::Shl, x, shift);\n"
                    "                    value = self.s.m.bin(c, Bin::Or, value, x);\n"
                    "                }\n"
                    "                if signed {\n"
                    "                    let shift = self.s.m.i32((32 - 8 * bytes) as u32);\n"
                    "                    let x = self.s.m.bin(c, Bin::Shl, value, shift);\n"
                    "                    value = self.s.m.bin(c, Bin::AShr, x, shift);\n"
                    "                }\n"
                    "                self.write(inst, Reg::V(reg), value, guard);\n"
                    "                return Ok(());\n"
                    "            }\n"
                    "            let n = count(rest)?;"
                ),
            ],
            [
                (
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
                (
                    "    #[test]\n"
                    "    fn raw_scalar_base_global_access_lowers_narrow() {\n"
                    "        for opcode in [0x08u32, 0x09, 0x0a, 0x0b] {\n"
                    "            let words = [\n"
                    "                0x7E02_0283, // v1: byte offset 3 (crosses a dword for short)\n"
                    "                0xDC00_8000 | (opcode << 18), 0x0200_0001,\n"
                    "                0xBF8C_0000, // wait for load\n"
                    "                0xDC70_8004, 0x0000_0201, // consume result in a global store\n"
                    "                S_ENDPGM,\n"
                    "            ];\n"
                    "            let layout = vec![root(RootType::Constants, 0, 0), root(RootType::"
                    "Constants, 1, 1)];\n"
                    "            lower_with(&words, layout, vec![]).unwrap();\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
            ],
            [
                (
                    "        if let Some(rest) = name.strip_prefix(\"global_store_\") {\n"
                    "            let n = count(rest)?;"
                ),
                (
                    "        if let Some(rest) = name.strip_prefix(\"global_store_\") {\n"
                    "            if matches!(rest, \"byte\" | \"short\") {\n"
                    "                let d = data.as_ref().ok_or(\"global store data\")?;\n"
                    "                let value = self.vgprs(inst, d, 1)?[0];\n"
                    "                let short = rest == \"short\";\n"
                    "                let three = self.s.m.i32(3);\n"
                    "                let not3 = self.s.m.i32(!3);\n"
                    "                let within = self.s.m.bin(c, Bin::And, lo, three);\n"
                    "                let aligned = self.s.m.bin(c, Bin::And, lo, not3);\n"
                    "                let shift = self.s.m.bin(c, Bin::Shl, within, three);\n"
                    "                let ones = self.s.m.i32(if short { 0xffff } else { 0xff });\n"
                    "                let value = self.s.m.bin(c, Bin::And, value, ones);\n"
                    "                let mask = self.s.m.bin(c, Bin::Shl, ones, shift);\n"
                    "                let bits = self.s.m.bin(c, Bin::Shl, value, shift);\n"
                    "                let (h, byte) = self.memory(aligned, hi, guard);\n"
                    "                let mapped = self.raw_mapping_present.take().expect(\"directory"
                    " lookup predicate\");\n"
                    "                let active = guard.map_or(mapped, |g| self.s.m.bin(c, Bin::And"
                    ", mapped, g));\n"
                    "                let at = self.begin_guarded(Some(active));\n"
                    "                self.raw_masked_store(h, byte, mask, bits);\n"
                    "                self.end_guarded(at, &[]);\n"
                    "                if short {\n"
                    "                    // Only a halfword starting at byte 3 needs a second\n"
                    "                    // lookup. Resolve it independently, even across pages.\n"
                    "                    let c = self.cur;\n"
                    "                    let crosses = self.s.m.cmp(c, pred::EQ, within, three);\n"
                    "                    let active = guard.map_or(crosses, |g| self.s.m.bin(c, Bin"
                    "::And, crosses, g));\n"
                    "                    let at = self.begin_guarded(Some(active));\n"
                    "                    let (next_lo, next_hi) = self.address_plus(aligned, hi, 4)"
                    ";\n"
                    "                    let (h, byte) = self.memory(next_lo, next_hi, None);\n"
                    "                    let mapped = self.raw_mapping_present.take().expect(\"direc"
                    "tory lookup predicate\");\n"
                    "                    let second = self.begin_guarded(Some(mapped));\n"
                    "                    let mask = self.s.m.i32(0xff);\n"
                    "                    let eight = self.s.m.i32(8);\n"
                    "                    let bits = self.s.m.bin(self.cur, Bin::LShr, value, eight)"
                    ";\n"
                    "                    self.raw_masked_store(h, byte, mask, bits);\n"
                    "                    self.end_guarded(second, &[]);\n"
                    "                    self.end_guarded(at, &[]);\n"
                    "                }\n"
                    "                return Ok(());\n"
                    "            }\n"
                    "            let n = count(rest)?;"
                ),
            ],
            [
                (
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
                (
                    "    /// Replace only the specified bits of a resident raw dword. A CAS\n"
                    "    /// retry preserves concurrent updates to neighboring packed fields.\n"
                    "    /// Never call for the null directory view.\n"
                    "    fn raw_masked_store(&mut self, h: V, byte: V, mask: V, bits: V) {\n"
                    "        let head = self.cur;\n"
                    "        let i32t = self.s.t.i32;\n"
                    "        let iu = self.s.m.undef(i32t);\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        let add = self.s.m.i32(0);\n"
                    "        let first = self.s.op(head, \"atomicBinOp.i32\", Attr::NoUnwind, i32t, 7"
                    "8,\n"
                    "                              &[h, add, byte, iu, iu, zero]);\n"
                    "        let all = self.s.m.i32(u32::MAX);\n"
                    "        let keep = self.s.m.bin(head, Bin::Xor, mask, all);\n"
                    "        let (pass, done) = (self.s.m.new_block(), self.s.m.new_block());\n"
                    "        self.s.m.terminate(head, Term::Br(pass));\n"
                    "        let seen = self.s.m.phi(pass, i32t);\n"
                    "        let retained = self.s.m.bin(pass, Bin::And, seen, keep);\n"
                    "        let wanted = self.s.m.bin(pass, Bin::Or, retained, bits);\n"
                    "        let found = self.s.op(pass, \"atomicCompareExchange.i32\", Attr::NoUnwin"
                    "d, i32t, 79,\n"
                    "                              &[h, byte, iu, iu, seen, wanted]);\n"
                    "        let retry = self.s.m.cmp(pass, pred::NE, found, seen);\n"
                    "        self.s.m.terminate(pass, Term::CondBr(retry, pass, done));\n"
                    "        self.s.m.set_phi(seen, vec![(first, head), (found, pass)]);\n"
                    "        self.cur = done;\n"
                    "    }\n"
                    "\n"
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
            ],
            [
                (
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
                (
                    "    #[test]\n"
                    "    fn raw_scalar_base_global_access_lowers_narrow_store() {\n"
                    "        for opcode in [0x18u32, 0x1a] {\n"
                    "            let words = [\n"
                    "                0x7E02_0283, // v1: byte offset 3\n"
                    "                0x7E04_0287, // v2: packed value\n"
                    "                0xDC00_8000 | (opcode << 18), 0x0000_0201,\n"
                    "                S_ENDPGM,\n"
                    "            ];\n"
                    "            let layout = vec![root(RootType::Constants, 0, 0), root(RootType::"
                    "Constants, 1, 1)];\n"
                    "            lower_with(&words, layout, vec![]).unwrap();\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
            ],
            [
                (
                    "            Some(\"add\") => Some(0),\n"
                    "            Some(\"and\") => Some(1),"
                ),
                (
                    "            Some(op) if op.ends_with(\"_x2\") => Some(u32::MAX - 6),\n"
                    "            Some(\"add\" | \"sub\") => Some(0),\n"
                    "            Some(\"inc\") => Some(u32::MAX - 1),\n"
                    "            Some(\"dec\") => Some(u32::MAX - 2),\n"
                    "            Some(\"csub\") => Some(u32::MAX - 3),\n"
                    "            Some(\"fmin\") => Some(u32::MAX - 4),\n"
                    "            Some(\"fmax\") => Some(u32::MAX - 5),\n"
                    "            Some(\"and\") => Some(1),"
                ),
            ],
            [
                (
                    "            let r = if op == u32::MAX {\n"
                    "                // cmpswap: data is (new, compare)."
                ),
                (
                    "            let r = if matches!(name, \"buffer_atomic_inc\" | \"buffer_atomic_dec"
                    "\" | \"buffer_atomic_csub\") {\n"
                    "                self.atomic_wrap_counter(h, coords, vals[0], name.strip_prefix"
                    "(\"buffer_atomic_\").unwrap())\n"
                    "            } else if matches!(name, \"buffer_atomic_fmin\" | \"buffer_atomic_fma"
                    "x\") {\n"
                    "                self.buffer_float_min_max(h, coords, vals[0], name == \"buffer_"
                    "atomic_fmax\")\n"
                    "            } else if op == u32::MAX {\n"
                    "                // cmpswap: data is (new, compare)."
                ),
            ],
            [
                (
                    "                args.push(vals[0]);\n"
                    "                self.s\n"
                    "                    .op(self.cur, \"atomicBinOp.i32\", Attr::NoUnwind, i32t, 78,"
                    " &args)"
                ),
                (
                    "                let value = if name == \"buffer_atomic_sub\" {\n"
                    "                    let zero = self.s.m.i32(0);\n"
                    "                    self.s.m.bin(self.cur, Bin::Sub, zero, vals[0])\n"
                    "                } else { vals[0] };\n"
                    "                args.push(value);\n"
                    "                self.s\n"
                    "                    .op(self.cur, \"atomicBinOp.i32\", Attr::NoUnwind, i32t, 78,"
                    " &args)"
                ),
            ],
            [
                (
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
                (
                    "    /// Unsigned bounded counters return the original dword, not the\n"
                    "    /// replacement. Compare-exchange retries serialize concurrent updates.\n"
                    "    fn atomic_wrap_counter(&mut self, h: V, coords: [V; 3], limit: V, op: &str"
                    ") -> V {\n"
                    "        let head = self.cur;\n"
                    "        let i32t = self.s.t.i32;\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        let one = self.s.m.i32(1);\n"
                    "        let add = self.s.m.i32(0);\n"
                    "        let [a, b, d] = coords;\n"
                    "        let first = self.s.op(head, \"atomicBinOp.i32\", Attr::NoUnwind, i32t, 7"
                    "8,\n"
                    "                              &[h, add, a, b, d, zero]);\n"
                    "        let (pass, done) = (self.s.m.new_block(), self.s.m.new_block());\n"
                    "        self.s.m.terminate(head, Term::Br(pass));\n"
                    "        let seen = self.s.m.phi(pass, i32t);\n"
                    "        let wanted = if op == \"csub\" {\n"
                    "            let enough = self.s.m.cmp(pass, pred::IUGE, seen, limit);\n"
                    "            let diff = self.s.m.bin(pass, Bin::Sub, seen, limit);\n"
                    "            self.s.m.select(pass, enough, diff, seen)\n"
                    "        } else if op == \"inc\" {\n"
                    "            let wrap = self.s.m.cmp(pass, pred::IUGE, seen, limit);\n"
                    "            let next = self.s.m.bin(pass, Bin::Add, seen, one);\n"
                    "            self.s.m.select(pass, wrap, zero, next)\n"
                    "        } else {\n"
                    "            let empty = self.s.m.cmp(pass, pred::EQ, seen, zero);\n"
                    "            let above = self.s.m.cmp(pass, pred::IUGT, seen, limit);\n"
                    "            let wrap = self.s.m.bin(pass, Bin::Or, empty, above);\n"
                    "            let next = self.s.m.bin(pass, Bin::Sub, seen, one);\n"
                    "            self.s.m.select(pass, wrap, limit, next)\n"
                    "        };\n"
                    "        let found = self.s.op(pass, \"atomicCompareExchange.i32\", Attr::NoUnwin"
                    "d, i32t, 79,\n"
                    "                              &[h, a, b, d, seen, wanted]);\n"
                    "        let retry = self.s.m.cmp(pass, pred::NE, found, seen);\n"
                    "        self.s.m.terminate(pass, Term::CondBr(retry, pass, done));\n"
                    "        self.s.m.set_phi(seen, vec![(first, head), (found, pass)]);\n"
                    "        self.cur = done;\n"
                    "        found\n"
                    "    }\n"
                    "\n"
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
            ],
            [
                (
                    "            \"v_mul_u32_u24\" | \"v_mul_i32_i24\" => {\n"
                    "                let (a, b) = (s(self, 0)?, s(self, 1)?);\n"
                    "                let (sh, op) = (\n"
                    "                    k(self, 8),\n"
                    "                    if name == \"v_mul_i32_i24\" {"
                ),
                (
                    "            \"v_mul_u32_u24\" | \"v_mul_i32_i24\" | \"v_mul_hi_u32_u24\" | \"v_mul_hi"
                    "_i32_i24\" => {\n"
                    "                let (a, b) = (s(self, 0)?, s(self, 1)?);\n"
                    "                let (sh, op) = (\n"
                    "                    k(self, 8),\n"
                    "                    if matches!(name, \"v_mul_i32_i24\" | \"v_mul_hi_i32_i24\") {"
                ),
            ],
            [
                (
                    "                let b = self.s.m.bin(c, op, b, sh);\n"
                    "                self.s.m.bin(c, Bin::Mul, a, b)\n"
                    "            }\n"
                    "            \"v_bfe_u32\""
                ),
                (
                    "                let b = self.s.m.bin(c, op, b, sh);\n"
                    "                if name.starts_with(\"v_mul_hi\") {\n"
                    "                    self.mul_hi(a, b, name == \"v_mul_hi_i32_i24\")\n"
                    "                } else {\n"
                    "                    self.s.m.bin(c, Bin::Mul, a, b)\n"
                    "                }\n"
                    "            }\n"
                    "            \"v_bfe_u32\""
                ),
            ],
            [
                (
                    "                \"s_bcnt1_i32_b64\" => {\n"
                    "                    let (a, b) = (half(self, 0, 0)?, half(self, 0, 1)?);"
                ),
                (
                    "                \"s_bcnt1_i32_b64\" | \"s_bcnt0_i32_b64\" => {\n"
                    "                    let (mut a, mut b) = (half(self, 0, 0)?, half(self, 0, 1)?"
                    ");\n"
                    "                    if name == \"s_bcnt0_i32_b64\" {\n"
                    "                        let ones = self.s.m.i32(u32::MAX);\n"
                    "                        a = self.s.m.bin(c, Bin::Xor, a, ones);\n"
                    "                        b = self.s.m.bin(c, Bin::Xor, b, ones);\n"
                    "                    }"
                ),
            ],
            [
                (
                    "                \"s_ff1_i32_b64\" => {\n"
                    "                    // The lowest set bit; -1 for none (as DXIL's first bit lo"
                    "w).\n"
                    "                    let (a, b) = (half(self, 0, 0)?, half(self, 0, 1)?);"
                ),
                (
                    "                \"s_ff1_i32_b64\" | \"s_ff0_i32_b64\" => {\n"
                    "                    // Search for a zero bit by complementing the input.\n"
                    "                    let (mut a, mut b) = (half(self, 0, 0)?, half(self, 0, 1)?"
                    ");\n"
                    "                    if name == \"s_ff0_i32_b64\" {\n"
                    "                        let ones = self.s.m.i32(u32::MAX);\n"
                    "                        a = self.s.m.bin(c, Bin::Xor, a, ones);\n"
                    "                        b = self.s.m.bin(c, Bin::Xor, b, ones);\n"
                    "                    }"
                ),
            ],
            [
                (
                    "            \"s_ff1_i32_b32\" | \"s_bcnt1_i32_b32\" => {\n"
                    "                // First set bit (-1 for zero, as DXIL's), or the bit count.\n"
                    "                let a = src32(self, 0)?;\n"
                    "                let op = if name == \"s_ff1_i32_b32\" { 32 } else { 31 };"
                ),
                (
                    "            \"s_ff1_i32_b32\" | \"s_bcnt1_i32_b32\" | \"s_ff0_i32_b32\" | \"s_bcnt0_i"
                    "32_b32\" => {\n"
                    "                let mut a = src32(self, 0)?;\n"
                    "                if matches!(name, \"s_ff0_i32_b32\" | \"s_bcnt0_i32_b32\") {\n"
                    "                    let ones = self.s.m.i32(u32::MAX);\n"
                    "                    a = self.s.m.bin(c, Bin::Xor, a, ones);\n"
                    "                }\n"
                    "                let op = if name.starts_with(\"s_ff\") { 32 } else { 31 };"
                ),
            ],
            [
                (
                    "                \"s_mov_b64\" => {\n"
                    "                    // Each half by itself:"
                ),
                (
                    "                \"s_brev_b64\" => {\n"
                    "                    let (a, b) = (half(self, 0, 0)?, half(self, 0, 1)?);\n"
                    "                    let i32t = self.s.t.i32;\n"
                    "                    let low = self.s.op(c, \"unary.i32\", Attr::ReadNone, i32t, "
                    "30, &[b]);\n"
                    "                    let high = self.s.op(c, \"unary.i32\", Attr::ReadNone, i32t,"
                    " 30, &[a]);\n"
                    "                    self.set(lo, Val::I32(low));\n"
                    "                    self.set(hi, Val::I32(high));\n"
                    "                    Ok(())\n"
                    "                }\n"
                    "                \"s_mov_b64\" => {\n"
                    "                    // Each half by itself:"
                ),
            ],
            [
                (
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
                (
                    "    #[test]\n"
                    "    fn raw_compare_exchange_lowering_wrap_counters() {\n"
                    "        for opcode in [0x3cu32, 0x3d, 0x34] {\n"
                    "            for glc in [false, true] {\n"
                    "                if opcode == 0x34 && !glc { continue; }\n"
                    "                let mut words = vec![\n"
                    "                    0x7E02_0280, // v1: byte offset zero\n"
                    "                    0x7E04_0287, // v2: counter limit\n"
                    "                    0xDC00_8000 | (opcode << 18) | ((glc as u32) << 16),\n"
                    "                    0x0400_0201,\n"
                    "                    0xBF8C_0000,\n"
                    "                ];\n"
                    "                if glc {\n"
                    "                    words.extend([0xDC70_8004, 0x0000_0401]);\n"
                    "                }\n"
                    "                words.push(S_ENDPGM);\n"
                    "                let layout = vec![root(RootType::Constants, 0, 0), root(RootTy"
                    "pe::Constants, 1, 1)];\n"
                    "                lower_with(&words, layout, vec![]).unwrap();\n"
                    "            }\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
            ],
            [
                (
                    "            \"cmpst_b32\" | \"max_f32\" | \"min_f32\" => None,"
                ),
                (
                    "            \"cmpst_b32\" | \"max_f32\" | \"min_f32\" | \"rsub_u32\" | \"inc_u32\" | "
                    "\"dec_u32\" | \"mskor_b32\" => None,"
                ),
            ],
            [
                (
                    "            // Compare with data0, store data1.\n"
                    "            None => self"
                ),
                (
                    "            None if matches!(op.as_str(), \"rsub_u32\" | \"inc_u32\" | \"dec_u32\" |"
                    " \"mskor_b32\") => {\n"
                    "                let data1 = if op == \"mskor_b32\" { v1.ok_or(\"an LDS mask-or op"
                    "erand\")? } else { v0 };\n"
                    "                self.lds_integer_cas(p, v0, data1, &op)\n"
                    "            }\n"
                    "            // Compare with data0, store data1.\n"
                    "            None => self"
                ),
            ],
            [
                (
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
                (
                    "    /// Integer LDS operations with no single DXIL atomic RMW equivalent.\n"
                    "    /// All successful updates linearize at compare-exchange.\n"
                    "    fn lds_integer_cas(&mut self, p: V, data0: V, data1: V, op: &str) -> V {\n"
                    "        let head = self.cur;\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        let one = self.s.m.i32(1);\n"
                    "        let all = self.s.m.i32(u32::MAX);\n"
                    "        let first = self.s.m.atomic(head, Rmw::Add, p, zero);\n"
                    "        let (pass, done) = (self.s.m.new_block(), self.s.m.new_block());\n"
                    "        self.s.m.terminate(head, Term::Br(pass));\n"
                    "        let old = self.s.m.phi(pass, self.s.t.i32);\n"
                    "        let new = match op {\n"
                    "            \"rsub_u32\" => self.s.m.bin(pass, Bin::Sub, data0, old),\n"
                    "            \"inc_u32\" => {\n"
                    "                let wrap = self.s.m.cmp(pass, pred::IUGE, old, data0);\n"
                    "                let next = self.s.m.bin(pass, Bin::Add, old, one);\n"
                    "                self.s.m.select(pass, wrap, zero, next)\n"
                    "            }\n"
                    "            \"dec_u32\" => {\n"
                    "                let empty = self.s.m.cmp(pass, pred::EQ, old, zero);\n"
                    "                let above = self.s.m.cmp(pass, pred::IUGT, old, data0);\n"
                    "                let wrap = self.s.m.bin(pass, Bin::Or, empty, above);\n"
                    "                let next = self.s.m.bin(pass, Bin::Sub, old, one);\n"
                    "                self.s.m.select(pass, wrap, data0, next)\n"
                    "            }\n"
                    "            \"mskor_b32\" => {\n"
                    "                let keep = self.s.m.bin(pass, Bin::Xor, data0, all);\n"
                    "                let kept = self.s.m.bin(pass, Bin::And, old, keep);\n"
                    "                self.s.m.bin(pass, Bin::Or, kept, data1)\n"
                    "            }\n"
                    "            _ => unreachable!(),\n"
                    "        };\n"
                    "        let found = self.s.m.cmpxchg(pass, p, old, new);\n"
                    "        let retry = self.s.m.cmp(pass, pred::NE, found, old);\n"
                    "        self.s.m.terminate(pass, Term::CondBr(retry, pass, done));\n"
                    "        self.s.m.set_phi(old, vec![(first, head), (found, pass)]);\n"
                    "        self.cur = done;\n"
                    "        found\n"
                    "    }\n"
                    "\n"
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
            ],
            [
                (
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
                (
                    "    /// Buffer floating min/max uses the same DXIL arithmetic policy as\n"
                    "    /// the global path. Exact guest NaN/denormal behavior is unverified.\n"
                    "    fn buffer_float_min_max(&mut self, h: V, coords: [V; 3], value: V, max: bo"
                    "ol) -> V {\n"
                    "        let head = self.cur;\n"
                    "        let i32t = self.s.t.i32;\n"
                    "        let f32t = self.s.t.f32;\n"
                    "        let fv = self.as_float(value);\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        let [a, b, d] = coords;\n"
                    "        let first = self.s.op(head, \"atomicBinOp.i32\", Attr::NoUnwind, i32t, 7"
                    "8,\n"
                    "                              &[h, zero, a, b, d, zero]);\n"
                    "        let (pass, done) = (self.s.m.new_block(), self.s.m.new_block());\n"
                    "        self.s.m.terminate(head, Term::Br(pass));\n"
                    "        self.cur = pass;\n"
                    "        let seen = self.s.m.phi(pass, i32t);\n"
                    "        let prev = self.as_float(seen);\n"
                    "        let wanted = self.s.op(pass, \"binary.f32\", Attr::ReadNone, f32t,\n"
                    "                               if max { 35 } else { 36 }, &[prev, fv]);\n"
                    "        let wanted = self.as_int(wanted);\n"
                    "        let found = self.s.op(pass, \"atomicCompareExchange.i32\", Attr::NoUnwin"
                    "d, i32t, 79,\n"
                    "                              &[h, a, b, d, seen, wanted]);\n"
                    "        let retry = self.s.m.cmp(pass, pred::NE, found, seen);\n"
                    "        self.s.m.terminate(pass, Term::CondBr(retry, pass, done));\n"
                    "        self.s.m.set_phi(seen, vec![(first, head), (found, pass)]);\n"
                    "        self.cur = done;\n"
                    "        found\n"
                    "    }\n"
                    "\n"
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
            ],
            [
                (
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
                (
                    "    #[test]\n"
                    "    fn raw_compare_exchange_lowering_lds_integer_cas() {\n"
                    "        for opcode in [0x02u32, 0x03, 0x04, 0x0c, 0x22, 0x23, 0x24, 0x2c] {\n"
                    "            let words = [\n"
                    "                0x7E02_0280, // v1: LDS address\n"
                    "                0x7E04_0287, // v2: data0\n"
                    "                0x7E06_0283, // v3: data1\n"
                    "                0xD800_0000 | (opcode << 18), 0x0403_0201,\n"
                    "                S_ENDPGM,\n"
                    "            ];\n"
                    "            lower_with(&words, vec![], vec![]).unwrap();\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
            ],
            [
                (
                    "pub fn set_host_max_wave(lanes: u32) {"
                ),
                (
                    "// Unknown or failed feature queries are treated as unsupported.\n"
                    "static HOST_HEAP_ATOMIC64: std::sync::atomic::AtomicBool =\n"
                    "    std::sync::atomic::AtomicBool::new(false);\n"
                    "\n"
                    "pub fn set_host_heap_atomic64(supported: bool) {\n"
                    "    HOST_HEAP_ATOMIC64.store(supported, std::sync::atomic::Ordering::Relaxed);"
                    "\n"
                    "}\n"
                    "\n"
                    "pub fn host_heap_atomic64() -> bool {\n"
                    "    HOST_HEAP_ATOMIC64.load(std::sync::atomic::Ordering::Relaxed)\n"
                    "}\n"
                    "\n"
                    "static HOST_LDS_ATOMIC64: std::sync::atomic::AtomicBool =\n"
                    "    std::sync::atomic::AtomicBool::new(false);\n"
                    "\n"
                    "pub fn set_host_lds_atomic64(supported: bool) {\n"
                    "    HOST_LDS_ATOMIC64.store(supported, std::sync::atomic::Ordering::Relaxed);\n"
                    "}\n"
                    "\n"
                    "pub fn host_lds_atomic64() -> bool {\n"
                    "    HOST_LDS_ATOMIC64.load(std::sync::atomic::Ordering::Relaxed)\n"
                    "}\n"
                    "\n"
                    "pub fn set_host_max_wave(lanes: u32) {"
                ),
            ],
            [
                (
                    "        let d = data.as_ref().ok_or(\"global atomic data\")?;"
                ),
                (
                    "        if let Some(wide_op) = op.strip_suffix(\"_x2\") {\n"
                    "            if !host_heap_atomic64() {\n"
                    "                return Err(\"64-bit descriptor-heap atomics unsupported by host"
                    "\");\n"
                    "            }\n"
                    "            let d = data.as_ref().ok_or(\"global atomic data\")?;\n"
                    "            let vals = self.vgprs(inst, d, if wide_op == \"cmpswap\" { 4 } else "
                    "{ 2 })?;\n"
                    "            let value = self.join64(vals[0], vals[1]);\n"
                    "            let compare = if wide_op == \"cmpswap\" {\n"
                    "                Some(self.join64(vals[2], vals[3]))\n"
                    "            } else { None };\n"
                    "            let (h, byte) = self.memory(lo, hi, guard);\n"
                    "            let mapped = self.raw_mapping_present.take().expect(\"directory loo"
                    "kup predicate\");\n"
                    "            // An aligned 8-byte word is entirely in a single 64 KiB page.\n"
                    "            let seven = self.s.m.i32(7);\n"
                    "            let z = self.s.m.i32(0);\n"
                    "            let low_bits = self.s.m.bin(c, Bin::And, lo, seven);\n"
                    "            let aligned = self.s.m.cmp(c, pred::EQ, low_bits, z);\n"
                    "            let valid = self.s.m.bin(c, Bin::And, mapped, aligned);\n"
                    "            let active = guard.map_or(valid, |g| self.s.m.bin(c, Bin::And, val"
                    "id, g));\n"
                    "            let at = self.begin_guarded(Some(active));\n"
                    "            let result = self.heap_atomic64(h, [byte, iu, iu], value, compare,"
                    " wide_op)?;\n"
                    "            let ty = self.s.m.int(64);\n"
                    "            let zero = self.s.m.int_const(ty, 0);\n"
                    "            let result = self.end_guarded(at, &[(result, zero)])[0];\n"
                    "            if cache.glc {\n"
                    "                let Some(Operand::Vector { reg, .. }) = *dst else {\n"
                    "                    return Err(\"a global atomic result\");\n"
                    "                };\n"
                    "                let (lo, hi) = self.split64(result);\n"
                    "                self.write(inst, Reg::V(reg), lo, guard);\n"
                    "                self.write(inst, Reg::V(reg + 1), hi, guard);\n"
                    "            }\n"
                    "            return Ok(());\n"
                    "        }\n"
                    "        let d = data.as_ref().ok_or(\"global atomic data\")?;"
                ),
            ],
            [
                (
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
                (
                    "    /// Native i64 atomics on descriptor-heap raw UAVs.\n"
                    "    fn heap_atomic64(&mut self, h: V, coords: [V; 3], value: V,\n"
                    "                     compare: Option<V>, op: &str) -> Result<V, Why> {\n"
                    "        let c = self.cur;\n"
                    "        let ty = self.s.m.int(64);\n"
                    "        self.s.flags |= flags::INT64 | flags::ATOMIC_HEAP64;\n"
                    "        let [a, b, d] = coords;\n"
                    "        if let Some(expected) = compare {\n"
                    "            return Ok(self.s.op(c, \"atomicCompareExchange.i64\", Attr::NoUnwind"
                    ",\n"
                    "                                ty, 79, &[h, a, b, d, expected, value]));\n"
                    "        }\n"
                    "        if matches!(op, \"inc\" | \"dec\") {\n"
                    "            let zero = self.s.m.int_const(ty, 0);\n"
                    "            let one = self.s.m.int_const(ty, 1);\n"
                    "            let add = self.s.m.i32(0);\n"
                    "            let first = self.s.op(c, \"atomicBinOp.i64\", Attr::NoUnwind, ty, 78"
                    ",\n"
                    "                                  &[h, add, a, b, d, zero]);\n"
                    "            let (pass, done) = (self.s.m.new_block(), self.s.m.new_block());\n"
                    "            self.s.m.terminate(c, Term::Br(pass));\n"
                    "            let seen = self.s.m.phi(pass, ty);\n"
                    "            let wanted = if op == \"inc\" {\n"
                    "                let wrap = self.s.m.cmp(pass, pred::IUGE, seen, value);\n"
                    "                let next = self.s.m.bin(pass, Bin::Add, seen, one);\n"
                    "                self.s.m.select(pass, wrap, zero, next)\n"
                    "            } else {\n"
                    "                let empty = self.s.m.cmp(pass, pred::EQ, seen, zero);\n"
                    "                let above = self.s.m.cmp(pass, pred::IUGT, seen, value);\n"
                    "                let wrap = self.s.m.bin(pass, Bin::Or, empty, above);\n"
                    "                let next = self.s.m.bin(pass, Bin::Sub, seen, one);\n"
                    "                self.s.m.select(pass, wrap, value, next)\n"
                    "            };\n"
                    "            let found = self.s.op(pass, \"atomicCompareExchange.i64\", Attr::NoU"
                    "nwind,\n"
                    "                                  ty, 79, &[h, a, b, d, seen, wanted]);\n"
                    "            let retry = self.s.m.cmp(pass, pred::NE, found, seen);\n"
                    "            self.s.m.terminate(pass, Term::CondBr(retry, pass, done));\n"
                    "            self.s.m.set_phi(seen, vec![(first, c), (found, pass)]);\n"
                    "            self.cur = done;\n"
                    "            return Ok(found);\n"
                    "        }\n"
                    "        let code = match op {\n"
                    "            \"add\" | \"sub\" => 0,\n"
                    "            \"and\" => 1,\n"
                    "            \"or\" => 2,\n"
                    "            \"xor\" => 3,\n"
                    "            \"smin\" => 4,\n"
                    "            \"smax\" => 5,\n"
                    "            \"umin\" => 6,\n"
                    "            \"umax\" => 7,\n"
                    "            \"swap\" => 8,\n"
                    "            _ => return Err(\"unsupported 64-bit integer atomic operation\"),\n"
                    "        };\n"
                    "        let value = if op == \"sub\" {\n"
                    "            let zero = self.s.m.int_const(ty, 0);\n"
                    "            self.s.m.bin(c, Bin::Sub, zero, value)\n"
                    "        } else { value };\n"
                    "        let code = self.s.m.i32(code);\n"
                    "        Ok(self.s.op(c, \"atomicBinOp.i64\", Attr::NoUnwind, ty, 78,\n"
                    "                     &[h, code, a, b, d, value]))\n"
                    "    }\n"
                    "\n"
                    "    /// `s_load_dword*` from title memory by address (`resource::MEMORY`):"
                ),
            ],
            [
                (
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
                (
                    "    #[test]\n"
                    "    fn raw_compare_exchange_lowering_wide_requires_capability() {\n"
                    "        if !super::host_heap_atomic64() {\n"
                    "            let words = [\n"
                    "                0x7E02_0280, 0x7E04_0287, 0x7E06_0280,\n"
                    "                0xDC00_8000 | (0x52 << 18), 0x0000_0201,\n"
                    "                S_ENDPGM,\n"
                    "            ];\n"
                    "            let layout = vec![root(RootType::Constants, 0, 0), root(RootType::"
                    "Constants, 1, 1)];\n"
                    "            assert!(lower_with(&words, layout, vec![]).is_err());\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn buffer_cache_invalidations_lower_as_no_ops()"
                ),
            ],
            [
                (
                    "        if used.is_some_and(|u| u.kind == ResourceType::Cbv) && !typed {"
                ),
                (
                    "        if let Some(wide_op) = name.strip_prefix(\"buffer_atomic_\").and_then(|o"
                    "p| op.strip_suffix(\"_x2\")) {\n"
                    "            if !host_heap_atomic64() {\n"
                    "                return Err(\"64-bit descriptor-heap atomics unsupported by host"
                    "\");\n"
                    "            }\n"
                    "            // Root descriptors and CBVs use a different host binding path.\n"
                    "            if matches!(src, Source::Built { .. } | Source::Constant(_))\n"
                    "                || used.is_some_and(|u| u.kind != ResourceType::Uav) {\n"
                    "                return Err(\"a 64-bit atomic without a descriptor-heap UAV\");\n"
                    "            }\n"
                    "            let byte = match index {\n"
                    "                None => off,\n"
                    "                Some(element) if used.is_some_and(|u| u.stride == 1) =>\n"
                    "                    self.s.m.bin(c, Bin::Add, element, off),\n"
                    "                _ => return Err(\"a 64-bit atomic with unknown buffer stride\"),"
                    "\n"
                    "            };\n"
                    "            let d = data.as_ref().ok_or(\"buffer atomic data\")?;\n"
                    "            let vals = self.vgprs(inst, d, if wide_op == \"cmpswap\" { 4 } else "
                    "{ 2 })?;\n"
                    "            let value = self.join64(vals[0], vals[1]);\n"
                    "            let compare = if wide_op == \"cmpswap\" {\n"
                    "                Some(self.join64(vals[2], vals[3]))\n"
                    "            } else { None };\n"
                    "            let h = self.handle(site, src, false, (0x100b, 0))?;\n"
                    "            let iu = self.s.m.undef(self.s.t.i32);\n"
                    "            let seven = self.s.m.i32(7);\n"
                    "            let zero = self.s.m.i32(0);\n"
                    "            let bits = self.s.m.bin(c, Bin::And, byte, seven);\n"
                    "            let aligned = self.s.m.cmp(c, pred::EQ, bits, zero);\n"
                    "            let active = guard.map_or(aligned, |g| self.s.m.bin(c, Bin::And, g"
                    ", aligned));\n"
                    "            let at = self.begin_guarded(Some(active));\n"
                    "            let result = self.heap_atomic64(h, [byte, iu, iu], value, compare,"
                    " wide_op)?;\n"
                    "            let ty = self.s.m.int(64);\n"
                    "            let zero = self.s.m.int_const(ty, 0);\n"
                    "            let result = self.end_guarded(at, &[(result, zero)])[0];\n"
                    "            if matches!(inst.fields, Fields::Buffer { cache, .. } if cache.glc"
                    ") {\n"
                    "                let Operand::Vector { reg, .. } = *d else { return Err(\"buffer"
                    " atomic result\") };\n"
                    "                let (lo, hi) = self.split64(result);\n"
                    "                self.write(inst, Reg::V(reg), lo, guard);\n"
                    "                self.write(inst, Reg::V(reg + 1), hi, guard);\n"
                    "            }\n"
                    "            return Ok(());\n"
                    "        }\n"
                    "        if used.is_some_and(|u| u.kind == ResourceType::Cbv) && !typed {"
                ),
            ],
            [
                (
                    "            \"v_add_nc_u16\",\n"
                    "            \"v_sub_nc_u16\","
                ),
                (
                    "            \"v_add_nc_u16\",\n"
                    "            \"v_add_nc_i16\",\n"
                    "            \"v_sub_nc_i16\",\n"
                    "            \"v_mad_u16\",\n"
                    "            \"v_mad_i16\",\n"
                    "            \"v_min3_u16\",\n"
                    "            \"v_min3_i16\",\n"
                    "            \"v_max3_u16\",\n"
                    "            \"v_max3_i16\",\n"
                    "            \"v_med3_u16\",\n"
                    "            \"v_med3_i16\",\n"
                    "            \"v_sub_nc_u16\","
                ),
            ],
            [
                (
                    "                \"v_add_nc_u16\" => self.s.m.bin(c, Bin::Add, a, b),\n"
                    "                \"v_sub_nc_u16\" => self.s.m.bin(c, Bin::Sub, a, b),"
                ),
                (
                    "                \"v_add_nc_u16\" | \"v_add_nc_i16\" => self.s.m.bin(c, Bin::Add, a"
                    ", b),\n"
                    "                \"v_sub_nc_u16\" | \"v_sub_nc_i16\" => self.s.m.bin(c, Bin::Sub, a"
                    ", b),\n"
                    "                \"v_mad_u16\" | \"v_mad_i16\" => {\n"
                    "                    let x = self.half_src(inst, 2)?;\n"
                    "                    let product = self.s.m.bin(c, Bin::Mul, a, b);\n"
                    "                    self.s.m.bin(c, Bin::Add, product, x)\n"
                    "                }\n"
                    "                \"v_min3_u16\" | \"v_min3_i16\" | \"v_max3_u16\" | \"v_max3_i16\"\n"
                    "                | \"v_med3_u16\" | \"v_med3_i16\" => {\n"
                    "                    let mut x = self.half_src(inst, 2)?;\n"
                    "                    let signed = name.ends_with(\"_i16\");\n"
                    "                    if signed { x = sext(self, x); }\n"
                    "                    let lt = if signed { pred::SLT } else { pred::IULT };\n"
                    "                    let order = self.s.m.cmp(c, lt, a, b);\n"
                    "                    let low = self.s.m.select(c, order, a, b);\n"
                    "                    let high = self.s.m.select(c, order, b, a);\n"
                    "                    let under = self.s.m.cmp(c, lt, x, low);\n"
                    "                    let over = self.s.m.cmp(c, lt, high, x);\n"
                    "                    if name.starts_with(\"v_min3\") {\n"
                    "                        self.s.m.select(c, under, x, low)\n"
                    "                    } else if name.starts_with(\"v_max3\") {\n"
                    "                        self.s.m.select(c, over, x, high)\n"
                    "                    } else {\n"
                    "                        let y = self.s.m.select(c, under, low, x);\n"
                    "                        self.s.m.select(c, over, high, y)\n"
                    "                    }\n"
                    "                }"
                ),
            ],
            [
                (
                    "                self.s\n"
                    "                    .op(c, \"legacyF32ToF16\", Attr::ReadNone, i32t, 130, &[f])\n"
                    "            } else {\n"
                    "                let k16 = self.s.m.i32(16);"
                ),
                (
                    "                if f16_nearest_on() {\n"
                    "                    self.f16_nearest(f)\n"
                    "                } else {\n"
                    "                    self.s.op(c, \"legacyF32ToF16\", Attr::ReadNone, i32t, 130, "
                    "&[f])\n"
                    "                }\n"
                    "            } else {\n"
                    "                let k16 = self.s.m.i32(16);"
                ),
            ],
            [
                (
                    "            matches!(i.fields, Fields::Image { .. } | Fields::Buffer { .. })\n"
                    "                && (i.name().contains(\"store\") || i.name().contains(\"atomic\"))"
                ),
                (
                    "            (matches!(i.fields, Fields::Image { .. } | Fields::Buffer { .. })\n"
                    "                && (i.name().contains(\"store\") || i.name().contains(\"atomic\"))"
                    ")\n"
                    "                || i.name().starts_with(\"s_buffer_atomic_\") || i.name().starts"
                    "_with(\"s_atomic_\")"
                ),
            ],
            [
                (
                    "                n.starts_with(\"ds_swizzle\")\n"
                    "                    || n.contains(\"permute\")"
                ),
                (
                    "                (n.starts_with(\"s_buffer_atomic_\") || n.starts_with(\"s_atomic_"
                    "\"))\n"
                    "                    || n.starts_with(\"ds_swizzle\")\n"
                    "                    || n.contains(\"permute\")"
                ),
            ],
            [
                (
                    "                    n.starts_with(\"v_mbcnt\")\n"
                    "                        || matches!(n, \"v_readlane_b32\" | \"v_writelane_b32\")"
                ),
                (
                    "                    (n.starts_with(\"s_buffer_atomic_\") || n.starts_with(\"s_ato"
                    "mic_\"))\n"
                    "                        || n.starts_with(\"v_mbcnt\")\n"
                    "                        || matches!(n, \"v_readlane_b32\" | \"v_writelane_b32\")"
                ),
            ],
            [
                (
                    "    fn smem(&mut self, inst: &Inst, site: Site) -> Result<(), Why> {"
                ),
                (
                    "    /// A scalar buffer RMW is executed once, not once per lane.\n"
                    "    /// Only use a group rendezvous on converged, group-uniform paths.\n"
                    "    /// Each logical wave has a separate two-dword result slot.\n"
                    "    fn scalar_memory_atomic(&mut self, inst: &Inst, site: Site, op: &str, raw:"
                    " bool) -> Result<(), Why> {\n"
                    "        let Fields::Smem {\n"
                    "            data: Some(Operand::Scalar { code, .. }), base: base_op, offset, s"
                    "offset, cache, ..\n"
                    "        } = inst.fields else {\n"
                    "            return Err(\"a scalar atomic operand\");\n"
                    "        };\n"
                    "        let Some(threads) = self.s.threads else {\n"
                    "            return Err(\"a scalar atomic outside compute\");\n"
                    "        };\n"
                    "        let group = threads.iter().product::<u32>();\n"
                    "        let logical = if self.x.p.wave64 { 64 } else { 32 };\n"
                    "        if self.local || !self.all_lanes(site.0) || self.x.st.guards[site.0][s"
                    "ite.1].is_some() {\n"
                    "            return Err(\"scalar atomic requires converged wave execution\");\n"
                    "        }\n"
                    "        if self.x.p.blocks.len() != 1 {\n"
                    "            let seeds = self.x.p.inputs.iter().filter_map(|&(r, v)| {\n"
                    "                (matches!(r, Reg::S(0..=105)) && self.params.contains_key(&v))"
                    ".then_some(v)\n"
                    "            }).chain(self.x.io.inputs.iter().filter_map(|&(v, input)| {\n"
                    "                matches!(input, Input::GroupId(_)).then_some(v)\n"
                    "            }));\n"
                    "            if !group_uniform_control(self.x.p, self.x.st, seeds) {\n"
                    "                return Err(\"scalar atomic requires group-uniform control flow\""
                    ");\n"
                    "            }\n"
                    "        }\n"
                    "        let split = logical == 64 && self.s.wave_size == Some(32);\n"
                    "        if split && (!split_group_supported(group) || self.exchange.is_none())"
                    " {\n"
                    "            return Err(\"scalar atomic requires a complete logical wave exchang"
                    "e\");\n"
                    "        }\n"
                    "        if !split && (self.s.wave_size != Some(logical)\n"
                    "            || logical == 64 && host_max_wave() == 32) {\n"
                    "            return Err(\"scalar atomic requires the guest wave width\");\n"
                    "        }\n"
                    "        let wide = op.ends_with(\"_x2\");\n"
                    "        let op = op.strip_suffix(\"_x2\").unwrap_or(op);\n"
                    "        if wide && !host_heap_atomic64() {\n"
                    "            return Err(\"64-bit scalar descriptor-heap atomics unsupported by h"
                    "ost\");\n"
                    "        }\n"
                    "        let compare = op == \"cmpswap\";\n"
                    "        let kind = match op {\n"
                    "            \"add\" | \"sub\" => 0,\n"
                    "            \"and\" => 1,\n"
                    "            \"or\" => 2,\n"
                    "            \"xor\" => 3,\n"
                    "            \"smin\" => 4,\n"
                    "            \"smax\" => 5,\n"
                    "            \"umin\" => 6,\n"
                    "            \"umax\" => 7,\n"
                    "            \"swap\" => 8,\n"
                    "            \"cmpswap\" => 0,\n"
                    "            \"inc\" | \"dec\" if raw => 0,\n"
                    "            _ => return Err(\"unsupported scalar atomic operation\"),\n"
                    "        };\n"
                    "        let src = if raw {\n"
                    "            if !self.scalar.get(&site).is_some_and(|a| a.param == MEMORY) {\n"
                    "                return Err(\"scalar atomic requires a raw title address\");\n"
                    "            }\n"
                    "            None\n"
                    "        } else {\n"
                    "            let src = self.descriptors.get(&(site, false)).copied()\n"
                    "                .ok_or(\"an untracked scalar atomic descriptor\")?;\n"
                    "            if !self.used_kind(src).is_some_and(|u| u.kind == ResourceType::Ua"
                    "v) {\n"
                    "                return Err(\"scalar atomic requires a known UAV\");\n"
                    "            }\n"
                    "            if wide && matches!(src, Source::Built { .. } | Source::Constant(_"
                    ")) {\n"
                    "                return Err(\"64-bit scalar atomic requires a heap UAV\");\n"
                    "            }\n"
                    "            Some(src)\n"
                    "        };\n"
                    "        let (mut addr, high) = if let Some(src) = src {\n"
                    "            let (base, extra) = self.built_offset(src)?;\n"
                    "            let c = self.cur;\n"
                    "            let mut addr = self.s.m.i32((offset as u32).wrapping_add(base));\n"
                    "            if let Some(x) = extra {\n"
                    "                addr = self.s.m.bin(c, Bin::Add, addr, x);\n"
                    "            }\n"
                    "            if !matches!(soffset, Operand::Scalar { code: NULL, .. }) {\n"
                    "                let x = self.operand(inst, &soffset)?;\n"
                    "                addr = self.s.m.bin(c, Bin::Add, addr, x);\n"
                    "            }\n"
                    "            (addr, None)\n"
                    "        } else {\n"
                    "            let Operand::Scalar { code: base, .. } = base_op else {\n"
                    "                return Err(\"scalar atomic address not in SGPRs\");\n"
                    "            };\n"
                    "            let lo = self.i32_of(inst.read(Reg::S(base)).ok_or(\"scalar atomic "
                    "address\")?)?;\n"
                    "            let hi = self.i32_of(inst.read(Reg::S(base + 1)).ok_or(\"scalar ato"
                    "mic address\")?)?;\n"
                    "            let (mut lo, mut hi) = self.address_plus(lo, hi, offset);\n"
                    "            if !matches!(soffset, Operand::Scalar { code: NULL, .. }) {\n"
                    "                let x = self.operand(inst, &soffset)?;\n"
                    "                let c = self.cur;\n"
                    "                let sum = self.s.m.bin(c, Bin::Add, lo, x);\n"
                    "                let carry = self.s.m.cmp(c, pred::IULT, sum, lo);\n"
                    "                let carry = self.s.m.cast(c, Cast::ZExt, carry, self.s.t.i32);"
                    "\n"
                    "                hi = self.s.m.bin(c, Bin::Add, hi, carry);\n"
                    "                lo = sum;\n"
                    "            }\n"
                    "            (lo, Some(hi))\n"
                    "        };\n"
                    "        let word = |l: &mut Self, k: u8| -> Result<V, Why> {\n"
                    "            l.i32_of(inst.read(Reg::S(code + k)).ok_or(\"an unread scalar atomi"
                    "c operand\")?)\n"
                    "        };\n"
                    "        let first = word(self, 0)?;\n"
                    "        let mut value = if wide {\n"
                    "            let high = word(self, 1)?;\n"
                    "            self.join64(first, high)\n"
                    "        } else { first };\n"
                    "        let expected = if compare {\n"
                    "            if wide {\n"
                    "                let low = word(self, 2)?;\n"
                    "                let high = word(self, 3)?;\n"
                    "                Some(self.join64(low, high))\n"
                    "            } else { Some(word(self, 1)?) }\n"
                    "        } else { None };\n"
                    "        let c = self.cur;\n"
                    "        let i32t = self.s.t.i32;\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        if !wide && op == \"sub\" {\n"
                    "            value = self.s.m.bin(c, Bin::Sub, zero, value);\n"
                    "        }\n"
                    "        let shared = if split && group > 32 {\n"
                    "            let slot = self.exchange.as_ref().ok_or(\"missing scalar atomic exc"
                    "hange\")?.0;\n"
                    "            Some(self.exchange_pair(slot))\n"
                    "        } else { None };\n"
                    "        let lane = if split { self.console_lane() } else { self.lane_index() }"
                    ";\n"
                    "        let c = self.cur;\n"
                    "        let leader = self.s.m.cmp(c, pred::EQ, lane, zero);\n"
                    "        let three = self.s.m.i32(if wide { 7 } else { 3 });\n"
                    "        let bits = self.s.m.bin(c, Bin::And, addr, three);\n"
                    "        let aligned = self.s.m.cmp(c, pred::EQ, bits, zero);\n"
                    "        let mut active = self.s.m.bin(c, Bin::And, leader, aligned);\n"
                    "        let h = if let Some(hi) = high {\n"
                    "            let (h, byte) = self.memory(addr, hi, Some(active));\n"
                    "            let mapped = self.raw_mapping_present.take().expect(\"directory loo"
                    "kup predicate\");\n"
                    "            active = self.s.m.bin(self.cur, Bin::And, active, mapped);\n"
                    "            addr = byte;\n"
                    "            h\n"
                    "        } else {\n"
                    "            self.handle(site, src.ok_or(\"scalar atomic descriptor\")?, false, ("
                    "0x100b, 0))?\n"
                    "        };\n"
                    "        let iu = self.s.m.undef(i32t);\n"
                    "        self.s.flags |= flags::WAVE_OPS;\n"
                    "        let at = self.begin_guarded(Some(active));\n"
                    "        let old = if wide {\n"
                    "            self.heap_atomic64(h, [addr, iu, iu], value, expected, op)?\n"
                    "        } else if matches!(op, \"inc\" | \"dec\") {\n"
                    "            self.atomic_wrap_counter(h, [addr, iu, iu], value, op)\n"
                    "        } else if let Some(expected) = expected {\n"
                    "            self.s.op(self.cur, \"atomicCompareExchange.i32\", Attr::NoUnwind,\n"
                    "                      i32t, 79, &[h, addr, iu, iu, expected, value])\n"
                    "        } else {\n"
                    "            let kind = self.s.m.i32(kind);\n"
                    "            self.s.op(self.cur, \"atomicBinOp.i32\", Attr::NoUnwind,\n"
                    "                      i32t, 78, &[h, kind, addr, iu, iu, value])\n"
                    "        };\n"
                    "        let fallback = if wide {\n"
                    "            let ty = self.s.m.int(64);\n"
                    "            self.s.m.int_const(ty, 0)\n"
                    "        } else { zero };\n"
                    "        let old = self.end_guarded(at, &[(old, fallback)])[0];\n"
                    "        let words = if wide {\n"
                    "            let (lo, hi) = self.split64(old);\n"
                    "            vec![lo, hi]\n"
                    "        } else { vec![old] };\n"
                    "        let results = if let Some(pair) = shared {\n"
                    "            // Only the elected lane writes. The next operation cannot\n"
                    "            // reuse these slots until both halves have consumed them.\n"
                    "            let at = self.begin_guarded(Some(leader));\n"
                    "            let lds = self.s.lds();\n"
                    "            for (k, &word) in words.iter().enumerate() {\n"
                    "                let offset = self.s.m.i32(k as u32);\n"
                    "                let index = self.s.m.bin(self.cur, Bin::Add, pair, offset);\n"
                    "                let ptr = self.s.m.element(self.cur, lds, index);\n"
                    "                self.s.m.store(self.cur, ptr, word);\n"
                    "            }\n"
                    "            self.end_guarded(at, &[]);\n"
                    "            let c = self.cur;\n"
                    "            self.group_sync(c);\n"
                    "            let mut result = Vec::new();\n"
                    "            for k in 0..words.len() {\n"
                    "                let offset = self.s.m.i32(k as u32);\n"
                    "                let index = self.s.m.bin(c, Bin::Add, pair, offset);\n"
                    "                let ptr = self.s.m.element(c, lds, index);\n"
                    "                result.push(self.s.m.load(c, ptr));\n"
                    "            }\n"
                    "            self.group_sync(c);\n"
                    "            result\n"
                    "        } else {\n"
                    "            words.into_iter().map(|word| self.s.op(self.cur,\n"
                    "                \"waveReadLaneFirst.i32\", Attr::NoUnwind, i32t, 118, &[word]))."
                    "collect()\n"
                    "        };\n"
                    "        if cache.glc {\n"
                    "            for (k, result) in results.into_iter().enumerate() {\n"
                    "                self.write(inst, Reg::S(code + k as u8), result, None);\n"
                    "            }\n"
                    "        }\n"
                    "        Ok(())\n"
                    "    }\n"
                    "\n"
                    "    fn smem(&mut self, inst: &Inst, site: Site) -> Result<(), Why> {"
                ),
            ],
            [
                (
                    "        let name = inst.name();\n"
                    "        if let Some(a) = self.scalar.get(&site).copied().filter(|a| a.param =="
                    " CODE) {"
                ),
                (
                    "        let name = inst.name();\n"
                    "        if let Some(op) = name.strip_prefix(\"s_buffer_atomic_\") {\n"
                    "            return self.scalar_memory_atomic(inst, site, op, false);\n"
                    "        }\n"
                    "        if let Some(op) = name.strip_prefix(\"s_atomic_\") {\n"
                    "            return self.scalar_memory_atomic(inst, site, op, true);\n"
                    "        }\n"
                    "        if let Some(a) = self.scalar.get(&site).copied().filter(|a| a.param =="
                    " CODE) {"
                ),
            ],
            [
                (
                    "        use super::bitcode::Rmw;\n"
                    "        let rmw = match op.as_str() {"
                ),
                (
                    "        if matches!(op.rsplit('_').next(), Some(\"u64\" | \"i64\" | \"b64\")) {\n"
                    "            return self.lds_atomic64(inst, &op, a, offset, data, dst_reg, guar"
                    "d);\n"
                    "        }\n"
                    "        use super::bitcode::Rmw;\n"
                    "        let rmw = match op.as_str() {"
                ),
            ],
            [
                (
                    "    /// `ds_max_f32` (`max`) or `ds_min_f32` on the LDS dword at `p` with"
                ),
                (
                    "    /// Use the original LDS allocation, not a disjoint shadow buffer.\n"
                    "    /// The allocation is padded and aligned; the array cast preserves its\n"
                    "    /// total byte size and the address-space-3 pointer provenance.\n"
                    "    fn lds_atomic64(&mut self, inst: &Inst, op: &str, address: V, offset: u32,"
                    "\n"
                    "                    data: &[Operand], dst: Option<u8>, guard: Option<V>) -> Re"
                    "sult<(), Why> {\n"
                    "        if !host_lds_atomic64() {\n"
                    "            return Err(\"host lacks native 64-bit group-shared atomics\");\n"
                    "        }\n"
                    "        let StageIo::Cs(cs) = self.x.native.io else {\n"
                    "            return Err(\"a 64-bit LDS atomic outside compute\");\n"
                    "        };\n"
                    "        let bytes = cs.lds_bytes();\n"
                    "        if bytes < 8 || self.s.lds_dwords > 8192 {\n"
                    "            return Err(\"a 64-bit LDS atomic outside host LDS capacity\");\n"
                    "        }\n"
                    "        let rmw = match op {\n"
                    "            \"add_u64\" | \"sub_u64\" => Some(Rmw::Add),\n"
                    "            \"min_i64\" => Some(Rmw::Min),\n"
                    "            \"max_i64\" => Some(Rmw::Max),\n"
                    "            \"min_u64\" => Some(Rmw::UMin),\n"
                    "            \"max_u64\" => Some(Rmw::UMax),\n"
                    "            \"and_b64\" => Some(Rmw::And),\n"
                    "            \"or_b64\" => Some(Rmw::Or),\n"
                    "            \"xor_b64\" => Some(Rmw::Xor),\n"
                    "            \"wrxchg_b64\" => Some(Rmw::Xchg),\n"
                    "            \"cmpst_b64\" | \"rsub_u64\" | \"inc_u64\" | \"dec_u64\" | \"mskor_b64\" ="
                    "> None,\n"
                    "            _ => return Err(\"unsupported 64-bit LDS atomic operation\"),\n"
                    "        };\n"
                    "        let words = self.vgprs(inst, data.first().ok_or(\"64-bit LDS atomic dat"
                    "a\")?, 2)?;\n"
                    "        let mut value = self.join64(words[0], words[1]);\n"
                    "        let second = if matches!(op, \"cmpst_b64\" | \"mskor_b64\") {\n"
                    "            let words = self.vgprs(inst, data.get(1).ok_or(\"64-bit LDS second "
                    "operand\")?, 2)?;\n"
                    "            Some(self.join64(words[0], words[1]))\n"
                    "        } else { None };\n"
                    "        let c = self.cur;\n"
                    "        let ty = self.s.m.int(64);\n"
                    "        let zero64 = self.s.m.int_const(ty, 0);\n"
                    "        if op == \"sub_u64\" {\n"
                    "            value = self.s.m.bin(c, Bin::Sub, zero64, value);\n"
                    "        }\n"
                    "        let off = self.s.m.i32(offset);\n"
                    "        let byte = self.s.m.bin(c, Bin::Add, address, off);\n"
                    "        let seven = self.s.m.i32(7);\n"
                    "        let zero = self.s.m.i32(0);\n"
                    "        let last = self.s.m.i32(bytes - 8);\n"
                    "        let misaligned = self.s.m.bin(c, Bin::And, byte, seven);\n"
                    "        let aligned = self.s.m.cmp(c, pred::EQ, misaligned, zero);\n"
                    "        let no_wrap = self.s.m.cmp(c, pred::IUGE, byte, address);\n"
                    "        let in_range = self.s.m.cmp(c, pred::IULE, byte, last);\n"
                    "        let valid = self.s.m.bin(c, Bin::And, aligned, no_wrap);\n"
                    "        let valid = self.s.m.bin(c, Bin::And, valid, in_range);\n"
                    "        let active = guard.map_or(valid, |g| self.s.m.bin(c, Bin::And, valid, "
                    "g));\n"
                    "        self.s.flags |= flags::INT64 | flags::ATOMIC_LDS64;\n"
                    "        let at = self.begin_guarded(Some(active));\n"
                    "        let c = self.cur;\n"
                    "        let three = self.s.m.i32(3);\n"
                    "        let index = self.s.m.bin(c, Bin::LShr, byte, three);\n"
                    "        let lds = self.s.lds();\n"
                    "        let array = self.s.m.array(self.s.lds_dwords.div_ceil(2), ty);\n"
                    "        let ptr = self.s.m.ptr_in(array, 3);\n"
                    "        let wide = self.s.m.cast(c, Cast::Bitcast, lds, ptr);\n"
                    "        let ptr = self.s.m.element(c, wide, index);\n"
                    "        let old = match rmw {\n"
                    "            Some(rmw) => self.s.m.atomic(c, rmw, ptr, value),\n"
                    "            None if op == \"cmpst_b64\" =>\n"
                    "                self.s.m.cmpxchg(c, ptr, value, second.ok_or(\"64-bit LDS compa"
                    "re value\")?),\n"
                    "            None => self.lds_integer_cas64(ptr, value, second, op)?,\n"
                    "        };\n"
                    "        let old = self.end_guarded(at, &[(old, zero64)])[0];\n"
                    "        if let Some(reg) = dst {\n"
                    "            let (lo, hi) = self.split64(old);\n"
                    "            self.write(inst, Reg::V(reg), lo, guard);\n"
                    "            self.write(inst, Reg::V(reg + 1), hi, guard);\n"
                    "        }\n"
                    "        Ok(())\n"
                    "    }\n"
                    "\n"
                    "    /// Operations without a native RMW opcode still linearize at a\n"
                    "    /// single native 64-bit compare-exchange on the same LDS address.\n"
                    "    fn lds_integer_cas64(&mut self, ptr: V, value: V, second: Option<V>,\n"
                    "                         op: &str) -> Result<V, Why> {\n"
                    "        let head = self.cur;\n"
                    "        let ty = self.s.m.int(64);\n"
                    "        let zero = self.s.m.int_const(ty, 0);\n"
                    "        let one = self.s.m.int_const(ty, 1);\n"
                    "        let all = self.s.m.int_const(ty, -1);\n"
                    "        let first = self.s.m.atomic(head, Rmw::Add, ptr, zero);\n"
                    "        let (pass, done) = (self.s.m.new_block(), self.s.m.new_block());\n"
                    "        self.s.m.terminate(head, Term::Br(pass));\n"
                    "        let old = self.s.m.phi(pass, ty);\n"
                    "        let next = match op {\n"
                    "            \"rsub_u64\" => self.s.m.bin(pass, Bin::Sub, value, old),\n"
                    "            \"inc_u64\" => {\n"
                    "                let wrap = self.s.m.cmp(pass, pred::IUGE, old, value);\n"
                    "                let add = self.s.m.bin(pass, Bin::Add, old, one);\n"
                    "                self.s.m.select(pass, wrap, zero, add)\n"
                    "            }\n"
                    "            \"dec_u64\" => {\n"
                    "                let empty = self.s.m.cmp(pass, pred::EQ, old, zero);\n"
                    "                let above = self.s.m.cmp(pass, pred::IUGT, old, value);\n"
                    "                let wrap = self.s.m.bin(pass, Bin::Or, empty, above);\n"
                    "                let sub = self.s.m.bin(pass, Bin::Sub, old, one);\n"
                    "                self.s.m.select(pass, wrap, value, sub)\n"
                    "            }\n"
                    "            \"mskor_b64\" => {\n"
                    "                let keep = self.s.m.bin(pass, Bin::Xor, value, all);\n"
                    "                let kept = self.s.m.bin(pass, Bin::And, old, keep);\n"
                    "                self.s.m.bin(pass, Bin::Or, kept, second.ok_or(\"64-bit LDS mas"
                    "k-or data\")?)\n"
                    "            }\n"
                    "            _ => return Err(\"unsupported 64-bit LDS CAS operation\"),\n"
                    "        };\n"
                    "        let found = self.s.m.cmpxchg(pass, ptr, old, next);\n"
                    "        let retry = self.s.m.cmp(pass, pred::NE, found, old);\n"
                    "        self.s.m.terminate(pass, Term::CondBr(retry, pass, done));\n"
                    "        self.s.m.set_phi(old, vec![(first, head), (found, pass)]);\n"
                    "        self.cur = done;\n"
                    "        Ok(found)\n"
                    "    }\n"
                    "\n"
                    "    /// `ds_max_f32` (`max`) or `ds_min_f32` on the LDS dword at `p` with"
                ),
            ],
            [
                (
                    "        if self.exchange.is_none() && self.halves.is_none() && self.console_la"
                    "nes && self.mask_data == MaskData::Console {"
                ),
                (
                    "        if (self.exchange.is_none() && self.halves.is_none()\n"
                    "            || self.exchange.as_ref().is_some_and(|e| e.1) && !self.local)\n"
                    "            && self.console_lanes && self.mask_data == MaskData::Console {"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/valu_tests.rs",
        "5072d6c513e669a22e06df07ca745c1ccd3f2930",
        [
            [
                (
                    "#[test]\n"
                    "fn packed_add_selects_halves_of_inline_constants()"
                ),
                (
                    "fn dot4_words(signed: bool, duplicate_high: bool) -> [u32; 2] {\n"
                    "    let op = if signed { 0x16 } else { 0x17 };\n"
                    "    [0x33 << 26 | op << 16 | 1 << 14 | (duplicate_high as u32) << 11,\n"
                    "     3 << 27 | u32::from(vgpr(1)) | u32::from(vgpr(2)) << 9 | u32::from(vgpr(3"
                    ")) << 18]\n"
                    "}\n"
                    "\n"
                    "fn dot4_reference(a: u32, b: u32, acc: u32, signed: bool, duplicate_high: bool"
                    ") -> u32 {\n"
                    "    let a = if duplicate_high { (a >> 16) | (a & 0xffff0000) } else { a };\n"
                    "    let lane = |word: u32, i: u32| {\n"
                    "        let byte = (word >> (i * 8)) as u8;\n"
                    "        if signed { i32::from(byte as i8) } else { i32::from(byte) }\n"
                    "    };\n"
                    "    (0..4).fold(acc, |sum, i| sum.wrapping_add((lane(a, i) * lane(b, i)) as u3"
                    "2))\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn packed_half_dot_lowering() {\n"
                    "    for signed in [false, true] {\n"
                    "        let mut words = dot4_words(signed, false);\n"
                    "        let opcode = if signed { 0x14 } else { 0x15 };\n"
                    "        words[0] = (words[0] & !(0x7f << 16)) | opcode << 16;\n"
                    "        assert!(!build_valu_cs(&words).dxil.is_empty());\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "fn accumulating_dot_words() -> [u32; 2] {\n"
                    "    // Copy the input accumulator into v0 before the two-source VOP2.\n"
                    "    [vop1(0x001, 0, vgpr(3)), (0x0d << 25) | (2 << 9) | u32::from(vgpr(1))]\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn accumulating_byte_dot_lowering() {\n"
                    "    let shader = build_valu_cs(&accumulating_dot_words());\n"
                    "    assert!(!shader.dxil.is_empty());\n"
                    "    assert_eq!(dot4_reference(0xffffffff, 0x01010101, 10, true, false), 6);\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn accumulating_byte_dot_gpu_reference() {\n"
                    "    let shader = build_valu_cs(&accumulating_dot_words());\n"
                    "    let cases = [\n"
                    "        [0xffffffff, 0x01010101, 10, 0],\n"
                    "        [0x807f01ff, 0x0180ff7f, 0xfffffff0, 0],\n"
                    "        [0x01010101, 0x01010101, u32::MAX, 0],\n"
                    "    ];\n"
                    "    run_cases(&shader, &cases, |backend, _, input, got| {\n"
                    "        assert_eq!(got, dot4_reference(input[0], input[1], input[2], true, fal"
                    "se),\n"
                    "                   \"{backend}: accumulating byte dot {input:x?}\");\n"
                    "    });\n"
                    "}\n"
                    "\n"
                    "fn signed_mad_words(high: bool) -> [u32; 3] {\n"
                    "    let [op, operands] = vop3(0x177, 5, vgpr(1), vgpr(2), vgpr(3));\n"
                    "    [op | (12 << 8), operands, vop1(1, 0, vgpr(if high { 6 } else { 5 }))]\n"
                    "}\n"
                    "\n"
                    "fn signed_mad_reference(input: [u32; 4]) -> u64 {\n"
                    "    let product = i64::from(input[0] as i32) * i64::from(input[1] as i32);\n"
                    "    let addend = u64::from(input[2]) | (u64::from(input[3]) << 32);\n"
                    "    (product as u64).wrapping_add(addend)\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn signed_mad_result_lowering() {\n"
                    "    for high in [false, true] {\n"
                    "        assert!(!build_valu_cs(&signed_mad_words(high)).dxil.is_empty());\n"
                    "    }\n"
                    "    assert_eq!(signed_mad_reference([u32::MAX, 2, 0, 0]), u64::MAX - 1);\n"
                    "    assert_eq!(signed_mad_reference([0x80000000, 0x80000000, 0, 0]), 1u64 << 6"
                    "2);\n"
                    "    assert_eq!(signed_mad_reference([1, 1, u32::MAX, u32::MAX]), 0);\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn signed_mad_gpu_reference() {\n"
                    "    let cases = [\n"
                    "        [u32::MAX, 2, 0, 0],\n"
                    "        [0x80000000, 0x80000000, 0, 0],\n"
                    "        [1, 1, u32::MAX, u32::MAX],\n"
                    "        [0x80000000, 7, 0x12345678, 0xfedcba98],\n"
                    "    ];\n"
                    "    for high in [false, true] {\n"
                    "        let shader = build_valu_cs(&signed_mad_words(high));\n"
                    "        run_cases(&shader, &cases, |backend, _, input, got| {\n"
                    "            let want = signed_mad_reference(input);\n"
                    "            assert_eq!(got, (want >> if high { 32 } else { 0 }) as u32,\n"
                    "                       \"{backend}: signed multiply-add {input:x?}\");\n"
                    "        });\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn packed_byte_dot_lowering() {\n"
                    "    for signed in [false, true] {\n"
                    "        for duplicate in [false, true] {\n"
                    "            let shader = build_valu_cs(&dot4_words(signed, duplicate));\n"
                    "            assert!(!shader.dxil.is_empty());\n"
                    "        }\n"
                    "    }\n"
                    "    assert_eq!(dot4_reference(0xffffffff, 0x01010101, 0, true, false), 0xfffff"
                    "ffc);\n"
                    "    assert_eq!(dot4_reference(0xffffffff, 0x01010101, 0, false, false), 1020);"
                    "\n"
                    "    assert_eq!(dot4_reference(0x01010101, 0x01010101, u32::MAX, false, false),"
                    " 3);\n"
                    "    assert_eq!(dot4_reference(0x01020304, 0x01010101, 0, true, true), 6);\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn packed_byte_dot_gpu_reference() {\n"
                    "    let cases = [\n"
                    "        [0xffffffff, 0x01010101, 0, 0],\n"
                    "        [0x807fff01, 0xff807f02, 0xfffffff0, 0],\n"
                    "        [0x01020304, 0x01010101, 0, 0],\n"
                    "        [0x01010101, 0x01010101, u32::MAX, 0],\n"
                    "        [0, 0xffffffff, 123, 0],\n"
                    "    ];\n"
                    "    for signed in [false, true] {\n"
                    "        for duplicate in [false, true] {\n"
                    "            let shader = build_valu_cs(&dot4_words(signed, duplicate));\n"
                    "            run_cases(&shader, &cases, |backend, _, input, got| {\n"
                    "                assert_eq!(got, dot4_reference(input[0], input[1], input[2], s"
                    "igned, duplicate),\n"
                    "                           \"{backend}: packed byte dot {input:x?}\");\n"
                    "            });\n"
                    "        }\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn packed_add_selects_halves_of_inline_constants()"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/structure.rs",
        "a913176c65db71bbe8e3a1a61791209dc19ae396",
        [
            [
                (
                    "    /// The atoms `b` depends on, in variable order."
                ),
                (
                    "    /// True only if a satisfiable mask requires this positive atom.\n"
                    "    /// Inspect the BDD with the atom fixed false. Finding a true leaf\n"
                    "    /// disproves the implication; an exhausted search is conservative.\n"
                    "    pub(crate) fn requires_positive_atom(&self, b: Bool, atom: Atom) -> bool {"
                    "\n"
                    "        if b == Bool::FALSE {\n"
                    "            return false;\n"
                    "        }\n"
                    "        let mut todo = vec![b];\n"
                    "        let mut seen = std::collections::HashSet::new();\n"
                    "        while let Some(node) = todo.pop() {\n"
                    "            if node == Bool::TRUE {\n"
                    "                return false;\n"
                    "            }\n"
                    "            if node == Bool::FALSE || !seen.insert(node) {\n"
                    "                continue;\n"
                    "            }\n"
                    "            if seen.len() > 65536 {\n"
                    "                return false;\n"
                    "            }\n"
                    "            if let Some((a, lo, hi)) = self.node(node) {\n"
                    "                todo.push(lo);\n"
                    "                if a != atom {\n"
                    "                    todo.push(hi);\n"
                    "                }\n"
                    "            }\n"
                    "        }\n"
                    "        true\n"
                    "    }\n"
                    "\n"
                    "    /// The atoms `b` depends on, in variable order."
                ),
            ],
            [
                (
                    "impl Bools {\n"
                ),
                (
                    "#[cfg(test)]\n"
                    "mod positive_mask_tests {\n"
                    "    use super::{Atom, Bool, Bools};\n"
                    "\n"
                    "    #[test]\n"
                    "    fn requires_positive_condition_not_just_presence() {\n"
                    "        let mut b = Bools::new();\n"
                    "        let a = Atom::Constant(1);\n"
                    "        let other = Atom::Constant(2);\n"
                    "        let x = b.atom(a, 0);\n"
                    "        let y = b.atom(other, 0);\n"
                    "        let not_x = b.not(x);\n"
                    "        let both = b.and(x, y);\n"
                    "        let either = b.or(x, y);\n"
                    "        assert!(b.requires_positive_atom(x, a));\n"
                    "        assert!(b.requires_positive_atom(both, a));\n"
                    "        assert!(!b.requires_positive_atom(not_x, a));\n"
                    "        assert!(!b.requires_positive_atom(either, a));\n"
                    "        assert!(!b.requires_positive_atom(Bool::FALSE, a));\n"
                    "        assert!(!b.requires_positive_atom(Bool::TRUE, a));\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "impl Bools {\n"
                ),
            ],
        ],
    ],
    [
        "crates/victory-gpu/src/shadow.rs",
        "58b7d6edd9d299c345a0352105d58105ae144975",
        [
            [
                (
                    "        std::env::var(\"VICTORY_KEEP_SNAPSHOTS_MB\").ok().and_then(|v| v.trim()."
                    "parse::<u64>().ok()).unwrap_or(256) << 20"
                ),
                (
                    "        std::env::var(\"VICTORY_KEEP_SNAPSHOTS_MB\").ok().and_then(|v| v.trim()."
                    "parse::<u64>().ok()).and_then(|mb| mb.checked_mul(1 << 20)).unwrap_or(256 << 2"
                    "0)"
                ),
            ],
            [
                (
                    "                if KEPT_BYTES.fetch_add(self.len, Ordering::Relaxed) + self.le"
                    "n <= kept_most() {\n"
                    "                    kept.1 = true;\n"
                    "                } else {\n"
                    "                    KEPT_BYTES.fetch_sub(self.len, Ordering::Relaxed);\n"
                    "                }"
                ),
                (
                    "                kept.1 = reserve_snapshot(&KEPT_BYTES, self.len, kept_most());"
                ),
            ],
            [
                (
                    "fn kept_most() -> u64 {"
                ),
                (
                    "fn reserve_snapshot(counter: &AtomicU64, bytes: u64, limit: u64) -> bool {\n"
                    "    counter.fetch_update(Ordering::Relaxed, Ordering::Relaxed, |used| {\n"
                    "        used.checked_add(bytes).filter(|&total| total <= limit)\n"
                    "    }).is_ok()\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod snapshot_reservation_tests {\n"
                    "    use super::{reserve_snapshot, AtomicU64, Ordering};\n"
                    "    #[test]\n"
                    "    fn budget_never_overshoots_or_wraps() {\n"
                    "        let counter = AtomicU64::new(4);\n"
                    "        assert!(reserve_snapshot(&counter, 6, 10));\n"
                    "        assert!(!reserve_snapshot(&counter, 1, 10));\n"
                    "        assert_eq!(counter.load(Ordering::Relaxed), 10);\n"
                    "        assert!(!reserve_snapshot(&counter, u64::MAX, u64::MAX));\n"
                    "        assert_eq!(counter.load(Ordering::Relaxed), 10);\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "fn kept_most() -> u64 {"
                ),
            ],
            [
                (
                    "/// Returns a snapshot buffer to the pool: at most 8 kept, the largest, and\n"
                    "/// of those the largest one and the next ones up to `KEPT` bytes in all.\n"
                    "fn give_back(v: Vec<u8>) {\n"
                    "    const KEPT: usize = 512 << 20;\n"
                    "    let mut pool = POOL.lock().unwrap_or_else(|e| e.into_inner());\n"
                    "    pool.push(v);\n"
                    "    pool.sort_by_key(|v| std::cmp::Reverse(v.capacity()));\n"
                    "    pool.truncate(8);\n"
                    "    let (mut seen, mut total) = (0, 0usize);\n"
                    "    pool.retain(|v| {\n"
                    "        seen += 1;\n"
                    "        total = total.saturating_add(v.capacity());\n"
                    "        seen == 1 || total <= KEPT\n"
                    "    });\n"
                    "}"
                ),
                (
                    "/// Maximum capacity of idle snapshots, excluding all active snapshots.\n"
                    "/// A zero cap disables idle reuse, not snapshot creation.\n"
                    "fn idle_snapshot_limit() -> usize {\n"
                    "    static LIMIT: std::sync::OnceLock<usize> = std::sync::OnceLock::new();\n"
                    "    *LIMIT.get_or_init(|| {\n"
                    "        std::env::var(\"EMULARD_SNAPSHOT_IDLE_MB\").ok()\n"
                    "            .and_then(|v| v.trim().parse::<usize>().ok())\n"
                    "            .unwrap_or(512).min(512) << 20\n"
                    "    })\n"
                    "}\n"
                    "\n"
                    "fn trim_snapshot_pool(pool: &mut Vec<Vec<u8>>, limit: usize) {\n"
                    "    pool.sort_by_key(|v| std::cmp::Reverse(v.capacity()));\n"
                    "    let mut remaining = limit;\n"
                    "    let mut count = 0;\n"
                    "    pool.retain(|v| {\n"
                    "        let size = v.capacity();\n"
                    "        if size == 0 || count == 8 || size > remaining {\n"
                    "            return false;\n"
                    "        }\n"
                    "        remaining -= size;\n"
                    "        count += 1;\n"
                    "        true\n"
                    "    });\n"
                    "}\n"
                    "\n"
                    "/// Return only idle allocations within the configured strict cap.\n"
                    "fn give_back(v: Vec<u8>) {\n"
                    "    let limit = idle_snapshot_limit();\n"
                    "    if v.capacity() > limit || limit == 0 {\n"
                    "        return;\n"
                    "    }\n"
                    "    let mut pool = POOL.lock().unwrap_or_else(|e| e.into_inner());\n"
                    "    pool.push(v);\n"
                    "    trim_snapshot_pool(&mut pool, limit);\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod idle_snapshot_pool_tests {\n"
                    "    use super::trim_snapshot_pool;\n"
                    "\n"
                    "    #[test]\n"
                    "    fn skips_oversized_buffers_and_keeps_usable_ones() {\n"
                    "        let mut pool = [100, 40, 30, 20, 10].into_iter()\n"
                    "            .map(Vec::<u8>::with_capacity).collect::<Vec<_>>();\n"
                    "        trim_snapshot_pool(&mut pool, 60);\n"
                    "        assert!(pool.iter().all(|v| v.capacity() <= 60));\n"
                    "        assert!(pool.iter().map(Vec::capacity).sum::<usize>() <= 60);\n"
                    "        assert!(pool.iter().any(|v| v.capacity() == 40));\n"
                    "        trim_snapshot_pool(&mut pool, 0);\n"
                    "        assert!(pool.is_empty());\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn retains_no_more_than_eight_buffers() {\n"
                    "        let mut pool = (0..12).map(|_| Vec::<u8>::with_capacity(8)).collect();"
                    "\n"
                    "        trim_snapshot_pool(&mut pool, 128);\n"
                    "        assert_eq!(pool.len(), 8);\n"
                    "    }\n"
                    "}"
                ),
            ],
            [
                (
                    "    if let Some([budget, used, ..]) = host.video_memory()\n"
                    "        && used + size > budget / 10 * 8\n"
                    "    {\n"
                    "        return None;\n"
                    "    }\n"
                    "    if CARD_BYTES[0].fetch_add(size, Ordering::Relaxed) + size > most {\n"
                    "        CARD_BYTES[0].fetch_sub(size, Ordering::Relaxed);\n"
                    "        return None;\n"
                    "    }"
                ),
                (
                    "    if let Some([budget, used, ..]) = host.video_memory()\n"
                    "        && used.checked_add(size).is_none_or(|total| total > budget / 10 * 8)\n"
                    "    {\n"
                    "        return None;\n"
                    "    }\n"
                    "    if !reserve_snapshot(&CARD_BYTES[0], size, most) {\n"
                    "        return None;\n"
                    "    }"
                ),
            ],
            [
                (
                    "    if let Some([budget, used, ..]) = host.video_memory()\n"
                    "        && used + size > budget / 10 * 8\n"
                    "    {\n"
                    "        return None;\n"
                    "    }\n"
                    "    if WINDOW_CARD_BYTES.fetch_add(size, Ordering::Relaxed) + size > most {\n"
                    "        WINDOW_CARD_BYTES.fetch_sub(size, Ordering::Relaxed);\n"
                    "        return None;\n"
                    "    }"
                ),
                (
                    "    if let Some([budget, used, ..]) = host.video_memory()\n"
                    "        && used.checked_add(size).is_none_or(|total| total > budget / 10 * 8)\n"
                    "    {\n"
                    "        return None;\n"
                    "    }\n"
                    "    if !reserve_snapshot(&WINDOW_CARD_BYTES, size, most) {\n"
                    "        return None;\n"
                    "    }"
                ),
            ],
            [
                (
                    "            std::env::var(name).ok().and_then(|v| v.trim().parse::<u64>().ok()"
                    ").unwrap_or(default) << 20"
                ),
                (
                    "            std::env::var(name).ok().and_then(|v| v.trim().parse::<u64>().ok()"
                    ")\n"
                    "                .and_then(|mb| mb.checked_mul(1 << 20)).unwrap_or(default << 2"
                    "0)"
                ),
            ],
            [
                (
                    "        std::env::var(\"VICTORY_CARD_WINDOWS_MB\").ok().and_then(|v| v.trim().pa"
                    "rse::<u64>().ok()).unwrap_or(0) << 20"
                ),
                (
                    "        std::env::var(\"VICTORY_CARD_WINDOWS_MB\").ok().and_then(|v| v.trim().pa"
                    "rse::<u64>().ok())\n"
                    "            .and_then(|mb| mb.checked_mul(1 << 20)).unwrap_or(0)"
                ),
            ],
            [
                (
                    "        let mut parts = vec![self.inside(address, len)];\n"
                    "        for &(a, e) in pending.iter() {\n"
                    "            let (a, e) = self.inside(a, e - a);\n"
                    "            let mut rest = Vec::with_capacity(parts.len() + 1);\n"
                    "            for (from, to) in parts {\n"
                    "                if e <= from || a >= to {\n"
                    "                    rest.push((from, to));\n"
                    "                    continue;\n"
                    "                }\n"
                    "                if from < a {\n"
                    "                    rest.push((from, a));\n"
                    "                }\n"
                    "                if e < to {\n"
                    "                    rest.push((e, to));\n"
                    "                }\n"
                    "            }\n"
                    "            parts = rest;\n"
                    "        }\n"
                ),
                (
                    "        let (from, to) = self.inside(address, len);\n"
                    "        let parts = uncovered_snapshot_parts(from, to, pending.iter()\n"
                    "            .map(|&(a, e)| self.inside(a, e.saturating_sub(a))));\n"
                ),
            ],
            [
                (
                    "#[cfg(test)]\n"
                    "mod relay_tests {"
                ),
                (
                    "/// Compute new snapshot coverage once, rather than splitting the\n"
                    "/// current range into a fresh vector for each earlier declaration.\n"
                    "fn uncovered_snapshot_parts(\n"
                    "    from: usize, to: usize, covered: impl Iterator<Item = (usize, usize)>,\n"
                    ") -> Vec<(usize, usize)> {\n"
                    "    if from >= to {\n"
                    "        return Vec::new();\n"
                    "    }\n"
                    "    let mut skip = Vec::new();\n"
                    "    for (a, b) in covered {\n"
                    "        let lo = a.max(from);\n"
                    "        let hi = b.min(to);\n"
                    "        if lo >= hi {\n"
                    "            continue;\n"
                    "        }\n"
                    "        if lo == from && hi == to {\n"
                    "            return Vec::new();\n"
                    "        }\n"
                    "        skip.push((lo, hi));\n"
                    "    }\n"
                    "    outside(from, to, skip)\n"
                    "}\n"
                    "\n"
                    "/// Remove exact completed declarations, preserving pending order.\n"
                    "fn retain_pending(pending: &mut Vec<(usize, usize)>, completed: &[(usize, usiz"
                    "e)]) {\n"
                    "    if completed.len() < 32 {\n"
                    "        pending.retain(|r| !completed.contains(r));\n"
                    "    } else {\n"
                    "        let completed: std::collections::HashSet<_> = completed.iter().copied("
                    ").collect();\n"
                    "        pending.retain(|r| !completed.contains(r));\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod snapshot_coverage_tests {\n"
                    "    use super::{retain_pending, uncovered_snapshot_parts};\n"
                    "\n"
                    "    #[test]\n"
                    "    fn interval_coverage_matches_bytewise_reference() {\n"
                    "        let ranges = [(0, 4), (3, 6), (6, 8), (9, 12), (10, 10), (15, 17)];\n"
                    "        for mask in 0..(1 << ranges.len()) {\n"
                    "            let selected: Vec<_> = ranges.iter().enumerate()\n"
                    "                .filter_map(|(i, r)| ((mask & (1 << i)) != 0).then_some(*r)).c"
                    "ollect();\n"
                    "            for from in 0..=16 {\n"
                    "                for to in from..=16 {\n"
                    "                    let parts = uncovered_snapshot_parts(from, to, selected.it"
                    "er().copied());\n"
                    "                    let got: Vec<_> = parts.iter().flat_map(|&(a, b)| a..b).co"
                    "llect();\n"
                    "                    let want: Vec<_> = (from..to).filter(|&x| !selected.iter()"
                    "\n"
                    "                        .any(|&(a, b)| a <= x && x < b)).collect();\n"
                    "                    assert_eq!(got, want);\n"
                    "                }\n"
                    "            }\n"
                    "        }\n"
                    "    }\n"
                    "\n"
                    "    #[test]\n"
                    "    fn completion_removes_exact_ranges_only() {\n"
                    "        let original: Vec<_> = (0..100).map(|i| (i, i+3)).collect();\n"
                    "        for n in [0, 1, 31, 32, 50] {\n"
                    "            let mut pending = original.clone();\n"
                    "            let complete: Vec<_> = original.iter().step_by(2).take(n).copied()"
                    ".collect();\n"
                    "            let want: Vec<_> = original.iter().filter(|r| !complete.contains(r"
                    ")).copied().collect();\n"
                    "            retain_pending(&mut pending, &complete);\n"
                    "            assert_eq!(pending, want);\n"
                    "        }\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[cfg(test)]\n"
                    "mod relay_tests {"
                ),
            ],
            [
                (
                    "            pending.retain(|r| !free.contains(r));\n"
                    "        } else {\n"
                    "            pending.retain(|r| !ranges.contains(r));"
                ),
                (
                    "            retain_pending(&mut pending, &free);\n"
                    "        } else {\n"
                    "            retain_pending(&mut pending, ranges);"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/wave64_tests.rs",
        "db82f33bc5c764ab12f8abd84119467989304b2e",
        [
            [
                (
                    "#[test]\n"
                    "fn a_sum_of_halves_over_the_wave_is_the_consoles_tree_bit_for_bit()"
                ),
                (
                    "#[test]\n"
                    "fn unpaired_host_wave_lowers_without_partner() {\n"
                    "    let mut words = vec![0x7E0E_0200 | 256]; // v7 = v0\n"
                    "    words.extend_from_slice(&super::wave::WAVE_OR_V7_TO_S7);\n"
                    "    words.extend_from_slice(&[\n"
                    "        0x7E00_0207,\n"
                    "        0x38 << 26 | 0x1C << 18,\n"
                    "        0x80 << 24 | 2 << 16,\n"
                    "    ]);\n"
                    "    for group in [64, 96, 128, 160] {\n"
                    "        let native = native_of(&words, true, group);\n"
                    "        let p = ir::build(&native.code, true, native.vgprs).expect(\"ir\");\n"
                    "        let shader = lowered(&native, &p, &HashSet::new()).expect(\"wave loweri"
                    "ng\");\n"
                    "        assert!(!shader.dxil.is_empty());\n"
                    "        if let Ok(mut v) = validator::Validator::load(validator::Validator::de"
                    "fault_path().as_deref()) {\n"
                    "            let mut copy = shader.dxil.clone();\n"
                    "            v.validate(&mut copy).expect(\"DXIL validation failed\");\n"
                    "        }\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn split_wave_backward_permute_lowers() {\n"
                    "    // Each lane selects its own or another lane's register by byte address.\n"
                    "    // The shader's result is consumed by a raw UAV store.\n"
                    "    let words = [\n"
                    "        0x340C_0082, // v_lshlrev_b32 v6, 2, v0\n"
                    "        0x36 << 26 | 0xb3 << 18, // ds_bpermute_b32\n"
                    "        7 << 24 | 0 << 8 | 6,\n"
                    "        0x38 << 26 | 0x1c << 18,\n"
                    "        0x80 << 24 | 2 << 16 | 7 << 8,\n"
                    "    ];\n"
                    "    for group in [64, 96, 128] {\n"
                    "        let native = native_of(&words, true, group);\n"
                    "        let p = ir::build(&native.code, true, native.vgprs).expect(\"IR\");\n"
                    "        assert!(p.blocks.iter().flat_map(|b| &b.insts)\n"
                    "            .any(|i| i.name() == \"ds_bpermute_b32\"));\n"
                    "        let shader = lowered(&native, &p, &HashSet::new()).expect(\"split-wave "
                    "gather\");\n"
                    "        assert!(!shader.dxil.is_empty());\n"
                    "        if let Ok(mut v) = validator::Validator::load(validator::Validator::de"
                    "fault_path().as_deref()) {\n"
                    "            let mut copy = shader.dxil.clone();\n"
                    "            v.validate(&mut copy).expect(\"DXIL validation failed\");\n"
                    "        }\n"
                    "    }\n"
                    "}\n"
                    "\n"
                    "#[test]\n"
                    "fn a_sum_of_halves_over_the_wave_is_the_consoles_tree_bit_for_bit()"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/intersect.rs",
        "78a1d99ed40ac200fd8c227c8c5462506788bf3b",
        [
            [
                (
                    "    Memory { handle: V, byte: V, low: V, high: V },"
                ),
                (
                    "    Memory { handle: V, byte: V, low: V, high: V, mapped: V },"
                ),
            ],
            [
                (
                    "                let (handle, byte) = self.bvh_memory(low, high, guard);"
                ),
                (
                    "                let (handle, byte, mapped) = self.bvh_memory(low, high, guard)"
                    ";"
                ),
            ],
            [
                (
                    "                    low,\n"
                    "                    high,\n"
                    "                }"
                ),
                (
                    "                    low,\n"
                    "                    high,\n"
                    "                    mapped,\n"
                    "                }"
                ),
            ],
            [
                (
                    "        let triangle = self.bvh_triangle(at, kind, &ray);"
                ),
                (
                    "        let triangle = self.bvh_triangle(at, kind, &ray);\n"
                    "        let triangle = if let NodeAt::Memory { mapped, .. } = at {\n"
                    "            std::array::from_fn(|k| {\n"
                    "                let miss = self.s.m.i32(bvh::MISS[k].to_bits());\n"
                    "                self.s.m.select(self.cur, mapped, triangle[k], miss)\n"
                    "            })\n"
                    "        } else { triangle };"
                ),
            ],
            [
                (
                    "    fn bvh_memory(&mut self, low: V, high: V, guard: Option<V>) -> (V, V) {"
                ),
                (
                    "    fn bvh_memory(&mut self, low: V, high: V, guard: Option<V>) -> (V, V, V) {"
                ),
            ],
            [
                (
                    "            return (handle, at);"
                ),
                (
                    "            return (handle, at, inside);"
                ),
            ],
            [
                (
                    "        self.memory(low, high, guard)"
                ),
                (
                    "        let (handle, byte) = self.memory(low, high, guard);\n"
                    "        let mapped = self.raw_mapping_present.take().expect(\"directory lookup "
                    "predicate\");\n"
                    "        (handle, byte, mapped)"
                ),
            ],
            [
                (
                    "    fn bvh_node_words(&mut self, at: NodeAt, base: Option<V>, offset: u32, cou"
                    "nt: u32) -> Vec<V> {"
                ),
                (
                    "    fn bvh_node_words(&mut self, at: NodeAt, base: Option<V>, offset: u32, cou"
                    "nt: u32) -> (Vec<V>, V) {"
                ),
            ],
            [
                (
                    "        let mut second = None;\n"
                    "        let mut out = Vec::with_capacity(count as usize);"
                ),
                (
                    "        let mut second = None;\n"
                    "        let first_mapped = match at {\n"
                    "            NodeAt::Buffer { .. } => self.s.m.bool(true),\n"
                    "            NodeAt::Memory { mapped, .. } => mapped,\n"
                    "        };\n"
                    "        let mut out = Vec::with_capacity(count as usize);"
                ),
            ],
            [
                (
                    "                NodeAt::Memory { low, high, .. } => *second.get_or_insert_with"
                    "(|| {\n"
                    "                    let (low, high) = self.address_plus(low, high, 64);\n"
                    "                    // Every lane in this block runs the instruction.\n"
                    "                    let (handle, byte) = self.bvh_memory(low, high, None);\n"
                    "                    let k64 = self.s.m.i32(64);\n"
                    "                    (handle, self.s.m.bin(c, Bin::Sub, byte, k64))\n"
                    "                }),"
                ),
                (
                    "                NodeAt::Memory { low, high, .. } => {\n"
                    "                    let (handle, byte, _) = *second.get_or_insert_with(|| {\n"
                    "                        let (low, high) = self.address_plus(low, high, 64);\n"
                    "                        let (handle, byte, mapped) = self.bvh_memory(low, high"
                    ", None);\n"
                    "                        let k64 = self.s.m.i32(64);\n"
                    "                        (handle, self.s.m.bin(c, Bin::Sub, byte, k64), mapped)"
                    "\n"
                    "                    });\n"
                    "                    (handle, byte)\n"
                    "                },"
                ),
            ],
            [
                (
                    "        out\n"
                    "    }\n"
                    "\n"
                    "    /// The node's title address"
                ),
                (
                    "        let mapped = if let Some((_, _, second_mapped)) = second {\n"
                    "            self.s.m.bin(c, Bin::And, first_mapped, second_mapped)\n"
                    "        } else { first_mapped };\n"
                    "        (out, mapped)\n"
                    "    }\n"
                    "\n"
                    "    /// The node's title address"
                ),
            ],
            [
                (
                    "        let children = self.bvh_node_words(at, None, 0, 4);"
                ),
                (
                    "        let (children, _) = self.bvh_node_words(at, None, 0, 4);"
                ),
            ],
            [
                (
                    "        let words = self.bvh_node_words(at, None, 16, 24);"
                ),
                (
                    "        let (words, wide_mapped) = self.bvh_node_words(at, None, 16, 24);"
                ),
            ],
            [
                (
                    "        let words = self.bvh_node_words(at, None, 16, 12);"
                ),
                (
                    "        let (words, half_mapped) = self.bvh_node_words(at, None, 16, 12);"
                ),
            ],
            [
                (
                    "        self.cur = join;\n"
                    "        let mut coords = Vec::with_capacity(24);"
                ),
                (
                    "        self.cur = join;\n"
                    "        let mapped = self.s.m.phi(join, self.s.t.i1);\n"
                    "        self.s.m.set_phi(mapped, vec![(wide_mapped, wide_block), (half_mapped,"
                    " half_block)]);\n"
                    "        let mut coords = Vec::with_capacity(24);"
                ),
            ],
            [
                (
                    "            let hit = self.s.m.bin(c, Bin::And, hit, on);"
                ),
                (
                    "            let hit = self.s.m.bin(c, Bin::And, hit, on);\n"
                    "            let hit = self.s.m.bin(c, Bin::And, hit, mapped);"
                ),
            ],
            [
                (
                    "        let id = self.bvh_node_words(at, None, 60, 1)[0];"
                ),
                (
                    "        let id = self.bvh_node_words(at, None, 60, 1).0[0];"
                ),
            ],
            [
                (
                    "            let words = self.bvh_node_words(at, Some(byte), 0, 3);"
                ),
                (
                    "            let (words, _) = self.bvh_node_words(at, Some(byte), 0, 3);"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/resource.rs",
        "2b6edd465207ed278030c38c79cf3d65760412e6",
        [
            [
                (
                    "                } if inst.name().contains(\"_load_\") || inst.name().contains(\"_"
                    "store_\") => {"
                ),
                (
                    "                } if inst.name().contains(\"_load_\") || inst.name().contains(\"_"
                    "store_\")\n"
                    "                    || inst.name().starts_with(\"s_atomic_\") => {"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/shader.rs",
        "b49bc6def69b7d91d8a90d9fe4d5df6daebe4678",
        [
            [
                (
                    "    pub const ATOMIC_TYPED64: u64 = 1 << 27;"
                ),
                (
                    "    pub const ATOMIC_TYPED64: u64 = 1 << 27;\n"
                    "    pub const ATOMIC_LDS64: u64 = 1 << 28;"
                ),
            ],
            [
                (
                    "        let arr = self.m.array(self.lds_dwords, self.t.i32);"
                ),
                (
                    "        // Round to a full 64-bit word so a same-size wide array view\n"
                    "        // can alias the very same group-shared bytes.\n"
                    "        let arr = self.m.array(self.lds_dwords.next_multiple_of(2), self.t.i32"
                    ");"
                ),
            ],
            [
                (
                    "        if self.flags & flags::ATOMIC_HEAP64 != 0 {\n"
                    "            features |= 0x1000_0000;\n"
                    "        }"
                ),
                (
                    "        if self.flags & flags::ATOMIC_HEAP64 != 0 {\n"
                    "            features |= 0x1000_0000;\n"
                    "        }\n"
                    "        if self.flags & flags::ATOMIC_LDS64 != 0 {\n"
                    "            features |= 0x80_0000;\n"
                    "        }"
                ),
            ],
        ],
    ],
    [
        "crates/victory-shader/src/emit/bitcode.rs",
        "40b0883ae4bcfab2b19c80dc693331720ae3c525",
        [
            [
                (
                    "                    init,\n"
                    "                    linkage,\n"
                    "                    3,\n"
                    "                    0,"
                ),
                (
                    "                    init,\n"
                    "                    linkage,\n"
                    "                    if g.space == 3 { 4 } else { 3 }, // LDS: 8-byte alignment"
                    "\n"
                    "                    0,"
                ),
            ],
        ],
    ],
]

def normalized(data):
    return data.replace(b"\r\n", b"\n")

def transform(data, edits):
    source = normalized(data).decode("utf-8")
    for before, after in edits:
        if source.count(before) != 1:
            raise ValueError("Packed-dot anchor differs.")
        source = source.replace(before, after)
    result = source.encode("utf-8")
    return result.replace(b"\n", b"\r\n") if b"\r\n" in data else result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--lighting-memory", action="store_true")
    args = parser.parse_args()
    root = args.checkout.resolve()
    try:
        if not (root / ".git").exists():
            raise ValueError("Separate checkout required.")
        pending = {}
        for path, expected, edits in SPECS:
            target = root / path
            if target.resolve() != target or not target.is_file():
                raise ValueError("Invalid path.")
            original = subprocess.check_output(["git", "show", "HEAD:" + path], cwd=root)
            if blob_hash(normalized(original)) != expected:
                raise ValueError("Unexpected pinned blob.")
            predecessor = original
            if path == SPECS[0][0]:
                predecessor = lighting_patch(original, scalar_only=not args.lighting_memory)
                if args.lighting_memory:
                    feedback_edits = next(e for p, _, e in FEEDBACK_SPECS if p == path)
                    predecessor = feedback_patch(predecessor, feedback_edits)
            if path == SPECS[0][0] and args.lighting_memory:
                edits = [(before, after.replace("self.memory(aligned, word_hi, guard)",
                                                "self.memory(aligned, word_hi, guard, false)")
                         .replace("self.memory(aligned, hi, guard)", "self.memory(aligned, hi, guard, true)")
                         .replace("self.memory(next_lo, next_hi, None)", "self.memory(next_lo, next_hi, None, true)")
                         .replace("let (h, byte) = self.memory(lo, hi, guard);\n            let mapped =",
                                  "let (h, byte) = self.memory(lo, hi, guard, true);\n            let mapped =")
                         .replace("self.memory(addr, hi, Some(active))", "self.memory(addr, hi, Some(active), true)"))
                         for before, after in edits]
            if path.endswith("/shader.rs") and args.lighting_memory:
                feedback_edits = next(e for p, _, e in FEEDBACK_SPECS if p == path)
                predecessor = feedback_patch(predecessor, feedback_edits)
            if path.endswith("/intersect.rs") and args.lighting_memory:
                feedback_edits = next(e for p, _, e in FEEDBACK_SPECS if p == path)
                predecessor = feedback_patch(predecessor, feedback_edits)
                edits = [(before.replace("self.memory(low, high, guard)", "self.memory(low, high, guard, false)"),
                          after.replace("self.memory(low, high, guard)", "self.memory(low, high, guard, false)"))
                         for before, after in edits]
            current = target.read_bytes()
            if normalized(current) != normalized(predecessor):
                raise ValueError("Unexpected predecessor source.")
            pending[target] = transform(current, edits)
        if args.apply:
            for target, data in pending.items():
                target.write_bytes(data)
        print("Packed-dot source checks passed.")
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("Packed-dot preparation failed.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
