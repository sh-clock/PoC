#!/usr/bin/env python3
"""npc_anim_tables_test.py — W137: a character's status picks the row the
engine's own table has there (Anim_InfoGet, anim.c:181-203).

  1. tools/chara_anim_infos.json is what the map overlays hold, and
     src/sh1_anm_npc_infos.h what the generator makes of it (SH1_DECOMP,
     SH1_VIN; the rows' order and links: npc_anim_link_gate_test.py);
  2. POOL1 and HP1F03 refuse none of Kaufmann's SetStates (ROOMS). With the
     5-row table 7 of 9 and 6 of 7 were refused (printed on stderr).

Usage: python3 tools/tests/npc_anim_tables_test.py [BIN]
Env: SH1_DECOMP, SH1_VIN, ROOMS (the room GLBs; default the repo's glbs_all).
Exit 0 PASS / 1 FAIL.
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
ROOMS = os.path.abspath(os.environ.get("ROOMS", os.path.join(REPO, "glbs_all")))
TOOLS = os.path.join(REPO, "tools")
fails = 0


def check(name, ok, note=""):
    global fails
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" — %s" % note) if note else ""))
    fails += not ok


if os.path.isdir(os.environ.get("SH1_VIN", "")) and os.path.isdir(os.environ.get("SH1_DECOMP", "")):
    r = subprocess.run([sys.executable, os.path.join(TOOLS, "restore_chara_anim_infos.py"), "--check"],
                       capture_output=True, text=True)
    check("the rows are the overlays'", r.returncode == 0, (r.stdout + r.stderr).strip()[-120:])
else:
    print("SKIP the overlays: SH1_DECOMP / SH1_VIN not set")
with tempfile.NamedTemporaryFile(suffix=".h") as t:
    subprocess.run([sys.executable, os.path.join(TOOLS, "gen_npc_anim_infos.py"), t.name], stdout=subprocess.DEVNULL)
    check("the header is the generator's",
          open(t.name).read() == open(os.path.join(REPO, "src", "sh1_anm_npc_infos.h")).read())

if os.path.isdir(ROOMS):
    for name, room, secs in (("POOL1", "ER0300", 70), ("HP1F03", "HP0202", 95)):
        r = subprocess.run([BIN, "--glb", os.path.join(ROOMS, room + ".glb"), "--cutscene", name,
                            "--audio-dump", os.devnull, "--audio-seconds", str(secs)],
                           capture_output=True, text=True, cwd=os.path.dirname(ROOMS))
        no = [l for l in r.stderr.split("\n") if "Kaufmann: driver SetState" in l and "refused" in l]
        yes = [l for l in r.stdout.split("\n") if "Kaufmann: driver SetState -> anim status" in l]
        check(name, yes and not no, "%d applied, %d refused" % (len(yes), len(no)))
else:
    print("SKIP the cutscenes: no room GLBs (ROOMS)")
print("FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
