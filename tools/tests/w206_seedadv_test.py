#!/usr/bin/env python3
"""w206_seedadv_test.py — THE fc48 SEED SPLIT + THE AUTO-ADVANCE ROWS +
THE NPC ANIMLOCK GATE.

The three laws, re-derived live from the decomp (zero-trust — every row
is parsed from the pinned checkout, never hardcoded):

1. THE fc48 SEED SPLIT — the seed applies ONLY at the controller's
   Model_AnimStatusKeyframeSet sites (model.h:129-136: status + stateStep++
   + anim.time = Q12(animInfos[status + offset].startKeyframeIdx) +
   anim.keyframeIdx = startKeyframeIdx); the plain Model_AnimStatusSet sites
   (model.h:144-151) write the status ONLY. THE SPLIT: lisa.c:140
   (LisaControl_5, KeyframeSet — SEEDED) vs lisa.c:144 (LisaControl_20,
   plain Set — NOT seeded). The port's k_npcStateMap carries the form as
   seed/seedFrom columns; sh1_anm_npc_set_status_seed honors them.

2. THE CONTROL-STATE AUTO-ADVANCE — LisaControl_7 reads the anim keyframe
   every tick and at kf 72 (LisaAnim_4's PlayOnce end, the lisa.h:73 row
   59..72) advances controlState to 20 + stateStep = 0 (lisa.c:158-161).
   The port's ANM_NPC_AUTOADV table + the sh1_chara_tick hook. The
   puppet-nurse twin is the INIT spawn-seed family (puppet_nurse.c:113-142:
   charaQuery = ((stateStep-1)/3)/3 -> PuppetNurseControl_11/10/9, ALL
   seeded anim.time = Q12(459) + keyframeIdx = 459, status = ANIM_STATUS(
   PuppetNurseAnim_17, false) = 34) — the port's ANM_SPAWN_SEEDS rows.

3. THE NPC ANIM LOCK/UNLOCK — Chara_AnimLock/Unlock (chara_util.c:72-85)
   clear/set AnimFlag_Unlocked; Anim_TimestepGet returns 0 when locked
   (anim.c:22-28) — the POSE FREEZE. The corpus's 10 NPC rows (the W212
   census): map4_s04_2.c:498/:503 (HSPTL5) + map7_s03_3.c:5753/:5761 (the
   LAST12 prelude) + map4_s01_2.c:969/:974/:1019/:1029 (AQRM fn1, Cybil)
   + map3_s00_2.c:177/:182 (HP1F03, Kaufmann) are ported
   (k_semCNpcAnimLocks); map6_s04_2.c:2263/:2268 ride
   the func_800E2950 driver which has no port cutscene (REMAIN, asserted).

E2E: fixture-blocked — glbs_all/ stages no NURSE/SIBYL/LISA GLBs (0
matches), so no staged cutscene can be ticked end-to-end.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP",
                        "/home/z/projects/SH/work/silent-hill-decomp")

fails = []


def check(name, cond, detail=""):
    print("%s %-58s %s" % ("PASS" if cond else "FAIL", name, detail))
    if not cond:
        fails.append(name)


def rd(p):
    return open(os.path.join(DECOMP, p), encoding="utf-8",
                errors="replace").read()


# ---------- 1. the fc48 seed split, live from the decomp ----------
model_h = rd("include/bodyprog/chara/model.h")
check("law1: Model_AnimStatusKeyframeSet seeds time+kf (model.h:129-136)",
      "anim.time        = Q12((animInfos)" in model_h and
      "anim.keyframeIdx = (animInfos)" in model_h)
check("law1: Model_AnimStatusSet is status-only (model.h:144-151)",
      re.search(r"static inline void Model_AnimStatusSet.*?"
                r"model->anim\.status = ANIM_STATUS\(animIdx, isActive\);\s*"
                r"model->stateStep\+\+;", model_h, re.S) is not None)

lisa_c = rd("src/maps/common/characters/lisa.c")
m5 = re.search(r"case LisaControl_5:.*?case LisaControl_20:.*?"
               r"if \(lisaProps\.controlState == LisaControl_5\)\s*\{.*?"
               r"Model_AnimStatusKeyframeSet\(lisa->model, LisaAnim_1",
               lisa_c, re.S)
m20 = re.search(r"else\s*\{\s*"
                r"Model_AnimStatusSet\(&lisa->model, LisaAnim_1, true\);",
                lisa_c, re.S)
check("law1: THE SPLIT — lisa.c:140 KeyframeSet (5) vs :141-144 Set (20)",
      m5 is not None and m20 is not None)

# ---------- 2. the auto-advance + the nurse init, live ----------
m7 = re.search(r"case LisaControl_7:.*?"
               r"if \(lisa->model\.anim\.keyframeIdx == 72\)\s*\{.*?"
               r"controlState = LisaControl_20;\s*"
               r"lisa->model\.stateStep\s*=\s*0;",
               lisa_c, re.S)
check("law2: LisaControl_7 kf-72 -> 20 + stateStep=0 (lisa.c:158-161)",
      m7 is not None)

pn = rd("src/maps/common/characters/puppet_nurse.c")
mq = re.search(r"charaQuery\s*=\s*stateStepDiv3 / 3;", pn)
m459 = len(re.findall(r"anim\.time\s*=\s*Q12\(459\.0f\);", pn)) == 3 and \
       len(re.findall(r"anim\.keyframeIdx = 459;", pn)) == 3
mctl = re.search(r"switch \(charaQuery\).*?PuppetNurseControl_11.*?"
                 r"PuppetNurseControl_10.*?PuppetNurseControl_9", pn, re.S)
mst = re.search(r"nurse->model\.anim\.status\s*=\s*"
                r"ANIM_STATUS\(PuppetNurseAnim_17, false\);", pn)
check("law2: puppet_nurse.c:113-142 — charaQuery + kf-459 seeds + ctl 11/10/9"
      " + status 34", mq and m459 and mctl and mst)

# ---------- 3. the NPC AnimLock corpus, live ----------
for f, ln_lock, ln_unlock in (
        ("src/maps/map4_s04/map4_s04_2.c", 498, 503),
        ("src/maps/map6_s04/map6_s04_2.c", 2263, 2268),
        ("src/maps/map7_s03/map7_s03_3.c", 5753, 5761)):
    src = rd(f).splitlines()
    lk = "CharaAnimCmd_AnimLock" in src[ln_lock - 1] and \
        "NPC_CHARA(0)" in src[ln_lock - 1]
    ul = "CharaAnimCmd_AnimUnlock" in src[ln_unlock - 1] and \
        "NPC_CHARA(0)" in src[ln_unlock - 1]
    check("law3: %s:%d lock / :%d unlock (NPC0)" % (
        os.path.basename(f), ln_lock, ln_unlock), lk and ul)

# W212: the full live census — every NPC-targeted (non-PLAYER) lock row in
# the map overlays; the AQRM fn1 quad (cybilChara = &NPC_CHARA(0),
# map4_s01_2.c:361) and the HP1F03 pair (g_SysWork.npcs == NPC0) join the
# three original pairs -> the corpus census is 10, not 6.
import glob as _glob
census = []
for _f in _glob.glob(os.path.join(DECOMP, "src", "maps", "*", "*.c")):
    for _i, _l in enumerate(open(_f, encoding="utf-8",
                                 errors="replace"), 1):
        if "CharaAnimCmd_AnimLock" in _l or \
           "CharaAnimCmd_AnimUnlock" in _l:
            if "player" in _l or "PLAYER" in _l:
                continue          # the map6_s04_2.c:2351/:2361 PLAYER rows
            census.append(("%s:%d" % (os.path.relpath(
                _f, DECOMP), _i), _l.strip()))
check("law3: the live NPC lock census is 12 rows — 10 corpus + the "
      "func_800E2950 REMAIN pair (was pinned 6)",
      len(census) == 12, "%d: %s" % (len(census),
                                     [c[0] for c in census]))
check("law3: the func_800E2950 pair (:2263/:2268) is the unported REMAIN",
      sum(1 for c in census if "map6_s04_2.c:226" in c[0]) == 2)
for _want in ("map4_s01/map4_s01_2.c:969", "map4_s01/map4_s01_2.c:974",
              "map4_s01/map4_s01_2.c:1019", "map4_s01/map4_s01_2.c:1029",
              "map3_s00/map3_s00_2.c:177", "map3_s00/map3_s00_2.c:182"):
    check("law3: the census carries %s" % _want,
          any(_want in c[0] for c in census))

cu = rd("src/maps/common/chara_util.c")
check("law3: Chara_AnimLock/Unlock toggle AnimFlag_Unlocked (chara_util.c:72-85)",
      "chara->model.anim.flags &= ~AnimFlag_Unlocked;" in cu and
      "chara->model.anim.flags |= AnimFlag_Unlocked;" in cu)
an = rd("src/bodyprog/chara/anim.c")
check("law3: Anim_TimestepGet -> 0 when locked (anim.c:22-28) — the freeze",
      re.search(r"if \(model->anim\.flags & AnimFlag_Unlocked\)\s*\{.*?"
                r"return Q12\(0\.0f\);", an, re.S) is not None)

# ---------- the port: the generated table rows ----------
hdr = open(os.path.join(ROOT, "src/sh1_npc_state_map.h")).read()
rows = dict((m.group(1), m.group(0)) for m in re.finditer(
    r'\{ "(Lisa|Cybil)", (\d+), [^}]*\}', hdr))
def row(chara, ctl):
    m = re.search(r'\{ "%s", %d, (\d+), (\d+), (-?\d+), ' % (chara, ctl),
                  hdr)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
check("port: Lisa 5 = status 3, seed 1, seedFrom 3 (lisa.c:140)",
      row("Lisa", 5) == (3, 1, 3))
check("port: Lisa 20 = status 3, seed 0 (lisa.c:144 — the unseeded twin)",
      row("Lisa", 20) == (3, 0, -1))
check("port: Cybil 10 = status 23, seed 0 (cybil.c:253)", row("Cybil", 10) == (23, 0, -1))
check("port: Cybil 2 = seedFrom 43 (cybil.c:154 offset 1)",
      row("Cybil", 2) == (42, 1, 43))
check("port: Lisa 7 = status 8 unseeded (lisa.c:156)", row("Lisa", 7) == (8, 0, -1))

# ---------- the port: the runtime wiring ----------
anm = open(os.path.join(ROOT, "src/sh1_anm.c")).read()
check("port: ANM_NPC_AUTOADV carries lisa.c:158-161 (7 @72 -> 20)",
      re.search(r'ANM_NPC_AUTOADV\[\] = \{.*?"Lisa", 7, 72, 20.*?lisa\.c:158-161',
                anm, re.S) is not None)
check("port: the tick hook fires between the SFX gates and the playback",
      "ANM_NPC_AUTOADV[t].atKf" in anm and
      anm.find("anm_npc_footstep_gate(inst, cut);") <
      anm.find("ANM_NPC_AUTOADV[t].atKf") <
      anm.find("anm_playback_exec(&inst->lower"))
check("port: the seed variant honors seedFrom (the split)",
      re.search(r"void sh1_anm_npc_set_status_seed.*?seedFrom >= 0.*?"
                r"seedFrom < infoCount", anm, re.S) is not None)
check("port: ANM_SPAWN_SEEDS carries the nurse kf-459 rows (the W214 "
      "5-field form: kfStart 459 + alphaReset 1 — PuppetNurse_Init's "
      "anim.alpha = Q12(0.0f) write, puppet_nurse.c:164)",
      '{ "PuppetNurse",    -1, ANIM_STATUS(17, false), 459, 1 }' in anm and
      '{ "PuppetDoctor",   -1, ANIM_STATUS(17, false), 459, 1 }' in anm)
check("port: sh1_anm_npc_set_unlock toggles AnmFlag_Unlocked (chara_util.c:72-85)",
      "void sh1_anm_npc_set_unlock" in anm and
      "AnmFlag_Unlocked" in anm.split("sh1_anm_npc_set_unlock")[1][:2500])

dms = open(os.path.join(ROOT, "src/sh1_dms.c")).read()
check("port: k_semCNpcAnimLocks — HSPTL5 2/3 + LAST12 2/4 + AQRM "
      "12/13/22/24 (fn1) + HP1F03 2/3 — the 10-row corpus census",
      re.search(r'k_semCNpcAnimLocks\[\] = \{.*?"HSPTL5",\s*2,\s*0,\s*1.*?'
                r'"HSPTL5",\s*3,\s*0,\s*0.*?"LAST12",\s*2,\s*0,\s*1.*?'
                r'"LAST12",\s*4,\s*0,\s*0.*?"AQRM",\s*12,\s*1,\s*1.*?'
                r'"AQRM",\s*13,\s*1,\s*0.*?"AQRM",\s*22,\s*1,\s*1.*?'
                r'"AQRM",\s*24,\s*1,\s*0.*?"HP1F03",\s*2,\s*0,\s*1.*?'
                r'"HP1F03",\s*3,\s*0,\s*0', dms, re.S) is not None)
check("port: sem_npcanimlock_fire wired into sem_enter_step",
      "sem_npcanimlock_fire(p, step);" in dms)
# W204-F1: AMUSE1's default-clause Chara_AnimReset(&NPC_CHARA(0), false)
# (map6_s04_2.c:2666, the only in-corpus NPC AnimReset site) — the row
# carries the portable Unlocked-flag half; sem_end fires the -1 rows
# between the unfreeze and the vcam return (the engine's own
# :2663->:2666->:2667 order).
check("port: the AMUSE1 -1 AnimReset row + the sem_end fire (W204-F1)",
      '{ "AMUSE1", -1, 0, 0 }' in dms and
      "sem_npcanimlock_fire(p, -1);" in dms and
      re.search(r'Chara_AnimReset.*?chara_util\.c:38-56', dms,
                re.S) is not None)
check("port: the walk passes the row's seedFrom (both SetState sites)",
      dms.count("npc_state_map_seed_from(") >= 3)
# W219-A1 landed the func_800E2950 pair (PARK fn4): the old pre-W219
# REMAIN expectation ("func_800E2950 driver) have NO") contradicted
# w219_park_gaps_test.py T4a/b and has been inverted — the pair IS in
# k_semCNpcAnimLocks now ({ "PARK", 1, 4, 1 } / { "PARK", 2, 4, 0 }).
check("port: the map6_s04_2.c:2263 pair is IN k_semCNpcAnimLocks (the "
      "W219-A1 PARK fn4 landing — the stale REMAIN expectation removed)",
      re.search(r'"PARK",\s*1,\s*4,\s*1.*?map6_s04_2\.c:2263', dms,
                re.S) is not None and
      re.search(r'"PARK",\s*2,\s*4,\s*0.*?map6_s04_2\.c:2268', dms,
                re.S) is not None and
      "func_800E2950 driver) have NO" not in dms)

# ---------- the E2E (fixture gate) ----------
glbs = os.path.join(ROOT, "glbs_all")
staged = []
if os.path.isdir(glbs):
    staged = [f for f in os.listdir(glbs) if re.match(
        "(?i)(nurse|sibyl|lisa)", f)]
if staged:
    r = subprocess.run([os.path.join(ROOT, "fog_poc")], capture_output=True)
    check("e2e: the staged cutscene ticks", r.returncode == 0)
else:
    print("SKIP e2e: fixture-blocked — glbs_all/ stages no NURSE/SIBYL/"
          "LISA GLBs (%d matches)" % len(staged))

print("\n%d checks, %d failures" % (len(fails) and
      len([1]) or 0, len(fails)) if False else
      "\nfailures: %s" % (fails if fails else "none"))
sys.exit(1 if fails else 0)
