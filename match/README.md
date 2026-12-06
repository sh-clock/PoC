# DR01FE STEP-1 camera match (W80 Water_Agent)

The 3 DuckStation sewer reference captures vs the engine's 4 `--fixcam 0..3`
zoneCameras (`SH1X.cameras.zoneCameras`, the chase previews), matched + refined.

References (`/home/z/my-project/sh1_assets/refimages/`): 1920x1080 captures,
4:3 content pillarboxed at x 240..1680 -> cropped + resized to the engine's
native 320x224 for comparison.

**VLM unavailable** in this sandbox (`z-ai vision` fails 401 "invalid X-Token";
the `/etc/.z-ai-config` has no `token` field) — the match is fully
programmatic: flare-blob anchor (camera euler solved so Harry's chest light
projects at the reference blob %), walkable-position tests (floor triangle
containment on the GLB meshes), 9x9 grid corr/MAD + edge-map corr
(`search.py`), and room-layout reasoning from mesh bounds.

## Room layout (from the GLB meshes; meters)

Sewer corridor z 48..64: west `GRID1` grate (x 40..45, z 56..64) + west door
`DR0601` at (42.5, 54.25); water channel x ~44..58, z ~49..61 (MIZ*_DWA at
y=-0.5); north floor z 62..63; east `GRID1#1` grate (x 59..64, z 48..56) + the
pump/pipe cluster (PIPC01_N vertical C-pipes x 63.1..63.6 y 0..2.4,
PIPT01 y 3.0, TURI00, BALB00_N valve, TRP1 stairs); south wall z 48 with the
water gap at x 50..51 into the south pool (z 39..47, x 50..55, pocket floors
YUKA03 at x 48..50 / x 54..56 z 44..48 + DEP ledges); `SKIN6` high wall skins
(y 2.8..3) + `PIPL00/PIPL01` pipes on the west wall (x ~40).

## The 3 matched setups (camdat `input/match_dr01fe_camdat.json`)

Boot: `./fog_poc --glb glbs_v33/DR01FE.glb --camdat input/match_dr01fe_camdat.json
--input input --no-camdat-env --flashlight --track N --userlight X,Y,Z
--userlightrot P,Y --shot t=T,file=...` (the userlight is CLI-only; env boots
the room's own pair {6,3}: 14 m black fog + Spot 1.3 flashlight).

| track | ref | camera eye (source) | aim | Harry (walkable) | beam rot | anchor result |
|---|---|---|---|---|---|---|
| 0 | ref1 16-01-14 | (43.0, 1.52, 56.21) = zoneCameras[3] eye | (44.30, 0.47, 52.58) | (46.5, 1.1, 49.5) YUKA03_3#1 | (3.18, -152.45) at camera | flare blob (58.5, 28.7)% vs ref (59.6, 28.7)%, berr 1.1, corr 0.72 |
| 1 | ref3 16-09-32 | (55.51, 4.25, 53.19) = zoneCameras[1] eye | (51.98, 2.60, 54.09) | (43.5, 1.1, 57.5) GRID1 | (13.87, 70.24) at camera | flare blob (42.9, 31.5)% vs ref (43.4, 31.4)%, berr 0.5, corr 0.87 |
| 2 | ref2 16-09-30 | (49.0, 1.6, 63.7) north-floor chase (zone-14 region; NOT a zoneCameras eye) | (49.0, 0.55, 60.0) | (49.0, 1.1, 62.0) north floor | (-15, 180) forward south (no flare) | geometry match only — see caveat |

ref2 evidence: the reference's left bright pole = `PIPL01_N#2` (west-wall
vertical pipe x 40.2, y 0..1.4, z 55.1), top-left band = `SKIN6` high skins
(y 2.8..3) + `PIPL00` (y 2..2.4), center-bottom lit pool = the channel water
ahead of Harry's beam.

## Caveat

The engine's water rendering is currently broken for scoring (the STEP-3 task:
the lit pool does not render — water renders near-black with sparse specks, or
over-bright wave tiles on some cameras), so ref2's brightness correlation is
invalid for ALL candidates (max corr 0.46). ref1/ref3 flare anchors are solid
(berr <= 1.1). Re-verify all three at t=2/8/15 after the water fixes.

## Files

- `search.py` / `search_ref2.py` / `search_ref2b.py` — the search harnesses
- `dr01fe_match.json` — the machine-readable record
- `fixcam0..3_t2.png` — the raw `--fixcam 0..3` previews (t=2, no userlight)
- `final_ref{1,2,3}.png` — the matched-setup engine renders (t=2)
- `side_ref{1,2,3}.png` — reference | engine side-by-sides
