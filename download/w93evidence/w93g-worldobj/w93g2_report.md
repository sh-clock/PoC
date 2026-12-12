# W93-G2 — the census FINISH + the in-flight corpus propAnims refresh verified & completed

Resume of W93-G (died mid-flight). Branch `audit/w93g-worldobj`,
worktree /home/z/w93g-tree. Ground truth: /home/z/work/silent-hill-decomp.
Final HEAD after this session: see the last commit on audit/w93g-worldobj.

## 0. THE INHERITED STATE (verified before trusting)

- ef93c64 = the W93-G census (verdict "the claimed 18 uncatalogued
  WorldObjects = 0 today") — RE-VERIFIED this session: the tool re-run
  prints `UNCATALOGUED LIVE TYPES: 0`, table 227 model types / 229 lines,
  30 count-difference rows (the committed gap_diff.txt unchanged).
- 358 modified GLBs in the worktree, uncommitted: the predecessor had
  started a corpus-wide `glbs_extras_refresh --anims` pass (the SH1X
  propAnims completion from the current catalog). Verified FIRST on 5
  rooms: ONLY `SH1X.propAnims` changed, BIN chunks byte-identical,
  non-extras JSON identical, every other SH1X block identical.

## 1. WHAT THE REFRESH IS (and why it was needed)

The W93-G report's "no new catalog rows, hence NO GLB changes" was true
of the CATALOG-vs-decomp join but STALE for the SHIPPED CORPUS: the
last corpus-wide `--anims` pass predated the W89c2/W89c4 catalog work
(the 51+ pickup rows, the phantom-citation fix), and the W90a corpus
regen ran only `--w70-cams --map-data`. So the shipped GLBs were missing
catalog rows (e.g. DRU0001 shipped propAnims: null; the catalog carries
its 3 MAP6_S03 CommonAdd pickups) and carried the pre-fix citations.

## 2. THE MERGE (main e0883d6 = v33.167+ weather gate)

- WIP commit d1ece2e (the predecessor's 358 GLBs, BIN-preserving),
- merge 3a0efe2: the 33 both-sides-modified GLBs (9 glbs_anim + 24
  glbs_v33 — main's W93-E weather-refreshed versions) resolved to
  origin/main's side; the --anims completion then RE-APPLIED on top
  (the in-place refreshes compose: each preserves the BIN chunk and
  only touches its own block).

## 3. THE COMPLETION (this session, all through the canonical tool)

- Corpus scan (w93g2_corpus_scan.py = per-file `refresh(…, do_anims)`
  dry-run, catching each file's refusal): glbs_all 423 OK / 9 refused;
  glbs_anim+glbs_v33+glbs 86 OK / 6 refused + 33 rooms with intended
  changes (the merge-reverted rooms).
- The 33 intended-change rooms: canonical
  `glbs_extras_refresh.py <33 files> --anims --write` — 33/33 written
  (single-candidate vintage-drift re-emits + the missing adds, e.g. the
  THRF9FC/9FD/9FE/906/E08 crash-alley 7-row set).
- The 15 REFUSED rooms (9 glbs_all: SPU05FF/SU00FE/SUFC01/THR0001/
  THR01FF/THR0205/THR0207/THR0309/THRFB07; glbs_anim ERFDFE/SU0203;
  glbs_v33 ERFDFE/HU0001/SU0203; glbs SU0203) — the tool's coarse
  (object, driver) alignment cannot pair repeated pickup/door rows
  (2-4 coarse candidates) and refuses with "re-emit the room". The
  re-emission was performed by w93g2_reemit_refused.py under STRICT
  verification: every shipped row must pair 1:1 with a catalog row by
  the VALUE key (all fields except the citation-bearing src/poseBin/
  gate/cutscene/initPose); the citation-bearing fields must be
  citation-only drift (word structure preserved modulo digit/citation
  tokens AND every non-citation NUMBER identical); propAnims then
  wholesale-replaced by the catalog list (the tool's own missing-branch
  action, canonical emission order) through the tool's own serializer
  + GLB writer (BIN preserved). 15/15 OK — all drift was citation-only
  (the W89c4 phantom-citation fix + refined line refs); value data
  (pos/rot/chunk/gate/pickup) identical everywhere.
- The catalog vintage itself was verified against the decomp ground
  truth before any write (see §5).

## 4. THE FINAL STATE (numbers)

- propAnims rows across the 524-GLB corpus (glbs_all 432 + glbs_anim 28
  + glbs_v33 60 + glbs 4): 702 rows in 243 rooms (at the census commit
  ef93c64) -> 1874 rows in 417 rooms (final). +1172 rows / +174 rooms.
- The whole corpus now reports `nothing stale - no change` under the
  tool's own --anims gate (432+92 = 524/524, idempotent — the gate
  itself re-verifies every room's rows are emission-identical to the
  catalog).
- Key row counts in the final corpus: the map0_s01 crash-alley
  cutsceneOnly set IN1_HIDE/IN_BLD1_/BRK_BLD1/BRK_GLS1/BRK_GLS2/
  OUT1_HID/OUT_BLD_ x131 rooms each; <ufo> 198, <waterfall> 46,
  <ripples> 19, <light> 2; pickups DRINK_NE 50, BULLET_N 49, AIDKIT_N
  21, SHOT_NEA 14, SHELL_NE 9, AMPULE_N 3; PAD_NEAR 31.
- Diff shape (6-room sample incl. the re-emitted and merge-composed
  ones): ONLY SH1X.propAnims changed; BIN chunks byte-identical;
  non-extras JSON identical.

## 5. THE DECOMP VERIFICATION (the census + the refreshed data)

Census verdict re-run: `UNCATALOGUED LIVE TYPES: 0`. Spot-checks against
the decomp (all VERBATIM, this session):
- g_CommonWorldObjectNames[8] = NULL/PAD_NEAR/AIDKIT_N/DRINK_NE/AMPULE_N/
  BULLET_N/SHELL_NE/SHOT_NEA (src/bodyprog/events/data.c:53-62) and
  WorldObject_CommonModelName(pickupId) = g_CommonWorldObjectNames[
  pickupId+2] (include/maps/common/shared.h:491-492).
- The dead-data discovery: map3_s03.c:912
  `WorldObject_Init(&g_WorldObject_Blood1, "BLOOD_HI", -141.5f, 0.0f,
  61.4f, 0.0f, -41.0f, 0.0f)` — grep across src/: ZERO other references
  (dead data confirmed); the LIVE BLOOD_HI is g_WorldObject_Blood2
  (PlacementInit map3_s03.c:913, WorldObjects_Add :1076) + BLOOD_NE
  g_WorldObject_Blood0 (added :1140).
- MAP7_S03: map7_s03_3.c:8153-8154 NU_HIDE (139.7,0,-99.1 rot -90) +
  BABY_HID (140,0,-100) — verbatim.
- The crash-alley set: map0_s01_events.c:946-952 (ModelNameSet
  IN_BLD1_/IN1_HIDE/OUT_BLD_ on the D_800E23B0/D/E/F arrays) + the
  CutsceneObjects_Add sites :1027/:1031/:1035 (EventFlag_47-gated).
- WHEEL1_H's verbatim "|1| doubled add": map0_s00_2.c:1239-1240
  (D_800E3A5C[0]/[1] two WorldObjects_Add).
- The catalog's refined citations (what the re-emit writes):
  map7_s01_2.c:2178 (DR1L_HID PlacementInit verbatim), :2039-2063 (the
  case-2 vz movement), :2445-2451 (the MAP_CHUNK_CELL(-1,-1)/(-3,-2)
  add loop — matches the rows' chunkGate pairs); map1_s02.c:1559
  (PLAYER_IN_MAP_CHUNK(2,3)), :1561-1562 (fan spin), :1564 (add),
  :1566-1569 (2nd fan), :1450-1451 (g_ObjPosC[1] = Q12(100,-1.6,145.25)
  — the row's pos [100,-1.6015625,145.25] verbatim), :1537-1557 (the
  waterfall chunk gate); map6_s03.c:373/381/389 (the three CommonAdd
  calls DRU0001's rows cite). The SHIPPED rows' old line refs (e.g.
  map7_s01_2.c:2074-2105, map1_s02.c:1542-1562) do NOT match the
  current decomp content — the catalog vintage is the correct one.
- SHELL_NE (SPU05FF): only poseBin/src citations changed
  (g_CommonWorldObjectPoses[1]/0x800DB930[1] -> the verbatim
  g_WorldObjectPose_RifleShells0 / 0x800DB930 symbols) — pos/rot/
  eventGate/pickupId identical (the W89c4 citation repair, values
  never wrong).

## 6. THE ROUNDTRIP PROOF (BIN/extras vs the CDN originals)

5/5 rooms FULL FILE BYTE-IDENTICAL (tools/tests/sh1x_roundtrip.py):
SPU05FF (re-emitted; the fetched IPD's sha256
95070faab3acb49d4d877107cd0eed84215340eea3a75ad4b85225147e7035ad ==
the GLB file field), DRU0001 (the predecessor's pass), ERFDFE
(glbs_v33, re-emitted), THRF9FD + APU0002 (glbs_anim — the MERGE-
COMPOSED rooms: main's weather refresh + the anims completion on the
same file). Originals fetched from the CDN /sh1/BG.

## 7. THE BATTERY (on the final tree)

- make -j4: 0 warnings.
- t2_camtrack_drivers_test.mjs: 3294/0/0 (grew coherently from 3273:
  the refreshed rooms carry more anims; the stale engine refs for the 6
  affected rooms regenerated — the ENGINE ITSELF parses the refreshed
  propAnims and agrees with the port on every row/bind/order).
- fixcam 30/30; modelswitch 11/11; dms 14/14.
- anims suite: DONE (0 FAIL).
- corpus_coverage_audit.py --decomp /home/z/work/silent-hill-decomp:
  18/18 PASS (524 GLBs, 2833 neighbor refs, roster-exact 432/432).
- (the audit's default --decomp /home/z/repos/silent-hill-decomp does
  not exist in this sandbox — pass the work path.)

## 8. FILES

- w93g2_reemit_refused.py — the strict re-emit treatment (this doc's §3)
- w93g2_corpus_scan.py — the per-file --anims corpus scanner
- report.md — the W93-G census record (amended §7 note)
