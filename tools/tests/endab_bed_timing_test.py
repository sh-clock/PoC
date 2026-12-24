#!/usr/bin/env python3
"""Gate: ENDAB bed-loop timeline matches func_800E787C verbatim.

Decomp truth (silent-hill-decomp/src/maps/map7_s03/map7_s03_3.c):
  case 26 (:7508-7510): Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f),
                                                   Q12(61.0f), Q12(84.0f), false, true);
  case 27 (:7512-7523): Sd_SfxStop(Sfx_Unk1689);                       // :7521
                        Sfx_WithFlagsPlay(Sfx_Unk1690, NULL, ...);     // :7522
  case 28 (:7525-7527): Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f),
                                                   Q12(61.0f), Q12(95.0f), true, true);

Both the stop of Sfx_Unk1689 and the start of Sfx_Unk1690 fire atomically
at case 27 when g_Cutscene_Timer == 84.0 (case 26's clamp end).
The old table had stopAt=95.0 (case 28's end) and at=61.0 (case 28's floor),
overlapping both loops for 34 cutscene seconds (t=61..95).
"""
import json
import os
import re
import sys

ROOT = os.environ.get("ENDAB_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
DECOMP = os.environ.get("SH1_DECOMP", "/home/user/work/silent-hill-decomp")

fails = []

def check(name, cond, detail=""):
    if cond:
        print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))
        fails.append(name)

# 1. Verify decomp lines if present
map_c = os.path.join(DECOMP, "src/maps/map7_s03/map7_s03_3.c")
expected_t = 84.0
if os.path.isfile(map_c):
    lines = open(map_c, encoding="utf-8", errors="replace").read().splitlines()
    c26 = "\n".join(lines[7507:7511])
    c27 = "\n".join(lines[7511:7524])
    m = re.search(r"Event_CutsceneTimerAdvance\([^,]+,\s*Q12\([0-9.]+f?\),\s*Q12\([0-9.]+f?\),\s*Q12\(([0-9.]+)f?\)", c26)
    check("decomp case 26 clamps g_Cutscene_Timer at Q12(84.0f)", m and float(m.group(1)) == 84.0,
          f"got {m.group(1) if m else None}")
    if m:
        expected_t = float(m.group(1))
    check("decomp case 27 calls Sd_SfxStop(Sfx_Unk1689)", "Sd_SfxStop(Sfx_Unk1689);" in c27)
    check("decomp case 27 calls Sfx_WithFlagsPlay(Sfx_Unk1690", "Sfx_WithFlagsPlay(Sfx_Unk1690" in c27)

# 2. Verify shipped table + evidence rows
for rel in ("tools/cutscene_audio_table.json", "download/w106evidence/cutscene_audio_rows.json"):
    path = os.path.join(ROOT, rel)
    bed = json.load(open(path, encoding="utf-8"))["cutscenes"]["ENDAB"]["bed"]
    by_id = {b["sfxId"]: b for b in bed}
    b1689 = by_id.get(1689)
    b1690 = by_id.get(1690)
    check(f"{rel}: 1689 stopAt == {expected_t}", b1689 is not None and b1689.get("stopAt") == expected_t,
          f"got {b1689.get('stopAt') if b1689 else None}")
    check(f"{rel}: 1690 at == {expected_t}", b1690 is not None and b1690.get("at") == expected_t,
          f"got {b1690.get('at') if b1690 else None}")
    # Simulate sh1_audio_cutscene_tick active loop set (src/sh1_audio.c:4762-4799)
    overlap = []
    for t_int in range(0, 122):
        t = float(t_int)
        active = []
        for sid, row in ((1689, b1689), (1690, b1690)):
            if not row:
                continue
            at = row.get("at", 0.0)
            st = row.get("stopAt")
            if st is not None and st >= 0.0 and t >= st:
                continue
            if t >= at:
                active.append(sid)
        if len(active) > 1:
            overlap.append((t_int, active))
    check(f"{rel}: zero 1689/1690 overlap across t=0..121", len(overlap) == 0,
          f"overlap frames={len(overlap)}" + (f" first={overlap[0]} last={overlap[-1]}" if overlap else ""))

sys.exit(1 if fails else 0)
