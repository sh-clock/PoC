#!/usr/bin/env python3
"""audit_math.py — W86-b: the INDEPENDENT settled-camera re-derivation audit.

Re-derives every shipped SH1X.cameras fixedAngles/zoneCameras entry with a
FRESH port of the decomp vc_main.c settled math (written from the C source
lines cited below, NOT from tools/camera_roads.py) and compares eye/watch/
fovDeg against what the shipped GLBs carry. Also runs a whole-table
differential (all 43 overlays x every zone, the sw-center standalone view)
against camera_roads.settled_camera at identical inputs, isolating the math
layer from the emission spot policy.

C sources (all under the silent-hill-decomp checkout):
  vcGetXZSumDistFromLimArea        src/bodyprog/view/vc_main.c:2957-3037
  vcSetNearRoadAryByCharaPos       vc_main.c:965-1046 (half_w Q12(20) :833)
  vcRetRoadUsePriority             vc_main.c:1048-1063
  vcGetNearestNEAR_ROAD_DATA       vc_main.c:1314-1372 (>= tie: last wins)
  vcGetBestNewCurNearRoad          vc_main.c:1187-1312 (EVENT->ROAD->EFFECT)
  vcMakeIdealCamPosForFixAngCam    vc_main.c:1952-2024
  vcMakeIdealCamPosByHeadPos       vc_main.c:1925-1950 (both branches)
  vcMakeIdealCamPosUseVC_ROAD_DATA vc_main.c:2098-2223
  vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST vc_main.c:2225-2255
  vcAdjTgtMvVecYByCurNearRoad      vc_main.c:2291-2358
  vcCamTgtMvVecIsFliped...         vc_main.c:2360-2445 (+ MARGE arbitration
                                    :2393-2411, the null road :19-28)
  vcFlipFromCamExclusionArea       vc_main.c:2447-2515
  vcMakeNormalWatchTgtPos          vc_main.c:1418-1488 (FIX_ANG :1431-1441)
  vcSetWatchTgtXzPos/YParam        vc_main.c:1788-1815
  vcAdjCamOfsAngByCharaInScreen    vc_main.c:2796-2844
  vwAngleToVector                  src/bodyprog/view/vw_calc.c:851-859
  vwOresenHokan                    vw_calc.c:878-919
  excl_r_ary                       vc_main.c:55-65
  FOV 2*atan(112/224)              SetGeomScreen(SCREEN_GEOM_DIST=224)

Policy (NOT C — the documented W70 representative-spot emission policy,
re-implemented here independently so the SHIPPED values can be reproduced):
  spot    = the record's own "spot" field (decomp (x,z) = (spot[0], -spot[1]))
  facing  = FIX_ANG: fix_ang_y; else the road long axis (rd extent, a point
            rd falls back on the sw extent; >= picks X/90deg else Z/0deg)
  feet y  = 0.0 (the world-ground policy)
  side    = +1 (the road-cam angle lock, base+12)
  isolated records: derived with [zone] alone (the tool's labelled fallback)

usage: python3 -I tools_w86/audit_math.py [repo_root]
exit:  0 all green, 1 any mismatch > tol
"""
import json
import math
import os
import struct
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                       os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

TOL_M = 2.0e-4      # >=1e-4 m per the brief, + the 4-decimal shipped rounding
TOL_DEG = 1.0e-3
FOV = math.degrees(2.0 * math.atan(112.0 / 224.0))   # 53.130102...

# ---------------------------------------------------------------------------
# fresh C ports
# ---------------------------------------------------------------------------

def sin_q12angle(deg):
    """Math_Sin (libkmath.s:9-28): g_SineTable[angle & 0xFFF], the angle
    domain 4096 = 360 deg, output Q12 (4096 = 1.0)."""
    return math.sin(math.radians(deg))


def cos_q12angle(deg):
    return math.cos(math.radians(deg))


def vcGetXZSumDistFromLimArea(x, z, min_x, max_x, min_z, max_z, can_minus):
    """vc_main.c:2957-3037 verbatim (float realization of the q19_12 ints)."""
    # x axis (:2966-2988)
    if max_x < x:                       # :2966-2971
        out_x = max_x - x
        dx = -(max_x - x)
    elif x < min_x:                     # :2972-2976
        dx = min_x - x
        out_x = dx
    else:                               # :2977-2988
        out_x = 0.0
        dx = (x - max_x) if x >= (max_x + min_x) / 2.0 else (min_x - x)
    # z axis (:2990-3011)
    if max_z < z:
        out_z = max_z - z
        dz = -(max_z - z)
    elif z < min_z:
        dz = min_z - z
        out_z = dz
    else:
        out_z = 0.0
        dz = (z - max_z) if z >= (max_z + min_z) / 2.0 else (min_z - z)
    # ret (:3014-3029)
    if dx >= 0.0:
        ret = dx
        if dz >= 0.0:
            ret += dz
    else:
        ret = dz
        if ret < 0.0 and ret < dx:
            ret = dx
    if (not can_minus) and ret < 0.0:  # :3031-3034
        ret = 0.0
    return ret, out_x, out_z


MIN_IN_ROAD_DIST = 1.0   # vc_main.c:13


def vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST(x, z, lim):
    """vc_main.c:2225-2255 verbatim."""
    min_x = lim[0] + MIN_IN_ROAD_DIST
    max_x = lim[1] - MIN_IN_ROAD_DIST
    min_z = lim[2] + MIN_IN_ROAD_DIST
    max_z = lim[3] - MIN_IN_ROAD_DIST
    if max_x < min_x:
        min_x = (min_x + max_x) / 2.0
        max_x = min_x
    if max_z < min_z:
        min_z = (min_z + max_z) / 2.0
        max_z = min_z
    return (min(max(x, min_x), max_x), min(max(z, min_z), max_z))


HALF_W = 20.0            # Q12(20) vc_main.c:833


def near_array(zones, hx, hz):
    """vcSetNearRoadAryByCharaPos (vc_main.c:965-1046), enemy_near=False
    (the at-rest state; USE_NEAR_ENEMY_F roads excluded :1000-1002)."""
    diff_x, sum_x = hx - HALF_W, hx + HALF_W
    diff_z, sum_z = hz - HALF_W, hz + HALF_W
    near = []
    for e in zones:
        if e.get("end"):
            break                       # :993 stop at the terminator
        if "VC_RD_USE_NEAR_ENEMY_F" in e.get("flags", ""):
            continue
        sw, rd = e["sw"], e["rd"]
        if not ((sum_x >= sw[0] and sw[1] >= diff_x and sum_z >= sw[2] and sw[3] >= diff_z) or
                (sum_x >= rd[0] and rd[1] >= diff_x and sum_z >= rd[2] and rd[3] >= diff_z)):
            continue
        near.append(e)
    return near


def vcGetNearestNEAR_ROAD_DATA(near, rd_type, chk_road_type, px, pz):
    """vc_main.c:1314-1372: nearest by sum-dist vs the sw (switch) or rd
    (road) bounds; `min_sum_dist >= dist` keeps the LAST tie (:1362)."""
    best = None
    best_d = float("inf")
    for e in near:
        if e["rd_type"] != rd_type:
            continue
        lim = e["rd"] if chk_road_type else e["sw"]
        d, _, _ = vcGetXZSumDistFromLimArea(px, pz, lim[0], lim[1], lim[2],
                                            lim[3],
                                            "VC_RD_MARGE_ROAD_F" in e.get("flags", ""))
        if best_d >= d:
            best, best_d = e, d
    return best, best_d


def vcGetBestNewCurNearRoad(zones, hx, hz):
    """vc_main.c:1187-1312: check order EVENT -> ROAD -> EFFECT, interleaved
    renewal rules verbatim; returns (zone, dist) with the fresh-entry pick."""
    near = near_array(zones, hx, hz)
    best = None
    best_d = float("inf")
    best_prio = 0
    for rd_type in ("VC_RD_TYPE_EVENT", "VC_RD_TYPE_ROAD", "VC_RD_TYPE_EFFECT"):
        cand, cand_d = vcGetNearestNEAR_ROAD_DATA(near, rd_type, False, hx, hz)
        if cand is None:
            continue
        prio = vcRetRoadUsePriority(cand["rd_type"])
        if best_prio < prio:
            take = cand_d <= 0.0 or cand_d < best_d
        elif prio >= best_prio:
            take = cand_d < best_d
        else:
            take = best_d > 0.0 and cand_d < best_d
        if take:
            best, best_d, best_prio = cand, cand_d, prio
    return best, best_d


def vcRetRoadUsePriority(rd_type):
    """vc_main.c:1048-1063: EVENT 2, EFFECT 1, ROAD/default 0."""
    return {"VC_RD_TYPE_EVENT": 2, "VC_RD_TYPE_EFFECT": 1}.get(rd_type, 0)


def vwRet3DLength(x, y, z):
    """vc_main.c:2944-2955."""
    return math.sqrt(x * x + y * y + z * z)


def vcMakeIdealCamPosForFixAngCam(e, hx, hz, hy, eye_yaw_deg):
    """vc_main.c:1952-2024 verbatim (the settled fixed-point of the live
    cam_offset_forward feedback :1998-2013 is iterated out)."""
    fix_x, fix_y = e["fix_ang_x"], e["fix_ang_y"]
    rd = e["rd"]
    _, dx, dz = vcGetXZSumDistFromLimArea(hx, hz, rd[0], rd[1], rd[2], rd[3],
                                           False)      # :1972-1975
    abs_x, abs_z = abs(dx), abs(dz)                   # :1977-1990
    max_d = max(abs_x, abs_z)                          # :1991-1995
    offset_dist = max_d / 2.0 + 1.5                    # :1997
    b_yaw = fix_y + 180.0                             # :2017-2020 (+2048 q12)
    fwd = 0.7
    for _ in range(64):                                # the settled fixed point
        ix = hx + fwd * sin_q12angle(eye_yaw_deg) + offset_dist * sin_q12angle(b_yaw)
        iz = hz + fwd * cos_q12angle(eye_yaw_deg) + offset_dist * cos_q12angle(b_yaw)
        cx, cz = vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST(ix, iz, rd)  # :2023
        c2c = vwRet3DLength(cx - hx, 0.0, cz - hz)     # :1998-2000
        if c2c >= 7.0:                                 # :2002-2013
            new_fwd = 0.0
        elif c2c > 1.5:
            new_fwd = (c2c - 7.0) / -5.5 * 0.7
        else:
            new_fwd = 0.7
        if abs(new_fwd - fwd) < 1e-12:
            fwd = new_fwd
            break
        fwd = new_fwd
    ix = hx + fwd * sin_q12angle(eye_yaw_deg) + offset_dist * sin_q12angle(b_yaw)
    iz = hz + fwd * cos_q12angle(eye_yaw_deg) + offset_dist * cos_q12angle(b_yaw)
    ix, iz = vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST(ix, iz, rd)
    return (ix, hy, iz)          # ideal vy = chara_pos.vy (:2021)


def vcMakeIdealCamPosByHeadPos(e, hx, hz, hy, eye_yaw_deg, head_y, on):
    """vc_main.c:1925-1950 verbatim; on = config.extraViewMode (the options
    toggle, options.c:459) — the zone-declared roads run it OFF by default,
    which is the +170 deg / +0.10 branch (:1942-1946)."""
    if on:
        ang = eye_yaw_deg + 140.0                       # :1939
        iy = head_y + 0.07                              # :1940
    else:
        ang = eye_yaw_deg + 170.0                       # :1944
        iy = head_y + 0.10                              # :1945
    r = 64.8 / 360.0        # Q12_ANGLE(64.8f) as a Q12 length = 0.18 m
    return (hx + r * sin_q12angle(ang), iy, hz + r * cos_q12angle(ang))


ANGLE_DELTA_RANGE = 12.0    # vc_main.c:2100


def vcMakeIdealCamPosUseVC_ROAD_DATA(e, hx, hz, hy, eye_yaw_deg, top_y, side):
    """vc_main.c:2098-2223 verbatim, the settled lock base +/- 12 (:2117-2133),
    with the live-camera delta_y feedback (:2154-2170) iterated out."""
    area = e["area"]
    base = eye_yaw_deg + 180.0
    ang = (base + side * ANGLE_DELTA_RANGE) % 360.0     # :2126-2131
    dflt = {"VC_AREA_TINY": 1.8, "VC_AREA_SMALL": 2.0}.get(area, 2.5)  # :2135-2146
    iy = top_y - 0.4                                    # :2151
    # CLAMP(ideal->vy, min_hy, max_hy) (:2174) — the C's CLAMP macro order
    # (arithmetic.h:47-48), not the python min/max pyramid (W86-b audit B3)
    iy = (e["lim_rd_min_hy"] if iy < e["lim_rd_min_hy"] else
          (e["lim_rd_max_hy"] if iy > e["lim_rd_max_hy"] else iy))
    tx, tz = vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST(hx, hz, e["rd"])  # :2176-2179
    if area == "VC_AREA_TINY":
        bmin, bmax = 0.7, 2.0                           # :2187-2188
    elif area == "VC_AREA_SMALL":
        bmin, bmax = 0.7, 3.0                           # :2192-2193
    else:
        bmin, bmax = 2.0, 5.0                           # :2197-2198
    y = iy
    cx = cz = 0.0
    for _ in range(64):
        dy = max(0.0, abs(y - hy) - 1.5)                # :2160-2170
        hd = vwRet3DLength(tx - hx, dy, tz - hz)         # :2181-2183
        if bmax >= hd:
            if bmin < hd:
                final = dflt + (0.4 - dflt) * (hd - bmin) / (bmax - bmin)  # :2205
            else:
                final = dflt                             # :2209
        else:
            final = 0.4                                 # :2214
        cx = hx + final * sin_q12angle(ang)             # :2217-2218
        cz = hz + final * cos_q12angle(ang)
        cx, cz = vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST(cx, cz, e["rd"])
        y_new = vcAdjTgtMvVecYByCurNearRoad(
            e, iy, vwRet3DLength(cx - hx, 0.0, cz - hz), top_y)
        if abs(y_new - y) < 1e-12:
            y = y_new
            break
        y = y_new
    return (cx, y, cz)


def vcAdjTgtMvVecYByCurNearRoad(e, tgt_y, d_raw, top_y):
    """vc_main.c:2291-2358 verbatim (mv_y_type dispatch :2314)."""
    dist = min(7.0, max(1.2, d_raw))                    # :2308
    r = (7.0 - dist) * (706.0 / 4096.0)                 # :2311 (0.1724f->706)
    r = min(1.0, max(0.0, r))                           # :2312
    mn, mx = e["lim_rd_min_hy"], e["lim_rd_max_hy"]
    mvy = e.get("mv_y_type", "VC_MV_CHASE")
    if mvy == "VC_MV_CHASE":                            # default :2316-2326
        abs_ofs_y = math.floor((d_raw * 4096.0 - 1228.0) / 4.0) / 4096.0
        if abs_ofs_y < 0.0:
            abs_ofs_y = 0.0
        hi = (abs_ofs_y + top_y) - 0.25
        lo = (top_y - abs_ofs_y) - 0.25
    elif mvy == "VC_MV_SETTLE":                         # :2328-2336
        lo = hi = mx * (1.0 - r) + mn * r
    elif mvy == "VC_MV_FIX_ANG":                         # :2338-2346
        lo = hi = mn * (1.0 - r) + mx * r
    else:                                               # SELF_VIEW :2348-2351
        lo, hi = mn, mx
    # CLAMP(tgt_y, min, max) verbatim (arithmetic.h:47-48: x < min ? min
    # : (x > max ? max : x) — NOT the python min/max pyramid; they differ
    # on a table-inverted band, W86-b audit B3)
    return lo if tgt_y < lo else (hi if tgt_y > hi else tgt_y)


_EXCL_R_ARY = [4.0, 4.0, 3.7, 3.2, 2.7, 2.3, 1.9, 1.5, 1.3]  # vc_main.c:55-65


def vwOresenHokan(ary, x, lo, hi):
    """vw_calc.c:878-919 verbatim."""
    if x >= hi:
        return ary[-1]
    if x < lo:
        return ary[0]
    w = (hi - lo) / (len(ary) - 1)
    amari = (x - lo) % w
    no = int((x - lo) / w)
    if no >= len(ary) - 1:
        return ary[-1]
    if no < 0:
        return ary[0]
    return (ary[no] * (w - amari) + ary[no + 1] * amari) / w


_NULL_RD = (3616.0, 480.0, 3616.0, 480.0)   # vcNullNearRoad.rd, vc_main.c:26-27


def vcFlipFromCamExclusionArea(in_x, in_z, hx, hz, eye_yaw_deg, area):
    """vc_main.c:2447-2515 verbatim (at rest: old_cam_excl_area_r ==
    desired_radius, the settled state)."""
    target_ang = math.degrees(math.atan2(in_x - hx, in_z - hz))   # :2461
    rel = (target_ang - eye_yaw_deg + 180.0) % 360.0 - 180.0      # :2462
    abs_rel = abs(rel)
    base_r = {"VC_AREA_SMALL": 1.0, "VC_AREA_TINY": 0.7,
              "VC_AREA_WIDE": 1.0}.get(area, 0.7)                 # :2470-2487
    desired = base_r * vwOresenHokan(_EXCL_R_ARY, abs_rel, 0.0, 180.0)  # :2489
    d = vwRet3DLength(in_x - hx, 0.0, in_z - hz)                  # :2505
    overlap = max(0.0, desired - d)                                # :2507-2511
    return overlap, target_ang


def vcCamTgtMvVecIsFlipedFromCharaFront(zones, e, hx, hz, eye_yaw_deg,
                                        pre_x, pre_z):
    """vc_main.c:2360-2445 verbatim, INCLUDING the MARGE-road clamp
    arbitration (:2393-2411, measured from pre_tgt_pos :2397 — the PRE-push
    would-be target) — returns the post-push (x, z).
    The CHASE-family exclusion push runs once per C frame; the settled state
    is its fixed point, iterated to convergence here (the game re-runs the
    push every frame, so the settled state IS the fixed point — the map
    converges geometrically, ~45 iterations worst-case in the corpus)."""
    rd = e["rd"]
    for _ in range(512):
        overlap, ang = vcFlipFromCamExclusionArea(pre_x, pre_z, hx, hz,
                                                  eye_yaw_deg, e["area"])
        if overlap <= 0.0:
            break
        # the MARGE arbitration (:2393-2411)
        if "VC_RD_MARGE_ROAD_F" in e.get("flags", ""):
            near = near_array(zones, hx, hz)
            best, best_d = None, float("inf")
            for n in near:
                if n["rd_type"] != e["rd_type"]:
                    continue
                if "VC_RD_MARGE_ROAD_F" not in n.get("flags", ""):
                    continue
                d, _, _ = vcGetXZSumDistFromLimArea(
                    pre_x, pre_z, n["rd"][0], n["rd"][1], n["rd"][2], n["rd"][3], True)
                if best_d >= d:
                    best, best_d = n, d
            if best is None:
                use_rd = _NULL_RD      # vcNullNearRoad (:2401, :19-28)
            elif best_d > 0.0:
                use_rd = rd            # the cur road (:2404-2405)
            else:
                use_rd = best["rd"]    # the containing road (:2395-2399)
        else:
            use_rd = rd                # (:2410)
        post_x = pre_x + overlap * sin_q12angle(ang)    # :2413-2414
        post_z = pre_z + overlap * cos_q12angle(ang)
        post_x, post_z = vcAdjustXzInLimAreaUsingMIN_IN_ROAD_DIST(post_x, post_z, use_rd)
        if abs(post_x - pre_x) < 1e-12 and abs(post_z - pre_z) < 1e-12:
            break
        pre_x, pre_z = post_x, post_z
    return pre_x, pre_z


def vcMakeFarWatchTgtPos(e, hx, hz, hy, eye_yaw_deg):
    """vc_main.c:1695-1786, the no-enemy branch (the at-rest state;
    nearest_enemy == NULL, so the enemy block at :1721-1781 is skipped):
    use_dist 2.8 TINY / 5.5 SMALL / 10.0 else (:1706-1717),
    watch_y = chara_pos.vy - Q12(0.8f) (:1719 — 0.8 m ABOVE the feet
    anchor in the Y-DOWN frame), watch = chara + use_dist*dir(eye)
    (:1783-1785)."""
    use_dist = {"VC_AREA_TINY": 2.8, "VC_AREA_SMALL": 5.5}.get(e["area"], 10.0)
    return (hx + use_dist * sin_q12angle(eye_yaw_deg),
            hy - 0.8,
            hz + use_dist * cos_q12angle(eye_yaw_deg))


def vcMakeNormalWatchTgtPos(e, cam, hx, hz, hy, eye_yaw_deg, bottom_y, top_y,
                            center_y):
    """vc_main.c:1418-1488 verbatim (both branches) + the W75 world-frame
    character-in-screen bias for CHASE/SETTLE (vcAdjCamOfsAngByCharaInScreen
    :2796-2844; VC_VISIBLE_CHARA_F set for exactly CHASE/SETTLE, :733-743).
    W86-b (audit B1): for cam_mv_type == VC_MV_SELF_VIEW the watch is
    vcMakeFarWatchTgtPos, NOT this function — vcAutoRenewalWatchTgtPosAnd-
    AngZ takes the `else { watch_tgt_pos = far_watch_pos; }` branch
    (vc_main.c:1404-1407); the head-look mix (vcMixSelfViewEffectToWatch-
    TgtPos, effect rate Q8(16.0f)=1.0 when the camera is within 0.5 m of
    the head and no enemy is within 4 m — true for the zone-declared
    SELF_VIEW roads whose eye sits AT the head) then re-aims onto the
    live head-bone ray, animation-state-dependent; the pre-mix far-watch
    pos is the deterministic settled anchor."""
    mv = e["cam_mv_type"]
    area = e["area"]
    if mv == "VC_MV_SELF_VIEW":
        return vcMakeFarWatchTgtPos(e, hx, hz, hy, eye_yaw_deg)
    if mv == "VC_MV_FIX_ANG":
        # :1431-1441: vwAngleToVector(ang, r=Q12(0.25)) then Q8_TO_Q12(x16)
        # in the caller = a 4 m ray along (fix_ang_x pitch, fix_ang_y yaw)
        r = 4.0
        entou = r * cos_q12angle(e["fix_ang_x"])        # vw_calc.c:855
        vy = -r * sin_q12angle(e["fix_ang_x"])          # :856
        vx = entou * sin_q12angle(e["fix_ang_y"])       # :857
        vz = entou * cos_q12angle(e["fix_ang_y"])       # :858
        return (cam[0] + vx, cam[1] + vy, cam[2] + vz)
    # the circle logic (:1441-1487)
    c2c = vwRet3DLength(hx - cam[0], 0.0, hz - cam[2])  # :1444-1446
    if area in ("VC_AREA_TINY", "VC_AREA_SMALL"):
        r, r_ext = 1.0, 3.0                             # :1450-1458
    else:
        r, r_ext = 2.5, 5.5                             # :1460-1463
    tdist = 0.0
    if mv in ("VC_MV_CHASE", "VC_MV_THROUGH_DOOR") and c2c < (r + r_ext):
        tdist = (r + r_ext) - c2c                       # :1474-1481
    cam2chr = math.degrees(math.atan2(hx - cam[0], hz - cam[2]))  # :1794
    wx = hx + tdist * sin_q12angle(cam2chr) + r * sin_q12angle(eye_yaw_deg)  # :1796-1797
    wz = hz + tdist * cos_q12angle(cam2chr) + r * cos_q12angle(eye_yaw_deg)  # :1798-1799
    watch_y = bottom_y + e["ofs_watch_hy"]               # :1484
    wy = center_y if mv == "VC_MV_SELF_VIEW" else watch_y   # :1805-1815
    watch = (wx, wy, wz)
    if mv in ("VC_MV_CHASE", "VC_MV_SETTLE"):
        # the W75 bias re-expressed as a 4 m ray (the documented convention)
        fp, fyaw = _chara_in_screen_bias(cam, watch, (hx, hz), bottom_y, top_y)
        rr = 4.0
        return (cam[0] + rr * math.cos(fp) * math.sin(fyaw),
                cam[1] - rr * math.sin(fp),
                cam[2] + rr * math.cos(fp) * math.cos(fyaw))
    return watch


_SCR_WX = math.atan2(320.0, 224.0) / 2.0   # vc_main.c:823 (ratan2 >> 1)
_SCR_WY = math.atan2(224.0, 224.0) / 2.0   # vc_main.c:824


def _vec_angle(dx, dy, dz):
    """vwVectorToAngle (vw_calc.c:861-876)."""
    return (math.atan2(-dy, math.hypot(dx, dz)), math.atan2(dx, dz))


def _norm_pi(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _chara_in_screen_bias(cam, watch, chara_xz, bottom_y, top_y):
    """vc_main.c:2796-2844 verbatim, world-frame realization (exact for the
    CHASE identity base; the documented approximation for SETTLE)."""
    wp, wy = _vec_angle(watch[0] - cam[0], watch[1] - cam[1], watch[2] - cam[2])
    bp, by = _vec_angle(chara_xz[0] - cam[0], bottom_y - cam[1], chara_xz[1] - cam[2])
    tp, ty = _vec_angle(chara_xz[0] - cam[0], top_y - cam[1], chara_xz[1] - cam[2])
    ofs_y = _norm_pi(ty - wy)
    bottom_x = _norm_pi(bp - wp)
    top_x = _norm_pi(tp - wp)
    adj_y = (ofs_y - _SCR_WX if ofs_y > _SCR_WX else
             (_SCR_WX + ofs_y if -_SCR_WX > ofs_y else 0.0))       # :2810-2812
    var_a1 = (0.0 if bottom_x >= -_SCR_WY else bottom_x + _SCR_WY)  # :2821-2822
    if _SCR_WY < top_x - var_a1:                                    # :2824-2827
        var_a1 = top_x - _SCR_WY
    adj_x = max(-math.radians(30.0), min(math.radians(30.0), var_a1))  # :2829-2840
    return wp + adj_x, wy + adj_y                                    # :2842-2843


# ---------------------------------------------------------------------------
# the settled camera, fresh
# ---------------------------------------------------------------------------

def settled(zones, e, hx, hz, eye_yaw_deg, hy=0.0, side=+1, head_h=1.75,
            self_view_on=False):
    """The settled camera for ONE zone at ONE spot (decomp frame, Y-DOWN).
    eye_yaw_deg: Harry's facing. Returns (eye, watch) or None."""
    top_y = hy - 1.7
    bottom_y = hy
    center_y = (bottom_y + top_y) / 2.0
    mv = e["cam_mv_type"]
    if mv == "VC_MV_THROUGH_DOOR":
        return None
    if mv == "VC_MV_SELF_VIEW":
        eye = vcMakeIdealCamPosByHeadPos(e, hx, hz, hy, eye_yaw_deg,
                                         hy - head_h, self_view_on)
    elif mv == "VC_MV_FIX_ANG":
        eye = vcMakeIdealCamPosForFixAngCam(e, hx, hz, hy, eye_yaw_deg)
        d_raw = vwRet3DLength(eye[0] - hx, 0.0, eye[2] - hz)
        eye = (eye[0], vcAdjTgtMvVecYByCurNearRoad(e, hy, d_raw, top_y), eye[2])
    else:   # CHASE / SETTLE road family
        eye = vcMakeIdealCamPosUseVC_ROAD_DATA(e, hx, hz, hy, eye_yaw_deg,
                                               top_y, side)
        if mv == "VC_MV_CHASE" and "VC_RD_NO_FRONT_FLIP_F" not in e.get("flags", ""):
            eye_x, eye_z = vcCamTgtMvVecIsFlipedFromCharaFront(
                zones, e, hx, hz, eye_yaw_deg, eye[0], eye[2])
            d_raw = vwRet3DLength(eye_x - hx, 0.0, eye_z - hz)
            # tgt_y = the maker's ideal vy (vc_main.c:2354: cam_tgt.vy +
            # tgt_mv_vec->vy == ideal->vy, the flip leaves vy untouched,
            # vcMakeBasicCamTgtMvVec:2287) — the :2174 CLAMP order again
            iy2 = top_y - 0.4
            iy2 = (e["lim_rd_min_hy"] if iy2 < e["lim_rd_min_hy"] else
                   (e["lim_rd_max_hy"] if iy2 > e["lim_rd_max_hy"] else iy2))
            eye = (eye_x, vcAdjTgtMvVecYByCurNearRoad(e, iy2, d_raw, top_y),
                   eye_z)
    watch = vcMakeNormalWatchTgtPos(e, eye, hx, hz, hy, eye_yaw_deg,
                                    bottom_y, top_y, center_y)
    return eye, watch


# ---------------------------------------------------------------------------
# the GLB reader + the shipped-record audit
# ---------------------------------------------------------------------------

def read_glb_cameras(path):
    d = open(path, "rb").read()
    off = 12
    js = None
    while off < len(d):
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        off += 8
        if ctype == 0x4E4F534A:
            js = json.loads(d[off:off + clen])
            break
        off += clen
    if js is None:
        return None
    return (js.get("scenes") or [{}])[0].get("extras", {}).get("SH1X", {}).get("cameras")


def facing_policy(e):
    """The documented W70 emission policy facing (see camera_roads.derive_
    zone_camera._at): FIX_ANG walks into the view; the road family walks the
    road long axis (rd extent; a point rd falls back on the sw extent)."""
    if e["cam_mv_type"] == "VC_MV_FIX_ANG":
        return e["fix_ang_y"] % 360.0
    rx = e["rd"][1] - e["rd"][0]
    rz = e["rd"][3] - e["rd"][2]
    if rx == 0.0 and rz == 0.0:
        rx = e["sw"][1] - e["sw"][0]
        rz = e["sw"][3] - e["sw"][2]
    return 90.0 if rx >= rz else 0.0


def audit_shipped(root):
    dirs = [os.path.join(root, "glbs_v33"), os.path.join(root, "glbs_anim")]
    bad = []
    n_rec = n_fix = n_zone = n_iso = 0
    iso_rooms = []
    for dd in dirs:
        if not os.path.isdir(dd):
            continue
        for fn in sorted(os.listdir(dd)):
            if not fn.endswith(".glb"):
                continue
            cams = read_glb_cameras(os.path.join(dd, fn))
            if not cams:
                continue
            zones = cams.get("zones") or []
            for kind in ("fixedAngles", "zoneCameras"):
                for rec in cams.get(kind) or []:
                    n_rec += 1
                    if kind == "fixedAngles":
                        n_fix += 1
                    else:
                        n_zone += 1
                    if rec.get("isolated"):
                        n_iso += 1
                        iso_rooms.append((fn, kind, rec.get("zone")))
                    zi = rec["zone"]
                    e = zones[zi]
                    spot = rec["spot"]
                    hx, hz = spot[0], -spot[1]     # GLB (x,-z) -> decomp
                    yaw = facing_policy(e)
                    use_zones = [e] if rec.get("isolated") else zones
                    r = settled(use_zones, e, hx, hz, yaw)
                    if r is None:
                        bad.append((fn, kind, zi, "no-math", None, None))
                        continue
                    eye, watch = r
                    # decomp -> GLB (x,-y,-z)
                    eye_g = (eye[0], -eye[1], -eye[2])
                    watch_g = (watch[0], -watch[1], -watch[2])
                    for field, mine, shp in (("eye", eye_g, rec["eye"]),
                                             ("watch", watch_g, rec["watch"])):
                        for k, name in enumerate("xyz"):
                            dm = abs(mine[k] - shp[k])
                            if dm > TOL_M:
                                bad.append((fn, kind, zi, f"{field}{name}",
                                            shp[k], round(mine[k], 6)))
                    if abs(FOV - rec["fovDeg"]) > TOL_DEG:
                        bad.append((fn, kind, zi, "fovDeg", rec["fovDeg"],
                                    round(FOV, 6)))
    return bad, n_rec, n_fix, n_zone, n_iso, iso_rooms


# ---------------------------------------------------------------------------
# the whole-table differential vs camera_roads.settled_camera
# ---------------------------------------------------------------------------

def audit_differential(root):
    """At every zone's sw-center spot, run BOTH derivations of the WINNER's
    camera (the tool's settled_camera derives whichever zone wins the spot;
    my fresh port derives my own fresh winner) and compare. First checks the
    SELECTIONS agree (my fresh EVENT->ROAD->EFFECT pick vs the tool's
    select_road) — a winner disagreement is its own bug class."""
    import importlib.util as ilu
    p = os.path.join(root, "tools", "camera_roads.py")
    spec = ilu.spec_from_file_location("camera_roads", p)
    cr = ilu.module_from_spec(spec)
    spec.loader.exec_module(cr)
    table = json.load(open(os.path.join(root, "tools", "camera_paths_table.json")))
    diffs = []
    sel_diffs = []
    n_zones = n_fix = n_none = 0
    self_view_diffs = []
    for ov in sorted(table["overlays"]):
        zones = [z for z in table["overlays"][ov]["zones"] if not z.get("end")]
        for i, e in enumerate(zones):
            if e["cam_mv_type"] == "VC_MV_THROUGH_DOOR":
                continue
            n_zones += 1
            if e["cam_mv_type"] == "VC_MV_FIX_ANG":
                n_fix += 1
            sw = e["sw"]
            # normalise an inverted rect for the scan (the W77 D2 note) —
            # the shipped policy scans min..max
            sx0, sx1 = min(sw[0], sw[1]), max(sw[0], sw[1])
            sz0, sz1 = min(sw[2], sw[3]), max(sw[2], sw[3])
            spot = ((sx0 + sx1) / 2.0, (sz0 + sz1) / 2.0)
            yaw = facing_policy(e)
            # the tool at IDENTICAL inputs (its GLB coord interface:
            # pos (x, -hy, -z), face (x + sin, -(z + cos)))
            fx = spot[0] + math.sin(math.radians(yaw))
            fz = spot[1] + math.cos(math.radians(yaw))
            theirs = cr.settled_camera(zones, (spot[0], 0.0, -spot[1]),
                                       (fx, -fz), side=+1)
            # my fresh selection at the same spot
            w_mine, _ = vcGetBestNewCurNearRoad(zones, spot[0], spot[1])
            w_tool, _ = cr.select_road(zones, spot[0], spot[1], False)
            if w_mine is not w_tool:
                sel_diffs.append((ov, i, "zone" if w_tool is None else
                                  str(zones.index(w_tool)),
                                  "None" if w_mine is None else
                                  str(zones.index(w_mine))))
            if theirs is None or "error" in theirs or w_mine is None:
                n_none += 1
                continue
            mine = settled(zones, w_mine, spot[0], spot[1], yaw)
            if mine is None:
                n_none += 1
                continue
            eye_g = (mine[0][0], -mine[0][1], -mine[0][2])
            wat_g = (mine[1][0], -mine[1][1], -mine[1][2])
            for field, a, b in (("eye", eye_g, theirs["cam_glb"]),
                                ("watch", wat_g, theirs["watch_glb"])):
                for k, name in enumerate("xyz"):
                    dd = abs(a[k] - b[k])
                    if dd > TOL_M:
                        diffs.append((ov, i, e["cam_mv_type"], field + name,
                                      round(b[k], 4), round(a[k], 6),
                                      round(dd, 6)))
            if e["cam_mv_type"] == "VC_MV_SELF_VIEW":
                # quantify the +140 vs +170 branch delta on the 4 roads
                on = settled(zones, e, spot[0], spot[1], yaw, self_view_on=True)
                if on:
                    off = settled(zones, e, spot[0], spot[1], yaw,
                                  self_view_on=False)
                    if off:
                        self_view_diffs.append(
                            (ov, i, round(math.dist(off[0], on[0]), 4)))
    return diffs, sel_diffs, n_zones, n_fix, n_none, self_view_diffs


# ---------------------------------------------------------------------------
# Part C: the camera_paths_table.json fixedAngles layer (ALL 591 FIX_ANG
# zones — the standalone-table view, derive_zone_camera at the sw center /
# the 5x5 fallback spot / the isolated fallback)
# ---------------------------------------------------------------------------

def audit_table_fixedangles(root):
    table = json.load(open(os.path.join(root, "tools", "camera_paths_table.json")))
    bad = []
    n = n_iso = 0
    for ov in sorted(table["overlays"]):
        o = table["overlays"][ov]
        zones = o["zones"]
        for rec in o.get("fixedAngles") or []:
            n += 1
            e = zones[rec["zone"]]
            hx, hz = rec["spot"][0], -rec["spot"][1]
            yaw = facing_policy(e)
            iso = bool(rec.get("isolated"))
            if iso:
                n_iso += 1
            use_zones = [e] if iso else zones
            r = settled(use_zones, e, hx, hz, yaw)
            if r is None:
                bad.append((ov, rec["zone"], "no-math", None, None))
                continue
            eye, watch = r
            eye_g = (eye[0], -eye[1], -eye[2])
            watch_g = (watch[0], -watch[1], -watch[2])
            for field, mine, shp in (("eye", eye_g, rec["eye"]),
                                     ("watch", watch_g, rec["watch"])):
                for k, name in enumerate("xyz"):
                    dm = abs(mine[k] - shp[k])
                    if dm > TOL_M:
                        bad.append((ov, rec["zone"], f"{field}{name}",
                                    shp[k], round(mine[k], 6)))
    return bad, n, n_iso


def main():
    print(f"repo root: {ROOT}")
    bad, n_rec, n_fix, n_zone, n_iso, iso_rooms = audit_shipped(ROOT)
    print(f"\n== A. shipped-record audit (glbs_v33 + glbs_anim) ==")
    print(f"records audited: {n_rec} (fixedAngles {n_fix}, zoneCameras {n_zone})")
    print(f"isolated:true records: {n_iso} {iso_rooms[:8]}")
    if bad:
        print(f"MISMATCHES > {TOL_M} m / {TOL_DEG} deg: {len(bad)}")
        seen = set()
        for row in bad[:60]:
            key = (row[0], row[1], row[2], row[3])
            if key in seen:
                continue
            seen.add(key)
            print("  ", row)
    else:
        print(f"  ALL {n_rec} SHIPPED RECORDS MATCH the fresh C port "
              f"(< {TOL_M} m, < {TOL_DEG} deg)")

    diffs, sel_diffs, n_zones, n_fixz, n_none, sv = audit_differential(ROOT)
    print(f"\n== B. whole-table differential vs camera_roads.settled_camera ==")
    print(f"spots derived: {n_zones} (FIX_ANG zones {n_fixz}; skipped/no-math {n_none})")
    if sel_diffs:
        print(f"SELECTION DISAGREEMENTS: {len(sel_diffs)}")
        for row in sel_diffs[:20]:
            print("  ", row)
    else:
        print("  fresh-pick selections agree on all spots")
    if diffs:
        print(f"CAMERA MISMATCHES: {len(diffs)}")
        shown = 0
        for row in diffs:
            if shown >= 40:
                print(f"   ... {len(diffs) - shown} more")
                break
            print("  ", row)
            shown += 1
    else:
        print("  ALL winner cameras match the tool at identical inputs")

    if sv:
        print(f"\nSELF_VIEW +140/on vs +170/off branch deltas (eye move, m): {sv}")

    badc, nc, nisoc = audit_table_fixedangles(ROOT)
    print(f"\n== C. camera_paths_table.json fixedAngles (all FIX_ANG zones) ==")
    print(f"records audited: {nc} (isolated {nisoc})")
    if badc:
        print(f"MISMATCHES: {len(badc)}")
        for row in badc[:20]:
            print("  ", row)
    else:
        print("  ALL 591 table fixedAngles match the fresh C port")

    ok = (not bad and not diffs and not sel_diffs and not badc)
    print("\nVERDICT:", "PASS — the settled math layer is a faithful C port"
          if ok else "FAIL — see the tables above")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
