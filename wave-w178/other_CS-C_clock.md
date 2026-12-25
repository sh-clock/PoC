# CS-C — CUTSCENE CLOCK / SPEED AUDIT ("sped up cutscenes, voices skip ahead")

**Scope:** root-cause the wrong-speed cutscene family and the W163/W175-measured
"port walk runs ~1.75–1.9× the eng tick rate for the same content" (NURSE2: 694 eng
ticks vs ~1225 port ticks), by deriving the COMPLETE engine clock chain from
`/home/z/my-project/repos/decomp` and comparing it to the port's
(`/home/z/my-project/repos/PoC`). REPORT ONLY — no files modified.

**Verdict in one line:** the port models the cutscene domain as a 1‑vblank
**60 Hz / dt=68** grid (the W155 law, cited to a **dead game state**), while the
engine's real cutscene domain — `GameState_InGame` + `SysState_EventCallback`
(=10) — is **emulator-measured at ~30 Hz / dt=136** on every DMS-heavy phase; the
DMS *timeline* stays wall-exact on both (dt is real time on both sides), but every
**tick-count-keyed** law (message text rollout, the XA load/stop task walks, one-tick
step pacing) runs at **2.008×** the engine's frequency on the port's dump/shot paths —
that is the 1.75–1.9× measurement. Separately, three **wall-clock** voice bugs (the
missing XA-load hold, the synchronous fire, the data-only 4696/4698 payloads) make
voicelines fire early/skip on **all** paths, including the deployed live app.

---

## (A) THE ENGINE CLOCK CHAIN (decomp — every link cited)

### A.1 The hardware → dt constants

`src/bodyprog/sys/game_main.c:127-136` (`MainLoop` local macros, NTSC):

| macro | value | cite |
|---|---|---|
| `H_BLANKS_PER_SECOND` | 15780 | game_main.c:130 |
| `TICKS_PER_SECOND` | 60 | screen/data.h:62 ("variable timestep with 60 ticks max") |
| `H_BLANKS_PER_TICK` | 15780/60 = **263** | game_main.c:131 (comment "263") |
| `H_BLANKS_TO_SEC_CONVERSION_FACTOR` | 4096/15780 = 0.259569… | game_main.c:132 |
| `H_BLANKS_Q12_TO_SEC_SCALE` | **(s32)1063** | game_main.c:134 |
| `H_BLANKS_PER_FRAME_MIN` | **1052** (4 vblanks) | game_main.c:133 |
| `V_BLANKS_MAX` | 4 | game_main.c:136 |

**The dt formula** — game_main.c:287-295, executed once per MainLoop iteration:

```c
vCount     = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN); // :287 — hblanks since last GsClearVcount, capped 1052
vCountCopy = vCount;
g_DeltaTime    = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE); // :292
g_DeltaTimeRaw = Q12_MULT(vCountCopy, H_BLANKS_Q12_TO_SEC_SCALE); // :293
GsClearVcount();                                              // :295
```

`Q12_MULT(a,b) = (a*b)>>12` (fixed_point.h:85-86, `FP_MULTIPLY`), so the exact law is
**`g_DeltaTime = (hblanks × 1063) >> 12`** — floor (arithmetic shift), never rounded.

**Numeric values at NTSC (computed, python3):** k vblanks → vCount=k×263 →
k=1→**68**, k=2→**136**, k=3→**204**, k≥4 (capped 1052)→**273** Q12
(68/4096=0.016602 s, 136/4096=0.033203 s, 273/4096=0.066650 s).
The port comment "Q12_MULT(526 hblanks, 1063 scale) >> 12" (PoC sh1_dms.c:60-64) is
**VERIFIED CORRECT** as the 2-vblank rung: (526×1063)>>12 = **136** (the 30 Hz tick);
it is *not* the whole law — the chain is hblank-measured per iteration, and the
1-vblank rung is 68.

**The under-run:** 68 Q12 is 0.4% short of 1/60 s (and 136 of 1/30), so 60 nominal
ticks integrate 0.99609 s of DMS time per wall second — the engine itself runs the
timeline 0.4% slow (this is real, not a port artifact; both sides share it).

### A.2 `g_DeltaTime` vs `g_DeltaTimeCpy` — the zero/restore dance

- `g_DeltaTimeCpy` (static, game_sys_states.c:62) is captured at the top of
  `GameState_InGame_Update` **every** tick: `g_DeltaTimeCpy = g_DeltaTime` if
  non-zero, else `= g_DeltaTimeRaw` (game_sys_states.c:101-108). I.e. the previous
  iteration's *measured* dt.
- **Zero:** for every tick whose `g_SysWork.sysState != SysState_Gameplay`
  (game_sys_states.c:118) — i.e. for the WHOLE cutscene (SysState_EventCallback=10,
  game.h:147) — `g_DeltaTime = Q12(0.0f)` *before* the state function runs.
- **Restore:** the state functions that run map-event code put it back:
  `SysState_EventCallback_Update` **`g_DeltaTime = g_DeltaTimeCpy;` then
  `g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]();`** (game_sys_states.c:812-813);
  same at `SysState_EventSetFlag_Update` :818 and `SysState_EventPlaySound_Update`
  :825; `SysState_ReadMessage_Update` restores at :705/:710 only when the world is
  not frozen by live NPCs.
- **Net effect during DMS cutscene playback:** the driver sees
  `g_DeltaTime = the previous MainLoop iteration's measured dt` (≈136 in practice —
  see A.4). The timer only pauses (advance 0) where a driver itself zeroes dt.
- **Where dt is actually zeroed/paused during events** (enumerated):
  `Event_DisplayMapMsgWithSfx` (events_util.c:825) and `Event_ItemTake` (:1055)
  zero dt **only while live enemy NPCs exist** (the world-freeze class — not DMS
  cutscenes); `Event_PaperMapTake` (:1153) zeroes unconditionally (paper-map pickup,
  not a DMS scene). Room-local event drivers zero dt at their loading stalls
  (map1_s00.c:133/139/145/232/238/244/331/405, map2_s00.c:360, map2_s02.c:133,
  map4_s03.c:104, map3_s04.c:145) and *slow* it in special windows
  (map3_s02_2.c:190 ×4/5, map6_s04_2.c:3317 ×0.65, map7_s01_2.c:2075/2080 >>1,
  map3_s00_2.c:142 ×1.5, map0_s00_2.c:847 ÷2). None of these fire inside the
  NURSE2/LAST5/LAST12-class DMS drivers.

### A.3 The main loop tick rate (gameplay vs cutscene)

`MainLoop` (game_main.c:162-302) runs one iteration = one game-state update +
`DrawSync(SyncMode_Wait)` (:223) + the vsync block:

- **Gameplay** (`sysState == SysState_Gameplay`): waits `g_IntervalVBlanks`, which
  `GameState_InGame_Update` step 1 sets to **2** (game_sys_states.c:90) →
  **2 vsyncs/tick = 30 Hz**, dt≈136 (game_main.c:264-280).
- **Non-Gameplay states** (this includes `SysState_EventCallback` = **the cutscene
  state**, game.h:147): exactly **one** blocking `VSync(SyncMode_Wait)` per
  iteration (game_main.c:258-263); `g_IntervalVBlanks` is **not consulted** in this
  branch. Nominal cadence 60 Hz — *if the whole iteration fits in one vblank*.
- **The cutscene driver dispatch runs EVERY game tick:** map events carry
  `.sysState = SysState_EventCallback` (e.g. map7_s03/map_events.c:9/:26/:59/:66 —
  the LAST12/LAST5 finale chain's `func_800E3390` is row [7] :67), set by
  `Event_Update` (events_main.c:203-207), dispatched from
  `GameState_InGame_Update` → `g_SysStateFuncs[SysState_EventCallback]`
  (game_sys_states.c:111-119, table :41-57) → `SysState_EventCallback_Update`
  → `mapEventFuncs[g_MapEventParam]()` (:813). The shared finale updater
  `Map_CutsceneObjectsUpdate` (map7_s03_3.c:5187-5254) is called at every driver
  tail (:5478/:5525/:5561/:5591/:5640/:5663).
- **`GameState_MapEvent_Update` is a DEAD STATE in normal play:** it sets
  `g_IntervalVBlanks = 1` at step 0 (game_sys_states.c:1028-1035) and calls
  `mapEventFuncs[]` (:1040), but **no `Game_StateSetNext(GameState_MapEvent)` site
  exists anywhere in `src/`** (only the demo classifier lists it, demo.c:238, and
  the state table game_main.c:56; `NEXT_GAME_STATES` at title.c:59-66 doesn't
  contain it). Whether any shipped demo payload can restore it is UNVERIFIED — in
  normal play the cutscene path is InGame+EventCallback, whose vsync branch is
  game_main.c:258-263, not the `while (g_VBlanks < g_IntervalVBlanks)` at :274.

### A.4 What the REAL machine does during cutscenes (the measured ground truth)

The eng emulator harness ("links the decomp's own PSY-Q objects + swanstation's GTE
and runs the real map event functions on the real US disc files", PoC WORKLOG.md:16663)
produced per-tick traces (`T <tick> <step> … <timerQ12> …`). Four independent
anchors, all dt-integrated engine laws, all quoted in the PoC WORKLOG:

| anchor | eng ticks | wall time (from the driver's own rate law) | implied tick rate |
|---|---|---|---|
| NURSE2 case-13 fade (`Event_ScreenFadeCmd(Auto,…,Q12(0.25f))` — fade.c:83 integrates `Q12_MULT_PRECISE(0.25, g_DeltaTimeRaw)`; full fade = 4.00 s) | **122** (WORKLOG.md:17090) | 4.00 s | **30.5 Hz** |
| NURSE2 door-open `sfx(1336)` at t228 (fires at case 6 entry, timer just past 76 → 7.6 s at rate 10) | **228** (WORKLOG.md:17071) | 7.6 s | **30.0 Hz** |
| NURSE2 door-close `sfx(1337)` at t299 (case 8 entry, timer past 100) | **299** (WORKLOG.md:17071) | 10.0 s | **29.9 Hz** |
| AMUSE1 `T 415 8 9 0 573440` (timer = 140 DMS frames = 14.0 s at rate 10) | **415** (WORKLOG.md:17010) | 14.0 s | **29.6 Hz** |

**Conclusion:** during DMS playback the engine's MainLoop iterates at **~30 Hz
(2 vblanks/iteration), dt = 136**, not the nominal 60 Hz/68. The code-side mechanism
(the single `VSync(0)` of game_main.c:262 rounds the iteration up to the next vblank,
and the InGame iteration body — world update + `WorldGfx_Draw(1)` +
`DrawSync(Wait)` + double `GsDrawOt` at game_sys_states.c:139-188/game_main.c:298-301 —
exceeds one vblank) is inference; the 30 Hz itself is measured ground truth from the
machine-code traces. The dt law self-compensates either way (vCount measures real
hblanks), which is why the DMS *timeline* is wall-exact at any tick rate.

### A.5 The DMS timeline law

`Event_CutsceneTimerAdvance` (include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43):
clamp-up to `startTime` (no advance that tick), else `*timer +=
Q12_MULT_PRECISE(g_DeltaTime, rate)`; `>endTime` → optional clamp + optional step
increment. `rate` is **"DMS frames per second"** (header doc :11) — the timer IS the
playback-frame axis: `Dms_KeyframeInterpGet` uses `prevFrameIdx = FP_FROM(time, 12)`
(dms.c:233-247), i.e. `timer>>12` is the keyframe row and `timer&0xFFF` the lerp α.
- **Rounding:** `Q12_MULT_PRECISE` is the 64-bit-intermediate form
  (fixed_point.h:95-96) vs plain `Q12_MULT` (:85-86, 32-bit). On every reachable
  pair (dt ≤ 273, rate ≤ Q12(40)) the product fits in s32, so **both are identical
  here**; rounding is floor (`>>12`). (Verified exhaustively in python3.)
- **Per-second speed:** at rate 10 the timer gains 10 playback frames per wall
  second — real time. Rates observed: 10 (dominant), 8.5, 8, 7.5, 6.8, 6.5, 6, 5,
  4, 12, 15, 40 (map1_s03.c:1522 UFO1) — sub-10 = authored slow motion (LAST5's
  god-birth dolly 202→301 @6.5), >10 = fast forward. The decomp's own struct label
  "Playback frame duration at 30 FPS" (formats/dms.h:49) is the *authoring-grid*
  label; it contradicts the dominant rate-10 real-time evidence (LAST5's ~J voice
  timers match the XA line durations at rate 10 — e.g. msg 74 `~J0(3.4)` vs line
  4756 = 3.58 s, PoC tools/chara_voice_table.json), and the eng traces confirm
  rate-10 = wall-time. **The playback-law basis: 1 DMS playback frame = 1/rate
  seconds; rate 10 = "real time"; the 30 FPS label is a mislabel/authoring-grid
  residue with zero effect on the timer law.** (Which grid the authoring tool used
  is UNVERIFIABLE from this repo — no DMS authoring docs exist.)

### A.6 Voice sync (XA) — which side is tied to what

- **Fire:** the mapmsg chain — `Event_DisplayMapMsgWithAudio` fires
  `SD_Call(audioCmds[*audioIdx++])` on **each `Gfx_MapMsg_Draw` Finish return**
  (events_util.c:564-580; the INIT call also returns Finish, map_msg.c:120) — i.e.
  voice starts are tied to **script-step/page-finish ticks**, not to wall time.
  Direct `SD_Call(Sfx_XaAudio*)` rows fire at their case entry (e.g. LAST5
  func_800E7380 case 0, map7_s03_3.c:7104).
- **Page duration:** a voice page arms `g_SysWork.mapMsgTimer` from the `~J…`
  directive in **Q12 seconds** (text_draw.c:796-848, e.g. `~J0(3.4)` → Q12(3.4))
  and counts it down by **`g_DeltaTimeRaw`** per tick (map_msg.c:159-163) —
  dt-integrated, wall-exact. **The message is HELD while the XA loads**
  (map_msg.c:122-135: `Sd_AudioStreamingCheck() == XaLoadPending → break` — no
  rollout, no countdown), plus a one-tick `loadAudio` lead.
- **Stop/end:** `SD_Call(19)` arms the 4-state stop machine (FadeOut −24/tick →
  Mute → PauseDisc → Cleanup, sd_call.c:1088-1142) advanced **one state per
  `Sd_TaskPoolExecute`, i.e. per MainLoop iteration** (~30 Hz); the load walk is 8
  states, one per iteration (sd_call.c:860-1040). The line's end is the
  **vblank-count auto-stop**: `xaAudioLength = gSDXATable[idx].audioLength + 32`
  (sd_call.c:935; PAL converts ×5/6 at :938 — proving the unit is **60 Hz
  vblanks**), compared against `VSync(SyncMode_Count) − vSyncTimeSinceBoot`
  (sd_call.c:1732-1736, auto-stop :1785-1796) — **wall-clock, independent of
  sysState** (a line fired near a cutscene's end keeps playing into gameplay).
- **So:** voice *starts* live in the tick domain (page-finish ticks + the XA-load
  hold), voice *ends* live in the vblank domain. Desync appears when either domain
  is modeled at the wrong rate — both happen in the port (see C/E).

### A.7 Tick-count-keyed vs dt-integrated engine laws (the classifier that matters)

| law | engine form | domain |
|---|---|---|
| DMS timer advance | `Q12_MULT_PRECISE(dt, rate)` (Event_CutsceneTimerAdvance.h:28) | dt-integrated |
| `Event_WaitTimer` | `sysStateStepData[1] += g_DeltaTimeRaw` (events_util.c:88-95) | dt-integrated |
| mapmsg `~J` countdown | `-= g_DeltaTimeRaw` (map_msg.c:161) | dt-integrated |
| screen fade | `+= Q12_MULT_PRECISE(timestep, g_DeltaTimeRaw)` (fade.c:83/:125) | dt-integrated |
| cutscene border shade | `± Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 1.0f)` (cutscene_border.c:133/:153) | dt-integrated |
| finale fx scroll | `+= Q12_MULT_PRECISE(g_DeltaTime, Q12(2.67f))` (map7_s03_3.c:8261) | dt-integrated |
| **mapmsg text rollout** | **`displayLength += ROLLOUT_ADVANCE(=2)` per tick, NTSC** (map_msg.c:46, :91, :154; MAP_MESSAGE_DISPLAY_ALL_LENGTH=400, map_msg.h:8) | **tick-count-keyed** |
| **XA load/stop task walks** | **one state per MainLoop iteration** (sd_call.c:1088-1142 via Sd_TaskPoolExecute :1686-1714) | **tick-count-keyed** |
| one-tick stepInc chains / case entries | per tick (game.h SysWork_StateStep*) | tick-count-keyed |

(The PAL rollout conversion at map_msg.c:147-152 — `displayLengthInc +=
g_DeltaTimeRaw; displayLength = Q12_MULT(displayLengthInc, 60)` — integrates to
**~60 units/second at 25 Hz**, matching NTSC's 2×30: the authored rollout speed is
60 units/s, i.e. a 400-unit full rollout in ~6.7 s — a cross-check that the NTSC
cutscene tick is ~30 Hz, not 60.)

---

## (B) THE PORT CLOCK CHAIN (PoC — cited)

### B.1 The W155 tick law

- `sh1_dms_cutscene_tick_dt(k) = ((k*263*1063)>>12)/4096` — the 68/136/204/273
  ladder (sh1_dms.c:7814-7819); `sh1_dms_cutscene_tick_nominal() = 68/4096`
  (sh1_dms.c:7823-7826). The W155 rationale block (sh1_dms.c:7796-7812,
  duplicated at sh1_playback_selfview.c:50-52, sh1_preview.c:217-229,
  sh1_main.c:413-459/:7727-7737) claims the cutscene domain is
  `GameState_MapEvent` with `g_IntervalVBlanks = 1` → **60 nominal ticks/s of
  dt=68** ("the engine's own truncation, 0.99609 s per wall second").
  **That citation is wrong twice:** (1) `GameState_MapEvent` has no entry path
  (A.3); (2) the real path's vsync branch (game_main.c:258-263) doesn't consult
  `g_IntervalVBlanks` at all — and the measured cadence is ~30 Hz/136 (A.4).
- **Timer advance law (verbatim):** `sem_timer_after_advance` / walk block (b):
  `p->timerQ12 += DMS_Q12_MULT_PRECISE(DMS_DT_Q12(dt), t->rateQ12)` with the
  clamp-up/cap/autoAdvance bools (sh1_dms.c:4652-4665, :6642-6715) — the engine
  law faithfully, with `dt` supplied by the caller.
- **Wait law (c):** `semWaitAcc += DMS_DT_Q12(dt)` vs the Q12 delay
  (sh1_dms.c:6873-6921) — dt-integrated ✓.
- **Fallback rate:** `--cutscene-rate` default **10.0** (sh1_main.c:3101) feeds
  `p->rateQ12` for the no-semantics table walk only (sh1_dms.c:7265, :7347+); the
  semantics walk uses the per-step row rates.

### B.2 The four tick paths (measured cadence, current tree)

| path | walk calls/s | dt per call | timer @rate10 | cite |
|---|---|---|---|---|
| **LIVE window, default `--fps 30`** | **~30.0** | **136** (the k=2 ladder rung: ONE update consumes 2 vblanks) | 40800 Q12/s ≈ eng | sh1_preview.c:216-341 (esp. :241-260, :320-326); sh1_main.c:2049/:2698 (30 Hz present), maxFps default 30 (sh1_main.c:3034) |
| LIVE window, `--fps 60` | ~60.0 | 68 (k=1) | 40960 Q12/s | same |
| **`--audio-dump`** (`dump_cs_tick`) | **60.24** | **68** | 40960 Q12/s | sh1_main.c:436-502 (esp. :459-463: `while (s_tickAcc >= tickDt) sh1_dms_player_step(&g_cutPlayer, tickDt)`) |
| **`--shot` / `--benchmark` / `--r2shot`** | **60.24** | **68** | 40960 Q12/s | sh1_main.c:7736-7761, :7450-7471 |

The DMS timeline is wall-exact on every path (60.24×68 = 30×136 = 4080…4096 Q12/s
≈ 10 frames/s at rate 10) — **the cutscene *content* is not visually sped up on the
timeline axis anywhere**. What differs is the **tick grid**: the live window at the
default 30 fps present accidentally lands on the engine's measured 30 Hz/136 grid,
while the dump/shot paths run the walk at **60.24 Hz/68** — 2.008× the engine's tick
frequency.

### B.3 The port's per-tick consumers (which laws ride the grid)

- **Text rollout:** `m->displayLength += MAPMSG_ROLLOUT_ADVANCE(=2)` per
  `sh1_mapmsg_tick` call (sh1_mapmsg.c:105-106, :531-534) — tick-count-keyed like
  the engine → **2× fast on the 60 Hz paths** (120.5 units/s vs the engine's 60),
  correct on the live 30 Hz path.
- **mapmsg `~J` countdown:** `m->timerQ12 -= (int32_t)(dt*4096.0)` (sh1_mapmsg.c:539-542)
  — dt-integrated ✓ (wall-exact on any grid).
- **XA stream clock:** `g_dlgStreamLeft -= dt*60` per walk call
  (sh1_audio.c:5252-5254); armed `= engineTicks + 32` (sh1_audio.c:5143-5153) —
  engineTicks is the table's `audioLength` in 60 Hz vblanks (verified:
  engineTicks/durationSec = 60.000 over 617 rows, tools/chara_voice_table.json;
  sd_call.c:935/:938). At 60.24 calls/s × 0.996 = **60.0 vblanks/s — wall-correct** ✓.
- **XA load/stop task walks + the stop machine:** one state **per walk call**
  (sh1_audio.c:5264-5327: `g_xaStopTicks--`, `g_xaLoadTicks--` per call; the
  FadeOut −24/tick machine) — tick-count-keyed → **2× fast on the 60 Hz paths**
  (the XaPlaying/XaLoadPending windows close in half the engine's wall time),
  correct on the live 30 Hz path.
- **Border/fade machines:** `dtQ12 = (int32_t)(dt*4096)` per call
  (sh1_playback_selfview.c:612-621; sh1_main.c:496-500) — dt-integrated ✓.
- **Bed `at`/`stopAt` + events[] XA rows:** keyed to `timerQ12/4096` DMS seconds
  (sh1_audio.c:5330-5390) — timeline-keyed, wall-exact ✓.
- **Lightning/fx:** `sh1_lightning_set_dt(dt)` per walk call (sh1_dms.c:6152-6155)
  — dt-carried ✓.

### B.4 The port's voice-start model (all paths)

`sem_fire_next` fires `audioCmds[cursor++]` through `sh1_audio_sd_call` at each
page Finish (sh1_dms.c:4731-4759, walk block (a) sh1_dms.c:6505-6639); the XA fire
is **synchronous** (the documented W122 approximation — "the engine's audible start
is EnableAudio, ~the teardown+load walk later", sh1_audio.c:5223-5227), and
**`sh1_mapmsg_tick` has NO equivalent of the engine's XaLoadPending hold**
(map_msg.c:122-135 vs sh1_mapmsg.c:526-542 — no such branch). The port's page
countdown starts immediately; the engine's starts only once the line is actually
streaming.

---

## (C) DIVERGENCE TABLE + THE 1.75–1.9× ARITHMETIC

| link | ENGINE (cited) | PORT (cited) | divergence |
|---|---|---|---|
| dt source | hblank-measured per iteration: `(vCount×1063)>>12`, vCount=MIN(GsGetVcount(),1052) (game_main.c:287-295) | fixed per-path: 68/4096 (dump/shot) or the k-ladder (live) (sh1_dms.c:7814-7826, sh1_preview.c:241-260, sh1_main.c:459-463/:7736) | same wall integral; different grid |
| cutscene tick rate | **~30 Hz measured** (A.4 anchors) | 60.24 Hz (dump/shot) / ~30 Hz (live@30fps) | **2.008× on dump/shot** |
| cutscene dt | **136** | 68 (dump/shot) / 136 (live@30fps) | — |
| cited cutscene state | InGame + SysState_EventCallback(10) (game_sys_states.c:812-813, map_events.c rows) | "GameState_MapEvent, interval=1" (sh1_dms.c:7796-7812 etc.) | **the port's citation is a dead state** |
| DMS timeline speed | rate frames/s, wall-exact, 0.4% under-run | identical law, wall-exact (40960 vs 40800 Q12/s @rate10) | +0.4% (negligible) |
| text rollout | 2/tick @ ~30 Hz = 60 units/s (map_msg.c:46/:154) | 2/tick @60.24 = 120.5 units/s on dump/shot (sh1_mapmsg.c:532) | **2× text speed** on dump/shot |
| XA task walks | 1 state/iteration @ ~30 Hz (sd_call.c:1088-1142) | 1 state/walk-call @60.24 (sh1_audio.c:5264-5275) | **2× fast** on dump/shot |
| XA line length | audioLength+32 vblanks, wall (sd_call.c:935, :1732-1796) | engineTicks+32, −=dt×60 (sh1_audio.c:5149/:5254) | ✓ wall-correct |
| page XA-load hold | hold while XaLoadPending + 1 lead tick (map_msg.c:122-135) | **absent** (sh1_mapmsg.c:526-542) | **page ~0.4 s short / line fires early (all paths)** |
| voice end past cutscene END | line plays out (vblank auto-stop is sysState-independent) | ended-edge room restore → `sh1_audio_parse` → pool freed (sh1_main.c:302-304/:279-293; sh1_audio.c:2738-2739, cs_pool_reset :3021-3046) | **in-flight line cut at END** |

### The arithmetic (python3, shown in the session log)

- Pure dt-integrated grid ratio: `(1/(68/4096))/30 = 2.008` — the port's dump/shot
  walk fires 2.008× the engine's ticks for the same wall content.
- **W175's LAST12 anchor fits exactly:** the status-95 phase is 2.0 s of dt-integrated
  ANM → eng 2.0×30 = 60 ticks + ~5 fixed latch ticks = **65**; port 2.0×60.24 =
  120.5 + ~4 = **124**. 124/65 = **1.908** — the measured "~1.9 port rate" is the
  2.008 grid diluted by tick-count-invariant overhead.
- **NURSE2 whole-run:** the driver's dt-integrated wall (timer motion 135 frames @10
  = 13.5 s + 0.3 s wait + 4.0 s fade + 2.0 s wait ≈ 19.8-20.3 s + ~20 fixed ticks)
  gives eng ≈ 30×20.3+20 ≈ 630 (measured **694**, WORKLOG.md:17831 — the extra ~60
  ticks are consistent with light-frame 60 Hz phases and/or the trace's NURSE1
  pre-roll contamination noted at WORKLOG.md:17096 — **UNVERIFIED**, the eng trace
  files are not in this sandbox) and port ≈ 60.24×20.3+20 ≈ **1243** (measured
  **~1225**, WORKLOG.md:17871). Ratio 1225/694 = **1.765** = 2.008 diluted by
  fixed-tick segments + the eng's faster light phases.
- **Does the port "run 1.75–1.9× the eng tick rate" mean the cutscene plays 1.75–1.9×
  fast? NO.** The DMS camera/actor timeline is wall-exact on both. The 1.75–1.9× is
  purely the tick-grid ratio (harness-visible in steptrace/cmpsteps line counts), and
  the user-visible "sped up" components are the tick-count-keyed *secondary* laws
  (text rollout 2×, XA walks 2×, pacing of one-tick steps) on the dump/shot paths,
  plus the wall-clock voice-timing bugs of B.4/C-last-two-rows on all paths.

---

## (D) ROOT-CAUSE HYPOTHESES, RANKED

1. **[CONFIRMED, code+measurement] The W155 tick-domain model is wrong: the port's
   dump/shot cutscene grid is 60.24 Hz/68 where the engine measures ~30 Hz/136.**
   Evidence for: the W155 citation chain rests on `GameState_MapEvent` — a state
   with **no entry path** in the entire src (A.3); the real path's vsync branch
   (game_main.c:258-263) waits exactly one vblank but the measured iteration is
   2 vblanks (four independent eng anchors, A.4); the W175 tick-count ratios
   (1.908 = exactly the 2.008 grid diluted; 1.765 whole-run). Evidence against:
   none found. This explains the W163/W175 "rate question" and the dump-path
   "sped up" *feel* (2× text, 2× fx-walk pacing).
2. **[CONFIRMED, code] The XA-load hold is missing from the port's mapmsg tick**
   (map_msg.c:122-135 vs sh1_mapmsg.c:526-542): each voice page's countdown starts
   ~0.3–0.5 s early and each line's audible start is synchronous — lines fire
   progressively early in long chains (LAST5's 10-page D_800ED898 chain ≈ 3–4 s
   cumulative) — "voices skip ahead" on **all** paths including the deployed app.
   Compounded by (3).
3. **[CONFIRMED, data] Data-only voice payloads:** LAST5's opening XA
   `SD_Call(Sfx_XaAudio602)=4698` (map7_s03_3.c:7104) and its twin 4696 were still
   data-only as of W134 (WORKLOG.md:14972: "the 4696/4698 registration rows (the
   MAR/SIBYL staging row — 2 data-only lines)") — the line never plays in the port
   → the literal "voiceline skipped". (Current payload state lives in the chara GLB
   embeds — not re-verifiable in this sandbox; the ids ARE in
   tools/chara_voice_table.json with durations 10.25 s/12.82 s.)
4. **[CONFIRMED, code] The ended-edge audio restore kills an in-flight line**
   (B.4/C table last row): the engine plays a late-fired line out past the
   cutscene's end (the vblank auto-stop is sysState-independent, sd_call.c:1732-1796);
   the port's `sh1_cutscene_audio_end` → room re-parse → pool free cuts it
   (e.g. NURSE2's 4662 = 9.23 s fired at ~15 s into a ~20 s scene → ~4 s cut).
5. **[REFUTED] "The DMS timeline itself runs 1.75–1.9× fast."** The timer law is
   dt-integrated and wall-exact on every port path (B.2/B.3); the measurement is a
   tick-COUNT ratio, not a wall-speed ratio.
6. **[REFUTED] "Q12_MULT vs Q12_MULT_PRECISE rounding."** Identical on all reachable
   dt×rate products (A.5); both floor.
7. **[PARTIALLY, historical] The pre-W155 136/30 grid** was accused of running
   "tick-count-keyed laws at HALF the engine's frequency" (WORKLOG.md:16716) —
   per A.4 that grid was actually **correct** for the DMS-heavy phases; W155's
   "fix" introduced the 2× error on the dump/shot paths. (The live window's
   effective behavior changed little: one 136-update per 33 ms frame before and
   after, via the ladder.)

---

## (E) THE LAST5 VOICELINE SKIP (task 3)

**Engine side** (map7_s03/map7_s03_3.c):
- `func_800E70F0` (:7009-7076, the primary player, fnGroup 0): case 0 boots
  (`Dms_HeaderFixOffsets(FS_BUFFER_18)` :7015, `g_Cutscene_Timer=0` :7018,
  `g_Cutscene_MapMsgAudioIdx=0` :7019); msgs **74/76/78/80** with
  `D_800ED88C = [4756, 4758, 4791, 4740, 4705, 4695]` (:7029/:7033/:7038/:7044 —
  one `SD_Call` per page Finish, events_util.c:564-580); timer rows 2→33 @10
  msg-gated (:7039), 2→41 (:7051), 42→68 (:7055); fade (:7059); default:
  `D_800F4805++` (:7064, the master-chain advance).
- `func_800E7380` (:7082-7221, the continuation, fnGroup 1): case 0
  `SD_Call(Sfx_XaAudio602)` **=4698** (:7104) + `g_Cutscene_Timer=Q12(69)` (:7102);
  case 1 timer 69→143 @6.8 + `AwaitAnimEnd(NPC4)` (:7111-7112); case 2 same row
  autoAdv + **`if (steps[0] != 2) SD_Call(19)`** (:7116-7121 — the XA stop on the
  exit tick); case 3/4 msgs **82/84** with `D_800ED898 = [4808, 4803, 4790, 4810,
  4779, 4798, 4789, 4755, 4797, 0]` (:7126/:7130); case 6 timer 145→201 @12 +
  the timer_C6 ramp (:7145-7151); case 8/9/10 msgs **86/87/90** + timer 202→301
  @6.5 (:7162-7173); case 11 the ENDC queue (:7176-7182); case 12 fade (:7185);
  default `D_800F4805++` (:7189-7193).
- Voice timing: each page's `~J` timer ≈ its line's duration (msg 74 `~J0(3.4)` vs
  line 4756 = 3.58 s; `~J0(3.0)` vs 4758 = 3.48 s — the engine authors a slight
  tail-cut), the page holds through the XA load (map_msg.c:122-135), the line ends
  by the vblank auto-stop or the page-advance `SD_Call(19)` (map_msg.c:183-186/:236).

**Port side:**
- The schedule is faithful: `driver_semantics.json` `drivers.LAST5` carries both fn
  groups' timerSteps (rates 10/10/10/6.8/12/6.5/6.5/6.5/6.5 — matching the decomp
  rows), msgs 74-90 with `audioCmds` + the 16-entry read-past `audioAdjacent`
  window (the W127/F9 law), `sfxCalls` {4698 @fn1 step 0} and {19 @fn1 step 2,
  `atExit: true}` (the `steps[0] != 2` form), `skipGates: []` (correct — the eng
  drivers have no Pad-skip check). The walk fires `sem_fire_next` per page Finish
  (sh1_dms.c:6505-6639), `sem_leave_step` handles the atExit 19.
- **The mismatches (exact):**
  1. **4698 fires into nothing** — data-only payload (hypothesis 3): the opening
     "Freeze!" line (10.25 s) is silent; the subsequent `SD_Call(19)` at step-2
     exit arms a stop machine with nothing to stop, and the audio-check ladder
     never shows XaPlaying for it.
  2. **Every page fires its line early** (hypothesis 2): no XaLoadPending hold in
     `sh1_mapmsg_tick` — the D_800ED898 chain (9 lines over msgs 82-90) walks
     ~0.3-0.4 s/page ahead of the engine, and with the synchronous fire each line
     is *audible* ~0.27 s earlier still (the engine's audible start is EnableAudio,
     8 load-walk iterations later). Cumulative ≈ 3-4 s by msg 90 — the owner's
     "starts ok, then the voicelines skip".
  3. **On the dump/shot paths the tick-keyed pieces run 2×** (hypothesis 1): the
     rollout slams in at 120 units/s and the stop machine fades lines at 2× —
     audibly abrupt ("bug out").
  4. **Scrub/skip safety:** no crash path found in the current tree — the chain
     array is 64 (SH1_DMS_SEM_PAGES, sh1_dms.c:763-764, the W134-A4 chain[8]
     overflow fix), the walk stands down after `ended` (sh1_dms.c:6157-6171, the
     W143 stand-down), the scrub re-arms audio via `sh1_cutscene_audio_rearm`
     (sh1_main.c:312-324) which re-parses and resets the events[] fired latches.
     The historical "app crashes" (W134/W143) is fixed; the standing
     `skip_gate_test.py` FAIL on pristine main (WORKLOG.md:17869-17870, OPEN's
     RESET form) is a skip-gate logic bug, not a clock/audio crash.

---

## (F) PROPOSED FIX DIRECTION (not implemented)

1. **Re-derive the cutscene tick domain from the measurement, not the dead-state
   citation:** make the dump/shot paths (`dump_cs_tick`, the `--shot`/`--benchmark`/
   `--r2shot` loops) walk at the engine's measured cutscene cadence — 30 Hz grid,
   dt=136 (the k=2 ladder rung) — i.e. either restore the pre-W155 1/30 grid for
   the walk cadence or make those paths consume 2 vblanks per single
   `sh1_dms_player_step(136/4096)` call exactly like `live_advance`'s k=2 case
   already does. Keep the 68-rung ladder for genuine 1-vblank catch-up. This one
   change collapses the 2.008× grid divergence (text rollout, XA walks, step
   pacing) and makes the W175 tick-count comparison ~1.0×.
   *Precondition:* re-run the eng emulator battery (the harness of WORKLOG.md:17811-17827)
   to confirm the ~30 Hz figure per driver before committing — the four anchors are
   strong but were quoted from prior sessions' traces.
2. **Add the XA-load hold to the page law:** mirror map_msg.c:122-135 — hold the
   page (no rollout, no `~J` countdown) while the port's XA check is
   load-pending/task-pending, plus the one-tick `loadAudio` lead, and delay the
   audible key-on by the load-walk window (or model the walk's EnableAudio edge as
   the audible start). This fixes the per-page early-fire on ALL paths.
3. **Stage the 4696/4698 payloads** (the MAR/SIBYL staging row) into the chara GLB
   embeds — a corpus/factory fix, already tracked as the W134 REMAINS.
4. **Let a late-fired XA line play out past the cutscene END:** defer the pool
   reset on the ended edge until the stream clock expires (the engine's law), or
   exclude the dialogue voices from `cutscene_audio_room_restore`.
5. **File the W163/W175 rate question as resolved-by-#1** and re-baseline the
   cmpsteps/cmpanim harnesses (their per-step tick pairings will shift by ~2× when
   the grid is corrected).

---

### Appendix — key file:line index

Engine: game_main.c:127-136 (constants), :162-302 (MainLoop), :256-289 (vsync
branches), :287-295 (dt law) • game_sys_states.c:62 (Cpy), :90 (interval=2),
:101-118 (capture+zero), :705/:710/:812-813/:818/:825 (restores + the EventCallback
dispatch), :1028-1042 (the dead MapEvent state) • game.h:135-153 (SysState enum)
• events_main.c:203-207 • events_util.c:88-95 (WaitTimer), :564-580 (msg audio),
:825/:1055/:1153 (dt zeroes) • Event_CutsceneTimerAdvance.h:17-43 • dms.c:220-254,
:285-318 • formats/dms.h:46-50 • fixed_point.h:85-96 • map_msg.c:39-47/:91/:122-163/
:183-187/:229-243 • text_draw.c:796-848 • fade.c:50-151 • cutscene_border.c:127-183
• sd_call.c:828-850/:935/:938/:1088-1142/:1686-1714/:1732-1796 • map7_s03_3.c:5187-5254
(shared updater), :7009-7076/:7082-7221 (LAST5 pair) • map7_s03/map_events.c:3-68.

Port: sh1_dms.c:60-65 (the 136 comment), :4652-4665 (timer preview), :6150-6171
(walk top), :6505-6715 (msg + timer blocks), :6873-6921 (wait), :7237-7265
(player_step), :7796-7826 (W155 law + ladder) • sh1_preview.c:216-341 (live_advance)
• sh1_main.c:413-502 (dump_cs_tick), :3101 (rate default 10.0), :7736-7761 (shot
loop) • sh1_playback_selfview.c:50-55, :553-621 (the live cutscene frame) •
sh1_audio.c:431-436/:5143-5153/:5219-5221/:5252-5327 (XA clock + walks),
:5330-5390 (timeline rows), :2738-2739/:3021-3046 (parse/pool reset), :4912-4918
(disarm) • sh1_mapmsg.c:105-106/:472-489/:526-542 • tools/chara_voice_table.json
(engineTicks = 60 Hz vblanks, 617 rows @ 60.000/s) • tools/driver_semantics.json
drivers.LAST5.

Measurements quoted: PoC WORKLOG.md:16663 (the emulator), :16670 (fade/border fix,
29 s AMUSE1), :16716 (W155 root-cause-1 claim), :17010 (AMUSE1 T415), :17071
(NURSE2 t228/t299, step-13 122 ticks), :17090-17096 (781-vs-122, the E_PRE
contamination note), :17831-17847 (W175: 694 ticks, tick 693), :17864 (124/65),
:17871-17873 (the 1.75-1.9× measurement), :14962-14972 (the owner's LAST5 report +
the 4696/4698 REMAINS).

**UNVERIFIED items (stated):** (i) the eng emulator's internal timing model (not in
this sandbox) — the 30 Hz figure rests on the four quoted anchors; (ii) the exact
blend of fixed-tick overhead vs light-frame 60 Hz phases vs trace pre-roll inside
the 1.765 whole-run ratio; (iii) the current payload state of 4696/4698 in the
shipped chara GLB embeds; (iv) the DMS authoring-tool frame grid (the "30 FPS"
label) — no effect on any playback law.
