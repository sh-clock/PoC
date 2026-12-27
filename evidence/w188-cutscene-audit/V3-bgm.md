# V3 (W188 second-opinion wave) — BGM restore-law claims re-verification

Agent: V3 (verification only; repos untouched, nothing committed). PoC HEAD b76ce38a; decomp at current
HEAD. Every fact re-derived from source with my own eyes; file:line cited per fact.
Runtime spot-checks: `bgm_crossfade_test.py` ALL PASS on this box (ROOMS=../fixtures) — the 12
crossfade rows + the compiled `k_semCCross` census re-confirmed live; a GARAGE1/ENDC E2E walk was
not run (no boot-room GLB corpus in the repo), but the runtime GLB embeds for GARAGE1's room
(ER0200), ENDC's room (ER03FD), NURSE1's room (ERFBFC), ENDAA/ENDBA's room (ER02FC) and OPEN's
room (THRFF03) were inspected directly (fixtures + /tmp/w183_f34) — the ownership verdicts below
come from the GLB embeds, the strongest available runtime data.

VERDICTS (one line each — details below):
- CLAIM-F1: **PARTIAL** — the mechanism claims (only-caller, no-BGM-command-at-end, the PoC's
  owned&&!sticky stop+re-parse+restart) are all TRUE; the *audible* engine reference ("the cutscene's
  final track keeps SOUNDING past the end") is FALSE for GARAGE1, CAFE2 and UFO5 (the per-tick
  UpdateTrack layer law mutes/stops the kept track at/after the end) and TRUE for AMUSE2.
- CLAIM-F4: **PARTIAL** — engine law TRUE, PoC arm-time stop TRUE, but 4 of the 13 listed programs
  are NOT bed=0 (KITCHEN1/SIP/POOL1/DRIVR carry one-shot spot rows), and for most listed programs the
  PoC's room carries no modeled bed at all (nothing to drop); the audible drop is real for LOOKAR
  (carousel hum 1615/1616) and conditionally PARK.
- CLAIM-F2: **TRUE** — the post-credits Track5 crossfade exists in the engine (map7_s03_3.c:8368),
  and the PoC has no runtime row for it (census note only; the one Track5 row is UFO5's own fnGroup-2).
- CLAIM-F3: **TRUE (with one wording correction)** — the OPEN aftermath SD_Call(22) 0.75/s fade is
  real and unattributed (no sfxId-22 row anywhere); the unused twin exists and is wired into the
  dispatch; the PoC's OPEN end does hard-restart Track3 (t=0) — confirmed via the GLB embed
  (OPEN carries bgm.src.kdt "B.KDT" → owned class), NOT via the table JSON (which hides src).

---

## CLAIM-F1 — the owned-class cutscene END restores the room's track instead of keeping the cutscene's final track

### F1(a) The engine's cutscene end runs NO BGM command — TRUE

**game_sys_states.c:805-814** (quoted verbatim):
```c
void SysState_EventCallback_Update(void) // 0x8003A3C8
{
    if (g_MapEventData->transitionFlags != AreaTransitionFlag_None)
    {
        Savegame_EventFlagSetAlt(g_MapEventData->completeFlag);
    }

    g_DeltaTime = g_DeltaTimeCpy;
    g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]();
}
```
The END transition lives in each driver's default. Verified defaults:

- **GARAGE1** (func_800D1AF8, map5_s03_2.c:566-587):
```c
        default:
            Player_ControlUnfreeze(false);
            SysWork_StateSetNext(SysState_Gameplay);
            vcReturnPreAutoCamWork(true);
            Savegame_EventFlagSet(EventFlag_M5S03_KaufmannHasMotorcycleVial);   // :573
            Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false);
            g_Cutscene_Timer = NO_VALUE;
            LensFlare_LensFlareEnable();
            Game_FlashlightAttribsSet();
            g_SysWork.lightIntensity = Q12(1.0f);
            SD_Call(19);                       // :584 — XA STOP ONLY
            Player_WeaponAttackRestore();
            func_8003D01C();
            break;
```
  SD_Call(19) = `Sd_XaAudioStopTaskAdd()` ONLY — SD_BranchCTRL case 19 (sd_call.c:228-230); the
  all-sfx+BGM-stop path is cases 20/21 *falling into* 19; a bare 19 does no BGM stop.
- **CAFE2** (MapEvent_AirScreamerIntroCutscene, map0_s01_events.c:735-742): default =
  `Player_ControlUnfreeze(false); SysWork_StateSetNext(SysState_Gameplay); Player_FallBackward();
  sysFlags clears;` — NO sound call at all.
- **ENDAA** (func_800E787C, map7_s03_3.c:7590-7600): default = `D_800F4805++; Player_ControlUnfreeze;
  SysWork_StateSetNext(SysState_Gameplay); func_800E9490(...)` — NO BGM command.

**"Sd_BgmControl's only caller is game_boot.c:168" — TRUE.** Grep over the whole decomp src/:
exactly 2 hits — the definition (song_control.c:46) and the one call (game_boot.c:168, the room LOAD
transition step 9 of GameBoot). Sd_BgmSet's other callers are Bgm_NewSongPlay/Bgm_CrossfadeToTrack
(bgm_utils.c:21/:56 — driver-side, in-cutscene); Bgm_SongChange only writes the sticky
`g_MapOverlayHdr.bgmCmd` (bgm_update.c:361-367) consumed at the NEXT room load.

### F1(b) The PoC's owned && !sticky END = stop + room re-parse + sh1_bgm_start() — TRUE

sh1_main.c:291-349 `cutscene_audio_room_restore_now` (quoted):
```c
            if (sticky)
                sh1_audio_parse_keep_room_bgm(g.json);       /* :321-325 */
            else if (!ownedBgm)
                sh1_audio_parse_keep_song(g.json);           /* :326-330 */
            else
                sh1_audio_parse(g.json);                     /* :331-332 */
            ...
            if (ownedBgm && !sticky) sh1_bgm_start();        /* :340 */
```
The stop of the cutscene song at the END (the disarm, called from the wrapper :390 BEFORE the
restore — the verdicts are read first at :387-388): sh1_audio.c:5144-5166
```c
void sh1_audio_cutscene_disarm(void) {
    if (!g_csArmed) return;
    sh1_audio_bed_stop();                                   /* :5146 */
    if (g_csOwnsBgm && !sh1_audio_cutscene_sticky_active())
        sh1_bgm_stop();   /* :5159-5160 */                   /* the song stop, owned && !sticky */
```
The arm side (the front-load + the ownership verdict): sh1_audio.c:4958-4975
(`g_csOwnsBgm` from the GLB node's `bgm.src.kdt` resolvability) and :5047-5050
(`sh1_bgm_parse(node); sh1_bgm_start();`). GLB-embed spot-checks: ENDAA/ENDBA carry
`bgm.src.kdt="Y.KDT"` (Track35, ER02FC.glb), OPEN carries `bgm.src.kdt="B.KDT"` (Track3,
THRFF03.glb), NURSE1@MAP7_S01 carries `bgm.src.kdt="B2.KDT"` (Track4, ERFBFC.glb) — the owned class
is real at runtime. HALLWAY's node has NO bgm child (src.track=BgmCmd_UpdateTrack — the data-only
class → keep-song, per W178).

### F1(c) GARAGE1 + CAFE2 traced end-to-end — the PoC side as claimed; the ENGINE side NOT as claimed

**The engine's per-tick UpdateTrack law (the piece the claim missed):**
`GameState_InGame_Update` calls `Bgm_Update(false)` UNCONDITIONALLY every tick
(game_sys_states.c:143), including during cutscene states (the state fn runs at :110-130;
bgmStatusFlags are reset EVERY TICK at game_main.c:196, so no stale pause/mute). `Bgm_Update(false)`
(bgm_update.c:40-52) runs the per-map `bgmEvent(false)` = `Map_BgmLayersUpdate` — which NEVER changes
the track (no Bgm_SongChange in the updateSong=false path — the kept song survives as
`g_GameWork.bgmIdx`), but DOES set the channel-layer volumes, and `Bgm_LayersUpdate`'s MuteAll
branch (bgm_update.c:322-328) fires **SD_Call(18)** — the BGM STOP task — once all channel layers
reach 0:

```c
    else if (flagsCpy & BgmFlag_MuteAll)
    {
        if (g_Bgm_ChannelSetProcessState != 3)
        {
            g_Bgm_ChannelSetProcessState = 3;
            SD_Call(18);        /* bgm_update.c:327 */
        }
    }
```

**GARAGE1 (map5_s03, rooms 6-9 of bgm_ER.c):** the garage rooms' layer law (bgm_ER.c:138-165 —
included by map5_s03_2.c:25) is *explicitly written around this cutscene*: it keys on
`g_GameWork.bgmIdx == BgmCmd_Track34` (Track34 exists ONLY here — the sole Track34 reference in the
game), `EventFlag_395` (set at cutscene step 13, map5_s03_2.c:431; cleared at step 27, :505) and
`EventFlag_M5S03_KaufmannHasMotorcycleVial` (set at the END, :573):
- during steps 13-26 (flag 395 set): `Layer2..Layer8 @ Q12(240.0f)` — Track34 channels ON (snap).
- from step 27 (flag 395 cleared, vial not yet set): `Layer1|MuteAll @ Q12(0.1f)` (bgm_ER.c:155-158,
  the default fadeSpeed :50) — Track34's channels fade out over ~10 s across the final dialogue steps.
- at the END tick (vial set at :573, read by the same tick's Bgm_Update at :143):
  `Layer1|MuteAll @ Q12(240.0f)` (bgm_ER.c:144-147) — channels snap to 0 in one tick, then the
  MuteAll branch fires SD_Call(18) → the 3.0/s master stop → **Track34 is STOPPED at the cutscene
  end**. (The ripper's own midCutsceneBgmCommands note records the 395 flip; the vial branch is the
  same law's post-end leg.)
→ The ENGINE's GARAGE1 end is (near-)SILENCE — NOT "Track34 keeps sounding past the end".
→ The PoC's GARAGE1 end (owned && !sticky): disarm stops Track34, restore re-parses the room
  (map5_s03 header.c:42 `.bgmCmd = BgmCmd_Track7`) and `sh1_bgm_start()` → **Track7 from t=0**.
  A REAL audible divergence exists (PoC: Track7 full volume; engine: silence) — but it is NOT the
  "wrong-track kept vs. swapped" shape the claim describes.

**CAFE2 (map0_s01, bgm_THR.c MAP0_S01 branch — included by map0_s01_2.c:27):** the layer law
(bgm_THR.c:110-160) keys on flags: CAFE's end sets EventFlag_49 (map0_s01_events.c:461), CAFE2's
step 21 sets EventFlag_47 (:727, the last content step before the default), AirScreamer not yet
dead:
- during CAFE2 cases 2-20: `bgmFlags = BgmFlag_Layer1` (:150-151) — Track30 channel 1 audible.
- from step 21 (flag 47 set, flag 49 already set): `KeepAlive @ Q12(240.0f)` (:136-142) — ALL
  channel layers snap to 0 → **Track30 is channel-muted to inaudible at the cutscene's final step
  and stays inaudible past the end** (sequence still running, master untouched; no SD_Call(18)
  because KeepAlive ≠ MuteAll).
→ The ENGINE's CAFE2 end is effectively SILENT — NOT "Track30 keeps playing audibly past the end".
→ The PoC's CAFE2 end: stop Track30 + re-parse the room (map0_s01 header.c:44
  `.bgmCmd = BgmCmd_UpdateTrack` — data-only → no static track) → SILENCE.
→ **Both sides are silent at CAFE2's end.** The claim's "worse — the engine KEEPS Track30 where the
  PoC cuts to SILENCE" is wrong: engine ≈ PoC (audibly), the difference is only latent (the engine's
  muted sequence could resume if flags change — AirScreamerDied → Layer1|MuteAll@0.125, flag146 →
  Layer1).

**AMUSE2 (map6_s04, bgm_APU.c:30-48) — the claim HOLDS here:** with `bgmIdx == Track36`, the layer
law keeps `Layer2 @240` (or Layer5/Layer6 by flags 464/465) — channels ON → **Track36 KEEPS SOUNDING
audibly past the end** (no MuteAll in the Track36 branch). PoC: stop Track36 + re-parse (APU static
Track37 per the audio table's room program) + restart → the claimed wrong-swap divergence is real
for AMUSE2.

**UFO5 (map6_s02, bgm_RSU.c:22-70) — the claim fails here too:** with `bgmIdx == Track5` in
GameState_InGame (the default case :65-68): `Layer1|MuteAll @ Q12(3.0f)` → channels to 0 in ~0.33 s
→ the MuteAll branch fires SD_Call(18) → **Track5 is STOPPED within ~a second of InGame ticks
after the UFO5 end** (before/into the transition to the credits/menu). PoC: stop + re-parse
(map6_s02's room program → Track21) + restart → Track21. A divergence exists, but the engine side
is "stopped", not "Track5 keeps playing into the NextFear menu".

**ENDAA/ENDBA (map7_s03, bgm_ER2.c:393-461 Track35 branch):** flag-dependent (582/580/577/591-593/
575/576); several legs are `Layer1|KeepAlive|MuteAll` (e.g. :396, :410, :460) — for endings whose
flags land there, the kept Track35 is muted+stopped by the same per-tick law; other legs keep
layers on (Layer6@240 :404-405). The game also leaves InGame for the credits promptly after the
ending drivers, limiting the law's window. Mixed; not verified per-ending.

### F1(d) Did the claim miss an engine mechanism that changes BGM at the cutscene end? — YES (the layer law), and it does NOT re-issue a track

- A flag-driven map event at the end: none for GARAGE1/CAFE2/AMUSE2/UFO5 (their defaults run no
  Bgm_*/SD_Call(18/22/23); the aftermath cases exist only for OPEN (event [32], SD 22 — F3) and the
  post-credits (func_800E9C28, Track5 — F2)).
- The next room load: yes, a room load runs Sd_BgmControl (game_boot.c:168) + Bgm_SongChange
  (game_sys_states.c:636, SysState_LoadArea — the sticky write at ROOM transitions) — i.e. the
  room's own track returns at room-load surfaces, exactly as the claim's fix note says.
- The room's own per-tick update: `Bgm_Update(false)` → `Map_BgmLayersUpdate` — **never re-issues
  Bgm_SongChange** (only the updateSong=true path, run from Sd_BgmControl at loads, does), so the
  kept song is never REPLACED at the same room... but the layer law MUTES/STOPS it for GARAGE1
  (SD_Call(18) stop), CAFE2 (channels→0), UFO5 (stop), while AMUSE2's law keeps it audible.

### F1 VERDICT: PARTIAL
TRUE: "Sd_BgmControl's only caller is game_boot.c:168"; "the cutscene end runs no BGM command";
"the PoC's owned && !sticky end = stop + room re-parse + sh1_bgm_start() (the room's static track
from t=0)"; "the kept song is never replaced by a room re-decision at the end".
FALSE (the claim's engine-side audible characterization): "the engine KEEPS the cutscene's final BGM
sounding past the end" — refuted for GARAGE1 (per-tick law stops Track34 at the end; it was already
fading from step 27), CAFE2 (Track30 channel-snapped to inaudible at the final step) and UFO5
(Track5 stopped within ~1 s); TRUE only for AMUSE2 (and any room whose layer law keeps channels on).
The PoC-vs-engine divergence at the END is REAL for GARAGE1/AMUSE2 (wrong track sounding) but the
engine reference state must be corrected to "muted/stopped" for GARAGE1/CAFE2/UFO5 — a fix
implemented on the claim's current wording ("keep the cutscene's final track sounding at the end")
would introduce a NEW divergence for GARAGE1 (Track34 sounding where the engine stops it) and
change nothing audibly at CAFE2 (both silent).

---

## CLAIM-F4 — the ambient bed drops for every bed=0 cutscene

### F4(a) The engine's ambience law — TRUE (with the mechanism made precise)

- The ambience BANK re-decides only at loads: game_boot.c:182
  `if (AreaLoad_TransitionFlags() & AreaTransitionFlag_SkipAmbienceUpdate || Sd_AmbienceControl() == 0)`
  → Sd_AmbienceControl (song_control.c:145-188) → Sd_AmbienceSet (:195-199)
  `SD_Call(g_AmbienceTaskLoad[ambienceIdx])` (the task table :38-44) → the VAB load task
  (Sd_VabLoad, sd_call.c:1287+; tasks 170-204 are the "Ambient sounds" family :1313-1321, which
  also sets the room's reverb depth). Plus 5 driver-side gates (map3_s06_2.c:215/:354,
  map2_s02.c:143/:303, map1_s06.c:119) and the warm boot (warm_boot.c:119).
- The audibly-looping ambience = the maps' guarded `Sfx_WithFlagsPlay` rows (the ripper's W95-R5
  "bed" derivation; e.g. APUFFFF's carousel Sfx_Unk1615/1616) re-armed by
  `g_MapOverlayHdr.updateWorldObjects()` which runs EVERY tick from GameState_InGame_Update
  (game_sys_states.c:136-140) — including during cutscenes, because BgmStatusFlag_Pause is only set
  by room loads (game_sys_states.c:655/:1021), the paper map, the BG-texture screens
  (background.c:133/185/228) and a handful of specific driver sites (map7_s01_2.c:1865/1873,
  map6_s02_2.c:612, map1_s02.c:493, map5_s01.c:726-757, map7_s02_2.c:2971/2979, map3_s03.c:324,
  map0_s01_events.c:565, map5_s00.c:769) — NOT by cutscene arms. A keyed-on ambient voice also
  loops by itself until an explicit key-off (the W111 sustain-loop law).
- Engine sites that stop SFX voices: SD_Call(16/17) (Sd_AllSfxStop/Sd_AllSfxWithRRStop key off ALL
  24 voices, sd_call.c:680-698) — exactly ONE call site in all of maps/ (map6_s04_2.c:2338, a
  mid-cutscene step). The 5 Sd_AmbienceControl gates SWAP the ambience bank at loads/gates, not stop
  it. Nothing stops the room ambience at a cutscene start or end.

### F4(b) The PoC's arm-time bed stop — TRUE (quoted)

sh1_audio.c:4970-4975 (inside sh1_audio_cutscene_arm):
```c
    /* stop the ROOM program (bed + song) — the cutscene's own starts;
     * W178: the UpdateTrack class keeps the room SONG (never stopped,
     * never re-parsed below — it keeps sounding on its own tick, the
     * engine's unconditional Bgm_Update law) */
    sh1_audio_bed_stop();
    if (g_csOwnsBgm) sh1_bgm_stop();
```
The stop is UNCONDITIONAL for the bed; the cutscene's own bed rows then arm via `bed_rows_parse`
(:4982). The room bed returns only at the END restore (`sh1_audio_bed_start(bclass)` at
sh1_main.c:335). The W178 fix gated only the SONG stop — the claim's reading is exact.

### F4(c) Which programs have bed=0 — 9 of the 13 listed entries TRUE; 4 WRONG

Full census (tools/cutscene_audio_table.json, all 47 programs): bed=0 programs are exactly
**DWSTWY, ENDBB, HALLWAY, HIDDEN1, HSPTL4, LAST12, LAST5, LOOKAR, NURSE1@MAP7_S01, NURSE1@MAP7_S02,
PARK, SQSU** (12).
The claim's list: HALLWAY ✓, LOOKAR ✓, PARK ✓, HIDDEN1 ✓, LAST12 ✓, LAST5 ✓, ENDBB ✓, DWSTWY ✓,
NURSE1×2 ✓ — but **KITCHEN1 (bed=2: Sfx_Unk1667@0, Sfx_Unk1668@29), SIP (bed=6: the 1604/1605/
1609/1610 swallow rows @24/24.5/97/97.3/157/157.3), POOL1 (bed=2: door open/close 1309/1310),
DRIVR×2 (bed=2 each: the 1656 car-pass cadence repeat-every-12 + 1655)** are NOT bed=0 — they carry
one-shot/periodic SPOT rows (classification "CUTSCENE-ONE-SHOT"), not a continuous bed. The audible
substance (no CONTINUOUS ambience replaces the room's) still holds for those, but "arm NOTHING" is
wrong for them.

### F4(d) The audible consequence — REAL but narrower than claimed

- Engine: yes, the room's ambient sound continues through cutscenes (updateWorldObjects keeps
  firing the guarded rows; e.g. LOOKAR — the ripper's own note on the LOOKAR program: "The carousel
  loops 1616/1615 continue (data note)"; HALLWAY's note: "Ambience idx 38 (task 202) continues.";
  DWSTWY: "Ambience idx 17 (task 182) continues."; KITCHEN1: "Ambience 38 continues.").
- PoC: the room GLB's audio.bed rows (only 81 of 493 rooms carry any — the W95-R5 derivation) arm at
  room boot and are stopped at the cutscene arm; for a bed=0 program nothing sounds until the END
  restore. Cross-check of the listed programs' rooms: **only LOOKAR's room (APUFFFF: carousel
  Sfx_Unk1615/1616) and PARK's room (APU0002: Sfx_Unk1617, conditional on the carousel rotating)
  actually have a modeled bed to drop.** HALLWAY's room ER02FD, DWSTWY's HU0303, ENDBB/LAST12/
  LAST5's ER03FD, HIDDEN1's ER03FE, NURSE1's ERFBFC, KITCHEN1's ER00FE, SIP's ERFF01, POOL1's
  ER0300, DRIVR's ERFEFC — ALL have bed=[] in the ripper's data, i.e. the PoC never models those
  rooms' ambience at all (the "Ambience idx N continues" is a data-only note — the W178 P6 gap).
  For those, the arm's bed_stop is a NO-OP; the divergence vs. the engine is the unmodeled room
  ambience (present through the whole room, not just the cutscene), not an arm-time drop.

### F4 VERDICT: PARTIAL
TRUE: the engine's ambience continues through cutscenes (law + the ripper's own notes); the PoC's
arm stops the room bed unconditionally and nothing re-arms it during a bed=0 cutscene; the room bed
returns only at the END restore; 9 of the 13 listed programs are bed=0.
WRONG/overstated: KITCHEN1, SIP, POOL1 and DRIVR×2 are NOT bed=0 (they arm their own one-shot spot
rows); and for 11 of the 13 listed programs the PoC's room carries NO modeled ambient bed at all,
so nothing audibly "drops" at the arm — the concrete audible drop exists only for LOOKAR
(carousel 1615/1616) and conditionally PARK (1617). The correct defect statement is "the PoC's
room-ambience model is empty for most rooms (W178 P6/G8, data-only), and where a room bed IS
modeled, the arm-time stop kills it for the whole cutscene where the engine keeps it".

---

## CLAIM-F2 — the post-credits Track5 row is missing

### Engine side — TRUE (verified)

map7_s03_3.c:8355-8386, func_800E9C28:
```c
void func_800E9C28(void) // 0x800E9C28
{
    g_Screen_FadeStatus = ScreenFadeState_FadeOutComplete;
    switch (g_SysWork.sysStateSteps[0])
    {
        case 0: ... step++ ...
        case 1:
            Bgm_CrossfadeToTrack(BgmCmd_Track5);          /* :8368 */
            break;
        case 2:
            g_SavegamePtr->isNextFearMode = true;          /* :8372 */
            ... clearGameCount++ ...
            g_SavegamePtr->locationId = SaveLocationId_NextFear;
            SysWork_StateSetNext(SysState_StatusMenu);      /* :8383 */
            break;
    }
}
```
Map event [6] (map7_s03/map_events.c:56-63): `requiredFlag EventFlag_589, Tick trigger,
SysState_EventCallback, eventParam 8 (func_800E9C28)` — the post-credits NextFear handoff (the
credits FMV events [4]/[5] set flags 590→589 first). It crossfades to Track5 (the NextFear menu
music) then hands off to the status menu. Non-DMS map event — not part of any cutscene driver walk.

### PoC side — TRUE (verified at data + compiled-table + note level)

- `driver_semantics.json`: ENDC.crossfades = [] ; the ONLY `BgmCmd_Track5` crossfade row in the
  whole corpus is UFO5's fnGroup-2 row (cite map6_s02_2.c:1797, func_800D32D0 case 1).
- Compiled walk table `sh1_dms_dr_tab.h`: `k_semCCross` row [11] = `{ 1, 2, 0, "BgmCmd_Track5" }`
  (UFO5's fnGroup-2 step-1 row); ENDC's per-driver row (line 6846) assigns `k_semCCross + 5, 0` —
  ZERO crossfade rows for ENDC.
- The census note: gen_cutscene_audio.py:412-428 — "W135-A6: the ending family's honest census note
  — the post-credits Next-Fear row ... is a MAP EVENT driver (MAP_EVENTS[6], requiredFlag
  EventFlag_589 — map7_s03/map_events.c:56-63), NOT a DMS cutscene: no room_cutscene_table row, no
  driver entry, no walkable surface. The row is recorded here (the table's own census) and stays
  data-only in the port." — emitted into ENDC's `notes`.
- ENDC's program is the owned class (bgm.track = BgmCmd_Track35, the same Y.KDT payload family as
  ENDAA/ENDBA) → its END = the F1 owned&&!sticky restore → the room's static Track35 restarts (t=0).
  The engine instead crossfades to Track5 at the post-credits handoff. F2's impact statement
  ("the ENDC walk END leaves Track35 restored where the engine fades to Track5") holds.

### F2 VERDICT: TRUE
The engine row exists (map7_s03_3.c:8368 + map_events.c [6]); the PoC has no runtime row (census
note only; the single Track5 crossfade row is UFO5's own fnGroup-2). The proposed fix class (a
walk-END chain row on ENDC — the LAST3 walk-END chain precedent: driver_semantics'
LAST3 chain row {step -1, fnGroup 0, law 2, Track40} fires at the walk END via
sem_default_crossfade_rows (sh1_dms.c:7220-7234, called from sem_end :7255); the static fallback
k_semCCross[7] = {-1, 0, 0, Track40} carries law 0 — functionally the same crossfade form at the
fire site, only law 1 differs) is coherent.

---

## CLAIM-F3 — the OPEN aftermath fade unattributed

### F3(a) The decomp law — TRUE (verified)

func_800DBE00, map0_s00_2.c:1173-1184 (quoted verbatim):
```c
void func_800DBE00(void) // 0x800DBE00
{
    Sd_SfxStop(Sfx_Unk1359);
    Sd_SfxStop(Sfx_Unk1361);
    Sd_SfxStop(Sfx_Unk1360);

    SD_Call(22);                                        /* :1179 */
    Vibration_Play(VibScriptIdx_ClearAll);

    SysWork_StateSetNext(SysState_Gameplay);
    PLAYER_CHARA().position.vy = Q12(0.0f);
}
```
Map event [32] (map_events.c:303-311): `requiredFlag EventFlag_25, completeFlag EventFlag_26,
Tick trigger, SysState_EventCallback, eventParam 16 (func_800DBE00)`, followed by event [33]
(:312-319) `requiredFlag EventFlag_26 → SysState_LoadOverlay, mapIdx MapIdx_MAP0_S01`.
EventFlag_25 is set at the end of the opening nightmare's scripted death — player_control.c:2341-2354
(when the player's death anim reaches its end frame and `mapIdx == MapIdx_MAP0_S00`:
`Savegame_EventFlagSet(EventFlag_25)` at :2346) — so the tick-event [32] fires immediately after
the nightmare sequence ends (the claim's "the tick after the alley-nightmare cutscene sets flag 25"
is right in substance; the setter is the death-anim completion, not the DMS driver itself).
SD_Call(22) = SD_BranchCTRL case 22 (sd_call.c:232-236): `g_Sd_AudioWork.bgmFadeSpeed = 1;`
consumed by Sd_TaskPoolExecute's tail (sd_call.c:1739-1762): `volumeBgmToSet -= 1` per task update
(30 Hz) on the 0..40 master → 30/40 per second = **0.75 full-scale/s → a ~1.33 s fade to zero**
→ Sd_BgmStopStep (vol 0 + SdSeqStop(0)). "The 0.75/s fade-to-silence" is exact.

### F3(b) The PoC's OPEN end — the row is absent; the end restarts Track3 (claim's description CORRECT)

- No sfxId-22 row anywhere: `driver_semantics.json` sfxCalls/chain.sfxCalls census → NONE (also no
  bed/event row); the compiled walk table `k_semCSfx` (106 rows) has unique sfxIds
  {16, 19, 23, 1321, ...} — **22 ABSENT** (23 present once = CAFE's default-clause END fade;
  19 ×30 = the XA-stop family). OPEN's driver rows: crossfades=[], newSongs=[], sfxCalls=[].
- OPEN's program carries an armed song (GLB embed, THRFF03.glb: `bgm: {schema w99-bgm-1,
  src: {bgmCmd: BgmCmd_Track3, kdt: "B.KDT", ...}}`) → **owned** → the END = owned && !sticky →
  disarm stops Track3 + the room re-parse + `sh1_bgm_start()` → **Track3 restarts at t=0, full
  volume** — exactly as the claim describes. (Caveat for the report writer: the *table* JSON's
  OPEN bgm block hides the src payload — the ownership verdict must be read from the GLB embed;
  I verified the embed directly.)
- So the PoC's OPEN end: Track3 hard-restarts (t=0) where the engine fades Track3 to silence
  (1.33 s, SD 22) and then loads MAP0_S01. The divergence is real and unattributed.

### F3(c) The unused twin — TRUE (exists, wired into the dispatch, never fired by data)

sh1_bgm.c:1056-1078 `sh1_bgm_fade_to_silence_speed1` (the SD 22 verbatim law: g_bgmStopRate = 0.75,
g_bgmSdFadeSpeed = 1, the same W2-D stop-ramp shape as sh1_bgm_fade_to_silence). It IS wired into
the SD_Call dispatch — sh1_audio.c:3800-3806 (sh1_audio_sd_branch_ctrl case 22 → the call), twin of
case 23 → sh1_bgm_fade_to_silence (:3807-3812, fired by CAFE's row). It is "unused" in the exact
sense that no game row ever dispatches task 22 (the census above). The CAFE precedent (a
default-clause sfxId-23 row firing the twin at the walk END) exists at
map0_s01_events.c:459 (SD_Call(23) in MapEvent_CafeCutscene's default) → the claimed fix class
(an OPEN END-class sfxCall row, step -1, sfxId 22 — the CAFE precedent) is coherent.

### F3 VERDICT: TRUE
(a) the decomp law quoted exactly (func_800DBE00 :1173-1184; event [32] :303-311; flag 25's real
setter player_control.c:2346; SD 22 = bgmFadeSpeed=1 → the 0.75/s consumer);
(b) the PoC's OPEN end has zero sfxId-22 rows and hard-restarts Track3 (owned class — verified via
the GLB embed); (c) the verbatim twin sh1_bgm_fade_to_silence_speed1 exists (sh1_bgm.c:1056-1078)
and is wired into the dispatch, unfired by any data row.

---

## Summary table

| Claim | Verdict | Decisive evidence |
|---|---|---|
| F1 | PARTIAL | Mechanism TRUE (Sd_BgmControl only caller game_boot.c:168; ends run no BGM command; PoC owned&&!sticky = stop+re-parse+sh1_bgm_start()); the audible engine reference FALSE for GARAGE1/CAFE2/UFO5 — the per-tick Bgm_LayersUpdate law (game_sys_states.c:143 → Map_BgmLayersUpdate) mutes/stops the kept track at/after the end (bgm_ER.c:144-147 Layer1\|MuteAll@240+SD_Call(18) stop; bgm_THR.c:136-142 KeepAlive@240 channel-mute; bgm_RSU.c:65-68 MuteAll@3.0 stop); TRUE for AMUSE2 (bgm_APU.c:30-48 keeps layers on). CAFE2: both sides are silent at the end. |
| F4 | PARTIAL | Engine law TRUE (game_boot.c:182 + song_control.c:145-199; the world-objects guarded SFX rows keep firing through cutscenes — game_sys_states.c:136-140, Pause only at loads/BG screens); PoC arm stop TRUE (sh1_audio.c:4974); but KITCHEN1/SIP/POOL1/DRIVR×2 are NOT bed=0 (one-shot spot rows), and 11 of 13 listed programs' rooms have NO modeled bed (nothing to drop — the W178 P6 data gap); the audible drop is concrete only for LOOKAR (APUFFFF carousel 1615/1616) and conditionally PARK. |
| F2 | TRUE | func_800E9C28 case 1 Bgm_CrossfadeToTrack(Track5) (map7_s03_3.c:8368) + map_events.c [6] (:56-63, requiredFlag 589); ENDC has zero crossfade rows (k_semCCross; driver_semantics); the only Track5 row is UFO5's fnGroup-2 (map6_s02_2.c:1797); census note gen_cutscene_audio.py:412-428. |
| F3 | TRUE | func_800DBE00 (map0_s00_2.c:1173-1184) Sd_SfxStop(1359/1361/1360) + SD_Call(22) (=bgmFadeSpeed 1 → 0.75/s, sd_call.c:232-236/:1739-1762); event [32] map_events.c:303-311 → [33] loads MAP0_S01; flag 25's setter player_control.c:2346; no sfxId-22 row anywhere (k_semCSfx census: ids {16,19,23,...}, 22 absent); OPEN owned (GLB embed bgm.src.kdt="B.KDT") → end = Track3 restart t=0; the twin sh1_bgm_fade_to_silence_speed1 (sh1_bgm.c:1056-1078) exists, wired at sh1_audio.c:3800-3805, never fired. |

## Notes for the fix wave (no action taken by V3)
- F1's fix must be re-derived per-room: the correct engine end-state is the room's per-tick layer
  law applied to the kept track (garage: stopped; CAFE2's alley: muted; AMUSE2: audible) — a
  blanket "keep the cutscene track sounding at the end" fix would be wrong for GARAGE1/CAFE2/UFO5.
  The PoC's current end behavior is only audibly wrong for GARAGE1/AMUSE2-class rooms (rooms whose
  layer law keeps channels on).
- F2/F3's proposed row classes are sound (the LAST3 law-2 walk-END chain row precedent; the CAFE
  default-clause sfxId-23 END row precedent).
- F4's fix should note: the deeper gap is the unmodeled room ambience (81/493 rooms have bed rows);
  the arm-time keep-law only matters for rooms WITH modeled beds (LOOKAR/PARK concrete).

## ADDENDUM — hard runtime-data confirmations (the /tmp/w183_f34 GLB corpus found on this box)

- **GARAGE1's ownership + room program (runtime GLB embed, /tmp/w183_f34/ER0200.glb):** the
  GARAGE1 block carries `bgm.src.bgmCmd=BgmCmd_Track34, kdt=X.KDT` → owned; the ROOM block carries
  `src.bgmCmd=BgmCmd_Track7, ambienceIdx 30, bed=[]`. So the PoC's GARAGE1 chain is exactly as
  claimed: boot Track7 (no room bed) → arm stops Track7 + Track34 t=0 (front-load) → step-10
  crossfade row = the already-active no-op → END stops Track34 + re-parses + `sh1_bgm_start()`
  → Track7 from t=0.
- **ENDC's ownership (/tmp/w183_f34/ER03FD.glb):** ENDC's block carries
  `bgm.src.bgmCmd=BgmCmd_Track35, kdt=Y.KDT` → owned (as do ENDAB/ENDBB/LAST12/LAST3's room
  programs) → the ENDC END = the owned&&!sticky restart of Track35 — F2's impact statement
  confirmed at the runtime-data level (the PoC's ENDC end leaves Track35 restarting where the
  engine crossfades to Track5 at the post-credits handoff).
- **GARAGE1 roomIdx corroboration:** the room ER0200's IPD header carries chunkX=2, chunkZ=0
  (= world px [80,120), pz [0,40) — the garage: the cutscene's Sfx/Kaufmann coordinates are
  (101.7, 19.8)/(140.5, 23)); the W109 layer survey in GARAGE1's own table entry cites
  "src/maps/common/bgm/bgm_ER.c:138-165" and ":144" as the garage's layer law — the ripper's
  independent derivation attributes the garage rooms to the same rooms-6-9 branch my F1(d)
  analysis used (the branch keyed on Track34 + EventFlag_395 + the vial flag).

— END OF V3 REPORT —
