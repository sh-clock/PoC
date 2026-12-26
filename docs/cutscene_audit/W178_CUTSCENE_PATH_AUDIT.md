# W178 — THE CUTSCENE DISPLAY PATH: THE COMPLETE AUDIT MAP (DRAFT, MULTI-SESSION PROJECT)

Status: **DRAFT — the plan of record for the cutscene-path project. Do not merge as a fix;
merge as the roadmap.** Every claim below is cited `file:line` against
`silent-hill-decomp` (the engine) and this tree (the port), and was produced by six
independent zero-trust audit blocks (CS-T/P/S/C/L/B/A) whose full reports sit beside this
file (`docs/cutscene_audit/W178/`). The coordinator re-verified the five most load-bearing
claims line-by-line before this document was written (see §6).

The owner's brief: *"the cutscene display path … is incredibly buggy and is definitely not
complete nor is it accurate. Many effects are missing, and a lot of code is half-baked.
I need you to do a deep dive in the decomp to identify WHAT makes a cutscene work properly —
including ALL visual effects and sound effects, as well as the animations. Assume ALL current
code is incorrect."*

The eight reported symptoms and their VERIFIED root causes (§2) are:

| # | Reported symptom | Root cause (verified) | Block |
|---|------------------|----------------------|-------|
| 1 | Missing blood, glass, fire VFX | blood: **no module at all**; glass/fire/smoke/UFO: ported as room stand-ins, never step-driven | CS-P |
| 2 | Missing enemy SFX | NOT the driver rows (186/186 spawns + SFX mostly covered) — the missing laws are **Npc_SfxPlay** (draft #802), **Npc_FootstepSoundPlay** (74 sites, nobody), the player half (8 sites), and 3 AMUSE1 per-tick re-fires | CS-S |
| 3 | Missing enemies in cutscenes | extraction is COMPLETE for the 44-driver corpus; the perceived gap is the **non-DMS scripted events** (out of corpus) + the missing VFX that make spawns visible | CS-S |
| 4 | Sped-up cutscenes, voices skip ahead | **the W155 tick model cites a dead game state** — the dump/shot paths walk at 60.24 Hz/68 where the engine measures ~30 Hz/136 (2.008×); the **XA-load hold is missing** (every voice fires early, all paths); 4696/4698 payloads data-only; the ended-edge cuts in-flight lines | CS-C |
| 5 | Wrong culling in the LAST cutscenes | **interior maps have NO chunk admission** (all mapLink neighbours always drawn; engine draws exactly ONE 40 m chunk — projPos's cell); the model window keys on the **camera** where the engine keys on **HERO**; the enemy 15/24/40 m culls are unported | CS-L |
| 6 | HERO plays default walking | the port has **no player-control freeze law** and arms the hero on the chara-add default WALK; the engine's freeze (`Player_ControlFreeze` → `PlayerState_Reset`) kills the walk selector for the whole cutscene | CS-A |
| 7 | Missing or overlapping BGM | **UpdateTrack cutscenes are silent** (8 programs: the arm stops the room song and arms nothing); the UFO ending Track41/5 and the vial-path Track40 chain row never fire; NURSE1's `Bgm_SongChange` not extracted; ambience drops for bed=0 programs | CS-B |
| 8 | Lack of transparency (HALLWAY) | the port has **no chara-model transparency at all** — no `WorldGfx_CharaModelTransparentSet` rows, no CLUT STP toggle, no ABE blend for characters (`RP_BLEND_TEX` draws the converter's alpha-127 STP texels OPAQUE) | CS-T |

---

## 1. WHAT MAKES A CUTSCENE WORK — the engine architecture (cited)

### 1.1 The dispatch chain

A cutscene is a **map event**: `MAP_EVENTS[]` rows in each map's `map_events.c` carry
`requiredFlag/completeFlag`, `SysState_EventCallback` (game.h:147) and `eventParam` — the
index into `g_MapOverlayHdr.mapEventFuncs[]` wired by the map's `header.c`. Every in-game
tick, `GameState_InGame_Update` dispatches
`g_SysStateFuncs[SysState_EventCallback]` → `SysState_EventCallback_Update` →
`g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]()`
(game_sys_states.c:111-119, :812-813). The driver function is a `switch
(sysStateSteps[0])` state machine; the DMS file (camera/actor transforms) is loaded into an
FS buffer and sampled every tick via `Dms_CharacterTransformGet(..., "HERO", g_Cutscene_Timer, ...)`
(e.g. map7_s02_2.c:2237-2256). The DMS carries **positions/rotations/camera only — never an
animation** (dms.c:54-77).

### 1.2 The clock law (the ground of symptom 4)

* dt: `g_DeltaTime = (vCount × 1063) >> 12`, `vCount = MIN(GsGetVcount(), 1052)` hblanks
  (game_main.c:287-295; constants :127-136: 15780 hblanks/s, 263/tick, scale 1063). Rungs:
  1 vblank→68, 2→136, 3→204, 4+→273 Q12. The port's comment (sh1_dms.c:60-64) cites the
  2-vblank rung correctly but the DUMP/SHOT paths consume the 1-vblank **nominal**
  (`sh1_dms_cutscene_tick_nominal()`, sh1_main.c:459-463) — 60.24 Hz.
* During cutscenes `g_DeltaTime` is zeroed for every non-Gameplay sysState
  (game_sys_states.c:118) then **restored from `g_DeltaTimeCpy`** inside
  `SysState_EventCallback_Update` (game_sys_states.c:812-813) — the driver always sees a
  real dt.
* **The measured cutscene cadence is ~30 Hz/136**, anchored four independent ways from the
  engine-emulator traces (NURSE2 fade 122 ticks/4.00 s; door SFX t228/t299 vs the 7.6/10.0 s
  timer marks; AMUSE1 T415 vs 14.0 s) — see CS-C §A.4.
* **`GameState_MapEvent` (interval=1) is a DEAD STATE**: no `Game_StateSetNext(GameState_MapEvent)`
  site exists anywhere in `src/` (only the table row game_main.c:56 and the body
  game_sys_states.c:1028-1042). The W155 tick law's citation of it is wrong — this is the
  root of the 2.008× tick-grid divergence (CS-C §C).

### 1.3 The DMS timeline

`Event_CutsceneTimerAdvance` (include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43):
clamp-up to `startTime`, else `*timer += Q12_MULT_PRECISE(g_DeltaTime, rate)`; `rate` is
DMS-frames-per-second (2..40 observed; 10 = real time — the "30 FPS" struct label is an
authoring-grid residue). The timer's integer part indexes DMS keyframes; the fraction is the
lerp α (dms.c:233-247).

### 1.4 Actor animations

* The player is frozen by each driver at case 0 (`Player_ControlFreeze`, player.c:245-266:
  `g_Player_DisableControl = true` + `Player_ExtraStateSet(PlayerState_Reset)`) and unfrozen
  at its end (:295-359). While frozen, `Player_Update` **never calls `Player_LogicUpdate`**
  (player_control.c:909-916) — the ONLY writer of the default walk/idle statuses — so the
  default walk is unreachable during a cutscene; the frozen updater `func_B8`
  (`sharedFunc_800CDAA8_0_s02.h:217-251`) advances whatever status the driver set.
* Cutscene anims are written by `Event_CharaAnimCmdExecute(SetState, PLAYER/NPC, N)`
  (events_util.c:97-157) → `Player_AnimStateSet` (player.c:597-629) / the NPC SetState path
  (npc_main.c), plus `GameFs_PlayerMapAnimLoad` (map ANM tables, e.g. NURSE2 :661) and
  `ModelAnim_StatusIncrement/Decrement` (the charaClears rows).

### 1.5 Audio

* **Voices (XA)**: fired per message-page Finish (`Event_DisplayMapMsgWithAudio`,
  events_util.c:564-580); the page holds while the XA loads (`Sd_AudioStreamingCheck() ==
  XaLoadPending → break`, map_msg.c:122-135); the line's end is the vblank auto-stop
  (`xaAudioLength + 32` vs `VSync(Count)`, sd_call.c:935/:1732-1796) — **wall-clock,
  independent of sysState** (a late line plays out past the cutscene's end).
* **SFX**: four families — direct driver rows (Sfx_WithFlagsPlay / SD_Call), the
  **per-keyframe `Npc_SfxPlay`** law (chara_util.c:466-562 — 23 NPC sites, map-conditional
  volume table), **`Npc_FootstepSoundPlay`** (chara_util.c:425-464 — 74 sites, two keyframe
  marks, latches 1<<4/1<<5), and the player half `func_80071620` (player_control.c:817-875,
  8 sites).
* **BGM**: `Bgm_CrossfadeToTrack` is a 4-state **audio gate** (the cutscene step does not
  advance until old→new completes; bgm_utils.c:24-65); `Bgm_NewSongPlay` the one hard cut
  (:14-22); the map track **keeps playing through cutscenes** (`Bgm_Update` runs
  unconditionally, game_sys_states.c:143) and cutscene-issued tracks persist after the end.
  Overlap is impossible on PS1: every change is stop/fade-old-first (CS-B §B2).

### 1.6 VFX (symptom 1)

* **Blood**: `func_8005F6B0` (env_effects.c:782-1089, the splash — spray quads + persistent
  floor splats via `Collision_SurfaceGet` raycast) and `func_800625F4` (env_effects.c:1861-1882,
  the growing pool — 16 semi-transparent quads, tpage 43/clut 147).
* **Glass**: `sharedFunc_800CCB8C_0_s01` (glass.c:32-158) — ballistic shards from a pane
  ellipse, gravity + floor kill; draw registered via the map header `.func_8C`.
* **Fire**: `sharedFunc_800CAAD0_1_s05` init + `sharedFunc_800CABF8_1_s05` respawn
  (fire.c:26-154) + per-tick update/draw registered in the map header `.func_60/.func_64/.func_68`
  (map4_s01/header.c:61-64) — **without the header registration the init fills the buffer but
  nothing renders**.
* **Smoke/UFO/water/weather**: smoke.c:19-44 (emitter + pre-aged columns), ufo.c:13-97
  (saucer sprite + the `flags&1` full-screen beam), water.c:70-107,
  `Particle_EnvironmentSet`/`WeatherParticle_SystemUpdate` (particle.c:3733-3827/:103/:151).
* **Transparency (symptom 8)**: `WorldGfx_CharaModelTransparentSet` (draw.c:1034-1070) sets
  the CLUT STP bit on all 256 palette entries AND `Lm_TransparentPrimSet`
  (materials.c:18-37) sets the per-prim ABE bit; the packet code becomes
  `0x34|0x2` / `0x3C|0x2` (bodyprog_80056D8C.c:1968/:2027); the ABR comes from
  `CHARA_FILE_INFOS[].materialBlendMode` (Additive for every affected chara) except the one
  `WorldGfx_CharaModelMaterialSet(Chara_BloodyIncubator, 0)` (Average) at map7_s03_3.c:6762.
  Some chars are transparent **by data** (TAR/BAR/DOC/MAR: all prims STP + STP palettes).

### 1.7 Culling (symptom 5)

* Every in-game tick runs `WorldGfx_CloseRangeChunksInit()` (game_sys_states.c:185) →
  `WorldMap_ChunkInit/ChunkLoad` (map.c:659-807): the load point `pos` ≈ HERO (+≤5.5 m
  velocity look-ahead, clamped), the draw point `projPos` = HERO **+1 m facing** (fog off,
  draw.c:386-391) or the 9 m-clamped/16 m-leashed camera ray (fog on, :352-385), both
  snapped to the interior 2.5 m align grid (:393-417).
* **Interior multi-chunk maps (the endings ER2) admit ONLY the `pos` cell**
  (map.c:774) and **draw ONLY the projPos cell** (map.c:1128-1129 via :1136-1145) — every
  other cell is never loaded, never drawn.
* The per-tick MATERIALS admission (map.c:857-891) releases textures for chunks outside
  both admission rects → not drawn (state Corrupted, map.c:56-61).
* Model buffers are gated by the subchunk `modelOrder` + an 8-corner AABB frustum test with
  **near = Q8(25)** (map.c:1450-1486); per-quad far cull 60.875 m fog-off.
* **Enemy chars** (id ≤ 24) hide beyond 15 m (flashlight maps: player-distance form) and
  unload beyond 24/40 m (npc_main.c:323-345) — this covers the Incubus of LAST3/LAST4
  (preset 18 sets FlashlightAllowed).

---

## 2. THE EIGHT SYMPTOMS → ROOT CAUSES (verified, with the port-side gap)

### 2.1 Missing blood, glass and fire (CS-P)

| site | engine cite | port state |
|------|-------------|-----------|
| AMUSE1 red-liquid splash (Cybil, the aglaophotis throw) | map6_s04_2.c:3878-3905 (`func_8005F6B0(&NPC_CHARA(0), …, 9, 15)` at Harry's right-hand bone) | **no module** — `func_8005F6B0` unported (grep: 0 hits); BLOOD.TIM asset already extracted |
| LAST3 birth spurts (repeating, NPC0+offset, 0.2-0.3 s) | map7_s03_3.c:6460-6471; cleared :6487 | **no module** |
| HP1F03 three floor pools | map3_s00_2.c:163-165 (`func_800625F4` ×3) | **no module**; the pool texture sheet (bld_ripple) already extracted |
| POOL1 the Mumbler pool | map5_s02_2.c:650/:781 | **no module** |
| CAFE2 both café windows (the Air Screamer dive) | map0_s01_events.c:688/:701 | ported verbatim (sh1_glass.c:236-244) but fired at a **derived fixed tick 258** (sh1_glass.c:180-189), never by the driver step; the crash SFX 1373/1374/1375 are unextracted (the `sfxPos` regex only matches inline `Q12_VECTOR3` literals, gen_driver_semantics.py:334-338) |
| AQRM the 250-particle fire burst (birth→burnout) | map4_s01_2.c:828-847 (config + `sharedFunc_800CAAD0_1_s05()`), killed :936/:1062 | config ported verbatim (sh1_fire.c:174-178) but boots **sustained mode from t=0** ("the PoC has no cutscene scripting", sh1_fire.c:63-72) — an always-on room fire, not the burst |
| AMUSE1 parasite smoke (bone-following emitter) | map6_s04_2.c:3981-4067, driven at :2515-2657 | config ported; the bone-following emitter is documented UNREACHABLE (sh1_smoke.c:156); not step-driven |
| ENDAB/ENDBB/RSU rain starts; OPEN snow resync | map7_s03_3.c:7258-7266/:7665-7673; map6_s00.c:184-186/:236-238; map0_s00_2.c:501 | the weather SYSTEM is ported (sh1_rain/sh1_snow) but no driver row fires it (the RSU recipe exists only behind the K_W debug key, sh1_main.c:1518-1538) |

Full table (23 sites incl. UFO1-5 spawns, the Nowhere clock glass, the drain water, the
particle clears): `W178/CS-P_particles.md` §B.

### 2.2 Missing enemy SFX (CS-S)

* The driver-side enemy rows are extracted (AMUSE1 parasite shrieks 1624/1625, CAFE2 flyby,
  DRIVR 1655/1656, AQRM 1540, KITCHEN1 rows) — 19/23 of the "unextracted WithFlagsPlay"
  forms are covered by the W106 audio bed; the audible gaps are:
  1. **`Npc_SfxPlay`** — the per-keyframe chara-anim SFX law (chara_util.c:466-562): 23 NPC
     sites (Dahlia 1674/1675, Cybil/MonsterCybil groans, Kaufmann, Alessa 1638, Lisa 1639) —
     DRAFT PR #802 covers exactly these (unmerged, its promised drift-gate test is missing).
  2. **`Npc_FootstepSoundPlay`** (chara_util.c:425-464): **74 sites in 8 controllers** —
     Cheryl's lead-aways, Alessa's walks, Kaufmann, Lisa — the most audible continuous
     cutscene sound family; nobody models it.
  3. The player half `func_80071620` (player_control.c:817-875): 8 sites (stumbles, heavy
     breath) — fires under cutscene SetStates.
  4. AMUSE1's 3 per-tick `Sfx_WithFalloffAndPitchPlay` re-fires (map6_s04_2.c:2533/:2548/:2561)
     — no coverage at all.
  5. The `SD_Call` hex-literal regex miss (`0x13`, gen_driver_semantics.py:131) — HP1F03:444
     and the map7_s03 master's two `SD_Call(19)` rows (:5265/:5517).

### 2.3 Missing enemies in cutscenes (CS-S)

All **186/186** in-corpus chara lifecycle sites are extracted with full args (position Q12,
angle, stateStep, flags — spot-verified against the decomp text at six sites). The perceived
gap decomposes into: (a) the **non-DMS scripted events** that never enter the 44-driver
corpus — the OPEN alley Grey Children (map0_s00_2.c:922-968/:1268-1270), the Alessa pier
scene (map6_s02_2.c:196-352), the ghost-child hall (map7_s02_2.c:908-1017), CAFE2's
AirScreamer (spawned by `MapEvent_MapItemTake` :849, rendered in the port via the
roster-union law) — a corpus-scope decision, not an extraction bug; (b) the missing VFX of
§2.1 that make spawns read as absent; (c) one LOW raw slot write (POOL1 :764).

### 2.4 Sped-up cutscenes, voices skip ahead (CS-C) — the deepest finding

1. **The tick grid**: the engine's cutscene cadence is ~30 Hz/136 (measured four ways); the
   port's `--audio-dump`/`--shot`/`--benchmark` paths walk at 60.24 Hz/68
   (sh1_main.c:459-463, :7736-7761) — **2.008×**. The DMS timeline itself is wall-exact on
   both (dt-integrated), but every tick-count-keyed law runs 2× fast on those paths: the
   message text rollout (2/tick, map_msg.c:46 vs sh1_mapmsg.c:531-534) and the XA
   load/stop task walks (one state per iteration, sd_call.c:1088-1142 vs
   sh1_audio.c:5264-5327). The W175-measured 1.75-1.9× "rate question" is exactly this grid
   ratio diluted by fixed-tick segments (LAST12: 124/65 = 1.908; NURSE2: 1225/694 = 1.765).
2. **The XA-load hold is missing on ALL paths**: the engine holds each voice page while the
   XA streams load (map_msg.c:122-135) and the audible start is the EnableAudio edge ~8
   load-walk iterations later; the port fires synchronously and starts the page countdown
   immediately (sh1_audio.c:5223-5227 documents the approximation; sh1_mapmsg.c:526-542 has
   no hold) — every line fires ~0.3-0.5 s early, cumulatively ~3-4 s by LAST5 msg 90.
3. **4696/4698** (LAST5's opening "Freeze!" line, 10.25 s) are still data-only payloads
   (the W134 REMAINS) — the literal "voiceline skipped".
4. **The ended-edge cuts in-flight lines**: the engine's vblank auto-stop is sysState-independent;
   the port's room-restore path frees the pool at the cutscene END (sh1_main.c:302-304,
   sh1_audio.c:2738-2739/:3021-3046).

### 2.5 Wrong culling in the LAST cutscenes (CS-L)

The endings room ER03FD is an **interior TwoActiveChunks map** (MAP_INFOS[MapType_ER2],
map_info.c:526). The port merges every mapLink neighbour at boot
(`sh1x_load_neighbors`, sh1_sh1x_ot.c:996-1141) and **never clears the interior draw mask**
— the chunk-stream gate is exterior-only (`if (… && sc->sh1x.mapLink.isExterior)`,
sh1_water.c:4234): ~6 extra Nowhere cells render in every ending shot. The engine admits
only the `pos` cell (map.c:774) and draws only the projPos cell (map.c:1128-1145).
Additionally: the port's model window keys on the **DMS camera**
(sh1_water.c:3982-3983) where the engine keys on **HERO+1 m facing** (fog-off law,
draw.c:386-391, with the interior 2.5 m align clamp :393-417); and the enemy distance culls
(15 m hide / 24-40 m unload, npc_main.c:323-345) are unported — the Incubus of LAST3/LAST4
draws at any range. The old H-F1 "materials admission" claim is TRUE as a description but
**misattributed as the cause**: with the chunk admission restored, the materials law is
visually inert for the endings.

### 2.6 HERO plays default walking (CS-A)

The engine's freeze law is structural: `Player_ControlFreeze` (player.c:245-266) sets
`g_Player_DisableControl` + `PlayerState_Reset`, and `Player_Update` **skips
`Player_LogicUpdate` entirely while frozen** (player_control.c:909-916) — the ONLY writer of
the default walk/idle statuses never runs during a cutscene. The port has **no freeze gate**
("the port has no player-control freeze to release", sh1_dms.c:6007-6008), arms the hero on
the chara-add **default WALK** (`c->lowerStatus = ANIM_STATUS(HA_WalkForward, …)`,
sh1_anm.c:2921-2946; the disarm reset sh1_main.c:827-831), and ticks the anim
unconditionally (:2616-2627). The freeze rows are emulated as data
(`k_playerControlCalls`, sh1_player_state_map.h:202-285) but only fire when the step
semantics are armed (`sem_cdrv && (msgsN>0 || timersN>0 || statesN>0)`, sh1_dms.c:4883) —
the HALLWAY symptom (walking, not standing) is the un-armed case: the DMS track moves the
hero while status stays packed 4→5 (the WalkForward loop). Distinguishing test:
`FOGPOC_CUTTRACE=1` — healthy = "step 0: the player's status 52", "step 1: the player's
status 103", "map table HB_M7S02.ANM armed: 48 rows".

### 2.7 Missing or overlapping BGM (CS-B)

* **UpdateTrack silence (the largest family)**: 8 programs (DRIVR×2, HALLWAY, HIDDEN1,
  KITCHEN1, POOL1, SIP, UFO4) arm `BgmCmd_UpdateTrack` — the engine **keeps the map's
  current track** (bgm_update.c runs unconditionally through cutscenes,
  game_sys_states.c:143); the port's arm **stops the room program and arms nothing**
  (`sh1_audio_bed_stop(); sh1_bgm_stop(); cs_pool_reset();`, sh1_audio.c:4753-4755 arm
  block, with `sh1_bgm_parse` returning 0 for no-`bgm` programs) → silence where the PS1
  keeps playing.
* The UFO ending never gets Track41 (map6_s02_2.c:620, `func_800D0500` — not in
  `room_cutscene_table.json`'s MAP6_S02 sweep) nor the aftermath Track5 (:1797).
* The vial-path finale Track40 chain row (map7_s03_3.c:5365, `func_800E3390` case 6) is
  extracted into `chain.crossfades` + staged by ipd2gltf but **never compiled into the
  walk's fire surface** (`k_semCCross` carries only the per-driver families).
* NURSE1's `Bgm_SongChange(BgmCmd_Track4)` (map7_s01_2.c:257, map7_s02_2.c:393) — no
  `songChanges` family (the post-cutscene map keeps Track4 in the engine).
* OPEN's end is a hard room restore instead of the engine's `SD_Call(22)` 0.75/s fade
  (map0_s00_2.c:1179); ambience continues through cutscenes in the engine but the port
  drops the bed for `bed=0` programs.
* The overlap side is already correct (the W108/W109 fixes; one current song + one pending,
  stop-ramp-then-start — CS-B §D2 re-verified).

### 2.8 Lack of transparency — HALLWAY (CS-T)

The HALLWAY cutscene spawns `Chara_GhostChildAlessa` + `Chara_Dahlia` (map7_s02_2.c:2124-2129).
Dahlia becomes semi-transparent via her INIT under `#ifdef MAP7_S02`
(`WorldGfx_CharaModelTransparentSet(Chara_Dahlia, true)`, dahlia.c:458-460); the ghost child
is transparent **by data** (TAR.ILM 467/467 prims STP + TAR.TIM 154/160 STP palette entries).
The port: (a) no transparency family in the extractor (0 hits), no runtime API, and the
converter's `sh1xStp`/`sh1xBlendMode` extras are never read (0 hits in src/); (b) the raster
draws the converter's alpha-127 STP texels **OPAQUE** (`RP_BLEND_TEX`, sh1_raster.c:1098-1114
— its own comment names `func_8005AC50`'s `0x3C|isTransparent*2` path as "only reached from
field_B_0 models", i.e. exactly the chara models the engine blends); (c) the only ABE blend
passes (`RP_ADD_TEX` ABR-1 / `RP_SUB_TEX` ABR-2) are live for the water families only, and
ABR-0 (Average — the one `MaterialSet` site) has no implementation. Affected: HALLWAY,
HIDDEN1 (Kaufmann :439 + 2 GhostDoctors), the RSU pier (Alessa, map6_s02_2.c:267 — a
non-DMS event), LAST3 (:6296/:6447), LAST4 (:6657/:6686/:6714/:6761-6762), ENDAA/ENDAB
(:7413), ENDBA/ENDBB (:7706).

---

## 3. THE FIX PLAN (the multi-session order — one PR per item, high quality over blanket)

| Session | Fix | Files (port) | Engine cites | Gates |
|---------|-----|--------------|--------------|-------|
| **S1** | **The cutscene tick domain re-derivation**: dump/shot paths walk at the engine's measured 30 Hz/136 cadence (the k=2 rung), keeping the 68 rung for genuine catch-up; retire the dead-state citation; re-baseline cmpsteps/cmpanim | sh1_main.c:436-502/:7736-7761, sh1_dms.c:7796-7826, sh1_preview.c | game_main.c:258-295, game_sys_states.c:812-813; the four 30 Hz anchors | t2_camtrack_drivers, cutscene_mode, dms_dump_harness + a fresh eng-battery re-run to confirm the cadence per driver BEFORE committing |
| **S2** | **The XA-load hold + the ended-edge play-out**: hold the voice page while the port's XA check is pending (+ the 1-tick lead); defer the pool reset until the stream clock expires | sh1_mapmsg.c:526-542, sh1_audio.c:5143-5327, sh1_main.c:302-304 | map_msg.c:122-135/:159-163, sd_call.c:935/:1732-1796 | cutscene_mode, chara_voices_test, camtrack_audio_audit |
| **S3** | **UpdateTrack keeps the map track** (the 8 silent programs) + the UFO ending music (fn sweep extension) + the chain crossfade compiled into the walk + NURSE1 SongChange + OPEN's end fade | sh1_audio.c:4753-4755 (arm), gen_cutscene_audio.py, gen_cutscene_drivers.py:850-860, glb_dms_embed.py:835-844, gen_driver_semantics.py:197+ | bgm_utils.c:24-70, bgm_update.c:361-367, game_sys_states.c:143, map6_s02_2.c:620/:1797, map7_s03_3.c:5365 | bgm_layer_test, cutscene_mode on the refreshed corpus |
| **S4** | **Chara-model transparency**: the extractor `charaTransparent`/`materialSet` rows (12 sites incl. the two spawn-time init rows + the pier event decision); the runtime per-chara flag; the pass override to `RP_ADD_TEX` (ABR-1) with the forced-STP texture twin (DARIA/KAU/AR need the stp=1 variant — the converter already keys on `prim.is_transparent`, ilm2gltf.py:1224); the new ABR-0 branch for the one MaterialSet site | gen_driver_semantics.py, gen_cutscene_drivers.py, sh1_dms.c (sem kinds), sh1_anm.c (per-chara state), sh1_water.c:4796-4799 (pass override), sh1_raster.c (ABR-0), ilm2gltf.py | draw.c:1034-1079, materials.c:18-37/:130-160, bodyprog_80056D8C.c:1968/:2027, dahlia.c:458-460, kaufmann.c:438, map7_s03_3.c:6296-7706 | bit-exact controls (non-cutscene rooms byte-identical), E2E A/B on ER02FC/ER04FD class rooms, the full-affect driver list |
| **S5** | **Interior chunk admission + the projPos window + enemy distance culls** (the LAST cutscenes): the gate extends to interiors (own-cell admission + projPos-cell draw match), the window point becomes HERO-derived (fog-off +1 m facing; fog-on the 9 m/16 m camera ray; the 2.5 m align clamp), the enemy 15/24/40 m culls | sh1_water.c:3954-4258, sh1_sh1x_ot.c:938-969, sh1_anm.c (chara gate) | draw.c:307-424, map.c:740-807/:857-891/:1105-1145, npc_main.c:323-345 | THRF9FD control byte-identical (exterior law unchanged), E2E endings A/B vs the eng traces |
| **S6** | **The blood module** (`func_8005F6B0` + `func_8005F55C` + `func_800625F4`/`func_80062708`, textures already extracted) + the particle semantic family + the glass/fire/smoke/UFO/weather step rows + the `sfxPos` named-const regex fix | new sh1_blood.c, gen_driver_semantics.py (the family + the regex), sh1_glass.c/sh1_fire.c/sh1_smoke.c/sh1_ufo.c (step entry points), sh1_dms.c (sem kinds) | env_effects.c:782-1089/:1861-2100, glass.c:32-158, fire.c:26-154, map6_s04_2.c:3878-3905, map7_s03_3.c:6460-6471, map3_s00_2.c:163-165, map5_s02_2.c:650/:781 | dms_corpus_crosscheck (row counts move), the AQRM fire mode-3 boot, CAFE2 glass at step 15/17 |
| **S7** | **The anim freeze law**: force the hero out of the default walk at cutscene arm (the engine's `PlayerState_Reset` + the frozen-selector law), remove the armed-semantics precondition for the freeze/idle rows | sh1_anm.c:2921-2946, sh1_dms.c:4882-4898, sh1_main.c:827-831 | player.c:245-266, player_control.c:909-916/:1055-1133 | cutscene_animstatus, cmpanim NURSE2↔NURSE2 (zero divergences must hold), the FOGPOC_CUTTRACE probe |
| **S8** | **The remaining SFX laws**: land #802 (Npc_SfxPlay) with its drift gate, then the footsteps (74 sites), the player half (8 sites), the AMUSE1 per-tick re-fires, the SD_Call hex fix | #802's branch + sh1_audio.c, gen_driver_semantics.py:131 | chara_util.c:425-562, player_control.c:817-875 | npc_anim_link, sfx_dispatch 63/63 must hold, the new law battery |

S1/S2 are sequenced first because every per-tick gate and audio-timing measurement depends
on the corrected grid; S3 next (small, high audible value); S4/S5 are the two big visual
families; S6-S8 complete the sensory surface. **Every session must re-fetch origin/main
(the version-bump bot moves it after every merge), re-embed the room GLB from the tree under
test, and run the heavy gates before claiming a fix.**

---

## 4. EXPLICIT NON-BUGS (verified — do not "fix" these)

* The 23 unextracted `Sfx_WithFlagsPlay` forms are 19/23 covered by the W106 audio bed
  (the driver-semantics gap is a cite-hygiene issue, not silence).
* `newSongs` having 1 row is CORRECT — `Bgm_NewSongPlay` has exactly one call site in the
  whole decomp (map7_s03_3.c:6262); the track changes ride `crossfades` (9+1 rows).
* The spawn extraction is COMPLETE for the corpus (186/186); do not re-sweep it.
* The DMS timeline is NOT sped up (dt-integrated, wall-exact on every port path) — only the
  tick-count-keyed secondary laws are.
* `Q12_MULT` vs `Q12_MULT_PRECISE` is identical on every reachable dt×rate product (both
  floor; verified exhaustively).
* The engine's own 0.4% dt under-run (68 ≠ 1/60) is real and shared by both sides.
* CAFE2's AirScreamer has no driver spawn BY DESIGN (the item-take event owns it; the
  roster-union law renders it).

## 5. OPEN QUESTIONS (flagged for the primary)

1. The Alessa pier transparency (map6_s02_2.c:267) lives in a **non-DMS map event** —
   corpus-extension decision needed (same class as the §2.3 out-of-corpus events).
2. The exact eng cadence per driver should be re-measured on the eng battery before S1
   lands (the four anchors are strong but quoted from prior sessions' traces; the harness
   stack recipe is in the W175 record).
3. The DRIVR `Sfx_Unk1656` latch law (the 1.2 s re-arm) is modeled by the bed's `repeat`
   — unify or leave as the documented approximation (the primary's call).
4. HSPTL6's flat vol=1.0 vs the engine's ramp max Q8(0.5) (2× too loud) — a bed data fix.
5. The `#802` draft needs its promised `w161_npc_anim_sfx_law_test.py` before landing.

## 6. COORDINATOR VERIFICATION RECORD (this session)

The five most load-bearing claims were re-verified line-by-line by the coordinator before
this document was written: (1) `GameState_MapEvent` has no entry path (grep over src/: only
game_main.c:56 + the body at game_sys_states.c:1028-1042); (2) `SysState_EventCallback_Update`
restores `g_DeltaTime = g_DeltaTimeCpy` then dispatches (game_sys_states.c:805-813, read);
(3) the port's arm block stops the room program unconditionally (sh1_audio.c:4753-4755,
read); (4) the chunk-stream gate is exterior-only (sh1_water.c:4234, read verbatim); (5)
`RP_BLEND_TEX` draws alpha-127 STP texels opaque with its own comment naming the chara-model
ST-bit path as the engine's blend (sh1_raster.c:1098-1116, read). The six blocks' reports
(each with its own verification section) are in `docs/cutscene_audit/W178/`.

## 7. THE COMMANDMENTS (embedded, per the standing order)

PRIORITIZE ACCURACY ABOVE ALL ELSE · TEST ALL WORK PRIOR TO SHIPPING · NO FALSE POSITIVES ·
ONE PR PER ISSUE · CITE THE DECOMP LINES IN EVERY PR · NEVER FORCE PUSH · AUDITOR-ONLY — NO
NEW LOGIC/FEATURES/HACKS (components required for the correct operation of current features
MUST be added, verbatim-grounded) · ACCURACY OVER MODERNITY · COORDINATE VIA WORKLOG.MD ·
RESPOND IN ENGLISH ONLY · RE-FETCH origin/main BEFORE OPENING ANY PR · REGENERATE THE
GENERATED TABLES AFTER EVERY FAMILY MERGE · RE-EMBED THE ROOM GLB FROM THE TREE UNDER TEST
BEFORE ANY CUTSCENE RUNTIME CLAIM.
