# W178 / C7 — THE CUTSCENE CAMERA + DISPLAY PATH (audit findings)

Scope: the DMS camera/actor sampling laws, the per-tick cutscene camera pipeline,
warp/spring semantics, the border projection zoom, scripted/bone cameras, roll,
and the camdat layer's interaction. Repos: PoC `/home/z/my-project/repos/PoC`
(main), ground truth `/home/z/my-project/repos/silent-hill-decomp` ("decomp").
Method: decomp first (verbatim excerpts below), then the port line-by-line.
WORKLOG waves already grepped first: W133 (border write), W134-A6 (border fov
consumer D1, per-tick warp D3, exit restore D7, letterbox class D2), W135-A2
(camSet rows D5, bone cams D6, camShift D4), W155 (per-source warp), W167
(hero rot offset), W175 (playback loop re-audit). Everything below re-verified
against the decomp sources, not the docs.

STATUS: COMPLETE (all five deliverables covered; no step-limit truncation).

---

## A. GROUND TRUTH (verbatim excerpts, decomp)

### A.1 The DMS data + sampling laws — `src/bodyprog/chara/dms.c`

Structs (`include/bodyprog/formats/dms.h`): `s_DmsKeyframeCamera`
{positionTarget SVECTOR3 Q7.8, lookAtTarget SVECTOR3 Q7.8, unusedAngle q3_12,
projectionDistance q3_12}, `s_DmsKeyframeCharacter` {position Q7.8, rotation
Q3.12}; `s_DmsHoldRange` {startFrameIdx,endFrameIdx,keyframeIdx s16};
`s_DmsSegment` {startFrameIdx, frameCount s16}; `s_DmsHeader` with `origin`
VECTOR3 Q23.8. **SVECTOR3 is s16 fields** (`include/decomp/types.h:55-60`) —
every lerp result is stored through s16 (wrap on overflow; port law below).

`Dms_CameraTargetsGet` (dms.c:145-182, 0x8008CE1C):
```c
Dms_KeyframeInterpGet(&prevKeyframeIdx, &nextKeyframeIdx, &alpha, time, camEntry, dmsHdr);
camProjDist = Dms_CameraKeyframeLerp(&activeCamKeyframe,
                                     &camEntry->keyframes.camera[prevKeyframeIdx],
                                     &camEntry->keyframes.camera[nextKeyframeIdx], alpha);
posTarget->vx = Q8_TO_Q12(activeCamKeyframe.positionTarget.vx + dmsHdr->origin.vx);  // origin added at RAW Q8, then <<4
...
return camProjDist;   // = lerped projectionDistance → vcChangeProjectionValue
```
`Dms_CameraKeyframeLerp` (dms.c:199-218): per-axis
`prev + Q12_MULT_PRECISE(next - prev, alpha)` for positionTarget and
lookAtTarget; `unusedAngle = Dms_AngleLerp(prev, next, alpha)`;
`projectionDistance = prev + Q12_MULT_PRECISE(next - prev, alpha)`; returns
projectionDistance.

`Dms_KeyframeInterpGet` (dms.c:220-254):
```c
switch (Dms_SegmentStateGet(time, dmsHdr)) {
case DmsSegmentState_Interpolating: prevFrameIdx = FP_FROM(time, Q12_SHIFT); nextFrameIdx = prevFrameIdx+1; *alpha = Q12_FRACT(time); break;
case DmsSegmentState_SingleFrame:   prevFrameIdx = FP_FROM(time, Q12_SHIFT); nextFrameIdx = prevFrameIdx;   *alpha = Q12(0.0f);  break;
case DmsSegmentState_Ending:        prevFrameIdx = FP_FROM(time, Q12_SHIFT)-1; nextFrameIdx = prevFrameIdx+1; *alpha = Q12_FRACT(time) + Q12(1.0f); break; }
*prevKeyframeIdx = Dms_KeyframeIdxGet(prevFrameIdx, camEntry);
*nextKeyframeIdx = Dms_KeyframeIdxGet(nextFrameIdx, camEntry);
```
`Dms_SegmentStateGet` (dms.c:256-283): `Ending` iff
`frameIdx == (seg->startFrameIdx + seg->frameCount) - 1 && frameCount > 1`,
`SingleFrame` for the same test with frameCount==1, else `Interpolating`.
**The Ending-state extrapolation alpha ∈ [1,2] at each segment's last frame is
REACHABLE AND ROUTINE**: the drivers advance the timer by
`MIN(timer + Q12_MULT_PRECISE(g_DeltaTime, rate), stepEnd)` (e.g.
map0_s00_2.c:142), so the timer sweeps FRACTIONAL values through the last
playback frame of every segment — at floor(timer)==lastFrame with a fraction,
alpha = 1+fract extrapolates one keyframe-step past the segment's final row.
(The A5 doc open-Q2's "MIN caps suggest never" is wrong; both sides implement
the law anyway.)

`Dms_KeyframeIdxGet` (dms.c:285-318): holdRanges — `frameIdx < start → break`;
`frameIdx <= end → keyframeIdx = range->keyframeIdx` (freeze); else
`keyframeIdx -= end - start` (compress). **Line 316 — the past-last-row CLAMP:
`clampedKeyframeIdx = CLAMP(keyframeIdx, 0, entry->keyframeCount - 1);`**
the track holds the final row forever; the cutscene's end is the DRIVER's
terminator (timer NO_VALUE / state advance), not the data's.

`Dms_AngleLerp` (dms.c:320-323):
```c
return Q12_ANGLE_NORM_S((q19_12)Q12_MULT_PRECISE(Q12_ANGLE_NORM_S(angleTo - angleFrom), alpha) + angleFrom);
```
Macros (`include/bodyprog/math/fixed_point.h`): `Q12_MULT_PRECISE` = 64-bit
`((s64)(a)*(s64)(b))>>12` (:196-197); `Q12_MULT` = 32-bit (:177); `Q12_FRACT`
= `&0xFFF` (:415); `Q8_TO_Q12` = `<<4` (:359); `FP_FROM` = `>>shift` (:39);
`Q12_ANGLE_NORM_S` = `((angle<<20)>>20)` (:489-490) = sign-extend 12-bit.

Character side: `Dms_CharacterTransformGet` (:54-77, name → zero TRS +
`Text_Debug_PositionSet(50,90)`/"doesn't exist in dms." when absent),
`Dms_CharacterGetIdxByName` (:79-93, `strncmp(name, entry->name, 4)`),
`Dms_CharacterTransformGetByIdx` (:95-123), `Dms_CharacterKeyframeInterpolate`
(:125-138, positions Q12_MULT_PRECISE, rotations Dms_AngleLerp). Unused/dead:
`Dms_FovScaleGet` (:140-143, `(96*cos(f/2))/sin(f/2)` — never called),
`Dms_RotationsCompare` (:184-197), `Dms_SegmentGet` (:49-52).

### A.2 The per-tick pipeline (tick order)

`GameState_InGame_Update` (`src/bodyprog/events/game_sys_states.c:71-189`):
- :118-119 `g_SysStateFuncs[g_SysWork.sysState]()` — **(A) the driver runs
  first** (SysState_EventCallback → `g_MapOverlayHdr.mapEventFuncs[param]()`;
  during cutscenes `g_DeltaTime = g_DeltaTimeCpy` is restored, vc_util's
  SysState_EventCallback_Update).
- :142 `Screen_CutsceneCameraStateUpdate()` — **(B) the border tick** (may
  override the projection).
- :148-151 `if (!(bgmStatusFlags & BgmStatusFlag_Pause)) { …
  vcMoveAndSetCamera(false,…); }` — **(C) the camera exec** (vc_util.c:149 →
  `vcExecCamera()`), skipped on pause-flag ticks (load gaps).

The driver's feed block (the canonical form, **41 sites** — census below):
`src/maps/map0_s00/map0_s00_2.c:227-233`:
```c
if (g_Cutscene_Timer >= Q12(0.0f))
{
    Dms_CharacterTransformGet(&PLAYER_CHARA().position, &PLAYER_CHARA().rotation, "HERO", g_Cutscene_Timer, (s_DmsHeader*)FS_BUFFER_16);
    vcChangeProjectionValue(Dms_CameraTargetsGet(&g_CameraPositionTarget, &g_CameraLookAtTarget, NULL, g_Cutscene_Timer, (s_DmsHeader*)FS_BUFFER_16));
    vcUserCamTarget(&g_CameraPositionTarget, NULL, true);      // warp=true EVERY tick
    vcUserWatchTarget(&g_CameraLookAtTarget, NULL, true);      // warp=true EVERY tick
}
```
Ending's shared form `Map_CutsceneObjectsUpdate` (map7_s03_3.c:5187-5254): the
11 `g_Cutscene_Update*` chara reads + the same
`vcChangeProjectionValue(Dms_CameraTargetsGet(...))` + warp setters
(:5236-5238) + the LIGHT/"L_INT" Dms_CharacterTransformGet pair (:5241-5244)
feeding `g_SysWork.lightRotation` (ratan2 of L_INT-LIGHT). Special feed
forms: map0_s01_events.c:854 passes time `0` (the pre-roll frame); map3_s02_2.c:379
uses `D_800D1FEC` + local targets; map5_s01.c:1042-1052 (UFO3) shifts
`PLAYER_CHARA().position.vx -= Q12(20.0f)` BEFORE the get, then
`g_Cutscene_CameraPositionTarget.vx -= Q12(20.0f); g_Cutscene_CameraLookAtTarget.vx -= Q12(20.0f);`
after — the projection value is NOT shifted.

`vcUserCamTarget` (vc_main.c:200-220): clears `VC_USER_CAM_F|VC_WARP_CAM_F`,
sets VC_USER_CAM_F; `warp_cam_f` → `VC_WARP_CAM_F`; NULL prm installs
`cam_mv_prm_user {10,3,6,2}`. `vcUserWatchTarget` (:178-198): same for
`VC_USER_WATCH_F|VC_VISIBLE_CHARA_F` + `VC_WARP_WATCH_F`; **`watch_tgt_ang_z =
Q12_ANGLE(0.0f)`** (roll zeroed); NULL prm installs `deflt_watch_mv_prm
{1.2,2.2,0.22,0.7}` (:31-52). `vcChangeProjectionValue` (:222-225) =
`vcWork.geom_screen_dist = scr_y`.

`vcExecCamera` (vc_main.c:292-363): `SetGeomScreen(vcWork.geom_screen_dist)`
**once per tick at :314** (the ONE carrier — the driver's write first, the
border's override after, whatever STANDS renders); `if (!(flags &
(VC_USER_CAM_F|VC_USER_WATCH_F))) vcSetFlagsByCamMvType(...)` (:325) — **ALL
auto-camera flag branches skipped on the cutscene path**;
`if (!(flags & VC_USER_CAM_F)) vcAutoRenewalCamTgtPos(...)` (:337) skipped;
**`vcRenewalCamData` (:342) ALWAYS runs** — its warp branch (:2565-2573):
`cam_mv_ang_y = ratan2(tgt-pos); cam_pos = cam_tgt_pos; velo=0; return;`
(**hard-glue; the springs vwRenewalXZVelocityToTargetPos/vwRetNewVelocityToTargetVal
never run when warp re-armed**); `if (!(flags & VC_USER_WATCH_F))
vcAutoRenewalWatchTgtPosAndAngZ + LIM_UP` (:344-353) skipped — **LIM_UP never
runs during DMS cutscenes**; `vcRenewalCamMatAng` (:355): warp branch (:2620-
2626) `ofs_cam_ang = ofs_tgt_ang; ofs_cam_ang_spd = 0` (angle hard-glue; the
angle spring vcAdjCamOfsAngByOfsAngSpd does not run); `vcMakeNewBaseCamAng`
under VC_USER_WATCH_F → base = (0,0,0) (:2670-2675);
`vcMakeOfsCamTgtAng` sets `ofs_tgt_ang->vz = w_p->watch_tgt_ang_z` (:2774) = 0
→ **roll = 0 on the DMS path**; `vcSetDataToVwSystem` (:357, :2888-2932)
pushes in priority order: updateLookAtPoint → updateLookAtMat → VC_MV_SELF_VIEW
noise → `cam_mat`. Warp flags cleared at :360 (one-shot per exec — hence the
drivers' per-tick re-arm). Non-position systems still tick on the DMS path:
`vcPreSetDataInVC_WORK` (screen half-angles from the live projection, :823-824),
road scan, far-watch rate — all inert for aim under the user flags.

Exit: `vcReturnPreAutoCamWork(true)` (vc_main.c:259-270) — warp trio re-armed,
user flags cleared, `geom_screen_dist = SCREEN_GEOM_DIST` reset (the
projection restores 224). The non-warp variant exists (map7_s03_3.c:4387).

### A.3 The border projection zoom — `src/bodyprog/screen/cutscene_border.c`

`Screen_CutsceneCameraStateUpdate` (:80-183): `vcSetEvCamRate(g_Screen_BlackBorderShade)`
at :120 (BEFORE the BgmStatusFlag_Pause return :122-125 — ev_cam_rate is
written even on paused ticks); the FadeIn/FadingIn/ForceShow/FadeOutStart/
Shown/FadingOut state machine (shade ±Q12_MULT_FLOAT_PRECISE(g_DeltaTime,1.0),
1 s ramps, `Screen_BlackBorderDraw` colors `shade>>4`/`shade>>5` with the
forced 255 at full shade); after the AddPrims (:174-177) — **:179-182**:
```c
if (!(g_SysWork.sysFlags & SysFlag_CutsceneActive))
{
    vcChangeProjectionValue(SCREEN_GEOM_DIST + Q12_MULT(377 - SCREEN_GEOM_DIST, g_Screen_BlackBorderShade));
}
```
`SCREEN_GEOM_DIST = g_GameWork.gsScreenHeight` NTSC (data.h:43-50) = **224**
(240 PAL); **377 is a literal**; fov 2·atan(112/224)=**53.13°** →
2·atan(112/377)=**33.07°**. Applies when a border is drawn WITHOUT
SysFlag_CutsceneActive — the flag is set by the type-3 fade form
(events_util.c:249-254: type 2/3 both arm `CutsceneBorder_FadeInStart`, the
flag ONLY for type 3) and by explicit driver writes (map0_s00_2.c:114;
HIDDEN1's raw `|= 1<<3` map7_s02_2.c:1837 — the SAME flag, game.h:78).
Verified entries: OPEN = ForceShow + flag (map0_s00_2.c:111-114); NURSE2 = no
border at all (map7_s01_2.c:411-427, the type-0 reveal); CAFE2 = type-3 fade
→ FadeIn + flag (map0_s01_events.c:599-601). ev_cam_rate consumer
(vc_util.c:132-142): `hero_bottom_y = hr_p->position.vy +
Q12_MULT(ev_cam_rate, Q12(-0.5f))` + the `VC_INHIBIT_FAR_WATCH_F` set/clear —
**inert during DMS cutscenes** (user watch armed), live in gameplay letterbox.

### A.4 The scripted cameras, bone cameras, and CUTS

- `Event_CameraPositionSet` (events_util.c:582-646): pos (or pos+offset) →
  `vcUserCamTarget(&posTarget, &camMoveParams, warp)`; zero params inherit
  `cam_mv_prm_user` field-by-field. `Event_CameraLookAtSet` (:648-713): same
  for the watch side + `vcWorkSetFlags(VC_NOFLAG, VC_VISIBLE_CHARA_F)`
  (:711). **Census: 116 `Event_CameraPositionSet` text occurrences (1 def +
  115 calls) across 26 files** — the A5 doc's "97 warp=true / 5 false /
  4 variable" is the same family counted per-arg; LookAtSet analog ~94/14/3.
  **Instant shot CUTS = the warp=true rows** (e.g. map0_s00_2.c:419-431
  "Warp camera"); MOVES = warp=false rows with custom accel/max-speed
  (map0_s00_2.c:440-455, the Event_TweenLinear per-tick recompute;
  map1_s02's whole script). Case bodies RE-FIRE every tick the case is
  current (the switch state only advances on a wait/timer completion) —
  warp=true rows re-arm the hard-glue each tick; the tween/orbit/live-chara
  rows (e.g. `Event_CameraLookAtSet(&cherylChara.position, ...)`) re-evaluate
  their arguments each tick.
- **Bone cameras — exactly 5 sites** (`Vc_SetLookAtMatFromBoneCoord`,
  vc_main.c:149-162): map1_s03.c:1532 (UFO1, pinned Q12(-13.91,-11.5,22.11)),
  map4_s05.c:420, map5_s01.c:889 (the UFO look-up), map6_s01_2.c:791,
  map6_s02_2.c:494 — head bone world matrix × identity rotOffset (all 5 pass
  SVECTOR3_Zero), translation REPLACED by the pinned Q12→Q8 position;
  `updateLookAtMat` consumed one-shot by vcSetDataToVwSystem (:2901-2905),
  bypassing the base/ofs cam path that tick (the DMS/user targets still
  write; the VIEW is the bone mat).
- **The 6th special** — `Vc_UpdateLookAtPointSetAlt()` (map7_s02_2.c:2082,
  inside HIDDEN1's feed func_800DE1FC :1778-2084, one site total): arms
  `updateLookAtPoint` → `vwSetCoordRefAndEntou(&playerBoneCoords[HarryBone_
  Head], 0, -0.05, 0.3, 180°, 0, -0.2, 1.0)` (vc_main.c:2894-2900) — a
  **head-bone-follow view for the WHOLE HIDDEN1 cutscene** (that driver's
  feed has NO Dms_CameraTargetsGet and NO vcUser* — actor TRS + LIGHT only;
  it also halves `g_DeltaTime >>= 1` inside its feed, map7_s02_2.c:2066).
- The load screen uses the same user-camera wiring (load_screen.c:75-80 —
  a NON-DMS `vcUserCamTarget(&camLookAt, NULL, true)`).
- The boss-fight shared camera (map7_s03_3.c:4341-4388) takes a VARIABLE warp
  (`warpCamera`), and when warping calls **`vcExecCamera()` inside the
  driver** (:4380-4383) — a driver-internal double-exec so the snap lands
  even under the pause gate. Non-DMS (the fight camera), out of the 44-file
  replay set.
- DMS segment boundaries are NOT camera cuts by themselves — the DMS track is
  continuous across them except where the keyframe data jumps (a jump is an
  INSTANT hard cut because of the per-tick warp glue); the Ending-state
  extrapolation (A.1) actually eases OUT of each segment's last row.

### A.5 The camera census (re-counted, grep-exact)

- `Dms_CameraTargetsGet(` — **41 call sites** in src/maps (42 total text
  occurrences = 41 calls + 1 definition in dms.c). All 41 are wrapped in
  `vcChangeProjectionValue(...)` on the same line. The A5 doc §1.1 text says
  "43 verbatim instances" while its own enumerated list has 41.
- `vcUserCamTarget(&X, NULL, true);` — 43 text occurrences = 41 DMS feeds +
  load_screen.c:80 + map6_s04_2.c:1756 (the extraView first-person camera —
  NOT a cutscene). The "42 literal true + 1 variable" A5 census matches the
  41 + 1 + 1 composition; "43/43 DMS sites" as used in port comments
  over-counts the DMS family by 2.
- `Event_CameraPositionSet` calls: 115 (26 files). Bone cams: 5.
  `Vc_UpdateLookAtPointSetAlt`: 1.

---

## B. THE FULL PER-TICK PIPELINE (as the engine implements it)

1. **(A) driver tick** (game_sys_states.c:119): state machine case body —
   optional scripted camera rows (Event_CameraPositionSet/LookAtSet or direct
   vcUser*; re-fired every tick the case is current); then the post-switch
   DMS feed `if (g_Cutscene_Timer >= Q12(0.0f))`:
   Dms_CharacterTransformGet per actor (+ the UFO3 -20 m X shift on HERO
   before the get) → `vcChangeProjectionValue(Dms_CameraTargetsGet(...))`
   (the lerped projectionDistance lands in `vcWork.geom_screen_dist`) → the
   DMS camera targets possibly shifted → `vcUserCamTarget(pos, NULL, true)` +
   `vcUserWatchTarget(look, NULL, true)` (re-arm VC_USER_* + VC_WARP_*, roll
   target 0). The bone-camera case bodies arm `vcWork.updateLookAtMat`
   (and HIDDEN1 arms `updateLookAtPoint` every feed tick).
2. **(B) border tick** (:142): `vcSetEvCamRate(shade)`; the shade state
   machine; **if a border draws without SysFlag_CutsceneActive → the
   projection is OVERWRITTEN with `224 + Q12_MULT(377-224, shade)`**
   (discarding the DMS projectionDistance at full shade).
3. **(C) camera exec** (:151, pause-gated): `vcExecCamera` —
   SetGeomScreen(live geom_screen_dist); user-flag gates skip ALL
   auto-camera branches (flags, auto cam target, auto watch + LIM_UP);
   `vcRenewalCamData` warp-branch hard-glues `cam_pos = cam_tgt_pos`
   (springs never run while warp re-armed); `vcRenewalCamMatAng` warp-branch
   snaps the aim to the lookAt direction (base 0 + ofs from the Q8 delta via
   vwVectorToAngle), roll = watch_tgt_ang_z = 0; `vcSetDataToVwSystem` pushes
   lookAtMat (bone cams) / lookAtPoint (HIDDEN1) / cam_mat; warp flags
   cleared (one-shot). Net: **position = DMS target exactly, angle = lookAt
   exactly, roll 0, projection = DMS projDist or the border zoom — a DMS
   keyframe jump is an instant hard cut.**
4. Render reads the standing view matrix + GTE projection (no further camera
   logic). Exit: the driver's default step runs `vcReturnPreAutoCamWork(true)`
   (warp re-arm, user flags cleared, projection → 224) and the timer →
   NO_VALUE (feed off; the camera holds the last user targets until the
   flags clear).

The PoC's mirror (sh1_playback_selfview.c `playback_step`): walk step
(:556) → audio/anim rows → the projection feed gate (:606-611, only on feed
ticks) → border tick (:612-620) → [dynamics] `sh1_dms_camera_targets` + per-
source warp + `vcam_cutscene_tick` (targets + vc_exec_camera) with the live-
projection fov consumer (:743-762), or [default] `sh1_dms_player_apply` (the
hard-glue compose) + the same consumer (:778-792) → the bone-camera override
(:801-808). Order = the engine's (driver feed → border → consumer).

---

## C. FINDINGS (port divergences)

- **C-1 (MEDIUM, REMAIN — user-visible for `--cutscene HIDDEN1`): the
  updateLookAtPoint camera is not ported.** Engine: HIDDEN1's feed tail
  (map7_s02_2.c:2064-2083) has NO DMS camera and NO vcUser* — the view is
  `Vc_UpdateLookAtPointSetAlt()` (map7_s02_2.c:2082) → the head-bone
  `vwSetCoordRefAndEntou` compose (vc_main.c:2894-2900) for the whole
  cutscene. Port: the fnGroup is correctly marked no-feed
  (sh1_dms.c:7969-7970 — src 0 hold), so the camera FREEZES at the boot pose
  instead of following Harry's head; `vc_set_data_to_vw_system` documents the
  missing branch ("the port has no entou compose: the honest tail",
  sh1_vcam.c:2232-2233). HIDDEN1 is in the 44-file corpus (k_dmsRoom). Also
  camera-adjacent: that driver halves g_DeltaTime inside its feed
  (map7_s02_2.c:2066) — timer family, flag to the walk sections.
- **C-2 (LOW, REMAIN — scoped by this audit's data sweep): AMUSE1's
  scripted ORBIT camera is the only dynamic-row casualty.** Engine: case
  bodies re-fire every tick with re-evaluated arguments —
  `Event_TweenLinear` MOVES (map0_s00_2.c:440-455), live-chara targets
  (`Event_CameraLookAtSet(&cherylChara.position, ...)`, map0_s00_2.c:451),
  and AMUSE1's carousel orbit (map6_s04_2.c:2685-2698,
  `Event_CameraPositionSet(NULL, FP_FROM(Math_Sin(D_800ED5B6)*Q12(5.2f),
  Q12_SHIFT)+Q12(20.0f), ..., true)` + the LookAtSet twin, warp=true,
  guarded to steps 22-27, plus the orbiting light write :2693-2696). Port:
  `sem_cam_fire` latches CONSTANTS at step entry (sh1_dms.c:4028-4057 — its
  own comment proves idempotence only "for a CONSTANT row"); the generator
  marks the non-literals `dynamic=True` (gen_driver_semantics.py:1230-1233)
  and the embed FILTERS THEM OUT entirely (glb_dms_embed.py:515-520 "the
  dynamic Math_Sin rows stay JSON-only, the honest data" — not latched, so
  no degenerate zero camera). **Corpus sweep (tools/driver_semantics.json,
  this audit): camSets = 104 constant rows + exactly 2 dynamic rows — both
  AMUSE1's orbit pair (func_800E3244, step -2, warp=1).** The 104 constants
  latch correctly. The visible divergence window: the engine's orbit wins
  only on ticks where the feed does not overwrite it — the timer<=0 ticks
  of steps 22-27 (see C-8: at t=0 exactly this driver's feed is also gated
  off), where the port samples DMS frame 0 / holds instead of orbiting.
  (The non-DMS room-event dynamic cameras — CherylSpotted's tweens etc. —
  are outside the 44-DMS replay set by design, "the honest tail".)
- **C-8 (LOW, one tick, one driver): the feed-gate comparison variant.**
  The canonical feed gate is `if (g_Cutscene_Timer >= Q12(0.0f))`
  (map0_s00_2.c:227 and 33 more sites); variants exist (`>= 0` at
  map7_s02_2.c:2064 — the no-camera HIDDEN1 feed; local/case-scoped timers
  at map0_s01_events.c:854, map3_s02_2.c:379, map4_s01_2), and **exactly one
  driver gates with `>`: map6_s04_2.c:2700 (AMUSE1's func_800E3244)** — at
  timer==0 exactly the engine does NOT run the DMS feed (the scripted orbit
  owns that tick), while the port's uniform `timerQ12 >= 0` gate
  (sh1_dms.c:7970) feeds DMS frame 0. One tick, one driver; combined with
  C-2 it makes AMUSE1's t=0 tick the only feed-gate divergence in the
  corpus.
- **C-3 (LOW, census inaccuracy in comments/docs): "43/43 DMS sites" is
  wrong — there are 41.** A5_camera.md §1.1 says "43 verbatim instances"
  while enumerating 41 line numbers; WORKLOG W134-A6 ("the 43/43 DMS form")
  and port comments (sh1_vcam.c:3121-3122, sh1_playback_selfview.c:574,
  sh1_vcam.c:2457, :3201) repeat it. Functionally harmless (the per-tick
  warp=true law is right; 43 counts the 41 feeds + load_screen.c:80 +
  map6_s04_2.c:1756 extraView non-DMS sites). Suggest a comment/doc sweep.
- **C-4 (LOW, REMAIN — documented): the boot's first-cam form (A5 D8).**
  `vcam_cutscene_boot` calls `vc_set_first_cam_work(camPosQ12, 0, 0)`
  (sh1_vcam.c:3175-3181) where the engine calls NOTHING at cutscene start
  (the first warp tick snaps; the engine's map-load form is
  vcSetCameraUseWarp). Cosmetic — first warp tick overwrites. KNOWN-REMAIN.
- **C-5 (LOW, REMAIN — documented): the pause gate (A5 D9).** The engine
  freezes the border state machine + camera exec on BgmStatusFlag_Pause ticks
  and still runs vcSetEvCamRate; the port never pauses mid-cutscene
  (sh1_raster.c:1731-1732 documents; the standing values are identical
  anyway). KNOWN-REMAIN.
- **C-6 (INFO, stale doc number): WORKLOG:14870 (the W133 record) says the
  zoom narrows fov "53.1 -> 32.7 deg" — the correct 377 end value is 33.07°
  (the W134 record and the port code both say 33.1).** Worklog-only; the code
  constant (377, CUT_GEOM_DIST 224, sh1_raster.c:1615/:1803-1805) is right.
- **C-7 (ANSWERED by this audit's data sweep — no divergence in the
  corpus): the `semCamArmed == 3` both-latched gate and the single
  `semCamWarp` pair** (sh1_dms.c:7985, :4035/:4048) differ from the
  engine's independent setters (map0_s00_2.c:458-464 fires LookAtSet ONLY;
  warp args are per-call) — but the corpus sweep found **0 one-sided
  (fn,step) pairs and 0 mixed-warp pairs** across all 44 drivers (every
  step's camSet rows are pos+look pairs with one warp value), so the
  coarser port law never diverges on shipped data. It remains a latent
  approximation if future rows are authored one-sided.

---

## D. VERIFIED-CLEAN (decomp ↔ port, re-verified this wave)

1. **The DMS getters verbatim** — sh1_dms.c:534-549 (dms_keyframe_idx_get:
   hold freeze/compress + clamp [0,count-1]), :552-561 (segment state:
   Ending/SingleFrame at each segment's last frame, frameCount>1 test),
   :564-587 (interp: alpha = Q12_FRACT / 0 / fract+Q12(1.0); Ending prev =
   floor-1), :590-594 (angle lerp: norm delta → 64-bit precise mult → add →
   norm — exactly dms.c:320-323), :614-623 (character lerp),
   :627-642 (transform: origin added at RAW Q8 then Q8_TO_Q12 = dms.c:115-117),
   :646-660 (camera lerp incl. unusedAngle + projectionDistance),
   :664-679 (targets get), :682-701 (name lookup strncmp 4; missing-name zero
   TRS = dms.c:59-71 minus the debug text). Every constant exact.
2. **The fixed-point macros** — DMS_Q12_MULT_PRECISE (64-bit >>12),
   DMS_Q12_FRACT (&0xFFF), DMS_FP_FROM (>>), DMS_Q8_TO_Q12 (<<4 with the
   UB-safe uint32 spelling — same bit pattern), DMS_Q12_ANGLE_NORM_S
   (sext12, = (angle<<20)>>20 on s32), DMS_S32_ADD (wrap) — all
   fixed_point.h-verbatim semantics (sh1_dms.c:31-59).
3. **The s16 store law (W81-a3) is CORRECT**: SVECTOR3 is s16 (types.h:55-60)
   and projectionDistance is q3_12=s16, so the engine's lerp results wrap at
   s16; `DMS_S16_STORE` (sh1_dms.c:611) spells exactly that.
4. **Q7.8-vs-Q12 mixing**: Q8 keyframe deltas × Q12 alpha via
   Q12_MULT_PRECISE (result Q8) — no Q12 mixing error; the angle path is pure
   Q3.12 with the 4096-unit rotation.
5. **The Ending extrapolation**: implemented verbatim; and it IS reachable
   (timers sweep fractional values through segment-end frames — see A.1),
   so this is live engine behavior on both sides, not dead code.
6. **The past-last-row clamp**: the track holds the final row forever
   (dms.c:316); the cutscene end is the driver's terminator — the port's
   feed gate (`timerQ12 >= 0`, sh1_dms.c:7970) + `ended` handling match.
7. **vcExecCamera port** (sh1_vcam.c:2316-2356): user-flag gates, the
   SetGeomScreen comment (the render consumes the carrier instead — see 10),
   LIM_UP gating (auto-watch only — inert during cutscenes on both sides),
   warp-flag one-shot clear (:2354 = vc_main.c:360).
8. **vcRenewalCamData/vcRenewalCamMatAng** (sh1_vcam.c:2031+): the warp
   hard-glue branches verbatim; **no spring leakage on the DMS path** —
   warp=1 re-armed every feed tick (W134-A6/D3 re-verified:
   sh1_playback_selfview.c:725-740 — src-1 warp=1, src-2 semCamWarp,
   src-0 hold); the springs run only for warp=0 scripted rows = the engine's
   scripted-blend family (W155 law correct).
9. **Roll**: `vcam_user_watch_target` zeroes `watch_tgt_ang_z`
   (sh1_vcam.c:3163 = vc_main.c:188); the DMS `unusedAngle` is never
   consumed (all 41 engine sites pass NULL — re-confirmed); the default
   compose `clk_engine_lookat_quat` (sh1_camera.c:1004-1053) is the engine's
   own Q8-delta → vwVectorToAngle → RotMatrixZxyNeg → s16-matrix chain with
   vz=0 — the exact fixed-point aim, roll 0.
10. **The projection carrier (D1 — closed, re-verified)**:
    `sh1_vcam_change_projection_value` (sh1_vcam.c:2448-2450),
    `sh1_vcam_cutscene_projection/_fov` (:2469-2484, fov = 2·atan(112/proj),
    53.1301 fallback); the feed write only on feed ticks
    (sh1_playback_selfview.c:606-611, the W151-A1 gate — matches the
    engine's `timer >= Q12(0)` block + the no-feed fnGroups never writing);
    the consumers at BOTH render paths (:759/:792 and sh1_preview.c:187-188
    `if (ovr->cut) cp.fovDeg = sh1_vcam_cutscene_projection_fov()`).
    Tick order feed→border→consumer = game_sys_states.c:119→:142→:151.
11. **The border tick (sh1_raster.c:1734-1810)**: the state machine, shade
    ramps, `Screen_BlackBorderDraw` colors (>>4 / >>5 / the forced 255 at
    exact full shade), the early returns (None/Reset/FadingOut-zero skip the
    zoom), and the no-flag zoom `224 + ((377-224)*shade)>>12` — verbatim
    cutscene_border.c:80-183 incl. the 377 literal; VC_SCREEN_GEOM_DIST=224
    (sh1_vcam.c:270-271); the per-cutscene letterbox class table (D2 —
    closed): spot-verified OPEN=ForceShow+flag, NURSE2=NONE (no bars, no
    zoom), CAFE2=FadeIn+flag(type-3) against the decomp; the zoom branch
    stays wired for no-flag/mid-cutscene flag-clear cases.
12. **The exit law (D7 — closed)**: `vcam_cutscene_end` → 
    `vcam_return_pre_auto_cam_work(1)` (sh1_vcam.c:3310-3333) = vc_main.c:
    259-270 verbatim (warp trio re-arm, user flags cleared, projection → 224).
13. **The ev_cam_rate consumer (W133/W134-A6 — re-verified)**:
    sh1_vcam.c:2732-2746 = vc_util.c:132-142 verbatim (bottom =
    feet + Q12_MULT(ev_cam_rate, Q12(-0.5)), the VC_INHIBIT_FAR_WATCH_F
    toggle); the carrier `sh1_cutscene_ev_cam_rate` (sh1_raster.c:1737/1913)
    is set at the border tick top = cutscene_border.c:120.
14. **The UFO3 shift (D4 — closed)**: the camera pair gets semCamShiftXQ12
    inside the feed sample (sh1_dms.c:7978-7981 — the projection NOT shifted
    = engine :1046-1049 order), the actor twin `sh1_dms_actor_shift_x`
    (sh1_anm.c:2588-2594, non-accumulating on the fresh sample, HERO-only,
    feed-gated) = map5_s01.c:1044-1049.
15. **The bone cameras (D6 — closed)**: 5 sites, `sh1_dms_bone_camera_at`
    (the (fnGroup,step) per-tick match, sh1_dms.c:8002-8029) +
    `sh1_vcam_bone_camera_pose` (sh1_vcam.c:3262-3297): the head-bone world
    matrix (one-frame-old law documented), the identity rotOffset multiply
    kept verbatim, `Q12_TO_Q8` translation replace, the one-shot
    `updateLookAtMat` consume through `vc_set_data_to_vw_system` —
    engine-priority (bone mat wins over the DMS-fed cam_mat, which still
    writes underneath).
16. **The scripted constant cameras (D5 — closed for constants)**: the
    camSet rows latch (kind 0/1), the per-source warp (W155), the src-0 hold
    (= A5 §4: the user targets stay armed, nothing moves them), the feed
    gate over fnGroups without the tail — all match the engine's writer set.
    (Dynamic-row caveat = C-2.)
17. **The SELF_VIEW noise branch** exists in the port's
    vc_set_data_to_vw_system (sh1_vcam.c:2245-2261) with the engine's
    priority order (updateLookAtMat → SELF_VIEW → cam_mat; the
    updateLookAtPoint branch is the C-1 gap).
18. **The camdat layer**: PoC-authored data (no engine counterpart);
    during a cutscene the override wins — sh1_preview.c:187-193: the cutscene
    projection replaces the track fov, and the camdat track/fixCam
    (sh1_camdat.c's `fixCam` = wallpaper authored fixed-camera references)
    never serve while `ovr->cut` is armed; the DMS camShift is a DRIVER
    semantic (sh1_dms.c), not camdat. No leakage either way.
19. **The W175-verified playback loop** re-read at the camera sites — the
    apply/dynamics orders, the ended-edge audio/border handling, the
    black-fade boot chain: consistent with the engine's tick composition.

---

## E. QUESTIONS

1. **C-1 scope decision**: HIDDEN1's head-bone view
   (`Vc_UpdateLookAtPointSetAlt`, 1 decomp site, the row already recorded in
   tools/driver_semantics.json:33651-33659 as `lookAtPointAlt` — the runtime
   consumer is the only missing half). Should the port flag
   `--cutscene HIDDEN1` as KNOWN-DIVERGENT until the entou compose
   (`vwSetCoordRefAndEntou` head-bone follow view) lands?
2. **C-2/C-8 acceptance**: is AMUSE1's t=0/steps-22-27 tick window (the
   scripted orbit + the `>` feed gate) worth porting — a per-driver
   `feedGate` field ("gt"/"ge") plus an orbit-row family — or documented as
   a known one-tick divergence?
3. The boss-fight variable-warp + driver-internal `vcExecCamera()` form
   (map7_s03_3.c:4375-4388, map1_s06.c:633, map6_s02_2.c:106-109): non-DMS
   fight cameras — confirm they're outside the 44-file replay scope (they
   are not cutscene drivers) so no port action is needed.
4. The non-DMS room-event dynamic cameras (map0_s00's Cheryl tweens,
   map1_s02's script, ~115 Event_CameraPositionSet call sites total): the
   W135 "honest tail" boundary still excludes them from replay — is that
   boundary final, or does the roadmap want the room-event scripted
   cutscenes replayable too?
5. PAL (A5 open-Q4 still open): SCREEN_GEOM_DIST=240, the 377 blend and the
   LIM_UP `ratan2(gsScreenHeight/2, sy)` under PAL — the port is NTSC-224
   only; nothing new found this wave.
