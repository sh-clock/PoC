# W198-G REPORT — sh1_anm.c:2784-5550

Agent W198-G, zero-trust accuracy audit. decomp pinned at **ae9ba34f3** (verified: `git log -1` → "ae9ba34 Bodyprog: `#include` fixups"). PoC tree read-only; scratch `/tmp/w198-g/`.

## SCOPE (functions covered, counterparts verified)

Range 2784-5550 = the camera-target/cull law block, sh1_chara_tick (the per-tick driver), the
camera-runtime read APIs, sh1_chara_add + the CLI surface, the map/weapon ANM block loaders, the
player/NPC status & visibility & follow & playback-end surfaces, the timer_C6/transparency surfaces,
the npc re-bind + slot spawn/despawn/spawn-payload family, the spawn-bind, dumps, shutdown.
Overlap note for the orchestrator: **anm_npc_sfx_vol :2668 / anm_npc_sfx_gate :2693 sit at 2668-2779
(F's line range) but were assigned to G** (task item 3); audited here in full.
anm_inst_skin_write :2429-2570 is F's — only its call sites' contracts checked.

Counterparts opened and verified at the pinned revision: npc_main.c (Game_NpcUpdate :163-366,
Camera_Distance2dGet :513-523, spawn exec :120-161), game_sys_states.c (:100-189 order),
game_main.c:287-293 + :130-134 (g_DeltaTime law), fixed_point.h (Q12_MULT/PRECISE, Q12_SQUARE_PRECISE,
Q12_TO_Q6/Q12_TO_Q8), arithmetic.h:9 (SQUARE), chara.h (e_CharaId :69-132, NPC_COUNT_MAX :14,
CHARA_LAST_ENEMY_ID :19, Chara_AnimSet :259-268, timer_C6 :160), model.h (:109-118 flags,
:129-136 StatusKeyframeSet, :144-151 StatusSet, :157-160/:166-169 Inc/Dec), anim.h (:10-15 flags,
:20-23 playback states, :50-51/:58-59 status macros), anim.c (:31-69, :71-179, :181-221, :223-282),
chara_util.c (Chara_AnimStateSet :58-65, Chara_AnimPlaybackStateGet :87-215, Npc_SfxPlay :466-563),
sfx.c (Sfx_WithFlagsPlay :151-194, Sfx_DistanceAttenuatedVolumeGet :98-149, flag values in sfx.h),
player.c (:226-228, Player_ControlUnfreeze :295-320, AnimLock/Unlock :636-649,
PlaybackStateGet :651-683), player.h (:23-24 masks, PlayerFlag_SfxActive :47,
AnimFlagsSet/Clear :523-546), player_control.c (func_8007E8C0 :8193-8205,
GameFs_PlayerMapAnimLoad :8290-8304, GameFs_WeaponInfoUpdate :8306-8468, func_8007FC48 :8852-8886,
func_8007FB94 :8835-8849, Player_AnimGetSomething :8561-8564), weapon_anim_data.c (:12-17 @bug,
150 rows), spawn.c (Chara_Load :13-20, Chara_Spawn :35-126, Chara_ModelCharaIdClear :128-142),
chara_anim.c (Fs_CharaAnimDataAlloc/Update :160-229), load_screen.c :82-92, dms.c
(Dms_CharacterTransformGet :54-77, GetIdxByName :79-93, GetByIdx :95-123, CLAMP :316,
Dms_CameraTargetsGet :145-169), map.h s_UnkStruct3_Mo :397-405, fs_queue.h :22-39 (buffer addrs),
draw.c (TransparentSet :1034-1070, MaterialSet :1072-1079, CharaLoad :1124-1204,
ProcessLoad :1229-1248 ABR%4 :1238, CharaDraw/timer_C6 :1250-1292), world/draw.c (:325-344/:384-392
CloseRangeChunksInit), effects.h :18-23/:63-66, effects.c WorldEnv_MapPresetSet :220-267,
vc_util.c vcMakeHeroHeadPos :174-194, vc_main.c (:898-950 enemy scan, :1409-1410 mix law),
events_util.c :133-157, sharedFunc_800CDAA8_0_s02.h (:305-306, Unk134 :1130-1149), dahlia.c
(:42-44, :354-426), incubator.c func_800D3E18 :55-77, stalker.c :135-138, bloodsucker.c :120-123,
parasite.c :9-14, monster_cybil.c (:258-262, :316-324, Init :332-337), cat.c :16-26, creeper.c
(:24-31, :69), kaufmann.c :424-441, lisa.c :140/:209/:214, harry.h (:46, :81-100), map7_s03_3.c
(:5187-5241, :5409/:5415, :5447/:5453, :5913, :6007, :6055/:6057/:6071, :7143-7152, :8040-8140),
map7_s02_2.c (:1487-1561, :1822-1833, :2069-2074, :2122-2133, :2143-2165, :2231-2244, :2250-2256),
map7_s01_2.c (:233-237, :342-346, :413-417, :553-557), map6_s01_2.c (:403-407/:424-428/:488-492/
:523-527/:573-577/:588-592), map6_s04_2.c (:2123-2127, :2406-2410, :2572-2576, :2701-2706,
:3034-3038, :3219-3246), map5_s02_2.c (:534-538/:604-608/:834-838), map3_s00_2.c :456-460,
map5_s03_2.c :591-595, map0_s01_events.c (:425-429/:749-753), map1_s01.c :1011-1015,
map0_s00_2.c :226-229, map5_s01.c :1040-1052, header.c (map7_s03 :147-153), the map *_anim_info.c
tables (MAP0_S01/MAP2_S01/MAP5_S03/MAP7_S02 field_38 + HARRY_* tables), and the PoC's own generated
sh1_npc_anim_sfx.h / sh1_anm_map_infos.h / tools/cutscene_anim_status.json cross-checked against them.

## FINDINGS

**F1 [DOC] — the fc48 time-seed universal claim is contradicted by 12 unfired engine table rows
(latent only; every FIRED row matches).**
- PoC :4293-4296 (sh1_anm_player_set_status comment): "Every fc48 row is odd (the +1 active half) and
  HARRY_BASE_ANIM_INFOS[status].startKeyframeIdx is exactly field_38[i].time (checked over all 79 fc48
  rows in cutscene_anim_status.json), so the seed is the table row's start kf."
- PoC :4306-4310 seeds `ANM_Q12((float)ai->startKeyframeIdx)`.
- Engine law: func_8007FC48 (player_control.c:8878-8880): `extra->model.anim.time = Q12(g_MapOverlayHdr.field_38[i].time);` — the seed is the TABLE ROW's time field, not the anim-info row's start.
- Delta (recomputed from the decomp's own `g_MapHeaderTable_38` + `HARRY_*_ANIM_INFOS` tables and the
  PoC census's BIN dumps): MAP0_S01 rows 2-5 and MAP7_S02 rows 2-5 carry time 714/733/752/771 while
  the target rows (statuses 81/83/85/87) start at 718/737/758/777 (each = prev anim's end+1, 4-6 kf
  before the authored start); MAP5_S03 rows 3-6 carry 725/744/763/782 vs starts 729/748/769/788.
  Engine behavior on those rows: Anim_PlayOnce (anim.c:254-259) clamps up to start AND sets
  setNewAnimStatus on the first tick (one-tick hold at the start pose, alpha 0); the PoC's seed starts
  advancing one tick earlier.
- Reachability: **none today.** I enumerated every census `form:"fc48"` row actually fired by the 44
  cutscenes (75 rows; 74 resolve to an armed table row): **0 mismatches** — statuses 81/83/85/87 fire
  only in HSPTL2/HSPTL4/HSPTL5/HSPTL6/CHRC/HP1F03/SIP, whose own overlays' tables carry matching times.
  The mismatched rows (match values 210-213 etc.) are dead data in the engine's own tables.
- Also the count "79 fc48 rows" ≠ census's 75 fired rows / 356 total table rows — the provenance of
  "79" is unclear. Confidence: high (binary-derived census + decomp tables agree on the mismatches).

**F2 [SUSPECT] — sh1_chara_add's usedEmbedded failure path restores a FREED pointer; the comment's
stated intent is not what the code does.**
- PoC :3442-3447: `uint8_t *buf = c->anmRaw; c->anmRaw = NULL; if (!sh1_anm_load_buf(&c->anm, buf, c->anmRawSize, anmUse)) { c->anmRaw = buf;   /* restore for the shutdown free */ return -1; }`
- Law: sh1_anm_load_buf's OWN ownership law frees `buf` on every reject (PoC :177, :197, :206, :214,
  :237 — `free(buf); return 0;`). So the restored `c->anmRaw` is dangling; and the slot is never
  counted (`return g_anmCharaCount++` is at :3735 only on success), so sh1_chara_shutdown's loop
  (:5522 `for (i = 0; i < g_anmCharaCount; i++)`) never visits it — the restore is dead, and were the
  slot ever counted it would be a double-free.
- Reachability: an embedded `extras.chara.anm.anmRaw` that passes the skin parse but fails the ANM
  header checks (malformed embed). Reject-path only; no crash today. Confidence: high on the code
  facts; the practical risk is nil.

**F3 [SUSPECT] (cross-boundary, for the orchestrator — parse code is F's lines) — the skin parse's
late rejects leak the decoded `anmRaw` + `mapBytes[]` because the failed slot is never counted.**
- PoC :2204-2208 (bad inverseBindMatrices), :2272-2284 (no JOINTS_0), :2291-2309 (WEIGHTS_0 refusal),
  :2342-2348 (OOM): each frees `pos/nrm/jn/ibm` (the B2-F5 discipline, :2207) but leaves `c->anmRaw`
  (decoded at :2023-2038) and `c->mapBytes[]` (:2044-2074) allocated; sh1_chara_add returns -1 at
  :3383 and the slot is never counted → sh1_chara_shutdown never frees them. Same reject-only
  reachability as F2; same leak class the B2 wave swept two lines away. Not an engine-law divergence.

**F4 [DOC] — spawn.c:139 cite is off by two lines.**
- PoC :5389-5390: "Both are the single write `chara->model.charaId = Chara_None;` (spawn.c:139 /
  map7_s03_3.c:8089)". Decomp spawn.c: the write is at **:141** (`chara->model.charaId = Chara_None;`);
  :139 is the if-block's closing brace (the enemy CLEAR_FLAG is :138). The twin cite
  map7_s03_3.c:8089 is exact (`func_800E9490` :8087-8090).

**F5 [DOC] — player.h:523-538 cite range is truncated.**
- PoC :4441-4442: "Player_AnimLock/Unlock (player.c:636-649) via Player_AnimFlagsClear/Set
  (include/bodyprog/player/player.h:523-538)". Player_AnimFlagsSet is :523-533 ✓ but
  Player_AnimFlagsClear spans **:539-546** — the cite stops 8 lines short. player.c:636-649 ✓ exact.

**F6 [DOC] — "2x Chara_GhostDoctor" evidence window.**
- PoC :1747-1748 (ANM_DMS_NAMES comment): "HIDDEN1 loads Chara_Dahlia + Chara_Kaufmann + 2x
  Chara_GhostDoctor (map7_s02_2.c:1824-1828, the DOC1/DOC2 DMS names :2071-2072)". The cited window
  :1824-1828 contains ONE `Chara_Load(0, Chara_GhostDoctor, ...)` (:1824); the second ghost-doctor
  instance is the second **spawn** at :1833 (`Chara_Spawn(Chara_GhostDoctor, 1, ...)`, :1832-1833).
  Substance correct (two live ghost doctors; DOC1/DOC2 :2071-2072 exact); the window alone doesn't
  carry the "2x" evidence.

**F7 [DOC] — monster_cybil "Init zeroes the seed" cites the dispatch, not the zeroing.**
- PoC :5297 (ANM_SPAWN_SEEDS comment): "MonsterCybil: Init zeroes the seed (monster_cybil.c:316-322)".
  :316-322 is the `MonsterCybilControl_None → MonsterCybil_Init` dispatch; the zeroing is
  MonsterCybil_Init **:332-337** (`monsterCybil->model.stateStep = 0;` :336). The companion cite
  ":259-263" for func_800D87B0's `Model_AnimStatusSet(&monsterCybil->model, 9, false)` (:258-262) is
  within the block ✓.

**F8 [DOC] — "anim.c:85" points at a local declaration.**
- PoC :1349-1351 (sh1_anm_alias_stage comment): "the ANM's own boneCount drives the engine's bone loop
  (anim.c:85)". The boneCount read is anim.c:**93** (`boneCount = anmHdr->boneCount;`); :85 is the
  `s8* frame1RotationData;` declaration inside Anim_BonesUpdate (the function span :71-179 is right).

**F9 [SUSPECT]/info — the only raw double→int cast on a runtime quantity in my range (prior
"raw-cast class" re-verification).**
- PoC :3010: `int32_t vCount = (int32_t)(dt * 15780.0 + 0.5);   /* H_BLANKS_PER_SECOND */`.
  `dt` is the caller's frame delta (a double); NaN or |dt| > ~136,000 s would be UB at the cast
  before the :3011 clamp to 1052. It feeds dtQ12 (clamped arithmetic), **not an array index or an
  allocation**. The engine's vCount comes from `MIN(GsGetVcount(), 1052)` (game_main.c:287) —
  hardware-bounded. Otherwise the raw-cast class is **CLEAN** in 2784-5550: the remaining
  float→int casts (:3107-3111 spawn TRS, :3791-3796 CLI TRS, :5225-5228, :5366) convert bounded
  mapdata/CLI floats into Q12 positions, never indices/sizes; I also verified the spawnRotDeg
  q3_12→degrees→q3_12 round trip is bit-exact for all 4096 angles (float32, /tmp/w198-g probe).
- The stale-cite prior flag at :2287/:2292: on current main those lines are the WEIGHTS_0 comment and
  `AccView wv;` — **no decomp cites there at all**; the rot does NOT extend into my range (every cite
  I opened in 2784-5550 resolved, modulo F4-F8).

**F10 [DOC]-note — the W159 comment overstates the engine's skip.**
- PoC :3063-3067: "the despawned NPC runs NO charaUpdateFunc, so its ANM does not advance and its DMS
  transform is not re-read." Engine letter: the driver's DMS feed (updateWorldObjects,
  game_sys_states.c:139) runs BEFORE Game_NpcUpdate (:183) and writes NPC positions with **no
  charaId gate** — a despawned slot's position IS re-written each tick; only the charaUpdateFunc
  (:356) and the draw (:362-364) are skipped. Unobservable either way (nothing reads the position of
  a Chara_None slot; the re-spawn bzeros it, func_800E9444/spawn.c:93). The PoC's freeze is
  observationally equivalent; the comment's "not re-read" describes the PoC, not the engine.

**F11 [DOC]-note — dead ternary in anm_playback_state_of.**
- PoC :4732-4733: `int32_t dur = info->hasVariableDuration ? info->duration : info->duration; /* the constant twin */`
  Both arms identical — the hasVariableDuration distinction (engine Anim_DurationGet anim.c:213-221:
  constant vs `duration.variableFunc(model)`) is a deliberate no-op since the PoC carries no variable-
  duration hook. No PlayOnce row anywhere in the armed tables has hasVariableDuration=1 (only the
  player's PlayLoop walk/run rows do), so the PlayOnce-only consumer is unaffected. Code smell only.

**F12 [DOC]-note — two engine-letter nuances in the cull block, both documented or harmless.**
(a) PoC :3128 gates the cull on `cullId >= 2 && cullId <= 24`; the engine's letter is
`charaId <= CHARA_LAST_ENEMY_ID (24)` + the None(0)/Padlock(44) skip (npc_main.c:256-263) — i.e. id 1
(Chara_Harry) would pass the engine's letter if an NPC slot ever carried it; it never does
(PLAYER_CHARA() = g_SysWork.playerWork.player, chara.h:27 — a separate record; verified). The PoC
comment :2802-2803's "ids 2..24" is the practical class, slightly stronger than the letter.
(b) The PoC's despawn does not model Chara_ModelCharaIdClear's enemy-bookkeeping side effect
(`CLEAR_FLAG(g_SysWork.field_228C, chara->attackingNpcIdx)`, spawn.c:136-139) — it only feeds the
engine's enemy spawn-dedup, which the PoC does not model at all. No render/anim consequence.

## VERIFIED-EXACT LEDGER

1. **sh_cull_player_dist2_m2 :2893-2900** — engine npc_main.c:237-238 (`posXShift6 = Q12_TO_Q6(PLAYER_CHARA().position.vx)` etc.) + :266-267 (`Q12_SQUARE_PRECISE(Q12_TO_Q6(npc.vx) - posXShift6) + ...`): shift EACH operand >>6 then subtract, square via (s64)x*x>>12, sum — operand order, shift order, signedness all identical (Q12_TO_Q6 = `>> (12-6)` fixed_point.h:391-392; FP_SQUARE_PRECISE = FP_MULTIPLY_PRECISE(x,x,12) = `(s32)(((s64)a*(s64)b)>>12)` :95-96/:143-144). Returns u32 exactly as the engine's `u32 curDistToNpc`.
2. **sh_cull_camera_dist2_m2 :2905-2912** — engine Camera_Distance2dGet npc_main.c:513-523: subtract FIRST (`Q12_TO_Q6(camPos.vx - pos->vx)`), then the precise square — the mirror order of the player form, operand order cam−npc kept. Exact.
3. **SH_CULL_SQUARE15/24/40 = 225/576/1600** — SQUARE(x)=x*x (arithmetic.h:9); 15²=225, 24²=576, 40²=1600. Exact.
4. **sh_cull_npc_enemy :2916-2989** — engine npc_main.c:323-344 verbatim structure: unload `curDistToNpc > ((!isLowVisInterior && health < Q12(0)) ? SQUARE(24) : SQUARE(40))` → Chara_None (the W159 despawn carrier) + the slot leaves the loop (caller `continue` = npc_main.c:331); health := 0 justified by func_800E9444's bzero (map7_s03_3.c:8080) — the SQUARE(24) dead-arm can never fire for a cutscene actor, matching the engine for health=0; HIDE/SHOW: flashlight-allowed → player-dist > 225 clears Visible else sets (npc_main.c:335/:338/:343), else Camera_Distance2dGet > 225 (npc_main.c:336). The no-camera no-op (cut==NULL) is documented (:2870-2875) — the engine always has a camera. Both model halves written (the port's one-model/two-half convention, documented).
5. **Enemy class + player exclusion** — engine `curNpc->model.charaId <= CHARA_LAST_ENEMY_ID` with None/Padlock skip; CHARA_LAST_ENEMY_ID = Chara_MonsterCybil = 24 (chara.h:19/:99); the PoC's `sh1_anm_row_chara_id` identity-row law + `!c->isPlayer` exclusion; PLAYER_CHARA() is g_SysWork.playerWork.player (chara.h:27), never an npc record. ANM_CHARA_IDS :1816-1833 matches e_CharaId 1..43 row-for-row (chara.h:69-125).
6. **Cull placement/order** — game_sys_states.c: state func :119 → updateWorldObjects (DMS TRS) :139 → vcMoveAndSetCamera :151 → player draw gate :173-179 → Game_NpcUpdate :183; the PoC's tick places the TRS read (1) → cull (1b) → sfx gate → playback (2) → skin write (3) in that order; the driver's one-shot Visible rows run in the state func before the cull — the cull has the last word for enemy slots, exactly as documented :2840-2849.
7. **sh1_chara_tick dt law :3008-3013** — engine game_main.c:287-293 + :130-134: vCount = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN 1052); g_DeltaTime = Q12_MULT(vCount, H_BLANKS_Q12_TO_SEC_SCALE 1063); Q12_MULT = ((a*b)>>12) (fixed_point.h:85-86/:177-178). PoC: vCount from dt×15780 (+0.5, H_BLANKS_PER_SECOND=15780 game_main.c:130), clamp 1052, `(vCount*1063)>>12`. 526×1063>>12 = 136 per 1/30 tick ✓. dt=0 → dtQ12=0 → the anim still advances its pose update (creeper.c:24-31 discipline: control dt-gated, AnimUpdate unconditional — verified).
8. **isLowVisInterior :3040-3045** — engine npc_main.c:269-275: Interior && (One|TwoActiveChunks); the mapLink field mapping is the W181-S5 seam (sh1_mapdata.c), contract-consistent.
9. **Flashlight gate :3053-3058** — engine effects.h:65-66 `g_SysWork.worldEnv.current.params.flags & WorldEnvFlag_FlashlightAllowed` (bit 1<<1, effects.h:20); WorldEnv_MapPresetSet effects.c:220-267 is the map-default law the room-GLB fallback mirrors. Live-read-then-preset-fallback contract consistent.
10. **DMS TRS per tick :3071-3103** — dms_character_transform_get_by_idx(pos, rot, idx, timerQ12, hdr) = Dms_CharacterTransformGetByIdx(dms.c:95-123) argument-for-argument (pos Q19.12, rot q3_12, idx, time, hdr); the `timerQ12 >= 0` gate = the drivers' `if (g_Cutscene_Timer >= Q12(0.0f))` (map0_s00_2.c:226-229 verbatim, Map_CutsceneObjectsUpdate map7_s03_3.c:5189); UFO3 shift map5_s01.c:1044 (`position.vx -= Q12(20.0f)` right after the HERO read, camera twins :1048-1049) — the PoC's `posQ12[0] += sh1_dms_actor_shift_x(cut)` matches the camera side's `+= semCamShiftXQ12` (sh1_dms.c:10655-10657), sign carried in the semantic value; hero-rot offset map7_s02_2.c:2255 (`rotation.vy += Q12_ANGLE(16.88f)`) + LOOKAR twin map6_s04_2.c:3404 (+22.5°) — `+=` on the fresh sample, `& 0xFFF` wrap = the GTE's effective mod-4096; both accessors self-gate on timer<0.
11. **charaSpawn fallback :3104-3112** — engine npc_main.c:147-151: vx/vz from the spawn, vy = Collision_SurfaceGet floor, `rotation.vy = Q8_TO_Q12(rotationY)` (<<4); the PoC's meters→Q12 ×4096 and deg→q3_12 ×(4096/360) round-trips verified bit-exact.
12. **NPC playback :3155-3233** — Anim_InfoGet law (anim.c:181-203): status indexes the chara's own table; the PoC resolves the identity row's table (alias rows included), guards status past the table loudly (the W113 terminator discipline — the engine would read its map-table overflow, unmodeled and documented), the synthetic PlayLoop range only for the table-less class (documented substitution), the player two-pass only for the player (player_control.c:1248-1262 is the player's own split). Anim_CharaUpdate = playbackFunc call (anim.c:210) via anm_playback_exec.
13. **sh1_chara_inst_list :3273-3287** — engine vc_main.c:898-950: the scan walks ONLY g_SysWork.npcs (NPC_COUNT_MAX 6, chara.h:14) and gates charaId 2..24; the PoC excludes the player instance and reports the identity row's charaId. Contract exact.
14. **sh1_anm_player_bone_world :3297-3308** — engine vcMakeHeroHeadPos (vc_util.c:174-194) reads `g_SysWork.playerBoneCoords[HarryBone_Head]` via Vw_CoordHierarchyMatrixCompute; HarryBone_Head = 2 (harry.h:83). The composed-worlds persistence (W103-B) supplies R Q12 + t Q8 engine-frame.
15. **sh1_anm_player_anim_status :3315** / **sh1_anm_player_pos :3340** — vc_main.c:1410 passes `PLAYER_CHARA().model.anim.status` (the lower/chara half) ✓; WorldGfx_CloseRangeChunksInit reads `player->position` (world/draw.c:327-342) and `player->rotation.vy` for the fog-off projPos (:384-392) — the PoC supplies posQ12/rotQ312[1] per the documented cadence (Game_NpcUpdate :183 → CloseRangeChunksInit :185).
16. **sh1_chara_add :3358-3736** — the ANM precedence (explicit > GLB anmRaw > CHARA_FILE_INFOS file > bind pose) is the PoC's own GLB-first law (documented); boneCount compat gate; the W188 boot default status 52 = sharedFunc_800CDAA8_0_s02.h:305-306 `Model_AnimStatusSet(&player->model, HarryAnim_Idle, false)` = ANIM_STATUS(26,false)=52 (the standing blend that lands on the idle loop at kf 503 — row 52 verified in the armed table); load_screen.c:84-90 sets flags/time only (no status) — "the engine NEVER sets WalkForward at boot" verified; the Creeper seed 94 = creeper.c:69 `Chara_AnimSet(creeper, ANIM_STATUS(CreeperAnim_Idle, true), 94)`; the table-armed NPC zeroed spawn state (status 0, time 0, kf 0) = the bzero'd s_SubCharacter; Chara_AnimSet (chara.h:259-268) = status + time Q12(kf) + keyframeIdx — the PoC's instance seeding :3608-3616 matches; instance flags 3 = Unlocked|Visible (player_control.c:8108-8109 class); the W112 realloc rebind of every live instance after each merge; the sanity + bind-invariant audit block (PoC seam, restores the engine init state).
17. **sh1_anm_player_map_assign :3918-3968** — the FS_BUFFER_4 partial-overwrite law: the engine re-reads into the same buffer; only the bytes read are overwritten, the tail remains (NURSE1's HBM7_SLS 32,768 B = exactly 210 kf → global 676..885, while MAP7_S01's rows for statuses 101/103 address kfs 954-978 — served from the retained HB_M7S01 bytes; only the 678-732 range is re-authored — verified against map7_s01_anim_info.c + map7_s01_2.c:235 `Fs_QueueStartRead(FILE_ANIM_HBM7_SLS_ANM, FS_BUFFER_4)`). The composite (keep prevLen, overlay new bytes, extent = max) reproduces the buffer byte-for-byte for every authored range.
18. **sh1_anm_player_map_load :3995-4035** — engine GameFs_PlayerMapAnimLoad (player_control.c:8290-8304): re-read only when `mapAnimIdx != mapIdx` OR the map is one of HB_M6S04/HB_M7S01/HB_M7S02 (the force-reload quirk :8295-8297) — the PoC's sameMap check + sh1_anm_map_anm_force_reload exact. The GLB form's unconditional assign is idempotent (same bytes) — no delta vs the engine's skip.
19. **sh1_anm_player_weapon_assign/load_glb :4121-4234** — GameFs_WeaponInfoUpdate (player_control.c:8306-8468): the switch's relAnimInfoIdx per weapon (Hammer 10/SteelPipe 20 shared case :8340-8357, Hammer checked first :8345), the 20-row copy `for (i = 56; i < 76; i++) HARRY_BASE_ANIM_INFOS[i] = HARRY_WEAPON_ANIM_INFOS[(i-56)+relAnimInfoIdx]` (:8409-8412, quoted verbatim in the PoC), the HyperBlaster @bug (weapon_anim_data.c:15, 150-row table — the PoC's SH1_ANM_WEAPON_ROWS_MAX 150 + the loud stop at the table end), the NO_VALUE early return (:8319-8321), the Fs_QueueStartRead(FILE_ANIM_HB_WEP*_ANM, FS_BUFFER_12) sites (:8427-8464). **The region arithmetic recomputed against the real staged HB_BASE.ANM: dataOffset 404, kfDataSize 156, kfCount 568; FS_BUFFER_12(0x801201B4) − FS_BUFFER_0(0x8010A600) − 404 = 88608 = 568×156 → weapon kf base 568 ✓; FS_BUFFER_4(0x80124384) − FS_BUFFER_12 = 16848 = 108×156 → region end kf 676 ✓** (ANM_WEP_KF_BASE/END exact).
20. **sh1_anm_player_map_clip_served :4246-4277** — `idx = status >> 1` = ANIM_STATUS_IDX_GET (anim.h:58-59) ✓; trace-only seam.
21. **sh1_anm_player_set_status :4299-4322** — the fc48 law (func_8007FC48 player_control.c:8852-8886): status = field_38[i].status+1 (odd, active half), time = Q12(field_38[i].time); the seed applies only to odd map statuses; the even fb94 form (func_8007FB94 :8835-8849) writes status only — the PoC keeps the status-only law for even statuses ✓. Seed value audit → F1 (fired rows exact).
22. **Visible gates :4340-4389** — Model_AnimFlagsSet/Clear (model.h:109-118: `|=` / `&= ~`); the player draw gate game_sys_states.c:173-179, the NPC gate npc_main.c:362-365; the anim machine's own `Unlocked || Visible` test (anim.c:267/:332/:387/:451) means clearing Visible does not freeze the skeleton — the PoC's note verified. The vbase slice lookup mirrors sh1_anm_item_timer_c6.
23. **sh1_anm_player_idle_pose :4392-4404** — Player_ControlUnfreeze(true) player.c:312-319 verbatim: status ANIM_STATUS(HarryAnim_Idle,true)=53, keyframeIdx 503, time Q12(503), alpha Q12(1.0) on BOTH models (chara + extra = lower + upper). Exact.
24. **sh1_anm_player_anim_clock_q12 :4424-4439** — map7_s02_2.c:1487/:1489/:1512/:1551/:1561: `g_Cutscene_Timer = PLAYER_CHARA().model.anim.time - Q12(Player_AnimGetSomething())`; Player_AnimGetSomething (player_control.c:8561-8564) = `HARRY_BASE_ANIM_INFOS[status].startKeyframeIdx`; the active bit `status & 1` (:1487). The PoC mirrors both outputs exactly.
25. **sh1_anm_player_set_unlocked :4451-4463** — Player_AnimLock/Unlock (player.c:636-649) via Player_AnimFlagsSet/Clear writing BOTH models (player.h:523-546); Event CharaAnimCmd_AnimLock/Unlock dispatch (events_util.c:135-155). Both halves written ✓.
26. **sh1_anm_player_follow :4468-4486** — PlayerState_Unk134 (sharedFunc_800CDAA8_0_s02.h:1130-1149): gated on `status & 1`, `time = Q12(harryMapAnimInfos[status-76].startKeyframeIdx) + npcs[0].model.anim.time - Q12(261.0f)` on both models, keyframeIdx = FP_FROM(time,12). The PoC's `(start - npcStartKf)*4096 + npcTime` is the identical arithmetic; the unified armed table equals harryMapAnimInfos[status-76] for map statuses (the func_8007E8C0 copy law :8202-8205, verified). npcStartKf = the engine's 261 constant supplied by the caller.
27. **sh1_anm_npc_set_status :4520-4584** — Model_AnimStatusSet (model.h:144-151, status-only) vs Model_AnimStatusKeyframeSet (model.h:129-136, + time Q12(start) + keyframeIdx = start) — the PoC's two-form split (seed only when the row's startKeyframeIdx != NO_VALUE) is the engine's own two-macro split; the stateStep==0 gate is per-SetState-row one-shot in both (Chara_AnimStateSet resets stateStep, chara_util.c:64). Name-keyed alias-row resolution is the documented RC-5 seam.
28. **sh1_anm_npc_set_control_state :4604-4623** — Chara_AnimStateSet chara_util.c:58-65 verbatim (the five writes; the controlState write :63); the PoC stages the controlState word unconditionally per row — the engine writes the whole word per SetState row.
29. **status increment/decrement :4632-4707** — ModelAnim_StatusIncrement/Decrement (model.h:157-160/:166-169) = raw `anim->status++/--`, no time/kf seed — the PoC writes ONLY the status ✓; the past-the-table refusal is the documented W160-F6/W174 divergence (the engine would wrap u8 and read its map table — anim.c:196-200 — unmodeled). Corpus: exactly one decrement site (POOL1 case 12, map5_s02_2.c:606 `ModelAnim_StatusDecrement(&NPC_CHARA(1).model.anim)` — verified at :606 exact).
30. **anm_playback_state_of :4725-4745 + the two playback_end getters** — Chara_AnimPlaybackStateGet (chara_util.c:87-215): PlayOnce → End iff kf==end (duration>0) else End iff kf==start; BlendLinear → Blend(-2); other → Invalid(-1) (chara_util.c:214 — the engine never returns Active for a loop; the PoC's old-0 fix note verified). Player_AnimPlaybackStateGet (player.c:651-683) reads the LOWER model and indexes harryMapAnimInfos[status-76] — the PoC's unified armed table is row-identical for map statuses; e_AnimPlaybackState values -2/-1/0/1 (anim.h:20-23) ✓.
31. **timer_C6 family :4773-4795** — chara.h:160 `q3_12 timer_C6`; the draw dim law draw.c:1250-1292: `if (timer != 0) ... Q12_MULT_PRECISE(Q12(1.0f) - timer, worldTintColor.r) << 5 ...` — "the chara dims to (1-timer)*the tint while timer != 0" ✓; LAST5's NPC4 ramp map7_s03_3.c:7147-7150 (`timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f)`, clamp Q12(1.0f)) verified at those exact lines.
32. **Transparency family :4811-4892** — WorldGfx_CharaModelTransparentSet (draw.c:1034-1070): Lm_TransparentPrimSet + the all-256 CLUT STP rewrite (`data[i] |= 1 << 15` / `&= SHRT_MAX`), keyed on the REGISTERED MODEL (`registeredCharaModels[charaId]`, draw.c:1043) — the PoC keys the AnmChara registry entry, every instance renders through it ✓; WorldGfx_CharaModelMaterialSet (draw.c:1072-1079) the ABR write; the load-time `materialBlendMode % 4` (draw.c:1238) ✓; WorldGfx_CharaLoad's registeredCharaModels registration (draw.c:1124-1204) ✓.
33. **sh1_anm_npc_rebind :4946-5080** — Chara_Load (spawn.c:13-20) registers the model and never writes an NPC slot (verified); the live NPC renders its own charaId to the end (npc_main.c:364); the NURSE1→NURSE2 BloodyLisa load chain (map7_s01_2.c:344 Chara_Load(1, Chara_BloodyLisa) → :415 Chara_Spawn) verified at those lines; the W112 sceneVerts re-point after every merge; the old-slice retirement (vcount 0) is the PoC's append-only merge law; the same-host Ending* identity re-point carries the same zeroed spawn state (func_800E9444 map7_s03_3.c:8078-8085) and the current-ANM-set re-point with Anim_BonesInit (chara_anim.c:226 `Anim_BonesInit(animFile, localBoneCoords)` verified inside Fs_CharaAnimDataUpdate).
34. **slot_spawn family :5127-5235** — func_800E9260/func_800E9444 (map7_s03_3.c:5913/:6007, :8078-8085), the case-4/5 model-swap form (:8052-8068), the SetState rows (:6055/:6071), the incubator controller (incubator.c:55-77: Control_1→anim 2 inactive, _2→anim 3 active+kf seed, _3→anim 1), charaUpdateFuncs (map7_s03/header.c:147-153 — Incubator_Update at id 36, Dahlia at 30/31, verified). The W170 despawn-undo = Chara_Spawn's unconditional `model.charaId = charaId` + `flags |= AnimFlag_Visible` (spawn.c:95/:117-121) and func_800E9444's pair (:8082-8084). The bzero words (controlState 0, SfxActive latch 0) applied on both revival paths.
35. **spawn_pending/place :5308-5386** — the absent-until-spawned law (Game_NpcUpdate's None skip npc_main.c:256-260); Chara_Spawn's five writes (spawn.c:108 stateStep, :111/:114 vx/vz, :112-113 the floor, :115 rotY, :117-119 Visible — all at the cited lines); ANM_SPAWN_SEEDS verified row-by-row: Stalker family stateStep 17 → StalkerControl_13 + ANIM_STATUS(StalkerAnim_14,true) kf 176 (stalker.c:135-138), Bloodsucker 17 → controlState 1 + ANIM_STATUS(7,true) kf 81 (bloodsucker.c:120-123), Parasite any-state → ANIM_STATUS(1,true) kf 0 (parasite.c:9-14), MonsterCybil → Model_AnimStatusSet(9,false) status-only (monster_cybil.c:258-262, Init zeroes stateStep :336-337), Cat → ANIM_STATUS(CatAnim_IdleToJump=3,true) kf 7 (cat.c:16-26). The hasPos=0 class (NURSE2's non-literal args, map7_s01_2.c:555) keeps the standing TRS ✓.
36. **despawn family :5397-5450** — Chara_ModelCharaIdClear (spawn.c:128-142, the write :141) / func_800E9490 (map7_s03_3.c:8087-8090); the Game_NpcUpdate skip + WorldGfx_CharaDraw's None return (draw.c:1256-1259).
37. **sh1_chara_bind_spawns :5457-5486** — the spawn exec npc_main.c:145-152 (one actor per live slot; the PoC's 1:1 instance bind in table order); the floor datum seam (g_mapdataPlaneY / sh1x_floor_at_engine) documented.
38. **anm_npc_sfx_vol :2668-2691 + the generated table** — Npc_SfxPlay's per-map switch (chara_util.c:474-550) transcribed exactly: 1620/1621/1631/1632@MAP6_S04 Q8(0.25)=64, 1622/1638@MAP6_S04 192, 1492@MAP3_S00|MAP5_S02|MAP5_S03 255 + SfxFlag_NoDistAtten(=1<<1=2, sfx.h), 1594 128, 1639@MAP3_S04|MAP4_S04|MAP7_S00 64, 1368-1370@MAP0_S01|MAP4_S01 64, 1488/1496@MAP2_S01|MAP3_S06 64, the MAP6_S01 double block, 1539/1674/1675@MAP7_S03 Q8(1/8)=32, 1622@MAP7_S03 192; the default arm Q8(0.5f)=128/SfxFlag_None (:548-550) = K_NPC_SFX_VOL_DEFAULT ✓.
39. **anm_npc_sfx_gate :2693-2779** — Npc_SfxPlay (chara_util.c:466-563) verbatim structure: status match :468, `keyframeIdx >= keyframe` :470, the `!(flags & PlayerFlag_SfxActive)` latch :472 (1<<13, player.h:47), the volume arm, the latch set :552, the else latch clear :558; one call per chara per frame (the controller's second switch holds one site per controlState — dahlia.c:354-426, arms :368-377/:382-402/:415-425 all verified); the branchKind/branchArm table models the if/else arms (`keyframeIdx < K`, `mapIdx == MAP2_S01`); the gate placement (after the TRS read, before the playback) = the engine's ControlUpdate-before-AnimUpdate order (dahlia.c:42-44) — the keyframeIdx tested is the previous tick's, the position this tick's; the fire = Sfx_WithFlagsPlay(sfxId, &chara->position, vol, flags) (sfx.c:151-154) with the listener law (vwGetViewPosition camera + PLAYER_CHARA position, sfx.c:107-108) carried by the PoC's (source, player, camera) triple in meters (Q12/4096.0 — unit-consistent with the declared double interface); the no-overlay skip for guarded rows is the documented no-false-positives law.
40. **Dumps + shutdown :5489-5550** — PoC audit seams; the atexit idempotence, the ownership frees (anm/map/wep bufs via sh1_anm_free, anmRaw handoff law, alias parses, mapBytes, skin arrays) internally consistent.
41. **Cross-boundary call sites into F's functions** — anm_bones_init/anm_bones_init_glb/anm_inst_skin_write/anm_playback_exec/anm_player_two_pass/anm_info_get/anm_chara_dump_row/sh1_anm_vert_dump_rows/sh1_anm_npc_table/sh1_anm_load_buf/sh1_anm_free/sh1_anm_map_table_arm/sh1_anm_weapon_find/sh1_anm_weapon_table_arm/sh1_anm_chara_find/sh1_anm_row_*: argument order, units (Q12/Q8/q3_12/dtQ12) and frames all match F's definitions as consumed; dms_character_transform_get_by_idx matches Dms_CharacterTransformGetByIdx argument-for-argument.

## METHOD NOTES

- decomp at the pinned rev; PoC read-only. Probes in /tmp/w198-g (none needed beyond in-place python recomputations: the weapon-region arithmetic vs the real staged input/anim/HB_BASE.ANM; the q3_12 degree round-trip over all 4096 angles; the fc48 fired-vs-table cross-check over tools/cutscene_anim_status.json × the decomp's *_anim_info.c tables).
- The fc48 audit (F1) required decoding s_UnkStruct3_Mo (map.h:397-405): the engine's `status+1` write lands on the u8 status (the table's first s16 packs the even/odd pair — e.g. 0x5150 → low byte 0x50+1 = 81), and `time` is the row's own seed kf. The decomp's own comment ("TODO: 40 of what?") and the odd first-field packing make this the one place where the decomp's reconstruction is visibly raw; the PoC census (BIN-derived) agrees with the decomp tables on the values.
- Prior-flag re-verification: (a) raw-cast class — CLEAN in 2784-5550 (F9; no unguarded double→int cast feeds an index or an allocation); (b) stale cites :2287/:2292 — those lines now carry no decomp cites (comment text + `AccView wv;`); the rot does not extend into my range; the marginal cites found are F4-F8.
- Findings by class: **0 [BUG-port], 9 [DOC] (F1, F4, F5, F6, F7, F8, F10, F11, F12), 3 [SUSPECT]
  (F2, F3, F9)**. No engine-law divergence with reachable behavioral impact was found in
  2784-5550. The one data-level discrepancy (F1) is confined to engine table rows no shipped
  cutscene fires.
