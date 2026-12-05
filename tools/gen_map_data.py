#!/usr/bin/env python3
"""gen_map_data.py — the per-overlay map data tables from the decomp.

Emits tools/map_data_table.json:
  speedZones: {mapType: [{type, minX, maxX, minZ, maxZ}, ...]}   (map_info.c)
  overlays:   {MAPN_SMM: {"mapPoints": [...], "collisionTriggers": [...]}}

The map points (s_MapPoint2d) and the collision triggers
(s_CollisionTrigger) are the verbatim per-map data; the speed zones are
per map type (MAP_INFOS[tag].speedZones, map_info.c).
"""
import json, os, re, sys

DECOMP = sys.argv[1] if len(sys.argv) > 1 else "/tmp/sh1_decomp"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_data_table.json")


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
    if not os.path.exists(path):
        return []
    text = open(path).read()
    pts = []
    for rec in re.finditer(r"\{(.*?)\}", text, re.S):
        body = rec.group(1)
        if "positionX" not in body:
            continue
        d = {}
        for k in ("positionX", "positionZ"):
            m = re.search(r"\." + k + r"\s*=\s*Q12\((-?[\d.]+)f?\)", body)
            if m:
                d[k] = float(m.group(1))
        m = re.search(r"\.paperMapIdx\s*=\s*PaperMapIdx_(\w+)", body)
        if m:
            d["paperMapIdx"] = m.group(1)
        for k in ("triggerParam0", "triggerParam1"):
            m = re.search(r"\." + k + r"\s*=\s*(-?\d+)", body)
            if m:
                d[k] = int(m.group(1))
        if "positionX" in d and "positionZ" in d:
            pts.append(d)
    return pts


def parse_collision_triggers(path):
    if not os.path.exists(path):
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


def main():
    mi = open(os.path.join(DECOMP, "src/bodyprog/sys/map_info.c")).read()
    speed = parse_speed_zones(mi)
    tag2sz = parse_map_infos_tags(mi)
    speed_by_tag = {}
    for tag, tbl in tag2sz.items():
        if tbl in speed:
            speed_by_tag[tag] = speed[tbl]
    maps_dir = os.path.join(DECOMP, "src/maps")
    overlays = {}
    for d in sorted(os.listdir(maps_dir)):
        if not (d.startswith("map") and os.path.isdir(os.path.join(maps_dir, d))):
            continue
        if not os.path.isfile(os.path.join(maps_dir, d, "map_points.h")):
            continue
        ov = d.upper()
        overlays[ov] = {
            "mapPoints": parse_map_points(os.path.join(maps_dir, d, "map_points.h")),
            "collisionTriggers": parse_collision_triggers(
                os.path.join(maps_dir, d, "collision_triggers.h")),
        }
    out = {"schema": "SH1X-MAPDATA", "version": 1,
           "source": "silent-hill-decomp map_info.c SPEED_ZONES + the 43 "
                     "per-map map_points.h / collision_triggers.h tables",
           "speedZones": speed_by_tag, "overlays": overlays}
    json.dump(out, open(OUT, "w"), indent=1)
    npts = sum(len(v["mapPoints"]) for v in overlays.values())
    nct = sum(len(v["collisionTriggers"]) for v in overlays.values())
    print(f"wrote {OUT}: {len(overlays)} overlays, {npts} map points, "
          f"{nct} collision triggers, {len(speed_by_tag)} speed-zone map types")


main()
