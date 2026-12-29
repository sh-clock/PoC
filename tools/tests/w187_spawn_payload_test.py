#!/usr/bin/env python3
"""W187 — THE Chara_Spawn PAYLOAD LAW GATE (user bug #3: "missing enemies
that are supposed to spawn within cutscenes").

THE DEFECT (pre-W187 main): the port's driver-semantics walk extracted the
full Chara_Spawn argument list into tools/driver_semantics.json (x/z q19_12,
angle q3_12, spawnFlags, stateStep — the W135-era extractor) but the RUNTIME
row (Sh1DmsSemSpawn / the compiled Sh1SemCSpawn) carried ONLY
{step, fnGroup, chara, kind, rosterShared} — the payload was dropped at the
embed/compiled parse and the kind-0 fire staged a NAME only:
  - the spawn POSITION/ROTATION never reached the instance (spawn.c:107-113):
    KITCHEN1's Bloodsucker (map7_s02_2.c:1500, no DMS track — the driver
    never queries the ENEM entry) stood at the memset-zero origin, ~1.2 m
    off and facing 0 instead of Q12_ANGLE(-90.0f);
  - the VISIBILITY gate was absent: the engine's NPC slot is Chara_None
    until Chara_Spawn (Game_NpcUpdate skips it, npc_main.c:256-260) — the
    port's boot-staged instance rendered from frame 0 (AMUSE1's Parasite
    ~4.6 s early, OPEN's exit-only Cheryl the whole cutscene);
  - the stateStep seed (spawn.c:96) never fired: the enemy controllers'
    own first-tick law (Stalker-family/Bloodsucker stateStep 17, the
    Parasite/MonsterCybil/Cat init forms) is the ONLY anim write a
    cutscene enemy ever gets — the port's staged instance kept status 0
    (the POOL1 Mumbler's case-12 ModelAnim_StatusDecrement then walked
    0 -> -1, below the table).

THE FIX (W187): the payload rides the runtime rows (embed parse + the
compiled table + gen_cutscene_drivers.py), the kind-0 fire calls
sh1_anm_chara_spawn_place (TRS + the controller seed anim), and the walk's
top runs the spawn-pending pass (sh1_anm_chara_spawn_pending) so the staged
instance is despawned until its own row fires.

Gate sections:
  A. the decomp law, read LIVE from SH1_DECOMP — Chara_Spawn's writes, the
     three enemy drivers' spawn calls, the controllers' seed laws.
  B. the port law — the struct fields, the embed parse, the compiled-table
     parse, the fire call, the pending pass, the ANM_SPAWN_SEEDS table.
  C. the compiled table's VALUES — the three enemy rows byte-for-byte
     against the decomp literals (via the generator's own output).
  D. the E2E runtime (SKIPs without the ER00FE/ER0300 room GLBs): the
     Bloodsucker's first visible tick > 0, at the engine's spawn position,
     playing the seed anim (status 15 frozen at kf 81); the Mumbler's
     status 29 from kf 176.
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
    spawn_c = os.path.join(DECOMP, "src/bodyprog/chara/spawn.c")
    if not os.path.exists(spawn_c):
        print("  SKIP (no decomp at %s)" % DECOMP)
    else:
        src = read(spawn_c)
        check("NPC_CHARA(i).model.stateStep    = stateStep;" in src,
              "Chara_Spawn seeds model.stateStep (spawn.c:96)")
        check("NPC_CHARA(i).position.vx = posX;" in src and
              "NPC_CHARA(i).position.vz = posZ;" in src and
              "NPC_CHARA(i).rotation.vy = rotY;" in src,
              "Chara_Spawn writes position.vx/vz + rotation.vy "
              "(spawn.c:107-113)")
        check("chara->model.anim.flags |= AnimFlag_Visible;" in src,
              "Chara_Spawn sets AnimFlag_Visible (spawn.c:117-121)")
        npc_main = os.path.join(DECOMP, "src/bodyprog/events/npc_main.c")
        nm = read(npc_main)
        check("g_MapOverlayHdr.charaUpdateFuncs[curNpc->model.charaId]" in nm,
              "Game_NpcUpdate dispatches the chara's OWN controller "
              "(npc_main.c:356)")
        # the three enemy drivers' spawn calls, verbatim
        k = read(os.path.join(DECOMP, "src/maps/map7_s02/map7_s02_2.c"))
        check("Chara_Spawn(Chara_Bloodsucker, 64, Q12(21.5f), "
              "Q12(-60.8f), Q12_ANGLE(-90.0f), 17);" in k,
              "KITCHEN1's Bloodsucker spawn (map7_s02_2.c:1500)")
        p = read(os.path.join(DECOMP, "src/maps/map5_s02/map5_s02_2.c"))
        check("Chara_Spawn(Chara_Mumbler, 0, Q12(140.5f), Q12(23.0f), "
              "Q12_ANGLE(0.0f), 17);" in p,
              "POOL1's Mumbler spawn (map5_s02_2.c:580)")
        a = read(os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c"))
        check("Chara_Spawn(Chara_Parasite, 0, Q12(20.0f), Q12(100.0f), "
              "0, 3);" in a,
              "AMUSE1's Parasite spawn (map6_s04_2.c:2525)")
        # the controllers' seed laws, verbatim
        st = read(os.path.join(DECOMP,
                               "src/maps/common/characters/stalker.c"))
        check("Chara_AnimSet(stalker, ANIM_STATUS(StalkerAnim_14, true), "
              "176);" in st,
              "the Stalker stateStep-17 seed (stalker.c:135-138)")
        bs = read(os.path.join(DECOMP,
                               "src/maps/common/characters/bloodsucker.c"))
        check("Chara_AnimSet(chara, ANIM_STATUS(BloodsuckerAnim_7, true), "
              "81);" in bs,
              "the Bloodsucker stateStep-17 seed (bloodsucker.c:120-123)")
        pa = read(os.path.join(DECOMP,
                               "src/maps/common/characters/parasite.c"))
        check("Chara_AnimSet(parasite, ANIM_STATUS(ParasiteAnim_1, true), "
              "0);" in pa,
              "the Parasite init seed (parasite.c:9-14 — seed-independent)")

    print("\nB. the port law (the runtime rows carry + fire the payload)")
    dms = read(os.path.join(ROOT, "src/sh1_dms.c"))
    check("int32_t xQ12, zQ12, rotYQ312;" in dms and
          "int stateStep, spawnFlags, hasPos; } Sh1DmsSemSpawn;" in dms,
          "Sh1DmsSemSpawn carries x/z/rotY/stateStep/spawnFlags/hasPos")
    check('s->xQ12 = (int32_t)jnum(sv, "x", 0.0);' in dms and
          's->stateStep = jint(sv, "stateStep", 0);' in dms and
          "xj->type == JV_NUM" in dms,
          "the embed parse reads the payload (numeric-gated hasPos)")
    check("sh1_anm_chara_slot_spawn_at(chara, s->xQ12, s->zQ12," in dms and
          "sh1_anm_chara_spawn_place(chara, 0," in dms,
          "the kind-0 fire applies the W196 UNION payload: slot_spawn_at's "
          "position law (the W188 floor probe, hasPos-gated) + spawn_place's "
          "stateStep seed with its own position write disarmed (hasPos 0 — "
          "the engine writes each field exactly once; the W188 probe wins "
          "over the plane datum)")
    check("sh1_anm_chara_spawn_pending(p->semSpawns[i].chara);" in dms and
          "p->semSpawnPending = 1;" in dms,
          "the walk-top spawn-pending pass (armed at every sem_reset)")
    tab = read(os.path.join(ROOT, "src/sh1_dms_dr_tab.h"))
    check("int8_t rosterShared, hasPos;" in tab and
          "int32_t xQ12, zQ12, rotYQ312; int16_t stateStep;" in tab,
          "the compiled Sh1SemCSpawn carries the payload fields")
    anm = read(os.path.join(ROOT, "src/sh1_anm.c"))
    check('ANM_SPAWN_SEEDS[]' in anm and
          '{ "Mumbler",        17, ANIM_STATUS(14, true), 176, 0 }' in anm and
          '{ "Bloodsucker",    17, ANIM_STATUS(7,  true), 81,  0 }' in anm and
          '{ "Parasite",       -1, ANIM_STATUS(1,  true), 0,   0 }' in anm,
          "the ANM_SPAWN_SEEDS table (the controllers' first-tick laws)")
    hdr = read(os.path.join(ROOT, "src/sh1_anm.h"))
    check("void sh1_anm_chara_spawn_pending(const char *charaName);" in hdr
          and "void sh1_anm_chara_spawn_place(" in hdr,
          "the sh1_anm.h prototypes")
    # the harnesses that stub the anm module's API link again
    for h in ("w156_counter_walk_harness.c", "w161_animflag_fire_harness.c",
              "dms_dump_harness.c", "w181_cadence_walk_harness.c"):
        hh = read(os.path.join(ROOT, "tools/tests", h))
        check("sh1_anm_chara_spawn_pending" in hh,
              "the %s stubs the new API (the no-sh1_anm.c link law)" % h)

    print("\nC. the compiled rows' VALUES (the generator's own output)")
    import re
    rows = {}
    for m in re.finditer(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),"
                         r"\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),"
                         r"\s*(-?\d+),\s*(-?\d+),\s*\"(Chara_\w+)\"\s*\},",
                         tab):
        g = m.groups()
        rows.setdefault(g[10], []).append(
            tuple(int(x) for x in g[:10]))
    check((5, 0, 0, 0, 1, 88064, -249036, -1024, 17, 64) in
          rows.get("Chara_Bloodsucker", []),
          "KITCHEN1's compiled Bloodsucker row == the decomp literals "
          "(step 5, x Q12(21.5), z Q12(-60.8), rotY Q12_ANGLE(-90), "
          "stateStep 17, spawnFlags 64)")
    check((7, 0, 0, 0, 1, 575488, 94208, 0, 17, 0) in
          rows.get("Chara_Mumbler", []),
          "POOL1's compiled Mumbler row == the decomp literals (step 7, "
          "x Q12(140.5), z Q12(23.0), stateStep 17)")
    check((8, 0, 0, 0, 1, 81920, 409600, 0, 3, 0) in
          rows.get("Chara_Parasite", []),
          "AMUSE1's compiled Parasite row == the decomp literals (step 8, "
          "x Q12(20.0), z Q12(100.0), stateStep 3)")
    # the non-literal rows keep hasPos 0 (NURSE2's PLAYER_CHARA().position)
    check(all(r[4] == 0 for r in rows.get("Chara_BloodyLisa", [])) and
          rows.get("Chara_BloodyLisa", []),
          "NURSE2's non-literal BloodyLisa rows carry hasPos 0 (the TRS "
          "write is skipped — DMS-track-driven)")
    # the generator is idempotent with the new fields (re-running leaves
    # the emitted header byte-identical — never a match against HEAD,
    # which carries this fix's own diff)
    import hashlib
    tab_path = os.path.join(ROOT, "src/sh1_dms_dr_tab.h")
    before = hashlib.sha256(open(tab_path, "rb").read()).hexdigest()
    gen = subprocess.run([sys.executable, "tools/gen_cutscene_drivers.py"],
                         cwd=ROOT, capture_output=True, text=True)
    after = hashlib.sha256(open(tab_path, "rb").read()).hexdigest()
    check(gen.returncode == 0 and before == after,
          "gen_cutscene_drivers.py regenerates byte-identically "
          "(idempotent, no semantics drift)")

    print("\nD. the E2E runtime (the real walk on KITCHEN1/POOL1)")
    binp = os.path.join(ROOT, "fog_poc")
    glb = os.path.join(ROOT, "glbs_all", "ER00FE.glb")
    dmsf = os.path.join(ROOT, "input", "anim", "KITCHEN1.DMS")
    if not (os.path.exists(binp) and os.path.exists(glb) and
            os.path.exists(dmsf)):
        print("  SKIP (no built fog_poc / ER00FE.glb / KITCHEN1.DMS "
              "staged — sections A-C still gate)")
    else:
        vd = "/tmp/w187_kit_verts.csv"
        env = dict(os.environ)
        env["FOGPOC_ANM_TRACE"] = "1"
        r = subprocess.run([binp, "--glb", glb, "--cutscene", dmsf,
                            "--chara-vert-dump", vd,
                            "--benchmark", "60", "--fps", "30"],
                           cwd=ROOT, capture_output=True, text=True, env=env)
        verts = r.stdout + r.stderr
        lines = [l.split(",") for l in open(vd, errors="ignore")
                 if l and not l.startswith("#")]
        bs = [(int(l[0]), float(l[5]), float(l[7])) for l in lines
              if len(l) > 7 and l[1] == "Bloodsucker"]
        check(bool(bs), "the Bloodsucker draws (verts exist after its "
                        "case-5 spawn)")
        if bs:
            first = min(t for t, _, _ in bs)
            check(first > 0,
                  "the Bloodsucker's FIRST visible tick is %d (> 0 — the "
                  "spawn-pending gate; pre-W187 it rendered from tick 0)"
                  % first)
            # the vert dump's frame: x = engine x, z = -engine z (GLB)
            xs = sum(x for _, x, _ in bs) / len(bs)
            zs = sum(z for _, _, z in bs) / len(bs)
            check(20.5 <= xs <= 22.5 and 59.5 <= zs <= 62.0,
                  "the Bloodsucker stands at the spawn position "
                  "(centroid x=%.2f, -engine z=%.2f vs the law Q12(21.5), "
                  "Q12(-60.8))" % (xs, -zs))
        st15 = [l for l in verts.splitlines()
                if "NPC Bloodsucker st=15" in l and "kf=  81" in l]
        check(bool(st15),
              "the Bloodsucker plays the seed anim (status 15 = "
              "ANIM_STATUS(BloodsuckerAnim_7, true), frozen at kf 81 — "
              "bloodsucker.c:120-123 + Control_1's time=Q12(81)+timer_E8)")
        # POOL1's Mumbler: status 29 from kf 176 (the anim ADVANCES)
        glb2 = os.path.join(ROOT, "glbs_all", "ER0300.glb")
        dms2 = os.path.join(ROOT, "input", "anim", "POOL1.DMS")
        if os.path.exists(glb2) and os.path.exists(dms2):
            r2 = subprocess.run([binp, "--glb", glb2, "--cutscene", dms2,
                                 "--benchmark", "700", "--fps", "30"],
                                cwd=ROOT, capture_output=True, text=True,
                                env=env)
            m29 = [l for l in (r2.stdout + r2.stderr).splitlines()
                   if "NPC Mumbler st=29" in l]
            check(bool(m29) and "kf= 176" in m29[0],
                  "the Mumbler plays the seed anim (status 29 = "
                  "ANIM_STATUS(StalkerAnim_14, true) from kf 176 — "
                  "stalker.c:135-138)")
        else:
            print("  SKIP (no ER0300.glb / POOL1.DMS staged)")

    print()
    if fails:
        print("W187 GATE: %d FAILURE(S)" % len(fails))
        for f in fails:
            print("  - " + f)
        sys.exit(1)
    print("W187 GATE: ALL PASS")


if __name__ == "__main__":
    main()
