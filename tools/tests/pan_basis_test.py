#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pan_basis_test.py — W171: the stereo-pan BASIS staging gate.

THE BUG (worklog honest-remainder, pre-W171): Vc_StereoBalanceGet's port
twin could never pan in production. sh1_audio_sfx_listener_view() (the
setter for the view matrix's first column, g_sfxViewCol) had NO caller
outside the FOGPOC_SFXVIEW test knob, so sfx_stereo_balance_get() always
took the mono default (balance 0) and every positional SFX — the 28
Sfx_WithFlagsPlay cutscene rows and Sfx_WithFlagsAndPitchPlay alike —
played dead-center regardless of camera orientation.

THE LAW (silent-hill-decomp, cited at each check):
  Vc_StereoBalanceGet            vc_util.c:361-388 (0x80040A64)
    mono config -> 0 (:371-374); offset = pos - camPos Q12_TO_Q6
    (:377-380); VectorNormal; Vw_CoordHierarchyMatrixCompute(
    vwGetViewCoord()) (:384); Math_MultiplyMatrix first-column dot
    >> 17 (math.h:137-140); CLAMP(-127, 127) (:386).
  The view coord is pushed by vcSetDataToVwSystem's
  vwSetViewInfoDirectMatrix — vc_main.c:2904 (bone lookAtMat) / :2926
  (self-view noise) / :2930 (cam_mat) — inside vcExecCamera
  (vc_main.c:357), called from vcMoveAndSetCamera (vc_util.c:149).
  FRAME ORDER: the map-event driver (which fires Sfx_WithFlagsPlay,
  sfx.c:151-204 -> Sd_SfxPlay balance arg) runs BEFORE
  vcMoveAndSetCamera in GameState_InGame_Update — the sysstate funcs
  above game_sys_states.c:151 — so a fire pans by LAST tick's view
  matrix. The port stages at the twin moments: vc_set_data_to_vw_system
  (sh1_vcam.c; gameplay --vcam + --cutscene-dynamics + bone shots) and
  the W80 cutscene compose (sh1_playback_selfview.c; the GLB right axis
  unreflected (x,-y,-z) back to the engine first column).

THE FIXTURE (fully synthetic, mirrors sfx_dispatch_test.py's room GLB):
one triangle + SH1X.audio embedding the TRACKED input/SND/MAP000.VAB.
LOCKER.DMS's positional rows 1436 (type 2 prog 0 note 57) and 1364
(type 2 prog 3 note 50) voice on that bank, so the dispatch tone lines
print keyon gains — balance 0 (mono) vs balance != 0 (one channel cut,
sd_call.c:437/:441) is directly observable in the shipped binary's log.

MEASURED (this gate's frozen values, MAP000.VAB + LOCKER.DMS tracked):
  mono twin (pre-W171 HEAD, balance identically 0):
    tone 9 (1364) gain 0.954 ; tone 2 (1436) gain 0.180
  W171 (both the W80 compose and --cutscene-dynamics paths):
    tone 9 gain 0.840 ; tone 2 gain 0.102   (deterministic, both modes)

CHECKS:
  1. SOURCE: the staging calls exist at the two push points
     (vc_set_data_to_vw_system stages view_mat.m[*][0]; the W80 compose
     stages the unreflected quat X axis) and the setter stays in the
     audio header (the W136-T3 surface spu_laws_test.py gates).
  2. E2E W80: --cutscene LOCKER.DMS traces Sfx_WithFlagsPlay(1436/1364)
     and the tone gains equal the measured panned values (and are
     strictly below the mono twin's).
  3. E2E DYNAMICS: --cutscene-dynamics reaches the same gains via the
     vc_set_data_to_vw_system staging point.

Usage: python3 -I pan_basis_test.py     (BIN: $FOGPOC_BIN or ./fog_poc)
Exit 0 PASS / 1 FAIL. SKIP (0) when the binary or tracked inputs absent.
"""
import base64
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("FOGPOC_BIN") or os.path.join(REPO, "fog_poc")
BANK = os.path.join(REPO, "input", "SND", "MAP000.VAB")
DMS = os.path.join(REPO, "input", "anim", "LOCKER.DMS")

# measured on the tracked bank/DMS (see the header): pre-W171 mono twin
# vs the W171 panned values (W80 compose == dynamics on this cutscene)
MONO = {"tone 9": 0.954, "tone 2": 0.180}
PANNED = {"tone 9": 0.840, "tone 2": 0.102}


def make_glb(obj, bin_bytes):
    j = json.dumps(obj, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    b = bin_bytes + b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(b)
    out = b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j
    out += struct.pack("<I", len(b)) + b"BIN\0" + b
    return out


def make_room_glb(vab_bytes):
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    obj = {
        "scene": 0,
        "scenes": [{"nodes": [0], "extras": {"SH1X": {"audio": {
            "src": {"vab": "MAP000.VAB"}, "bed": [], "events": [],
            "vab": {"vabBytes": base64.b64encode(vab_bytes).decode()},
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


def text_of(path):
    with open(path, "r", errors="replace") as f:
        return f.read()


def run_cutscene(glb, tmp, extra):
    env = dict(os.environ)
    env["FOGPOC_VERBOSE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    p = subprocess.run(
        [BIN, "--glb", glb, "--cutscene", "LOCKER.DMS",
         "--shot", "t=60,file=s.png", "--out", tmp] + extra,
        cwd=REPO, capture_output=True, text=True, env=env, timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def tone_gains(log):
    out = {}
    for m in re.finditer(r"\[sfx\]\s+(tone \d+):.*gain ([\d.]+)", log):
        out[m.group(1)] = float(m.group(2))
    return out


def main():
    if not os.path.isfile(BIN):
        print(f"SKIP: {BIN} not built (make first)")
        return 0
    if not (os.path.isfile(BANK) and os.path.isfile(DMS)):
        print("SKIP: tracked MAP000.VAB / LOCKER.DMS absent")
        return 0
    print("=" * 72)
    print("W171 PAN BASIS TEST (Vc_StereoBalanceGet staging, vc_util.c:361-388)")
    print("=" * 72)
    fails = 0

    def gate(name, ok, detail=""):
        nonlocal fails
        print(f"  {'PASS' if ok else 'FAIL'}  {name}"
              + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            fails += 1

    # ---- 1. SOURCE: the staging points --------------------------------
    vcam = text_of(os.path.join(REPO, "src/sh1_vcam.c"))
    selfview = text_of(os.path.join(REPO, "src/sh1_playback_selfview.c"))
    hdr = text_of(os.path.join(REPO, "src/sh1_audio_sfx.h"))
    m = re.search(r"vc_set_data_to_vw_system\(VcWork \*w_p.*?\n\}", vcam, re.S)
    body = m.group(0) if m else ""
    gate("vc_set_data_to_vw_system stages the pushed view matrix's first "
         "column (vc_main.c:2904/:2926/:2930 twin)",
         "sh1_audio_sfx_listener_view((double)w_p->view_mat.m[0][0]" in body
         and "w_p->view_mat.m[1][0]" in body
         and "w_p->view_mat.m[2][0]" in body)
    gate("the W80 cutscene compose stages the unreflected right axis "
         "(clk_engine_lookat_quat step 5 twin)",
         "sh1_audio_sfx_listener_view((double)X.x, (double)-X.y," in selfview)
    gate("the setter surface stays in the audio header (W136-T3)",
         "void sh1_audio_sfx_listener_view" in hdr)

    # ---- 2/3. E2E: LOCKER positional fires pan in both compose paths --
    with tempfile.TemporaryDirectory(prefix="w171pan_") as tmp:
        glb = os.path.join(tmp, "room.glb")
        with open(glb, "wb") as f:
            f.write(make_room_glb(open(BANK, "rb").read()))
        for tag, extra in (("W80 compose", []),
                           ("--cutscene-dynamics (vc_set_data staging)",
                            ["--cutscene-dynamics"])):
            rc, log = run_cutscene(glb, tmp, extra)
            gains = tone_gains(log)
            gate(f"{tag}: the positional fires trace "
                 "(Sfx_WithFlagsPlay 1436 + 1364)",
                 rc == 0 and "Sfx_WithFlagsPlay(1436" in log
                 and "Sfx_WithFlagsPlay(1364" in log)
            for tone, want in PANNED.items():
                got = gains.get(tone)
                gate(f"{tag}: {tone} gain {want} (mono twin {MONO[tone]}; "
                     "balance != 0 cuts one channel, sd_call.c:437/:441)",
                     got is not None and abs(got - want) < 0.005
                     and got < MONO[tone],
                     f"got {got}; tone lines present: {sorted(gains)}")
    print("=" * 72)
    if fails:
        print(f"FAIL — {fails} gate(s)")
        return 1
    print("ALL PASS — pan basis staged (W171)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
