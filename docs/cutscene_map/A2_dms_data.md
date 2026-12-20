# A2 — THE DMS CUTSCENE DATA FORMAT + RUNTIME SEMANTICS (Map2, W134)

Ground truth: `/home/z/my-project/silent-hill-decomp` (`src/bodyprog/chara/dms.c`,
`include/bodyprog/formats/dms.h`, `include/bodyprog/chara/dms.h`,
`docs/file_formats/dms.ksy`, the map drivers). Real data: all 44 `*.DMS` of
`/home/z/my-project/sh1_assets/ANIM` (byte-identical to `ANIM_FULL` — md5-verified,
all 44 pairs). Port under audit: `/home/z/my-project/PoC` (`src/sh1_dms.c`,
`tools/gen_cutscene_drivers.py` → `src/sh1_dms_dr_tab.h`,
`tools/room_cutscene_table.json`, `tools/driver_semantics.json`,
`CUTSCENE_LOADER_DESIGN.md` §1–§4).

Census script: `/home/z/my-project/scripts/w134_a2_parse.py`
(raw census: `/home/z/my-project/w134_mapping/A2_dms_census.json`).
Nothing outside `/home/z/my-project/w134_mapping/` and `/home/z/my-project/scripts/`
was written.

---

## 1. The binary layout (structs VERBATIM + field table)

### 1.1 `include/bodyprog/formats/dms.h` — VERBATIM (the whole file, lines 4–66)

```c
/** @brief DMS cutscene character transform keyframe. */
typedef struct _DmsKeyframeCharacter
{
    /* 0x0 */ SVECTOR3 position; /** Q7.8 */
    /* 0x6 */ SVECTOR3 rotation; /** Q3.12 */
} s_DmsKeyframeCharacter;

/** @brief DMS cutscene camera keyframe. */
typedef struct _DmsKeyframeCamera
{
    /* 0x0 */ SVECTOR3 positionTarget;     /** Q7.8 */
    /* 0x6 */ SVECTOR3 lookAtTarget;       /** Q7.8 */
    /* 0xC */ q3_12    unusedAngle;        /** @unused Unknown angle, lerped between keyframes. */
    /* 0xE */ q3_12    projectionDistance; // TODO: Passed to `vcChangeProjectionValue`. Might be FOV related?
} s_DmsKeyframeCamera;

/** @brief Maps the inclusive playback frame range `[startFrameIdx, endFrameIdx]` to a single keyframe.
 * Used for playback frames where a character or camera has no movement and can remain set to a single keyframe.
 */
typedef struct _DmsHoldRange
{
    /* 0x0 */ s16 startFrameIdx; /** Playback frame index. */
    /* 0x2 */ s16 endFrameIdx;   /** Playback frame index. */
    /* 0x4 */ s16 keyframeIdx;   /** DMS entry keyframe index. */
} s_DmsHoldRange;

/** @brief DMS cutscene character or camera entry. */
typedef struct _DmsEntry
{
    /* 0x0 */ s16             keyframeCount;  /** `keyframes` array size. */
    /* 0x2 */ u8              holdRangeCount; /** `holdRanges` array size. */
    /* 0x3 */ u8              __pad_3;        /** Usually 0, sometimes filled in. Likely junk data. */
    /* 0x4 */ char            name[4];        // First 4 `char`s of the name. E.g. if code checks for "DAHLIA", file is "DAHL".
    /* 0x8 */ s_DmsHoldRange* holdRanges;     /** Ranges of playback frames that map to a single keyframe, compressing repeated data. */
              union
              {
                  s_DmsKeyframeCharacter* character;
                  s_DmsKeyframeCamera*    camera;
    /* 0xC */ } keyframes;
} s_DmsEntry;

/** @brief DMS cutscene segment. */
typedef struct _DmsSegment
{
    /* 0x0 */ s16 startFrameIdx; /** Playback frame index. */
    /* 0x2 */ s16 frameCount;    /** Playback frame duration at 30 FPS. */
} s_DmsSegment;

/** @brief DMS cutscene header. */
typedef struct _DmsHeader
{
    /* 0x0  */ u8            isLoaded;            /** `bool` */
    /* 0x1  */ u8            characterEntryCount; /** `characters` array size. */
    /* 0x2  */ u8            segmentCount;        /** `segments` array size. */
    /* 0x3  */ u8            unused_3;            /** @unused Usually 0, but sometimes filled in. Possibly junk padding data. */
    /* 0x4  */ u32           unused_4;            /** @unused Unknown, correlates with DMS file size. */
    /* 0x8  */ s_DmsSegment* segments;
    /* 0xC  */ VECTOR3       origin;              /** Q23.8 | Cutscene origin added to relative character or camera positions. */
    /* 0x18 */ s_DmsEntry*   characterEntries;
    /* 0x1C */ s_DmsEntry    cameraEntry;
} s_DmsHeader;
```
— `include/bodyprog/formats/dms.h:4-66`.

### 1.2 Field table (semantic + on-disc reality, verified on all 44 rip files)

| Struct | Field | Size | Meaning (verbatim/verified) |
|---|---|---|---|
| header `+0x00` | `isLoaded` | u8 | On-disc = **0 in all 44 files** (census). The engine flips it to 1 inside `Dms_HeaderFixOffsets` (dms.c:25) so a re-fix of the same buffer is a no-op (dms.c:21-24) — the re-load idempotence law. |
| `+0x01` | `characterEntryCount` | u8 | # of `s_DmsEntry` actor rows (census range 1–10). |
| `+0x02` | `segmentCount` | u8 | # of `s_DmsSegment` shot rows (1–37; LAST12 = 37). |
| `+0x03` | `unused_3` | u8 | Junk: nonzero in 4 of 44 files (POOL1=162, LAST3=59, AMUSE2=95, ENDAA=114). |
| `+0x04` | `unused_4` | u32 | **Census finding: it is the total playback frame count** — `unused_4 == max(segment.startFrameIdx+segment.frameCount) == totalFrames` in ALL 44 files (OPEN 73, CAFE 309, LAST5 302, LAST4 1123 …). The decomp comment "correlates with DMS file size" is imprecise; it correlates only via more-frames⇒bigger-file. |
| `+0x08` | `segments` | u32 | **RELATIVE** byte offset of the `s_DmsSegment[]` from the file start; fixed up at load (see §2). |
| `+0x0C` | `origin` | 3×s32 | Q23.8 world origin **added to every relative position** (dms.c:115-117, 164-171). Census range: e.g. OPEN (−0.80, 0, +140.43) m, LAST5 (+139.70, 0, −99.10) m. |
| `+0x18` | `characterEntries` | u32 | RELATIVE offset of the actor `s_DmsEntry[]`. |
| `+0x1C` | `cameraEntry` | 16 B | the camera row **INLINE inside the header** (a value, not a pointer). Its `name[4]` is **`"%CAM"` in all 44 files** (census) — the implicit camera tag; its `holdRanges`/`keyframes` are RELATIVE offsets like any entry. |
| segment | `startFrameIdx`,`frameCount` | 2×s16 | the shot list. Census: segments are **contiguous and tile the timeline exactly** (verified all 44: seg[n+1].start == seg[n].start + seg[n].count); `frameCount ≥ 1`; a 1-frame segment is a hard-cut single-frame shot. |
| entry | `keyframeCount` | s16 | # rows of the entry's track (camera rows 16 B, character rows 12 B). Census min = 1 (HIDDEN1 camera). |
| entry | `holdRangeCount` | u8 | # of `s_DmsHoldRange` rows (6 B each). |
| entry | `name[4]` | char[4] | the first **4** chars of the actor name; matched by `strncmp(charaName, entry->name, 4)` (dms.c:86) — `"DAHLIA"` matches `"DAHL"`, `"LIGHT"` matches `"LIGH"`, `"L_INT"` matches `"L_IN"`. |
| entry | `holdRanges` | u32 | RELATIVE offset → `s_DmsHoldRange[]`. |
| entry | `keyframes` | u32 | RELATIVE offset → the track rows. |
| holdRange | `startFrameIdx`,`endFrameIdx`,`keyframeIdx` | 3×s16 | inclusive playback-frame span mapped to ONE keyframe (dms.h:20-28): a compression — frames inside a range **freeze** at `keyframeIdx` and **cost zero keyframe rows**; every frame after the range has its keyframe index **shifted down by (end−start)** (dms.c:312). |
| keyframeCharacter | `position` | 3×s16 | **Q7.8** meters, relative to `origin`. |
| keyframeCharacter | `rotation` | 3×s16 | **Q3.12** angle (4096 = full turn; 2048 = 180°). |
| keyframeCamera | `positionTarget` | 3×s16 | Q7.8 camera position target, relative to `origin`. |
| keyframeCamera | `lookAtTarget` | 3×s16 | Q7.8 look-at target, relative to `origin`. |
| keyframeCamera | `unusedAngle` | s16 | lerped (dms.c:214, 322) but **never consumed** — `@unused`; **0 in every row of all 44 files except LAST3 (a single value 1)** (census). |
| keyframeCamera | `projectionDistance` | s16 | returned by `Dms_CameraTargetsGet` (dms.c:181) and passed straight to `vcChangeProjectionValue` (map drivers, e.g. map7_s03_3.c:5236) — the GTE `SetGeomScreen` screen distance (FOV): `fov = 2·atan(112/projDist)` on the 224-line raster. Census range 137–387 across the corpus (263 = the 53.13° default). |

The Kaitai twin (`docs/file_formats/dms.ksy:29-59`) is the same layout; note its
`header.camera_entry` is `entry(entry_type::camera)` at the same 0x1C slot and the
entry `name` is `strz`-of-size-4. Size law (census, all 44 files): the last array's
end == the true data end; the on-disc file is **sector-padded past it** (e.g. LAST5:
data end 6060, file 6144; OPEN: 2048/2048 exact; HIDDEN1: 324/512).

---

## 2. The fixup law (relative offsets → absolute)

```c
void Dms_HeaderFixOffsets(s_DmsHeader* dmsHdr) // 0x8008C9A0
{
    s_DmsEntry* curCharaEntry;

    // Check if header is already loaded.
    if (dmsHdr->isLoaded)
    {
        return;
    }
    dmsHdr->isLoaded = true;

    // Initialize segments and character entries pointers.
    dmsHdr->segments         = PTR_OFFSET_RESOLVE(dmsHdr->segments, dmsHdr);
    dmsHdr->characterEntries = PTR_OFFSET_RESOLVE(dmsHdr->characterEntries, dmsHdr);

    // Initialize camera entry pointers.
    Dms_EntryFixOffsets(&dmsHdr->cameraEntry, dmsHdr);

    // Initialize character entry pointers.
    for (curCharaEntry = dmsHdr->characterEntries;
         curCharaEntry < &dmsHdr->characterEntries[dmsHdr->characterEntryCount];
         curCharaEntry++)
    {
        Dms_EntryFixOffsets(curCharaEntry, dmsHdr);
    }
}

void Dms_EntryFixOffsets(s_DmsEntry* entry, const s_DmsHeader* dmsHdr) // 0x8008CA44
{
    entry->keyframes.character = (u32)entry->keyframes.character + (u32)dmsHdr;
    entry->holdRanges          = (u32)entry->holdRanges          + (u32)dmsHdr;
}
```
— `src/bodyprog/chara/dms.c:16-47`, with
`#define PTR_OFFSET_RESOLVE(ptr, base) ((void*)((u8*)(ptr) + (u32)(base)))`
(`include/decomp/common.h:21-22`).

**The law**: every pointer field on disc holds a byte offset **relative to the file
start** (= the buffer address the file was loaded into, `FS_BUFFER_n`); the fixup
adds the header address in place, ONCE (`isLoaded` gate). Callers always load with
`Fs_QueueStartRead(FILE_ANIM_*_DMS, FS_BUFFER_n)` then `Fs_QueueWaitForEmpty()` +
`Dms_HeaderFixOffsets((s_DmsHeader*)FS_BUFFER_n)` (e.g. map7_s03_3.c:6089+7015 for
LAST5, map1_s03.c:1480+1508 for UFO1). The camera entry needs the SAME fixup for its
two inner pointers even though the entry itself is inline (dms.c:32).

---

## 3. The getters' semantics VERBATIM

### 3.1 `Dms_CameraTargetsGet` — dms.c:145-182

```c
q19_12 Dms_CameraTargetsGet(VECTOR3* posTarget, VECTOR3* lookAtTarget, q3_12* unusedAngle, q19_12 time,
                            const s_DmsHeader* dmsHdr) // 0x8008CE1C
{
    s32                 prevKeyframeIdx;
    s32                 nextKeyframeIdx;
    q19_12              alpha;
    s_DmsKeyframeCamera activeCamKeyframe;
    q19_12              camProjDist;
    const s_DmsEntry*   camEntry;

    camEntry = &dmsHdr->cameraEntry;

    // Interpolate current keyframe.
    Dms_KeyframeInterpGet(&prevKeyframeIdx, &nextKeyframeIdx, &alpha, time, camEntry, dmsHdr);
    camProjDist = Dms_CameraKeyframeLerp(&activeCamKeyframe, &camEntry->keyframes.camera[prevKeyframeIdx],
                                         &camEntry->keyframes.camera[nextKeyframeIdx],
                                         alpha);

    // Set position target.
    posTarget->vx = Q8_TO_Q12(activeCamKeyframe.positionTarget.vx + dmsHdr->origin.vx);
    posTarget->vy = Q8_TO_Q12(activeCamKeyframe.positionTarget.vy + dmsHdr->origin.vy);
    posTarget->vz = Q8_TO_Q12(activeCamKeyframe.positionTarget.vz + dmsHdr->origin.vz);

    // Set look-at target.
    lookAtTarget->vx = Q8_TO_Q12(activeCamKeyframe.lookAtTarget.vx + dmsHdr->origin.vx);
    lookAtTarget->vy = Q8_TO_Q12(activeCamKeyframe.lookAtTarget.vy + dmsHdr->origin.vy);
    lookAtTarget->vz = Q8_TO_Q12(activeCamKeyframe.lookAtTarget.vz + dmsHdr->origin.vz);

    // @unused Always passed as `NULL`.
    if (unusedAngle != NULL)
    {
        *unusedAngle = activeCamKeyframe.unusedAngle;
    }

    // `camProjDist` comes from `curFrame.projectionDistance`, return value is passed to `vcChangeProjectionValue`.
    // Might be related to FOV?
    return camProjDist;
}
```
with the camera lerp, dms.c:199-218:

```c
q19_12 Dms_CameraKeyframeLerp(s_DmsKeyframeCamera* result,
                              const s_DmsKeyframeCamera* prevKeyframe, const s_DmsKeyframeCamera* nextKeyframe,
                              q19_12 alpha) // 0x8008CFEC
{
    // Set position target.
    result->positionTarget.vx = prevKeyframe->positionTarget.vx + Q12_MULT_PRECISE(nextKeyframe->positionTarget.vx - prevKeyframe->positionTarget.vx, alpha);
    result->positionTarget.vy = prevKeyframe->positionTarget.vy + Q12_MULT_PRECISE(nextKeyframe->positionTarget.vy - prevKeyframe->positionTarget.vy, alpha);
    result->positionTarget.vz = prevKeyframe->positionTarget.vz + Q12_MULT_PRECISE(nextKeyframe->positionTarget.vz - prevKeyframe->positionTarget.vz, alpha);

    // Set look-at target.
    result->lookAtTarget.vx = prevKeyframe->lookAtTarget.vx + Q12_MULT_PRECISE(nextKeyframe->lookAtTarget.vx - prevKeyframe->lookAtTarget.vx, alpha);
    result->lookAtTarget.vy = prevKeyframe->lookAtTarget.vy + Q12_MULT_PRECISE(nextKeyframe->lookAtTarget.vy - prevKeyframe->lookAtTarget.vy, alpha);
    result->lookAtTarget.vz = prevKeyframe->lookAtTarget.vz + Q12_MULT_PRECISE(nextKeyframe->lookAtTarget.vz - prevKeyframe->lookAtTarget.vz, alpha);

    // Set unused angle and projection distance.
    result->unusedAngle        = Dms_AngleLerp(prevKeyframe->unusedAngle, nextKeyframe->unusedAngle, alpha);
    result->projectionDistance = prevKeyframe->projectionDistance + Q12_MULT_PRECISE(nextKeyframe->projectionDistance - prevKeyframe->projectionDistance, alpha);

    return result->projectionDistance;
}
```

Camera semantics: **one camera track** (the inline `%CAM` entry) with TWO position
triples per row — `positionTarget` (where the camera is) and `lookAtTarget` (where it
looks) — plus `projectionDistance` (the FOV knob, lerped linearly and returned) and
the dead `unusedAngle`. No roll, no zoom track beyond projDist. The output is fed by
the driver: `vcChangeProjectionValue(Dms_CameraTargetsGet(&pos,&look,NULL,t,hdr))`
then `vcUserCamTarget(&pos,…,true)` + `vcUserWatchTarget(&look,…,true)`
(map7_s03_3.c:5236-5238, map1_s03.c:1581-1583, map0_s00_2.c:230-232).

### 3.2 `Dms_CharacterTransformGet` + the name lookup — dms.c:54-93

```c
void Dms_CharacterTransformGet(VECTOR3* pos, SVECTOR3* rot, const char* charaName, q19_12 time, s_DmsHeader* dmsHdr) // 0x8008CA74
{
    s32 charaEntryIdx;

    charaEntryIdx = Dms_CharacterGetIdxByName(charaName, dmsHdr);
    if (charaEntryIdx == NO_VALUE)
    {
        // Character not found in DMS.
        Math_Vector3Zero(pos);
        Math_SVectorZero(rot);

        Text_Debug_PositionSet(50, 90);

#if VERSION_EQUAL_OR_OLDER(PROTO_981216)
        // Code seen in 98-12-16 build.
        Text_Debug_Draw(charaName);
        Text_Debug_Draw(" doesn't exist in dms.");
#endif
    }
    else
    {
        Dms_CharacterTransformGetByIdx(pos, rot, charaEntryIdx, time, dmsHdr);
    }
}

s32 Dms_CharacterGetIdxByName(char* charaName, s_DmsHeader* dmsHdr) // 0x8008CB10
{
    s32 i;

    // Find matching name.
    for (i = 0; i < dmsHdr->characterEntryCount; i++)
    {
        if (!strncmp(charaName, dmsHdr->characterEntries[i].name, 4))
        {
            return i;
        }
    }

    return NO_VALUE;
}
```

**Name lookup law**: linear scan of `characterEntries[0..characterEntryCount-1]`,
`strncmp(callerName, entry->name, 4)` — the FIRST 4 chars only. A name that is not
in the file ⇒ the target transform is **zeroed** (pos (0,0,0), rot (0,0,0)) and
(981216 proto only) a debug string "`NAME doesn't exist in dms.`" — i.e. the actor
freezes at world origin, and playback CONTINUES (never an abort).

Names the drivers pass (decomp grep over `src/maps/**`): `HERO` (41 sites),
`L_INT`(17), `LIGHT`(17), `LISA`(6), `SIBYL`(5), `KAU`(5), `DARIA`(5), `MSB`(3),
`ARSIA`(3), `SFLAU`(2), `DAHLIA`(2), `BLS`(2), `BIRD`(2), `ADOOR`(2), and one each
of `MAR`, `LITL`, `ICU`, `DOC2`, `DOC1`, `CLD4`, `CAT`, `BOS`, `BFLAU`, `BAR`,
`BABY`, `ARISA`, `ALESSA`. The 4-char law explains every file-row name in the census
(`LIGH`, `L_IN`, `ARSI`, `DAHL`, `SIBY`…).

**Name → instance mapping** — the DMS "character" track is written into WHATEVER the
caller passes; it is not tied to a character system (decomp grep):
`PLAYER_CHARA().position` (41), `NPC_CHARA(0..5).position` (46 total),
`g_SysWork.lightPosition` (17 — `"LIGHT"` = the scene light POSITION),
`lightIntPos`/`lintPos`/`D_800F47D8` (10 — `"L_INT"` = the light aim target; map7_s03_3.c:5241-5251
computes the light ROTATION from LIGHT→L_INT with `-ratan2`/`ratan2`),
`g_WorldObject_SFlauros/Bin/Baby/Door.position` (world props), `airScreamerChara`
(BIRD), `lisaChara`, `dahliaChara`, `cybil0`, `sp18`. In map7_s03's finale the actor
set is selected by `g_Cutscene_Update*` booleans (map7_s03_3.c:5191-5233), so an entry
present in the file but not "armed" is simply not read that tick.

### 3.3 The character transform + interpolation — dms.c:95-138

```c
void Dms_CharacterTransformGetByIdx(VECTOR3* pos, SVECTOR3* rot, s32 charaIdx, q19_12 time, const s_DmsHeader* dmsHdr) // 0x8008CB90
{
    s32                     prevKeyframeIdx;
    s32                     nextKeyframeIdx;
    q19_12                  alpha;
    s_DmsKeyframeCharacter  activeCharaKeyframe;
    s_DmsEntry*             charaEntry;
    s_DmsKeyframeCharacter* charaKeyframes;

    // Get keyframe interpolation data.
    charaEntry = &dmsHdr->characterEntries[charaIdx];
    Dms_KeyframeInterpGet(&prevKeyframeIdx, &nextKeyframeIdx, &alpha, time, charaEntry, dmsHdr);

    // Interpolate frame.
    charaKeyframes = charaEntry->keyframes.character;
    Dms_CharacterKeyframeInterpolate(&activeCharaKeyframe,
                                     &charaKeyframes[prevKeyframeIdx], &charaKeyframes[nextKeyframeIdx],
                                     alpha);

    // Set position.
    pos->vx = Q8_TO_Q12(activeCharaKeyframe.position.vx + dmsHdr->origin.vx);
    pos->vy = Q8_TO_Q12(activeCharaKeyframe.position.vy + dmsHdr->origin.vy);
    pos->vz = Q8_TO_Q12(activeCharaKeyframe.position.vz + dmsHdr->origin.vz);

    // Set rotation.
    rot->vx = activeCharaKeyframe.rotation.vx;
    rot->vy = activeCharaKeyframe.rotation.vy;
    rot->vz = activeCharaKeyframe.rotation.vz;
}

void Dms_CharacterKeyframeInterpolate(s_DmsKeyframeCharacter* result,
                                      const s_DmsKeyframeCharacter* prevKeyframe, const s_DmsKeyframeCharacter* nextKeyframe,
                                      q19_12 alpha) // 0x8008CC98
{
    // Low-precision lerp between positions.
    result->position.vx = prevKeyframe->position.vx + Q12_MULT_PRECISE(nextKeyframe->position.vx - prevKeyframe->position.vx, alpha);
    result->position.vy = prevKeyframe->position.vy + Q12_MULT_PRECISE(nextKeyframe->position.vy - prevKeyframe->position.vy, alpha);
    result->position.vz = prevKeyframe->position.vz + Q12_MULT_PRECISE(nextKeyframe->position.vz - prevKeyframe->position.vz, alpha);

    // High-precision lerp between rotations.
    result->rotation.vx = Dms_AngleLerp(prevKeyframe->rotation.vx, nextKeyframe->rotation.vx, alpha);
    result->rotation.vy = Dms_AngleLerp(prevKeyframe->rotation.vy, nextKeyframe->rotation.vy, alpha);
    result->rotation.vz = Dms_AngleLerp(prevKeyframe->rotation.vz, nextKeyframe->rotation.vz, alpha);
}
```

with the angle lerp, dms.c:320-323:

```c
q19_12 Dms_AngleLerp(q3_12 angleFrom, q3_12 angleTo, q19_12 alpha) // 0x8008D3D4
{
    return Q12_ANGLE_NORM_S((q19_12)Q12_MULT_PRECISE(Q12_ANGLE_NORM_S(angleTo - angleFrom), alpha) + angleFrom);
}
```

**Interpolation law, exactly**: LINEAR. `lerp(a,c,α) = a + Q12_MULT_PRECISE(c−a, α)`
where `Q12_MULT_PRECISE(a,b) = (s32)(((s64)(a)*(s64)(b)) >> 12)`
(fixed_point.h:196-197 → 95-96 — a 64-bit intermediate, i.e. **no overflow, full Q12
precision, truncation toward −∞ via the arithmetic shift**). The fraction α is the
timer's Q12 fractional part (`Q12_FRACT(x) = (x) & 0xFFF`, fixed_point.h:415-416) —
**no rounding**; the integer part `FP_FROM(x,12) = ((x) >> 12)` (fixed_point.h:39-40)
is an arithmetic shift = floor. Rotations use the **shortest-arc** normalized lerp:
`Δ = sext12(to−from)` (`Q12_ANGLE_NORM_S(angle) = ((angle) << 20) >> 20`,
fixed_point.h:489-490 — sign-extend from bit 11, ±180° wrap), then the result is
re-normalized the same way. Position results are STORED through the s16 struct fields
(`s_DmsKeyframeCharacter::position` is `SVECTOR3` s16) — i.e. **truncated to s16 on
the way out** of the lerp, before the origin add (which happens in Q8: s16 + s32,
then `Q8_TO_Q12(x) = ((x) << 4)`, fixed_point.h:359-360).

### 3.4 The row-selection arithmetic — `Dms_KeyframeInterpGet` + `Dms_SegmentStateGet` + `Dms_KeyframeIdxGet` — dms.c:220-318 VERBATIM

```c
void Dms_KeyframeInterpGet(s32* prevKeyframeIdx, s32* nextKeyframeIdx, q19_12* alpha, q19_12 time,
                           const s_DmsEntry* camEntry, const s_DmsHeader* dmsHdr) // 0x8008D1D0
{
    s32 prevFrameIdx;
    s32 nextFrameIdx;

    prevFrameIdx = 0;
    nextFrameIdx = 0;

    // Define playback frames and set interpolation alpha.
    switch (Dms_SegmentStateGet(time, dmsHdr))
    {
        case DmsSegmentState_Interpolating:
            prevFrameIdx = FP_FROM(time, Q12_SHIFT);
            nextFrameIdx = prevFrameIdx + 1;
            *alpha       = Q12_FRACT(time);
            break;

        case DmsSegmentState_SingleFrame:
            prevFrameIdx = FP_FROM(time, Q12_SHIFT);
            nextFrameIdx = prevFrameIdx;
            *alpha       = Q12(0.0f);
            break;

        case DmsSegmentState_Ending:
            prevFrameIdx = FP_FROM(time, Q12_SHIFT) - 1;
            nextFrameIdx = prevFrameIdx + 1;
            *alpha       = Q12_FRACT(time) + Q12(1.0f);
            break;
    }

    // Set previous and next keyframe indices.
    *prevKeyframeIdx = Dms_KeyframeIdxGet(prevFrameIdx, camEntry);
    *nextKeyframeIdx = Dms_KeyframeIdxGet(nextFrameIdx, camEntry);
}

u32 Dms_SegmentStateGet(q19_12 time, const s_DmsHeader* dmsHdr)
{
    s32                 frameIdx;
    const s_DmsSegment* curSegment;

    frameIdx = FP_FROM(time, Q12_SHIFT);

    // Run through segments.
    for (curSegment = dmsHdr->segments;
         curSegment < &dmsHdr->segments[dmsHdr->segmentCount];
         curSegment++)
    {
        // Check if at end playback frame.
        if (frameIdx != ((curSegment->startFrameIdx + curSegment->frameCount) - 1))
        {
            continue;
        }

        if (curSegment->frameCount > 1)
        {
            return DmsSegmentState_Ending;
        }

        return DmsSegmentState_SingleFrame;
    }

    return DmsSegmentState_Interpolating;
}

s32 Dms_KeyframeIdxGet(s32 frameIdx, const s_DmsEntry* entry) // 0x8008D330
{
    s32                   keyframeIdx;
    s32                   clampedKeyframeIdx;
    const s_DmsHoldRange* curHoldRange;

    keyframeIdx = frameIdx;

    // Run through ranges to freeze or offset keyframe.
    for (curHoldRange = entry->holdRanges; 
         curHoldRange < &entry->holdRanges[entry->holdRangeCount]; 
         curHoldRange++)
    {
        // Check if target playback frame falls before hold range.
        if (frameIdx < curHoldRange->startFrameIdx)
        {
            break;
        }

        // If target playback frame is within hold range, freeze at mapped keyframe.
        if (frameIdx <= curHoldRange->endFrameIdx)
        {
            keyframeIdx = curHoldRange->keyframeIdx;
            break;
        }

        // Align keyframe index.
        keyframeIdx -= curHoldRange->endFrameIdx - curHoldRange->startFrameIdx;
    }

    // Clamp keyframe index.
    clampedKeyframeIdx = CLAMP(keyframeIdx, 0, entry->keyframeCount - 1);
    return clampedKeyframeIdx;
}
```

**The row-selection law in words**:
1. `frameIdx = floor(time)` (Q12 arithmetic shift).
2. Segment state: if `frameIdx` EQUALS some segment's last frame (`start+count−1`):
   - `count > 1` → **Ending**: the pair is shifted one frame EARLIER (`prev = f−1`,
     `next = f`) and `alpha = fract(time) + 1.0` ∈ **[1, 2]** — i.e. at the last
     frame of every shot the track **extrapolates** past its own current keyframe by
     up to one full keyframe-step (a deliberate 2×-speed pull-through at the shot
     tail; the result wraps through the s16 store if it exceeds ±32768).
   - `count == 1` → **SingleFrame**: `prev == next`, `alpha = 0` — the camera/actor
     holds the single mapped keyframe for that whole frame (**a hard cut's landing
     frame**).
   - else → **Interpolating**: `prev = f`, `next = f+1`, `alpha = fract(time)` — plain
     lerp between consecutive keyframe rows.
3. Each of `prevFrameIdx`/`nextFrameIdx` is mapped to a keyframe ROW by
   `Dms_KeyframeIdxGet`: start from the playback frame index, walk the entry's hold
   ranges in order (freeze if inside a range; else subtract the range's span), and
   finally **CLAMP to `[0, keyframeCount−1]`**.

**AT the last row / PAST the last row (the critical law)**:
- *At* the file's last playback frame (e.g. LAST5 frame 301): the last segment's
  `start+count−1 == 301` matches → **Ending**, `prev = kf(300)`, `next = kf(301)`,
  `alpha = fract+1`. At the drivers' clamped `time = 301.0` exactly, `fract = 0`
  ⇒ `alpha = 1.0` ⇒ the sample is **exactly the final keyframe row**.
- *Past* the last row (timer runs beyond the file, e.g. an unclamped `clampToEnd=false`
  row): `frameIdx` matches NO segment end (`!=` every `start+count−1`) →
  **Interpolating** with `prev = f`, `next = f+1` — both go through
  `Dms_KeyframeIdxGet` and **both CLAMP to `keyframeCount−1`** (dms.c:316), so
  `prev == next == final row` and the lerped result is **the final keyframe, held
  forever**. The engine does NOT extrapolate past the file end (the only overshoot is
  the ≤1-keyframe Ending-state extrapolation INSIDE the final frame), does NOT freeze
  or crash, and **has no end-of-file concept at all — the cutscene is ended by the
  MAP driver's own state machine** (its `endTime`/`autoAdvance`, the fade, the
  `g_Cutscene_Timer = NO_VALUE` write, e.g. map7_s03_3.c:5513), never by dms.c.
- The one-liner: `clampedKeyframeIdx = CLAMP(keyframeIdx, 0, entry->keyframeCount - 1);`
  (dms.c:316) — past the last row, prev and next both clamp to the final keyframe
  ⇒ HOLD at the final row.

### 3.5 The dead helpers

`Dms_FovScaleGet` (dms.c:140-143: `return (96 * Math_Cos(fovAngle / 2)) / Math_Sin(fovAngle / 2);`),
`Dms_RotationsCompare` (dms.c:184-197, the 22.5° epsilon check) and `Dms_SegmentGet`
(dms.c:49-52) have **no callers** in the decomp (`@unused`, dms.h:25/94-101) —
authoring-side residue. `Dms_CameraTargetsGet`'s `unusedAngle` out-param is
**always passed NULL** by every driver (verified over all `Dms_CameraTargetsGet`
call sites).

---

## 4. The timer / unit math

**Units**: the DMS timeline is an integer **"playback frame"** axis (the keyframe
rows' indices after hold-range compression). The decomp labels it "30 FPS"
(`formats/dms.h:49` "Playback frame duration at 30 FPS") — that is the AUTHORING
grid; the ACTUAL wall-clock speed is the driver's `rate`:

```c
void Event_CutsceneTimerAdvance(q19_12* timer, q19_12 rate, q19_12 startTime, q19_12 endTime,
                                bool clampToEnd, bool autoAdvance)
{
    // Clamp timer to min.
    if (*timer < startTime)
    {
        *timer = startTime;
        return;
    }

    // Increment timer.
    *timer += Q12_MULT_PRECISE(g_DeltaTime, rate);

    // End timer and increment state step.
    if (*timer > endTime)
    {
        if (clampToEnd)
        {
            *timer = endTime;
        }

        if (autoAdvance)
        {
            SysWork_StateStepIncrement(0);
        }
    }
}
```
— `include/maps/common/shared/Event_CutsceneTimerAdvance.h:17-43` (the shared
wrapper; the header doc, :1-15: "rate … in DMS frames per second"). The pre-wrapper
raw form is e.g. `g_Cutscene_Timer = MIN(g_Cutscene_Timer + Q12_MULT_PRECISE(g_DeltaTime, Q12(10.0f)), Q12(22.0f));`
(map0_s00_2.c:142 — OPEN's driver; also :154 rate 8, :162/:167/:172/:177 rate 4 to
cap 72). `g_DeltaTime` is the 30 Hz tick in Q12.

**The rate law**: `timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(rate))` — the timer
advances `rate` **playback frames per second of wall time**; the row lookup
quantization is `frameIdx = timer >> 12` (`FP_FROM`) and `alpha = timer & 0xFFF`
(`Q12_FRACT`) — dms.c:233-247. Real rates in the drivers: 10 (most), 8.5, 8, 7.5,
12, 6.8, 6.5, 6, 5, 4, 40 (map1_s03.c:1522 UFO1: rate 40!). So a 302-frame LAST5
at rates 10/10/10/6.8/12/6.5 takes **37.28 s wall** — NOT 302/30 = 10.07 s.
The cutscene's natural end = the last playback frame index `totalFrames−1`, and
**every driver's final `endTime` observed equals `totalFrames−1`** (census
cross-check: OPEN cap 72=73−1, CAFE 308=309−1, LAST12 341=342−1, LAST3 730=731−1,
LAST4 1122=1123−1, ENDC 400=401−1, AMUSE2 455=456−1, LAST5 301=302−1, …) — the
drivers always clamp-to-hold at the final keyframe row.

**Multi-timer drivers**: some maps run SEVERAL DMS timers concurrently (map4_s01_2.c
`g_Cutscene_Timer0/1/2/3` — AQRM's four sub-drivers, :659/:781/:1093/:1281) on the
same header; map7_s03 runs one shared `g_Cutscene_Timer` with a header table
`D_800ED230[D_800F4806]` (map7_s03_3.c:5193-5244) — index 0 = `FS_BUFFER_20`
(LAST12/LAST4/ENDC/ENDBB…), index 1 = `FS_BUFFER_18` (LAST3/LAST5/ENDAA/ENDBA).

---

## 5. THE 44-FILE CENSUS

Parsed by `/home/z/my-project/scripts/w134_a2_parse.py` (the engine's own
`Dms_KeyframeIdxGet` law); raw JSON: `w134_mapping/A2_dms_census.json`.
`ANIM/*.DMS` == `ANIM_FULL/*.DMS` byte-for-byte (all 44 md5 pairs equal).
Header counts, shot list (segments), camera rows/holds + projDist range, actor
entries (name: keyframes / holds / rows actually reachable), and the **natural end**
(last playback frame index = `totalFrames−1` = every driver's final cap):

| file | B | segs `[start+count]…` | natural end (last idx) | cam kf/holds | projDist | actors (kf/holds; rows used) |
|---|---|---|---|---|---|---|
| AMUSE1 | 3072 | 7: [0+25][25+34][59+81][140+44][184+10][194+20][214+30] | 243 | 8/7 | 250–358 | MSB 13/2 (0-12); HERO 106/41 (0-105); L_IN 2/2; LIGH 2/2; ICU 64/3 (0-63) |
| AMUSE2 | 16640 | 12: [0+1][1+79][80+25][105+58][163+37][200+30][230+70][300+11][311+76][387+45][432+23][455+1] | 455 | 167/9 | 127–387 | HERO 55/7; ARSI 347/4; BFLA 2/2; SFLA 269/3; L_IN 218/5; LIGH 224/7 |
| AMUSE2B | 1280 | 3: [0+31][31+1][32+114] | 145 | 34/2 | 246–288 | HERO 3/2; DARI 32/1; ARSI 1/1; LIGH 3/2; L_IN 1/1 |
| AQRM | 6656 | 10: [0+35][35+37][72+23][95+1][96+20][116+23][139+1][140+61][201+16][217+43] | 259 | 231/25 | 150–263 | HERO 84/7; SIBY 36/4; L_IN 38/2; LIGH 38/2 |
| AQSH1 | 3584 | 12: [0+1][1+28][29+28][57+1][58+1][59+6][65+22][87+1][88+34][122+1][123+17][140+26] | 165 | 28/7 | 154–387 | SIBY 115/5; HERO 61/9; LIGH 28/7; L_IN 25/7 |
| CAFE | 4864 | 15: [0+27][27+22][49+91][140+1][141+19][160+14][174+11][185+10][195+12][207+16][223+29][252+29][281+16][297+1][298+11] | 308 | 192/7 | 184–263 | HERO 81/6; SIBY 45/4 |
| CAFE2 | 2048 | 1: [0+155] | 154 | 4/4 | 137–263 | HERO 100/6; BIRD 35/2 |
| CHRC | 5120 | 5: [0+1][1+23][24+118][142+24][166+88] | 253 | 27/3 | 176–372 | HERO 120/36; DAHL 220/13 |
| DRIVR | 768 | 1: [0+33] | 32 | 31/2 | 205–237 | HERO 1/1 |
| DWSTWY | 7680 | 1: [0+203] | 202 | 203/0 | 205 | ARIS 203/0; LIGH 1/1; L_IN 149/1 |
| ENDAA | 10240 | 6: [0+69][69+21][90+9][99+56][155+105][260+81] | 340 | 304/2 | 253–263 | HERO 136/7; LIGH 66/4; L_IN 3/3; SIBY 212/4 |
| ENDAB | 2560 | 2: [0+90][90+52] | 141 | 138/4 | 263 | BAR 2/2; LIGH 2/2; L_IN 2/2 |
| ENDBA | 6912 | 3: [0+90][90+71][161+131] | 291 | 292/0 | 263 | HERO 93/54; LIGH 44/3; L_IN 2/2 |
| ENDBB | 1280 | 1: [0+61] | 60 | 61/0 | 166 | BAR 1/1; LIGH 1/1; L_IN 1/1 |
| ENDC | 8192 | 7: [0+24][24+16][40+83][123+1][124+38][162+97][259+142] | 400 | 190/18 | 198–263 | HERO 8/8; SIBY 115/14; LIGH 191/5; L_IN 72/3 |
| GARAGE1 | 2560 | 8: [0+18][18+21][39+37][76+1][77+1][78+21][99+23][122+1] | 122 | 103/1 | 263 | KAU 43/4; HERO 2/2; L_IN 4/4; LIGH 7/5 |
| HALLWAY | 512 | 4: [0+33][33+27][60+1][61+1] | 61 | 12/3 | 150–201 | DAHL 1/1; ALES 1/1; HERO 2/2; LIGH 4/2; L_IN 1/1 |
| HIDDEN1 | 512 | 1: [0+2] | 1 | 1/1 | 166 | KAU/DARI/DOC2/DOC1/HERO/L_IN/LIGH 1/1 each |
| HP1F03 | 2816 | 8: [0+11][11+99][110+1][111+1][112+63][175+46][221+22][243+1] | 243 | 86/23 | 204–263 | HERO 22/11; KAU 50/3 |
| HSPTL2 | 1536 | 6: [0+40][40+21][61+66][127+51][178+21][199+46] | 244 | 76/5 | 205–263 | HERO 4/4; DARI 4/4 |
| HSPTL3 | 2304 | 4: [0+1][1+21][22+1][23+117] | 139 | 120/1 | 137–358 | HERO 1/1; LISA 15/14 |
| HSPTL4 | 1024 | 1: [0+47] | 46 | 47/0 | 204–248 | LISA 1/1; HERO 2/2 |
| HSPTL5 | 5376 | 7: [0+21][21+34][55+1][56+1][57+1][58+69][127+74] | 200 | 173/2 | 205–276 | LISA 68/9; HERO 64/23; L_IN 1/1; LIGH 38/3 |
| HSPTL6 | 1792 | 3: [0+82][82+24][106+138] | 243 | 88/5 | 199–385 | LISA 7/2; HERO 2/2 |
| KITCHEN1 | 2816 | 3: [0+30][30+10][40+67] | 106 | 107/0 | 205–263 | HERO 72/3; ENEM 1/1; LIGH 1/1; L_IN 1/1 |
| LAST12 | 4096 | 37: [0+3][3+2][5+2][7+3][10+2][12+2][14+1][15+1][16+1][17+1][18+1][19+3][22+1][23+2][25+1][26+2][28+1][29+2][31+1][32+1][33+1][34+3][37+3][40+3][43+3][46+2][48+3][51+7][58+2][60+1][61+31][92+21][113+22][135+8][143+65][208+24][232+110] | 341 | 87/9 | 141–263 | SIBY 28/3; ARSI 3/3; DARI 3/3; LIGH 71/6; L_IN 37/6; MAR 3/3; HERO 23/3 |
| LAST3 | 17152 | 23: [0+13][13+25][38+14][52+7][59+1][60+19][79+22][101+1][102+15][117+40][157+37][194+87][281+40][321+1][322+70][392+1][393+1][394+24][418+81][499+11][510+30][540+47][587+144] | 730 | 547/20 | 147–304 | BAR 2/2; BOS 14/2; HERO 179/136; KAU 18/5; DARI 8/8; LIGH 13/11; L_IN 12/11; LITL 1/1; MAR 1/1; BIN 321/1 |
| LAST4 | 24832 | 17: [0+25][25+151][176+78][254+61][315+106][421+55][476+61][537+64][601+35][636+18][654+68][722+31][753+91][844+92][936+40][976+83][1059+64] | 1122 | 1010/14 | 166–263 | BOS 214/4; HERO 158/5; BAR 2/2; LIGH 54/14; L_IN 15/15; BABY 126/6; SIBY 85/3; KAU 2/2 |
| **LAST5** | **6144** | **8: [0+1][1+1][2+40][42+27][69+75][144+1][145+57][202+100]** | **301** | **237/2** | **137–358** | **HERO 2/2; MAR 2/2; DARI 2/2; LIGH 81/4; L_IN 81/4** |
| LOCKER | 2048 | 4: [0+9][9+25][34+15][49+73] | 121 | 12/3 | 192–263 | CAT 115/3; HERO 10/1 |
| LOOKAR | 1280 | 2: [0+23][23+11] | 33 | 34/0 | 205–263 | L_IN 2/2; LIGH 2/2; HERO 26/3; ARSI 1/1 |
| NURSE1 | 5376 | 4: [0+21][21+1][22+111][133+25] | 157 | 134/1 | 212–263 | LISA 128/3; HERO 62/10; LIGH 21/3; L_IN 23/1 |
| NURSE2 | 4352 | 5: [0+44][44+16][60+17][77+24][101+52] | 152 | 94/2 | 205–358 | BLS 93/6; HERO 83/5; LIGH 3/3; L_IN 3/3; ADOO 26/2 |
| OPEN | 2048 | 1: [0+73] | 72 | 73/0 | 143–208 | HERO 67/2 |
| PARK | 6144 | 5: [0+69][69+12][81+15][96+36][132+64] | 195 | 196/0 | 205–227 | HERO 70/2; LIGH 78/3; L_IN 24/3; MSB 48/3 |
| POOL1 | 5888 | 12: [0+21][21+11][32+12][44+19][63+31][94+57][151+25][176+31][207+22][229+66][295+21][316+1] | 316 | 213/5 | 184–263 | HERO 56/5; LIGH 43/9; L_IN 42/9; KAU 26/4; CLD4 4/4 |
| RSU | 2048 | 5: [0+44][44+4][48+10][58+10][68+76] | 143 | 101/4 | 162–263 | HERO 25/2 |
| SIP | 6144 | 15: [0+22][22+1][23+1][24+1][25+10][35+1][36+1][37+13][50+1][51+10][61+37][98+24][122+36][158+11][169+1] | 169 | 145/10 | 166–263 | SIBY 37/5; DARI 32/30; HERO 76/6; LIGH 61/7; L_IN 50/8 |
| SQSU | 3840 | 3: [0+107][107+22][129+100] | 228 | 207/2 | 142–263 | HERO 24/2 |
| UFO1 | 768 | 1: [0+31] | 30 | 31/0 | 263 | HERO 1/1 |
| UFO2 | 768 | 1: [0+31] | 30 | 31/0 | 263 | HERO 1/1 |
| UFO3 | 768 | 1: [0+31] | 30 | 31/0 | 263 | HERO 1/1 |
| UFO4 | 768 | 1: [0+31] | 30 | 31/0 | 263 | HERO 1/1 |
| UFO5 | 768 | 1: [0+31] | 30 | 31/0 | 263 | HERO 1/1 |

Census-wide facts (all 44):
- `isLoaded` = 0 on disc; camera entry name = `%CAM`; `unused_4` = totalFrames;
  `unusedAngle` = 0 except one row in LAST3 (value 1).
- Segments are contiguous and tile `[0, totalFrames)` exactly (no gaps/overlaps);
  min `frameCount` = 1.
- 277 segments total = **277 shots**; 141 shots are camera-STATIC (a hold or a
  clamp), 136 are camera-MOVING. **A segment boundary is a CUT**: at the boundary
  frame the Ending state extrapolates off the old shot's last row, the next frame
  (SingleFrame if the next segment is 1 frame, else Interpolating at its first row)
  lands on the new shot's row — the 1-frame segments (`[0+1]`, `[57+1]`,
  `[144+1]`, `[123+1]`, `[316+1]` …) are pure hard-cut frames.
- Actor tracks and the camera track are **separate row arrays sharing one timeline**:
  each entry compresses independently via its own hold ranges; actor rows freeze
  (e.g. LAST5 HERO/MAR/DARI have just 2 rows each: hold `[0..68]→kf0`,
  `[69..301]→kf1`) while the camera dollied 237 rows.
- Every file's data end closes the offset chain exactly (then sector padding).

---

## 6. LAST5.DMS deep-dive (what the ending SHOULD show)

Header: origin Q23.8 = **(+35763, 0, −25370) = (+139.70, 0, −99.10) m**;
`characterEntryCount` = 5 (HERO, MAR, DARI, LIGH, L_IN); `segmentCount` = 8;
`totalFrames` = 302 → **natural end = playback frame 301** (= the driver's final
`endTime` Q12(301.0) — map7_s03_3.c:7163/7186, `Event_CutsceneTimerAdvance(…
Q12(6.5f), Q12(202.0f), Q12(301.0f), true, …)`).

The engine's LAST5 driver (the no-Kaufmann-vial ending path, map7_s03_3.c):
`func_800E4714` case 29 queues the file (6089), `func_800E70F0` (7009-7076) is the
PRIMARY player — `Dms_HeaderFixOffsets((s_DmsHeader*)FS_BUFFER_18)` (7015),
`g_Cutscene_Timer = Q12(0.0f)` (7018), timer rows 2→33 (7039, (10,2,33,`true,false`
— msg-gated)), 2→41 (7051), 42→68 (7055) — then fade (7059) → the master
dispatcher's case 8 sets `g_Cutscene_Timer = Q12(68.0f)` (5467) and hands control to
gameplay; the CONTINUATION `func_800E7380` (7082-7221) case 0 hard-writes
`g_Cutscene_Timer = Q12(69.0f)` (7102) then 69→143 @6.8 (7111/7116), 145→201 @12
(7145), and **202→301 @6.5 (7163/7168/7173/7186)**; case 11 queues ENDC.DMS at
EventFlag_449 (7179); default: fade + `D_800F4805++` (7189-7193). The actor-updater
is `Map_CutsceneObjectsUpdate` (5187-5254), driven every tick.

The shot list (the census' camera-walk, engine law applied):

| shot | frames | wall @6.5–10/s | camera keyframes | what happens |
|---|---|---|---|---|
| 1 | [0..0] | 1 frame | kf0 STATIC (SingleFrame) | hard-cut landing frame — pos rel (4.96,−2.07,−9.29) m, projDist 307 |
| 2 | [1..1] | 1 frame | kf1 STATIC | cut — (−1.04,−0.93,0.97) m, projDist 358 (the widest FOV, 137) |
| 3 | [2..41] | 40 f | kf2 held | STATIC shot — (−1.96,−1.35,−9.22) m, look (−0.14,−1.15,−2.73), projDist 323 |
| 4 | [42..68] | 27 f | kf3 held | STATIC — (0.07,−1.29,−3.17) m, projDist 211 |
| 5 | [69..143] | 75 f @6.8 | kf4→78 MOVING | the long slow dolly: kf4 (0,−0.59,−1.63)→kf78 (−0.00,−0.37,−1.97), look drifting (0,−0.66,−0.74)→(−0.01,−0.52,−1.26), projDist 137 throughout (a very wide ~78.5° lens) — the "god born" pan |
| 6 | [144..144] | 1 frame | kf79 STATIC | hard cut to (0.57,−1.45,−5.98) m, look (−0.45,−0.88,−2.80), projDist 263 |
| 7 | [145..201] | 57 f @12 | kf80→136 MOVING | the fast drift: (1.98,−6.35,0.41)→(2.90,−6.86,−1.73) m, look ~ (−0.19,−0.11,−2.92) fixed, projDist 263 |
| 8 | **[202..301]** | **100 f @6.5 = 15.4 s** | **kf137→236 MOVING** | **THE END SHOT**: camera from rel (2.15,−1.49,−6.45) m drifting to (1.45,−1.05,−2.20) m; look from (0.36,−0.90,−4.76) to (−0.08,−0.06,−4.26); projDist 263→248 (FOV ~46.1°→48.7°, a slow widen). The final row kf236: pos rel (370,−269,−562) Q7.8, look (−20,−16,−1091), projDist 248 |

Actor blocking (the whole second half is static blocking): HERO holds kf0
(pos rel (0,0,−1536) = (0,0,−6.0) m, rot 0) for frames 0–68 and kf1
((0,0,−1280) = (0,0,−5.0) m) for 69–301; MAR (the mother/incubator prop) kf0
((0,0,−0.7) m, rot Y=180°) then kf1 (origin, rot Y=180°); DARI kf0
((−1.7,0,−1.6) m, rot Y=132.7°) then kf1 (origin, rot (90°,90°,0)); **LIGH/L_IN**
(the cutscene light + its aim) walk 81 rows each — held at kf80 for the whole final
shot: LIGH rel (0.42,−4.0,−5.5) m, L_IN rel (0,−0.56,−5.0) m — i.e. the finale is
lit by one fixed top-down light while the camera drifts 15.4 s and the FOV widens.
In world terms (origin +139.70,0,−99.10): the final camera ends at ≈ (141.15,−1.05,−101.30) m
looking at ≈ (139.62,−0.06,−103.36) m.

**The end of LAST5 that "doesn't play" would be: the entire 100-frame shot 8
(frames 202–301, 33% of the timeline, 41% of wall time) plus shot 7's drift —
nothing before frame 202 looks like "the end".** Ground truth total wall time at the
engine's own rates: 3.1 + 0.8 + 2.6 + 10.9 + 4.7 + 15.2 ≈ **37.28 s** (plus the
message-gated holds — cases 1–4 display Dahlia's lines msg 74/76/78/80 with ~2–5 s
pages, extending the real playthrough further; the timer keeps advancing under the
messages only in cases 3/5/6/8–12).

---

## 7. PoC divergences (src/sh1_dms.c vs the decomp; be-harsh list)

The PoC's sampling core is a genuine verbatim port (verified line-by-line):
`dms_keyframe_idx_get` (sh1_dms.c:520-535) == dms.c:285-318 including the
`CLAMP(keyframeIdx, 0, keyframeCount-1)`; `dms_segment_state_get` (:538-547) ==
dms.c:256-283; `dms_keyframe_interp_get` (:550-573) == dms.c:220-254 (all three
states, `alpha = FRACT + Q12(1.0)` Ending law included); `dms_angle_lerp` (:575-580)
== dms.c:320-323 with the `sext12(&0xFFF)` semantics of `Q12_ANGLE_NORM_S`
(fixed_point.h:489-490); `dms_character_keyframe_interpolate` (:599-609) and
`dms_camera_keyframe_lerp` (:630-646) == dms.c:125-138/199-218 with the s16
store-truncation (DMS_S16_STORE, :597); the origin add at raw Q8 then `<<4`
(:625-626, :660-663) == dms.c:115-117/164-171; the name lookup (:667-672) ==
dms.c:79-93 with the zero-out on miss (:681-688) == dms.c:59-71. A live
`--cutscene LAST5.DMS --duration 60` run I executed walks the table rows
(2→33)(2→41)(42→68)(69→143)(145→201)(202→301) and the timer reaches **301.000**
(FOGPOC_TIMTRACE: tabRow 0→1→2→3→4→5, `before=301.000` at the end; 302-frame
`--cutscene-dump` covers every frame 0–301). So the current HEAD *does* play to
LAST5's natural end — the recorded "end doesn't play" bug is the earlier
mis-attribution (see D7) plus the classes below. Divergences, harshly:

**D1 — the hard `totalFrames−1` ceiling on EVERY path.**
`int32_t end = DMS_Q12(p->dms.totalFrames > 0 ? p->dms.totalFrames - 1 : 0);`
(sh1_dms.c:2978, the W101/A1-F1 law) caps the timer on the driver/table/GLB/fallback
paths alike. This HAPPENS to equal every real driver's final `endTime` (census
§5/§4), so it is right for all 44 *as driven by the engine*. But it is a DATA-derived
guess, not the engine's law: the engine's `Event_CutsceneTimerAdvance` has no
DMS-length bound at all — a driver could legally overshoot (`clampToEnd=false`,
e.g. map7_s03_3.c:6015/6304/6544/7051's own false rows) and the engine would then
HOLD the final keyframe via the dms.c:316 clamp. The PoC itself acknowledges this
for the semantics walk only ("NO totalFrames clamp under the semantics walk",
sh1_dms.c:3041-3051 — PARK's 19-frame camera vs a 100+ timer). The fallback/no-table
path (`--cutscene-rate` only, :3124-3128) inherits the same cap — acceptable, but it
means the PoC can never reproduce an overshooting driver.

**D2 — the per-row `(clampToEnd, autoAdvance)` flags are defaulted, not data.**
The engine rows carry both flags per call (Event_CutsceneTimerAdvance.h:17-43); the
PoC's `sh1_dms_tab_row_step` uses `clampToEnd=1, autoAdvance=1` unless a hand-written
overlay exists — and the overlay (`k_dmsTabLawFiles`, sh1_dms.c:2091-2096) covers
**only NURSE1 and NURSE2**. For the other ~39 table-driven files the walk advances
at the row cap even where the engine's case is `(true,false)` + a message gate (LAST5
row0 = case 3 `(10, 2, 33, true, FALSE)`, map7_s03_3.c:7039 — the engine's state
exits on msg 78 finishing, so its timer HOLDS at 33 until the line ends; LAST5's final
row is `(6.5, 202, 301, true, FALSE)` at :7163 — same class). Net effect: the PoC's
LAST5 timeline runs ~10–20 s EARLIER than the engine (it skips the message holds),
and every cutscene with msg-gated steps plays too fast — the design doc's §1
"timer += g_DeltaTime*Q12(rate)" is engine-true, but the *step dwell times* are
message-owned, not rate-owned.

**D3 — the semantics walk replaces the engine's msg/timer interleave with a replay
whose gates can stall.** The W122-A4 walk (sh1_dms.c:714-812 parse, 2547-2949 step)
is the only path that models messages, but it is armed ONLY from a room-GLB embed
(`sh1_dms_glb_tab_load`), which does not exist in this workspace — so in the bare
`--cutscene` mode the entire message layer is absent (no subtitles, no audio-cmd
timing) and the table walk (D2) is what runs. Where the embed IS present (deployed
corpus), its data is only as fresh as the last `glb_dms_embed.py` run — the exact
staleness class that produced the recorded LAST5 bug (see D7).

**D4 — the "10.07 s @30" framing.** The parse print
(`[cutscene] … 302 playback frames (10.07 s @30)`, sh1_dms.c:411-414) and
CUTSCENE_LOADER_DESIGN.md §1 ("keyframed on a 30 FPS playback-frame index") + §4.1
("1 segment {start 0, count 73} = 2.43 s at 30 FPS") state the NOMINAL 30 Hz authoring
grid as if it were the play duration. Ground truth: the drivers run 4–12 (and 40)
frames/s — OPEN is 7.3+ s, not 2.43 s; LAST5 is 37.28 s, not 10.07 s. The doc's §1
rate paragraph gets the law right; §4.1's duration arithmetic contradicts it.

**D5 — two files have no driver data at all.** `k_dmsTabFiles` carries 41 names
(sh1_dms_dr_tab.h; OPEN has its own compiled driver) — **HIDDEN1 and KITCHEN1 are
missing**, so they fall to the single-rate fallback (default rate 1.0 → 2-frame
HIDDEN1 at 1 f/s and 107-frame KITCHEN1 at ~107 s crawl; the engine drives KITCHEN1
via map7_s02_2.c's own rate law). Divergence: wrong duration, wrong speeds for 2 of 44.

**D6 — the GLB-first/`%CAM`-gate paths are untested against the rip here.** No room
GLBs with `scenes[0].extras.SH1X.cutscenes` exist in this workspace (only chara GLBs
under upload/b4_corpus), so the W114-R2 "GLB embed first" law and the W122 semantics
walk could not be exercised on real data in this audit — flagged as untested.

**D7 — the recorded LAST5 bug class (the W116 note).**
`tools/room_cutscene_table.json` LAST5 row's own note: *"the rip-side row had
recorded the QUEUER's rates (func_800E4714's - LAST12's law, 92..341), so the PoC's
LAST5 timer floor-clamped to 92 at boot and the 4698@69 event fired at dump t~0"*
— the earlier PoC walked LAST5 on the WRONG function's rows (the 92..341 LAST12 law,
or worse, only the first driver fn's 0..68 rows per the W127/F3 "frankensteined"
merge note at WORKLOG.md:13589/14054). Any of those forms cuts the ending: a 0→68
table means frames 69–301 — 77% of the file, including the entire final shot — never
play; a 92→341 mis-attribution means the first 92 frames never play and the rates
are wrong. The current data (table + driver_semantics.json, both carrying
func_800E70F0 + func_800E7380 with the 0..68 / 69..301 split, fnGroups 0/1) is
CORRECT and re-verified by my live run; the residual risk is that the deployed room
GLBs' embeds were generated from the pre-fix table (D3/D6 staleness class).

**D8 — small verbatim deltas (documented, benign):** `Q8_TO_Q12`/
`Q12_ANGLE_NORM_S`/the origin add spell the MIPS 32-bit wrap via `uint32_t` casts
(sh1_dms.c:37-59 — same bit patterns, ISO-C-clean); `dms_fits` bounds-checks every
offset chain (the engine trusts the disc); the PoC never mutates the file so
`isLoaded` idempotence is N/A (the engine's dms.c:21-24 second-fix no-op is not
modeled — harmless because the PoC re-parses instead of re-fixing).

**D9 — `Dms_FovScaleGet` is dead in the engine** (dms.c:140-143, no callers) — the
design doc (§4.3) already says so and the PoC does not port it. The real FOV law is
`projDist → SetGeomScreen` (263 = 53.13°; `fov = 2·atan(112/projDist)`), which the
PoC implements.

**Verified-correct PoC claims** (for the record): the 44-file census ("44 DMS + 108
ANM"), the offset chains closing at EOF, `%CAM` at 0x1C+4 in all 44, the s16
store-truncation subtlety (W81-a3), the Ending-state alpha ∈ (1,2] extrapolation,
the hold-range compress law, the "last row cap = totalFrames−1" driver exit law
(A1-F1), and the LAST5 driver re-attribution (0..68 + 69..301 @ 6.8/12/6.5).

---

## 8. OPEN questions

1. **The deployed GLB embeds' freshness** — the LAST5 symptom the user reports is
   exactly what a stale `scenes[0].extras.SH1X.cutscenes.LAST5` embed (pre-W116
   rows, or only-fnGroup-0 semantics) would produce. In this workspace the GLB path
   cannot be tested (no room GLBs). Action: re-run `tools/glb_dms_embed.py` over the
   deployed corpus and diff the embedded `rows`/`semantics` against
   `room_cutscene_table.json`/`driver_semantics.json`.
2. **Where exactly did the user see the cut?** If the symptom persists on the current
   HEAD, the remaining suspects are: (a) the message-gate timing (D2) making the
   last shot *feel* cut short when the audio/subtitle layer is absent, (b) the
   `--cutscene-mode` arm choosing a stale embed (D3), or (c) an early `ended` in the
   semantics walk (a gate that stalls before fnGroup 1's steps 8–12). A
   `FOGPOC_STEPTRACE=1` run in the failing environment would decide.
3. **`Dms_KeyframeInterpGet`'s Ending state as a *feature*** — the ≤1-keyframe
   overshoot at every shot tail is engine-visible (the camera pulls through its last
   row at up to 2× row-speed before every cut). Any port that clamps α to [0,1] loses
   the exact cut dynamics; the PoC has it right, keep it.
4. **`unused_4` semantics** — census-proven to be `totalFrames`; worth upstreaming
   into the decomp's dms.h comment (currently "correlates with DMS file size") and
   dms.ksy (which has no field for it at all — the ksy `header` reads 4 u8s + u4 + …
   and actually omits/aliases `unused_4` vs `segments_offset` ordering; verify the
   ksy against the 44 files before trusting it as a spec source).
5. **The ksy's rotation instance math is wrong** (`dms.ksy:182-191`: rotation_x/y/z
   divide by `1<<8`/`1<<12`/`1<<8` — x and z should be `1<<12` like y; Q3.12 is the
   decomp's own annotation, dms.h:8). Cosmetic, but the only real bug found in the
   format docs.
6. **Multi-timer drivers** (AQRM's Timer0..3, map4_s01_2.c) — the PoC models one
   timer per file; the engine runs four interleaved on one header. If AQRM ever
   misplays in the port, this is why.
