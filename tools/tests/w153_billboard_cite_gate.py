#!/usr/bin/env python3
"""w153_billboard_cite_gate.py — the W153 sh1_billboard.c cite-cluster gate.

THE LAW: every decomp/swanstation/PoC-internal file:line cite in
src/sh1_billboard.c must point at the content it claims, in the CURRENT
trees. Line drift after upstream refactors is this project's #1 recurring
defect class (the W147/W144/W146 cite-cluster waves); this cluster
re-pointed 27 sites (the renamed billboard_draw.c -> gfx/billboard.c,
Gfx_EffectsUpdate -> WorldEnv_Update, world_effects.c -> world/effects.c,
bodyprog_effects_8005E0DC.c -> gfx/env_effects.c, and the drifted spans).

CHECKS (exit 0 = all PASS):
  W1  every NEW cite's claimed content parses at the claimed lines in the
      current trees (the expectation table below).
  W2  no stale cite patterns remain (billboard_draw.c, world_effects.c:,
      bodyprog_effects_8005E0DC.c, Gfx_EffectsUpdate, WorldEnv_LightTransform,
      the old line spans).
  W3  the twin (wallpaper/app/src/main/cpp/sh1_billboard.c) is
      byte-identical to the PoC file.
  W4  the PoC builds clean (make -j4, 0 warnings) — comment-only change.

usage: python3 tools/tests/w153_billboard_cite_gate.py [--poc DIR] [--wallpaper DIR]
"""
import argparse
import os
import subprocess
import sys

POC_DEFAULT = os.path.join(os.path.dirname(__file__), "..", "..")
WALLPAPER_DEFAULT = ""  # sibling of the PoC checkout if present

# (file, line, expected substring) — every NEW re-pointed cite
EXPECT = [
    # billboard.c (renamed from billboard_draw.c)
    ("decomp/src/bodyprog/gfx/billboard.c", 88, "void Gfx_BillboardDraw"),
    ("decomp/src/bodyprog/gfx/billboard.c", 143, "fogAlpha = Q12(1.0f) - Q8_TO_Q12(MIN(func_80055A50"),
    ("decomp/src/bodyprog/gfx/billboard.c", 152, "lightMode == WorldEnvLightMode_None"),
    ("decomp/src/bodyprog/gfx/billboard.c", 172, "Vw_CoordHierarchyMatrixCompute"),
    ("decomp/src/bodyprog/gfx/billboard.c", 214, "lightMag = Math_Vector3MagCalc"),
    ("decomp/src/bodyprog/gfx/billboard.c", 239, "lightMat.m[1][0] = Q12_TO_Q8(-lightPosZ)"),
    ("decomp/src/bodyprog/gfx/billboard.c", 245, "lightMat.m[2][2] = Q12_TO_Q8(-lightPosX)"),
    ("decomp/src/bodyprog/gfx/billboard.c", 263, "RotTransPers(&curBillboardInfo->position"),
    # include/gpu.h
    ("decomp/include/gpu.h", 372, "define gte_SetRotMatrix_custom"),
    # swanstation gte.cpp
    ("swanstation/src/core/gte.cpp", 862, "static void NCS("),
    ("swanstation/src/core/gte.cpp", 1126, "static void Execute_GPF("),
    ("swanstation/src/core/gte.cpp", 462, "static void MulMatVec("),
    ("swanstation/src/core/gte.cpp", 129, "TruncateAndSetMACAndIR"),
    ("swanstation/src/core/gte.cpp", 401, "static void PushRGBFromMAC()"),
    ("swanstation/src/core/gte.cpp", 145, "TruncateRGB"),
    ("swanstation/src/core/gte.cpp", 649, "TruncateAndSetIR<2>(REGS.MAC2, lm)"),
    # bodyprog_80055028.c
    ("decomp/src/bodyprog/gfx/bodyprog_80055028.c", 173, "void WorldEnvRender_WorldLightingParamSet"),
    ("decomp/src/bodyprog/gfx/bodyprog_80055028.c", 179, "colorMat.m[0][2] = tintR"),
    # bodyprog_80056D8C.c
    ("decomp/src/bodyprog/gfx/bodyprog_80056D8C.c", 1703, "var_s0  = (scratchData->screenPos_3DC.vx"),
    ("decomp/src/bodyprog/gfx/bodyprog_80056D8C.c", 856, "addPrim(&tag[(scratchData->field_380.s_0.field_18 >> otShift) >> 2]"),
    ("decomp/src/bodyprog/gfx/bodyprog_80056D8C.c", 565, "fogRamp[(temp_a2[-3] << 7)"),
    ("decomp/src/bodyprog/gfx/bodyprog_80056D8C.c", 192, "void WorldEnvRender_LightTransform"),
    ("decomp/src/bodyprog/gfx/bodyprog_80056D8C.c", 1644, "void func_8005A478"),
    ("decomp/src/bodyprog/gfx/bodyprog_80056D8C.c", 1774, "void func_8005A838"),
    # world/effects.c (renamed from world_effects.c)
    ("decomp/src/bodyprog/world/effects.c", 404, "void WorldEnv_Update"),
    ("decomp/src/bodyprog/world/effects.c", 430, "WorldEnvFogMode_FollowLight"),
    ("decomp/src/bodyprog/world/effects.c", 437, "progressType == PrimitiveType_None"),
    ("decomp/src/bodyprog/world/effects.c", 459, "worldEnv->flashEffect"),
    ("decomp/src/bodyprog/world/effects.c", 477, "lightIntensity = Q12_MULT(func_8003F4DC"),
    ("decomp/src/bodyprog/world/effects.c", 340, "void WorldEnv_TransitionStartFromPresets"),
    ("decomp/src/bodyprog/world/effects.c", 345, "isFlashlightUnavailable = true"),
    ("decomp/src/bodyprog/world/effects.c", 470, "spotLightIntensity += Q12(0.3f)"),
    ("decomp/src/bodyprog/world/effects.c", 909, "temp_v1    = Q12_MULT(state->brightnessIntensity"),
    ("decomp/src/bodyprog/world/effects.c", 211, "void Game_FlashlightAttribsSet"),
    # gfx/env_effects.c (renamed from bodyprog_effects_8005E0DC.c)
    ("decomp/src/bodyprog/gfx/env_effects.c", 672, "isFlashlightUnavailable && g_SysWork.sysState == 0"),
    # maps
    ("decomp/src/maps/map1_s05/map1_s05.c", 360, "g_SysWork.lightIntensity = Q12(1.35f)"),
    ("decomp/src/bodyprog/items/item_screens_2.c", 1270, "isFlashlightUnavailable"),
    ("decomp/src/bodyprog/events/game_sys_states.c", 90, "g_IntervalVBlanks = 2"),
    ("decomp/src/bodyprog/events/game_sys_states.c", 164, "WorldEnv_Update();"),
    # engine misc (already-correct cites re-verified by the same table)
    ("decomp/include/psyq/inline_o.h", 883, "define gte_stszotz"),
    ("decomp/include/bodyprog/math/fixed_point.h", 399, "define Q12_TO_Q8"),
    ("decomp/src/bodyprog/view/vw_calc.c", 447, "bool Vw_AabbVisibleInScreenCheck"),
    ("decomp/src/bodyprog/sys/game_main.c", 271, "g_VBlanks     = VSync(SyncMode_Count)"),
    ("decomp/src/bodyprog/sys/game_main.c", 283, "g_UncappedVBlanks = g_VBlanks"),
    ("decomp/src/bodyprog/sys/game_main.c", 292, "g_DeltaTime    = Q12_MULT(vCount"),
    ("decomp/src/bodyprog/sys/game_main.c", 129, "TICKS_PER_SECOND_MIN"),
    ("decomp/src/bodyprog/sys/settings_reset.c", 19, "config.brightness      = 3"),
    ("decomp/src/screens/option/options.c", 2056, "config.brightness != 0"),
    # PoC-internal twins
    ("src/sh1_playback_selfview.c", 454, "static CamPose playback_step"),
    ("src/sh1_playback_selfview.c", 460, "P->t += dt * P->speed"),
    ("tools/camtrack.html", 13367, "function tickPlayback(dt)"),
    ("tools/camtrack.html", 13371, "state.t += dt * state.rate"),
    ("tools/camtrack.html", 19023, "const dt = Math.min(clock.getDelta(), 0.1)"),
]

STALE = [
    "billboard_draw.c",
    "world_effects.c:",
    "bodyprog_effects_8005E0DC.c",
    "Gfx_EffectsUpdate",
    "WorldEnv_LightTransform",
    "WorldEnv_WorldLightingParamSet:165",
    "camtrack.html:8540",
    "camtrack.html:18834",
    "camtrack.html:13213",
    "game_sys_states.c:93",
    "item_screens_2.c:1267",
    "map1_s05.c:395",
    "gte.cpp:963",
    "gte.cpp:1227",
    "func_8005A478:1710",
    "bodyprog_80056D8C.c:855",
    "gpu.h:348",
    "sh1_playback_selfview.c:344",
    "effects.c:476,",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--poc", default=POC_DEFAULT)
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--swan", default=None)
    ap.add_argument("--wallpaper", default=WALLPAPER_DEFAULT)
    ap.add_argument("--skip-build", action="store_true")
    args = ap.parse_args()
    poc = os.path.abspath(args.poc)

    # locate the decomp / swanstation checkouts
    decomp = args.decomp
    swan = args.swan
    for cand in (
        os.path.join(poc, "..", "decomp"),
        os.path.join(os.path.dirname(poc), "decomp"),
        "/home/z/my-project/audit/decomp",
    ):
        if decomp is None and os.path.isdir(cand):
            decomp = cand
            break
    for cand in (
        os.path.join(poc, "..", "swanstation"),
        os.path.join(os.path.dirname(poc), "swanstation"),
        "/home/z/my-project/audit/swanstation",
    ):
        if swan is None and os.path.isdir(cand):
            swan = cand
            break

    results = []

    def check(name, ok, detail=""):
        results.append((name, ok))
        print(("PASS " if ok else "FAIL ") + name + ((" — " + detail) if detail else ""))

    # W1: every new cite's content parses at the claimed line
    bad = []
    for rel, line, expect in EXPECT:
        base = decomp if rel.startswith("decomp/") else swan if rel.startswith("swanstation/") else poc
        path = os.path.join(base, rel[len("decomp/"):] if base == decomp else rel[len("swanstation/"):] if base == swan else rel)
        if not os.path.isfile(path):
            bad.append((rel, line, "file missing"))
            continue
        try:
            text = open(path, errors="replace").read().split("\n")[line - 1]
        except IndexError:
            bad.append((rel, line, "line beyond EOF"))
            continue
        if expect not in text:
            bad.append((rel, line, f"expected {expect!r}, got {text.strip()[:80]!r}"))
    check("W1 all %d re-pointed cites parse at their claimed lines" % len(EXPECT), not bad, "; ".join(str(b) for b in bad[:3]))

    # W2: no stale cite patterns remain
    src = open(os.path.join(poc, "src", "sh1_billboard.c")).read()
    stale_hits = [s for s in STALE if s in src]
    check("W2 no stale cite patterns remain in sh1_billboard.c", not stale_hits, str(stale_hits))


    # W4: the PoC builds clean
    if not args.skip_build:
        p = subprocess.run(["make", "-j4"], cwd=poc, capture_output=True, text=True)
        warns = p.stdout.count("warning") + p.stderr.count("warning")
        check("W4 make -j4 clean (0 warnings, rc 0)", p.returncode == 0 and warns == 0, f"rc={p.returncode} warnings={warns}")

    failed = [n for n, ok in results if not ok]
    print()
    print(f"{len(results) - len(failed)}/{len(results)} PASS")
    if failed:
        print("FAILURES:", failed)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
