# W215-AUD-3 — sh1_ufo.c zero-trust audit (vs silent-hill-decomp)

File: `/home/z/my-project/audit/PoC/src/sh1_ufo.c` (696 lines, 38,898 bytes, PoC main 95549c6)
Scope: the ENBAN saucer particle family (decomp `src/maps/common/particles/ufo.c`, `Particle_UfoSpawn` + `sharedFunc_800CE688_1_s03`) and the five Channeling-Stone cutscene drivers (map1_s03, map4_s05, map5_s01, map6_s01, map6_s02) it cites.
Method: whole file read; every constant, table element, Q12 conversion, cite, and law re-derived against the decomp sources opened at the cited lines; the sine LUT byte-diffed in full; the harnesses run at this checkout; the WORKLOG/AUDIT ledger checked.

## 1) VERDICT

**CLEAN at code level — 0 CODE-BUG, 0 DOC-CITE, 4 DOC-CLAIM (all S3, comment-precision only).**
Every executable behavior in the file (RNG kernel, free-slot law, spawn field writes/truncations, emitter tables' size/jitter/flags, the MAP6_S01 ring law, per-overlay buffer counts, 30 Hz dt and the 273 stall dt, the cutscene arm/spawn/skip API) matches the decomp bit-exactly at the quoted lines. All four prior UFO PRs (#1088/#1089/#1090/#1091) are present and exact at this checkout. The four findings are wrong/imprecise WORDING in comments — none changes behavior. Two environment gaps in this sandbox (missing rip assets) prevented F6/R-layer gate runs; they are not code defects (details in §4).

## 2) FINDINGS

### F1 — DOC-CLAIM, S3 — "819/4096 of a full turn = 72.0 exactly" is arithmetically wrong
PoC `src/sh1_ufo.c:355-357` (verbatim):
```
 * FP_TO(i,12) = i<<12 and /5 is INTEGER division — the angles
 * {0, 819, 1638, 2457, 3276} q12-turns = {0, 72.0, 144.0, 216.0,
 * 287.9} deg (the Q3.12 LUT: 819/4096 of a full turn = 72.0 exactly) (the truncated pentagon); the radii |vx| are 0.44-0.68 m
```
Decomp ground (the law itself is correct — `decomp_ref/src/maps/map6_s01/map6_s01_2.c:737`):
```
D_800D4174[i].vx = FP_FROM(D_800D4114[i].vx * Math_Sin(FP_TO(i, Q12_SHIFT) / 5), Q12_SHIFT) - Q12(23.0f);
```
with `FP_TO(x, shift) ((x) << (shift))` / `FP_FROM(x, shift) ((x) >> (shift))` (`include/bodyprog/math/fixed_point.h:21-22, 39-40`) and `Math_Sin` = `g_SineTable[angle & 0xFFF]` (`src/bodyprog/libkmath/libkmath.s:19-28`).
Explanation: 819/4096 of a turn = 819·360/4096 = **71.982421875°**, not "72.0 exactly" (72.0° exact would need 819.2 units). The angle list itself is right (integer division of i·4096 by 5 truncates to {0, 819, 1638, 2457, 3276}); the printed degrees {72.0, 144.0, 216.0} are each rounded UP from {71.98, 143.97, 215.95} (287.93 → "287.9" is the only one rounded correctly). Code-identical either way (the engine truncates too — "the truncated pentagon" is the honest part of the sentence).
Suggested fix: `{0, 819, 1638, 2457, 3276} q12-turns = {0, 71.98, 143.97, 215.95, 287.93} deg (819/4096 of a full turn = 71.98°, the truncated pentagon — exact 72° would be 819.2)`.
Confidence: HIGH (pure arithmetic).

### F2 — DOC-CLAIM, S3 — "(the census still checks the static rows against the recovered BIN)" — no census does that
PoC `src/sh1_ufo.c:361-368` (verbatim):
```
 * verbatim LUT (sh_math_sin/cos) and sh1_ufo_cutscene_arm OVERWRITES
 * the emitters for the armed overlay — the static kUfoEmitMap6S01 rows
 * below are the CENTER stand-in {-94208,-4096,73728} (the pre-W199
 * form); their POSITION fields are dead in EVERY overlay-3 path —
 * ufo_reset's computed ring overwrites vx/vy/vz for the armed overlay
 * AND the --no-cutscene room model alike, only the size/jitter/flags
 * survive the copy (the census still checks the static rows against
 * the recovered BIN). */
```
Evidence — the two UFO censuses at this checkout:
- `tools/tests/w149_ufo_family_test.py:273-276` (F3) checks the static rows against **decomp SOURCE literals**, not a BIN:
  ```python
  n, t = table("kUfoEmitMap6S01")
  ok = (t and n == 5 and all(r[:3] == (-94208, -4096, 73728) and
          r[3:6] == (2048, 204, 0) for r in t))
  ```
  whose F3 layer is headed "the LIVE five callers vs the PoC emitter tables" (parsed from `map6_s01_2.c`; the center −94208/−4096/73728 = Q12(23.0)/Q12(1.0)/Q12(18.0) of `map6_s01_2.c:737-739`).
- `tools/tests/w199_ufo_rows_test.py:183-203` (the D block, "the recovered BIN tables (the values in the module)") reads only `MAP1_S03.BIN` (D_800E200C) and `MAP6_S02.BIN` (D_800D3C2C, D_800D3B78) — it never opens `MAP6_S01.BIN` and never checks `kUfoEmitMap6S01`.
Explanation: the parenthetical misattributes the ground truth. The static rows are censused against the decomp's code constants; no test compares them against any BIN. (The ring input `kUfoRingTabMap6S01` is likewise uncensused in this sandbox's tests — it is only exercised through the computed ring.)
Suggested fix: "(the w149 F3 census still checks the static rows' size/jitter/flags and the ring-center constants against the decomp source)". 
Confidence: HIGH (both test files read in full; `rg` confirms no other consumer).

### F3 — DOC-CLAIM, S3 — the draw-law summary omits the 16-bit truncation of the offset SVECTOR
PoC `src/sh1_ufo.c:101-103` (verbatim):
```
/*              3. then FOUR world POLY_FT4s (ufo.c:99-153): for i 0..3,  */
/*                 the offset SVECTOR = particle Q8 - the PLAYER Q8 (the  */
/*                 scratch field_0, func_8005E89C:399-404), each axis of  */
```
Decomp `src/maps/common/particles/ufo.c:101-104` (verbatim):
```
Math_SetSVectorFastSum(&scratchData->field_138,
                       (u16)g_Particle_Buffer[idx].field_0.vx_0 - (u16)scratchData->field_0.vx,
                       g_Particle_Buffer[idx].vy_8 - scratchData->field_0.vy,
                       g_Particle_Buffer[idx].field_4.vz_4 - scratchData->field_0.vz);
```
and `include/bodyprog/math/math.h:256-258`:
```
#define Math_SetSVectorFastSum(vec, x, y, z)                      \
    *(s32*)&((vec)->vx) = (s32)((x) & 0xFFFF) + (s32)((y) << 16); \
    ((vec)->vz) = (z)
```
Explanation: the engine truncates each axis of the difference to 16 bits (offset = `(s16)(particleQ8 − playerQ8)` per axis, i.e. a wrap at ±128 m in Q8) before the GTE projection. The header states the law without the truncation, and the header's own struct comment (`sh1_ufo.c:207-209`) even stresses x/z are s32 "past the s16 domain" (a 155 m emitter is 39680 Q8) — a reader could conclude the draw uses the full s32 difference. The PoC collect (`src/sh1_water.c:4140-4142`) also uses the full s32. **No behavioral divergence exists today**: I checked all five cutscene domains — emitter vs the step-8/9 camera-eye distances stay under 128 m (MAP4_S05 155 vs 154.31, `map4_s05.c:420`; MAP5_S01 −198.25 vs −196.53, `map5_s01.c:889`; MAP1_S03 −14 vs −13.91, `map1_s03.c:1532-1533`; the MAP6_S01 ring ≤ ~0.7 m around (−23,−1,18); the MAP6_S02 formation ≤ ~12 m from the (5.39, −19, −16.34) eye, `map6_s02_2.c:494`), so the engine never wraps in the shipped scenes. The omission only matters for hostile `--ufo-at` origins >128 m from the player.
Suggested fix: append to the header summary: "— each axis TRUNCATED to s16 by Math_SetSVectorFastSum (ufo.c:102's (u16) casts + math.h:256-258): the offset wraps at ±128 m (Q8 32768); the five cutscenes stay inside the domain".
Confidence: HIGH (decomp lines quoted; domain analysis recomputed for all five scenes).

### F4 — DOC-CLAIM, S3 — "a grayscale ramp" — the ENBAN CLUT is a green-lifted ramp, not grayscale
PoC `src/sh1_ufo.c:138-140` (verbatim):
```
/*   sheet     ENBAN.TIM (the disc file TIM/ENBAN.TIM, FILE_TIM_          */
/*             ENBAN_TIM): 4bpp, 128x128 texels, ONE 16-entry CLUT row —  */
/*             a grayscale ramp (entry 0 = 0x0000 the hole; entries 1..15  */
```
The shipped sheet `src/ufo_tim_data.h` (generated verbatim, tail of file, verbatim):
```
static const unsigned short g_ufoTimClut[16] = {
    0x0000,
    0x8842,
    0x9084,
    ...
    0xDAD6
};
```
Explanation: in BGR555 the entries 1..15 decode as R=B∈{2,4,…,22} with G=R+15∈{17,…,30} (e.g. 0x8842 → R=2, G=17, B=2; 0xDAD6 → R=22, G=30, B=22) — a monochrome ramp with a fixed green lift of +15/31, not a grayscale (R=G=B) ramp. The other two claims in the same sentence are exact (entry 0 = 0x0000; entries 1..15 all carry STP bit 15 — programmatically verified: 16 entries, `cv[0]==0`, all others `& 0x8000`). The same wording appears in `tools/extract_ufo_tim.py:39-40`.
Suggested fix: "a green-lifted monochrome ramp (R=B, G=R+15)".
Confidence: HIGH on the values (they are the shipped header's own bytes); MEDIUM on whether the owner considers the adjective a defect.

## 3) VERIFIED-CLEAN (laws/tables verified exact, with the decomp lines opened)

**RNG (PoC 249-266):** LCG multiplier 1664525 / increment 1013904223 (`src/main/rng.c:9` `nextSeed = (nextSeed * 1664525) + 1013904223;`); `Rng_Rand16 = Rng_Rand32() >> 17` (`rng.c:15-18`); `Rng_GenerateUIntFromInput(rand, low, high) = (u32)(rand) % ((high)-(low)+1) + (low)`, inclusive bounds, Rng_Rand16 base (`include/main/rng.h:62-91`); `Rng_SymmetricOffset(rand, range) = ((s32)((rand) % (range)) - ((range) >> 1))` (`ufo.c:34-35`). `ufo_rng/ufo_rand16/ufo_gen/ufo_symmetric_offset` are bit-equivalent for every used domain ((0,1) → n=2).
**Free-slot law (PoC 274-291):** `Particle_FreeSlotGet` (`src/bodyprog/gfx/env_effects.c:346-380`) — wrap search from `g_Particle_ActiveCount`, break on `field_A == 0`, `NO_VALUE` when `i == particleBufferSize`, write `field_A = partType`, `g_Particle_ActiveCount = partIdx + 1`. Port exact.
**Spawn law (PoC 294-307):** `Particle_UfoSpawn` (`ufo.c:13-29`) — `field_0.vx_0/vy_8/field_4.vz_4 = Q12_TO_Q8(pos)` (Q12_TO_Q8 = `>> 4`, `fixed_point.h:399-400`), `field_C.s_0.field_0 = arg1 / 2`, `field_C.s_0.field_2 = Q12_TO_Q8(arg2)`, `field_B = arg3`; the s16 stores (q3_12 = `signed short`, `include/decomp/types.h:20`; q19_12 = `signed int`, `types.h:26`; s_Particle = 20 bytes, `include/bodyprog/map/map.h:181-258`) modeled exactly by `ufo_s16`; the struct comment's ±128 m wrap note for vy_8 is correct (Q8 in s16).
**Struct field cites:** map.h:185 (`q19_12 vx_0`), :199 (`q19_12 vz_4`), :206 (`q3_12 vy_8`) all opened and match.
**Dispatch:** `env_effects.c:650-651` `case 35: g_MapOverlayHdr.func_B4(&poly, i);`; slot-loop skip of dead slots `env_effects.c:559-564` (`case 0: break`); `ParticleType_Ufo = 35` (`include/bodyprog/gfx/env_effects.h:57`); scratch player-Q8 feed `env_effects.c:399-404`, world matrix + `gte_ReadGeomScreen(&ptr->field_2C)` `:406-410`.
**Five overlay headers:** `.func_B4 = sharedFunc_800CE688_1_s03` at map1_s03/header.c:92, map4_s05/header.c:79, map5_s01/header.c:83, map6_s01/header.c:80, map6_s02/header.c:80 — all five lines opened; `ufo.c` #included by the five overlay TUs (map1_s03.c:192, map4_s05.c:20, map5_s01.c:24, map6_s01_2.c:17, map6_s02_2.c:22).
**Draw law (header 62-136, consumed by sh1_water.c):** kill-first `ufo.c:65`; beam `:66-97` (X=(i<<8)−160 → −160/96 `:74`, u0=0 `:75`, v0=(buf==0)?32:0 `:76`, W=(i==0)?256:64, H=FRAMEBUFFER_HEIGHT_PROGRESSIVE `:77` =224 per `data.h:17`, OT2.org[15] `:78`, tpage `getTPage(2, 0, ((buf<<4)+(i<<2))<<6, ((buf<<4)>>4 & 1)<<8)` `:82`, DR_STP 1 @ OT0.org[ORDERING_TABLE_SIZE−1] / DR_STP 0 @ OT2.org[0] `:89-95`); 4 quads `:99-153` (jitter adds `:109-111`, polyV `(Rng_GenerateUInt(0,1)==0)<<6` `:112`, GTE ldv0/rtps/stsxy/stsz `:119-122`, culls `z<=0 || z>>3 >= 0x800 || |x|>200 || |y|>160` `:124-129`, halfSize `((u16)field_0 * field_2C / z) >> 4` `:132`, corners `:136-139`, RGB 0x40 + setSemiTrans `:141-143`, UVs u128..255 / v polyV..polyV+63, `getClut(768,128)`, tpage 44 `:145-148`, OT bucket z>>3 `:150`). The 12-RNG-draws-per-particle claim is exact (quads 1-3 × 4 draws; quad 0 draws none).
**Tpage 44 decode:** bits 0-3 = 12 (page x 768), bit 4 = 0, bits 5-6 = ABR-1 additive, bits 7-8 = 0 = 4bpp — consistent with `getTPage`/`dumpTPage` (`include/psyq/libgpu.h:259-270`).
**Sheet origin inference:** `fs_queue.c:657` `tempRect.x = u + ((tPage[1] & 0xF) << 6)` and `:660` `tempRect.y = v + ((tPage[1] << 4) & 0x100)` — 128 + 768 = 896, y 0 — exact as the header states.
**Frame/draw order:** `GsDrawOt(OT0)` then `GsDrawOt(OT2)` (`src/bodyprog/sys/game_main.c:300-301`); `GsDefDispBuff2(0, SCREEN_DISPBUFF_Y_INTERLACED=32, 0, 256)` (`src/bodyprog/screen/draw.c:40` + `data.h:29-34`) — the two draw buffers at VRAM y 32..255 / 256..479 as claimed.
**Buffer counts (PoC 548-601):** map1_s03.h:23 = 300, map4_s05.h:17 = 250, map5_s01.h:12 = 200, map6_s01.h:22 = 200, map6_s02.h:19 = 200 — all five lines opened; `g_Particle_Buffer[MAP_PARTICLE_COUNT_MAX]` (`src/maps/common/particles/particle.c:43`).
**The five callers' rows (header 34-52; tables 323-408):** map1_s03.c:1523/1528/1534/1539 (all `(Q12(0.5), Q12(0.05), 0)` — case 8 has NO beam, correctly no beam table); map4_s05.c:411/416/426 `(Q12(0.6), Q12(0.15), 0)` + :421 `(Q12(1.0), Q12(0.2), 1)` + origin :394-396 in case 3 `(Q12(155), Q12(-16), Q12(28))`; map5_s01.c:880/885/1015 `(0.5, 0.05, 0)` + :890 `(1.0, 0.1, 1)`; map6_s01_2.c:775-777/784-786/821-823 `(0.5, 0.05, 0)` + :793-795 `(0.5, 0.05, i == 0)` — the PoC beam rows keep 2048/204 for ALL five (only flags differ) exactly like the engine; map6_s02_2.c:471-473/487-489 (cases 6/8, `(0.5, 0.05, 0)`) + :495-498 case 9 `(0.5, 0.15, 0)` + the tail :572-592 (skip gate `EventFlag_469 || D_800D3C8C < D_800D3C2C[i]` at :580, the 8.0 s gate at :510, drift `> Q12(1.5)` at :584). Every Q12 literal recomputed with TO_FIXED truncation: 2048/204/2457/614/4096/819/409/634880/−65536/114688/−94208/−4096/73728 — ALL exact.
**MAP6_S01 ring law (PoC 369-386, 471-479, 573-588):** `map6_s01_2.c:735-740` — `D_800D4174[i].vx = FP_FROM(D_800D4114[i].vx * Math_Sin(FP_TO(i, Q12_SHIFT) / 5), Q12_SHIFT) - Q12(23.0f)` etc.; the PoC's `((rad * sh_math_sin(ang)) >> 12) - 94208` is the same expression; angles (i<<12)/5 integer division; `D_800D4114` extern DVECTOR at map6_s01.h:35, `D_800D4174` VECTOR3[5] at :42. `sh_math_sin/cos` = `kSineTable[ang & 0xFFF]` / `[+0x400]` — instruction-exact vs `libkmath.s:19-28` (Math_Sin) and `:41-49` (Math_Cos, `lh 0x800($a0)` = +1024 entries), and the **full 5120-entry LUT byte-diffed: 0 differences** (script parse of `libkmath.s` `.short` table vs `sh_sine_table.h`).
**Timing (PoC 195, 690-695):** `TIMESTEP_30_FPS = Q12(1.0f/30.0f)` = 136 (`data.h:63`; TO_FIXED truncates 136.53→136) = UFO_TS30; the stall dt 273 is the engine's own V_BLANKS_MAX-capped value: `game_main.c:136` `V_BLANKS_MAX 4`, `:284` `g_VBlanks = MIN(g_VBlanks, V_BLANKS_MAX)`, `:287` `vCount = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN)` (1052), `:292` `g_DeltaTime = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE)` → 1052×1063>>12 = **273** (and a normal 2-vblank frame: 526×1063>>12 = 136). Both constants exact.
**Projection distance:** UFO_GEOM_SCREEN 224 = `SCREEN_GEOM_DIST` = `g_GameWork.gsScreenHeight` = `FRAMEBUFFER_HEIGHT_PROGRESSIVE` non-interlaced (`data.h:47-49`, `draw.c:35`); ORDERING_TABLE_SIZE 2048 (`data.h:56`, = the engine's 0x800 cull bound).
**Declarations/type claims:** `extern VECTOR3 D_800E200C` (map1_s03.h:42), `extern DVECTOR D_800D4114[]` (map6_s01.h:35 — no initializer in sources, matching the "recovered from BIN" claim), `extern VECTOR3 D_800D3B78[]` / `extern u16 D_800D3C2C[]` / `extern s32 D_800D3C8C` (map6_s02.h:60/:62/:71 — the u16 skip-table type matches the PoC's `uint16_t kUfoSkipMap6S02`).
**BIN-recovered values (unverifiable in this sandbox — no sh1_assets; arithmetic + gates):** kUfoEmitMap1S03 (−57344, −47104, 98304 = Q12(−14, −11.5, 24), file-offset 0x800E200C−0x800C9578 = 0x18A94 consistent); kUfoEmitMap5S01 (−812032, −58368, −38912 = Q12(−198.25, −14.25, −9.5); the re-point cites map5_s01.c:939-940 `vy=Q12(-13.0f)/vz=Q12(2.5f)` and :975-977 `vy=Q12(-15.75f)/vz=Q12(-12.25f)` opened and exact); kUfoEmitMap6S02 (y uniform −77824 = Q12(−19.0); the eye cite map6_s02_2.c:494 (5.39, −19.0, −16.34) exact); kUfoRingTabMap6S01 radii |vx| 1802..2785 = 0.44..0.68 m as claimed; kUfoSkipMap6S02 all in [28672..32358] = 7.0..7.9 s, all < 32768 = Q12(8.0) as claimed. All are gate-checked in the asset environment (w199_ufo_rows_test.py D1-D3) per the W199/W208 records.
**ENBAN sheet + PR #1088 (verified present):** `tools/extract_ufo_tim.py:143-153` now slices `pix[v * iw * 2:(v + 1) * iw * 2]` and loops `range(min(iw * 2, W // 2))` — the FULL 64-byte row (the pre-fix bug consumed only iw=32 bytes); the checked-in `g_ufoTimIdx` has 5478 non-zero texels in u 64..127 (the half-decode symptom absent), 128 rows × 128 nibbles all in 0..15, both 128×64 frames populated; CLUT: 16 entries, entry 0 = 0x0000, entries 1..15 all carry STP bit 15 — exactly the documented law (the disc TIM itself is absent from this sandbox; F6 passed with the asset per the W208 record, and the F6 gate's own bound was widened to range(64) at #1088).
**PR #1089 (verified present):** `map6_s01_2.c:724` is `Fs_QueueStartReadTim(FILE_TIM_ENBAN_TIM, FS_BUFFER_1, &D_800D410C);` — the corrected cite appears in all four copies (tools/extract_ufo_tim.py:12 and :168, src/ufo_tim_data.h:7, src/sh1_scene.c:965/sh1_platform.c:193 blocks) and the other four TIM-load cites (map1_s03.c:1479, map4_s05.c:360, map5_s01.c:830, map6_s02_2.c:423) all open at exactly those lines.
**PR #1090 (verified present):** sh1_ufo.c:153-155 correctly describes 1664525/1013904223 as multiplier/increment (not "seed"), citing rng.c:5-18 (the LCG at :9).
**PR #1091 (verified present):** the kUfoEmitMap6S01 comment now states ufo_reset computes the ring for EVERY overlay-3 path (ufo_reset:579-588 runs the engine's own law through the verbatim LUT for both the armed and room-model paths; only size/jitter/flags survive the table copy).
**Tick/frame-pair equivalence:** the engine's per-frame order is spawn (map event) → draw kill (func_8005E89C → ufo.c:65); the PoC's tick does kill-then-spawn. Slot-trajectory analysis (search always starts at activeCount, only one live generation exists at spawn time in both, wrap identical) shows the two orders produce IDENTICAL slot indices in steady state; the head-free exists for the PoC's multi-tick catch-up ticks without renders — documented in-code (sh1_ufo.c:617-625).
**Harnesses:** `w149_ufo_family_test.py` run at this checkout with `--decomp decomp_ref`: **F1-F5 ALL PASS** (the LIVE-decomp parse of the draw/spawn/struct/wiring laws); `w201_ufo3timer_test.py` 4 ok / 0 FAIL; `ufo3_actor_shift_test.py` SKIP (no GLB corpus); `w199_ufo_rows_test.py` A/B layers pass, D SKIPs (asset-absent class). The sh1_dms.c walk consumer's five motion laws (drift/bob/flight/ring-expansion/ascent) were cross-checked against map1_s03.c:1542-1545, map4_s05.c:426-452, map5_s01.c:897-1013, map6_s01_2.c:801-819, map6_s02_2.c:584-589 — every Q12 literal (−4915/−1638/14336/−71680/−59392/10240/3686/4915/2457/6553) exact under TO_FIXED truncation.

## 4) KNOWN-DEFERRED / LEDGERED (do not re-report)

1. **W151 (WORKLOG ~16501), OWNER-DEFERRED:** "the UFO family in MAP4_S05 (ufo.c at header.c:79, type 35 — shares the particle buffer with the acid; a future wave's mandate if the owner wants it modelled)" — the acid+UFO shared-buffer interaction in MAP4_S05.
2. **The W149/W199 room-model approximation (documented owner decision):** the engine NEVER spawns the family outside the five cutscene drivers (ufo.c:10-11); the PoC's POST-event room model fires the per-frame cadence when no cutscene is armed (g_ufoCsHold=0), and the hold stands it down under an armed walk — the module header itself documents this as the W149 design (sh1_ufo.c:174-188, 425-449).
3. **The module RNG stream discipline (documented):** a per-module fixed-seed stream (`--ufo-seed`) instead of the engine's shared global kernel stream — the fire/snow family discipline, disclosed in-header (153-158, 231-233).
4. **The beam's STP machinery (documented):** the DR_STP/GP0-0xE6 write-mask bracket (ufo.c:89-95) has no PoC RGB-raster equivalent; the beam latches (`beamThisFrame`, set by the sh1_water.c collect at :4128) and paints nothing — the header's identity analysis (RGB output equivalence) stands (unity modulate 128 + ABR-0 self-blend = identity; verified ufo.c:73-78 + the buffer-layout cites).
5. **W183 (answered):** sh1_ufo.c is LIVE (30 Hz tick, collected in sh1_water.c), not catalog-only; AUDIT.md:1044's "`<ufo>` family is catalog-only" refers to the camtrack TV-channel catalog tag, not this module.
6. **Asset-dependent gate layers (environment, not code):** in THIS sandbox `/home/z/my-project/sh1_assets/` (ENBAN.TIM, MAP*.BIN) and the staged room GLBs are absent, so w149 F6 and the R-layer census, w199 D, and ufo3_actor_shift cannot run; they passed in the W208/W199 asset environments per the WORKLOG records. The .github/workflows directory is empty in this checkout (no CI yml to check for ufo references).
7. **Prior verdicts:** W187-E "NO law bugs" (superseded in part by W208 #1088, which found the extractor bug W187-E's circular re-run missed); W199 #1027/#1037 (the spawn rows + armed-cutscene law); W208 #1088-#1091 — all verified present above.

## 5) NEXT ACTIONS (suggested, research-only)

- Ship the four one-line comment corrections (F1-F4) as a single docs PR (no code, no table regen; the w149 F5 layer is comment-text-insensitive — the F3 static-row/beam-table regexes still match).
- If desired, close F3 more strongly by documenting the s16 offset-wrap law in sh1_water.c's collect comment (the code itself needs no change — the five cutscene domains are wrap-free).
- Optionally extend w149 F3 or w199 D with a kUfoRingTabMap6S01-vs-MAP6_S01.BIN(@0xAB9C) check so F2's parenthetical can be made true instead of corrected.
