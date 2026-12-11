#!/usr/bin/env python3
"""W93-D INDEPENDENT OPEN.DMS parser — written from scratch against
silent-hill-decomp include/bodyprog/formats/dms.h + src/bodyprog/chara/dms.c
(0x8008C9A0..0x8008D3D4), WITHOUT consulting src/sh1_dms.c or
tools/tests/dms_crosscheck.py. Every structure offset, fixed-point macro and
branch below is transcribed from the decomp source lines cited.

Structures (dms.h):
  s_DmsHeader          0x00 u8 isLoaded; 0x01 u8 characterEntryCount;
                       0x02 u8 segmentCount; 0x04 u32 unused_4;
                       0x08 s_DmsSegment* segments (REL);
                       0x0C VECTOR3 origin (Q23.8, 3x s32);
                       0x18 s_DmsEntry* characterEntries (REL);
                       0x1C s_DmsEntry cameraEntry (INLINE, 16 B)
  s_DmsSegment         s16 startFrameIdx; s16 frameCount
  s_DmsEntry           0x00 s16 keyframeCount; 0x02 u8 holdRangeCount;
                       0x04 char name[4]; 0x08 s_DmsHoldRange* (REL);
                       0x0C keyframes* (REL)
  s_DmsHoldRange       s16 startFrameIdx; s16 endFrameIdx; s16 keyframeIdx
  s_DmsKeyframeCamera  3xs16 positionTarget; 3xs16 lookAtTarget;
                       s16 unusedAngle; s16 projectionDistance   (16 B)
  s_DmsKeyframeCharacter 3xs16 position (Q7.8); 3xs16 rotation (Q3.12) (12 B)

Sampling (dms.c):
  Dms_SegmentStateGet (dms.c:256-283):
      frameIdx = time >> 12
      for each segment: if frameIdx == start+count-1:
          count > 1 -> Ending else SingleFrame
      none -> Interpolating
  Dms_KeyframeIdxGet (dms.c:285-318):
      kf = frameIdx
      for hold in holds:            # ascending, in-order
          if frameIdx < hold.start: break
          if frameIdx <= hold.end: kf = hold.keyframe; break
          kf -= hold.end - hold.start
      clamp kf to [0, keyframeCount-1]
  Dms_KeyframeInterpGet (dms.c:220-254):
      Interpolating: prev = time>>12; next = prev+1; alpha = time & 0xFFF
      SingleFrame:   prev = time>>12; next = prev;    alpha = 0
      Ending:        prev = (time>>12)-1; next = prev+1; alpha = (time&0xFFF)+4096
      prevKf = KeyframeIdxGet(prev); nextKf = KeyframeIdxGet(next)
  Dms_CharacterKeyframeInterpolate (dms.c:125-138):
      pos = prev + MULT_PRECISE(next-prev, alpha)      (stored into s16)
      rot = AngleLerp(prev, next, alpha)
  Dms_CameraKeyframeLerp (dms.c:199-218): same for posT/lookT/unusedAngle,
      projDist = prev + MULT_PRECISE(next-prev, alpha) (s16)
  Dms_AngleLerp (dms.c:320-323):
      NORM_S(MULT_PRECISE(NORM_S(to-from), alpha) + from)
      Q12_ANGLE_NORM_S(a) = ((a<<20)>>20) on s32 = sext12(a & 0xFFF)
  Dms_CharacterTransformGetByIdx (dms.c:95-123):
      pos.vx = Q8_TO_Q12(kf.position.vx + origin.vx)  i.e. (rawQ8sum) << 4
  Q12_MULT_PRECISE(a,b) = (s32)(((s64)a*(s64)b) >> 12)
"""
import struct, sys

S16 = lambda v: ((v + 0x8000) & 0xFFFF) - 0x8000   # store through an s16 field

def MULT_PRECISE(a, b):
    # (s64) product, arithmetic >>12, fits s32 for all real data (no wrap)
    return (a * b) >> 12

def NORM_S(a):
    a &= 0xFFF
    return a - 0x1000 if a & 0x800 else a

def ANGLE_LERP(f, t, alpha):
    return NORM_S(MULT_PRECISE(NORM_S(t - f), alpha) + f)

class Dms:
    def __init__(self, path):
        d = open(path, 'rb').read()
        self.size = len(d)
        assert d[0x20:0x24] == b'%CAM', 'camera entry tag'   # 0x1C+4 name[4]
        self.chara_n = d[1]
        self.seg_n   = d[2]
        seg_off, = struct.unpack_from('<I', d, 0x08)
        self.origin = struct.unpack_from('<iii', d, 0x0C)    # Q23.8 raw
        ce_off,  = struct.unpack_from('<I', d, 0x18)
        self.segs = [struct.unpack_from('<hh', d, seg_off + 4*i)
                     for i in range(self.seg_n)]
        self.cam = self._entry(d, 0x1C, 16)
        self.charas = [self._entry(d, ce_off + 16*i, 12)
                       for i in range(self.chara_n)]

    def _entry(self, d, off, kfb):
        kf_n, = struct.unpack_from('<h', d, off)
        hold_n = d[off+2]
        name = d[off+4:off+8].decode('ascii')
        hold_off, kf_off = struct.unpack_from('<II', d, off+8)
        holds = [struct.unpack_from('<hhh', d, hold_off + 6*i)
                 for i in range(hold_n)]
        nfield = 8 if kfb == 16 else 6
        kfs = [struct.unpack_from('<%dh' % nfield, d, kf_off + kfb*i)
               for i in range(kf_n)]
        return dict(name=name, k=kf_n, holds=holds, kfs=kfs)

    # dms.c:285-318
    def kf_idx(self, frame, e):
        kf = frame
        for (s, t, k) in e['holds']:
            if frame < s: break
            if frame <= t:
                kf = k
                break
            kf -= t - s
        if kf < 0: kf = 0
        if kf > e['k'] - 1: kf = e['k'] - 1
        return kf

    # dms.c:256-283
    def seg_state(self, time):
        fi = time >> 12
        for (s, c) in self.segs:
            if fi == s + c - 1:
                return 'END' if c > 1 else 'SINGLE'
        return 'INTERP'

    # dms.c:220-254
    def interp(self, time, e):
        st = self.seg_state(time)
        if st == 'INTERP':
            prev = time >> 12; nxt = prev + 1; alpha = time & 0xFFF
        elif st == 'SINGLE':
            prev = time >> 12; nxt = prev; alpha = 0
        else:
            prev = (time >> 12) - 1; nxt = prev + 1; alpha = (time & 0xFFF) + 4096
        return self.kf_idx(prev, e), self.kf_idx(nxt, e), alpha

    # dms.c:145-182
    def camera(self, time):
        e = self.cam
        p, n, a = self.interp(time, e)
        k0, k1 = e['kfs'][p], e['kfs'][n]
        pos  = [S16(k0[i] + MULT_PRECISE(k1[i] - k0[i], a)) for i in range(3)]
        look = [S16(k0[3+i] + MULT_PRECISE(k1[3+i] - k0[3+i], a)) for i in range(3)]
        proj = S16(k0[7] + MULT_PRECISE(k1[7] - k0[7], a))
        o = self.origin
        pos  = [(pos[i] + o[i]) << 4 for i in range(3)]
        look = [(look[i] + o[i]) << 4 for i in range(3)]
        return pos, look, proj

    # dms.c:95-138
    def chara(self, idx, time):
        e = self.charas[idx]
        p, n, a = self.interp(time, e)
        k0, k1 = e['kfs'][p], e['kfs'][n]
        pos = [S16(k0[i] + MULT_PRECISE(k1[i] - k0[i], a)) for i in range(3)]
        rot = [ANGLE_LERP(k0[3+i], k1[3+i], a) for i in range(3)]
        o = self.origin
        pos = [(pos[i] + o[i]) << 4 for i in range(3)]
        return pos, rot

def main():
    dms_path = sys.argv[1]
    csv_path = sys.argv[2]
    D = Dms(dms_path)
    total = max(s + c for (s, c) in D.segs)
    rows = [l.rstrip('\n') for l in open(csv_path) if not l.startswith('#')]
    hdr = rows[0].split(',')
    rows = rows[1:]
    nchk = nbad = 0
    for r in rows:
        f = {k: v for k, v in zip(hdr, r.split(','))}
        fr = int(f['frame'])
        assert fr <= total
        t = fr << 12
        pos, look, proj = D.camera(t)
        ox, oy, oz = D.origin
        # camera row: Q19.12 raw -> meters (the CSV prints Q12/4096)
        bad = []
        for i, col in enumerate(('cam_px', 'cam_py', 'cam_pz')):
            if abs(pos[i] / 4096.0 - float(f[col])) >= 1e-6: bad.append(col)
        for i, col in enumerate(('cam_lx', 'cam_ly', 'cam_lz')):
            if abs(look[i] / 4096.0 - float(f[col])) >= 1e-6: bad.append(col)
        if int(f['projDist']) != proj: bad.append('projDist')
        ci = next((i for i, c in enumerate(D.charas)
                   if c['name'] == f['actor']), None)
        if ci is None:
            bad.append('actor-name')
        else:
            cpos, crot = D.chara(ci, t)
            for i, col in enumerate(('ax', 'ay', 'az')):
                if abs(cpos[i] / 4096.0 - float(f[col])) >= 1e-6: bad.append(col)
            for i, col in enumerate(('arx_deg', 'ary_deg', 'arz_deg')):
                if abs(crot[i] * 360.0 / 4096.0 - float(f[col])) > 1e-4:
                    bad.append(col)
        nchk += 1
        if bad:
            nbad += 1
            if nbad <= 5:
                print('f%d MISMATCH %s' % (fr, bad))
    print('independent parse: %d rows, %d mismatches (totalFrames=%d)'
          % (nchk, nbad, total))
    sys.exit(1 if nbad else 0)

if __name__ == '__main__':
    main()
