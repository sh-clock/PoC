#!/usr/bin/env python3
"""w195r_ufo5_eventchain_test.py — W195R: THE EVENT-CHAIN DISPATCH GATE.

THE DEFECT (re-measured at HEAD, main b53463244): the W181 compile maps
driver_semantics.json's UFO5 "event-chain" dispatch onto disp 0
(sequential), so the walk chained fn0 -> fn1 (the UFO-ending slideshow)
-> fn2 (the aftermath) unconditionally:
  FOGPOC_STEPTRACE=1 ./fog_poc --cutscene UFO5 --input input \
      --shot t=600,file=/dev/null   ->  2810 ticks, fn groups {0,1,2}
vs the engine's own 624 (driver_cadence.json "UFO5.0": steps
{2..11,-1}, fn0 ONLY).

THE LAW (re-derived against the decomp):
  * fn1 (func_800D0500) boots through MAP_EVENTS[10] — a Tick event
    GATED on requiredFlag EventFlag_469 (map_events.c:93-101); the flag
    is set at map6_s02_2.c:415-421 ONLY under the four UFO-sighting
    flags 456-459;
  * fn2 (func_800D32D0) boots through MAP_EVENTS[8] — requiredFlag
    EventFlag_588, set ONLY at fn1's own end (map6_s02_2.c:953-956);
  * Event_Update SKIPS an event whose requiredFlag is unset
    (events_main.c:80-83);
  * the headless replay holds every savegame flag FALSE (the W127
    standing law — the same law that keeps UFO5's case-10 10->12 jump
    [guard 6] dead and walks the engine's else branch 10 -> 11,
    map6_s02_2.c:510-521), so the engine's flags-false replay walks
    fn0 ONLY — the emulator's own measured 624.

THE FIX (the W195 draft #1004's UFO5 half, re-implemented): dispatch
class 2 ("event-chain") wired through BOTH arm paths — the compiled
k_semCDisp (gen_cutscene_drivers.py maps "event-chain" -> 2) AND the
GLB embed's per-group "dispatch" field (glb_dms_embed.py emits it; the
embed loader reads it into semFnDisp) — the walk keys on its OWN
semFnDisp[] copy. The fn-group terminal ends the walk at the group's
own default clause with the flag-gate reason; the flag-TRUE branch
stays reachable: the gate reads the NEXT group's eventArms
requiredFlag through the in-session event-flag state (the same law the
worldobj scanner enforces at events_main.c:80-83) plus the
FOGPOC_SEMCHAIN_FOLLOW=1 test seam (the embed path's only gate — it
carries no eventArms).

Env:   SH1_DECOMP (the decomp root; the law probes SKIP loudly without)
       W195R_BIN  (the fog_poc binary; default the repo's)
Usage: python3 -I tools/tests/w195r_ufo5_eventchain_test.py
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.environ.get("W195R_BIN", os.path.join(REPO, "fog_poc"))
DEC = os.environ.get(
    "SH1_DECOMP",
    "/home/z/my-project/repos/silent-hill-decomp"
    if os.path.isdir("/home/z/my-project/repos/silent-hill-decomp") else "")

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


def sh(cmd, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    r = subprocess.run(cmd, capture_output=True, cwd=REPO, env=e,
                       timeout=900)
    r.stdout = (r.stdout or b"").decode("utf-8", "replace")
    r.stderr = (r.stderr or b"").decode("utf-8", "replace")
    return r


# ---- 1. THE DATA ----------------------------------------------------------
sem = json.load(open(os.path.join(REPO, "tools", "driver_semantics.json"),
                     encoding="utf-8"))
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

# ---- 2. THE COMPILED TABLE + THE GENERATOR --------------------------------
tab = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
           encoding="utf-8").read()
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
gen = open(os.path.join(REPO, "tools", "gen_cutscene_drivers.py"),
           encoding="utf-8").read()
check("the generator maps event->1, event-chain->2, else 0",
      re.search(r'1 if d == "event"\s*\n\s*else 2 if d == '
                r'"event-chain" else 0', gen) is not None)
emb = open(os.path.join(REPO, "tools", "glb_dms_embed.py"),
           encoding="utf-8").read()
check("the embedder emits the per-group dispatch field",
      re.search(r'"dispatch": g\.get\("dispatch", "sequential"\)', emb)
      is not None)

# ---- 3. THE REGEN (idempotence) -------------------------------------------
before = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
              encoding="utf-8").read()
r = sh(["python3", "tools/gen_cutscene_drivers.py"])
after = open(os.path.join(REPO, "src", "sh1_dms_dr_tab.h"),
             encoding="utf-8").read()
check("the regen: gen_cutscene_drivers.py is idempotent (byte-identical "
      "— the table was REGENERATED, never hand-edited)",
      r.returncode == 0 and before == after,
      (r.stderr or "").strip()[-200:])

# ---- 4. THE DECOMP LAW PROBES ---------------------------------------------
if not (DEC and os.path.isdir(DEC)):
    print("[SKIP] 4 the decomp law probes (no $SH1_DECOMP root)")
else:
    def dec_read(*parts):
        return open(os.path.join(DEC, *parts), encoding="utf-8",
                    errors="replace").read()

    me = dec_read("src", "maps", "map6_s02", "map_events.c")
    check("the decomp: MAP_EVENTS[10] gates the slideshow fn on "
          "requiredFlag 469, Tick -> eventParam 5 (func_800D0500)",
          re.search(r"// \[10\]\s*\{\s*\.requiredFlag = EventFlag_469,"
                    r"[\s\S]{0,200}?\.triggerType\s*=\s*"
                    r"EventTriggerType_Tick,[\s\S]{0,200}?"
                    r"\.eventParam\s+= 5, // `func_800D0500`", me)
          is not None)
    check("the decomp: MAP_EVENTS[8] gates the aftermath fn on "
          "requiredFlag 588, Tick -> eventParam 6 (func_800D32D0)",
          re.search(r"// \[8\]\s*\{\s*\.requiredFlag = EventFlag_588,"
                    r"[\s\S]{0,200}?\.triggerType\s*=\s*"
                    r"EventTriggerType_Tick,[\s\S]{0,300}?"
                    r"eventParam\s+= 6", me) is not None)
    m62 = dec_read("src", "maps", "map6_s02", "map6_s02_2.c")
    check("the decomp: fn0's case 0 sets flag 469 ONLY under the four "
          "sighting flags 456-459 (map6_s02_2.c:415-421)",
          re.search(r"if \(Savegame_EventFlagGet\(EventFlag_456\) && "
                    r"Savegame_EventFlagGet\(EventFlag_457\) &&\s*"
                    r"Savegame_EventFlagGet\(EventFlag_458\) && "
                    r"Savegame_EventFlagGet\(EventFlag_459\)\)\s*\{\s*"
                    r"Savegame_EventFlagSet\(EventFlag_469\);", m62)
          is not None)
    check("the decomp: fn0's case 10 branches on flag 469 — 12 (the "
          "slideshow head) vs 11 (the flags-false else, "
          "map6_s02_2.c:510-521)",
          re.search(r"case 10:\s*if \(D_800D3C8C > Q12\(8\.0f\)\)\s*\{\s*"
                    r"if \(Savegame_EventFlagGet\(EventFlag_469\)\)\s*\{\s*"
                    r"SysWork_StateStepSet\(0, 12\);\s*\}\s*else\s*\{\s*"
                    r"SysWork_StateStepSet\(0, 11\);", m62)
          is not None)
    check("the decomp: fn1's end sets flag 588 (the aftermath's gate, "
          "map6_s02_2.c:953-956)",
          re.search(r"case ScreenFadeState_FadeOutComplete:\s*"
                    r"Savegame_EventFlagSet\(EventFlag_588\);\s*"
                    r"SysWork_StateSetNext\(SysState_Gameplay\);", m62)
          is not None)
    em = dec_read("src", "bodyprog", "events", "events_main.c")
    check("the decomp: Event_Update SKIPS an event whose requiredFlag "
          "is unset (events_main.c:80-83) — the flags-false law's own "
          "gate",
          re.search(r"if \(requiredFlag != EventFlag_None &&\s*"
                    r"!Savegame_EventFlagGet\(requiredFlag\)\)\s*\{\s*"
                    r"continue;\s*\}", em) is not None)

# ---- 5. THE WALK (the harness, the compiled-table path) -------------------
cc = sh(["cc", "-O2", "-std=c99", "-w", "-Isrc", "-o",
         "/var/tmp/w195r_walk_harness",
         "tools/tests/w181_cadence_walk_harness.c", "-lm"])
if not check("the harness compiles (the real src/sh1_dms.c)",
             cc.returncode == 0, (cc.stderr or "").strip()[:200]):
    print("cannot continue without the harness")
    sys.exit(1)

cad = json.load(open(os.path.join(REPO, "tools", "driver_cadence.json")))
ENG = cad["UFO5.0"]["ticks"]      # 624 — the emulator's own run


def harness(dms, nticks, env_extra=None):
    env = {"FOGPOC_CUTTRACE": "1", "FOGPOC_STEPTRACE": "1"}
    if env_extra:
        env.update(env_extra)
    return sh(["/var/tmp/w195r_walk_harness",
               "input/anim/%s.DMS" % dms, "walk", str(nticks)], env)


# 5a. the FLAGS-FALSE walk (the headless law): fn0 ONLY
r = harness("UFO5", 4000)
walk_rows = re.findall(r"WALK tick=(\d+) name=\S+ fn=(\d+) step=(-?\d+)",
                       r.stdout)
fns = sorted(set(int(f) for _, f, _ in walk_rows))
steps = sorted(set(int(s) for _, _, s in walk_rows))
n_ticks = len(re.findall(r"\[steptrace\]", r.stderr))
check("UFO5 walk (flags-false): the walk ENDS at fn group 0's own END "
      "(fn groups walked == {0}; was {0,1,2} — the 2810-tick over-walk)",
      r.returncode == 0 and fns == [0] and "ended=1" in r.stdout,
      "fn groups %s" % fns)
check("UFO5 walk (flags-false): the pacing is inside [0.75, 1.25]x of "
      "the engine's own %d ticks (driver_cadence.json UFO5.0)" % ENG,
      ENG * 0.75 <= n_ticks <= ENG * 1.25,
      "%d steptrace rows = %.3fx" % (n_ticks, n_ticks / ENG))
check("UFO5 walk (flags-false): the steps exclude 12/13 (the flags-false "
      "else path 10 -> 11, map6_s02_2.c:512-519) and reach the default "
      "(-1) through 11",
      12 not in steps and 13 not in steps and -1 in steps and 11 in steps,
      "steps %s" % steps)
check("UFO5 walk (flags-false): the event-chain reason is on the trace",
      "fn group 0 END — the event-chain hand-off to groups 1..2 needs "
      "the chainLink's savegame flag" in r.stdout)
check("UFO5 walk (flags-false): the canonical END marker",
      re.search(r"driver walk: the DEFAULT clause — the cutscene END",
                r.stdout) is not None)
check("UFO5 walk (flags-false): the default clause's flags-FALSE else "
      "branch fires its sfx rows (SD_Call(1611) + Sd_SfxStop(1467), "
      "map6_s02_2.c:566-567)",
      "the DEFAULT clause: SD_Call(1611)" in r.stdout
      and "the DEFAULT clause: Sd_SfxStop(1467)" in r.stdout)
check("UFO5 walk (flags-false): the flag-460 completion write fires "
      "(the default clause's own row, map6_s02_2.c:547)",
      "the END: Savegame_EventFlagSet(EventFlag_460)" in r.stdout)
check("UFO5 walk (flags-false): the chained BGM rows (Track41 the "
      "slideshow fn1 step 0 / Track5 the aftermath fn2 step 1) do NOT "
      "fire (the engine never dispatches those fns without flags "
      "469/588)",
      re.search(r"Bgm_CrossfadeToTrack\(BgmCmd_Track41\) — the BGM row "
                r"fires", r.stdout) is None
      and re.search(r"Bgm_CrossfadeToTrack\(BgmCmd_Track5\) — the BGM "
                    r"row fires", r.stdout) is None)

# 5b. the FLAG-TRUE seam (the reachability proof): the chain still wires
r = harness("UFO5", 4000, {"FOGPOC_SEMCHAIN_FOLLOW": "1"})
walk_rows = re.findall(r"WALK tick=(\d+) name=\S+ fn=(\d+) step=(-?\d+)",
                       r.stdout)
fns = sorted(set(int(f) for _, f, _ in walk_rows))
check("UFO5 seam walk (FOGPOC_SEMCHAIN_FOLLOW=1, the flag-TRUE branch): "
      "the chain hands off into fn groups {0,1,2} — the flag-true "
      "engine path stays REACHABLE (the same re-arm the worldobj "
      "scanner's requiredFlag gate fires when 469/588 are set)",
      r.returncode == 0 and fns == [0, 1, 2], "fn groups %s" % fns)
check("UFO5 seam walk: the chained BGM rows FIRE in the flag-TRUE world "
      "(Track41 fn1 step 0 + Track5 fn2 step 1 — the w187 E2E's old "
      "positive proof, now the seam's own)",
      re.search(r"Bgm_CrossfadeToTrack\(BgmCmd_Track41\) — the BGM row "
                r"fires", r.stdout) is not None
      and re.search(r"Bgm_CrossfadeToTrack\(BgmCmd_Track5\) — the BGM "
                    r"row fires", r.stdout) is not None)

# ---- 6. THE REAL BINARY (the dump path, E2E) -------------------------------
if not os.path.isfile(BIN):
    print("[SKIP] 6 the binary E2E (no built fog_poc at %s)" % BIN)
else:
    env = {"FOGPOC_STEPTRACE": "1"}
    p = sh([BIN, "--cutscene", "UFO5", "--input", "input",
            "--shot", "t=600,file=/dev/null"], env)
    n_ticks = len(re.findall(r"\[steptrace\]", p.stderr))
    fns = sorted(set(int(m) for m in
                     re.findall(r"\[steptrace\] step=-?\d+ fn=(\d+)",
                                p.stderr)))
    check("the binary E2E: the --input walk runs fn0 ONLY at %.3fx of "
          "the engine's %d (was 2810 ticks = 4.50x)"
          % (n_ticks / ENG, ENG),
          p.returncode == 0 and fns == [0]
          and ENG * 0.75 <= n_ticks <= ENG * 1.25,
          "%d ticks, fn groups %s" % (n_ticks, fns))

print()
print("w195r_ufo5_eventchain_test: %d checks, %d FAILS"
      % (passes, len(fails)))
if fails:
    for f in fails:
        print("  FAIL:", f)
    sys.exit(1)
print("w195r_ufo5_eventchain_test: ALL PASS")
sys.exit(0)
