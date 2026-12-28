# CS-1c PoC-side verification + verdict — LAST5 + master (W188)

## Reference
- Ground truth: CS-1b-last5-master.md (read first, line-by-line)
- PoC: /home/z/my-project/work/PoC (HEAD b76ce38a), READ-ONLY for this agent


## Session log (incremental)

### S1. Driver JSON + compiled table orientation (VERIFIED SO FAR)
- LAST5 driver (tools/driver_semantics.json + src/sh1_dms_dr_tab.h:6860) = 2 fn groups:
  fg0 = func_800E70F0 (LAST5 driver), fg1 = func_800E7380 (no-vial "Cheryl farewell").
  fn-map table sh1_dms_dr_tab.h:6418-6420 ✓ (LAST12/1=func_800E4714, LAST5/0=func_800E70F0, LAST5/1=func_800E7380).
- Row families vs decomp (map7_s03_3.c:7009-7221 re-read myself):
  - animFlags NPC1 SHOW @7024 ✓ (1 row, set=1)
  - charaStates: P51@7021 ✓, NPC1-17@7043 ✓, P51@7098 ✓, NPC4-3@7099 ✓, P162@7155 ✓
  - timerSets 0/1.0@7034 ✓, 69.0@7102 ✓, 144.0@7125 ✓
  - timerSteps: s3 2→33 r10 ✓(:7039), s5 2→41 ✓(:7051), s6 42→68 ✓(:7055), 7380: s1 69→143 r6.8 ✓(:7111), s2 same auto ✓(:7116), s6 145→201 r12 ✓(:7145), s8/9/10/12 202→301 r6.5 ✓(:7163/7168/7173/7186)
  - timerC6 NPC4 grow 0.25 cap 1.0 ✓ (:7147-7150 — the god fade-in ramp)
  - msgs 74/76/78/80 + 82/84/86/87/90 ✓ with the two audio arrays D_800ED88C/D_800ED898 (values in 'arrays')
  - dmsIndex 1 @7017/@7095 ✓; dmsLoad ENDC@7179 guarded by 449 ✓; loadBranch ✓
  - fades: 70F0 c7 Auto-out ✓, 7380 c12 Auto-out ✓, default Start(2,0) ✓
  - sfx: XA602 @7104 ✓; SD_Call(19) atExit c2 @7120 ✓
  - rumbles: steps>=6<10 pre-switch ✓ (:7087)
  - spawns2: slotDespawn NPC1 (70F0 default :7066 ✓), modelLoad EndingCybil(5) w/ anmSwapDuring @7134 ✓, slotDespawn NPC4 @7157 ✓
  - lightIntensities 0.8/0.8/0.7 ✓
  - machineSets: both defaults "++" ✓
  - No crossfades/worldEnvPairs/transparents in LAST5 proper — CORRECT (800E70F0/800E7380 have none).
- The LIGHTNING rows are NOT in the driver JSON — they live in the hand-written hook
  table k_semLnHooks (sh1_dms.c:6583-6602): LAST5 fn0 s0→state4 ✓(:7022), fn0 s4→state5+static_on ✓(:7045-7047),
  fn1 s0→state7 ✓(:7107), fn1 s5→state8+epilogue ✓(:7141). LAST12 fn1 s19→1, s22→2, s25→ground ✓ (5995/6017-6039/6060).
  The LAST12 case-22 t>230/t>285 sub-branches are the in-walk threshold block sh1_dms.c:7904-7909 ✓.
- Chain (LAST5): master func_800E3390, 2 segs (LAST5 fg0 → LAST5 fg1) — the master's boot
  (LAST12 load, timer 0, anmRestore, 4806=0) + case-8 rows (LAST5 load buf18 !vial, timer 68 no-vial,
  4806=1, despawn ALL, Incubator load+spawn NPC4) — all ✓ vs :5307-5467 re-read.
  Branch rows: case1 449 ✓, case3 vial ✓, 3C48-case0 449 ✓.
- Chain driver family mapping discovered: ENDAA=func_800E787C fg0 (carries Track35@7276 + ENDAB load@7289),
  ENDAB=func_800E787C fg1 (transparent BAR c17, WorldEnv c23); ENDBA=func_800E86BC fg0 (Track35@7683 + ENDBB load@7690),
  ENDBB=func_800E86BC fg1. The container-swap = fn-group boundary, same pattern as LAST12→LAST5. NOT a divergence.

### OPEN QUESTIONS (checking next)
- Where is the func_800E9C28 Track5 / func_800E9AC8 FMV dispatch model? (master events [0]/[6]/[9])
- BIN/NU/BABY world objects + D_800F482C bin rotation — modeled?
- D_800F4820 god-fx gate feeds (func_800E9874 every-frame tick + D_800F4830) — the PoC has
  sh1_lightning_set_dt per walk tick; check the 4820/4830 gated interference bank.
- Lightning module constants + 16x6 builder + epilogue walker coverage.

### S2. Lightning module (src/sh1_lightning.c) — VERIFIED
- RNG func_800E28F4 (decomp :5061-5070) vs ln_strike_rng (:224-232): constants EXACT
  (0x7169AC35, 0xA547B39E, 0x892D719C, 0xC65A4B97; signed >>3 on the first product, unsigned >>3 on
  the second, & SHRT_MAX; seeds 0/500000 per the BIN .data image) — CONFIRMED CORRECT.
- 16x6 bolt builder func_800E2968 (decomp :5072-5139) vs ln_build_mesh (:962-990): row lerp
  Q12(i)/(rowCount-1), envelope vwOresenHokan(D_800ED744[9], 0..Q12(1)), color clamp to arg11,
  x/y lerp from sp0→sp1, z-lerp arg5→arg6, angle2 = angle0 + ((Q12(j)/(colCount-1))*(angle1-angle0))>>12,
  x=lerp+MULT(temp_s3,cos), y=lerp+MULT(temp_s3,sin) — VERBATIM. D_800ED744 = {5324,3686,3072,2129,
  1515,860,532,204,0} byte-exact vs BIN (test).
- Mesh emit func_800E2C28 (5*15 POLY_G4 semi-trans) → ln_draw_mesh 5x15 quads ✓.
- Beam chase family E1FE0/20A4/22AC/2444/24A0 → ln_load_row/ln_beam_update/ln_endpoint_chase/
  ln_damp_approach/ln_beam_draw — verbatim ports incl. the |Δ/15|+1 approach and the Q12(0.586)/
  Q12(1.9532)/Q12(2.0)/Q12(10.0) constants ✓.
- State machine func_800E1854 → ln_state_machine (:1467-1688): all states 0..15 incl. the case-13
  14↔15 loop WITH the engine's missed-break fallthrough (:4769) explicitly modeled (:1586-1588) ✓;
  states 7/8 refresh D_800F4B30 from the god bone every frame ✓; state 4's ground-arm DD7D0 + the
  11→17 s ramp var_v0 = MIN(t-11,6)/6, strike_conv(Q12(1.8), v0*0.3+245) ✓; state 5's 3-bolt god
  barrage (odd→(4.0,0.4,1); (3.5,1.0,0); (3.5,0.5,0)) ✓; state 10's DD8CC + 2x(3.5,0.5,1) +
  (3.0,1.0,0)+(3.0,0.5,0) ✓; beam x2 update/draw + timer/timer_10 advance ✓.
- Static family DAD54/DAD90/DB288/DADE0/DB154 → ln_static_clear/alloc/arm/draw_slot/walk ✓
  (17 slots on bones 1..17, grey 0x60, scale Rand16()/16+Q12(0.5), the (64,0,-64) anchor).
- Epilogue dolly family D5D48/D5E78/D905C/DA774/DA550/D9114/D8D90/D8954/D9DF8/D9C20 → ported
  (ln_interference_arm/tick, ln_world_alloc, ln_dolly_row with the area*timer count + fractional
  RNG gate + >50 Rng_SetSeed(0) + the field_28==99 terminator, ln_dolly_walk with the flags_38&2
  once-per-step gate D_800ED8AC). The E7380 tail (:7196-7220) = ln_dolly_walk ✓.
- func_800E9874's frame tick → sh1_lightning_tick (state machine + the 4828 ground gate + DB154
  walk + the 4820 epilogue block) called per walk tick via sh1_lightning_set_dt (sh1_dms.c:7828) ✓.
- TESTS: lightning_table_check.py = ALL TABLES BYTE-EXACT vs MAP7_S03.BIN (ran, PASS);
  lightning_family_test.c built+ran: T1-T7 ALL PASS (beam mesh paints, god barrage 109 strikes,
  ramp 23→118, static 187 sprites, epilogue dolly 127, reset clears). The W134 "LANDED with
  gates" claim VERIFIED.

### S3. The *_LAST swaps (func_800E94C0/94F4) — part 1 (hook surface)
- The LAST5 driver's spawns2 modelLoad row (func_800E7380 case 5, :7134 func_800E9260(Chara_
  EndingCybil,5)) carries anmSwapDuring base/last = the 4 swaps (SBL2→SBL_LAST, BAR→BAR_LAST,
  KAU2→KAU_LAST, MAR→MAR_LAST) with the restore list — matches func_800E94C0/94F4 (:8102/:8122).
- The chain's anmRestore row (master case 0 :5317 func_800E94F4) fires at the chain boot
  (kind 7 → sh1_anm_chara_anim_file_restore). Still to verify: sh1_anm.c's swap implementation +
  the alias test.

### S4. Master chain model — VERIFIED + scope notes
- map_events.c re-read (13 events): the PoC chain.event rows for the 5 EventCallback machines
  (800E3390: complete 577/param 2; 800E3B6C: req 578/complete 579/param 3; 800E3C48: req 580/
  param 4; 800E3D18: req 582/param 5; 800E3E84: req 584/complete 590/param 6) — ALL MATCH.
- The branch rows (449@case1, vial@case3, 449@3C48-case0) match :5325/:5341/:5570.
- func_800E9AC8 (event [0] 587, :8313) + func_800E9C28 (event [6] 589, :8355: Track5@case1 +
  NextFear savegame writes) are map-event machines NOT modeled as runtime surfaces. The PoC
  records the Track5 row as a data-only census note in ENDC's cutscene JSON (gen_cutscene_
  audio.py:412-428: "a MAP EVENT driver ... no driver entry, not walkable, data-only") — the
  census is structurally CORRECT vs map_events.c:56-63; the runtime (FMV dispatch, credits, the
  NextFear BGM/savegame handoff) is MISSING (honest scope gap, see verdict).
- The k_semCCross Track5 row {1,2,0} belongs to UFO5 (its own fn1-case-2 Bgm call), NOT 9C28.

### S5. The *_LAST swaps — VERIFIED (all four + the restore)
- Decomp func_800E94C0 @8102-8119: EndingCybil→SBL_LAST, BloodyIncubator→BAR_LAST, EndingKaufmann→KAU_LAST,
  Incubator→MAR_LAST; func_800E94F4 @8122-8140 restores SBL2/BAR/KAU2/MAR (chara_file_infos.c:35/:45/:47
  statics = SBL2/BAR/KAU2/MAR — re-read myself).
- The PoC: sh1_anm_chara_anim_file_swap (sh1_anm.c:1596) + _restore (:1650) + the compiled spawns2
  swapStem rows fire at EXACTLY the decomp's animDataIdx-4/5 func_800E9260 sites (the only sites where
  94C0/94F4 run inside 9260):
    BAR_LAST: ENDAA c1 (:7290) + LAST4 c0 (:6622)  [dr_tab rows {1,0,0,-2,BAR_LAST} + {0,0,0,-2,BAR_LAST}]
    SBL_LAST: LAST4 c27 (:6803, the 449 branch) + LAST5 fn1 c5 (:7134) + ENDC-rebind  [{27,...},{5,1,...}]
    KAU_LAST: LAST4 c27-else (:6807) + c34 (:6862)  [{27,...},{34,...}]
  MAR_LAST: NO runtime row — CORRECT: the decomp never calls func_800E9260(Chara_Incubator, 4|5)
  (all Incubator loads are idx 1/3 — :5447/:5913/:6242), so the 94C0 Incubator row never fires.
- The swap's "slot-persistence law" (the row-cell stays swapped; the engine's 94F4 restores the TABLE
  but the loaded slot keeps the LAST bytes) is documented in sh1_anm.h + the sem_spawn2_fire comment
  (sh1_dms.c:4646-4657). The anmRestore chain row (kind 7) fires 94F4 at the chain boot (:5317).
- RUNTIME: verbose boot with the poc-802 SIBYL.glb staged shows the full law:
  "EndingCybil: animFileIdx SBL2.ANM -> SBL_LAST.ANM (func_800E94C0, map7_s03_3.c:8106-8117 — 279 kf)".
- anm_alias_last_swap_test.py: with FOGPOC_VERBOSE + the corpus overrides (NURSE1E2E staged from
  poc-802/glbs_chara + SH1_ANIM_FULL=sh1_assets/ANIM + ROOM_GLB=my ER03FD build): 13/16 PASS incl. the
  swap redirect + the restore + the loud refusal. The 3 FAILs are STALE-TEST count skews (the test
  hardcodes "63 statuses" for EndingCybil + "45" for EndingDahlia; the current generated tables carry
  64/46) — NOT code bugs; and the test's expected "SBL.ANM ->" print is the pre-correction form (the
  decomp's EndingCybil static is SBL2 per chara_file_infos.c:35; the current print is the corrected form).

### S6. ENDC driver (func_800E8D20 @7882-8030) — VERIFIED + 2 gaps
- All rows verified vs the decomp: animFlags PLAYER clear@7901/set@7942, charaStates 26/25/173/172/28,
  timerSet 0@7903 + 123@7941 + the 1s wait@7943, timerSteps 0→23/24→39/40→122/124→162(no-clamp)/
  124→400/124→258/124→400, msg 98 w/ D_800ED9B4 audio array, dmsIndex 0@7893, slotSpawn EndingCybil
  NPC0 @7896, slotDespawn NPC0 @7985, the default's 3×SfxStop + fade(2,0) + machineSet ++,
  the case-12 fade guarded t>375 (the fade row carries the timerGuard).
- GAP 1 (MISSING): the case-0 hero AnimUnlock (:7902 CharaAnimCmd_AnimUnlock) — no AnimUnlock model
  exists anywhere in the PoC.
- GAP 2 (MISSING): the ENDC tail (:7989-8030): D_800F4820!=0 → the D_800F4824 substate (RNG&0x70 →
  func_800D7D74(0)) + the D_800ED9BC[step] dolly walkers (the D_800CC63C[27] row family) — NOT modeled;
  only the 800E7380's D_800ED8B0 tail is (the W148 feed).

### S7. ENDBA/ENDBB/ENDAA/ENDAB (the 449/vial master branches) — verified rows + 1 missing family
- The interleaved-split model is documented verbatim (sh1_dms.c:3831-3841: ENDAA 1-16/ENDAB 17-19/
  ENDAA 20-22/ENDAB 23-30/ENDAA 31-35 per the :7283/:7396/:7438/:7483/:7538 D_800F4806 writes;
  ENDBA 1-3/ENDBB 4-7/ENDBA 8-11 per :7692/:7721/:7760) — matches the decomp's D_800F4806 toggling.
- ENDBA (func_800E86BC fg0): the crossfade Track35@7683 + the ENDBB load@7690 + the timerSet 161@7762 +
  the timerSteps 161→291@7792 + the transparent BAR@7706 + the NPC5 despawn@7761 + the fade rows ✓.
- MISSING: the D_800F483C ramp (case 9 :7793-7797 += dt*10 clamp 100) + the whole WorldEnv
  TransitionStart model (:7787-7788 TransitionStart(17,17,S32,&D_800F483C,0,Q12(100)); the same class
  at ENDAA c20/c31) — "D_800F483C" appears NOWHERE in the PoC src; only the PresetsSet pair swaps are
  modeled (worldEnvPairs). The engine's eased 17→9 preset blend (driven by the 483C scalar) renders as
  an instant pair snap in the PoC.
- The ENDAB transparent(BAR,true)@7413 + WorldEnv c23 ✓; the ENDAA modelLoad BAR_LAST@7290 ✓.

### S8. RUNTIME VERIFICATION (the room GLB built to /tmp — the repo corpus is absent)
- ER03FD.glb emitted via tools/ipd2gltf.py from the sh1_assets rip (the corpus_recipe.md command) to
  /tmp/csw188_rooms (NOT into the repo — repo stays read-only).
- The LAST5 chain walk (`--glb ER03FD.glb --cutscene LAST5 --shot t=1000` + FOGPOC_STEPTRACE/
  CUTTRACE/VERBOSE) ran the FULL chain to sem_end:
  - the master boot rows (LAST12→buf20, timer 0, 4806=0, 4805 writes) + the compiled-tables arming;
  - fg0 step grid 0→8 with the exact engine choreography (msg74 hold, 2→33 ramp, 2→41, 42→68, fade);
  - ALL FOUR lightning hooks fired verbatim: fg0 s0→state4, fg0 s4→state5+static_on, fn1 s0→state7,
    fn1 s5→state8+epilogue;
  - the W148 tail feed: D_800ED8B0[5..13] walked per tick at fn1 steps>=5;
  - the timer_C6 god fade ramp: npc4 0.008 → 1.000 at 0.250/s;
  - the SBL_LAST modelLoad at fn1 s5 (the swap refused only because no chara GLB is staged in the
    repo — the standalone verbose boot proves the swap works with a staged host);
  - the ENDC load correctly SKIPPED under the headless flags-FALSE default (the guard class-1 reject);
  - the END: timer NO_VALUE + 4805=0 + the border retract + SD_Call(19) + the light restore.
- bgm_crossfade_test.py with ROOMS=/tmp/csw188_rooms: ALL PASS (the census + BOTH E2Es —
  the NURSE1 Track4 fire + the LAST5 fn1 rumble window 6..9 fire).
- NOTE (the dump path): the --shot mode renders ONE frame per shot AFTER the fast-forward — the
  lightning family's per-tick sim (func_800E9874's every-frame tick) runs only inside render_frame,
  so mid-walk PNG shots don't accumulate the bolt/static state (the live/benchmark paths tick per
  frame). The unit test covers the module's paints; the walk-side hooks/feeds are runtime-verified.
- The god/birth world objects are absent from the room GLB the ipd2gltf emits? — the BIN/NU/BABY
  WorldObject names are not in the PoC (see S9).

### S9. The god/birth world objects — quantified
- Engine law (Map_WorldObjectsInit :8142-8194 + Update :8196-8231, re-read myself): BIN (BIN_HIDE,
  (140,0,-100), rotX anim), NU (NU_HIDE, (139.7,0,-99.1), rotY -90°), BABY (BABY_HID, (140,0,-100));
  UpdateBin → rot.vx = D_800F482C, -= Q12_DIV(dt, Q12(3.6)); UpdateNu/UpdateBaby → WorldObjects_Add;
  the master's case-0 sets UpdateNu=TRUE (the NU draws through the whole LAST12+LAST5 birth);
  the REAL/URA/UNDER scroll objects (func_800E98EC, D_800F4818/4819-gated, D_800F48A4 += dt*2.67 wrap 20).
- PoC: the binSpin law IS ported VERBATIM (sh1_tvnoise.c case 19: the -167.6° (-1906 raw) init at
  cutscene step 21, the (dtRaw<<12)/14745 decrement, the v48 pose-then-decrement order fix) and the
  scrollBelt law too (case 20: D_800F48A4 += dt*2.67 wrap 20) — BUT both run ONLY in the ambient-anim
  DEMO mode (g_animsDemo), never driven by the cutscene chain's g_Cutscene_UpdateBin/UpdateNu/
  UpdateBaby or the 4818/4819 gates. The WorldObject model names (BIN_HIDE/NU_HIDE/BABY_HID/REAL_HID/
  URA_HIDE/UNDER_HI) appear NOWHERE in the PoC src.
- For the no-vial LAST5 path itself: UpdateBin/UpdateBaby are never true in the engine (correct for
  the PoC to omit their fires), but UpdateNu IS true from the master's case-0 boot (:5286) until the
  master's case 8 (:5457) — the NU object should draw through the whole birth walk; the PoC never
  draws it. The vial path's BIN spin (LAST3 c21's UpdateBin + D_800F482C=-167.6 @6270) + BABY
  (LAST4 c17's UpdateBaby) + the ENDAB/ENDBB scroll (the 4819/4818 gates) are likewise unmodeled as
  cutscene-driven objects.
