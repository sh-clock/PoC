#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sfx_smpl_guard_test.py — W187-B F12: the smpl loop record is read
only when numSampleLoops >= 1.

THE LAW: a WAV's "smpl" chunk carries the loop record at body+44..+51
ONLY when numSampleLoops (the u32 at body+28 — the 8th header word,
the slot the ripper itself writes, ipd2gltf.py:3419-3421) is >= 1 — a
loopless smpl
chunk (the ripper never emits one; a foreign/hostile wav can) has NO
record there, and the old unconditional read picked up samplerData +
padding as a bogus loop (the malformed-loop guard does not necessarily
catch it: the fake values can form a valid span).

THE GATE (the synthetic room GLB — the sfx_dispatch_test fixture
pattern — with a bed row whose wav carries a crafted 60-byte smpl body:
numSampleLoops = 0 or 1, and a FAKE record {start 10, end 50} at +44 in
BOTH cases):
  L1 nLoops=0: the one-shot plays its 100 frames and ends — the dump's
     non-silent count is ~100 (the guard refused the fake record; the
     OLD code looped it: ~13228).
  L2 nLoops=1: the REAL record arms the [10,50) loop — the dump is
     non-silent end-to-end (~13228/13230).

Usage: python3 tools/tests/sfx_smpl_guard_test.py  (needs the built fog_poc)
Exit:  0 all PASS, 1 any FAIL
"""
import base64
import json
import math
import os
import struct
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from sfx_dispatch_test import make_glb  # noqa: E402

BIN = os.path.join(REPO, "fog_poc")
CAMDAT = os.path.join(REPO, "input", "camdat.json")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


frames = 100
data = b"".join(struct.pack("<h", int(10000 * math.sin(i * 0.1)))
                for i in range(frames))
fmt = struct.pack("<HHIIHH", 1, 1, 44100, 88200, 2, 16)


def chunk(cid, body):
    pad = b"\x00" if len(body) & 1 else b""
    return struct.pack("<4sI", cid, len(body)) + body + pad


def make_wav(nloops):
    # the STANDARD smpl layout, the one the ripper itself emits
    # (ipd2gltf.py:3419-3421): the 7-u32 fixed header, numSampleLoops
    # at +28, samplerData at +32, then the 24-byte record at +36
    # (cuePointID +36, type +40, start +44, end +48, fraction +52,
    # playCount +56). The FAKE record {start 10, end 50} sits at the
    # TRUE +44/+48 slots in BOTH cases — L1's nLoops=0 must be
    # refused, L2's nLoops=1 must arm [10,50).
    smpl = struct.pack("<7I", 0, 0, 0, 0, 0, 0, 0)
    smpl += struct.pack("<2I", nloops, 0)
    smpl += struct.pack("<6I", 0, 0, 10, 50, 0, 0)   # the FAKE record
    riff = 4 + 8 + len(fmt) + 8 + len(data) + 8 + len(smpl)
    return (b"RIFF" + struct.pack("<I", riff) + b"WAVE" +
            chunk(b"fmt ", fmt) + chunk(b"data", data) +
            chunk(b"smpl", smpl))


def build(nloops):
    wav = make_wav(nloops)
    binb = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0) + \
        struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    obj = {
        "scene": 0,
        "scenes": [{"nodes": [0], "extras": {"SH1X": {"audio": {
            "src": {"vab": "MAP000.VAB"},
            "bed": [{"sfx": "TESTLOOPLESS", "bootPlay": True,
                     "voices": [{
                         "wav": base64.b64encode(wav).decode(),
                         "center": 60, "shift": 0, "toneVol": 127,
                         "mode": 0, "pitch": 4096,
                         "sampleRate": 44100, "gain": 1.0}]}],
            "events": [],
            "vab": {"vabBytes": ""}}}}}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {
            "POSITION": 0, "TEXCOORD_0": 1}}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3,
             "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 1, "componentType": 5126, "count": 3,
             "type": "VEC2", "min": [0, 0], "max": [1, 1]}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36},
            {"buffer": 0, "byteOffset": 36, "byteLength": 24}],
        "buffers": [{"byteLength": 60}], "asset": {"version": "2.0"}}
    return make_glb(obj, binb)


def run_and_count(nloops, tmp):
    open(os.path.join(tmp, "room.glb"), "wb").write(build(nloops))
    os.makedirs(os.path.join(tmp, f"g{nloops}"), exist_ok=True)
    shutil.copy(os.path.join(tmp, "room.glb"),
                os.path.join(tmp, f"g{nloops}", "room.glb"))
    env = dict(os.environ)
    env.update({"FOGPOC_VERBOSE": "1"})
    p = subprocess.run(
        [BIN, "--glb", "room.glb", "--camdat", CAMDAT,
         "--audio-dump", os.path.join(tmp, f"o{nloops}.wav"),
         "--audio-seconds", "0.3"],
        cwd=os.path.join(tmp, f"g{nloops}"), capture_output=True,
        text=True, env=env, timeout=120)
    d = open(os.path.join(tmp, f"o{nloops}.wav"), "rb").read()
    total = (len(d) - 44) // 2
    nonsilent = sum(1 for i in range(total)
                    if struct.unpack_from("<h", d, 44 + i * 2)[0] != 0)
    return p.returncode, nonsilent, total


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        return 0
    fails = 0
    with tempfile.TemporaryDirectory(prefix="w187_smpl_") as tmp:
        rc0, n0, total = run_and_count(0, tmp)
        rc1, n1, _ = run_and_count(1, tmp)
        fails += gate("L1 nLoops=0: the one-shot plays its ~100 frames "
                      "and ends (the fake +44 record REFUSED)",
                      rc0 == 0 and n0 < 500, f"nonsilent={n0}/{total}")
        fails += gate("L2 nLoops=1: the REAL record arms the [10,50) "
                      "loop — non-silent end-to-end",
                      rc1 == 0 and n1 > total - 100,
                      f"nonsilent={n1}/{total}")

    print("=" * 72)
    if fails:
        print(f"FAILURES: {fails}")
        return 1
    print(f"ALL PASS — {len(GATES)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
