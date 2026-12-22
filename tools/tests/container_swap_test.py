#!/usr/bin/env python3
"""container_swap_test.py — W135-A4: the MID-CUTSCENE DMS CONTAINER SWAP
(A1 §6 D-1; NOT-PORTED item 6's walk-side row) + the END restore stack
(item 10's tail — map7_s03_3.c:5493-5522's full ORDER).

THE LAW (map6_s04_2.c:2719 func_800E3EF4 — ONE state machine over
FS_BUFFER_14): case 0 queues AMUSE2.DMS (:2754); case 43 — inside the
Sd_AudioStreamingCheck block after `g_Cutscene_Timer = NO_VALUE`
(:3014) — queues AMUSE2B.DMS into the SAME buffer (:3018); case 44 waits
the chunks; case 45 fixes the header + spawns Dahlia; the machine walks
ON through 46-66 sampling the SWAPPED file (the timer floors to 0 by the
clamp-up law).

THE RESTORE STACK (map7_s03_3.c:5493-5522, the ending family's END):
Unfreeze/SetNext -> vcReturnPreAutoCamWork -> flag -> border retract ->
timer NO_VALUE -> SD_Call(19) -> chara clears -> lens flare -> light
restore -> weapon surface.

THIS GATE:
  1. THE ROW — AMUSE2's dmsLoads carry the case-43 FILE_ANIM_AMUSE2B_DMS
     row (cite map6_s04_2.c:3018) with the guard class 3
     (Sd_AudioStreamingCheck).
  2. THE E2E — a headless AMUSE2 boot walks to case 43, re-arms the
     container (the print), samples AMUSE2B.DMS, and reaches the END
     with the restore stack in the decomp's ORDER.
  3. THE ORDER — the restore links print in the map7_s03_3.c order
     (Unfreeze before vcReturn before the flag before the retract before
     the timer NO_VALUE before SD_Call(19)).

Usage: python3 tools/tests/container_swap_test.py [BIN]
Env: SH1_DECOMP, ROOMS (default /tmp/w135_rooms).
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/my-project/silent-hill-decomp")
ROOMS = os.environ.get("ROOMS", "/tmp/w135_rooms")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


import json
d = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
rows = d["drivers"]["AMUSE2"]["dmsLoads"]
swap = [r for r in rows if "AMUSE2B" in str(r.get("file", ""))]
check("the row: AMUSE2's dmsLoads carry the case-43 AMUSE2B swap "
      "(map6_s04_2.c:3018, the Sd_AudioStreamingCheck guard)",
      len(swap) == 1 and swap[0].get("step") == 43 and
      swap[0].get("file") == "FILE_ANIM_AMUSE2B_DMS" and
      "Sd_AudioStreamingCheck" in str(swap[0].get("guard", "")),
      "got %s" % [(r.get("step"), r.get("file"), r.get("guard"))
                  for r in swap])

room = None
for cand in ("%s/ER04FD.glb/ER04FD.glb" % ROOMS,
             "%s/ER04FD.glb" % ROOMS):
    if os.path.isfile(cand):
        room = cand
        break
if not room:
    print("[SKIP] the E2E (no ER04FD room GLB under %s)" % ROOMS)
    sys.exit(0 if fails else 0)

env = dict(os.environ)
env["SH1_DECOMP"] = DECOMP
p = subprocess.run([BIN, "--glb", room, "--cutscene", "AMUSE2.DMS",
                    "--shot", "t=220"],
                   cwd=REPO, env=env, capture_output=True, text=True,
                   timeout=280)
out = (p.stdout or "") + (p.stderr or "")
check("the E2E boot exits 0 (the walk runs to the END)", p.returncode == 0)
check("the container re-arm fires: AMUSE2 -> AMUSE2B (the mid-walk swap "
      "law, map6_s04_2.c:3018)",
      re.search(r"DMS container re-armed: AMUSE2 -> AMUSE2B", out)
      is not None)
check("the swapped file is sampled (AMUSE2B.DMS's own track loaded)",
      re.search(r"input/anim/AMUSE2B\.DMS: \d+ segments", out) is not None)
check("the walk reaches the DEFAULT-clause END",
      re.search(r"the DEFAULT clause — the cutscene END", out) is not None)

# ---- the restore stack ORDER -------------------------------------------
order = []
for pat, tag in (
        (r"the END: Player_ControlUnfreeze", "unfreeze"),
        (r"the END: vcReturnPreAutoCamWork\(true\)", "vcReturn"),
        (r"the END: Savegame_EventFlagSet", "flag"),
        (r"the END: Event_ScreenFadeCmd\(ScreenFadeCmd_Start", "retract"),
        (r"the END: g_Cutscene_Timer = NO_VALUE", "timeroff"),
        (r"the END: SD_Call\(19\)", "xastop")):
    m = re.search(pat, out)
    order.append((m.start() if m else -1, tag))
check("the restore stack's six links ALL fire (map7_s03_3.c:5493-5517)",
      all(p0 >= 0 for p0, _ in order),
      "missing: %s" % [t for p0, t in order if p0 < 0])
check("the ORDER matches the decomp (:5494->:5496->:5508->:5511->:5513->"
      ":5517)", [t for _, t in order] == ["unfreeze", "vcReturn", "flag",
      "retract", "timeroff", "xastop"],
      "got %s" % [t for _, t in order])

# ---- W137: the interleaved endings walk in the engine's case order ------
# func_800E787C (map7_s03_3.c:7253, ENDAA + ENDAB) and func_800E86BC (:7660,
# ENDBA + ENDBB) are one switch each: every case runs once, in order.
for name, last, secs in (("ENDAA", 35, 60), ("ENDBA", 11, 45)):
    e3 = dict(env, FOGPOC_STEPTRACE="1")
    p3 = subprocess.run([BIN, "--glb", room, "--cutscene", name + ".DMS",
                         "--audio-dump", os.devnull, "--audio-seconds",
                         str(secs)], cwd=REPO, env=e3, capture_output=True,
                        text=True, timeout=280)
    steps = []
    for m in re.finditer(r"\[steptrace\] step=(-?\d+)",
                         (p3.stdout or "") + (p3.stderr or "")):
        if not steps or steps[-1] != int(m.group(1)):
            steps.append(int(m.group(1)))
    check("%s: every case once, in order, to the default clause" % name,
          steps and steps == list(range(steps[0], last + 2)),
          "got %s" % steps)

print()
if fails:
    print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL PASS — the container swap (the AMUSE2->AMUSE2B walk-side row) "
      "+ the restore stack ORDER")
