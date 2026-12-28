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
truth is the decompiled C tables themselves: 43 files, 2312 zones, 591
true fixed-angle zones (the VER_USA build — the tables' `#if` release
variants resolved per the decomp's default build, and the VC_RD_END_DATA_F
terminator block is not a zone) — no binary offsets to guess, verbatim by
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
:1418, the FIX_ANG branch aims along `dir(fix_ang)` — `Q12(0.25)` into
`vwAngleToVector`, then `Q8_TO_Q12` ×16 in the caller = a 4 m offset along
the same ray, vc_main.c:1436-1440; the CHASE branch uses the circle logic
+ ofs_watch_hy) → **the LIM_UP far-view clamp** (W128-E: on
`VC_RD_LIM_UP_FAR_VIEW_F` roads whose `cam_mv_type` is `VC_MV_CHASE` (or
the effective type is `VC_MV_SELF_VIEW`), `vcAdjustWatchYLimitHighWhenFarView`
vc_main.c:348-352 + :1817-1833 caps the aim at
`ratan2(cam_y+5, 13) − ratan2(112, 224)` ≈ 14° below horizontal — the
watch y is pulled to `cam_y − dist·tan(max)`; `camera_roads.py
_lim_up_watch` is the verbatim port, applied to the pre-bias circle watch
exactly where the engine places it between
`vcAutoRenewalWatchTgtPosAndAngZ` and `vcRenewalCamMatAng`) → the lens flare
(`Vc_LensFlareTypeGet` reads the zone's field).

`camera_roads.py` ports the settled (converged) state of exactly this
pipeline — the state a screenshot shows — and emits a PoC
`--cam px,py,pz,tx,ty,tz,53.1301` spec (ONE comma-separated argv word —
the copy-paste-safe engine form, GLB coordinates via the
exporter's exact (x,-y,-z) map). The FOV: the engine sets
`SetGeomScreen(SCREEN_GEOM_DIST)` every tick (vc_main.c:314) with
`SCREEN_GEOM_DIST = g_GameWork.gsScreenHeight` (NTSC; screen/data.h:43-50) —
at normal-play runtime that is **224**, not 240 (`gsScreenHeight =
FRAMEBUFFER_HEIGHT_PROGRESSIVE`, screen/draw.c:35; the 240 constant in
data.h:11-12 is `SCREEN_HEIGHT`, used only by the PAL build). The raster is
320x224 (`GsDISPENV.screen.h = FRAMEBUFFER_HEIGHT_PROGRESSIVE`, draw.c:42-43),
so on NTSC the projection distance always EQUALS the raster height →
vertical FOV = `2*atan(112/224)` = **53.1301°** (the game's own half-fov
math: `ratan2(gsScreenHeight/2, geom_screen_dist)`, vc_main.c:1823;
the PoC `fovDeg` is a three.js-style vertical FOV on the same 320x224
raster — sh1_math.c:210 `mat4_perspective(fovYDeg, …)`).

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
**DMS cutscene camera track**. Each `ANIM/*.DMS` file (44 on the CDN — the
same 44 the decomp's `FILE_ANIM_*_DMS` file enum references, and every
one of them carries a `%CAM` entry) has a camera entry (`%CAM`,
`s_DmsEntry`) whose keyframes
(`s_DmsKeyframeCamera`, formats/dms.h:12-18 — 16 bytes: positionTarget
Q7.8, lookAtTarget Q7.8, unusedAngle, projectionDistance) carry the exact
camera position + look-at per playback frame, plus a **projection
distance override** that passes verbatim to `vcChangeProjectionValue` →
`SetGeomScreen` (chara/dms.c:145-182) — e.g. DWSTWY.DMS holds 205 across
all 203 keyframes, and OPEN.DMS starts at 205 (its track then narrows,
205→143..208; kf[72] = 153). The fov: the engine-native NTSC progressive
mode is 320x224 (`gsScreenHeight = FRAMEBUFFER_HEIGHT_PROGRESSIVE = 224`,
draw.c:35, booted by `Screen_Init(SCREEN_WIDTH, false)` at game_main.c:81;
NTSC `SCREEN_GEOM_DIST = gsScreenHeight`, screen/data.h:46-49 — 240 is the
PAL branch), so `fovY = 2*atan(112/proj)`: 205 → 57.2992° (a WIDER fov than
the 224 default's 2*atan(112/224) = 53.1301°).

The cutscene drivers feed them via `vcUserCamTarget(&g_Cutscene_
CameraPositionTarget, ...)` + `vcUserWatchTarget(...)` (e.g.
map2_s01_2.c:513-515, map7_s02_2.c:526-527). The camera tracks inter-
polate between keyframes (`Dms_CameraKeyframeLerp`) at per-step rates
(see CUTSCENE_LOADER_DESIGN.md §1 item 5). `camera_roads.py` SAMPLES the
RAW keyframes only — it does NOT apply the lerp or the
`Dms_KeyframeIdxGet` hold-range mapping (chara/dms.c:199-218, 285-318);
reproducing a per-playback-frame camera requires interpolating between
the emitted samples at the event's per-step rate.

```
python3 -I tools/camera_roads.py --dms OPEN.DMS [--frame N]
# -> --cam px,py,pz,tx,ty,tz,<fov> per keyframe (GLB coordinates,
#    ONE comma-separated argv word — the copy-paste-safe engine form)
```

Validated against CUTSCENE_LOADER_DESIGN.md's independent OPEN.DMS parse
(origin (−0.80, 0, +140.43), 73 camera keyframes, projDist 205 — exact
match), and on DWSTWY.DMS (203 keyframes, origin (140,0,140)). (W70-a4
audit note: the raw parse numbers re-derived exactly from the CDN files;
the fov conversion here previously used the PAL 240-line half-height 120
— corrected to the NTSC 320x224 half-height 112, draw.c:35.)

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

Every camera zone carries `lens_flare` (`e_LensFlareType`, **0..5**:
Default 0, Custom 1, Preset1-4 = 2-5; enums.h:5-13 — the field is a 4-bit
bitfield, structs.h:61, but only 0..5 are defined; the 2312 zone entries
use Default + Preset1-4 only, Custom never appears in the road data) — the
game's own per-area flare selection: the type picks the flare light's
direction (effects.c:493-571: Default = light weight 0, Custom = the
dynamic flashlight, Preset1-4 = fixed (-20°, 195/-75/15/105°) rotations).
`camera_roads.py` prints it with every camera spec so the lens-flare port
(the PoC/camtrack lens systems — the PoC's `--lensflare N` IS this enum,
0..5, sh1_main.c:2598-2612) can be driven by the game's own data instead of
hand-tuning.

## 5. W70 — the EXTRAs pipeline (the fixed angles IN the GLBs + all four programs)

The W69 tool (camera_roads.py) needed the decomp checkout at authoring
time. W70 closes the loop the owner ordered — "copy specific fixed angles
(EXTRAS FIELD) and support these fixed angles that are present in the
decomp tables" — end to end:

* **The snapshot** — `tools/gen_camera_table.py` parses all 43 decomp
  tables (self-test: 43 overlays / 2312 zones / 591 FIX_ANG — the verified
  VER_USA-build census; the pre-audit 2358/593 counted both branches of
  the tables' `#if` release conditionals, and 2358 was a record count
  that included the 43 END sentinels) into `tools/camera_paths_table.json`:
  * `zones` — EVERY record VERBATIM in `parse_camera_paths`'s own field
    names (each field IS the C initializer field; decomp Y-DOWN frame,
    Q4 meters / Q8_ANGLE degrees; directly consumable by
    `camera_roads.settled_camera`/`select_road` — the zero-adapter
    contract, so any consumer re-derives any settled camera from zones
    alone). The END sentinels ride too (the game's own road scan breaks
    on them).
  * `fixedAngles` — the 591 FIX_ANG cameras as CONCRETE GLB-space
    cameras, derived with the game's own settled math
    (`camera_roads.derive_zone_camera`: Harry at the zone's lim_sw
    center, facing fix_ang_y, full-table arbitration, isolated
    fallback for zones shadowed everywhere in their own switch area —
    0/591 in the VER_USA tables: the fallback fires only on MATH
    failure, not shadowing, and the full-table arbitration winner's
    camera math succeeds for every zone — 6 zones still find NO
    winning spot anywhere in their own sw (2 material: MAP6_S00:9 /
    MAP6_S02:9, where the winner is a DIFFERENT FIX_ANG zone's view
    at their feet height; 4 benign: MAP7_S00-03:5, byte-identical
    duplicate records) and emit the winner's camera, labeled with
    the winner's camMvType — the table carries no isolated flags
    for THAT reason, not because the 5x5 scan always succeeds).

* **The ripper** — `ipd2gltf._room_cameras(room, chunkX, chunkZ)` emits
  `SH1X.cameras` per room GLB: the overlay's FULL verbatim `zones` (the
  unbiased copy) + `fixedAngles` filtered to THE ROOM's 40×40 m map
  chunk (`CHUNK_SIZE` ipd.h:19; the header grid cell n covers world
  [n·40, (n+1)·40) per axis — the terrain grid's floor semantics
  (world/map.c), stated in the event-code MAP_CHUNK_IDX_FROM_GRID
  algebra's left-inclusive convention, game.h:41-59; the +0.5 m seam
  margin makes the boundary convention immaterial either way;
  filter = lim_sw ∩ chunk, +0.5 m seam margin), derived AT THE ROOM
  (the sw ∩ chunk intersection center). TWO more gates keep the
  chunk filter honest against the room's OWN geometry (the zone table
  is map-wide; the chunk is a 40 m grid cell, not the room):
  - W77 (audit D1) the collision-extent gate: the representative SPOT
    must lie inside the room's own collision extent +1 m
    (`SH1X.collision.splitVertices` + `positionX/Z`, decomp meters;
    9 shipped spots legitimately sit 0.04-0.58 m outside — seam
    vertices — while the D1 drops were ≥1.3 m out).
  - W86 (audit c) the LOOK gate: the eye→watch ray's XZ projection
    must intersect the room's own RENDERED-geometry rect +1 m
    (`render_bounds`, the union world AABB of the room's GLB nodes —
    the mesh rect, NOT the collision extent: the RSU sewer IPDs carry
    the WHOLE corridor's collision (RSUFC00: 44×56 m collision vs
    its own 7×12.5 m mesh), so the D1 gate alone still admitted
    seam-toe cameras 2.5-5.5 m outside the room's mesh looking AWAY —
    the owner's "wrong fixed cameras" class: 5 shipped entries,
    RSRFEFF z6 / RSUFBFE z17 / RSUFC00 z11+z14 / RSUFCFE z18, all
    rendering 2.4-6.6% non-fog content = the fog void). XZ-only BY
    DESIGN: the game's own cameras ride the mv_y bands above/below
    the visible band (the DR dock camera 4.3 m above the walkway;
    SPRFC02 z33/34 0.45 m above the mesh box still render 31-33%
    bottom-third room content) — the LOOK direction is the test, not
    the eye position or the y band.
  FIX_ANG zones first, then the
  chase/road-family representatives (labeled `camMvType` — a chase
  camera is never static in-game; the entry is the settled camera
  with Harry walking the road axis; Harry's feet at the world ground
  y=0 for every family — the camera height is the verbatim
  mv_y_type clamp of vcAdjTgtMvVecYByCurNearRoad: the FIX_ANG lerp, the
  SETTLE reverse lerp, the SELF_VIEW band clamp, or the CHASE
  chara_top window; never the band midpoint).
  Through-door zones are skipped (the live rail; `--dms` for those).
  The DR01FE zone-13 camera this produces (the zone's DEFAULT/first
  entry: eye (55.5073, 4.25, 53.1875), watch (52.9541, 1.1937, 52.8122)
  — the Q4 grid: Q4(4.3) = 4.25 on the eye height) is the
  reference-verified water-dock camera (the elevated view down at the
  walkway + water; the same constants tools/tests/camtrack_fixcam_audit.mjs
  asserts). The W69 `camera_roads --harry 49.2 0 50` hand derivation
  (eye 53.0, 4.25, 53.1875 / watch y 0.6875) survives on the W89b corpus
  only as the zone's −x-branch eye (watch y 1.2928).

* **The engine** (all three players — the same TU): `Sh1x.camFixed[32]`
  (sh1_scene.c parse; malformed entries skipped, the engine domain
  |v|≤1e5 guard), `--fixcam N` (the PoC/wallpaper CLI — boots the Nth
  room camera, overriding --cam; the error exits free the scene), and
  the camdat `fixCam` track reference (`sh1_camdat.c`: fixed-type
  tracks may carry `fixCam` = the index into the same concatenated
  space; `camdat_resolve_fixcams` re-resolves position/lookAt/
  lookMode=point/fovDeg from the BOOTED GLB's own table after load —
  invalid references warned + left as authored, the portable fallback).
  **W86-d: N indexes the concatenation `[fixedAngles..., zoneCameras...]`**
  (the W79 index-stability contract — byte-identical to the pre-W79
  single list). Past the room's true fixed angles, N reaches the
  chase/rail zone cameras — **MOVING-camera previews at a representative
  spot, NOT fixed angles**; a room can have zero true fixed angles
  (roomFixAngCount 0 — DR01FE, APU00FF), where `--fixcam 0` boots a
  preview. The engine prints a loud `note:` line whenever the booted
  entry is not a `VC_MV_FIX_ANG` record (W86-d; the booted camera itself
  is unchanged).

* **The camtrack editor** (v1.4.7): the **Game cameras** panel — the
  loaded GLB's room cameras listed in TWO visually separate groups:
  **FIXED ANGLES** (the game's fixed cameras) and **MOVING-CAMERA
  PREVIEWS** (the game's chase/rail cameras at a representative spot —
  NOT fixed angles; dimmed italic rows with the amber edge; pre-W79
  mixed GLBs group by each record's own `camMvType`); one click adds a
  FIXED track at the game's own angle AND carries the `fixCam` index
  (the export round-trips BOTH the concrete camera and the GLB-native
  reference). Preview-authored tracks are named `"(moving preview)"`
  (pre-W89b GLBs) / `"(moving preview · −z/+1)"` — their BRANCH — on
  W89b GLBs (below). The JS sanitize is the C twin (present + number →
  int −1..999; JSON null never counts as present).

* **The wallpaper's Java twin**: `CamtrackDoc.Track.fixCam` (parse +
  emit, fixed-type only, the same clamp) — the camdat round-trips
  through the app without dropping the reference.

## 6. W89b — the branch-labeled previews + the pose annotations

Three additive, backward-compatible changes to `SH1X.cameras` (the
W88 audit `cam-angles.md` §4 F-B/F-C/F-E; every pre-W89b field is
unchanged):

* **F-B — the MOVING-preview BRANCHES.** The settled road camera is a
  two-branch (×2) system: the base angle is `eye_yaw + 180` with
  `eye_yaw` = Harry's heading ALONG the road (either long-axis
  direction — both are equally valid game states), and the angle then
  LOCKS to base ± `ANGLE_DELTA_RANGE` (12°) depending on which side the
  camera entered from (`vc_main.c:2117-2133`). The pre-W89b emission
  froze ONE branch; the W88 audit measured 83/84 shipped previews
  re-aiming by up to 148° when Harry walks the other direction. Every
  `zoneCameras` zone now emits up to 4 entries in the order
  `(facing+, side+1), (facing−, side+1), (facing+, side−1),
  (facing−, side−1)` — **index 0 is the pre-W89b default (bit-identical
  ⇒ `--fixcam 0` and every player default unchanged; `zoneCameras`
  indices ≥ 1 shift by the inserted branches, and every pre-W89b entry
  remains present as its zone's first entry)**. Each entry carries
  `"branch": {"facing": "+x"|"−x"|"+z"|"−z", "side": 1|-1}` (the road
  long axis, U+2212 minus). DEDUPE: branches whose emitted
  `(eye, watch)` — rounded to the schema's 4 decimals — coincide with an
  earlier branch are folded into it (`SELF_VIEW` zones have no lock
  side and emit 2; a clamp-pinned eye+watch emits fewer; glbs_v33:
  84 → 218 entries). Each branch runs the same W86 LOOK gate as the
  default (a look-away branch shows void in a per-room GLB and drops).

* **F-C — the pose annotations on `fixedAngles`.** The FIX_ANG eye
  MOVES with Harry inside the zone whenever `lim_rd` is a rect (the
  `vcMakeIdealCamPosForFixAngCam` out-distance + the `lim_rd` clamp,
  `vc_main.c:1952-2023`). The primary eye/angle stay the current
  policy; qualifying entries (>5 cm) additionally carry
  `"eyeRect": [xmin, zmin, xmax, zmax]` (GLB frame — the same frame as
  `eye`/`watch`/`spot`; the reachable eye bbox over the zone's `lim_sw`
  17×17 win-filtered grid, `camera_roads.fix_ang_eye_rect`) and
  `"facingDependent": true` where the eye at the spot differs between
  the policy facing and its reverse (the live `cam_offset_forward`
  term, `vc_main.c:2002-2013`). A POINT `lim_rd` pins the eye exactly
  and emits nothing.

* **F-E — the INTERIOR spot.** The representative spot is clamped to
  the chunk INTERIOR (the 0.5 m seam margin stays on the zone
  PRE-filter only) and the fallback winner-scan bounds are the interior
  too; a zone whose `sw` meets the chunk only inside the margin band —
  or which wins nowhere in the interior — is skipped (the seam-sliver
  class; THR05FE z7 shipped a spot 0.25 m OUTSIDE its own chunk).

The verified parity chain (W70): PoC TU `346e5e0e` == lively TU
`346e5e0e` (byte-identical); the wallpaper host bench `b22d33f6` (its
own seam); the anim suite 25/25 PASS; fixcam-1 renders BYTE-IDENTICAL
across all three programs (md5 279937d14c) on the same GLB + camdat;
the hostile-cameras GLB (wrong types / 1e30 / nulls / short vecs /
absurd fovs / non-objects) degrades safely under ASAN/UBSAN with no
sanitizer reports, and the error exits are leak-free.
