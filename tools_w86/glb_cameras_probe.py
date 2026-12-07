#!/usr/bin/env python3
"""W86 consumer audit: dump the SH1X.cameras schema of GLB(s).

Usage: glb_cameras_probe.py FILE.glb [FILE2.glb ...]
Prints per-GLB: has zoneCameras key, roomFixAngCount/roomZoneCameraCount
fields, per-entry camMvType census of fixedAngles (+ zoneCameras when
present), source/zoneCount.
"""
import json, struct, sys

def probe(path):
    with open(path, 'rb') as f:
        data = f.read()
    if len(data) < 20 or data[:4] != b'glTF':
        print(f"{path}: NOT A GLB")
        return
    jlen = struct.unpack_from('<I', data, 12)[0]
    js = json.loads(data[20:20+jlen])
    sh1x = (js.get('scenes') or [{}])[0].get('extras', {}).get('SH1X', {})
    cams = sh1x.get('cameras')
    name = path.split('/')[-1]
    if not isinstance(cams, dict):
        print(f"{name}: NO SH1X.cameras block")
        return
    fa = cams.get('fixedAngles')
    zc = cams.get('zoneCameras')
    lines = [f"{name}: source={cams.get('source')} zoneCount={cams.get('zoneCount')} "
             f"fixAngCount={cams.get('fixAngCount')} roomFixAngCount={cams.get('roomFixAngCount')} "
             f"roomZoneCameraCount={cams.get('roomZoneCameraCount')} "
             f"roomZoneCount={cams.get('roomZoneCount')} "
             f"hasZoneCamerasKey={zc is not None}"]
    if isinstance(fa, list):
        from collections import Counter
        c = Counter(e.get('camMvType', '<absent>') for e in fa if isinstance(e, dict))
        lines.append(f"  fixedAngles[{len(fa)}]: {dict(c)}")
    if isinstance(zc, list):
        from collections import Counter
        c = Counter(e.get('camMvType', '<absent>') for e in zc if isinstance(e, dict))
        lines.append(f"  zoneCameras[{len(zc)}]: {dict(c)}")
    print('\n'.join(lines))

for p in sys.argv[1:]:
    probe(p)
