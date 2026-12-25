# W178 / V2 — VERIFICATION of C6 (transparency + border forms)

Role: V2 verification agent, wave W178. RESEARCH ONLY — nothing modified, committed, or pushed.
Verdicts decide what ships. Every decomp line re-read with full context; every port/GLB claim re-derived
from the artifacts themselves (incl. two freshly-built chara GLBs in /tmp — the converter run is
side-effect-free research; no repo file touched).

Repos: PORT /home/z/my-project/repos/PoC (main, 9225532) · GROUND TRUTH
/home/z/my-project/repos/silent-hill-decomp. Local GLB sets /home/z/my-project/w103/scratch-g/glbs_all/,
w103/d-rooms/, w103/b-ev/rip498/ (rooms); chara GLBs: none shipped locally — built for this audit from
PoC input/chara (the CDN https://cdn.storage-index.workers.dev/?dir=%2Fsh1%2FCHARA carries only the raw
ILM/TIM/ANM trio, same bytes as input/chara/ — verified by directory listing; no upstream GLB exists).

---

## D1 — per-model semi-transparency unmodeled (the HALLWAY root) — **CONFIRMED, with 2 material amendments + 1 scope expansion**

### Verdict

CONFIRMED that the port has no analog of `WorldGfx_CharaModelTransparentSet` and renders every chara
without ABR blending; the HALLWAY symptom (Dahlia opaque) is real. AMENDED details: census row #10 is
**case 17** of func_800E787C (not case 1), and the "10 case-body rows" parenthetical is 9 (8 in
map7_s03_3.c + 1 in map6_s02_2.c; the total of 11 is right). EXPANDED scope: the defect ALSO covers the
**file-shipped** ghost class — GhostChildAlessa (TAR), Incubator (MAR), BloodyIncubator (BAR) ship
AB-flagged prims + STP-set CLUTs in the ILM/TIM themselves, and C6's "GhostChildAlessa renders opaque —
that part matches the engine" is **wrong**: on hardware she renders ~96% semi-transparent ADDITIVE
(467/467 prims AB + 154/160 used-CLUT entries STP-set, measured below). In HALLWAY the engine shows TWO
additive ghosts, not one.

### (a) The decomp law — verified verbatim

**draw.c:1034-1070** (`WorldGfx_CharaModelTransparentSet`, 0x8003D468): two writes, no alpha value:

```c
model = g_WorldGfxWork.registeredCharaModels[charaId];
Lm_TransparentPrimSet(model->lmHdr, isTransparent);            // (1)
rect.x = model->texture.clutX; rect.y = model->texture.clutY;  // 16x16 = 256 entries
rect.w = 16; rect.h = 16;
DrawSync(SyncMode_Wait); StoreImage(&rect, &data);
for (y=0,i=0; y<16; y++) for (x=0; x<16; x++,i++)
    if (!isTransparent) data[i] &= SHRT_MAX; else data[i] |= 1 << 15;   // (2) STP bit
LoadImage(&rect, &data);
```

**materials.c:18-37** (`Lm_TransparentPrimSet`): walks every model→mesh→primitive of the chara's LM
header — `prim->bits1.bits.isTransparent = isTransparent` (bit 15 of the u16 at prim offset 0x6,
model.h:29-38). → the flag applies to the **WHOLE model** (every prim of the charaId's registered
model), not per-primitive subsets.

**How the draw path consumes it** — `func_8005AC50` (bodyprog_80056D8C.c:1896, the chara/skin mesh
packet builder; called from `func_8005A21C` :1630, which `func_80057090` (Model_Draw) dispatches to for
`field_B_0` models — **all chara ILM models have field_B_0 set**, measured: DARIA 22/22, KAU 23/23,
TAR 19/19, AR 21/21, BOS 24/24, BAR 25/25, MAR 25/25, HERO 23/23):

```c
poly.gt3->code = ((prim->bits1.flags >> 15) * 2) | 0x34;   // :1968  (0x34 opaque / 0x36 AB)
poly.gt4->code = ((prim->bits1.flags >> 15) * 2) | 0x3C;   // :2027  (0x3C opaque / 0x3E AB)
```

i.e. the prim flag becomes the GPU semi-transparency (AB) bit on the poly command. (`Gfx_MeshDraw`
:851/:1153 branches on the same bit for the ROOM path's OT priority/veil ordering.)

**The blend ratio (ABR)** is NOT in the call: it comes from the tpage bits of `s_Material::field_E`,
written by `Material_FsImageApply` (materials.c:153-157):

```c
mat->field_E = ((image->tPage[0] & 0x3) << 7) | ((blendMode & 0x3) << 5) | ...  // ABR = bits 5-6
```

with the per-CHARACTER blend mode applied at model load (draw.c:1238):
`Lm_MaterialFileIdxApply(model->lmHdr, ..., CHARA_FILE_INFOS[model->charaId].materialBlendMode % 4);`
`e_BlendMode` (gpu.h:24-29): Average=0, **Additive=1 (B+F, ABR-1)**, Subtractive=2. CHARA_FILE_INFOS
(chara_file_infos.c): Dahlia :38 Additive, Kaufmann :46 Additive, Alessa :42 Additive,
GhostChildAlessa :43 Additive, Incubus :30 Additive, Incubator :44 Additive, BloodyIncubator :45
Additive, EndingDahlia :39 / EndingKaufmann :47 Additive — every TransparentSet target is ABR-1, EXCEPT
the one `WorldGfx_CharaModelMaterialSet(Chara_BloodyIncubator, 0)` (map7_s03_3.c:6762, the only call
site in the maps) which re-applies her material with **ABR-0 Average** after making her transparent
(map7_s03_3.c:6761-6762).

**The texel gate**: for CLUT textures an AB-flagged poly only blends texels whose CLUT entry carries the
STP bit (bit 15) — hence the full-CLUT rewrite (2). 0x0000 entries are skipped entirely on 4bpp CLUT;
after the rewrite every entry is STP-set, so every non-hole texel blends additively.

### (b) The census — 11 sites, exact

`rg WorldGfx_CharaModelTransparentSet src/` → 11 call sites + the definition. All re-read:

| # | site | verified context |
|---|------|------------------|
| 1 | dahlia.c:459 (`Dahlia_Init`, `#ifdef MAP7_S02` :458-460) | fires when `Dahlia_Update` sees `controlState == DahliaControl_None` (dahlia.c:37-40); `Chara_Spawn` sets `controlState = 0` (spawn.c:107) → first post-spawn tick, any Dahlia spawn in the map7_s02 overlay. MAP7_S02-only ✓ |
| 2 | kaufmann.c:439 (`Kaufmann_Init`, `#ifdef MAP7_S02` :438-440) | same law for Kaufmann ✓ |
| 3 | map6_s02_2.c:267 — func_800CF0B8 (starts :148) case 10, `Chara_Alessa, true` (Alessa spawned at :231) ✓ |
| 4 | map7_s03_3.c:6296 — func_800E514C (starts :6111) case 26, BloodyIncubator, **false** ✓ |
| 5 | map7_s03_3.c:6447 — func_800E514C case 48, true ✓ |
| 6 | map7_s03_3.c:6657 — func_800E62CC (starts :6601) case 5, **Incubus**, true ✓ |
| 7 | map7_s03_3.c:6686 — func_800E62CC case 9, true ✓ |
| 8 | map7_s03_3.c:6714 — func_800E62CC case 11, **false** ✓ |
| 9 | map7_s03_3.c:6761-6762 — func_800E62CC case 19, true **+ MaterialSet(...,0)** ✓ |
| 10 | map7_s03_3.c:7413 — func_800E787C (ENDAB, starts :7253) **case 17** (AMENDMENT: not case 1), true ✓ |
| 11 | map7_s03_3.c:7706 — func_800E86BC (ENDBB, starts :7660) case 1, true ✓ |

No un-set anywhere in map7_s02 (the only `false` sites are :6296/:6714 in map7_s03_3) — Dahlia/Kaufmann
stay semi-transparent for the whole overlay ✓. The 8 map7_s03_3.c sites = the "8 ending
Incubator/Incubus toggles" ✓.

### (c) The DATA question — answered from freshly-built GLBs

No chara GLBs ship anywhere (CDN CHARA dir = raw ILM/TIM/ANM only; repo has none prebuilt; the runtime
stages `glbs_chara/<STEM>.glb`, sh1_main.c:5678-5688). Built DARIA.glb and TAR.glb with the current
converter (`tools/ilm2gltf.py --ilm input/chara/*.ILM --tim ... --anm ... --chara <row>`):

- **DARIA.glb** (Dahlia): 11 materials, ALL `alphaMode BLEND`, extras
  `{sh1xPalRow, sh1xPalX, sh1xStp: 0, sh1xMaterialIdx, sh1xBlendMode: "BlendMode_Additive"}`.
  **No stp=1 texture variant exists** — DARIA.ILM ships `is_transparent=0` on **0/437** prims, and
  DARIA.TIM's used CLUT rows carry **0/176 STP-set entries**. The runtime flip's data path is absent.
- **TAR.glb** (GhostChildAlessa): 10 materials, ALL `sh1xStp: 1`,
  `sh1xBlendMode: "BlendMode_Additive"`; the emitted PNGs decode **all texels alpha 127** (image 0:
  32768/32768 texels at 127). The file-shipped ghost data IS present in the GLB.
- ILM prim census (converter's own parser): DARIA 0/437, KAU 0/508, AR 0/483, TAR **467/467**,
  BOS **20/395**, BAR **369/369**, MAR **369/369** AB-flagged.
- TIM used-CLUT STP census: DARIA 0/176, KAU 0/192, AR **154/160**, TAR **154/160**, BOS 80/96
  (row 0: 0/16), BAR **128/128**, MAR **128/128**.

So: **the GLBs carry the ABR select (`sh1xBlendMode`) and the STP texture classes where the file ships
them; what is missing is (1) any runtime consumer of `sh1xStp`/`sh1xBlendMode` (zero hits in src/ —
sh1_sh1x_ot.c:261-268 parses only `alphaMode`), (2) a per-model "transparent" flag + the runtime
"treat all texels STP-set" flip for DARIA/KAU/AR-class chars, and (3) the driver-row trigger.** A
converter change is NOT required for correctness (see fix spec); an optional stp=1 duplicate-variant
emission would also work but is redundant with a runtime remap.

### (d) The port's render path — where the fix applies

- Chara GLBs merge into the host room Scene as DrawItems (sh1_chara_add, sh1_anm.c:2801; staged by
  sh1_main.c:5636-5704 from `glbs_chara/<STEM>.glb`).
- The single pass-select site: **sh1_water.c:4796-4799**
  `quadPass = m->waterLive ? RP_SUB_TEX : m->waterAdd ? RP_ADD_TEX : (alphaMode==0 ? RP_OPAQUE :
  alphaMode==1 ? RP_MASK_TEX : RP_BLEND_TEX)`. Chara materials are all `alphaMode BLEND` →
  **RP_BLEND_TEX = per-texel binary alpha** (sh1_raster.c:1089-1116: ta==0 hole, ta>0 **opaque**) —
  no ABR blend for ANY chara, matching C6's "renders her opaque" (punch-through opaque).
- `raster_tri` (sh1_raster.c:567+) implements **ABR-1** `RP_ADD_TEX` (:1318+, min(31,B5+F5), two-step
  dither form) with the exact STP gate (`pass==RP_ADD_TEX && ta>=128` → opaque STP-clear write :1254,
  else blend; ta==0 hole) and **ABR-2** `RP_SUB_TEX` (:1399+). ABR-0/ABR-3 are NOT in raster_tri
  (the file's own W141-R6 annotation :388-404); all four modes exist only in `fire_abr`
  (sh1_render.c:1940) for the particle blitters. So "the raster has ABR 0-3 verbatim" is true of the
  codebase, not of raster_tri — the fix needs only ABR-1 (all 11 targets) plus ABR-0 for the one
  MaterialSet site.
- `rg TransparentSet tools/ src/` → no hits (only ILM-bit docstrings). The extractor has no row kind.

### MINIMAL FAITHFUL FIX SPEC (D1) — spec only, no code changes

1. **Row kinds** (tools/gen_cutscene_drivers.py + sh1_dms_dr_tab.h):
   a. `charaTransparent {fnGroup, step, chara, bool}` — extracted verbatim from the 9 case-body sites
      (#3-#11). Consumer: sets the per-chara flag at that step (true/false both).
   b. `charaMaterialSet {fnGroup, step, chara, blendMode}` for map7_s03_3.c:6762 (blendMode 0=Average).
   c. The 2 Init-class sites (Dahlia/Kaufmann in map7_s02) do NOT need rows: fire them at spawn time —
      when the walk stages/spawns a chara whose (overlay==map7_s02, charaId∈{Dahlia, Kaufmann}), set
      the flag (engine-true: Init runs on the first update tick after the spawn; spawn-time is
      frame-equivalent).
2. **Runtime state**: a per-chara-instance `transparent` flag on the AnmChara registry (engine-true
   granularity: per registered chara MODEL, draw.c:1043). Exposure to draw: mark every MaterialInfo the
   chara GLB merged (or every DrawItem of that instance) with `forceStp + blendMode`.
3. **Renderer application** (the one site): sh1_water.c:4796-4799 —
   `if (transparent) quadPass = (blendMode==1 ? RP_ADD_TEX : blendMode==2 ? RP_SUB_TEX : <ABR-0 pass>)`,
   and remap the texel class for the transparent draw: `ta>0 → blend class` (e.g. treat ta==255 as
   127), so every non-hole texel blends — exactly the engine's all-256-entry CLUT rewrite. For ABR-0
   Average (the single :6762 site): add the B/2+F/2 branch (fire_abr's mode-0 form) and note the hole
   divergence decision: engine 0x0000→0x8000 makes black texels HALVE the background, an alpha-0 hole
   leaves it — for ABR-1 additive both are output-identical (add 0), so the divergence only matters for
   the one ABR-0 site.
4. **File-shipped ghosts** (TAR/BAR/MAR + BOS's 20): same pass-select change keyed on the GLB's own
   `sh1xStp`/`sh1xBlendMode` extras (parse them in sh1_sh1x_ot.c next to alphaMode): a material with
   stp=1 + Additive draws RP_ADD_TEX (its alpha-127 texels then blend; no texture change needed).
5. **Tests**:
   a. HALLWAY E2E render diff: stage glbs_chara (build via
      `python3 tools/ilm2gltf.py --all-chara input --outdir glbs_chara`), run the cutscene player on
      map7_s02 HALLWAY, capture a mid-cutscene frame (post case-4, pre case-10 so the timer_C6 dim is
      0). Assert (i) Dahlia's silhouette region = background + texel ≥ background-only reference
      (additive monotone-brighter signature), (ii) GhostChildAlessa the same (the expanded scope),
      (iii) the same frame with the flag forced off regresses to the current opaque output (A/B).
   b. Unit: the ta-remap law — a DARIA material with forceStp renders RP_ADD_TEX with every non-hole
      texel blended; ta==0 stays a hole.
   c. Ending spot-checks: BAR toggle false at case 26 (:6296) → opaque; true at case 19 (:6761) with
      the MaterialSet(0) row → ABR-0 average blend (hole-class decision documented).

---

## D2 — the AQSH1/AQRM attribution correction — **CONFIRMED**

map4_s01_2.c function spans (from the file's own declarations): `func_800D2408` :349-671,
`func_800D2F74` :673, `func_800D3420` :787. The `CutsceneBorder_Reset()` at **:646** sits in
func_800D2408's `default:` clause (:626-647) — and func_800D2408 loads **FILE_ANIM_AQSH1_DMS**
(:376-377 area, rel. :28 of the fn) → **the 2nd INSTANT-Reset END is AQSH1, not AQRM**. AQRM's two fns
both end with the FADE form (p1 default :761-775: type-2 at **:771** + type-0 :770; p2 default :1057-1077:
type-2 at **:1067** + type-0 :1070 — re-read verbatim). The port's own comment carries the wrong
attribution: sh1_playback_selfview.c:627-628 "map4_s01_2.c:646 AQRM". DWSTWY's INSTANT verified:
map3_s02_2.c:365 `CutsceneBorder_Reset()` in the `default:` (:354-373). W175/F4 amendment CONFIRMED.

---

## D3 — three engine END border forms — **CONFIRMED** (14 drivers sampled across the 3 classes)

Sampled ≥6 per the brief; all re-read with context:

**Class FADE (type-2 `Event_ScreenFadeCmd(Start,false,2,…)` → CutsceneBorder_FadeOutStart at END):**
HALLWAY map7_s02_2.c:2218 (default :2214-2234) ✓ · CAFE map0_s01_events.c:457 (default :452-460) ✓ ·
SIP map6_s01_2.c:564 (default :563+564) ✓ · NURSE2 map7_s01_2.c:538 (+ the `false`-arg type-0
timestep-1.0 reveal at :548) ✓ · AQRM p1 :771 ✓ · AQRM p2 :1067 ✓. (Class size: C6's table enumerates
~31-35 driver rows; the port's own table holds 41 step-−1 fade rows of which 27 are type-2 border
retracts + 14 type-0 black reveals — consistent with a large FADE majority; count approximate.)

**Class INSTANT (`CutsceneBorder_Reset()` in the END path):** DWSTWY map3_s02_2.c:365 ✓ ·
AQSH1 map4_s01_2.c:646 ✓. (Exactly 2 — matches C6's corrected census; D2 verified above.)

**Class LEAVE-SHOWN (default retracts NOTHING — unfreeze/state/flags only):**
HSPTL3 map3_s04_2.c:432-443 ✓ · NURSE1 map7_s01_2.c:378-384 ✓ (verified verbatim: no unfreeze even —
just state set + flag + chara clear + SD_Call) · AMUSE1 map6_s04_2.c:2656-2682 ✓ · LOOKAR
map6_s04_2.c:3351-3359 ✓ · PARK intro :1988-1998 ✓ (spawns MonsterCybil, no retract — the Cybil fight
then runs letterboxed) · CAFE2 death map0_s01_events.c:932-937 ✓. Finale sub-drivers not individually
re-read (consistent with the port's −1-row census; left to the fix wave as C6 itself notes).

**Port state — both single-form sites verified verbatim:**
- sh1_dms.c:5939-5942 — the ended-edge item 4: `sh1_cutscene_event_fade_cmd(1, 0, 2, 0)`
  (Start/false/type-2), citing map7_s03_3.c:5511; fired for EVERY driver.
- sh1_playback_selfview.c:642-658 — the selfview ended edge: same type-2 fade, border-state-guarded
  (`FadeInStart|FadingIn|ForceShow|Shown`), comment carries the wrong AQRM attribution (:627-628).
- The per-driver −1 rows DO exist (sh1_dms_dr_tab.h k_semCFades; e.g. HALLWAY
  `{ -1, 0, 0, 0, 2, 0, 0, -1 }` at :3513; AQRM p1 `{-1,0,0,0,2,...}` :3453, p2 :3460) but
  `sem_fade_at` matches by exact step and the walk's ended edge (semStep=-1 → the hardcoded chain)
  never consults them — C6's claim confirmed structurally.

**MINIMAL FAITHFUL FIX SPEC (D3):** add a per-driver (per fnGroup) END-border-form enum to the table —
`FADE | INSTANT | LEAVE` — extracted by the same default-clause sweep that produced the fade rows
(INSTANT = `CutsceneBorder_Reset()` in the default/END path; FADE = the type-2/3 fade row already
present; LEAVE = neither). Change the two ended edges to consume the form: FADE → current
`sh1_cutscene_event_fade_cmd(1,0,2,0)`; INSTANT → `CutsceneBorder_Reset()` (the port's own verbatim
macro, sh1_raster.c:1686 — the Reset tick then clears SysFlag_CutsceneActive itself, the
cutscene_border.c:164-168 law); LEAVE → no border write (the bars stay; the frozen-letterbox vs retract
owner decision from C6's F-2 stands — the table makes either choice one row). The 14 type-0 −1 rows
(black reveals at END) should fire from the same row data. Regression test: per-class ended-edge frame
assertions (DWSTWY/AQSH1 bars gone same-frame; HSPTL3/NURSE1/AMUSE1/LOOKAR/PARK-intro/CAFE2-death bars
present at the last frame; HALLWAY unchanged).

---

## D4 — mid-cutscene border events — **CONFIRMED with one amendment (AMUSE2 step/order)**

1. **AQRM p1 hand-off** — p1 default :761-775: type-0 black :770 + type-2 border retract **:771**;
   p2 case 0 :822-825: `CutsceneBorder_ForceShow()` **:825** (+ SysFlag_CutsceneActive :845). ✓
   Port: p1's −1 type-2 row exists (:3453); AQRM's start arm = FORCESHOW in sh1_cutscene_border_tab.h
   (:57, cite map4_s01_2.c:709 = p1 case-0 ForceShow). The port models AQRM as ONE driver with fnGroups
   0/1 + a jump row — whether the walk fires the fnGroup-boundary retract/re-arm in a live run is the
   one item left to the fix wave's live test (matches C6's MEDIUM confidence).
2. **AMUSE2 retract — AMENDED**: the type-2 retract is **case 61** (map6_s04_2.c:3119-3120: type-0
   0.5 s + type-2), NOT case 43; and it fires **AFTER** the case-43 AMUSE2B DMS swap (:3018), not
   before. The AMUSE2B tail's default (:3147-3160) retracts nothing (LEAVE-borderless at END). ✓ line
   :3120 correct. Port: the AMUSE2B driver rows exist verbatim — sh1_dms_dr_tab.h:3447-3448
   `{61,0,1,0,0,0.5,2048,-1}` + `{61,0,0,0,2,0,0,-1}` (step-61 type-2 retract CONFIRMED present).
3. **UFO5 early retract** — map6_s02_2.c:532-539: case 12's 4 s wait; when the step leaves 12 the
   type-2 retract fires **:537** (around the wait/skip branch); case 13 = white Auto fade :542; the
   default (:545+) is CONDITIONAL — type-2 at :561 only when EventFlag_469 is clear, else no retract.
   Port: the step-12 row exists — sh1_dms_dr_tab.h:3613 `{12,0,0,0,2,0,0,-1}` (UFO5 fades idx 170-174).
   AMENDMENT NOTE: the END form is conditional (flag-gated) — the D3 form table needs a
   flag-conditional case for UFO5 or the common-path row suffices.
4. **Phone call** — map1_s02.c:912 `CutsceneBorder_Reset()` in case 28 (:884-914, the mid-cutscene
   warp: camera + player teleport), inside `MapEvent_CutscenePhoneCall` (starts :687 — a map-EVENT
   fn, not a DMS driver fn). The driver's type-2 retract fired earlier at :864 (case 24); its END
   (:916-925) is a plain type-0 black reveal :917. W175's "mid-cutscene warp reset, not an END" ✓.
   Port: NO phone-call cutscene model exists (no driver, no rows — it is a map event, outside the DMS
   walk's scope). C6's "the port's per-step fade rows DO exist for these steps" holds for the 3 DMS
   sites only; the phone call needs a map-event row kind or stays out of scope (owner decision).

**MINIMAL FAITHFUL FIX SPEC (D4):** same one-row-kind wave as D3 — the mid-cutscene rows (AQRM p1 −1,
AMUSE2B 61, UFO5 12) already exist in k_semCFades; the fix is (a) make the walk fire fade rows whose
step is passed (the ended-edge and any skipped branch) rather than only exact-step entries, and
(b) the phone call: either a map-event row in the room-event model or an explicit KNOWN-REMAIN. Live
re-fire of AMUSE2B 61 + AQRM p1/p2 in the E2E as the acceptance test.

---

## OPEN ITEMS FOR THE OWNER (unchanged from C6, now sharpened)

1. LEAVE-SHOWN at the port's frozen last frame: keep bars (engine-true) or retract (current)? — the
   D3 form table makes either one row; decision still needed (C6 F-2).
2. ABR-0 hole-class divergence (the single MaterialSet(0) site): alpha-0 hole vs engine's
   black-halving — document the choice in the fix.
3. The phone call's scope (map-event row kind vs remain).
4. C6's parenthetical "(10 case-body rows)" is 9 — cosmetic, fix the doc text with the fix wave.
