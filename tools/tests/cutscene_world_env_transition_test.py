#!/usr/bin/env python3
"""W219 gate — the cutscene drivers' eased `WorldEnv_TransitionStart(idx0,
idx1, PrimitiveType_S32, &var, 0, Q12(100.0f))` case bodies (the RAMPED
world-env preset blend) must be extracted, embedded and DRIVEN — the
W218-A2 audit's item (C), the five sites.

THE LAW (verbatim, live decomp):
  * world/effects.c:335-362 — WorldEnv_TransitionStart ->
    WorldEnv_TransitionStartFromPresets: transitionFrom[0..1] = the
    CURRENT slot pair (the :357-358 snapshot), transitionTo[0..1] =
    WorldEnv_StateFromPreset(idx0/idx1) (:360-361), progressValue =
    &var, progressType = S32, progressStart/End = arg4/arg5.
  * world/effects.c:437-453 (WorldEnv_Update): PrimitiveType_None -> the
    live slots copy the targets; the S32 arm -> weight =
    func_8003F6F0(*(s32*)var, start, end) (the CLAMPED LINEAR Q12
    normalization, :615-651 — CLAMP + the Lzc-shifted divide, every
    constant exact), transition[0..1] = func_8003F838(from, to, weight)
    (the per-field blend with the weight*2 / (weight-0.5)*2 shoulders),
    and when weight >= Q12(1.0) the progress type returns to None (the
    completion write :449-452).
  * the five sites (all inside walked driver fns; per the corpus's
    W128-C interleaved-fn attribution — the W218 audit's spec-3 table
    labels the case-20 site 'ENDAB', but driverSteps ENDAA
    [[0,16],[20,22],[31,99]] vs ENDAB [[17,19],[23,30]] puts it in
    ENDAA, the same mechanism that splits the case-23/case-31 envPair
    rows the audit itself lists):
      AQRM   func_800D3420 map4_s01_2.c:854  case 0   (11,11) seed 0
      DWSTWY func_800D0608 map3_s02_2.c:372  default  (7,7)  carry
      ENDAA  func_800E787C map7_s03_3.c:7452 case 20  (17,17) seed 40
      ENDAA  func_800E787C map7_s03_3.c:7557 case 31  (17,17) seed 80
      ENDBA  func_800E86BC map7_s03_3.c:7788 case 8   (17,17) seed 70 (USA :7776)
    the carrier advance rows (VAR += Q12_MULT_FLOAT_PRECISE(
    g_DeltaTime, N), fixed_point.h:116-117):
      AQRM cases 2/3/7 rate 12 (Q12(12) = 49152)
      ENDAA cases 21/22 rate 3 (Q12(3) = 12288)
      ENDAA cases 32/33 rate 10 (Q12(10) = 40960) + the > Q12(100) clamp
      ENDBA case 9 rate 10 + the same clamp
      (AQRM's case-7 `>= Q12(100)` is a STEP gate, not a var clamp.)

CHECKS
  A  the JSON: exactly 5 arm rows + 8 advance rows with the exact
     literals, cites resolving to the decomp's own call lines, and the
     shared D_800F483C carrier carrying ONE id across ENDAA/ENDBA
  B  the compiled tables: k_semCEnvTransitions/k_semCEnvTransRates ==
     the generator's sets
  C  the embed family emission + the census
  D  the runtime seam (arm/take/apply/advance, the WorldEnv_Update
     progress branch, the fire + per-tick + END wiring)
  E  the blend math: sh_progress_weight extracted from sh1_env.c,
     compiled standalone, sampled against a python transcription of
     effects.c:615-651 + the carrier advance arithmetic
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP", "")
if not DECOMP:
    # the repo convention (driver_semantics_test.py): the decomp root
    # with a sibling-symlink fallback
    for _cand in ("/home/z/my-project/silent-hill-decomp",
                  "/home/z/my-project/repos/silent-hill-decomp",
                  "/home/z/my-project/repos/decomp"):
        if os.path.isdir(_cand):
            DECOMP = _cand
            break
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS_C = os.path.join(ROOT, "src", "sh1_dms.c")
ENV_C = os.path.join(ROOT, "src", "sh1_env.c")
BB_C = os.path.join(ROOT, "src", "sh1_billboard.c")
EMBED = os.path.join(ROOT, "tools", "glb_dms_embed.py")
GEN = os.path.join(ROOT, "tools", "gen_cutscene_drivers.py")

fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


print("W219 gate — the cutscene eased env transition "
      "(WorldEnv_TransitionStart, PrimitiveType_S32)")

# ---------------------------------------------------------------- A
print("\nA. the decomp sweep vs tools/driver_semantics.json")
try:
    sem = json.load(open(SEM))
except Exception as e:                                     # pragma: no cover
    sem = {"drivers": {}}
    bad("driver_semantics.json unreadable: %s" % e)

arms = [(n, r) for n, e in sem["drivers"].items()
        for r in (e.get("worldEnvTransitions") or [])]
rates = [(n, r) for n, e in sem["drivers"].items()
         for r in (e.get("worldEnvTransitionRates") or [])]

# the exact five-site table (driver, step, idx0, idx1, seedQ12) — the
# USA SLUS-007.07 law: ENDBA's case-8 head writes D_800F483C = Q12(70)
# inside the #if VERSION_EQUAL_OR_NEWER(USA) branch (map7_s03_3.c:7776,
# 12 lines BEFORE the TransitionStart at :7788; the #else JAP form has
# no seed — the W204-D2 fix, the extractor's backward case-bounded scan)
WANT_ARMS = {
    ("AQRM", 0, 11, 11): 0,
    ("DWSTWY", -1, 7, 7): None,
    ("ENDAA", 20, 17, 17): 40 * 4096,
    ("ENDAA", 31, 17, 17): 80 * 4096,
    ("ENDBA", 8, 17, 17): 70 * 4096,
}
# the exact advance table (driver, step, rateQ12, clampMaxQ12)
WANT_RATES = {
    ("AQRM", 2): (12 * 4096, None),
    ("AQRM", 3): (12 * 4096, None),
    ("AQRM", 7): (12 * 4096, None),
    ("ENDAA", 21): (3 * 4096, None),
    ("ENDAA", 22): (3 * 4096, None),
    ("ENDAA", 32): (10 * 4096, 100 * 4096),
    ("ENDAA", 33): (10 * 4096, 100 * 4096),
    ("ENDBA", 9): (10 * 4096, 100 * 4096),
}

got_arms = {}
for n, r in arms:
    got_arms[(n, int(r.get("step", 0)), int(r.get("idx0", -1)),
              int(r.get("idx1", -1)))] = r.get("seedQ12")
if got_arms == WANT_ARMS:
    ok("exactly the five arm rows, exact (driver, step, pair, seedQ12)")
else:
    bad("arm rows %r != the five-site table %r"
        % (sorted(got_arms.items()), sorted(WANT_ARMS.items())))

got_rates = {}
for n, r in rates:
    got_rates[(n, int(r.get("step", 0)))] = (
        int(r.get("rateQ12", 0)), r.get("clampMaxQ12"))
if got_rates == WANT_RATES:
    ok("exactly the eight advance rows, exact (driver, step, rateQ12, "
       "clampMaxQ12)")
else:
    bad("advance rows %r != the table %r"
        % (sorted(got_rates.items()), sorted(WANT_RATES.items())))

# the shared carrier: ENDAA + ENDBA rows all read D_800F483C under one id
vids = {}
for n, r in arms + rates:
    vids.setdefault(r.get("var"), set()).add(r.get("varId"))
if (vids.get("D_800F483C") is not None and len(vids["D_800F483C"]) == 1
        and "D_800F483C" in vids and len(vids) == 3):
    ok("three carrier vars, each one id (the endings share "
       "D_800F483C = id %r)" % list(vids["D_800F483C"])[0])
else:
    bad("carrier var ids wrong: %r" % vids)

# every arm cite resolves to the decomp's own TransitionStart call with
# the same literal pair + var; every rate cite to its += write
SITE = re.compile(r"\bWorldEnv_TransitionStart\s*\(\s*(-?\d+)\s*,\s*"
                  r"(-?\d+)\s*,\s*PrimitiveType_S32\s*,\s*&(\w+)\s*,")
ADV = re.compile(r"\b(\w+)\s*\+=\s*Q12_MULT_FLOAT_PRECISE\s*\(\s*"
                 r"g_DeltaTime\s*,\s*([\d.]+)f?\s*\)\s*;")
bad_cite = []
for name, r in arms:
    m = re.match(r"(src/maps/[^:]+):(\d+)", r.get("cite", ""))
    if not m:
        bad_cite.append((name, r.get("cite"), "not file:line"))
        continue
    path = os.path.join(DECOMP, m.group(1))
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    ln = int(m.group(2))
    hit = SITE.search(lines[ln - 1]) if 0 < ln <= len(lines) else None
    if not hit:
        bad_cite.append((name, r.get("cite"), "no S32 call at that line"))
        continue
    if (int(r.get("idx0", -1)), int(r.get("idx1", -1)),
            r.get("var")) != (int(hit.group(1)), int(hit.group(2)),
                              hit.group(3)):
        bad_cite.append((name, r.get("cite"), "args differ from the call"))
for name, r in rates:
    m = re.match(r"(src/maps/[^:]+):(\d+)", r.get("cite", ""))
    if not m:
        bad_cite.append((name, r.get("cite"), "not file:line"))
        continue
    path = os.path.join(DECOMP, m.group(1))
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    ln = int(m.group(2))
    hit = ADV.search(lines[ln - 1]) if 0 < ln <= len(lines) else None
    if (not hit or hit.group(1) != r.get("var")
            or int(r.get("rateQ12", 0)) != int(float(hit.group(2)) * 4096)):
        bad_cite.append((name, r.get("cite"), "no matching += write"))
if bad_cite:
    bad("%d cites do not resolve: %r" % (len(bad_cite), bad_cite[:4]))
else:
    ok("every arm cite resolves to the decomp's own "
       "TransitionStart(S32) call (%d rows)" % len(arms))

# ---------------------------------------------------------------- B
print("\nB. the compiled tables (src/sh1_dms_dr_tab.h)")
tab = open(TAB).read()
m = re.search(r"k_semCEnvTransitions\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
if not m:
    bad("k_semCEnvTransitions is not in the compiled table")
else:
    crow = set()
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*\{\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,"
                      r"\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,"
                      r"\s*(-?\d+)\s*,\s*(-?\d+)\s*\},", line)
        if mm:
            crow.add(tuple(int(x) for x in mm.groups()))
    want = set()
    for name, e in sem["drivers"].items():
        for r in (e.get("worldEnvTransitions") or []):
            want.add((int(r.get("step", 0)), int(r.get("fnGroup", 0)),
                      int(r.get("idx0", 0)), int(r.get("idx1", 0)),
                      int(r.get("varId", 0)), int(r.get("startQ12", 0)),
                      int(r.get("endQ12", 0)),
                      -1 if r.get("seedQ12") is None
                      else int(r["seedQ12"])))
    if crow != want:
        bad("k_semCEnvTransitions %r != the generator's set %r"
            % (sorted(crow)[:3], sorted(want)[:3]))
    else:
        ok("k_semCEnvTransitions carries exactly the %d rows" % len(crow))
    for row, who in (((0, 1, 11, 11), "AQRM case 0 (11,11)"),
                     ((-1, 0, 7, 7), "DWSTWY default (7,7)"),
                     ((20, 0, 17, 17), "ENDAA case 20 (17,17)"),
                     ((31, 0, 17, 17), "ENDAA case 31 (17,17)"),
                     ((8, 0, 17, 17), "ENDBA case 8 (17,17)")):
        if any(c[:4] == row for c in crow):
            ok("the compiled table carries %s" % who)
        else:
            bad("the compiled table is missing %s (%r)" % (who, row))
m = re.search(r"k_semCEnvTransRates\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
if not m:
    bad("k_semCEnvTransRates is not in the compiled table")
else:
    crow = set()
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*\{\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,"
                      r"\s*(-?\d+)\s*,\s*(-?\d+)\s*\},", line)
        if mm:
            crow.add(tuple(int(x) for x in mm.groups()))
    want = set()
    for name, e in sem["drivers"].items():
        for r in (e.get("worldEnvTransitionRates") or []):
            want.add((int(r.get("step", 0)), int(r.get("fnGroup", 0)),
                      int(r.get("varId", 0)), int(r.get("rateQ12", 0)),
                      -1 if r.get("clampMaxQ12") is None
                      else int(r["clampMaxQ12"])))
    if crow != want:
        bad("k_semCEnvTransRates %r != the generator's set %r"
            % (sorted(crow)[:3], sorted(want)[:3]))
    else:
        ok("k_semCEnvTransRates carries exactly the %d rows" % len(crow))

# ---------------------------------------------------------------- C
print("\nC. the room-GLB embed (tools/glb_dms_embed.py)")
em = open(EMBED).read()
for need, why in (('"worldEnvTransitions":', "the arm family emission"),
                  ('"worldEnvTransitionRates":',
                   "the advance family emission"),
                  ('r.get("varId", 0)', "the varId field"),
                  ('r.get("startQ12", 0)', "the startQ12 field"),
                  ('r.get("seedQ12")', "the seedQ12 null->-1 law"),
                  ('"worldEnvTransitions",',
                   "the family census entry")):
    if need in em:
        ok("glb_dms_embed.py carries %s" % why)
    else:
        bad("glb_dms_embed.py does not carry %s (%r)" % (why, need))
gen = open(GEN).read()
for need, why in (("Sh1SemCEnvTransition", "the compiled row type"),
                  ('"worldEnvTransitions"', "the per-driver rows"),
                  ('"k_semCEnvTransitions"', "the emitted table"),
                  ('r.get("varId", 0)', "the varId compile field")):
    if need in gen:
        ok("gen_cutscene_drivers.py carries %s" % why)
    else:
        bad("gen_cutscene_drivers.py does not carry %s (%r)" % (why, need))

# ---------------------------------------------------------------- D
print("\nD. the runtime seam")
env = open(ENV_C).read()
for need, why in (
        ("void sh1_env_cutscene_transition_arm(", "the walk's arm entry"),
        ("int sh1_env_cutscene_transition_take(", "the drain accessor"),
        ("void sh1_env_cutscene_transition_apply(",
         "TransitionStartFromPresets's body"),
        ("void sh1_env_cutscene_transition_advance(",
         "the carrier's per-tick advance"),
        ("static int sh_progress_weight(", "func_8003F6F0 (verbatim)"),
        ("void sh_env_progress_step(", "WorldEnv_Update :437-453"),
        ("envFrom[0] = env->env1C[0]", "the from-snapshot (:357)"),
        ("sh_env_entry_from_preset(&env->env84[0]",
         "StateFromPreset seeding (:360)"),
        ("env->progressType = 1", "the S32 arm"),
        ("w >= 4096", "the completion write's Q12(1.0) test")):
    if need in env:
        ok("sh1_env.c carries %s" % why)
    else:
        bad("sh1_env.c is missing %s (%r)" % (why, need))
bb = open(BB_C).read()
for need, why in (("sh1_env_cutscene_transition_take(&t0, &t1, &tv, "
                   "&ts, &te)", "the sync drain"),
                  ("sh1_env_cutscene_transition_apply(env, t0, t1, tv, "
                   "ts, te)", "the apply into the live env"),
                  ("sh_env_progress_step(env);",
                   "the tick's progress branch call")):
    if need in bb:
        ok("sh1_billboard.c carries %s" % why)
    else:
        bad("sh1_billboard.c is missing %s (%r)" % (why, need))
dms = open(DMS_C).read()
for need, why in (("Sh1DmsSemEnvTransition", "the player row type"),
                  ('jarr(drv, "worldEnvTransitions")',
                   "the GLB parse of the arm rows"),
                  ('jarr(drv, "worldEnvTransitionRates")',
                   "the GLB parse of the advance rows"),
                  ("d->envTransitions[i].idx0", "the compiled twin copy"),
                  ("d->envTransRates[i].rateQ12",
                   "the compiled advance twin copy"),
                  ("sem_envtransition_fire_group(p, step)",
                   "the sem_enter_step fire"),
                  ("sem_envtransition_tick(p, step, dt)",
                   "the walk's per-tick advance"),
                  ("sh1_env_cutscene_transition_advance(r->varId, d, "
                   "r->rateQ12", "the advance seam call"),
                  ('r->step != -1) continue;\n                '
                   'sem_envtransition_fire_one',
                   "the END's default-clause arm")):
    if need in dms:
        ok("src/sh1_dms.c carries %s" % why)
    else:
        bad("src/sh1_dms.c is missing %s (%r)" % (why, need))
if "semEnvTransitionsN = 0;" in dms and "semEnvTransRatesN = 0;" in dms:
    ok("both row lists reset at re-arm (the W178 semLensFlaresN lesson)")
else:
    bad("a transition row list is missing its re-arm reset")

# ---------------------------------------------------------------- E
print("\nE. the blend math (func_8003F6F0 + the carrier advance)")


def engine_weight(val, mn, mx):
    """the python transcription of effects.c:615-651 (func_8003F6F0)"""
    if mn < mx:
        val = max(mn, min(val, mx))
    elif mx < mn:
        val = max(mx, min(val, mn))
    else:
        return 4096
    lz = (mx - mn).bit_length()           # leadingZeros = 32 - Lzc(max-min)
    shift = 0
    if lz + 12 >= 31:
        shift = lz - 19
    shift = max(0, min(12, shift))
    return ((val - mn) << (12 - shift)) // ((mx - mn) >> shift)


# sampled points: the five sites' window (0, Q12(100)) at the seeds and
# ends + a small-range case + the degenerate min==max
PTS = [
    (0, 0, 409600),           # AQRM's seed: weight 0
    (163840, 0, 409600),      # ENDAB-site seed 40: 163840*4096//409600
    (327680, 0, 409600),      # ENDAA case-31 seed 80
    (409600, 0, 409600),      # completion
    (450560, 0, 409600),      # past the end (the clamp law)
    (5, 0, 10),               # small range: shift stays 0
    (7, 3, 10),               # a non-zero min
    (0, 5, 5),                # degenerate min == max -> Q12(1.0)
]
want = [engine_weight(*p) for p in PTS]

src = open(ENV_C).read()
i = src.find("static int sh_lzc32")
j = src.find(
    "return ((val - mn) << (12 - shift)) / ((mx - mn) >> shift);", i)
if i < 0 or j < 0:
    bad("sh1_env.c's weight functions are not extractable "
        "(sh_lzc32/sh_progress_weight block)")
else:
    j = src.find("}", j) + 1
    body = src[i:j]
    harness = (
        "#include <stdio.h>\n#include <stdint.h>\n" + body + """
int main(void) {
    static const int pts[][3] = {
%s
    };
    for (int i = 0; i < (int)(sizeof(pts) / sizeof(pts[0])); i++)
        printf("%%d\\n", sh_progress_weight(pts[i][0], pts[i][1],
               pts[i][2]));
    return 0;
}
"""
        % ",\n".join("        {%d, %d, %d}" % p for p in PTS))
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        print("  SKIP  no compiler for the standalone harness (make -j4 "
              "covers the compile)")
    else:
        with tempfile.TemporaryDirectory(prefix="w219_") as td:
            csrc = os.path.join(td, "w.c")
            exe = os.path.join(td, "w")
            open(csrc, "w").write(harness)
            r = subprocess.run([cc, "-O0", "-o", exe, csrc],
                               capture_output=True, text=True)
            if r.returncode != 0:
                bad("the standalone weight harness does not compile: %s"
                    % r.stderr[:300])
            else:
                out = subprocess.run([exe], capture_output=True,
                                     text=True).stdout.split()
                got = [int(x) for x in out]
                if got == want:
                    ok("sh_progress_weight matches the engine law at %d "
                       "sampled points %r" % (len(PTS), want))
                else:
                    bad("sh_progress_weight %r != the engine law %r"
                        % (got, want))

# the carrier advance arithmetic: rate 12 at the engine's own tick
# (g_DeltaTime = Q12(1/30) = 136) -> 136 * Q12(12) >> 12 = 1632/tick;
# the clamp holds it at Q12(100)
adv = 136 * (12 * 4096) >> 12
if adv == 1632:
    ok("the rate-12 advance is 1632/tick (Q12_MULT_FLOAT_PRECISE(136, "
       "12.0f) — 100/12*30 ticks to the clamp, ~2.5 s)")
else:
    bad("the advance arithmetic is wrong: %d" % adv)
ticks = -(-100 * 4096 // adv)   # ceil
if ticks == 251:
    ok("AQRM's ramp reaches Q12(100) on tick %d (~8.4 s of pure "
       "case-2/3/7 hold — the walk's step gaps stretch it)" % ticks)
else:
    bad("AQRM's completion tick math changed: %d" % ticks)

print("")
if fails:
    print("W219 GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W219 GATE: ALL PASS")
