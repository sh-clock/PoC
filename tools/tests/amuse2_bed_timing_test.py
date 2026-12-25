#!/usr/bin/env python3
"""Gate: AMUSE2 bed timing matches map6_s04_2.c case clamps (199/229/357/365, Flauros 118).

Decomp truth (silent-hill-decomp/src/maps/map6_s04/map6_s04_2.c):
  case 21 (:2884-2886): timer clamp Q12(199.0f) -> case 22 (:2894) plays Sfx_Unk1635
  case 24 (:2902-2904): timer clamp Q12(229.0f) -> case 25 (:2911) plays Sfx_Unk1636
  case 30 (:2940-2942): timer clamp Q12(357.0f) -> case 31 (:2945-2947) stops 1636/1635, plays 1634
  case 32 (:2950-2952): timer clamp Q12(365.0f) -> case 34 wait 0.2s -> case 35 (:2970) plays 1633
  func_800DFBB0 (:857-859): if (*timer > Q12(118.0f)) plays Sfx_Unk1637
"""
import json
import os
import re
import sys

ROOT = os.environ.get("AMUSE2_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
DECOMP = os.environ.get("SH1_DECOMP", "/home/user/work/silent-hill-decomp")

fails = []

def check(name, cond, detail=""):
    if cond:
        print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))
        fails.append(name)

map_c = os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c")
if os.path.isfile(map_c):
    lines = open(map_c, encoding="utf-8", errors="replace").read().splitlines()
    def clamp_of(lo, hi):
        s = "\n".join(lines[lo-1:hi])
        m = re.search(r"Event_CutsceneTimerAdvance\([^,]+,\s*Q12\([0-9.]+f?\),\s*Q12\([0-9.]+f?\),\s*Q12\(([0-9.]+)f?\)", s)
        return float(m.group(1)) if m else None
    check("decomp case 21 clamp == 199.0", clamp_of(2884, 2886) == 199.0)
    check("decomp case 22 plays 1635", "Sfx_Unk1635" in "\n".join(lines[2888:2896]))
    check("decomp case 24 clamp == 229.0", clamp_of(2902, 2904) == 229.0)
    check("decomp case 25 plays 1636", "Sfx_Unk1636" in "\n".join(lines[2906:2918]))
    check("decomp case 30 clamp == 357.0", clamp_of(2940, 2942) == 357.0)
    c31 = "\n".join(lines[2944:2949])
    check("decomp case 31 stops 1636/1635 and plays 1634",
          "Sd_SfxStop(Sfx_Unk1636)" in c31 and "Sd_SfxStop(Sfx_Unk1635)" in c31 and "Sfx_Unk1634" in c31)
    check("decomp case 32 clamp == 365.0", clamp_of(2950, 2952) == 365.0)
    check("decomp case 35 plays 1633", "Sfx_Unk1633" in "\n".join(lines[2969:2972]))
    c857 = "\n".join(lines[856:861])
    check("decomp :857-859 plays 1637 at > Q12(118.0f)", "Q12(118.0f)" in c857 and "Sfx_Unk1637" in c857)

want = {
    1635: (199.0, 357.0),
    1636: (229.0, 357.0),
    1634: (357.0, None),
    1633: (365.0, None),
    1637: (118.0, None),
}
for rel in ("tools/cutscene_audio_table.json", "download/w106evidence/cutscene_audio_rows.json"):
    bed = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))["cutscenes"]["AMUSE2"]["bed"]
    by_id = {b["sfxId"]: b for b in bed}
    for sid, (at, stop) in want.items():
        row = by_id.get(sid)
        check(f"{rel}: {sid} at == {at}", row is not None and row.get("at") == at,
              f"got {row.get('at') if row else None}")
        if stop is not None:
            check(f"{rel}: {sid} stopAt == {stop}", row is not None and row.get("stopAt") == stop,
                  f"got {row.get('stopAt') if row else None}")

sys.exit(1 if fails else 0)
