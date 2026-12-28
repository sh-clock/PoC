# A1 — THE CUTSCENE DRIVER STATE-MACHINE MAP (W134 / Map1_Agent_w134a_DriverStates)

Ground truth: `/home/z/my-project/silent-hill-decomp` (cites are `src/...:line`).
Port under review: `/home/z/my-project/PoC` (`src/sh1_dms.c`, `tools/gen_driver_semantics.py`, `tools/driver_semantics.json`, WORKLOG W122/W124/W127).

Every claim below carries a verbatim file:line cite. Verbatim code blocks are copied 1:1 from the decomp.

---

## 1. THE EVENT PRIMITIVES (verbatim laws)

### 1.1 The step-counter core — `SysWork_StateStep*` (include/bodyprog/game.h)

```c
// include/bodyprog/game.h:429-442
static inline s32 SysWork_StateSetNext(e_SysState sysState)
{
    s32 state;

    state                         =
    g_SysWork.sysState            = sysState;
    g_SysWork.sysStateCounter     = 0;
    g_SysWork.sysStateSteps[0]    = 0;
    g_SysWork.sysStateStepData[0] = 0;
    g_SysWork.sysStateSteps[1]    = 0;
    g_SysWork.sysStateStepData[1] = 0;
    g_SysWork.sysStateSteps[2]    = 0;
    return state;
}

// include/bodyprog/game.h:448-468
static inline void SysWork_StateStepIncrement(s32 stepIdx)
{
    if (stepIdx == 0)
    {
        g_SysWork.sysStateStepData[0] = 0;
        g_SysWork.sysStateSteps[1]    = 0;
        g_SysWork.sysStateStepData[1] = 0;
        g_SysWork.sysStateSteps[2]    = 0;
        g_SysWork.sysStateSteps[0]++;
    }
    else if (stepIdx == 1)
    {
        g_SysWork.sysStateStepData[1] = 0;
        g_SysWork.sysStateSteps[2]    = 0;
        g_SysWork.sysStateSteps[1]++;
    }
    else
    {
        g_SysWork.sysStateSteps[2]++;
    }
}

// include/bodyprog/game.h:506-513  — the stepReset -> NO_VALUE -> default-clause END
static inline void SysWork_StateStepReset()
{
    g_SysWork.sysStateSteps[0]    = NO_VALUE;
    g_SysWork.sysStateStepData[0] = 0;
    g_SysWork.sysStateSteps[1]    = 0;
    g_SysWork.sysStateStepData[1] = 0;
    g_SysWork.sysStateSteps[2]    = 0;
}
```

**THE INCREMENT LAW**: incrementing step[0] cascades a full reset of stepData[0], steps[1], stepData[1], steps[2] (game.h:450-456). `SysWork_StateStepSet(0,N)` also zeroes everything below (game.h:480-487). `SysWork_StateStepReset()` parks steps[0] at `NO_VALUE` so the next tick's `switch` falls into `default:` — the END clause (used verbatim at map7_s01_2.c:357 `SysWork_StateStepReset()`, map0_s00_2.c:101, map6_s04_2.c:2024, map0_s01_events.c:819).

### 1.2 The event helper preamble (src/bodyprog/events/events_util.c:18-48 — verbatim doc-comment)

```c
/** @brief EVENT AND INTERACTION HELPERS
 *
 * The following are helper functions for map events.
 * Most are designed to be called once per tick and track their own progress across ticks.
 *
 * Map events use a state machine driven by `sysStateSteps[0]` (or `sysStateSteps[1]` for sub-steps).
 * Each tick, the game re-enters the map event function and runs the case matching the current step.
 * The helper called within that case does its work and only advances `sysStateSteps` when
 * complete, allowing the next tick to move on to the next case.
 * ...
 * This pattern allows sequential, blocking-style code to be written without actually blocking the game's main loop.
 * The helpers above "wait" by simply returning without advancing the step, and "complete" by incrementing the step counter.
 */
```

### 1.3 `Event_WaitTimer` (src/bodyprog/events/events_util.c:88-95)

```c
void Event_WaitTimer(q19_12 delay, bool incSubStep) // 0x80085E6C
{
    g_SysWork.sysStateStepData[1] += g_DeltaTimeRaw;
    if (delay < g_SysWork.sysStateStepData[1])
    {
        Event_SysStateStepIncrement(incSubStep);
    }
}
```

**LAW**: accumulates **`g_DeltaTimeRaw`** (NOT `g_DeltaTime` — events_util.c:90) into `sysStateStepData[1]`; passes when `delay < accum` (strict). The accumulator lives in `sysStateStepData[1]`, so it is wiped by every step[0]/step[1] increment (game.h:450-462).

### 1.4 `Event_ScreenFadeCmd` (src/bodyprog/events/events_util.c:215-298) — the fade law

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
                if (fadeType == ScreenFadeType_Black)  { Screen_FadeStart(false, false, false); }
                else if (fadeType == ScreenFadeType_White) { Screen_FadeStart(false, false, true); }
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
                if (fadeType == ScreenFadeType_Black)  { Screen_FadeStart(false, true, false); }
                else if (fadeType == ScreenFadeType_White) { Screen_FadeStart(false, true, true); }
                else { CutsceneBorder_FadeOutStart(); }
            }

            // `cmd` will only be different if `ScreenFadeCmd_Auto` was passed.
            if (cmd != ScreenFadeCmd_Start)
            {
                SysWork_StateStepIncrement(2);
            }
            break;

        case ScreenFadeCmd_Wait:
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

**LAW**: `ScreenFadeCmd_Auto` reads the real command from **`sysStateSteps[2]`** (a third step level — the "Auto" commands, events_util.c:219-227); `Start` bumps steps[2] via `SysWork_StateStepIncrement(2)` (events_util.c:276); the letterbox class (`ScreenFadeType_CutsceneBorders`) sets **`SysFlag_CutsceneActive`** (events_util.c:253). `Wait` advances the MAIN step (incSubStep=false) only when the fade/border reached its terminal state.

### 1.5 `Event_DisplayMapMsg` — the plain message gate (src/bodyprog/events/events_util.c:185-213)

```c
void Event_DisplayMapMsg(bool hasSelection, s32 mapMsgIdx, s32 step0, s32 step1, s32 step2, bool incSubStep) // 0x800860B0
{
    s32 mapMsgState;

    mapMsgState = Gfx_MapMsg_Draw(mapMsgIdx);
    if (mapMsgState <= MapMsgState_Idle)
    {
        return;
    }

    if (!hasSelection)
    {
        Event_SysStateStepIncrement(incSubStep);
        return;
    }

    if (mapMsgState == MapMsgState_SelectEntry0) { Event_SysStateStepSet(incSubStep, step0); }
    if (mapMsgState == MapMsgState_SelectEntry1) { Event_SysStateStepSet(incSubStep, step1); }
    if (mapMsgState == MapMsgState_SelectEntry2) { Event_SysStateStepSet(incSubStep, step2); }
}
```

**LAW**: `MapMsgState_Idle = 0`, `MapMsgState_SelectEntry0 = 1`, `MapMsgState_Finish = NO_VALUE(-1)` (include/bodyprog/text/map_msg.h:58-62). The step holds while the draw returns Idle; it advances on any state `> Idle` (Finish for non-selection messages).

### 1.6 `Event_DisplayMapMsgWithAudio` — THE MESSAGE-GATED BLOCKING LAW (src/bodyprog/events/events_util.c:564-580)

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

**THE DIALOGUE LAW** (verbatim): the step advances ONLY on `MapMsgState_SelectEntry0`; each `MapMsgState_Finish` fires exactly one `SD_Call(audioCmds[*audioIdx])` and increments the **u8 cursor** — which the engine never bounds-checks (the read-past law the PoC's W127/F9 models).

### 1.7 `Gfx_MapMsg_Draw` — when Finish/SelectEntry0 actually fire (src/bodyprog/text/map_msg.c:39-120, 159-187)

```c
s32 Gfx_MapMsg_Draw(s32 mapMsgIdx) // 0x800365B8
{
    ...
    switch (g_SysWork.isMsgStringSet)
    {
        case false:
            g_SysWork.mapMsgTimer            = NO_VALUE;
            ...
            g_MapMsg_AudioType               = MapMsgAudioType_None;
            g_MapMsg_CurrentIdx              = mapMsgIdx;
            ...
            loadAudio = true;
            g_SysWork.isMsgStringSet++;
            return MapMsgState_Finish;      // <- map_msg.c:120 — the FIRST call returns Finish!
        case true:
            ...
            if (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer > Q12(0.0f))
            {
                g_SysWork.mapMsgTimer -= g_DeltaTimeRaw;      // <- map_msg.c:161 the voice-length countdown
                g_SysWork.mapMsgTimer  = CLAMP(g_SysWork.mapMsgTimer, Q12(0.0f), INT_MAX);
            }
            ...
            if (curMenuSelection == curRolloutState)
            {
                if (g_MapMsg_Select.maxIdx == curMenuSelection)
                {
                    if (!((g_MapMsg_AudioType & MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG) || !skip) ||
                        (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer == Q12(0.0f)))
                    {                                       // <- map_msg.c:178-179
                        menuSelection = FINISH_MAP_MSG;
                        if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog)
                        {
                            SD_Call(19);                   // <- map_msg.c:185 stop the line on finish
                        }
                        break;
                    }
                }
            ...
            if (menuSelection != FINISH_MAP_MSG)
            {
                return MapMsgState_Idle;
            }
            ...
            return g_MapMsg_Select.selectedEntryIdx + 1;   // <- map_msg.c:317 SelectEntry0
```

**THE PAGE-DURATION LAW**: a page holds while the voice line plays — `mapMsgTimer` counts down by `g_DeltaTimeRaw` (map_msg.c:161) and the page auto-finishes at `mapMsgTimer == 0` (map_msg.c:179/230). Pages also finish on skip/enter input (map_msg.c:178, 207-227). The first draw call after a message switch returns **Finish** immediately (map_msg.c:120) — i.e. the FIRST audioCmd fires on the message's init tick. `SD_Call(19)` stops the current XA line at each page finish (map_msg.c:185, 279).

### 1.8 `Event_CharaAnimCmdExecute` + `CharaAnimCmd_SetState` (src/bodyprog/events/events_util.c:97-171)

```c
void Event_CharaAnimCmdExecute(e_CharaAnimCmd cmd, s_SubCharacter* chara, s32 animState, bool incSubStep) // 0x80085EB8
{
    s32  playbackState;

    #define isPlayer (chara == &PLAYER_CHARA())

    switch (cmd)
    {
        case CharaAnimCmd_SetState:
            if (isPlayer)  { g_MapOverlayHdr.playerAnimStateSet(animState); }
            else          { g_MapOverlayHdr.charaAnimStateSet(chara, animState); }
            break;

        case CharaAnimCmd_AwaitAnimEnd:
            if (isPlayer)  { playbackState = g_MapOverlayHdr.playerAnimPlaybackStateGet(); }
            else          { playbackState = g_MapOverlayHdr.charaAnimPlaybackStateGet(chara); }
            if (playbackState == AnimPlaybackState_End)
            {
                Event_SysStateStepIncrement(incSubStep);
            }
            break;
        ...  // CharaAnimCmd_AnimLock / AnimUnlock / AnimReset
```

**LAW**: `SetState` NEVER advances the step (init-once fires); `AwaitAnimEnd` advances only at `AnimPlaybackState_End`. The `playerAnimStateSet`/`charaAnimStateSet` overlay hooks write the actor's control state (one-shot `model.stateStep = 0`, chara_util.c:58-66 — the PoC's cite is correct).

### 1.9 `Event_CutsceneTimerAdvance` — THE RATE LAW (include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43, included verbatim into map7_s03_3.c:5185, map5_s02_2.c:48, ...)

```c
void Event_CutsceneTimerAdvance(q19_12* timer, q19_12 rate, q19_12 startTime, q19_12 endTime,
                                bool clampToEnd, bool autoAdvance)
{
    // Clamp timer to min.
    if (*timer < startTime)
    {
        *timer = startTime;
        return;
    }

    // Increment timer.
    *timer += Q12_MULT_PRECISE(g_DeltaTime, rate);

    // End timer and increment state step.
    if (*timer > endTime)
    {
        if (clampToEnd)
        {
            *timer = endTime;
        }

        if (autoAdvance)
        {
            SysWork_StateStepIncrement(0);
        }
    }
}
```

**THE RATE LAW (verbatim)**: clamp-up **without** advancing that tick (the `<startTime` early return); then `timer += Q12_MULT_PRECISE(g_DeltaTime, rate)`; on `> endTime` (strict) optionally clamp and optionally advance step[0]. The timer is a GLOBAL (`g_Cutscene_Timer`, occasionally `g_Cutscene_Timer2/3` — see §4), and the same Q12 math exists in the manual in-driver form:

```c
// src/maps/map0_s00/map0_s00_2.c:142 (OPEN case 4) — the manual MIN form
g_Cutscene_Timer = MIN(g_Cutscene_Timer + Q12_MULT_PRECISE(g_DeltaTime, Q12(10.0f)), Q12(22.0f));
if (g_Cutscene_Timer >= Q12(22.0f))
{
    SysWork_StateStepIncrement(0);
}
```

and the timer RE-ASSIGNMENT (jump) form (`g_Cutscene_Timer = Q12(21.0f)` map7_s01_2.c:296; `= Q12(96.0f)` map6_s04_2.c:2320; `= NO_VALUE` map0_s00_2.c:197/map7_s01_2.c:534/map4_s01_2.c:1068/map6_s04_2.c:3014).

### 1.10 Control freeze / restore + camera — per-driver verbs

- Freeze: `Player_ControlFreeze()` (map0_s00_2.c:108, map7_s01_2.c:232, ... 46+ sites) or `g_MapOverlayHdr.playerControlFreeze()` (events_util.c:832/856/913/1063/1159).
- Restore: `Player_ControlUnfreeze(false)` / `Player_ControlUnfreeze(true)` (the `true` = skip variant, map0_s00_2.c:202, func_800DAE00:1737, func_800E3390:5494).
- Camera manual: `Event_CameraPositionSet` / `Event_CameraLookAtSet` (events_util.c:582-713) → `vcUserCamTarget(&posTarget, &camMoveParams, warp)` (events_util.c:645) / `vcUserWatchTarget(&lookAtTarget, &camLookAtMoveParams, warp)` (events_util.c:712).
- Camera return: `vcReturnPreAutoCamWork(true)` — the engine's camera-return verb at every END (map0_s00_2.c:218, map7_s01_2.c:536/1739, map6_s04_2.c:2096/2277, map7_s03_3.c:5496, ...).
- Waypoints: `Event_PathWaypointSet` / `Event_PathWaypointExecutePlayer/Chara` (events_util.c:457-502).

### 1.11 Fs_QueueStartRead / FS_BUFFER usage — which buffer holds what

DMS files land in dedicated FS buffers, one per driver family (all cites verbatim in §4's table):
- `FILE_ANIM_OPEN_DMS, FS_BUFFER_16` (map0_s00_2.c:109) — then `Dms_HeaderFixOffsets((s_DmsHeader*)FS_BUFFER_16)` (:128) and the per-tick body samples `FS_BUFFER_16` (:229-230).
- NURSE1/NURSE2/DRIVR/KITCHEN1/HIDDEN1/HALLWAY/AQSH1/AQRM/SQSU/CAFE/CAFE2: **FS_BUFFER_11**; HSPTL2/HSPTL3/HSPTL6/HP1F03/SIP/RSU/DWSTWY/GARAGE1/POOL1/LOCKER/CHRC: **FS_BUFFER_15/17/24**; UFO1..UFO5: **FS_BUFFER_13/19**; ending map: **FS_BUFFER_18 + FS_BUFFER_20 with the `D_800ED230[D_800F4806]` live-DMS index** (map7_s03_3.c:5193-5244, map7_s03.h:406/502 — a 2-entry `s_DmsHeader*` array, gaps 0x800EF5D4→0x800EF5DC in configs/JAP0/maps/sym.map7_s03.txt:539-540).
- Cutscene ANM files (actor animation swaps) ride **FS_BUFFER_4** (`FILE_ANIM_HBM7_SLS_ANM` map7_s01_2.c:235; `FILE_ANIM_HBM6_S4B_ANM` map6_s04_2.c:1953/2157; `FILE_ANIM_HBM6_S4C_ANM` map6_s04_2.c:3289).
- `Dms_HeaderFixOffsets` (include/bodyprog/chara/dms.h:16, src/bodyprog/chara/dms.c) converts the file-relative offsets to the buffer address — called once after every DMS load (map0_s00_2.c:128, map7_s01_2.c:239/414/1678, map6_s04_2.c:1959/3034/3296, map7_s03_3.c:5309/5394/7281/7690...).

### 1.12 The world-freeze / dt laws (src/bodyprog/events/game_sys_states.c + sys/game_main.c)

```c
// src/bodyprog/sys/game_main.c:292-294 — dt is per-tick vcount-scaled (NTSC ~1/30)
g_DeltaTime    = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE);
g_DeltaTimeRaw = Q12_MULT(vCountCopy, H_BLANKS_Q12_TO_SEC_SCALE);

// src/bodyprog/events/game_sys_states.c:111-119 — the zero-then-restore law
if (g_SysWork.sysState == SysState_Gameplay)
{
    g_SysWork.isMsgStringSet = false;
    g_SysStateFuncs[SysState_Gameplay]();
}
else
{
    g_DeltaTime = Q12(0.0f);                 // <- world frozen for non-Gameplay sys states
    g_SysStateFuncs[g_SysWork.sysState]();
    ...
}

// src/bodyprog/events/game_sys_states.c:805-814 — the driver dispatch RESTORES dt
void SysState_EventCallback_Update(void) // 0x8003A3C8
{
    if (g_MapEventData->transitionFlags != AreaTransitionFlag_None)
    {
        Savegame_EventFlagSetAlt(g_MapEventData->completeFlag);
    }

    g_DeltaTime = g_DeltaTimeCpy;            // <- restored: the driver runs at FULL dt
    g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]();
}
```

So during a cutscene driver the timer advances at full rate; `g_DeltaTime` is only zeroed for other sub-states and by the enemy-present freeze (`g_DeltaTime = Q12(0.0f)` events_util.c:825/1055/1153) — while `Event_WaitTimer`'s accumulator uses the immune `g_DeltaTimeRaw`.

---

## 2. THE STATE-MACHINE SEMANTICS (advance gates, blocking, END)

### 2.1 How a driver is entered

1. `Event_Update` (src/bodyprog/events/events_main.c:14-213) scans the map's `MAP_EVENTS[]` each tick; flag-gated, trigger-gated (TouchAabb/Facing/Obb/ObbFacing/Tick), activation-gated (Button/Item/Exclusive) — events_main.c:80-207.
2. A hit sets `g_MapEventSysState = mapEvent->sysState` (events_main.c:203-206); `SysState_Gameplay_Update` then does `SysWork_StateSetNext(g_MapEventSysState)` (game_sys_states.c:238-241 / 125-128).
3. Next tick `SysState_EventCallback_Update` (game_sys_states.c:805-814) calls **`g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]()`** — the driver fn.
4. The event table row (verbatim example, NURSE1's trigger):
```c
// src/maps/map7_s01/map_events.c:492-499  // [52]
    {
        .requiredFlag = EventFlag_481,
        .completeFlag = EventFlag_482,
        .triggerType       = EventTriggerType_Tick,
        .sysState          = SysState_EventCallback,
        .eventParam        = 27, // `func_800D725C`
    },
```

`SysState` values (game.h:137-152): `SysState_Gameplay=0, ..., SysState_EventCallback=10, SysState_EventSetFlag=11, ... SysState_Invalid=15`.

### 2.2 The per-tick body — what runs every tick while the driver waits

```c
// src/bodyprog/events/game_sys_states.c:135-188 — the InGame tick order (after the sys-state fn)
    if (!(g_SysWork.bgmStatusFlags & BgmStatusFlag_Pause) &&
        g_MapOverlayHdr.updateWorldObjects != NULL)
    {
        g_MapOverlayHdr.updateWorldObjects();     // the map's own WorldObjectsUpdate
    }

    Screen_CutsceneCameraStateUpdate();
    Bgm_Update(false);
    ...
    if (!(g_SysWork.bgmStatusFlags & BgmStatusFlag_Pause))
    {
        ...
        player = &PLAYER_CHARA();
        Player_Update(player, FS_BUFFER_0, g_SysWork.playerBoneCoords);   // <- the actors' ANM tick
        WorldEnv_Update();
        ...
        Game_NpcRoomInitSpawn(true);
        Game_NpcUpdate();                              // <- NPC ANM tick
        ...
    }
```

The driver's own per-tick body (after the switch) is the DMS transform+camera block, e.g. NURSE1 (map7_s01_2.c:387-394) and OPEN (map0_s00_2.c:226-233):

```c
// src/maps/map0_s00/map0_s00_2.c:226-233
    // Control player and camera.
    if (g_Cutscene_Timer >= Q12(0.0f))
    {
        Dms_CharacterTransformGet(&PLAYER_CHARA().position, &PLAYER_CHARA().rotation, "HERO", g_Cutscene_Timer, (s_DmsHeader*)FS_BUFFER_16);
        vcChangeProjectionValue(Dms_CameraTargetsGet(&g_CameraPositionTarget, &g_CameraLookAtTarget, NULL, g_Cutscene_Timer, (s_DmsHeader*)FS_BUFFER_16));
        vcUserCamTarget(&g_CameraPositionTarget, NULL, true);
        vcUserWatchTarget(&g_CameraLookAtTarget, NULL, true);
    }
```

**LAW**: the per-tick body is gated on `g_Cutscene_Timer >= 0` — a mid-cutscene `= NO_VALUE` (e.g. AMUSE2's DMS swap window, map6_s04_2.c:3014) turns the DMS camera/actor sampling OFF while the driver does loads. The ending map centralizes the same law in `Map_CutsceneObjectsUpdate` (map7_s03_3.c:5187-5254) with per-actor enable flags (`g_Cutscene_UpdateHero/Sibyl/Daria/Arsia/Kau/Mar/Bar/Litl/Bos/Bin/Baby`) and the LIGHT/L_INT look-at (5241-5252) — driven from the outer state, not per-driver.

### 2.3 What makes a step WAIT vs ADVANCE (the complete gate census)

| gate | engine call | advances when | cite |
|---|---|---|---|
| wait-timer | `Event_WaitTimer(d,false)` | `delay < sysStateStepData[1]` (dt = `g_DeltaTimeRaw`) | events_util.c:88-95 |
| message | `Event_DisplayMapMsg(false,...,false)` | draw returns `> MapMsgState_Idle` | events_util.c:185-199 |
| message+audio | `Event_DisplayMapMsgWithAudio` | draw returns `SelectEntry0` (pages block; each Finish fires one XA + `SD_Call(19)`) | events_util.c:564-580 |
| cutscene timer | `Event_CutsceneTimerAdvance(...,auto=true)` | `timer > endTime` | Event_CutsceneTimerAdvance.h:31-42 |
| manual timer | `MIN(timer + dt*rate, cap)` + explicit `if (timer >= cap) Increment` | `timer >= cap` | map0_s00_2.c:142-146 |
| fade | `Event_ScreenFadeCmd(Wait/Auto,...,false)` | fade/border terminal state | events_util.c:280-296 |
| await-anim | `CharaAnimCmd_AwaitAnimEnd` / `Event_CharaAnimPlayToEnd` | `AnimPlaybackState_End` | events_util.c:116-133, 715-732 |
| audio-stream | `if (Sd_AudioStreamingCheck() == None) Increment; else break;` | XA drive idle (or playing, inverted form) | map7_s01_2.c:500-505; map6_s04_2.c:3012-3024; map7_s03_3.c:5974-5990/6319-6333 |
| load | `if (Fs_QueueChunksLoad()) Increment` | the file queue drained | map0_s00_2.c:119-124; map7_s03_3.c:5393/6279-6287 |
| chunk-init | `if (WorldGfx_ChunksInitCheck()) Increment` | world chunks ready | map0_s00_2.c:533-537 |
| bespoke | per-driver conditions (counters, positions, `D_800F481B` thresholds) | driver-local | map7_s01_2.c:934-955; map7_s03_3.c:6017-6039 |

A case with NO passing gate simply re-runs next tick (the steady state — events_util.c:44-47 doc).

### 2.4 The per-tick concurrency + fall-throughs

- **Fall-through**: a case ending in `SysWork_StateStepIncrement(0)` WITHOUT `break` runs the NEXT case's body the SAME tick (e.g. NURSE1 cases 0→1... the OPEN chain map0_s00_2.c:107-135; the engine re-dispatches on the next tick at the incremented step).
- **Concurrency**: a case body may stack several gates in one tick — NURSE1 case 4 runs message + timer + wait simultaneously (map7_s01_2.c:273-277); whichever passes first advances the step (they share `sysStateSteps[0]`).
- **init-once**: SetState/spawn/load cases increment immediately (e.g. map7_s01_2.c:280-281) — the write happens once per step entry because the step moves on.
- **Skip gates**: pre-switch jumps (31 driver functions carry them) — e.g. NURSE1: `if (Pad_ButtonClickedBind(skip) && steps[0] >= 4 && steps[0] <= 20) SysWork_StateStepSet(0, 22)` (map7_s01_2.c:223-227); OPEN: `... steps[0] >= 3 && < 13 → SysWork_StateStepReset()` + a `skip` bool steering the default clause's unfreeze variant (map0_s00_2.c:95-102, 199-215).
- **Jumps**: `SysWork_StateStepSet(0,N)` re-points the machine (NURSE2 case 16 → 19, map7_s01_2.c:511-513 — cases 17/18 never run; CAFE case 12 → 13 conditionally at `g_Cutscene_Timer == Q12(48.0f) && D_800DE251 == 2`, map0_s01_events.c:240).

### 2.5 The END / driver-finish mechanism

Verbatim OPEN default clause (map0_s00_2.c:196-223):

```c
        default:
            g_Cutscene_Timer = NO_VALUE;

            if (skip)
            {
                // Restore player control.
                Player_ControlUnfreeze(true);
                SysWork_StateSetNext(SysState_Gameplay);

                if (Screen_IsFadeFinished())
                {
                    Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, Q12(0.0f), false);
                }
            }
            else
            {
                // Restore player control.
                Player_ControlUnfreeze(false);
                SysWork_StateSetNext(SysState_Gameplay);
            }

            Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false);   // letterbox retract
            vcReturnPreAutoCamWork(true);                                            // camera return
            ...
```

**THE END CLASS LIST** (what a driver's finish does, verbatim across drivers):
1. `g_Cutscene_Timer = NO_VALUE` — DMS body off (map0_s00_2.c:197; map7_s01_2.c:534; map6_s04_2.c:1989/2080/2385).
2. `Player_ControlUnfreeze(false|true)` + `SysWork_StateSetNext(SysState_Gameplay)` (every driver's default).
3. `vcReturnPreAutoCamWork(true)` — camera back to auto (map0_s00_2.c:218; map7_s01_2.c:536; map6_s04_2.c:2096; map7_s03_3.c:5496).
4. `Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, ...)` — cutscene-border retract (map0_s00_2.c:217; map7_s01_2.c:217; map6_s04_2.c:2086).
5. Savegame flags (`Savegame_EventFlagSet(...)` — the completeFlag), chara clears (`Chara_ModelCharaIdClear(&NPC_CHARA(0),0,0)` map7_s01_2.c:381), light/lens/flashlight restore (map7_s01_2.c:539-548), weapon restore (`Player_WeaponAttackRestore()`), `SD_Call(19)` XA stop, `Anim_CharaTypeAnimInfoClear()` (map7_s01_2.c:547).
6. Late `Chara_ProcessLoads()` + `Chara_Spawn(...)` (OPEN: map0_s00_2.c:221-222).

The ending family ends differently — the sub-driver's default bumps the OUTER counter `D_800F4805++` (map7_s03_3.c:5548/5556/6101/6571/6931/7190/7597/7809) and the outer machine dispatches the next sub-driver or the finish (`func_800E3390` default: 5493-5522).

---

## 3. THE LENGTH LAW (what fixes a cutscene's wall-clock duration)

A cutscene's total wall time is the SUM of:

1. **Timer spans**: for each `Event_CutsceneTimerAdvance` row, `(endTime − max(startTime, timerAtEntry)) / rate` seconds — rate is DMS-frames per second (`Q12(10.0f)` ≈ 10 DMS frames/s). A re-assignment (`g_Cutscene_Timer = Q12(N)`) resets the entry point (a cut, e.g. NURSE1 case 8 → 21.0, map7_s01_2.c:296).
2. **Message blocking**: each message page holds until its XA voice line finishes (`mapMsgTimer` countdown, map_msg.c:159-163 + the `mapMsgTimer == 0` auto-finish at :178-187/:229-236) or the player skips/enters (map_msg.c:64-69, 207-227). Message count per driver: NURSE1 5, CAFE 15, SIP 20, HSPTL3 12, AMUSE2 17, KITCHEN1 (census in §4).
3. **Wait timers**: `Event_WaitTimer(Q12(x))` seconds each (raw-dt accumulator).
4. **Fade durations**: `ScreenFadeCmd_Wait` until the fade reaches terminal — the fadeTimestep is the fade's duration (Q12(3.0f) OPEN fade-in map0_s00_2.c:131).
5. **Await-anim holds**: until the actor's ANM hits `AnimPlaybackState_End` — real anim length.
6. **Audio-stream gates**: `Sd_AudioStreamingCheck()` holds — e.g. NURSE2 case 14 waits the Lisa line out (map7_s01_2.c:500-505); LAST12 cases 17-18 wait-for-start (:5974-5990).
7. **Load gates**: `Fs_QueueChunksLoad()` / `Fs_QueueWaitForEmpty()` / `WorldGfx_ChunksInitCheck()` — CD-bound (usually 1 tick when preloaded).
8. **Input gates**: pages with no auto-finish (the ~J-less plain texts) wait for enter/cancel; the skip gate truncates the whole driver to its END sequence.

**Terminators (END classes)**:
- `SysWork_StateStepReset()` → steps[0]=NO_VALUE → default clause (map0_s00_2.c:101 + game.h:506-513; map7_s01_2.c:357; map6_s04_2.c:2024).
- walking past the last case → default (the usual path: the last timer row's `autoAdvance=true` bumps into default).
- direct `SysWork_StateSetNext(SysState_Gameplay)` inside a case (func_800E2724 case 1, map6_s04_2.c:2201-2202).
- the ending family's outer `D_800F4805` machine end (map7_s03_3.c:5493-5522).
- skip-gate jumps into the END sequence (the 21 pre-switch gates).

**Worked example — NURSE1 (map7_s01_2.c:219-395)**: timer spans 0→20@10 (2 s, msg-gated so longer), 22→97@10 clamp=false (never clamped — advanced by case 14's autoAdvance), 22→132@10 (11 s), 133→157@10 (2.4 s) + msg blocking (5 pages' voice durations) + `Event_WaitTimer(Q12(0.8f))` (case 4) + case 20 fade 0.5 s ⇒ ~18-20 s wall with voices.

**The port bug classes answered**: "cutscene too short" = missing message blocking (each page's voice duration), missing audio gates, capped-non-auto timers assumed 1 s, or the `ended` latch firing at the timer cap instead of the default clause (PoC sh1_dms.c:3289 vs OPEN's trailing states 11-13, map0_s00_2.c:184-194).

---

## 4. THE COMPLETE DRIVER CENSUS

### 4.1 Primary corpus — the 44 DMS files / 52 driver-function instantiations

Method: swept all of `src/maps/` for `Fs_QueueStartRead(FILE_ANIM_*_DMS` (52 load sites) + `Dms_` references; every driver below verified by reading the function. The PoC's own corpus (tools/driver_semantics.json `counts: {dms: 44, driverFns: 52, errors: 0}`) matches this count exactly. DMS file ids from include/main/file_enum.USA.inc:16-171.

Timers column: `rate s→e [c][a]` = `Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(rate), Q12(s), Q12(e), clamp, autoAdvance)`; `(m)` = manual `MIN(timer+dt*rate, cap)` form; `=N` = direct re-assignment. END = terminal class (R=stepReset→default, D=default walk-in, G=direct StateSetNext(Gameplay), O=outer D_800F4805 machine).

| room | cutscene (DMS) | driver fn (file:line) | states | files loaded | timers/rates | branches | END |
|---|---|---|---|---|---|---|---|
| map0_s00 (0-0 intro street) | OPEN | `MapEvent_CutsceneOpening` map0_s00_2.c:72 | 0-13+def (enum EventState_Initialize..13) | OPEN.DMS→BUF16; Chara_Cheryl load/spawn | (m) 10→22, 8→26, 4→72 | skip gate 3..13→Reset | D (steps 11-13 trailing: WaitTimer 1.5, msg 19, WaitTimer 1.0) |
| map0_s00 | (scripted, no DMS) | `MapEvent_CutsceneCherylFootsteps0/1/2` :236/:286/:333; `MapEvent_CutsceneCherylSpotted` :409; `MapEvent_CutsceneCherylRedirect0-3` :572/:604/:635/:666; `MapEvent_CutsceneCherylIntoTheAlley` :698; `MapEven_CutsceneAlleyGetsDarker` :880; `func_800DB26C` :803; `func_800DB870` :973; `MapEvent_CutsceneAlleyNightmare` :1006; `func_800D9610` :43 | 0-7 / 0-11 / 0-4 | — (waypoint walks, camera tweens) | — | Cheryl audio (msg 21/22/23 WithAudio, :505/:540/:553) | D |
| map0_s01 (cafe street) | CAFE | `MapEvent_CafeCutscene` map0_s01_events.c:140 | 0-53 | CAFE.DMS→BUF11 (:174) | 7.8 0→5 [c][a]; 7.8 0→26; 4.0 27→48; 3.0 49→139; 10.0 141→152/159; 160→173; 174→184; 185→194; 20.0 207→222; 5.0 223→251 (x3); 10.0 252→280, 281→296, 298→308; =140/195/297/308 (:275/:334/:402/:436) | case 12: `timer==48 && D_800DE251==2 → Set(0,13)` (:240); case 51 stepReset (:819 area) | R (step 51) + trailing |
| map0_s01 | CAFE2 (AirScreamer intro) | `MapEvent_AirScreamerIntroCutscene` :577 | 0-21 | CAFE2.DMS→BUF11 (preloaded by `MapEvent_MapItemTake` :825!) | (m) 15→37/52/75, 18→115/146/147/154; =26/53/76 | AirScreamer spawn "BIRD" | D |
| map0_s01 | CAFE2 (death) | `MapEvent_AirScreamerDeath` :915 | 0-1+ | CAFE2.DMS→BUF11 (:971); =0 (:982) | (m) timer += dt*Model_AnimDurationGet (:1042) | anim-duration-driven | D |
| map0_s01 | (scripted) | `MapEvent_ToBeContinued` :488 | 0-10 | — | — | "TO BE CONTINUED" card | D |
| map1_s01 (school) | LOCKER | `func_800D87C0` map1_s01.c:813 | 0-20 | LOCKER.DMS→BUF16 (:840) | skip gate; lockerDeadBody chara | — | D |
| map2_s01 (school other) | CHRC | `func_800CED88` map2_s01_2.c:197 | 0-30 | CHRC.DMS→BUF15 (:220) | skip; 12 msgWithAudio | children/teacher scene | D |
| map3_s00 (hospital) | HP1F03 | `func_800D0CF8` map3_s00_2.c:124 | 0-37 (sparse) | HP1F03.DMS→BUF15 (:152) | 11 msgWithAudio; skip | — | D |
| map3_s02 (drawbridge) | DWSTWY | `func_800D0608` map3_s02_2.c:181 | 0-4 | DWSTWY.DMS→BUF24 (:317) | skip gate | drawbridge cutscene | D |
| map3_s04 (hospital) | HSPTL3 | `func_800D2668` map3_s04_2.c:251 | 0-24 | HSPTL3.DMS→BUF11 (:277) | 10.0 1→21; 9.0 23→139 (x6) | 12 msgWithAudio; skip | D |
| map3_s06 (hospital) | HSPTL2 | `func_800D0C14` map3_s06_2.c:125 | 0-32 | HSPTL2.DMS→BUF15 (:145) | 6.0 0→39 (x3); 6.5 40→60; 2.0 61→100/126; 10.0 127→177 (x2); 13.5 178→194; 10.0 199→244 (x2) | 9 msgWithAudio; skip | D |
| map4_s01 (antique) | AQSH1 | `func_800D2408` map4_s01_2.c:349 | 0-44 | AQSH1.DMS→BUF11 (:376) | 17 msgWithAudio; skip | — | D |
| map4_s01 | AQRM | `func_800D2F74` map4_s01_2.c:673 (part 1) + `func_800D3420` :787 (part 2) | 0-30 + 0-~43 | AQRM.DMS→BUF11 (:691); part 2 uses **g_Cutscene_Timer3** (=:826 `= Q12(96.0f)`; 5.0 96→115; 10.0 140→200; 2.0 201→216; 8.0 217→259; =139/140/217; =NO_VALUE :1068) | 2 skip gates | D (two-fn sequential hand-off) |
| map4_s01 | SQSU | `func_800D4410` map4_s01_2.c:1140 | 0-13 | SQSU.DMS→BUF11 (:1164); uses **g_Cutscene_Timer2** (=:1168; 10.0 0→106 (x4); 10.0 107→128; 3.8 129→228 (x5); =NO_VALUE :1271) | skip | D |
| map4_s04 (hospital) | HSPTL4 | `func_800D1910` map4_s04_2.c:179 | 0-14 | HSPTL4.DMS→BUF15 (:304) | 8.0 0→23 (x2); 10.0 25→46 (x3) | 6 msgWithAudio; skip | D |
| map4_s04 | HSPTL5 | `func_800D23E4` map4_s04_2.c:442 | 0-26 | HSPTL5.DMS→BUF15 (:460) | 6.5 0→20 (x2); 8.0 21→54 (x2); 10.0 58→126 (x2); 10.0 127→151/160/200 | 8 msgWithAudio; skip | D |
| map4_s05 | UFO2 | `func_800D6BC0` map4_s05.c:316 | 0-10 | UFO2.DMS→BUF19 (:361) | 40.0 0→30 [c][a] | 1 msgWithAudio | D |
| map5_s01 (resort) | UFO3 | `func_800EC42C` map5_s01.c:788 | 0-59 (sparse) | UFO3.DMS→BUF13 (:831) | 40.0 0→30 [c][a] | 1 msgWithAudio | D |
| map5_s02 (pool) | POOL1 (Kaufmann bar fight) | `MapEvent_KaufmannBarFightCutscene` map5_s02_2.c:497 | 0-46 | POOL1.DMS→BUF17 (:528) | 8.0 0→20; 8.0 21→31; 10.0 32→43; 10.0 44→56; 10.0 63→93; 10.0 94→150 (x2); 10.0 151→175; 10.0 176→206; 10.0 207→227; 10.0 229→294 (x2); 8.0 295→315 | 5 msgWithAudio; skip | D |
| map5_s03 (garage) | GARAGE1 | `func_800D1AF8` map5_s03_2.c:315 | 0-33 | GARAGE1.DMS→BUF17 (:340) | 10.0 0→17; 10.0 18→38 (x2); 10.0 39→75; 10.0 78→98; 10.0 99→121 | 4 msgWithAudio; skip | D |
| map6_s00 (sewer) | RSU | `func_800EB11C` map6_s00.c:101 | 0-18 | RSU.DMS→BUF15 (:170) | 12.5 0→22 (x2); 18.0 23→43 (x2); 4.2 44→47; 4.0 48→57, 58→67; 2.5 68→143 | 4 msgWithAudio; skip | D |
| map6_s01 (nowhere shop) | SIP | `func_800D13D8` map6_s01_2.c:228 | 0-54 | SIP.DMS→BUF15 (:250) | 9.5 0→21 (x2); 10.0 25→34; 10.0 37→49 (x2); 6.0 51→60, 61→97 (x2); 10.0 98→121 (x3), 122→142, 122→157, 158→168 | 20 msgWithAudio; 2 skip gates | D |
| map6_s01 | UFO4 | `func_800D2658` map6_s01_2.c:680 | 0-10 | UFO4.DMS→BUF13 (:725) | 40.0 0→30 [c][a] | 1 msgWithAudio | D |
| map6_s02 | UFO5 | `func_800CFC34` map6_s02_2.c:376 | 0-24 | UFO5.DMS→BUF13 (:424) | 40.0 0→30 [c][a] | 1 msgWithAudio | D |
| map6_s04 (amusement) | PARK (intro) | `func_800E1D50` map6_s04_2.c:1924 | 0-3+def | PARK.DMS→BUF14 + **HBM6_S4B.ANM→BUF4** (:1953-1954); MonsterCybil load | 10.0 0→19 [–][a] | skip>0<3→Set(3) | D (spawns MonsterCybil, sets flag 441) |
| map6_s04 | PARK (confrontation) | `func_800E219C` map6_s04_2.c:2016 | 0-8+def | (PARK.DMS still in BUF14) | 10.0 21→68 [–][a]; 10.0 69→80 [–][a]; 10.0 81→95 [c][a]; =21 (:2035) | skip≥2<8→Reset | D |
| map6_s04 | PARK (death) | `MapEvent_CutsceneCybilDeath` map6_s04_2.c:2293 | 0-8 | (PARK.DMS BUF14) | 10.0 96→131 [–][–]; 10.0 131→195 [–][–]; =96 (:2320); =NO_VALUE (:2385) | skip@7→Set(8); keyframe>1282 anim-lock branches (:2349-2361) | D |
| map6_s04 | PARK (after) | `func_800E2724` map6_s04_2.c:2144 | 0-1 | HBM6_S4B→BUF4 + (JAP1+ PARK.DMS reload :2162-2164) | — (camera warp + waypoint only) | version-gated load | G (case 1 unfreezes) |
| map6_s04 | (pre-Cybil scripted) | `func_800E2950` map6_s04_2.c:2211 | 0-3+def | — | — | anim-lock/unlock/await | D |
| map6_s04 | AMUSE1 | `func_800E3244` map6_s04_2.c:2427 | 0-27+def | AMUSE1.DMS→BUF14 (:2467); Parasite load | 10.0 0→24 [–][a]; 10.0 25→58 [–][a]; 10.0 59→139 [–][a]; 10.0 140→183 [–][a]; 5.0 186→193 [–][a]; 10.0 195→213 [–][a]; 10.0 216→243 [–][a]; =59/186/195/216 etc. | skip≥2<27 (excl. 20/22)→Set(28); 9 msgWithAudio | D |
| map6_s04 | AMUSE2 + AMUSE2B | `func_800E3EF4` map6_s04_2.c:2719 | 0-66 | AMUSE2.DMS→BUF14 (:2754); **AMUSE2B.DMS→BUF14 mid-cutscene (:3018, case 43; HeaderFixOffsets :3034)**; Dahlia load | 10.0 1→24/39/59/79; 10.0 80→104; 10.0 105→114/162; 10.0 163→199; 10.0 200→229; 10.0 230→299; 10.0 300→310; 10.0 311→357/365/386; 10.0 387→431; 10.0 432→454; then AMUSE2B tail: 10.0 0→10 [–][a]; 10.0 0→30 [c][–]; 10.0 32→80 [–][a]; 10.0 32→110 [c][–][a]; 10.0 111→145 (x2); =NO_VALUE (:3014) | 17 msgWithAudio; audio gate at 43 (:3012); skip | D |
| map6_s04 | LOOKAR | `func_800E558C` map6_s04_2.c:3254 | 0-7+def | LOOKAR.DMS→BUF14 + **HBM6_S4C.ANM→BUF4** (:3289-3290) | 10.0 0→22 [c][a]; 3.5 23→33 [c][a] | skip | D |
| map7_s00 (hospital) | HSPTL6 | `func_800D0B64` map7_s00_2.c:113 | 0-28 | HSPTL6.DMS→BUF11 (:140) | 2.5 1→44 [–][a]; 2.5 1→62 [c][–] (x2); 2.5 1→65 [c][–] (x2); 7.5 65→81 [c][a]; 8.0 82→105 [c][–] (x2, one [a]); 6.0 106→150 [c][–] (x2) | 12 msgWithAudio; 2 skip gates | D |
| map7_s01 (nowhere hospital) | NURSE1 | `func_800D725C` map7_s01_2.c:219 | 0-24+def | NURSE1.DMS→BUF11 + **HBM7_SLS.ANM→BUF4** (:235-236); Lisa load; **BloodyLisa swap case 19** (:343-344) | 10.0 0→20 [c][–] (x2); 10.0 0→20 [c][a]; 10.0 22→97 [–][–]/[–][a]; 10.0 22→132 [c][a]; 10.0 133→157 [c][a]; =21 (:296); =0/NO_VALUE | skip ≥4≤20→Set(22) (:223-227); 5 msgWithAudio | D (case 21 `SysWork_StateStepReset()`) |
| map7_s01 | NURSE2 | `func_800D7A60` map7_s01_2.c:397 | 0-19+def | NURSE2.DMS→BUF11 (:412); BloodyLisa spawn (:415) | 10.0 0→43 [c][a]; 10.0 44→59 [c][a]; 10.0 60→76 [c][a]; 10.0 77→100 [c][a]; 10.0 101→152 [c][–]; 10.0 101→142 [–][a]; 10.0 101→152 [c][–]; =0 | skip ≥2≤15→Set(17) (:403-407); case 16 `Set(0,19)` (:511-513 — cases 17/18 never run); audio gate case 14 (:500-505); LIGHT/L_INT look-at (:450-454) | D (light/lens/flashlight restore :536-548) |
| map7_s01 | DRIVR | `func_800DAE00` map7_s01_2.c:1661 | 0-4+def | DRIVR.DMS→BUF11 (:1676) | 10.0 0→31 [–][a]; 10.0 0→32 [c][–]; =0 | skip; SFX pulse loops (:1691-1725) | D (`Player_ControlUnfreeze(true)` :1737) |
| map7_s02 (nowhere hosp. var.) | NURSE1 (twin) | `func_800DA248` map7_s02_2.c:356 | 0-24 | NURSE1.DMS→BUF11 + HBM7_SLS (:372-373) | identical rows to map7_s01 NURSE1 | 5 msgWithAudio; skip | D |
| map7_s02 | NURSE2 (twin) | `func_800DAA4C` map7_s02_2.c:531 | 0-19 | NURSE2.DMS→BUF11 (:546) | identical rows | skip; Set(0,19) | D |
| map7_s02 | KITCHEN1 | `func_800DD2D4` map7_s02_2.c:1433 | 0-9+def | KITCHEN1.DMS→BUF11 (:1455) | — (anim-gated) | msg audio | D |
| map7_s02 | HIDDEN1 | `func_800DDEC8` map7_s02_2.c:1699 | 0-10 | HIDDEN1.DMS→BUF11 (:1817) | — | skip | D |
| map7_s02 | HALLWAY | `func_800DF21C` map7_s02_2.c:2093 | 0-15+def | HALLWAY.DMS→BUF11 (:2117) | 5.0 0→32 [c][–]; 5.0 33→59 [c][–]/[c][a] | 6 msgWithAudio; skip | D |
| map7_s02 | DRIVR (twin) | `func_800E0CB4` map7_s02_2.c:2747 | 0-15 | DRIVR.DMS→BUF11 (:2762) | 10.0 0→31 [–][a]; 10.0 0→32 [c][–]; =0 | skip-less | D |
| map7_s03 (finale) | LAST12 (master) | `func_800E3390` map7_s03_3.c:5256 — **outer state `D_800F4805`** (NOT sysStateSteps) | 0-8+def | LAST12.DMS→BUF20 (:5307) | sub-drivers own the timer; sets =670 (vial) / =68 (no-vial) (:5429/:5467) | **flag branches**: case 1 `EventFlag_449 ? func_800E3F30 : func_800E4714` (:5325-5333); case 3 vial ? func_800E514C : func_800E70F0 (:5341-5348); case 5 vial ±2 (:5354-5362); case 8 loads LAST3+LAST4 vs LAST5 (:5390-5435); skip>0<4→5 + flag clear (:5260-5266) | O (default: unfreeze, `D_800F4805 = NO_VALUE`, flags 577) |
| map7_s03 | LAST12 sub A | `func_800E3F30` map7_s03_3.c:5666 | 0-17+def | (LAST12 in BUF20 via D_800ED230[0]) | 10.0 0→16 [c][–]; 10.0 17→31 (x2, one [a]); 10.0 32→37 [–][a]; 10.0 32→59 [c][–] (x2); 10.0 61→91 [c][a] | 4 msgWithAudio; EndingCybil/Alessa/EndingDahlia loads | O (default → `D_800F4805++` :5829) |
| map7_s03 | LAST12 sub B | `func_800E4714` map7_s03_3.c:5839 | 0-30+def | (LAST12; loads Incubator + LAST3/LAST5 at case 29 :6084/:6089) | 10.0 92→112 (x2); 10.0 113→129 (+[a]); 10.0 113→134 [–][a]; 10.0 135→142 (x3); 8.5 143→207 (x3); 10.0 208→231 [c][a]; 10.0 232→287/292/332/341; 10.0 232→341 [c][a] | 6 msgWithAudio; audio gates 17/18 (:5974-5990); timer-threshold sub-branches D_800F481B (:6017-6039); anim playback watch (:5889-5895) | O (:6100-6102) |
| map7_s03 | LAST3+LAST4 (vial path) | `func_800E514C` map7_s03_3.c:6111 | 0-63+def | LAST3.DMS→BUF18 (:6084/6533), LAST4.DMS→BUF20 (:5398/6533); EndingKaufmann/Inubator/BloodyIncubator/LittleIncubus/EndingDahlia loads | 10.0 0→12; 10.0 13→37; 10.0 38→51; 10.0 52→58; 10.0 60→78 (x2); 10.0 79→100; 10.0 102→116 (x2); 10.0 117→156; 10.0 157→193; 7.5 194→280; 10.0 281→313 [–][a]; 10.0 281→320 (x2); 10.0 322→391 (x2); 10.0 394→417 (x2); 10.0 418→498; 10.0 499→509; 10.0 510→539; 10.0 540→586; 10.0 587→615/629 [–][a]; 10.0 587→730 [c][a]; =59/101/321/392/393 | 7 msgWithAudio; audio gates 31/32 (:6319-6333) | O (:6571-6581) |
| map7_s03 | ENDAA/ENDBA driver | `func_800E62CC` map7_s03_3.c:6601 | 0-41+def | ENDAA.DMS→BUF18 (:6899) or ENDBA.DMS→BUF18 (:6903) **branch on EventFlag_449** | 10.0 0→24; 10.0 25→175; 10.0 176→200 [–][a]; 10.0 176→253; 10.0 254→314; 10.0 315→420; 10.0 421→475; 10.0 476→536 (x2); 10.0 537→600; 10.0 601→619 [–][a]; 10.0 601→635; 10.0 636→653 (x2); 10.0 654→721; 10.0 722→752; 10.0 753→843; 10.0 844→935; 10.0 936→975; 10.0 976→1058; 10.0 1059→1122 | **EventFlag_449 branch** (:6801-6904); JAP1 bugfix branches (:6851-6854, 6874-6876); particle sub-machine D_800F4824 (:6935-7006) | O (:6924-6931) |
| map7_s03 | LAST5 part 1 | `func_800E70F0` map7_s03_3.c:7009 | 0-7+def | (LAST5.DMS→BUF18 loaded by master case 8 :5435; HeaderFixOffsets :7015) | 10.0 2→33 [c][–]; 10.0 2→41 [c][a]; 10.0 42→68 [c][a]; =1 (:7034) | 4 msgWithAudio (74/76/78/80) | O (:7062-7069) |
| map7_s03 | ENDC | `func_800E7380` map7_s03_3.c:7082 | 0-12+def | ENDC.DMS→BUF20 (:7179, case 11 — **only if EventFlag_449**) | 6.8 69→143 (x2, one [a]); 12.0 145→201 [c][a]; 6.5 202→301 [c][–] (x4) | 5 msgWithAudio (82/84/86/87/90); Vibration (:7087-7090); particle table (:7196-7220) | O (:7189-7193) |
| map7_s03 | ENDAB | `func_800E787C` map7_s03_3.c:7253 | 0-35+def | **ENDAB.DMS→BUF20 (:7289)**; BloodyIncubator load; `func_801E2E28(g_EndingIdx)` credits (:7371) | 10.0 0→64 [c][–]/[–][a]; 10.0 0→68 [c][a]; 10.0 69→89; 10.0 90→98; 10.0 99→154; 10.0 0→60 (re-seeded); 10.0 155→224; 10.0 61→77/84/95; 10.0 96→121; 10.0 225→259; 10.0 260→325 [–][a]; 10.0 260→340 [c][–]; =0/155/225/61 (re-assignments :7284/:7397/:7442/:7484/:7547) | audio gate 13 (:7366-7377); credits `func_801E2ED8` gate (:7385-7389); WorldEnv transitions (:7452-7458, 7556-7600) | O (:7590-7602 — unfreeze) |
| map7_s03 | ENDBB | `func_800E86BC` map7_s03_3.c:7660 | 0-11+def | **ENDBB.DMS→BUF20 (:7690)**; `func_801E2E28` credits (:7740) | 10.0 0→89 [c][a]; 10.0 90→160 [c][a]; 10.0 0→60 (re-seed); 10.0 161→291 [c][a] | credits gate (:7752-7757) | O (:7808-7822 — unfreeze) |
| map7_s03 | ENDC-part2 / UFO ending finale | `func_800E8D20` map7_s03_3.c:7882 | 0-12+def | (FS_BUFFER_20 via D_800ED230[0]; HeaderFixOffsets :7891) | 10.0 0→23; 10.0 24→39; 10.0 40→122; 10.0 124→162 [–][a]; 10.0 124→400 [c][–]; 10.0 124→258 [–][a]; 10.0 124→400 [c][–]; =123 (:7941) | 1 msgWithAudio (98); fade-at-timer>375 (:7966-7969) | O (:7972-7986) |
| map7_s03 | (outer dispatchers) | `func_800E3B6C` :5533 (→E62CC chain), `func_800E3C48` :5564 (**EventFlag_449 ? func_800E787C(AB)+583/587 : func_800E86BC(BB)+585/587** :5569-5580), `func_800E3D18` :5594 (→E7380 ENDC; flags 584/586), `func_800E3E84` :5643 (→E8D20), `func_800E9AC8` :8313 (credits driver, `g_EndingIdx` branch :8321-8325), `func_800E9C28` :8355 (Next-Fear save/ending bookkeeping) | — | `D_800F4805` machines | — | flag branches | O |
| map1_s03 (school roof) | UFO1 | `func_800DCDDC` map1_s03.c:1438 | 0-10+def | UFO1.DMS→BUF13 (:1480); ENBAN.TIM | 40.0 0→30 [c][a] | 1 msgWithAudio; =NO_VALUE (:1482) | D |

**Census integrity check**: 44 distinct DMS stems; the Fs_QueueStartRead DMS site count = 52 (NURSE1/NURSE2/DRIVR appear in both map7_s01 and map7_s02; PARK loads at 2 sites; CAFE2 at 2 sites (preload + death); the ending family loads at 12 sites). PoC `driver_semantics.json` counts = `{dms: 44, driverFns: 52}` — **the corpus coverage is COMPLETE and matches** (no driver missed by the extraction's corpus).

### 4.2 Non-DMS scripted sequences (state machines, no DMS) — completeness list

All are `switch (g_SysWork.sysStateSteps[0])` drivers using waypoints/camera tweens/messages instead of DMS: map0_s00's twelve Cheryl/alley drivers (§4.1 row 2); map0_s01 `MapEvent_ToBeContinued`; map6_s04 `func_800E2950` (:2211); map7_s01's puzzle scenes `func_800D8A5C` (:740 — the D_800E1678 drips), `func_800D8FF8` (:891 — glass break), `func_800DAE00`-adjacent `func_800DCE20` (:2012 — the dr-collapse), `func_800DB1F0` (:1792), `func_800D94DC` (:1026 — the alert-door puzzle), `func_800D9C9C` (:1241 — the 3x3 puzzle), `func_800DB3D0` (:1846); plus every map's door/item puzzle events (out of the cutscene-driver scope — the door/msg/item classes use the same primitives of §1).

---

## 5. THE CUTSCENE-ANM / CHARA-LOAD SITES (mid-cutscene model & ANM swaps)

| site (verbatim) | driver | what swaps |
|---|---|---|
| `map7_s01_2.c:235-236` `Fs_QueueStartRead(FILE_ANIM_HBM7_SLS_ANM, FS_BUFFER_4); Fs_QueueStartRead(FILE_ANIM_NURSE1_DMS, FS_BUFFER_11);` | NURSE1 (map7_s01) | the SLS ANM replaces the actor's map anim set before Lisa spawns |
| `map7_s02_2.c:372-373` (same pair) | NURSE1 (map7_s02 twin) | idem |
| `map7_s01_2.c:343-344` `Chara_FsImageCalc(&charaTex, Chara_BloodyLisa, 2); Chara_Load(1, Chara_BloodyLisa, &g_SysWork.npcBoneCoordBuffer[30], 0, LM_BUFFER_2, &charaTex);` | NURSE1 case 19 | Lisa → **BloodyLisa** model load mid-cutscene (feeds NURSE2's case-0 spawn) |
| `map7_s01_2.c:415` `Chara_Spawn(Chara_BloodyLisa, 0, ...)` | NURSE2 case 0 | the swapped model takes the "BLS" DMS track |
| `map6_s04_2.c:1953-1954` `Fs_QueueStartRead(FILE_ANIM_HBM6_S4B_ANM, FS_BUFFER_4); Fs_QueueStartRead(FILE_ANIM_PARK_DMS, FS_BUFFER_14);` + `:1956` `g_CharaModelAnimsData[0].allocSize = 0x38630;` | PARK intro | the S4B ANM + enlarged anim buffer for the Cybil fight intro |
| `map6_s04_2.c:2157-2164` (HBM6_S4B again + **JAP1+ `Fs_QueueStartRead(FILE_ANIM_PARK_DMS, FS_BUFFER_14); Fs_QueueWaitForEmpty(); Dms_HeaderFixOffsets(FS_BUFFER_14);`**) | `func_800E2724` | version-gated reload of PARK.DMS |
| `map6_s04_2.c:3289-3290` `Fs_QueueStartRead(FILE_ANIM_HBM6_S4C_ANM, FS_BUFFER_4); Fs_QueueStartRead(FILE_ANIM_LOOKAR_DMS, FS_BUFFER_14);` | LOOKAR | the S4C ANM |
| `map6_s04_2.c:3018` `Fs_QueueStartRead(FILE_ANIM_AMUSE2B_DMS, FS_BUFFER_14);` (case 43, after `g_Cutscene_Timer = NO_VALUE` :3014) + `:3034 Dms_HeaderFixOffsets(FS_BUFFER_14)` (case 45) | AMUSE2 | **the DMS CONTAINER itself is swapped mid-cutscene** (AMUSE2 → AMUSE2B in the same buffer) |
| `map7_s03_3.c:8102-8140` `func_800E94C0`/`func_800E94F4` — `CHARA_FILE_INFOS[Chara_EndingCybil].animFileIdx = FILE_ANIM_SBL_LAST_ANM; ... [Chara_BloodyIncubator]=FILE_ANIM_BAR_LAST_ANM; ... [Chara_EndingKaufmann]=FILE_ANIM_KAU_LAST_ANM; ... [Chara_Incubator]=FILE_ANIM_MAR_LAST_ANM;` (↔ SBL2/BAR/KAU2/MAR) | the whole ending family | the CHARA_FILE_INFOS animFileIdx table is rewritten twice per ending (last-anims vs base-anims) |
| `map7_s03_3.c:8033-8070` `func_800E9260` — `Fs_CharaAnimDataAlloc(idx, charaId, (s_AnmHeader*)FS_BUFFER_29/30/26/33, ...)` + `WorldGfx_CharaLoad(charaId, 0/1/2, (s_LmHeader*)FS_BUFFER_31/LM_BUFFER_2/FS_BUFFER_32/34, ...)` | every ending sub-driver | the ending chara load factory (5 anim-data slots) |
| `map0_s01_events.c:825` `Fs_QueueStartRead(FILE_ANIM_CAFE2_DMS, FS_BUFFER_11);` inside `MapEvent_MapItemTake` case 6 | CAFE2 | **preload**: the DMS is loaded during the map-pickup event, consumed by the later AirScreamer intro/death drivers (:850, :854-856) |
| `map7_s03_3.c:5390-5435` LAST3/LAST4/LAST5 loads + `D_800F4806` selection (5311/5402/5441/6125/6617/7017/7095/7283/7396/7438/7483/7538/7692/7721/7760/7893) | the ending master | **the live-DMS index** — `D_800ED230[D_800F4806]` (map7_s03_3.c:5193-5244; map7_s03.h:406/502) switches the shared sampler between FS_BUFFER_20 (LAST12/ENDC/ENDAB/ENDBB) and FS_BUFFER_18 (LAST3/LAST5/ENDAA/ENDBA) |

---

## 6. PoC DIVERGENCES FOUND (engine law vs `src/sh1_dms.c` / `tools/driver_semantics.json`)

The port's semantics walk (`sh1_dms_sem_walk`, sh1_dms.c:2547-2949) + its extracted data were compared gate-by-gate against §1-§5. The walk's VERBATIM core laws are correct (timer clamp-up/advance/cap+autoAdvance — sh1_dms.c:2720-2741 vs Event_CutsceneTimerAdvance.h:17-43; the NURSE1 timerSteps in the JSON match the engine rows exactly — verified value-by-value; the message-audio law — :2634-2717 vs events_util.c:564-580; the JUMP law :2599-2620; the audio-gate pair :2832-2874). The divergences:

### MAJOR

**D-1. No mid-walk DMS container swap (AMUSE2→AMUSE2B).**
Engine: map6_s04_2.c:3014 `g_Cutscene_Timer = NO_VALUE;` + :3018 `Fs_QueueStartRead(FILE_ANIM_AMUSE2B_DMS, FS_BUFFER_14);` (case 43) + :3034 `Dms_HeaderFixOffsets(FS_BUFFER_14);` (case 45) — the driver swaps its DMS DATA mid-cutscene; the AMUSE2B tail (cases 46-66, timers 0→10/0→30/32→80/32→110/111→145) samples AMUSE2B.DMS.
Port: `Sh1DmsPlayer` holds exactly ONE `Sh1Dms` (sh1_dms.c:96-106) — `buf`/`size`/entries of the file loaded at arm time; `sh1_dms_player_apply` (:3361-3373) and `dms_camera_targets_get` sample it for the whole walk. There is no dmsReads-as-container-swap: `semDmsReads` only seeds the NPC slot-name table (:1769-1774). → the entire AMUSE2B half (Dahlia confrontation, ~10 s of camera/actor tracks) renders from **AMUSE2.DMS data — wrong camera + wrong actor transforms**.

**D-2. The sequential fn-group hand-off replaces EVENT-triggered dispatch.**
(a) **PARK**: PoC fnGroups = `[func_800E1D50, func_800E219C, MapEvent_CutsceneCybilDeath, func_800E2724]` (driver_semantics.json PARK.fnGroups), walked linearly with the hand-off law (sh1_dms.c:2577-2593: "a sequential sub-driver's END hands off to the NEXT fn group's step 0"). Engine: func_800E1D50's END **spawns MonsterCybil and unfreezes** (map6_s04_2.c:1988-1998 `Player_ControlUnfreeze(false); ... Chara_Spawn(Chara_MonsterCybil, 0, ...)`); the player then FIGHTS Cybil (unbounded gameplay time); `MapEvent_CutsceneCybilDeath` is a SEPARATE map event; `func_800E2724` is yet another separate event (its case 1 ends with `Player_ControlUnfreeze(false); SysWork_StateSetNext(SysState_Gameplay)` :2201-2202). The port concatenates 4 separately-triggered drivers into one continuous cutscene — the total length is wrong by the whole fight duration and the interleaved gameplay is erased.
(b) **The ending family**: the engine's master is an OUTER state machine on `D_800F4805` (map7_s03_3.c:5268) that dispatches sub-drivers **by savegame flag**: case 1 `if (Savegame_EventFlagGet(EventFlag_449)) func_800E3F30(); else { D_800F4805++; func_800E4714(); }` (:5325-5333); case 3 `if (...MotorcycleVial) func_800E514C(); else func_800E70F0();` (:5341-5348); case 5 vial ±2 (:5354-5362); ENDAA vs ENDBA at func_800E62CC case 38 (:6897-6904); ENDAB vs ENDBB at func_800E3C48 (:5569-5580); ENDC load gated on flag 449 (:7177-7180). The PoC's fn-group chain is linear — playing a Good+/Good or Bad/Bad+ replay in one boot plays the wrong branch (LAST5's group `[func_800E70F0, func_800E7380]` plays the no-vial ending + ENDC regardless of the vial flag; ENDAB/ENDBB are separate drivers so single-replay is OK, but the sequencing flags are absent).

**D-3. No skip gate at all.**
Engine: 31 driver functions carry pre-switch skip jumps (map7_s01_2.c:223-227 NURSE1 `Pad_ButtonClickedBind(skip) && steps[0] >= 4 && steps[0] <= 20 → SysWork_StateStepSet(0, 22)`; map0_s00_2.c:96-102 OPEN → `SysWork_StateStepReset()` + the `skip` bool steering unfreeze(true) + early fade; map7_s03_3.c:5260-5266 the master's skip clears EventFlag_576 + SD_Call(19); map6_s04_2.c:1935-1939/2440-2448/2300-2304/2021-2025; map7_s02_2.c and the hospital/amusement family per §4). Port: `sh1_dms_sem_walk` has no Pad path and `driver_semantics.json` carries no skip rows (NURSE1's full key list: arrays/audioGates/awaitAnims/charaClears/charaStates/crossfades/dmsReads/driverFns/fades/fnGroups/gaps/msgs/overlays/sfxCalls/spawns/stepInc/stepReset/stepSet/texts/timerSets/timerSteps/waits — no skip field) — a faithful interactive port must add the 31 per-driver skip windows (each with its own target step) or every interactive replay runs the full length.

**D-4. The message-init tick steals the timer/wait tick.**
Engine: the driver case body runs ALL its calls in the SAME tick — NURSE1 case 4 (map7_s01_2.c:273-277) runs `Event_DisplayMapMsgWithAudio` + `Event_CutsceneTimerAdvance` + `Event_WaitTimer` together. Port: the msg init does `return` (sh1_dms.c:2659-2660 "the engine's init tick displays nothing else") — the timer does NOT advance and the wait accumulator does NOT tick on every message's first tick. Systematic 1/30 s loss per message start (CAFE's 15 msgs ≈ 0.5 s; SIP's 20 ≈ 0.67 s). (The port's own A2-F5 note conflates "the display doesn't advance" — true, map_msg.c:79-120 — with "the case body's other gates don't run" — false.)

**D-5. `ended` at the timer cap for every non-semantics driver (wrong END law).**
Engine: the END is the DEFAULT clause, reached after the trailing states — OPEN runs states 11-13 (WaitTimer 1.5 + msg 19 + WaitTimer 1.0) AFTER the final cap 72 (map0_s00_2.c:184-194); NURSE2 runs its 19→default restore block. Port: sh1_dms.c:3289 `if (!semWalk && p->timerQ12 >= dEnd) p->ended = 1;` fires the END at the last cap for all drivers without semantics embeds; only OPEN has the hand-written sub-machine (msgState7, :3175-3280) — a one-driver hardcode of a general law. The letterbox retract / light restore / camera return fire early by the trailing states' duration on every legacy driver.

### SIGNIFICANT

**D-6. Nominal 1.0 s holds replace real engine gates — the "wrong length" family.**
(b2) sh1_dms.c:2749-2763 — a capped-non-auto timer step with no other extracted row advances after 1.0 s; (b3) :2773-2800 — the await-anim gate's "never-stall" 1.0 s for unresolvable charas; (f) :2891-2940 — rowless steps advance after 1.0 s. Engine equivalents: the true chara ANM end (events_util.c:116-133 — the real anim length); bespoke conditions — CAFE case 12's `if (g_Cutscene_Timer == Q12(48.0f) && D_800DE251 == 2) { SysWork_StateStepSet(0, 13); ... }` (map0_s01_events.c:240-249 — a timer-checkpoint + unextracted flag, modeled by the JSON as an UNCONDITIONAL stepSet 12→13, dropping both the checkpoint and the condition); LAST12 case 22's `D_800F481B` timer-threshold sub-branches (map7_s03_3.c:6017-6039 — func_800E1788(1/2/3) at timer >230/260/285); the `Vibration_Rumble`/`WeatherParticle` gates. Every such step is a wrong-length source.

**D-7. Page duration is not the engine's voice-length gating.**
Engine: a message page holds until its XA line finishes — `mapMsgTimer` counts down `g_DeltaTimeRaw` (map_msg.c:159-163) and the page auto-finishes at `mapMsgTimer == 0` (:178-187, :229-236); the timer is seeded from the page's audio length by the width-compute pass. Port: `sh1_mapmsg_tick` models the text rollout + a 1.0 s take for input-gated pages (sh1_dms.c:2678-2712 — the W103-A approximation). When the decoded voice line runs longer than the rollout+1 s, the port advances early (lines truncated = "voicelines skip"); when shorter, it holds too long. The engine's per-page duration is exactly the XA payload length (plus the ~1-tick init).

**D-8. The trailing fade/letterbox retraction and camera return are only latched, not sequenced.**
Engine END block order (§2.5): `g_Cutscene_Timer=NO_VALUE` → unfreeze → `SysWork_StateSetNext(Gameplay)` → border retract (`ScreenFadeCmd_Start,false,2`) → `vcReturnPreAutoCamWork(true)` → flag sets → chara clears → light/flash restore. Port `sem_end` (sh1_dms.c:2529-2545): stops the dialogue XA + frees NPC slots + prints; the border/camera/light restorations are "ended consumers" elsewhere — the NURSE2-class restore stack (map7_s01_2.c:530-548: lightIntensity 1.0, LensFlare enable, FlashlightAttribsSet, TurnFlashlightOn, WeaponAttackRestore, `Anim_CharaTypeAnimInfoClear`, fade-in) has no walk-side equivalent.

**D-9. Player SetState rows are print-only in the walk.**
Engine: `Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), N, false)` writes the player's anim state at the case step (one-shot). Port: sh1_dms.c:2386-2401 — the PLAYER branch prints and delegates to the timer-threshold schedule (`sh1_dms_driver_anim_state`, the pre-W122 path that "still stands below"); the documented F14 divergence. On msg-gated holds the engine's SetState ALSO waits for the step — the two schedules disagree exactly there (wrong player anim during dialogue holds).

**D-10. The UFO family's `=NO_VALUE` off-window.**
Engine: UFO1 sets `g_Cutscene_Timer = NO_VALUE` at case 0 (map1_s03.c:1482) and =0 at case 3 (:1505) — the DMS body off during the intro; UFO1's rate row is 40.0 0→30. Port: the UFO timerSteps only carry the 0→30 row; the walk's `if (p->timerQ12 < 0) p->timerQ12 = 0` (sh1_dms.c:3051) floors NO_VALUE to 0 — the off-window is invisible in the port (the camera samples frame 0 instead of freezing). Same class: AMUSE2's =NO_VALUE at :3014 (timerSets row missing for step 43).

**D-11. JSON twin-driver rows double-list under fnGroup 0.**
driver_semantics.json NURSE1.timerSteps carries 14 rows — 7 for `map7_s01_2.c:func_800D725C` and 7 for the map7_s02 twin `func_800DA248`, **both tagged fnGroup 0** while fnGroups lists only the map7_s01 fn. `sem_timer_at`/`sem_msg_at` take the FIRST hit — the values are identical for these twins so today it is latent, but any twin whose rows diverge (or any first-hit ordering flip) silently picks the wrong map's row; msgs/waits/fades also double-fire their init prints.

**D-12. The walk's per-tick step-chain guard (64) and the missing fall-through re-dispatch.**
Engine: an unbroken fall-through chain runs the whole chain in one tick and re-dispatches at the incremented step NEXT tick (game.h:448-468 + the switch re-entry). Port: `while (guard++ < 64)` (sh1_dms.c:2549) re-enters within the tick — 64 is a hostile-embed bound, not an engine law (no driver chain exceeds ~20, so currently harmless; documented as "the honest bound").

**D-13. `Event_WaitTimer` dt identity.**
Engine: waits accumulate `g_DeltaTimeRaw` (events_util.c:90); the cutscene timer uses `g_DeltaTime` (:28 of the header). Port: both use the same `dt` (sh1_dms.c:2806/2730). Equivalent during EventCallback (game_sys_states.c:812 restores dt) — but NOT equivalent whenever the enemy-present world-freeze (`g_DeltaTime = 0`, events_util.c:825/1055/1153) is active: the engine's wait still counts, its cutscene timer freezes; the port's both freeze. Matters only in drivers with live enemies (POOL1's Kaufmann aftermath, AMUSE2's parasite phase).

**D-14. The CAFE conditional-jump family is un-extracted (the worklog's own W123 follow-up).**
Engine: map0_s01_events.c:240-249 `if (g_Cutscene_Timer == Q12(48.0f) && D_800DE251 == 2)` — the shared-body rows 11/12/13 with the D_800DE251 state family. Port JSON: stepSet {step:12, target:13} unconditional. The `D_800DE251` counter (set at :232-238 region) drives which cafe variant plays — unmodeled.

### VERIFIED-FAITHFUL (no divergence found)
- The rate law math (Q12_MULT_PRECISE dt*rate, clamp-up no-advance, cap+clamp+autoAdvance) — sh1_dms.c:2720-2741 ≡ Event_CutsceneTimerAdvance.h.
- NURSE1/NURSE2/AMUSE2/CAFE/END* timerSteps values (spot-checked value-by-value against the decomp rows).
- The message-audio law (one SD_Call per Finish, SelectEntry0 advances, first-call-Finish init, the read-past audioIdx) — sh1_dms.c:2634-2717 + :2292-2313 ≡ events_util.c:564-580 + map_msg.c.
- The JUMP law (StateStepSet breaks the tick) — :2599-2620 ≡ map7_s01_2.c:511-513.
- The audio-gate class pair (none/playing) — :2832-2874 ≡ map7_s01_2.c:500-505, map7_s03_3.c:5974-5990.
- No totalFrames clamp under the semantics walk (W123/E1-b, sh1_dms.c:3041-3051) — correct: the engine's driver rows own the timeline, not the DMS length.

**Divergence count: 14 (5 MAJOR, 9 SIGNIFICANT), 6 classes verified faithful.**

---

## 7. OPEN QUESTIONS

1. **`D_800ED230[]` contents** (the ending map's live-DMS pointer array, map7_s03.h:502, sym gap 0x800EF5D4→0x800EF5DC = 2 pointers): inferred `{FS_BUFFER_20, FS_BUFFER_18}` from the `D_800F4806` assignment sites (5311/5402/6125/6617/7017/7283/7396/7438/7538/7692/7721/7760/7893 + loads), but the array is in the overlay's non-matched data — not yet decompiled verbatim. Needed to prove which DMS `func_800E8D20` (the UFO-ending finale) actually samples.
2. **`Gfx_MapMsg_WidthsCompute` / `g_MapMsg_Select.maxIdx` → `mapMsgTimer` seeding** — the exact law that turns a page's XA payload length into `mapMsgTimer` (map_msg.c:243 `g_SysWork.mapMsgTimer = g_MapMsg_Select.maxIdx;`). The audio duration source (XA sector count?) was not traced in this pass; it is THE constant the port's D-7 needs.
3. **CAFE's `D_800DE251` family** — the conditional variant counter (map0_s01_events.c:232-249 region) and its set sites; the W123 "conditional-set + shared-body row attribution" follow-up stands OPEN (also flagged in the port's own WORKLOG W122 remains-list).
4. **Per-driver MAP_EVENTS trigger rows** — the census gives the drivers; the complete per-map event-table (trigger type, required/complete flags, mapPointIdx) for all 52 instantiations was not exhaustively transcribed (one verbatim example at map7_s01/map_events.c:492-499; the rest follow the same `s_EventData` shape, events_main.c:57-212 defines the trigger law). Assign to the map-event-table agent.
5. **The `Fmv`-chain drivers** (map7_s01 event [53] `SysState_Fmv` after NURSE1) — the interleaved FMV playback between two drivers of one sequence is outside the DMS walk's model; the port's k_dmsRoom mapping (sh1_dms.c:164-187) covers the DMS half only.
6. **`Screen_CutsceneCameraStateUpdate`** (game_sys_states.c:142) — the per-tick camera smoothing between the driver's `vcUserCamTarget` writes was not opened; the port's camera-integration agent should map it.

---

## APPENDIX — the ending-sequence dispatch graph (verbatim anchors)

```
map7_s03 (the finale map) — the OUTER machine D_800F4805 (map7_s03_3.c:5268), NOT sysStateSteps:
  func_800E3390 (LAST12 master, :5256)
    case 1  ─ EventFlag_449 ? func_800E3F30 (:5666, LAST12 sub-A 0-91) : func_800E4714 (:5839, LAST12 sub-B 92-730+)
    case 3  ─ vial ? func_800E514C (:6111, LAST3+LAST4 0-730)         : func_800E70F0 (:7009, LAST5 0-68)
    case 8  ─ vial ? LAST3→BUF18 + LAST4→BUF20, timer=670 (:5390-5429) : LAST5→BUF18, timer=68 (:5435-5467)
    default ─ unfreeze + flags (:5493-5522)
  func_800E3B6C (:5533) ─→ func_800E62CC (:6601, ENDAA/ENDBA by EventFlag_449 :6897-6904)
  func_800E3C48 (:5564) ─ EventFlag_449 ? func_800E787C (:7253, ENDAB) : func_800E86BC (:7660, ENDBB)
  func_800E3D18 (:5594) ─→ func_800E7380 (:7082, ENDC — loads ENDC.DMS only if flag 449, :7177-7180)
  func_800E3E84 (:5643) ─→ func_800E8D20 (:7882, the finale finale)
  func_800E9AC8 (:8313) ─ the credits driver (g_EndingIdx branch :8321-8325)
  func_800E9C28 (:8355) ─ the Next-Fear bookkeeping (clearGameCount, ending flags :8372-8383)
  shared sampler: Map_CutsceneObjectsUpdate (:5187) on D_800ED230[D_800F4806]
```

*— end of A1 —*
