#!/usr/bin/env python3
"""w183_esplit_walk_test.py — THE E-SPLIT SURFACE's closure gate (W183).

THE DEFECT (the W182 sweep): "the follow-up map-event fns never walk
(AQRM fn1's msgs 95/97/98/99, PARK fns 1-3: the walk ends at fn0's
default clause — the engine arms the next event via map_events.c's
TouchObbFacing/Button + requiredFlag chains; the port has no surface
for it)."

THE SURFACE (decomp-grounded): the event-flag state (g_sh1xEventFlags,
savegame.h:148-191's bit law) + the compiled flagWrites/eventArms rows
(driver_semantics.json's fnGroups[].events[]/flagWrites[] -> the
Sh1SemCFlagWrite/Sh1SemCEventArm families) + the scanner fire (the
Event_Update port's EventCallback rows -> sh1_dms_esplit_arm) + the
re-arm (the sequential hand-off law + the arm-time transitionFlags
completeFlag write, game_sys_states.c:805-813).

THE CHAINS (measured):
  A  AQRM@ER0401 (the subject seam at mapPoint 4, map_points.h [4]:
     X=177.5 Z=23.6, heading 90 — the TouchObbFacing shape verified):
     fn0 END (flag 305 written) -> the row [17] fire -> the arm ->
     fn group 1 walks (timer 96->259) with msgs 95/97/98/99 -> the END.
  B  PARK@APU0002 (the pure-Tick cascade): fn0 END (441) -> row [5]
     Fmv movie 8 (flag 442) -> the arm -> fn group 1 walks -> the END
     (flags 443 AND 467 — map6_s04_2.c:2109/:2115). The row [7] (the
     fn3 chain) skips by its OWN completeFlag gate (467 set at fn1's
     END — the engine's own table law, events_main.c:85-93).

Exit 0 PASS / 1 FAIL. Env: SH1_DECOMP, GLBS (default /tmp/w183_e1).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GLBS = os.environ.get("GLBS", "/tmp/w183_e1")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/repos/shdecomp")

fails = []


def check(name, cond, why=""):
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — %s" % why) if why else ""))
    if not cond:
        fails.append(name)


def boot(room, dms, secs, subject=None):
    env = dict(os.environ)
    env["SH1_DECOMP"] = DECOMP
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_EVENT_BUTTON"] = "1"
    if subject:
        env["FOGPOC_EVENT_SUBJECT"] = subject
    p = os.path.join(GLBS, room + ".glb")
    if not os.path.isfile(p):
        return None, ""
    b = subprocess.run([BIN, "--glb", p, "--cutscene", dms,
                        "--shot", "t=%d" % secs],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=400)
    return b.returncode, (b.stdout or "") + (b.stderr or "")


print("A — AQRM@ER0401's E-SPLIT chain (the subject at mapPoint 4):")
rc, out = boot("ER0401", "AQRM", 200, "177.5,23.6,90")
rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([\d.]+) "
                  r"msgIdx=(-?\d+) audioIdx=(-?\d+)", out)
fn1 = [r for r in rows if r[1] == "1"]
check("A1 the E-SPLIT ARM fires (fn group 1)",
      "the E-SPLIT ARM: the map event fired -> fn group 1" in out)
check("A2 fn group 1 WALKS (rows > 100)", len(fn1) > 100,
      "got %d" % len(fn1))
msgs1 = {r[3] for r in fn1}
check("A3 the follow-up msgs 95/97/98/99 fire",
      {("95", "97", "98", "99")} <= msgs1 or
      {"95", "97", "98", "99"} <= set(msgs1),
      "got %s" % sorted(msgs1))
tmax = max(float(r[2]) for r in fn1) if fn1 else -1
check("A4 the continuation timeline (timer reaches >= 250 — the "
      "engine's own 96->260 window)", tmax >= 250.0, "max %.2f" % tmax)
check("A5 the END edge (fn1's own default clause: the unfreeze + the "
      "END flag 306 — the row [18] LoadOverlay gate's own source)",
      "the END: Player_ControlUnfreeze" in out and
      "the END: Savegame_EventFlagSet(EventFlag_306)" in out)

print("B — PARK@APU0002's Tick cascade:")
rc, out = boot("APU0002", "PARK", 300)
check("B1 fn0's END writes flag 441",
      "the END: Savegame_EventFlagSet(EventFlag_441)" in out)
check("B2 the Fmv row fires (movie 8, flag 442)",
      "Fmv movie 8" in out and
      "EventFlag_442 WRITTEN" in out)
check("B3 the E-SPLIT ARM fires (fn group 1)",
      "the E-SPLIT ARM: the map event fired -> fn group 1" in out)
rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([\d.]+) "
                  r"msgIdx=(-?\d+) audioIdx=(-?\d+)", out)
fn1p = [r for r in rows if r[1] == "1"]
check("B4 fn group 1 WALKS (rows > 50)", len(fn1p) > 50,
      "got %d" % len(fn1p))
check("B5 fn1's END writes BOTH 443 and 467 (map6_s04_2.c:2109/:2115)",
      "the END: Savegame_EventFlagSet(EventFlag_443)" in out and
      "the END: Savegame_EventFlagSet(EventFlag_467)" in out)

print("=" * 72)
if fails:
    print("w183_esplit_walk_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w183_esplit_walk_test: ALL PASS")
