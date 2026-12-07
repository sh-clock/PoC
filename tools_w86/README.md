# tools_w86/ — the W86-a camera DATA-layer audits (task W86-1)

The owner flagged "closely check the fixed camera angles. They look
incorrect in some cases" — some perfect, others wrong. This directory is
audit piece 1 of 4 (the DATA layer): the verbatim chain
decomp `camera_paths.{h,inc}` -> `tools/gen_camera_table.py` ->
`tools/camera_paths_table.json` -> `tools/room_env_table.json` overlay
binding, re-derived with INDEPENDENT parsers (no shared code with
`tools/camera_roads.py`, the parser under audit).

Both tools re-run green against PoC main @ 26eee36 / decomp @ ae9ba34:

```
python3 -I tools_w86/audit_table.py   --decomp /path/to/silent-hill-decomp
python3 -I tools_w86/audit_binding.py  --decomp /path/to/silent-hill-decomp
```

Full outputs: `table_report.txt` / `binding_report.txt`.

## 1. The table verbatim audit (`audit_table.py`) — CLEAN

Independent tokenizer (brace-depth scan), independent VER_USA preprocessor,
float32-EMULATED decode (`Q4(x) = (s32)(x*16)`, `Q8_ANGLE(deg) =
(q0_8)CLAMP((s32)((deg/360)*256),0,255)` — fixed_point.h:30-31/263-264/
303-304/462-463), field-presence audit, bitfield range audit.

* **Census**: 43 files / 2355 records / 43 `VC_RD_END_DATA_F` terminators /
  2312 zones / 591 FIX_ANG — exactly the table's census and the W70
  expectation.
* **Field diff**: ALL 30,615 field comparisons (2355 records x 13 C fields,
  sw/rd arrays, hy fields, fix_ang, flags-as-sets, enums, end) IDENTICAL.
* **Hash proof**: all 43 per-overlay canonical sha256 hashes IDENTICAL
  (aggregate ff5ddc96d9c29041).
* **Structural**: no records with missing fields (so camera_roads'
  drop-on-missing-numeric-field branch is dead for this data); zero
  float32-vs-float64 decode deltas (the float64 arithmetic in
  `camera_roads._q4/_q8` is provably exact for every literal in the
  tables); zero bitfield range violations (all hy fields inside the s8 Q4
  window [-8, 7.9375] of structs.h:58-60; no angle outside q0_8).

**Verdict: `camera_paths_table.json` is a verbatim copy of the VER_USA
decomp data. ZERO mismatches.**

## 2. The unit/field semantics — VERIFIED

* `lim_sw`/`lim_rd` are raw Q4 in the C initializers; the game compares
  them against Harry's q19_12 position via `Q4_TO_Q12` (`<<8`) —
  vc_main.c:1006-1019. The table's decoded floats = raw/16 meters, i.e.
  the Q4 grid the game actually runs. CORRECT.
* `fix_ang_x/fix_ang_y` are Q8 angles, 256 = full turn, stored 0..255
  (Q8_ANGLE, fixed_point.h:462-463), read back via
  `Q12_ANGLE_FROM_Q8` (`<<4`, 4096 = full turn) — vc_main.c:1433-1434,
  1965-1966. The table's decoded degrees = q8*360/256. CORRECT (the s8
  `q0_7` storage reinterpretation is exactly one full turn mod 4096 —
  provably identity after the sin/cos period; verified).
* The struct field set (structs.h:50-65) is fully covered; `cam_mv_type`,
  `mv_y_type`, `rd_type`, `area_size_type`, `lens_flare` defaults for
  ABSENT fields = the C zero values (enums.h) — and no record omits any
  field anyway (verified).

## 3. The overlay->room binding audit (`audit_binding.py`) — CAMERA-CLEAN

Re-derived the whole binding from the decomp's own transition graph:
e_MapIdx (map.h:26-71), MAP_INFOS TAGs (map_info.c:515-531),
per-overlay `.mapInfo` (src/maps/mapN_sXX/header.c), every
`SysState_LoadOverlay`/`SysState_LoadRoom` event (710 walked; the landing
mapPoint at game_sys_states.c:618, chunk = floor(pos/40), room =
TAG + %02X%02X signed hex via ConvertHexToS8, world/map.c:415-416/426-469),
then walk-streaming propagation (the overlay stays active while the tag
grid streams — WorldMap_MakeGrid scans one tag, world/map.c:386-424).

* **All 493 rows checked.** 272 event-covered: 236 bind EXACTLY the
  derived overlay, 36 differ ONLY inside a content-identical overlay
  group. 217 more reached by walk-streaming propagation. 4 unreachable
  islands (RSRFD03, RSUFF05, RSUFF06, THRF908) are family-trivial.
* **THE KEY STRUCTURAL FACT** (proven by hash grouping): the 43 camera
  tables collapse into 14 DISTINCT contents; every room-grid TAG has
  exactly ONE content — except "ER" (the two families of map_info.c:525-
  526: 7 town overlays vs MAP7). So an overlay-label disagreement can only
  matter for the ER family split or a cross-TAG binding.
* **Zero cross-TAG rows** (every room's overlay is of the room's own
  family), **zero cross-family multi-binders**, and the **ER z-split
  re-derives exactly** (MAP7 serves z=-4..-1: 37 rooms + the ER02FC
  island; town serves z=0..2: 20 rooms + the ERFE00 island — the
  W80-D3/W81-a4 rows ERFFFE->MAP7_S01, ERFFFF->MAP7_S01,
  ER04FF->MAP7_S02, ER0000->MAP2_S01, ER02FD->MAP7_S02, ER0201->MAP5_S03
  all confirmed).
* **VERDICT: zero camera-content binding mismatches.** The 36 label-level
  disagreements (e.g. THR0001 table=MAP0_S01 vs derived=MAP2_S00 — the
  street-representative vs the house-interior overlay) are proven
  camera-equivalent by content hash; they affect only the cosmetic
  `SH1X.cameras.source` label.

## 3b. HONEST RESIDUE — the ENV-layer rows (NOT cameras; the re-verify pass)

`audit_binding.py` was extended in the re-verify pass with an
`[ENV-LAYER RESIDUE]` section (see the regenerated `binding_report.txt`).
The 36 label-level disagreements are camera-equivalent, but the overlay row
ALSO carries the env metadata (field16/field17/presetIdx/particleCompile/
weather — derived from the overlay's `header.c` + `particle.c:64-73
MAP_PARTICLE_HAS_*` + `effects.c:220-267`) and drives the SU water /
fire / glass FX emission (`ipd2gltf.py:_OVERLAY_ENV_FX`/`_room_env_fx`,
resolved per room from this very binding). Re-derived at the LABEL level:

* **5 overlays are NEVER activatable in VER_USA retail** — `MAP1_S04`,
  `MAP2_S03`, `MAP4_S00`, `MAP4_S06`, `MAP6_S05` (no `SysState_LoadOverlay`
  event targets them, all 115 surveyed; the boot is `GameBoot_MapLoad(
  MapIdx_MAP0_S00)`, title.c:309; the ONLY other mapIdx writers are the
  LoadOverlay events, game_sys_states.c:630, and
  `GameBoot_SavegameInitialize(0, ...)` — every caller passes 0,
  title.c:304 + item_screens_2.c:301). Four table rows bind them:
  `SU0000→MAP1_S04`, `THR0000→MAP2_S03`, `SPR0000→MAP4_S00`, `APU0000→
  MAP6_S05` (the last is env-identical to its real server, so harmless).
* **8 rows ship an env signature the game cannot produce there** (the
  table overlay cannot serve the room AND its signature differs from
  every possible server): `RSUFDFE` (none vs snow+rain), `SPR0000`
  (none vs snow), `SPU0000` (field17 0 vs 6 — the weather-mode selector,
  map.h:448 + `Particle_EnvironmentSet` particle.c:3733), `SU0000`
  (none vs rain / {9,9}+none — genuinely contested, also loses the
  WATER.TIM FX branch), `THR0000` (none vs snow), `THRF905/THRF906/
  THRFB05` (snow vs snow+rain — the intro block is `MAP0_S00`-only).

**This is an env/EXTRAs-layer fix, deliberately NOT done in this PR** (the
camera audit ships tools + proof only): fixing it properly needs the
contested-rooms policy (the table's `alternates` mechanism), the SH1X.env
re-emission for ~8 rooms (glbs_extras_refresh.py), and the twins re-sync —
the emission-layer agent (fleet pieces 2-4) should fold it in; the
derivation for every row is one `tools_w86/audit_binding.py` run.

## Conclusion for the fleet

The DATA layer is NOT the bug class for "wrong fixed cameras". The
remaining candidates live downstream: the stale wallpaper/lively GLB twins
(pre-W79 schema + pre-D3 bindings — the primary's leading hypothesis,
WORKLOG W80 section), or the emission/runtime layers (audit pieces 2-4).
The env residue above is real but is NOT the owner's camera complaint
(the camera content of every one of those 8 rows is proven correct).

## Verification runs (the original pass + the re-verify pass, PoC worktree @ 26eee36)

* `tools_w86/audit_table.py`: CLEAN (re-run in the re-verify pass — census
  43/2355/43/2312/591, ALL 30,615 field comparisons IDENTICAL, all 43
  per-overlay hashes IDENTICAL).
* `python3 -I tools/gen_camera_table.py --decomp <decomp>`: reproduces
  `tools/camera_paths_table.json` **BYTE-IDENTICAL** (sha256
  5c53ddba2ba0497fe2ac7c0a7b459e7caa9f6673ec7bc0c204607c27aca4d3f1) —
  the generator loop is closed end-to-end.
* `tools/tests/audit_camera_verbatim.py --decomp <decomp>`: **PASS**
  (43/2355/2312/591; 0 missing / 0 extra / 0 mismatches).
* `tools/tests/camera_audit_run.sh` (after `node camtrack_audit.js
  ../camtrack.html camtest_tracks.json /tmp/js`): **ALL 30 TRACKS
  MATCH** (12,030 rows; worst rel err 8.41e-07 <= 3e-05).
* `make -j4`: 0 warnings / 0 errors; `--fixcam 0 --shot t=0` renders OK on
  THRF9FD / HP0003 / SU0300.
* ASAN/UBSAN (`-fsanitize=address,undefined -fno-sanitize-recover=all`):
  CLEAN on THRF9FD / HP0003 / SU0300 `--fixcam 0 --shot t=0` renders
  once the two PRE-EXISTING formal-UB shift sites are excluded
  (`-fno-sanitize=shift`): src/sh1_smoke.c:274 `(int32_t)(diff)<<12`
  and src/sh1_mapdata.c:247 `(h&7)<<29` — deliberate PS1-ism bit-packing
  (results correct on the shipping gcc build — the 30-track audit passes
  bit-for-bit), both present identically on main, NOT touched by this
  audit; left for the runtime-layer agents with file:line.
