#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w221_drip_refall_test.py — W221: the rain rest-state DRIP re-fall gates.

THE LAW (audit W221 finding 1, independently re-verified against the live
decomp): the engine's WeatherParticle_Update rest branch carries an
OVERLAY-SELECTED else leg — once a resting particle's stateStep passes
SNOW_REST_TICKS_UPDATE_MAX (32, particle.c:822):

    default: // `WeatherParticleState_Rest`
        curPart->stateStep++;
        if (curPart->stateStep < SNOW_REST_TICKS_UPDATE_MAX)
            sharedFunc_800CFFF8_0_s00(pass, curPart, &rand);
    #if MAP_PARTICLE_HAS_800D0690                     (particle.c:1372)
        else
        {
            sharedFunc_800D0690_1_s03(pass, curPart, &rand, &g_DeltaTime);
        }
    #endif

compiled for MAP_PARTICLE_HAS_800D0690 = MAP_PARTICLE_HAS_RAIN &&
!defined(MAP0_S00) && !defined(MAP1_S02) && !defined(MAP4_S03)
(particle.c:76) — the 7 rain overlays {MAP1_S03, MAP4_S02, MAP4_S04,
MAP4_S05, MAP5_S00, MAP6_S00, MAP6_S03}; the symbol census agrees exactly
(sharedFunc_800D0690_1_s03 is present in precisely those 7 configs/JAP0/
maps/sym.*.txt). The body (particle.c:3408-3426):

    q19_12 x = g_WeatherParticle_PrevPosition.vx - g_WeatherParticle_Position.vx;
    q19_12 z = g_WeatherParticle_PrevPosition.vz - g_WeatherParticle_Position.vz;
    part->position1.vy  = part->position0.vy - part->movement.vy;
    part->position0.vx += TIMESTEP_SCALE_30_FPS(*deltaTime, x);
    part->movement.vy += Q12(0.001f);
    part->position0.vy += TIMESTEP_SCALE_30_FPS(*deltaTime, part->movement.vy << 2);
    part->position1.vy  = part->position0.vy - Q12(1.0f / 32.0f);
    part->position0.vz += TIMESTEP_SCALE_30_FPS(*deltaTime, z);
    part->position1.vx  = part->position0.vx;
    part->position1.vz  = part->position0.vz;
    if ((ABS(part->position0.vx) + ABS(part->position0.vz)) > Q12(6.0f))
        part->stateStep = WeatherParticleState_Spawn;

— the landed rain DRIP re-falls (a fixed 128 = Q12(1/32) streak, vy
gaining Q12(0.001f) = 4 per tick — the TO_FIXED (s32) truncation —
pre-scaled <<2, TS30-scaled like every rain movement) until the 6 m
camera-relative box exits (respawn). Only the FloorType_11 puddle drips
(type 3, :3333-3339) ever rest past 32 (splashes reset at 17, snow at 31
in the same tick's draw) — the PoC's floorType stand-in gap (sh1_rain.c
rain_movement_update) keeps the leg presently dead exactly as in engine
rooms without FloorType_11 surfaces, but the type-3 lifecycle's other
half (the 49-reset RainDraw fold) already lives in snow_tick.

Sections:
  ENGINE-LAW  — the decomp parsed LIVE ($SH1_DECOMP; a default chain,
                SKIPped if absent): the :76 macro, the :1372-1377 call
                site, the :3408-3426 body constants, the sym.* census.
  PORT-SOURCE — regex+order asserts over src/sh1_rain.c + src/sh1_snow.c
                (the handler, the two else legs, the dripRefall wiring).
  NUMERIC     — the extracted-verbatim port handler vs an independent
                engine model (multi-tick battery, dt 136 and the 273
                stall, the box-exit respawn, the s16 movement.vy wrap).

CONTROL: on pristine origin/main this gate FAILS (no rain_drip_refall,
no else legs, no dripRefall). On the W221 fix it passes.

Usage: python3 tools/tests/w221_drip_refall_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP_CHAIN = [os.environ.get("SH1_DECOMP"),
                "/home/z/my-project/shdecomp",
                "/home/z/my-project/repos/decomp",
                "/home/z/my-project/audit/decomp"]
PORT_RAIN = os.environ.get("PORT_RAIN",
                           os.path.join(REPO, "src", "sh1_rain.c"))
PORT_SNOW = os.environ.get("PORT_SNOW",
                           os.path.join(REPO, "src", "sh1_snow.c"))
CC = os.environ.get("CC", "cc")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def find_decomp():
    for c in DECOMP_CHAIN:
        if c and os.path.isfile(os.path.join(
                c, "src", "maps", "common", "particles", "particle.c")):
            return c
    return None


def text_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


def extract_function(src, signature):
    """Extract a whole C function (brace-balanced) from real source."""
    i = src.find(signature)
    if i < 0:
        return None
    j = src.find("{", i)
    depth, k = 0, j
    while k < len(src):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
        k += 1
    return None


# ---------------------------------------------------------------- ENGINE LAW
def engine_law():
    decomp = find_decomp()
    if not decomp:
        print("  [SKIP] ENGINE-LAW: no decomp in the chain "
              "(SH1_DECOMP=/home/z/my-project/audit/decomp)")
        return 0
    fails = 0
    t = text_of(os.path.join(decomp, "src", "maps", "common",
                             "particles", "particle.c"))

    # 1. the :76 compile gate
    m = re.search(r"#define\s+MAP_PARTICLE_HAS_800D0690\s+\(MAP_PARTICLE_"
                  r"HAS_RAIN\s*&&\s*!defined\(MAP0_S00\)\s*&&\s*"
                  r"!defined\(MAP1_S02\)\s*&&\s*!defined\(MAP4_S03\)\)",
                  t)
    fails += gate("E1 particle.c:76 MAP_PARTICLE_HAS_800D0690 = HAS_RAIN "
                  "&& !MAP0_S00 && !MAP1_S02 && !MAP4_S03 (live)", bool(m))

    # 2. the call site — the else leg under the #if, in the rest default
    site = re.search(
        r"default:\s*//\s*`WeatherParticleState_Rest`\s*"
        r"curPart->stateStep\+\+;\s*"
        r"if\s*\(curPart->stateStep\s*<\s*SNOW_REST_TICKS_UPDATE_MAX\)\s*"
        r"\{\s*sharedFunc_800CFFF8_0_s00\(pass,\s*curPart,\s*&rand\);\s*\}\s*"
        r"#if\s+MAP_PARTICLE_HAS_800D0690\s*"
        r"else\s*\{\s*sharedFunc_800D0690_1_s03\(pass,\s*curPart,\s*&rand,"
        r"\s*&g_DeltaTime\);\s*\}\s*#endif", t)
    fails += gate("E2 particle.c:1366-1378 the rest default: CFFF8 under "
                  "<32, the 800D0690 else leg under the #if (live)",
                  bool(site))

    # 3. the body — every constant, in engine order
    body = extract_function(t, "void sharedFunc_800D0690_1_s03(")
    ok = body is not None and all(s in body for s in [
        "g_WeatherParticle_PrevPosition.vx - g_WeatherParticle_Position.vx",
        "g_WeatherParticle_PrevPosition.vz - g_WeatherParticle_Position.vz",
        "part->position1.vy  = part->position0.vy - part->movement.vy;",
        "part->position0.vx += TIMESTEP_SCALE_30_FPS(*deltaTime, x);",
        "part->movement.vy += Q12(0.001f);",
        "part->position0.vy += TIMESTEP_SCALE_30_FPS(*deltaTime, "
        "part->movement.vy << 2);",
        "part->position1.vy  = part->position0.vy - Q12(1.0f / 32.0f);",
        "part->position0.vz += TIMESTEP_SCALE_30_FPS(*deltaTime, z);",
        "part->position1.vx  = part->position0.vx;",
        "part->position1.vz  = part->position0.vz;",
        "if ((ABS(part->position0.vx) + ABS(part->position0.vz)) "
        "> Q12(6.0f))",
        "part->stateStep = WeatherParticleState_Spawn;",
    ])
    fails += gate("E3 particle.c:3408-3426 the body verbatim: the box-delta "
                  "x/z, the old-movement pos1.vy, TS30 x/z, "
                  "mv.vy += Q12(0.001f), TS30(mv.vy << 2), the 128 "
                  "(Q12(1/32)) streak, pos1.xz = pos0.xz, ABS+ABS > "
                  "Q12(6.0f) -> Spawn (live)", ok)

    # 4. the SNOW_REST_TICKS_UPDATE_MAX = 32 law
    fails += gate("E4 particle.c:822 SNOW_REST_TICKS_UPDATE_MAX = 32 (live)",
                  "#define SNOW_REST_TICKS_UPDATE_MAX 32" in t)

    # 5. the sym.* census — exactly the 7 overlays
    cfg = os.path.join(decomp, "configs", "JAP0", "maps")
    have = set()
    if os.path.isdir(cfg):
        for fn in os.listdir(cfg):
            if not fn.startswith("sym.") or not fn.endswith(".txt"):
                continue
            if "sharedFunc_800D0690_1_s03" in text_of(os.path.join(cfg, fn)):
                have.add(fn[4:-4].upper())
    want = {"MAP1_S03", "MAP4_S02", "MAP4_S04", "MAP4_S05",
            "MAP5_S00", "MAP6_S00", "MAP6_S03"}
    fails += gate("E5 the symbol census: sharedFunc_800D0690_1_s03 in "
                  "exactly the 7 overlays (live)", have == want,
                  f"got {sorted(have)}")

    # 6. the Q12 truncation law — Q12(0.001f) = 4 (TO_FIXED (s32) cast)
    f32 = struct.unpack("<f", struct.pack("<f", 0.001))[0]
    q12_001 = int(f32 * 4096.0)  # C truncates toward zero on the cast
    fails += gate("E6 Q12(0.001f) = (s32)(4096*0.001f) = 4 (the TO_FIXED "
                  "truncation; float32 exact)", q12_001 == 4,
                  f"got {q12_001}")
    return fails


# --------------------------------------------------------------- PORT SOURCE
def port_source():
    fails = 0
    rain = text_of(PORT_RAIN)
    snow = text_of(PORT_SNOW)

    # 1. the handler — extracted verbatim, every constant
    body = extract_function(rain, "static void rain_drip_refall(")
    ok = body is not None and all(s in body for s in [
        "p->pos1[1] = p->pos[1] - p->mv[1];",
        "p->pos[0] += x * dtQ12 / SNOW_TS30;",
        "p->mv[1]  = (int16_t)(p->mv[1] + 4);",
        "p->pos[1] += (p->mv[1] << 2) * dtQ12 / SNOW_TS30;",
        "p->pos1[1] = p->pos[1] - 128;",
        "p->pos[2] += z * dtQ12 / SNOW_TS30;",
        "p->pos1[0] = p->pos[0];",
        "p->pos1[2] = p->pos[2];",
        "ax + az > RAIN_XZ_RANGE",
        "p->state = 0;",
    ])
    fails += gate("P1 sh1_rain.c: rain_drip_refall extracted with every "
                  "engine constant (the old-mv pos1.vy, TS30 x/z, mv.vy+4, "
                  "TS30(mv.vy<<2), the 128 streak, pos1.xz=pos0.xz, the "
                  "ABS-sum > RAIN_XZ_RANGE respawn)", ok)

    # 2. the pass-1 else leg (the primary call site)
    ok = re.search(r"default:\s*\n\s*p->state\+\+;\s*\n\s*if \(p->state "
                   r"< 32\)\s*\n\s*snow_rest_handler\(S, p, deltaX, "
                   r"deltaZ, 1\);\s*\n(?:\s*/\*.*?\*/\s*\n)+\s*else if "
                   r"\(S->dripRefall\)\s*\n\s*rain_drip_refall\(p, "
                   r"deltaX, deltaZ, dtQ12\);", rain, re.S) is not None
    fails += gate("P2 sh1_rain.c: the pass-1 rest default carries the "
                  "dripRefall else leg after the <32 CFFF8 handler", ok)

    # 3. the pass-0 else leg (the engine's ONE shared switch — compiled
    #    for both passes; dead there via the SnowDraw 31-fold)
    ok = re.search(r"if \(p->state < 32\) snow_rest_handler\(S, p, "
                   r"deltaX, deltaZ, 0\);\s*\n(?:\s*/\*.*?\*/\s*\n)+\s*"
                   r"else if \(S->dripRefall\)\s*\n\s*rain_drip_refall"
                   r"\(p, deltaX, deltaZ, dtQ12\);", rain, re.S) is not None
    fails += gate("P3 sh1_rain.c: the pass-0 rest default mirrors the "
                  "engine's shared switch (the leg present; unreachable "
                  "via the SnowDraw 31-fold, engine-true)", ok)

    # 4. the flag plumbing — the Snow field + the snow_init 7-overlay set
    fails += gate("P4 sh1_snow.c: the Snow.dripRefall field present",
                  "int       dripRefall;" in snow)
    i = rain.find("S->dripRefall =")
    seg = rain[i:rain.find(";", i) + 1] if i >= 0 else ""
    want7 = ["MAP1_S03", "MAP4_S02", "MAP4_S04", "MAP4_S05",
             "MAP5_S00", "MAP6_S00", "MAP6_S03"]
    excl = ["MAP0_S00", "MAP1_S02", "MAP4_S03"]
    ok = (i >= 0 and
          all(f'!strcmp(sc->sh1x.envOverlay, "{o}")' in seg
              for o in want7)
          and not any(f'"{o}"' in seg for o in excl)
          and "sc->sh1x.envOverlay[0]" in seg)
    fails += gate("P5 sh1_rain.c snow_init: dripRefall set from exactly "
                  "the 7-overlay set (the particle.c:76 census — "
                  "MAP0_S00/MAP1_S02/MAP4_S03 absent)", ok)

    # 6. the flag is set BEFORE the boot warm-up (snow_reset at the tail)
    init = extract_function(rain, "static void snow_init(")
    ok = (init is not None and
          init.find("S->dripRefall =") >= 0 and
          init.find("S->dripRefall =") < init.rfind("snow_reset(S);"))
    fails += gate("P6 snow_init: the flag is armed before the boot "
                  "snow_reset warm-up", ok)
    return fails


# ------------------------------------------------------------------- NUMERIC
HARNESS_PRE = r"""
/* w221_drip_refall_harness.c — compiled by w221_drip_refall_test.py.
 * The PORT code below is EXTRACTED VERBATIM from src/sh1_rain.c; the
 * ENGINE model is the independent transcription of particle.c:3408-3426
 * (s16 movement.vy, TS30 = ((x)*dt)/136, the Q12 constants). */
#include <stdio.h>
#include <stdint.h>

#define SNOW_TS30    136        /* TIMESTEP_30_FPS = Q12(1/30)   */
#define RAIN_XZ_RANGE 24576     /* Q12(6.0f)                     */

typedef struct {
    int32_t pos[3];             /* position0  */
    int32_t pos1[3];            /* position1  */
    int16_t mv[3];              /* movement   */
    uint8_t state;
    uint8_t type;
    uint8_t hide;
} SnowPart;

@PORT@

/* ---- the ENGINE reference (independent transcription) ---------------- */
typedef struct {
    int32_t position0[3];
    int32_t position1[3];
    int16_t movement[3];        /* SVECTOR3 — s16, the engine's own wrap */
    uint8_t stateStep;
    uint8_t type;
} EP;

#define ABS_E(x) (((x) < 0) ? -(x) : (x))

static void engine_drip(EP *part, int32_t dt, int32_t x, int32_t z)
{
    part->position1[1] = part->position0[1] - part->movement[1];
    part->position0[0] += ((x) * (dt)) / 136;
    part->movement[1] = (int16_t)(part->movement[1] + 4);  /* Q12(0.001f) */
    part->position0[1] += ((part->movement[1] << 2) * (dt)) / 136;
    part->position1[1] = part->position0[1] - 128;         /* Q12(1/32)   */
    part->position0[2] += ((z) * (dt)) / 136;
    part->position1[0] = part->position0[0];
    part->position1[2] = part->position0[2];
    if ((ABS_E(part->position0[0]) + ABS_E(part->position0[2])) > 24576)
        part->stateStep = 0;
}

static int fails = 0;
#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

static int tick_eq(const SnowPart *p, const EP *e)
{
    return p->pos[0] == e->position0[0] && p->pos[1] == e->position0[1] &&
           p->pos[2] == e->position0[2] &&
           p->pos1[0] == e->position1[0] &&
           p->pos1[1] == e->position1[1] &&
           p->pos1[2] == e->position1[2] &&
           p->mv[1] == e->movement[1] &&
           p->state == e->stateStep;
}
"""

HARNESS_MAIN = r"""
int main(void)
{
    /* A. the multi-tick battery — rest state 31 -> 32.., both dt forms,
     *    a moving box (nonzero x/z camera delta), and the s16 wrap of
     *    movement.vy (starts near +32760, +4/tick crosses 32767). */
    static const struct { int32_t x, z; int dt; int mv0; int n; } cases[] = {
        {  0,     0,   136,    0,  40 },   /* still camera, plain rest   */
        {  500, -300,  136,    0,  40 },   /* the camera-delta drift     */
        {  0,     0,   273,    0,  40 },   /* the V_BLANKS_MAX stall dt */
        {  0,     0,   136, 32760,  6 },   /* the s16 movement.vy wrap  */
        { -900,  700,   136,  -40,  40 },   /* negative start mv          */
    };
    int all_eq = 1;
    for (unsigned c = 0; c < sizeof(cases) / sizeof(cases[0]); c++) {
        SnowPart p; EP e;
        int32_t px = -1000, pz = 2400;      /* rest pos inside the box  */
        p.pos[0] = px; p.pos[1] = -777; p.pos[2] = pz;
        p.pos1[0] = px; p.pos1[1] = -777 + 128; p.pos1[2] = pz;
        p.mv[0] = 0; p.mv[1] = (int16_t)cases[c].mv0; p.mv[2] = 0;
        p.state = 31; p.type = 3; p.hide = 0;
        e.position0[0] = px; e.position0[1] = -777; e.position0[2] = pz;
        e.position1[0] = px; e.position1[1] = -777 + 128; e.position1[2] = pz;
        e.movement[0] = 0; e.movement[1] = (int16_t)cases[c].mv0;
        e.movement[2] = 0;
        e.stateStep = 31; e.type = 3;
        for (int t = 0; t < cases[c].n; t++) {
            p.state++;                       /* the rest branch ++        */
            e.stateStep++;
            rain_drip_refall(&p, cases[c].x, cases[c].z, cases[c].dt);
            engine_drip(&e, cases[c].dt, cases[c].x, cases[c].z);
            if (!tick_eq(&p, &e)) { all_eq = 0; break; }
        }
    }
    CHECK(all_eq, "N1 port rain_drip_refall == engine 800D0690 over the "
          "battery (states, dt 136/273, camera deltas, the s16 mv wrap)");

    /* B. the law constants, one at a time (dt=136: TS30 identity) */
    {
        SnowPart p; EP e;
        p.pos[0] = 0; p.pos[1] = -1000; p.pos[2] = 0;
        p.pos1[0] = 0; p.pos1[1] = 0; p.pos1[2] = 0;
        p.mv[0] = 0; p.mv[1] = 20; p.mv[2] = 0;
        p.state = 32; p.type = 3; p.hide = 0;
        rain_drip_refall(&p, 0, 0, 136);
        CHECK(p.mv[1] == 24, "N2 movement.vy += Q12(0.001f) = 4 (the "
              "TO_FIXED truncation)");
        CHECK(p.pos[1] == -1000 + 24 * 4, "N3 pos0.vy += TS30(dt=136, "
              "mv.vy<<2) = the NEW mv << 2");
        CHECK(p.pos1[1] == p.pos[1] - 128, "N4 pos1.vy = pos0.vy - "
              "Q12(1/32) = 128");
        CHECK(p.pos1[0] == p.pos[0] && p.pos1[2] == p.pos[2],
              "N5 pos1.xz = pos0.xz (the streak follows the head)");
        (void)e;
    }

    /* C. the box-exit respawn — the ABS-sum > Q12(6.0f) test */
    {
        SnowPart p;
        p.pos[0] = 20000; p.pos[1] = -500; p.pos[2] = 10000;  /* sum 30000 */
        p.pos1[0] = 0; p.pos1[1] = 0; p.pos1[2] = 0;
        p.mv[0] = 0; p.mv[1] = 0; p.mv[2] = 0;
        p.state = 40; p.type = 3; p.hide = 0;
        rain_drip_refall(&p, 0, 0, 136);
        CHECK(p.state == 0, "N6 ABS(x)+ABS(z) > Q12(6.0f) -> Spawn "
              "(20000+10000 = 30000 > 24576)");
        p.pos[0] = 12288; p.pos[2] = -12288;                  /* sum 24576 */
        p.state = 40;
        rain_drip_refall(&p, 0, 0, 136);
        CHECK(p.state == 40, "N7 the boundary itself stays (24576 > 24576 "
              "is FALSE — the strict engine test)");
    }

    /* D. the old-movement pos1.vy pre-store (engine :3413 — before the
     *    += Q12(0.001f) and the vy update reorder it) */
    {
        SnowPart p;
        p.pos[0] = 0; p.pos[1] = -4000; p.pos[2] = 0;
        p.pos1[0] = 0; p.pos1[1] = 999; p.pos1[2] = 0;
        p.mv[0] = 0; p.mv[1] = 50; p.mv[2] = 0;
        p.state = 33; p.type = 3; p.hide = 0;
        rain_drip_refall(&p, 0, 0, 136);
        /* pos1.vy is finally the 128 tail, but the FIRST store consumed
         * the OLD mv (=50): the sequence is verifiable via the engine
         * twin — covered by N1's per-tick equality; here we pin that
         * the final tail is the 128 constant, not movement-dependent */
        CHECK(p.pos1[1] == p.pos[1] - 128, "N8 the final pos1.vy is the "
              "fixed 128 streak (NOT the movement tail)");
    }

    printf("%s\n", fails ? "[laws] FAIL" : "[laws] ALL PASS");
    return fails ? 1 : 0;
}
"""


def numeric():
    rain = text_of(PORT_RAIN)
    body = extract_function(rain, "static void rain_drip_refall(")
    if body is None:
        return gate("N0 the port handler extracts from src/sh1_rain.c",
                    False)
    src = (HARNESS_PRE.replace("@PORT@", body) + HARNESS_MAIN)
    with tempfile.TemporaryDirectory(prefix="w221dr_") as tmp:
        cpath = os.path.join(tmp, "harness.c")
        binp = os.path.join(tmp, "harness")
        open(cpath, "w").write(src)
        r = subprocess.run([CC, "-O2", "-std=c99", "-Wall", "-Wextra",
                           "-Wno-unused-parameter", "-o", binp, cpath],
                          capture_output=True, text=True)
        if r.returncode:
            return gate("N0 the harness compiles (port code + engine "
                        "model)", False, r.stderr[-500:])
        gate("N0 the harness compiles (the extracted port handler + the "
             "engine model)", True)
        r = subprocess.run([binp], capture_output=True, text=True)
        print("    " + r.stdout.strip().replace("\n", "\n    "))
        return gate("N9 the numeric law holds (exit 0)", r.returncode == 0)


def main():
    print("=" * 72)
    print("W221 DRIP REFALL: sharedFunc_800D0690_1_s03 (particle.c:3408)")
    print("=" * 72)
    print("== ENGINE-LAW (the live decomp) ==")
    fails = engine_law()
    print("== PORT-SOURCE (src/sh1_rain.c + src/sh1_snow.c) ==")
    fails += port_source()
    print("== NUMERIC (the compiled extracted handler vs the engine) ==")
    fails += numeric()
    print()
    if fails:
        print(f"FAIL: {fails} check(s)")
        return 1
    print("ALL PASS — the 800D0690 drip re-fall (the 7-overlay else leg)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
