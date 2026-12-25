# W178 / Section C3 — CUTSCENE AUDIO AUDIT (XA voicelines, SFX esp. enemy, BGM esp. overlap)

Scope: cutscene audio ONLY (PR #802's Npc_SfxPlay per-keyframe NPC anim-SFX law = another agent — SKIPPED).
READ-ONLY audit. PORT: /home/z/my-project/repos/PoC (main) · GROUND TRUTH: /home/z/my-project/repos/silent-hill-decomp.
Status: COMPLETE (no INCOMPLETE markers). All cites re-verified in the live decomp clone this session.

## (a) GROUND TRUTH (verbatim, decomp-first)

### A1. The SD_Call task map + XA law (sd_call.c)
- `SD_Call(task)` category switch — src/bodyprog/sound/sd_call.c:105-149: hi 0 → SD_BranchCTRL
  (:194-263: 1/2 mono/stereo, 16/17 all-stop, 18 `Sd_BgmStopTaskAdd`, 19 `Sd_XaAudioStopTaskAdd`,
  20/21 fallthrough all-stop, 22 `bgmFadeSpeed=1`, 23 `bgmFadeSpeed=2`, 3/4 muteGame, `task>=160&&<245`
  VAB load, `task>=32&&<72` KDT load); hi 3/4 → Sd_SetupBgmMidiChannels; hi 5/6 → `Sd_SfxPlay(task,Q7(0),Q7(0))`;
  hi 7/8 → `Sd_SfxStopStep(task-0x200)`; hi 11/12 → Sd_LastSfxStop; hi 16-22 → `Sd_XaAudioPlayTaskAdd`.
- ONE-STREAM EXCLUSIVITY: `Sd_XaAudioPlayTaskAdd` (sd_call.c:828-844) gates `gSDXATable[sfx&0xFFF].xaFileIdx != 0`
  (:832), queues `Sd_TaskPoolAdd(2)` (stop old) THEN sets `xaAudioIdx` sync (:840) THEN `Sd_TaskPoolAdd(1)`.
- gSDXATable[727] — sd_dat.c:83 (`s_XaItemData gSDXATable[727]`); the play length law:
  `g_Sd_XaAudioPlayTracking.xaAudioLength = gSDXATable[xaAudioIdx].audioLength + 32` (sd_call.c:935, PAL ÷6/5 :938);
  the completion law: `xaAudioPlayCurrentTime = VSync(SyncMode_Count) - vSyncTimeSinceBoot` while xaAudioIdx != 0
  (Sd_TaskPoolExecute :1732-1736) and `if (xaAudioPlayCurrentTime > xaAudioLength)` → auto `Sd_TaskPoolAdd(2)`
  (:1785-1796). audioLength is in VSync (60 Hz) ticks.
- Per-id XA serial volume (XaLoadState_Initialize, sd_call.c:869-898): ids 53/56/596/597/598/600/602/612/614/620/
  657/606 → `Sd_SeVolumeGet(84)`; 723/725 → 50; 724 → 40; default 84; then `volumeXa = volumeXaToSet` + `Sd_XaVolumeSet`
  (:900-901).
- XA STOP machine `Sd_XaAudioStop` (sd_call.c:1088-1142): FadeOut `volumeXa -= 24`/update until < 2 (:1094-1103);
  Mute 0 + `SdSetSerialAttr(0,0,0)` (:1105-1113); PauseDisc; Cleanup `xaAudioIdx = 0` + the duck restore
  `if (bgmFadeSpeed == 0) volumeBgm = 40` (:1125-1137).
- BGM-duck pair: `XaLoadState_Initialize`: `if (bgmFadeSpeed == 0) volumeBgm = 24` (:861-866).

### A2. The SFX law
- `Sfx_WithFlagsPlay` → `Sfx_WithFlagsAndPitchPlay(pitch=0)` (sfx.c:151-204): Mono/mono-config → balance 0 else
  `Vc_StereoBalanceGet(pos)`; vol clamp Q8_CLAMPED ∈ [0,255]; NoDistAtten → adjVol = vol else
  `Sfx_DistanceAttenuatedVolumeGet` (sfx.c:98-149, the 2^-x camera+source attenuation); `Sd_SfxPlay(sfxId, balance, ~adjVol)`
  (:202) or `Sd_SfxAttributesUpdate` when SfxFlag_UpdateAttribs (:196-199).
- `Sd_SfxPlay` (sd_call.c:406-500): volumeSe+volumeMin − (targetVol*vol)/255 (:427-428); balance >>7 cut (:433-443);
  **THE RADIO SPECIAL CASE (:455-470): sfxId 1321 → `SdUtKeyOnV(22, type, prog, toneIdx=g_Vab_InfoTable[].audioVabIdx,
  noteIdx, 0, ...)`; sfxId 1322 → `SdUtKeyOnV(23, ..., 120, ...)` — FIXED VOICES 22/23, DIRECT tone (audioVabIdx),
  bypassing both the tone-range walk and the 24-voice allocation**; else `SdVoKeyOn(vabProgIdx, noteIdx*0x100, ...)` (:473).
- `SdVoKeyOn` allocation/steal (smf_snd.c:1217-1295): pass 1 first hardware-SPU_OFF voice (:1259-1268); pass 2 first
  driver-untracked (`SmfGetPort(vc)->stat_16 == 0`, :1271-1285); both fail → tone DROPPED (:1287-1290, NO_VALUE at
  sd_call.c:488-499). `SdVoKeyOff` frees ports (smf_snd.c:1297-1329).
- Pitched family (NOT implemented in port, known #792): `Sfx_WithPitchPlay` → `Sd_SfxWithPitchPlay` (sfx.c:206-238 →
  sd_call.c:594-651: note += (s8)((pitch*5)/127), pitch>0 ? ABS(pitch*5)%127 : 127−…, `SdUtKeyOn` DIRECT);
  `Sfx_WithFalloffAndPitchPlay` (sfx.c:250-296) → `Sd_SfxAttributesUpdate` (sd_call.c:502-592: live voice lookup by
  sfxId, `audioPitch = playingPitchList[voice] + pitch*2`).

### A3. The BGM law
- `Bgm_NewSongPlay` (bgm_utils.c:14-22): `Sd_ActiveBgmCheck` reject if same song, else `Sd_BgmSet`.
- `Bgm_CrossfadeToTrack` (bgm_utils.c:24-65): GATED on `Sd_AudioStreamingCheck() == None && Fs_QueueChunksLoad()`;
  step 0 `Sd_ActiveBgmCheck` reject; step 1 `SD_Call(23)` (bgmFadeSpeed 2 → volumeBgmToSet −2/update, 1.5/s);
  step 2 when `Sd_MidiChannelTaskGet()==0` → `Sd_BgmSet`. `Bgm_SongStop` → `SD_Call(18)` (task 8 = `Sd_BgmStop`,
  sd_call.c:739-755: −Q7(1/32)=4/update = 3.0/s, hard stop at ≤0). `Bgm_SongFadeOut` → SD_Call(22) fast / SD_Call(23) slow.
- NEW SONG WHILE ONE PLAYS: `Sd_KdtLoad_TaskAdd` (sd_call.c:1554-1573): same-track reject; `xaAudioIdx != 0` → stop XA
  first; `Sd_BgmStopTaskAdd()` (fade current); `SD_Call(task+173)` (the new track's VAB); `Sd_TaskPoolAdd(task)` (KDT).
  The pool then walks: `Sd_KdtLoad` → StopSeq → OffSet → LoadFile → CheckLoad → `SdSeqOpen` (sd_call.c:1575-1671);
  `func_80046A70` (task 7) = `SdSeqPlay(0,1,0)` + `volumeBgm = volumeBgmToSet = 40` (sd_call.c:720-731).
- `Sd_BgmControl` (song_control.c:46-89): the map-level song change, gated on no-XA-streaming + empty FS queue;
  stops current (SD_Call(18) + LayerGlobalVariablesMute) then `Sd_BgmSet(g_MapOverlayHdr.bgmCmd)`.
- `g_BgmTaskLoad[42]` KDT tasks (song_control.c:14-20), `g_BgmChannelSetTask[42]` (:23-35), `g_AmbienceTaskLoad[40]`
  VAB tasks {0,162,170,171,204,172,…} (song_control.c:38-44).
- Master smoothing (Sd_TaskPoolExecute tail, sd_call.c:1739-1783): while bgmFadeSpeed≠0 the fade owns volumeBgmToSet;
  else 1 unit/update toward volumeBgm with VOL_EPSILON = Q7(1/64) = 2 snap.
- BGM at cutscene end: NOTHING in any driver stops the BGM — the map's `Bgm_LayersUpdate`/`bgmEvent` keep running
  (bgm_update.c:40-52); only map-level SongStop/crossfades change it.

### A4. Ambience law during cutscenes
- `Sd_AmbienceControl` (song_control.c:145-188): gated `Sd_AudioStreamingCheck() != None || Fs_QueueGetLength() > 0`
  → NO_VALUE; same ambienceIdx → returns 0; else `SD_Call(17)` (ALL-SFX stop!) then `Sd_AmbienceSet` (VAB task).
- Drivers NEVER switch ambience mid-cutscene EXCEPT HSPTL2 (map3_s06_2.c:215 case 7, :354 case 32):
  `if (Sd_AmbienceControl() == 0) SysWork_StateStepIncrement(0);` — a de-facto WAIT-FOR-XA-LINE step gate
  (the control returns non-0 while a voiceline streams or the FS queue is busy).
- The room's ambient bed (the ambienceIdx VAB's loops) + the map-update SFX keep sounding through cutscenes
  (AMUSE1/LOOKAR's carousel pair Sfx_Unk1616/1615 at map6_s04_2.c:3483-3523; HIDDEN1's heartbeat 1495/1503 at
  map7_s02_2.c:1747-1748 — the port's own cutscene_audio_table notes document each as "continue").

## (b) AUDIO CENSUS per driver (decomp body read line-by-line vs port rows)

Legend: XA = driver-fn SD_Call(Xa*)/preload sites; SFX-c = sfxCalls-form rows (SD_Call SFX / stop / mono-form) port✓;
SFX-p = Sfx_WithFlagsPlay positional sites port (bed = a cutscene_audio_table bed-row twin exists);
SFX-F = Sfx_WithFalloffAndPitchPlay sites (port: NONE — #792); BGM = Bgm_* calls (port crossfade rows);
A-gate = Sd_AudioStreamingCheck step gates (port audioGates); AMB = Sd_AmbienceControl gates (port: none).

| Driver (fn) | XA | SFX-c | SFX-p (decomp→port) | SFX-F | BGM | A-gate | AMB |
|---|---|---|---|---|---|---|---|
| AMUSE1 (func_800E3244) | 8 msg pages ✓ | 1617stop@0,19@10/27/28,1624stop@13,1625/1624stop@def ✓ (7) | 1625+1624@case8 (&NPC1.pos) → **bed@139 (unpositioned)** | **3×1624@2533/2548/2561 (parasite)** | — | — | — |
| AMUSE2 (func_800E3EF4) | 8 pages ✓ | 1635@22,1636@25,stops+1634@31,1633@35,19@42,19@def ✓ (8) | — | — | Crossfade(36)@2779 ✓ | None@43 ✓ | — |
| AMUSE2B (same fn) | 9 pages ✓ | 1636stop@63,19@def ✓ (2) | — | — | — | — | — |
| AQRM (func_800D2F74/3420) | 4 pages ✓ | 19@def, 1540@0, 1540stop@9, 19@def ✓ (4) | — | **1540@1082** | — | — | — |
| AQSH1 (func_800D2408) | 18 pages ✓ | 19@def ✓ (1) | 1309@409,1310@418 (&soundPos) → **bed@0/0.5** | — | — | — | — |
| CAFE (MapEvent_CafeCutscene) | 15 pages + preload4108@301+4108@306 ✓ (1 row; preload not modeled — known) | 19@48,23@def ✓ (3) | 1357@422 literal ✓ (sfxPoses 1) | — | Crossfade(9)@186 ✓ | — | — |
| CAFE2 (AirScreamerIntro) | 3 pages ✓ | **1321+1322@589/590 ✓ rows (radio; fixed-voice law NOT modeled)** | 1373@690,1374/1375@703/704 (&D_800CCA34/58) → **bed@115/146** | — | Crossfade(30)@607 ✓ | — | — |
| CHRC (func_800CED88) | 12 pages ✓ | 19@def ✓ (1) | 1323/1324 literal ✓ (2) | — | — | — | — |
| DRIVR (func_800DAE00) | — | 0 rows | 1656@1694+1715,1655@1729 (&SFX_POS_0/1) → **bed: 1656@3.0/every12.0, 1655@32.0** | — | — | — | — |
| DWSTWY (func_800D0608) | — | 0 ✓ (zero audio) | — | — | — | — | — |
| ENDAA (func_800E787C) | — | 1688@1,1694+1695@4,1694@6,4708@6,stops@12,stop1690@31 ✓ (8) | — | — | Crossfade(35)@7276 ✓ | None@13 ✓ | — |
| ENDAB (same fn) | — | 1689stop+1690@27 ✓ (2) | — | — | — | — | — |
| ENDBA (func_800E86BC) | — | 1688/1689/1690 stops@def ✓ (3) | — | — | Crossfade(35)@7684 ✓ | — | — |
| ENDBB (same fn) | — | stops ✓ (3) | — | — | — | — | — |
| ENDC (func_800E8D20) | msg98 ✓ | stops ✓ (3) | — | — | — | — | — |
| GARAGE1 (func_800D1AF8) | 4 pages ✓ | 19@def ✓ (1) | 1597@0,1596@3,1595@13,1595@27 literal ✓ (4) | — | Crossfade(34)@399 ✓ | — | — |
| HALLWAY (func_800DF21C) | 6 pages ✓ | 19@def ✓ (1) | — | — | — | — | — |
| HIDDEN1 (func_800DE1FC) | msg47 ✓ | skipGate 0x13 → xaStop ✓ (sfxCalls 0 OK) | — | — | — | — | — |
| HP1F03 (func_800D0CF8) | 11 pages ✓ | default SD_Call(0x13)@444 **NOT extracted** (covered by sem_end's implicit stop) | 1310@150 literal ✓ + **1309@413,1310@421 (&D_800D2530) NOT extracted, NO bed twin** | — | — | — | — |
| HSPTL2 (func_800D0C14) | 11 pages ✓ | 1522stop@0, 19@def ✓ (2) | 1309@204,1310@209,1310@332 (&D_800D26F8) → **bed@0.3/1.6/199.6** | — | — | — | **steps 7+32 Sd_AmbienceControl gates NOT modeled** |
| HSPTL3 (func_800D2668) | 13 pages ✓ | 1522@17, 1522@pre-switch ✓ (2) | — | — | — | — | — |
| HSPTL4 (func_800D1910) | 7 pages ✓ | 19@def ✓ (1) | — | — | — | — | — |
| HSPTL5 (func_800D23E4) | 9 pages ✓ | 19@def ✓ (1) | 1310@0,1309@22,1310@24 literal ✓ (3) | — | — | — | — |
| HSPTL6 (func_800D0B64) | 8 pages ✓ | 1640@0, 19@def ✓ (2) | 1309@18,1310@20 literal ✓ (2) | **1640@362 (RNG pitch −8..7)** | — | — | — |
| KITCHEN1 (func_800DD2D4) | XA635@case7 ✓ | 1668@5,4731@7 ✓ (2) | 1667@0 literal ✓ (1) | — | — | — | — |
| LAST12 (func_800E3F30/4714) | 10 pages + XA600@5968 ✓ | 19@15 ✓ (2) | — | — | Track40 crossfade (machine row, chain) ✓ data | Playing@17/18 ✓ | — |
| LAST3 (func_800E514C) | 7 pages + preload4702@6301+4702@6314 ✓ (1 row) | — | 1670@6133 (&NPC1.pos) → **bed@0.0** | — | Crossfade(29)@6148 ✓ + **NewSong(40)@6262 ✓ (crossfades step 21, law 1)** | notXaPlaying@31/32, None@36 ✓ | — |
| LAST4 (func_800E62CC) | preload+4692@6648, preload+4753@6879 ✓ (2 rows) | 1689@17,1689stop+1688@27,19@37,1688stop@def ✓ (7) | — | — | — | — | — |
| LAST5 (func_800E70F0/7380) | 9 pages + XA602@7104 ✓ | 19@2 ✓ (2) | — | — | — | — | — |
| LOCKER (func_800D87C0) | — | — (vibration out of scope) | 1437+1436@8,1448@14,1449@16,1446+1364(vol64)@18 literal ✓ (6) | — | — | — | — |
| LOOKAR (func_800E558C) | — | 0 rows — driver switch (3283-3411) has NO audio ✓; the map-chunk half (:3483-3523 carousel 1616/1615) = room ambience, port stops it at arm | — | 1615@3523 (chunk half) | — | — | — |
| NURSE1 (func_800D725C + twin 800DA248) | XA568@case15 both ✓ | 19@def both ✓ (4) | — | — | SongChange(4)+Crossfade(4)@261/397 ✓ | — | — |
| NURSE2 (func_800D7A60 + twin 800DAA4C) | XA4662@case10 both ✓ (2 rows) | 19@18 both ✓ (4) | 1336@466,1337@476 + 1336@600,1337@610 (&g_WorldObject_Door.position) → **bed@76/100 both twins** | — | — | None@14 both ✓ | — |
| OPEN (MapEvent_CutsceneOpening) | — (silent msgs) | Sd_SfxPlay(1361,0,Q8(9/16))@116 → **bed@0.0 vol .4353 ✓** | — | — | — | — | — |
| PARK (4 fns) | — | 1617stop@0,16@3,19@3,19@def ✓ (4; CybilDeath fn) | — | — | — | — | — |
| POOL1 (KaufmannBarFight) | 5 pages ✓ | 19@def ✓ (1) | 1309@37,1310@39 literal ✓ (2) | — | — | — | — |
| RSU (func_800EB11C) | 4 pages ✓ | 1522+1599@0,19@def,stops@def ✓ (5) | — | — | — | — | — |
| SIP (func_800D13D8) | 18 pages ✓ | 19@def ✓ (1) | 1604@15,1605@17,1609@35,1610@36,1604@46,1605@48 literal ✓ (6) | — | — | — | — |
| SQSU (func_800D4410) | 2 pages ✓ | 19@pre-switch (skip-gate) ✓ + xaStop=1 ✓ (1) | — | — | — | — | — |
| UFO1/2/3/4/5 | 1 page each ✓ | 1467 play/stop pairs ✓ (1-4 each) | — | — | — | — | — |

Census totals (driver bodies): 33 XA-line sites + ~200 msg-page XA lines via audioCmds (all carried as table data);
68 Sfx_WithFlagsPlay sites (28 literal → sfxPoses ✓; 16 npcChara/engineGlobal → bed twins only; HP1F03's 2 → NEITHER);
6 Sfx_WithFalloffAndPitchPlay sites in the 44 drivers proper (AMUSE1×3, AQRM fn2, HSPTL6, LOOKAR's chunk half —
W161's count of 12 included 6 misattributions, see F7); 10 Bgm_* crossfade/newSong rows (ALL extracted);
6+2 Sd_AudioStreamingCheck gates (ALL extracted); 2 Sd_AmbienceControl gates (NOT extracted).

## (c) FINDINGS (divergences; NEW unless marked)

**F1 (HIGH, new): HSPTL2's Sd_AmbienceControl step gates are data-only — voicelines get CUT.**
Decomp: map3_s06_2.c:214-218 (case 7) and :353-361 (case 32): `if (Sd_AmbienceControl() == 0)
SysWork_StateStepIncrement(0);` — Sd_AmbienceControl (song_control.c:145-152) returns NO_VALUE while
`Sd_AudioStreamingCheck() != None` (an XA line streams) or the FS queue is busy, so the step HOLDS until the
message page's voiceline finishes. Port: the stepInc rows carry the guard only as a text field
(driver_semantics.json HSPTL2 stepInc step 7/32, `guard: "if (Sd_AmbienceControl() == 0) {"`) and
`grep Sd_AmbienceControl src/sh1_dms.c` = NOTHING — the walk fires the increment unconditionally (sh1_dms.c:7325-7331
gates stepInc only on `sem_agate_at`, the Sd_AudioStreamingCheck class; the audioGates extractor pattern does not
match Sd_AmbienceControl). Audible effect: case 6's msg-16 line (fired at the page FINISH that advances 6→7) is
pre-stopped by the early case-9 msg-17 line; the step-32 END cuts the last line. Symptom class: "voicelines cut short".

**F2 (HIGH, new): the radio fixed-voice law (1321/1322) is not modeled in sfx_keyon_dispatch.**
Decomp sd_call.c:455-470: sfxId 1321 (Sfx_RadioInterferenceLoop) → `SdUtKeyOnV(22, type, prog, tone =
g_Vab_InfoTable[].audioVabIdx, note, 0, …)`; 1322 (Sfx_RadioStaticLoop) → voice 23 with pitch 120 — FIXED voices,
DIRECT tone selection (audioVabIdx, NOT the note-range walk), no allocation/steal. Port: sfx_keyon_dispatch
(sh1_audio.c:1957-2197) has NO 1321/1322 branch — both ride the generic SdVoKeyOn walk (note-range gate may reject
the tone the engine forces; pitch 0 not 120 for 1322; the fixed-voice 22/23 exclusivity lost). CAFE2's cutscene fires
both at case 0 (map0_s01_events.c:589-590; port rows exist + bed twins at 26.0). The port KNOWS the stop side
(sh1_audio.c:2668-2674, Sd_LastSfxStop = voice 23 = stop 1322) but not the key-on side.

**F3 (MED-HIGH, new): bed-lane loop rows cannot be stopped by the walk's Sd_SfxStop rows.**
Engine: AMUSE1 keys the parasite pair 1625/1624 ONCE at case 8 (map6_s04_2.c:2526-2528) and STOPS 1624 at case 13
(:2565) + both at the default (:2680-2681); AMUSE2's god-voice loops 1635/1636 stop at case 31 (:2945-2946) etc.
Port: after the W164 reimplant these rows fire via the BED lane (cs_fire_row, sh1_audio.c:3048-3057) which does
NOT call sfx_bind_record; `sh1_audio_sfx_stop` (sh1_audio.c:2643-2666) iterates g_sfxBind ONLY — so the walk's
form-stop rows (which exist for 1624@13, 1625/1624@def, 1636/1635@31) stop NOTHING: the looped bed voices keep
sounding until the cutscene END's disarm (sh1_audio_cutscene_disarm → bed_stop). AMUSE1's parasite pair therefore
loops ~20 s past the engine's case-13 stop. (The stop rows are not no-ops for walk-fired voices — but no walk voice
exists because the positional rows are absent — see R1.)

**F4 (MEDIUM, new): mid-cutscene ROOM AMBIENCE is dropped.**
Engine: the room's ambient bed + map-update SFX keep sounding through cutscenes (the port's own
cutscene_audio_table.json `notes` document "Ambience idx N continues" for ~40 cutscenes; AMUSE1/LOOKAR's carousel
loops 1616/1615 at map6_s04_2.c:3515-3523 fire + update POSITIONALLY (func_800E75B8's Vc_StereoBalanceGet) and
PITCHED (:3523) every tick during the cutscene; HIDDEN1's heartbeat 1495/1503 likewise at map7_s02_2.c:1747-1748).
Port: `sh1_audio_cutscene_arm` calls `sh1_audio_bed_stop()` + `sh1_bgm_stop()` (sh1_audio.c:4753-4755) — the room
program is silenced for the whole cutscene and only restored at END (cutscene_audio_room_restore, sh1_main.c:279-293).
The cutscene's own bed rows (the driver's DMS-gated SFX) do NOT include the room ambience. Symptom class: "missing
background" soundscape during cutscenes.

**F5 (MED-HIGH, new): HP1F03's &D_800D2530 door pair is in NEITHER lane.**
Decomp: map3_s00_2.c:412 `Sfx_WithFlagsPlay(Sfx_DoorOpen0, &D_800D2530, Q8(0.5f), None)` (case 32 =
EventState_CutsceneEnd) + :420 DoorClose0 (case 34). Port: HP1F03 sfxPoses = 1 (only the literal 1310@0); NO bed
rows for 1309/1310; sfxCalls = 0. These 2 rows were in W162's 28-row list (map3_s00_2.c:412,420) but silently
DROPPED from W163's corrected 16-row list (which closed as PR #801, itself CLOSED unmerged at W164). They remain
missing today with no bed twin. (D_800D2530 is a .data global — only the BIN holds its value; the engineGlobal
posKind=2 "carried, played on the engine's own Mono balance" treatment from #801 is the recoverable form.)

**F6 (LOW, new/informational): the hex-literal SD_Call form is not extracted.**
`SD_Call(0x13)` (=19) at HP1F03 default (map3_s00_2.c:444) produces no sfxCalls row (gen_driver_semantics'
CALL_PATTERNS["sd"] = `SD_Call\(\s*([A-Za-z_]\w*|\d+)\s*\)` does not match 0x-prefixed literals). Runtime impact ~none:
sem_end fires the implicit SD_Call(19) XA stop for every driver (sh1_dms.c:5954-5957), and HIDDEN1's skip-gate 0x13
is separately covered (xaStop=1, sh1_dms.c:6261-6268). A third hex site `SD_Call(0x679U)`=1657 at
map7_s02_2.c:2973 is in a non-driver fn (out of scope). Extraction-completeness debt only.

**F7 (correction to W161/#792's census — the in-driver pitched-SFX list):** the 12-site list was wrong for 6 sites:
map4_s01_2.c:318/329 (Sfx_Unk1538) are in func_800D1FF0 (map collision helper), NOT AQSH1; map5_s03_2.c:690 in
func_800D2674 (map object), NOT GARAGE1; map7_s02_2.c:1747/1748 in func_800DDEC8 (hidden-room WorldObjectsUpdate),
NOT HALLWAY; map6_s04_2.c:3613 in func_800E636C (carousel), NOT AMUSE1. TRUE in-driver sites: AMUSE1 :2533/:2548/:2561
(3× Sfx_Unk1624 parasite), AQRM fn2 :1082, HSPTL6 :361, LOOKAR's chunk-half :3523 — all still unimplemented
(KNOWN-REMAIN #792; the family's total 63-site corpus-wide census stands).

## KNOWN-REMAIN (verified present state, NOT re-reported as new)

**R1: The 16 positional WithFlagsPlay rows (npcChara/engineGlobal class) are still NOT in sfxPoses** (PR #801 was
closed unmerged at W164; driver_semantics AMUSE1/LAST3/AQSH1/CAFE2/DRIVR/HSPTL2/NURSE2 all show sfxPoses 0 and
k_semCSfxPos carries 28 literal rows only). HOWEVER — the W164 bed-twin reimplant (cs_walk_covered_ids' PLAY
predicate, sh1_audio.c:4654-4695) now fires ALL of them via the cutscene bed lane with `at`-times on the timer
domain (AMUSE1 1625/1624@139, LAST3 1670@0, AQSH1 1309@0/1310@0.5, CAFE2 1373@115/1374+1375@146, DRIVR
1656@3.0/every 12.0 + 1655@32.0, HSPTL2 1309@0.3/1310@1.6/1310@199.6, NURSE2 1336@76/1337@100 both twins). So the
owner's "missing enemy SFX" is now a DEGRADED-POSITION divergence (mono-centered, flat volume, timer-domain timing)
rather than fully silent — except HP1F03's pair (F5) which has no twin.

**R2: The pitched-SFX family (Sfx_WithPitchPlay 25 sites / Sfx_WithFalloffAndPitchPlay 38 corpus-wide) is still
unimplemented** (PR #792 report-only). In-driver impact = F7's corrected list. Sd_SfxWithPitchPlay/Sd_SfxAttributesUpdate
pitch laws still unread by the port.

**R3: The pan basis is never staged** (`sh1_audio_sfx_listener_view` has no callers; sh1_audio.c:2294) — every
positional fire is centered (AMUSE1 engine balance −9 vs port 0). Standing W160/W162/W163 debt.

**R4: The XA preload twin is unmodeled** (Sd_XaPreLoadAudioPreTaskAdd sites at CAFE :301, LAST3 :6301, LAST4 :6643/:6864
extract only the paired SD_Call play row; sh1_audio_dialogue_xa_check's comment documents the preload as the follow-up).
Runtime impact ≈ none for playback; the XaLoading check class is latent (no driver gate tests it).

## (d) VERIFIED-CLEAN (re-verified line-by-line this session)

1. The SD_Call task map (sh1_audio_sd_call / sh1_audio_sd_branch_ctrl, sh1_audio.c:3489-3679) — verbatim vs
   sd_call.c:105-149/:194-263 incl. the 20→21→19 fallthrough and the >5887 silent no-op.
2. SdVoKeyOn's 24-voice allocation/steal/drop (sfx_keyon_dispatch :2087-2117) + the rr_off steal cut (:2118-2135) —
   verbatim vs smf_snd.c:1259-1290 (W136-T3 re-confirmed).
3. The XA fire/stop/clock machine (sh1_audio_dialogue_xa_fire/stop/clock, sh1_audio.c:5046-5328): exclusivity
   pre-stop, the task-pool timeline (W166), the −24/tick FadeOut→Mute→PauseDisc→Cleanup walk, the audioLength+32
   stream clock + the line-end auto-stop — verbatim vs sd_call.c:828-980/:1088-1142/:1732-1796.
4. The per-id XA serial volume (xa_line_serial_vol :4241-4254) — the exact double-Q7 chain (84→83→82, 50→49,
   40→39) vs sd_call.c:869-901/:1170-1172 (the W117 law; the W111 84-vs-83 remain is closed).
5. The XA voiceline BGM duck (sh1_bgm_xa_duck + the smoothing, sh1_bgm.c:284-334/:801-834) — 40→24 on the fire,
   restore at Cleanup, 1 unit/tick + VOL_EPSILON=2 snap, the bgmFadeSpeed guard — verbatim (W149 re-confirmed).
6. The BGM track-switch/fade/crossfade laws (sh1_bgm.c): crossfade 1.5/s (SD_Call(23) = −2/40/update), stop fade
   3.0/s (task 8 = −Q7(1/32)), new-song resets both masters to 40, the already-active reject, the crossfade's
   ~0.3 s overlap documented as the one-pool divergence (sh1_bgm.c:756-776) — all cited laws re-verified vs
   bgm_utils.c/song_control.c/sd_call.c.
7. The crossfades/newSong census: ALL 10 decomp Bgm_* driver sites extracted (AMUSE2 36, CAFE 9, CAFE2 30,
   GARAGE1 34, NURSE1 4 ×2 twins, ENDAA 35, ENDBA 35, LAST3 29+40-newSong@step21, LAST12 chain Track40) — no
   missing BGM rows; the ENDC Next-Fear Track5 row correctly data-only (a MAP_EVENTS driver, not a DMS cutscene).
8. The audioGates census: ALL Sd_AudioStreamingCheck step gates extracted (AMUSE2 43, NURSE2 14 ×2, LAST12 17/18,
   LAST3 31/32/36, ENDAA 13) — the only miss is the Sd_AmbienceControl class (F1).
9. LAST4's 1689 volume `CHARA_FORCE_FREE_ALL` (=0xFF=255 → ~255=0 → full) ≡ the port's form-2 `sfx_play(id,0,0)` —
   equivalent after the Q8 clamp (chara.h:18 + sfx.c:171-179 re-checked).
10. OPEN's direct `Sd_SfxPlay(1361, 0, Q8(9/16))` — covered by the bed row at 0.0 with the 0.435294 complement
    volume (the W157 remain closed via the bed lane).
11. g_Vab_InfoTable[420] (SH1_VAB_INFO) spot-checked at the enemy ids 1624/1625/1655/1656/1670/1688/1690/1694 vs
    sd_dat.c:815+ — identical (tone/progType/note/volumeMin).
12. The msg-page XA law (sem_fire_next → sh1_audio_sd_call, the W158 task-switch dispatch; the READ-PAST
    adjacent-window fires; the 21 driver msg-page tables carried as data) and the W123/W164 double-fire suppression
    predicate (only PLAY rows suppress; sfxPoses ids collected) — re-verified sh1_audio.c:4631-4695.
13. The cutscene END audio law: sem_end's ordered chain fires the XA stop (SD_Call(19), sh1_dms.c:5954-5957) —
    covering every driver's default-clause stop incl. the hex-form sites (F6).
14. The 28 literal sfxPoses rows (CAFE 1, CHRC 2, GARAGE1 4, HP1F03 1, HSPTL5 3, HSPTL6 2, KITCHEN1 1, LOCKER 6,
    POOL1 2, SIP 6, NURSE1@S02-doors 0) + the full positional law (sh1_audio_sfx_play_at_world: distance
    attenuation verbatim, sfx.c:98-149) + the sem_enter_step re-fire guard (W163's #801 second half landed in
    main? — the guard exists in sem_sfxpos_fire's step-equality check sh1_dms.c:5109 ✓).

## (e) QUESTIONS

1. F3's stop-path gap: should the bed lane record sfx binds (sfx_bind_record in cs_fire_row) so the walk's
   form-stop rows reach bed-fired loops — or should bed rows carry stopAt times derived from the driver's
   Sd_SfxStop steps? (The engine's stops are step-entry events; the bed lane only models `at`.)
2. F1: is the Sd_AmbienceControl gate class worth its own audioGates kind (`amb`), or should HSPTL2's two stepInc
   rows carry a consumed guard (the walk already has sem_agate_at to model the hold)?
3. F2: is the 1321/1322 fixed-voice form in scope for the cutscene path (CAFE2 only), or should it ride the
   gameplay-radio wave (radio.c's volume updates also use Sd_SfxAttributesUpdate on 1321/1322)?
4. F4: is the mid-cutscene room ambience a design decision (the port's cutscene program replaces the room's) or
   debt? The port's own data table documents the engine's "continue" law for ~40 cutscenes.
5. HP1F03's 1309/1310 pair (F5): can it be added as literal sfxPoses rows? D_800D2530 is a file-static VECTOR3 —
   its value is readable from the decomp source (map3_s00_2.c) — is the value in the W163 #801 branch still
   recoverable for a re-file?
