# The SH1 camera system — how every camera angle is ported

W68. This document answers the owner's two questions: (1) port the real
fixed cameras to match the reference angles exactly, and (2) how the
special/scenic camera angles are ported (not just the generic ones).
The tool implementing everything below is `tools/camera_roads.py`;
everything is grounded in verbatim decomp sources.

## The correction of W67

The W67 parser read 24-byte `VC_ROAD_DATA` structs at `DR_GLB.PLM:0x3CC`
and produced garbage. The camera paths are NOT in the PLM (the PLM is the
geometry library, `s_LmHeader`). The decomp states it plainly
(include/bodyprog/view/structs.h:46-48): *"In SH2, the `.cam` files contain
this struct, while in SH1 this is part of `s_MapOverlayHdr`"* — and
`s_MapOverlayHdr` is a **compiled-in** per-map overlay header
(`g_MapOverlayHdr`, src/maps/mapN_sXX/header.c) whose `.cameraPaths` field
`#include`s `camera_paths.h` (e.g. map5_s00/header.c:149). The ground
truth is the decompiled C tables themselves: 43 files, 2358 zones, 593
true fixed-angle zones — no binary offsets to guess, verbatim by
construction.

## 1. The generic (exploration) cameras

The game never stores absolute camera positions. Each zone
(`VC_ROAD_DATA`, structs.h:50-65) carries:

| Field | Meaning |
|---|---|
| `lim_sw` | the switch zone (where Harry activates this camera) |
| `lim_rd` | the camera's road area (where the camera may sit) |
| `lim_rd_min/max_hy` | the camera's height clamp (often both = a fixed rail height) |
| `ofs_watch_hy` | the watch-target height offset |
| `rd_type` | ROAD / EFFECT / EVENT (selection priority 0/1/2) |
| `cam_mv_type` | CHASE / FIX_ANG / THROUGH_DOOR / SELF_VIEW (the dispatch) |
| `fix_ang_x/y` | the FIXED-ANGLE camera's pitch/yaw (Q0.8, `Q8_ANGLE`) |
| `lens_flare` | **the per-zone lens flare type** (`e_LensFlareType`) |
| `area_size_type` | TINY/SMALL/... (distances + blend ranges) |

The camera is computed live from Harry's position each tick
(`vcExecCamera`, vc_main.c:292-363): road search with ±20 m widening
(vc_main.c:965,833) → best-road selection with EVENT>ROAD>EFFECT tiers
(vc_main.c:1187-1308) → the ideal position by type
(vcMakeIdealCamPosForFixAngCam :1952, UseVC_ROAD_DATA :2098, ByHeadPos
:1925, ThroughDoor :2026) → the watch target (vcMakeNormalWatchTgtPos
:1418, the FIX_ANG branch aims `0.25*dir(fix_ang)`; the CHASE branch uses
the circle logic + ofs_watch_hy) → the lens flare
(`Vc_LensFlareTypeGet` reads the zone's field).

`camera_roads.py` ports the settled (converged) state of exactly this
pipeline — the state a screenshot shows — and emits a PoC
`--cam "px py pz tx ty tz 53.1301"` spec (GLB coordinates via the
exporter's exact (x,-y,-z) map). The FOV: the engine sets
`SetGeomScreen(SCREEN_GEOM_DIST)` with `SCREEN_GEOM_DIST =
g_GameWork.gsScreenHeight = 240` (NTSC; screen/data.h:45-49) on the
320x240 raster → vertical FOV = `2*atan(120/240)` = **53.1301°**
(the PoC `fovDeg` is a three.js-style vertical FOV).

**Validated** on the water reference 16-09-32: Harry at GLB (49.2, 0, 50)
facing the beam landing → the game camera eye (53.0, 4.3, 53.2) watch
(50.0, 0.7, 50.6): at native 320x224 the row-profile correlation vs the
reference = 0.696 (the previously hand-tuned camera: 0.682), the
specular peak (255,255,255) matches exactly. `tools/tests/
special_case_gifs.py`'s `water_ripples` case now uses this camera.

```
python3 -I tools/camera_roads.py --area DR --harry 49.2 0 50.0 --face 53.2 52.8
# --overlay MAP5_S00 --zone-scan  → the full zone census
```

## 2. The special / scenic (cutscene) cameras

Scenic angles are NOT in the camera-path tables at all — they are the
**DMS cutscene camera track**. Each `ANIM/*.DMS` file (16 on the CDN) has
a camera entry (`%CAM`, `s_DmsEntry`) whose keyframes
(`s_DmsKeyframeCamera`, formats/dms.h:12-18 — 16 bytes: positionTarget
Q7.8, lookAtTarget Q7.8, unusedAngle, projectionDistance) carry the exact
camera position + look-at per playback frame, plus a **projection
distance override** that passes verbatim to `vcChangeProjectionValue` →
`SetGeomScreen` (chara/dms.c:145-182) — e.g. DWSTWY.DMS and OPEN.DMS both
use 205 (a WIDER fov, 2*atan(120/205) = 60.69°, vs the 240 default).

The cutscene drivers feed them via `vcUserCamTarget(&g_Cutscene_
CameraPositionTarget, ...)` + `vcUserWatchTarget(...)` (e.g.
map2_s01_2.c:513-515, map7_s02_2.c:526-527). The camera tracks inter-
polate between keyframes (`Dms_CameraKeyframeLerp`) at per-step rates
(see CUTSCENE_LOADER_DESIGN.md §1 item 5).

```
python3 -I tools/camera_roads.py --dms OPEN.DMS [--frame N]
# -> --cam "px py pz tx ty tz <fov>" per keyframe (GLB coordinates)
```

Validated against CUTSCENE_LOADER_DESIGN.md's independent OPEN.DMS parse
(origin (−0.80, 0, +140.43), 73 camera keyframes, projDist 205 — exact
match), and on DWSTWY.DMS (203 keyframes, origin (140,0,140)).

## 3. The remaining camera kinds (for completeness)

* **Through-door rails** (`VC_MV_THROUGH_DOOR`): computed from the live
  door rail (`vcSetTHROUGH_DOOR_CAM_PARAM`, vc_main.c:836-870 — rail start
  position + angle, per-map offsets for ER2/HP/HU) — needs the live door
  state, not portable as a static spec; the DMS route covers all scripted
  shots.
* **SELF_VIEW** (the extra-view mode): the camera at Harry's head bone
  (`vcMakeHeroHeadPos`, vc_util.c:174-194) — bone-driven at runtime;
  `camera_roads.py` reports it as an approximation with the head-height
  parameter.
* **PUSH/FAR zone types** affect the watch/far-view rates
  (vcRetFarWatchRate), not new camera makers.

## 4. Per-zone lens flare

Every camera zone carries `lens_flare` (`e_LensFlareType`, 0..15) — the
game's own per-area flare selection. `camera_roads.py` prints it with
every camera spec so the lens-flare port (the PoC/camtrack lens systems)
can be driven by the game's own data instead of hand-tuning.
