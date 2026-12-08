#!/usr/bin/env python3
"""ref2 walkable-position chase search: Harry on walkable floors, camera 3m
behind at low chase height, beam forward-down; score vs ref2's grid."""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from search import (W, ENG, GLB, CAMDAT, INPUT, OUT, FOV, CHEST,
                    ref_img, feats, score, render)
from PIL import Image

def main():
    im = ref_img("ref2")
    rb, rg, rm = feats(im)
    spots = [
        (42.0, 58.0), (42.0, 60.0), (44.0, 57.0), (44.0, 62.0),
        (61.0, 52.0), (61.0, 54.0), (59.5, 50.0),
        (48.0, 63.0), (50.0, 63.0), (46.0, 63.0),
        (49.0, 46.0), (55.0, 46.0), (49.0, 49.0),
        (43.0, 54.25), (51.5, 52.75),
    ]
    results = []
    for (hx, hz) in spots:
        for (dx, dz) in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            # camera behind Harry opposite the facing
            eye = (hx - dx*3.0, 1.6, hz - dz*3.0)
            L = (hx, CHEST, hz)
            yaw = math.degrees(math.atan2(dx, -dz))
            aim = (hx + dx*2.0, CHEST - 0.7, hz + dz*2.0)
            tag = f"r2w_{hx:.0f}_{hz:.0f}_f{dx:+.0f}{dz:+.0f}".replace('+', 'p').replace('-', 'm')
            render(tag, eye, aim, L, (-15.0, yaw))
            rim = Image.open(f"{OUT}/{tag}.png").convert("L")
            b, g, m = feats(rim)
            c, mad = score(g, rg)
            # brightest lower-half cell (the pool)
            px = rim.load()
            best_cell = None; best_v = -1
            for by in range(5, 9):
                for bx in range(9):
                    s = 0; n = 0
                    for y in range(by*224//9, (by+1)*224//9, 3):
                        for x in range(bx*320//9, (bx+1)*320//9, 3):
                            s += px[x, y]; n += 1
                    v = s/n
                    if v > best_v: best_v = v; best_cell = (bx, by)
            results.append((c, mad, tag, best_cell, hx, hz, dx, dz))
    results.sort(key=lambda r: -(r[0]))
    print("top by corr (ref2 pool cell ref=(4,6..8)):")
    for r in results[:15]:
        print(f"  corr={r[0]:.3f} mad={r[1]:5.2f} poolcell={r[3]} Harry=({r[4]:.0f},{r[5]:.0f}) f=({r[6]:+.0f},{r[7]:+.0f}) {r[2]}")

if __name__ == "__main__":
    main()
