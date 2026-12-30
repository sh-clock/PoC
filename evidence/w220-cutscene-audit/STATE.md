# W220 SESSION STATE — the cutscene display path deep audit (2026-12-31)

**Read this FIRST on resume.** The sandbox is volatile; everything durable
lives on this branch (`w220-worklog-record`) and in WORKLOG.md (same branch).

## 1. WHAT THIS SESSION DID (honest)

- Rebuilt the environment from scratch (sandbox was wiped): cloned PoC
  (main @ c911861, v33.392), decomp, swanstation; `make` builds clean
  (fog_poc 2.0 MB).
- Extracted the full cutscene→driver→room map from tools/cutscene_audio_table.json
  (44 cutscenes — see §5 for the full table).
- Started the asset re-stage from the owner's CDN (`https://cdn.storage-index.workers.dev/?dir=/sh1`):
  ANIM/BG partially downloaded at cutoff. **THE URL LAW**: listing pages
  work with plain curl; DOWNLOADS need a User-Agent header (Python urllib
  gets 403 without one). The working script is committed beside this file:
  `evidence/w220-cutscene-audit/download_sh1_assets.py` (runs with `-I`).
- Ran the standing gates: `w208_hallway_test` 23 PASS / 2 SKIP,
  `w187_hallway_ghostchild` ALL PASS — **but both E2E render probes SKIP
  (no staged chara GLBs / room GLBs)** — this is exactly the "green unit
  gates, broken render" gap behind the owner's complaints.
- Launched the 4-agent zero-trust audit wave (§3). **AT CUTOFF ALL FOUR WERE
  STILL RUNNING — NO REPORTS LANDED. NOTHING WAS FIXED, NO PRs OPENED.**
  The wave must be RE-RUN next session using the briefs in §3.
- Primary (self) audit progress on HALLWAY transparency — findings in §4.

## 2. THE OWNER'S MANDATE (verbatim classes, non-exhaustive per owner)

1. Missing blood, glass, fire VFX in specific cutscenes
2. Missing sound effects from enemies
3. Missing enemies that spawn within cutscenes
4. Sped-up cutscenes — voices skip ahead / bug out
5. Incorrect (lack of) culling of models — particularly the LAST cutscenes
6. Incorrect animations — HERO playing default walking
7. Missing or overlapping background music
8. Lack of transparency — HALLWAY cutscene

ASSUME ALL CURRENT CODE IS INCORRECT. Audit decomp line-by-line, verbatim.
One PR per issue, DRAFT-labeled, primary agent merges. NEVER force push.
Check existing open PRs first: **#1162 (sfxPos dynamic), #1131 (player timer
NO_VALUE), #1130 (BGM crossfade 4-tick), #1129 (handMin in-tick), #1125
(clock gate), #1004/#1005/#1006 (stale W195 drafts — likely superseded).**

## 3. THE AUDIT WAVE (RE-RUN THESE — briefs condensed)

Target reports: `evidence/w220-cutscene-audit/{vfx,enemy-sfx-spawn,voice-timing,hero-anm}.md`
Repos: PoC=/home/z/.../draft-652f7cd3-30b8-468b-8590-d0c00135fbd8/PoC (NEVER
modify during audit), decomp=.../decomp, swanstation=.../swanstation.
Give each agent: CUTSCENE_LOADER_DESIGN.md + docs/cutscene_map/A1-A6 +
tools/cutscene_audio_table.json as UNVERIFIED context. Zero trust, no false
positives, quote both sides, cite decomp file:line.

- **AGENT A — VFX rows**: every decomp cutscene-driver site firing
  blood/glass/fire/smoke/acid/drool/elast effects (grep the 52 driver fns,
  e.g. func_800E3244 in map6_s04_2.c; CAFE2 glass, POOL1 bar fight known);
  port side: sh1_dms.c walk + sh1_blood/glass/fire.c trigger rows; classify
  VERBATIM/DIVERGED/MISSING/DEAD-ROW (row present but consumer missing).
- **AGENT B — enemy SFX + spawns**: every cutscene driver SdVoKeyOn from
  enemy sources + every spawn/model-load (func_800E9260/E9444/E9498 family,
  NPC_CHARA, MonsterIncubator); mark #1162-covered items separately; port:
  sh1_audio.c dispatch chain end-to-end (DEAD-ROW = table row never dispatched).
- **AGENT C — voice/page timing** (the "sped up" bug): page-duration =
  XA-length law (~J0 timer, map_msg.c), XA stream clock rate (VBlank
  audioLength+32, 75 sectors/s), audioCmds[] next-line-on-page-finish,
  msg-gate blocking (events_util.c Event_DisplayMapMsgWithAudio),
  Event_CutsceneTimerAdvance (rate/clamp/autoAdvance per step), swanstation
  cdrom.cpp/spu.cpp cross-check. Port: sh1_audio.c XA section + sh1_mapmsg.c
  + sh1_dms.c timer. Check #1131/#1129 coverage first.
- **AGENT D — HERO/NPC animations**: the 4 engine ANM sources (per-map kf≥676
  HB_M* block player_control.c:8290-8304; weapon kf 568..675; per-chara
  variants chara_file_infos.c; finale animFileIdx rewrite map7_s03_3.c:8106-
  8117). The design doc claims RC-1..RC-5 LANDED yet the owner still sees
  default walking — verify END-TO-END (driver row → sh1_anm.c status decode
  → ANM range → GLB animations[] → runtime pose). Cutscenes to trace at
  minimum: OPEN, CAFE2, HALLWAY, KITCHEN1, POOL1, NURSE1, LAST12+LAST5.
- **NOT YET ASSIGNED (next waves)**: culling (LAST cutscenes — port has
  W80-a2 item-level far pre-cull in sh1_render.c:910-960, needs audit vs
  engine WorldMap_Draw subchunk law map.c:1348-1446 + func_80045534/
  func_80057090 OT-bucket law); BGM overlap (bgm_crossfade, #1130);
  HALLWAY transparency E2E render verify; the 44-cutscene census walk
  (w215_census_walk_test.py + gen_room_census.py).

## 4. PRIMARY (SELF) AUDIT FINDINGS — HALLWAY transparency (unverified E2E)

Engine law found (decomp):
- `WorldGfx_CharaModelTransparentSet(charaId, bool)` draw.c:1034-1070:
  rewrites ALL 256 CLUT entries (`data[i] |= 1<<15` true / `&= SHRT_MAX`
  false) via StoreImage/LoadImage on the model's 16×16 CLUT rect +
  `Lm_TransparentPrimSet` (every prim's isTransparent bit → GPU ABE).
- HALLWAY driver func_800DF21C (map7_s02_2.c:2093-2258): case 0 loads
  GhostChildAlessa (NPC0) + Dahlia (NPC1); case 10 ramps BOTH NPCs'
  `timer_C6 += g_DeltaTime*0.25` to Q12(1.0) then StateStepReset;
  per-tick DMS transforms for HERO/ALESSA/DAHLIA/LIGHT/L_INT tracks;
  PLAYER rotation.vy += Q12_ANGLE(16.88f); lightIntensity Q12(0.8f).
- `WorldGfx_CharaDraw` (draw.c:1250-1292) consumes timer_C6: dims chara
  lighting to (1-timer)*worldTintColor while timer != 0 — the ghost
  fade-out law.
- **The ghost's visual transparency is NOT a TransparentSet call in
  HALLWAY** — it's the file-shipped TAR.ILM STP-baked class (467/467 prims
  AB-flagged per the port's W179 note) + the timer_C6 dim. The port HAS:
  sh1_anm_chara_transparent_set (sh1_anm.c:5441), timerC6 surface
  (sh1_anm.c:5397-5460 + sh1_render.c:628-660), charaStp/charaAbr pass
  select (sh1_water.c:5869-5875, sh1_sh1x_ot.c:378-380). **UNVERIFIED
  END-TO-END: the E2E render probe (w208 D4 / w187 C) SKIPS for missing
  staged GLBs. Next session: stage glbs_chara + room GLBs, render
  HALLWAY frames, VLM-compare against the museum/retail references.**

## 5. CUTSCENE→DRIVER MAP (from tools/cutscene_audio_table.json)

AMUSE1 MAP6_S04 func_800E3244 APU0002 | AMUSE2(A2B) MAP6_S04 func_800E3EF4
APUFFFF | AQRM MAP4_S01 func_800D2F74(+800D3420) ER0401 | AQSH1 MAP4_S01
func_800D2408 ER0401 | CAFE MAP0_S01 MapEvent_CafeCutscene THR0006 | CAFE2
MAP0_S01 MapEvent_AirScreamerIntro THR0006 | CHRC MAP2_S01 func_800CED88
ER0000 | DRIVR@7S1 MAP7_S01 func_800DAE00 / @7S2 func_800E0CB4 ERFEFC |
DWSTWY MAP3_S02 func_800D0608 HU0303 | ENDAA MAP7_S03 func_800E787C(=1)
ER02FC | ENDAB func_800E787C(=0,17-30) ER03FD | ENDBA func_800E86BC(=1)
ER02FC | ENDBB func_800E86BC(=0,4-7) ER03FD | ENDC func_800E8D20 ER03FD |
GARAGE1 MAP5_S03 func_800D1AF8 ER0200 | HALLWAY MAP7_S02 func_800DF21C
ER02FD | HIDDEN1 MAP7_S02 func_800DE1FC ER03FE | HP1F03 MAP3_S00
func_800D0CF8 HP0202 | HSPTL2 MAP3_S06 func_800D0C14 HP0202 | HSPTL3
MAP3_S04 func_800D2668 HU0103 | HSPTL4 MAP4_S04 func_800D1910 HU0103 |
HSPTL5 MAP4_S04 func_800D23E4 HU0103 | HSPTL6 MAP7_S00 func_800D0B64
ER00FC | KITCHEN1 MAP7_S02 func_800DD2D4 ER00FE | LAST12 MAP7_S03
func_800E3390(+800E3F30/800E4714) ER03FD | LAST3 func_800E514C | LAST4
func_800E62CC | LAST5 func_800E70F0(+800E7380) ER03FD | LOCKER MAP1_S01
func_800D87C0 SCFE00 | LOOKAR MAP6_S04 func_800E558C APUFFFF | NURSE1@7S1
func_800D725C ERFBFC / @7S2 func_800DA248 | NURSE2@7S1 func_800D7A60 /
@7S2 func_800DAA4C ER04FD | OPEN MAP0_S00 MapEvent_CutsceneOpening
THRFF03 | PARK MAP6_S04 func_800E1D50 APU0002 | POOL1 MAP5_S02
MapEvent_KaufmannBarFight ER0300 | RSU MAP6_S00 func_800EB11C RSUFF05 |
SIP MAP6_S01 func_800D13D8 ERFF01 | SQSU MAP4_S01 func_800D4410 ER0001 |
UFO1 MAP1_S03 func_800DCDDC SUFFFF | UFO2 MAP4_S05 func_800D6BC0 SPU03FF |
UFO3 MAP5_S01 func_800EC42C RSRFCFF | UFO4 MAP6_S01 func_800D2658 ERFF01 |
UFO5 MAP6_S02 func_800CFC34 RSU01FF.

DMS files staged in PoC/input/anim/ (44). The 44-driver/52-fn census lives
in docs/cutscene_map/A1_driver_states.md.

## 6. RESUME RECIPE

1. Reclone PoC/decomp/swanstation if sandbox wiped; `make` in PoC.
2. Re-fetch origin/main; check open PRs (avoid duplicates, §2 list).
3. Run downloads: `python3 -I <this dir>/download_sh1_assets.py ANIM CHARA
   SND XA 1ST MISC TIM BG` (User-Agent law in §1).
4. Build chara GLBs: `python3 tools/ilm2gltf.py --all-chara <assetroot>
   --outdir glbs_chara` (ILM+TIM+ANM dirs); room GLBs via ipd2gltf.py
   (corpus_recipe.md).
5. RE-RUN the §3 audit wave (4 agents) + the unassigned blocks.
6. Verification wave → targeted fix agents → DRAFT PRs (one per issue,
   decomp cites, never force push) → label OPEN for the primary agent.
7. Update WORKLOG.md on this branch; push.

## 7. HONEST STATUS AT CUTOFF

- **Implemented: NOTHING.** No fixes, no PRs, no merged changes this session.
- The audit wave (4 agents) was launched but did NOT complete before the
  step budget hit; their reports were not written. Re-run per §3.
- Asset staging incomplete (ANIM/BG partial; CHARA/SND/XA/TIM not started).
- E2E render verification NOT performed (no staged GLBs) — the standing
  unit gates pass, which is NOT evidence the renders are correct.
- The cutscene accuracy verdict requested by the owner will be delivered
  after the audit + E2E waves land; per CUTSCENE_LOADER_DESIGN §6 the
  long-tail gaps already documented include FMV STR (out of scope), the
  live KDT interpreter (item 14), and the pvol_10 product gap (W219 ledger).
