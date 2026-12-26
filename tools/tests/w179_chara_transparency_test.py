#!/usr/bin/env python3
"""w179_chara_transparency_test.py — the W179 gate: the chara-model
semi-transparency law (WorldGfx_CharaModelTransparentSet /
WorldGfx_CharaModelMaterialSet, draw.c:1034-1070/:1072-1079) end to end.

THE ENGINE LAW (the decomp, re-verified by the W178 V2 + CS-T audits):
  TransparentSet(charaId, bool) = Lm_TransparentPrimSet flips EVERY
  prim's isTransparent bit (materials.c:18-37; the ABE word
  (((flags >> 15) * 2) | 0x34, bodyprog_80056D8C.c:1968/:2027) + the
  ALL-256-entry CLUT STP rewrite (draw.c:1054-1065 `data[i] |= 1 << 15`)
  — every non-0x0000 texel becomes the blend class. The ABR rides the
  CHARA_FILE_INFOS materialBlendMode % 4 baked at model load
  (draw.c:1238; all 9 driver-census targets Additive except the ONE
  MaterialSet(BloodyIncubator, 0) Average call, map7_s03_3.c:6762).

THE CENSUS (11 sites, the V2 table):
  #1/#2  dahlia.c:459 / kaufmann.c:439 (the `#ifdef MAP7_S02` chara-Init
         class — spawn-time in the port, never driver rows)
  #3     map6_s02_2.c:267 (the pier MAP EVENT func_800CF0B8, case 10,
         Chara_Alessa — OUTSIDE the 44-driver corpus: map_events.c:74
         .eventParam 3, no DMS driver models it; the file-shipped AR
         material class (154/160 STP-set CLUT entries) renders her
         ~96% additive WITHOUT the runtime flag)
  #4-#11 the 8 map7_s03_3.c case-body rows below (LAST3 26/48, LAST4
         5/9/11/19, ENDAB 17, ENDBA 1) + the ONE MaterialSet row.

CHECKS:
 R1  the JSON census: the 8 charaTransparent rows + 1 charaMaterialSet
     row, verbatim (step/chara/set + the decomp cites)
 R2  the compiled table: k_semCTransparents 8 rows / k_semCMaterialSets
     1 row, the driver windows tile exactly
 R3  the source laws: the pass-select (sh1_water.c), the extras parse
     (sh1_sh1x_ot.c), the registry state (sh1_anm.c), the embed keys
     (glb_dms_embed.py), the spawn-time Init fire (sh1_dms.c +
     sh1_main.c, the 6 MAP7_S02 drivers)
 R4  the RUNTIME fire: the w161 walk harness on LAST4.DMS — the 4
     TransparentSet traces + the MaterialSet trace at their steps
 R5  the blend-pass law: the w179_blend_pass_harness.c raster gate
     (RP_ADD_TEX_STP / RP_ADD_TEX / RP_AVG_TEX_STP / RP_AVG_TEX vs the
     swanstation formulas)

Run: SH1_ASSETS=... python3 tools/tests/w179_chara_transparency_test.py
(SH1_ASSETS must carry ANIM|ANIM_FULL/LAST4.DMS — e.g. a symlink dir;
R4 skips, not fails, when the corpus is absent.)
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
DMS = os.path.join(ROOT, "src", "sh1_dms.c")
WATER = os.path.join(ROOT, "src", "sh1_water.c")
SCENE = os.path.join(ROOT, "src", "sh1_sh1x_ot.c")
ANM = os.path.join(ROOT, "src", "sh1_anm.c")
MAIN = os.path.join(ROOT, "src", "sh1_main.c")
JSONF = os.path.join(ROOT, "tools", "driver_semantics.json")
HARNESS = os.path.join(ROOT, "tools", "tests", "w161_animflag_fire_harness.c")
BLENDH = os.path.join(ROOT, "tools", "tests", "w179_blend_pass_harness.c")
RIP = os.environ.get("SH1_ASSETS", "/tmp/sh1e2e_w179")

fails, oks = [], []


def check(cond, msg):
    (oks if cond else fails).append(msg)
    print(("  ok  " if cond else "  FAIL ") + msg)


# (driver, step, chara, set) — the 8 case-body rows, sites #4-#11
CENSUS = [
    ("LAST3", 26, "Chara_BloodyIncubator", 0),
    ("LAST3", 48, "Chara_BloodyIncubator", 1),
    ("LAST4", 5, "Chara_Incubus", 1),
    ("LAST4", 9, "Chara_BloodyIncubator", 1),
    ("LAST4", 11, "Chara_BloodyIncubator", 0),
    ("LAST4", 19, "Chara_BloodyIncubator", 1),
    ("ENDAB", 17, "Chara_BloodyIncubator", 1),
    ("ENDBA", 1, "Chara_BloodyIncubator", 1),
]
CITES = {  # the decomp line per site (map7_s03_3.c)
    ("LAST3", 26): "map7_s03_3.c:6296", ("LAST3", 48): "map7_s03_3.c:6447",
    ("LAST4", 5): "map7_s03_3.c:6657", ("LAST4", 9): "map7_s03_3.c:6686",
    ("LAST4", 11): "map7_s03_3.c:6714", ("LAST4", 19): "map7_s03_3.c:6761",
    ("ENDAB", 17): "map7_s03_3.c:7413", ("ENDBA", 1): "map7_s03_3.c:7706",
}
# the Init-class + the out-of-corpus pier site: documented in the
# extractor's census comment (gen_driver_semantics.py's charaTransparent
# entry) — the 11-site total, 8 rows + 2 spawn-time + 1 non-driver.
MAP7S02_DRIVERS = ["DRIVR", "HALLWAY", "HIDDEN1", "KITCHEN1",
                   "NURSE1", "NURSE2"]


def main():
    sem = json.load(open(JSONF))
    drivers = sem["drivers"]
    tab = open(TAB).read()
    dms = open(DMS).read()
    water = open(WATER).read()
    scene = open(SCENE).read()
    anm = open(ANM).read()
    main_src = open(MAIN).read()

    print("R1 — the JSON census (the 8 rows + the MaterialSet)")
    got = []
    for name, e in drivers.items():
        for r in e.get("charaTransparents") or []:
            got.append((name, r["step"], r["chara"], r["set"]))
    check(sorted(got) == sorted(CENSUS),
          "charaTransparents == the 8 census rows verbatim (%d rows)" % len(got))
    # per-row cite check
    bad_cite = []
    for name, e in drivers.items():
        for r in e.get("charaTransparents") or []:
            key = (name, r["step"])
            if key in CITES and CITES[key] not in r.get("cite", ""):
                bad_cite.append("%s@%d" % (name, r["step"]))
    check(not bad_cite, "every row cites its decomp site (%s)"
          % (bad_cite or "all 8"))
    mats = [(n, r["step"], r["chara"], r["blendMode"])
            for n, e in drivers.items()
            for r in e.get("charaMaterialSets") or []]
    check(mats == [("LAST4", 19, "Chara_BloodyIncubator", 0)],
          "the ONE charaMaterialSet row (LAST4 case 19, Average, "
          "map7_s03_3.c:6762)")
    check("map7_s03_3.c:6762" in (drivers["LAST4"]["charaMaterialSets"][0]
                                   .get("cite", "")),
          "the MaterialSet row cites :6762")

    print("\nR2 — the compiled table")
    rows_t = re.findall(r"\{[^}]*\}",
                        re.search(r"k_semCTransparents\[\] = \{(.*?)\n\};",
                                  tab, re.S).group(1))
    check(len(rows_t) == 8, "k_semCTransparents compiles 8 rows (%d)"
          % len(rows_t))
    pool = ["%d,%d,%s,%d" % (c[1], 0, '"%s"' % c[2], c[3]) for c in
            sorted(CENSUS, key=lambda c: (c[0], c[1]))]
    got_pool = [r.strip().strip("{}").replace(" ", "") for r in rows_t]
    check(sorted(got_pool) == sorted(pool),
          "the compiled rows are the census tuples (%s)" % "; ".join(got_pool))
    rows_m = re.findall(r"\{[^}]*\}",
                        re.search(r"k_semCMaterialSets\[\] = \{(.*?)\n\};",
                                  tab, re.S).group(1))
    check(len(rows_m) == 1 and
          rows_m[0].replace(" ", "").strip("{}").strip() ==
          '19,0,"Chara_BloodyIncubator",0',
          "k_semCMaterialSets compiles the one "
          "{19,0,Chara_BloodyIncubator,0} row (%s)" % rows_m[0].strip())
    # the driver windows tile
    blk = re.search(r"static const Sh1SemCDriver k_semCDrivers\[\] = \{(.*?)\n\};",
                    tab, re.S).group(1)
    win = {}
    for line in blk.split("\n"):
        m = re.match(r'\s*\{ "(\w+)",', line)
        if not m:
            continue
        a = re.search(r"k_semCTransparents \+ (\d+), (\d+)", line)
        b = re.search(r"k_semCMaterialSets \+ (\d+), (\d+)", line)
        win[m.group(1)] = (int(a.group(2)) if a else 0, int(b.group(2)) if b else 0)
    exp_win = {"LAST3": (2, 0), "LAST4": (4, 1), "ENDAB": (1, 0),
               "ENDBA": (1, 0)}
    check(all(win.get(k, (0, 0)) == v for k, v in exp_win.items()),
          "the driver windows: LAST3 2/0, LAST4 4/1, ENDAB 1/0, ENDBA 1/0")
    tot = sum(v[0] for v in win.values())
    check(tot == 8, "the windows tile the 8 transparent rows exactly (%d)"
          % tot)

    print("\nR3 — the source laws")
    check("sh1_anm_item_transparent(it->vbase)" in water and
          "RP_ADD_TEX_STP" in water and "RP_AVG_TEX_STP" in water and
          "RP_AVG_TEX" in water,
          "the pass-select consumes the registered-model state + the ABR "
          "(sh1_water.c render_frame)")
    check(re.search(r"abr = sh1_anm_item_abr_override\(it->vbase\);\s*\n"
                    r"\s*if \(abr < 0\) abr = m->charaAbr;", water)
          is not None,
          "the ABR law: the MaterialSet override first, else the GLB's "
          "sh1xBlendMode (draw.c:1238's %4)")
    check('"sh1xStp"' in scene and '"sh1xBlendMode"' in scene and
          "BlendMode_Additive" in scene,
          "the chara-GLB material extras parse (sh1_sh1x_ot.c)")
    check("transpState" in anm and "abrOverride" in anm and
          "sh1_anm_transparent_clear" in anm,
          "the registry state + the map-exit clear (sh1_anm.c)")
    check("sh1_dms_chara_init_transparents" in dms and
          'sh1_anm_chara_transparent_set("Dahlia", 1)' in dms and
          'sh1_anm_chara_transparent_set("Kaufmann", 1)' in dms,
          "the 2 MAP7_S02 chara-Init sites fire spawn-time (dahlia.c:458-"
          "460 / kaufmann.c:438-440)")
    check(all(('"%s"' % n) in dms for n in MAP7S02_DRIVERS),
          "the Init fire covers the 6 MAP7_S02 corpus drivers "
          "(DRIVR/HALLWAY/HIDDEN1/KITCHEN1/NURSE1/NURSE2)")
    check("sh1_dms_chara_init_transparents(&g_cutPlayer);" in main_src,
          "the Init fire sits in the boot (sh1_main.c, after the chara "
          "adds)")
    check("sem_charatransp_fire_group(p, step);" in dms and
          "sh1_anm_transparent_clear();" in dms,
          "the walk fires the rows on step entry + clears at END (sem_end)")

    print("\nR4 — the RUNTIME fire (the walk harness on LAST4.DMS)")
    exe = "/tmp/w179_w161_harness"
    cc = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                         os.path.join(ROOT, "src"), "-o", exe, HARNESS,
                         "-lm"], cwd=ROOT, capture_output=True, text=True)
    check(cc.returncode == 0, "the w161 walk harness compiles (rc %d)"
          % cc.returncode)
    cands = [os.path.join(RIP, "ANIM", "LAST4.DMS"),
             os.path.join(RIP, "ANIM_FULL", "LAST4.DMS")]
    dmsfile = next((c for c in cands if os.path.exists(c)), None)
    if not dmsfile:
        print("  SKIP (no LAST4.DMS under %s — the corpus is absent; R1-"
              "R3/R5 still gate)" % RIP)
    else:
        env = dict(os.environ, FOGPOC_CUTTRACE="1")
        r = subprocess.run([exe, dmsfile, "12000"], capture_output=True,
                           text=True, env=env, cwd=ROOT)
        out = r.stdout + r.stderr
        tr = [l for l in out.split("\n")
              if "WorldGfx_CharaModel" in l]
        steps = {}
        for l in tr:
            m = re.search(r"step (\d+): WorldGfx_CharaModel(\w+)\("
                          "(\w+), (\w+|[0-9])", l)
            if m:
                steps.setdefault(m.group(2), []).append(
                    (int(m.group(1)), m.group(3), m.group(4)))
        check(sorted(steps.get("TransparentSet", [])) ==
              sorted([(5, "Chara_Incubus", "true"),
                      (9, "Chara_BloodyIncubator", "true"),
                      (11, "Chara_BloodyIncubator", "false"),
                      (19, "Chara_BloodyIncubator", "true")]),
              "the walk fires LAST4's 4 TransparentSet rows at steps "
              "5/9/11/19 (%s)" % steps.get("TransparentSet"))
        check((19, "Chara_BloodyIncubator", "BlendMode_Average") in
              steps.get("MaterialSet", []),
              "the walk fires the ONE MaterialSet(BlendMode_Average) at "
              "step 19 after the TransparentSet(true)")
        order = [l for l in tr if "step 19" in l]
        check(len(order) == 2 and "TransparentSet" in order[0] and
              "MaterialSet" in order[1],
              "step 19's fire order is TransparentSet(true) then "
              "MaterialSet (map7_s03_3.c:6761-6762)")

    print("\nR5 — the blend-pass law (the raster gate)")
    bexe = "/tmp/w179_blend_gate"
    cc2 = subprocess.run(["cc", "-O1", "-std=c99", "-I",
                          os.path.join(ROOT, "src"), "-o", bexe, BLENDH,
                          "-lm"], cwd=ROOT, capture_output=True, text=True)
    check(cc2.returncode == 0, "the blend harness compiles (rc %d)"
          % cc2.returncode)
    if cc2.returncode == 0:
        r2 = subprocess.run([bexe], capture_output=True, text=True, cwd=ROOT)
        out2 = r2.stdout + r2.stderr
        check(r2.returncode == 0 and "ALL PASS" in out2,
              "RP_ADD_TEX_STP forces every non-hole texel to blend; "
              "RP_ADD_TEX/RP_AVG_TEX keep the per-texel STP gate; "
              "RP_AVG_TEX_STP is the B/2+F/2 forced average "
              "(5 checks)")
        for l in out2.split("\n"):
            if l.startswith("ok") or l.startswith("FAIL"):
                print("        " + l)

    print("\nw179: %d ok, %d FAIL" % (len(oks), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
