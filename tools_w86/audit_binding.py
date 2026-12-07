#!/usr/bin/env python3
"""tools_w86/audit_binding.py — W86 task 3: the INDEPENDENT re-derivation of
the room->overlay binding (tools/room_env_table.json's "overlay" field).

A single wrong row ships a whole room's cameras from the wrong table, so
this re-derives EVERY row from the decomp's own transition graph:

  1. e_MapIdx (include/bodyprog/map/map.h:26-71) — mapIdx -> overlay
     (MapIdx_MAP0_S00=0 .. MapIdx_MAP7_S03=42; MAPT/MAPX 43/44 are the unused
     test maps, no src/maps headers).
  2. MAP_INFOS (src/bodyprog/sys/map_info.c:515-531, the MapType order of
     include/bodyprog/map/map.h:111-126) — MapType -> room-grid TAG. NOTE
     rows :525-526 are BOTH tag "ER": MapType_ER=9 (Nowhere) and
     MapType_ER2=10 (bonus old-town) share ONE 58-room grid.
  3. Per overlay: src/maps/mapN_sXX/header.c `.mapInfo = &MAP_INFOS[X]`.
  4. Per overlay: map_points.{h,inc} — the mapPoints table (s_MapPoint2d,
     map.h:365-376; Q12 meters).
  5. Per overlay: map_events.{c,h} — the MAP_EVENTS table (s_EventData,
     map.h:379-395).
  6. THE WALK (SysState_LoadArea_Update, game_sys_states.c:600-658 — the
     ONLY transition path): an event with sysState
       SysState_LoadOverlay=5 (game.h:142)  -> GameBoot_MapLoad(mapIdx)
         (:630-631): the room at the landing chunk of the DESTINATION
         family binds the DESTINATION overlay;
       SysState_LoadRoom=6 (game.h:143)     -> keeps the overlay (:633-636):
         the room binds the SOURCE overlay;
     both land at the SOURCE overlay's mapPoints[eventParam] (:618) —
     g_MapPoint = g_MapOverlayHdr.mapPoints[g_MapEventData->eventParam].
     The landing chunk = floor(pos/40) on each axis (CHUNK_SIZE=40.0f,
     ipd.h:19); the room NAME = family TAG + %02X%02X of the two signed
     bytes (ConvertHexToS8, world/map.c:415-416 + :426-469: filename hex
     chars 0-1 = chunk X, 2-3 = chunk Z, sign-extended).

Part 3 of the W86 brief. Companion: tools_w86/audit_table.py (the data-layer
audit). Usage: python3 -I tools_w86/audit_binding.py [--decomp DIR] [--table FILE]

The re-verify pass added the [ENV-LAYER RESIDUE] section: the same overlay
row also carries the env metadata (field_16/field_17 from the overlay's
header.c; presetIdx from effects.c:220-267 WorldEnv_MapPresetSet +
particle.c:64-73 MAP_PARTICLE_HAS_*) and drives the SU water / fire /
glass FX emission (ipd2gltf.py:_OVERLAY_ENV_FX/_room_env_fx), so the audit
additionally reports (a) the overlays NEVER activatable in VER_USA retail
(no LoadOverlay event targets them; the boot is title.c:309
GameBoot_MapLoad(MapIdx_MAP0_S00); the only other mapIdx writer is
game_sys_states.c:630) and (b) the rows whose table overlay cannot serve
the room AND whose env signature differs from every possible server —
camera-irrelevant (the content hashes prove the camera tables identical)
but a real env/FX-label bug class for the emission layer.
"""
import argparse
import collections
import hashlib
import json
import math
import os
import re
import sys

MAP_IDX_ENUM = {  # include/bodyprog/map/map.h:26-71 (e_MapIdx)
    "MapIdx_MAP0_S00": 0, "MapIdx_MAP0_S01": 1, "MapIdx_MAP0_S02": 2,
    "MapIdx_MAP1_S00": 3, "MapIdx_MAP1_S01": 4, "MapIdx_MAP1_S02": 5,
    "MapIdx_MAP1_S03": 6, "MapIdx_MAP1_S04": 7, "MapIdx_MAP1_S05": 8,
    "MapIdx_MAP1_S06": 9,
    "MapIdx_MAP2_S00": 10, "MapIdx_MAP2_S01": 11, "MapIdx_MAP2_S02": 12,
    "MapIdx_MAP2_S03": 13, "MapIdx_MAP2_S04": 14,
    "MapIdx_MAP3_S00": 15, "MapIdx_MAP3_S01": 16, "MapIdx_MAP3_S02": 17,
    "MapIdx_MAP3_S03": 18, "MapIdx_MAP3_S04": 19, "MapIdx_MAP3_S05": 20,
    "MapIdx_MAP3_S06": 21,
    "MapIdx_MAP4_S00": 22, "MapIdx_MAP4_S01": 23, "MapIdx_MAP4_S02": 24,
    "MapIdx_MAP4_S03": 25, "MapIdx_MAP4_S04": 26, "MapIdx_MAP4_S05": 27,
    "MapIdx_MAP4_S06": 28,
    "MapIdx_MAP5_S00": 29, "MapIdx_MAP5_S01": 30, "MapIdx_MAP5_S02": 31,
    "MapIdx_MAP5_S03": 32,
    "MapIdx_MAP6_S00": 33, "MapIdx_MAP6_S01": 34, "MapIdx_MAP6_S02": 35,
    "MapIdx_MAP6_S03": 36, "MapIdx_MAP6_S04": 37, "MapIdx_MAP6_S05": 38,
    "MapIdx_MAP7_S00": 39, "MapIdx_MAP7_S01": 40, "MapIdx_MAP7_S02": 41,
    "MapIdx_MAP7_S03": 42,
    "MapIdx_MAPT_S00": 43, "MapIdx_MAPX_S00": 44,   # unused test maps
}
IDX_TO_OVERLAY = {v: k[len("MapIdx_"):] for k, v in MAP_IDX_ENUM.items()
                  if v <= 42}

MAPTYPE_TAG = {  # MAP_INFOS rows map_info.c:516-531, in e_MapType order
    # (map.h:111-126): THR SC SU SPR SPU RSR RSU APR APU ER ER2 DR DRU HP HU XXX
    "MapType_THR": "THR",   # map_info.c:516
    "MapType_SC": "SC",     # :517
    "MapType_SU": "SU",     # :518
    "MapType_SPR": "SPR",   # :519
    "MapType_SPU": "SPU",   # :520
    "MapType_RSR": "RSR",   # :521
    "MapType_RSU": "RSU",   # :522
    "MapType_APR": "APR",   # :523 (unused — no APR rooms exist)
    "MapType_APU": "APU",   # :524
    "MapType_ER": "ER",     # :525 (Nowhere)
    "MapType_ER2": "ER",    # :526 (bonus old-town — same "ER" grid tag)
    "MapType_DR": "DR",     # :527
    "MapType_DRU": "DRU",   # :528
    "MapType_HP": "HP",     # :529
    "MapType_HU": "HU",     # :530
    "MapType_XXX": "XXX",   # :531 (unused)
}

CHUNK = 40.0     # CHUNK_SIZE, include/bodyprog/formats/ipd.h:19
SYS_LOADOVERLAY = "SysState_LoadOverlay"   # game.h:142 (=5)
SYS_LOADROOM = "SysState_LoadRoom"         # game.h:143 (=6)


# -- the VER_USA preprocessor (the four conditional forms that occur in the
#    events/points files; see tools_w86/audit_table.py for the full audit) --
def _eval(cond):
    cond = cond.strip()
    parts = [p.strip() for p in cond.split("&&")]
    vals = []
    for p in parts:
        neg = p.startswith("!")
        if neg:
            p = p[1:].strip()
        m = re.fullmatch(r"VERSION_REGION_IS\((\w+)\)", p)
        if m:
            v = m.group(1) == "NTSC"      # VER_USA defines VERSION_NTSC only
        elif re.fullmatch(r"VERSION_IS\(USA\)", p):
            v = True
        else:
            m = re.fullmatch(r"VERSION_EQUAL_OR_NEWER\((\w+)\)", p)
            if not m:
                return None
            # version.h:47-53 dates; USA=990210
            v = 990210 >= {"PROTO_981216": 981216, "PROTO_990107": 990107,
                           "JAP0": 990126, "USA": 990210, "JAP1": 990602,
                           "EUR": 990607, "JAP2": 990616}[m.group(1)]
        vals.append((not v) if neg else v)
    return all(vals) if vals else None


def preprocess(text):
    """VER_USA resolution of #if/#elif/#else/#endif (the #elif form occurs at
    map0_s01/map_events.c:8)."""
    out, stack = [], []

    def active():
        return all(f[-1] for f in stack)

    for line in text.splitlines():
        s = line.strip()
        m = re.fullmatch(r"#\s*if\s+(.+?)(\s*//.*)?", s)
        if m:
            cond = _eval(m.group(1))
            stack.append([cond, active(), [], cond is None or
                          (active() and cond)])
            continue
        m = re.fullmatch(r"#\s*elif\s+(.+?)(\s*//.*)?", s)
        if m:
            if stack and stack[-1][0] is not None:
                f = stack[-1]
                any_taken = any(f[2]) or f[3]
                c = _eval(m.group(1))
                f[2] = f[2] or [f[3]]
                f[3] = (f[1] and not any_taken and c) if c is not None else f[3]
            continue
        if re.fullmatch(r"#\s*else", s):
            if stack and stack[-1][0] is not None:
                f = stack[-1]
                f[3] = f[1] and not (f[3] or any(f[2]))
                f[2] = [True]
            continue
        if re.fullmatch(r"#\s*endif", s):
            if stack:
                stack.pop()
            continue
        if active():
            out.append(line)
    return "\n".join(out)


def split_records(text):
    """Top-level {...} blocks in order (comments and commas between)."""
    records, depth, start, i, n = [], 0, None, 0, len(text)
    while i < n:
        c = text[i]
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                records.append(text[start:i + 1])
        i += 1
    return records


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    return text


def cfloat(tok):
    return float(tok.rstrip("f"))


# ---------------------------------------------------------------------------
# per-overlay loads
# ---------------------------------------------------------------------------
def load_overlays(maps_dir):
    """mapIdx order (e_MapIdx) -> overlay dir name (lower)."""
    out = {}
    for d in sorted(os.listdir(maps_dir)):
        if re.fullmatch(r"map\d_s\d\d", d) and \
                os.path.isdir(os.path.join(maps_dir, d)):
            out[IDX_TO_OVERLAY[[
                v for k, v in MAP_IDX_ENUM.items()
                if k[len("MapIdx_"):] == d.upper()][0]]] = \
                os.path.join(maps_dir, d)
    return out


def load_mapinfo_tag(maps_dir, overlays):
    """header.c `.mapInfo = &MAP_INFOS[MapType_X | 9]` -> family TAG."""
    tags = {}
    for ov, d in overlays.items():
        hdr = open(os.path.join(d, "header.c")).read()
        m = re.search(r"\.mapInfo\s*=\s*&MAP_INFOS\[(MapType_\w+|\d+)\]", hdr)
        if not m:
            raise SystemExit(f"{ov}: no .mapInfo in header.c")
        k = m.group(1)
        k = {v: kk for kk, v in {
            "MapType_THR": 0, "MapType_SC": 1, "MapType_SU": 2,
            "MapType_SPR": 3, "MapType_SPU": 4, "MapType_RSR": 5,
            "MapType_RSU": 6, "MapType_APR": 7, "MapType_APU": 8,
            "MapType_ER": 9, "MapType_ER2": 10, "MapType_DR": 11,
            "MapType_DRU": 12, "MapType_HP": 13, "MapType_HU": 14,
            "MapType_XXX": 15}.items()}[int(k)] if k.isdigit() else k
        tags[ov] = MAPTYPE_TAG[k]
    return tags


def load_points(maps_dir, overlays):
    """map_points.{h,inc} -> {overlay: [(x, z) meters]} (s_MapPoint2d:
    positionX/positionZ, Q12 literals are meters)."""
    pts = {}
    for ov, d in overlays.items():
        p = None
        for n in ("map_points.h", "map_points.inc"):
            if os.path.isfile(os.path.join(d, n)):
                p = os.path.join(d, n)
                break
        if p is None:
            raise SystemExit(f"{ov}: no map_points file")
        text = strip_comments(preprocess(open(p).read()))
        out = []
        for block in split_records(text):
            mx = re.search(r"\.positionX\s*=\s*Q12\(\s*([-\d.]+)f?\s*\)", block)
            mz = re.search(r"\.positionZ\s*=\s*Q12\(\s*([-\d.]+)f?\s*\)", block)
            out.append((cfloat(mx.group(1)) if mx else 0.0,
                        cfloat(mz.group(1)) if mz else 0.0))
        pts[ov] = out
    return pts


def array_records(text):
    """The MAP_EVENTS records: .c form carries the full array declaration
    (`s_EventData MAP_EVENTS[n] = { ... }` — the records nest ONE level
    inside the array's braces); .h fragments carry the bare records at
    top level. Returns the record blocks either way."""
    m = re.search(r"s_EventData\s+MAP_EVENTS\s*\[\s*\d*\s*\]\s*=\s*\{", text)
    if m:
        i = m.end() - 1               # at the array's opening brace
        depth = 0
        for j in range(i, len(text)):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    return split_records(text[i + 1:j])
        raise ValueError("unterminated MAP_EVENTS array")
    return split_records(text)


def load_events(maps_dir, overlays):
    """map_events.{c,h} -> {overlay: [event dicts]} — only the load events
    matter here (sysState LoadOverlay/LoadRoom)."""
    evs = {}
    for ov, d in overlays.items():
        p = None
        for n in ("map_events.c", "map_events.h"):
            if os.path.isfile(os.path.join(d, n)):
                p = os.path.join(d, n)
                break
        if p is None:
            raise SystemExit(f"{ov}: no map_events file")
        text = strip_comments(preprocess(open(p).read()))
        out = []
        for i, block in enumerate(array_records(text)):
            e = {"i": i}
            m = re.search(r"\.sysState\s*=\s*(\w+)", block)
            e["sysState"] = m.group(1) if m else None
            m = re.search(r"\.eventParam\s*=\s*(\d+)", block)
            e["eventParam"] = int(m.group(1)) if m else None
            m = re.search(r"\.mapIdx\s*=\s*(\w+)", block)
            e["mapIdx"] = MAP_IDX_ENUM.get(m.group(1)) if m else None
            e["mapIdxName"] = m.group(1) if m else None
            e["mapPointIdx"] = None
            m = re.search(r"\.mapPointIdx\s*=\s*(\d+)", block)
            if m:
                e["mapPointIdx"] = int(m.group(1))
            out.append(e)
        evs[ov] = out
    return evs


def chunk_of(x, z):
    """floor(pos/CHUNK_SIZE) per axis (the IPD chunk grid)."""
    return (math.floor(x / CHUNK), math.floor(z / CHUNK))


def hexroom(tag, cx, cz):
    return tag + ("%02X%02X" % ((cx & 0xFF), (cz & 0xFF)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default="/home/z/my-project/repos/decomp")
    ap.add_argument("--table", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "tools",
        "room_env_table.json"))
    a = ap.parse_args()

    maps_dir = os.path.join(a.decomp, "src", "maps")
    overlays = load_overlays(maps_dir)
    tags = load_mapinfo_tag(maps_dir, overlays)
    points = load_points(maps_dir, overlays)
    events = load_events(maps_dir, overlays)
    table = json.load(open(a.table))

    print("=" * 78)
    print("W86 BINDING AUDIT — independent room->overlay re-derivation vs")
    print("tools/room_env_table.json")
    print("=" * 78)
    print(f"\noverlays: {len(overlays)} (e_MapIdx order, map.h:26-71)")
    print(f"family TAGs: " + ", ".join(
        f"{ov}:{tags[ov]}" for ov in sorted(overlays))[:400])

    # ---- the walk ----
    bind = collections.defaultdict(list)   # room -> [(overlay, src, ev)]
    anomalies = []
    n_load = n_lroom = 0
    for ov in sorted(overlays):
        for e in events[ov]:
            st = e["sysState"]
            if st not in (SYS_LOADOVERLAY, SYS_LOADROOM):
                continue
            if st == SYS_LOADOVERLAY:
                n_load += 1
                if e["mapIdx"] is None:
                    anomalies.append(
                        f"{ov} ev[{e['i']}]: LoadOverlay without .mapIdx")
                    continue
                dest = IDX_TO_OVERLAY.get(e["mapIdx"])
                if dest is None:
                    anomalies.append(
                        f"{ov} ev[{e['i']}]: mapIdx {e['mapIdxName']} out of "
                        "the 43 (MAPT/MAPX test map?)")
                    continue
                family = tags[dest]
                serve = dest
            else:
                n_lroom += 1
                family = tags[ov]
                serve = ov
            if e["eventParam"] is None:
                # the C zero-fills a missing .eventParam (s_EventData
                # designated initializer, map.h:389) — two events exercise
                # this: map2_s00 ev[40] (LoadOverlay) and map6_s03 ev[5]
                # (LoadRoom) — so the landing is mapPoints[0]
                e["eventParam"] = 0
            pt = points[ov]
            if e["eventParam"] >= len(pt):
                anomalies.append(
                    f"{ov} ev[{e['i']}]: eventParam {e['eventParam']} >= "
                    f"{len(pt)} mapPoints")
                continue
            x, z = pt[e["eventParam"]]
            cx, cz = chunk_of(x, z)
            room = hexroom(family, cx, cz)
            bind[room].append((serve, ov, e["i"], x, z))

    print(f"\nload events walked: {n_load} SysState_LoadOverlay + "
          f"{n_lroom} SysState_LoadRoom")
    print(f"distinct rooms derived: {len(bind)}")
    if anomalies:
        print(f"WALK ANOMALIES ({len(anomalies)}):")
        for an in anomalies:
            print(f"  {an}")

    # multi-binder analysis (same room bound by several events)
    multi_same, multi_cross = 0, 0
    for room, lst in bind.items():
        fams = {tags[b[0]] for b in lst}
        if len({b[0] for b in lst}) > 1:
            if len(fams) > 1:
                multi_cross += 1
            else:
                multi_same += 1

    # ---- the compare ----
    # THE CAMERA-RELEVANT CLASSIFICATION: the 43 overlays collapse into 14
    # DISTINCT camera-table contents (verified by tools_w86/audit_table.py);
    # every room-grid TAG has exactly ONE content — EXCEPT "ER" (the two
    # families of map_info.c:525-526: the 7-overlay town family vs the
    # 4-overlay MAP7 family). So a table-vs-derived overlay disagreement is
    # camera-relevant ONLY when the CONTENT differs (an ER family split or a
    # cross-TAG binding); everything else is label-level.
    camtab_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "..", "tools", "camera_paths_table.json")
    camtab = json.load(open(camtab_path))["overlays"]

    def cam_hash(ov):
        canon = []
        for z in camtab[ov]["zones"]:
            flags = "|".join(sorted(
                p.strip() for p in (z.get("flags") or "").split("|")
                if p.strip() and p.strip() != "VC_RD_NOFLAG"))
            canon.append((tuple(z["sw"]), tuple(z["rd"]), flags, z["end"],
                          z.get("area"), z["rd_type"], z["mv_y_type"],
                          z["cam_mv_type"], z["lim_rd_max_hy"],
                          z["lim_rd_min_hy"], z["ofs_watch_hy"],
                          z["lens_flare"], z["fix_ang_x"], z["fix_ang_y"]))
        return hashlib.sha256(repr(canon).encode()).hexdigest()[:12]

    ov_tag = {ov: tags[ov] for ov in overlays}
    print(f"\n[BINDING COMPARE] table rows: {len(table)}")
    tag_stat = collections.defaultdict(
        lambda: [0, 0, 0, 0])  # tag -> [rows, exact, label-level, uncovered]
    mism, uncovered, unknown_rooms = [], [], sorted(
        set(bind) - set(table))
    content_mism = []   # THE camera-relevant list
    cross_tag = []      # catastrophic class: table overlay tag != room tag
    for room in sorted(table):
        tag = next((t for t in sorted(("THR", "SC", "SU", "SPR", "SPU",
                                       "RSR", "RSU", "APU", "ER", "DR",
                                       "DRU", "HP", "HU"),
                                      key=lambda s: -len(s))
                    if room.startswith(t)), None)
        if tag is None:
            raise SystemExit(f"unknown room tag: {room}")
        st = tag_stat[tag]
        st[0] += 1
        row = table[room]
        tv = row.get("overlay")
        if ov_tag.get(tv) != tag:
            cross_tag.append((room, tag, tv, ov_tag.get(tv)))
        mine = bind.get(room)
        if mine is None:
            st[3] += 1
            uncovered.append((room, tv, row.get("inferredOverlay")))
        elif tv in {b[0] for b in mine}:
            st[1] += 1
        else:
            st[2] += 1
            mism.append((room, tv, sorted({b[0] for b in mine}), mine))
            if cam_hash(tv) not in {cam_hash(d) for d in {b[0] for b in mine}}:
                content_mism.append((room, tv, sorted({b[0] for b in mine})))

    print(f"{'TAG':4} {'rows':>5} {'match':>6} {'MISMATCH':>9} "
          f"{'no-event':>9}")
    total = [0, 0, 0, 0]
    for tag in sorted(tag_stat):
        st = tag_stat[tag]
        print(f"{tag:4} {st[0]:5d} {st[1]:6d} {st[2]:9d} {st[3]:9d}")
        for i in range(4):
            total[i] += st[i]
    print(f"{'ALL':4} {total[0]:5d} {total[1]:6d} {total[2]:9d} "
          f"{total[3]:9d}")

    if mism:
        print(f"\nOVERLAY-CHOICE disagreements ({len(mism)}; the table's "
              f"representative overlay vs the transition-derived server):")
        for room, tv, mine, lst in mism:
            same = (cam_hash(tv) in {cam_hash(d) for d in mine})
            print(f"  {room}: table={tv} derived={mine} "
                  f"{'[CONTENT-IDENTICAL — camera-equivalent]' if same else '[!!! CONTENT DIFFERS]'}")
    else:
        print("\nALL event-covered rows MATCH the table binding.")

    if content_mism:
        print(f"\nCAMERA-RELEVANT BINDING MISMATCHES ({len(content_mism)}) — "
              "the table overlay's camera CONTENT differs from the derived:")
        for room, tv, mine in content_mism:
            print(f"  {room}: table={tv} ({cam_hash(tv)}) derived={mine} "
                  f"({[cam_hash(d) for d in mine]})")
    else:
        print("\nNO camera-relevant binding mismatches: every disagreement "
              "is within a content-identical overlay group.")

    if cross_tag:
        print(f"\nCROSS-TAG ROWS ({len(cross_tag)}) — table overlay's family "
              "TAG differs from the room TAG (catastrophic class):")
        for room, tag, tv, tvt in cross_tag:
            print(f"  {room} (tag {tag}) bound {tv} (tag {tvt})")
    else:
        print("no cross-TAG rows (every table overlay is of the room's own "
              "family).")

    print(f"\nno-event rooms ({len(uncovered)}; table value + inferred flag):")
    for room, tv, inf in uncovered:
        print(f"  {room}: table={tv} inferredOverlay={inf}")

    # ---- the walk-streaming propagation (the second coverage layer) ----
    # While an overlay is active the game streams ANY room of the ACTIVE
    # family's tag grid around Harry (WorldMap_MakeGrid scans ONE tag,
    # world/map.c:386-424; the overlay only changes via the LoadOverlay
    # events above). So every grid-adjacent same-tag room of an
    # event-covered room is served by the SAME camera content. Propagate
    # the derived CONTENT hashes (not the overlay labels — only the
    # content matters for cameras) through the 4-neighborhood to a
    # fixpoint, then verify EVERY table row against the propagated set.
    TAGS = ("THR", "SC", "SU", "SPR", "SPU", "RSR", "RSU", "APU", "ER",
            "DR", "DRU", "HP", "HU")

    def room_tag(room):
        return next((t for t in sorted(TAGS, key=lambda s: -len(s))
                     if room.startswith(t)), None)

    def room_chunk(room):
        tag = room_tag(room)
        cx = int(room[len(tag):len(tag) + 2], 16)
        cz = int(room[len(tag) + 2:], 16)
        return (cx - 256 if cx > 127 else cx, cz - 256 if cz > 127 else cz)

    grid = collections.defaultdict(set)      # (tag, x, z) -> exists
    for room in table:
        t, (cx, cz) = room_tag(room), room_chunk(room)
        grid[(t, cx, cz)].add(room)
    content = {}                             # room -> set(content hashes)
    for room, lst in bind.items():
        content.setdefault(room, set()).update(
            cam_hash(b[0]) for b in lst)
    frontier = list(content)
    while frontier:
        room = frontier.pop()
        t, (cx, cz) = room_tag(room), room_chunk(room)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = grid.get((t, cx + dx, cz + dz))
            if not nb:
                continue
            for r in nb:
                if not content.get(r, set()) >= content[room]:
                    content.setdefault(r, set()).update(content[room])
                    frontier.append(r)
    print(f"\n[WALK-STREAMING PROPAGATION] rooms with a derived content "
          f"after BFS: {len(content)} / {len(table)}")
    n_ev = n_prop = n_unreached = n_bad = 0
    bad_rows = []
    for room in sorted(table):
        tv = table[room].get("overlay")
        th = cam_hash(tv)
        if room in bind:
            n_ev += 1          # directly event-covered (checked above)
        derived = content.get(room)
        if not derived:
            n_unreached += 1
            continue
        if room not in bind:
            n_prop += 1
        if th not in derived:
            n_bad += 1
            bad_rows.append((room, tv, sorted(derived)))
    print(f"    event-covered {n_ev}, propagated-only {n_prop}, "
          f"unreached {n_unreached}")
    if bad_rows:
        print(f"    CAMERA-CONTENT BINDING BUGS ({len(bad_rows)}): table "
              "overlay content not in the derived set:")
        for room, tv, d in bad_rows:
            print(f"      {room}: table={tv}({cam_hash(tv)}) derived={d}")
    else:
        print("    every reached room's table overlay content is in the "
              "derived set — CAMERA-CORRECT")

    if unknown_rooms:
        print(f"\nrooms derived but NOT in the table ({len(unknown_rooms)}):")
        for r in unknown_rooms:
            print(f"  {r}: derived serves {sorted({b[0] for b in bind[r]})}")

    # the ER family split (the W80 D3 focus): cross-family multi-binders
    print(f"\nmulti-binder rooms: {multi_same} same-family (benign — the "
          f"family's tables are content-identical), {multi_cross} "
          "CROSS-family")
    if multi_cross:
        for room, lst in sorted(bind.items()):
            if len({tags[b[0]] for b in lst}) > 1:
                print(f"  {room}: " + "; ".join(
                    f"{b[1]} ev[{b[2]}]->{b[0]}@{tags[b[0]]}" for b in lst))

    # ---- the ENV-LAYER RESIDUE (camera-irrelevant, honest residue) ----
    # The 36 label-level disagreements above are camera-equivalent, but the
    # room_env_table's "overlay" row ALSO carries the env metadata (field16/
    # field17/presetIdx/particleCompile/weather) and drives the SU water /
    # fire / glass FX emission (ipd2gltf.py:_OVERLAY_ENV_FX/_room_env_fx,
    # resolved per room from this very binding). So a row bound to an
    # overlay that can NEVER serve the room can ship a weather/FX label the
    # game cannot produce. Derive the per-overlay env signature from the
    # decomp and re-check every row at the LABEL level.
    print("\n[ENV-LAYER RESIDUE] (not cameras — the overlay row's env/FX "
          "metadata; see the W86-a README before acting on it)")

    # particle.c:64-73 MAP_PARTICLE_HAS_* (verbatim, VER_USA):
    SNOW_OV = {"MAP0_S00", "MAP0_S01", "MAP0_S02", "MAP1_S00", "MAP1_S06",
               "MAP2_S00", "MAP2_S02", "MAP3_S00", "MAP3_S01", "MAP3_S06",
               "MAP5_S01", "MAP5_S03", "MAP6_S00", "MAP7_S03"}
    RAIN_OV = {"MAP0_S00", "MAP1_S02", "MAP1_S03", "MAP4_S02", "MAP4_S03",
               "MAP4_S04", "MAP4_S05", "MAP5_S00", "MAP6_S00", "MAP6_S03"}
    # effects.c:220-267 WorldEnv_MapPresetSet: preset pair from field_16 +
    # MAP_INFOS Interior&activeChunks ("interior" families per map_info.c:
    # 515-531: SC SU ER ER2 HP HU are TwoActiveChunks|Interior).
    INTERIOR_FAMS = {"SC", "SU", "ER", "HP", "HU"}
    PRESET_TABLE = {1: {(True): (2, 2), (False): (1, 1)},   # D_800A9F84 / D_800A9F80
                    2: {(True): (7, 4), (False): (6, 3)},    # D_800A9F8C / D_800A9F88
                    3: {(True): (9, 9), (False): (9, 9)}}    # D_800A9F98

    def env_sig(ov):
        """(field16, field17, presetPair, particleCompile) from the decomp."""
        s = re.search(r"\.field_16\s*=\s*(\d+)", hdr16[ov])
        f16 = int(s.group(1))
        s = re.search(r"\.field_17\s*=\s*(\d+)", hdr16[ov])
        f17 = int(s.group(1)) if s else 0
        pair = PRESET_TABLE.get(f16, {(True): (1, 1), (False): (1, 1)})[
            tags[ov] in INTERIOR_FAMS]
        part = ("snow" if ov in SNOW_OV else "") + \
               ("rain" if ov in RAIN_OV else "")
        return (f16, f17, pair, part or "none")

    hdr16 = {ov: open(os.path.join(d, "header.c")).read()
             for ov, d in overlays.items()}
    sig = {ov: env_sig(ov) for ov in overlays}

    # which overlays can EVER be active? LoadOverlay targets + the new-game
    # boot (title.c:309 GameBoot_MapLoad(MapIdx_MAP0_S00)); the ONLY other
    # mapIdx writers are the LoadOverlay events themselves
    # (game_sys_states.c:630) and GameBoot_SavegameInitialize(0, ...) —
    # every caller passes 0 (title.c:304, item_screens_2.c:301). So:
    active = {"MAP0_S00"} | {
        IDX_TO_OVERLAY[e["mapIdx"]] for ov in overlays
        for e in events[ov] if e["sysState"] == SYS_LOADOVERLAY
        and e["mapIdx"] is not None}
    dead = sorted(set(overlays) - active)
    dead_rows = [(r, v["overlay"]) for r, v in table.items()
                 if v["overlay"] in dead]
    print(f"  overlays NEVER activatable in VER_USA retail (no LoadOverlay"
          f" event targets them; boot = MAP0_S00, title.c:309; the only"
          f" mapIdx setters are game_sys_states.c:630 + the boot): {dead}")
    print(f"  table rows bound to a never-activatable overlay: "
          f"{len(dead_rows)} -> "
          + ", ".join(f"{r}->{o}" for r, o in sorted(dead_rows)))

    # label-level derived server set per room (event landings + the
    # walk-streaming 4-neighborhood, this time propagating OVERLAY LABELS):
    label = {r: {b[0] for b in lst} for r, lst in bind.items()}
    frontier = list(label)
    while frontier:
        room = frontier.pop()
        t, (cx, cz) = room_tag(room), room_chunk(room)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for nb in grid.get((t, cx + dx, cz + dz), ()):
                if not label.get(nb, set()) >= label[room]:
                    label.setdefault(nb, set()).update(label[room])
                    frontier.append(nb)
    residue = []
    for room in sorted(table):
        tv = table[room]["overlay"]
        mine = label.get(room, set())
        if not mine or tv in mine:
            continue
        if sig[tv] in {sig[m] for m in mine}:
            continue   # env-identical relabel — no shipped difference
        residue.append((room, tv, sig[tv], sorted(mine),
                        sorted({sig[m] for m in mine})))
    if residue:
        print(f"  rows whose table overlay CANNOT serve the room AND whose "
              f"env signature differs from every possible server "
              f"({len(residue)}):")
        for room, tv, s0, mine, sigs in residue:
            print(f"    {room}: table={tv} env={s0} | possible servers="
                  f"{mine} env(s)={sigs} — the game ALWAYS runs the latter"
                  f" signature(s) here; the table's is unreachable")
    else:
        print("  no env-signature residue (every not-in-set row is "
              "env-identical to its possible servers)")

    # ER z-split verification (town z=0..2 vs MAP7 z=-4..-1, W80 finding)
    print("\nER z-split check (map_info.c:525-526 two-family grid):")
    er_by_family = collections.defaultdict(set)
    for room, lst in bind.items():
        if not room.startswith("ER"):
            continue
        z = int(room[4:6], 16)   # the LAST two hex chars are chunk Z
        z = z - 256 if z > 127 else z
        for serve, _, _, _, _ in lst:
            fam = "MAP7" if serve.startswith("MAP7") else "TOWN"
            er_by_family[(fam, z)]
            er_by_family[(fam, z)].add(room)
    for (fam, z) in sorted(er_by_family, key=lambda k: (k[0], k[1])):
        print(f"  {fam} serves z={z}: {len(er_by_family[(fam, z)])} rooms")

    cam_verdict = ("CLEAN" if not content_mism and not cross_tag and
                   not unknown_rooms else "FINDINGS")
    verdict = cam_verdict if not residue else (
        "CAMERA-" + cam_verdict + " (+ an ENV-layer residue of "
        f"{len(residue)} rows — NOT cameras; see the [ENV-LAYER RESIDUE] "
        "section and the README before acting)")
    print(f"\nVERDICT: {verdict}")


if __name__ == "__main__":
    main()
