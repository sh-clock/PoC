# W134 / A5 — THE CUTSCENE CAMERA PIPELINE (the "camera angles are also incorrect!" bug report)

Scope: the engine's (decomp = ground truth, compiles 1:1) camera behavior during cutscenes — the per-tick
pipeline, the shot-cut law, the projection/zoom/angle laws, the entry/exit mode switch, and the specials
(LIM_UP far-watch, the border camera / ev_cam_rate, the door rail, "shake") — then the comparison with the
PoC port (`/home/z/my-project/PoC`) and the divergence classes that can make **all** cutscene angles wrong.

Engine paths cited as `src/bodyprog/...` under `/home/z/my-project/silent-hill-decomp`.
PoC paths cited as `src/...` under `/home/z/my-project/PoC`.

---

## 1. THE PER-TICK PIPELINE (verbatim)

### 1.0 The tick order (who runs what, when)

`GameState_InGame_Update` (`src/bodyprog/events/game_sys_states.c:71-189`) — one 30 Hz game tick:

```c
    // Run system state.
    if (g_SysWork.sysState == SysState_Gameplay)
    {
        g_SysWork.isMsgStringSet = false;
        g_SysStateFuncs[SysState_Gameplay]();
    }
    else
    {
        g_DeltaTime = Q12(0.0f);
        g_SysStateFuncs[g_SysWork.sysState]();            // <-- (A) the map event driver runs HERE
        ...
    }
    ...
    Screen_CutsceneCameraStateUpdate();                    // <-- (B) the border / ev_cam_rate / border zoom
    Bgm_Update(false);
    ...
    if (!(g_SysWork.bgmStatusFlags & BgmStatusFlag_Pause)) // <-- the pause gate freezes B+C+D
    {
        World_NearbyPlayerCollisionTriggersGet();
        vcMoveAndSetCamera(false, false, false, false, false, false, false, false); // <-- (C)
        ...
        Player_Update(player, FS_BUFFER_0, g_SysWork.playerBoneCoords);
        ...
        WorldGfx_Draw(1);
    }
```
(cite: `game_sys_states.c:110-130`, `:142`, `:148-188`)

(A) The map cutscene driver is dispatched by `SysState_EventCallback_Update` (`game_sys_states.c:805-814`):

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

**Order within one tick: driver (sets camera targets + projection) → border update (may override the
projection) → vcMoveAndSetCamera → vcExecCamera → the view matrix → the render.**

### 1.1 The driver's DMS camera feed (the canonical form, 43 sites)

`src/maps/map0_s00/map0_s00_2.c:226-233` (the opening cutscene; identical pattern in all 43 DMS drivers):

```c
    // Control player and camera.
    if (g_Cutscene_Timer >= Q12(0.0f))
    {
        Dms_CharacterTransformGet(&PLAYER_CHARA().position, &PLAYER_CHARA().rotation, "HERO", g_Cutscene_Timer, (s_DmsHeader*)FS_BUFFER_16);
        vcChangeProjectionValue(Dms_CameraTargetsGet(&g_CameraPositionTarget, &g_CameraLookAtTarget, NULL, g_Cutscene_Timer, (s_DmsHeader*)FS_BUFFER_16));
        vcUserCamTarget(&g_CameraPositionTarget, NULL, true);
        vcUserWatchTarget(&g_CameraLookAtTarget, NULL, true);
    }
```

43 verbatim instances of this block (one per DMS cutscene): map0_s00_2.c:230, map0_s01_events.c:468/756/854,
map1_s01.c:1016, map1_s03.c:1581, map2_s01_2.c:513, map3_s00_2.c:459, map3_s02_2.c:379, map3_s04_2.c:480,
map3_s06_2.c:394, map4_s01_2.c:659/781/1093/1281, map4_s04_2.c:436/658, map4_s05.c:483, map5_s01.c:1046,
map5_s02_2.c:838, map5_s03_2.c:594, map6_s00.c:367, map6_s01_2.c:593/856, map6_s02_2.c:598,
map6_s04_2.c:2004/2127/2410/2706/3207/3396, map7_s00_2.c:339, map7_s01_2.c:391/562/1752,
map7_s02_2.c:525/697/1584/2251/2838, map7_s03_3.c:5236.

**Where the interpolation of position/lookAt happens: inside `Dms_CameraTargetsGet`, BEFORE the targets are
set** (not in vcExecCamera, not in the driver). `src/bodyprog/chara/dms.c:145-182`:

```c
q19_12 Dms_CameraTargetsGet(VECTOR3* posTarget, VECTOR3* lookAtTarget, q3_12* unusedAngle, q19_12 time,
                            const s_DmsHeader* dmsHdr) // 0x8008CE1C
{
    ...
    camEntry = &dmsHdr->cameraEntry;

    // Interpolate current keyframe.
    Dms_KeyframeInterpGet(&prevKeyframeIdx, &nextKeyframeIdx, &alpha, time, camEntry, dmsHdr);
    camProjDist = Dms_CameraKeyframeLerp(&activeCamKeyframe, &camEntry->keyframes.camera[prevKeyframeIdx],
                                         &camEntry->keyframes.camera[nextKeyframeIdx],
                                         alpha);

    // Set position target.
    posTarget->vx = Q8_TO_Q12(activeCamKeyframe.positionTarget.vx + dmsHdr->origin.vx);
    posTarget->vy = Q8_TO_Q12(activeCamKeyframe.positionTarget.vy + dmsHdr->origin.vy);
    posTarget->vz = Q8_TO_Q12(activeCamKeyframe.positionTarget.vz + dmsHdr->origin.vz);

    // Set look-at target.
    lookAtTarget->vx = Q8_TO_Q12(activeCamKeyframe.lookAtTarget.vx + dmsHdr->origin.vx);
    lookAtTarget->vy = Q8_TO_Q12(activeCamKeyframe.lookAtTarget.vy + dmsHdr->origin.vy);
    lookAtTarget->vz = Q8_TO_Q12(activeCamKeyframe.lookAtTarget.vz + dmsHdr->origin.vz);
    ...
    return camProjDist;
}
```

Notes on the math: the lerp runs in the raw keyframe space (Q7.8, `s_DmsKeyframeCamera.positionTarget` is
`SVECTOR3` Q7.8, `include/bodyprog/formats/dms.h:11-18`), the DMS `origin` (Q23.8, `formats/dms.h:24`) is added
**at raw Q8** and only then shifted to Q19.12. The per-axis lerp (`dms.c:199-218`):

```c
q19_12 Dms_CameraKeyframeLerp(s_DmsKeyframeCamera* result,
                              const s_DmsKeyframeCamera* prevKeyframe, const s_DmsKeyframeCamera* nextKeyframe,
                              q19_12 alpha) // 0x8008CFEC
{
    // Set position target.
    result->positionTarget.vx = prevKeyframe->positionTarget.vx + Q12_MULT_PRECISE(nextKeyframe->positionTarget.vx - prevKeyframe->positionTarget.vx, alpha);
    result->positionTarget.vy = prevKeyframe->positionTarget.vy + Q12_MULT_PRECISE(nextKeyframe->positionTarget.vy - prevKeyframe->positionTarget.vy, alpha);
    result->positionTarget.vz = prevKeyframe->positionTarget.vz + Q12_MULT_PRECISE(nextKeyframe->positionTarget.vz - prevKeyframe->positionTarget.vz, alpha);

    // Set look-at target.
    result->lookAtTarget.vx = prevKeyframe->lookAtTarget.vx + Q12_MULT_PRECISE(nextKeyframe->lookAtTarget.vx - prevKeyframe->lookAtTarget.vx, alpha);
    ... (vy, vz same)

    // Set unused angle and projection distance.
    result->unusedAngle        = Dms_AngleLerp(prevKeyframe->unusedAngle, nextKeyframe->unusedAngle, alpha);
    result->projectionDistance = prevKeyframe->projectionDistance + Q12_MULT_PRECISE(nextKeyframe->projectionDistance - prevKeyframe->projectionDistance, alpha);

    return result->projectionDistance;
}
```

**The interpolation fraction** comes from `Dms_KeyframeInterpGet` (`dms.c:220-254`) — `alpha` is exactly
`Q12_FRACT(time)` of the Q19.12 playback-frame counter:

```c
    // Define playback frames and set interpolation alpha.
    switch (Dms_SegmentStateGet(time, dmsHdr))
    {
        case DmsSegmentState_Interpolating:
            prevFrameIdx = FP_FROM(time, Q12_SHIFT);
            nextFrameIdx = prevFrameIdx + 1;
            *alpha       = Q12_FRACT(time);
            break;

        case DmsSegmentState_SingleFrame:
            prevFrameIdx = FP_FROM(time, Q12_SHIFT);
            nextFrameIdx = prevFrameIdx;
            *alpha       = Q12(0.0f);
            break;

        case DmsSegmentState_Ending:
            prevFrameIdx = FP_FROM(time, Q12_SHIFT) - 1;
            nextFrameIdx = prevFrameIdx + 1;
            *alpha       = Q12_FRACT(time) + Q12(1.0f);
            break;
    }

    // Set previous and next keyframe indices.
    *prevKeyframeIdx = Dms_KeyframeIdxGet(prevFrameIdx, camEntry);
    *nextKeyframeIdx = Dms_KeyframeIdxGet(nextFrameIdx, camEntry);
```

`Dms_KeyframeIdxGet` (`dms.c:285-318`) maps playback frames through the entry's `holdRanges` (a hold freezes
the keyframe; frames after a hold shift the index down by the hold's length), clamped to
`[0, keyframeCount-1]`. `Dms_SegmentStateGet` (`dms.c:256-283`) returns `Ending` when the integer frame equals
a segment's last frame (`frameCount > 1`) and `SingleFrame` for a 1-frame segment.

The **timer** that produces `time` is the driver's `Event_CutsceneTimerAdvance`
(`include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43`) — Q12 DMS-frames advanced at
`*timer += Q12_MULT_PRECISE(g_DeltaTime, rate)` (rate in DMS-frames per second, e.g. the opening's 10/8/4 —
`map0_s00_2.c:142/154/162`):

```c
    // Increment timer.
    *timer += Q12_MULT_PRECISE(g_DeltaTime, rate);
```

### 1.2 The target setters (warp=true)

`vcUserCamTarget` / `vcUserWatchTarget` (`src/bodyprog/view/vc_main.c:200-220` / `:178-198`):

```c
void vcUserCamTarget(VECTOR3* cam_tgt_pos, VC_CAM_MV_PARAM* cam_prm_p, bool warp_cam_f) // 0x80080CBC
{
    // Set flags.
    vcWork.flags = (vcWork.flags & ~(VC_USER_CAM_F | VC_WARP_CAM_F)) | VC_USER_CAM_F;
    if (warp_cam_f)
    {
        vcWork.flags |= VC_WARP_CAM_F;
    }

    // Set target position.
    vcWork.cam_tgt_pos = *cam_tgt_pos;

    if (cam_prm_p == NULL)
    {
        vcWork.user_cam_mv_prm = cam_mv_prm_user;
    }
    else
    {
        vcWork.user_cam_mv_prm = *cam_prm_p;
    }
}

void vcUserWatchTarget(VECTOR3* watch_tgt_pos, VC_WATCH_MV_PARAM* watch_prm_p, bool warp_watch_f) // 0x80080C2C
{
    vcWork.flags = (vcWork.flags & ~(VC_USER_WATCH_F | VC_VISIBLE_CHARA_F)) | VC_USER_WATCH_F;

    if (warp_watch_f)
    {
        vcWork.flags |= VC_WARP_WATCH_F;
    }

    vcWork.watch_tgt_pos   = *watch_tgt_pos;
    vcWork.watch_tgt_ang_z = Q12_ANGLE(0.0f);        // <-- roll is ZEROED for user watch

    if (watch_prm_p == NULL)
    {
        vcWork.user_watch_mv_prm = deflt_watch_mv_prm;
    }
    else
    {
        vcWork.user_watch_mv_prm = *watch_prm_p;
    }
}
```

The default params (`vc_main.c:31-52`): `deflt_watch_mv_prm = {1.2, 2.2, 0.22, 0.7}`,
`cam_mv_prm_user = {10, 3, 6, 2}` (accel_xz, accel_y, max_spd_xz, max_spd_y).

### 1.3 `vcExecCamera` — the per-tick camera tick (verbatim, `vc_main.c:292-363`)

```c
s32 vcExecCamera(void) // 0x80080FBC
{
    ...
    sv_old_cam_pos     = vcWork.cam_pos;
    sv_old_cam_mat_ang = vcWork.cam_mat_ang;

    if (!vcWork.view_cam_active_f)
    {
        return VC_MV_CHASE;
    }

    vcSetAllNpcDeadTimer();
    SetGeomScreen(vcWork.geom_screen_dist);                                  // <-- the projection, ONCE per tick
    vcPreSetDataInVC_WORK(&vcWork, vcWork.vc_road_ary_list);                 // screen half-angles, road scan

    warp_f           = vcSetCurNearRoadInVC_WORK(&vcWork);                   // the map road (still computed!)
    cur_rd_flags     = vcWork.cur_near_road.road_p->flags;
    cur_rd_area_size = vcWork.cur_near_road.road_p->area_size_type;
    cur_cam_mv_type  = vcRetCurCamMvType(&vcWork);

    far_watch_rate     = vcRetFarWatchRate(...);
    self_view_eff_rate = vcRetSelfViewEffectRate(...);

    if (!(vcWork.flags & (VC_USER_CAM_F | VC_USER_WATCH_F)))                  // <-- THE CUTSCENE GATE
    {
        vcSetFlagsByCamMvType(cur_cam_mv_type, far_watch_rate, warp_f);
    }

    if (vcWork.flags & VC_WARP_CAM_TGT_F)
    {
        vcWork.old_cam_excl_area_r = NO_VALUE;
    }

    vcGetUseWatchAndCamMvParam(&watch_mv_prm_p, &cam_mv_prm_p, self_view_eff_rate, &vcWork);

    if (!(vcWork.flags & VC_USER_CAM_F))                                     // <-- auto camera target SKIPPED
    {
        vcAutoRenewalCamTgtPos(&vcWork, cur_cam_mv_type, cam_mv_prm_p, (s32)cur_rd_flags, cur_rd_area_size, far_watch_rate);
    }

    vcRenewalCamData(&vcWork, cam_mv_prm_p);                                 // <-- ALWAYS runs (warp or spring)

    if (!(vcWork.flags & VC_USER_WATCH_F))                                    // <-- auto watch SKIPPED (and LIM_UP with it)
    {
        vcAutoRenewalWatchTgtPosAndAngZ(&vcWork, cur_cam_mv_type, cur_rd_area_size,
                                        far_watch_rate, self_view_eff_rate);
        if ((vcWork.cur_near_road.road_p->flags & VC_RD_LIM_UP_FAR_VIEW_F) &&
            (vcWork.cur_near_road.road_p->cam_mv_type == VC_MV_CHASE || cur_cam_mv_type == VC_MV_SELF_VIEW))
        {
            vcAdjustWatchYLimitHighWhenFarView(&vcWork.watch_tgt_pos, &vcWork.cam_pos, vcWork.geom_screen_dist);
        }
    }

    vcRenewalCamMatAng(&vcWork, watch_mv_prm_p, cur_cam_mv_type,
                       vcWork.flags & VC_VISIBLE_CHARA_F);
    vcSetDataToVwSystem(&vcWork, cur_cam_mv_type);

    vcWork.through_door_activate_init_f = false;
    vcWork.flags                     &= ~(VC_WARP_CAM_F | VC_WARP_WATCH_F | VC_WARP_CAM_TGT_F);  // warp flags are ONE-SHOT

    return vcRetSmoothCamMvF(&sv_old_cam_pos, &vcWork.cam_pos, &sv_old_cam_mat_ang, &vcWork.cam_mat_ang);
}
```

**Does the DMS camera path apply the spring or warp directly?** — With `warp=true` passed **every tick**
(the driver calls the setters every tick), `VC_WARP_CAM_F|VC_WARP_WATCH_F` are re-armed every tick (they were
cleared at the end of the previous `vcExecCamera`, line 360). The warp branches then hard-glue the camera:

`vcRenewalCamData` warp branch (`vc_main.c:2560-2573`):

```c
    if (w_p->flags & VC_WARP_CAM_F)
    {
        w_p->cam_mv_ang_y = ratan2(w_p->cam_tgt_pos.vx - w_p->cam_pos.vx, w_p->cam_tgt_pos.vz - w_p->cam_pos.vz);
        w_p->cam_pos      = w_p->cam_tgt_pos;      // <-- position = DMS target EXACTLY
        w_p->cam_velo.vx  = Q12(0.0f);
        w_p->cam_velo.vy  = Q12(0.0f);
        w_p->cam_velo.vz  = Q12(0.0f);
        return;
    }
```

`vcRenewalCamMatAng` warp branch (`vc_main.c:2592-2635`, the watch part):

```c
    vcMakeNewBaseCamAng(&new_base_cam_ang, cam_mv_type, w_p);   // user watch => (0,0,0), see below
    ...
    vcMakeOfsCamTgtAng(&ofs_tgt_ang, &new_base_matT, w_p);     // angle cam->watch target (roll = watch_tgt_ang_z = 0)
    ...
    if (w_p->flags & VC_WARP_WATCH_F)
    {
        w_p->ofs_cam_ang        = ofs_tgt_ang;                 // <-- angle snapped EXACTLY
        w_p->ofs_cam_ang_spd.vx = Q12(0.0f);
        w_p->ofs_cam_ang_spd.vy = Q12(0.0f);
        w_p->ofs_cam_ang_spd.vz = Q12(0.0f);
    }
    else
    {
        vcAdjCamOfsAngByOfsAngSpd(...);                          // the angle spring (NOT used on the DMS path)
    }

    vcMakeCamMatAndCamAngByBaseAngAndOfsAng(&w_p->cam_mat_ang, &w_p->cam_mat,
                                            &new_base_cam_ang, &w_p->ofs_cam_ang, &w_p->cam_pos);
```

and `vcMakeNewBaseCamAng` (`vc_main.c:2670-2675`) zeroes the base rotation under user watch:

```c
    if (w_p->flags & VC_USER_WATCH_F)
    {
        new_base_ang->vx = Q12_ANGLE(0.0f);
        new_base_ang->vy = Q12_ANGLE(0.0f);
        new_base_ang->vz = Q12_ANGLE(0.0f);
    }
```

So the DMS camera's final view matrix = pure "position → look-at" (pitch/yaw from the cam→lookAt vector,
**roll = 0** — `vcMakeOfsCamTgtAng` writes `ofs_tgt_ang->vz = w_p->watch_tgt_ang_z`, `vc_main.c:2774`, which
`vcUserWatchTarget` reset to 0). `vcSetDataToVwSystem` (`vc_main.c:2888-2932`) pushes
`vcWork.cam_mat` to the view system:

```c
    else
    {
        vwSetViewInfoDirectMatrix(NULL, &w_p->cam_mat);
    }
```

`vcMoveAndSetCamera` (`src/bodyprog/view/vc_util.c:85-172`) then calls `vwSetViewInfo()` (line 171) which
computes the world-screen matrix consumed by the renderer (`vbSetRefView`/`vbSetWorldScreenMatrix`,
`src/bodyprog/view/vw_calc.c:282-329`, → `GsWSMATRIX`).

**Summary paragraph (the pipeline):** every 30 Hz tick the map driver samples the DMS camera track at the
Q12 playback-frame timer (`Dms_CameraTargetsGet`: keyframe lerp in Q7.8 + DMS origin, alpha = the timer's
Q12 fraction, holdRanges applied), writes the position/lookAt into globals, calls
`vcChangeProjectionValue(lerped projectionDistance)` and then `vcUserCamTarget`/`vcUserWatchTarget` with
**warp=true**; the border tick may override the projection (§3); `vcExecCamera` calls
`SetGeomScreen(vcWork.geom_screen_dist)`, skips every auto-camera branch (gated on
`VC_USER_CAM_F|VC_USER_WATCH_F`), hard-glues `cam_pos = cam_tgt_pos` and the aim angle to the lookAt
direction (roll 0), builds `cam_mat`, and pushes it to the view system — the **spring/lag machinery never
runs on the DMS path** (it only runs for the rare `warp=false` scripted cameras, §2).

---

## 2. THE SHOT-CUT / WARP LAW

* **The `warp=true` flag** in `vcUserCamTarget`/`vcUserWatchTarget` sets `VC_WARP_CAM_F`/`VC_WARP_WATCH_F`.
  These flags are consumed once (the warp branches above) and cleared at the end of
  `vcExecCamera` (`vc_main.c:360`). Because the DMS drivers call the setters **every tick with warp=true**,
  the camera is re-glued to the DMS target every tick: **a shot cut in the DMS data (a discrete jump
  between keyframes/segments/holdRanges) is an INSTANT HARD CUT** — no blend, no fade, no smoothing.
* **There is no camera fade and no black-frame logic inside the camera system.** Black frames between shots
  are driver-scripted screen fades (2D overlays): `Event_ScreenFadeCmd(ScreenFadeCmd_Start, true, 0, ...)` →
  `Screen_FadeStart` → the TILE overlay of `src/bodyprog/screen/fade.c:50-151` (drawn at OT bucket 5,
  `fade.c:148-150`); the camera keeps ticking underneath. The letterbox border is the analogous 2D overlay
  (`cutscene_border.c`), which DOES touch the camera (§3).
* **Census (all map drivers):** 43/43 DMS-feed blocks pass `warp=true` (42 literal `true` + 1 variable —
  `map7_s03_3.c:4377-4378` `func_800E14DC(..., bool warpCamera)` for the ending camera). The
  `Event_CameraPositionSet`/`Event_CameraLookAtSet` wrappers (`src/bodyprog/events/events_util.c:582-713`):
  PositionSet 97 × `true`, 5 × `false`, 4 × variable (`warpCam`, `g_WarpCamera`, `g_WarpCamera0`,
  `!g_WarpCamera`); LookAtSet 94 × `true`, 14 × `false`, 3 × variable. So **the engine's law is
  warp-on-every-tick; the ~19 `false` sites are deliberate scripted camera MOVES** (blends with custom
  accel/max-speed — e.g. `map0_s00_2.c:1097-1101` passes accelY=3.0, warp=false; the whole of
  `map1_s02.c`'s camera script), not DMS shots.
* **The `warpCamera` variable form** (`map7_s03_3.c:4361-4383`): warp on the condition CHANGE + an IMMEDIATE
  `vcExecCamera()` **inside the driver** (the same pattern at `map1_s06.c:633`, `map6_s02_2.c:106-109` —
  `warp = (cond != D_800D3C84); ... if (warp) vcExecCamera();`) — a driver-level trick to land the snap
  within the driver tick regardless of the pause gate:

```c
    if (isCamUpdated)
    {
        vcUserCamTarget(&camTargetPos, NULL, warpCamera);
        vcUserWatchTarget(&camLookAtTargetPos, NULL, warpCamera);

        if (warpCamera)
        {
            vcExecCamera();
        }
    }
    else
    {
        vcReturnPreAutoCamWork(false);
    }
```

* **The `Ending` state quirk** (`dms.c:244-248`): at a segment's last frame the alpha is
  `Q12_FRACT(time) + Q12(1.0f)` — alpha can reach 2.0, i.e. the lerp EXTRAPOLATES one keyframe-step past the
  last keyframe (the drivers' `MIN(timer+..., cap)` clamps usually prevent sampling there; the extrapolation
  is verbatim engine behavior and the decomp keeps it).

---

## 3. THE PROJECTION / ZOOM / ANGLE LAWS

### 3.1 The per-tick projection

`vcChangeProjectionValue` (`vc_main.c:222-225`):

```c
void vcChangeProjectionValue(q3_12 scr_y) // 0x80080D5C
{
    vcWork.geom_screen_dist = scr_y;
}
```

`vcExecCamera` applies it once per tick: `SetGeomScreen(vcWork.geom_screen_dist)` (`vc_main.c:314`). The
DMS feed's return value — the lerped `s_DmsKeyframeCamera.projectionDistance` (a raw GTE screen distance,
`formats/dms.h:14`) — goes in verbatim. There is also an UNUSED helper `Dms_FovScaleGet`
(`dms.c:140-143`, `(96 * cos(fov/2)) / sin(fov/2)` — never called anywhere: dead code, a relic of an
FOV-scale design that shipped as raw `SetGeomScreen` values instead).

Default value: `SCREEN_GEOM_DIST = g_GameWork.gsScreenHeight` (NTSC) / `SCREEN_HEIGHT` = 240 (PAL) —
`include/bodyprog/screen/data.h:43-50`; `gsScreenHeight = !isInterlaced ? FRAMEBUFFER_HEIGHT_PROGRESSIVE :
FRAMEBUFFER_HEIGHT_INTERLACED` (`src/bodyprog/screen/draw.c:35`), and normal gameplay boots
`Screen_Init(SCREEN_WIDTH, false)` (`src/bodyprog/sys/game_main.c:81`) → **224** (NTSC). PAL uses the fixed
240. So the default NTSC projection distance = 224 → vertical FOV = 2·atan(112/224) = 53.1301°.

### 3.2 The border camera law (the 224→377 zoom + the ev_cam_rate consumer)

`Screen_CutsceneCameraStateUpdate` (`src/bodyprog/screen/cutscene_border.c:80-183`), called every tick at
`game_sys_states.c:142` (after the driver):

```c
    vcSetEvCamRate(g_Screen_BlackBorderShade);                       // :120 — the ev_cam_rate feed

    if (g_SysWork.bgmStatusFlags & BgmStatusFlag_Pause)               // :122-125 — paused ticks skip the rest
    {
        return;
    }
    ... (the FadeIn/ForceShow/Shown/FadeOut state machine steps g_Screen_BlackBorderShade by
         g_DeltaTime per second, draws the letterbox POLY_G4s) ...

    if (!(g_SysWork.sysFlags & SysFlag_CutsceneActive))              // :179 — THE FLAG GATE
    {
        vcChangeProjectionValue(SCREEN_GEOM_DIST + Q12_MULT(377 - SCREEN_GEOM_DIST, g_Screen_BlackBorderShade));  // :181
    }
```

**The engine's own constants: `SCREEN_GEOM_DIST` (224 NTSC / 240 PAL runtime) → 377** (hardcoded), blended by
the letterbox shade (0..1, 1 s ramps). Zoom direction: larger projection distance = narrower FOV — at full
shade the fov is 2·atan(112/377) = **33.1°** (vs 53.1° at 224).

**What triggers it:** the letterbox border being drawn while `SysFlag_CutsceneActive` is NOT set. The flag is
set only by `Event_ScreenFadeCmd(..., ScreenFadeType_CutsceneBorders=3, ...)` (`events_util.c:251-254`)
or by explicit driver writes (19 map files do; e.g. `map0_s00_2.c:114`); **everything else — the
`ScreenBorders` (type 2) fades (31 sites in 15+ map files) and bare `CutsceneBorder_ForceShow()` calls
without the flag (map1_s02.c:607, map5_s01.c:695, map1_s05.c:116, map1_s06.c:94/335, map3_s05.c:675,
map4_s05.c:92/231, ...) — runs the zoom.** Because the border tick runs AFTER the driver in the same tick,
**in the no-flag cutscenes the border law OVERWRITES the DMS projectionDistance every tick**: the effective
projection there is `224 + (377-224)·shade`, NOT the DMS value. At full shade the DMS `projectionDistance`
is entirely discarded (zoom 377 / fov 33.1°). During the border fade-in/out the fov breathes 53.1°→33.1°.

Census of the entry fade type at cutscene start (fadeOut=true): type 0 (Black) = 24 sites, type 1 (White) =
2, **type 2 (ScreenBorders, no flag → zoom law active) = 31**, type 3 (CutsceneBorders, flag → zoom
suppressed, DMS projection stands) = 9.

**The `ev_cam_rate` consumer** (`vcMoveAndSetCamera`, `vc_util.c:132-142`):

```c
            hero_top_y    = hr_p->position.vy + Q12(-1.7f);
            hero_bottom_y = hr_p->position.vy + Q12_MULT(g_WorldGfxWork.vcCameraInternalInfo.ev_cam_rate, Q12(-0.5f));

            if (g_WorldGfxWork.vcCameraInternalInfo.ev_cam_rate > Q12(0.0f))
            {
                vcWorkSetFlags(VC_INHIBIT_FAR_WATCH_F, VC_NOFLAG);
            }
            else
            {
                vcWorkSetFlags(VC_NOFLAG, VC_INHIBIT_FAR_WATCH_F);
            }
```

i.e. the letterbox shade drops the subject's `chara_bottom_y` by up to 0.5 m (the auto watch anchor lowers)
and sets `VC_INHIBIT_FAR_WATCH_F`. **During a DMS cutscene this is inert** (user watch is active; far-watch
is already 0 under `VC_USER_WATCH_F`, `vcRetFarWatchRate` `vc_main.c:570-572`); it matters for the letterbox
during auto-camera play (e.g. room-entry ScreenBorders fades).

### 3.3 The angle law (up vector / roll / fov during cutscenes)

* **Roll**: always 0 on the DMS path — `vcUserWatchTarget` zeroes `watch_tgt_ang_z` (`vc_main.c:188`) and
  `vcMakeOfsCamTgtAng` copies it into the aim (`vc_main.c:2774`). The DMS `unusedAngle` field (the
  would-be roll, `formats/dms.h:13`) is **never consumed** — `Dms_CameraTargetsGet`'s callers pass `NULL`
  for it at all 43 sites.
* **Pitch/yaw**: from the cam→lookAt vector via the base(0)+ofs(angle) machinery with the warp snap —
  equivalent to a direct look-at. (`Vw_SetLookAtMatrix` `vw_main.c:39-63` is the same computation, roll 0 —
  used by item screens, not the DMS path.)
* **FOV/zoom**: `SetGeomScreen(geom_screen_dist)` per tick — the DMS `projectionDistance` (lerped) in
  flag-set cutscenes, the border blend (224→377) in no-flag letterbox cutscenes, `SCREEN_GEOM_DIST` (224)
  in gameplay. There is no focal-length unit beyond this raw GTE screen distance. Widescreen/letterbox: the
  letterbox is 2D bars (±96 inner vs ±112/113 framebuffer edges, `cutscene_border.c:21-24`) — geometry
  FOV unchanged by the bars themselves; the *visible* strip is ~192/224 lines, and the 377 zoom compensates
  by magnifying.
* The screen half-angles `scr_half_ang_wx/wy = ratan2(screenW/H, geom_screen_dist) >> 1` are recomputed
  every tick from the **current** projection (`vcPreSetDataInVC_WORK`, `vc_main.c:823-824`) — the
  in-screen character bias (`vcAdjCamOfsAngByCharaInScreen`) reads them; under user watch
  `VC_VISIBLE_CHARA_F` is cleared so the bias does not run (`vcRenewalCamMatAng(..., visible_chara_f)`
  with the flag clear).

---

## 4. THE MODE SWITCH (entry / exit)

**There is no explicit "cutscene camera mode" variable.** The gate is the `VC_USER_CAM_F | VC_USER_WATCH_F`
pair (`include/bodyprog/view/enums.h:34-35`):

* **ENTERING** (map fixed/road camera → DMS camera): the driver's state 0 freezes the player
  (`Player_ControlFreeze`), loads the DMS (`Fs_QueueStartRead(FILE_ANIM_*_DMS, FS_BUFFER_*)` +
  `Dms_HeaderFixOffsets`), chooses the presentation (border force-show / fade types above), then sets
  `g_Cutscene_Timer = 0` (e.g. `map0_s00_2.c:132`). The FIRST tick with `timer >= 0` runs the DMS feed
  block: `vcUserCamTarget(vcam, NULL, true)` sets `VC_USER_CAM_F|VC_WARP_CAM_F` → on that tick
  `vcExecCamera` skips all auto branches and `cam_pos = cam_tgt_pos` **snaps from the map camera straight
  to the DMS row-0 camera** — no blend from the map camera. The angle snaps likewise. (The engine does NOT
  call `vcSetFirstCamWork` at cutscene start — the first warp tick does the whole job.)
* The map road camera keeps being evaluated every tick even during the cutscene (`vcSetCurNearRoadInVC_WORK`
  etc. at `vc_main.c:317-320`) but its outputs are gated off by the user flags.
* **EXITING** (DMS → map camera): the driver's default step calls
  `vcReturnPreAutoCamWork(true)` (`map0_s00_2.c:218`, `map5_s01.c:1028`, ...) —
  `vc_main.c:259-270`:

```c
void vcReturnPreAutoCamWork(bool warp_f) // 0x80080ED0
{
    // Set warp flags if warping.
    if (warp_f)
    {
        vcWork.flags |= VC_WARP_CAM_F | VC_WARP_WATCH_F | VC_WARP_CAM_TGT_F;
    }

    vcWork.flags         &= ~(VC_USER_CAM_F | VC_USER_WATCH_F);

    vcWork.geom_screen_dist = SCREEN_GEOM_DIST;      // <-- the projection resets to 224
}
```

  → the auto camera's next tick warps to the map road camera's ideal position (a SNAP back, not a blend;
  `map7_s03_3.c:4387` shows the non-warp variant `vcReturnPreAutoCamWork(false)` used when the ending
  camera should hand over smoothly). The letterbox retract rides the border fade-out; for no-flag cutscenes
  the border zoom blend (377→224) runs during the retract.
* **Timer gating**: the DMS feed block runs only while `g_Cutscene_Timer >= Q12(0.0f)`; at `NO_VALUE`
  (load gaps, pre-roll steps) the camera HOLDS the last set pose (the user flags stay armed; nothing moves
  them). Drivers additionally set `BgmStatusFlag_Pause` during load gaps (`map5_s01.c:726/733`), which
  freezes `vcMoveAndSetCamera` entirely those ticks (`game_sys_states.c:148`).

---

## 5. THE SPECIALS

### 5.1 Far-watch + LIM_UP (the `vcAdjustWatchYLimitHighWhenFarView` clamp)

Verbatim (`vc_main.c:1817-1833`):

```c
void vcAdjustWatchYLimitHighWhenFarView(VECTOR3* watch_pos, VECTOR3* cam_pos, q3_12 sy) // 0x800835E0
{
    q3_12  max_cam_ang_x;
    q19_12 dist;
    q3_12  cam_ang_x;

    max_cam_ang_x = ratan2(cam_pos->vy + Q12(5.0f), Q12(13.0f)) - ratan2(g_GameWork.gsScreenHeight / 2, sy);
    dist          = vwRet3DLength(watch_pos->vx - cam_pos->vx, 0, watch_pos->vz - cam_pos->vz);
    cam_ang_x     = ratan2(-watch_pos->vy + cam_pos->vy, dist);

    if (cam_ang_x > max_cam_ang_x)
    {
        // TODO: What Q format?
        s32 ofs_y     = Q4((FP_FROM(dist, Q4_SHIFT) * Math_Sin(max_cam_ang_x)) / Math_Cos(max_cam_ang_x));
        watch_pos->vy = cam_pos->vy - ofs_y;
    }
}
```

Gate (`vc_main.c:344-352`): runs ONLY in the auto-watch branch (`!(flags & VC_USER_WATCH_F)`), and only when
the current road has `VC_RD_LIM_UP_FAR_VIEW_F` AND (`road->cam_mv_type == VC_MV_CHASE` or the effective
type is `VC_MV_SELF_VIEW`). **So during DMS cutscenes the LIM_UP clamp never runs.** It is a gameplay
auto-camera law (used by the W133/W120 port notes for the settled road cameras). The far-watch target
itself is `vcMakeFarWatchTgtPos` (`vc_main.c:1695-1786`) — also gated off under user watch
(`vcRetFarWatchRate` returns 0 under `VC_USER_WATCH_F|VC_INHIBIT_FAR_WATCH_F`, `vc_main.c:570-572`).

### 5.2 The border camera (ev_cam_rate consumer)

Covered in §3.2: `vcSetEvCamRate(g_Screen_BlackBorderShade)` every border tick (`cutscene_border.c:120`);
the consumer in `vcMoveAndSetCamera` (`vc_util.c:132-142`) drops `hero_bottom_y` by `0.5·rate` and toggles
`VC_INHIBIT_FAR_WATCH_F`. Inert during DMS cutscenes; live during gameplay letterbox fades.

### 5.3 The through-door rail camera data

The rail is NOT file data — it is captured from the player at map boot: `SysState_LoadArea_Update` arms
`SysFlag_SetCameraRail` from `g_MapEventData->setCameraRail` (`game_sys_states.c:646-653`), and
`vcSetCameraUseWarp` (`vc_util.c:33-56`) passes it into `vcSetFirstCamWork(..., use_through_door_cam_f)`;
the rail start = the player's door pose (`rail_sta_pos.vy = chara_grnd_y - Q12(1.95f)`,
`rail_ang_y = chara_eye_ang_y`, `vc_main.c:844-851`). The rail camera law itself:
`vcMakeIdealCamPosForThroughDoorCam` (`vc_main.c:2026-2096`, per-map offsets for ER2/HP/HU), end conditions
`vcRetThroughDoorCamEndF` (`vc_main.c:518-559`: dist > 2.3, or > 0.5 m with a > 70° heading offset, or
enemy close after 1.2 s). **A map auto-camera feature, not a cutscene path**: `vcRetCurCamMvType` (`vc_main.c:467-475`) consults the
rail regardless of the user flags (it may even retire it via `VC_TDSC_END`), but the rail's camera effect
only materializes inside `vcAutoRenewalCamTgtPos`/`vcSetFlagsByCamMvType` — both gated off during
cutscenes by `VC_USER_CAM_F`.

### 5.4 Camera shake during cutscenes

**There is none in the camera system.** The only per-tick camera noise is `vcCamMatNoise`
(`vc_main.c:2934-2942`), applied ONLY in `vcSetDataToVwSystem`'s `VC_MV_SELF_VIEW` branch
(`vc_main.c:2906-2927`) — the extra-view first-person wobble. Any "earthquake"/impact shake seen in
cutscenes is baked into the DMS camera keyframes themselves (position/lookAt jitter rows) or carried by the
DualShock (`vibration.c`); no vc hook exists for it.

### 5.5 Fades interacting with the camera path

* The black/white fade (`Screen_FadeUpdate`, `fade.c:50-151`) is a pure 2D TILE overlay — **zero camera
  interaction**. The driver scripts it around timer jumps (shot changes) — that is the "black frames between
  shots" law.
* The CutsceneBorders/ScreenBorders fade drives the letterbox → the border camera law (§3.2) and the
  ev_cam_rate consumer (§5.2). `Event_ScreenFadeCmd` (`events_util.c:215-298`) maps the fade types to
  `CutsceneBorder_FadeInStart`/`FadeOutStart`/`ForceShow` and sets `SysFlag_CutsceneActive` only for type 3.
* The special `Vc_SetLookAtMatFromBoneCoord` path (a bone-driven view pinned to a scripted position — 5
  sites: `map1_s03.c:1532`, `map4_s05.c:420`, `map5_s01.c:889` (the UFO look-up shot),
  `map6_s01_2.c:791`, `map6_s02_2.c:494`; plus `Vc_UpdateLookAtPointSetAlt` at `map7_s02_2.c:2082`):
  `vc_main.c:149-162` builds `vcWork.lookAtMat` from the head-bone world matrix + a scripted camPos, and
  `vcSetDataToVwSystem` pushes it directly (`vc_main.c:2901-2905`) — bypassing the whole base/ofs angle
  path for those shots.
* The between-rooms load screen also uses the user camera (not a cutscene, but the same wiring):
  `GameBoot_LoadScreen_PlayerRun` (`game_boot/load_screen.c:59-100`) sets
  `vcUserWatchTarget(&camLookAt, NULL, true)` + `vcUserCamTarget(&camLookAt, NULL, true)` and calls
  `vcMoveAndSetCamera(true, ...)` per tick.

---

## 6. PoC DIVERGENCES (the "wrong camera angles" root-cause list)

The PoC's cutscene camera code: `src/sh1_vcam.c` (the verbatim vc system port — `vc_exec_camera` at
`sh1_vcam.c:2176-2215`, `vcam_user_cam_target`/`vcam_user_watch_target` at `:2955-2977`,
`vcam_cutscene_boot`/`vcam_cutscene_tick` at `:2987-3014`, `sh1_vcam_change_projection_value` at
`:2307-2309`), `src/sh1_dms.c` (`dms_camera_targets_get` at `:650-665` — a faithful port of the
keyframe/holdRange/Ending/alpha law; `sh1_dms_player_apply` at `:3361-3373` — the DEFAULT camera compose),
`src/sh1_playback_selfview.c:538-580` (the cutscene tick), `src/sh1_raster.c:1655-1726` (the border tick)
+ `:1885-1889`, `src/sh1_preview.c:155-187` (the render pose).

The PoC's **default** path (`sh1_dms_player_apply`) is hard-glue: eye = DMS pos, target = DMS lookAt,
`fovDeg = 2*atan(112/projDist)` (`sh1_dms.c:3370-3372`), orientation = a direct look-at quat
(`sh1_preview.c:168-172` `clk_engine_lookat_quat(ovr->eye, ovr->target)`, roll 0) — **equivalent to the
engine's per-tick warp path** (position exact, angle exact, roll 0). The DMS lerp/timer laws are faithful.
The divergences that remain — each able to produce "wrong angles in ALL cutscenes":

**D1 (CRITICAL, class "the border camera law is not wired to the cutscene fov")** — the engine's
no-flag border cutscenes run the projection zoom 224→377 EVERY tick, overriding the DMS
`projectionDistance` (§3.2; order proof `game_sys_states.c:119→:142→:151` + `vc_main.c:314`). The PoC:
(a) the `--cutscene` boot ALWAYS force-shows the letterbox AND force-sets the flag —
`sh1_cutscene_border_force_show()` (`sh1_raster.c:1885-1889`) does `CutsceneBorder_ForceShow();
g_SysWork_sysFlags_CutsceneActive = 1;` — so the no-flag branch (`sh1_raster.c:1718-1721`, which IS
ported verbatim) never fires during cutscenes, while the engine's flag is set by only 19/43 map files
(31 ScreenBorders entry-fade sites + the bare ForceShow sites run the zoom); (b) even when the PoC computes
`g_Cut_ProjDistNoFlag` and writes it via `sh1_vcam_change_projection_value` into `vc_work.geom_screen_dist`
(`sh1_vcam.c:2307-2309`), **the default cutscene render path never reads `vc_work.geom_screen_dist`** —
`sh1_dms_player_apply` sets `ovr->fovDeg` from the DMS proj only, and `playback_current_pose` uses
`cp.fovDeg = ovr->fovDeg` (`sh1_preview.c:172`); `vcam_pose_from_matrix` even hardcodes
`cp.fovDeg = 53.1301f` (`sh1_vcam.c:2434`) with the caller overriding it. Net effect: for every no-flag
letterbox cutscene the PoC renders at the DMS `projectionDistance` fov (e.g. OPEN.DMS's 205 → 57.3°) where
the engine renders at 377 (33.1°) — a ~1.68× zoom mismatch; during border fade in/out the engine's fov
breathes 53.1°↔33.1° while the PoC's is static. This is exactly the class the W133 record claims closed
("the border camera law APPLIED ... now WRITES vcWork.geom_screen_dist" — WORKLOG.md:14870) — the write
landed but the cutscene fov consumer never reads it; only the `--vcam` road-camera mode consumes it.

**D2 (the letterbox is unconditional)** — `sh1_main.c:557` (`sh1_cutscene_border_force_show()`) force-shows
the border on every `--cutscene` boot, replicating only the opening's case-0 form (`map0_s00_2.c:111-114`).
Engine cutscenes that never letterbox (24 black-fade entries, 2 white) get bars they shouldn't have; combined
with D1 the visible framing diverges for them too.

**D3 (warp semantics on the opt-in dynamics mode)** — the engine re-arms `warp=true` EVERY tick (all 43
driver sites; the flags are one-shot per `vcExecCamera`, `vc_main.c:360`). The PoC's
`--cutscene-dynamics` warps only the FIRST tick (`s_cutDynWarp = 0; /* warp on the FIRST tick only */`,
`sh1_playback_selfview.c:552-558`) and then feeds the DMS targets through the spring
(`cam_mv_prm_user {10, 3, 6, 2}`) — a moving DMS shot renders LAGGING the track instead of glued to it.
The comment at `sh1_vcam.c:2938-2950` documents this as the "Event_CameraPosSet form" — but that form is
the engine's *scripted-blend* family (~19 `warp=false` sites), NOT the DMS family (43/43 `warp=true`).
The DEFAULT apply path is hard-glue, so this affects only the opt-in mode.

**D4 (the UFO3 world shift is missing)** — the engine's UFO driver shifts BOTH the actor and the camera
targets by −20 m X after the DMS get (`map5_s01.c:1044-1049`:

```c
        PLAYER_CHARA().position.vx -= Q12(20.0f);
        vcChangeProjectionValue(Dms_CameraTargetsGet(...));
        g_Cutscene_CameraPositionTarget.vx -= Q12(20.0f);
        g_Cutscene_CameraLookAtTarget.vx -= Q12(20.0f);
```

). The PoC has no per-driver camera-shift anywhere (`sh1_dms.c` shift-free; the W122 driver-semantics
schema — `tools/driver_semantics.json` — has no camera field at all) → the whole UFO3 cutscene's camera and
actor sit +20 m off in X.

**D5 (driver-scripted cameras are not replayed)** — the engine drivers set cameras through
`Event_CameraPositionSet`/`Event_CameraLookAtSet` (97/94 warp=true sites) and direct
`vcUserCamTarget`/`vcUserWatchTarget` (42 sites) — including the PRE-DMS entry shot (e.g. the UFO driver's
case-0 camera at `map5_s01.c:711-712`, which is the active camera while `g_Cutscene_Timer == NO_VALUE`)
and entire non-DMS scripted cutscenes (`map1_s02.c`'s camera script). The PoC's driver-semantics walk
carries messages/timers/fades/waits/spawns/sfx/steps — **no camera rows** — so those shots are simply
missing; the PoC's boot pose is the first DMS keyframe (`vcam_cutscene_boot(camTgt)`,
`sh1_playback_selfview.c:548-549`) instead of the driver's scripted entry camera, and any DMS-less
scripted cutscene has no camera source at all.

**D6 (the bone-camera specials are not ported)** — the 5 `Vc_SetLookAtMatFromBoneCoord` shots
(`map1_s03.c:1532`, `map4_s05.c:420`, `map5_s01.c:889`, `map6_s01_2.c:791`, `map6_s02_2.c:494`) — the
head-bone-driven view pinned at a scripted position — have no PoC counterpart in the cutscene player
(`vc_set_data_to_vw_system` has the `updateLookAtMat` plumbing but nothing arms it during cutscenes).
Those shots render from the last DMS/user camera instead.

**D7 (the exit/restore law is absent)** — the engine's cutscene end = `vcReturnPreAutoCamWork(true)`:
clear the user flags, re-arm all three warp flags (the auto camera SNAPS to the map road camera's ideal
position on the first post-cutscene tick), reset `geom_screen_dist = SCREEN_GEOM_DIST`
(`vc_main.c:259-270`; e.g. `map0_s00_2.c:218`). The PoC's `vcam_cutscene_end()` (`sh1_vcam.c:3017`)
only clears the booted flag — no warp re-arm, no projection reset, no return-to-map-camera (the PoC session
is cutscene-only, so the map camera handoff is never rendered — but the projection reset is a real gap for
any session that continues past the cutscene).

**D8 (minor) — the boot's first-cam form** — `vcam_cutscene_boot` calls
`vc_set_first_cam_work(camPosQ12, 0, 0)` (`sh1_vcam.c:2987-2993`) with eye angle 0 and no rail flag,
where the engine's map-load form is `vcSetCameraUseWarp` (`vc_util.c:33-56`: radius 1.5 behind, height
1.7, `SysFlag_SetCameraRail` arm). Cosmetic (the first warp tick overwrites it) but it is not the engine's
cutscene-entry form — the engine does not call `vcSetFirstCamWork` at cutscene start at all.

**D9 (minor) — the paused-tick freeze** — the engine freezes the camera AND the border/fade updates on
`BgmStatusFlag_Pause` ticks (`game_sys_states.c:148`, `cutscene_border.c:122-125`); the PoC ticks the
border/fade on every `dt > 0` (`sh1_playback_selfview.c:496-505`). Timing-level divergence in the shade ramp
relative to the camera ticks.

**Faithful elements worth stating (so the fix list stays targeted):** the DMS lerp (Q7.8 lerp + origin at
raw Q8 + the s16 stores + the Ending extrapolation, `sh1_dms.c:632-665`), the timer law
(`Event_CutsceneTimerAdvance` verbatim in `sh1_dms_tab_row_step`, `sh1_dms.c:2111-2152`), the roll-0
look-at orientation, the default hard-glue apply, the border state machine itself
(`sh1_raster.c:1655-1726`), and the LIM_UP runtime port (`sh1_vcam.c:2206-2208` + the
`vc_adjust_watch_y_limit_high_when_far_view` at `:1890`) — all match the engine (LIM_UP is auto-camera
only and correctly inert during cutscenes on both sides).

**Divergence count: 9 classes (2 critical-for-fov: D1/D2; 2 per-shot/track: D3/D4; 2 missing-path:
D5/D6; 3 minor: D7/D8/D9).**

---

## 7. OPEN QUESTIONS

1. **D1 quantification**: exact per-cutscene list of which of the 44 DMS files' drivers run the no-flag
   border (the ScreenBorders-entry census is 31 sites but some are room-entry fades, not cutscenes) — a
   per-driver "flag set at entry: yes/no" table would let the port apply the zoom exactly where the engine
   does. The flag can ALSO change mid-cutscene (fadeType-3 fades at later steps — e.g. map5_s01.c:859's
   type-3 fade inside the UFO DMS driver, whose case 0 (line 829-831) shows no border at all, while the
   SAME map's func_800EBF70 (line 695/697) does `CutsceneBorder_ForceShow()` + a type-2 fade with NO flag
   anywhere — that cutscene runs entirely under the zoom law). Needs a per-step walk to be exact.
2. **Ending-state extrapolation reachability**: which shipped DMS timers actually sample a segment end with
   a fractional timer (alpha ∈ (1,2]) — the drivers' MIN() caps suggest never; if never, the PoC's W81-a3
   s16-wrap note and the engine's extrapolation are both dead code paths (verify with a data sweep).
3. **D5's full census**: how many engine cutscene shots are pure `Event_CameraPositionSet` script (no DMS
   feed that tick) — the map1_s02-style drivers are fully scripted; a camera-rows extension of the W122
   driver-semantics walk is the natural port fix (needs the decomp's per-case camera params).
4. **PAL projection law**: PAL's `SCREEN_GEOM_DIST` is the constant 240 (`data.h:47`); the 377 blend and
   the LIM_UP `ratan2(gsScreenHeight/2, sy)` use `gsScreenHeight` — the PAL variant of the border zoom and
   clamp were not checked against a PAL DMS corpus (the PoC is NTSC-224-only today).
5. `vcWork.watch_pos_y` (`Vc_LookAtPositionYSet/Get`, `vc_main.c:113-121`) feeds
   `vcMakeFarWatchTgtPos`'s `CameraAnchor_Camera` branch — which drivers call `Vc_LookAtPositionYSet`
   (map7_s03's `Vc_LookAtPositionYGet` at `:4367` is one) — a small far-watch sub-law worth a follow-up
   census if any cutscene uses user watch + far-watch anchors (none found in the DMS path; all user watch).
