# W195-AMUSE2(B) — RC-1 stuck-gate + missing-voiceline report (AMUSE2 + AMUSE2B, APUFFFF)

Agent: W195-AMUSE2B, branch `w195-amuse2`, base 9c0f9b3. INCREMENTAL — in progress.

## 0. Block summary (census input)

| cutscene | room | VOI | missing ids | gates (census) | pacing |
|---|---|---|---|---|---|
| AMUSE2  | APUFFFF | 12/34 | 22 (idx 12–33 of the audioCmd array) | s4 @0.00 ×313; s42 @455.0 ×139 | 1660/3177 = 0.52x |
| AMUSE2B | APUFFFF | 22/34 | 12 (idx 22–33) | s53 @31.0 ×862; s52 @31.0 ×243; s51 @31.0 ×106 | 2512/3177 = 0.79x |

## 1. The driver map (verified against decomp)

- ONE driver plays BOTH DMS files: `func_800E3EF4`, src/maps/map6_s04/map6_s04_2.c
  (decomp). AMUSE2.DMS queued at case 0 (:2754), AMUSE2B.DMS at case 43 (:3018),
  same FS_BUFFER_14. W117's split holds: steps ≤42 = AMUSE2 law set; steps ≥47 =
  AMUSE2B law set; the walk boots AMUSE2B mid-machine.
- The msg rows (`Event_DisplayMapMsgWithAudio(mapMsgIdx, &D_800ED5AC, &D_800EBA64)`):
  AMUSE2: msg42@4 (5 pages), msg47@7 (1p), msg47@9, msg48@17, msg49@20, msg50@23,
  msg51@33, msg52@42 (2p). AMUSE2B: msg54@47 (2p), msg54@49, msg56@51 (2p),
  msg58@52 (4p), msg62@53 (9p), msg71@55 (3p), msg71@57, msg74@60, msg75@62.
- audioCmds = D_800EBA64[34] (raw data; staged in tools/driver_semantics.json):
  idx0..33 = 4633 4642 4579 4637 4594 4653 4657 4634 4644 4651 4641 4627 4596 4656
  4626 4620 4648 4582 4647 4610 4574 4632 | 4590 4581 4578 4613 4573 4602 4568 4606
  4638 4572 4625 4650. D_800ED5AC (audioIdx) resets to 0 ONLY at case 0 (:2752).

## 2. THE OVERLAP CHECK — verdict: NOT the select family (fix everything here)

Re-derived from the decomp's own message table (src/maps/map6_s04/map6_s04_2.c
MAP_MESSAGES[], NTSC rows :1778-1875): every message touched by the stuck steps is
a PLAIN VOICE PAGE — `~J1(1.7)` etc. — with NO `~S2`/`~S3`/`~Y` select code
anywhere in the AMUSE2/AMUSE2B corpus:

- msg 42 `~J1(1.7)\tI_figured_you'd_show. ` → Terminate ('\0') form → chains 43,44,45,46
- msg 47 `~J0(1.0)\tWhat? ~E`, 48 `~J0(1.0)\tDamn! ~E`, 49 `~J0(1.2)\tHuh? ~E`,
  50 `~J0(1.5)\tWhat_is_this? ~E`, 51 `~J0(1.4)\t~E` (all ~E single pages)
- msg 52 `~J1(1.6)\tWhere's_Cheryl? ` → Terminate → chains 53 `~J1(2.0)... ~E`
- msg 54 `~J0(3.2)...` → chains 55 (~E); msg 56 `~J1(1.8)...` → chains 57 (~E);
  msg 58 `~J1(1.2)...` → chains 59, 60, 61 (~E); msg 62 `~J1(4.6)...` → chains
  63..70 (~E); msg 71 `~J0(2.3)...` → chains 72, 73 (~E); msg 74, 75 (~E).

The engine exit at every stuck step is the plain-message law
(map_msg.c:303-317 FINISH → selectedEntryIdx+1 = 1 = MapMsgState_SelectEntry0 →
SysWork_StateStepIncrement(0), events_util.c:570-573) — NOT a select answer.
=> W195-SELECT2's select machinery is NOT needed here; no duplicate work.

## 3. The engine law for the stuck steps (re-derived)

- Step 4 (msg 42): no timer row at the step; the cutscene timer holds at
  Q12(0.0) (set at case 0 :2759) while the 5-page chain plays. Exit = the
  message FINISH (page 46's ~E). Duration ≈ XA-hold + 1.7+1.6+4.0+1.6+3.1 s of
  ~J timers + 4 more XA holds ≈ 15 s ≈ 313+ ticks at 30 Hz. The census's
  "frozen @0.00 ×313" is the NORMAL engine shape for this step (the timer
  genuinely never moves; the step genuinely holds ~15 s).
- Step 42 (msg 52 + timer 455→455 clamp, autoAdvance=false): the timer is PINNED
  at 455 by clampToEnd (Event_CutsceneTimerAdvance.h:31-36) while the 2-page
  chain plays (~3.6 s of ~J + 2 XA holds ≈ 139 ticks). Exit = message FINISH.
  Also engine shape (mostly) normal.
- AMUSE2B steps 51/52/53: after case 50's `g_Cutscene_Timer = Q12(31.0f)`
  (:3069), NO timer row exists at 51/52/53 — the timer holds at 31.0 while the
  chains play (msg56 ≈ 106 ticks, msg58 ≈ 243, msg62's 9 pages ≈ 1314 engine
  ticks — the census's ×862 is SHORT). Exit = message FINISH each.

## 4. The audio-chain law (where the 22/12 missing ids sit)

Each `MapMsgState_Finish` return (INIT tick + every page-chain advance,
map_msg.c:119/:282) fires `SD_Call(audioCmds[audioIdx++])`
(events_util.c:575-579). Engine consumption:
- AMUSE2 phase: 13 fires (idx 0–12: 4633..4596 — step 42's chain fire IS 4596).
- AMUSE2B phase (continuing idx 13): 27 fires (idx 13–39, reading past the
  array's end at idx 34+ into adjacent rodata — the port models this as
  audioAdjacent).
- The port's walks fired only idx 0–11 (AMUSE2) / idx 0–21 (AMUSE2B): the stall
  is at the FIRST CHAIN-ADVANCE fire of step 42's msg 52 (4596) for AMUSE2, and
  at step 57's msg-71 INIT (4590) for AMUSE2B — exact breakpoints to explain.

## 5. Walk-run findings (to be filled by the STEPTRACE run)

- pending

## 6. Fix

- pending

## 7. Gates

- pending: tools/tests/w195_amuse2_gates_test.py

## 8. PR

- pending
