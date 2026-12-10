# W92-b run 2: independent count of the flake drawCase selection across
# the 60 shipped glbs_v33 rooms (PR #341's "43/60" claim).
# drawCase = (field16 == 2) ? 3 : field16  (particleEnvironmentSet arg1,
# decomp particle.c:3740-3748 / camtrack.html:2014 / sh1_rain.c:129-130)
# gray branch iff drawCase in {1,4}; colored otherwise.
import json, os, glob, struct, sys

GLB_DIR = sys.argv[1] if len(sys.argv) > 1 else '/home/z/repos/wt/prvb/glbs_v33'

def glb_json(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, length = struct.unpack_from('<III', data, 0)
    assert magic == 0x46546C67, hex(magic)
    off = 12; js = None
    while off < length:
        cl, ct = struct.unpack_from('<II', data, off)
        if ct == 0x4E4F534A:  # JSON
            js = json.loads(data[off+8:off+8+cl].decode('utf-8', 'replace'))
        off += 8 + cl
    return js

rooms = sorted(glob.glob(os.path.join(GLB_DIR, '*.glb')))
print("rooms:", len(rooms))
colored, gray, nodata = [], [], []
f16s = {}
for p in rooms:
    name = os.path.basename(p)[:-4]
    js = glb_json(p)
    env = None
    sc0 = js.get('scenes', [{}])[0]
    sh = (sc0.get('extras') or {}).get('SH1X')
    if sh is None:
        for n in js.get('nodes', []):
            sh = (n.get('extras') or {}).get('SH1X')
            if sh: break
    env = (sh or {}).get('env') or {}
    f16 = env.get('field16'); f17 = env.get('field17')
    if f16 is None:
        nodata.append(name); continue
    f16s.setdefault(f16, []).append(name)
    dc = 3 if f16 == 2 else f16
    (gray if dc in (1, 4) else colored).append((name, f16, f17, dc))
print("field16 histogram:", {k: len(v) for k, v in sorted(f16s.items())})
print("COLORED (drawCase not in {1,4}):", len(colored))
for c in sorted(colored): print("   ", c)
print("GRAY (drawCase 1 or 4):", len(gray))
print("   ", [c[0] for c in gray])
print("no-env rooms:", nodata)
