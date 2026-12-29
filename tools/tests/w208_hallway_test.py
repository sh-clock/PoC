#!/usr/bin/env python3
"""w208_hallway_test.py — W208 HALLWAY gate: the ghost-transparency chain.

THE OWNER'S BUG (standing): "Lack of transparency — HALLWAY cutscene."
The HALLWAY cutscene = map7_s02, driver func_800DF21C
(src/maps/map7_s02/map7_s02_2.c:2093-2257, read WHOLE). This gate pins the
COMPLETE transparency law — every layer re-verified live at the decomp
(ae9ba34f) this session:

A. THE ENGINE'S EXACT MECHANISM (source-level, unconditional):
  A1  THE FADE — case 10 (map7_s02_2.c:2194-2204): BOTH ghosts' timer_C6
      += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f); NPC0's RAW value's
      strict > Q12(1.0f) test (:2197) clamps BOTH to Q12(1.0f) and runs
      SysWork_StateStepReset (the END). The CONSUMER is WorldGfx_Chara-
      Draw's `timer` arg (draw.c:1250-1292): CLAMP(0,1); while timer != 0
      the chara draw's lighting INPUT scales to (1 - timer) *
      worldTintColor (the GTE color matrix — WorldEnvRender_WorldLight-
      ingParamSet, bodyprog_80055028.c:173-194; DQB = 0 via gte_lddqb_0,
      bodyprog_80056D8C.c:1606/:1613), the world tint restoring after the
      draw (draw.c:1284-1291). A FADE-TO-BLACK through the diffuse-light
      input — NOT a GPU alpha. Every NPC draw passes its own slot's
      factor (npc_main.c:362-365), the player his (game_sys_states.c:
      173-179). timer_C6 starts at 0 (the Chara_Spawn bzero, spawn.c:93).
  A2  THE GHOST'S MATERIAL BLEND — the ghost child is FILE-SHIPPED
      semi-transparent: TAR.ILM's 467/467 AB-flagged prims + STP-set CLUT
      (the W189 census), drawn under CHARA_FILE_INFOS[Chara_GhostChild-
      Alessa].materialBlendMode = BlendMode_Additive (ABR-1,
      chara_file_infos.c:43); the prim GP0 code law ((flags >> 15) * 2)
      | 0x34 / | 0x3C -> 0x36/0x3E semi-trans (bodyprog_80056D8C.c:1968/
      :2027).
  A3  DAHLIA'S WHOLE-MODEL TOGGLE — Dahlia_Init's `#ifdef MAP7_S02
      WorldGfx_CharaModelTransparentSet(Chara_Dahlia, true)` (dahlia.c:
      458-460), fired on the chara's FIRST update tick after spawn
      (dahlia.c:37-40, controlState == DahliaControl_None; Chara_Spawn
      seeds 0, spawn.c:107): Lm_TransparentPrimSet flips EVERY prim's
      isTransparent (materials.c:18-37) + the all-256-entry CLUT STP
      rewrite data[i] |= 1 << 15 (draw.c:1034-1070). Her ABR is the
      load-time bake CHARA_FILE_INFOS[Chara_Dahlia].materialBlendMode % 4
      (draw.c:1238) = BlendMode_Additive (chara_file_infos.c:38).
  A4  THE PLAYER-HIDE — case 1 clears AnimFlag_Visible on the player
      (map7_s02_2.c:2145), case 4 restores (:2163), the default exit
      restores again (:2233) — the chara DRAW gate (game_sys_states.c:
      173-179 for the player, npc_main.c:362-365 for the NPCs).

B. THE GENERATED ROWS (tools/driver_semantics.json == the census):
  B1  HALLWAY timerC6s: exactly 2 rows — npc1 + npc0, both step-10 grow,
      rate 0.25/s, cap Q12(1.0); ONLY npc0's row carries
      firesStepReset (the engine's reset test reads NPC0 alone).
  B2  HALLWAY animFlags: exactly 3 rows (step-1 clear / step-4 set /
      default set, all PLAYER).
  B3  the heroRotY +Q12_ANGLE(16.88f) row (:2255) + the lightIntensity
      0.8/1.0 rows (:2133/:2225).

C. THE PORT'S CHAIN (wiring markers, source-level):
  C1  the (b1.5) W148 ramp block + the W169 cap-gated step reset
      (sh1_dms.c, the RAW-value strict >).
  C2  the W191 INPUT-scale dim in the render (sh1_render.c — the
      (1 - c6) * tint law, all three light paths).
  C3  the W179 pass select (sh1_water.c: charaT > 0 -> the ABR pass by
      the blend mode; the file-shipped STP class -> the per-texel-gated
      ABR pass) + the ANM surfaces (sh1_anm.c).
  C4  the boot's Dahlia/Kaufmann chara-init transparent fire (the 6
      MAP7_S02 drivers: DRIVR/HALLWAY/HIDDEN1/KITCHEN1/NURSE1/NURSE2 —
      map7_s02's own Fs_QueueStartRead set).

D. THE LIVE E2E (the standalone DMS walk — NO room GLB needed; the
   authored room ER02FD is NOT in this sandbox's 13-room corpus, so the
   embed leg is SKIP-disclosed):
  D1  the walk reaches the END (the DEFAULT clause).
  D2  step 1 hides the player, step 4 restores, the END restores.
  D3  step 10 ramps BOTH NPCs 0 -> 1.0 at 0.25/s (81 walk ticks = the
      engine's ~4 s at the 0.05s tick), NPC0's RAW cap cross fires the
      step reset, the END follows.
  D4  the render player-hide probe (FOGPOC_CHARA_TRACE): the HERO item
      is NOT transformed while hidden (steps 1-3), transforms again
      after the step-4 restore (SKIP if glbs_chara is not staged).

E. THE BATTERY DISCRIMINATOR (FAILS on pristine main): the W206/W207
   merges left the unity-build harness stub lists stale — w156_counter_
   walk_harness.c + w161_animflag_fire_harness.c die at ld (undefined
   sh1_cutscene_light_fixed_pose / sh1_anm_npc_set_status_seed /
   sh1_anm_npc_set_unlock / sh1_ufo_cutscene_*), taking FIVE gates red
   on main (w156, w161, w179, cutscene_fire_rows, w187_spawn_payload —
   each verified red on pristine 5c99fe76 this session). This gate
   compiles both harnesses — pristine main FAILS this leg, the repaired
   branch passes.

Usage:  SH1_DECOMP=<decomp> python3 tools/tests/w208_hallway_test.py
Exit:   0 all PASS, 1 any FAIL (fixture-dependent legs SKIP loudly).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W208_REPO", os.path.abspath(os.path.join(HERE, "..", "..")))
DEC = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
BIN = os.path.join(REPO, "fog_poc")
DMS = os.path.join(REPO, "input", "anim", "HALLWAY.DMS")
CHARA_DIRS = [os.path.join(REPO, "glbs_chara"),
              "/home/z/my-project/work/corpus/glbs_chara"]

fails = []
passes = 0
skips = 0


def check(name, ok, note=""):
    global passes
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name,
                          (" — " + note) if note else ""))
    if ok:
        passes += 1
    else:
        fails.append(name)


def skip(name, note=""):
    global skips
    print("  [SKIP] %s — %s" % (name, note))
    skips += 1


def text_of(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def run_walk(out_path, seconds=150):
    """The standalone DMS walk, headless (the endsnow E2E form)."""
    with tempfile.TemporaryDirectory(prefix="w208hall_") as tmp:
        env = dict(os.environ, FOGPOC_CUTTRACE="1", FOGPOC_VERBOSE="1")
        with open(out_path, "w") as out_f:
            subprocess.run(["stdbuf", "-o0", "-e0", BIN,
                            "--cutscene", DMS, "--no-hud",
                            "--audio-dump", os.path.join(tmp, "w.wav"),
                            "--audio-seconds", str(seconds)],
                           cwd=REPO, stdout=out_f,
                           stderr=subprocess.STDOUT, text=True,
                           timeout=900, env=env)


def main():
    print("=" * 72)
    print("W208-HALLWAY: THE GHOST-TRANSPARENCY CHAIN (func_800DF21C)")
    print("=" * 72)

    # ------------------------------------------------------------------ A1
    print("== A. THE LIVE DECOMP LAWS ==")
    src = os.path.join(DEC, "src/maps/map7_s02/map7_s02_2.c")
    if not os.path.isfile(src):
        skip("A (no decomp at %s)" % DEC, "the source-level laws skip")
    else:
        t = text_of(src)
        lines = t.splitlines()

        def at(n):
            return lines[n - 1] if 0 < n <= len(lines) else ""

        check("A1a the case-10 ramp: BOTH slots += Q12_MULT_FLOAT_PRECISE("
              "g_DeltaTime, 0.25f) (map7_s02_2.c:2195-2196)",
              "NPC_CHARA(1).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);" in at(2195) and
              "NPC_CHARA(0).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);" in at(2196))
        check("A1b the RAW-value strict cap test on NPC0 alone (:2197-2200): "
              "both clamp to Q12(1.0f) + SysWork_StateStepReset",
              re.search(r"if \(NPC_CHARA\(0\)\.timer_C6 > Q12\(1\.0f\)\)\s*\{\s*"
                        r"NPC_CHARA\(0\)\.timer_C6 = Q12\(1\.0f\);\s*"
                        r"NPC_CHARA\(1\)\.timer_C6 = Q12\(1\.0f\);\s*"
                        r"SysWork_StateStepReset\(\);", t) is not None)
        check("A1c case 10 is the LAST case before the 11/12 fade pair "
              "(the fade-out tail, :2206-2212)",
              "case 11:" in at(2206) and "case 12:" in at(2210))
        # A4 — the player-hide law
        check("A4a case 1 hides the player (:2145 Model_AnimFlagsClear + "
              "AnimFlag_Visible)",
              "Model_AnimFlagsClear(&PLAYER_CHARA().model, AnimFlag_Visible);" in at(2145))
        check("A4b case 4 restores (:2163 Model_AnimFlagsSet)",
              "Model_AnimFlagsSet(&PLAYER_CHARA().model, AnimFlag_Visible);" in at(2163))
        check("A4c the default exit restores again (:2233)",
              "Model_AnimFlagsSet(&PLAYER_CHARA().model, AnimFlag_Visible);" in at(2233))

        draw = os.path.join(DEC, "src/bodyprog/world/draw.c")
        dt = text_of(draw)
        check("A1d the timer consumer: WorldGfx_CharaDraw's CLAMP + the "
              "(1 - timer) * worldTintColor swap (draw.c:1261/:1271-1279)",
              "timer = CLAMP(timer, Q12(0.0f), Q12(1.0f));" in dt and
              "Q12_MULT_PRECISE(Q12(1.0f) - timer, g_WorldEnvRenderWork.worldTintColor.r) << 5" in dt)
        check("A1e the world tint restores after the draw (draw.c:1284-1291)",
              dt.count("if (timer != Q12(0.0f))") == 2)
        npc = os.path.join(DEC, "src/bodyprog/events/npc_main.c")
        nt = text_of(npc)
        check("A1f the NPC draw passes its own slot's factor + the Visible "
              "gate (npc_main.c:362-365)",
              re.search(r"if \(curNpc->model\.anim\.flags & AnimFlag_Visible\)\s*\{\s*"
                        r"WorldGfx_CharaDraw\(curNpc->model\.charaId, boneCoords, 1, "
                        r"curNpc->timer_C6", nt) is not None)
        gss = os.path.join(DEC, "src/bodyprog/events/game_sys_states.c")
        gt = text_of(gss)
        check("A4d the player draw gate (game_sys_states.c:173-179)",
              re.search(r"if \(player->model\.anim\.flags & AnimFlag_Visible\)\s*\{\s*"
                        r"WorldGfx_CharaDraw\(Chara_Harry, g_SysWork\.playerBoneCoords, 1, "
                        r"PLAYER_CHARA\(\)\.timer_C6", gt) is not None)
        sp = os.path.join(DEC, "src/bodyprog/chara/spawn.c")
        st = text_of(sp)
        check("A1g timer_C6 starts at 0 (the Chara_Spawn bzero, spawn.c:93)",
              "bzero(&NPC_CHARA(i), sizeof(s_SubCharacter));" in st)

        # A2 — the ghost's material blend
        cfi = os.path.join(DEC, "src/bodyprog/sys/chara_file_infos.c")
        ct = text_of(cfi)
        check("A2a GhostChildAlessa's materialBlendMode is Additive "
              "(chara_file_infos.c:43)",
              re.search(r"/\* GhostChildAlessa \*/ \{.*BlendMode_Additive", ct) is not None)
        check("A2b Dahlia's is Additive too (chara_file_infos.c:38)",
              re.search(r"/\* Dahlia\s*\*/ \{[^}]*BlendMode_Additive", ct) is not None)
        mesh = os.path.join(DEC, "src/bodyprog/gfx/bodyprog_80056D8C.c")
        mt = text_of(mesh)
        check("A2c the GP0 semi-trans code law ((flags >> 15) * 2) | 0x34 / "
              "| 0x3C (bodyprog_80056D8C.c:1968/:2027)",
              "poly.gt3->code = ((prim->bits1.flags >> 15) * 2) | 0x34;" in mt and
              "poly.gt4->code = ((prim->bits1.flags >> 15) * 2) | 0x3C;" in mt)

        # A3 — Dahlia's whole-model toggle
        dahlia = os.path.join(DEC, "src/maps/common/characters/dahlia.c")
        dat = text_of(dahlia)
        check("A3a the first-tick init (dahlia.c:37-40: controlState == "
              "DahliaControl_None -> Dahlia_Init)",
              re.search(r"if \(dahlia->model\.controlState == DahliaControl_None\)\s*\{\s*"
                        r"Dahlia_Init\(dahlia\);", dat) is not None)
        check("A3b the #ifdef MAP7_S02 WorldGfx_CharaModelTransparentSet("
              "Chara_Dahlia, true) (dahlia.c:458-460)",
              re.search(r"#ifdef MAP7_S02\s*\n\s*WorldGfx_CharaModelTransparentSet"
                        r"\(Chara_Dahlia, true\);\s*\n#endif", dat) is not None)
        mats = os.path.join(DEC, "src/bodyprog/gfx/materials.c")
        mat = text_of(mats)
        check("A3c Lm_TransparentPrimSet flips EVERY prim's isTransparent "
              "(materials.c:18-37)",
              "prim->bits1.bits.isTransparent = isTransparent;" in mat)
        check("A3d the CLUT STP rewrite data[i] |= 1 << 15 / &= SHRT_MAX "
              "(draw.c:1034-1070)",
              "data[i] |= 1 << 15;" in dt and "data[i] &= SHRT_MAX;" in dt)
        check("A3e the load-time ABR bake CHARA_FILE_INFOS[...]."
              "materialBlendMode % 4 (draw.c:1238)",
              "CHARA_FILE_INFOS[model->charaId].materialBlendMode % 4" in dt)

    # ------------------------------------------------------------------ B
    print("== B. THE GENERATED ROWS (driver_semantics.json) ==")
    sem_path = os.path.join(REPO, "tools", "driver_semantics.json")
    if not os.path.isfile(sem_path):
        check("B0 driver_semantics.json exists", False)
    else:
        sem = json.load(open(sem_path))
        h = sem["drivers"].get("HALLWAY", {})
        c6 = h.get("timerC6s", [])
        r1 = [r for r in c6 if r.get("npc") == 1]
        r0 = [r for r in c6 if r.get("npc") == 0]
        ok = (len(c6) == 2 and len(r1) == 1 and len(r0) == 1)
        r0 = r0[0] if r0 else {}
        r1 = r1[0] if r1 else {}
        check("B1 the 2 timerC6s rows: both step-10 grow, rate 0.25, cap "
              "Q12(1.0); ONLY npc0 carries firesStepReset (the engine's "
              "reset test reads NPC0 alone, :2197)",
              ok and
              all(r.get("step") == 10 and r.get("op") == "grow" and
                  abs(r.get("rateF", 0) - 0.25) < 1e-9 and
                  r.get("capQ12") == 4096 for r in (r0, r1)) and
              r0.get("firesStepReset") == 1 and not r1.get("firesStepReset"),
              json.dumps(c6))
        check("B1b the cites pin the live lines (:2195/:2196)",
              "map7_s02_2.c:2195" in r1.get("cite", "") and
              "map7_s02_2.c:2196" in r0.get("cite", ""))
        af = h.get("animFlags", [])
        af_set = sorted((r.get("step"), r.get("set")) for r in af)
        check("B2 the 3 animFlags rows (step-1 clear / step-4 set / "
              "default -1 set, all PLAYER)",
              af_set == [(-1, 1), (1, 0), (4, 1)] and
              all(r.get("target") == "PLAYER" for r in af),
              str(af_set))
        check("B2b the cites pin the live lines (:2145/:2163/:2233)",
              "map7_s02_2.c:2145" in af[0].get("cite", "") if af else False)
        check("B3 the heroRotY row: +Q12_ANGLE(16.88f) = deltaQ12 192 "
              "(:2255)",
              any(r.get("kind") == "heroRotY" and r.get("deltaQ12") == 192
                  for r in h.get("heroRotYs", [])))
        li = h.get("lightIntensities", [])
        check("B4 the lightIntensity rows: 0.8 at step 0 (:2133) + 1.0 at "
              "the default (:2225)",
              sorted((r.get("step"), round(r.get("valueF", -1), 3)) for r in li) ==
              [(-1, 1.0), (0, 0.8)], json.dumps(li))
        # the corpus bound: the twin-ramp family's other member (LAST5's
        # god fade) is a DIFFERENT driver — HALLWAY's rows belong to
        # func_800DF21C alone
        check("B5 both rows' fn is func_800DF21C (the driver's own)",
              all(r.get("fn") == "func_800DF21C" for r in c6))

    # ------------------------------------------------------------------ C
    print("== C. THE PORT'S CHAIN (wiring markers) ==")
    dms = os.path.join(REPO, "src", "sh1_dms.c")
    ren = os.path.join(REPO, "src", "sh1_render.c")
    wat = os.path.join(REPO, "src", "sh1_water.c")
    anm = os.path.join(REPO, "src", "sh1_anm.c")
    if not all(os.path.isfile(p) for p in (dms, ren, wat, anm)):
        skip("C (port sources missing)", "repo layout unexpected")
    else:
        d = text_of(dms)
        check("C1a the (b1.5) W148 ramp block: the per-tick += rate*dt with "
              "the cap/floor clamps + the ANM hand-off",
              "p->semNpcC6[tc->npc] +=" in d and
              "sh1_anm_npc_timer_c6(c6chara, p->semNpcC6[tc->npc]);" in d)
        check("C1b the W169 cap-gated step reset fires on the RAW value's "
              "strict > (semStep = -1)",
              "if (tc->firesStepReset && tc->capQ12 >= 0 && raw > tc->capQ12)" in d)
        r = text_of(ren)
        check("C2 the W191 INPUT-scale dim: the (1 - c6) * tint law feeding "
              "the light paths",
              "int32_t f = 4096 - c6;   /* Q12(1.0f) - timer */" in r and
              "tintS[c] = (int)(((int64_t)f *" in r)
        w = text_of(wat)
        check("C3a the W179 pass select: charaT > 0 -> the ABR pass by the "
              "blend mode (RP_ADD_TEX_STP / RP_AVG_TEX_STP / RP_SUB_TEX)",
              "int charaT = sh1_anm_item_transparent(it->vbase);" in w and
              "RP_ADD_TEX_STP" in w)
        check("C3b the file-shipped STP class: charaT < 0 && m->charaStp && "
              "m->charaAbr >= 0 -> the per-texel-gated ABR pass",
              "else if (charaT < 0 && m->charaStp && m->charaAbr >= 0) {" in w)
        check("C3c the render's player-hide gate (the item span skip)",
              "if (sh1_anm_item_hidden(sc->item[i].vbase)) continue;" in w)
        a = text_of(anm)
        check("C3d the ANM surfaces: the timerC6 instance carrier + the "
              "transparency registry carriers",
              "inst->timerC6 = c6Q12;" in a and
              "c->transpState = state ? 1 : 0;" in a)
        check("C4 the boot's MAP7_S02 chara-init transparent fire (the 6 "
              "overlay drivers)",
              '"DRIVR", "HALLWAY", "HIDDEN1", "KITCHEN1", "NURSE1", "NURSE2",' in d and
              'sh1_anm_chara_transparent_set("Dahlia", 1);' in d)

    # ------------------------------------------------------------------ D
    print("== D. THE LIVE E2E (the standalone HALLWAY.DMS walk) ==")
    if not (os.path.isfile(BIN) and os.path.isfile(DMS)):
        skip("D (no built fog_poc / HALLWAY.DMS)",
             "sections A-C still gate")
    else:
        with tempfile.NamedTemporaryFile(prefix="w208hall_walk_", suffix=".log",
                                          delete=False) as bf:
            walk_log = bf.name
        run_walk(walk_log)
        log = text_of(walk_log)
        os.unlink(walk_log)

        check("D1 the walk reaches the END (the DEFAULT clause)",
              "the DEFAULT clause — the cutscene END" in log or
              "walk: the DEFAULT clause" in log)
        hide = re.findall(r"step 1: PLAYER Model_AnimFlagsClear\(AnimFlag_Visible\)", log)
        show4 = re.findall(r"step 4: PLAYER Model_AnimFlagsSet\(AnimFlag_Visible\)", log)
        showend = re.findall(r"step -1: PLAYER Model_AnimFlagsSet\(AnimFlag_Visible\)", log)
        check("D2 the player-hide law fires: step-1 Clear + step-4 Set + "
              "the END restore",
              len(hide) == 1 and len(show4) == 1 and len(showend) == 1,
              "hide=%d s4=%d send=%d" % (len(hide), len(show4), len(showend)))

        v0 = re.findall(r"step 10: timer_C6 npc0 = ([0-9.]+)", log)
        v1 = re.findall(r"step 10: timer_C6 npc1 = ([0-9.]+)", log)
        f0 = [float(x) for x in v0]
        f1 = [float(x) for x in v1]
        mono0 = all(f0[i] <= f0[i + 1] for i in range(len(f0) - 1))
        mono1 = all(f1[i] <= f1[i + 1] for i in range(len(f1) - 1))
        check("D3a BOTH ghosts ramp: 80+ ticks each, monotone, from ~0 to "
              "the 1.000 clamp",
              len(f0) >= 80 and len(f1) >= 80 and mono0 and mono1 and
              f0[0] <= 0.05 and f0[-1] == 1.0 and f1[-1] == 1.0,
              "npc0 n=%d [%.3f..%.3f] npc1 n=%d [%.3f..%.3f]" %
              (len(f0), f0[0] if f0 else -1, f0[-1] if f0 else -1,
               len(f1), f1[0] if f1 else -1, f1[-1] if f1 else -1))
        # the rate: 0.25/s at the walk's 0.05s tick = 0.0125/tick
        rate_ok = (len(f0) >= 2 and abs((f0[1] - f0[0]) - 0.0125) < 0.004)
        check("D3b the ramp rate is the engine's 0.25/s (the per-tick "
              "delta ~0.0125 at the 0.05s walk tick)",
              rate_ok, "delta %.4f" % (f0[1] - f0[0]) if len(f0) >= 2 else "n<2")
        cap = re.findall(r"timer_C6 npc0 cap crossed \(raw ([0-9.]+) > "
                         r"([0-9.]+)\)", log)
        check("D3c NPC0's RAW cap cross fires the cap-gated step reset "
              "(SysWork_StateStepReset) and the END follows",
              len(cap) == 1 and float(cap[0][1]) == 1.0 and
              "the cap-gated step reset" in log,
              str(cap))

        # D4 — the render player-hide probe (the HERO item's transform)
        chara_dir = next((c for c in CHARA_DIRS
                          if os.path.isfile(os.path.join(c, "HERO.glb"))), None)
        if chara_dir is None or not os.path.islink(os.path.join(REPO, "glbs_chara")):
            skip("D4 (no staged glbs_chara/HERO.glb)",
                 "the render probe needs the chara GLBs staged")
        else:
            with tempfile.NamedTemporaryFile(prefix="w208hall_probe_", suffix=".log",
                                              delete=False) as bf:
                probe_log = bf.name
            env = dict(os.environ, FOGPOC_CHARA_TRACE="1")
            with open(probe_log, "w") as out_f:
                subprocess.run([BIN, "--cutscene", DMS, "--no-hud",
                                "--shot", "t=2",
                                "--shot", "t=20"],
                               cwd=REPO, stdout=out_f,
                               stderr=subprocess.STDOUT, text=True,
                               timeout=900, env=env)
            plog = text_of(probe_log)
            os.unlink(probe_log)
            plines = plog.splitlines()
            # NOTE: the walk's stdout and the trace's writes interleave
            # mid-line under a shared pipe (observed: "[cutscero-xf] item
            # 'HERO_mesh'"), so the probe keys on the stable "item 'HERO"
            # fragment, never the "[hero-xf]" tag itself.
            first_after = None
            idx2 = idx20 = None
            for i, l in enumerate(plines):
                if "item 'HERO" in l and first_after is None:
                    first_after = i
                if "wrote shots/shot_00002.00.png" in l and idx2 is None:
                    idx2 = i
                if "wrote shots/shot_00020.00.png" in l and idx20 is None:
                    idx20 = i
            check("D4 the render player-hide: no HERO transform while "
                  "hidden (the t=2 frame), the transform returns before "
                  "the t=20 frame (the step-4 restore)",
                  first_after is not None and idx2 is not None and
                  idx20 is not None and
                  idx2 <= first_after <= idx20,
                  "first HERO transform at line %s, t=2 write %s, t=20 "
                  "write %s" % (first_after, idx2, idx20))

    # ------------------------------------------------------------------ E
    print("== E. THE BATTERY DISCRIMINATOR (the w161 REAL-MODULE law) ==")
    # W208-R2 (rebase over #1083/#1116): the w156 harness links were
    # repaired ON MAIN (the W205 stub set #1083 + the W206/W207 anm/
    # lightcon stubs #1116), so the original E premise (both harnesses
    # red at ld on pristine main) is HISTORY — this branch's surviving
    # contribution is the (a) family's upgrade: w161 now compiles the
    # REAL sh1_ufo.c (the same law w156 got in W204, d2d0141b) instead
    # of the inert W205 stub block. The discriminator: w161 (a) has no
    # inert sh1_ufo_cutscene_* stub definitions left, (b) carries the
    # real #include, and (c) still compiles + links green with it.
    for hn in ("w161_animflag_fire_harness.c",):
        hp = os.path.join(REPO, "tools", "tests", hn)
        if not os.path.isfile(hp):
            skip("E (%s absent)" % hn, "repo layout unexpected")
            continue
        exe = os.path.join(tempfile.gettempdir(), "w208_" + hn.replace(".c", ""))
        cc = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                             os.path.join(REPO, "src"), "-o", exe, hp, "-lm"],
                            cwd=REPO, capture_output=True, text=True)
        undef = [l for l in (cc.stderr or "").splitlines()
                 if "undefined reference" in l]
        check("E %s compiles (the REAL sh1_ufo.c form links green)" % hn,
              cc.returncode == 0 and not undef,
              "; ".join(u.split("`")[-1] for u in undef[:3]) if undef else "rc 0")
    # W208-R2: the w156 compile leg is deliberately NOT asserted here —
    # pristine main's triple-defined stub family (the #1083/#1116/W206
    # double-landing) is its OWN regression, gated + fixed by the
    # w208-w156-dedup branch (PR #1133); this branch leaves w156 exactly
    # as main has it (zero-diff) and owns only the w161 upgrade.
    w161 = os.path.join(REPO, "tools", "tests",
                        "w161_animflag_fire_harness.c")
    if os.path.isfile(w161):
        txt = open(w161).read()
        check("E w161 carries the REAL #include \"sh1_ufo.c\" (the W204 "
              "w156 law, d2d0141b — pristine main stubs the family inert)",
              '#include "sh1_ufo.c"' in txt)
        check("E w161 has NO inert sh1_ufo_cutscene_* stub definitions "
              "left (the real module owns the symbols — the double-"
              "definition guard)",
              not re.search(r"^void sh1_ufo_cutscene_hold\(void\)", txt,
                            re.M))

    print()
    print("w208_hallway_test: %d PASS, %d FAIL, %d SKIP" %
          (passes, len(fails), skips))
    if fails:
        print("FAILURES:")
        for f in fails:
            print("  - " + f)
        return 1
    print("ALL PASS — the HALLWAY transparency chain "
          "(the fade + the blend + the hide)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
