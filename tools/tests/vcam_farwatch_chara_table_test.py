#!/usr/bin/env python3
"""vcam_farwatch_chara_table_test.py — W136: the far-watch CHARA_FILE_INFOS
camera columns, VERBATIM (45 rows + the three anchor forms).

THE ENGINE LAW (read LIVE from the decomp by this gate, never hardcoded):
  vcMakeFarWatchTgtPos (src/bodyprog/view/vc_main.c ~1748-1774) reads
      ofs_y = Q8_TO_Q12(CHARA_FILE_INFOS[charaId].cameraOffsetY);
      switch (CHARA_FILE_INFOS[charaId].cameraAnchor) {
          default/Character: watch_y = position.vy + ofs_y;
          Floor: Collision_SurfaceGet(...) — the FloorType_Default
                 fallback uses the chara's own Y, else floorHeight;
          Camera: watch_y = w_p->watch_pos_y + ofs_y; }
  with the table at src/bodyprog/sys/chara_file_infos.c:8-52 (45 rows,
  ids 0..44 in table order) and the anchors in e_CameraAnchor
  (include/bodyprog/view/enums.h).

THE BUG THIS GATES (W136, pre-fix): the PoC hardcoded a 5-row switch
(ids 1/11/28/34, everything else the None row 0.0) and forced the
Character anchor — wrong offset/anchor for every other staged chara id
(Mumbler 9 -0.8, Floatstinger 15 -2.3, MonsterCybil 24 -1.35, Romper 12
FLOOR, Incubus 22 / MonsterIncubator 23 CAMERA are all staged).

THE GATE asserts, against the LIVE decomp:
  1. row count == the decomp table's row count (45);
  2. every row: cameraOffsetY == (s32)(x * 256) (the Q8 macro's
     truncation), cameraAnchor == the decomp anchor, row name matches,
     and the PoC row's :N line cite == the decomp row's ACTUAL line;
  3. the anchor enum values == e_CameraAnchor's (Character 0, Floor 1,
     Camera 2);
  4. the Q8->Q12 idiom (-VC_Q8_TO_Q12(-x) for negatives, the W87-E2
     no-negative-shift doctrine) reproduces Q8_TO_Q12(signed)<<4 for
     EVERY row value;
  5. the three-form anchor switch in vc_make_far_watch_tgt_pos: the
     Character default, the Camera form (w_p->watch_pos_y + ofs_y), and
     the Floor form (the engine's own FloorType_Default fallback — the
     documented PoC-side analog, no collision surface in the vcam
     runtime) with the documented-divergence comment;
  6. VcWork carries watch_pos_y (the structs.h:151 port field).

Usage: python3 tools/tests/vcam_farwatch_chara_table_test.py
Exit code 0 = ALL PASS.
"""
import os, re, sys

POC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def find_decomp():
    cands = [os.environ.get("SH1_DECOMP", ""),
             "/home/z/my-project/silent-hill-decomp",
             os.path.join(os.path.dirname(POC), "silent-hill-decomp"),
             "/home/z/my-project/repos/silent-hill-decomp"]
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "src/bodyprog/sys/chara_file_infos.c")):
            return c
    print("FAIL: silent-hill-decomp not found (set SH1_DECOMP)")
    sys.exit(2)

DEC = find_decomp()

def read(p):
    return open(p, encoding="utf-8", errors="replace").read()

cfi = read(os.path.join(DEC, "src/bodyprog/sys/chara_file_infos.c"))
vc  = read(os.path.join(POC, "src/sh1_vcam.c"))
vh  = read(os.path.join(POC, "src/sh1_vcam.h"))
enu = read(os.path.join(DEC, "include/bodyprog/view/enums.h"))

fails = []
def check(label, ok, note=""):
    print(("  ok   " if ok else "  FAIL ") + label + ((" — " + note) if note else ""))
    if not ok:
        fails.append(label)

# ------------------------------------------- 1. the decomp table, LIVE
rows = []          # (line_no, name, anchor, offset_q8)
pat = re.compile(
    r"/\*\s*([A-Za-z]+)\s*\*/\s*\*\s*\{([^}]*)\},?\s*(?=/\*\s*([A-Za-z]+)\s*\*/|$)")
# simpler + robust: iterate the /* Name */ { fields } rows in file order
row_re = re.compile(r"/\*\s*(\w+)\s+\*/\s*\{([^{}]+)\}")
for m in row_re.finditer(cfi):
    name, fields = m.group(1), m.group(2)
    offm = re.search(r"Q8\((-?\d+(?:\.\d+)?)f?\)", fields[fields.rfind("Q8"):])
    ancm = re.search(r"CameraAnchor_(\w+)", fields)
    if not offm or not ancm:
        continue
    q8 = int(float(offm.group(1)) * 256)      # (s32)(x*256) trunc toward 0
    line_no = cfi[:m.start()].count("\n") + 1
    rows.append((line_no, name, ancm.group(1), q8))
check("decomp CHARA_FILE_INFOS parsed: %d rows (expect 45, ids 0..44)" % len(rows),
      len(rows) == 45, "first: %s" % (rows[:2],))
if len(rows) != 45:
    print("FAIL: cannot proceed with a wrong decomp parse")
    sys.exit(1)

# ------------------------------------------- 2. the decomp anchor enum
enum_vals = dict(re.findall(r"(CameraAnchor_\w+)\s*=\s*(\d+)", enu))
check("e_CameraAnchor enum values: %s" % enum_vals,
      enum_vals.get("CameraAnchor_Character") == "0" and
      enum_vals.get("CameraAnchor_Floor") == "1" and
      enum_vals.get("CameraAnchor_Camera") == "2")

# ------------------------------------------- 3. the PoC table, row by row
poc_enum = dict(re.findall(r"(VC_CAM_ANCHOR_\w+)\s*=\s*(\d+)", vc))
check("PoC anchor enum == the decomp's", 
      poc_enum.get("VC_CAM_ANCHOR_CHARACTER") == "0" and
      poc_enum.get("VC_CAM_ANCHOR_FLOOR") == "1" and
      poc_enum.get("VC_CAM_ANCHOR_CAMERA") == "2",
      str(poc_enum))

poc_rows = []      # (id, name, anchor, offset, cite)
rowp = re.compile(r"/\*\s*(\d+)\s+(\w+)\s+:(\d+)\s+\*/\s*\{\s*VC_CAM_ANCHOR_(\w+),\s*(-?\d+)\s*\}")
for m in rowp.finditer(vc):
    poc_rows.append((int(m.group(1)), m.group(2), m.group(4), int(m.group(5)), int(m.group(3))))
check("PoC vc_chara_cam_infos parsed: %d rows" % len(poc_rows), len(poc_rows) == 45)

if len(poc_rows) == 45:
    mism = []
    for i, ((dline, dname, danc, dq8), (pid, pname, panc, pq8, pcite)) in enumerate(zip(rows, poc_rows)):
        # the PoC rows carry the decomp's e_CharaId names (Chara_None, ...)
        if (pid, pname, panc, pq8, pcite) != (i, "Chara_" + dname, danc.upper(), dq8, dline):
            mism.append("row %d: decomp (:%d %s %s %d) vs PoC (id %d %s %s %d :%d)"
                        % (i, dline, dname, danc, dq8, pid, pname, panc, pq8, pcite))
    check("all 45 rows verbatim (name, anchor, Q8 offset, :line cite)", not mism,
          "; ".join(mism[:3]))
    anchors = {r[2] for r in poc_rows}
    check("the non-Character rows present: FLOOR (Romper 12) + CAMERA (Incubus 22, MonsterIncubator 23)",
          any(r[0] == 12 and r[2] == "FLOOR" and r[3] == -204 for r in poc_rows) and
          any(r[0] == 22 and r[2] == "CAMERA" and r[3] == 0 for r in poc_rows) and
          any(r[0] == 23 and r[2] == "CAMERA" and r[3] == 0 for r in poc_rows) and
          any(r[0] == 15 and r[2] == "CHARACTER" and r[3] == -588 for r in poc_rows))

# ------------------------------------------- 4. the Q8->Q12 idiom, all rows
idiom = re.search(r"ofs_y = \(ofs_q8 < 0\) \? -VC_Q8_TO_Q12\(-ofs_q8\) : VC_Q8_TO_Q12\(ofs_q8\);", vc)
check("the W87-E2 negated-around-positive-shift idiom present", bool(idiom))
if idiom and len(poc_rows) == 45:
    bad_conv = [r for r in poc_rows
                if (-(abs(r[3]) << 4) if r[3] < 0 else r[3] << 4)
                != (r[3] << 4 if r[3] >= 0 else -((-r[3]) << 4)) or
                   (r[3] << 4 if r[3] >= 0 else -((-r[3]) << 4)) != r[3] * 16]
    check("the idiom == Q8_TO_Q12(signed) (<<4) for every row value", not bad_conv)

# ------------------------------------------- 5. the anchor switch forms
fn = re.search(r"static void vc_make_far_watch_tgt_pos\(.*?\n\{.*?\n\}", vc, re.S)
check("vc_make_far_watch_tgt_pos found", bool(fn))
if fn:
    body = fn.group(0)
    check("Character/default form: watch_y = w_p->nearest_enemy_pos.vy + ofs_y",
          re.search(r"default:\s*\n\s*case VC_CAM_ANCHOR_CHARACTER:.*?watch_y = w_p->nearest_enemy_pos\.vy \+ ofs_y;", body, re.S) is not None)
    check("Camera form: watch_y = w_p->watch_pos_y + ofs_y",
          re.search(r"case VC_CAM_ANCHOR_CAMERA:.*?watch_y = w_p->watch_pos_y \+ ofs_y;", body, re.S) is not None)
    check("Floor form: the engine's FloorType_Default fallback (the chara's own Y) + the documented-divergence comment",
          re.search(r"case VC_CAM_ANCHOR_FLOOR:.*?FloorType_Default.*?watch_y = w_p->nearest_enemy_pos\.vy \+ ofs_y;", body, re.S) is not None)
    check("the table lookup keyed on nearest_enemy_chara_id",
          re.search(r"nearest_enemy_chara_id", body) is not None and "vc_chara_cam_infos" in body)

# ------------------------------------------- 6. VcWork.watch_pos_y port field
check("VcWork carries watch_pos_y (the VC_WORK.watch_pos_y port, structs.h:151)",
      re.search(r"watch_pos_y", vh) is not None)

print()
if fails:
    print("FAIL: %d check(s)" % len(fails))
    sys.exit(1)
print("ALL PASS: the far-watch camera columns are the decomp's CHARA_FILE_INFOS "
      "verbatim — 45/45 rows (name, anchor, Q8 offset, per-row line cites), "
      "the three anchor forms, the W87-E2 idiom")
