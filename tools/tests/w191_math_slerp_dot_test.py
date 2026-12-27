#!/usr/bin/env python3
"""w191_math_slerp_dot_test.py — W191: the quat_slerp w-first-dot gate.

THE LAW (three.js r170 Quaternion.slerp — the port target; the r170
source is the base64 `three` importmap blob, camtrack.html:15): slerp
does NOT call dot() — it inlines the W-FIRST accumulation

    let s = this._w, n = this._x, i = this._y, r = this._z;
    let a = s * t._w + n * t._x + i * t._y + r * t._z;  (float64)

— a different float64 sum from dot()'s xyzw order (dot():
x*v.x + y*v.y + z*v.z + w*v.w, which quat_dot64 correctly models for
dot()/angleTo/the camtrack norm law and stays xyzw). The pre-W191
quat_slerp took cosHalfTheta from the xyzw dot — diverging from the
law the file's own W142 comment quotes.

Checks:
  A. the PoC source: quat_slerp inlines the w-first form; quat_dot64
     stays the xyzw dot() law (dot/norm/angleTo unchanged).
  B. the numeric battery (w191_math_slerp_dot_harness.c): the
     expression-level law divergence (the double straddle pair), a
     concrete float32 diverging pair, the 2,000,000-pair census (the
     divergence class is real, bounded, sub-visual), and the
     dot()/angleTo invariances.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))

failures = []


def ok(cond, msg):
    print("[%s] %s" % ("PASS" if cond else "FAIL", msg))
    if not cond:
        failures.append(msg)
    return cond


def read(p):
    with open(p, "r", errors="replace") as f:
        return f.read()


# ---------------- A. the source law ----------------
src = read(os.path.join(REPO, "src", "sh1_math.c"))
ok("double cosHalf = (double)a.w * b.w + (double)a.x * b.x\n"
   "                   + (double)a.y * b.y + (double)a.z * b.z;" in src,
   "A1. quat_slerp inlines the W-FIRST accumulation (three.js r170's "
   "slerp law — the file's own W142 quote)")
ok("double cosHalf = quat_dot64(a, b);" not in src,
   "A2. quat_slerp no longer takes cosHalf from the xyzw dot "
   "(the pre-W191 form)")
ok("return (double)a.x * b.x + (double)a.y * b.y + (double)a.z * b.z "
   "+ (double)a.w * b.w;" in src,
   "A3. quat_dot64 STAYS the xyzw dot() law (dot()/angleTo/the camtrack "
   "norm law — unchanged)")
ok("W-FIRST accumulate is inlined at quat_slerp's own call" in src,
   "A4. the W142 comment now records the split (slerp's own accumulate "
   "vs dot())")

# ---------------- B. the numeric battery ----------------
h = os.path.join(HERE, "w191_math_slerp_dot_harness.c")
exe = "/tmp/w191_math_slerp_dot_harness"
try:
    b = subprocess.run(
        ["cc", "-O2", "-std=c99", "-Wall", "-Wextra",
         "-Wno-unused-function", "-o", exe, h, "-lm"],
        capture_output=True, text=True, timeout=300)
    ok(b.returncode == 0, "B1. the harness compiles clean %s"
       % (b.stderr.strip()[:200] if b.returncode else ""))
    if b.returncode == 0:
        r = subprocess.run([exe], capture_output=True, text=True,
                           timeout=300, cwd=REPO)
        ok(r.returncode == 0 and "ALL PASS" in r.stdout,
           "B2. the numeric battery (10 checks) — %s"
           % (r.stdout.strip().splitlines()[-1]
              if r.stdout.strip() else "(no output)"))
except Exception as e:  # noqa: BLE001
    ok(False, "B. the harness run: %s" % e)

print("w191_math_slerp_dot_test: %s"
      % ("FAIL (%d)" % len(failures) if failures else "ALL PASS"))
sys.exit(1 if failures else 0)
