#!/usr/bin/env python3
"""Gate: ENDAA bed timing matches map7_s03_3.c (no stopAt<=at dead loop, no inverted 1690@225, both 1694 fires).

Decomp truth (silent-hill-decomp/src/maps/map7_s03/map7_s03_3.c):
  case 1  (:7304): Sfx_WithFlagsPlay(Sfx_Unk1688, ...) at t=0.0
  case 3  (:7314): timer clamp Q12(64.0f) -> case 4 (:7318-7319) plays 1694 & 1695
  case 5  (:7323): timer clamp Q12(68.0f) -> case 6 (:7328) plays 1694 (second fire)
  case 9  (:7344): timer clamp Q12(98.0f) -> case 12 (:7359-7360) stops 1688, plays 1689
  case 21 (:7462): timer clamp Q12(224.0f) before ENDAB switch
  case 27 (:7521-7522): ENDAB stops 1689 & starts 1690 (at ENDAB t=84.0)
  case 31 (:7542,7547): Sd_SfxStop(Sfx_Unk1690) when resuming ENDAA at t=225.0
"""
import json
import os
import sys

ROOT = os.environ.get("ENDAA_REPO", os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
fails = []

def check(name, cond, detail=""):
    if cond:
        print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))
        fails.append(name)

for rel in ("tools/cutscene_audio_table.json", "download/w106evidence/cutscene_audio_rows.json"):
    bed = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))["cutscenes"]["ENDAA"]["bed"]
    b1688 = [b for b in bed if b["sfxId"] == 1688]
    b1689 = [b for b in bed if b["sfxId"] == 1689]
    b1690 = [b for b in bed if b["sfxId"] == 1690]
    b1694 = sorted(b["at"] for b in bed if b["sfxId"] == 1694)
    check(f"{rel}: 1688 stopAt == 98.0", len(b1688) == 1 and b1688[0].get("stopAt") == 98.0,
          f"got {b1688[0].get('stopAt') if b1688 else None}")
    check(f"{rel}: 1689 at == 98.0", len(b1689) == 1 and b1689[0].get("at") == 98.0,
          f"got {b1689[0].get('at') if b1689 else None}")
    check(f"{rel}: 1689 stopAt == 224.0 (> at)", len(b1689) == 1 and b1689[0].get("stopAt") == 224.0,
          f"got {b1689[0].get('stopAt') if b1689 else None}")
    check(f"{rel}: no inverted 1690 play in ENDAA (case 31 is Sd_SfxStop)", len(b1690) == 0,
          f"got {len(b1690)} row(s)")
    check(f"{rel}: both 1694 fires present [64.0, 68.0]", b1694 == [64.0, 68.0], f"got {b1694}")
    # Also ensure zero stopAt <= at rows in ANY cutscene
    if rel == "tools/cutscene_audio_table.json":
        all_cs = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))["cutscenes"]
        inv = [(n, b["sfxId"], b["at"], b["stopAt"])
               for n, c in all_cs.items() for b in c.get("bed", [])
               if b.get("stopAt") is not None and b["stopAt"] <= b["at"]]
        check("table-wide: zero bed rows with stopAt <= at", len(inv) == 0, f"got {inv}")

sys.exit(1 if fails else 0)
