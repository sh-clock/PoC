#!/usr/bin/env python3
"""camera_pertick_gate.py — W130: the PER-TICK vcExecCamera gate.

THE MANDATE (the owner's per-tick law): the game runs vcExecCamera EVERY
TICK — the 30 Hz dump tick of the engine's own MainLoop — with the
spring/lag smoothing (the vcWork velocity state in vc_main.c). This gate
drives the PoC's engine port (src/sh1_vcam.c) through N steps of a
SCRIPTED WALK in a room with a spring/lag (VC_MV_CHASE) road and asserts
the eye/watch/target trajectories match a decomp-integrated reference
computed IN THIS FILE from the same law — transcribed from the decomp
source (not from the PoC port), in the engine's exact fixed point.

THE DECOMP CADENCE (cited verbatim):
  MainLoop (game_main.c:127-312) — one iteration per game tick;
      g_IntervalVBlanks = 2 in-game (game_sys_states.c:90), so the loop
      spins at the 30 Hz dump tick and vCount = 526 hblanks
      (H_BLANKS_PER_SECOND 15780 / TICKS_PER_SECOND 60 = 263 per VBlank
      x 2), capped at H_BLANKS_PER_FRAME_MIN 1052 (game_main.c:130-136);
      g_DeltaTime = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE 1063)
      (game_main.c:292) = (526*1063)>>12 = 136 = Q12(0.033203125 s).
  MainLoop -> GameState_InGame_Update (game_sys_states.c:71) ->
      vcMoveAndSetCamera (game_sys_states.c:151, the DebugCameraMode_
      Collide case) -> vcExecCamera (vc_util.c:149) -> the whole
      vc_main.c pipeline — ONCE PER TICK, in this order
      (vcExecCamera, vc_main.c:292-363):
        vcPreSetDataInVC_WORK        :800   (the near-road array build :833)
        vcSetCurNearRoadInVC_WORK    :317   (the pick + hysteresis)
        vcRetCurCamMvType            :320
        vcRetFarWatchRate            :322
        vcRetSelfViewEffectRate      :323
        vcSetFlagsByCamMvType        :327
        vcGetUseWatchAndCamMvParam   :335
        vcAutoRenewalCamTgtPos       :339   (the target integrator)
        vcRenewalCamData             :342   (THE SPRING)
        vcAutoRenewalWatchTgtPosAndAngZ :346  (+ the LIM_UP clamp :348-352)
        vcRenewalCamMatAng           :355   (angles — not in the trace)
        vcSetDataToVwSystem          :357
        the warp-flag clear           :360
      The lag is the velocity STATE (cam_velo / cam_tgt_velo /
      ofs_cam_ang_spd) carried across ticks in vcWork — there is no
      explicit queue; the "lag" is the spring's finite response
      (cam_mv_prm_user {accel_xz 10, accel_y 3, max_spd_xz 6, max_spd_y 2},
      vc_main.c:47-52, applied in vcRenewalCamData + vw_calc.c's
      vwRenewalXZVelocityToTargetPos / vwRetNewVelocityToTargetVal).
THE PoC CADENCE: identical — vcam_tick/vcam_tick_pose call vcExecCamera's
port once per whole 1/30 tick on both the deterministic shot path
(sh1_main.c: the fast-forward loop) and the live window (live_advance's
whole-tick lockstep), arming the same g_DeltaTime law per tick
(vcam_set_step_dt, sh1_vcam.c: W103-C). This gate PROVES it: the trace
(--vcam-trace, the engine's own --vcam surface) must carry exactly one
line per tick, dt=136 on every line, and the eye/watch/target q19.12
values must match the reference integrated below at the Q12 LATTICE
(exact integer equality — the reference runs the same truncating
fixed-point arithmetic the engine does, incl. the g_SineTable lookups
and the 4096-circle ratan2).

usage: python3 tools/tests/camera_pertick_gate.py [--bin PATH] [--glb PATH]
       [--glb-dir DIR] [--ticks N] [--walk M/S]
       (default bin: ./fog_poc; the GLB: the first room of --glb-dir with
        a Z-corridor VC_MV_CHASE road; --glb-dir tries glbs_v33/, glbs/,
        /home/z/my-project/repos/work-audit/glbs_all, /tmp/w130glbs)
exit:  0 all PASS, 1 any FAIL
"""
import argparse
import json
import math
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# =====================================================================
# A. THE ENGINE'S FIXED POINT — the exact truncating semantics
#    (include/bodyprog/math/fixed_point.h, arithmetic.h, math.h; the
#     PoC's own W87-E2 doctrine keeps the same bit patterns)
# =====================================================================

def wrap32(x):
    """(int32_t) of a Python int — the C wrap."""
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x

def q12mul(a, b):
    """Q12_MULT (fixed_point.h:177): ((a)*(b)) >> 12 — the 32-bit product
    (the compiler emits mult/mflo — the high word is dropped), then the
    arithmetic shift."""
    return wrap32(a * b) >> 12

def mulf(a, b, sh=12):
    """Math_MulFixed / Q12_MULT_PRECISE (fixed_point.h:196): the 64-bit
    product shifted arithmetically."""
    return (a * b) >> sh

def cdiv(a, b):
    """C integer division: truncation toward zero."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q

def ang_norm_s(a):
    """Q12_ANGLE_NORM_S (fixed_point.h:489): ((angle) << 20) >> 20 — the
    signed 12-bit wrap (the wrap bit pattern of the C shift)."""
    return wrap32(a << 20) >> 20

def wrap16(a):
    return wrap32(a) & 0xFFFF if False else (a & 0xFFFF) - (0x10000 if (a & 0x8000) else 0)

# ---- the sine table: the engine's own g_SineTable ------------------
# Math_Sin/Cos (libkmath.s:19-57) = the raw g_SineTable lookups; the PoC
# ships the verbatim table (src/sh_sine_table.h, extracted from
# silent-hill-decomp libkmath.s). Parse it so the reference uses the
# SAME table the engine binary uses.
def load_sine_table():
    vals = []
    path = os.path.join(ROOT, 'src', 'sh_sine_table.h')
    txt = open(path).read()
    m = re.search(r'kSineTable\[5120\]\s*=\s*\{(.*?)\};', txt, re.S)
    for tok in re.findall(r'-?\d+', m.group(1)):
        vals.append(int(tok))
    assert len(vals) == 5120, f'sine table: {len(vals)} entries'
    return vals
SINE = None

def vsin(a):
    """Math_Sin(angle) = kSineTable[angle & 0xFFF] — s16 Q3.12."""
    return SINE[wrap32(a) & 0xFFF]

def vcos(a):
    """Math_Cos(angle) = kSineTable[(angle & 0xFFF) + 0x400]."""
    return SINE[(wrap32(a) & 0xFFF) + 0x400]

def ratan2(y, x):
    """ratan2 (libgte) — the PoC's documented policy (sh1_vcam.c:169-174):
    atan2 in double truncated onto the 4096 circle, returned SIGNED."""
    if x == 0 and y == 0:
        return 0
    a = math.atan2(float(y), float(x))
    r = int(a / (math.pi * 2.0) * 4096.0)     # (int32_t) cast: trunc
    return ang_norm_s(r)

def sqrt0(a):
    """SquareRoot0 (libgte): floor(sqrt(a)) on the u32 argument."""
    return math.isqrt(a)

def mag_shift_get(mag):
    """Math_MagnitudeShiftGet (player_control.c:9390)."""
    if mag < 4 * 4096:
        return 0
    if mag > (64 * 4096 - 1):
        if mag > (1024 * 4096 - 1):
            return 12
        return 8
    return 4

def len3(x, y, z):
    """vwRet3DLength (vc_main.c:2944-2955) — the overflow-safe magnitude."""
    mag = max(abs(x), abs(y), abs(z))
    sh = mag_shift_get(mag)
    x >>= sh; y >>= sh; z >>= sh
    return sqrt0(x * x + y * y + z * z) << sh

# float32 emulation (the C float ops of the walk / v3 glue)
def f32(x):
    return struct.unpack('f', struct.pack('f', float(x)))[0]

def q12f(f):
    """Q12(f) = TO_FIXED — (s32)(f * 4096.0) with the float32 multiply."""
    return int(f32(f32(f) * 4096.0))

def q4_to_q12(x):
    """Q4_TO_Q12 = the raw << 8 (the signed-field wrap pattern)."""
    return wrap32(x << 8)

# =====================================================================
# B. THE ZONE TABLE — the GLB's SH1X.cameras.zones -> the engine grid
#    (sh1_vcam.c vcam_zone_from_json: q11.4 = lrintf(m*16), the height
#     band q27_4:8 = the low byte, the flags/enum tokens)
# =====================================================================

MV = {'VC_MV_CHASE': 0, 'VC_MV_SETTLE': 1, 'VC_MV_FIX_ANG': 2,
      'VC_MV_SELF_VIEW': 3, 'VC_MV_THROUGH_DOOR': 4}
AREA = {'VC_AREA_TINY': 0, 'VC_AREA_SMALL': 1, 'VC_AREA_WIDE': 2,
        'VC_AREA_OUTDOOR': 3}
RD_TYPE = {'VC_RD_TYPE_EVENT': 2, 'VC_RD_TYPE_EFFECT': 1,
           'VC_RD_TYPE_ROAD_PRIO_LOW': 3, 'VC_RD_TYPE_ROAD_PRIO_HIGH': 4,
           'VC_RD_TYPE_SV_ONLY': 5, 'VC_RD_TYPE_ROAD': 0}
FLAG_BITS = {'VC_RD_END_DATA_F': 1, 'VC_RD_WARP_IN_F': 2, 'VC_RD_WARP_OUT_F': 4,
             'VC_RD_NO_FRONT_FLIP_F': 8, 'VC_RD_LIM_UP_FAR_VIEW_F': 16,
             'VC_RD_USE_NO_ENEMY_F': 32, 'VC_RD_USE_NEAR_ENEMY_F': 64,
             'VC_RD_MARGE_ROAD_F': 128}

class Road:
    __slots__ = ('sw', 'rd', 'flags', 'area', 'rd_type', 'mv_y', 'mv',
                 'max_hy', 'min_hy', 'ofs_watch', 'flare', 'fix_x', 'fix_y',
                 'end')
    def __init__(self, z):
        # lrintf(v*16.0f): the values are the Q4 grid (x/16) — exact
        def q4(v):
            n = int(round(v * 16.0))     # round-half-even, like lrintf
            return ((n + 0x8000) & 0xFFFF) - 0x8000   # the int16 store
        def q4b(v):                      # the int8 (q27_4:8) fields
            n = int(round(v * 16.0))
            return ((n + 0x80) & 0xFF) - 0x80
        self.sw = [q4(z['sw'][0]), q4(z['sw'][1]), q4(z['sw'][2]), q4(z['sw'][3])]
        self.rd = [q4(z['rd'][0]), q4(z['rd'][1]), q4(z['rd'][2]), q4(z['rd'][3])]
        self.flags = 0
        for tok in (z.get('flags') or 'VC_RD_NOFLAG').split('|'):
            tok = tok.strip()
            self.flags |= FLAG_BITS.get(tok, 0)
        if z.get('end'):
            self.flags |= 1
        self.area = AREA.get(z['area'], 3)
        self.rd_type = RD_TYPE.get(z['rd_type'], 0)
        self.mv_y = MV.get(z['mv_y_type'], 0)
        self.mv = MV.get(z['cam_mv_type'], 0)
        self.max_hy = q4b(z['lim_rd_max_hy'])
        self.min_hy = q4b(z['lim_rd_min_hy'])
        self.ofs_watch = q4b(z['ofs_watch_hy'])
        self.flare = 0
        self.fix_x = int(round((z.get('fix_ang_x', 0.0) / 360.0) * 256.0))
        self.fix_y = int(round((z.get('fix_ang_y', 0.0) / 360.0) * 256.0))
        self.end = bool(z.get('end'))

# the null road (screen/data.c:18-40) + vcNullNearRoad (vc_main.c:19-28)
def null_road():
    r = Road.__new__(Road)
    r.sw = [-7680, 7680, -7680, 7680]      # Q8(-30)/Q8(30) in the q11_4 fields
    r.rd = [-7680, 7680, -7680, 7680]
    r.flags = 0
    r.area = 2                               # VC_AREA_WIDE
    r.rd_type = 0
    r.mv_y = 3                               # VC_MV_SELF_VIEW
    r.mv = 0                                 # VC_MV_CHASE
    r.max_hy = 6 * 16
    r.min_hy = -6 * 16
    r.ofs_watch = 8                          # Q4(0.5)
    r.flare = 1
    r.fix_x = 0
    r.fix_y = 0
    r.end = False
    return r
NULL_ROAD = None

class NearRoad:
    __slots__ = ('road_p', 'rd_dir_type', 'use_priority', 'chara2road_sum_dist',
                 'vec_x', 'vec_z', 'rd', 'sw')
    def __init__(self):
        self.road_p = None
        self.rd_dir_type = 0
        self.use_priority = 0
        self.chara2road_sum_dist = 0
        self.vec_x = 0
        self.vec_z = 0
        self.rd = None
        self.sw = None

# =====================================================================
# C. THE DECOMP-INTegrated REFERENCE — every function cited
# =====================================================================

# vcGetXZSumDistFromLimArea (vc_main.c:2957-3037, 0x80085C80)
def get_xz_sum_dist_from_lim_area(out_x, out_z, chk_x, chk_z,
                                  lim_min_x, lim_max_x, lim_min_z, lim_max_z,
                                  can_ret_minus):
    if lim_max_x < chk_x:
        cntr_x = lim_max_x - chk_x
        out_x[0] = cntr_x
        x_dist = -cntr_x
    elif chk_x < lim_min_x:
        x_dist = lim_min_x - chk_x
        out_x[0] = x_dist
    else:
        out_x[0] = 0
        if chk_x >= ((lim_max_x + lim_min_x) >> 1):
            x_dist = chk_x - lim_max_x
        else:
            x_dist = lim_min_x - chk_x
    if lim_max_z < chk_z:
        cntr_z = lim_max_z - chk_z
        out_z[0] = cntr_z
        z_dist = -cntr_z
    elif chk_z < lim_min_z:
        z_dist = lim_min_z - chk_z
        out_z[0] = z_dist
    else:
        out_z[0] = 0
        if chk_z >= ((lim_max_z + lim_min_z) >> 1):
            z_dist = chk_z - lim_max_z
        else:
            z_dist = lim_min_z - chk_z
    if x_dist >= 0:
        ret = x_dist
        if z_dist >= 0:
            ret += z_dist
    else:
        ret = z_dist
        if ret < 0 and ret < x_dist:
            ret = x_dist
    if (not can_ret_minus) and ret < 0:
        ret = 0
    return ret

# vwOresenHokan (vw_calc.c:878-919, 0x8004A7C8)
def oresen_hokan(y_ary, y_suu, input_x, min_x, max_x):
    if input_x >= max_x:
        return y_ary[y_suu - 1]
    if input_x < min_x:
        return y_ary[0]
    kukan_w = cdiv(max_x - min_x, y_suu - 1)
    amari = (input_x - min_x) % kukan_w        # C % : trunc (same sign)
    kukan_no = cdiv(input_x - min_x, kukan_w)
    if kukan_no >= (y_suu - 1):
        return y_ary[y_suu - 1]
    if kukan_no < 0:
        return y_ary[0]
    return cdiv(y_ary[kukan_no] * (kukan_w - amari) + y_ary[kukan_no + 1] * amari,
                kukan_w)

EXCL_R_ARY = [16384, 16384, 15155, 12288, 11059, 9420, 7782, 6144, 5324]
# vc_main.c:55-65 — Q12(4.0), Q12(4.0), Q12(3.7), Q12(3.2), Q12(2.7),
#                    Q12(2.3), Q12(1.9), Q12(1.5), Q12(1.3)

# vcRetRoadUsePriority (vc_main.c:1048-1064, 0x8008227C)
def road_use_priority(rd_type):
    if rd_type == 2:  return 2      # EVENT
    if rd_type == 1:  return 1       # EFFECT
    return 0                          # ROAD

# vcSetNearRoadAryByCharaPos (vc_main.c:965-1046, 0x80081FBC)
def set_near_road_ary(chara_x, chara_z, roads, half_w, near_enemy_f,
                      near_road_ary, max_roads):
    near_road_ary.clear()
    diff_x = chara_x - half_w
    sum_x = chara_x + half_w
    diff_z = chara_z - half_w
    sum_z = chara_z + half_w
    for road in roads:
        if road.flags & 1:            # VC_RD_END_DATA_F: the table end
            break
        if near_enemy_f:
            flag = road.flags & 32     # VC_RD_USE_NO_ENEMY_F
        else:
            flag = road.flags & 64      # VC_RD_USE_NEAR_ENEMY_F
        if flag:
            continue
        rd_min_hx = q4_to_q12(road.rd[0]); rd_max_hx = q4_to_q12(road.rd[1])
        rd_min_hz = q4_to_q12(road.rd[2]); rd_max_hz = q4_to_q12(road.rd[3])
        sw_min_hx = q4_to_q12(road.sw[0]); sw_max_hx = q4_to_q12(road.sw[1])
        sw_min_hz = q4_to_q12(road.sw[2]); sw_max_hz = q4_to_q12(road.sw[3])
        if ((sum_x >= sw_min_hx and sw_max_hx >= diff_x and
             sum_z >= sw_min_hz and sw_max_hz >= diff_z) or
            (sum_x >= rd_min_hx and rd_max_hx >= diff_x and
             sum_z >= rd_min_hz and rd_max_hz >= diff_z)):
            if len(near_road_ary) >= max_roads:   # CAMERA_PATH_COLL_COUNT_MAX 10
                continue
            p = NearRoad()
            p.road_p = road
            out_x, out_z = [0], [0]
            p.chara2road_sum_dist = get_xz_sum_dist_from_lim_area(
                out_x, out_z, chara_x, chara_z,
                sw_min_hx, sw_max_hx, sw_min_hz, sw_max_hz,
                bool(road.flags & 128))          # VC_RD_MARGE_ROAD_F
            p.vec_x, p.vec_z = out_x[0], out_z[0]
            p.rd_dir_type = 1 if (rd_max_hz - rd_min_hz) < (rd_max_hx - rd_min_hx) else 0
            p.use_priority = road_use_priority(road.rd_type)
            # the Q12->Q4 re-stores (the engine's int16 fields)
            def s16(x):
                return ((x >> 8) + 0x8000 & 0xFFFF) - 0x8000
            p.rd = [s16(rd_min_hx), s16(rd_max_hx), s16(rd_min_hz), s16(rd_max_hz)]
            p.sw = [s16(sw_min_hx), s16(sw_max_hx), s16(sw_min_hz), s16(sw_max_hz)]
            near_road_ary.append(p)
    return near_road_ary

# vcGetNearestNEAR_ROAD_DATA (vc_main.c:1314-1372, 0x80082908)
def get_nearest_near_road_data(near_road_ary, chk_type, rd_type,
                               px, pz, chk_only_marge):
    min_sum = 0x7FFFFFFF
    nearest = None
    for n in near_road_ary:
        if n.road_p.rd_type == rd_type and (not chk_only_marge or
                                            (n.road_p.flags & 128)):
            if chk_type == 0:          # VC_CHK_NEAREST_ROAD_TYPE
                mn, mx, mz, mzz = (q4_to_q12(n.rd[0]), q4_to_q12(n.rd[1]),
                                   q4_to_q12(n.rd[2]), q4_to_q12(n.rd[3]))
            else:                       # VC_CHK_NEAREST_SWITCH_TYPE
                mn, mx, mz, mzz = (q4_to_q12(n.sw[0]), q4_to_q12(n.sw[1]),
                                   q4_to_q12(n.sw[2]), q4_to_q12(n.sw[3]))
            dummy = [0], [0]
            dist = get_xz_sum_dist_from_lim_area(dummy[0], dummy[1], px, pz,
                                                 mn, mx, mz, mzz,
                                                 bool(n.road_p.flags & 128))
            if min_sum >= dist:
                min_sum = dist
                nearest = n
    return nearest, min_sum

# vcGetBestNewCurNearRoad (vc_main.c:1187-1312, 0x800826AC) — the
# HISTORY-FREE pick: the arbitration keys ONLY on the character position
# (VC_CHK_NEAREST_SWITCH_TYPE at &w_p->chara_pos, :1080); the old road
# enters only through the hysteresis below
def get_best_new_cur_near_road(near_road_ary, px, pz):
    new_cur = None
    new_cur_dist = 0x7FFFFFFF
    evnt, evnt_d = get_nearest_near_road_data(near_road_ary, 1, 2, px, pz, False)
    eff, eff_d = get_nearest_near_road_data(near_road_ary, 1, 1, px, pz, False)
    road, road_d = get_nearest_near_road_data(near_road_ary, 1, 0, px, pz, False)
    new_cur_priority = 0

    def renew(cand, cand_dist):
        f = 0
        if cand is not None:
            if new_cur_priority < cand.use_priority:
                if cand_dist <= 0 or cand_dist < new_cur_dist:
                    f = 1
            elif cand.use_priority >= new_cur_priority:
                if cand_dist < new_cur_dist:
                    f = 1
            elif new_cur_dist > 0 and cand_dist < new_cur_dist:
                f = 1
        return f

    # the decomp's three copies in its EVENT -> ROAD -> EFFECT order (:1211-1299)
    f = renew(evnt, evnt_d)
    if f:
        new_cur, new_cur_dist = evnt, evnt_d
        if new_cur is not None:
            new_cur_priority = new_cur.use_priority
    f = renew(road, road_d)
    if f:
        new_cur, new_cur_dist = road, road_d
        if new_cur is not None:
            new_cur_priority = new_cur.use_priority
    f = renew(eff, eff_d)
    if f:
        new_cur, new_cur_dist = eff, eff_d

    if new_cur is None:
        new_cur = NULL_NEAR
        new_cur_dist = get_xz_sum_dist_from_lim_area(
            [0], [0], px, pz,
            q4_to_q12(NULL_NEAR.rd[0]), q4_to_q12(NULL_NEAR.rd[1]),
            q4_to_q12(NULL_NEAR.rd[2]), q4_to_q12(NULL_NEAR.rd[3]),
            bool(NULL_NEAR.road_p.flags & 128))
    return new_cur, new_cur_dist

# vcAdvantageDistOfOldCurRoad (vc_main.c:1374-1386, 0x80082AD0)
def advantage_dist_of_old_cur(old):
    if old.road_p.rd_type == 2:       # EVENT
        return 614                    # Q12(0.15)
    return 1433                        # Q12(0.35)

# vcSetCurNearRoadInVC_WORK (vc_main.c:1066-1185, 0x800822B8)
def set_cur_near_road(state, near_road_ary):
    px, pz = state['chara_x'], state['chara_z']
    new_cur, new_cur_dist = get_best_new_cur_near_road(near_road_ary, px, pz)
    old_cur = None
    for n in near_road_ary:
        if n.road_p is state['cur_road'].road_p:
            old_cur = n
    ret_warp = 0
    if old_cur is None:
        if new_cur.road_p.flags & 2:          # VC_RD_WARP_IN_F
            ret_warp = 1
        if state['cur_road'].road_p.flags & 4: # VC_RD_WARP_OUT_F
            ret_warp = 1
        state['cur_road'] = new_cur
        return ret_warp
    adv = advantage_dist_of_old_cur(old_cur)
    if (new_cur.use_priority < old_cur.use_priority and
            old_cur.chara2road_sum_dist < (adv * 2)):
        state['cur_road'] = old_cur
    else:
        if (old_cur.use_priority < new_cur.use_priority and
                new_cur.chara2road_sum_dist <= 0):
            if new_cur.road_p.flags & 2:
                ret_warp = 1
            if state['cur_road'].road_p.flags & 4:
                ret_warp = 1
            state['cur_road'] = new_cur
            return ret_warp
        old_sum = old_cur.chara2road_sum_dist
        # the road-axis angle (VC_RD_DIR_Z=0 / VC_RD_DIR_X=90)
        old_rd_ang_y = 1024 if old_cur.rd_dir_type == 1 else 0
        ofs = ang_norm_s(state['chara_mv_ang_y'] - old_rd_ang_y)
        if ofs < 0:
            ofs += 2048
        if ofs > 1024:
            ofs = 2048 - ofs
        proj = old_sum - adv
        if new_cur_dist >= proj:
            state['cur_road'] = old_cur
        elif old_sum < 0 and ofs < 227:      # Q12_ANGLE(20) = 227
            state['cur_road'] = old_cur
        else:
            if new_cur.road_p.flags & 2:
                ret_warp = 1
            if state['cur_road'].road_p.flags & 4:
                ret_warp = 1
            state['cur_road'] = new_cur
    return ret_warp

# vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST (vc_main.c:2225-2255) —
# MIN_IN_ROAD_DIST = Q12(1.0) (vc_main.c:13)
def adjust_xz_in_lim_area(x, z, lim):
    min_x = q4_to_q12(lim[0]) + 4096
    max_x = q4_to_q12(lim[1]) - 4096
    min_z = q4_to_q12(lim[2]) + 4096
    max_z = q4_to_q12(lim[3]) - 4096
    if max_x < min_x:
        min_x = (min_x + max_x) >> 1
        max_x = min_x
    if max_z < min_z:
        min_z = (min_z + max_z) >> 1
        max_z = min_z
    x = min(max(x, min_x), max_x)
    z = min(max(z, min_z), max_z)
    return x, z

# vcMakeIdealCamPosUseVC_ROAD_DATA (vc_main.c:2098-2223, 0x80083F34)
def make_ideal_cam_pos_use_road(state, area):
    ANGLE_DELTA_RANGE = 136            # Q12_ANGLE(12) = 4096*12/360
    chara_eye_ang_y = state['chara_eye_ang_y']
    base_angle = chara_eye_ang_y + 2048        # + Q12_ANGLE(180)
    delta = ang_norm_s(state['cam_chara2ideal_ang_y'] - base_angle)
    if abs(state['chara_ang_spd_y']) > 227:    # > Q12_ANGLE(20)
        delta = min(max(delta, -ANGLE_DELTA_RANGE), ANGLE_DELTA_RANGE)
    elif delta >= 0:
        delta = ANGLE_DELTA_RANGE
    else:
        delta = -ANGLE_DELTA_RANGE
    state['cam_chara2ideal_ang_y'] = wrap16(ang_norm_s(delta + base_angle))

    if area == 0:      default_dist = 7372     # Q12(1.8)  TINY
    elif area == 1:    default_dist = 8192      # Q12(2.0)  SMALL
    else:              default_dist = 10240    # Q12(2.5)

    road = state['cur_road']
    c2i = state['cam_chara2ideal_ang_y']
    ix = state['chara_x'] + q12mul(default_dist, vsin(c2i))
    iy = state['chara_top_y'] - q12f(0.4)
    iz = state['chara_z'] + q12mul(default_dist, vcos(c2i))

    cam_y = state['cam_y']
    chara_y = state['chara_y']
    dy = cam_y - chara_y
    if dy < 0:
        dy = chara_y - cam_y
    dy -= q12f(1.5)
    if dy < 0:
        dy = 0
    iy = min(max(iy, q4_to_q12(road.road_p.min_hy)), q4_to_q12(road.road_p.max_hy))

    tx, tz = adjust_xz_in_lim_area(state['chara_x'], state['chara_z'], road.rd)
    hdist_fp = (len3(tx - state['chara_x'], dy, tz - state['chara_z'])) >> 4  # Q12_TO_Q8

    if area == 0:
        bmin, bmax = 179, 512                  # Q8(0.7), Q8(2.0)
    elif area < 2:
        bmin, bmax = 179, 768                  # Q8(0.7), Q8(3.0)
    else:
        bmin, bmax = 512, 1280                 # Q8(2.0), Q8(5.0)

    if bmax >= hdist_fp:
        if bmin < hdist_fp:
            final = default_dist + cdiv(
                (1638 - default_dist) * (hdist_fp - bmin), bmax - bmin)
        else:
            final = default_dist
    else:
        final = q12f(0.4)                       # Q12(0.4)

    ix = state['chara_x'] + mulf(final, vsin(c2i))
    iz = state['chara_z'] + mulf(final, vcos(c2i))
    ix, iz = adjust_xz_in_lim_area(ix, iz, road.rd)
    return [ix, iy, iz]

# vcRetMaxTgtMvXzLen (vc_main.c:1910-1923, 0x8008395C)
def ret_max_tgt_mv_xz_len(state):
    max_spd = (state['chara_mv_spd'] + 4096) + abs(state['chara_ang_spd_y'] * 8)
    if max_spd < 9011:                          # SPEED_XZ_MIN Q12(2.2)
        max_spd = 9011
    max_spd = min(24576, max_spd)               # CLAMP_HIGH(max_spd_xz 6)
    return mulf(max_spd, state['dt'])

# vcMakeBasicCamTgtMvVec (vc_main.c:2257-2289, 0x800842C0)
def make_basic_cam_tgt_mv_vec(state, ideal, max_len):
    dx = ideal[0] - state['tgt_x']
    dz = ideal[2] - state['tgt_z']
    dist = len3(dx, 0, dz)
    ang = ratan2(dx, dz)
    if dist < max_len:
        vx = ideal[0] - state['tgt_x']
        vz = ideal[2] - state['tgt_z']
    else:
        vx = mulf(max_len, vsin(ang))
        vz = mulf(max_len, vcos(ang))
    if state['dt'] == 0 and not (state['flags'] & 0x10):   # VC_WARP_CAM_TGT_F
        vy = 0
    else:
        vy = ideal[1] - state['tgt_y']
    return [vx, vy, vz]

# vcFlipFromCamExclusionArea (vc_main.c:2447-2515, 0x800848B0)
def flip_from_cam_exclusion_area(state, in_x, in_z, area):
    px, pz = state['chara_x'], state['chara_z']
    tgt_ang = ratan2(in_x - px, in_z - pz)
    rel = ang_norm_s(tgt_ang - state['chara_eye_ang_y'])
    abs_rel = -rel if rel < 0 else rel
    if area == 1:        base_r = 4096       # SMALL
    elif area == 0:      base_r = 2867       # TINY  Q12(0.7)
    elif area == 2:      base_r = 4096       # WIDE
    else:                base_r = 2867
    desired = (base_r * oresen_hokan(EXCL_R_ARY, 9, abs_rel, 0, 2048)) >> 12
    if state['old_excl'] != -1:
        delta_r = desired - state['old_excl']
        min_step = mulf(state['dt'], -2048)     # Q12_MULT_PRECISE(dt, -180deg)
        if delta_r < min_step:
            delta_r = min_step
        desired = state['old_excl'] + delta_r
    state['old_excl'] = desired
    dist = len3(in_x - px, 0, in_z - pz)
    overlap = 0
    if dist < desired:
        overlap = desired - dist
    return tgt_ang, overlap

# vcCamTgtMvVecIsFlipedFromCharaFront (vc_main.c:2360-2445, 0x800843F4+)
def cam_tgt_mv_vec_is_fliped(state, vec, max_len, area):
    pre_x = vec[0] + state['tgt_x']
    pre_z = vec[2] + state['tgt_z']
    flip_ang, flip_dist = flip_from_cam_exclusion_area(state, pre_x, pre_z, area)
    if flip_dist > 0:
        mv_len = min(flip_dist, q12f(0.5))
        road = state['cur_road']
        if road.road_p.flags & 128:          # VC_RD_MARGE_ROAD_F
            use = None
            # the chk-only-marge nearest scan over the near array
            min_sum = 0x7FFFFFFF
            for n in state['near_ary']:
                if (n.road_p.rd_type == road.road_p.rd_type and
                        (n.road_p.flags & 128)):
                    mn, mx = q4_to_q12(n.rd[0]), q4_to_q12(n.rd[1])
                    mz, mzz = q4_to_q12(n.rd[2]), q4_to_q12(n.rd[3])
                    d = get_xz_sum_dist_from_lim_area([0], [0], pre_x, pre_z,
                                                      mn, mx, mz, mzz,
                                                      bool(n.road_p.flags & 128))
                    if min_sum >= d:
                        min_sum = d
                        use = n
            if use is None:
                use = NULL_NEAR
            elif min_sum > 0:
                use = road
        else:
            use = road
        post_x = pre_x + mulf(flip_dist, vsin(flip_ang))
        post_z = pre_z + mulf(flip_dist, vcos(flip_ang))
        min_x = q4_to_q12(use.rd[0]) + 4096
        max_x = q4_to_q12(use.rd[1]) - 4096
        min_z = q4_to_q12(use.rd[2]) + 4096
        max_z = q4_to_q12(use.rd[3]) - 4096
        if max_x < min_x:
            min_x = (min_x + max_x) >> 1
            max_x = min_x
        if max_z < min_z:
            min_z = (min_z + max_z) >> 1
            max_z = min_z
        post_x = min(max(post_x, min_x), max_x)
        post_z = min(max(post_z, min_z), max_z)
        vec[0] = post_x - state['tgt_x']
        vec[2] = post_z - state['tgt_z']
        if max_len < len3(vec[0], 0, vec[2]):
            a = ratan2(vec[0], vec[2])
            vec[0] = mulf(max_len, vsin(a))
            vec[2] = mulf(max_len, vcos(a))

# vcAdjTgtMvVecYByCurNearRoad (vc_main.c:2291-2358, 0x800843F4)
def adj_tgt_mv_vec_y(state, vec):
    road = state['cur_road'].road_p
    to_chara = len3(state['chara_x'] - state['tgt_x'], 0,
                     state['chara_z'] - state['tgt_z'])
    dist = min(max(to_chara, q12f(1.2)), q12f(7.0))
    near_ratio = mulf(q12f(7.0) - dist, 706)     # 0.1724f -> Q12 706
    near_ratio = min(max(near_ratio, 0), 4096)
    mv_y = road.mv_y
    if mv_y == 1:      # SETTLE
        min_y = (mulf(q4_to_q12(road.max_hy), 4096 - near_ratio) +
                 mulf(q4_to_q12(road.min_hy), near_ratio))
        max_y = min_y
    elif mv_y == 2:    # FIX_ANG
        min_y = (mulf(q4_to_q12(road.min_hy), 4096 - near_ratio) +
                 mulf(q4_to_q12(road.max_hy), near_ratio))
        max_y = min_y
    elif mv_y == 3:    # SELF_VIEW
        min_y = q4_to_q12(road.min_hy)
        max_y = q4_to_q12(road.max_hy)
    else:              # CHASE (default)
        ofs_y = (to_chara - q12f(0.3)) >> 2
        if ofs_y < 0:
            ofs_y = 0
        max_y = (ofs_y + state['chara_top_y']) - q12f(0.25)
        min_y = (state['chara_top_y'] - ofs_y) - q12f(0.25)
    tgt_y = state['tgt_y'] + vec[1]
    tgt_y = min(max(tgt_y, min_y), max_y)
    vec[1] = tgt_y - state['tgt_y']

# vcRenewalCamData (vc_main.c:2560-2590, 0x80084BD8) — THE SPRING.
# cam_mv_prm_user (vc_main.c:47-52): accel_xz 10, accel_y 3, max_spd_xz 6,
# max_spd_y 2 (q19.12) — the exact per-tick spring coefficients.
def renewal_cam_data(state):
    if state['flags'] & 0x4:               # VC_WARP_CAM_F
        state['cam_mv_ang_y'] = ratan2(state['tgt_x'] - state['cam_x'],
                                      state['tgt_z'] - state['cam_z'])
        state['cam_x'] = state['tgt_x']
        state['cam_y'] = state['tgt_y']
        state['cam_z'] = state['tgt_z']
        state['velo'] = [0, 0, 0]
        return
    accel_xz, accel_y, max_xz, max_y = 40960, 12288, 24576, 8192
    dec_xz = mulf(accel_xz, 4096, 12) // 1 if False else (accel_xz * 1638) >> 12
    # Math_MultiplyFloatPrecise(accel, 0.4f, 12) = MulFixed(accel, Q12(0.4)=1638)
    dec_xz = mulf(accel_xz, 1638)
    dec_y = mulf(accel_y, 4096)            # 1.0f -> Q12 4096
    vx, vz = state['velo'][0], state['velo'][2]
    # vwRenewalXZVelocityToTargetPos (vw_calc.c:17-78, 0x80048F28):
    #   tgt_r Q12(0.1), accel_xz, max_spd_xz, dec_forwd_lim_spd, dec_accel_side Q12(12)
    tgt_r, total_max, dec_fwd, dec_side = 409, max_xz, dec_xz, q12f(12.0)
    cx, cz = state['cam_x'], state['cam_z']
    tx, tz = state['tgt_x'], state['tgt_z']
    cam2tgt = ratan2(tx - cx, tz - cz)
    add_spd = mulf(accel_xz, state['dt'])          # Math_MulFixed(accel, dt)
    vx += q12mul(add_spd, vsin(cam2tgt))
    vz += q12mul(add_spd, vcos(cam2tgt))
    lim = len3(vx, 0, vz)
    if total_max < lim:
        spd = lim - total_max
        ang = ratan2(vx, vz)
        vx -= mulf(spd, vsin(ang))
        vz -= mulf(spd, vcos(ang))
    dx = tx - cx
    dz = tz - cz
    to_ang = ratan2(dx, dz)
    to_dist = mulf(dec_fwd, len3(dx, 0, dz) - tgt_r)
    if to_dist < 0:
        to_dist = 0
    # vwLimitOverLimVector (vw_calc.c:80-95)
    lx, lz = vsin(to_ang), vcos(to_ang)
    over = mulf(vx, lx) + mulf(vz, lz) - to_dist
    if over > 0:
        vx -= mulf(over, lx)
        vz -= mulf(over, lz)
    # vwDecreaseSideOfVector (vw_calc.c:97-126)
    dec_val = mulf(dec_side, state['dt'])
    max_side = to_dist >> 1
    perp = to_ang + 1024                        # + Q12_ANGLE(90)
    var = mulf(vx, vsin(perp)) + mulf(vz, vcos(perp))
    tmp = var
    var = min(max(var, -max_side), max_side)
    if dec_val < var:
        var = var - dec_val
    elif var >= -dec_val:
        var = 0
    else:
        var = var + dec_val
    vx += mulf(var - tmp, vsin(perp))
    vz += mulf(var - tmp, vcos(perp))
    state['velo'][0] = vx
    state['velo'][2] = vz
    # the Y spring: vwRetNewVelocityToTargetVal (vw_calc.c:128-171)
    cy, ty = state['cam_y'], state['tgt_y']
    vy = state['velo'][1]
    pos_diff = ty - cy
    if pos_diff >= 0:
        new_spd = mulf(accel_y, state['dt']) + vy
    else:
        new_spd = vy - mulf(accel_y, state['dt'])
    new_spd = min(max(new_spd, -max_y), max_y)
    abs_d = -pos_diff if pos_diff < 0 else pos_diff
    spd_lim = mulf(dec_y, abs_d)
    if pos_diff >= 0:
        r = spd_lim
        if r >= new_spd:
            r = new_spd
        new_spd = r
    else:
        r = -spd_lim
        if r < new_spd:
            r = new_spd
        new_spd = r
    state['velo'][1] = new_spd
    state['cam_mv_ang_y'] = ratan2(state['velo'][0], state['velo'][2])
    state['cam_x'] += mulf(state['velo'][0], state['dt'])
    state['cam_y'] += mulf(state['velo'][1], state['dt'])
    state['cam_z'] += mulf(state['velo'][2], state['dt'])

# vcMakeNormalWatchTgtPos (vc_main.c:1418-1488, 0x80082C58) — the CHASE
# circle law + the watch y (ofs_watch_hy + chara_bottom_y)
def make_normal_watch_tgt_pos(state, mv, area):
    if mv == 2:      # FIX_ANG — the 4 m watch ray (not walked here)
        ang_x = ang_norm_s(state['cur_road'].road_p.fix_x << 4)
        ang_y = ang_norm_s(state['cur_road'].road_p.fix_y << 4)
        r = q12f(0.25)
        entou = q12mul(r, vcos(ang_x))
        vy = q12mul(-r, vsin(ang_x))
        vx = q12mul(entou, vsin(ang_y))
        vz = q12mul(entou, vcos(ang_y))
        return [vx + state['cam_x'], vy + state['cam_y'], vz + state['cam_z']]
    c2c = len3(state['chara_x'] - state['cam_x'], 0,
               state['chara_z'] - state['cam_z'])
    if area == 0 or area == 1:
        cir_r, cir_ext = 4096, 12288       # Q12(1.0), Q12(3.0)
    else:
        cir_r, cir_ext = 10240, 22528       # Q12(2.5), Q12(5.5)
    cir_dist = 0
    if mv == 0 or mv == 4:                 # CHASE / THROUGH_DOOR
        if c2c < (cir_r + cir_ext):
            cir_dist = (cir_r + cir_ext) - c2c
    watch_y = q4_to_q12(state['cur_road'].road_p.ofs_watch) + state['chara_bottom_y']
    # vcSetWatchTgtXzPos (vc_main.c:1788-1803)
    cam2chr = ratan2(state['chara_x'] - state['cam_x'],
                     state['chara_z'] - state['cam_z'])
    eye = state['chara_eye_ang_y']
    cx = mulf(cir_dist, vsin(cam2chr)) + mulf(cir_r, vsin(eye))
    cz = mulf(cir_dist, vcos(cam2chr)) + mulf(cir_r, vcos(eye))
    wx = state['chara_x'] + cx
    wz = state['chara_z'] + cz
    # vcSetWatchTgtYParam (vc_main.c:1805-1815)
    wy = state['chara_center_y'] if mv == 3 else watch_y
    return [wx, wy, wz]

# vcAdjustWatchYLimitHighWhenFarView (vc_main.c:1817-1833, 0x800835E0)
def adjust_watch_y_limit_high(state, watch):
    cam_y = state['cam_y']
    sy = 224                                 # SCREEN_GEOM_DIST (NTSC)
    max_ang = ratan2(cam_y + q12f(5.0), q12f(13.0)) - ratan2(112, sy)
    dist = len3(watch[0] - cam_y * 0 - state['cam_x'], 0,
                watch[2] - state['cam_z'])
    cam_ang = ratan2(-watch[1] + cam_y, dist)
    if cam_ang > max_ang:
        # Q4((FP_FROM(dist, Q4_SHIFT) * Sin(max)) / Cos(max)) — the
        # engine's plain 32-bit product + C division, Q4() of a Q8 value
        ofs = cdiv((dist >> 4) * vsin(max_ang), vcos(max_ang))
        watch[1] = cam_y - (ofs * 16)
    return watch

# =====================================================================
# D. THE WALK DRIVER — the engine's own glue (sh1_vcam.c vcam_boot /
#    vcam_tick / vcam_tick_pose + sh1_main.c's --vcam-walk wiring),
#    transcribed with the same float32 semantics
# =====================================================================

def integrate_walk(harry_glb, walk_mps, ticks):
    """the engine's per-tick Harry integration (vcam_tick's W130 walk +
    vcam_tick_pose's Q12 quantization). Returns the per-tick decomp-frame
    Q12 positions + kinematics."""
    dt = 136      # vcam_set_step_dt(1/30): (526*1063)>>12 — the dump tick
    walk_mps_i = int(walk_mps * 1000.0 + 0.5)          # the CLI parse
    spd_q12 = cdiv(walk_mps_i * 4096, 1000)
    walk_q12 = 0
    # vcam_boot: fwd = (v3){0,0,-1} (no --vcam-face: the default), so
    # feet = harry + (0,0,-s) with per-op float32 — mirrored exactly
    hx, hy, hz = (f32(harry_glb[0]), f32(harry_glb[1]), f32(harry_glb[2]))
    prev = None
    out = []
    for t in range(1, ticks + 1):
        walk_q12 += (spd_q12 * dt) >> 12      # vc_mul_fixed(spd, dt) >> 12
        s = f32(walk_q12 / 4096.0)             # (float)(q/4096.0)
        fz = f32(hz + f32(-1.0 * s))           # v3_add(harry, scale(fwd,s))
        feet = (hx, hy, fz)
        px = q12f(feet[0])
        py = q12f(-feet[1])
        pz = q12f(-feet[2])
        yaw = ratan2(q12f(0.0), q12f(-(-1.0)))   # fwd (0,0,-1) -> 0
        if prev is None:
            mv_spd = 0
            ang_spd = 0
        else:
            dist = len3(px - prev[0], py - prev[1], pz - prev[2])
            mv_spd = cdiv(dist * 4096, dt)
            dyaw = ang_norm_s(yaw - prev_yaw)
            ang_spd = cdiv(dyaw * 4096, dt)
        prev = (px, py, pz)
        prev_yaw = yaw
        out.append((px, py, pz, yaw, mv_spd, ang_spd))
    return out

def reference_trajectory(roads, harry_glb, walk_mps, ticks):
    """Run the decomp's law per tick; returns the per-tick
    (tick, dt, road_idx, mv, eye[3], watch[3], tgt[3]) records."""
    global SINE, NULL_ROAD, NULL_NEAR
    if SINE is None:
        SINE = load_sine_table()
    if NULL_ROAD is None:
        NULL_ROAD = null_road()
    NULL_NEAR = NearRoad()
    NULL_NEAR.road_p = NULL_ROAD
    NULL_NEAR.rd_dir_type = 0
    NULL_NEAR.use_priority = 0
    NULL_NEAR.chara2road_sum_dist = 0
    NULL_NEAR.vec_x = 0
    NULL_NEAR.vec_z = 0
    # the decomp's vcNullNearRoad (vc_main.c:19-28): rd/sw Q4(3616)/Q4(480)
    # in the q11_4 int16 fields — the int16 wrap makes them ±7680 == Q8(30)
    NULL_NEAR.rd = [wrap16(3616 * 16), wrap16(480 * 16),
                    wrap16(3616 * 16), wrap16(480 * 16)]
    NULL_NEAR.sw = list(NULL_NEAR.rd)

    harry = integrate_walk(harry_glb, walk_mps, ticks)
    px0, py0, pz0, yaw0 = harry[0][0], harry[0][1], harry[0][2], harry[0][3]

    # vcam_boot == vcSetCameraUseWarp (vc_util.c:33-56) + vcSetFirstCamWork
    # (vc_main.c:123-147): the camera 1.5 m behind Harry at the heading,
    # feet - 1.7; the warp triplet armed
    cam_x = px0 - mulf(vsin(yaw0), q12f(1.5))
    cam_y = py0 - q12f(1.7)
    cam_z = pz0 - mulf(vcos(yaw0), q12f(1.5))
    state = {
        'dt': 136,
        'cam_x': cam_x, 'cam_y': cam_y, 'cam_z': cam_z,
        'tgt_x': cam_x, 'tgt_y': cam_y, 'tgt_z': cam_z,
        'velo': [0, 0, 0],
        'cam_chara2ideal_ang_y': wrap16(ang_norm_s(yaw0 + 2048)),
        'cur_road': NULL_NEAR,
        'old_excl': -1,                    # NO_VALUE
        'flags': 0x4 | 0x8 | 0x10,         # WARP_CAM | WARP_WATCH | WARP_CAM_TGT
        'cam_mv_ang_y': 0,
        'near_ary': [],
    }

    recs = []
    road_index = {id(r): i for i, r in enumerate(roads) if not r.end}
    for t in range(1, ticks + 1):
        px, py, pz, yaw, mv_spd, ang_spd = harry[t - 1]
        # vcSetSubjChara (vc_main.c:272-290) — vcMoveAndSetCamera's inputs
        # (vc_util.c:131-147): top = feet - 1.7, bottom = feet, grnd = feet
        state['chara_x'] = px
        state['chara_y'] = py
        state['chara_z'] = pz
        state['chara_bottom_y'] = py
        state['chara_top_y'] = py - q12f(1.7)
        state['chara_center_y'] = (py + (py - q12f(1.7))) >> 1  # DIV_FAST/2
        state['chara_grnd_y'] = py
        state['chara_mv_spd'] = mv_spd
        state['chara_mv_ang_y'] = wrap16(yaw)
        state['chara_ang_spd_y'] = wrap16(ang_spd)
        state['chara_eye_ang_y'] = wrap16(yaw)
        # the head: no player ANM inst -> the documented 1.75 m model
        state['chara_head'] = [px, py - q12f(1.75), pz]

        # ---- vcExecCamera (vc_main.c:292-363), the sub-step order -----
        # vcSetNearRoadAryByCharaPos (:833, half_w Q12(20), no enemy)
        set_near_road_ary(px, pz, roads, q12f(20.0), False,
                          state['near_ary'], 10)
        warp_f = set_cur_near_road(state, state['near_ary'])
        road = state['cur_road'].road_p
        cur_flags = road.flags
        cur_area = road.area
        mv = road.mv                       # g_vc_extra_view_mode 0: no dispatch
        # far_watch_rate (button 0, CHASE) = 0; self_view_eff_rate = 0
        # vcSetFlagsByCamMvType (:327) — CHASE, rate 0: VISIBLE set
        state['flags'] |= 0x80
        if warp_f:
            state['flags'] |= 0x4 | 0x8 | 0x10
        if state['flags'] & 0x10:           # WARP_CAM_TGT: excl reset
            state['old_excl'] = -1
        # vcGetUseWatchAndCamMvParam (:335) — the watch prm is angle-only
        # (not in the trace); cam prm = cam_mv_prm_user (in the spring)

        # vcAutoRenewalCamTgtPos (:339)
        ideal = make_ideal_cam_pos_use_road(state, cur_area)
        if state['flags'] & 0x10:           # WARP_CAM_TGT: tgt = ideal
            state['tgt_x'], state['tgt_y'], state['tgt_z'] = ideal
        max_len = ret_max_tgt_mv_xz_len(state)
        vec = make_basic_cam_tgt_mv_vec(state, ideal, max_len)
        if mv == 0 and not (cur_flags & 8):    # CHASE, !NO_FRONT_FLIP
            cam_tgt_mv_vec_is_fliped(state, vec, max_len, cur_area)
        if mv != 4:                             # !THROUGH_DOOR
            adj_tgt_mv_vec_y(state, vec)
        # the target integrator (dt != 0)
        state['tgt_x'] += vec[0]
        state['tgt_y'] += vec[1]
        state['tgt_z'] += vec[2]

        # vcRenewalCamData (:342) — THE SPRING
        renewal_cam_data(state)

        # vcAutoRenewalWatchTgtPosAndAngZ (:346): far 0 -> no blend; the
        # self-view mix rate 0 -> no-op; watch_tgt_max_y Q12(30) clamp
        watch = make_normal_watch_tgt_pos(state, mv, cur_area)
        if (cur_flags & 16 and (road.mv == 0 or mv == 3)):   # LIM_UP gate
            watch = adjust_watch_y_limit_high(state, watch)
        if watch[1] > q12f(30.0):
            watch[1] = q12f(30.0)

        state['flags'] &= ~(0x4 | 0x8 | 0x10)   # the warp clear (:360)

        recs.append({
            't': t, 'dt': state['dt'],
            'road': road_index.get(id(road), -1),
            'mv': mv,
            'eye': [state['cam_x'], state['cam_y'], state['cam_z']],
            'watch': watch,
            'tgt': [state['tgt_x'], state['tgt_y'], state['tgt_z']],
        })
    return recs

# =====================================================================
# E. THE GATE
# =====================================================================

results = []
def check(name, ok, detail=''):
    results.append([name, ok, detail])
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

def read_glb_json(path):
    d = open(path, 'rb').read()
    jlen = struct.unpack_from('<I', d, 12)[0]
    return json.loads(d[20:20 + jlen])

def parse_trace(path):
    ticks = []
    for line in open(path):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        m = re.match(r't=(\-?\d+) dt=(\-?\d+) road=(\-?\d+) mv=(\-?\d+) '
                     r'eye=(\-?\d+),(\-?\d+),(\-?\d+) '
                     r'watch=(\-?\d+),(\-?\d+),(\-?\d+) '
                     r'tgt=(\-?\d+),(\-?\d+),(\-?\d+)$', line)
        if not m:
            raise ValueError(f'bad trace line: {line!r}')
        g = [int(v) for v in m.groups()]
        ticks.append({'t': g[0], 'dt': g[1], 'road': g[2], 'mv': g[3],
                      'eye': g[4:7], 'watch': g[7:10], 'tgt': g[10:13]})
    return ticks

def pick_walk(zones):
    """A Z-corridor VC_MV_CHASE road with >= 6 m of sw span on Z and a
    >= 2 m walk that stays inside (the auto case: deterministic first)."""
    for i, z in enumerate(zones):
        if z.get('end') or z.get('cam_mv_type') != 'VC_MV_CHASE':
            continue
        sw = z['sw']
        spanz = sw[3] - sw[2]
        spanx = sw[1] - sw[0]
        if spanz > spanx and spanz >= 6.0:
            cx = (sw[0] + sw[1]) / 2.0
            start_dz = sw[2] + min(2.0, spanz / 4.0)
            return i, z, cx, start_dz
    return None

def main():
    global SINE
    ap = argparse.ArgumentParser()
    ap.add_argument('--bin', default=os.path.join(ROOT, 'fog_poc'))
    ap.add_argument('--glb', default=None)
    ap.add_argument('--glb-dir', default=None)
    ap.add_argument('--ticks', type=int, default=90)
    ap.add_argument('--walk', type=float, default=1.2)
    args = ap.parse_args()

    glb = args.glb
    if glb is None:
        dirs = [args.glb_dir] if args.glb_dir else [
            os.path.join(ROOT, 'glbs_v33'), os.path.join(ROOT, 'glbs'),
            '/home/z/my-project/repos/work-audit/glbs_all', '/tmp/w130glbs']
        for d in dirs:
            if d and os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    if not f.endswith('.glb'):
                        continue
                    p = os.path.join(d, f)
                    try:
                        js = read_glb_json(p)
                        cams = js['scenes'][0]['extras']['SH1X']['cameras']
                    except Exception:
                        continue
                    if cams and cams.get('zones') and pick_walk(cams['zones']):
                        glb = p
                        break
            if glb:
                break
    if not glb or not os.path.isfile(glb):
        print('no GLB with a Z-corridor VC_MV_CHASE road found '
              '(pass --glb or --glb-dir)')
        return 1

    js = read_glb_json(glb)
    zones = js['scenes'][0]['extras']['SH1X']['cameras']['zones']
    pick = pick_walk(zones)
    if not pick:
        print(f'{glb}: no Z-corridor VC_MV_CHASE road')
        return 1
    zi, zone, cx, start_dz = pick
    # the walk: Harry starts INSIDE the road's sw (decomp frame), walks
    # +Z decomp (the GLB -Z default facing, no --vcam-face) at walk m/s
    harry_glb = (cx, 0.0, -start_dz)
    walk_len = args.walk * args.ticks / 30.0
    if walk_len > (zone['sw'][3] - zone['sw'][2]) - (start_dz - zone['sw'][2]) - 0.2:
        print(f'walk {walk_len:.1f} m leaves the road sw — shorten '
              f'(--ticks/--walk) or pick another road')
        return 1

    print(f'per-tick gate: {os.path.basename(glb)} zone {zi} '
          f'(sw {zone["sw"]}), Harry {harry_glb} GLB walking -Z GLB '
          f'(+Z decomp) {args.walk} m/s, {args.ticks} ticks '
          f'({walk_len:.2f} m)')

    # ---- run the engine with the same scripted walk ------------------
    trace = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'w130_pertick.csv')
    shot = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'w130_pertick.png')
    tshot = args.ticks / 30.0
    cmd = [args.bin, '--glb', glb, '--vcam',
           '--vcam-harry', f'{harry_glb[0]:.6f}', f'{harry_glb[1]:.6f}',
           f'{harry_glb[2]:.6f}',
           '--vcam-walk', f'{args.walk:.6f}',
           '--vcam-trace', trace,
           '--shot', f't={tshot:.6f},file={shot}']
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        check('engine run', False, f'rc={r.returncode}')
        print(r.stdout[-2000:]); print(r.stderr[-2000:])
        return 1
    tr = parse_trace(trace)
    check('engine run', True, f'{len(tr)} trace lines')

    # ---- the decomp-integrated reference ------------------------------
    ref = reference_trajectory([Road(z) for z in zones], harry_glb,
                               args.walk, args.ticks)

    # gate 1 — THE CADENCE: one vcExecCamera per 30 Hz dump tick
    check(f'the per-tick cadence: {args.ticks} lines for {args.ticks} ticks',
          len(tr) == args.ticks,
          f'got {len(tr)}')
    check('the dump-tick dt: every line dt=136 '
          '((526*1063)>>12, game_main.c:292)',
          all(t['dt'] == 136 for t in tr),
          f'dts: {sorted(set(t["dt"] for t in tr))}')

    # gate 2 — THE TRAJECTORIES (eye / watch / tgt), exact at the lattice
    worst = {'eye': 0, 'watch': 0, 'tgt': 0}
    bad = []
    for e, x in zip(tr, ref):
        if e['t'] != x['t']:
            bad.append(f"tick order {e['t']} vs {x['t']}")
            break
        for key in ('eye', 'watch', 'tgt'):
            for c in range(3):
                d = abs(e[key][c] - x[key][c])
                worst[key] = max(worst[key], d)
        if e['road'] != x['road'] or e['mv'] != x['mv']:
            bad.append(f"tick {e['t']}: road {e['road']}/{e['mv']} vs "
                       f"{x['road']}/{x['mv']}")
        for key in ('eye', 'watch', 'tgt'):
            if e[key] != x[key]:
                bad.append(f"tick {e['t']} {key}: engine {e[key]} vs ref {x[key]}")
    nexact = sum(1 for e, x in zip(tr, ref)
                 if e['eye'] == x['eye'] and e['watch'] == x['watch']
                 and e['tgt'] == x['tgt'])
    check('the eye/watch/tgt trajectory EXACT vs the decomp-integrated '
          'reference (q19.12 lattice)',
          not bad and nexact == args.ticks,
          f'{nexact}/{args.ticks} ticks exact; worst Δ eye {worst["eye"]} '
          f'watch {worst["watch"]} tgt {worst["tgt"]} Q12; '
          + ('; '.join(bad[:3]) if bad else 'no diffs'))

    # gate 3 — the spring/lag SHAPE (the law's signature, independent of
    # the lattice): the first tick warps to the target (the map-load warp
    # triplet, vcSetFirstCamWork -> VC_WARP_CAM_F: cam_pos = cam_tgt_pos,
    # the velocities zeroed, vcRenewalCamData's warp branch), afterwards
    # the eye NEVER teleports — its per-tick step is bounded by the
    # spring's own capacity (max_spd_xz 6 m/s * dt = 0.199 m, the
    # cam_mv_prm_user ceiling). The reported lag (eye-to-target distance)
    # is the "lag queue" made visible: on a trailing road (the camera
    # follows the walking Harry) it plateaus at the spring's steady-state
    # response; on a road whose ideal is pinned (a point-rd on the walk
    # axis) the target itself stops moving and the spring settles the
    # eye ONTO it — both are the same verbatim law, the exact gate above
    # already proved both trajectories tick for tick.
    lags = [0] * args.ticks
    steps = [0] * args.ticks
    for k in range(args.ticks):
        e = tr[k]
        lags[k] = math.sqrt(sum((a - b) ** 2 for a, b in zip(e['eye'], e['tgt'])))
        if k:
            steps[k] = math.sqrt(sum((a - b) ** 2 for a, b in
                                     zip(tr[k]['eye'], tr[k - 1]['eye'])))
    cap = (24576 * 136) >> 12     # max_spd_xz Q12(6) * dt 136, the Q12_MULT form
    check('the spring law shape: tick 1 eye == tgt (the map-load warp), '
          'afterwards the eye steps only within the spring capacity '
          '(max_spd_xz 6 * dt)',
          lags[0] == 0 and all(s <= cap for s in steps[1:]),
          f'tick1 d={lags[0]:.0f}, max step {max(steps):.0f} Q12 '
          f'({max(steps)/4096:.3f} m) <= cap {cap} Q12, peak lag '
          f'{max(lags):.0f} Q12 ({max(lags)/4096:.3f} m), final '
          f'{lags[-1]:.0f} Q12')

    n_pass = sum(1 for x in results if x[1])
    print(f'\ncamera per-tick gate: {n_pass}/{len(results)} PASS')
    return 0 if n_pass == len(results) else 1

if __name__ == '__main__':
    sys.exit(main())
