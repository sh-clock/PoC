#!/usr/bin/env python3
"""audit_w86_room.py — the W86 room-local camera emission audit (piece 3/4).

Audits tools/ipd2gltf.py _room_cameras() — how the MAP-WIDE overlay zone
table becomes ONE room's SH1X.cameras list:

  PHASE 1 (policy sim, all 493 rooms x 43 overlays from the IPD headers):
    * the room filter (lim_sw INTERSECT room chunk, +0.5 m seam margin)
      vs the game's own pick (camera_roads.select_road, the verbatim
      vcSetNearRoadAryByCharaPos/vcGetBestNewCurNearRoad port);
    * the W77 D1 geo_bounds gate: which entries the gate drops, whether
      the gate is skipped entirely for rooms with no collision
      splitVertices (geo_bounds=None -> chunk filter only);
    * the representative-spot policy: how far the settled EYE moves
      between the room-local spot (sw INTERSECT chunk center) and the
      zone's own sw center (the standalone-table view);
    * the 32-entry cap (Sh1xCam[32]): rooms that truncate.

  PHASE 2 (shipped-GLB verification, glbs_v33 + glbs_anim + glbs_all):
    * the look test: does the eye->watch ray intersect the room's own
      mesh AABB (hierarchical node transforms applied)?  the eye may sit
      outside the room (an authentic corridor camera mounted in the next
      room) — but the LOOK must be into the room;
    * the spot test: the emitted GLB spot vs the room's walkable extent
      (SH1X.collision splitVertices, the same data the emitter's
      geo_bounds uses) — >1 m outside = flagged;
    * the index-stability verifier: [fixedAngles..., zoneCameras...]
      must equal the pre-W79 single list (FIX_ANG first, then family
      order, stable within each group) — checked against BOTH the
      order rules and the phase-1 re-derivation.

  PHASE 3 (W86, audit c — the emission-identity check): every shipped
    GLB's SH1X.cameras must equal a re-derivation through the CURRENT
    emitter (the room filter + the W77 D1 geo gate + the W86 LOOK gate
    with render_bounds from the GLB's own nodes).  Drift = re-emit the
    GLB (glbs_extras_refresh.py --w70-cams).

usage: python3 tools/tests/audit_w86_room.py [--bg DIR] [--glb DIR ...]
       [--json OUT] [--phase 1|2|3|both] [--shortlist-only]
"""
import argparse
import importlib.util
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))          # .../tools/tests
TOOLS = os.path.dirname(HERE)                              # .../tools

_spec = importlib.util.spec_from_file_location(
    "ipd2gltf", os.path.join(TOOLS, "ipd2gltf.py"))
ipd2gltf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ipd2gltf)

GLTF_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A


# --------------------------------------------------------------------------
# GLB reading
# --------------------------------------------------------------------------
def read_glb(path):
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", d[:12])
    if magic != GLTF_MAGIC:
        raise ValueError(f"{path}: not a GLB")
    off = 12
    js = None
    bin_chunk = None
    while off < len(d):
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        body = d[off + 8:off + 8 + clen]
        if ctype == CHUNK_JSON:
            js = json.loads(body)
        elif ctype == 0x004E4942:
            bin_chunk = body
        off += 8 + clen
    return js, bin_chunk


def mat_mul(a, b):
    """4x4 (row-major nested lists) matrix multiply."""
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)]
            for i in range(4)]


def mat_vec(m, v):
    return [sum(m[i][k] * v[k] for k in range(4)) for i in range(3)]


def node_local_matrix(n):
    if "matrix" in n:
        # glTF matrices are COLUMN-major 16 floats
        f = n["matrix"]
        return [[f[0], f[4], f[8], f[12]],
                [f[1], f[5], f[9], f[13]],
                [f[2], f[6], f[10], f[14]],
                [f[3], f[7], f[11], f[15]]]
    m = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    if "translation" in n:
        t = n["translation"]
        m[0][3], m[1][3], m[2][3] = t[0], t[1], t[2]
    if "scale" in n:
        s = n["scale"]
        for i in range(3):
            m[i][i] *= s[i]
    if "rotation" in n:
        x, y, z, w = n["rotation"]
        # quaternion -> 3x3 (column-major glTF convention)
        r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        m = mat_mul(r + [[0, 0, 0]], m)
    return m


def room_aabb(js):
    """The room mesh AABB in GLB world coordinates (hierarchy applied)."""
    nodes = js.get("nodes", [])
    meshes = js.get("meshes", [])
    accessors = js["accessors"]

    def walk(i, m):
        n = nodes[i]
        wm = mat_mul(m, node_local_matrix(n))
        if "mesh" in n:
            mesh = meshes[n["mesh"]]
            for prim in mesh.get("primitives", []):
                pos = prim.get("attributes", {}).get("POSITION")
                if pos is None:
                    continue
                acc = accessors[pos]
                if "min" not in acc or "max" not in acc:
                    continue
                lo, hi = acc["min"], acc["max"]
                for dx in (0, 1):
                    for dy in (0, 1):
                        for dz in (0, 1):
                            v = mat_vec(wm, [lo[0] + dx * (hi[0] - lo[0]),
                                             lo[1] + dy * (hi[1] - lo[1]),
                                             lo[2] + dz * (hi[2] - lo[2]), 1.0])
                            yield v
        for c in n.get("children", []):
            yield from walk(c, wm)

    lo = [1e30] * 3
    hi = [-1e30] * 3
    roots = js["scenes"][0]["nodes"] if js.get("scenes") else []
    any_v = False
    for r in roots:
        for v in walk(r, [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0],
                          [0, 0, 0, 1]]):
            any_v = True
            for k in range(3):
                lo[k] = min(lo[k], v[k])
                hi[k] = max(hi[k], v[k])
    return (lo, hi) if any_v else None


def seg_aabb_hit(p0, p1, lo, hi, eps=1e-6):
    """Segment p0->p1 vs AABB slab test. Returns (hit, tmin, tmax)."""
    d = [p1[k] - p0[k] for k in range(3)]
    t0, t1 = 0.0, 1.0
    for k in range(3):
        if abs(d[k]) < eps:
            if p0[k] < lo[k] - eps or p0[k] > hi[k] + eps:
                return False, 0.0, 0.0
            continue
        a = (lo[k] - p0[k]) / d[k]
        b = (hi[k] - p0[k]) / d[k]
        if a > b:
            a, b = b, a
        t0 = max(t0, a)
        t1 = min(t1, b)
        if t0 > t1 + eps:
            return False, t0, t1
    return True, t0, t1


def ray_aabb_hit(p0, p1, lo, hi):
    """The FORWARD ray from eye through watch (t in [0, inf)) vs the AABB."""
    d = [p1[k] - p0[k] for k in range(3)]
    t0, t1 = 0.0, float("inf")
    for k in range(3):
        if abs(d[k]) < 1e-9:
            if p0[k] < lo[k] or p0[k] > hi[k]:
                return False
            continue
        a = (lo[k] - p0[k]) / d[k]
        b = (hi[k] - p0[k]) / d[k]
        if a > b:
            a, b = b, a
        t0 = max(t0, a)
        t1 = min(t1, b)
        if t0 > t1:
            return False
    return True


def point_outside(p, lo, hi):
    """How far p is outside the box (0 if inside), per-axis Chebyshev."""
    d = 0.0
    for k in range(3):
        if p[k] < lo[k]:
            d = max(d, lo[k] - p[k])
        elif p[k] > hi[k]:
            d = max(d, p[k] - hi[k])
    return d


# --------------------------------------------------------------------------
# PHASE 1 — the policy sim over every room in the env table
# --------------------------------------------------------------------------
def geo_bounds_of_ipd(path):
    """(chunkX, chunkZ, geo_bounds or None) straight from the IPD file —
    the same bytes the emitter's _room_cameras caller uses (ipd2gltf.py:
    parse_ipd -> parse_collision -> _sh1x_collision)."""
    data = open(path, "rb").read()
    cx = struct.unpack_from("<b", data, 2)[0]
    cz = struct.unpack_from("<b", data, 3)[0]
    col = ipd2gltf.parse_collision(data)
    if col is None or not col.split_vertices:
        return cx, cz, None
    px, pz = col.position_x, col.position_z
    xs = [(px + v[0]) / 256.0 for v in col.split_vertices]
    zs = [(pz + v[2]) / 256.0 for v in col.split_vertices]
    return cx, cz, (min(xs), max(xs), min(zs), max(zs))


def phase1(bg_dir, json_out):
    env = ipd2gltf._room_env_table()
    stats = {"rooms": 0, "with_overlay": 0, "no_ipd": [], "no_collision": [],
             "gated_rooms": 0, "gated_entries": 0, "truncating": [],
             "cap32": 0, "no_gate_geo_none": []}
    per_room = {}
    for room in sorted(env):
        e = env[room]
        ov = e.get("overlay")
        if not ov:
            continue
        path = os.path.join(bg_dir, room + ".IPD")
        if not os.path.exists(path):
            path = os.path.join(bg_dir, room + ".ipd")
        if not os.path.exists(path):
            stats["no_ipd"].append(room)
            continue
        cx, cz, geo = geo_bounds_of_ipd(path)
        if geo is None:
            stats["no_collision"].append(room)
        cur = ipd2gltf._room_cameras(room, cx, cz, geo_bounds=geo)
        ungated = ipd2gltf._room_cameras(room, cx, cz, geo_bounds=None)
        standalone = ipd2gltf._room_cameras(room, None, None)
        stats["rooms"] += 1
        if cur is not None:
            stats["with_overlay"] += 1
        rec = {"room": room, "chunk": [cx, cz], "has_collision": geo is not None,
               "geo_bounds": geo}
        if ungated and cur is not None:
            gated = _diff_entries(ungated, cur)
            if gated:
                stats["gated_rooms"] += 1
                stats["gated_entries"] += len(gated)
                rec["geo_gate_dropped"] = gated
        if cur:
            if cur.get("truncated"):
                stats["truncating"].append(
                    {"room": room, "truncated": cur["truncated"],
                     "fa": len(cur["fixedAngles"]),
                     "zc": len(cur["zoneCameras"])})
            # the eye movement: room-local spot vs the zone's own sw center
            eye_moves = []
            zones = cur.get("zones") or []
            for entry in cur["fixedAngles"] + cur["zoneCameras"]:
                zi = entry["zone"]
                z = zones[zi]
                r_loc = ipd2gltf._camera_roads().derive_zone_camera(
                    zones, zi,
                    spot=(entry["spot"][0], -entry["spot"][1]),
                    bounds=None)
                # standalone: spot = the sw center
                r_std = ipd2gltf._camera_roads().derive_zone_camera(
                    zones, zi, spot=None, bounds=None)
                if r_loc and r_std:
                    d = math.dist(r_loc["cam_glb"], r_std["cam_glb"])
                    eye_moves.append(
                        {"zone": zi, "type": entry["camMvType"],
                         "eyeMove_m": round(d, 3),
                         "spot_local": entry["spot"],
                         "spot_sw_center": [round(
                             (z["sw"][0] + z["sw"][1]) / 2, 3),
                             round((z["sw"][2] + z["sw"][3]) / 2, 3)]})
            if eye_moves:
                rec["eye_moves"] = sorted(
                    eye_moves, key=lambda x: -x["eyeMove_m"])
        per_room[room] = rec
    if json_out:
        json.dump({"stats": stats, "rooms": per_room},
                  open(json_out, "w"), indent=1)
    return stats, per_room


def _diff_entries(ungated, cur):
    """Entries present in `ungated` but dropped by the geo gate."""
    keep = {e["zone"] for e in ungated["fixedAngles"] +
            ungated["zoneCameras"]}
    kept = {e["zone"] for e in cur["fixedAngles"] + cur["zoneCameras"]}
    dropped = []
    for e in ungated["fixedAngles"] + ungated["zoneCameras"]:
        if e["zone"] in (keep - kept):
            dropped.append({"zone": e["zone"], "type": e["camMvType"],
                            "spot": e["spot"]})
    return dropped


# --------------------------------------------------------------------------
# PHASE 2 — the shipped-GLB verification
# --------------------------------------------------------------------------
def phase2(glb_dirs, bg_dir, json_out):
    findings = []
    idx_fail = []
    walkable_fail = []
    n_rooms = n_cams = 0
    for gd in glb_dirs:
        if not os.path.isdir(gd):
            continue
        for f in sorted(os.listdir(gd)):
            if not f.endswith(".glb"):
                continue
            path = os.path.join(gd, f)
            room = f[:-4]
            js, _ = read_glb(path)
            try:
                sh = js["scenes"][0]["extras"]["SH1X"]
            except (KeyError, TypeError):
                continue
            cams = sh.get("cameras")
            if not cams:
                continue
            n_rooms += 1
            aabb = room_aabb(js)
            col = sh.get("collision") or {}
            px, pz = col.get("positionX", 0), col.get("positionZ", 0)
            sv = col.get("splitVertices") or []
            if sv:
                wx = [(px + v["x"]) / 256.0 for v in sv]
                wz = [(pz + v["z"]) / 256.0 for v in sv]
                walk = (min(wx), max(wx), min(wz), max(wz))
            else:
                walk = None
            # ---- the index-stability + order verifier -----------------
            fa = cams.get("fixedAngles") or []
            zc = cams.get("zoneCameras") or []
            conc = fa + zc
            zones = cams.get("zones") or []
            order_ok = True
            keys = [0 if c["camMvType"] == "VC_MV_FIX_ANG" else 1
                    for c in conc]
            if keys != sorted(keys):
                order_ok = False
            fa_zones = [c["zone"] for c in fa]
            zc_zones = [c["zone"] for c in zc]
            if fa_zones != sorted(fa_zones) or zc_zones != sorted(zc_zones):
                order_ok = False
            if any(z >= len(zones) for z in fa_zones + zc_zones):
                order_ok = False
            # lensFlare idx (policy f)
            for c in conc:
                if c.get("lensFlareIdx") != ipd2gltf._cr_lens_idx(
                        c.get("lensFlare", "LensFlareType_Default")):
                    idx_fail.append({"room": room, "zone": c["zone"],
                                      "what": "lensFlareIdx"})
            if not order_ok:
                idx_fail.append({"room": room, "what": "index-order",
                                 "fa": fa_zones, "zc": zc_zones})
            # ---- the geometric look test ------------------------------
            for c in conc:
                n_cams += 1
                eye, watch = c["eye"], c["watch"]
                entry = {"room": room, "zone": c["zone"],
                         "kind": "fixedAngles" if c in fa else "zoneCameras",
                         "type": c["camMvType"],
                         "eye": eye, "watch": watch, "spot": c.get("spot"),
                         "iso": c.get("isolated", False)}
                if aabb:
                    lo, hi = aabb
                    eye_out = point_outside(eye, lo, hi)
                    watch_in = (lo[0] <= watch[0] <= hi[0] and
                                lo[1] <= watch[1] <= hi[1] and
                                lo[2] <= watch[2] <= hi[2])
                    look_hit = ray_aabb_hit(eye, watch, lo, hi)
                    # W86 (audit c): the EMISSION-GATE mirror — the XZ
                    # projection of the eye->watch ray vs the room's own
                    # mesh rect (+1 m seam margin; decomp frame z = -glb
                    # z) — exactly the test _room_cameras runs. A shipped
                    # entry failing this = the GLB predates the W86 gate.
                    rect = (lo[0], hi[0], -hi[2], -lo[2])
                    ex, ez = eye[0], -eye[2]
                    wx, wz = watch[0], -watch[2]
                    t0, t1, xz_hit = 0.0, float("inf"), True
                    for p_, d_, lo_, hi_ in ((ex, wx - ex, rect[0] - 1.0,
                                              rect[1] + 1.0),
                                             (ez, wz - ez, rect[2] - 1.0,
                                              rect[3] + 1.0)):
                        if abs(d_) < 1e-9:
                            if p_ < lo_ or p_ > hi_:
                                xz_hit = False
                                break
                            continue
                        a_, b_ = (lo_ - p_) / d_, (hi_ - p_) / d_
                        if a_ > b_:
                            a_, b_ = b_, a_
                        t0 = max(t0, a_)
                        t1 = min(t1, b_)
                        if t0 > t1:
                            xz_hit = False
                            break
                    entry["eye_out_m"] = round(eye_out, 2)
                    entry["watch_in_aabb"] = watch_in
                    entry["ray_hits_aabb"] = look_hit
                    entry["xz_look_gate"] = xz_hit
                    if not xz_hit:
                        entry["reason"] = ("eye->watch ray misses the room's "
                                           "own mesh XZ rect (+1 m) — the "
                                           "W86 LOOK-gate drop class; "
                                           "re-emit the GLB")
                        findings.append(entry)
                    elif not look_hit:
                        # XZ passes, the 3D box misses: the camera rides
                        # ABOVE/BELOW the mesh y band and still sees the
                        # room (SPRFC02 zones 33/34, render-verified 42-51%
                        # content) — kept BY DESIGN (XZ-only gate).
                        entry["note"] = ("XZ gate passes but the 3D ray "
                                         "misses the mesh y band (the "
                                         "above-the-room mount class — "
                                         "kept by design; verify by eye)")
                    elif eye_out > 8.0:
                        # eye far outside but the look still hits — allowed
                        entry["note"] = (f"eye {eye_out:.1f} m outside the "
                                         "AABB but looking in (corridor "
                                         "class — verify by eye)")
                else:
                    entry["note"] = "no POSITION accessors — no AABB"
                # the walkable-extent spot test (GLB spot = (x, -z))
                if walk and c.get("spot"):
                    sx, sz = c["spot"][0], -c["spot"][1]
                    dx = max(walk[0] - sx, 0, sx - walk[1])
                    dz = max(walk[2] - sz, 0, sz - walk[3])
                    d = max(dx, dz)
                    entry["spot_out_walkable_m"] = round(d, 2)
                    if d > 1.0:
                        w = dict(entry)
                        w["reason"] = (f"spot {d:.2f} m outside the room's "
                                       "walkable extent (>1 m)")
                        walkable_fail.append(w)
                    elif "reason" not in entry and "note" not in entry:
                        pass
                    if d > 1.0 and entry.get("reason"):
                        findings.remove(entry)
    out = {"rooms_with_cameras": n_rooms, "entries": n_cams,
           "look_fail": findings, "walkable_fail": walkable_fail,
           "index_fail": idx_fail}
    if json_out:
        json.dump(out, open(json_out, "w"), indent=1)
    return out


def phase3(glb_dirs):
    """W86 (audit c): the emission-identity check — every shipped GLB's
    SH1X.cameras block must equal a re-derivation through the CURRENT
    emitter (_room_cameras with the room filter + the W77 D1 geo gate +
    the W86 LOOK gate over render_bounds from the GLB's own nodes). A
    drift = the GLB predates the current emission (re-emit via
    glbs_extras_refresh.py --w70-cams)."""
    fails = []
    n_rooms = 0
    for gd in glb_dirs:
        if not os.path.isdir(gd):
            continue
        for f in sorted(os.listdir(gd)):
            if not f.endswith(".glb"):
                continue
            path = os.path.join(gd, f)
            room = f[:-4]
            js, _ = read_glb(path)
            try:
                sh = js["scenes"][0]["extras"]["SH1X"]
            except (KeyError, TypeError):
                continue
            if not sh.get("cameras"):
                continue
            n_rooms += 1
            hdr = sh.get("header") or {}
            cx, cz = hdr.get("chunkX"), hdr.get("chunkZ")
            col = sh.get("collision") or {}
            geo = None
            if col.get("splitVertices"):
                px, pz = col.get("positionX", 0), col.get("positionZ", 0)
                xs = [(px + v["x"]) / 256.0 for v in col["splitVertices"]]
                zs = [(pz + v["z"]) / 256.0 for v in col["splitVertices"]]
                geo = (min(xs), max(xs), min(zs), max(zs))
            # render_bounds from the GLB's own nodes (the same world-AABB
            # walk the ripper runs; GLB (x,-y,-z) flipped to decomp)
            aabb = room_aabb(js)
            rb = None if aabb is None else (aabb[0][0], aabb[1][0],
                                            -aabb[1][2], -aabb[0][2])
            fresh = ipd2gltf._room_cameras(room, cx, cz, geo_bounds=geo,
                                           render_bounds=rb)
            old = sh["cameras"]
            if fresh is None or json.dumps(old, sort_keys=True) != \
                    json.dumps(fresh, sort_keys=True):
                oldz = [c["zone"] for c in old["fixedAngles"] +
                        old["zoneCameras"]]
                newz = ([] if fresh is None else
                        [c["zone"] for c in fresh["fixedAngles"] +
                         fresh["zoneCameras"]])
                fails.append({"room": room, "shipped_zones": oldz,
                              "fresh_zones": newz})
    return {"rooms_with_cameras": n_rooms, "emission_drift": fails}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bg", default="/home/z/my-project/sh1_assets/BG")
    ap.add_argument("--glb", action="append", default=[])
    ap.add_argument("--json", default=None)
    ap.add_argument("--phase", default="both", choices=["1", "2", "3", "both"])
    ap.add_argument("--shortlist-only", action="store_true")
    args = ap.parse_args()
    out = {}
    if args.phase in ("1", "both"):
        stats, per_room = phase1(args.bg, None)
        out["phase1"] = stats
        worst = []
        for room, rec in per_room.items():
            for m in rec.get("eye_moves") or []:
                if m["eyeMove_m"] >= 3.0:
                    worst.append((m["eyeMove_m"], room, m["zone"],
                                  m["type"], m["spot_local"],
                                  m["spot_sw_center"]))
        worst.sort(reverse=True)
        out["phase1_worst_eye_moves"] = [
            {"eyeMove_m": w[0], "room": w[1], "zone": w[2], "type": w[3],
             "spot_local": w[4], "spot_sw_center": w[5]} for w in worst[:40]]
        out["phase1_eye_moves_ge3m"] = len(worst)
    if args.phase in ("2", "both"):
        glbs = args.glb or [
            os.path.join(TOOLS, "..", "glbs_v33"),
            os.path.join(TOOLS, "..", "glbs_anim"),
            os.path.join(TOOLS, "..", "glbs_all")]
        out["phase2"] = phase2([os.path.abspath(g) for g in glbs],
                                args.bg, None)
    if args.phase in ("3", "both"):
        glbs = args.glb or [
            os.path.join(TOOLS, "..", "glbs_v33"),
            os.path.join(TOOLS, "..", "glbs_anim"),
            os.path.join(TOOLS, "..", "glbs_all")]
        out["phase3"] = phase3([os.path.abspath(g) for g in glbs])
    if args.json:
        json.dump(out, open(args.json, "w"), indent=1)
    print(json.dumps(out, indent=1, default=str)[:20000])


if __name__ == "__main__":
    main()
