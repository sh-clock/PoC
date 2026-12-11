#!/usr/bin/env python3
"""W93-B stage 2: the ENGINE camera solve (fog_poc) vs the GLB extras.

For every emitted room camera (248: 30 fixedAngles + 218 zoneCameras across
the 60 glbs_v33 rooms) run the real engine path:

    fog_poc --glb ROOM --camdat probe.json --track 0 --cam-dump csv,0

with a `fixed` camdat track carrying fixCam = i (the [fixedAngles...,
zoneCameras...] index). camdat_resolve_fixcams (src/sh1_camdat.c:760-830)
then resolves the track from SH1X.cameras and evalTrack dumps the camera:
pos / yaw / pitch / fov (float32). Verified against the extras record and
against the analytic game angle:
    yaw   = atan2(ex-wx, ez-wz)      (deg)
    pitch = atan2(wy-ey, hypot(wx-ex, wz-ez))
plus the VIEW-MATRIX equivalence: the euler must reconstruct the intended
look direction (watch - eye) to < 1e-6 (dot ≈ 1).

Usage: python3 w93b_engine_solve.py [--repo /home/z/work/PoC]
Exit 0 iff every probe passes.
"""
import argparse, csv, json, math, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('--repo', default='/home/z/work/PoC')
ap.add_argument('--probes', default=os.path.join(HERE, 'w93b_stage1_probes.json'))
ap.add_argument('--out', default=os.path.join(HERE, 'w93b_stage2.json'))
A = ap.parse_args()
REPO = A.repo
BIN = os.path.join(REPO, 'fog_poc')

probes = json.load(open(A.probes))['probes']
fails = []
n = 0
maxd = {'pos': 0.0, 'yaw': 0.0, 'pitch': 0.0, 'fov': 0.0, 'view': 0.0}
tmp = tempfile.mkdtemp(prefix='w93b_engine_')
for pr in probes:
    room, i = pr['room'], pr['fixCam']
    import struct as _s
    f32 = lambda v: _s.unpack('<f', _s.pack('<f', v))[0]
    # the engine parses SH1X.cameras as float32; quantize the same way so
    # the analytic euler is computed from the engine's own inputs (a
    # near-vertical FIX_ANG camera amplifies float32 quantization of the
    # watch by ~1000x in yaw: ERFDFE z15 pitch -88.6 deg)
    eye = [f32(v) for v in pr['eye']]
    watch = [f32(v) for v in pr['watch']]
    fov = pr['fovDeg']
    camdat = os.path.join(tmp, 'cam.json')
    json.dump({'models': [{'file': room + '.glb', 'tracks': [
        {'id': 'p', 'name': 'probe', 'type': 'fixed', 'enabled': True,
         'position': [0, 1, 0], 'fovDeg': 53.1301, 'fixCam': i}]}]},
        open(camdat, 'w'))
    out = os.path.join(tmp, 'dump.csv')
    r = subprocess.run([BIN, '--glb', pr['glb'], '--camdat', camdat,
                        '--track', '0', '--cam-dump', out + ',0'],
                       capture_output=True, text=True, cwd=REPO)
    if r.returncode != 0 or not os.path.exists(out):
        fails.append('%s fixCam %d: engine rc=%d %s' % (room, i, r.returncode, r.stderr[:200]))
        continue
    rows = list(csv.reader(open(out)))[1:]
    px, py, pz = (float(x) for x in rows[0][2:5])
    yaw, pitch, fovd = float(rows[0][9]), float(rows[0][10]), float(rows[0][11])
    dpos = max(abs(px - eye[0]), abs(py - eye[1]), abs(pz - eye[2]))
    wyaw = math.degrees(math.atan2(eye[0] - watch[0], eye[2] - watch[2]))
    wpit = math.degrees(math.atan2(watch[1] - eye[1],
                                   math.hypot(watch[0] - eye[0], watch[2] - eye[2])))
    dyaw = abs(yaw - wyaw)
    dpit = abs(pitch - wpit)
    dfov = abs(fovd - fov)
    # view-matrix equivalence: euler -> forward must reproduce watch-eye
    ry, rp = math.radians(yaw), math.radians(pitch)
    fwd = (-math.sin(ry) * math.cos(rp), math.sin(rp), -math.cos(ry) * math.cos(rp))
    want = (watch[0] - eye[0], watch[1] - eye[1], watch[2] - eye[2])
    wl = math.sqrt(sum(v * v for v in want))
    dot = sum(a * b for a, b in zip(fwd, want)) / wl
    dview = 1.0 - dot
    maxd['pos'] = max(maxd['pos'], dpos); maxd['yaw'] = max(maxd['yaw'], dyaw)
    maxd['pitch'] = max(maxd['pitch'], dpit); maxd['fov'] = max(maxd['fov'], dfov)
    maxd['view'] = max(maxd['view'], dview)
    if dpos > 2e-4 or dyaw > 1e-4 or dpit > 1e-4 or dfov > 1e-4 or dview > 1e-6:
        fails.append('%s fixCam %d (%s zone %d): pos %s vs %s (d %.2e); yaw %.4f vs %.4f; '
                     'pitch %.4f vs %.4f; fov %.4f; viewdot %.9f'
                     % (room, i, pr['kind'], pr['zone'], (px, py, pz), eye, dpos,
                        yaw, wyaw, pitch, wpit, fovd, dot))
    n += 1

print('engine probes: %d/%d ran; max deltas pos %.2e m, yaw %.2e deg, pitch %.2e deg, '
      'fov %.2e deg, view-dir 1-dot %.2e' % (n, len(probes), maxd['pos'], maxd['yaw'],
                                             maxd['pitch'], maxd['fov'], maxd['view']))
if fails:
    print('FAIL: %d' % len(fails))
    for f in fails[:20]:
        print('  ', f)
json.dump({'n': n, 'maxd': maxd, 'fails': fails}, open(A.out, 'w'), indent=1)
sys.exit(0 if not fails and n == len(probes) else 1)
