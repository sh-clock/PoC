#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w189_sewer_rain_test.py — W189: the SEWER rain-law gates.

The engine compiles maps/common/particles/particle.c PER MAP OVERLAY. The
MAP5_S00 || MAP6_S03 (sewer — the DR*/DRU* rooms) build of the RAIN laws
differs from the generic rain build in FIVE places; the PoC's rain port
carried only the generic form everywhere (audit W189-C4, fix W189-D/F4;
the fifth — the streak COLOR — audit W198-E F1, fix W198-F5):

  1. Particle_Spawn case 1 (particle.c:3551-3557):
       #if defined(MAP5_S00) || defined(MAP6_S03)
           position1.vy = position0.vy - Q12(0.125f);   (= 512 tail)
           movement.vy  = Q12(0.0091f);                 (= 37 start speed)
       #else
           position1.vy = g_WeatherParticle_Position.vy; (= SNOW_BOX_Y)
           movement.vy  = Q12(0.03675f);                (= 150)
  2. Particle_MovementUpdate's deltaXCase1/deltaZCase1 source
     (particle.c:3188-3194): the function head `#elif defined(MAP5_S00) ||
     defined(MAP6_S03)` computes the BOX delta (g_WeatherParticle_
     PrevPosition - g_WeatherParticle_Position — the SAME source as the
     snow pass's deltaXCase0 :3189-3190); the generic build instead
     computes the VIEW delta inside case 1 (:3273-3275:
     Vectors1.viewPosition - Vectors0.viewPosition).
  3./4. The position1 store POINTS (particle.c:3277-3279 vs :3285-3287 +
     :3291-3294): the generic build snapshots the tail at the case HEAD
     (pre-update, pos1.vy off the OLD movement.vy); the sewer build stores
     pos1.vy AFTER the vy update (pos0.vy - Q12(0.125f), a FIXED tail, NOT
     movement.vy) and pos1.xz AFTER the vz update.
  5. Particle_RainDraw's STREAK prim color (particle.c:2789-2807): the
     non-(drawCase 1||4) arm —
       #if defined(MAP5_S00) || defined(MAP6_S03)
           r = (g_WorldEnv_RainColor.r * 3) >> 1;    (per channel — 1.5x)
       #else
           r = g_WorldEnv_RainColor.r;               (the raw channel)
     The u8 domain: g_WorldEnv_RainColor is a CVECTOR (u_char r,g,b,cd —
     libgte.h:153-155) and the locals r/g/b are u8 (particle.c:2731-2733),
     so the engine arithmetic is int-promote * 3, >> 1, u8 store (mod-256
     wrap; the wrap matters only past channel 170). Runtime-gated by the
     SAME Snow.sewerRain flag the first four laws ride (#962), set at boot
     from the GLB's envOverlay (MAP5_S00/MAP6_S03, sh1_main.c:7118-7120).

The Q12 truncation law: fixed_point.h:30-31 TO_FIXED(x, shift) =
(s32)((x) * (1 << (shift))) — the (s32) cast truncates:
  Q12(0.125f)   = 4096 * 0.125  = 512     (exact)
  Q12(0.0091f)  = 4096 * 0.0091 = 37.2736 -> 37
  Q12(0.03675f) = 4096 * 0.03675 = 150.528 -> 150

Sections:
  ENGINE-LAW  — the decomp parsed LIVE ($SH1_DECOMP, default
                /home/z/my-project/shdecomp); SKIPped if absent.
  PORT-SOURCE — regex+order asserts over src/sh1_rain.c
                ($PORT_RAIN overrides — the CONTROL run points it at the
                pristine origin/main copy, which must FAIL).
  PORT-COLOR  — the fifth law's port form in src/sh1_water.c
                ($PORT_WATER overrides — the W198-F5 CONTROL run points
                it at the pristine origin/main copy: the SEWER-leg gates
                must FAIL there, the generic-form gate must still PASS —
                the generic path is byte-identical by construction).
  CORPUS      — the tracked GLB corpus parsed LIVE (DRU0100 = the sewer
                room MAP6_S03 field16=2/field17=5 -> drawCase 3 -> the
                else arm; SPU0401 = the GENERIC rain control MAP4_S03
                field16=2/field17=6 -> drawCase 3 -> the else arm, raw
                color; THRF9FD = MAP2_S00 field16=1 -> drawCase 1 -> the
                fog arm, untouched) + the compiled COLOR harness: the
                engine's exact u8 expression vs the port's, swept over
                all 256 channel values, driven by the GLB's own preset
                rainColor rows.

CONTROL: on pristine origin/main this gate FAILS (no sewer branch in
rain_spawn / rain_movement_update, the view delta passed unconditionally;
W198-F5: no S->sewerRain streak-color gate in sh1_water.c). On the
W189-D + W198-F5 fixes it passes.

Usage: python3 tools/tests/w189_sewer_rain_test.py   (needs cc)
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
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/shdecomp")
PORT_RAIN = os.environ.get("PORT_RAIN",
                           os.path.join(REPO, "src", "sh1_rain.c"))
PORT_WATER = os.environ.get("PORT_WATER",
                            os.path.join(REPO, "src", "sh1_water.c"))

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
    pc_path = decomp_path("src", "maps", "common", "particles", "particle.c")
    fp_path = decomp_path("include", "bodyprog", "math", "fixed_point.h")
    if not (os.path.isfile(pc_path) and os.path.isfile(fp_path)):
        print("  (SKIP: no decomp at %s — set $SH1_DECOMP)" % DECOMP)
        return 0
    pc = lines_of(pc_path)
    fp = lines_of(fp_path)

    # ---- 1: the spawn #if structure (particle.c:3549-3557) ----------------
    fails += gate("particle.c:3549: position0.vy = Position.vy + "
                  "Q12(Rng_GenerateInt(0, 2)) (the tail's pos0 read follows)",
                  "localPart->position0.vy = g_WeatherParticle_Position.vy"
                  " + Q12(Rng_GenerateInt(0, 2));" in pc[3548])
    fails += gate("particle.c:3551: the sewer #if of the spawn laws",
                  "#if defined(MAP5_S00) || defined(MAP6_S03)" == pc[3550].strip())
    fails += gate("particle.c:3552-3553: the sewer spawn laws "
                  "(pos1.vy = pos0.vy - Q12(0.125f); mv.vy = Q12(0.0091f))",
                  "localPart->position1.vy = localPart->position0.vy - "
                  "Q12(0.125f);" in pc[3551] and
                  "localPart->movement.vy = Q12(0.0091f);" in pc[3552])
    fails += gate("particle.c:3554-3556: the generic spawn laws "
                  "(pos1.vy = Position.vy; mv.vy = Q12(0.03675f))",
                  "#else" == pc[3553].strip() and
                  "localPart->position1.vy = g_WeatherParticle_Position.vy;"
                  in pc[3554] and
                  "localPart->movement.vy = Q12(0.03675f);" in pc[3555])
    # the read point: pos0.vy was assigned at :3549, read at :3552 — AFTER
    fails += gate("particle.c:3552 reads pos0.vy AFTER its own :3549 "
                  "assignment (the random 0-2 draw rides into the tail)",
                  "localPart->position0.vy -" in pc[3551])

    # ---- 2: the delta source (particle.c:3188-3194 + :3273-3275) ----------
    fails += gate("particle.c:3188-3190: the snow pass's BOX delta "
                  "(deltaXCase0 = PrevPosition - Position)",
                  "deltaXCase0 = g_WeatherParticle_PrevPosition.vx - "
                  "g_WeatherParticle_Position.vx;" in pc[3188])
    fails += gate("particle.c:3191: the sewer #elif — the RAIN pass's "
                  "deltaCase1 is the BOX delta",
                  "#elif defined(MAP5_S00) || defined(MAP6_S03)"
                  == pc[3190].strip())
    fails += gate("particle.c:3192-3193: deltaXCase1 = PrevPosition - "
                  "Position (the box delta, NOT the view delta)",
                  "deltaXCase1 = g_WeatherParticle_PrevPosition.vx - "
                  "g_WeatherParticle_Position.vx;" in pc[3191] and
                  "deltaZCase1 = g_WeatherParticle_PrevPosition.vz - "
                  "g_WeatherParticle_Position.vz;" in pc[3192])
    fails += gate("particle.c:3273-3275: the generic compile's VIEW delta "
                  "(Vectors1 - Vectors0, inside #if !MAP5_S00 && !MAP6_S03)",
                  "#if !defined(MAP5_S00) && !defined(MAP6_S03)"
                  == pc[3272].strip() and
                  "deltaXCase1 = g_WeatherParticle_Vectors1.viewPosition.vx"
                  " - g_WeatherParticle_Vectors0.viewPosition.vx;"
                  in pc[3273] and
                  "deltaZCase1 = g_WeatherParticle_Vectors1.viewPosition.vz"
                  " - g_WeatherParticle_Vectors0.viewPosition.vz;"
                  in pc[3274])

    # ---- 3./4.: the position1 store points -------------------------------
    fails += gate("particle.c:3277-3279: the GENERIC head tail store "
                  "(pre-update, pos1.vy off the OLD movement.vy)",
                  "localPart->position1.vx = localPart->position0.vx;"
                  in pc[3276] and
                  "localPart->position1.vz = localPart->position0.vz;"
                  in pc[3277] and
                  "localPart->position1.vy = localPart->position0.vy - "
                  "localPart->movement.vy;" in pc[3278])
    fails += gate("particle.c:3281-3283: vx update, gravity, vy update "
                  "(both compiles, in order)",
                  "localPart->position0.vx += TIMESTEP_SCALE_30_FPS"
                  "(*deltaTime, g_WeatherParticle_SpeedX + deltaXCase1);"
                  in pc[3280] and
                  "localPart->movement.vy += sharedData_800E32D4_0_s00;"
                  in pc[3281] and
                  "localPart->position0.vy += TIMESTEP_SCALE_30_FPS"
                  "(*deltaTime, localPart->movement.vy << 2);" in pc[3282])
    fails += gate("particle.c:3285-3287: the SEWER pos1.vy store AFTER the "
                  "vy update (pos0.vy - Q12(0.125f) — a FIXED tail)",
                  "#if defined(MAP5_S00) || defined(MAP6_S03)"
                  == pc[3284].strip() and
                  "localPart->position1.vy = localPart->position0.vy - "
                  "Q12(0.125f);" in pc[3285])
    fails += gate("particle.c:3289: the vz update sits BETWEEN the sewer "
                  "pos1.vy and pos1.xz stores",
                  "localPart->position0.vz += TIMESTEP_SCALE_30_FPS"
                  "(*deltaTime, g_WeatherParticle_SpeedZ + deltaZCase1);"
                  in pc[3288])
    fails += gate("particle.c:3291-3294: the SEWER pos1.xz store AFTER the "
                  "vz update",
                  "#if defined(MAP5_S00) || defined(MAP6_S03)"
                  == pc[3290].strip() and
                  "localPart->position1.vx = localPart->position0.vx;"
                  in pc[3291] and
                  "localPart->position1.vz = localPart->position0.vz;"
                  in pc[3292] and "#endif" == pc[3293].strip())

    # ---- the truncation law (fixed_point.h:30-31) -------------------------
    fails += gate("fixed_point.h:30-31: TO_FIXED(x, shift) = "
                  "(s32)((x) * (1 << (shift))) — the (s32) cast truncates",
                  "#define TO_FIXED(x, shift)" in fp[29] and
                  "(s32)((x) * (1 << (shift)))" in fp[30])

    # ---- the box-origin write site (the delta's source) ------------------
    fails += gate("particle.c:859-860: g_WeatherParticle_Position x/z = "
                  "viewPos + forward*3m (the per-tick box origin)",
                  "g_WeatherParticle_Position.vx = "
                  "g_WeatherParticle_Vectors0.viewPosition.vx +"
                  in pc[858])
    fails += gate("particle.c:862-865: Position.vy = Q12(-6.0) "
                  "(non-MAP1_S06 — the generic pos1[1] value)",
                  "g_WeatherParticle_Position.vy = Q12(-6.0);" in pc[863])

    # ---- the already-modeled sewer laws (context: gravity + density) ------
    fails += gate("particle.c:384-390: E32D4 = 3 (sewer) / 30 (generic)",
                  "sharedData_800E32D4_0_s00 = 3;" in pc[385] and
                  "sharedData_800E32D4_0_s00 = 30;" in pc[387])
    fails += gate("particle.c:705-709: SnowInit density 1 (sewer) / 10",
                  "#if defined(MAP5_S00) || defined(MAP6_S03)"
                  == pc[704].strip() and
                  "density = 1;" in pc[705] and "density = 10;" in pc[707])

    # ---- 5: the STREAK COLOR variant (W198-E F1, particle.c:2789-2807) ----
    fails += gate("particle.c:2789: the streak (case 1) color's fog branch "
                  "is drawCase 1||4",
                  "if (D_800C39A0 == 1 || D_800C39A0 == 4)" in pc[2788])
    fails += gate("particle.c:2791: the fog arm grades ONE channel gray "
                  "(RainColor.r - fog(depth)>>5)",
                  "color = g_WorldEnv_RainColor.r - "
                  "(func_80055A50(depth) >> 5);" in pc[2790])
    fails += gate("particle.c:2796+2798: the else arm opens the SEWER "
                  "compile #if",
                  "else" == pc[2795].strip() and
                  "#if defined(MAP5_S00) || defined(MAP6_S03)"
                  == pc[2797].strip())
    fails += gate("particle.c:2799-2801: the sewer variant is (x*3)>>1 "
                  "per channel",
                  "r = (g_WorldEnv_RainColor.r * 3) >> 1;" in pc[2798] and
                  "g = (g_WorldEnv_RainColor.g * 3) >> 1;" in pc[2799] and
                  "b = (g_WorldEnv_RainColor.b * 3) >> 1;" in pc[2800])
    fails += gate("particle.c:2802-2805: the generic arm is the raw channel",
                  "#else" == pc[2801].strip() and
                  "r = g_WorldEnv_RainColor.r;" in pc[2802] and
                  "g = g_WorldEnv_RainColor.g;" in pc[2803] and
                  "b = g_WorldEnv_RainColor.b;" in pc[2804])
    fails += gate("particle.c:2731-2733: the locals r/g/b are u8 (the "
                  "(x*3)>>1 store wraps mod 256)",
                  pc[2730].split()[:2] == ["u8", "r;"] and
                  pc[2731].split()[:2] == ["u8", "g;"] and
                  pc[2732].split()[:2] == ["u8", "b;"])
    lg_path = decomp_path("include", "psyq", "libgte.h")
    if os.path.isfile(lg_path):
        lg = lines_of(lg_path)
        fails += gate("libgte.h:153-155: g_WorldEnv_RainColor's CVECTOR "
                      "channels are u_char",
                      "u_char" in lg[153] and "r, g, b, cd;" in lg[153])
    fails += gate("particle.c:3742-3748: the drawCase writer — arg1==2 "
                  "maps to 3, else arg1 verbatim",
                  "if (arg1 == 2)" in pc[3741] and
                  "D_800C39A0 = 3;" in pc[3743] and
                  "D_800C39A0 = arg1;" in pc[3747])
    ls_path = decomp_path("src", "bodyprog", "game_boot", "load_screen.c")
    if os.path.isfile(ls_path):
        ls = lines_of(ls_path)
        fails += gate("load_screen.c:36: the map-load boot call "
                      "particleEnviromentSet(field_17, field_16)",
                      "g_MapOverlayHdr.particleEnviromentSet("
                      "g_MapOverlayHdr.field_17, g_MapOverlayHdr.field_16);"
                      in ls[35])
    for hdr, base in (("map5_s00", 44), ("map6_s03", 38)):
        hp = decomp_path("src", "maps", hdr, "header.c")
        if os.path.isfile(hp):
            hl = lines_of(hp)
            ok16 = ".field_16" in hl[base] and "= 2," in hl[base]
            ok17 = ".field_17" in hl[base + 1] and "= 5," in hl[base + 1]
            fails += gate(
                "%s/header.c: field_16=2 field_17=5 -> boot "
                "EnvironmentSet(5, 2) -> D_800C39A0=3 (drawCase 3 is NOT "
                "1||4 -> the else arm -> the (x*3)>>1 sewer color)" % hdr,
                ok16 and ok17)
    return fails


# -------------------------------------------------------------- PORT SOURCE
def port_source():
    print("== THE PORT SOURCE (%s) ==" % PORT_RAIN)
    fails = 0
    if not os.path.isfile(PORT_RAIN):
        return gate("src/sh1_rain.c exists", False, PORT_RAIN)
    code = strip_comments(text_of(PORT_RAIN))
    lines = code.splitlines()
    joined = "\n".join(lines)

    # ---- 1: rain_spawn's sewer branch -------------------------------------
    ok = ("if (S->sewerRain) {" in joined and
          "p->pos1[1] = p->pos[1] - 512;" in joined and
          re.search(r"p->mv\[1\]\s*=\s*37;", joined) is not None and
          re.search(r"p->mv\[1\]\s*=\s*RAIN_Y_START_SPEED;", joined)
          is not None and
          "p->pos1[1] = SNOW_BOX_Y;" in joined)
    fails += gate("rain_spawn: the sewer spawn branch (pos1[1] = pos[1] - "
                  "512 / mv[1] = 37) beside the generic arm (SNOW_BOX_Y / "
                  "RAIN_Y_START_SPEED), gated on S->sewerRain", ok)

    # the read point: the sewer tail must read p->pos[1] AFTER the pos[1]
    # assignment (the decomp's :3549 -> :3552 order)
    m_assign = re.search(r"p->pos\[1\] = SNOW_BOX_Y \+", joined)
    m_tail = re.search(r"p->pos1\[1\] = p->pos\[1\] - 512;", joined)
    ok = (m_assign is not None and m_tail is not None and
          m_assign.start() < m_tail.start())
    fails += gate("rain_spawn: the sewer tail reads p->pos[1] AFTER the "
                  "pos[1] assignment (the random 0-2 draw rides along)", ok)

    # ---- 2: the delta routing --------------------------------------------
    ok = (re.search(r"int32_t rainDX = S->sewerRain \? deltaX : deltaX1;",
                   joined) is not None and
          re.search(r"int32_t rainDZ = S->sewerRain \? deltaZ : deltaZ1;",
                    joined) is not None and
          re.search(r"rain_movement_update\(S, p, &randv, rainDX, rainDZ, "
                    r"dtQ12\);", joined) is not None)
    fails += gate("snow_tick: the pass-1 delta is compile-selected "
                  "(sewer -> the BOX delta deltaX/deltaZ, generic -> the "
                  "VIEW delta deltaX1/deltaZ1) and rain_movement_update "
                  "receives rainDX/rainDZ", ok)

    # ---- 3./4.: the movement-update store points -------------------------
    # scope to the rain_movement_update FUNCTION (rain_spawn_movement_apply
    # shares some lines verbatim — the engine's warm-up apply is the same
    # for every rain compile and must stay untouched)
    m_fun = re.search(r"static void rain_movement_update\(.*?\n\}",
                      joined, flags=re.S)
    ok = m_fun is not None
    fails += gate("rain_movement_update: the function is present in "
                  "src/sh1_rain.c", ok)
    body = m_fun.group(0) if ok else ""
    # the generic head block is gated on !sewerRain and precedes the vx update
    m_head = re.search(r"if \(!S->sewerRain\) \{\s*"
                       r"p->pos1\[0\] = p->pos\[0\];\s*"
                       r"p->pos1\[2\] = p->pos\[2\];\s*"
                       r"p->pos1\[1\] = p->pos\[1\] - p->mv\[1\];\s*\}",
                       body)
    m_vx = re.search(r"p->pos\[0\] \+= \(S->windX \+ deltaX\) \* dtQ12 "
                     r"/ SNOW_TS30;", body)
    m_grav = re.search(r"p->mv\[1\] = \(int16_t\)\(p->mv\[1\] \+ "
                       r"S->rainGravity\);", body)
    m_vy = re.search(r"p->pos\[1\] \+= \(p->mv\[1\] << 2\) \* dtQ12 / "
                     r"SNOW_TS30;", body)
    m_vz = re.search(r"p->pos\[2\] \+= \(S->windZ \+ deltaZ\) \* dtQ12 / "
                     r"SNOW_TS30;", body)
    m_tvy = re.search(r"if \(S->sewerRain\) \{\s*"
                      r"p->pos1\[1\] = p->pos\[1\] - 512;\s*\}", body)
    m_txz = re.search(r"if \(S->sewerRain\) \{\s*"
                      r"p->pos1\[0\] = p->pos\[0\];\s*"
                      r"p->pos1\[2\] = p->pos\[2\];\s*\}", body)
    ok = all(m is not None for m in
             (m_head, m_vx, m_grav, m_vy, m_tvy, m_vz, m_txz))
    fails += gate("rain_movement_update: all four store points present "
                  "(generic head block, sewer vy-tail, sewer xz-tail)", ok)
    # the ORDER: head < vx < gravity < vy < sewer-vy-tail < vz < sewer-xz
    if ok:
        order = [m_head.start(), m_vx.start(), m_grav.start(), m_vy.start(),
                 m_tvy.start(), m_vz.start(), m_txz.start()]
        ok = order == sorted(order)
        fails += gate("rain_movement_update: the store ORDER is the "
                      "engine's — head < vx < gravity < vy < sewer-vy-tail"
                      " < vz < sewer-xz-tail", ok)
    else:
        fails += gate("rain_movement_update: the store ORDER is the "
                      "engine's", False, "store points missing above")
    return fails


# ------------------------------------------------------- PORT COLOR (W198-F5)
def port_source_color():
    print("== THE PORT COLOR SOURCE (%s) ==" % PORT_WATER)
    fails = 0
    if not os.path.isfile(PORT_WATER):
        return gate("src/sh1_water.c exists", False, PORT_WATER)
    raw = text_of(PORT_WATER)
    code = strip_comments(raw)
    joined = code

    # ---- the generic arm is the PRE-FIX FORM, byte-identical -------------
    ok = ("r = base ? base[0] : 14;" in joined and
          "g = base ? base[1] : 14;" in joined and
          "b = base ? base[2] : 30;" in joined)
    fails += gate("the streak else-branch keeps the generic selection "
                  "VERBATIM (base[0]/[1]/[2] ternaries + the {14,14,30} "
                  "field_25 fallback)", ok)

    # ---- the SEWER leg: the (x*3)>>1 gate on S->sewerRain ----------------
    m_sewer = re.search(
        r"if \(S->sewerRain\) \{\s*"
        r"r = \(\(r \* 3\) >> 1\) & 0xFF;\s*"
        r"g = \(\(g \* 3\) >> 1\) & 0xFF;\s*"
        r"b = \(\(b \* 3\) >> 1\) & 0xFF;\s*\}", joined)
    fails += gate("the sewer streak color: if (S->sewerRain) applies "
                  "((x*3)>>1)&0xFF to ALL THREE channels "
                  "(particle.c:2799-2801, u8 store law)", m_sewer is not None)
    fails += gate("the sewerRain color gate appears EXACTLY ONCE in "
                  "sh1_water.c (no scatter)",
                  len(re.findall(r"S->sewerRain", joined)) == 1)

    # ---- the ORDER: inside the streak state==1 arm, after the drawCase
    #      1||4 if/else chain's else-branch selection, before the rfd store
    # (the drawCase 1||4 test is scoped INSIDE the streak arm — the snow
    #  flake branch at :3142 carries the same expression; an unscoped
    #  search would compare against the WRONG arm's check)
    m_case1 = re.search(r"if \(p->state == 1\) \{", joined)
    if m_case1 is None:
        return fails + gate("the streak arm if (p->state == 1) is present",
                            False)
    scope = joined[m_case1.start():]
    m_dc = re.search(r"if \(S->drawCase == 1 \|\| S->drawCase == 4\) \{",
                     scope)
    m_sel = re.search(r"r = base \? base\[0\] : 14;", scope)
    m_rfd = re.search(r"pe\.rfd\.primR = r; pe\.rfd\.primG = g; "
                      r"pe\.rfd\.primB = b;", scope)
    m_sewer_sc = re.search(
        r"if \(S->sewerRain\) \{\s*"
        r"r = \(\(r \* 3\) >> 1\) & 0xFF;\s*"
        r"g = \(\(g \* 3\) >> 1\) & 0xFF;\s*"
        r"b = \(\(b \* 3\) >> 1\) & 0xFF;\s*\}", scope)
    if m_sewer is not None and m_sewer_sc is not None:
        order = [m.start() for m in (m_dc, m_sel, m_sewer_sc, m_rfd)]
        ok = all(m is not None for m in (m_dc, m_sel, m_rfd)) and \
             order == sorted(order)
        fails += gate("the color gate ORDER: state==1 streak arm < drawCase "
                      "1||4 check < base selection < sewer multiply < "
                      "pe.rfd.primR store", ok)
    else:
        fails += gate("the color gate ORDER (skipped — sewer gate missing "
                      "above)", False)

    # ---- the cite: the decomp anchor rides the source --------------------
    fails += gate("the streak color comment cites particle.c:2796-2806",
                  "particle.c:2796-2806" in raw)

    # ---- the FOG arm and the DRIP/SPLASH arms stay untouched -------------
    fails += gate("the drawCase 1||4 FOG arm is untouched "
                  "(engine_fog_80055A50 >> 5, & 0xFFu)",
                  re.search(r"engine_fog_80055A50\(R->fog, otz\) >> 5",
                            joined) is not None)
    fails += gate("the DRIP color (state-based cc/cc/cc+0x18) is untouched "
                  "— the engine's drip has NO sewer variant (particle.c:"
                  "3089)", "pe.rfd.primB = cc + 0x18;" in joined)
    return fails


# ------------------------------------------------------------ CORPUS (W198-F5)
def glb_env(glb_path):
    """the SH1X.env block of a tracked GLB, parsed live from the JSON chunk"""
    import json
    d = open(glb_path, "rb").read()
    magic, ver, total = struct.unpack("<III", d[:12])
    if magic != 0x46546C67:
        return None
    clen, ctype = struct.unpack("<II", d[12:20])
    if ctype != 0x4E4F534A:
        return None
    js = json.loads(d[20:20 + clen].decode("utf-8"))
    return js["scenes"][0]["extras"]["SH1X"]["env"]


def corpus_color():
    print("== THE CORPUS COLOR LEG (the tracked GLBs parsed LIVE) ==")
    fails = 0
    dr = glb_env(os.path.join(REPO, "DRU0100.glb"))
    sp = glb_env(os.path.join(REPO, "SPU0401.glb"))
    th = glb_env(os.path.join(REPO, "THRF9FD.glb"))
    if dr is None or sp is None or th is None:
        return gate("the tracked GLB corpus (DRU0100/SPU0401/THRF9FD) "
                    "parses", False)

    fails += gate("DRU0100 = THE SEWER ROOM: overlay MAP6_S03, field16=2 "
                  "field17=5, particleCompile rain -> sewerRain=1, boot "
                  "EnvironmentSet(5,2) -> drawCase 3 (else arm, the 1.5x)",
                  dr["overlay"] == "MAP6_S03" and dr["field16"] == 2 and
                  dr["field17"] == 5 and dr["particleCompile"] == "rain")
    fails += gate("SPU0401 = THE GENERIC RAIN CONTROL: overlay MAP4_S03 "
                  "(rain compile, NOT the sewer pair), field16=2 field17=6 "
                  "-> drawCase 3 (else arm, the RAW color)",
                  sp["overlay"] == "MAP4_S03" and sp["field16"] == 2 and
                  sp["field17"] == 6 and sp["particleCompile"] == "rain")
    fails += gate("THRF9FD = the fog-arm control: overlay MAP2_S00, "
                  "field16=1 -> drawCase 1 (the 1||4 FOG arm — the color "
                  "fix cannot touch it)",
                  th["overlay"] == "MAP2_S00" and th["field16"] == 1)

    # the preset rainColor rows of the sewer room (live values -> the
    # compiled harness below + the python model)
    p0 = [int(x) for x in dr["preset0"]["rainColor"]]
    p1 = [int(x) for x in dr["preset1"]["rainColor"]]
    e0 = [((x * 3) >> 1) & 0xFF for x in p0]
    e1 = [((x * 3) >> 1) & 0xFF for x in p1]
    ok = (e0 == [((x * 3) >> 1) & 0xFF for x in p0] and
          all(e0[k] >= p0[k] for k in range(3)))
    fails += gate("the python model: DRU0100 preset rainColors %s/%s -> "
                  "sewer streaks %s/%s ((x*3)>>1, >= the raw channel)"
                  % (p0, p1, e0, e1), ok)

    # ---- the compiled harness: the ENGINE expression vs the PORT form ----
    # engine: u8 locals r/g/b, CVECTOR channel (u_char) — (ch*3)>>1 into
    #         a u8 local (int promotion, >>1, mod-256 store)
    # port:   int r = ((r * 3) >> 1) & 0xFF;
    harness = r"""
#include <stdint.h>
typedef unsigned char u8;
static unsigned engine_ch(u8 ch) {   /* particle.c:2799-2801 verbatim */
    u8 r = (ch * 3) >> 1;            /* u8 local: mod-256 store       */
    return r;
}
static unsigned port_ch(int v) {     /* sh1_water.c's W198-F5 form    */
    int r = ((v * 3) >> 1) & 0xFF;
    return (unsigned)r;
}
int main(void) {
    for (int v = 0; v <= 255; v++)
        if (engine_ch((u8)v) != port_ch(v)) return 1;   /* the sweep */
    int p0[3] = {%d, %d, %d};        /* DRU0100 preset0 rainColor    */
    int p1[3] = {%d, %d, %d};        /* DRU0100 preset1 rainColor    */
    int f0[3] = {14, 14, 30};        /* the field_25 no-env fallback */
    for (int c = 0; c < 3; c++) {
        if (engine_ch((u8)p0[c]) != (unsigned)(((p0[c] * 3) >> 1) & 0xFF))
            return 2;
        if (engine_ch((u8)p1[c]) != (unsigned)(((p1[c] * 3) >> 1) & 0xFF))
            return 3;
        if (port_ch(p0[c]) != engine_ch((u8)p0[c])) return 4;
        if (port_ch(p1[c]) != engine_ch((u8)p1[c])) return 5;
        if (port_ch(f0[c]) != (unsigned)(((f0[c] * 3) >> 1) & 0xFF))
            return 6;
    }
    return 0;
}
""" % (p0[0], p0[1], p0[2], p1[0], p1[1], p1[2])
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w198_color_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        exe = os.path.join(tmp, "harness")
        open(csrc, "w").write(harness)
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra",
             "-Wno-unused-parameter", csrc, "-lm", "-o", exe],
            capture_output=True, text=True)
        if comp.returncode != 0:
            fails += gate("the color harness compiles", False,
                          comp.stderr[-400:])
            return fails
        fails += gate("the color harness compiles", True)
        run = subprocess.run([exe], capture_output=True, text=True,
                             timeout=120)
        fails += gate("the engine u8 (ch*3)>>1 == the port ((v*3)>>1)&0xFF "
                      "for ALL 256 channel values + the DRU0100 preset rows "
                      "%s->%s %s->%s + the {14,14,30} fallback -> {21,21,45}"
                      " (exit 0)" % (p0, e0, p1, e1),
                      run.returncode == 0, "rc=%d" % run.returncode)
    return fails


# ------------------------------------------------------------------ NUMERIC
HARNESS_C = r"""
#include <stdint.h>
typedef signed int s32;
/* fixed_point.h:30-31 verbatim — the (s32) cast truncates toward zero */
#define TO_FIXED(x, shift) \
    (s32)((x) * (1 << (shift)))
#define Q12(x) TO_FIXED(x, 12)
int main(void) {
    if (Q12(0.125f)   != 512) return 1;  /* exact */
    if (Q12(0.0091f)  != 37)  return 2;  /* 4096*0.0091 = 37.2736 -> 37 */
    if (Q12(0.03675f) != 150) return 3;  /* 4096*0.03675 = 150.528 -> 150 */
    if (Q12(-6.0)     != -24576) return 4;
    return 0;
}
"""


def numeric():
    print("== THE NUMERIC HARNESS (the REAL TO_FIXED law, compiled) ==")
    fails = 0
    cc = os.environ.get("CC", "cc")
    with tempfile.TemporaryDirectory(prefix="w189_laws_") as tmp:
        csrc = os.path.join(tmp, "harness.c")
        exe = os.path.join(tmp, "harness")
        open(csrc, "w").write(HARNESS_C)
        comp = subprocess.run(
            [cc, "-O2", "-std=c99", "-Wall", "-Wextra",
             "-Wno-unused-parameter", csrc, "-lm", "-o", exe],
            capture_output=True, text=True)
        if comp.returncode != 0:
            fails += gate("the harness compiles", False, comp.stderr[-400:])
            return fails
        fails += gate("the harness compiles", True)
        run = subprocess.run([exe], capture_output=True, text=True,
                             timeout=120)
        fails += gate("Q12(0.125f)=512, Q12(0.0091f)=37, Q12(0.03675f)=150, "
                      "Q12(-6.0)=-24576 (the (s32) truncation law, exit 0)",
                      run.returncode == 0, f"rc={run.returncode}")

    # the independent float32 model (no C): IEEE754 single round-trip
    import struct

    def q12f(x):
        f = struct.unpack("f", struct.pack("f", x))[0]  # the float32 value
        v = f * 4096.0
        return int(v)  # truncation toward zero
    ok = (q12f(0.125) == 512 and q12f(0.0091) == 37 and
          q12f(0.03675) == 150 and q12f(-6.0) == -24576)
    fails += gate("the independent float32 model agrees "
                  "(Python struct round-trip)", ok)
    return fails


def main():
    print("=" * 72)
    print("W189 SEWER RAIN-LAWS TEST (sections: ENGINE-LAW, PORT-SOURCE, "
          "PORT-COLOR [W198-F5], CORPUS [W198-F5], NUMERIC)")
    print("=" * 72)
    fails = engine_law()
    fails += port_source()
    fails += port_source_color()
    fails += corpus_color()
    fails += numeric()
    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
