# W130 evidence: the through-door rail census (the decomp authority)

Question put by the owner's mandate: "the door transition camera rails
(the decomp's road data for door scenes — grep for door/Door in vc_main +
the road data tables) — the PoC's camera_roads.py emission must carry the
through-door rail records."

## 1. THE NEGATIVE CENSUS — no camera_paths zone table carries a through-door record

`VC_MV_THROUGH_DOOR` (enum `include/bodyprog/view/enums.h:54`,
`VC_MV_THROUGH_DOOR = 4, /** Along rail. */`) appears in the decomp tree
ONLY in `src/bodyprog/view/vc_main.c` — 7 sites, all law code, none data:

    471   return VC_MV_THROUGH_DOOR;            (vcRetCurCamMvType :467-475 — the rail is live)
    583   case VC_MV_THROUGH_DOOR:              (vcRetFarWatchRate :583-620 — the far-watch blend on the rail)
    658   if (cur_cam_mv_type > VC_MV_THROUGH_DOOR)   (vcRetSelfViewEffectRate :650-722)
    749   case VC_MV_THROUGH_DOOR:              (vcSetFlagsByCamMvType :724-798 — the chara hidden on the rail)
   1475   case VC_MV_THROUGH_DOOR:              (vcMakeNormalWatchTgtPos :1466-1482 — the watch circle)
   1852   case VC_MV_THROUGH_DOOR:              (vcAutoRenewalCamTgtPos :1852-1854 — the ideal pos)
   1878   if (cam_mv_type != VC_MV_THROUGH_DOOR)     (:1878-1881 — the rd-y adjust skip)

grep census over `src/maps/**` (all 43 `camera_paths.{h,inc}` zone tables
plus every map overlay): **0 occurrences**. There is no through-door
record in ANY zone table; `cam_mv_type VC_MV_THROUGH_DOOR` is never
emitted as table data anywhere in the game's own data.

## 2. THE POSITIVE CENSUS — the rails are MAP-EVENT data (setCameraRail)

The door-transition rail is armed by the ROOM-TRANSITION map events.
Census of `.setCameraRail = true|1` over the decomp map event tables
(`src/maps/*/map_events.c`):

    map1_s00   20      map3_s04    8
    map1_s01   23      map3_s05   10
    map1_s02   30      map3_s06    2
    map1_s03   21      map7_s01   22      <- ERFBFC (the PoC's per-tick corpus room)
    map1_s06    5      map7_s02   27
    map3_s01    8      ------------------
                            total 206

The arming chain (all line-verified in the authority):

    the map event's .setCameraRail        (e.g. map7_s01/map_events.c:108, event [11]: .setCameraRail = true, .eventParam = 4)
      -> SysFlag_SetCameraRail            (game_sys_states.c:646-653 — `if (g_MapEventData->setCameraRail) g_SysWork.sysFlags |= SysFlag_SetCameraRail;`)
      -> vcSetCameraUseWarp               (vc_util.c:51 — `vcSetFirstCamWork(&cam_pos, chr_ang_y, g_SysWork.sysFlags & SysFlag_SetCameraRail);`)
      -> vcSetFirstCamWork                (vc_main.c:145-146 — `through_door_activate_init_f = use_through_door_cam_f; vcSetTHROUGH_DOOR_CAM_PARAM_in_VC_WORK(&vcWork, VC_TDSC_END);`)
      -> VC_TDSC_START arm                (vc_main.c:826-828 -> :844-851 — rail_sta_pos = chara_pos, y = chara_grnd_y - Q12(1.95), rail_ang_y = chara_eye_ang_y)
      -> vcRetCurCamMvType                (vc_main.c:467-475 — THROUGH_DOOR while active)
      -> the END law                      (vcRetThroughDoorCamEndF vc_main.c:518-559 — `:537 if (rail2chara_dist > Q12(2.3f)) return true;`)

The rail pose (start point + heading) is the DESTINATION map point of the
door event (`g_MapOverlayHdr.mapPoints[g_MapEventData->eventParam]`,
AreaLoad_UpdatePlayerPosition game_sys_states.c:660+; the +0.4 m
step-on = the map point's triggerParam1 >= 2, carried in the packed word).

## 3. THE PoC-SIDE VERIFICATION (this wave, the branch w130/camera-pertick tree)

* ERFBFC's emitted `SH1X.mapData.mapEvents`: **22 events carry
  `setCameraRail`** of 203 — exactly the decomp's map7_s01 census (22).
  The emission ALREADY carries every rail record; nothing is missing on
  the emission side, and `tools/camera_roads.py` needs NO rail records
  (the rails ride mapData, not the camera zone table). Hence the frozen
  emission tool was correctly left untouched this wave.
* The engine consumption (`--door-rail [N]`, src/sh1_main.c:5430-5485)
  picks the Nth setCameraRail event, reads its mapPoint (`eventParam:8
  @8+5`), the q0_8 heading (`triggerParam0:8 @+16`) and the +0.4 m
  step-on (`triggerParam1:8 @+24 >= 2`), and boots Harry there with the
  rail armed — the same chain the decomp's room transition runs.
* End-to-end proof on the per-tick trace this wave:
  `--door-rail 0 --door-rail-walk 1.2 --vcam-trace` on ERFBFC picks
  `mapEvent[11] -> mapPoints[4]` (the decomp's own event [11] has
  `.eventParam = 4`, map_events.c:107-108), the trace shows
  `mv=4 (VC_MV_THROUGH_DOOR)` for exactly **58 ticks**, then CHASE —
  58 ticks x (1.2 m/s / 30 Hz) = 2.32 m, the `rail2chara_dist >
  Q12(2.3)` END law (vc_main.c:537) firing at 2.31 m.

## 4. THE REMAINING GAP (the honest tail)

The PoC renders single rooms, so no room-to-room door WALK exists in the
default playback: the rail is armed by the `--door-rail` CLI (the room
event's own arming law) rather than by an actual mapLink door
transition. Closing that is the room-transition runtime (a gameplay
feature), NOT a camera-law or emission gap — the rail data and the rail
law are both already verbatim in the tree.
