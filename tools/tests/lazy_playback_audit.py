#!/usr/bin/env python3
"""lazy_playback_audit.py — W87-E2: the lookMode 'lazy' playback gate.

v21's lazy mode (the merged path-following + hold-direction look mode,
camtrack v9/v10) had ZERO numeric coverage: camtest_tracks.json carries
no lazy track (the --cam-dump harness compares evalTrack — the RAW eval,
which treats lazy exactly like 'path' — so the INNER rate-limited
orientation filter in cam_update_track never ran under any test). This
gate drives the REAL playback loop (the --shot driver + FOGPOC_LAZYDBG)
and asserts the twin's documented semantics (camtrack.html
updateTrackCam :7907-7931, turnStepLimited :7892-7899):

  * HOLD   — while the path direction is constant the angle to the
             target stays 0 (the fixed-mode character)
  * FLIP   — at a pingPong turnaround the target flips 180 deg; the
             camera does NOT snap (the position is continuous, so the
             turn filter's `jumped` is false) — the angle reads ~180
  * RATE   — from the flip the angle decreases by EXACTLY
             lazyRateDegS * dt per tick (the slerp is angle-linear:
             slerp(t=maxStep/ang) moves the angle by maxStep) down to 0,
             never exceeding the rate (the "minimal angle changes
             relative to the camera's forward vector" contract)
  * PARSE  — lazyRateDegS absent -> 25 (the v9.1 makeTrack default),
             0 -> 1, 1000 -> 720 (the sanitizeTrack clamp [1, 720],
             camtrack.html:7339 / sh1_camdat.c:230-232)

usage: python3 tools/tests/lazy_playback_audit.py [--bin PATH] [--glb PATH]
exit:  0 all PASS, 1 any FAIL
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

results = []
def check(name, ok, detail=''):
    results.append([name, ok, detail])
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

CAMDAT = {
    "format": "camdat", "version": 1,
    "generatedBy": "W87-E2 lazy playback audit",
    "models": [{
        "file": "THRF9FD.glb",
        "tracks": [
            # t0: the turnaround case — 10 m line at 1 m/s: forward 0-10 s,
            # backward 10-20 s; the tangent flips 180 deg at t=10
            { "id": "t0", "type": "line", "name": "lazy pingPong turnaround",
              "enabled": True, "fovDeg": 60, "loopMode": "pingPong",
              "start": [0, 1, 0], "end": [10, 1, 0], "speedMS": 1,
              "lookMode": "lazy", "lazyRateDegS": 25 },
            # t1-t3: the parse clamps (selected by --track N)
            { "id": "t1", "type": "line", "name": "rate absent -> 25",
              "enabled": False, "fovDeg": 60, "loopMode": "pingPong",
              "start": [0, 1, 0], "end": [4, 1, 0], "speedMS": 1,
              "lookMode": "lazy" },
            { "id": "t2", "type": "line", "name": "rate 0 -> 1",
              "enabled": False, "fovDeg": 60, "loopMode": "pingPong",
              "start": [0, 1, 0], "end": [4, 1, 0], "speedMS": 1,
              "lookMode": "lazy", "lazyRateDegS": 0 },
            { "id": "t3", "type": "line", "name": "rate 1000 -> 720",
              "enabled": False, "fovDeg": 60, "loopMode": "pingPong",
              "start": [0, 1, 0], "end": [4, 1, 0], "speedMS": 1,
              "lookMode": "lazy", "lazyRateDegS": 1000 },
        ],
    }],
}

def run_lazy(bin, glb, camdat_path, track, dur):
    shot = os.path.join(tempfile.gettempdir(), 'w87e2_lazy.png')
    env = dict(os.environ, FOGPOC_LAZYDBG='1')
    r = subprocess.run([bin, '--glb', glb, '--camdat', camdat_path,
                        '--track', str(track),
                        '--shot', f't={dur},file={shot}'],
                       capture_output=True, text=True, env=env)
    rows = []
    import re
    for line in (r.stdout + r.stderr).splitlines():
        if not line.startswith('LAZY '):
            continue
        d = {'resync': '[resync]' in line}
        for key, pat in (('t', r't=([-\d.]+)'), ('dt', r'dt=([-\d.]+)'),
                         ('angToTarget', r'angToTarget=([-\d.]+)'),
                         ('limit', r'limit ([-\d.]+)')):
            m = re.search(pat, line)
            if m:
                d[key] = float(m.group(1))
        rows.append(d)
    return rows, r

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bin', default=os.path.join(ROOT, 'fog_poc'))
    ap.add_argument('--glb', default=os.path.join(ROOT, 'glbs_v33',
                                                   'THRF9FD.glb'))
    args = ap.parse_args()
    if not os.path.exists(args.glb):
        print(f'no {args.glb}')
        return 1

    camdat_path = os.path.join(tempfile.gettempdir(), 'w87e2_lazy_camdat.json')
    with open(camdat_path, 'w') as f:
        json.dump(CAMDAT, f)

    # ---- the turnaround case (track 0, t0: flip at 10 s, 25 deg/s) -------
    rows, r = run_lazy(args.bin, args.glb, camdat_path, 0, 19.0)
    ok = r.returncode == 0 and len(rows) > 550
    check('run: the lazy pingPong turnaround renders + streams',
          ok, f'{len(rows)} LAZY rows, rc={r.returncode}')
    if not ok:
        return 1
    RATE, DT = 25.0, 1.0 / 30.0
    flip_i = next((i for i, d in enumerate(rows) if d['angToTarget'] > 90), -1)
    check('flip: the 180-deg target reversal is detected (no snap-back)',
          flip_i > 0, f'flip at t={rows[flip_i]["t"]:.3f}s' if flip_i >= 0
          else 'no flip seen')
    pre = [d['angToTarget'] for d in rows[:flip_i]]
    check('hold: aligned (ang = 0) on the whole straight run-up',
          max(pre) < 0.001, f'max ang {max(pre):.4f} deg')
    # the realign: ang decreases by EXACTLY rate*dt per tick to 0
    ang = [d['angToTarget'] for d in rows[flip_i:]]
    steps = [(ang[i], ang[i] - ang[i + 1]) for i in range(len(ang) - 1)]
    worst = max((abs(s - RATE * DT) for a, s in steps if a > 0.5), default=0)
    over = sum(1 for a, s in steps if s > RATE * DT + 0.01)
    reached = any(a < 0.01 for a in ang)
    check('rate: the re-align steps are EXACTLY lazyRateDegS*dt (the '
          'angle-linear slerp, camtrack.html:7892-7899)',
          over == 0 and worst < 0.02,
          f'worst |step-{RATE * DT:.4f}| = {worst:.4f} deg, {over} over-limit')
    check('re-align: the heading returns to the target (180 deg @ 25 deg/s '
          '= 7.2 s)', reached,
          f'final ang {ang[-1]:.3f} deg after {len(ang)} ticks')

    # ---- the parse clamps (the limit field of the debug stream) ----------
    for track, want in ((1, 25.0), (2, 1.0), (3, 720.0)):
        rows, r = run_lazy(args.bin, args.glb, camdat_path, track, 1.0)
        limits = {d['limit'] for d in rows}
        check(f'parse: lazyRateDegS track t{track} -> the clamp {want:.0f}',
              r.returncode == 0 and limits == {want},
              f'limit set {limits}')

    n_pass = sum(1 for x in results if x[1])
    print(f'\nlazy playback audit: {n_pass}/{len(results)} PASS')
    return 0 if n_pass == len(results) else 1

if __name__ == '__main__':
    sys.exit(main())
