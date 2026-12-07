#!/usr/bin/env python3
"""W86 consumer audit: the wallpaper's STALE asset GLBs vs the current
PoC glbs_v33 corpus — the SH1X.cameras behavior-change list.

For each room present in both: compare the concatenated camera list
(the stale single fixedAngles == the pre-W79 mixed list; the current
[fixedAngles + zoneCameras] concatenation is the W79-declared identical
index space). Reports: count changes, per-entry value changes, camMvType
census changes, and the schema fields (roomFixAngCount presence).
"""
import json, struct, sys, os

def glb_json(path):
    data = open(path, 'rb').read()
    jlen = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20:20 + jlen])

def cams(path):
    js = glb_json(path)
    sh = (js.get('scenes') or [{}])[0].get('extras', {}).get('SH1X', {})
    return sh.get('cameras') or {}

def concat(c):
    fa = c.get('fixedAngles') or []
    zc = c.get('zoneCameras') or []
    return fa + zc

stale_dir = sys.argv[1] if len(sys.argv) > 1 else '/home/z/my-project/repos/wallpaper/app/src/main/assets/sh1'
cur_dir = sys.argv[2] if len(sys.argv) > 2 else 'glbs_v33'

rooms = sorted(set(os.listdir(stale_dir)) & set(os.listdir(cur_dir)))
rooms = [r for r in rooms if r.endswith('.glb')]
nchanged = nsame = nmissing = 0
for r in rooms:
    cs, cc = cams(os.path.join(stale_dir, r)), cams(os.path.join(cur_dir, r))
    if not cs or not cc:
        nmissing += 1
        continue
    ls, lc = concat(cs), concat(cc)
    if len(ls) != len(lc):
        nchanged += 1
        print(f"{r}: COUNT {len(ls)} -> {len(lc)} (source {cs.get('source','?').split('/')[-2]} -> {cc.get('source','?').split('/')[-2]})")
        continue
    diffs = []
    for i, (a, b) in enumerate(zip(ls, lc)):
        keys = ('zone', 'camMvType', 'eye', 'watch', 'fovDeg')
        d = [k for k in keys if a.get(k) != b.get(k)]
        if d:
            diffs.append((i, d, a, b))
    if diffs:
        nchanged += 1
        print(f"{r}: VALUES differ ({len(diffs)}/{len(ls)} entries) source {cs.get('source','?').split('/')[-2]} -> {cc.get('source','?').split('/')[-2]}")
        for i, d, a, b in diffs[:3]:
            print(f"   [{i}] {d}: {a.get('camMvType')} eye={a.get('eye')} -> {b.get('camMvType')} eye={b.get('eye')}")
    else:
        nsame += 1
print(f"== rooms={len(rooms)} identical={nsame} changed={nchanged} missing-cams={nmissing}")
