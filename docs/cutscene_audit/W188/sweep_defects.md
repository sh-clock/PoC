# W188 — THE SEQUENTIAL ALL-CUTSCENE SWEEP CENSUS

Status: **THE CENSUS (measure everything, fix nothing)** — the owner's
top order. Every cutscene of the 44-DMS corpus walked IN ORDER through
the port's own headless cutscene walk, diffed against the engine's own
truth tables. This manifest is the fix wave's input.

* Ran this session (every number below is from a run executed here):
  the corpus staged per the harness staging laws (39 room GLBs via
  `ipd2gltf --rooms` + `ilm2gltf --all-chara` + the two post-steps),
  `fog_poc` rebuilt (`make -j2`), then the 44 walks sequenced through
  `harnesses/voiceline-coverage voiceline_coverage.py --skip-build`
  (`FOGPOC_VERBOSE=1` + `STEPTRACE` + `CUTTRACE`), then parsed by
  `tools/w188_sweep_census.py` (this repo, this session's tool).
* Corpus: the W182-measured 44-DMS list, reused verbatim
  (`tools/room_cutscene_table.json` `corpus.pocDmsFiles`).
* Truth: `tools/driver_semantics.json` (the row universe),
  `tools/driver_cadence.json` (the engine's own measured ticks),
  `tools/cutscene_anim_status.json`, `tools/npc_anim_sfx.json`.
* Machine-readable: `docs/cutscene_audit/W188/defects.json` (the full
  per-cutscene records + this run's metadata).

## 1. THE HEADLINE

| metric | value |
|---|---|
| cutscenes probed | **44/44** (walk errors: 0 — every cutscene boots) |
| walks reaching the DEFAULT-clause END | **42/44** (AQSH1, OPEN never END) |
| voicelines fired / expected | **587 / 653** — 68 missing over 8 cutscenes (+1 extra fire, KITCHEN1 4731) |
| pacing in [0.75,1.25]x | **34/37** keyed (3 out-of-band: AMUSE1 0.29x, AMUSE2 0.52x, UFO5 4.38x) |
| pacing with no 1:1 engine key | 7 (the ending family — a census gap, §4) |
| defect rows (class × cutscene) | **76** |

## 2. THE PER-CUTSCENE TABLE

VOI = fired/expected (`!n` missing ids, `Dn` data-only, `Xn` extra
fires); ANIM m/x/nomap = SetState pairs missing / extra / fired with NO
controller-map row (the RC-5 default-anim class); FADE/CLR = fired/rows;
gates(frozen) = steps re-entered ≥100 ticks with the timer frozen at the
modal value (the stuck-gate signature, §3 RC-1).

| # | cutscene | room | ticks w/e (x) | END | VOI (miss/exp) | ANIM m/x/nomap | SFX | BGM | FADE | CLR | FX | gates(frozen) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | AMUSE1 | APU0002 | 918/3146 0.29x | yes | 23/22 | 0/1/1 nomap | 1 miss | ok | 6/5 | 4/5 | ok | s19@243.23×191 |
| 2 | AMUSE2 | APUFFFF | 1660/3177 0.52x | yes | 12/34 !22 | 0/3/2 nomap | ok | ok | 2/1 | ok | ok | s4@0.0×313; s42@455.0×139 |
| 3 | AMUSE2B | APUFFFF | 2512/3177 0.79x | yes | 22/34 !12 | 0/3/3 nomap | ok | ok | ok | ok | ok | s53@31.0×862; s52@31.0×243 |
| 4 | AQRM | ER0401 | 597/618 0.97x | yes | 3/7 !4 | 0/1 | ok | ok | 3/4 | ok | ok | s9@95.0×319 |
| 5 | AQSH1 | ER0401 | 4633/5666 0.82x | **NO** | 70/83 !13 | 1/1 | 1 miss | ok | 1/3 | 0/1 | lens 1/2; light 8/11 | s23@59.0×728; s36@122.0×664 |
| 6 | CAFE | THR0006 | 3579/3694 0.97x | yes | 44/44 | 0/0 | ok npc! | ok | 3/5 | ok | ok | s16@140.0×510; s29@195.0×210 |
| 7 | CAFE2 | THR0006 | 366/381 0.96x | yes | 2/2 | 0/0 | ok | ok | 3/2 | ok | ok | s7@37.0×103 |
| 8 | CHRC | ER0000 | 2115/1855 1.14x | yes | 20/20 | 0/0 | ok | ok | 3/4 | ok | ok | s9@18.43×336; s3@0.0×276 |
| 9 | DRIVR | ERFEFC | 126/123 1.02x | yes | 0/0 | 0/0 | ok | ok | 3/4 | ok | ok | — |
| 10 | DWSTWY | HU0303 | 190/227 0.84x | yes | 0/0 | 0/0 | ok | ok | 4/3 | ok | ok | — |
| 11 | ENDAA | ER02FC | 1613/— — | yes | 1/1 | 0/7 | ok | ok | 12/8 | ok | ok | — |
| 12 | ENDAB | ER03FD | 1012/— — | yes | 0/0 | 0/0 | ok | ok | 4/3 | ok | ok | — |
| 13 | ENDBA | ER02FC | 1111/— — | yes | 0/0 | 0/2 | ok | ok | 6/5 | ok | ok | — |
| 14 | ENDBB | ER03FD | 321/— — | yes | 0/0 | 0/0 | ok | ok | 2/1 | ok | ok | — |
| 15 | ENDC | ER03FD | 1264/1248 1.01x | yes | 2/2 | 0/0 | ok | ok | ok | ok | ok | — |
| 16 | GARAGE1 | ER0200 | 1102/1441 0.77x | yes | 11/15 !4 | 0/1 | ok | ok | 5/7 | 1/2 | ok | s21@77.0×325; s20@76.0×167 |
| 17 | HALLWAY | ER02FD | 1610/1770 0.91x | yes | 14/14 | 0/0 | ok | ok | 2/4 | ok | ok | s9@61.0×625; s8@60.0×331 |
| 18 | HIDDEN1 | ER03FE | 1513/1622 0.93x | yes | 15/15 | 0/0 | ok | ok | 2/4 | 4/8 | ok | s3@0.0×1393 |
| 19 | HP1F03 | HP0202 | 2414/2571 0.94x | yes | 32/32 | 0/0 | ok | ok | 5/6 | ok | ok | s18@111.0×726; s20@111.0×469 |
| 20 | HSPTL2 | HP0202 | 2494/2627 0.95x | yes | 19/19 | 0/0 | ok | ok | 5/6 | ok | ok | s24@177.0×238 |
| 21 | HSPTL3 | HU0103 | 3158/3414 0.93x | yes | 32/32 | 0/0 | 1 miss | ok | ok | ok | ok | s13@22.0×718; s14@22.0×646 |
| 22 | HSPTL4 | HU0103 | 2926/3170 0.92x | yes | 33/33 | 0/1 | ok | ok | 4/3 | ok | ok | s10@24.0×648; s9@24.0×582 |
| 23 | HSPTL5 | HU0103 | 3279/3505 0.94x | yes | 32/32 | 0/0 | ok | ok | 3/4 | ok | ok | s16@57.0×716; s14@56.0×586 |
| 24 | HSPTL6 | ER00FC | 2388/2214 1.08x | yes | 23/23 D4 | 0/0 | ok | ok | 3/4 | ok | ok | s5@0.0×968 |
| 25 | KITCHEN1 | ER00FE | 388/387 1.00x | yes | 1/0 X1 | 0/0 | ok | ok | ok | ok | ok | — |
| 26 | LAST12 | ER03FD | 3783/— — | yes | 27/37 !10 | 0/1 | ok | ok | 2/1 | ok | ok | s12@142.0×1212; s13@142.0×690 |
| 27 | LAST3 | ER03FD | 4561/— — | yes | 20/22 !2 | 0/2 | ok | cf 2/3 | 2/1 | ok | ok | s15@101.0×514; s12@78.0×508 |
| 28 | LAST4 | ER03FD | 3029/2994 1.01x | yes | 1/2 !1 | 2/0 | 1 miss | ok | 2/1 | ok | ok | — |
| 29 | LAST5 | ER03FD | 1873/— — | yes | 16/16 | 0/1/1 nomap | ok | ok | ok | ok | ok | s4@144.0×121 |
| 30 | LOCKER | SCFE00 | 421/411 1.02x | yes | 0/0 | 0/0 | ok | ok | 3/4 | ok | ok | — |
| 31 | LOOKAR | APUFFFF | 134/158 0.85x | yes | 0/0 | 0/0 | ok | ok | 4/3 | ok | ok | — |
| 32 | NURSE1 | ERFBFC | 1448/1587 0.91x | yes | 13/13 | 0/0 | ok | ok | ok | 2/1 | ok | s9@21.0×595; s10@21.0×292 |
| 33 | NURSE2 | ER04FD | 1103/1125 0.98x | yes | 1/1 | 0/0 | ok | ok | 3/5 | ok | ok | s14@152.0×135; s15@152.0×121 |
| 34 | OPEN | THRFF03 | 599/603 0.99x | **NO** | 0/0 | 2/0 | ok | ok | 0/3 | ok | ok | — |
| 35 | PARK | APU0002 | 74/72 1.03x | yes | 0/0 | 0/0 | ok | ok | 3/2 | 1/0 | ok | — |
| 36 | POOL1 | ER0300 | 1463/1508 0.97x | yes | 16/16 | 0/1 | ok | ok | 2/4 | 1/3 | ok | s26@228.0×661 |
| 37 | RSU | RSUFF05 | 1140/1093 1.04x | yes | 4/4 | 0/0 | ok | ok | ok | ok | ok | — |
| 38 | SIP | ERFF01 | 6333/6807 0.93x | yes | 69/69 | 0/1 | ok | ok | 3/4 | ok | ok | s21@36.0×1048; s9@23.0×883 |
| 39 | SQSU | ER0001 | 1220/1143 1.07x | yes | 2/2 | 0/0 | ok | ok | 3/5 | ok | ok | — |
| 40 | UFO1 | SUFFFF | 556/564 0.99x | yes | 1/1 | 0/0 | ok | ok | ok | ok | ok | s9@30.0×181; s8@30.0×150 |
| 41 | UFO2 | SPU03FF | 546/560 0.97x | yes | 1/1 | 0/0 | ok | ok | ok | ok | ok | s9@30.0×181; s8@30.0×150 |
| 42 | UFO3 | RSRFCFF | 392/442 0.89x | yes | 1/1 | 0/0 | ok | ok | ok | ok | ok | s8@30.0×149; s9@30.0×121 |
| 43 | UFO4 | ERFF01 | 430/437 0.98x | yes | 1/1 | 0/0 | ok | ok | ok | ok | ok | s8@30.0×150 |
| 44 | UFO5 | RSU01FF | 2736/624 4.38x | yes | 3/3 | 0/0 | ok | cf 1/2 | 9/14 | ok | ok | s11@30.0×468; s10@30.0×302 |

## 3. THE SYSTEMIC ROOT CAUSES, RANKED (with per-cutscene counts)

### RC-1 — THE STUCK MESSAGE/SELECT GATE FAMILY (the #1 voiceline killer)
**68 of the 68 missing voicelines sit at message rows whose pages never
finish.** The walk's msg-gated steps spin with the timer FROZEN (the
frozen-gate column above); the audioCmds chain dies at the first
unfinished page. Per-cutscene evidence (missing ids → the msg step → the
frozen gate):
* AMUSE2 **22** (msg@step 4 — step 4 frozen @timer 0.00 ×313 ticks);
  AMUSE2B **12** (msg@47; steps 51-53 frozen @31.0 ×1211);
* AQSH1 **13** (steps 23/29/36 frozen @59/87/122 ×654-728 — the
  question pages; the emulator needs E_YES=1, the headless walk never
  answers);
* LAST12 **10** (steps 3/5; steps 11-13 frozen @142 ×~1212);
* AQRM **4** (the same question family; step 9 frozen @95 ×319);
* GARAGE1 **4** (msg@16; steps 20-22 frozen @77-78);
* LAST3 **2** (step 9 frozen @59 ×445); LAST4 **1** (step 36).
Same family, second symptom: **the never-END walks** — AQSH1 (the
select gate at step 36 never satisfies) and OPEN (phase-99 post-END
loop; step 9's timer climbs past the cap 39.7→66.2 with no END marker).

### RC-2 — THE TRAILING-FADE / END-RESTORE SHORTFALL (33 rows over 19 cutscenes)
Two shapes, one root: the walk's END fires ONE generic
Event_ScreenFadeCmd (the border retract, map7_s03_3.c:5511) while the
driver's own default clause carries more, AND the walks terminate at the
DEFAULT clause one step BEFORE the trailing fade rows — the walks' max
steps sit exactly under the fade rows' steps: NURSE1 walks to 21 (fade
row @22), CAFE to 51 (@52), GARAGE1 to 31 (@32/33), HALLWAY to 10
(@11/12), POOL1 to 42 (@43/46), SQSU to 13 (@14). 19 cutscenes carry
FADE_MISSING rows (AQRM..UFO5 in the table).

### RC-3 — THE ANIMATION-STATE RESIDUE (38 rows over 18 cutscenes)
* **NO_CONTROLLER_MAP 7 rows** (AMUSE1:1, AMUSE2:2, AMUSE2B:3, LAST5:1)
  — SetState fires whose slot has NO controller-map row: the RC-5
  default-animation class (the model plays its default anim instead of
  the cutscene-specific one);
* **SETSTATE_EXTRA 26 rows** (14 cutscenes; ENDAA:7, LAST3:2, ENDBA:2,
  AMUSE2/2B:3+3, …) — fires the port's walk emits that the engine
  driver does NOT carry (the port walks more states than the law);
* **SETSTATE_MISSING 5 rows** (AQSH1 PLAYER:130; DRIVR PLAYER:148;
  OPEN PLAYER:53/74; LAST4 NPC0:26/25) — engine rows that never fire.

### RC-4 — THE PACING BAND OUTLIERS (3)
AMUSE1 **0.29x** (918 vs 3146 — the walk's pages complete near-
instantly: msg 39's 7.3-s page held 1 tick); AMUSE2 **0.52x** (the RC-1
stuck gate inflates the engine side, the pages deflate the walk side);
UFO5 **4.38x** (2736 vs 624 — capped-timer spins: steps 11/10/2/15/21
frozen @30.00 ×468+302+302+253+241 ≈ 66% of the walk spinning at the
cap).

### RC-5 — THE XA PAYLOAD STAGING HOLE (4 lines)
HSPTL6's 4598/4588/4587/4570 fire as **data-only** (no staged payload —
the "no payload staged" class, never an audible line).

### RC-6 — THE SFX/BGM/EFFECTS RESIDUE (9 rows)
SD_Call rows: AMUSE1 (Sd_SfxStop 1624/1625 tail), AQSH1, HSPTL3 (1522),
LAST4 (4753+19+1688); BGM crossfade rows: LAST3 (2/3), UFO5 (1/2);
Npc_SfxPlay: CAFE's Cybil@10 site (cybil.c:450, Sfx_Unk1370 @kf 167)
SetState'd but never fires its keyframe mark; KITCHEN1 fires one EXTRA
XA (4731) its driver does not carry. Light/lens: AQSH1 (light 8/11,
lens 1/2).

### RC-7 — THE CHARA-CLEAR RESIDUE (9 rows over 5 cutscenes)
The END-restore chara-clear rows fire fewer than the drivers' own
default clauses carry: AMUSE1 4/5, AQSH1 0/1, GARAGE1 1/2, HIDDEN1 4/8,
POOL1 1/3.

### RC-8 — THE ENDING FAMILY HAS NO PACING KEY (7 — a census gap, not a port defect)
ENDAA/ENDAB/ENDBA/ENDBB/LAST12/LAST3/LAST5 have no 1:1 engine cadence
key (the emulator's FIN_good-family runs collapse to 1 tick; the FIN
chains mix several DMS in one boot). Reported as PACING_NO_ENGINE_KEY —
walk ticks recorded (1613/1012/1111/321/3783/4561/1873), unjudged.

## 4. THE HONEST GAPS OF THIS CENSUS (named, not hidden)

1. **The CAMERA axis is only partly measured.** The walk logs carry no
   per-step camera prints: the camSet feed rows (targetSet/watchSet, 51
   pairs) are consumed at LOAD ("nothing to fire per-step",
   sh1_dms.c:sem_cam_fire), the scripted per-step rows exist only in
   AMUSE1/PARK (PARK's ride fn group 3 the walk never enters), and ZERO
   Event_CameraPositionSet/LookAtSet prints exist corpus-wide. The
   per-tick camera-angle diffing vs \`tools/camera_paths_table.json\`
   (which is the 2312-zone GAMEPLAY camera-roads table, not the
   cutscene DMS tracks) belongs to the camtrack harness family — this
   sweep measures the DMS-load feed markers + camShifts only.
2. **The walk-tick vs engine-VB unit assumption**: the ratios are
   completed walk ticks vs driver_cadence.json ticks exactly as
   prescribed; a cmpsteps-grade per-step entry/duration diff (the W182
   debt — the comparator is not public) would be the sharper instrument.
3. **The E2E probes**: NURSE1 15/15 PASS (the Lisa monologue gate);
   LAST5 3/6 — the god-birth slot spawn (func_800E9444
   Chara_Incubator), the lightning storyboard hooks (E14/E16/E20/E21/
   E25/E36/E37) and the LAST12 4696 chain line all FAIL in this walk.
4. **The emulator's player-answer law**: texts that wait for the player
   are auto-confirmed after 30 ticks by the emulator (its README); the
   port's headless walk has no answer — the AQSH1-class select-gate
   findings above are measured under that asymmetry.
5. **NOT PORTED / not walked, named**: the FMV STR movies (21 files —
   item #12 of the design doc's ledger, documented out of scope) ride
   several of these cutscenes (OPEN above all — its never-END loop is
   measured without the STR interleave); PARK's fn-group-3 camera rows
   (the gameplay-interleave Event_CameraPositionSet/LookAtSet pair) are
   never walked by the headless boot (the group needs the event
   dispatch, not the walk's fn group 0). No cutscene in this corpus
   failed to BOOT (walkErrors: 0) — the census's own "cannot boot"
   defect class has zero members.

## 5. WHAT IS GREEN (the no-defect rows — the fixes that hold)
26/34 of the cutscenes WITH expected voicelines fire their full sets
(the other 10 expect none); **11 cutscenes walk with ZERO defect rows**
(CAFE2, DWSTWY, ENDC, LOOKAR, NURSE1, PARK, RSU, UFO1, UFO2, UFO3,
UFO4); the pacing median sits at 0.97x; KITCHEN1's #938 anim-clock
(388/387 = 1.00x), NURSE1's #925 XA-window monologue (13/13 + the E2E
15/15) and the #943 Npc_SfxPlay families (11 cutscenes, 15 [anm-sfx]
fires) hold green.
