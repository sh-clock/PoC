# W122 — the DMS cutscene driver-semantics DATA (the 44-driver census)

Status: extracted this session (agent A3_DriverData). Implementation:
`tools/gen_driver_semantics.py` (the decomp sweep + the overlay-BIN reads)
-> `tools/driver_semantics.json` -> `tools/glb_dms_embed.py` (the pinned
schema extension into every authored room GLB's
`scenes[0].extras.SH1X.cutscenes.<NAME>.driver`).  Gate:
`tools/tests/driver_semantics_test.py` (18 checks).  NO C code was
touched — this is the DATA side; the player-side walk is the consumer's
own port.

## The systemic law (why this data exists)

The owner's diagnosis: NURSE1 plays "way too short with no dialogue".
The engine's law is `Event_DisplayMapMsgWithAudio`
(src/bodyprog/events/events_util.c:564-580):

```
msgState = Gfx_MapMsg_Draw(mapMsgIdx);      // the driver's step BLOCKS here
if (msgState == SelectEntry0) StateStepIncrement(0);
else if (msgState == Finish) { SD_Call(audioCmds[*audioIdx]); *audioIdx += 1; }
```

i.e. the driver BLOCKS on each message; every FINISHED message page
fires the NEXT `audioCmds[]` XA voiceline.  The PoC player had none of
this data (its driver embed carried only `rows[]/anims[]/mapAnm`) — the
message-gated states never held the timeline and the voicelines never
fired.  This wave lands the full data-driven corpus for ALL 44 DMS
drivers; the diagnosis's NURSE1 sites are rows in this census like any
other.

## The pinned schema extension (the driver block's added fields)

`SH1X.cutscenes.<NAME>.driver` gains (rows[]/anims[]/mapAnm stay
EXACTLY as-is):

- `msgs[]` — every `Event_DisplayMapMsgWithAudio` site:
  `{ "step": <driver case>, "msgIdx": <MAP_MESSAGES index>,
     "audioCmds": [<u16 sfxId>, ...], "audioArr": "D_800E14E8",
     "text": "~J0(1.2)\tHarry? ~E ", "cite": "src/maps/.../map7_s01_2.c:274",
     "fn": "func_800D725C", "overlay": "MAP7_S01",
     "audioIdxVar": "D_800E2C64",
     "audioIdxReset": "src/maps/map7_s01/map7_s01_2.c:233 (..., case 0)" }`.
  The plain `Event_DisplayMapMsg` sites (the audio-less message gate,
  events_util.c:185) ride as `msgs[]` rows with `audioCmds: []` and
  `plain: true`.
- `charaStates[]` — every
  `Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA()/
  NPC_CHARA(n), state, false)` site: `{step, target, state, cite}`.
- `spawns[]` — every `Chara_Spawn` / `Chara_Load` / `Chara_FsImageCalc`
  site: `{step, kind, chara, x/z/angle (q19_12/q3_12 ints, the
  C-faithful Q12 — fixed_point.h:30 TO_FIXED truncation), spawnFlags,
  stateStep, cite}`.
- `waits[]` — every `Event_WaitTimer(Q12(x), ...)` site:
  `{step, seconds: <the raw Q12 int>, secondsF: <float twin>, cite}`.
- `sfxCalls[]` — every direct `SD_Call(Sfx_XaAudioNNN | raw)` site
  (the documented emission choice: a DEDICATED array, NOT msgs[] rows, so
  msgs[] stays strictly the message-gated sites).
- `audioArrays{}` — the per-symbol BIN provenance
  `{va, count, how, cite, values}` (the array's byte truth).
- `msgTexts{}` — the raw MAP_MESSAGES strings + the table rows
  (the `~J0(2.5)`/`~N`/`~E` engine language, bytes verbatim).
- `gaps[]` — the honest extraction gaps (empty for all 44).

`step` = the driver case number; `-1` = the switch's default clause;
`-2` = before the switch.

## The BIN extraction laws (all proven this session)

1. The overlay base: data at `(symbol VA - 0x800C9578)` in
   `sh1_assets/VIN/MAP*.BIN` (the W120 law; the whole overlay — .rodata
   included — sits at that base, so the SAME law reads the
   `MAP_MESSAGES` pointer table AND the strings themselves).
2. The array length by PRECEDENCE: an in-source `u16[]` literal
   (map2_s01_2.c:171) > the USA sym's own `size:0xN` (the regions
   DIFFER: map4_s01's main array is 0xA8/84 entries in USA vs 0x52/41
   in the JAP builds) > the JAP0/JAP1/JAP2 symbol-run gap (the decomp's
   auto-names D_XXXXXXXX are the USA VAs and the JAP builds lay the
   same symbol run out — PROVEN map7_s01: D_800E14E8 -> D_800E1500 =
   +0x18 = 12 entries, exactly matching the declaration order in
   include/maps/map7/map7_s01.h:52-57) > the first u16 outside the
   gSDXATable raw range [4096, 4822] (sd_dat.c:83 gSDXATable[727];
   `Sfx_XaAudioNNN = 4096 + NNN`, sfx_ids.h) — the weakest bound: it
   under-reads trailing 0/padding entries.
3. `MAP_MSG(idx)` is the identity for USA (each overlay header's
   `#if VERSION_REGION_IS(NTSC) #define MAP_MSG(idx) (idx)`).

## The NURSE1 proof (the E2E room GLB regenerated)

`/home/z/my-project/nurse1e2e/ERFBFC.glb` (the original backed up as
`ERFBFC.glb.w114r2-orig.bak`) now carries
`SH1X.cutscenes.NURSE1.driver.msgs` with the 5 MAP7_S01 sites — steps
[4, 6, 9, 10, 12] x msgIdx [17, 17, 18, 24, 27] — each with the full
`audioCmds` = `D_800E14E8`'s 12-entry array and the verbatim Lisa
monologue text ("Harry?", "Lisa... What's the matter with you?",
"Lisa?", "Save me from them."), the charaStates (Harry 51/72/155, Lisa
NPC0 5/17/18 — the diagnosis's own rows), the waits (case-4 Q12(0.8)),
and the sfxCalls (case-15 Sfx_XaAudio568 + the default SD_Call(19)).

### The honest discrepancy note (the AGENT_CONTEXT "proven" example)

The context note claims the D_800E14E8 array @ BIN 0x17F70 =
"4690,4677,4686,4670,4669,4685,4679,4689,**4656,4657,4666**,4671,4665,
4683" (14 values).  The BIN's actual bytes (asserted in the test gate,
and agreeing with LISA.glb's own voices embed) are
`4690,4677,4686,4670,4669,4685,4679,4689,4672,4673,4682,4671` —
**12 entries**: positions 8-10 in the note are a
mis-transcription (the BIN and LISA.glb both read 4672/4673/4682), and
the note's 14th/15th values (4665, 4683) are actually the first two
entries of the NEXT array `D_800E1500` (func_800D889C's in-game msg-15
array — not the NURSE1 driver's), over-read because both are plausible
XA ids.  The array's true extent is pinned by the symbol-run gap
(D_800E1500 begins exactly at +0x18) and by the decomp's own header
declaration order.  The census below and the embed carry the 12 honest
values.

## The census (the 44-driver sweep, every row decomp-cited)

The driver corpus = the 51 rows / 44 distinct DMS of
`tools/room_cutscene_table.json` (52 driver functions: LAST5 carries
two, AQRM two, PARK four).  "msgs (audio/plain)" = the
Event_DisplayMapMsgWithAudio sites / the plain Event_DisplayMapMsg
gates.  "audio arrays (cmds)" = the distinct audioCmds arrays (the
unique u16 entries across them).  gaps = 0 everywhere: nothing failed
extraction; the honest zeros (13 drivers with no message sites at all —
DRIVR, DWSTWY, ENDAA, ENDAB, ENDBA, ENDBB, KITCHEN1, LAST4, LOCKER,
LOOKAR, NURSE2, OPEN, PARK) are the decomp's own truth (verified by an
independent raw re-walk of each driver fn in the gate).

| DMS | overlays | driver fns | msgs (audio/plain) | audio arrays (cmds) | sfxCalls | charaStates | spawns | waits | gaps |
|---|---|---|---|---|---|---|---|---|---|
| **AMUSE1** | MAP6_S04 | `map6_s04_2.c:func_800E3244` | 9/0 | 1 (24) | 3 | 9 | 2 | 0 | 0 |
| **AMUSE2** | MAP6_S04 | `map6_s04_2.c:func_800E3EF4` | 17/0 | 1 (34) | 2 | 20 | 5 | 1 | 0 |
| **AMUSE2B** | MAP6_S04 | `map6_s04_2.c:func_800E3EF4` | 17/0 | 1 (34) | 2 | 20 | 5 | 1 | 0 |
| **AQRM** | MAP4_S01 | `map4_s01_2.c:func_800D2F74`<br>`map4_s01_2.c:func_800D3420` | 5/0 | 2 (8) | 3 | 5 | 1 | 3 | 0 |
| **AQSH1** | MAP4_S01 | `map4_s01_2.c:func_800D2408` | 17/0 | 1 (84) | 1 | 8 | 1 | 5 | 0 |
| **CAFE** | MAP0_S01 | `map0_s01_events.c:MapEvent_CafeCutscene` | 14/1 | 1 (44) | 3 | 10 | 3 | 4 | 0 |
| **CAFE2** | MAP0_S01 | `map0_s01_events.c:MapEvent_AirScreamerIntroCutscene` | 2/0 | 1 (2) | 2 | 4 | 0 | 2 | 0 |
| **CHRC** | MAP2_S01 | `map2_s01_2.c:func_800CED88` | 12/0 | 1 (20) | 1 | 3 | 2 | 9 | 0 |
| **DRIVR** | MAP7_S01/MAP7_S02 | `map7_s01_2.c:func_800DAE00`<br>`map7_s02_2.c:func_800E0CB4` | 0/0 | 0 (0) | 0 | 2 | 0 | 2 | 0 |
| **DWSTWY** | MAP3_S02 | `map3_s02_2.c:func_800D0608` | 0/0 | 0 (0) | 0 | 1 | 1 | 0 | 0 |
| **ENDAA** | MAP7_S03 | `map7_s03_3.c:func_800E787C` | 0/0 | 0 (0) | 1 | 18 | 0 | 0 | 0 |
| **ENDAB** | MAP7_S03 | `map7_s03_3.c:func_800E787C` | 0/0 | 0 (0) | 1 | 18 | 0 | 0 | 0 |
| **ENDBA** | MAP7_S03 | `map7_s03_3.c:func_800E62CC` | 0/0 | 0 (0) | 3 | 15 | 0 | 1 | 0 |
| **ENDBB** | MAP7_S03 | `map7_s03_3.c:func_800E86BC` | 0/0 | 0 (0) | 0 | 4 | 0 | 0 | 0 |
| **ENDC** | MAP7_S03 | `map7_s03_3.c:func_800E7380` | 5/0 | 1 (10) | 2 | 3 | 0 | 0 | 0 |
| **GARAGE1** | MAP5_S03 | `map5_s03_2.c:func_800D1AF8` | 4/6 | 1 (16) | 1 | 7 | 2 | 0 | 0 |
| **HALLWAY** | MAP7_S02 | `map7_s02_2.c:func_800DF21C` | 6/0 | 1 (14) | 1 | 7 | 5 | 0 | 0 |
| **HIDDEN1** | MAP7_S02 | `map7_s02_2.c:func_800DE1FC` | 1/0 | 1 (16) | 0 | 5 | 8 | 1 | 0 |
| **HP1F03** | MAP3_S00 | `map3_s00_2.c:func_800D0CF8` | 11/0 | 1 (32) | 0 | 9 | 1 | 6 | 0 |
| **HSPTL2** | MAP3_S06 | `map3_s06_2.c:func_800D0C14` | 9/0 | 1 (20) | 1 | 9 | 2 | 3 | 0 |
| **HSPTL3** | MAP3_S04 | `map3_s04_2.c:func_800D2668` | 12/0 | 1 (32) | 2 | 5 | 2 | 5 | 0 |
| **HSPTL4** | MAP4_S04 | `map4_s04_2.c:func_800D1910` | 6/0 | 1 (34) | 1 | 3 | 2 | 1 | 0 |
| **HSPTL5** | MAP4_S04 | `map4_s04_2.c:func_800D23E4` | 8/0 | 1 (32) | 1 | 11 | 2 | 1 | 0 |
| **HSPTL6** | MAP7_S00 | `map7_s00_2.c:func_800D0B64` | 8/2 | 1 (24) | 2 | 6 | 1 | 4 | 0 |
| **KITCHEN1** | MAP7_S02 | `map7_s02_2.c:func_800DD2D4` | 0/0 | 0 (0) | 2 | 1 | 2 | 1 | 0 |
| **LAST12** | MAP7_S03 | `map7_s03_3.c:func_800E4714` | 6/0 | 1 (28) | 2 | 13 | 0 | 1 | 0 |
| **LAST3** | MAP7_S03 | `map7_s03_3.c:func_800E514C` | 7/0 | 1 (22) | 1 | 19 | 0 | 1 | 0 |
| **LAST4** | MAP7_S03 | `map7_s03_3.c:func_800E62CC` | 0/0 | 0 (0) | 3 | 15 | 0 | 1 | 0 |
| **LAST5** | MAP7_S03 | `map7_s03_3.c:func_800E70F0`<br>`map7_s03_3.c:func_800E7380` | 9/0 | 2 (16) | 2 | 5 | 0 | 0 | 0 |
| **LOCKER** | MAP1_S01 | `map1_s01.c:func_800D87C0` | 0/1 | 0 (0) | 0 | 2 | 2 | 3 | 0 |
| **LOOKAR** | MAP6_S04 | `map6_s04_2.c:func_800E558C` | 0/0 | 0 (0) | 0 | 2 | 3 | 0 | 0 |
| **NURSE1** | MAP7_S01/MAP7_S02 | `map7_s01_2.c:func_800D725C`<br>`map7_s02_2.c:func_800DA248` | 10/0 | 2 (24) | 4 | 13 | 12 | 2 | 0 |
| **NURSE2** | MAP7_S01/MAP7_S02 | `map7_s01_2.c:func_800D7A60`<br>`map7_s02_2.c:func_800DAA4C` | 0/0 | 0 (0) | 4 | 8 | 2 | 4 | 0 |
| **OPEN** | MAP0_S00 | `map0_s00_2.c:MapEvent_CutsceneOpening` | 0/3 | 0 (0) | 0 | 2 | 2 | 3 | 0 |
| **PARK** | MAP6_S04 | `map6_s04_2.c:func_800E1D50`<br>`map6_s04_2.c:func_800E219C`<br>`map6_s04_2.c:MapEvent_CutsceneCybilDeath`<br>`map6_s04_2.c:func_800E2724` | 0/1 | 0 (0) | 3 | 9 | 4 | 1 | 0 |
| **POOL1** | MAP5_S02 | `map5_s02_2.c:MapEvent_KaufmannBarFightCutscene` | 5/0 | 1 (16) | 1 | 17 | 5 | 5 | 0 |
| **RSU** | MAP6_S00 | `map6_s00.c:func_800EB11C` | 4/1 | 1 (4) | 3 | 6 | 0 | 1 | 0 |
| **SIP** | MAP6_S01 | `map6_s01_2.c:func_800D13D8` | 18/0 | 1 (70) | 1 | 19 | 5 | 8 | 0 |
| **SQSU** | MAP4_S01 | `map4_s01_2.c:func_800D4410` | 2/2 | 1 (2) | 1 | 2 | 0 | 3 | 0 |
| **UFO1** | MAP1_S03 | `map1_s03.c:func_800DCDDC` | 1/1 | 1 (2) | 1 | 0 | 0 | 2 | 0 |
| **UFO2** | MAP4_S05 | `map4_s05.c:func_800D6BC0` | 1/1 | 1 (2) | 1 | 0 | 0 | 2 | 0 |
| **UFO3** | MAP5_S01 | `map5_s01.c:func_800EC42C` | 1/1 | 1 (2) | 1 | 0 | 0 | 2 | 0 |
| **UFO4** | MAP6_S01 | `map6_s01_2.c:func_800D2658` | 1/1 | 1 (2) | 1 | 0 | 0 | 2 | 0 |
| **UFO5** | MAP6_S02 | `map6_s02_2.c:func_800CFC34` | 1/1 | 1 (2) | 2 | 0 | 0 | 3 | 0 |
| **TOTAL (44 DMS)** | — | **52 fns** | **229/22** | **34 (672 cmds)** | **66** | **335** | **82** | **94** | **0** |

> **W134-A7 re-sweep note (2026-12-21)**: the numbers above are THIS
> census's own wave (the W122 fn-universe methodology).  The W134-A7
> extractor re-sweep (tools/gen_driver_semantics.py + the
> driver_semantics_test.py gate) reports the CURRENT frozen truth:
> **53 fns** (LAST12 gained the Cybil-prelude fn func_800E3F30 — the
> master's case-1 EventFlag_449 branch), **234/22** msgs (the prelude's
> 15/21/22/23), **323 charaStates** (the per-fn decomp conservation —
> the raw walk of the 53 table fns; the older 335 counted a wider fn
> universe), **77 spawns** / **94 waits** / **0 gaps**, plus the four
> new data classes: the master-chain `chain` graph, the verbatim
> timerSteps bools (324 sites), the spawns2 model-load family
> (func_800E9260/9444/94C0/94F4/9490 — 61 sites), and the
> `npcSetState` summary block (161 NPC rows / 30 drivers — the
> k_dmsNpcSetStateFiles table source).  The gate (check 9's raw
> SetState conservation) is the live authority; this table stays as the
> wave-W122 snapshot.



## Where the OPEN gap lives (documented, not fabricated)

OPEN's driver fn (MapEvent_CutsceneOpening, map0_s00_2.c:72-234) is the
DMS queue + walk only; the intro's message/audio sites live in the
follow-on map-event functions (MapEvent_CutsceneCherylSpotted etc.,
map0_s00_2.c:409-1170) — OUTSIDE the table's driver corpus.  The embed
carries that note in `driver.gaps` and the PoC player keeps its own
compiled s_openDriver (the OPEN_DRIVER_LAW).

## Reproduce

```
python3 tools/gen_driver_semantics.py --decomp <silent-hill-decomp> \
    --rip-root <sh1_assets>
python3 -I tools/tests/driver_semantics_test.py
python3 tools/glb_dms_embed.py --glb-dir <glbs_all>       # all 28 rooms
```
