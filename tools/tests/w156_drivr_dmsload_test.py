#!/usr/bin/env python3
"""w156_drivr_dmsload_test.py — W156-A: the DRIVR dmsLoads row.

The extractor's Fs_QueueStartRead pattern required a bare-word buffer
argument, so DRIVR's `(void*)FS_BUFFER_11` cast form
(`Fs_QueueStartRead(FILE_ANIM_DRIVR_DMS, (void*)FS_BUFFER_11)`,
map7_s01_2.c:1676 func_800DAE00 case 0; the map7_s02 twin :2762
func_800E0CB4 case 0) dropped on the floor: the JSON carried no DRIVR
dmsLoads rows and the compiled k_semCDmsLoads no `{ 0, 0, "DRIVR", 0, 11 }`
row — the walk's container never re-arms to the DRIVR DMS and the whole
cutscene's Dms_CharacterTransformGet/Dms_CameraTargetsGet reads sample
the stale container.  NURSE2/KITCHEN1's cast-free reads
(map7_s01_2.c:412 / map7_s02_2.c:1461) always extracted.

Gates (all four must hold):
  1. driver_semantics.json: DRIVR.dmsLoads carries BOTH twin rows
     (MAP7_S01 func_800DAE00 step 0 + MAP7_S02 func_800E0CB4 step 0),
     each FILE_ANIM_DRIVR_DMS -> FS_BUFFER_11.
  2. src/sh1_dms_dr_tab.h: k_semCDmsLoads carries the compiled
     `{ 0, 0, "DRIVR", 0, 11 }` row (the twin dedupe).
  3. src/sh1_dms_dr_tab.h: the DRIVR k_semCDrivers entry's dmsLoads
     count is 1.
  4. gen_driver_semantics.py's dmsLoad pattern accepts the cast form.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
rows = (sem["drivers"].get("DRIVR") or {}).get("dmsLoads") or []

s01 = [r for r in rows if r.get("overlay") == "MAP7_S01"]
s02 = [r for r in rows if r.get("overlay") == "MAP7_S02"]
check("1a. the JSON carries the MAP7_S01 twin row",
      any(r.get("file") == "FILE_ANIM_DRIVR_DMS" and r.get("buffer") == "FS_BUFFER_11"
          and r.get("step") == 0 and r.get("fn") == "func_800DAE00"
          and "map7_s01/map7_s01_2.c:1676" in (r.get("cite") or "") for r in s01),
      "rows=%s" % json.dumps(rows))
check("1b. the JSON carries the MAP7_S02 twin row",
      any(r.get("file") == "FILE_ANIM_DRIVR_DMS" and r.get("buffer") == "FS_BUFFER_11"
          and r.get("step") == 0 and r.get("fn") == "func_800E0CB4"
          and "map7_s02/map7_s02_2.c:2762" in (r.get("cite") or "") for r in s02),
      "rows=%s" % json.dumps(rows))

tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
check("2. the compiled k_semCDmsLoads carries the DRIVR row",
      re.search(r'\{\s*0,\s*0,\s*"DRIVR",\s*0,\s*11\s*\}', tab) is not None)

# slice to the k_semCDrivers array — k_dmsTabAnims also carries a
# `{ "DRIVR", ... }` row (the per-DMS anim pairing) and re.search on the
# whole file would bind to it
marr = re.search(r'k_semCDrivers\[\]\s*=\s*\{', tab)
drv = None
if marr:
    mdrv = re.search(r'\{\s*"DRIVR",([^}]*)\},', tab[marr.end():])
    if mdrv:
        drv = mdrv
ok3 = False
if drv:
    f = drv.group(1).split(",")
    # the dmsLoads (ptr,count) pair is fields 48/49 (0-based) of the merged
    # entry (the W155 animFlags/sfxPos fields shifted the layout; W181's
    # songChange pair shifted it again; W187's animTimers pair — KITCHEN1's
    # own anim clock — shifted it once more)
    # body: disp, msgs, states, spawns, spawns2, waits, sfx, timers,
    # animTimers, fades,
    # inc, stepreset, cross, songChange, rumbles, jumps, agates, dmsreads,
    # clears, awaits, timerc6s, timersets, dmsloads, machines, dmsindex,
    # skipgates, cams, bonecams, camshifts
    ptr, cnt = f[48].strip(), f[49].strip()
    ok3 = "k_semCDmsLoads" in ptr and cnt == "1"
    check("3. the DRIVR k_semCDrivers entry's dmsLoads count is 1",
          ok3, "ptr=%s cnt=%s" % (ptr, cnt))
else:
    check("3. the DRIVR k_semCDrivers entry's dmsLoads count is 1", False,
          "no DRIVR entry in k_semCDrivers")

gen = open(os.path.join(REPO, "tools", "gen_driver_semantics.py")).read()
check("4. the dmsLoad pattern accepts the (void*) cast form",
      "(?:\\(void\\*\\)\\s*)?" in gen)

print("w156_drivr_dmsload_test.py: %d ok, %d FAIL" % (4 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
