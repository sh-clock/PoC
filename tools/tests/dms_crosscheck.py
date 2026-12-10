#!/usr/bin/env python3
"""dms_crosscheck.py — the W80/W92-e DMS-port gate (src/sh1_dms.c).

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

W92-e: the gate now covers ALL 44 rip .DMS files (the W80 original checked
OPEN/AMUSE1/PARK only), each in two passes:
  1. STRUCTURE — the on-disc invariants, independently of the C loader:
     the INLINE camera entry tag is "%CAM" (dms.h:36; sh1_dms.c's format
     gate), keyframeCount >= 1 (corpus min 1), every hold range has
     startFrameIdx <= endFrameIdx and keyframeIdx in [0, kfCount-1], every
     segment has frameCount >= 1 and startFrameIdx >= 0, and every array
     fits the file (the dms_fits bounds, computed independently);
  2. SAMPLING — the CSV row cross-check above, one row per
     (playback frame x actor), (totalFrames+1) frames.

usage: python3 -I dms_crosscheck.py [CSV_DIR] [ANIM_DIR]
       CSV_DIR  where the --cutscene-dump CSVs live (default /tmp/cutscene)
       ANIM_DIR the rip's ANIM folder (default /home/z/my-project/sh1_assets/ANIM)
PREREQ: one dump per rip .DMS (all 44), run from the PoC root:
       for F in $ANIM/*.DMS; do \
           ./fog_poc --glb glbs_anim/APU0002.glb \
               --cutscene "$F" \
               --cutscene-dump "$CSV/$(basename "$F" .DMS).csv" --no-anims; \
       done
exit:   0 all PASS, 1 any FAIL (the first mismatches are printed)

The corpus (all 44 files exercised): OPEN = the design doc's reference (1
segment, 73 cam kf, HERO 67 kf/2 holds — and the risk-#1 truncation claim
DISPROVEN: 0x40+73*16=0x4D0 +2*6+67*12 = exactly 2048 = the file size);
AMUSE1 = 7 segments + 41-hold HERO track + 5 actors; the camera projDist
stays 250..358 (never <= 0 — the W80 audit correction: the first draft's
"-825 ramp" claim was wrong; the <= 0 fov fallback is corrupt-file defense
only). PARK = 196 kf clean-fov (205..227). HIDDEN1 = the corpus minimums
(1 cam kf, 2 playback frames, 10 actors); LAST4 = the maximums (1010 cam kf,
1123 playback frames = 37.43 s, 37 segments). The full per-file table is
printed as the run's own report (file -> segments, frames, actors, camera
entry, rows checked).
"""
import struct, csv, sys, os, glob

CSV_DIR = sys.argv[1] if len(sys.argv) > 1 else '/tmp/cutscene'
ANIM = sys.argv[2] if len(sys.argv) > 2 else '/home/z/my-project/sh1_assets/ANIM'

def parse_dms_full(path):
    d = open(path, 'rb').read()
    if len(d) < 0x2C: raise ValueError('%s: %d B < the 44 B header' % (path, len(d)))
    camTag = d[0x1C + 4:0x1C + 8].decode('ascii', 'replace')
    if camTag != '%CAM':
        raise ValueError('%s: the inline camera entry tag is %r, expected '
                         '"%%CAM"' % (path, camTag))
    chr_n, seg_n = d[1], d[2]
    seg_off, = struct.unpack_from('<I', d, 8)
    ox, oy, oz = struct.unpack_from('<iii', d, 12)
    ce_off, = struct.unpack_from('<I', d, 24)
    if seg_off + 4 * seg_n > len(d):
        raise ValueError('%s: segments @0x%x overrun' % (path, seg_off))
    if ce_off + 16 * chr_n > len(d):
        raise ValueError('%s: character entries @0x%x overrun' % (path, ce_off))
    segs = [struct.unpack_from('<hh', d, seg_off + 4 * i) for i in range(seg_n)]
    def entry(off, kfsz):
        k, = struct.unpack_from('<h', d, off)
        hn = d[off + 2]
        nm = d[off + 4:off + 8].decode('ascii')
        ho, ko = struct.unpack_from('<II', d, off + 8)
        if ho + 6 * hn > len(d) or ko + kfsz * 2 * k > len(d):
            raise ValueError('%s: entry %s arrays overrun the file' % (path, nm))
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

def structure_check(D, name):
    """the on-disc invariants (sh1_dms.c's own gates, independently): the
    %CAM tag (checked at parse), kf >= 1, holds s <= t + kfIdx in range,
    segments positive, [0,kf-1] clamp domain sane."""
    errs = []
    allE = [D['cam']] + D['chars']
    for e in allE:
        who = '%s[%s]' % (name, e['nm'].strip('\x00') or '%CAM')
        if e['k'] < 1:
            errs.append('%s: keyframeCount %d < 1' % (who, e['k']))
        for (s, t, k) in e['holds']:
            if s > t:
                errs.append('%s: hold range %d..%d start > end' % (who, s, t))
            if not (0 <= k <= e['k'] - 1):
                errs.append('%s: hold kfIdx %d outside [0,%d]'
                            % (who, k, e['k'] - 1))
    for (s, c) in D['segs']:
        if c < 1:
            errs.append('%s: segment @%d frameCount %d < 1' % (name, s, c))
        if s < 0:
            errs.append('%s: segment startFrameIdx %d < 0' % (name, s))
    return errs

def find_csv(name):
    """the dump for NAME.DMS: CSV_DIR/<name>.csv (basename verbatim), or the
    legacy lowercase form (open.csv/amuse1.csv/park.csv) for W80 fixtures."""
    for cand in (name, name.lower()):
        p = os.path.join(CSV_DIR, '%s.csv' % cand)
        if os.path.isfile(p): return p
    return None

def main():
    dms_files = sorted(glob.glob(os.path.join(ANIM, '*.DMS')))
    if not dms_files:
        print('no .DMS files in %s' % ANIM); sys.exit(1)
    print('%-9s %5s %6s %5s %5s  %-7s %s' % (
        'FILE', 'segs', 'frames', 'camkf', 'actrs', 'rows', 'actors(kf/holds)'))
    fails = 0
    for path in dms_files:
        name = os.path.basename(path)[:-4]
        try:
            D = parse_dms_full(path)
        except ValueError as ex:
            print('%-9s STRUCTURE FAIL: %s' % (name, ex)); fails += 1; continue
        errs = structure_check(D, name)
        for e in errs: print('%-9s STRUCTURE FAIL: %s' % (name, e))
        if errs: fails += len(errs)
        total = max(s + c for s, c in D['segs']) if D['segs'] else 0
        acts = ' '.join('%s(%d/%d)' % (c['nm'].strip('\x00'), c['k'], len(c['holds']))
                        for c in D['chars'])
        csvp = find_csv(name)
        if not csvp:
            print('%-9s %5d %6d %5d %5d  %-7s %s  [NO CSV: %s.csv missing]'
                  % (name, len(D['segs']), total, D['cam']['k'], len(D['chars']),
                     '-', acts, name))
            print('%-9s SAMPLING FAIL: no dump CSV (see the PREREQ loop)' % name)
            fails += 1
            continue
        rows = list(csv.DictReader(
            (l for l in open(csvp) if not l.startswith('#'))))
        expectRows = (total + 1) * len(D['chars'])
        nchk = nbad = 0
        if len(rows) != expectRows:
            print('%-9s SAMPLING FAIL: %d CSV rows != (totalFrames+1)xactors '
                  '= %d' % (name, len(rows), expectRows))
            fails += 1
        # the dump writes one row per (frame x actor), actors in entry order;
        # walk the rows in blocks of charaCount (robust to shared names)
        names = [c['nm'].strip('\x00') for c in D['chars']]
        for bi in range(0, len(rows) - len(D['chars']) + 1, len(D['chars'])):
            block = rows[bi:bi + len(D['chars'])]
            f = int(block[0]['frame'])
            for a, r in enumerate(block):
                if int(r['frame']) != f:
                    print('%s f%d ROW FAIL: actor row frame %s != %d'
                          % (name, f, r['frame'], f)); nbad += 1; continue
                tq = f << 12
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
                if names and r['actor'] != names[a]:
                    print('%s f%d ACTOR ROW FAIL: %s != entry %d %s'
                          % (name, f, r['actor'], a, names[a])); nbad += 1; continue
                cpos, crot = char_sample(tq, D, a)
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
            nchk += len(block)
        print('%-9s %5d %6d %5d %5d  %-7d %s  [%s]'
              % (name, len(D['segs']), total, D['cam']['k'], len(D['chars']),
                 nchk, acts, 'OK' if nbad == 0 else 'FAIL'))
        fails += nbad
    print('DMS CROSS-CHECK %s (%d files, %d mismatch/structure failures)'
          % ('FAIL' if fails else 'PASS', len(dms_files), fails))
    if fails: sys.exit(1)

main()
