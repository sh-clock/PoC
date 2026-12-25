# W178 / C6 — MODEL TRANSPARENCY + THE HALLWAY CUTSCENE + BORDER/FADE FORMS

Scope: per-model semi-transparency (`WorldGfx_CharaModelTransparentSet`), the HALLWAY cutscene
(map7_s02), the cutscene border/letterbox state machine (`cutscene_border.c`), the per-driver END
border-form census, and screen fades during cutscenes. **AUDIT ONLY — no code changed.**

Repos: PORT /home/z/my-project/repos/PoC (main, 9225532) · GROUND TRUTH /home/z/my-project/repos/silent-hill-decomp
Method: decomp first, then port line-by-line. Known remains honored: W170 (TransparentSet residue),
W175 Finding 4 (END border form), W170's LensFlare mid-cutscene Disable rows, W114 (light windows),
W134-A6 (border fov/letterbox class). STATUS: **COMPLETE**.

---

## A. GROUND TRUTH — THE TRANSPARENCY LAW

### A.1 `WorldGfx_CharaModelTransparentSet` (src/bodyprog/world/draw.c:1034-1070, 0x8003D468)

```c
void WorldGfx_CharaModelTransparentSet(e_CharaId charaId, bool isTransparent) // 0x8003D468
{
    s16 data[256]; RECT rect; ...
    model = g_WorldGfxWork.registeredCharaModels[charaId];
    Lm_TransparentPrimSet(model->lmHdr, isTransparent);           // (1)
    rect.x = model->texture.clutX; rect.y = model->texture.clutY; // 16x16 = 256-entry CLUT
    rect.w = 16; rect.h = 16;
    DrawSync(SyncMode_Wait); StoreImage(&rect, &data);            // read CLUT from VRAM
    for (i = 0; i < 256; i++)
        data[i] = isTransparent ? (data[i] | (1 << 15)) : (data[i] & SHRT_MAX);   // (2) STP bit
    LoadImage(&rect, &data);                                      // write CLUT back
}
```

Mechanism (three parts, no alpha value anywhere):
1. **`Lm_TransparentPrimSet`** (src/bodyprog/gfx/materials.c:18-37) walks every
   model→mesh→primitive of the chara's LM header and sets
   `prim->bits1.bits.isTransparent = isTransparent` — the GPU semi-transparency (AB) bit on the poly.
2. **All 256 CLUT entries get bit 15 (STP)** — for a CLUT texture + AB-set prim, each STP-set texel
   then blends with the framebuffer.
3. The **blend ratio** comes from the texture-page ABR bits (material `field_E` bits 5-6, written by
   `Material_FsImageApply` (materials.c:154-157) as `(blendMode & 0x3) << 5`). The blend mode per
   CHARACTER comes from `CHARA_FILE_INFOS[charaId].materialBlendMode % 4`, applied at model load
   (draw.c:1238). `e_BlendMode` (include/gpu.h:24-29): Average=0 (B/2+F/2), **Additive=1 (B+F)**,
   Subtractive=2 (B−F).

`Lm_TransparentPrimSet` has exactly ONE caller (draw.c:1044). Related:
`WorldGfx_CharaModelMaterialSet(charaId, blendMode)` (draw.c:1072-1079) re-applies a material/texture
with a chosen ABR mode; used at map7_s03_3.c:6762 right after a TransparentSet(true) with mode 0.

Relevant `CHARA_FILE_INFOS` rows (src/bodyprog/sys/chara_file_infos.c:38-46, verbatim table):
**Dahlia = Additive**, **Kaufmann = Additive**, **Alessa = Additive**, GhostChildAlessa = Additive,
Incubus/BloodyIncubator/Incubator = Additive, EndingDahlia/EndingKaufmann = Additive.
→ the ghost characters blend **ADDITIVE (B+F)** when made transparent.

### A.2 THE TRANSPARENCY CENSUS — all 11 call sites in the decomp

Character-controller sites (execute on the chara's FIRST update tick after spawn —
`Chara_Spawn` sets `model.controlState = 0` (src/bodyprog/chara/spawn.c:107), and the controller's
`if (model.controlState == None) Init()` runs it, e.g. dahlia.c:37-40):

| # | site | model | value | when it fires |
|---|------|-------|-------|---------------|
| 1 | common/characters/dahlia.c:459 (`Dahlia_Init`, `#ifdef MAP7_S02`) | Chara_Dahlia | true | 1st `Dahlia_Update` tick after any Dahlia spawn in map7_s02 |
| 2 | common/characters/kaufmann.c:439 (`Kaufmann_Init`, `#ifdef MAP7_S02`) | Chara_Kaufmann | true | 1st `Kaufmann_Update` tick after any Kaufmann spawn in map7_s02 |

Driver-case-body sites (verbatim statements):

| # | site (file:line) | driver / step | model | value |
|---|------|---------------|-------|-------|
| 3 | map6_s02/map6_s02_2.c:267 | func_800CF0B8 case 10 (map6_s02 Alessa-room scripted seq, no DMS; spawns Chara_Alessa at case 7) | Chara_Alessa | true |
| 4 | map7_s03/map7_s03_3.c:6296 | func_800E514C (LAST3+LAST4 vial path) case 26 | Chara_BloodyIncubator | false |
| 5 | map7_s03/map7_s03_3.c:6447 | func_800E514C case 48 | Chara_BloodyIncubator | true |
| 6 | map7_s03/map7_s03_3.c:6657 | func_800E62CC (ENDAA/ENDBA) case 5 | Chara_Incubus | true |
| 7 | map7_s03/map7_s03_3.c:6686 | func_800E62CC case 9 | Chara_BloodyIncubator | true |
| 8 | map7_s03/map7_s03_3.c:6714 | func_800E62CC case 11 | Chara_BloodyIncubator | false |
| 9 | map7_s03/map7_s03_3.c:6761-6762 | func_800E62CC case 19 | Chara_BloodyIncubator | true (+ `WorldGfx_CharaModelMaterialSet(..., 0)`) |
| 10 | map7_s03/map7_s03_3.c:7413 | func_800E787C (ENDAB) case 1 | Chara_BloodyIncubator | true |
| 11 | map7_s03/map7_s03_3.c:7706 | func_800E86BC (ENDBB) case 1 | Chara_BloodyIncubator | true |

(10 case-body rows = W170's residue count of 10; the two `#ifdef MAP7_S02` Init sites live in
common/characters, outside the row extractor's sweep.) There is **no un-set anywhere in map7_s02** —
Dahlia and Kaufmann stay semi-transparent for the whole overlay (every Nowhere-hospital cutscene +
gameplay), not for one cutscene only.

### A.3 THE HALLWAY CUTSCENE — decomp ground truth (map7_s02/map7_s02_2.c:2093-2257, func_800DF21C)

- **case 0** (:2107-2138): Player_ControlFreeze; `Game_TurnFlashlightOn()`; **`CutsceneBorder_ForceShow()`**
  (:2111); Screen_FadeTimestepReset (:2112); `g_SysWork.sysFlags |= SysFlag_CutsceneActive` (:2113);
  Player_EmptyWeaponHandSet; HALLWAY.DMS → FS_BUFFER_11 (:2117); **`Chara_Load(0, Chara_GhostChildAlessa,
  ..., CHARA_FORCE_FREE_ALL, NULL, NULL)`** (:2124); **`Chara_FsImageCalc(&charaTex, Chara_Dahlia, 2)`**
  (:2125 — modelIdx 2 → CLUT at (736,464), tPage 29, draw.c:995-1015); **`Chara_Load(1, Chara_Dahlia,
  &npcBoneCoordBuffer[30], 0, LM_BUFFER_2, &charaTex)`** (:2126); Chara_ProcessLoads;
  **`Chara_Spawn(Chara_GhostChildAlessa, ...)`** (:2128); **`Chara_Spawn(Chara_Dahlia, ...)`** (:2129);
  `g_SysWork.lightIntensity = Q12(0.8f)` (:2133); lightBoneCoord/lensFlareBoneCoord = NULL.
- **case 1** (:2140-2149): SetState NPC0 (GhostChildAlessa) = 6, NPC1 (Dahlia) = 25, player = 51;
  **player model hidden** (`Model_AnimFlagsClear(..., AnimFlag_Visible)` :2145).
- **case 2** (:2152): `Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, Q12(0.6f), false)` —
  black-screen reveal over 0.6 s (fadeType 0 = Black; NOT a border fade).
- **case 3/5/6**: timer 5.0 0→32, 5.0 33→59 (+autoAdvance variant); MAP_MSG 62/67 WithAudio.
- **case 4** (:2160-2164): SetState NPC0=8, NPC1=27; player model visible again.
- **case 7**: SetState NPC0=10, NPC1=12; timer=60; EventFlag_560 clear.
- **case 8/9**: MAP_MSG 68/71; timer=61.
- **case 10** (:2194-2204): **`NPC_CHARA(1).timer_C6 += dt*0.25f` AND `NPC_CHARA(0).timer_C6 += dt*0.25f`**
  (both ghosts; cap Q12(1.0) → `SysWork_StateStepReset()` = the END trigger).
- **case 11**: `Event_ScreenFadeCmd(ScreenFadeCmd_Auto, true, 0, ...)` → fade TO black.
- **case 12**: `Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, ...)` → instant black reveal.
- **default END** (:2214-2234): Player_ControlUnfreeze(false); SysWork_StateSetNext(SysState_Gameplay);
  vcReturnPreAutoCamWork(true); **`Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false)`
  (:2218) → CutsceneBorder_FadeOutStart — HALLWAY is a FADE-form END**; Chara_ModelCharaIdClear
  NPC0/1; Anim_CharaTypeAnimInfoClear; **`LensFlare_LensFlareEnable()`** (:2222);
  Game_FlashlightAttribsSet(); lightIntensity=1.0; timer=NO_VALUE; SD_Call(19);
  Player_WeaponAttackRestore; player visible.
- per-tick tail (:2237-2256): dmsRead HERO/ALESSA/DAHLIA/LIGHT/L_INT; light rotation from LIGHT→L_INT;
  `vcChangeProjectionValue(Dms_CameraTargetsGet(...))`; player rot +Q12_ANGLE(16.88°).

**THE TRANSPARENCY ANSWER (HALLWAY):** Dahlia (NPC1) is made semi-transparent **ADDITIVE (B+F)** by
`Dahlia_Init` (A.2 #1) on her first update tick after the case-0 spawn — ghost-Dahlia renders with
GPU semi-transparency (all prims AB-flagged + all 256 CLUT entries STP-set + tpage ABR-1) for the
ENTIRE cutscene. GhostChildAlessa (NPC0) is NEVER touched by TransparentSet (she renders opaque).
The case-10 "fade" is NOT transparency: `timer_C6` drives `WorldGfx_CharaDraw`'s LIGHTING DIM
(draw.c:1250-1292 — while timer≠0 the chara's world lighting dims to (1−timer)·tint, restored after
the draw): the two ghosts fade TO BLACK over 4 s at the scene's end.
W170 residue also rides here: `LensFlare_LensFlareDisable` mid-cutscene rows (NURSE2 case 4
map7_s01_2.c:445, **HALLWAY/HIDDEN1 cases 4/6**, AMUSE1 case 21 map6_s04_2.c:2619) are unmodeled
(KNOWN-REMAIN).

---

## B. GROUND TRUTH — BORDER / LETTERBOX + FADE LAWS

### B.1 The border state machine (include/bodyprog/screen/cutscene_border.h:7-16; src/bodyprog/screen/cutscene_border.c:80-183)

Enum: Reset=0, None=1, ActiveMask=0x10, FadeInStart=18, FadingIn=19, ForceShow=20, Shown=21,
FadeOutStart=22, FadingOut=23. All four `CutsceneBorder_*` are MACROS that only write
`g_SysWork.cutsceneBorderState` (header :20-33). The tick
(`Screen_CutsceneCameraStateUpdate`, cutscene_border.c:80) is called EVERY frame from
`GameState_InGame_Update` (game_sys_states.c:142) regardless of sysState:

- `vcSetEvCamRate(g_Screen_BlackBorderShade)` always (:120); BgmStatusFlag_Pause gates the draw (:122).
- FadeInStart→FadingIn: shade += dt·1.0; ≥ Q12_CLAMPED(1.0) → ForceShow; draw.
- ForceShow / FadeOutStart (:143-146): shade = Q12_CLAMPED(1.0); state++ (ForceShow→Shown stays;
  FadeOutStart→FadingOut begins the fade).
- Shown: draw.
- FadingOut: shade -= dt·1.0; ≤0 → `CutsceneBorder_Reset()`; draw.
- Reset (:164-168): shade=0, state=None, **`sysFlags &= ~SysFlag_CutsceneActive`**; return. None: return.

**Geometry** (cutscene_border.c:21-24, :27-72 + include/bodyprog/screen/data.h:11-54):
-112→−96 top, 96+(224%2)→112 bottom, x −160..160 — **16px-tall bars on the 224-row NTSC progressive
framebuffer** (the port's constants match: sh1_raster.c:1610-1620). TWO POLY_G4s per buffer, code
**0x3A = POLY_G4 + semi-transparency (AB)**; colors via `Screen_BlackBorderDraw` (:82-111):
outer color0 = shade>>4, inner color1 = shade>>5, both forced to Q8-CLAMPED at full shade (4095);
DR_MODE D_800A8E98 precedes the pair in OT bucket [4] (:174-177).

**THE ZOOM LAW (:179-182) — verbatim:**
```c
if (!(g_SysWork.sysFlags & SysFlag_CutsceneActive))
    vcChangeProjectionValue(SCREEN_GEOM_DIST + Q12_MULT(377 - SCREEN_GEOM_DIST, g_Screen_BlackBorderShade));
```
`SCREEN_GEOM_DIST` = `g_GameWork.gsScreenHeight` (NTSC; data.h:49) — 224 on the progressive NTSC
setting (the port's CUT_GEOM_DIST=224). Runs every tick while a border draws WITHOUT the cutscene
flag (i.e. the no-flag ScreenBorders class and the post-Reset fade-out ride). `Q12_CLAMPED(1.0)` =
`Q12(1.0)-1` = **4095** (fixed_point.h:319-320) — the port's CUT_Q12_CLAMPED_ONE=4095 is exact.

**Letterbox classes at START**: 44 `CutsceneBorder_ForceShow()` sites across drivers; `FadeInStart`
only via `Event_ScreenFadeCmd(Start, fadeOut=true, type 2|3, ...)` (events_util.c:249); type 3
(CutsceneBorders) additionally sets SysFlag_CutsceneActive (:251-254); the plain flag write
`sysFlags |= SysFlag_CutsceneActive` sits next to the ForceShow in ~29 drivers' case 0
(HIDDEN1 uses the raw `|= 1 << 3`, map7_s02_2.c:1837 — same flag, game.h).

### B.2 The screen-fade law (src/bodyprog/events/events_util.c:215-298; src/bodyprog/screen/fade.c:50-151)

`e_ScreenFadeType` (events_util.h:62-67): Black=0, White=1, ScreenBorders=2, CutsceneBorders=3.
- Start + fadeOut=true: type 0 → `Screen_FadeStart(false,false,false)`; type 1 → (…,true);
  type 2 → `CutsceneBorder_FadeInStart()`; type 3 → FadeInStart + SysFlag_CutsceneActive.
- Start + fadeOut=false: type 0/1 → `Screen_FadeStart(false,true,…)` (the reveal); **type 2/3 →
  `CutsceneBorder_FadeOutStart()` (:269)** — the border-retract form.
- Auto resolves the cmd from `sysStateSteps[2]`; every non-Start cmd increments step[2] (:274-277).
- Wait: types 0/1 poll `Screen_IsFadeNone/Finished`; types ≥2 poll border state None/Shown (:280-296).
- `Screen_FadeUpdate` (fade.c:50-151): timestep = authored `g_ScreenFadeTimestep` if >0, else
  `Q12(3.0)/(Fs_QueueGetLength()+1)` fading out / `Q12(3.0)` fading in (:74-81, :116-123);
  progress clamped at Q12_CLAMPED(1.0)=4095; the fade draws ONE semi-transparent TILE (code 0x62,
  2× screen size, fade.c:25-28) colored `Q12_TO_Q8(progress)`; WHITE fade = tpage 32 = ABR-1 additive,
  BLACK = tpage 64 = ABR-2 subtractive (Screen_FadeDrawModeSet, fade.c:33-43); OT bucket [5]
  (fade.c:148) — i.e. under the border [4] but over the subtitle text [6]
  (DEFAULT_TEXT_LAYER_IDX, text_draw.h — text IS washed by the fade).

### B.3 THE PER-DRIVER END BORDER-FORM CENSUS (decomp, complete)

Method: every driver function from the A1 census, spans from the file's function list, triggers =
type-2/3 fades + `CutsceneBorder_Reset`/`ForceShow`; END region = the last case label (usually
`default:`) and the case path that reaches it. (The port's shared ended edge fires the FADE form for
EVERY driver — W175 Finding 4 / W176 remain; the table below is the fix data.)

**Class 1 — FADE (border retract at END via type-2 `Event_ScreenFadeCmd(Start,false,2,…)`, →
CutsceneBorder_FadeOutStart):**

| driver | END retract site (decomp) | notes |
|---|---|---|
| OPEN | map0_s00_2.c:217 | + :207 black reveal |
| CAFE | map0_s01_events.c:457 | + :458 black |
| CAFE2 intro | map0_s01_events.c:729 (last case before default) | arm was type-3 (:601) |
| LOCKER | map1_s01.c:984 | + :985 black; arm type-3 :839 |
| CHRC | map2_s01_2.c:464 | + :462 black |
| HP1F03 | map3_s00_2.c:442 | + :441 black |
| HSPTL2 | map3_s06_2.c:375 | + :376 black |
| AQRM part 1 | map4_s01_2.c:771 (hand-off END; + :770 black) | part 2 re-arms ForceShow :825 |
| AQRM part 2 | map4_s01_2.c:1067 | + :1070 black |
| SQSU | map4_s01_2.c:1261 | + :1262 black |
| HSPTL5 | map4_s04_2.c:639 | + :640 black |
| UFO2 | map4_s05.c:467 | arm type-3 :388 |
| UFO3 | map5_s01.c:1026 | arm type-3 :859 |
| POOL1 | map5_s02_2.c:820 | |
| GARAGE1 | map5_s03_2.c:575 | |
| RSU | map6_s00.c:291 | |
| SIP | map6_s01_2.c:564 | + :563 black |
| UFO4 | map6_s01_2.c:840 | arm type-3 :758 |
| UFO5 | map6_s02_2.c:561 (last case) | + a MID retract :537 — the driver retracts/re-arms around its skip branch |
| PARK confrontation | map6_s04_2.c:2102 | + :2101 black |
| HSPTL6 | map7_s00_2.c:307 | + :308 black |
| NURSE2 | map7_s01_2.c:538 | + :548 black reveal (timestep 1.0); the literal `false` arg = type 0 |
| DRIVR | map7_s01_2.c:1745 | + :1744 black |
| NURSE2 twin | map7_s02_2.c:673 | + :683 black |
| KITCHEN1 | map7_s02_2.c:1569 | |
| HIDDEN1 | map7_s02_2.c:2053 (in func_800DE1FC's default :2046-2061 — the driver's second fn) | + :2042 black |
| HALLWAY | map7_s02_2.c:2218 | (HALLWAY is FADE — the port's ended edge is CORRECT for this driver) |
| DRIVR twin | map7_s02_2.c:2831 | + :2830 black |
| LAST12 master | map7_s03_3.c:5511 | + :5510 black (the port's sem_end cites exactly this pair) |
| ENDC | map7_s03_3.c:7192 | |
| ENDAB | map7_s03_3.c:7582 (case 35, the tail path) | the chain's END |
| ENDBB | map7_s03_3.c:7801 (case tail) | |
| ENDC2/UFO finale | map7_s03_3.c:7981 (case tail) | |
| UFO1 | map1_s03.c:1563 | arm type-3 :1507 |
| map6_s02 Alessa-room script | map6_s02_2.c:367 | (the func_800CF0B8 non-DMS seq; Alessa TransparentSet at :267) |

**Class 2 — INSTANT (`CutsceneBorder_Reset()` in the END path):**

| driver | site | NOTE |
|---|---|---|
| DWSTWY | map3_s02_2.c:365 (default :354) | matches W175 |
| **AQSH1** | map4_s01_2.c:646 (default of func_800D2408, :626-647) | **CORRECTION: W175/F4 attributed this site to AQRM. :646 is inside func_800D2408 (AQSH1, :349-671), NOT the AQRM fns (func_800D2F74 :673, func_800D3420 :787). AQRM's parts both end FADE (:771/:1067).** |

**Class 3 — LEAVE-SHOWN (no retract in the driver; the border stays Shown into the map's subsequent
event flow until a later event — e.g. the next room-entry type-2 fade — clears it):**

HSPTL3 (map3_s04_2.c default :432; last fades are case-23/24 black, :409-429), HSPTL4
(map4_s04_2.c default :410), NURSE1 (map7_s01_2.c default :378-384 — verified: unfreeze + flag set +
chara clear only), NURSE1 twin (map7_s02_2.c default :512), AMUSE1 (map6_s04_2.c default :2656-2682 —
verified), LOOKAR (map6_s04_2.c default :3351), PARK intro (map6_s04_2.c default :1988 — the Cybil
fight then runs letterboxed), PARK death (default :2384), CAFE2 death (map0_s01_events.c default
:932), + the finale hand-off sub-drivers whose own defaults retract nothing (LAST12 subA/subB,
LAST3+4, LAST5 p1, ENDAA/BA — the chain's retract comes from whichever fn ends it, Class 1).

**Class 4 — mid-cutscene border events (not END):**
- AQRM part-1 hand-off retract (:771) + part-2 re-arm (:825 ForceShow).
- AMUSE2's retract at case 43 (map6_s04_2.c:3120) BEFORE the AMUSE2B DMS swap (:3018) — the AMUSE2B
  tail then runs WITHOUT bars and its default (:3147) retracts nothing.
- UFO5's early retract (:537) around the skip branch.
- The phone call's instant `CutsceneBorder_Reset()` at map1_s02.c:912 (case 28 — the mid-cutscene warp
  reset; the driver's fade retract fired earlier at :864; its END is a plain black reveal :917).
  W175's "mid-cutscene warp reset, not an END" reading: CONFIRMED (the enclosing fn is
  MapEvent_CutscenePhoneCall, not a DMS-driver fn).

---

## C. PORT ANALYSIS

### C.1 Transparency — NOT MODELED (the HALLWAY symptom's root)

- `grep -ri transparent/alpha/semi` over PoC src/sh1_scene.c, sh1_anm.c, sh1_render.c, sh1_dms.c,
  sh1_mapdata.c: every hit is (a) the STATIC per-material `alphaMode` (0=OPAQUE/1=MASK/2=BLEND,
  sh1_scene.c:61, consumed at sh1_sh1x_ot.c:261-268 / sh1_water.c:4790-4799), (b) the anim keyframe
  interpolation `alpha` (sh1_anm.c:294/406-583), (c) the timer_C6/fog DIM factors, or (d) the room
  fog/water STP law (sh1_raster.c:1091-1405). **Zero hits for `WorldGfx_CharaModelTransparentSet` /
  a runtime per-model semi-transparency toggle — in src/ AND tools/.**
- The row extractor: `rg TransparentSet tools/` → NO matches (W170's residue of 10 unmatched
  case-body statements — the extractor has no row kind for it). KNOWN-REMAIN (W170 next-wave list
  item (f)); this audit supplies the missing consumer trace: the consumer is the RENDERER, and the
  exact engine law is §A.1 (prim flag + full-CLUT STP rewrite + per-chara ABR from
  CHARA_FILE_INFOS).
- The GLB factory bakes the STATIC flag only: `tools/ilm2gltf.py:1220-1228` keys each texture
  variant on `(clut, tpage, prim.is_transparent)` — the ILM file's shipped per-prim value, decoded
  by `ipd2gltf.py:5237-5284` (`stp=1: STP-bit texel → alpha 127`). The engine's runtime flip (ALL
  prims + ALL 256 CLUT entries STP) has no port analog, and the stp=1 variant for Dahlia's material
  is not even emitted unless her ILM ships the flag set (it cannot: Dahlia is opaque in every map
  except map7_s02 — the flag is a RAM edit at runtime).
- Consequence in HALLWAY: Dahlia (and Kaufmann in every other map7_s02 cutscene — KITCHEN1/HIDDEN1/
  DRIVR twin all spawn him) renders fully OPAQUE in the port. Ghost-child Alessa renders opaque —
  that part matches the engine. The case-10 fade-to-black IS modeled (see C.4).

### C.2 The border machine port (src/sh1_raster.c:1537-2083) — verbatim

- The state enum (:1622-1633), trigger macros (:1685-1693), `Screen_BlackBorderDraw_stash`
  (:1718-1727: color0=shade>>4, color1=shade>>5, the 4095 special case), and
  `sh1_cutscene_border_tick` (:1734-1810) match cutscene_border.c field-for-field, incl.
  `CUT_Q12_CLAMPED_ONE = 4096-1` (:1682 — fixed_point.h:319-320 exact), the BgmStatusFlag_Pause gate
  and the double-buffer pair documented as having "no PoC analog" (single-buffered), and the ZOOM
  LAW (:1802-1808) verbatim with the flag gate + `sh1_vcam_change_projection_value` (W134-A6/D1
  consumer).
- The draw: bucket [4] border < [5] fade < [6] text (W117 order, :2085+, with the W96 bottom-bar
  gradient fix and the ABR-2 subtractive row blend + dither) — matches cutscene_border.c:174 /
  fade.c:148 / text_draw.h's layer law.
- The START letterbox class table (src/sh1_cutscene_border_tab.h, 44 rows) + its extractor
  `tools/gen_cutscene_border_tab.py` (sweeps the decomp drivers; LAST-arm-before-first-DMS-feed
  rule; flag matched in both write idioms; continuation rows inherit) — **independently
  re-verified**: HALLWAY = FORCESHOW+flag (map7_s02_2.c:2111+2113 ✓), NURSE2 = NONE (its case 0 is
  the black reveal only, map7_s01_2.c:427 ✓), CAFE2/LOCKER/PARK/UFO1-5 = FADEIN (type-3 / type-2
  entry arms ✓), AMUSE1 = FORCESHOW after a case-0 type-2 (map6_s04_2.c:2464→:2477 ✓).
  `sh1_cutscene_presentation_boot` (:2053-2083) arms the class + flag + the map0_s00-family
  black-fade boot chain for non-FADEIN rows.

### C.3 The fade machine port — verbatim

`sh1_screen_fade_tick` (sh1_raster.c:1815-1891) = fade.c:50-151 verbatim (state packing
`CUT_SCREEN_FADE_STATUS`, timestep table incl. the queue-length form with `queueLength=0` fed by the
caller, the 4095 clamp, TILE color `progress>>4`, the Reset flows). `sh1_cutscene_event_fade_cmd`
(:1962-1986) = events_util.c:215-298 incl. the A2-F4 fix (`if (fadeType != 2)` writes the timestep —
events_util.c:232-235). `sh1_gamestate_ingame_reveal` (:1945-1949) = game_sys_states.c:79-81
(the state-entry reveal after every cutscene end — the W148 law).

### C.4 HALLWAY's rows in the port (verified present + correct)

- `src/sh1_dms_dr_tab.h:6459` (HALLWAY driver row): 2 timerC6 rows, 4 fades, 3 animFlags,
  2 dmsReads (HERO + the ALESSA/DAHLIA tracks — 38+2), 6 stepInc, 1 stepReset, heroRotY present,
  lightInts 2, lensFlare 1 (the END enable), 6 msgs. (The row also counts 5 spawn entries vs the
  engine's 2 `Chara_Spawn` calls at case 0 (map7_s02_2.c:2128-2129) — the extra entries are the
  extractor's slot-seeding family (W170's domain), NOT re-reported here.)
- The 4 fade rows (k_semCFades+69..72, :3510-3513): step 2 `Start/false/0/0.6→2457Q12` ✓
  (map7_s02_2.c:2152), step 11 `Auto/true/0` ✓ (:2207), step 12 `Start/false/0` ✓ (:2211),
  step −1 `Start/false/2` ✓ (:2218 — the END retract row; see D3 on its consumer).
- timer_C6: `sh1_anm.c:4098-4151` (the fade surface, per-instance write + per-item lookup) +
  `sh1_render.c:604-613` (the item-draw consumer) implement draw.c:1250-1292's LIGHTING DIM
  ((1−timer)·worldTint while timer≠0 — a dim to black, NOT alpha). The port's rows for HALLWAY
  (2 rows: NPC0+NPC1, 0.25/s, cap 1.0, fires stepReset) match map7_s02_2.c:2194-2203.
- W170's dmsRead slot-seeding fix (HALLWAY case 1's "ALESSA"/"DAHLIA" tracks) already landed
  (PR #829) — Dahlia/GhostChildAlessa animate (not re-reported).

### C.5 The END border form in the port (the W175 F4 remain + new fix data)

Two consumers fire the SAME hardcoded fade form at the ended edge:
- `src/sh1_dms.c:5939-5942` (sem_end item 4: `sh1_cutscene_event_fade_cmd(1, 0, 2, 0)` — cites
  map7_s03_3.c:5511);
- `src/sh1_playback_selfview.c:642-658` (the selfview player's ended edge, border-state-guarded;
  its comment cites "map3_s02_2.c:365 DWSTWY / map4_s01_2.c:646 AQRM; W176 remains").
The per-driver -1 fade rows exist in the table (e.g. HALLWAY's `{ -1, 0, 0, 0, 2, ... }` at
sh1_dms_dr_tab.h:3513) but the walk never enters step −1 — the hardcoded fire is what runs. Net
engine-form errors vs the decomp census (§B.3): INSTANT (DWSTWY, AQSH1) gets a fade; the
LEAVE-SHOWN class (HSPTL3/HSPTL4/NURSE1/NURSE1t/AMUSE1/LOOKAR/PARK-intro/PARK-death/CAFE2-death…)
gets a retract the engine never runs in the driver.

---

## D. FINDINGS (numbered; port cite + decomp cite; confidence)

- **D1 — CRITICAL (the HALLWAY symptom's root), KNOWN-REMAIN (W170) with the consumer trace now
  closed.** Per-model semi-transparency is unmodeled in the port: no runtime equivalent of
  `WorldGfx_CharaModelTransparentSet` (decomp draw.c:1034-1070 + materials.c:18-37; 11 call sites —
  §A.2). Port: no hits in src/ or tools/; the converter bakes only the static ILM prim flag
  (tools/ilm2gltf.py:1220-1228, :1416-1431) — the runtime flip (all prims + all-256-CLUT STP) has no
  data or code path. In HALLWAY, Dahlia must render ADDITIVE semi-transparent (ABR-1;
  CHARA_FILE_INFOS Dahlia = BlendMode_Additive, chara_file_infos.c:38) for the whole cutscene
  (Dahlia_Init via dahlia.c:37-40+458-460, MAP7_S02-only) — the port renders her opaque. Same law
  unmodeled for: Kaufmann in map7_s02 (kaufmann.c:439), the Alessa ghost (map6_s02_2.c:267), and
  the 8 ending Incubator/Incubus toggles (map7_s03_3.c:6296-7706). Confidence: HIGH.
- **D2 — CORRECTION to W175 Finding 4's attribution.** The second INSTANT-Reset END is **AQSH1**
  (func_800D2408's default, map4_s01_2.c:626-647, Reset at :646), NOT AQRM — :646 lies inside
  func_800D2408 (:349-671); the AQRM fns start at :673/:787 and BOTH end with the FADE form
  (:771, :1067). The port's own comment at sh1_playback_selfview.c:627-628 carries the wrong
  attribution ("map4_s01_2.c:646 AQRM"). Confidence: HIGH (function spans verified from the file's
  own function list).
- **D3 — The END-form census (new fix data for the W175/W176 remain).** THREE engine END forms, not
  two: FADE (~31 drivers + the finale chain heads), INSTANT Reset (DWSTWY map3_s02_2.c:365; AQSH1
  map4_s01_2.c:646), and LEAVE-SHOWN — no retract at all (HSPTL3 map3_s04_2.c default :432; HSPTL4
  map4_s04_2.c :410; NURSE1 map7_s01_2.c :378-384; NURSE1t map7_s02_2.c :512; AMUSE1
  map6_s04_2.c :2656-2682; LOOKAR :3351; PARK intro :1988; PARK death :2384; CAFE2 death
  map0_s01_events.c :932; + the finale hand-off sub-drivers). The port fires the fade form for
  EVERY driver (sh1_dms.c:5942 + sh1_playback_selfview.c:658). KNOWN-REMAIN (W175 F4/W176) — but
  the fix needs the three-way table, not a two-way one. Confidence: HIGH.
- **D4 — MID-cutscene border events unmodeled.** The AQRM part-1 hand-off retract (:771) + part-2
  re-arm (:825); AMUSE2's case-43 retract before the AMUSE2B swap (map6_s04_2.c:3120 — the AMUSE2B
  tail then runs borderless); UFO5's early retract (:537); the phone call's instant mid-cutscene
  Reset (map1_s02.c:912). The port's per-step fade rows DO exist for these steps (extracted
  verbatim), so a mid-cutscene type-2 row fires CutsceneBorder_FadeOutStart — spot-check passed for
  the rows' presence (HALLWAY rows verified at C.4); the AMUSE2 case-43 row + the part-1 hand-off
  need the same row-level verification during the fix. Confidence: MEDIUM (rows present; not all
  individually re-fired in a live run).
- **D5 — MINOR: the boot black-fade chain is the map0_s00 family form for every FORCESHOW/NONE
  row.** `sh1_cutscene_presentation_boot` (sh1_raster.c:2077-2082) arms Screen_FadeTimestepReset +
  one park tick + the Q12(3.0) type-0 reveal at boot for every non-FADEIN cutscene — the engine's
  case-0 forms VARY (HALLWAY parks black with NO reveal at case 0 — its reveal is case 2's 0.6 s
  row at map7_s02_2.c:2152; KITCHEN1/HSPTL6/etc. use Auto/false/0 at their own steps). The port's
  boot reveal (3.0 s starting at t=0) can show early frames the engine keeps black. The per-step
  rows re-fire with the right parameters at the right steps, so the divergence is the boot window
  only. Not in the WORKLOG's known list. Confidence: MEDIUM (needs a live A/B to size the visual
  delta; the law texts are verified).

## E. VERIFIED-CLEAN (re-verified this audit, no action)

1. The border state machine port (sh1_raster.c:1616-1810) — enum/macros/shade law/4095 clamp/zoom
   law verbatim vs cutscene_border.c:80-183 + fixed_point.h:319-320.
2. The border draw: geometry (−112/−96/96/112, 320 wide), color law (shade>>4 / shade>>5), the
   0x3A AB poly + DR_MODE + OT bucket [4] model, the W117 text[6]→fade[5]→border[4] order
   (cutscene_border.c:174, fade.c:148, text_draw.h).
3. The screen-fade machine (sh1_raster.c:1815-1891) vs fade.c:50-151 — states, timestep table, TILE
   color, additive/subtractive draw modes; `sh1_cutscene_event_fade_cmd` vs events_util.c:215-298
   incl. the A2-F4 timestep gate.
4. The START letterbox-class table (sh1_cutscene_border_tab.h, 44 rows) + gen_cutscene_border_tab.py
   sweep law — re-verified against the decomp (HALLWAY/NURSE2/CAFE2/AMUSE1/PARK/UFO spot checks).
5. HALLWAY's own rows in the port: the 4 fades (incl. the 0.6 s reveal and the END type-2), the
   2 timerC6 ramps (0.25/s cap 1.0 stepReset), spawns, dmsReads, heroRotY (+16.88°), lightIntensity
   0.8 (W114), player visibility toggles.
6. timer_C6 semantics: the port's W148 dim = the engine's WorldGfx_CharaDraw lighting dim
   (draw.c:1250-1292) — a fade-to-black, not alpha; correctly NOT conflated with transparency.
7. The state-entry reveal (sh1_gamestate_ingame_reveal = game_sys_states.c:79-81) rides the ended
   edge — the W148 law, present.
8. HALLWAY's END border form: the port fires the FADE — and HALLWAY IS a FADE-form driver
   (map7_s02_2.c:2218). Correct for this driver.

## F. QUESTIONS

1. Does the CI-built map7_s02 room GLB carry a stp=1 texture variant for the Dahlia material at
   all? (ilm2gltf.py emits only the static per-prim variant; if the DARIA ILM ships
   isTransparent=0 prims — expected, since Dahlia is opaque in every map but map7_s02 — the
   transparent ghost has NO data path today: the fix needs both a converter variant (or a runtime
   alpha override) and a driver-row kind. Please confirm the DARIA GLB's `sh1xStp` extras.)
2. For the LEAVE-SHOWN class: in the port's single-cutscene player the cutscene freezes at the
   last frame after the end — should the ended edge for those drivers keep the bars (engine-true,
   frozen letterbox) or retract (current)? An owner decision is needed before the row-kind fix.
3. The AMUSE2 case-43 retract + AQRM part-1 hand-off retract/re-arm (D4): should the mid-cutscene
   border rows be re-fired in a live run as part of the W175-class fix, or covered by the same
   row-kind wave (recommend the latter — one row kind, all sites)?
4. Is the boot black-fade chain's 3.0 s universal reveal (D5) intentional (the "map0_s00 family
   form" per W134-A6/D2's comment) or a simplification the row engine should own (park black, let
   the driver's own reveal row fire)?
