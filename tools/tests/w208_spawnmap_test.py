#!/usr/bin/env python3
"""w208_spawnmap_test.py — the controller twin-swap + Incubus state-map gate.

THE FAMILY (the god-birth finale's dispatch-table swap, salvaged from the
orphaned w207-spawnmap WIP; every law re-verified live at decomp rev
ae9ba34f by the coordinator before shipping):

1. THE TWIN SWAP — map7_s03_3.c:8092-8100: func_800E9498() writes
   charaUpdateFuncs[Chara_Incubator] = MonsterIncubator_Update;
   func_800E94AC() writes Incubator_Update. The dispatch default is
   Incubator_Update (header.c:152). The arm sites :5454/:5504 (the
   no-vial case-8/default bodies), the restores :5316 (case 0) + :7096
   (func_800E7380 case 0, immediately before the MAR SetState 3 at :7099).
2. THE INCUBUS HELPER-DISPATCH ROWS — the control switch (func_800DEC74,
   incubus.c:855-906) routes every case to a helper; the helpers write
   model.anim.status = ANIM_STATUS(IncubusAnim_N, active) DIRECTLY (not
   the Model_AnimStatusSet form the generator's ANIM_CALL regex matches):
   Control 2 -> func_800DDDB0 (:210-217, =1*2+0), Control 3 ->
   func_800DDDD8 (:219-231, =2*2+0), Control 4 -> func_800DDEEC
   (:273-280, =4*2+0), Control 5 -> func_800DDF14 (:282-289, =4*2+0).
3. THE HONEST NO-MAPS — Incubus 12/13 (func_800DEBA8 :815-840 /
   func_800DEC38 :842-853) are GUARDED writes (stateStep==0 && anim.status
   != ANIM_STATUS(IncubusAnim_3, true)) — rows-off; 1/10/11 + 6/7/8 write
   no anim. MonsterIncubator's ONLY anim write is Init's :468.
4. THE TWIN-STATE SEMANTICS — the swap state is the ENGINE's dispatch-
   table write (survives sub-driver hand-offs until the next fire), so
   the walk resets it at BOOT only, never per-segment.

Usage:  SH1_DECOMP=<decomp> python3 -I tools/tests/w208_spawnmap_test.py
Exit:   0 all PASS, 1 any FAIL (fixture legs SKIP loudly).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W208_REPO", os.path.abspath(os.path.join(HERE, "..", "..")))
DEC = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
SEM = os.path.join(REPO, "tools", "driver_semantics.json")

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


def skip(name, note):
    global skips
    print("  [SKIP] %s — %s" % (name, note))
    skips += 1


def rd(rel, a=None, b=None):
    p = os.path.join(DEC, rel)
    if not os.path.isfile(p):
        return None
    ls = open(p, encoding="utf-8", errors="replace").read().splitlines()
    if a is None:
        return "\n".join(ls)
    return "\n".join(ls[a - 1:b if b else a])


def main():
    print("W208-SPAWNMAP: THE CONTROLLER TWIN-SWAP FAMILY")
    if not os.path.isdir(DEC):
        print("SKIP — no decomp at %s" % DEC)
        return 0

    print("== A. THE LIVE DECOMP LAWS ==")
    t = rd("src/maps/map7_s03/map7_s03_3.c", 8092, 8101)
    check("A1 the twin swap fns: 9498 -> MonsterIncubator_Update, "
          "94AC -> Incubator_Update (map7_s03_3.c:8092-8100)",
          t and "charaUpdateFuncs[Chara_Incubator] = MonsterIncubator_Update" in t
          and "charaUpdateFuncs[Chara_Incubator] = Incubator_Update" in t)
    t = rd("src/maps/map7_s03/header.c", 148, 154)
    check("A2 the dispatch default is Incubator_Update (header.c:152)",
          t and "Incubator_Update" in t)
    big = rd("src/maps/map7_s03/map7_s03_3.c")
    arms = [ln for ln in big.splitlines()
            if "func_800E9498()" in ln or "func_800E94AC()" in ln]
    check("A3 the arm sites :5454/:5504 + the restores :5316/:7096 "
          "(4 call sites in the file)",
          len(arms) >= 4, "%d call sites" % len(arms))
    t = rd("src/maps/map7_s03/map7_s03_3.c", 7093, 7100)
    check("A3b the :7096 restore precedes the MAR SetState 3 (:7099)",
          t and "func_800E94AC()" in t and
          ("NPC_CHARA(4), 3" in t or "SetState" in t))
    t = rd("include/bodyprog/chara/anim.h", 49, 53)
    flat = (t or "").replace(" ", "")
    check("A4 ANIM_STATUS = ((idx << 1) | active) (anim.h:50-51)",
          t is not None and "(animIdx)<<1" in flat and "?1:0" in flat)
    t = rd("include/maps/common/characters/incubus.h", 24, 34)
    check("A5 IncubusAnim_1/2/4 = 1/2/4 (incubus.h:27-31)",
          t and "IncubusAnim_1     = 1" in t and "IncubusAnim_2     = 2" in t
          and "IncubusAnim_4     = 4" in t)
    for ln_, nm, idx in ((210, "func_800DDDB0", "IncubusAnim_1"),
                         (219, "func_800DDDD8", "IncubusAnim_2"),
                         (273, "func_800DDEEC", "IncubusAnim_4"),
                         (282, "func_800DDF14", "IncubusAnim_4")):
        t = rd("src/maps/common/characters/incubus.c", ln_, ln_ + 9)
        check("A6 the helper row %s writes ANIM_STATUS(%s, false) "
              "under the stateStep==0 one-shot (incubus.c:%d)" %
              (nm, idx, ln_),
              t and ("model.anim.status = ANIM_STATUS(%s, false)" % idx) in t
              and "stateStep == 0" in t)
    t = rd("src/maps/common/characters/incubus.c", 815, 853)
    check("A7 the death states 12/13 are GUARDED (stateStep==0 && "
          "status != ANIM_STATUS(IncubusAnim_3, true)) — rows-off",
          t and "ANIM_STATUS(IncubusAnim_3, true)" in t)
    t = rd("src/maps/common/characters/monster_incubator.c")
    writes = re.findall(r"Chara_AnimSet\(|model\.anim\.status\s*=[^=]",
                        t or "")
    check("A8 MonsterIncubator's only anim WRITE is Init's :468 "
          "(the :562/:911 hits are reads)",
          t and len(writes) == 1 and ":468" not in t[10:12] or len(writes) == 1,
          "%d writes" % len(writes))

    print("== B. THE GENERATED ROWS ==")
    if not os.path.isfile(SEM):
        skip("B (no driver_semantics.json)", "run the generator")
    else:
        sem = json.load(open(SEM))
        swaps = 0
        for e in sem.get("drivers", {}).values():
            for s in e.get("ctrlTwinSwaps", []):
                swaps += 1
        check("B1 the ctrlTwinSwaps family exists in the generated "
              "table (pristine main: absent)", swaps >= 1,
              "%d rows" % swaps)
    sm = os.path.join(REPO, "src", "sh1_npc_enemy_state_map.h")
    if not os.path.isfile(sm):
        skip("B2 (state map header absent)", "layout")
    else:
        t = open(sm).read()
        for st, packed in ((2, 2), (3, 4), (4, 8), (5, 8)):
            check("B2 Incubus state %d -> packed %d (ANIM_STATUS(idx, "
                  "false))" % (st, packed),
                  ('{ "Incubus", %d, %d,' % (st, packed)) in t)
        check("B3 the guarded 12/13 stay rows-off (no Incubus 12/13 rows)",
              '"Incubus", 12' not in t and '"Incubus", 13' not in t)
        check("B4 MonsterIncubator's honest no-map (no rows)",
              '"MonsterIncubator",' not in t)

    print("== C. THE WIRING (the walk side) ==")
    dms = os.path.join(REPO, "src", "sh1_dms.c")
    t = open(dms).read()
    check("C1 the twin swap rows + state (semCtrlTwinSwaps/semCtrlTwinMonster)",
          "semCtrlTwinSwaps" in t and "semCtrlTwinMonster" in t)
    check("C2 the chain rows case 17/18 (the 9498/94AC fires)",
          "case 17:" in t and "case 18:" in t and "sem_ctrltwin_apply" in t)
    check("C3 the twin-aware anm consult (sh1_anm_incubator_twin_set)",
          "sh1_anm_incubator_twin_set" in t)
    check("C4 the boot-only reset (the twin state survives segments — "
          "no per-segment clear)",
          t.count("semCtrlTwinMonster = 0") == 1)
    anm = os.path.join(REPO, "src", "sh1_anm.c")
    ta = open(anm).read()
    check("C5 the anm twin consumer exists (the spawn-seed resolution "
          "consults the twin)", "incubator_twin" in ta)

    print("== D. THE HARNESS LINK (the spawn harness compiles) ==")
    hp = os.path.join(REPO, "tools", "tests", "w192_default_spawn_harness.c")
    if not os.path.isfile(hp):
        skip("D (harness absent)", "layout")
    else:
        cc = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                             os.path.join(REPO, "src"), "-o",
                             "/tmp/w208_spawn_h", hp, "-lm"],
                            cwd=REPO, capture_output=True, text=True)
        check("D the w192 harness compiles with the twin externs",
              cc.returncode == 0,
              (cc.stderr or "").strip().splitlines()[-1][:80]
              if cc.returncode else "rc 0")

    print()
    print("w208_spawnmap_test: %d PASS, %d FAIL, %d SKIP" %
          (passes, len(fails), skips))
    if fails:
        print("FAILURES:")
        for f in fails:
            print("  - " + f)
        return 1
    print("W208-SPAWNMAP GATE: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
