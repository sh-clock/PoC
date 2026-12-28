#!/usr/bin/env python3
"""vibplay_test.py — W171: the direct Vibration_PlayStrength row.

THE LAW: LOCKER case 8 calls Vibration_PlayStrength(VibScriptIdx_Unk18,
96) (map1_s01.c:900) between the hero SetState(122) and the two
Sfx_WithFlagsPlay locker sounds (:901-902). The extractor's rumble
pattern matched only the Vibration_Rumble() WINDOW form, so the direct
play never reached the walk. This gate pins: the decomp census (exactly
two direct-play sites in src/maps; the LOCKER one inside func_800D87C0
case 8, the map1_s03 one outside every driver fn), the JSON row (the
only vibPlay row corpus-wide), the compiled table row, and the walk's
loaders + fire site.

Usage: python3 tools/tests/vibplay_test.py   (SH1_DECOMP overrides the
decomp path; the census section skips when the tree is absent)
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
rows = [(n, r) for n, e in sem["drivers"].items()
        for r in e.get("vibPlays") or []]
check("A: exactly one vibPlay row corpus-wide (LOCKER)",
      len(rows) == 1 and rows[0][0] == "LOCKER", str(rows)[:160])
if rows:
    r = rows[0][1]
    check("B: the row is LOCKER case 8, Unk18 (18) @ 96",
          r.get("step") == 8 and r.get("scriptIdx") == 18
          and r.get("strength") == 96 and r.get("fn") == "func_800D87C0"
          and "map1_s01.c:900" in r.get("cite", ""), str(r)[:160])

tab = open(os.path.join(REPO, "src/sh1_dms_dr_tab.h")).read()
m = re.search(r"k_semCVibPlays\[\] = \{(.*?)\};", tab, re.S)
body = m.group(1) if m else ""
vals = re.findall(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\}", body)
check("C: compiled table carries exactly { 8, 0, 18, 96 }",
      vals == [("8", "0", "18", "96")], str(vals))
check("D: LOCKER's driver row arms 1 vibPlay; the struct carries it",
      "k_semCVibPlays + 0, 1 }" in tab
      and "const Sh1SemCVibPlay *vibPlays; int nVibPlays;" in tab)

w = open(os.path.join(REPO, "src/sh1_dms.c")).read()
check("E: both loaders + the fire site are in the walk",
      'jarr(drv, "vibPlays")' in w and "d->vibPlays[i].scriptIdx" in w
      and "v->step != step" in w and "Vibration_PlayStrength(script" in w)

decomp = os.environ.get("SH1_DECOMP") or os.path.join(
    os.path.dirname(REPO), "silent-hill-decomp")
maps = os.path.join(decomp, "src", "maps")
if os.path.isdir(maps):
    hits = []
    for root, _dirs, files in os.walk(maps):
        _dirs.sort()
        for f in sorted(files):
            if not f.endswith(".c"):
                continue
            p = os.path.join(root, f)
            for i, ln in enumerate(open(p, errors="ignore"), 1):
                if "Vibration_PlayStrength" in ln:
                    hits.append((os.path.relpath(p, decomp), i))
    hits.sort()
    check("F: decomp census — exactly 2 direct-play sites in src/maps",
          hits == [("src/maps/map1_s01/map1_s01.c", 900),
                   ("src/maps/map1_s03/map1_s03.c", 2056)], str(hits))
else:
    print("[SKIP] F: decomp census (no %s)" % maps)

print()
if fails:
    print("VIBPLAY GATE: %d FAIL (%s)" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("VIBPLAY GATE: ALL PASS")
