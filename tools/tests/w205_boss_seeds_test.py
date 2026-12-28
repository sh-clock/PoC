#!/usr/bin/env python3
"""W205 — THE FINALE-BOSS SPAWN-SEED FAMILY GATE (the W201-ENEMY audit's
PR-1; user bug #3: "missing enemies that should spawn within cutscenes" —
the bosses rendered at status 0, the still/frozen default, playing nothing).

THE DEFECT (pre-W205 main): the func_800E9444 zeroed-slot spawn class
(map7_s03_3.c:8078-8085) hands the anim seed to the chara's OWN controller:
the slot's first Game_NpcUpdate tick dispatches charaUpdateFuncs[charaId]
(npc_main.c:356) and the controller's Init writes the anim. The port's
ANM_SPAWN_SEEDS table carried only the Chara_Spawn-class controllers
(Stalker-family/Bloodsucker/Parasite/MonsterCybil/Cat/PuppetNurse-family —
the W187/W206 rows): the finale trio (Incubus/MonsterIncubator/
LittleIncubus) had NO rows, so LAST3's step-52 Incubus and step-48
LittleIncubus spawned their instances into a frozen status-0 pose — "the
finale trio renders at status 0" (the W201-ENEMY audit's port-coverage
verdict: 9 MISSING families, this is the first).

THE LAW (verified live, this session, at decomp rev ae9ba34f3):
  - Incubus: Incubus_Init's Chara_AnimSet(ANIM_STATUS(IncubusAnim_3, false),
    338) — incubus.c:115, gated by the controlState None || Init() form
    (:1038-1039), the seed UNCONDITIONAL in the armed stateStep (:103-113),
    the alpha = Q12(0.0f) reset BEFORE it (:70).
  - MonsterIncubator: MonsterIncubator_Init's Chara_AnimSet(ANIM_STATUS(
    MonsterIncubatorAnim_2, false), 115) — monster_incubator.c:468, the
    Update's controlState == 0 gate (:977-980), the alpha reset (:436).
  - LittleIncubus: LittleIncubus_Update's controlState == None block —
    Chara_AnimSet(ANIM_STATUS(LitteIncubusAnim_1, true), 0) + alpha = 0 +
    D_800EDA00 = 0 — little_incubus.c:13-17.
  - The twins that write NO anim at None (the honest no-rows): Incubator
    (incubator.c:66-69 break; Init = Chara_CollisionReset, :104-107) and
    BloodyIncubator (bloody_incubator.c:127-130, the same bare reset).
  - THE TWIN SWAP: the chain's case-8 else branch (the no-vial god path)
    spawns Chara_Incubator at :5453 AND swaps its controller in the same
    case body (func_800E9498 at :5454 — charaUpdateFuncs[Chara_Incubator]
    = MonsterIncubator_Update, :8092-8095): the god's seed is the
    MonsterIncubator row's while the write target stays the spawn row's
    "Incubator" alias-row instances. The vial path (:5415-5416) arms the
    INCUBUS with DD9B0 — the same seed either way (stateStep-agnostic).

Gate sections:
  A. the decomp law, read LIVE from SH1_DECOMP — the three Inits' seed
     lines + gates, the enum values, the ANIM_STATUS macro, the twin-swap
     sites, the no-anim twins.
  B. the port law — the three rows (exact packed status/kf/alpha), the
     alphaReset field, the sh1_anm_chara_spawn_seed split (write target vs
     controller), the two fire sites' wiring, the harness stubs.
  C. the compiled rows — LAST3's walk spawn rows (steps 48/52), the chain's
     case-8 rows, the generator idempotence.
  D. the E2E runtime (SKIPs without the staged GLBs — the sandbox carries
     none): LAST3's Incubus at st=7 kf=338, LittleIncubus at st=3 kf=0.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/decomp")

fails = []


def check(cond, msg):
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    if not cond:
        fails.append(msg)


def read(path):
    with open(path, errors="ignore") as f:
        return f.read()


def main():
    print("A. the decomp law (SH1_DECOMP=%s)" % DECOMP)
    inc = os.path.join(DECOMP, "src/maps/common/characters/incubus.c")
    mi = os.path.join(DECOMP, "src/maps/common/characters/monster_incubator.c")
    litl = os.path.join(DECOMP, "src/maps/common/characters/little_incubus.c")
    tw = os.path.join(DECOMP, "src/maps/common/characters/incubator.c")
    bar = os.path.join(DECOMP, "src/maps/common/characters/bloody_incubator.c")
    if not all(os.path.exists(p) for p in (inc, mi, litl, tw, bar)):
        print("  SKIP (no decomp at %s)" % DECOMP)
    else:
        s = read(inc)
        check("Chara_AnimSet(incubus, ANIM_STATUS(IncubusAnim_3, false), 338);"
              in s, "the Incubus seed (incubus.c:115)")
        check("incubus->model.anim.alpha = Q12(0.0f);" in s,
              "the Incubus Init's alpha reset (incubus.c:70)")
        check("(incubus->model.controlState != IncubusControl_None ||\n"
              "         Incubus_Init(incubus, boneCoords))" in s,
              "the first-tick Init gate (incubus.c:1038-1039)")
        m = read(mi)
        check("Chara_AnimSet(chara, ANIM_STATUS(MonsterIncubatorAnim_2, false),"
              " 115);" in m, "the MonsterIncubator seed (monster_incubator.c:468)")
        check("chara->model.anim.alpha = Q12(0.0f);" in m,
              "the MonsterIncubator Init's alpha reset (monster_incubator.c:436)")
        check("if (chara->model.controlState == 0)\n    {\n"
              "        MonsterIncubator_Init(chara, boneCoords);\n    }" in m,
              "the first-tick Init gate (monster_incubator.c:977-980)")
        l = read(litl)
        check("Chara_AnimSet(incubus, ANIM_STATUS(LitteIncubusAnim_1, true), 0);"
              in l, "the LittleIncubus seed (little_incubus.c:16)")
        check("incubus->model.anim.alpha   = Q12(0.0f);" in l,
              "the LittleIncubus alpha reset (little_incubus.c:13)")
        check("D_800EDA00 = 0;" in l,
              "the scale-pulse accumulator reset (little_incubus.c:17)")
        # the enum values -> the packed statuses
        h = read(os.path.join(DECOMP, "include/maps/common/characters/incubus.h"))
        check("IncubusAnim_3     = 3" in h,
              "IncubusAnim_3 = 3 (incubus.h:29) -> status (3<<1)|0 = 7")
        mh = read(os.path.join(DECOMP,
                               "include/maps/common/characters/monster_incubator.h"))
        check("MonsterIncubatorAnim_2     = 2" in mh,
              "MonsterIncubatorAnim_2 = 2 (monster_incubator.h:9) -> status 5")
        lh = read(os.path.join(DECOMP,
                               "include/maps/common/characters/little_incubus.h"))
        check("LitteIncubusAnim_1     = 1" in lh,
              "LitteIncubusAnim_1 = 1 (little_incubus.h:15) -> status (1<<1)|1 = 3")
        ah = read(os.path.join(DECOMP, "include/bodyprog/chara/anim.h"))
        check("#define ANIM_STATUS(animIdx, isActive) \\\n"
              "    (((animIdx) << 1) | ((isActive) ? 1 : 0))" in ah,
              "the packed status law (anim.h:50-51)")
        # the twin swap + the chain's case-8 bodies
        d = read(os.path.join(DECOMP, "src/maps/map7_s03/map7_s03_3.c"))
        check("func_800E9444(Chara_Incubator, &NPC_CHARA(4));\n"
              "                func_800E9498();" in d,
              "the god-birth spawn + swap pair in the case-8 else branch "
              "(map7_s03_3.c:5453-5454)")
        check("func_800E9444(Chara_Incubus, &NPC_CHARA(2));\n"
              "                func_800DD9B0(&NPC_CHARA(2));" in d,
              "the vial-path Incubus spawn + DD9B0 arm (:5415-5416)")
        check("g_MapOverlayHdr.charaUpdateFuncs[Chara_Incubator] = "
              "MonsterIncubator_Update;" in d,
              "func_800E9498's swap write (map7_s03_3.c:8094)")
        check(d.count("func_800E9498();") == 2,
              "the swap fires only twice (:5454/:5504 — both the no-vial "
              "case-8/default bodies; the walk rows never swap)")
        check("void func_800E9444(e_CharaId charaId, s_SubCharacter* chara)" in d
              and "bzero(chara, sizeof(s_SubCharacter));" in d,
              "func_800E9444's zeroed-slot form (map7_s03_3.c:8078-8085)")
        # the no-anim twins (the honest no-rows)
        t = read(tw)
        check("case IncubatorControl_None:\n            break;" in t,
              "the Incubator twin's None case writes no anim (incubator.c:66-69)")
        check("void Incubator_Init(s_SubCharacter* incubator) // 0x800D3F38\n"
              "{\n    Chara_CollisionReset(incubator);\n}" in t,
              "the Incubator Init is a bare collision reset (incubator.c:104-107)")
        b = read(bar)
        check("void BloodyIncubator_Init(s_SubCharacter* bloodyIncubator) // 0x800D3BA4\n"
              "{\n    Chara_CollisionReset(bloodyIncubator);\n}" in b,
              "the BloodyIncubator Init is a bare collision reset "
              "(bloody_incubator.c:127-130) — no row")
        # the stateStep-consumption law (the -1 rows' justification)
        check("activeStateStep = incubus->model.stateStep;\n    if "
              "(activeStateStep != IncubusControl_None)" in s,
              "the Init consumes the armed stateStep into controlState only "
              "(incubus.c:103-107 — the seed at :115 stays unconditional)")

    print("\nB. the port law (the rows + the split + the two fire sites)")
    anm = read(os.path.join(ROOT, "src/sh1_anm.c"))
    check('{ "Incubus",        -1, ANIM_STATUS(3,  false), 338, 1 }' in anm,
          "the Incubus row (status (3<<1)|0 = 7, kf 338, alphaReset)")
    check('{ "MonsterIncubator", -1, ANIM_STATUS(2,  false), 115, 1 }' in anm,
          "the MonsterIncubator row (status (2<<1)|0 = 5, kf 115, alphaReset)")
    check('{ "LittleIncubus",  -1, ANIM_STATUS(1,  true), 0,   1 }' in anm,
          "the LittleIncubus row (status (1<<1)|1 = 3, kf 0, alphaReset)")
    check('int kfStart; int alphaReset; } ANM_SPAWN_SEEDS[]' in anm,
          "the table's alphaReset field")
    tabtxt = anm.split("ANM_SPAWN_SEEDS[]")[1].split("};")[0]
    check('"Incubator"' not in tabtxt,
          "NO 'Incubator' row (the embryo twin writes no anim at None — "
          "incubator.c:66-69)")
    check("void sh1_anm_chara_spawn_seed(const char *charaName," in anm and
          "const char *ctl = (!controllerName || !controllerName[0]) ? cn :" in anm,
          "the controller-seed helper (the write target vs the lookup key)")
    check("inst->lower.anim.alpha = 0;\n            inst->upper.anim.alpha = 0;"
          in anm, "the alphaReset write (the Init's own alpha=0 line)")
    check("sh1_anm_chara_spawn_seed(cn, cn, stateStep);" in anm,
          "spawn_place delegates its seed half (the chara's own controller)")
    hdr = read(os.path.join(ROOT, "src/sh1_anm.h"))
    check("void sh1_anm_chara_spawn_seed(const char *charaName,\n"
          "                              const char *controllerName, "
          "int stateStep);" in hdr, "the sh1_anm.h prototype")
    dms = read(os.path.join(ROOT, "src/sh1_dms.c"))
    check("sh1_anm_chara_spawn_seed(chara, chara, 0);" in dms,
          "the walk/embed 9444 fire carries the seed (sem_spawn2_fire case 1)")
    check('if (strcmp(spawnChara, "Incubator") == 0)\n'
          '                seedCtl = "MonsterIncubator";' in dms and
          "sh1_anm_chara_spawn_seed(spawnChara, seedCtl, 0);" in dms,
          "the chain fire's twin resolution (the :5453 spawn + :5454 swap "
          "pair — MonsterIncubator_Init's seed on the Incubator row's "
          "instances)")
    # the harness stubs (the no-sh1_anm.c link law) — every harness that
    # compiles the real sh1_dms.c must stub or include the new symbol
    import glob
    for h in sorted(glob.glob(os.path.join(ROOT, "tools/tests/*harness.c"))):
        src = read(h)
        if '#include "sh1_dms.c"' not in src:
            continue
        has = ("sh1_anm_chara_spawn_seed" in src or
               '#include "sh1_anm.c"' in src)
        check(has, "%s carries the new symbol (stub or the real "
                   "sh1_anm.c include)" % os.path.basename(h))

    print("\nC. the compiled rows (the generator's own output)")
    tab = read(os.path.join(ROOT, "src/sh1_dms_dr_tab.h"))
    check('{ 48, 0, 1, 0, 0, NULL, "Chara_LittleIncubus" }' in tab,
          "LAST3's step-48 LittleIncubus slotSpawn row (NPC0, map7_s03_3.c:6443)")
    check('{ 52, 0, 1, 2, 0, NULL, "Chara_Incubus" }' in tab,
          "LAST3's step-52 Incubus slotSpawn row (NPC2, map7_s03_3.c:6498)")
    check('{ 21, 1, 1, 4, 0, NULL, "Chara_Incubator" }' in tab,
          "LAST12's step-21 Incubator slotSpawn row (NPC4, map7_s03_3.c:6007 "
          "— the embryo; the no-row honest print)")
    check('{ 5, 8, 4, "Chara_Incubator", "src/maps/map7_s03/'
          'map7_s03_3.c:5453' in tab,
          "the chain's case-8 god-birth row (the :5453 spawn)")
    check('{ 5, 8, 2, "Chara_Incubus", "src/maps/map7_s03/'
          'map7_s03_3.c:5415' in tab,
          "the chain's case-8 vial row (the :5415 spawn)")
    # the JSON semantics agree (the embed's source)
    import json
    sem = json.load(open(os.path.join(ROOT, "tools/driver_semantics.json")))
    l3 = [r for r in sem["drivers"]["LAST3"]["spawns2"]
          if r.get("kind") == "slotSpawn"]
    check(any(r.get("charaId") == "Chara_Incubus" and r.get("step") == 52
              for r in l3) and
          any(r.get("charaId") == "Chara_LittleIncubus" and r.get("step") == 48
              for r in l3),
          "the JSON semantics carry both LAST3 spawn rows")
    # the generator idempotence (my change touches no generated table)
    import hashlib
    tab_path = os.path.join(ROOT, "src/sh1_dms_dr_tab.h")
    before = hashlib.sha256(open(tab_path, "rb").read()).hexdigest()
    gen = subprocess.run([sys.executable, "tools/gen_cutscene_drivers.py"],
                         cwd=ROOT, capture_output=True, text=True)
    after = hashlib.sha256(open(tab_path, "rb").read()).hexdigest()
    check(gen.returncode == 0 and before == after,
          "gen_cutscene_drivers.py regenerates byte-identically (idempotent)")

    print("\nD. the E2E runtime (the real LAST3 walk)")
    binp = os.path.join(ROOT, "fog_poc")
    glb_dir = os.path.join(ROOT, "glbs_all")
    staged = (os.path.exists(binp) and os.path.isdir(glb_dir) and
              any("ER0" in f for f in os.listdir(glb_dir))) if os.path.isdir(
              glb_dir) else False
    dmsf = os.path.join(ROOT, "input/anim/LAST3.DMS")
    if not (staged and os.path.exists(dmsf)):
        print("  SKIP (no staged room GLBs in glbs_all/ — the CDN sample "
              "carries the raw ILM/TIM/PLM set, not the processed GLBs; "
              "sections A-C still gate; LAST3.DMS present: %s)" %
              os.path.exists(dmsf))
    else:
        env = dict(os.environ)
        env["FOGPOC_ANM_TRACE"] = "1"
        import glob as g
        room = None
        for cand in g.glob(os.path.join(glb_dir, "*.glb")):
            room = cand
            break
        r = subprocess.run([binp, "--glb", room, "--cutscene", dmsf,
                            "--benchmark", "900", "--fps", "30"],
                           cwd=ROOT, capture_output=True, text=True, env=env)
        out = r.stdout + r.stderr
        st7 = [l for l in out.splitlines() if "NPC Incubus st=7" in l]
        check(bool(st7) and "kf= 338" in st7[0],
              "the Incubus plays the seed anim (status 7 = "
              "ANIM_STATUS(IncubusAnim_3, false) at kf 338, incubus.c:115)")
        st3 = [l for l in out.splitlines() if "NPC LittleIncubus st=3" in l]
        check(bool(st3) and "kf=   0" in st3[0],
              "the LittleIncubus plays the seed anim (status 3 = "
              "ANIM_STATUS(LitteIncubusAnim_1, true) at kf 0, "
              "little_incubus.c:16)")

    print()
    if fails:
        print("W205 GATE: %d FAILURE(S)" % len(fails))
        for f in fails:
            print("  - " + f)
        sys.exit(1)
    print("W205 GATE: ALL PASS")


if __name__ == "__main__":
    main()
