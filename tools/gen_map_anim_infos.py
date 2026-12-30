#!/usr/bin/env python3
"""tools/gen_map_anim_infos.py — W113: generate src/sh1_anm_map_infos.h from
the decomp's per-overlay HARRY_M*_S*_ANIM_INFOS tables (the engine's own
func_8007E8C0 law: the CURRENT map's rows are copied into
HARRY_BASE_ANIM_INFOS[76+i] at map load, player_control.c:8193-8205 — the
PoC previously carried ONLY map0_s00's rows, so any other map's status
rows (CAFE's map0_s01 statuses 110/113/115) read past the table end —
the deterministic CAFE t>=6.2 SIGSEGV class).

W135-A3: the WEAPON region joins the same generated header — the engine's
HARRY_WEAPON_ANIM_INFOS[] (weapon_anim_data.c:17-189, 150 rows, VERBATIM)
+ the per-weapon registry from GameFs_WeaponInfoUpdate's switch
(player_control.c:8317-8407: the relAnimInfoIdx row offsets; :8427-8464:
the Fs_QueueStartRead(FILE_ANIM_HB_WEP*_ANM, FS_BUFFER_12) file bindings).
The runtime arm law is the engine's own copy loop (player_control.c:8409-
8412: for (i = 56; i < 76; i++) HARRY_BASE_ANIM_INFOS[i] =
HARRY_WEAPON_ANIM_INFOS[(i-56) + relAnimInfoIdx]).

The registry key: the map ANM FILE each overlay loads. The e_MapIdx enum
(map.h:24-71) is a 1:1 parallel ordering with FILE_ANIM_* (file_enum.USA.inc:
62-104): overlay at enum position i loads FILE enum 60+i. The three
CUTSCENE specials (HBM6_S4B/S4C -> map6_s04, HBM7_SLS -> map7_s01) are
loaded directly by the drivers into the same FS_BUFFER_4 (map6_s04_2.c:1953/
2157/3289, map7_s01_2.c:235) — they use their overlay's armed table.

Verbatim row transcription only; no value is invented. Every non-numeric
ANIM_STATUS argument is resolved against the decomp's own enum headers.
"""
import logging
import os, re, sys, glob
import struct

log = logging.getLogger("gen_map_anim_infos")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. This tool takes no positional argv — the -v/-vv tokens are
    only counted."""
    lvl = logging.WARNING
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")



DEC = os.environ.get("SH1_DECOMP") or os.path.join(
    os.path.dirname(__file__), "..", "..", "silent-hill-decomp")
if not os.path.isdir(DEC):
    DEC = "/home/z/my-project/repos/silent-hill-decomp"
OUT = os.path.join(os.path.dirname(__file__), "..", "src", "sh1_anm_map_infos.h")

def read(p):
    with open(p, "r", errors="replace") as f:
        return f.read()

# ---- 1. e_MapIdx order (map.h) ------------------------------------------
map_h = read(os.path.join(DEC, "include", "bodyprog", "map", "map.h"))
if not map_h or "e_MapIdx" not in map_h:
    for cand in glob.glob(os.path.join(DEC, "**", "map.h"), recursive=True):
        t = read(cand)
        if "e_MapIdx" in t:
            map_h = t
            break
m = re.search(r"typedef\s+enum\s+_MapIdx\s*\{(.*?)\}\s*e_MapIdx\s*;", map_h, re.S)
if not m:
    sys.exit("FATAL: e_MapIdx not found in map.h")
enum_body = m.group(1)
enum_body = re.sub(r"/\*.*?\*/", "", enum_body, flags=re.S)
mapidx = [s.split("=")[0].strip() for s in enum_body.split(",")]
mapidx = [x[len("MapIdx_"):] if x.startswith("MapIdx_") else x for x in mapidx]
mapidx = [s for s in mapidx if re.match(r"^[A-Za-z_]\w*$", s)]
assert mapidx[0] == "MAP0_S00", mapidx[:3]

# ---- 2. FILE_ANIM_* enum values ------------------------------------------
fe = read(os.path.join(DEC, "include", "main", "file_enum.USA.inc"))
file_enum = {}
for name, val in re.findall(r"(FILE_ANIM_\w+_ANM)\s*=\s*(\d+)", fe):
    file_enum[int(val)] = name
assert 60 in file_enum and 102 in file_enum, "FILE_ANIM enum range missing"

def stem_of(enum_name):
    """FILE_ANIM_HB_M0S00_ANM -> HB_M0S00"""
    return enum_name[len("FILE_ANIM_"):-len("_ANM")]

# overlay enum name -> the map ANM file its boot loads
overlay_file = {}
for pos, e in enumerate(mapidx):
    ev = 60 + pos
    if ev in file_enum:
        overlay_file[e] = stem_of(file_enum[ev]) + ".ANM"

# ---- 3. enum-name resolver for symbolic ANIM_STATUS args -----------------
enum_vals = {}
for hd in glob.glob(os.path.join(DEC, "include", "**", "*.h"), recursive=True):
    txt = None
    try:
        txt = read(hd)
    except Exception:
        continue
    for name, val in re.findall(r"^\s*(\w+)\s*=\s*(\d+)\s*,?\s*$", txt, re.M):
        enum_vals.setdefault(name, int(val))

PLAYBACK = {"Anim_BlendLinear": "anm_blend_linear",
            "Anim_PlayOnce":    "anm_play_once",
            "Anim_PlayLoop":     "anm_play_loop"}

def conv_status(tok):
    tok = tok.strip()
    if tok == "NO_VALUE":
        return "ANM_NO_VALUE"
    m = re.match(r"^ANIM_STATUS\s*\(\s*(.+?)\s*,\s*(true|false)\s*\)$", tok)
    if not m:
        return None
    name, flag = m.group(1).strip(), m.group(2)
    if re.match(r"^\d+$", name):
        val = name
    else:
        if name not in enum_vals:
            return None
        val = str(enum_vals[name])
    return "ANIM_STATUS(%s, %s)" % (val, flag)

# W148: the variable-row neutral = Player_VariableAnimDurationGet's return
# WHEN THE ROW RUNS (the value the engine's Anim_TimestepGet multiplies by
# g_DeltaTime, anim.c:17-29). Each variable row's field_38 status_2 key is
# fired by exactly ONE player-state site, so the state at the write IS the
# state the variableFunc switches on:
#   - map2_s00/map2_s02/map4_s02/map5_s01/map6_s00/map6_s02: keys 256/258
#     (= ANIM_STATUS(HarryAnim_Unk128/129, false)) are passed at
#     player_control.c:1683 (case EnemyGrabPinnedFront) and :1701 (case
#     EnemyGrabPinnedBack) — the pinned branch returns Q12(15.0f)
#     (player_control.c:381, the alive arm; the afkTimer arm is the
#     health<=0 path the port does not model).
#   - map6_s04: keys 265/266 (= ANIM_STATUS(Unk132, true)/Unk133, false)
#     are passed at player_control.c:1635 (case OnFloorFront) and :1640
#     (case OnFloorBehind) — the floor branch returns Q12(10.0f)
#     (player_control.c:409).
# The OLD Q12(0.0f) was the function's INIT (player_control.c:347) — the
# un-matched return, which never coincides with these rows running (the
# keys above prove the matched branch is taken); with duration 0 the port's
# anm_timestep_get returned 0 and the pinned/floor loop never advanced.
# No other overlay's table carries a .variableFunc row (the 43-overlay
# census); the init value stays as the defensive fallback.
_VAR_NEUTRAL = {
    "map2_s00": "ANM_Q12(15.0f)", "map2_s02": "ANM_Q12(15.0f)",
    "map4_s02": "ANM_Q12(15.0f)", "map5_s01": "ANM_Q12(15.0f)",
    "map6_s00": "ANM_Q12(15.0f)", "map6_s02": "ANM_Q12(15.0f)",
    "map6_s04": "ANM_Q12(10.0f)",
}

def conv_q12(tok, overlay=None):
    tok = tok.strip()
    if ".variableFunc" in tok:
        return _VAR_NEUTRAL.get(overlay, "ANM_Q12(0.0f)")
    m = re.match(r"^\{\s*Q12\s*\(\s*(-?[0-9.]+f?)\s*\)\s*\}$", tok)
    if not m:
        return None
    num = m.group(1)
    # W135-A3: the weapon rows carry NEGATIVE rates (Q12(-35.0f) etc. —
    # weapon_anim_data.c rows 9/19/29/...: the sheath/holster reverse-
    # play class, time runs backward in Anim_PlayOnce) — keep the sign.
    #
    # W217-E1: the INTEGER-form literal is INT arithmetic in the decomp —
    # TO_FIXED(x,12) = (s32)((x) * (1<<12)) with x an int (fixed_point.h:30-
    # 31/:311-312) — and PS1 gcc constant-folds it with 32-bit two's-
    # complement WRAP. The map1_s03/map7_s01/map7_s02 reverse-play rows
    # carry literals that OVERFLOW: Q12(1048575) folds to 0xFFFFF000 =
    # Q12(-1.0f), Q12(1048566) to Q12(-10.0f), Q12(1048568) to
    # Q12(-8.0f) (map1_s03_anim_info.c:42/:46/:50, map7_s01:36,
    # map7_s02:42 — the ROM truth is the WRAPPED value).
    # The FLOAT form overflows identically: map1_s02_anim_info.c:42/:44
    # carry Q12(1048564.0f)/Q12(1048568.0f) whose float products
    # (0xFFFF4000/0xFFFF8000) exceed int31 — the decomp toolchain's static
    # initializer fold WRAPS them too. ROM-PROVEN (the VIN BINs are the
    # ground truth, read at the tables' VAs via the OVERLAY_LOAD_BASE
    # law): MAP1_S02.BIN@0x157E0 rows 37/39 carry 0xFFFF4000/0xFFFF8000
    # = Q12(-12.0f)/Q12(-8.0f); MAP1_S03.BIN@0x15A00 rows 37/41/45 carry
    # 0xFFFFF000/0xFFFF6000/0xFFFF8000; MAP7_S01 row 31 and MAP7_S02
    # row 37 carry 0xFFFF6000. The PoC's own binary-decoded NPC tables
    # agree (NPC_STALKER row status-45: NPCINF_Q12(-12.0f), the wrapped
    # stalker.h:203 Q12(1048564)). The PoC's ANM_Q12 is the FLOAT path
    # (exact for the decomp's float-form literals in range); feeding it
    # an overflowed literal of EITHER form is UB (x86-64 cast -> INT_MIN).
    # So: fold any literal whose product leaves int32 to its wrapped
    # value and emit that as the exact float form. In-range integers
    # (|k| <= 524287) are exact through the float path (k*4096 needs
    # <= 31 bits; the product is a 19-bit significand << 12).
    if "." in num or num.endswith("f"):
        f = float(num.rstrip("f"))
        prod = struct.unpack("<f", struct.pack("<f", f * 4096.0))[0]
        pi = int(prod)                     # the C float product, truncated
        if -2**31 <= pi <= 2**31 - 1:
            return "ANM_Q12(%s)" % num     # in range: keep the literal
    else:
        k = int(num)
        if -524288 <= k <= 524287:
            return "ANM_Q12(%s)" % num     # in range: keep the literal
        pi = k * 4096
    w = ((pi + 2**31) % 2**32) - 2**31     # int32 wrap of the product
    if w % 4096 != 0:
        log.warning("Q12(%s) wraps to non-multiple-of-4096 %d — literal kept", num, w)
        return "ANM_Q12(%s)" % num
    return "ANM_Q12(%d.0f)" % (w // 4096)  # exact: |m| < 2^20

def conv_row(src, overlay=None):
    """one decomp s_AnimInfo initializer row -> the PoC AnmInfo dialect"""
    src = src.strip().rstrip(",").strip()
    if not src:
        return None
    fields = []
    depth, cur = 0, ""
    for ch in src:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            fields.append(cur); cur = ""
        else:
            cur += ch
    fields.append(cur)
    fields = [f.strip() for f in fields]
    if len(fields) != 7:
        return None
    pf = PLAYBACK.get(fields[0])
    if pf is None:
        return None
    st1 = conv_status(fields[1])
    st2 = conv_status(fields[3])
    q12 = conv_q12(fields[4], overlay)
    if st1 is None or st2 is None or q12 is None:
        return None
    third = "1" if fields[2].strip() == "true" else "0"
    kf_start = fields[5].strip()
    kf_end = fields[6].strip()
    if not re.match(r"^(NO_VALUE|-?\d+)$", kf_start):
        kf_start = "ANM_NO_VALUE"
    else:
        kf_start = "ANM_NO_VALUE" if kf_start == "NO_VALUE" else kf_start
    if not re.match(r"^(NO_VALUE|-?\d+)$", kf_end):
        kf_end = "ANM_NO_VALUE"
    else:
        kf_end = "ANM_NO_VALUE" if kf_end == "NO_VALUE" else kf_end
    return "{ %s, %s, %s, %s, %s, %s, %s }," % (pf, st1, third, st2, q12, kf_start, kf_end)

# ---- 4. parse every overlay's anim_info table ----------------------------
tables = {}   # overlayName -> (symbol, [rows])
src_rows = {}
for p in sorted(glob.glob(os.path.join(DEC, "src", "maps", "*", "*_anim_info.c"))):
    overlay = os.path.basename(os.path.dirname(p))          # map0_s01
    txt = read(p)
    m = re.search(r"s_AnimInfo\s+(\w+)\s*\[\s*\d*\s*\]\s*=\s*\{(.*?)\};", txt, re.S)
    if not m:
        continue
    symbol, body = m.group(1), m.group(2)
    rows = []
    for line in body.splitlines():
        mrow = re.match(r"^\s*\{(.*)\},?\s*$", line)
        if not mrow:
            continue
        chunk = mrow.group(1)
        r = conv_row(chunk, overlay)
        if r is None:
            # the terminator `{}` row or an unparsable row
            if chunk.strip():
                log.warning("%s: unparsed row: {%s}", overlay, chunk[:80])
            continue
        rows.append(r)
    tables[overlay] = (symbol, rows)

# ---- 4b. the WEAPON table (weapon_anim_data.c) — the W135-A3 region -------
# HARRY_WEAPON_ANIM_INFOS[] (:17-189): 150 rows in 11 AttackType_* sections.
# GameFs_WeaponInfoUpdate (player_control.c:8306-8468) picks relAnimInfoIdx
# per equipped weapon (:8323-8406), copies 20 rows into
# HARRY_BASE_ANIM_INFOS[56..75] (:8409-8412) and reads the weapon's ANM
# into FS_BUFFER_12 (:8427-8464). The registry below binds each AttackType
# to (its HB_WEP file, its row offset) — BOTH columns verbatim from the
# decomp; the generator ASSERTS the section offsets against the switch's
# relAnimInfoIdx values (a mismatch = a transcription bug, hard stop).
WEAPON_FILE_BINDINGS = [        # (AttackType, HB_WEP stem) — :8427-8464
    ("AttackType_Axe",          "HB_WEP1"),   # :8430-8432
    ("AttackType_Hammer",       "HB_WEP2"),   # :8345-8348 + :8434-8437
    ("AttackType_SteelPipe",    "HB_WEP2"),   # :8350-8353 + :8434-8437
    ("AttackType_KitchenKnife", "HB_WEP3"),   # :8426-8428
    ("AttackType_Katana",       "HB_WEP9"),   # :8447-8449
    ("AttackType_Chainsaw",     "HB_WEP6"),   # :8439-8441
    ("AttackType_RockDrill",    "HB_WEP8"),   # :8443-8445
    ("AttackType_Handgun",      "HB_WEP4"),   # :8451-8453
    ("AttackType_HuntingRifle", "HB_WEP51"),  # :8455-8457
    ("AttackType_Shotgun",      "HB_WEP52"),  # :8459-8461
    ("AttackType_HyperBlaster", "HB_WEP53"),  # :8463-8465
]
# the switch's relAnimInfoIdx per AttackType (player_control.c:8323-8406)
REL_ANIM_INFO_IDX = {
    "AttackType_KitchenKnife": 30, "AttackType_Axe": 0,
    "AttackType_Hammer": 10, "AttackType_SteelPipe": 20,
    "AttackType_Chainsaw": 50, "AttackType_RockDrill": 64,
    "AttackType_Katana": 40, "AttackType_Handgun": 78,
    "AttackType_HuntingRifle": 96, "AttackType_Shotgun": 114,
    "AttackType_HyperBlaster": 132,
}

weapon_path = os.path.join(DEC, "src", "bodyprog", "player",
                            "weapon_anim_data.c")
wt = read(weapon_path)
wm = re.search(r"const s_AnimInfo HARRY_WEAPON_ANIM_INFOS\[\] = \{(.*?)\n\};",
                wt, re.S)
if not wm:
    sys.exit("FATAL: HARRY_WEAPON_ANIM_INFOS not found in weapon_anim_data.c")
weapon_rows, sections = [], []   # sections: (attackName, firstRowIdx)
for line in wm.group(1).splitlines():
    sec = re.match(r"\s*/\*\s*`?(AttackType_\w+)`?\s*\*/\s*$", line)
    if sec:
        sections.append((sec.group(1), len(weapon_rows)))
        continue
    mrow = re.match(r"^\s*(?:/\*.*?\*/\s*)?\{(.*)\},?\s*$", line)
    if not mrow:
        continue
    r = conv_row(mrow.group(1))
    if r is None:
        if mrow.group(1).strip():
            log.warning("weapon: unparsed row: {%s}", mrow.group(1)[:80])
        continue
    weapon_rows.append(r)
# the section offset law: each section's firstRowIdx MUST equal the
# switch's relAnimInfoIdx for that AttackType (player_control.c:8323-8406)
sec_of = dict(sections)
for atk, off in REL_ANIM_INFO_IDX.items():
    if atk not in sec_of:
        sys.exit("FATAL: weapon section %s not found" % atk)
    if sec_of[atk] != off:
        sys.exit("FATAL: %s section offset %d != relAnimInfoIdx %d"
                 % (atk, sec_of[atk], off))
if len(weapon_rows) != 150:
    sys.exit("FATAL: HARRY_WEAPON_ANIM_INFOS row count %d != 150"
             % len(weapon_rows))
# each weapon's OWN row count = up to the next section (the 20-row copy
# at :8409-8412 bleeds into the NEXT weapon's rows for the shorter sets —
# the decomp's own comment weapon_anim_data.c:12-14; only the OWN rows
# are that weapon's authored statuses)
weapon_own = {}
for si, (atk, off) in enumerate(sections):
    end = sections[si + 1][1] if si + 1 < len(sections) else len(weapon_rows)
    weapon_own[atk] = (off, end - off)

# ---- 5. registry: map ANM file -> overlay table ---------------------------
SPECIALS = {  # the cutscene-direct loads (R1's verbatim evidence)
    "HBM6_S4B.ANM": "map6_s04",
    "HBM6_S4C.ANM": "map6_s04",
    "HBM7_SLS.ANM": "map7_s01",
}
registry = {}
for ov, (sym, rows) in tables.items():
    e = "MAP" + ov[3:].upper()              # map0_s01 -> MAP0_S01
    e = e.replace("MAPTS00", "MAPTS00")      # (test-map overlays pass through)
    if e in overlay_file:
        registry[overlay_file[e]] = ov
for fname, ov in SPECIALS.items():
    if ov in tables:
        registry.setdefault(fname, ov)

hdr = []
hdr.append("/* AUTO-GENERATED by tools/gen_map_anim_infos.py — DO NOT EDIT BY HAND.")
hdr.append(" * Source: silent-hill-decomp src/maps/<overlay>/<overlay>_anim_info.c")
hdr.append(" * (s_AnimInfo HARRY_M*_S*_ANIM_INFOS, VERBATIM row transcription)")
hdr.append(" * + src/bodyprog/player/weapon_anim_data.c (the W135-A3 weapon region:")
hdr.append(" * HARRY_WEAPON_ANIM_INFOS, 150 rows VERBATIM + the GameFs_")
hdr.append(" * WeaponInfoUpdate AttackType registry, player_control.c:8306-8468).")
hdr.append(" * The engine's own arm law (func_8007E8C0, player_control.c:8193-8205):")
hdr.append(" *   for (i = 76; animInfos->playbackFunc != NULL; i++, animInfos++)")
hdr.append(" *       HARRY_BASE_ANIM_INFOS[i] = g_MapOverlayHdr.harryMapAnimInfos[i-76];")
hdr.append(" * i.e. the CURRENT map's rows are copied at [76+i] at every map load.")
hdr.append(" * Registry key = the map ANM FILE the overlay loads (e_MapIdx position i")
hdr.append(" * -> FILE enum 60+i; the specials HBM6_S4B/S4C/HBM7_SLS are the")
hdr.append(" * drivers' direct Fs_QueueStartRead loads into the same FS_BUFFER_4).")
hdr.append(" * %d overlays, %d registry files, %d weapon rows / %d weapon registry rows."
           % (len(tables), len(registry), len(weapon_rows), len(WEAPON_FILE_BINDINGS)))
hdr.append(" * W217-E1: overflowed Q12(k) literals — BOTH spellings — are")
hdr.append(" * INT-wrap folds in the decomp (fixed_point.h:30-31 TO_FIXED, PS1")
hdr.append(" * gcc 32-bit wrap; ROM-proven from the VIN BINs): the reverse-play")
hdr.append(" * rates fold Q12(1048575)=Q12(-1.0f), Q12(1048566)=Q12(-10.0f),")
hdr.append(" * Q12(1048568)=Q12(-8.0f), Q12(1048564)=Q12(-12.0f) — the int forms")
hdr.append(" * (map1_s03_anim_info.c:42/:46/:50, map7_s01:36, map7_s02:42) and the")
hdr.append(" * float forms (map1_s02_anim_info.c:42/:44) — emitted WRAPPED.")
hdr.append(" * Regenerate: SH1_DECOMP=<decomp> python3 tools/gen_map_anim_infos.py")
hdr.append(" */")
hdr.append("#ifndef SH1_ANM_MAP_INFOS_H")
hdr.append("#define SH1_ANM_MAP_INFOS_H")
hdr.append("")
hdr.append("typedef struct { const char *file; const AnmInfo *rows; int count; } AnmMapInfoTable;")
hdr.append("")
for ov in sorted(tables):
    sym, rows = tables[ov]
    hdr.append("/* %s (%s) — %d rows */" % (ov, sym, len(rows)))
    hdr.append("static const AnmInfo MI_%s[] = {" % ov)
    for r in rows:
        hdr.append("    " + r)
    hdr.append("};")
    hdr.append("")
hdr.append("/* file -> the overlay's table (the engine's harryMapAnimInfos binding) */")
hdr.append("static const AnmMapInfoTable g_mapAnimInfoTables[] = {")
for f in sorted(registry):
    ov = registry[f]
    hdr.append("    { \"%s\", MI_%s, %d }," % (f, ov, len(tables[ov][1])))
hdr.append("};")
hdr.append("#define SH1_ANM_MAP_TABLES_MAX %d" % len(registry))
hdr.append("")
hdr.append("/* ------------------------------------------------------------------")
hdr.append(" * W135-A3: THE WEAPON REGION (statuses 56..75, kf 568..675 — the")
hdr.append(" * FS_BUFFER_12 block). HARRY_WEAPON_ANIM_INFOS[] below is the VERBATIM")
hdr.append(" * 150-row table (weapon_anim_data.c:17-189); the registry binds each")
hdr.append(" * AttackType to its HB_WEP file (the Fs_QueueStartRead(FILE_ANM_")
hdr.append(" * HB_WEP*_ANM, FS_BUFFER_12) sites, player_control.c:8427-8464) and")
hdr.append(" * its row offset (the switch's relAnimInfoIdx, :8323-8406). The arm")
hdr.append(" * law (GameFs_WeaponInfoUpdate, :8409-8412, VERBATIM): the equipped")
hdr.append(" * weapon's 20 rows are copied into HARRY_BASE_ANIM_INFOS[56..75] —")
hdr.append(" *   for (i = 56; i < 76; i++)")
hdr.append(" *       HARRY_BASE_ANIM_INFOS[i] = HARRY_WEAPON_ANIM_INFOS[(i-56)+relAnimInfoIdx];")
hdr.append(" * (the copy always takes 20 rows — the shorter sets bleed into the next")
hdr.append(" * weapon's rows, the decomp's own note weapon_anim_data.c:12-14; the")
hdr.append(" * LAST two slots of HyperBlaster's copy read past the table end — the")
hdr.append(" * decomp's own @bug :15 — the port leaves them at their prior rows)")
hdr.append(" * and the weapon's keyframes sit at global kf 568..675 (FS_BUFFER_12 =")
hdr.append(" * FS_BUFFER_0 + 89012, fs_queue.h:23 — the first row past HB_BASE's")
hdr.append(" * own 568 rows; the region ends at FS_BUFFER_4's 676). 'count' = the")
hdr.append(" * weapon's OWN authored rows (the section's extent in the table). */")
hdr.append("static const AnmInfo MI_WEAPON_INFOS[] = {")
for si, r in enumerate(weapon_rows):
    atk = [a for a, off in sections if off == si]
    if atk:
        hdr.append("    /* %s — rows %d..%d (relAnimInfoIdx %d) */"
                   % (atk[0], si, si + weapon_own[atk[0]][1] - 1, si))
    hdr.append("    " + r)
hdr.append("};")
hdr.append("typedef struct { const char *attack; const char *file; const AnmInfo *rows;")
hdr.append("                 int rowOffset; int count; } AnmWeaponInfoTable;")
hdr.append("/* AttackType -> (HB_WEP file, row offset, own rows) — GameFs_WeaponInfoUpdate's")
hdr.append(" * switch (player_control.c:8323-8406) + the FS_BUFFER_12 read sites (:8427-8464) */")
hdr.append("static const AnmWeaponInfoTable g_weaponAnimInfoTables[] = {")
for atk, stem in WEAPON_FILE_BINDINGS:
    off, cnt = weapon_own[atk]
    hdr.append("    { \"%s\", \"%s.ANM\", &MI_WEAPON_INFOS[%d], %d, %d },"
               % (atk, stem, off, off, cnt))
hdr.append("};")
hdr.append("#define SH1_ANM_WEAPON_TABLES_MAX %d" % len(WEAPON_FILE_BINDINGS))
hdr.append("#define SH1_ANM_WEAPON_ROWS_MAX %d" % len(weapon_rows))
hdr.append("#define SH1_ANM_WEAPON_KF_BASE 568   /* FS_BUFFER_12 - FS_BUFFER_0 = 89012 =")
hdr.append("                                    * dataOffset + 568*kfDataSize (fs_queue.h:23,")
hdr.append("                                    * the A3 §3.2 weapon boundary derivation) */")
hdr.append("#define SH1_ANM_WEAPON_KF_END 676     /* FS_BUFFER_4's map boundary — the region's")
hdr.append("                                    * 108-row extent (fs_queue.h:24) */")
hdr.append("#endif")

with open(OUT, "w") as f:
    f.write("\n".join(hdr) + "\n")
_log_setup(sys.argv[1:])
log.info("wrote %s: %d overlays, %d registry files, %d weapon rows "
         "(%d weapon registry rows)", OUT, len(tables), len(registry),
         len(weapon_rows), len(WEAPON_FILE_BINDINGS))
for f in sorted(registry)[:8]:
    log.debug("%-16s -> %s (%d rows)", f, registry[f],
              len(tables[registry[f]][1]))
for atk, stem in WEAPON_FILE_BINDINGS:
    off, cnt = weapon_own[atk]
    log.debug("WEAPON %-26s -> %-12s rows %3d..%3d (%d own)", atk,
              stem + ".ANM", off, off + cnt - 1, cnt)
