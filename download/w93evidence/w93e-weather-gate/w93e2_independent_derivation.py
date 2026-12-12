#!/usr/bin/env python3
"""W93-E2 INDEPENDENT DERIVATION — room->overlay serving + weather gate for the
60 shipped glbs_v33 rooms, re-derived from the decomp WITHOUT reusing W93-E's
derivation logic wholesale (this is a fresh write; only the room roster is read
from the PoC). Fixes W93-E's derive_weather_gate.py blind spot: header.c rows
that bind mapInfo via numeric index (e.g. map5_s03/header.c:37 &MAP_INFOS[9])
were invisible to its MapType_ regex.

Everything cited:
  - particle.c:64-76   MAP_PARTICLE_HAS_SNOW / HAS_RAIN / USE_PARTICLES
  - particle.c:3758-3799  Particle_EnvironmentSet recipe (0 none,1 snow,2 snow+,
                       5 rain,6 rain+)
  - map.h:109-128 + map_info.c:515-532  MapType order == MAP_INFOS rows
  - header.c field_16/field_17/mapInfo per overlay
  - map_points.{h,inc} positions (Q12) -> 40 m cells (CHUNK_SIZE 40.0,
    ipd.h; WorldMap_ChunkLoad map.c:760-763)
"""
import json, os, re, glob, struct

DEC = "/home/z/work/silent-hill-decomp/src"
POC = "/home/z/w93e2-tree"

# ---- 1. compile gates, VERBATIM from particle.c:64-76 ----
pc = open(f"{DEC}/maps/common/particles/particle.c").read()
snow = sorted(set(re.findall(r"defined\((MAP\d+_S\d+)\)", re.search(
    r"#define MAP_PARTICLE_HAS_Snow".replace("Snow","SNOW") + r"(.*?)\n\n", pc, re.S).group(1))))
rain = sorted(set(re.findall(r"defined\((MAP\d+_S\d+)\)", re.search(
    r"#define MAP_PARTICLE_HAS_RAIN(.*?)\n\n", pc, re.S).group(1))))
def gate(ov):
    s, r = ov in snow, ov in rain
    return "snow+rain" if s and r else "snow" if s else "rain" if r else "none"
RECIPE = {0: "none", 1: "snow", 2: "snow+", 5: "rain", 6: "rain+"}  # particle.c:3758-3799

# ---- 2. MapType enum (map.h:109-128) + MAP_INFOS rows (map_info.c:515-532) ----
enum_h = open(DEC.rsplit("/src",1)[0] + "/include/bodyprog/map/map.h").read()
enums = re.findall(r"MapType_(\w+)\s*=\s*(\d+)", enum_h)
enums = [n for n, _ in sorted(enums, key=lambda t: int(t[1]))]
mi = open(f"{DEC}/bodyprog/sys/map_info.c").read()
rows = re.findall(r"\{\s*(?:NO_VALUE|FILE_[A-Z0-9_]+),\s*\"(\w+)\",\s*(MapFlag_[\w| ]+?)\s*,", mi)
assert len(rows) == 16, len(rows)
TAGS = [r[0] for r in rows]           # tag by MapType index
FLAGS = [r[1] for r in rows]

# ---- 3. per-overlay facts (numeric mapInfo bind FIXED) ----
overlays = {}
for d in sorted(glob.glob(f"{DEC}/maps/map*_*")):
    ov = os.path.basename(d).upper()
    if not re.match(r"MAP\d+_S\d+$", ov):
        continue
    hdr = open(f"{d}/header.c", errors="replace").read()
    f16 = int(re.search(r"\.field_16\s*=\s*(\d+)", hdr).group(1))
    f17 = int(re.search(r"\.field_17\s*=\s*(\d+)", hdr).group(1))
    mt = re.search(r"\.mapInfo\s*=\s*&MAP_INFOS\[(?:MapType_(\w+)|(\d+))\]", hdr)
    idx = None
    if mt:
        if mt.group(2) is not None:
            idx = int(mt.group(2))
        else:
            idx = enums.index(mt.group(1)) if mt.group(1) in enums else None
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
    overlays[ov] = dict(f16=f16, f17=f17, tag=TAGS[idx] if idx is not None else None,
                        flags=FLAGS[idx] if idx is not None else None,
                        cells=cells, npoints=len(points))
bad = [ov for ov, o in overlays.items() if o["tag"] is None]
print("overlays with unparsable mapInfo:", bad or "none")

# ---- 4. the 60 shipped rooms ----
rooms = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{POC}/glbs_v33/*.glb"))
print(f"rooms: {len(rooms)}")
KNOWN = sorted({t for t in TAGS}, key=len, reverse=True)
def cell(room):
    for tag in KNOWN:
        if room.startswith(tag) and len(room) == len(tag) + 4:
            hx = int(room[len(tag):len(tag)+2], 16)
            hz = int(room[len(tag)+2:], 16)
            return ((hx - 256 if hx > 127 else hx), (hz - 256 if hz > 127 else hz), tag)
    raise SystemExit(room)

def read_env(path):
    data = open(path, "rb").read()
    clen = struct.unpack_from("<I", data, 12)[0]
    j = json.loads(data[20:20+clen].decode())
    return j["scenes"][0]["extras"]["SH1X"].get("env", {})

out = []
for room in rooms:
    cx, cz, tag = cell(room)
    cover = {ov: o["cells"][(cx, cz)] for ov, o in overlays.items()
             if o["tag"] == tag and (cx, cz) in o["cells"]}
    near = {}
    if not cover:
        for ov, o in overlays.items():
            if o["tag"] != tag:
                continue
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if (cx+dx, cz+dz) in o["cells"]:
                        near[ov] = near.get(ov, 0) + o["cells"][(cx+dx, cz+dz)]
    win = max(cover or near, key=lambda k: (cover or near)[k]) if (cover or near) else None
    o = overlays[win] if win else None
    g = gate(win) if win else "none"
    w = RECIPE.get(o["f17"], "none") if o else "none"
    if g == "none":
        w = "none"
    t = json.load(open(f"{POC}/tools/room_env_table.json")).get(room, {})
    env = read_env(f"{POC}/glbs_v33/{room}.glb")
    out.append(dict(room=room, cell=f"({cx},{cz})", tag=tag,
                    cover=cover or near, inferred=bool(near and not cover),
                    win=win, gate=g, f16=o["f16"] if o else None,
                    f17=o["f17"] if o else None, weather=w,
                    tbl_overlay=t.get("overlay"), tbl_pc=t.get("particleCompile"),
                    tbl_w=t.get("weather"), tbl_f17=t.get("field17"),
                    glb_overlay=env.get("overlay"), glb_pc=env.get("particleCompile"),
                    glb_w=env.get("weather"), glb_f17=env.get("field17"),
                    glb_f16=env.get("field16")))

print(f"\n{'ROOM':8s} {'CELL':8s} {'WINNER':10s} {'GATE':9s} {'W':6s} {'tblOVL':10s} {'glbOVL':10s} {'tblW':6s} {'glbW':6s} NOTES")
for r in out:
    notes = []
    if r["win"] != r["tbl_overlay"]: notes.append("TBL-OVL-DIFF")
    if r["win"] != r["glb_overlay"]: notes.append("GLB-OVL-DIFF")
    if r["tbl_overlay"] != r["glb_overlay"]: notes.append("TBL-VS-GLB")
    if r["glb_pc"] != r["gate"]: notes.append(f"GLB-PC({r['glb_pc']})")
    if r["glb_w"] != r["weather"]: notes.append(f"GLB-W({r['glb_w']})")
    if r["tbl_pc"] != r["gate"]: notes.append(f"TBL-PC({r['tbl_pc']})")
    if r["tbl_w"] != r["weather"]: notes.append(f"TBL-W({r['tbl_w']})")
    print(f"{r['room']:8s} {r['cell']:8s} {str(r['win']):10s} {r['gate']:9s} {r['weather']:6s} "
          f"{str(r['tbl_overlay']):10s} {str(r['glb_overlay']):10s} {str(r['tbl_w']):6s} {str(r['glb_w']):6s} {' '.join(notes)}")
json.dump(out, open(os.path.join(os.path.dirname(__file__), "w93e2_derivation.json"), "w"), indent=1)
print("\nwrote w93e2_derivation.json")
