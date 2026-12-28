#!/usr/bin/env python3
"""W199 — the UFO cutscene spawn family's gate.

THE LAW (silent-hill-decomp, every cite read live at the wave):
Particle_UfoSpawn(pos, arg1, arg2, arg3) (ufo.c:13-29) — the ENBAN
saucer sprite of the five Channeling-Stone cutscenes. The particle is
ONE-SHOT (the draw's field_A = 0 FIRST, ufo.c:65), so the drivers
re-spawn EVERY game frame the state machine holds its spawn steps:

    UFO1 map1_s03.c:1523/1528/1534/1539  (steps 6/7/8/9, x1)
    UFO2 map4_s05.c:411/416/421/426      (steps 6/7/8/9, x1; step 8 the
                                          beam close-up Q12(1.0)/Q12(0.2)/1)
    UFO3 map5_s01.c:880/885/890/1015     (steps 6/7/8/9, x1; step 8 the
                                          beam Q12(1.0)/Q12(0.1)/1)
    UFO4 map6_s01_2.c:777/786/795/823    (steps 6/7/8/9, x5; step 8 the
                                          i == 0 beam only)
    UFO5 map6_s02_2.c:473/489/498/582     (steps 6/8/9 x15 + the
                                          POST-SWITCH tail under steps
                                          10/12/13, :572-592 — the skip
                                          gate EventFlag_469 ||
                                          D_800D3C8C < D_800D3C2C[i])

The walk fires them through the ufoSpawn row family (per-tick, the
sem_blood_tick precedent) + the module's armed-cutscene law (the
room-level always-on cadence stands down — the engine never spawns the
family outside the cutscenes). The emitter positions: UFO1/UFO3/UFO5
recovered from the disc BINs (MAP1_S03.BIN@0x18A94,
MAP5_S01.BIN@0x26C08, MAP6_S02.BIN@0xA600 + the skip table D_800D3C2C
@0xA6B4, base 0x800C9578), UFO2's case-3 code init (155,-16,28),
UFO4's case-0 ring computation from the recovered D_800D4114@0xAB9C.

GATES:
  A) the extractor: the 20 sites -> the row set (the per-driver steps,
     sizes, beam flags, emitter counts; the UFO5 tail fan-out 10/12/13).
  B) the compiled table + the embed (the GLB carries ufoSpawns).
  C) the E2E (the staged fixture GLBs): per-walk spawn counts per step
     == the engine's own frame counts (W199-D's measured cadence);
     NO spawns outside the spawn steps (the hold: the room model stood
     down); the UFO5 staggered skip (15 -> 0 across the 7.0-7.9 s
     marks, the skip table's exact order).
"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ROOT = os.path.dirname(REPO)
DEC = os.environ.get(
    "SH1_DECOMP",
    os.environ.get("SH1_DECOMP",
                   "/home/z/my-project/repos/silent-hill-decomp"))
GLB_DIR = "/home/z/my-project/glbs_ufo"
BIN_DIR = "/home/z/my-project/sh1_assets/VIN"

fails = []


def check(name, ok, detail=""):
    print("%-4s %s%s" % ("ok" if ok else "FAIL", name,
                         (" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def trace_walk(glb, dms, t=20):
    env = dict(os.environ)
    env["FOGPOC_CUTTRACE"] = "1"
    r = subprocess.run([os.path.join(ROOT, "fog_poc"), "--glb", glb,
                        "--cutscene", dms, "--shot", "t=%d" % t],
                       cwd=ROOT, env=env, capture_output=True, text=True,
                       timeout=900)
    return r.stdout + r.stderr


def main():
    # ---- A: the extractor's row set ---------------------------------------
    dsj = json.load(open(os.path.join(REPO, "driver_semantics.json"),
                         encoding="utf-8"))
    exp = {
        "UFO1": {6: (1, 2048, 204, 0), 7: (1, 2048, 204, 0),
                 8: (1, 2048, 204, 0), 9: (1, 2048, 204, 0)},
        "UFO2": {6: (1, 2457, 614, 0), 7: (1, 2457, 614, 0),
                 8: (1, 4096, 819, 1), 9: (1, 2457, 614, 0)},
        "UFO3": {6: (1, 2048, 204, 0), 7: (1, 2048, 204, 0),
                 8: (1, 4096, 409, 1), 9: (1, 2048, 204, 0)},
        "UFO4": {6: (5, 2048, 204, 0), 7: (5, 2048, 204, 0),
                 8: (5, 2048, 204, 2), 9: (5, 2048, 204, 0)},
        "UFO5": {6: (15, 2048, 204, 0), 8: (15, 2048, 204, 0),
                 9: (15, 2048, 614, 0), 10: (15, 2048, 204, 0),
                 12: (15, 2048, 204, 0), 13: (15, 2048, 204, 0)},
    }
    for name, want in exp.items():
        rows = {r["step"]: (r["emitters"], r["sizeQ12"],
                            r["jitterQ12"], r["flags"])
                for r in dsj["drivers"][name].get("ufoSpawns", [])}
        check("A1 %s's row set (20 sites -> %d rows)" %
              (name, len(want)), rows == want,
              "got %r" % (rows,))
    tails = [r for name in exp for r in
             dsj["drivers"][name].get("ufoSpawns", []) if r.get("tail")]
    check("A2 the UFO5 tail fan-out carries tail=1 (3 rows, steps "
          "10/12/13)", len(tails) == 3 and
          sorted({t["step"] for t in tails}) == [10, 12, 13])

    # ---- B: the compiled table + the embed --------------------------------
    tab = open(os.path.join(ROOT, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8").read()
    check("B1 the compiled k_semCUfoSpawns table exists",
          "k_semCUfoSpawns[]" in tab)
    ntab = len(re.findall(r"\{ \d+, \d+, \d+, \d+, \d+, \d+, \d+ \}",
               tab.split("k_semCUfoSpawns[]")[1].split("};")[0]))
    check("B2 22 compiled rows (20 sites + the tail fan-out's 2 extra)",
          ntab == 22, "found %d" % ntab)
    # the embed: the fixture GLB carries the rows
    glb = os.path.join(GLB_DIR, "RSU01FF.glb")
    if not os.path.isfile(glb):
        print("skip B3/C (no staged fixture GLBs)")
    else:
        d = open(glb, "rb").read()
        ln = struct.unpack("<I", d[12:16])[0]
        js = json.loads(d[20:20 + ln].decode("utf-8"))
        sh = js["scenes"][0]["extras"]["SH1X"]
        cs = sh["cutscenes"]["UFO5"]
        emb = cs["driver"].get("ufoSpawns", [])
        check("B3 the room GLB embed carries ufoSpawns (6 rows for "
              "UFO5)", len(emb) == 6, "found %d" % len(emb))

        # ---- C: the E2E ---------------------------------------------------
        cases = [
            ("SUFFFF.glb", "UFO1.DMS",
             {6: 23, 7: 78, 8: 150, 9: 181}, {}),
            ("SPU03FF.glb", "UFO2.DMS",
             {6: 23, 7: 78, 8: 150, 9: 181}, {}),
            ("RSRFCFF.glb", "UFO3.DMS",
             {6: 17, 7: 53, 8: 149, 9: 121}, {}),
            ("ERFF01.glb", "UFO4.DMS",
             {6: 23, 7: 78, 8: 150, 9: 55}, {}),
            ("RSU01FF.glb", "UFO5.DMS",
             {6: 23, 8: 78, 9: 150, 10: 241}, {}),
        ]
        for glbf, dmsf, want, _ in cases:
            out = trace_walk(os.path.join(GLB_DIR, glbf), dmsf)
            got = {}
            other = 0
            for m in re.finditer(r"step (\d+): Particle_UfoSpawn x(\d+)",
                                  out):
                s = int(m.group(1))
                got[s] = got.get(s, 0) + 1
                if s not in want:
                    other += 1
            name = dmsf[:-4]
            check("C1 %s's per-step spawn counts == the engine's frame "
                  "counts %s" % (name, want), got == want,
                  "got %r" % (got,))
            check("C2 %s: NO spawns outside the spawn steps (the hold "
                  "stood the room model down)" % name, other == 0,
                  "%d stray" % other)
        # the staggered skip: the tail mask 15 -> 0 across 7.0-7.9 s
        out = trace_walk(glb, "UFO5.DMS")
        masks = [int(m, 16) for m in
                 re.findall(r"mask\s+([0-9a-f]+)", out)]
        masks = [m for m in masks if m <= 0xFFFF]
        full = sum(1 for m in masks if m == 0x7FFF)
        dead = sum(1 for m in masks if m == 0)
        trans = [i for i in range(1, len(masks)) if masks[i] != masks[i-1]]
        check("C3 the UFO5 tail's staggered skip (all 15 live at entry, "
              "the first drop at ~7.0 s, dead by ~7.9 s)",
              full > 150 and 0 < len(trans) >= 8 and dead > 0 and
              masks[trans[0]] < masks[trans[0] - 1] and
              masks[trans[-1]] == 0,
              "full=%d dead=%d transitions=%d" % (full, dead, len(trans)))
        check("C4 the skip's engine order (the first saucer to stop is "
              "bit 0 — D_800D3C2C[0] = 7.0 s, the table's smallest)",
              masks[trans[0]] == 0x7FFE if trans else False,
              "first transition -> %04x" % masks[trans[0]]
              if trans else "none")

    # ---- D: the recovered BIN tables (the values in the module) -----------
    if os.path.isdir(BIN_DIR):
        base = 0x800C9578
        def rd(f, off, fmt):
            return struct.unpack_from(fmt, open(
                os.path.join(BIN_DIR, f), "rb").read(), off)
        v = rd("MAP1_S03.BIN", 0x800E200C - base, "<3i")
        check("D1 UFO1's D_800E200C == the module table "
              "(-57344,-47104,98304)", v == (-57344, -47104, 98304),
                  "BIN %r" % (v,))
        v = rd("MAP6_S02.BIN", 0x800D3C2C - base, "<15H")
        want_skip = (28672, 29081, 29491, 29900, 29081, 30310, 30720,
                     29900, 30310, 31129, 31539, 31129, 31948, 32358,
                     31539)
        check("D2 UFO5's D_800D3C2C skip table == the module's "
              "kUfoSkipMap6S02", v == want_skip, "BIN %r" % (v[:4],))
        em = rd("MAP6_S02.BIN", 0x800D3B78 - base, "<45i")
        check("D3 UFO5's 15 emitters == the module's kUfoEmitMap6S02 "
              "(y uniform -77824)", all(em[i*3+1] == -77824
                                        for i in range(15)) and
              em[0] == 17203 and em[42] == 0 and em[43] == -77824)
    else:
        print("skip D (no staged VIN BINs)")

    print("\n%d FAIL" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
