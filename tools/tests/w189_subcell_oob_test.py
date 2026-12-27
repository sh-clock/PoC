#!/usr/bin/env python3
"""w189_subcell_oob_test.py — the W189-K subcellTable hostile-pair gate.

Compiles tools/tests/w189_subcell_oob_harness.c (the unity-prefix battery
over the REAL src/sh1_scene.c sh1x_load — no stub, no copy) and requires
ALL PASS: the hostile [2000000000, 2000000000] pair clamps into the engine
domain [0, modelOrderSize], well-formed pairs pass through unchanged,
malformed rows keep the {0,0} cell, and the consumer's overflow-safe
window clamp handles the hostile pair with zero OOB reads.

THE CONTROL (recorded in the harness header; run on pristine main to
reproduce): the same hostile GLB through the full binary gives
UBSAN "signed integer overflow: 2000000000 + 2000000000" at
sh1_water.c:4715 + ASAN "SEGV on unknown address" at :4725 in
render_frame, and the 1e999 pair gives float-cast-overflow UB at the
sh1_scene.c parse — clean on the W189-K branch.

Usage: python3 -I tools/tests/w189_subcell_oob_test.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w189_subcell_oob_harness.c")


def main():
    if not os.path.isfile(HARNESS):
        print("w189_subcell_oob_test: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w189_") as tmp:
        bin_ = os.path.join(tmp, "w189_subcell_harness")
        cc = subprocess.run(
            ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_,
             os.path.relpath(HARNESS, REPO), "-lm"],
            cwd=REPO, capture_output=True, text=True)
        if cc.returncode != 0:
            print("w189_subcell_oob_test: FAIL (harness build)")
            print(cc.stderr[:2000])
            return 1
        r = subprocess.run([bin_], cwd=REPO, capture_output=True, text=True,
                           timeout=120)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w189_subcell_oob_test: FAIL")
            return 1
        print("w189_subcell_oob_test: ALL PASS")
        return 0


if __name__ == "__main__":
    sys.exit(main())
