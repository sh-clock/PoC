# W93-E2 weather-gate finish — verification report (branch audit/w93e-weather-gate)

## 1. Independent room->overlay->weather derivation (60 shipped glbs_v33 rooms)
Fresh derivation `w93e2_independent_derivation.py` (numeric mapInfo bind FIXED —
map5_s03/header.c:37 `&MAP_INFOS[9]` was invisible to W93-E's derive script).
Gates re-parsed VERBATIM from particle.c:64-76 (SNOW 14 / RAIN 10 / USE=union /
HAS_800D0690) and the recipe switch verified at particle.c:3758-3799
(0 none, 1 snow, 2 snow+, 5 rain, 6 rain+); field_17->arg0 confirmed at
bodyprog/game_boot/load_screen.c:36. Pair table verified at
world/effects.c:23-32 + WorldEnv_MapPresetSet effects.c:221-268; MapType order
map.h:111-128 == MAP_INFOS rows map_info.c:515-532.

RESULT: 53/60 rooms match the max-points derivation outright. The 7 remaining
rows are cases where the max-points heuristic is INSUFFICIENT (overlapping
floors / event-served tiling) — each resolved against the decomp:
- ER0201 -> MAP5_S03 snow/snow CONFIRMED (the W93-E gate table's "divergence"
  was its own script's bug; map5_s01/map_events.c:206-216 evt[21] LoadOverlay
  eventParam=16 -> map5_s03, mapPoints[16]=(103.6,57.3)=cell(2,1)). TABLE+GLB RIGHT.
- ER03FD (3,-3) -> MAP7_S03 CONFIRMED: map7_s02/map_events.c:1056-1064 evt[111]
  mapPointIdx=88 (93.7,-100.4) SysState_LoadOverlay mapIdx=MapIdx_MAP7_S03;
  map7_s03 has a single map point (139.7,-105.1)=cell(3,-3) — the landing.
  MAP7_S03 is the only map7 overlay in the SNOW list (particle.c:64-68).
- ERFFFF (-1,-1) -> MAP7_S01 CONFIRMED: map7_s00/map_events.c:72-80 evt[8]
  (requiredFlag EventFlag_472, Tick, SysState_LoadOverlay eventParam=6,
  mapIdx=MapIdx_MAP7_S01); map7_s00 map_points[6]=(-20.9,-20.9)=cell(-1,-1).
- THRF905/906 alley (-7,5)/(-7,6) -> MAP0_S00 snow+rain CONFIRMED:
  title.c:309 GameBoot_MapLoad(MapIdx_MAP0_S00); map0_s00/map_events.c:313-319
  evt[33] (EventFlag_26, Tick) loads MAP0_S01 AFTER the alley; the alley cells
  are owned ONLY by map0_s00 points (scan over all 43 overlays).
- THRF9FC/9FD/9FE + THR05FE + THRFE08 -> MAP2_S00 snow CONFIRMED:
  map0_s01/map_events.c:68-80 evt[6] (M0S01_PickupPocketRadio, mapPointIdx=6,
  LoadOverlay MapIdx_MAP2_S00); map2_s00 owns (-7,-3):3 / (5,-2):2 / (-2,8):6.
- HP0000/HP0003/HP0200 (hospital floors): all three HP overlays share
  byte-identical camera_paths.h tables (emission-identical) + f16=1/f17=1 +
  all in the SNOW list -> identical env either way; binding (MAP3_S06/MAP3_S00/
  MAP3_S06) matches cameras.source (== env.overlay for ALL 60 rooms, checked).
- HU0001 (0,1) -> MAP4_S04: cover tie {S03:2,S04:2,S05:2,S4S04:1}; map3_s03 vs
  map4_s04 camera_paths.h BYTE-IDENTICAL; the f16/f17 (2,0) and pair {7,4}
  identical on both; ONLY the particleCompile label differs (MAP4_S04 in the
  RAIN list, map3_s03 in neither). map4_s04 owns pt11 (20,60) IN cell (0,1)
  (evt[1] EventFlag_338 Tick LoadOverlay MapIdx_MAP4_S01 — the Nowhere fall
  fires from this room). KEPT the inherited binding (2 prior event-walk audits
  agree); weather stays "none" (interior, f17=0 — NO RAIN INDOORS).
- SU00FF (0,-1) -> MAP1_S05 CONFIRMED: the fire family — map1_s05.c:61
  #includes fire.c (the only SU overlay with fire; env_effects.c:142-144
  MapIdx_MAP1_S05 -> Fire|Ef) and SU00FF is the boiler room (fire probe room).
  map1_s02 vs map1_s05 camera_paths.h DIFFER (not shared) — emission-relevant:
  pair {9,9} (f16=3) as shipped.

Consistency: env.overlay == room_env_table.overlay == cameras.source overlay
for ALL 60 shipped rooms.

## 2. Roundtrip gates (all re-emitted extras)
10/10 glbs_anim extras FULL FILE BYTE-IDENTICAL against the original IPDs:
APU0002 APUFFFE ERFCFC ERFDFE ERFDFF SCFE00 SPU03FD THRF906 (CDN /sh1/BG
fetches) + SPU0401 THRF9FD (input/). All 10 env extras == room_env_table
(overlay/particleCompile/weather/f16/f17/pair) — unbiased.

## 3. The glass MAP7_S01 bind fix (src/sh1_main.c)
env_effects.c:123-169 switch has NO MapIdx_MAP7_S01 row (verified — rows:
NO_VALUE, MAP0_S01, MAP1_S02, MAP1_S03, MAP1_S05, MAP3_S05, MAP4_S01, MAP4_S05,
MAP5_S00, MAP6_S03, MAPX_S00); glass.c IS compiled into map7_s01_2.c:23; the
Nowhere window break at map7_s01_2.c:962 calls sharedFunc_800CCB8C_0_s01
(defined glass.c:32) with the break position D_800CC594=(-16.6661,-1.234,
-61.4976) = cell (-1,-2) — i.e. room ERFFFE (NOT shipped in the corpus).
The CAFE bind rides env_effects.c:130-135 (MAP0_S01, !EventFlag_47 -> Glass).
Functional proof (renderer console): ERFCFC now prints
"[glass] enabled (effectTexFlag=absent (MAP7_S01 overlay bind), overlay=MAP7_S01,
buffer=250, breaks=1 @tick 0)" vs "[glass] disabled" under --no-glass.
RENDER A/B CAVEAT: the t=2 glass A/B (stoneChoreo cam) is pixel-identical —
the actual break/window (ERFFFE cell (-1,-2)) is not in ERFCFC's view and
ERFFFE.glb is not in the shipped corpus; 4 of the 6 inherited A/B probe pairs
are pixel-identical (glass ERFCFC, fire SU00FF, smoke SCFE00, acid SPU03FD);
2 pairs differ (smoke SCFE02, acid SPU0000). The family compile table is
verified from the #include sites: glass=map0_s01_2.c:14+map7_s01_2.c:23,
fire=map1_s05.c:61+map3_s05.c:15+map4_s01_2.c:14, acid=map4_s03.c:18+
map4_s05.c:18, smoke=map1_s01.c:19+map6_s04_2.c:27 (+drool map1_s05.c:63).

## 4. Day/night pairs
All 60 pairs match the derived gate (f16 + Interior+activeChunks -> effects.c
pair table). Content spot-check: 10 rooms x 2 presets (20 entries, pairs
{1,1} {2,2} {6,3} {7,4} {9,9}) IDENTICAL to WORLD_ENV_PRESETS map_info.c:8-532.

## 5. Battery
make -B -j4: 0 warnings 0 errors; t2_camtrack_drivers 3273/0/0; fixcam 30/30;
modelswitch 11/11; dms 14/14 (glbs_all/THRFF03.glb materialized for the test,
removed after); anims: DONE (see below).
