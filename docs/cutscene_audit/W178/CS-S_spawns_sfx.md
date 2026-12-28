# CS-S — CUTSCENE SPAWNS + SFX AUDIT (REPORT ONLY — no files modified)

Task ID: **CS-S** (Spawns + SFX) · zero-trust audit of the cutscene display path.
PORT: `/home/z/my-project/repos/PoC` · ORIGINAL: `/home/z/my-project/repos/decomp`.
Auditor protocol: every lifecycle/SFX call site enumerated from the decomp source, attributed to
its containing function, and matched against `tools/driver_semantics.json` rows **by exact
file:line cite**; every "MISSED" candidate then re-checked against ALL JSON families
(`spawns`, `spawns2`, `charaClears`, `chain.spawns2`, `sfxCalls`, `sfxPoses`, `skipGates`,
`chain.*`) **and** against the second runtime audio channel (`tools/cutscene_audio_table.json`,
the W106 audio bed) before being declared a gap.

---

## 0. HEADLINE VERDICTS

| Question | Verdict |
|---|---|
| Are any in-corpus chara spawn/load/despawn sites missing from the extraction? | **NO — 0 misses.** All **186** lifecycle call sites inside the 53 corpus driver fns have a matching extracted row (`spawns` / `spawns2` / `charaClears` / `chain.spawns2`). |
| Do the extracted spawn rows carry position/angle/stateStep/flags? | **YES** — spawn rows carry `x/xRaw`, `z/zRaw` (Q12), `angle/angleRaw`, `spawnFlags` (Chara_Spawn arg 2), `stateStep` (arg 6), `step`; load rows carry `modelIdx/forceFree/lmHdr/tex/boneCoords` (spot-verified against decomp text at map1_s01.c:882, map7_s02_2.c:1500, map7_s02_2.c:1833, map6_s04_2.c:2914, map0_s00_2.c:222, map5_s02_2.c:765). |
| "23 Sfx_WithFlagsPlay forms unextracted" (previous audit) | **CONFIRMED EXACTLY 23** in the driver-semantics families (63 in-corpus `Sfx_WithFlagsPlay` sites − 40 extracted [28 `sfxPoses` + 12 `withFlagsMonoNoDist`] = 23). Full list in §B. **Nuance the previous audit missed: all 23 are covered by the separate W106 audio-bed program** (`cutscene_audio_table.json` → GLB extras → `sh1_audio_cutscene_arm`, sh1_main.c:703-713), with 2 approximations and 2 stale cites (details §B). |
| Additional unextracted SFX forms in driver fns | **10 more sites**: 5 × `Sfx_WithFalloffAndPitchPlay` (family absent from driver_semantics entirely), 1 × `Sd_SfxPlay` (OPEN:116), 4 × `SD_Call` raw-id sites (2 hex-spelled `0x13`, 2 in the map7_s03 master chain fn). §B2. |
| Root cause of "missing enemy sounds in cutscenes" | **Not** the driver rows — it is the **per-keyframe ANIMATION SFX law**, which the port does not model: (1) `Npc_SfxPlay` (23 NPC sites — DRAFT PR #802 covers exactly these, unmerged), (2) `Npc_FootstepSoundPlay` (74 sites, 8 controllers — **nobody** covers), (3) the player half `func_80071620` (8 sites — **not** #802), (4) enemy controllers' own state/timer SFX laws. §C. |
| Root cause of "missing enemies in cutscenes" | **Not** the extraction — enemy spawn sites in corpus drivers are fully extracted (Bloodsucker/KITCHEN1, Parasite/AMUSE1, Mumbler/POOL1, AirScreamer load/CAFE, MonsterCybil/PARK, GhostDoctor/HIDDEN1 …). The one corpus-file enemy spawn with **no** driver row — CAFE2's AirScreamer — lives in a **non-driver fn** (`MapEvent_MapItemTake`), and the port already renders that chara through its **DMS-roster ∪ spawn-rows** law (`BIRD→AirScreamer`, sh1_anm.c:1702; sh1_dms.c:4398-4462). |

---

## 1. SPAWNS — method and census

### 1.1 What "chara lifecycle call" means in this codebase
`GM_CharaLoad` / `GM_CharaSpawn` / `Event_CharaSpawn` / `CharaCreate*` **do not exist** in this
decomp (grep over `src/` + `include/`: 0 hits). The real families, all enumerated:

| family | decomp form | port family |
|---|---|---|
| load | `Chara_Load(modelIdx, charaId, boneCoords, forceFree, lmHdr, tex)` (spawn.c:13-19) | `spawns[kind=load]` |
| spawn | `Chara_Spawn(charaId, spawnFlags, posX, posZ, rotY, stateStep)` (spawn.c:35-127 — first-free-slot walk :79-101) | `spawns[kind=spawn]` |
| fsimage | `Chara_FsImageCalc(&tex, charaId, modelIdx)` | `spawns[kind=fsimage]` |
| despawn | `Chara_ModelCharaIdClear(&chara, 0, 0)` (spawn.c:128-140) | `charaClears` |
| map7_s03 locals | `func_800E9260` (modelLoad), `func_800E9444` (slotSpawn), `func_800E9490` (slotDespawn), `func_800E94C0/94F4` (anm swap/restore) | `spawns2`, `chain.spawns2` |
| raw slot write | `NPC_CHARA(n).model.charaId = X;` | **NO FAMILY** (1 corpus site, §A2) |
| spawn-point config | `Chara_SpawnFlagsSet(charaId, spawnIdx, flags)` (spawn.c:141+) — gameplay spawn-point activation, not a cutscene lifecycle call | (none needed) |

Census over the 23 driver files (44 DMS / 53 driver fns per `tools/room_cutscene_table.json`):
**224 lifecycle call sites** → **186 in-corpus** (inside the 53 driver fns, incl. the
`func_800E3390` master chain) → **all 186 COVERED**; 38 out-of-corpus (29 real sites in other
fns of the same files, listed in §A3, + 9 lines that are the `func_800E92xx` helper definition
bodies themselves, correctly modelled as per-call-site rows). Guards/default-clause placement made no difference — e.g. the default-clause
spawns OPEN map0_s00_2.c:222 and PARK map6_s04_2.c:1995, the guarded POOL1 re-spawn
map5_s02_2.c:765 (`if (!D_800D94F4)`), the AMUSE2 savegame-gated Dahlia load
map6_s04_2.c:3016-3017 — all have rows.

Per-driver covered-site counts (from the cite-line diff): LAST3 22 (incl. chain 6), HIDDEN1 16,
NURSE1 14 (both twins), LAST12 14, LAST4 10, SIP 9, AMUSE2 9, POOL1 7, HALLWAY 7, NURSE2 6,
AMUSE1 6, CHAIN 6, PARK 5, LOCKER 4, HSPTL2 4, GARAGE1 4, CHRC 4, CAFE 4, LOOKAR 3, LAST5 3,
HSPTL3/4/5/6 3 each, HP1F03 3, ENDAA 3, OPEN 2, KITCHEN1 2, ENDC 2, AQSH1 2, ENDBA 1, ENDBB 0,
DWSTWY 1, AQRM 1, AQSH1-load-neighbor 0, SQSU 0, UFO1-5 0, RSU 0, DRIVR 0 (both twins — the
decomp driver fns contain no lifecycle calls), CAFE2 0 (see §A3), HALLWAY 5 → all match the
decomp fn bodies line-for-line.

### 1.2 Row-completeness check (the "wiring" question)
The runtime consumers exist and read everything the rows carry:
- `semSpawns` fire — sh1_dms.c:5419-5459: kind 0 (spawn) implements the first-free-slot law and
  stages the live instance (`sh1_anm_chara_slot_spawn`, the `func_800E9444`/`Chara_Spawn` twin);
  kind 1 (load/fsimage) registers the model (the W127/F10 + W130 preload law).
- `sem_spawn2_fire` — sh1_dms.c:3883, dispatched at sh1_dms.c:5328/5336 (modelLoad / slotSpawn /
  slotDespawn / anmSwap, incl. the `anmSwapDuring` *_LAST windows).
- `semClears` fire `sh1_anm_chara_slot_despawn` (sh1_dms.c:3941/5541/5879).
- `x/z/angle/stateStep/spawnFlags` are carried verbatim (raw C text + parsed Q12) — e.g. the
  KITCHEN1 row `{spawnFlags:64, x:88064, z:-249036, angle:-1024, stateStep:17}` vs decomp
  `Chara_Spawn(Chara_Bloodsucker, 64, Q12(21.5f), Q12(-60.8f), Q12_ANGLE(-90.0f), 17)`
  (map7_s02_2.c:1500) ✓. Engine details the rows deliberately do not need: `position.vy` comes
  from `Collision_SurfaceGet` (spawn.c:107 — the port has its own floor law), and the enemy
  spawn-point dedup (`charaId <= CHARA_LAST_ENEMY_ID && spawnFlags < (1<<6)`, spawn.c:37-77) is
  irrelevant to a single-pass replay.

### 1.3 (A) THE MISSED-SPAWN TABLE

**(A1) In-corpus MISSED spawns: NONE.** 186/186 sites have rows (verified by exact cite-line
match; no row family missed any site, guarded or not).

**(A2) Unmodelled call FORM inside a corpus fn (1 site):**

| driver | site cite | call | guard | extracted? | impact |
|---|---|---|---|---|---|
| POOL1 | map5_s02_2.c:764 (MapEvent_KaufmannBarFightCutscene, case 44) | `NPC_CHARA(0).model.charaId = Chara_Kaufmann;` — raw slot re-occupy (the only raw `.model.charaId =` write in any corpus driver fn; all other hits are `==` reads or non-driver fns) | inside `if (!D_800D94F4)` one-shot latch (fires on first entry of case 44) | **NO** — no family matches a bare field write (the spawns2 slotSpawn family covers only `func_800E9444`) | LOW: engine effect is to re-occupy slot 0 with Kaufmann so the case-44 `Chara_Spawn(Mumbler)` (:765, row EXISTS) skips slot 0; the port's first-free-slot law (sh1_dms.c:5427-5432) will place the Mumbler in slot 0 instead. The Kaufmann model re-appears for ≤1 tick in the engine and the cutscene exits right after; no DMS track binds slot 0 afterwards. |

**(A3) Out-of-corpus lifecycle sites in the 23 driver files** (in other fns of the same files —
**no driver row can exist for these by construction**; listed because they are the
cutscene-adjacent enemy spawns a "missing enemies" report could be about):

| file:line | containing fn (non-driver) | call | note |
|---|---|---|---|
| map0_s01_events.c:849 | `MapEvent_MapItemTake` case 10 | `Chara_Spawn(Chara_AirScreamer, 0, Q12(0.0f), Q12(0.0f), Q12_ANGLE(0.0f), 12)` | **THE CAFE2 enemy spawn.** The CAFE2 driver fn (`MapEvent_AirScreamerIntroCutscene`, :577-762) never spawns the bird; the item-take event does (and queues CAFE2.DMS :825, binds the `BIRD` track :851). Port: CAFE2 has 0 spawn rows **by design** — the bird renders via the roster-union law (`BIRD→AirScreamer` sh1_anm.c:1702; boot staging sh1_dms.c:4398-4462). No extraction action needed; documented so nobody "fixes" it twice. |
| map0_s01_events.c:963, 968 | `Map_WorldObjectsInit` | `Chara_Load(0, Chara_AirScreamer, …)` / `Chara_Spawn(…, Q12(1048566.0f), Q12(280.0f), …, 12)` | savegame-guarded mid-cutscene RESUME path (`EventFlag_M0S01_CafeCutsceneStarted && !EventFlag_47`, `&& EventFlag_M0S01_PickupMap` :959-965). Headless fresh-game replay never takes it. |
| map0_s00_2.c:922, 957-959, 968 | `MapEven_CutsceneAlleyGetsDarker` (:880-972) | `Chara_Load(1, Chara_GreyChildOrMumbler, …)` + 3 × `Chara_Spawn(Chara_GreyChildOrMumbler, 0/1/2, …, 5)` + reload :968 | The opening alley nightmare's Grey Children. Part of the OPEN *story* but NOT of the OPEN driver fn (`MapEvent_CutsceneOpening` :72-235 only, per room_cutscene_table.json). If the port's OPEN replay is ever extended past the first segment, these are the enemy spawns it will need. |
| map0_s00_2.c:1268-1270 | `MapEvent_GreyChildrenSpawn` (:1262-1274) | 3 × `Chara_Spawn(Chara_GreyChildOrMumbler, 0/1/2, …, 5)` | same — the alley first-attack event. |
| map6_s02_2.c:196, 231, 305, 352 | `func_800CF0B8` (:148-375) | `Chara_Load(0, Chara_Alessa, …)` case 1; `Chara_Spawn(Chara_Alessa, 0, Q12(60.0f), Q12(-23.0f), 0, 3)` case 7; 2 clears | A full scripted cutscene (camera-set, skip gate, no DMS file) — Alessa appears in the Nowhere street. Not in the 44-DMS corpus; the port cannot replay it as a DMS cutscene at all. |
| map7_s01_2.c:1799, 1801 | `func_800DB1F0` (:1792-1816) | `Chara_Load(0, Chara_GhostChildAlessa, …)` + `Chara_Spawn(…, Q12(57.2f), Q12(-20.4f), Q12(-0.25f), 3)` | 2-step ghost-child mini-cutscene (no DMS). |
| map7_s01_2.c:2236, 2293, 2326 | `Map_WorldObjectsUpdate` | guarded `Chara_Spawn(Chara_GhostChildAlessa, …)` + 2 clears | gameplay-side conditional spawn. |
| map7_s01_2.c:2574, 2585, 2594 | `func_800DEDA4` | `Chara_Load(GhostChildAlessa / PuppetNurse)` ×3 | map-boot model staging (flag-branched). |
| map7_s02_2.c:908, 951, 998, 1017 | `func_800DBB34` (:895-1036) | `Chara_Load(0, Chara_GhostChildAlessa, …)` case 0; `Chara_Spawn(…, Q12(21.2f), Q12(-100.5f), Q12_ANGLE(180.0f), 3)` case 5; 2 clears | the "ghost child in the hall" scripted cutscene (skip gate 1-13, `SD_Call(Sfx_XaAudio603)` case 6) — no DMS, out of corpus. |
| map7_s02_2.c:3838 | `func_800E5628` | `Chara_Load(0, 7, …, NO_VALUE, …)` (7 = `Chara_Stalker`, chara.h:82) | map-boot Stalker staging. |
| map4_s01_2.c:293 | `func_800D1FF0` case 5 (the cabinet-push event) | `Chara_Load(0, Chara_Cybil, …, CHARA_FORCE_FREE_ALL, …)` | **The AQSH1 preload.** In the engine Cybil is loaded by the cabinet event, then AQSH1 (`func_800D2408`) spawns her at :425. The port's AQSH1 rows (spawn+clear) exist; the model comes from the roster/load-row staging (sh1_main.c:5629 cites exactly this site class). |
| map7_s03_3.c:8033-8122 | the `func_800E92xx` helper DEFINITIONS | (9 lines: 8033, 8057, 8060, 8064, 8067, 8078, 8087, 8102, 8122) | correctly modelled as per-call-site rows + the `helperCite` fields, not as sites. |

Also file-level (not lifecycle): `Chara_SpawnFlagsSet` sites in non-driver fns
(map1_s01.c:1057-1200, map1_s03.c:1603-1920, map3_s04_2.c:615-616, map4_s05.c:514,
map7_s01_2.c:2602-2617, map7_s02_2.c:3485-3494/3844-3849) are gameplay spawn-point activation
(`g_SysWork.field_228C` bitmasks), not cutscene spawns — no rows needed.

---

## 2. SFX — census and the 23 WithFlagsPlay

### 2.1 Census (the 23 driver files)
SFX-family call forms present (344 call sites total across the 23 files): `Sfx_WithFlagsPlay`
131, `Sfx_WithFalloffAndPitchPlay` 17, `Sfx_WithPitchPlay` 1, `Sd_SfxPlay` 15,
`SD_Call` + `Sd_SfxStop` 180. **`Sfx_Play`, `Sd_SfxPlayWithVolPmr` do not exist** in these
files (0 hits).
Port families: `sfxCalls` **102 rows** (59 `SD_Call` + 31 `Sd_SfxStop` + 12
`withFlagsMonoNoDist`), `sfxPoses` **28 rows** (all `&Q12_VECTOR3(literal)` forms).

In-corpus (53 driver fns) unmatched-by-driver-semantics sites: **33** = **23 WithFlagsPlay** +
5 WithFalloffAndPitchPlay + 1 Sd_SfxPlay + 4 SD_Call. Cross-check against the W106 audio bed
(`tools/cutscene_audio_table.json`, 47 per-DMS entries, armed at runtime by
`sh1_audio_cutscene_arm` from the room GLB extras, sh1_main.c:703-713): **14 of the 33 are
covered there**, 4 partially, 15 not at all (details below).

### 2.2 (B1) THE 23 UNEXTRACTED `Sfx_WithFlagsPlay` SITES (driver-semantics families)

Why they fall out: the `sfxPos` pattern (gen_driver_semantics.py:334-338) accepts ONLY
`&Q12_VECTOR3(literal,literal,literal)` positions and literal `Q8(...)` volumes; the
`sfxFlagsMono` pattern (:142-145) accepts ONLY `NULL` + full-vol + `Mono|NoDistAtten`. Every
missed site uses a different position source: file-static `&D_800Dxxxx`, fn-local macro
(`&soundPos`, `&SFX_POS_0/1`), world-object (`&g_WorldObject_Door.position`), or chara
(`&NPC_CHARA(n).position`).

| # | file:line (driver, step) | enum | position arg | vol / flags | audio-bed coverage |
|---|---|---|---|---|---|
| 1 | map0_s01_events.c:689 (CAFE2, case 15) | Sfx_Unk1373 | `&D_800CCA34` | Q8(0.5f) / None | YES — bed at=115.0 |
| 2 | map0_s01_events.c:702 (CAFE2, case 17) | Sfx_Unk1374 | `&D_800CCA58` | Q8(0.5f) / None | YES — bed at=146.0 |
| 3 | map0_s01_events.c:703 (CAFE2, case 17) | Sfx_Unk1375 | `&D_800CCA58` | Q8(0.5f) / None | YES — bed at=146.0 |
| 4 | map3_s00_2.c:412 (HP1F03, case 32 = EventState_CutsceneEnd) | Sfx_DoorOpen0 | `&D_800D2530` | Q8(0.5f) / None | YES — bed at=243.2 |
| 5 | map3_s00_2.c:420 (HP1F03, case 34) | Sfx_DoorClose0 | `&D_800D2530` | Q8(0.5f) / None | YES — bed at=244.4 |
| 6 | map3_s06_2.c:203 (HSPTL2, case 6) | Sfx_DoorOpen0 | `&D_800D26F8` | Q8(0.5f) / None | YES — bed at=0.3 (guard `D_800D2738==0 && stepData>Q12(0.3)` flattened to a timestamp) |
| 7 | map3_s06_2.c:208 (HSPTL2, case 6) | Sfx_DoorClose0 | `&D_800D26F8` | Q8(0.5f) / None | YES — bed at=1.6 (guard `D_800D2738==1 && stepData>Q12(1.6)`) |
| 8 | map3_s06_2.c:331 (HSPTL2, case 28) | Sfx_DoorClose0 | `&D_800D26F8` | Q8(0.5f) / None | YES — bed at=199.6 (guard `D_800D2738==0 && stepData>Q12(0.6)`) |
| 9 | map4_s01_2.c:408 (AQSH1, case 4) | Sfx_DoorOpen0 | `&soundPos` — fn-local macro `#define soundPos Q12_VECTOR3(182.0f,-1.2f,58.9f)` (:351) | Q8(0.5f) / None | YES — bed at=0.0 |
| 10 | map4_s01_2.c:417 (AQSH1, case 6) | Sfx_DoorClose0 | `&soundPos` (same) | Q8(0.5f) / None | YES — bed at=0.5 |
| 11 | map6_s04_2.c:2526 (AMUSE1, case 8) | Sfx_Unk1625 | `&NPC_CHARA(1).position` (the **Parasite**) | `32` (raw Q8 = 1/8) / None | YES — bed at=139.0 loop=true (**enemy shriek A**) |
| 12 | map6_s04_2.c:2527 (AMUSE1, case 8) | Sfx_Unk1624 | `&NPC_CHARA(1).position` | `32` / None | YES — bed at=139.0 loop=true, stop via the walk's gated `Sd_SfxStop` row (:2565, timerGuardQ12=Q12(202)) (**enemy shriek B**) |
| 13 | map7_s01_2.c:465 (NURSE2@MAP7_S01, case 6) | Sfx_DoorOpenM7S01 | `&g_WorldObject_Door.position` | Q8(0.5f) / None | YES — bed at=76.0 |
| 14 | map7_s01_2.c:475 (NURSE2@MAP7_S01, case 8) | Sfx_DoorCloseM7S01 | `&g_WorldObject_Door.position` | Q8(0.5f) / None | YES — bed at=100.0 |
| 15 | map7_s01_2.c:1694 (DRIVR@MAP7_S01, case 1) | Sfx_Unk1656 | `&SFX_POS_0` — fn-local `static const VECTOR3 {Q12(-63.2f),Q12(-1.45f),Q12(-139.05f)}` (:1663) | Q8(0.5f) / None | PARTIAL — bed at=3.0 + `repeat:{every:12.0}` models the 1.2 s re-arm latch (`D_800E1690.field_2==0` → set Q12(1.2f) → decay) |
| 16 | map7_s01_2.c:1715 (DRIVR@MAP7_S01, case 2) | Sfx_Unk1656 | `&SFX_POS_0` | Q8(0.5f) / None | PARTIAL — same bed row (case-2 arm not separately modeled) |
| 17 | map7_s01_2.c:1729 (DRIVR@MAP7_S01, case 3) | Sfx_Unk1655 | `&SFX_POS_1` {Q12(-62.9f),Q12(0),Q12(-139.1f)} (:1664) | Q8(0.5f) / None | YES — bed at=32.0 |
| 18 | map7_s02_2.c:600 (NURSE2@MAP7_S02, case 6) | Sfx_DoorOpenM7S01 | `&g_WorldObject_Door.position` | Q8(0.5f) / None | YES — bed at=76.0 but **STALE CITE** (`:583`, the door call is at :600) |
| 19 | map7_s02_2.c:610 (NURSE2@MAP7_S02, case 8) | Sfx_DoorCloseM7S01 | same | Q8(0.5f) / None | YES — bed at=100.0, **STALE CITE** (`:604` vs :610) |
| 20 | map7_s02_2.c:2780 (DRIVR@MAP7_S02, case 1) | Sfx_Unk1656 | `&SFX_POS_0` (:2749) | Q8(0.5f) / None | PARTIAL — bed at=3.0 + repeat 12.0 |
| 21 | map7_s02_2.c:2801 (DRIVR@MAP7_S02, case 2) | Sfx_Unk1656 | `&SFX_POS_0` | Q8(0.5f) / None | PARTIAL — same row |
| 22 | map7_s02_2.c:2815 (DRIVR@MAP7_S02, case 3) | Sfx_Unk1655 | `&SFX_POS_1` (:2750) | Q8(0.5f) / None | YES — bed at=32.0 |
| 23 | map7_s03_3.c:6132 (LAST3, case 0) | Sfx_Unk1670 | `&NPC_CHARA(1).position` (Dahlia) | Q8_CLAMPED(0.785f) / None | YES — bed at=0.0 |

**Net:** the "23 unextracted" claim is exactly right **about driver_semantics**; as audible
behavior, 19/23 are fully covered by the W106 audio bed, 4/23 (the DRIVR `Sfx_Unk1656` pairs)
are covered by one repeated row instead of the per-case latch law, and 2 rows carry stale cites.

### 2.3 (B2) THE OTHER 10 UNMATCHED IN-DRIVER SFX SITES

| file:line (driver, step) | form | enum | args | coverage |
|---|---|---|---|---|
| map0_s00_2.c:116 (OPEN, case 0 = EventState_Initialize) | `Sd_SfxPlay` | Sfx_Unk1361 | Q7(0.0f), Q8(9.0f/16.0f) | YES — bed at=0.0 loop=true (the `Sd_SfxPlay(id,bal,vol)` form has no driver-semantics pattern at all) |
| map4_s01_2.c:1082 (AQRM fn2, post-switch tail) | `Sfx_WithFalloffAndPitchPlay` | Sfx_Unk1540 | pos `&Q12_VECTOR3(176.3f,-1.5f,19.18f)`, vol `Q8(0.5f) - Q12_MULT_PRECISE(sharedData…field_10, 128)` (falling), falloff Q12(16.0f), pitch 0; window = `D_800D5AF9` set :866 (case with `SD_Call(Sfx_Unk1540)` :863) / cleared :941 (`Sd_SfxStop`) | YES — bed at=96.0 loop=true (the one-shot + stop ARE walk rows) |
| map6_s04_2.c:2533 (AMUSE1, case 9) | `Sfx_WithFalloffAndPitchPlay` | Sfx_Unk1624 | `&NPC_CHARA(1).position`, 32, Q12(16.0f), 0 — per-tick re-fire of the **Parasite shriek** | **NO** — nothing models it |
| map6_s04_2.c:2548 (AMUSE1, case 11) | same | Sfx_Unk1624 | same | **NO** |
| map6_s04_2.c:2561 (AMUSE1, case 13) | same | Sfx_Unk1624 | same, guard `g_Cutscene_Timer < Q12(202.0f)` (else arm = the extracted `Sd_SfxStop` :2565) | **NO** |
| map7_s00_2.c:361 (HSPTL6, post-switch tail, per-tick) | `Sfx_WithFalloffAndPitchPlay` | Sfx_Unk1640 | pos `&Q12_VECTOR3(17.8f,2.0f,-139.1f)`, vol `D_800D4362 >> 5` (accumulator: += dt/2 capped Q12(0.25) in steps 1-2 (:344-351), += rng·dt/8 capped Q12(1.0) from step 10 (:352-360) → **max vol Q8(0.5)**), falloff Q12(32.0f), pitch `Rng_GenerateUInt(-8,7)` | PARTIAL — bed at=0.0 loop=true **vol=1.0 flat**: 2× the engine's max and no ramp |
| map3_s00_2.c:444 (HP1F03, default clause) | `SD_Call(0x13)` (=19, XA stop) | — | — | **NO** — the `sd` pattern `[A-Za-z_]\w*|\d+` (gen_driver_semantics.py:131) cannot match a **hex literal** ("0" matches, then `x13` breaks `\s*\)`). Decimal `SD_Call(19)` twins ARE extracted (e.g. NURSE1 map7_s01_2.c:383). |
| map7_s02_2.c:1804 (HIDDEN1, pre-switch skip gate) | `SD_Call(0x13)` | — | — | COVERED sideways — `skipGates` row (line 1801) carries `xaStop: 1`; never fires in the headless (pad-less) replay |
| map7_s03_3.c:5265 (map7_s03 master `func_800E3390`, pre-switch skip) | `SD_Call(19)` | — | — | **NO** — the chain `skip` row (:5263, write `= 5`) carries **no** xaStop side |
| map7_s03_3.c:5517 (same fn, default clause — the whole-ending exit) | `SD_Call(19)` | — | — | **NO** — the chain families sweep calls/dmsLoads/spawns2/timerSets but not the master's own SD_Call sites |

Out-of-corpus SFX notes (no driver rows possible, for completeness): the Cheryl distant-footstep
`Sfx_WithPitchPlay` (map0_s00_2.c:402, `Cheryl_DistantFootstepSfxPlay`), the 12 remaining
`Sfx_WithFalloffAndPitchPlay` + `Sd_SfxPlay` sites in non-driver fns (map0_s00_2.c:1130/1534/1543,
map5_s01.c:38-750, map7_s02_2.c:49/1269/1305/1352, map4_s01_2.c tail fns …).

**Double-fire observation (verification item, not a gap):** for sites that ARE in both channels
(e.g. LOCKER's 6 sfxPoses = LOCKER's 6 bed rows; SIP 6=6; CHRC/HSPTL5/CAFE/HP1F03 similarly),
the walk fires by step and the bed fires by DMS timestamp. Confirm the replay path doesn't
key both on for the same cutscene (mode split suggested by sh1_main.c:731-734 logging, but not
proven here).

---

## 3. ENEMY SFX — the two (really four) mechanisms

### 3.1 (a) Direct Sfx_ calls in drivers — verdict
Covered above: the enemy-relevant direct sites are AMUSE1's Parasite shriek pair (+ its per-tick
re-fires, §B2 rows 3-5), CAFE2's flyby trio (bed-covered), DRIVR's Unk1655/1656 (bed-covered),
AQRM's rumble (bed-covered), KITCHEN1's own rows (all extracted: sfxPos :1454, sfxCalls
:1501/:1554 — and the Bloodsucker's *controller-side* gurgle is gated OFF in that cutscene,
see §3.3). **No enemy direct-call site is fully silent in the port except AMUSE1's 3 per-tick
re-fires and the two DRIVR latch-law halves.**

### 3.2 (b) THE ANIMATION SFX LAW, verbatim — `Npc_SfxPlay` (chara_util.c:466-562)

```
bool Npc_SfxPlay(s32 animStatus, s_SubCharacter* chara, s32 keyframeIdx, s32 sfxId)
{
    if (chara->model.anim.status == animStatus)                    // :468  gate 1
        if (chara->model.anim.keyframeIdx >= keyframeIdx)          // :470  gate 2
            if (!(chara->properties.npc.flags & PlayerFlag_SfxActive))  // :472  gate 3 (1<<13, player.h:47)
            {
                switch (sfxId) { /* map-overlay-conditional volume */ }  // :474-550
                chara->properties.npc.flags |= PlayerFlag_SfxActive;     // :552
                return true;                                            // :554
            }
        else
            chara->properties.npc.flags &= ~PlayerFlag_SfxActive;       // :557  (loop restart re-arms)
    return false;                                                       // :561
}
```
- **Which table:** no external table — the (status, keyframeIdx, sfxId) triples are hard-coded
  at each call site inside the chara's own controller update (`src/maps/common/characters/*.c`),
  under its `switch (properties.controlState)` case. The volume table is the map-conditional
  switch inside Npc_SfxPlay itself (:474-550): MAP6_S04 1620/1621→Q8(0.25), 1622/1638→Q8(0.75),
  1631/1632→Q8(0.25); MAP3_S00|MAP5_S02|MAP5_S03 1492→Q8_CLAMPED(1.0)+NoDistAtten, 1594→Q8(0.5);
  MAP3_S04|MAP4_S04|MAP7_S00 1639→Q8(0.25); MAP0_S01|MAP4_S01 1368/1369/1370→Q8(0.25);
  MAP2_S01|MAP3_S06 1488/1496→Q8(0.25); MAP6_S01 both blocks; MAP7_S03 1539/1674/1675→Q8(1/8),
  1622→Q8(0.75); **default Q8(0.5)/SfxFlag_None** (:548-550). Every arm plays
  `Sfx_WithFlagsPlay(sfxId, &chara->position, vol, flags)` — source position IS the chara.
- **Which keyframe field:** `chara->model.anim.keyframeIdx` (the ANM playback cursor), compared
  `>= keyframeIdx`; the latch (bit 13) makes it once-per-pass and the `else` arm (:557) re-arms
  when the anim restarts/loops below the mark.
- **The 23 NPC call sites** (grep-verified, exactly the PR's table): dahlia.c:371,375,385,389,
  396,400,419,423 (8); cybil.c:399,404,450,485,510,514 (6); monster_cybil.c:659,668,672,678,682
  (5); kaufmann.c:344,360 (2); alessa.c:220 (1); lisa.c:288 (1 — inside `#if MAP7_S00`).

### 3.3 What DRAFT PR #802 (`origin/audit/w161-npc-anim-sfx`, commit b625dafd, "W161 … DRAFT —
NOT VERIFIED, do not merge") ALREADY COVERS — do not duplicate
- `src/sh1_npc_anim_sfx.h` (new, 189 lines): the law transcription above + the full 23-row
  call-site table (chara / controlState case / packed anim status / keyframe / sfxId / verbatim
  cite, incl. the bare-int status forms of monster_cybil and the `if (Npc_SfxPlay(...))` form
  cybil.c:485) + the volume table (`k_npcSfxVol`, map-conditional, default Q8(0.5)/None).
- `src/sh1_anm.c` (+128): `sh1_npc_anim_sfx_tick` at the tail of `sh1_chara_tick` (gates:
  controlState match, status match (-1 = own status), keyframe >=, SfxActive latch on
  `AnmModel.flags` bit 13, below-the-mark re-arm, volume/flags by overlay, source = chara
  posQ12, listener = player/camera fallback via `sh1_dms_camera_targets`); the
  `npcControlState` instance field (-1 = no SetState yet) and
  `sh1_anm_npc_set_control_state`.
- `src/sh1_dms.c` (+5): `sem_setstate_apply` also records the RAW controlState (the gate every
  call site sits behind).
- `src/sh1_scene.c` (+11): `g_sh1SceneOverlay` (the booted room's overlay name, needed because
  the volume switch is compiled per overlay).

### 3.4 What REMAINS beyond #802
1. **The PLAYER half — `func_80071620`** (src/bodyprog/player/player_control.c:817-875): the
   same law for Harry — status gate, keyframe gate, `PlayerFlag_SfxActive` latch, its own volume
   switch (Stumble0/Unk1316/1318/1319/Stumble1 → 0x80/None + `field_10C=0x40`; Unk1283 →
   0xC8/NoDistAtten; Unk1628 → 0x40/Mono; Unk1626 → 0xFF/Mono; Unk1638 → 0xFF/NoDistAtten;
   default + HarryHeavyBreath + DoorJammed → 0x40/NoDistAtten). **8 call sites**
   (player_control.c:2284, 2288, 2316, 2320 — in `Player_LogicUpdate`'s PlayerState_Unk36
   hurt-react, keyframes `field_38[D_800AF220].time + 12/+30`; and :2705 (55, kf 551,
   Sfx_HarryHeavyBreath), :2709 (23, kf 173), :2716 (39, kf 340), :2723 (43, kf 369) — in
   `Player_UpperBodyUpdate`). Cutscene player SetStates (LOCKER 91/92/53/89, CAFE2's
   Player_FallBackward exit, …) can land on these statuses → missing grunts/breath.
2. **The FOOTSTEP law — `Npc_FootstepSoundPlay`** (chara_util.c:425-464): TWO keyframe marks
   (`keyframeIdx0`, `keyframeIdx1`), `Sfx_WithPitchPlay(sfxId, &chara->position, Q8(0.5f),
   pitch)` per mark, latches `1<<4` and `1<<5` (different bits than Npc_SfxPlay's 1<<13 — #802's
   own header warns not to conflate). **74 call sites in 8 controllers** (cheryl.c:191,195;
   alessa.c:187,195,199,203,210,214,224,228,…; dahlia.c, cybil.c, bloody_lisa.c, kaufmann.c,
   monster_cybil.c, lisa.c), with **surface-dependent sfx/pitch**
   (`Player_FootstepSfxGet(floorType, &sfx, &pitch0, &pitch1)`, cheryl.c:180-182). This is the
   most audible continuous cutscene sound family (Cheryl's lead-aways in OPEN, Alessa's walks in
   DWSTWY/LOOKAR/UFO5-neighbor, Kaufmann in POOL1/GARAGE1, Lisa everywhere) and NOBODY models
   it — not #802, not the port (grep: no `Npc_FootstepSoundPlay`/footstep-law model in PoC src,
   only the SFX id tables in sh1_audio.c:1396-1498).
3. **Enemy controllers' own state/timer SFX laws** (not keyframe-based, but they run during
   cutscenes when the enemy is on screen): air_screamer.c:514/523/533 (per-state
   `Sfx_WithFlagsPlay(id, &airScreamer->position, data->sfxVolumes_CE8[i].volume, …)` +
   Sfx_Unk1590), bloodsucker.c:53-115 (`SD_Call(Sfx_Unk1525)` + per-tick
   `Sfx_WithFalloffAndPitchPlay(Sfx_Unk1525/1527, &bloodsucker->position, timer>>5, Q12(16), 0)`
   — note the `stateStep != 0` early return :53-56 means it is OFF for the KITCHEN1 cutscene's
   stateStep-17 bloodsucker). Same class exists in other enemy controllers.
4. #802's own gaps: the header promises a drift-gate test
   (`tools/tests/w161_npc_anim_sfx_law_test.py`) that is **NOT in the diff** (stat: only
   sh1_anm.c/.h, sh1_dms.c, sh1_npc_anim_sfx.h, sh1_scene.c); it is DRAFT/NOT VERIFIED; and it
   does not model the `field_10C`-style side-writes (NPC law has none — that's the player half).

---

## 4. (D) RANKED FIX LIST

1. **Verify + land PR #802** (the Npc_SfxPlay law, 23 NPC sites) — the single fix that answers
   "monster shrieks missing in cutscenes" (Dahlia 1674/1675, Cybil/MonsterCybil groans,
   Kaufmann, Alessa 1638, Lisa 1639). Add the promised cite-drift test; verify the
   EndingDahlia/EndingKaufmann host-controller fallback and the MAP6_S01 dual volume block.
2. **Model the NPC footstep law** (`Npc_FootstepSoundPlay`, 74 sites / 8 controllers) — new
   extraction family + runtime tick beside #802's; needs the floor-type → (sfx, pitch0, pitch1)
   law (`Player_FootstepSfxGet`) and the two-mark latch bits 1<<4/1<<5. Highest
   audible-seconds-per-effort after #802.
3. **Model the player half** (`func_80071620`, 8 sites) — same shape as #802; covers Harry's
   stumbles/heavy breath under cutscene SetStates.
4. **Extend the `sfxPos` pattern** (or add a `sfxPosChara`/`sfxPosStatic` family) to the
   position-source forms: `&NPC_CHARA(n).position`, `&g_WorldObject_Door.position`,
   `&D_800Dxxxx`, and fn-local macros (`&soundPos`, `&SFX_POS_0/1`) — the 23 sites of §B1.
   Audible impact today is LOW (audio bed covers them) but the rows would become cite-verifiable
   and the two mechanisms unifiable; include the guard text (HSPTL2's D_800D2738 sub-state,
   DRIVR's 1.2 s latch) instead of the bed's flattened timestamps.
5. **Add the `Sfx_WithFalloffAndPitchPlay` family** — 5 in-driver sites; the 3 AMUSE1 per-tick
   Parasite re-fires have NO coverage at all; the 2 tail sites (AQRM :1082, HSPTL6 :361) are
   outside any `case` so they need a "tail" step marker (step −3?) like the pre-switch −2.
6. **Fix the `SD_Call` hex-literal miss** — pattern `([A-Za-z_]\w*|\d+)` → add `0x[0-9A-Fa-f]+`
   (gen_driver_semantics.py:131): HP1F03 :444 (`SD_Call(0x13)`). Add the chain master's two
   `SD_Call(19)` sites (:5265 skip side → an `xaStop` field on the chain skip row; :5517 the
   default-clause exit stop).
7. **Data hygiene on the audio bed**: NURSE2@MAP7_S02's stale cites (:583/:604 → :600/:610);
   HSPTL6's flat vol=1.0 vs the engine's ramp max Q8(0.5) (2× too loud, no ramp); AMUSE1's
   flat loop vs the per-tick falloff/pitch re-fire.
8. **POOL1 :764 raw slot write** — decide whether the walk's first-free-slot law needs the
   Kaufmann re-occupy (LOW; the engine's effect is one tick of slot bookkeeping).
9. **Corpus-scope decision** (only if the port wants non-DMS scripted cutscenes): the
   out-of-corpus cutscene fns of §A3 (`func_800CF0B8` Alessa-in-Nowhere, `func_800DBB34`
   ghost-child hall, `func_800DB1F0`, the OPEN alley/GreyChildren events, CAFE2's
   `MapEvent_MapItemTake` BIRD spawn) have no DMS and thus no driver rows — they are invisible
   to the port's cutscene player today. Document or model separately; do not shoehorn into
   driver_semantics.

---

## 5. Verification protocol (zero-false-positive statement)
- Spawn side: 224 lifecycle sites enumerated by regex over the 23 files; each attributed to its
  fn by the decomp's own fn-boundary list; each matched against the JSON by exact `file:line`
  cite across `spawns`/`spawns2`/`charaClears`/`chain.spawns2`. Result: 186/186 in-corpus
  covered; the 38 remainder are the 9 helper-definition lines or 29 non-driver-fn sites (each
  read with ≥20 lines of context and named in §A3). Row fields spot-checked against the decomp
  text at 6 sites.
- SFX side: 344 SFX-family call lines enumerated (all forms), same attribution + cite matching
  across `sfxCalls`/`sfxPoses`/`chain.*`; every unmatched candidate then re-searched in the
  FULL JSON (any family) and in `cutscene_audio_table.json` with cite-range parsing — the
  counts 63/40/23 for WithFlagsPlay are arithmetic, not estimates; the 33-site unmatched list
  is complete; the audio-bed cross-check found 14 covered + 4 partial, which is why §B1 marks
  them covered rather than "missing sounds".
- The Npc_SfxPlay / footstep / player-law claims come from reading the decomp fns in full
  (chara_util.c:425-562, player_control.c:817-875) plus exhaustive greps for call sites
  (23 + 74 + 8, each listed with file:line).
