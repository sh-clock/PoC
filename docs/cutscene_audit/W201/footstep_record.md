# W201/FOOTSTEP — the Npc_FootstepSoundPlay family: the W197 WIP, finished + audited

Branch: `w201-footstep` (rebased onto main d3408a52 = v33.368; the WIP
commit 4594b38c preserved verbatim, the audit fixes + the gate on top).
The dead W197 agent's preserved WIP was verified line-by-line against
the live decomp (`ae9ba34` at /home/z/my-project/repos/silent-hill-decomp,
read LIVE in this session — never from the W197 worklog text).

## 1. THE ENGINE LAW, re-derived live (every cite re-read)

### 1.1 The gate — `Npc_FootstepSoundPlay`, src/maps/common/chara_util.c:425-464

NOTE: the W197 worklog claimed the file at `src/chara/chara_util.c` —
the actual decomp path is `src/maps/common/chara_util.c` (same line
span 425-464; the claim's path was wrong, the law was right).

Verbatim structure (re-read live):

- `:430` `chara->model.anim.status != animStatus` → `return false` —
  **NO latch clear** (the latches ride the marks only).
- `:435-447` the **kf1** mark FIRST: `keyframeIdx >= keyframeIdx1` and
  `!(npc.flags & (1 << 4))` → the fire + `flags |= 1 << 4` + return
  true; `else` (kf < kf1) → `flags &= ~(1 << 4)`.
- `:449-461` the **kf0** mark SECOND: `keyframeIdx >= keyframeIdx0` and
  `!(npc.flags & (1 << 5))` → the fire + `flags |= 1 << 5` + return
  true; `else` (kf < kf0) → `flags &= ~(1 << 5)`.
- The fire, both sites: `Sfx_WithPitchPlay(sfxId, &chara->position,
  Q8(0.5f), pitch)` — **the FIXED volume Q8(0.5f) = 128** (no
  per-overlay switch — unlike the Npc_SfxPlay twin's switch at
  chara_util.c:474-550).
- The latch bits: `PlayerFlag_Unk4 = 1 << 4`, `PlayerFlag_Unk5 = 1 << 5`
  (include/bodyprog/player/player.h:38-39 — NOT the Npc_SfxPlay
  family's `PlayerFlag_SfxActive = 1 << 13` at player.h:47).
- `ANIM_STATUS(animIdx, isActive) = ((animIdx << 1) | (isActive ? 1
  : 0))` (include/bodyprog/chara/anim.h:50-51) — every site in this
  family gates the ACTIVE row (`true`).

### 1.2 The fire chain

- `Sfx_WithPitchPlay` — src/bodyprog/sound/sfx.c:206-238: the stereo
  balance pick (`g_GameWork.config.soundType ? 0 : Vc_StereoBalanceGet
  (pos)` :212-219), the Q8 clamp (:222-229),
  `Sfx_DistanceAttenuatedVolumeGet(pos, vol)` (:231 — the 2^-x dual
  distance attenuation, sfx.c:98-149), the second clamp (:232-235),
  then `Sd_SfxWithPitchPlay(sfxId, balance, ~volCpy, pitch)` (:237).
- `Sd_SfxWithPitchPlay` — src/bodyprog/sound/sd_call.c:594-651:
  - `:600-603` `sfxId == Sfx_Base` reject (Sfx_Base = 1280,
    include/bodyprog/sound/sfx_ids.h:7);
  - `:605` `audioIdx = sfxId - Sfx_Base` (= the -1280);
  - `:606` `typeIdx = vabProgIdx >> 8`; `:607` `progIdx = vabProgIdx
    & 0xFF` (**0xFF — not 0x7F**; see defect #3);
  - `:608` `toneIdx = the DIRECT audioVabIdx` (no tone-walk);
  - `:609` `noteIdx = noteIdx + (s8)((pitch * 5) / 127)`;
  - `:611-618` the fine: `pitch > 0 ? ABS(pitch*5) % 127 : 127 -
    (ABS(pitch*5) % 127)`;
  - `:620` `volMin = gSDVolConfig.volumeSe + volumeMin` — volumeSe =
    `Q7_CLAMPED(1.0f)` = 127 (sd_call.c:284/:300; Q7_CLAMPED(1.0) =
    min(127, 128) = 127);
  - `:622` `volumeLeft = volMin - ((volMin * vol) / 255)`;
  - `:624` `Sd_SharedVolSet(L, R, volumeLeft)` — L = R (sd_call.c:385-389);
  - `:627-637` the stereo balance, `Q7_MULT(vol, ABS(balance))` /
    `Q7_MULT(vol, balance)` — `Q7_MULT(a,b) = (a*b) >> 7`
    (include/bodyprog/math/fixed_point.h:85-86 + :168);
  - `:640-647` the `Q7(0.0f)` clamps;
  - `:649-650` `Sd_SeVolumeGet(L/R)` = `Q7_MULT(x,
    gSDVolConfig.globalVolumeSe)` with globalVolumeSe = `Q7(1.0f)-1`
    = 127 (sd_call.c:315) → the port's `(vol * 127) >> 7`;
  - `SdUtKeyOn` (src/bodyprog/libsd/smf_snd.c:1539-1581) — the 2-pass
    voice allocation (pass 1 the first SPU_OFF voice, pass 2 the first
    driver-free `stat_16 == 0`), then `SdUtKeyOnV` (:1371-1512):
    `:1392` `tone >= 0x10 || prog >= 0x80 || note >= 0x80 → -1`;
    `:1411` the DIRECT index `vag_atr[(prog * 16) + tone]`; `:1413`
    `vag == 0 → -1`; `:1418` the min/max note re-gate; `:1428-1441` the
    VAG address law (the size table at `vh + (ps << 9) + 0x820`);
    `:1512` `Note2Pitch(note, fine, center, shift)`.
  - The vh size form: `0xA20 + (sd_vab_h->ps * 0x200)`
    (smf_snd.c:558/:624/:680).
  - The VAB info table: `s_VabInfo g_Vab_InfoTable[420]`
    (src/bodyprog/sound/sd_dat.c:815; the struct at
    include/bodyprog/sound/sd_call.h:252-259 — audioVabIdx/vabProgIdx
    (TYPE_AND_PROG_SFX = (type<<8)+prog, sd_call.h:78-79)/noteIdx/
    volumeMin). The 7 family ids' rows re-read live and == the port's
    `SH1_VAB_INFO` (1311→tone 7 BaseAudio/prog 0 note 5 volMin 0;
    1332→5/0/1/5/-60; 1353→2/2/0/5/-60; 1489→7/2/1/85/-70; 1529→15/2/0/
    105/-80; 1606→1/2/0/35/-50; 1607→2/2/0/95/-50).

### 1.3 The sfx/pitch args — `Player_FootstepSfxGet`, player_control.c:8932-9087

Called by the controller at its EVERY update (cheryl.c:181,
alessa.c:182, dahlia.c:347, lisa.c:231, kaufmann.c:331,
bloody_lisa.c:105, monster_cybil.c:650 with the LITERAL floorType `11`
= `FloorType_11` metal, include/bodyprog/formats/ipd.h:37):

- `:8934-9012` the floorType switch — `FloorType_Default/1/7 →
  Sfx_FootstepConcrete` (:9006-9011), `FloorType_6/10/11 →
  Sfx_FootstepMetal` (:8985-8989);
- `:9014-9070` the mapIdx override switch (MAP6_S02 rooms 20/21,
  MAP4_S03 + MAP6_S00, MAP6_S01 room 18, MAP6_S04 → metal);
- `:9072-9086` the pitch groups — `FloorType_5/6/10/11 →
  Rng_GenerateInt(-4, 3) / Rng_GenerateInt(56, 71)`, default →
  `Rng_GenerateInt(-16, 15) / Rng_GenerateInt(32, 95)`;
  `Rng_GenerateInt(lo, hi) = (rand % (hi-lo+1)) + lo` — INCLUSIVE
  (include/main/rng.h:62-63); the kernel LCG: `Rng_Rand32 = seed*1664525
  + 1013904223`, `Rng_Rand16 = Rand32 >> 17` (src/main/rng.c:5-18).
- The sfx enum ids (include/bodyprog/sound/sfx_ids.h): FootstepConcrete
  = 1311 (:40), FootstepMetal = 1332 (:62), CherylFootstep = 1353
  (:82), Unk1489 (:210), Unk1529 (:238), Unk1606 (:306), Unk1607 (:307).
- The per-controller overrides (all re-read live): cybil.c:376-378
  `#if defined(MAP6_S01) sfx = Sfx_Unk1607`; dahlia.c:348-352
  `#if defined(MAP6_S01) sfxId = Sfx_Unk1606 #else sfxId =
  Sfx_Unk1489`; lisa.c:232 `sfxId = Sfx_Unk1529` (unconditional);
  cheryl.c:191/:195 the site's own `Sfx_CherylFootstep` arg.

### 1.4 The liveness law (the no-false-positives gate)

The site fires only when the chara's anim status EQUALS the site's
animStatus arg. During a cutscene the status is written ONLY by the
SAME controller's FIRST switch — the `controlState →
Model_AnimStatusSet/KeyframeSet(animIdx, isActive)` one-shot at
`stateStep == 0` (include/bodyprog/chara/model.h:129-151: the macro
sets `status = ANIM_STATUS(animIdx, isActive)` and `stateStep++`;
Chara_AnimStateSet itself writes ONLY controlState/stateStep,
chara_util.c:58-66). Most first-switch cases write the INACTIVE row
(`false`) while the footstep sites gate the ACTIVE row (`true`) —
that status is then off-by-one FOREVER: the ONLY other status writers
are `ModelAnim_StatusIncrement/Decrement`, used by AMUSE1
(map6_s04_2.c:2554) and POOL1 (map5_s02_2.c:606) ONLY (verified by a
full-tree grep — plus monster_cybil.c's own direct `anim.status =`
writes, which all sit in the `field_EC/field_EE` AI switches of the
chase/boss functions, NOT the cutscene ControlUpdate path).

## 2. MY census (independently re-derived; the W197 table matched 74/74)

74 call sites / 8 controllers (every call re-read live; the W197
worklog's "the nurse cutscene SFX rides puppet_nurse.c:37-45" claim
verified as the WithFlags family — `PuppetNurse_SfxPlay` at
puppet_nurse.c:37-45 — NOT a footstep site; puppet_nurse.c carries
ZERO Npc_FootstepSoundPlay calls):

- alessa.c: 187, 195, 199, 203, 210, 214, 224, 228, 233 (9 — ALL
  engine-dead: first switch writes WalkForward/WFTS/SFC/SLR as
  INACTIVE :122/:146/:151/:166)
- bloody_lisa.c: 112, 116, 120 (3 — dead: BloodyLisaAnim_Walk INACTIVE
  :99)
- cheryl.c: 191, 195 (2 — dead: WalkForward/RunForward INACTIVE
  :130/:137; the sites sit in the `g_Player_DisableControl` cutscene
  arm :186-198 — moot for the port, the rows are dead anyway)
- cybil.c: 383, 387, 391, 395, 403, 410, 414, 418, 423, 427, 431,
  437, 441, 445, 458, 462, 466, 473, 477, 483 (20 — LIVE: :383 under
  MAP0_S01 only (the `#if MAP0_S01 → KeyframeSet(CybilAnim_3, true)`
  arm :129-133), :403 (Ctrl_6 → Anim_7 ACTIVE :219), :458/:462/:466/
  :473/:477 (Ctrl_25 → Anim_22 ACTIVE :342), :483 (Ctrl_28 → Anim_25
  ACTIVE :362); the rest dead — INACTIVE writes :110/:132/:154/:170/
  :186/:201/:263/:268/:273/:278/:288/:293/:298/:303)
- dahlia.c: 357, 361, 365, 407, 411 (5 — LIVE: :365 under the
  `#if MAP3_S06||MAP6_S01||MAP6_S04||MAP7_S02||MAP7_S03 → Anim_7 TRUE`
  arm :181-185; :407/:411 the WILDCARD rows (`dahlia->model.anim.
  status` passed as the status arg — always-equal, live wherever
  Ctrl_14's case compiles); :357/:361 dead (Anim_2/Anim_4 INACTIVE
  :158/:176))
- kaufmann.c: 336, 340, 348, 352, 356, 366, 370, 377, 381, 388, 392,
  399, 403 (13 — LIVE: :340 (Ctrl_6 → Anim_4 TRUE :156), :399/:403
  (Ctrl_22 → Anim_19 TRUE :317); the rest dead — INACTIVE writes
  :113/:132/:170/:178/:186/:201/:222/:230/:238/:248/:256/:262)
- lisa.c: 237, 243, 247, 251, 259, 263, 270, 274, 278, 283, 290,
  296, 300, 304, 311, 315, 319, 326, 330, 334 (20 — LIVE: :259/:263
  (Ctrl_12 → Anim_9 TRUE :186), :283 (Ctrl_11 → Anim_8 TRUE :181),
  :311/:315/:319 (Ctrl_17 → Anim_14 TRUE :209), :326/:330/:334
  (Ctrl_18 → Anim_15 TRUE :214); the rest dead — INACTIVE writes
  :123/:144/:166/:191/:200/:204/:219)
- monster_cybil.c: 655 (LIVE: Ctrl_9's first-switch write is
  `Model_AnimStatusKeyframeSet(monsterCybil->model, 20, true, ...)` at
  :583 → status 41, the site gates literal 41) and 689 (the
  `field_EC == 1` gameplay chase gate :687 — NO cutscene driver ever
  writes field_EC (only the EventFlag_445 branch at :528-537 and the
  chase code's own switches) — control -1, NEVER fires in the port)

**24 live rows** — the union over the overlays each controller
compiles in (the `Included in:` comments, re-read: lisa MAP3_S04/
MAP4_S04/MAP7_S00/MAP7_S01/MAP7_S02; alessa MAP3_S02/MAP6_S02/MAP6_S04/
MAP7_S03; dahlia MAP2_S01/MAP3_S06/MAP6_S01/MAP6_S04/MAP7_S02/MAP7_S03;
cybil MAP0_S01/MAP4_S01/MAP6_S01/MAP7_S03; kaufmann MAP3_S00/MAP5_S02/
MAP5_S03/MAP7_S02/MAP7_S03; cheryl MAP0_S00; bloody_lisa MAP7_S01/
MAP7_S02/MAP7_S03; monster_cybil MAP6_S04 — the map #include scan).

The twin expansion (the charaUpdateFuncs union, positional index ==
CharaId, map7_s03/header.c:147-153 re-read live; CharaId enum chara.h:
67-117: Cybil 26/EndingCybil 27, Dahlia 30/EndingDahlia 31, Kaufmann
38/EndingKaufmann 39): the generated header carries 112 rows = 74
base + 20 EndingCybil + 5 EndingDahlia + 13 EndingKaufmann.

The branch windows (the controller's own if/elif/else chains on the
SAME keyframeIdx the gate reads — kf in [kfLo, kfHi)) all re-derived
by hand and == the table (e.g. alessa.c:190-216's nested chain →
[-inf,61), [61,82), [82,90), [90,112), [112,+inf); cybil.c:453-479's
two-level chain → [-inf,31), [31,47), [47,64), [64,82), [82,+inf)).

## 3. THE WIP AUDIT — defects found and fixed

The W197 WIP's DATA was verified CORRECT (the 74 rows, the windows,
the liveness, the twins — all match my independent census; the regen
was already idempotent in-session). The defects were in the
plumbing/comments — all fixed on this branch:

1. **The generator's default decomp path was dead** —
   `tools/gen_npc_footstep.py` defaulted to
   `/home/z/my-project/repos/decomp` (the dead W197 session's path;
   the current canonical is /home/z/my-project/repos/silent-hill-decomp
   per FLEET_CONVENTIONS). The committed tools/npc_footstep.json
   carried the stale absolute path in its `decomp` field, so the regen
   was NOT byte-identical across sessions (proven live: the first
   regen diffed on exactly that field). FIXED: the default + the
   docstring; regenerated (the json's field now the canonical path;
   all 74 rows untouched).
2. **tools/npc_anim_sfx.json's `decomp` field** — the WIP had flipped
   it from `shdecomp` to `decomp` (both dead paths). FIXED by
   REGENERATING via `tools/gen_npc_anim_sfx.py` with the canonical
   path (never hand-edited): the diff vs the WIP state is exactly the
   one `decomp` line; the header + all 23 sites byte-identical (proof
   the W197 agent never hand-edited the rows).
3. **`sfx_pitch_keyon_dispatch` used `progType & 0x7F`** — the decomp
   law at sd_call.c:607 is `& 0xFF`. Inert on the real table (no
   g_Vab_InfoTable row carries a prog byte >= 0x80 — max prog is 4;
   verified live) but NOT verbatim: with 0x7F a hypothetical prog>=128
   row would MASK and play a wrong tone where the engine's
   SdUtKeyOnV rejects (prog >= 0x80 → -1, smf_snd.c:1392). FIXED to
   `& 0xFF`. NOTE (out of scope, disclosed): the W187-era
   `sfx_keyon_dispatch` at src/sh1_audio.c:2105 carries the same
   0x7F form citing sd_call.c:424 (`& 0xFF` there too) — same
   inert divergence, untouched on this branch (ONE ISSUE PER BRANCH;
   the coordinator should schedule the one-character W187 fix).
4. **False decomp cites in the generated header** — "glass.c:539-540,
   blood.c:153" for the no-mesh stand-in law: the decomp's
   particles/glass.c is 367 lines and there is NO blood.c anywhere in
   the tree (verified live). FIXED in the generator's emit text: the
   no-mesh claim re-anchored as the port's own documented stand-in
   (the port never runs Collision_SurfaceGet, so no floorType
   exists); regenerated.

Everything else in the WIP survived the audit VERBATIM: the runtime
gate's structure (the :430 no-clear early-return, the kf1-then-kf0
order, the fixed Q8(0.5f) volume, the inclusive pitch draw, the LCG
form), the wiring (anm_npc_footstep_gate right after anm_npc_sfx_gate
under `!c->isPlayer` — the W187 precedent's own per-frame slot), the
audio dispatch's note/fine/volume/vh/SdUtKeyOnV laws, the latch macros
(1<<4/1<<5), and the dead/live row discipline.

## 4. THE DELIVERABLES

- tools/gen_npc_footstep.py — the extractor (default DECOMP fixed;
  74-site/8-controller/24-live drift guards; regen idempotent — run
  twice, byte-identical, verified in the gate's layer C).
- tools/npc_footstep.json + src/sh1_npc_footstep.h — the regenerated
  law table (112 twin-expanded rows; NEVER = engine-dead documented
  per row; the wildcards and the field_EC chase row flagged).
- src/sh1_anm.c — `anm_npc_footstep_gate()` + the wiring (the
  `if (!c->isPlayer)` slot, after `anm_npc_sfx_gate(inst, cut)`).
- src/sh1_audio.c — `sfx_pitch_keyon_dispatch()` +
  `sh1_audio_sfx_pitch_play_at_world()` (the Sfx_WithPitchPlay →
  Sd_SfxWithPitchPlay twin, with the 0xFF fix).
- src/sh1_audio_sfx.h — the wrapper declaration.
- tools/tests/w201_footstep_test.py — THE GATE (below).
- tools/tests/README.md — the gate's row.

## 5. THE GATE — tools/tests/w201_footstep_test.py

Layers (all decomp cites re-read live by the gate itself):
- **A** the source law: 13 verbatim needles of the
  Npc_FootstepSoundPlay body + the no-latch-clear :430 head, the
  Sfx_WithPitchPlay wrapper, 12 needles of Sd_SfxWithPitchPlay
  (incl. `& 0xFF`), the constants (Sfx_Base 1280, the 1<<4/1<<5 bits,
  the 0xA20+ps*0x200 vh), the Rng laws, the FootstepSfxGet groups,
  the per-controller overrides — ALL PASS.
- **B** the census: an INDEPENDENT re-parse (fresh parser, not the
  generator's code) of every call site == the 74 json rows
  (file:line/control/status/kf0/kf1/pitchSel, 74/74 match); the
  24-live/2-wildcard/1-chase counts; the charaUpdateFuncs twin union;
  the 112-row header census — ALL PASS.
- **C** the regen: two runs, byte-identical to the checked-in files —
  ALL PASS.
- **D** the wiring: the include, the gate, the call slot, the mark
  order, the latch macros, the fixed vol, the pitch draw, the LCG,
  the audio dispatch's verbatim constants — ALL PASS.
- **E** the E2E walk (CAFE @ THR0006, the W187-B3 twin recipe —
  cybil's control 6 carries BOTH families: the footstep row
  cybil.c:403 next to the SfxPlay row :404): asserts the two fires
  (kf 83 = the 1<<5 mark, then kf 86 = the 1<<4 mark) EXACTLY once
  each at vol Q8 128 with the default pitch group, and the full-set
  negative. **SKIP (disclosed): the sandbox carries no rip
  (/home/z/my-project/sh1_assets absent) — the staging refused;
  layers A-D gate the law, the census, the regen and the wiring.**

Discriminator (proven live): on pristine main d3408a52 (temp worktree
/tmp/pristine-footstep, the gate copied in), the gate EXITS 1 with
`FAIL B0` (no tools/npc_footstep.json), `FAIL C` (no generator),
`FAIL D0` (no src/sh1_npc_footstep.h) — layer A passes there (it pins
the decomp-side law, which main satisfies). On the branch: ALL PASS.

## 6. BUILD + BATTERY

- `make -j4` — clean, **0 warnings, 0 errors** (full rebuild of the
  rebased tree).
- `python3 tools/tests/w187_npc_animsfx_test.py` — **ALL PASS**
  (A1-A6; the E2E legs SKIP — no GLB fixtures; disclosed).
- `python3 tools/tests/sfx_dispatch_test.py <abs>/fog_poc` — **ALL
  PASS, 63/63**.
- `python3 tools/tests/sfx_driver_rows_test.py` — **ALL PASS**.
- `python3 tools/tests/driver_semantics_test.py` — **MISSING
  /home/z/my-project/sh1_assets/VIN/MAP7_S01.BIN (no rip in the
  sandbox)** — the test refuses without the VIN fixture; IDENTICAL
  refusal on pristine main d3408a52 (verified live), so this is the
  pre-existing no-fixture condition, not a regression; disclosed.
- `python3 tools/tests/w201_footstep_test.py` — **ALL PASS** (E2E
  SKIP disclosed).

## 7. THE HONEST REMAINS (what E2E could NOT prove here)

1. **The runtime fire proof is wiring-level only in this sandbox**: no
   GLB/rip fixtures → the CAFE walk (the two cybil kf-83/kf-86 fires)
   could not run. The gate's layer D proves the wiring + the constants
   compile-level, and layer A/B prove the law/census against the live
   decomp — but the actual [anm-footstep] fire lines remain UNPROVEN
   until a fixture-bearing session runs layer E (the recipe is in the
   gate; the W187-B3 walk already proved the SHARED slot fires the
   SfxPlay twin on the same control state, so the risk is low).
2. **The pitch VALUES are a stand-in**: the engine draws pitch0/pitch1
   from the GLOBAL kernel LCG stream at the controller's every update
   (the stream position is session-wide and unprovable in a cutscene
   walk); the port draws at the fire from its own LCG (fixed seed).
   The DRAW LAW (the group ranges, the inclusive form, the truncating
   (s8)((pitch*5)/127) note law, the fine form) is exact — the values
   are not reproducible against the engine.
3. **The floorType stand-in**: the port carries no IPD collision mesh
   (never runs Collision_SurfaceGet), so law-0/2 rows use
   FloorType_Default → Sfx_FootstepConcrete + the default pitch group.
   For the LIVE row set this is provably inert (no live site's
   overlay is in the mapIdx override switch's MAP6_S02/MAP4_S03/
   MAP6_S00/MAP6_S01/MAP6_S04 set — verified against the overlay
   lists), and monster_cybil's literal-11 metal law is carried
   exactly; but a fixture session could still sharpen it (the real
   per-position floor under each NPC).
4. **The `enableStereo` gate**: Sd_SfxWithPitchPlay applies the
   balance only when `g_Sd_AudioWork.enableStereo == true`
   (sd_call.c:627) — the port applies it unconditionally, matching the
   W187 twin's established port-wide convention (disclosed, unchanged).
5. **The cheryl g_Player_DisableControl arm** (cheryl.c:186-198): the
   port does not model the flag — moot because both cheryl rows are
   ENGINE-DEAD (liveMaps NEVER), but noted for completeness.
6. **The W187-era `& 0x7F`** at src/sh1_audio.c:2105 (citing
   sd_call.c:424 which reads `& 0xFF`): the same inert divergence I
   fixed in the NEW dispatch — left untouched on this branch (one
   issue per branch); the coordinator should schedule the
   one-character fix + the w187 gate needle.

## 8. NEXT SESSION (for this front)

- Run layer E with the staged THR0006 + SIBYL GLBs (the W187-B3
  recipe, `W201_GLBS=/tmp/w201_footstep_glbs`) and assert the two
  cybil fires; extend to LAST3/AMUSE1-style walks for the dahlia
  wildcard rows (:407/:411) and the lisa Ctrl_12/11/17/18 rows if the
  rooms stage.
- Schedule the W187 `& 0x7F → & 0xFF` one-liner (src/sh1_audio.c:2105,
  sd_call.c:424) as its own micro-branch.
- Optionally model `g_Player_DisableControl` for the cheryl arm if
  gameplay-adjacent fronts ever need it (not needed for cutscenes).
