# CS-8 — IN-CUTSCENE ENEMY/CHARA SPAWN AUDIT (W188)

Scope: the 53 `Chara_Spawn` sites in decomp `src/maps/**` (excl. `common/`) vs the PoC
cutscene walk (`src/sh1_dms.c` + `src/sh1_dms_dr_tab.h` + `tools/driver_semantics.json`).
Bug under audit: "Missing enemies that are supposed to spawn within cutscenes."

## 1. The engine law (read in full)

- `Chara_Spawn` — src/bodyprog/chara/spawn.c:35-126 (decomp):
  - enemy-flag law (spawn.c:43-51): `charaId <= CHARA_LAST_ENEMY_ID (=Chara_MonsterCybil=24, chara.h:19/99) && spawnFlags < (1<<6)` → `activeSpawnFlags = spawnFlags & (F0|F1|F2|F3|F4)`; else `CharaSpawnFlag_None`.
  - dedup (spawn.c:53-66): for enemy-class charas, `HAS_FLAG(g_SysWork.field_228C, activeSpawnFlags)` → return the EXISTING slot (`attackingNpcIdx == activeSpawnFlags`) or `ARRAY_SIZE(npcs)` (=6) if none.
  - npc-count gate (spawn.c:68-80): `npcIdx >= g_SysWork.npcFlagId → return 0`.
  - first-free-slot walk (spawn.c:84-90), bzero (spawn.c:93), charaId/attackingNpcIdx writes (:95-96), flag set (:98-101), npcFlags (:104), controlState=0 + stateStep=param (:107-108), position vx/posZ from the params + vy from `Collision_SurfaceGet` (:111-114), rotY (:115), `AnimFlag_Visible` (:117-119).
- `Chara_Load` — spawn.c:13-20: `Fs_CharaAnimDataAlloc(modelIdx+1, charaId,...)` + `WorldGfx_CharaLmBufferAssign(forceFree)` + `WorldGfx_CharaLoad` — registers the model; a spawn without a registered model draws nothing.
- `Chara_ModelCharaIdClear` — spawn.c:128-142: clears `field_228C` for enemy-class charas (:136-139) + `charaId = Chara_None` (:141).
- `NPC_COUNT_MAX = 6` (chara.h:14).

## 2. The 53 decomp sites — full census

(method: `cs8_extract_sites.py` → `cs8_decomp_sites.json`; case/fn resolved by the
enclosing `case` label + function.)

### 2a. IN the 44-driver DMS corpus — rows verified against the PoC

Every row below was verified against BOTH `tools/driver_semantics.json` (`spawns[]`, the
generator's master data with x/z/angle/spawnFlags/stateStep) AND the compiled table
`src/sh1_dms_dr_tab.h` `k_semCSpawns[]` (the embedless fallback; only carries step/fnGroup/
kind/rosterShared/chara).

| # | decomp site (fn, case) | chara | flags | x/z Q12 | rotY | stateStep | PoC row verdict |
|---|---|---|---|---|---|---|---|
| 1 | map5_s03_2.c:425 func_800D1AF8 c13 (GARAGE1) | Kaufmann | 0 | 575488/94208 | 0 | 3 | JSON+compiled OK (step 13) |
| 2 | map6_s04_2.c:1995 func_800E1D50 default (PARK fn0) | MonsterCybil | 0 | 108544/444416 | 128 | 3 | JSON+compiled OK (step -1) — **but step -1 never fires (§4-A)** |
| 3 | map6_s04_2.c:2172 func_800E2724 c0 (PARK fn3) | MonsterCybil | 0 | 108544/444416 | 128 | 3 | JSON+compiled OK (step 0 fg3) |
| 4 | map6_s04_2.c:2525 func_800E3244 c8 (AMUSE1) | Parasite | 0 | 81920/409600 | 0 | 3 | OK (step 8) |
| 5 | map6_s04_2.c:2914 func_800E3EF4 c25 (AMUSE2/2B) | Flauros | 0 | PLAYER+1/PLAYER | Q8(0.5f) | 3 | OK (step 25, rosterShared twin on AMUSE2B) |
| 6 | map6_s04_2.c:3036 func_800E3EF4 c45 (AMUSE2/2B) | Dahlia | 0 | -163840/-163840 | 0 | 3 | OK (step 45, W164-A rosterShared law) |
| 7 | map6_s04_2.c:3323 func_800E558C c3 (LOOKAR) | Alessa | 0 | PLAYER+1/PLAYER | 128 | 3 | OK |
| 8 | map6_s04_2.c:3346 func_800E558C c7 (LOOKAR) | Alessa | 0 | PLAYER+1/PLAYER | 128 | 3 | OK |
| 9 | map3_s06_2.c:177 func_800D0C14 c3 (HSPTL2) | Dahlia | 0 | 401408/409600 | 0 | 3 | OK |
| 10 | map3_s04_2.c:280 func_800D2668 c0 (HSPTL3) | Lisa | 0 | 18022/1105510 | 0 | 3 | OK |
| 11 | map0_s01_events.c:179 MapEvent_CafeCutscene c0 (CAFE) | Cybil | 0 | 18022/1105510 | 0 | 2 | OK |
| 12 | map2_s01_2.c:225 func_800CED88 c0 (CHRC) | Dahlia | 0 | 81920/96256 | 0 | 3 | OK |
| 13 | map0_s00_2.c:222 MapEvent_CutsceneOpening default (OPEN) | Cheryl | 0 | -120832/527155 | -1280 | 1 | JSON row only — **never fires (§4-A/§4-B)** |
| 14 | map1_s01.c:882 func_800D87C0 c6 (LOCKER) | Cat | 0 | -245760/73728 | 0 | 3 | OK |
| 15 | map5_s02_2.c:575 MapEvent_KaufmannBarFight c6 (POOL1) | Kaufmann | 0 | 575488/94208 | 0 | 3 | OK |
| 16 | map5_s02_2.c:580 ... c7 (POOL1) | Mumbler | 0 | 575488/94208 | 0 | 17 | OK |
| 17 | map5_s02_2.c:765 ... c44 (POOL1) | Mumbler | 0 | 575488/94208 | 0 | 17 | OK (step 44) |
| 18 | map7_s02_2.c:406 func_800DA248 c3 (NURSE1@S02) | Lisa | 0 | 532480/-286720 | 0 | 3 | OK (dual-overlay dedupe) |
| 19 | map7_s02_2.c:549 func_800DAA4C c0 (NURSE2@S02) | BloodyLisa | 0 | PLAYER/PLAYER+1 | 0 | 3 | OK |
| 20 | map7_s02_2.c:1500 func_800DD2D4 c5 (KITCHEN1) | Bloodsucker | 64 | 88064/-249036 | -1024 | 17 | OK (step 5; flags 64 ≥ 1<<6 → engine activeSpawnFlags=None — no dedup) — **but no position law (§4-C)** |
| 21 | map7_s02_2.c:1830 func_800DE1FC c0 (HIDDEN1) | Kaufmann | 0 | 573440/-245760 | 0 | 3 | OK |
| 22 | map7_s02_2.c:1831 | Dahlia | 0 | 573440/-245760 | 0 | 3 | OK |
| 23 | map7_s02_2.c:1832 | GhostDoctor | 0 | 573440/-245760 | 0 | 3 | OK |
| 24 | map7_s02_2.c:1833 | GhostDoctor | 1 | 573440/-245760 | 0 | 3 | JSON OK; **compiled/embed DEDUPED (§4-D)** |
| 25 | map7_s02_2.c:2128 func_800DF21C c0 (HALLWAY) | GhostChildAlessa | 0 | 409600/-409600 | 0 | 3 | OK |
| 26 | map7_s02_2.c:2129 | Dahlia | 0 | 409600/-409600 | 0 | 3 | OK |
| 27 | map3_s02_2.c:321 func_800D0608 c0 (DWSTWY) | Alessa | 0 | 327680/409600 | 0 | 3 | OK |
| 28 | map4_s04_2.c:312 func_800D1910 c0 (HSPTL4) | Lisa | 0 | 286720/614400 | 0 | 3 | OK |
| 29 | map4_s04_2.c:469 func_800D23E4 c0 (HSPTL5) | Lisa | 0 | 245760/573440 | 0 | 3 | OK |
| 30 | map3_s00_2.c:155 func_800D0CF8 c0 (HP1F03) | Kaufmann | 0 | 409600/409600 | 0 | 3 | OK |
| 31 | map6_s02_2.c:231 func_800CF0B8 c7 (UFO5? NO — pier event) | Alessa | 0 | 245760/-94208 | 0 | 3 | **NO ROW (§3-1)** |
| 32 | map4_s01_2.c:425 func_800D2408 c8 (AQSH1) | Cybil | 0 | 749568/249856 | 0 | 3 | OK |
| 33 | map4_s01_2.c:956 func_800D3420 c10 (AQRM fn1) | Cybil | 0 | 749568/249856 | 0 | 3 | OK (fg 1) |
| 34 | map6_s01_2.c:252 func_800D13D8 c0 (SIP) | Cybil | 0 | -77824/237568 | 0 | 3 | OK |
| 35 | map6_s01_2.c:358 func_800D13D8 c19 (SIP) | Dahlia | 0 | -77824/237568 | 0 | 3 | OK |
| 36 | map7_s00_2.c:159 func_800D0B64 c0 (HSPTL6) | Lisa | 0 | 71270/569753 | 0 | 3 | OK |
| 37 | map7_s01_2.c:270 func_800D725C c3 (NURSE1@S01) | Lisa | 0 | 532480/-286720 | 0 | 3 | OK (dual-overlay) |
| 38 | map7_s01_2.c:415 func_800D7A60 c0 (NURSE2@S01) | BloodyLisa | 0 | PLAYER/PLAYER+1 | 0 | 3 | OK (dual-overlay) |
| 39 | map7_s01_2.c:1801 func_800DB1F0 c0 (NO DRIVER — non-DMS) | GhostChildAlessa | 0 | 234291/-83558 | -1024 | 3 | **NO ROW (§3-3)** |

### 2b. The remaining 14 sites — the non-DMS / ambient classes

| # | decomp site | chara | class | PoC row |
|---|---|---|---|---|
| 40-42 | map0_s00_2.c:957-959 MapEven_CutsceneAlleyGetsDarker default | GreyChildOrMumbler x3 (flags 0/1/2) | NON-DMS cutscene (Tick event [23], map_events.c:218-225) | **NO ROW** |
| 43-45 | map0_s00_2.c:1268-1270 MapEvent_GreyChildrenSpawn | GreyChildOrMumbler x3 | ambient re-spawn (chunk-gated) | none |
| 46 | map0_s01_events.c:849 MapEvent_MapItemTake c10 | AirScreamer (stateStep 12) | CAFE2's pre-spawn (non-DMS driver fn) | **NO ROW on CAFE2** (rendering covered by the BIRD roster, §3-2) |
| 47 | map0_s01_events.c:968 Map_WorldObjectsInit | AirScreamer (pos 1048566 sentinel) | ambient boot spawn | none (expected) |
| 48 | map5_s00.c:803 func_800D6B00 c10 (loop, i=0..2) | HangedScratcher x3 (flags i, ss 18+i) | NON-DMS cutscene (sewer-exit-key scene) | **NO ROW** |
| 49 | map5_s00.c:808 func_800D6B00 c10 | HangedScratcher (flags 14, ss 7, hard-only) | same | **NO ROW** |
| 50 | map6_s03.c:361 Map_WorldObjectsUpdate | HangedScratcher (flags 9) | ambient (offscreen appear) | none (expected) |
| 51 | map6_s03.c:363 | HangedScratcher (flags 10) | ambient | none (expected) |
| 52 | map7_s01_2.c:2236 Map_WorldObjectsUpdate | GhostChildAlessa | ambient (Nowhere school) | none (expected) |
| 53 | map7_s02_2.c:951 func_800DBB34 c5 | GhostChildAlessa | NON-DMS cutscene (storage-room ghost child, camera tweens) | **NO ROW** |

## 3. MISSING — spawn sites with no PoC coverage

1. **The pier event func_800CF0B8 (MAP6_S02)** — map6_s02_2.c:231 case 7: Alessa spawn
   (Q12(60.0,-23.0), rotY 0, stateStep 3) + Chara_Load case 1 (:196) + 2 clears (:305,:352)
   + 8 camera sites. Trigger: MAP_EVENTS[7] Tick, requiredFlag 409 (map_events.c:69-75).
   The generator itself classifies it "the NON-DMS pier event ... outside the 44-driver
   corpus" (tools/gen_driver_semantics.py:146-147). NO driver rows exist — the walk can
   never play this cutscene, and its Alessa spawn never fires.
2. **CAFE2's AirScreamer pre-spawn** — map0_s01_events.c:849 (MapEvent_MapItemTake c10):
   spawns the AirScreamer (stateStep 12) then binds "BIRD" (:851) for the CAFE2.DMS intro
   (the window-smash cutscene). The PoC's CAFE2 walk has `spawns: {}` — the row never
   exists. Rendering is nonetheless covered: "BIRD" is in ANM_DMS_NAMES (sh1_anm.c:1729)
   and the boot's roster auto-actor stages the AirScreamer from CAFE2.DMS's own roster
   (sh1_main.c:5807-5846). DMS-TR pairing (dms_character_transform_get_by_idx) drives
   its TRS. Visual verdict: covered by another surface; the ROW is still missing (the
   walk's steptrace never shows the engine's spawn; slot0 is never attributed).
3. **func_800DB1F0 (MAP7_S01 "ghost child spotted")** — map7_s01_2.c:1801 case 0: loads +
   spawns GhostChildAlessa at Q12(57.2,-20.4) rotY Q12(-0.25) stateStep 3; default sets
   her anim state 9. Non-DMS (EventCallback). NO rows.
4. **func_800DBB34 (MAP7_S02 storage-room ghost child)** — map7_s02_2.c:951 case 5:
   spawns GhostChildAlessa at Q12(21.2,-100.5) rotY 2048 stateStep 3 after the load at
   case 0 (:908); 2 clears (:998,:1017). Non-DMS camera-tween cutscene. NO rows.
5. **The alley "gets darker" cutscene** — MapEven_CutsceneAlleyGetsDarker
   (map0_s00_2.c:880-971): at its DEFAULT clause it spawns THREE Grey Children
   (:957-959; flags 0/1/2; Q12(-252,223)/(-254,221)/(-259,232); rotY 2048/1536/0;
   stateStep 5) — THE first-encounter enemies of the game. Trigger: Tick event [23]
   (requiredFlag 15, completes 17; map_events.c:218-225). NO rows; the PoC corpus
   (44 DMS drivers) has no surface for it. **This is exactly the user's bug class: a
   cutscene whose enemies never spawn in the port.**
6. **The sewer-exit-key scene (MAP5_S00 func_800D6B00)** — map5_s00.c:803 spawns 3
   HangedScratchers (loop over D_800DAB7C[3], flags i, Q12(-93.3,7.1), rotY 2048,
   stateStep 18+i) + the non-Easy 4th (flags 14, Q12(-94.3,-5.5), rotY 0, ss 7) — the
   "key take -> scratchers drop" scare. NO rows; MAP5_S00 is not in the 44-driver corpus.
7. **OPEN's Cheryl** — map0_s00_2.c:222 (default clause): JSON carries the row (step -1,
   x -120832, z 527155, ang -1280, stateStep 1) but no compiled OPEN entry exists AND the
   OPEN attach path returns before any embed/compiled load (sh1_dms.c:4929-4936) — the
   walk is the hardcoded `s_openDriver` machine with `semFeedFn[0]=1` only. `semSpawnsN`
   stays 0 → the boot's load-row staging (`sh1_dms_sem_spawn_charas`, sh1_main.c:5883)
   stages nothing for her; the roster path can't either (OPEN.DMS's roster is HERO only —
   the W97 documented limitation, sh1_main.c:5784-5787). **Cheryl never renders in the
   PoC's OPEN playback** (the only fallback is an explicit --chara).

## 4. BROKEN / divergent laws (walk level)

A. **Step -1 (default-clause) spawn rows never fire.** `sem_enter_step` returns before
   the spawn loop for `step < 0` (sh1_dms.c:6645 `if (step < 0 || step >= ...) return;`)
   and the tick's terminal branch treats `semStep < 0` as the END (sh1_dms.c:7950-8069 →
   `sem_end`) — `sem_end` fires the -1 rows of animflags/sfxpos/crossfade/playercalls/
   flagWrites/CLEARS/envPairs/fireKills/lensFlares/lightInts but has NO -1 spawn firing
   (sh1_dms.c:7236-7587). Affected corpus rows: PARK fn0's MonsterCybil
   (map6_s04_2.c:1995; the engine spawns her at the END at Q12(26.5,108.5) rot 128
   stateStep 3 — the port's PARK playback ends with no spawn fired; the boot's roster
   staging (MSB→MonsterCybil) still renders her from t=0 instead, on the MSB track) and
   OPEN's Cheryl (§3-7). **CONFIRMED walk-level divergence.**

B. **OPEN is outside the semantics walk** (the early return at sh1_dms.c:4929-4936 skips
   both `sh1_dms_glb_tab_load` and `sh1_dms_sem_load_compiled`) — OPEN's JSON rows
   (spawn+load) are dead data. See §3-7.

C. **The spawn's position/rotY/stateStep writes have no walk counterpart.** The engine's
   `Chara_Spawn` writes posX/posZ/rotY + `Collision_SurfaceGet` floor (spawn.c:111-115)
   and stateStep (spawn.c:108). The PoC's spawn fire (sh1_dms.c:6836-6867) only allocates
   a slot name + `sh1_anm_chara_slot_spawn` (staging). For DMS-bound actors this is
   masked (the track drives the TRS — sh1_anm.c:2606-2620). For a spawned chara whose
   track is NEVER read by the engine the instance is left with dmsIdx=-1, hasSpawn=0 →
   the memset-zero origin (the W112-B black-speck class, sh1_anm.c:2639-2648). Corpus
   case: **KITCHEN1's Bloodsucker** (map7_s02_2.c:1500, spawned at Q12(21.5,-60.8) rot
   -1024 stateStep 17; KITCHEN1's DMS tail never reads an NPC track — the "never-queried
   ENEM" note, sh1_dms.c:1763-1764/1762). The PoC's KITCHEN1 (game-over drain cutscene)
   stages the Bloodsucker but leaves it at the world origin → **the drain-scene enemy is
   never visible in-frame. CONFIRMED.**

D. **The HIDDEN1 4th spawn row is deduped out of the compiled/embed tables.** The JSON
   carries all four rows (Kaufmann/Dahlia/GhostDoctor/GhostDoctor flags 1); the compiled
   `k_semCSpawns` has only 3 kind-0 rows for HIDDEN1 and the embed loader uses the same
   key (fnGroup,step,kind,chara) (sh1_dms.c:2301-2306, gen_cutscene_drivers.py's
   `_rowkey`) — the second GhostDoctor (map7_s02_2.c:1833, spawnFlags 1 → NPC3/DOC2)
   is dropped. Visual impact REFUTED: slot 3 is still seeded "GhostDoctor" via the
   dmsReads law (sh1_dms.c:3570-3593, npc3 >= nSpawnFree=3, DOC2→GhostDoctor) and the
   boot's roster stages DOC1+DOC2 as two instances, so the scene renders both doctors.
   Data-fidelity bug only.

E. **The dedup/flag law (field_228C + attackingNpcIdx) is not modeled.** Sh1DmsSemSpawn
   (sh1_dms.c:898-899) carries no spawnFlags. In-corpus effect: none — the only
   enemy-class (charaId<=24) in-corpus spawns are KITCHEN1's Bloodsucker (flags 64 ≥
   1<<6 → activeSpawnFlags=None by law, spawn.c:43-51 — no dedup, no flag) and POOL1's
   Mumbler (flags 0 → None). REFUTED as an in-corpus visual bug; the out-of-corpus
   alley GreyChildren (flags 0/1/2) and the sewer-key scratchers (flags i/14) would need
   it if ever ported. Same for the npc-count gate (`npcFlagId`) and the 6-slot cap
   (the walk uses SH1_DMS_SEM_SLOTS=8 vs the engine's NPC_COUNT_MAX=6, sh1_dms.c:804).

F. **dmsReads extraction gap (the alias-variable read forms).** The F5 extractor only
   matches `Dms_CharacterTransformGet(&NPC_CHARA(n), ...)`. Four drivers read through
   pointer/alias variables and got NO dmsReads rows: CAFE (:477 `cybil0->`), CHRC
   (:512 `dahliaChara.`), HSPTL6 (:336 `lisaChara.`), CAFE2 (:751/:851/:1055
   `airScreamerChara.`) and AQSH1/AQRM (map4_s01_2.c:656/:1090 `cybilChara.`).
   Impact: none for the walk (the seeding skips npc < nSpawnFree; CAFE2's only
   consumer would be a seed with no SetState consumer), and rendering pairs by name
   through ANM_DMS_NAMES + sh1_chara_bind_dms. SUSPECTED data gap, no visual effect.

## 5. The Chara_Load sites (43) — coverage

- In-corpus drivers: every load site inside the 44 driver fns has a JSON row —
  GARAGE1 (:342 c0), PARK (:1966 fn0 c0, :2170 fn3 c0), AMUSE1 (:2475 c0), AMUSE2
  (:2825 c10 Flauros, :3017 c43 Dahlia + the fsimage), LOOKAR (:3304 c0), HSPTL2
  (:165 c1), HSPTL3 (:278 c0), CAFE (:177 c0 Cybil, :427 c48 AirScreamer), CHRC
  (:223 c0), LOCKER (:858 c2 Cat), POOL1 (:535/:536 c0), NURSE1 x6 (dual overlay),
  NURSE2 (none — correct), KITCHEN1 (:1479 c3), HIDDEN1 (:1824/:1825/:1827 + fsimage),
  HALLWAY (:2124/:2126 + fsimage), SIP (:249 c0 Cybil, :321 c11 Dahlia). HSPTL6 has
  NO load site in the decomp (Lisa persists from the previous room) — correct.
- The model presence question (§ENGINE-LAW-3): the PoC stages models at BOOT (the
  roster ∪ load-row law, sh1_main.c:5860-5942) not at the driver's step — for every
  in-corpus spawn the model is present when the spawn row fires (the spawn row's own
  chara is staged). Verified the walk's fire → `sh1_anm_chara_slot_spawn` re-arms the
  staged instances (sh1_anm.c:4529-4587).
- Out-of-corpus loads with no rows: the pier (:196), alley (:922/:968),
  func_800DB1F0 (:1799), func_800DBB34 (:908), func_800DEDA4's PuppetNurse x2
  (:2585/:2594 — the ambient Nowhere-school nurses), AQSH1/AQRM's pre-arm load
  (func_800D1FF0 :293, the "push the cabinet" event).

## 6. The despawn sites (57) — coverage

All 52 in-corpus `Chara_ModelCharaIdClear` sites have JSON charaClears rows with the
right (step, npc) — including HIDDEN1's four-slot clears at case 5 (:1936-1939) and
case 10 (:2037-2040), AMUSE2's case-29 clear (freeing the Flauros slot for Dahlia),
and the W160-F6/W174 ops: AMUSE1 step 12 npc1 `statusInc` (map6_s04_2.c:2554) and
POOL1 step 12 npc1 `statusDec` (map5_s02_2.c:606). The -1 (default) clear rows fire
in `sem_end` (sh1_dms.c:7374-7386) with the W159 live-instance despawn. Out-of-corpus
clears with no rows: func_800DBB34 x2, pier x2, func_800D6F24 (map4_s03, the
Twinfeeler mini-cutscene) x2, ambient WorldObjectsUpdate x3.

## 7. The DMS actor binding (dmsReads)

Verified per driver against every `Dms_CharacterTransformGet(&NPC_CHARA(n)...)` site:
AMUSE1 (MSB→0, ICU→1), AMUSE2/2B (ARSIA→0, DARIA→1, BFLAU→1), LOOKAR (ARSIA→0),
HALLWAY (ALESSA→0, DAHLIA→1), HIDDEN1 (KAU→0, DARIA→1, DOC1→2, DOC2→3), POOL1
(KAU→0, CLD4→1), SIP (SIBYL→0, DARIA→1), NURSE1 (LISA→0), NURSE2 (BLS→0),
HSPTL2/3/4/5 (DARIA/LISA→0), HSPTL6 (lisaChara — §4-F gap), HP1F03 (KAU→0),
GARAGE1 (KAU→0), DWSTWY (ARISA→0), LOCKER (CAT→0), PARK (MSB→0 x2), the map7_s03
finale family (SIBYL/DARIA/ARSIA/KAU/MAR/BAR + LITL/BOS). KITCHEN1 correctly has
none (the engine never queries an NPC track for the Bloodsucker).
The ambient pre-spawn class is covered by the slot-SEED law for AMUSE1 (NPC0 <- MSB =
MonsterCybil — the preceding PARK fight's live boss) and AMUSE2/2B/LOOKAR (NPC0 <- ARSIA
= Alessa, the preceding driver's spawn).

## 8. Runtime (bonus)

assets/sh1/ is downloading (ANIM/CHARA incomplete; `glbs_chara_full` is a broken
symlink to /tmp/w183_f34/glbs_chara). Static verification is the priority; the runtime
spawn-trace observation was not run (no chara GLBs to stage — every staged chara
would refuse). FOGPOC_STEPTRACE would print the spawn rows at
`[cutscene] step %d: Chara_Spawn %s (spawn.c:79-101 ...)` (sh1_dms.c:6843).

(draft — VERDICT follows at the end)
