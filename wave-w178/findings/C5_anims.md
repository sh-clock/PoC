# C5 — HERO/NPC CUTSCENE ANIMATION RESOLUTION AUDIT (W178)

Section C5 of 9, zero-trust audit wave. Scope: HERO + NPC animation resolution in cutscenes
(the "HERO plays default walk" symptom). Research/audit only — no code modified.

Repos:
- PORT: /home/z/my-project/repos/PoC (branch main)
- GT (THE LAW): /home/z/my-project/repos/silent-hill-decomp

Status: IN PROGRESS (incremental writing; decomp-first method).

---

## 1. GROUND TRUTH: THE ENGINE'S ANIMATION-SOURCE LAW

Four sources of Harry (HERO) skeletal animation in the original engine:

### 1.1 Per-map Harry ANM block (kf >= 676)
- `GameFs_PlayerMapAnimLoad` (GT src/bodyprog/player/player_control.c:8290-8304):
  loads `FILE_ANIM_HB_M0S00_ANM + mapIdx` into FS_BUFFER_4 whenever the map changes
  (or map is M6S04/M7S01/M7S02 which force reload). Per-map files HB_M0S00..HB_M7S03.
- The per-map anim-info tables live in each map dir, e.g.
  GT src/maps/map1_s00/map1_s00_anim_info.c:5-6 — rows with kf 676..677 etc.
- Resolution: `Anim_InfoGet` (GT src/bodyprog/chara/anim.c:181-203):
  if `mapAnimInfos != NULL && animStatus >= mapAnimStatusStart` then the anim info is taken
  from the MAP table (indexed `animStatus - mapAnimStatusStart`), else from
  `baseAnimInfos[animStatus]`. **This is the law that makes high status values (>= map
  block start) resolve to per-map cutscene anims; a port that resolves them from the base
  table (or falls back to a default) reproduces exactly the reported symptom.**

### 1.2 Weapon block (kf 568..675)
- `GameFs_WeaponInfoUpdate` (GT player_control.c:8306-8468):
  - rewrites `HARRY_BASE_ANIM_INFOS[56..75]` (20 rows) from
    `HARRY_WEAPON_ANIM_INFOS[(i-56)+relAnimInfoIdx]` (player_control.c:8409-8412)
  - rewrites 10 entries `D_800C44F0[i] = D_800294F4[i + relKeyframeIdx]` (8414-8417)
  - loads per-weapon ANM files (FILE_ANIM_HB_WEP1/2/3/4/6/8/9/51/52/53) into FS_BUFFER_12
    (8424-8466). relAnimInfoIdx/relKeyframeIdx per weapon at 8323-8407 (e.g. Handgun 78/39,
    Shotgun 114/57, HyperBlaster 132/66, KitchenKnife 30/15, Axe 0/0, SteelPipe 20/10,
    Hammer 10/5, Chainsaw 50/25, RockDrill 64/32, Katana 40/20).

### 1.3 Per-chara variant ANMs (SBL2/DA2/KAU2)
- GT src/main/file_info.c (chara_file_infos) — TO VERIFY in detail below.

### 1.4 Finale runtime animFileIdx rewrite (map7_s03)
- GT src/maps/map7_s03/... 8106-8117 + func_800E94C0/94F4 — TO VERIFY below.

## 2. GROUND TRUTH: PLAYBACK CORE (GT src/bodyprog/chara/anim.c)

- `Anim_CharaUpdate` (anim.c:205-211): gets animInfo via Anim_InfoGet, calls
  `animInfo->playbackFunc`.
- Playback funcs: `Anim_PlayOnce` (:223-282), `Anim_PlayLoop` (:284-341),
  `Anim_BlendLinear` (:343-400), `Anim_BlendEaseOut` (:402-458).
- Playback-end detection (PlayOnce): when `newTime >= endTime` (endTime = endKeyframeIdx),
  time clamps to end and `model->anim.status = animInfo->linkStatus` (anim.c:277-281).
  Also when newTime <= startTime clamps and links (early-exit path, anim.c:254-259).
- PlayLoop never sets a new status — loops within [startKeyframeIdx, endKeyframeIdx+1).
- BlendLinear advances `alpha`; when alpha >= 1.0 keyframeIdx = endKeyframeIdx and status =
  linkStatus (anim.c:377-384).
- Timestep gated by `AnimFlag_Unlocked`; `Anim_TimestepGet` (anim.c:17-29): 0 if locked.

(Further sections pending — Event_CharaAnimCmdExecute, map BIN .data status tables,
fallback law, awaitAnim; then port line-by-line comparison.)
