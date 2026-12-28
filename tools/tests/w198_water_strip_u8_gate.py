#!/usr/bin/env python3
"""w198_water_strip_u8_gate.py — the W198-D F2 school-water strip brightness
u8-wrap gate.

Compiles tools/tests/w198_water_strip_u8_harness.c (the REAL
sh1x_school_water_draw, src/sh1_water.c unity-included through the full
fog_poc.c prefix — the w198_water_dte harness pattern) and requires ALL
PASS:

  A. the untapered row == the light passthrough (the &0xFF no-op leg);
  B. the tapered overshoot row (var_s2 = 136806 > 4096, raw = -118): the
     emitted corners == raw & 0xFF == 138 (the engine's u8 field_23C
     store, water.c:455/:578) — the OLD code clamped to 0 here;
  C. the 204-case (len, termLen, scroll) sweep: the wrap law on every
     tapered corner, every negative-raw corner non-zero;
  D. the shipped map1_s02 stream (terminator len 0): all corners the
     light passthrough — the fix is inert on shipped data.

The second build runs the same battery under -fsanitize=address (the
draw path must be OOB/leak clean).

CONTROL (pristine main): legs B2/C1/C2 FAIL — the old [0,255] clamp
emits 0 for every negative cos·light product (verified on the REBUILT
baseline worktree /tmp/w198-fix8/base; 4 ok, 3 FAIL, rc=1).

Usage: python3 -I tools/tests/w198_water_strip_u8_gate.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w198_water_strip_u8_harness.c")


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w198_water_strip_u8_gate: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def main():
    if not os.path.isfile(HARNESS):
        print("w198_water_strip_u8_gate: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w198wsu8_") as tmp:
        plain = build(tmp, "w198wsu8_plain")
        if plain is None:
            return 1
        r = subprocess.run([plain], cwd=REPO, capture_output=True, text=True,
                           timeout=180)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w198_water_strip_u8_gate: FAIL (assertions)")
            return 1

        san = build(tmp, "w198wsu8_asan", "-fsanitize=address")
        if san is None:
            return 1
        r2 = subprocess.run([san], cwd=REPO, capture_output=True, text=True,
                            timeout=300)
        sys.stdout.write(r2.stdout)
        bad = [l for l in (r2.stderr or "").splitlines()
               if "ERROR: AddressSanitizer" in l or "LeakSanitizer" in l]
        if r2.returncode != 0 or bad:
            print("w198_water_strip_u8_gate: FAIL (ASAN)")
            for l in bad[:10]:
                print("  " + l)
            return 1
        print("w198_water_strip_u8_gate: ALL PASS (wrap law + ASAN clean)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
