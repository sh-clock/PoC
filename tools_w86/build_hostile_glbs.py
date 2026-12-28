#!/usr/bin/env python3
"""W86-d consumer audit: the hostile SH1X.cameras GLB builder.

Takes a REAL room GLB and rewrites ONLY the scenes[0].extras.SH1X.cameras
block (the BIN chunk and everything else byte-identical), producing the
hostile variants the consumer audit runs against both engines:

  1 no_block          cameras removed entirely
  2 empty_block       cameras = {} (neither array present)
  3 zone_only         zoneCameras only, no fixedAngles key (a W79 edge)
  4 lying_counts      roomFixAngCount lies (5) vs the real arrays (1+3)
  5 mixed_order       the pre-W79-style single list, INTERLEAVED out of
                      emission order (chase, fix, chase, fix)
  6 bad_entries       null/string/short/inf/non-object entries + a lying
                      roomFixAngCount (the parse must skip them all and
                      keep the valid prefix; the JS panel must degrade)

usage: build_hostile_glbs.py SRC.glb OUTDIR
"""
import json, os, struct, sys

def read_glb(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'glTF', 'not a GLB'
    jlen = struct.unpack_from('<I', d, 12)[0]
    js = json.loads(d[20:20 + jlen])
    rest = d[20 + jlen:]
    return js, rest

def write_glb(path, js, rest):
    jb = json.dumps(js, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    while len(jb) % 4:
        jb += b' '
    total = 12 + 8 + len(jb) + len(rest)
    out = struct.pack('<III', 0x46546C67, 2, total)
    out += struct.pack('<II', len(jb), 0x4E4F534A) + jb + rest
    with open(path, 'wb') as f:
        f.write(out)

def cam(zone, mt, eye, watch, fov=53.1301):
    return {"zone": zone, "camMvType": mt, "eye": list(eye), "watch": list(watch),
            "fovDeg": fov, "lensFlare": "LensFlareType_Default", "lensFlareIdx": 0}

FIX = cam(28, "VC_MV_FIX_ANG", (103.25, 3.875, -63.0625), (103.77, -0.005, -62.241))
CHASES = [cam(25, "VC_MV_CHASE", (101.5, 1.0625, -59.375), (104.817, 0.901, -57.146)),
          cam(26, "VC_MV_CHASE", (103.5, 1.6875, -59.75), (105.1, 0.9, -58.2)),
          cam(27, "VC_MV_CHASE", (102.4375, 1.0625, -58.875), (104.5, 0.88, -57.9))]

def main():
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    js, rest = read_glb(src)
    sh = js['scenes'][0]['extras']['SH1X']

    def emit(name, cams):
        j = json.loads(json.dumps(js))   # deep copy
        if cams is None:
            j['scenes'][0]['extras']['SH1X'].pop('cameras', None)
        else:
            j['scenes'][0]['extras']['SH1X']['cameras'] = cams
        p = os.path.join(outdir, name + '.glb')
        write_glb(p, j, rest)
        print('wrote', p)

    def emit_raw(name, cams_json_text):
        """emit with RAW JSON text (the 1e309 literal class — json.dumps
        cannot carry an overflowing decimal; the sentinel is replaced in
        the serialized bytes so the GLB carries the NUMBER 1e309)"""
        j = json.loads(json.dumps(js))
        j['scenes'][0]['extras']['SH1X']['cameras'] = '__SH1X_CAMS__'
        jb = json.dumps(j, separators=(',', ':'), ensure_ascii=False)
        jb = jb.replace('"__SH1X_CAMS__"', cams_json_text)
        jb = jb.encode('utf-8')
        while len(jb) % 4:
            jb += b' '
        total = 12 + 8 + len(jb) + len(rest)
        out = struct.pack('<III', 0x46546C67, 2, total)
        out += struct.pack('<II', len(jb), 0x4E4F534A) + jb + rest
        p = os.path.join(outdir, name + '.glb')
        with open(p, 'wb') as f:
            f.write(out)
        print('wrote', p)

    base_meta = {"source": "hostile/w86", "zoneCount": 48, "fixAngCount": 23,
                 "roomZoneCount": 4, "roomFixAngCount": 1, "roomZoneCameraCount": 3,
                 "axisMap": [1, -1, -1], "fovDeg": 53.1301}

    emit('h1_no_block', None)

    emit('h2_empty_block', {})

    c = dict(base_meta); c['roomFixAngCount'] = 0; c['roomZoneCameraCount'] = 2
    c['fixedAngles'] = []; c['zoneCameras'] = CHASES[:2]
    emit('h3_zone_only', c)   # fixedAngles PRESENT but empty == key missing class? no: key present+empty
    # (the real missing-key case: pop fixedAngles)
    c2 = dict(base_meta); c2['roomFixAngCount'] = 0; c2['roomZoneCameraCount'] = 2
    c2['zoneCameras'] = CHASES[:2]
    emit('h3b_zone_only_nokey', c2)   # fixedAngles KEY ABSENT

    c3 = dict(base_meta); c3['roomFixAngCount'] = 5; c3['roomZoneCameraCount'] = 0
    c3['fixedAngles'] = [FIX]; c3['zoneCameras'] = CHASES
    emit('h4_lying_counts', c3)   # the census lies: 5+0 vs the real 1+3

    c4 = dict(base_meta); c4['roomFixAngCount'] = 2; c4['roomZoneCameraCount'] = 2
    c4['fixedAngles'] = [CHASES[0], FIX, CHASES[1], FIX2] if (FIX2 := cam(29, "VC_MV_FIX_ANG", (104.0, 3.0, -64.0), (104.5, 0.0, -63.0))) else []
    emit('h5_mixed_order', c4)   # interleaved: chase, fix, chase, fix

    bad = [
        {"zone": 1, "camMvType": "VC_MV_FIX_ANG", "eye": None, "watch": [0, 0, 0]},          # null eye
        {"zone": 2, "camMvType": "VC_MV_FIX_ANG", "eye": ["x", "y", "z"], "watch": [0, 0, 0]}, # string elems
        {"zone": 3, "camMvType": "VC_MV_CHASE", "eye": [1, 2], "watch": [0, 0, 0]},           # short vec
        {"zone": 4, "camMvType": "VC_MV_CHASE", "eye": [1e999, 1, 1], "watch": [0, 0, 0]},    # inf coord (out of domain)
        "not-an-object",                                                                       # non-object entry
        {"zone": 5, "camMvType": "VC_MV_CHASE", "eye": [1, 1, 1], "watch": [1, 1, 1], "fovDeg": 1e999},  # absurd fov
    ]
    # the 1e309 sentinel: json.dumps cannot emit an overflowing decimal, so
    # the entries with inf coordinates carry the token and the raw-JSON emit
    # swaps it for the literal 1e309 (strtod -> inf in the C; Infinity in JS)
    def infcam(**kw):
        e = cam(kw.get('zone', 9), kw.get('mt', 'VC_MV_CHASE'), (0, 0, 0), (0, 0, 0))
        e['eye'] = ['__INF__', kw.get('y', 1), kw.get('z', 1)]
        return e
    bad_fixed = [
        {"zone": 1, "camMvType": "VC_MV_FIX_ANG", "eye": None, "watch": [0, 0, 0]},
        {"zone": 2, "camMvType": "VC_MV_FIX_ANG", "eye": ["x", "y", "z"], "watch": [0, 0, 0]},
        FIX,   # the ONE valid fixed angle, AFTER the bad ones (index-shift class)
    ]
    bad_zone = [
        {"zone": 3, "camMvType": "VC_MV_CHASE", "eye": [1, 2], "watch": [0, 0, 0]},
        infcam(zone=4),                       # 1e309 eye x -> inf -> out of domain
        "not-an-object",                      # non-object entry
        {"zone": 5, "camMvType": "VC_MV_CHASE", "eye": [1, 1, 1], "watch": [1, 1, 1],
         "fovDeg": "__FOV_INF__"},
        CHASES[0],   # the ONE valid preview, AFTER the bad ones
    ]
    meta = {"source": "hostile/w86", "zoneCount": 48, "fixAngCount": 23,
            "roomZoneCount": 6, "roomFixAngCount": 9, "roomZoneCameraCount": 0,
            "axisMap": [1, -1, -1], "fovDeg": 53.1301}
    cams_text = json.dumps(meta | {"fixedAngles": bad_fixed, "zoneCameras": bad_zone},
                           separators=(',', ':'))
    cams_text = cams_text.replace('"__INF__"', '1e309').replace('"__FOV_INF__"', '1e309')
    emit_raw('h6_bad_entries', cams_text)

if __name__ == '__main__':
    main()
