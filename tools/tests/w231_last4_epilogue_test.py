#!/usr/bin/env python3
"""w231_last4_epilogue_test.py — W231: the LAST4 (func_800E62CC)
epilogue-static lifecycle — the case-11 arm, the case-0 clear, the
map-boot reset, and the dolly-feed isolation.

THE BUG (W231, primary-verified against the decomp): the engine arms the
SAME D_800F4820 epilogue-static family on TWO driver paths —
  func_800E7380 (LAST5 fn1) case 5 (:7135-7139: func_800D7E50 +
    func_800D947C + D_800F4824 = 0 + D_800F4820 = 1) with its OWN fn
    tail walking the D_800ED8B0[step] dolly rows every tick
    (:7196-7220 — the ONLY D_800ED8B0 walker in the overlay);
  func_800E62CC (LAST4) case 11 (:6716-6720: SysWork_StateStepIncrement
    (0); D_800F4820 = 1; D_800F4824 = 0; flag 593 — then the fall into
    case 12 the same tick) with NO dolly feed, and case 0 (:6624:
    D_800F4820 = 0 — before the increment to 1) clearing any stale arm.
The per-frame FX hook func_800E9874 (:8233-8252) runs the interference
family (func_800D5E78, under the D_800F4838 == 0 sub-gate — 0 through
the whole LAST4 window: its only writers are func_800E787C
(:7302/:7420/:7455/:7518) + func_800E86BC (:7703/:7741), the ENDAB/ENDBB
drivers of map event [10] which runs AFTER LAST4's event [8], plus the
map boot :8177) + the noise grid (D7D08, the open item) + the 80-slot
static pool (func_800D917C) for BOTH arms. The map boot
(Map_WorldObjectsInit :8142, the .initWorldObjects registration
header.c:61 -> func_8005E650 env_effects.c:305-307 ->
GameBoot_InGameInit game_boot.c:297) resets the family at every map
load (:8172-8178).
The port armed ONLY on the LAST5 path (k_semLnHooks' single act-3 row +
the W148 tail feed): LAST4 never armed (the interference family never
ran during steps 11-41), a stale arm from a prior LAST5 walk in one
process persisted (no :6624-equivalent clear, no production reset —
sh1_lightning_reset had NO production caller).

THE FIX (this branch):
  sh1_lightning.c — the dolly feed gate g_lnDollyFeedOn (the E7380
    tail-only law: ONLY sh1_lightning_epilogue sets it; ln_dolly_walk
    requires it) + the new export sh1_lightning_epilogue_arm(on) (the
    E62CC arm-only surface: the 0->1 pool re-init + the gate, NO feed);
  sh1_dms.c — the k_semLnHooks act-4 rows { "LAST4", 0, 0, 4, 0 } (the
    :6624 case-0 clear) + { "LAST4", 0, 11, 4, 1 } (the :6716-6720
    case-11 arm) + the dispatch case;
  sh1_main.c — the PRODUCTION sh1_lightning_reset at the map-load
    WorldObjectsInit stand-in (the scene load + the R room-reload —
    the engine's every-map-load init), NOT sem_end (the W220 law: the
    family deliberately SURVIVES the walk END into the ending screens)
    and NOT the per-driver arm (the endings chain runs several drivers
    on ONE map load).

LAYERS:
  A. THE HARNESS (this repo): w231_last4_epilogue_harness.c — the
     w156-counter-walk include/stub chain + the REAL lightning module
     (the lightning_family_test.c unity pattern), fused per tick
     exactly as the engine frames it (the update phase's
     sh1_dms_player_step -> the border/fade pumps -> the draw phase's
     sh1_lightning_tick). Laws: A1 the walk reaches step 11; A2 the
     family arms at step 11's visit; A3 the interference tick runs
     (the staged D_800F2418 slot decays); B1 NO dolly pendings/actives
     ever during LAST4 (the feed isolation); C1 the E7380 surface arms
     WITH the feed (the LAST5-positive half; the E2E walk-leg is the
     w198 Layer-D disclosed diagnostic); C-PRE the W220 survival;
     C2 LAST4's case-0 visit CLEARS the armed family; C3 the family
     re-arms at LAST4's own case 11; D1 sh1_lightning_reset clears the
     armed family + pools.
  B. THE OLD-CODE DISCRIMINATOR: the SAME harness compiled against a
     pre-#1257-base (9c4d98fab) worktree must FAIL with the four-law RED
     signature: A2/A3 (never armed, the interference tick dead) +
     C2/C3 (the stale arm persists — no case-0 clear).
  C. THE SHIPPED SOURCE: the act-4 rows + the dispatch case in
     sh1_dms.c; the feed gate + the arm-only export in sh1_lightning.c;
     the two production sh1_lightning_reset call sites in sh1_main.c
     (the scene load + the R room-reload WorldObjectsInit stand-ins);
     and the W220 NEGATIVE — sem_end still calls NO
     sh1_lightning_reset.

Usage: python3 tools/tests/w231_last4_epilogue_test.py
Env:   W231_BASE (default /home/z/w231-base), W231_SKIP_BASE=1,
       SH1_ASSETS (default /home/z/my-project/sh1_assets)
Exit:  0 = PASS (SKIPs disclosed), 1 = FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BASE = os.environ.get("W231_BASE", "/home/z/w231-base")
# W232: the RED discriminator's base is PINNED to the last pre-#1257
# main (the #1256 merge 9c4d98fab) — "pristine origin/main" stopped
# being RED when #1257 landed; the pinned commit keeps the four-law
# RED signature verifiable forever.
BASE_REF = os.environ.get("W231_BASE_REF", "9c4d98fab")
CC = os.environ.get("CC", "cc")

fails = []
skips = []

ALL_LAWS = ["A1", "A2", "A3", "B1", "C1", "C-PRE", "C2", "C3", "D1"]
RED_LAWS = ["A2", "A3", "C2", "C3"]


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


def dms_path(name):
    cands = [
        os.path.join(os.environ.get("SH1_ASSETS",
                                    "/home/z/my-project/sh1_assets"),
                     "ANIM", name),
        os.path.join(REPO, "input", "anim", name),
    ]
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def build_and_run(srcdir, tag):
    """Compile the harness against srcdir's component tree, run it on
    the repo corpus DMS pair. Returns (rc, markers dict) — rc None on
    build failure."""
    out = os.path.join(tempfile.gettempdir(), "w231_epilogue_%s" % tag)
    r = subprocess.run(
        [CC, "-O1", "-std=c99", "-I", os.path.join(srcdir),
         "-o", out, os.path.join(HERE, "w231_last4_epilogue_harness.c"),
         "-lm"],
        capture_output=True, text=True)
    if r.returncode != 0:
        return None, r.stderr[-2000:]
    d4 = dms_path("LAST4.DMS")
    d5 = dms_path("LAST5.DMS")
    if not d4 or not d5:
        return None, "no corpus DMS (LAST4/LAST5 not in SH1_ASSETS/ANIM" \
                     " or <repo>/input/anim)"
    r = subprocess.run([out, d4, d5], capture_output=True, text=True,
                       timeout=1800)
    markers = {}
    for m in re.finditer(r"^(A1|A2|A3|B1|C1|C-PRE|C2|C3|D1) (ok|FAIL)",
                         r.stdout, re.M):
        markers[m.group(1)] = m.group(2)
    return r.returncode, (markers, r.stdout)


print("w231_last4_epilogue_gate — the LAST4 epilogue-static lifecycle")

# ---- Layer A: the fixed tree -------------------------------------------
print("[A] the harness on THIS tree:")
rcA, outA = build_and_run(os.path.join(REPO, "src"), "fix")
if rcA is None:
    print("  FAIL build/run (fix): %s" % (outA,))
    fails.append("A-build")
else:
    markersA, stdoutA = outA
    tail = [l for l in stdoutA.splitlines()
            if l.startswith(("A1", "A2", "A3", "B1", "C1", "C-PRE", "C2",
                             "C3", "D1", "w231_"))][-10:]
    for l in tail:
        print("    " + l)
    check("A: the harness ALL PASS on the fixed tree (exit %d)" % rcA,
          rcA == 0 and all(markersA.get(k) == "ok" for k in ALL_LAWS),
          "markers=%s" % markersA)

# ---- Layer B: the pristine origin/main discriminator --------------------
print("[B] the SAME harness on the pre-#1257 base (%s):" % BASE_REF)
if os.environ.get("W231_SKIP_BASE"):
    skips.append("B (W231_SKIP_BASE)")
    print("  SKIP (W231_SKIP_BASE)")
elif not os.path.isdir(os.path.join(BASE, "src")):
    # auto-create the worktree (the w228 operator form, made self-serve)
    r = subprocess.run(["git", "-C", REPO, "worktree", "add", BASE,
                        BASE_REF], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.isdir(os.path.join(BASE, "src")):
        skips.append("B (no %s — git worktree add %s origin/main)" %
                     (BASE, BASE))
        print("  SKIP (absent %s: %s)" % (BASE, r.stderr.strip()[-160:]))
    else:
        print("  (worktree created at %s)" % BASE)
if not any(s.startswith("B ") for s in skips):
    rcB, outB = build_and_run(os.path.join(BASE, "src"), "base")
    if rcB is None:
        print("  FAIL build/run (base): %s" % (outB,))
        fails.append("B-build")
    else:
        markersB, stdoutB = outB
        for l in [l for l in stdoutB.splitlines()
                  if l.startswith(("A2", "A3", "C2", "C3", "w231_"))][-6:]:
            print("    " + l)
        check("B: the harness FAILS on the pre-#1257 base with the "
              "four-law RED signature (A2/A3/C2/C3)",
              rcB == 1 and all(markersB.get(k) == "FAIL" for k in RED_LAWS)
              and markersB.get("A1") == "ok",
              "markers=%s" % markersB)

# ---- Layer C: the shipped source ---------------------------------------
print("[C] the shipped source:")


def src(rel):
    with open(os.path.join(REPO, rel), "r") as f:
        return f.read()


dms = src("src/sh1_dms.c")
ln = src("src/sh1_lightning.c")
lnh = src("src/sh1_lightning.h")
main = src("src/sh1_main.c")

check("C1: k_semLnHooks carries the LAST4 case-0 clear row "
      "{ \"LAST4\", 0, 0, 4, 0 }",
      '{ "LAST4", 0, 0, 4, 0 },' in dms)
check("C2: k_semLnHooks carries the LAST4 case-11 arm row "
      "{ \"LAST4\", 0, 11, 4, 1 }",
      '{ "LAST4", 0, 11, 4, 1 },' in dms)
check("C3: the dispatch routes act 4 to sh1_lightning_epilogue_arm",
      "case 4: sh1_lightning_epilogue_arm(h->arg); break;" in dms)
check("C4: sh1_lightning.c defines the arm-only export",
      "void sh1_lightning_epilogue_arm(int on) {" in ln and
      "void sh1_lightning_epilogue_arm(int on);" in lnh)
check("C5: ln_dolly_walk requires the E7380 feed gate "
      "(the E62CC arm walks NO dolly rows)",
      "if (!g_lnEpilogueStatic || !g_lnDollyFeedOn) return;" in ln)
check("C6: ONLY sh1_lightning_epilogue sets the feed ON (the E7380 "
      "surface); the arm-only export keeps it OFF",
      "g_lnDollyFeedOn = (on != 0) ? 1 : 0;" in ln and
      ln.count("g_lnDollyFeedOn = 0;") >= 2)
check("C7: sh1_lightning_reset clears the feed gate",
      "g_lnDollyFeedOn = 0;               /* W231" in ln)
check("C8: the PRODUCTION reset — sh1_main.c's map-load WorldObjectsInit "
      "stand-in calls sh1_lightning_reset (the scene load + the R "
      "room-reload)",
      main.count("sh1_lightning_reset();") >= 2 and
      "W231: THE MAP-BOOT LIGHTNING RESET" in main)
check("C9: the W220 law intact — sem_end still calls NO "
      "sh1_lightning_reset (the family SURVIVES the walk END)",
      not re.search(r"^\s*sh1_lightning_reset\s*\(\s*\)\s*;", dms,
                    re.M))
check("C10: the LAST5 tail feed (the W148 surface) unchanged — the ONE "
      "setter of the feed",
      'sh1_lightning_epilogue(1, p->semStep);' in dms)

print()
if fails:
    print("w231_last4_epilogue_gate: FAIL (%d)" % len(fails))
    sys.exit(1)
print("w231_last4_epilogue_gate: PASS" +
      (" (skips: %s)" % ", ".join(skips) if skips else ""))
sys.exit(0)
