# W93-D — THE DMS CUTSCENE MODE FINISH (real data, end-to-end)

Branch `audit/w93d-dms-finish` (base 0b64a0d). Task: finish the special
'cutscene mode' on REAL DMS data — the engine end-to-end run + the render
proof + the UX audit + the camtrack-side authoring surface (the W90
remainder #5). The ANM skeletal half (§3/§5) is deliberately NOT touched
(another agent's).

## 1. END-TO-END ON REAL DATA — VERBATIM-VERIFIED

**The data**: OPEN.DMS fetched FRESH from the CDN
(`https://cdn.storage-index.workers.dev/?path=%2Fsh1%2FANIM%2FOPEN.DMS&download=1`),
2048 B, md5 `baffba64a3daee259af66fa6e971fc3c` — byte-identical to the
local rip copy (the CDN listing's "2K" = the COMPLETE file:
0x40 + 73·16 + 2·6 + 67·12 = 0x800 exactly).

**The engine run**: `./fog_poc --glb glbs_all/THRFF03.glb --cutscene
OPEN.DMS --cutscene-dump open.csv` — parses as 1 segment, 73 playback
frames (2.43 s @30), origin (−0.80, 0.00, 140.43) m engine Y-down, camera
73 kf / 0 holds, 1 actor HERO (67 kf / 2 holds).

**The verbatim check**: I re-read the decomp ground truth
(`src/bodyprog/chara/dms.c` 0x8008C9A0..0x8008D3D4 +
`include/bodyprog/formats/dms.h`) line-by-line against `src/sh1_dms.c`:
structures (44 B header, inline "%CAM" @0x1C, s16 keyframeCount/u8
holdRangeCount/name[4]/REL pointers, s_DmsSegment s16+s16, hold 3×s16,
camera kf 16 B Q7.8×6 + unusedAngle + projDist, chara kf 12 B Q7.8+Q3.12)
and EVERY formula (Dms_KeyframeIdxGet hold-range walk + CLAMP,
Dms_SegmentStateGet `frameIdx == start+count-1` (count>1 ? Ending :
SingleFrame), Dms_KeyframeInterpGet's three alpha forms incl. the Ending
extrapolation `fract+4096`, Dms_AngleLerp's Q12_ANGLE_NORM_S sext-12
(+180°→−180° wrap), the Q12_MULT_PRECISE lerps, the raw-Q8 origin add
then `<<4` to Q19.12) — the port is faithful, value-for-value.

**The independent parse**: a FRESH python implementation written from the
dms.h/dms.c structures only (`open_independent_parse.py`, in this dir),
compared value-by-value against the engine's `--cutscene-dump` CSV:
**74 rows × (camera pos/look/projDist + HERO full TRS incl. Q3.12
rotations), 0 mismatches** (`python3 -I open_independent_parse.py
OPEN.DMS open.csv` → rc=0). The W80 corpus gate also re-run green:
`dms_crosscheck.py` = open 74 + amuse1 1225 + park 788 rows, **0
mismatches**.

**The 30fps playback-frame index arithmetic**: the timer is the engine's
own Q19.12 playback-frame counter (`timer += MULT_PRECISE(g_DeltaTime,
Q12(rate))`, g_DeltaTime = 136 Q12 per 1/30 s tick — game_main.c:130-134,
so the real engine's rate-1 wall speed is 136·30/4096 = 0.9961 frames/s);
the clamp at the last segment end (73) = the drivers' `MIN(timer, Q12(N))`
form. PROVEN by the pixel-identity pair: `--cutscene-rate 10 --shot t=3.6`
≡ `--cutscene-rate 1 --shot t=36` (both 108 vs 1080 ticks × the same
per-tick 136·rate) — md5 `653436b139a3c1ce5054dde915e5d9f2` both, with
`--weather 0 --no-hud` (the session-time snow state is the only other
wall-time-dependent thing; render_eq_a.png ≡ render_eq_b.png).

## 2. THE RENDER PROOF — OPEN.DMS IN ITS REAL ROOM

**Which room**: OPEN.DMS is the map0_s00 OPENING cutscene — the driver is
`MapEvent_CutsceneOpening` (map0_s00_2.c:72 @0x800D9748, the design doc's
map0_s00 event #2), fired by MAP_EVENTS[0] (EventTriggerType_Tick — the
game-boot event; map_events.c:11-18). map0_s00's overlay header binds
`MAP_INFOS[MapType_THR]` (header.c:39) — the THR room grid. The DMS camera
track spans x ∈ [−6.4, −5.2], z ∈ [149, 158] m engine → map cell
(floor(x/40), floor(z/40)) = (−1, 3) → **room THRFF03** (the file name's
last 4 hex digits = the s8 cell, world_map.c ConvertHexToS8; 40 m =
CHUNK_SIZE, terrain.h). THRFF03.glb exists in glbs_all/ (the 432-room
corpus).

**The renders** (320×224, the room's own env — snow/fog pair {1,1},
NO env forcing):

| shot | DMS timer (exact) | eye GLB (x,−y,−z) m | look | projDist / fov |
|---|---|---|---|---|
| t=0 (`render_t0.png`) | frame 0.000 | (−6.0117, 0.8086, −157.4102) | (−6.1094, 0.8945, −154.7031) | 205 / 57.30° |
| t=36.5 (`render_mid.png`) | 1095 ticks·136 = frame 36.3574 | (−7.9375, 2.4609, −152.7305) | (−6.1953, 1.2617, −152.7578) | 188 / 61.57° |
| t=73 (`render_end.png`) | 2190·136 = frame 72.7148 (Ending state, extrapolated α=1.7148) | (−5.1602, 1.0117, −150.0430) | (−6.4336, 0.8164, −152.6367) | 155 / 71.70° |
| t=80 (`render_endclamp.png`) | clamped at 73.0000 | (−5.2461, 1.0781, −150.0039) | (−6.4258, 0.8203, −152.6367) | 153 / 72.41° |

All four poses are the INDEPENDENT parse's outputs at those exact timer
values (the engine's `sh1_dms_player_apply` = `Dms_CameraTargetsGet`
verbatim, the hard-glued warp-every-tick driver form). The camera VISIBLY
moves: raw-scanline byte diffs t0↔mid 85.9%, mid↔end 71.8%, t0↔end 84.5%;
the authored FOV ramps 57.30° → 72.41° (projDist 205 → 153, SetGeomScreen
values; fov = 2·atan(112/proj), the 224-line NTSC half-height). HERO's
blocking: starts (−6.086, 0, 154.477) m facing −180° (toward the camera's
start side) and walks to (−6.070, 0, 152.957) m — the CSV-audited chara
track (no GLB actor: the ANM half is the other agent's).

## 3. THE CUTSCENE MODE UX — VERIFIED, NO VERBATIM VIOLATIONS

* `--cutscene-rate R`: strict parse (cli_dbl, > 0, ≤ 1000), default 1.0 =
  the formula's neutral rate. The decomp derives NO rate from the file —
  the rates are per-event-step constants (10x→22, 8x→26, 4x→72 in
  map0_s00_2.c) — so nothing is hardcoded that the decomp derives; the
  per-step SCHEDULE as canned data stays a documented §7 remains item.
* Precedence: --cutscene overrides --cam/--fixcam (warns), --vcam
  overrides --cutscene (warns) — matches the engine's own layering
  (DMS feeds vcUserCamTarget; the vcam system can re-ride it via
  --cutscene-dynamics, warp on the first tick only).
* **The room's default env is NOT fought**: boot env lines (camdat pair
  {6,3} auto-track, weather boot recipe `Particle_EnvironmentSet(2)`,
  engine env pair {1,1}, fogColor (108,100,116), fogDistance 13.5 m) are
  BYTE-IDENTICAL with and without --cutscene (diff of the two boots: only
  the final shot-label line). --cutscene arms ONLY the cutscene frame UI
  (CutsceneBorder + ScreenFade — the driver's own case-0 sequence) and the
  camera override. animsDemo defaults stay untouched (g_animsDemo=1).

## 4. THE CAMTRACK SIDE — LANDED (the W90 remainder #5, closed)

`tools/camtrack.html` had NO DMS surface (grep: only base64 noise). Added
the MINIMUM honest integration — a 'dms' track type, EDITOR-PREVIEW-ONLY:

* **Import**: the 9th "+ Add track" menu item opens `#file-dms-csv`; the
  parser reads the `--cutscene-dump` CSV (one row per playback frame ×
  actor; first row per frame = the camera), converts engine Y-down meters
  → GLB (x, −y, −z) — the same axis map as `sh1_dms_player_apply`.
* **Playback**: the existing track player machinery end-to-end —
  evalTrack/cycleDuration/tickPlayback/scrub/playbar/PiP/model-switch all
  drive it: track time t (seconds, scaled by the playbar speed) → DMS
  playback frame f = t · rate (rate = the event-step rate knob, editable
  in props; the drivers' own rates 10/8/4 are enterable values); the pose
  is the lerp between adjacent per-frame samples (each row already IS the
  verbatim dms.c sample; exact within a keyframe pair, within half a
  frame at a boundary); per-frame fovDeg (the projDist ramp); loop
  'once' default (holds the end pose); the eye path is drawn in the
  viewport (one vertex per frame), no drag handles (data-driven).
* **Schema parity**: the 'dms' track NEVER serializes (trackToJSON guard +
  the export filter; sanitizeTrack still rejects it) — camdat.json and
  the C twin (sh1_camdat.c rejects unknown types) are UNCHANGED. A
  `__camtrack.dmsTracks()` bridge getter lists the live tracks (for the
  EMBED/tests).
* **The gate**: NEW `tools/tests/camtrack_dms_audit.mjs` (+ the committed
  fixture `tools/tests/dms_open_dump.csv`, 74 rows): loads THRFF03.glb,
  imports the CSV through the REAL file input, asserts 74 frames/rate 1,
  the t=0/36/72 poses == the CSV rows, the t=36.5 half-frame lerp, the
  t=999 end-hold, the export never carrying it, and 0 page errors —
  **14/14 PASS**. Evidence screenshot: `camtrack_dms_editor.png` (the
  track row + the eye path through the room + the playbar).

## 5. WHAT REMAINS (the ANM half — NOT implemented here, per the task)

* **§3/§5 ANM skeletal playback**: `Anim_BoneInit/BoneUpdate` (the Q12
  `<<5`/`>>(12−scaleLog2)` decode + rootYOffset), `Anim_PlaybackLoop/
  Once/BlendLinear/BlendEaseOut`, the HARRY_BASE_ANIM_INFOS[57] status
  table + the map-specific HB_M0S00.ANM statuses, the upper/lower-body
  bone mask — ALL BLOCKED on the CHARA GLTF exports (§5 bone-index
  binding: the GLB node order must match the HarryBone enum 0..17 with the
  ANM bind-pose translation `<<scaleLog2`). Until those exist the actor
  track stays CSV-audited (this session's dump already carries the full
  per-frame HERO TRS for that work).
* The cutscene LIGHT/L_INT is LANDED as the 6-DOF user light (W90b,
  --cutscene-light-dump); the per-step rate schedules as canned data;
  fades/messages/SFX; a future `SH1X.cutscene` schema block stays deferred
  (not invented).
* camtrack follow-ups (small, spec'd): the per-step rate schedule editor
  (a rate curve, not one scalar); the chara blocking gizmos (draw the
  HERO path + facing from the dump's ax/ay/az/ar* columns); the DMS
  import could accept the .DMS binary directly (the editor already has a
  WASM-free JS route via the CSV; a binary parse would duplicate dms.c).

## 6. THE BATTERY (on audit/w93d-dms-finish)

make -j4: 0 warnings / 0 errors (no C changes; camtrack.html + tests only)
· t2_camtrack_drivers_test.mjs: **3273/0/0 PASS, no page errors** ·
camtrack_fixcam_audit.mjs: **30/30** · camtrack_modelswitch_audit.mjs:
**11/11** · camtrack_dms_audit.mjs (NEW): **14/14** ·
dms_crosscheck.py: **PASS (2087 rows, 0 mismatches)** ·
open_independent_parse.py: **74 rows, 0 mismatches** · anims
RUN_ANIMS --shot t=6 --camdat: **DONE, 0 FAIL** · rate-equivalence pair:
**pixel-identical (md5 653436b1…)**.

Files: OPEN.DMS (CDN), open.csv, open_independent_parse.py, render_t0/
mid/end/endclamp.png, render_eq_a/b.png (identical pair),
camtrack_dms_editor.png, this report.
