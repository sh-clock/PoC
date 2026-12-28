#!/usr/bin/env python3
"""W171 gate — the cutscene drivers' `LensFlare_LensFlareDisable()` /
`LensFlare_LensFlareEnable()` case bodies must be extracted, embedded and
APPLIED (the flare + water-shimmer inhibit the engine holds during a
cutscene).

THE LAW (verbatim, live decomp):
  * src/bodyprog/fx/lens_flare.c:36-39
        void LensFlare_LensFlareDisable(void)
        {
            g_LensFlareWork.flare_inhibit_f = true;
        }
    src/bodyprog/fx/lens_flare.c:41-44
        void LensFlare_LensFlareEnable(void)
        {
            g_LensFlareWork.flare_inhibit_f = false;
        }
  * the flag is the exec's FIRST gate after the call gate —
        if (!g_LensFlareWork.flare_inhibit_f)   (lens_flare.c:50-52)
    — so the whole flare draw (and, through the same flag, the water
    shimmer walk) is skipped for as long as it stays true.
  * it is reset ONLY by a map load: shLensFlareInit (lens_flare.c:28-35)
    clears flare_inhibit_f; nothing else clears it.
  * the CUTSCENE writes are case bodies: 36 sites over 18 corpus drivers,
    0 guarded — 12 drivers Disable in their first case and Enable in
    their own default clause (AMUSE2 map6_s04_2.c:2767 -> :3164, AQSH1
    map4_s01_2.c:387 -> :641, ...), GARAGE1 (map5_s03_2.c:406/531 ->
    :579) and NURSE2 (map7_s01_2.c:445/460 -> :539) toggle mid-cutscene,
    AMUSE1 disables at case 21 (map6_s04_2.c:2619 -> :2668), and AQRM
    (map4_s01_2.c:856) and HSPTL4 (map4_s04_2.c:326) disable and NEVER
    enable — their default clauses carry no Enable at all.

THE DEFECT THIS GATE PINS: the port carried only the Enable half
(sh1_lens_flare.c sh1_lens_flare_enable), called unconditionally from
the shared END stack — so every cutscene whose driver disables the flare
drew it anyway, and the two drivers that never re-enable were forced
back on at the END. Measured on the pre-fix tree (`FOGPOC_W171LF`
harness at the fx_pass gate, same GLB and command): AMUSE2 t=2 ->
flareInhibit=0; the fixed tree -> flareInhibit=1.

CHECKS
  A  the decomp sweep: every `LensFlare_LensFlare(Disable|Enable)()`
     inside a corpus driver fn is in tools/driver_semantics.json with
     the right (step, set) and the row's own cite
  B  the compiled tables: src/sh1_dms_dr_tab.h's k_semCLensFlares row
     set (the fnGroup/step/set dedupe) and the per-driver spans
  C  the embed: tools/glb_dms_embed.py emits the family (the row fields
     + the census list) and — when an embedded GLB exists — the GLB's
     extras actually carry it
  D  the runtime: the parse + the compiled copy + the sem_enter_step
     fire + the END law (the driver's own step==-1 rows, NEVER an
     unconditional enable), and the carrier reaches the fx gate
  E  the two-sided runtime trace (when a GLB with the family is given
     via SH1_LF_GLB): AMUSE2's case-0 Disable fires, its default clause
     re-enables at the END, and AQRM's END takes the no-row branch
     (the engine leaves flare_inhibit_f set)
"""
import json
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP", "/home/user/decom")
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS_C = os.path.join(ROOT, "src", "sh1_dms.c")
FLARE_C = os.path.join(ROOT, "src", "sh1_lens_flare.c")
EMBED = os.path.join(ROOT, "tools", "glb_dms_embed.py")
GEN = os.path.join(ROOT, "tools", "gen_cutscene_drivers.py")
BIN = os.path.join(ROOT, "fog_poc")

fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


SITE = re.compile(r"\bLensFlare_LensFlare(Disable|Enable)\s*\(\s*\)\s*;")

print("W171 gate — the cutscene lens-flare inhibit "
      "(LensFlare_LensFlareDisable/Enable)")

# ---------------------------------------------------------------- A
print("\nA. the decomp sweep vs tools/driver_semantics.json")
try:
    sem = json.load(open(SEM))
except Exception as e:                                  # pragma: no cover
    sem = {"drivers": {}}
    bad("driver_semantics.json unreadable: %s" % e)

rows = [(n, r) for n, e in sem["drivers"].items()
        for r in (e.get("lensFlares") or [])]
if not rows:
    bad("driver_semantics.json carries NO lensFlares rows")
else:
    ok("driver_semantics.json carries %d lensFlare rows over %d drivers"
       % (len(rows), len(set(n for n, _ in rows))))

# the JSON rows' cites must resolve to the decomp's own call, with the
# same polarity, and the step must be the case the cite names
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
    line = open(path, encoding="utf-8", errors="replace").read().splitlines()
    ln = int(m.group(2))
    if ln < 1 or ln > len(line) or not SITE.search(line[ln - 1]):
        bad_cite.append((name, r.get("cite"), "no call at that line"))
        continue
    want_set = 1 if SITE.search(line[ln - 1]).group(1) == "Disable" else 0
    if int(r.get("set", -1)) != want_set:
        bad_cite.append((name, r.get("cite"),
                         "set %r != %d" % (r.get("set"), want_set)))
    cm = re.search(r", (case -?\d+|default)\)", r.get("cite", ""))
    if not cm:
        bad_cite.append((name, r.get("cite"), "cite names no case"))
    else:
        want_step = -1 if cm.group(1) == "default" else int(
            cm.group(1).split()[-1])
        if int(r.get("step", 0)) != want_step:
            bad_cite.append((name, r.get("cite"),
                             "step %r != %d" % (r.get("step"), want_step)))
if bad_cite:
    bad("%d JSON rows do not match the decomp call they cite: %r"
        % (len(bad_cite), bad_cite[:4]))
else:
    ok("every JSON row's cite resolves to the decomp's own call with the "
       "same polarity and step (%d rows)" % len(rows))

# the independent count: the corpus driver fns' own bodies
try:
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import gen_driver_semantics as G                       # noqa: E402
except Exception as e:                                     # pragma: no cover
    G = None
    bad("tools/gen_driver_semantics.py unimportable: %s" % e)
if G:
    corpus = set()
    for n, e in sem["drivers"].items():
        for f in (e.get("driverFns") or []):
            f = f if isinstance(f, str) else f.get("fn", "")
            m = re.match(r"([^:]+\.c):", str(f))
            if m:
                corpus.add(m.group(1).split("/")[-1])
    files = set()
    for n, e in sem["drivers"].items():
        for r in (e.get("msgs") or []) + (e.get("charaStates") or []):
            m = re.match(r"(src/maps/[^/]+/[^:]+):", r.get("cite", ""))
            if m:
                files.add(m.group(1))
    sites = set()
    for rel in sorted(files):
        p = os.path.join(DECOMP, rel)
        if not os.path.exists(p):
            continue
        for i, line in enumerate(
                open(p, encoding="utf-8", errors="replace").read()
                .splitlines(), 1):
            if SITE.search(line):
                sites.add((rel, i))
    cites = set()
    for name, r in rows:
        m = re.match(r"(src/maps/[^/]+/[^:]+):(\d+)", r.get("cite", ""))
        if m:
            cites.add((m.group(1), int(m.group(2))))
    extra = cites - sites
    if extra:
        bad("%d row cites are not a LensFlare call line in the corpus: %r"
            % (len(extra), sorted(extra)[:3]))
    else:
        ok("all %d row cites are real call lines (%d call sites in "
           "the corpus driver FILES, driver fns + gameplay fns)"
           % (len(cites), len(sites)))
    # the census the PR body quotes
    by_driver = {}
    for name, r in rows:
        by_driver.setdefault(name, []).append(r)
    dis_only = sorted(n for n, rs in by_driver.items()
                      if any(r["set"] == 1 for r in rs) and
                      not any(r["set"] == 0 for r in rs))
    if dis_only != ["AQRM", "HSPTL4"]:
        bad("the disable-without-enable drivers are %r, expected "
            "['AQRM', 'HSPTL4']" % (dis_only,))
    else:
        ok("AQRM + HSPTL4 are the two drivers that disable and never "
           "re-enable (their default clauses carry no Enable)")

# the verbatim polarity in the port's seam
fl = open(FLARE_C).read()
if re.search(r"void\s+sh1_lens_flare_disable\s*\(\s*void\s*\)\s*\{\s*"
             r"g_flaresys\.flareInhibit\s*=\s*1\s*;\s*\}", fl):
    ok("sh1_lens_flare_disable() sets flareInhibit = 1 "
       "(lens_flare.c:36-39)")
else:
    bad("src/sh1_lens_flare.c has no sh1_lens_flare_disable() setting "
        "flareInhibit = 1")
if re.search(r"void\s+sh1_lens_flare_enable\s*\(\s*void\s*\)\s*\{\s*"
             r"g_flaresys\.flareInhibit\s*=\s*0\s*;\s*\}", fl):
    ok("sh1_lens_flare_enable() clears flareInhibit (lens_flare.c:41-44)")
else:
    bad("sh1_lens_flare_enable() no longer clears flareInhibit")

# ---------------------------------------------------------------- B
print("\nB. the compiled tables (src/sh1_dms_dr_tab.h)")
tab = open(TAB).read()
m = re.search(r"k_semCLensFlares\[\]\s*=\s*\{(.*?)\n\};", tab, re.S)
if not m:
    bad("k_semCLensFlares is not in the compiled table")
else:
    crow = set()
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\s*\},", line)
        if mm:
            crow.add(tuple(int(x) for x in mm.groups()))
    # the generator's law: per-driver dedupe on (fnGroup, step, set)
    want = set()
    for name, e in sem["drivers"].items():
        seen = set()
        for r in (e.get("lensFlares") or []):
            k = (int(r.get("step", 0)), int(r.get("fnGroup", 0)),
                 1 if r.get("set") else 0)
            if k in seen:
                continue
            seen.add(k)
            want.add(k)
    if crow != want:
        bad("k_semCLensFlares rows %r != the generator's dedupe %r"
            % (sorted(crow)[:4], sorted(want)[:4]))
    else:
        ok("k_semCLensFlares carries exactly the %d deduped (step, "
           "fnGroup, set) rows" % len(crow))
    # the spot rows the PR names
    for want_row, who in (((0, 0, 1), "AMUSE2 case 0"),
                          ((-1, 0, 0), "a default-clause Enable"),
                          ((21, 0, 1), "AMUSE1 case 21"),
                          ((29, 0, 0), "GARAGE1 case 29")):
        if want_row in crow:
            ok("the compiled table carries %s as %r" % (who, want_row))
        else:
            bad("the compiled table is missing %s (%r)" % (who, want_row))

# ---------------------------------------------------------------- C
print("\nC. the room-GLB embed (tools/glb_dms_embed.py)")
em = open(EMBED).read()
for need, why in (('"lensFlares":', "the row family emission"),
                  ('r.get("set")', "the set field"),
                  ('"lensFlares",', "the family census entry")):
    if need in em:
        ok("glb_dms_embed.py carries %s" % why)
    else:
        bad("glb_dms_embed.py does not carry %s (%r)" % (why, need))
gen = open(GEN).read()
for need, why in (("Sh1SemCLensFlare", "the compiled row type"),
                  ('"lensFlares"', "the per-driver rows"),
                  ('"k_semCLensFlares"', "the emitted table")):
    if need in gen:
        ok("gen_cutscene_drivers.py carries %s" % why)
    else:
        bad("gen_cutscene_drivers.py does not carry %s (%r)" % (why, need))
# a live GLB, when present
live = os.environ.get("SH1_LF_GLB")
if live and os.path.exists(live):
    try:
        b = open(live, "rb").read()
        jl = struct.unpack("<I", b[12:16])[0]
        raw = b[20:20 + jl].decode("utf-8", "replace")
        if '"lensFlares"' in raw:
            n = raw.count('"lensFlares"')
            ok("%s carries the lensFlares family (%d driver node(s))"
               % (os.path.basename(live), n))
        else:
            bad("%s carries NO lensFlares family" % live)
    except Exception as e:                                  # pragma: no cover
        bad("live GLB unreadable: %s" % e)
else:
    print("  SKIP  no SH1_LF_GLB given (the embed grep above stands)")

# ---------------------------------------------------------------- D
print("\nD. the runtime (src/sh1_dms.c)")
dms = open(DMS_C).read()
if "typedef struct { int step, fnGroup, set; } Sh1DmsSemLensFlare;" in dms:
    ok("the player carries the Sh1DmsSemLensFlare row type")
else:
    bad("src/sh1_dms.c has no Sh1DmsSemLensFlare row type")
if re.search(r'jarr\(drv,\s*"lensFlares"\)', dms):
    ok("the GLB parse reads the embed's lensFlares[]")
else:
    bad("the GLB parse does not read lensFlares[]")
if "d->lensFlares[i].set" in dms:
    ok("the compiled twin is copied (d->lensFlares)")
else:
    bad("the compiled twin (d->nLensFlares) is not copied")
if re.search(r"sem_lensflare_fire_group\s*\(\s*p\s*,\s*step\s*\)", dms):
    ok("sem_enter_step fires the rows once per step visit")
else:
    bad("sem_enter_step does not fire the lens-flare rows")
# the END law: the -1 rows, and NEVER an unconditional enable
tail = dms[dms.index("the END: g_Cutscene_Timer = NO_VALUE")
           if "the END: g_Cutscene_Timer = NO_VALUE" in dms else 0:]
seg = dms[max(0, dms.find("/* 8. LensFlare_LensFlareEnable()")):
          dms.find("/* 9. Game_FlashlightAttribsSet()")]
if not seg:
    bad("the END's step 8 block is missing")
else:
    if re.search(r"r->step\s*!=\s*-1", seg):
        ok("the END fires only the driver's own step==-1 rows")
    else:
        bad("the END does not select the driver's step==-1 rows")
    if "sh1_lens_flare_enable();" in seg:
        bad("the END still calls sh1_lens_flare_enable() "
            "unconditionally — AQRM/HSPTL4 would be forced back on")
    else:
        ok("the END carries no unconditional sh1_lens_flare_enable()")
    if "LEFT AS" in seg and "THE LAST CASE SET IT" in seg:
        ok("the END names the no-row law (the flag stays as the last "
           "case set it)")
    else:
        bad("the END does not handle the no-row case")

# ---------------------------------------------------------------- E
print("\nE. the two-sided runtime trace")
glb = os.environ.get("SH1_LF_GLB")
aqrm_glb = os.environ.get("SH1_LF_AQRM_GLB")
if not (glb and os.path.exists(glb) and os.path.exists(BIN)):
    print("  SKIP  set SH1_LF_GLB (an AMUSE2 room GLB with the embedded "
          "family) + build ./fog_poc")
else:
    def run(args, keys):
        env = dict(os.environ)
        env["FOGPOC_CUTTRACE"] = "1"
        p = subprocess.run([BIN] + args, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=900)
        out = p.stdout + p.stderr
        return [l for l in out.splitlines() if any(k in l for k in keys)]

    ls = run(["--glb", glb, "--cutscene-mode", "AMUSE2",
              "--benchmark", "3000"],
             ["LensFlare_LensFlareDisable", "LensFlare_LensFlareEnable"])
    dis = [l for l in ls if "Disable" in l and "step 0:" in l]
    en = [l for l in ls if "Enable" in l and "step -1:" in l]
    if dis:
        ok("AMUSE2 case 0 fires LensFlare_LensFlareDisable()")
    else:
        bad("AMUSE2 case 0 does not fire the Disable row")
    if en:
        ok("AMUSE2's default clause re-enables at the END")
    else:
        bad("AMUSE2's END does not fire the Enable row")
    if aqrm_glb and os.path.exists(aqrm_glb):
        ls = run(["--glb", aqrm_glb, "--cutscene-mode", "AQRM",
                  "--benchmark", "4000"],
                 ["LEFT AS THE LAST CASE SET IT"])
        if ls:
            ok("AQRM's END takes the no-row branch (no Enable exists)")
        else:
            bad("AQRM's END did not take the no-row branch")

print("")
if fails:
    print("W171 GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W171 GATE: ALL PASS")
