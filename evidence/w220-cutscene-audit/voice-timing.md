# W220 CUTSCENE AUDIT — THE XA VOICE / MESSAGE-PAGE TIMING LAW

Block: the owner's reported bug **"Sped up cutscenes where voices skip ahead and bug out"**.
Method: zero-trust — every claim below was verified by opening both sides at the cited
lines. Repos: `decomp/` (ground truth), `PoC/` (port, audit-only), `swanstation/` (CD-XA law).
Line numbers are current working-tree lines unless marked `git show`.

---

## GROUND TRUTH (per mechanism, verbatim decomp code + lines)

### M1 — The page-duration / ~J-timer law (the page's own clock)

The page is gated by a per-page timer armed from the message text's `~Jn(sec)` code,
counted down in **seconds of `g_DeltaTimeRaw`**:

`decomp/src/bodyprog/text/map_msg.c:159-163` (inside `Gfx_MapMsg_Draw`, the `isMsgStringSet == true` case):

```c
            if (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer > Q12(0.0f))
            {
                g_SysWork.mapMsgTimer -= g_DeltaTimeRaw;
                g_SysWork.mapMsgTimer  = CLAMP(g_SysWork.mapMsgTimer, Q12(0.0f), INT_MAX);
            }
```

The arm — `decomp/src/bodyprog/text/text_draw.c:796-848` (`MAP_MSG_CODE_JUMP`, the `~J` parse;
only while `mapMsgTimer == NO_VALUE`):

```c
                    case MAP_MSG_CODE_JUMP:
                        fractionDigits = 0; isFraction = 0; digit = 0;
                        if (g_SysWork.mapMsgTimer == NO_VALUE)
                        {
                            ...
                            g_MapMsg_AudioType = arg + 1;      /* ~J0 -> 1, ~J1 -> 2, ~J2 -> 3 */
                            ...
                            digit = Q12(digit);
                            for (i = 0; i < fractionDigits; i++) { digit /= 10; }
                            g_SysWork.mapMsgTimer = digit;      /* Q12(sec) — the page's length */
```

The finish gate — `map_msg.c:178-186` (maxIdx==NO_VALUE path) and `:229-230` (chain path):
both fire when `(g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer == Q12(0.0f))`.
Audio types: `decomp/include/bodyprog/text/map_msg.h:66-72` (None=0, `~J0`=1 unskippable,
`~J1`=2 skippable, `~J2`=3 VoiceStream) + `MAP_MSG_UNSKIPPABLE_AUDIO_TYPE_FLAG (1<<0)` (`:4`).

**The law**: the page's duration is the **authored `~J` seconds** (the cutscene authors set
it to the line's length — CUTSCENE_LOADER_DESIGN.md §1's "page duration = the XA line's own
length" is the authoring convention, not a separate mechanism). The XA stream's own
`audioLength` is a *parallel* clock (M2) that auto-stops the stream; the page does NOT read it.

`g_DeltaTimeRaw` itself — `decomp/src/bodyprog/sys/game_main.c:287-293`:
`vCount = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN /*1052*/); vCountCopy = vCount; ...
g_DeltaTime = Q12_MULT(vCount, 1063); g_DeltaTimeRaw = Q12_MULT(vCountCopy, 1063);`
with the ladder constants at `game_main.c:127-136` (263 hblanks/vblank, 1063 = Q12 scale,
`V_BLANKS_MAX 4`). One vblank tick = 263*1063>>12 = **68 Q12 ≈ 1/60.4 s**; the cutscene
sysState (EventCallback, non-Gameplay) waits ONE `VSync` per MainLoop iteration
(`game_main.c:258-263`), so the minimum game tick is ONE vblank, not 1/30.

### M2 — The XA completion law (VBlank stopwatch, audioLength + 32)

`decomp/src/bodyprog/sound/sd_call.c:931-939` (the play walk's `XaLoadState_CalculateLba`):

```c
            xaFileOffset = g_FileXaLoc[gSDXATable[xaAudioIdx].xaFileIdx];
            xaFileOffset += PREGAP + gSDXATable[xaAudioIdx].sector;

            g_Sd_XaAudioPlayTracking.xaAudioLength = gSDXATable[xaAudioIdx].audioLength + 32;
#if VERSION_REGION_IS(PAL)
            g_Sd_XaAudioPlayTracking.xaAudioLength = (g_Sd_XaAudioPlayTracking.xaAudioLength * 5) / 6;
#endif
```

`audioLength` is in **VBlanks** (row 602 = 615 ≈ 10.25 s; A4 §5.2). The stopwatch, reset at
fire (`sd_call.c:834-836`) AND re-zeroed at the load walk's `EnableAudio`
(`sd_call.c:971-972`), is read in `Sd_TaskPoolExecute` — `sd_call.c:1732-1736` and the expiry
`sd_call.c:1785-1797`:

```c
    if (g_Sd_AudioWork.xaAudioIdx != 0)
    {
        g_Sd_XaAudioPlayTracking.xaAudioPlayCurrentTime = VSync(SyncMode_Count) -
                                                          g_Sd_XaAudioPlayTracking.vSyncTimeSinceBoot;
    }
    ...
    if (g_Sd_XaAudioPlayTracking.xaAudioPlayCurrentTime > g_Sd_XaAudioPlayTracking.xaAudioLength)
    {
        if (g_Sd_CurrentTask == 0)
        {
            if (g_Sd_AudioWork.isXaNotPlaying == false) { Sd_TaskPoolAdd(2); }
            g_Sd_XaAudioPlayTracking.vSyncTimeSinceBoot     = VSync(SyncMode_Count);
            g_Sd_XaAudioPlayTracking.xaAudioPlayCurrentTime = 0;
        }
    }
```

Key sub-laws: (a) the stopwatch is the **raw VSync(Count) counter delta** — hardware vblanks
(59.94 Hz NTSC), NOT game ticks; (b) the auto-stop only queues when the task pool is idle
(`g_Sd_CurrentTask == 0`); (c) the EnableAudio re-zero wipes the fire-tick anchor — the
effective window is EnableAudio → (audioLength+32) VBlanks.

### M3 — The voice-skip chain (page-Finish fires the next line)

`decomp/src/bodyprog/events/events_util.c:564-580`:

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

The u8 cursor's read-past quirk (cursor indexes past the array end into adjacent `.data`) is
engine-real. The page-advance stop — `map_msg.c:271-283`:

```c
                    if (g_MapMsg_AudioType == MapMsgAudioType_VoiceStream)
                    {
                        loadAudio = false;
                        return MapMsgState_Idle;      /* ~J2: NO stop, NO next fire */
                    }

                    if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog)
                    {
                        SD_Call(19);                   /* stop the line at each page end */
                    }

                    loadAudio = true;
                    return MapMsgState_Finish;         /* -> the next audioCmd fires */
```

and the message-end stop `map_msg.c:183-186` (`SD_Call(19)` on FINISH under VoiceDialog).
`SD_Call(19)` = `Sd_XaAudioStopTaskAdd` → task 2 → `Sd_XaAudioStop` (`sd_call.c:1081-1142`),
a **four-state, one-state-per-pool-tick** machine: FadeOut (−24/tick) → Mute → PauseDisc →
Cleanup (`xaAudioIdx = 0`, BGM vol restore 40).

The fire itself — `sd_call.c:828-844` (`Sd_XaAudioPlayTaskAdd`): queues **task 2 (stop)
FIRST, then task 1 (play)** — one-stream replacement semantics; `xaAudioIdx` is written
synchronously at `:840` so `Sd_AudioStreamingCheck` (`sd_call.c:151-186`) reports XaPlaying
the same tick. The load walk is 8 states (`Initialize→SetMode→PrepareFilter→SetFilter→
CalculateLba→Seek→StartRead→EnableAudio`, `sd_call.c:860-979`); the audible start is
`SdSetSerialAttr(0,0,1)` at `EnableAudio` (`:970`).

### M4 — The driver-side message-gate blocking

`Event_DisplayMapMsgWithAudio` (above) is called from the case body every tick; a
`MapMsgState_Finish` return does NOT advance the step (only `SelectEntry0` does,
`:571-573`) — the step re-runs its whole body per tick while the page lives. The true-case
head's XA-load hold — `map_msg.c:122-139`:

```c
        case true:
            if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog)
            {
                if (Sd_AudioStreamingCheck() == AudioStreamingState_XaLoadPending)
                {
                    loadAudio = false;
                    break;                       /* hold: nothing arms this tick */
                }

                if (loadAudio)
                {
                    break;                       /* the lead window */
                }
            }
            else
            {
                loadAudio = false;
            }
```

### M5 — The DMS timer advance law

`decomp/include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43`:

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
        if (clampToEnd) { *timer = endTime; }
        if (autoAdvance) { SysWork_StateStepIncrement(0); }
    }
}
```

`g_DeltaTime` is the **same hblank ladder** as M1 (68 Q12 per 1-vblank tick, capped 4 vb
= 273 Q12; `game_main.c:127-136/:287-295`). The rate is DMS frames per second. The
cutscene tick grid is load-following (1-4 vblanks/tick), minimum one vblank — a 302-frame
DMS at 6.5/s runs 46.5 s of DMS time on a ~60 Hz tick grid.

### M6 — swanstation's XA sector/decode law (cross-check)

`swanstation/src/common/cd_xa.h:12-14`: `XA_ADPCM_SAMPLES_PER_SECTOR_4BIT 4032`,
`_8BIT 2016`. The drive streams 75 sectors/s (the LBA math in `sd_call.c:941-945` divides
by 75 sectors, 60 s, minutes — `itob(xaFileOffset % 75)` etc.). The decoded stream is
resampled 37800→44100 (6-in/7-out zigzag, `cdrom.cpp` `ResampleXAADPCM`; the port's twin
`xa_raw_decode` + the 7×29 zigzag table at `PoC/src/sh1_audio.c:4081-4174` with
line-cited constants). 615 VBlanks = 615/59.94 ≈ 10.27 s — consistent with the payload's
decoded length only when `audioLength` was authored from the same sectors; the two clocks
(M1's `~J` seconds vs M2's VBlanks) are independent and need not agree.

---

## PORT COMPARISON MATRIX

| # | Mechanism (decomp law) | Port site | Verdict |
|---|---|---|---|
| M1a | `~J` parse arms `mapMsgTimer = Q12(sec)`, type = arg+1, only while NO_VALUE | `sh1_mapmsg.c:407-459` (`mapmsg_walk` case 'J': `value -= '0'-d`, `MAPMSG_Q12`, `m->audioType = arg+1`, armed only when `timerQ12 == MAPMSG_NO_VALUE`) | **VERBATIM** |
| M1b | Timer `-= g_DeltaTimeRaw`, CLAMP ≥ 0 | `sh1_mapmsg.c:746-749` (`m->timerQ12 -= (int32_t)(dt*4096.0)`, floor 0) | **VERBATIM** |
| M1c | Finish at `mapMsgTimer == Q12(0)` (both paths); `~J2` VoiceStream chains WITHOUT stop/fire | `sh1_mapmsg.c:805` gate, `:827-865` chain + `mapmsg_j2_scan`/`chainIdle` | **VERBATIM** |
| M1d | dt source = the hblank ladder (68 Q12/vblank, min 1 vb/tick on the EventCallback path) | `sh1_dms.c:13579-13593` `sh1_dms_cutscene_tick_dt` (verbatim ladder + V_BLANKS_MAX) + `sh1_dms_cutscene_step_dt` (`:13629-13673`, measured per-step vb 1-4 through the ladder) | **VERBATIM** |
| M2a | Stream length = `audioLength + 32` VBlanks, PAL ×5/6 | `sh1_audio.c:6196-6204` (`len` from the row's `engineTicks` else `60*frames/rate`; `g_dlgStreamLeft = len + 32`) — no PAL path (USA corpus only) | **VERBATIM (NTSC)** |
| M2b | Stopwatch = raw VBlank counter, expiry only at pool idle, re-zeroed at EnableAudio | `sh1_audio.c:6313-6343` (`g_dlgStreamLeft -= dt*60.0`, blocked while `g_xaStopTicks/g_xaLoadTicks > 0` — the pool-idle law; W187-CLK anchor at the EnableAudio edge) | **VERBATIM** (dt×60 vs 59.94 = 0.1 %, below one tick of resolution) |
| M2c | 8-state load walk; audible start at EnableAudio (`SdSetSerialAttr(0,0,1)`) | `sh1_audio.c:6358-6389` (`g_xaLoadTicks = 8`; the staged key-on at the `g_xaLoadTicks==0` edge, W207) | **VERBATIM** |
| M2d | Auto-stop at expiry queues the stop walk | `sh1_audio.c:6391-6399` | **VERBATIM** |
| M3a | Page-Finish fires `audioCmds[u8 cursor]++` incl. read-past | `sh1_dms.c:7237-7260` (`sem_audio_at` + `sem_fire_next`, read-past window) | **VERBATIM** |
| M3b | Stop task (SD_Call(19)) is the 4-state per-tick fade machine, −24/tick | `sh1_audio.c:6221-6266` (arm) + `:6400-6442` (the machine: FadeOut/Mute/PauseDisc/Cleanup) | **VERBATIM** |
| M3c | Fire = task 2 then task 1; old stream REPLACED; old line audible (fading) through the stop+load walk | `sh1_audio.c:6018-6027` (`xa_stop_supersede` → `dlg_playing_end(-1)` = **playing=0 NOW**) + `:6146-6153` (the arm) | **DIVERGED** — see BUG-1 |
| M4 | Message blocks the step; msg+timer+wait in ONE tick; no in-tick re-dispatch while live; XA-load hold (`map_msg.c:122-139`) | `sh1_dms.c:11845-12043` (the (a) gate; W136-T2) + `sh1_mapmsg.c:722-736` (the hold block, W181-S2) + `sh1_audio.c:6298-6307` (the check ladder, W166) | **VERBATIM** |
| M5 | Floor clamp+return; `+= Q12_MULT_PRECISE(dt, rate)`; cap with clampToEnd/autoAdvance; per-row law flags | `sh1_dms.c:6932-6973` (`sh1_dms_tab_row_step`) + `:7072-7084` (`sem_timer_after_advance`, post-advance preview) + the generated `k_dmsTabRowLaws` | **VERBATIM** |
| M6 | XA decode + 75-sector LBA + zigzag resample | `sh1_audio.c:4081-4174` (`xa_raw_decode`, constants line-cited) | **VERBATIM** (per A4 §5.5 audit; not re-derived here) |

---

## CONFIRMED BUGS

### BUG-1 (DIVERGED, audible) — the fire's supersede cuts the OLD line's tail to zero at the fire tick

Engine: at a page-Finish the stop task (2) and play task (1) queue; `Sd_XaAudioStop` fades
the old line −24/tick (84→60→36→12→0, ~4+ ticks, `sd_call.c:1094-1103`) and the new line
only becomes audible at the load walk's `EnableAudio` (stop-walk S ticks + 8 states,
`sd_call.c:970`). The old line is **audible (fading) for the whole S+8-tick window** after
the page flip.

Port — `PoC/src/sh1_audio.c:6018-6027`:

```c
static void xa_stop_supersede(void) {
    if (g_xaStopping)
        xa_stop_machine_complete();
    dlg_playing_end(-1);          /* every playing dialogue voice: playing = 0 NOW */
    g_xaKeyonVoice = -1;
}
```

and `dlg_playing_end` (`:5993-6007`) hard-clears `v->playing` (ADSR key_off only if armed;
XA voices ride the serial input, so effectively an instant cut). The new line then starts
at the EnableAudio edge — i.e. **S+8 ticks (~0.2-0.4 s at the 1-vb rung) of silence where
the engine still plays the old line's tail, on every chained page**. Over a 10-15-page
cutscene this is seconds of clipped dialogue = the cumulative "voices skip ahead"
symptom. False-positive check: this is a *documented* W122/W153-A "synchronous collapse"
(the comment at `:6009-6017` says the old line "ends NOW"), i.e. a deliberate divergence
— but its audible effect (early silence + early next line) is exactly half of the owner's
sentence, and it is NOT covered by any open PR I could inspect (see Open Questions).
Proposed fix (decomp cites `sd_call.c:828-844`, `:1088-1142`, `:958-978`): in
`xa_stop_supersede`, instead of `dlg_playing_end(-1)`, arm the stop machine against the
old voice (the same `xa_stop_walk_ticks` fade the standalone `SD_Call(19)` path already
runs) and let the machine's Mute state land before/near the new line's EnableAudio edge;
keep `g_xaKeyonVoice` staged as now. The exclusivity guard (no DAC saturation) is
preserved by the gain fade itself (84→…→0) rather than playing=0.

### BUG-2 (design-doc claim NOT wired) — the "page gate clamped to the XA payload's decoded length" (W134-A2 / CUTSCENE_LOADER_DESIGN.md §6 item 9) has no effect on the page gate

`sh1_audio_dialogue_xa_length` (`sh1_audio.c:4285-4290`, "the message-page gate's own law")
has **no caller on any page-gate path**: exhaustive grep of `PoC/src` shows its only
consumer is `sh1_audio.c:4630` (a corpus-scan info path) plus the test
`tools/tests/sfx_dispatch_test.py:600`. `sh1_mapmsg.c` and `sh1_dms.c` never call it; the
page gate is the extracted `~J` seconds alone (`sh1_mapmsg.c:411-425`).

Decomp side: the engine also gates on the authored `~J` seconds (M1) — so the *engine-law
port* is verbatim; what is missing is the **safety clamp the project's own design doc
mandates** ("the page gate clamped to the XA payload's decoded length — the
voiceline-skip fix", CUTSCENE_LOADER_DESIGN.md:203-207) against an extraction that
under-reports `~J` vs the rip's real payload (the A4 §6.3-B root cause: "an ~J-extraction
that under-reports the seconds will cut lines early"). False-positive check: the page
timer's engine fidelity is correct; this is a missing mitigation, and the design doc + A4
§6.3 verdict ("the second: clamp the page gate to the payload's true length") both say it
should exist. Proposed fix: at message INIT (`sh1_dms.c:11865+`), for each page with a
registered payload, clamp the `~J` seconds up to
`sh1_audio_dialogue_xa_length(audioCmds[i])` (decomp authority for the clamp intent:
`Sd_XaAudioLengthGet`, `sd_call.c:846-850`, returns `audioLength + 32` — the engine's own
line-length oracle); leave data-only lines on the `~J` seconds (0.0 return = keep).

### BUG-3 (DIVERGED, minor) — the W134-A9 chain bound silently CLAMPS instead of erroring, but the crash family is fixed

Context only (not the timing block, but it is the "bug out" half): `sh1_mapmsg.c:641-662`
`set_chain` now bounds at `MAPMSG_CHAIN_MAX` (64) with a WARN clamp — the 11 corpus rows
with 10-15 pages fit (max 63 successors), so the A4 root-cause-A overflow is genuinely
closed; the clamp is dead code for the shipped corpus. No action needed; recorded so the
next auditor does not re-open it.

---

## RULED-OUT SUSPECTS (with evidence)

1. **"The stream clock runs 2x fast / off-by-N" (candidate 2) — REFUTED.** The port's
   countdown is `dt*60.0` VBlanks per tick (`sh1_audio.c:6342`) on the same ladder dt the
   engine's `g_DeltaTime` produces (`game_main.c:292` = `Q12_MULT(vCount,1063)`; 263
   hblanks/vblank ⇒ 68 Q12 per 1-vblank tick, port twin `sh1_dms.c:13579-13584`). The
   +32 tail (`sh1_audio.c:6201`) and the pool-idle/EnableAudio anchoring (`:6336-6343`)
   match `sd_call.c:935/:971-972/:1785-1797`. No per-frame-vs-per-VSync doubling exists:
   both sides advance once per MainLoop/walk tick.
2. **"The DMS clock runs fast (dt scaling, Q12 rate)" (candidate 5) — REFUTED.** The port's
   timer advance is the verbatim ladder (`sh1_dms.c:6948-6962` = `Event_CutsceneTimer-
   Advance.h:20-42` incl. the floor-clamp RETURN), with the per-row law flags
   (`k_dmsTabRowLaws`) and the per-step measured cadence (`sh1_dms.c:13595-13673`,
   1-4 vblanks through the engine's own `V_BLANKS_MAX` cap). A "sped up" wall-clock
   impression is the engine's own load-following grid (a 1-vb tick is 1/60 s), not a
   port error.
3. **"The page gate approximates the duration" (candidate 1) — REFUTED as an engine-law
   divergence.** The port's page timer IS the `~J` seconds (M1a-M1c verbatim). The
   residual risk is the extraction/payload mismatch, which is BUG-2's domain.
4. **"Message gate double-ticks / steals timer ticks" (candidate 4) — REFUTED.**
   `sh1_dms.c:11845-12043` runs msg+timer+wait in one tick with the W136-T2 no-re-dispatch
   law, and `sh1_mapmsg.c:722-736` ports the `map_msg.c:122-139` XA-load hold; the
   standing gates `msg_concurrency_test.py` / `mapmsg_xa_hold_test.py` /
   `w197_amuse1_pagehold_test.py` cover it (not re-run this session — see Open Questions).
5. **One-stream exclusivity / DAC saturation — REFUTED as current.** The supersede guard
   (`sh1_audio.c:6068`) ends any prior line before the staged key-on; the W123 double-fire
   family is suppressed (`semCov`), per A4 §6.3-C.
6. **`chain[8]` overflow crash — CLOSED** (see BUG-3): the bound is 64, corpus max 63.

---

## OPEN QUESTIONS

1. **The open PRs could not be diffed here** — `git fetch origin` for the #1131/#1129/#1005
   branches produced nothing in this sandbox (no network/refs). Coverage was assessed only
   against their titles: #1131 (player timer boots NO_VALUE; the 9 load-wait drivers'
   early DMS feed window) and #1129 (handMin in-tick re-dispatch) are **DMS-clock/step
   laws, not the page/ XA-stream clocks audited here** — neither would fix BUG-1 or
   BUG-2; #1005 (stale W195 "the mapmsg 30-TICK answer law") overlaps M1's tick-grid law
   and should be re-checked against this report's `g_DeltaTime` ladder finding (the page
   countdown runs on the 1-vblank minimum grid, ~60 Hz, NOT a flat 30 Hz — the port's
   per-step cadence already encodes this); #1166 (CC11 expression law) is out of block.
2. **The extractor's `~J` seconds vs the rip's payload lengths were not numerically
   diffed** (would need `tools/driver_semantics.json` pages × `sh1_audio_dialogue_xa_length`
   per audioCmd id) — the exact cut-ahead seconds per cutscene are unmeasured; BUG-2's
   clamp is the mitigation either way.
3. **The XA test battery was not executed this session** (`xa_stream_clock_test.py`,
   `mapmsg_xa_hold_test.py`, `w197_*`, `mapmsg_chain_bound_test.py`) — no built `./fog_poc`
   binary was confirmed present; run them before acting on BUG-1.
4. PAL `×5/6` (`sd_call.c:937-939`) has no port twin — USA-only corpus, documented.
