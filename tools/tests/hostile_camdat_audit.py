#!/usr/bin/env python3
"""hostile_camdat_audit.py — W87-E2 camdat parse-robustness gate.

Runs the PoC binary against tools_w86/hostile_camdat.json (the W86-d
hostile fixCam cases t1-t6 + the W87-E2 additions t7-t12) and asserts the
documented parse semantics. The oracle for every case is the camtrack
editor twin (tools/camtrack.html sanitizeTrack / the JS runtime), quoted
per case below; the C parse must match it in the hostile class exactly.

usage: python3 tools/tests/hostile_camdat_audit.py [--bin PATH] [--glb PATH]
       [--glb-dir DIR]   (default: first existing of glbs_v33/, glbs/,
                          /home/z/my-project/repos/PoC/glbs_v33)
exit:  0 all PASS, 1 any FAIL
"""
import argparse
import csv
import io
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # repo root
CAMDAT = os.path.join(ROOT, 'tools_w86', 'hostile_camdat.json')

# the parsed track list after camdat_load (t7 — the one-point curve — is
# DROPPED by the >= 2 anchor rule, so the indices shift by one from t8 on)
T8, T9, T10, T11, T12 = 6, 7, 8, 9, 10

results = []
def check(name, ok, detail=''):
    results.append([name, ok, detail])
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

def read_glb_json(path):
    d = open(path, 'rb').read()
    jlen = struct.unpack_from('<I', d, 12)[0]
    return json.loads(d[20:20 + jlen])

def dump_csv(bin, glb, track, steps=600, outdir=None):
    """run --cam-dump to a real file and parse the CSV rows back."""
    out_path = os.path.join(outdir or tempfile.gettempdir(),
                            f'w87_hostile_{track}.csv')
    r = subprocess.run([bin, '--glb', glb, '--camdat', CAMDAT,
                        '--track', str(track), '--cam-dump', out_path + f',{steps}'],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out_path):
        return None, r
    with open(out_path) as f:
        rows = list(csv.reader(f))[1:]
    os.unlink(out_path)
    return rows, r

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bin', default=os.path.join(ROOT, 'fog_poc'))
    ap.add_argument('--glb-dir', default=None)
    args = ap.parse_args()

    glb_dir = args.glb_dir
    if glb_dir is None:
        for cand in ('glbs_v33', 'glbs',
                     '/home/z/my-project/repos/PoC/glbs_v33'):
            if os.path.isdir(os.path.join(ROOT, cand)):
                glb_dir = os.path.join(ROOT, cand)
                break
    glb = os.path.join(glb_dir, 'ER0201.glb')
    if not os.path.exists(glb):
        print(f'no ER0201.glb under {glb_dir}')
        return 1

    # ---- t1-t6: the W86-d fixCam classes still behave (regression re-check)
    r = subprocess.run([args.bin, '--glb', glb, '--camdat', CAMDAT,
                        '--shot', 't=0.5,file=' + os.path.join(
                            tempfile.gettempdir(), 'w87h_shot.png')],
                       capture_output=True, text=True)
    out = r.stdout + r.stderr
    check('W86 regression: OOB fixCam 99 warned, authored fields stand',
          'fixCam 99 out of range' in out)
    check('W86 regression: 1e999 fixCam dropped (the isFinite twin rule)',
          '1e999' not in out and 'fixCam 0 <- game camera' not in out)
    check('W86 regression: the line-track fixCam ignored',
          'fixCam is a FIXED-track reference (this track is line' in out)
    check('W86 regression: clean exit', r.returncode == 0)

    # ---- t7: the one-point curve is DROPPED (11 parsed tracks, not 12 —
    # a 12th would make --track 11 the last valid index and exit 0)
    r = subprocess.run([args.bin, '--glb', glb, '--camdat', CAMDAT,
                        '--track', '11', '--shot', 't=0.2,file=' + os.path.join(
                            tempfile.gettempdir(), 'w87h_t11.png')],
                       capture_output=True, text=True)
    out = r.stdout + r.stderr
    check('t7 dropped: only 11 track(s) parsed (the >=2 anchor rule)',
          'only 11 track(s) in camdat' in out and r.returncode == 1)

    # ---- t8: junk polyline points — junk entries default (0,1,0), no crash
    rows, r = dump_csv(args.bin, glb, T8, steps=40)
    ok = rows is not None and r.returncode == 0
    if ok:
        # waypoints (0,1,0)x4 then (4,1,0): x runs 0..4, y stays 1
        ys = {row[3] for row in rows}
        xs = [float(row[2]) for row in rows]
        ok = ys == {'1'} and abs(min(xs)) < 1e-6 and abs(max(xs) - 4.0) < 0.05
    check('t8 junk points: defaults applied, no crash, geometry exact', ok)

    # ---- t9: STRING arc bounds — present-but-not-null => arcBounds TRUE
    # with the -90/90 defaults (the JS `!= null` + num() rule; both twins
    # ricochet inside the arc, x never goes negative around center 0)
    rows, r = dump_csv(args.bin, glb, T9, steps=400)
    ok = rows is not None and r.returncode == 0
    if ok:
        xs = [float(row[2]) for row in rows]
        ok = min(xs) >= -1e-3 and max(xs) <= 2.0 + 1e-3
    check('t9 string arc bounds: present-and-bounded (x in [0,2], the -90/90 ricochet)', ok)

    # ---- t10/t11: non-finite / int-overflow lanes -> 64 (the W87-E2 fix:
    # clamp-before-cast; the JS twin's clamp(Math.round(inf)||2, 2, 64))
    for track, label in ((T10, '1e999'), (T11, '1e10')):
        rows, r = dump_csv(args.bin, glb, track, steps=2000)
        ok = rows is not None and r.returncode == 0
        detail = ''
        if ok:
            from collections import Counter
            cnt = Counter(round(float(row[4]), 4) for row in rows)
            plateaus = sorted(z for z, c in cnt.items() if c >= 8)
            # 64 lanes over sizeZ=3: dz = 3/63, first two lane z's
            dz = 3.0 / 63.0
            ok = (len(plateaus) == 64 and
                  abs(plateaus[0] + 1.5) < 1e-4 and
                  abs(plateaus[1] - (-1.5 + dz)) < 1e-4)
            detail = f'{len(plateaus)} lane-z plateaus (want 64 at dz={dz:.5f})'
        name = 't10' if track == T10 else 't11'
        check(f'{name} lanes {label} -> 64 (the W87 clamp-before-cast fix)', ok, detail)

    # ---- t12: explicit null yaw bounds -> yawBounds FALSE -> free rotation
    # (yawSpeedDegS 30 => yaw passes 90 deg; bounded would stay in [-45,45])
    rows, r = dump_csv(args.bin, glb, T12, steps=400)
    ok = rows is not None and r.returncode == 0
    if ok:
        yaws = [float(row[9]) for row in rows]
        ok = max(abs(y) for y in yaws) > 90.0
    check('t12 null yaw bounds: free rotation (|yaw| passes 90 deg)', ok)

    n_pass = sum(1 for x in results if x[1])
    print(f'\nhostile camdat audit: {n_pass}/{len(results)} PASS')
    return 0 if n_pass == len(results) else 1

if __name__ == '__main__':
    sys.exit(main())
