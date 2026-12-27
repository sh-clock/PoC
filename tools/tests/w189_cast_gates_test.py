#!/usr/bin/env python3
"""w189_cast_gates_test.py — the W189-F defined-cast gate driver.

Drives tools/tests/w189_cast_gates_harness.c (the json_laws_test.py
pattern: compile the unity-prefix harness, run it, exit nonzero on any
FAIL row). The harness proves the two laws the W189-F fix rides on:

  1. IN-RANGE IDENTITY  — jd2i(d) == (int)d for every finite in-range
     double and jd2f(d) == (float)d below the float overflow threshold
     (4.2M+ checked values incl. every corpus class the ten fixed sites
     consume), so the fix is behavior-identical for every well-formed
     GLB input.

  2. DEFINED HOSTILE RESULT — jd2i(inf/NaN/out-of-range) == INT_MIN
     (the x86-64 cvttsd2si "integer indefinite" every validated build
     produced) and jd2f(past-threshold) == +/-inf (the cvtsd2ss result),
     with the consumer forms defined and byte-identical to the pre-fix
     practical x86-64 results (jat NULL, clut 0x0000, flat byte 0).

The real hostile-GLB UBSAN before/after runs (six traps in
sh1_sh1x_ot.c + nine in sh1_dms.c pre-fix, ZERO post-fix) are the fix
PR's evidence; this gate is the committed regression probe for the
accessor laws themselves.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w189_cast_gates_harness.c")


def main():
    if not os.path.isfile(HARNESS):
        print("w189_cast_gates_test: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w189f_") as tmp:
        bin_ = os.path.join(tmp, "w189_cast_gates_harness")
        cc = subprocess.run(
            ["cc", "-O2", "-std=c99", "-w", "-I", "src", "-o", bin_,
             os.path.relpath(HARNESS, REPO), "-lm"],
            cwd=REPO, capture_output=True, text=True)
        if cc.returncode != 0:
            print("w189_cast_gates_test: FAIL (harness build)")
            print(cc.stderr[:2000])
            return 1
        r = subprocess.run([bin_], cwd=REPO, capture_output=True, text=True,
                           timeout=300)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w189_cast_gates_test: FAIL")
            return 1
        print("w189_cast_gates_test: ALL PASS")
        return 0


if __name__ == "__main__":
    sys.exit(main())
