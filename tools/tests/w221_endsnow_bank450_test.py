#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w221_endsnow_bank450_test.py — W221: the MAP7_S03 450-bank gates.

THE LAW (audit W221 finding 2, independently re-verified against the live
decomp): WEATHER_PARTICLE_COUNT_MAX is a PER-COMPILE constant —

    include/maps/common/particle.h:6-10:
        #if defined(MAP7_S03)
            #define WEATHER_PARTICLE_COUNT_MAX 450
        #else
            #define WEATHER_PARTICLE_COUNT_MAX 300
        #endif

— and every count law derives from it: WeatherParticle_SnowInit's
SNOW_COUNT_MAX = WEATHER_PARTICLE_COUNT_MAX and SNOW_SPAWN_COUNT_MAX =
WEATHER_PARTICLE_COUNT_MAX/2 (particle.c:659-660 -> the 450-bank warm-up
runs 225 iterations, x spawnMult 2 (SnowType_Heavy) = 450 flakes on the
endings boot, vs 300/150 on every other compile), the transition driver's
sine amplitude/addend and the 800DD592 count thresholds
(particle.c:442-443/:474/:488/:500/:508/:531/:539 — the 225/450 and
(450/4)+1 / (450/2)+1 families), the warm-up clamps (:751/:755), the
reset/type loops (:678-681/:691/:700) and the beyond-banks tail zero
(:631-634). The PoC hardcoded the 300 family (the old sh1_snow.c
SNOW_COUNT_MAX 300 / SNOW_SPAWN_COUNT_MAX 150 + the literal-150 sine law
in sh1_rain.c) — the endings map (the one MAP7_S03 room: ER03FD, the
ENDAA/ENDBA walk overlay the PoC already models via mapIdxGate) booted
300 flakes instead of 450 (a 33% density loss).

The port (the engine's per-compile #if as the per-map runtime bound):
the BUFFER takes the 450 max (one binary across overlays), the ACTIVE
bound is Snow.countMax — 450 on the endings overlay (the mapIdxGate
set), 300 elsewhere — read by every count-law site; the water post-pass
caps/loops follow the 450 buffer bound.

Sections:
  ENGINE-LAW  — the decomp parsed LIVE ($SH1_DECOMP; a default chain,
                SKIPped if absent): particle.h:6-10, every particle.c
                count-law site.
  PORT-SOURCE — regex asserts over src/sh1_snow.c + src/sh1_rain.c +
                src/sh1_water.c + src/sh1_main.c (the 450 buffer, the
                countMax field and its snow_init set, every active-site
                conversion, the flat 150s gone).
  NUMERIC     — the compiled REAL port code (the w198 unity-include
                law): a zeroed Scene carrying only sh1x.envOverlay, per
                overlay — the boot bank count (450/300), the tail zero
                over the full 450 bound, the snow->rain cross-fade
                bounded by the per-map active max + the 512-tick
                completion.

CONTROL: on pristine origin/main this gate FAILS (no countMax, no
WEATHER_PARTICLE_COUNT_MAX, the flat 150 sine law). On the W221 fix it
passes.

Usage: python3 tools/tests/w221_endsnow_bank450_test.py   (needs cc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP_CHAIN = [os.environ.get("SH1_DECOMP"),
                "/home/z/my-project/shdecomp",
                "/home/z/my-project/repos/decomp",
                "/home/z/my-project/audit/decomp"]
PORT_SNOW = os.environ.get("PORT_SNOW",
                           os.path.join(REPO, "src", "sh1_snow.c"))
PORT_RAIN = os.environ.get("PORT_RAIN",
                           os.path.join(REPO, "src", "sh1_rain.c"))
PORT_WATER = os.environ.get("PORT_WATER",
                           os.path.join(REPO, "src", "sh1_water.c"))
PORT_MAIN = os.environ.get("PORT_MAIN",
                          os.path.join(REPO, "src", "sh1_main.c"))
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


# ---------------------------------------------------------------- ENGINE LAW
def engine_law():
    decomp = find_decomp()
    if not decomp:
        print("  [SKIP] ENGINE-LAW: no decomp in the chain "
              "(SH1_DECOMP=/home/z/my-project/audit/decomp)")
        return 0
    fails = 0
    hdr = text_of(os.path.join(decomp, "include", "maps", "common",
                               "particle.h"))
    m = re.search(r"#if defined\(MAP7_S03\)\s*"
                  r"#define WEATHER_PARTICLE_COUNT_MAX 450\s*"
                  r"#else\s*"
                  r"#define WEATHER_PARTICLE_COUNT_MAX 300\s*"
                  r"#endif", hdr)
    fails += gate("E1 particle.h:6-10 WEATHER_PARTICLE_COUNT_MAX = 450 "
                  "on MAP7_S03, 300 otherwise (live)", bool(m))
    fails += gate("E2 particle.h:4 SNOW_COUNT_LIGHT_MAX = 300 — the FLAT "
                  "constant (NOT overlay-scaled — the wind-speed source)",
                  "#define SNOW_COUNT_LIGHT_MAX 300" in hdr)
    fails += gate("E3 particle.h:104 the buffer is declared "
                  "[WEATHER_PARTICLE_COUNT_MAX] (the per-compile bound)",
                  "s_WeatherParticle "
                  "g_WeatherParticle_Buffer[WEATHER_PARTICLE_COUNT_MAX]"
                  in hdr)

    t = text_of(os.path.join(decomp, "src", "maps", "common",
                             "particles", "particle.c"))
    # the SnowInit macros (:659-661)
    ok = ("#define SNOW_COUNT_MAX       WEATHER_PARTICLE_COUNT_MAX" in t
          and "#define SNOW_SPAWN_COUNT_MAX (WEATHER_PARTICLE_COUNT_MAX / 2)"
          in t)
    fails += gate("E4 particle.c:659-660 SNOW_COUNT_MAX = "
                  "WEATHER_PARTICLE_COUNT_MAX; SNOW_SPAWN_COUNT_MAX = /2 "
                  "(live)", ok)
    # the warm-up loop + clamps (:740/:751/:755)
    ok = ("for (j = 0; j < SNOW_SPAWN_COUNT_MAX; j++)" in t
          and "limitRange(g_WeatherParticle_ActiveCount[settingsState], 0, "
              "SNOW_SPAWN_COUNT_MAX);" in t
          and "limitRange(g_WeatherParticle_ActiveCount[settingsState], 0, "
              "SNOW_COUNT_MAX);" in t)
    fails += gate("E5 particle.c:740/:751/:755 the warm-up loop runs "
                  "SNOW_SPAWN_COUNT_MAX iterations with the /2 and full "
                  "clamps (live)", ok)
    # the reset/type loops (:678-681/:691/:700)
    ok = ("for (i = 0, part = parts; i < SNOW_COUNT_MAX; i++, part++)"
          in t)
    fails += gate("E6 particle.c:678 the reset/type loops bound "
                  "SNOW_COUNT_MAX (live)", ok)
    # the sine law (:442-443) + the count cases (:474/:488/:500/:508)
    ok = all(s in t for s in [
        "Math_Sin(Q12_ANGLE(270.0f) + (sharedData_800DD598_0_s00 * 2)), "
        "(WEATHER_PARTICLE_COUNT_MAX / 2)) + (WEATHER_PARTICLE_COUNT_MAX / 2)",
        "Math_Sin(Q12_ANGLE(180.0f) + (sharedData_800DD598_0_s00 * 2)), "
        "(WEATHER_PARTICLE_COUNT_MAX / 2)) + (WEATHER_PARTICLE_COUNT_MAX / 2)",
        "var_v0                       = temp_s0_2 + "
        "(WEATHER_PARTICLE_COUNT_MAX / 2);",
        "var_v0                       = temp_a2 + "
        "(WEATHER_PARTICLE_COUNT_MAX / 2);",
        "var_v0                       = WEATHER_PARTICLE_COUNT_MAX / 2;",
        "var_v0                       = WEATHER_PARTICLE_COUNT_MAX;",
    ])
    fails += gate("E7 particle.c:442-443/:474/:488/:500/:508 the transition "
                  "driver's sine amplitude/addend and count cases all "
                  "derive from WEATHER_PARTICLE_COUNT_MAX (live)", ok)
    # the 800DD592 thresholds (:531/:539)
    ok = ("g_WeatherParticle_ActiveCount[i] < "
          "((WEATHER_PARTICLE_COUNT_MAX / 4) + 1)" in t and
          "g_WeatherParticle_ActiveCount[i] < "
          "((WEATHER_PARTICLE_COUNT_MAX / 2) + 1)" in t)
    fails += gate("E8 particle.c:531/:539 the 800DD592 thresholds are "
                  "(MAX/4)+1 / (MAX/2)+1 (live)", ok)
    # the tail zero (:631)
    ok = ("for (i = g_WeatherParticle_ActiveCount[0] + "
          "g_WeatherParticle_ActiveCount[1]; i < "
          "WEATHER_PARTICLE_COUNT_MAX; i++)" in t)
    fails += gate("E9 particle.c:631 the beyond-banks tail zero runs to "
                  "WEATHER_PARTICLE_COUNT_MAX (live)", ok)
    # the wind speeds stay SNOW_COUNT_LIGHT_MAX (the FLAT family)
    ok = ("g_WeatherParticle_SpeedZ = SNOW_COUNT_LIGHT_MAX * 2;" in t and
          "g_WeatherParticle_SpeedX = SNOW_COUNT_LIGHT_MAX * 2;" in t)
    fails += gate("E10 particle.c:720-721 the wind speeds use the FLAT "
                  "SNOW_COUNT_LIGHT_MAX (NOT the bank max — live)", ok)
    return fails


# --------------------------------------------------------------- PORT SOURCE
def port_source():
    fails = 0
    snow = text_of(PORT_SNOW)
    rain = text_of(PORT_RAIN)
    water = text_of(PORT_WATER)
    main_c = text_of(PORT_MAIN)

    fails += gate("P1 sh1_snow.c: the buffer bound is "
                  "WEATHER_PARTICLE_COUNT_MAX 450 (the max compile — the "
                  "engine's per-#if value as the one-binary array size)",
                  "#define WEATHER_PARTICLE_COUNT_MAX 450" in snow and
                  "SnowPart  p[WEATHER_PARTICLE_COUNT_MAX];" in snow)
    fails += gate("P2 sh1_snow.c: the flat SNOW_COUNT_LIGHT_MAX 300 kept "
                  "(the wind-speed source, engine-flat)",
                  "#define SNOW_COUNT_LIGHT_MAX  300" in snow)
    fails += gate("P3 sh1_snow.c: the Snow.countMax field present",
                  "int       countMax;" in snow)
    fails += gate("P4 sh1_snow.c: the old flat SNOW_COUNT_MAX/"
                  "SNOW_SPAWN_COUNT_MAX macros are GONE (no active site "
                  "can read the flat 300/150)",
                  "#define SNOW_COUNT_MAX" not in snow and
                  "#define SNOW_SPAWN_COUNT_MAX" not in snow)

    i = rain.find("S->countMax = S->mapIdxGate")
    fails += gate("P5 sh1_rain.c snow_init: countMax = mapIdxGate ? 450 "
                  ": 300 (the per-compile #if as the per-map runtime "
                  "bound)", i >= 0)
    init = rain.find("static void snow_init(")
    ok = (init >= 0 and rain.find("S->countMax = S->mapIdxGate", init) >= 0
          and rain.find("S->countMax = S->mapIdxGate", init) <
          rain.find("snow_reset(S);", init))
    fails += gate("P6 snow_init: the bound is armed BEFORE the boot "
                  "snow_reset warm-up", ok)

    # the active-site conversions — every count law reads S->countMax
    active = ["*count = temp_s0_2 + halfMax; break;",
              "*count = temp_a2 + halfMax; break;",
              "*count = halfMax; break;",
              "*count = S->countMax; break;",
              "!(*count < (S->countMax / 4) + 1);",
              "!(*count < (S->countMax / 2) + 1);",
              "if (S->addedCount > S->countMax) S->addedCount = "
              "S->countMax;",
              "S->addedCount1 = S->countMax - S->addedCount;",
              "for (int i = 0; i < S->countMax; i++) {",
              "for (int j = 0; j < S->countMax / 2; j++) {",
              "if (*count > S->countMax / 2) *count = S->countMax / 2;",
              "if (*count > S->countMax) *count = S->countMax;",
              "if (tail > S->countMax) tail = S->countMax;",
              "for (int i = tail; i < S->countMax; i++)"]
    missing = [s for s in active if s not in rain]
    fails += gate("P7 sh1_rain.c: every count-law site reads the runtime "
                  "countMax (the sine law, the 800DD592 thresholds, the "
                  "bank clamps, the SnowInit reset/warm-up/clamps, the "
                  "tail zero)", not missing, f"missing {missing[:3]}")
    fails += gate("P8 sh1_rain.c: the sine law's amplitude/addend is "
                  "halfMax = S->countMax / 2 (the flat literal 150s are "
                  "gone)",
                  "int halfMax = S->countMax / 2;" in rain and
                  "* halfMax) >> 12) + halfMax;" in rain and
                  "sh_math_sin(ang270) * 150" not in rain)
    # the OOB loop guards follow the 450 buffer bound
    ok = (rain.count("i < WEATHER_PARTICLE_COUNT_MAX;") >= 4)
    fails += gate("P9 sh1_rain.c: the pass loop guards bound the 450 "
                  "buffer (WEATHER_PARTICLE_COUNT_MAX)", ok,
                  f"count {rain.count('i < WEATHER_PARTICLE_COUNT_MAX;')}")

    ok = ("nQuadMax + WEATHER_PARTICLE_COUNT_MAX + FIRE_COUNT_MAX +" in
          water and "i < WEATHER_PARTICLE_COUNT_MAX; i++) {" in water)
    fails += gate("P10 sh1_water.c: the post-pass capacity + both flake "
                  "collect loops follow the 450 buffer", ok)
    return fails


# ------------------------------------------------------------------- NUMERIC
HARNESS = r"""
/* w221_endsnow_bank450_harness.c — compiled by w221_endsnow_bank450_test.py.
 * The REAL port code, unity-included (the w198 law: the component prefix
 * through sh1_rain.c); the harness drives snow_init/snow_tick directly
 * against a zeroed Scene carrying only sh1x.envOverlay — the boot bank
 * count, the tail zero and the cross-fade bounds are the observable
 * count laws. */
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_audio.c"
#include "sh1_bgm.c"
#include "sh1_sh1x_ot.c"
#include "sh1_camdat.c"
#include "sh1_camera.c"
#include "sh1_fog.c"
#include "sh1_env.c"
#include "sh1_gte.c"
#include "sh1_billboard.c"
#include "sh1_snow.c"
#include "sh1_rain.c"

/* the cross-module seams (the unity chain stops at sh1_rain.c): the
 * blood family's data190 setter (sh1_blood.c, later), the logging
 * verbosity flag (sh1_anm.c/sh1_audio.c/sh1_dms.c's extern, the w198
 * harness stub law) + the R2 self-view block's ratan2
 * (sh1_playback_selfview.c:1155-1163, copied verbatim — snow_tick's
 * yaw tracker forward-declares it in sh1_rain.c:637). */
void sh1_blood_set_data190(int v) { (void)v; }
int sh1_log_verbose(void) { return 0; }
const char *sh1_main_glb_dir(void) { return "input"; }
#define R2_ANGNORM(a) ((int32_t)((int32_t)(((uint32_t)((int32_t)(a))) << 20) >> 20))
static int32_t r2_ratan2(int32_t y, int32_t x) {
    if (x == 0 && y == 0) return 0;
    double a = atan2((double)y, (double)x);
    int32_t r = (int32_t)(a / (M_PI * 2.0) * 4096.0);
    return R2_ANGNORM(r);
}

static Scene sc;
static CamTrack trk;
static Snow S;

static void boot_room(const char *overlay) {
    memset(&sc, 0, sizeof(sc));
    memset(&trk, 0, sizeof(trk));
    snprintf(sc.sh1x.envOverlay, sizeof(sc.sh1x.envOverlay), "%s",
             overlay);
    snow_init(&S, &sc, &trk);   /* the default recipe (2,1) + the warm-up */
}

static int fails = 0;
#define CHECK(cond, name) do { \
    if (cond) printf("  PASS  %s\n", name); \
    else { printf("  FAIL  %s\n", name); fails++; } \
} while (0)

int main(void) {
    /* N1: the 300 family on every non-MAP7_S03 overlay (a rain/snow/
     * sewer/Nowhere spread) — countMax 300, the boot warm-up bank 300
     * (recipe 2: settingsState 1, SnowType_Heavy -> spawnMult 2, 150
     * iterations). */
    static const char *ov300[] = {
        "MAP0_S00", "MAP1_S02", "MAP1_S03", "MAP2_S00", "MAP4_S02",
        "MAP4_S03", "MAP5_S00", "MAP6_S00", "MAP6_S03", "MAP7_S01",
    };
    int eq = 1;
    for (unsigned i = 0; i < sizeof(ov300) / sizeof(ov300[0]); i++) {
        boot_room(ov300[i]);
        if (S.countMax != 300 || S.addedCount != 300 ||
            S.addedCount1 != 0) eq = 0;
    }
    CHECK(eq, "N1 every non-MAP7_S03 overlay boots countMax=300, bank=300 "
          "(the byte-identical 300 family)");

    /* N2: the 450 bank on the endings overlay — 225 warm-up iterations
     * x spawnMult 2 = 450 flakes (particle.c:659-660/:740/:755 on the
     * MAP7_S03 compile). */
    boot_room("MAP7_S03");
    CHECK(S.countMax == 450, "N2a snow_init arms countMax=450 on MAP7_S03");
    CHECK(S.addedCount == 450 && S.addedCount1 == 0,
          "N2b the MAP7_S03 boot warm-up fills the 450-flake bank "
          "(225 iterations x spawnMult 2 — engine-true, was 300)");
    CHECK(S.p[449].type == 0 /* SnowType_Light — the type-init loop
                              * covered all 450 slots (particle.c:691) */,
          "N2c the type-init loop covered the FULL 450 bank");

    /* N3: the boot recipe is the SAME settings byte on both banks —
     * the ER03FD boot (field17=2, the third sh1_main arm) re-warms with
     * the identical law; assert the recipe-driven density class. */
    CHECK(((S.weatherSettings & 0xC) >> 2) == 1 &&
          (S.weatherSettings & 0x3) == 1,
          "N3 the recipe-2 settings byte (class 1, SnowType_Heavy) — the "
          "450 warm-up rides the same settingsState law");

    /* N4: the beyond-banks tail zero runs to the ACTIVE bound
     * (particle.c:631-634) — a 300-sum bank zeroes [300, 450) on the
     * endings room (would be OOB on the old 300 array). */
    S.addedCount = 100; S.addedCount1 = 200;
    for (int i = 0; i < 450; i++) S.p[i].state = 7;
    v3 camPos = {0, 0, 0}, camFwd = {0, 0, -1};
    snow_tick(&S, camPos, camFwd, SNOW_TS30);
    {
        int eqt = (S.p[299].state == 0 && S.p[449].state == 0);
        for (int i = 0; i < 300; i++)
            if (S.p[i].state == 7) eqt = 0;   /* live bank states only */
        CHECK(eqt, "N4 the tail zero covers the full 450 bound "
              "([300, 450) zeroed; the 300-bank states stay live)");
    }

    /* N5: the snow->rain cross-fade (the ENDBA/RSU D0B18(6) recipe) on
     * the 450 bank — every count within [0, 450], the 512-tick sine
     * completion lands (the 225-family sine law). */
    boot_room("MAP7_S03");
    if (sh_particle_weather_target_set(&S, 6)) {
        int bounded = 1, done = 0;
        for (int k = 0; k < 700; k++) {
            snow_tick(&S, camPos, camFwd, SNOW_TS30);
            if (S.addedCount < 0 || S.addedCount > S.countMax ||
                S.addedCount1 < 0 || S.addedCount1 > S.countMax ||
                S.addedCount + S.addedCount1 > S.countMax) bounded = 0;
            if (S.weatherCurrent == S.weatherTarget &&
                S.transitionLock) { done = 1; break; }
        }
        CHECK(bounded, "N5a the 450-bank cross-fade keeps every count "
              "within the active bound (the sine law: halfMax 225)");
        CHECK(done, "N5b the cross-fade completes (the 512-tick sine "
              "ramp on the 225 family)");
    } else {
        CHECK(0, "N5 the D0B18(6) arm (the transition lock refused)");
    }

    /* N6: the same fade on a 300 room stays within 300 (the identical
     * code path, the 150 family). */
    boot_room("MAP2_S00");
    if (sh_particle_weather_target_set(&S, 6)) {
        int bounded = 1;
        for (int k = 0; k < 700; k++) {
            snow_tick(&S, camPos, camFwd, SNOW_TS30);
            if (S.addedCount < 0 || S.addedCount > 300 ||
                S.addedCount1 < 0 || S.addedCount1 > 300 ||
                S.addedCount + S.addedCount1 > 300) bounded = 0;
            if (S.transitionLock) break;
        }
        CHECK(bounded, "N6 the 300-room cross-fade stays within 300 (the "
              "unchanged 150 family)");
    } else {
        CHECK(0, "N6 the D0B18(6) arm");
    }

    printf("%s\n", fails ? "[laws] FAIL" : "[laws] ALL PASS");
    return fails ? 1 : 0;
}
"""


def numeric():
    src = HARNESS
    with tempfile.TemporaryDirectory(prefix="w221b_") as tmp:
        cpath = os.path.join(tmp, "harness.c")
        binp = os.path.join(tmp, "harness")
        open(cpath, "w").write(src)
        r = subprocess.run([CC, "-O1", "-std=c99", "-Wall", "-Wextra",
                           "-Wno-unused-parameter",
                           "-I", os.path.join(REPO, "src"),
                           "-o", binp, cpath, "-lm"],
                          capture_output=True, text=True)
        if r.returncode:
            return gate("N0 the harness compiles (the REAL port code, "
                        "unity-included)", False, r.stderr[-600:])
        gate("N0 the harness compiles (the REAL port code, "
             "unity-included)", True)
        r = subprocess.run([binp], capture_output=True, text=True,
                           cwd=REPO)
        print("    " + r.stdout.strip().replace("\n", "\n    "))
        return gate("N7 the numeric laws hold (exit 0)", r.returncode == 0,
                    r.stdout[-300:])


def main():
    print("=" * 72)
    print("W221 ENDSNOW BANK-450: the MAP7_S03 WEATHER_PARTICLE_COUNT_MAX")
    print("=" * 72)
    print("== ENGINE-LAW (the live decomp) ==")
    fails = engine_law()
    print("== PORT-SOURCE (sh1_snow.c + sh1_rain.c + sh1_water.c) ==")
    fails += port_source()
    print("== NUMERIC (the compiled REAL port code) ==")
    fails += numeric()
    print()
    if fails:
        print(f"FAIL: {fails} check(s)")
        return 1
    print("ALL PASS — the 450-bank endings overlay (the per-compile "
          "count law as the per-map runtime bound)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
