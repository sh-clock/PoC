#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pool1_statusdec_test.py — W174: the ModelAnim_StatusDecrement gate.

THE BUG: `ModelAnim_StatusDecrement(&NPC_CHARA(1).model.anim)` (POOL1
case 12, src/maps/map5_s02/map5_s02_2.c:606) had no port model at all —
the extractor carried only the increment twin (W160-F6, AMUSE1 case 12),
so the Mumbler's anim.status was never decremented and he played one
status high from case 12 to the end of POOL1. The decomp law is the
inline `anim->status--` (include/bodyprog/chara/model.h:166-169), the
exact twin of ModelAnim_StatusIncrement (model.h:157-160, ported).

THE SITE CENSUS: POOL1 case 12 is the corpus's ONLY StatusDecrement
call (decomp-wide code search: model.h + map5_s02_2.c only).

CHECKS:
  1. SOURCE: the extractor pattern + emit (gen_driver_semantics.py), the
     compiled-table op mapping (gen_cutscene_drivers.py: statusDec -> 2),
     the walk dispatch (op == 2 at both fire sites in sh1_dms.c), the
     anm twin + header declaration (sh1_anm.c/.h).
  2. DATA: driver_semantics.json carries exactly one statusDec row
     (POOL1 step 12 npc 1, cite map5_s02_2.c:606) and the statusInc
     census is unchanged (exactly one row, AMUSE1 step 12 npc 1);
     sh1_dms_dr_tab.h carries exactly one op-2 clears row { 12, 0, 1, 2 }
     and the POOL1 driver entry counts 3 clears.
  3. E2E: the real POOL1.DMS walk (synthetic room GLB, compiled-table
     fallback) traces the decrement at step 12 — the exact line the
     pre-W174 binary never prints.

Usage: python3 -I pool1_statusdec_test.py     (BIN: $FOGPOC_BIN or ./fog_poc)
Exit 0 PASS / 1 FAIL. SKIP (0) when the binary or tracked DMS is absent.
"""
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
DMS = os.path.join(REPO, "input", "anim", "POOL1.DMS")


def text_of(name):
    with open(os.path.join(REPO, name), "r", errors="replace") as f:
        return f.read()


def make_glb():
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    obj = {
        "scene": 0,
        "scenes": [{"nodes": [0]}],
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
    j = json.dumps(obj, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    b = pos + uv
    b += b"\x00" * ((4 - len(b) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(b)
    return b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j \
        + struct.pack("<I", len(b)) + b"BIN\0" + b


def main():
    if not os.path.isfile(BIN):
        print(f"SKIP: {BIN} not built (make first)")
        return 0
    if not os.path.isfile(DMS):
        print("SKIP: tracked input/anim/POOL1.DMS absent")
        return 0
    print("=" * 72)
    print("W174 POOL1 STATUSDEC TEST (ModelAnim_StatusDecrement, model.h:166-169)")
    print("=" * 72)
    fails = 0

    def gate(name, ok, detail=""):
        nonlocal fails
        print(f"  {'PASS' if ok else 'FAIL'}  {name}"
              + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            fails += 1

    # ---- 1. SOURCE ------------------------------------------------------
    gen = text_of("tools/gen_driver_semantics.py")
    genc = text_of("tools/gen_cutscene_drivers.py")
    dms = text_of("src/sh1_dms.c")
    anm_h = text_of("src/sh1_anm.h")
    gate("the extractor carries the statusDec pattern + emit",
         '"statusDec": re.compile(' in gen
         and 'ModelAnim_StatusDecrement' in gen
         and '"op": "statusDec"' in gen)
    gate("the compiled-table mapping emits op 2 for statusDec",
         '2 if r.get("op") == "statusDec" else 0' in genc)
    gate("the walk dispatches op == 2 at both fire sites",
         dms.count("if (c->op == 2) { sem_status_dec(p,") == 2)
    gate("the anm twin + header declaration exist",
         "void sh1_anm_npc_status_decrement(const char *charaName)"
         " {\n    if (!charaName" in text_of("src/sh1_anm.c")
         and "void sh1_anm_npc_status_decrement(const char *charaName);"
         in anm_h)

    # ---- 2. DATA ----------------------------------------------------------
    sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
    dec = [(n, r) for n, v in sem["drivers"].items()
           for r in v.get("charaClears", []) if r.get("op") == "statusDec"]
    inc = [(n, r) for n, v in sem["drivers"].items()
           for r in v.get("charaClears", []) if r.get("op") == "statusInc"]
    gate("exactly one statusDec row (POOL1 step 12 npc 1, cite :606)",
         len(dec) == 1 and dec[0][0] == "POOL1"
         and dec[0][1]["step"] == 12 and dec[0][1]["npc"] == 1
         and "map5_s02/map5_s02_2.c:606" in dec[0][1]["cite"],
         f"got {dec}")
    gate("the statusInc census is unchanged (AMUSE1 step 12 npc 1 only)",
         inc == [("AMUSE1", inc[0][1])] if inc else False)
    tab = text_of("src/sh1_dms_dr_tab.h")
    gate("the compiled table carries exactly one op-2 clears row",
         tab.count("{ 12, 0, 1, 2 }") == 1)
    m = re.search(r'\{ "POOL1",[^}]*?k_semCClears \+ \d+, (\d+),', tab)
    gate("the POOL1 driver entry counts 3 clears rows",
         bool(m) and m.group(1) == "3", f"got {m.group(1) if m else None}")

    # ---- 3. E2E -----------------------------------------------------------
    with tempfile.TemporaryDirectory(prefix="w174dec_") as tmp:
        glb = os.path.join(tmp, "room.glb")
        with open(glb, "wb") as f:
            f.write(make_glb())
        env = dict(os.environ)
        env["FOGPOC_CUTTRACE"] = "1"
        p = subprocess.run(
            [BIN, "--glb", glb, "--cutscene", "POOL1.DMS",
             "--shot", "t=60,file=p.png", "--out", tmp],
            cwd=REPO, capture_output=True, text=True, env=env, timeout=300)
        log = (p.stdout or "") + (p.stderr or "")
        gate("the real POOL1 walk traces the decrement at step 12 (Mumbler)",
             p.returncode == 0
             and "step 12: ModelAnim_StatusDecrement(&NPC_CHARA(1).model.anim) — Mumbler" in log)
    print("=" * 72)
    if fails:
        print(f"FAIL — {fails} gate(s)")
        return 1
    print("ALL PASS — POOL1 StatusDecrement modelled (W174)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
