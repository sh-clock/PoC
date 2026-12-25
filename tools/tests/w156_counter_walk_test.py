#!/usr/bin/env python3
"""w156_counter_walk_test.py — W156-D: the counter-gated StateStepSet jumps.

The engine's drivers carry a THIRD gated-advance class beside the
unconditional and savegame-flag StateStepSets: the COUNTER form — a
bespoke static accrues g_DeltaTime INSIDE the case body and the branch
fires at the guard's own Q12 threshold:

  * HSPTL2 case 8 (map3_s06_2.c:224-231, func_800D0C14):
        D_800D2734 += g_DeltaTime;
        if (D_800D2734 > Q12(2.0f) && g_SysWork.sysStateSteps[0] == 8)
            SysWork_StateStepSet(0, 9);
    — the accrual is the case body's own; the step carries a timer row
    (k_semCTimers { 8, ... }), so the walk's rowless fallback never ran
    and HSPTL2 STALLED FOREVER at step 8 (the port's step machine had no
    advance row for it at all — the extractor classified the row
    "counter" and both consumers only accepted "unconditional"/
    "savegame").

  * UFO5 case 10 (map6_s02_2.c:514-521, func_800CFC34):
        if (D_800D3C8C > Q12(8.0f)) {
            if (Savegame_EventFlagGet(EventFlag_469)) StateStepSet(0, 12);
            else                                      StateStepSet(0, 11);
        }
    — the accrual rides the post-switch block (map6_s02_2.c:196-200,
    steps 10/12/13 only).  The flags-FALSE default takes the else branch
    (10 -> 11) after the 8.0 s hold; the flag-TRUE branch (10 -> 12)
    never fires headless.  The step is ROWLESS, so the walk's 1.0 s
    rowless fallback fired it ~7 s early.

The fix (stacked on W155's guarded-jump plumbing): the counter rows ride
the jump graph with guard class 5 (the flags-FALSE default branch —
fires at the threshold) / 6 (the flag-TRUE branch — the headless reject),
the threshold rides the row (holdQ12), the walk skips the counter rows
in the entry loop (a threshold needs the step's own hold) and the walk's
counter stage (f0) accrues the engine's raw-Q12 dt and fires the W127
jump law at the strict > test.  The (f) rowless fallback never races a
counter row (the row owns its step).

THIS GATE compiles tools/tests/w156_counter_walk_harness.c (the REAL
sh1_dms.c walk on a loose DMS — no room GLB needed) and drives both
drivers, asserting the engine's own tick counts (30 Hz):

  1. HSPTL2: the walk REACHES step 8 and fires 8 -> 9 exactly 60 ticks
     (Q12(2.0f) at 30 Hz) after entering it.
  2. UFO5:  the walk reaches step 10 and fires 10 -> 11 exactly 241
     ticks after entering it (the 240-tick Q12(8.0f) hold + the strict >
     edge); 10 -> 12 NEVER fires; the walk reaches its natural END
     (UFO5's cases 11/12/13 post-switch accrual + the wait rows).

Usage: python3 tools/tests/w156_counter_walk_test.py [ANIM_DIR]
Env:   SH1_ASSETS (the rip root; ANIM/ under it), CC, SH1_DECOMP (unused
       here — the harness compiles the shipped tables, not the JSON).
Exit 0 PASS / 1 FAIL.  CONTROL on pristine main: HSPTL2 stalls at step 8
(no 8 -> 9) and UFO5 fires 10 -> 11 ~101 ticks after entry (the rowless
fallback) — both checks fail.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = os.environ.get("CC", "cc")
ANIM = (sys.argv[1] if len(sys.argv) > 1
        else os.path.join(os.environ.get("SH1_ASSETS",
                                         "/home/z/my-project/sh1_assets"),
                          "ANIM"))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


def walk(dms, max_ticks):
    out = subprocess.run(["/tmp/w156_walk_harness", dms, str(max_ticks)],
                         capture_output=True, text=True, timeout=120)
    trans = []
    for m in re.finditer(r"STEP (\d+) (-?\d+) -> (-?\d+)", out.stdout):
        trans.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    end = re.search(r"END (\d+)", out.stdout)
    stall = re.search(r"STALL (\d+) \(still at step (-?\d+)\)", out.stdout)
    return trans, (int(end.group(1)) if end else None), stall


# ---- compile the harness -------------------------------------------------
with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "w156_walk_harness")
    r = subprocess.run([BIN, "-O1", "-std=c99", "-I",
                        os.path.join(REPO, "src"), "-o", exe,
                        os.path.join(HERE, "w156_counter_walk_harness.c"),
                        "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        print("  FAIL harness compile:", r.stderr[-800:])
        sys.exit(1)
    # expose for the caller's second run (the tempdir dies with the block;
    # copy to /tmp so both walks share one compile)
    subprocess.run(["cp", exe, "/tmp/w156_walk_harness"])

# ---- 1. HSPTL2: the 2.0 s counter ---------------------------------------
h2 = os.path.join(ANIM, "HSPTL2.DMS")
if not os.path.isfile(h2):
    print("  SKIP — no", h2)
    sys.exit(0)
trans, end, stall = walk(h2, 6000)
enter = [t for t in trans if t[1] == 7 and t[2] == 8]   # entering step 8
if not enter:
    check("1a. HSPTL2 reaches step 8 and advances past it (the walk does "
          "NOT stall)", False,
          "transitions=%s stall=%s" % (trans[-6:], stall))
else:
    t1 = enter[0][0]
    fire = [t for t in trans if t[1] == 8 and t[2] == 9]
    check("1a. HSPTL2 reaches step 8 and advances past it (the walk does "
          "NOT stall)", bool(fire),
          "entered 8 at tick %d, stall=%s, tail=%s" % (t1, stall, trans[-4:]))
    if fire:
        delta = fire[0][0] - t1
        check("1b. HSPTL2 8 -> 9 fires exactly 60 ticks after entering "
              "step 8 (the guard's Q12(2.0f) at 30 Hz)", delta == 60,
              "delta=%d (entered %d, fired %d)" % (delta, t1, fire[0][0]))
        check("1c. HSPTL2 reaches its natural END", end is not None,
              "no END line; tail=%s" % trans[-4:])

# ---- 2. UFO5: the 8.0 s counter + the flag pair -------------------------
u5 = os.path.join(ANIM, "UFO5.DMS")
if not os.path.isfile(u5):
    print("  SKIP — no", u5)
    sys.exit(1 if fails else 0)
trans, end, stall = walk(u5, 4000)
enter = [t for t in trans if t[1] == 9 and t[2] == 10]
check("2a. UFO5 reaches step 10", bool(enter), "trans=%s" % trans[-6:])
if enter:
    t1 = enter[0][0]
    fire11 = [t for t in trans if t[1] == 10 and t[2] == 11]
    fire12 = [t for t in trans if t[1] == 10 and t[2] == 12]
    check("2b. UFO5 10 -> 12 (the flag-TRUE branch) NEVER fires headless",
          not fire12, "fired=%s" % fire12)
    check("2c. UFO5 10 -> 11 fires ~241 ticks after entering step 10 "
          "(the 240-tick Q12(8.0f) hold + the strict > edge)",
          bool(fire11) and 240 <= fire11[0][0] - t1 <= 242,
          "delta=%s" % (fire11[0][0] - t1 if fire11 else None))
    check("2d. UFO5 reaches its natural END", end is not None,
          "tail=%s stall=%s" % (trans[-4:], stall))

print("w156_counter_walk_test.py: %d ok, %d FAIL"
      % (6 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
