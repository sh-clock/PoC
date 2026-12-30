# W220 — CUTSCENE BLOOD / GLASS / FIRE (adjacent: smoke, UFO, elast) VFX AUDIT

Wave W220. READ-ONLY audit (no source modified). Decomp: `decomp/` (all cites
verified at the lines this session). Port: `PoC/` HEAD. Scope: VFX fired by
CUTSCENE DRIVERS (the sysStateSteps switch fns of the 44-DMS corpus +
the ending-family wrappers), not gameplay/combat VFX.

This audit re-derives the ground truth from scratch and re-tests the prior
w188 audit's claims (`evidence/w188-cutscene-audit/CS-6-fx-wiring.md`), which
predates the W181 (blood rows), W215 (glassvis rows) and the smoke-row landings.

------------------------------------------------------------------------------------------

## 1. GROUND TRUTH CENSUS — every decomp cutscene-VFX site

Module map (decomp): blood family = `func_8005F6B0` (splash) /
`func_800625F4` (pool) / `func_8005E70C` (clear) in
`src/bodyprog/gfx/env_effects.c` (:782/:1861/:311); fire emitter start =
`sharedFunc_800CAAD0_1_s05` (`src/maps/common/particles/fire.c:26`); glass
break = `sharedFunc_800CCB8C_0_s01` (`src/maps/common/particles/glass.c:32`);
smoke = `sharedFunc_800CB7F4_1_s01` (`src/maps/common/particles/smoke.c:19`);
UFO = `Particle_UfoSpawn` (`src/maps/common/particles/ufo.c:13`); acid/drool =
combat-only (see §4). A sixth family, the "ELAST" instanced-skin effect
(`func_800D947C` init / `func_800D917C` update / `func_800DA04C` draw,
`map7_s03_3.c`), is fired by the ending drivers — see §1.6.

### 1.1 BLOOD — splash (func_8005F6B0)

**B1 — AMUSE1 step 2 (the Harry hand-wipe blood), USA type-15 window re-fire.**
`src/maps/map6_s04/map6_s04_2.c:2491-2494` (driver `func_800E3244` @:2427):
```c
        case 2:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(0.0f), Q12(24.0f), false, true);
            func_800E73B4(g_Cutscene_Timer);
            break;
```
`func_800E73B4` (:3878-3905) — per-tick, gated on the cutscene window:
```c
    if (arg0 > Q12(6.0f) && arg0 < Q12(8.0f))
    {
        Vw_CoordHierarchyMatrixCompute(&g_SysWork.playerBoneCoords[HarryBone_RightHand], &sp10);
        ... sp30 = { 10, -17, 30 }; gte_rt(); gte_stlvnl(&sp38);
        sp48.vx = Q8_TO_Q12(sp38.vx); ... (vy, vz likewise)
#if VERSION_EQUAL_OR_NEWER(USA)
        func_8005F6B0(&NPC_CHARA(0), &sp48, 9, 15);
#else
        func_8005F6B0(&NPC_CHARA(0), &sp48, 9, 1);
#endif
    }
```
Constants: window Q12(6)..Q12(8); bone = HarryBone_RightHand + local SVECTOR
{10,-17,30} (Q8→Q12 ⇒ offsets 160/-272/480); splash (size 9, type 15 USA /
type 1 otherwise); target chara NPC_CHARA(0).

**B2 — LAST3 step 49 (the birthing-room blood rain interval re-fire).**
`src/maps/map7_s03/map7_s03_3.c:6454-6471` (driver `func_800E514C` @:6111):
```c
        case 49:
            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(418.0f), Q12(498.0f), true, true);
            g_SysWork.sysStateStepData[0] += g_DeltaTime;
            NPC_CHARA(5).timer_C6    += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 1.0f / 16.0f);
            if (g_SysWork.sysStateStepData[0] > Q12(0.3f))
            {
                localRand           = Rng_Rand16();
                pos.vx              = NPC_CHARA(0).position.vx + Q12(0.2f);
                pos.vy              = NPC_CHARA(0).position.vy + Q12(-0.9f);
                pos.vz              = NPC_CHARA(0).position.vz + Q12(0.2f);
                g_SysWork.sysStateStepData[0] -= Q12(0.2f);
                g_SysWork.sysStateStepData[0] -= Rng_GenerateIntFromInput(localRand, 0, Q12(0.1f) - 1);
                func_8005F6B0(g_SysWork.npcs, &pos, 8, 1);
            }
```
Constants: re-fire every Q12(0.3) minus a 0..Q12(0.1) rng draw; pos = NPC0 +
Q12(0.2,-0.9,0.2); splash (size 8, type 1).

### 1.2 BLOOD — pool (func_800625F4)

**P1 — HP1F03 step 0 ×3 (the first-visit hospital corridor stains).**
`src/maps/map3_s00/map3_s00_2.c:163-165` (driver `func_800D0CF8` @:124, case 0):
```c
            func_800625F4(&Q12_VECTOR3(95.8f, 0.0f, 101.27f), 0x48, 2, 1);
            func_800625F4(&Q12_VECTOR3(96.05f, 0.0f, 101.07f), 0x48, 2, 1);
            func_800625F4(&Q12_VECTOR3(96.1f, 0.0f, 100.68f), 0x48, 2, 1);
```
Constants: r=0x48=72, color 2, growth 1.

**P2 — POOL1 steps 21 + 45 (the Kaufmann bar-fight pools).**
`src/maps/map5_s02/map5_s02_2.c:650` (driver
`MapEvent_KaufmannBarFightCutscene` @:497, case 21):
```c
            func_800625F4(&Q12_VECTOR3(139.3f, 0.0f, 23.6f), 120, 3, 1);
```
Case 45 (:778-781, the skip-path twin, gated on the D_800D94F4 branch flag):
```c
            if (D_800D94F4 == 1)
            {
                NPC_CHARA(1).model.stateStep = 3;
                func_800625F4(&Q12_VECTOR3(139.3f, 0.0f, 23.6f), 120, 3, 1);
            }
```
Constants: r=120, color 3, growth 1. (D_800D94F4 is set to 2 at case 21
:652, to 1 at :581/:766 — the skip gate picks which twin fires; exactly one
fires either way.)

### 1.3 BLOOD — clear (func_8005E70C)

**C1 — LAST3 step 50.** `src/maps/map7_s03/map7_s03_3.c:6487`:
```c
            func_8005E70C();
```
**C2 — POOL1 step 46 (the FILTERED clear).** `map5_s02_2.c:784-792`:
```c
        case 46:
            for (i = 0; i < ARRAY_SIZE(g_Particle_Buffer); i++)
            {
                if (g_Particle_Buffer[i].field_A == 1)
                {
                    g_Particle_Buffer[i].field_A = 0;
                }
            }
```
(type-1 particles only — a filtered clear, not func_8005E70C.)

**C3/C4 — the pre-ending wrapper clears.** `map7_s03_3.c:5546`
(`func_800E3B6C` @:5533, case 0 — the wrapper that launches LAST4) and
`map7_s03_3.c:5608` (`func_800E3D18` @:5594, case 0 — the wrapper that
launches LAST5):
```c
            func_8003D03C();
            Player_EmptyWeaponHandSet();
            func_8005E70C();          // :5546 / :5608
            D_800F4805++;
```
Both fire the FULL clear at the wrapper's case 0, before the sub-driver runs.

### 1.4 GLASS (sharedFunc_800CCB8C_0_s01)

**G1/G2 — CAFE2 steps 15/17 (the cafe window double break).**
`src/maps/map0_s01/map0_s01_events.c:687-690` (driver
`MapEvent_AirScreamerIntroCutscene` @:577, case 15):
```c
        case 15:
            sharedFunc_800CCB8C_0_s01(&D_800CCA1C, &D_800CCA28, Q12(2.5f), Q12(0.05f), Q12(0.6f), Q12(0.4f), Q12(0.1f), 0);
            Sfx_WithFlagsPlay(Sfx_Unk1373, &D_800CCA34, Q8(0.5f), SfxFlag_None);
```
Case 17 (:700-704):
```c
        case 17:
            sharedFunc_800CCB8C_0_s01(&D_800CCA40, &D_800CCA4C, Q12(3.0f), Q12(0.08f), Q12(0.4f), Q12(0.4f), Q12(0.058f), 0);
```
Named consts (:570-574): `D_800CCA1C={Q12(0.8),Q12(-1.4),Q12(267.7)}`,
`D_800CCA28={Q12(0.3),Q12(-1.4),Q12(267.7)}`,
`D_800CCA40={Q12(0.8),Q12(-1.4),Q12(273.9)}`,
`D_800CCA4C={Q12(0.3),Q12(-1.4),Q12(273.9)}`. Timer head start Q12(26.0)
at :599 (the break clock's offset).

**G3 — the Nowhere window (NOT in the 44-DMS corpus).**
`src/maps/map7_s01/map7_s01_2.c:962` (`func_800D8FF8` case 6 — an EVENT
cutscene, no DMS):
```c
            sharedFunc_800CCB8C_0_s01(&D_800CC594, &D_800CC5A0, Q12(2.4f), Q12(0.022f), Q12(0.18f), Q12(0.2f), Q12(0.05f), 0);
```

### 1.5 FIRE + SMOKE + UFO

**F1 — AQRM steps 0/9/default (the antique-shop flare).**
`src/maps/map4_s01/map4_s01_2.c:828-847` (driver `func_800D3420` @:787,
case 0) — the full 22-field cfg write then the emitter start:
```c
            sharedData_800D8568_1_s05.field_1  = 3;
            sharedData_800D8568_1_s05.flags     = (1 << 4) | (1 << 0);
            sharedData_800D8568_1_s05.field_C   = 0xFA;
            ... (18 more fields, verbatim in sh1_fire.c kFireCfgMap4S01)
            sharedFunc_800CAAD0_1_s05();
```
Kills: case 9 (:936-939) and the default END clause (:1062-1065) — the
backward all-slot `field_A = 0` loop; the keep-alive `D_800D5B06`
(:824/:876/:934/:1061) holds the burn between.

**S1 — AMUSE1 smoke stages 0/1/2/3 (the parasite smoke).**
`src/maps/map6_s04/map6_s04_2.c` (driver `func_800E3244` @:2427), the
`func_800E7944(stage)` choreography:
- case 6 :2515 → `func_800E7944(0)` — start (config write + emitter start
  `sharedFunc_800CB7F4_1_s01()` at :4044);
- case 7 :2521 → `func_800E7944(2)` — re-anchor (per-tick, while the
  case-7 timer holds);
- case 8 :2528 → `func_800E7944(1)` — shrink + the follow switch
  (`D_800EBB7C = 1`);
- case 9 :2534 → `func_800E7944(2)` — re-anchor (per-tick);
- case 10 :2543 → `func_800E7944(3)` — kill;
- default :2657 → `func_800E7944(3)` — kill at END.
`func_800E7944` (:3981-4065) anchors the emitter to a live NPC BONE —
`npcBoneCoordBuffer[0x1F]` + local SVECTOR {0, 0xFFF2, 20} when
`D_800EBB7C != 0` (the parasite), else `npcBoneCoordBuffer[1]` +
{0, 0xFFD7, -21} — then stage 0 writes the cfg block (field_A=0x266,
field_1=0x1C, field_C=-0x199, field_E=0x51, field_12=-0x80 …) and calls
`sharedFunc_800CB7F4_1_s01()`; stage 3 kills every 13/14-type slot
(:4054-4064).

**U1..U5 — the five UFO-ending drivers' Particle_UfoSpawn.**
UFO1 `map1_s03.c:1523-1539` (driver `func_800DCDDC` @:1438, steps 6-9, 4
calls, `&D_800E200C, Q12(0.5), Q12(0.05), 0`, with the step-9 drift law
`vx += dt*Q12(-1.2), vy += dt*Q12(-0.4)`); UFO2 `map4_s05.c:411-426`
(driver `func_800D6BC0`); UFO3 `map5_s01.c:880-1015` (driver
`func_800EC42C`); UFO4 `map6_s01_2.c:777-823` (driver `func_800D2658`);
UFO5 `map6_s02_2.c:473-582` (driver `func_800CFC34`). Constants per call:
`(&D_800Dxxxx[i], Q12(0.5), Q12(0.05), 0|1)` with the beacon variants
`Q12(1.0), Q12(0.2), 1`.

### 1.6 THE ELAST INSTANCED-SKIN FAMILY (adjacent — the ending drivers fire it)

`map7_s03_3.c`:
- `func_800D9394` (:1945-1980) loads the ELAST/ELAST2/EF1/ELAST3 TIMs —
  called at :5472 (the ending master-dispatch END* case 0, fn region of
  `func_800E3390` @:5268), :6080 (`func_800E4714` — the LAST12 branch) and
  :7136 (LAST5 `func_800E7380`).
- `func_800D947C` (:1982-2008) inits the 80-slot instanced-effect array
  (`D_800F3D48 = FS_BUFFER_27; memset(..., 0xA7, 0x1900)`) — called by
  LAST4 `func_800E62CC` :6696, LAST5 :7136, ENDAA `func_800E787C` :7298,
  ENDBA `func_800E86BC` :7700, ENDC `func_800E8D20` :7905.
- Update `func_800D917C` (:1878) / draw `func_800DA04C` (:2325) ride the
  map overlay header's `.func_44 = func_800E9874` (`map7_s03/header.c:63`),
  which per-tick runs `func_800E1854()` + `if (D_800F4820 != 0) …
  func_800D917C()` (`map7_s03_3.c:8233-8249`).
This is a full driver-fired visual family (the writhing skin/flesh instances
of the finale), distinct from the lightning module's use of the same ELAST
textures.

------------------------------------------------------------------------------------------

## 2. PORT COVERAGE MATRIX

| Decomp site | Port site | Verdict |
|---|---|---|
| B1 AMUSE1 splash (:2492→:3878-3905) | row `k_semCBloodSplashes[0] = { 2, 0, 9, 15, 1, 1, "HERO", 160, -272, 480, 24576, 32768, 0 }` (`sh1_dms_dr_tab.h:6398-area`); apply → `sh1_blood_cutscene_splash` (`sh1_dms.c:8959`, `sh1_blood.c:963`) | **VERBATIM** — window Q12(6)..Q12(8)=24576..32768, bone offsets Q8_TO_Q12(10,-17,30)=160/-272/480, size 9 type 15, per-tick row (`repeat`), chara HERO |
| B2 LAST3 splash (:6454-6471) | `k_semCBloodSplashes[1] = { 49, 0, 8, 1, 0, 2, "LITL", 819, -3686, 819, 0, 0, 1229 }` | **VERBATIM** — offsets Q12(0.2,-0.9,0.2)=819/-3686/819, interval Q12(0.3)=1229, size 8 type 1 |
| P1 HP1F03 pools (:163-165) | `k_semCBloodPools[0..2] = { 0, 0, 72, 2, 1, 392396, 0, 414801 }, {…,393420,0,413982}, {…,393625,0,412385}` | **VERBATIM** — r=0x48=72, color 2, growth 1; xQ12 = Q12(95.8/96.05/96.1), zQ12 = Q12(101.27/101.07/100.68) |
| P2 POOL1 pools (:650, :778-781) | `k_semCBloodPools[3..4] = { 21, 0, 120, 3, 1, 570572, 0, 96665 }, { 45, … }` | **VERBATIM** — r=120, color 3, growth 1, Q12(139.3)/Q12(23.6); BOTH rows present (steps 21 + 45) |
| C1 LAST3 clear (:6487) | `k_semCBloodClears[0] = { 50, 0, 0 }` → `sh1_blood_cutscene_clear(0)` (`sh1_dms.c:9042`) | **VERBATIM** (full clear) |
| C2 POOL1 filtered clear (:784-792) | `k_semCBloodClears[1] = { 46, 0, 1 }` → `sh1_blood_cutscene_clear(1)` (`sh1_dms.c:9053`, `sh1_blood.c:984`: `g_bloodReqClear = filtered ? 2 : 1`) | **VERBATIM** (filtered=1) |
| C3 pre-LAST4 clear (:5546) | none — LAST4's driver entry carries `k_semCBloodClears + 1, 0` (count **0**) | **MISSING** |
| C4 pre-LAST5 clear (:5608) | none — LAST5's driver entry carries `k_semCBloodClears + 1, 0` (count **0**) | **MISSING** |
| G1+G2 CAFE2 glass (:688, :701) | `k_semCGlassBreaks[] = { 15, 0, 0, 0, 0, 3276, -5734, 1096499, 1228, -5734, 1096499, 10240, 204, 2457, 1638, 409 }, { 17, 0, 0, 1, 0, 3276, -5734, 1121894, 1228, -5734, 1121894, 12288, 327, 1638, 1638, 237 }` (`sh1_dms_dr_tab.h:6402-6405`); walk `sem_glass_group` (`sh1_dms.c:9725`) → `sh1_glass_cutscene_break` (`sh1_dms.c:8652` → `sh1_glass.c:712`, pending consume :818-822 gated on the armed hold :777) | **VERBATIM** — all 7 Q12 scalars + both named VECTOR3 consts resolved (Q12(0.8)=3276, Q12(-1.4)=-5734, Q12(267.7)=1096499, Q12(273.9)=1121894, Q12(2.5)=10240, Q12(0.05)=204, Q12(0.6)=2457, Q12(0.4)=1638, Q12(0.1)=409 / Q12(3.0)=12288, Q12(0.08)=327, Q12(0.058)=237) |
| G3 Nowhere window (:962) | no glassBreak rows (the table above has exactly 2 rows, both overlay 0 = CAFE2); the module's room-stand-in fixed tick (253) + `kGlassBreakMap7S01[1]` (`sh1_glass.c:321`) | **MISSING (corpus class)** — an event cutscene outside the 44-DMS corpus; the break fires from the module's own session clock, not a walk step |
| F1 AQRM fire (:828-847, :936-939, :1062-1065) | `k_semCFireStarts = { 0, 1, 3, 2 }`, `k_semCFireKills = { 9, 1 }, { -1, 1 }`; walk → `sh1_fire_cutscene_start(cfg, mode)` (`sh1_dms.c:8487`, `sh1_fire.c:584`) | **VERBATIM** — mode 3, cfg 2 (kFireCfgMap4S01), kills at step 9 + END default |
| S1 AMUSE1 smoke (:2515/:2521/:2528/:2534/:2543/:2657) | `k_semCSmokeStages[] = { 6,0,0,0,"MSB",0,-656,-336 }, { 7,0,2,1,"MSB",… }, { 8,0,1,0,"ICU",0,-224,320 }, { 9,0,2,1,"ICU",… }, { 10,0,3,0,"",… }, { -1,0,3,0,"",… }`; `sem_smoke_stage_apply` (`sh1_dms.c:8549`) → `sh1_smoke_cutscene_stage(1, stage, x,y,z)` (`sh1_smoke.c:605`), consume gated `S->overlay == 1` (MAP6_S04) | **VERBATIM** rows (stage choreography + the per-tick `repeat` re-anchors at 7/9); the emitter anchor is a **documented approximation** — the DMS chara track + fixed offsets (0xFFD7=-41×16=-656, -21×16=-336 / 0xFFF2=-14×16=-224, 20×16=320) stands in for the engine's live BONE matrix anchor (`npcBoneCoordBuffer[0x1F]/[1]`, :3996-4028) |
| U1..U5 UFO spawns | `k_semCUfoSpawns[]` (8+ rows, Q12 scalars 2048/204/4096/819 = Q12(0.5)/Q12(0.05)/Q12(1.0)/Q12(0.2), flags 0/1) + `sem_ufo_tick` (`sh1_dms.c:9171`, called :12271) + `sh1_ufo_cutscene_arm` (`sh1_ufo.c:463`) | **WIRED** (rows + tick live; per-site position fidelity not exhaustively re-checked this session) |
| §1.6 ELAST family | `sh1_lightning.c` uses the ELAST TIMs for BOLTS only (`elast_tim_data.h` :65, sheets :390-399/:627-629; a comment at :2423 cites `func_800D947C` in LAST5 case 5's arm) | **OPEN QUESTION** — see §5 |

Walk-side wiring verified end-to-end for every row family above:
`sem_blood_group`/`sem_blood_tick` (sh1_dms.c:9706/:12224; splash :8959,
pools :9014/:9028, clears :9042/:9053, emitter follow :9104/:9151),
`sem_smoke_group`/`sem_smoke_tick` (:9722/:12237),
`sem_glass_group`/`sem_glass_hold_arm` (:9725/:11333, hold :8724, reset
:5012), `sem_ufo_tick` (:12271), fire start (:8487). The module entry points
all exist and are invoked (`sh1_blood.c:963-1010`, `sh1_smoke.c:601-645`,
`sh1_glass.c:707-741`, `sh1_fire.c:580-584`).

------------------------------------------------------------------------------------------

## 3. CONFIRMED BUGS

### BUG-1 — the pre-ending wrapper blood clears have NO port rows (C3/C4)

Decomp (both sides quoted in §1.3): `map7_s03_3.c:5546` and `:5608` fire
`func_8005E70C()` (the FULL particle clear, env_effects.c:311) at the
wrapper machines' case 0 — the wrapper runs immediately BEFORE LAST4
(`func_800E3B6C` case 1 → `func_800E62CC`) and LAST5 (`func_800E3D18`
case 1 → `func_800E7380`).

Port: the compiled table `k_semCBloodClears` (`sh1_dms_dr_tab.h`) contains
exactly TWO rows — `{ 50, 0, 0 }` (LAST3) and `{ 46, 0, 1 }` (POOL1) — and
the LAST4/LAST5 driver entries both read `k_semCBloodClears + 1, 0`
(pointer offset 1, **count 0** — no rows attached). Searches that ruled out a
false positive: (a) the full `k_semCBloodClears` table read in situ — no
wrapper rows exist anywhere in it; (b) grep of `sh1_dms.c` for any
`blood_clear`/`5E70C` reference tied to the ending chain — the only fires
are the two step-matched group/tick paths (:9042/:9053); (c) the decomp
LAST4/LAST5 drivers themselves (`func_800E62CC` :6601+, `func_800E7380`
:7082+) contain no `func_8005E70C` call — the clear is genuinely the
wrapper's, so attaching it to the LAST4/LAST5 driver rows would be the wrong
place; it belongs on the ending-dispatch chain rows that model
`func_800E3B6C`/`func_800E3D18` (per CUTSCENE_LOADER_DESIGN.md §6 item 5,
the master chain IS modeled).

Why it matters: on a route where the player enters the finale with blood
decals alive (combat-soiled), the engine wipes them at the wrapper; the port
does not — stale blood through the entire LAST4/LAST5 ending playback.

Exact fix: add two bloodClear rows to the semantics chain — the
ending-dispatch rows that model `func_800E3B6C` case 0 and `func_800E3D18`
case 0 (the `master-chain` row family in `tools/gen_cutscene_drivers.py` →
`driver_semantics.json` → the embedder → `sh1_dms_dr_tab.h`), each carrying
`{ step 0, filtered 0 }`, consumed by the existing
`sh1_blood_cutscene_clear(0)` path — implementing decomp
`map7_s03_3.c:5546` and `:5608` verbatim.

### BUG-2 — the Nowhere-window glass break (G3) is still stand-in-timed

Decomp: `map7_s01_2.c:962` — `sharedFunc_800CCB8C_0_s01(&D_800CC594,
&D_800CC5A0, Q12(2.4), Q12(0.022), Q12(0.18), Q12(0.2), Q12(0.05), 0)` at
`func_800D8FF8` case 6 — an EVENT cutscene (no DMS, not one of the 44).

Port: `k_semCGlassBreaks` has exactly 2 rows (both overlay 0 = CAFE2 steps
15/17) — NO map7_s01 rows; the module fires the break from its own session
clock (`GLASS_BREAK_EVENT_TICK_MAP7_S01` = 253 ticks, `sh1_glass.c:201`,
`glass_event_tick` :785) for ANY armed map7_s01 session, per the gate
`g_glassCsHold` + overlay match (`sh1_glass.c:777`). False-positive checks:
the full glassBreak table read in situ (2 rows only); `sh1_glass.c` carries
`kGlassBreakMap7S01[1]` (:321) with the verbatim constants but no walk row
can reach it (the walk fires only `k_semCGlassBreaks` rows).

Why it matters: the break fires at a fixed 253 ticks into any map7_s01
cutscene session (NURSE1/NURSE2/DRIVR included) where the engine has no
break, and the actual Nowhere-window event cutscene is not playable in the
port at all (corpus class — same verdict as w188 §2, still true).

Exact fix: this is a corpus-class gap (the event cutscene cannot be played);
the interim accuracy fix is to keep the verbatim `kGlassBreakMap7S01`
constants and gate the stand-in fire to the modeled Nowhere event when that
cutscene class gains a walk, or add a glassBreak row to whatever driver row
models `func_800D8FF8`'s trigger if/when it is modeled.

------------------------------------------------------------------------------------------

## 4. RULED-OUT SUSPECTS (looked wrong, isn't — with evidence)

- **"CAFE2 glass missing/mistimed" (the w188 §2 headline bug)** — FIXED at
  HEAD by W215: the glass break now fires from the walk's own step rows
  (steps 15/17) with all constants verbatim (matrix row in §2; the module's
  own fixed-tick stand-in is stood down by `sem_glass_hold_arm`,
  sh1_dms.c:11333 → `sh1_glass_cutscene_hold`, sh1_glass.c:707-709/:777).
  Ruled a non-bug by reading both the row table and the consume gate.
- **"AMUSE1 smoke missing" (the w188 §3 headline bug)** — FIXED: 6 smoke
  stage rows + the per-tick re-anchor rows + the module consume exist
  (matrix row S1). The anchor is a documented approximation (DMS chara
  origin + fixed offsets vs the live bone), not a missing effect.
- **"The four DMS-corpus blood sites missing" (w188 §1's residual)** — all
  four have verbatim rows (matrix B1/B2/P1/P2/C1/C2); w188 itself marked
  them landed by W181; re-confirmed field-by-field this session.
- **"AQRM fire unwired"** — wired verbatim (matrix F1; also w188 §5's
  finding, re-confirmed).
- **Combat/NPC-AI VFX sites are NOT cutscene bugs** (out of scope, verified
  at the lines): `dahlia.c:279`, `stalker.c:1924`, `romper.c:1131`,
  `split_head.c:403` (blood splash in enemy AI), `combat.c:1523` (the
  generic hit splash), `twinfeeler.c:2243` + `floatstinger.c:457/:485`
  (acid), `split_head.c:1775` (drool), `game_boot.c:264` (boot-time clear).
- **Event-cutscene VFX outside the 44-DMS corpus** (verified to exist at
  the decomp lines; the port cannot play these cutscenes — a corpus class,
  not a walk bug): `map3_s05.c:538/:560-561/:591-597` (the AltHospital
  fireplace fire lit/ramp/kill), `map1_s05.c:136/:245-246` (the two church
  fireplace flares) + `:313` (boot fire), `map3_s03.c:832-833` +
  `:1083-1090` (the blood-pack pools / kitchen stains), `map4_s05.c:250`
  (an event clear), `map1_s01.c:252` (the chemical-statue smoke),
  `map1_s03.c:740/:860` (sewer water), `map7_s01_2.c:962` (BUG-2 above).
- **POOL1 case-45 "duplicate" row** — not a bug: the decomp fires the pool
  from either case 21 or case 45 depending on the D_800D94F4 branch
  (map5_s02_2.c:546/:581/:652/:766/:778); exactly one fires per run; both
  port rows are correct.

------------------------------------------------------------------------------------------

## 5. OPEN QUESTIONS (could not resolve within this session's budget)

1. **The ELAST instanced-skin family (§1.6).** The ending drivers
   (LAST4/LAST5/ENDAA/ENDBA/ENDC + the master dispatch) fire a full
   driver-fired visual family — `func_800D9394` (TIM loads), `func_800D947C`
   (80-slot init), `func_800D917C`/`func_800DA04C` (update/draw via
   header.c:63 `func_44 = func_800E9874`). The port's `sh1_lightning.c` uses
   the ELAST textures for bolt rendering and a comment (:2423) cites
   `func_800D947C` in LAST5 case 5's arm — but I could not verify whether
   the instanced family's update/draw path is actually consumed end-to-end,
   or whether only the lightning bolt use of the textures is real. Needs a
   dedicated pass over `sh1_lightning.c` + the ending walk rows.
2. **UFO row position fidelity** — rows + tick exist and the Q12 scalars are
   verbatim; the per-site emitter positions (D_800Dxxxx tables) were not
   exhaustively compared this session.
3. **Runtime timing re-measurement** — w188's w156-harness runtime proofs
   (step-entry ticks) were not re-run; the row wiring is verified
   statically end-to-end instead.
4. **w181_cadence_walk_test harness link** (w188 §6's red gate) — not
   re-verified this session.
5. **BUG-1's wrapper-side modeling** — the ending-dispatch/master-chain row
   family exists (per CUTSCENE_LOADER_DESIGN.md §6 item 5, "LANDED W134/
   W135"), but I did not locate the exact rows modeling `func_800E3B6C`/
   `func_800E3D18` case 0 to name the precise insertion point for the fix.

------------------------------------------------------------------------------------------

Working notes (decomp quotes collected en route, pre-report):
`download/w220_vfx/state.md`.
