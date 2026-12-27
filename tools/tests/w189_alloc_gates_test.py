#!/usr/bin/env python3
"""w189_alloc_gates_test.py — the W189-M unchecked-allocation catch-up.

Compiles tools/tests/w189_alloc_gates_harness.c (the unity-prefix battery
over the REAL src/sh1_scene.c sh1x_load + the sb_push family — no stub,
no copy; calloc/realloc are deterministically interposable for the scene
component only) and requires ALL PASS: the four sh1x_load calloc refuses
(modelOrder / modelBuffers / billboards / subchunkRanges — each block
refuses cleanly under an injected OOM, never derefs NULL, later blocks
still parse), and the sb_push grow family (a refused grow sets failed
before any write, the old block survives, later pushes no-op; the
success path is byte-identical).

The second build runs the same battery under -fsanitize=address: the
refuse paths must be free of leaks (the parsed tree is jfree'd, the
mid-stream block is free'd) and OOB.

CONTROL (pristine main, i.e. WITHOUT the W189-M fixes): the harness
does not compile against the old sb_push (SceneBuild has no `failed`
field) — and with the interposer pointed at the old unchecked code the
first injected calloc/realloc failure is an immediate NULL-deref SEGV;
the recorded full-binary control is the /tmp RLIMIT probe in the W189-M
commit body (the base binary SEGVs under a capped address space where
the assembly grow refuses; the branch refuses the load cleanly).

Usage: python3 -I tools/tests/w189_alloc_gates_test.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w189_alloc_gates_harness.c")


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w189_alloc_gates_test: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def main():
    if not os.path.isfile(HARNESS):
        print("w189_alloc_gates_test: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w189ag_") as tmp:
        plain = build(tmp, "w189ag_plain")
        if plain is None:
            return 1
        r = subprocess.run([plain], cwd=REPO, capture_output=True, text=True,
                           timeout=120)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w189_alloc_gates_test: FAIL (assertions)")
            return 1

        san = build(tmp, "w189ag_asan", "-fsanitize=address")
        if san is None:
            return 1
        r2 = subprocess.run([san], cwd=REPO, capture_output=True, text=True,
                            timeout=120)
        sys.stdout.write(r2.stdout)
        bad = [l for l in (r2.stderr or "").splitlines()
               if "ERROR: AddressSanitizer" in l or "LeakSanitizer" in l]
        if r2.returncode != 0 or bad:
            print("w189_alloc_gates_test: FAIL (ASAN)")
            for l in bad[:10]:
                print("  " + l)
            return 1
        print("w189_alloc_gates_test: ALL PASS (values + ASAN clean)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
