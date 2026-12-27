CS-3 HALLWAY transparency audit started Sat Dec 26 23:02:08 UTC 2026

# CS-3 — HALLWAY (MAP7_S02) transparency chain audit (W188, agent CS-3)

## Part A — DECOMP ENGINE LAW (all lines re-read myself)

### A1. WorldGfx_CharaModelTransparentSet — src/bodyprog/world/draw.c:1034-1070 (0x8003D468)
- `Lm_TransparentPrimSet(model->lmHdr, isTransparent)` (draw.c:1044) — sets prim bit on every primitive.
- VRAM CLUT round-trip: rect 16x16 at (model->texture.clutX, clutY) (1046-1049), `StoreImage` (1052), then per-entry: transparent → `data[i] |= 1<<15`, opaque → `data[i] &= SHRT_MAX` (1054-1067), `LoadImage` (1069).
- PS1 semantics: for 15bpp CLUT entries, STP(bit15)=1 + ABE → texel blends; STP=0 → opaque. Whole-CLUT rewrite = whole-model blend gate.

### A2. Lm_TransparentPrimSet — src/bodyprog/gfx/materials.c:18-37 (0x80056244)
- Walks modelHdrs × meshHdrs × primitives; `prim->bits1.bits.isTransparent = isTransparent` (materials.c:33).

### A3. The packet code word — src/bodyprog/gfx/bodyprog_80056D8C.c
- GT3: `poly.gt3->code = ((prim->bits1.flags >> 15) * 2) | 0x34;` (line 1968)
- GT4: `poly.gt4->code = ((prim->bits1.flags >> 15) * 2) | 0x3C;` (line 2027)
- isTransparent is bit15 of bits1.flags (include/bodyprog/formats/model.h:35-37: `materialIdx:7, isTransparent:1` — bit 15 of the u16). So transparent prim → code 0x36/0x3E = ABE on.

### A4. The ABR blend mode — draw.c:1072-1079 WorldGfx_CharaModelMaterialSet → materials.c:79-100 Lm_MaterialFileIdxApply → materials.c:130-160 Material_FsImageApply
- `mat->field_E = ((image->tPage[0] & 0x3) << 7) | ((blendMode & 0x3) << 5) | ...` (materials.c:154-157) — blendMode occupies tpage bits 5-6 = GPU ABR.
- On model load: draw.c:1238 `Lm_MaterialFileIdxApply(..., CHARA_FILE_INFOS[charaId].materialBlendMode % 4)`.
- e_BlendMode (include/gpu.h:24-29): Average=0, Additive=1, Subtractive=2.
- CHARA_FILE_INFOS (src/bodyprog/sys/chara_file_infos.c): 
  - Dahlia row (line 38): anim DA_ANM / model DARIA_ILM / tex DARIA_TIM / **BlendMode_Additive**
  - GhostChildAlessa row (line 43): TAR_ANM / TAR_ILM / TAR_TIM / **BlendMode_Additive**
  - Kaufmann row (line 46): KAU_ANM / KAU_ILM / KAU_TIM / **BlendMode_Additive**

### A5. The ghost sites (TransparentSet(true) callers — full census via rg over src/):
- dahlia.c:458-460 (`#ifdef MAP7_S02` → `WorldGfx_CharaModelTransparentSet(Chara_Dahlia, true)`) — inside `Dahlia_Init` (dahlia.c:445-461), fired by `Dahlia_Update` when `controlState == DahliaControl_None` (dahlia.c:35-40), i.e. on Dahlia's FIRST update tick after spawn.
- kaufmann.c:438-440 (`#ifdef MAP7_S02` → `...(Chara_Kaufmann, true)`) — same pattern in `Kaufmann_Init` (kaufmann.c:424-441).
- map6_s02_2.c:267 (Chara_Alessa) — the ALESSA ghost driver, NOT in my block but adjacent.
- map7_s03_3.c 6296/6447/6657/6686/6714/6761/7413/7706 — ending sites (another agent's block).
- **NO TransparentSet for GhostChildAlessa anywhere** (ghost_child_alessa.c has no call) → GhostChildAlessa transparency comes from FILE-SHIPPED data (TAR_TIM CLUT STP bits + prim AB flags baked in the ILM), or it isn't transparent at all.

### A6. WorldGfx_CharaDraw timer_C6 law — draw.c:1250-1292 (0x8003DA9C)
- `timer = CLAMP(timer, Q12(0.0f), Q12(1.0f))` (1261).
- If `timer != 0`: save tintColor = worldTintColor; call WorldEnvRender_WorldLightingParamSet(lightMode, field_20, lightLevelMax,
  `Q12_MULT_PRECISE(Q12(1.0f) - timer, worldTintColor.r) << 5` (and .g, .b), screenBrightness) (1271-1279); draw chara skeleton (1281-1282); restore worldTintColor << 5 (1284-1291).
- Consumers: npc_main.c:364 `WorldGfx_CharaDraw(curNpc->model.charaId, boneCoords, 1, curNpc->timer_C6, paletteIdx)`; game_sys_states.c:175 (Harry with PLAYER_CHARA().timer_C6).

### A7. HALLWAY driver func_800DF21C — src/maps/map7_s02/map7_s02_2.c:2093-2257
- case 0 (2107-2138): ControlFreeze; D_800EB6B0=0; TurnFlashlightOn; CutsceneBorder_ForceShow; FadeTimestepReset; SysFlag_CutsceneActive; func_8003D03C; EmptyWeaponHandSet; Fs_QueueStartRead(FILE_ANIM_HALLWAY_DMS, FS_BUFFER_11); Dms_HeaderFixOffsets; g_Cutscene_Timer=0;
  - `Chara_Load(0, Chara_GhostChildAlessa, &npcBoneCoordBuffer[0], CHARA_FORCE_FREE_ALL, NULL, NULL)` (2124)
  - `Chara_FsImageCalc(&charaTex, Chara_Dahlia, 2)` (2125) — tex slot 2: tPage 29, u=0, v=0, clutX=736, clutY=464 (draw.c:975-1025)
  - `Chara_Load(1, Chara_Dahlia, &npcBoneCoordBuffer[30], 0, LM_BUFFER_2, &charaTex)` (2126)
  - `Chara_ProcessLoads()` (2127)
  - `Chara_Spawn(Chara_GhostChildAlessa, 0, Q12(100), Q12(-100), 0, 3)` (2128)
  - `Chara_Spawn(Chara_Dahlia, 0, Q12(100), Q12(-100), 0, 3)` (2129)
  - lightIntensity=Q12(0.8); EventFlag_560 set; MAP_MSG(62).
- case 1 (2140-2149): NPC0 SetState 6; NPC1 SetState 25; PLAYER 51; **PLAYER AnimFlag_Visible CLEARED** (2145).
- case 3 (2155): MAP_MSG(62); timer advance 5s 0→32.
- case 4 (2160-2169): NPC0 SetState 8; NPC1 SetState 27; **PLAYER Visible SET** (2163). case 5: MAP_MSG(67) timer 33→59.
- case 6: timer 33→59 auto.
- case 7 (2175-2182): NPC0 SetState 10; NPC1 SetState 12; g_Cutscene_Timer=Q12(60); EventFlag_560 clear.
- case 8: MAP_MSG(68). case 9: timer=61; EventFlag_560; MAP_MSG(71).
- case 10 (2194-2204): `NPC_CHARA(1).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f); NPC_CHARA(0).timer_C6 += ...` clamp at Q12(1.0f) both → step reset. **The ghost fade-in ramp.**
- case 11/12/default: fade auto, unfreeze, Chara_ModelCharaIdClear(0/1), Anim_CharaTypeAnimInfoClear, lens flare, flashlight, SD_Call(19), EventFlag_560, weapon restore, PLAYER Visible.
- Every tick (2237-2256): Dms_CharacterTransformGet for "HERO", "ALESSA" (**NPC0 = GhostChildAlessa**), "DAHLIA" (NPC1), "LIGHT", "L_INT"; lightRotation via ratan2; camera targets; `PLAYER_CHARA().rotation.vy += Q12_ANGLE(16.88f)`.
- Skip: Pad skip while step in [3,10] → step 11 (2099-2103).

### A8. Driver registration — src/maps/map7_s02/header.c
- g_MapEventFuncs: idx 21 = func_800DF21C (HALLWAY); idx 26 = func_800DA248 (NURSE1); idx 27 = func_800DAA4C (NURSE2); idx 46 (line 74 func_800E32E0) etc.
- charaUpdateFuncs (header.c:182-188): index 30/31 = Dahlia_Update, 32 Lisa, 33 BloodyLisa, **35 GhostChildAlessa_Update**, 37/38 Kaufmann_Update, 42 GhostDoctor.
- → Chara_Dahlia (id 30) and Chara_Kaufmann (id 37) both have Update funcs in MAP7_S02 → their Init (and thus TransparentSet(true)) runs when spawned.

### A9. NURSE1 func_800DA248 (map7_s02_2.c:356-529) — Lisa/BloodyLisa driver
- case 0: Fs_QueueStartRead(FILE_ANIM_HBM7_SLS_ANM, FS_BUFFER_4) + FILE_ANIM_NURSE1_DMS (FS_BUFFER_11); Chara_Load(0, Chara_Lisa, ..., CHARA_FORCE_FREE_ALL, NULL, NULL); case 3: Chara_ProcessLoads + Chara_Spawn(Chara_Lisa, ..., 3); case 19/24: Chara_FsImageCalc(&charaTex, Chara_BloodyLisa, 2) + Chara_Load(1, Chara_BloodyLisa, ..., LM_BUFFER_2, &charaTex).
- **NO TransparentSet, NO timer_C6** for Lisa/BloodyLisa (they're opaque).
- DMS names: "HERO", "LISA" (523-524).

### A10. NURSE2 func_800DAA4C (map7_s02_2.c:531-...) — BloodyLisa driver
- case 0: Fs_QueueStartRead(FILE_ANIM_NURSE2_DMS); Chara_Spawn(Chara_BloodyLisa, ...). No transparency involved.


## Part B — THE POC CHAIN (all lines re-read myself; repo HEAD b76ce38a, clean tree, fog_poc rebuilt)

### B1. sh1_dms_chara_init_transparents — src/sh1_dms.c:5252-5271
- The MAP7_S02 proxy: `k_map7s02[] = { "DRIVR", "HALLWAY", "HIDDEN1", "KITCHEN1", "NURSE1", "NURSE2" }` (sh1_dms.c:5256-5259) → `sh1_anm_chara_transparent_set("Dahlia", 1)` + `("Kaufmann", 1)` (:5262-5263).
- **6-driver list vs overlay membership: VERIFIED CORRECT.** All six DMS files are read inside the MAP7_S02 overlay: NURSE1 map7_s02_2.c:373, NURSE2 :546, KITCHEN1 :1455, HIDDEN1 :1817, HALLWAY :2117, DRIVR :2762. (NURSE1/NURSE2/DRIVR are ALSO read in map7_s01_2.c:236/:412/:1676 — but the map7_s01 versions load no Dahlia/Kaufmann (Lisa/BloodyLisa only) and their DMS rosters name none (verified by parsing the rips: DRIVR=[HERO], NURSE1=[LISA,HERO], NURSE2=[BLS,HERO,ADOO]) → the name-based proxy's cross-map misfire is a benign no-op: `sh1_anm_chara_find("Dahlia")` returns NULL, nothing staged. NOT a bug today; a latent proxy fragility.)
- Called at BOOT only: sh1_main.c:6024-6025, inside `if (anmCharaCount > 0)` (i.e. the boot staged at least one chara GLB — auto-actor or --chara). NOT called on a runtime re-arm (Z key / Tab browser via cutscene_arm_loaded sh1_main.c:773-872) — a runtime-armed HALLWAY after a previous cutscene ended (sem_end cleared the flags, sh1_dms.c:7244-7247) would NOT re-fire the transparents. SUSPECTED gap (the primary --cutscene-mode boot path is covered; observed the fire in the runtime log).

### B2. Name resolution "Dahlia" — VERIFIED CORRECT
- DARIA.glb scene extras: `extras.chara.name = "Dahlia"`, charaFileInfo materialBlendMode = BlendMode_Additive (byte-parsed from poc-802/glbs_chara/DARIA.glb; same GLBs the runtime staged — boot log "auto-actor DAHL -> glbs_chara/DARIA.glb").
- sh1_anm_chara_find("Dahlia") → the DARIA registry entry (sh1_anm.c:1509-1522 — primary name match). ANM_DMS_NAMES { "DAHL", "Dahlia" } (:1707) + { "DARI", "Dahlia" } (:1706); ANM_CHARA_STEMS { "Dahlia", "DARIA" } (:1801), { "GhostChildAlessa", "TAR" } (:1818).
- The HALLWAY.DMS roster (byte-parsed from the ER02FD.glb embed, 512 B): **DAHL, ALES, HERO, LIGH, L_IN** — "DAHL" matches the engine's "DAHLIA" call via Dms_CharacterGetIdxByName's strncmp(...,4) (dms.c:60-73, name[4] per formats/dms.h:38-39 "if code checks for 'DAHLIA', file is 'DAHL'"). ✓
- Runtime log proof: `[cutscene] HALLWAY: Dahlia_Init/Kaufmann_Init's WorldGfx_CharaModelTransparentSet(true) — the MAP7_S02 chara-init class` fired at boot.

### B3. The consumption chain — VERIFIED LANDED
- sh1_anm_chara_transparent_set (sh1_anm.c:4213-4219): registry entry transpState = 1.
- sh1_anm_item_transparent (sh1_anm.c:4250-4261): item vbase → the owning instance's chara transpState (-1 never touched / 0 false / 1 true). Default at add: transpState = -1 (sh1_anm.c:2876).
- The pass select (sh1_water.c:5535-5556): charaT>0 → ABR pass by abrOverride else m->charaAbr (0→RP_AVG_TEX_STP, 2→RP_SUB_TEX, else RP_ADD_TEX_STP); charaT<0 && m->charaStp && m->charaAbr>=0 → the per-texel-gated RP_AVG_TEX/RP_ADD_TEX; else the room chain.
- Material extras decode: sh1_sh1x_ot.c:301-308 — charaStp ← extras.sh1xStp, charaAbr ← extras.sh1xBlendMode.
- GLB data (byte-parsed): TAR.glb 10/10 materials sh1xStp=1 + Additive; DARIA.glb 11/11 sh1xStp=0 + Additive; KAU.glb 12/12 sh1xStp=0 + Additive; AR.glb 10/10 sh1xStp=0 + Additive; LISA/BLISA stp=0 + Subtractive.
- Textures: TAR.glb images all alpha-127 (the STP-set decode) + alpha-0 holes (e.g. TAR_pal3: 25658 alpha-127 + 7110 holes); DARIA.glb/AR.glb all alpha-255 (STP-clear as shipped). ✓ matches the TIM CLUT census (TAR.TIM 150/160 entries STP-set; DARIA/KAU 0 STP-set).
- The "467/467 AB-flagged prims" claim (sh1_water.c:5523-5525): **VERIFIED EXACTLY** — TAR.ILM byte-parse: 19 models, 467 prims, 467 with bits1 bit15 set. DARIA.ILM 437/0, KAU.ILM 508/0, AR.ILM 483/0.

### B4. The raster blend math — VERIFIED vs PS1 ABR (sh1_raster.c)
- ABR-1 ADD (RP_ADD_TEX/RP_ADD_TEX_STP): the two-step 5-bit form — fg through the dither LUT (quantize8(...)>>3), then min(31, B5+V5+F5) (:1385-1464). Matches swanstation gpu_sw_backend.cpp's BackgroundPlusForeground (blargg). The _STP variant blends EVERY non-hole texel (no ta>=128 gate) = the engine's whole-CLUT `data[i] |= 1<<15` rewrite semantics. ✓
- ABR-0 AVG (RP_AVG_TEX/RP_AVG_TEX_STP): (F5+B5-((F5^B5)&1))>>1 per channel (:1466-1519). ✓
- ABR-2 SUB (RP_SUB_TEX): max(0, B5-F5) two-step (:1521+). ✓ (ABR-3 B+(F>>1) exists only in fire_abr (sh1_render.c) for the particle families' tpage words — correct: CHARA_FILE_INFOS carries only Average/Additive/Subtractive.)
- The ta>=128 STP rule (:1321-1383): the STP-CLEAR texel (converter alpha 255) of a semi-trans prim draws OPAQUE (the swanstation gate, gpu_sw_backend.cpp:154-157); the STP-SET texel (alpha 127) falls through to the blend branch; ta==0 stays the hole (0x0000, :1232+). ✓
- Minor note (not HALLWAY-relevant): the PoC keeps a CLUT-0x0000-after-rewrite texel a HOLE; the engine's 0x8000 entry would ADD 0 (ABR-1 — identical result) but would HALVE the background under ABR-0. Only reachable for Average-class chars with a TransparentSet — none in MAP7_S02.

### B5. timer_C6 dim — sh1_render.c:610-619, 1343-1350
- `c6fade = sh1_anm_timer_c6_active() ? sh1_anm_item_timer_c6(it->vbase) : 0` (:618-619); then `c6 = clamp(0,4096); f = 4096-c6; vcol = (vcol*f)>>12` (:1343-1350).
- vs decomp draw.c:1250-1292: `timer=CLAMP(0,1); if (timer != 0) WorldEnvRender_WorldLightingParamSet(..., Q12_MULT_PRECISE(Q12(1.0f)-timer, worldTintColor.{r,g,b}) << 5, ...)` — the engine feeds (1-t)*tint as the chara's LIGHTING param and restores after; the PoC scales the item's final vertex color by (1-t). Equivalent on the linear light paths (enum-1/2 dpcl/dpcs products, enum-0 tintEff*T); the fog veil (ocol) stays unscaled in both. ✓ Faithful.
- The hand-off: sh1_dms.c:8456-8522 (the timerC6 rows: += rate*dt, clamp, the W169 pre-clamp raw test, sem_slot_chara → sh1_anm_npc_timer_c6). Data rows match map7_s02_2.c:2195-2203 (npc1+npc0, 0.25/s, cap 1.0, capShared). **But see BUG-B — the rows never run.**

### B6. The HALLWAY driver rows — driver_semantics.json d['drivers']['HALLWAY'] + the ER02FD.glb embed vs map7_s02_2.c func_800DF21C: VERIFIED LINE-BY-LINE
spawns (load GhostChildAlessa modelIdx0 forceFree-all / fsimage Dahlia modelIdx2 / load Dahlia LM_BUFFER_2 npcBoneCoordBuffer[30] / spawn GhostChildAlessa x=Q12(100) z=Q12(-100) stateStep3 / spawn Dahlia same) ✓; charaStates (1: NPC0 6, NPC1 25, PLAYER 51; 4: NPC0 8, NPC1 27; 7: NPC0 10, NPC1 12) ✓; animFlags (1: PLAYER clear; 4: PLAYER set; -1: set) ✓; timerC6s (10: npc1 grow 0.25 cap 1.0; 10: npc0 grow 0.25 cap 1.0) ✓; timerSteps (3: 0→32 @5 clamp; 5: 33→59 @5; 6: 33→59 auto) ✓; timerSets (0: 0.0; 7: 60.0; 9: 61.0; -1: NO_VALUE) ✓; fades (2: Start non-out ts 0.6; 11: Auto out; 12: Start; -1: Start type2) ✓; msgs (62@0/1/3, 67@5, 68@8, 71@9 + the D_800E9D50 audioCmds array 14 entries) ✓; skipGate [3,11)→11 ✓; flagWrites (560 set@0 / clear@7 / set@9 / set@-1) ✓; lightIntensity (0.8@0, 1.0@-1) ✓; sfxCalls (SD_Call(19)@-1) ✓; lensFlare (-1 enable) ✓; heroRotY (+Q12_ANGLE(16.88)) ✓; charaClears (npc0/npc1 @-1) ✓; dmsReads (ALESSA→npc0, DAHLIA→npc1) ✓.


## Part C — RUNTIME VISUAL CHECK (built HEAD b76ce38a; scratch dir with fixtures/ER02FD.glb + poc-802/glbs_chara + PoC/input; deterministic --shot t=8 renders, 320x224)

Method: pixel-diff isolation runs (the chara set varied via --chara; the room/camera identical). FOGPOC_STEPTRACE/FOGPOC_CUTTRACE walk traces.

### Observed (t=8, mid-cutscene, camera close-up of the ghost pair at x≈103):
1. **Dahlia (DARIA.glb) RENDERS AND BLENDS ADDITIVELY** — the isolated run (`--chara DARIA.glb`) shows a clear humanoid figure at x≈192-224, y≈88-168 whose pixels ONLY BRIGHTEN the background (corr(with,without-in-figure)=0.86; strong-add pixels mean +58 lum over a dark bg; the additive out≥bg law holds on the figure). The W179/W181 transparency surface works for Dahlia.
2. **GhostChildAlessa (TAR.glb) contributes ZERO pixels** — the isolated TAR run (`--chara TAR.glb`) renders nothing anywhere in the frame. The instance has no DMS binding and no spawn position → parked at world (0,0,0), ~146 m out of view. **The scene's ghost child is MISSING.**
3. **The ALESSA DMS track drives the WRONG, OPAQUE actor** — the boot's auto-actor heuristic stages AR.glb ("Alessa") for the roster name ALES; `--chara AR.glb --chara HERO.glb` vs `--chara HERO.glb` isolates a THIN OPAQUE strip (x≈146-169, y≈64-186, ~317 px, both brighter AND darker pixels = background REPLACED, not blended; AR materials sh1xStp=0, never TransparentSet; the engine never loads Alessa in HALLWAY at all). The strip is un-animated (no SetState ever targets "Alessa" — the walk's NPC0 rows all target the slot chara GhostChildAlessa) and un-rotated (bind pose edge-on).
4. The walk's step traces: step 0 stages both slots (GhostChildAlessa slot0, Dahlia slot1), step 1 PLAYER-invisible + SetState 6/25, steps 3-9 message-gated exactly as the driver — but **the transition to step 10 goes straight to the END**: exactly ONE `step=10` steptrace tick, ZERO timer_C6 trace lines, then the full END cascade (run8.log:1646+).

## Part D — CONFIRMED DIVERGENCES

### BUG-A [CONFIRMED — THE USER'S "LACK OF TRANSPARENCY"]: the ghost-child figure is the wrong, OPAQUE model and the file-shipped transparent GhostChildAlessa never renders
- **Decomp law:** HALLWAY NPC0 IS GhostChildAlessa: Chara_Load(0, Chara_GhostChildAlessa, ...) map7_s02_2.c:2124 + Chara_Spawn(Chara_GhostChildAlessa, 0, Q12(100), Q12(-100), 0, 3) :2128; EVERY tick the driver reads the ALESSA track INTO NPC0: Dms_CharacterTransformGet(&NPC_CHARA(0).position, ..., "ALESSA", ...) map7_s02_2.c:2241. The ghost renders semi-transparent from FILE-SHIPPED data: TAR.ILM 467/467 prims carry bits1 bit15 (isTransparent — verified byte-parse) + TAR.TIM's CLUT 150/160 entries STP-set (verified byte-parse) + ABR-1 Additive (chara_file_infos.c:43 row GhostChildAlessa). NO TransparentSet call exists for it (ghost_child_alessa.c has none — the full-census rg over src/ shows only dahlia.c:459 / kaufmann.c:439 / map6_s02_2.c:267 / map7_s03_3.c×8).
- **PoC defects (three conspire):**
  1. The boot's auto-actor heuristic stages glbs_chara/AR.glb (Alessa) because the DMS roster names ALES → ANM_DMS_NAMES { "ALES", "Alessa" } (sh1_main.c:5807-5859; sh1_anm.c:1684). The engine loads NO Alessa in HALLWAY — the driver's own Chara_Load row names GhostChildAlessa (the load-row staging DOES stage TAR.glb too, sh1_main.c:5913-5937).
  2. sh1_chara_bind_dms pairs the ALES entry with the "Alessa" instance by NAME (sh1_anm.c:3353-3383) → the OPAQUE Alessa follows the ghost child's track. ANM_DMS_NAMES has NO row mapping any DMS name to "GhostChildAlessa"; the walk's dmsReads slot attribution (ALESSA→npc0, DAHLIA→npc1 — the engine's actual pairing) is consumed ONLY at arm-time slot seeding and is suppressed for spawn-filled slots (sh1_dms.c:3573-3594, correctly so for the slot table) — it is NEVER applied per tick to the instance TRS.
  3. The walk's Chara_Spawn rows never apply x/z/angle to the instance (sh1_anm_chara_slot_spawn, sh1_anm.c:4529+ — only clears `despawned`) → the TAR instance (no DMS binding, no room charaSpawn — ER02FD's 15 spawns are all Stalkers) stands at world (0,0,0).
- **Trace:** runtime isolation (Part C.2/C.3): TAR contributes 0 px; the visible figure at the ghost position is the opaque bind-posed AR Alessa.
- **Net effect:** the cutscene's ghost child renders as an opaque un-animated sliver (or, in the DMS-bind-less case, not at all) — the user's "lack of transparency".
- **Fix direction:** the per-tick TRS must follow the SLOT attribution for spawn-filled slots (the walk's dmsReads row npc0="ALESSA" → the semSlots[0] chara's instances — exactly what the engine's Dms_CharacterTransformGet(&NPC_CHARA(0),...,"ALESSA") does), and the roster-staged actor duplicating a driver spawn's DMS track should not render (or the ALES pairing should rebind to the slot chara). The anim SetState rows already target the right chara (the slot table).

### BUG-B [CONFIRMED]: the case-10 timer_C6 ghost fade never runs — the walk treats HALLWAY's stepReset-marked step as an immediate END
- **Decomp law:** case 10 (map7_s02_2.c:2194-2204) ramps NPC_CHARA(1).timer_C6 and NPC_CHARA(0).timer_C6 by Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f) every tick, clamps at Q12(1.0f), and ONLY inside `if (NPC_CHARA(0).timer_C6 > Q12(1.0f))` (the ~4-second ramp) calls SysWork_StateStepReset() → steps[0]=NO_VALUE (game.h:506-513) → the default clause → END. WorldGfx_CharaDraw dims each chara to (1-timer)*worldTintColor while timer != 0 (draw.c:1250-1292) — the ghost figures FADE TO BLACK over ~4 s at the scene's end (NOTE: the W188 brief's "fade-in from black" label is inverted — the ramp dims 1→0).
- **PoC defect:** the walk's terminal check (sh1_dms.c:7950-7954, inside sh1_dms_sem_walk :7823) fires the END the moment semStep becomes ANY stepReset-marked step — `sem_step_in(p, p->semStepReset, p->semStepResetN, step)` — so HALLWAY step 10 (the only stepReset row) ends the cutscene on its FIRST tick, BEFORE the timerC6 block (sh1_dms.c:8456-8522) can run even once. Runtime proof: one `step=10` steptrace tick, zero timer_C6 lines, then the END cascade (run8.log:1646-1665). The W169 cap-gated reset code (:8486-8494) is unreachable for HALLWAY twice over: the END check pre-empts it, AND the extracted rows carry NO firesStepReset flag (driver_semantics.json + the ER02FD.glb embed timerC6s rows: firesReset=[(10, None, ...)] — gen_driver_semantics.py never emitted the guard flag).
- **Census:** HALLWAY is the ONLY corpus driver whose timerC6 step is also its stepReset step (LAST5 step6, LAST3 step49, LAST4 steps 8/9/10 all have no stepReset) — the ending fades work; only HALLWAY's is cut.
- **Net effect:** the ghosts vanish instantly instead of the ~4 s fade; the timer_C6 hand-off to the chara instances never happens.
- **Fix direction:** exclude a stepReset-marked step from the immediate-END check when the step ALSO carries timerC6 rows with a cap (the engine's reset is INSIDE the cap guard) — e.g. gate the END on the npc0 timerC6 having reached its cap; and emit `firesStepReset` in gen_driver_semantics.py for the guard-enclosed resets.

### BUG-C [CONFIRMED, contributes to A]: the walk's Chara_Spawn rows never apply the spawn transform
- **Decomp law:** Chara_Spawn(Chara_GhostChildAlessa, 0, Q12(100.0f), Q12(-100.0f), 0, 3) map7_s02_2.c:2128 writes the chara's position/heading (spawn.c) — the DMS track then overwrites it every tick from the first feed tick.
- **PoC defect:** the spawns rows carry x=409600/z=-409600 (driver_semantics.json) but sh1_anm_chara_slot_spawn (sh1_anm.c:4529) applies only `despawned = 0`; an instance with no DMS binding and no room spawn stands at (0,0,0). With BUG-A's binding failure this parks the true ghost 146 m out of view.

### SUSPECTED (low severity, latent):
- S1: sh1_dms_chara_init_transparents fires only at boot (sh1_main.c:6024-6025); a runtime-armed cutscene (Z/Tab, cutscene_arm_loaded sh1_main.c:773) after a prior sem_end (which clears the flags, sh1_dms.c:7244-7247) will not re-arm Dahlia/Kaufmann transparency. Not the user's path (--cutscene-mode boots covered).
- S2: the 6-driver proxy is DMS-name-based and cannot distinguish the map7_s01 boots of NURSE1/NURSE2/DRIVR from the map7_s02 ones (the engine's TransparentSet is #ifdef MAP7_S02). Benign today: the map7_s01 variants load no Dahlia/Kaufmann and their rosters name none (verified: DRIVR=[HERO], NURSE1=[LISA,HERO], NURSE2=[BLS,...]).
- S3: the ta==0 hole vs the engine's STP-rewritten 0x0000→0x8000 entry: identical for ABR-1 (add 0), a ~half-background difference only for an ABR-0 Average-class TransparentSet target (none in MAP7_S02).


## VERDICT

### 1. CORRECT — verified surfaces (engine law ⇔ PoC, end-to-end):
- **The whole W179/W181 transparency surface for a correctly-bound TransparentSet target**: WorldGfx_CharaModelTransparentSet (draw.c:1034-1070: Lm_TransparentPrimSet materials.c:18-37 + the 16x16 CLUT STP rewrite) → the registry transpState (sh1_anm.c:4213-4219, default -1 at :2876) → the item lookup (sh1_anm.c:4250-4261) → the pass select (sh1_water.c:5535-5556) → the ABR-1 RP_ADD_TEX_STP two-step 5-bit saturating add (sh1_raster.c:1385-1464). Runtime-proven on Dahlia in HALLWAY (additive figure, out≥bg on the figure).
- **The packet code word law** (bodyprog_80056D8C.c:1968/:2027 `(flags>>15)*2|0x34/0x3C`) and the ABR tpage bits (materials.c:154-157) are correctly reflected in the pass mapping; **the blend-mode table** (chara_file_infos.c: Dahlia :38 / GhostChildAlessa :43 / Kaufmann :46 all Additive) is carried verbatim in the GLBs' sh1xBlendMode extras + charaAbr decode (sh1_sh1x_ot.c:301-308).
- **The file-shipped ghost class**: TAR.ILM 467/467 AB-flagged prims (byte-verified — the sh1_water.c:5523-5525 comment is exact), TAR.TIM 150/160 CLUT entries STP-set, TAR.glb 10/10 materials sh1xStp=1 with the alpha-127 STP decode; the RP_ADD_TEX per-texel ta>=128 gate (sh1_raster.c:1321-1383) is the faithful swanstation STP gate. Ready to render correctly the moment the actor is bound (BUG-A).
- **The ghost sites census**: exactly dahlia.c:458-460 + kaufmann.c:438-440 (MAP7_S02) + map6_s02_2.c:267 + the 8 map7_s03_3.c ending sites (other agent's). No TransparentSet for GhostChildAlessa — confirmed by full-source rg.
- **The 6-driver MAP7_S02 proxy list** (sh1_dms.c:5256-5259) — all six verified as MAP7_S02 DMS reads; no missing driver.
- **The Dahlia name resolution** — DARIA.glb's extras.chara.name "Dahlia", ANM_DMS_NAMES/STEMS, the DMS roster DAHL (byte-parsed from the embed), the strncmp(...,4) law.
- **The HALLWAY driver rows** — driver_semantics.json + the ER02FD.glb embed match map7_s02_2.c func_800DF21C line-by-line (all row families, Part B6).
- **The timer_C6 dim law** — sh1_render.c:618-619/:1343-1350 ≡ draw.c:1250-1292 on the linear light paths.
- **NURSE1/NURSE2 drivers**: Lisa/BloodyLisa, no transparency, no timerC6 — matches the decomp (map7_s02_2.c:356-529/:531+); Chara_FsImageCalc tex variant 2 sites present (PoC stages the GLBs; the VRAM slot math itself is the engine's own layout, draw.c:975-1025).

### 2. BROKEN — confirmed bugs (in fix-priority order):
- **BUG-A [CONFIRMED]** — the ghost-child figure renders as the WRONG, OPAQUE actor (an un-animated, bind-posed Alessa AR.glb strip) while the true file-shipped transparent GhostChildAlessa (TAR.glb) is parked at world origin, unbound: the ALESSA DMS track is name-paired to "Alessa" instead of the driver's slot-0 chara. Decomp map7_s02_2.c:2124/:2128/:2241 + TAR.ILM/TIM data; PoC sh1_main.c:5807-5859 (auto-actor) + sh1_anm.c:3353-3383 (bind) + sh1_dms.c:3573-3594 (dmsReads used only at arm) + sh1_anm.c:4529 (slot_spawn applies no position). THIS is the user's "lack of transparency".
- **BUG-B [CONFIRMED]** — the case-10 timer_C6 ghost fade-to-black never runs: the walk's immediate-END check at a stepReset-marked step (sh1_dms.c:7950-7954) pre-empts the timerC6 ramp (map7_s02_2.c:2194-2204's ~4 s ramp before SysWork_StateStepReset); plus the extraction never emitted firesStepReset (driver_semantics.json/ER02FD embed: (10, None)). The cutscene ends ~4 s early with an instant ghost vanish.
- **BUG-C [CONFIRMED, feeds A]** — the walk's Chara_Spawn rows never apply the spawn x/z/angle to the instance (sh1_anm_chara_slot_spawn sh1_anm.c:4529; the decomp's spawn.c writes them) — an unbound instance stands at (0,0,0).

### 3. MISSING:
- A per-tick SLOT-attributed TRS feed (the dmsReads rows exist in the data but have no per-tick consumer — the engine's Dms_CharacterTransformGet(&NPC_CHARA(n), ..., "NAME") form).
- firesStepReset in gen_driver_semantics.py's extraction (the data for the W169 fix exists in the walk but not in the tables).

### 4. Honest distance-to-accuracy for the HALLWAY transparency path:
The transparency MACHINERY (registry flag → pass select → ABR raster math → STP gating → material extras → dim law) is faithful and landed — for Dahlia the render is engine-correct at the pixel level. The path FAILS in the ACTOR WIRING: the scene's principal ghost (the child) is name-resolved to a model the engine never loads (opaque Alessa) and the genuine STP-baked ghost is never positioned or bound, so the file-shipped transparent class never gets a chance to draw; and the closing fade is skipped by the walk's END-at-stepReset check. Fixing BUG-A (slot-attributed TRS + suppressing/rebinding the roster duplicate) + BUG-C would put the ghost child on screen with correct additive STP transparency immediately (the material data is verified ready); fixing BUG-B restores the 4-second fade. Until then, the HALLWAY cutscene shows ~1 of its 2 ghost figures correctly blended, and the visible child figure is opaque — the user's report is accurate.

— agent CS-3, W188. All cites re-read against the trees; runtime evidence in /home/z/my-project/work/scratch_cs3 (run logs + shots).
