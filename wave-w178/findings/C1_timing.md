# C1 — CUTSCENE TIMING / VOICE-DESYNC AUDIT (Wave W178, section C1)

Scope: timer advance law, msg-gated blocking, walk tick law, gate re-run semantics, XA stop/skip.
Status: COMPLETE. All decomp cites verified by direct read of
/home/z/my-project/repos/silent-hill-decomp (the LAW). Port = /home/z/my-project/repos/PoC @ main.

---

## (a) GROUND TRUTH (decomp, verbatim)

### a.1 The frame clock (dt) — `src/bodyprog/sys/game_main.c:127-136, 282-295`
```c
#define H_BLANKS_PER_SECOND               15780
#define H_BLANKS_PER_TICK                 (H_BLANKS_PER_SECOND / TICKS_PER_SECOND)                    // 263
#define H_BLANKS_PER_FRAME_MIN            (H_BLANKS_PER_SECOND / TICKS_PER_SECOND_MIN)                // 1052
#define H_BLANKS_Q12_TO_SEC_SCALE         (s32)(H_BLANKS_TO_SEC_CONVERSION_FACTOR * (float)Q12(1.0f)) // 1063
...
// Update delta time.
g_DeltaTime    = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE);      // game_main.c:292  (32-bit (a*b)>>12)
g_DeltaTimeRaw = Q12_MULT(vCountCopy, H_BLANKS_Q12_TO_SEC_SCALE);   // game_main.c:293
```
- `vCount = MIN(GsGetVcount(), 1052)` (game_main.c:287) — a 1-vblank frame: 263 h-blanks → `(263*1063)>>12 = 68`
  Q12 (≈1/60.24 s). 2 vblanks: `(526*1063)>>12 = 136`. 3: `204`. 4 (the 1052 cap): `(1052*1063)>>12 = 273`
  (single truncation: 1118276>>12 = 273, i.e. 272+1 — the SINGLE-TRUNCATION LAW: one dt multiply per frame
  over the *accumulated* h-blank count, not per-vblank).
- `Q12_MULT` = 32-bit `((a)*(b))>>12` (fixed_point.h:85-86); `Q12_MULT_PRECISE` = 64-bit (fixed_point.h:95-96).
- `V_BLANKS_MAX 4`, `g_VBlanks = MIN(g_VBlanks, 4)` (game_main.c:136, 250/284) — the vblank counter is capped at 4.
- `g_DeltaTime` is reset EVERY frame at MainLoop level BEFORE the game-state update (game_main.c:292).

### a.2 The MapEvent tick grid — `src/bodyprog/events/game_sys_states.c:1028-1042`
```c
void GameState_MapEvent_Update(void) // 0x8003AA4C
{
    if (g_GameWork.gameStateSteps[0] == 0)
    {
        g_IntervalVBlanks = 1;              // <- MapEvent = 1 vblank/tick = 60 Hz grid
        ...
    g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]();
```
The map-event driver fn is re-invoked once per 60 Hz tick.

### a.3 Event_CutsceneTimerAdvance — `include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43` (verbatim)
```c
void Event_CutsceneTimerAdvance(q19_12* timer, q19_12 rate, q19_12 startTime, q19_12 endTime,
                                bool clampToEnd, bool autoAdvance)
{
    // Clamp timer to min.
    if (*timer < startTime)
    {
        *timer = startTime;
        return;                     // <- clamp-up tick does NOT advance
    }
    // Increment timer.
    *timer += Q12_MULT_PRECISE(g_DeltaTime, rate);
    // End timer and increment state step.
    if (*timer > endTime)
    {
        if (clampToEnd) { *timer = endTime; }
        if (autoAdvance) { SysWork_StateStepIncrement(0); }
    }
}
```
- advance = `Q12_MULT_PRECISE(g_DeltaTime, rate)` — SCALED dt (`g_DeltaTime`), 64-bit precise.
- `> endTime` (strictly), clamp optional, autoAdvance optional. Rate is "DMS frames per second"
  (e.g. Q12(10.0f) → 10 DMS frames/s ≈ the DMS 30-frame grid at 1/3 speed).
- PER-MAP dt SCALERS exist and multiply the whole driver timeline:
  - `map7_s01_2.c:2075,2080`: `g_DeltaTime = g_DeltaTime >> 1;` (case tail — halves dt for the rest of the frame)
  - `map3_s02_2.c:190`: `g_DeltaTime = (g_DeltaTime * 4) / 5;` (0.8x)
  - `map3_s00_2.c:142`: `g_DeltaTime = Q12_MULT_PRECISE(g_DeltaTime, Q12(1.5f));` (1.5x)
  - `map6_s04_2.c:3317`: `g_DeltaTime = Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.65f);` (0.65x)
  - `map0_s00_2.c:847-861`: `g_DeltaTime = DIV_FAST(g_DeltaTime, 2);` (0.5x, x3 sites)

### a.4 The step machine + re-run law
- `events_util.c:18-49` (doc block): the case body for `sysStateSteps[0]` RE-RUNS every tick; helpers
  "wait" by returning without incrementing.
- `game.h:448-468` SysWork_StateStepIncrement(0): `stepData[0]=0; steps[1]=0; stepData[1]=0; steps[2]=0; steps[0]++`
  — incrementing step 0 CLEARS stepData[0]/[1] and sub-steps (fresh wait timer per step).
- `events_util.c:88-95` Event_WaitTimer: `stepData[1] += g_DeltaTimeRaw` (**RAW dt**), advance when `delay < stepData[1]` (strictly).

### a.5 The msg page / XA gate — `src/bodyprog/text/map_msg.c` + `events_util.c:564-580`
`Event_DisplayMapMsgWithAudio` (events_util.c:564-580, verbatim):
```c
g_SysWork.bgmStatusFlags |= BgmStatusFlag_VoiceDialog;
mapMsgState = Gfx_MapMsg_Draw(mapMsgIdx);
if (mapMsgState == MapMsgState_SelectEntry0) { SysWork_StateStepIncrement(0); }
else if (mapMsgState == MapMsgState_Finish)  { SD_Call(audioCmds[*audioIdx]); *audioIdx += 1; }
```
Gfx_MapMsg_Draw (map_msg.c:39-320) page laws:
- **First call** (new mapMsgIdx, `isMsgStringSet==false`, :81-120): arms `mapMsgTimer = NO_VALUE`,
  `MapMsgAudioType=None`, `loadAudio=true`, then **returns `MapMsgState_Finish`** (:120) → the FIRST
  `audioCmds[]` line fires on the msg's very first display tick.
- **XA-load blocking** (:122-139): while `BgmStatusFlag_VoiceDialog`:
  `if (Sd_AudioStreamingCheck() == AudioStreamingState_XaLoadPending) { loadAudio = false; break; }`
  (break → returns Idle — the page does not advance while the XA load is pending);
  `if (loadAudio) break;` (Idle) — the page chain also blocks while `loadAudio` is still true (i.e.
  until one XaLoadPending observation has been made).
- **Page timer** (:159-163): `if (AudioType != None && mapMsgTimer > 0) { mapMsgTimer -= g_DeltaTimeRaw; }`
  (**RAW dt**), clamped ≥0.
- **Page advance / auto-finish** (:229-284): advance when
  `(!(AudioType & MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG) && skip && maxIdx != 0) || (AudioType != None && mapMsgTimer == 0)`.
  - if `maxIdx != NO_VALUE` (a select prompt is up) → whole msg FINISHes (returns `selectedEntryIdx+1`).
  - else → next page: `g_MapMsg_CurrentIdx++`, `mapMsgTimer = maxIdx`(=NO_VALUE, re-armable),
    `displayLength=0`, and:
    - `AudioType == MapMsgAudioType_VoiceStream` (~J2) → `loadAudio=false; return MapMsgState_Idle;` (:271-275)
      (single stream for the whole cutscene; NO audioCmd fired on page advance);
    - else → `SD_Call(19)` if VoiceDialog, `loadAudio=true`, **`return MapMsgState_Finish`** (:283)
      → THE NEXT `audioCmds[]` LINE FIRES on the page-advance tick.
- **Timer arming (~J tag)** — `text_draw.c:796-848` (Gfx_MapMsg_StringDraw, per-frame render):
  `~J<n>(<seconds>)`: `g_MapMsg_AudioType = arg+1` (map_msg.h:68-71: ~J0=1 VoiceClipUnskippable,
  ~J1=2 VoiceClipSkippable, ~J2=3 VoiceStream); if `mapMsgTimer == NO_VALUE` parse the parenthesized
  seconds (int + fraction, `Q12(digit)/10^fractionDigits`) into `g_SysWork.mapMsgTimer` (:802-839).
  `MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG = (1<<0)` — ~J0 and ~J2 are INPUT-UNSKIPPABLE.
- Final FINISH (:303-317): `isMsgStringSet=false`, `loadAudio=true` (re-arm for the next msg),
  returns `selectedEntryIdx + 1` (>=1 → also != Finish(0xFF)? no — Finish is 0; return codes:
  MapMsgState_Idle=0, then entry indices).

### a.6 XA skip/stop
- Input skip on a SKIPPABLE page (~J1) advances the page (:229) — the engine does NOT stop the XA line
  at page advance; the next audioCmds[] line is fired at the advance tick (a.5) which replaces the
  stream (SD_Call semantics). For UNSKIPPABLE (~J0/~J2) pages, input is ignored — only the page timer
  (the tagged audio length) advances.
- Whole-msg FINISH with VoiceDialog → `SD_Call(19)` (:185, :279) — the XA stop command (id 19).

### a.7 The split-form inline timer advance (a THIRD engine form, besides Event_CutsceneTimerAdvance and the handMin MIN() form)
```c
// map3_s00_2.c:186-191 (HP1F03, func_800D0CF8 case 4) — verbatim, 12 sites in this file:
g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(12.0f));
if (g_Cutscene_Timer > Q12(10.0f))
{
    g_Cutscene_Timer = Q12(10.0f);
    SysWork_StateStepIncrement(0);
}
// case 5 (:197-208): manual clamp-up `if (timer < Q12(11.0f)) timer = Q12(11.0f); else { += 10*dt; if (> 25) clamp }`
// map2_s01_2.c:263-490 (CHRC, func_800CED88) — the same form, 8 sites.
```
Same law as Event_CutsceneTimerAdvance (floor clamp-up tick does not advance; dt*rate; strict >; clamp; optional increment) — but written as separate statements, so the W152 `timerHandMin` regex (`= MIN(...)`, single statement, 19 sites/3 fns) does NOT match it.

### a.8 Per-driver dt scalers (g_DeltaTime mutations inside the cutscene drivers) — complete census
- `map3_s02_2.c:190` — **DWSTWY** (func_800D0608, the FIRST statement of the fn, every tick): `g_DeltaTime = (g_DeltaTime * 4) / 5;` → whole driver runs at 0.8x. Decomp's own comment: "Weird code that changes g_DeltaTime, some kind of 50Hz/60Hz conversion trick?" DWSTWY's timer is its OWN `D_800D1FEC` (not g_Cutscene_Timer), reset 0 at case 0 (:331), NO_VALUE at default (:370), DMS feed gated `D_800D1FEC >= 0` (:376).
- `map3_s00_2.c:140-143` — **HP1F03** (func_800D0CF8, pre-switch, steps 24..27): `g_DeltaTime = Q12_MULT_PRECISE(g_DeltaTime, Q12(1.5f));` → 1.5x those steps.
- `map6_s04_2.c:3317` — **LOOKAR** (func_800E558C case 2): `g_DeltaTime = Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.65f);` → 0.65x for the 0→22 @10 span.
- `map0_s00_2.c:847/854/861` — func_800DB26C cases 3/4/5 (the alley Cheryl event, NOT a DMS-driver fn): `DIV_FAST(g_DeltaTime, 2)`.
- `map7_s01_2.c:2075/2080` — func_800DCE20 cases 3-6 (crate/roaches event, not a DMS-driver fn): `g_DeltaTime >>= 1`.
- The page timer (`map_msg.c:161`) counts `g_DeltaTimeRaw` — the RAW dt — so the engine's voice pages always pace at real time while the driver timeline is scaled.

---

## (b) FINDINGS

### F1 (MAJOR, missing law — the sem walk's timer runs at unscaled dt; 3 DMS drivers have per-step/per-driver dt scalers in the engine)
- **Port**: `sh1_dms.c:6822` (and the handMin twin :6810, `sem_timer_after_advance` :4708, the tab walk :4595-4596) advance the timer with `DMS_Q12_MULT_PRECISE(DMS_DT_Q12(dt), t->rateQ12)` — dt is the walk's raw tick dt. `p->rateScaleQ12` (a runtime user-rate factor, default 1.0, sh1_dms.c:1306) is the only scale. Neither `tools/gen_driver_semantics.py` (CALL_PATTERNS has "timer"/"timerHandMin"/"timerHandMax" only — no `g_DeltaTime =` pattern) nor `driver_semantics.json` (timerSteps rows carry from/rate/cap/clamp/autoAdvance/handMin/floor only) carries any dt-scaler field; `gen_cutscene_drivers.py` emits none.
- **Engine**: a.8 — DWSTWY's whole timeline advances at dt×0.8 (map3_s02_2.c:190 runs BEFORE the timer rows :342/:347); LOOKAR's 0→22 span at dt×0.65 (map6_s04_2.c:3317 before :3318); HP1F03's steps 24-27 at dt×1.5 (map3_s00_2.c:142).
- **Divergence**: DWSTWY plays 25% fast in the port (engine 0→60@12 = 6.25 s with 0.8x dt = 7.8 s wall; port 6.25 s). LOOKAR's first span plays 53% fast (engine 22/(10×0.65) = 3.38 s; port 2.2 s). HP1F03's steps 24-27 play 33% slow in the port. The page/voice pacing (raw dt in the engine) is unchanged in both → the DMS camera/actor tracks drift out of sync with the voices exactly like the owner's report.
- **Correct behavior**: extract the per-step (or per-fn) dt multiplier into timerSteps (a `dtScaleQ12` field, default 4096) and multiply the advance — or fold it into the row's rate (the engine's law is `dt*rate` with the scaled dt, mathematically `dt*rate*scale` — but folding into rate loses the msg/wait asymmetry; the field should scale ONLY the driver-timer advance, NOT the wait/msg accumulators, which use g_DeltaTimeRaw and are already on raw dt in the port).
- **Evidence**: decomp cites in a.8; port cites above; WORKLOG grep for `0.65|DIV_FAST|>> 1` finds NO cutscene-scaler mention (only unrelated hits) — NOT a known remain.
- Confidence: CERTAIN (decomp lines read in full context; the port's walk + extractor + JSON read line-by-line).

### F2 (MAJOR, missing rows — the split-form inline timer advance (a.7) is extracted by NEITHER pattern; CHRC + HP1F03's DMS timelines are FROZEN in the semantics walk)
- **Port**: `driver_semantics.json` CHRC.timerSteps = [] (0 rows), HP1F03.timerSteps = [] — and the generated `sh1_dms_dr_tab.h` carries `k_semCTimers + 119, 0` (nTimers = 0) for HP1F03 (CHRC likewise). Both drivers DO have msgs (CHRC 12, HP1F03 11), so `semWalk` is TRUE (sh1_dms.c:7403-7405) and the LEGACY rate-table walks (`sh1_dms_tab_row_step`, which DO carry the rows via room_cutscene_table.json's `op:"add"` — CHRC 8 rows, HP1F03 12 rows) STAND DOWN. The walk's (b) block (sh1_dms.c:6769-6841) finds no `t` → the timer NEVER advances between timerSets.
- **Engine**: CHRC map2_s01_2.c:271/287/344/365/381/406/420/490; HP1F03 map3_s00_2.c:186/203/221/235/245/256/270/320/333/347/371/392 (a.7 verbatim). The engine walks e.g. HP1F03 0→10→11→25→109→110→111→112→174→182→220→242 across steps 4-29.
- **Divergence**: the port's DMS timer freezes at the timerSets' values (HP1F03: 0 through steps 1-14, 110 at 15-17, 111 at 18-29, 243 at 30+; CHRC: 0 through 18, 142, 166) — every DMS camera/actor sample frozen mid-pose for whole acts while the message pages/voices play at full pace → the literal "voices run ahead of the picture" symptom for both cutscenes. (W152's census — "no other `g_Cutscene_Timer = MIN(` site exists" — was scoped to the MIN() form and missed this third class; the W152/W154 validation's "HP1F03 7 / CHRC" step-distance residue is consistent with it but the frozen-timer root cause is not named in any WORKLOG remain.)
- **Correct behavior**: extend `gen_driver_semantics.py` with the split-form pattern (`g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(rate));` + the following `if (> Q12(cap)) { = Q12(cap); [SysWork_StateStepIncrement(0);] }` and the manual `if (< from) = from` clamp-up variants, including the `if (>= from)` gating form at map2_s01_2.c:344/381/406 and map3_s00_2.c:345) and emit them as timerSteps rows (the law is identical to Event_CutsceneTimerAdvance; fromQ12 via the manual clamp-up, autoAdvance via the presence of the increment, clampToEnd = true).
- **Evidence**: JSON + generated header dumps above (verified by direct parse); decomp sites in a.7; room_cutscene_table.json's `op:"add"` rows prove the legacy extractor saw the sites — only the SEMANTICS pipeline misses them.
- Confidence: CERTAIN.

### F3 (MAJOR, missing law — the msg page is FROZEN while the XA line loads (XaLoadPending) in the engine; the port's pages never wait for the line's load)
- **Engine**: map_msg.c:122-139 (verbatim in a.5): with `BgmStatusFlag_VoiceDialog` set (EVERY cutscene msg — Event_DisplayMapMsgWithAudio sets it, events_util.c:568), the page's displayLength AND mapMsgTimer do not advance until (1) one `Sd_AudioStreamingCheck() == AudioStreamingState_XaLoadPending` observation is made (the `loadAudio` latch) and (2) the load-pending state ends. On hardware that window = the XA task walk + the real CD seek (~hundreds of ms per line). The port's own W166 model of the load walk exists (`sh1_audio.c:5119-5121` — `g_xaTaskPending=1; g_xaLoadTicks=8`, `sh1_audio_dialogue_xa_check()` returns SH1_XA_CHK_LOAD_PENDING) but NOTHING consults it on the msg path.
- **Port**: `sh1_mapmsg.c` header explicitly documents the omission — "the XA voice-stream branch (BgmStatusFlag_VoiceDialog + Sd_Audio* streaming — map_msg.c:123-139): the cutscene drivers' ~J0 form is the no-voice path" — **the premise is FALSE**: the ~J0 form is exactly the VoiceDialog path in every cutscene (the flag is set before Gfx_MapMsg_Draw, not by the tag). `sh1_mapmsg_tick` (sh1_mapmsg.c:526-641) unconditionally advances displayLength and decrements the page timer from the fire tick onward; the walk's (a) gate (sh1_dms.c:6675-6713) ticks it once per walk tick with no load gate.
- **Divergence**: each page in the port ends (and fires the next audioCmds[] line) one full engine load-window EARLY; over 15-32 pages per cutscene the port's whole dialogue runs seconds ahead of the engine's — the "voices skip ahead" report. The engine's page = load-window + tagged ~J0 length; the port's = the tagged length only.
- **Correct behavior**: gate the page tick on the port's own XA state — hold the page (no displayLength/timer advance, no page advance) while `sh1_audio_dialogue_xa_check() == SH1_XA_CHK_LOAD_PENDING` (or while a stop task walks before the pending fire), mirroring map_msg.c:122-139; the port's 8-tick load walk + the stop-walk model give the deterministic form of the window (the true CD seek is hardware latency the port may model nominally — as it does elsewhere).
- **Evidence**: map_msg.c:122-139 read in full; sh1_mapmsg.c:87-89 (the false-premise comment) + :526-541 read in full; sh1_audio.c:5119-5246 read in full.
- Confidence: CERTAIN on the law + the false premise; the wall-clock magnitude of the hardware seek is the only estimated part.

### F4 (MODERATE — HP1F03's dt scaler compounds F2; note also DWSTWY's separate-timer law)
- Not a separate bug class: covered by F1/F2, but the fix for HP1F03 must land BOTH the 12 split-form rows AND the steps-24-27 ×1.5 scaler, or the port will jump from "frozen" to "9% fast" (the ×1.5 applies to steps 24-27's 175→182→220→242 spans). DWSTWY's fix must reset/NO_VALUE its OWN timer per the engine (`D_800D1FEC = 0` case 0, `= NO_VALUE` default, feed gate `>= 0`) — the port's single timerQ12 already carries the NO_VALUE sentinel law (W135-A4), so only the 0.8x scale is missing there.
- Confidence: CERTAIN (a.7/a.8 cites).

### F5 (MINOR/observation — the walk's wait accumulator is engine-exact; the Q12 truncation edge verified)
- Port sh1_dms.c:7004-7009: `semWaitAcc += (double)DMS_DT_Q12(dt); if (semWaitAcc > floor(w->seconds * 4096.0 + 1e-3))` vs engine events_util.c:90-94 (`stepData[1] += g_DeltaTimeRaw; if (delay < stepData[1])`). For delay Q12(0.3)=1228, dt=68: both advance on tick 19 (accum 1292 > 1228). VERIFIED-EQUIVALENT (incl. the Q12-truncated literal via the floor(+1e-3) form). Not a finding — recorded as verified-clean.

---

## (c) VERIFIED-CLEAN (this section is being filled; complete list at the end)

- **The W155 tick-domain law** (question 3): `sh1_dms_cutscene_tick_dt` (sh1_dms.c:7941-7953) = the engine's ladder `(MIN(k,4)*263*1063)>>12` → 68/136/204/273 Q12, single truncation, one update per frame; nominal 68 Q12 @60 ticks/s (GameState_MapEvent's g_IntervalVBlanks=1, game_sys_states.c:1032). All five consumers (live_advance sh1_preview.c:216-260, dump_cs_tick sh1_main.c:436-464, the r2shot loop :7449, the --shot loop :7736, live_done :1752) route the cutscene domain through it. VERBATIM vs game_main.c:127-136/282-295.
- **Timer rows, value-by-value, 17+ drivers** (question 1): NURSE1 (14 rows, incl. the map7_s02 twin), NURSE2 (14), HALLWAY (3), SIP (14), GARAGE1 (6), HSPTL5 (9), AQRM (11 across 2 fns), PARK (6 across 3 fns), AMUSE1 (7), AMUSE2 (21) + AMUSE2B (7, the container-swap tail), LOOKAR (2), DWSTWY (2), LAST12 (23 across fg0/fg1), LAST5 (10 across E70F0/E7380), ENDC/E8D20 (7), CAFE2 (7 handMin), OPEN (6 handMin), LOCKER (6 handMin + 4 floors) — every (from, rate, cap, clampToEnd, autoAdvance) triple in driver_semantics.json matches the decomp call site cited (spot-verified against the full Event_CutsceneTimerAdvance dumps of map7_s01_2, map7_s02_2, map6_s01_2, map5_s03_2, map4_s04_2, map4_s01_2, map6_s04_2, map7_s03_3).
- **The timer advance law itself** (question 1): sh1_dms_sem_walk (b) :6769-6841 = Event_CutsceneTimerAdvance.h:17-43 verbatim (clamp-up-no-advance, Q12_MULT_PRECISE(dt,rate), strict >, clampToEnd, autoAdvance); the handMin branch :6776-6818 = the MIN()+>=+MAX-floor law (W156/W170); `sem_timer_after_advance` :4704-4717 mirrors (b) exactly for the msg timer-ge guard.
- **Gate re-run semantics** (question 4): the W136-T2/W152 laws — the msg ticks EXACTLY once per game tick (:6683, guarded by the msgLive tick-boundary law :7344-7348); the msg-init tick runs the whole case body (no `return` — :6663-6674); a fired gate's tick ends at the case's break unless falls-1 (:7344-7348); stepInc is the trailing statement (:7313-7331); the wait/msg/timer concurrency of NURSE1 case 4 (map7_s01_2.c:273-277) is modeled. The ONE-advance-per-tick vs the engine's possible double-advance on exact-collision ticks is the documented F13 approximation (documented, in-code) — not a new finding.
- **XA stop/skip laws** (question 5): page advance → `sh1_audio_dialogue_xa_stop()` + `sem_fire_next` (:6684-6689) = map_msg.c:277-283's SD_Call(19)+Finish; the whole-msg FINISH → stop + SelectEntry0 advance (:6690-6697) = map_msg.c:178-187/:303-317; ~J0/~J2 pages are input-unskippable in both (the port's W103-A 1.0s take applies only to ~J-less input-gated pages — GARAGE1's class, a documented headless-replay approximation); the skip-gate xaStop rows (SQSU/HIDDEN1) and the END's SD_Call(19) are in place (:6261-6268, sem_end :5955); the first audioCmd fires on the msg's INIT tick (:6647-6658) = map_msg.c:120.
- **The ~J0 page-timer parse/arming** (question 2's timer half): sh1_mapmsg.c mapmsg_walk 'J' case = text_draw.c:796-848 verbatim (the '(' skip, the digit loop `value -= '0'-digit`, Q12 then /10^decimals, arm only at NO_VALUE, audioType = arg+1); the engine's one-tick rollout latch (rolloutDonePrev) and the chain-vs-finish discrimination (~E finishes, '\0' chains) are the documented V54/W117 laws and match map_msg.c:165-317.

### F6 (KNOWN-REMAIN CONFIRMED — KITCHEN1's anim-clock timeline)
- WORKLOG (W-session following the A1 audit, the famcmp wave) documents: "KITCHEN1's anim-sync law (map7_s02_2.c:1481-1560): the timersets ride `PLAYER_CHARA().model.anim.time - Q12(Player_AnimGetSomething())` and the case-4/case-7 increments are GUARDED by the anim-time thresholds (29.0/96.0 — the extractor emitted UNCONDITIONAL inc rows); needs the anim-clock-family extractor + consumer, ONE wave."
- Verified TRUE on current main: `driver_semantics.json` KITCHEN1 has timerSteps=0, timerSets {s0=None, s3=0.0} (a static write where the engine writes the LIVE anim time), stepInc=7 rows — while the engine (map7_s02_2.c:1484-1494, read directly) gates the increment on `anim.status & 1` and clamps the timer to 29 from `anim.time - Q12(Player_AnimGetSomething())`. The port's KITCHEN1 timeline is anim-blind. CONFIRMED KNOWN-REMAIN (do not re-file as new).

### F7 (KNOWN-REMAIN CONFIRMED — the owner's standing focus list)
- "NURSE1 short/no dialogue, dialogue missing, wrong length/speed" + "LAST5 voiceline skip->crash" (WORKLOG's standing REMAINS header) — the timing-path pieces of the class are exactly F1/F2/F3 above (the NURSE1 sandbox stall is separately documented as an environment property, W155).
- AMUSE1 msg39@6 (the room-GLB embed's missing row → the (a) gate sees NULL → the step's voice lines skip; W152's REMAINS list + W154's "msg acceptance" tracking) — CONFIRMED as the documented embed-staleness class, adjacent to C2's territory (the GLB embed), not re-filed here.
- The W103-A 1.0 s never-stall takes for ~J-less INPUT-gated pages (GARAGE1's plain texts) — documented in-code approximation (no controller in the headless replay). CONFIRMED documented, not a new finding.
- The F13 one-advance-per-tick approximation (the engine can double-advance on exact-collision ticks) — documented in-code (sh1_dms.c:4683-4692). CONFIRMED documented.
- W152's guard-scan remains (CAFE2's else-if ladder, HSPTL3/UFO5 fade guards, msgPlain 38-vs-44) — the w152_guard_scan.json list is still open per WORKLOG; the msg timerGe law (W161-F3) and the timer-guarded fades (W148) landed since. Not re-filed.

---

## (c) VERIFIED-CLEAN (complete)

1. **The walk tick law (Q3)** — the 60 Hz MapEvent grid, 68 Q12 nominal, the 68/136/204/273 V_BLANKS_MAX=4 single-truncation ladder, one update per presented frame; all five runtime consumers route through it (list in the first bullet above). The `1118276>>12 = 273` law is exact in `sh1_dms_cutscene_tick_dt`.
2. **The timer advance law (Q1)** — clamp-up-without-advance / Q12_MULT_PRECISE(dt, rate) / strict `>` / clampToEnd / autoAdvance, all three engine forms (Event_CutsceneTimerAdvance; handMin MIN()+>=+MAX-floor; the msg timerGe preview), applied per step; the twin-row MONOTONE class (NURSE2 101→152/101→142) is correct (W118-P0's fix stands).
3. **The per-step rate data (Q1)** — 17+ drivers' timer rows verified value-by-value vs the decomp call sites (list above; both map7_s01 and map7_s02 twins, the AMUSE2/AMUSE2B swap tail, the ending family's two-fn groups, the handMin drivers incl. LOCKER's 4 MAX floors).
4. **Gate re-run semantics (Q4)** — no stolen ticks (the msg-init tick runs the whole case body), no double-advance of the msg/timer (the msgLive tick-boundary law; the W136-T2/W152 block at the loop bottom), the falls-1/falls-0 same-tick law, stepInc as the trailing statement, the W127 audio-gate guard (NURSE2 case 14's gated increment).
5. **Message-gated blocking, the timer half (Q2)** — the ~J0 parse/arming (verbatim incl. the off-by-one '(' skip), the once-only arm at NO_VALUE, the rollout one-tick latch, ~E-finishes vs '\0'-chains, the audioType = arg+1 law, the input-unskippable bit (~J0/~J2), the page timer's raw-dt decrement (identical to the walk dt in the port's unscaled domain), the msg's one-tick-per-game-tick cadence law, the re-init on a different msgIdx, the frozen-display law between msg-carrying steps.
6. **XA fire/stop laws (Q5)** — audioCmds[0] on the init tick, the next line on each page-advance Finish, SD_Call(19) at page advance/whole-msg FINISH/END/skip-gates (where the engine has it), the read-past adjacent .data law (W127/F9), the W166 check ladder (None/Playing/LoadPending/TaskPending) for the drivers' exit gates, the W153-A stop machine's one-state-per-tick walk, the line-end auto-stop arming.
7. **The wait law** — Q12 accumulation in engine units, the strict `>` with the Q12-truncated literal (F5's arithmetic proof).

## (d) QUESTIONS

1. **F3's window length**: the engine's XaLoadPending window includes the real CD seek (CdlReadSync), which no decomp constant pins. Should the port gate pages on its own modeled task walk (stop-walk + 8-tick load ≈ deterministic ~0.2 s/line), or model a hardware seek (swanstation's CD seek timing could be consulted as the reference)? Either way the LAW (the freeze) is missing today, which is the finding; the exact window is a policy question for the fix PR.
2. **F1's scope**: the engine's dt scalers sit in the DRIVER fn (DWSTWY at the fn top) and thus scale EVERY g_DeltaTime consumer of that driver's tick (the timer, the timer_C6 ramps, any actor-motion math) — but NOT g_DeltaTimeRaw consumers (waits, msg pages, fades). The fix should apply the scale to the walk's timer + timer_C6 advances only, and leave semWaitAcc/the msg page on raw dt — confirm this split is the intended law.
3. **F2's extractor form**: the split-form has three sub-variants (plain += + if>cap+inc; the `if (< from) = from` else-advance clamp-up; the `if (>= from)` gate before the advance at map2_s01_2.c:344/381/406 + map3_s00_2.c:345-364). Should the rows carry the manual from-clamp as fromQ12 (recommended — the law is Event_CutsceneTimerAdvance's), or as a separate floorQ12? (The `>= from` gate variant has NO clamp-up — the timer holds below `from` — needs its own sub-form or the extraction will mis-time those steps.)
4. Is CHRC/HP1F03's frozen-timer class the root cause the owner sees in the "wrong length/speed" report, or is there a specific driver the owner replays most? (The three findings F1-F3 hit different drivers; a targeted A/B against the emulator harness would rank them.)

STATUS: COMPLETE (all five audit questions covered; ≥10 drivers traced end-to-end at the data level; the walk, mapmsg, extractor and XA clock read line-by-line).
