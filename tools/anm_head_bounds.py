#!/usr/bin/env python3
"""anm_head_bounds.py — the HB_BASE.ANM head-pan bounds (the provenance
of the R2_HEAD_YAW_MAX/R2_HEAD_PITCH_MAX clamps, src/sh1_playback_selfview.c).

Ground truth (the ripped Harry skeleton anim, input/HB_BASE.ANM):
  - ANM layout verbatim, s_AnmHeader/s_AnmBindPose (decomp
    include/bodyprog/formats/anm.h:5-28; the same parse as tools/
    ilm2gltf.py's AnmFile:789-860): keyframeDataSize = rotationBoneCount*9
    + translationBoneCount*3; per keyframe the FLAT translation channels
    come first (int8 xyz each), then the FLAT rotation channels (int8 3x3
    row-major) — the Anim_BonesUpdate walk (anim.c:94-97). Rotation
    entries are int8 << 5, Q12 with 4096 = 1.0 (anim.c:160-161).
  - head bone = HarryBone_Head 2 (harry.h:83); its bind-pose
    rotationDataIdx (1 in HB_BASE.ANM) picks the rotation channel — the
    head-LOCAL matrix, exactly what the keyframe stores.
  - kf 248..320 inclusive — the HarryAnim_LookAround loop row
    {Anim_PlayLoop, ..., 248, 320} (player_control.c:242; s_AnimInfo
    startKeyframeIdx/endKeyframeIdx, anim.h:39-40; the loop wraps
    [248, 321), Anim_PlayLoop).
  - angles = vwMatrixToAngleYXZ (vw_calc.c:239-262) in float atan2:
    yaw = ratan2(m[0][2], m[2][2]), pitch = ratan2(-m[1][2],
    sqrt(m[0][2]^2 + m[2][2]^2)), q3_12 grid with 4096 = 360deg. The
    +/-90deg special cases never fire here (the measured |pitch| max is
    7.7deg).

Output: the measured sweep + the q3_12 bounds the PoC ships — yaw
magnitude bound 82deg (the 81.81deg measured max rounded up to the whole
degree) -> trunc(q3_12(82)) = 932; the measured +/-7.7deg = 87.59 q3_12
-> the round-up 88 (the trunc value 87 is the raw grid extreme).

Run: python3 tools/anm_head_bounds.py [input/HB_BASE.ANM]

W155 log law: the measured-bounds REPORT on stdout IS this tool's data
product (the ilm2gltf emission-report exception) — no log-like lines
exist, so no logging is wired; zero behavior change.
"""

import math
import struct
import sys

KF0, KF1 = 248, 320    # HarryAnim_LookAround loop row (player_control.c:242)
HEAD_BONE = 2           # HarryBone_Head (harry.h:83)


def q3_12(deg):
    """the engine trunc law: (s32)(deg/360*4096)"""
    return int(deg * 4096.0 / 360.0)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "input/HB_BASE.ANM"
    data = open(path, "rb").read()
    # s_AnmHeader (anm.h:14-28)
    (data_offset, rot_bones, tra_bones, kf_data_size, bone_count, _pad,
     _flags, _file_size, kf_count, _scale_log2, _root_y) = \
        struct.unpack_from("<HBBHBBIIHBB", data, 0)
    assert kf_data_size == rot_bones * 9 + tra_bones * 3, "keyframeDataSize law"
    assert KF1 < kf_count, "kf range vs keyframeCount"
    # s_AnmBindPose[] (anm.h:5-11): parent/rotationDataIdx/translationDataIdx
    poses = [struct.unpack_from("<bbb", data, 0x14 + 6 * i) for i in range(bone_count)]
    head_rot = poses[HEAD_BONE][1]
    assert 0 <= head_rot < rot_bones, "head rotationDataIdx"

    yaw_lo = yaw_hi = pitch_lo = pitch_hi = None
    for kf in range(KF0, KF1 + 1):
        # the rotation channels start AFTER the flat translation channels
        # (anim.c:94-97)
        off = data_offset + kf_data_size * kf + tra_bones * 3 + head_rot * 9
        v = struct.unpack_from("<9b", data, off)
        m = [[v[i * 3 + j] << 5 for j in range(3)] for i in range(3)]
        # vwMatrixToAngleYXZ (vw_calc.c:239-262), float atan2, degrees
        r_xz = math.sqrt(m[0][2] * m[0][2] + m[2][2] * m[2][2])
        yaw = math.degrees(math.atan2(m[0][2], m[2][2]))
        pitch = math.degrees(math.atan2(-m[1][2], r_xz))
        assert abs(pitch) < 90.0, "the +/-90deg special cases never fire"
        yaw_lo = yaw if yaw_lo is None else min(yaw_lo, yaw)
        yaw_hi = yaw if yaw_hi is None else max(yaw_hi, yaw)
        pitch_lo = pitch if pitch_lo is None else min(pitch_lo, pitch)
        pitch_hi = pitch if pitch_hi is None else max(pitch_hi, pitch)

    yaw_mag = max(-yaw_lo, yaw_hi)
    pitch_mag = max(-pitch_lo, pitch_hi)
    print("%s HarryAnim_LookAround kf %d..%d, head-bone LOCAL matrices "
          "(int8<<5 Q12) -> vwMatrixToAngleYXZ:" % (path, KF0, KF1))
    print("  yaw   [%+.2fdeg, %+.2fdeg]  (q3_12 [%d, %d]; max |yaw| %.2fdeg)"
          % (yaw_lo, yaw_hi, q3_12(yaw_lo), q3_12(yaw_hi), yaw_mag))
    print("  pitch [%+.2fdeg, %+.2fdeg]  (q3_12 [%d, %d])"
          % (pitch_lo, pitch_hi, q3_12(pitch_lo), q3_12(pitch_hi)))
    # W194 (P3-5): the yaw range is ASYMMETRIC — the clamp is the measured
    # pair, not a +/- magnitude bound. Engine frame [-930, +214]; the PoC's
    # y-up input headYaw is the MIRRORED engine yaw (V45 K1-F1), so the
    # clamp there is [-214, +930] (R2_HEAD_YAW_MIN / R2_HEAD_YAW_MAX).
    print("  yaw clamp (engine frame): [%d, %d] q3_12 — the ASYMMETRIC "
          "measured pair; mirrored into the PoC y-up input frame: "
          "[%d, %d]  [R2_HEAD_YAW_MIN / R2_HEAD_YAW_MAX]"
          % (q3_12(yaw_lo), q3_12(yaw_hi),
             -q3_12(yaw_hi), -q3_12(yaw_lo)))
    print("  pitch bound: %.1fdeg = %.2f q3_12 -> round-up %d "
          "(trunc = %d, the raw grid extreme)  [R2_HEAD_PITCH_MAX]"
          % (pitch_mag, pitch_mag * 4096.0 / 360.0,
             math.ceil(pitch_mag * 4096.0 / 360.0), q3_12(pitch_mag)))


if __name__ == "__main__":
    main()
