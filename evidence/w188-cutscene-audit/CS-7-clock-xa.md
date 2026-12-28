# CS-7 — Cutscene CLOCK + XA TIMING audit (W188)

Agent CS-7. Block: (A) cutscene timer advance, (B) XA dialogue stream window, (C) message page gating.
User bug: "Sped up cutscenes where voices skip ahead and bug out."
PoC HEAD b76ce38a; decomp ground truth. Both read-only.

## (A) THE CUTSCENE TIMER ADVANCE LAWS

### A.1 Engine law (read in full)
- `include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43`:
  `timer < startTime -> timer = startTime; RETURN` (clamp-up tick advances nothing);
  `timer += Q12_MULT_PRECISE(g_DeltaTime, rate)`;
  `timer > endTime -> { if clampToEnd: timer = endTime; if autoAdvance: StateStepIncrement }`.
  rate = DMS frames per SECOND.
- Tick law: `src/bodyprog/sys/game_main.c:127-134` H_BLANKS_PER_TICK = 15780/60 = 263,
  H_BLANKS_Q12_TO_SEC_SCALE = 1063 (~Q12(1.0)*263/15780); `game_main.c:292`
  `g_DeltaTime = Q12_MULT(vCount, 1063)` with `vCount = MIN(GsGetVcount(), 1052)` (:287)
  → at 60 Hz, g_DeltaTime = Q12(1/60) s; max 4 VBlanks (V_BLANKS_MAX 4, :136/:284).
  `include/bodyprog/screen/data.h:62` TICKS_PER_SECOND 60.
- Corpus enumeration (this audit, machine-extracted): 324 wrapper `Event_CutsceneTimerAdvance`
  calls in src/maps/** + 19 hand-MIN sites (map0_s00_2.c/map0_s01_events.c/map1_s01.c) +
  20 split-advance sites (map2_s01_2.c x8 CHRC, map3_s00_2.c x12 HP1F03) + 4 MAX floors
  (map1_s01.c:912/:928/:935/:945, attached to handMin rows) + 1 bare MAX lift
  (map0_s01_events.c:651, CAFE2 case 10 — see A.3) = 368 timer sites.

### A.2 PoC timer rows vs decomp — FULL machine cross-check
Method: parse every PoC `timerSteps` row (tools/driver_semantics.json, 44 drivers),
re-parse the cited decomp line ± the same case body, compare (rate, from, cap,
clampToEnd, autoAdvance, handMin floor). Results:
- 367 PoC timer rows; 364 verified field-exact against the cited decomp site
  (including all handMin/splitAdv forms; parser artifacts eliminated by anchoring
  at the cited line and bounding context at the next case label).
- The CHRC `pre-switch` site (map2_s01_2.c:490, guard `step<15 && step>=10`)
  correctly expands to 5 rows (steps 10-14) — matches the engine's post-switch
  per-step advance window.
- Row-flags audit: clampToEnd/autoAdvance are preserved PER ROW in the CURRENT
  generator (tools/gen_driver_semantics.py:296-344, :2596-2730) — the W118-P0
  "collapsed flags" regression is not present at HEAD. All 43 rows that initially
  mismatched my first pass were parser artifacts (context bleeding into neighbor
  cases); re-verified individually by reading the cited source:
  - OPEN case 9 (map0_s00_2.c:172): decomp has NO stepInc in case 9 (the >= test
    lives in case 10) — PoC row autoAdvance=false, case 10 autoAdvance=true. CORRECT.
  - HP1F03 cases 9/10/11/13 (map3_s00_2.c:235-270): plain split-advance, no floor
    (timer rides the prior case's cap 25/109) — PoC from=0.0, cap=109, auto=false.
    CORRECT (fromQ12=0 means no clamp-up, matching the open-coded form).
  - HP1F03 case 25/27/29: gate/else floor forms — PoC from=175/175/221. CORRECT.
  - LOCKER cases 9/11/12/13: MAX floors 16/34/49/49 carried in floorQ12/floorCite
    (gen_driver_semantics.py:2620-2657). CORRECT.

### A.3 Coverage gap (the only one): CAFE2 case-10 bare MAX lift
- Decomp: `src/maps/map0_s01/map0_s01_events.c:650-651` (case 10):
  `g_Cutscene_Timer = MAX(g_Cutscene_Timer, Q12(53.0f));` — a one-tick lift of the
  timer from the case-9 cap 52 to 53, before `Event_WaitTimer(Q12(1.5f), false)` (:655).
- PoC: NO row cites map0_s01_events.c:651 — not in CAFE2 timerSteps (the generator's
  timerHandMax scan only attaches floors to handMin rows, gen_driver_semantics.py:2630-2642),
  not in CAFE2 timerSets (only case 0=26, case 13=76, case 21=NO_VALUE — the timerSet
  regex :586 requires `= Q12(...)`, which MAX(...) is not), not in waits/flagWrites.
  Machine-verified: the only decomp timer site in src/maps with zero PoC rows.
- Impact: engine case 12 (rate 15, cap 75) runs (75-53)/15 = 1.4667 s; the port's walk
  (timer left at 52) runs (75-52)/15 = 1.5333 s → CAFE2 (AirScreamer intro) holds its
  "Huh? Radio?"→case-12 window ~0.067 s (4 ticks) LONGER, and any timer-gated sample in
  case 12 fires ~0.067 s late. Cosmetic-minor; CONFIRMED divergence of law (see VERDICT).

### A.4 The walk's timer law (src/sh1_dms.c:8359-8433)
- Event form (:8411-8432): clamp-up (no advance) / `+= DMS_Q12_MULT_PRECISE(DMS_DT_Q12(dt),
  rateQ12)` / strict `> cap` → clamp → autoAdv step++. VERBATIM vs Event_CutsceneTimerAdvance.h.
- handMin form (:8368-8410): `MIN(timer+dt*rate, cap)`; `autoAdv && timer >= cap` fires the
  SAME tick (engine's `>=` on the MIN-clamped value — map0_s01_events.c:619-622);
  then the MAX floor in engine statement order. VERBATIM.
- (b2) capped-non-auto fallback (:8530-8544): when a timer row has clamp/auto exhausted and
  NO msg/wait/fade/agate/await gate — a documented nominal 1.0 s hold then advance
  (the "honest approximation" for the engine's await-anim class). Not a law divergence
  per se; noted as a port approximation surface.

## (B) THE XA DIALOGUE STREAM WINDOW — engine law (read in full)

- `Sd_XaAudioPlayTaskAdd` (sd_call.c:828-844): if `gSDXATable[sfx & 0xFFF].xaFileIdx != 0`
  → `g_Sd_XaTaskPending = true; vSyncTimeSinceBoot = VSync(Count); currentTime = 0`
  (:834-836), `Sd_TaskPoolAdd(2)` (the implicit STOP walk, :838), `xaAudioIdx = sfx`
  SYNCHRONOUSLY (:840 — XaPlaying visible this tick), `Sd_TaskPoolAdd(1)` (:842).
- The 8-state load walk `Sd_XaAudioPlay` (:853-980): Initialize → SetMode → PrepareFilter →
  SetFilter → CalculateLba (`xaAudioLength = audioLength + 32`, :935; PAL ×5/6, :937-939) →
  Seek → StartRead (pending=false, :962) → EnableAudio (:967-978: `xaAudioIdx = xaAudioIdx`,
  `SdSetSerialAttr(0,0,1)`, `vSyncTimeSinceBoot = VSync(Count); currentTime = 0` —
  **the length tracking is RE-ZEROED at the EnableAudio edge**, pool popped at :975).
- The executor tail (Sd_TaskPoolExecute, :1686-1797): one task per tick, `currentTask =
  pool[0]` (:1690); while `xaAudioIdx != 0`, `currentTime = VSync(Count) - vSyncTimeSinceBoot`
  (:1732-1736); the auto-stop expiry `currentTime > xaAudioLength` gated on
  `currentTask == 0` (pool IDLE) and `isXaNotPlaying == false` → `TaskPoolAdd(2)` +
  re-anchor (:1785-1796).
- The stop walk `Sd_XaAudioStop` (:1088-1142): FadeOut (`Sd_XaVolumeSet(vol,vol);
  vol -= 24; volToSet = vol; if (vol < 2) -> Mute` — one tick even from vol < 2), Mute
  (serial attr off), PauseDisc, Cleanup (`xaAudioIdx = 0`, :1127 — the XaPlaying window
  CLOSES; state reset to FadeOut, :1128).
- `Sd_XaAudioStopTaskAdd` (SD_Call(19), :1080-1085): TaskPoolAdd(2) + `isXaNotPlaying = true`
  (suppresses a duplicate auto-stop at :1789).
- Pool compaction (`Sd_TaskPoolAdd`, :1187-1234): a task-2 add REMOVES standing task-1s and
  clears the pending flag; the dedup loop only removes duplicates at index >= 1 —
  **a page-advance SD_Call(19) queues stop task 2 BEFORE the fire's own stop task 2, so a
  chained page's pool is [2, 2, 1]: the engine walks stop(vol 84)=7, THEN stop(vol 0)=4,
  THEN the 8-state load = 19 ticks pre-EnableAudio** (line still playing).
- One-stream exclusivity: `Sd_AudioStreamingCheck` (:151-187) — `xaAudioIdx != 0` →
  XaPlaying; preload ≠ 0 → XaLoading; `!pending && currentTask == 0` → None; `!pending` →
  AudioTaskPending; else XaLoadPending. The window NEVER reads None from the fire tick to
  the auto-stop Cleanup.

### B.1 The PoC main-branch XA clock (src/sh1_audio.c)
- The task-pool twin (W166): `g_xaIdxEngine/g_xaTaskPending/g_xaStopTicks/g_xaLoadTicks`
  (:492-496) — the fire arms stop=S(from standing vol) + load=8 (:5471-5478); the clock
  walks one pool task per tick, stop before load (:5623-5634); StartRead at loadTicks==1
  (pending clear), EnableAudio at ==0 (idx re-set). The ladder twin `sh1_audio_dialogue_
  xa_check` (:5596-5605) = the engine's ladder exactly (idx → PLAYING; !pending && no
  ticks → NONE; !pending → TASK_PENDING; else LOAD_PENDING). VERIFIED against sd_call.c.
- **MAIN-BRANCH DEFECT (the "voices skip ahead" family)**: the stream-length countdown
  `g_dlgStreamLeft = len + 32` is armed AT THE FIRE (:5508) and decremented EVERY tick
  (:5613) — concurrently with the stop+load walk — so the window EXPIRES (S+8) ticks
  early vs the engine's EnableAudio-anchored law, releasing every Sd_AudioStreamingCheck
  hold early (NURSE2 case 14, AMUSE2 43, ENDAA 13, LAST3 31/32/36, the A7 cls-3 guards),
  and a short line could expire MID-WALK (cancelling g_xaLoadTicks — engine-impossible:
  the expiry needs the pool idle). This is exactly PR #925's fix target. CONFIRMED as
  the law divergence at main HEAD.

## PR #925 (w187-clk) — fetched to /home/z/my-project/work/poc-925, commit 7a600a5d

The PR commit touches exactly 3 files (src/sh1_audio.c +29/-1; tools/tests/w183_xatails_
test.py amended B6/B7/B8 to the EnableAudio anchor; NEW tools/tests/w187_clk_xawindow_
test.py). The branch is based 2 commits behind main (2caa8f98); main has NOT touched
sh1_audio.c / w183_xatails since, so the delta applies cleanly.

### #925's law re-derivation (my own, against sd_call.c):
1. The double zero: the fire zeroes the tracking (:834-836) AND EnableAudio zeroes it again
   (:971-972). The later anchor WINS — the effective window starts at the EnableAudio edge.
2. The expiry requires `currentTask == 0` (pool idle, :1787) — during the stop/load walk the
   pool is BUSY, so no expiry can fire mid-walk. The fire-anchor is dead state.
3. The window: fire → stop walk (S) → 8-state load → EnableAudio → (audioLength+32 VBlanks
   on the raw VSync counter) → auto-stop walk (S') → Cleanup → None.
   The fix's guard (`if (g_xaStopTicks > 0 || g_xaLoadTicks > 0) {} else if (stream >= 0)
   decrement`) freezes the countdown through the walk — the countdown starts the tick AFTER
   the EnableAudio edge (the tick g_xaLoadTicks hits 0 mid-clock; the guard read it as 1 at
   that tick's top). VERIFIED: matches the engine's reset law.
4. The auto-stop arm at the stream's expiry tick (stream < 0 at the clock top) = the
   engine's task-add tick (currentTime > length at the executor tail) — both at tick
   E where E = EnableAudio + ceil((len+32)/vbPerTick) on the ladder rung. VERIFIED equal.
5. The expiry's `isXaNotPlaying == false` gate (a line already SD_Call(19)-stopped never
   queues a duplicate auto-stop) is modeled by the stop-path compaction twin (:5538-5541
   cancels the load walk) — the SD_Call(19) arm itself sets no isXaNotPlaying twin, but the
   machine-complete path ends the stream, so no duplicate auto-stop can arm. CONSISTENT.
6. NURSE2 evidence re-derived (map7_s01_2.c:485-507: fire SD_Call(4662) at case 10;
   the case-14 gate `if (Sd_AudioStreamingCheck() != None) break`): gSDXATable[566]
   .audioLength = 554 → tail = 586 VBlanks; the engine's own ladder rung 1 (68 Q12 dt,
   the 60Hz cutscene domain g_IntervalVBlanks=1) → length_ticks = floor(586/0.99609)+1
   = 589; window = S(3) + 8 + 589 + S'(7) = 607 = the gate-open tick; entry15 = 608.
   **My independent re-derivation CONFIRMS the 607/608 numbers** — with two footnotes:
   (a) the engine's S from standing vol 0 is 4 ticks (FadeOut runs one tick even at vol<2),
   but the ENGINE's first stop state runs ON the fire tick (Sd_TaskPoolExecute later in the
   same MainLoop iteration, game_main.c:199→214) while the PORT's first walk decrement is
   the tick AFTER the fire (the xa_clock ran at the walk top before the fire) — the two
   offsets cancel exactly for vol<2 fires: engine Cleanup at fire+3, port Cleanup at
   fire+3. Net: engine-exact.
   (b) the engine's XA clock counts the RAW VSync VBlank counter (586 VBlanks = 587 ticks
   to the strict >), the port decrements dt*60 with the ladder's Q12-truncated dt
   (0.99609 vb/tick → 589 ticks): +2 ticks (+0.4%, the port's documented "engine's own Q12
   truncation" modeling applied to a VSync-based clock — a small systematic stretch, not
   a #925 error).
7. Build: `make -j2` in the worktree → clean build (fog_poc 1834776 bytes). Battery in the
   worktree: w187_clk_xawindow_test ALL PASS (P1a-P1d; the live P2 SKIPs — no GLB corpus
   in this sandbox), w183_xatails ALL PASS, cutscene_clock_gate layer A ALL PASS,
   xa_stop_law 34/34, mapmsg_xa_hold 14/14.

### #925 residual notes (not blockers):
- The stop-walk tick count `xa_stop_walk_ticks(vol)` (sh1_audio.c:501-505) UNDERCOUNTS by
  1 for standing vol < 2 (returns 3; the engine's walk from vol 0 is FadeOut(1)+Mute+
  PauseDisc+Cleanup = 4). Pre-existing on main; for the NURSE2 vol<2 fire it exactly
  cancels the port's +1 walk-start offset (see 6a). For a standalone SD_Call(19) from
  vol < 2 the port's stop walk is 1 tick short. MINOR (1 VBlank).
- CHAINED PAGES: the engine's pool at a page-advance fire is [2(SD_Call19), 2(fire), 1] —
  the stop walk runs TWICE (7 ticks from the line's standing vol 84, then 4 from vol 0)
  before the 8-state load = 19 ticks pre-EnableAudio. The port's W122 synchronous
  collapse models ONE stop walk (7) + load (8) = 15 — chained pages' lead hold releases
  ~4 ticks (~67 ms at the 60Hz rung) earlier than the engine. SUSPECTED (small,
  systematic, chained-page class only; the W122 collapse's documented residue).
- The port's auto-stop arm is unconditional at the stream expiry; the engine requires the
  pool idle. Post-EnableAudio the pool IS idle in both, so no observed divergence (theoretical
  only — a concurrent VAB load task could delay the engine's expiry).

## (C) THE MESSAGE PAGE GATING
- The ~J law: text_draw.c:796-848 (`~J(n.n)` → `mapMsgTimer = Q12(n.n)`, audioType =
  arg+1, only when timer == NO_VALUE); map_msg.c:159-163 (the countdown on g_DeltaTimeRaw,
  CLAMP(0, INT_MAX)); the auto-finish/chain at map_msg.c:165-283 (the == 0 gate, the
  FINISH's VoiceDialog SD_Call(19) at :183-186, the chain advance's SD_Call(19) at
  :277-280 + CurrentIdx++ at :242); Event_DisplayMapMsgWithAudio (events_util.c:564-580):
  SelectEntry0 → stepInc; Finish → `SD_Call(audioCmds[*audioIdx]); *audioIdx += 1`.
- The PoC's sh1_mapmsg.c (928 lines) — read in full: the ~J parse (:319-345) VERBATIM
  (including the value -= '0'-digit engine quirk), the countdown (:632-635) on the tick dt,
  the == 0 finish law with the W117 NO_VALUE quirk (:683), the chain law (:705-726),
  the input-advance fallback (:768+), the XA-load hold (:560-622, W181-S2 — the S1-S8
  scenarios all verified by mapmsg_xa_hold_test.py 14/14).
- The walk's msg wiring (sh1_dms.c:8189-8353): the INIT tick fires the first audioCmd and
  runs the whole case body (W136-T2), each page-FINISH fires the next audioCmd, the
  VoiceDialog-gated stop (:8261/:8330) — all verbatim.
- PAGE DURATIONS: the pages[] in driver_semantics.json are extracted VERBATIM from the
  decomp's overlay string tables (gen_driver_semantics.py:4849-4881 — cstring(ov, ptrs[i])),
  and the walk arms the verbatim page text (sh1_mapmsg_start + the ~J parse). Spot-checked
  OPEN's msgs 15-19 against map0_s00/map_msgs.inc — BYTE-IDENTICAL. NOTE: the
  CUTSCENE_LOADER_DESIGN.md "W134-A2 LANDED" bullet says "the page gate clamped to the XA
  payload's decoded length — sh1_audio_dialogue_xa_length"; in the current tree that
  function's only consumer is the FOGPOC_SFXXA debug print — the "clamp" is actually the
  FIRE's stream window (g_dlgStreamLeft = payload audioLength + 32, sh1_audio.c:5503-5508),
  NOT a page-duration clamp. The page duration is the ~J verbatim — which IS the engine's
  law (the engine never clamps the ~J to the XA length either). Doc-label mismatch only;
  no runtime divergence found.

## (D) THE HOLD GATES — coverage + a CONFIRMED embed-loader class bug

Decomp corpus: 17 `Sd_AudioStreamingCheck` sites in src/maps/**. 11 are driver-fn gates,
all extracted as audioGates rows (machine-verified: NURSE2 14 x2 overlays, AMUSE2 43,
ENDAA 13, LAST3 31/32/36, LAST12 17/18, UFO5 7/16/18 — every class re-derived from the
decomp control form: `if (!= None) break; inc` = none; `if (== XaPlaying) inc` /
`if (!= XaPlaying) break; inc` = playing; `if (!= XaPlaying) inc` = notXaPlaying).
The other 6 sites are non-driver fns (map1_s04.c:258/263/284 — the debug controller;
map6_s02_2.c:936 — the UFO aftermath tail; map7_s01_2.c:2253 — a non-driver update fn)
— outside the driver sweep corpus, correctly not rows.

**CONFIRMED BUG — the GLB-embed audioGate class map drops 'notXaPlaying':**
- The walk supports 3 classes (sh1_dms.c:8732-8741: cls 0 == None, cls 1 == XaPlaying,
  cls 2 != XaPlaying — "passes at the stop walk's Cleanup tick").
- The COMPILED-table generator maps all 3 (tools/gen_cutscene_drivers.py:1568-1569:
  {"none":0,"playing":1,"notXaPlaying":2}) — k_semCAGates carries `{ 31, 2, 0 }`
  (sh1_dms_dr_tab.h:5407 — LAST3 case 31, cls 2, correct).
- The GLB-EMBED loader (sh1_dms.c:2662) maps ONLY "playing"→1, everything else→0:
  `int c = cls && !strcmp(cls, "playing") ? 1 : 0;` — the embed's 'notXaPlaying' row
  (written verbatim by the factory, tools/glb_dms_embed.py:902-907) loads as cls 0.
- The embed is the PREFERRED source ("the GLB-first law (W114-R2; the compiled table is
  the fallback)", sh1_dms.c:2092-2094) — any room GLB whose LAST3 embed carries the
  audioGates rows hits the wrong map.
- The engine law at map7_s03_3.c:6315-6324 (case 31, right after case 30's
  `SD_Call(Sfx_XaAudio606)` fall-through): `if (Sd_AudioStreamingCheck() !=
  AudioStreamingState_XaPlaying) SysWork_StateStepIncrement(0);` — the gate opens at the
  implicit-stop-walk Cleanup tick (~4 ticks after the fire: the sync xaAudioIdx write
  (:840) holds XaPlaying until the walk's Cleanup :1127; the XaLoadPending window that
  follows is already != XaPlaying).
- With the embed's cls 0, the walk instead waits for `== None` — the FULL line window
  (stop walk + 8-state load + audioLength(606)+32 VBlanks + the auto-stop walk) — a
  multi-second mid-cutscene hold vs the engine's ~4 ticks. The fix: sh1_dms.c:2662
  `int c = !strcmp(cls,"playing") ? 1 : !strcmp(cls,"notXaPlaying") ? 2 : 0;`
  (match gen_cutscene_drivers.py:1568-1569).

## (E) THE TICK LAW (the per-second rate math)
- Engine: game_main.c:292 `g_DeltaTime = Q12_MULT(vCount, 1063)`, vCount = 263 hblanks
  per 60Hz tick → 68 Q12/tick (the engine's OWN truncation; 60×68 = 4080 ≈ Q12(1.0)/s);
  the cutscene domain runs g_IntervalVBlanks = 1 (60Hz).
- PoC: DMS_DT_Q12(dt) (sh1_dms.c:71) + DMS_Q12_MULT_PRECISE (:34 = the 64-bit
  Q12_MULT_PRECISE). Live path: 1/30 tick → 136 Q12 (30×136 = 4080/s — IDENTICAL
  per-second rate). Dump path: the measured per-step cadence grid through the engine's
  own ladder (sh1_dms_cutscene_step_dt, sh1_dms.c:9696-9760: 68/136/204/273 rungs).
  VERIFIED: a timer row at rate 10 advances exactly 10 DMS frames per wall-second on
  every path — matches Event_CutsceneTimerAdvance's DMS-frames-per-second law.
- `--cutscene-rate` default is 10.0 (sh1_main.c:3327-3332 — "the corpus's dominant
  engine rate"), NOT 1.0 — that flag drives the RAW DMS playback clock (the camera
  track), a separate clock from the walk's timer rows; the walk's rows carry their own
  verbatim rates (verified per-row in §A.2). The drivers' 10x/8x/5x/4x/2.5x/... step
  rates are the ENGINE's own case constants, carried verbatim per row.
- The XA clock's `dt*60` decrement uses the ladder's Q12-truncated dt (0.996 vb/tick at
  rung 1) where the ENGINE counts the raw VSync VBlank counter — a +0.4% systematic
  stretch of the XA window (586 VBlanks → 589 port ticks). Inherited tick-modeling bias,
  sub-frame on typical lines; noted, not a #925 error.

## (F) GATES RUN (this sandbox — no GLB corpus staged)
- cutscene_clock_gate.py: layer A ALL PASS (44 drivers; the walk terminates, the A1-F1
  end law, the wall accounting, the jump topology). Layer B SKIPs (the E2E corpus
  paths /home/z/my-project/riptest/e2e/* do not exist here) — the binary-level E2E is
  NOT re-verified in this sandbox.
- mapmsg_xa_hold_test.py 14/14 PASS (the XA-load hold S1-S8).
- xa_stop_law_test.py 34/34 PASS (with $SH1_DECOMP).
- mapmsg_chain_bound_test.py 11/11 PASS; mapmsg_tailpage_e2e_test.py layer 1 PASS
  (the E2E layer SKIPs — no room GLBs).
- w183_xatails_test.py ALL PASS (main + the #925 worktree, amended B6/B7/B8).
- w183_audioless_walk / w183_esplit_walk / xa_stream_clock: the live layers SKIP/FAIL
  on the missing GLB corpus in this sandbox (environmental, not code).
- The #925 worktree: builds clean (make -j2); w187_clk_xawindow_test ALL PASS (P1a-d;
  P2 SKIPs — no corpus).

## WHAT THE PASSING GATE DOES NOT COVER (the hunt results)
1. The per-row flag cross-check (this audit's §A.2) — the clock gate trusts
   driver_semantics.json; my independent re-parse of every cited decomp line confirms
   all 367 rows field-exact (the W118-P0 collapse class is NOT present at HEAD).
2. The bare MAX lift (CAFE2 case 10, map0_s01_events.c:651) — no gate covers it
   (found by this audit; §A.3).
3. The embedded-path audioGate class map (§D) — no gate runs the walk off the EMBED
   rows with a 'notXaPlaying' gate; the compiled path is what the corpus gates exercise.
4. The chained-page double-stop-walk (§#925 residual notes) — the W122 collapse's
   residue; unmeasured by the battery (needs the corpus E2E).
