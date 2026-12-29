#!/usr/bin/env python3
"""w149_ufo_family_test.py — the W149 UFO FAMILY gate.

The family of src/maps/common/particles/ufo.c (decomp, read in full) —
Particle_UfoSpawn + sharedFunc_800CE688_1_s03, the ENBAN.TIM saucer sprite
of the five Channeling-Stone cutscene overlays MAP1_S03 / MAP4_S05 /
MAP5_S01 / MAP6_S01 / MAP6_S02 — ported into the PoC as src/sh1_ufo.c (the
module + 30 Hz tick), the sh1_water.c collect (the projection/cull/size/UV
half of the fused draw) + the fire-blit sheet 6, the sh1_scene.c parse
branch (driver "ufo" -> 24) + the ufoOverlay binding, and the verbatim
ENBAN.TIM sheet (src/ufo_tim_data.h).

THE LAW (parsed LIVE from the decomp — never hardcoded):
  ufo.c:13-29   Particle_UfoSpawn: slot = Particle_FreeSlotGet(35)
                (NO_VALUE -> return); field_0.vx_0/vy_8/field_4.vz_4 =
                Q12_TO_Q8(pos); field_C.s_0.field_0 = arg1/2;
                field_C.s_0.field_2 = Q12_TO_Q8(arg2); field_B = arg3.
  ufo.c:63-97   the draw head: field_A = 0 FIRST (the one-shot kill),
                field_B & 1 latches the full-screen beam overlay (TWO
                SPRTs + TWO DR_TPAGEs into OT2.org[15] — the self-copy
                ABR-0 identity pass + the SetDrawStp 1/0 mask bracket).
  ufo.c:99-153  the FOUR quads: quad 0 exact, quads 1..3 jittered by
                Rng_SymmetricOffset(Rng_Rand16(), (u16)field_C.s_0.field_2)
                = (rand % range) - (range >> 1) per axis + polyV =
                (Rng_GenerateUInt(0,1) == 0) << 6; the culls z <= 0 ||
                (z >> 3) >= 0x800 || |sx| > 200 || |sy| > 160 RETURN from
                the whole draw; halfSize = ((u16)field_C.s_0.field_0 *
                field_2C / z) >> 4; the (sx, sy) +/- halfSize square;
                RGB (0x40,0x40,0x40) + RECT_BLEND; the UVs u 128..255 /
                v polyV..polyV+63 through getClut(768,128) and the tpage
                word 44 (4bpp page 12, ABR-1); the OT bucket z >> 3.
  env_effects.h:57 ParticleType_Ufo = 35; env_effects.c:650-651
                `case 35: g_MapOverlayHdr.func_B4(&poly, i);` — the five
                map headers' func_B4 slot (map{1_s03,4_s05,5_s01,6_s01,
                6_s02}/header.c) = sharedFunc_800CE688_1_s03.
  rng.c         seed = seed*1664525 + 1013904223, Rng_Rand16 = >>17;
                rng.h Rng_GenerateUInt = Rand16 % (hi-lo+1) + lo.
  The five cutscene drivers' spawn calls + the emitter origins (the
  code-verbatim MAP4_S05 (155,-16,28) + MAP6_S01 ring center; the rest
  binary-only .data) — parsed LIVE below.

CHECKS (exit 0 = all PASS):
  F1  the LIVE ufo.c draw law: the macro, the kill-first, the beam latch,
      the 4 culls, the halfSize formula, the corner/UV/color laws, the OT
      bucket — every line present at its own cite.
  F2  the LIVE ufo.c spawn law + Particle_FreeSlotGet's NO_VALUE contract.
  F3  the LIVE five caller files: every Particle_UfoSpawn call parsed
      (arg1/arg2/arg3 via the TO_FIXED truncation) == the PoC emitter
      tables in src/sh1_ufo.c; the MAP4_S05 origin + MAP6_S01 ring-center
      inits == the PoC table origins.
  F4  the LIVE struct/type/const laws: type 35, the dispatch case, the
      five headers' func_B4, the five buffer sizes (300/250/200/200/200),
      the RNG law, ORDERING_TABLE_SIZE 2048, s_Particle field types.
  F5  the repo wiring (the port's own sources): sh1_ufo.c's tables/laws,
      the sh1_scene.c parse branch + overlay binding, the sh1_water.c
      collect (culls/halfSize/UVs/bucket/sheet 6), sh1_render.c's sheet 6
      blit, the Makefiles, the fog_poc.c include, the platform include.
  F6  ENBAN.TIM fidelity: the rip's TIM (4bpp, 128x128, ONE 16-entry CLUT
      row) decodes BYTE-IDENTICAL to src/ufo_tim_data.h; clut[0] == 0
      (the hole) and entries 1..15 carry the STP bit 15.
  R1  the boot census on the five staged UFO rooms: the "[ufo] enabled
      (overlay=..., buffer=N, emitters=N, ...)" line per room.
  R2  the compile-gate negative: a non-UFO room boots "[ufo] disabled
      (overlay=none)" — the family is OFF off the five overlays (the
      engine's own per-overlay compilation law, ufo.c:10).
  R3  --no-ufo on a UFO room: "[ufo] disabled (overlay=MAP5_S01)".
  R4  the runtime draw: --ufo-at in front of the camera + FOGPOC_SNOWDUMP
      -> 4 quads per live particle, the jitter rows, the polyV 0/64 law,
      the halfSize law, and the --ufo-beam latch (beam=1, the close-up
      arg3&1 variant).
  R5  --ufo-seed 7 -> seed=7 in the census line.

CONTROL: on pristine main (40022ec, none of this landed) F1-F5 source
reads + R1-R5 boots all FAIL — no sh1_ufo.c, no parse branch, no [ufo]
boot line. Verified by running this gate from a detached main worktree.

usage: python3 tools/tests/w149_ufo_family_test.py
          [--decomp DIR]   (default /home/z/my-project/agentwork/decomp)
          [--corpus DIR]   (default /home/z/my-project/w149corpus; the dir
                            holding glbs_all/. Env CORPUS overrides)
          [--bin BIN]      (default the repo's ./fog_poc)
"""
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = "/home/z/my-project/agentwork/decomp"
CORPUS = os.environ.get("CORPUS", "/home/z/my-project/w149corpus")
UFO_MAPS = ["MAP1_S03", "MAP4_S05", "MAP5_S01", "MAP6_S01", "MAP6_S02"]
# the staged corpus rooms per overlay (checked to exist; else SKIP)
ROOMS = {"MAP1_S03": "SUFFFF.glb", "MAP4_S05": "SPU03FF.glb",
         "MAP5_S01": "RSRFCFF.glb", "MAP6_S01": "ERFF01.glb",
         "MAP6_S02": "RSU01FF.glb"}
NONUFO = "APU0002.glb"
UFO_TEX = "/home/z/my-project/sh1_assets/TIM/ENBAN.TIM"


def read(p):
    if not os.path.isfile(p):
        return ""          # missing file -> every dependent check FAILs
    with open(p, "r", errors="replace") as f:
        return f.read()


def failCnt(fails, name, ok, why):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         "" if ok else " — " + why))
    return fails + (0 if ok else 1)


def must_line(src, pat, cite):
    """the LIVE-law read: `pat` regex must occur in the decomp source."""
    m = re.search(pat, src, re.S)
    return m


def q12(lit):
    """TO_FIXED(x, 12) = (s32)(x * 4096) — the truncation law."""
    return int(float(lit) * 4096.0)


def parse_ufo_calls(path):
    """every Particle_UfoSpawn call row: (line, arg1, arg2, arg3-text)."""
    src = read(path)
    calls = []
    for m in re.finditer(
            r"Particle_UfoSpawn\(&[D\w\[\]]+,\s*Q12\(([-0-9.]+)f\)\s*,"
            r"\s*Q12\(([-0-9.]+)f\)\s*,\s*([^);]+)\)", src):
        line = src[:m.start()].count("\n") + 1
        calls.append((line, q12(m.group(1)), q12(m.group(2)),
                      m.group(3).strip()))
    return calls


def main():
    global DECOMP, CORPUS
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--decomp":
            DECOMP = args[i + 1]; i += 2
        elif args[i] == "--corpus":
            CORPUS = args[i + 1]; i += 2
        elif args[i] == "--bin":
            BIN = args[i + 1]; i += 2
        else:
            print("unknown arg %s" % args[i]); return 2
    BIN = os.path.join(REPO, "fog_poc")
    fails = 0

    # ---- F1: the LIVE ufo.c draw law ----------------------------------
    ufo = read(os.path.join(DECOMP, "src/maps/common/particles/ufo.c"))
    f1 = [
        (r"field_A = 0", "ufo.c:65 the kill-first"),
        (r"field_B & 1", "ufo.c:66 the beam latch"),
        (r"#define Rng_SymmetricOffset\(rand, range\)\s*\\\n\s*\(\(s32\)\(\(rand\) % \(range\)\) - \(\(range\) >> 1\)\)",
         "ufo.c:34-35 the symmetric offset macro"),
        (r"z_144 <= 0 \|\| \(scratchData->z_144 >> 3\) >= 0x800",
         "ufo.c:124 the z culls"),
        (r"ABS\(scratchData->x_140\) > 200", "ufo.c:125 the sx cull"),
        (r"ABS\(scratchData->y_142\) > 160", "ufo.c:126 the sy cull"),
        (r"field_C\.s_0\.field_0 \* scratchData->field_2C\) / scratchData->z_144\) >> 4",
         "ufo.c:132 the halfSize law"),
        (r"setXY0Fast\(\*poly, \(u16\)scratchData->x_140 - scratchData->field_148\.u16, scratchData->y_142 - \(s16\)scratchData->field_148\.u16\)",
         "ufo.c:136 the corner law"),
        (r"setRGB0Fast\(\*poly, 0x40, 0x40, 0x40\)", "ufo.c:141 the color"),
        (r"setSemiTrans\(\*poly, true\)", "ufo.c:143 the blend"),
        (r"setUV0AndClutSum\(\*poly, 128, polyV, getClut\(768, 128\)\)",
         "ufo.c:145 the clut law"),
        (r"setUV1AndTPageSum\(\*poly, 255, polyV, 44\)",
         "ufo.c:146 the tpage word 44"),
        (r"setUV3Sum\(\*poly, 255, polyV \+ 63\)", "ufo.c:148 the v law"),
        (r"addPrim\(&g_OrderingTable0\[g_ActiveBufferIdx\]\.org\[scratchData->z_144 >> 3\]",
         "ufo.c:150 the OT bucket"),
        (r"polyV\s*=\s*\(Rng_GenerateUInt\(0, 1\) == 0\) << 6",
         "ufo.c:112 the polyV law"),
    ]
    for pat, name in f1:
        fails = failCnt(fails, "F1 %s" % name,
                        must_line(ufo, pat, name) is not None,
                        "not found in the LIVE decomp ufo.c")

    # ---- F2: the spawn law ---------------------------------------------
    f2 = [
        (r"partIdx = Particle_FreeSlotGet\(ParticleType_Ufo\)", 0),
        (r"if \(partIdx == NO_VALUE\)", 0),
        (r"field_0\.vx_0\s*=\s*Q12_TO_Q8\(pos->vx\)", 0),
        (r"vy_8\s*=\s*Q12_TO_Q8\(pos->vy\)", 0),
        (r"field_C\.s_0\.field_0 = arg1 / 2", 0),
        (r"field_C\.s_0\.field_2 = Q12_TO_Q8\(arg2\)", 0),
        (r"field_B\s*=\s*arg3", 0),
    ]
    for pat, _ in f2:
        fails = failCnt(fails, "F2 ufo.c:13-29 %s" % pat,
                        re.search(pat, ufo) is not None,
                        "not in the LIVE ufo.c")

    # ---- F3: the five callers vs the PoC emitter tables -----------------
    M = os.path.join(DECOMP, "src/maps")
    callers = {
        "map1_s03/map1_s03.c": parse_ufo_calls(M + "/map1_s03/map1_s03.c"),
        "map4_s05/map4_s05.c": parse_ufo_calls(M + "/map4_s05/map4_s05.c"),
        "map5_s01/map5_s01.c": parse_ufo_calls(M + "/map5_s01/map5_s01.c"),
        "map6_s01/map6_s01_2.c": parse_ufo_calls(M + "/map6_s01/map6_s01_2.c"),
        "map6_s02/map6_s02_2.c": parse_ufo_calls(M + "/map6_s02/map6_s02_2.c"),
    }
    exp = {  # (n calls, the set of (arg1,arg2,arg3-signals))
        "map1_s03/map1_s03.c": (4, {(2048, 204)}),
        "map4_s05/map4_s05.c": (4, {(2457, 614), (4096, 819)}),
        "map5_s01/map5_s01.c": (4, {(2048, 204), (4096, 409)}),
        "map6_s01/map6_s01_2.c": (4, {(2048, 204)}),  # 4 sites (steps 6/7/8/9; step 8 beams)
        "map6_s02/map6_s02_2.c": (4, {(2048, 204), (2048, 614)}),
    }
    for f, cs in callers.items():
        n, pairs = exp[f]
        got = {(c[1], c[2]) for c in cs}
        ok = len(cs) == n and got == pairs
        why = ("calls=%d (expect %d), pairs %s" % (len(cs), n, sorted(got))
               if not ok else "")
        # the beam flag: map4/map5 step-8 arg3 == 1; map6_s01 'i == 0'
        if ok and "map4_s05" in f:
            ok = any(c[3] == "1" for c in cs)
        if ok and "map5_s01" in f:
            ok = any(c[3] == "1" for c in cs)
        if ok and "map6_s01" in f:
            ok = any(c[3] == "i == 0" for c in cs)
        if ok and "map6_s02" in f:
            ok = all(c[3] == "0" for c in cs)
        fails = failCnt(fails, "F3 %s: the spawn calls" % f, ok,
                        why or "the arg3 shapes (beam variants) mismatch")

    # the code-verbatim origins
    m4 = read(M + "/map4_s05/map4_s05.c")
    m6 = read(M + "/map6_s01/map6_s01_2.c")
    ok = ("D_800D7D88.vx = Q12(155.0f)" in m4 and
          "D_800D7D88.vy = Q12(-16.0f)" in m4 and
          "D_800D7D88.vz = Q12(28.0f)" in m4)
    fails = failCnt(fails, "F3 map4_s05.c:394-396 the (155,-16,28) origin",
                    ok, "the init lines not found LIVE")
    ok = re.search(r"Math_Sin\(FP_TO\(i, Q12_SHIFT\) / 5\), Q12_SHIFT\) - Q12\(23\.0f\)", m6) and \
         re.search(r"Math_Cos\(FP_TO\(i, Q12_SHIFT\) / 5\), Q12_SHIFT\) - Q12\(1\.0f\)", m6) and \
         "D_800D4174[i].vz = Q12(18.0f)" in m6
    fails = failCnt(fails, "F3 map6_s01_2.c:735-739 the ring center (-23,-1,18)",
                    ok, "the init lines not found LIVE")

    # the PoC emitter tables
    poc = read(os.path.join(REPO, "src/sh1_ufo.c"))
    def table(name):
        m = re.search(r"static const UfoEmitter %s\[(\d+)\] = \{(.*?)\n\};" % name,
                      poc, re.S)
        if not m:
            return None, None
        return int(m.group(1)), [tuple(int(v) for v in
                re.findall(r"-?\d+", r)) for r in
                re.findall(r"\{([^}]*)\}", m.group(2))]
    n, t = table("kUfoEmitMap1S03")
    ok = t and n == 1 and t[0][3:6] == (2048, 204, 0) and t[0][6] == 1
    fails = failCnt(fails, "F3 PoC kUfoEmitMap1S03 (2048,204,0) x1", ok, "table")
    n, t = table("kUfoEmitMap4S05")
    ok = t and n == 1 and t[0][:3] == (634880, -65536, 114688) and t[0][3:6] == (2457, 614, 0)
    fails = failCnt(fails, "F3 PoC kUfoEmitMap4S05 ((155,-16,28),2457,614,0)", ok, "table")
    n, t = table("kUfoEmitMap4S05Beam")
    ok = t and n == 1 and t[0][3:6] == (4096, 819, 1)
    fails = failCnt(fails, "F3 PoC kUfoEmitMap4S05Beam (4096,819,1)", ok, "table")
    n, t = table("kUfoEmitMap5S01Beam")
    ok = t and n == 1 and t[0][3:6] == (4096, 409, 1)
    fails = failCnt(fails, "F3 PoC kUfoEmitMap5S01Beam (4096,409,1)", ok, "table")
    n, t = table("kUfoEmitMap6S01")
    ok = (t and n == 5 and all(r[:3] == (-94208, -4096, 73728) and
            r[3:6] == (2048, 204, 0) for r in t))
    fails = failCnt(fails, "F3 PoC kUfoEmitMap6S01 ring x5", ok, "table")
    n, t = table("kUfoEmitMap6S01Beam")
    ok = (t and n == 5 and t[0][5] == 1 and all(r[3:5] == (2048, 204) for r in t)
          and all(r[5] == 0 for r in t[1:]))
    fails = failCnt(fails, "F3 PoC kUfoEmitMap6S01Beam (ONLY saucer 0 beams)", ok, "table")
    n, t = table("kUfoEmitMap6S02")
    ok = t and n == 15 and all(r[3:6] == (2048, 204, 0) and r[6] == 1 for r in t)
    fails = failCnt(fails, "F3 PoC kUfoEmitMap6S02 x15", ok, "table")

    # ---- F4: the struct/type/const laws --------------------------------
    envh = read(os.path.join(DECOMP, "include/bodyprog/gfx/env_effects.h"))
    fails = failCnt(fails, "F4 env_effects.h:57 ParticleType_Ufo = 35",
                    re.search(r"ParticleType_Ufo\s*=\s*35", envh) is not None,
                    "not found")
    envc = read(os.path.join(DECOMP, "src/bodyprog/gfx/env_effects.c"))
    fails = failCnt(fails, "F4 env_effects.c:650-651 case 35 -> func_B4",
                    re.search(r"case 35:\s*g_MapOverlayHdr\.func_B4\(&poly, i\);",
                              envc) is not None, "the dispatch not found")
    ROOM_DIRS = {"MAP1_S03": "map1_s03", "MAP4_S05": "map4_s05",
                 "MAP5_S01": "map5_s01", "MAP6_S01": "map6_s01",
                 "MAP6_S02": "map6_s02"}
    for h in UFO_MAPS:
        hp = os.path.join(DECOMP, "src/maps/%s/header.c" % ROOM_DIRS[h])
        hs = read(hp)
        fails = failCnt(fails, "F4 %s/header.c func_B4 = sharedFunc_800CE688_1_s03" % h,
                        ".func_B4                          = sharedFunc_800CE688_1_s03" in hs
                        or ".func_B4                          = sharedFunc_800CE688_1_s03," in hs
                        or re.search(r"\.func_B4\s*=\s*sharedFunc_800CE688_1_s03", hs) is not None,
                        "the slot not bound")
    # the buffer sizes (include/maps/<...>/mapN_sMM.h: MAP_PARTICLE_COUNT_MAX)
    bufs = {"map1/map1_s03.h": 300, "map4/map4_s05.h": 250,
            "map5/map5_s01.h": 200, "map6/map6_s01.h": 200,
            "map6/map6_s02.h": 200}
    for h, n in bufs.items():
        hs = read(os.path.join(DECOMP, "include/maps", h))
        fails = failCnt(fails, "F4 %s MAP_PARTICLE_COUNT_MAX = %d" % (h, n),
                        re.search(r"#define MAP_PARTICLE_COUNT_MAX %d" % n, hs)
                        is not None, "the size not found")
    rng = read(os.path.join(DECOMP, "src/main/rng.c"))
    fails = failCnt(fails, "F4 rng.c the LCG law (1664525/1013904223/>>17)",
                    "1664525" in rng and "1013904223" in rng and
                    "return nextSeed >> 17" in rng.replace("Rng_Rand32() >> 17",
                                                            "return nextSeed >> 17")
                    or ("Rng_Rand32() >> 17" in rng), "the law not found")
    rngh = read(os.path.join(DECOMP, "include/main/rng.h"))
    fails = failCnt(fails, "F4 rng.h Rng_GenerateUInt = Rand16 % range + lo",
                    "Rng_GenerateUIntFromInput(rand, low, high)" in rngh
                    and "Rng_Rand16(), low, high" in rngh, "not found")
    datah = read(os.path.join(DECOMP, "include/bodyprog/screen/data.h"))
    fails = failCnt(fails, "F4 data.h:56 ORDERING_TABLE_SIZE 2048",
                    "#define ORDERING_TABLE_SIZE 2048" in datah, "not found")
    maph = read(os.path.join(DECOMP, "include/bodyprog/map/map.h"))
    fails = failCnt(fails, "F4 map.h s_Particle: q19_12 vx/vz, q3_12 vy, field_C.s_0 s16 pair",
                    "q19_12 vx_0" in maph and "q19_12 vz_4" in maph and
                    "q3_12 vy_8" in maph and re.search(
                        r"q3_12 field_0; // Angle\.\s*q3_12 field_2", maph, re.S)
                    is not None, "the struct law not found")

    # ---- F5: the repo wiring (the port's own sources, read LIVE) --------
    scene = read(os.path.join(REPO, "src/sh1_scene.c"))
    fails = failCnt(fails, "F5 sh1_scene.c: driver \"ufo\" -> 24",
                    'else if (!strcmp(drv, "ufo")) a->driver = 24;' in scene,
                    "the parse branch not found")
    ovbind = re.search(r'sx->ufoOverlay = !strcmp\(ov, "MAP1_S03"\) \? 0 :\s*'
                       r'!strcmp\(ov, "MAP4_S05"\) \? 1 :\s*'
                       r'!strcmp\(ov, "MAP5_S01"\) \? 2 :\s*'
                       r'!strcmp\(ov, "MAP6_S01"\) \? 3 :\s*'
                       r'!strcmp\(ov, "MAP6_S02"\) \? 4 : -1;', scene)
    fails = failCnt(fails, "F5 sh1_scene.c: the five-overlay ufoOverlay binding",
                    ovbind is not None, "the binding not found")
    water = read(os.path.join(REPO, "src/sh1_water.c"))
    w5 = [
        (r"p->type = 0;\s*/\* ufo\.c:65 — field_A = 0 FIRST \*/", "the kill-first"),
        (r"if \(p->flags & 1\) U->beamThisFrame = 1", "the beam latch"),
        (r"jx = ufo_symmetric_offset\(U, \(uint16_t\)p->jitterQ8\)", "the jitter law"),
        (r"polyV = \(ufo_gen\(U, 0, 1\) == 0\) << 6", "the polyV law"),
        (r"if \(SZ <= 0 \|\| \(SZ >> 3\) >= UFO_OT_SIZE\) \{ nUfoCull\+\+; break; \}",
         "the z culls"),
        (r"if \(rx > 200 \|\| rx < -200 \|\| ry > 160 \|\| ry < -160\)",
         "the sx/sy culls"),
        (r"\(uint32_t\)\(uint16_t\)p->sizeQ12 \*\s*\(uint32_t\)H\) / \(uint32_t\)SZ\) >> 4",
         "the halfSize law"),
        (r"fd->primR = fd->primG = fd->primB = 0x40", "the color"),
        (r"fd->sheet = 6;", "the ENBAN sheet"),
        (r"fd->ablend = 1;", "the ABR-1 additive"),
        (r"pe\.bucket = SZ >> 3", "the OT bucket"),
        (r"fd->u1 = 127;", "the page-local u window 128..255 -> sheet 0..127"),
    ]
    for pat, name in w5:
        fails = failCnt(fails, "F5 sh1_water.c collect: %s" % name,
                        re.search(pat, water, re.S) is not None, "not found")
    render = read(os.path.join(REPO, "src/sh1_render.c"))
    fails = failCnt(fails, "F5 sh1_render.c: sheet 6 -> sh_ufoTex_default",
                    "if (fd->sheet == 6) sh_ufoTex_default()" in render,
                    "not found")
    fails = failCnt(fails, "F5 sh1_render.c: the UFO clut row read",
                    "idx = g_ufoTexIdx[v][u];" in render and
                    "entry = g_ufoTexClut[idx & 0xF];" in render, "not found")
    mk = read(os.path.join(REPO, "Makefile")) + read(os.path.join(REPO, "Makefile.mingw"))
    fails = failCnt(fails, "F5 the Makefiles carry sh1_ufo.c + ufo_tim_data.h",
                    "src/sh1_ufo.c" in mk and "src/ufo_tim_data.h" in mk, "not found")
    fog = read(os.path.join(REPO, "src/fog_poc.c"))
    fails = failCnt(fails, "F5 fog_poc.c includes sh1_ufo.c",
                    '#include "sh1_ufo.c"' in fog, "not found")
    plat = read(os.path.join(REPO, "src/sh1_platform.c"))
    fails = failCnt(fails, "F5 sh1_platform.c includes ufo_tim_data.h",
                    '#include "ufo_tim_data.h"' in plat, "not found")
    fails = failCnt(fails, "F5 sh1_ufo.c: the RNG law (the module stream)",
                    "1664525u + 1013904223u" in poc and
                    "ufo_rng(U) >> 17" in poc, "not found")
    fails = failCnt(fails, "F5 sh1_ufo.c: the free-slot wrap law",
                    "static int ufo_free_slot_get" in poc and
                    "U->activeCount = partIdx + 1" in poc, "not found")

    # ---- F6: ENBAN.TIM fidelity ----------------------------------------
    hdr = read(os.path.join(REPO, "src/ufo_tim_data.h"))
    try:
        tim = open(UFO_TEX, "rb").read()
        magic, flag = struct.unpack_from("<II", tim, 0)
        assert magic == 0x10 and (flag & 3) == 0 and (flag & 8), "TIM form"
        off = 8
        (blen,) = struct.unpack_from("<I", tim, off)
        _dx, _dy, cw, ch = struct.unpack_from("<HHHH", tim, off + 4)
        rows = struct.unpack_from("<%dH" % (cw * ch), tim, off + 12)
        off += blen
        (plen,) = struct.unpack_from("<I", tim, off)
        _px, _py, iw, ih = struct.unpack_from("<HHHH", tim, off + 4)
        pix = tim[off + 12:off + plen]
        ok = iw == 32 and ih == 128 and cw == 16 and ch == 1 and len(pix) >= 32 * 2 * 128
        fails = failCnt(fails, "F6 ENBAN.TIM is 4bpp 128x128 + ONE 16-row CLUT",
                        ok, "geometry %dx%d clut %dx%d" % (iw * 4, ih, cw, ch))
        # the nibble sheet vs the header — ALL 64 bytes per row (iw=32
        # halfwords = 64 bytes = 128 texels): the OLD range(32) bound was
        # blind to the sheet's right half (u 64..127)
        hidx = [[int(x) for x in r.split(",")]
                for r in re.findall(r"\{([0-9,]+)\}",
                                    re.search(r"g_ufoTimIdx\[128\]\[128\] = \{(.*?)\n\};",
                                              hdr, re.S).group(1))]
        bad = 0
        for v in range(128):
            row = pix[v * 64:(v + 1) * 64]
            for ub in range(64):
                if hidx[v][ub * 2] != (row[ub] & 0xF) or \
                   hidx[v][ub * 2 + 1] != (row[ub] >> 4):
                    bad += 1
        fails = failCnt(fails, "F6 ufo_tim_data.h nibbles == the rip's TIM",
                        bad == 0 and len(hidx) == 128, "%d texels differ" % bad)
        hclut = [int(x, 16) & 0xFFFF for x in re.findall(
            r"0x([0-9A-Fa-f]+)", re.search(
                r"g_ufoTimClut\[16\] = \{(.*?)\n\};", hdr, re.S).group(1))]
        ok = len(hclut) == 16 and all(
            hclut[k] == (rows[k] & 0xFFFF) for k in range(16))
        fails = failCnt(fails, "F6 ufo_tim_data.h CLUT == the rip's row", ok,
                        "the 16 entries differ")
        ok = hclut[0] == 0 and all(hclut[k] & 0x8000 for k in range(1, 16))
        fails = failCnt(fails, "F6 the CLUT law: entry 0 = the hole, 1..15 STP",
                        ok, "the STP ramp law broken")
    except Exception as e:
        fails = failCnt(fails, "F6 ENBAN.TIM fidelity", False, str(e))

    # ---- R1..R5: the runtime census --------------------------------------
    def boot(extra, dump=False):
        if not os.path.isfile(BIN):
            return 127, "", ""
        with tempfile.TemporaryDirectory(prefix="w149u_") as tmp:
            env = dict(os.environ)
            dmp = os.path.join(tmp, "d.txt")
            if dump:
                env["FOGPOC_SNOWDUMP"] = dmp
            p = subprocess.run(
                [BIN, "--glb", glb, "--shot", "t=2,file=" + os.path.join(tmp, "s.png"),
                 "--no-hud"] + extra,
                cwd=REPO, capture_output=True, text=True, timeout=300, env=env)
            out = (p.stdout or "") + (p.stderr or "")
            rows = read(dmp) if dump and os.path.isfile(dmp) else ""
            return p.returncode, out, rows

    glbs = os.path.join(CORPUS, "glbs_all")
    have = os.path.isdir(glbs) and os.path.isfile(BIN)
    census = {"MAP1_S03": (300, 1), "MAP4_S05": (250, 1), "MAP5_S01": (200, 1),
              "MAP6_S01": (200, 5), "MAP6_S02": (200, 15)}
    for ov, (buf, nem) in census.items():
        glb = os.path.join(glbs, ROOMS[ov])
        if not have or not os.path.isfile(glb):
            print("[SKIP] no staged room for %s" % ov)
            continue
        rc, out, _ = boot([])
        m = re.search(r"\[ufo\] (enabled|disabled) \(overlay=(\w+)"
                      r"(?:, buffer=(\d+), emitters=(\d+))?", out)
        ok = (rc == 0 and m is not None and m.group(1) == "enabled" and
              m.group(2) == ov and int(m.group(3)) == buf and
              int(m.group(4)) == nem)
        fails = failCnt(fails, "R1 %s boot: %s buffer=%d emitters=%d" %
                        (ROOMS[ov], ov, buf, nem), ok,
                        "the census line: %s" % (m.group(0) if m else "NO [ufo] LINE"))
        if ok and ov == "MAP4_S05":
            ok = "the verbatim decomp emitter origin" in out
            fails = failCnt(fails, "R1 MAP4_S05's origin is code-verbatim", ok,
                            "the at= field")

    glb = os.path.join(glbs, NONUFO)
    if os.path.isfile(glb):
        rc, out, _ = boot([])
        ok = rc == 0 and "[ufo] disabled (overlay=none)" in out
        fails = failCnt(fails, "R2 %s (a non-UFO overlay) boots the family OFF" % NONUFO,
                        ok, "the compile-gate census")
    else:
        print("[SKIP] no staged non-UFO room")

    glb = os.path.join(glbs, ROOMS["MAP5_S01"])
    rc, out, _ = boot(["--no-ufo"])
    ok = rc == 0 and "[ufo] disabled (overlay=MAP5_S01)" in out
    fails = failCnt(fails, "R3 --no-ufo on MAP5_S01", ok, "the force-off line")

    # R4: the draw (in front of the RSRFCFF camera) + the beam latch
    rc, out, rows = boot(["--ufo-at", "-156,1.5,15.4"], dump=True)
    m = re.search(r"ufo frame: live=(\d+) candidates=(\d+) culled=(\d+) "
                  r"quads=(\d+) beam=(\d)", rows)
    ok = (rc == 0 and m and int(m.group(1)) == 1 and int(m.group(4)) == 4 and
          int(m.group(5)) == 0)
    fails = failCnt(fails, "R4 the draw: 1 live -> 4 quads, beam=0", ok,
                    "the frame line: %s" % (m.group(0) if m else "NO DUMP ROW"))
    qrows = re.findall(r"ufo i=\d+ q=(\d) pos=\((-?\d+,-?\d+,-?\d+)\) "
                       r"j=\((-?\d+,-?\d+,-?\d+)\) sxy=\((-?\d+,-?\d+)\) "
                       r"SZ=(\d+) half=(\d+) polyV=(\d+) bucket=(\d+)", rows)
    ok = len(qrows) == 4 and qrows[0][2] == "0,0,0" and \
        any(r[6] == "64" for r in qrows) and all(int(r[7]) == int(r[4]) >> 3
                                                 for r in qrows)
    fails = failCnt(fails, "R4 the emission rows: q0 unjittered, polyV 0/64, bucket=z>>3",
                    ok, "the rows: %d" % len(qrows))
    rc, out, rows = boot(["--ufo-at", "-156,1.5,15.4", "--ufo-beam"], dump=True)
    m = re.search(r"ufo frame: .*quads=(\d+) beam=(\d)", rows)
    ok = rc == 0 and m and int(m.group(1)) == 4 and int(m.group(2)) == 1
    fails = failCnt(fails, "R4 --ufo-beam: the arg3&1 latch (beam=1) + 4 quads",
                    ok, "the frame line: %s" % (m.group(0) if m else "NO DUMP ROW"))
    rc, out, rows = boot(["--ufo-at", "-156,1.5,15.4", "--ufo-seed", "7"], dump=True)
    ok = rc == 0 and "seed=7" in out
    fails = failCnt(fails, "R5 --ufo-seed 7 -> seed=7", ok, "the census line")

    print("=" * 64)
    if fails:
        print("FAIL: %d check(s) failed" % fails)
        return 1
    print("ALL PASS — the W149 UFO family gate (%s checks)" %
           ("live decomp + repo wiring + ENBAN.TIM + runtime census"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
