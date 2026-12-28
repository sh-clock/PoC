#!/usr/bin/env python3
"""player_setstate_step_test.py — W137: Harry's animation follows the steps.

THE LAW: a driver's CharaAnimCmd_SetState on the player runs once, at its
step (Player_AnimStateSet, src/maps/common/characters/player.c:597-629), and
the overlay's sharedFunc_800CDAA8_0_s02 writes the status on the same tick.
The port took it from a timer table instead: CHRC's SetState 113 (step 5)
fired after 3 ticks and AnimReset (step 8) and SetState 111 (step 23) never.

  1. the checked-in table is what the generator derives from the decomp and
     the overlays (SH1_DECOMP, SH1_VIN);
  2. the statuses of five cutscenes, step by step, as the original code writes
     them (measured: the disc's own machine code, sh-clock/harnesses
     cutscene-emulator) (ROOMS).

Usage: python3 tools/tests/player_setstate_step_test.py [BIN]
Env: SH1_DECOMP, SH1_VIN, ROOMS (the room GLBs; default the repo's glbs_all).
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
ROOMS = os.path.abspath(os.environ.get("ROOMS", os.path.join(REPO, "glbs_all")))
# (step, status) as the original writes them, -1 = the END. MAP2_S01
# func_800CED88, MAP1_S01 func_800D87C0, MAP4_S01 func_800D4410, MAP7_S01
# func_800DAE00, MAP6_S04 func_800E558C, MAP5_S02
# MapEvent_KaufmannBarFightCutscene (its step 14 waits for the end of 107),
# MAP6_S04 func_800E3244 (state 161 goes on to 189, status 139, by itself)
WANT = {
    "CHRC": ("ER0000", 90, [(0, 52), (0, 83), (5, 80), (8, 52), (9, 52), (23, 78), (-1, 52)]),
    "LOCKER": ("SCFE00", 15, [(0, 52), (4, 104), (8, 107), (-1, 52)]),
    "SQSU": ("ER0001", 50, [(0, 52), (0, 95), (6, 102), (-1, 53)]),
    "DRIVR": ("ERFEFC", 10, [(0, 52), (0, 106), (-1, 53)]),
    "LOOKAR": ("APUFFFF", 12, [(0, 52), (1, 4), (3, 140), (-1, 52)]),
    "POOL1": ("ER0300", 80, [(0, 52), (0, 102), (4, 98), (9, 110), (12, 105), (14, 107), (15, 108),
                             (21, 101), (32, 96), (35, 101), (-1, 53)]),
    "AMUSE1": ("APU0002", 115, [(0, 52), (1, 134), (4, 137), (6, 123), (10, 129), (12, 120), (14, 125),
                                (17, 139), (-1, 52)]),
}
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


if os.path.isdir(os.environ.get("SH1_VIN", "")) and os.path.isdir(os.environ.get("SH1_DECOMP", "")):
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "gen_player_state_map.py"), "--check"],
                       capture_output=True, text=True)
    check("the table is the generator's", r.returncode == 0, (r.stdout + r.stderr).strip()[-120:])
else:
    print("SKIP the generator: SH1_DECOMP / SH1_VIN not set")

if os.path.isdir(ROOMS):
    for name, (room, secs, want) in WANT.items():
        r = subprocess.run([BIN, "--glb", os.path.join(ROOMS, room + ".glb"), "--cutscene", name,
                            "--audio-dump", os.devnull, "--audio-seconds", str(secs)],
                           capture_output=True, text=True, env=dict(os.environ, FOGPOC_CUTTRACE="1"),
                           cwd=os.path.dirname(ROOMS))       # glbs_chara: the animation data
        got = []
        for m in re.finditer(r"\[cuttrace\] step (-?\d+): the player's status (\d+)", r.stdout):
            row = (int(m[1]), int(m[2]))
            if not got or got[-1] != row:     # an AnimReset repeats every tick
                got.append(row)
        check(name, got == want, "%s" % got)
else:
    print("SKIP the cutscenes: no room GLBs (ROOMS)")

print("PASS" if not fails else "FAIL: %s" % ", ".join(fails))
sys.exit(1 if fails else 0)
