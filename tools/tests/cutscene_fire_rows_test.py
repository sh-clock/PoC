#!/usr/bin/env python3
"""W179 gate — the AQRM cutscene fire lit/kill (map4_s01_2.c case 0 / case
9 / the default clause) must be extracted, embedded and APPLIED.

THE LAW (verbatim, live decomp — V4 §2 CONFIRMED, re-verified this wave):
  * LIT — src/maps/map4_s01/map4_s01_2.c:822-870 (func_800D3420 case 0):
    the s_MapOverlayHdr_5C block written field-by-field — field_1 = 3
    (the burn-down mode), flags = (1<<4)|(1<<0), field_C = 0xFA (250
    spawns), field_12/14 = -0x2333/-0x1333, field_1C = 0x400,
    field_E = -0x800, field_3/4/5 = 0x40/0x80/0xFF, field_8 = 0x80,
    field_20/24 = 0xB04B0/0x132CE, field_6 = 0x14, field_A = 0x1000,
    field_2 = 8 — then sharedFunc_800CAAD0_1_s05() at :847 (the emitter
    start: field_10 = Q12(1.0) for the non-zero mode, 250 free slots ->
    dormant, D_800C4414 |= 1<<0 at fire.c:75). The ONLY such call in
    map4_s01 — the room has NO fire outside the cutscene window.
  * MODE 3 — src/bodyprog/gfx/env_effects.c:460-473: field_10 ramps
    DOWN to 0 and dormant slots respawn gated Rng(0,4095) > field_10 &&
    Rng(0,15) != 0.
  * KILLED — case 9, map4_s01_2.c:933-953: the BACKWARD all-slot clear
    `for (i = ARRAY_SIZE(g_Particle_Buffer) - 1; i >= 0; i--)
    g_Particle_Buffer[i].field_A = 0;` (+ D_800D5AF9 = false,
    Sd_SfxStop(Sfx_Unk1540), g_Cutscene_Timer3 = Q12(140.0f),
    WorldEnv_PresetsSet(7, 4) — the sfx/env ride their OWN rows) and the
    SAME loop again on the default clause, :1062-1065.

THE DEFECT THIS GATE PINS: the port booted every room's fire sustained
(mode 0 — fire_reset overrode the config's own field_1) and the walk had
no fire rows at all, so an armed AQRM session burned a standing fire from
t=0 that nothing ever extinguished.

CHECKS
  A  the decomp sweep: driver_semantics.json's fireStarts/fireKills rows
     resolve to the decomp's own code with the right params, and the
     sweep over the corpus driver files finds no missed site (the
     filtered forward clears of the smoke/water families are NOT this
     loop; map1_s05.c/map3_s05.c's emitter calls are not driver files)
  B  the compiled tables: k_semCFireStarts/k_semCFireKills == the
     per-driver dedupe; the AQRM driver entry carries 1 start + 2 kills
  C  the embed: glb_dms_embed.py emits the family (+ the census) and
     gen_cutscene_drivers.py compiles the same rows
  D  the runtime seam: the module API (hold/start/kill + the sync-head
     consume), the sh1_dms.c row consumer + the END default-clause hook,
     the sh1_main.c arming holds
  E  the walk proof (w156_counter_walk_harness.c, the REAL walk on the
     real AQRM.DMS): fn group 1 (func_800D3420 — the event-dispatched
     aquarium-door continuation, map_events.c:156) lights at its case 0
     with cfg=2 mode=3 and kills at case 9; fn group 0 (func_800D2F74,
     the auto-boot part 1) never touches the fire
  F  the module law (w179_fire_module_harness.c, the REAL fire machine)
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    os.path.join(os.path.dirname(ROOT), "silent-hill-decomp"))
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS_C = os.path.join(ROOT, "src", "sh1_dms.c")
FIRE_C = os.path.join(ROOT, "src", "sh1_fire.c")
MAIN_C = os.path.join(ROOT, "src", "sh1_main.c")
EMBED = os.path.join(ROOT, "tools", "glb_dms_embed.py")
GEN = os.path.join(ROOT, "tools", "gen_cutscene_drivers.py")
WALK_HARNESS = os.path.join(HERE, "w156_counter_walk_harness.c")
MOD_HARNESS = os.path.join(HERE, "w179_fire_module_harness.c")
AQRM_DMS = os.path.join(ROOT, "input", "anim", "AQRM.DMS")

fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


import json                                        # noqa: E402

print("W179 gate — the AQRM cutscene fire lit/kill "
      "(map4_s01_2.c:828-847 / :936-939 / :1062-1065)")

START_SITE = re.compile(r"\bsharedFunc_800CAAD0_1_s05\s*\(\s*\)\s*;")
KILL_HEAD = re.compile(r"for\s*\(\s*i\s*=\s*ARRAY_SIZE\(g_Particle_Buffer\)"
                       r"\s*-\s*1\s*;\s*i\s*>=\s*0\s*;\s*i--\s*\)")
MODE_WRITE = re.compile(r"sharedData_800D8568_1_s05\.field_1\s*=\s*(\d+)\s*;")

# ---------------------------------------------------------------- A
print("\nA. the decomp sweep vs tools/driver_semantics.json")
try:
    sem = json.load(open(SEM))
except Exception as e:                                     # pragma: no cover
    sem = {"drivers": {}}
    bad("driver_semantics.json unreadable: %s" % e)

starts = [(n, r) for n, e in sem["drivers"].items()
          for r in (e.get("fireStarts") or [])]
kills = [(n, r) for n, e in sem["drivers"].items()
         for r in (e.get("fireKills") or [])]
if len(starts) == 1 and len(kills) == 2:
    ok("driver_semantics.json carries the corpus fire family: 1 "
       "fireStart + 2 fireKills (AQRM only)")
else:
    bad("driver_semantics.json fire rows: %d fireStarts + %d fireKills "
       "(the corpus law is 1 + 2, all AQRM)" % (len(starts), len(kills)))

for name, r in starts + kills:
    m = re.match(r"(src/maps/[^/]+/[^:]+):(\d+)", r.get("cite", ""))
    if not m:
        bad("%s row cite is not file:line: %r" % (name, r.get("cite")))
        continue
    path = os.path.join(DECOMP, m.group(1))
    if not os.path.exists(path):
        bad("%s cite file missing: %s" % (name, path))
        continue
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    ln = int(m.group(2))
    if r.get("kind") == "fireStart":
        # the emitter-start call must sit at the cited line, inside a
        # case body whose OWN field_1 write is the row's mode
        if not (0 < ln <= len(lines) and START_SITE.search(lines[ln - 1])):
            bad("fireStart cite %r has no sharedFunc_800CAAD0_1_s05() "
                "call at that line" % r.get("cite"))
            continue
        modes = [int(mm.group(1)) for mm in
                 (MODE_WRITE.search(l) for l in lines[max(0, ln - 60):ln])
                 if mm]
        if not modes:
            bad("fireStart cite %r: no field_1 write precedes the call"
                % r.get("cite"))
        elif modes[-1] != int(r.get("mode", -1)):
            bad("fireStart mode %r != the case's own field_1 write %d"
                % (r.get("mode"), modes[-1]))
        else:
            ok("fireStart %r resolves to the decomp's own call, mode %d "
               "== the case body's field_1 write" % (r.get("cite"),
                                                     modes[-1]))
        if r.get("cfg") != "Map4S01" or int(r.get("step", -2)) != 0 \
                or int(r.get("fnGroup", -1)) != 1:
            bad("fireStart row params %r != {cfg Map4S01, step 0, "
                "fnGroup 1}" % r)
        else:
            ok("fireStart params: cfg Map4S01 (the overlay's own fire "
               "family), step 0 (the driver's case 0), fnGroup 1 "
               "(func_800D3420)")
    else:
        # the kill head must sit at/near the cite with the body clear
        near = lines[max(0, ln - 1):ln + 4]
        if not any(KILL_HEAD.search(l) for l in near):
            bad("fireKill cite %r has no ARRAY_SIZE backward clear at "
                "that line" % r.get("cite"))
            continue
        cm = re.search(r", (case -?\d+|default)\)", r.get("cite", ""))
        want = -1 if (cm and cm.group(1) == "default") else \
            (int(cm.group(1).split()[-1]) if cm else None)
        if want is None or int(r.get("step", -2)) != want:
            bad("fireKill step %r != the cite's own %r"
                % (r.get("step"), want))
        else:
            ok("fireKill %r resolves to the decomp's own backward "
               "all-slot clear, step %d" % (r.get("cite"), want))

# the independent sweep: every emitter-start / backward-kill site in the
# CORPUS DRIVER FILES must carry a row (the corpus = the files the
# semantics' own row cites name — map1_s05.c/map3_s05.c's emitter calls
# are NOT driver files and must NOT produce rows)
corpus = set()
for n, e in sem["drivers"].items():
    for rows in e.values():
        if not isinstance(rows, list):
            continue
        for r in rows:
            if isinstance(r, dict):
                mm = re.match(r"(src/maps/[^/]+/[^:]+):",
                              r.get("cite", ""))
                if mm:
                    corpus.add(mm.group(1))
start_sites, kill_sites = set(), set()
for rel in sorted(corpus):
    p = os.path.join(DECOMP, rel)
    if not os.path.exists(p):
        continue
    for i, line in enumerate(open(p, encoding="utf-8",
                                  errors="replace").read().splitlines(), 1):
        if START_SITE.search(line):
            start_sites.add((rel, i))
        if KILL_HEAD.search(line):
            kill_sites.add((rel, i))
row_starts = set()
row_kills = set()
for name, r in starts + kills:
    m = re.match(r"(src/maps/[^/]+/[^:]+):(\d+)", r.get("cite", ""))
    if m:
        (row_starts if r.get("kind") == "fireStart" else
         row_kills).add((m.group(1), int(m.group(2))))
if start_sites and row_starts == start_sites:
    ok("every corpus driver emitter-start site has its row (%d site(s))"
       % len(start_sites))
else:
    bad("the corpus emitter-start sweep %r != the rows %r"
        % (sorted(start_sites), sorted(row_starts)))
if kill_sites and row_kills == kill_sites:
    ok("every corpus driver backward-kill head has its row (%d site(s))"
       % len(kill_sites))
else:
    bad("the fireKill rows %r do not resolve into the corpus kill heads %r"
        % (sorted(row_kills), sorted(kill_sites)))
# the FILTERED forward clears must NOT be rows (the sibling families)
fwd = [l for rel in corpus
       for l in open(os.path.join(DECOMP, rel), encoding="utf-8",
                     errors="replace").read().splitlines()
       if re.search(r"g_Particle_Buffer\[i\]\.field_A\s*==", l)]
if fwd:
    ok("the corpus' %d FILTERED forward clears (field_A == N forms) "
       "correctly produced NO rows" % len(fwd))

# ---------------------------------------------------------------- B
print("\nB. the compiled tables (src/sh1_dms_dr_tab.h)")
tab = open(TAB).read()
m = re.search(r"k_semCFireStarts\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
if not m:
    bad("k_semCFireStarts is not in the compiled table")
else:
    crow = set()
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)"
                      r"\s*\},", line)
        if mm:
            crow.add(tuple(int(x) for x in mm.groups()))
    want = set()
    for name, e in sem["drivers"].items():
        for r in (e.get("fireStarts") or []):
            want.add((int(r.get("step", 0)), int(r.get("fnGroup", 0)),
                      int(r.get("mode", 0)),
                      {"Map1S05": 0, "Map3S05": 1,
                       "Map4S01": 2}.get(r.get("cfg"), -1)))
    if crow != want:
        bad("k_semCFireStarts %r != the generator's set %r"
            % (sorted(crow), sorted(want)))
    elif crow != {(0, 1, 3, 2)}:
        bad("k_semCFireStarts is %r — the AQRM law is (step 0, fnGroup 1,"
            " mode 3, cfg 2)" % sorted(crow))
    else:
        ok("k_semCFireStarts carries exactly { (0, 1, 3, 2) } — the "
           "case-0 lit, mode 3, the MAP4_S01 family")
m = re.search(r"k_semCFireKills\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
if not m:
    bad("k_semCFireKills is not in the compiled table")
else:
    crow = set()
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*\{\s*(-?\d+),\s*(-?\d+)\s*\},", line)
        if mm:
            crow.add(tuple(int(x) for x in mm.groups()))
    want = set()
    for name, e in sem["drivers"].items():
        for r in (e.get("fireKills") or []):
            want.add((int(r.get("step", 0)), int(r.get("fnGroup", 0))))
    if crow != want:
        bad("k_semCFireKills %r != the generator's set %r"
            % (sorted(crow), sorted(want)))
    elif crow != {(9, 1), (-1, 1)}:
        bad("k_semCFireKills is %r — the AQRM law is (9, 1) + (-1, 1)"
            % sorted(crow))
    else:
        ok("k_semCFireKills carries exactly { (9, 1), (-1, 1) } — the "
           "case-9 kill + the default clause")
mm = re.search(r'\{ "AQRM",\s*k_semCDisp\b.*?\}', tab, re.S)
if mm and "k_semCFireStarts + 0, 1" in mm.group(0) and \
        "k_semCFireKills + 0, 2" in mm.group(0):
    ok("the AQRM driver entry carries 1 fireStart + 2 fireKills")
else:
    bad("the AQRM driver entry does not carry 1 fireStart + 2 fireKills")

# ---------------------------------------------------------------- C
print("\nC. the embed + the generator")
em = open(EMBED).read()
for need, why in (('"fireStarts":', "the fireStart row family emission"),
                  ('"fireKills":', "the fireKill row family emission"),
                  ('"fireStarts", "fireKills",', "the family census")):
    if need in em:
        ok("glb_dms_embed.py carries %s" % why)
    else:
        bad("glb_dms_embed.py does not carry %s (%r)" % (why, need))
gen = open(GEN).read()
for need, why in (("Sh1SemCFireStart", "the compiled start row type"),
                  ("Sh1SemCFireKill", "the compiled kill row type"),
                  ('"k_semCFireStarts"', "the emitted start table"),
                  ('"k_semCFireKills"', "the emitted kill table")):
    if need in gen:
        ok("gen_cutscene_drivers.py carries %s" % why)
    else:
        bad("gen_cutscene_drivers.py does not carry %s (%r)"
            % (why, need))

# ---------------------------------------------------------------- D
print("\nD. the runtime seam")
fire = open(FIRE_C).read()
for need, why in (("void sh1_fire_cutscene_hold(void)",
                   "the armed-session hold API"),
                  ("void sh1_fire_cutscene_start(int cfgOverlay, int mode)",
                   "the lit API (the driver's own config + mode)"),
                  ("void sh1_fire_kill(void)",
                   "the all-slot kill API"),
                  ("static void fire_cutscene_consume(Fire *F)",
                   "the pending-rows consumer"),
                  ("fire_cutscene_consume(F);            /* W179: the walk's pending rows */",
                   "the consume at the sync head (both sync paths)"),
                  ("if (!(g_fireCsHold && F->overlay == 2))",
                   "the hold's standing-fire suppression at fire_reset")):
    if need in fire:
        ok("sh1_fire.c carries %s" % why)
    else:
        bad("sh1_fire.c is missing %s (%r)" % (why, need))
dms = open(DMS_C).read()
for need, why in (("typedef struct { int step, fnGroup, mode, cfg; }"
                  " Sh1DmsSemFireStart;", "the walk's fireStart row type"),
                  ('jarr(drv, "fireStarts")', "the GLB embed parse"),
                  ("d->fireStarts[i].step", "the compiled twin copy"),
                  ("sem_fire_group(p, step);",
                   "the sem_enter_step consumer"),
                  ("sh1_fire_cutscene_start(cfg, mode);",
                   "the lit hand-off"),
                  ("sh1_fire_kill();", "the kill hand-off")):
    if need in dms:
        ok("sh1_dms.c carries %s" % why)
    else:
        bad("sh1_dms.c does not carry %s (%r)" % (why, need))
seg = dms[max(0, dms.find("7c. W179")):
          dms.find("/* 8. LensFlare_LensFlareEnable()")]
if seg and "r->step != -1" in seg and \
        "sem_fire_kill_apply(-1" in seg:
    ok("the END fires the driver's own default-clause (step == -1) "
       "fire-kill rows")
else:
    bad("the END has no default-clause fire-kill hook")
main = open(MAIN_C).read()
for need, why in (("if (ovr.cut && sc.sh1x.fireOverlay == 2)",
                   "the boot arming hold"),
                  ("if (A->sc && A->sc->sh1x.fireOverlay == 2) {",
                   "the runtime re-arm hold")):
    if need in main:
        ok("sh1_main.c carries %s" % why)
    else:
        bad("sh1_main.c does not carry %s (%r)" % (why, need))

# ---------------------------------------------------------------- E
print("\nE. the walk proof (the REAL walk on the real AQRM.DMS)")
if not os.path.exists(AQRM_DMS):
    print("  SKIP  no %s staged (the harness row proof stands on a full "
          "rip only)" % AQRM_DMS)
else:
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w156_walk_harness")
        r = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                            os.path.join(ROOT, "src"), "-o", exe,
                            WALK_HARNESS, "-lm"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            bad("walk harness compile: %s" % r.stderr[-600:])
        else:
            ok("the w156 walk harness compiles (the real sh1_dms.c walk)")
            # fn group 1 — func_800D3420, the aquarium-door continuation
            p = subprocess.run([exe, AQRM_DMS, "6000", "1"],
                               capture_output=True, text=True,
                               timeout=600)
            out = p.stdout
            lit = re.findall(r"FIRESTART cfg=(\d+) mode=(\d+)", out)
            if lit == [("2", "3")]:
                ok("fn group 1 walks its case 0: FIRESTART cfg=2 mode=3 "
                   "(the MAP4_S01 family, the engine's OWN field_1 = 3)")
            else:
                bad("fn group 1 fire lit: %r != [('2', '3')]" % lit)
            steps = re.findall(r"STEP \d+ (\d+) -> (\d+)", out)
            kill_at = [int(a) for a, b in steps if int(b) == 9]
            kill_lines = re.findall(r"FIREKILL", out)
            if kill_at and len(kill_lines) == 1:
                ok("the case-9 kill fires exactly once, at the step-9 "
                   "entry (tick %s)" % kill_at[0])
            else:
                bad("the kill firings %r at step-9 entries %r"
                    % (len(kill_lines), kill_at))
            # fn group 0 — func_800D2F74, the auto-boot part 1: NO fire
            p0 = subprocess.run([exe, AQRM_DMS, "3000", "0"],
                                capture_output=True, text=True,
                                timeout=600)
            if "FIRESTART" not in p0.stdout and \
                    "FIREKILL" not in p0.stdout:
                ok("fn group 0 (the auto-boot part 1) never touches the "
                   "fire — the engine's own law (no lit outside the "
                   "continuation driver)")
            else:
                bad("the part-1 walk fired fire rows: %r"
                    % [l for l in p0.stdout.splitlines()
                       if "FIRE" in l][:4])

# ---------------------------------------------------------------- F
print("\nF. the module law (the REAL fire machine)")
if not os.path.exists(MOD_HARNESS):
    bad("the module harness is missing: %s" % MOD_HARNESS)
else:
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w179_fire_module")
        r = subprocess.run(["cc", "-O2", "-std=c99",
                            "-Wno-unused-function", "-I",
                            os.path.join(ROOT, "src"), "-o", exe,
                            MOD_HARNESS, "-lm"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            bad("module harness compile: %s" % r.stderr[-600:])
        else:
            p = subprocess.run([exe], capture_output=True, text=True,
                               timeout=600)
            if "W179 FIRE MODULE GATE: ALL PASS" in p.stdout:
                ok("the module law holds (hold / lit mode 3 + 250 "
                   "dormant / burn-down ramp / the one-tick kill / the "
                   "cfg binding / the kept stand-in)")
            else:
                bad("the module gate failed: %s"
                    % p.stdout[-600:])

print("")
if fails:
    print("W179 GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W179 GATE: ALL PASS")
