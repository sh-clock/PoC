#!/usr/bin/env python3
"""W93-B hostile per-room fixed-camera verification (stage 1: DATA).

INDEPENDENT re-derivation of the shipped room cameras vs the decomp ground
truth. This script uses its OWN parser for the 43 decomp
camera_paths.{h,inc} tables (no camera_roads.py code) and checks:

  A. tools/camera_paths_table.json overlays == my decomp parse (verbatim,
     Q4/Q8_ANGLE encodings: TO_FIXED trunc toward zero, fixed_point.h:30-32;
     Q8_ANGLE = CLAMP((s32)((deg/360)*256),0,255), fixed_point.h:303-304,462-464)
  B. every glbs_v33 GLB's extras.SH1X.cameras.zones == my decomp parse of
     the overlay named in cameras.source (60 rooms)
  C. every emitted fixedAngles/zoneCameras eye/watch re-derives from MY
     parsed entries via camera_roads.derive_zone_camera (the verbatim
     vc_main.c port) at the recorded spot/branch — catches any table drift
  D. the FIX_ANG euler relation: GLB view yaw == 180 - fix_ang_y (mod 360),
     pitch == -fix_ang_x (the (x,-y,-z) axis map) for every fixedAngle
  E. spot sanity: recorded spot inside the zone's lim_sw (room-local clamp)

Usage: python3 w93b_verify_cameras.py [--repo /home/z/work/PoC]
Writes w93b_stage1.json next to this file; exit 0 iff all checks pass.
"""
import argparse, glob, json, math, os, re, sys, struct

ap = argparse.ArgumentParser()
ap.add_argument('--repo', default='/home/z/work/PoC')
ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'w93b_stage1.json'))
A = ap.parse_args()
REPO = A.repo
DECOMP = '/home/z/work/silent-hill-decomp'

# ---------------------------------------------------------------- my parser
# C macros (include/bodyprog/math/fixed_point.h):
#   TO_FIXED(x, shift)  = (s32)((x) * (1 << shift))          :30-32  (trunc)
#   Q4(x)               = TO_FIXED(x, 4)                      :263
#   Q8(x)               = TO_FIXED(x, 8)                      :295
#   Q8_CLAMPED(x)       = CLAMP(Q8(x), Q8(0), Q8(1)-1)        :303-304
#   Q8_ANGLE(deg)       = (q0_8)Q8_CLAMPED((deg)/360.0f)      :462-464
def c_trunc(v):        # (s32) cast truncation toward zero
    return int(v) if v >= 0 else -int(-v)
def q4(lit):
    return c_trunc(float(lit) * 16.0) / 16.0
def q8_angle(lit):
    deg = float(lit)
    q = c_trunc(deg / 360.0 * 256.0)
    q = min(255, max(0, q))       # CLAMP(Q8(x), 0, 255)
    return q * 360.0 / 256.0

BLOCK_RE = re.compile(r"\{\s*\.lim_sw\s*=\s*\{(.*?)\}\s*,\s*\.lim_rd\s*=\s*\{(.*?)\}", re.S)
FIELD_RE = re.compile(r"\.(\w+)\s*=\s*([^;]+?)[,;\n]")

# ---- release conditionals resolved for the USA (990210) NTSC build —
# my own implementation of include/decomp/version.h:26-44 semantics
VDATES = {'PROTO_981216': 981216, 'PROTO_990107': 990107, 'JAP0': 990126,
          'USA': 990210, 'JAP1': 990602, 'EUR': 990607, 'JAP2': 990616}
def _cond_usa(cond):
    cond = cond.strip()
    neg = cond.startswith('!')
    if neg: cond = cond[1:].strip()
    val = None
    m = re.match(r'VERSION_REGION_IS\((\w+)\)$', cond)
    if m: val = m.group(1) in ('NTSC',)          # USA defines VERSION_NTSC only
    if val is None:
        m = re.match(r'VERSION_IS\((\w+)\)$', cond)
        if m: val = (m.group(1) == 'USA')
    if val is None:
        m = re.match(r'VERSION_EQUAL_OR_NEWER\((\w+)\)$', cond)
        if m: val = 990210 >= VDATES[m.group(1)]
    if val is None:
        m = re.match(r'VERSION_EQUAL_OR_OLDER\((\w+)\)$', cond)
        if m: val = 990210 <= VDATES[m.group(1)]
    if val is None: return None                    # unknown: keep all lines
    return (not val) if neg else val

def preprocess_usa(text):
    out, stack = [], []
    for ln in text.splitlines():
        s = ln.strip()
        m = re.match(r'#\s*if\s+(.*)$', s)
        if m:
            cond = _cond_usa(m.group(1))
            parent = all(f[0] for f in stack)
            if cond is None:
                stack.append([True, True, True])        # passthrough
            else:
                stack.append([parent, parent and cond, parent and cond])
            continue
        if re.match(r'#\s*else\s*$', s):
            if stack and len(stack[-1]) == 3:
                f = stack[-1]; f[1] = f[0] and not f[2]; f[2] = f[2] or f[1]
            continue
        if re.match(r'#\s*endif\s*$', s):
            if stack: stack.pop()
            continue
        if all(f[1] for f in stack):
            out.append(ln)
    return '\n'.join(out)

def parse_decomp_file(path):
    """My own parse of one decomp camera_paths.{h,inc} (USA build)."""
    text = preprocess_usa(open(path, encoding='utf-8', errors='replace').read())
    entries = []
    for m in BLOCK_RE.finditer(text):
        swbody, rdbody = m.group(1), m.group(2)
        def lim4(body):
            d = dict(FIELD_RE.findall(body))
            def q4n(name):
                mm = re.match(r"Q4\(\s*([-\d.]+)f?\s*\)", d[name])
                return q4(mm.group(1)) if mm else None
            try:
                return [q4n('min_hx'), q4n('max_hx'), q4n('min_hz'), q4n('max_hz')]
            except KeyError:
                return None
        sw, rd = lim4(swbody), lim4(rdbody)
        if not sw or not rd:
            continue
        rest = text[m.end():m.end() + 1400]
        d = {}
        for fm in FIELD_RE.finditer(rest):
            k, v = fm.group(1), fm.group(2).strip().rstrip(',').strip()
            if k in ('min_hx', 'max_hx', 'min_hz', 'max_hz'):
                continue
            if k in d:
                break
            d[k] = v
        def q4f(name):
            mm = re.match(r"Q4\(\s*([-\d.]+)f?\s*\)", d.get(name, ''))
            return q4(mm.group(1)) if mm else None
        def ang(name):
            mm = re.match(r"Q8_ANGLE\(\s*([-\d.]+)f?\s*\)", d.get(name, ''))
            return q8_angle(mm.group(1)) if mm else None
        def word(name, default):
            v = d.get(name)
            return v if v else default   # absent bitfield == C zero value
        e = {
            'sw': sw, 'rd': rd,
            'flags': d.get('flags', 'VC_RD_NOFLAG'),
            'end': 'VC_RD_END_DATA_F' in d.get('flags', ''),
            'area': word('area_size_type', 'VC_AREA_TINY'),
            'rd_type': word('rd_type', 'VC_RD_TYPE_ROAD'),
            'mv_y_type': word('mv_y_type', 'VC_MV_CHASE'),
            'cam_mv_type': word('cam_mv_type', 'VC_MV_CHASE'),
            'lim_rd_max_hy': q4f('lim_rd_max_hy'),
            'lim_rd_min_hy': q4f('lim_rd_min_hy'),
            'ofs_watch_hy': q4f('ofs_watch_hy'),
            'lens_flare': word('lens_flare', 'LensFlareType_Default'),
            'fix_ang_x': ang('fix_ang_x'),
            'fix_ang_y': ang('fix_ang_y'),
        }
        if None in (e['lim_rd_max_hy'], e['lim_rd_min_hy'], e['ofs_watch_hy'],
                    e['fix_ang_x'], e['fix_ang_y']):
            raise RuntimeError('missing scalar field in %s: %r' % (path, d))
        entries.append(e)
    return entries

def load_overlay(mapdir):
    for name in ('camera_paths.h', 'camera_paths.inc'):
        p = os.path.join(mapdir, name)
        if os.path.exists(p):
            return parse_decomp_file(p), os.path.relpath(p, DECOMP)
    raise RuntimeError('no camera_paths in ' + mapdir)

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print('%s  %s%s' % ('PASS' if ok else 'FAIL', name, (' — ' + detail) if detail else ''))

# ---------------------------------------------------------------- A: table
myov = {}
for d in sorted(glob.glob(os.path.join(DECOMP, 'src/maps/map*_s*'))):
    m = re.search(r'(map\d+_s\d+)$', d)
    ents, src = load_overlay(d)
    myov[m.group(1).upper()] = (ents, src)

table = json.load(open(os.path.join(REPO, 'tools/camera_paths_table.json')))
ov = table['overlays']
check('A: 43 decomp overlays parsed, table has the same 43',
      set(myov) == set(ov) and len(ov) == 43,
      'mine %d, table %d' % (len(myov), len(ov)))

FIELDS = ('sw', 'rd', 'flags', 'end', 'area', 'rd_type', 'mv_y_type',
          'cam_mv_type', 'lim_rd_max_hy', 'lim_rd_min_hy', 'ofs_watch_hy',
          'lens_flare', 'fix_ang_x', 'fix_ang_y')
nA = nAz = 0
diffA = []
for k in sorted(myov):
    mine, src = myov[k]
    tz = ov[k]['zones']
    if len(mine) != len(tz):
        diffA.append('%s: count mine %d vs table %d' % (k, len(mine), len(tz)))
        continue
    for i, (a, b) in enumerate(zip(mine, tz)):
        for f in FIELDS:
            av, bv = a[f], b.get(f)
            if f in ('sw', 'rd'):
                okf = all(abs(x - y) < 1e-12 for x, y in zip(av, bv)) if isinstance(bv, list) else False
            elif isinstance(av, float):
                okf = bv is not None and abs(av - float(bv)) < 1e-12
            else:
                okf = (av == bv)
            if not okf:
                diffA.append('%s zone %d field %s: mine %r vs table %r' % (k, i, f, av, bv))
        nAz += 1
    nA += 1
check('A: every zone of every overlay verbatim (Q4 trunc / Q8 quantized decode)',
      not diffA and nA == 43, '%d overlays, %d zone records compared; %d diffs%s'
      % (nA, nAz, len(diffA), '; first: ' + diffA[0] if diffA else ''))

# ---------------------------------------------------------------- B+C+D+E
sys.path.insert(0, os.path.join(REPO, 'tools'))
import camera_roads  # the verbatim vc_main.c port (solver only; my data)

def read_glb(path):
    d = open(path, 'rb').read()
    n = struct.unpack_from('<I', d, 12)[0]
    return json.loads(d[20:20 + n])

glbs = sorted(glob.glob(os.path.join(REPO, 'glbs_v33', '*.glb')))
diffB, diffC, diffD, diffE = [], [], [], []
maxd = [0.0, 0.0]   # max |dyaw|, |dpitch| across FIX_ANG records
nB = nC = nCfa = nD = nE = 0
engine_probes = []   # for stage 2
room_types = {}
for p in glbs:
    room = os.path.basename(p)[:-4]
    j = read_glb(p)
    c = j['scenes'][0]['extras']['SH1X'].get('cameras')
    if not c:
        diffB.append('%s: no SH1X.cameras' % room); continue
    src = c['source']
    mk = re.search(r'maps/(map\d+_s\d+)/', src)
    ovk = mk.group(1).upper()
    if ovk not in myov:
        diffB.append('%s: source overlay %s not parsed' % (room, ovk)); continue
    mine, srcfile = myov[ovk]
    tz = c['zones']
    if len(tz) != len(mine):
        diffB.append('%s: zone count %d vs decomp %s %d' % (room, len(tz), srcfile, len(mine)))
    else:
        okz = True
        for i, (a, b) in enumerate(zip(mine, tz)):
            for f in FIELDS:
                av, bv = a[f], b.get(f)
                if f in ('sw', 'rd'):
                    okf = all(abs(x - y) < 1e-12 for x, y in zip(av, bv)) if isinstance(bv, list) else False
                elif isinstance(av, float):
                    okf = bv is not None and abs(av - float(bv)) < 1e-12
                else:
                    okf = (av == bv)
                if not okf:
                    okz = False
                    diffB.append('%s zone %d %s: GLB %r vs decomp %r (%s)' % (room, i, f, bv, av, srcfile))
        if okz:
            nB += 1
    room_types.setdefault(ovk, []).append(room)

    # C: re-derive every emitted camera from MY parsed entries.
    # The record's "spot" is emitted in the GLB frame (ipd2gltf.py W75
    # audit F4: [x, -z_decomp]); derive_zone_camera takes decomp (x, z).
    # eye/watch are rounded to 4 decimals in the emission (tol 5.05e-5).
    fa, zc = c.get('fixedAngles', []), c.get('zoneCameras', [])
    def spot_dec(rec):
        sx, sz = rec['spot']
        return (sx, -sz)                      # GLB -> decomp
    # the emission spot: sw cap chunk-INTERIOR center (ipd2gltf.py:7098-
    # 7123, W89b audit F-E) + the winner-scan bounds = the chunk interior;
    # chunkX/chunkZ are quoted in cameras.roomFilter
    rf = c.get('roomFilter', '')
    mcx = re.search(r'chunkX=(-?\d+), chunkZ=(-?\d+)', rf)
    chunk = (int(mcx.group(1)) * 40.0, (int(mcx.group(1)) + 1) * 40.0,
             int(mcx.group(2)) * 40.0, (int(mcx.group(2)) + 1) * 40.0) if mcx else None
    def emit_spot(z):
        sw = z['sw']
        sx0, sx1 = min(sw[0], sw[1]), max(sw[0], sw[1])
        sz0, sz1 = min(sw[2], sw[3]), max(sw[2], sw[3])
        if chunk is None:
            return ((sx0 + sx1) / 2.0, (sz0 + sz1) / 2.0), None
        ix0, ix1 = max(sx0, chunk[0]), min(sx1, chunk[1])
        iz0, iz1 = max(sz0, chunk[2]), min(sz1, chunk[3])
        if ix1 < ix0 or iz1 < iz0:
            return None, None
        return ((ix0 + ix1) / 2.0, (iz0 + iz1) / 2.0), chunk
    r0_by_zone = {}
    seen_zone = set()
    for rec in fa:
        zi = rec['zone']
        spot = spot_dec(rec)
        try:
            r = camera_roads.derive_zone_camera(mine, zi, spot=spot)
        except Exception as ex:
            diffC.append('%s fixedAngle zone %d: derive raised %r' % (room, zi, ex)); continue
        if r is None:
            diffC.append('%s fixedAngle zone %d: derive returned None' % (room, zi)); continue
        for fld, rk in (('eye', 'cam_glb'), ('watch', 'watch_glb')):
            for a, b in zip(r[rk], rec[fld]):
                if abs(a - b) > 5.05e-5:
                    diffC.append('%s fixedAngle zone %d %s: mine %s vs GLB %s'
                                 % (room, zi, fld, [round(v, 6) for v in r[rk]], rec[fld]))
                    break
        if abs((r.get('fovDeg') or 53.1301) - rec['fovDeg']) > 1e-9:
            diffC.append('%s fixedAngle zone %d fovDeg %s vs %s' % (room, zi, r.get('fovDeg'), rec['fovDeg']))
        nCfa += 1
        engine_probes.append({'room': room, 'glb': p, 'idx': len(engine_probes) and 0 or 0,
                              'zone': zi, 'kind': 'fixedAngle',
                              'eye': rec['eye'], 'watch': rec['watch'],
                              'fixAng': rec.get('fixAng'), 'fovDeg': rec['fovDeg']})
        # D: euler relation for FIX_ANG — view yaw == (180 - fix_ang_y) mod 360, pitch == -fix_ang_x
        if rec.get('camMvType') == 'VC_MV_FIX_ANG' and rec.get('fixAng'):
            ex, ey, ez = rec['eye']; wx, wy, wz = rec['watch']
            # the ENGINE euler convention (camdat_resolve_fixcams /
            # camtrack_fixcam_audit.mjs:105-111): yaw = atan2(px-tx, pz-tz),
            # pitch = atan2(ty-py, hypot(tx-px, tz-pz)).
            yaw = math.degrees(math.atan2(ex - wx, ez - wz)) % 360.0
            pitch = math.degrees(math.atan2(wy - ey, math.hypot(wx - ex, wz - ez)))
            # GROUND TRUTH (vwAngleToVector vw_calc.c:851-859 applied to
            # (fix_ang_x, fix_ang_y), then the (x,-y,-z) GLB map):
            #   decomp dir = (cos(fx)sin(fy), -sin(fx), cos(fx)cos(fy))
            #   -> GLB      = (cos(fx)sin(fy),  sin(fx), -cos(fx)cos(fy))
            #   engine yaw   = atan2(-dx_glb, -dz_glb) = -fix_ang_y
            #   engine pitch = atan2(dy_glb, hypot)    =  norm180(fix_ang_x)
            # the emitted watch may carry the game's chara-in-screen bias,
            # so a small delta is authentic (reported, capped at 0.75 deg)
            want_yaw = (-rec['fixAng'][1]) % 360.0
            fx = rec['fixAng'][0] % 360.0
            if fx > 180.0: fx -= 360.0
            want_pitch = fx
            dyaw = min(abs(yaw - want_yaw), 360 - abs(yaw - want_yaw))
            dp = pitch - want_pitch
            maxd[0] = max(maxd[0], dyaw); maxd[1] = max(maxd[1], abs(dp))
            if dyaw > 0.75 or abs(dp) > 0.75:
                diffD.append('%s zone %d: yaw %.6f vs -fix_ang_y %.6f (d %.6f); pitch %.6f vs norm180(fix_ang_x) %.6f (d %.6f)'
                             % (room, zi, yaw, want_yaw, dyaw, pitch, want_pitch, dp))
            else:
                nD += 1
    for rec in zc:
        zi = rec['zone']
        br = rec.get('branch') or {}
        first = zi not in seen_zone
        seen_zone.add(zi)
        if first:
            sp, bnds = emit_spot(mine[zi])
            if sp is None:
                diffC.append('%s zoneCam zone %d: emitted but sw cap chunk-interior empty?' % (room, zi))
                continue
            kwargs = {'spot': sp}
            if bnds: kwargs['bounds'] = bnds
        else:
            r0 = r0_by_zone.get(zi)
            if r0 is None:
                diffC.append('%s zoneCam zone %d: branch entry without a default entry?' % (room, zi))
                continue
            kwargs = {'spot': r0['spot']}
            if br.get('facing'): kwargs['facing'] = br['facing']
            if br.get('side') is not None: kwargs['side'] = br['side']
        try:
            r = camera_roads.derive_zone_camera(mine, zi, **kwargs)
        except Exception as ex:
            diffC.append('%s zoneCam zone %d: derive raised %r' % (room, zi, ex)); continue
        if r is None:
            diffC.append('%s zoneCam zone %d: derive returned None' % (room, zi)); continue
        if first:
            r0_by_zone[zi] = r
            # the record's spot == the resolved spot (rounded 4 dec)
            for a, b in zip((r['spot'][0], -r['spot'][1]), rec['spot']):
                if abs(a - b) > 5.05e-5:
                    diffC.append('%s zoneCam zone %d spot: resolved %s vs record %s'
                                 % (room, zi, (r['spot'][0], -r['spot'][1]), rec['spot']))
                    break
        for fld, rk in (('eye', 'cam_glb'), ('watch', 'watch_glb')):
            for a, b in zip(r[rk], rec[fld]):
                if abs(a - b) > 5.05e-5:
                    diffC.append('%s zoneCam zone %d %s: mine %s vs GLB %s'
                                 % (room, zi, fld, [round(v, 6) for v in r[rk]], rec[fld]))
                    break
        nC += 1
        engine_probes.append({'room': room, 'glb': p, 'zone': zi, 'kind': 'zoneCam',
                              'eye': rec['eye'], 'watch': rec['watch'],
                              'fixAng': rec.get('fixAng'), 'fovDeg': rec['fovDeg']})
        # E: spot inside the zone's lim_sw (decomp frame, normalised rect)
        z = mine[zi]
        sx0, sx1 = min(z['sw'][0], z['sw'][1]), max(z['sw'][0], z['sw'][1])
        sz0, sz1 = min(z['sw'][2], z['sw'][3]), max(z['sw'][2], z['sw'][3])
        dxs, dzs = spot_dec(rec)
        if not (sx0 - 1e-4 <= dxs <= sx1 + 1e-4 and sz0 - 1e-4 <= dzs <= sz1 + 1e-4):
            diffE.append('%s zoneCam zone %d spot %s (dec %.3f,%.3f) outside sw %s'
                        % (room, zi, rec['spot'], dxs, dzs, z['sw']))
        else:
            nE += 1

check('B: all 60 glbs_v33 rooms: SH1X.cameras.zones verbatim vs my decomp parse',
      not diffB and nB == len(glbs), '%d/%d rooms verbatim; %d diffs%s'
      % (nB, len(glbs), len(diffB), '; first: ' + diffB[0] if diffB else ''))
check('C: all emitted room cameras re-derive from my parsed entries (%d fixedAngles + %d zoneCameras, tol 5.05e-5 = the emission 4-decimal rounding)',
      not diffC, 'n=%d+%d; %d diffs%s' % (nCfa, nC, len(diffC), '; first: ' + diffC[0] if diffC else ''))
check('D: FIX_ANG euler = the Q8 fix angle under the (x,-y,-z) map (yaw=180-fix_ang_y, pitch=-fix_ang_x)',
      not diffD, '%d records verified; max observed bias delta yaw %.4f deg pitch %.4f deg; %d diffs%s'
      % (nD, maxd[0], maxd[1], len(diffD), '; first: ' + diffD[0] if diffD else ''))
check('E: every emitted spot inside its zone lim_sw', not diffE, '%d spots checked; %d outside%s'
      % (nE, len(diffE), '; first: ' + diffE[0] if diffE else ''))

# map-type coverage (the task demands all map types sampled)
mt = {k: len(v) for k, v in sorted(room_types.items())}
check('coverage: rooms span the map types', len(room_types) >= 6,
      ' '.join('%s:%d' % kv for kv in mt.items()))

# index space for stage 2: [fixedAngles..., zoneCameras...] per room
probes = []
byroom = {}
for pr in engine_probes:
    byroom.setdefault(pr['room'], {'glb': pr['glb'], 'cams': []})['cams'].append(pr)
for room, d in sorted(byroom.items()):
    fa = [c for c in d['cams'] if c['kind'] == 'fixedAngle']
    zc = [c for c in d['cams'] if c['kind'] == 'zoneCam']
    for i, c in enumerate(fa + zc):
        probes.append({'room': room, 'glb': d['glb'], 'fixCam': i, 'kind': c['kind'],
                       'zone': c['zone'], 'eye': c['eye'], 'watch': c['watch'],
                       'fovDeg': c['fovDeg'], 'fixAng': c['fixAng']})
json.dump({'probes': probes}, open(os.path.join(os.path.dirname(A.out), 'w93b_stage1_probes.json'), 'w'))

nPass = sum(1 for r in results if r[1])
print('\nstage1: %d/%d PASS  (%d engine probes queued)' % (nPass, len(results), len(probes)))
json.dump({'results': results, 'mapTypes': mt}, open(A.out, 'w'), indent=1)
sys.exit(0 if nPass == len(results) else 1)
