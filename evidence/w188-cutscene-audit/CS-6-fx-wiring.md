# CS-6 — IN-CUTSCENE VISUAL EFFECTS WIRING AUDIT (blood / glass / fire / smoke / acid / drool)

Audit wave W188, task CS-6. PoC HEAD b76ce38a (READ-ONLY). Decomp: /home/z/my-project/work/silent-hill-decomp.
User bug: "Missing blood, glass and fire visual effects that are supposed to run in specific cutscenes."
Method: full enumeration of the decomp's in-cutscene effect fire sites (every spawn-family call site in
src/maps/** + the map drivers), cross-checked one-by-one against the PoC's row chain
(tools/driver_semantics.json → src/sh1_dms_dr_tab.h → src/sh1_dms.c walk apply fns → the modules),
plus the module-level binding gates in src/sh1_main.c. Every cited line was read by me.

------------------------------------------------------------------------------------------
## 0. THE DECOMP FIRE-SITE CENSUS (complete)

`sharedFunc_800CAAD0_1_s05()` (the emitter start, particles/fire.c:26-76) has exactly 3 call sites
in src/maps (grep over the whole tree):

| # | Site | Kind | Driver? | PoC status |
|---|------|------|---------|-----------|
| F1 | map1_s05.c:313 (Map_WorldObjectsInit, :283-329; field_1=2 at :300, revisit→0 at :310) | room-boot ambient (church fireplace) | NOT a cutscene | module boot stand-in (documented) |
| F2 | map3_s05.c:538 (func_800D64E0 case 10, :520-541: field_1=3, field_C=0x12C, mode-3 burn-down, full s_MapOverlayHdr_5C write) | **CUTSCENE** — the AltHospitalBF lighter-at-the-fireplace event (map_events.c [13]: Item Lighter @ mapPoint 18 → eventParam 8) | event cutscene, **no DMS** (no Fs_QueueStartRead in map3_s05.c) | **NOT MODELED** (see §3) |
| F2b| map3_s05.c:560-561 (same fn case 14: field_1=1, field_2=4 — the ramp-up re-config) | cutscene | event cutscene | NOT MODELED |
| F2c| map3_s05.c:591-597 (same fn default: FILTERED kill `field_A==8||11 → 0`) | cutscene | event cutscene | NOT MODELED |
| F3 | map4_s01_2.c:847 (func_800D3420 = AQRM fn group 1, case 0, :828-847) | **CUTSCENE** (DMS AQRM part 2) | DMS driver (44-corpus) | **WIRED** ✓ |
| F3b| map4_s01_2.c:936-939 (case 9) + :1062-1065 (default) — the backward all-slot kill | cutscene | DMS driver | **WIRED** ✓ |

Also: map1_s05.c has TWO more fireplace cutscenes with fire writes but NO emitter start (they reuse
the F1 boot fire):
- func_800D49AC (:82-175): case 2 `field_1 = 3` (:136 — the burn-down flare), skip path :90-103
  (field_1=0 + the 8..11→12 dormant conversion). The LIGHT-the-fireplace cutscene.
- func_800D4D1C (:177-281): case 2 `field_1 = 1, field_2 = 3` (:245-246 — the ramp-up grow).
Both are event cutscenes (no DMS), NOT in the PoC's 44. → NOT MODELED (§3).

The W179 gate's sweep (tools/tests/cutscene_fire_rows_test.py check A) deliberately scopes the
corpus to "the files the semantics' own row cites name" — map1_s05.c/map3_s05.c are excluded BY
DEFINITION ("not driver files"), so the sweep cannot see F2/F2b/F2c or the map1_s05 pair.

## 1. THE BLOOD CENSUS (complete)

grep of `func_8005F6B0|func_800625F4|func_8005E70C` over src/maps (the whole blood family):

SPLASH (func_8005F6B0):
- map6_s04_2.c:3900 (func_800E73B4, called every tick of AMUSE1 case 2, window Q12(6)<t<Q12(8),
  USA (…, 9, 15) — the version gate at :3899-3903) → **PoC row ✓** (AMUSE1 step 2, size 9, type 15,
  window 24576..32768, HERO + Q8(10,-17,30)→Q12(160,-272,480)).
- map7_s03_3.c:6470 (LAST3 case 49, NPC0+Q12(0.2,-0.9,0.2), (…,8,1), accumulator re-fire
  :6457-6468) → **PoC row ✓** (step 49, interval 1229, LITL).
- dahlia.c:279 (DahliaControl_19 — the boss-death scripted splash, keyframe>=40) — NPC control
  (combat), NOT a cutscene driver. Out of walk scope (no rows possible).
- stalker.c:1924 / romper.c:1131 / split_head.c:403 — enemy combat AI. Out of scope.

POOL (func_800625F4):
- map3_s00_2.c:163-165 (HP1F03 case 0 ×3: (95.8,0,101.27)/(96.05,0,101.07)/(96.1,0,100.68),
  r=0x48 c=2 g=1) → **PoC rows ✓**.
- map5_s02_2.c:650 (POOL1 case 21: (139.3,0,23.6) r=120 c=3 g=1) + :781 (case-45 skip-tail twin)
  → **PoC rows ✓** (both).
- map3_s03.c:832-833 (func_800D2CDC case 7 — the blood-pack cutscene: r=110/100 c=15 g=0 at
  (-141.7,0,60.2)) — event cutscene (no DMS), NOT in the 44 → **NOT MODELED** (§3).
- map3_s03.c:1083-1090 (Map_WorldObjectsUpdate, MAP_CHUNK_CELL(-4,1) — the chunk-load persistent
  kitchen stains, r=0x48/0x28/0x6E/0x64 c=15 g=1) — map-chunk code, NOT a cutscene → NOT MODELED
  (out of the walk class; the room render never shows these stains).

CLEAR (func_8005E70C):
- map7_s03_3.c:6487 (LAST3 case 50) → **PoC row ✓** (full).
- map5_s02_2.c:789-793 (POOL1 case 46, the FILTERED type-1 forward clear) → **PoC row ✓** (filtered=1).
- map7_s03_3.c:5546 (func_800E3B6C case 0 — the pre-LAST4 ending wrapper) + :5608
  (func_800E3D18 case 0 — the pre-LAST5 wrapper) → **NO PoC rows** (the wrapper machines are
  modeled as ending-dispatch rows, sh1_dms_dr_tab.h:6474-6480, but no bloodClear rows ride them).
  Minor: in linear playback LAST3's own case-50 clear fires first, so the miss only shows on
  combat-soiled routes. → MISSING (minor).
- map4_s05.c:250 (func_800D6800 case 2 — an event cutscene, map_events.c [1] EventFlag_350) →
  **NOT MODELED** (event cutscene, not in the 44).

The map1_s01 LOCKER driver (func_800D87C0) has NO blood call (read in full, :813-1000 — the cat
scene; the "dead body" is a model, not particles). HSPTL2-6 (map3_s06/map3_s04/map4_s04/map7_s00)
and NURSE1/2 (map7_s01/map7_s02) drivers have NO blood-family calls either — REFUTED as missing
sites (the task brief's examples).

## 2. THE GLASS CENSUS + THE WIRING GAP (CONFIRMED BUG)

`sharedFunc_800CCB8C_0_s01()` has exactly 3 call sites:
- map0_s01_events.c:688 — **CAFE2** (MapEvent_AirScreamerIntroCutscene, case 15):
  (&D_800CCA1C, &D_800CCA28, Q12(2.5), Q12(0.05), Q12(0.6), Q12(0.4), Q12(0.1), 0).
- map0_s01_events.c:701 — **CAFE2** case 17: (…, Q12(3.0), Q12(0.08), Q12(0.4), Q12(0.4), Q12(0.058), 0).
- map7_s01_2.c:962 — the **Nowhere window** (func_800D8FF8 case 6, an event cutscene, no DMS):
  (&D_800CC594, &D_800CC5A0, Q12(2.4), Q12(0.022), Q12(0.18), Q12(0.2), Q12(0.05), 0).

PoC state:
- **sh1_dms.c contains ZERO glass references** (grep: no match). driver_semantics.json has NO
  glass row family (the driver fields list has blood*/fire*/fxFlags but nothing glass);
  glb_dms_embed.py emits only fireStarts/fireKills + bloodSplashes/bloodPools/bloodClears
  (tools/glb_dms_embed.py:1019-1071,1191-1192). So the break is **NOT wired to the walk steps**.
- The module fires at its own derived event tick (src/sh1_glass.c):
  GLASS_BREAK_EVENT_TICK_MAP0_S01 = 206 (sh1_glass.c:202), MAP7_S01 = 253 (:201), pair +53
  (GLASS_BREAK2_DTICKS :166). Default --glass-break 0 → glass_event_tick (:627-635); the CLI
  only overrides the tick number. It fires on the SESSION clock (glass_sync_live(&Gs, P.t), the
  live window sh1_preview.c:407-410, the shot loops sh1_main.c:8103, the r2shot :7783).
- **MISTIMING PROOF (runtime)**: the W117 derivation (sh1_glass.c:186-200) sums ONLY the
  deterministic ramp chain (11/15 + 15/15 + 22/15 + 39/18 s + 1.5 s = 6.87 s = 206 ticks) and
  explicitly EXCLUDES the two message steps ("event-internal I/O"). But the messages
  (map0_s01_events.c:627 msg 62 "~J0(1.1)", :635 msg 63 "~J0(4.5)") are TIMER-terminated in the
  engine (sh1_mapmsg.c:59-69 — the ~J0 timer IS the cutscene's end), and the PoC walk models
  that hold (sh1_dms.c:8355 "the message still displaying: the step HOLDS"). Measured with the
  w156 walk harness on the real CAFE2.DMS: the walk enters step 15 at **tick ~453** and step 17
  at ~tick 504 — the module fires the breaks at 206/259. **The cafe window shatters ~247 ticks
  (~8.2 s) early — during the "Huh? Radio?" message (step 7), before the AirScreamer appears
  (steps 13-14).** By the time the walk's camera reaches the window, every shard has landed and
  been culled (the FLY state kills on floor contact) — the viewer sees NO glass break at the
  right beat = the user's "missing glass" for CAFE2. CONFIRMED.
- MAP7_S01: the module fires at tick 253 (8.43 s) into ANY map7_s01 room session (the gate is
  overlay==1 alone, sh1_main.c:7369-7371) — including NURSE1/NURSE2/DRIVR cutscene sessions where
  the engine has no break. The engine's break lives in the func_800D8FF8 event cutscene (not
  modeled at all — not a DMS). CONFIRMED (approximation, fires uninvited).
- Doc nit: sh1_glass.c:8 names the caller "MapEvent_CafeCutscene steps 15 / 17" — the actual
  function is MapEvent_AirScreamerIntroCutscene (:577; MapEvent_CafeCutscene is :140 with no glass).

## 3. THE SMOKE CENSUS + THE WIRING GAP (CONFIRMED MISSING)

`sharedFunc_800CB7F4_1_s01()` has exactly 2 call sites:
- map1_s01.c:252 (func_800D7308 case 6 — the chemical-on-the-hand-statue event, map_events.c [13]:
  Item Chemical @ mapPoint 12 → eventParam 6; the kill at case 9 :265-272) — event cutscene (no DMS).
  PoC: the module runs the verbatim column AT ROOM BOOT (sh1_smoke.c:485-487 "the cutscene's
  emitter start … the developed column exists from frame 0") and lets it run to the ramp's natural
  death (20.1 s, :121-125) instead of the engine's +6 s cutscene kill. Documented approximation.
- **map6_s04_2.c:4044 — the AMUSE1 cutscene smoke** (func_800E7944 stage 0, called by the AMUSE1
  driver: case 6 :2515 → start, cases 7/9 :2521/:2534 → stage 2 (the per-tick NPC-bone follow),
  case 8 :2528 → stage 1 (the shrink), case 10 :2543 + default :2657 → stage 3 (the 13/14 kill)).
  PoC: **NO walk rows of any kind** (no smoke row family in driver_semantics.json / the embedder /
  sh1_dms.c); `smoke_stage()` is dead code — `__attribute__((unused))`, zero callers
  (sh1_smoke.c:501-517). The module is enabled for ANY MAP6_S04 session (A.smoke.enabled =
  smokeOverlay >= 0, sh1_main.c:7431) and boots stage 0 with the **MAP1_S01 school origin as the
  MAP6_S04 stand-in** (sh1_smoke.c:472-477 — field_14/18/8 default to kSmokeCfgMap1S01's
  (-59.2, 99.5): "the NPC bone the PoC does not animate — the origin is the --smoke-at stand-in").
  In the park room's coordinate space that is off-geometry → the AMUSE1 parasite smoke is
  effectively INVISIBLE, and the shrink/kill never run. CONFIRMED MISSING (AMUSE1, the
  Cybil/parasite smoke).

## 4. THE OTHER FAMILIES (scoped answers)

- **ACID** (Particle_AcidSpawn): twinfeeler.c:2243 / floatstinger.c:457/:485 — enemy combat only,
  never a cutscene driver. The PoC module is a --acid/--acid-throw debug stand-in. Correctly NOT
  walk-wired. No missing cutscene rows.
- **DROOL** (Particle_DroolSpawn): split_head.c:1775 — combat only (bound via the map headers'
  func_6C, map1_s05/map1_s06). No cutscene rows needed.
- **UFO** (Particle_UfoSpawn): the 5 UFO DMS drivers (UFO1-5: map1_s03.c:1523-1539,
  map4_s05.c:411-426, map5_s01.c:880-1015, map6_s01_2.c:777-823, map6_s02_2.c:473-582) — the
  PoC's sh1_ufo.c is a POST-event stand-in (fires the overlay's saucer emitters every tick from
  boot at the (0,0,0)-ish stand-in positions, sh1_ufo.c:176-182) — NOT wired to the walk steps.
  Same class as glass/smoke (family stands in, no step rows). Out of the user's bug list but a
  real accuracy gap for the UFO-ending cutscenes.
- **WEATHER/ENV**: env-preset driven (WorldEnv_PresetsSet rows are wired, W172; the weather
  compile gate W76 is in). Out of this bug's scope.

## 5. THE FIRE WIRING (the wired half — VERIFIED CORRECT)

- kFireCfgMap4S01 (sh1_fire.c:192-195) is verbatim vs map4_s01_2.c:828-843 (field_C=0xFA=250,
  field_1=3, all 22 fields — re-checked line by line). kFireCfgMap3S05 (:187-190) is verbatim vs
  map3_s05.c:520-536 (incl. field_A=Q12(1.0)=4096, field_12=-819, field_14=204, field_18/1A=2457
  — the TO_FIXED truncations). kFireCfgMap1S05 vs map1_s05.c:289-304 ✓.
- Rows: JSON AQRM {step 0, fnGroup 1, mode 3, cfg Map4S01} + kills {9, -1} == compiled
  k_semCFireStarts {(0,1,3,2)} / k_semCFireKills {(9,1),(-1,1)} (sh1_dms_dr_tab.h:6201-6208).
- Walk: sem_fire_group (sh1_dms.c:6285-6316) → sem_fire_start_apply → sh1_fire_cutscene_start
  (the extern at sh1_dms.c:858) → fire_cutscene_consume at the sync head (sh1_fire.c:622-641,
  the cfg-binding assertion); sh1_fire_kill via the END default-clause hook; the armed-session
  hold (sh1_main.c:7317 `ovr.cut && fireOverlay == 2` → sh1_fire_cutscene_hold, the runtime
  re-arm). Runtime proof (w156 harness, real AQRM.DMS): FIRESTART cfg=2 mode=3 at fn-group-1
  case 0, FIREKILL once at the case-9 entry (tick 8), fn group 0 never fires. W179 GATE: ALL PASS.
- The fire side of the user's bug is therefore only the event-cutscene class (§0 F2/F2b/F2c and
  the map1_s05 pair): the module HAS the verbatim configs but nothing drives them — the
  fireplace cutscenes are not playable (no DMS), and the plain rooms instead boot the sustained
  stand-in (for MAP3_S05 the engine has NO fire at all outside the cutscene — Map_WorldObjectsInit
  (map3_s05.c:923-955) starts none; for MAP1_S05's first visit the engine boots 300 dormant in
  mode 2 = NO visible fire, map1_s05.c:300, until the flare cutscene). Documented approximations
  (sh1_fire.c:63-72), but wrong-extra fire where the engine shows none.

## 6. RUNTIME GATES (run at HEAD)

| Gate | Result |
|------|--------|
| tools/tests/cutscene_fire_rows_test.py (W179) | **ALL PASS** (A-F, incl. the real-walk + module harnesses) |
| tools/tests/w181_blood_module_test.py | **ALL PASS** (A1-D8b) |
| tools/tests/w181_cadence_walk_test.py | **FAIL at check 2** — the harness does not LINK: `undefined reference to sh1_blood_cutscene_splash/pool/clear/emitter_follow` (4 symbols). The W181 landing added the walk's blood calls (sh1_dms.c:6377/6432/6460/6521) and updated w156_counter_walk_harness.c:135-158 with the stubs, but w181_cadence_walk_harness.c was NOT updated. **BROKEN GATE at HEAD.** |
| tools/tests/check_firetex_faithful.py | needs a GLB argument — no room GLBs staged in this sandbox (assets/sh1 carries ANIM/BG/CHARA/TIM only; /tmp/fetch_bg.log shows IPDs, no GLBs) — cannot run here |
| tools/tests/w151_glass_walk_law_test.py --decomp … | **ALL PASS (12/12)** |
| tools/tests/w151_glass_rng_law_test.py | R1 PASS live (the decomp law); R2-R4 could not run (the test's REPO path derivation) — R2 verified by direct read: both glass_rand16 draws hoisted BEFORE the `if (t1 > 0)` guards (sh1_glass.c:493/:503) = the fixed W151 form |
| tools/tests/envfx_boot_census_test.py --decomp … | E1/E2/E6a/E7 PASS; E3/E4/E5 FAIL = the staged riptest GLBs absent (environmental). **E6a is STALE**: it re-derives the OLD pre-#910 clocks (243 MAP7_S01 / 258 MAP0_S01 — the flat-seconds arithmetic in derive_event_ticks, envfx_boot_census_test.py:157-197, which ignores the cafe's Q12(26.0f) head start at map0_s01_events.c:599 and the 44-frame beat law) and asserts THOSE; sh1_glass.c carries the PR#910 re-derived 253/206 (sh1_glass.c:177-202). E5 compares the binary's @tick against t7=243 — it would FAIL on a full corpus run (the binary prints 253). Latently red / self-consistent-stale. |
| tools/tests/driver_semantics_test.py (SH1_DECOMP set) | 46 ok, 0 FAIL (the 4 FAILs without the env var are the missing-decomp-path artifact) |
| w156 walk harness (my run, real DMS files) | HP1F03: 3 BLOODPOOL r=72 c=2 g=1 ✓; AMUSE1: 6 BLOODSPLASH (window) ✓; LAST3: 32 BLOODSPLASH (interval) + BLOODCLEAR filtered=0 ✓; POOL1: stalls at step 14 in the harness only (the awaitAnim stub never ends — the real ANM runtime does); the step-21/45/46 rows exist + the mechanism is proven. CAFE2: step 15 @ tick ~453, step 17 @ ~504 (the glass-mistiming proof, §2). |

## 7. VERDICT

### (1) CORRECT — verified surfaces
- FIRE in the DMS corpus: **AQRM case-0 lit (mode 3, cfg 250 verbatim) + case-9/default kills —
  fully wired, gate-proven at runtime.**
- BLOOD in the DMS corpus: **all four sites** (AMUSE1 case 2 USA type-15 window re-fire; LAST3
  case-49 interval re-fire + case-50 full clear; HP1F03 case-0 ×3 pools; POOL1 case-21 + case-45
  pools + the case-46 FILTERED clear) — rows, constants (positions/radii/colors/growth, the 819/%409
  re-fire law), embed + compiled tables + the walk consumers, runtime-proven for 3 of 4 (POOL1
  blocked only by the harness stub).
- Module laws: sh1_fire.c / sh1_glass.c / sh1_blood.c configs verbatim vs the decomp (re-checked
  field-by-field); the W186 C3b "module exact" claim holds for fire; the glass walk/RNG gates
  pass 12/12 + R1.
- Env-effect texture flags (the glass/fire/blood sheet rows) — the ripper == the decomp
  (envfx E7 PASS).

### (2) BROKEN — confirmed bugs with the exact fix
1. **w181_cadence_walk_harness.c does not link at HEAD** (the W181 blood stubs missing) →
   w181_cadence_walk_test.py FAILS. Fix: add the 4 stubs mirroring
   w156_counter_walk_harness.c:135-158 (sh1_blood_cutscene_splash/pool/clear/emitter_follow).
2. **The glass break is not wired to the walk** (no glassStarts family; zero glass code in
   sh1_dms.c) and the module's own clock (206/253) is mistimed vs the walk it plays alongside:
   measured, the CAFE2 break fires ~247 ticks (~8.2 s) before the walk's step 15 (during the
   radio-message holds the W117 derivation wrongly excluded — the engine's ~J0 messages are
   timer-terminated, map0_s01_events.c:627/:635, sh1_mapmsg.c:59-69). Fix: add a glassBreaks row
   family (driver, step, the verbatim call constants) to gen_driver_semantics.py → the JSON →
   the embedder → sh1_dms.c (fire at step 15/17 of CAFE2 via the walk; the module already carries
   the verbatim kGlassBreak configs), retire/keep the tick clock as the no-walk fallback.
3. **envfx_boot_census_test.py E6a/E5 pin the pre-PR#910 clocks** (243/258) while the module
   carries 253/206 — the gate validates the old arithmetic against itself and would fail E5 on a
   corpus run. Fix: update derive_event_ticks/the E6a+E5 expectations to 253/206 (or gate them
   off the module constants), and re-run on the staged corpus.

### (3) MISSING — effect sites with no row (the cutscene + the decomp cite)
- **AMUSE1 smoke** (the parasite smoke): map6_s04_2.c:4044 via func_800E7944(0) at the driver's
  case 6 (:2515), the stage-2 bone follow (:2521/:2534), the stage-1 shrink (:2528), the stage-3
  kill (:2543/:2657) — no rows; the module's MAP6_S04 origin stand-in is the MAP1_S01 school
  position → the effect is effectively invisible during the cutscene; smoke_stage is dead code.
- **The MAP7_S01 Nowhere-window cutscene** (func_800D8FF8 case 6, map7_s01_2.c:962): not modeled
  as a cutscene; the glass fires at tick 253 of ANY map7_s01 room/cutscene session instead.
- **The pre-ending blood clears**: map7_s03_3.c:5546 (func_800E3B6C case 0, before LAST4) and
  :5608 (func_800E3D18 case 0, before LAST5); map4_s05.c:250 (func_800D6800 case 2) — no rows
  (minor: the wrappers' machines exist, the clears don't).
- **Event-cutscene fire sites (outside the PoC's 44-DMS corpus — the PoC cannot play these
  cutscenes at all)**: map3_s05.c:520-538/560-561/591-597 (the AltHospitalBF fireplace: lit +
  re-config + filtered kill) and map1_s05.c:136/:245-246 (the two church-fireplace flares).
  The verbatim configs already live in sh1_fire.c (kFireCfgMap3S05/Map1S05) — only the drivers
  are absent.
- **map3_s03 blood** (event/chunk class): map3_s03.c:832-833 (the blood-pack cutscene pools) and
  :1083-1090 (the chunk-load kitchen stains) — never spawn in the PoC.
- **UFO-ending cutscenes** (adjacent): the 5 UFO drivers' Particle_UfoSpawn sites are stand-ins
  (position/timing), not walk rows.
- NOT missing (refuted): LOCKER/HSPTL/NURSE blood (no decomp sites); acid/drool in cutscenes
  (combat-only families).

### (4) Honest distance-to-accuracy
- Blood + DMS-driver fire: **row-complete and runtime-proven** — the blood half of the user's bug
  is fixed at HEAD by W181 (the gate's own header cites the same user report as its pin).
- Glass: the module is bit-faithful (W151) but **unwired to the walk and mistimed by ~8 s in
  CAFE2**; the Nowhere break is a room-timer approximation. Effect present, wrong moment = reads
  as missing.
- Smoke: AMUSE1's smoke missing (wrong-room origin stand-in); the chemical-statue smoke is a
  boot-time approximation.
- Fire: correct where the corpus reaches (AQRM); the three fireplace cutscenes are a corpus-class
  gap (event cutscenes), and the plain map3_s05/map1_s05-first-visit rooms render a fire the
  engine would not show.
- The walk harness suite has one red gate (the cadence harness link) and one stale gate
  (envfx E6a/E5) at HEAD.
