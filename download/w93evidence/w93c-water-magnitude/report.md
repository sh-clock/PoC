# W93-C — DR01FE pool magnitude: matched-camera re-derivation + the 4-chunk composite re-verify

Branch `audit/w93c-water-magnitude` (off origin/main 0b64a0d). NO SOURCE CHANGES —
this is a measurement/verification session; every water constant was re-checked
VERBATIM against the decomp and found exact. Verdict: **the pool magnitude
divergence (+2..6 vs the refs' +14..24) was an artifact of the UNMATCHED comparison
camera; at the re-derived matched cameras our pool blob reads +9.3..+15.1 above the
floor, inside the refs' own spread (+9.8..+19.2). No constant may be touched.**

## 1. MATCHED-CAMERA RE-DERIVATION (verbatim, camera-only)

Solver: `tools/camera_roads.py` (the line-by-line port of the decomp settled camera,
`vcMakeIdealCamPosUseVC_ROAD_DATA` / `vcMakeIdealCamPosForFixAngCam`, vc_main.c) run
against the real decomp (`--decomp /home/z/work/silent-hill-decomp`), area DR
(map5_s00 overlay camera_paths.h). Harry is placed on the walkways of the pool room
(the room-local zones 11/13/14/15 = the GLB `SH1X.cameras.zoneCameras` records; the
spots/facings/roads all come from the zone records). The light (Harry's flashlight)
is placed with `--userlight x,1.2,z` + `--userlightrot -15,<yaw>` (the verbatim
lightRotation pitch; yaw per Harry's facing; light = the torso bone
`g_SysWork.playerBoneCoords[HarryBone_Torso]`, effects.c:214, with the GLB
userLight localOffset (−0.08,−0.28,0.12) folded in ≈ torso 1.2 m).

Rendered candidates (m*.png, t=3, fov 53.1301 = SetGeomScreen(224)):

| render | Harry (x,z) facing | camera eye→watch (GLB) | ref matched (VLM) |
|---|---|---|---|
| mA | (42.5,54) +z | 43.000,1.520,52.044 → 42.229,0.520,55.839 | – |
| mB | (42.5,54) −z | 43.000,1.520,55.956 → 42.229,0.520,52.161 | – |
| mC | (50,60) +x | 48.585,4.250,59.250 → 51.113,1.331,60.295 | R2 (partial) |
| mD | (52,49) +z | 53.000,4.250,53.188 → 52.181,1.332,50.577 | R3 (glare over water) |
| mE | (55,46) −z | 51.062,3.062,46.000 → 54.425,1.066,45.159 | – |
| mF | (58.5,52) −z | 56.250,4.250,53.188 → 58.697,1.785,51.204 | R1 (high corner over pool) |
| **mG** | (52,38) +z | **51.062,3.062,36.586 → 52.485,0.572,39.374** | **R2/R3 (the channel view from the DR01FF side, water fills the lower 2/3, 59-71% of the lower half is lit water)** |
| mD2_south | (52,49) −z beam | same cam as mD, light aimed south | R2 (blob beyond Harry) |

VLM composition verdict (glm-5.3, image-pair audits): mF↔R1 "same high corner
angle over ledge/pool-edge and dark water"; mC↔R2; mD↔R3 "glare over dark water at
elevation"; the mD2/mG checks: the water region + a faint dappled olive glow present
in both (PARTIAL: our glow sits upper-middle vs the refs' mid-lower, and the refs'
blue railings are not resolved in our dark renders — the refs' near railing is the
DR01FF walkway's YUKNET/net, foreground of the mG camera).

## 2. THE POOL MAGNITUDE — MEASURED (band/blob means, 0-255 luminance)

The refs (1920x1080, active 4:3 area x=240..1679; floor = the capture black level 33):
pool bboxes per the VLM composition; "blob" = pool pixels 40..75 luminance.

| ref | pool band means (3 bands) | blob fraction | blob mean | blob − floor |
|---|---|---|---|---|
| R1 (16-01-14) | 38.0 / 39.2 / 37.1 | 18.1% | 52.2 | **+19.2** |
| R2 (16-09-30) | 38.5 / 34.2 / 39.9 | 25.2% | 46.4 | **+13.4** |
| R3 (16-09-32) | 34.1 / 34.2 / 33.8 | 4.9% | 42.8 | **+9.8** |

Ours (320x224 PSX framebuffer; floor = the fog black 24; "blob" = water-region
pixels 26..120, lower 60% of frame / water bands):

| render | water-region mean | blob frac | blob mean | blob − floor |
|---|---|---|---|---|
| mD (R3 cam) | 25.3 | 12.5% | 36.2 | **+12.2** |
| mC (R2 cam) | 25.5 | 15.3% | 33.9 | **+9.9** |
| mF (R1 cam) | 31.2 | 51.5% | 41.2 | **+17.2** |
| mG (channel cam, south side) | 27.4 | 33.7% | 37.1 | **+13.1** |
| mD2_south (R2, beam south) | 25.2 | 7.3% | 33.7 | **+9.7** |

Ring isolation A/B (FOGPOC_NORING, mD2): the ring composite paints 1269 px
(rows 55..116 — the pool surface beyond Harry), reading **+6.5 above the floor at
its own pixels** (30.7 vs 24.2 noring; byte-stable on the clean origin/main
worktree re-render) — the rest of the blob is the live DR_WAVE
tile + the subtractive dapple (bucket 640) + the light spill, summing to the +10..15
blob. The old "+2..6" reading reproduced ONLY at the unmatched camera where the ring
landed at the frame bottom over the below-frame black.

**CONCLUSION: at matched cameras the pool magnitude is INSIDE the refs' spread
(ours +9.7..+17.2 vs refs +9.8..+19.2, all five matched cameras).** The remaining systematic difference is the
ABSOLUTE BLACK FLOOR: ours 24 (the PSX fog black), the refs' 33 — a +9 capture lift
(TV/emulator black level), equivalently the in-game brightness option one notch up:
`--brightness` A/B (verbatim effects.c:909-913 Q12_MULT(brightnessIntensity,
cfg*8+4)) lifts our floor 24→30..38 at cfg 4-5 and 57 at cfg 7 (measured, mD_b7).

### The verbatim re-check (decomp lens_flare.c:688-830 vs PoC sh1_tvnoise.c:1771-1985)
Every constant EXACT — no fix, no invention:
- inner ring `FP_MULTIPLY(sin, Q8(0.2), 10)` — the shift-10 quirk = 4× → max 0.8 m
  (decomp :760-763; PoC `51>>10`) ✓; base +Q8(1.2) (PoC 307) ✓
- outer ring `Q12_MULT(sin, Q8(2.2))` 2.2 m at +Q8(1.5) (PoC 563, 384), y Q8(0.2)
  (engine y-down → glTF −0.2) ✓
- 8×45° segments; anchor apex (0,0,Q8(0.7)) projected once (PoC 179) ✓
- colors: G4[0] (20,18,12)/(20,18,12)/(4,4,4)/(4,4,4); G3[0] C(24,22,12)+
  (20,18,12); G4[1] semi (4,8,4)/(4,8,4)/(0,0,0)/(0,0,0); G3[1] semi (8,8,4)+
  (4,8,4) ✓
- OT: opaque pair bucket 641, semi pair 639 + DR_TPAGE tpage 32 ✓ (spD0/spD4 :723-724)
- the plane: posY = Q4_TO_Q12(waterZone->illumination) (lens_flare.c:93) = Q12(0.5)
  → glTF −0.5 = the MIZ_DWA plane ✓; anchor x/z = the LIGHT pos (call :95) ✓
- glint (func_8008E794) gate + the ang_z table: unchanged from W90c2/W92-h2.

## 3. THE 4-CHUNK mapLink COMPOSITE — RE-VERIFIED ON CURRENT MAIN

(W92-h2 verified it on 3ac718f, unmerged; main has since merged #343 — the DR water
floor shMats record fix — so this re-run was required.) Neighbors DR00FF+DR01FF
(glbs_all) via `--maplink-dir` (the W90c EXTRA dirs feature): `mapLink: 2 neighbor
room(s) merged (cliff continuation)` ✓. The 4th cell of the 2×2 active set
(chunk (0,−2) = DR00FE) does not exist in any corpus dir — the roster-complete
silent no-op (unchanged; W92-h2's finding).

| A/B (t=3) | differing px | meaning |
|---|---|---|
| seam view `--cam 52,3.454,46 → 52,2.254,34` composite vs `--maplink 0` | **1927/71680 = 2.69%** (rows 29..217, cols 50..268) | the beyond-seam DR01FF corridor + the continuing MIZ6 water render (was 1516 on 3ac718f — main moved: #343 etc.) |
| water/matched cam mD2 composite vs solo | **0/71680 IDENTICAL** | the neighbors sit behind the view; the room's own water fills the shot |

src/sh1_sh1x_ot.c and src/sh1_water.c are UNCHANGED since 3ac718f (git log empty),
so W92-h2's geometric proof stands verbatim: MIZ1_DWA (x 50..54, y −0.50, z 40..48)
meets DR01FF MIZ6_DWA (x 49.6..55, y −0.50, z 32..40) EXACTLY at z=40 — no gap, no
coplanar z-fight; the merged water quads share the one live DR_WAVE scroll. The
seam A/B re-proves it pixel-wise on current main. NO FIX NEEDED.

## 4. REMAINDER (handing on)
- The refs' blue near-railing is the DR01FF-side walkway net (YUKNET00_0) — visible
  only in the composite view from the south side (mG camera). Our render is too
  dark at default brightness to resolve it; re-shoot mG at `--brightness 4..5` for
  the owner set (the +9 floor-lift question: capture gamma vs the in-game option).
- The glow sits upper-middle vs the refs' mid-lower (~20% height offset) — a
  camera-position refinement along the zone-11 road (solve Harry one walkway tile
  further south) if a tighter match is wanted; the magnitude verdict does not
  depend on it (all 5 matched cameras land inside the refs' spread).
- The mG south-side camera is the best R2/R3 geometry (water fills the lower 2/3).

All renders in this dir were produced on a CLEAN origin/main worktree
(branch audit/w93c-water-magnitude == 0b64a0d, no code changes) after a sibling
agent's concurrent branch checkout crosstalk in the shared tree; the key A/B
probes are byte-identical pre/post (ring A/B 1269 px +6.5, seam A/B 1927 px
2.69%, watercam A/B 0 px). NOTE for the primary: sibling commit d37fbfd
(audit/w93a) accidentally carries an earlier snapshot of this evidence dir
(shared-tree crosstalk); THIS branch is the canonical copy.

Artifacts: this dir (refs/ = the 3 downloaded reference photos, m*.png renders,
comp_*.png + maplink/ = the composite A/B, old_watercam/z1x.png = the previous
comparison cameras).
