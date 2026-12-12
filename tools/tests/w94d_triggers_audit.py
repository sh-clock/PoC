#!/usr/bin/env python3
"""w94d_triggers_audit.py — W94-D: the w89c4_triggers_audit.py RE-CREATION.

The collision triggers / speed zones / map points / map events / chara
spawns / map messages audit for today's 43-overlay / 60-room corpus.

Everything below is an INDEPENDENT re-derivation: the decomp parsers are
written fresh from the decomp sources (no gen_map_data.py import, no
map_data_table.json read by the derivation side), then compared against:

  (A) tools/map_data_table.json           — the generated data table
  (B) the 60 shipped GLBs (glbs_v33)      — every SERVED record, per room,
        through the room->overlay serving model (room_env_table.json's
        overlay+tag bind, the W93-E2 model: env.overlay ==
        room_env_table.overlay == the GLB mapData.overlay)
  (C) the ENGINE's own boot parse         — fog_poc <room>.glb --benchmark 1
        prints "mapData: <ov> [<tag>] N pts, M ct, K ev, S spawns (I inst),
        Z zones" (sh1_main.c:3268-3271); every room's line is checked
  (D) the ENGINE's numeric consumption     — the packed forms the engine
        builds (sh1x_ct_pack / the s_EventData w8/w4 words / the map point
        @4 u32 / Q8_ANGLE / the q11_4 zones; src/sh1_mapdata.c) mirrored in
        Python and verified LOSSLESS for every record + the engine's enum
        resolver tables vs the decomp enums (e_CharaId, e_PaperMapIdx,
        e_EventTriggerType, ... — a wrong value would corrupt the engine
        state silently)
  (E) the engine's READ PATH              — every consumed JSON key must
        appear in the actual read code (mapMessages/bgm are DATA ONLY by
        the W89c4 charter: no consumer, asserted)
  (S) adversarial: 0-trigger overlays, shared overlays, INT16/bitfield
        edges, duplicate point ids, the un-indexed NO_STAGE rows.

Ground truth (all citations verified against this checkout):
  - s_MapPoint2d        include/bodyprog/map/map.h:365-376   (12 B)
  - s_EventData         include/bodyprog/map/map.h:379-395   (12 B)
  - s_SpawnInfo         include/bodyprog/map/map.h:417-426   (12 B)
  - s_MapOverlayHdr     include/bodyprog/map/map.h:432-556   (.mapPoints :444,
                        .mapEventFuncs :451, .mapEvents :452, .mapMessages
                        :457, .bgmEvent/.bgmCmd/.ambienceIdx :439-441,
                        .charaGroupIds :552, .charaSpawnInfos[2][16] :553)
  - s_CollisionTrigger  include/bodyprog/collision/trigger.h:34-43 (4 B)
  - s_SpeedZone         include/bodyprog/map/map.h:260-269
  - s_MapInfo/MAP_INFOS src/bodyprog/sys/map_info.c:403-532
  - TO_FIXED/Q8_CLAMPED include/bodyprog/math/fixed_point.h:30-31/:303-304 (Q8_CLAMPED), :462-463 (Q8_ANGLE)
  - MAP_MSG(n) == n on NTSC (every include/maps/mapN/mapN_sMM.h defines it
    identity for VERSION_REGION_IS(NTSC), e.g. map0_s00.h:28-34,
    map1_s00.h:15-20); local `#define MAP_MSG_*` in map_events.c resolve
    through their NTSC branch.
  - the VER_USA census: include/decomp/version.h:47-53,60-64 (VERSION_DATE
    990210, NTSC, ENG).

Exit 0 = all checks PASS. --json PATH writes the machine table.
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DECOMP = "/home/z/repos/silent-hill-decomp"
DEFAULT_POC = REPO

PASS, FAIL = 0, 0
FAILURES = []


def check(cid, ok, detail=""):
    """One audit check. Returns ok (for chaining)."""
    global PASS, FAIL
    PARTS[cid.split("/", 1)[0] if "/" in cid else cid] = \
        PARTS.get(cid.split("/", 1)[0] if "/" in cid else cid, 0) + 1
    if ok:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append(f"{cid}: {detail}")
        if len(FAILURES) <= 40:
            print(f"  FAIL {cid}: {detail}")
    return ok


PARTS = {}


# ======================================================================
# the VER_USA census (include/decomp/version.h:47-53, 60-64)
# ======================================================================
USA_DATE = 990210
_VERSION_DATES = {"PROTO_981216": 981216, "PROTO_990107": 990107,
                  "JAP0": 990126, "USA": 990210, "JAP1": 990602,
                  "EUR": 990607, "JAP2": 990616}


def usa_cond(cond):
    """Evaluate one decomp version conditional for the VER_USA build
    (SLUS-00707: NTSC, ENG, 990210 — version.h:50-53)."""
    cond = re.sub(r"//.*", "", cond).strip()
    cond = re.sub(r"VERSION_REGION_IS\((\w+)\)",
                  lambda m: "True" if m.group(1) == "NTSC" else "False", cond)
    cond = re.sub(r"VERSION_IS\((\w+)\)",
                  lambda m: "True" if m.group(1) == "USA" else "False", cond)
    cond = re.sub(r"VERSION_EQUAL_OR_NEWER\((\w+)\)",
                  lambda m: "True" if USA_DATE >= _VERSION_DATES[m.group(1)]
                  else "False", cond)
    cond = re.sub(r"VERSION_EQUAL_OR_OLDER\((\w+)\)",
                  lambda m: "True" if USA_DATE <= _VERSION_DATES[m.group(1)]
                  else "False", cond)
    cond = re.sub(r"LANGUAGE_IS\((\w+)\)",
                  lambda m: "True" if m.group(1) == "ENG" else "False", cond)
    cond = re.sub(r"defined\((\w+)\)",
                  lambda m: "True" if m.group(1) in
                  ("VER_USA", "VERSION_NTSC", "LANG_ENG") else "False", cond)
    py = cond.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"!(?!=)", " not ", py)
    return bool(eval(py, {"__builtins__": {}}, {}))


def preprocess_usa(text):
    """Drop the #if/#elif/#else lines the VER_USA build does not take."""
    out = []
    stack = []
    for line in text.splitlines():
        m = re.match(r"\s*#\s*(if|elif|else|endif)\b(.*)", line)
        if m:
            kw, rest = m.group(1), m.group(2)
            if kw == "if":
                parent = stack[-1][2] if stack else True
                cond = usa_cond(rest)
                stack.append([parent, cond, parent and cond])
            elif kw == "elif":
                parent, taken, _ = stack[-1]
                cond = usa_cond(rest)
                stack[-1][2] = parent and not taken and cond
                stack[-1][1] = taken or cond
            elif kw == "else":
                parent, taken, _ = stack[-1]
                stack[-1][2] = parent and not taken
                stack[-1][1] = True
            else:
                stack.pop()
            continue
        if all(f[2] for f in stack):
            out.append(line)
    return "\n".join(out)


# ======================================================================
# the fixed-point arithmetic, EXACTLY as the decomp computes it
# (include/bodyprog/math/fixed_point.h: TO_FIXED = (q)(x * 2^shift) with
#  x a FLOAT literal — the multiply is single-precision, the cast
#  truncates toward zero; Q8_CLAMPED = CLAMP(Q8(x), 0, 255))
# ======================================================================
def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def q12_c(lit):
    """The value the DECOMP's compiler puts in the word for Q12(<lit>f):
    float32(lit) * 4096 computed in float, truncated toward zero."""
    prod = f32(f32(lit) * 4096.0)
    return int(prod)  # trunc toward 0


def q8_angle_c(lit):
    """Q8_ANGLE(deg) = (q0_8)CLAMP(TO_FIXED(deg / 360.0f, 8), 0, 255)
    (fixed_point.h:455-463) — the division AND the multiply in float."""
    v = int(f32(f32(lit) / 360.0 * 256.0))  # trunc toward 0
    return min(max(v, 0), 255)


def q4_m(lit):
    """Q4(x) -> the meters float the table emits (gen q4: the q11_4 word
    TO_FIXED-truncated, then /16). All shipped zone literals are exact
    multiples of 1/16 so the float path == the decimal."""
    word = int(f32(f32(lit) * 16.0))
    return word / 16.0


# ======================================================================
# PART 1 — THE INDEPENDENT DERIVATION (fresh parsers, decomp only)
# ======================================================================

def derive_speed_zones(mi_text):
    """SPEED_ZONES_XX[] (map_info.c) + the MAP_INFOS[tag] binding
    (s_SpeedZone: type s8, minX/maxX/minZ/maxZ q11_4 — map.h:260-269;
    the NO_VALUE terminator rows are dropped, draw.c:158 `while
    (curZone->type != NO_VALUE)`)."""
    tables, term = {}, {}
    for m in re.finditer(r"SPEED_ZONES_(\w+)\[\]\s*=\s*\{(.*?)\n\};",
                         mi_text, re.S):
        tag, body = m.group(1), m.group(2)
        zones, n_term = [], 0
        for rec in re.finditer(r"\{\s*([^{}]*?)\}", body, re.S):
            fields = [f.strip() for f in rec.group(1).split(",")]
            if len(fields) < 5 or "NO_VALUE" in fields[0]:
                n_term += 1
                continue
            zones.append({
                "type": fields[0].replace("SpeedZoneType_", ""),
                "minX": q4_m(_q4_literal(fields[1])),
                "maxX": q4_m(_q4_literal(fields[2])),
                "minZ": q4_m(_q4_literal(fields[3])),
                "maxZ": q4_m(_q4_literal(fields[4])),
            })
        tables[tag] = zones
        term[tag] = n_term
    binding = {}
    for m in re.finditer(r"\{\s*[^{}]*?\"(\w+)\",[^{}]*?SPEED_ZONES_(\w+)\s*\}",
                         mi_text, re.S):
        binding.setdefault(m.group(1), m.group(2))
    return tables, term, binding


def _q4_literal(tok):
    tok = tok.strip()
    m = re.fullmatch(r"Q4\((-?[\d.]+)f?\)", tok)
    if not m:
        raise SystemExit(f"unparsable Q4 zone literal: {tok!r}")
    return float(m.group(1))


def q12_src(lit, op=None, delta=0):
    """The decomp word an initializer `Q12(<lit>f) [<op> <delta>]` compiles
    to: TO_FIXED (fixed_point.h:30-31) — (s32)(float_lit * (1 << 12)), the
    multiply SINGLE precision (float * int -> float), the cast truncating
    toward 0; then the integer tail (the two map2_s00 @hack records,
    map_points.h:820/827 — "@hack Needs -1 to match")."""
    w = int(f32(f32(lit) * 4096.0))
    if op == "+":
        w += delta
    elif op == "-":
        w -= delta
    return w


def derive_map_points(path):
    """s_MapPoint2d records (map.h:365-376): positionX/positionZ = the
    Q12(...) meters literals; paperMapIdx (e_PaperMapIdx, map.h:74-101);
    field_4_5 (the 0x4+5:4 id bitfield, map.h:369); loadingScreenId
    (e_LoadingScreenId, game_boot.h:6-11, map.h:370); triggerParam0/1
    (the verbatim ints, map.h:372-373). Only the fields WRITTEN in the C
    initializer are emitted (absent == the C zero-initializer).
    positionX/positionZ emit the SOURCE decimal for plain literals and
    the resulting meters (decomp word / 4096) + the source expression in
    positionXExpr/positionZExpr for the @hack records whose initializer
    carries an integer tail (map2_s00/map_points.h:820/827) — the same
    rule as gen_map_data.py. The parallel `words` list carries the
    DECOMP-SOURCE q19_12 word of every position (for the D-part
    pack-parity: the served decimal must repack to the source word)."""
    pts, words = [], []
    for rec in re.finditer(r"\{(.*?)\}", open(path).read(), re.S):
        body = rec.group(1)
        if "positionX" not in body:
            continue
        d = {}
        w = {}
        for k in ("X", "Z"):
            m = re.search(r"\.position" + k + r"\s*=\s*Q12\(\s*(-?[\d.]+)f?\s*\)"
                          r"\s*(?:([-+])\s*(\d+)\s*)?", body)
            if not m:
                continue
            lit = float(m.group(1))
            word = q12_src(lit, m.group(2), int(m.group(3)) if m.group(3) else 0)
            w[k.lower()] = word
            key = "position" + k
            if m.group(2):
                d[key] = word / 4096.0
                d[key + "Expr"] = "Q12(%sf) %s %s" % (
                    m.group(1), m.group(2), m.group(3))
            else:
                d[key] = lit
        m = re.search(r"\.paperMapIdx\s*=\s*PaperMapIdx_(\w+)", body)
        if m:
            d["paperMapIdx"] = m.group(1)
        m = re.search(r"\.field_4_5\s*=\s*(-?\d+)", body)
        if m:
            d["field_4_5"] = int(m.group(1))
        m = re.search(r"\.loadingScreenId\s*=\s*LoadingScreenId_(\w+)", body)
        if m:
            d["loadingScreenId"] = m.group(1)
        for k in ("triggerParam0", "triggerParam1"):
            m = re.search(r"\." + k + r"\s*=\s*(-?\d+)", body)
            if m:
                d[k] = int(m.group(1))
        if "positionX" in d and "positionZ" in d:
            pts.append(d)
            words.append(w)
    return pts, words


def derive_collision_triggers(path):
    """s_CollisionTrigger records (trigger.h:34-43): the 5 verbatim ints;
    the .isEndOfArray terminator record is DROPPED (the engine's own walk
    breaks on it — collision.c:57)."""
    out, n_term = [], 0
    for rec in re.finditer(r"\{(.*?)\}", open(path).read(), re.S):
        body = rec.group(1)
        if "isEndOfArray" in body:
            n_term += 1
            continue
        d = {}
        for k in ("positionX", "positionZ", "sizeX", "sizeZ", "height"):
            m = re.search(r"\." + k + r"\s*=\s*(-?\d+)", body)
            if m:
                d[k] = int(m.group(1))
        if "positionX" in d:
            out.append(d)
    return out, n_term


def derive_map_event_funcs(header_path):
    """g_MapEventFuncs[] (header.c; g_MapOverlayHdr.mapEventFuncs,
    map.h:451): names in table order, None for NULL; the /* N */ index
    comments must equal the table position (asserted — parse fails
    loudly otherwise, the same census rule as the generator)."""
    m = re.search(r"g_MapEventFuncs\[\]\)\s*\(\s*\)\s*=\s*\{(.*?)\n\};",
                  open(header_path).read(), re.S)
    if not m:
        raise SystemExit(f"{header_path}: g_MapEventFuncs[] not found")
    funcs = []
    for em in re.finditer(
            r"^\s*(?:/\*\s*(\d+)\s*\*/\s*)?(NULL|[A-Za-z_][A-Za-z0-9_]*)"
            r"\s*,?\s*(?://.*)?$", m.group(1), re.M):
        if em.group(1) is not None and int(em.group(1)) != len(funcs):
            raise SystemExit(f"{header_path}: g_MapEventFuncs index comment "
                             f"{em.group(1)} != position {len(funcs)}")
        funcs.append(None if em.group(2) == "NULL" else em.group(2))
    return funcs


_EVENT_FIELDS = ("idx", "requiredFlag", "completeFlag", "triggerType",
                "activationType", "mapPointIdx", "requiredItemId", "sysState",
                "eventParam", "eventParamExpr", "eventFunc",
                "transitionFlags", "sfxPairIdx", "setCameraRail", "mapIdx")


def derive_map_events(path, funcs):
    """s_EventData MAP_EVENTS[] (map.h:379-395), VER_USA branch, table
    order, the closing EventTriggerType_EndOfArray record KEPT (the
    engine's scan breaks on it, events_main.c:67). eventParam: a plain
    int, MAP_MSG(n) (== n on NTSC — every mapN_sMM.h defines it identity
    for VERSION_REGION_IS(NTSC)) or a local `#define MAP_MSG_*`
    (map_events.c) resolving to either. DERIVED eventFunc =
    funcs[eventParam] for SysState_EventCallback only
    (game_sys_states.c:806-813)."""
    pp = preprocess_usa(open(path).read())
    defs = dict(re.findall(r"^\s*#\s*define\s+(MAP_MSG_\w+)\s+(.+?)\s*$",
                           pp, re.M))
    events = []
    comments = []
    for rec in re.finditer(r"\{(.*?)\}", pp, re.S):
        body = rec.group(1)
        if ".triggerType" not in body:
            continue
        d = {"idx": len(events)}
        for fm in re.finditer(r"\.(\w+)\s*=\s*([^,\n]+?)\s*(?:,|$)",
                              body, re.M):
            k, v = fm.group(1), fm.group(2).strip()
            if k == "eventParam":
                t = v
                for _ in range(4):
                    m2 = re.fullmatch(r"MAP_MSG\(\s*(-?\d+)\s*\)", t)
                    if m2:
                        t = m2.group(1)
                        break
                    if t in defs:
                        t = defs[t].strip()
                        continue
                    break
                if re.fullmatch(r"-?\d+", t):
                    d[k] = int(t)
                    if not re.fullmatch(r"-?\d+", v):
                        d["eventParamExpr"] = v
                else:
                    d[k] = v   # unresolvable token: kept verbatim
            elif re.fullmatch(r"-?\d+", v):
                d[k] = int(v)
            elif k == "setCameraRail":
                d[k] = True if v == "true" else v
            else:
                d[k] = v
        if d.get("sysState") == "SysState_EventCallback":
            p = d.get("eventParam", 0)
            if isinstance(p, int) and 0 <= p < len(funcs):
                d["eventFunc"] = funcs[p]
        events.append({k: d[k] for k in _EVENT_FIELDS if k in d})
        comments.append(len(events) - 1)
    # the // [N] index comments must match the record order
    cm = [int(c) for c in re.findall(r"^\s*// \[(\d+)\]", pp, re.M)]
    if cm and cm != comments:
        raise SystemExit(f"{path}: // [N] comments {cm} != records {comments}")
    declared = re.search(r"s_EventData\s+MAP_EVENTS\[(\d*)\]", pp)
    if declared and int(declared.group(1)) != len(events):
        raise SystemExit(f"{path}: MAP_EVENTS[{declared.group(1)}] declares "
                         f"{declared.group(1)} but {len(events)} parsed")
    return events


def derive_chara_group_ids(header_path):
    """g_MapOverlayHdr.charaGroupIds (header.c, map.h:552): the e_CharaId
    list (CHARA_GROUP_COUNT = 4, chara.h:16)."""
    m = re.search(r"\.charaGroupIds\s*=\s*\{([^}]*)\}",
                  open(header_path).read())
    return re.findall(r"Chara_\w+", m.group(1)) if m else []


def derive_chara_spawns(path, group_ids):
    """s_SpawnInfo charaSpawnInfos[2][16] (map.h:417-426, :553) — the
    positional initializer { Q12(x), Chara_Id, Q8_ANGLE(deg), flags,
    GameDifficulty_, Q12(z) } flattened with group (the [2] row) and idx
    (the [16] slot). rotationYQ8 = the decomp's stored q0_8 word
    (Q8_CLAMPED, fixed_point.h:455-463). charaIdEffective = charaId, else
    charaGroupIds[group] for Chara_None (npc_main.c:131-139: i < 16 ->
    groupCharaId0 else groupCharaId1 — group == i / 16)."""
    text = re.sub(r"//[^\n]*", "", open(path).read())
    spawns = []
    group, slot, depth, buf = -1, 0, 0, []
    for ch in text:
        if ch == "{":
            depth += 1
            if depth == 1:
                group, slot = group + 1, 0
            elif depth == 2:
                buf = []
            continue
        if ch == "}":
            if depth == 2:
                rec = "{" + "".join(buf).strip() + "}"
                m = re.fullmatch(
                    r"\{\s*Q12\(\s*(-?[\d.]+)f?\s*\)\s*,\s*(Chara_\w+)\s*,"
                    r"\s*Q8_ANGLE\(\s*(-?[\d.]+)f?\s*\)\s*,\s*(-?\d+)\s*,"
                    r"\s*(GameDifficulty_\w+)\s*,\s*Q12\(\s*(-?[\d.]+)f?"
                    r"\s*\)\s*\}", rec, re.S)
                if m:
                    cid = m.group(2)
                    d = {"group": group, "idx": slot,
                         "positionX": float(m.group(1)), "charaId": cid,
                         "rotationY": float(m.group(3)),
                         "rotationYQ8": q8_angle_c(float(m.group(3))),
                         "flags": int(m.group(4)),
                         "gameDifficultyMin": m.group(5),
                         "positionZ": float(m.group(6))}
                    eff = cid if cid != "Chara_None" else \
                        (group_ids[group] if group < len(group_ids) else None)
                    if eff and eff != "Chara_None":
                        d["charaIdEffective"] = eff
                    spawns.append(d)
                elif rec.strip() != "{}":
                    raise SystemExit(f"{path}: unparsable spawn record "
                                     f"{rec!r}")
                slot += 1
            depth -= 1
            continue
        if depth == 2:
            buf.append(ch)
    return spawns


def derive_map_messages_common(decomp):
    """The shared block (idx 0-14) EVERY overlay's MAP_MESSAGES[] begins
    with: include/maps/common/shared/map_msg_common.inc, NTSC branch,
    `text` = the raw C string literal as written."""
    path = os.path.join(decomp, "include/maps/common/shared/map_msg_common.inc")
    pp = preprocess_usa(open(path).read())
    return [{"idx": int(m.group(1)), "text": m.group(2)}
            for m in re.finditer(r'/\*\s*(\d+)\s*\*/\s*"((?:[^"\\]|\\.)*)"',
                                 pp)]


def derive_map_messages(c_path, common, decomp):
    """The overlay's MAP_MESSAGES[]: the shared 0-14 block + the
    overlay's own rows keyed by the `/* N */` index comments (the index
    the engine addresses the message by — MAP_EVENTS[] eventParam /
    MapMessage_Show(n)). map0_s00's local `#include "map_msgs.inc"`
    resolves inside the overlay dir (that file itself re-includes the
    shared block first). A row WITHOUT an index comment carries none —
    the documented emission rule (the trailing NO_STAGE debug rows of
    map2_s03/map4_s00/map4_s06/map6_s05 and every non-NTSC branch)."""
    text = open(c_path).read()
    m = re.search(r"MAP_MESSAGES\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise SystemExit(f"{c_path}: MAP_MESSAGES[] not found")
    body = preprocess_usa(m.group(1))
    for im in re.finditer(r'#\s*include\s+"([^"]+)"', body):
        if "map_msg_common" in im.group(1):
            continue
        inc = os.path.join(os.path.dirname(c_path), im.group(1))
        if os.path.isfile(inc):
            body = preprocess_usa(open(inc).read())
            break
    rows = list(common)
    for mm in re.finditer(r'/\*\s*(\d+)\s*\*/\s*"((?:[^"\\]|\\.)*)"', body):
        idx = int(mm.group(1))
        if idx < len(common):
            raise SystemExit(f"{c_path}: own row {idx} overlaps shared block")
        rows.append({"idx": idx, "text": mm.group(2)})
    return rows


def derive_bgm(header_path):
    """header.c's g_MapOverlayHdr BGM/ambience fields (map.h:439-441):
    .bgmEvent (the room BGM init func), .bgmCmd (e_BgmCmd member),
    .ambienceIdx (the g_AmbienceTaskLoadCmds index). DATA ONLY."""
    text = open(header_path).read()
    d = {}
    m = re.search(r"\.bgmEvent\s*=\s*(\w+)", text)
    if m:
        d["bgmEvent"] = m.group(1)
    m = re.search(r"\.bgmCmd\s*=\s*(BgmCmd_\w+)", text)
    if m:
        d["bgmCmd"] = m.group(1)
    m = re.search(r"\.ambienceIdx\s*=\s*(-?\d+)", text)
    if m:
        d["ambienceIdx"] = int(m.group(1))
    return d or None


def derive_runtime_notes(ov_dir):
    """The two runtime-table overlays (documented in the table's `notes`):
    (1) charaSpawns REPLACED at runtime — `memcpy(g_MapOverlayHdr.
    charaSpawnInfos, <sym>[idx]` in the overlay's own map code (the sym
    is extern-only in the decomp, so its records are not derivable);
    (2) charaGroupIds WRITTEN at runtime — `g_MapOverlayHdr.
    charaGroupIds[N] = Chara_X`. Both cited file:line."""
    code = ""
    for cf in sorted(os.listdir(ov_dir)):
        if not cf.endswith(".c") or cf == "map_events.c":
            continue
        for ln, line in enumerate(
                open(os.path.join(ov_dir, cf)).read().splitlines(), 1):
            code += f"{cf}:{ln}:{line}\n"
    notes = {}
    m = re.search(r"memcpy\(g_MapOverlayHdr\.charaSpawnInfos,\s*(\w+)\["
                  r"(\w+)\]", code)
    if m:
        where = ":".join(code[:m.start()].split("\n")[-1].split(":")[:2])
        notes["spawnsSwap"] = (m.group(1), m.group(2), where)
    writes = []
    for wm in re.finditer(r"g_MapOverlayHdr\.charaGroupIds\[(\d+)\]\s*=\s*"
                          r"(Chara_\w+)", code):
        where = ":".join(code[:wm.start()].split("\n")[-1].split(":")[:2])
        writes.append((int(wm.group(1)), wm.group(2), where))
    if writes:
        notes["groupWrites"] = writes
    return notes


def derive(decomp):
    """The full 43-overlay derivation from the decomp sources."""
    maps_dir = os.path.join(decomp, "src/maps")
    mi = open(os.path.join(decomp, "src/bodyprog/sys/map_info.c")).read()
    sz_tables, sz_term, sz_binding = derive_speed_zones(mi)
    common = derive_map_messages_common(decomp)
    overlays = {}
    for d in sorted(os.listdir(maps_dir)):
        dd = os.path.join(maps_dir, d)
        if not (d.startswith("map") and os.path.isdir(dd)):
            continue
        def first(*names):
            for n in names:
                p = os.path.join(dd, n)
                if os.path.isfile(p):
                    return p
            return None
        points_path = first("map_points.h", "map_points.inc")
        if not points_path:
            continue
        header = os.path.join(dd, "header.c")
        funcs = derive_map_event_funcs(header)
        events_path = first("map_events.c", "map_events.h")
        events = derive_map_events(events_path, funcs) if events_path else []
        gids = derive_chara_group_ids(header)
        spawns_path = first("chara_spawns.h", "chara_spawns.inc")
        spawns = derive_chara_spawns(spawns_path, gids) if spawns_path else []
        msg_c = None
        for cf in sorted(os.listdir(dd)):
            if cf.endswith(".c") and re.search(
                    r"MAP_MESSAGES\[\]\s*=\s*\{",
                    open(os.path.join(dd, cf)).read()):
                msg_c = os.path.join(dd, cf)
                break
        messages = derive_map_messages(msg_c, common, decomp) \
            if msg_c else list(common)
        ct_path = first("collision_triggers.h", "collision_triggers.inc")
        cts, ct_term = derive_collision_triggers(ct_path)
        pts, pt_words = derive_map_points(points_path)
        overlays[d.upper()] = {
            "mapPoints": pts, "mapPointWords": pt_words,
            "collisionTriggers": cts, "collisionTriggerTerminators": ct_term,
            "mapEventFuncs": funcs, "mapEvents": events,
            "charaGroupIds": gids, "charaSpawns": spawns,
            "mapMessages": messages, "bgm": derive_bgm(header),
            "runtimeNotes": derive_runtime_notes(dd),
        }
    return overlays, sz_tables, sz_term, sz_binding, common


# ======================================================================
# PART 2 — the comparisons
# ======================================================================

def audit_table(table, der, sz_tables, sz_term, sz_binding, common, decomp):
    """(A) tools/map_data_table.json vs the derivation — per FIELD."""
    t_ovs = table.get("overlays", {})
    check("A/overlay-count", len(t_ovs) == len(der),
          f"table {len(t_ovs)} overlays vs derived {len(der)}")
    check("A/schema", table.get("schema") == "SH1X-MAPDATA"
          and table.get("version") == 3,
          f"schema {table.get('schema')} v{table.get('version')}")

    # ---- speed zones (map_info.c; s_SpeedZone map.h:260-269) ----------
    tags = table.get("speedZones", {})
    check("A/speedZones/tag-set", set(tags) == set(sz_binding),
          f"table tags {sorted(tags)} vs MAP_INFOS {sorted(sz_binding)}")
    for tag, tbl in sorted(sz_binding.items()):
        der_z = sz_tables[tbl]
        t_z = tags.get(tag, [])
        check(f"A/speedZones/{tag}/count", len(t_z) == len(der_z),
              f"{tag}: table {len(t_z)} vs derived {len(der_z)}")
        for i, z in enumerate(der_z):
            for f in ("type", "minX", "maxX", "minZ", "maxZ"):
                tv = t_z[i].get(f) if i < len(t_z) else None
                check(f"A/speedZones/{tag}/{i}/{f}",
                      i < len(t_z) and tv == z[f],
                      f"{tag}[{i}].{f}: table {tv!r} vs decomp {z[f]!r}")
        check(f"A/speedZones/{tag}/terminator-dropped",
              sz_term.get(tbl, 0) == 1,
              f"SPEED_ZONES_{tbl}: {sz_term.get(tbl)} NO_VALUE rows")

    # ---- the per-overlay tables --------------------------------------
    for ov, d in sorted(der.items()):
        t = t_ovs.get(ov)
        if not check(f"A/{ov}/present", t is not None, "overlay missing"):
            continue
        # mapPoints — every record, every WRITTEN field (absent == C 0)
        dpts, tpts = d["mapPoints"], t.get("mapPoints", [])
        check(f"A/{ov}/mapPoints/count", len(tpts) == len(dpts),
              f"table {len(tpts)} vs decomp {len(dpts)}")
        for i, p in enumerate(dpts):
            tp = tpts[i] if i < len(tpts) else {}
            check(f"A/{ov}/mapPoints/{i}/fields", set(tp) == set(p),
                  f"field set {sorted(tp)} vs {sorted(p)}")
            for f, v in p.items():
                check(f"A/{ov}/mapPoints/{i}/{f}", tp.get(f) == v,
                      f".{f}: table {tp.get(f)!r} vs decomp {v!r}")
        # collisionTriggers — the 5 verbatim ints
        dct, tct = d["collisionTriggers"], t.get("collisionTriggers", [])
        check(f"A/{ov}/collisionTriggers/count", len(tct) == len(dct),
              f"table {len(tct)} vs decomp {len(dct)}")
        for i, c in enumerate(dct):
            tc = tct[i] if i < len(tct) else {}
            for f in ("positionX", "positionZ", "sizeX", "sizeZ", "height"):
                check(f"A/{ov}/collisionTriggers/{i}/{f}",
                      i < len(tct) and tc.get(f) == c[f],
                      f".{f}: table {tc.get(f) if i < len(tct) else None!r}"
                      f" vs decomp {c[f]!r}")
        check(f"A/{ov}/collisionTriggers/terminator-dropped",
              d["collisionTriggerTerminators"] == 1,
              f"{d['collisionTriggerTerminators']} terminator records")
        # mapEventFuncs — names + NULLs in table order
        dfn, tfn = d["mapEventFuncs"], t.get("mapEventFuncs", [])
        check(f"A/{ov}/mapEventFuncs/count", len(tfn) == len(dfn),
              f"table {len(tfn)} vs decomp {len(dfn)}")
        for i, fn in enumerate(dfn):
            tv = tfn[i] if i < len(tfn) else "<missing>"
            check(f"A/{ov}/mapEventFuncs/{i}",
                  i < len(tfn) and tv == fn,
                  f"[{i}]: table {tv!r} vs decomp {fn!r}")
        # mapEvents — every WRITTEN field + the derived eventFunc
        dev, tev = d["mapEvents"], t.get("mapEvents", [])
        check(f"A/{ov}/mapEvents/count", len(tev) == len(dev),
              f"table {len(tev)} vs decomp {len(dev)}")
        for i, e in enumerate(dev):
            te = tev[i] if i < len(tev) else {}
            check(f"A/{ov}/mapEvents/{i}/fields", set(te) == set(e),
                  f"field set {sorted(te)} vs {sorted(e)}")
            for f, v in e.items():
                check(f"A/{ov}/mapEvents/{i}/{f}", te.get(f) == v,
                      f".{f}: table {te.get(f)!r} vs decomp {v!r}")
        # charaGroupIds
        check(f"A/{ov}/charaGroupIds",
              t.get("charaGroupIds", []) == d["charaGroupIds"],
              f"table {t.get('charaGroupIds')} vs decomp {d['charaGroupIds']}")
        # charaSpawns — group/idx/pos/charaId/rotationY(+Q8 word)/flags/
        # difficulty/positionZ + the derived charaIdEffective
        dsp, tsp = d["charaSpawns"], t.get("charaSpawns", [])
        check(f"A/{ov}/charaSpawns/count", len(tsp) == len(dsp),
              f"table {len(tsp)} vs decomp {len(dsp)}")
        for i, s in enumerate(dsp):
            ts = tsp[i] if i < len(tsp) else {}
            check(f"A/{ov}/charaSpawns/{i}/fields", set(ts) == set(s),
                  f"field set {sorted(ts)} vs {sorted(s)}")
            for f, v in s.items():
                check(f"A/{ov}/charaSpawns/{i}/{f}", ts.get(f) == v,
                      f".{f}: table {ts.get(f)!r} vs decomp {v!r}")
        # mapMessages — idx + the raw literal text
        dms, tms = d["mapMessages"], t.get("mapMessages", [])
        check(f"A/{ov}/mapMessages/count", len(tms) == len(dms),
              f"table {len(tms)} vs decomp {len(dms)}")
        check(f"A/{ov}/mapMessages/shared-block",
              tms[:len(common)] == common,
              "the shared 0-14 block differs")
        for i, mrow in enumerate(dms):
            tm = tms[i] if i < len(tms) else {}
            check(f"A/{ov}/mapMessages/{i}/idx",
                  i < len(tms) and tm.get("idx") == mrow["idx"],
                  f"idx: table {tm.get('idx') if i < len(tms) else None}"
                  f" vs decomp {mrow['idx']}")
            check(f"A/{ov}/mapMessages/{i}/text",
                  i < len(tms) and tm.get("text") == mrow["text"],
                  f"text: table {tm.get('text') if i < len(tms) else None!r}"
                  f" vs decomp {mrow['text']!r}")
        # bgm — the header.c fields (DATA ONLY)
        check(f"A/{ov}/bgm", t.get("bgm") == d["bgm"],
              f"table {t.get('bgm')} vs decomp {d['bgm']}")
        # the src citations must exist in the decomp
        for tbl_name, rel in (t.get("src") or {}).items():
            check(f"A/{ov}/src/{tbl_name}",
                  os.path.isfile(os.path.join(decomp, rel)),
                  f"{rel} does not exist in the decomp")

    # ---- the runtime notes (the 2 documented overlays) ------------------
    t_notes = table.get("notes", {})
    der_notes = {ov: d["runtimeNotes"]
                 for ov, d in der.items() if d["runtimeNotes"]}
    check("A/notes/count", len(t_notes) == len(der_notes),
          f"table {len(t_notes)} notes vs derived {len(der_notes)}")
    for ov, n in der_notes.items():
        tn = t_notes.get(ov, "")
        if "spawnsSwap" in n:
            sym, idx, where = n["spawnsSwap"]
            ok = sym in tn and f"[{idx}]" in tn and where in tn
            check(f"A/notes/{ov}/spawnsSwap", ok, f"table note: {tn[:120]}")
        if "groupWrites" in n:
            ok = all(f"[{g}] = {c} ({w})" in tn
                     for g, c, w in n["groupWrites"])
            check(f"A/notes/{ov}/groupWrites", ok, f"table note: {tn[:120]}")
    check("A/excluded", not table.get("excluded"),
          f"unexpected excluded records: {table.get('excluded')}")


def glb_json(path):
    data = open(path, "rb").read()
    if data[:4] != b"glTF":
        raise SystemExit(f"{path}: not a GLB")
    clen = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20:20 + clen])


def audit_glbs(poc, table, der, sz_tables, sz_binding):
    """(B) the 60-room corpus (glbs_v33) — every SERVED record per room,
    through the room->overlay serving model (room_env_table.json)."""
    env = json.load(open(os.path.join(poc, "tools/room_env_table.json")))
    rooms = sorted(f[:-4] for f in os.listdir(os.path.join(poc, "glbs_v33"))
                   if f.endswith(".glb"))
    check("B/corpus-count", len(rooms) == 60, f"{len(rooms)} rooms")
    served = {ov: [] for ov in der}
    shared_overlays = {}
    for room in rooms:
        e = env.get(room.upper())
        if not check(f"B/{room}/env-bind", e is not None,
                     "no room_env_table row"):
            continue
        ov, tag = e.get("overlay"), e.get("tag")
        served.setdefault(ov, []).append(room)
        g = glb_json(os.path.join(poc, "glbs_v33", room + ".glb"))
        md = g.get("scenes", [{}])[0].get("extras", {}).get("SH1X", {}) \
            .get("mapData")
        if not check(f"B/{room}/mapData-present", md is not None,
                     "no SH1X.mapData in the GLB"):
            continue
        check(f"B/{room}/overlay", md.get("overlay") == ov,
              f"GLB {md.get('overlay')!r} vs served {ov!r}")
        check(f"B/{room}/mapType", md.get("mapType") == tag,
              f"GLB {md.get('mapType')!r} vs served {tag!r}")
        # every served section, record by record, against the DERIVED data
        # (not the table — an independent path to the same records)
        d = der[ov]
        for section in ("mapPoints", "collisionTriggers", "mapEventFuncs",
                        "mapEvents", "charaGroupIds", "charaSpawns",
                        "mapMessages"):
            gsec, dsec = md.get(section), d[section]
            n = len(dsec)
            check(f"B/{room}/{section}/count",
                  gsec is not None and len(gsec) == n,
                  f"GLB {len(gsec) if gsec is not None else None} vs "
                  f"decomp {n}")
            if gsec is None:
                continue
            for i, rec in enumerate(dsec):
                check(f"B/{room}/{section}/{i}",
                      i < len(gsec) and gsec[i] == rec,
                      f"GLB {gsec[i] if i < len(gsec) else None!r} vs "
                      f"decomp {rec!r}")
        # the speed zones ride the room's MAP TYPE table
        gz, dz = md.get("speedZones") or [], sz_tables[sz_binding[tag]]
        check(f"B/{room}/speedZones/count", len(gz) == len(dz),
              f"GLB {len(gz)} vs decomp {len(dz)}")
        for i, z in enumerate(dz):
            check(f"B/{room}/speedZones/{i}",
                  i < len(gz) and gz[i] == z,
                  f"GLB {gz[i] if i < len(gz) else None!r} vs decomp {z!r}")
        # bgm + the citations + the note
        check(f"B/{room}/bgm", md.get("bgm") == d["bgm"],
              f"GLB {md.get('bgm')!r} vs decomp {d['bgm']!r}")
        note = (table.get("notes") or {}).get(ov)
        if note:
            check(f"B/{room}/note", md.get("note") == note, "note mismatch")
        else:
            check(f"B/{room}/note-absent", "note" not in md,
                  "unexpected note in the GLB")
        shared_overlays.setdefault(ov, []).append(
            (room, json.dumps(md, sort_keys=True)))
    # S2: overlays shared by multiple rooms — every room's GLB mapData
    # must be IDENTICAL (the overlay data does not depend on the room)
    for ov, rows in sorted(shared_overlays.items()):
        if len(rows) > 1:
            base = rows[0][1]
            for room, blob in rows[1:]:
                check(f"S/shared/{ov}/{room}", blob == base,
                      f"mapData differs between the rooms sharing {ov}")
    return rooms, served


def audit_engine_boot(poc, rooms, der, sz_tables, sz_binding):
    """(C) the ENGINE's own parse — fog_poc <room>.glb --benchmark 1
    prints its mapData boot line (sh1_main.c:3266-3271); every room's
    line is compared with the derivation (overlay, tag, pts, ct, ev,
    spawns, inst, zones — inst = the live slots: flags != 0,
    npc_main.c:102)."""
    env = json.load(open(os.path.join(poc, "tools/room_env_table.json")))
    binp = os.path.join(poc, "fog_poc")
    if not os.path.isfile(binp):
        print("  (engine binary absent — build first: make -j2)")
        return
    for room in rooms:
        e = env[room.upper()]
        d = der[e["overlay"]]
        p = subprocess.run([binp, "--glb",
                            os.path.join(poc, "glbs_v33", room + ".glb"),
                            "--benchmark", "1"],
                           capture_output=True, text=True, timeout=120,
                           cwd=poc)
        line = re.search(r"mapData: (\S+) \[(\S+)\] (\d+) pts, (\d+) ct, "
                         r"(\d+) ev, (\d+) spawns \((\d+) inst\), "
                         r"(\d+) zones", p.stdout)
        if not check(f"C/{room}/boot-line", line is not None,
                     f"no mapData line (rc={p.returncode}): "
                     f"{p.stdout[-200:]!r} {p.stderr[-200:]!r}"):
            continue
        ov, tag, pts, ct, ev, sp, inst, zn = line.groups()
        n_inst = sum(1 for s in d["charaSpawns"] if s["flags"] != 0)
        check(f"C/{room}/overlay", ov == e["overlay"],
              f"engine {ov!r} vs served {e['overlay']!r}")
        check(f"C/{room}/tag", tag == e["tag"],
              f"engine {tag!r} vs served {e['tag']!r}")
        check(f"C/{room}/pts", int(pts) == len(d["mapPoints"]),
              f"engine {pts} vs decomp {len(d['mapPoints'])}")
        check(f"C/{room}/ct", int(ct) == len(d["collisionTriggers"]),
              f"engine {ct} vs decomp {len(d['collisionTriggers'])}")
        check(f"C/{room}/ev", int(ev) == len(d["mapEvents"]),
              f"engine {ev} vs decomp {len(d['mapEvents'])}")
        check(f"C/{room}/spawns", int(sp) == len(d["charaSpawns"]),
              f"engine {sp} vs decomp {len(d['charaSpawns'])}")
        check(f"C/{room}/inst", int(inst) == n_inst,
              f"engine {inst} vs derived {n_inst} live flags!=0 slots")
        check(f"C/{room}/zones",
              int(zn) == len(sz_tables[sz_binding[e["tag"]]]),
              f"engine {zn} vs decomp "
              f"{len(sz_tables[sz_binding[e['tag']]])}")


# ---- (D) the engine's numeric consumption, mirrored -------------------

def ct_pack(end, x, z, szx, szz, h):
    """sh1x_ct_pack (src/sh1_mapdata.c) — the s_CollisionTrigger word
    (trigger.h:34-43, LSB-first bitfields)."""
    return ((end & 1) | ((x & 0x3FF) << 1) | ((z & 0x3FF) << 11)
            | ((szx & 0xF) << 21) | ((szz & 0xF) << 25)
            | ((h & 0x7) << 29)) & 0xFFFFFFFF


def ct_unpack_x(raw):
    v = (raw >> 1) & 0x3FF
    return v - 0x400 if v & 0x200 else v


def ct_unpack_z(raw):
    v = (raw >> 11) & 0x3FF
    return v - 0x400 if v & 0x200 else v


TRIGGER_TYPES = {"EventTriggerType_EndOfArray": -1,
                 "EventTriggerType_Tick": 0,
                 "EventTriggerType_TouchAabb": 1,
                 "EventTriggerType_TouchFacing": 2,
                 "EventTriggerType_TouchObbFacing": 3,
                 "EventTriggerType_TouchObb": 4}
ACTIVATION_TYPES = {"EventActivationType_Exclusive": 1,
                    "EventActivationType_Button": 2,
                    "EventActivationType_Item": 3}
SYS_STATES = {"SysState_OptionsMenu": 1, "SysState_StatusMenu": 2,
              "SysState_MapScreen": 3, "SysState_Fmv": 4,
              "SysState_LoadOverlay": 5, "SysState_LoadRoom": 6,
              "SysState_ReadMessage": 7, "SysState_SaveMenu0": 8,
              "SysState_SaveMenu1": 9, "SysState_EventCallback": 10,
              "SysState_EventSetFlag": 11, "SysState_EventPlaySound": 12,
              "SysState_GameOver": 13, "SysState_GamePaused": 14,
              "SysState_Invalid": 15}
TRANSITION_FLAGS = {"AreaTransitionFlag_UnfreezeWorld": 1 << 0,
                    "AreaTransitionFlag_SkipFadeIn": 1 << 1,
                    "AreaTransitionFlag_SkipAmbienceUpdate": 1 << 2}
GAME_DIFFICULTY = {"GameDifficulty_Easy": -1, "GameDifficulty_Normal": 0,
                   "GameDifficulty_Hard": 1}
SPEED_ZONE_TYPES = {"Slow": 0, "Normal": 1, "Fast": 2}
# e_MapIdx (map.h:24-71) — the 45 members in declaration order
MAP_IDX_NAMES = [
    "MAP0_S00", "MAP0_S01", "MAP0_S02", "MAP1_S00", "MAP1_S01", "MAP1_S02",
    "MAP1_S03", "MAP1_S04", "MAP1_S05", "MAP1_S06", "MAP2_S00", "MAP2_S01",
    "MAP2_S02", "MAP2_S03", "MAP2_S04", "MAP3_S00", "MAP3_S01", "MAP3_S02",
    "MAP3_S03", "MAP3_S04", "MAP3_S05", "MAP3_S06", "MAP4_S00", "MAP4_S01",
    "MAP4_S02", "MAP4_S03", "MAP4_S04", "MAP4_S05", "MAP4_S06", "MAP5_S00",
    "MAP5_S01", "MAP5_S02", "MAP5_S03", "MAP6_S00", "MAP6_S01", "MAP6_S02",
    "MAP6_S03", "MAP6_S04", "MAP6_S05", "MAP7_S00", "MAP7_S01", "MAP7_S02",
    "MAP7_S03", "MAPT_S00", "MAPX_S00"]


def parse_c_enum(text, name):
    """A decomp enum as {value: first-name} — explicit values verbatim
    (numbers, 1 << n, aliases of earlier members, NO_VALUE = -1,
    types.h:44); unknown-token members and later aliases at an existing
    value are skipped; the final member may carry no trailing comma."""
    m = re.search(r"typedef enum\s*(?:_\w+\s*)?" + name + r"\s*\{(.*?)\}"
                  r"\s*e_", text, re.S)
    if not m:
        m = re.search(r"enum\s+" + name + r"\s*\{(.*?)\}", text, re.S)
    if not m:
        return None
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)     # the `// Alternative:` notes
    body = preprocess_usa(body)
    out, names, v = {}, {}, 0
    for em in re.finditer(r"(\w+)\s*(?:=\s*([^,\n}]+))?\s*,?", body):
        if not em.group(0).strip():
            continue
        if em.group(2):
            tok = em.group(2).strip().replace(" ", "")
            mm = re.fullmatch(r"1<<(\d+)", tok)
            if tok == "NO_VALUE":
                v = -1          # include/decomp/types.h:44
            elif mm:
                v = 1 << int(mm.group(1))
            elif re.fullmatch(r"-?0[xX][0-9a-fA-F]+|-?\d+", tok):
                v = int(tok, 0)
            elif tok in names:
                v = names[tok]          # an alias of an earlier member
            else:
                continue                 # foreign tokens: skip
        names[em.group(1)] = v
        if v not in out:                  # keep the FIRST name per value
            out[v] = em.group(1)
        v += 1
    return out


def audit_engine_numeric(der, sz_tables, sz_binding, decomp):
    """(D) the engine's packed consumption — every record must survive
    the engine's bit-level repack (mirrored from src/sh1_mapdata.c)
    LOSSLESSLY, and the engine's enum resolver tables must equal the
    decomp enums (a wrong value would corrupt the engine state)."""
    # the engine's sh1x_q12f arithmetic — the decomp's TO_FIXED
    # (fixed_point.h:30-31) computes (s32)(float_lit * (1 << 12)) in
    # SINGLE precision; the engine must mirror that or its packed q19_12
    # words diverge on literals whose float32 rounding crosses a grid
    # point (the map2_s00 345.26f/299.51f class)
    global Q12_MODE
    engine_src = open(os.path.join(REPO, "src/sh1_mapdata.c")).read()
    qm = re.search(r"static int sh1x_q12f\(double m\)\s*\{(.*?)\}",
                   engine_src, re.S)
    body = re.sub(r"\s+", " ", qm.group(1)) if qm else ""
    Q12_MODE = "float" if "(float)m * 4096.0f" in body else "double"
    check("D/q12f/float-precision", Q12_MODE == "float",
          f"sh1x_q12f is {body.strip()!r} — the decomp's TO_FIXED "
          f"(fixed_point.h:30-31) multiplies in SINGLE precision (the "
          f"float literal * 4096), so the double-path repack diverges "
          f"on Q12 literals whose float32 rounds across a 1/4096 grid "
          f"point (e.g. map2_s00/map_points.h Q12(345.26f): decomp word "
          f"1414185, double-path 1414184)")
    for ov, d in sorted(der.items()):
        # collision triggers: the 10-bit signed meter steps must round-trip
        # the s_CollisionTrigger word (trigger.h:34-43)
        for i, c in enumerate(d["collisionTriggers"]):
            raw = ct_pack(0, c["positionX"], c["positionZ"], c["sizeX"],
                          c["sizeZ"], c["height"])
            ok = (ct_unpack_x(raw) == c["positionX"]
                  and ct_unpack_z(raw) == c["positionZ"]
                  and ((raw >> 21) & 0xF) == c["sizeX"]
                  and ((raw >> 25) & 0xF) == c["sizeZ"]
                  and ((raw >> 29) & 0x7) == c["height"]
                  and (raw & 1) == 0)
            check(f"D/{ov}/ct/{i}/pack", ok, f"word {raw:#010x} lost data")
        # map events: every numeric field must FIT the engine's w8/w4
        # bitfields (map.h:383-394) — the tokens resolve through the
        # engine's own enum tables
        for i, e in enumerate(d["mapEvents"]):
            tt = TRIGGER_TYPES.get(e.get("triggerType"))
            check(f"D/{ov}/ev/{i}/triggerType", tt is not None,
                  f"unresolvable {e.get('triggerType')!r}")
            if e.get("activationType") is not None:
                check(f"D/{ov}/ev/{i}/activationType",
                      e["activationType"] in ACTIVATION_TYPES,
                      f"unresolvable {e['activationType']!r}")
            ss = SYS_STATES.get(e.get("sysState")) if "sysState" in e \
                else 0   # absent = the C zero-init (SysState_Gameplay)
            if "sysState" in e:
                check(f"D/{ov}/ev/{i}/sysState", ss is not None,
                      f"unresolvable {e['sysState']!r}")
                if ss is not None:
                    check(f"D/{ov}/ev/{i}/sysState-fit", 0 <= ss <= 31,
                          f"{ss} overflows sysState:5")
            p = e.get("eventParam")
            if isinstance(p, int):
                check(f"D/{ov}/ev/{i}/eventParam-fit", 0 <= p <= 255,
                      f"{p} overflows eventParam:8")
            if "mapPointIdx" in e:
                check(f"D/{ov}/ev/{i}/mapPointIdx-fit",
                      0 <= e["mapPointIdx"] < len(d["mapPoints"]),
                      f"{e['mapPointIdx']} outside mapPoints["
                      f"{len(d['mapPoints'])}]")
                check(f"D/{ov}/ev/{i}/mapPointIdx-u8",
                      0 <= e["mapPointIdx"] <= 255, "overflows u8")
            tf = e.get("transitionFlags")
            if isinstance(tf, str):
                v = 0
                for tok in tf.split("|"):
                    v |= TRANSITION_FLAGS.get(tok.strip(), 0)
                tf = v
            if tf is not None:
                check(f"D/{ov}/ev/{i}/transitionFlags-fit", 0 <= tf <= 63,
                      f"{tf} overflows transitionFlags:6")
            sf = e.get("sfxPairIdx")
            if isinstance(sf, str) and sf.startswith("SfxPairIdx_"):
                check(f"D/{ov}/ev/{i}/sfxPairIdx-fit",
                      0 <= int(sf[11:]) <= 31,
                      f"{sf} overflows sfxPairIdx:5")
            if "mapIdx" in e and isinstance(e["mapIdx"], str):
                # e_MapIdx (map.h:24-71): 45 members, the engine packs 6 bits
                tok = e["mapIdx"]
                check(f"D/{ov}/ev/{i}/mapIdx-fit",
                      tok.startswith("MapIdx_")
                      and tok[len("MapIdx_"):] in MAP_IDX_NAMES,
                      f"{tok!r} is not an e_MapIdx member (map.h:24-71)")
        # map points: the @4 u32 field domains (map.h:368-373) + the q19_12
        # pack parity — the ENGINE's repack of the SERVED decimal (its
        # sh1x_q12f, parsed from the source) must equal the DECOMP-SOURCE
        # word of the initializer (TO_FIXED float path + the @hack integer
        # tail, fixed_point.h:30-31 + map2_s00/map_points.h:820/827) for
        # EVERY literal — this is the check that catches a served decimal
        # that does not round-trip the game's own q19_12 word
        for i, p in enumerate(d["mapPoints"]):
            src_words = d["mapPointWords"][i]
            if "paperMapIdx" in p:
                check(f"D/{ov}/pt/{i}/paperMapIdx-fit",
                      0 <= PAPER_MAP_IDS.get(p["paperMapIdx"], -1) <= 31,
                      f"{p['paperMapIdx']!r} overflows paperMapIdx:5")
            if "field_4_5" in p:
                check(f"D/{ov}/pt/{i}/field_4_5-fit",
                      0 <= p["field_4_5"] <= 15,
                      f"{p['field_4_5']} overflows field_4_5:4")
            if "loadingScreenId" in p:
                check(f"D/{ov}/pt/{i}/loadingScreenId-fit",
                      p["loadingScreenId"] in LOADING_SCREEN_IDS,
                      f"{p['loadingScreenId']!r} not an e_LoadingScreenId")
            for f in ("triggerParam0", "triggerParam1"):
                if f in p:
                    check(f"D/{ov}/pt/{i}/{f}-fit", 0 <= p[f] <= 255,
                          f"{p[f]} overflows the q24_8:8 bitfield")
            for f in ("positionX", "positionZ"):
                word = src_words["x" if f == "positionX" else "z"]
                check(f"D/{ov}/pt/{i}/{f}/q12-parity",
                      q12_engine(p[f]) == word,
                      f"{f}: the decomp source word {word} != the engine's "
                      f"repack {q12_engine(p[f])} of the served decimal "
                      f"{p[f]!r} (TO_FIXED fixed_point.h:30-31"
                      f"{'; @hack tail map2_s00/map_points.h:820/827' if f + 'Expr' in p else ''})")
        # chara spawns: the Q8_ANGLE word parity + the [2][16] bounds
        for i, s in enumerate(d["charaSpawns"]):
            check(f"D/{ov}/sp/{i}/group-fit", 0 <= s["group"] <= 1,
                  f"group {s['group']} outside charaSpawnInfos[2][16]")
            check(f"D/{ov}/sp/{i}/idx-fit", 0 <= s["idx"] <= 15,
                  f"idx {s['idx']} outside charaSpawnInfos[2][16]")
            check(f"D/{ov}/sp/{i}/q8-parity",
                  q8_angle_c(s["rotationY"]) == s["rotationYQ8"]
                  and s["rotationYQ8"] ==
                  min(max(int(s["rotationY"] / 360.0 * 256.0), 0), 255),
                  f"Q8_ANGLE({s['rotationY']}f) word "
                  f"{q8_angle_c(s['rotationY'])} != table "
                  f"{s['rotationYQ8']}")
    # speed zones: the q11_4 words must be s16-exact
    for tbl, zones in sz_tables.items():
        for i, z in enumerate(zones):
            for f in ("minX", "maxX", "minZ", "maxZ"):
                check(f"D/sz/{tbl}/{i}/{f}/s16",
                      -32768 <= int(z[f] * 16.0) <= 32767
                      and int(z[f] * 16.0) == z[f] * 16.0,
                      f"{f}={z[f]} is not an exact q11_4")
            check(f"D/sz/{tbl}/{i}/type",
                  z["type"] in SPEED_ZONE_TYPES, f"{z['type']!r}")

    # the engine's enum tables vs the decomp enums (src/sh1_mapdata.c):
    # every resolver value the engine stores must be the decomp's own

    def enum_from_engine(table_name):
        m = re.search(table_name + r"\[\]\s*=\s*\{(.*?)\};", engine_src,
                      re.S)
        out = {}
        for em in re.finditer(r"\{\s*(-?\d+),\s*\"(\w+)\"\s*\}",
                              m.group(1)):
            out[int(em.group(1))] = em.group(2)
        return out

    for table_name, path, name, prefix in (
            ("SH1X_CHARA_IDS", "include/bodyprog/chara/chara.h", "_CharaId",
             "Chara_"),
            ("SH1X_PAPER_MAPS", "include/bodyprog/map/map.h",
             "_PaperMapIdx", "PaperMapIdx_"),
            ("SH1X_INV_ITEM_IDS", "include/bodyprog/items/items.h",
             "_InvItemId", "InvItemId_")):
        eng = enum_from_engine(table_name)
        dec_full = parse_c_enum(open(os.path.join(decomp, path)).read(),
                                name)
        dec = {v: n[len(prefix):] if n.startswith(prefix) else n
               for v, n in (dec_full or {}).items()}
        # every value the ENGINE can produce must be the decomp's own
        # (one-directional: the decomp also carries Count/Hack/alias
        # members the engine table rightly omits)
        bad = {v: (eng[v], dec.get(v)) for v in sorted(eng)
               if dec is None or eng.get(v) != dec.get(v)}
        check(f"D/enum/{table_name}", not bad,
              f"engine vs decomp value/name mismatches: {bad}")

    # the AUDIT's own resolver tables must be the decomp's enums too (a
    # wrong entry would corrupt the packed4 word check silently) — parsed
    # fresh from the decomp, both directions (e_PaperMapIdx map.h:74-101,
    # e_LoadingScreenId game_boot/game_boot.h:6-11)
    dec_paper = parse_c_enum(open(os.path.join(
        decomp, "include/bodyprog/map/map.h")).read(), "_PaperMapIdx")
    check("D/enum/audit-PAPER_MAP_IDS",
          {v: n[len("PaperMapIdx_"):] for v, n in dec_paper.items()}
          == {v: k for k, v in PAPER_MAP_IDS.items()},
          f"the audit's PAPER_MAP_IDS != the decomp e_PaperMapIdx: "
          f"{ {v: n for v, n in dec_paper.items()} }")
    dec_lsi = parse_c_enum(open(os.path.join(
        decomp, "include/bodyprog/game_boot/game_boot.h")).read(),
        "_LoadingScreenId")
    check("D/enum/audit-LOADING_SCREEN_IDS",
          {v: n[len("LoadingScreenId_"):] for v, n in dec_lsi.items()}
          == {v: k for k, v in LOADING_SCREEN_IDS.items()},
          f"the audit's LOADING_SCREEN_IDS != the decomp e_LoadingScreenId:")

    # the token-map families (the engine's switch resolvers) — the engine
    # table must cover exactly the decomp enum members the data uses
    for label, engine_map, path, name, prefix in (
            ("triggerType", TRIGGER_TYPES,
             "include/bodyprog/map/map.h", "_EventTriggerType",
             "EventTriggerType_"),
            ("activationType", ACTIVATION_TYPES,
             "include/bodyprog/map/map.h", "_EventActivationType",
             "EventActivationType_"),
            ("sysState", SYS_STATES, "include/bodyprog/game.h", "_SysState",
             "SysState_"),
            ("transitionFlags", TRANSITION_FLAGS,
             "include/bodyprog/map/map.h", "_AreaTransitionFlags",
             "AreaTransitionFlag_"),
            ("gameDifficulty", GAME_DIFFICULTY,
             "include/bodyprog/game.h", "_GameDifficulty",
             "GameDifficulty_"),
            ("speedZoneType", SPEED_ZONE_TYPES,
             "include/bodyprog/map/map.h", "_SpeedZoneType",
             "SpeedZoneType_")):
        dec_full = parse_c_enum(
            open(os.path.join(decomp, path)).read(), name)   # {value: name}
        dec = {v: n[len(prefix):] if n.startswith(prefix) else n
               for v, n in (dec_full or {}).items()}
        # the engine keys carry the enum prefix; map to {value: name}
        eng = {}
        for tok, v in engine_map.items():
            nm = tok.split("_", 1)[1] if "_" in tok else tok
            eng[v] = nm
        # every ENGINE value must be the decomp's own at that value
        # (one-directional — e.g. the decomp's EventTriggerType_EndOfArray
        # is NO_VALUE (-1), which the engine's -1 mirrors)
        mismatch = {v: (eng.get(v), dec.get(v)) for v in sorted(eng)
                    if dec is None or eng.get(v) != dec.get(v)}
        check(f"D/enum/{label}", not mismatch,
              f"engine vs decomp value/name mismatches: {mismatch}")

    # the map-point @4 u32 — the ENGINE's ACTUAL pack (parsed from
    # src/sh1_mapdata.c's mapPoints block) must be the decomp's word:
    # paperMapIdx:5 | field_4_5:4 | loadingScreenId:3 | unused:4 |
    # triggerParam0:8 | triggerParam1:8 (map.h:368-373)
    pts_block = re.search(r"/\* mapPoints.*?(?=/\* collisionTriggers)",
                          engine_src, re.S)
    pts_block = pts_block.group(0) if pts_block else ""
    eng_f45 = '"field_4_5"' in pts_block
    eng_lsi = '"loadingScreenId"' in pts_block
    check("D/packed4/field_4_5-read", eng_f45,
          "the engine's mapPoints parse never reads field_4_5 "
          "(map.h:369 — the @4 u32 is NOT verbatim without it)")
    check("D/packed4/loadingScreenId-read", eng_lsi,
          "the engine's mapPoints parse never reads loadingScreenId "
          "(map.h:370 — the @4 u32 is NOT verbatim without it)")
    for ov, d in sorted(der.items()):
        for i, p in enumerate(d["mapPoints"]):
            paper = PAPER_MAP_IDS.get(p["paperMapIdx"], 0) \
                if "paperMapIdx" in p else 0
            word = ((paper & 0x1F)
                    | ((p.get("field_4_5", 0) & 0xF) << 5 if eng_f45 else 0)
                    | ((LOADING_SCREEN_IDS.get(p.get("loadingScreenId"), 0)
                        & 0x7) << 9 if eng_lsi else 0)
                    | ((p.get("triggerParam0", 0) & 0xFF) << 16)
                    | ((p.get("triggerParam1", 0) & 0xFF) << 24))
            rt = (((word >> 0) & 0x1F) == paper
                  and ((word >> 5) & 0xF) == p.get("field_4_5", 0)
                  and ((word >> 9) & 0x7) == LOADING_SCREEN_IDS.get(
                      p.get("loadingScreenId"), 0)
                  and ((word >> 16) & 0xFF) == p.get("triggerParam0", 0)
                  and ((word >> 24) & 0xFF) == p.get("triggerParam1", 0))
            check(f"D/{ov}/pt/{i}/packed4", rt,
                  f"the @4 u32 {word:#010x} lost a field of {p!r}")


def q12_engine(m):
    """The ENGINE's sh1x_q12f — mirrors the ACTUAL arithmetic parsed from
    src/sh1_mapdata.c (the float-precision form `(int)((float)m * 4096.0f)`
    == the decomp's TO_FIXED for float literals, fixed_point.h:30-31:
    (s32)((x) * (1 << (shift))) with x a float — the multiply is
    single-precision, the cast truncates toward zero; or the legacy
    double form)."""
    global Q12_MODE
    return int(f32(f32(m) * 4096.0)) if Q12_MODE == "float" \
        else int(m * 4096.0)


Q12_MODE = None


PAPER_MAP_IDS = {name: i for i, name in enumerate(
    ["OtherPlaces", "OldTown", "FogCentralTown", "AltCentralTown",
     "ResortTown", "FogSchoolBF", "FogSchool1F", "FogSchool2F",
     "FogSchoolRF", "AltSchoolBF", "AltSchool1F", "AltSchool2F",
     "AltSchoolRF", "FogSewer1F", "FogSewer2F", "AltSewer",
     "FogHospitalBF", "FogHospital1F", "FogHospital2F", "FogHospital3F",
     "AltHospitalBF", "AltHospital1F", "AltHospital2F", "AltHospital3F",
     "24"])}
# e_LoadingScreenId (game_boot.h:6-11)
LOADING_SCREEN_IDS = {"None": 0, "PlayerRun": 1, "BackgroundTexture": 2,
                      "StageString": 3}


def audit_engine_trace():
    """(E) the engine's READ PATH — every consumed JSON key must appear in
    the actual read code; mapMessages/bgm are DATA ONLY (the W89c4
    charter: no consumer) — asserted ABSENT from the engine."""
    src = open(os.path.join(REPO, "src/sh1_mapdata.c")).read()
    for key in ("mapData", "overlay", "mapType", "speedZones", "mapPoints",
                "collisionTriggers", "mapEventFuncs", "mapEvents",
                "charaGroupIds", "charaSpawns"):
        check(f"E/read/{key}", f'"{key}"' in src,
              f"the engine never reads SH1X.mapData.{key}")
    for key in ("mapMessages", "bgm"):
        check(f"E/data-only/{key}", f'"{key}"' not in src,
              f"mapData.{key} is DATA ONLY (the W89c4 charter) but the "
              f"engine reads it")
    main = open(os.path.join(REPO, "src/sh1_main.c")).read()
    check("E/read/spawn-exec", "sh1x_mapdata_spawn_exec" in main,
          "the chara spawn exec is never called")
    check("E/read/parse-call", "sh1x_mapdata_parse" in main
          or "sh1x_mapdata_parse" in open(
              os.path.join(REPO, "src/sh1_scene.c")).read(),
          "sh1x_mapdata_parse is never called")
    check("E/read/maptype-consume", "vcam_set_map_type" in main,
          "mapData.mapType is never consumed (vcam_set_map_type)")


def audit_stress(der, sz_tables, table, served):
    """(S) the adversarial set: 0-record overlays, shared overlays,
    bitfield edges, duplicate point ids, the un-indexed message rows."""
    # S1: overlays with 0 records of a family must round-trip as [] —
    # both in the table and (via part B) in every served room
    zero_ct = [ov for ov, d in der.items()
               if not d["collisionTriggers"]]
    zero_sp = [ov for ov, d in der.items() if not d["charaSpawns"]]
    zero_ev_data = [ov for ov, d in der.items()
                    if len(d["mapEvents"]) == 1
                    and d["mapEvents"][0].get("triggerType")
                    == "EventTriggerType_EndOfArray"]
    for ov in zero_ct:
        check(f"S/zero-ct/{ov}", table["overlays"][ov]["collisionTriggers"]
              == [], "non-empty table for a 0-trigger overlay")
    for ov in zero_sp:
        check(f"S/zero-spawns/{ov}",
              table["overlays"][ov]["charaSpawns"] == [],
              "non-empty table for a 0-spawn overlay")
    for ov in zero_ev_data:
        check(f"S/ev-terminator-only/{ov}",
              len(table["overlays"][ov]["mapEvents"]) == 1
              and table["overlays"][ov]["mapEvents"][0]["triggerType"]
              == "EventTriggerType_EndOfArray",
              "the EndOfArray-only events table is not preserved")
    # S3: the bitfield edges — the pack must round-trip INT16_MIN/MAX-scale
    # domain extremes exactly as the decomp's bitfields store them
    for x in (-512, -511, -1, 0, 1, 511):
        raw = ct_pack(0, x, 0, 0, 0, 0)
        check(f"S/edge/ct-x/{x}", ct_unpack_x(raw) == x,
              f"10-bit signed pack lost {x}")
    for h in (0, 7):
        raw = ct_pack(0, 0, 0, 15, 15, h)
        check(f"S/edge/ct-h/{h}", ((raw >> 29) & 0x7) == h
              and ((raw >> 21) & 0xF) == 15 and ((raw >> 25) & 0xF) == 15,
              "the size/height edges do not round-trip")
    raw = ct_pack(1, 0, 0, 0, 0, 0)
    check("S/edge/ct-end", raw & 1 == 1, "the isEndOfArray bit does not "
          "round-trip (the engine's walk break, collision.c:57)")
    # the q19_12 extremes the engine must hold: INT32/4096-scale words
    for m in (-800.0, 840.0, -0.000244140625, 0.000244140625):
        check(f"S/edge/q12/{m}", q12_c(m) == int(m * 4096.0),
              f"edge literal {m} diverges float/double")
    # S4: duplicate point ids — identical (x,z) rows must ALL be emitted
    # (e.g. map0_s01 points [2]/[3]) and duplicate field_4_5 preserved
    for ov, d in sorted(der.items()):
        pos = [(p["positionX"], p["positionZ"]) for p in d["mapPoints"]]
        dups = {x for x in pos if pos.count(x) > 1}
        tpos = [(p["positionX"], p["positionZ"])
                for p in table["overlays"][ov]["mapPoints"]]
        check(f"S/dup-points/{ov}", pos == tpos,
              f"{len(dups)} duplicate positions lost/moved")
        f45 = [p.get("field_4_5") for p in d["mapPoints"]
               if "field_4_5" in p]
        tf45 = [p.get("field_4_5") for p in table["overlays"][ov]["mapPoints"]
                if "field_4_5" in p]
        check(f"S/dup-field45/{ov}", f45 == tf45,
              "the field_4_5 duplicates diverge")
    # S5: the un-indexed trailing rows (NO_STAGE) — exactly the 4 overlays
    # documented, and their tables carry ONLY the shared block
    for ov in ("MAP2_S03", "MAP4_S00", "MAP4_S06", "MAP6_S05"):
        msgs = table["overlays"][ov]["mapMessages"]
        check(f"S/no-stage/{ov}", len(msgs) == 15
              and msgs[-1]["idx"] == 14,
              f"{ov}: {len(msgs)} rows (the NO_STAGE row must be dropped: "
              f"it carries no index comment)")
    # S6: shared overlays — the corpus binds multiple rooms per overlay
    # (the ER/HP/HU floors share; 13 of the 42 bound overlays carry >1
    # room in the shipped 60) — the per-room identity is checked in B;
    # the count guard catches a serving collapse (every room its own
    # overlay would mean the shared-floor structure is gone)
    multi = {ov: rs for ov, rs in served.items() if len(rs) > 1}
    check("S/shared-overlays", len(multi) >= 12,
          f"only {len(multi)} shared overlays (the corpus structure: the "
          f"ER/HP/HU floors share overlays — 13 observed)")
    # S7: the two map2_s00 @hack records (map_points.h:820/827) — the
    # served decimal must repack to the decomp's own word (Q12(lit) - 1)
    # and carry the source expression
    hack = [("MAP2_S00", 117, "positionZ", 345.26, "Q12(345.26f) - 1",
             q12_src(345.26, "-", 1)),
            ("MAP2_S00", 118, "positionZ", 299.51, "Q12(299.51f) - 1",
             q12_src(299.51, "-", 1))]
    for ov, i, f, lit, expr, word in hack:
        pts = table["overlays"][ov]["mapPoints"]
        p = pts[i]
        check(f"S/hack/{ov}/{i}/{f}",
              p[f] == word / 4096.0 and p.get(f + "Expr") == expr
              and q12_engine(p[f]) == word,
              f"{ov}[{i}].{f}: table {p.get(f)!r}/{p.get(f + 'Expr')!r}"
              f" vs decomp word {word} ({expr}, map_points.h:820/827)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=DEFAULT_DECOMP)
    ap.add_argument("--poc", default=DEFAULT_POC)
    ap.add_argument("--no-engine", action="store_true",
                    help="skip part C (the per-room engine boot runs)")
    ap.add_argument("--json", help="write the machine table")
    args = ap.parse_args()

    print("== W94-D triggers audit: the independent re-derivation ==")
    der, sz_tables, sz_term, sz_binding, common = derive(args.decomp)
    npts = sum(len(d["mapPoints"]) for d in der.values())
    nct = sum(len(d["collisionTriggers"]) for d in der.values())
    nev = sum(len(d["mapEvents"]) for d in der.values())
    nfn = sum(len(d["mapEventFuncs"]) for d in der.values())
    nsp = sum(len(d["charaSpawns"]) for d in der.values())
    nmsg = sum(len(d["mapMessages"]) for d in der.values())
    nbgm = sum(1 for d in der.values() if d["bgm"])
    nz = sum(len(z) for t, z in sz_tables.items())
    print(f"derived: {len(der)} overlays, {npts} map points, "
          f"{nct} collision triggers, {nz} speed-zone records "
          f"({len(sz_tables)} tables bound by the {len(sz_binding)} MAP_INFOS "
          f"tags — SPEED_ZONES_SP serves both SPR and SPU, "
          f"map_info.c:519-520), {nev} map events, "
          f"{nfn} mapEventFuncs, {nsp} chara spawns, {nmsg} map messages, "
          f"{nbgm} bgm blocks")

    print("== (A) map_data_table.json vs the decomp ==")
    table = json.load(open(os.path.join(args.poc, "tools/map_data_table.json")))
    audit_table(table, der, sz_tables, sz_term, sz_binding, common,
                args.decomp)

    print("== (B) the 60-room GLB corpus vs the decomp (served records) ==")
    rooms, served = audit_glbs(args.poc, table, der, sz_tables, sz_binding)

    print("== (D) the engine's numeric consumption (packed forms) ==")
    audit_engine_numeric(der, sz_tables, sz_binding, args.decomp)

    print("== (E) the engine's read path ==")
    audit_engine_trace()

    print("== (S) adversarial ==")
    audit_stress(der, sz_tables, table, served)

    if not args.no_engine:
        print("== (C) the engine's own boot parse (60 rooms) ==")
        audit_engine_boot(args.poc, rooms, der, sz_tables, sz_binding)

    total = PASS + FAIL
    print(f"\nW94-D TRIGGERS AUDIT: {total} checks, {PASS} pass, "
          f"{FAIL} fail")
    print("parts: " + "  ".join(
        f"{k}={v}" for k, v in sorted(PARTS.items())))
    if FAIL:
        print(f"first failures:")
        for f in FAILURES[:25]:
            print(f"  - {f}")
        if args.json:
            json.dump({"total": total, "pass": PASS, "fail": FAIL,
                       "failures": FAILURES},
                      open(args.json, "w"), indent=1)
        sys.exit(1)
    if args.json:
        json.dump({"total": total, "pass": PASS, "fail": FAIL,
                   "failures": []}, open(args.json, "w"), indent=1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
