#!/usr/bin/env python3
"""w194_r2_limup_gate.py — W194 (P2-1): the R2/self-view LIM_UP far-view clamp gate.

THE BUG THIS GATES (sh1_playback_selfview.c, the r2* family): the engine's
SELF_VIEW watch pipeline clamps the watch target's Y whenever the near road
carries VC_RD_LIM_UP_FAR_VIEW_F —

    vcExecCamera (vc_main.c:339) vcAutoRenewalWatchTgtPosAndAngZ   [the mix]
    vc_main.c:348-352  if ((cur_near_road.road_p->flags & VC_RD_LIM_UP_FAR_VIEW_F) &&
                              (road_p->cam_mv_type == VC_MV_CHASE ||
                               cur_cam_mv_type == VC_MV_SELF_VIEW))
                        vcAdjustWatchYLimitHighWhenFarView(&watch_tgt, &cam_pos,
                                                           geom_screen_dist)
    vc_main.c:355       vcRenewalCamMatAng                     [the angle dyn.]

-- vcAdjustWatchYLimitHighWhenFarView (vc_main.c:1817-1833, 0x800835E0):
    max_cam_ang_x = ratan2(cam_vy + Q12(5), Q12(13)) - ratan2(112, sy)
    dist          = vwRet3DLength(dx, 0, dz)
    cam_ang_x     = ratan2(cam_vy - watch_vy, dist)
    if (cam_ang_x > max_cam_ang_x) watch_vy = cam_vy - Q4((dist>>4)*sin/cos)

The r2 port had NO clamp anywhere in its watch pipeline (grep: the law lived
only in sh1_vcam.c's --vcam path, W128) — on the 52/99 flagged town roads
(camera_paths_table.json MAP0_S00/MAP2_S00 overlays) the self-view up-pan
was unclamped where the engine's is hard-capped below level.

WHAT THIS GATE DOES (the binary-driven boot-fixture class — every
old-code discriminator REBUILDS, the W187-AUD hazard rule):
  1. builds a minimal room GLB whose SH1X.cameras.zones carries ONE road
     covering the anchor, with the VC_RD_LIM_UP_FAR_VIEW_F flag set
     (FLAGGED) or stripped (CONTROL), plus a static line camdat track
     whose pose is the r2 anchor (the "camera-stands-in-for-player"
     model, sh1_playback_selfview.c's own doc);
  2. runs ./fog_poc --glb ... --camdat ... --r2shot t=2,pan=0,+7
     (pan UP — the class the clamp must kill) and t=2,pan=0,0 with
     FOGPOC_VERBOSE=1, parsing the [r2shot] "view angles" debug line;
  3. THE LAW: on the FLAGGED road both pans settle at the clamp cap
     max_cam_ang_x = ratan2(Q12(5) - camPos_y, Q12(13)) - ratan2(112, 224)
     (the PoC y-up mapping: engine cam_vy = -camPos[1]; the entry-tick
     WARP_WATCH snap and the steady tracker both aim at the CLAMPED
     target), recomputed INDEPENDENTLY here from the engine's q3_12
     lattice law (ratan2 = trunc(atan2/(2pi)*4096), the PoC's own
     boundary policy);
  4. THE SCOPE (the engine's gate): the CONTROL (unflagged) road does
     NOT clamp — the settled pitch is the free pan target (well above
     the cap); the difference between the two runs IS the clamp;
  5. THE DISCRIMINATOR (run with --old-code): on the UNFIXED tree the
     FLAGGED run must NOT settle at the cap (the gate FAILS there —
     proving this gate catches the bug it was written for).

usage: python3 tools/tests/w194_r2_limup_gate.py [--bin PATH] [--old-code]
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
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))

results = []
def check(name, ok, detail=""):
    results.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

# ---------------------------------------------------------------- helpers
def make_glb(obj, bin_bytes):
    j = json.dumps(obj, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    b = bin_bytes + b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(b)
    out = b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j
    out += struct.pack("<I", len(b)) + b"BIN\0" + b
    return out

def make_room_glb(flagged):
    """One triangle mesh + SH1X.cameras.zones with one road at the anchor.

    The road (the decomp camera_paths record form, sh1_scene.c's parser —
    sw/rd in the RIPPER's decoded metres, re-quantized onto the Q4 grid):
    a switch box x[5,15] z[-5,5] around the anchor (10, 1.5, 0) — glTF
    z is NEGATED into the engine frame, so the symmetric box reads the
    same. flags: VC_RD_LIM_UP_FAR_VIEW_F | VC_RD_MARGE_ROAD_F (the real
    town rows carry the pair) or stripped for the control.
    """
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    flags = "VC_RD_LIM_UP_FAR_VIEW_F|VC_RD_MARGE_ROAD_F" if flagged else "VC_RD_MARGE_ROAD_F"
    obj = {
        "scene": 0,
        "scenes": [{"nodes": [0], "extras": {"SH1X": {
            # the SH1X parse requires the header node (sh1_scene.c:1078
            # `if (!hdr) return;`) — an empty object carries the defaults
            "header": {},
            "cameras": {
            "fixedAngles": [], "zoneCameras": [],
            "zones": [
                {"sw": [5, 15, -5, 5], "rd": [5, 15, -5, 5],
                 "flags": flags, "area": "VC_AREA_WIDE",
                 "rd_type": "VC_RD_TYPE_ROAD",
                 "mv_y_type": "VC_MV_CHASE", "cam_mv_type": "VC_MV_CHASE",
                 "lim_rd_max_hy": 0, "lim_rd_min_hy": -8,
                 "ofs_watch_hy": 0,
                 "lens_flare": "LensFlareType_Default",
                 "fix_ang_x": 0, "fix_ang_y": 0, "end": 0},
            ],
        }}}}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
             "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2",
             "min": [0, 0], "max": [1, 1]},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36},
            {"buffer": 0, "byteOffset": 36, "byteLength": 24},
        ],
        "buffers": [{"byteLength": 60}],
        "asset": {"version": "2.0"},
    }
    return make_glb(obj, pos + uv)

def make_camdat():
    """A static LINE track at the anchor (10, 1.5, 0) — start==end holds
    the pose still; the r2 anchor = the track pose (the model's own doc)."""
    return {
        "version": 2,
        "models": [{
            "name": "room",
            "tracks": [{
                "type": "line", "name": "anchor", "enabled": True,
                "start": [10, 1.5, 0], "end": [10.000001, 1.5, 0.000001],
                "speedMS": 0.001, "lookAt": [10, 1.5, -10],
                "loopMode": "once", "lookMode": "point",
            }],
        }],
    }

def q12(x):  # the engine's TO_FIXED truncation, fixed_point.h:30-31
    v = x * 4096.0
    return int(v) if v >= 0 else -int(-v)  # (s32) cast truncates toward 0

def r2_ratan2(y, x):  # the PoC's boundary policy: trunc(atan2/(2pi)*4096), signed wrap
    if x == 0 and y == 0:
        return 0
    r = int(math.atan2(y, x) / (2.0 * math.pi) * 4096.0)
    return ((r << 20) & 0xFFFFFFFF) >> 20 if r >= 0 else -(((-r) << 20) & 0xFFFFFFFF) >> 20 if False else \
           (((r & 0xFFF) ^ 0x800) - 0x800)

VIEW_RE = re.compile(r"\[r2shot\] view angles: yaw ([+-][0-9.]+) pitch ([+-][0-9.]+) deg")

def run_r2shot(binpath, glb, camdat, pan, tmpdir, tag):
    glb_path = os.path.join(tmpdir, f"room_{tag}.glb")
    cd_path = os.path.join(tmpdir, "camdat.json")
    with open(glb_path, "wb") as f: f.write(glb)
    with open(cd_path, "w") as f: json.dump(camdat, f)
    env = dict(os.environ, FOGPOC_VERBOSE="1")
    png = os.path.join(tmpdir, f"out_{tag}.png")
    cmd = [binpath, "--glb", glb_path, "--camdat", cd_path,
           "--r2shot", f"t=2,pan={pan},file={png}"]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=tmpdir)
    m = VIEW_RE.search(p.stdout + p.stderr)
    if not m:
        return None, (p.stdout + p.stderr)
    return float(m.group(2)), (p.stdout + p.stderr)

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(REPO, "fog_poc"))
    ap.add_argument("--old-code", action="store_true",
                    help="expect the UNFIXED behavior (the discriminator run)")
    args = ap.parse_args()

    camdat = make_camdat()
    flagged = make_room_glb(True)
    control = make_room_glb(False)

    with tempfile.TemporaryDirectory() as tmp:
        # the law, recomputed independently (engine q3_12 lattice):
        #   anchor y 1.5 -> head[1] = Q12(1.5); the r2 camera y (tick 2+,
        #   the 0.18 m @140 deg + 0.07 below-head ideal):
        #   camPos[1] = Q12(1.5) - Q12(0.07) = 6144 - 286 = 5858
        #   sy = 224 (the standing carrier; the PoC zero-carrier folds to it)
        cam_y = q12(1.5) - q12(0.07)
        sy = 224
        max_q = r2_ratan2(q12(5.0) - cam_y, q12(13.0)) - r2_ratan2(112, sy)
        max_deg = max_q * 360.0 / 4096.0
        print(f"[law] camPos_y={cam_y} sy={sy} -> max_cam_ang_x = {max_q} q3_12 "
              f"({max_deg:+.3f} deg)")

        pitch_flag_up, out1 = run_r2shot(args.bin, flagged, camdat, "0,+7", tmp, "fu")
        pitch_flag_0,  out2 = run_r2shot(args.bin, flagged, camdat, "0,0",  tmp, "f0")
        pitch_ctl_up,  out3 = run_r2shot(args.bin, control, camdat, "0,+7", tmp, "cu")

        for nm, pv, o in (("flagged+pan-up", pitch_flag_up, out1),
                          ("flagged+pan-0",  pitch_flag_0,  out2),
                          ("control+pan-up", pitch_ctl_up,  out3)):
            if pv is None:
                check(f"run {nm} produced a view-angles line", False,
                      o[-400:])
        if any(p is None for p in (pitch_flag_up, pitch_flag_0, pitch_ctl_up)):
            return 1

        if args.old_code:
            # THE DISCRIMINATOR: the UNFIXED tree has no clamp — the
            # flagged pan-up run must NOT settle at the cap.
            check("OLD CODE: flagged+pan-up NOT at the cap (the bug present)",
                  pitch_flag_up > max_deg + 2.0,
                  f"settled {pitch_flag_up:+.2f} deg vs cap {max_deg:+.2f}")
        else:
            # THE LAW: on the flagged road BOTH pans settle at the cap
            # (the clamp binds — the up-pan target and the level target
            # both sit above it); tolerance 2 q3_12 (0.18 deg) for the
            # Q4-lattice ofs_y rounding inside the clamp.
            check("LAW: flagged+pan-up settles AT the clamp cap",
                  abs(pitch_flag_up - max_deg) <= 0.2,
                  f"settled {pitch_flag_up:+.2f} deg vs cap {max_deg:+.2f}")
            check("LAW: flagged+pan-0 settles AT the clamp cap",
                  abs(pitch_flag_0 - max_deg) <= 0.2,
                  f"settled {pitch_flag_0:+.2f} deg vs cap {max_deg:+.2f}")
            # THE SCOPE: the unflagged control road does NOT clamp — the
            # free pan-up target is far above the cap.
            check("SCOPE: control (unflagged) road pans freely (no clamp)",
                  pitch_ctl_up > max_deg + 5.0,
                  f"settled {pitch_ctl_up:+.2f} deg vs cap {max_deg:+.2f}")

    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS"
          + (f"; FAIL: {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
