# W134 / A6 — THE CUTSCENE PRESENTATION LAYER + LAST5's ENDING (the "god-birth + lightning" deep dive)

Scope: the engine's (decomp = ground truth, compiles 1:1) presentation law — messages/subtitles, screen
fades, control freeze/restore — and the FULL verbatim map of map7_s03's finale chain (LAST12 → LAST3/4 |
LAST5 → boss → ending), with the FX the finale fires (lightning, static, bone particles), then the PoC
comparison and the missing-in-port list. Engine paths cited as `src/...` under `/home/z/my-project/silent-hill-decomp`;
PoC paths cited as `src/...` under `/home/z/my-project/PoC`.

The owner's report: **"the majority of the end of the cutscene doesn't play (where god is supposed to be
born and lightning effects)"** — root causes identified in §6 (the chain master + god-birth driver + the
whole map7_s03-local lightning/static FX family are absent; the census splits the finale across three
driver keys with no chaining).

---

## 1. THE MESSAGE/SUBTITLE LAW (verbatim)

### 1.1 The blocking law — `Event_DisplayMapMsgWithAudio` (src/bodyprog/events/events_util.c:564-580)

```c
void Event_DisplayMapMsgWithAudio(s32 mapMsgIdx, u8* audioIdx, const u16* audioCmds) // 0x800869E4
{
    s32 mapMsgState;

    g_SysWork.bgmStatusFlags |= BgmStatusFlag_VoiceDialog;

    mapMsgState = Gfx_MapMsg_Draw(mapMsgIdx);
    if (mapMsgState == MapMsgState_SelectEntry0)
    {
        SysWork_StateStepIncrement(0);
    }
    else if (mapMsgState == MapMsgState_Finish)
    {
        SD_Call(audioCmds[*audioIdx]);
        *audioIdx += 1;
    }
}
```

THE LAW: every driver tick calls this with the message index for the current state step.
`Gfx_MapMsg_Draw` is the blocking gate — the state step does not advance while the message plays
(the driver's `Event_CutsceneTimerAdvance` rows sit *beside* it in the same case, advancing the DMS
timeline while the subtitle gate holds). `MapMsgState_Finish` = **the page-FINISH event**: it fires
`SD_Call(audioCmds[*audioIdx])` — the NEXT XA voice line — and bumps the cursor. One XA fire per
page-Finish, unbounded (a `u8` cursor over the overlay's BIN `u16` array; past the end it reads into
the adjacent `.data` — PoC `src/sh1_dms.c:742-753` models this read-past window verbatim).

### 1.2 `Gfx_MapMsg_Draw` — the page lifecycle (src/bodyprog/text/map_msg.c:39-320)

**First call (state init)** — map_msg.c:79-120 (verbatim excerpts):

```c
    switch (g_SysWork.isMsgStringSet)
    {
        case false:
            g_SysWork.mapMsgTimer            = NO_VALUE;
            g_MapMsg_Select.maxIdx           = NO_VALUE;
            g_MapMsg_Select.selectedEntryIdx = 0;
            g_MapMsg_AudioType               = MapMsgAudioType_None;
            g_MapMsg_CurrentIdx              = mapMsgIdx;
            rolloutState                     = 0;
            menuSelection                    = 0;
            activeMapMsgIdx                  = mapMsgIdx;
            displayLength                    = 0;
            displayLengthInc                 = ROLLOUT_ADVANCE;
            ...
            loadAudio = true;
            g_SysWork.isMsgStringSet++;
            return MapMsgState_Finish;   // <- the boot tick ALSO returns Finish: the first XA line fires
```

**The input gate — which buttons advance a page** — map_msg.c:62-69 (verbatim):

```c
    // Check for user input to skip.
    skip = false;
    if ((g_Controller0->buttonFlags.clicked & (g_GameWorkPtr->config.controllerConfig.enter |
                                               g_GameWorkPtr->config.controllerConfig.cancel)) ||
        (g_Controller0->buttonFlags.held & g_GameWorkPtr->config.controllerConfig.skip))
    {
        skip = true;
    }
```

**The ~J timer countdown** — map_msg.c:159-163 (verbatim):

```c
            if (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer > Q12(0.0f))
            {
                g_SysWork.mapMsgTimer -= g_DeltaTimeRaw;
                g_SysWork.mapMsgTimer  = CLAMP(g_SysWork.mapMsgTimer, Q12(0.0f), INT_MAX);
            }
```

**The page-FINISH gate (unskippable ~J0 pages)** — map_msg.c:174-187 (verbatim):

```c
                if (curMenuSelection == curRolloutState)
                {
                    if (g_MapMsg_Select.maxIdx == curMenuSelection)
                    {
                        if (!((g_MapMsg_AudioType & MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG) || !skip) ||
                            (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer == Q12(0.0f)))
                        {
                            menuSelection = FINISH_MAP_MSG;

                            if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog)
                            {
                                SD_Call(19);       // stop the dialogue XA stream
                            }
                            break;
                        }
                    }
```

i.e. a page finishes when EITHER (a) it's not unskippable and no skip button is held, OR (b) the ~J
timer counted to 0. `~J0` pages (unskippable, `MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG = 1`, map_msg.h:4)
cannot be button-skipped until the timer expires.

**The multi-page advance (the next page)** — map_msg.c:229-283 (verbatim core):

```c
                else if ((!(g_MapMsg_AudioType & MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG) && skip && g_MapMsg_Select.maxIdx != 0) ||
                         (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer == Q12(0.0f)))
                {
                    if (g_MapMsg_Select.maxIdx != NO_VALUE) { ... menuSelection = FINISH_MAP_MSG; break; }

                    g_MapMsg_CurrentIdx++;               // next message in the array
                    g_SysWork.mapMsgTimer = g_MapMsg_Select.maxIdx;

                    displayLength = 0;
                    rolloutState  = 0;

                    if (g_MapMsg_AudioType == MapMsgAudioType_VoiceStream)
                    {
                        loadAudio = false;
                        return MapMsgState_Idle;          // ~J2: the single-stream form does NOT fire SD_Call here
                    }

                    if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog)
                    {
                        SD_Call(19);
                    }

                    loadAudio = true;
                    return MapMsgState_Finish;            // -> Event_DisplayMapMsgWithAudio fires the NEXT XA line
```

**The final return** — map_msg.c:303-317: on `FINISH_MAP_MSG` the state clears
(`g_SysWork.isMsgStringSet = false; g_SysWork.enableHalfHeightGlyphs = false;`) and returns
`g_MapMsg_Select.selectedEntryIdx + 1` (the selection result; 0 = plain exit → the driver's
`MapMsgState_Finish` branch above).

### 1.3 The control codes — `~J0(1.2)/~N/~E` (include/bodyprog/text/text_draw.h:7-20, verbatim)

```c
#if VERSION_REGION_IS(PAL)
    #define MAP_MSG_CODE_MARKER '{' /** Message code start. */
#else
    #define MAP_MSG_CODE_MARKER '~' /** Message code start. */
#endif
#define MAP_MSG_CODE_COLOR         'C' /** Set color. */
#define MAP_MSG_CODE_DISPLAY_ALL   'D' /** Display message instantly with no rollout. */
#define MAP_MSG_CODE_END           'E' /** End message. */
#define MAP_MSG_CODE_HALF_HEIGHT   'H' /** Half-height glyphs. */
#define MAP_MSG_CODE_JUMP          'J' /** Jump timer. */
#define MAP_MSG_CODE_LINE_POSITION 'L' /** Set next line position. */
#define MAP_MSG_CODE_MIDDLE        'M' /** Align center. */
#define MAP_MSG_CODE_NEWLINE       'N' /** Newline. */
#define MAP_MSG_CODE_SELECT        'S' /** Display dialog prompt with selectable entries. */
#define MAP_MSG_CODE_TAB           'T' /** Inset line. */
```

Audio types (include/bodyprog/text/map_msg.h:66-72, verbatim):

```c
typedef enum _MapMsgAudioType
{
    MapMsgAudioType_None                 = 0,
    MapMsgAudioType_VoiceClipUnskippable = 1, /** Set by `~J0`. For unskippable cutscenes with individual audio files per message page. */
    MapMsgAudioType_VoiceClipSkippable   = 2, /** Set by `~J1`. For skippable cutscenes with individual audio files per message page. */
    MapMsgAudioType_VoiceStream          = 3  /** Set by `~J2`. For unskippable cutscenes with a single audio file (e.g. video tape cutscene). */
} e_MapMsgAudioType;
```

**The `~J` parse (the `1.2` seconds)** — src/bodyprog/text/text_draw.c:796-848 (verbatim, NTSC branch):

```c
                    case MAP_MSG_CODE_JUMP:
                        fractionDigits = 0;
                        isFraction     = 0;
                        digit          = 0;

                        // Parse time value.
                        if (g_SysWork.mapMsgTimer == NO_VALUE)
                        {
                            s32 c;

                            mapMsg             = mapMsg + 2;
                            c                  = *mapMsg;
                            g_MapMsg_AudioType = arg + 1;    // '~J0' -> type 1 (unskippable), '~J1' -> 2, '~J2' -> 3

                            while (c != ')')
                            {
                                if (c == '.') { isFraction = 1; }
                                else
                                {
                                    if (isFraction != 0) { fractionDigits++; }
                                    digit *= 10;
                                    digit -= '0' - c;
                                }
                                mapMsg++;
                                c = *mapMsg;
                            }

                            digit = Q12(digit);
                            for (i = 0; i < fractionDigits; i++) { digit /= 10; }

                            g_SysWork.mapMsgTimer = digit;   // e.g. ~J0(1.2) -> Q12(1.2) seconds
                            mapMsg                = mapMsg + 1;
                        }
```

**`~N` (newline)** — text_draw.c:772-794 (verbatim core): `lineIdx++;` + re-anchor X
(center/tab/left per the return code) + `glyphPosY += FONT_12X16_GLYPH_SIZE_Y;` (16 px pitch).
**`~E` (END)** — text_draw.c:870-873 (verbatim): `returnCode = NO_VALUE; lineIdx = FONT_12X16_LINE_COUNT_MAX;`
(the ~E form — vs `'\0'` = `MapMsgReturnCode_Terminate`, text_draw.c:889-892). The literal example from
the finale (map7_s03_3.c:4453): `"~J0(1.2)\tFreeze! ~E "` — 1.2 s unskippable page, ~E ends it.

### 1.4 The window/font layout (text_draw.c)

- **Glyphs**: 12×16 cells from `FONT16.TIM`, 84 glyphs, one texture-page row with 4-pixel padding every
  21st glyph (text_draw.h:22-26 + the `Gfx_StringDraw` doc 134-143). Spaces are `'_'` (advance
  `FONT_12X16_SPACE_SIZE`=6); `' '`/`'\t'` are ignored entirely (text_draw.c:751-761).
- **Line anchors** (`g_MapMsg_ActiveLine.positionIdx`, from `~L<n>`): text_draw.c:697-718 — positionIdx
  1 = `vy = 76 - ((g_MapMsg_WidthIdx - 1) * 16)` (+26 shift when no cutscene border is shown, :609-614),
  4 = `vy = ((FONT_12X16_LINE_COUNT_MAX - g_MapMsg_WidthIdx) * 8) - 76`. Lines are centered:
  `g_StringPosition.vx = -(longestLineWidth >> 1)` (text_draw.c:729).
- **OT layer**: glyphs draw at `g_OtTags0[...][6]` (text_draw.c:688); `DEFAULT_TEXT_LAYER_IDX 6` with the
  note "Values < 6 would make text unaffected by the screen fade effect" (text_draw.h:34) — subtitles sit
  ABOVE the fade tile (fade draws at OT [5], §2.2) so the fade covers them.
- The plain-message path positions the window at `Gfx_StringPositionSet(SCREEN_WIDTH / 8, (SCREEN_HEIGHT / 3) * 2)`
  = (40, 149) (map_msg.c:141-145); the ~S yes/no prompts at `(SCREEN_WIDTH / 10, 16*i + 98)` /
  `(32, 16*i + 96)` (map_msg.c:356-403). Rollout: 2 glyphs/frame NTSC (`ROLLOUT_ADVANCE 2`,
  map_msg.c:46-47), clamp 400 (`MAP_MESSAGE_DISPLAY_ALL_LENGTH`, map_msg.h:8).

---

## 2. THE FADE LAW (verbatim)

### 2.1 The driver API — `Event_ScreenFadeCmd` (src/bodyprog/events/events_util.c:215-298, FULL)

```c
void Event_ScreenFadeCmd(e_ScreenFadeCmd cmd, bool fadeOut, e_ScreenFadeType fadeType, q19_12 fadeTimestep, bool incSubStep) // 0x8008616C
{
    e_ScreenFadeCmd activeCmd;

    // If `cmd == ScreenFadeCmd_Auto`, `sysStateSteps[2]` dictates the command. This field is manipulated often in map event functions.
    if (cmd != ScreenFadeCmd_Auto)
    {
        activeCmd = cmd;
    }
    else
    {
        activeCmd = g_SysWork.sysStateSteps[2];
    }

    switch (activeCmd)
    {
        case ScreenFadeCmd_Start:
            if (fadeType != ScreenFadeType_ScreenBorders)
            {
                g_ScreenFadeTimestep = fadeTimestep;
            }

            if (fadeOut)
            {
                if (fadeType == ScreenFadeType_Black)
                {
                    Screen_FadeStart(false, false, false);
                }
                else if (fadeType == ScreenFadeType_White)
                {
                    Screen_FadeStart(false, false, true);
                }
                else
                {
                    CutsceneBorder_FadeInStart();

                    if (fadeType == ScreenFadeType_CutsceneBorders)
                    {
                        g_SysWork.sysFlags |= SysFlag_CutsceneActive;
                    }
                }
            }
            else
            {
                if (fadeType == ScreenFadeType_Black)
                {
                    Screen_FadeStart(false, true, false);
                }
                else if (fadeType == ScreenFadeType_White)
                {
                    Screen_FadeStart(false, true, true);
                }
                else
                {
                    CutsceneBorder_FadeOutStart();
                }
            }

            // `cmd` will only be different if `ScreenFadeCmd_Auto` was passed.
            if (cmd != ScreenFadeCmd_Start)
            {
                SysWork_StateStepIncrement(2);
            }
            break;

        case ScreenFadeCmd_Wait:
            // `fadeType == ScreenFadeType_Black || fadeType == ScreenFadeType_White`.
            if (fadeType < ScreenFadeType_ScreenBorders)
            {
                if ((fadeOut == false && Screen_IsFadeNone()) ||
                    (fadeOut == true  && Screen_IsFadeFinished()))
                {
                    Event_SysStateStepIncrement(incSubStep);
                }
            }
            else if ((fadeOut == false && g_SysWork.cutsceneBorderState == CutsceneBorderState_None) ||
                     (fadeOut == true  && g_SysWork.cutsceneBorderState == CutsceneBorderState_Shown))
            {
                Event_SysStateStepIncrement(incSubStep);
            }

            break;
    }
}
```

- **FadeTypes**: 0 = Black, 1 = **White** (`Screen_FadeStart(false, in, true)` — the white fade exists and
  is reachable from any driver), 2 = cutscene borders (letterbox), 3 = screen borders.
- **Classes**: `Start` arms the fade (non-blocking — the driver may keep ticking); `Wait` blocks the state
  step until `Screen_IsFadeFinished()` (fade-out) / `Screen_IsFadeNone()` (fade-in). `ScreenFadeCmd_Auto`
  reads the sub-step register `sysStateSteps[2]` (the multi-phase fade sequences in events_util.c:758-1019).

### 2.2 The fade state machine — `Screen_FadeUpdate` (src/bodyprog/screen/fade.c:50-151, core verbatim)

```c
        case SCREEN_FADE_STATUS(ScreenFadeState_FadeOutStart, false):
        case SCREEN_FADE_STATUS(ScreenFadeState_FadeOutStart, true):
            g_Screen_FadeProgress = Q12(0.0f);
            g_Screen_FadeStatus++;

        case SCREEN_FADE_STATUS(ScreenFadeState_FadeOutSteps, false):
        case SCREEN_FADE_STATUS(ScreenFadeState_FadeOutSteps, true):
            Screen_FadeDrawModeSet(drMode);
            queueLength = Fs_QueueGetLength();

            if (g_ScreenFadeTimestep > Q12(0.0f))
            {
                timestep = g_ScreenFadeTimestep;
            }
            else
            {
                timestep = Q12(3.0f) / (queueLength + 1);   // DEFAULT: load-dependent (a busy CD-queue = slower fade)
            }

            g_Screen_FadeProgress += Q12_MULT_PRECISE(timestep, g_DeltaTimeRaw);
            if (g_Screen_FadeProgress >= Q12_CLAMPED(1.0f))
            {
                g_Screen_FadeProgress = Q12_CLAMPED(1.0f);
                g_Screen_FadeStatus++;
            }

            tile->r0 = Q12_TO_Q8(g_Screen_FadeProgress);
            tile->g0 = Q12_TO_Q8(g_Screen_FadeProgress);
            tile->b0 = Q12_TO_Q8(g_Screen_FadeProgress);
            break;
        ...
        case SCREEN_FADE_STATUS(ScreenFadeState_FadeInSteps, false):
        case SCREEN_FADE_STATUS(ScreenFadeState_FadeInSteps, true):
            Screen_FadeDrawModeSet(drMode);
            ... timestep = g_ScreenFadeTimestep > 0 ? g_ScreenFadeTimestep : Q12(3.0f);
            g_Screen_FadeProgress -= Q12_MULT_PRECISE(timestep, g_DeltaTimeRaw);
            if (g_Screen_FadeProgress <= Q12(0.0f))
            {
                g_Screen_FadeProgress = Q12(0.0f);
                Screen_FadeReset();
                return;
            }
            ...
```

- The fade is a **fullscreen TILE primitive** (double-size, centered, `D_800A8E74`, fade.c:25-28) whose
  `r0=g0=b0` = the Q12 progress 0→255, drawn at **OT bucket [5]** (`ot = &g_OtTags0[g_ActiveBufferIdx][5]`,
  fade.c:148) — i.e. behind the text (layer 6) and above the world. `Screen_FadeDrawModeSet` (fade.c:33-43)
  swaps the DR_MODE blend setup for the WHITE flag (`IS_SCREEN_FADE_WHITE`, bit 3 of `g_Screen_FadeStatus`,
  fade.h:32-42). Duration: `timestep` Q12-units/sec, so `Q12(1.5)` ⇒ full fade in 2/3 s; `Q12(0.0)` ⇒ the
  load-dependent default `3/(queueLength+1)`.
- Macros (fade.h:48-77): `Screen_IsFadeFinished()` = state==`FadeOutComplete`; `Screen_IsFadeNone()` =
  state==`None`; `Screen_FadeStart(reset, fadeIn, isWhite)` packs the state (the reset==false form jumps
  straight to `FadeOutSteps`, keeping existing progress).

### 2.3 The cutscene border (letterbox) — src/bodyprog/screen/cutscene_border.c:80-183 (core verbatim)

```c
    switch (g_SysWork.cutsceneBorderState)
    {
        case CutsceneBorderState_FadeInStart:  g_SysWork.cutsceneBorderState++;
        case CutsceneBorderState_FadingIn:
            g_Screen_BlackBorderShade += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 1.0f);
            if (g_Screen_BlackBorderShade >= Q12_CLAMPED(1.0f)) { ... g_SysWork.cutsceneBorderState++; }
            Screen_BlackBorderDraw(poly, g_Screen_BlackBorderShade);
            break;

        case CutsceneBorderState_ForceShow:
        case CutsceneBorderState_FadeOutStart:
            g_Screen_BlackBorderShade = Q12_CLAMPED(1.0f);
            g_SysWork.cutsceneBorderState++;

        case CutsceneBorderState_Shown:        Screen_BlackBorderDraw(poly, g_Screen_BlackBorderShade); break;

        case CutsceneBorderState_FadingOut:
            g_Screen_BlackBorderShade -= Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 1.0f);
            if (g_Screen_BlackBorderShade <= Q12(0.0f)) { ... CutsceneBorder_Reset(); return; }
            Screen_BlackBorderDraw(poly, g_Screen_BlackBorderShade);
            break;

        case CutsceneBorderState_Reset:
            g_Screen_BlackBorderShade            = Q12(0.0f);
            g_SysWork.cutsceneBorderState = CutsceneBorderState_None;
            g_SysWork.sysFlags           &= ~SysFlag_CutsceneActive;      // <- the flag clears HERE
            return;
    ...

    ot = &g_OtTags0[g_ActiveBufferIdx][4];
    AddPrim(ot, poly);
    AddPrim(ot, &poly[2]);
    AddPrim(ot, drMode);

    if (!(g_SysWork.sysFlags & SysFlag_CutsceneActive))
    {
        vcChangeProjectionValue(SCREEN_GEOM_DIST + Q12_MULT(377 - SCREEN_GEOM_DIST, g_Screen_BlackBorderShade)); // the FOV squeeze
    }
```

Bars: top/bottom black POLY_G4 quads, outer edge → ±96 (cutscene_border.c:21-24); 1.0/s fade rate;
`vcSetEvCamRate(g_Screen_BlackBorderShade)` at :120 also slows the auto-camera with the border's shade.
`SysFlag_CutsceneActive` (bit 3, game.h:78) is set when a `ScreenFadeType_CutsceneBorders` fade starts
(events_util.c:251-254) and cleared ONLY by `CutsceneBorderState_Reset` (cutscene_border.c:167) — it gates
the border's own projection-distance blend (the FOV squeeze) and nothing else (full-repo grep: the only
consumers are cutscene_border.c:179 and the setters).

---

## 3. THE CONTROL/RESTORE LAW

### 3.1 Freeze — `Player_ControlFreeze` (src/maps/common/characters/player.c:245-293, verbatim)

```c
void Player_ControlFreeze(void)
{
    ...
    g_Player_PrevWeaponAttack = NO_VALUE;

    g_Player_CutsceneState               = PlayerCutsceneState_RunForward;
    D_800C4588                       = 0;
    g_Player_DisableControl          = true;      // <- THE input kill switch
    g_Player_IsInWalkToRunTransition = false;

    g_Player_MoveStickMag = Q7(0.0f);

    playerChara->properties.player.afkTimer        = Q12(0.0f);
    playerChara->properties.player.runStepSfxCount = 0;
    playerChara->properties.player.exhaustionTimer = Q12(0.0f);

    Player_ExtraStateSet(playerChara, playerExtra, PlayerState_Reset);

    g_Player_IsShooting = false; ... (all 13 Is* locomotion flags cleared, :268-280)

    sharedData_800E39D8_0_s00 = 0;

    playerChara->collision.cylinder.innerRadius  = Q12(0.0f);
    PLAYER_PROPS().flags                        |= PlayerFlag_Unk4 | PlayerFlag_Unk5;
    playerChara->flags                          |= CharaFlag_Unk4;
    playerChara->collision.state                 = CharaCollisionState_4;

    if (PLAYER_COMBAT().weaponAttack < WEAPON_ATTACK(AttackType_Handgun, AttackInputType_Tap))
    {
        PLAYER_COMBAT().weaponAttack = WEAPON_ATTACK_ID_GET(PLAYER_COMBAT().weaponAttack);
    }
}
```

`g_Player_DisableControl` is consumed at player_control.c:909/918 (the stick/action gate) and :7049
(damage gate). **Freeze is idempotent, and its per-tick site fires only while NO message string is
set** — `if (g_SysWork.isMsgStringSet == false) { g_MapOverlayHdr.playerControlFreeze(); }`
(src/bodyprog/events/game_sys_states.c:713-716), inside `SysState_ReadMessage_Update`
(game_sys_states.c:680-734): the state that runs the map_events rows declaring
`.sysState = SysState_ReadMessage` (events_main.c:203) — the standalone memo/touch reads, NOT the
cutscene drivers (those declare `SysState_EventCallback`, e.g. map0_s01/map_events.c:46, and freeze
at their own case 0). The guard fires on the state's entry tick — before `Gfx_MapMsg_Draw`'s INIT
branch sets the string (map_msg.c:79-119) — and on any later tick where the string is not set;
through the display (`isMsgStringSet == true`) the call is SKIPPED, and the freeze HOLDS because
the state's only release is the SelectEntry0 exit (game_sys_states.c:726-731: the completeFlag
set + `SysWork_StateSetNext(SysState_Gameplay)` + `playerControlUnfreeze(false)`; the string is
cleared at FINISH_MAP_MSG on the same return, map_msg.c:308-317).

### 3.2 Restore — `Player_ControlUnfreeze` (player.c:295-370, verbatim core)

```c
void Player_ControlUnfreeze(bool setIdle)
{
    ...
    g_Player_DisableControl = false;

    if (setIdle)
    {
        PLAYER_EXTRA().state          = PlayerState_None;
        PLAYER_EXTRA().upperBodyState = PlayerUpperBodyState_None;
        PLAYER_EXTRA().lowerBodyState = PlayerLowerBodyState_None;

        player->model.anim.status      = ANIM_STATUS(HarryAnim_Idle, true);
        player->model.anim.keyframeIdx = 503;
        ...
    }
    else { Player_ExtraStateSet(player, extra, PlayerState_None); }

    player->attackReceived  = NO_VALUE;
    player->attackingNpcIdx = NO_VALUE;
    g_SysWork.npcIdxs[1]    = NO_VALUE;
    g_SysWork.npcIdxs[0]    = NO_VALUE;
    ...
    player->collision.cylinder.innerRadius = DEFAULT_PLAYER_CYLINDER_INNER_RADIUS;
    Player_CollisionReset();
    PLAYER_PROPS().flags &= ~(PlayerFlag_Unk2 | PlayerFlag_SfxActive | ...);
```

### 3.3 The cutscene-END restore block (the master's `default:` — map7_s03_3.c:5493-5522, verbatim)

```c
        default:
            Player_ControlUnfreeze(true);                       // 1. control back (idle pose)
            SysWork_StateSetNext(SysState_Gameplay);            // 2. leave the event-callback state
            vcReturnPreAutoCamWork(true);                        // 3. camera: restore the pre-cutscene auto-cam work

            if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
            {
                func_800DD9D4(&NPC_CHARA(2));                    // 4a. Incubus boss init (vial path)
            }
            else
            {
                func_800E9498();                                 // 4b. charaUpdateFuncs[Chara_Incubator] = MonsterIncubator_Update (map7_s03_3.c:8092-8095)
                func_800DFB74(&NPC_CHARA(4));                    //     Incubator (MAR) boss init (no-vial path)
            }

            Savegame_EventFlagSet(EventFlag_577);                // 5. the event's completeFlag -> the tick event stops firing

            Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, Q12(0.0f), false);  // 6. fade-IN from black
            Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false);  // 7. cutscene-border fade-OUT (letterbox off)

            g_Cutscene_Timer = NO_VALUE;                         // 8. DMS updates stop

            func_8003D01C();
            Player_WeaponAttackRestore();                        // 9. weapon back in hand
            SD_Call(19);                                         //    + stop any dialogue XA
            func_800E14DC(&PLAYER_CHARA(), &NPC_CHARA(2), 1);    // 10. aim the auto-cam at the boss (warp)

            D_800F4805               = 0;
            g_SysWork.lightIntensity = Q12(1.0f);                // 11. light intensity back to full
            break;
```

What restores at cutscene end (complete list): control, sysState → gameplay, the pre-cutscene camera
(`vcReturnPreAutoCamWork`), the fade-in, the letterbox out, the cutscene timer, the weapon, the dialogue
XA, the boss camera target, the light intensity. HUD hiding is implicit — the gameplay screen-state
redraws it; the cutscene visuals rely on `g_Player_DisableControl` + the border/FOV squeeze, not a HUD flag.

### 3.4 How the driver ticks — `SysState_EventCallback_Update` (game_sys_states.c:805-814, verbatim)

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

One call per tick at real-time delta. Event selection (events_main.c:59-104): walk `mapEvents[]` in order;
`requiredFlag` must be set, `completeFlag` must NOT be; `EventTriggerType_Tick` wins immediately and
**blocks all later rows** until its flags change ("Will skip processing any later events", events_main.c:95-97).

---

## 4. THE LAST5 ENDING STORYBOARD (tick-accurate, the deliverable)

### 4.0 The event table (src/maps/map7_s03/map_events.c:3-104, verbatim — MAP_EVENTS[13])

```c
s_EventData MAP_EVENTS[13] = {
    // [0]
    { .requiredFlag = EventFlag_587, .completeFlag = EventFlag_588, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 7, // `func_800E9AC8`
    },
    // [1]
    { .requiredFlag = EventFlag_583, .completeFlag = EventFlag_589, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_Fmv, .eventParam = 3, .transitionFlags = AreaTransitionFlag_UnfreezeWorld, },
    // [2]
    { .requiredFlag = EventFlag_584, .completeFlag = EventFlag_590, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 6, // `func_800E9C28`
    },
    // [3]
    { .requiredFlag = EventFlag_585, .completeFlag = EventFlag_590, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_Fmv, .eventParam = 2, .transitionFlags = AreaTransitionFlag_UnfreezeWorld, },
    // [4]
    { .requiredFlag = EventFlag_586, .completeFlag = EventFlag_590, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_Fmv, .eventParam = 1, .transitionFlags = AreaTransitionFlag_UnfreezeWorld, },
    // [5]
    { .requiredFlag = EventFlag_590, .completeFlag = EventFlag_589, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_Fmv, .transitionFlags = AreaTransitionFlag_UnfreezeWorld, },
    // [6]
    { .requiredFlag = EventFlag_589, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 8, // `func_800E9C28`
    },
    // [7]
    { .completeFlag = EventFlag_577, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 2, // `func_800E3390`  <- THE FINALE CHAIN MASTER
    },
    // [8]
    { .requiredFlag = EventFlag_578, .completeFlag = EventFlag_579, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 3, // `func_800E3B6C`  <- post-Incubus-boss (Good endings)
    },
    // [9]
    { .requiredFlag = EventFlag_579, .completeFlag = EventFlag_580, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_Fmv, .eventParam = 4, .transitionFlags = AreaTransitionFlag_SkipFadeIn, },
    // [10]
    { .requiredFlag = EventFlag_580, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 4, // `func_800E3C48`  <- ENDAA/ENDBA branch
    },
    // [11]
    { .requiredFlag = EventFlag_582, .triggerType = EventTriggerType_Tick,
      .sysState = SysState_EventCallback, .eventParam = 5, // `func_800E3D18` -> func_800E7380 <- post-Incubator-boss (Bad endings)
    },
    // [12]
    { .triggerType = EventTriggerType_EndOfArray, },
};
```

**Event [7] has NO requiredFlag + triggerType Tick ⇒ the finale chain starts on the FIRST tick in
map7_s03** (entering the ritual room = the cutscene starts immediately) and stops when 577 is set.

**The ending index** (map7_s03_3.c:8180-8193, verbatim):

```c
    if (Savegame_EventFlagGet(EventFlag_449))            // 449 = Cybil saved
    { g_EndingIdx = GameEnding_GoodPlus; }
    else
    { g_EndingIdx = GameEnding_Good; }

    // Switch to `GameEnding_BadPlus` or `GameEnding_Bad` if vial wasn't found.
    if (!Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
    { g_EndingIdx += 2; }
```

- **Vial path (Good/Good+)**: func_800E3390 → func_800E4714 → **func_800E514C (LAST3.DMS)** → boss =
  **Chara_Incubus** (spawned by func_800E514C case 52; death at incubus.c:833 sets 578) → [8] func_800E3B6C
  (func_800E62CC = **LAST4.DMS**) → [9] FMV → [10] ENDAA/ENDBA → [0] credits.
- **No-vial path (Bad/Bad+ = the "god is born" path)**: func_800E3390 → func_800E4714 (birth, LAST12.DMS)
  → **func_800E70F0 (LAST5.DMS conversation)** → master default → boss = **Chara_Incubator** (MAR;
  MonsterIncubator_Update; death at monster_incubator.c:514 sets 582) → [11] func_800E3D18 →
  **func_800E7380 (the LAST5.DMS ending epilogue, t=69→301)**.

**The DMS files** (parsed from `PoC/input/anim/*.DMS`, header @0 = {isLoaded, charCount, segCount, pad,
totalFrames, segPtr, origin, charEntPtr}):
- `LAST12.DMS` — 342 frames, tracks `SIBY/ARSI/DARI/LIGH/L_IN/MAR/HERO` (MAR = 3 kf: the Incubator rise
  at the tail), camera 15 kf. Drives func_800E3F30/func_800E4714 (table `D_800ED230[0]`, buffer 20).
- `LAST3.DMS` — 731 frames, 10 tracks (`BAR/BOS/HERO/KAU/DARI/LIGH/L_IN/LITL/MAR/BIN`). func_800E514C.
- `LAST4.DMS` — 1123 frames, 8 tracks (`BOS/HERO/BAR/LIGH/L_IN/BABY/SIBY/KAU`). func_800E62CC.
- `LAST5.DMS` — **302 frames**, tracks **`HERO/MAR/DARI/LIGH/L_IN`** — one file for BOTH phases: the
  conversation (t=0→68, func_800E70F0) and the ending epilogue (t=69→301, func_800E7380). **LIGH and
  L_IN carry 81 keyframes each** — the light flickers 81 times across the finale: the DMS's own lightning
  strobe track.
- `ENDC.DMS` — 401 frames (`HERO/SIBY/LIGH/L_IN`) — loaded by func_800E7380 case 11 if flag 449.

**The shared per-frame updater** — `Map_CutsceneObjectsUpdate` (map7_s03_3.c:5187-5254): for every flag
(`g_Cutscene_UpdateHero/Sibyl/Daria/Arsia/Kau/Mar/Bar/Litl/Bos/Bin/Baby`) calls
`Dms_CharacterTransformGet(&NPC_CHARA(n), ..., "NAME", g_Cutscene_Timer, D_800ED230[D_800F4806])`,
then `Dms_CameraTargetsGet` → `vcUserCamTarget/vcUserWatchTarget` (the DMS camera), then the DMS "LIGHT"
and "L_INT" tracks → `g_SysWork.lightPosition` + the light rotation (ratan2, :5247-5252). D_800F4806
selects the active DMS: 0 = LAST12 (buffer 20), 1 = LAST3/4/5 (buffer 18).

### 4.1 The master chain driver — `func_800E3390` (map7_s03_3.c:5256-5531, verbatim, abridged comments)

```c
void func_800E3390(void) // 0x800E3390
{
    s32 i;

    if (Pad_ButtonClickedBind(skip) && D_800F4805 > 0 && D_800F4805 < 4)      // THE CUTSCENE SKIP
    {
        D_800F4805 = 5;
        Savegame_EventFlagClear(EventFlag_576);
        SD_Call(19);                                                          // kill the dialogue XA
    }

    switch (D_800F4805)
    {
        case 0:                                                                // --- BOOT ---
            // Freeze player.
            Player_ControlFreeze();
            func_8003A16C();                                                   // savegame checkpoint update
            WorldEnv_PresetsSet(18, 18);                                       // ritual-room env presets
            LensFlare_LensFlareDisable();

            g_Cutscene_UpdateSibyl = false; ... g_Cutscene_UpdateNu = true; g_Cutscene_UpdateBaby = false;
            D_800F4813 = 0; ... D_800F481B = 0;

            Anim_CharaTypeAnimInfoClear();
            WorldGfx_CharaLmBufferAssign(CHARA_FORCE_FREE_ALL);                // free ALL chara LM buffers

            Screen_FadeTimestepReset();
            CutsceneBorder_ForceShow();                                        // letterbox ON instantly
            g_SysWork.sysFlags |= SysFlag_CutsceneActive;

            func_800E0A34();                                                   // load BOSEF00.TIM (boss effect texture)

            Fs_QueueStartRead(FILE_ANIM_LAST12_DMS, FS_BUFFER_20);            // <<< LAST12.DMS load
            Fs_QueueWaitForEmpty();
            Dms_HeaderFixOffsets(FS_BUFFER_20);

            D_800F4806 = 0;                                                    // DMS table 0 = LAST12
            g_Cutscene_Timer = Q12(0.0f);

            func_8003D03C();
            Player_EmptyWeaponHandSet();
            func_800E94AC();                                                   // charaUpdateFuncs[Chara_Incubator] = Incubator_Update
            func_800E94F4();
            Anim_CharaTypeAnimInfoClear();

            Savegame_EventFlagSet(EventFlag_576);
            Savegame_EventFlagSet(EventFlag_591);
            D_800F4805++;

        case 1:
            if (Savegame_EventFlagGet(EventFlag_449))      // Cybil saved -> the prelude scene
            { func_800E3F30(); }
            else
            { D_800F4805++; func_800E4714(); }
            break;

        case 2:
            func_800E4714();                                                  // <<< THE GOD-BIRTH DRIVER
            break;

        case 3:
            if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
            { func_800E514C(); }                                              // vial: Kaufmann/LAST3
            else
            { func_800E70F0(); }                                              // no-vial: LAST5
            break;

        case 5:                                                              // --- (SKIP PATH ONLY) fade-out + boss BGM ---
            Event_ScreenFadeCmd(ScreenFadeCmd_Start, true, 0, Q12(0.0f), false);

            if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
            { D_800F4805++; SysWork_StateStepSet(0, 0); }                    // -> 6
            else
            { D_800F4805 += 2; }                                              // -> 7 (no-vial skips the Track40 arm!)

        case 6:
            Bgm_CrossfadeToTrack(BgmCmd_Track40);                             // boss music (vial path only)

            if (g_SysWork.sysStateSteps[0] != 0) { D_800F4805++; }
            break;

        case 7:
            if (Screen_IsFadeFinished()) { D_800F4805++; }
            break;

        case 8:                                                              // --- (SKIP PATH ONLY) boss spawn at its DMS end-pose ---
            for (i = 0; i < ARRAY_SIZE(g_SysWork.npcs); i++)
            { func_800E9490(&NPC_CHARA(i)); }                                 // despawn ALL NPCs

            if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
            {
                if (!D_800F4815) { Fs_QueueStartRead(FILE_ANIM_LAST3_DMS, FS_BUFFER_18); }
                Fs_QueueWaitForEmpty();
                Dms_HeaderFixOffsets(FS_BUFFER_18);
                if (!D_800F4816) { Fs_QueueStartRead(FILE_ANIM_LAST4_DMS, FS_BUFFER_20); Fs_QueueWaitForEmpty(); }

                D_800F4806 = 1;
                if (D_800F4813 != 2)
                {
                    if (!D_800F4813)
                    {
                        WorldGfx_CharaLmBufferAssign(CHARA_FORCE_FREE_ALL);
                        func_800E9260(Chara_Incubus, 1);                      // <<< the INCUBUS model load
                    }
                    func_800E941C();                                          // Fs_QueueWaitForEmpty + WorldGfx_CharaModelProcessAllLoads
                }

                func_800E9444(Chara_Incubus, &NPC_CHARA(2));                 // <<< the INCUBUS slot spawn (NPC2="BOS")
                func_800DD9B0(&NPC_CHARA(2));

                g_Cutscene_UpdateBaby  = false; ... g_Cutscene_UpdateBos   = true;
                g_Cutscene_Timer       = Q12(670.0f);                        // Incubus spawn pose = LAST3 @ t=670
            }
            else
            {
                if (!D_800F4817) { Fs_QueueStartRead(FILE_ANIM_LAST5_DMS, FS_BUFFER_18); }
                Fs_QueueWaitForEmpty();
                Dms_HeaderFixOffsets(FS_BUFFER_18);

                D_800F4806 = 1;
                if (D_800F4813 != 2)
                {
                    if (!D_800F4813)
                    {
                        WorldGfx_CharaLmBufferAssign(CHARA_FORCE_FREE_ALL);
                        func_800E9260(Chara_Incubator, 1);                    // <<< the INCUBATOR (MAR) model load
                    }
                    func_800E941C();
                }

                func_800E9444(Chara_Incubator, &NPC_CHARA(4));               // <<< the GOD slot spawn (NPC4="MAR")
                func_800E9498();                                             // charaUpdateFuncs[Chara_Incubator] = MonsterIncubator_Update

                g_Cutscene_UpdateBaby  = false; ... g_Cutscene_UpdateMar   = true;
                g_Cutscene_Timer       = Q12(68.0f);                          // Incubator pose = LAST5 @ t=68 (post-birth)

                func_800DFB50(&NPC_CHARA(4));
            }

            func_800D9394();
            Fs_QueueWaitForEmpty();

            g_Cutscene_UpdateHero = true;

            Model_AnimFlagsSet(&PLAYER_CHARA().model, 2);
            Map_CutsceneObjectsUpdate();                                      // one update at the boss pose

            D_800F4805 = NO_VALUE;

            if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial)) { func_800E1788(-1); }
            else                                                               { func_800E1788(6); }   // FX state off/6

            Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, Q12(0.0f), false);   // fade back in

        default:                                                               // --- THE CUTSCENE END / RESTORE ---
            ... (§3.3's full block verbatim: unfreeze, SysState_Gameplay, camera restore,
                boss init func_800DD9D4/func_800E9498+func_800DFB74, EventFlag_577,
                fade-in + border-out, timer NO_VALUE, weapon restore, SD_Call(19),
                func_800E14DC camera->boss, lightIntensity 1.0) ...

            D_800F4805               = 0;
            g_SysWork.lightIntensity = Q12(1.0f);
            break;
    }

    Map_CutsceneObjectsUpdate();                                               // the per-frame DMS updater (EVERY tick)

    if (g_Cutscene_UpdateMar && D_800F4805 == 3 && Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
    {
        NPC_CHARA(4).rotation.vy += Q12_ANGLE(180.0f);                         // vial path: MAR flips to face away
    }
}
```

**NOTE (a real decomp quirk)**: there is **no `case 4`** in this switch. The non-skip path runs
sub-driver → `D_800F4805++` → 4 → falls straight into `default:` (the END/restore). Cases 5-8 are
reachable **only via the skip button** (`Pad_ButtonClickedBind(skip)` at :5260). On the no-vial SKIP path
`D_800F4805 += 2` jumps 5→7, deliberately skipping the Track40 crossfade — the Incubator (no-vial) fight
gets no boss-music change on either path (Track40 is armed only by the vial path: `func_800E514C` case 21
`Bgm_NewSongPlay(BgmCmd_Track40)` at map7_s03_3.c:6262, or the skip-path case 6 at :5365).

### 4.2 THE GOD-BIRTH DRIVER — `func_800E4714` (map7_s03_3.c:5839-6109), the END PORTION verbatim

This runs on **LAST12.DMS (D_800F4806 = 0), timer 92→341** (the master case 0/1 booted it at t=0; the
first states 0-6 walk the pre-birth dialogue on the same file). Cases 0-18 = the setup + the Alessa
reveal + the **XA600 scream**; cases 19-30 = **THE GOD BIRTH**:

```c
        case 19:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 171, false);   // Harry anim 171
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(1), 18, false);     // Dahlia anim 18
            func_800E1788(1);                                                               // <<< LIGHTNING STATE 1 (the birth flash #1)
            SysWork_StateStepIncrement(0);

        case 20:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(208.0f), Q12(231.0f), true, true);
            break;                                                                          // t: 208 -> 231 (2.3 s @ 10/s)

        case 21:
            g_Cutscene_UpdateDaria = false;                                                 // Dahlia's DMS track OFF

            Model_AnimFlagsClear(&NPC_CHARA(1).model, 2);
            func_800E941C();                                                                // flush model loads
            func_800E9444(Chara_Incubator, &NPC_CHARA(4));                                  // <<< THE GOD (Incubator/MAR) SLOT SPAWN at NPC4

            D_800F4814 = 2;

            Model_AnimFlagsClear(&NPC_CHARA(4).model, 2);
            SysWork_StateStepIncrement(0);

        case 22:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(232.0f), Q12(287.0f), false, true);

            if (g_Cutscene_Timer > Q12(230.0f))
            {
                if (D_800F481B == 0)
                {
                    Model_AnimFlagsClear(&NPC_CHARA(2).model, 2);                           // Alessa's model frozen (dies)
                    func_800E1788(2);                                                       // <<< LIGHTNING STATE 2 (birth flash #2, t>230)
                    D_800F481B++;
                }
            }

            if (g_Cutscene_Timer > Q12(260.0f) && D_800F481B == 1)
            { D_800F481B++; }

            if (g_Cutscene_Timer > Q12(285.0f))
            {
                if (D_800F481B == 2)
                {
                    func_800E1788(3);                                                       // <<< LIGHTNING STATE 3 (birth flash #3, t>285)
                    D_800F481B++;
                }
            }
            break;                                                                          // t: 232 -> 287 (5.5 s)

        case 23:
            func_800E9490(&NPC_CHARA(2));                                                   // despawn Alessa (ARSIA)
            g_Cutscene_UpdateArsia = false;
            g_Cutscene_UpdateNu    = false;
            SysWork_StateStepIncrement(0);

        case 24:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(232.0f), Q12(292.0f), false, true);
            break;

        case 25:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(4), 1, false);     // <<< the INCUBATOR BIRTH ANIM (state 1)

            g_Cutscene_UpdateMar = true;                                                    // <<< MAR's DMS track ON (the god now DMS-driven)

            Model_AnimFlagsSet(&NPC_CHARA(4).model, 2);
            func_800DD7D0(&NPC_CHARA(1).position);                                         // arm the ground-static grid at Dahlia's cell

            D_800F4828 = 1;                                                                 // <<< the per-frame static overlay ON (func_800DD868)

            SysWork_StateStepIncrement(0);

        case 26:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(232.0f), Q12(332.0f), false, true);
            break;                                                                          // t: 232 -> 332 (10 s) — THE RISE

        case 27:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(4), 2, false);      // <<< the INCUBATOR BIRTH ANIM (state 2)
            SysWork_StateStepIncrement(0);

        case 28:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(232.0f), Q12(341.0f), true, true);
            break;                                                                          // t: 232 -> 341 (10.9 s) — end of LAST12

        case 29:
            g_Cutscene_UpdateArsia = false;
            func_800D9394();

            if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial))
            {
                Fs_QueueStartRead(FILE_ANIM_LAST3_DMS, FS_BUFFER_18);                      // vial: LAST3.DMS
                D_800F4815 = 1;
            }
            else
            {
                Fs_QueueStartRead(FILE_ANIM_LAST5_DMS, FS_BUFFER_18);                      // <<< no-vial: LAST5.DMS READ
                D_800F4817 = 1;
            }

            SysWork_StateStepIncrement(0);

        case 30:
            Event_WaitTimer(Q12(4.0f), false);                                              // 4 s load settle
            break;

        default:
            g_SysWork.sysStateSteps[0] = 0;
            D_800F4805++;                                                                   // -> master state 3 (LAST5 / LAST3)
            break;
    }

    if (D_800F4828 != Q12(0.0f))
    {
        func_800DD868();                                                                     // <<< per-frame ground-static overlay (the birth aura)
    }
```

The preceding states (the same driver, for context — cites only):
- case 0 (5845-5868): `g_Cutscene_UpdateHero = true`; !flag449 ⇒ `func_800E9260(Chara_Alessa, 2)` +
  `func_800E9260(Chara_EndingDahlia, 3)` (Alessa + Dahlia MODEL LOADS), player SetState 153,
  lightIntensity 0.8, EventFlag_592.
- case 2 (5880-5883): fade-IN black + timer 92→112.
- cases 3-15 (5885-5965): messages 24/30/31/35/44/49 (the "Where's Cheryl / It's been a long seven
  years / My daughter will be the mother of God!" dialogue), timer 92→142→143→207 (8.5/s at the Dahlia
  monologue), `SD_Call(19)`.
- case 7 (5911-5916): player SetState 70, **`func_800E9260(Chara_Incubator, 1)`** — the Incubator model
  loaded EARLY (before the birth: `D_800F4814 = 1`).
- cases 16-18 (5967-5990): **`SD_Call(Sfx_XaAudio600)`** (the Alessa/Cheryl scream, XA id 4696), then
  two `Sd_AudioStreamingCheck() == AudioStreamingState_XaPlaying` holds (the audio-streaming gate) while
  the timer runs 143→207.
- case 15 (5957-5959): `Savegame_EventFlagSet(EventFlag_593); Savegame_EventFlagSet(EventFlag_575);`

### 4.3 THE LAST5 DRIVER — `func_800E70F0` (map7_s03_3.c:7009-7076, **FULL**)

```c
void func_800E70F0(void) // 0x800E70F0
{
    switch (g_SysWork.sysStateSteps[0])
    {
        case 0:
            Fs_QueueWaitForEmpty();
            Dms_HeaderFixOffsets((s_DmsHeader*)FS_BUFFER_18);          // LAST5.DMS (loaded by func_800E4714 case 29)

            D_800F4806 = 1;                                             // DMS table 1 = buffer 18
            g_Cutscene_Timer = Q12(0.0f);                               // t=0 of the 302-frame file
            g_Cutscene_MapMsgAudioIdx = 0;

            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 51, false);   // Harry idle-look
            func_800E1788(4);                                           // <<< LIGHTNING STATE 4 (the continuous strikes, §4.6)

            Model_AnimFlagsSet(&NPC_CHARA(1).model, 2);
            g_SysWork.lightIntensity = Q12(0.8f);
            SysWork_StateStepIncrement(0);

        case 1:
            Event_DisplayMapMsgWithAudio(74, &g_Cutscene_MapMsgAudioIdx, &D_800ED88C);      // "It's awakening! It's awake!"
            break;                                                      // XA 4756

        case 2:
            Event_DisplayMapMsgWithAudio(76, &g_Cutscene_MapMsgAudioIdx, &D_800ED88C);      // "Cheryl!!"
            g_Cutscene_Timer = Q12(1.0f);                               // hold the DMS at t=1 during the line
            break;                                                      // XA 4758

        case 3:
            Event_DisplayMapMsgWithAudio(78, &g_Cutscene_MapMsgAudioIdx, &D_800ED88C);      // "This is a God!"
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(2.0f), Q12(33.0f), true, false);  // t: 2 -> 33
            break;                                                      // XA 4791

        case 4:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(1), 17, false);    // Dahlia anim 17
            Event_DisplayMapMsgWithAudio(80, &g_Cutscene_MapMsgAudioIdx, &D_800ED88C);      // "_ " (13.2 s blank hold)
            func_800E1788(5);                                           // <<< LIGHTNING STATE 5 (the god-lightning barrage, §4.6)
            func_800DAD54();                                            // <<< static-particles reset (400 slots, §4.7)
            func_800DB288();                                           // <<< static-particles spawn on Harry's 17 bones, §4.7
            SysWork_StateStepIncrement(0);

        case 5:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(2.0f), Q12(41.0f), true, true);   // t: 2 -> 41 (3.9 s)
            break;

        case 6:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(42.0f), Q12(68.0f), true, true);  // t: 42 -> 68 (2.6 s) = END of phase 1
            break;

        case 7:
            Event_ScreenFadeCmd(ScreenFadeCmd_Auto, true, 0, Q12(0.0f), false);            // fade-OUT to black (auto via sysStateSteps[2])
            break;

        default:
            g_SysWork.sysStateSteps[0] = 0;
            D_800F4805++;                                               // -> master 4 -> default: the boss hand-off (§3.3)

            func_800E9490(&NPC_CHARA(1));                              // despawn Dahlia

            g_Cutscene_UpdateDaria = false;
            break;
    }

    if (g_SysWork.sysStateSteps[0] >= 5 && g_SysWork.sysStateSteps[0] < 8)
    {
        func_800DB154(&g_NpcBoneCoords[HarryBone_Root]);                // <<< per-frame: the static sprites follow Harry's bones (§4.7)
    }
}
```

Messages + XA (map7_s03_3.c:4506-4512, verbatim):

```c
    /* 74 */ "~J0(3.4)\tIt's_awakening! ~N\n\t\t\tIt's_awake! ",
    /* 75 */ "~J0(3.0)\tNow_no_one_can_interfere! ~E ",
    /* 76 */ "~J0(1.2)\tCheryl!! ",
    /* 77 */ "~J0(3.5)\tGive_up! ~N\n\t\t\tThat_person_no_longer_exists. ~E ",
    /* 78 */ "~J0(2.0)\tThis_is_a_God! ",
    /* 79 */ "~J2(4.9)\tDescended_among_us_to_reach_out ~N\n\t\t\tand_save_us! ~E ",
    /* 80 */ "~J0(13.2)\t_ ~E ",
```

(The ~J2 row 79 — the single-stream form — is the page Dahlia's "Descended among us..." rides when the
engine walks msg 78's chain; the audio-cmd arrays below carry its line.) The XA table `D_800ED88C`
(USA sym: `D_800ED88C = 0x800EFC30`, 6 u16s — values from the PoC census' BIN read
`tools/driver_semantics.json` LAST5.arrays): `[4756, 4758, 4791, 4740, 4705, 4695]`.

### 4.4 THE ENDING EPILOGUE — `func_800E7380` (map7_s03_3.c:7082-7221, verbatim)

Fires on event **[11]** (requiredFlag 582 = **the Incubator boss is dead** — set at
`src/maps/common/characters/monster_incubator.c:514`), still on **LAST5.DMS (D_800F4806=1), t=69→301**:

```c
void func_800E7380(void) // 0x800E7380
{
    s_800ED7E0_ptr* ptr;
    s32             flags;

    if (g_SysWork.sysStateSteps[0] >= 6 && g_SysWork.sysStateSteps[0] < 10)
    {
        Vibration_Rumble();                                             // controller rumble (the god's death throes)
    }

    switch (g_SysWork.sysStateSteps[0])
    {
        case 0:
            D_800F4806 = 1;
            func_800E94AC();                                            // charaUpdateFuncs[Chara_Incubator] = Incubator_Update (back to cutscene ctrl)

            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 51, false);
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(4), 3, false);   // the Incubator's death anim (state 3)

            g_Cutscene_MapMsgAudioIdx = 0;
            g_Cutscene_Timer = Q12(69.0f);                               // <<< resume LAST5.DMS at t=69 (the death fall)

            SD_Call(Sfx_XaAudio602);                                     // XA 4698: the god's death cry
            g_SysWork.lightIntensity = Q12(0.8f);
            func_800E1788(7);                                            // <<< LIGHTNING STATE 7 (bone-anchored strikes, §4.6)
            SysWork_StateStepIncrement(0);

        case 1:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(6.8f), Q12(69.0f), Q12(143.0f), true, false);  // t: 69 -> 143 (10.9 s @ 6.8/s) = the god dies
            Event_CharaAnimCmdExecute(CharaAnimCmd_AwaitAnimEnd, &NPC_CHARA(4), 0, false);                   // hold until the anim ends
            break;

        case 2:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(6.8f), Q12(69.0f), Q12(143.0f), true, true);

            if (g_SysWork.sysStateSteps[0] != 2) { SD_Call(19); }
            break;

        case 3:
            g_Cutscene_Timer = Q12(144.0f);                              // the white void beat
            Event_DisplayMapMsgWithAudio(82, &g_Cutscene_MapMsgAudioIdx, &D_800ED898);   // "_" (the silence)
            break;                                                      // XA 4808

        case 4:
            Event_DisplayMapMsgWithAudio(84, &g_Cutscene_MapMsgAudioIdx, &D_800ED898);   // "Thank_you_daddy. / Goodbye." (the baby)
            break;                                                      // XA 4803

        case 5:
            func_800E9260(Chara_EndingCybil, 5);                         // EndingCybil model load (Good+ only shows her)
            func_800D7E50(&PLAYER_CHARA().position);
            func_800D947C();

            D_800F4824 = 0;
            D_800F4820 = 1;                                             // <<< the static-overlay family ON (§4.7)

            func_800E1788(8);                                           // <<< LIGHTNING STATE 8 (delayed strike, §4.6)
            SysWork_StateStepIncrement(0);

        case 6:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(12.0f), Q12(145.0f), Q12(201.0f), true, true);  // t: 145 -> 201 (4.7 s)

            NPC_CHARA(4).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);       // the fade-out coefficient ramp (0->1 over 4 s)
            if (NPC_CHARA(4).timer_C6 > Q12(1.0f)) { NPC_CHARA(4).timer_C6 = Q12(1.0f); }
            break;

        case 7:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 162, false);   // Harry kneels/reaches
            g_SysWork.lightIntensity = Q12(0.7f);
            func_800E9490(&NPC_CHARA(4));                               // the Incubator despawns (the god is gone)
            g_Cutscene_UpdateMar = false;
            SysWork_StateStepIncrement(0);

        case 8:
            Event_DisplayMapMsgWithAudio(86, &g_Cutscene_MapMsgAudioIdx, &D_800ED898);   // "Cheryl...?"     XA 4790
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(6.5f), Q12(202.0f), Q12(301.0f), true, false);
            break;

        case 9:
            Event_DisplayMapMsgWithAudio(87, &g_Cutscene_MapMsgAudioIdx, &D_800ED898);   // "Can't_be? / You can't leave like this..."  XA 4810
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(6.5f), Q12(202.0f), Q12(301.0f), true, false);
            break;

        case 10:
            Event_DisplayMapMsgWithAudio(90, &g_Cutscene_MapMsgAudioIdx, &D_800ED898);  // "...Cheryl!!"    XA 4779
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(6.5f), Q12(202.0f), Q12(301.0f), true, false);
            break;

        case 11:
            if (Savegame_EventFlagGet(EventFlag_449))                    // Cybil saved (Bad+): the school scene
            { Fs_QueueStartRead(FILE_ANIM_ENDC_DMS, FS_BUFFER_20); }

            SysWork_StateStepIncrement(0);

        case 12:
            Event_ScreenFadeCmd(ScreenFadeCmd_Auto, true, 0, Q12(0.0f), false);          // fade-OUT to black
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(6.5f), Q12(202.0f), Q12(301.0f), true, false);
            break;

        default:
            g_SysWork.sysStateSteps[0] = 0;
            D_800F4805++;                                                // -> func_800E3D18's default: SysState_Gameplay + 587
            Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false);       // letterbox OUT (the cutscene is over)
            break;
    }

    if (D_800F4820 != 0)                                                 // the static/interference overlay (§4.7)
    {
        func_800D7EF0();

        if (D_800F4820)
        {
            ptr = D_800ED8B0[g_SysWork.sysStateSteps[0]];                // a 13-row camera-dolly table (0x800ED8B0)
            if (ptr != NULL)
            {
                do
                {
                    if (!(ptr->flags_38 & 2) || g_SysWork.sysStateSteps[0] != D_800ED8AC)
                    { func_800DA774(ptr); }                              // per-row overlay draw (world-static quads)
                    flags = ptr->flags_38;
                    ptr++;
                }
                while (flags & (1 << 0));
            }
            D_800ED8AC = g_SysWork.sysStateSteps[0];
        }
    }
}
```

Messages (map7_s03_3.c:4514-4522, verbatim): `82 "~J0(1.3)\t_"`, `83 "~J0(1.1)\t_ ~E "`,
`84 "~J0(1.6)\tThank_you_daddy. "`, `85 "~J0(1.4)\tGoodbye. ~E "`, `86 "~J0(3.0)\tCheryl...? ~E "`,
`87 "~J0(2.3)\tCan't_be? "`, `88 "~J0(2.2)\tYou_can't_leave_like_this... "`,
`89 "~J0(3.2)\tThis_can't_be_happening! ~N\n\t\t\tCheryl!? ~E "`, `90 "~J0(1.4)\t...Cheryl!! ~E "`.
XA table `D_800ED898` (0x800EFC3C, 10 u16s): `[4808, 4803, 4790, 4810, 4779, 4798, 4789, 4755, 4797, 0]`.

### 4.5 The tick-accurate timeline (no-vial LAST5 chain, wall time at the given rates)

| phase | driver/step | DMS t | rate | wall | events fired |
|---|---|---|---|---|---|
| boot | master case 0 | t=0 | — | — | freeze, env 18/18, lens off, letterbox ForceShow, BOSEF00.TIM, **LAST12.DMS** load, save 576/591 |
| prelude (449) | func_800E3F30 | 0→91 | 10/s | 9.1s | msgs 15/21/22/23 (Cybil+Dahlia lines), fade-in, white-noise overlay D_800EDA04=1 (:5686-5718) |
| pre-birth | func_800E4714 c2-15 | 92→207 | 10/8.5 | 11.5s | fade-in; msgs 24/30/31/35/44/49; Incubator model armed (c7); light 0.8→0.6 |
| scream | c16-18 | 143→207 | 8.5 | 7.5s | **SD_Call(Sfx_XaAudio600)** + two XaPlaying holds |
| **birth 1** | c19-20 | 208→231 | 10 | 2.3s | player 171/Dahlia 18; **func_800E1788(1)** (lightning #1) |
| **birth 2** | c21-24 | 232→292 | 10 | 6.0s | Dahlia off; **Incubator slot spawn NPC4**; lightning #2 @t>230; #3 @t>285; Alessa frozen+despawn |
| **the rise** | c25-28 | 232→341 | 10 | 10.9s | Incubator SetState 1→2; MAR DMS on; ground-static grid; D_800F4828=1 → func_800DD868/frame |
| load | c29-30 | hold 341 | — | 4.0s | **LAST5.DMS read**; Event_WaitTimer(4.0) |
| **conversation** | func_800E70F0 c1-6 | 0→68 | 10 | 6.8s + lines | msgs 74/76/78/80 (XA 4756/4758/4791/4740/4705/4695); **lightning state 4** (continuous); state 5 = the god-lightning barrage; static-on-Harry (DAD54/DB288/DB154) |
| exit | c7/default | hold 68 | — | fade 3/(q+1) | fade-OUT black; Dahlia despawn; master default = **§3.3 restore + Incubator boss hand-off** |
| boss | gameplay | — | — | — | MonsterIncubator_Update fight; death ⇒ **EventFlag_582** (monster_incubator.c:514) |
| **epilogue** | func_800E7380 c0-12 | 69→301 | 6.8/12/6.5 | ~30s | XA602; Incubator death anim; msgs 82/84/86/87/90; **lightning states 7/8**; static overlay + dolly rows; rumble; ENDC.DMS (449); fade-OUT; letterbox out |

### 4.6 THE LIGHTNING SYSTEM (map7_s03's own — the "lightning effects" the owner means)

**The state setter** — `func_800E1788` (map7_s03_3.c:4411-4421, verbatim):

```c
void func_800E1788(s32 arg0) // 0x800E1788
{
    if (arg0 != D_800F4B40.field_0)
    {
        D_800F4B40.field_0  = arg0;      // the FX state (-1 = off, 0..15 the choreography states)
        D_800F4B40.field_4  = 0;
        D_800F4B40.timer  = Q12(0.0f);
        D_800F4B40.field_C  = 0;
        D_800F4B40.timer_10 = Q12(0.0f);
    }
}
```

**The state machine** — `func_800E1854` (4621-4882), called from the map's per-frame FX hook
`func_800E9874` (8233-8252: `func_800E1854();` unconditionally + the D_800F4820/D_800F4830 families
gated). States relevant to the ending (verbatim bodies, 4627-4873):

- **State 1/2/3 (the birth flashes)** — each fires ONE table row on entry:
  `func_800E1FE0(&D_800ED274[1|2|3|4])` — `D_800ED274` is a **0x4C8-byte .rodata table = 18 entries**
  (USA sym `sym.map7_s03.txt:545`), each entry a pair of lightning-bolt segment descriptors (two
  `s_800F4B40_1C`s with positions/speeds) + a motion-params block; state 3 chains rows [3]→0.6s→[4].
- **State 4 (the LAST5 conversation strikes)** — 4810-4828 (verbatim):

```c
        case 4:
            if (D_800F4B40.field_C == 0)
            {
                D_800F4B40.field_C = 1;
                func_800DD7D0(&D_800ED244);            // arm the ground-static grid at the fixed pos D_800ED244
            }

            if (D_800F4B40.timer_10 < Q12(11.0f))
            {
                var_v0 = Q12(0.0f);
            }
            else
            {
                var_v0 = MIN(D_800F4B40.timer_10 - Q12(11.0f), Q12(6.0f)) / 6;   // ramps 0->1 across t=11..17 s
            }

            func_800E2664(Q12(1.8f), Q12_MULT_FLOAT(var_v0, 0.3f) + 245);        // <<< the strike spawner: brightness 245..254.5
            func_800DD868();                                                      // <<< the ground-static overlay per frame
            break;
```

- **State 5 (the god-lightning barrage)** — 4830-4847 (verbatim):

```c
        case 5:
            if (D_800F4B40.timer_10 < Q12(2.0f))
            {
                VECTOR3* srcPos = &NPC_CHARA(4).position;       // THE GOD (Incubator)
                sp10            = *srcPos;
                sp10.vy        -= Q12(1.1f);                     // aim at its belly

                D_800F4B40.field_C++;
                if (D_800F4B40.field_C % 2)
                {
                    func_800E27D0(Q12(4.0f), Q12(0.4f), 1, &sp10);   // every OTHER frame: the Dahlia-anchored bolt
                }

                func_800E27D0(Q12(3.5f), Q12(1.0f), 0, &sp10);       // EVERY frame: two god-anchored bolts
                func_800E27D0(Q12(3.5f), Q12(0.5f), 0, &sp10);
                func_800DD868();
            }
            break;                                                  // lasts 2 s, ~3 bolts/frame = the strobe
```

- **State 7/8 (the death strikes)** — 4687-4709: state 7 tracks the NPC bone buffer
  (`D_800F4B30 = g_SysWork.npcBoneCoordBuffer[1].workm.t[]` — the god's bone position) then row [7];
  state 8 waits 0.5 s then row [8]. State 10 (4849-4872): the `func_800DD8CC(&D_800ED244)` variant +
  bolts from `D_800ED250.vy - 3.81`.
- The two structural beams update per frame: `func_800E20A4` (4906-4933 — the damped approach/pos lerp
  toward the table's targets) and the draw `func_800E24A0` (4970-5006): projects two world endpoints
  (`Vw_TransformAndProjectPoint`), then `func_800E2968(D_800F4B40.field_118, 16, 6, &screenPos0,
  &screenPos1, 0, width, 0, 1, D_800F4B40.field_18, arg0->field_12, arg0->field_14)` — the bolt is a
  **16×6 vertex grid of POLY_G4 quads** (`func_800E2C28`, 5141-5158, at OT depth `temp_s1 >> 1`),
  interpolated between the two screen points with a per-column sinusoidal offset (angle0→angle1,
  5007-5139) and per-row brightness from `D_800F4B40.field_18 = {250, 200, 150}` (func_800E16FC,
  4395-4397) — i.e. the bolt brightens along its length.
- **The RNG** — `func_800E28F4` (5061-5070, verbatim): the custom LCG
  `D_800ED73C = ((s32)(D_800ED740 * 0x7169AC35) >> 3) ^ 0xA547B39E; D_800ED740 = ((u32)(D_800ED73C * 0x892D719C) >> 3) ^ 0xC65A4B97;`
  returning `D_800ED73C & SHRT_MAX` — the strike gate `if (arg1 > Q12_ANGLE_NORM_U(rng))`.

**The strike spawners** — `func_800E2664` (5008-5031) and `func_800E27D0` (5033-5058, verbatim):

```c
void func_800E2664(s32 arg0, s16 arg1) // 0x800E2664
{
    ...
    if (arg1 > Q12_ANGLE_NORM_U(func_800E28F4()))       // RNG gate: brightness vs the random angle
    {
        VECTOR3* srcPos;
        srcPos = &NPC_CHARA(4).position;                // THE GOD

        angle   = Q12_ANGLE_NORM_U(func_800E28F4());
        pos0.vx = srcPos->vx + Q12_MULT(Math_Sin(angle), arg0);     // sky point at radius arg0 (1.8)
        pos0.vz = srcPos->vz + Q12_MULT(Math_Cos(angle), arg0);
        pos0.vy = ((func_800E28F4() % (arg0 * 2)) - arg0) - Q12(1.0f);

        pos1     = NPC_CHARA(4).position;
        pos1.vy -= Q12(1.1f);                            // the god's belly
        pos1.vx += Q12_MULT_FLOAT(Math_Sin(angle), 0.4f);
        pos1.vz += Q12_MULT_FLOAT(Math_Cos(angle), 0.4f);

        func_800DD738(&pos0, &pos1, Q12_ANGLE(54.0f), Q12(1.0f));   // the bolt spawn (54-deg tilt, 1 s life)
    }
}

void func_800E27D0(s32 arg0, s16 arg1, s32 arg2, VECTOR3* pos) // 0x800E27D0
{
    ...
    if (arg2 != 0 || arg1 > Q12_ANGLE_NORM_U(func_800E28F4()))
    {
        angle = Q12_ANGLE_NORM_U(func_800E28F4());
        if (arg2 != 0)                                    // form 1: the Dahlia-anchored strike
        {
            srcPos  = &NPC_CHARA(1).position;
            pos0.vx = srcPos->vx - Q12(0.5f);
            pos0.vy = srcPos->vy - Q12(1.2f);
            pos0.vz = srcPos->vz;
        }
        else                                              // form 0: the god-anchored strike
        {
            pos0.vx = (&NPC_CHARA(4).position)->vx + Q12_MULT(Math_Sin(angle), arg0);
            pos0.vz = (&NPC_CHARA(4).position)->vz + Q12_MULT(Math_Cos(angle), arg0);
            pos0.vy = (func_800E28F4() % (arg0 >> 1)) - (arg0 >> 2);
        }

        func_800DD738(pos, &pos0, Q12_ANGLE(180.0f), Q12(0.5f));    // 180-deg tilt, 0.5 s life
    }
}
```

**The bolt instance** — `func_800DD738` (4215-4239, verbatim):

```c
void func_800DD738(const VECTOR3* pos0, const VECTOR3* pos1, q19_12 rotZ, q19_12 timer) // 0x800DD738
{
    s_800F3DAC* ptr;

    ptr = func_800DD090();              // free-slot alloc from the bolt pool
    if (ptr != NULL)
    {
        ptr->field_4E4 = 7;
        ptr->rotationZ_4D8  = rotZ;
        ptr->timer_C   = timer;
        ptr->timer   = timer;
        ptr->field_14  = Q12_ANGLE(45.0f);

        func_800DCDDC(ptr, pos0, pos1);  // build the bolt geometry between the two world points

        if (rotZ > Q12_ANGLE(108.0f))    { func_800DBAE8(pos0, 0); }   // the impact flash at the sky point (variant 0)
        else                              { func_800DBAE8(pos0, 4); }   // variant 4
    }
}
```

**The DMS strobe**: LAST5.DMS's LIGH/L_INT tracks (81 keyframes over 302 frames) drive
`g_SysWork.lightPosition`/rotation every tick via `Map_CutsceneObjectsUpdate` (:5241-5252) — the world
light itself flickers with the strikes. On top of that, `g_SysWork.lightIntensity` is stepped by the
drivers: 0.7→0.6 in func_800E3F30 (:5814), 0.8 in func_800E4714 (:5867), 0.8/0.7/0.6 across
func_800E514C, 0.8 in func_800E70F0 (:7025) — the per-scene exposure law.

### 4.7 THE STATIC / NOISE FX (map7_s03-local families)

**The ground-static grid** — `func_800DD7D0`/`func_800DD868` (4241-4276, verbatim above at 4241-4276):
`func_800DD7D0(pos)` snaps a 64-unit grid cell around a character, stores the player position and arms
`func_800DCFF8()`; `func_800DD868()` (per frame, whenever `D_800F4828 != 0` or the lightning states run)
gets the world-screen matrix at that cell (`Vw_WorldScreenMatrixAtPositionGet`) and calls
`func_800DC544(ot)` — the static-cell overlay draw. `func_800DD8CC` (4278-4297) is the same law with the
`func_800DD044` arm (the second variant).

**The static-on-Harry particles** (the birth shockwave) — map7_s03_3.c:2695-2897, verbatim cores:

```c
void func_800DAD54(void) // 0x800DAD54
{
    ...
    curPtr = (s_func_800DAD54*)FS_BUFFER_28;      // a 400-slot pool
    for (i = 0; i < 400; i++, curPtr++) { curPtr->field_28 = 0; }   // ALL slots freed

    vec->vx = Q12(64.0f); vec->vy = Q12(0.0f); vec->vz = Q12(-64.0f);
}

void func_800DB288(void) // 0x800DB288
{
    for (i = 1; i < 18; i++)                       // Harry's 17 non-root bones
    {
        ptr = func_800DAD90();                     // alloc a slot
        if (ptr != NULL)
        {
            rand = Rng_Rand16() / Q12(1.0f);
            ptr->field_0 = &D_800EC680[rand];      // a random texture descriptor (the static sprites)

            rand = Rng_Rand16() / 16;
            ptr->field_8  = rand + Q12(0.5f);      // the size/scale
            ptr->field_1C = 0x60;                   // grey 0x60 = 96
            ptr->field_24 = i;                      // bone index
        }
    }
}

void func_800DB154(GsCOORDINATE2* boneCoords) // 0x800DB154
{
    ...
    curPtr = (s_func_800DAD54*)FS_BUFFER_28;
    ...
    for (i = 0; i < 400; i++, curPtr++)
    {
        if (curPtr->field_28 != 0)
        {
            boneOffset         = &boneOffsets[curPtr->field_24];   // the CURRENT bone world offset
            curPtr->field_C.vx = boneOffset->vx; ...
            func_800DADE0(curPtr, (s_800F3D48_0_0*)func_800D88E8(curPtr));  // the draw: semi-transparent POLY_FT4
        }                                                            // (setSemiTrans(poly, 1), :2815) at OT depth z/2
    }
}
```

**The D_800F4820 overlay family** (func_800E7380's ending static) — armed at case 5 (`D_800F4820 = 1`),
ticked by the map FX hook `func_800E9874` (8237-8246): `func_800D5E78()` (the 6-slot decay timers,
:101-116) + `func_800D7D08()` + `func_800D917C()` — plus the 13-row dolly overlay table
`D_800ED8B0` walked per state step in the driver tail (:7196-7220). `func_800D5D48` (:60-99) arms a slot
for 2 s when fewer than 2 are active — the world's interference pulse. (The TV-noise LCG family in
`src/maps/map4/map4_s03.c` — ported verbatim as `PoC/src/sh1_tvnoise.c` — is a DIFFERENT, map4_s03-local
system; see §5.3.)

---

## 5. THE FX SYSTEMS' ENGINE LAWS

### 5.1 The weather compile gate — particle.c:64-76 (VERBATIM)

```c
#define MAP_PARTICLE_HAS_SNOW \
    (defined(MAP0_S00) || defined(MAP0_S01) || defined(MAP0_S02) || defined(MAP1_S00) || \
    defined(MAP1_S06) || defined(MAP2_S00) || defined(MAP2_S02) || defined(MAP3_S00) || \
    defined(MAP3_S01) || defined(MAP3_S06) || defined(MAP5_S01) || defined(MAP5_S03) || \
    defined(MAP6_S00) || defined(MAP7_S03))

#define MAP_PARTICLE_HAS_RAIN \
    (defined(MAP0_S00) || defined(MAP1_S02) || defined(MAP1_S03) || defined(MAP4_S02) || \
    defined(MAP4_S03) || defined(MAP4_S04) || defined(MAP4_S05) || defined(MAP5_S00) || \
    defined(MAP6_S00) || defined(MAP6_S03))

#define MAP_USE_PARTICLES (MAP_PARTICLE_HAS_SNOW || MAP_PARTICLE_HAS_RAIN)
#define MAP_PARTICLE_HAS_800D0690 (MAP_PARTICLE_HAS_RAIN && !defined(MAP0_S00) && !defined(MAP1_S02) && !defined(MAP4_S03))
```

- **14 overlays compile snow, 10 compile rain** (MAP0_S00/MAP6_S00 in both). `#if !MAP_USE_PARTICLES`
  compiles the "barebones" `WeatherParticle_SystemUpdate` (particle.c:100-130) — an overlay in NEITHER
  list spawns NO particle whatever its map header `field_17` says.
- **Nowhere (map7) truth**: the only map7 overlay in EITHER list is **MAP7_S03 — and it is SNOW, not
  rain**. The "15 Nowhere rooms boot rain" was a **port-side boot bug** (PoC
  `tools/tests/weather_gate_audit.py:26-33`: camtrack.html's boot sites applied raw `field_17=6` — the
  heavy-rain recipe — to all 15 shipped Nowhere rooms (MAP7_S00/S01/S02... "all 'none'"), booting heavy
  rain indoors; fixed by `sh1xBootRecipeGated()`; the port's env row for the LAST5 room is
  `tools/room_env_table.json` ER03FD: `"particleCompile": "snow", "weather": "snow+"`, presets {9,9}).
- `Particle_EnvironmentSet(s8 arg0, u32 arg1)` (particle.c:3733-3827): the runtime weather switch
  (0=off, 1/2=snow classes, 5/6=rain classes with `sharedData_800E32D0_0_s00 = 135000`), called by
  drivers — e.g. **ENDAA's driver fires `Particle_EnvironmentSet(2, 127)` at step 31 and
  `WeatherParticle_SystemUpdate(0, mapIdx, step != 31)` for every step >= 31** (map7_s03_3.c:7258-7266,
  func_800E787C) — the Good+ ending arms the weather mid-cutscene.

### 5.2 The env flash lightning (the GENERIC one — this is what the PoC ports)

`func_8003EDA8` (src/bodyprog/gfx/env_effects.c:123 header region; the PoC AUDIT.md cites
"Gfx_EffectsUpdate lines 434-447 + func_8003EDA8"): a ONE-SHOT `flashEffect` — on dark envs it swaps the
fog/world preset to preset 8 for one tick; on flashlight envs it adds `Q12(0.3)` spot. The PoC ports this
as `sh_env_tick`'s flash block + `K_L`/`--lightning` (`PoC/src/sh1_main.c:1407-1414`, AUDIT.md:22).
**This is NOT the finale's lightning** — the finale's bolts are map7_s03-local (§4.6); the generic flash
never fires from func_800E3390/4714/70F0/7380 (no flashEffect writes there).

### 5.3 The TV-noise family (W117/W119's "sh1_tvnoise.c's TV family")

The engine original is **map4_s03's own LCG + channel state machine** — the PoC's
`src/sh1_tvnoise.c` head cites it verbatim: "the LCG (func_800D7394:405-413), the master/channel state
machine (func_800D7808:561-578 over D_800E0698.field_0), the per-state sub-walks ... for ONE tracked
screen" (`src/maps/map4/map4_s03.c`). Its LCG is the SAME shape as the finale's
`func_800E28F4` (§4.6): `s1 = ((s32)(s2 * 0x7169AC35) >> 3) ^ 0xA547B39E; s2 = ((u32)(s1 * 0x892D719C) >> 3) ^ 0xC65A4B97`
— the family the port reproduces for TV static. **The finale's static systems are separate code**
(map7_s03_3.c's `func_800D5EC0` 20-pixel faller bank at :118-155, `func_800D625C`'s POLY_G4 noise grid
:235-330, and §4.7's families) and are NOT the tvnoise port.

### 5.4 The fire/glass/acid/smoke envEffects

- Per-map effect textures load at boot: `Map_EffectTexturesLoad(mapIdx)` (env_effects.c:105, called from
  game_boot.c:377) + `Map_EffectTexturesLoad(NO_VALUE)` from the b_konami splash (b_konami.c:43).
- The particle families live in `src/maps/common/particles/{fire,glass,acid,smoke,water,ufo,drool}.c`,
  `#include`d per-overlay from the map files (map7_s03_3.c:31 includes `particle.c` only — **the LAST5
  room has NO fire/glass/acid/smoke envEffect**: ER03FD's env row carries weather only; the ritual room's
  FX are the §4.6/4.7 lightning/static).
- A driver-side envEffect trigger example: `func_800E514C` case 33-49's `func_8005F6B0(g_SysWork.npcs,
  &pos, 8, 1)` (map7_s03_3.c:6470) — the red-glow particle burst on the Incubator during the vial path's
  birth (`Sfx_XaAudio606` + `WorldGfx_CharaModelTransparentSet(Chara_BloodyIncubator, false)`, :6296-6300).

---

## 6. PoC DIVERGENCES + THE LAST5 MISSING-PORTION LIST

### 6.1 What the PoC DOES implement today (verified in source)

- **The message law**: `src/sh1_mapmsg.c` (676 lines) ports `Gfx_MapMsg_Draw` verbatim — the first-call
  init/Finish, the `~J<n>(<sec>)` decimal parse (:252 `m->audioType = arg + 1`), the timer countdown
  (:439-442 the exact clamp-at-0 gate), the unskippable gate, the page chain
  (`sh1_mapmsg_set_chain`, :2646-2652), the ~E/~N codes, the 2/frame rollout. The glyph renderer
  `src/sh1_glyph.c` is the verbatim 12×16 atlas law (center-relative, `0x7FD3` CLUT, width table).
- **The XA per-page firing**: the driver-semantics walk (`src/sh1_dms.c:2638-2669`) fires
  `sem_fire_next` per page-Finish with the read-past window (:742-753), `sh1_audio_dialogue_xa_stop()`
  on page advance — the Event_DisplayMapMsgWithAudio law is faithfully reproduced.
- **The fade + border machines**: `src/sh1_raster.c:1465-1585` ports `Screen_FadeUpdate`'s state
  machine + the letterbox POLY_G4 quads + the DR_MODEs + the 377 projection squeeze
  (:1527-1529) verbatim; the walk executes the census fade rows (`sh1_dms.c:2813-2831`, the timestep
  gate + the W128-C timer-guarded ENDC fade).
- **The driver-semantics walk** (`sh1_dms.c:714-2960`): msgs/timerSteps/charaStates/awaits/audioGates/
  waits/fades/jumps/timerSets/slot attribution per fnGroup; **LAST5's two fnGroups chain**
  (`sh1_dms.c:2577-2594`: fnGroup 0 = func_800E70F0 END → hand-off to fnGroup 1 = func_800E7380 step 0 —
  which is CORRECT: LAST5.DMS's 302 frames span both phases).
- **The DMS light flicker**: `src/sh1_playback_selfview.c:207-218` arms the LIGH/L_IN drive for the
  whole LAST5 timeline (`{ "LAST5", { { 0, SH1_CUTLIGH_HI_INF } }, 1 }`) — the 81-keyframe strobe track
  DOES flicker the world light in the PoC.
- **The LAST5 voice lines**: the census audio cmds (4756/4758/4791/4740/4705/4695 +
  4808/4803/4790/4810/4779/4798/4789/4755/4797) bind through the speaker-staging corpus scan
  (WORKLOG.md:12551: "func_800E9260(Chara_Incubator,1) at the 4696 site ... LAST12/LAST3/LAST5/ENDAA/
  CAFE's speaker GLBs never auto-bound under the roster-only law").
- **Sfx_XaAudio600/602 firing**: LAST12's census carries `sfxId 4696` at step 16 + the two
  `AudioStreamingState_XaPlaying` hold gates at steps 17/18 (the scream wait) — ported as audioGates
  (`sh1_dms.c:2832-2873`, the never-stall 1.0 s law for data-only fires). LAST5 fnGroup 1 carries
  `sfxId 4698` at step 0.

### 6.2 THE MISSING LIST (the "majority of the end doesn't play" — root causes)

Counted against the 46-element ending storyboard (E1-E46 = every distinct element the no-vial LAST5 chain
fires, from the decomp §4.1-4.7): **19 are MISSING in the port** (M), 4 partial (P), 23 present (Y).

| # | element (decomp cite) | PoC status |
|---|---|---|
| E1 | Master chain `func_800E3390` state machine (map7_s03_3.c:5256-5531) | **M** — in NO census row; nothing chains LAST12→LAST5 |
| E2 | The skip law (Pad skip → states 5-8, :5260-5266) | **M** |
| E3 | Cybil prelude `func_800E3F30` (msgs 15/21/22/23 + the white-noise overlay D_800EDA04, :5666-5837) | **M** — no census row; the msgs never display |
| E4 | LAST12→LAST5 DMS file hand-off (func_800E4714 case 29, :6082-6091) | **M** — each DMS is a standalone playback; no file swap |
| E5 | The 4 s load wait (case 30) | **Y** (census wait row, 4.0 s) |
| E6 | msgs 24/30/31/35/44/49 (the pre-birth dialogue) | **Y** (LAST12 census) |
| E7 | Player/NPC SetStates (153/131/70/51, Dahlia 5/15/16/6/18) | **Y** (13 charaStates rows) |
| E8 | XA600 scream + the XaPlaying holds | **Y** (sfx row + 2 audioGates) |
| E9 | fade-in at case 2 (Auto, black, t=92) | **Y** (LAST12 fades[0]) |
| E10 | **The Incubator MODEL LOAD** `func_800E9260(Chara_Incubator, 1)` (:5913, :5447) | **M** — census `spawns: []`; no model-load row |
| E11 | **The god SLOT SPAWN** `func_800E9444(Chara_Incubator, &NPC_CHARA(4))` (:6007) | **M** — census `spawns: []`; the slot seeding (dmsReads) names MAR but never spawns the model |
| E12 | The MAR_LAST.ANM remap (`func_800E94C0`, :8102-8120) | **M** |
| E13 | Incubator birth anims SetState 1/2 (cases 25/27) | **Y** (2 charaStates rows — but with no spawned model they target an empty slot: **P** overall) |
| E14 | Lightning state 1 `func_800E1788(1)` (case 19, :5995) | **M** — no FX representation |
| E15 | Lightning state 2/3 at t>230/t>285 (case 22, :6017-6039) | **M** |
| E16 | The ground-static grid + per-frame overlay (`func_800DD7D0/868`, `D_800F4828`, :6060, :6105-6108) | **M** |
| E17 | LAST5 conversation msgs 74/76/78/80 + XA 4756..4695 | **Y** (LAST5 census fnGroup 0) |
| E18 | LAST5 timers 0→1→2→33→41→42→68 | **Y** (3 timerSteps + 2 timerSets) |
| E19 | fade-OUT at case 7 (Auto, black) | **Y** (LAST5 fades[0]) |
| E20 | **Lightning state 4** — the continuous conversation strikes + the ramp (func_800E1854 case 4, :4810-4828) | **M** |
| E21 | **Lightning state 5** — the 3-bolts/frame god barrage (case 5, :4830-4847) | **M** |
| E22 | The bolt renderer (16×6 POLY_G4 mesh, `func_800E2968/E2C28`, :5072-5158) | **M** |
| E23 | The strike spawners + RNG gate (`func_800E2664/E27D0/E28F4/DD738/DBAE8`) | **M** |
| E24 | The lightning choreography table D_800ED274 (18 entries, 0x4C8) | **M** — never dumped/decoded |
| E25 | **The static-on-Harry particles** (`func_800DAD54/DB288/DB154`, :2695-2872) | **M** |
| E26 | The LIGH/L_IN DMS strobe (81 kf) driving the world light | **Y** (selfview window table) — but with no bolts: **P** (flicker only) |
| E27 | The master default restore (§3.3: unfreeze, SysState_Gameplay, camera, weapon, 577, fade-in, border-out) | **M** — the walk's `sem_end` (:2529-2547) stops the XA + frees slots only |
| E28 | The Incubator boss hand-off (MonsterIncubator_Update, func_800DFB50/74, :5504-5505) | **M** |
| E29 | Bgm_Track40/Track29/Track35/Track5 laws (crossfades:[] in every finale census row) | **M** — the walk has `semCross` support but the finale rows carry none |
| E30 | Epilogue entry on boss death (EventFlag_582, monster_incubator.c:514) | **P** — the fnGroup hand-off plays it immediately (no boss fight; acceptable for a viewer) |
| E31 | Epilogue timers 69→143→144→145→201→202→301 | **Y** (4 timerSteps + 2 timerSets) |
| E32 | Epilogue msgs 82/84/86/87/90 + XA 4808.. | **Y** (5 census rows) |
| E33 | XA602 (4698) at case 0 | **Y** |
| E34 | Incubator death anim + AwaitAnimEnd (cases 0/1) | **Y** (awaitAnim row) |
| E35 | Vibration_Rumble (steps 6-9, :7087-7090) | **M** (no controller) |
| E36 | Lightning states 7/8 (the death strikes, :7107/:7141) | **M** |
| E37 | The D_800F4820 static family + the D_800ED8B0 13-row dolly overlay (:7196-7220, :8237-8246) | **M** |
| E38 | EndingCybil model load (case 5, :7134) | **M** (spawns:[]) |
| E39 | The `NPC_CHARA(4).timer_C6` fade ramp (case 6, :7147-7151) | **M** |
| E40 | ENDC.DMS load (case 11, :7179) | **M** — no dmsRead row; the Cybil epilogue never loads its DMS |
| E41 | fade-OUT + letterbox-out at case 12/default | **Y** (2 fade rows) |
| E42 | `WorldEnv_PresetsSet(18, 18)` + BOSEF00.TIM + lens-flare off (master case 0) | **P** — the env row exists (presets 9,9 at boot; 18/18 not armed for the cutscene) |
| E43 | The savegame/flag side effects (576/577/591/592/593/575) | **M** (headless viewer — by design) |
| E44 | `Event_CutsceneTimerAdvance` law (verbatim bools) | **Y** (`sh1_dms.c` W118-P0, the exact clamp/autoAdvance form) |
| E45 | The message window/font law (12×16, layer 6, ~J timers) | **Y** |
| E46 | The ScreenFade + CutsceneBorder machines | **Y** |

**Score: 23 Y / 4 P / 19 M.** The 19 missing elements are exactly the owner's phrase: the "god is born"
portion (E10/E11/E13/E14/E15 + the prelude E3) and the "lightning effects" (E20-E25, E36) and the
chain/restore glue (E1/E2/E4/E16/E27/E28/E29/E37-E40/E43).

### 6.3 The three root causes, stated plainly

1. **THE CHAIN IS NOT MAPPED.** The port's census splits the finale into three standalone drivers
   (`driver_semantics.json`: LAST12 = func_800E4714, LAST5 = func_800E70F0+func_800E7380, LAST3/LAST4 =
   func_800E514C/func_800E62CC) and the port plays each DMS file standalone. The master
   `func_800E3390` — which loads LAST12, then loads LAST5 (case 29), then restores — is in NO census
   row and NO port walk. Playing "LAST5" starts at t=0 of the 302-frame file: you get the 6.8 s
   conversation + the epilogue, and NEVER the god-birth (t=92→341, which lives in the LAST12 row) —
   "the majority of the end of the cutscene doesn't play" is literally this split.
2. **THE SPAWNS ARE EMPTY.** `driver_semantics.json` carries `spawns: []` for LAST12/LAST3/LAST4/LAST5 —
   the extractor never attributed `func_800E9260` (a map-local model-load helper, not the `Chara_Spawn`
   pattern it recognizes). So even inside LAST12's walk, the Incubator model is never loaded/spawned; the
   census `charaStates` for NPC4 fire into an empty slot. The god renders only if the room's roster
   happens to bind a MAR actor for the DMS track.
3. **THE FINALE'S FX FAMILY IS A THIRD LIGHTNING SYSTEM THE PORT DOESN'T HAVE.** The port has the
   generic env flash (func_8003EDA8, AUDIT.md:22) and the map4 TV-noise family (sh1_tvnoise.c) — but
   map7_s03's own bolt renderer/spawner/choreography/state machine (func_800E1854 + D_800ED274 +
   func_800E2968/E2C28/E2664/E27D0/E28F4/DD738/DBAE8) and the static families
   (DAD54/DB288/DB154, DD7D0/DD868, D_800F4820/D_800ED8B0) have zero representation
   (grep: no E1788/E1854/E2968/DD738/DAD54 hits in `PoC/src/*`). The only lightning the PoC shows during
   LAST5 is the DMS LIGH/L_IN light flicker (E26).

Secondary divergences (message/fade/restore fidelity, beyond the missing list):
- The fnGroup hand-off `semAudioIdx = 0` reset (sh1_dms.c:2590) matches each fn's own audioIdx var ✓,
  but the fnGroup 0→1 hand-off skips the entire boss phase and the master's restore — the cutscene
  "ends" via `sem_end`'s slot frees, not the engine's §3.3 restore block (no weapon/camera/light-intensity
  restore, no EventFlag law).
- The census's LAST12 row mis-attributes the fade-in (case 2, t=92) as the ONLY fade — the master's
  fade-out/Track40/fade-in sequence (cases 5-8) and `func_800E4714`'s own per-state light-intensity steps
  (0.8→0.7→0.6) have no rows at all.
- The walk's never-stall fallback (`sh1_dms.c:2891-2901`, the rowless 1.0 s hold) covers the finale's
  un-extracted conditional sub-states (func_800E4714 case 22's t>230/260/285 thresholds are INSIDE one
  step — invisible to the census, so the walk holds 1 s instead of the choreography).

---

## 7. OPEN QUESTIONS

1. **D_800ED274's 18 entries** (0x4C8 at 0x800ED274, sym.map7_s03.txt:545) — the lightning choreography
   table's contents are not in the decomp repo (rodata not dumped). To implement the bolts exactly, the
   table needs a VIN/MAP7_S03.BIN dump + decode (the same VIN-decode route the PoC used for the TV paint
   tables, AUDIT.md's W87-F story).
2. **D_800ED8B0** (the 13-row epilogue dolly overlay table) and **D_800ED244/D_800ED250** (the
   lightning anchor positions) — same status: symbol addresses only.
3. `func_800DD9B0`/`func_800DD9D4` (the Incubus boss init) and `func_800DFB50`/`func_800DFB74` (the
   Incubator boss init) are in `unk_m3s03.c`-adjacent territory (the includes at :4299-4300 pull in
   incubus.c/monster_incubator.c) — the boss hand-off's exact body (health, position snap, the
   `func_800E14DC` camera warp) deserves its own pass before porting the restore block.
4. **case 4's absence in func_800E3390** (state 4 falls to `default:`) — confirmed against the switch;
   whether a non-skip no-vial run really never touches Track40 (only the vial path's
   `Bgm_NewSongPlay(Track40)` at :6262 and the skip path's crossfade at :5365 arm it) should be verified
   on hardware before the port implements the BGM law, because it looks like a quirk, not intent.
5. The audio-cmd arrays' actual XA indices (4756/4758/4791/... = Sfx_XaAudio660/662/695/...) map into
   the 18-unique-sfxId corpus (PoC WORKLOG.md:12551); the mapping from `Sfx_XaAudioNNN` names to the
   values is `(NNN + 4096)`-shaped but 4695/4705 sit off-pattern — confirm against sd_dat.c's enum
   before the port binds the finale lines (the corpus scan already stages them, so this is a labeling
   question, not a functional one).
