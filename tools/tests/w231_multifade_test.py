#!/usr/bin/env python3
"""w231_multifade_test.py — W231: the double-fade steps fire ALL their rows.

THE BUG (the one-row law): sem_fade_at (src/sh1_dms.c:7222-7227) returns
the FIRST fade row at (fnGroup, step), and both walk fire paths — the (c)
entry fire (:12081-12106) and the (c2) post-wait fire (:12822-12839) —
fired exactly that ONE row. Two corpus steps carry TWO
Event_ScreenFadeCmd calls in one case body, so their SECOND row never
fired:

  (a) PARK fnGroup 2 (MapEvent_CutsceneCybilDeath) case 2 —
      map6_s04_2.c:2331-2335 (verbatim):
          case 2:
              Event_ScreenFadeCmd(ScreenFadeCmd_Auto, false, 0, Q12(0.0f), false);   // :2332 the fade-IN
              Event_ScreenFadeCmd(ScreenFadeCmd_Start, true, 2, Q12(0.0f), false);   // :2333 the letterbox ARM
              SysWork_StateStepIncrement(0);                                          // :2334
              break;
      The CybilDeath part never arms the letterbox: the border tab
      (sh1_cutscene_border_tab.h) has ONE row per DMS name — part-1
      case-0's arm (map6_s04_2.c:1971) — and no mid-clip re-arm exists.

  (b) AMUSE2B (func_800E3EF4) case 61 — map6_s04_2.c:3118-3121 (verbatim):
          case 61:
              Event_ScreenFadeCmd(ScreenFadeCmd_Start, true, 0, Q12(0.5f), false);   // :3119 fade-to-black
              Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false);  // :3120 the border RETRACT
              SysWork_StateStepIncrement(0);                                          // :3121 falls into case 62
      The letterbox stays Shown through cases 62-66 (~1.6 s) where the
      engine retracts it at 61 (the PoC's generic END retract fires only
      at the clip END, sh1_dms.c:11003-11011).

THE FIX: both fire paths iterate ALL fade rows at (fnGroup, step) with
cmd != ScreenFadeCmd_Wait, in row order (the loader preserves the JSON's
source order — verified), each fired once per entry; the semFadeAcc ==
0.0 marker gates the BATCH; the per-row timerGuardQ12 test rides each
row. The (d) completion poll KEEPS the first row (both double-fade steps
carry their own stepInc, which advances the step the same tick — the
poll never sees them).

THE GATE (the w217_skipgate harness pattern — the REAL src/sh1_dms.c
walk + the REAL border/fade machines on the loose .DMS, pumped per tick
exactly like sh1_main.c:708-709):
  A. AMUSE2B: the letterbox is Shown (21) at case 61's entry; the border
     retracts there (FadeOutStart 22 -> FadingOut 23 -> None 1 within
     the 1.0 s ladder, cutscene_border.c:161-171) — BASE: stays Shown
     until the clip END. BOTH step-61 rows fire, in source order.
  B. PARK: fn0 walks to its END, the E-SPLIT seam arms fnGroup 2
     (sh1_dms_esplit_arm, the eventParam-7 row), and the letterbox —
     None since fn0's END retract — ARMS at case 2 (FadeInStart 18 ->
     FadingIn 19 -> Shown family 20/21). BASE: never (stays None until
     fn2's own END). BOTH step-2 rows fire, in source order.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ANIM = os.path.join(REPO, "input", "anim")
CC = os.environ.get("CC", "cc")

# e_CutsceneBorderState (cutscene_border.h:5-17, verbatim)
B_NONE, B_FADEIN, B_FADINGIN, B_FORCESHOW = 1, 18, 19, 20
B_SHOWN, B_FADEOUT, B_FADINGOUT = 21, 22, 23

fails = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + detail) if (detail and not ok) else ""))
    if not ok:
        fails.append(label)


TICK_RE = re.compile(r"TICK (\d+) fn=(\d+) step=(-?\d+) border=(\d+)$")


def run_mode(exe, dms, mode, max_ticks):
    env = dict(os.environ, FOGPOC_CUTTRACE="1")
    r = subprocess.run([exe, os.path.join(ANIM, dms), mode,
                        str(max_ticks)],
                       capture_output=True, text=True, env=env,
                       timeout=900)
    ticks = []            # (tick, fn, step, border) in order
    armed = None          # (tick, fn)
    ended = None
    for line in r.stdout.splitlines():
        m = TICK_RE.match(line.strip())
        if m:
            ticks.append((int(m.group(1)), int(m.group(2)),
                          int(m.group(3)), int(m.group(4))))
            continue
        m = re.match(r"ARMED (\d+) fn=(\d+)$", line.strip())
        if m:
            armed = (int(m.group(1)), int(m.group(2)))
            continue
        m = re.match(r"END (\d+)$", line.strip())
        if m:
            ended = int(m.group(1))
    trace = [l for l in (r.stdout + r.stderr).splitlines()
             if "[cuttrace]" in l]
    return ticks, armed, ended, trace


def fires(trace, step):
    """the entry-form fire trace lines at `step`, in order"""
    return [l for l in trace
            if re.search(r"step %d: fade fire cmd=" % step, l)]


print("A — AMUSE2B case 61: the mid-clip border RETRACT "
      "(map6_s04_2.c:3118-3121):")
with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "h")
    r = subprocess.run([CC, "-O1", "-std=c99", "-I",
                        os.path.join(REPO, "src"), "-o", exe,
                        os.path.join(HERE, "w231_multifade_harness.c"),
                        "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        print("  FAIL harness compile:", r.stderr[-500:])
        sys.exit(1)
    if not os.path.isfile(os.path.join(ANIM, "AMUSE2B.DMS")):
        print("w231_multifade_test: SKIP (no AMUSE2B.DMS)")
        sys.exit(0)
    ticks, armed, ended, trace = run_mode(exe, "AMUSE2B.DMS",
                                          "amuse2b", 9000)

    at61 = [t for t in ticks if t[1] == 0 and t[2] == 61]
    check("A1 the walk reaches step 61 (the double-fade step)",
          bool(at61), "no fn0 step-61 tick in %d ticks" % len(ticks))
    check("A2 the walk reaches the clip's natural END", ended is not None,
          "ended=%s" % ended)
    if at61:
        t61 = at61[0][0]
        b61 = at61[0][3]
        check("A3 the letterbox is STILL Shown (21) at step 61's entry "
              "edge — the boot's ForceShow held through case 60",
              b61 == B_SHOWN, "border=%d at tick %d" % (b61, t61))
        # the case-61 body runs at t61 or the next call (the msg-live
        # law can end the entry tick at the advance): the retract's
        # FadeOutStart lands within 2 ticks of the entry edge
        win = [t for t in ticks if t61 <= t[0] <= t61 + 2]
        retract = [t for t in win if t[3] in (B_FADEOUT, B_FADINGOUT)]
        check("A4 the border RETRACTS at case 61 (FadeOutStart 22 -> "
              "FadingOut 23 — the second row's "
              "Event_ScreenFadeCmd(Start, false, 2, Q12(0.0f)))",
              bool(retract),
              "border at t61..t61+2: %s" % [t[3] for t in win])
        if retract:
            v = retract[0][0]
            tail = [t for t in ticks if v <= t[0] <= v + 40]
            done = [t for t in tail if t[3] == B_NONE]
            check("A5 the retract COMPLETES to None (1) within the 1.0 s "
                  "ladder — the letterbox is gone through the case-62-66 "
                  "window (BASE: stays Shown until the clip END)",
                  bool(done),
                  "border t%d..t%d+40: %s" % (v, v, [t[3] for t in tail]))
            if done:
                w = done[0][0]
                back = [t for t in ticks
                        if w < t[0] and t[3] == B_SHOWN and
                        (ended is None or t[0] < ended)]
                check("A6 no re-arm before the clip END (cases 62-66 "
                      "carry no border row)", not back,
                      "re-armed at %s" % [t[0] for t in back][:3])
    f61 = fires(trace, 61)
    want61 = [("cmd=0 out=1 type=0 tsQ12=2048"),   # :3119 the fade-to-black
              ("cmd=0 out=0 type=2 tsQ12=0")]      # :3120 the border retract
    check("A7 BOTH step-61 rows fire, in source order (BASE: only the "
          "first)", len(f61) == 2 and
          all(w in f61[i] for i, w in enumerate(want61)),
          "fires: %s" % f61)

    print("B — PARK fnGroup 2 case 2: the CybilDeath letterbox ARM "
          "(map6_s04_2.c:2331-2335, armed via the E-SPLIT seam):")
    if not os.path.isfile(os.path.join(ANIM, "PARK.DMS")):
        print("w231_multifade_test: SKIP (no PARK.DMS)")
        sys.exit(0)
    ticks, armed, ended, trace = run_mode(exe, "PARK.DMS", "park", 3000)

    check("B1 fn0 walks to its END (the E-SPLIT arm's precondition)",
          ended is not None, "ended=%s" % ended)
    check("B2 the E-SPLIT ARM fires (sh1_dms_esplit_arm, the eventParam-7 "
          "row -> fn group 2 = MapEvent_CutsceneCybilDeath)",
          armed is not None and armed[1] == 2, "armed=%s" % (armed,))
    fn2 = [t for t in ticks if t[1] == 2]
    at2 = [t for t in fn2 if t[2] == 2]
    check("B3 fn group 2 walks to case 2 (its double-fade step)",
          bool(at2), "fn2 ticks: %s" % [t[2] for t in fn2][:12])
    if at2 and armed:
        t2 = at2[0][0]
        b2 = at2[0][3]
        check("B4 the letterbox is None (1) before the arm — fn0's END "
              "generic retract settled (the engine's own gameplay window "
              "between the fn0 END and the CybilDeath map event)",
              b2 == B_NONE, "border=%d at tick %d" % (b2, t2))
        # the case-2 body runs at t2 or the next call (see A4)
        win = [t for t in ticks if t2 <= t[0] <= t2 + 2]
        arm = [t for t in win if t[3] in (B_FADEIN, B_FADINGIN)]
        check("B5 the letterbox ARMS at case 2 (FadeInStart 18 -> "
              "FadingIn 19 — the second row's "
              "Event_ScreenFadeCmd(Start, true, 2, Q12(0.0f)))",
              bool(arm),
              "border at t2..t2+2: %s" % [t[3] for t in win])
        if arm:
            v = arm[0][0]
            tail = [t for t in ticks if v <= t[0] <= v + 40]
            shown = [t for t in tail if t[3] in (B_FORCESHOW, B_SHOWN)]
            check("B6 the arm COMPLETES to the Shown family (20/21) "
                  "within the 1.0 s fade-in ladder — the CybilDeath "
                  "letterbox stands for the rest of the clip "
                  "(BASE: never arms)",
                  bool(shown),
                  "border t%d..t%d+40: %s" % (v, v, [t[3] for t in tail]))
    f2 = fires(trace, 2)
    want2 = [("cmd=2 out=0 type=0 tsQ12=0"),          # :2332 the fade-IN Auto
             ("cmd=0 out=1 type=2 tsQ12=0")]          # :2333 the letterbox ARM
    check("B7 BOTH fn2 case-2 rows fire, in source order (BASE: only the "
          "first)", len(f2) == 2 and
          all(w in f2[i] for i, w in enumerate(want2)),
          "fires: %s" % f2)

print()
if fails:
    print("w231_multifade_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w231_multifade_test: ALL PASS")
