#!/usr/bin/env python3
"""W206 — THE LIGHTSETS POSE FAMILY GATE (the lightcon consumer).

THE LAW (every cite verified live in the decomp this session):
  1. The 8 FIXED-POSE rows — the case bodies' own
     Math_Vector3Set(&g_SysWork.lightPosition, ...) +
     Math_SetSVectorFast(&g_SysWork.lightRotation, ...) writes:
       HSPTL6  case 0  map7_s00_2.c:149-150 : pos Q12(18.7,-1.9,-137.8),
                                          rot Q12_ANGLE(-34,-100,0)
       HSPTL6  case 18 map7_s00_2.c:251-253 : pos Q12(16.3,-1.55,-138.6),
                                          rot Q12_ANGLE(-18,65,0)
       AQRM fn2 case 0 map4_s01_2.c:839-852 : pos (0xB04B0, Q12(-2),
                                          0x132CE+Q12(1.5)),
                                          rot Q12_ANGLE(-90,0,0)
       AQRM fn2 case 9 map4_s01_2.c:949-950 : pos Q12(178.8,0,62.8),
                                          rot Q12_ANGLE(30,-90,0)
       AQRM fn2 case 21 map4_s01_2.c:1009-1010 (the DEAD row):
                                          pos Q12(175.9,-1,22.8),
                                          rot Q12_ANGLE(0,60,0)
       HSPTL4  case 0 map4_s04_2.c:322-324 : pos Q12(57,-3,141.8),
                                          rot Q12_ANGLE(-90,0,0)
       HSPTL3  case 0 map3_s04_2.c:296-298 : pos Q12(58.34,-1.93,141.8),
                                          rot Q12_ANGLE(-15,-177,0)
       SQSU    case 0 map4_s01_2.c:1176-1182: pos Q12(19.6,2,62),
                                          rot Q12_ANGLE(90,0,0)
  2. The AMUSE1 finale orbit map6_s04_2.c:2682-2698 (steps 22..27, per
     tick): pos = ((sin(a-896)*19660)>>12)+81920, -4096,
     ((cos(a-896)*19660)>>12)+409600; rot = (-448, a+2080, 0) — the
     RAW unwrapped rotY. The LIGH block is NO_VALUE-dead there (case
     21 sets g_Cutscene_Timer = NO_VALUE :2617), so the orbit is the
     ONLY light writer of the finale.
  3. The orbit advance func_800E636C :3531-3551 (per tick):
     angle += (s64)dt*base >> 12; angle = (((s64)dt*extra >> 12) +
     angle) & 4095. State writes: PARK/AMUSE1 case 0 (base=0, angle=0),
     AMUSE1 case 21 extra = -122.

THE GATE (needs the built ./fog_poc + the decomp at $SH1_DECOMP):
  R1  the 8 fixed rows + the orbit row + the 5 param rows in the
      committed tools/driver_semantics.json == the live decomp parse
      (every numeric re-derived here, independent of the generator).
  R2  the regen idempotence (canonical invocation, twice ==
      byte-identical, path-normalized).
  R3  the runtime wiring markers (the embed loader, the fallback, the
      fires, the tick, the carrier) on the live sources.
  R4  THE LIVE E2E (no GLB fixtures needed — the standalone DMS walk):
      HSPTL6's step-0 fixed-pose trace line + AMUSE1's step-21 state
      write + the orbit pose lines (angle advancing, pos on the
      radius-4.8 circle around (20,-1,100)).

Usage:  python3 tools/tests/w206_lightcon_test.py
Exit:   0 all PASS, 1 any FAIL
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("FOG_POC_BIN", os.path.join(REPO, "fog_poc"))
DEC = os.environ.get(
    "SH1_DECOMP",
    "/home/z/my-project/repos/silent-hill-decomp")

fails = []
passes = 0


def check(name, ok, note=""):
    global passes
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name,
                           (" — " + note) if note else ""))
    if ok:
        passes += 1
    else:
        fails.append(name)


# ---- R1: the rows vs the live decomp ----------------------------------
def q12(v):
    # the engine's Q12 macro: the f32 literal * 4096, TRUNCATED
    import struct
    return int(struct.unpack("f", struct.pack("f", v))[0] * 4096)


def q12ang(deg):
    # the engine's Q12_ANGLE: the f32 deg/360 * 4096, truncated
    import struct
    return int(struct.unpack("f", struct.pack(
        "f", deg / 360.0))[0] * 4096)


EXPECT_SETS = {
    # (file, fnGroup, step): (pos, rot)
    ("HSPTL6", 0, 0): ((q12(18.7), q12(-1.9), q12(-137.8)),
                       (q12ang(-34.0), q12ang(-100.0), 0)),
    ("HSPTL6", 0, 18): ((q12(16.3), q12(-1.55), q12(-138.6)),
                        (q12ang(-18.0), q12ang(65.0), 0)),
    ("AQRM", 1, 0): ((0xB04B0, q12(-2.0), 0x132CE + q12(1.5)),
                     (q12ang(-90.0), 0, 0)),
    ("AQRM", 1, 9): ((q12(178.8), 0, q12(62.8)),
                     (q12ang(30.0), q12ang(-90.0), 0)),
    ("AQRM", 1, 21): ((q12(175.9), -4096, q12(22.8)),
                      (0, q12ang(60.0), 0)),
    ("HSPTL4", 0, 0): ((q12(57.0), q12(-3.0), q12(141.8)),
                       (q12ang(-90.0), 0, 0)),
    ("HSPTL3", 0, 0): ((q12(58.34), q12(-1.93), q12(141.8)),
                       (q12ang(-15.0), q12ang(-177.0), 0)),
    ("SQSU", 0, 0): ((q12(19.6), q12(2.0), q12(62.0)),
                     (q12ang(90.0), 0, 0)),
}
EXPECT_ORBIT = (0, 22, 27, 896, 19660, 81920, -4096, 409600,
                -448, 2080, 0)
EXPECT_PARAMS = {
    # (file, fnGroup, step, the VAR SYMBOL): value — the generator's
    # JSON carries the engine's own symbol names (the var INDEX is the
    # embed writer's decoded form: D_800ED5B6=0, D_800EBA30=1,
    # D_800ED5B4=2)
    ("AMUSE1", 0, 0, "D_800ED5B6"): 0,
    ("AMUSE1", 0, 0, "D_800EBA30"): 0,
    ("AMUSE1", 0, 21, "D_800ED5B4"): -122,
    ("PARK", 2, 0, "D_800ED5B6"): 0,
    ("PARK", 2, 0, "D_800EBA30"): 0,
}


def r1():
    print("R1: the rows == the decomp law")
    sem = json.load(open(os.path.join(REPO, "tools",
                                      "driver_semantics.json")))
    sets, params, orbits = {}, {}, []
    for name, entry in (sem.get("drivers") or {}).items():
        for r in entry.get("lightSets", []):
            sets[(name, r.get("fnGroup", 0), r.get("step", 0))] = (
                tuple(r.get("posQ12") or []),
                tuple(r.get("rotQ12") or []))
        for r in entry.get("lightOrbitParams", []):
            params[(name, r.get("fnGroup", 0), r.get("step", 0),
                    r.get("var", ""))] = r.get("value")
        for r in entry.get("lightOrbits", []):
            orbits.append((r.get("fnGroup", 0), r.get("stepLo", 0),
                           r.get("stepHi", 0), r.get("phaseQ12", 0),
                           r.get("radiusQ12", 0), r.get("cxQ12", 0),
                           r.get("cyQ12", 0), r.get("czQ12", 0),
                           r.get("rotXQ12", 0), r.get("rotYOffQ12", 0),
                           r.get("rotZQ12", 0)))
    check("R1a the 8 fixed rows present", len(sets) == 8,
          "%d rows" % len(sets))
    bad = []
    for k, (pos, rot) in EXPECT_SETS.items():
        got = sets.get(k)
        if got is None:
            bad.append("%s: ABSENT" % (k,))
        elif tuple(got[0]) != pos or tuple(got[1]) != rot:
            bad.append("%s: %r != %r" % (k, got, (pos, rot)))
    check("R1b the fixed rows' numerics == the decomp law", not bad,
          "; ".join(bad[:3]))
    check("R1c the orbit row == the AMUSE1 law",
          any(tuple(o) == EXPECT_ORBIT for o in orbits),
          str(orbits[:1]))
    badp = [k for k, v in EXPECT_PARAMS.items() if params.get(k) != v]
    check("R1d the 5 orbit param rows == the state law", not badp,
          str({k: params.get(k) for k in badp}))
    # the live decomp spot-checks (the cites still true)
    if os.path.isdir(DEC):
        m = re.search(
            r"Math_Vector3Set\(&g_SysWork\.lightPosition, "
            r"Q12\(18\.7f\), Q12\(-1\.9f\), Q12\(-137\.8f\)\)",
            open(os.path.join(DEC, "src/maps/map7_s00/map7_s00_2.c"),
                 encoding="utf-8", errors="ignore").read())
        check("R1e live: HSPTL6 case 0 cite (map7_s00_2.c:149)",
              m is not None)
        m2 = re.search(
            r"Math_Vector3Set\(&g_SysWork\.lightPosition, "
            r"sharedData_800D8568_1_s05\.field_20, Q12\(-2\.0f\), "
            r"sharedData_800D8568_1_s05\.field_24 \+ Q12\(1\.5f\)\)",
            open(os.path.join(DEC, "src/maps/map4_s01/map4_s01_2.c"),
                 encoding="utf-8", errors="ignore").read())
        check("R1f live: AQRM case 0 cite (map4_s01_2.c:850)", m2 is not None)
        m3 = re.search(
            r"Math_Vector3Set\(&g_SysWork\.lightPosition, "
            r"FP_FROM\(Math_Sin\(D_800ED5B6 - Q12\(0\.2188f\)\) \* "
            r"Q12\(4\.8f\), Q12_SHIFT\) \+ Q12\(20\.0f\)",
            open(os.path.join(DEC, "src/maps/map6_s04/map6_s04_2.c"),
                 encoding="utf-8", errors="ignore").read())
        check("R1g live: the orbit cite (map6_s04_2.c:2684)", m3 is not None)
        m4 = re.search(
            r"D_800ED5B6  = Q12_ANGLE_NORM_U\(Q12_MULT_PRECISE\("
            r"g_DeltaTime, D_800ED5B4\) \+ D_800ED5B6\)",
            open(os.path.join(DEC, "src/maps/map6_s04/map6_s04_2.c"),
                 encoding="utf-8", errors="ignore").read())
        check("R1h live: the advance law cite (:3541)", m4 is not None)
    else:
        print("  SKIP live cites (no decomp at %s)" % DEC)


# ---- R2: the regen idempotence ----------------------------------------
def r2():
    print("R2: the regen idempotence")
    gen = os.path.join(REPO, "tools", "gen_driver_semantics.py")
    rip = os.environ.get("SH1_ASSETS", "/home/z/my-project/sh1_assets")
    if not (os.path.isfile(gen) and os.path.isdir(DEC) and
            os.path.isdir(os.path.join(rip, "VIN"))):
        print("  SKIP (needs the decomp + the rip)")
        return
    outs = []
    okc = True
    with tempfile.TemporaryDirectory() as td:
        for i in range(2):
            out = os.path.join(td, "sem%d.json" % i)
            r = subprocess.run([sys.executable, gen, "--decomp", DEC,
                                "--rip-root", rip, "--out", out],
                               capture_output=True, text=True, timeout=1800)
            okc = okc and r.returncode == 0 and os.path.isfile(out)
            if okc:
                outs.append(open(out, "rb").read())
    norm = lambda b: re.sub(b'"(decomp|ripRoot)": "[^"]*"',
                            b'"\\1": <path>', b)
    check("R2a the two regens are byte-identical (idempotent)",
          okc and len(outs) == 2 and norm(outs[0]) == norm(outs[1]))
    semj = open(os.path.join(REPO, "tools",
                            "driver_semantics.json"), "rb").read()
    check("R2b the committed json == the fresh regen (no drift)",
          okc and len(outs) == 2 and norm(outs[1]) == norm(semj))


# ---- R3: the wiring markers -------------------------------------------
def r3():
    print("R3: the runtime wiring")
    dms = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="ignore").read()
    check("R3a the embed loader (lightSets/lightOrbitParams/lightOrbits)",
          'jarr(drv, "lightSets")' in dms and
          'jarr(drv, "lightOrbitParams")' in dms and
          'jarr(drv, "lightOrbits")' in dms)
    check("R3b the compiled fallback (d->nLightSets/nLightOrbits)",
          "d->nLightSets" in dms and "d->nLightOrbitParams" in dms and
          "d->nLightOrbits" in dms)
    check("R3c the fires wired at the step entry (sem_lightset/orbitparam)",
          "sem_lightset_fire_group(p, step);" in dms and
          "sem_lightorbitparam_fire_group(p, step);" in dms)
    check("R3d the orbit tick wired in the walk",
          "sem_lightorbit_tick(p, step, dt);" in dms)
    check("R3e the func_800E636C twin law (the & 4095 wrap + the >> 12)",
          "semLightOrbitExtraQ12) >> 12) +" in dms and "& 4095;" in dms)
    psv = open(os.path.join(REPO, "src", "sh1_playback_selfview.c"),
               encoding="utf-8", errors="ignore").read()
    check("R3f the carrier (sh1_cutscene_light_fixed_pose defined + used)",
          "void sh1_cutscene_light_fixed_pose" in psv and
          "sh1_cutscene_light_fixed_pose" in dms)
    drt = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
               encoding="utf-8", errors="ignore").read()
    check("R3g the compiled tables (k_semCLightSets/Params/Orbits)",
          "k_semCLightSets[] = {" in drt and
          "k_semCLightOrbitParams[] = {" in drt and
          "k_semCLightOrbits[] = {" in drt)
    emb = open(os.path.join(REPO, "tools", "glb_dms_embed.py"),
               encoding="utf-8", errors="ignore").read()
    check("R3h the embed writer carries the family",
          '"lightSets"' in emb and '"lightOrbitParams"' in emb and
          '"lightOrbits"' in emb)


# ---- R4: the live E2E (the standalone walks) ---------------------------
def r4():
    print("R4: the live E2E (the standalone DMS walks)")
    if not os.path.isfile(BIN):
        print("  SKIP (build ./fog_poc first)")
        return
    env = dict(os.environ, FOGPOC_CUTTRACE="1")
    # HSPTL6: the step-0 fixed row
    r = subprocess.run(
        [BIN, "--cutscene", "HSPTL6", "--input",
         os.path.join(REPO, "input"), "--duration", "6",
         "--shot", "t=5,file=/dev/null"],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=300)
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r"step 0: lightPosition = \(([-0-9.]+), ([-0-9.]+), "
                  r"([-0-9.]+)\) m, lightRotation = \(([-0-9.]+), "
                  r"([-0-9.]+), ([-0-9.]+)\) deg", out)
    check("R4a HSPTL6 step 0: the fixed-pose trace fires", m is not None)
    if m:
        pos = tuple(float(m.group(i)) for i in (1, 2, 3))
        rot = tuple(float(m.group(i)) for i in (4, 5, 6))
        check("R4b HSPTL6 step 0: the pose == the engine literals",
              abs(pos[0] - 18.7) < 0.01 and abs(pos[1] + 1.9) < 0.01 and
              abs(pos[2] + 137.8) < 0.01 and
              abs(rot[0] + 33.75) < 0.6 and abs(rot[1] + 99.61) < 0.6,
              "pos %s rot %s" % (pos, rot))
    # AMUSE1: the state writes + the orbit window
    r = subprocess.run(
        [BIN, "--cutscene", "AMUSE1", "--input",
         os.path.join(REPO, "input"), "--duration", "75",
         "--shot", "t=74,file=/dev/null"],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    check("R4c AMUSE1 case 0: the angle+base state writes",
          "the orbit base rate = 0" in out and
          "the orbit angle = 0" in out)
    check("R4d AMUSE1 case 21: the extra rate -122",
          "the orbit extra rate = -122" in out)
    poses = re.findall(
        r"the ORBIT pose — angle (\d+), pos \(([-0-9.]+), ([-0-9.]+), "
        r"([-0-9.]+)\) m", out)
    check("R4e the orbit pose ticks fire (steps 22..27)",
          len(poses) >= 20, "%d pose lines" % len(poses))
    if poses:
        import math
        cx, cy, cz = 81920 / 4096.0, -4096 / 4096.0, 409600 / 4096.0
        rad = 19660 / 4096.0
        worst = 0.0
        for a, px, py, pz in poses:
            x, y, z = float(px), float(py), float(pz)
            d = math.hypot(x - cx, z - cz)
            worst = max(worst, abs(d - rad))
        check("R4f the poses ride the radius-4.8 circle at (20,-1,100)",
              worst < 0.02 and abs(float(poses[0][2]) - cy) < 0.01,
              "worst radial delta %.4f" % worst)
        angles = [int(a) for a, _, _, _ in poses]
        # the & 4095 wrap: the delta is measured on the wrapped circle
        adv = {((b - a + 2048) % 4096) - 2048
               for a, b in zip(angles, angles[1:])}
        check("R4g the angle advances at the -122/s law (-5..-4/tick)",
              all(-6 <= d < 0 for d in adv),
              "the per-tick deltas %s" % sorted(adv)[:4])


def main():
    print("== W206 lightcon: the lightsets pose family gate")
    r1()
    r2()
    r3()
    r4()
    print("=" * 72)
    if fails:
        print("w206_lightcon_test.py: %d FAIL — %s" % (len(fails), fails))
        return 1
    print("w206_lightcon_test.py: ALL PASS (%d checks)" % passes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
