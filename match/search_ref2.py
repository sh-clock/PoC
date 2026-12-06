#!/usr/bin/env python3
"""ref2 chase-camera search v2: camera + Harry BOTH slide together along the
walkway axes (the chase camera trails Harry), beam forward-down variants."""
import math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from search import (W, ENG, GLB, CAMDAT, INPUT, OUT, REFS, FOV, CHEST,
                    ref_img, feats, score, render, ZONES)

def main():
    im = ref_img("ref2")
    rb, rg, rm = feats(im)
    print(f"ref2 grid mean {rm:.1f}")
    best = []
    for z in ZONES:
        for axis, (dx, dz) in enumerate([(1, 0), (-1, 0), (0, 1), (0, -1)]):
            for d in (-4.0, -2.0, 0.0, 2.0, 4.0):
                eye = (z["eye"][0] + dx*d, z["eye"][1], z["eye"][2] + dz*d)
                hx, hz = z["spot"][0] + dx*d, z["spot"][1] + dz*d
                L = (hx, CHEST, hz)
                for pitch in (-15.0, -35.0):
                    yaw = math.degrees(math.atan2(dx, -dz))
                    aim = (L[0] + dx*1.5, L[1] - 0.55, L[2] + dz*1.5)
                    tag = f"r2_z{z['n']}_a{axis}_d{d:+.0f}_p{pitch:+.0f}".replace('+', 'p').replace('-', 'm')
                    render(tag, eye, aim, L, (pitch, yaw))
                    b, g, m = feats(__import__("PIL.Image", fromlist=["Image"]).open(f"{OUT}/{tag}.png").convert("L"))
                    c, mad = score(g, rg)
                    best.append((c, mad, tag, z['n'], axis, d, pitch))
    best.sort(key=lambda r: -(r[0]))
    print("top by corr:")
    for r in best[:12]:
        print(f"  corr={r[0]:.3f} mad={r[1]:5.2f} {r[2]}")
    best.sort(key=lambda r: r[1])
    print("top by mad:")
    for r in best[:12]:
        print(f"  corr={r[0]:.3f} mad={r[1]:5.2f} {r[2]}")

if __name__ == "__main__":
    main()
