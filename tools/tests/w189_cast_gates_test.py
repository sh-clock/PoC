#!/usr/bin/env python3
"""w189_cast_gates_test.py — the W189-L unguarded double->int cast sweep.

Compiles tools/tests/w189_cast_gates_harness.c (the unity-prefix battery
over the REAL src/sh1_scene.c sh1x_load — no stub, no copy) TWICE and
requires BOTH halves:

  1. the VALUE half — plain -O1 build, every assertion must pass: each
     swept site lands on the DEFINED value under the hostile 1e999 doc
     (INT_MIN, or its masked/truncated low bits — the exact practical
     x86-64 cvttsd2si result, now defined) and the well-formed doc is a
     bit-exact passthrough (jd2i(x) == (int)x for every in-range double);
  2. the UBSAN half — the same harness under
     -fsanitize=undefined,float-cast-overflow must run with ZERO
     "runtime error:" lines on stderr. This is the differential: the
     raw (int) casts at the swept sites were C11 6.3.1.4 UB, and on
     pristine main the same hostile doc fires a float-cast-overflow
     report at every distinct parse line (the ~28-site sweep's control,
     recorded in the W189-L commit body).

Usage: python3 -I tools/tests/w189_cast_gates_test.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w189_cast_gates_harness.c")


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w189_cast_gates_test: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def main():
    if not os.path.isfile(HARNESS):
        print("w189_cast_gates_test: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w189cg_") as tmp:
        # 1) the value half
        plain = build(tmp, "w189cg_plain")
        if plain is None:
            return 1
        r = subprocess.run([plain], cwd=REPO, capture_output=True, text=True,
                           timeout=120)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w189_cast_gates_test: FAIL (assertions)")
            return 1

        # 2) the UBSAN half: zero sanitizer reports on the hostile doc
        san = build(tmp, "w189cg_san",
                    "-fsanitize=undefined,float-cast-overflow")
        if san is None:
            return 1
        r2 = subprocess.run([san], cwd=REPO, capture_output=True, text=True,
                            timeout=120)
        sys.stdout.write(r2.stdout)
        reports = [l for l in r2.stderr.splitlines()
                   if "runtime error:" in l]
        if reports:
            print("w189_cast_gates_test: FAIL (%d sanitizer report(s)):"
                  % len(reports))
            for l in reports[:10]:
                print("  " + l)
            return 1
        print("w189_cast_gates_test: ALL PASS (values + UBSAN clean)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
