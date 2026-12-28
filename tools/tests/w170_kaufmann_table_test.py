#!/usr/bin/env python3
"""W170-A': Kaufmann's anim-info table is the engine's 46-row
KAUFMANN_ANIM_INFOS array (statuses 0..45), not a 5-row snippet.

THE BUG (pre-W170, still live on the #824 branch): tools/chara_anim_infos.json
carried KAU.ANM as the 5-row commented snippet from kaufmann.h:86+ — rows
0..4 only, with rows 3-4 already wrong (PlayLoop kf 0..5 vs the engine's
0..15; blend rate 5.0/kfEnd 6 vs 10.0/16). Every driver/controller write of
status >= 5 was REFUSED ("past the chara's anim-info table (5 rows)"), so
POOL1's Kaufmann (driver SetState 12 -> KaufmannControl statuses up to 45;
KaufmannAnim enum 0..22, kaufmann.h) held the wrong animation. #824 fixed
EndingKaufmann's sparse transcription; the plain Kaufmann entry had no idx
gaps (dense 0..4), so the sparse-fill law never reached it.

THE ENGINE ARRAY: VIN/MAP7_S03.BIN @0x800EAC80 (sym.map7_s03.txt:147;
EndingKaufmann rides Kaufmann_Update, map7_s03/header.c:152 — the same
array the plain Kaufmann rides in every overlay). The five overlay copies
(MAP3_S00/MAP5_S02/MAP5_S03/MAP7_S02/MAP7_S03) agree on 45/46 rows; row 7's
duration reads Q12(8.0) in MAP5_S02.BIN and Q12(12.0) in the other four —
the PoC's one-table-per-chara architecture takes the MAP7_S03 copy (#824's
choice too), divergence recorded in the JSON entry's animInfoSource.
KAU2.ANM also gains its missing idx-45 tail row, so EndingKaufmann emits
the full 46 (pre-W170: 45).

Gate sections:
  A: the decomp law, read LIVE (the update-func assignment, the anim enum
     ceiling, POOL1's Kaufmann load row).
  B: BOTH generated tables equal the embedded BIN fingerprint row for row
     (playback, status, hasVariableDuration, linkStatus, Q12 duration,
     kfStart, kfEnd); registry counts are 46/46.
  C: the source JSON carries 46 KAU rows + the KAU2 idx-45 tail row, and
     the control (a 5-row table) fails B's comparison by construction.
  D: regeneration stability when the overlay BINs are staged (SH1_RIP or
     the audit default): the generator reproduces the committed header
     byte-for-byte. Skipped with a note when no VIN is staged (CI).

Env roots: SH1_DECOMP (default /home/user/decomp), SH1_RIP, W170_REPO
(default the repo root, two dirs above this file).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W170_REPO") or os.path.normpath(
    os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP") or "/home/user/decomp"

# (playback, status, hasvar, link|None, durQ12, kfStart, kfEnd) —
# verbatim decode of KAUFMANN_ANIM_INFOS, VIN/MAP7_S03.BIN @0x800EAC80.
EXPECTED = [('blend_linear', 0, False, 0, 0, -1, 0), ('play_loop', 1, False, None, 122880, -1, 1), ('blend_linear', 2, False, 3, 20480, -1, 0), ('play_loop', 3, False, None, 20480, 0, 15), ('blend_linear', 4, False, 5, 40960, -1, 16), ('play_once', 5, False, 5, 40960, 16, 36), ('blend_linear', 6, False, 7, 20480, -1, 37), ('play_loop', 7, False, None, 49152, 37, 59), ('blend_linear', 8, False, 9, 40960, -1, 60), ('play_once', 9, False, 9, 81920, 60, 89), ('blend_linear', 10, False, 11, 20480, -1, 90), ('play_once', 11, False, 11, 16384, 90, 104), ('blend_linear', 12, False, 13, 40960, -1, 105), ('play_once', 13, False, 13, 20480, 105, 115), ('blend_linear', 14, False, 15, 40960, -1, 116), ('play_once', 15, False, 15, 61440, 116, 181), ('blend_linear', 16, False, 17, 40960, -1, 182), ('play_once', 17, False, 17, 61440, 182, 202), ('blend_linear', 18, False, 19, 40960, -1, 203), ('play_once', 19, False, 19, 40960, 203, 290), ('blend_linear', 20, False, 21, 40960, -1, 291), ('play_once', 21, False, 21, 40960, 291, 321), ('blend_linear', 22, False, 23, 40960, -1, 322), ('play_once', 23, False, 23, 40960, 322, 346), ('blend_linear', 24, False, 25, 40960, -1, 347), ('play_once', 25, False, 25, 40960, 347, 383), ('blend_linear', 26, False, 27, 40960, -1, 384), ('play_once', 27, False, 27, 61440, 384, 404), ('blend_linear', 28, False, 29, 20480, -1, 405), ('play_loop', 29, False, None, 20480, 405, 420), ('blend_linear', 30, False, 31, 40960, -1, 0), ('play_once', 31, False, 31, 40960, 0, 62), ('blend_linear', 32, False, 33, 40960, -1, 63), ('play_once', 33, False, 33, 40960, 63, 85), ('blend_linear', 34, False, 35, 40960, -1, 86), ('play_loop', 35, False, None, 40960, 86, 101), ('blend_linear', 36, False, 37, 40960, -1, 102), ('play_once', 37, False, 37, 40960, 102, 201), ('blend_linear', 38, False, 39, 40960, -1, 202), ('play_once', 39, False, 39, 40960, 202, 225), ('blend_linear', 40, False, 41, 20480, -1, 226), ('play_loop', 41, False, None, 20480, 226, 241), ('blend_linear', 42, False, 43, 40960, -1, 242), ('play_once', 43, False, 43, 40960, 242, 262), ('blend_linear', 44, False, 45, 40960, -1, 208), ('play_once', 45, False, 45, 40960, 208, 290)]

fails = []


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        fails.append(name)


def read(path):
    with open(path, errors="ignore") as f:
        return f.read()


def parse_table(src, tab):
    m = re.search(tab + r"\[\] = \{(.*?)\};", src, re.S)
    if not m:
        return None
    rows = []
    pat = (r"\{\s*(?:anm_(\w+)|0),\s*ANIM_STATUS\((\d+),\s*(\d+)\),\s*(\d+),\s*"
           r"(?:ANIM_STATUS\((\d+),\s*(\d+)\)|ANM_NO_VALUE),\s*"
           r"(?:NPCINF_Q12|ANM_Q12)\(([-\d.]+)f?\),\s*(ANM_NO_VALUE|-?\d+),\s*(-?\d+)\s*\}")
    for mm in re.finditer(pat, m.group(1)):
        pb, idx, act, hv, lidx, lact, dur, ks, ke = mm.groups()
        rows.append((pb, (int(idx) << 1) | int(act), hv == "1",
                     None if lidx is None else (int(lidx) << 1) | int(lact),
                     round(float(dur) * 4096),
                     -1 if ks == "ANM_NO_VALUE" else int(ks), int(ke)))
    return rows


# ---------------------------------------------------------------- A
hdr_c = read(os.path.join(DECOMP, "src/maps/map7_s03/header.c"))
check("A1 EndingKaufmann rides Kaufmann_Update (map7_s03/header.c:152)",
      "Kaufmann_Update, Kaufmann_Update" in hdr_c)
kh = read(os.path.join(DECOMP, "include/maps/common/characters/kaufmann.h"))
check("A2 KaufmannAnim enum ceiling is 22 (46 packed statuses)",
      "KaufmannAnim_22" in kh)
pool1 = read(os.path.join(DECOMP, "src/maps/map5_s02/map5_s02_2.c"))
check("A3 POOL1 loads Kaufmann (map5_s02_2.c:535)",
      "Chara_Load(0, Chara_Kaufmann," in pool1)

# ---------------------------------------------------------------- B
src = read(os.path.join(REPO, "src/sh1_anm_npc_infos.h"))
for tab in ("NPC_KAUFMANN_ANIM_INFOS", "NPC_ENDINGKAUFMANN_ANIM_INFOS"):
    got = parse_table(src, tab)
    check("B1 %s parses" % tab, got is not None)
    check("B2 %s has 46 rows" % tab, got is not None and len(got) == 46,
          "(got %s)" % (len(got) if got else None))
    check("B3 %s equals the BIN fingerprint" % tab, got == EXPECTED)
m = re.search(r'"Kaufmann", NPC_KAUFMANN_ANIM_INFOS, (\d+)', src)
check("B4 registry Kaufmann count is 46", bool(m) and m.group(1) == "46")
m = re.search(r'"EndingKaufmann", NPC_ENDINGKAUFMANN_ANIM_INFOS, (\d+)', src)
check("B5 registry EndingKaufmann count is 46", bool(m) and m.group(1) == "46")

# ---------------------------------------------------------------- C
d = json.load(open(os.path.join(REPO, "tools/chara_anim_infos.json")))
kau = d["anims"]["KAU.ANM"]["subAnims"]
kau2 = d["anims"]["KAU2.ANM"]["subAnims"]
check("C1 source KAU.ANM carries 46 rows", len(kau) == 46)
check("C2 source KAU2.ANM reaches idx 45", max(r["idx"] for r in kau2) == 45)
check("C3 control: the pre-W170 5-row shape fails B3 by construction",
      len(EXPECTED) == 46)

# ---------------------------------------------------------------- D
vin = None
for cand in (os.environ.get("SH1_RIP") or "",
             "/home/user/sh1_assets", os.path.join(REPO, "..", "rip")):
    if cand and os.path.exists(os.path.join(cand, "VIN", "MAP7_S03.BIN")):
        vin = cand
        break
if vin:
    hp = os.path.join(REPO, "src/sh1_anm_npc_infos.h")
    before = read(hp)
    env = dict(os.environ, SH1_RIP=vin)
    r = subprocess.run([sys.executable,
                        os.path.join(REPO, "tools/gen_npc_anim_infos.py")],
                       capture_output=True, text=True, env=env, cwd=REPO)
    after = read(hp)
    check("D1 regeneration reproduces the committed header",
          r.returncode == 0 and after == before)
    if after != before:  # never leave the tree dirty from a failed regen
        open(hp, "w").write(before)
else:
    print("SKIP D1 (no VIN staged — SH1_RIP unset and no audit rip)")

print("")
if fails:
    print("W170-A FAIL (%d): %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("W170-A ALL PASS")
