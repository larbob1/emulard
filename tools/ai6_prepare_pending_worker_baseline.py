#!/usr/bin/env python3
"""Review-only prospective AI6 test seam. No write/apply/compile/run option."""
import argparse
import hashlib
from pathlib import Path

PREIMAGE = "068d75f2a8a50b7a4f0ec7a45e9c849c657bcde1"
FIXTURE = "e5b85a0a7139b4681655c59f73b9942a530d66ad"
POSTIMAGE = "0e61d4f1fa3e617ca007128fce96d39ee6a5f0d4"
LEAF = Path("crates/victory-hle/src/modules/xasync.rs")
EDITS = [
  [
    "    status.store(result as u32 as usize, Ordering::Release);\n    *done = true;",
    "    status.store(result as u32 as usize, Ordering::Release);\n    #[cfg(test)]\n    ai6_pending_worker_baseline::event(ai6_pending_worker_baseline::PUBLISH);\n    *done = true;"
  ],
  [
    "            Some(queue) if queue.submit(COMPLETION, 0, task) == S_OK => {}\n            _ => task.run(true),",
    "            Some(queue) if queue.submit(COMPLETION, 0, task) == S_OK => {\n                #[cfg(test)]\n                ai6_pending_worker_baseline::event(if queue.ports[COMPLETION as usize].mode == Mode::Manual {\n                    ai6_pending_worker_baseline::SUBMIT_OK_MANUAL\n                } else {\n                    ai6_pending_worker_baseline::SUBMIT_OK_OTHER\n                });\n            }\n            _ => {\n                #[cfg(test)]\n                ai6_pending_worker_baseline::event(ai6_pending_worker_baseline::INLINE_FALLBACK);\n                task.run(true)\n            },"
  ],
  [
    "        let state = data.context.cast::<Data>();\n        match op {\n            // SAFETY: boxed in `pending_with`; nothing runs after cleanup.\n            OP_CLEANUP => drop(unsafe { Box::from_raw(state) }),",
    "        let state = data.context.cast::<Data>();\n        match op {\n            // SAFETY: boxed in `pending_with`; nothing runs after cleanup.\n            #[cfg(test)]\n            OP_CANCEL => {\n                ai6_pending_worker_baseline::event(ai6_pending_worker_baseline::CANCEL_PROVIDER);\n            }\n            OP_CLEANUP => {\n                #[cfg(test)]\n                ai6_pending_worker_baseline::event(ai6_pending_worker_baseline::CLEANUP_ENTER);\n                drop(unsafe { Box::from_raw(state) });\n                #[cfg(test)]\n                ai6_pending_worker_baseline::dropped();\n            }"
  ],
  [
    "                let (block, state) = (data.block as usize, state as usize);\n                std::thread::spawn(move || {\n                    let result = work.map_or(Err(E_ABORT), |work| work());",
    "                let (block, state) = (data.block as usize, state as usize);\n                #[cfg(test)]\n                let witness = ai6_pending_worker_baseline::current();\n                #[cfg(test)]\n                let worker_witness = witness.clone();\n                let worker = std::thread::spawn(move || {\n                    #[cfg(test)]\n                    let _scope = ai6_pending_worker_baseline::Scope::enter(worker_witness.clone());\n                    let result = work.map_or(Err(E_ABORT), |work| work());"
  ],
  [
    "                    if let Ok(bytes) = result {\n                        // SAFETY: the call is pending, so its state lives.",
    "                    if let Ok(bytes) = result {\n                        #[cfg(test)]\n                        if let Some(s) = worker_witness.as_ref() {\n                            if s.guard(1) { return; }\n                        }\n                        // SAFETY: the call is pending, so its state lives."
  ],
  [
    "                    XAsyncComplete(block as *mut AsyncBlock, hr, len);\n                });\n            }\n            // SAFETY: as above; the runtime checked the buffer's size.\n            OP_GET_RESULT => unsafe {\n                let state = (*state).lock().unwrap_or_else(|e| e.into_inner());",
    "                    #[cfg(test)]\n                    if hr < 0 {\n                        if let Some(s) = worker_witness.as_ref() {\n                            if s.guard(2) { return; }\n                        }\n                    }\n                    XAsyncComplete(block as *mut AsyncBlock, hr, len);\n                });\n                #[cfg(test)]\n                if let Some(s) = witness { s.keep_worker(worker); }\n                #[cfg(not(test))]\n                drop(worker);\n            }\n            // SAFETY: as above; the runtime checked the buffer's size.\n            OP_GET_RESULT => unsafe {\n                #[cfg(test)]\n                ai6_pending_worker_baseline::event(ai6_pending_worker_baseline::GET_RESULT);\n                let state = (*state).lock().unwrap_or_else(|e| e.into_inner());"
  ],
  [
    "    let removed = lock(&CALLS).remove(&(block as usize));\n    if let Some(call) = removed {\n        call.provider(OP_CLEANUP, block, 0, std::ptr::null_mut());",
    "    let removed = lock(&CALLS).remove(&(block as usize));\n    if let Some(call) = removed {\n        #[cfg(test)]\n        ai6_pending_worker_baseline::event(ai6_pending_worker_baseline::REGISTRY_REMOVED);\n        call.provider(OP_CLEANUP, block, 0, std::ptr::null_mut());"
  ]
]

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def preview(source, fixture):
    if blob(source) != PREIMAGE or blob(fixture) != FIXTURE:
        raise ValueError("exact preimage or fixture mismatch")
    for old, new in EDITS:
        a, b = old.encode("utf-8"), new.encode("utf-8")
        if source.count(a) != 1:
            raise ValueError("anchor missing or nonunique")
        source = source.replace(a, b, 1)
    source += b"\n" + fixture
    if blob(source) != POSTIMAGE:
        raise ValueError("prospective postimage mismatch")
    return source

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("prepared_checkout", type=Path)
    ns = ap.parse_args()
    src = (ns.prepared_checkout / LEAF).read_bytes()
    fixture = Path(__file__).with_name("ai6_pending_worker_baseline_fixture.rs").read_bytes()
    out = preview(src, fixture)
    print(f"preimage={blob(src)} fixture={blob(fixture)} prospective_postimage={blob(out)} bytes={len(out)}")
    print("PREVIEW ONLY: no file written, no test applied or executed")

if __name__ == "__main__":
    main()
