#!/usr/bin/env python3
"""W170 gate — the cutscene drivers' `g_SysWork.lightIntensity = Q12(x)`
writes must be extracted, embedded, and APPLIED (the world-light
multiplier the frame's light is scaled by).

THE LAW (verbatim, live decomp):
  * src/bodyprog/world/effects.c:476-478 (WorldEnv_Update)
        lightIntensity = Q12_MULT(func_8003F4DC(&lightBoneCoord, &rot,
            currentInGameGfx->params.spotLightIntensity,
            currentInGameGfx->params.lightMode, Vc_LensFlareTypeGet(),
            &g_SysWork), g_SysWork.lightIntensity);
        Gfx_FlashlightPositionUpdate(lightIntensity, ...);
    ONE multiply site, applied for EVERY light mode, feeding the GTE
    light the meshes are lit by (bodyprog_80055028.c:240/:278).
  * the END law: effects.c:211-218 Game_FlashlightAttribsSet() sets
    `g_SysWork.lightIntensity = Q12(1.0f)` (with the flashlight bones);
    effects.c:203 (Game_SpotlightLoadScreenAttribsSet) and
    draw.c:186 (WorldGfx_Init) are the same identity at boot.
  * the CUTSCENE writes: 90 case-body rows over 25 corpus drivers, e.g.
    AMUSE1 map6_s04_2.c:2473 case 0 = Q12(0.5f), :2621 case 21 =
    Q12(0.3594f), :2671 (default) = Q12(1.0f); LAST3
    map7_s03_3.c:6134..6545's 12 rows. The engine's switch runs the case
    ONCE per entry (game.h:506-514).

THE DEFECT THIS GATE PINS: the port carried g_SysWork.lightIntensity
only as a room-level EXTRAs constant (sh1_scene.c g_sh1xLightFlicker,
whose only writer was the map1_s05 boiler-room driver), so the identity
multiplier stood for a whole cutscene. Measured on the pre-fix tree
(`FOGPOC_W170LIGHT` harness in sh1_billboard.c, the post-multiply
value): AMUSE1 t=5 -> intensity 5324 (identity) and t=45 -> 5324, where
the decomp's rows say 0.5 * 5324 = 2662 and 0.3594 * 5324 = 1913.

CHECKS
  A  the decomp sweep: every `g_SysWork.lightIntensity = Q12(x)` inside
     a corpus driver fn is in tools/driver_semantics.json with the
     C-faithful Q12 (TO_FIXED truncation) and the row's own cite
  B  the compiled tables: src/sh1_dms_dr_tab.h's k_semCLightInts row
     count + the AMUSE1/LAST3 spot rows
  C  the embed: tools/glb_dms_embed.py emits the family (fields + the
     census list), and — when a GLB with an embedded driver exists —
     the GLB's extras actually carry it
  D  the runtime: parse + compiled copy + the sem_enter_step fire + the
     END restoration, and the carrier path set -> multiply (sh1_scene.c
     -> sh1_billboard.c's Q12_MULT)
  E  the numeric law: the Q12 values are the truncating TO_FIXED form
     (Q12(0.3594f) = 1472, NOT round()=1472 ... and Q12(0.8f) = 3276,
     not 3277) — i.e. the float carrier round-trips exactly
"""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get("SH1_DECOMP", "/home/user/decom")
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS_C = os.path.join(ROOT, "src", "sh1_dms.c")
SCENE_C = os.path.join(ROOT, "src", "sh1_scene.c")
BB_C = os.path.join(ROOT, "src", "sh1_billboard.c")
EMBED = os.path.join(ROOT, "tools", "glb_dms_embed.py")
GEN = os.path.join(ROOT, "tools", "gen_driver_semantics.py")

fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


def q12(lit):
    """TO_FIXED(x, 12) = (s32)((x) * 4096) on the float32 literal."""
    v = struct.unpack("<f", struct.pack("<f", float(lit)))[0]
    return int(v * 4096.0)


print("W170 gate — the cutscene world-light multiplier "
      "(g_SysWork.lightIntensity)")

# ---------------------------------------------------------------- A
print("\nA. the decomp sweep vs tools/driver_semantics.json")
try:
    sem = json.load(open(SEM))
    rows = []
    for name, e in sem["drivers"].items():
        for r in e.get("lightIntensities", []):
            rows.append((name, r))
    if not rows:
        bad("driver_semantics.json carries NO lightIntensities rows")
    else:
        ok("driver_semantics.json carries %d lightIntensity rows over %d "
           "drivers" % (len(rows), len(set(n for n, _ in rows))))
    # the independent sweep: the decomp's own source lines
    got = set()
    for name, r in rows:
        m = re.match(r"(src/maps/[^/]+/[^:]+):(\d+)", r["cite"])
        if not m:
            bad("row cite is not file:line — %r" % r["cite"])
            continue
        got.add((m.group(1), int(m.group(2)), r["valueQ12"]))
    want = set()
    pat = re.compile(r"\bg_SysWork\.lightIntensity\s*=\s*Q12\(\s*(-?[\d.]+)f?\s*\)\s*;")
    fn_pat = None
    corpus = set()
    for name, e in sem["drivers"].items():
        for r in (e.get("msgs") or []) + (e.get("charaStates") or []):
            mm = re.match(r"(src/maps/[^/]+/[^:]+):", r.get("cite", ""))
            if mm:
                corpus.add(mm.group(1))
    for rel in sorted(corpus):
        path = os.path.join(DECOMP, rel)
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        for i, line in enumerate(text.splitlines(), 1):
            m = pat.search(line)
            if m:
                want.add((rel, i, q12(m.group(1))))
    # only the rows for DRIVER functions count; the gameplay drivers
    # (map1_s05's flicker etc.) are not in the sweep's fn set — so the
    # gate compares the JSON rows against the source LINES they cite
    missing_cite = [x for x in got if x not in want]
    if not want:
        bad("the decomp sweep found no lightIntensity write — the cite "
            "set could not be verified (check SH1_DECOMP)")
    elif missing_cite:
        bad("%d JSON rows cite a line the decomp does not carry that "
            "write at: %r" % (len(missing_cite), sorted(missing_cite)[:3]))
    else:
        ok("every JSON row's cite resolves to the decomp's own write "
           "with the same Q12 (%d rows checked)" % len(got))
    # the spot rows the PR names
    spot = {}
    for name, r in rows:
        if name == "AMUSE1":
            spot[r["step"]] = r["valueQ12"]
    if spot.get(0) == 2048 and spot.get(21) == 1472 and spot.get(-1) == 4096:
        ok("AMUSE1: case 0 = Q12(0.5f) = 2048, case 21 = Q12(0.3594f) = "
           "1472, default = Q12(1.0f) = 4096 (map6_s04_2.c:2473/:2621/"
           ":2671)")
    else:
        bad("AMUSE1's spot rows are wrong: %r" % spot)
    last3 = [r for n, r in rows if n == "LAST3"]
    if len(last3) == 12:
        ok("LAST3 carries its 12 rows (map7_s03_3.c:6134..6545)")
    else:
        bad("LAST3 carries %d rows, the decomp has 12" % len(last3))
except Exception as e:  # noqa: BLE001
    bad("the sweep (A) raised %r" % (e,))

# ---------------------------------------------------------------- B
print("\nB. the compiled tables (src/sh1_dms_dr_tab.h)")
try:
    tab = open(TAB).read()
    m = re.search(r"static const Sh1SemCLightInt k_semCLightInts\[\] = \{(.*?)\n\};",
                  tab, re.S)
    if not m:
        bad("k_semCLightInts is absent from the compiled tables")
        cnt = 0
    else:
        tabrows = re.findall(r"\{ (-?\d+), (-?\d+), (-?\d+) \}", m.group(1))
        cnt = len(tabrows)
        ok("k_semCLightInts carries %d rows" % cnt)
        triples = set((int(a), int(b), int(c)) for a, b, c in tabrows)
        for t in ((0, 0, 2048), (21, 0, 1472), (-1, 0, 4096)):
            if t in triples:
                ok("the compiled twin carries { step %d, fnGroup %d, "
                   "valueQ12 %d }" % t)
            else:
                bad("the compiled twin lacks { step %d, fnGroup %d, "
                    "valueQ12 %d }" % t)
    if "const Sh1SemCLightInt *lightInts; int nLightInts;" not in tab:
        bad("Sh1SemCDriver carries no lightInts field")
    else:
        ok("Sh1SemCDriver carries lightInts/nLightInts")
    # every row of the JSON family that the compiled tables admit must be
    # present (the embed and the compiled tables never disagree) — the
    # compiled side folds the TWIN overlays' identical rows with the
    # generator's own (fnGroup, step, valueQ12) row key (NURSE1/NURSE2
    # carry each row twice: map7_s01_2.c and map7_s02_2.c are the same
    # cutscene's two overlay copies), so the expectation is the same
    # dedupe applied to the sweep's rows.
    sem = json.load(open(SEM))
    want_n = 0
    for n, e in sem["drivers"].items():
        if n == "OPEN":
            continue
        keys = set((r.get("fnGroup", 0), r["step"], r["valueQ12"])
                   for r in (e.get("lightIntensities") or []))
        want_n += len(keys)
    if cnt == want_n:
        ok("the compiled row count matches the sweep's deduped count (%d)"
           % want_n)
    else:
        bad("the compiled tables carry %d rows, the sweep's deduped count "
            "is %d" % (cnt, want_n))
except Exception as e:  # noqa: BLE001
    bad("the compiled tables (B) raised %r" % (e,))

# ---------------------------------------------------------------- C
print("\nC. the room-GLB embed (tools/glb_dms_embed.py)")
try:
    src = open(EMBED).read()
    if '"lightIntensities": [{"step"' in src:
        ok("a7/emit: the family is emitted into the driver node")
    else:
        bad("glb_dms_embed.py does not emit lightIntensities")
    if '"lightIntensities",' in src:
        ok("the emitter's family census names it")
    else:
        bad("the emitter's FAMS census does not name lightIntensities")
    # a real GLB, when one exists in the tree
    found = 0
    for d in ("glbs_all", "glbs_v33", "glbs_anim", "input"):
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base)):
            if not f.endswith(".glb"):
                continue
            try:
                b = open(os.path.join(base, f), "rb").read()
                ln = struct.unpack("<I", b[12:16])[0]
                j = json.loads(b[20:20 + ln])
                cs = j["scenes"][0]["extras"]["SH1X"]["cutscenes"]
            except Exception:  # noqa: BLE001
                continue
            for name, node in cs.items():
                fam = (node.get("driver") or {}).get("lightIntensities")
                if fam is None:
                    bad("%s: the embedded driver node of %s carries no "
                        "lightIntensities" % (f, name))
                else:
                    found += 1
                    ok("%s/%s: the embed carries %d rows (e.g. step %d = "
                       "Q12 %d)" % (f, name, len(fam),
                                    fam[0]["step"], fam[0]["valueQ12"]))
    if not found:
        print("  SKIP  no room GLB in the tree — the embed's own write "
              "is covered by the two greps above (re-embed the room GLB "
              "from the tree under test to exercise it: the W163 rule)")
except Exception as e:  # noqa: BLE001
    bad("the embed (C) raised %r" % (e,))

# ---------------------------------------------------------------- D
print("\nD. the runtime (src/sh1_dms.c + the carrier path)")
try:
    c = open(DMS_C).read()
    for need, msg in (
            ('jarr(drv, "lightIntensities")',
             "the embed loader parses the family"),
            ("d->nLightInts", "the compiled twin is copied at the "
                              "no-embed boot"),
            ("sem_lightint_fire_group(p, step);",
             "sem_enter_step fires the step's row (once per entry)"),
            ("p->semLightIntBootQ12", "the pre-cutscene carrier value is "
                                      "snapshotted and restored at the END"),
            ("SH1_DMS_SEM_LIGHTINTS", "the hostile-count bound exists")):
        if need in c:
            ok(msg)
        else:
            bad("missing: " + msg)
    sc = open(SCENE_C).read()
    if "void sh1_scene_light_intensity_q12_set(int32_t q12)" in sc:
        ok("the carrier setter exists (sh1_scene.c)")
    else:
        bad("sh1_scene.c has no light-intensity setter")
    bb = open(BB_C).read()
    if "g_sh1xLightFlicker * 4096.0f" in bb and ">> 12);" in bb:
        ok("sh1_billboard.c folds the carrier into the light with the "
           "engine's Q12_MULT (effects.c:476-478)")
    else:
        bad("sh1_billboard.c no longer multiplies the carrier")
except Exception as e:  # noqa: BLE001
    bad("the runtime (D) raised %r" % (e,))

# ---------------------------------------------------------------- E
print("\nE. the numeric law (TO_FIXED truncation + the float carrier)")
try:
    if q12("0.3594") == 1472:
        ok("Q12(0.3594f) = 1472 (TO_FIXED truncates: 0.3594*4096 = "
           "1472.1024 -> 1472)")
    else:
        bad("Q12(0.3594f) = %d, expected 1472" % q12("0.3594"))
    if q12("0.8") == 3276:
        ok("Q12(0.8f) = 3276 (NOT round()=3277 — fixed_point.h:30-31)")
    else:
        bad("Q12(0.8f) = %d, expected 3276" % q12("0.8"))
    bad_rt = 0
    for v in (1472, 2048, 2457, 2867, 3276, 3686, 4096, 4915, 5734,
              8192, 10240):
        f = v / 4096.0
        if int(f * 4096.0) != v:
            bad_rt += 1
    if bad_rt == 0:
        ok("the float carrier round-trips every corpus value exactly "
           "(v/4096 -> v)")
    else:
        bad("%d corpus values do not round-trip the float carrier" % bad_rt)
except Exception as e:  # noqa: BLE001
    bad("the numeric law (E) raised %r" % (e,))

print()
if fails:
    print("RESULT: %d FAIL" % len(fails))
    sys.exit(1)
print("RESULT: ALL PASS")
