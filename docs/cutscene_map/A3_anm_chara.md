# A3 — THE ANM SKELETAL ANIMATION SYSTEM + THE CHARA/ANM INVENTORY + SETSTATE SELECTION
## (W134 Map3_Agent — the "default animations in cutscenes" root-cause map)

Ground truth: `/home/z/my-project/silent-hill-decomp` (compiles 1:1).
Assets: `/home/z/my-project/sh1_assets/ANIM_FULL` (108 `.ANM` + 44 `.DMS`).
Port under audit: `/home/z/my-project/PoC`.
Companion artifacts produced by this mapping: `scripts/anm_inventory_w134.py` (the classifier) and `w134_mapping/_inventory_table.md` (its raw output). No repo file was modified.

**THE ONE-SENTENCE ANSWER TO THE BUG REPORT** ("the glb factory places DEFAULT animations into all the animation fields, and these are played regardless of the scenario"):
the engine has exactly **four** mechanisms that make a cutscene play non-default animation data — (1) per-map Harry keyframe blocks at kf≥676 (`HB_M*`/`HBM*` → `FS_BUFFER_4`), (2) weapon blocks at kf 568..675 (`FS_BUFFER_12`), (3) **per-chara variant ANM rows** in `CHARA_FILE_INFOS` (SBL2/DA2/KAU2/DUMMY/MSB/BLS/...), and (4) the **finale's runtime rewrite of `CHARA_FILE_INFOS[...].animFileIdx`** to the four `*_LAST.ANM` files. The port fully covers (1); covers (3) *as data only* (the runtime never decodes the alias payload, and no GLB is staged under an `Ending*` name); never covers (4) at all; and structurally cannot cover (2) (its status slots 57..75 are zero rows and the 568..675 kf range is clamped away). Result: every cutscene chara that is not plain Harry-in-a-map resolves to its **primary** staged GLB's base `anmRaw` = the DEFAULT animation set — the exact reported symptom. **5 root causes, 11 enumerated divergences** (section 7).

---

## 1. THE ANM BINARY FORMAT (verbatim)

### 1.1 The header — `include/bodyprog/formats/anm.h:5-28` (VERBATIM)

```c
typedef struct _AnmBindPose
{
    /* 0x0 */ s8 parentBone;
    /* 0x1 */ s8 rotationDataIdx;
    /* 0x2 */ s8 translationDataIdx;
    /* 0x3 */ s8 translationInitial[3];
} s_AnmBindPose;

/** @brief ANM file header. */
typedef struct _AnmHeader
{
    /* 0x0  */ u16           dataOffset;
    /* 0x2  */ u8            rotationBoneCount;
    /* 0x3  */ u8            translationBoneCount;
    /* 0x4  */ u16           keyframeDataSize; /** Size per keyframe. `(rotationBoneCount * 9) + (translationBoneCount * 3)`? */
    /* 0x6  */ u8            boneCount;        /** Size of `bindPoses`. */
    /* 0x7  */ s8            __pad_7;
    /* 0x8  */ u32           activeBoneFlags;
    /* 0xC  */ u32           fileSize;
    /* 0x10 */ u16           keyframeCount;
    /* 0x12 */ u8            scaleLog2;
    /* 0x13 */ u8            rootYOffset;
    /* 0x14 */ s_AnmBindPose bindPoses[0];
} s_AnmHeader;
```

Measured on the real corpus (`HB_BASE.ANM`): `dataOffset=404`, `rotationBoneCount=17`, `translationBoneCount=1`, `keyframeDataSize=156` (= 17·9 + 1·3 ✓), `boneCount=18`, `activeBoneFlags=0xFFFFFFFF`, `fileSize=89012`, `keyframeCount=568`, `scaleLog2=2`, `rootYOffset=255`. The header is 20 bytes + `boneCount`·6 bind-pose rows; keyframe rows start at `dataOffset`.

### 1.2 The bind-pose table and the channel indices — `Anim_BonesInit`, `src/bodyprog/chara/anim.c:31-69` (VERBATIM, abridged to the law lines)

```c
void Anim_BonesInit(s_AnmHeader* anmHdr, GsCOORDINATE2* boneCoords) // 0x800445A4
{
    ...
    for (boneIdx = 1, curBindPose = &anmHdr->bindPoses[1], curBoneCoord = &boneCoords[1];
         boneIdx < anmHdr->boneCount;
         boneIdx++, curBindPose++, curBoneCoord++)
    {
        curBoneCoord->super = &boneCoords[anmHdr->bindPoses[boneIdx].parentBone];

        // If no translation for this bone, copy over `translationInitial`.
        if (curBindPose->translationDataIdx < 0)
        {
            for (i = 0; i < 3; i++)
            {
                curBoneCoord->coord.t[i] = anmHdr->bindPoses[boneIdx].translationInitial[i] << anmHdr->scaleLog2;
            }
        }

        // If no rotation for this bone, create identity matrix.
        if (curBindPose->rotationDataIdx < 0)
        {
            ... curBoneCoord->coord.m[i][j] = ((j == i) ? Q12_ANGLE(360.0f) : Q12_ANGLE(0.0f)); ...
        }
    }
}
```

Law: `bindPoses[b].parentBone` = the skeleton hierarchy; `translationDataIdx`/`rotationDataIdx` (<0 = channel absent; 0..traBoneCount-1 / 0..rotBoneCount-1) select which **interleaved channel** inside each keyframe row belongs to this bone; `translationInitial[3]` is the static bind translation used when the channel is absent, shifted by `scaleLog2`.

### 1.3 The keyframe row layout — `Anim_BonesUpdate`, `src/bodyprog/chara/anim.c:71-179` (VERBATIM core)

```c
void Anim_BonesUpdate(s_AnmHeader* anmHdr, GsCOORDINATE2* boneCoords, s32 keyframe0, s32 keyframe1, q19_12 alpha) // 0x800446D8
{
    ...
    boneCount     = anmHdr->boneCount;
    frame0Data    = ((u8*)anmHdr + anmHdr->dataOffset) + (anmHdr->keyframeDataSize * keyframe0);
    frame0RotData = frame0Data + (anmHdr->translationBoneCount * 3);
    frame1Data    = ((u8*)anmHdr + anmHdr->dataOffset) + (anmHdr->keyframeDataSize * keyframe1);
    frame1RotData = frame1Data + (anmHdr->translationBoneCount * 3);
    ...
            boneTranslationDataIdx = curBindPose->translationDataIdx;
            if (boneTranslationDataIdx >= 0)
            {
                // 3-byte vector translation.
                frame0TranslationData = frame0Data + (boneTranslationDataIdx * 3);
                frame1TranslationData = frame1Data + (boneTranslationDataIdx * 3);

                // Interpolate XYZ translation components.
                for (i = 0; i < 3; i++)
                {
                    // Linear interpolation with scaling: `frame0 + (frame1 - frame0) * alpha`.
                    curBoneCoord->coord.t[i] = (*frame0TranslationData << scaleLog2) +
                                               (((*frame1TranslationData - *frame0TranslationData) * alpha) >> (Q12_SHIFT - scaleLog2));
                    ...
                }

                if (boneTranslationDataIdx == 0)
                {
                    curBoneCoord->coord.t[1] -= anmHdr->rootYOffset; // TODO: Not sure of purpose of this yet.
                }
            }

            boneRotationDataIdx = curBindPose->rotationDataIdx;
            if (boneRotationDataIdx >= 0)
            {
                // 9-byte rotation matrix.
                frame0RotationData = frame0RotData + (boneRotationDataIdx * 9);
                frame1RotationData = frame1RotData + (boneRotationDataIdx * 9);

                // Interpolate rotation matrix.
                for (i = 0; i < 3; i++)
                {
                    for (j = 0; j < 3; j++)
                    {
                        curBoneCoord->coord.m[i][j] = (*frame0RotationData << 5) +
                                                   (((*frame1RotationData - *frame0RotationData) * alpha) >> 7);
                        ...
```

**Row layout law**: each keyframe row is `keyframeDataSize` bytes = `translationBoneCount`·3 **int8** XYZ triplets (in channel order), followed by `rotationBoneCount`·9 **int8** 3×3 matrices (row-major, in channel order). Translations: `int8 << scaleLog2` (Q8-ish meters) then, for channel 0 only, `t[1] -= rootYOffset`. Rotations: `int8 << 5` = Q12 fixed-point matrix entries (i.e. ±127/32 ⇒ ±3.97 range; 1.0 = 32/32). Interpolation: linear on both, `f0 + (f1-f0)*alpha` with `>>(Q12_SHIFT - scaleLog2)` (translations) and `>>7` (rotations: alpha in Q12, so >>7 leaves Q5 scaling intact). Bone masking: `activeBoneFlags & (1<<boneIdx)` skips bones 0 and any flagged-off bone; the **player** uses `~PLAYER_EXTRA().disabledAnimBoneFlags` instead (`anim.c:100-108`) — the upper/lower-body split mask. After the loop the player's hips→torso translation is copied (`anim.c:171-178`, `HarryBone_Torso=1` ← `HarryBone_Hips=11`).

**Timestep law** — `anim.c:17-29` (VERBATIM):

```c
static inline q19_12 Anim_TimestepGet(s_Model* model, s_AnimInfo* animInfo)
{
    q19_12 duration;

    // Check if animation is unlocked.
    if (model->anim.flags & AnimFlag_Unlocked)
    {
        duration = Anim_DurationGet(model, animInfo);
        return Q12_MULT_PRECISE(duration, g_DeltaTime);
    }

    return Q12(0.0f);
}
```

`duration` is **keyframes per second** (e.g. `Q12(30.0f)` = 30 kf/s at the game's 30 Hz tick where `g_DeltaTime`=Q12(1.0)); time advances `time += duration·dt`; `Anim_DurationGet` (`anim.c:213-221`) picks `duration.constant` or `duration.variableFunc(model)` (`hasVariableDuration`).

---

## 2. THE FULL 108-FILE ANM INVENTORY + LOAD SITES

Counts (verified by `scripts/anm_inventory_w134.py` over `sh1_assets/ANIM_FULL`): **108 `.ANM` files = 55 full-header ANMs + 53 headerless Harry keyframe blocks**, classified:

| class | count | files |
|---|---|---|
| (a) chara BASE ANMs — `CHARA_FILE_INFOS` rows | **36** | AR, BAR, BFLU, BIRD, BLS, BOS, CAT, CKN, CLD1, CLD2, COC, DA, DA2, DEAD, DOC, DOG, DUMMY, FAT, HB_BASE, ICU, JACK, KAU, KAU2, LITL, LS, MAR, MSB, MTH, PRS, ROD, SBL, SBL2, SLT, SRL, TAR, WRM |
| (b) CUTSCENE-SPECIFIC — the finale's runtime `CHARA_FILE_INFOS` swaps | **4** | **SBL_LAST, BAR_LAST, KAU_LAST, MAR_LAST** |
| (b') chara VARIANT/alias rows (already in (a)) | — | SBL2=EndingCybil, DA2=EndingDahlia, KAU2=EndingKaufmann, DUMMY=DummyNurse/Doctor, MSB=MonsterCybil, BLS=BloodyLisa, TAR=GhostChildAlessa, BAR=BloodyIncubator, LS=Lisa — each is a *distinct* `e_CharaId` row with its own animFileIdx |
| (c) per-MAP overlay ANMs — the `FS_BUFFER_4` block | **38** | HB_M0S00..HB_M7S03 (43 enum slots `file_enum.USA.inc:62-104`; 5 ship no file: HB_M1S04, HB_M2S03, HB_M4S00, HB_M4S06, HB_M6S05) |
| (c') cutscene map-block specials (mid-cutscene `FS_BUFFER_4` overlays) | **3** | **HBM6_S4B, HBM6_S4C, HBM7_SLS** |
| (d) weapon ANMs — the `FS_BUFFER_12` block (kf 568..675) | **11** | HB_WEP1/2/3/4/6/8/9/51/52/53 (+HB_WEPAL, never referenced) |
| (e) DUMMY/stub/unused | **16** | HB_DUMMY (enum 59, no load site), HB_MTS00/HB_MXS00 (test maps `map.h:69` @unused), + 13 unreferenced: BIG, BTFY, DOB, EI, FRG, HR, HR_E01, MAN, MKY, OST, SNK, SPD, TDA |

### 2.1 WHO LOADS WHAT — the engine's load sites (every one cited)

**(a) chara base ANMs — the `CHARA_FILE_INFOS` law.** `src/bodyprog/sys/chara_file_infos.c:6-53` (VERBATIM, the animFileIdx column of all 44 rows):

```c
s_CharaFileInfo CHARA_FILE_INFOS[] = {
/* `Chara_` name       { `animFileIdx`          `modelFileIdx`         `textureFileIdx`       ... */
/* None             */ {  NO_VALUE,              FILE_1ST_2ZANKO80_TIM, ... },
/* Harry            */ {  FILE_ANIM_HB_BASE_ANM, FILE_CHARA_HERO_ILM,   FILE_CHARA_HERO_TIM,   ... },
/* AirScreamer      */ {  FILE_ANIM_BIRD_ANM,    FILE_CHARA_BIRD_ILM,   FILE_CHARA_REBIRD_TIM, ... },
/* NightFlutter     */ {  FILE_ANIM_BIRD_ANM,    FILE_CHARA_BD2_ILM,    FILE_CHARA_BD2_TIM,    ... },
/* Groaner          */ {  FILE_ANIM_DOG_ANM,     FILE_CHARA_DOG_ILM,    FILE_CHARA_DOG_TIM,    ... },
/* Wormhead         */ {  FILE_ANIM_DOG_ANM,     FILE_CHARA_DG2_ILM,    FILE_CHARA_DG2_TIM,    ... },
/* LarvalStalker    */ {  FILE_ANIM_CLD1_ANM,    FILE_CHARA_CLD1_ILM,   FILE_CHARA_CLD1_TIM,   ... },
/* Stalker          */ {  FILE_ANIM_CLD2_ANM,    FILE_CHARA_CLD2_ILM,   FILE_CHARA_CLD2_TIM,   ... },
/* GreyChild        */ {  FILE_ANIM_CLD2_ANM,    FILE_CHARA_CLD3_ILM,   FILE_CHARA_CLD3_TIM,   ... },
/* Mumbler          */ {  FILE_ANIM_CLD2_ANM,    FILE_CHARA_CLD4_ILM,   FILE_CHARA_CLD4_TIM,   ... },
/* HangedScratcher  */ {  FILE_ANIM_SLT_ANM,     FILE_CHARA_SLT_ILM,    FILE_CHARA_SLT_TIM,    ... },
/* Creeper          */ {  FILE_ANIM_COC_ANM,     FILE_CHARA_COC_ILM,    FILE_CHARA_COC_TIM,    ... },
/* Romper           */ {  FILE_ANIM_JACK_ANM,    FILE_CHARA_JACK_ILM,   FILE_CHARA_JACK_TIM,   ... },
/* Chicken          */ {  FILE_ANIM_CKN_ANM,     FILE_CHARA_CKN_ILM,    FILE_CHARA_CKN_TIM,    ... }, /** @unused */
/* SplitHead        */ {  FILE_ANIM_FAT_ANM,     FILE_CHARA_FAT_ILM,    FILE_CHARA_FAT_TIM,    ... },
/* Floatstinger     */ {  FILE_ANIM_MTH_ANM,    FILE_CHARA_MTH_ILM,    FILE_CHARA_MOTH_TIM,   ... },
/* PuppetNurse      */ {  FILE_ANIM_PRS_ANM,     FILE_CHARA_PRS_ILM,    FILE_CHARA_PRS_TIM,     ... },
/* DummyNurse       */ {  FILE_ANIM_DUMMY_ANM,   FILE_CHARA_DUMMY_ILM,  NO_VALUE,              ... },
/* PuppetDoctor     */ {  FILE_ANIM_PRS_ANM,     FILE_CHARA_PRSD_ILM,  FILE_CHARA_PRSD_TIM,    ... },
/* DummyDoctor      */ {  FILE_ANIM_DUMMY_ANM,   FILE_CHARA_DUMMY_ILM,  NO_VALUE,              ... },
/* Twinfeeler       */ {  FILE_ANIM_WRM_ANM,     FILE_CHARA_WRM_ILM,    FILE_CHARA_WORM_TIM,   ... },
/* Bloodsucker      */ {  FILE_ANIM_ROD_ANM,     FILE_CHARA_ROD_ILM,    FILE_CHARA_ROD_TIM,    ... },
/* Incubus          */ {  FILE_ANIM_BOS_ANM,     FILE_CHARA_BOS_ILM,    FILE_CHARA_BOS_TIM,    ... },
/* MonsterIncubator */ {  FILE_ANIM_MAR_ANM,     FILE_CHARA_MAR_ILM,    FILE_CHARA_MAR_TIM,    ... },
/* MonsterCybil     */ {  FILE_ANIM_MSB_ANM,     FILE_CHARA_MSB_ILM,    FILE_CHARA_MSB_TIM,    ... },
/* LockerDeadBody   */ {  FILE_ANIM_DEAD_ANM,    FILE_CHARA_DEAD_ILM,   FILE_CHARA_DEAD_TIM,   ... },
/* Cybil            */ {  FILE_ANIM_SBL_ANM,     FILE_CHARA_SIBYL_ILM,  FILE_CHARA_SIBYL_TIM,  ... },
/* EndingCybil       */ {  FILE_ANIM_SBL2_ANM,    FILE_CHARA_SIBYL_ILM,  FILE_CHARA_SIBYL_TIM,  ... },
/* Cheryl           */ {  FILE_ANIM_SRL_ANM,     FILE_CHARA_SRL_ILM,    FILE_CHARA_SRL_TIM,    ... },
/* Cat              */ {  FILE_ANIM_CAT_ANM,     FILE_CHARA_CAT_ILM,    FILE_CHARA_CAT_TIM,    ... },
/* Dahlia           */ {  FILE_ANIM_DA_ANM,      FILE_CHARA_DARIA_ILM,  FILE_CHARA_DARIA_TIM,  ... },
/* EndingDahlia     */ {  FILE_ANIM_DA2_ANM,     FILE_CHARA_DARIA_ILM,  FILE_CHARA_DARIA_TIM,  ... },
/* Lisa             */ {  FILE_ANIM_LS_ANM,      FILE_CHARA_LISA_ILM,   FILE_CHARA_LISA_TIM,   ... },
/* BloodyLisa       */ {  FILE_ANIM_BLS_ANM,     FILE_CHARA_BLISA_ILM,  FILE_CHARA_BLISA_TIM,  ... },
/* Alessa           */ {  FILE_ANIM_AR_ANM,      FILE_CHARA_AR_ILM,     FILE_CHARA_AR_TIM,     ... },
/* GhostChildAlessa */ {  FILE_ANIM_TAR_ANM,     FILE_CHARA_TAR_ILM,    FILE_CHARA_TAR_TIM,    ... },
/* Incubator        */ {  FILE_ANIM_MAR_ANM,     FILE_CHARA_MAR_ILM,    FILE_CHARA_MAR_TIM,    ... },
/* BloodyIncubator  */ {  FILE_ANIM_BAR_ANM,     FILE_CHARA_BAR_ILM,    FILE_CHARA_BAR_TIM,    ... },
/* Kaufmann         */ {  FILE_ANIM_KAU_ANM,     FILE_CHARA_KAU_ILM,    FILE_CHARA_KAU_TIM,    ... },
/* EndingKaufmann   */ {  FILE_ANIM_KAU2_ANM,    FILE_CHARA_KAU_ILM,    FILE_CHARA_KAU_TIM,    ... },
/* Flauros          */ {  FILE_ANIM_BFLU_ANM,    FILE_CHARA_BFLU_ILM,   FILE_CHARA_BFLU_TIM,   ... },
/* LittleIncubus    */ {  FILE_ANIM_LITL_ANM,    FILE_CHARA_LITL_ILM,   FILE_CHARA_LITL_TIM,   ... },
/* GhostDoctor      */ {  FILE_ANIM_DOC_ANM,     FILE_CHARA_DOC_ILM,    FILE_CHARA_DOC_TIM,    ... },
/* Parasite         */ {  FILE_ANIM_ICU_ANM,     FILE_CHARA_ICU_ILM,    FILE_CHARA_ICU_TIM,    ... },
/* Padlock          */ {  FILE_1ST_2ZANKO80_TIM, FILE_1ST_2ZANKO80_TIM, FILE_1ST_2ZANKO80_TIM, ... }
};
```

The load chain (all cited):
- `src/main/fs_queue.c:102-112` — **the ANM read itself keys on the table**: `fileIdx = CHARA_FILE_INFOS[charaId].animFileIdx;` → `Fs_QueueEnqueue(fileIdx, FsQueueOp_Read, FsQueuePostLoadType_Anm, ...)`.
- `src/bodyprog/game_boot/chara_anim.c:110-188` `Fs_CharaAnimDataAlloc` — estimates the slot pointer by summing prior allocs, `allocSize = Fs_GetFileSectorAlignedSize(CHARA_FILE_INFOS[charaId].animFileIdx)` (:164) and either moves an already-loaded chara's block or issues `Fs_QueueStartReadAnm(animDataIdx, charaId, localAnmHdr, boneCoords)` (:176).
- `src/main/fs_queue.c:680-685` `Fs_QueuePostLoadAnm` — `Fs_CharaAnimDataUpdate(entry->extra.anm.animDataIdx, ...)`; `chara_anim.c:190-229` `Fs_CharaAnimDataUpdate` sets `activeAnmHdr/activeSize/boneCoords`, runs `Anim_BonesInit(animFile, localBoneCoords)` (:226) and `g_CharaAnimDataIdxs[charaId] = animDataIdx` (:228).
- **Map boot**: `src/bodyprog/game_boot/game_boot.c:131-135` — `Fs_CharaAnimDataAlloc(1, g_MapOverlayHdr.charaGroupIds[0], NULL, NULL);` (+2, +3) then `WorldGfx_MapInitCharaLoad(&g_MapOverlayHdr)` — the map's ≤3 chara-group slots (`.charaGroupIds`, `map.h:552`; e.g. `map7_s00/header.c:140 .charaGroupIds = { Chara_Lisa }`, `map3_s03/header.c:155 { Chara_PuppetNurse, Chara_DummyNurse, Chara_Bloodsucker }`).
- **Cutscene `Chara_Load` sites** (`Chara_Load(modelIdx, charaId, boneCoords, forceFree, lmHdr, tex)` — `src/bodyprog/chara/spawn.c:13-20`):

```c
bool Chara_Load(s32 modelIdx, s8 charaId, GsCOORDINATE2* boneCoords, s8 forceFree,
                s_LmHeader* lmHdr, s_FsImageDesc* tex) // 0x80088C7C
{
    Fs_CharaAnimDataAlloc(modelIdx + 1, charaId, NULL, boneCoords);
    WorldGfx_CharaLmBufferAssign(forceFree);
    WorldGfx_CharaLoad(charaId, modelIdx, lmHdr, tex);
    return true;
}
```

Cutscene `Chara_Load` rows (all with their ANM = the chara's `CHARA_FILE_INFOS` row): map0_s00_2.c:129 (`Chara_Cheryl`) / :922/:968 (`Chara_GreyChildOrMumbler`), map0_s01_events.c:427/:963 (`Chara_AirScreamer`), :177 (`Chara_Cybil`), map1_s01.c:858 (`Chara_Cat`), map2_s01_2.c:223 (`Chara_Dahlia`), map3_s04_2.c:278 (`Chara_Lisa`), map3_s06_2.c:165 (`Chara_Dahlia`), map4_s01_2.c (:376 region, `Chara_Cybil`), map4_s04_2.c:310/:467 (`Chara_Lisa`), map5_s02_2.c:528 (`Chara_Kaufmann`, `Chara_Mumbler`), map5_s03_2.c:340 (`Chara_Kaufmann`), map6_s01_2.c:250-region (`Chara_Cybil`, `Chara_Dahlia`), map6_s02_2.c:424 (`Chara_Alessa`), map6_s04_2.c (`Chara_Alessa`, `Chara_MonsterCybil`, `Chara_Dahlia`, `Chara_Flauros`, `Chara_Parasite`), map7_s01_2.c:344/:374 (`Chara_BloodyLisa`), map7_s02_2.c (`Chara_BloodyLisa`, `Chara_Dahlia`, `Chara_Kaufmann`, `Chara_GhostDoctor`, `Chara_GhostChildAlessa`, `Chara_Lisa`, `Chara_Bloodsucker`), map7_s00_2.c (`Chara_Lisa`).

**(b) THE FINALE'S CUTSCENE-SPECIFIC ANM SWAPS — the engine DOES load a different ANM file for cutscene acting.** `src/maps/map7_s03/map7_s03_3.c:8102-8140` (VERBATIM):

```c
void func_800E94C0(void) // 0x800E94C0
{
    #define SET_ANIM_FILE_IDX(ptr, val) \
        ((ptr)->animFileIdx = (val))

    s_CharaFileInfo* ptr = &CHARA_FILE_INFOS[Chara_EndingCybil];

    SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_EndingCybil], FILE_ANIM_SBL_LAST_ANM);
    ptr += 10;
    SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_BloodyIncubator], FILE_ANIM_BAR_LAST_ANM);
    ptr += 2;
    SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_EndingKaufmann], FILE_ANIM_KAU_LAST_ANM);
    ptr -= 3;
    SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_Incubator], FILE_ANIM_MAR_LAST_ANM);

    #undef SET_ANIM_FILE_IDX
}

void func_800E94F4(void) // 0x800E94F4
{
    ... SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_EndingCybil],   FILE_ANIM_SBL2_ANM); ...
    ... SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_BloodyIncubator], FILE_ANIM_BAR_ANM); ...
    ... SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_EndingKaufmann], FILE_ANIM_KAU2_ANM); ...
    ... SET_ANIM_FILE_IDX(&CHARA_FILE_INFOS[Chara_Incubator],     FILE_ANIM_MAR_ANM); ...
}
```

(The `func_800E94F4` body restores the static rows; the decomp lines are 8129-8137.) These run at the finale's chara-load cases — `map7_s03_3.c:8052-8067` `func_800E9260`:

```c
void func_800E9260(e_CharaId charaId, s32 animDataIdx) // 0x800E9260
{
    WorldGfx_CharaLmBufferAssign(1 << (animDataIdx - 1));
    switch (animDataIdx)
    {
        case 1:
            Fs_CharaAnimDataAlloc(animDataIdx, charaId, (s_AnmHeader*)FS_BUFFER_29, &g_SysWork.npcBoneCoordBuffer[0]);
            WorldGfx_CharaLoad(charaId, 0, (s_LmHeader*)FS_BUFFER_31, &D_800ED218);
            break;
        case 2:
            Fs_CharaAnimDataAlloc(animDataIdx, charaId, (s_AnmHeader*)FS_BUFFER_30, &g_SysWork.npcBoneCoordBuffer[30]);
            WorldGfx_CharaLoad(charaId, 1, LM_BUFFER_2, &D_800ED220);
            break;
        case 3:
            Fs_CharaAnimDataAlloc(animDataIdx, charaId, (s_AnmHeader*)FS_BUFFER_26, &g_NpcBoneCoords[HarryBone_Root]);
            WorldGfx_CharaLoad(charaId, 2, (s_LmHeader*)FS_BUFFER_32, &D_800ED228);
            break;
        case 4:
            func_800E94C0();
            Fs_CharaAnimDataAlloc(animDataIdx - 3, charaId, (s_AnmHeader*)FS_BUFFER_29, &g_SysWork.npcBoneCoordBuffer[0]);
            WorldGfx_CharaLoad(charaId, 0, (s_LmHeader*)FS_BUFFER_31, &D_800ED218);
            func_800E94F4();
            break;
        case 5:
            func_800E94C0();
            Fs_CharaAnimDataAlloc(animDataIdx - 3, charaId, (s_AnmHeader*)FS_BUFFER_33, &g_SysWork.npcBoneCoordBuffer[30]);
            WorldGfx_CharaLoad(charaId, 1, (s_LmHeader*)FS_BUFFER_34, &D_800ED220);
            func_800E94F4();
            break;
    }
}
```

with driver call sites `func_800E94C0()/func_800E94F4()` at `map7_s03_3.c:8057, 8060, 8064, 8067` (+ restore at :5317 after LAST12). **The `Fs_CharaAnimDataAlloc` → `Fs_QueueStartReadAnm` → `CHARA_FILE_INFOS[charaId].animFileIdx` chain then reads SBL_LAST/BAR_LAST/KAU_LAST/MAR_LAST** — so the same chara id (and the same NPC anim-info table) plays **cutscene-specific keyframe data**. This is the one true "load a different ANM file mid-cutscene" mechanism in the game, plus:

**(c) per-MAP overlay ANMs (Harry).** `src/bodyprog/player/player_control.c:8290-8304` (VERBATIM):

```c
void GameFs_PlayerMapAnimLoad(s32 mapIdx) // 0x8007EB64
{
    #define BASE_FILE_IDX FILE_ANIM_HB_M0S00_ANM

    if (g_GameWork.mapAnimIdx != mapIdx ||
        mapIdx == (FILE_ANIM_HB_M6S04_ANM - BASE_FILE_IDX) ||
        mapIdx == (FILE_ANIM_HB_M7S01_ANM - BASE_FILE_IDX) ||
        mapIdx == (FILE_ANIM_HB_M7S02_ANM - BASE_FILE_IDX))
    {
        g_GameWork.mapAnimIdx = mapIdx;
        Fs_QueueStartRead(BASE_FILE_IDX + mapIdx, FS_BUFFER_4);
    }

    #undef BASE_FILE_IDX
}
```

called from `GameBoot_MapLoad` (`game_boot.c:367-378`: `Fs_QueueStartRead(fileIdx, g_OvlDynamic); Map_EffectTexturesLoad(mapIdx); GameFs_PlayerMapAnimLoad(mapIdx);`). The map ANMs are **headerless raw keyframe blocks** (verified: HB_M0S00.ANM's first bytes `00 fa 00 7f ff fd 01 7f fe ...` = the first row's translation triplet (0,250,0) + 17×9 rotation bytes; no 20-byte header). The M6S04/M7S01/M7S02 rows are force-reloaded (their cutscenes reload the block mid-map, next item). The three **cutscene specials** that overlay the same buffer mid-cutscene: `map6_s04_2.c:1953/:2157` (`Fs_QueueStartRead(FILE_ANIM_HBM6_S4B_ANM, FS_BUFFER_4)` — the PARK scene), `map6_s04_2.c:3289` (`HBM6_S4C` — LOOKAR), `map7_s01_2.c:235` + `map7_s02_2.c:372` (`HBM7_SLS` — the NURSE1/2 Harry set).

**(d) weapon ANMs.** `player_control.c:8306-8464` `GameFs_WeaponInfoUpdate` — per equipped weapon `Fs_QueueStartRead(FILE_ANIM_HB_WEP*_ANM, FS_BUFFER_12)` (WEP1 axe :8431, WEP2 pipe/hammer :8436, WEP3 knife :8427, WEP4 handgun :8452, WEP6 chainsaw :8440, WEP8 rock drill :8444, WEP9 katana :8448, WEP51 rifle :8456, WEP52 shotgun :8460, WEP53 hyper blaster :8464) and copies that weapon's 20 rows into the status table: `player_control.c:8409-8412`:

```c
    for (i = 56; i < 76; i++)
    {
        HARRY_BASE_ANIM_INFOS[i] = HARRY_WEAPON_ANIM_INFOS[(i - 56) + relAnimInfoIdx];
    }
```

**(e) DUMMY/test/unused.** HB_DUMMY (enum 59), HB_MTS00/HB_MXS00 (test maps, `include/bodyprog/map/map.h:69` "Only some code references remain and `HB_MTS00.ANM`/`HB_MTX00.ANM` anim files" — @unused), HB_WEPAL (enum 115, no reference in `src/`), and the 13 unreferenced enemy ANMs (BIG/BTFY/DOB/EI/FRG/HR/HR_E01/MAN/MKY/OST/SNK/SPD/TDA — in `file_enum.USA.inc` but in no `CHARA_FILE_INFOS` row and no `Fs_QueueStartRead` site: cut content).

**THE KEY QUESTION ANSWERED**: when a cutscene needs chara-specific animations (Lisa in NURSE1, the bar scenes, HEROs cutscene acting), the engine uses the chara's **base ANM statuses** — loaded via `Chara_Load` → `CHARA_FILE_INFOS[charaId].animFileIdx` — with the per-cutscene acting encoded in **the map overlay's NPC anim-info table + controlState machine** (section 4/5), *except* (i) Harry, whose cutscene acting comes from the **map keyframe block** (kf≥676) and its per-map status table, and (ii) the **finale**, which swaps in 4 different ANM *files*. NURSE1 is the canonical mix — `map7_s01_2.c:229-296` (VERBATIM, the load/SetState sequence):

```c
        case 0:
            Player_ControlFreeze();
            D_800E2C64 = 0;

            Fs_QueueStartRead(FILE_ANIM_HBM7_SLS_ANM, FS_BUFFER_4);      // Harry's cutscene map block
            Fs_QueueStartRead(FILE_ANIM_NURSE1_DMS, FS_BUFFER_11);       // the camera/actor track
            Fs_QueueWaitForEmpty();

            Dms_HeaderFixOffsets((s_DmsHeader*)FS_BUFFER_11);
            g_Cutscene_Timer = Q12(0.0f);
            Anim_CharaTypeAnimInfoClear();

            Chara_Load(0, Chara_Lisa, g_SysWork.npcBoneCoordBuffer, CHARA_FORCE_FREE_ALL, NULL, NULL);  // Lisa's LS.ANM
            ...
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 51, false);   // Harry -> map status
            ...
        case 3:
            Chara_ProcessLoads();
            Chara_Spawn(Chara_Lisa, 0, Q12(130.0f), Q12(-70.0f), Q12_ANGLE(0.0f), 3);
            ...
        case 8:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(0), 5, false);    // Lisa control 5
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 51, false);
            ...
        case 11:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(0), 17, false);
            ...
        case 17:
            Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(0), 18, false);
            ...
        case 19:
            Chara_FsImageCalc(&charaTex, Chara_BloodyLisa, 2);
            Chara_Load(1, Chara_BloodyLisa, &g_SysWork.npcBoneCoordBuffer[30], 0, LM_BUFFER_2, &charaTex);  // the mid-scene model+ANM swap
```

plus the per-tick DMS drive at `map7_s01_2.c:387-394`: `Dms_CharacterTransformGet(&PLAYER_CHARA().position, &PLAYER_CHARA().rotation, "HERO", ...)` / `(..., "LISA", ...)`.

### 2.2 The full 108-row classification table
Generated verbatim by `scripts/anm_inventory_w134.py` (header parse + class + load site + port coverage); full table in `w134_mapping/_inventory_table.md`; the complete per-file listing is:

- **chara-base 36** (all load via `CHARA_FILE_INFOS[charaId].animFileIdx` per §2.1): AR.ANM(342kf) Alessa; BAR.ANM(383) BloodyIncubator; BFLU.ANM(81) Flauros; BIRD.ANM(524) AirScreamer+NightFlutter; BLS.ANM(101) BloodyLisa; BOS.ANM(339) Incubus; CAT.ANM(44) Cat; CKN.ANM(247) Chicken(@unused); CLD1.ANM(201) LarvalStalker; CLD2.ANM(507) Stalker/GreyChild/Mumbler; COC.ANM(132) Creeper; DA.ANM(396) Dahlia; DA2.ANM(313) EndingDahlia; DEAD.ANM(17) LockerDeadBody; DOC.ANM(16) GhostDoctor; DOG.ANM(397) Groaner/Wormhead; DUMMY.ANM(1kf stub) DummyNurse/DummyDoctor; FAT.ANM(202) SplitHead; HB_BASE.ANM(568) Harry; ICU.ANM(71) Parasite; JACK.ANM(163) Romper; KAU.ANM(421) Kaufmann; KAU2.ANM(263) EndingKaufmann; LITL.ANM(81) LittleIncubus; LS.ANM(619) Lisa; MAR.ANM(133) MonsterIncubator/Incubator; MSB.ANM(374) MonsterCybil; MTH.ANM(255) Floatstinger; PRS.ANM(578) PuppetNurse/PuppetDoctor; ROD.ANM(263) Bloodsucker; SBL.ANM(404) Cybil; SBL2.ANM(372) EndingCybil; SLT.ANM(293) HangedScratcher; SRL.ANM(56) Cheryl; TAR.ANM(138) GhostChildAlessa; WRM.ANM(522) Twinfeeler.
- **finale runtimeOverride 4**: SBL_LAST.ANM(279kf), BAR_LAST.ANM(296), KAU_LAST.ANM(63), MAR_LAST.ANM(75) — load sites `map7_s03_3.c:8111/8113/8115/8117` via the `func_800E94C0` table rewrite + `func_800E9260` `Fs_CharaAnimDataAlloc` (FS_BUFFER_29/33/26/30).
- **harry per-map 38** (raw blocks; load `player_control.c:8300`): HB_M0S00..M0S02, M1S00..M1S03, M1S05, M1S06, M2S00..M2S02, M2S04, M3S00..M3S06, M4S01..M4S05, M5S00..M5S03, M6S00..M6S04, M7S00..M7S03. The 5 enum slots with no disc file: HB_M1S04, HB_M2S03, HB_M4S00, HB_M4S06, HB_M6S05 (the port's embed `notStaged` list).
- **harry cutscene specials 3**: HBM6_S4B (PARK, map6_s04_2.c:1953/:2157), HBM6_S4C (LOOKAR, :3289), HBM7_SLS (NURSE1/2, map7_s01_2.c:235, map7_s02_2.c:372).
- **weapon 11**: HB_WEP1/2/3/4/6/8/9/51/52/53 (`player_control.c:8427-8464` → FS_BUFFER_12) + HB_WEPAL (never loaded).
- **stubs/unused 16**: HB_DUMMY, HB_MTS00, HB_MXS00, BIG, BTFY, DOB, EI, FRG, HR, HR_E01, MAN, MKY, OST, SNK, SPD, TDA.

### 2.3 The DMS cutscene camera files (context; 44 `.DMS`)
Loaded per cutscene into FS_BUFFER_11/13/14/15/16/17/18/19/20/24 (all sites cited in §2.1's DMS grep): NURSE1/NURSE2 (map7_s01_2.c:236/:412, map7_s02_2.c:373/:546), HSPTL3 (map3_s04_2.c:277), HSPTL4/5 (map4_s04_2.c:304/:460), HSPTL6 (map7_s00_2.c:140), HSPTL2 (map3_s06_2.c:145), HP1F03 (map3_s00_2.c:152), CAFE/CAFE2 (map0_s01_events.c:174/:825), OPEN (map0_s00_2.c:109), CHRC (map2_s01_2.c:220), DWSTWY (map3_s02_2.c:317), AQRM/AQSH1/SQSU (map4_s01_2.c:376/:691/:1164), LOCKER (map1_s01.c:840), SIP/UFO4 (map6_s01_2.c:250/:725), UFO2 (map4_s05.c:361), UFO3 (map5_s01.c:831), UFO5 (map6_s02_2.c:424), GARAGE1 (map5_s03_2.c:340), POOL1 (map5_s02_2.c:528), RSU (map6_s00.c:170), PARK/AMUSE1/AMUSE2/AMUSE2B/LOOKAR (map6_s04_2.c:1954/:2467/:2754/:3018/:3290), KITCHEN1/HIDDEN1/HALLWAY/DRIVR (map7_s02_2.c:1455/:1817/:2117/:2762, map7_s01_2.c:1676), LAST12/LAST3/LAST4/LAST5/ENDAA/ENDBA/ENDC/ENDAB/ENDBB (map7_s03_3.c:5307/:5390/:5398/:5435/:6084/:6089/:6533/:6899/:6903/:7179/:7289/:7690).

---

## 3. THE UNIFIED KEYFRAME ADDRESSING + THE 676 DERIVATION

### 3.1 The law — "one skeleton, two (three) buffers"
`Anim_BonesUpdate` is handed the **base file's header** (`FS_BUFFER_0` for Harry — `game_sys_states.c:161` `Player_Update(player, FS_BUFFER_0, g_SysWork.playerBoneCoords)`, which flows to `Player_AnimUpdate` → `animInfo->playbackFunc(&player->model, anmHdr, ...)` at `player_control.c:1253-1254`). Its frame pointer arithmetic `((u8*)anmHdr + anmHdr->dataOffset) + (anmHdr->keyframeDataSize * keyframe)` simply **runs off the end of HB_BASE.ANM's own keyframe data into whatever bytes sit at higher addresses** — and the engine arranges the FS buffers so those bytes are the weapon/map blocks:

### 3.2 The 676 derivation (numbers verified against the real files)
- `FS_BUFFER_0  = 0x8010A600` (`fs_queue.h:22`), Harry's alloc `= 0x2E630` bytes (`chara_anim.c:26-27` `.allocSize = 0x2E630`, `game_boot.c:333/352`).
- `FS_BUFFER_12 = 0x801201B4` (`fs_queue.h:23`, "Used for weapon anim"), `FS_BUFFER_4 = 0x80124384` (`fs_queue.h:24`, "Used for player map anim").
- HB_BASE.ANM: `dataOffset = 404`, `keyframeDataSize = 156`, `keyframeCount = 568`, `fileSize = 89012`.
- **Weapon boundary**: `(FS_BUFFER_12 − FS_BUFFER_0 − dataOffset) / kfSize = (0x15BB4 − 404)/156 = 89012/156 = 568` — exactly the base file's `keyframeCount`; the weapon block begins at **kf 568**, i.e. the first row past the base file's own data (the base file's data ends exactly where FS_BUFFER_12 starts).
- **Map boundary**: `(FS_BUFFER_4 − FS_BUFFER_0 − dataOffset) / kfSize = (0x19D84 − 404)/156 = 105860/156 = 676`. **676 is NOT the base file's keyframeCount (568) and is not a code constant — it is the buffer-layout constant** `FS_BUFFER_4 − FS_BUFFER_0 = 0x19D84 = dataOffset + 676·keyframeDataSize`. It is *encoded in the data*: every per-map anim-info table's first rows start at kf 676 (e.g. `map7_s00_anim_info.c:5-6` `{... 676 }, {... 676, 677 }`; the same 676 pair appears in all 43 `map*_anim_info.c` files).
- **The 568..675 weapon gap** = `(FS_BUFFER_4 − FS_BUFFER_12)/156 = 0x41D0/156 = 108` kf rows — the weapon region (statuses 56..75).

### 3.3 The per-map tables (the status rows that address kf 676+)
`src/maps/map7_s00/map7_s00_anim_info.c:4-22` (VERBATIM — HARRY_M7S00_ANIM_INFOS, the map's own statuses 38+):

```c
s_AnimInfo HARRY_M7S00_ANIM_INFOS[17] = {
    { Anim_BlendLinear, ANIM_STATUS(38, false), false, ANIM_STATUS(38, true), { Q12(10) }, NO_VALUE, 676 },
    { Anim_PlayOnce, ANIM_STATUS(38, true), false, ANIM_STATUS(38, true), { Q12(10) }, 676, 677 },
    { Anim_BlendLinear, ANIM_STATUS(39, false), false, ANIM_STATUS(39, true), { Q12(10) }, NO_VALUE, 678 },
    { Anim_PlayLoop, ANIM_STATUS(39, true), false, NO_VALUE, { Q12(2) }, 678, 693 },
    ... (statuses 40..44, kfs 694..824; status 45 re-uses base kf 485..502) ...
};
```

and the runtime copy law, `player_control.c:8193-8205` `func_8007E8C0` (VERBATIM):

```c
void func_8007E8C0(void) // 0x8007E8C0
{
    s32             i;
    s_AnimInfo*     animInfos;
    s_SubCharacter* player;

    player    = &PLAYER_CHARA();
    animInfos = g_MapOverlayHdr.harryMapAnimInfos;

    for (i = 76; animInfos->playbackFunc != NULL; i++, animInfos++)
    {
        HARRY_BASE_ANIM_INFOS[i] = g_MapOverlayHdr.harryMapAnimInfos[i - 76];
    }
    ...
}
```

(the per-map table rows land at `HARRY_BASE_ANIM_INFOS[76+i]`, i.e. statuses ≥76 = `ANIM_STATUS(38,false)` = (38<<1)|0 = 76 exactly — the identity that makes "status 76" the first map anim). `g_MapOverlayHdr.harryMapAnimInfos` is the map overlay header field (`map.h:458 "Map-specific anim infos for Harry (for anims 38+)."`), set per map (e.g. `map7_s00/header.c:46 .harryMapAnimInfos = HARRY_M7S00_ANIM_INFOS`). The overflow resolution is `Anim_InfoGet`, `anim.c:181-203` (VERBATIM — this is also the engine's only "base vs map" split):

```c
s_AnimInfo* Anim_InfoGet(s_ModelAnim* anim) // 0x80044918
{
    s_AnimInfo* animInfos;
    s_AnimInfo* mapAnimInfos;
    u8          animStatus;
    s32         mapAnimStatusStart;

    animInfos          = anim->baseAnimInfos;
    mapAnimInfos       = anim->mapAnimInfos;
    animStatus         = anim->status;
    mapAnimStatusStart = anim->mapAnimStatusStart;

    // Fetch from existing map anim infos if status overflows from base anim infos.
    if (mapAnimInfos != NULL && animStatus >= mapAnimStatusStart)
    {
        animInfos  = mapAnimInfos;
        animInfos -= mapAnimStatusStart;
    }

    return &animInfos[animStatus];
}
```

(`s_ModelAnim` carries `baseAnimInfos`/`mapAnimInfos`/`mapAnimStatusStart` — `model.h:52-62`; for the player the tables are instead pre-copied into `HARRY_BASE_ANIM_INFOS[76+]` by `func_8007E8C0`, so the player path at `player_control.c:1253` indexes one flat table; NPCs with their own small tables never overflow.)

### 3.4 The clamp laws at each boundary
**The engine has NO clamps.** `Anim_BonesUpdate`'s pointer arithmetic reads whatever RAM follows the loaded block: the CD read is sector-aligned (`Fs_GetFileSectorAlignedSize`, `chara_anim.c:164`), so short overreads land in sector padding; the `FS_BUFFER_4` re-read of a shorter cutscene block (`HBM7_SLS`, 32768 B = 210 kf, kfs 676..885) leaves the **previous map block's tail bytes** resident (kfs 886.. served from the retained `HB_M7S01.ANM` bytes — the partial-overwrite law the port calls W119). Out-of-range statuses read past the table itself (unbounded `&animInfos[animStatus]`). The one count-bound in the playback path is `CLAMP(keyframeIdx, 0, keyframeCount-1)`-style logic in the DMS driver (`dms.c:316` per the port's citation) — not in `Anim_*`.

### 3.5 The player's split-buffer masking (context)
`player_control.c:1248-1262` (VERBATIM):

```c
        // Disable upper body bones before playing anim.
        PLAYER_EXTRA().disabledAnimBoneFlags = HARRY_UPPER_BODY_BONE_MASK;

        animInfo = &HARRY_BASE_ANIM_INFOS[player->model.anim.status];
        animInfo->playbackFunc(&player->model, anmHdr, boneCoords, animInfo);

        // Re-enable upper body bones, disable lower body bones.
        PLAYER_EXTRA().disabledAnimBoneFlags = HARRY_LOWER_BODY_BONE_MASK;

        animInfo = &HARRY_BASE_ANIM_INFOS[extra->model.anim.status];
        animInfo->playbackFunc(&extra->model, anmHdr, boneCoords, animInfo);
        return;
```

(lower-body model + upper-body "extra" model — the same base header, both buffers, one skeleton.)

---

## 4. SETSTATE + ANIM_STATUS + THE TABLES (verbatim)

### 4.1 The packed status — `include/bodyprog/chara/anim.h:43-67` (VERBATIM)

```c
/** @brief Packs an animation status containing an animation index and active flag.
 * `isActive` is `false` in the blend phase and `true` in the playback phase.
 */
#define ANIM_STATUS(animIdx, isActive) \
    (((animIdx) << 1) | ((isActive) ? 1 : 0))

#define ANIM_STATUS_IDX_GET(animStatus) \
    ((animStatus) >> 1)

#define ANIM_STATUS_IS_ACTIVE(animStatus) \
    ((animStatus) & (1 << 0))
```

**Law**: `status = (animIdx << 1) | isActive`; the /false row (the blend-in) sits at table index `2k`, the /true row (the active play) at `2k+1`. `s_AnimInfo` (`anim.h:27-41`): `playbackFunc`, `status`, `hasVariableDuration`, `linkStatus`, `duration{constant|variableFunc}`, `startKeyframeIdx` (sometimes `NO_VALUE`), `endKeyframeIdx`.

### 4.2 The SetState command chain — the exact call path
`events_util.c:97-113` (VERBATIM):

```c
void Event_CharaAnimCmdExecute(e_CharaAnimCmd cmd, s_SubCharacter* chara, s32 animState, bool incSubStep) // 0x80085EB8
{
    ...
        case CharaAnimCmd_SetState:
            if (isPlayer)
            {
                g_MapOverlayHdr.playerAnimStateSet(animState);
            }
            else
            {
                g_MapOverlayHdr.charaAnimStateSet(chara, animState);
            }
            break;
```

(`e_CharaAnimCmd` = {SetState, AwaitAnimEnd, AnimLock, AnimUnlock, AnimReset} — `events_util.h:20-27`.)

- **Player branch** → `Player_AnimStateSet(playerExtraState)` (`maps/common/characters/player.c:597-629`) → `Player_ExtraStateSet(player, extra, playerExtraState)` — writes the player's state machine; the player-state switch (the huge `sharedFunc_800CDAA8_0_s02.h`) later does the packed-status writes via `Model_AnimStatusSet`.
- **NPC branch** → `Chara_AnimStateSet` (`maps/common/chara_util.c:58-65`, VERBATIM):

```c
void Chara_AnimStateSet(s_SubCharacter* npc, s32 controlState)
{
    npc->properties.npc.moveSpeed         = Q12(0.0f);
    npc->properties.npc.resetControlState = false;
    npc->properties.npc.freeze            = false;
    npc->properties.npc.controlState      = controlState;
    npc->model.stateStep                  = 0;
}
```

**KEY LAW**: for an NPC, SetState writes the **controlState**, not the packed anim status. The chara's own per-tick controller converts controlState → packed status via `Model_AnimStatusSet` / `Model_AnimStatusKeyframeSet` (`model.h:129-151`, VERBATIM):

```c
#define Model_AnimStatusKeyframeSet(model, animIdx, isActive, animInfos, animInfosOffset)                                 \
    if ((model).stateStep == 0)                                                                                           \
    {                                                                                                                     \
        (model).anim.status      = ANIM_STATUS(animIdx, isActive);                                                        \
        (model).stateStep++;                                                                                              \
        (model).anim.time        = Q12((animInfos)[ANIM_STATUS(animIdx, isActive) + (animInfosOffset)].startKeyframeIdx); \
        (model).anim.keyframeIdx = (animInfos)[ANIM_STATUS(animIdx, (isActive) + (animInfosOffset))].startKeyframeIdx;    \
    }

static inline void Model_AnimStatusSet(s_Model* model, s32 animIdx, bool isActive)
{
    if (model->stateStep == 0)
    {
        model->anim.status = ANIM_STATUS(animIdx, isActive);
        model->stateStep++;
    }
}
```

Both write **only when `stateStep == 0`** (the one-shot gate; `Chara_AnimStateSet` resets `stateStep=0`). The playback then dispatches on the *current* status:
- NPC: `Chara_AnimUpdate` macro — `chara.h:243-251` (VERBATIM):

```c
#define Chara_AnimUpdate(chara, anmHdr, boneCoords, animInfos)                     \
{                                                                                  \
    if (!(chara)->properties.npc.freeze)                                           \
    {                                                                              \
        s_AnimInfo* __animInfo = &(animInfos)[(chara)->model.anim.status];         \
                                                                                   \
        __animInfo->playbackFunc(&(chara)->model, anmHdr, boneCoords, __animInfo); \
    }                                                                              \
}
```

or `Anim_CharaUpdate` (`anim.c:205-211`) → `Anim_InfoGet` (§3.3).
- Player: `player_control.c:1253-1260` `HARRY_BASE_ANIM_INFOS[status].playbackFunc(...)` (§3.5).

The NPC dispatch is driven per tick by `Game_NpcUpdate` — `npc_main.c:347-356` (VERBATIM):

```c
        curNpc->model.anim.flags |= AnimFlag_Unlocked;

        animDataIdx = g_CharaAnimDataIdxs[curNpc->model.charaId];
        boneCoords  = g_CharaModelAnimsData[animDataIdx].boneCoords;
        ...
        g_MapOverlayHdr.charaUpdateFuncs[curNpc->model.charaId](curNpc, g_CharaModelAnimsData[animDataIdx].activeAnmHdr, boneCoords);
```

— i.e. **the NPC's ANM header is whatever `CHARA_FILE_INFOS[charaId].animFileIdx` most recently loaded into that chara's anim-data slot** (including a finale `*_LAST` swap), and the controller funcptr is the map overlay's `charaUpdateFuncs[charaId]` (`map.h:551`; e.g. `map7_s00/header.c:134-139` puts `Lisa_Update` at index 32).

### 4.3 The out-of-range status — the honest no-match law
The engine has **no bounds check anywhere on the status→table index**: `&animInfos[animStatus]` simply reads past the table (the map tables end at a `playbackFunc == NULL` row that no driver reaches — `func_8007E8C0`'s loop terminator `player_control.c:8202`); `Player_AnimPlaybackStateGet` (`maps/common/characters/player.c:651-673`) indexes `g_MapOverlayHdr.harryMapAnimInfos[model->anim.status - ANIM_STATUS(38, false)]` raw. A status with no row = undefined behavior in the engine (reads adjacent .data as an `s_AnimInfo`). The decomp's own comment (`player.c:656`): "NOTE: There are 37 base anims for Harry. 38 and beyond are map-specific." The linkStatus chains keep well-formed statuses inside the table: every `/false` blend row's `linkStatus` is the paired `/true` row's status, and `Anim_PlayOnce`/`Anim_BlendLinear` write `model->anim.status = animInfo->linkStatus` on completion (`anim.c:280`, `:398`).

### 4.4 The playback funcs (verbatim semantics)
- `Anim_PlayOnce` (`anim.c:223-282`): advances time, clamps to `[startKeyframeIdx, endKeyframeIdx]` (end → `setNewAnimStatus`), samples `Anim_BonesUpdate(kf, kf+1, fract(time))`, links to `linkStatus` at the end.
- `Anim_PlayLoop` (`anim.c:284-341`): wraps time modulo the `[start, end+1)` range, wraps `kf1` back to start at the seam, no status transition.
- `Anim_BlendLinear` (`anim.c:343-400`): `startKeyframeIdx == NO_VALUE` → start = the live `model->anim.keyframeIdx` (the blend-from-current-pose law — the reason SetState's status-only write is sufficient); `alpha += timestep`; at `alpha ≥ 1` links to `linkStatus`; samples `Anim_BonesUpdate(start, end, alpha)`.
- `Anim_BlendEaseOut` (`anim.c:402-458`): sine ease-out; "@unused?" per the header — no table row calls it.

### 4.5 The anim.timestep law (restated for the port audit)
`anim.c:17-29` (§1.3): `time += duration · g_DeltaTime` per tick; `duration` is **keyframes per second** — the census `rate` fields (Q12 values like 30/20/10/2.5); `Anim_DurationGet` (`anim.c:213-221`) picks the constant or the per-model variable function.

---

## 5. THE NPC ANIM TABLES (Lisa/Cybil/etc.)

**Which NPCs carry their own `s_AnimInfo` table, where it lives**: every map-overlay-driven NPC. The tables live in the **map overlay binaries**; the decomp carries them as (a) reconstructed per-map tables (`src/maps/<map>/<map>_anim_info.c` — the Harry per-map tables) and (b) commented reconstructions in `include/maps/common/characters/<name>.h` (`LISA_ANIM_INFOS` — `lisa.h:63-100`), or (c) binary-decoded from the VIN map overlays (the port's census — `tools/chara_anim_infos.json`, "animInfoSource: binary decode: VIN/MAP*_S**.BIN .data VA ..."). The controller funcptrs live in each map's `header.c` `.charaUpdateFuncs[CharaId]`.

**Lisa (the canonical case)** — `lisa.c:46-49`:

```c
void Lisa_AnimUpdate(s_SubCharacter* lisa, s_AnmHeader* anmHdr, GsCOORDINATE2* boneCoords)
{
    Chara_AnimUpdate(lisa, anmHdr, boneCoords, LISA_ANIM_INFOS);
}
```

The table (`lisa.h:63-100`, the commented reconstruction — 36 rows = LisaAnim_0..17 × /false,/true; kf ranges 0..618; e.g. `[3] { Anim_PlayLoop, ANIM_STATUS(1,true), ..., 0, 9 }`, `[29] { Anim_PlayOnce, ..., 437, 547 }`, `[31] { Anim_PlayOnce, ..., 548, 572 }`).

**The W122 note VERIFIED verbatim** (Lisa NPC 5/17/18 → packed 3/29/31):
- `lisa.c:138-141`: `case LisaControl_5: ... Model_AnimStatusKeyframeSet(lisa->model, LisaAnim_1, true, LISA_ANIM_INFOS, 0);` → `ANIM_STATUS(1, true) = (1<<1)|1 = 3`.
- `lisa.c:208-210`: `case LisaControl_17: Model_AnimStatusKeyframeSet(lisa->model, LisaAnim_14, true, LISA_ANIM_INFOS, 0);` → `(14<<1)|1 = 29`.
- `lisa.c:213-215`: `case LisaControl_18: Model_AnimStatusKeyframeSet(lisa->model, LisaAnim_15, true, LISA_ANIM_INFOS, 0);` → `(15<<1)|1 = 31`.
- The NURSE1 driver writes those controlStates: `map7_s01_2.c:293` `Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(0), 5, false)`; `:309` (17); `:334` (18). ✓ 5→3, 17→29, 18→31. (Also NURSE2: `map7_s01_2.c:426`-region SetState 6 on the BloodyLisa spawn → `bloody_lisa.c` BloodyLisaControl_6 → `Model_AnimStatusSet(model, BloodyLisaAnim_Walk, false)` = packed 2 — the port's `k_dmsNpcSetStateFiles` row `{0,"BloodyLisa",2}`.)

Other named NPC tables (same shape): `CYBIL_ANIM_INFOS` (cybil.h:102+, 67 rows), `MONSTER_CYBIL_ANIM_INFOS`, `DAHLIA_ANIM_INFOS` (52), `ALESSA_ANIM_INFOS`, `GHOST_CHILD_ALESSA_ANIM_INFOS`, `KAUFMANN_ANIM_INFOS`, `BLOODY_LISA_ANIM_INFOS` (4), `GHOST_DOCTOR_ANIM_INFOS`, `INCUBATOR_ANIM_INFOS`, `BLOODY_INCUBATOR_ANIM_INFOS`, `CHERYL_ANIM_INFOS` — resolved by `Chara_AnimPlaybackStateGet`/`Chara_AnimStartKeyframeIdxGet`'s per-map `#ifdef HAS_Chara_*` switches (`chara_util.c:87-193`, `:565-670`), e.g.:

```c
#ifdef HAS_Chara_Lisa
        CHARA_CASE(Chara_Lisa):
            animInfo = &LISA_ANIM_INFOS[chara->model.anim.status];
            break;
#endif
```

Enemy tables (PUPPET_NURSE/PUPPET_DOCTOR at `map3_s03` VAs 0x800D5150/0x800D5430, CREEPER, AIR/BIRD shared by AirScreamer+NightFlutter, etc.) — all documented in the port's census with their VIN decode anchors.

---

## 6. THE CHARA LOAD/SPAWN/MODEL-SWAP LAWS

- **`Chara_Load`** (`spawn.c:13-20`, §2.1): allocates the chara's anim-data slot (`Fs_CharaAnimDataAlloc(modelIdx+1, charaId, NULL, boneCoords)` — which reads `CHARA_FILE_INFOS[charaId].animFileIdx` at that instant, honoring any runtime swap), then registers the model (`WorldGfx_CharaLmBufferAssign(forceFree)` + `WorldGfx_CharaLoad(charaId, modelIdx, lmHdr, tex)` → `WorldGfx_CharaModelLoad` registers `g_WorldGfxWork.registeredCharaModels[charaId]`, `draw.c:1157+`). It never writes an NPC slot — the spawn comes later.
- **`Chara_Spawn`** (`spawn.c:35-126`): first-free-slot over `g_SysWork.npcs[6]` (`NPC_COUNT_MAX` = 6, `chara.h:14`), zeroes the `s_SubCharacter`, sets `model.charaId`, spawn flags, position (floor via `Collision_SurfaceGet`), `rotation.vy`, `model.anim.flags |= AnimFlag_Visible`, `controlState = 0`.
- **`Chara_FsImageCalc`** (`draw.c:975-1050`): computes the VRAM upload descriptor for a chara's TIM — Harry at `tPage 27, clut (736,480)` (the `charaId < Chara_AirScreamer` branch, `draw.c:984-992`); NPC model slots 0/1 → `tPage 28, v = modelIdx<<7`, slots 2/3 → `tPage 29, v = (modelIdx-2)<<7`, `clutX = modelIdx*16 + 704`, `clutY = 464` (`draw.c:995-1016`). This is the texture half of a mid-cutscene model swap (called before `Chara_Load(1, Chara_BloodyLisa, ..., LM_BUFFER_2, &charaTex)` at `map7_s01_2.c:343-344` etc.).
- **The runtime ANM swap** = rewrite `CHARA_FILE_INFOS[charaId].animFileIdx` then `Chara_Load`/`Fs_CharaAnimDataAlloc` again (the finale's `func_800E94C0`/`func_800E9260` law, §2.1(b)); the anim-data slot system is the 4-slot `g_CharaModelAnimsData[CHARA_GROUP_COUNT=4]` ring with overlap wipes (`chara_anim.c:62-188`).
- **Map-boot group loads**: `game_boot.c:131-135` (the 3 `charaGroupIds` slots) + `WorldGfx_MapInitCharaLoad` (`draw.c:919-961`, registering models per group id and advancing `charaLmBuffer` by the model file size).
- **Harry's own**: `WorldGfx_HarryCharaLoad` (`draw.c:893-917`) — `Fs_QueueStartRead(CHARA_FILE_INFOS[Chara_Harry].modelFileIdx, HARRY_LM_BUFFER)` + `Fs_QueueStartReadTim(textureFileIdx, FS_BUFFER_1, &image)`; the ANM is `Fs_QueueStartRead(FILE_ANIM_HB_BASE_ANM, FS_BUFFER_0)` at the boot screen (`src/screens/b_konami/b_konami.c:46`) and `Anim_BonesInit((s_AnmHeader*)FS_BUFFER_0, g_SysWork.playerBoneCoords)` at `GameBoot_WorldInit` (`game_boot.c:338`).

---

## 7. THE DEFAULT-ANIMATION ROOT CAUSES (engine law vs port behavior — every gap, both cites)

### RC-1 — THE FINALE'S FOUR `*_LAST.ANM` FILES ARE NEVER PORTED (the strongest "regardless of the scenario" case)
- **Engine**: `map7_s03_3.c:8106-8117` (`func_800E94C0`) rewrites `CHARA_FILE_INFOS[Chara_EndingCybil/Chara_BloodyIncubator/Chara_EndingKaufmann/Chara_Incubator].animFileIdx` to `FILE_ANIM_SBL_LAST/BAR_LAST/KAU_LAST/MAR_LAST_ANM` before `func_800E9260`'s `Fs_CharaAnimDataAlloc` loads (:8052-8067); `func_800E94F4` (:8122-8140) restores. The statuses the finale drives (EndingCybil 21-27, EndingDahlia/EndingKaufmann 19-25 — per the census notes citing `map7_s03_3.c`) then read **cutscene-specific keyframes** from those files.
- **Port**: **FIXED (W134-A3)** — the four files appear as `classification.runtimeOverride` in `tools/chara_anim_infos.json` (lines ~13003-13006) **and now ride the GLB + swap in at runtime**: the fold emits the W134-A3 `runtimeOverride` descriptor row + the `aliasAnms` entry on each of the four hosts (`tools/ilm2gltf.py:1105-1111` the FINALE_LAST_ANM_FOLDS law, `:1830-1836` the row — "the same W118 fold way": `<LAST-stem>_`-prefixed clips + the raw payload + the descriptor), staged GLB-first by `sh1_anm_alias_stage` (`sh1_anm.c:1236-1307`: only the GLB's own payloads, no disk reads, the loud skip + the bone-count gate; `tools/tests/anm_alias_last_swap_test.py` gates it). The runtime swap landed: `sh1_anm_chara_anim_file_swap` (`sh1_anm.c:1552-1604`, the func_800E94C0 port per `map7_s03_3.c:8106-8117`) rewrites the row's cell **and** re-points every live instance of that row to the staged LAST set (each re-taking the new file's bind pose — `Anim_BonesInit` rides every `Fs_CharaAnimDataUpdate`, `chara_anim.c:226`), with `sh1_anm_chara_anim_file_restore` (`sh1_anm.c:1606+`, func_800E94F4, `map7_s03_3.c:8122-8140`) returning the four rows. The finale's Ending* actors still resolve through `ANM_DMS_NAMES` ("SIBY"→"Cybil", `sh1_anm.c:1638-1661`) to the **primary** staged GLB — but its `extras.chara.aliasAnms` now carries SBL_LAST → **the swap lands the finale's real animation data**.
- **Cutscene ANMs: the four `*_LAST.ANM` files (`SBL_LAST` 279 kf, `BAR_LAST` 296 kf, `KAU_LAST` 63 kf, `MAR_LAST` 75 kf) now ride their hosts' GLBs and swap in at runtime (RC-1, FIXED W134-A3).**

### RC-2 — THE `Ending*` ALIAS ANMs (SBL2/DA2/KAU2) ARE DATA-ONLY IN THE PORT; THE RUNTIME NEVER DECODES THEM
- **Engine**: EndingCybil/EndingDahlia/EndingKaufmann are their own `e_CharaId` rows with their own `animFileIdx` (`chara_file_infos.c:35/:39/:47`); a `Chara_Load(Chara_EndingCybil)` reads SBL2 and the statuses index SBL2's own keyframes (and at the finale, the swapped LAST files — RC-1).
- **Port**: **FIXED (W134-A3/RC-2)** — `sh1_anm.c` reads `aliasAnms`: `sh1_anm_alias_stage` decodes every `extras.chara.aliasAnms` entry into its own `Sh1Anm` (`sh1_anm.c:1249-1307`, the same parse the primary's `anmRaw` takes, `:1916-1922`, with the bone-count gate + the loud skip) and stages the `charaIds` non-primary rows as their own identities (`:1314-1379`: the Ending-name rows, each with its static set — a non-override set first — + the **name-keyed** anim-info table: EndingCybil's own 63 rows / EndingDahlia 45 / EndingKaufmann 34 from the generated registry). `sh1_anm_npc_set_status` resolves through the alias row (`sh1_anm.c:3703-3723`: `sh1_anm_chara_find` → `infos = c->aliasRows[row].infos`) and writes the alias row's own instances (`inst->idRow == row`); the row-keyed instance is staged by `sh1_anm_chara_slot_spawn` → `sh1_anm_npc_rebind` (`sh1_anm.c:4043+` / `:3867+`, the func_800E9444 twin, `map7_s03_3.c:8078-8085`) — **the "write has no target" state is gone**, and the bytes bound to those instances are the alias set's own parse (the staging), not the primary's. The ILM-stem fact stands (`ANM_CHARA_STEMS`, `sh1_anm.c:1739+`, has no Ending* rows — the corpus is named by ILM stem with the e_CharaId-first primary claiming it): the Ending* identity rides the alias row, not a staged GLB name.

### RC-3 — THE `Chara_AnimSet`-CLASS TIME/KEYFRAME SEED + THE fc48 LAW ARE ONLY PARTIALLY DRIVEN (secondary)
- **Engine**: `Model_AnimStatusKeyframeSet` (`model.h:129-136`) writes `anim.status` **and** `anim.time = Q12(row.startKeyframeIdx)`; the player's cutscene path (`func_8007FC48`, `player_control.c:8852-8886` per the port's citation) writes `anim.status = field_38[i].status + 1` AND `anim.time = Q12(field_38[i].time)`.
- **Port**: reproduced for the player map-range statuses (`sh1_anm.c:2778-2801` `sh1_anm_player_set_status` seeds `time` from the armed row's start kf — the "fc48 TIME SEED") and at spawn (`sh1_anm.c:2255-2263`). ✔ covered — listed for completeness (no gap beyond RC-2/RC-4 consequences).

### RC-4 — THE WEAPON ANM REGION (statuses 57..75, kf 568..675) IS STRUCTURALLY UNPLAYABLE IN THE PORT
- **Engine**: `GameFs_WeaponInfoUpdate` (`player_control.c:8409-8412`) copies the equipped weapon's 20 rows into `HARRY_BASE_ANIM_INFOS[56..75]` and `Fs_QueueStartRead(FILE_ANIM_HB_WEP*_ANM, FS_BUFFER_12)` (:8427-8464); the weapon keyframes occupy global kf 568..675 (§3.2).
- **Port**: `sh1_anm.c:651-672` — slots 57-75 are explicit zero rows ("the weapon ANMs are a separate FS_BUFFER_12 block ... NOT PORTED"), and `anm_frame_data` (`sh1_anm.c:324-348`) **clamps kf in 568..675 to the base file's last kf** ("kfs in the unloaded weapon gap 568..675 clamp to the base file's last kf"). The 11 weapon files ride as raw payload only (`classification.weapon`, census lines ~13007-13018). Any cutscene row that fires a weapon status (none known, but gameplay attacks do) reads the frozen base tail. **Divergence class: the port cannot play HB_WEP1..53/HB_WEPAL at all.**

### RC-5 — THE TABLE-LESS/UNSTAGED NPC FALLBACK IS LITERALLY "PLAY THE DEFAULT ANIMATION"
- **Engine**: every cutscene NPC resolves through its own table; a driver SetState with no controller row leaves the controller to write no static anim (runtime-owned).
- **Port**: `sh1_anm.c:2143-2210` — an NPC chara with no registered table takes the **synthetic PlayLoop over the whole ANM file** (kfStart 94 seed or 0..keyframeCount-1 at rate 30) — the documented substitution; `sh1_dms.c:2381-2385` — a SetState with no `k_npcStateMap`/`k_npcEnemyStateMap` row is **print-only**. The port's own history note (`sh1_anm.c:815-822`) names this exact bug class: "the old 2-entry registry left every other staged NPC on the synthetic PlayLoop default = the owner's 'the models play their default animations in sequence' symptom". The registry is now 42 charas (W124-A5/F1) and `k_npcStateMap` 135 rows and `k_dmsNpcSetStateFiles` is the **generated** table since W134-W2a/5 (all 44 drivers, `sh1_dms.c:5654-5676`; it replaced the hand-written two-driver NURSE1+NURSE2 form, noted at `sh1_dms.c:3833-3835`) — every other cutscene's NPC SetState rides that table, and a control state with no `k_npcStateMap`/`k_npcEnemyStateMap` row stays print-only.

### Additional divergences (D-6..D-11, secondary/engine-consistent)
- **D-6** The 5 empty map slots (HB_M1S04/HB_M2S03/HB_M4S00/HB_M4S06/HB_M6S05): engine attempts a CD read of a nonexistent file (the port lists them `notStaged`, no embed) — consistent, no port bug; note `map2_s03_anim_info.c` exists with rows at 676 even though its ANM is absent (open question Q-3).
- **D-7** The engine's unclamped keyframe reads (sector padding + retained tails) vs the port's `anm_frame_data` clamps (`sh1_anm.c:324-348`, B2-F1) — a deliberate, documented safety divergence (the engine's own buffers are sector-padded; the port's heap is exact-size).
- **D-8** The `FS_BUFFER_4` partial-overwrite law: **ported correctly** (W119 — `sh1_anm.c:2542-2604` `sh1_anm_player_map_assign` keeps the previous block and overlays the new bytes; the comment cites `map7_s01_2.c:235` and proves NURSE1's states 51/72 read kfs 954-978 from the retained `HB_M7S01` bytes past HBM7_SLS's 210 kf). ✔
- **D-9** The `func_8007E8C0` copy law: **ported correctly** (W113 — `sh1_anm.c:678-700` `sh1_anm_map_table_arm`, all 43+3 overlays generated into `sh1_anm_map_infos.h`; the boot arms the room's own map table, `sh1_main.c:5321-5351`; the driver's mapAnm record fires `sh1_anm_player_map_load_glb`, `sh1_dms.c:1941-1960` + `sh1_dms_dr_tab.h` rows e.g. `{ "NURSE1", ..., "HBM7_SLS.ANM", 676 }`, `{ "LOOKAR", ..., "HBM6_S4C.ANM", 676 }`, `{ "PARK", ..., "HBM6_S4B.ANM", 676 }`). ✔
- **D-10** The 16 never-loaded ANMs (HB_DUMMY/HB_MTS00/HB_MXS00/HB_WEPAL + 13 cut enemies): never loaded by either side — **consistent, not a divergence** (they are embedded raw-only in the port's Harry GLB, data-only).
- **D-11** `Anim_BlendEaseOut` never used by any table row in either side (ported verbatim, `sh1_anm.c:506-538`, unused). Consistent.

**Root-cause count for the reported bug: 5 (RC-1..RC-5); hard divergences 11 (RC-1..RC-5 + D-6..D-11).** The cutscene-specific ANM files the port never loads: **the 11 weapon files (RC-4 — raw payload only, structurally unplayable)**; the four finale `*_LAST.ANM` and the alias payloads' runtime decode **landed (RC-1/RC-2, FIXED W134-A3)**.

---

## 8. OPEN QUESTIONS

1. **Q-1 (RC-2 follow-up) — RESOLVED (W134-A3)**: the contract landed: the alias rows stage as their own identities (`sh1_anm_alias_stage`, `sh1_anm.c:1314-1379` — each with its static set + the name-keyed table), `sh1_anm_npc_set_status` resolves through the alias row (`:3703-3723`), `sh1_anm_chara_slot_spawn` → `sh1_anm_npc_rebind` re-point the instances (`:4043`/`:3867`, the func_800E9444 twin), and the finale swap applies at the driver's Chara_Load step (`sh1_anm_chara_anim_file_swap`, `:1552-1604`).
2. **Q-2 (RC-1) — RESOLVED (W134-A3)**: the fix needed only the raw ANM swap, not new tables — exactly the contract: `sh1_anm_chara_anim_file_swap` (`sh1_anm.c:1552-1604`) binds the LAST files' own keyframes at the `func_800E94C0` equivalent, and the alias sets carry their own parse and NO anim-info table (`sh1_anm.c:1244-1246`, "A3 Q-2: an implementation only needs the raw ANM swap, not new tables").
3. **Q-3**: `map2_s03_anim_info.c` (and map4_s00 etc.) carry per-map tables whose ANM file (`HB_M2S03.ANM`/`HB_M4S00.ANM`) does not exist on disc — what does the engine actually serve for those maps' statuses ≥76 (CD read failure → the FS buffer keeps the prior map's bytes? the queue's reset loop?). Unresolved; the port's clamp law diverges here by design.
4. **Q-4**: `HB_WEPAL.ANM` (1561 kf, valid header, enum 115) has no load site — was it a discarded "all weapons" block (its size ≈ the sum of the 11 weapon files)? Port embeds it raw-only; nothing decodes it.
5. **Q-5**: the 13 unreferenced ANMs (BIG/BTFY/DOB/EI/FRG/HR/HR_E01/MAN/MKY/OST/SNK/SPD/TDA) — cut enemies; no driver references them in any overlay's `charaUpdateFuncs`. Confirm they're safe to leave unported permanently (the current state).
6. **Q-6**: `Anim_InfoGet`'s `mapAnimInfos`/`mapAnimStatusStart` overflow branch (`anim.c:196-200`) — which runtime paths actually set `mapAnimInfos` (the decomp shows the player's flat-copy path instead)? If NPCs ever carry mapAnimInfos, the port's single-table-per-chara model diverges; no evidence found in the mapped maps.
7. **Q-7**: the finale's `Fs_CharaAnimDataAlloc(animDataIdx - 3, ...)` arithmetic (map7_s03_3.c:8058/8065) — the 4-slot ring's exact slot numbering at the finale (slots 1..4 = the LAST12 roster order) matters for a faithful port of the swap timing; the port's `sh1_anm_npc_rebind` (:2946-3022) re-binds whole GLB slices instead of the ANM slot ring — behaviorally close but structurally different (documented in-port as the "one-boot re-bind").

---
*Board status: complete. Inventory: 108 ANM files (55 full-header + 53 headerless Harry blocks; 36 chara-base, 4 finale runtimeOverride, 38+3 map blocks, 11 weapon, 16 stub/unused). Root causes found: 5 (RC-1 finale LAST ANMs never ported — FIXED W134-A3; RC-2 Ending* alias ANMs data-only — FIXED W134-A3; RC-4 weapon kf gap structurally unplayable; RC-5 synthetic default fallback; RC-3 partial seed coverage). Divergence count: 11 (RC-1/RC-2 closed by W134-A3).*
