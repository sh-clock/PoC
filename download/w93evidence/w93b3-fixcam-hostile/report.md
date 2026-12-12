# W93-B3 — hostile fixed-camera verification (round 3, FULLY RE-MEASURED) + regression + light-AIM

Branch `audit/w93b2-fixcam-hostile`, merged to main **807a19f** (v33.170). Everything
below was re-measured by W93-B3 on THIS tree at 807a19f after `git fetch origin && git
merge origin/main` (fast-forward; only `version.txt` 33.169→33.170 moved). Nothing from
the dead predecessors is trusted unverified: both verifiers, both audits, the whole A/B
render set and the entire battery were re-run from scratch.

## 1. The re-derivation — stage 1 DATA (`w93b_verify_cameras.py`, re-run: 7/7 PASS)

- A. 43 decomp overlays parsed by the script's OWN parser; `tools/camera_paths_table.json`
  carries the same 43; **2355 zone records compared verbatim — 0 diffs** (Q4
  trunc-toward-zero, Q8_ANGLE clamp-quantize).
- B. **60/60 glbs_v33 rooms**: `scenes[0].extras.SH1X.cameras.zones` verbatim vs the
  decomp parse of the overlay named in `cameras.source` — 0 diffs.
- C. Every emitted camera re-derives via the verbatim `camera_roads.derive_zone_camera`
  (vc_main.c port): **30 fixedAngles + 218 zoneCameras = 248 records, 0 diffs**
  (tol 5.05e-5 = the emission's 4-decimal rounding).
- D. FIX_ANG euler relation (yaw = -fix_ang_y, pitch = norm180(fix_ang_x); the
  vwAngleToVector (x,-y,-z) map): 30 records, max bias delta yaw 0.0256 deg / pitch
  0.0007 deg (the authentic chara-in-screen bias), 0 diffs.
- E. 218 emitted spots inside their zone `lim_sw` — 0 outside.
- Coverage across ALL map types (town MAP0, school MAP1, sewers MAP2, hospital MAP3,
  APU MAP4, Nowhere MAP5/6/7): 22 map overlays — MAP0_S00:2 MAP1_S01:2 MAP1_S02:4
  MAP1_S03:2 MAP1_S05:1 MAP2_S00:5 MAP3_S00:1 MAP3_S01:7 MAP3_S05:1 MAP3_S06:2
  MAP4_S01:1 MAP4_S02:1 MAP4_S03:3 MAP4_S04:2 MAP5_S00:4 MAP5_S02:1 MAP5_S03:1
  MAP6_S03:1 MAP6_S04:3 MAP7_S00:1 MAP7_S01:11 MAP7_S02:3 MAP7_S03:1.

**MY OWN hand provenance spot-checks (by hand, no script — different overlays than the
predecessor's map7_s01 check):**

- `src/maps/map0_s01/camera_paths.h` zones 0-1, hand-decoded Q4/Q8 by hand:
  Q4(117.3)→117.25, Q4(-2.1)→-2.0625, Q8_ANGLE(330.0)→329.0625, Q8_ANGLE(114.0)→113.90625
  — vs `camera_paths_table.json` MAP0_S01 zones 0/1: **VERBATIM** (sw/rd arrays, flags,
  lim_rd_max/min_hy, ofs_watch_hy, both fix angles, all field-by-field).
- `src/maps/map5_s00/camera_paths.h` zone 0, hand-decoded: sw Q4(16/23/48/55),
  rd Q4(17/23/49/54.5), Q4(-3.6)→-3.5625, Q4(-0.7)→-0.6875, fix (0,0) — vs the table
  MAP5_S00 zone 0 **AND** the GLB extras of ALL 4 rooms sourcing that overlay
  (DR0000, DR0100, DR01FE, DRFD00, each 34 zones): **VERBATIM**.
  (source: `src/maps/map5_s00/camera_paths.h (g_MapOverlayHdr.cameraPaths —
  structs.h:46-48, header.c:149)`)

## 2. The ENGINE solve — stage 2 (`w93b_engine_solve.py`, re-run: 248/248)

All 248 emitted room cameras (30 fixedAngles + 218 zoneCameras) through the real engine
path `fog_poc --camdat probe --track 0 --cam-dump` (camdat_resolve_fixcams,
src/sh1_camdat.c) on the freshly built binary: **max deltas pos 0.00e+00 m, yaw 2.25e-05
deg, pitch 1.00e-05 deg, fov 2.50e-07 deg, view-dir 1-dot 6.72e-14 — 0 fails.**

## 3. camtrack.html one-click agreement + THE AIM SPHERE (`w93b2_camtrack_agree_audit.mjs`,
re-run twice by me: **31/31 PASS**)

- `gameCameras()` == GLB extras for **ALL 60 rooms / 248 camera records** (deep-equal).
- SU01FE one-click add: position/lookAt/fovDeg from the game record (fov 53.1301);
  the carried euler == the Q8 fix angle (yaw=-fix_ang_y, pitch=norm180(fix_ang_x)) —
  dYaw 0.0000, dPitch 0.0005.
- **THE AIM SPHERE (the owner's standing complaint "no ability to move up or down")** —
  verified END-TO-END on this tree: rotate mode shows the gold pos + amber aim spheres;
  the gizmo aim == sh_light_dir_from_rot's form (t.sin(y), sin(p), -t.cos(y)), 1-dot
  0.00e+0; plain drag rides the horizontal plane (yaw 0.00 -> -58.10, pitch class
  kept); **Shift+drag UP writes light.rot[0]: -15.00 -> +47.23 deg**; **Shift+drag DOWN
  writes light.rot[0]: -15.00 -> -49.65 deg**; the dragged rot persists into the
  exported doc (light.rot [47.2253,-1.2714,0] up / [-53.6647,1.0291,0] down); the v43
  cyan Y-rail moves the light height (pos 3.93 -> -0.62) without Shift; ENGINE TWIN:
  the browser-exported up-drag and down-drag camdats render DIFFERENTLY in fog_poc
  (md5 1832a19a vs ae88c027 — the pitch reaches the engine: g_userLightRot,
  sh1_main.c:4025-4029 -> sh_light_dir_from_rot, sh1_env.c:926). The twin render
  forces the beam-visible night env via the documented CLI precedence
  (sh1_main.c:3966: --flashlight > light.on > env flashlightOn).

## 4. The camera-additions regression check — MY OWN A/B at 807a19f
(PRE = HEAD with the three engine-side additions reverted via `git apply -R` of
rev_0f50ce8.patch + rev_894b659.patch + rev_19568a3.patch, i.e. src/sh1_main.c +
src/sh1_vcam.c + src/sh1_water.c + src/sh1_playback_selfview.c; POST = HEAD;
both rebuilt clean, 0 warnings each; renders `--shot t=6`, 320x224.)

Decomp math citations — ALL re-opened and CONFIRMED verbatim by me:
- `src/bodyprog/view/vw_calc.c:851-859` vwAngleToVector: `vec->vy =
  Q12_MULT(-r, Math_Sin(ang->vx)); vec->vx = ..(entou_r, Math_Sin(ang->vy)); vec->vz =
  ..(entou_r, Math_Cos(ang->vy))` — the (x,-y,-z) map base.
- `src/bodyprog/view/vw_main.c:54`: `rot.vy = ratan2(deltaX, deltaZ);` — the engine
  yaw convention.
- `src/bodyprog/view/vc_util.c:275-278`: LStickHighRight -> `cam_ang.vy += ...`
  (head pan RIGHT = +vy).
- `src/maps/common/particles/particle.c:859-860`: position offset
  `Math_Sin(viewRotation.vy)->vx / Math_Cos(viewRotation.vy)->vz` — the view yaw
  consumed engine-frame.
- `src/maps/common/particles/water.c:507-510`: `field_264` from
  `Math_Sin/Cos(field_30.vy ± Q12_ANGLE(90))` — the same engine-frame yaw.

Results (all md5 pairs in `AB_md5s.txt`; PNG pairs in this dir):
- Group B — the shipped default game cameras `--fixcam 0` AND `--fixcam 1` (the game's
  own 1st/2nd room camera), 10 rooms x 2 (ERFDFE has a single camera, so fixcam 1 is
  undefined there — 19 renders): THRF905, SU01FE, THRF9FD, HP0003, SPU0401, **DR01FE**,
  APUFFFE, ERFDFE, ER0401, DR0000 — **19/19 byte-identical PRE vs POST**.
- Group C — `--vcam` (the game camera system, Harry on the shipped input/camdat.json):
  THRF9FD, DR01FE, **APUFFFE (the vcam/ferris room)** — **3/3 byte-identical**.
- Positive control D1 — `--vcam` + a fixed camdat track yawDeg=90, pos [0,3,0]
  (`ctl90.json`): PRE vs POST **DIFFER (87761a7070d24d2433e0d3ec29623f76 vs
  68ed47a2c376b60d20573e79706ff933)** — the vcam-yaw-mirror fix (0f50ce8) is LIVE in
  POST and the harness is sensitive (not a false all-identical).
- Total: **22/22 identical + 1/1 control differing** — no shipped default camera moved.
- The predecessor's recorded PNG pairs re-md5'd by me and reproduced at HEAD:
  group A 8/8 identical (dummy fixed camdat pos [0,3,0] yawDeg 0); my POST fixcam-0
  renders byte-match the recorded B_post evidence for APUFFFE/DR0000/DR01FE/ER0401
  (abb8b789/74520e63/ddf9d6db/59eb4392).

## 5. Fixes made by W93-B3 (evidence dir only — no product code changed)

None needed on top of the previous round's two audit fixes (both re-verified by my
31/31 re-run): the `node:crypto` import in the audit, and the engine-twin env forcing.
Divergences found in the product code: **ZERO** — the 3 engine additions and the
camtrack page additions all verify verbatim against the decomp, and none moves any
shipped default camera.

## 6. Battery (this worktree, HEAD 807a19f, ALL re-run by me)

- `make clean && make -j4`: rc=0, **0 warnings** (and both PRE/POST A/B rebuilds 0 warnings).
- `node tools/tests/t2_camtrack_drivers_test.mjs` (stale-ref guard; auto-regenerated on
  the engine-binary mtime drift from my rebuilds): **3294 / 0 / 0**.
- `node tools/tests/camtrack_fixcam_audit.mjs`: **30/30**.
- `node tools/tests/camtrack_modelswitch_audit.mjs`: **11/11**.
- `node tools/tests/camtrack_dms_audit.mjs`: **14/14** — NOTE: this worktree
  sparse-excludes `glbs_all/`, and the audit boots glbs_all/THRFF03.glb (the map0_s00
  opening street). THRFF03.glb was fetched into the worktree's glbs_all/ (copied from
  the main corpus, the byte source of glbs_v33) so the default battery command runs
  verbatim.
- anims (the battery one-liner): **DONE only** — 0 ANIM FAIL.
- `node download/w93evidence/w93b2-fixcam-hostile/w93b2_camtrack_agree_audit.mjs`:
  **31/31** (re-run twice: after the clean rebuild and after the final HEAD rebuild).

## 7. Files

`AB_md5s.txt` (the 23-pair md5 manifest), `ctl90.json` (the D1 control camdat), 8 A/B
PNG pairs (pre/post), plus the predecessor's A_pre/A_post (8 rooms) and B_post/ab_
evidence PNGs — all small (dir total 432K).
