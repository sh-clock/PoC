#!/usr/bin/env python3
"""w86 occlusion + aim test: does any room geometry block eye->watch?
Decodes every mesh triangle of each GLB and Möller-Trumbore raycasts the
eye->watch segment (extended 3x past watch for 'looking past the room')."""
import json, math, os, struct, sys

def read_glb(path):
    d = open(path, "rb").read()
    off = 12; js = None; bin_ = None
    while off < len(d):
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        body = d[off + 8:off + 8 + clen]
        if ctype == 0x4E4F534A: js = json.loads(body)
        elif ctype == 0x004E4942: bin_ = body
        off += 8 + clen
    return js, bin_

def acc_data(js, bin_, acc):
    a = js["accessors"][acc]
    bv = js["bufferViews"][a["bufferView"]]
    base = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    comp = a["componentType"]
    fmt = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "i",
           5126: "f"}[comp]
    n = a.get("count")
    nc = {"SCALAR": 1, "VEC3": 3, "VEC2": 2, "VEC4": 4}[a["type"]]
    sz = struct.calcsize("<" + fmt) * nc
    stride = bv.get("byteStride") or sz
    out = []
    for i in range(n):
        o = base + i * stride
        out.append(struct.unpack_from("<" + fmt * nc, bin_, o))
    return out

def node_world(js):
    """node index -> world 4x4 (row-major nested)."""
    nodes = js["nodes"]
    def local(n):
        if "matrix" in n:
            f = n["matrix"]
            return [[f[0], f[4], f[8], f[12]], [f[1], f[5], f[9], f[13]],
                    [f[2], f[6], f[10], f[14]], [f[3], f[7], f[11], f[15]]]
        m = [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
        if "translation" in n:
            t = n["translation"]; m[0][3], m[1][3], m[2][3] = t
        return m
    world = {}
    def walk(i, pm):
        m = [[sum(pm[r][k]*local(nodes[i])[k][c] for k in range(4))
              for c in range(4)] for r in range(4)]
        world[i] = m
        for c in nodes[i].get("children", []):
            walk(c, m)
    for r in js["scenes"][0]["nodes"]:
        walk(r, [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]])
    return world

def tris_of(js, bin_):
    world = node_world(js)
    meshes = js.get("meshes", [])
    tris = []
    for ni, n in enumerate(js["nodes"]):
        if "mesh" not in n or ni not in world:
            continue
        m = world[ni]
        mesh = meshes[n["mesh"]]
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            verts = acc_data(js, bin_, attrs["POSITION"])
            vt = []
            for v in verts:
                vt.append((m[0][0]*v[0]+m[0][1]*v[1]+m[0][2]*v[2]+m[0][3],
                           m[1][0]*v[0]+m[1][1]*v[1]+m[1][2]*v[2]+m[1][3],
                           m[2][0]*v[0]+m[2][1]*v[1]+m[2][2]*v[2]+m[2][3]))
            idxs = None
            if "indices" in prim:
                idxs = acc_data(js, bin_, prim["indices"])
                idxs = [t[0] for t in idxs]
            else:
                idxs = list(range(len(vt)))
            for k in range(0, len(idxs) - 2, 3):
                a, b, c = idxs[k], idxs[k+1], idxs[k+2]
                tris.append((vt[a], vt[b], vt[c]))
    return tris

def ray_tri(o, d, tri, eps=1e-7):
    v0, v1, v2 = tri
    e1 = (v1[0]-v0[0], v1[1]-v0[1], v1[2]-v0[2])
    e2 = (v2[0]-v0[0], v2[1]-v0[1], v2[2]-v0[2])
    p = (d[1]*e2[2]-d[2]*e2[1], d[2]*e2[0]-d[0]*e2[2], d[0]*e2[1]-d[1]*e2[0])
    det = e1[0]*p[0] + e1[1]*p[1] + e1[2]*p[2]
    if abs(det) < eps:
        return None
    inv = 1.0 / det
    t = (o[0]-v0[0], o[1]-v0[1], o[2]-v0[2])
    u = (t[0]*p[0] + t[1]*p[1] + t[2]*p[2]) * inv
    if u < -1e-6 or u > 1.0 + 1e-6:
        return None
    q = (t[1]*e1[2]-t[2]*e1[1], t[2]*e1[0]-t[0]*e1[2], t[0]*e1[1]-t[1]*e1[0])
    v = (d[0]*q[0] + d[1]*q[1] + d[2]*q[2]) * inv
    if v < -1e-6 or u + v > 1.0 + 1e-6:
        return None
    t_hit = (e2[0]*q[0] + e2[1]*q[1] + e2[2]*q[2]) * inv
    return t_hit if t_hit >= 0 else None

def main():
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    out = []
    for gd in ("glbs_v33", "glbs_anim"):
        dd = os.path.join(base, gd)
        if not os.path.isdir(dd):
            continue
        for f in sorted(os.listdir(dd)):
            if not f.endswith(".glb"):
                continue
            js, bin_ = read_glb(os.path.join(dd, f))
            sh = js["scenes"][0]["extras"]["SH1X"]
            cams = sh.get("cameras")
            if not cams:
                continue
            tris = tris_of(js, bin_)
            for c in cams["fixedAngles"] + cams["zoneCameras"]:
                eye, watch = c["eye"], c["watch"]
                dist = math.dist(eye, watch)
                d = [(watch[k]-eye[k]) / dist for k in range(3)]
                hits = []
                for tri in tris:
                    t = ray_tri(eye, d, tri)
                    if t is not None and t < dist * 3.0:
                        hits.append(t)
                hits.sort()
                occl = [h for h in hits if 0.05 < h < dist - 0.05]
                rec = {"room": f[:-4], "zone": c["zone"],
                       "kind": "FA" if c in cams["fixedAngles"] else "ZC",
                       "type": c["camMvType"], "eye": eye, "watch": watch,
                       "watchDist_m": round(dist, 2),
                       "nTris": len(tris)}
                if hits:
                    rec["firstHit_m"] = round(hits[0], 2)
                    rec["firstHitFrac"] = round(hits[0] / dist, 3)
                    rec["nHits_3x"] = len(hits)
                if occl:
                    rec["BLOCKED_before_watch"] = round(occl[0], 2)
                    rec["blocked_frac"] = round(occl[0] / dist, 3)
                out.append(rec)
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "occlusion_test.json"), "w"), indent=1)
    blocked = [r for r in out if r.get("BLOCKED_before_watch")]
    print(f"entries={len(out)} blocked_before_watch={len(blocked)}")
    for r in blocked:
        print(json.dumps(r))

if __name__ == "__main__":
    main()
