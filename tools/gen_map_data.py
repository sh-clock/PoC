#!/usr/bin/env python3
"""gen_map_data.py — the per-overlay map data tables from the decomp.

Emits tools/map_data_table.json:
  speedZones: {mapType: [{type, minX, maxX, minZ, maxZ}, ...]}   (map_info.c)
  overlays:   {MAPN_SMM: {"mapPoints": [...], "collisionTriggers": [...],
                         "mapEventFuncs": [...], "mapEvents": [...],
                         "charaGroupIds": [...], "charaSpawns": [...],
                         "mapMessages": [{idx, text}, ...], "bgm": {...},
                         "src": {...}}}
  fields:     the per-table struct/enum citations (see FIELDS below)
  notes:      {MAPN_SMM: "..."} the per-overlay caveats

The map points (s_MapPoint2d), the collision triggers (s_CollisionTrigger),
the map events (s_EventData MAP_EVENTS[] + g_MapEventFuncs[]) and the chara
spawns (s_SpawnInfo charaSpawnInfos[2][16] + charaGroupIds) are the verbatim
per-map data; the speed zones are per map type (MAP_INFOS[tag].speedZones,
map_info.c).

W78 (the map events + the chara spawns): the tables are read for the
VER_USA build — the decomp's `#if` conditionals inside the tables are
evaluated with the USA profile (VERSION_DATE_USA 990210,
include/decomp/version.h:50: NTSC, older than JAP1) by `preprocess_usa`,
the same census rule as the W70 camera tables. `MAP_MSG(n)` is the identity
on NTSC (every include/maps/mapN/mapN_sMM.h defines it so for
VERSION_REGION_IS(NTSC)), so eventParam carries n; the source token rides
in eventParamExpr when it is not a plain integer.

W89c4 (schema 3): the map points' `field_4_5` (the 0x4+5:4 id bitfield,
map.h:369) and `loadingScreenId` (e_LoadingScreenId, map.h:370) the v2
parser dropped; the per-overlay MAP_MESSAGES[] string tables
(g_MapOverlayHdr.mapMessages, map.h:457 — the shared 0-14 block of
include/maps/common/shared/map_msg_common.inc + the overlay's own rows,
VER_USA branch, `text` = the raw C string literal as written); and the
header.c BGM/ambience fields (`.bgmEvent/.bgmCmd/.ambienceIdx`,
map.h:439-441 — DATA ONLY, no audio work).
"""
import json, logging, os, re, struct, sys

log = logging.getLogger("gen_map_data")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. The -v/-vv tokens are stripped so the positional argv is
    unchanged (the CLI contract holds — only the flags are additive)."""
    lvl, kept = logging.WARNING, []
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
        else:
            kept.append(a)
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")
    return kept


_argv = _log_setup(sys.argv[1:])
DECOMP = _argv[0] if len(_argv) > 0 else "/tmp/sh1_decomp"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_data_table.json")


def f32(x):
    """Round a Python double to the float32 value the C float literal has
    (the tables write Q12(<lit>f) — float literals)."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def q12_word(lit):
    """The decomp word for Q12(<lit>f): TO_FIXED (fixed_point.h:30-31)
    computes (s32)((x) * (1 << (shift))) with x a FLOAT literal — the
    multiply is SINGLE precision (float * int -> float, per the usual
    arithmetic conversions), the cast truncates toward 0. The engine's
    sh1x_q12f mirrors this exactly (src/sh1_mapdata.c)."""
    return int(f32(f32(lit) * 4096.0))

# ---- the VER_USA census (include/decomp/version.h:47-53, 60-64) ----------
USA_DATE = 990210
_VERSION_DATES = {"PROTO_981216": 981216, "PROTO_990107": 990107, "JAP0": 990126,
                  "USA": 990210, "JAP1": 990602, "EUR": 990607, "JAP2": 990616}


def usa_cond(cond):
    """Evaluate one decomp version conditional for the VER_USA build."""
    cond = re.sub(r"//.*", "", cond).strip()
    cond = re.sub(r"VERSION_REGION_IS\((\w+)\)",
                  lambda m: "True" if m.group(1) == "NTSC" else "False", cond)
    cond = re.sub(r"VERSION_IS\((\w+)\)",
                  lambda m: "True" if m.group(1) == "USA" else "False", cond)
    cond = re.sub(r"VERSION_EQUAL_OR_NEWER\((\w+)\)",
                  lambda m: "True" if USA_DATE >= _VERSION_DATES[m.group(1)] else "False", cond)
    cond = re.sub(r"VERSION_EQUAL_OR_OLDER\((\w+)\)",
                  lambda m: "True" if USA_DATE <= _VERSION_DATES[m.group(1)] else "False", cond)
    cond = re.sub(r"LANGUAGE_IS\((\w+)\)",
                  lambda m: "True" if m.group(1) == "ENG" else "False", cond)
    cond = re.sub(r"defined\((\w+)\)",
                  lambda m: "True" if m.group(1) in ("VER_USA", "VERSION_NTSC", "LANG_ENG")
                  else "False", cond)
    py = cond.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"!(?!=)", " not ", py)
    return bool(eval(py, {"__builtins__": {}}, {}))


def preprocess_usa(text):
    """Drop the lines of the #if/#elif/#else branches the VER_USA build does
    not take (nested-aware); the taken branches' lines survive verbatim."""
    out = []
    stack = []   # per open #if: [parent_active, any_branch_taken, this_active]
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


def q4(tok):
    tok = tok.strip().rstrip(",").strip()
    m = re.fullmatch(r"Q4\((-?[\d.]+)f?\)", tok)
    if m:
        return int(float(m.group(1)) * 16.0) / 16.0   # TO_FIXED truncation
    m = re.fullmatch(r"(-?[\d.]+)f?", tok)
    return float(m.group(1)) if m else None


def q12(tok):
    tok = tok.strip().rstrip(",").strip()
    m = re.fullmatch(r"Q12\((-?[\d.]+)f?\)", tok)
    return float(m.group(1)) if m else None


def _firstExisting(d, names):
    """The per-overlay tables ship as .h (42 overlays) or .inc (map0_s00)."""
    for n in names:
        p = os.path.join(d, n)
        if os.path.isfile(p):
            return p
    return None


def parse_speed_zones(text):
    """map_info.c: `static const s_SpeedZone SPEED_ZONES_XX[] = {...}`."""
    out = {}
    for m in re.finditer(r"SPEED_ZONES_(\w+)\[\]\s*=\s*\{(.*?)\n\};", text, re.S):
        tag, body = m.group(1), m.group(2)
        zones = []
        for rec in re.finditer(r"\{\s*([^{}]*?)\}", body, re.S):
            fields = [f.strip() for f in rec.group(1).split(",")]
            if len(fields) < 5 or "NO_VALUE" in fields[0]:
                continue
            typ = fields[0].replace("SpeedZoneType_", "")
            vals = [q4(f) for f in fields[1:5]]
            if None in vals:
                continue
            zones.append({"type": typ, "minX": vals[0], "maxX": vals[1],
                          "minZ": vals[2], "maxZ": vals[3]})
        out[tag] = zones
    return out


def parse_map_infos_tags(text):
    """MAP_INFOS[tag] = SPEED_ZONES_XX."""
    out = {}
    for m in re.finditer(r"\{\s*[^{}]*?\"(\w+)\",[^{}]*?SPEED_ZONES_(\w+)\s*\}", text, re.S):
        out[m.group(1)] = m.group(2)
    return out


def parse_map_points(path):
    if not path:
        return []
    text = open(path).read()
    pts = []
    for rec in re.finditer(r"\{(.*?)\}", text, re.S):
        body = rec.group(1)
        if "positionX" not in body:
            continue
        d = {}
        for k in ("positionX", "positionZ"):
            # the full initializer expression: Q12(<lit>f) plus the
            # optional integer tail of the two @hack records
            # (map2_s00/map_points.h:820 Q12(345.26f) - 1 and :827
            # Q12(299.51f) - 1, "@hack Needs -1 to match" — the decomp's
            # own words are q12_word(lit) - 1, so the bare source decimal
            # would repack 1 q12 unit high in the engine; W94-D fix).
            m = re.search(r"\." + k + r"\s*=\s*Q12\(\s*(-?[\d.]+)f?\s*\)"
                          r"\s*(?:([-+])\s*(\d+)\s*)?", body)
            if m:
                lit = float(m.group(1))
                if m.group(2):
                    delta = int(m.group(3)) * (1 if m.group(2) == "+" else -1)
                    d[k] = (q12_word(lit) + delta) / 4096.0
                    d[k + "Expr"] = "Q12(%sf) %s %s" % (
                        m.group(1), m.group(2), m.group(3))
                else:
                    d[k] = lit
        m = re.search(r"\.paperMapIdx\s*=\s*PaperMapIdx_(\w+)", body)
        if m:
            d["paperMapIdx"] = m.group(1)
        # W89c4: the 0x4+5:4 id bitfield (31 uses / 8 overlays) and the
        # e_LoadingScreenId member (1 use: map0_s00 [0]) the v2 parser dropped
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
    return pts


def parse_collision_triggers(path):
    if not path:
        return []
    text = open(path).read()
    out = []
    for rec in re.finditer(r"\{(.*?)\}", text, re.S):
        body = rec.group(1)
        if "isEndOfArray" in body:
            continue
        d = {}
        for k in ("positionX", "positionZ", "sizeX", "sizeZ", "height"):
            m = re.search(r"\." + k + r"\s*=\s*(-?\d+)", body)
            if m:
                d[k] = int(m.group(1))
        if "positionX" in d:
            out.append(d)
    return out


# ---- W78: the map events -------------------------------------------------
# s_EventData (include/bodyprog/map/map.h:379-395), the 12 C initializer
# fields in table order; every value is the verbatim source token (enum
# members as their full enumerator name), integers as ints.
_EVENT_INT_FIELDS = ("mapPointIdx",)
_EVENT_FIELD_ORDER = ("idx", "requiredFlag", "completeFlag", "triggerType", "activationType",
                      "mapPointIdx", "requiredItemId", "sysState", "eventParam",
                      "eventParamExpr", "eventFunc", "transitionFlags", "sfxPairIdx",
                      "setCameraRail", "mapIdx")


def _event_param(tok, defs):
    """eventParam for the VER_USA build: a plain integer, MAP_MSG(n) (== n on
    NTSC) or a local `#define MAP_MSG_*` (map_events.c) resolving to either."""
    t = tok.strip()
    for _ in range(4):
        m = re.fullmatch(r"MAP_MSG\(\s*(-?\d+)\s*\)", t)
        if m:
            return int(m.group(1))
        if t in defs:
            t = defs[t].strip()
            continue
        m = re.fullmatch(r"\(?\s*(-?\d+)\s*\)?", t)
        if m:
            return int(m.group(1))
        break
    return None


def parse_map_events(path, funcs):
    """MAP_EVENTS[] — the `{ .field = value, ... }` records in table order
    (the closing EventTriggerType_EndOfArray record included: the engine's
    scan breaks on it, events_main.c:67). `funcs` is the overlay's
    g_MapEventFuncs[] list; a SysState_EventCallback event carries
    eventFunc = funcs[eventParam] (game_sys_states.c:813)."""
    if not path:
        return [], []
    pp = preprocess_usa(open(path).read())
    defs = dict(re.findall(r"^\s*#\s*define\s+(MAP_MSG_\w+)\s+(.+?)\s*$", pp, re.M))
    declared = re.search(r"s_EventData\s+MAP_EVENTS\[(\d*)\]", pp)
    events, excluded = [], []
    for rec in re.finditer(r"\{(.*?)\}", pp, re.S):
        body = rec.group(1)
        if ".triggerType" not in body:
            continue
        d = {"idx": len(events)}
        for fm in re.finditer(r"\.(\w+)\s*=\s*([^,\n]+?)\s*(?:,|$)", body, re.M):
            k, v = fm.group(1), fm.group(2).strip()
            if k == "eventParam":
                n = _event_param(v, defs)
                if n is None:
                    excluded.append({"idx": d["idx"], "field": k, "src": v})
                    d[k] = v
                else:
                    d[k] = n
                    if not re.fullmatch(r"-?\d+", v):
                        d["eventParamExpr"] = v
            elif k in _EVENT_INT_FIELDS or re.fullmatch(r"-?\d+", v):
                d[k] = int(v)
            elif k == "setCameraRail":
                d[k] = True if v == "true" else v
            else:
                d[k] = v
        if d.get("sysState") == "SysState_EventCallback":
            # an absent eventParam is the C zero-initializer (-> funcs[0])
            p = d.get("eventParam", 0)
            if isinstance(p, int) and 0 <= p < len(funcs):
                d["eventFunc"] = funcs[p]
        # the verbatim field order of the struct (map.h:379-395)
        events.append({k: d[k] for k in _EVENT_FIELD_ORDER if k in d})
    # sanity: the `// [N]` index comments and the declared size
    comments = [int(c) for c in re.findall(r"^\s*// \[(\d+)\]", pp, re.M)]
    if comments and comments != list(range(len(events))):
        raise SystemExit(f"{path}: the // [N] index comments do not match the "
                         f"record order ({len(comments)} comments, {len(events)} records)")
    if declared and int(declared.group(1)) != len(events):
        raise SystemExit(f"{path}: MAP_EVENTS[{declared.group(1)}] declares "
                         f"{declared.group(1)} but {len(events)} records parsed")
    return events, excluded


def parse_map_event_funcs(header_path):
    """header.c `void (*g_MapEventFuncs[])() = { /* N */ name, ... }`
    (g_MapOverlayHdr.mapEventFuncs, map.h:451): the names in table order,
    None for NULL. eventParam indexes it for SysState_EventCallback."""
    if not header_path:
        return []
    text = open(header_path).read()
    m = re.search(r"g_MapEventFuncs\[\]\)\s*\(\s*\)\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise SystemExit(f"{header_path}: g_MapEventFuncs[] table not found")
    funcs = []
    for em in re.finditer(r"^\s*(?:/\*\s*(\d+)\s*\*/\s*)?(NULL|[A-Za-z_][A-Za-z0-9_]*)\s*,?\s*(?://.*)?$",
                         m.group(1), re.M):
        if em.group(1) is not None and int(em.group(1)) != len(funcs):
            raise SystemExit(f"{header_path}: g_MapEventFuncs index comment "
                             f"{em.group(1)} is not the table position {len(funcs)}")
        funcs.append(None if em.group(2) == "NULL" else em.group(2))
    return funcs


# ---- W78: the chara spawns -----------------------------------------------
# s_SpawnInfo (map.h:417-426): the positional initializer
#   { Q12(positionX), charaId, Q8_ANGLE(rotationY), flags, gameDifficultyMin, Q12(positionZ) }
# two brace groups = g_MapOverlayHdr.charaSpawnInfos[2][16] (map.h:553).
_SPAWN_REC = re.compile(
    r"^\{\s*Q12\(\s*(-?[\d.]+)f?\s*\)\s*,\s*(Chara_\w+)\s*,\s*Q8_ANGLE\(\s*(-?[\d.]+)f?\s*\)"
    r"\s*,\s*(-?\d+)\s*,\s*(GameDifficulty_\w+)\s*,\s*Q12\(\s*(-?[\d.]+)f?\s*\)\s*\},?\s*$", re.S)


def q8_angle(deg):
    """Q8_ANGLE(deg) = (q0_8)CLAMP(TO_FIXED(deg / 360, 8), 0, 255)
    (fixed_point.h:303-304, 462-463) — the stored q0_8 byte."""
    return min(max(int(float(deg) / 360.0 * 256.0), 0), 255)


def parse_chara_spawns(path, group_ids):
    """chara_spawns.{h,inc}: the records flattened in table order with their
    charaSpawnInfos row (`group`) and slot (`idx`). charaIdEffective is the
    id the engine spawns: charaId, else charaGroupIds[group] for Chara_None
    (npc_main.c:131-139)."""
    if not path:
        return [], []
    text = re.sub(r"//[^\n]*", "", open(path).read())
    spawns, excluded = [], []
    group, slot, depth, buf = -1, 0, 0, []
    group_comment = None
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
                m = _SPAWN_REC.match(rec)
                if m:
                    cid = m.group(2)
                    eff = cid if cid != "Chara_None" else \
                        (group_ids[group] if group < len(group_ids) else None)
                    spawns.append({
                        "group": group, "idx": slot,
                        "positionX": float(m.group(1)), "charaId": cid,
                        "rotationY": float(m.group(3)),
                        "rotationYQ8": q8_angle(m.group(3)),
                        "flags": int(m.group(4)),
                        "gameDifficultyMin": m.group(5),
                        "positionZ": float(m.group(6)),
                    })
                    if eff and eff != "Chara_None":
                        spawns[-1]["charaIdEffective"] = eff
                    slot += 1
                elif rec:
                    excluded.append({"group": group, "idx": slot, "src": rec})
                    slot += 1
            depth -= 1
            continue
        if depth == 2:
            buf.append(ch)
    if depth != 0:
        raise SystemExit(f"{path}: unbalanced braces (depth {depth})")
    return spawns, excluded


def parse_chara_group_ids(header_path):
    """header.c `.charaGroupIds = { Chara_A, Chara_B },` (map.h:552)."""
    if not header_path:
        return []
    m = re.search(r"\.charaGroupIds\s*=\s*\{([^}]*)\}", open(header_path).read())
    if not m:
        return []
    return re.findall(r"Chara_\w+", m.group(1))


# ---- W89c4: the map messages + the BGM/ambience header fields -------------
_MSG_ROW = re.compile(r'/\*\s*(\d+)\s*\*/\s*"((?:[^"\\]|\\.)*)"')


def parse_map_messages_common():
    """include/maps/common/shared/map_msg_common.inc — the shared block
    (idx 0-14) EVERY overlay's MAP_MESSAGES[] begins with (the VER_USA/
    NTSC branch). `text` = the raw C string literal as written (the ~X
    control tokens, \\n/\\t escapes and all — no interpretation)."""
    path = os.path.join(DECOMP, "include/maps/common/shared/map_msg_common.inc")
    pp = preprocess_usa(open(path).read())
    return [{"idx": int(m.group(1)), "text": m.group(2)}
            for m in _MSG_ROW.finditer(pp)]


def parse_map_messages(c_path, common):
    """The overlay's MAP_MESSAGES[] (g_MapOverlayHdr.mapMessages, map.h:457):
    the shared 0-14 block + the overlay's own rows, keyed by the decomp's
    `/* N */` index comments (the index the engine addresses the message by
    — MAP_EVENTS[] eventParam / MapMessage_Show(n); a row WITHOUT an index
    comment carries none, so it is not emitted). The defining .c is
    `c_path`; map0_s00's local `#include "map_msgs.inc"` resolves inside
    the overlay dir."""
    text = open(c_path).read()
    m = re.search(r"MAP_MESSAGES\[\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise SystemExit(f"{c_path}: MAP_MESSAGES[] table not found")
    body = preprocess_usa(m.group(1))
    # a LOCAL include (map0_s00's map_msgs.inc) resolves in the overlay dir;
    # the shared map_msg_common.inc IS the `common` block, already parsed
    for im in re.finditer(r'#\s*include\s+"([^"]+)"', body):
        if "map_msg_common" in im.group(1):
            continue
        inc = os.path.join(os.path.dirname(c_path), im.group(1))
        if os.path.isfile(inc):
            body = preprocess_usa(open(inc).read())
            break
    rows = list(common)
    for mm in _MSG_ROW.finditer(body):
        idx = int(mm.group(1))
        if idx < len(common):
            raise SystemExit(f"{c_path}: own row {idx} overlaps the shared block")
        rows.append({"idx": idx, "text": mm.group(2)})
    return rows


def parse_bgm(header_path):
    """header.c's g_MapOverlayHdr BGM/ambience fields (map.h:439-441):
    .bgmEvent (the room BGM init func), .bgmCmd (e_BgmCmd member),
    .ambienceIdx (the g_AmbienceTaskLoadCmds file index). DATA ONLY — no
    audio work (the task's explicit constraint)."""
    if not header_path:
        return None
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


FIELDS = {
    "mapEvents": "s_EventData (include/bodyprog/map/map.h:379-395): one record per MAP_EVENTS[] "
                 "entry in table order (idx = the decomp's `// [N]` comment; the closing "
                 "EventTriggerType_EndOfArray record is kept — the engine scan breaks on it, "
                 "events_main.c:67). Only the fields written in the C initializer are emitted "
                 "(an absent field is the C zero-initializer). Every field is the C initializer "
                 "field verbatim: "
                 "requiredFlag/completeFlag (e_EventFlag, events/event_flags.h), triggerType "
                 "(e_EventTriggerType, map.h:149-157), activationType (e_EventActivationType, "
                 "map.h:140-146), mapPointIdx (-> mapPoints[]), requiredItemId (e_InvItemId, "
                 "items/items.h), sysState (e_SysState, game.h:136-152), eventParam (the "
                 "VER_USA value: MAP_MSG(n) == n on NTSC — identity in every "
                 "maps/mapN/mapN_sMM.h for VERSION_REGION_IS(NTSC; a local `#define MAP_MSG_*` "
                 "resolves through its USA branch; the source token rides in eventParamExpr "
                 "when it is not a plain integer), transitionFlags (e_AreaTransitionFlags, "
                 "map.h:160-166), sfxPairIdx (e_SfxPairIdx, sound/sfx.h), setCameraRail, mapIdx "
                 "(e_MapIdx, map.h:24-71). DERIVED: eventFunc = mapEventFuncs[eventParam] for "
                 "SysState_EventCallback events only (game_sys_states.c:813).",
    "mapEventFuncs": "g_MapEventFuncs[] (src/maps/mapN_sMM/header.c; g_MapOverlayHdr.mapEventFuncs, "
                     "map.h:451): the function names in table order, null for NULL; "
                     "SysState_EventCallback eventParam indexes it (game_sys_states.c:813).",
    "charaSpawns": "s_SpawnInfo (map.h:417-426) = g_MapOverlayHdr.charaSpawnInfos[2][16] "
                   "(map.h:553) flattened in table order: group (the charaSpawnInfos row — "
                   "Chara_None takes charaGroupIds[group], npc_main.c:131-139), idx (the slot "
                   "= the savegame mapEnemyStates bit, npc_main.c:100), positionX/positionZ "
                   "(q19_12; the Q12(...) source literal in meters), charaId (e_CharaId, "
                   "chara/chara.h:67-138), rotationY (the Q8_ANGLE(...) degrees literal; "
                   "rotationYQ8 = the stored q0_8, fixed_point.h:462-463), flags (s8 -> "
                   "model.stateStep, npc_main.c:144; CharaSpawnFlag_None = 0 = unused slot, "
                   "chara/spawn.h:10-16), gameDifficultyMin (e_GameDifficulty, game.h:164-169). "
                   "DERIVED: charaIdEffective = charaId or charaGroupIds[group].",
    "charaGroupIds": "g_MapOverlayHdr.charaGroupIds (header.c; map.h:552): the e_CharaId per "
                     "spawn group (the charaSpawns rows).",
    "mapPoints": "s_MapPoint2d (include/bodyprog/map/map.h:365-376; the mapN_sMM "
                 "map_points.{h,inc} tables, g_MapOverlayHdr.mapPoints map.h:444): one "
                 "record per table row in order. positionX/positionZ = the Q12(...) meters "
                 "literals (q19_12); the two map2_s00 @hack records whose initializer "
                 "carries an integer tail (map_points.h:820 Q12(345.26f) - 1, :827 "
                 "Q12(299.51f) - 1) carry the resulting meters value (the decomp word "
                 "/ 4096) with the source expression in positionXExpr/positionZExpr; "
                 "paperMapIdx (e_PaperMapIdx); field_4_5 = the 0x4+5:4 id "
                 "bitfield (map.h:369 carries no comment beyond the bitfield — the decomp "
                 "does not document its semantics; 31 uses / 8 overlays, emitted verbatim, "
                 "no interpretation); loadingScreenId (e_LoadingScreenId, map.h:370; 1 use: "
                 "map0_s00 [0] LoadingScreenId_PlayerRun); triggerParam0/triggerParam1 (the "
                 "verbatim ints — triggerParam0 is usually a Q8_ANGLE). Only the fields "
                 "written in the C initializer are emitted (an absent field is the C "
                 "zero-initializer).",
    "mapMessages": "per-overlay `const char* MAP_MESSAGES[]` (the defining .c — g_MapOverlayHdr "
                   ".mapMessages, map.h:457): [{idx, text}]. idx 0-14 = the shared block EVERY "
                   "overlay begins with (include/maps/common/shared/map_msg_common.inc); 15+ "
                   "= the overlay's own rows, keyed by the decomp's `/* N */` index comments "
                   "(the index the engine addresses the message by — MAP_EVENTS[] "
                   "eventParam / MapMessage_Show(n); a row without an index comment carries "
                   "none). text = the raw C string literal as written (the ~X control tokens, "
                   "\\n/\\t escapes and all — NO interpretation). VER_USA (NTSC) branch.",
    "bgm": "g_MapOverlayHdr's BGM/ambience fields (src/maps/mapN_sMM/header.c; map.h:439-441): "
           "bgmEvent = the room BGM init func (.bgmEvent), bgmCmd = the e_BgmCmd member "
           "(.bgmCmd), ambienceIdx = the g_AmbienceTaskLoadCmds file index (.ambienceIdx). "
           "DATA ONLY — no audio work (the task's explicit constraint).",
}


def main():
    mi = open(os.path.join(DECOMP, "src/bodyprog/sys/map_info.c")).read()
    speed = parse_speed_zones(mi)
    tag2sz = parse_map_infos_tags(mi)
    speed_by_tag = {}
    for tag, tbl in tag2sz.items():
        if tbl in speed:
            speed_by_tag[tag] = speed[tbl]
    maps_dir = os.path.join(DECOMP, "src/maps")
    msg_common_path = os.path.join(
        DECOMP, "include/maps/common/shared/map_msg_common.inc")
    common = parse_map_messages_common()
    overlays, notes, excluded = {}, {}, []
    for d in sorted(os.listdir(maps_dir)):
        if not (d.startswith("map") and os.path.isdir(os.path.join(maps_dir, d))):
            continue
        dd = os.path.join(maps_dir, d)
        points_path = _firstExisting(dd, ("map_points.h", "map_points.inc"))
        if not points_path:
            continue
        header = os.path.join(dd, "header.c")
        ov = d.upper()
        funcs = parse_map_event_funcs(header)
        events_path = _firstExisting(dd, ("map_events.c", "map_events.h"))
        events, ex_ev = parse_map_events(events_path, funcs)
        group_ids = parse_chara_group_ids(header)
        spawns_path = _firstExisting(dd, ("chara_spawns.h", "chara_spawns.inc"))
        spawns, ex_sp = parse_chara_spawns(spawns_path, group_ids)
        # W89c4: the overlay's MAP_MESSAGES[] — the defining .c (exactly one
        # per overlay; map0_s00's local map_msgs.inc resolves inside it)
        msg_c = None
        for cf in sorted(os.listdir(dd)):
            if not cf.endswith(".c"):
                continue
            if re.search(r"MAP_MESSAGES\[\]\s*=\s*\{",
                         open(os.path.join(dd, cf)).read()):
                msg_c = os.path.join(dd, cf)
                break
        messages = parse_map_messages(msg_c, common) if msg_c else list(common)
        bgm = parse_bgm(header)
        for e in ex_ev:
            excluded.append({"overlay": ov, "table": "mapEvents", **e})
        for e in ex_sp:
            excluded.append({"overlay": ov, "table": "charaSpawns", **e})
        src = {"mapPoints": os.path.relpath(points_path, DECOMP),
               "collisionTriggers": os.path.relpath(_firstExisting(
                   dd, ("collision_triggers.h", "collision_triggers.inc")), DECOMP),
               "mapEventFuncs": os.path.relpath(header, DECOMP),
               "charaGroupIds": os.path.relpath(header, DECOMP)}
        if events_path:
            src["mapEvents"] = os.path.relpath(events_path, DECOMP)
        if spawns_path:
            src["charaSpawns"] = os.path.relpath(spawns_path, DECOMP)
        if msg_c:
            src["mapMessages"] = os.path.relpath(msg_c, DECOMP)
            src["mapMessagesCommon"] = os.path.relpath(msg_common_path, DECOMP)
        overlays[ov] = {
            "mapPoints": parse_map_points(points_path),
            "collisionTriggers": parse_collision_triggers(_firstExisting(
                dd, ("collision_triggers.h", "collision_triggers.inc"))),
            "mapEventFuncs": funcs,
            "mapEvents": events,
            "charaGroupIds": group_ids,
            "charaSpawns": spawns,
            "mapMessages": messages,
            "bgm": bgm,
            "src": src,
        }
        # the engine readers that replace/extend the static tables at runtime
        # (cited file:line from the overlay's own map code)
        code = ""
        for cf in sorted(os.listdir(dd)):
            if not cf.endswith(".c") or cf == "map_events.c":
                continue
            for ln, line in enumerate(open(os.path.join(dd, cf)).read().splitlines(), 1):
                code += f"{cf}:{ln}:{line}\n"
        swap = re.search(r"memcpy\(g_MapOverlayHdr\.charaSpawnInfos,\s*(\w+)\[(\w+)\]",
                         code)
        if swap:
            where = ":".join(code[:swap.start()].split("\n")[-1].split(":")[:2])
            notes[ov] = ("charaSpawns is the STATIC chara_spawns table; the map code "
                         "replaces g_MapOverlayHdr.charaSpawnInfos at runtime with "
                         f"{swap.group(1)}[{swap.group(2)}] ({where}) — {swap.group(1)} "
                         "is extern-only in the decomp header, so its records are not "
                         "emitted")
        cg = []
        for m in re.finditer(r"g_MapOverlayHdr\.charaGroupIds\[(\d+)\]\s*=\s*(Chara_\w+)",
                             code):
            where = ":".join(code[:m.start()].split("\n")[-1].split(":")[:2])
            cg.append(f"[{m.group(1)}] = {m.group(2)} ({where})")
        if cg:
            notes[ov] = ("charaGroupIds is the STATIC header.c table; the map code "
                         "sets g_MapOverlayHdr.charaGroupIds at runtime: " +
                         ", ".join(cg))
    out = {"schema": "SH1X-MAPDATA", "version": 3,
           "source": "silent-hill-decomp map_info.c SPEED_ZONES + the 43 per-map "
                     "map_points / collision_triggers / map_events (s_EventData "
                     "MAP_EVENTS[] + g_MapEventFuncs[]) / chara_spawns (s_SpawnInfo) / "
                     "MAP_MESSAGES (const char*[], the shared map_msg_common.inc block + "
                     "the overlay's own) / header.c bgm-ambience tables (map_points.{h,inc}, "
                     "collision_triggers.{h,inc}, map_events.{c,h}, header.c, "
                     "chara_spawns.{h,inc}); the VER_USA build census "
                     "(include/decomp/version.h)",
           "speedZones": speed_by_tag, "overlays": overlays,
           "fields": FIELDS, "notes": notes}
    if excluded:
        out["excluded"] = excluded
    json.dump(out, open(OUT, "w"), indent=1)
    npts = sum(len(v["mapPoints"]) for v in overlays.values())
    nct = sum(len(v["collisionTriggers"]) for v in overlays.values())
    nev = sum(len(v["mapEvents"]) for v in overlays.values())
    nfn = sum(len(v["mapEventFuncs"]) for v in overlays.values())
    nsp = sum(len(v["charaSpawns"]) for v in overlays.values())
    nmsg = sum(len(v["mapMessages"]) for v in overlays.values())
    nbgm = sum(1 for v in overlays.values() if v.get("bgm"))
    nf45 = sum(1 for v in overlays.values() for p in v["mapPoints"]
               if "field_4_5" in p)
    nlsi = sum(1 for v in overlays.values() for p in v["mapPoints"]
               if "loadingScreenId" in p)
    nend = sum(1 for v in overlays.values() for e in v["mapEvents"]
               if e.get("triggerType") == "EventTriggerType_EndOfArray")
    log.info("wrote %s: %d overlays, %d map points "
             "(%d field_4_5 + %d loadingScreenId), %d collision triggers, "
             "%d speed-zone map types, %d map events (%d + %d EndOfArray), "
             "%d mapEventFuncs, %d chara spawns, %d map messages, "
             "%d bgm blocks, %d notes, %d excluded records",
             OUT, len(overlays), npts, nf45, nlsi, nct,
             len(speed_by_tag), nev, nev - nend, nend, nfn, nsp, nmsg,
             nbgm, len(notes), len(excluded))


main()
