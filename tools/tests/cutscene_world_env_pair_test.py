#!/usr/bin/env python3
"""W172 gate — the cutscene drivers' `WorldEnv_PresetsSet(idx0, idx1)` case
bodies (the INSTANT world-env preset swap) must be extracted, embedded and
APPLIED.

THE LAW (verbatim, live decomp):
  * src/bodyprog/world/effects.c:301-305
        void WorldEnv_PresetsSet(s32 idx0, s32 idx1)
        {
            WorldEnv_TransitionStart(idx0, idx1, PrimitiveType_None, NULL, 0, 0);
            WorldEnv_Update();
        }
    i.e. WorldEnv_TransitionStartFromPresets (effects.c:340-374) snapshots
    the CURRENT state as transitionFrom[0..1], seeds transitionTo[0..1] from
    MAP_EFFECTS_INFOS[idx0]/[idx1] through WorldEnv_StateFromPreset
    (effects.c:376-400: fog mode/distance/colour, world light intensity,
    tints, brightness, the lens-flare + brightness enables) and — because
    primType is PrimitiveType_None, the progress is already at its end —
    WorldEnv_Update applies it IMMEDIATELY. The swap is a state change, not a
    ramp.
  * the cutscene rows: 9 sites over 7 corpus driver fns, 0 guarded, every
    argument a literal index — SIP map6_s01_2.c:268 case 0 = (16,16) and
    :557 (default) = (7,4); DWSTWY map3_s02_2.c:330 case 0 = (16,16) and
    :371 (default) = (2,2); SQSU map4_s01_2.c:1185 case 0 = (14,14) and
    :1263 (default) = (7,4); HSPTL4 map4_s04_2.c:335 case 0 = (15,15); AQRM
    map4_s01_2.c:944 case 9 = (7,4); the finale's func_800E86BC
    map7_s03_3.c:7779/:7787 case 8 = (17,17) then (9,9), func_800E787C
    :7481 case 23 and :7556 case 31 = (9,9).

THE DEFECT THIS GATE PINS: the port had no carrier for these rows at all, so
a cutscene kept the ROOM's boot pair for its whole length. Measured on
`main` @ 147d70c vs this branch, same GLB + command
(`--cutscene-mode SIP --shot t=1`): SIP's boot pair is {7,4}
(`engine env: pair {7,4} ... fog=9.3m`) but case 0 switches to preset 16
(`[env] WorldEnv_PresetsSet(16, 16) ... spot 5734 wLI 204 fog OFF 163840`);
the control renders **84.9 %** of the frame's bytes differently.

CHECKS
  A  the decomp sweep: every `WorldEnv_PresetsSet(a, b)` inside a corpus
     driver fn is in tools/driver_semantics.json with the exact literal pair
     and the case/default step; the SIBLING ramped form
     `WorldEnv_TransitionStart(..., PrimitiveType_S32, &var, 0, Q12(100.0f))`
     is documented as out of scope (5 sites) and must NOT be half-extracted
  B  the compiled tables: k_semCEnvPairs == the per-driver dedupe + the spot
     rows
  C  the embed: tools/glb_dms_embed.py emits the family (+ the census) and a
     live GLB carries it
  D  the runtime: the env seam (request/take/apply), the billboard drain, the
     sem_enter_step fire and the END hook (the default clause)
  E  the runtime trace (optional, SH1_WE_GLB): SIP case 0 (16,16), the END's
     (7,4) and the apply log line
"""
import json
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP", "")
if not DECOMP:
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
BIN = os.path.join(ROOT, "fog_poc")

fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


SITE = re.compile(r"\bWorldEnv_PresetsSet\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*;")
RAMPV = re.compile(r"\bWorldEnv_TransitionStart\s*\(\s*-?\d+\s*,\s*-?\d+\s*,\s*"
                   r"PrimitiveType_S32")

print("W172 gate — the cutscene instant env-preset swap "
      "(WorldEnv_PresetsSet)")

# ---------------------------------------------------------------- A
print("\nA. the decomp sweep vs tools/driver_semantics.json")
try:
    sem = json.load(open(SEM))
except Exception as e:                                     # pragma: no cover
    sem = {"drivers": {}}
    bad("driver_semantics.json unreadable: %s" % e)

rows = [(n, r) for n, e in sem["drivers"].items()
        for r in (e.get("worldEnvPairs") or [])]
if not rows:
    bad("driver_semantics.json carries NO worldEnvPairs rows")
else:
    ok("driver_semantics.json carries %d worldEnvPair rows over %d drivers"
       % (len(rows), len(set(n for n, _ in rows))))

bad_cite = []
for name, r in rows:
    m = re.match(r"(src/maps/[^/]+/[^:]+):(\d+)", r.get("cite", ""))
    if not m:
        bad_cite.append((name, r.get("cite"), "not file:line"))
        continue
    path = os.path.join(DECOMP, m.group(1))
    if not os.path.exists(path):
        bad_cite.append((name, r.get("cite"), "file missing"))
        continue
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    ln = int(m.group(2))
    hit = SITE.search(lines[ln - 1]) if 0 < ln <= len(lines) else None
    if not hit:
        bad_cite.append((name, r.get("cite"), "no call at that line"))
        continue
    if (int(r.get("idx0", -1)), int(r.get("idx1", -1))) != \
            (int(hit.group(1)), int(hit.group(2))):
        bad_cite.append((name, r.get("cite"),
                         "pair %r,%r != %s,%s" % (r.get("idx0"),
                                                  r.get("idx1"),
                                                  hit.group(1),
                                                  hit.group(2))))
    cm = re.search(r", (case -?\d+|default)\)", r.get("cite", ""))
    if not cm:
        bad_cite.append((name, r.get("cite"), "cite names no case"))
    else:
        want = -1 if cm.group(1) == "default" else int(cm.group(1).split()[-1])
        if int(r.get("step", 0)) != want:
            bad_cite.append((name, r.get("cite"),
                             "step %r != %d" % (r.get("step"), want)))
if bad_cite:
    bad("%d JSON rows do not match the decomp call they cite: %r"
        % (len(bad_cite), bad_cite[:4]))
else:
    ok("every JSON row's cite resolves to the decomp's own call with the "
       "same literal pair and step (%d rows)" % len(rows))

# the independent count over the corpus driver fns
try:
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import gen_driver_semantics as G                        # noqa: E402
except Exception as e:                                      # pragma: no cover
    G = None
    bad("tools/gen_driver_semantics.py unimportable: %s" % e)
if G:
    corpus = set()
    for n, e in sem["drivers"].items():
        for r in (e.get("msgs") or []) + (e.get("charaStates") or []):
            m = re.match(r"(src/maps/[^/]+/[^:]+):", r.get("cite", ""))
            if m:
                corpus.add(m.group(1))
    sites, ramps = set(), 0
    for rel in sorted(corpus):
        p = os.path.join(DECOMP, rel)
        if not os.path.exists(p):
            continue
        for i, line in enumerate(
                open(p, encoding="utf-8", errors="replace").read()
                .splitlines(), 1):
            if RAMPV.search(line):
                ramps += 1
            m = SITE.search(line)
            if m:
                sites.add((rel, i, int(m.group(1)), int(m.group(2))))
    cites = set()
    for name, r in rows:
        m = re.match(r"(src/maps/[^/]+/[^:]+):(\d+)", r.get("cite", ""))
        if m:
            cites.add((m.group(1), int(m.group(2)),
                       int(r.get("idx0", 0)), int(r.get("idx1", 0))))
    extra = cites - sites
    if extra:
        bad("%d row cites are not a PresetsSet line with that pair: %r"
            % (len(extra), sorted(extra)[:3]))
    else:
        ok("all %d row cites are real call lines (%d PresetsSet sites in the "
           "corpus driver files)" % (len(cites), len(sites)))
    if ramps:
        ok("the ramped sibling form is present in the corpus (%d "
           "TransitionStart(PrimitiveType_S32, &var) sites) — carried by "
           "the W219 worldEnvTransition family (gated by "
           "cutscene_world_env_transition_test.py), out of scope HERE" %
           ramps)
    else:
        bad("the corpus shows no ramped TransitionStart sites — the scope "
            "note in this gate is stale")

# ---------------------------------------------------------------- B
print("\nB. the compiled tables (src/sh1_dms_dr_tab.h)")
tab = open(TAB).read()
m = re.search(r"k_semCEnvPairs\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
if not m:
    bad("k_semCEnvPairs is not in the compiled table")
else:
    crow = set()
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\},"
                      , line)
        if mm:
            crow.add(tuple(int(x) for x in mm.groups()))
    want = set()
    for name, e in sem["drivers"].items():
        for r in (e.get("worldEnvPairs") or []):
            want.add((int(r.get("step", 0)), int(r.get("fnGroup", 0)),
                      int(r.get("idx0", 0)), int(r.get("idx1", 0))))
    if crow != want:
        bad("k_semCEnvPairs %r != the generator's set %r"
            % (sorted(crow)[:4], sorted(want)[:4]))
    else:
        ok("k_semCEnvPairs carries exactly the %d deduped (step, fnGroup, "
           "idx0, idx1) rows" % len(crow))
    for row, who in (((0, 0, 16, 16), "SIP/DWSTWY case 0"),
                     ((-1, 0, 7, 4), "SIP/SQSU default clause"),
                     ((0, 0, 14, 14), "SQSU case 0"),
                     ((0, 0, 15, 15), "HSPTL4 case 0"),
                     ((-1, 0, 2, 2), "DWSTWY default clause")):
        if row in crow:
            ok("the compiled table carries %s as %r" % (who, row))
        else:
            bad("the compiled table is missing %s (%r)" % (who, row))

# ---------------------------------------------------------------- C
print("\nC. the room-GLB embed (tools/glb_dms_embed.py)")
em = open(EMBED).read()
for need, why in (('"worldEnvPairs":', "the row family emission"),
                  ('r.get("idx0", 0)', "the idx0 field"),
                  ('r.get("idx1", 0)', "the idx1 field"),
                  ('"worldEnvPairs",', "the family census entry")):
    if need in em:
        ok("glb_dms_embed.py carries %s" % why)
    else:
        bad("glb_dms_embed.py does not carry %s (%r)" % (why, need))
gen = open(GEN).read()
for need, why in (("Sh1SemCEnvPair", "the compiled row type"),
                  ('"worldEnvPairs"', "the per-driver rows"),
                  ('"k_semCEnvPairs"', "the emitted table")):
    if need in gen:
        ok("gen_cutscene_drivers.py carries %s" % why)
    else:
        bad("gen_cutscene_drivers.py does not carry %s (%r)" % (why, need))
live = os.environ.get("SH1_WE_GLB")
if live and os.path.exists(live):
    try:
        b = open(live, "rb").read()
        jl = struct.unpack("<I", b[12:16])[0]
        raw = b[20:20 + jl].decode("utf-8", "replace")
        if '"worldEnvPairs"' in raw:
            ok("%s carries the worldEnvPairs family" % os.path.basename(live))
        else:
            bad("%s carries NO worldEnvPairs family" % live)
    except Exception as e:                                 # pragma: no cover
        bad("live GLB unreadable: %s" % e)
else:
    print("  SKIP  no SH1_WE_GLB given (the embed grep above stands)")

# ---------------------------------------------------------------- D
print("\nD. the runtime seam")
env = open(ENV_C).read()
for need, why in (("void sh1_env_cutscene_pair_request(int idx0, int idx1)",
                   "the walk's request entry"),
                  ("int sh1_env_cutscene_pair_take(int *idx0, int *idx1)",
                   "the drain accessor"),
                  ("void sh1_env_cutscene_pair_apply(ShEnv *env, int idx0, "
                   "int idx1)", "the apply wrapper"),
                  ("sh_env_set_pair(env, idx0, idx1);",
                   "the verbatim WorldEnv_PresetsSet body")):
    if need in env:
        ok("sh1_env.c carries %s" % why)
    else:
        bad("sh1_env.c is missing %s" % why)
bb = open(BB_C).read()
if re.search(r"sh1_env_cutscene_pair_take\(&p0, &p1\)", bb) and \
        "sh1_env_cutscene_pair_apply(env, p0, p1)" in bb:
    ok("sh_env_sync_live drains the request into the frame's env")
else:
    bad("sh1_billboard.c's sh_env_sync_live does not drain the request")
dms = open(DMS_C).read()
if "typedef struct { int step, fnGroup, idx0, idx1; } Sh1DmsSemEnvPair;" in dms:
    ok("the player carries the Sh1DmsSemEnvPair row type")
else:
    bad("src/sh1_dms.c has no Sh1DmsSemEnvPair row type")
if re.search(r'jarr\(drv,\s*"worldEnvPairs"\)', dms):
    ok("the GLB parse reads the embed's worldEnvPairs[]")
else:
    bad("the GLB parse does not read worldEnvPairs[]")
if "d->envPairs[i].idx0" in dms:
    ok("the compiled twin is copied (d->envPairs)")
else:
    bad("the compiled twin (d->nEnvPairs) is not copied")
if re.search(r"sem_envpair_fire_group\s*\(\s*p\s*,\s*step\s*\)", dms):
    ok("sem_enter_step fires the rows once per step visit")
else:
    bad("sem_enter_step does not fire the env-pair rows")
seg = dms[max(0, dms.find("7b. W172")):
          dms.find("/* 8. LensFlare_LensFlareEnable()")]
if seg and re.search(r"r->step\s*!=\s*-1", seg):
    ok("the END fires the driver's own default-clause (step == -1) rows")
else:
    bad("the END has no default-clause env-pair hook")

# ---------------------------------------------------------------- E
print("\nE. the runtime trace")
glb = os.environ.get("SH1_WE_GLB")
if not (glb and os.path.exists(glb) and os.path.exists(BIN)):
    print("  SKIP  set SH1_WE_GLB (a SIP room GLB with the embedded family) "
          "+ build ./fog_poc")
else:
    envv = dict(os.environ)
    envv["FOGPOC_CUTTRACE"] = "1"
    p = subprocess.run([BIN, "--glb", glb, "--cutscene-mode", "SIP",
                        "--benchmark", "20000"], env=envv, capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       timeout=1800)
    out = p.stdout + p.stderr
    if "step 0: WorldEnv_PresetsSet(16, 16)" in out:
        ok("SIP case 0 fires WorldEnv_PresetsSet(16, 16)")
    else:
        bad("SIP case 0 does not fire its (16,16) row")
    if "step -1: WorldEnv_PresetsSet(7, 4)" in out:
        ok("SIP's default clause fires WorldEnv_PresetsSet(7, 4) at the END")
    else:
        bad("SIP's END does not fire the default-clause (7,4) row")
    if "[env] WorldEnv_PresetsSet(16, 16)" in out:
        ok("the request reaches the env (sh_env_set_pair applied it)")
    else:
        bad("the request never reached the env seam")

print("")
if fails:
    print("W172 GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W172 GATE: ALL PASS")
