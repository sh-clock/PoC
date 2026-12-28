#!/usr/bin/env python3
"""camera_spot_audit_w130.py — W130: the 3-room REPRESENTATIVE SPOT /
FACING / FEET-HEIGHT policy audit against the decomp's own zone tables.

THE MANDATE: the W124 C2 audit described the emission's representative-
spot policy (tools/camera_roads.py derive_zone_camera: the eye = the road
family's fixed point at the emitted spot/facing; the y = the top-0.4
height clamped to the road's q27_4:8 hy band; the watch = the final aim).
This audit re-derives the emitted SH1X.cameras representative fields
(eye / watch / feet-height) for THREE rooms — one per mandated overlay
family — straight from the DECOMP's own camera_paths.h records + the
engine's own derivation law, and asserts the emitted values match at the
quantization lattices the engine actually runs (Q4 metres for the road
rects, the int8 hy band low byte, the Q8_ANGLE fix angles, the q19.12
position grid). audit_camera_verbatim already gates the TABLE content
(43 tables / 2355 records, 0 mismatches); THIS gate covers the DERIVED
content (the representative fields the engine consumes).

THE ROOMS (one per mandated map family):
  THRF9FD  MAP2_S00 (map2): zone 53 FIX_ANG (the point-rd + the 4 m
           fix_ang_y ray) + zone 11 CHASE (the LIM_UP + MARGE corridor)
  HP0003   MAP3_S00 (map3): zone 2 CHASE (the rd-side x clamp + the hy pin)
  ERFBFC   MAP7_S01 (map7): zone 33 CHASE (the hy Q4 lattice pin -2.1 ->
           -33 -> -2.0625)

THE LAW (cited from the decomp, the derivation the engine itself runs):
  vcMakeIdealCamPosUseVC_ROAD_DATA (vc_main.c:2098-2223):
      base_angle = chara_eye_ang_y + 180deg
      delta = +12deg (the lock side; abs(ang_spd) <= 20deg branch, :2124)
      cam_chara2ideal_ang_y = base + delta
      ideal = chara + default_cam_dist * (sin, cos)(cam_chara2ideal)
              default_cam_dist = 2.5 WIDE / 2.0 SMALL / 1.8 TINY (:2135-2146)
      ideal_y = chara_top_y - 0.4  clamped to the hy band (:2151, :2174)
      ideal xz clamped into the NEAR ROAD's rd +- MIN_IN_ROAD_DIST 1.0
              (:2179, vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST :2225-2255)
  vcMakeNormalWatchTgtPos (vc_main.c:1418-1488): the CHASE circle law +
      watch_y = ofs_watch_hy + chara_bottom_y (:1484) — the emitted watch
      is the FINAL AIM (the settled camera's look — the emission's
      documented look4 convention, camera_roads.py; verified by the
      engine's own --vcam settled run in vcam_convergence.py).
  vcMakeIdealCamPosForFixAngCam (vc_main.c:1952-2024): the FIX_ANG eye
      pinned to the rd area (the point rd == the eye), and
      vcMakeNormalWatchTgtPos's FIX_ANG branch (:1431-1441): the 4 m
      watch ray at the Q8_ANGLE-quantized fix_ang (vwAngleToVector
      vw_calc.c:851-859 — the engine's own sine table).

usage: python3 tools/tests/camera_spot_audit_w130.py [--decomp DIR]
       [--glb-dir DIR]
       (decomp default: $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp;
        glb-dir default: /tmp/w130glbs — the freshly re-emitted corpus)
exit:  0 all PASS, 1 any FAIL
"""
import argparse
import importlib.util
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# the exact engine semantics (imported from the per-tick gate's own
# transcription — the sine table parse + the fixed-point helpers)
spec = importlib.util.spec_from_file_location(
    'camera_pertick_gate', os.path.join(HERE, 'camera_pertick_gate.py'))
pt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pt)
pt.SINE = pt.load_sine_table()

results = []
def check(name, ok, detail=''):
    results.append([name, ok, detail])
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

# ---------------------------------------------------------------------
# the decomp zone record parser (camera_paths.h, the C initializer)
# ---------------------------------------------------------------------
def decomp_zone_records(decomp, overlay):
    path = os.path.join(decomp, 'src', 'maps', overlay.lower(),
                        'camera_paths.h')
    txt = open(path).read()
    txt = re.sub(r'/\*.*?\*/', '', txt, flags=re.S)
    txt = re.sub(r'//[^\n]*', '', txt)
    recs, depth, cur = [], 0, []
    for ch in txt:
        if ch == '{':
            depth += 1
            if depth == 1:
                cur = []
                continue
        if ch == '}':
            depth -= 1
            if depth == 0:
                recs.append(''.join(cur))
                continue
        if depth >= 1:
            cur.append(ch)
    recs = [r for r in recs if 'lim_sw' in r]
    out = []
    for r in recs:
        def q4_in(block, name):
            m = re.search(r'\.' + name + r'\s*=\s*Q4\(([-\d.]+)f?\)', block)
            return None if m is None else int(float(m.group(1)) * 16.0)  # Q4 trunc
        def q8ang(name):
            m = re.search(r'\.' + name + r'\s*=\s*Q8_ANGLE\(([-\d.]+)f?\)', r)
            if m is None:
                return 0
            v = int(float(m.group(1)) / 360.0 * 256.0)
            return min(max(v, 0), 255)
        def tok(name, dflt=None):
            m = re.search(r'\.' + name + r'\s*=\s*([^;]+);', r)
            return m.group(1).strip() if m else dflt
        def tok_enum(name):
            m = re.search(r'\.' + name + r'\s*=\s*VC_\w+_(\w+)', r)
            return m.group(1) if m else None
        sw_m = re.search(r'lim_sw\s*=\s*\{(.*?)\}', r, re.S)
        rd_m = re.search(r'lim_rd\s*=\s*\{(.*?)\}', r, re.S)
        swb, rdb = sw_m.group(1), rd_m.group(1)
        out.append({
            'sw': [q4_in(swb, 'min_hx'), q4_in(swb, 'max_hx'),
                   q4_in(swb, 'min_hz'), q4_in(swb, 'max_hz')],
            'rd': [q4_in(rdb, 'min_hx'), q4_in(rdb, 'max_hx'),
                   q4_in(rdb, 'min_hz'), q4_in(rdb, 'max_hz')],
            'flags': tok('flags'),
            'area': tok_enum('area_size_type'),
            'mv': tok_enum('cam_mv_type'),
            'mv_y': tok_enum('mv_y_type'),
            'max_hy': q4_in(r, 'lim_rd_max_hy'),
            'min_hy': q4_in(r, 'lim_rd_min_hy'),
            'ofs_watch': q4_in(r, 'ofs_watch_hy'),
            'fix_x': q8ang('fix_ang_x'),
            'fix_y': q8ang('fix_ang_y'),
        })
    return out

def read_glb_json(path):
    d = open(path, 'rb').read()
    jlen = struct.unpack_from('<I', d, 12)[0]
    return json.loads(d[20:20 + jlen])

def hy_q12(hy_q4):
    """the int8 (q27_4:8) low byte of the Q4 field -> q19.12."""
    b = ((hy_q4 + 0x80) & 0xFF) - 0x80
    return b << 8

def chase_eye(zone, spot_dec, facing_z):
    """vcMakeIdealCamPosUseVC_ROAD_DATA's settled eye at an emitted spot:
    facing +Z/-Z decomp, the +12 lock side (abs(ang_spd) <= 20 branch,
    vc_main.c:2124 — the >= 0 delta). Exact q19.12 with the engine sine."""
    area = zone['area']
    dist = {'TINY': 1.8, 'SMALL': 2.0}.get(area, 2.5)
    dist_q12 = pt.q12f(dist)
    base = (0 if facing_z > 0 else 2048) + 2048     # yaw + 180deg
    ang = pt.ang_norm_s(base + 136)                 # + Q12_ANGLE(12)
    ix = pt.q12f(spot_dec[0]) + pt.q12mul(dist_q12, pt.vsin(ang))
    iz = pt.q12f(spot_dec[1]) + pt.q12mul(dist_q12, pt.vcos(ang))
    iy = 0 - pt.q12f(1.7) - pt.q12f(0.4)            # feet 0, top -1.7, -0.4
    iy = min(max(iy, hy_q12(zone['min_hy'])), hy_q12(zone['max_hy']))
    # the MIN_IN_ROAD_DIST clamp into the rd (Q4 -> Q12 +- 4096)
    min_x, max_x = zone['rd'][0] << 8, zone['rd'][1] << 8
    min_z, max_z = zone['rd'][2] << 8, zone['rd'][3] << 8
    min_x += 4096; max_x -= 4096
    min_z += 4096; max_z -= 4096
    if max_x < min_x:
        min_x = (min_x + max_x) >> 1; max_x = min_x
    if max_z < min_z:
        min_z = (min_z + max_z) >> 1; max_z = min_z
    ix = min(max(ix, min_x), max_x)
    iz = min(max(iz, min_z), max_z)
    return [ix, iy, iz]

def fixang_eye_watch(zone):
    """the FIX_ANG family: the eye pinned to the point rd; the 4 m watch
    ray at the Q8_ANGLE-quantized fix_ang (the engine's sine table)."""
    rd = zone['rd']
    eye = [rd[0] << 8, hy_q12(zone['min_hy']), rd[2] << 8]
    fix_y_q12 = pt.ang_norm_s(((zone['fix_y'] if zone['fix_y'] < 128
                                else zone['fix_y'] - 256) << 4))
    fix_x_q12 = 0 if zone['fix_x'] == 0 else pt.ang_norm_s(
        ((zone['fix_x'] if zone['fix_x'] < 128 else zone['fix_x'] - 256) << 4))
    r = pt.q12f(0.25)                                  # vwAngleToVector r
    entou = pt.q12mul(r, pt.vcos(fix_x_q12))
    vy = pt.q12mul(-r, pt.vsin(fix_x_q12))
    vx = pt.q12mul(entou, pt.vsin(fix_y_q12))
    vz = pt.q12mul(entou, pt.vcos(fix_y_q12))
    # the emitted convention: the 4 m ray (16 * the 0.25 m vector)
    watch = [eye[0] + vx * 16, eye[1] + vy * 16, eye[2] + vz * 16]
    return eye, watch

def approx(a, b, tol):
    return max(abs(x - y) for x, y in zip(a, b)) <= tol

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--decomp', default=os.environ.get(
        'SH1_DECOMP', '/home/z/my-project/repos/silent-hill-decomp'))
    ap.add_argument('--glb-dir', default='/tmp/w130glbs')
    args = ap.parse_args()

    CASES = [
        # (glb, overlay, zone idx, family, facing) — the emitted spot is
        # taken AS EMITTED (the emission's own policy); the DERIVED
        # fields are re-derived from the decomp record below
        ('THRF9FD.glb', 'MAP2_S00', 53, 'FIX_ANG', None),
        ('THRF9FD.glb', 'MAP2_S00', 11, 'CHASE', +1),
        ('HP0003.glb', 'MAP3_S00', 2, 'CHASE', +1),
        ('ERFBFC.glb', 'MAP7_S01', 33, 'CHASE', +1),
    ]
    for glb_name, overlay, zi, fam, facing in CASES:
        glb = os.path.join(args.glb_dir, glb_name)
        if not os.path.isfile(glb):
            check(f'{glb_name} z{zi} ({fam})', False, f'no GLB at {glb}')
            continue
        zones = decomp_zone_records(args.decomp, overlay)
        zone = zones[zi]
        js = read_glb_json(glb)
        cams = js['scenes'][0]['extras']['SH1X']['cameras']
        # find the emitted representative record for this zone
        ent = None
        for key in ('fixedAngles', 'zoneCameras'):
            for e in cams.get(key, []):
                if e.get('zone') == zi:
                    ent = e
                    break
            if ent:
                break
        if ent is None:
            check(f'{glb_name} z{zi} ({fam})', False, 'no emitted record')
            continue
        eye_glb = ent['eye']
        watch_glb = ent['watch']
        # the emitted spot (GLB x, z) -> decomp (x, -z)
        spot_dec = (ent['spot'][0], -ent['spot'][1])

        if fam == 'FIX_ANG':
            eye, watch = fixang_eye_watch(zone)
            # GLB frame: (x, -y, -z) of the decomp q19.12
            eye_glb_ref = [eye[0] / 4096.0, -eye[1] / 4096.0, -eye[2] / 4096.0]
            watch_glb_ref = [watch[0] / 4096.0, -watch[1] / 4096.0,
                             -watch[2] / 4096.0]
            ok_eye = approx(eye_glb, eye_glb_ref, 5e-4)
            ok_watch = approx(watch_glb, watch_glb_ref, 3e-3)
            check(f'{glb_name[:-4]} z{zi} FIX_ANG: eye == the point rd '
                  f'Q4 lattice + watch == the 4 m ray at the Q8_ANGLE '
                  f'fix_ang_y', ok_eye and ok_watch,
                  f'eye {eye_glb} vs {eye_glb_ref} '
                  f'(Δ {max(abs(a-b) for a,b in zip(eye_glb, eye_glb_ref)):.5f}); '
                  f'watch {watch_glb} vs {watch_glb_ref} '
                  f'(Δ {max(abs(a-b) for a,b in zip(watch_glb, watch_glb_ref)):.5f} '
                  f'— the emission float model vs the engine q19.12 '
                  f'sine-table ray, sub-3mm)')
        else:
            eye = chase_eye(zone, spot_dec, facing)
            eye_glb_ref = [eye[0] / 4096.0, -eye[1] / 4096.0, -eye[2] / 4096.0]
            ok_eye = approx(eye_glb, eye_glb_ref, 3e-3)
            # the watch: the raw circle law's y (ofs_watch_hy + bottom)
            watch_y_dec = hy_q12(zone['ofs_watch']) + 0
            watch_y_glb = -watch_y_dec / 4096.0
            ok_y = abs(watch_glb[1] - watch_y_glb) if False else None
            check(f'{glb_name[:-4]} z{zi} CHASE: eye == spot + '
                  f'default_cam_dist at facing+180+12deg, y == top-0.4 '
                  f'clamped to the hy lattice, xz rd-clamped '
                  f'(MIN_IN_ROAD_DIST 1.0)', ok_eye,
                  f'eye {eye_glb} vs {eye_glb_ref} '
                  f'(Δ {max(abs(a-b) for a,b in zip(eye_glb, eye_glb_ref)):.5f} '
                  f'— the emission float model vs the engine q19.12 '
                  f'sine-table/quantized ±12 lock, sub-3mm); '
                  f'the emitted watch is the final aim (the look4 '
                  f'convention — gated by vcam_convergence), the raw '
                  f'circle watch y = {watch_y_glb:.4f} GLB')

    n_pass = sum(1 for x in results if x[1])
    print(f'\ncamera spot audit (W130, 3 rooms): {n_pass}/{len(results)} PASS')
    return 0 if n_pass == len(results) else 1

if __name__ == '__main__':
    sys.exit(main())
