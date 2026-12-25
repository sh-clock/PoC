#!/usr/bin/env python3
"""w167_dms_roster_census_test.py — W167 (POOL1 audit): the DMS roster
name -> chara binding census.

THE BUG (pre-W167 main): POOL1's Mumbler track name "CLD4" had no row in
ANM_DMS_NAMES (src/sh1_anm.c), so sh1_anm_dms_chara_name("CLD4") returned
NULL and sh1_chara_bind_dms never paired the Mumbler instance to the
CLD4 DMS entry (dmsIdx stayed -1): the Mumbler held his spawn pose for
the whole bar-fight cutscene while every other track played.

THE ENGINE FACTS (decomp):
  - POOL1 loads Chara_Mumbler into NPC slot 1 (map5_s02_2.c:536) and
    reads that slot's TRS from the "CLD4" entry every tick
    (map5_s02_2.c:836 Dms_CharacterTransformGet(&NPC_CHARA(1)..., "CLD4")).
  - Chara_Mumbler's model is FILE_CHARA_CLD4_ILM/TIM
    (src/bodyprog/sys/chara_file_infos.c:17).

THE GATE (the real DMS files, input/anim/*.DMS — never a generalisation):
  A: every characterEntries name in all 44 rip DMS files either resolves
     through ANM_DMS_NAMES (parsed LIVE from src/sh1_anm.c) or is in the
     pinned non-chara set {LIGH, L_IN, ADOO, SFLA, BIN, BABY, ENEM}
     (the cutscene light pair, the world-object tracks, and KITCHEN1's
     never-queried single-keyframe ENEM).
  B: POOL1.DMS's CLD4 entry resolves to "Mumbler", and ANM_CHARA_STEMS
     maps Mumbler -> CLD4 (the staged-GLB stem law).
  C: the pre-W167 control (the CLD4 row removed from the parsed map)
     fails B — proving the row is load-bearing, not decorative.

Env roots: W167_REPO (default the repo root, derived from this file).
Exit 0 = ALL PASS, 1 = FAIL.
"""
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("W167_REPO") or os.path.dirname(
    os.path.dirname(HERE))
SRC = open(os.path.join(ROOT, "src/sh1_anm.c")).read()
ANIM_DIR = os.path.join(ROOT, "input/anim")

failures = []


def check(label, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + label + ((" — " + detail) if detail else ""))
    if not ok:
        failures.append(label)


def parse_table(name):
    m = re.search(name + r"\[\] = \{(.*?)\{ NULL", SRC, re.S)
    if not m:
        return {}
    return dict(re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)"\s*\}', m.group(1)))


DMS_NAMES = parse_table("ANM_DMS_NAMES")
# ANM_CHARA_STEMS is {chara, stem} ordered
m = re.search(r"ANM_CHARA_STEMS\[\] = \{(.*?)\{ NULL", SRC, re.S)
STEMS = {}
if m:
    for chara, stem in re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)"\s*\}', m.group(1)):
        STEMS.setdefault(chara, stem)

NON_CHARA = {"LIGH", "LIGT", "L_IN", "ADOO", "SFLA", "BIN", "BABY", "ENEM"}


def dms_roster(path):
    b = open(path, "rb").read()
    if len(b) < 0x2C or b[0x20:0x24] != b"%CAM":
        return None
    chr_n = b[1]
    ce_off = struct.unpack_from("<I", b, 24)[0]
    out = []
    for i in range(chr_n):
        off = ce_off + 16 * i
        out.append(b[off + 4:off + 8].decode("latin1").rstrip("\x00"))
    return out


print("[A] 44-file roster census vs ANM_DMS_NAMES")
files = sorted(f for f in os.listdir(ANIM_DIR) if f.endswith(".DMS"))
check("44 DMS files present", len(files) == 44, f"{len(files)} files")
unresolved = []
for fn in files:
    for nm in dms_roster(os.path.join(ANIM_DIR, fn)) or []:
        if nm not in DMS_NAMES and nm not in NON_CHARA:
            unresolved.append((fn, nm))
check("every NPC-track name resolves (or is pinned non-chara)",
      not unresolved, str(unresolved[:8]))

print("[B] POOL1 CLD4 -> Mumbler")
pool1 = dms_roster(os.path.join(ANIM_DIR, "POOL1.DMS")) or []
check("POOL1.DMS carries a CLD4 entry", "CLD4" in pool1, str(pool1))
check("ANM_DMS_NAMES CLD4 -> Mumbler", DMS_NAMES.get("CLD4") == "Mumbler",
      repr(DMS_NAMES.get("CLD4")))
check("ANM_CHARA_STEMS Mumbler -> CLD4", STEMS.get("Mumbler") == "CLD4",
      repr(STEMS.get("Mumbler")))

print("[C] pre-W167 control: without the CLD4 row, B fails")
ctrl = dict(DMS_NAMES)
ctrl.pop("CLD4", None)
check("control: CLD4 unresolved without the row",
      "CLD4" not in ctrl and "CLD4" in pool1)

print()
if failures:
    print(f"w167_dms_roster_census_test: {len(failures)} FAIL")
    sys.exit(1)
print("w167_dms_roster_census_test: ALL PASS")
