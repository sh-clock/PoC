# W178 / C8 — EXTRACTOR / GENERATED-DATA COMPLETENESS vs THE DECOMP DRIVERS

Scope: does `tools/gen_driver_semantics.py` (+ `tools/gen_cutscene_drivers.py` /
`glb_dms_embed.py` / `src/sh1_dms.c`) capture EVERY effectful call class the SH1
decomp drivers make, for every driver — or does the walk silently omit classes?

Method: decomp FIRST (enumerate every effectful call in the step bodies of ≥10
drivers spanning the game), then extractor/JSON/generator/walk line-by-line.
Status: **IN PROGRESS** (updated incrementally; INCOMPLETE marks below).

---

## 1. THE PIPELINE (what row kinds exist end-to-end)

**Extractor** `tools/gen_driver_semantics.py` `CALL_PATTERNS` (66 patterns) →
`driver_semantics.json` (per-driver buckets) → two consumers:
- **compiled header** `src/sh1_dms_dr_tab.h` via `tools/gen_cutscene_drivers.py`
  (`emit_w2a` → `k_semC*` tables, the loose-file fallback + chain/spawns2/
  dmsLoads/machineSets/dispatch/npcSetState source);
- **GLB embeds** via `tools/glb_dms_embed.py` (`semantics_fields` +
  `a7_family_rows` — the same shapes, "the embed and the compiled tables never
disagree").
**Walk** `src/sh1_dms.c` (`sh1_dms_sem_*` / `sem_*` — `sem_enter_step`,
`sem_leave_step`, `sem_fire_next`, per-family `*_fire` functions).

### 1.1 Row kinds EXTRACTED → JSON (census over `driver_semantics.json`, 44 drivers)

| JSON key | rows | compiled k_semC*? | walk consumer (sh1_dms.c) |
|---|---|---|---|
| msgs (msg+msgPlain) | 234 | k_semCMsgs | sem_msg_at / sem_fire_next ✔ |
| charaStates | 323 | k_semCStates | sem_setstate_apply ✔ |
| spawns (spawn/load/fsimage) | 79 | k_semCSpawns | arm-side copy ✔ |
| spawns2 (modelLoad/slotSpawn/anmSwap/anmRestore/slotDespawn) | 56 | k_semCSpawns2 + chain rows | sem_enter_step ✔ |
| waits | 98 | k_semCWaits | sem_wait_at ✔ |
| sfxCalls (SD_Call/Sd_SfxStop/WithFlagsMono) | 102 | k_semCSfx | sem_sfx_dispatch ✔ |
| timerSteps (incl. handMin) | 343 | k_semCTimers | sem_timer_after_advance ✔ |
| fades | 191 | k_semCFades | sem_fade_at ✔ |
| stepInc | 478 | k_semCStepInc | advance law ✔ |
| stepReset | 9 | k_semCStepReset | sem_leave_step ✔ |
| crossfades/newSongs | 9/1 | k_semCCross | sem_cross_in ✔ |
| rumbles | 6 | k_semCRumbles | pre-tick fire ✔ |
| vibPlays | 1 | k_semCVibPlays | ✔ |
| stepSet (jumps; subset compiled) | 40 | k_semCJumps (uncond+savegame+counter) | jump loop ✔ |
| skipGates | 32 | k_semCSkipGates | sem_skip_gate ✔ |
| audioGates | 9 | k_semCAGates | gate ✔ |
| dmsReads | 105 | k_semCDmsReads | slot attribution ✔ |
| sfxPoses | 28 | k_semCSfxPos | sem_sfxpos_fire ✔ |
| charaClears (+statusInc/Dec) | 52 | k_semCClears | sem_status_inc/dec ✔ |
| animFlags | 55 | k_semCAnimFlags | sem_animflag_fire ✔ |
| awaitAnims | 18 | k_semCAwaits | sem_await_at ✔ |
| timerC6s | 7 | k_semCTimerC6s | ✔ |
| timerSets (incl. NO_VALUE) | 156 | k_semCTimerSets | sem_enter_step ✔ |
| dmsLoads | 46 | k_semCDmsLoads + chain | sem_dmsload_fire ✔ |
| machineSets | 11 | k_semCMachines + chain | sem_machine_fire ✔ |
| dmsIndexWrites | 13 | k_semCDmsIndex + chain | sem_dmsidx_fire ✔ |
| **flagWrites** | **125** | **NOT COMPILED — no k_semCFlag*** | **NO consumer** ⚠ |
| **fxFlags (D_800EDA04)** | **3** | **NOT COMPILED** | **NO consumer in sh1_dms.c** (check: W134 lightning storyboard may cover) |
| camSets | 106 | k_semCCams | sem_cam_fire ✔ (dynamic rows JSON-only) |
| boneCams | 5 | k_semCBoneCams | ✔ |
| camShifts / heroRotYs | 3/2 | k_semCCamShifts / k_semCHeroRotYs | ✔ |
| lightIntensities | 90 | k_semCLightInts | sem_lightint_fire_group ✔ |
| lensFlares | 37 | k_semCLensFlares | sem_lensflare_fire_group ✔ |
| worldEnvPairs | 12 | k_semCEnvPairs | sem_envpair_fire_group ✔ |
| lookAtPointAlts | 1 | JSON-only (documented data-only) | none (documented) |
| falls (case control flow) | 1183 | k_semCFalls | sem_falls_at ✔ |
| chain{segments/branches/rows/loadBranches} | 9 drivers | k_semCChain* | sem_chain_row_fire ✔ |

### 1.2 Call classes the extractor DOES NOT PARSE AT ALL

(verified against `CALL_PATTERNS` + sweep_driver's statement chain — anything
not matching falls through and disappears; the W168 residue harness measured
1425 unmatched statements corpus-wide. Classes with ≥1 corpus site):

- `Event_CharaAnimCmdExecute` forms OTHER than SetState/AwaitAnimEnd (32 sites)
  — e.g. the corpus' other CharaAnimCmd_* enum args.
- `Game_TurnFlashlightOn()` (22) / `Game_FlashlightAttribsSet()` (20)
- `Sfx_WithFlagsPlay` non-literal positions — `&NPC_CHARA(n).position`,
  `&g_WorldObject_Door.position`, locals (23 sites; sfxPos matches ONLY
  `&Q12_VECTOR3(literal,...)`)
- `Particle_UfoSpawn` (19) — KNOWN-MODELED-ELSEWHERE (`sh1_ufo.c` per-driver
  table; W168 documented) — verify below.
- `WorldEnv_TransitionStart` ramped form (PrimitiveType_S32, &var) — rows
  recorded as worldEnvPair? NO: only `WorldEnv_PresetsSet(idx,idx)` literal
  form matched; the ramped TransitionStart family is JSON-absent (documented
  in extractor comments as "recorded, not fired" — but in fact NOT extracted
  at all; see §3 PARK/ENDAB).
- `WorldGfx_CharaModelTransparentSet` (10 sites)
- `Sd_SfxAttributesUpdate` / `Sd_XaPreLoadAudioPreTaskAdd` (9)
- `Sd_SfxPlay(id,...)` direct (OPEN map0_s00_2.c:116 — WORKLOG W157 REMAINS)
- `Event_DisplayMapMsg` other arg-shapes (msgPlain requires 2-arg prefix match)
- FMV / `SysState_Fmv` chains — KNOWN-EXCLUDED (documented A1 §7.5,
  CUTSCENE_LOADER_DESIGN "NOT-PORTED" list).

**GUARD-DROP class** (`tools/w152_guard_scan.json`, 94 statements): rows the
extractor emits but WITHOUT their guard semantics (inc 59, setstate 10, sd 9,
fade 5, load 3, fsimg 2, msgPlain 2, spawn 2, msg 1, timer 1) — the W155
"guardcls" law covers savegame/audio/counter guards only; CAFE2 timer>=N
ladder, AMUSE1 msg timer>=219, GARAGE1 msgPlain 38-vs-44, HSPTL3/UFO5 fades
under `steps != N`, KITCHEN1 timer>96 stay unguarded. KNOWN-REMAIN (WORKLOG
W155 §REMAINS(3)).

---

## 2. THE DECOMP CALL-CLASS TAXONOMY (derived from the driver step bodies)

(to be finalized in §4; interim taxonomy from A1 + the 10 drivers below)

1. DMS loads/swaps (`Fs_QueueStartRead` + `Dms_HeaderFixOffsets` + buffer
   selection), incl. mid-cutscene container swap + live-DMS index.
2. Model/chara load+spawn/despawn/slot-free (`Chara_Load`, `Chara_Spawn`,
   `Chara_FsImageCalc`, `Chara_ModelCharaIdClear`, func_800E9260/9444/9490/
   94C0/94F4 family), ANM set swap (HBM*_SLS/S4B/S4C).
3. SetState / anim-status inc/dec / AnimFlags Set/Clear / await-anim gates /
   Event_CharaAnimPlayToEnd / other CharaAnimCmdExecute cmds.
4. Timers: Event_CutsceneTimerAdvance bools, hand MIN/MAX forms, direct
   writes (+NO_VALUE), waits (Event_WaitTimer, stepData accrual).
5. Steps: stepInc, stepReset, stepSet jumps, skip gates, case falls.
6. Messages: Event_DisplayMapMsgWithAudio / Event_DisplayMapMsg (+audioCmds
   walk, audioIdx resets, read-past tail).
7. SFX: SD_Call, Sd_SfxStop, Sfx_WithFlagsPlay (mono/positional),
   Sd_SfxPlay, Sd_SfxAttributesUpdate, audio-streaming gates,
   Sd_XaPreLoadAudioPreTaskAdd.
8. BGM: Bgm_CrossfadeToTrack, Bgm_NewSongPlay (+ the task-23
   SD_BranchCTRL fade family — W154 fix).
9. Fades/borders: Event_ScreenFadeCmd (types incl. border reshows),
   CutsceneBorder_Reset instant form (W170 remain).
10. Light: g_SysWork.lightIntensity, WorldEnv presets/transitions,
    flashlight (Game_TurnFlashlightOn/AttribsSet), lens-flare inhibit.
11. Camera: Event_CameraPositionSet/LookAtSet, vcUser*,
    Vc_SetLookAtMatFromBoneCoord, lookAtPointAlt, camShift/heroRotY.
12. FX spawns: Particle_UfoSpawn, lightning/static families (D_800ED274
    choreography), white-noise overlay (D_800EDA04).
13. Flags: Savegame_EventFlagSet/Clear; machine vars (D_800F4805/4806);
    helper/flag-var writes in skip gates.
14. Vibes: Vibration_Rumble (window), Vibration_PlayStrength (direct).
15. Transparent models: WorldGfx_CharaModelTransparentSet.
16. Chara draw fades: NPC_CHARA(n).timer_C6 ramps + clamps.

---

## 3. DRIVER-BY-DRIVER AUDIT (decomp-first)

Legend: ✔ extracted+consumed; ✗ NOT extracted (no pattern); JSON-only (row
exists, no consumer); KNOWN-REMAIN (WORKLOG-documented); KNOWN-EXCLUDED (out of
scope by design); MODELED-ELSEWHERE (other port subsystem owns it).

### 3.1 OPEN (`MapEvent_CutsceneOpening`, map0_s00_2.c:72) — read in full

- case 0: Player_ControlFreeze (walk's freeze law ✔); `Fs_QueueStartRead(OPEN_DMS,BUF16)` ✔; CutsceneBorder_ForceShow (letterbox class table `sh1_cutscene_border_tab.h` ✔ per W134-A6); Screen_FadeTimestepReset (✗ no pattern; effect folded into walk's fade law); **`Sd_SfxPlay(Sfx_Unk1361, Q7(0), Q8(9/16))`** — ✗ no pattern (Sd_SfxPlay direct form) — **KNOWN-REMAIN** (W157).
- case 2: Chara_Load ✔ (spawns[]); fade ✔.
- cases 4/6/7/8/9/10: hand MIN timers ✔ (W156 timerHandMin; 6 rows).
- cases 3/5: SetState PLAYER 53/74 ✔.
- cases 7/9/12: `Event_DisplayMapMsg` (plain) ✔ msgs[].
- cases 8/11/13: WaitTimer ✔.
- default: `g_Cutscene_Timer = NO_VALUE` ✔ (timerSetNV); skip-bool steering ✔ (skipGates.skipBool); **`Chara_ProcessLoads()`** ✗ no pattern (load finalization; port loads are synchronous — low impact); Chara_Spawn Cheryl ✔ (step −1 row).
- DMS feed tail: HERO read + camera targets ✔ (camSets targetSet/watchSet; dmsReads).
- **OPEN itself is excluded from k_semCDrivers BY DESIGN** (the W99 sub-machine owns it, gen_cutscene_drivers.py:767-768) — KNOWN-EXCLUDED, data still in JSON.
- VERDICT: complete modulo the W157 Sd_SfxPlay remain.

### 3.2 DWSTWY (`func_800D0608`, map3_s02_2.c:181) — read in full

- **`g_DeltaTime = (g_DeltaTime * 4) / 5;`** (line 191, runs EVERY TICK pre-switch): the 50/60Hz playback trick — ✗ NOT EXTRACTED, and `p->rateScaleQ12` (sh1_dms.c:1081, the carrier built for exactly this) is initialized to 1.0 and NEVER written (verified: no other writer). **The whole DWSTWY cutscene plays 25% fast in the port.** NEW FINDING (no WORKLOG mention of the 4/5 scale).
- **`ClearImage(&D_800D1FD0,0,0,0)` + the ~80-line GPU scratch-packet block** (sprt/tpage/area/offset/stp — the drawbridge's screen-mask overlay, per-tick): ✗ no pattern, no port consumer found (grep ClearImage/D_800D1FD0 in src/ = 0). Presentation FX class absent. NEW FINDING (check vs A6 scope).
- Skip gate ✔ (1 row). Timer (D_800D1FEC) advances ✔; SetState NPC0 ✔; fades ✔; `D_800D1FEC = 0` → audioIdx-reset pattern mislabels it (harmless); **`D_800D1FEC = NO_VALUE` at default** ✗ (timerSetNV matches only `g_Cutscene_Timer*`) — inert at END.
- case 0: Player_ControlFreeze; **`func_8003A16C()`** = autosave update (game_sys_states.c:749) — ✗ (savegame glue, out of headless scope — reasonable but undocumented); dmsLoad ✔; Chara_Spawn Alessa ✔; **`lightBoneCoord=NULL; lensFlareBoneCoord=NULL`** ✗ (light/lens bone unhook — the port's cutlight window covers DMS-LIGH sampling instead; see W114/W114-sweep — MODELED-ELSEWHERE partially); lightIntensity 0.7 ✔; animFlag ✔; lensFlare Disable ✔; worldEnvPair(16,16) ✔.
- default: unfreeze/SetNext ✔ (ended edge); animFlag Set ✔; lensFlare Enable ✔; **`Game_FlashlightAttribsSet()`** ✗ — KNOWN-REMAIN (W168 residue class, 20 sites; END-restore form); lightIntensity 1.0 ✔; **`CutsceneBorder_Reset()`** (instant) — KNOWN-REMAIN (W170 Finding-4 END border form); **`Savegame_EventFlagSet(EventFlag_237)`** — extracted to flagWrites[] but JSON-ONLY, never compiled/consumed (see §4 F1); `vcReturnPreAutoCamWork` (camera restore — walk's ended edge ✔); **`WorldEnv_TransitionStart(7,7,S32,&D_800D1FBC,0,Q12(100))`** — ✗ ramped form, 8 sites — KNOWN-REMAIN (W172 "recorded, deliberately NOT half-ported").
- Feed tail: ARISA dmsRead ✔; **LIGHT + L_INT track reads → lightRotation calc** ✗ in the row layer — MODELED-ELSEWHERE: `sh1_playback_selfview.c` s_cutLightWins table (W114/W130, DWSTWY covered, verified W178-A? — cited in WORKLOG:12552 + 17893 "all exact").
- VERDICT: 2 NEW gaps (dt 4/5 scale; ClearImage/GPU mask) + 4 documented remains.

### 3.3 UFO1 (`func_800DCDDC`, map1_s03.c:1438) — read in full

- **Per-tick pre-switch `Sd_SfxAttributesUpdate(Sfx_Unk1467, 0, ~(D_800E2018>>4), pitch)`** (volume/ pitch ramp of the UFO hum, driven by D_800E2018/D_800E201C accrual): ✗ NOT EXTRACTED — KNOWN-REMAIN (W168 residue "Sd_SfxAttributesUpdate 9 sites"; W168:16929 documents no-SfxFlag_UpdateAttribs corpus row). The UFO hum plays at fixed volume in the port.
- **`Fs_QueueStartReadTim(FILE_TIM_ENBAN_TIM, FS_BUFFER_1, &D_800E2004)`** — ✗ no pattern (TIM load) — MODELED-ELSEWHERE (W149 `sh1_ufo.c`/ENBAN sheet, input/ENBAN.TIM present).
- case 3: **`Player_EmptyWeaponHandSet()`** + **`func_8003D03C()`** (held-item hide, draw.c:843) — ✗ no pattern, no port consumer (grep heldItem in src/ = only engine-side comments) — the "held-item system" is in W174 REMAINS ("the held-item system") — KNOWN-REMAIN (owner's standing list).
- case 3: **`Game_TurnFlashlightOn()`** — ✗ — KNOWN-REMAIN (W168 (d)).
- case 5/7 msgs ✔; case 6 timer ✔; case 8 boneCam ✔; case 9 stepData accrual ✔ (W137 wait row); case 10 WaitTimer ✔; `Particle_UfoSpawn` ×4 — MODELED-ELSEWHERE (sh1_ufo.c W149).
- `SD_Call(Sfx_Unk1467)` ✔ sfxCalls.
- VERDICT: no NEW gaps beyond documented remains.

### 3.4 ENDAA/ENDAB (`func_800E787C` :7253) + ENDBA/ENDBB (`func_800E86BC` :7660) + LAST4 (`func_800E62CC` :6601) + ENDC (`func_800E8D20` :7882) + LAST5 (`func_800E70F0` :7009 + `func_800E7380` :7082) — call census over all six bodies

Extracted+consumed ✔: SetState rows, timer rows (incl. handMIN pair), fades (incl. W128-C timer-guarded ENDC fade), msgs (74-80, 82-90, 98), skip law at master, Vibration_Rumble windows ✔, Sd_SfxStop rows ✔ (Sfx_Unk1688/1689/1690 + case-37 SD_Call(19)), audioGate 13 ✔ (787C), dmsLoads + dmsIndex (container hand-offs ENDAA→ENDAB :7289/:7396 etc.) ✔, spawns2 (func_800E9260/9444/9490/94C0/94F4) ✔, machineSets ✔, lightIntensity rows (ENDC 0.7, LAST5 0.8/0.7) ✔ (WORKLOG:17897(b)'s "not covered" note is STALE — rows now exist and are compiled, verified k_semCLightInts spans).

✗ NOT extracted (each verified in source):
- **`WorldGfx_CharaModelTransparentSet(Chara_Incubus/BloodyIncubator, true/false)`** — 6+ sites in func_800E62CC (cases 5/9/11/19) — the INCUBUS/SIBYL transparency choreography — KNOWN-REMAIN (W168 (f), 10 sites).
- **`WorldGfx_CharaModelMaterialSet(Chara_BloodyIncubator, 0)`** (func_800E62CC case 19, :6762) — NEW (not in the W168 top-10 residue list; a distinct class: per-chara MATERIAL swap).
- **`WorldGfx_PlayerHeldItemSet(InvItemId_CutsceneBaby)`** (case 13, :6734) — the CutsceneBaby held item — NEW-ish (the held-item system is a W174 REMAINS but this specific call class was not enumerated).
- **`Player_FlexRotationYReset()`** (case 29) — ✗ minor.
- **`func_800E941C()`** (cases 1/33/36/38 + 8D20 case 0) and **`func_800E94AC()`** (7380/3D18 case 0, master case 0) — ending-local helpers, ✗ no pattern — NOT YET TRACED (what do they do? see QUESTIONS).
- **`Sd_XaPreLoadAudioPreTaskAdd(Sfx_XaAudio596/657)`** (cases 2/34) — XA preload — KNOWN-REMAIN (W168 residue 9-site entry).
- **The D_800F4824/D_800F4820 particle sub-machines** (62CC cases 11/33, 787C/86BC/8D20 tails: `Particle_EnvironmentSet(2,127)` + `WeatherParticle_SystemUpdate(...)` + `func_800D7D74(0)` + the `D_800ED8EC[step]` per-step FX-table walk `func_800DA774(ptr)`) — ✗ the endings' particle/FX choreography is a whole unextracted family (A6 E14-E25 territory; W168 residue "Particle_UfoSpawn 19" covers only the UFO form).
- **`func_800D7E50(&PLAYER_CHARA().position)` / `func_800D947C()` / `func_800DD9B0(&NPC_CHARA(2))` / `func_800DFB50/DFB74(&NPC_CHARA(4))` / `func_800E1788(7/-1/6)` / `func_800D9394()` / `func_800E14DC(...)` / `func_800E0A34()` / `func_8005E70C()` / `Anim_CharaTypeAnimInfoClear()` / `WorldGfx_CharaLmBufferAssign(...)`** — ending-local helper calls, ✗ none extracted (map7_s03-local fn family; only the 9260/9444/9490/94C0/94F4 five were given patterns in W134-A7).
- Savegame flag writes (EventFlag_576/577/579/583-593 etc.) ✔ extracted to flagWrites[] — **JSON-ONLY, no consumer** (§4 F1).

**ENDING-FAMILY ATTRIBUTION CHECK (table vs A1 census):** the port's
room_cutscene_table (LAST4→func_800E62CC, ENDAA/ENDAB→func_800E787C,
ENDBA/ENDBB→func_800E86BC, ENDC→func_800E8D20) matches the ENGINE's
buffer-sampling law (verified: 62CC case 0 sets D_800F4806=0→BUF20=LAST4;
787C/86BC case 1 set =1→BUF18=ENDAA/ENDBA loaded by 62CC case 38, then swap
BUF20=ENDAB/ENDBB :7289/:7396; 8D20 case 0 sets =0→BUF20=ENDC loaded by 7380
case 11). **A1_driver_states.md's ending rows (ENDAA/ENDBA→func_800E62CC,
ENDC→func_800E7380) are WRONG** (A1 attributed by load site, not by sampler).
BUT the port's LAST5 row carries fn2=func_800E7380: engine-truth 7380 runs in
event [11] AFTER 787C/86BC (event [10]) and samples BUF18 = ENDAA/ENDBA part 2
(msgs 82-90 = the ENDAA/ENDBA tail, not LAST5) — the port plays those rows
under LAST5.DMS instead. **ATTRIBUTION BUG (data)** — flagging as QUESTION Q1
(needs an owner-side trace before re-mapping; LAST5 rates/step-ranges and the
chain segments both currently encode 7380 as LAST5's part 2).

### 3.5 POOL1 (`MapEvent_KaufmannBarFightCutscene`, map5_s02_2.c:497) — call census

- case 0: LensFlare Disable ✔, `Game_TurnFlashlightOn()` (KNOWN-REMAIN), lightIntensity 1.0 ✔, dmsLoad ✔, Chara_Load Kaufmann+Mumbler ✔ (spawns), **`func_8007F14C(WEAPON_ATTACK(Handgun, Tap))`** = player_control.c:8470 — a HELPER-WRAPPED SD_Call: the Handgun branch fires `SD_Call(163)` (the GUNSHOT SFX). ✗ NOT EXTRACTED (the `sd` pattern matches only literal SD_Call text) and no port consumer found (grep sfx 163 for POOL1 = 0; WORKLOG "gunshot" = 0). **Kaufmann's gunshot SFX is missing.** NEW FINDING (class: indirect/helper-wrapped SFX).
- case 0: `func_8003D03C()` + `Player_EmptyWeaponHandSet()` + **`WorldGfx_PlayerHeldItemSet(InvItemId_Handgun)`** — the held-item class (KNOWN-REMAIN, W174 "the held-item system").
- cases 1/2: `CharaAnimCmd_AnimLock/AnimUnlock` — the other-AnimCmd forms (KNOWN-REMAIN, W168 (e) 32 sites).
- case 6: `Chara_ProcessLoads()` ✗ (as OPEN — low impact).
- case 21: **`func_800625F4(&Q12_VECTOR3(139.3,0,23.6), 120, 3, 1)`** = env_effects.c:1861 — a PARTICLE spawn (ParticleType_4, the bar-fight FX) — ✗ unextracted; the particle family (A6 scope; W174 REMAINS "particles+envEffects") — KNOWN-REMAIN (class-level).
- case 11/19: `func_8003D01C()`/`func_8003D03C()` (held-item restore/hide pair) — held-item class.
- Savegame 381 set/clear — flagWrites JSON-only (F1).
- `D_800D94F4` writes (case 0/7/21: 0→1→2) — a local machine var with no pattern (effect untraced — the Mumbler AI state? Q4).
- statusDec case 12 ✔ (W174). awaits ✔. sfxPoses (door pair step 37/39) ✔.

### 3.6 HSPTL4 (`func_800D1910`, map4_s04_2.c:179) — call census

- case 0: standard ✔ (load/spawn/lightIntensity/lensFlare/worldEnvPair(15,15)/border); `func_8003D03C`+`Player_EmptyWeaponHandSet` (held-item class); **`g_WorldObject0.position.vz = Q12(141.0)`** (cases 0/6/11: 141.0/140.8/140.95) — WORLD-OBJECT POSITION writes (the moving object during the cutscene) — ✗ no pattern, no port consumer found (grep WorldObject0 in port = 0). NEW small class (4 sites corpus-wide: map4_s04_2 ×3 + map3_s05.c:936).
- The SAME `PSX_SCRATCH_ADDR(0)` GPU packet block as DWSTWY (lines 204-260 — the screen-noise/mask overlay idiom) — ✗ (F3).
- AnimLock/Unlock cases 1/3 (KNOWN-REMAIN); `Event_CharaAnimPlayToEnd` ✔; msgs ✔.

### 3.7 PARK (`func_800E1D50` :1924 intro + `func_800E219C` :2016 confrontation + `MapEvent_CutsceneCybilDeath` :2293 + `func_800E2724` :2144 after) — call census

- intro case 0: `Game_TurnFlashlightOn()` (KNOWN-REMAIN); **`func_800E1CA0()`** = map6_s04-local ANM-table install (harryMapAnimInfos[16..23] ← D_800CC424 — the HBM6_S4B map-ANM set rewrite) — MODELED-ELSEWHERE via k_dmsTabAnims `mapAnm` pairing (PARK's row ✔, W171 "famcmp artifact" verified-clean note); **`func_8007E860()`** = player upper-body state reset (player_control.c:8181) — ✗ unextracted (minor); HBM6_S4B ANM + PARK.DMS loads ✔ (ANM via mapAnm); `Chara_Load(MonsterCybil)` ✔.
- intro default: `Chara_ProcessLoads()` + `Chara_Spawn(MonsterCybil)` ✔; **`func_800E15FC(&PLAYER_CHARA(), &NPC_CHARA(0), true)`** (intro + confrontation defaults — a large camera/aim helper, map6_s04_2.c:1598, reads vcWork flags) — ✗ unextracted, untraced (Q3); `Savegame_EventFlagSet(441)` — flagWrites JSON-only (F1).
- confrontation default: `LensFlare Enable` ✔, `Game_FlashlightAttribsSet` (KNOWN-REMAIN), lightIntensity 1.0 ✔, **`func_800D8A90(&NPC_CHARA(0))`** (monster_cybil.c:361 — the death/despawn helper) ✗ untraced (Q3); **`func_8003A16C()`** (autosave, as DWSTWY); flags 443/461/467 JSON-only.
- feed tails: HERO + **"MSB"** dmsReads ✔ (PARK dmsReads=2); LIGHT/L_INT → cutlight windows ✔ (MODELED-ELSEWHERE, PARK 3-phase corrected W114).
- death + after drivers: anim-lock keyframe branches (:2349-2361 — the W127 rowless-law class), version-gated reload (JAP1+ — out of scope USA), skip gates ✔ (3 rows).

### 3.8 HALLWAY (`func_800DF21C`, map7_s02_2.c:2093) — call census

- case 0: GhostChildAlessa + Dahlia loads/spawns ✔ (incl. `Chara_FsImageCalc` ✔ fsimage); `func_8003D03C`+`Player_EmptyWeaponHandSet` (held-item); lightIntensity 0.8 ✔; `Savegame 560` JSON-only; animFlag (player hide) ✔.
- mid: 560 set/clear/set trio (cases 9/14/20 — flagWrites JSON-only — F1); `Model_AnimFlagsClear/Set` ✔; waits/timers ✔.
- default: `vcReturnPreAutoCamWork` ✔; `Chara_ModelCharaIdClear` ×2 ✔ (W156-E); `LensFlare Enable` ✔; `Game_FlashlightAttribsSet` (KNOWN-REMAIN); timerC6 ramps + the shared clamp block ✔ (W148/W160); heroRotY ✔ (W167); msgs ✔ (6).
- The GPU scratch block idiom also present (F3).

### 3.9 AMUSE1 (`func_800E3244`, map6_s04_2.c:2427) — call census

- pre-switch: `Sd_SfxStop(Sfx_Unk1617)` ✔ (step 0 form stop); `Chara_MovementReset(&NPC_CHARA(0))` — ✗ NEW small class (also CHRC :226 `Chara_MovementReset(&dahliaChara)`).
- case 0: TurnFlashlightOn (KNOWN-REMAIN); lightIntensity 0.5 ✔; Parasite load ✔; **`WorldGfx_PlayerHeldItemSet(InvItemId_CutscenePlasticBottle)`** (held-item class).
- case ~7: **`func_800E73B4(g_Cutscene_Timer)`** — the carousel/ride driver — ✗ unextracted (Q3).
- cases 9-23: **`func_800E7944(0/1/2/3)`** ×6 — ✗ unextracted map-local helpers (Q3).
- case 13: timer-guarded sfx stop (1624) ✔ (W159-F2); case 21: LensFlare Disable ✔ (W171); lightIntensity 0.3594 ✔ (W170); msg guard 219 ✔ (W161-F3); slot clears ✔; the Math_Sin orbit camSets = DYNAMIC rows → JSON-only (documented honest-data, W135-A2).

### 3.10 CAFE (`MapEvent_CafeCutscene`, map0_s01_events.c:140) — call census

- case 0: standard ✔ + Bgm_CrossfadeToTrack(Track9) ✔; `D_800DE250/251` machine vars ✗ (the Cybil anim-sync ladder rides them — the guard-drop remain).
- case 12: `timer==48 && D_800DE251==2 → Set(0,13)` — the rowless timer-equality jump class (documented W123/W171 verified-clean).
- The D_800DE251 ladder (timer>38 → +1; playback==1 → +1) — the ANIM-SYNC class (as KITCHEN1's documented remain; W155 §REMAINS(4)).
- case ~44: `Sd_XaPreLoadAudioPreTaskAdd(Sfx_XaAudio12)` — XA preload (KNOWN-REMAIN residue class) + the paired SD_Call ✔.
- case ~51: `Chara_ModelCharaIdClear(&cybilChara)` ✔ (W156-E alias law); **`Event_InvItemCmd(InvItemCmd_AddItem, InvItemId_Handgun, 40, false)`** — ✗ NOT EXTRACTED — the INVENTORY-WRITE class (the cutscene GIVES the handgun + ammo). No pattern, no port consumer (grep InvItem in sh1_dms.c = 0). NEW FINDING.
- default: `SD_Call(23)` ✔ (W154); `Savegame_EventFlagSet(49)` JSON-only (F1); `g_Cutscene_Timer = NO_VALUE` ✔.

### 3.11 CHRC (`func_800CED88`, map2_s01_2.c:197) + KITCHEN1 (`func_800DD2D4`, map7_s02_2.c:1433) — call census

- CHRC: `Chara_MovementReset` (the class above); `CharaAnimCmd_AnimReset` (other-form, KNOWN-REMAIN); 4 END flag writes (179/176/2×MapMark) JSON-only; msgWithAudio ×12 ✔; step-copy driver ✔ (W137).
- KITCHEN1: the anim.time-driven `g_Cutscene_Timer` writes + guarded increments — KNOWN-REMAIN (W171 "the anim-clock-family extractor + consumer, ONE wave"); **`g_WorldObject_Dor[0..3].rotation.vy = Q12_ANGLE(...)`** (case ~2: the kitchen doors swing open) — ✗ world-object ROTATION writes, no pattern, no port consumer (same class as HSPTL4's position writes — F4); `Event_WaitPlayerStop()` (case 1) — ✗ NEW small wait-class (also UFO1 case 1; only an audio-duration comment acknowledges it); `NPC_CHARA(0).properties.player.afkTimer` write ✗ (minor); Sfx_XaAudio635 ✔; Bloodsucker load/spawn ✔.

---

## 4. THE COMPLETENESS MATRIX (per driver × call class)

Legend: ✔ extracted AND consumed · J JSON-only (extracted, never compiled/consumed) · ✗ not extracted · K KNOWN-REMAIN (WORKLOG) · E KNOWN-EXCLUDED/MODELED-ELSEWHERE · – class absent in that driver

| call class | OPEN | DWSTWY | UFO1 | POOL1 | HSPTL4 | PARK | HALLWAY | AMUSE1 | CAFE | CHRC | KITCHEN1 | END-family |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DMS load/swap + dmsIndex | ✔ | ✔ | ✔ | ✔ | ✔ | ✔(ANM=E) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| model load/spawn/despawn/anmSwap | ✔ | ✔ | E(TIM) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| SetState/status/animFlag/await | ✔ | ✔ | ✔ | K* | K* | ✔ | ✔ | K* | K* | K* | K(anim-sync) | ✔ |
| timers/waits/timerSets/NO_VALUE | ✔ | ✔* | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | K | ✔ |
| steps/inc/reset/jumps/skip/falls | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | K* | ✔ | ✔ | ✔ |
| msgs (WithAudio/plain/audioCmds) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| SD_Call/Sd_SfxStop/mono sfx | K(SfxPlay) | ✔ | ✔ | ✗F5 | ✔ | ✔ | ✔ | ✔ | K(preload) | ✔ | ✔ | K(preload) |
| sfxPos (literal Q12_VECTOR3) | – | – | – | ✔ | – | – | – | – | – | – | – | – |
| BGM crossfade/newSong | – | – | – | – | – | – | – | – | ✔ | – | – | ✔ |
| fades/borders | ✔ | K(Reset) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | K(Reset form) |
| lightIntensity/lensFlare/worldEnvPair | ✔ | ✔ | – | ✔ | ✔ | ✔ | ✔ | ✔ | – | – | – | ✔ |
| worldEnv TRANSITION (ramped) | – | K | – | – | – | – | – | – | – | – | – | K |
| flashlight On/AttribsSet | – | K | K | K | – | K | K | K | – | – | – | K |
| camera rows (all kinds) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | J(dyn) | ✔ | ✔ | ✔ | ✔ |
| DMS LIGHT/L_INT feed | ✔ | E | E | E | E | E | E | E | E | E | E | E |
| FX spawns (particle/weather/static) | – | ✗F3 | E(Ufo) | K | ✗F3 | E | E | K | – | – | – | E+K |
| white-noise fxFlag (D_800EDA04) | – | – | – | – | – | – | – | – | – | – | – | **J (F2)** |
| savegame flag writes | – | J | J | J | J | J | J | J | J | J | J | J (F1) |
| inventory writes (InvItemCmd) | – | – | – | – | – | – | – | – | **✗F6** | – | – | – |
| held-item family | – | – | K | K | K | – | K | K | – | K | – | K |
| helper-wrapped SFX | – | – | – | **✗F5** | – | – | – | – | – | – | – | – |
| world-object writes (pos/rot) | – | – | – | – | **✗F4** | – | – | – | – | – | **✗F4** | E(demo) |
| other AnimCmd forms (Lock/Unlock/Reset) | – | – | – | K | K | – | – | – | K | K | – | K |
| vibes (rumble/vibPlay) | – | – | – | – | – | – | – | – | – | – | – | ✔ |
| machineSets/dmsIndex (chain) | – | – | – | – | – | – | – | – | – | – | – | ✔ |
| dt-scale trick | – | **✗F7** | – | – | – | – | – | – | – | – | – | – |
| map-local helper calls | ✗ | ✗ | ✗ | ✗ | ✗ | ✗Q3 | – | ✗Q3 | ✗ | ✗ | ✗ | ✗Q3 |
| FMV interleave events | E | – | – | – | – | – | – | – | – | – | – | E |

\* = the class's other rows are present/consumed; the K mark refers to the specific residue noted in §3.

---

## 5. FINDINGS (numbered; each = a call class or data row with NO extraction and/or NO consumer)

**F1 — flagWrites[]: 125 rows / 40 drivers, JSON-ONLY, NO consumer.**
Extracted (kind flagWrite) but never compiled (no k_semCFlag*) and never
consumed by sh1_dms.c (grep = 0). Affects every audited driver's END (DWSTWY
237, HALLWAY 560 trio, PARK 441/443/461/467, CAFE 49, CHRC 179/176/MapMarks,
ending family 576/577/579/583-593). KNOWN-REMAIN (WORKLOG:16881 "flagWrites
... JSON-only cross-check rows — no runtime consumer ... flagged for a future
audit"; :17448 "flagWrites are currently untracked"). CONFIRMED STILL OPEN.

**F2 — fxFlags[] (D_800EDA04, LAST12-prelude white-noise overlay): 3 rows,
JSON-ONLY, NO consumer.** No k_semCFx table; no reader in sh1_lightning.c /
sh1_tvnoise.c (grep EDA04/white = 0). The Cybil prelude's static overlay never
draws. NEW-UNCONSUMED (row kind added by W134-A7; no wave ever consumed it).

**F3 — the per-tick GPU scratch-packet screen overlay idiom (ClearImage +
PSX_SCRATCH_ADDR packet block): in ≥8 DRIVER files** (map3_s02_2 DWSTWY,
map4_s04_2 HSPTL4/HSPTL5, map4_s01_2 AQSH1/AQRM/SQSU, map7_s02_2
KITCHEN1/HIDDEN1/HALLWAY/DRIVR, map6_s00 RSU, map6_s04_2 PARK/AMUSE/LOOKAR,
map7_s03_3 endings; map1_s05 + map2_s00/map4_s03 outside the driver corpus).
No extractor pattern, no port consumer (grep PSX_SCRATCH/ClearImage in src/ =
0). A full-screen noise/mask presentation FX drawn every tick. Likely NEW
(not in the W168 residue top-10 — statement-level, not a call). Cross-check
A6 before porting.

**F4 — world-object position/rotation writes inside case bodies**
(HSPTL4 `g_WorldObject0.position.vz` ×3 cases; KITCHEN1
`g_WorldObject_Dor[0..3].rotation.vy` ×4; + map3_s05.c:936 non-driver).
No pattern; no port consumer. HSPTL4's moving object + KITCHEN1's four
swinging doors are static in the port. NEW.

**F5 — helper-wrapped SFX: `func_8007F14C(WEAPON_ATTACK(Handgun,Tap))` =
SD_Call(163) — POOL1 case 0 (Kaufmann's gunshot) never plays.** The
extractor matches only literal SD_Call text. NEW.

**F6 — inventory writes: `Event_InvItemCmd(AddItem, Handgun, 40)` CAFE
case ~51.** No pattern, no consumer, undocumented. The cutscene's item grant
is absent. NEW (scope question Q5).

**F7 — DWSTWY's `g_DeltaTime = (g_DeltaTime*4)/5` per-tick rate trick**
(map3_s02_2.c:191). Not extracted; the walk's rateScaleQ12 carrier
(sh1_dms.c:1081) is initialized 1.0 and never written. **The drawbridge
cutscene plays 25% fast.** NEW.

**F8 — other CharaAnimCmdExecute forms (AnimLock/AnimUnlock/AnimReset/...),
32 sites** (POOL1/HSPTL4/CAFE/CHRC/endings). KNOWN-REMAIN (W168 (e)) — STILL OPEN.

**F9 — positional Sfx_WithFlagsPlay non-literal forms (23 sites; &NPC_CHARA(n)
.position, &g_WorldObject_Door.position, locals).** sfxPos matches only
literal Q12_VECTOR3. KNOWN-REMAIN (W157 REMAINS; #777 pending) — STILL OPEN
(28 literal rows are extracted+consumed).

**F10 — Game_TurnFlashlightOn (22) / Game_FlashlightAttribsSet (20).**
KNOWN-REMAIN (W168 (d)) — STILL OPEN.

**F11 — WorldGfx_CharaModelTransparentSet (10 sites, the Incubus
transparency) + the sibling WorldGfx_CharaModelMaterialSet (1 site, :6762) +
WorldGfx_PlayerHeldItemSet (CutsceneBaby :6734; Handgun POOL1; PlasticBottle
AMUSE1).** TransparentSet KNOWN-REMAIN (W168 (f)); MaterialSet is an
additional distinct class. STILL OPEN.

**F12 — KITCHEN1's anim-clock timers/gates (PLAYER anim.time).** KNOWN-REMAIN
(W171) — STILL OPEN. CAFE's D_800DE251 Cybil ladder is the same family.

**F13 — guard-drop residue (94 statements, w152_guard_scan.json).**
KNOWN-REMAIN (W155 §REMAINS(3)-(4)) — STILL OPEN.

**F14 — Sd_XaPreLoadAudioPreTaskAdd (XA preload) + Sd_SfxAttributesUpdate
ramps (UFO1's per-tick hum volume/pitch).** KNOWN-REMAIN (W168 residue 9-site
entry + W168:16929) — STILL OPEN.

**F15 — ramped WorldEnv_TransitionStart (8 sites).** KNOWN-REMAIN (W172) —
BUT the W172 note claims "its rows are recorded, not fired" while the
extractor actually has NO pattern for it (only a code comment documents the
family) — the doc overstates what is recorded. STILL OPEN.

**F16 — map-local helper calls with effectful bodies (func_800E15FC PARK ×2,
func_800D8A90, func_800E73B4 + func_800E7944 ×6 AMUSE1, func_800D7E50/
D947C/E1788/DD9B0/DFB50/74/D9394/E14DC/E941C/E94AC/E0A34/5E70C endings,
func_8007E860, Chara_MovementReset ×2, Chara_ProcessLoads ×many).** No
pattern class; only the five map7_s03 spawn helpers got patterns (W134-A7).
Each is a hand-trace candidate (Q3). NEW (class-level).

**F17 — DATA-INTEGRITY: the ending family's fn↔DMS attribution is
INCONSISTENT ACROSS THE PORT'S OWN GENERATED TABLES.**
driver_semantics.json/room_cutscene_table: ENDBA→func_800E86BC, ENDC→
func_800E8D20, LAST4→func_800E62CC, LAST5→{func_800E70F0, func_800E7380};
cutscene_anim_status.json: ENDBA→func_800E62CC, ENDC→func_800E7380 (0 rows).
Engine truth (buffer-sampling, verified this session: func_800E7380 runs in
map event [11] AFTER the ENDAA/ENDBA players [event [10]] and samples BUF18 =
ENDAA/ENDBA part 2, msgs 82-90; func_800E8D20 [event [2]] plays ENDC).
Consequences: (a) the port plays 7380's rows as LAST5's part 2 — engine plays
them under ENDAA/ENDBA (the W2a chain's fnGroups-append rule, gen_cutscene_
drivers.py:1520-1524, concatenated 7380 after 70F0; the ENGINE edge is
dispatcher 3D18→7380 AFTER 3C48's fn — a hand-off the port's chain does not
model; and the engine only reaches 7380 when the INCUBATOR monster died —
EventFlag_582, monster_incubator.c:514 — i.e. the boss paths, NOT the
flags-FALSE default the port's LAST5 walk plays); (b) ENDBA's anim-status
schedule carries 62CC's rows (= LAST4's player states); (c) ENDC's
anim-status rows are EMPTY. Also **A1_driver_states.md's ending rows are
WRONG** (ENDAA/ENDBA→func_800E62CC, ENDC→func_800E7380 — attributed by LOAD
SITE, not by SAMPLER; the census doc needs a correction). Side discovery:
the event-[8]/[11] triggers are MONSTER-DEATH flags (EventFlag_578 =
incubus.c:833 the Incubus' death; EventFlag_582 = monster_incubator.c:514
the Incubator's death) — the ending sequence is gated on boss kills, a law
the port's chain branches (449/vial only) do not carry. Q1/Q2.

---

## 6. VERIFIED-CLEAN (extractor ↔ JSON ↔ table/embed ↔ walk, all four layers)

- msg/msgPlain + audioCmds walk + audioIdx resets + read-past-tail (W127/F9) —
  consumed; every audited driver's message rows present with correct steps.
- timerSteps incl. handMIN/handMAX floors (W156/W170), timerSets incl.
  NO_VALUE (W134-A7) — present + consumed (incl. OPEN's 6 hand-MIN rows).
- waits (Event_WaitTimer + stepData accrual derivations W137).
- fades incl. W156-B bool-literal fadeType + the W128-C timer-guarded fade.
- stepInc/stepReset/jumps (W155-A branch classes)/skipGates/audioGates/falls.
- sfxCalls (SD_Call + Sd_SfxStop + withFlagsMonoNoDist, W157).
- sfxPoses (28 literal rows) + animFlags (symbolic+numeric W161) + clears +
  statusInc/Dec.
- charaStates (alias resolution) + npcSetState tables; spawns
  (spawn/load/fsimage) + spawns2 (the five map7_s03 helper families, incl.
  anmSwapDuring LAST stems).
- dmsLoads/dmsIndexWrites/machineSets + the chain graph — consumed
  (sem_chain_row_fire); ending master flow verified working (W153).
- camSets (const + targetSet/watchSet), boneCams, camShifts, heroRotYs;
  lookAtPointAlt JSON-only BY DOCUMENTATION (honest-tail row).
- lightIntensities (90) / lensFlares (37) / worldEnvPairs (12) — consumed
  (W170/171/172); the END-family lightInt rows ARE compiled (k_semCLightInts
  spans verified) — WORKLOG:17897(b)'s "not covered" note is STALE.
- timerC6s + clamps (W148/W160); rumbles/vibPlays.
- Corpus counts re-verified via JSON (dms 44, driverFns 53, errors 0) = the
  A1 §4.1 census counts.
- FMV STR interleave events (map7_s03 events [1]/[3]/[4]/[5]/[9],
  map7_s01 [53]) — KNOWN-EXCLUDED (documented).
- UFO ENBAN TIM + Particle_UfoSpawn — MODELED-ELSEWHERE (sh1_ufo.c, W149).
- Ending static/dolly family (D_800F4820/ED8B0 tables + 4824 sub-machine) —
  MODELED-ELSEWHERE (sh1_lightning.c, W148 lane).
- DMS LIGHT/L_INT sampling — MODELED-ELSEWHERE (cutlight windows,
  sh1_playback_selfview.c; all 17 sites re-verified per WORKLOG:17893).
- WorldEnv_PresetsSet literal rows — consumed (W172/W173 gate).

---

## 7. QUESTIONS

- **Q1 (F17a):** trace func_800E7380's rows — do they belong to ENDAA/ENDBA
  part 2 (engine buffer-sampling says yes) rather than LAST5? Check whether
  LAST5.DMS even carries samples at timer 69-301 and whether the ENDAA/ENDBA
  GLB sample windows cover them.
- **Q2 (F17b/c):** cutscene_anim_status.json's ending rows are on a pre-W153
  attribution vintage (ENDBA→62CC, ENDC→7380-empty). Regenerate from the
  current room_cutscene_table?
- **Q3 (F16):** which map-local helpers are effectful enough to port?
  Priority: func_800E15FC (PARK pair-camera), func_800E73B4/E7944 (AMUSE1
  carousel), func_800E941C/94AC (endings), func_800D7E50/D947C, Chara_MovementReset.
- **Q4:** POOL1's D_800D94F4 0→1→2 — what does it gate (Mumbler AI during the
  bar fight)? If world-visible, another missing effect.
- **Q5:** is Event_InvItemCmd (F6) in scope for the headless replay (does the
  port have an inventory surface)?
- **Q6:** rateScaleQ12 (F7) exists as a carrier but nothing writes it — was a
  per-driver dt-scale row kind planned and never landed?
- **Q7:** are the ENDAB/ENDBB pre-switch WeatherParticle_SystemUpdate /
  Particle_EnvironmentSet calls armed during cutscene playback (via
  sh1_main.c's weather gate) or do the endings' particle overlays stay off?

## 8. STATUS

Audit COMPLETE for the driver families read decomp-first (OPEN, DWSTWY, UFO1,
the 7-fn ending family incl. the master chain, POOL1, HSPTL4, PARK×4,
HALLWAY, AMUSE1, CAFE, CHRC, KITCHEN1 — 20+ driver fns spanning the game).
The remaining corpus drivers share these call classes (the extractor's
pattern set is driver-agnostic); JSON census spot checks (HSPTL2, GARAGE1,
SIP, NURSE1/2, CAFE2, AMUSE2, RSU, SQSU, HP1F03, HSPTL3/5/6, LOCKER, LOOKAR,
HIDDEN1, UFO2-5, DRIVR, AQSH1/AQRM) showed no additional row kinds beyond
those covered. The W168 residue harness (1425 statements) was not re-measured
this session; the class list came from the W168 record + fresh per-driver
reads.

