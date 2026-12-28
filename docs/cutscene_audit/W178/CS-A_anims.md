# CS-A2 — HERO default-walk animations during cutscenes (REDUCED SCOPE, REPORT ONLY)

Audit target: user bug "HERO animations playing default walking animations during cutscenes (walks-in-place / plays the default walk when the original plays a cutscene-specific anim)".
Sources: decomp `/home/z/my-project/repos/decomp`, port `/home/z/my-project/repos/PoC`. All cites are `file:line` in those trees. No files were modified.

---

## 1. ENGINE FREEZE LAW (decomp)

**Player_ControlFreeze** — `src/maps/common/characters/player.c:245-266`:
- `player.c:257` `g_Player_DisableControl = true;`
- `player.c:255` `g_Player_CutsceneState = PlayerCutsceneState_RunForward;`
- `player.c:266` `Player_ExtraStateSet(playerChara, playerExtra, PlayerState_Reset);` (macro: `PLAYER_EXTRA().state = state` etc., `include/bodyprog/player/player.h:508-517`)
- (`Player_ControlUnfreeze` is `player.c:295-359`; with `setIdle=true` it writes `ANIM_STATUS(HarryAnim_Idle, true)` = status 53 + kf 503, `player.c:312-319`; with `false` it just `Player_ExtraStateSet(None)`, `player.c:321-324`.)

**The gate** — `Player_Update`, `src/bodyprog/player/player_control.c:880-933`:
- `player_control.c:909-916`: `if (!g_Player_DisableControl) Player_LogicUpdate(...); else g_MapOverlayHdr.func_B8(player, extra, boneCoords);`
- `player_control.c:918-925`: same pattern for `Player_PositionUpdate` → `g_MapOverlayHdr.func_BC`.
- `player_control.c:927`: `Player_AnimUpdate(...)` always runs.

**Walk-cycle selection lives inside Player_LogicUpdate** (`player_control.c:1283`): e.g. walk-forward status write `player_control.c:3340` (`extra->model.anim.status = ANIM_STATUS(HarryAnim_WalkForward, false)`), idle writes `:3272/:3287`, the base walk/idle loop rows `:211-216, :259-262`.

**Player_AnimUpdate** (`player_control.c:1055`) switches on `PLAYER_EXTRA().state`: the cutscene states (`PlayerState_Unk61`…`PlayerState_Unk162`, incl. `PlayerState_Unk84` at `:1076`) all fall to a bare `break` at `:1114` — no anim re-selection; only `PlayerState_None` (`:1120-1133`) runs the normal `Switch0/Switch1` anim update.

**THE LAW:** while `g_Player_DisableControl` is true, the entire locomotion selector (`Player_LogicUpdate`, the ONLY writer of the default walk/idle statuses) is never called — the default walk is dead code during a cutscene. The hero's anim status is (a) written once by the driver via `Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), N, …)` → `Player_AnimStateSet(N)` (`player.c:597-629`, sets `PLAYER_EXTRA().state = N`), and (b) advanced per tick by the map's frozen-player updater `g_MapOverlayHdr.func_B8` (for map7_s02: `sharedFunc_800CDAA8_0_s02`, wired at `src/maps/map7_s02/header.c:127`), e.g. state 51 → `func_8007FC48(player, extra, ANIM_STATUS(200, false))` (`include/maps/common/shared/sharedFunc_800CDAA8_0_s02.h:217-251`), which resolves the map's anim-info table row (`g_MapOverlayHdr.field_38[i].status_2 == 400`) and writes `model.anim.status = field_38[i].status + 1` + the row's start time (`player_control.c:8852-8882`). The anim playback itself keeps advancing (Player_AnimUpdate runs at `:927`), but nothing re-selects a walk.

---

## 2. WHO FREEZES THE PLAYER IN CUTSCENES (decomp)

- **The cutscene state path does NOT freeze.** `SysState_EventCallback_Update` (`src/bodyprog/events/game_sys_states.c:805-814`) only dispatches: `g_MapOverlayHdr.mapEventFuncs[g_MapEventParam]()`. Grep of `src/bodyprog/events/` for `Player_ControlFreeze|Player_ControlUnfreeze|g_Player_DisableControl` = **0 hits**.
- **Each driver freezes itself at cutscene start (case 0) and unfreezes at its end.** Grep across `src/maps/**`: every `Player_ControlFreeze()` call is inside a per-map driver; e.g. HALLWAY `func_800DF21C` `src/maps/map7_s02/map7_s02_2.c:2108` (case 0) freeze, `:2215` (default clause) `Player_ControlUnfreeze(false)`. (`SysState_Gameover` uses `g_MapOverlayHdr.playerControlFreeze()` — `game_sys_states.c:865` — but that is the game-over path, not cutscenes.)
- **HALLWAY driver** (`map7_s02_2.c:2093-2257`, DMS = `FILE_ANIM_HALLWAY_DMS` loaded at `:2117`):
  - case 0 `:2107-2138`: `Player_ControlFreeze()` `:2108`, DMS load + `Dms_HeaderFixOffsets` `:2117-2119`, chara loads/spawns `:2123-2129`.
  - case 1 `:2140-2149`: NPC SetState 6/25 `:2141-2142`, **PLAYER SetState 51 `:2143`**, `Model_AnimFlagsClear(&PLAYER_CHARA().model, AnimFlag_Visible)` `:2145`.
  - cases 4/7: NPC 8/27 `:2161-2162`, NPC 10/12 `:2176-2177`.
  - default `:2214-2234`: `Player_ControlUnfreeze(false)` `:2215`, visibility restore `:2233`.
  - **Per-tick tail after the switch** `:2237-2256`: `Dms_CharacterTransformGet(&PLAYER_CHARA().position, &PLAYER_CHARA().rotation, "HERO", …)` `:2239` (+ALESSA/DAHLIA/LIGHT/camera `:2241-2253`, hero rotY +16.88° `:2255`). **The DMS writes position/rotation/camera only — never an anim** (`src/bodyprog/chara/dms.c:54-77` `Dms_CharacterTransformGet` writes pos/rot only).
- **The shared per-tick updater while frozen:** `Player_Update` calls `func_B8` instead of `Player_LogicUpdate` (`player_control.c:913-916`). For map7_s02 `func_B8 = sharedFunc_800CDAA8_0_s02` (`header.c:127`; declared `include/maps/common/characters/player.h:6`). It HANDLES/HOLDS the player: for state 51 (enabled by `include/maps/map7/map7_s02.h:4 #define HAS_PlayerState_Unk51`) it decays moveSpeed, writes the map anim status via `func_8007FC48(..., ANIM_STATUS(200, false))` (`sharedFunc_800CDAA8_0_s02.h:217-251`, call at `:230`), and honors `g_Player_CutsceneState` TurnLeft/TurnRight (`:237-246`). So yes — the shared updater is what holds/drives the hero; the driver only seeds the state, the DMS only moves him.

---

## 3. THE HERO ANIM WRITE MECHANISMS (decomp)

**`Event_CharaAnimCmdExecute`** — decl `include/bodyprog/events/events_util.h:105`, def `src/bodyprog/events/events_util.c:97-157`. For the player (`chara == &PLAYER_CHARA()`):
- `CharaAnimCmd_SetState` → `g_MapOverlayHdr.playerAnimStateSet(animState)` (`events_util.c:106-109`) = `Player_AnimStateSet` (map7_s02 wiring `header.c:134`; note `include/bodyprog/map/map.h:502`), which sets `g_Player_CutsceneState` for Walk/Run/Turn states and otherwise `Player_ExtraStateSet(state)` (`player.c:597-629`).
- `CharaAnimCmd_AwaitAnimEnd` → `playerAnimPlaybackStateGet()` (`events_util.c:116-124`; def `player.c:651-683`, map-table indexed `player.c:656-658`).
- `CharaAnimCmd_AnimLock/AnimUnlock` → `Player_AnimLock/Unlock` (`events_util.c:135-155`; `player.c:636-649`).

**Driver census** (hero-anim-affecting calls; all in the decomp):

`src/maps/map7_s02/map7_s02_2.c` (drivers per DMS loads at `:373/:546/:1455/:1817/:2117/:2762`):
- **HALLWAY** (`func_800DF21C`): freeze `:2108` (case 0); PLAYER SetState **51** case 1 `:2143`; unfreeze `:2215` (default). NPC 6/25 `:2141-2142`, 8/27 `:2161-2162`, 10/12 `:2176-2177`; per-tick DMS `:2237-2256`.
- **HIDDEN1** (`func_800DE1FC`, HIDDEN1_DMS `:1817`): PLAYER SetState **51** case 1 `:1855` + `Model_AnimFlagsClear(&PLAYER_CHARA().model, 2)` `:1856`; freeze `:1811` (case 0); unfreeze `:2048`.
- **KITCHEN1** (`func_800DD2D4`, KITCHEN1_DMS `:1455`): PLAYER SetState **144** case 3 `:1480`; case 4 gates on `PLAYER_CHARA().model.anim.status & 1` `:1487` and drives `g_Cutscene_Timer` from `PLAYER_CHARA().model.anim.time` `:1489`; freeze `:1453` (case 0); **no unfreeze** (end leaves the player in his cutscene anim).
- **NURSE1** (`func_800DA248`, NURSE1_DMS `:373`): PLAYER **51** case 0 `:390`, **72** case 5 `:416`, **51** case 8 `:430`, **155** case 15 `:459`; freeze `:369` (case 0).
- **NURSE2** (`func_800DAA4C`, NURSE2_DMS `:546`): PLAYER **156** case 1 `:559`, **157** case 4 `:573`, **158** case 8 `:608`; **`GameFs_PlayerMapAnimLoad(g_SavegamePtr->mapIdx)`** case 19 `:661`; unfreeze `:666`.
- Footnote (out of the 44 DMS drivers): PLAYER SetState **146** `:814` / **147** `:864` (`func_800DB738`) and **143** `:1091` (`func_800DC14C`) are non-DMS cutscenes in the same file.

`src/maps/map6_s04/map6_s04_2.c`:
- **PARK** fnGroup0 (`func_800E1D50`, PARK_DMS `:1954`): PLAYER **51** case 0 `:1972`, **113** case 1 `:1976`; freeze `:1944`; unfreeze `:1991`.
- **PARK** fnGroup1 (`func_800E219C`): PLAYER **168** case 1 `:2044`, **167** case 6 `:2067` (+`Model_AnimFlagsSet(&PLAYER_CHARA().model, 2)` `:2066`); freeze `:2030`; unfreeze `:2098`.
- **PARK** fnGroup2 (`MapEvent_CutsceneCybilDeath` `:2293`): PLAYER **162** case 3 `:2340`; freeze `:2315`; unfreeze `:2386`.
- **AMUSE1** (`func_800E3244`, AMUSE1_DMS `:2467`): PLAYER **170** case 1 `:2487`, **185** case 4 `:2500`, **160** case 6 `:2511`, **163** case 10 `:2542`, **151** case 12 `:2555`, **161** case 14 `:2575`; freeze `:2457`; unfreeze `:2663`. (`ModelAnim_StatusIncrement(&NPC_CHARA(1).model.anim)` `:2554` is an NPC, not the hero.)
- **AMUSE2/AMUSE2B** (`func_800E3EF4`, AMUSE2_DMS `:2754`, AMUSE2B_DMS `:3018`): PLAYER **51** case 2 `:2783`, **149** case 8 `:2812`, **150** case 15 `:2848`, **152** case 19 `:2869`, **188** case 22 `:2889`, **51** case 29 `:2933`, **53** case 39 `:2987`, **51** case 41 `:2997`, **51** case 50 `:3065`, **123** case 59 `:3109`; freeze `:2750`; unfreeze `:3148`.
- **LOOKAR** (`func_800E558C`, LOOKAR_DMS `:3290`): PLAYER **53** case 1 `:3312`, **70** case 3 `:3324`; freeze `:3286`; unfreeze `:3352`.

`src/maps/map1_s01/map1_s01.c`:
- **LOCKER** (`func_800D87C0`; the locker bg screen `func_800D8794` uses `FILE_TIM_LOCKER0_TIM` `:805`): PLAYER SetState **85** case 4 `:871`, **122** case 8 `:899`; freeze `:838` (case 0); unfreeze `:990`.
- (Same file, other non-DMS events: `func_800D7308` PLAYER **83** `:228`; silver-medallion `func_800D857C` PLAYER **59** `:762` + `AwaitAnimEnd` `:770` + `Event_CharaAnimPlayToEnd(&PLAYER_CHARA(), 60)` `:792`.)

`src/maps/map0_s00/map0_s00_2.c`:
- **OPEN** (`MapEvent_CutsceneOpening` `:72`): PLAYER SetState **53** `EventState_3` `:138`, **74** `EventState_5` `:150`; freeze `:108` (case 0); unfreeze(true) `:202` / unfreeze(false) `:213` (skip-steered default clause).

**Summary of mechanisms:** in these four files the ONLY hero-anim writers are `Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), <state>, …)` (plus one `GameFs_PlayerMapAnimLoad` in NURSE2 `:661`, one direct status READ in KITCHEN1 `:1487-1489`, and anim-flag visibility writes). No direct `PLAYER_CHARA().model.anim.status` writes, no `ModelAnim_StatusIncrement/Decrement` on the player, no `Player_ExtraStateSet` on the player.

---

## 4. THE PORT (`/home/z/my-project/repos/PoC`)

### (a) `src/sh1_dms.c` — freeze emulation, not a freeze gate

- **The port has no player-control freeze at all**: "the port has no player-control freeze to release (the viewer owns no gameplay state)" — `sh1_dms.c:6007-6008`. There is no `g_Player_DisableControl` analog and no locomotion selector (`Player_LogicUpdate` equivalent) that could be gated — the hero's status is pure data.
- **The freeze's anim effect is emulated as data rows**: `k_playerControlCalls` (`src/sh1_player_state_map.h:202-285`) carries per-driver freeze/unfreeze rows (HALLWAY: `{ "HALLWAY", 0, 0, 0 }` step 0 kind 0 cite `map7_s02_2.c:2108` at `:232`; unfreeze `{ "HALLWAY", 0, -1, 2 }` `:233`; KITCHEN1 freeze only `:248` — "the driver's default clause unfreezes nothing … the player keeps his cutscene animation", comment `sh1_dms.c:4864-4865`). `sem_player_calls` (`sh1_dms.c:4841-4858`, fired at each step entry `:5389` and at end `:5812`) turns kind 0 into `sem_player_state(p, step, 52)` → via `k_playerStateMap` row `{ "HALLWAY", 0, 52, 52 }` (`sh1_player_state_map.h:88`) writes **status 52 = Idle blend-in**; unfreeze kinds write 52/53 (`sh1_dms.c:4852-4854`; variant picker `sem_player_unfreeze_kind` `:4868-4878`).
- **Does the chara tick keep advancing a locomotion/walk anim?** Yes — the anim playback always runs per tick with whatever status is set: `sh1_anm.c:2616-2627` ("the ANM playback (Anim_CharaUpdate per tick — the anim runs even at dt=0 …)" → `anm_player_two_pass(&c->anm, …, &inst->lower, &inst->upper, dtQ12)` for the player). There is no cutscene hold on playback (same as the engine, where `Player_AnimUpdate` also runs, `player_control.c:927`). **But** there is also nothing that would *start* a walk during a cutscene — except the standing defaults: the chara-add default **`c->lowerStatus = c->isPlayer ? ANIM_STATUS(HA_WalkForward, false) : -1`** ("the defaults: Harry walks (the cutscene driver's own flow — Player_AnimStateSet(PlayerState_WalkForward) then the standard blend-in entry)") — `sh1_anm.c:2921-2946` (HA_WalkForward=2 → packed status 4, blend row `sh1_anm.c:646-647` kf 1-23 loop) — and the cutscene disarm reset `sh1_anm_player_set_status(4)` ("the player's anim status returns to the standing default … WalkForward entry status 4") — `sh1_main.c:827-831`.

### (b) `src/sh1_anm.c` (+ `sh1_playback_selfview.c`) — how the hero's anim status is chosen

Per tick, `sh1_cutscene_anim_script_tick` (`src/sh1_playback_selfview.c:97-179`) resolves the hero's status in this priority:
1. **Step semantics (charaStates rows)** — `sh1_dms_player_step_status` (`sh1_dms.c:4882-4898`; armed only if `sem_cdrv(p) && (semMsgsN>0 || semTimersN>0 || semStatesN>0)`, `:4883`): the armed driver's `Event_CharaAnimCmdExecute SetState` rows are applied through `sem_setstate_apply` (`:4907-4972`; PLAYER branch `:4966-4967` → `sem_player_state` `:4828-4837` → `k_playerStateMap` (`sh1_player_state_map.h:11-197`) → `sem_player_write` `:4820-4826`).
2. **Timer rows (the "DMS ANM track" analog)** — if no step semantics: `sh1_dms_driver_anim_state` (`sh1_dms.c:4300-4327`; GLB-embed `anims[]` first `:4304-4311`, then compiled `k_dmsTabAnims`/`k_dmsTabFiles` `:4312-4320` — HALLWAY has one: `{ 0, 103 }` at t=0, `src/sh1_dms_dr_tab.h:379` via the file entry `{ "HALLWAY", …, 73, 1, "HB_M7S02.ANM", 676 }` `:484`; then `driver->anims` `:4323-4326`), status via `sh1_dms_driver_anim_status` (`:4333-4350`). Last-row-wins by timer (`:4290-4294`).
3. **Nothing fires → the standing status persists** — which at cutscene start is the chara-add **DEFAULT WALK** (`sh1_anm.c:2944-2946`).

The **fallback/no-row laws** (the ones that produce a default walk):
- **UNRESOLVED (-1) rows write nothing**: "The UNRESOLVED rows (status -1 — the map's g_MapHeaderTable_38 unreconstructed) NEVER become the active row: the engine's own no-row-matching law writes NOTHING … so the PREVIOUS status stands" — `sh1_dms.c:4294-4299`, `:4330-4332`; `sh1_anm_player_set_status` guards `packedStatus < 0` (`sh1_anm.c:3730`). This is the port-side form of the known "115 anim-status rows (upstream-blocked: 19 maps' g_MapHeaderTable_38 unreconstructed)" (`PoC/WORKLOG.md:11213`). In the audited set only **2** timer rows are unresolved (GARAGE1 state 72 @78 s, HSPTL6 state 51 @105 s — `tools/cutscene_anim_status.json`); HALLWAY's row is resolved (status 103).
- **Map-status writes are gated on the map-ANM load**: a status ≥ 76 first requires `HB_M7S02.ANM` to load (GLB embed `sh1_anm_player_map_load_glb` first, then a 3-dir file probe, `sh1_playback_selfview.c:109-158`); on failure "the map-status write is SKIPPED (the player keeps the previous row's anim; the row is latched, not retried)" — `sh1_playback_selfview.c:151-156` and `:171-173`.
- The write itself: `sh1_anm_player_set_status` (`sh1_anm.c:3729-3752`) sets lower+upper `anim.status`, seeding `anim.time` from `HARRY_BASE_ANIM_INFOS[status].startKeyframeIdx` for odd map statuses (the engine's `func_8007FC48` fc48 seed law, comment `:3716-3728`). Idle pose = status 53/kf 503 (`sh1_anm_player_idle_pose`, `:3822-3834`).
- Map tables: `sh1_anm_map_table_arm` copies a map's rows into `HARRY_BASE_ANIM_INFOS[76+i]` (engine's `func_8007E8C0` law, `sh1_anm.c:734-756`); `MI_map7_s02` = 48 rows registered for `HB_M7S02.ANM` (`src/sh1_anm_map_infos.h:1282-…`, registry `:1434`), including the `ANIM_STATUS(51, false/true)` pair (kf 910+) that status 103 indexes.

**Bottom line for the port:** the hero's anim during a cutscene = last successful data write (step row → timer row), else the **chara-add default WalkForward (packed 4→5)**. The engine's "freeze" (forced `PlayerState_Reset` + gated locomotion selector) has no port equivalent except the data-row status-52 write that itself depends on the armed driver semantics.

---

## 5. VERDICT — ranked root-cause hypotheses for "HERO plays default walking"

**H1 — the port doesn't gate the hero's locomotion anim during cutscenes (engine freeze law missing): CONFIRMED as the structural root difference (most likely cause class).**
- For: the port states it outright (`sh1_dms.c:6007-6008`); the hero's standing status at cutscene entry is the **default WALK** (`sh1_anm.c:2921-2946`), and the per-tick playback advances it unconditionally (`sh1_anm.c:2616-2627`); the engine instead forces `PlayerState_Reset` at freeze (`player.c:266`) and kills the walk selector (`player_control.c:909-916`). The port's freeze emulation is itself only a data row (status 52, `sh1_dms.c:4848-4849`) that fires only when the step-semantics walk is armed (`sh1_dms.c:4883`, `:5389`) — with no armed semantics there is no idle write at all, so the default walk runs under the DMS transform track = walks-in-place.
- Against: once the armed HALLWAY rows fire (freeze→52, step1→103), the walk IS overwritten; so H1 alone needs a "rows didn't fire/write" condition (H3's skip law) to produce the visible symptom.

**H3 — the status→ANM mapping falls back when a row is absent: CONFIRMED as the enabling mechanism (not a walk-specific fallback).**
- For: the no-write laws are real — unresolved `-1` rows "write NOTHING … the PREVIOUS status stands" (`sh1_dms.c:4294-4299`), and a failed map-ANM load SKIPS+lATCHES the map-status write (`sh1_playback_selfview.c:151-156, :171-173`); the "previous status" at cutscene start is the default walk (`sh1_anm.c:2944-2946`), so any skipped/absent row = default walk persists.
- Against (for HALLWAY specifically): HALLWAY's row is fully resolved (state 51 → status 103; `tools/cutscene_anim_status.json` HALLWAY entry with the full cite chain; `k_playerStateMap` `sh1_player_state_map.h:87`; compiled timer row `sh1_dms_dr_tab.h:379/:484`; `MI_map7_s02` armed `sh1_anm_map_infos.h:1434`). The "115 upstream-blocked rows" (WORKLOG.md:11213) affect 19 other maps' tables — not map7_s02. Only 2 unresolved timer rows exist in the whole driver set (GARAGE1/HSPTL6).

**H2 — missed Event_CharaAnimCmdExecute / animStatus rows: DISPROVEN for the audited drivers.**
- Every hero SetState site from task 3 exists in `tools/driver_semantics.json` `charaStates` (HALLWAY 51@step1 citing `map7_s02_2.c:2143`; HIDDEN1 51@1 `:1855`; KITCHEN1 144@3 `:1480`; NURSE1 51/72/51/155; NURSE2 156/157/158; AMUSE1 170/185/160/163/151/161; AMUSE2 51/149/150/152/188/51/53/51; AMUSE2B 51/123; LOOKAR 53/70; PARK 51/113/168/167/162; LOCKER 85/122; OPEN 53/74) AND in `k_playerStateMap` (`sh1_player_state_map.h:87-89, 116-117, 140-165`) with status+mapAnm. The only decomp hero SetState sites absent from the port's DMS-driver set are the three **non-DMS** cutscenes in map7_s02_2.c (states 146 `:814`, 147 `:864`, 143 `:1091`) — outside the 44-driver scope, not the reported bug.

**H4 — the DMS ANM channel is not applied to the hero: DISPROVEN.**
- In the engine the DMS carries no anim channel at all — only position/rotation/camera (`dms.c:54-77`; the HALLWAY per-tick tail `map7_s02_2.c:2237-2256`). In the port, the anims[] "channel" (GLB embed / compiled tab / driver rows) IS applied to the hero through `sh1_cutscene_anim_script_tick` → `sh1_anm_player_set_status` (`sh1_playback_selfview.c:100-160`).

### The ONE most likely cause for the HALLWAY cutscene

**H1+H3 compound: the port never forces the hero out of his chara-add default WALK (no engine-style freeze/reset at cutscene entry — `sh1_anm.c:2944-2946`, `sh1_dms.c:6007-6008`), and the only write that would replace it (state 51 → status 103, `sh1_player_state_map.h:87`) never lands.** The two ways that happens, in order of likelihood given the walking (not standing) symptom:
1. **The step-semantics walk is not armed for the loaded HALLWAY.DMS** (`sem_cdrv`/msgs/timers/states empty → `bySteps=0`, `sh1_dms.c:4883`): then the freeze row's idle-52 write never fires either, and if the timer fallback's 103 write is skipped (map-ANM load failure below) or the fallback is unarmed (`tabIdx<0`, no `glbAnims`, `sh1_dms.c:4301-4321`), **status stays packed 4→5 (WalkForward loop, `sh1_anm.c:646-647`) for the whole cutscene while the DMS "HERO" track moves him — the exact walk-in-place symptom**.
2. The `HB_M7S02.ANM` map-ANM load fails (GLB embed absent + 3-dir probe empty → "the map-status write is SKIPPED … latched, not retried", `sh1_playback_selfview.c:151-156`): if the semantics walk IS armed this leaves the preceding idle-52 (standing Harry), which does NOT match the walking symptom — so if the user sees walking, the semantics arm (case 1) is the failing half.

Distinguishing test for the next agent (no file changes made): run HALLWAY with `FOGPOC_CUTTRACE=1` / `FOGPOC_ANM_TRACE=1` — the expected healthy trace is `step 0: the player's status 52` then `step 1: the player's status 103` plus `map table HB_M7S02.ANM armed: 48 rows`; absence of both step lines proves case 1, absence of the arm line proves case 2.

---

### Appendix — quick reference
- Engine freeze: `player.c:245-266`; gate: `player_control.c:909-927`; walk selection: `player_control.c:3340` (in `Player_LogicUpdate` `:1283`); cutscene-state hold: `player_control.c:1061-1114`.
- Driver freeze law: per-driver case 0 (HALLWAY `map7_s02_2.c:2108`), unfreeze at default clause (`:2215`); `SysState_EventCallback_Update` dispatches only (`game_sys_states.c:805-814`).
- Hero anim write mechanism: `events_util.c:97-157` (`SetState` → `Player_AnimStateSet` `player.c:597-629`); per-tick holder: `sharedFunc_800CDAA8_0_s02` (`map7_s02/header.c:127`, `sharedFunc_800CDAA8_0_s02.h:217-251`) → `func_8007FC48` (`player_control.c:8852-8882`).
- Port default walk: `sh1_anm.c:2921-2946` (packed 4), disarm reset `sh1_main.c:827-831`; resolution order: `sh1_playback_selfview.c:97-179`; no-write laws: `sh1_dms.c:4294-4299`, `sh1_playback_selfview.c:151-156`; HALLWAY data rows: `sh1_player_state_map.h:87-88, :232-233`; `sh1_dms_dr_tab.h:379, :484`; `tools/driver_semantics.json` (HALLWAY charaStates 51@step1); `tools/cutscene_anim_status.json` (HALLWAY 51→103 @0.0 s); `sh1_anm_map_infos.h:1282-1434` (MI_map7_s02, 48 rows, HB_M7S02.ANM).
