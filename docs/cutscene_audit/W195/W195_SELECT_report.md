# W195-SELECT report — RC-1 core: the SELECT/QUESTION gate family

Agent: W195-SELECT2 (branch w195-select, base 9c0f9b3). Worktree: repos/PoC_w195_select.
Block: 24 census voiceline rows (AQSH1 13, AQRM 4, GARAGE1 4, LAST3 2, LAST4 1) + the AQSH1 never-END.

## Census input (docs/cutscene_audit/W188/defects.json @ 9c0f9b3)

| cutscene | room | missing ids | ended | frozen gates (step@timer x ticks) |
|---|---|---|---|---|
| AQSH1 | ER0401 | 4238 4343 4192 4349 4336 4290 4195 4256 4270 4248 4193 4335 4246 | NO | s16@57×375 s17@57×365 s18@58×400 s19@58×218 s21@58×368 s23@59×728 s29@87×654 s36@122×664 |
| AQRM | ER0401 | 4248 4193 4335 4246 | yes | s9@95×319 |
| GARAGE1 | ER0200 | 4494 4497 4529 4481 | yes | s16@38×103 s20@76×167 s21@77×325 s22@78×111 |
| LAST3 | ER03FD | 4799 4747 | yes | s9@59×445 s12@78×508 s15@101×514 s31@320×275 s42@393×327 |
| LAST4 | ER03FD | 4753 | yes | (census gates: none; SD_Call:4753 also in sfx.missingRows — verify family) |

NOTE: LAST4's "4753" is BOTH voicelines.missing AND sfx.missingRows (SD_Call:4753). Must verify whether
it's a select-gate row or an SFX-row defect before claiming it for this block.

## Work log (incremental)

(1) Worktree state: clean at 9c0f9b3 + untracked glbs_tmp/{ER0200,ER0401,ER03FD}.glb — E2E staging pre-staged. Good.

## (2) ENGINE SELECT LAW — re-derived from decomp ae9ba34f3 (VERBATIM, all cited)

### The per-tick machine — `Gfx_MapMsg_Draw` (decomp src/bodyprog/text/map_msg.c:38-319)
Static state: `rolloutState, menuSelection, displayLength, activeMapMsgIdx, displayLengthInc, loadAudio` (:54-59).
Globals: `g_MapMsg_Select {s8 maxIdx; u8 selectedEntryIdx}` (map_msg.h:74-78), `g_MapMsg_AudioType` (u8), `g_MapMsg_SelectCancelIdx` (s8) (map_msg.c:27-29). `g_MapMsg_Select` is a *global (bss)* — NOT reset per message; selectedEntryIdx init = 0 only via the per-message init :83 (`g_MapMsg_Select.selectedEntryIdx = 0`) and :82 `maxIdx = NO_VALUE`, :84 `AudioType = None`.

- **Init tick** (:73-119): on `activeMapMsgIdx != mapMsgIdx` or after a finished message (`isMsgStringSet==false`): reset mapMsgTimer=NO_VALUE, Select.maxIdx=NO_VALUE, selectedEntryIdx=0, AudioType=None, rolloutState=0, menuSelection=0, displayLength=0, inc=2 (ROLLOUT_ADVANCE, NTSC); `loadAudio=true; isMsgStringSet++; return MapMsgState_Finish` (:117-119).
- **XA-load gate** (:122-138): voice dialog + `Sd_AudioStreamingCheck()==XaLoadPending` → `loadAudio=false; break` (Idle); `loadAudio` true → break (Idle). (Port already models this — xa hold law.)
- **Rollout advance** (:153-156): `displayLength += 2` per tick, CLAMP 0..400 (MAP_MESSAGE_DISPLAY_ALL_LENGTH).
- **Voice countdown** (:158-162): `if (AudioType != None && mapMsgTimer > 0) mapMsgTimer -= g_DeltaTimeRaw` (clamped ≥0).
- **The state block** (:164-299): `curRolloutState = rolloutState;`
  - if `curRolloutState == NO_VALUE` (previous tick's SelectionUpdate returned a "done" code — see below):
    - `if (AudioType == None) Game_TimerUpdate()` (:167-170) — voiceless pages tick the cutscene Game timer!
    - `curMenuSelection = menuSelection; if (curMenuSelection == curRolloutState)` (:172-173) — both NO_VALUE — "page fully rolled out, menu active":
      - `if (Select.maxIdx == curMenuSelection)` (:175) — maxIdx==NO_VALUE → **plain (~E/terminate) page**: auto-exit `!((AudioType&1) || !skip) || (AudioType!=None && timer==0)` (:177-179) → `menuSelection=FINISH; SD_Call(19) if voiced` (:180-186).
      - **Cancel click** (:190-204): `Select.maxIdx = menuSelection; Select.selectedEntryIdx = g_MapMsg_SelectCancelIdx; Sd_SfxPlay(MenuCancel)`; `silentYesSelection` cleared; FINISH.
      - **Enter click** (:206-226): `Select.maxIdx = curMenuSelection;` sfx = MenuCancel if selectedEntryIdx==cancelIdx else MenuConfirm (unless silentYesSelection); FINISH.
      - → **select pages (maxIdx==1, set by SelectionUpdate) exit ONLY via Cancel/Enter**; the auto-exit :175-188 is skipped (maxIdx != NO_VALUE).
    - `else if ((!(AudioType&1) && skip && maxIdx != 0) || (AudioType != None && timer == 0))` (:228-229) — taken when `menuSelection != NO_VALUE` (previous SelectionUpdate returned Terminate(1)/Select2(2)/Select3(3), i.e. rollout JUST completed this page OR a **select prompt mid-message after the prompt page's own rollout**):
      - `if (maxIdx != NO_VALUE) { maxIdx = NO_VALUE; menuSelection = FINISH; break; }` (:231-235) — **the select-page AUDIO-TIMER exit**: a select page whose audioType != None (inherited from a chained voice page) auto-finishes when mapMsgTimer hits 0, returning selectedEntryIdx+1 (default 1). maxIdx reset to NO_VALUE.
      - else page-advance (:241-282): `CurrentIdx++; mapMsgTimer = maxIdx(=NO_VALUE)` → StringDraw's ~J parse sees NO_VALUE → parses next page's type+duration; `rolloutState=0; displayLength=0`; VoiceStream → return Idle; else SD_Call(19), loadAudio=true, **return Finish**.
  - else (:285-291): rollout in progress — `if (skip) displayLength = ALL` (fast-forward).
  - **Every tick** (:293-299): `rolloutState = 0; menuSelection = Gfx_MapMsg_SelectionUpdate(CurrentIdx, &displayLength); if (menuSelection != None && menuSelection < YesOrNo) rolloutState = NO_VALUE;`

### `Gfx_MapMsg_SelectionUpdate` (map_msg.c:321-437)
- `returnCode = Gfx_MapMsg_StringDraw(mapMessages[mapMsgIdx], displayLength)` (:329) — scans/draws up to displayLength glyphs, returns control code at string end.
- Flash timer (:331-335): `SelectFlashTimer += DeltaTimeRaw`, wraps at Q12(0.5); reset to 0 while code is NO_VALUE/None (:339-342).
- `case Select2/Select3/YesOrNo` (:344-425): **`Select.maxIdx = 1` (:347)**; **`SelectCancelIdx = (code==Select3) ? 2 : 1` (:348)**.
  - YesOrNo (=4, from `~S4`-class code): options are `mapMessages[0]/[1]` = "Yes"/"No" for ALL maps (:351-372, note at :353-354); code converted to Select2 (:374).
  - Select2/Select3 (2/3-option): options are `mapMessages[mapMsgIdx+1 .. +n]`, **the LAST is cancel** (:377-403).
  - Selected entry flashes: color = `((SelectFlashTimer >> 10) * 3) + 4` (:359, :390).
  - Up/down (:406-422): clicked LStickHighUp → `selectedEntryIdx--` (if != 0) + Sfx_MenuMove; LStickHighDown → `selectedEntryIdx++` (if != returnCode-1 — NOTE: for YesOrNo-converted Select2 the bound is 1).
  - **`returnCode = NO_VALUE` (:424)** — so a select page's SelectionUpdate returns NO_VALUE → at :296 `NO_VALUE != None && < YesOrNo` → `rolloutState = NO_VALUE` → next tick the :173 input block (menu active).
- StringDraw end codes (text_draw.c:886-908): `~E` (MAP_MSG_CODE_END) → returnCode=NO_VALUE; `~S<n>` (MAP_MSG_CODE_SELECT 'S', text_draw.h:19) → returnCode = arg (2/3/4 = Select2/Select3/YesOrNo) (:891-894); `'\0'` → Terminate (:905-908); `~J` (MAP_MSG_CODE_JUMP, :812-864) parses `~J<type>(<sec.q12>)` when `mapMsgTimer == NO_VALUE`: sets `g_MapMsg_AudioType = arg+1` and `mapMsgTimer` = duration (:818-855).
- Return codes enum (map_msg.h:40-50): None=0, Terminate=1, Select2=2, Select3=3, YesOrNo=4, DisplayAll=20, SetByT=88, AlignCenter=99. MapMsgState (map_msg.h:56-63): Finish=NO_VALUE(-1), Idle=0, SelectEntry0=1, SelectEntry1=2, SelectEntry2=3.

### Final return (map_msg.c:302-316)
`menuSelection == FINISH` → `isMsgStringSet=false; enableHalfHeightGlyphs=false; displayLength=0; loadAudio=true if voiced;` **`return g_MapMsg_Select.selectedEntryIdx + 1;`** (:316).

### Driver consumption — `Event_DisplayMapMsg(hasSelection, mapMsgIdx, step0, step1, step2, incSubStep)` (events_util.c:185-213)
`state = Gfx_MapMsg_Draw(mapMsgIdx); if (state <= Idle) return;` (Finish -1 and Idle 0 both no-op); `!hasSelection → StepIncrement(incSubStep)` (any answer 1..3); else answer 1→step0, 2→step1, 3→step2 (Event_SysStateStepSet). Also game_sys_states.c:721-736 (the message sys state: SelectEntry0 → set complete flag + unfreeze), :788 (save prompt == SelectEntry0).

### KEY DERIVED FACTS
1. A voiceless select page exits ONLY via Enter/Cancel click (:206-226) — no timer. A select page INHERITING audioType != None from a chained voice page auto-finishes at mapMsgTimer==0 via :228-235 with maxIdx reset — return selectedEntryIdx+1 (default 1 = "Yes").
2. A voiceless ~E tail page exits on the FIRST tick where skip is true (enter/cancel click or skip held) (:177-179) — return selectedEntryIdx+1 = 1.
3. `selectedEntryIdx` is bss global; reset to 0 at every message START (:83); between pages of one message it persists.
4. Up/down move changes selectedEntryIdx but the ANSWER is latched only at Enter/Cancel.

## (3) REFERENCE ANSWER LAW — emu_scene.inc:42 (verbatim, fetched copy audit_cutscene/emu_scene.inc)
```c
static u32 pad = 0; auto pads = [&] { static int hold; /* a text without voice waits for the player: confirm it after a second */
  if (rd8(SW + O_s_SysWork_isMsgStringSet) && !rd8(S("g_MapMsg_AudioType"))) hold++; else hold = 0;
  pad = hold && hold % 30 == 0 ? 0x4000 : 0; if (pad && E("E_YES")) wr8(S("g_MapMsg_Select") + 1, 0);
  u32 c = GW + O_s_GameWork_rawController; wr8(c, 0); wr8(c + 1, 0x41); wr16(c + 2, ~pad); wr32(c + 4, 0x80808080); };
```
- `hold` counts ticks (at GsSwapDispBuff = once per emulated tick) where `isMsgStringSet && g_MapMsg_AudioType == None` (VOICELESS pages only — both ~E tail pages AND select pages), else resets to 0.
- At `hold != 0 && hold % 30 == 0` (ticks 30, 60, 90... of the voiceless stretch): raw pad asserts bit **0x4000 (Cross)** for exactly ONE tick; with E_YES=1 (all.py sets it — to verify) `selectedEntryIdx` is forced to 0 (write at g_MapMsg_Select+1) right before the click.
- Cross = the engine's `controllerConfig.enter` (default) → Enter path → FINISH → return selectedEntryIdx+1 = **1**. (A click during rollout only fast-forwards displayLength, map_msg.c:287-290; the click repeats every 30 ticks.)
- The harness NEVER clicks voice pages (audioType != None → hold=0): those advance by their own ~J timers.

### (3b) WidthsCompute resets audio per page — the "inherited audioType" hypothesis REFUTED
`Gfx_MapMsg_WidthsCompute` (text_draw.c:371-384) sets `g_MapMsg_AudioType = MapMsgAudioType_None` at :384 and is called at message INIT (map_msg.c:92/97) AND at every PAGE ADVANCE (map_msg.c:245-248). So a chained select-prompt page (e.g. map1_s02.c:68 `"\t_ ~S3 "`) NEVER inherits the previous voice page's audioType — it is None → the emulator's hold law DOES click it at 30 ticks.
The :231-235 "select-page timer exit" (maxIdx != NO_VALUE inside the menuSelection != NO_VALUE branch) is unreachable in practice: maxIdx becomes 1 only inside SelectionUpdate's select case, which returns NO_VALUE that same tick, so while maxIdx==1 the machine always takes the :173 input branch. Net engine law: **select pages exit ONLY via Enter/Cancel**; a ~J voice + ~S select on the SAME page also waits for input (voice timer does not auto-answer it — the :228 branch needs menuSelection != NO_VALUE).
Cross = `controllerConfig.enter` in NTSC default config 0 (settings_reset.c:44: `.enter = Start | Cross`, `.cancel = Triangle | Circle | Square`) — the emulator's 0x4000 click drives the Enter path (:206).

## (4) THE CENSUS ROWS RE-DERIVED — THE SELECT-FAMILY ATTRIBUTION IS REFUTED (all 24 rows)

Method: built the worktree (make -j2), walked all five cutscenes on the staged room GLBs (glbs_tmp/{ER0401,ER0200,ER03FD}.glb) with FOGPOC_VERBOSE+STEPTRACE+CUTTRACE and engine-derived windows; compared the walk's audioIdx progression (one fire per page — events_util.c:577-578) against the ENGINE's own page count (the ~E-capped chains of the message texts) and the census expectations.

### The engine's fire law (one audioCmd per page DISPLAY — the arithmetic)
`Event_DisplayMapMsgWithAudio` (events_util.c:564-580): `Finish`(-1) return → `SD_Call(audioCmds[(*audioIdx)++])` (the INIT tick + every V54 chain advance); `SelectEntry0`(1) → step increment (no fire). So the fire count per cutscene = the total page count of its audio-kind message rows (msg 18 displays twice: 2 rows). The `~J2` VoiceStream chain advance returns **Idle** (map_msg.c:270-274) — that page's advance-fire is SKIPPED by the engine itself (the port models this — W187-A F2).

| cutscene | array (BIN, decomp header) | engine pages/fires | walk fired (my run) | census missing | VERDICT |
|---|---|---|---|---|---|
| AQSH1 | g_Cutscene_MapMsgAudioCmds[84] (map4_s01.h:38) | **76** (15:1+16:2+18:3×2+21:6+27:6+33:5+38:3+41:6+47:3+50:11+61:12+73:1+74:2+76:10+86:4+90:1) | 76, reaches END at 5127 ticks (380 s window) | 13 | 6 = window artifact (the walk needs ~255 s wall; the sweep's pageS budget 228 s cut it at 4633 ticks mid-msg-76 — cmds[70..75]); 7 = cmds[76..82] PAST the 76 pages — **the engine never fires them** (the array is used only by func_800D2408, audioIdx reset at case 0 map4_s01_2.c:373) — the census expectation counts the whole BIN array (overcount) |
| AQRM | Cmds0[4]=[4195,4256,4270,0] + Cmds2=[4248,4193,4335,4246] | group0 (func_800D2F74): 3 (msg 91) | 3, reaches END | 4 | the 4 = func_800D3420's messages (msgs 95/97/98/99) — a SEPARATE map event (room table row 2: trigger idx 17 **TouchObbFacing**) = fnGroup 1; the port's one-event walk (correctly) plays only the booted event; the reference battery itself needed a SEPARATE boot (all.py AQRM.1 with E_PRE) to fire them. NOT a select gate. The harness's expected set unions both fnGroups — an asymmetric comparison |
| GARAGE1 | g_Cutscene_MapMsgAudioCmds[16] | **11** (27:2+29:3+32:4+36:2) | 11, reaches END (1681 ticks) | 4 | cmds[11..14] PAST the 11 pages — **the engine never fires them** (overcount). The walk is complete and correct |
| LAST3 | array[22] | **19** (51:6+57:4+61:5+66:1+68:**1** (the ~J2 page-1 advance returns Idle — no fire)+70:1+71:1) | 19, reaches END (4203 ticks) | 2 | cmds[19..20] PAST the 19 pages — **the engine never fires them** (overcount). NOTE the census's 4799 = cmds[19] — also never fired by the engine |
| LAST4 | (no msgs at all) | 0 | 0, reaches END (3027 ticks) | 1 | SD_Call(4753) lives at case 36 (map7_s03_3.c:6878) — **behind case 33's `EventFlag_449` branch** (:6839-6855): flag false (the headless no-flags default AND the reference's FIN_last4 run, flags=391 only) → `StateStepSet(0, 38)` skips cases 34-37 entirely. The ENGINE never fires 4753 on this path (overcount) |

**NO census row in this block is a select/question gate.** AQSH1's driver messages (15-90, map4_s01_2.c:44-119) carry ZERO ~S codes; the only ~S4 prompts in MAP4_S01 are msgs 100/101 ("push the cabinet?") and 113 ("Take it? [Axe]") — map-OBJECT events (func_800D1FF0 :269 etc.), not DMS cutscene rows. Same for every hasSelection=true site in the corpus maps (all are item-take/door/push events — none of the 44 DMS driver fns). The frozen-gate census signature (§3 RC-1 "steps re-entered ≥100 ticks with the timer frozen") misfires on NORMAL message holds: the msg-carrying case bodies (e.g. AQSH1 case 23 = ONLY the DisplayMapMsg, map4_s01_2.c:504-506) carry no timer row, so the timer legitimately sits at the modal value while the ~J pages play.

### The AQSH1 "never-END"
Also the flat-window artifact: the walk completes at ~5127 ticks (~255 s wall at its 2.977-vb cadence) with the FULL 17-message row set and engine-class pacing — exactly what the W182-D1 gate (mapmsg_tailpage_e2e_test.py, stage B) already pins on main. Re-verified on this worktree (see gates below).
