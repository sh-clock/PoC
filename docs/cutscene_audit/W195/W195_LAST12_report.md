# W195-LAST12 — LAST12 stuck steps + the 4696 chain line (agent W195-LAST12B)

Worktree: /home/z/my-project/repos/PoC_w195_last12 (branch w195-last12, base 9c0f9b3).
Block: LAST12 (room ER03FD) — census row #26: 27/37 voicelines, 10 missing
(4724 4750 4723 4706 4764 4700 4796 4775 4807 4735), msg@steps 3/5, steps 11-13
frozen @142.0; + the LAST5 E2E fail "the LAST12 4696 chain line".

## 1. The decomp law (re-derived line-by-line, zero trust)

### 1.1 The driver family (src/maps/map7_s03/map7_s03_3.c)
- Master `func_800E3390` :5256. case 0 loads LAST12.DMS @:5307 (FS_BUFFER_20).
  case 1 (:5324-5334): `if (Savegame_EventFlagGet(EventFlag_449)) func_800E3F30();`
  else `D_800F4805++; func_800E4714();` — so the prelude func_800E3F30 (:5666,
  msgs 15/21/22/23, audio table D_800ED768) runs ONLY when EventFlag_449 is set;
  the default headless walk (flag clear) goes straight to func_800E4714.
- `func_800E4714` :5839 = the god-birth (timer 0..341). Msg steps:
  step 3 = msg 24 (pages 24-29, 6 pages), step 5 = msg 30 (1 page),
  step 11 = msg 31 (pages 31-34, 4 pages), step 12 = msg 35 (pages 35-43,
  9 pages), step 13 = msg 44 (pages 44-48, 5 pages), step 15 = msg 49 (1 page).
  All pages carry `~J` audio-hold codes; every page but the last of each msg ends
  with a bare C-string NUL (page break), the last ends `~E` (message end).
  NO `~S2/~S3/~Y` select codes in any of these messages (checked the NTSC
  MAP_MESSAGES[] dump :4447-4531) — NOT the select family (no overlap with
  W195-SELECT2's AQSH1 select port).
- step 16 (:5967-5969): `SD_Call(Sfx_XaAudio600)` = **the 4696 line**, direct XA
  fire, unguarded by any flag, then SysWork_StateStepIncrement(0).
- step 29 (:6078-6093): vial → queue LAST3.DMS, else queue LAST5.DMS (both
  FS_BUFFER_18). default (:6099-6102): step=0; D_800F4805++ (master moves on).
- Master case 3 (:5340-5349): vial → func_800E514C (the LAST3 player, msgs
  51/57/61/66, audio table D_800ED7B4) else func_800E70F0 (the LAST5 player,
  timer 0..68) + func_800E7380 (the LAST5 continuation, timer 69..301, the 4698
  fire at written timer 69). So the no-vial boot chain is
  **func_800E4714 → func_800E70F0 → func_800E7380** — the merged LAST5 chain.

### 1.2 The message step-exit law (the crux for the "frozen @142" gates)
`Event_DisplayMapMsgWithAudio` (src/bodyprog/events/events_util.c:564-580):
- sets BgmStatusFlag_VoiceDialog EVERY call;
- `Gfx_MapMsg_Draw(mapMsgIdx)`: return 1 (MapMsgState_SelectEntry0) →
  **SysWork_StateStepIncrement(0)** (the step's ONLY exit); return
  MapMsgState_Finish → `SD_Call(audioCmds[(*audioIdx)++])` (one audioCmd per
  page START: the setup tick of a new message (:119) and every page advance
  (:282)).

`Gfx_MapMsg_Draw` (src/bodyprog/text/map_msg.c:38-319) per-tick machine:
- Setup tick (isMsgStringSet false → true): mapMsgTimer=NO_VALUE, maxIdx=NO_VALUE,
  selectedEntryIdx=0, audioType=None; return Finish (→ page-0 audioCmd).
- VoiceDialog pages then idle while the queued XA loads (:122-134 loadAudio law).
- `~J<n>(<sec>)` (text_draw.c:812-864 MAP_MSG_CODE_JUMP) sets audioType=n+1 and
  mapMsgTimer=<sec> — parsed only while mapMsgTimer==NO_VALUE (i.e. on the
  page's first parse after a page advance).
- A page ending with bare NUL → StringDraw returns Terminate(1) → rolloutState
  NO_VALUE; on timer expiry (:228-236, curMenuSelection(1) != curRolloutState)
  → g_MapMsg_CurrentIdx++ (next page), mapMsgTimer=maxIdx(=NO_VALUE),
  SD_Call(19) stop, return Finish (→ next page's audioCmd).
- A page ending `~E` (MAP_MSG_CODE_END, text_draw.c:886-889) → StringDraw
  returns NO_VALUE → menuSelection==curRolloutState==NO_VALUE and
  maxIdx==NO_VALUE → the :175-187 exit: `audioType != None && mapMsgTimer == 0`
  (audio-timer expiry) → FINISH_MAP_MSG → whole message done, return
  `selectedEntryIdx + 1` = 1 = MapMsgState_SelectEntry0 → **the step advances**.
- So the msg step's hold = Σ per-page (~J audio timer) + rollouts + XA-load
  waits. The g_Cutscene_Timer (Event_CutsceneTimerAdvance from 135→cap 142 @
  rate 10) is a DIFFERENT timer: it caps at 142.0 and just sits there while the
  pages play — the frozen @142.0 signature is the ENGINE'S OWN shape, not a
  stuck gate (census hint, benign here). RC-8 separately: no engine cadence key
  for the pacing ratio — not chased.

### 1.3 The audioCmd tables (tools/driver_semantics.json arrays, vs decomp raw data)
- `D_800ED768` (the PRELUDE table, consumed only on the EventFlag_449 path):
  [4724, 4750, 4723, 4706, 4764, 4700, 4796, 4775, 4807, 0] — exactly the 9
  prelude page-audios (msgs 15(6 pages)/21/22/23) + terminator.
- `g_Cutscene_MapMsgAudioCmds` (28 entries): the god-birth consumes 26
  (idx 0..25: one per page of msgs 24/30/31/35/44/49 = 6+1+4+9+5+1);
  **idx 26 = 4735 is left for the NEXT player in the chain** (the LAST5
  player func_800E70F0 continues with the SAME g_Cutscene_MapMsgAudioIdx);
  idx 27 = 0 terminator.
- Direct XA: 4696 (Sfx_XaAudio600) @ func_800E4714 case 16 :5968.

### 1.4 The census expectation accounting (the 10 "missing")
expected 37 = 26 god-birth pages + 4696 direct + 9 prelude (D_800ED768) + 4735
(the chain tail entry). The standalone LAST12 walk fired 27 = 26 + 4696.
- The 9 prelude ids sit behind EventFlag_449 (the Cybil-saved branch) — the
  headless default walk correctly leaves the flag clear → they CANNOT fire in
  this walk (engine law :5325-5333). Expectation artifact unless the harness is
  supposed to pre-seed the flag (checking below).
- 4735 is consumed by the LAST5 player (the chain continuation), NOT by the
  LAST12 DMS's own machines — cannot fire in a standalone LAST12 walk either
  (checking the LAST5 player's msg rows to confirm 4735's consumer).
- ⇒ The REAL defect in my block = the LAST5 E2E "4696 chain line" FAIL (plus
  whatever the walk diff shows on the step 3/5/11-13 holds).

## 2. Findings table (decomp law -> port site -> verdict -> fix -> gate)

| # | decomp law | port site | verdict | fix | gate |
|---|---|---|---|---|---|
| F1 | func_800E4714 step 16 fires SD_Call(4696) unguarded; the no-vial chain is func_800E4714 -> func_800E70F0 -> func_800E7380 (master :5332/:5347, :6089) | TBD (the E2E chain walk) | FAILS in E2E (census) | TBD | w195_last12_gates_test.py |

(WIP — being filled as the audit proceeds)
