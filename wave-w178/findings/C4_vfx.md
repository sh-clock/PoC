# W178 / C4 — CUTSCENE VISUAL EFFECTS: BLOOD, GLASS, FIRE (+ the other cutscene-scripted particle FX)

Scope: the owner's report — *"Missing blood, glass and fire visual effects that are supposed to run in
specific cutscenes."* Section method: decomp first (every system read in the source), then the port
line-by-line (`sh1_fire.c`, `sh1_glass.c`, `sh1_smoke.c`, `sh1_ufo.c`, `sh1_lightning.c/h`, `sh1_dms.c`,
`tools/driver_semantics.json`, `tools/gen_cutscene_drivers.py`, WORKLOG W87–W177). RESEARCH ONLY — no code
was modified. Decompile ground truth = `/home/z/my-project/repos/silent-hill-decomp` (all cites `file:line`).

Status: COMPLETE (no INCOMPLETE marker).

---

## 1. GROUND TRUTH — THE EFFECT SYSTEMS (decomp excerpts + cites)

### 1.1 The particle families (the room/envEffect systems)
The engine's particle families live in `src/maps/common/particles/{fire,glass,smoke,water,ufo,acid,drool}.c`
(+ the weather dispatcher `particle.c`). Each is `#include`d per-overlay and driven by the
`s_MapOverlayHdr` function slots (`include/bodyprog/map/map.h:472-478`: `func_60` spawn,
`func_64/68/70/78` draw, `field_7C` config) dispatched per frame from **`func_8005E89C`**
(`src/bodyprog/gfx/env_effects.c:382-654`) — the same per-frame hook that runs during cutscenes
(`GameState_InGame_Update` BEFORE `WorldGfx_Draw`, `game_sys_states.c:184-185`; cited by the port's own
`sh1_fire.c:25-27`).

* **FIRE** — emitter start `sharedFunc_800CAAD0_1_s05` (`fire.c:26-76`), spawn
  `sharedFunc_800CABF8_1_s05` (`fire.c:78-154`), config struct `s_MapOverlayHdr_5C`
  (`sharedData_800D8568_1_s05`). Configured by **the map scripts**: MAP1_S05
  `Map_WorldObjectsInit` (map1_s05.c:289-313), MAP3_S05 cutscene step 10 (map3_s05.c:520-538),
  **MAP4_S01 cutscene case 0 (map4_s01_2.c:828-847)** — i.e. one of the three fire rooms has NO
  standing fire; its fire is LIT BY THE CUTSCENE.
* **GLASS** — break event `sharedFunc_800CCB8C_0_s01(paneCenter, paneNormalPoint, force, sizeScale,
  halfU, halfV, gridStep, slot)` (`glass.c:32-158`). Called ONLY from cutscene code (2 sites in the
  44-driver census + 1 puzzle scene; §2). Purely event-driven (no D_800C4414 bit — the port's
  `sh1_glass.c:78-80` documents this law).
* **SMOKE** — start `sharedFunc_800CB7F4_1_s01` (`smoke.c:19-44`), config
  `sharedData_800DEE50_1_s01` (`s_MapOverlayHdr_7C`, `map.h:321-339`). Two cutscenes write the config:
  MAP1_S01's chemical-statue scene (map1_s01.c:238-252, kill at :265-272) and **MAP6_S04's parasite
  cutscene** (`func_800E7944`, map6_s04_2.c:3981-4066: stage 0 spawn / stage 1 retarget+shrink /
  stage 3 clear, + the per-call NPC-bone follow :3996-4028).
* **BLOOD — `func_8005F6B0` (`src/bodyprog/gfx/env_effects.c:782-984+`)** — THE blood particle system:
  spawns `var_s5` × **ParticleType_1** droplets (`Particle_FreeSlotGet(ParticleType_1)` :908) with
  jittered position/spin/size (`field_C.s_1` = size/count/color-type :926-935), plus reserves a
  **blood-splat decal** slot in `D_800C42E8[24]` (:877-904; the per-frame splat advance :515-547, the
  decal draw through `g_MapOverlayHdr.bloodSplats` :968-984). The blood-color option law rides in at
  :799-806 (`g_GameWork.config.extraBloodColor == 14` → green-blood class). Combat caller:
  `src/bodyprog/chara/combat.c:1523` `func_8005F6B0(target, hitPos, bloodSize, bloodType)`.
  **TWO cutscene call sites exist** (§2 T-05/T-06). The port has NO blood family at all (see F-1).
* **UFO** — `Particle_UfoSpawn(pos, size, jitter, flags)` (`ufo.c:13-29`); the saucer sprite is drawn by
  the overlay header's `func_B4` (`sharedFunc_800CE688_1_s03`, ufo.c:31-156; one-shot `field_A = 0` at
  ufo.c:65; the full-screen beam variant = `field_B & 1`, ufo.c:66-97). Called ONLY from the five
  Channeling-Stone cutscene drivers (17 call sites, §2).
* **ACID (the BLOOD.TIM sheet family) / DROOL** — `Particle_AcidSpawn` (acid.c:11-29; callers
  `floatstinger.c:457/:485`, `twinfeeler.c:2243` — **enemy AI only, NO cutscene call site**) and
  `Particle_DroolSpawn` (drool.c:14; caller `split_head.c:1775` — enemy AI only). The water/ripple
  family (`water.c`) also has **no cutscene caller** (the per-driver-file grep found none).
* **WEATHER** — `Particle_EnvironmentSet(state, 127)` + `WeatherParticle_SystemUpdate`
  (particle.c:3733-3827 / :103-151). Cutscene drivers switch weather MID-CUTSCENE (§2 T-15..T-19).

### 1.2 The map7_s03 ending "god-FX" suite (driver-owned, NOT envEffect slots)
`map7_s03`'s overlay header binds **no** particle slots (`map7_s03/header.c:69-91` all NULL) — the ending
FX are driven by the driver fns themselves + the per-frame hook `.func_44 = func_800E9874`
(`header.c:63`, body `map7_s03_3.c:8233-8252`):

```c
// map7_s03_3.c:8233-8252 (func_800E9874 — the per-frame FX hook, runs every map frame incl. cutscenes)
func_800E1854();                                  // the lightning state machine (states 0..15)
if (D_800F4820 != 0) {
    if (D_800F4838 == 0) { func_800D5E78(); func_800D7D08(); }   // the noise-grid interference bank
    func_800D917C();                               // the 80-slot god-walker particle family
}
if (D_800F4830 > 0) { func_800D8858(D_800F4830 - 1); }           // the god-birth BEAMS
```
Components:
* **The noise-grid interference bank**: `func_800D7E50(pos)` init (memset + emitter anchor, :1288-1302),
  `func_800D71B0(pos, n)` the 200-slot spherical particle spawn (:842-910), `func_800D75D0` advance +
  `func_800D77E4` the **41×25 G4 8×8-texel screen grid draw** (:944-1176), `func_800D7D74(0)` the random
  explosion bursts (30 particles + `Sfx_Unk1694`, :1260-1286), `func_800D71A4(color)` the grey scalar.
* **The 80-slot god-walker family**: `s_800F3D48[80]` (FS_BUFFER_27) + the per-step **table walker**
  `func_800DA774(row)` (:2526-2563: count law + `Rng_SetSeed(0)` resets, type-99 rows) →
  `func_800DA550(row)` (:2477-2524: position/spin/size, types 0/1/2, the sprite-frame table
  `D_800EC680[Rng…/Q12(1.0f)]` :2513) — advanced/drawn per frame by `func_800D917C` through
  `func_800D9DF8`/`func_800D9C20` (update) and `func_800D8D90`/`func_800D8954` (POLY_FT4 sprite draw,
  clut row `field_A + field_E`).
* **The walker tables** (per driver fn — each fn has its own `s_800ED7E0_ptr*` table):
  `D_800CC320[8]` (:6590-6599, `D_800ED7E0`, func_800E62CC), `D_800CC63C[27]` (:7223-7251,
  `D_800ED8B0`, func_800E7380), `D_800CCD20[5]` (:7652-7658, `D_800ED8EC`, func_800E787C),
  `D_800CCE80[10]` (:7869-7880, `D_800ED984`, func_800E86BC), and func_800E8D20's `D_800ED9BC`.
  Row shape: `{pos, size-class, spawn-radius, count-lo, count-hi, scale-lo, scale-hi, ?, type,
  ?-flag, y-vel, ?, rate, flags_28}` (types 0/1/2/3; type 99 = `Rng_SetSeed(0)` reset).
* **The god-birth beams**: `func_800D8858(idx)` (:1548-1562) → `func_800D87D4` →
  `func_800D82AC` (radial 16+12+4-segment POLY_G4 beams, colors 0x141414/0x102020, :1408-1424) +
  `func_800D8454` (the vertical gradient pillar, :1431-1517) at the `D_800EC018[3]` world anchors,
  + the DR_MODE tpage-640 draw (`func_800D8738` :1519-1528).
* **The lightning/WorldEnv state machine**: `func_800E1788(state)` (:4411-4421, the setter) →
  `func_800E1854` (:4621-4860, states 0..15, each pulling a `D_800ED274` choreography row), the bolt
  spawners/mesh (`func_800E2664/E27D0/E28F4/DD738/DBAE8`, the 16×6 POLY_G4 mesh `func_800E2C28`),
  the static-on-Harry 400-slot family (`func_800DAD54/DB288/DB154`, :2695-2897) and the ground-static
  grid (`func_800DD7D0/868`).

**THE UPDATE LAW (the §3 question, answered):** during cutscenes these FX do NOT run through
`Map_CutsceneObjectsUpdate` (which is camera/actor data, called per-frame by the chain containers —
`func_800E3B6C:5561`, `func_800E3C48:5591`, `func_800E3D18:5640`, `func_800E3E84:5663`). They run via
the overlay header's `.func_44` hook (`func_800E9874`), which the game calls every frame in every map
state — cutscene or not. The drivers only **arm/clear** the gates (`D_800F4820/4824/4830/4838`), **init**
the buffers (`func_800D7E50` + `func_800D947C`), walk their **per-step tables** (`func_800DA774`) in the
fn tails, and toggle the WorldEnv states (`func_800E1788`). The families therefore SURVIVE camera cuts
(they are world/screen FX independent of the DMS camera) and are cleaned up when a driver's default/END
clause clears `D_800F4820` (e.g. `func_800E787C:7592`, `func_800E86BC:7819`, `func_800E8D20:7979`) or
the fn tail's stage-3/kill rows fire.

---

## 2. THE FX TRIGGER TABLE (cutscene → step → effect → spawn call + params)

The census: every particle/FX spawn-or-control call site inside the 53 driver fns (port
`driver_semantics.json` `fnGroups` = the locator; each site verified in the decomp). "unextracted" =
no corresponding row in `tools/driver_semantics.json`; "unwired" = no consumer in `src/sh1_dms.c`.

| # | cutscene (port name) | driver fn / step | effect + spawn call (decomp cite) | params | extracted? | wired in walk? | port system invoked at cutscene time? |
|---|---|---|---|---|---|---|---|
| T-01 | AQRM (fn 2) | func_800D3420 case 0 | **FIRE lit**: `sharedData_800D8568_1_s05` config block + `sharedFunc_800CAAD0_1_s05()` (map4_s01_2.c:828-847) | mode `field_1=3`, flags 0x11, count 0xFA(250), heights -0x2333/-0x1333, radius 0x400, origin (0xB04B0, 0x132CE) = Q12(176.29, 19.14); + fire light (lightIntensity 2.5, light at the origin, :850-858) + `WorldEnv_TransitionStart(11,11,&D_800D5B00,0,Q12(100))` | **NO** (no fx row; the light-intensity rows ARE extracted — AQRM `lightIntensities` ×4) | NO (fire mode/start rows absent) | **PARTIAL** — the fire family boots (ER0401→overlay MAP4_S01, `kFireCfgMap4S01` = this exact config, sh1_fire.c:174-178) but in sustained mode `field_1=0` from t=0 (see F-3) |
| T-02 | AQRM (fn 2) | func_800D3420 case 9 | **FIRE killed**: every `g_Particle_Buffer[i].field_A = 0` + `Sd_SfxStop(Sfx_Unk1540)` + light/env restore (map4_s01_2.c:933-953) | all 450 slots cleared at Timer3≈140 | NO | NO | NO (the port's fire never goes out) |
| T-03 | CAFE2 | MapEvent_AirScreamerIntroCutscene case 15 | **GLASS break 1**: `sharedFunc_800CCB8C_0_s01(&D_800CCA1C,&D_800CCA28, Q12(2.5),Q12(0.05),Q12(0.6),Q12(0.4),Q12(0.1),0)` (map0_s01_events.c:688) + `Sfx_WithFlagsPlay(Sfx_Unk1373,…)` :689 | pane (0.8,-1.4,267.7)→(0.3,-1.4,267.7) (Q12, :570-571); timer 115 | NO (audio-only rows; cutscene_audio_table.json:661 cites the break for AUDIO) | NO | **PARTIAL** — the port's room-mode glass fires the SAME break at hardcoded event tick 258 (8.6 s) on the module's own clock (sh1_glass.c:188-189 + the W117 event-tick law) — see F-4 |
| T-04 | CAFE2 | same fn case 17 | **GLASS break 2**: `sharedFunc_800CCB8C_0_s01(&D_800CCA40,&D_800CCA4C, Q12(3.0),Q12(0.08),Q12(0.4),Q12(0.4),Q12(0.058),0)` (map0_s01_events.c:701) + Sfx 1374/1375 | pane (0.8,-1.4,273.9)→(0.3,-1.4,273.9); timer 146 | NO | NO | PARTIAL (module tick 311 = +53 ticks) |
| T-05 | AMUSE1 | func_800E3244 case 2 (per-frame) | **BLOOD at Harry's hand**: `func_800E73B4(g_Cutscene_Timer)` (:2493) → `func_8005F6B0(&NPC_CHARA(0), &pos, 9, 15)` (map6_s04_2.c:3900, USA; `1` pre-USA) while timer ∈ (6.0, 8.0) | 1 droplet/frame (arg2=9: var_s5=1, unkCount=16, the exact-position form) at Harry's `HarryBone_RightHand` bone + offset (10,-17,30) (map6_s04_2.c:3881-3897); blood color-type 15 | NO | NO | **NO — the blood system does not exist in the port** (F-1) |
| T-06 | LAST3 (vial path) | func_800E514C case 49 (per-frame) | **BLOOD birth bursts**: `func_8005F6B0(g_SysWork.npcs, &pos, 8, 1)` (map7_s03_3.c:6470) every ~0.2–0.3 s | 3 droplets/burst (arg2=8: var_s5=3, unkCount=16) at NPC0 + (0.2,-0.9,0.2), timer 418→498 (the 80 s birth window) | NO | NO | NO (F-1) |
| T-07 | AMUSE1 | func_800E3244 case 6 (:2515) | **SMOKE spawn** (parasite): `func_800E7944(0)` → square form, 28 puffs, tpage/size params (map6_s04_2.c:4032-4045) + `sharedFunc_800CB7F4_1_s01()` :4044 | anchored at the Parasite's bone `npcBoneCoordBuffer[0x1F]` (:4001), timer 59 | NO | NO | **PARTIAL/WRONG** — the smoke family boots standing at the MAP1_S01 origin stand-in (-59.2, 99.5) (sh1_smoke.c:472-477) — off-camera for this room (F-2) |
| T-08 | AMUSE1 | func_800E3244 case 8 (:2528) | SMOKE retarget to the NEW parasite NPC1 bone (`npcBoneCoordBuffer[1]`, stage 1 shrink: field_A=0x11E, field_1=0x10, map6_s04_2.c:4047-4053) | — | NO | NO | NO |
| T-09 | AMUSE1 | cases 7/9 (:2521/:2534) + case 10 (:2543) + skip (:2657) | SMOKE bone-follow per frame (`func_800E7944(2)`) + **clear** (`func_800E7944(3)` → kill every type 13/14 slot, :4054-4065) | — | NO | NO | NO (the port's smoke never clears; documented KNOWN for room mode, W87-i) |
| T-10 | UFO1 | func_800DCDDC cases 6/7/8/9 | **UFO saucer spawn per frame**: `Particle_UfoSpawn(&D_800E200C, Q12(0.5), Q12(0.05), 0)` (map1_s03.c:1523/1528/1534/1539) + case 9's drift law (:1541-1551) | origin D_800E200C = binary .data; 4 spawn states | NO | NO | PARTIAL/WRONG — standing emitter at the (0,0,0) stand-in (F-5) |
| T-11 | UFO2 | func_800D6BC0 cases 6/7/9 | `Particle_UfoSpawn(&D_800D7D88, Q12(0.6), Q12(0.15), 0)` (map4_s05.c:411/416/426) | origin (155,-16,28) code :394-396 | NO | NO | PARTIAL — verbatim origin, but standing from t=0 (F-5) |
| T-12 | UFO2 | case 8 | **close-up + BEAM**: `Particle_UfoSpawn(&D_800D7D88, Q12(1.0), Q12(0.2), 1)` (map4_s05.c:421) | arg3&1 = the full-screen beam variant | NO | NO | NO (beam = `--ufo-beam` CLI only) |
| T-13 | UFO3 | func_800EC42C cases 6/7/9 + case 8 | spawns (map5_s01.c:880/885/1015) + close-up (Q12(1.0),Q12(0.1),1) :890 | origin D_800F0180 binary .data | NO | NO | PARTIAL/WRONG (stand-in origin) |
| T-14a | UFO4 | func_800D2658 cases 6/7/9 (5-saucer loop) + case 8 | `Particle_UfoSpawn(&D_800D4174[i], Q12(0.5), Q12(0.05), i==0)` (map6_s01_2.c:777/786/795/823) — only saucer 0 beams | ring center (-23,-1,18) code :735-739 | NO | NO | PARTIAL (verbatim center; the 5-emitter ring degenerates per the port's own doc) |
| T-14b | UFO5 | func_800CFC34 cases 6/7/9 + tail 11/12/13 | 15-saucer loop `Particle_UfoSpawn(&D_800D3B78[i], …)` (map6_s02_2.c:473/489/498/582) + the per-saucer skip gate (:580) | origins binary .data | NO | NO | PARTIAL/WRONG (stand-in origin) |
| T-15 | RSU | func_800EB11C case 0 (:184) | **weather on**: `Particle_EnvironmentSet(2,127)` + `WeatherParticle_SystemUpdate(0,mapIdx,0)` + `sharedFunc_800D0B18_0_s00(6)` (map6_s00.c:184-186) | weather state 2 at cutscene start | NO | NO | NO (static room weather; no mid-cutscene switch) |
| T-16 | RSU | case 10 (:236) | weather change → state 6 mid-cutscene | — | NO | NO | NO |
| T-17 | RSU | default END (:303) | weather state 6 again at cutscene end | — | NO | NO | NO |
| T-18 | ENDAB (fn func_800E787C) | step 31 + per-frame ≥31 | `Particle_EnvironmentSet(2,127)` + `WeatherParticle_SystemUpdate(0,mapIdx, step!=31)` (map7_s03_3.c:7258-7266) | the credits-tail weather | NO | NO | NO |
| T-19 | ENDBB (fn func_800E86BC) | step 8 + per-frame ≥8 | `Particle_EnvironmentSet(2,127)` + `WeatherParticle_SystemUpdate(…)` (map7_s03_3.c:7665-7673) | — | NO | NO | NO |
| T-20 | OPEN | MapEvent_CutsceneOpening case 1 (:501) | `WeatherParticle_SystemUpdate(0, mapIdx, 0)` (map0_s00_2.c:501) — weather re-init during the alley chase | — | NO | NO | NO (minor — no weather change, re-init only) |
| T-21 | LAST4 (fn func_800E62CC; loads ENDAA/ENDBA DMS) | case 9 (:6695) / case 11 (:6718) | **god-FX init + ARM**: `func_800D7E50(&NPC_CHARA(2).position)` + `func_800D947C()`; `D_800F4820=1; D_800F4824=0` | anchor = the Incubator chara position | NO | NO | NO (F-6) |
| T-22 | LAST4 (same fn) | fn tail per-frame (:6935-7005) | the god sub-machine: rand bursts `func_800D7D74(0)` (:6947-6963), `func_800D71A4(32)` at step≥34, the beams gate `D_800F4830=1/2` for steps 30-39 (:6967-6982), the **D_800ED7E0/D_800CC320** per-step table walker (:6984-7002) | table :6590-6599 | NO | NO | NO |
| T-23 | LAST5 (fn func_800E7380) | case 5 (:7134-7141) + tail (:7196-7220) | god-FX init+ARM at PLAYER pos + the **D_800ED8B0/D_800CC63C** dolly walker + `func_800D7EF0()` | — | NO | NO | **YES** — the W148 tail feed (sh1_dms.c:7288-7312 → `sh1_lightning_epilogue`) + g_lnWorld[80]/g_lnDolly (sh1_lightning.c:517-545) |
| T-24 | ENDAA/ENDAB (fn func_800E787C) | case 1 (:7283-7306), 17 (:7420-7427), 20 (:7455-7458), 23 (:7497), 27 (:7513-7519), 31 (:7538-7541) + tail (:7605-7649) | god-FX arm/re-init/beam-gate toggles (`D_800F4820/4824/4834/4838`, `func_800D7E50` ×4, `func_800D88CC/func_800D7CEC`) + the **D_800ED8EC/D_800CCD20** walker + the beams `D_800F4830=3` for steps 1-6 + `D_800F4820=0` at END | — | NO | NO | NO (F-6) |
| T-25 | ENDBA/ENDBB (fn func_800E86BC) | case 1 (:7699-7703), case 4 (:7741), case 8 (:7770) + tail (:7825-7865) | god-FX arm (`func_800D7E50`+`func_800D947C`+`D_800F4820=1`+`D_800F4838=1`), the noise-grid gate toggles, disarm at 8; the **D_800ED984/D_800CCE80** walker + rand bursts | — | NO | NO | NO (F-6) |
| T-26 | ENDC (fn func_800E8D20) | case 0 (:7904-7908) + case 3 (:7924 `func_800D7ED0()` clear) + tail (:7989-8029) | god-FX init+ARM + the **D_800ED9BC** walker + rand bursts | — | NO | NO | NO (F-6) |
| T-27 | LAST12 (fn func_800E3F30 prelude) | case 0/15 (:5742/:5815) | the **white-noise overlay** `D_800EDA04` (the STP-masked self-blend sprite pair :5686-5718) | — | **YES** (`fxFlags` ×3) | **NO consumer** (dead data — F-9) | n/a (the RGB output is the STP-identity trick) |
| T-28 | LAST12 (fn func_800E4714) | case 19 (:5995 state 1), case 22 (:6017-6038 states 2/3 at t>230/285), case 25 (:6060 ground-static) | lightning states + ground-static arm | — | Partial (the k_semLnHooks hardcode) | **YES** (sh1_dms.c:5311-5330 hooks + :6361-6362 thresholds) | YES (sh1_lightning) |
| T-29 | LAST5 (fns func_800E70F0/func_800E7380) | cases 0/4/0/5 | lightning states 4/5/7/8 + static-on-Harry + epilogue | — | Partial (k_semLnHooks) | YES | YES |
| T-30 | LAST3 (fn func_800E514C) | case 31 (:6336), case 56 (:6549) | **lightning states 9/10** | — | NO | NO | NO (F-7 — the module supports them, the walk never fires them) |
| T-31 | LAST4 (fn func_800E62CC) | cases 5/7/9/13/17 (:6658/:6668/:6691/:6729/:6751) | **lightning states 11/12/13/14/15** (the birth/god strikes) | — | NO | NO | NO (F-7) |
| T-32 | LAST12 prelude (func_800E3F30) | case 0 (:5484/:5488) | lightning states -1/6 | — | NO | NO | NO (F-7) |
| T-33 | AQRM/AQSH1/SQSU/CAFE/POOL1/etc. | various | `WorldEnv_PresetsSet`/`TransitionStart` rows (lighting/fog, NOT particles) | — | YES for AQRM(1)/SQSU(2)/ENDAA(1)/ENDAB(1)/ENDBA(2); the walk fires them (`sem_envpair`) | YES | YES (the env pair rows are C6's overlap; noted for scope) |
| T-34 | LAST4/ENDAA/ENDAB/ENDBA/ENDBB pre-switch | steps≥12/1-13/6-9 | `Vibration_Rumble()` rows | — | YES (`rumbles` rows; trace-only, no controller target) | n/a | n/a |

Puzzle-scene drivers OUTSIDE the 44-DMS census (scripted cutscenes with letterbox; the port's room-mode
families cover some):
* map7_s01 `func_800D8FF8` (the clock-key **glass break**, :962 — `Q12(2.4), Q12(0.022), Q12(0.18),
  Q12(0.2), Q12(0.05)`, GLASS.TIM load :905) — port room-mode: fires at event tick 243 (KNOWN, WORKLOG
  :12823 "pixel-proven").
* map1_s01 `func_800D7308` (the chemical-statue **smoke**, :238-252, the +6 s kill :265-272) — port
  room-mode: standing column, the kill documented missing (W87-i).
* map1_s05's boiler-flare scene (the fn at map1_s05.c:188-281: `field_1=1` at case 2, the
  lightIntensity decay) — port room-mode: the standing fire; the flare scene unextracted (room-mode
  scope, noted).
* map7_s01 `func_800D8A5C` (the water-tap **drips** — AUDIO-only drip timers + Sfx_Unk1642/1643,
  :752-808; no particle call — correctly no VFX gap).

---

## 3. FINDINGS (every missing/unwired trigger; both cites; confidence)

Confidence: H = decomp+port both read at the cited lines; M = one side inferred.

* **F-1 (HIGH — NEW, likely the owner's "blood"): the BLOOD particle system is absent from the port,
  and both cutscene blood triggers are unextracted.** Engine: `func_8005F6B0`
  (env_effects.c:782-984) spawns ParticleType_1 droplets + the D_800C42E8[24] splat decals; the
  cutscene callers are AMUSE1 case 2's `func_800E73B4(g_Cutscene_Timer)` → one droplet/frame at
  Harry's right-hand bone while timer ∈ (6,8) (map6_s04_2.c:3878-3905, called at :2493 — the
  hand-cut scene that lures the parasite) and LAST3 case 49's 3-droplet bursts every ~0.2-0.3 s during
  the 80 s vial-path birth (map7_s03_3.c:6454-6472). Port: `rg ParticleType_1|8005F6B0|blood` over
  `PoC/src` finds NO blood family (only the acid family's BLOOD.TIM sheet, `acid_tim_data.h` — a
  different system, and the `BloodyLisa/Incubator` charas); `driver_semantics.json` AMUSE1/LAST3 carry
  no blood/fx rows (`spawns2` kinds are modelLoad/slotSpawn/slotDespawn only; the `fxFlags` kind exists
  but only LAST12's D_800EDA04 rows use it). No walk consumer exists. A6 §5.4 mentions the LAST3 burst
  only as "a driver-side envEffect trigger example" — never flagged as missing. **Root cause class: an
  unextracted row family (a `semFx` kind for `func_8005F6B0`/`func_800E73B4`) + a missing engine module.**
* **F-2 (HIGH — NEW for cutscene mode): AMUSE1's parasite SMOKE is spawned/retargeted/cleared by the
  driver; the port's smoke module is a standing room-mode emitter at the WRONG ORIGIN.** Engine rows:
  spawn `func_800E7944(0)` at case 6 (map6_s04_2.c:2515 → :4032-4045), retarget `func_800E7944(1)` at
  case 8 (:2528), bone-follow `(2)` at cases 7/9 (:2521/:2534), clear `(3)` at case 10 + the skip path
  (:2543/:2657 → :4054-4065); the emitter follows the Parasite's bone (:3996-4028). Port:
  `sh1_smoke.c:457-488` boots the verbatim MAP6_S04 stage-0 config but `field_14/18/8 = the MAP1_S01
  origin` stand-in (:472-477, "the NPC bone the PoC does not animate"), from frame 0, and
  `smoke_stage(1/3)` is `__attribute__((unused))` (:498-517, "the cutscene is not scripted").
  `driver_semantics.json` AMUSE1 has NO smoke rows. The module header documents the stand-in (KNOWN for
  room mode; the cutscene-wiring gap is the C4 finding). Visible result: during `--cutscene AMUSE1` the
  smoke column stands ~160 m away at (-59.2, 99.5) — effectively missing.
* **F-3 (HIGH — NEW for cutscene mode): AQRM's fireplace fire is cutscene-scripted (lit at case 0,
  killed at case 9); the port burns a standing mode-0 fire from t=0 and never kills it.** Engine:
  the config block + `sharedFunc_800CAAD0_1_s05()` at map4_s01_2.c:828-847 (mode `field_1=3`, 250
  particles, origin (176.29, 19.14)) — the ONLY fire start in map4_s01 (no `Map_WorldObjectsInit`
  fire: the grep shows the single `sharedFunc_800CAAD0_1_s05` call site at :847) — and the full-buffer
  kill at case 9 (:933-953) with the light/env restore. Port: `sh1_fire.c:63-72` (the module header)
  states it plainly: "the PoC has no cutscene scripting, so all three rooms boot the engine's OWN
  sustained mode field_1 == 0 … a later cutscene port can drive the field_1 = 3 → 1 sequence the game
  uses"; `kFireCfgMap4S01` (:174-178) IS this cutscene's config verbatim. `driver_semantics.json` AQRM
  has no fire rows. The fire family does render in cutscene mode (ER0401 → overlay MAP4_S01; the live
  loop ticks/renders it, sh1_preview.c:387-388 + sh1_main.c:7363) — so the owner sees *a* fire, but it
  is lit at t=0, never decays per mode 3, and never goes out at case 9 (the engine's scene ends with
  the fire extinguished + WorldEnv 7,4). CAVEAT: ER0401's GLB fireTex emission predates the W87 fix
  (glbs_extras_refresh.py:190-193) — on stale GLBs the family may bind via the fallback sheet; behavior
  identical (compiled-in FIRE.TIM).
* **F-4 (MEDIUM): CAFE2's glass breaks are not walk rows; the port fires them on the room-mode module
  clock.** Engine: the breaks fire at the driver's case 15/case 17 (timer 115/146) — map0_s01_events.c:
  688/:701 with the verbatim params. Port: `sh1_glass.c:105-116` ("the PoC has no cutscene scripting …
  the module fires the overlay's break(s) at the EVENT's own tick by default") + the derived event
  ticks 258/311 (:188-189, the W117 law — computed FROM the same timer chain). Gaps: (a) the module
  clock is a fixed 8.6 s derivation that EXCLUDES the engine's two player-paced message steps
  (cases 5/7, map0_s01_events.c:627/:635 — "event-internal I/O" per sh1_glass.c:177-187), so with the
  real per-page voice timing the engine's break fires later than the port's; (b) not step-driven — no
  step↔row correspondence exists for any future skip/pause feature; (c) `EventFlag_47` (set at case 13,
  map0_s01_events.c:674) gates the engine's GLASS.TIM load row — the port models the POST-event room
  unconditionally. The glass SYSTEM itself (break params, spawn walk, the retry law) is binary-proven
  verbatim (sh1_glass.c:118-134) — the gap is only the cutscene wiring class.
* **F-5 (HIGH): the five UFO cutscenes' saucer spawns are unextracted; the port's UFO family is a
  standing room-mode emitter.** Engine: 17 `Particle_UfoSpawn` sites across the five drivers (T-10..T-14b
  cites; the port's own `sh1_ufo.c:31-52` catalogues them all — the module was built FROM this census).
  Port: `sh1_ufo.c:173-187` ("the spawn is CUTSCENE-GATED … The PoC models the POST-event room: the
  module fires the overlay's per-frame spawn cadence at the emitter position"). Gaps: the saucer spawns
  from t=0 instead of the driver's case-6 window; the step-8 close-up/beam variant (`arg3 & 1`) is
  CLI-only (`--ufo-beam`); the case-9 drift laws stay in the catalog; and for MAP1_S03/MAP5_S01/
  MAP6_S02 the emitter origin is the documented (0,0,0) stand-in for the binary-only `.data` origins
  (sh1_ufo.c:180-183) — the saucer for UFO1/UFO3/UFO5 renders at/near the world origin, i.e. **off-screen
  for their authored cameras**. `driver_semantics.json` UFO1-5 carry no ufo rows (verified: no
  `spawns2`/`fxFlags` entries for any UFO driver).
* **F-6 (HIGH — partially KNOWN, now scoped to the whole ending family): the god-FX walker tables and
  gates are wired for ONE of the six ending fns only.** The port's `sh1_lightning.c` carries the
  80-slot god-walker (`g_lnWorld[80]` :517-537, the `D9DF8/D9C20/D8D90/D8954` modes) and the
  `D_800ED8B0`/`D_800CC5C8` dolly table (:423-445), and the walk feeds ONLY the `func_800E7380` path
  (sh1_dms.c:7288-7312, "LAST5 fn1 at steps >= 5"). The other four fns' rows — `func_800E62CC`'s
  `D_800ED7E0`/D_800CC320 + case 9/11 arm (T-21/T-22), `func_800E787C`'s `D_800ED8EC`/D_800CCD20 + the
  six arm/gate rows (T-24), `func_800E86BC`'s `D_800ED984`/D_800CCE80 (T-25), `func_800E8D20`'s
  `D_800ED9BC` (T-26) — have NO rows in `driver_semantics.json` and NO wiring. Their tables' raw data
  IS in the decomp (D_800CC320 :6590, D_800CCD20 :7652, D_800CCE80 :7869 — the same class the port
  already extracted for D_800CC5C8). Additionally: the **noise-grid interference bank**
  (`func_800D7D08`→`D75D0`/`D77E4` + the 200-slot `func_800D71B0` + `func_800D7D74` bursts) is a
  DOCUMENTED OPEN ITEM even for LAST5 (sh1_lightning.c:52-55, W139's note at :539-546), and the
  **god-birth beams** (`func_800D8858`→`82AC`/`8454` at the `D_800EC018[3]` anchors, gated by
  `D_800F4830`) have NO port representation at all (no refs to 800D8858/800D7F2C/800D8454 in
  `PoC/src`). A6's E37/A6 §6 documented this family missing at W134; W135/W148 closed the LAST5 slice
  (the lightning module + the dolly feed); the END* slice + the noise grid + the beams remain open.
* **F-7 (MEDIUM — NEW): lightning states 6 and 9-15 are never fired by the walk — LAST3 and LAST4
  play with NO lightning.** Engine: `func_800E1788(9)`/`(10)` in func_800E514C (map7_s03_3.c:6336/
  :6549), `(11)/(12)/(13)/(14)/(15)` in func_800E62CC (:6658/:6668/:6691/:6729/:6751), and
  `(-1)/(6)` in func_800E3F30 (:5484/:5488). Port: the module PORTS the full state machine
  (sh1_lightning.c:1470-1619 handles states 6/7/8/9/11/12/13/14/15) and the W158-era E2E proves the
  nine `k_semLnHooks` rows fire — but the hook table (sh1_dms.c:5311-5330) covers ONLY LAST12-fn1 and
  LAST5-fn0/fn1. No rows exist for the states above (verified: `driver_semantics.json` LAST3/LAST4
  carry no lightning/fx rows). So during the port's LAST3/LAST4 playback (the vial path's birth +
  the ENDAA/ENDBA scenes) the god-birth lightning never fires, even though the renderer is present.
* **F-8 (MEDIUM — NEW): mid-cutscene WEATHER switches are unextracted (RSU, ENDAB, ENDBB; + OPEN's
  re-init).** Engine cites in T-15..T-20. Port: no `weather`/`Particle_EnvironmentSet` row kind exists
  in `driver_semantics.json` (the census of row kinds: fxFlags/spawns/spawns2/... — none for weather);
  the cutscene boot applies only the room's static env pair (`worldEnvPairs` covers
  `WorldEnv_PresetsSet` only, a different system — the fog/preset pair, not the particle recipe).
  RSU's snow-onset beat (state 2 at case 0 → state 6 at case 10) and the two ending-credit weather rows
  never fire. (A6 §5.1 documented the weather compile gate law and named ENDAA's driver example, but
  no row/wiring was ever built.)
* **F-9 (LOW): LAST12's `fxFlags` (D_800EDA04, the white-noise overlay) are extracted but DEAD — the
  walk has no `fxFlag` consumer.** `driver_semantics.json` LAST12 carries the three rows (:5683/:5742/
  :5815 cites); `rg fxFlag PoC/src` finds no consumer (only SfxFlag hits). The visual impact is nil in
  RGB terms — the overlay is the STP-masked self-blend trick whose RGB output is the identity (the
  port's own analysis at sh1_ufo.c:66-100 for the same primitive class) — but the DR_STP write-mask
  side effects (stale-pixel persistence) are unmodeled, and dead extracted rows are a data-hygiene
  finding.
* **F-10 (LOW — KNOWN-REMAIN confirmations, not re-reported as new): (a) the map7_s01 clock-key glass
  and the map1_s01 chemical smoke are puzzle scenes outside the 44-DMS walk; the port fires the former
  at event tick 243 (WORKLOG :12823, pixel-proven) and the latter as the standing smoke column with
  the +6 s kill omitted (W87-i, WORKLOG :15428). (b) The room-mode family render path DOES run during
  cutscene playback — the live loop ticks and renders fire/glass/acid/smoke/drool/ufo
  (sh1_preview.c:387-426; the shot paths sh1_main.c:7436-7441/:7710-7716) — the gaps are the
  CUTSCENE-SCRIPTED triggers, not the render plumbing. (c) A6 E37's epilogue-dolly family is closed
  for LAST5 (W148).**

---

## 4. VERIFIED-CLEAN

* **The lightning/static module vs its covered drivers**: `k_semLnHooks` (sh1_dms.c:5311-5330) — the
  9 rows correctly mirror LAST12-fn1 cases 19/22/25 and LAST5-fn0/1 cases 0/4/0/5 (decomp :5995/
  :6017-6039/:6060/:4810-4847/:7043-7045/:7107/:7141); the case-22 threshold block
  (sh1_dms.c:6361-6362: state 2 at t>230, state 3 at t>285) matches map7_s03_3.c:6017-6038 exactly
  (state 2 at >230, state 3 at >285 — the engine's `D_800F481B` latch one-shots).
* **The glass module's break law**: the break params, positions (D_800CCA1C/28/40/4C = the verbatim
  Q12 constants, map0_s01_events.c:570-575), the retry law (binary-proven, sh1_glass.c:118-134) and the
  MAP7_S01 break (:962's params in sh1_glass.c:15-17) are verbatim; the W117 event-tick arithmetic
  documented in the module header.
* **The fire configs**: `kFireCfgMap1S05/Map3S05/Map4S01` (sh1_fire.c:164-178) match the three decomp
  config blocks (map1_s05.c:289-304; map3_s05.c step 10 per the module's own cite; map4_s01_2.c:828-843
  — re-verified line-by-line this audit: every field matches, including field_20/24 = 0xB04B0/0x132CE).
* **The smoke configs**: `kSmokeCfgMap1S01`/`kSmokeCfgMap6S04` (sh1_smoke.c:447-455) match map1_s01.c:
  238-250 and map6_s04_2.c:4032-4042 (the W87-i line-accuracy audit stands; this audit re-checked the
  six stage-0 fields).
* **The UFO family port**: the per-frame cadence, the one-shot draw law, the 4-quad emission and the
  ENBAN sheet law (sh1_ufo.c:18-152) are the decomp verbatim (W149); only the EVENT wiring is the gap.
* **The room-mode envEffect bindings in cutscene mode**: ER0401→MAP4_S01(fire), THR0006→MAP0_S01
  (glass; envFlag "Glass" while EventFlag_47 unset per env_effects.c:125-127 — the headless default
  matches), APU0002→MAP6_S04(smoke), SUFFFF/SPU03FF/RSRFCFF/ERFF01/RSU01FF→the five UFO overlays
  (room_env_table.json, all verified this audit).
* **The god-walker module for LAST5**: `g_lnWorld[80]`'s update/draw modes name the exact decomp fns
  (D9DF8/D9C20/D8D90/D8954, sh1_lightning.c:528-535) and the dolly table is the BIN-extracted
  D_800CC5C8 (:435-445, byte-exact per the module's validation note).
* **No false gap**: the ACID, DROOL and WATER/RIPPLE families have **no cutscene call sites** in the 44
  drivers (the per-file grep over all 23 driver files found zero
  `Particle_AcidSpawn`/`Particle_DroolSpawn`/`sharedFunc_800CBA4C_1_s02` hits) — the "blood" cutscene
  FX is `func_8005F6B0`, a distinct system; the acid(BLOOD.TIM)/drool(BLD.TIM)/ripple(BLD) families are
  enemy-AI/room-env systems and correctly have no cutscene rows to extract.

---

## 5. QUESTIONS

1. **The ending-fn name mapping.** The port JSON maps ENDAA/ENDAB→`func_800E787C` (which loads
   ENDAB.DMS :7289), LAST4→`func_800E62CC` (which loads ENDAA/ENDBA :6899-6904), ENDC→`func_800E8D20`.
   A1's table names the same fns differently (ENDAB=func_800E787C; ENDAA/ENDBA=func_800E62CC; ENDC=
   func_800E7380; ENDC-part2=func_800E8D20). The port convention (name = the DMS being sampled) looks
   defensible, but F-6/F-7's rows must attach to the fn (fnGroup), not the name — which C1/C2 section
   owns the reconciliation?
2. **What did the owner mean by "blood"?** This audit assumes AMUSE1's hand-cut (T-05) + LAST3's birth
   blood (T-06). If they meant the acid family's red BLOOD.TIM stream, note that family has no
   cutscene trigger in the decomp at all (enemy AI only) — there would be nothing to wire.
3. **The god-FX data tables**: `D_800EC680`/`D_800EC6EC` (the walker sprite frames), `D_800EC018[3]`
   (the beam anchors), `D_800EB810` (the noise-grid spawn radius) are non-matched overlay data — a
   BIN dump+decode (the W135 lightning-table route) is the prerequisite for an exact F-6 port.
4. **AQRM fire mode**: the engine runs mode `field_1=3` (ramp-down + spawn) for the whole scene (no
   later mode writes in func_800D3420 — verified) — i.e. the fireplace visibly BURNS DOWN during the
   scene. The port's mode-0 standing fire will look livelier. Worth a hardware reference capture before
   any fix chooses to model mode 3.
5. **The `fxFlags` row kind's intent** (F-9): was a consumer planned (the W134-A7 extractor emitted
   them "for other agents")? If not, the rows should be documented as data-only.
