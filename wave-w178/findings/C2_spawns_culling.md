# W178 / C2 — CUTSCENE ENTITY/ENEMY SPAWNS + MODEL CULLING DURING CUTSCENES

Section C2 of the W178 zero-trust audit wave. Scope: the cutscene spawn census (chara/enemy/model loads+spawns across the 52 driver fns + the master chain), the culling law during cutscene playback, and the END/despawn law. Ground truth = `/home/z/my-project/repos/silent-hill-decomp` (cites `src/...:line`). Port = `/home/z/my-project/repos/PoC` (`src/sh1_dms.c`, `tools/driver_semantics.json`, `src/sh1_dms_dr_tab.h`). A1-A6 docs used as LOCATORS only; every cite below re-verified in the decomp. Open PR #802 (Npc_SfxPlay law) skipped per instructions.

Status: COMPLETE (all sections verified).

---

## 1. GROUND TRUTH

### 1.1 The spawn primitives (verbatim)

**Chara_Load** (src/bodyprog/chara/spawn.c:13-20) — registers a model, never writes an NPC slot:
```c
bool Chara_Load(s32 modelIdx, s8 charaId, GsCOORDINATE2* boneCoords, s8 forceFree,
                s_LmHeader* lmHdr, s_FsImageDesc* tex)
{
    Fs_CharaAnimDataAlloc(modelIdx + 1, charaId, NULL, boneCoords);
    WorldGfx_CharaLmBufferAssign(forceFree);
    WorldGfx_CharaLoad(charaId, modelIdx, lmHdr, tex);
    return true;
}
```
`WorldGfx_CharaLmBufferAssign(forceFree)` (world/draw.c:1081-1113) FREES the model slots whose bit is set in `forceFree` (`CHARA_FORCE_FREE_ALL` frees every chara model), then recomputes the LM buffer top. `WorldGfx_CharaLoad` → `WorldGfx_CharaModelLoad` (draw.c:1157-1204) registers `g_WorldGfxWork.registeredCharaModels[charaId] = model` and queues the model+texture files.

**Chara_Spawn** (spawn.c:35-126) — the first-free-slot law:
- enemy ids (`charaId <= CHARA_LAST_ENEMY_ID` = `Chara_MonsterCybil` = 24, chara.h:19) with `spawnFlags < (1<<6)`: `activeSpawnFlags = spawnFlags & 0x1F`; if that charaSpawnInfos slot is already live, RETURN the existing slot index (no new spawn).
- else walk slots 0..NPC_COUNT-1 for `model.charaId == Chara_None`; `bzero` the slot; `model.charaId = charaId`; `attackingNpcIdx = activeSpawnFlags`; `stateStep = stateStep` (the last arg); position vx/vz + `Collision_SurfaceGet` floor vy; rotY; **`model.anim.flags |= AnimFlag_Visible`** (spawn.c:117-121).

**Chara_ModelCharaIdClear** (spawn.c:128-142) — the despawn: enemy-id slots also `CLEAR_FLAG(g_SysWork.field_228C, attackingNpcIdx)`; then `chara->model.charaId = Chara_None` — the ONLY write; `Chara_None` is what removes the chara from the game (Game_NpcUpdate skips the slot: npc_main.c:256-260 — no charaUpdateFunc, no WorldGfx_CharaDraw).

**The ending factory** (src/maps/map7_s03/map7_s03_3.c):
- `func_800E9260(charaId, animDataIdx)` (:8033-8070) = `WorldGfx_CharaLmBufferAssign(1 << (animDataIdx-1))` (frees ONLY that model slot's previous occupant) + `Fs_CharaAnimDataAlloc(animDataIdx|animDataIdx-3, ...)` + `WorldGfx_CharaLoad(charaId, 0|1|2|1|1, FS_BUFFER_31/LM_BUFFER_2/FS_BUFFER_32/31/34, ...)`; cases 4/5 first run `func_800E94C0()` (the CHARA_FILE_INFOS animFileIdx rewrite to the 4 `*_LAST` ANMs, :8102-8120) and re-`func_800E94F4()` (restore, :8122-8140) after.
- `func_800E9444(charaId, chara*)` (:8078-8085) = bzero + `model.charaId` + `model.controlState = 0` + `anim.flags |= AnimFlag_Visible` — the ending-family slot spawn (Chara_Spawn minus position/floor).
- `func_800E9490(chara*)` (:8087-8090) = `model.charaId = Chara_None` only.
- `func_800E941C()` (:8072-8076) = `Fs_QueueWaitForEmpty` + `WorldGfx_CharaModelProcessAllLoads`.
- `func_800E9498/func_800E94AC` (:8092-8100) = swap `charaUpdateFuncs[Chara_Incubator]` between `MonsterIncubator_Update`/`Incubator_Update` (the final-boss controller handoff).

### 1.2 Map_CutsceneObjectsUpdate + CutsceneObjects_Add (the per-tick samplers)

**Map_CutsceneObjectsUpdate** (map7_s03_3.c:5187-5254) — the ending family's shared per-tick body, gated `g_Cutscene_Timer >= 0`, sampling `D_800ED230[D_800F4806]` (live-DMS index: 0→FS_BUFFER_20, 1→FS_BUFFER_18):
- per-actor DMS TRS sampling GATED by per-actor flags: `g_Cutscene_UpdateHero/Sibyl/Daria/Arsia/Kau/Mar/Bar/Litl/Bos/Bin/Baby` → "HERO"/"SIBYL"→NPC0, "DARIA"→NPC1, "ARSIA"→NPC2, "KAU"→NPC3, "MAR"→NPC4, "BAR"→NPC5, "LITL"→NPC0, "BOS"→NPC2, **"BIN"→g_WorldObject_Bin (:5227-5230), "BABY"→g_WorldObject_Baby (:5231-5234)** (world objects, not charas);
- camera via `Dms_CameraTargetsGet` + `vcUserCamTarget/vcUserWatchTarget`;
- "LIGHT"/"L_INT" pair → the cutscene light position + look-at (`g_SysWork.lightRotation`, :5241-5252).

**Map_WorldObjectsUpdate (map7_s03)** (map7_s03_3.c:8196-8231) — the per-tick world-object adds: `g_WorldObject_Bin` (spinning, `D_800F482C -= Q12_DIV(dt, Q12(3.6))`, 100°/s) while `g_Cutscene_UpdateBin`; `g_WorldObject_Nu` while `UpdateNu`; `g_WorldObject_Baby` while `UpdateBaby` — each a `WorldObjects_Add(...)` per tick (the submission-list law). Models: "BIN_HIDE"/"NU_HIDE"/"BABY_HID" at (140,0,-100)/(139.7,0,-99.1)/(140,0,-100) (Map_WorldObjectsInit :8147-8154).

**CutsceneObjects_Add (map0_s01)** (map0_s01_events.c:1126-1165) — called from `Map_WorldObjectsUpdate` (:1025-1036) EVERY tick while the intro/cafe cutscenes' flags say so; arg0 = 0: adds `D_800E23D0` (IN1_HIDE) + `D_800E23B0` (IN_BLD1_); arg0 = 1: adds `D_800E2450` (OUT1_HID, OUT_BLD_); arg0 = 2: adds `D_800E23D0` + `D_800E23F0` (BRK_BLD1, BRK_GLS1, BRK_GLS2) — all at `g_CutscenePosition` (0, 0, 280) (init :944). The broken-glass/facade set for the cafe-crash/CAFE2 scenes. Branching by flags: flag 47 → 2; intro-started && !flag 46 → 1; else 0 (:1025-1036).

**WorldObjects_Add** (world/draw.c:463-537): resolves the model by name (`WorldMap_ObjectModelLocationGet`, chunk-local or global), then submits to the per-frame object list. **WorldObjects_DrawStep** (draw.c:597-603): if the model's home chunk is not loaded → `modelLocation = None` → NOT DRAWN (the world-object chunk cull). WorldObjects are submitted EVERY tick (object list cleared each frame, WorldObjects_Clear/draw :539-555).

### 1.3 THE CULLING LAW during cutscenes

Cutscenes run in `SysState_EventCallback` (game_sys_states.c:805-814: `g_DeltaTime = g_DeltaTimeCpy` — live dt — then the map event fn). But `GameState_InGame_Update` (:71-189) still runs the WHOLE world loop every tick, cutscene included:

```
:135-140  updateWorldObjects()  (Map_WorldObjectsUpdate — the per-tick CutsceneObjects/world objects)
:142      Screen_CutsceneCameraStateUpdate()
:150-156  collision + vcMoveAndSetCamera + overlay func_44
:160-161  Player_Update
:164      WorldEnv_Update
:173-179  Harry drawn  iff  player->model.anim.flags & AnimFlag_Visible  (WorldGfx_CharaDraw)
:182-183  Game_NpcRoomInitSpawn(true) + Game_NpcUpdate()
:185-186  WorldGfx_CloseRangeChunksInit + WorldGfx_Draw(1)  (world objects + chunks + 2D fx)
```

**Game_NpcUpdate** (npc_main.c:163-366) — the NPC walk. For ENEMY ids only (`curNpc->model.charaId <= CHARA_LAST_ENEMY_ID` = ≤ 24):
1. **Distance UNLOAD** (npc_main.c:323-332): squared Q6 player-to-NPC distance; `> SQUARE(40)` (or `> SQUARE(24)` when exterior && dead) → `model.charaId = Chara_None` + npcFlag clear — the slot is DESTROYED, mid-cutscene included.
2. **Visibility cull** (npc_main.c:334-344): `(WorldEnv_IsFlashlightAllowed() && distToPlayer > SQUARE(15)) || (!allowed && Camera_Distance2dGet(&npc->position) > SQUARE(15))` → `anim.flags &= ~AnimFlag_Visible` (NOT drawn); else set. 15 m from PLAYER (flashlight maps) or from the CAMERA (all other maps).
3. Draw gate (npc_main.c:362-365): `if (anim.flags & AnimFlag_Visible) WorldGfx_CharaDraw(...)`.

**Cutscene characters (ids 25-43: LockerDeadBody..Parasite) NEVER hit this branch** — no distance cull of any kind; they draw whenever AnimFlag_Visible is set (set at spawn, toggled by the drivers). The ONE ending exception: **Chara_Incubus = 22 is an ENEMY id** (chara.h:97) — the Good+ god spawn (`func_800E9444(Chara_Incubus, &NPC_CHARA(2))`, map7_s03_3.c:5415) IS subject to the 15 m/40 m cull every tick.

**Model-level**: WorldGfx_CharaDraw (draw.c:1250-1292) draws through `registeredCharaModels[charaId]->skeleton`; a freed model (WorldGfx_CharaLmBufferAssign force-free) removes the registration (draw.c:1115-1122) — combined with the slot clears, a freed+despawned chara draws nothing. `SysFlag_CutsceneActive` gates only the letterbox/projection restore (cutscene_border.c:167/:179-182) — no cull effect.

**Per-tick driver visibility toggles** (the "shot cull"): `Model_AnimFlagsSet/Clear(&X.model, AnimFlag_Visible)` — the census: 27 sites in map7_s03_3.c (the ending family — see the table), HALLWAY 3 (map7_s02_2.c:2145/:2163/:2233), SIP 5 (map6_s01_2.c:405/:426/:490/:525/:575), POOL1 3 (map5_s02_2.c:681/:704/:809), and the CAFE per-tick tail (map0_s01_events.c:473-483): `if (D_800DE250 != 0) { cybil->flags |= Visible; sample "SIBYL"; return; } cybil->flags &= ~Visible;` — **Cybil is INVISIBLE from her case-0 spawn until case 9 sets D_800DE250=1** (:222).

### 1.4 THE END/despawn law (the restore stack)

Per-driver default clauses: `g_Cutscene_Timer = NO_VALUE` → unfreeze → `SysWork_StateSetNext(Gameplay)` → border retract → `vcReturnPreAutoCamWork(true)` → flag sets → chara clears (`Chara_ModelCharaIdClear`) → light/flash restore. The ending master's own default (map7_s03_3.c:5493-5522): unfreeze + Gameplay + `vcReturnPreAutoCamWork(true)` + **vial ? `func_800DD9D4(&NPC_CHARA(2))` : (`func_800E9498()` + `func_800DFB74(&NPC_CHARA(4))`)** — the incubus/monster-incubator BOSS HANDOFF (the god's controller state, NOT a despawn) — flag 577, two fade-ins, `timer = NO_VALUE`, `func_8003D01C` + `Player_WeaponAttackRestore` + `SD_Call(19)` + `func_800E14DC` (the player+chara warp pair), `lightIntensity = 1.0`.

### 1.5 THE SPAWN TABLE (decomp ground truth, all 44 DMS / 52 fns + the master chain)

Legend: L=Chara_Load (model register), S=Chara_Spawn (slot), s2=func_800E9260 modelLoad / 9444 slotSpawn / 9490 slotDespawn (ending family), W=WorldObjects_Add per-tick class. "ss" = Chara_Spawn's last arg (stateStep).

| # | Driver (DMS) | fn @ cite | step | what | pos/rot | despawn |
|---|---|---|---|---|---|---|
| 1 | OPEN | MapEvent_CutsceneOpening map0_s00_2.c:72 | 2 | L Cheryl (:129) | — | none (stays) |
| | | | default | S Cheryl (:222) | (-29.5, 128.7) rot Q12(-0.3125) ss1 | |
| 2 | CAFE | MapEvent_CafeCutscene map0_s01_events.c:140 | 0 | L+S Cybil (:177-179) | (4.4, 269.9) rot 0 ss2 | NPC0 clear @48 (:425) |
| | | | 48 | L AirScreamer (:427) | — | (feeds next cutscene/gameplay) |
| | | | per-tick | Cybil INVISIBLE until case 9 (D_800DE250, :473-483) | | |
| 3 | CAFE2 intro | MapEvent_AirScreamerIntroCutscene :577 | — | (no driver-side spawn; the bird was S'd by MapEvent_MapItemTake case 10 :849 ss12 + "BIRD" DMS placement :851; per-tick BIRD sampling step≥20 :749-753; case 19 stateStep++ :715; case 21 fly-away re-pose :1065-1066) | | |
| 3b | CAFE2 death | MapEvent_AirScreamerDeath :915 | — | none | | |
| 4 | LOCKER | func_800D87C0 map1_s01.c:813 | 2 / 6 | L Cat (:858) / S Cat (:882) | (-60, 18) rot 0 ss3 | — |
| 5 | CHRC | func_800CED88 map2_s01_2.c:197 | 0 | L+S Dahlia (:223-225) | (20, 23.5) rot 0 ss3 | clear @29+default |
| 6 | HP1F03 | func_800D0CF8 map3_s00_2.c:124 | 0 | S Kaufmann (:155) — no L (pre-registered) | (100, 100) rot 0 ss3 | clears @30/:37 |
| 7 | DWSTWY | func_800D0608 map3_s02_2.c:181 | 0 | S Alessa (:321) — no L | (80, 100) rot 0 ss3 | — |
| 8 | HSPTL3 | func_800D2668 map3_s04_2.c:251 | 0 | L+S Lisa (:278-280) | (4.4, 269.9) ss2 | clear default |
| 9 | HSPTL2 | func_800D0C14 map3_s06_2.c:125 | 1 / 3 | L Dahlia (:165) / S Dahlia (:177) | (98, 100) ss3 | clear @27+default |
| 10 | AQSH1 | func_800D2408 map4_s01_2.c:349 | 8 | S Cybil (:425) — L in the PRIOR event func_800D1FF0 :293 | (183, 61) rot 0 ss3 | clear default |
| 11 | AQRM | func_800D2F74 :673 + func_800D3420 :787 | 10 (fn2) | S Cybil (:956) | (183, 61) ss3 | — |
| 12 | HSPTL4 | func_800D1910 map4_s04_2.c:179 | 0 | L+S Lisa (:310-312) | (70, 150) ss3 | clear default |
| 13 | HSPTL5 | func_800D23E4 map4_s04_2.c:442 | 0 | L+S Lisa (:467-469) | (60, 140) ss3 | clear default |
| 14 | HSPTL6 | func_800D0B64 map7_s00_2.c:113 | 0 | S Lisa (:159) — no L | (17.4, 139.1) ss3 | clears @18+default |
| 15 | NURSE1 | func_800D725C map7_s01_2.c:219 | 0/3 | L Lisa (:243) / S Lisa (:270) | (130, -70) ss3 | reset default |
| | | | 19, 21 | fsimage+L BloodyLisa (:343-344, :373-374) — feeds NURSE2's spawn | | |
| 16 | NURSE2 | func_800D7A60 :397 | 0 | S BloodyLisa (:415) | player pos +1m ss3 | clear @8 + END restore stack :530-548 |
| 17 | NURSE1 twin | func_800DA248 map7_s02_2.c:356 | 0/3 | L/S Lisa (:380/:406) | same values | |
| 18 | NURSE2 twin | func_800DAA4C map7_s02_2.c:531 | 0 | S BloodyLisa (:549) | player+1m | clear @8 |
| 19 | DRIVR ×2 | func_800DAE00 :1661 / func_800E0CB4 :2747 | — | none | | |
| 20 | KITCHEN1 | func_800DD2D4 map7_s02_2.c:1433 | 3 / 5 | L Bloodsucker (:1479) / S (:1500) | (21.5, -60.8) rot -90° flags64 ss17 | — |
| 21 | HIDDEN1 | func_800DDEC8 :1699 (rows at :1824-1833) | 0 | L GhostDoctor+Dahlia, fsimage+L Kaufmann; S Kaufmann+Dahlia+GhostDoctor×2 | (140, -60) ss3 | clears @5/@10 (all 4) |
| 22 | HALLWAY | func_800DF21C :2093 | 0 | L GhostChildAlessa + fsimage+L Dahlia (:2124-2126); S both (:2128-2129) | (100, -100) ss3 | PLAYER hide :2145, show :2163/:2233 |
| 23 | POOL1 | MapEvent_KaufmannBarFightCutscene map5_s02_2.c:497 | 0 | L Kaufmann + L Mumbler (:535-536) | | |
| | | | 6 / 7 | S Kaufmann (:575) / S Mumbler (:580) | (140.5, 23) ss3 / ss17 | |
| | | | 44 | **conditional** (if !D_800D94F4 — the skip path): NPC0.charaId=Kaufmann + S Mumbler (:764-765); then clear NPC0 (:769) — **the Mumbler REMAINS as a live enemy** | | |
| 24 | GARAGE1 | func_800D1AF8 map5_s03_2.c:315 | 0 / 13 | L Kaufmann (:342) / S (:425) | (140.5, 23) ss3 | clears @27/:33 |
| 25 | SIP | func_800D13D8 map6_s01_2.c:228 | 0 | L+S Cybil (:249-252) | (-19, 58) ss3 | |
| | | | 11 / 19 | fsimage+L Dahlia (:320-321) / S Dahlia (:358) | (-19, 58) ss3 (same spot — the swap) | clears @35/:46/:54 |
| 26 | PARK intro | func_800E1D50 map6_s04_2.c:1924 | 0 / default | L MonsterCybil (:1966) / S (:1995) + UNFREEZE (the boss fight) | (26.5, 108.5) rot Q12(1/32) ss3 | clear @ CybilDeath default :2398 |
| 27 | PARK confront | func_800E219C :2016 | — | none | | |
| 28 | PARK death | MapEvent_CutsceneCybilDeath :2293 | default | NPC0 clear (:2398) | | |
| 29 | PARK after | func_800E2724 :2144 | 0 | L+S MonsterCybil (:2170-2172) | (26.5, 108.5) rot Q12_ANGLE(11.3) ss3 | |
| 30 | AMUSE1 | func_800E3244 :2427 | 0 / 8 | L Parasite (:2475) / S (:2525) | (20, 100) ss3 | clears @12/:14/:21/default |
| 31 | AMUSE2 | func_800E3EF4 :2719 | 0 | W registration "SFLAU_HI" (:2757) | | |
| | | | 10 / 25 | L Flauros (:2825) / S Flauros (:2914) | player+1m rot Q8(0.5) ss3 | clear NPC1 @29 |
| | | | 43 | fsimage+L Dahlia (:3016-3017 — the AMUSE2B swap) | | |
| | | | 45 | S Dahlia (:3036) | (-40, -40) ss3 | clears default NPC0+NPC1 (:3152-3153) |
| | | | per-tick | ARSIA→NPC0; DARIA→NPC1 (if D_800EBB60); **SFLAU→g_WorldObject_SFlauros** (D_800EBB61 1/3); BFLAU→NPC1 (D_800EBB61==2) (:3221-3245); WorldObjects_Add(SFlauros) @ :3512 | | |
| 32 | LOOKAR | func_800E558C :3254 | 0 / 3 / 7 | L Alessa (:3304) / S (:3323) / S again if NPC0≠Alessa (:3346) | player+1m rot 11.3° ss3 | |
| 33 | RSU | func_800EB11C map6_s00.c:101 | — | none | | |
| 34 | SQSU | func_800D4410 map4_s01_2.c:1140 | — | none | | |
| 35-39 | UFO1/2/3/4/5 | func_800DCDDC/800D6BC0/800EC42C/800D2658/800CFC34 | — | no chara spawns — `Particle_UfoSpawn` sprite FX (map4_s05.c:411-426, map5_s01.c:880-890/:1015) + ENBAN.TIM | | |

**The ending family (map7_s03, the master `func_800E3390` chain, D_800F4805 machine)** — the engine's own two-level dispatch (master states → sub-drivers by savegame flag: case 1 `EventFlag_449 ? func_800E3F30 : func_800E4714`; case 3 vial ? func_800E514C : func_800E70F0; then the SEPARATE machines func_800E3B6C→func_800E62CC (ENDAA/ENDBA by flag 449 at :6899/:6903), func_800E3C48→func_800E787C(ENDAB)/func_800E86BC(ENDBB) (:5569-5580), func_800E3D18→func_800E7380(ENDC), func_800E3E84→func_800E8D20(ENDC-part2)):

| driver fn | step | action (cite map7_s03_3.c) |
|---|---|---|
| master func_800E3390 | 0 | CHARA_FORCE_FREE_ALL (`WorldGfx_CharaLmBufferAssign`, :5299) + `func_800E94F4` anmRestore + `func_800E94AC` (Incubator_Update as the incubator controller) + UpdateNu=true, all other Update flags false (:5277-5287) |
| master | 8 entry | `func_800E9490(&NPC_CHARA(i))` for ALL slots (:5381-5384) |
| master | 8 vial branch | **L+spawn the god: func_800E9260(Chara_Incubus,1) (:5409) + func_800E9444(Chara_Incubus, &NPC2) (:5415) + func_800DD9B0(NPC2)**; UpdateBos=true; timer=670 (:5429); LAST3→BUF18 + LAST4→BUF20 (:5390-5399) |
| master | 8 no-vial branch | **func_800E9260(Chara_Incubator,1) (:5447) + func_800E9444(Chara_Incubator, &NPC4) (:5453) + func_800E9498()**; UpdateMar=true; timer=68 (:5467); LAST5→BUF18 (:5435) |
| master | default | the restore stack §1.4 — the boss handoff (func_800DD9D4 / func_800E9498+func_800DFB74), NOT a despawn |
| LAST12 sub-A func_800E3F30 | 0 | s2 L EndingCybil/Alessa/EndingDahlia (1/2/3) + 9444 NPC0/NPC1/NPC2 (:5725-5731); UpdateSibyl/Daria/Arsia=true (:5733-5735); PLAYER hide (:5739) |
| | default | PLAYER show + 9490 NPC0 (:5831-5832) |
| LAST12 sub-B func_800E4714 | 0 (guard !flag449) | s2 L Alessa(2)/EndingDahlia(3) (:5851-5852) + 9444 NPC1/NPC2 (:5854-5855) |
| | 7 / 21 | L Incubator(1) (:5913) / 9444 NPC4 (:6007) — **the god-birth spawn** + NPC1/NPC4 hidden (:6005/:6011) |
| | 22 | timer>230: NPC2 hide + func_800E1788(2) (lightning state) (:6017-6039) |
| | 23 | 9490 NPC2 (:6043) |
| | 25 | NPC4 SetState 1 + UpdateMar=true + show (:6055-6059) |
| LAST3 func_800E514C | 0/4 | L EndingKaufmann(2) (:6128) / 9444 NPC3 (:6161); NPC1 show (:6136) |
| | 19 | 9490 NPC1+NPC4 (:6235-6236) |
| | 19/23/26 | L Incubator(3) (:6242) / 9444 NPC4 (:6271); L BloodyIncubator(1) (:6272) / 9444 NPC5 (:6293) |
| | 35 / 36 / 40 / 43 | 9490 NPC4 (:6350); L EndingDahlia(3) (:6361) / 9444 NPC1 (:6395); 9490 NPC1 (:6418) |
| | 45 / 48 / 50 | L LittleIncubus(3) (:6427) / 9444 NPC0 (:6443); 9490 NPC5+NPC0 (:6475-6476); L Incubus(1) (:6481) |
| | 52 / 53 / 55 | 9444 NPC2 Incubus (:6498); L EndingDahlia(3) (:6508) / 9444 NPC1 (:6520) |
| | default | 9490 NPC3+NPC1 (:6574-6575) |
| ENDAA/ENDBA fn func_800E62CC | 0/7/9 | L BloodyIncubator(5) (:6622) / 9444 NPC5 (:6666); NPC5 hide (:6667)/show (:6683); 9490 NPC2 @9 (:6690) |
| | 27/33/34/38 | L EndingCybil(4)+EndingKaufmann(4) (:6803/:6807 — with the *_LAST anm swap) / 9444 NPC0 (:6842) / 9490 NPC5 + L EndingKaufmann(5) (:6861-6862) / 9444 NPC3 (:6895) |
| | 38 | ENDAA.DMS vs ENDBA.DMS by flag 449 (:6899/:6903) |
| ENDAB fn func_800E787C | 1 | D_800F4806=1 + ENDAB.DMS→BUF20 + L BloodyIncubator(5) (:7290); NPC5 hide (:7295) |
| | 13 | 9444 NPC5 + hide + credits (:7369-7371) |
| | 17/20/23/31 | D_800F4806 flips 0/1 (:7396/:7438/:7483/:7538 — the interleaved two-DMS walk); PLAYER hide/show :7423/:7449/:7494/:7555 |
| ENDBB fn func_800E86BC | 1/4/8 | ENDBB.DMS→BUF20 (:7690) + D_800F4806=1; PLAYER hide (:7736); 9490 NPC5 (:7761); PLAYER show (:7773/:7778) |
| ENDC fn func_800E7380 | 5/7/11 | L EndingCybil(5) (:7134); 9490 NPC4 (:7157); ENDC.DMS only if flag 449 (:7179) |
| ENDC-2 fn func_800E8D20 | 0/7/default | 9444 EndingCybil NPC0 (:7896); PLAYER hide (:7901)/show (:7942); 9490 NPC0 (:7985) |

Non-driver cutscene-adjacent spawns (context; OUTSIDE the 52): the alley GreyChildren ×3 (MapEven_CutsceneAlleyGetsDarker default map0_s00_2.c:957-959 and MapEvent_GreyChildrenSpawn :1268-1270 — (−252,223) rot180/(−254,221) rot135/(−259,232) rot0, ss5); the UFO-pre Alessa (map6_s02 func_800CF0B8 :231, (60,−23)); map7_s01 ambient Alessa twins (:1799/:2236); map7_s02's ghost Alessa (func_800DBB34 :951).

---

## 2. FINDINGS (port vs engine)

### F1 — MAJOR: the ending master's case-8 spawn family is dead code — the walk never dispatches mid-state chain rows
**Port**: chain rows fire at exactly two places: boot `if (r->step == 0 && r->guard == 0)` (sh1_dms.c:4169-4173) and the final default `if (r->step == -1 && r->guard == 0)` (sh1_dms.c:6471-6475). No code path fires `step == 8` (or any other mid-state master row). The compiled chain carries the case-8 rows: `{6,8,-1,"Chara_Incubus"/ALL …}`, `{4,8,-2,"Chara_Incubus"}`, `{5,8,2,"Chara_Incubus"}`, `{4,8,-2,"Chara_Incubator"}`, `{5,8,4,"Chara_Incubator"}` (sh1_dms_dr_tab.h:6106-6110; JSON `LAST12.chain.spawns2`) plus step-8 timerSets (670/68), dmsLoads (LAST3/4/5), dmsIndexWrites (D_800F4806=1), the case-8 fade.
**Engine**: master case 8 (map7_s03_3.c:5380-5489): despawn ALL NPC slots (:5381-5384), then vial → func_800E9260(Chara_Incubus,1)+func_800E9444(Chara_Incubus,&NPC_CHARA(2))+func_800DD9B0+UpdateBos+timer=670+LAST3/LAST4 loads; else → func_800E9260(Chara_Incubator,1)+func_800E9444(Chara_Incubator,&NPC_CHARA(4))+func_800E9498+UpdateMar+timer=68+LAST5 load.
**Divergence**: on every ending path, the engine's master state 8 re-seeds the whole NPC table and hands the god to the enemy controller (the final-boss handoff, default :5493-5522 func_800E9498+func_800DFB74). The port's chain walk (segments LAST12-fg1→LAST5-fg0→LAST5-fg1, dr_tab.h:6040-6044) jumps straight from the last sub-driver's END to the master's default rows; the case-8 despawn-ALL, the god re-spawn, the timer=670/68 and the LAST3/4/5 case-8 loads never execute. **Correct behavior**: the walk must model the master's own states 5→8 between the LAST12/LAST5 segment END and the master default (or fire the step-8 chain rows at the master's state transition). Confidence HIGH (both cites read in full; `semChain->rows` grep exhausts at the two sites).

### F2 — MAJOR (latent): the case-8 god spawn chain rows lack the vial-branch guard
**Port**: all four god rows carry `guard = 0` (sh1_dms_dr_tab.h:6107-6110; JSON chain.spawns2 rows `guard: None`), while the sibling case-8 timerSet/dmsLoad rows DO carry the vial guards (`{1,8,2744320,…,1}`, `{0,8,18,"LAST3",…,1}`, `{0,8,18,"LAST5",…,2}` — dr_tab.h:6078-6083).
**Engine**: the Incubus pair (:5409/:5415) sits inside `if (Savegame_EventFlagGet(EventFlag_M5S03_KaufmannHasMotorcycleVial)) {` and the Incubator pair (:5447/:5453) inside the `else` (map7_s03_3.c:5386-5470).
**Divergence**: if F1 is fixed without this, the port would load+spawn BOTH gods (Incubus into NPC2 AND Incubator into NPC4) on every ending — two gods rendering (a "wrong models in the LAST cutscenes" symptom). Latent today only because the rows are dead (F1). Confidence HIGH.

### F3 — MAJOR: POOL1's case-44 Mumbler re-spawn is unguarded — a second Mumbler spawns on the normal path
**Port**: `POOL1.spawns` row `{"step": 44, "kind": "spawn", "chara": "Chara_Mumbler", …}` with NO guard field (tools/driver_semantics.json; the walk fires every kind-0 row at its step, sh1_dms.c:5510-5548).
**Engine**: case 44 (map5_s02_2.c:760-769): `if (!D_800D94F4) { Chara_ProcessLoads(); NPC_CHARA(0).model.charaId = Chara_Kaufmann; Chara_Spawn(Chara_Mumbler, 0, 140.5, 23, 0, 17); D_800D94F4 = 1; } Chara_ModelCharaIdClear(&NPC_CHARA(0), 0, 0);` — the spawn fires ONLY on the skip path (case 7 sets D_800D94F4=1 at :581); the body ALSO re-writes NPC0's charaId to Kaufmann before spawning (so the skip path, where case 6/7 never ran, still shows Kaufmann until the clear at :769).
**Divergence**: the port fires BOTH case-7 and case-44 spawns → TWO Mumbler instances (the engine's first-free-slot walk would too, if run twice — the engine guards it). Also the `NPC_CHARA(0).model.charaId = Chara_Kaufmann` write is unmodeled. **Correct behavior**: guard the case-44 row on the !D_800D94F4 latch (the skip-path class) + model the NPC0 charaId write. Confidence HIGH.

### F4 — MAJOR: CAFE's per-tick Cybil visibility toggle is unextracted — Cybil renders for the first 8 cases where the engine hides her
**Port**: `CAFE.animFlags = []` (tools/driver_semantics.json) — no visibility row at all; the walk's spawn at case 0 sets AnimFlag_Visible (sh1_dms.c:5547 via sh1_anm_chara_slot_spawn).
**Engine**: the driver's per-tick tail (map0_s01_events.c:466-483): while the timer is live, `if (D_800DE250 != 0) { cybil0->model.anim.flags |= AnimFlag_Visible; Dms_CharacterTransformGet(&cybil0->position, …, "SIBYL", …); return; } cybil1->model.anim.flags &= ~AnimFlag_Visible;` — D_800DE250 is set to 1 at case 9 (:222). So from the case-0 spawn until case 9, **Cybil is spawned but INVISIBLE and NOT DMS-sampled**.
**Divergence**: the port renders Cybil (and DMS-drives her) through the dream-sequence half of CAFE where the engine shows an empty bench — an exact "model that should NOT render still rendering" instance. **Correct behavior**: CAFE needs a per-tick visibility/SIBYL-sample gate row class keyed to D_800DE250 (hide NPC0 at case 0, show at case 9). Confidence HIGH.

### F5 — MAJOR: the cutscene world-object spawn class is almost unported (BIN/BABY/NU/SFLAU/CutsceneObjects)
**Port**: `k_dmsWorldObj` has exactly ONE row — NURSE2's ADOOR (sh1_dms.c:8305-8310, consumed only in sh1_render.c:2954-2956). The port's own DMS-name table comment admits the gap: "the rest are the LIGH/L_IN light pair, the world-object tracks ADOO/SFLA/BIN/BABY and KITCHEN1's never-queried ENEM" (sh1_anm.c:1734-1737 — SFLAU/BIN/BABY have NO pairing rows). The map7_s03 binSpin/scrollBelt prop ticks run ONLY under `--anims-demo` (`if (!g_animsDemo) break;` sh1_tvnoise.c:1182/:1205). No CutsceneObjects_Add port exists (grep: zero hits for IN_BLD1_/BRK_BLD1/OUT1_HID/g_CutscenePosition in src/).
**Engine**: (a) the ending's "BIN"/"BABY" DMS tracks drive g_WorldObject_Bin/g_WorldObject_Baby (map7_s03_3.c:5227-5234) and Map_WorldObjectsUpdate adds BIN (spinning)/NU/BABY per tick under their Update flags (:8196-8213); (b) AMUSE2 registers + samples "SFLAU_HI" (map6_s04_2.c:2757/:3230/:3234) and WorldObjects_Add's it (:3512) — the giant Flauros model; (c) map0_s01's CutsceneObjects_Add adds the 7 crash-site building models (IN_BLD1_, IN1_HIDE, OUT1_HID, OUT_BLD_, BRK_BLD1, BRK_GLS1, BRK_GLS2) per tick at g_CutscenePosition (map0_s01_events.c:1126-1165, branched by flags 46/47 at :1025-1036).
**Divergence**: during the LAST cutscenes the bin (the spinning container the god emerges from) and the baby are never DMS-driven/rendered as world objects; during AMUSE2/2B the big Flauros statue never appears; during CAFE/CAFE2 the crash facades/glass never appear. This is the bulk of the "missing models" class that is NOT chara-GLB-based. **Correct behavior**: extend k_dmsWorldObj/sh1_dms_worldobj_sample (or a WorldObjects_Add row class) with the map7_s03 BIN/BABY rows (live under g_Cutscene_UpdateBin/Baby — ported as step-gates), the map6_s04 SFLAU rows (D_800EBB61 1/3), and a CutsceneObjects class for map0_s01. Confidence HIGH.

### F6 — SIGNIFICANT: the enemy distance-cull law (40 m unload / 15 m invisible) is not implemented at all
**Port**: no equivalent of npc_main.c:323-344 exists — grep for SQUARE(15)/SQUARE(40)/SQUARE(24)/Camera_Distance2dGet over PoC src returns nothing (only sh1_water/sh1_drool sprite culls). All staged chara instances render whenever their AnimFlag_Visible is set, for the whole cutscene, regardless of player/camera distance.
**Engine**: during EVERY cutscene (EventCallback keeps the world loop alive, game_sys_states.c:135-188), enemy-class charas (ids ≤ 24) are invisible past 15 m from the player (flashlight maps) or the camera (others), and their SLOTS DESTROYED past 40 m (24 m exterior+dead). Affected cutscene actors: the AirScreamer in CAFE2's flyby (id 2 — the fly-away tail would hide it), POOL1's Mumbler (id 9), KITCHEN1's Bloodsucker (id 21), the alley GreyChildren (id 8), and — for the LAST cutscenes — **the Incubus (id 22) is the only enemy-id ending actor** (all other ending gods/actors are ids ≥ 25 and are correctly never culled). Also the ambient Game_NpcRoomInitSpawn(true) keeps spawning map enemies within 20 m of the player DURING cutscenes (npc_main.c:113-120).
**Divergence**: the port never hides/unloads enemy-class models mid-cutscene. Practical severity: low for the ending family (the one enemy-id actor stays close), but real for CAFE2/POOL1/KITCHEN1 (models visible in shots where the engine culls them). **Correct behavior**: a per-tick enemy-cull stage in the walk's actor list (15 m visibility by the flashlight-allowed flag; 40 m slot destroy). Confidence HIGH (law read in full; port absence verified by exhaustive constant/identifier grep).

**Not to be confused with the KNOWN remain** (WORKLOG W176 remains list item (e)): the AABB FRUSTUM cull (`Vw_AabbVisibleInFrustumCheck`, vw_calc.c:531-786 vs the port's anySpan heuristic) — that is the CHUNK-level render-layer cull, which the port already implements at sh1_render.c:827/:962-965 (WorldMap_SubchunkVisibleCheck). F6 is the npc_main.c DISTANCE law, a different, un-ported layer.

### F7 — SIGNIFICANT (minor impact): the master's case-8 PLAYER show row is missing from the chain data
**Port**: the chain rows have NO animFlags class at all (LAST12.chain keys: branches/calls/crossfades/dmsIndexWrites/dmsLoads/dmsTable/event/fades/flagWrites/law/lensFlares/lightIntensities/loadBranches/machine/machineSets/machines/master/masterCite/skip/spawns2/stepSets/timerSets). The 26 other ending-family Model_AnimFlags sites ARE covered by driver-level animFlags rows (LAST12 6, LAST3 3, LAST4 4, LAST5 1, ENDAA 4, ENDAB 3, ENDBA 2, ENDBB 1, ENDC 2 — all step/target/set values verified against map7_s03_3.c:5739/:5831/:6005/:6011/:6021/:6059/:6136/:6294/:6354/:6667/:6683/:6845/:6860/:7024/:7295/:7370/:7405/:7423/:7449/:7494/:7555/:7736/:7773/:7778/:7901/:7942).
**Engine**: the missing site is the master's own `Model_AnimFlagsSet(&PLAYER_CHARA().model, 2)` at case 8 (map7_s03_3.c:5477). Impact: idempotent on both flag paths (PLAYER was last set visible at :5831 sub-A default / never cleared on sub-B), so today latent — but the chain class should carry it for completeness. Confidence HIGH (impact LOW).

### F8 — SIGNIFICANT: the ending's per-actor DMS-sample gating (the g_Cutscene_Update* flags) has no port-side visibility law
**Engine**: Map_CutsceneObjectsUpdate samples each actor's DMS track only while its Update flag is set (map7_s03_3.c:5191-5234) — e.g. sub-B sets UpdateArsia/Daria at case 0 and clears Daria at 21/Arsia at 23/25; the master case 8 turns Bos (vial) or Mar (no-vial) on and everything else off. The flags gate TRS sampling, not the draw (an unsampled actor holds its last pose and still renders until its slot despawn/visible-clear).
**Port**: the walk pairs every roster/DMS track unconditionally (sh1_chara_bind_dms binds all; no Update-flag emulation rows in the JSON schema). Effect: actors keep DMS-animating through windows where the engine freezes them (a wrong-motion artifact, not a cull) — and combined with the missing clears the models can drift. Cross-listed for A2/A3 (transform layer); included here because the same flags decide WHEN the god's track starts (UpdateMar at case 25 — the port's W135-A5 comment documents the MAR/NPC4 pairing). Confidence MEDIUM (the flag values themselves aren't in the JSON; the walk fires the SetState rows so the actor animates, but the DMS-track gating is unmodeled).

### F9 — MINOR (latent): LAST12 sub-B's case-0 Alessa/Dahlia loads+spawns lack the engine's !EventFlag_449 guard
**Port**: LAST12 spawns2 fnGroup-1 rows at step 0 (modelLoad Alessa/EndingDahlia + slotSpawn NPC1/NPC2) carry no guard (JSON dump).
**Engine**: `if (!Savegame_EventFlagGet(EventFlag_449)) { func_800E9260(Chara_Alessa,2); … func_800E9444(EndingDahlia,&NPC1); func_800E9444(Alessa,&NPC2); UpdateArsia/Daria=true; }` (map7_s03_3.c:5849-5859).
Latent under the port's headless flags-FALSE default (the guard would pass); becomes wrong the moment savegame-flag emulation exists (the flag-449-true replay would double-spawn over func_800E3F30's identical slots). Confidence HIGH / impact LOW today.

### F10 — INFO (verified clean, documented): ENDAA/ENDAB + ENDBA/ENDBB JSON entries share one fn
The JSON's ENDAA and ENDAB both list `func_800E787C`; ENDBA/ENDBB both `func_800E86BC` (driverFns). Verified this is CORRECT: the engine's ONE fn interleaves TWO DMS files (func_800E787C: ENDAA in BUF18 sampled by D_800F4806=1 at :7283, ENDAB in BUF20 at :7289, flips at :7396/:7438/:7483/:7538; func_800E86BC: ENDBA :7692 + ENDBB :7690, flips :7721/:7760). The extractor files each case's rows under the DMS it samples; the port's interleaved-split follower (`sh1_dms_split_follow`, sh1_dms.c:3307-3334) stitches the halves. NOT a finding — recorded so later waves don't re-flag it.

### Known-remain cross-check (WORKLOG W114-W177)
- F1/F2: the chain's case-8 DATA is documented as EXTRACTED (WORKLOG W134, "the chain's case-8 pair :5447/:5453"; line ~14918) — but no WORKLOG entry claims the walk FIRES mid-state chain rows; the W134/W176 E2Es fired the SUB-DRIVER rows (func_800E4714 case-7/21). F1 is NEW (execution gap, not a data gap).
- F5: the ADOOR worldobj law is W115/W117; the BIN/NU/BABY/SFLAU/CutsceneObjects classes are NOT in any remain list — NEW.
- F4: no WORKLOG entry covers the CAFE per-tick Cybil hide — NEW.
- F6: distinct from the known remain (e) — see the note in F6.
- The A1 §6 D-2b "linear chain replaces flag dispatch" is KNOWN; F1 is its residual spawn-side consequence (the master's own states 5-8).
- PR #802 (Npc_SfxPlay law) — skipped per instructions.

---

## 3. PORT COVERAGE vs THE SPAWN TABLE

Verified value-by-value (positions Q12, rotations, steps, stateSteps, flags) against §1.5 — ALL MATCH unless listed:
- **Covered exactly**: OPEN, CAFE (spawn/load rows), LOCKER, CHRC, HP1F03 (incl. the no-load spawn), DWSTWY, HSPTL2/3/4/5/6, AQSH1, AQRM (fnGroup-1 case-10), NURSE1/2 + the map7_s02 twins (the D-11 double-listing under fnGroup 0 is the known latent), KITCHEN1 (spawnFlags 64 captured), HIDDEN1 (4 loads + 4 spawns + clears), HALLWAY, POOL1 (F3's guard excepted), GARAGE1, SIP (incl. the Cybil→Dahlia same-spot swap), PARK (4 rows: load@0/spawn@default fn0, load@0/spawn@0 fn3 — the func_800E1D50 default spawn uses the engine's END-spawn law, `step -1`), AMUSE1, AMUSE2/2B (incl. the rosterShared W164 union row), LOOKAR (both the step-3 and the conditional step-7 spawn), the ending sub-drivers' full spawns2 sets (LAST12 sub-A/sub-B, LAST3, LAST4=func_800E62CC, LAST5/ENDC, ENDAA/ENDAB, ENDBA/ENDBB, ENDC-2), the UFO family's zero chara spawns (the saucers are ENBAN sprites — ported in sh1_ufo.c), DRIVR/RSU/SQSU zero spawns, CAFE2's zero driver-side spawns (the bird is staged via the roster∪spawns law — BIRD→AirScreamer, sh1_anm.c:1702 — plus CAFE's case-48 load row).
- **Missing from the port** (the "missing enemies/models" list):
  1. the master case-8 god spawns + despawn-ALL (F1/F2 — dead chain rows);
  2. POOL1's case-44 guard + the NPC0=Kaufmann write (F3);
  3. the world-object classes: map0_s01's CutsceneObjects (7 building models), map7_s03's BIN/NU/BABY (DMS tracks + per-tick adds + the bin spin), map6_s04's SFLAU_HI (F5);
  4. the CAFE Cybil hide window (F4);
  5. the enemy 15 m/40 m cull (F6);
  6. ambient in-cutscene enemy spawns (Game_NpcRoomInitSpawn cond=true, the 20 m proximity law) — by design out of the port's model (no live map spawns), noted for completeness.
- **Despawn coverage**: the port's charaClears (52 driver-level rows) + spawns2 slotDespawn rows cover every ending-family func_800E9490 site I checked (:5832, :6043, :6235-6236, :6350, :6418, :6475-6476, :6574-6575, :6690, :6861, :6925, :7066, :7157, :7601, :7761, :7985) and the 57-site Chara_ModelCharaIdClear census is consistent with the 52 driver rows + non-driver sites. The W159 law (Chara_None → skip) is correctly implemented (sh1_dms.c:5600-5634, sh1_anm.c:4446-4471).

---

## 4. VERIFIED-CLEAN

1. The 44-DMS/52-fn corpus counts match (driver_semantics.json `counts: {dms: 44, driverFns: 53}` — 53 vs A1's 52 is the func_800E787C/86BC interleaved-split bookkeeping, consistent with F10).
2. Every driver-level spawn row's constants (x/z Q12, angle, stateStep, spawnFlags, modelIdx/forceFree/tex for loads) match the decomp exactly (spot-verified all 30+ rows listed in §3).
3. The spawn firing law: first-free-slot + the live-instance staging + the spawn-undoes-despawn law (W135-A5/W159/W170) match spawn.c:84-121.
4. The despawn law (charaId=Chara_None only) matches func_800E9490/Chara_ModelCharaIdClear.
5. The ending visibility toggles: 26 of 27 Model_AnimFlags sites in map7_s03_3.c are in animFlags rows with correct step/target/set; the walk fires them at step entry + the -1 restores at sem_end (sh1_dms.c:5038-5084, 5858-5869).
6. The UFO family needs no chara spawns (ENBAN saucer ported, sh1_ufo.c).
7. The A1 D-2b linear-chain divergence (the ending flag-branch dispatch) is now largely superseded by the compiled chain + branches + the interleaved-split follower; the residual is F1 (the master's own states 5-8).

## 5. QUESTIONS

1. **AMUSE2's NPC0 occupant**: the engine's AMUSE2 samples "ARSIA" into NPC0 and SetStates it (map6_s04_2.c:2784/:3221), but NO fn in map6_s04 spawns Alessa before AMUSE2 (the only Alessa spawns are LOOKAR's :3323/:3346, and AMUSE1's default clears NPC0+NPC1 :2676-2677). Is NPC0 an ambient `Game_NpcRoomInitSpawn` product (LarvalStalker-class, the 20 m proximity law)? The port's W164 prefill law assumes Alessa (sh1_dms.c:935-937). Needs a gameplay trace to settle.
2. Does the port intend to model the final-boss handoff at all (func_800E9498/func_800DFB50/func_800DFB74 + the master default's per-branch restore)? F1's fix should decide whether the case-8 rows fire as cutscene state or as an "exit to gameplay" marker.
3. The master case-8 timer seeds (670 vial / 68 no-vial) — the engine uses them as the god-battle retry anchor (the sub-driver timer rows clamp them down at the next Event_CutsceneTimerAdvance). Confirm with the emulator harness which walk-visible behavior (if any) they should have in the port.
4. F6's scope: is a gameplay-true enemy cull wanted in the cutscene player (the engine's cull is player-position-based, and the DMS HERO track drives the player during cutscenes — the port has the HERO sample available at sh1_dms.c's sfxPos firing, so the 15 m/40 m test is implementable), or is "render everything staged" the accepted presentation?
