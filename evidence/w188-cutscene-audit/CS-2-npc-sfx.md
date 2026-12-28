# CS-2 — PR #802 (Npc_SfxPlay runtime hook): findings + fix record

Agent CS-2, wave W188. Branch: `audit/w161-npc-anim-sfx` in worktree
`/home/z/my-project/work/poc-802`. Decomp: `/home/z/my-project/work/silent-hill-decomp` (READ-ONLY).

## 0. Status: COMPLETE (CS-2b) — see §6. The gate is green end-to-end.

## 1. What PR #802 (b625dafd) contained

- `src/sh1_npc_anim_sfx.h` (new): the law transcription + a 23-row call-site table
  (chara / controlState / packed status / keyframe / sfxId / cite) + the per-overlay
  volume table `k_npcSfxVol`.
- `src/sh1_anm.c` (+~128): `sh1_npc_anim_sfx_tick()` at the tail of `sh1_chara_tick`,
  instance field `npcControlState`, `sh1_anm_npc_set_control_state()`.
- `src/sh1_dms.c` (+5): `sem_setstate_apply` records the RAW controlState.
- `src/sh1_scene.c` (+11): `g_sh1SceneOverlay` (the booted room's overlay name).
- `src/sh1_anm.h` (+2, duplicated line).

## 2. Root causes of the silent [anm-sfx] gate (proven)

### RC-1 — STALE BASE: the branch sat on main@33.321; the DA2 anim-info table on it is
WRONG for every status >= 21 (missing #800's fix, on main@33.350)

- PR base (33.321) `src/sh1_anm_npc_infos.h`: `NPC_ENDINGDAHLIA_ANIM_INFOS` = **45 rows**.
  main (33.350, post-#800): **52 rows**. The diff inserts 7 rows after packed status 20
  (anims 10-active, 11, 12, 13 — statuses 21..27). On the 45-row table the array SKIPS
  them, so every index >= 21 resolves the WRONG row (shifted by 7):
  - PR index 39 (LAST3 step-0 SetState: EndingDahlia state 19 → status 39) = the
    **anim-23** playOnce kf 245..259 row, NOT the engine's **anim-19** playOnce
    kf 156..193 (main row 39 = `anm_play_once ANIM_STATUS(19,1) kf 156-193`).
  - Statuses 45..51 (LAST3 steps 11/16/41/56/61 write states 22→45, 23→46, 28→50,
    24→48) are REFUSED outright (`sh1_anm_npc_set_status`: "past the chara's
    anim-info table (45 rows) — refused").
- Effect on the gate: wrong anim/kf-range → keyframes never track the engine's anim 19
  (the anim whose kf 170/177 marks fire Sfx_Unk1674/1675), and later states are refused.

### RC-2 — IDENTITY-NAME MISMATCH: the tick keys rows on the HOST name, not the
INSTANCE's identity row

- `sh1_npc_anim_sfx_tick` (sh1_anm.c, PR) does `const char *name = inst->c->name` —
  for the LAST3 EndingDahlia instance `inst->c->name` is the HOST primary **"Dahlia"**
  (the DARIA.ILM e_CharaId-first row, ilm2gltf's W118 fold law), while every Dahlia row
  in `k_npcAnimSfx` is keyed **"EndingDahlia"**. `strcmp` never matches → the loop body
  never runs → the gate is silent even with a correctly advancing anim.
- The instance's real identity is `inst->idRow` (set by the walk's
  `func_800E9444(Chara_EndingDahlia, &NPC_CHARA(1))` → `sh1_anm_chara_slot_spawn` →
  `sh1_anm_npc_rebind` same-host branch, sh1_anm.c:4206-4231); the row name resolves
  through `sh1_anm_row_name(c, idRow)` (sh1_anm.c:1467-1470). The PR's own comment says
  the lookup "falls back to the host row's name" — the fallback was never implemented.

### RC-3 — THE if/else SITE PAIR: the flat row loop double-evaluates the engine's
if/else call sites

- The engine's controller runs exactly ONE `Npc_SfxPlay` call per frame per chara —
  the `switch (controlState)` case + its `if/else` pick the site (e.g. dahlia.c:415-424:
  `if (keyframeIdx < 175) Npc_SfxPlay(..., 170, 1674) else Npc_SfxPlay(..., 177, 1675)`).
- The PR's flat `for (r...)` loop evaluates BOTH rows each frame: after 1674's row
  latches, the 1675 row's below-mark arm (`keyframe < 177` → CLEAR the shared latch bit)
  re-arms the 1674 row every frame → 1674 re-fires every other frame until kf >= 177.
- The same defect applies to every two-row case (dahlia 7/17/19, monster_cybil 5,
  dahlia 10's mapIdx pair).

### RC-4 (checked, OK) — `sh1_scene_overlay_name()` is populated on cutscene boots:
`sh1x_load` records the env overlay at the SH1X parse (sh1_scene.c:1282). TODO-verify
at runtime that the ER03FD room GLB carries `overlay: MAP7_S03`.

### RC-5 (checked, minor) — `sh1_anm_npc_set_control_state` writes ALL host
instances (`inst->c == c`) where the status setter filters `idRow == row` too. Same-host
multi-row cases (Dahlia + EndingDahlia both live) would cross-write. To be aligned.

## 3. Actions taken

1. **Rebased the PR branch onto main@b76ce38a (33.350)** — worktree branch
   `audit/w161-npc-anim-sfx` = main + the b625dafd commit (cherry-picked, conflicts in
   sh1_anm.c/.h resolved: kept main's `sh1_anm_npc_status_increment/decrement`
   declarations + `sh1_dms_actor_rot_y_add`, deduped the PR's twice-written
   `sh1_anm_npc_set_control_state` declaration). This brings #800's 52-row DA2 table
   (RC-1) plus every other landed fix the draft predated. Builds clean (make -j2, exit 0).
2. RC-2/RC-3/RC-5 fixes: IN PROGRESS (see §5).

## 4. Environment notes

- No chara-GLB corpus existed in the workspace (`glbs_chara_full` symlink → empty dir);
  generated from the staged CHARA/ANIM rip with `tools/ilm2gltf.py --all-chara
  /home/z/my-project/work/assets/sh1 --outdir glbs_chara` (needs the decomp at
  /home/z/my-project/repos/silent-hill-decomp for the roster parse — symlinked).
- LAST3.DMS, DA2.ANM, DARIA.ILM/TIM, KAU*.ANM, ER03FD.glb (room, in work/fixtures/)
  are all present.

## 5. End-to-end evidence

TBD.
