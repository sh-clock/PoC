#!/usr/bin/env python3
"""w224_transp_matset_reset_test.py — the W224 append-leak gate: the
charaTransparents/charaMaterialSets counts must re-arm with the rest.

THE BUG (W224, the randomized CH-D audit's F2 — the PR #1169 class
completion): `sh1_dms_sem_reset` zeroes ~20 sem-family counts but NOT
`semTranspsN`/`semMatSetsN` (declared sh1_dms.c:1553/:1555, never
assigned 0 anywhere on main). Both loaders APPEND (the embed loader
`&p->semTransps[p->semTranspsN++]` :3431 / `&p->semMatSets[...]++`
:3453) and the consumer `sem_charatransp_fire_group` (:8450) serves the
embed rows whenever EITHER count is live — so a count that survives the
re-arm leaks the PRIOR driver's rows into the next walk AND shadows the
fresh walk's own compiled twin.

THE SCENARIO (the real fleet route — the room GLB embed, "the GLB-first
law"): LAST3 and LAST4 share the endings room ER03FD (k_dmsRoom,
sh1_dms.c:181) — two consecutive embed-armed attaches in one process
(the census walk / consecutive ending plays):

  sh1_dms_load(&p->dms, "LAST3"); sh1_dms_driver_attach(p);
  sh1_dms_load(&p->dms, "LAST4"); sh1_dms_driver_attach(p);

Each attach runs sh1_dms_sem_reset BEFORE the embed load appends the
new driver's rows. On main (the leak): the LAST4 attach carries
LAST3's 2 stale rows — semTranspsN=6, and LAST3's step-26
BloodyIncubator(false) row (map7_s03_3.c:6296) fires during LAST4's
walk at a step where the engine's LAST4 driver (func_800E514C) has NO
transparent write (its rows are steps 5/9/11/19 only, :6657/:6686/
:6714/:6761).

THIS GATE fabricates glbs_all/ER03FD.glb (a minimal GLB whose
scenes[0].extras.SH1X.cutscenes carries LAST3 + LAST4 nodes with the
REAL corpus rows), compiles tools/tests/w224_transp_leak_probe_harness.c
(the REAL sh1_dms.c walk — the w156 harness's include/stub list), runs
it with CWD on the staged dir (the glbs_all/ probe is relative) and
asserts:
  1. the LAST3 arm: 2 transps, 0 matsets (the embed rows load);
  2. the LAST4 arm: EXACTLY LAST4's own 4 transps + 1 matset — the
     prior arm's rows are GONE (BASE: 6 + LAST3's step-26 row);
  3. no stale step-26/48 row survives into the LAST4 arm (the leak's
     observable — a transparent clear the engine never fires there).

Usage: python3 tools/tests/w224_transp_matset_reset_test.py [DMS_BYTES]
  DMS_BYTES — a real .DMS payload for the embeds' dmsBytes (default:
  <repo>/input/anim/HSPTL2.DMS — any valid DMS parses; the label keys
  the attach off the node NAME).
Exit 0 PASS / 1 FAIL.
"""
import base64
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = os.environ.get("CC", "cc")
DMS = (sys.argv[1] if len(sys.argv) > 1
       else os.path.join(REPO, "input", "anim", "HSPTL2.DMS"))

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name +
          ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


def make_glb(json_obj):
    """A minimal glTF 2.0 GLB: header + one JSON chunk."""
    data = json.dumps(json_obj, separators=(",", ":")).encode()
    pad = (4 - len(data) % 4) % 4
    data += b" " * pad
    total = 12 + 8 + len(data)
    return (struct.pack("<III", 0x46546C67, 2, total) +
            struct.pack("<I", len(data)) + b"JSON" + data)


# the REAL corpus rows (tools/driver_semantics.json, map7_s03_3.c):
# LAST3 steps 26/48 (:6296/:6447), LAST4 steps 5/9/11/19 + the matset
# (:6657/:6686/:6714/:6761-6762)
LAST3_TRANSPS = [
    {"step": 26, "fnGroup": 0, "set": 0, "chara": "Chara_BloodyIncubator"},
    {"step": 48, "fnGroup": 0, "set": 1, "chara": "Chara_BloodyIncubator"},
]
LAST4_TRANSPS = [
    {"step": 5, "fnGroup": 0, "set": 1, "chara": "Chara_Incubus"},
    {"step": 9, "fnGroup": 0, "set": 1, "chara": "Chara_BloodyIncubator"},
    {"step": 11, "fnGroup": 0, "set": 0, "chara": "Chara_BloodyIncubator"},
    {"step": 19, "fnGroup": 0, "set": 1, "chara": "Chara_BloodyIncubator"},
]
LAST4_MATSETS = [
    {"step": 19, "fnGroup": 0, "blendMode": 0,
     "chara": "Chara_BloodyIncubator"},
]


def node(name, transps, matsets):
    return {
        "dmsBytes": base64.b64encode(open(DMS, "rb").read()).decode(),
        "dmsSize": os.path.getsize(DMS),
        "driver": {
            "rows": [{"fromQ12": 0, "rateQ12": 40960, "capQ12": 40960}],
            "timerSteps": [{"step": 0, "fnGroup": 0, "fromQ12": 0,
                            "rateQ12": 40960, "capQ12": 40960,
                            "clampToEnd": 1, "autoAdvance": 0}],
            "charaTransparents": transps,
            "charaMaterialSets": matsets,
        },
    }


with tempfile.TemporaryDirectory() as td:
    glbdir = os.path.join(td, "glbs_all")
    os.makedirs(glbdir)
    doc = {"asset": {"version": "2.0"},
           "scenes": [{"extras": {"SH1X": {"cutscenes": {
               "LAST3": node("LAST3", LAST3_TRANSPS, []),
               "LAST4": node("LAST4", LAST4_TRANSPS, LAST4_MATSETS),
           }}}}],
           "scene": 0}
    with open(os.path.join(glbdir, "ER03FD.glb"), "wb") as f:
        f.write(make_glb(doc))

    exe = os.path.join(td, "w224_leak_probe")
    r = subprocess.run([BIN, "-O1", "-std=c99", "-I",
                        os.path.join(REPO, "src"), "-o", exe,
                        os.path.join(HERE,
                                     "w224_transp_leak_probe_harness.c"),
                        "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        print("  FAIL probe compile:", r.stderr[-600:])
        sys.exit(1)

    out = subprocess.run([exe], cwd=td, capture_output=True, text=True,
                         timeout=120).stdout
    arms = {}
    rows = {}
    mats = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 2 and p[0] == "ARM":
            arms[p[1]] = (int(p[2].split("=")[1]), int(p[3].split("=")[1]))
        elif len(p) >= 2 and p[0] == "ROW":
            rows.setdefault(p[1], []).append(
                (int(p[2].split("=")[1]), int(p[3].split("=")[1])))
        elif len(p) >= 2 and p[0] == "MAT":
            mats.setdefault(p[1], []).append(int(p[2].split("=")[1]))

    check("1. the LAST3 arm loads its 2 embed transps (0 matsets)",
          arms.get("LAST3") == (2, 0), "arms=%s" % arms)

    a4 = arms.get("LAST4", (None, None))
    check("2. the LAST4 arm carries EXACTLY its own 4 transps + 1 matset "
          "(the prior arm's rows re-arm away)", a4 == (4, 1),
          "LAST4 arm=%s (BASE leak: (6, 1))" % (a4,))

    stale = [r for r in rows.get("LAST4", []) if r[0] in (26, 48)]
    check("3. no stale LAST3 step-26/48 row survives into the LAST4 arm "
          "(the leak's observable — a transparent clear the engine never "
          "fires in func_800E514C)", not stale,
          "stale rows: %s" % stale)
    check("4. LAST4's own rows all present (steps 5/9/11/19)",
          sorted(r[0] for r in rows.get("LAST4", [])) == [5, 9, 11, 19],
          "rows=%s" % rows.get("LAST4"))
    check("5. the matset row rides (step 19)",
          mats.get("LAST4") == [19], "mats=%s" % mats.get("LAST4"))

print("w224_transp_matset_reset_test.py: %d ok, %d FAIL" %
      (5 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
