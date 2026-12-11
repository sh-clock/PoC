#!/usr/bin/env python3
"""W93-E GROUND-TRUTH PROBE — the per-overlay WEATHER COMPILE GATE re-derived
from the decomp (no PoC table input except the room roster). Every value is
cited to decomp file:line.

Chain:
  1. particle.c:64-76  MAP_PARTICLE_HAS_SNOW / HAS_RAIN / USE_PARTICLES (parsed
     VERBATIM from the source — the probe fails if the file drifts).
  2. Per overlay (src/maps/mapN_sMM/): header.c field_16/field_17/mapInfo;
     map_points.{h,inc} s_MapPoint2d positions (Q12) -> 40 m chunks
     (CHUNK_SIZE 40.0f, include/bodyprog/formats/ipd.h; WorldMap_ChunkLoad
     map.c:760-763 FLOOR_TO_STEP(Q12_TO_Q8(pos), Q8(CHUNK_SIZE))).
  3. Per room (60 shipped glbs_v33): cell from the filename hex pair
     (WorldMap_MakeGrid map.c:386-419, ConvertHexToS8); covering overlays =
     overlays whose map_points own >=1 point in that cell; the primary =
     share-weighted (most points) pick — the derive_room_env.py contract.
  4. field_17 recipe -> weather label (Particle_EnvironmentSet particle.c:3758-
     3799: 0 none, 1 snow, 2 snow+, 5 rain, 6 rain+), GATED by the overlay's
     compile lists (an overlay in neither list compiles the barebones system
     — particle.c:100-103 — NO particles, whatever field_17 says).
  5. field_16 + MAP_INFOS flags -> the WorldEnv pair (effects.c:220-267,
     D_800A9F80..A98 effects.c:23-31, MAP_INFOS map_info.c:515-532).
  6. The family compile gates: the #include sites of the family .c files
     (fire.c/glass.c/acid.c/smoke.c/water.c/drool.c).
"""
import json, os, re, sys, glob

DEC = "/home/z/work/silent-hill-decomp/src"
POC = "/home/z/work/PoC"

# ---------- 1. the compile gate, VERBATIM from particle.c ----------
pc = open(f"{DEC}/maps/common/particles/particle.c").read()
m = re.search(r"#define MAP_PARTICLE_HAS_SNOW(.*?)\n\n", pc, re.S)
snow_block = m.group(1)
m = re.search(r"#define MAP_PARTICLE_HAS_RAIN(.*?)\n\n", pc, re.S)
rain_block = m.group(1)
def names(block):
    return sorted(set(re.findall(r"defined\((MAP\d_S\d+)\)", block)))
SNOW = names(snow_block)
RAIN = names(rain_block)
PARTICLES = sorted(set(SNOW) | set(RAIN))
print("== particle.c:64-76 (parsed verbatim) ==")
print("  MAP_PARTICLE_HAS_SNOW  (%d):" % len(SNOW), " ".join(SNOW))
print("  MAP_PARTICLE_HAS_RAIN  (%d):" % len(RAIN), " ".join(RAIN))
print("  MAP_USE_PARTICLES      (%d):" % len(PARTICLES), " ".join(PARTICLES))
assert "MAP7_S00" not in PARTICLES and "MAP7_S01" not in PARTICLES and "MAP7_S02" not in PARTICLES

# ---------- 2. per-overlay facts ----------
FAM_INCLUDES = {}   # overlay -> set(family)
for path in glob.glob(f"{DEC}/maps/map*_*/*.c"):
    src = open(path, errors="replace").read()
    for fam in ("fire", "glass", "acid", "smoke", "water", "drool"):
        if f"particles/{fam}.c" in src:
            ov = os.path.basename(os.path.dirname(path)).upper()
            FAM_INCLUDES.setdefault(ov, set()).add(fam)

MAPFLAGS = {}  # MapType -> flags (map_info.c:515-532)
mi = open(f"{DEC}/bodyprog/sys/map_info.c").read()
TYPES = []   # (tag, flags) in e_MapType order (map.h:109-129 == MAP_INFOS rows)
for mm in re.finditer(r"\{\s*(?:NO_VALUE|FILE_[A-Z0-9_]+),\s*\"(\w+)\",\s*(MapFlag_\w+(?:\s*\|\s*MapFlag_\w+)*)\s*,", mi):
    TYPES.append((mm.group(1), mm.group(2)))
assert len(TYPES) == 16, len(TYPES)

overlays = {}
for d in sorted(glob.glob(f"{DEC}/maps/map*_*")):
    ov = os.path.basename(d).upper()
    if not re.match(r"MAP\d_S\d+$", ov):
        continue
    hdr = open(f"{d}/header.c", errors="replace").read()
    f16 = int(re.search(r"\.field_16\s*=\s*(\d+)", hdr).group(1))
    f17 = int(re.search(r"\.field_17\s*=\s*(\d+)", hdr).group(1))
    mt = re.search(r"\.mapInfo\s*=\s*&MAP_INFOS\[(MapType_\w+)\]", hdr)
    # e_MapType order (include/bodyprog/map/map.h:109-129) == MAP_INFOS row order
    root = DEC.rsplit("/src", 1)[0]
    enum_h = open(root + "/include/bodyprog/map/map.h").read()
    enums = re.findall(r"MapType_(\w+)\s*=\s*\d+", enum_h)
    row = None
    if mt:
        mtname = mt.group(1)[len("MapType_"):]
        idx = enums.index(mtname) if mtname in enums else None
        row = TYPES[idx] if idx is not None and idx < len(TYPES) else None
    points = []
    for pf in ("map_points.h", "map_points.inc"):
        p = f"{d}/{pf}"
        if os.path.exists(p):
            text = open(p).read()
            for rec in re.finditer(r"\{(.*?)\}", text, re.S):
                b = rec.group(1)
                mx = re.search(r"\.positionX\s*=\s*Q12\((-?[\d.]+)f?\)", b)
                mz = re.search(r"\.positionZ\s*=\s*Q12\((-?[\d.]+)f?\)", b)
                if mx and mz:
                    points.append((float(mx.group(1)), float(mz.group(1))))
            break
    cells = {}
    for (x, z) in points:
        cells.setdefault((int(x // 40), int(z // 40)), 0)
        cells[(int(x // 40), int(z // 40))] += 1
    overlays[ov] = dict(f16=f16, f17=f17, mapType=(mt.group(1) if mt else None),
                        tag=row[0] if row else None, flags=row[1] if row else None,
                        npoints=len(points), cells=cells,
                        families=sorted(FAM_INCLUDES.get(ov, [])))
print("\n== per-overlay facts (header.c + map_points + family #includes) ==")
for ov in sorted(overlays):
    o = overlays[ov]
    gate = "snow" if ov in SNOW and ov not in RAIN else "rain" if ov in RAIN and ov not in SNOW \
        else "snow+rain" if ov in RAIN and ov in SNOW else "none"
    print(f"  {ov} f16={o['f16']} f17={o['f17']} tag={o['tag']} pts={o['npoints']:4d} "
          f"gate={gate:9s} fam={','.join(o['families']) or '-'}")

# ---------- 3. the 60 shipped rooms ----------
rooms = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{POC}/glbs_v33/*.glb"))
KNOWN_TAGS = sorted({t[0] for t in TYPES}, key=len, reverse=True)  # DRU before DR
def cell(room):
    # the tag is a MAP_INFOS mapType tag (map_info.c:515-531) — try longest
    # first so hex letters (SCFD00/ERFCFC/SUFFFF) never join the tag.
    for tag in KNOWN_TAGS:
        if room.startswith(tag) and len(room) == len(tag) + 4:
            hx = int(room[len(tag):len(tag)+2], 16)
            hz = int(room[len(tag)+2:len(tag)+4], 16)
            return ((hx - 256 if hx > 127 else hx), (hz - 256 if hz > 127 else hz), tag)
    raise SystemExit(f"unparsable room name {room!r}")

RECIPE = {0: "none", 1: "snow", 2: "snow+", 5: "rain", 6: "rain+"}
def gate_of(ov):
    s, r = ov in SNOW, ov in RAIN
    return ("snow" if s and not r else "rain" if r and not s else
            "snow+rain" if s and r else "none")

PAIR = {(1,0):(1,1), (1,1):(2,2), (2,0):(6,3), (2,1):(7,4), (3,0):(9,9), (3,1):(9,9)}

rows = []
for room in rooms:
    cx, cz, tag = cell(room)
    cand = {}
    for ov, o in overlays.items():
        if o["tag"] != tag:
            continue
        if (cx, cz) in o["cells"]:
            cand[ov] = o["cells"][(cx, cz)]
    if not cand:
        # walk-streamed room: no direct point in the cell — the nearest cell
        # owned by a same-tag overlay (the neighbor-streamed inference)
        near = {}
        for ov, o in overlays.items():
            if o["tag"] != tag:
                continue
            for (x, z) in ((cx+dx, cz+dz) for dx in (-1,0,1) for dz in (-1,0,1)):
                if (x, z) in o["cells"]:
                    near[ov] = near.get(ov, 0) + o["cells"][(x, z)]
        win, pts = (max(near.items(), key=lambda kv: kv[1]) if near else (None, 0))
        inferred = True
    else:
        win, pts = max(cand.items(), key=lambda kv: kv[1])
        inferred = False
    o = overlays[win] if win else None
    g = gate_of(win) if win else "none"
    w = RECIPE.get(o["f17"], "none") if o else "none"
    if g == "none":
        w = "none"   # THE GATE: barebones system, no particles ever
    flags = (o["flags"] or "") if o else ""
    interior = "MapFlag_Interior" in flags
    active = ("MapFlag_OneActiveChunks" in flags or "MapFlag_TwoActiveChunks" in flags) and interior
    pair = PAIR[(o["f16"], 1 if active else 0)] if o else (1,1)
    rows.append(dict(room=room, cell=f"({cx},{cz})", tag=tag, inferred=inferred,
                     derivedOverlay=win, cover=dict(sorted(cand.items())),
                     field16=o["f16"], field17=o["f17"], gate=g, weather=w,
                     pair=list(pair), families=o["families"]))

# ---------- 4. compare vs the PoC table + extras ----------
tab = json.load(open(f"{POC}/tools/room_env_table.json"))
import struct
def read_sh1x(path):
    with open(path, "rb") as f:
        data = f.read()
    clen, ct = struct.unpack_from("<II", data, 12)
    j = json.loads(data[20:20+clen].decode())
    return j["scenes"][0]["extras"]["SH1X"]

mism = []
for r in rows:
    t = tab.get(r["room"])
    gl = read_sh1x(f"{POC}/glbs_v33/{r['room']}.glb")
    env = gl.get("env", {})
    chk = {
        "overlay": t["overlay"] == r["derivedOverlay"],
        "field16": t["field16"] == r["field16"],
        "field17": t["field17"] == r["field17"],
        "particleCompile": t["particleCompile"] == (r["gate"] if r["gate"] != "snow+rain" else "snow+rain"),
        "weather": t["weather"] == r["weather"],
        "pair": (t["presetIdx0"], t["presetIdx1"]) == tuple(r["pair"]),
        "glb_overlay": env.get("overlay") == r["derivedOverlay"],
        "glb_pc": env.get("particleCompile") == r["gate"],
        "glb_weather": env.get("weather") == r["weather"],
        "glb_f17_verbatim": env.get("field17") == r["field17"],
        "glb_f16_verbatim": env.get("field16") == r["field16"],
        "glb_pair": (env.get("presetIdx0"), env.get("presetIdx1")) == tuple(r["pair"]),
    }
    r["ok"] = all(chk.values())
    if not r["ok"]:
        r["fail"] = [k for k, v in chk.items() if not v]
        mism.append(r["room"])

print("\n== ROOM -> OVERLAY -> GATE (the definitive 60-row table) ==")
hdr = f"{'ROOM':8s} {'CELL':8s} {'OVERLAY':9s} {'GATE':9s} {'F16':>3s} {'F17':>3s} {'WEATHER':8s} {'PAIR':6s} {'FAMILIES':18s} {'OK'}"
print(hdr)
for r in rows:
    print(f"{r['room']:8s} {r['cell']:8s} {r['derivedOverlay']:9s} {r['gate']:9s} "
          f"{r['field16']:3d} {r['field17']:3d} {r['weather']:8s} "
          f"({r['pair'][0]},{r['pair'][1]})   {','.join(r['families']) or '-':18s} "
          f"{'OK' if r['ok'] else 'FAIL ' + ','.join(r.get('fail', []))}"
          + (" [inferred]" if r["inferred"] else ""))
print(f"\nDERIVED-OK: {sum(1 for r in rows if r['ok'])}/60   MISMATCHES: {mism or 'NONE'}")

# the Nowhere claim check
nowhere = [r for r in rows if r["derivedOverlay"] and r["derivedOverlay"].startswith("MAP7_S0")]
print(f"\nNOWHERE (map7_s00/s01/s02) shipped rooms: {len(nowhere)}")
for r in nowhere:
    print(f"  {r['room']:8s} {r['derivedOverlay']} field17={r['field17']} gate={r['gate']} -> weather {r['weather']}"
          + ("" if r["weather"] == "none" else "  !!! RAIN"))
json.dump(rows, open(os.path.join(os.path.dirname(__file__), "w93e_room_gate_table.json"), "w"), indent=1)
print("\nwrote w93e_room_gate_table.json")
