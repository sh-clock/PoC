#!/usr/bin/env python3
"""w233_aqrm_machine2_test.py — THE AQRM MACHINE-2 WALK's closure gate.

THE DEFECT (the W226 census): AQRM's default walk covers fn group 0 only
(func_800D2F74 — 3 of the 7 engine voiceline ids); the SECOND machine
(func_800D3420, eventParam 5 — msgs 95/97/98/99, the 4 ids
4248/4193/4335/4246 = g_Cutscene_MapMsgAudioCmds2) never walks: its engine
arm is the map-event row [17] (map_events.c:153-162 — TouchObbFacing +
Button at mapPointIdx 4, completeFlag EventFlag_306), which fires on the
scanner walk ONLY with a subject standing at the point + the action click.

THE SURFACE (W183-E1b, already on main): sh1_dms_esplit_arm — the row fire
re-arms the walk at eventParam's fn group (sh1_worldobj.c:559 ->
sh1_dms.c:12006). THE SEAMS: FOGPOC_EVENT_SUBJECT="X,Z,headingDeg" +
FOGPOC_EVENT_BUTTON=1 (sh1_worldobj.c:594-633) — chain A of
tools/tests/w183_esplit_walk_test.py boots the REAL surface with the
ER0401 room GLB (the subject at mapPoint 4: 177.5, 23.6, heading 90).

W233 adds THE FN-GROUP BOOT KNOB — FOGPOC_CUTFNGROUP=<n> (the census's
--input boot carries no map data for MAP4_S01, so the scanner can never
fire there): the boot arms the event-dispatched fn group directly, the
sh1_dms_esplit_arm re-arm law's own template. This gate walks BOTH:

  A  the REAL surface (skipped when the room GLB is not staged — the
     /tmp staging was recycled in this checkout; w183_esplit_walk_test
     covers it when present).
  B  the knob path (the census form — REQUIRED): --cutscene AQRM
     --input input + FOGPOC_CUTFNGROUP=1.

GATES (both chains): fn group 1 walks; the follow-up msgs 95/97/98/99
fire; the machine-2 XA ids 4248/4193/4335/4246 fire; the walk visits the
machine's own tail (step 29 — the census MISSING_TAIL closure) and ENDs.

Exit 0 PASS / 1 FAIL (a skipped chain A is not a failure). """
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GLBS = os.environ.get("GLBS", "/tmp/w183_e1")

fails = []
skips = []


def check(name, cond, why=""):
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — %s" % why) if why else ""))
    if not cond:
        fails.append(name)


def run(env_extra, args, secs):
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_VERBOSE"] = "1"
    env.update(env_extra)
    p = subprocess.run([BIN] + args + ["--shot", "t=%d" % secs],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=400)
    return (p.stdout or "") + (p.stderr or "")


def machine2_gates(tag, out):
    rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(-?\d+) "
                      r"timer=(-?[0-9.]+) msgIdx=(-?\d+) audioIdx=(-?\d+)",
                      out)
    fn1 = [r for r in rows if r[1] == "1"]
    check("%s1 fn group 1 WALKS (rows > 20)" % tag, len(fn1) > 20,
          "got %d" % len(fn1))
    msgs1 = {r[3] for r in fn1}
    check("%s2 the follow-up msgs 95/97/98/99 fire" % tag,
          {"95", "97", "98", "99"} <= msgs1, "got %s" % sorted(msgs1))
    xa = re.findall(r"\[audio\] dialogue XA fires: sfxId (\d+)", out)
    xa += re.findall(r"\[audio\] dialogue XA sfxId (\d+): no payload "
                     r"staged", out)
    want = {"4248", "4193", "4335", "4246"}
    check("%s3 the machine-2 XA ids fire (g_Cutscene_MapMsgAudioCmds2)"
          % tag, want <= set(xa), "fired %s" % sorted(set(xa)))
    steps1 = {int(r[0]) for r in fn1}
    check("%s4 the machine's tail closes (step 29 visited — the census "
          "MISSING_TAIL)" % tag, 29 in steps1,
          "max step %s" % (max(steps1) if steps1 else None))
    check("%s5 the walk ENDs" % tag, "the cutscene END" in out)


print("A — the REAL E-SPLIT surface (the staged subject at mapPoint 4):")
glb = os.path.join(GLBS, "ER0401.glb")
if os.path.isfile(glb):
    out = run({"FOGPOC_EVENT_BUTTON": "1",
               "FOGPOC_EVENT_SUBJECT": "177.5,23.6,90"},
              ["--glb", glb, "--cutscene", "AQRM"], 200)
    check("A0 the E-SPLIT ARM fires (the map event row [17])",
          "the E-SPLIT ARM: the map event fired -> fn group 1" in out)
    machine2_gates("A", out)
else:
    skips.append("A (no %s — the recycled /tmp staging; covered by "
                 "w183_esplit_walk_test.py when staged)" % glb)
    print("  SKIP A — no %s" % glb)

print("B — the FN-GROUP BOOT KNOB (the census's no-map-data form):")
out = run({"FOGPOC_CUTFNGROUP": "1"},
          ["--cutscene", "AQRM", "--input", "input"], 200)
check("B0 the knob arms (the boot-knob banner)",
      "the FN-GROUP BOOT KNOB armed: FOGPOC_CUTFNGROUP=1" in out)
machine2_gates("B", out)

print("=" * 72)
for s in skips:
    print("skipped: %s" % s)
if fails:
    print("w233_aqrm_machine2_test: %d FAIL" % len(fails))
    sys.exit(1)
print("w233_aqrm_machine2_test: ALL PASS")
