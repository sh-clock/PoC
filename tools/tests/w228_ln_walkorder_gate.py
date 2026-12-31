#!/usr/bin/env python3
"""w228_ln_walkorder_gate.py — W228-A/A-2: the ELAST node-walk advance
runs for EVERY active slot BEFORE the draw's projection gate (the
frozen-texture-cycle root).

THE LAW (map7_s03_3.c, verified live on decomp ae9ba34f3):
  func_800DBABC:3115-3125   the arm: D_800F3D98[i] = Q12(1.0) (4096)
  func_800DBAE8:3131-3139   the fire gate: field_6 < D_800F3D98[idx]?
                            the ONLY writer of field_6 (never restored)
  the state-4 (:4810-4820) / state-10 (:4846-4865) entries arm the pool
  (func_800DD7D0/DD8CC -> DCFF8/DD044 -> DBABC) BEFORE the SAME tick's
  strikes (func_800E2664/E27D0 -> DD738 -> DBAE8), so the engine's first
  arm-tick check is 4096 < 4096 = FALSE — no flash, no draw. The port's
  g_lnFlashCool booted 0: the same check passed (0 < 4096), one early
  flash + one extra ln_rng16() draw, desynchronizing the module's ONE
  global RNG stream from the engine's from the first strike.

LAYERS:
  A. THE HARNESS (this repo): w228_ln_walkorder_harness.c, the
     lightning_family_test.c unity-include pattern — G1 the cold-boot
     image, G2 the arm-tick gate (no fire / no RNG draw / timers 4096),
     G3 the normal cadence intact (post-tick fire + spread + timer
     reset), G4 the W139 never-restore law, G5 the image consistency.
  B. THE OLD-CODE DISCRIMINATOR: the SAME harness compiled against a
     pristine origin/main worktree (REBUILT, never a reused binary)
     must FAIL (G1/G2 — the zero boot's signature).
  C. THE SHIPPED SOURCE: the static initializer present in this repo's
     sh1_lightning.c.

Usage: python3 tools/tests/w228_ln_walkorder_gate.py
Env:   WO_BASE (default /tmp/w228-walkorder/base), WO_SKIP_BASE=1
Exit:  0 = PASS (SKIPs disclosed), 1 = FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W228_REPO", os.path.abspath(os.path.join(HERE, "..", "..")))
BASE = os.environ.get("WO_BASE", "/tmp/w228-walkorder/base")

fails = []
skips = []


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


def build_and_run(srcdir, tag):
    """Compile the harness against srcdir's TUs and run it.
    Returns (rc, stdout) — rc None on build failure."""
    out = os.path.join(tempfile.gettempdir(), "w228_flashboot_%s" % tag)
    src = os.path.join(tempfile.gettempdir(), "w228_flashboot_%s.c" % tag)
    repo_root = os.path.dirname(srcdir.rstrip("/"))   # %REPO%/src/... form
    with open(os.path.join(HERE, "w228_ln_walkorder_harness.c"), "r") as f:
        body = f.read().replace("%REPO%", repo_root)
    with open(src, "w") as f:
        f.write(body)
    cc = os.environ.get("CC", "cc")
    r = subprocess.run(
        [cc, "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-function",
         "-I" + os.path.join(srcdir), "-o", out, src,
         os.path.join(srcdir, "sh1_gte.c"), "-lm"],
        capture_output=True, text=True)
    if r.returncode != 0:
        return None, r.stderr[-2000:]
    r = subprocess.run([out], capture_output=True, text=True)
    return r.returncode, r.stdout


print("w228_ln_walkorder_gate — the flash cooldown cold-boot .data image")

# ---- Layer A: the fixed tree ------------------------------------------------
print("[A] the harness on THIS tree:")
rcA, outA = build_and_run(os.path.join(REPO, "src"), "fix")
if rcA is None:
    print("  FAIL build (fix): %s" % outA)
    fails.append("A-build")
else:
    print(outA.rstrip())
    check("A: harness ALL PASS on the fixed tree", rcA == 0)

# ---- Layer B: the pristine origin/main discriminator ------------------------
print("[B] the SAME harness on pristine origin/main:")
if os.environ.get("WO_SKIP_BASE"):
    skips.append("B (WO_SKIP_BASE)")
    print("  SKIP (WO_SKIP_BASE)")
elif not os.path.isdir(os.path.join(BASE, "src")):
    skips.append("B (no %s — git worktree add %s origin/main)" % (BASE, BASE))
    print("  SKIP (absent %s)" % BASE)
else:
    rcB, outB = build_and_run(os.path.join(BASE, "src"), "base")
    if rcB is None:
        print("  FAIL build (base): %s" % outB)
        fails.append("B-build")
    else:
        print(outB.rstrip())
        check("B: harness FAILS on the pristine base (the zero-boot signature)",
              rcB != 0)

# ---- Layer C: the shipped source walks BEFORE the projection gate ----------
print("[C] the shipped source:")
src = os.path.join(REPO, "src", "sh1_lightning.c")
with open(src, "r") as f:
    body = f.read()
ok_c = True
for fn in ("ln_static_draw_slot", "ln_world_draw_flat"):
    i = body.find("static void %s(" % fn)
    if i < 0:
        ok_c = False
        break
    j = body.find("ln_project", i)             # first gate call after fn start
    k = body.find("ln_node_walk", i)           # first walk call after fn start
    if k < 0 or j < 0 or not (k < j):
        ok_c = False
check("C: ln_static_draw_slot + ln_world_draw_flat walk BEFORE ln_project", ok_c)

print()
if fails:
    print("w228_ln_walkorder_gate: FAIL (%d)" % len(fails))
    sys.exit(1)
print("w228_ln_walkorder_gate: PASS" + (" (skips: %s)" % ", ".join(skips) if skips else ""))
sys.exit(0)
