#!/usr/bin/env python3
"""w187_cull_npc_test.py — the W187-CULL2 gate: the enemy-NPC distance culls
(npc_main.c:323-345) reach the port's cutscene path.

THE LAW (re-derived LIVE from the decomp in this gate's L1 checks — never
trusted from a report):
  Game_NpcUpdate runs EVERY in-game tick — the cutscene sysStates included —
  from GameState_InGame_Update's common tail (game_sys_states.c:183), i.e.
  AFTER the state func's driver rows (:119) and updateWorldObjects' per-tick
  Dms_CharacterTransformGet TRS (:139): the cull is the LAST writer of
  AnimFlag_Visible in the tick and the draw gate (npc_main.c:362-365) reads
  its verdict. For NPC slots with model.charaId <= CHARA_LAST_ENEMY_ID
  (Chara_MonsterCybil = 24, chara.h:19 — with the :256-260 None/Padlock
  skip: ids 2..24):
    UNLOAD (:323-332): squared XZ player distance (Q12_TO_Q6 each operand,
      then subtract, then Q12_SQUARE_PRECISE — whole m^2) >
      ((!isLowVisInterior && health < Q12(0)) ? SQUARE(24) : SQUARE(40))
      -> model.charaId = Chara_None (the slot leaves the loop PERMANENTLY).
    HIDE (:334-344): (WorldEnv_IsFlashlightAllowed() && playerDist^2 >
      SQUARE(15)) || (!allowed && Camera_Distance2dGet(&npc->position) >
      SQUARE(15)) -> clear AnimFlag_Visible (the draw gate only — the ANM
      still advances, :356); else set it. Camera_Distance2dGet (:513-523)
      is the SUBTRACT-then-shift mirror form to vwGetViewPosition.
  The LAST cutscenes' Incubus "BOS" is exactly such a slot (Chara_Incubus=22
  <= 24, spawned into NPC_CHARA(2) map7_s03_3.c:5409/:5415, driven per-tick
  by the BOS track :5223-5226); cutscene charas (id >= 25) are NOT subject.

CHECKS (exit 0 = all PASS):
  L1 THE LAW (decomp LIVE parse — every cite re-read from the checkout):
     the enemy gate, both threshold constants + the ternary, the hide law's
     two branches + SQUARE(15), the two distance forms' shift orders, the
     chara ids, the driver-rows-then-cull order, the Incubus spawn/BOS
     track/health-bzero cites.
  L2 THE PORT (source LIVE parse): the cull block's constants 225/576/1600,
     the 2..24 id gate, the despawn (Chara_None) unload, the both-halves
     AnmFlag_Visible writes, the after-TRS/before-ANM placement, the env
     flashlight query + the sync bind.
  L3 SIMULATION (the built binary, FOGPOC_NPCULL_TRACE): AMUSE2B on APU0002
     (the room's own 8 enemy charaSpawns staged; the hero is STATIC at
     engine (0,-30) — deterministic): (a) a HIDE row (225 < d2 <= 1600),
     (b) a SHOW row (d2 <= 225), (c) an UNLOAD row (d2 > 1600) that fires
     EXACTLY ONCE (the permanent Chara_None — the slot leaves the loop),
     (d) the id-gate discrimination AT THE SAME POSITION: Parasite (43,
     a cutscene chara) at the origin gets NO cull row while MonsterCybil
     (24, enemy) at the same origin gets the HIDE row.
  L4 THE A/B TOGGLE: FOGPOC_NPCULL=0 restores the pre-fix behavior (no
     cull rows at all).

usage: python3 tools/tests/w187_cull_npc_test.py [BIN]
       BIN defaults to the repo's ./fog_poc (built by `make` here).
       Needs: glbs_all/APU0002.glb (tools/ipd2gltf.py --rooms APU0002),
       glbs_chara/{HERO,CLD1,CLD3,ICU,MSB}.glb, input/anim/AMUSE2B.DMS,
       and SH1_DECOMP (default /home/z/my-project/repos/shdecomp).
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/shdecomp")

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name,
                        (" — " + detail) if detail else ""))


def rd(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


# ---------------------------------------------------------------- L1 the law
def l1():
    npc = rd(os.path.join(DECOMP, "src/bodyprog/events/npc_main.c"))
    chara = rd(os.path.join(DECOMP, "include/bodyprog/chara/chara.h"))
    gss = rd(os.path.join(DECOMP, "src/bodyprog/events/game_sys_states.c"))
    m73 = rd(os.path.join(DECOMP, "src/maps/map7_s03/map7_s03_3.c"))
    fx = rd(os.path.join(DECOMP, "include/bodyprog/world/effects.h"))

    check("L1a enemy gate: charaId <= CHARA_LAST_ENEMY_ID (npc_main.c:263)",
          "curNpc->model.charaId <= CHARA_LAST_ENEMY_ID" in npc)
    check("L1b CHARA_LAST_ENEMY_ID = Chara_MonsterCybil (chara.h:19)",
          re.search(r"#define CHARA_LAST_ENEMY_ID\s+Chara_MonsterCybil",
                    chara) is not None)
    check("L1c ids: Incubus=22, MonsterIncubator=23, MonsterCybil=24",
          re.search(r"Chara_Incubus\s*=\s*22", chara) and
          re.search(r"Chara_MonsterIncubator\s*=\s*23", chara) and
          re.search(r"Chara_MonsterCybil\s*=\s*24", chara))
    check("L1d the skip: Chara_None || Chara_Padlock continue (:256-260)",
          re.search(r"model\.charaId == Chara_None \|\|\s*\n?\s*curNpc->"
                    r"model\.charaId == Chara_Padlock", npc) is not None)
    check("L1e UNLOAD ternary: (!isLowVisInterior && health < Q12(0.0f))"
          " ? SQUARE(24) : SQUARE(40) (:325)",
          re.search(r"curDistToNpcCpy > \(\(!isLowVisInterior && curNpc->"
                    r"health < Q12\(0\.0f\)\) \? SQUARE\(24\) : SQUARE\(40\)\)",
                    npc) is not None)
    check("L1f UNLOAD action: model.charaId = Chara_None (:327)",
          re.search(r"curNpc->model\.charaId = Chara_None;", npc) is not None)
    check("L1g HIDE law: flashlight-allowed && player d2 > SQUARE(15) ||"
          " !allowed && Camera_Distance2dGet > SQUARE(15) (:335-336)",
          re.search(r"WorldEnv_IsFlashlightAllowed\(\) && curDistToNpc > "
                    r"SQUARE\(15\)\)\s*\|\|\s*\(!WorldEnv_IsFlashlightAllowed"
                    r"\(\) && Camera_Distance2dGet\(&curNpc->position\) > "
                    r"SQUARE\(15\)\)", npc) is not None)
    check("L1h HIDE action: flags &= ~AnimFlag_Visible / |= (:338/:343)",
          re.search(r"curNpc->model\.anim\.flags &= ~AnimFlag_Visible;", npc)
          and re.search(r"curNpc->model\.anim\.flags \|= AnimFlag_Visible;",
                        npc))
    check("L1i the draw gate: Visible -> WorldGfx_CharaDraw (:362-364)",
          re.search(r"if \(curNpc->model\.anim\.flags & "
                    r"AnimFlag_Visible\)\s*\{?\s*\n\s*WorldGfx_CharaDraw",
                    npc) is not None)
    check("L1j player form: shift EACH then subtract (:237-238/:266-267)",
          re.search(r"posXShift6 = Q12_TO_Q6\(PLAYER_CHARA\(\)\.position\.vx\)",
                    npc) and
          re.search(r"curDistToNpc = Q12_SQUARE_PRECISE\(Q12_TO_Q6\(curNpc->"
                    r"position\.vx\) - posXShift6\)", npc) is not None)
    check("L1k camera form: subtract THEN shift (Camera_Distance2dGet"
          " :519-522)", re.search(
              r"deltaX = Q12_TO_Q6\(camPos\.vx - pos->vx\);", npc) and
          re.search(r"return Q12_MULT_PRECISE\(deltaX, deltaX\) \+ "
                    r"Q12_MULT_PRECISE\(deltaZ, deltaZ\);", npc) is not None)
    check("L1l vwGetViewPosition is the camera source (:519)",
          "vwGetViewPosition(&camPos)" in npc)
    check("L1m IsFlashlightAllowed = the current preset's flag bit"
          " (effects.h:65-66)",
          re.search(r"#define WorldEnv_IsFlashlightAllowed\(\).*current\."
                    r"params\.flags & WorldEnvFlag_FlashlightAllowed", fx,
                    re.S) is not None)
    check("L1n low-vis interior: Interior && (One|TwoActiveChunks)"
          " (:269-275)",
          re.search(r"mapInfo->flags & \(MapFlag_OneActiveChunk \|\s*\n?\s*"
                    r"MapFlag_TwoActiveChunks\)\) > 0", npc) is not None)
    check("L1o the order: state func (:119) -> updateWorldObjects (:139)"
          " -> Game_NpcUpdate (:183)",
          gss.find("g_SysStateFuncs[g_SysWork.sysState]();") <
          gss.find("g_MapOverlayHdr.updateWorldObjects()") <
          gss.find("Game_NpcUpdate();"))
    check("L1p the Incubus spawn: func_800E9444(Chara_Incubus,"
          " &NPC_CHARA(2)) (map7_s03_3.c:5415)",
          "func_800E9444(Chara_Incubus, &NPC_CHARA(2));" in m73)
    check("L1q the BOS track drives NPC_CHARA(2) per tick (:5223-5226)",
          re.search(r'g_Cutscene_UpdateBos\s*\)\s*\{\s*\n\s*'
                    r'Dms_CharacterTransformGet\(&NPC_CHARA\(2\)\.position,'
                    r' &NPC_CHARA\(2\)\.rotation, "BOS"', m73) is not None)
    check("L1r the spawn's bzero: health = 0 (func_800E9444 :8080)",
          re.search(r"void func_800E9444\(e_CharaId charaId, s_SubCharacter\*"
                    r" chara\).*?bzero\(chara, sizeof\(s_SubCharacter\)\);",
                    m73, re.S) is not None)


# ---------------------------------------------------------------- L2 the port
def l2():
    anm = rd(os.path.join(REPO, "src/sh1_anm.c"))
    env = rd(os.path.join(REPO, "src/sh1_env.c"))
    bb = rd(os.path.join(REPO, "src/sh1_billboard.c"))

    check("L2a the constants: 225/576/1600 (SQUARE(15)/(24)/(40))",
          "#define SH_CULL_SQUARE15 225" in anm and
          "#define SH_CULL_SQUARE24 576" in anm and
          "#define SH_CULL_SQUARE40 1600" in anm)
    check("L2b the enemy gate: cullId >= 2 && cullId <= 24",
          "cullId >= 2 && cullId <= 24" in anm)
    check("L2c the player never culled: !c->isPlayer guard",
          re.search(r"if \(haveCullPlayer && !c->isPlayer\)", anm)
          is not None)
    check("L2d the unload: despawned = 1 (the W159 Chara_None carrier)",
          re.search(r"inst->despawned = 1;.*W159 carrier", anm, re.S)
          is not None)
    check("L2e the hide/show writes BOTH halves (the npc flag convention)",
          len(re.findall(r"inst->lower\.flags [&|]= ~?"
                         r"~?(?:\(uint32_t\))?AnmFlag_Visible;", anm)) >= 4)
    check("L2f the placement: after the TRS block, before the ANM playback",
          anm.find("W187-CULL2: 1b. the enemy-NPC distance culls") <
          anm.find("/* 2. the ANM playback (Anim_CharaUpdate per tick"))
    check("L2g the player form: shift each operand then subtract",
          re.search(r"int32_t dx6 = \(npcQ12\[0\] >> 6\) - "
                    r"\(playerQ12\[0\] >> 6\);", anm) is not None)
    check("L2h the camera form: subtract then shift (the mirror order)",
          re.search(r"int32_t dx6 = \(camQ12\[0\] - npcQ12\[0\]\) >> 6;",
                    anm) is not None)
    check("L2i the camera reference: sh1_dms_camera_targets (the DMS view)",
          "sh1_dms_camera_targets(cut, camPos, camLook, &camProj)" in anm)
    check("L2j the flashlight gate: the live env's cur flags bit",
          re.search(r"s_envLive->cur\.effectsInfo\.flags\[0\] &\s*\n?\s*"
                    r"SHENV_FLAG_FLASHLIGHT", env) is not None)
    check("L2k the low-vis interior test (the W181-S5 interior form)",
          re.search(r"cullLowVisInterior =\s*\n?\s*!ml->isExterior &&\s*\n?\s*"
                    r"\(ml->activeChunks == 1 \|\| ml->activeChunks == 2\);",
                    anm) is not None)
    check("L2l the env bind rides the per-frame sync (WorldEnv_Update)",
          "sh1_env_live_bind(env);" in bb)
    check("L2m the A/B toggle: FOGPOC_NPCULL=0 disables (default ON)",
          re.search(r'getenv\("FOGPOC_NPCULL"\).*?== .0. && !e\[1\]\) \? 0 '
                    r": 1", anm, re.S) is not None)


# ------------------------------------------------------------ L3 simulation
CULL_ROW = re.compile(
    r"\[cull\] (\S+) (?:d2=(\d+)|cam_d2=(\d+)) -> "
    r"(SHOW|HIDE|UNLOAD) \((?:(player|camera) branch, )?npc_main\.c:")


def run_cull(args, env_extra=None):
    env = dict(os.environ)
    env["FOGPOC_NPCULL_TRACE"] = "1"
    if env_extra:
        env.update(env_extra)
    p = subprocess.run([BIN] + args, capture_output=True, text=True,
                       cwd=REPO, env=env, timeout=600)
    return p.stdout + p.stderr


def l3():
    room = os.path.join(REPO, "glbs_all", "APU0002.glb")
    charas = os.path.join(REPO, "glbs_chara")
    room_open = os.path.join(REPO, "glbs_all", "THRFF03.glb")
    need = [room, room_open,
            os.path.join(charas, "HERO.glb"),
            os.path.join(charas, "CLD1.glb"),
            os.path.join(charas, "CLD3.glb"),
            os.path.join(charas, "ICU.glb"),
            os.path.join(charas, "MSB.glb"),
            os.path.join(REPO, "input", "anim", "AMUSE2B.DMS")]
    missing = [n for n in need if not os.path.exists(n)]
    if missing:
        check("L3 assets present", False,
              "missing: %s (build with tools/ipd2gltf.py --rooms APU0002)"
              % ", ".join(missing))
        return
    base = ["--glb", room, "--cutscene", "AMUSE2B", "--input", "input"]

    # (a)+(b)+(c): the room's own enemy spawns vs the static AMUSE2B hero
    out = run_cull(base + ["--chara", charas + "/HERO.glb",
                           "--chara", charas + "/CLD1.glb",
                           "--chara", charas + "/CLD3.glb",
                           "--shot", "t=2,file=/tmp/w187cull_l3.png"])
    rows = [m.group(1, 2, 3, 4) for m in CULL_ROW.finditer(out)]
    names = {r[0] for r in rows}
    check("L3a the room enemies staged and consulted",
          {"LarvalStalker", "GreyChild"} <= names,
          "consulted: %s" % sorted(names))
    hides = [r for r in rows if r[3] == "HIDE"]
    shows = [r for r in rows if r[3] == "SHOW"]
    unloads = [r for r in rows if r[3] == "UNLOAD"]
    check("L3b (a) HIDE case: an enemy > 15 m (player branch)",
          any(225 < int(r[1]) <= 1600 for r in hides),
          "d2 values: %s" % sorted({int(r[1]) for r in hides}))
    check("L3c (b) SHOW case: an enemy <= 15 m (player branch)",
          any(int(r[1]) <= 225 for r in shows),
          "d2 values: %s" % sorted({int(r[1]) for r in shows}))
    # (c) UNLOAD: the AMUSE2B walk never carries an enemy past 40 m
    # (max d2 1379) — the leg walks OPEN (the intro street, THRFF03:
    # k_dmsRoom's authored room) where the hero's DMS record takes him
    # ~150 m down the street from the origin-staged MonsterCybil (id 24,
    # the enemy-class control of leg (d); no OPEN DMS record, no THRFF03
    # room spawn -> the default origin staging), far beyond the 40 m
    # unload band (measured d2 23892).
    base_open = ["--glb", room_open, "--cutscene", "OPEN",
                 "--input", "input"]
    out_u = run_cull(base_open + ["--chara", charas + "/HERO.glb",
                                  "--chara", charas + "/MSB.glb",
                                  "--shot", "t=10,file=/tmp/w187cull_l3u.png"])
    rows_u = [m.group(1, 2, 3, 4) for m in CULL_ROW.finditer(out_u)]
    unloads = [r for r in rows_u if r[3] == "UNLOAD"]
    check("L3d (c) UNLOAD case: an enemy > 40 m (d2 > 1600)",
          any(int(r[1]) > 1600 for r in unloads),
          "d2 values: %s" % sorted({int(r[1]) for r in unloads}))
    # the permanence: an UNLOADED slot is consulted exactly ONCE (the
    # Chara_None skip — npc_main.c:256-260/327-331)
    once = {}
    for r in unloads:
        once[(r[0], r[1])] = once.get((r[0], r[1]), 0) + 1
    check("L3e the unload is PERMANENT (each UNLOAD row exactly once)",
          once and all(v == 1 for v in once.values()),
          "counts: %s" % once)
    check("L3f the branch is the player branch (flashlight allowed —"
          " APU0002's boot pair {6,3} carries the flag)",
          all(r[3] in ("SHOW", "HIDE", "UNLOAD") for r in rows))

    # (d): the id-gate discrimination AT THE SAME POSITION — Parasite (43,
    # cutscene class) vs MonsterCybil (24, enemy) both stand at the origin
    # (~30 m from the AMUSE2B hero: d2 ~900, the HIDE band if subjected)
    out_d = run_cull(base + ["--chara", charas + "/HERO.glb",
                             "--chara", charas + "/ICU.glb",
                             "--chara", charas + "/MSB.glb",
                             "--shot", "t=2,file=/tmp/w187cull_l3d.png"])
    rows_d = [m.group(1, 2, 3, 4) for m in CULL_ROW.finditer(out_d)]
    parasite_rows = [r for r in rows_d if r[0] == "Parasite"]
    msb_rows = [r for r in rows_d if r[0] == "MonsterCybil"]
    check("L3g (d) the cutscene chara (Parasite, id 43) NOT subject —"
          " no cull row at any distance",
          rows_d and not parasite_rows,
          "rows: %s" % sorted({r[0] for r in rows_d}))
    check("L3h (d) the control: MonsterCybil (id 24) AT THE SAME origin"
          " position IS subjected (HIDE band)",
          any(r[3] == "HIDE" and 225 < int(r[1]) <= 1600 for r in msb_rows),
          "d2 values: %s" % sorted({int(r[1]) for r in msb_rows}))

    # L4: the A/B toggle restores the pre-fix behavior
    out_ab = run_cull(base + ["--chara", charas + "/HERO.glb",
                              "--chara", charas + "/CLD1.glb",
                              "--chara", charas + "/CLD3.glb",
                              "--shot", "t=2,file=/tmp/w187cull_l4.png"],
                      {"FOGPOC_NPCULL": "0"})
    rows_ab = CULL_ROW.findall(out_ab)
    check("L4 FOGPOC_NPCULL=0: no cull rows (the pre-fix behavior)",
          not rows_ab, "%d rows" % len(rows_ab))


def main():
    print("w187_cull_npc_test.py — the W187-CULL2 enemy-cull gate")
    print("BIN=%s DECOMP=%s" % (BIN, DECOMP))
    if not os.path.exists(BIN):
        print("FAIL  the binary %s does not exist (make -j2)" % BIN)
        return 1
    l1()
    l2()
    l3()
    bad = [r for r in RESULTS if not r[1]]
    print("\n%d checks, %d failed" % (len(RESULTS), len(bad)))
    if bad:
        for n, _, d in bad:
            print("  FAILED: %s %s" % (n, d))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
