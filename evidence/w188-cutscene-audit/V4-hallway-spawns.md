# V4 — W188 second-opinion re-verification: HALLWAY ghost + spawns (CLAIMS GA / GB / GC / SA)

Agent: V4 (independent re-derivation — every fact re-read at both repos, binaries re-parsed, runtime re-run).
PoC HEAD `b76ce38a` (built clean, `make -j2` = nothing to do — binary was current). Decomp `ae9ba34`.
Scratch: `/home/z/my-project/work/scratch_v4/` (ER02FD.glb + glbs_chara + input symlinked; HALLWAY runs from its authored room embed).

**Verdicts: GA = TRUE · GB = TRUE · GC = TRUE · SA = TRUE** (each with the small numeric/citation corrections noted below — none of which change any verdict).

---

## CLAIM-GA — HALLWAY ghost child renders as the wrong, opaque actor → **TRUE**

### (a) Decomp side — re-read with my own eyes
`func_800DF21C` (HALLWAY), `src/maps/map7_s02/map7_s02_2.c`:
- `:2124` — `Chara_Load(0, Chara_GhostChildAlessa, &g_SysWork.npcBoneCoordBuffer[0], CHARA_FORCE_FREE_ALL, NULL, NULL);`
- `:2128-2129` — `Chara_Spawn(Chara_GhostChildAlessa, 0, Q12(100.0f), Q12(-100.0f), 0, 3);` / `Chara_Spawn(Chara_Dahlia, ...)`
- `:2241` — `Dms_CharacterTransformGet(&NPC_CHARA(0).position, &NPC_CHARA(0).rotation, "ALESSA", g_Cutscene_Timer, FS_BUFFER_11);` → NPC0 (the ghost child) is driven by the **ALESSA** DMS track every tick the timer ≥ 0 (`:2237` gate).
- Name-matching law: `Dms_CharacterGetIdxByName` is `strncmp(charaName, entry->name, 4)` (dms.c:86) — the driver's "ALESSA" call resolves the DMS file's **ALES** entry (HALLWAY.DMS roster = `DAHL, ALES, HERO, LIGH, L_IN` — my own parse of `assets/sh1/ANIM/HALLWAY.DMS`, charaCount=5, ceOff=0x2C, name at entry+4).
- Ghost transparency class: `chara_file_infos.c:43` — `/* GhostChildAlessa */ { FILE_ANIM_TAR_ANM, FILE_CHARA_TAR_ILM, FILE_CHARA_TAR_TIM, Q8(0.25f), BlendMode_Additive, ... }` (ABR-1 Additive). No `CharaModelTransparentSet` touches Alessa/GhostChildAlessa — the only MAP7_S02 TransparentSet sites are Dahlia (`dahlia.c:459`) and Kaufmann (`kaufmann.c:439`), `#ifdef MAP7_S02`, `true` only.

### (b) PoC side — the wrong-actor pipeline
- `ANM_DMS_NAMES` (`src/sh1_anm.c:1682-1767`): `:1684` carries `{ "ALES", "Alessa" }` (also `{ "AR", "Alessa" }`). **No row of this table maps any DMS name to `GhostChildAlessa`** (grep over the whole table; GhostChildAlessa appears only in `ANM_CHARA_IDS:1783` and `ANM_CHARA_STEMS:1818` `{ "GhostChildAlessa", "TAR" }` — the staging stem map, not the DMS-pairing map).
- Boot auto-actor (`src/sh1_main.c:5807-5859`): the roster loop probes `<DMS-name>.glb` then `sh1_anm_dms_glb_stem(roster[a])` — for `ALES`: ANM_DMS_NAMES→"Alessa"→ANM_CHARA_STEMS→"AR" → stages `glbs_chara/AR.glb` (the comment at :5815-5819 says exactly this, HALLWAY.DMS's ALES named as the motivating case).
- `sh1_chara_bind_dms` (`src/sh1_anm.c:3353-3383`): resets every `dmsIdx = -1` (:3362-3363), then pairs DMS entries to instances strictly via ANM_DMS_NAMES 4-char strncmp + chara-name strcmp (:3364-3380). The ALES entry pairs with the instance named "Alessa" — i.e. the **AR.glb** instance. Nothing pairs GhostChildAlessa → the staged TAR instance keeps `dmsIdx = -1`.
- Spawn-side: the walk fires `Chara_Spawn Chara_GhostChildAlessa` at step 0 → `sh1_anm_chara_slot_spawn("GhostChildAlessa")` (`sh1_anm.c:4529-4560`): primary path only writes `inst->despawned = 0` — **no position, no rotation, no stateStep** (the engine's spawn.c:108-115 writes never ported — see CLAIM-GC). An instance with `dmsIdx<0 && !hasSpawn` is never re-positioned in the actor TRS tick (`sh1_anm.c:2604-2648`) → keeps its memset-zero `posQ12` = world origin ("~100 m off-room", the W112-B class, comment at `sh1_anm.c:1711-1716`).
- AR's own class: `AR.glb` materials are `sh1xStp: 0` on **all 10** materials (my GLB parse) + `AR.ILM` has **0/483** AB-flagged prims (see (c)); the render pass-select (`sh1_water.c:5534-5556`) sends `charaT<=0 && !charaStp` materials down the standing `alphaMode` chain (BLEND → `RP_BLEND_TEX`, the punch-through **opaque** form, no ABR blending). Nothing in HALLWAY TransparentSets AR (driver_semantics `charaTransparents: []`).

### (c) Binary facts — re-parsed myself (`assets/sh1/CHARA/`)
- **TAR.ILM: 467/467 prims AB-flagged** (bit 7 of prim byte @7 = isTransparent, `IlmPrimitive`/model.h:33-35 — parsed with the PoC's own ILM layout, `tools/ilm2gltf.py:661-677`). 19 models/19 meshes, 467 prims total, all 467 set. (Matches the claim's 467/467 exactly; also matches the in-tree census comment `sh1_scene.c:80`.)
- **TAR.TIM: 154/160 CLUT entries STP-set** (flag=0x08 CLUT, 16×10 halfwords; 6 entries are plain 0x0000 — all in CLUT row 3). The claim said **150/160** — my count is 154/160 (`160 − 6 zeros`). The qualitative statement (TAR.TIM CLUT entries STP-set, ghost class) is TRUE; the specific count in the claim is off by 4.
- Nuance worth recording: **AR.TIM has the same 154/160 STP-set CLUT** — the TIM alone does not make TAR the ghost; the differentiator is the **ILM prim AB flags (TAR 467/467 vs AR 0/483)** + ABR-1, exactly the PSX law the PoC's pass-select implements (`sh1_water.c:5512-5531`).
- TAR.glb materials: all 10 `sh1xStp: 1`, `sh1xBlendMode: BlendMode_Additive` → the per-texel-gated `RP_ADD_TEX` ghost pass. AR.glb: all 10 `sh1xStp: 0` → opaque chain.

### (d) Runtime — my own runs (scratch_v4, ER02FD.glb, `--cutscene-mode HALLWAY`)
Boot staging + binding (FOGPOC_VERBOSE=1, `v4_hallway_boot.log`):
```
[cutscene] auto-actor DAHL -> glbs_chara/DARIA.glb (the DMS roster's own chara load, via the ANM_DMS_NAMES map)
[cutscene] auto-actor ALES -> glbs_chara/AR.glb   (the DMS roster's own chara load, via the ANM_DMS_NAMES map)
[cutscene] auto-actor HERO -> glbs_chara/HERO.glb (the DMS roster's own chara load)
[cutscene] load-row chara GhostChildAlessa -> glbs_chara/TAR.glb (the driver's own Chara_Load/Chara_Spawn row ...)
[anm-chara] DMS entry 'DAHL' -> chara 'Dahlia'
[anm-chara] DMS entry 'ALES' -> chara 'Alessa'
[anm-chara] DMS entry 'HERO' -> chara 'Harry'
...
[cutscene] step 0: Chara_Spawn Chara_GhostChildAlessa (spawn.c:79-101 — the first-free-slot law)
[anm-chara] slot spawn GhostChildAlessa: the host primary already staged — the identity row is the primary itself
```
→ staged: DARIA + **AR** + HERO + **TAR**; the ALES track binds to **AR**; TAR binds nothing. The walk's SetState rows target the slot chara GhostChildAlessa (TAR) — e.g. `step 4: NPC0 SetState 8 ... the slot chara is GhostChildAlessa` → `[anm-chara] GhostChildAlessa: driver SetState -> anim status 10 (1 instance)` — the visible AR figure receives no driver anim states (in the --chara-isolation boot the same write prints `driver SetState -> 'GhostChildAlessa': no staged instance`), i.e. the AR figure is un-animated by the driver, as claimed.

Pixel-diff isolation (t=8, 320×224):
- `DARIA+HERO` vs `DARIA+HERO+TAR` → **0 / 71680 changed pixels** — the true ghost (TAR) contributes **0 pixels**.
- `DARIA+HERO` vs `DARIA+HERO+AR` → **1582 changed pixels**, bbox x 145–169, y 64–186 — a standing figure exactly where the ALES track stands (dump: ALES at (103.14, 0, −98.83), camera at (100.89, −1.63, −98.97) looking at (103.13, −0.96, −98.81) — the child is dead-center in front of the camera). That figure is the **opaque** AR Alessa.
- Sanity control: `DARIA+HERO+TAR --chara-pos 103.14,0,-98.83` → **837 changed pixels** (bbox x 133–204, y 137–200) — TAR renders fine when placed, proving the 0-pixel default-boot result is the origin parking, not a render skip.

**GA verdict: TRUE.** (Minor corrections: STP count is 154/160 not 150/160; AR.TIM shares the same STP-set CLUT — the prim AB flags are the differentiator. Neither changes the claim.)

---

## CLAIM-GB — HALLWAY case-10 timer_C6 fade never runs → **TRUE**

### (a) Decomp case-10 body (`map7_s02_2.c:2194-2204`) — quoted:
```c
case 10:
    NPC_CHARA(1).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);
    NPC_CHARA(0).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);
    if (NPC_CHARA(0).timer_C6 > Q12(1.0f))
    {
        NPC_CHARA(0).timer_C6 = Q12(1.0f);
        NPC_CHARA(1).timer_C6 = Q12(1.0f);
        SysWork_StateStepReset();
    }
    break;
```
The ramp (0.25/s to 1.0) runs every tick of case 10 — a **~4 s multi-second fade** (≈120 ticks @30 fps) — and only the cap crossing fires `SysWork_StateStepReset()` (game.h:506-513 sets `sysStateSteps[0]=NO_VALUE` → default clause = END).

### (b) PoC — the immediate-END check vs the ramp block
- The check (`src/sh1_dms.c:7950-7954`), at the TOP of each walk iteration, BEFORE `sem_enter_step` (:8071) and everything else:
```c
if (step < 0 ||
    step > (p->semFnIdx < SH1_DMS_SEM_FNS ? p->semMaxStep[p->semFnIdx] : 0) ||
    (sem_step_in(p, p->semStepReset, p->semStepResetN, step) &&
     !sem_exit_call(p, step, 2, 0, ""))) {   /* W137: UFO5 case 11 */
```
  HALLWAY carries a stepReset row at step 10 → `sem_step_in` is TRUE on step 10's FIRST tick; `sem_exit_call(…,2,…)` is 0 for HALLWAY (the kind-2 exception table `k_semCExits` = `sh1_dms_dr_tab.h:6884-6894` holds only `UFO5 0 11 2 0 ""` — no HALLWAY row) → the third clause is TRUE → the terminal branch fires → `sem_end(p); return;` (:8068-8069).
- The timer_C6 ramp block sits 500 lines LATER in the same loop (`sh1_dms.c:8456-8522`), after `sem_enter_step`/jumps/fades/sfx/blood — it never runs for step 10 because the terminal branch returned first. The block's own W169 cap-gated reset (:8486: `if (tc->firesStepReset && tc->capQ12 >= 0 && raw > tc->capQ12)`) is dead for HALLWAY (see (c)).

### (c) Row data
- `tools/driver_semantics.json` HALLWAY: `timerC6s` = 2 rows at step 10 (`npc 1` cite :2195, `npc 0` cite :2196, `op "grow"`, `rateF 0.25`, `capQ12 4096`, `capShared true`); `stepReset` = 1 row at step 10 (cite :2202). **`firesStepReset` appears nowhere in the whole JSON** (grep: 0 matches) — the embed parse defaults it to 0 (`sh1_dms.c:2736`), and the compiled twin is explicit: `k_semCTimerC6s[0..1]` = `{ 10, 0, 1, 0, 1024, 4096, -1, 0, 0 }` / `{ 10, 0, 0, 0, 1024, 4096, -1, 0, 0 }` (HALLWAY owns the first two rows per the driver-table ref `k_semCTimerC6s + 0, 2`) — last field `firesStepReset = 0` in BOTH. So even the W169 cap-gated reset is dead, as claimed.

### (d) Runtime — `FOGPOC_STEPTRACE=1 FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1`, `--cutscene-mode HALLWAY --benchmark 2400` (`scratch_v4/v4_hallway_cct.log`):
- **Exactly 1 `step=10` steptrace line** (`grep -c 'step=10'` = 1): `[steptrace] step=10 fn=0 timer=61.00 msgIdx=-1 audioIdx=15`, immediately after the last `step=9` hold tick.
- **0 `timer_C6` lines** (with VERBOSE + CUTTRACE both on, both the `LOG_DBG` at :8506 and the cuttrace at :8517 would print if the block ran — neither does).
- **0 `[cutscene] step 10:` case-body prints.**
- Then the END cascade: `[cutscene] driver walk: the DEFAULT clause — the cutscene END (step 10)` followed by the full `the END:` cluster (Player_ControlUnfreeze(false), flag EventFlag_560, border retract, slot clears/despawns, light restore).

vs. the engine's ~4 s / ~120-tick fade. **GB verdict: TRUE.**

---

## CLAIM-GC — Chara_Spawn rows never apply x/z/angle → **TRUE**

### (a) Engine writes (`src/bodyprog/chara/spawn.c:103-121`) — quoted:
```c
NPC_CHARA(i).model.controlState = 0;
NPC_CHARA(i).model.stateStep    = stateStep;          // :108

// Set default start position.
NPC_CHARA(i).position.vx = posX;                      // :111
Collision_SurfaceGet(&surface, posX, posZ);
NPC_CHARA(i).position.vy = surface.floorHeight;       // :112-113
NPC_CHARA(i).position.vz = posZ;                      // :114
NPC_CHARA(i).rotation.vy = rotY;                       // :115
```
(plus `model.charaId = charaId` :95 and `AnimFlag_Visible` :117-119.)

### (b) PoC spawn fire (`sh1_dms.c:6829-6867`) — quoted core:
```c
if (s->kind == 0) {
    /* the SPAWN — the engine's first-free-slot allocation ... */
    int slot = -1;
    for (int n = 0; n < SH1_DMS_SEM_SLOTS && slot < 0; n++)
        if (!p->semSlots[n][0]) slot = n;
    ...
    if (slot >= 0) {
        snprintf(p->semSlots[slot], sizeof(p->semSlots[0]), "%s", chara);   // NAME ONLY
        sh1_anm_chara_slot_spawn(chara);                                    // staging
    }
}
```
No `s->x/s->z/s->angle/s->stateStep` is read anywhere on this path (the JSON row carries `x 88064, z -249036, angle -1024, stateStep 17` — dead fields at fire time). `sh1_anm_chara_slot_spawn` (`sh1_anm.c:4529-4576`) writes only `despawned = 0` (primary path) / the identity-row rebind (alias path) — **no position of any kind**. Consequence for an instance whose DMS track is never read: `dmsIdx = -1`, and unless the room's own charaSpawns matched (`sh1_chara_bind_spawns`, `sh1_anm.c:4658-4686`, charaId-keyed), `hasSpawn = 0` too → the actor-TRS tick (`sh1_anm.c:2604-2648`) writes neither the DMS branch nor the `else if (inst->hasSpawn)` branch → the memset-zero origin (the W112-B class, comment `sh1_anm.c:1711-1716`; the else-if class exactly at :2639-2648 as claimed).

### (c) KITCHEN1 corpus case
- Decomp: `map7_s02_2.c:1500` (func_800DD2D4, case 5) — `Chara_Spawn(Chara_Bloodsucker, 64, Q12(21.5f), Q12(-60.8f), Q12_ANGLE(-90.0f), 17);` (Q12_ANGLE(-90°) = −1024; stateStep 17). The DMS tail reads ONLY the HERO track (`:1581-1587` — `Dms_CharacterTransformGet(&PLAYER_CHARA()... "HERO" ...)` + camera; no NPC read), so the Bloodsucker's position comes solely from the spawn.
- PoC row (`driver_semantics.json` KITCHEN1 spawns): step 5, kind spawn, `x 88064 (Q12 21.5)`, `z -249036 (Q12 -60.8)`, `angle -1024`, `stateStep 17`, `spawnFlags 64` — faithful data, never applied. `dmsReads: []`.
- The "never-queried ENEM" note EXISTS — but at **`sh1_anm.c:1762-1764`** (the W167 CLD4 comment block: "the rest are the LIGH/L_IN light pair, the world-object tracks ADOO/SFLA/BIN/BABY and KITCHEN1's never-queried ENEM"), **not** `sh1_dms.c:1762-1764` as the claim cites (KITCHEN1.DMS roster is `HERO, ENEM, LIGH, L_IN` — my parse; ENEM is the never-queried roster entry).

### (d) Runtime (cheap — foreign-room boot)
KITCHEN1's authored room is **ER00FE** (driver→room map `sh1_dms.c:170-193`: `{ "KITCHEN1", "ER00FE" }` at :175 — the claim's "ER03FD room?" guess is wrong; ER03FD belongs to the ENDAB/ENDBB/ENDC/LAST* family). No ER00FE.glb is staged anywhere (checked fixtures/, PoC/input, poc-802/glbs_all), so I booted from ER02FD.glb (same MAP7_S02 overlay, foreign room) with glbs_chara staged:
```
[cutscene] auto-actor HERO -> glbs_chara/HERO.glb
[cutscene] load-row chara Bloodsucker -> glbs_chara/ROD.glb (...)
[anm-chara] DMS entry 'HERO' -> chara 'Harry'      (the ONLY binding)
[cutscene] step 3: Chara_Load Chara_Bloodsucker (the preload for the later Chara_Spawn — spawn.c:14-19)
[cutscene] step 5: Chara_Spawn Chara_Bloodsucker (spawn.c:79-101 — the first-free-slot law)
[anm-chara] slot spawn Bloodsucker: the host primary already staged — the identity row is the primary itself
```
Pixel isolation at t=40 (mid drain scene): `HERO` vs `HERO+ROD` → **0 / 71680 changed pixels** — the staged Bloodsucker instance is never visible in-frame. (Caveat: foreign-room boot; in the authored ER00FE boot the room's own charaSpawns could in principle bind it, but the walk itself still writes no position — the code path (b) is room-independent.)

**GC verdict: TRUE** (with two cite corrections: the ENEM note lives at sh1_anm.c:1762-1764; KITCHEN1's room is ER00FE, not ER03FD).

---

## CLAIM-SA — step −1 / default-clause spawn rows never fire → **TRUE**

### (a) The three PoC sites
1. `sem_enter_step` returns before the spawn loop for step < 0 — `sh1_dms.c:6645`: `if (step < 0 || step >= SH1_DMS_SEM_STEPS) return;` (the spawn loop is at :6829-6867, inside the same function, after the return).
2. The terminal branch treats `semStep < 0` as END — the first clause of the `sh1_dms.c:7950-7954` check (`step < 0 ||`), whose body (:7956-8069) ends in `sem_end(p); return;` (:8068-8069).
3. `sem_end` (`sh1_dms.c:7236-7589`; claim said 7236-7587 — off by 2 lines at the tail, same function) fires the **−1 rows of OTHER families only**: `sem_animflag_fire(p, -1)` :7250, `sem_sfxpos_fire(p, -1)` :7251, `sem_default_crossfade_rows(p)` :7255, `sem_player_calls(p, -1, 0)` :7289, flagWrites :7330-7346, clears :7374-7386, envPairs :7398-7421, fireKills :7432-7453, lensFlares :7469-7495, lightInts :7515-7553. **There is no −1 spawn firing anywhere in sem_end.**

### (b) Decomp sites
- PARK: `map6_s04_2.c` func_800E1D50 default clause — `:1995` `Chara_Spawn(Chara_MonsterCybil, 0, Q12(26.5f), Q12(108.5f), Q12(1.0f / 32.0f), 3);` after `:1994` `Chara_ProcessLoads();` — the engine spawns her AT THE END (the walk's fg0 load row is `:1966` `Chara_Load(0, Chara_MonsterCybil, ..., -1, NULL, NULL)`).
- OPEN: `map0_s00_2.c` MapEvent_CutsceneOpening default clause — `:220-222`: `// Load Cheryl character.` `Chara_ProcessLoads();` `Chara_Spawn(Chara_Cheryl, 0, Q12(-29.5f), Q12(128.7f), Q12(-0.3125f), 1);`.

### (c) JSON rows (tools/driver_semantics.json)
- PARK spawns include `{ chara: "Chara_MonsterCybil", kind: "spawn", step: -1, x 108544 (Q12 26.5), z 444416 (Q12 108.5), angle 128 (Q12 1/32), stateStep 3, cite map6_s04_2.c:1995 (default) }` (plus fnGroup-3 step-0 rows from func_800E2724 — a different event fn).
- OPEN spawns include `{ chara: "Chara_Cheryl", kind: "spawn", step: -1, x -120832, z 527155, angle -1280, stateStep 1, cite map0_s00_2.c:222 (default) }`.
- The compiled twin is equally dead: `k_semCSpawns[56] = { -1, 0, 0, 0, "Chara_MonsterCybil" }` (PARK) — exists, never fires.

### (d) OPEN early-return (`sh1_dms.c:4929-4936`) — quoted:
```c
if (!strcmp(base, "OPEN")) {
    p->driver = &s_openDriver;
    /* W137: MapEvent_CutsceneOpening carries the post-switch DMS feed ... */
    p->semFeedFn[0] = 1;
    return;
}
```
This returns BEFORE the GLB embed tab load (:4973-5021) and the compiled-table attach (:5028-5041); OPEN also has NO compiled entry at all (k_semCDrivers lists 43 of 44 names — OPEN absent), and `sh1_dms_sem_reset` had already zeroed `semSpawnsN` (:2118). So OPEN's JSON rows are dead data on every route.

### Runtime (mine)
- PARK (foreign ER02FD boot, `v4_park.log`): `[cutscene] driver SEMANTICS armed from the COMPILED tables (PARK: ... 4 fn group(s) ...)`; staging `auto-actor HERO -> HERO.glb` + `auto-actor MSB -> MSB.glb`; bindings `DMS entry 'HERO' -> chara 'Harry'` + `DMS entry 'MSB' -> chara 'MonsterCybil'` — **the boot roster stages AND DMS-binds MonsterCybil from t=0 on the MSB track** (the engine's actor only exists after the END spawn). The walk: `step 0: Chara_Load Chara_MonsterCybil (the preload ...)` is the ONLY spawn-family line; **zero `Chara_Spawn` lines**; `[cutscene] fn group 0 END — event-dispatched groups 1..3 never auto-follow; the walk ends at fn group 0's own END` → the END cluster fires the −1 rows of OTHER families (`step -1: LensFlare_LensFlareEnable()` ×2, EventFlag_441, the slot-0 clear print) — **no spawn at the END**, exactly as claimed.
  - Nuance on "renders her from t=0": the actor is live and MSB-track-driven from t=0, but in the fg0 playback she is never actually in-frame — the fg0 camera track (196 kf, the walk's ~1.9 s = frames 0-19) looks away from her the whole time (my dump: MSB 145-162° OFF-axis behind the camera at frames 0-20; only at frame 21+, past the fg0 walk's end, does a camera cut bring her to the 28.5° half-fov edge). A pixel diff (`HERO` vs `HERO+MSB`, t=3/6.5/17) is 0/71680 — staging/binding live, visibility camera-dependent (and `--cam` cannot prove otherwise: `--cutscene` overrides `--cam/--fixcam` per `--help`).
- OPEN (authored room THRFF03.glb, `v4_open.log`): only `auto-actor HERO -> HERO.glb` staged (roster = HERO only — no load-row staging since semSpawns is empty), `DMS entry 'HERO' -> chara 'Harry'`, **zero Chara_Spawn lines**, and the END is the OPEN sub-machine's own default clause (`the OPEN sub-machine's default clause — Player_ControlUnfreeze(false) + ... (the natural branch, map0_s00_2.c:213-214 + the shared tail :217-222; steps[0] walked 13 -> 14 = the default)`). No Cheryl ever staged/spawned.

**SA verdict: TRUE.**

---

## Corrections to the wave-1 claims (none verdict-changing)
1. **GA**: TAR.TIM STP count is **154/160** (6 zeros), not 150/160. AR.TIM carries an identical 154/160 STP-set CLUT — the ghost/opaque differentiator is the ILM prim AB flags (TAR 467/467 vs AR 0/483) + ABR-1, not the TIM alone.
2. **GC**: the "never-queried ENEM" note is at **sh1_anm.c** :1762-1764, not sh1_dms.c.
3. **GC**: KITCHEN1's authored room is **ER00FE** (sh1_dms.c:175), not ER03FD; ER00FE.glb is not staged, so the runtime check ran as a foreign-room boot (the code-path findings are room-independent).
4. **SA**: sem_end spans 7236-**7589** (claim said 7587) — same function, trivial.
5. **GB**: the compiled `k_semCTimerC6s` rows for HALLWAY carry explicit `firesStepReset=0` (in addition to the JSON omitting the key entirely) — both sources dead, W169 doubly confirmed.

## Runtime artifacts
- `scratch_v4/v4_hallway_boot.log` (staging/bind), `v4_hallway_full.log` (full walk, 1×step-10, END), `v4_hallway_cct.log` (STEPTRACE+CUTTRACE+VERBOSE).
- `scratch_v4/v4_kitchen1.log`, `v4_park.log`, `v4_open.log`.
- Pixel isolation: `scratch_v4/shots/v4_x_dahl_hero{,_tar,_ar}.png`, `v4_k1_base/v4_k1_rod.png`, `v4_x_tar_placed.png`; DMS dump `v4_hall_dump.csv`.
