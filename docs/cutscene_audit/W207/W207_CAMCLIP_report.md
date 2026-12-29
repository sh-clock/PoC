# W207 CAMCLIP — the camtrack editor's near-clip law (the three.js near plane vs the PS1's clip law)

PR: **#1070** (https://github.com/sh-clock/PoC/pull/1070, DRAFT).
Agent: W207-CAMCLIP (branch `w207-camclip`, base origin/main @ 80132d4, v33.376).
Block: the W203 record's remains item 7 — "THE CAMTRACK NEAR-CLIP (the three.js
0.05 near plane — the real clipping bug)" — the camtrack half of the owner's bug
"Incorrect (lack of) culling of models in cutscenes — particularly the LAST
cutscenes".

## THE VERDICT: defect CONFIRMED (with a precise re-derivation that CORRECTS the
brief's premise), fixed, gated.

The brief's premise — "the three.js camera's near plane (0.05) clips geometry
the PS1 NEVER clips" — needed re-derivation, and the plain reading is FALSE on
pristine main: the construction constant 0.05 m is BELOW the engine's minimum
OT slab, so the default PSX path was near-clip-immune with it. The REAL defect
is one law downstream: **frameModel overwrote the hero camera's near with the
ORBIT camera's editor heuristic `max(diag/2000, 0.005)` every model load**, and
that value EXCEEDS the engine's minimum OT slab for every room GLB with box
diag > 281.25 m — **THRF9FD (measured live: box diag 300.26 m → near =
0.15013 m > 9/64 = 0.140625 m)** — so the GPU near clip DROPPED whole quads
the engine always draws (the `OTZ <= 32 -> 32` clamped, at-camera stretch
class — the w77 no-near-clip law). The same old law's small-room floor
(0.005 m) sat BELOW the depth-precision floor (0.0070718 m) — the adjacent-OT-
bucket collision / z-fight class. The fix repairs both ends with ONE
engine-derived constant: **near = 1/32 m (one OT bucket)**.

## THE LAW (re-derived verbatim, every claim re-read in the sources)

1. **The PS1 has NO near plane in the projection sense.** The GTE RTPS has no
   depth clip: a vertex at/behind the camera gets SZ3 = 0 (PushSZ clamps the
   negative MAC3>>12 to 0 — swanstation gte.cpp:381-399), UNR = 0x1FFFF
   (UNRDivide rhs*2 <= lhs saturation — gte.cpp:414-420), Sx/Sy = UNR*IR1/IR2 +
   OFX/OFY (gte.cpp:655-700) and PushSXY saturates the screen coord to the
   [-1024,1023] FIFO window (gte.cpp:353-380). The quad is drawn STRETCHED.
2. **The OTZ law (Gfx_MeshDraw)** — decomp src/bodyprog/gfx/
   bodyprog_80056D8C.c:706-738 verbatim: ONE OTZ per quad = the MAX of the 4
   vertex SZs (the four keep-max ifs :711-720), `<= 0 -> continue` (:721-723),
   **`<= 32 -> 32` (:726-728 — the clamp whose floor is the minimum slab)**,
   `> field_1C -> continue` (:731-733), then the dual gte_NormalClip test
   (:736+). The clamped-32 quad is addPrim'd and DRAWN — stretched, never
   near-clipped.
3. **The C twin implements this verbatim and is LANDED (not touched by this
   wave):** src/sh1_render.c:1217-1254 the w77 no-near-clip stretch (the
   `cw <= 1e-6f` branch → GTE_SAT_* pins + `o->z = 0.0f`); src/sh1_water.c:
   5782-5794 the "w77 — THE PS1 HAS NO NEAR PLANE" law note + the `z <= 0.05`
   per-tri discard gated to `!R->opts.ps1` (--modern ONLY); src/sh1_raster.c:
   716-754 the 1024x512 oversized-primitive DROP (GPU_MAX_PRIMITIVE_WIDTH/
   HEIGHT — the clip the GPU performs AFTER the saturation: drop, not clip).
4. **The camtrack's PSX path is structurally near-immune — by design (W128-D/
   W130):** SH_VERT builds `gl_Position = vec4(ndc * bucketDepth, zclip,
   bucketDepth)` where bucketDepth is the quad's FLAT OT slab = (MAX_SZ_Q8>>3)/
   32 + 1/64 >= 9/64 m (the `OTZ <= 32 -> 32` clamp's floor; perVertexPass'
   walk). All of a quad's vertices share the ONE slab, so the GPU near clip is
   ALL-OR-NOTHING per quad: **it fires exactly when near > the quad's slab** —
   and the minimum legal slab is 9/64 m. The particles are CPU-culled to
   depth ∈ (0.25 m, 16 m) (zHalf ∈ (32,2047) Q8-half law) — near-immune; the
   water/TV FX carry their own flat bucket w (meters) — near-immune.

## THE DEFECT (pristine main, reproduced numerically in the gate)

- camtrack.html frameModel:13180 (pristine): `pipCam.near = orbitCam.near;`
  with orbitCam.near = `Math.max(diag / 2000, 0.005)` — an EDITOR heuristic
  (chosen for the plain-material orbit view's depth precision) applied to the
  HERO camera that drives the faithful RT pass (syncAndDraw mirrors
  pos/quat/near/far into V.rtCam before perVertexPass; the "TRACK CAM" PiP is
  the blit of that RT).
- The violation: near > 9/64 m ⟺ diag > 281.25 m. Measured live from the
  shipped root GLBs (the gate's C1): **THRF9FD 300.26 m → near 0.15013 m
  (VIOLATES)**; SPU0401 196.26 m → 0.09813 m (inside); DRU0100 87.95 m →
  0.04398 m (inside).
- The reproduced effect (the gate's C2, run through the page's OWN embedded
  three.js r170 imported from the importmap): with the pristine THRF9FD law,
  z_ndc(9/64) = **-1.135189 < -1** — the min-slab quad (every kept quad whose
  MAX-vertex SZ Q8 ∈ [32,39], i.e. the at-camera / crossing-camera stretch
  class) is WHOLLY outside the near clip → dropped. The engine draws it
  stretched to the PushSXY window (the classic PS1 close-up warp). This is the
  camtrack half of "incorrect culling of models in cutscenes": a model/wall
  crossing the camera in a big-room cutscene (THRF9FD is the flagship) loses
  its at-camera quads — a hole/pop instead of the stretch.
- The construction constants 0.05 (rtCam/pipCam) were NOT the defect:
  z_ndc(9/64) = +0.289 (kept) — the frameModel diag law is.
- The second edge of the same old law: the small-room floor 0.005 m sits BELOW
  the depth-precision floor — adjacent OT buckets (1/32 m apart) must stay
  separable in the RT's 24-bit depth buffer at the farthest drawn depth (the
  far-cull slab 60.890625 m): gap = n·f/((f-n)·32·d²) ≥ 2^-24 ⇒ n ≥
  32·d²·2^-24 = **0.0070718 m**. At 0.005 m the gap is **0.71 ULP** —
  adjacent-bucket collisions (the v5/W128-D bucket-order contract broken at
  the far end; the within-bucket LIFO tie resolution becomes
  submission-order-dependent — the z-fight class).

## THE FIX (verbatim-justified, minimal, 3 sites + the derivation comment)

`tools/camtrack.html`:
1. frameModel: `pipCam.near = 1.0 / 32.0;` — **decoupled from the orbit
   camera**; `pipCam.far = orbitCam.far` kept; the full derivation comment at
   the site.
2. The pipCam construction: near 0.05 → 1/32 (one law visible pre-frameModel).
3. The rtCam construction: near 0.05 → 1/32.
The orbit camera KEEPS its `max(diag/2000, 0.005)` heuristic (its own comment
now says so): the orbit render is the plain-material EDITOR view, not an
engine surface — changing it has no engine justification.

**The derivation (both bounds engine-derived, diag-independent):**
- (upper, the no-near-clip law) every kept quad's slab ≥ 9/64 m, so near <
  9/64 m keeps the whole slab grid inside the clip volume. 1/32 = 2/64: a
  3.5-bucket margin; z_ndc(9/64) = 1 − 2n/d ≈ +0.556 (far-plane-insensitive).
- (lower, the depth-precision law) the v5/W128-D bucket-order contract needs
  adjacent OT buckets separable at the far-cull slab 60.890625 m: 1/32 gives a
  gap of 2.636e-7 = **4.42 ULP** (2^-24) — above the ~4-ULP float32 zclip
  rounding floor (the 1-ULP theoretical floor is 0.0070718 m).
- far stays diag*40: the engine far cull caps every drawn slab at 60.89 m, so
  far only remaps depth monotonically — order-preserving for every depth
  comparison (same-projection comparisons are near/far-independent).

## FINDINGS TABLE

| # | engine law (cite) | port site (pristine) | verdict | fix | gate | PR |
|---|---|---|---|---|---|---|
| 1 | No near plane; the clamped-32 quad is drawn stretched (decomp bodyprog_80056D8C.c:721-728; swanstation gte.cpp:353-399/414-420; C twin sh1_render.c:1217-1254, sh1_water.c:5782-5794) | camtrack.html frameModel `pipCam.near = orbitCam.near` (= max(diag/2000, 0.005)) — the faithful RT pass's hero camera | **DEFECT** (diag > 281.25 m class; THRF9FD near 0.15013 > the 9/64 m min slab → the min-slab quads dropped whole) | `pipCam.near = 1/32` decoupled from the orbit camera + the derivation comment | w207_camclip_test.py A/B1/C | **#1070** |
| 2 | The OT bucket grid (Q8>>3, 32 buckets/m) + the flat per-quad OTZ (bodyprog_80056D8C.c:706-738) — the bucket-order visibility contract (the C twin sh1_raster.c:626-646 W128-D) | the same old law's 0.005 small-room floor | **DEFECT** (below the 0.0070718 m precision floor — adjacent-bucket collisions at the far cull; the z-fight class) | the same constant 1/32 (4.42 ULP gap) | w207_camclip_test.py C2/C3 | **#1070** |
| 3 | The 0.05 near discard is --modern-ONLY (sh1_water.c:5792-5794 `!R->opts.ps1 && z <= 0.05`) | camtrack.html SH_FRAG `if (uPsx < 0.5 && depth <= 0.05) discard;` | FAITHFUL (no change) | — | w128_d3_camtrack_audit 21/21 | — |
| 4 | The GTE outputs are the authoritative screen position (W130) — the slab-w construction | camtrack.html SH_VERT + perVertexPass walk | FAITHFUL (no change; the near fix rides ON this law) | — | w128_d3 + w130_gte_gate + w130_texwin | — |
| 5 | — | the rtCam/pipCam construction constants 0.05 | NOT a defect (0.05 < 9/64; safe) — but not the derived value | aligned to 1/32 for one visible law | w207_camclip_test.py B1 | this PR |
| 6 | — | the orbit camera's `max(diag/2000, 0.005)` | NOT an engine surface (the plain-material editor view) — kept, documented | comment only | w207_camclip_test.py B1 | this PR |

## GATES RUN (all in the worktree, foreground)

- **tools/tests/w207_camclip_test.py (NEW)**: **52 PASS / 0 FAIL / 0 SKIP** —
  A: the engine law from the live sources (sh1_render.c w77 block, sh1_water.c
  no-near-plane note + the --modern-only discard, sh1_raster.c 1024x512 drop,
  the decomp OTZ law :721/:726-728/:731-733/:736, swanstation PushSXY/PushSZ/
  UNR); B: the 6-site near census == the fix (the mirror + the slab law + the
  depth law intact, every script block parses); C: the shipped GLB diags
  measured live + the A/B through the page's OWN embedded three.js r170
  (pristine THRF9FD z_ndc(9/64) = -1.135 → DROPPED; branch +0.556 → kept; the
  adjacent-bucket gap 4.42 ULP branch vs 0.71 ULP old-0.005) + the independent
  python arithmetic (the threshold 281.25 m, the 1-ULP floor 0.0070718 m);
  D: the self-contained camtrack battery GREEN.
  HONEST DISCLOSURE: WebGL rasterization itself is not headless-runnable here
  (the W128-D gate's own disclosure); the A/B runs the page's real three.js
  matrix code path (updateProjectionMatrix + the SH_VERT zclip formula), not
  the GPU rasterizer.
- **make -j2**: 0 warnings (no C touched — the build proves the tree sound).
- **The camtrack battery**: w128_d3_camtrack_audit 21/21; camtrack_w154_bb_
  family GREEN; camtrack_bedgain GREEN; camtrack_ambient_embed GREEN;
  camtrack_cli_weather GREEN; camtrack_bgm_cc7 GREEN (the W137 stream-CC7
  carry); camtrack_xa_align/volserial/cap640/stopfade GREEN;
  camtrack_w127_roombed GREEN; camtrack_quat_parity exit 0 (LAW-ONLY pass; the
  end-to-end residual 3 jumps/10426, worst 0.090 deg = the documented W198
  float32-storage class, unchanged); w149_camtrack_xa_bgm_duck_gate.py ALL
  PASS (with the decomp path arg); w130_texwin_js_gate 36/0; w130_gte_gate.py
  PASS (the JS twin's GTE law bit-exact; reduced N).
- **The C cutscene gates** (unaffected by a tools/camtrack.html text change —
  run for the record): cutscene_clock_gate ALL PASS (layer B skipped — no E2E
  corpus in the fresh worktree); driver_semantics_test.py 46 ok / 0 FAIL
  (the known main state).
- **Fixture-blocked (the tests/README fresh-checkout caveat — blocked at
  fixture resolution BEFORE reading camtrack.html, identically on pristine
  main; no regression possible from a camtrack.html text change)**:
  camtrack_dms_audit (glbs_all/THRFF03.glb), camtrack_fixcam_audit
  (glbs_v33/DR01FE.glb), camtrack_t7_clips_audit + camtrack_chara_voices_audit
  (glbs_chara/BLISA.glb — the glbs_chara_full symlink's /tmp target is wiped),
  camtrack_audio_audit (THRF905.glb), t2_camtrack_drivers_test (the
  sh1_anim_rooms_v33 corpus).

## THE TWINS (the brief's item 4 — document only, not modified)

- **Wallpaper** (/home/z/my-project/repos/Wallpaper, read-only): **NO twin
  site.** The playback renders through the NATIVE C engine
  (app/src/main/cpp/fog_poc.c — the landed, correct clip law); the camtrack
  editor is the Java 2D path view (CamtrackPathView.java / CamtrackMath.java —
  no projection camera, "nearest" = a tap radius). Nothing to sync.
- **Lively**: NOT present in this sandbox. IF its JS twin embeds a three.js
  camera with the camtrack.html-family near law (the frameModel
  `max(diag/2000, 0.005)` form), the sync wave must carry the same constant +
  the two-bound derivation (near = 1/32 m; 9/64 m slab floor; 0.0070718 m
  precision floor at the 60.890625 m far-cull slab).

## THE HONEST REMAINS

1. **The corpus-wide diag sweep**: only the three root GLBs (THRF9FD /
   SPU0401 / DRU0100) are present in this sandbox; THRF9FD is the confirmed
   violation. The 493-room corpus may carry more rooms over the 281.25 m
   threshold (the gate measures any GLB live — re-run it after the next corpus
   rip; the fix is diag-independent so no further change would be needed).
2. **The pixel-level A/B** (a real camtrack playback frame with a quad
   crossing the camera, pristine vs branch RT pixels) needs a GPU/WebGL
   harness (agent-browser + a GLB file-input drive). The gate's A/B is the
   numeric projection through the page's own three.js — the strongest proof
   available headlessly. A follow-up photo pass on the owner's machine
   (THRF9FD, a track dipping through a wall) would close the visual evidence.
3. **The water/TV straddle branch** (found, NOT mine — the render/water
   owners): WATER_VERT/WATERLIVE_VERT/TV_VERT's `else` arm keeps the RAW clip
   when a corner has clip.w <= 0, so a STRADDLING water/floor/TV prim draws
   its front part (cut at the near plane) where the C twin marks
   behind-camera triangles offscreen and SKIPS them (sh1_water.c:4642-4644).
   A per-prim skip (the C's law) would be the faithful form. The near-plane
   fix does not change this (it only shrinks the cut band).
4. **The orbit camera's near (editor UX)**: unchanged by design (0.15 m on
   THRF9FD limits close-up orbiting to 15 cm) — an editor-view choice, no
   engine claim; noted for the owner if the editor ever wants the same floor.
5. **The fallback PiP path** (`renderer.render(scene, pipCam)` when SHView is
   not ready) now renders plain materials at near 1/32: the depth precision at
   300 m is ~0.34 m resolvable — acceptable for the fallback preview (the
   faithful RT is the SHView path); documented in the derivation comment.
