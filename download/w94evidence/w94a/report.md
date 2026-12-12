# W94-A RENDER_B — the renderer remainder: CLUT/TWIN pipeline, 480i verification, particle blitter GPU semantics

Agent: `RenderB_Agent_w94a_CLUT480i` · Branch: `audit/w94a-renderb` · Base: `302f415` (PoC main v33.172)
Landed: `e3c6329` (item 3 fill rule, the prior window of this same agent; re-verified end-to-end this window) ·
Evidence: `/home/z/my-project/download/w94evidence/w94a/` (+ `verify2/` = this window's independent re-verification; identical copy committed in-repo at `download/w94evidence/w94a/`).

## VERDICT SUMMARY

| Item | Verdict | One line |
|---|---|---|
| 1. CLUT / 4-8bpp / texture-window (TWIN) pipeline | **CLOSED-BY-DESIGN** (no TWIN exists in SH1; the CLUT pipeline is split emission-time RGBA / runtime live-tile, both bit-proven) | SH1 NEVER issues a texture-window command — every animated texture is a VRAM live-tile re-draw or a sprite-sheet u/v flip; both are already implemented verbatim and bit-accurate. |
| 2. Interlaced 480i | **CLOSED-BY-DESIGN for the room renderer** (gameplay is 320x240 progressive; the interlaced screens are 2D-image UI screens outside the room-render scope, and their field/weave scanout semantics are ALREADY landed as `--interlace`, W80/W89, re-proven this window) | The 3D gameplay path is `Screen_Init(SCREEN_WIDTH, false)` — non-interlaced; interlace appears ONLY on the title/paper-map/item/credits/logo full-screen 2D screens. |
| 3. Particle blitter GPU semantics | **IMPLEMENTED (top-left fill rule, e3c6329)** + **CLOSED-BY-DESIGN (dither LUT, no per-pixel depth — both already exact)** | The E-10-1 top-left integer-lattice coverage ported to the four legacy fx blitters; dither LUT + ABR proven exhaustively equal to swanstation; no particle blitter has (or ever had, post-W89) a per-pixel depth gate. |

Nothing else changed: no GLB/corpus/camera edits (fixcam 30/30 re-verified; the A/B shows the 17 fx-free rooms byte-identical and every other room's delta confined to the fx paint regions).

---

## ITEM 1 — CLUT / 4-8bpp / texture-window (TWIN): CLOSED-BY-DESIGN

### 1a. The game NEVER sets a texture window (hard evidence)

Full-corpus greps of the decomp `src/` (the ground truth):

- `SetTexWindow` / `setTexWindow` / `DR_TWIN` / `GetTexWindow`: **0 call sites** (the only `twin` word hits are the Twinfeeler enemy; the API exists in `include/psyq/libgpu.h:288/:608/:791/:806` and is never used).
- The ONLY `DRAWENV`s the game builds:
  - `src/main/main.c:67-71` `g_MainDrawEnv` — sets `clip`/`dtd`/`isbg` only; `.tw` stays the zero default = no mask = full 256x256 page (the identity window).
  - `src/bodyprog/gfx/lens_flare.c:548` `GetDrawEnv(&drawEnv)` + `:557` `SetDrawEnv(&packet->env_6C, &drawEnv)` — the water live-tile path re-puts the CURRENT (default) environment; the TWIN it carries is the default identity.
- No raw `GP0(0xE6)` writes outside libgpu (the one `0xE6` byte in `bodyprog_80055028.c:40` is unrelated data; verified by reading).

swanstation ground truth for what a TWIN is and what the default does:
- `src/core/gpu.cpp:1478-1497` `GPU::SetTextureWindow` — `mask_x/y`, `offset_x/y` → `and_x = ~(mask*8)`, `or_x = (offset&mask)*8`.
- `src/core/gpu.cpp:121` — GPU reset calls `SetTextureWindow(0)`: mask 0/offset 0 = `and_x=0xFF`, `or_x=0` = **identity**.
- `src/core/gpu_sw_backend.cpp:86-88` — the per-texel application `(texcoord_x & window.and_x) | window.or_x`.

**Conclusion: with the game never touching TWIN, the GPU-side texture window is the identity for every frame of SH1. A runtime TWIN path would be dead code (efficiency commandment 7).**

### 1b. Where CLUT decoding happens in OUR pipeline (the audit answer)

Two paths, matching the game's own split:

1. **Static room/effect textures — CLUT decoded at GLB-EMISSION time.** `tools/ipd2gltf.py:3903-3953` `TimFile.decode`: 4bpp low-nibble-first (:3920-3923) / 8bpp low-byte-even (:3924-3929, the swanstation `(u%2)*8` select, `gpu_sw_backend.cpp:110` cited in-code), palette lookup, BGR555→RGB888 by PS1 DAC bit replication `v<<3|v>>2`, and the exact alpha rules (`c==0` → 0; STP-set → 127, the `gpu_sw_backend.cpp:124` full-16-bit zero test, D-F1). The GLB embeds the RGBA PNG; the runtime samples RGBA — correct because the game only ever re-points CLUTs at room-load time (`fs_queue.c:663/:674` `LoadImage` of the TIM blocks) and never re-points a live room texture's CLUT mid-game (the only runtime VRAM writes are listed in 1c).
2. **The runtime-animated textures — CLUT decoded at RUNTIME, verbatim.** The GLB carries the verbatim DR_WAVE TIM (`SH1X.envEffects.waterRefract`: 4096 raw 4bpp bytes + the 2 CLUT rows, `ipd2gltf.py` emission, `sh1_scene.c:1401-1440` decode into `g_drWaveIdx`/`g_drWaveClut`), and `sh1_water.c:159-181` `fx_water_tile_update` regenerates the live 32x32 tile per frame exactly as `func_8008E5B4` does. (Same contract for the fire/glass/acid/smoke/TV sheets: verbatim nibbles + CLUT rows compiled in or from the GLB EXTRAs.)

The runtime texture sampling is GPU-verbatim: `sh1_raster.c:397-404` `tex_sample_engine` (the u8 texcoord `Truncate8` wrap at 256 + the modulo-tw wrap, documented as the TWIN-mask-equivalent for standalone textures — identical for every in-bounds UV the game's meshes use, `sh1_raster.c:362-396` the v21 DuckStation DDA).

### 1c. The concrete in-game effects (the "at least 2" verification) — none uses TWIN

**Effect 1 — the water scroll (DR_WAVE live tile).** Decomp `lens_flare.c:530-613` `func_8008E5B4`: every frame the light stands inside a water zone, TWO `POLY_FT4`s re-draw the 32x32 live tile at VRAM `(832,224)` (`D_800AFDA4`, :541) — `poly[0]` opaque `u 0..32, v (ctr>>1)&0x1F..+32`, `poly[1]` semi additive (tpage 45 = 4bpp page 13, ABR-1) `u ((ctr+1)>>2)&0x1F..+32, v 8..40`, `ctr = D_800AFDAC` (:542, `++` :559-562), CLUT rows `(224,0)/(224,1)` = `WATER_CLUT_X/Y` NTSC (`lens_flare.c:19-23`), DR_WAVE.TIM loaded by `env_effects.c:202`. **The scroll is u/v offsets into a VRAM re-draw — the texture window is never involved.** The waterfall sheet (`func_8008E794`, `lens_flare.c:664-673`) uses STATIC `u 64..127, v 0..31`, CLUT row +1 — no scroll at all.
  *Proof (re-run this window, exit 0):* `python3 /home/z/my-project/download/w94evidence/w94a/w94a_water_clut_chain_proof.py` →
  `idx array: 0 mismatches of 8192 texels vs the disc TIM decode` / `CLUT row 0: IDENTICAL (16 entries)` / `ctr=0 live tile: 0 mismatching pixels of 32x32` — the GLB payload == the disc TIM == the composite, i.e. the runtime tile regeneration is bit-accurate.
  *Render proof (this window, `verify2/`):* SUFFFE `t=1` vs `t=2` = **1722 px differ** (the droplets animate); `t=1` vs `FOGPOC_NOWATER=1` = **599 px differ** (the sheet is present). DR01FE pool floor renders in the A/B set (below).

**Effect 2 — the fire animation.** Decomp `fire.c:153` `field_B = Rng_GenerateUInt(0,1) + Rng_GenerateInt(0,2)*2` (4 frames) + `:176-181` the per-frame packed UV selection (`u0 = 0/64` by `field_B >= 2`, the `0x020E8000/0x020EC000` v bands) — **a 4-frame sprite-sheet flip, NOT a TWIN scroll**. The FIRE.TIM sheet lands at VRAM (832,120) 4bpp, CLUT rows (224,8)/(224,9) (`env_effects.c:209-212`, `sh1_fire.c:36-53` header records the full decode).
  *Proof:* `python3 tools/tests/check_firetex_faithful.py glbs_anim/SU00FF.glb` → `SU00FF: fireTex BYTE-FAITHFUL to fire_tim_data.h (128x136 4bpp + 2 clut rows)`.
  *Render proof (this window, `verify2/`):* SU00FF with a camera on the emitter — `t=4` vs `t=8` = **7273 px differ** (the flames animate); `t=4` vs `--no-fire` = **2108 px differ** (the fire is present). The dither A/B: `--dither` vs `--no-dither` = 14359 px differ (the DTE pattern is in the flame region — `verify2/w94a_dith_{on,off}_fresh.png`).

(Also live-rendered this window: `clut_8bpp_decode_test.py` PASS — the 8bpp CLUT fetch == swanstation's. The other runtime VRAM writers — the TV noise sheet (W83), the twinfeeler/map6_s02 enemy textures — are respectively landed with their own batteries and out of the room-render scope (no chara rendering yet).)

---

## ITEM 2 — Interlaced 480i: CLOSED-BY-DESIGN for the room renderer

### 2a. The decomp verdict: gameplay is 320x240 PROGRESSIVE; interlace only on 2D image screens

- The gameplay init: `src/bodyprog/sys/game_main.c:81` `Screen_Init(SCREEN_WIDTH, false)` — **non-interlaced**. `Screen_Init` (`src/bodyprog/screen/draw.c:32-54`): `GsInitGraph2(w, h, isInterlaced|(1<<2), 1, 0)` + `GsDefDispBuff2` + `GsDISPENV.screen.h = GsDRAWENV.clip.h = FRAMEBUFFER_HEIGHT_PROGRESSIVE` (224 NTSC).
- The constants: `include/bodyprog/screen/data.h:11-17` `SCREEN_WIDTH 320` / `SCREEN_HEIGHT 240` / `FRAMEBUFFER_HEIGHT_PROGRESSIVE 224` (NTSC) — with `FRAMEBUFFER_HEIGHT_INTERLACED (224*2)` defined for the OTHER mode.
- NTSC never calls `SetVideoMode` (`src/main/main.c:85-87`: PAL-only `#if VERSION_REGION_IS(PAL) SetVideoMode(MODE_PAL)`); `main.c:89` `ResetGraph(3)` (reset+init, no interlace).
- **Every `isInterlaced=true` call site is a full-screen 2D image UI screen, never the 3D room render** — each pairs with a matching `Screen_Init(..., false)` restore:
  `title.c:104` (title), `paper_map.c:221`, `events_util.c:516`/`:1173` (the paper-map pickup screens), `map0_s01_events.c:798` (the OldTown map pickup), `item_screens_2.c:117`/`:280` (item inspection), `credits.c:215` (`Screen_Init(512, true)` — the STF roll), `b_konami.c:33` (`Screen_Init(SCREEN_WIDTH*2, true)` — the 640x448 Konami logo). The interlaced framebuffer lives at VRAM y=32 (`SCREEN_FRAMEBUFFER_Y_INTERLACED`, `data.h:22-27`).

### 2b. swanstation's interlace path (the ground truth the engine models)

- GP1(0x08) display-mode bit 5 = `vertical_interlace` (`gpu.cpp:1158-1171`).
- CRTC: `cs.display_height = (vertical_visible_end - vertical_visible_start) << height_shift` (`gpu.cpp:714-715`); NTSC active 16..256 (`gpu.h:55`) → the 480i texture is 480 rows.
- Scanout: `GPU_SW::CopyOut15Bit` interlaced branch (`gpu_sw.cpp:337-341/:350-351`) — the field's rows at `dst_ptr + (field ? dst_stride : 0)`, `rows = height >> interlaced_shift`.
- Draw side: the `dfe=0` hidden-field skip (`gpu_sw_backend.cpp:230-233` rectangles, `:363-364` spans — `interlaced_rendering && active_line_lsb == (y&1)` → skip).

### 2c. The PoC state: already landed + re-proven this window

The engine carries the complete interlace presentation semantics since W80/W89, default OFF (the rooms are 240p): `src/sh1_raster.c:118-201` (the 2h-row buffer, the hidden-field blit, the field scanout, the weave) + `:203-254` (the combined 4:3 presentation, PAR 1.8667 weave / 0.9333 fields), CLI `--interlace` / `--interlace --aspect43` (the in-repo `--help` text already cites `game_main.c:81` and the swanstation lines).

**The static-identity proof, RE-RUN THIS WINDOW (the exactness claim of `sh1_raster.c:241-247`):**
```
./fog_poc --glb glbs_anim/ERFDFE.glb --no-camdat-env --shot t=6,file=...plain.png --aspect43
./fog_poc --glb glbs_anim/ERFDFE.glb --no-camdat-env --interlace --aspect43 \
          --shot t=6,file=...w1.png --shot t=6,file=...w2.png      # the static two-shot run
md5sum: plain == w2_480i == 4dd6240b1647c3187488ce6f86805a3f       (also == w1_odd == w2_even)
```
`floor(floor(Y*448/480)/2) = floor(Y*224/480)` — the weave presentation of a static field pair is pixel-identical to the plain 240p presentation (files: `verify2/w94a_interlace_identity_{plain,weave480i}.png`, both 640x480, pngstat non-blank).

**Verdict:** the room renderer must NOT be 480i (the gameplay path never enables interlace — implementing it would be an accuracy regression); the interlaced 2D screens are out of the room-renderer's scope (the PoC has no title/paper-map/item screens), and their GPU semantics are already faithfully available through `--interlace` with the identity proven. CLOSED-BY-DESIGN, no new code.

---

## ITEM 3 — Particle blitter GPU semantics: fill rule IMPLEMENTED; dither LUT + no-depth CLOSED-BY-DESIGN (already exact)

### 3a. Top-left fill rule — IMPLEMENTED in `e3c6329`, independently re-verified this window

The commit (landed by the prior window of this agent, branch pushed) added `fx_tri_covers_px` (`src/sh1_raster.c:294-339`) — the E-10-1 top-left integer-lattice coverage (canonicalize V1/V2 on negative area; `w_i >= 0`; on-edge tie-breaks accept TOP/LEFT, reject RIGHT/BOTTOM) — and replaced the old pixel-center all-inclusive `((px+0.5,py+0.5) any-sign)` test in the four legacy fx blitters: `fx_blit_gouraud_tri` / `fx_blit_sprite_quad` (`src/sh1_lens_flare.c`) and `fx_blit_water_quad` / `fx_blit_wsheet_q4` (`src/sh1_water.c`), with the UV/color planes now evaluated at the SAME integer sample (the GPU's DDA lattice).

Ground truth (all read and verified this window):
- The quad split `(v0,v1,v2)+(v2,v1,v3)` — `gpu_sw_backend.cpp:36-38`.
- The span rule: `MakePolyXFP`'s `(1-2^-21)` bias `gpu_sw_backend.cpp:260-263`, `GetPolyXFP_Int`'s `>>32` `:281-284`, `DrawSpan`'s half-open `[x_start, x_bound)` rows `[y_top, y_bottom)` shading `(x,y)` `:360-402` — top-left-inclusive / right-bottom-exclusive for integer-corner triangles.
- The W79 particle blitters already carried the same tie-break form verbatim (`fire_blit_tri` `src/sh1_render.c:1737-1762` — re-read this window; same for the glass/acid/smoke sheets through `fd->sheet`, and the rain splash).

Proofs re-run this window (exit 0):
- `python3 /home/z/my-project/download/w94evidence/w94a/w94a_fillrule_proof.py` → `exhaustive [0,6]^2 lattice (all input orders): 117,649 triangles, 0 mismatches` / `random [-16,48]^2: 200,000 triangles, 0 mismatches` — the tie-break form == the literal Mednafen span walker, exactly.

**A/B re-verified with independent rebuilds this window** (`verify2/w94a_ab_57rooms_fixcam0_t4.log`): PRE rebuilt from `302f415` (md5 `e1cdf6259db8bd8abe3c9e78b25a971c` — byte-identical to the prior window's PRE binary) vs POST `e3c6329` (md5 `c66eb2f70c7730dcdbdd013729ab88b0` == the current worktree binary), 57 rooms (`glbs_v33`, `--fixcam 0 --shot t=4`; the 3 camera-less rooms APU0002/ER02FC/HP02FF render no PNG — a known room-data class):
- **17 rooms byte-identical** (ER03FD, HP00xx/HP01xx/HP02xx, SU00FF, THR05FE, THRF905/906/9FC/9FE, THRFE08 — the fx-free set at this camera).
- **40 rooms differ, each 0.33-0.36% of the frame, localized** to the fx paint region (the light-overlay/flare/water bboxes, e.g. ERFDFE `(130,71)-(178,119)`, DR01FE `(114,67)-(212,151)`, DRU0100 down to y=176 — the water sheet).
- **Region means preserved**: PRE vs POST bbox-region means differ by <= +0.03 gray levels (DR01FE 28.39→28.39, ERFDFE 75.51→75.51, SUFFFE 36.12→36.15, SPU0401 35.02→35.02).
- Crops: `verify2/w94a_ab_{erfdfe,dr01fe}_fixcam0_t4_{PRE,POST}.png` (the previous window's equivalent crops: `ab_erfdfe_fixcam0_t4_*`, `ab_dr01fe_waterfloor_t4_*`, `ab_sufffe_waterfall_t4_*`, `fire_*`).

### 3b. Dither LUT at 15bpp — CLOSED-BY-DESIGN (already exact, proven exhaustively)

The engine's `quantize8` + `DITHER4` (`sh1_raster.c:280-292`) and the blitters' fetch forms (textured `clamp31(quantize8((T5*C8)>>4)>>3)` — e.g. `fire_blit_tri` `sh1_render.c:1789-1791`; flat `clamp31(quantize8(C8)>>3)` — `fx_blit_gouraud_tri` `sh1_lens_flare.c`) equal swanstation's own tables for EVERY reachable input:
- `ComputeDitherLUT` `gpu_sw_backend.cpp:60-77` with `DITHER_MATRIX` `gpu_types.h:207-210`; the textured fetch `s_dither_lut[y&3][x&3][(T5*C8)>>4]` `gpu_sw_backend.cpp:136-139`; the flat fetch `s_dither_lut[y&3][x&3][C8]` `:148-150`.
- `python3 /home/z/my-project/download/w94evidence/w94a/w94a_blitter_semantics_proof.py` (re-run this window, exit 0) → `dither LUT equivalence failures : 0` (all 32x256 textured inputs x 16 cells + all 256 flat inputs x 16 cells + the DITHER4==DITHER_MATRIX cell-by-cell identity) AND `ABR word-form failures : 0` (all 4 ABR modes: per-channel equality over all 32x32 (F5,B5) pairs with the STP-bit gate `gpu_sw_backend.cpp:154-156`, channel-independence of the blargg word formulas `:163-203`, and 1M random full-15-bit-word pairs per mode).
- Visual A/B (this window): `--dither` vs `--no-dither` on the fire room = 14359 px differ (the DTE pattern is alive in the flame region; `verify2/w94a_dith_{on,off}_fresh.png`, crops `w94a_dith_{on,off}_crop.png`).

### 3c. No per-pixel depth for particles — CLOSED-BY-DESIGN (already true)

The PS1 GPU has NO depth buffer: `ShadePixel` (`gpu_sw_backend.cpp:79-217`) gates a pixel ONLY by the drawing-area clip (`:370-379` spans, `:241` rectangles), the mask-AND/OR bits (`:212-216`), and the interlace line skip (`:230-233`/`:363-364`) — ordering is the OT walk, nothing else. The PoC particle blitters paint OT-order with no depth read (`fire_blit_tri` `sh1_render.c:1753-1821` writes `fb->rgb` only; the legacy fx blitters likewise). The `fb->z` array is NOT a GPU depth test — it is the PoC's internal occlusion REFERENCE: the mesh raster's unconditional depth write (`sh1_raster.c:845-857`, "it never gates visibility") + the light-overlay visibility probe (`sh1_fx_pass.c:21-90`), which models the game's OWN 1x1 white-tile VRAM readback test `shLensFlareLightCenterIsVisible` (`lens_flare.c:209-228` — `StoreImage2` + the `0x7FFF` check) — engine behavior, not a GPU feature. The W89-RENDEROT work already removed the last per-pixel `fb->z` draw gates (WORKLOG "every per-pixel fb->z DRAW gate removed").

---

## THE BATTERY (all green, this window, on `audit/w94a-renderb` @ e3c6329)

```
make clean && make -j2            # 0 warnings, 0 errors (build 9.4s; binary md5 c66eb2f70c7730dcdbdd013729ab88b0)
node tools/tests/t2_camtrack_drivers_test.mjs        # 3294/0/0 (pass/warn/fail)
node tools/tests/camtrack_fixcam_audit.mjs            # 30/30 PASS
node tools/tests/camtrack_modelswitch_audit.mjs       # 11/11 PASS
node tools/tests/camtrack_dms_audit.mjs               # 14/14 PASS
python3 tools/tests/corpus_coverage_audit.py          # 18/18 checks PASS
animtests/RUN_ANIMS.sh --shot t=6,file=/dev/null      # 25/25 (25 'wrote' lines, 0 FAIL)
for g in glbs_v33/*.glb: ./fog_poc --glb $g --shot t=0,file=/dev/null   # loader smoke 60/60
```
(t2 re-run twice — before and after `make clean` — the stale-ref guard regenerated the refs after the rebuild mtime drift: 3294/0/0 both times. The battery counts are unchanged from main: no GLB, no camera, no corpus edits on this branch. Fixed cameras untouched — fixcam 30/30; the A/B above additionally shows the shipped default cameras' renders change only inside the fx paint regions, as the item-3 change requires.)

## EXACT REPRO COMMANDS (from the worktree root)

```bash
# --- the three numeric proofs (all exit 0) ---
python3 /home/z/my-project/download/w94evidence/w94a/w94a_fillrule_proof.py
#   -> exhaustive [0,6]^2 lattice (all input orders): 117649 triangles, 0 mismatches
#   -> random [-16,48]^2: 200000 triangles, 0 mismatches / ALL PROOFS HOLD
python3 /home/z/my-project/download/w94evidence/w94a/w94a_blitter_semantics_proof.py
#   -> dither LUT equivalence failures : 0 / ABR word-form failures : 0 / ALL PROOFS HOLD
python3 /home/z/my-project/download/w94evidence/w94a/w94a_water_clut_chain_proof.py
#   -> idx array: 0 mismatches of 8192 texels / CLUT row 0: IDENTICAL /
#      ctr=0 live tile: 0 mismatching pixels of 32x32 / WATER-SCROLL CLUT CHAIN PROVEN
python3 tools/tests/check_firetex_faithful.py glbs_anim/SU00FF.glb
#   -> SU00FF: fireTex BYTE-FAITHFUL to fire_tim_data.h (128x136 4bpp + 2 clut rows)
python3 tools/tests/clut_8bpp_decode_test.py        # -> CLUT 8bpp decode test: PASS

# --- the 480i static identity (item 2) ---
./fog_poc --glb glbs_anim/ERFDFE.glb --no-camdat-env --shot t=6,file=/tmp/plain.png --aspect43
./fog_poc --glb glbs_anim/ERFDFE.glb --no-camdat-env --interlace --aspect43 \
          --shot t=6,file=/tmp/w1.png --shot t=6,file=/tmp/w2.png
md5sum /tmp/plain.png /tmp/w2_480i.png   # BOTH 4dd6240b1647c3187488ce6f86805a3f

# --- the item-1 effect renders ---
./fog_poc --glb glbs_anim/SUFFFE.glb --camdat input/camdat_sufffe.json \
          --shot t=1,file=/tmp/wf1.png --shot t=2,file=/tmp/wf2.png   # animate: 1722 px differ
FOGPOC_NOWATER=1 ./fog_poc --glb glbs_anim/SUFFFE.glb --camdat input/camdat_sufffe.json \
          --shot t=1,file=/tmp/wf1n.png                                # presence: 599 px differ
./fog_poc --glb glbs_anim/SU00FF.glb --cam 14.0 2.0 14.0 19.7 0.8 19.1 \
          --shot t=4,file=/tmp/f4.png --shot t=8,file=/tmp/f8.png      # animate: 7273 px differ
./fog_poc --glb glbs_anim/SU00FF.glb --cam 14.0 2.0 14.0 19.7 0.8 19.1 --no-fire \
          --shot t=4,file=/tmp/f4n.png                                 # presence: 2108 px differ

# --- the item-3 A/B (the full log: verify2/w94a_ab_57rooms_fixcam0_t4.log) ---
git checkout 302f415 -- src/sh1_raster.c src/sh1_lens_flare.c src/sh1_water.c && make -j2 && cp fog_poc /tmp/pre
git checkout HEAD    -- src/sh1_raster.c src/sh1_lens_flare.c src/sh1_water.c && make -j2 && cp fog_poc /tmp/post
mkdir -p /tmp/ab/{pre,post}
for g in glbs_v33/*.glb; do r=$(basename $g .glb)
  /tmp/pre  --glb $g --fixcam 0 --shot t=4,file=/tmp/ab/pre/$r.png
  /tmp/post --glb $g --fixcam 0 --shot t=4,file=/tmp/ab/post/$r.png; done
# diff (w94a_ab_diff.py over the two dirs): 17 IDENTICAL + 40 differing 0.33-0.36%, localized bboxes
```

## WHAT REMAINS / FOLLOW-UPS

1. **Twin sync (NOT this wave's job per the brief)** — the follow-up agent must carry exactly these TUs to wallpaper (with the `__ANDROID__` graft seam handling) and lively (plain gcc):
   - `src/sh1_raster.c` (the new `fx_tri_covers_px` at :294-339 — the ONLY new function; the rest of the TU is untouched)
   - `src/sh1_lens_flare.c` (the two call-site replacements in `fx_blit_gouraud_tri` / `fx_blit_sprite_quad`)
   - `src/sh1_water.c` (the two call-site replacements in `fx_blit_water_quad` / `fx_blit_wsheet_q4` + the integer-sample UV solves)
   No header/Makefile changes; no GLB changes; the battery expectations are unchanged.
2. The interlaced 2D screens (title/paper-map/item/credits) are content the PoC does not render; if a future UI milestone adds them, they are 320x448/512x448/640x448 interlaced image screens and the `--interlace` scanout path is their presentation model.
3. `w94a_fire_t4_notopleft.png` (in the evidence dir) is a demonstration build (the old center rule forced back in) showing the fill-rule delta in the flame quad — illustrative, not a shipped artifact.

## THE WORKLOG-STYLE SESSION RECORD (for the primary to merge)

- **Window 1 (prior context, landed + pushed as `e3c6329`)**: item 3's fill-rule implementation — `fx_tri_covers_px` ported to the 4 legacy fx blitters; the fill-rule/blitter/water-chain proof scripts; the PRE/POST A/B over 6 room/camera pairs (fire/street IDENTICAL, fans/tvwall/waterfall/waterfloor localized 0.31-1.64%); the interlace identity renders; the dith on/off crops; the first report draft was lost with the context (this window re-derives and re-verifies every claim).
- **Window 2 (this window)**: verified window 1's commit end-to-end against the decomp + swanstation sources (every citation above re-read); re-ran all 3 proof scripts + the fire/CLUT tests (0 failures); independently rebuilt PRE (`302f415`, md5-identical to window 1's PRE binary) and POST, and ran a NEW 57-room `--fixcam 0 t=4` A/B (17 byte-identical / 40 localized 0.33-0.36%, means preserved <=0.03); re-proved the 480i static identity (md5 `4dd6240b...`); produced the fresh effect renders (waterfall 1722/599 px, fire 7273/2108 px, dither 14359 px); ran the full battery green (0 warnings, t2 3294/0/0, fixcam 30/30, modelswitch 11/11, dms 14/14, corpus 18/18, anims 25/25, smoke 60/60); wrote this report + committed the evidence.
