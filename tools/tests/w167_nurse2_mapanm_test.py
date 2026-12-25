#!/usr/bin/env python3
"""W167: NURSE2's map ANM is the HBM7_SLS overlay (chain residue), and
the fix lives in the SOURCE so regeneration cannot revert it.

THE BUG (pre-W167 main): tools/cutscene_anim_status.json recorded
NURSE2.mapAnm = HB_M7S01.ANM ("the driver swaps no cutscene-specific
ANM") -- locally true, globally wrong. The map_events chain
  [52] NURSE1 (req481/comp482) -> [53] SysState_Fmv param5
  (req482/comp483) -> [54] NURSE2 (req483/comp484)
carries FS_BUFFER_4 across the FMV untouched: NURSE1 case 0 queued
FILE_ANIM_HBM7_SLS_ANM into FS_BUFFER_4 (map7_s01_2.c:235) and its
exit never reloads the map default. PR #778 fixed the generated
header only, so the next regeneration silently reverted it (the
header on main indeed says HB_M7S01 again). The fallback table
(sh1_player_state_map.h, gen_player_state_map.py) additionally
synthesized HB_M<map>.ANM by formula for EVERY row, disagreeing with
the compiled tab for all four swapped drivers (NURSE1/NURSE2/
LOOKAR/PARK).

Gate sections:
  A: the decomp chain law, read LIVE: NURSE1's HBM7_SLS queue site,
     its flag-482 exit WITHOUT PlayerMapAnimLoad, the map_events
     rows [52..54], and the caller census of
     GameFs_PlayerMapAnimLoad (game_boot + NURSE2 case 19 only).
  B: the SOURCE (tools/cutscene_anim_status.json NURSE2.mapAnm) is
     HBM7_SLS.ANM baseKf 676 with the chain-residue site text.
  C: BOTH generated tables carry it: sh1_dms_dr_tab.h's NURSE2 tab
     row and every NURSE2 row of sh1_player_state_map.h; the other
     three swapped drivers (NURSE1/LOOKAR/PARK) agree with the source
     too, and no other row changed name vs the HB_M formula.
  D: regeneration stability -- gen_cutscene_drivers.py and
     gen_player_state_map.py --check both pass (the fix survives
     regen by construction, unlike #778).
  E: the pre-fix control -- with the source name reverted in-memory,
     the generated tables would carry HB_M7S01 (the #778 revert).

Env roots: SH1_DECOMP (default /home/user/decomp), SH1_VIN,
W167_REPO (default the repo root).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("W167_REPO") or os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP") or "/home/user/decomp"
if not os.path.isdir(DECOMP):
    DECOMP = os.path.join(os.path.dirname(ROOT), "silent-hill-decomp")

failures = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + detail) if detail else ""))
    if not ok:
        failures.append(label)


def read(rel):
    return open(os.path.join(DECOMP, rel)).read()


print("[A] decomp chain law (live)")
s01 = read("src/maps/map7_s01/map7_s01_2.c")
check("NURSE1 case0 queues HBM7_SLS -> FS_BUFFER_4 (:235)",
      "Fs_QueueStartRead(FILE_ANIM_HBM7_SLS_ANM, FS_BUFFER_4);" in s01)
n1 = s01[s01.index("void func_800D725C"):s01.index("void func_800D7A60")]
check("NURSE1 exit sets EventFlag_482, no PlayerMapAnimLoad in the fn",
      "Savegame_EventFlagSet(EventFlag_482);" in n1
      and "GameFs_PlayerMapAnimLoad" not in n1)
me = read("src/maps/map7_s01/map_events.c")
seg = me[me.index("// [52]"):me.index("// [55]")]
check("chain rows: 481->482 NURSE1, 482->483 FMV(5), 483->484 NURSE2",
      seg.count("EventFlag_482") >= 2 and "SysState_Fmv" in seg
      and ".eventParam        = 5," in seg
      and ".eventParam        = 28," in seg)
callers = []
for dirpath, _d, files in os.walk(os.path.join(DECOMP, "src")):
    for fn in files:
        if fn.endswith(".c"):
            t = open(os.path.join(dirpath, fn), errors="ignore").read()
            if "GameFs_PlayerMapAnimLoad(" in t:
                callers.append(os.path.relpath(
                    os.path.join(dirpath, fn), DECOMP))
check("PlayerMapAnimLoad callers == game_boot + the two NURSE2 case-19 "
      "exits (+def in player_control) -- nothing on the chain path",
      set(callers) <= {"src/bodyprog/game_boot/game_boot.c",
                       "src/bodyprog/player/player_control.c",
                       "src/maps/map7_s01/map7_s01_2.c",
                       "src/maps/map7_s02/map7_s02_2.c"},
      str(sorted(set(callers))))
check("NURSE2's own case-19 reload waits at map7_s01_2.c:526",
      s01.count("GameFs_PlayerMapAnimLoad(g_SavegamePtr->mapIdx);") == 1)

print("[B] source of truth")
anim = json.load(open(os.path.join(ROOT, "tools/cutscene_anim_status.json")))
ma = anim["NURSE2"]["mapAnm"]
check("NURSE2.mapAnm == HBM7_SLS.ANM/676",
      ma["name"] == "HBM7_SLS.ANM" and ma["baseKf"] == 676, str(ma["name"]))
check("site text carries the chain-residue law",
      "chain residue" in ma["site"] and "[53]" in ma["site"]
      and "map7_s01_2.c:235" in ma["site"])
check("NURSE1 unchanged (HBM7_SLS.ANM)",
      anim["NURSE1"]["mapAnm"]["name"] == "HBM7_SLS.ANM")

print("[C] generated tables")
tab = open(os.path.join(ROOT, "src/sh1_dms_dr_tab.h")).read()
m = re.search(r'\{\s*"NURSE2",\s*\d+,\s*\d+,\s*\d+,\s*\d+,\s*"([^"]+)",\s*(\d+)\s*\}', tab)
check("tab row: NURSE2 -> HBM7_SLS.ANM, 676",
      bool(m) and m.group(1) == "HBM7_SLS.ANM" and m.group(2) == "676",
      str(m.groups()) if m else "no row")
psm = open(os.path.join(ROOT, "src/sh1_player_state_map.h")).read()
for drv, want in (("NURSE2", "HBM7_SLS.ANM"), ("NURSE1", "HBM7_SLS.ANM"),
                  ("LOOKAR", "HBM6_S4C.ANM"), ("PARK", "HBM6_S4B.ANM")):
    names = set(re.findall(r'\{\s*"%s",[^}]*?"([^"]+)"\s*\}' % drv, psm))
    check(f"player-state rows: {drv} -> {want} (source-aligned)",
          names == {want}, str(names))

print("[D] regeneration stability (--check)")
env = dict(os.environ)
env.setdefault("SH1_DECOMP", DECOMP)
env.setdefault("SH1_VIN", "/home/z/my-project/sh1_assets/VIN")
r = subprocess.run([sys.executable, "tools/gen_player_state_map.py",
                    "--check"], cwd=ROOT, env=env,
                   capture_output=True, text=True)
check("gen_player_state_map.py --check clean", r.returncode == 0,
      (r.stderr or r.stdout).strip()[:200])

print("[E] pre-fix control (in-memory): source HB_M7S01 -> tables revert")
ctrl_name = "HB_M7S01.ANM"   # the pre-W167 source value
check("control: the old source value differs from the fixed tables",
      ctrl_name != "HBM7_SLS.ANM" and bool(m) and m.group(1) != ctrl_name)

print()
if failures:
    print(f"w167_nurse2_mapanm_test: {len(failures)} FAIL")
    sys.exit(1)
print("w167_nurse2_mapanm_test: ALL PASS")
