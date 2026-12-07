# tools_w86 — the W86-d consumer-audit evidence

The CONSUMER layer of the fixed-camera-angle audit (piece 4/4; the owner's
"closely check the fixed camera angles. They look incorrect in some cases"):
how the four programs PRESENT `SH1X.cameras` — the camtrack editor's
**Game cameras** panel, the PoC `--fixcam N` CLI, the camdat per-track
`fixCam` reference, and the wallpaper/lively engine twins.

## THE VERDICTS (what the evidence files show)

* `panel_before.json` / `panel_after.png` vs `panel_before.png` — the
  Game cameras panel BEFORE: the rows were DEFAULT light-gray OS buttons
  (`background: rgb(239,239,239)`, `border: 2px outset`, `color:
  rgb(0,0,0)`) in the dark theme, the menu `position: static` (it pushed
  the panel content), and the ONLY class marker was the row's own text
  "chase (zone preview)" — the owner could not tell a FIXED ANGLE from a
  MOVING-camera preview at a glance. AFTER (v1.4.4): the menu overlays
  (`position: absolute`), the rows are theme-styled, and the two classes
  are GROUPED under their own headers (FIXED ANGLES / MOVING-CAMERA
  PREVIEWS — grouped by each record's own `camMvType`) with the preview
  rows dimmed italic + the amber edge (`.ta-item.preview`), the tooltip
  says the class, and an added preview track is NAMED
  `"(moving preview)"`.
* `w86d_er0201_f0.png` / `_f1.png`, `w86d_dr01fe_f0.png`,
  `w86d_apu00ff_f0.png` — the `--fixcam` boot classes on real rooms:
  ER0201 index 0 (the room's ONLY true VC_MV_FIX_ANG, zone 28) boots
  SILENT; ER0201 index 1 (zone 25, a chase record) boots WITH the
  `note: ... MOVING-camera PREVIEW ... (this GLB: 1 true fixed angle(s)
  of 4 camera(s))` line; DR01FE and APU00FF (rooms whose zone table has
  NO VC_MV_FIX_ANG record for the booted chunk — `roomFixAngCount` 0)
  boot index 0 WITH the note (`0 true of 4` / `0 true of 2`). Behavior
  is unchanged — the same cameras boot; the note is the new print.
* `consumer_audit_plain.log` / `consumer_audit_asan.log` — the hostile
  gate (`tools_w86/camfix_consumer_audit.mjs`, 91/91 PASS on BOTH the
  plain and the ASAN/UBSAN build): 7 hostile GLBs (no cameras block /
  empty block / zone-only with+without the fixedAngles key / a LYING
  `roomFixAngCount` / a pre-W79-style INTERLEAVED single list / null-
  string-short-inf-non-object entries) against BOTH consumers — the
  panel (playwright: group headers at every class transition, row
  styling per record, the panel's list == the C twin's bootable set
  [INDEX PARITY — a third oracle re-implements the C skip rules over the
  GLB JSON], 0 page errors) and the C twin (`--fixcam` 0..9: the
  oracle's record boots at every valid N, clean error exits past the
  end, the note present IFF the record is not VC_MV_FIX_ANG, and the
  note's census counts the RECORDS' own camMvType — never the lying
  roomFixAngCount). Plus the camdat `fixCam` hostile round (OOB warned /
  non-finite dropped / line-track ignored / a valid preview reference
  resolves with the `[MOVING-camera preview]` marker).
* `asan_hostile_matrix.log` — the raw C-twin matrix (42 runs): every
  exit 0 or a clean exit 1, `asanerr=0` everywhere; the only UBSan line
  is the pre-existing `sh1_smoke.c:274` verbatim-port negative shift
  (identical on the unmodified base — `asan_base_fixcam0.log`, a clean
  ER0201 `--fixcam 0` run prints the same single line; the UBSan-recover
  build is the audit binary because the shift is a baseline class, not
  an audit finding).
* `fixcam_audit_30.log` — the pre-existing W70/W72 fixcam end-to-end
  gate still green on the modified editor (30/30 PASS: the one-click add
  carries the game-angle euler through eval + export + re-import, the
  sanitize clamps, the legacy camdat untouched).
* `stale_vs_current_wallpaper.log` / `stale_vs_current_lively.log` — the
  twins' STALE pre-W79 asset corpora vs the current glbs_v33: **60/60
  rooms have VALUE-IDENTICAL concatenated camera lists** (the pre-W79
  single `fixedAngles` == the W79 `[fixedAngles..., zoneCameras...]`
  concatenation, entry-by-entry: zone/camMvType/eye/watch/fovDeg). The
  CAMERA LAYER is not the staleness — the schema KEYS are stale (no
  `zoneCameras`, no `roomFixAngCount`; ER0201's `source` still
  map0_s02 vs the D3-fixed map5_s03) and the twins' engines (W79 parse
  present since 8b34f9c) parse both schemas into the same index space,
  so once the re-ripped GLBs land: same cameras, same indices, plus
  (a) `zoneCameras`/`roomFixAngCount` appear (inert to the engines —
  nothing reads `roomFixAngCount`), (b) ER01FC's zoneCameras z64
  SELF_VIEW preview's WATCH target changes ((62.8438, 0.85, 139.0) ->
  (64.6437, 0.8, 139.0), the ~34-deg -> ~16-deg down-aim correction —
  the unmerged W86-b math fix), (c) the D3 rebinds change the mapData/
  env/zone layers of the ER rooms (a different layer of the same GLBs),
  and (d) the W86-c LOOK-gate drops touch glbs_all rooms only — NONE of
  RSRFEFF/RSUFBFE/RSUFC00/RSUFCFE ships in the twins' 60, so no index
  shifts.

## THE FOUND BUG (the twin divergence, fixed in all three engines)

The C camdat parse took a hostile `fixCam: 1e999` (JSON -> strtod inf)
through the `JV_NUM` gate: `js_toint32(inf) = 0` (the ECMA-262 ToInt32
rule) -> the reference RESOLVED TO CAMERA 0. Both the JS twin
(camtrack.html `sanitizeTrack`: present + typeof number + `isFinite`)
and the Java twin (`CamtrackDoc.optionalClamp`: `instanceof Double` +
`isFinite`) DROP a non-finite reference (absent -> the authored fields
stand). The C (PoC `src/sh1_camdat.c`, wallpaper/lively twins) now drops
it too — see `consumer_audit_*.log`'s "the non-finite (1e999) reference
DROPPED" PASS lines. Well-formed camdats never carry it (no shipped
camdat in any of the four repos has a `fixCam` field at all); finite
indices map identically (index stability untouched).

## The scripts (up one level)

* `camfix_consumer_audit.mjs` — THE gate (91/91): builds the hostile
  GLBs, runs both consumers, asserts the parity. `node camfix_consumer_
  audit.mjs [--bin PATH] [--asan]`.
* `build_hostile_glbs.py` — a real room GLB with ONLY the
  `scenes[0].extras.SH1X.cameras` block rewritten (7 variants).
* `panel_probe.mjs` / `hostile_panel_probe.mjs` — the panel DOM/computed-
  style probes (the before/after + the hostile matrix).
* `glb_cameras_probe.py` — dump a GLB's SH1X.cameras schema.
* `stale_vs_current_cams.py` — the twins' asset corpora vs the current
  corpus, camera-list identity per room.
* `hostile_camdat.json` / `valid_camdat.json` — the camdat fixCam
  hostile/valid fixtures.

---

# W86-b evidence — the settled-camera MATH audit (piece 2 of 4)

Branch `audit/w86-math` (tasks W86-2, agent FixCamAuditB_w86).

## The independent re-derivation
`tools_w86/audit_math.py` — a FRESH port of the decomp settled-camera math
(written from the C sources, NOT from tools/camera_roads.py). Three passes:

  A. every SHIPPED SH1X.cameras record (glbs_v33 + glbs_anim: 167 records
     — 39 fixedAngles + 128 zoneCameras) re-derived at its own spot:
     ALL MATCH (< 2e-4 m, < 1e-3 deg).
  B. whole-table differential vs tools/camera_roads.settled_camera at
     identical inputs, all 43 overlays x every zone's sw-center spot
     (2312 spots): selections agree, ALL winner cameras match.
  C. all 591 camera_paths_table.json fixedAngles re-derived: ALL MATCH
     (6 isolated:true records — labelled, shadowed-everywhere zones).

## The MARGE arbitration point (the residual bug this wave fixed)
`tools_w86/probe_marge_point.py` — the divergence quantifier: the C measures
the MARGE clamp-road arbitration from pre_tgt_pos (vc_main.c:2397 — the
PRE-push would-be target, i.e. the current camera position at settle), the
tool had measured from the PUSHED point. Divergent on 113 winning CHASE+
MARGE spots (5x5 grid, all 43 overlays), up to 1.78 m (MAP1_S02 zones
13/14). NONE of the divergent spots is a shipped emission spot (all 88
GLBs re-derive byte-identically through glbs_extras_refresh.py --w70-cams;
camera_paths_table.json regenerates with 0 changed fixedAngles), so the fix
is latent-exactness for the shipped corpus and correctness for any future
re-emission.

## The GLB re-emissions on this branch (the prior W86-b wave, verified)
glbs_v33/{SU0203,DR0100,ER01FC}.glb + glbs_anim/SU0203.glb (BIN chunks
byte-identical, verified; only SH1X.cameras values change):
  - ER01FC zoneCameras zone 64 (the zone-declared SELF_VIEW road,
    map7_s00..s03 zone 64, VC_AREA_TINY): eye now the +170deg/+0.10 m
    branch (vc_main.c:1942-1946; config.extraViewMode defaults OFF —
    savegame.h:129 default Normal=false), watch now the FAR-WATCH pos
    (vc_main.c:1404-1407: watch_tgt_pos = far_watch_pos for SELF_VIEW;
    use_dist 2.8 m TINY, y = feet-0.8, vc_main.c:1706-1719/1783-1785).
    Render A/B: er01fc_selfview_MAIN.png vs er01fc_selfview.png —
    13.2% of pixels changed (the aim moves from ~34 deg below horizontal
    to the game's ~16 deg).
  - SU0203 zoneCameras zone 17 + DR0100 zone 10: the 512-iteration push
    fixed point (the old 8-iteration cap stopped mid-contraction; ~0.4 mm).

## ASAN/UBSAN (the 2 affected rooms)
asan_er01fc.log / asan_su0203.log / asan_er01fc_vcam.log —
CFLAGS "-g -O1 -fsanitize=address,undefined" (UBSAN in report-and-continue
mode): exit 0, ONE runtime error in each = the PRE-EXISTING
src/sh1_smoke.c:274 left-shift-of-negative (-2048 << 12, the seeded-age
computation) — fires identically on MAIN's build+GLB (C sources untouched
by this branch), the W84-a bug class (arithmetic-vs-logical shift on
negatives); out of this audit's scope, flagged for the next piece.
The matching shots: asan_er01fc_fixcam1.png / asan_su0203_zone17.png /
asan_er01fc_vcam.png.
