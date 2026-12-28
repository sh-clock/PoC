#!/usr/bin/env python3
"""json_laws_test.py — the W120 strict-parse law gate (W176).

Compiles tools/tests/json_laws_harness.c (the unity-prefix battery over
the REAL src/sh1_json.c — no stub, no copy) and requires ALL PASS:
every valid form parses, every hostile form refused, nothing crashes.
This is the committed gate the W146 record called for ("NO committed
gate exists for the W120 strict-parse laws" — the batteries were
session-local until now).

Usage: python3 -I tools/tests/json_laws_test.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "json_laws_harness.c")


def main():
    if not os.path.isfile(HARNESS):
        print("json_laws_test: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w176j_") as tmp:
        bin_ = os.path.join(tmp, "json_laws_harness")
        cc = subprocess.run(
            ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_,
             os.path.relpath(HARNESS, REPO), "-lm"],
            cwd=REPO, capture_output=True, text=True)
        if cc.returncode != 0:
            print("json_laws_test: FAIL (harness build)")
            print(cc.stderr[:2000])
            return 1
        r = subprocess.run([bin_], cwd=REPO, capture_output=True, text=True,
                           timeout=120)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("json_laws_test: FAIL")
            return 1
        print("json_laws_test: ALL PASS")
        return 0


if __name__ == "__main__":
    sys.exit(main())
