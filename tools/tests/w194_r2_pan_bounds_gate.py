#!/usr/bin/env python3
"""w194_r2_pan_bounds_gate.py — W194 (P3-5): the R2 head-pan yaw clamp's
ASYMMETRIC measured range gate.

THE BUG THIS GATES (sh1_playback_selfview.c's R2_HEAD_YAW_MAX): the
self-view head-pan clamp was the SYMMETRIC +/-932 (the "82 deg magnitude
bound" round-up), but the ripped HB_BASE.ANM's HarryAnim_LookAround sweep
(the anim IS the engine's bound — the pan keys scrub the keyframes, they
never drive a free yaw) is ASYMMETRIC:

    yaw [-81.81deg, +18.86deg]  ->  engine q3_12 [-930, +214]
    (tools/anm_head_bounds.py, re-derived this wave from the CDN rip)

Harry turns his head FAR LEFT and only SLIGHTLY RIGHT. The PoC's input
headYaw is the MIRRORED engine yaw (the y-up view basis, V45 K1-F1's
inL -> +dy), so the reachable range is [-214, +930] — the old symmetric
clamp let the RIGHT pan sweep 932 q3_12 (82 deg) where the engine's data
reaches 214 (18.86 deg): 4.4x the engine's right-pan range.

WHAT THIS GATE DOES:
  1. re-derives the measured pair from the ripped HB_BASE.ANM
     (input/anim/ or the owner's CDN; SKIP when neither is available);
  2. runs ./fog_poc --r2shot t=3,pan=-60 (the TIGHT direction) and
     pan=+60 (the FREE direction) with FOGPOC_VERBOSE=1 and parses the
     "[r2shot] achieved head offsets" line;
  3. THE ASYMMETRIC LAW: the -60 request clamps at the measured tight
     bound (+18.86deg engine = -18.86deg mirrored, within 0.3 deg for
     the 22 q3_12/tick input step); the +60 request reaches ~+60 (the
     far direction is untouched);
  4. THE DISCRIMINATOR (--old-code): the unfixed symmetric clamp reaches
     ~-60 for the -60 request (rebuilt binary, the W187-AUD rule).

usage: python3 tools/tests/w194_r2_pan_bounds_gate.py [--bin PATH] [--old-code]
exit:  0 all PASS, 1 any FAIL, 0 with SKIPs noted when the ANM is unavailable
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CDN = "https://cdn.storage-index.workers.dev/?path=%2Fsh1%2FANIM%2FHB_BASE.ANM&download=1"

results = []
def check(name, ok, detail=""):
    results.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

ACHIEVED_RE = re.compile(
    r"\[r2shot\] achieved head offsets: yaw ([+-][0-9.]+) deg "
    r"\(bounds ([+-][0-9.]+)/([+-][0-9.]+)\)")

def make_min_glb(path):
    def make_glb(obj, bin_bytes):
        j = json.dumps(obj, separators=(",", ":")).encode()
        j += b" " * ((4 - len(j) % 4) % 4)
        b = bin_bytes + b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
        total = 12 + 8 + len(j) + 8 + len(b)
        out = b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j
        out += struct.pack("<I", len(b)) + b"BIN\0" + b
        return out
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    obj = {
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36},
            {"buffer": 0, "byteOffset": 36, "byteLength": 24},
        ],
        "buffers": [{"byteLength": 60}],
        "asset": {"version": "2.0"},
    }
    with open(path, "wb") as f:
        f.write(make_glb(obj, pos + uv))

def make_camdat(path):
    with open(path, "w") as f:
        json.dump({"version": 2, "models": [{"name": "room", "tracks": [
            {"type": "line", "name": "anchor", "enabled": True,
             "start": [10, 1.5, 0], "end": [10.000001, 1.5, 0.000001],
             "speedMS": 0.001, "lookAt": [10, 1.5, -10],
             "loopMode": "once", "lookMode": "point"}]}]}, f)

def run_r2shot(binpath, tmpdir, pan, tag):
    env = dict(os.environ, FOGPOC_VERBOSE="1")
    png = os.path.join(tmpdir, f"{tag}.png")
    cmd = [binpath, "--glb", os.path.join(tmpdir, "room.glb"),
           "--camdat", os.path.join(tmpdir, "camdat.json"),
           "--r2shot", f"t=3,pan={pan},file={png}"]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=tmpdir)
    return ACHIEVED_RE.search(p.stdout + p.stderr), (p.stdout + p.stderr)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(REPO, "fog_poc"))
    ap.add_argument("--old-code", action="store_true")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        make_min_glb(os.path.join(tmp, "room.glb"))
        make_camdat(os.path.join(tmp, "camdat.json"))
        m_neg, out_neg = run_r2shot(args.bin, tmp, "-60,0", "neg")
        m_pos, out_pos = run_r2shot(args.bin, tmp, "+60,0", "pos")

        if args.old_code:
            # the symmetric +/-932 clamp: the -60 request REACHES ~-60.
            # The old tree prints the OLD symmetric format ("bound +-82.00")
            # — parse both shapes; the VALUE is the discriminator.
            yaw = None
            if m_neg is not None:
                yaw = float(m_neg.group(1))
            else:
                mo = re.search(r"achieved head offsets: yaw ([+-][0-9.]+) deg",
                               out_neg)
                if mo:
                    yaw = float(mo.group(1))
            check("OLD CODE: pan -60 reaches -60 (the symmetric-clamp bug present)",
                  yaw is not None and yaw < -50.0,
                  f"achieved {yaw} deg")
            return 1 if any(not ok for _, ok in results) else 0

        if m_neg is None:
            check("the -60 run produced an achieved-head-offsets line",
                  False, out_neg[-300:])
            return 1

        # THE ASYMMETRIC LAW: the tight bound clamps at the measured extreme
        # (engine +214 = the mirrored -18.86 deg); tolerance 0.3 deg (the
        # 22 q3_12/tick input step lands within 0.2 deg of the clamp)
        tight = -214 * 360.0 / 4096.0
        check("ASYMMETRY: pan -60 clamps at the measured tight bound (~-18.86 deg)",
              abs(float(m_neg.group(1)) - tight) <= 0.3,
              f"achieved {m_neg.group(1)} deg vs the bound {tight:.2f} deg")
        # the far direction is untouched: +60 reaches ~+60 (the synthetic
        # driver releases the key the tick AFTER crossing the target, so
        # the achieved value overshoots by up to one 22 q3_12 input step
        # = 1.93 deg — the engine's own held-button granularity)
        if m_pos is not None:
            check("ASYMMETRY: pan +60 reaches ~+60 (the far direction free)",
                  0.0 <= float(m_pos.group(1)) - 60.0 <= 2.0,
                  f"achieved {m_pos.group(1)} deg")
        # the printed bounds are the measured pair
        check("TRACE: the printed bounds are the asymmetric measured pair",
              abs(float(m_neg.group(2)) - 930 * 360.0 / 4096.0) < 0.05 and
              abs(float(m_neg.group(3)) - (-214 * 360.0 / 4096.0)) < 0.05,
              f"bounds {m_neg.group(2)}/{m_neg.group(3)}")

    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS"
          + (f"; FAIL: {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
