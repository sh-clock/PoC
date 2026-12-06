#!/usr/bin/env python3
"""dms_crosscheck.py — the W80 DMS-port gate (src/sh1_dms.c).

Cross-checks the engine's `--cutscene-dump FILE.csv` output against an
INDEPENDENT Python implementation of the verbatim sampling pipeline
(silent-hill-decomp src/bodyprog/chara/dms.c:54-323 in Python fixed-point:
Q12_MULT_PRECISE as (a*b)>>12, Q12_ANGLE_NORM_S as the EXACT 32-bit
semantics of ((a<<20)>>20) on s32 — i.e. sign-extend the low 12 bits (the
signed <<20 OVERFLOWS s32 on the real target/MIPS; e.g. +2048 wraps to
-2048: the +180deg/-180deg seam), the SegmentState/KeyframeIdx/hold-range
walk, the Q8 keyframe lerp + the raw-Q8 origin add, then <<4 to Q19.12
meters). Every camera row (pos/look/projDist) and every actor row (the full
TRS: position + Q3.12 rotation in degrees) must match the C dump exactly
(< 1e-6 m; projDist integer-exact; rotations within the %.4f CSV quantum).

usage: python3 -I dms_crosscheck.py [CSV_DIR] [ANIM_DIR]
       CSV_DIR  where the --cutscene-dump CSVs live (default /tmp/cutscene)
       ANIM_DIR the rip's ANIM folder (default /home/z/my-project/sh1_assets/ANIM)
PREREQ: the three dumps, run from the PoC root:
       ./fog_poc --glb glbs_anim/APU0002.glb \
           --cutscene $ANIM/OPEN.DMS   --cutscene-dump $CSV/open.csv   --no-anims
       ./fog_poc --glb glbs_anim/APU0002.glb \
           --cutscene $ANIM/AMUSE1.DMS --cutscene-dump $CSV/amuse1.csv --no-anims
       ./fog_poc --glb glbs_anim/APU0002.glb \
           --cutscene $ANIM/PARK.DMS   --cutscene-dump $CSV/park.csv   --no-anims
exit:   0 all PASS, 1 any FAIL (the first mismatches are printed)

The three files exercise everything: OPEN = the design doc's reference (1
segment, 73 cam kf, HERO 67 kf/2 holds — and the risk-#1 truncation claim
DISPROVEN: 0x40+73*16=0x4D0 +2*6+67*12 = exactly 2048 = the file size);
AMUSE1 = 7 segments + 41-hold HERO track + 5 actors; the camera projDist
stays 250..358 (never <= 0 — the W80 audit correction: the first draft's
"-825 ramp" claim was wrong; the <= 0 fov fallback is corrupt-file defense
only). PARK = 196 kf clean-fov (205..227). 2087 rows total at W80
verification.
"""
import struct, csv, sys, os

CSV_DIR = sys.argv[1] if len(sys.argv) > 1 else '/tmp/cutscene'
ANIM = sys.argv[2] if len(sys.argv) > 2 else '/home/z/my-project/sh1_assets/ANIM'

def parse_dms_full(path):
    d = open(path, 'rb').read()
    chr_n, seg_n = d[1], d[2]
    seg_off, = struct.unpack_from('<I', d, 8)
    ox, oy, oz = struct.unpack_from('<iii', d, 12)
    ce_off, = struct.unpack_from('<I', d, 24)
    segs = [struct.unpack_from('<hh', d, seg_off + 4 * i) for i in range(seg_n)]
    def entry(off, kfsz):
        k, = struct.unpack_from('<h', d, off)
        hn = d[off + 2]
        nm = d[off + 4:off + 8].decode('ascii')
        ho, ko = struct.unpack_from('<II', d, off + 8)
        holds = [struct.unpack_from('<hhh', d, ho + 6 * i) for i in range(hn)]
        # NOTE: kfsz is the SHORT count; the keyframe BYTE stride is kfsz*2
        kfs = [struct.unpack_from('<%dh' % kfsz, d, ko + kfsz * 2 * i)
               for i in range(k)]
        return dict(nm=nm, k=k, holds=holds, kfs=kfs)
    cam = entry(28, 8)          # s_DmsHeader.cameraEntry INLINE at 0x1C
    chars = [entry(ce_off + 16 * i, 6) for i in range(chr_n)]
    return dict(origin=(ox, oy, oz), segs=segs, cam=cam, chars=chars)

def q12mp(a, b): return (a * b) >> 12

def norm_s(a):
    # the exact s32 semantics of Q12_ANGLE_NORM_S(((a<<20)>>20))
    # (fixed_point.h:489): the <<20 overflow DISCARDS the high bits and the
    # >>20 sign-extends from bit 11 -> sext12(a & 0xFFF). +2048 -> -2048.
    a &= 0xFFF
    return a - 0x1000 if a & 0x800 else a
def angle_lerp(f, t, alpha): return norm_s(q12mp(norm_s(t - f), alpha) + f)

def kf_idx_get(frame, e):
    kf = frame
    for (s, t, k) in e['holds']:
        if frame < s: break
        if frame <= t:
            kf = k
            break
        kf -= t - s
    return max(0, min(kf, e['k'] - 1))

def seg_state(tq, segs):
    fi = tq >> 12
    for (s, c) in segs:
        if fi == s + c - 1:
            # dms.c:274-279: frameCount > 1 -> Ending ELSE SingleFrame —
            # a degenerate frameCount == 0/1 segment end is SingleFrame
            # (the old `c == 1` test misclassified c == 0 as END)
            return 'END' if c > 1 else 'SINGLE'
    return 'INTERP'

def interp_get(tq, e, segs):
    st = seg_state(tq, segs)
    if st == 'INTERP':
        prev = tq >> 12; nxt = prev + 1; alpha = tq & 0xFFF
    elif st == 'SINGLE':
        prev = tq >> 12; nxt = prev; alpha = 0
    else:
        prev = (tq >> 12) - 1; nxt = prev + 1; alpha = (tq & 0xFFF) + 4096
    return kf_idx_get(prev, e), kf_idx_get(nxt, e), alpha

def cam_sample(tq, D):
    p, n, a = interp_get(tq, D['cam'], D['segs'])
    k0, k1 = D['cam']['kfs'][p], D['cam']['kfs'][n]
    out = [k0[i] + q12mp(k1[i] - k0[i], a) for i in range(6)]
    pj = k0[7] + q12mp(k1[7] - k0[7], a)
    ox, oy, oz = D['origin']
    pos = [(out[i] + (ox, oy, oz)[i]) << 4 for i in range(3)]
    look = [(out[3 + i] + (ox, oy, oz)[i]) << 4 for i in range(3)]
    return pos, look, pj

def char_sample(tq, D, idx):
    p, n, a = interp_get(tq, D['chars'][idx], D['segs'])
    k0, k1 = D['chars'][idx]['kfs'][p], D['chars'][idx]['kfs'][n]
    pos = [k0[i] + q12mp(k1[i] - k0[i], a) for i in range(3)]
    rot = [angle_lerp(k0[3 + i], k1[3 + i], a) for i in range(3)]
    ox, oy, oz = D['origin']
    pos = [(pos[i] + (ox, oy, oz)[i]) << 4 for i in range(3)]
    return pos, rot

def main():
    fails = 0
    for name, dms in [('open', 'OPEN'), ('amuse1', 'AMUSE1'), ('park', 'PARK')]:
        D = parse_dms_full(os.path.join(ANIM, '%s.DMS' % dms))
        rows = list(csv.DictReader(
            (l for l in open(os.path.join(CSV_DIR, '%s.csv' % name))
             if not l.startswith('#'))))
        nchk = nbad = 0
        for r in rows:
            f = int(r['frame']); tq = f << 12
            pos, look, pj = cam_sample(tq, D)
            if not (abs(pos[0] / 4096.0 - float(r['cam_px'])) < 1e-6 and
                    abs(pos[1] / 4096.0 - float(r['cam_py'])) < 1e-6 and
                    abs(pos[2] / 4096.0 - float(r['cam_pz'])) < 1e-6 and
                    abs(look[0] / 4096.0 - float(r['cam_lx'])) < 1e-6 and
                    abs(look[1] / 4096.0 - float(r['cam_ly'])) < 1e-6 and
                    abs(look[2] / 4096.0 - float(r['cam_lz'])) < 1e-6 and
                    int(r['projDist']) == pj):
                nbad += 1
                if nbad <= 3:
                    print('%s f%d CAM MISMATCH: C (%s,%s,%s) proj %s vs py '
                          '(%.6f,%.6f,%.6f) proj %d'
                          % (name, f, r['cam_px'], r['cam_py'], r['cam_pz'],
                             r['projDist'], pos[0] / 4096.0, pos[1] / 4096.0,
                             pos[2] / 4096.0, pj))
            ci = [i for i, c in enumerate(D['chars'])
                  if c['nm'].strip('\x00') == r['actor']]
            if ci:
                cpos, crot = char_sample(tq, D, ci[0])
                if not (abs(cpos[0] / 4096.0 - float(r['ax'])) < 1e-6 and
                        abs(cpos[1] / 4096.0 - float(r['ay'])) < 1e-6 and
                        abs(cpos[2] / 4096.0 - float(r['az'])) < 1e-6):
                    nbad += 1
                    if nbad <= 6:
                        print('%s f%d ACTOR %s MISMATCH: C (%s,%s,%s) vs py '
                              '(%.6f,%.6f,%.6f)'
                              % (name, f, r['actor'], r['ax'], r['ay'],
                                 r['az'], cpos[0] / 4096.0, cpos[1] / 4096.0,
                                 cpos[2] / 4096.0))
                # rotation: the C dump writes Q3.12 as degrees (%.4f —
                # x*360/4096), so the comparison tolerance is the CSV's
                # own 4-decimal quantization (a wrong keyframe/pair would
                # differ by whole degrees, not 1e-4)
                for ax_i, col in ((0, 'arx_deg'), (1, 'ary_deg'),
                                  (2, 'arz_deg')):
                    if abs(crot[ax_i] * 360.0 / 4096.0 - float(r[col])) > 1e-4:
                        nbad += 1
                        if nbad <= 9:
                            print('%s f%d ACTOR %s ROT-%s MISMATCH: C %s vs '
                                  'py %.6f'
                                  % (name, f, r['actor'], col, r[col],
                                     crot[ax_i] * 360.0 / 4096.0))
            nchk += 1
        print('%s: %d rows checked, %d mismatches' % (name, nchk, nbad))
        fails += nbad
    if fails:
        print('DMS CROSS-CHECK FAIL (%d mismatches)' % fails)
        sys.exit(1)
    print('DMS CROSS-CHECK PASS')

main()
