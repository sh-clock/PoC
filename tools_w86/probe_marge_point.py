#!/usr/bin/env python3
"""probe_marge_point.py — W86-b: does the MARGE arbitration measurement point
(pre_tgt_pos = the current pre-push camera, vc_main.c:2397 `&pre_tgt_pos`)
vs the pushed point (the tool's current (nx, nz)) ever pick a different
clamp road / change the settled camera?"""
import importlib.util as ilu
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
spec = ilu.spec_from_file_location("camera_roads", os.path.join(ROOT, "tools", "camera_roads.py"))
cr = ilu.module_from_spec(spec)
spec.loader.exec_module(cr)

table = json.load(open(os.path.join(ROOT, "tools", "camera_paths_table.json")))

def push_with_point(zones, road, hx, hz, eye_yaw, area, measure_at_pre):
    """The tool's exclusion push, with the MARGE arbitration measured either
    at the pre-push position (the C's pre_tgt_pos, vc_main.c:2397) or at the
    pushed point (the tool's current behavior)."""
    camx, camz = None, None  # set by caller via maker; we replicate settled_camera's road branch
    # replicate the road-maker ideal first
    base = cr._norm360(eye_yaw + 180.0)
    ang = cr._norm360(base + 1 * cr.ANGLE_DELTA_RANGE)
    dflt = cr.AREA_DEFAULT_CAM_DIST.get(area, 2.5)
    tx, tz = cr.vc_adjust_xz_in_lim_area(hx, hz, road["rd"])
    bmin, bmax = cr.AREA_BLEND.get(area, (2.0, 5.0))
    y = 0.0
    hy = 0.0
    top_y = hy - 1.7
    iy = top_y - 0.4
    iy = (road["lim_rd_min_hy"] if iy < road["lim_rd_min_hy"] else
          (road["lim_rd_max_hy"] if iy > road["lim_rd_max_hy"] else iy))
    for _ in range(64):
        dy = max(0.0, abs(y - hy) - 1.5)
        hd = math.sqrt((tx - hx) ** 2 + dy * dy + (tz - hz) ** 2)
        if bmax >= hd:
            final = dflt + (0.4 - dflt) * (hd - bmin) / (bmax - bmin) if bmin < hd else dflt
        else:
            final = 0.4
        cx = hx + final * math.sin(cr._rad(ang))
        cz = hz + final * math.cos(cr._rad(ang))
        camx, camz = cr.vc_adjust_xz_in_lim_area(cx, cz, road["rd"])
        d_raw = math.hypot(camx - hx, camz - hz)
        y_new = cr._adj_tgt_y(road, iy, d_raw, top_y)
        if abs(y_new - y) < 1e-9:
            y = y_new
            break
        y = y_new
    merge = "VC_RD_MARGE_ROAD_F" in road.get("flags", "")
    cands = cr._marge_candidates(zones, road, hx, hz) if merge else None
    base_r = {"VC_AREA_SMALL": 1.0, "VC_AREA_WIDE": 1.0, "VC_AREA_TINY": 0.7}.get(area, 0.7)
    for _ in range(512):
        tgt_ang = math.atan2(camx - hx, camz - hz)
        rel = abs(cr._norm_pi(tgt_ang - cr._rad(eye_yaw)))
        desired = base_r * cr._oresen(cr._EXCL_R_ARY, rel, 0.0, math.pi)
        d_now = math.hypot(camx - hx, camz - hz)
        if d_now >= desired:
            break
        nx = hx + desired * math.sin(tgt_ang)
        nz = hz + desired * math.cos(tgt_ang)
        if merge:
            ax, az = (camx, camz) if measure_at_pre else (nx, nz)
            use_rd = cr._marge_clamp_road(cands, road, ax, az)
        else:
            use_rd = road["rd"]
        nx, nz = cr.vc_adjust_xz_in_lim_area(nx, nz, use_rd)
        if abs(nx - camx) < 1e-12 and abs(nz - camz) < 1e-12:
            break
        camx, camz = nx, nz
    return camx, camz

n_marge = n_chase_marge = n_active = n_diff = 0
diffs = []
spots_checked = 0
for ov in sorted(table["overlays"]):
    o = table["overlays"][ov]
    zones = [z for z in o["zones"] if not z.get("end")]
    for i, e in enumerate(zones):
        if "VC_RD_MARGE_ROAD_F" not in e.get("flags", ""):
            continue
        n_marge += 1
        if e["cam_mv_type"] != "VC_MV_CHASE":
            continue
        if "VC_RD_NO_FRONT_FLIP_F" in e.get("flags", ""):
            continue
        n_chase_marge += 1
        # spots: the sw center + a 5x5 grid (the emission fallback policy)
        sw = e["sw"]
        sx0, sx1 = min(sw[0], sw[1]), max(sw[0], sw[1])
        sz0, sz1 = min(sw[2], sw[3]), max(sw[2], sw[3])
        # facing policy: road long axis
        rx = e["rd"][1] - e["rd"][0]
        rz = e["rd"][3] - e["rd"][2]
        if rx == 0.0 and rz == 0.0:
            rx = e["sw"][1] - e["sw"][0]
            rz = e["sw"][3] - e["sw"][2]
        yaw = 90.0 if rx >= rz else 0.0
        for a in range(5):
            for b in range(5):
                fx = sx0 + (sx1 - sx0) * (0.1 + 0.2 * a)
                fz = sz0 + (sz1 - sz0) * (0.1 + 0.2 * b)
                # zone must win the spot for its camera to matter
                w, _ = cr.select_road(zones, fx, fz, False)
                if w is not e:
                    continue
                spots_checked += 1
                # is the push even active there? quick check: d_now < desired
                pA = push_with_point(zones, e, fx, fz, yaw, e["area"], True)
                pB = push_with_point(zones, e, fx, fz, yaw, e["area"], False)
                if pA != pB:
                    n_diff += 1
                    diffs.append((ov, i, round(fx,2), round(fz,2), pA, pB))
print(f"MARGE roads total: {n_marge}; CHASE+MARGE(no NO_FRONT_FLIP): {n_chase_marge}")
print(f"winning spots probed (5x5+center policy): {spots_checked}")
print(f"arbitration-point divergences (pre vs pushed): {n_diff}")
for d in diffs[:12]:
    print("  ", d)
