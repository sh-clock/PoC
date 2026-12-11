# W93-A — Billboard anchor-OT + fog G4-over-STP + GPU primitive limits (hostile verification)

Branch `audit/w93a-anchor-ot-fog-g4` (from `origin/main` @ 0b64a0d), commit `3cc59d0`.
All three items were ALREADY LANDED on main (W77 billboards, W78/W79 fog-STP, W77+W90e GPU
limits); per the brief each was verified HOSTILELY against the decomp and proven with
renders. **No engine-path divergence was found — zero behavior changes landed.** The only
source changes are three env-gated evidence toggles (default OFF = engine-verbatim) +
this evidence.

Battery on the branch: `make -j4` 0 warnings; t2 `3273/0/0`; fixcam `30/30`;
modelswitch `11/11`; anims `25/25` (RUN_ANIMS `--shot t=6,file=/dev/null`, only `DONE`).

---

## 1. Screen-aligned billboard/foliage sprites + ANCHOR-depth OT bucketing — VERIFIED VERBATIM

### Ground truth (silent-hill-decomp/src/bodyprog/gfx/billboard.c, Gfx_BillboardDraw 0x8005B62C)

| line | verbatim behavior |
|---|---|
| :263 | `temp_v0_2 = RotTransPers(&curBillboardInfo->position, &sxy, ...)` — ONE point per sprite is projected: the anchor (`position` = ring offset + height, set at :81-84) — the diamond's BOTTOM vertex |
| :264-266 | gate `temp_v0_2 > 32 && (temp_v0_2 << 2) < sp494` — OTZ (= SZ3>>2, `gte_stszotz sra 2`) must exceed 32 and the low-2-bits-cleared depth must be under the far cull |
| :130-133 | `sp494 = isFogEnabled ? MIN(0x79C << (otShift+2), fog.farDistance) : ...` — at otShift 1: `0x79C<<3` |
| :274 | `depthScaleFactor = Q12(sp498) / temp_a0` with `sp498 = ReadGeomScreen()` (=224) — the 1/z size law |
| :294-301 | `setXY4(x, y-2h, x+w, y-h, x-w, y-h, x, y)` — the screen-space diamond at the ANCHOR's projected SXY; w/h = `Q12_MULT(field_6/field_8, dsf)` |
| :329-332 (fog ON) | `addPrim(&ot->org[temp_v0_2 >> otShift], prio0/G4-veil/prio1/GT4)` — **the OT bucket is the ANCHOR's OTZ**, and the fog-veil G4 rides the SAME bucket (see item 2) |
| :338 (fog OFF) | `addPrim(&ot->org[temp_v0_2 >> otShift], poly_gt4)` — same anchor bucket |

Call sites pass the same `otShift` as the mesh path (`world/map.c:1424-1444` →
`func_80057090(&modelInfo, ot, otShift, ...)` at :1420); with `WorldGfx_Draw(1)` otShift=1
the billboard bucket = `OTZ>>1` = `Q8>>3` — the SAME bucket space as Gfx_MeshDraw's
`(MAX vertex SZ >> 1) >> 2` (bodyprog_80056D8C.c:855-874).

### PoC sites (already landed W77; verified line-by-line)

- `src/sh1_water.c:3633-3731` (render_frame MASK branch): `bbAnchor` = the quad's corner-3
  vertex (the converter's [top,right,left,bottom] emission = the engine's anchor);
  `cq8 = sh_f2i_sat(floorf(z*256))` (SZ3 Q8 truncating), `cq6 = cq8>>2` (OTZ),
  gate `cq6 > 32 && (cq8 & ~3) < farCullQ8`, `bucket = cq6>>1`; `farCullQ8 =
  MIN(0x79C<<3, fog far)` at :2317-2319 — **all four verbatim**. Non-cluster MASK quads
  bucket on the MAX vertex SZ (Gfx_MeshDraw rule, bodyprog_80056D8C.c:707-718) — the W89 fix.
- `src/sh1_render.c:1229-1281`: the diamond rebuild at the anchor's snapped SXY with
  `dsf = (H<<12)/zq8`, `w = (hwQ8*dsf)>>12`, `h = (hhQ8*dsf)>>12`,
  `oT/oR/oL/oB = (x,y-2h),(x+w,y-h),(x-w,y-h),(x,y)` — verbatim :274-301; and the whole
  diamond carries the anchor's depth (one depth per sprite — the engine never gradients it).

### A/B render proof (THRF9FD, the shipped foliage room — 27 BILLBOARD* cluster nodes)

Camera: fixed track at `(-256.2, 1.6, 108.5)`, yaw -150.7°, pitch +5.6°, aimed at the
BILLBOARDS_g2 cluster canopies over the TREE02 trunks (see `w93a_t1_tree_camdat.json`).

| pair | diff px | meaning |
|---|---|---|
| `w93a_t1_after_anchor.png` vs `w93a_t1_before_mean.png` (FOGPOC_BBOLD=1) | **176 px** (bbox x 109..189, y 26..108) | the corner-MEAN bucket (the pre-W77 rule) mis-layers the canopy against the trunk; the ANCHOR rule (engine) is correct |
| anchor vs `w93a_t1_before_static.png` (FOGPOC_BBOLD=2) | **12133 px** (bbox x 34..236, y 0..119) | the frozen static quad geometry (the pre-W77 converter look) vs the engine's camera-facing diamond rebuild |

The 176-px flip region is the canopy-vs-trunk overlap: with the mean the sprite is bucketed
up to ~10 buckets too far back (mean sits half a diamond height behind the anchor, ~0.15-0.3 m
at this range = 5-10 buckets at 32/m), so trunk pixels show through the leaf holes.

Evidence: `w93a_t1_*` (3 full 320x224 PNGs + 3 crops), crops of the flip region included.

**Hostile note (why the first mean-attempt rendered 0 diff):** the W77 rebuild flattens all
four diamond corners' z to the anchor (sh1_render.c:1277-1281 "one depth per sprite"), so a
naive "average the corners" A/B is vacuous BY CONSTRUCTION — the honest pre-W77 mean must
read the static quad's per-corner z (kept via the BBOLD==1 branch before flattening). This
is itself a correctness property: in the PoC the anchor rule is enforced twice (bucket key
AND per-diamond z), matching the engine's single-anchor semantics.

---

## 2. Fog G4 blending over STP holes — VERIFIED VERBATIM

### Ground truth

- `bodyprog_80056D8C.c:851-869` (enum!=0) and `:1153-1166` (enum-0): when the prim carries
  the STP bit (`prim->bits1.flags & (1<<15)` — the ripper's `_STP` material suffix), the
  addPrim order is `prio(0,0)`, `poly1/poly2` (the **fog G4, setSemiTrans(1)**), `prio(1,1)`,
  `poly3` (the opaque textured GT4) — all at the quad's own bucket `tag[(field_18 >> otShift) >> 2]`.
  `addPrim` is a HEAD insertion (psyq/libgpu.h:247 `setaddr(p,getaddr(ot)), setaddr(ot,p)`),
  so within the bucket the LAST added draws FIRST: **GT4 first, then the veil G4 ON TOP** —
  over the whole quad INCLUDING the 0x0000 punch-through texels (STP holes do NOT occlude
  the fog). The non-STP class (:870-879/:1171-1179) is the veil-UNDER semi-trans form.
- The billboard twin: `billboard.c:303-335` — identical prio/G4/GT4 addPrim ladder at the
  anchor bucket, `setSemiTrans(poly_g4, 1)`.
- Blend mode: `setSemiTrans(p, 1)` = **ABR-1 = B+F, saturating in 5-bit** (the DR_MODE set
  right before it in the OT carries tpage 0x20=32 whose bits 5-6 = 01 = ABR-1, with DTE=1 —
  `bodyprog_80055028.c:128-131` (`SetDrawMode(mode,0,1,0x20,NULL)` after the full-screen
  fog overlay G4 at `ot->org`) and `:164-166`). The full-screen fog wall itself is the same
  ABR-1 G4 at `org[ORDERING_TABLE_SIZE-1]` (:120-127,150-160).

### PoC site (landed W78/W79; verified)

`src/sh1_raster.c` `raster_tri` `ta == 0` branch (now :746-783): the hole takes the veil —
`v5 = quantize8(ocol, dither, x, y) >> 3` (the untextured gouraud dither-LUT pass) then the
ABR-1 saturating 5-bit add `min(31, B5+V5)` with 5→8 replication — the exact two-step GPU
form. Textels keep the fused fogged composite; the water family's zero-veil guard skips via
`orr|og|ob`.

### Render proof (THRF9FD day fog, `w93a_t2_stp_camdat.json`, camera at (-250.5,1.6,100) over the THR0004F_pal14_STP fence line)

| pair | diff px | mean delta/pixel (r,g,b) |
|---|---|---|
| `w93a_t2_veil_on.png` vs `w93a_t2_veil_off.png` (FOGPOC_STPVEILOFF=1, the pre-W79 hole-skips-veil behavior) | **25453 px** (bbox x 0..319, y 0..168) | **+61.69 / +58.99 / +64.66** |

25453 see-through (0x0000-CLUT) hole pixels of the STP fences/canopies each receive the
veil add — i.e. the fog G4 blends ON TOP of the STP holes (the holes do not occlude it),
at the engine's day-preset veil magnitude (~5-bit 7-8/31 ≈ 60/255 at this range). Crops:
`w93a_t2_veil_crop.png` / `w93a_t2_noveil_crop.png`.

---

## 3. GPU 1024x512 primitive limits — the remainder beyond the landed 11-bit wrap — AUDITED, NO DIVERGENCE

Landed already: the `|dx| >= 1024 / span >= 512` reject (W77, `sh1_raster.c:441-464`,
`GPU_MAX_PRIMITIVE_WIDTH/HEIGHT`) and the 11-bit signed vertex wrap (W90e,
`sh1_raster.c:367-410`, wrap-then-cull, the offset added after — swanstation's load order).

### The drawing-window audit (this task's remainder)

- **Engine draw areas/offsets (verbatim):** `env_effects.c:22-27` —
  `D_800AE5A8[3] = { {0, 32, 320, 224}, {0, 256, 320, 224}, {320, 256, 320, 224} }`
  (NTSC; SCREEN_FRAMEBUFFER_Y_INTERLACED=32, FRAMEBUFFER_HEIGHT_PROGRESSIVE=224,
  screen/data.h:15-25) and `D_800AE5C0` draw offsets `{{160,144},{160,368},{480,368}}`
  (env_effects.c:28-35) — the offsets ARE the area centers (160=320/2, 144=32+224/2).
  `GsDRAWENV.clip.h = FRAMEBUFFER_HEIGHT_PROGRESSIVE` always (draw.c:47-54) — the drawing
  area stays 320x224 even in the 480i interlace (the 448-row weave is presentation).
- **PoC equivalence:** the PoC engine raster is 320x224 (fb == drawing area; the drawing
  offset (160,144) ↔ the PoC's (160,112) center are the same center-relative mapping), so
  the raster bbox clamp `sh1_raster.c:466-474` (`minx<0→0 … maxx>=fb->w→fb->w-1`) IS the
  per-edge drawing-window scissor (swanstation clips spans to the drawing area per-edge,
  it does not reject); `--res` supersamples the same logical window (fb edge == window
  edge), and the blitters (snow/rain/TV/fx) clamp per-pixel to the same bounds.
- **The scratch-area DR_AREA ladder** (`func_8005E414`, env_effects.c:233-276: scratch
  {320,256,320,224}+offset (480,368) at bucket 2047, main buffer at org[orgIdx]) affects
  only the 2D background-effects composite, not the 3D drawing window — noted, no PoC
  counterpart needed (the 3D prims draw under the main-buffer area/offset).

### Probe (THRF9FD near-plane stretch cam, `w93a_t3_stretch_camdat.json`: camera (-257.35,1.0,109), yaw 180°, flush to the THR0004F fence)

Rendered `w93a_t3_stretch_windowclip.png` with `FOGPOC_WRAPDBG=1 FOGPOC_LIMITDBG=1`:
- **10 corner wraps** (`w93a_t3_wrapdbg.log`): CPU-authored billboard-diamond corners at
  center-relative x=+1202..+1304 → two's-complement 11-bit wrap to -744..-846 (the corner
  mirrors across the screen center — the notorious PS1 close-sprite blowup; the GTE-fed mesh
  verts saturate instead and never wrap).
- **10 primitives rejected** by the 1024x512 size limit (`w93a_t3_limits.log`, the new
  `FOGPOC_LIMITDBG` counter): post-wrap spans 1626-1869 px engine — dropped, not clipped,
  exactly the console/swanstation behavior.
- The surviving stretched quads clip per-edge at the fb edge (= the drawing window
  {0,32,320,224}); nothing paints outside the window; the frame renders cleanly.

### Files

`pngdiff.py` (the filter-complete PNG differ used for all numbers above), the 3 camdats,
6 full PNGs + 5 crops, the 2 probe logs.

## Verdict

All three renderer behaviors match the decomp verbatim; the two evidence toggles
(`FOGPOC_BBOLD`, `FOGPOC_STPVEILOFF`) and the `FOGPOC_LIMITDBG` counter are diagnostic-only
(default engine path untouched — the t2/fixcam/modelswitch/anims batteries all green on the
branch). Merge-ready; no behavior changes for the primary to review beyond the toggles.
