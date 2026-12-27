#!/usr/bin/env python3
"""W187 — THE HALLWAY GHOST-CHILD PAIRING GATE (user bug #3: "missing
enemies that are supposed to spawn within cutscenes" — the HALLWAY ghost
child rendered as the ADULT Alessa).

THE DEFECT: ANM_DMS_NAMES mapped the DMS roster name "ALES" -> "Alessa"
(Chara_Alessa, the AR.ILM adult model). "ALES" is HALLWAY.DMS's OWN roster
spelling (the corpus's only one — ARSI spells Alessa in AMUSE2/AMUSE2B/
LAST12/LOOKAR, ARIS in DWSTWY), and the ONLY driver call that resolves
through it is HALLWAY's pre-switch feed:

    Dms_CharacterTransformGet(&NPC_CHARA(0).position, &NPC_CHARA(0).rotation,
                              "ALESSA", g_Cutscene_Timer, FS_BUFFER_11);
                                -- map7_s02_2.c:2241 (func_800DF21C)

NPC0 is the GhostChildAlessa the driver spawns at case 0
(Chara_Spawn(Chara_GhostChildAlessa, 0, Q12(100.0f), Q12(-100.0f), 0, 3),
map7_s02_2.c:2128) — the GHOST CHILD (Chara_GhostChildAlessa = 35, the
TAR.ILM model) rides the ALES track. The old row staged AR.glb and paired
the adult to the track: HALLWAY's ghost child rendered as Alessa while the
load-row-staged TAR instance stood at the origin.

Gate sections:
  A. the decomp law, read LIVE — the ALESSA feed line, the ghost-child
     spawn, the roster uniqueness (binary scan of the rip's DMS files).
  B. the port law — the ANM_DMS_NAMES row, the TAR stem, the two stale
     comment cites updated.
  C. the E2E runtime (SKIPs without the staged corpus): the roster staging
     resolves ALES -> glbs_chara/TAR.glb and the DMS pairing binds the
     ALES entry to GhostChildAlessa.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/decomp")
RIP = os.environ.get("SH1_ASSETS", "/home/z/my-project/sh1_assets")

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
    drv = os.path.join(DECOMP, "src/maps/map7_s02/map7_s02_2.c")
    if not os.path.exists(drv):
        print("  SKIP (no decomp at %s)" % DECOMP)
    else:
        src = read(drv)
        check('Dms_CharacterTransformGet(&NPC_CHARA(0).position, '
              '&NPC_CHARA(0).rotation, "ALESSA"' in src,
              "HALLWAY feeds NPC0 from the ALESSA track (map7_s02_2.c:2241)")
        check("Chara_Spawn(Chara_GhostChildAlessa, 0, Q12(100.0f), "
              "Q12(-100.0f), 0, 3);" in src,
              "HALLWAY spawns the GHOST CHILD into NPC0 at case 0 "
              "(map7_s02_2.c:2128)")
        # the roster uniqueness: ALES appears in HALLWAY.DMS only
        anim = os.path.join(RIP, "ANIM")
        if os.path.isdir(anim):
            hits = [f for f in os.listdir(anim)
                    if f.endswith(".DMS") and b"ALES" in
                    open(os.path.join(anim, f), "rb").read()]
            check(hits == ["HALLWAY.DMS"],
                  "the rip's DMS corpus: 'ALES' appears ONLY in "
                  "HALLWAY.DMS (found: %s)" % (hits or "none"))
        else:
            print("  SKIP (no rip at %s — the binary scan)" % RIP)
        # no other driver queries a name that resolves through ALES
        import re
        callers = []
        for root, _, files in os.walk(os.path.join(DECOMP, "src/maps")):
            for f in files:
                if not f.endswith(".c"):
                    continue
                t = read(os.path.join(root, f))
                for m in re.finditer(
                        r'Dms_CharacterTransformGet\([^;]*?"(ALES\w*)"', t):
                    callers.append("%s:%s" % (f, m.group(1)))
        check(callers == ["map7_s02_2.c:ALESSA"],
              "the ONLY 'ALES*' Dms_CharacterTransformGet caller is "
              "HALLWAY's (found: %s)" % (callers or "none"))

    print("\nB. the port law")
    anm = read(os.path.join(ROOT, "src/sh1_anm.c"))
    check('{ "ALES", "GhostChildAlessa" }' in anm,
          "ANM_DMS_NAMES: ALES -> GhostChildAlessa (the TAR model)")
    check('{ "ARSI", "Alessa" }' in anm and '{ "ARIS", "Alessa" }' in anm,
          "the real Alessa spellings keep their own rows")
    check('{ "GhostChildAlessa", "TAR" }' in anm,
          "GhostChildAlessa's staged stem is TAR (ANM_CHARA_STEMS)")
    main_src = read(os.path.join(ROOT, "src/sh1_main.c"))
    check("ALES -> GhostChildAlessa -> glbs_chara/TAR.glb" in main_src,
          "the W97 auto-actor comment updated (no stale ALES->AR cite)")

    print("\nC. the E2E runtime (the boot staging + the DMS pairing)")
    binp = os.path.join(ROOT, "fog_poc")
    dmsf = os.path.join(ROOT, "input", "anim", "HALLWAY.DMS")
    glb = os.path.join(ROOT, "glbs_all", "ER02FD.glb")
    glb_any = None
    for cand in (glb, os.path.join(ROOT, "glbs_all", "THR0006.glb")):
        if os.path.exists(cand):
            glb_any = cand
            break
    if not (os.path.exists(binp) and os.path.exists(dmsf) and glb_any):
        print("  SKIP (no built fog_poc / HALLWAY.DMS / a room GLB staged "
              "— sections A-B still gate)")
    else:
        r = subprocess.run([binp, "--glb", glb_any, "--cutscene", dmsf,
                            "--benchmark", "30", "--fps", "30", "-v"],
                           cwd=ROOT, capture_output=True, text=True)
        out = r.stdout + r.stderr
        check("auto-actor ALES -> glbs_chara/TAR.glb" in out,
              "the roster staging loads the GHOST CHILD GLB for ALES "
              "(was AR.glb — the adult)")
        check("DMS entry 'ALES' -> chara 'GhostChildAlessa'" in out,
              "the DMS pairing binds the ALES track to GhostChildAlessa")

    print()
    if fails:
        print("W187 HALLWAY GATE: %d FAILURE(S)" % len(fails))
        for f in fails:
            print("  - " + f)
        sys.exit(1)
    print("W187 HALLWAY GATE: ALL PASS")


if __name__ == "__main__":
    main()
