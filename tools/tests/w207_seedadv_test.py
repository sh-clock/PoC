#!/usr/bin/env python3
"""w207_seedadv_test.py — W207-SEEDADV: THE CONTROL-STATE AUTO-ADVANCE GATE.

THE BLOCK (the W203 record's remains item 3, re-derived from the decomp
— the one-liners were pointers, not laws):

  (a) THE fc48 SEED SPLIT (the NPC half). The engine's controllers write
      an NPC anim through ONE of two macros, gated on model.stateStep==0:
        - Model_AnimStatusKeyframeSet (include/bodyprog/chara/model.h:
          129-136): status + anim.time = Q12(startKeyframeIdx) +
          anim.keyframeIdx = startKeyframeIdx (the SEED — the player
          twin is the fc48 law, player_control.c:8852-8886);
        - Model_AnimStatusSet (model.h:144-151): the status ONLY.
      Lisa's 5/20 SPLIT (lisa.c:138-145): LisaControl_5 is the
      KeyframeSet arm, LisaControl_20 the PLAIN Set arm — both write
      status 3 (LisaAnim_1/true). The port's driver-row heuristic (seed
      iff the row carries a startKeyframeIdx, sh1_anm.c's
      sh1_anm_npc_set_status) is exact for EVERY driver-fired Lisa row
      of the corpus (verified: controls 5/6/7/8/9/10/11/12/13/14/15/16/
      17/18/21 over HSPTL3/HSPTL4/HSPTL5/HSPTL6/NURSE1) — control 20 is
      reached ONLY through the auto-advance, so the ADVANCE row carries
      its own site form (the plain Set: NO seed).

  (b) THE CONTROL-STATE AUTO-ADVANCE. The NPC's controller runs EVERY
      FRAME (Game_NpcUpdate -> g_MapOverlayHdr.charaUpdateFuncs
      [charaId], npc_main.c:356 — Lisa_Update lisa.c:27-37: the control
      switch BEFORE the playback), so a case can watch anim.keyframeIdx
      and rewrite the control state. THE CORPUS ROW (lisa.c:155-163):

          case LisaControl_7:
              Model_AnimStatusSet(&lisa->model, LisaAnim_4, false);
              if (lisa->model.anim.keyframeIdx == 72)
              {
                  lisaProps.controlState = LisaControl_20;
                  lisa->model.stateStep  = 0;
              }

      LisaAnim_4/true is a PlayOnce over kf 59..72 with a SELF link
      (LISA_ANIM_INFOS[9], lisa.h:73) — the playback clamps at 72 and
      holds (Anim_PlayOnce anim.c:246-251/:278-281), the ==72 watch
      fires the frame after, and LisaControl_20's PLAIN Set leaves
      anim.time at 72.0 so the walk loop (LisaAnim_1/true PlayLoop kf
      0..9, lisa.h:67) WRAPS the time (Anim_PlayLoop anim.c:317-320:
      72.166 - 7*10 = 2.166) instead of restarting at kf 0.

CORPUS REACH: HSPTL3 (map3_s04_2.c:335, case 6) fires
Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(0), 7) on
the LISA the walk spawns at case 0 (:278-280) — the ONLY driver-fired
Lisa control 7 in the 44-walk corpus. The step-17 SetState 8 (:380)
lands ~1900 ticks later: the engine has Lisa in the WALK LOOP between
the two, the pre-fix port held her FROZEN at kf 72 (measured: st=9
time=72.000 for 2012 ticks — the pristine trace in the W207 report).

THE PUPPET-NURSE HALF (puppet_nurse.c) is CORPUS-UNREACHABLE — no DMS
roster entry and no driver Chara_Load/Chara_Spawn row stages
PuppetNurse/PuppetDoctor (they are gameplay-only spawns: the static
charaSpawns of MAP3_S03/S05 + MAP3_S04, map_data_table.json). The
nurse's own auto-advance rows (PuppetNurseControl 1/2/6_7/8/13's
`anim.status == ANIM_STATUS(PuppetNurseAnim_18, false) -> control 9`
family, puppet_nurse.c:392-396/:419-423/:627-631/:677-690/:1182-1186)
ship NOTHING (report-only) — part D pins the census so the day a walk
stages the puppets, this gate FAILS until the nurse rows land.

THIS GATE:
  A. the live decomp derivation (lisa.c + lisa.h + model.h +
     npc_main.c verbatim — the exact constants 72/20/3, the macro
     split, the PlayOnce self-link, the per-frame dispatch);
  B. the port rows (k_npcAdvance in src/sh1_anm.c) == the derivation,
     the pending-clear on driver SetState, the pre-playback hook;
  C. the runtime A/B on HSPTL3@HU0103 + the staged LISA chara GLB: the
     status sequence 3 -> 6 -> 7 -> 8 -> 9 -> 3 -> 10 -> 11, the
     advance at kf 72 within the engine's own ~80-tick budget, the
     NO-SEED proof (the first st=3 tick keeps time 72.0, the next wraps
     to ~2.17 — a wrong seed would restart at time 0.0/kf 0), the
     [anm-adv] print exactly once, and the step-17 SetState 8 after;
  D. the corpus-unreachable pin for the puppet-nurse half.

Usage: python3 tools/tests/w207_seedadv_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The room GLB comes from
       $W207_GLB (default glbs_all/HU0103.glb) and the chara GLB from
       $W207_LISA (default glbs_chara/LISA.glb); part C SKIPs (never
       FAILs) when either is not staged.  Part A needs $SH1_DECOMP.
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GLB = os.environ.get("W207_GLB") or os.path.join(REPO, "glbs_all",
                                                 "HU0103.glb")
LISA = os.environ.get("W207_LISA") or os.path.join(REPO, "glbs_chara",
                                                   "LISA.glb")


def _decomp():
    for p in (os.environ.get("SH1_DECOMP"),
              "/home/z/my-project/repos/decomp",
              "/home/z/my-project/silent-hill-decomp",
              os.path.join(os.path.dirname(os.path.dirname(REPO)),
                           "decomp")):
        if p and os.path.isfile(os.path.join(p, "src", "maps", "common",
                                             "characters", "lisa.c")):
            return p
    return None


DECOMP = _decomp()

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


# ------------------------------------------------------------------ A ----
def part_a():
    if not DECOMP:
        print("[SKIP] A. the live decomp derivation (no SH1_DECOMP)")
        return
    lisa_c = read(os.path.join(DECOMP, "src/maps/common/characters/lisa.c"))
    lisa_h = read(os.path.join(DECOMP, "include/maps/common/characters",
                               "lisa.h"))
    model_h = read(os.path.join(DECOMP, "include/bodyprog/chara/model.h"))
    npc_c = read(os.path.join(DECOMP, "src/bodyprog/events/npc_main.c"))

    # A1: the LisaControl_7 watch — the exact constants
    a1 = ("case LisaControl_7:" in lisa_c and
          re.search(r"case LisaControl_7:\s*\n\s*Model_AnimStatusSet\("
                    r"&lisa->model,\s*LisaAnim_4,\s*false\);", lisa_c) and
          re.search(r"if\s*\(lisa->model\.anim\.keyframeIdx == 72\)",
                    lisa_c) and
          re.search(r"lisaProps\.controlState = LisaControl_20;", lisa_c))
    check("A1 lisa.c: LisaControl_7's kf==72 watch -> LisaControl_20 "
          "(lisa.c:155-163)", bool(a1))

    # A2: the 5/20 split — the KeyframeSet arm vs the PLAIN Set arm
    a2 = (re.search(r"if\s*\(lisaProps\.controlState == LisaControl_5\)"
                    r"\s*\n\s*\{\s*\n\s*Model_AnimStatusKeyframeSet\("
                    r"lisa->model,\s*LisaAnim_1,\s*true,\s*LISA_ANIM_INFOS,"
                    r"\s*0\);", lisa_c) and
          re.search(r"else\s*\n\s*\{\s*\n\s*Model_AnimStatusSet\("
                    r"&lisa->model,\s*LisaAnim_1,\s*true\);", lisa_c))
    check("A2 lisa.c: the 5/20 split — control 5 is the KeyframeSet "
          "(seed), control 20 the PLAIN Set (lisa.c:138-145)", bool(a2))

    # A3: the table rows — PlayOnce 59..72 self-link + PlayLoop 0..9
    a3 = (re.search(r"\{\s*Anim_PlayOnce,\s*ANIM_STATUS\(LisaAnim_4,"
                    r"\s*true\),\s*false,\s*ANIM_STATUS\(LisaAnim_4,"
                    r"\s*true\),\s*\{\s*Q12\(5\.0f\)\s*\},\s*59,\s*72\s*\}",
                    lisa_h) and
          re.search(r"\{\s*Anim_PlayLoop,\s*ANIM_STATUS\(LisaAnim_1,"
                    r"\s*true\),\s*false,\s*NO_VALUE,\s*\{\s*Q12\(5\.0f\)"
                    r"\s*\},\s*0,\s*9\s*\}", lisa_h))
    check("A3 lisa.h: LisaAnim_4/true PlayOnce kf 59..72 (self-link "
          "hold) + LisaAnim_1/true PlayLoop kf 0..9 (lisa.h:73/:67)",
          bool(a3))

    # A4: the two macros — the seed vs the status-only write
    a4 = (re.search(r"define Model_AnimStatusKeyframeSet\(.*?"
                    r"\(model\)\.anim\.time\s*=\s*Q12\(\(animInfos\)"
                    r"\[ANIM_STATUS\(animIdx, isActive\) \+ "
                    r"\(animInfosOffset\)\]\.startKeyframeIdx\);", model_h,
                    re.S) and
          re.search(r"static inline void Model_AnimStatusSet\(s_Model\* "
                    r"model, s32 animIdx, bool isActive\)\s*\n\{\s*\n"
                    r"\s*if \(model->stateStep == 0\)\s*\n\s*\{\s*\n"
                    r"\s*model->anim\.status = ANIM_STATUS\(animIdx, "
                    r"isActive\);\s*\n\s*model->stateStep\+\+;", model_h))
    check("A4 model.h: KeyframeSet seeds time+keyframeIdx (:129-136), "
          "plain Set writes the status ONLY (:144-151)", bool(a4))

    # A5: the per-frame controller dispatch
    a5 = re.search(r"g_MapOverlayHdr\.charaUpdateFuncs\[curNpc->model\."
                   r"charaId\]\(curNpc,", npc_c)
    check("A5 npc_main.c:356 — the controller runs EVERY FRAME "
          "(charaUpdateFuncs dispatch)", bool(a5))

    # A6: HSPTL3's driver fires Lisa control 7 (the corpus reach)
    d = read(os.path.join(DECOMP, "src/maps/map3_s04/map3_s04_2.c"))
    a6 = re.search(r"case 6:\s*\n\s*g_Cutscene_Timer = Q12\(22\.0f\);"
                   r"\s*\n\s*\n\s*Event_CharaAnimCmdExecute\("
                   r"CharaAnimCmd_SetState, &NPC_CHARA\(0\), 7, false\);",
                   d)
    check("A6 map3_s04_2.c:335 — HSPTL3 case 6 fires SetState(NPC0, 7)"
          " (the corpus's ONLY driver-fired Lisa control 7)", bool(a6))


# ------------------------------------------------------------------ B ----
ROW_RE = re.compile(
    r'\{\s*"([^"]+)",\s*(\d+),\s*(\d+),\s*(\d+),\s*ANIM_STATUS\(1,\s*1\),'
    r'\s*(\d+),')


def part_b():
    src = read(os.path.join(REPO, "src", "sh1_anm.c"))
    m = re.search(r"static const Sh1NpcAdvanceRow k_npcAdvance\[\] = \{"
                  r"(.*?)\n\};", src, re.S)
    check("B1 src/sh1_anm.c: the k_npcAdvance table exists", bool(m))
    if not m:
        return
    rows = ROW_RE.findall(m.group(1))
    check("B2 the row is the derivation: Lisa 7 --kf==72--> 20, status 3, "
          "NO seed (the plain-Set site form)",
          rows == [("Lisa", "7", "72", "20", "0")],
          "got %s" % (rows,))
    cite = m.group(1)
    check("B3 the row carries its decomp cites (lisa.c:155-163 + the "
          "5/20 split lisa.c:138-145)",
          "lisa.c:155-163" in cite and "138-145" in cite)
    # B4: the pending-clear on a driver SetState
    check("B4 the driver SetState clears a pending advance "
          "(sh1_anm_npc_set_control_state)",
          re.search(r"g_anmInsts\[k\]\.npcControlState = controlState;"
                    r"\s*\n\s*/\* W207-SEEDADV.*?\*/\s*\n\s*"
                    r"g_anmInsts\[k\]\.npcAdvTo = -1;", src, re.S))
    # B5: the hook runs pre-playback, before the SFX gate
    check("B5 the advance tick runs BEFORE the SFX gate and the playback "
          "(the engine's control-switch-first order, lisa.c:34-36)",
          re.search(r"anm_npc_advance_tick\(inst\);\s*\n\s*"
                    r"anm_npc_sfx_gate\(inst, cut\);", src))
    # B6: the driver-row heuristic stays UNTOUCHED (the row-value seed
    # law at sh1_anm_npc_set_status — corpus-exact for driver rows)
    check("B6 the driver-row seed heuristic is unchanged "
          "(sh1_anm_npc_set_status seeds iff the row carries a start kf)",
          re.search(r"if \(ai->startKeyframeIdx != ANM_NO_VALUE\) \{\s*\n"
                    r"\s*seedTime = ANM_Q12\(\(float\)ai->"
                    r"startKeyframeIdx\);", src))


# ------------------------------------------------------------------ C ----
TRACE_RE = re.compile(
    r"\[anm-trace\] t(\d+) NPC Lisa st=(\d+) time=\s*([0-9.]+) "
    r"kf=\s*(\d+) a=\s*\d+")
ADV_RE = re.compile(r"\[anm-adv\] t(\d+) Lisa: control 7 reached kf 72 -> "
                    r"control 20, status 3 \(the plain Set, no seed\)")
SETSTATE_RE = re.compile(r"\[cutscene\] step 17: NPC0 SetState 8 ")


def part_c():
    if not os.path.isfile(BIN):
        print("[SKIP] C. the runtime A/B (no built binary at %s)" % BIN)
        return
    if not os.path.isfile(GLB) or not os.path.isfile(LISA):
        print("[SKIP] C. the runtime A/B (stage glbs_all/HU0103.glb "
              "(ipd2gltf --rooms HU0103 + glb_dms_embed) and "
              "glbs_chara/LISA.glb (ilm2gltf --chara Lisa) first)")
        return
    tmp = tempfile.mkdtemp(prefix="w207adv_")
    env = dict(os.environ)
    env["FOGPOC_ANM_TRACE"] = "1"
    env["FOGPOC_STEPTRACE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"   # the [cutscene] row prints' own env
    cmd = [BIN, "--glb", GLB, "--chara", LISA, "--cutscene", "HSPTL3",
           "--audio-dump", os.path.join(tmp, "hsptl3.wav"),
           "--audio-seconds", "160"]
    p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, errors="replace", timeout=600)
    out = (p.stdout or "") + (p.stderr or "")
    with open(os.path.join(tmp, "hsptl3.log"), "w") as f:
        f.write(out)
    check("C1 the HSPTL3 walk boots clean (rc=0)", p.returncode == 0,
          "rc=%s" % p.returncode)

    ticks = [(int(t), int(st), float(tm), int(kf))
             for t, st, tm, kf in TRACE_RE.findall(out)]
    check("C2 the Lisa ANM trace is present", len(ticks) > 100,
          "%d trace lines" % len(ticks))

    # C3: the status sequence — the advance lands 9 -> 3 BEFORE step 17
    # (a leading 0 = the pre-walk spawn tick: the instance's zeroed
    # anim state before the first SetState row)
    seq = []
    for _, st, _, _ in ticks:
        if not seq or seq[-1] != st:
            seq.append(st)
    if seq and seq[0] == 0:
        seq = seq[1:]
    check("C3 the status sequence 3 -> 6 -> 7 -> 8 -> 9 -> 3 -> 10 -> 11 "
          "(the advance 9 -> 3 lands between the SetState rows)",
          seq == [3, 6, 7, 8, 9, 3, 10, 11], "got %s" % seq)

    # C4: the advance fires at kf 72 within the engine's own budget
    advs = ADV_RE.findall(out)
    adv_tick = int(advs[0]) if advs else -1
    st9 = next((t for t, st, _, _ in ticks if st == 9), -1)
    st10 = next((t for t, st, _, _ in ticks if st == 10), -1)
    ok = (len(advs) == 1 and st9 >= 0 and adv_tick > st9 and
          adv_tick - st9 <= 90 and st10 > adv_tick)
    check("C4 the advance fires EXACTLY once, at kf 72, within ~80 "
          "ticks of the anim-4 entry (13 kf @ rate 5/s + the blend + the "
          "1-frame dispatch lag), before step 17's SetState 8",
          ok, "st9@%d adv@%s st10@%d (%d advance prints)"
          % (st9, adv_tick, st10, len(advs)))

    # C5: THE NO-SEED PROOF — the entry tick keeps time 72.0, the next
    # tick wraps into the loop range (~2.17); a wrong seed would restart
    # the walk at time 0.000 kf 0
    entry = next(((t, tm, kf) for t, st, tm, kf in ticks
                  if t == adv_tick and st == 3), None)
    nxt = next(((t, tm, kf) for t, st, tm, kf in ticks
                if t == adv_tick + 1 and st == 3), None)
    ok = (entry is not None and nxt is not None and
          abs(entry[1] - 72.0) < 0.01 and entry[2] == 72 and
          0.0 <= nxt[1] < 10.0 and nxt[1] > 1.0)
    check("C5 the NO-SEED law: the entry tick holds time 72.0/kf 72 and "
          "the PlayLoop wraps to ~2.17 (the plain-Set site form — a seed "
          "would restart at time 0.0/kf 0)",
          ok, "entry=%s next=%s" % (entry, nxt))

    # C6: the step-17 row still lands (no walk regression)
    check("C6 step 17's SetState 8 still fires after the advance",
          bool(SETSTATE_RE.search(out)))


# ------------------------------------------------------------------ D ----
def part_d():
    """the puppet-nurse census pin — the corpus-unreachable verdict."""
    # D1: no DMS roster entry resolves to PuppetNurse/PuppetDoctor
    import struct
    names = {
        "HERO": "Harry", "CHRY": "Cheryl", "SRL": "Cheryl",
        "CYBL": "Cybil", "ALES": "GhostChildAlessa", "AR": "Alessa",
        "ARSI": "Alessa", "ARIS": "Alessa", "LISA": "Lisa",
        "BLS": "BloodyLisa",
    }
    staged = set()
    anim_dir = os.path.join(REPO, "input", "anim")
    for f in sorted(os.listdir(anim_dir)):
        if not f.endswith(".DMS"):
            continue
        b = open(os.path.join(anim_dir, f), "rb").read()
        chrN = b[1]
        ceOff = struct.unpack("<I", b[24:28])[0]
        for i in range(chrN):
            nm = b[ceOff + 16 * i + 4:ceOff + 16 * i + 8].decode(
                "ascii", "replace")
            staged.add(names.get(nm, nm))
    ok = not ({"PuppetNurse", "PuppetDoctor", "PRS", "PRSD"} & staged)
    check("D1 no DMS roster stages PuppetNurse/PuppetDoctor (the "
          "corpus-unreachable pin — the nurse auto-advance rows are "
          "report-only, puppet_nurse.c:392-396/:419-423/:627-631/:677-690/"
          ":1182-1186)", ok, "staged: %s" % sorted(staged))
    # D2: no driver spawn/load row names them either
    sem = os.path.join(REPO, "tools", "driver_semantics.json")
    if os.path.isfile(sem):
        doc = json.load(open(sem))
        blob = json.dumps(doc)
        check("D2 no driver Chara_Load/Chara_Spawn row stages the "
              "puppets (driver_semantics.json)",
              "PuppetNurse" not in blob and "PuppetDoctor" not in blob)
    # D3: the puppet spawns are the static map tables (gameplay-only)
    mdt = os.path.join(REPO, "tools", "map_data_table.json")
    if os.path.isfile(mdt):
        doc = json.load(open(mdt))
        ov = doc.get("overlays", {})
        have = [k for k, v in ov.items()
                if isinstance(v, dict) and
                any("PuppetNurse" in str(x) or "PuppetDoctor" in str(x)
                    for x in (v.get("charaGroupIds", []) +
                              [s.get("charaIdEffective", "")
                               for s in v.get("charaSpawns", [])]))]
        check("D3 the puppets live ONLY in the static gameplay spawn "
              "tables (MAP3_S03/S04/S05 — never a cutscene walk)",
              set(have) <= {"MAP3_S03", "MAP3_S04", "MAP3_S05"},
              "overlays: %s" % have)


def main():
    part_a()
    part_b()
    part_c()
    part_d()
    print("%s: %d failure(s)" % ("PASS" if not fails else "FAIL",
                                 len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
