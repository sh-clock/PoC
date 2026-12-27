# CS-5 (W188) — BGM crossfade law audit (REPORT ONLY; repos untouched)

Scope: per-tick BGM law (`bgm_update.c`), driver-side BGM calls (`src/maps/**`), restore law,
audio bed, and the PoC chain (`driver_semantics.json` → `sh1_dms_dr_tab.h` → `sh1_dms.c` walk →
`sh1_bgm.c` / `sh1_audio.c` / `sh1_main.c`). Bug under test: "Missing or overlapping background
music" in cutscenes. Prior reports: W178 CS-B_bgm.md (one wave old — every cite below re-verified
at PoC HEAD b76ce38a / decomp HEAD current).

## 1. Engine law re-verified (decomp, current HEAD)

- `src/bodyprog/events/bgm_update.c` read FULLY (413 lines):
  - `Bgm_Update(updateSong)` :40-52 — per-map `bgmEvent(updateSong)` runs unconditionally from
    `GameState_InGame_Update` (game_sys_states.c:143), INCLUDING during cutscenes
    (SysState_EventCallback_Update :805-814 just calls the map event fn; no BGM stop/restore).
    If `!updateSong && !g_Bgm_LayersUpdated` → `Bgm_LayersUpdate(BgmFlag_Layer1, Q12(240.0f), NULL)` :47-50.
  - `Bgm_LayersUpdate` :119-352 — layer ON rate = `FP_MULTIPLY(dt, fadeSpeed, Q12_SHIFT-1)` (the ×2
    shipped hack, :211), OFF rate = `Q12_MULT(dt, fadeSpeed)` :217; layer 8 (the first-track ducking
    layer): `dt*0.25` :192, target 1.0 ApplyMute / 0.75 RadioActive / 0.5 Duck / 0 :193-204; channel-0
    scale `1 - layerVols[8]` :243/:257. RequestMute → `flagsCpy = Layer1|MuteAll` + ApplyMute :168-172.
    MuteAll + no channel activity → `SD_Call(18)` :322-328.
  - `Bgm_SongChange(bgmIdx)` :361-367 — writes `g_MapOverlayHdr.bgmCmd` ONLY (sticky), unless
    idx == BgmCmd_UpdateLayers(0).
- `bgm_utils.c` (130 lines) read fully — `Bgm_NewSongPlay` :14-22 (Sd_ActiveBgmCheck gate → immediate
  Sd_BgmSet); `Bgm_CrossfadeToTrack` :24-65 (sub-machine on sysStateSteps[1]: 0 already-active → 3;
  1 RequestMute+SD_Call(23); 2 hold RequestMute until `Sd_MidiChannelTaskGet()==0` then Sd_BgmSet;
  3 `SysWork_StateStepIncrement(0)` — the MAIN cutscene step does NOT advance until the crossfade
  completes = fade-to-zero (~0.67 s at 1.5/s from full master) + load ticks); `Bgm_SongStop` :72-97;
  `Bgm_SongFadeOut` :99-130 (SD 22 fast / SD 23 slow).
- `song_control.c` (199 lines) read fully:
  - `Sd_BgmControl` :46-89 — the ONLY caller in the whole decomp is `game_boot.c:168` (the room
    LOAD/boot transition; grep over src: exactly 1 hit). Step 1: `Sd_ActiveBgmCheck(bgmCmd)` false →
    `SD_Call(18)` + layer-mute → step 2 wait `Sd_MidiChannelTaskGet()==0` → `Sd_BgmSet(bgmCmd)`.
  - `Sd_ActiveBgmCheck` :91-104 — false for UpdateLayers(0), UpdateTrack(1), or bgmIdx == current.
  - `Sd_BgmSet` :106-120 — bgmIdx write + `SD_Call(g_BgmTaskLoad[bgmIdx])` (KDT+VAB load task
    32..71 for tracks 2..41, :14-20).
  - `Sd_BgmUpdate` :137-143 — runs `Bgm_Update(true)` only when bgmCmd == BgmCmd_UpdateTrack.
  - `Sd_AmbienceControl` :145-199 — ambience re-decided at loads (game_boot.c:182) + 5 driver-side
    gate reads (map3_s06_2.c:215/:354, map2_s02.c:143/:303, map1_s06.c:119).
- `sd_call.c` SD_Call law :105-149 + SD_BranchCTRL :194-249 read:
  - cat (task>>8)&0xFF: 3/4 → `Sd_SetupBgmMidiChannels(task)` (range 300-1279 — **task 768-1279 is the
    BGM channel-set family**; task 791 = channel-set 23) :115-119; 5/6 → Sd_SfxPlay :121-125;
    7/8 → SfxStopStep :127-131; 11/12 → Sd_LastSfxStop :133-137; ≥16 → XA play :139-147.
  - SD_BranchCTRL: 16/17 all-sfx stops; **18 `Sd_BgmStopTaskAdd`**; 19 XA stop (20/21 fall through
    into 19 after all-sfx+BGM stops); **22 `bgmFadeSpeed=1`; 23 `bgmFadeSpeed=2`** :206-240.
  - Task 8 body `Sd_BgmStop` :739-755: volumeBgmToSet -= Q7(1/32)=4 per task update; full scale 40
    (:726-727) → 4/40×30 Hz = **3.0/s**; `Sd_BgmStopStep` :757-764 (vol 0 + SdSeqStop(0) + speed 0).
  - The bgmFadeSpeed consumer :1739-1762: −speed per update → speed 2 = **1.5/s**, speed 1 = **0.75/s**;
    the W149 smoothing :1763-1782 (1 unit/update toward target, VOL_EPSILON snap).
- The 16 `Bgm_*` driver sites in `src/maps/**` re-grepped at current HEAD — IDENTICAL set to W178
  CS-B A1 (map0_s01_events.c:185/:607, map5_s03_2.c:399, map6_s02_2.c:620/:1797, map6_s04_2.c:2779,
  map7_s01_2.c:257/:261, map7_s02_2.c:393/:397, map7_s03_3.c:5365/:6148/:6262/:7276/:7683/:8368)
  + the per-room deciders `src/maps/common/bgm/bgm_*.c` (bgm_ER.c:20-38, bgm_HP.c:15, bgm_HU.c:15,
  bgm_APU.c:15, bgm_ER2.c:43-48, bgm_THR.c:107). SD_Call(16..23) map sites re-grepped: BGM-affecting
  = SD_Call(22) map0_s00_2.c:1179 (the OPEN aftermath) + SD_Call(23) map0_s01_events.c:459 (CAFE END);
  SD_Call(19) rows = the XA-stop family.
- The finale master `func_800E3390` (map7_s03_3.c:5256-5531) read: skip gate :5260-5266 (0<state<4 → 5 +
  SD_Call(19)); case 5 :5351-5362 vial `++`→6 falls through into case 6 **:5364-5371
  `Bgm_CrossfadeToTrack(BgmCmd_Track40)`**; no case 4 label (verified :5385-5493 — case 3's vial leg
  func_800E514C default :6570-6581 bumps D_800F4805 3→4 → master default :5493-5522 ends the chain);
  case 8 :5480 sets `D_800F4805 = NO_VALUE` (the post-ending exit).

## 2. PoC chain verified (HEAD b76ce38a)

- `tools/driver_semantics.json`: crossfades **12 rows** (AMUSE2 36@1, CAFE 9@1, CAFE2 30@1, ENDAA
  35@0, ENDBA 35@0, GARAGE1 34@10, LAST3 29@1 + the chain 40@-1 law 2, NURSE1 4@1 ×2 overlays,
  UFO5 41@0 fg1 + 5@1 fg2), newSongs **1** (LAST3 40@21), songChanges **2** (NURSE1 4@0 ×2).
  Every row re-verified against its decomp cite — track ids, steps, fnGroups ALL match.
- `src/sh1_dms_dr_tab.h`: `k_semCCross[12]` (:5358-5371 — the NURSE1 twin deduped to ONE row, 12 =
  11 unique crossfades + the newSong), `k_semCSongChange[1]` (:5373-5375). Per-driver assignment
  parsed: AMUSE2 cross[0], CAFE[1], CAFE2[2], ENDAA[3], ENDBA[4], GARAGE1[5], LAST3[6..8] (incl. the
  law-2 walk-END chain row), NURSE1 cross[9]+song[0], UFO5 cross[10..11]. No missing/wrong rows.
- `glb_dms_embed.py:847-871` mirrors crossfades (with law) + newSongs (law 1) + songChanges into the
  DMS embed ✓ (W178 gaps G1/G2/G4/G6 are FIXED since CS-B).
- The walk (`sh1_dms.c`): the crossfade fire `sem_enter_step` :6984-7000 → `sh1_audio_bgm_track_switch
  (track, law)`; the sticky fire :7012-7022 → `sh1_audio_cutscene_song_change`; the walk-END chain
  rows `sem_default_crossfade_rows` :7220-7234 (fired from `sem_end` :7255); the default-clause sfx
  rows `sem_default_sfx_rows` :7184-7198 (CAFE's SD 23 END fade rides here ✓); the READ-PAST
  audioCmds law + HALLWAY's 791/1861 comment :5592-5620 (791 = the [768,1279] channel-set family —
  BGM-adjacent ✓; 1861 = a SfxStopStep task, NOT BGM).
- The pacing gate (e) :8764-8780: `semCrossAcc >= 4.0/30.0` — **a nominal 4-tick hold**; the ENGINE
  holds the main step until the fade completes (~20 ticks at 1.5/s from a full master + the load)
  (bgm_utils.c:24-64). Divergence: the PoC advances the step ~0.5 s early — the next step's rows
  (msgs/XA) can fire while the old song is still fading (documented "small timing divergence").
- `sh1_audio.c`: `sh1_audio_bgm_track_switch` :3876-3900 (already-active branch = Sd_ActiveBgmCheck
  ✓; the slot splice; law 1 new-song / law 0 crossfade); `sh1_audio_sd_call` :3830-3857 (the verbatim
  SD_Call category map incl. case 3/4 → `sh1_bgm_setup_midi_channels` ✓); `sh1_audio_cutscene_arm`
  :4897-5141 — `g_csOwnsBgm` (the W178 UpdateTrack keep-song fix: a data-only bgm block → the room
  song is NOT stopped, NOT re-parsed ✓ = engine law B3); the eager crossfade payload staging
  :5064-5077 (two pending slots, dedupe by target); `sh1_audio_cutscene_disarm` :5144-5166 (stop only
  if owned && !sticky ✓); the sticky latch :5193-5229.
- `sh1_bgm.c` read FULLY (1982 lines): `sh1_bgm_crossfade_begin` :1399-1434 (1.5/s stop ramp from
  the CURRENT master, duck included = sd_call.c:1750 ✓; `g_bgmSdFadeSpeed=2` ✓); the tick's
  completion :759-789 (fade→0 THEN `bgm_pending_swap` + `sh1_bgm_start` — the Sd_BgmSet moment; the
  engine's inaudible ~0.3 s load-tail overlap collapsed, documented); `sh1_bgm_new_song_now`
  :1436-1447 (immediate swap = Bgm_NewSongPlay ✓); `sh1_bgm_stop`/`sh1_bgm_stop_task_add`
  (3.0/s = task 8 ✓), `sh1_bgm_fade_to_silence` (SD 23, 1.5/s ✓ :990-1012),
  `sh1_bgm_fade_to_silence_speed1` (SD 22, 0.75/s ✓ :1056-1078); the pending queue (2 slots, dedupe,
  splice, FIFO shift) :1132-1395; the layer fade (ON ×2 / OFF ×1 rates, layer-8 ducking — matches
  bgm_update.c :797-856); the W149 master smoothing :807-840 (1 unit per 30 Hz update, snap 2/40 ✓);
  `sh1_bgm_setup_midi_channels` :1097-1111 (the [768,1279] family → SdSeqPlay + 40/40 reset twin ✓).
- `sh1_main.c:291-505` read: `cutscene_audio_room_restore_now` :291-349 (sticky → keep-BGM re-parse;
  !owned → keep-song re-parse; owned && !sticky → full re-parse + **`sh1_bgm_start()`**); the guarded
  wrapper :351-392; the END `sh1_cutscene_audio_end` :424-448 (verdicts read BEFORE the disarm; the
  XA play-out deferral); the poll `sh1_cutscene_audio_restore_poll` :455-467; the rearm :475-505
  (failure delivers the owed restore); the arm-refusal :931; the Z-key disarm :1063; the dump-path
  ended edge :649-655.
- Gates run on this box: `bgm_crossfade_test.py` **ALL PASS** (census + NURSE1 E2E + LAST5 E2E;
  ROOMS=../fixtures). `bgm_updatetrack_keepsong_test.py` and `bgm_songchange_test.py` **SKIP**
  (THR0006.glb absent — the room GLB corpus is still downloading; only 13 fixture rooms +
  ERFBFC exist under work/fixtures + work/nurse1e2e; assets/sh1 has ANIM/BG/CHARA/TIM, NO XA yet).

## 3. CONFIRMED FINDINGS

### F1 (CONFIRMED — the largest end-state divergence): the owned-class END restores the ROOM's static track; the engine keeps the CUTSCENE's final track playing.

- Decomp law: `Sd_BgmControl` (the only mechanism that stops+restarts the map's BGM) has exactly
  ONE caller in the entire decomp: `game_boot.c:168` — the room LOAD transition (grep: 1 hit). A
  cutscene END (`SysState_EventCallback_Update` → the driver default → `SysWork_StateSetNext
  (SysState_Gameplay)`, game_sys_states.c:805-814) runs NO BGM command: whatever track the
  cutscene's crossfade left (`g_GameWork.bgmIdx`) KEEPS PLAYING into gameplay until the next room
  load. Examples: GARAGE1's `Bgm_CrossfadeToTrack(Track34)` (map5_s03_2.c:399) leaves Track34
  sounding past the end (its default :584 is SD_Call(19) only); AMUSE2's Track36 (map6_s04_2.c:2779)
  keeps playing (default :3163 SD_Call(19) only); UFO5's aftermath Track5 (map6_s02_2.c:1797)
  keeps playing into the NextFear menu; ENDAA/ENDBA's Track35 keeps playing (their defaults
  :7276+/:7683+ have no Bgm stop); CAFE2's Track30 keeps playing.
- PoC: `cutscene_audio_room_restore_now` (sh1_main.c:331-340): owned && !sticky → `sh1_bgm_stop()`
  (in the disarm :5159-5160) + `sh1_audio_parse(room)` + **`sh1_bgm_start()`** — the booted room's
  static track restarts from t=0 at every owned cutscene's end.
- Trace (GARAGE1): engine — Track7 (map5_s03 header) plays through cases 0-9; case 10 crossfades to
  Track34; end keeps Track34. PoC — arm stops Track7, starts Track34 (t=0, the documented front-load);
  end STOPS Track34 and RESTARTS Track7 (t=0). Audible: the wrong track (or a t=0 reset of the same
  track for ENDAA/ENDBA/OPEN) at the cutscene end. CAFE2/UFO5: worse — the engine KEEPS Track30/Track5
  where the PoC cuts to the room's program (map0_s01 data-only → SILENCE after CAFE2's end).
- Correct fix: the owned-class END must keep the cutscene's final track sounding (no stop, no re-parse
  of the BGM — restore only the bed/VAB identity), matching the engine's "nothing happens at
  SysState_Gameplay"; the room's static track returns only at a room-load surface (the browser's
  room boot). CAFE already matches by coincidence (its own SD 23 fade row + the data-only room
  program → silence = the engine's silence).

### F2 (CONFIRMED — G3 still open): the post-credits Track5 crossfade has no row.

- Decomp: `func_800E9C28` case 1 `Bgm_CrossfadeToTrack(BgmCmd_Track5)` (map7_s03_3.c:8368) — the
  post-credits NextFear event (MAP_EVENTS[6], map_events.c:56-63).
- PoC: `"BgmCmd_Track5"` appears exactly once in driver_semantics.json (UFO5's fnGroup-2 row);
  `func_800E9C28` = 0 hits. The ENDC program (cutscene_audio_table.json) carries only a census NOTE.
- Impact: the endings chain's end (the ENDC walk END) leaves Track35 restored (F1's restart) where
  the engine fades to Track5 (the NextFear menu music) — with F1 fixed, the chain would end on
  Track35 sounding instead of Track5. A `chain`-class row (the walk-END fire, the same law-2 class
  as LAST3's) attributed to ENDC is the fix.

### F3 (CONFIRMED — G5 still open): the OPEN aftermath's SD_Call(22) BGM fade has no row.

- Decomp: `func_800DBE00` (map0_s00_2.c:1173-1184): Sd_SfxStop(1359/1361/1360) + **SD_Call(22)**
  (the 0.75/s BGM fade-to-silence) — map event [32] (map_events.c:303-311, requiredFlag
  EventFlag_25, Tick trigger — fires the tick after the alley-nightmare cutscene sets flag 25),
  followed by event [33] loading MAP0_S01 (:312-319).
- PoC: `func_800DBE00` = 0 hits in driver_semantics.json; no `sfxId: 22` row anywhere (raw count 0).
  The PoC's OPEN end = the room-restore restart of Track3 (t=0, full volume) instead of the engine's
  fade to silence + map transition. The fade twin EXISTS (`sh1_bgm_fade_to_silence_speed1`,
  sh1_bgm.c:1056-1078 — verbatim law) but nothing fires it.
- Fix: attribute the aftermath's SD_Call(22) as an OPEN END-class row (the CAFE step -1 precedent),
  or fire the 0.75/s fade at the OPEN walk END before the room restore.

### F4 (CONFIRMED — the ambience bed drops out for bed=0 cutscenes).

- Engine: the ambience (`ambienceIdx` → the per-map ambient VAB loop) is re-decided ONLY at loads
  (game_boot.c:182) and by Sd_AmbienceControl's 5 driver gates; it keeps looping through every
  cutscene (nothing stops it). The ripper's own notes admit it ("Ambience idx 38 continues" — HALLWAY).
- PoC: `sh1_audio_cutscene_arm` :4974 stops the ROOM bed UNCONDITIONALLY
  (`sh1_audio_bed_stop()`), then arms the cutscene's own bed rows — programs with `bed=0`
  (HALLWAY, HIDDEN1, KITCHEN1, LOOKAR, PARK, LAST12, LAST5, ENDBB, DWSTWY, SIP, POOL1, DRIVR×2,
  NURSE1×2 …) arm NOTHING → the ambient bed is silent for the whole cutscene; the room bed returns
  only at the END restore. The W178 fix gated only the SONG stop (`if (g_csOwnsBgm) sh1_bgm_stop()`),
  not the bed stop.
- Fix: for programs whose bed is empty, keep the room bed sounding (the same keep-law as the
  UpdateTrack song), or emit the continuing ambience as a bed row (W178 CS-B P6, still open).

### F5 (CONFIRMED — PR #895's ground verified): the dump path lacks the deferred-restore poll.

- `sh1_cutscene_audio_restore_poll` has exactly ONE caller: `sh1_playback_selfview.c:686` (the live
  ended block). The dump path's ended edge (sh1_main.c:649-655) fires `sh1_cutscene_audio_end()`
  once and NEVER polls `s_csRestorePending` — a dump that ends mid-XA-line leaves the room program
  down (the deferred restore never completes). This is PR #895's ground (open PR — not re-reported
  as new; verified present at HEAD). The sticky-restore gate it cites (`bgm_songchange_test.py`)
  cannot run on this box (THR0006 absent) — noted honestly.

## 4. REFUTED / verified-correct surfaces (no action)

- The 12 crossfade + 1 newSong + 2 songChange rows: every row verified vs its decomp cite —
  COMPLETE and exact (no missing rows; W178 G1/G2/G4/G6 all closed; the census gate passes).
- The fade-rate laws (3.0/1.5/0.75/s), the W149 smoothing, the layer ON×2/OFF×1 rates, the
  layer-8 ducking, the Q12(0.0312) cap, the 40-scale master — all verbatim-correct vs
  sd_call.c:739-764/:1739-1782 and bgm_update.c:119-352.
- The crossfade sequencing (fade-to-zero THEN start; the already-active no-op; the immediate
  new-song; the pending-queue dedupe/splice) — matches bgm_utils.c; the ~0.3 s load-tail overlap
  is collapsed (documented; inaudible in the engine too).
- The sticky song-change (NURSE1) — the latch + the already-active keep matches
  bgm_update.c:361-367 + song_control.c:46-103. The NURSE1 E2E passes.
- The UpdateTrack keep-song (8 programs) — the W178 fix is correct vs game_sys_states.c:143.
- The walk-END chain-master Track40 row (law 2) — the engine's plain walk never reaches case 6
  (verified: no case-4 label; LAST3's default :6570-6572 bumps to 4 → master default ends); the
  skip path (state 5 vial leg → fall-through :5356-5365) fires it where Track40 is usually already
  active — the PoC's END fire + the already-active no-op is a faithful collapse.
- The arm-refusal / Z-key disarm / scrub-back re-arm surfaces all deliver the room restore
  (the W108 overlap bug stays fixed).
- Per-room ambience: ERFBFC (map7_s01) room src = ambienceIdx 37 / task 201 / MAP701.VAB — matches
  map7_s01 header.c:81 (ambienceIdx 37) ✓. Room bgm = UpdateTrack data-only — matches
  map7_s01 header.c:80 ✓. map static headers dumped for all 46 maps (see §1) — the ripper's room
  resolutions for the checked rooms (map7_s01, map0_s01 data-only; ER03FD room = Y.KDT) match.
- SD_Call(19) XA-stop rows: 18 fire sites + the sem_end :5517 hardcoded law — the XA exclusivity
  family (PR #925's XA window is adjacent; not re-reported).

(§5 verdict appended at the end)

## 5. Known-but-unfixed / lower-severity (verified, no false positives)

- N1 (SUSPECTED, minor — the crossfade pacing gate): the walk holds the crossfade step 4/30 s
  (sh1_dms.c:8772-8779) where the engine holds it until the fade+load completes
  (~0.7-0.85 s: bgm_utils.c:24-64 — case 2 waits `Sd_MidiChannelTaskGet()==0` after the 1.5/s
  ramp from a full master, +the KDT/VAB load). The next step's rows (msgs/XA) fire ~0.5 s early,
  over the old song's fade-out tail. The engine also gates the crossfade on XA/file-queue idle
  (bgm_utils.c:26-29) — the PoC fires the row regardless; if a dialogue line is streaming at the
  crossfade step, the engine defers the fade until the line ends, the PoC starts it under the line.
- N2 (documented design divergence — the FRONT-LOAD family): the arm starts the cutscene's target
  track at t=0 (sh1_audio.c:5047-5050), where the engine keeps the MAP track until the crossfade
  step. Worst case GARAGE1: the map5_s03 Track7 plays under cases 0-9 (the Kaufmann vial dialogue,
  ~10 steps) in the engine; the PoC has Track34 from t=0. 1-step cases (NURSE1 case 0, ENDAA/ENDBA
  case 0, CAFE2 case 1, AMUSE2 case 1, LAST3 case 0) are brief. This is the W135 "never-mid-cutscene
  arm" law — deliberate, but audible for GARAGE1.
- N3 (data-only, low impact): the `bgmStatusFlags` families are still unmodeled (W178 G7 — the two
  piano cutscenes' ApplyMute first-track ducking at map1_s01.c:185/:359 + the UFO-puzzle/_ending
  Pause rows at map5_s01.c:726-757, map6_s02_2.c:612 — all non-DMS map events, out of the walk's
  fire surface); HSPTL2's mid-cutscene `Sd_AmbienceControl` swap gates (map3_s06_2.c:215/:354) are
  still census-only (G8).
- N4 (honest note on gates run here): bgm_crossfade_test.py ALL PASS (census + NURSE1 E2E + LAST5
  E2E). bgm_updatetrack_keepsong_test.py + bgm_songchange_test.py + bgm_layer_test.py SKIP on this
  box (the room-GLB corpus THR0006/THRFF03/MAP0000 absent — only 13 fixture rooms + ERFBFC exist;
  assets/sh1 still downloading, no XA yet). amuse1/amuse2 bed-timing gates PASS (data level).

## VERDICT

### (1) CORRECT — verified surfaces (the gates' ground is real)
- All 12 crossfade rows + 1 newSong row + 2 songChange rows (deduped to 1 compiled) — every row
  matches its decomp cite exactly (track id, step, fnGroup, law). No missing driver rows in the
  walk's fire surface. The W178 gaps G1 (UFO Track41), G2 (aftermath Track5), G4 (NURSE1
  SongChange), G6 (the chain-master Track40 row) are all CLOSED and E2E-verified.
- The fade/stop/new-song RATE + SEQUENCING laws in sh1_bgm.c are verbatim-correct vs
  sd_call.c/bgm_utils.c (3.0/1.5/0.75/s; fade-to-zero-then-start; the already-active no-op; the
  immediate new-song; the W149 master smoothing; the layer ON×2/OFF×1 rates + layer-8 ducking).
- The sticky song-change latch + the NURSE1 keep-song end (the engine's Bgm_SongChange +
  Sd_ActiveBgmCheck already-active no-op) — modeled exactly; the E2E passes.
- The UpdateTrack keep-song arm (8 data-only programs) — the W178 fix matches
  game_sys_states.c:143 (the map song plays straight through).
- The W108 overlap family (the arm refusal / Z-key disarm / scrub-back re-arm) stays fixed; no
  audible two-song overlap path exists in the current build (exclusive swaps everywhere).
- The [768,1279] channel-set family + SD_BranchCTRL rows 16-23 dispatch verbatim (incl. HALLWAY's
  read-past 791 → the channel-set twin, 1861 → a SfxStopStep — the task's "BGM-adjacent" note is
  right for 791 only).
- Room/ambience data: 5 overlays spot-checked (MAP7_S01/MAP6_S04/MAP3_S06/MAP0_S00/MAP5_S03) —
  ambienceIdx, task (g_AmbienceTaskLoad), VAB, and static bgmCmd all match the decomp headers.

### (2) BROKEN — confirmed bugs (each with the exact fix)
- **F1 — the owned-class cutscene END restarts the ROOM's static track (t=0) instead of keeping
  the CUTSCENE's final track playing.** Engine: `Sd_BgmControl`'s ONLY caller is game_boot.c:168
  (room loads); a cutscene end (SysState_Gameplay return, game_sys_states.c:805-814) runs NO BGM
  command — GARAGE1's Track34 (map5_s03_2.c:399), AMUSE2's Track36 (map6_s04_2.c:2779), CAFE2's
  Track30, UFO5's Track5, ENDAA/ENDBA's Track35 all keep sounding past the end. PoC:
  sh1_main.c:331-340 (`owned && !sticky` → stop + room re-parse + `sh1_bgm_start()`). Fix: for the
  owned non-sticky class, do NOT stop/restart the song at the end — restore only the VAB identity
  + bed (the sticky form's `sh1_audio_parse_keep_room_bgm` is already the right shape); let the
  cutscene's last track keep sounding, exactly like the sticky class. Affected audible cases:
  GARAGE1 (Track34→Track7 wrong swap), AMUSE2/AMUSE2B (Track36→Track37), CAFE2 (Track30→SILENCE),
  UFO5 (Track5→Track21), ENDAA/ENDBA/OPEN/LAST* (the same track restarts at t=0), ENDC chain end
  (Track35 restarts where the engine goes to Track5 — see F2).
- **F2 — the post-credits `Bgm_CrossfadeToTrack(BgmCmd_Track5)` (func_800E9C28 case 1,
  map7_s03_3.c:8368) has no row** (census note only, gen_cutscene_audio.py:412-422). Fix: emit it
  as a walk-END law-2 chain row on the ENDC program (the LAST3 Track40 law-2 precedent).
- **F3 — the OPEN aftermath `SD_Call(22)` 0.75/s BGM fade (func_800DBE00, map0_s00_2.c:1179; map
  event [32], map_events.c:303-311) is unattributed** — no sfxId-22 row anywhere; the PoC's OPEN
  end hard-stops + restarts the room track where the engine fades to silence then transitions
  (event [33] loads MAP0_S01). Fix: an OPEN END-class step -1 sfxCall row (the CAFE SD 23
  precedent) firing `sh1_bgm_fade_to_silence_speed1` (already implemented, never fired).
- **F4 — the ambient bed drops out for every `bed=0` cutscene** (HALLWAY, HIDDEN1, KITCHEN1,
  LOOKAR, PARK, LAST12, LAST5, ENDBB, DWSTWY, SIP, POOL1, DRIVR×2, NURSE1×2 …): the arm's
  unconditional `sh1_audio_bed_stop()` (sh1_audio.c:4974) stops the room ambience where the
  engine's `ambienceIdx` loop keeps playing through every cutscene (re-decided only at loads,
  game_boot.c:182). Fix: keep the room bed when the program's bed is empty (the same keep-law the
  W178 fix gave the song), or emit the continuing ambience as the program's bed row.
- **F5 — the dump path never polls the deferred room restore** (`sh1_cutscene_audio_restore_poll`
  has one caller: the selfview; the dump ended edge sh1_main.c:649-655 fires audio_end once and
  leaves `s_csRestorePending` undelivered). This is open PR #895's ground — verified present at
  HEAD; not re-reported as new.

### (3) MISSING — driver-row completeness
- The per-driver row census is COMPLETE at HEAD (all 16 decomp `Bgm_*` driver sites → rows; the
  only absent site is the post-credits Track5 [F2], a non-DMS map event), and the two BGM-affecting
  SD sites are 1/2 covered (CAFE's SD 23 ✓; the OPEN aftermath's SD 22 ✗ [F3]). No driver of the
  44 carries a wrong track id, step, or fnGroup.

### (4) Honest distance-to-accuracy
The row-level pipeline (extractor → tables → walk → sh1_bgm) is now faithful: every engine BGM
command a DMS driver issues is extracted with exact constants and fires through a verbatim fade
law, and the two previously-broken end-state classes (UpdateTrack keep-song, NURSE1 sticky) are
correct. The remaining distance is CONCENTRATED IN THE CUTSCENE END (F1 — a systematic wrong-track
family affecting every owned non-sticky cutscene, incl. one true silence case: CAFE2) plus the
two unattributed engine rows (F2, F3) and the ambience bed drop (F4). Secondary: the front-load
arm law (N2, deliberate — audible for GARAGE1's cases 0-9) and the 4-tick pacing gate (N1,
~0.5 s early step advance). With F1-F4 fixed, the cutscene BGM path would be law-exact at the
row, timing, and end-state level except the two documented nominal divergences (N1/N2) and the
data-only G7/G8 census notes.

— END OF REPORT (CS-5, W188) —
