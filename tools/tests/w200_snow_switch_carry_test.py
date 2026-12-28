#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w200_snow_switch_carry_test.py — W200 F3: the runtime weather switch's
carry laws (audit/w200-snow-runtimeswitch).

The K_W handler models the map6_s00.c:184-186 runtime event recipe —
Particle_EnvironmentSet(2, 127) + WeatherParticle_SystemUpdate(0, mapIdx, 0)
+ sharedFunc_800D0B18_0_s00(6). The case-0 arm (particle.c:396-423) re-runs
WeatherParticle_SnowInit on the LIVE state, and it zeroes ONLY
g_WeatherParticle_PrevPosition.vx/vz (particle.c:406-407):

  F3-a (ENGINE-LAW): the arm region (particle.c:396-423) contains the
     PrevPosition.vz/vx zeroing and NOT PrevRotationY — that variable is
     written ONLY by the per-tick tail (particle.c:1424:
     g_WeatherParticle_PrevRotationY = g_WeatherParticle_Vectors0.
     viewRotation.vy; — the sole assignment in the whole file), so at a
     runtime switch it CARRIES the pre-switch yaw (BSS-0 only at a true
     process boot).

  F3-b (ENGINE-LAW): the SnowInit warm-up the arm re-runs draws
     rand = Rng_Rand16(); (particle.c:745) from the LIVE kernel RNG
     stream — the engine never re-seeds at a runtime switch.

  F3-c (PORT-SOURCE): the PoC's K_W site therefore calls
     snow_reset_switch(&A->snow) — the 3-line carry wrapper: re-enter
     snow_reset_seed with the LIVE seed (S->rngSeed, so the warm-up
     continues the stream instead of replaying the fixed boot seed and
     its identical flake pattern every press), then restore the carried
     prevYawQ12 (else the first post-switch Particle_CameraMovedCheck
     compares the live yaw against 0 — |yaw| > Q12_ANGLE(45)
     (particle.c:641-655) fires a spurious camMoved, re-randomizing every
     out-of-box flake for one tick (particle.c:3226-3236) where the
     engine mirrors + hides, type += 240). The fresh-session sites
     (snow_init, the boot recipes, the seek/backward re-sim, K_R, the B
     toggle) keep snow_reset — a fresh process boot really does start
     the yaw at the BSS 0.

Sections:
  ENGINE-LAW  — the decomp parsed LIVE ($SH1_DECOMP, default
                /home/z/my-project/audit/decomp); SKIPped if absent.
  PORT-SOURCE — comment-stripped source asserts over src/sh1_rain.c +
                src/sh1_main.c.

CONTROL: on pristine main (pre-fix) this gate FAILS (no snow_reset_switch;
the K_W site still calls snow_reset, and the snow_reset(&A census carries
the extra K_W site).

Usage: python3 tools/tests/w200_snow_switch_carry_test.py
Exit:  0 all PASS, 1 any FAIL
"""
import os
import re
import sys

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
    print("== THE ENGINE LAW (decomp parsed LIVE at %s) ==" % DECOMP)
    fails = 0
    particle = decomp_path("src", "maps", "common", "particles",
                           "particle.c")
    map6 = decomp_path("src", "maps", "map6_s00", "map6_s00.c")
    if not (os.path.isfile(particle) and os.path.isfile(map6)):
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)
        return 0

    pc = lines_of(particle)
    m6 = lines_of(map6)

    # ---- the recipe the K_W handler models (map6_s00.c:184-186) ---------
    fails += gate("map6_s00.c:184: Particle_EnvironmentSet(2, 127)",
                  "Particle_EnvironmentSet(2, 127);" in m6[183])
    fails += gate("map6_s00.c:185: WeatherParticle_SystemUpdate(0, mapIdx,"
                  " 0) — the case-0 re-sync arm (arg3 = 0, NOT NO_VALUE)",
                  "WeatherParticle_SystemUpdate(0, g_SavegamePtr->mapIdx, 0);"
                  in m6[184])
    fails += gate("map6_s00.c:186: sharedFunc_800D0B18_0_s00(6)",
                  "sharedFunc_800D0B18_0_s00(6);" in m6[185])

    # ---- F3-a: the arm zeroes ONLY PrevPosition.vx/vz (:396-423) --------
    region = "\n".join(pc[395:423])
    fails += gate("particle.c:396-423: the arm zeroes "
                  "g_WeatherParticle_PrevPosition.vz",
                  "g_WeatherParticle_PrevPosition.vz = Q12(0.0f);" in region)
    fails += gate("particle.c:396-423: the arm zeroes "
                  "g_WeatherParticle_PrevPosition.vx",
                  "g_WeatherParticle_PrevPosition.vx = Q12(0.0f);" in region)
    fails += gate("particle.c:396-423: the arm does NOT touch "
                  "PrevRotationY (no PPrevPosition either)",
                  "PrevRotationY" not in region and
                  "PPrevPosition" not in region)
    fails += gate("particle.c:418: the arm re-runs the SnowInit warm-up",
                  "WeatherParticle_SnowInit(g_WeatherParticle_Buffer);"
                  in region)

    # ---- F3-a: PrevRotationY's sole writer is the per-tick tail (:1424) --
    fails += gate("particle.c:1424: the per-tick tail writes "
                  "g_WeatherParticle_PrevRotationY",
                  "g_WeatherParticle_PrevRotationY" in pc[1423] and
                  "= g_WeatherParticle_Vectors0.viewRotation.vy;"
                  in pc[1423])
    n_writers = len(re.findall(r"g_WeatherParticle_PrevRotationY\s*=",
                               "\n".join(pc)))
    fails += gate("particle.c: exactly 1 PrevRotationY assignment in the "
                  "whole file (the tail is the ONLY writer — :648 is a "
                  "read)", n_writers == 1, f"count={n_writers}")

    # ---- F3-b: the warm-up draws from the LIVE stream (:745) ------------
    warm = "\n".join(pc[739:750])
    fails += gate("particle.c:740-750: the SnowInit warm-up draws "
                  "rand = Rng_Rand16() (the live kernel stream)",
                  re.search(r"rand\s*=\s*Rng_Rand16\(\);", warm) is not None
                  and re.search(r"rand\s*=\s*Rng_Rand16\(\);",
                                pc[744]) is not None)

    # ---- the live-stream draw is NOT a re-seed (no seed write in the
    # warm-up region — the engine continues its kernel stream) -----------
    fails += gate("particle.c:740-750: no RNG re-seed in the warm-up "
                  "(the stream continues)",
                  "g_Rng" not in warm and "Rng_Seed" not in warm and
                  "seed" not in warm.lower())
    return fails


# ---------------------------------------------------------------- PORT SOURCE
def port_source():
    print("== THE PORT SOURCE (the W200 F3 carry laws in src/) ==")
    fails = 0
    rain = text_of(os.path.join(REPO, "src", "sh1_rain.c"))
    main = text_of(os.path.join(REPO, "src", "sh1_main.c"))
    rain_code = strip_comments(rain)
    main_code = strip_comments(main)

    # ---- the carry wrapper itself ----------------------------------------
    body = extract_function(rain_code, "static void snow_reset_switch")
    fails += gate("sh1_rain.c: snow_reset_switch exists",
                  body is not None)
    if body is not None:
        fails += gate("the wrapper reads the LIVE seed (S->rngSeed)",
                      re.search(r"liveSeed\s*=\s*S->rngSeed", body)
                      is not None)
        fails += gate("the wrapper re-enters snow_reset_seed with the "
                      "live seed (the warm-up continues the stream)",
                      re.search(r"snow_reset_seed\(S,\s*liveSeed\)", body)
                      is not None)
        fails += gate("the wrapper does NOT re-seed with the fixed boot "
                      "seed (SNOW_SEED_DEFAULT stays fresh-session only)",
                      "SNOW_SEED_DEFAULT" not in body)
        fails += gate("the wrapper reads the carried yaw (S->prevYawQ12)",
                      re.search(r"liveYaw\s*=\s*S->prevYawQ12", body)
                      is not None)
        fails += gate("the wrapper restores prevYawQ12 AFTER the "
                      "snow_reset_seed call (the arm never touches it)",
                      re.search(r"S->prevYawQ12\s*=\s*liveYaw", body)
                      is not None and
                      body.find("snow_reset_seed(S, liveSeed)")
                      < body.find("S->prevYawQ12 = liveYaw"))

    # ---- the K_W site -----------------------------------------------------
    mlines = main_code.splitlines()
    kw = None
    for i, ln in enumerate(mlines):
        if "particle_environment_set(&A->snow, 2, 127);" in ln:
            kw = i
            break
    fails += gate("sh1_main.c: the K_W handler's recipe call "
                  "particle_environment_set(&A->snow, 2, 127) (map6_s00.c:"
                  "184)", kw is not None)
    if kw is not None:
        tail = "\n".join(mlines[kw:kw + 21])   # the call + ~20 lines
        fails += gate("the K_W site calls snow_reset_switch(&A->snow) "
                      "within ~20 lines of the recipe call",
                      "snow_reset_switch(&A->snow);" in tail)
        fails += gate("the K_W site no longer calls snow_reset (the old "
                      "re-seed + yaw-zeroing form)",
                      "snow_reset(&A->snow)" not in tail)

    # ---- the call-site census (no OTHER site changed) --------------------
    # The fresh-session sites that KEEP snow_reset:
    #   sh1_main.c  snow_reset(&A->snow) : K_B toggle (the B key re-enable)
    #   sh1_main.c  snow_reset(&A.snow)   : the --weather boot recipe, the
    #                                       camdat env boot recipe, the GLB
    #                                       room-original boot recipe (3)
    #   sh1_rain.c  snow_reset(S);        : the seek backward jump
    #                                       (snow_sync_live), the seek
    #                                       backward re-sim start
    #                                       (snow_sync_exact), snow_init
    # The K_R restart + the boot re-seed sites keep snow_reset_seed
    #   (sh1_main.c: K_R g_bootSnowSeed; the boot snowSeed; the two
    #    shot/benchmark Ss sites) — counted here to pin the full census.
    n_main_arrow = main_code.count("snow_reset(&A->snow)")
    n_main_dot = main_code.count("snow_reset(&A.snow)")
    n_main_all = main_code.count("snow_reset(&A")
    n_rain_S = rain_code.count("snow_reset(S);")
    n_main_seed = main_code.count("snow_reset_seed(&A")
    n_ss_seed = main_code.count("snow_reset_seed(&Ss")
    n_switch = main_code.count("snow_reset_switch(&A->snow);")
    fails += gate("sh1_main.c: snow_reset(&A->snow) count == 1 "
                  "(the K_B toggle only — the K_W site moved to "
                  "snow_reset_switch)", n_main_arrow == 1,
                  f"count={n_main_arrow}")
    fails += gate("sh1_main.c: snow_reset(&A.snow) count == 3 "
                  "(the --weather / camdat-env / GLB room-original boot "
                  "recipes)", n_main_dot == 3, f"count={n_main_dot}")
    fails += gate("sh1_main.c: total snow_reset(&A count == 4 "
                  "(K_B + the 3 boot recipes — the pre-fix count was 5 "
                  "with the K_W site)", n_main_all == 4,
                  f"count={n_main_all}")
    fails += gate("sh1_rain.c: snow_reset(S); count == 3 (the seek "
                  "backward jump, the seek re-sim start, snow_init)",
                  n_rain_S == 3, f"count={n_rain_S}")
    fails += gate("sh1_main.c: snow_reset_seed(&A count == 2 (the K_R "
                  "restart g_bootSnowSeed + the boot snowSeed)",
                  n_main_seed == 2, f"count={n_main_seed}")
    fails += gate("sh1_main.c: snow_reset_seed(&Ss count == 2 (the two "
                  "shot/benchmark boot sites)", n_ss_seed == 2,
                  f"count={n_ss_seed}")
    fails += gate("sh1_main.c: snow_reset_switch(&A->snow); count == 1 "
                  "(the K_W runtime switch is the ONLY switch-form site)",
                  n_switch == 1, f"count={n_switch}")

    # ---- snow_reset_seed's own fresh-session law is untouched ------------
    seed_body = extract_function(rain_code, "static void snow_reset_seed")
    fails += gate("sh1_rain.c: snow_reset_seed extracted",
                  seed_body is not None)
    if seed_body is not None:
        head_ok = (seed_body.find("S->rngSeed = seed;")
                   < seed_body.find("int settingsState"))
        fails += gate("snow_reset_seed still assigns S->rngSeed = seed; "
                      "at its head (the fresh-session seed law)",
                      "S->rngSeed = seed;" in seed_body and head_ok)
        fails += gate("snow_reset_seed still zeroes S->prevYawQ12 = 0; "
                      "(the fresh-session BSS-0 yaw law — NOT weakened)",
                      "S->prevYawQ12 = 0;" in seed_body)
    return fails


def main():
    print("=" * 72)
    print("W200 SNOW SWITCH-CARRY TEST (sections: ENGINE-LAW, PORT-SOURCE)")
    print("=" * 72)
    fails = engine_law()
    fails += port_source()
    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
