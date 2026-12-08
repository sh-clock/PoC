#!/usr/bin/env python3
"""W80 STEP-1 camera match search — DR01FE zoneCameras vs the 3 DuckStation refs.

For each ref: try each zone camera (eye from SH1X.zoneCameras), Harry at the
zone spot walked a few steps along candidate directions, beam variants; aim the
camera so Harry's flashlight lands at the ref blob (ref1/ref3) or at Harry
(ref2, chase-look). Score: 9x9 grid corr + MAD + edge corr.
"""
import math, os, subprocess, sys
from PIL import Image, ImageFilter

W = "/home/z/my-project/fleet_w80/water"
ENG = W + "/fog_poc"
GLB = W + "/glbs_v33/DR01FE.glb"
CAMDAT = W + "/input/camdat.json"
INPUT = W + "/input"
OUT = W + "/match"

REFS = {
    "ref1": ("/home/z/my-project/sh1_assets/refimages/Silent Hill 2026-11-17-16-01-14.png", (240, 0, 1680, 1080)),
    "ref2": ("/home/z/my-project/sh1_assets/refimages/Silent Hill 2026-11-17-16-09-30.png", (240, 0, 1680, 1080)),
    "ref3": ("/home/z/my-project/sh1_assets/refimages/Silent Hill 2026-11-17-16-09-32.png", (240, 0, 1680, 1080)),
}
FOV = 53.1301
CHEST = 1.1
WATER_Y = -0.5

def ref_img(name):
    p, crop = REFS[name]
    return Image.open(p).convert("L").crop(crop).resize((320, 224))

def feats(im):
    px = im.load(); w, h = im.size
    xs = []; ys = []; vals = []
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            v = px[x, y]
            if v > 150: xs.append(x); ys.append(y); vals.append(v)
    blob = None
    if xs:
        sw = sum(vals)
        blob = (sum(a*b for a, b in zip(xs, vals))/sw/w*100.0,
                sum(a*b for a, b in zip(ys, vals))/sw/h*100.0, len(xs))
    g = [[0.0]*9 for _ in range(9)]
    for by in range(9):
        for bx in range(9):
            s = 0; n = 0
            for y in range(by*h//9, (by+1)*h//9, 2):
                for x in range(bx*w//9, (bx+1)*w//9, 2):
                    s += px[x, y]; n += 1
            g[by][bx] = s/max(n, 1)
    m = sum(map(sum, g))/81.0
    return blob, g, m

def edges(im):
    e = im.filter(ImageFilter.FIND_EDGES).resize((48, 28))
    px = e.load()
    return [[px[x, y] for x in range(48)] for y in range(28)]

def corr2(g1, g2, nw, nh):
    m1 = sum(map(sum, g1))/(nw*nh); m2 = sum(map(sum, g2))/(nw*nh)
    num = sum((a-m1)*(b-m2) for r1, r2 in zip(g1, g2) for a, b in zip(r1, r2))
    d1 = math.sqrt(sum((a-m1)**2 for r in g1 for a in r))
    d2 = math.sqrt(sum((b-m2)**2 for r in g2 for b in r))
    return num/(d1*d2) if d1 > 0 and d2 > 0 else 0.0

def score(g1, g2):
    m1 = sum(map(sum, g1))/81.0; m2 = sum(map(sum, g2))/81.0
    num = sum((a-m1)*(b-m2) for ra, rb in zip(g1, g2) for a, b in zip(ra, rb))
    d1 = math.sqrt(sum((a-m1)**2 for r in g1 for a in r))
    d2 = math.sqrt(sum((b-m2)**2 for r in g2 for b in r))
    c = num/(d1*d2) if d1 > 0 and d2 > 0 else 0.0
    mad = sum(abs(a-b) for ra, rb in zip(g1, g2) for a, b in zip(ra, rb))/81.0
    return c, mad

def rot_toward(src, dst):
    dx, dy, dz = dst[0]-src[0], dst[1]-src[1], dst[2]-src[2]
    l = math.sqrt(dx*dx+dy*dy+dz*dz)
    Dx, Dy, Dz = dx/l, dy/l, dz/l
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, Dy))))
    yaw = math.degrees(math.atan2(Dx, -Dz))
    return pitch, yaw

def aim_for_blob(eye, light, blobx, bloby):
    dx, dy, dz = light[0]-eye[0], light[1]-eye[1], light[2]-eye[2]
    dl = math.sqrt(dx*dx+dy*dy+dz*dz)
    azL = math.atan2(dx, -dz)
    elL = math.asin(dy/dl)
    tx = 0.5 * (320.0/224.0)
    dAz = math.atan((blobx/100.0 - 0.5) * 2 * tx)
    dEl = math.atan((0.5 - bloby/100.0) * 2 * 0.5)
    azA = azL - dAz
    elA = elL - dEl
    D = 4.0
    fx = math.cos(elA) * math.sin(azA)
    fy = math.sin(elA)
    fz = -math.cos(elA) * math.cos(azA)
    return (eye[0]+fx*D, eye[1]+fy*D, eye[2]+fz*D)

def render(tag, eye, aim, light, rot, t=2.0):
    out = f"{OUT}/{tag}.png"
    cmd = [ENG, "--glb", GLB, "--camdat", CAMDAT, "--input", INPUT, "--no-camdat-env",
           "--flashlight",
           "--cam", f"{eye[0]},{eye[1]},{eye[2]},{aim[0]},{aim[1]},{aim[2]},{FOV}",
           "--shot", f"t={t},file={out}"]
    if light:
        cmd += ["--userlight", f"{light[0]:.3f},{light[1]:.3f},{light[2]:.3f}"]
        cmd += ["--userlightrot", f"{rot[0]:.3f},{rot[1]:.3f}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if not os.path.exists(out):
        print(r.stdout[-500:], r.stderr[-500:])
        raise RuntimeError("render failed " + tag)
    return out

ZONES = [
    dict(n=0, eye=(51.0625, 3.0625, 45.1013), spot=(52.0, 43.6875)),
    dict(n=1, eye=(55.5073, 4.25, 53.1875), spot=(51.5312, 52.75)),
    dict(n=2, eye=(48.1875, 4.25, 59.25), spot=(49.0, 59.75)),
    dict(n=3, eye=(43.0, 1.5203, 56.2063), spot=(42.5, 54.25)),
]
# walk directions candidates (unit XZ) per zone (the walkway axes)
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]

def run():
    ref_feats = {n: feats(ref_img(n)) for n in REFS}
    ref_edges = {n: edges(ref_img(n)) for n in REFS}
    results = []
    for name in ("ref1", "ref2", "ref3"):
        rb, rg, rm = ref_feats[name]
        re = ref_edges[name]
        print(f"\n=== {name} (blob {('%.1f,%.1f' % (rb[0], rb[1])) if rb else 'None'}) ===")
        for z in ZONES:
            for di, (dx, dz) in enumerate(DIRS):
                for off in (-3.0, 0.0, 3.0):
                    hx = z["spot"][0] + dx*off
                    hz = z["spot"][1] + dz*off
                    if abs(off) > 0 and name == "ref2":
                        continue  # ref2: keep Harry at the preview spot (chase look)
                    L = (hx, CHEST, hz)
                    if rb and name != "ref2":
                        aim = aim_for_blob(z["eye"], L, rb[0], rb[1])
                        rot = rot_toward(L, z["eye"])          # beam at camera
                    else:
                        aim = (L[0], L[1]-0.3, L[2])           # look at Harry
                        # beam forward-down along +dir
                        rot = (-15.0, math.degrees(math.atan2(dx, -dz)))
                    tag = f"s_{name}_z{z['n']}_d{di}_{off:+.0f}".replace('+', 'p').replace('-', 'm')
                    render(tag, z["eye"], aim, L, rot)
                    b, g, m = feats(Image.open(f"{OUT}/{tag}.png").convert("L"))
                    c, mad = score(g, rg)
                    ec = corr2(edges(Image.open(f"{OUT}/{tag}.png").convert("L")), re, 48, 28)
                    berr = math.hypot(b[0]-rb[0], b[1]-rb[1]) if (b and rb) else 99
                    results.append((name, z['n'], di, off, c, mad, ec, berr, tag))
                    print(f"  z{z['n']} d{di}({dx},{dz}) off{off:+.0f}: corr={c:.3f} mad={mad:5.2f} edge={ec:.3f} berr={berr:4.1f}")
    print("\n=== BEST per ref ===")
    for name in ("ref1", "ref2", "ref3"):
        rr = sorted([r for r in results if r[0] == name], key=lambda r: -(r[4]+r[6]))
        for r in rr[:5]:
            print(f"  {name}: z{r[1]} d{r[2]} off{r[3]:+.0f} corr={r[4]:.3f} mad={r[5]:5.2f} edge={r[6]:.3f} berr={r[7]:4.1f} {r[8]}")

if __name__ == "__main__":
    run()
