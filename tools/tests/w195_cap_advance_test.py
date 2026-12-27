#!/usr/bin/env python3
"""w195_cap_advance_test.py — W195-UFO5: THE CAP-ADVANCE FAMILY GATE.

THE BLOCK (the W188 census, RC-4 + the never-END): UFO5 (room RSU01FF,
2736/624 = 4.38x — the "capped-timer spins", steps 11/10/2/15/21 frozen
@30.00 x468+302+302+253+241 ~= 66% of the walk spinning at the cap) +
OPEN (room THRFF03, 599/603 0.99x — pacing fine, termination broken: the
NOT_ENDED marker + the "phase-99 post-END loop").

THE LAWS (re-derived line-by-line against the decomp ae9ba34f3):
  A. UFO5's fn-group chain is FLAG-GATED, never sequential. The W181
     compile mapped driver_semantics.json's "event-chain" dispatch onto
     disp 0 (sequential), so the walk chained fn0 -> fn1 -> fn2
     unconditionally. The engine's hand-off:
       * fn1 (func_800D0500, the UFO-ending slideshow) boots through
         MAP_EVENTS[10] — EventTriggerType_Tick GATED on requiredFlag
         EventFlag_469 (map6_s02/map_events.c:93-101); the flag is set
         at map6_s02_2.c:415-421 ONLY under the four UFO-sighting flags
         456-459 (set by UFO1-4's own default clauses: map1_s03.c:1566,
         map4_s05.c:470, map5_s01.c:1029, map6_s01_2.c:843);
       * fn2 (func_800D32D0, the aftermath) boots through MAP_EVENTS[8]
         — requiredFlag EventFlag_588, set ONLY at fn1's own end
         (map6_s02_2.c:953-956);
       * Event_Update SKIPS an event whose requiredFlag is unset
         (events_main.c:80-83) and dispatches Tick events every tick
         otherwise (:98-104).
     The headless replay holds every savegame flag FALSE (the W127
     standing law — the same law that keeps UFO5's own case-10 10->12
     jump dead and walks the engine's else branch 10 -> 11,
     map6_s02_2.c:509-521), so the engine's flags-false replay walks
     fn0 ONLY — the emulator's own measured reference
     (driver_cadence.json UFO5.0: 624 ticks, steps {2..11, -1}, no
     12/13). The chained walk measured 2736 ticks = 4.38x: fn1 carries
     NO timer rows, so the timer parked at fn0's step-6 cap 30.0
     (Event_CutsceneTimerAdvance Q12(40), [Q12(0), Q12(30)], clamp,
     autoAdvance — map6_s02_2.c:469) through the whole slideshow: the
     census's "capped-timer spins".
     THE FIX: dispatch class 2 ("event-chain") = the event-class END
     (never auto-follow) + the flag-gate reason on the trace — in BOTH
     arm paths (the compiled k_semCDisp + the GLB embed's per-group
     "dispatch" field).
  B. OPEN's sub-machine (the W95 no-semantics walk, s_openDriver) never
     stood down after its END. The engine's exit law: the default clause
     (map0_s00_2.c:196-215) runs `g_Cutscene_Timer = NO_VALUE; ...
     SysWork_StateSetNext(SysState_Gameplay)` ONCE — the SysWork state
     hand-back ends SysState_EventCallback (whose Update dispatches the
     map event fn EVERY tick, game_sys_states.c:805-813), so the map
     event fn NEVER TICKS AGAIN (the W143 stand-down the semantics walk
     already carries at its top). The sub-machine kept latching phase
     99 every window tick (the census's "phase-99 post-END loop" — the
     dump window measured 185 post-END cuttrace rows over a 26-s window
     on the pre-fix binary) and its END print did not carry the census's
     canonical marker form ("the DEFAULT clause — the cutscene END") —
     the NOT_ENDED census row for a walk that completes at 599 ticks
     (the engine's own 603, driver_cadence.json OPEN.0).
     THE FIX: the W143 stand-down at sh1_dms_player_step's top (the
     driver-form walk with the sub-machine only — the tab/GLB legacy
     forms keep their documented post-end ticking) + the canonical END
     marker on both END variants (the natural default clause + the SKIP
     path).

CHECKS (all must pass):
 1. THE DATA — driver_semantics.json's UFO5 fnGroups: 3 groups, all
    "event-chain", the chainLink flags 469/588/588 + the handoff cites;
    the compiled k_semCDisp slice at the UFO5 row = {2,2,2}; the
    generator maps "event-chain" -> 2.
 2. THE REGEN — tools/gen_cutscene_drivers.py regenerates
    src/sh1_dms_dr_tab.h byte-identically (idempotent).
 3. THE DECOMP — the law's own sites, probed in $SH1_DECOMP: the
    MAP_EVENTS rows (map_events.c), the flag-set/branch sites
    (map6_s02_2.c), Event_Update's requiredFlag skip + Tick dispatch
    (events_main.c), OPEN's default clause (map0_s00_2.c), the
    EventCallback dispatch (game_sys_states.c). SKIPs loudly when the
    decomp root is absent.
 4. THE UFO5 WALK (the harness, the compiled-table path): fn group 0
    ONLY, the pacing inside [0.75, 1.25]x of the engine's 624, the
    steps exclude 12/13 (the flags-false else path), the event-chain
    reason + the canonical END marker + the default clause's
    else-branch sfx rows (SD_Call(1611) + Sd_SfxStop(1467),
    map6_s02_2.c:566-567) on the trace.
 5. THE OPEN WALK (the harness): the canonical END marker (the natural
    + the SKIP variants), the pacing inside band of 603, and the W143
    stand-down — ZERO post-END steptrace/cuttrace rows over 100+ driven
    past-END ticks, the timer frozen (the harness's PAST rows).
 6. THE EMBED PATH (E2E, the real binary; needs a staged RSU01FF room
    GLB under $W195_GLBS, glbs_tmp/ or glbs_all/ — the census recipe's
    staging; SKIPs loudly otherwise): the walk arms from the ROOM GLB
    embed, ends at fn group 0's own END with the flag-gate reason, the
    flag-gated BGM rows (Track41/Track5) correctly never fire, the
    canonical END marker prints, and the dump window's post-END
    cuttrace churn is ZERO.

Usage: python3 -I tools/tests/w195_cap_advance_test.py [--bin BIN]
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("W195_BIN", os.path.join(REPO, "fog_poc"))
DEC = os.environ.get(
    "SH1_DECOMP",
    "/home/z/my-project/repos/decomp"
    if os.path.isdir("/home/z/my-project/repos/decomp") else "")

fails = []
passes = 0


def check(name, ok, note=""):
    global passes
    passes += 1
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)
    return ok


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, cwd=REPO)
    r.stdout = (r.stdout or b"").decode("utf-8", "replace")
    r.stderr = (r.stderr or b"").decode("utf-8", "replace")
    return r


# ---- 1. THE DATA ----------------------------------------------------------
sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json")))
u5 = sem["drivers"]["UFO5"]
fg = u5["fnGroups"]
check("the data: UFO5 carries 3 fn groups, all dispatch=event-chain",
      [g.get("dispatch") for g in fg] == ["event-chain"] * 3,
      str([g.get("dispatch") for g in fg]))
check("the data: the chainLink flags are 469 (fn0->fn1) + 588 (fn1->fn2 "
      "+ fn2's enteredBy) with the MAP_EVENTS handoff cites",
      fg[0]["chainLink"].get("flag") == "EventFlag_469"
      and "MAP_EVENTS[10]" in fg[0]["chainLink"].get("handoffCite", "")
      and fg[1]["chainLink"].get("flag") == "EventFlag_588"
      and "MAP_EVENTS[8]" in fg[1]["chainLink"].get("handoffCite", "")
      and fg[2]["chainLink"].get("flag") == "EventFlag_588")

# the compiled table: the k_semCDisp slice at the UFO5 row
tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
pool_m = re.search(r"static const int8_t k_semCDisp\[\] = \{(.*?)\};",
                   tab, re.S)
pool = [int(x) for x in re.findall(r"-?\d+", pool_m.group(1))]
row_m = re.search(r'\{ "UFO5", k_semCDisp \+ (\d+), (\d+),', tab)
check("the compiled table: the UFO5 row points at a 3-group disp slice",
      row_m is not None and int(row_m.group(2)) == 3,
      "row: %s" % (row_m.group(0) if row_m else "not found"))
off, ng = int(row_m.group(1)), int(row_m.group(2))
check("the compiled table: UFO5's disp slice == {2,2,2} (the event-chain "
      "class; was {0,0,0} = the W181 sequential over-walk)",
      pool[off:off + ng] == [2, 2, 2], "got %s" % pool[off:off + ng])
check("the compiled table: the pool's terminator follows (the -1)",
      pool[off + ng] == -1)

gen = open(os.path.join(REPO, "tools", "gen_cutscene_drivers.py")).read()
check("the generator maps event->1, event-chain->2, else 0",
      re.search(r'1 if d == "event"\s*\n\s*else 2 if d == '
                r'"event-chain" else 0', gen) is not None)

# ---- 2. THE REGEN ----------------------------------------------------------
before = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
r = sh(["python3", "tools/gen_cutscene_drivers.py"])
after = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h")).read()
check("the regen: gen_cutscene_drivers.py is idempotent (byte-identical, "
      "the table was REGENERATED, never hand-edited)",
      r.returncode == 0 and before == after,
      (r.stderr or "").strip()[-200:])

# ---- 3. THE DECOMP ---------------------------------------------------------
if not (DEC and os.path.isdir(DEC)):
    print("[SKIP] 3 the decomp law probes (no $SH1_DECOMP root)")
else:
    def dec_read(*parts):
        return open(os.path.join(DEC, *parts), encoding="utf-8",
                    errors="replace").read()

    me = dec_read("src", "maps", "map6_s02", "map_events.c")
    check("the decomp: MAP_EVENTS[10] gates the slideshow fn on "
          "requiredFlag 469, Tick -> eventParam 5 (func_800D0500)",
          re.search(r"// \[10\]\s*\{\s*\.requiredFlag = EventFlag_469,"
                    r"\s*\.triggerType\s*= EventTriggerType_Tick,"
                    r"[\s\S]{0,200}?\.eventParam\s+= 5, // `func_800D0500`",
                    me) is not None)
    check("the decomp: MAP_EVENTS[8] gates the aftermath fn on "
          "requiredFlag 588, Tick -> eventParam 6 (func_800D32D0)",
          re.search(r"// \[8\]\s*\{\s*\.requiredFlag = EventFlag_588,"
                    r"\s*\.triggerType\s*= EventTriggerType_Tick,"
                    r"[\s\S]{0,200}?\.eventParam\s+= 6, // `func_800D32D0`",
                    me) is not None)
    check("the decomp: MAP_EVENTS[9] is the channeling-stone boot "
          "(TouchAabb + Item -> eventParam 4 = func_800CFC34, UFO5's "
          "own fn0)",
          re.search(r"// \[9\]\s*\{\s*\.completeFlag = EventFlag_460,"
                    r"[\s\S]{0,300}?requiredItemId\s+= "
                    r"InvItemId_ChannelingStone,[\s\S]{0,200}?"
                    r"\.eventParam\s+= 4, // `func_800CFC34`", me)
          is not None)

    m62 = dec_read("src", "maps", "map6_s02", "map6_s02_2.c")
    check("the decomp: fn0's case 0 sets flag 469 ONLY under the four "
          "sighting flags 456-459 (map6_s02_2.c:416-420)",
          re.search(r"if \(Savegame_EventFlagGet\(EventFlag_456\) && "
                    r"Savegame_EventFlagGet\(EventFlag_457\) &&\s*"
                    r"Savegame_EventFlagGet\(EventFlag_458\) && "
                    r"Savegame_EventFlagGet\(EventFlag_459\)\)\s*\{\s*"
                    r"Savegame_EventFlagSet\(EventFlag_469\);", m62)
          is not None)
    check("the decomp: fn0's case 10 branches on flag 469 — 12 (the "
          "slideshow head) vs 11 (the flags-false else, "
          "map6_s02_2.c:509-521)",
          re.search(r"case 10:\s*if \(D_800D3C8C > Q12\(8\.0f\)\)\s*\{\s*"
                    r"if \(Savegame_EventFlagGet\(EventFlag_469\)\)\s*\{\s*"
                    r"SysWork_StateStepSet\(0, 12\);\s*\}\s*else\s*\{\s*"
                    r"SysWork_StateStepSet\(0, 11\);", m62) is not None)
    check("the decomp: fn1's end sets flag 588 (the aftermath's gate, "
          "map6_s02_2.c:953-956)",
          re.search(r"case ScreenFadeState_FadeOutComplete:\s*"
                    r"Savegame_EventFlagSet\(EventFlag_588\);\s*"
                    r"SysWork_StateSetNext\(SysState_Gameplay\);", m62)
          is not None)
    check("the decomp: fn0's step-6 timer row — the [0,30] rate-40 "
          "advance with clamp+autoAdvance (the cap the chained walk "
          "spun at, map6_s02_2.c:469)",
          re.search(r"case 6:\s*Event_CutsceneTimerAdvance"
                    r"\(&g_Cutscene_Timer, Q12\(40\.0f\), Q12\(0\.0f\), "
                    r"Q12\(30\.0f\), true, true\);", m62) is not None)

    em = dec_read("src", "bodyprog", "events", "events_main.c")
    check("the decomp: Event_Update SKIPS an event whose requiredFlag "
          "is unset (events_main.c:80-83) — the flags-false law's own "
          "gate",
          re.search(r"if \(requiredFlag != EventFlag_None &&\s*"
                    r"!Savegame_EventFlagGet\(requiredFlag\)\)\s*\{\s*"
                    r"continue;\s*\}", em) is not None)
    check("the decomp: the Tick event dispatches every tick when its "
          "flags pass (events_main.c:98-104)",
          re.search(r"if \(mapEvent->triggerType == "
                    r"EventTriggerType_Tick\)\s*\{[\s\S]{0,200}?"
                    r"g_MapEventParam\s+= mapEvent->eventParam;\s*"
                    r"return;\s*\}", em) is not None)

    m0 = dec_read("src", "maps", "map0_s00", "map0_s00_2.c")
    check("the decomp: OPEN's default clause — the timer NO_VALUE + "
          "SysWork_StateSetNext(Gameplay), the never-ticks-again law "
          "(map0_s00_2.c:196-215)",
          re.search(r"default:\s*g_Cutscene_Timer = NO_VALUE;"
                    r"[\s\S]{0,600}?SysWork_StateSetNext"
                    r"\(SysState_Gameplay\);", m0) is not None)

    gs = dec_read("src", "bodyprog", "events", "game_sys_states.c")
    check("the decomp: SysState_EventCallback_Update dispatches the map "
          "event fn EVERY tick (game_sys_states.c:805-813) — the state "
          "the default clause's SetNext exits",
          re.search(r"void SysState_EventCallback_Update\(void\)[\s\S]{0,300}"
                    r"g_MapOverlayHdr\.mapEventFuncs\[g_MapEventParam\]\(\);",
                    gs) is not None)

# ---- 4/5. THE HARNESS WALKS -------------------------------------------------
cc = sh(["cc", "-O2", "-std=c99", "-w", "-Isrc", "-o",
         "/var/tmp/w195_cap_harness",
         "tools/tests/w195_cap_advance_harness.c", "-lm"])
if not check("the harness compiles (the real src/sh1_dms.c)",
             cc.returncode == 0, (cc.stderr or "").strip()[:200]):
    print("cannot continue without the harness")
    sys.exit(1)

cad = json.load(open(os.path.join(REPO, "tools", "driver_cadence.json")))
ENG_UFO5 = cad["UFO5.0"]["ticks"]      # 624 — the emulator's own run
ENG_OPEN = cad["OPEN.0"]["ticks"]      # 603

def harness(dms, mode, nticks, env_extra=None):
    env = dict(os.environ, FOGPOC_STEPTRACE="1", FOGPOC_CUTTRACE="1")
    if env_extra:
        env.update(env_extra)
    p = subprocess.run(["/var/tmp/w195_cap_harness", dms, mode, str(nticks)],
                       capture_output=True, cwd=REPO, env=env, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out, err

# ---- 4. THE UFO5 WALK (the compiled path) ---------------------------------
rc, out, err = harness("input/anim/UFO5.DMS", "walk", 4000,
                       {"FOGPOC_VERBOSE": "1"})
walk_rows = re.findall(r"WALK tick=(\d+) name=\S+ fn=(\d+) step=(-?\d+)",
                       out)
fns = sorted(set(int(f) for _, f, _ in walk_rows))
n_ticks = len(re.findall(r"\[steptrace\]", err))
steps = sorted(set(int(s) for s, _f in
                   re.findall(r"\[steptrace\] step=(-?\d+) fn=(\d+) "
                              r"timer=", err)))
check("UFO5 walk: the walk ENDS at fn group 0's own END (fn groups "
      "walked == {0}; was {0,1,2} — the 4.38x over-walk)",
      rc == 0 and fns == [0] and "ended=1" in out,
      "fn groups %s" % fns)
check("UFO5 walk: the pacing is inside [0.75, 1.25]x of the engine's "
      "own %d ticks (driver_cadence.json UFO5.0)" % ENG_UFO5,
      ENG_UFO5 * 0.75 <= n_ticks <= ENG_UFO5 * 1.25,
      "%d steptrace rows = %.3fx" % (n_ticks, n_ticks / ENG_UFO5))
check("UFO5 walk: the steps exclude 12/13 (the flags-false else path "
      "10 -> 11, map6_s02_2.c:512-519) and reach the default (-1)",
      12 not in steps and 13 not in steps and -1 in steps and 11 in steps,
      "steps %s" % steps)
check("UFO5 walk: the event-chain reason is on the trace",
      "fn group 0 END — the event-chain hand-off to groups 1..2 needs "
      "the chainLink's savegame flag" in out)
check("UFO5 walk: the canonical END marker (the census's END_RE form)",
      re.search(r"driver walk: the DEFAULT clause — the cutscene END",
                out) is not None)
check("UFO5 walk: the default clause's flags-FALSE else branch fires "
      "its sfx rows (SD_Call(1611) + Sd_SfxStop(1467), "
      "map6_s02_2.c:566-567)",
      "the DEFAULT clause: SD_Call(1611)" in out
      and "the DEFAULT clause: Sd_SfxStop(1467)" in out)
check("UFO5 walk: the flag-460 completion write fires (the default "
      "clause's own row, map6_s02_2.c:547)",
      "the END: Savegame_EventFlagSet(EventFlag_460)" in out)

# ---- 5. THE OPEN WALK -------------------------------------------------------
rc, out, err = harness("input/anim/OPEN.DMS", "walk", 1200,
                       {"FOGPOC_VERBOSE": "1"})
n_ticks = len(re.findall(r"\[steptrace\]", err))
check("OPEN walk: the walk completes (ended=1) at the canonical END "
      "marker — the census's NOT_ENDED row was the marker form",
      rc == 0 and "ended=1" in out and
      re.search(r"driver walk: the DEFAULT clause — the cutscene END "
                r"\(step 13\)", out) is not None)
check("OPEN walk: the pacing holds inside [0.75, 1.25]x of the "
      "engine's own %d ticks (driver_cadence.json OPEN.0)" % ENG_OPEN,
      ENG_OPEN * 0.75 <= n_ticks <= ENG_OPEN * 1.25,
      "%d steptrace rows = %.3fx" % (n_ticks, n_ticks / ENG_OPEN))

# the SKIP variant's marker (the FOGPOC_CUTSKIP seam)
rc, out, err = harness("input/anim/OPEN.DMS", "walk", 1200,
                       {"FOGPOC_CUTSKIP": "4"})
check("OPEN skip variant: the SKIP gate walks the default clause the "
      "same tick and the canonical END marker prints (step 4)",
      rc == 0 and
      re.search(r"driver walk: the DEFAULT clause — the cutscene END "
                r"\(step 4\)", out) is not None and
      "the END: Player_ControlUnfreeze(true)" in out)

# the W143 stand-down: drive 150 ticks PAST the end
rc, out, err = harness("input/anim/OPEN.DMS", "walkpast", 750)
m = re.search(r"endedAt=(\d+)", out)
ended_at = int(m.group(1)) if m else -1
past_rows = re.findall(r"PAST tick=(\d+) frozen=(\d+)", out)
post_step = len(re.findall(r"\[steptrace\]", err)) - ended_at
post_cut = len(re.findall(r"\[cuttrace\]", err)) - ended_at
check("OPEN stand-down: the walk latches its END then the driven "
      "post-END ticks produce ZERO further steptrace/cuttrace rows "
      "(the engine's never-ticks-again law; the pre-fix binary churned "
      "185 post-END cuttrace rows over a 26-s dump window)",
      rc == 0 and ended_at > 0 and len(past_rows) >= 150
      and post_step == 0 and post_cut == 0,
      "endedAt=%d, %d past ticks, post-END steptrace %d / cuttrace %d"
      % (ended_at, len(past_rows), post_step, post_cut))
check("OPEN stand-down: the timer stays frozen through every past-END "
      "tick (the engine's NO_VALUE/parked law)",
      all(f == "1" for _, f in past_rows))

# ---- 6. THE EMBED PATH (E2E, GLB-gated) -------------------------------------
glb = ""
for cand in (os.environ.get("W195_GLBS", ""),
             os.path.join(REPO, "glbs_tmp"),
             os.path.join(REPO, "glbs_all")):
    if cand and os.path.isfile(os.path.join(cand, "RSU01FF.glb")):
        glb = os.path.join(cand, "RSU01FF.glb")
        break
if not glb:
    print("[SKIP] 6 the embed-path E2E (no RSU01FF.glb under $W195_GLBS, "
          "glbs_tmp/ or glbs_all/ — stage per the census recipe: "
          "ipd2gltf --rooms RSU01FF + glb_dms_embed.py)")
elif not os.path.isfile(BIN):
    print("[SKIP] 6 the embed-path E2E (no built binary at %s)" % BIN)
else:
    with tempfile.TemporaryDirectory() as td:
        # the vintage-independent canonicalization: re-embed a TEMP copy
        # through the current embedder (the write only ever touches the
        # cutscenes block; the BIN chunk is md5-gated by the tool itself).
        # The temp GLB keeps the ROOM's own base name (the embed lookup
        # keys on it) and stays alive through the boot below.
        os.mkdir(os.path.join(td, "g"))
        dst = os.path.join(td, "g", "RSU01FF.glb")
        open(dst, "wb").write(open(glb, "rb").read())
        r = sh(["python3", "tools/glb_dms_embed.py", "--glb-dir",
                os.path.join(td, "g"), "--rooms", "RSU01FF"])
        if not check("the E2E staging: the re-embed of the temp copy "
                     "exits 0", r.returncode == 0,
                     (r.stderr or "").strip()[-200:]):
            glb = ""
        else:
            glb = dst
        if glb:
            env = dict(os.environ, FOGPOC_VERBOSE="1",
                       FOGPOC_STEPTRACE="1", FOGPOC_CUTTRACE="1")
            p = subprocess.run(
                [BIN, "--glb", glb, "--cutscene", "UFO5",
                 "--input", "input", "--audio-dump", os.devnull,
                 "--audio-seconds", "40"],
                capture_output=True, cwd=REPO, env=env, timeout=560)
            out = (p.stdout or b"").decode("utf-8", "replace")
            err = (p.stderr or b"").decode("utf-8", "replace")
            rows = re.findall(r"\[steptrace\] step=(-?\d+) fn=(\d+) ",
                              err)
            fns = sorted(set(int(f) for _, f in rows))
            check("the embed-path E2E: the walk arms from the ROOM GLB "
                  "embed and ends at fn group 0's own END (the embed's "
                  "fnGroups carry the dispatch class now)",
                  p.returncode == 0 and
                  "served from the ROOM GLB embed" in out and
                  "driver SEMANTICS armed" in out and
                  "fn group 0 END — the event-chain hand-off" in out and
                  fns == [0], "fn groups %s" % fns)
            check("the embed-path E2E: the flag-gated BGM rows never "
                  "fire (Track41 the slideshow / Track5 the aftermath — "
                  "the w187_bgm_rowbound gate's twin law)",
                  "the BGM row fires (track BgmCmd_Track41" not in out
                  and "the BGM row fires (track BgmCmd_Track5" not in
                  out)
            check("the embed-path E2E: the canonical END marker prints",
                  re.search(r"driver walk: the DEFAULT clause — the "
                            r"cutscene END", out) is not None)
            n_ticks = len(rows)
            check("the embed-path E2E: the pacing is inside "
                  "[0.75, 1.25]x of the engine's %d" % ENG_UFO5,
                  ENG_UFO5 * 0.75 <= n_ticks <= ENG_UFO5 * 1.25,
                  "%d steptrace rows = %.3fx" % (n_ticks,
                                                  n_ticks / ENG_UFO5))
            # the dump-path stand-down (the census's phase-99 loop): the
            # window (40 s ~= 1200+ ticks at the ~2-vb grid) far
            # outlives the ~620-tick walk — the post-END cuttrace churn
            # must be ZERO
            total_cut = len(re.findall(r"\[cuttrace\]", err))
            check("the embed-path E2E: the dump window's post-END "
                  "cuttrace churn is ZERO (the walk stands down at its "
                  "END)",
                  total_cut <= n_ticks + 2,
                  "%d cuttrace rows for %d steptrace rows"
                  % (total_cut, n_ticks))

print()
print("w195_cap_advance_test: %d checks, %d FAILS" % (passes, len(fails)))
if fails:
    for f in fails:
        print("  FAIL:", f)
    sys.exit(1)
print("w195_cap_advance_test: ALL PASS")
sys.exit(0)
