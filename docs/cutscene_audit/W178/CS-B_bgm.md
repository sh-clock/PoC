# CS-B — Cutscene BGM / Music Audit (REPORT ONLY, no files modified)

Scope: the 23 decomp driver files / 44 DMS drivers of the cutscene display path, the decomp BGM
engine (`bgm_utils.c`, `bgm_update.c`, `song_control.c`, `sd_call.c`), and the port
(`repos/PoC`: `tools/driver_semantics.json`, `tools/cutscene_audio_table.json`,
`tools/gen_driver_semantics.py`, `tools/gen_cutscene_audio.py`, `tools/ipd2gltf.py`,
`tools/glb_dms_embed.py`, `src/sh1_bgm.c`, `src/sh1_audio.c`, `src/sh1_dms.c`, `src/sh1_main.c`).

User-reported bug: "Missing or overlapping background music" in cutscenes.
Prior-audit claim verified: "the extractor's newSongs family carries only ONE row (LAST3)" — TRUE
(`driver_semantics.json` `counts`, `newSongs` total = 1) but **misleading**: `Bgm_NewSongPlay` has
exactly ONE call site in the entire decomp; the "many BgmCmd_* sites" are `Bgm_CrossfadeToTrack`
calls that ride the **separate `crossfades` family (9 rows + 1 chain row)**. The real gaps are
elsewhere (Section C).

---

## (A) Decomp BGM site table — every music call in the 23 driver files

Methods: `rg 'BgmCmd_|Bgm_|Sd_Ambience|SD_Call\(1[6-9]\)|SD_Call\(2[0-3]\)|bgmStatusFlags'`
over all 23 files; every site below was read with ≥25 lines of context. **12 of the 23 files carry
no BGM-related call whatsoever** (engine keeps the map track): `map1_s03.c` (UFO1),
`map2_s01_2.c` (CHRC), `map3_s00_2.c` (HP1F03), `map3_s02_2.c` (DWSTWY), `map3_s04_2.c` (HSPTL3),
`map4_s01_2.c` (AQRM/AQSH1/SQSU), `map4_s04_2.c` (HSPTL4/HSPTL5), `map4_s05.c` (UFO2),
`map5_s02_2.c` (POOL1), `map6_s00.c` (RSU), `map6_s01_2.c` (SIP/UFO4), `map7_s00_2.c` (HSPTL6).
Of the 44 DMS drivers, only these driver functions issue BGM track commands: CAFE, CAFE2, GARAGE1,
AMUSE2/AMUSE2B (one fn), NURSE1 (both overlays), ENDAA/ENDAB (one fn), ENDBA/ENDBB (one fn), LAST3,
plus the map7_s03 finale master chain (shared across the LAST12/LAST3/LAST4/LAST5/END* family) and
three non-DMS events in driver files (UFO ending pt.2, UFO aftermath, post-credits). All remaining
drivers — OPEN, LOCKER, UFO1-4, CHRC, HP1F03, DWSTWY, HSPTL2-6, AQRM, AQSH1, SQSU, POOL1, RSU, SIP,
DRIVR (both), NURSE2 (both), HALLWAY, HIDDEN1, KITCHEN1, LOOKAR, PARK, AMUSE1, LAST12's sub-drivers
(`func_800E3F30`/`func_800E4714`), LAST4 (`func_800E62CC`), LAST5 (`func_800E70F0`/`func_800E7380`),
ENDC (`func_800E8D20`) — keep the map's current track (law B3); their only BGM-adjacent sites are
the flag/ambience rows A3.

### A1. Direct track commands (the `crossfades`/`newSongs`-class sites)

| # | File:line | Driver (fn) | Case/step | Call | One-shot / per-tick |
|---|-----------|-------------|-----------|------|---------------------|
| 1 | `src/maps/map0_s01/map0_s01_events.c:185` | CAFE (`MapEvent_CafeCutscene`, loads `CAFE_DMS` :174) | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track9)` | per-tick gate (step held until the crossfade sub-machine completes) |
| 2 | `src/maps/map0_s01/map0_s01_events.c:607` | CAFE2 (`MapEvent_AirScreamerIntroCutscene`, samples FS_BUFFER_11 = CAFE2 DMS :747-758) | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track30)` | per-tick gate |
| 3 | `src/maps/map5_s03/map5_s03_2.c:399` | GARAGE1 (`func_800D1AF8`, loads `GARAGE1_DMS` :340) | case 10 | `Bgm_CrossfadeToTrack(BgmCmd_Track34)` | per-tick gate (DMS playback starts at case 11) |
| 4 | `src/maps/map6_s02/map6_s02_2.c:620` | UFO ending pt.2 (`func_800D0500`, map event [5] `map_events.c:98`; no DMS of its own) | case 0 | `Bgm_CrossfadeToTrack(BgmCmd_Track41)` | per-tick gate |
| 5 | `src/maps/map6_s02/map6_s02_2.c:1797` | UFO ending aftermath (`func_800D32D0`) | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track5)` | per-tick gate (NextFear setup → StatusMenu) |
| 6 | `src/maps/map6_s04/map6_s04_2.c:2779` | AMUSE2/AMUSE2B (`func_800E3EF4`, loads `AMUSE2_DMS` :2754, `AMUSE2B_DMS` :3018) | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track36)` | per-tick gate |
| 7 | `src/maps/map7_s01/map7_s01_2.c:257` | NURSE1 (`func_800D725C`, loads `NURSE1_DMS` :236) | case 0 | `Bgm_SongChange(BgmCmd_Track4)` | ONE-SHOT (sets `g_MapOverlayHdr.bgmCmd`; step++ :258) |
| 8 | `src/maps/map7_s01/map7_s01_2.c:261` | NURSE1 | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track4)` | per-tick gate |
| 9 | `src/maps/map7_s02/map7_s02_2.c:393` | NURSE1@MAP7_S02 (`func_800DA248`, loads `NURSE1_DMS` :373) | case 0 | `Bgm_SongChange(BgmCmd_Track4)` | ONE-SHOT |
| 10 | `src/maps/map7_s02/map7_s02_2.c:397` | NURSE1@MAP7_S02 | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track4)` | per-tick gate |
| 11 | `src/maps/map7_s03/map7_s03_3.c:5365` | finale master chain (`func_800E3390`, loads `LAST12_DMS` :5307; `D_800F4805` state machine) | `D_800F4805` case 6 (fall-through from case 5) | `Bgm_CrossfadeToTrack(BgmCmd_Track40)` | per-tick while state 6 (vial path only: case 5 no-vial does `+= 2` and skips it, :5361) |
| 12 | `src/maps/map7_s03/map7_s03_3.c:6148` | LAST3 (`func_800E514C`; `LAST3_DMS` loaded by `func_800E4714` case 29 :6084) | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track29)` | per-tick gate |
| 13 | `src/maps/map7_s03/map7_s03_3.c:6262` | LAST3 | case 21 | `Bgm_NewSongPlay(BgmCmd_Track40)` | ONE-SHOT (`SysWork_StateStepIncrement(0)` :6263) — the ONLY `Bgm_NewSongPlay` call in the whole decomp |
| 14 | `src/maps/map7_s03/map7_s03_3.c:7276` | ENDAA/ENDAB (`func_800E787C`, loads `ENDAB_DMS` :7289) | case 0 | `Bgm_CrossfadeToTrack(BgmCmd_Track35)` | per-tick gate |
| 15 | `src/maps/map7_s03/map7_s03_3.c:7683` | ENDBA/ENDBB (`func_800E86BC`, loads `ENDBB_DMS` :7690) | case 0 | `Bgm_CrossfadeToTrack(BgmCmd_Track35)` | per-tick gate |
| 16 | `src/maps/map7_s03/map7_s03_3.c:8368` | post-credits NextFear (`func_800E9C28`, MAP_EVENTS[6], `map_events.c:56-63`; not a DMS driver) | case 1 | `Bgm_CrossfadeToTrack(BgmCmd_Track5)` | per-tick gate |

### A2. Raw SD-task fade/stop sites (BGM-affecting, no `Bgm_*` wrapper)

| # | File:line | Context | Call | Meaning |
|---|-----------|---------|------|---------|
| 17 | `src/maps/map0_s00/map0_s00_2.c:1179` | `func_800DBE00` (map0_s00 event [32] `map_events.c:303-312`, the alley-nightmare aftermath) | `SD_Call(22)` | BGM fast fade-out to silence (0.75/s) at the opening sequence's end |
| 18 | `src/maps/map0_s01/map0_s01_events.c:459` | `MapEvent_CafeCutscene` default clause (cutscene END) | `SD_Call(23)` | BGM slow fade-out (1.5/s) of the cutscene Track9 at CAFE's end |

### A3. BGM status-flag and ambience sites (mute/pause/ambience — per-tick)

| # | File:line | Context | Call | Note |
|---|-----------|---------|------|------|
| 19 | `src/maps/map1_s01/map1_s01.c:185` | `func_800D7308` (piano first-examine cutscene; NOT the LOCKER driver) | `bgmStatusFlags \|= BgmStatusFlag_ApplyMute` per-tick | mutes the first-track layer (slot 8 ducking, `bgm_update.c:193-195`) |
| 20 | `src/maps/map1_s01/map1_s01.c:359` | `MapEvent_PianoPuzzleInteract` (medallion-drop cutscene; NOT LOCKER) | same, per-tick | LOCKER's own driver `func_800D87C0` (`LOCKER_DMS` :840) has NO BGM call |
| 21 | `src/maps/map5_s01/map5_s01.c:726,733,739,757` | `func_800EBF70` (UFO-summon puzzle event; NOT the UFO3 driver `func_800EC42C` :831) | `bgmStatusFlags \|= BgmStatusFlag_Pause` per-tick (steps 3-6) | Pause pauses world updates (`game_sys_states.c:136/:148`), not audio |
| 22 | `src/maps/map6_s02/map6_s02_2.c:612` | `func_800D0500` (UFO ending pt.2) | `bgmStatusFlags \|= BgmStatusFlag_Pause` per-tick | whole cutscene |
| 23 | `src/maps/map3_s06/map3_s06_2.c:215` | HSPTL2 (`func_800D0C14`) case 7 | `if (Sd_AmbienceControl() == 0) StateStepIncrement` | mid-cutscene ambience swap gate |
| 24 | `src/maps/map3_s06/map3_s06_2.c:354` | HSPTL2 case 32 (cutscene end) | same | ambience transition must finish before the exit |

Zero-FP check: the only `Bgm_*` callers in the entire decomp outside the BGM engine itself are the
17 sites of A1/A2 columns plus `game_sys_states.c:636` (`Bgm_SongChange(g_MapEventData->mapIdx)`,
the generic map-event song change, not a driver site). `Event_BgmCmdExecute` / `sd_setvol` /
`BgmPlay`-family names do **not exist** in this codebase (rg over `repos/decomp/src`: 0 hits).

---

## (B) The engine law — dispatcher semantics, fade/stop, cutscene interplay

### B1. The command surface (all defined in `src/bodyprog/events/bgm_utils.c` + `bgm_update.c`)

* `Bgm_NewSongPlay(bgmIdx)` — `bgm_utils.c:14-22`. Guard `Sd_ActiveBgmCheck`
  (`song_control.c:91-104`: false for `UpdateLayers`/`UpdateTrack`, else `g_GameWork.bgmIdx != bgmIdx`):
  if the target is already active → **no-op** (no restart). Else `Sd_BgmSet(bgmIdx)` — the
  IMMEDIATE hard switch (`song_control.c:106-120`: sets `g_GameWork.bgmIdx` +
  `SD_Call(g_BgmTaskLoad[bgmIdx])` = KDT+VAB load task). No fade, no step advance.
* `Bgm_CrossfadeToTrack(bgmIdx)` — `bgm_utils.c:24-65`. A 4-state sub-machine on
  `g_SysWork.sysStateSteps[1]` (guarded by XA-streaming/file-queue idle, :26-29):
  * sub 0: target already active → jump straight to sub 3 (music unchanged);
  * sub 0→1: `bgmStatusFlags |= BgmStatusFlag_RequestMute` (per-frame flag; see B3);
  * sub 1→2: RequestMute again + `SD_Call(23)` = `bgmFadeSpeed = 2` (`sd_call.c:238-241`);
  * sub 2: hold RequestMute until `Sd_MidiChannelTaskGet() == 0` (old song fully faded/stopped),
    then `Sd_BgmSet(bgmIdx)` — the new track starts;
  * sub 3: `SysWork_StateStepIncrement(0)` — **advances the MAIN cutscene step** and resets the
    whole sub-step block (`include/bodyprog/game.h:448-465` zeroes `sysStateSteps[1..2]`).
  ⇒ **the crossfade is an audio gate**: the cutscene step does not advance until old→new completes.
* `Bgm_CrossfadeToSilence()` — `bgm_utils.c:67-70` = crossfade to `BgmCmd_UpdateLayers` (fade out,
  nothing starts). `Bgm_SongStop()` — :72-97 (`SD_Call(18)` = stop task, wait idle).
  `Bgm_SongFadeOut(useSlowFade)` — :99-130 (`SD_Call(22)` fast / `SD_Call(23)` slow, wait idle).
* `Bgm_SongChange(bgmIdx)` — `bgm_update.c:361-367`: only writes `g_MapOverlayHdr.bgmCmd` (sticky).
  Consumed by `Sd_BgmControl()` (`song_control.c:46-89`) which runs at the **load/boot transition**
  (`game_boot.c:168`): if `bgmCmd` differs from active → `SD_Call(18)` stop + mute layers → wait
  MIDI-idle → `Sd_BgmSet(bgmCmd)`. The per-map `bgmEvent` (`Bgm_Update`, B3) re-decides `bgmCmd`
  on room loads.

### B2. THE OVERLAP LAW (decomp)

**A track change never mixes two audible songs.** Every path is stop/fade-old-first:
crossfade = mute-all-layers + `SD_Call(23)` 1.5/s master ramp (`sd_call.c:1740-1763` consumer;
2/40 per 30 Hz tick) → wait `Sd_MidiChannelTaskGet()==0` → `Sd_BgmSet` (new track from t=0).
`Sd_BgmControl` (map loads) = `SD_Call(18)` (task 8: −Q7(1/32)/update = 3.0/s ramp, `sd_call.c:739-755`)
→ wait idle → set new. `Bgm_NewSongPlay` is the one hard cut (no fade) but still a single
`g_GameWork.bgmIdx` — the SPU seq is re-pointed, not layered. The only "overlap" is the old
sequence's inaudible 0-volume tail during the ~0.3 s KDT/VAB load.

### B3. Cutscene ↔ BGM interplay (the `D_800F4805` / flags / KDT system)

* **The map BGM keeps running during cutscenes.** `Bgm_Update(false)` is called UNCONDITIONALLY
  every frame from `GameState_InGame_Update` (`game_sys_states.c:143`), including while the sys
  state is `SysState_EventCallback` (the cutscene driver dispatcher, `game_sys_states.c:805-814`,
  calls the map event fn per tick). `Bgm_Update` (`bgm_update.c:40-52`) runs the per-map
  `bgmEvent` (the `src/maps/common/bgm/bgm_*.c` KDT/layer system: `Bgm_SongChange` +
  `Bgm_LayersUpdate`), which keeps fading the **current** track's 8 layer volumes
  (`bgmLayerVolumes[]` → `Sd_MidiChannelsVolumeSet`, `bgm_update.c:119-352`). So during a
  cutscene the map layer system layers whichever track is current — including a cutscene-issued
  track.
* **Cutscenes do NOT auto-stop the map BGM.** Nothing in the cutscene start path
  (`SysFlag_CutsceneActive` is set at each driver's case 0 — e.g. `map7_s03_3.c:5303`,
  `map0_s01_events.c:167` — and only drives the border/projection, `cutscene_border.c:164-182`)
  touches the BGM. The music only changes when (a) the driver itself issues a `Bgm_*`/`SD_Call`
  command (Section A), or (b) the cutscene ends in a map/room load (then `Sd_BgmControl` +
  `Sd_AmbienceControl` at `game_boot.c:168/:182` re-decide from the map header `bgmCmd` /
  the map `bgmEvent`).
* **Cutscene-issued tracks persist after the cutscene** (e.g. CAFE's Track9 is faded out by the
  driver's own `SD_Call(23)` at end, `map0_s01_events.c:459`; NURSE1's `Bgm_SongChange(Track4)`
  leaves the map's `bgmCmd = Track4` so the map keeps Track4 afterwards; the UFO aftermath
  crossfades Track5 into the save/NextFear menu).
* **`D_800F4805`** (`include/maps/map7/map7_s03.h:404`) is map7_s03's finale-chain state (u8).
  The master `func_800E3390` (`map7_s03_3.c:5256-5532`) switches on it and chains
  LAST12 → (`func_800E3F30` bad-end branch | `func_800E4714`) → `func_800E514C` (vial, LAST3) |
  `func_800E70F0` (no-vial, LAST5); its **case 6 carries the Track40 crossfade** (:5365), reached
  on the vial path after the ENDAA/ENDBA hand-off. The sub-drivers run their own
  `sysStateSteps[0]` graphs. `D_800F4806` (:406) selects between the two resident DMS buffers.
* **Per-frame flag reset**: `g_SysWork.bgmStatusFlags = BgmStatusFlag_None` at the TOP of every
  frame (`game_main.c:196`) — `RequestMute`/`ApplyMute` are one-frame flags, which is exactly why
  the per-tick re-issue of `Bgm_CrossfadeToTrack` in the gating case is mandatory.
* **Ambience** is a separate stream (`ambienceIdx`, `Sd_AmbienceControl` `song_control.c:145-199`):
  it continues through cutscenes unless a driver swaps it (HSPTL2, sites #23-24).
* Map-entry law for the finale map (ER2): `Map_FinalBossBgmSongChange` (`bgm_ER2.c:46-49`) sets
  `bgmCmd = Track40` (vial) / `Track35` (no-vial) — the ending cutscenes then crossfade from there.

---

## (C) Port extraction census + gap table

### C1. What IS extracted (verified by loading `tools/driver_semantics.json` in python3)

* `newSongs` family: **1 row total** — LAST3 `{step 21, law bgmNewSong, BgmCmd_Track40,
  cite map7_s03_3.c:6262 (func_800E514C, case 21)}`.
* `crossfades` family: **9 rows** — AMUSE2 (step 1, Track36), CAFE (1, Track9), CAFE2 (1, Track30),
  ENDAA (0, Track35), ENDBA (0, Track35), GARAGE1 (10, Track34), LAST3 (1, Track29),
  NURSE1 (1, Track4) ×2 overlays (map7_s01 `func_800D725C` + map7_s02 `func_800DA248`).
* `chain.crossfades`: **1 row** — `{machine func_800E3390, step 6, BgmCmd_Track40, cite
  map7_s03_3.c:5365}` attached to all 9 map7_s03 drivers (`counts.chainOverlays = ["MAP7_S03"]`).
* `audioGates`: 9 rows — all `Sd_AudioStreamingCheck` XA-dialogue gates (AMUSE2 s43, ENDAA s13,
  LAST12 s17/18, LAST3 s31/32/36, NURSE2 s14 ×2). **Not BGM.**
* Runtime table `tools/cutscene_audio_table.json` (47 programs): per-cutscene armed `bgm.track`
  + `crossfades[]` rows (mirrors the semantics families; LAST12 additionally carries the chain
  row) + `bed[]`/`events[]`; `tools/ipd2gltf.py:4182-4219` resolves a `bgm` payload for every
  crossfade row whose target ≠ the armed track; `tools/glb_dms_embed.py:835-844` mirrors
  crossfades/newSongs into the per-DMS GLB embed; `tools/gen_cutscene_drivers.py:850-860`
  compiles them into `k_semCCross` (`src/sh1_dms_dr_tab.h:5198-5208`, exactly 9 rows).
* CAFE's `SD_Call(23)` end fade is extracted as a generic `sfxCalls` row
  `{sfxId 23, step -1, default clause}` and fires at the walk END through the task map
  (`sh1_dms.c:5751-5765` → `sh1_audio.c:3629-3634`).

### C2. Gap table — decomp sites with NO extracted row (each verified against the raw JSON)

| # | Decomp site (cite) | Driver/fn | Cmd | Why missing | Verified absent by |
|---|--------------------|-----------|-----|-------------|--------------------|
| G1 | `map6_s02_2.c:620` | UFO ending pt.2 `func_800D0500` | `Bgm_CrossfadeToTrack(BgmCmd_Track41)` | `room_cutscene_table.json` MAP6_S02 lists UFO5.DMS with driver `func_800CFC34` ONLY; `func_800D0500` (map event [5]) is never swept | `"Track41"` = 0 hits, `"func_800D0500"` = 0 hits in `driver_semantics.json`; UFO5 `crossfades=[]`, armed `Track21` |
| G2 | `map6_s02_2.c:1797` | UFO aftermath `func_800D32D0` | `Bgm_CrossfadeToTrack(BgmCmd_Track5)` | same — fn not in any driver row | `"Track5"` = 0 hits, `"func_800D32D0"` = 0 hits |
| G3 | `map7_s03_3.c:8368` | post-credits `func_800E9C28` | `Bgm_CrossfadeToTrack(BgmCmd_Track5)` | MAP_EVENTS[6] callback, not a DMS driver; recorded only as a data-only census NOTE on ENDC (`gen_cutscene_audio.py:405-421`) | `func_800E9C28` = 0 hits; ENDC `crossfades=[]`; note text present in table |
| G4 | `map7_s01_2.c:257`, `map7_s02_2.c:393` | NURSE1 (both overlays) | `Bgm_SongChange(BgmCmd_Track4)` (case 0) | no `songChanges` family — `CALL_PATTERNS` (`gen_driver_semantics.py:197-202`) match only `Bgm_CrossfadeToTrack`/`Bgm_NewSongPlay` | `"SongChange"` = 0 hits; NURSE1 `crossfades` = the two case-1 rows only. (The target Track4 IS captured as the armed `bgm.track`, so in-cutscene music is right — the row loss is the post-cutscene map `bgmCmd` write.) |
| G5 | `map0_s00_2.c:1179` | opening-alley aftermath `func_800DBE00` | `SD_Call(22)` (BGM fade-out at the opening's end) | fn is a map event (event [32]), not the OPEN driver; OPEN `sfxCalls=[]` | `"func_800DBE00"` = 0 hits; OPEN row carries no such sfx |
| G6 | `map7_s03_3.c:5365` | finale master `func_800E3390` case 6 | `Bgm_CrossfadeToTrack(BgmCmd_Track40)` | extracted into `chain.crossfades` + the LAST12 audio row (payload resolved by ipd2gltf since Track40 ≠ armed Track35) but **never compiled into the walk's fire surface**: `k_semCCross` and the GLB DMS embed mirror only the per-driver `crossfades`/`newSongs` families (`glb_dms_embed.py:835-844`, `gen_cutscene_drivers.py:850-860`); LAST12's own per-driver `crossfades=[]` | LAST12 `crossfades=[]`/`newSongs=[]` in semantics; `k_semCCross` has no Track40@step6 row; LAST12 `chain.crossfades` = the row |
| G7 | `map1_s01.c:185/:359`, `map5_s01.c:726-757`, `map6_s02_2.c:612` | piano / UFO-puzzle / UFO-ending events | `BgmStatusFlag_ApplyMute` / `_Pause` per-tick | no `bgmStatusFlags` family at all | `"ApplyMute"`, `"RequestMute"`, `"BgmStatusFlag"` = 0 hits. (Sites #19-22 are non-DMS events in driver files; Pause does not silence audio — low impact; ApplyMute mutes the first-track layer during those two piano cutscenes.) |
| G8 | `map3_s06_2.c:215/:354` | HSPTL2 | `Sd_AmbienceControl()` gates | captured only as `stepInc` guard text (`"if (Sd_AmbienceControl() == 0) {"` — HSPTL2 `stepInc[4]/[13]`); no ambience-index semantics extracted | HSPTL2 has no ambience family; guards ride verbatim |

### C3. The UpdateTrack programs (data present, music absent)

8 of the 47 programs arm `BgmCmd_UpdateTrack` — DRIVR@MAP7_S01, DRIVR@MAP7_S02, HALLWAY, HIDDEN1,
KITCHEN1, POOL1, SIP, UFO4 (`cutscene_audio_table.json`, verified). `ipd2gltf.py:4163-4164` emits
**no** `bgm` block for them, and `sh1_audio_cutscene_arm` stops the room program
(`sh1_audio.c:4753-4755`) then arms nothing (`sh1_bgm_parse` returns 0 with no `bgm` node,
`sh1_bgm.c` parse prologue) ⇒ **silence**, where the engine **continues the map's current track**
(law B3). This is the largest "missing BGM" family in the port.

---

## (D) Port runtime analysis — does the port implement the fade/stop law? Can two tracks overlap?

### D1. The law is implemented and matches the decomp

* `sh1_audio_bgm_track_switch` (`sh1_audio.c:3693-3714`): already-active branch (cur == target →
  no fire, = `Sd_ActiveBgmCheck` false, `bgm_utils.c:34-38`), missing-payload → trace-only fire,
  else law 1 `sh1_bgm_new_song_now()` / law 0 `sh1_bgm_crossfade_begin()`.
* `sh1_bgm_crossfade_begin` (`sh1_bgm.c:1327-1362`): arms the stop ramp from the CURRENT master at
  **1.5/s** (`g_bgmStopRate=1.5`, = SD_Call(23)'s 2/40×30 Hz) and latches `g_bgmCrossPending`.
* `sh1_bgm_tick` (`sh1_bgm.c:753-783`): the ramp runs to zero, THEN `bgm_pending_swap()` +
  `sh1_bgm_start()` — the pending song starts at the fade's zero (the `Sd_BgmSet` moment).
  The port explicitly documents the one divergence: the engine's inaudible 0-volume tail/load
  overlap is collapsed (`sh1_bgm.c:756-763`) — no audible overlap.
* `sh1_bgm_new_song_now` (`sh1_bgm.c:1364-1375`): immediate swap, no fade (= `Bgm_NewSongPlay`).
* `sh1_bgm_stop` / `sh1_bgm_stop_task_add` (3.0/s = task 8 law, `sh1_bgm.c:938-966/:1028-1035`),
  `sh1_bgm_fade_to_silence` (SD 23, 1.5/s, :984-1006), `sh1_bgm_fade_to_silence_speed1`
  (SD 22, 0.75/s, :1050-1069) — all rates match `sd_call.c:739-766/:1740-1763`.
* The walk fires rows ONCE per step entry (`sem_enter_step`'s `semEntered[]` latch,
  `sh1_dms.c:5250-5252`), matching the engine's sub-machine timing with a nominal 4/30 s pacing
  hold (`sh1_dms.c:7032-7048`; the engine gates on MIDI-idle instead — a small timing divergence,
  the audio crossfade itself completes on its own clock).
* Payload staging is EAGER at the cutscene arm (`sh1_audio.c:4818-4845`) into ONE pending slot;
  a second payload per cutscene is loud-rejected (`sh1_bgm.c:1275-1281`). Current data never needs
  two payloads (LAST3's step-1 row targets the armed track → already-active, no payload).
* Stale-pending lifecycle fixed (`sh1_bgm_free`, `sh1_bgm.c:1762-1787`).

### D2. Can two tracks play at once in the port? (the "overlapping BGM" report)

Within `sh1_bgm` — **no**: one current song + one pending, exclusive swap (`bgm_pending_swap` →
`bgm_all_off`), stop-ramp-then-start, and the room restore re-parses + `sh1_bgm_start()`
(`sh1_main.c:279-293`) which flushes the old session synchronously. The known overlap families
were already fixed and are documented in the port:
* **W108** (the owner's "one track used in the NEXT cutscene playing together"): the arm refusal
  used to leave the PREVIOUS cutscene's program sounding through the next scene
  (`sh1_main.c:730-740`); now every refusal surface restores the room program
  (`sh1_main.c:312-330`, `:740`).
* **W109** (the owner's "two overlapped tracks" during OPEN): the fresh-boot layer law — the old
  player fired Track3's full arrangement during OPEN; the engine keeps only layer 1 armed
  (`sh1_bgm.c:406-437`); now modeled via per-cutscene `layerFlags`.
Residual overlap-shaped risks checked and found safe: mid-cutscene re-entry (scrub-back re-arm
replaces the program synchronously, `sh1_main.c:312-330`), the twin NURSE1 rows (deduped on
`(fnGroup, step)`, `sh1_dms.c:2274-2277`; `k_semCCross` carries one Track4 row), the crossfade
pacing gate (holds the step, does not re-fire the row).

### D3. Where the port's BGM still diverges from the engine (the "missing" family)

1. **UpdateTrack cutscenes are silent** (C3) — 7 drivers / 8 programs; engine keeps the map track.
2. **UFO ending has no ending music** (G1/G2): the port's UFO5 program plays the map Track21 for
   the rooftop segment and never switches to Track41; the aftermath Track5 never fires.
3. **Vial-path finale hand-off never fires** (G6): LAST12's staged Track40 payload is never
   swapped in (no walk row). No-vial default is unaffected (Track35 armed = correct).
4. **Post-credits Track5** (G3) missing (data-only note).
5. **Front-load divergence** (by design, the "never-mid-cutscene" arm law): the port arms the
   cutscene's target track at t=0, so the map track the engine plays during the pre-gate steps is
   lost — audible for GARAGE1 (cases 0-9 = the vial-examine messages play over Track34 instead of
   the map Track7; the table's own source note admits "fired BEFORE the DMS playback starts"),
   and briefly for AMUSE2/NURSE1/CAFE2/LAST3/ENDAA/ENDBA (case 0 only).
6. **OPEN end**: hard room-program restore instead of the engine's `SD_Call(22)` 0.75/s fade (G5);
   CAFE's end fade IS ported (the step -1 sfxCalls row).
7. **NURSE1's `Bgm_SongChange`** (G4): the post-cutscene map keeps Track4 in the engine; the port
   restores the room program's default.
8. **Ambience continuation**: the arm stops the room bed and many cutscenes carry `bed=0`
   (DWSTWY, ENDBB, HALLWAY, HIDDEN1, LAST12, LAST5, LOOKAR, PARK, NURSE1 ×2 …) while the engine's
   `ambienceIdx` keeps looping (the table's own notes: "Ambience idx 37 continues", "Ambience 33
   continues") — the ambient bed drops out during those cutscenes. HSPTL2's mid-cutscene ambience
   swap (G8) is likewise unmodeled.

---

## (E) Ranked fix list (extractor rows / tools needed; NO changes made in this audit)

1. **P1 — UFO ending music (G1, G2).** Add the UFO-ending fns to the sweep:
   `tools/room_cutscene_table.json` MAP6_S02 → `UFO5.DMS` driver
   `map6_s02_2.c:func_800CFC34 + map6_s02_2.c:func_800D0500` (the LAST5 "fnA + fnB" precedent,
   with `driverSteps` ranges so the ending segment's rows attribute to the UFO5 entry), or add a
   dedicated `UFO5END` row. Regenerate: `gen_driver_semantics.py` (new crossfade row
   `{step 0, fnGroup <fn2>, law 0, bgm BgmCmd_Track41, cite map6_s02_2.c:620}`) →
   `gen_cutscene_audio.py` (UFO5 crossfades row; ipd2gltf then resolves the Track41 payload since
   armed ≠ Track41) → `gen_cutscene_drivers.py`/`glb_dms_embed.py`. The aftermath `func_800D32D0`
   Track5 (and `func_800E9C28` Track5, G3) need either fn-inclusion or an END-of-chain hand-off
   row (same class as the ENDC census note, but fired at the walk END before the room restore).
2. **P2 — UpdateTrack silence (C3).** Either (a) resolve the effective map track per cutscene in
   `gen_cutscene_audio.py` (the W109 contextual-survey already does this for NURSE2: "the NURSE1
   crossfade persists" → Track4) and emit it as the armed `bgm.track`; or (b) change the arm law
   in `sh1_audio.c:4753-4755`: when the armed program has no `bgm` block (UpdateTrack), do NOT
   `sh1_bgm_stop()` — keep the room song sounding (the engine's law B3). (b) also fixes the
   ambient-bed drop for `bed=0` cutscenes if the room bed is likewise kept.
3. **P3 — vial-path finale Track40 (G6).** Compile `chain.crossfades` into the walk's fire
   surface: `gen_cutscene_drivers.py` (rows["cross"] += the chain rows, keyed to the chain
   machine's fnGroup) and `glb_dms_embed.py:835-844` (same), or a walk-stage fire when the chain
   master reaches state 6. The payload is already staged (ipd2gltf resolves it for LAST12).
4. **P4 — NURSE1 SongChange (G4).** Add a `songChanges` family: pattern
   `\bBgm_SongChange\(\s*([\w]+)\s*\)` in `gen_driver_semantics.py` `CALL_PATTERNS` (near :197),
   rows `{step, fnGroup, bgm, cite}`; feed a post-cutscene room-restore override in the runtime
   (restore Track4 instead of the map default after NURSE1/NURSE2 on map7_s01/s02).
5. **P5 — OPEN end fade (G5).** Attribute `func_800DBE00`'s `SD_Call(22)` as an END fade row
   (CAFE's step -1 sfxCalls precedent — add a default-clause sfxCalls row for the OPEN walk end),
   or a runtime rule: cutscenes whose engine exit carries SD 22/23 fade the song before the room
   restore.
6. **P6 — ambience continuation (G8 + D3.8).** Emit the continuing ambience as a bed row in
   `gen_cutscene_audio.py` (the notes already record "Ambience idx N continues"), and model
   HSPTL2's `Sd_AmbienceControl` gates as an ambience-swap row family.
7. **P7 (data hygiene) — `BgmStatusFlag` families (G7).** Add extractor patterns for
   `bgmStatusFlags |= BgmStatusFlag_ApplyMute/_Pause` (per-tick, pre-switch) so the two piano
   cutscenes' first-track muting and the UFO events' Pause are at least census-recorded; low
   audible impact.

### Verification commands used (reproducible)

```
rg -n "BgmCmd_|Bgm_|Sd_Ambience|SD_Call\(2[23]\)|bgmStatusFlags" repos/decomp/src/maps  # Section A
python3 - <<'EOF'   # Section C counts + gap proofs
import json
d=json.load(open('repos/PoC/tools/driver_semantics.json'))
raw=open('repos/PoC/tools/driver_semantics.json').read()
print(sum(len(v['newSongs']) for v in d['drivers'].values()))          # 1
print(sum(len(v['crossfades']) for v in d['drivers'].values()))       # 9
for s in ('Track41','BgmCmd_Track5','SongChange','func_800D0500','func_800D32D0',
          'func_800E9C28','func_800DBE00','ApplyMute','BgmStatusFlag'):  # all 0 except noted
    print(s, raw.count(s))
EOF
```

— END OF REPORT —
