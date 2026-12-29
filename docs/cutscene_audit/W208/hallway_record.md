# W208-HALLWAY — the ghost-transparency chain: the full audit (verdict: the chain is ALREADY wired on main; this branch lands the verification gate + the battery repair)

Branch `w208-hallway` (base main `5c99fe76` = v33.382). Decomp
`/home/z/my-project/repos/silent-hill-decomp` @ `ae9ba34f` — every cite below
was re-read LIVE in this session (2026-12-29). The owner's standing bug:
"Lack of transparency — HALLWAY cutscene." The HALLWAY cutscene = map7_s02's
`HALLWAY.DMS`, driver `func_800DF21C` (src/maps/map7_s02/map7_s02_2.c:2093-2257,
read WHOLE).

## 1. THE ENGINE'S EXACT TRANSPARENCY MECHANISM (every cite re-read live)

The PS1 renders the HALLWAY ghosts semi-transparent through THREE cooperating
layers, plus the player-hide. None of them is a GPU "alpha value" in the modern
sense — the fade is a LIGHTING-INPUT dim, the blend is the GPU ABR mode.

### 1a. THE timer_C6 FADE — a lighting-INPUT dim (NOT GPU alpha)

- The driver's case 10 (map7_s02_2.c:2194-2204, read verbatim):
  - `:2195` `NPC_CHARA(1).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);`
  - `:2196` `NPC_CHARA(0).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);`
  - `:2197` `if (NPC_CHARA(0).timer_C6 > Q12(1.0f))` — the RAW value's strict
    `>`, tested on **NPC0 ALONE** (NPC1's timer is never tested);
  - `:2199-2200` the block clamps BOTH slots to `Q12(1.0f)`;
  - `:2202` `SysWork_StateStepReset();` — `include/bodyprog/game.h:506-513`
    sets `sysStateSteps[0] = NO_VALUE` (`-1`, include/decomp/types.h:44), so the
    next tick falls through to the `default:` clause = the cutscene END.
- THE CONSUMER: `WorldGfx_CharaDraw` (src/bodyprog/world/draw.c:1250-1292):
  `:1261` `timer = CLAMP(timer, Q12(0.0f), Q12(1.0f));`; `:1271-1279` while
  `timer != Q12(0.0f)` the draw's lighting INPUT is swapped to
  `Q12_MULT_PRECISE(Q12(1.0f) - timer, g_WorldEnvRenderWork.worldTintColor.r) << 5`
  (and g/b) through `WorldEnvRender_WorldLightingParamSet`
  (src/bodyprog/gfx/bodyprog_80055028.c:173-194 — it writes the **GTE color
  matrix** `colorMat` rows from the tint); `:1284-1291` the world tint restores
  after the draw. The mesh path consumes the matrix at
  bodyprog_80056D8C.c:1602-1613 (`SetColorMatrix(&g_WorldEnvRenderWork.colorMat)`
  + `gte_lddqa(...)` / `gte_lddqb_0()` — include/gpu.h:237-244: `ctc2 $zero,$28`
  zeroes the GTE background-color register). So the fade scales the DIFFUSE
  LIGHT INPUT to `(1 - timer) * tint` — a fade-to-black through the color
  matrix, and because the ghost's prims are ABR-1 ADDITIVE (1b below), a black
  additive primitive adds nothing: the ghost fades to INVISIBLE at timer 1.0.
- THE CALL SITES: every NPC passes its own slot's factor —
  `npc_main.c:362-365` (`WorldGfx_CharaDraw(curNpc->model.charaId, boneCoords,
  1, curNpc->timer_C6, ...)` gated by `AnimFlag_Visible`); the player his —
  `game_sys_states.c:173-179` (`WorldGfx_CharaDraw(Chara_Harry, ...,
  PLAYER_CHARA().timer_C6, 0)`). `timer_C6` starts at 0: the `Chara_Spawn`
  bzero (src/bodyprog/chara/spawn.c:93).

### 1b. THE GHOST'S MATERIAL BLEND — file-shipped semi-transparency

- `CHARA_FILE_INFOS[Chara_GhostChildAlessa]` (src/bodyprog/sys/chara_file_
  infos.c:43) = `{ FILE_ANIM_TAR_ANM, FILE_CHARA_TAR_ILM, FILE_CHARA_TAR_TIM,
  Q8(0.25f), BlendMode_Additive, ... }` — the ghost child IS the TAR trio, and
  her blend mode is **ABR-1 Additive** (the enum: include/gpu.h:26-28 —
  `BlendMode_Average = 0, BlendMode_Additive = 1, BlendMode_Subtractive = 2`).
  Dahlia's row is the same ABR-1 (chara_file_infos.c:38).
- The load-time ABR bake: `WorldGfx_CharaModelProcessLoad`
  (draw.c:1229-1248) passes `CHARA_FILE_INFOS[model->charaId].
  materialBlendMode % 4` (:1238) into `Lm_MaterialFileIdxApply` ->
  `Material_FsImageApply` (src/bodyprog/gfx/materials.c:130-160), which packs
  the DR_TPAGE attribute `((blendMode & 0x3) << 5)` (:155) — the GPU texture-
  page ABR bits.
- The prim-side law: the mesh path writes the GP0 code word
  `poly.gt3->code = ((prim->bits1.flags >> 15) * 2) | 0x34;`
  (bodyprog_80056D8C.c:1968) / `poly.gt4->code = ((prim->bits1.flags >> 15)
  * 2) | 0x3C;` (:2027) — the prim's isTransparent bit (bit 15) becomes the
  polygon command's semi-transparency bit (`0x34`->`0x36`, `0x3C`->`0x3E`),
  the swanstation GPU-side twin this tree audits against (the raster law:
  sh1_raster.c:406-427's RP_ADD_TEX_STP class, the two-step 5-bit dither +
  saturating `min(31, B5+F5)` add, sh1_raster.c:1385-1464 with the
  gpu_sw_backend.cpp cites; the STP-texel gate :1321-1337).
- The ghost child is FILE-SHIPPED in this class: the W189 census (the
  pre-existing comments at sh1_anm.c:1748-1757 / sh1_water.c:5693-5694) counts
  **467/467 AB-flagged prims + the STP-set CLUT** on TAR.ILM. THIS SESSION
  could not re-count the raw ILM (the sandbox's CDN rip has no CHARA/ tree —
  DISCLOSED); the DERIVED form was re-verified instead: the staged
  `glbs_chara/TAR.glb` carries **10/10 materials with `sh1xStp: 1` +
  `sh1xBlendMode: "BlendMode_Additive"`** (the converter's per-material
  law: tools/ilm2gltf.py:1228-1236 keys every texture variant on
  `(pal_row, pal_x, prim.is_transparent)`; :1424-1439 writes the extras), and
  the loader consumes them (src/sh1_sh1x_ot.c:333-350 -> `mat.charaStp` /
  `mat.charaAbr`).

### 1c. DAHLIA'S WHOLE-MODEL TOGGLE (the runtime class)

- Dahlia's first update tick after spawn runs `Dahlia_Init`
  (src/maps/common/characters/dahlia.c:37-40: `controlState ==
  DahliaControl_None`; dahlia.h:7 `DahliaControl_None = 0`; Chara_Spawn seeds
  0, spawn.c:107). `Dahlia_Init` (dahlia.c:445-461) contains
  `#ifdef MAP7_S02 WorldGfx_CharaModelTransparentSet(Chara_Dahlia, true);`
  (:458-460). Kaufmann's twin: kaufmann.c:27-29 + `#ifdef MAP7_S02
  WorldGfx_CharaModelTransparentSet(Chara_Kaufmann, true);` (:438-439).
- `WorldGfx_CharaModelTransparentSet` (draw.c:1034-1070) = `Lm_`
  `TransparentPrimSet` (materials.c:18-37: EVERY prim's
  `bits1.bits.isTransparent`) + the **all-256-entry CLUT STP rewrite**
  (`data[i] |= 1 << 15` transparent / `data[i] &= SHRT_MAX` opaque, :1054-
  1066). HALLWAY's NPC1 IS Dahlia (case 0: `Chara_Load(1, Chara_Dahlia, ...)`
  + `Chara_Spawn(Chara_Dahlia, ...)`, map7_s02_2.c:2126/:2129), so in this
  cutscene BOTH ghosts are semi-transparent: the child by file, Dahlia by
  the init toggle — and BOTH ride the timer_C6 fade of 1a.

### 1d. THE PLAYER-HIDE LAW

- case 1: `Model_AnimFlagsClear(&PLAYER_CHARA().model, AnimFlag_Visible)`
  (map7_s02_2.c:2145); case 4 restores (:2163); the default exit restores
  again (:2233). The flag gates the DRAW CALL itself (game_sys_states.c:173
  for the player, npc_main.c:362 for the NPCs — model.h's Set/Clear are the
  plain `|=` / `&= ~` writes).

## 2. WHERE THE PORT'S CHAIN BREAKS — THE VERDICT

**The transparency chain itself does NOT break on main** — every link is
wired (all verified live this session):

| link | port site (verified) |
| --- | --- |
| the rows | tools/driver_semantics.json HALLWAY `timerC6s` = 2 rows (npc1 cite :2195, npc0 cite :2196; both step 10 `grow`, rateF 0.25, capQ12 4096; ONLY npc0 carries `firesStepReset: 1` — the engine's test reads NPC0 alone); `animFlags` = 3 rows (:2145 clear / :2163 set / :2233 default set, all PLAYER); `heroRotYs` = +`Q12_ANGLE(16.88f)` = deltaQ12 192 (:2255; fixed_point.h:450-451 `Q12(deg/360)`); `lightIntensities` = 0.8@0 (:2133) + 1.0@default (:2225). The compiled twin: src/sh1_dms_dr_tab.h:5771-5772 (`{10,0,1,0,1024,4096,-1,0,0}` / `{10,0,0,0,1024,4096,-1,0,1}`), the driver row :7046 `k_semCTimerC6s + 0, 2` |
| the extraction | tools/gen_driver_semantics.py:2843-2927 (the clamp-block pre-scan, the W189 `firesStepReset` on the TEST slot alone) + :3791-3852 (the write rows) |
| the consumer | src/sh1_dms.c:11510-11584 — the (b1.5) W148 block: per-tick `+= DMS_Q12_MULT_PRECISE(dt, rate)`, the W169 RAW-value pre-clamp capture + the strict `> cap` clamp, the cap-gated step reset (`semStep = -1`), the hand-off `sh1_anm_npc_timer_c6` |
| the ANM carriers | src/sh1_anm.c:5360-5372 (`sh1_anm_npc_timer_c6`), :5398-5417 (`sh1_anm_chara_transparent_set` / `_blend_mode_set`), :5435-5479 (the item lookups), :4909-4958 (the W155 visible gates + `sh1_anm_item_hidden`) |
| the render dim | src/sh1_render.c:620-668 — the W191 INPUT-scale law: `c6fade` CLAMP, `f = 4096 - c6`, `tintS[c] = (f * worldTintColor[c]) >> 12` feeding all three light paths |
| the blend passes | src/sh1_water.c:5681-5725 — the W179 select: `charaT > 0` -> the ABR pass (RP_ADD_TEX_STP for ABR-1), `charaT < 0 && m->charaStp && m->charaAbr >= 0` -> the per-texel-gated pass (the file-shipped ghost class); the raster ABR classes sh1_raster.c:1385-1520 |
| the ghost binding | src/sh1_anm.c:1758-1760 — `ANM_DMS_NAMES` `{ "ALES", "GhostChildAlessa" }` (the W189 fix: the DMS roster's "ALES"/"ALESSA" track (map7_s02_2.c:2241; dms.c:79-93's 4-char strncmp) binds TAR, not the adult AR) |
| Dahlia/Kaufmann init | src/sh1_dms.c:6448-6483 — `sh1_dms_chara_init_transparents`: the 6 MAP7_S02 drivers (DRIVR/HALLWAY/HIDDEN1/KITCHEN1/NURSE1/NURSE2 — the overlay's own Fs_QueueStartRead set, tools/room_cutscene_table.json `overlays["MAP7_S02"]` = exactly those 6) fire `sh1_anm_chara_transparent_set("Dahlia"/"Kaufmann", 1)` at boot |
| the player hide | sh1_dms.c fires the 3 animFlag rows (walk-verified); the render gate sh1_water.c:3022-3029 |

The LIVE E2E proves the whole chain fires (see §4). **The break this session
DID find is in the BATTERY**: the W206/W207 merges (lightcon #1076, seedadv
#1077, arrows #1087) grew new cross-file symbols that the two unity-build
harnesses never picked up — on pristine main `w156_counter_walk_harness.c`
and `w161_animflag_fire_harness.c` **die at ld**, leaving **FIVE gates red**
(w156_counter_walk, w161_animflag_numeric, w179_chara_transparency,
cutscene_fire_rows, w187_spawn_payload — each verified red on pristine
`5c99fe76` this session by stashing the repairs and re-running):
- `sh1_cutscene_light_fixed_pose` (declared sh1_dms.c:7658, defined
  sh1_playback_selfview.c:278 — not in the harness unity lists),
- `sh1_anm_npc_set_status_seed` (sh1_anm.c:5089),
- `sh1_anm_npc_set_unlock` (sh1_anm.c:3445),
- the w161-only `sh1_ufo_cutscene_*` family (src/sh1_ufo.c — w161 had never
  added the module to its unity list; w156 got it in W204).

## 3. WHAT THIS BRANCH LANDS

1. **The harness repairs** (the whole src/ diff — no engine code changed):
   - `tools/tests/w156_counter_walk_harness.c`: +3 stubs (lightcon carrier,
     seedv SetState, AnimLock consumer) following the harness's own
     walk-only law (the real-build proofs live in w206_lightcon_test.py /
     w207_arrows_test.py).
   - `tools/tests/w161_animflag_fire_harness.c`: +`#include "sh1_ufo.c"`
     (the W204 w156 fix mirrored) + the same 3 stubs.
2. **The gate** `tools/tests/w208_hallway_test.py` (the style follows
   w206_lightcon_test.py / w207_endsnow_test.py): 5 sections pinning the
   complete chain — A the live decomp laws (19 checks, every cite re-read),
   B the generated rows, C the port wiring markers, D the LIVE standalone
   DMS walk E2E (no room GLB needed: D1 the END, D2 the hide/restore, D3
   both ramps 81 ticks 0->1.0 at 0.25/s + the RAW cap cross firing the step
   reset, D4 the render player-hide probe via FOGPOC_CHARA_TRACE: no HERO
   transform while hidden, transform returns after the restore), E the
   battery discriminator (both harnesses compile; pristine main fails).
3. This record.

Diffstat (committed):
```
 docs/cutscene_audit/W208/hallway_record.md | 243 +++++++++++++
 tools/tests/w156_counter_walk_harness.c    |  23 +
 tools/tests/w161_animflag_fire_harness.c    |  27 +
 tools/tests/w208_hallway_test.py            | 466 +++++++++++++++++
 4 files changed, 759 insertions(+)
```
No engine src/ file is touched.

## 4. GATE RESULTS (verbatim summary)

- `w208_hallway_test.py`: **42 PASS, 0 FAIL, 0 SKIP** (sections A-E; D4 ran
  with the staged glbs_chara).
- Build: `rm -f fog_poc && make -j4` — **0 warnings**, link line
  `cc -O2 -std=c99 -Wall -Wextra -Wno-unused-parameter -o fog_poc src/fog_poc.c -lm`.
- Battery: driver_semantics **46 ok / 0 FAIL**; w156_counter_walk **6 ok**;
  w161_animflag_numeric **29 ok**; w179_chara_transparency **20 ok** (incl.
  the raster G1-G5 blend classes); cutscene_fire_rows ALL PASS;
  w187_spawn_payload ALL PASS; cutscene_animstatus ALL PASS;
  cutscene_light_intensity ALL PASS; w167_heroroty ALL PASS;
  default_clause_rows ALL PASS; w167_dms_roster_census ALL PASS;
  cutscene_mode ALL PASS (with the 13-room corpus staged under the
  gitignored glbs_all/); w187_cull_npc **40/40** (same staging);
  w187_hallway_ghostchild A+B PASS (C SKIP: needs a room GLB);
  actors_hold PASS.
- Pristine-main discriminators (verified by `git stash` of the two harness
  files + re-run): w156_counter_walk FAIL (ld: undefined
  `sh1_anm_npc_set_status_seed`), w161_animflag_numeric FAIL (harness rc 1),
  w179_chara_transparency 1 FAIL (R4), cutscene_fire_rows 1 FAIL (E),
  w187_spawn_payload 2 FAIL — all green on this branch.

## 5. DISCLOSED SKIPS + PRE-EXISTING REDS (NOT this branch's)

- **The ER02FD embed leg**: HALLWAY's authored room `ER02FD`
  (sh1_dms.c:171-194 `k_dmsRoom`) is NOT in this sandbox's 13-room corpus
  (work/corpus/glbs_all has ER02FC/ER03FD, not ER02FD) — the room-GLB-embed
  walk is SKIP-disclosed; the standalone loose-DMS walk (the design's own
  fallback) carries the E2E.
- **The 467/467 raw-ILM census** (1b above) — the W189 number could not be
  re-counted (no CHARA/ tree in the partial rip); the derived GLB form
  (10/10 materials stp=1 + Additive) was verified instead.
- Pre-existing environmental reds on main (unchanged by this diff, all
  fixture-class): dms_timer_law_test (hardcoded `/tmp/dmsfix/fog_poc` +
  `/home/z/my-project/riptest/e2e/ER04FD.glb`), dms_glb_test (needs ER0000 +
  the 493-room re-rip), dms_crosscheck (`/tmp/cutscene/open.csv`),
  cutscene_dialogue_test (the room rip from the partial CDN state),
  actors_hold/cutscene_restart in a bare worktree (no corpus staged).
- **A REAL pre-existing data red on main** (for the coordinator, NOT fixed
  here — one issue per branch): container_swap_test R1 FAILs on pristine
  main ("every load row's buffer is the decomp's own FS_BUFFER — 42 rows,
  bad [(('DRIVR', 0, 0, 'DRIVR'), 11, [])]").

## 6. THE HONEST DISTANCE-TO-ACCURACY (the HALLWAY front)

The HALLWAY transparency law is COMPLETE and engine-faithful at the source
level, and the standalone E2E proves the runtime fires it end-to-end. What
is still NOT proven, largest first:
1. **The pixel-level room composite**: no gate has rendered HALLWAY in its
   AUTHORED room (ER02FD) — the room GLB is absent from every corpus in
   this sandbox. The embed leg (the room-GLB-embedded DMS + driver table)
   is design-verified only. The 493-room re-rip must stage ER02FD to close
   this.
2. **The raw ILM re-census** (the 467/467 count) — needs the full CHARA
   re-rip; the GLB-derived form is verified.
3. **The XA/dialogue/anim front** (out of scope here): the walk's dialogue
   XA is DATA-ONLY in this sandbox (no payload staged — the NURSE1-class
   root cause, W207's record).
4. The remaining screen-space laws (the 11/12 fade pair, the border) ride
   the standing fade families — not re-audited this session beyond the
   walk's END behavior.

## 7. WHAT THE NEXT SESSION MUST DO

1. Merge this branch; re-run the five repaired gates on the merged main
   (the regression proof).
2. Stage/rip ER02FD (the HALLWAY room) — then run
   `FOGPOC_CUTTRACE=1 ./fog_poc --glb glbs_all/ER02FD.glb --cutscene HALLWAY
   --no-hud` and add the pixel legs (a shot diff at the step-10 window
   mid-ramp vs the pre-ramp frame: the ghost's additive contribution must
   halve at t50%) to the gate's D section.
3. The container_swap_test R1 red (the DRIVR row's empty buffer list) —
   triage it as its own issue.
4. The corpus re-rip queue (the W207 remains) — it closes 2.1/2.2 above
   and the NURSE1 dialogue payload class.
