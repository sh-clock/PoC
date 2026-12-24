#!/usr/bin/env python3
"""Gate: AMUSE1 parasite bed loops fire at t=139.0 (case 8 after case 7's Q12(139.0f) clamp).

Decomp truth (silent-hill-decomp/src/maps/map6_s04/map6_s04_2.c):
  case 7 (:2519-2522): Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f),
                                                  Q12(59.0f), Q12(139.0f), false, true);
  case 8 (:2524-2529): Sfx_WithFlagsPlay(Sfx_Unk1625, &NPC_CHARA(1).position, 32, SfxFlag_None); // :2526
                       Sfx_WithFlagsPlay(Sfx_Unk1624, &NPC_CHARA(1).position, 32, SfxFlag_None); // :2527
  case 13 (:2558-2569): if (g_Cutscene_Timer < Q12(202.0f)) ... else Sd_SfxStop(Sfx_Unk1624);

The old table had at=79.0 for both loops (60 cutscene seconds / 6.0 real seconds early).
"""
import json
import os
import re
import sys

ROOT = os.environ.get("AMUSE1_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
DECOMP = os.environ.get("SH1_DECOMP", "/home/user/work/silent-hill-decomp")

fails = []

def check(name, cond, detail=""):
    if cond:
        print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))
        fails.append(name)

map_c = os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c")
expected_at = 139.0
expected_stop = 202.0
if os.path.isfile(map_c):
    lines = open(map_c, encoding="utf-8", errors="replace").read().splitlines()
    c7 = "\n".join(lines[2518:2523])
    c8 = "\n".join(lines[2523:2530])
    c13 = "\n".join(lines[2557:2569])
    m = re.search(r"Event_CutsceneTimerAdvance\([^,]+,\s*Q12\([0-9.]+f?\),\s*Q12\([0-9.]+f?\),\s*Q12\(([0-9.]+)f?\)", c7)
    check("decomp case 7 clamps g_Cutscene_Timer at Q12(139.0f)", m and float(m.group(1)) == 139.0,
          f"got {m.group(1) if m else None}")
    if m:
        expected_at = float(m.group(1))
    check("decomp case 8 plays Sfx_Unk1625", "Sfx_WithFlagsPlay(Sfx_Unk1625" in c8)
    check("decomp case 8 plays Sfx_Unk1624", "Sfx_WithFlagsPlay(Sfx_Unk1624" in c8)
    check("decomp case 13 stops Sfx_Unk1624 at Q12(202.0f)",
          "Q12(202.0f)" in c13 and "Sd_SfxStop(Sfx_Unk1624)" in c13)

for rel in ("tools/cutscene_audio_table.json", "download/w106evidence/cutscene_audio_rows.json"):
    bed = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))["cutscenes"]["AMUSE1"]["bed"]
    by_id = {b["sfxId"]: b for b in bed}
    for sid in (1625, 1624):
        row = by_id.get(sid)
        check(f"{rel}: {sid} at == {expected_at}", row is not None and row.get("at") == expected_at,
              f"got {row.get('at') if row else None}")
    r1624 = by_id.get(1624)
    check(f"{rel}: 1624 stopAt == {expected_stop}", r1624 is not None and r1624.get("stopAt") == expected_stop,
          f"got {r1624.get('stopAt') if r1624 else None}")

sys.exit(1 if fails else 0)
