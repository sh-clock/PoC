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
