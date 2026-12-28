#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""snow_boot_laws_test.py — W142: the snow-family boot-law gates.

One section per W142 finding, each pinned to the engine's own law (every
assertion cites the decompilation line it restates — parsed LIVE from the
decomp, never hardcoded):

  F1 (audit/w142-snow-boot-density): the boot IS the NO_VALUE
     SystemUpdate — game_boot.c:291 — whose branch (particle.c:396-400)
     copies g_MapOverlayHdr.field_17 (map0_s00 header.c:51 = 2) into
     g_SysWork.field_2349. The engine boots the density selector at 2,
     NOT the BSS 0 the old comment claimed; 0 and 2 are behaviorally
     inert (both pick density 3 via (field_2349 == 1) ? 1 : 3,
     particle.c:696 and :1293).

  F2 (audit/w142-snow-cammoved-wrap): Particle_CameraMovedCheck computes
     dist = SquareRoot0(SQUARE(ABS_DIFF(vx)) + SQUARE(ABS_DIFF(vz)))
     (particle.c:646-647) with SQUARE(x)=((x)*(x)) (arithmetic.h:9-10)
     on q19_12 = signed int (types.h:26) — the products and the sum
     wrap mod 2^32 on MIPS, and SquareRoot0(long) (psyq/libgte.h:429)
     reads the low 32 bits as an unsigned sqrt. The port must follow the
     u32 wrap law (uint32_t mul/add), NOT the old int64 + 0xFFFFFFFF
     clamp.

  F3 (audit/w142-snow-spawn-pos1): Particle_Spawn case 0 zeroes
     position1 right after the XZ randomize and before the trailing
     stateStep++ (particle.c:3538-3540) — a latent verbatim-parity
     store the port must carry.

  F4 (audit/w142-snow-cites): the stale decomp-line cites are re-pointed
     to the verified lines (see the CITES section); the engine content
     at every corrected line is asserted LIVE in the ENGINE-LAW section.

Sections:
  ENGINE-LAW  — the decomp parsed live ($SH1_DECOMP, default
                /home/z/my-project/audit/decomp); SKIPped if absent.
  PORT-SOURCE — regex asserts over src/sh1_snow.c / src/sh1_rain.c /
                src/sh1_water.c (comment-stripped for the code laws).
  NUMERIC     — a tiny compiled harness: the port's REAL snow_isqrt and
                the port's REAL wrap formulation (both extracted from
                src/*.c) vs the independent engine model (64-bit
                products masked to the MIPS low-32 law) — including the
                divergence case that proves the old clamp was wrong
                (dx = Q12(16 m): engine camMoved FALSE, clamp TRUE).

CONTROL: on pristine main (72913af) this gate FAILS (snowDensitySel = 0,
the int64 clamp, no pos1 zeroing, none of the corrected cites).

Usage: python3 tools/tests/snow_boot_laws_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/audit/decomp")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def strip_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def text_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").read()


def lines_of(path):
    return text_of(path).splitlines()


def decomp_path(*rel):
    return os.path.join(DECOMP, *rel)


# ---------------------------------------------------------------- ENGINE LAW
def engine_law():
    print("== THE ENGINE LAW (decomp parsed LIVE at %s) ==" % DECOMP)
    fails = 0
    paths = {
        "game_boot.c": decomp_path("src", "bodyprog", "game_boot",
                                   "game_boot.c"),
        "particle.c": decomp_path("src", "maps", "common", "particles",
                                  "particle.c"),
        "header.c": decomp_path("src", "maps", "map0_s00", "header.c"),
        "types.h": decomp_path("include", "decomp", "types.h"),
        "libgte.h": decomp_path("include", "psyq", "libgte.h"),
        "arithmetic.h": decomp_path("include", "bodyprog", "math",
                                    "arithmetic.h"),
        "collision.c": decomp_path("src", "bodyprog", "collision",
                                   "collision.c"),
    }
    if not all(os.path.isfile(p) for p in paths.values()):
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)
        return 0

    gb = lines_of(paths["game_boot.c"])
    pc = lines_of(paths["particle.c"])
    hd = lines_of(paths["header.c"])
    ty = lines_of(paths["types.h"])
    lg = lines_of(paths["libgte.h"])
    ar = lines_of(paths["arithmetic.h"])
    co = lines_of(paths["collision.c"])

    # ---- F1: the boot IS the NO_VALUE SystemUpdate --------------------
    fails += gate("game_boot.c:291 is the NO_VALUE SystemUpdate call",
                  "weatherParticleSystemUpdate(0, mapOvlId, NO_VALUE)"
                  in gb[290])
    fails += gate("particle.c:396-400: the NO_VALUE branch copies "
                  "field_17 into field_2349",
                  "if (arg3 == NO_VALUE)" in pc[395] and
                  "g_SysWork.field_2349 = g_MapOverlayHdr.field_17;"
                  in pc[397])
    fails += gate("map0_s00 header.c:51: .field_17 = 2",
                  ".field_17" in hd[50] and "= 2" in hd[50])
    fails += gate("particle.c:696: the SnowInit density select "
                  "((field_2349 == 1) ? 1 : 3)",
                  "density = (g_SysWork.field_2349 == 1) ? 1 : 3;"
                  in pc[695])
    fails += gate("particle.c:1293: the pass-0 density select "
                  "((field_2349 == 1) ? 1 : 3)",
                  "density = (g_SysWork.field_2349 == 1) ? 1 : 3;"
                  in pc[1292])

    # ---- F2: the CameraMovedCheck SQUARE/ABS_DIFF form -----------------
    fails += gate("particle.c:646-647: dist = SquareRoot0(SQUARE(ABS_DIFF"
                  "(vx)) + SQUARE(ABS_DIFF(vz)))",
                  "dist = SquareRoot0(SQUARE(ABS_DIFF(" in pc[645] and
                  "SQUARE(ABS_DIFF(g_WeatherParticle_Position.vz" in pc[646])
    fails += gate("types.h:26: q19_12 is signed int",
                  "typedef signed int" in ty[25] and "q19_12" in ty[25])
    fails += gate("psyq/libgte.h:429: SquareRoot0(long)",
                  "SquareRoot0(long a)" in lg[428])
    fails += gate("arithmetic.h:9-10: SQUARE(x) = ((x) * (x))",
                  "#define SQUARE(x)" in ar[8] and "((x) * (x))" in ar[9])

    # ---- F3: the spawn position1 zeroing -------------------------------
    fails += gate("particle.c:3538-3540: position1 vz/vy/vx = Q12(0.0f)",
                  "localPart->position1.vz = Q12(0.0f);" in pc[3537] and
                  "localPart->position1.vy = Q12(0.0f);" in pc[3538] and
                  "localPart->position1.vx = Q12(0.0f);" in pc[3539])
    # the ordering point: after PositionRandomize (3535), before
    # stateStep++ (3570)
    fails += gate("particle.c:3535 is the XZ randomize (the zeroing "
                  "follows it)",
                  "Particle_PositionRandomize(rand, &part->position0"
                  in pc[3534])
    fails += gate("particle.c:3570: the spawn's trailing stateStep++",
                  "localPart->stateStep++;" in pc[3569])
    # no reader in the snow bank: HeavyWindy-only writes at 3399-3403,
    # pass-0 policing zeroes type >= 2 at 1321-1325
    fails += gate("particle.c:3399-3403: position1 written only for "
                  "HeavyWindy types 3/243",
                  "SnowType_HeavyWindy" in pc[3398] and
                  "part->position1.vx = part->position0.vx;" in pc[3400])
    fails += gate("particle.c:1321-1325: pass-0 policing zeroes type >= 2",
                  "if (curPart->type >= 2)" in pc[1320] and
                  "curPart->type = 0;" in pc[1323])

    # ---- F4: the corrected cites, content-asserted LIVE -----------------
    fails += gate("particle.c:3208-3216: the Unk1 vy ramp (localRand2)",
                  "s32 localRand2 = Rng_Rand16();" in pc[3209] and
                  "limitRange(localPart->movement.vy, 5, 1000);" in pc[3214])
    fails += gate("particle.c:3248: Collision_SurfaceGet (snow path)",
                  "Collision_SurfaceGet(&surface," in pc[3247])
    fails += gate("particle.c:3240-3267: the ground-contact block",
                  "if (localPart->position0.vy >= Q12(0.0f))" in pc[3239]
                  and pc[3266].strip() == "}")
    fails += gate("collision.c:194: WALL_HEIGHT = Q12(0.5f)",
                  "#define WALL_HEIGHT" in co[193] and "Q12(0.5f)" in co[193])
    fails += gate("particle.c:888: the per-tick rand draw precedes the "
                  "wind ramp (:892)",
                  "rand = Rng_Rand16();" in pc[887] and
                  "if (sharedData_800E0CAC_0_s00 >= 2)" in pc[891])
    fails += gate("particle.c:918: the wind-ramp block closes at 918",
                  pc[917].strip() == "}" and
                  "// Wind is disabled" in pc[918])
    fails += gate("particle.c:513-592: the i==0 800DD592 switch",
                  "if (i == 0)" in pc[513] and
                  "sharedData_800DD592_0_s00 = 1;" in pc[519])
    fails += gate("particle.c:599: the field_234A completion set",
                  "g_SysWork.field_234A = true;" in pc[598])
    fails += gate("particle.c:631-634: the tail zeroing beyond both banks",
                  "for (i = g_WeatherParticle_ActiveCount[0] + "
                  "g_WeatherParticle_ActiveCount[1]" in pc[630] and
                  "stateStep = 0;" in pc[632])
    for ln, needle, what in [
        (3886, "if (g_SysWork.field_234A)", "D0B18 lock gate"),
        (3888, "g_SysWork.field_2349 = arg0;", "D0B18 field_2349 = arg0"),
        (3927, "sharedData_800E0CB4_0_s00 &= 0xFFF;", "D0B18 E0CB4 re-pack"),
        (3944, "g_SysWork.field_234A = false;", "D0B18 lock drop"),
        (3950, "PrevPosition.vy = Q12(0.0005f)", "D0B18 vy-ramp feed"),
        (3958, "sharedData_800E0CB8_0_s00 = (sharedData_800E0CB8_0_s00 "
               "& ~0xF)", "D0B18 E0CB8 settings byte"),
        (3962, "return false;", "D0B18 return false"),
    ]:
        fails += gate("particle.c:%d: %s" % (ln, what),
                      needle in pc[ln - 1])
    # the D0B18 arg math behind the wind-provenance reword: E0CAC =
    # IDX_WRAP(arg0 - 1, 4) = (u32)(arg0-1) % 4
    fails += gate("particle.c:3906: E0CAC = IDX_WRAP(arg0 - 1, 4)",
                  "IDX_WRAP(arg0 - 1, 4)" in pc[3905])
    arith = text_of(paths["arithmetic.h"])
    fails += gate("arithmetic.h: IDX_WRAP(idx, count) = "
                  "((u32)(idx) % (count))",
                  "#define IDX_WRAP(idx, count)" in arith and
                  "((u32)(idx) % (count))" in arith)
    for arg in (3, 4, 7, 8):
        e = (arg - 1) % 4
        fails += gate("D0B18 arg %d -> E0CAC = %d (in {2,3})" % (arg, e),
                      e in (2, 3))
    for arg in (1, 2, 5, 6):
        e = (arg - 1) % 4
        fails += gate("D0B18 arg %d -> E0CAC = %d (wind OFF, < 2)"
                      % (arg, e), e < 2)
    fails += gate("particle.c:3904: the IDX_WRAP is gated on class != 0 "
                  "(arg 0 never writes E0CAC)",
                  "if (sharedData_800E0CA8_0_s00 != 0)" in pc[3903])
    return fails


# ---------------------------------------------------------------- PORT SOURCE
def port_source():
    print("== THE PORT SOURCE (the W142 laws in src/) ==")
    fails = 0
    snow = text_of(os.path.join(REPO, "src", "sh1_snow.c"))
    rain = text_of(os.path.join(REPO, "src", "sh1_rain.c"))
    water = text_of(os.path.join(REPO, "src", "sh1_water.c"))
    snow_code = strip_comments(snow)
    rain_code = strip_comments(rain)

    # ---- F1 ---------------------------------------------------------------
    fails += gate("snow_init boots snowDensitySel = 2 "
                  "(game_boot.c:291 + header.c:51)",
                  "S->snowDensitySel = 2;" in rain_code)
    fails += gate("the old BSS-0 boot is gone",
                  "S->snowDensitySel = 0;" not in rain_code)
    fails += gate("the boot provenance cites game_boot.c:291 + "
                  "particle.c:396-400 + header.c:51",
                  "game_boot.c:291" in rain and
                  "particle.c:396-400" in rain and
                  "header.c:51 = 2" in rain)
    fails += gate("the comment keeps the 0-vs-2 inertness honest "
                  "(particle.c:696/:1293)",
                  "particle.c:696/:1293" in rain)

    # ---- F2 ---------------------------------------------------------------
    fails += gate("the wrap law uses uint32_t mul/add (the MIPS s32 "
                  "wrap bits)",
                  "uint32_t dxu = (uint32_t)dx, dzu = (uint32_t)dz;"
                  in rain_code and
                  "uint32_t d2 = dxu * dxu + dzu * dzu;" in rain_code)
    fails += gate("the old int64 + 0xFFFFFFFF clamp is gone",
                  "0xFFFFFFFFll" not in rain and
                  "int64_t d2" not in rain_code)
    fails += gate("the wrap law is documented at the site "
                  "(particle.c:646-647, arithmetic.h:9, types.h:26, "
                  "libgte.h:429)",
                  "particle.c:646-647" in rain and
                  "arithmetic.h:9" in rain and "types.h:26" in rain and
                  "libgte.h:429" in rain)
    fails += gate("the dyaw clause is unchanged (ABS_DIFF + 512)",
                  "dyaw > 512" in rain_code and
                  "if (dyaw < 0) dyaw = -dyaw;" in rain_code)

    # ---- F3 ---------------------------------------------------------------
    fails += gate("snow_spawn zeroes pos1 (the chained store)",
                  "p->pos1[0] = p->pos1[1] = p->pos1[2] = 0;"
                  in snow_code)
    fails += gate("the pos1 zeroing sits AFTER the XZ randomize and "
                  "BEFORE state = 1 (the engine's order)",
                  snow_code.find("snow_position_randomize(S, p, randv);")
                  < snow_code.find("p->pos1[0] = p->pos1[1] = "
                                   "p->pos1[2] = 0;")
                  < snow_code.find("p->state  = 1;"))
    fails += gate("the pos1 zeroing cites particle.c:3538-3540",
                  "particle.c:3538-3540" in snow)

    # ---- F4: the re-pointed cites ------------------------------------------
    fails += gate("sh1_snow.c: the Unk1 vy ramp cite is 3208-3216",
                  "3208-3216" in snow and "3192-3200" not in snow)
    fails += gate("sh1_snow.c: the Collision_SurfaceGet cite is L3248",
                  "L3248" in snow and "L3232" not in snow)
    fails += gate("sh1_snow.c: the ground-contact cite is L3240..3267",
                  "L3240..3267" in snow and "L3224..3251" not in snow)
    fails += gate("sh1_snow.c: the WALL_HEIGHT cite is collision.c L194",
                  "collision.c L194" in snow and "collision.c L192"
                  not in snow)
    fails += gate("sh1_rain.c: the SnowInit density cite is line 696",
                  "WeatherParticle_SnowInit line 696" in rain and
                  "line 676" not in rain)
    fails += gate("sh1_rain.c: the pass-0 density cite is line 1293",
                  "WeatherParticle_Update line" in rain and
                  " 1293)" in rain and " 1273)" not in rain)
    fails += gate("sh1_rain.c: the 800DD592 switch cite is 513-592",
                  rain.count("lines 513-592") == 2 and
                  "465-545" not in rain)
    fails += gate("sh1_rain.c: the field_234A completion cite is 599",
                  "(line 599)" in rain and "(line 551)" not in rain)
    fails += gate("sh1_rain.c: the tail-zeroing cite is 631-634",
                  "WeatherParticle_SystemUpdate lines 631-634" in rain and
                  "lines 583-586" not in rain)
    fails += gate("sh1_rain.c: the rand-before-ramp cite is 888 vs "
                  "891-933 (ORDER claim kept)",
                  "line 888 vs lines 891-933" in rain and
                  "line 888 vs lines 892-918" not in rain and
                  "868 vs lines 872-913" not in rain)
    for old, new in [("engine line 3870", "engine line 3886"),
                     ("lines 3872-3940", "lines 3888-3956"),
                     ("engine line 3946", "engine line 3962"),
                     ("lines 3872-3873", "lines 3888-3889"),
                     ("particle.c lines 3911-3924",
                      "particle.c lines 3927-3940"),
                     ("engine line 3942", "engine line 3958"),
                     ("lines 3926-3929", "lines 3942-3945"),
                     ("lines 3932-3939", "lines 3947-3956")]:
        fails += gate("sh1_rain.c: D0B18 cite %s -> %s" % (old, new),
                      new in rain and old not in rain)
    fails += gate("sh1_water.c: the GTE chain cite is 2562-2588 "
                  "(Particle_SnowDraw, not func_800CD8E8's 2024-2031)",
                  "particle.c:2562-2588" in water and
                  "Particle_SnowDraw's GTE chain" in water and
                  "particle.c:2024-2032" not in water)

    # ---- F4: the identifier refreshes (comment names only) ----------------
    fails += gate("WEATHER_PARTICLE_COUNT_MAX replaces "
                  "PARTICLE_COUNT_MAX (sh1_snow.c/sh1_rain.c comments)",
                  "WEATHER_PARTICLE_COUNT_MAX" in snow and
                  "WEATHER_PARTICLE_COUNT_MAX" in rain and
                  "/* PARTICLE_COUNT_MAX" not in snow)
    fails += gate("g_WeatherParticle_ActiveCount / SpawnCount / "
                  "CameraMoved / Position / PrevPosition replace the old "
                  "g_Particle* names",
                  "g_ParticlesAddedCount" not in snow + rain and
                  "g_ParticleSpawnCount" not in snow + rain and
                  "g_ParticleCameraMoved" not in snow + rain and
                  "g_Particle_Position" not in snow + rain and
                  "g_Particle_PrevPosition" not in snow + rain and
                  "g_WeatherParticle_ActiveCount[0]" in snow and
                  "g_WeatherParticle_Position x/z" in snow and
                  "g_WeatherParticle_CameraMoved" in snow)
    fails += gate("WeatherParticle_SnowInit / WeatherParticle_SystemUpdate "
                  "replace Particle_SnowInitialize / particleSystemUpdate",
                  "Particle_SnowInitialize" not in snow + rain and
                  re.search(r"(?<!Weather)Particle_SystemUpdate",
                            snow + rain) is None and
                  "WeatherParticle_SnowInit" in snow + rain and
                  "WeatherParticle_SystemUpdate" in snow + rain)
    fails += gate("WORLD_ENV_PRESETS[1].snowColor replaces "
                  "MAP_EFFECTS_INFOS[1].field_21 (snow chunk + water)",
                  "WORLD_ENV_PRESETS[1].snowColor" in snow and
                  "WORLD_ENV_PRESETS[1].snowColor" in water and
                  "MAP_EFFECTS_INFOS[1].field_21" not in snow + water)

    # ---- F4: the wind-provenance reword ------------------------------------
    fails += gate("sh1_snow.c: wind >= 2 provenance = D0B18 args 3/4/7/8, "
                  "no shipped call site (the only callers pass 6)",
                  "sharedFunc_800D0B18 args 3/4/7/8" in snow and
                  "the only callers pass 6" in snow and
                  "map-header field_17 of 3/4/7/8" not in snow)
    return fails


# ------------------------------------------------------------------- NUMERIC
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


HARNESS_PRE = r"""
/* snow_boot_laws_harness.c — compiled by snow_boot_laws_test.py.
 * The PORT code below is EXTRACTED VERBATIM from the real sources (the
 * gate refuses to run if the extraction fails); the ENGINE model is the
 * independent MIPS reference (64-bit products masked to the low-32 law
 * + an independent floor-sqrt). */
#include <stdio.h>
#include <stdint.h>
#include <math.h>

/* ---- the PORT's GTE SquareRoot0 model — extracted from src/sh1_snow.c */
@ISQRT@

/* ---- the PORT's CameraMovedCheck wrap formulation — extracted VERBATIM
 * from src/sh1_rain.c (the two law lines, wrapped in a function) ------ */
static uint32_t port_d2(int32_t dx, int32_t dz) {
    @L1@
    @L2@
    return d2;
}

/* ---- the ENGINE reference models (independent formulations) -------- */
static uint32_t engine_d2(int32_t dx, int32_t dz) {
    /* MIPS: SQUARE runs on s32 (q19_12, types.h:26) — mult/mflo take the
     * LOW 32 bits of each true product; the s32 add wraps. Model: true
     * 64-bit products of the bit patterns, masked to 32, added mod 2^32. */
    uint64_t px = (uint64_t)(uint32_t)dx * (uint64_t)(uint32_t)dx;
    uint64_t pz = (uint64_t)(uint32_t)dz * (uint64_t)(uint32_t)dz;
    return (uint32_t)((px & 0xFFFFFFFFull) + (pz & 0xFFFFFFFFull));
}

static uint32_t ref_isqrt(uint32_t n) {   /* independent floor sqrt */
    if (n == 0) return 0;
    uint32_t r = (uint32_t)sqrt((double)n);
    while (r > 0 && (uint64_t)r * r > n) r--;
    while ((uint64_t)(r + 1) * (r + 1) <= n) r++;
    return r;
}

/* the OLD (pre-W142) law: int64 sum clamped to 0xFFFFFFFF before sqrt */
static int old_cam_moved(int32_t dx, int32_t dz) {
    uint64_t math_d2 = (uint64_t)(uint32_t)dx * (uint64_t)(uint32_t)dx
                     + (uint64_t)(uint32_t)dz * (uint64_t)(uint32_t)dz;
    uint64_t clamped = math_d2 > 0xFFFFFFFFull ? 0xFFFFFFFFull : math_d2;
    return snow_isqrt((uint32_t)clamped) > 10000;
}

static int engine_cam_moved(int32_t dx, int32_t dz) {
    return snow_isqrt(engine_d2(dx, dz)) > 10000;
}

static int fails = 0;
#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)
"""

HARNESS_MAIN = r"""
int main(void) {
    static const int32_t battery[][2] = {
        {0, 0}, {1, 0}, {-1, 1}, {100, 100}, {10000, 10000},
        {65535, 65535}, {65536, 0}, {-65536, 0}, {65536, 65536},
        {196608, -65536}, {327680, 327680}, {123456, -654321},
        {0x7FFFFFFF, 0x7FFFFFFF}, {(int32_t)0x80000000, 0},
        {(int32_t)0x80000000, (int32_t)0x80000000},
        {(int32_t)0xDEADBEEF, (int32_t)0x12345678},
    };
    int eq_d2 = 1, eq_moved = 1;
    for (unsigned i = 0; i < sizeof(battery) / sizeof(battery[0]); i++) {
        int32_t dx = battery[i][0], dz = battery[i][1];
        if (port_d2(dx, dz) != engine_d2(dx, dz)) eq_d2 = 0;
        if ((snow_isqrt(port_d2(dx, dz)) > 10000)
            != engine_cam_moved(dx, dz)) eq_moved = 0;
    }
    CHECK(eq_d2, "F2: port u32 mul/add == MIPS s32-wrap bits (battery)");
    CHECK(eq_moved, "F2: port camMoved == engine camMoved (battery)");

    /* the divergence case: dx = Q12(16 m) -> dx^2 = 2^32 wraps to 0 */
    CHECK(engine_d2(65536, 0) == 0, "F2: Q12(16m)^2 wraps to 0 (engine)");
    CHECK(engine_cam_moved(65536, 0) == 0,
          "F2: engine camMoved FALSE on the 16 m hard cut (wrapped bits)");
    CHECK(old_cam_moved(65536, 0) == 1,
          "F2: the OLD clamp law said TRUE here (the pre-W142 divergence)");
    CHECK(engine_cam_moved(10000, 10000) == 1,
          "F2: a real ~2.44 m*sqrt(2) move still fires (dist 14142 > 10000)");
    CHECK(engine_cam_moved(7071, 7071) == 0,
          "F2: a sub-threshold move stays FALSE (2*7071^2 = 99998082, "
          "isqrt = 9999 <= 10000)");

    /* SquareRoot0 model: the port's isqrt == independent floor sqrt */
    int eq_isqrt = 1;
    static const uint32_t nb[] = {
        0, 1, 2, 3, 4, 5, 15, 16, 17, 99, 100, 101, 9999, 10000, 10001,
        10201, 99980001, 4293000000u, 0x7FFFFFFF, 0x80000000,
        0xFFFFFFFE, 0xFFFFFFFF,
    };
    for (unsigned i = 0; i < sizeof(nb) / sizeof(nb[0]); i++)
        if (snow_isqrt(nb[i]) != ref_isqrt(nb[i])) eq_isqrt = 0;
    for (uint32_t r = 1; r < 65536; r += 133) {
        if (snow_isqrt(r * r) != r) eq_isqrt = 0;
        if (snow_isqrt(r * r + 1) != r) eq_isqrt = 0;
    }
    CHECK(eq_isqrt, "F2: snow_isqrt == SquareRoot0 unsigned floor sqrt");

    /* F1: the density select ternary — transcribed from particle.c:696
     * (density = (g_SysWork.field_2349 == 1) ? 1 : 3) */
    int d0 = (0 == 1) ? 1 : 3, d2_ = (2 == 1) ? 1 : 3, d1 = (1 == 1) ? 1 : 3;
    CHECK(d0 == 3 && d2_ == 3,
          "F1: selector 0 and 2 both pick density 3 (the boot inertness)");
    CHECK(d1 == 1, "F1: selector 1 (D0B18(1)) picks density 1");

    printf("[laws] %s (%d fails)\n", fails ? "FAIL" : "ALL PASS", fails);
    return fails ? 1 : 0;
}
"""


def numeric():
    print("== THE NUMERIC HARNESS (compiled from the REAL port code) ==")
    fails = 0
    snow = text_of(os.path.join(REPO, "src", "sh1_snow.c"))
    rain = text_of(os.path.join(REPO, "src", "sh1_rain.c"))
    isqrt = extract_function(snow, "static uint32_t snow_isqrt")
    fails += gate("the port's snow_isqrt extracted from src/sh1_snow.c",
                  isqrt is not None)
    l1 = ("uint32_t dxu = (uint32_t)dx, dzu = (uint32_t)dz;")
    l2 = ("uint32_t d2 = dxu * dxu + dzu * dzu;")
    rain_code = strip_comments(rain)
    ok_l = (l1 in rain_code) and (l2 in rain_code)
    fails += gate("the port's wrap lines extracted from src/sh1_rain.c",
                  ok_l)
    if isqrt is None or not ok_l:
        print("  (SKIP: the port law lines are absent — the source "
              "section above already FAILED)")
        return fails
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w142_laws_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        src = (HARNESS_PRE.replace("@ISQRT@", isqrt)
               .replace("@L1@", l1).replace("@L2@", l2)) + HARNESS_MAIN
        open(csrc, "w").write(src)
        exe = os.path.join(tmp, "harness")
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra",
             "-Wno-unused-parameter", csrc, "-lm", "-o", exe],
            capture_output=True, text=True)
        if comp.returncode != 0:
            fails += gate("the harness compiles (port code + engine model)",
                          False, comp.stderr[-400:])
            return fails
        fails += gate("the harness compiles (port code + engine model)", True)
        run = subprocess.run([exe], capture_output=True, text=True,
                             timeout=120)
        print("    " + run.stdout.replace("\n", "\n    ").rstrip())
        fails += gate("every numeric law holds (exit 0)",
                      run.returncode == 0, f"rc={run.returncode}")
    return fails


def main():
    print("=" * 72)
    print("W142 SNOW BOOT-LAWS TEST (sections: ENGINE-LAW, PORT-SOURCE, "
          "NUMERIC)")
    print("=" * 72)
    fails = engine_law()
    fails += port_source()
    fails += numeric()
    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
