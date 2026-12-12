# W93-G — THE WorldObject CENSUS: the "18 uncatalogued" VERDICT + the definitive (type, count, maps) table

Task: the 18 uncatalogued WorldObjects — finish the census and wire what's wireable.
Branch `audit/w93g-worldobj` (worktree /home/z/w93g-tree), base PoC main cbc90e9.
Ground truth: /home/z/work/silent-hill-decomp.

## 1. THE HEADLINE: THE CLAIMED 18 ARE 0 TODAY

The W75-era claim ("18 named WorldObjects are uncatalogued — the
opening-cutscene set in THRF9FD's map, the MAP7_S03 baby/nu, etc.") is
STALE. The independent re-derivation (this census, new tool
`tools/tests/w93g_worldobj_census.py`) shows:

    UNCATALOGUED LIVE TYPES: 0

The 18 were landed across the prior sessions, each with verbatim citations:
- the map0_s01 crash-alley set (7: IN1_HIDE, IN_BLD1_, BRK_BLD1, BRK_GLS1,
  BRK_GLS2, OUT1_HID, OUT_BLD_) — W89-g, the CutsceneObjects_Add class
  (map0_s01_events.c:1025-1164), now `attach: tag-manifest` rows;
- the MAP7_S03 set (6: BABY_HID, NU_HIDE, UNDER_HI, URA_HIDE, REAL_HID,
  BIN_HIDE — map7_s03_3.c) — carried as static rows;
- the 51 WorldObjects_CommonAdd pickup instances of the 11
  previously-uncatalogued overlays + COVER_HI + SFLAU_HI — W89c2;
- the map7_s02 STONE2_H/BEAN families, the map3/map7 DOR*/DR* door sets,
  KAIGA*, REF*, map6_s04 FW*/MGR*/UMA* — all carried (static/anim rows).

## 2. THE DEFINITIVE CENSUS (the numbers)

Extraction: EVERY WorldObject_* name-setting call (Init/Set/PlacementInit/
PlacementSet/PosePositionInit/PosePositionSet/ModelNameSet), every
WorldObjects_Add site (direct, element, loop-variable, ternary-index,
pointer `->object`, struct member `.objRef_238`, local-alias `objPtr`),
every WorldObjects_CommonAdd site, every CutsceneObjects_Add helper call,
across ALL 38 map overlay .c files; the shared name tables resolved
verbatim (g_CommonWorldObjectNames[8] data.c:53-62 = NULL/PAD_NEAR/AIDKIT_N/
DRINK_NE/AMPULE_N/BULLET_N/SHELL_NE/SHOT_NEA; WorldObject_CommonModelName
shared.h:491-492).

- 227 model TYPES the decomp instantiates (name-bearing init calls
  + pickup CommonAdd instances): 503 name-bearing instances total
  (= 358 name-setting call instances + 145 WorldObjects_CommonAdd
  pickup instances; the W89c4 ledger said 328 name-bearing init calls +
  145 CommonAdd — the delta is the 7 crash-alley CutsceneObjects arrays
  (D_800E23B0/D/E/F name sets) + the 2-DOF ternary/struct/pointer
  families this census additionally resolves).
- 226 of 227 types are LIVE (drawn by >=1 add site); 1 type is
  dead-data per-model: ROT_POL2 (map6_s04_2.c:3432, zero adds — the
  documented windmill verdict).
- DEAD-DATA GLOBALS (named, never WorldObjects_Add'ed — correctly
  EXCLUDED from the PoC catalog, all three now documented in the
  ipd2gltf census comment):
  1. map6_s04 g_WorldObject3 "ROT_POL2" (map6_s04_2.c:3432) — the W89c4 pair;
  2. map7_s02 g_WorldObject_Mov1 "MOV1_HID" (map7_s02_2.c:3471) — the W89c4 pair;
  3. **NEW W93-G DISCOVERY: map3_s03 g_WorldObject_Blood1 "BLOOD_HI"
     (map3_s03.c:912 — WorldObject_Init(&g_WorldObject_Blood1, "BLOOD_HI",
     -141.5f, 0.0f, 61.4f, 0.0f, -41.0f, 0.0f); its ONLY reference; never
     added). The LIVE blood pair is Blood0 (BLOOD_NE, added :1140) +
     Blood2 (BLOOD_HI, added :1072-1075 — the carried catalog row).**
     The catalog behavior is CORRECT (dead data must not be emitted);
     the documentation now records it.

The full (type, count, maps) table: `census_table.txt` (227 rows).
Machine dump (every global, name source, add site): `worldobj_instances.json`.

## 3. THE GAP DIFF (decomp live vs PoC catalog)

`gap_diff.txt`: UNCATALOGUED LIVE TYPES: 0. Remaining 30 count rows, all
reconciled — two documented semantics:
- 11 rows decomp_sites=0 / poc_rows=1: NOT WorldObject misses — the 8
  NON-WorldObject engine particle entries the catalog carries for engine
  completeness (<ufo> x5, <light>, <waterfall>, <ripples>), the 2
  manifest-only entries (SFLAU_HI map6_s04 — DMS cutscene pose; STONE2_H
  map7_s02 — binary-only pose, stoneChoreo), and BEAN1_HI (dynamic name
  `beanObjName[4] = (i >> 1) + '1'` map7_s02_2.c:3434-3437 — the row
  documents the 16-instance BEAN1..BEAN8 RNG family).
- 19 rows site-vs-pose count differences: the decomp draws one posed
  instance from N chunk-cell cases (N add sites for 1 posed row — e.g.
  WHEEL1_H 2 sites = the verbatim "|1| doubled add" map0_s00_2.c:1239-1240)
  or names one model for several posed globals (PAD_NEAR: 1 name-set,
  2-3 SavePad pose globals = 2-3 rows). Both sides verified identical at
  the instance level for spot-checked cases (AXIS1_HI: 2 posed instances
  D_800F55DC[0]/[1] = 2 PoC rows map2_s00.c:2031-2034/2145-2174).

## 4. WHAT WAS WIRED THIS SESSION

- Nothing NEEDED wiring: every live WorldObject type already has its
  catalog entry (extras SH1X.propAnims / static-object emission) —
  no new catalog rows, hence NO GLB changes (BIN byte-identity by
  construction; roundtrip re-verified below).
  [W93-G2 amendment: this was true of the CATALOG, but the SHIPPED
  corpus was stale against the catalog (the pre-W89c2/W89c4 propAnims
  vintage). The W93-G2 finish refreshed all 524 GLBs through
  glbs_extras_refresh --anims (702 -> 1874 rows, 243 -> 417 rooms) —
  see w93g2_report.md; the census verdict itself is unchanged.]
- `tools/tests/w93g_worldobj_census.py` (NEW): the census tool — the
  reproducible (type, count, maps) table + the gap diff + the JSON dump;
  exit-verifiable census for any future catalog change.
- `tools/ipd2gltf.py`: comment-only amendment documenting the third
  dead-data global (g_WorldObject_Blood1) in the excluded-classes block.
- Runtime hooks: none missing — every live type with an engine hook
  (propAnims drivers: static/spinRng/doorRattle/carouselSpin/ferrisWheel/
  sineBob/cutscene/stoneChoreo) is already emitted through the canonical
  pipeline; no new render system is required for any live type.

## 5. VERIFICATION

- corpus census (tools/tests/corpus_coverage_audit.py): re-run, green
  (see battery below).
- sh1x_roundtrip spot-check x3: THR0006 (the crash-alley/candle WorldObject
  room), SU0001 (the pickup-heavy school room), SPR0001 — BIN
  byte-identical (no data change this session).
- make -j4: 0 warnings. t2 3273/0/0; fixcam 30/30; modelswitch 11/11;
  dms 14/14; anims suite: DONE (0 failures).
- Render probes (3 formerly-"uncatalogued" types, live in the engine):
  see renders/ (BABY_HID + NU_HIDE in the map7_s03 room; the crash-alley
  IN1_HIDE/IN_BLD1_ set in the map0_s01 café room; COVER_HI cutsceneOnly
  probe).

## 6. FILES

- tools/tests/w93g_worldobj_census.py — the census tool
- census_table.txt — the definitive (type, count, maps) table (227 types)
- gap_diff.txt — the decomp-vs-catalog diff (0 uncatalogued)
- worldobj_instances.json — the full machine dump
- renders/ — the render probes
