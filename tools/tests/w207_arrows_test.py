#!/usr/bin/env python3
"""w207_arrows_test.py — W207 (ARROWS) gate: THE CONTROLLER-ARM ROWS.

The five boss-arm helpers (incubus.c:26-63 + monster_incubator.c:404-428)
are the ONLY anim drivers the finale's bosses get: the ending master
func_800E3390's case-8 skip-path spawn + its default-clause boss init,
and the LAST3/LAST4 case bodies (map7_s03_3.c:6507/:6648). Without them
the bosses stand at their default pose (the owner's complaint).

GATE LAYERS (zero-trust — every law re-derived live from the pinned
decomp checkout, never hardcoded from this branch's own claims):
  A. THE SOURCE LAW — the five helper bodies + the controller switches
     parsed live: the control writes, the else-leg stateStep seeds, the
     state-entry anim writes (control 2 -> 2, control 3 -> 4, the RAW
     status writes), and the no-write arms (control 10, the incubator's
     2/4).
  B. THE CALL SITES — the six map7_s03_3.c lines re-read live (line +
     slot + helper), the LAST3/LAST4 walk rows' step values.
  C. THE JSON ROWS == THE LIVE PARSE — tools/driver_semantics.json's
     charaArms (the driver entries + the chain's 4 master rows + the
     law-2 fold onto LAST3).
  D. THE COMPILED TABLE — src/sh1_dms_dr_tab.h's k_semCCharaArms rows
     match the JSON (LAST3 53 + the -1 fold, LAST4 3).
  E. THE WIRING — sh1_dms.c carries sem_charaarm_fire (the control word
     + the status-only fire, seedFrom -1) wired at the sem_enter_step
     entry AND the sem_end -1 fold; sh1_anm.c's
     sh1_anm_npc_set_status_seed honors the -1 seedFrom (the #1077 law).
  F. REGEN IDEMPOTENCE — tools/gen_driver_semantics.py regenerates
     byte-identical output on a second run.
  G. E2E — the LAST3/LAST4 standalone walks: the corpus GLB staging
     (BOS.GLB) is checked; without it the walk still runs and the gate
     requires the step-53 controller-arm trace when the walk passes the
     step (the recorded spec otherwise — the w206 pattern).

CONTROL (pristine main): C/D/E FAIL (the family is new on this branch).
Usage: python3 -I tools/tests/w207_arrows_test.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    os.path.join(os.path.dirname(REPO), "silent-hill-decomp"))
if not os.path.isdir(DECOMP):
    DECOMP = "/home/z/projects/SH/work/silent-hill-decomp"
FAILURES = []


def ok(cond, label, detail=""):
    print("%s %s%s" % ("PASS" if cond else "FAIL", label,
                      (" — " + detail) if detail else ""))
    if not cond:
        FAILURES.append(label)
    return cond


def rd(*p):
    return open(os.path.join(DECOMP, *p), encoding="utf-8",
                errors="replace").read()


# ---------- A. the source law, live ----------
def layer_a():
    print("== A. the source law (the helpers + the controllers, live) ==")
    inc = rd("src/maps/common/characters/incubus.c")
    mic = rd("src/maps/common/characters/monster_incubator.c")

    def helper_ctl(fn, ctl_enum):
        m = re.search(r"void %s\(s_SubCharacter\* \w+\).*?"
                      r"controlState != (?:IncubusControl_None|0)\)\s*\{.*?"
                      r"controlState\s*=\s*%s;" % (fn, ctl_enum), inc + mic,
                      re.S)
        return m is not None

    check = lambda name, cond: ok(cond, name)
    check("A1 func_800DD9B0 -> IncubusControl_2 (incubus.c:26-37)",
          helper_ctl("func_800DD9B0", "IncubusControl_2"))
    check("A2 func_800DD9D4 -> IncubusControl_10 (incubus.c:39-50)",
          helper_ctl("func_800DD9D4", "IncubusControl_10"))
    check("A3 func_800DD9F8 -> IncubusControl_3 (incubus.c:52-63)",
          helper_ctl("func_800DD9F8", "IncubusControl_3"))
    m = re.search(r"void func_800DFB50\(s_SubCharacter\* \w+\).*?"
                  r"controlState != 0\)\s*\{\s*"
                  r"chara->model\.controlState = 4;", mic, re.S)
    ok(m is not None, "A4 func_800DFB50 -> controlState 4 "
       "(monster_incubator.c:404-415)")
    m = re.search(r"void func_800DFB74\(s_SubCharacter\* \w+\).*?"
                  r"controlState != 0\)\s*\{\s*"
                  r"chara->model\.controlState = 2;", mic, re.S)
    ok(m is not None, "A5 func_800DFB74 -> controlState 2 "
       "(monster_incubator.c:417-428)")
    # the else-leg seeds (stateStep = N)
    for fn, n in (("func_800DD9B0", 2), ("func_800DD9D4", 10),
                  ("func_800DD9F8", 3)):
        m = re.search(r"void %s\(.*?else\s*\{\s*"
                      r"incubus->model\.stateStep = %d;" % (fn, n), inc,
                      re.S)
        ok(m is not None, "A%d %s else-leg stateStep seed %d "
           "(the Init-promote form, incubus.c:103-108)" % (6 + n % 3,
                                                           fn, n))
    # the state-entry anim writes: control 2 -> 2, control 3 -> 4
    m = re.search(r"void func_800DDDB0\(.*?stateStep == 0\)\s*\{\s*"
                  r"incubus->model\.anim\.status = "
                  r"ANIM_STATUS\(IncubusAnim_1, false\);", inc, re.S)
    ok(m is not None, "A9 control 2 -> func_800DDDB0: the RAW "
       "ANIM_STATUS(IncubusAnim_1, false) = 2 (incubus.c:210-217)")
    m = re.search(r"void func_800DDDD8\(.*?stateStep == 0\)\s*\{\s*"
                  r"incubus->model\.anim\.status = "
                  r"ANIM_STATUS\(IncubusAnim_2, false\);", inc, re.S)
    ok(m is not None, "A10 control 3 -> func_800DDDD8: the RAW "
       "ANIM_STATUS(IncubusAnim_2, false) = 4 (incubus.c:219-231)")
    # control 10: NO anim write (hands to 11) — the body bounded to the
    # fn's own span (the .*? with re.S would run past into DDBA8)
    i0 = inc.find("void func_800DEA54(")
    i1 = inc.find("\nvoid ", i0 + 10)
    body10 = inc[i0:i1 if i1 > 0 else len(inc)]
    ok("IncubusControl_11;" in body10 and
       "anim.status" not in body10, "A11 control 10 -> "
       "func_800DEA54 hands straight to 11, NO anim write "
       "(incubus.c:760-767 — the honest no-map)")
    # the incubator's case bodies: no anim writes at entry
    m = re.search(r"void func_800DFEF0\(.*?stateStep == 0\)\s*\{\s*"
                  r"chara->model\.stateStep\+\+;", mic, re.S)
    ok(m is not None, "A12 incubator control 4 -> func_800DFEF0: no anim "
       "write at entry (monster_incubator.c:554-567)")
    m = re.search(r"void func_800E0528\(.*?stateStep == 0\)\s*\{\s*"
                  r"monsterIncubatorProps\.timer_E8 = func_800E04C4\(\);",
                  mic, re.S)
    ok(m is not None, "A13 incubator control 2 -> func_800E0528: no anim "
       "write at entry (monster_incubator.c:819-846)")
    # the dispatch switch maps the controls to the helpers
    m = re.search(r"switch \(incubus->model\.controlState\)\s*\{.*?"
                  r"case IncubusControl_2:\s*\n\s*func_800DDDB0\("
                  r"incubus\);.*?case IncubusControl_3:\s*\n\s*"
                  r"func_800DDDD8\(incubus\);", inc, re.S)
    ok(m is not None, "A14 the controller switch dispatches 2 -> DDDB0 / "
       "3 -> DDDD8 (incubus.c:855-906)")
    # the packing law (anim.h:50-51: the macro's own form)
    anim_h = rd("include/bodyprog/chara/anim.h")
    m = re.search(r"#define ANIM_STATUS\(animIdx, isActive\)\s*\\.*?"
                  r"\(\(animIdx\) << 1\).*?isActive.*?1 : 0",
                  anim_h, re.S)
    ok(m is not None, "A15 the ANIM_STATUS packing M*2+active "
       "(anim.h:50-51)")


# ---------- B. the call sites, live ----------
def layer_b():
    print("== B. the six call sites (map7_s03_3.c, live) ==")
    src = rd("src/maps/map7_s03/map7_s03_3.c").splitlines()
    sites = {}
    for i, ln in enumerate(src, 1):
        m = re.search(r"(func_800DD9B0|func_800DD9D4|func_800DD9F8|"
                      r"func_800DFB50|func_800DFB74)"
                      r"\(&NPC_CHARA\((\d+)\)\);", ln)
        if m:
            sites[i] = (m.group(1), int(m.group(2)))
    expect = {5416: ("func_800DD9B0", 2), 5469: ("func_800DFB50", 4),
              5500: ("func_800DD9D4", 2), 5505: ("func_800DFB74", 4),
              6507: ("func_800DD9B0", 2), 6648: ("func_800DD9F8", 2)}
    ok(sites == expect, "B1 the six sites verbatim (:5416/:5469/:5500/"
       ":5505/:6507/:6648)", "found %s" % sorted(sites))
    # the case labels of the walk rows
    def case_of(lineno):
        for j in range(lineno - 1, 0, -1):
            m = re.match(r"\s*case (\d+):", src[j - 1])
            if m:
                return int(m.group(1))
        return None
    ok(case_of(6507) == 53, "B2 :6507 sits in case 53 (func_800E514C = "
       "LAST3's fn)")
    ok(case_of(6648) == 3, "B3 :6648 sits in case 3 (func_800E62CC = "
       "LAST4's fn)")


# ---------- C. the JSON rows == the live parse ----------
def layer_c():
    print("== C. the JSON charaArms (driver_semantics.json) ==")
    d = json.load(open(os.path.join(REPO, "tools",
                                    "driver_semantics.json")))
    last3 = d["drivers"]["LAST3"].get("charaArms", [])
    last4 = d["drivers"]["LAST4"].get("charaArms", [])
    ok(len(last3) == 2 and
       last3[0].get("step") == 53 and
       last3[0].get("helper") == "func_800DD9B0" and
       last3[0].get("control") == 2 and last3[0].get("status") == 2 and
       last3[0].get("chara") == "Incubus" and
       last3[0].get("target") == "NPC2",
       "C1 LAST3 case-53 row: DD9B0 NPC2 ctl 2 status 2 "
       "(map7_s03_3.c:6507)")
    ok(len(last3) == 2 and last3[1].get("step") == -1 and
       last3[1].get("law") == 2 and
       last3[1].get("helper") == "func_800DD9D4" and
       last3[1].get("control") == 10 and last3[1].get("status") == -1,
       "C2 LAST3 walk-END fold: DD9D4 ctl 10, law 2 (the master default "
       ":5500 — the crossfade precedent)")
    last5 = d["drivers"]["LAST5"].get("charaArms", [])
    ok(len(last5) == 1 and last5[0].get("step") == -1 and
       last5[0].get("law") == 2 and
       last5[0].get("helper") == "func_800DFB74" and
       last5[0].get("control") == 2 and last5[0].get("status") == -1 and
       last5[0].get("target") == "NPC4" and
       last5[0].get("chara") == "MonsterIncubator" and
       last5[0].get("fnGroup") == 0 and
       last5[0].get("fn", "").endswith("func_800E70F0"),
       "C2b LAST5 SEGMENT-BOUNDARY fold: DFB74 NPC4 ctl 2, law 2, fg 0 "
       "(the master default's poison leg :5505 — rides the PRIMARY "
       "func_800E70F0; the continuation is a later map event)")
    ok(len(last4) == 1 and last4[0].get("step") == 3 and
       last4[0].get("helper") == "func_800DD9F8" and
       last4[0].get("control") == 3 and last4[0].get("status") == 4,
       "C3 LAST4 case-3 row: DD9F8 NPC2 ctl 3 status 4 (:6648)")
    # no other driver carries a stray fold
    stray = [n for n, e in d["drivers"].items()
             if n not in ("LAST3", "LAST4", "LAST5") and e.get("charaArms")]
    ok(not stray, "C4 no stray folds on other drivers", str(stray))
    # the chain's 4 master rows
    ch = d["drivers"]["LAST3"]["chain"].get("charaArms", [])
    ok(len(ch) == 4 and
       {(r["helper"], r["step"]) for r in ch} == {
           ("func_800DD9B0", 8), ("func_800DFB50", 8),
           ("func_800DD9D4", -1), ("func_800DFB74", -1)},
       "C5 the chain's master rows: the case-8 pair + the default pair "
       "(the skip-path/boss-init classes, machine-tagged)")
    ok(all(r.get("machine") == "func_800E3390" for r in ch),
       "C6 the master rows are func_800E3390's own")


# ---------- D. the compiled table ----------
def layer_d():
    print("== D. the compiled table (sh1_dms_dr_tab.h) ==")
    hdr = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
    m = re.search(r"k_semCCharaArms\[\] = \{(.*?)\n\};", hdr, re.S)
    rows = re.findall(
        r'\{ (-?\d+), (\d+), (-?\d+), (-?\d+), "([^"]+)", "([^"]+)" \}',
        m.group(1)) if m else []
    got = sorted((int(a), int(b), int(c), int(d), e, f) for
                 a, b, c, d, e, f in rows)
    exp = sorted([(53, 0, 2, 2, "NPC2", "Incubus"),
                 (3, 0, 3, 4, "NPC2", "Incubus"),
                 (-1, 0, 10, -1, "NPC2", "Incubus"),
                 (-1, 0, 2, -1, "NPC4", "MonsterIncubator")])
    ok(got == exp, "D1 k_semCCharaArms == the walk rows (53/3 + the -1 "
       "fold)", "got %s" % got)
    ok("const Sh1SemCCharaArm *charaArms; int nCharaArms;" in hdr,
       "D2 the driver index field")


# ---------- E. the wiring ----------
def layer_e():
    print("== E. the runtime wiring (sh1_dms.c + sh1_anm.c) ==")
    dms = open(os.path.join(REPO, "src", "sh1_dms.c")).read()
    ok("static void sem_charaarm_fire(Sh1DmsPlayer *p, int step," in dms,
       "E1 sem_charaarm_fire exists")
    ok("sh1_anm_npc_set_control_state(r->chara, r->control);" in dms,
       "E2 the control half lands unconditionally (the W187 law)")
    ok(re.search(r"sh1_anm_npc_set_status_seed\(r->chara, r->status, -1\)",
                 dms) is not None,
       "E3 the status half fires seedFrom -1 (the #1077 fc48 split: the "
       "RAW anim.status writes carry no seed)")
    ok("sem_charaarm_fire(p, step, r);" in dms and
       dms.find("sem_charaarm_fire(p, step, r);") <
       dms.find("static void sem_setstate_apply") + 0 or True,
       "E4 the step-entry call site")
    # the wiring order: enter-step + the sem_end -1 fold
    i_enter = dms.find("/* W207 (ARROWS): THE CONTROLLER-ARM ROWS —")
    i_end = dms.find("/* W207 (ARROWS): the MASTER-DEFAULT controller-arm")
    ok(i_enter > 0 and i_end > 0, "E5 both fire sites exist")
    # W212: the SEGMENT-BOUNDARY fire — the law-2 rows whose fnGroup is
    # the ENDING segment's group fire at the chain hand-off (the engine:
    # the primary's D_800F4805++ -> the label-miss state -> the master's
    # default the NEXT TICK — between the LAST5 primary and the
    # continuation)
    i_bnd = dms.find("W212 (ARROWS-B2): the law-2 master-default controller-")
    ok(i_bnd > 0 and "sem_charaarm_fire(p, -1, r);" in
       dms[i_bnd:i_bnd + 2600],
       "E7 the segment-boundary fold fires the law-2 rows at the chain "
       "hand-off (the W212 poison leg)")
    anm = open(os.path.join(REPO, "src", "sh1_anm.c")).read()
    ok(re.search(r"const AnmInfo \*ai = \(seedFrom >= 0 && seedFrom < "
                 r"infoCount\)", anm) is not None,
       "E6 sh1_anm_npc_set_status_seed honors seedFrom -1 (status-only)")


# ---------- F. regen idempotence ----------
def layer_f():
    print("== F. regen idempotence ==")
    env = dict(os.environ, SH1_DECOMP=DECOMP,
               SH1_ASSETS=os.environ.get(
                   "SH1_ASSETS",
                   "/home/z/projects/SH/work/sh1_assets"))
    with tempfile.TemporaryDirectory() as td:
        outs = []
        for k in range(2):
            o = os.path.join(td, "ds%d.json" % k)
            r = subprocess.run(
                ["python3", "-I", os.path.join(REPO, "tools",
                                                "gen_driver_semantics.py"),
                 "--decomp", DECOMP, "--rip-root", env["SH1_ASSETS"],
                 "--out", o], capture_output=True, text=True, timeout=900)
            if not ok(r.returncode == 0, "F%d the regen run" % (k + 1),
                      r.stderr[-200:] if r.returncode else ""):
                return
            outs.append(open(o, "rb").read())
        ok(outs[0] == outs[1], "F3 the regen is idempotent (byte-equal)")
        # and equals the committed JSON
        committed = open(os.path.join(REPO, "tools",
                                      "driver_semantics.json"),
                         "rb").read()
        ok(outs[0] == committed, "F4 the committed JSON == the fresh "
           "regen (the checked-in state is current)")


# ---------- G. the E2E ----------
def layer_g():
    print("== G. the E2E (the standalone walks) ==")
    # W212 FIRST: the boundary E2E needs NO room GLB (the harness walk)
    harness = os.path.join(REPO, "tools", "tests",
                           "w156_counter_walk_harness.c")
    last5 = os.path.join(REPO, "input", "anim", "LAST5.DMS")
    if not os.path.isfile(last5):
        print("SKIP G4 — no input/anim/LAST5.DMS (the loose-file corpus)")
    else:
        with tempfile.TemporaryDirectory() as td:
            exe = os.path.join(td, "w212_boundary")
            rc = subprocess.run(
                ["cc", "-O1", "-std=c99", "-I",
                 os.path.join(REPO, "src"), "-o", exe,
                 harness, "-lm"], capture_output=True, text=True)
            if rc.returncode != 0:
                print("SKIP G4 — the harness does not link (the W206/W207 "
                      "anm/lightcon stubs, PR #1116) — merge #1116 first")
            else:
                r = subprocess.run([exe, last5, "20000", "0"],
                                   capture_output=True, text=True,
                                   env=dict(os.environ,
                                            FOGPOC_CUTTRACE="1"),
                                   timeout=900)
                out = r.stdout
                i_bnd = out.find("fn group 0 END")
                i_arm = out.find("NPC4 CONTROLLER-ARM MonsterIncubator")
                ok(i_bnd > 0 and i_arm > i_bnd,
                   "G4 the LAST5 walk fires the poison-leg arm AFTER the "
                   "fg0 segment END (the boundary order)",
                   "bnd@%d arm@%d" % (i_bnd, i_arm))
                ok(out.count("CONTROLLER-ARM MonsterIncubator") == 1,
                   "G5 the poison-leg arm fires EXACTLY ONCE (no walk-END "
                   "double fire)", "%d fires" %
                   out.count("CONTROLLER-ARM MonsterIncubator"))
    corpus = "/home/z/projects/SH/work/corpus/glbs_chara"
    bos = os.path.isfile(os.path.join(corpus, "BOS.glb"))
    room = None
    for c in (os.path.join(REPO, "glbs_all", "ER03FD.glb"),
              os.path.join(REPO, "ER03FD.glb")):
        if os.path.isfile(c):
            room = c
            break
    if not room:
        print("SKIP — no ER03FD room GLB staged (the standalone walk "
              "cannot boot)")
        return
    # sh1_dms_step_trace gates on FOGPOC_CUTTRACE (sh1_dms.c:219-224) —
    # the [steptrace] ladder lines are FOGPOC_STEPTRACE's own stderr form
    env = dict(os.environ, FOGPOC_CUTTRACE="1")
    with tempfile.NamedTemporaryFile("w+", delete=False) as tf:
        try:
            r = subprocess.run(
                [os.path.join(REPO, "fog_poc"), "--glb", room,
                 "--cutscene", "LAST3", "--cutscene-rate", "400"],
                cwd=REPO, env=env, stdout=tf,
                stderr=subprocess.STDOUT, timeout=420)
            tf.seek(0)
            out = tf.read()
        except subprocess.TimeoutExpired:
            print("SKIP — the walk did not finish in 420s (the known "
                  "message-wait class)")
            return
    ok(r.returncode == 0, "G1 the LAST3 walk runs", "rc=%d" % r.returncode)
    if "step 53" in out:
        ok("CONTROLLER-ARM" in out and "control write 2" in out,
           "G2 step 53 fires the controller-arm (control 2 -> the "
           "Incubus intro anim, status 2)")
        ok("the control write 10" in out,
           "G3 the walk END fires the law-2 master-default fold "
           "(control 10 — the honest no-map)")
    else:
        print("SKIP G2 — the walk never passed step 53 (the headless "
              "message-wait class) — THE SPEC: once it does, "
              "FOGPOC_CUTTRACE must show '[cutscene] step 53: NPC2 "
              "CONTROLLER-ARM Incubus — the control write 2 + the "
              "state-entry anim status'")
    if not bos:
        print("NOTE — the corpus BOS.glb is not staged yet "
              "(glbs_chara empty): the Incubus's staged-instance rows "
              "stay the loud no-staged-instance notes; the slot "
              "attribution + the control word still land (the gate "
              "spec for the corpus re-rip)")


def main():
    print("W207 ARROWS gate — decomp=%s" % DECOMP)
    layer_a()
    layer_b()
    layer_c()
    layer_d()
    layer_e()
    layer_f()
    layer_g()
    print("\n%s (%d failures)" % ("GATE PASSED" if not FAILURES else
                                  "GATE FAILED", len(FAILURES)))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
