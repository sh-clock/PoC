# V2 — HERO default-walk + phantom Cybil re-verification (W188 second-opinion wave)

Agent: V2 · PoC HEAD `b76ce38a84e7f144fa7da4ae562afec36a7d9495` (verified `git log -1`; tree clean; binary rebuilt at HEAD via `make -j2`, no source changes — nothing fixed, nothing committed) · decomp read-only at `/home/z/my-project/work/silent-hill-decomp` (HEAD `ae9ba34f`).
Every fact re-derived from scratch; file:line quotes are from HEAD unless labeled "decomp". Runtime evidence: my own boots of the rebuilt `fog_poc` from a scratch cwd (`/tmp/v2run`, `glbs_chara` symlinked to `poc-802/glbs_chara`, room GLB `fixtures/ER02FC.glb`), with `FOGPOC_CUTTRACE` / `FOGPOC_ANM_TRACE` / `FOGPOC_ITDBG`.

VERDICTS (detail below):
- **CLAIM-1 (HERO default-walking root cause): TRUE** — with one driver-list correction (AQSH1 has NO step-0 window; ENDAB/ENDBB/ENDC first PLAYER SetStates are at steps 17/4/5, not 1).
- **CLAIM-2 (phantom EndingCybil in the Bad ending): PARTIAL** — the unguarded spawn row, the fire-before-jump order, the class-2 jump, and the case-27 double modelLoad are all TRUE (verified first-hand at HEAD); but the driver is LAST4 (not LAST3), and `k_semCAnimFlags+40` is a CLEAR/hide row, not a "show" row — the "+shows" half of "spawns+shows" is not established by the cited rows.
- **CLAIM-3 (AnimLock/AnimUnlock family unmodeled): TRUE** — with one wording note ("unlocked" is not literally 0 grep hits: the flag enum + the ported timestep gate exist; what is missing is the driver-row surface, so nothing ever clears the flag).

---

## CLAIM-1 — the HERO default-walking root cause → **TRUE** (with a driver-list correction)

### (a) The PoC arms the WALK at the chara-add default — exact code + lines

`src/sh1_anm.c:3007-3009` (verbatim, HEAD):

```c
3007:    c->lowerStatus = c->isPlayer
3008:        ? ANIM_STATUS(HA_WalkForward, false) : -1;
3009:    c->upperStatus = c->lowerStatus;
```

- `HA_WalkForward` = 2 (`sh1_anm.c:617`); `ANIM_STATUS(idx, act) = (idx<<1)|act` (`sh1_anm.c:101-103`, citing anim.h:50-51) ⇒ **status 4 = ANIM_STATUS(HarryAnim_WalkForward=2, false)**. ✓
- The default LANDS on the instance: `inst->lower.anim.status = (uint8_t)(c->lowerStatus >= 0 ? c->lowerStatus : 0)` (`sh1_anm.c:3086-3087`) — both halves boot at status 4.
- Row 4 is the WalkForward blend-in (`sh1_anm.c:656`), linking into row 5 = the walk LOOP kf 1..23 (`sh1_anm.c:657`).

### (b) The engine's standing law — the freeze path writes 52

- `Player_ControlFreeze` (decomp `src/maps/common/characters/player.c:245-293`): `Player_ExtraStateSet(playerChara, playerExtra, PlayerState_Reset)` at **:266** (the macro `player.h:508-517` sets `PLAYER_EXTRA().state = PlayerState_Reset`).
- The per-tick state machine `sharedFunc_800CDAA8_0_s02` (the shared player-control header), Reset case at :292-327:

```c
305:            Model_AnimStatusSet(&extra->model, HarryAnim_Idle, false);
306:            Model_AnimStatusSet(&player->model, HarryAnim_Idle, false);
```

  `Model_AnimStatusSet` (decomp `include/bodyprog/chara/model.h:144-151`) writes `model->anim.status = ANIM_STATUS(animIdx, isActive)`; `HarryAnim_Idle = 26` (`include/maps/common/characters/harry.h:33`) ⇒ **status 52 = ANIM_STATUS(HarryAnim_Idle=26, false)**. The claim's "sharedFunc :305-306 writing 52" is exact. (The shared header also documents ":74-77 'All maps have 52'" — `#ifndef HAS_PlayerState_Reset` at :75-77.) ✓
- **The engine never sets WalkForward at boot**: the boot path `load_screen.c:84-90` writes only `anim.flags |= AnimFlag_Unlocked|AnimFlag_Visible` + `anim.time = Q12(26.0f)` — no status; the ONLY WalkForward status write is the `PlayerState_WalkForward` case (`sharedFunc :354-355`), reachable only via gameplay input or a driver SetState — never at boot. ✓
- **The ending master's freeze**: decomp `map7_s03_3.c:5272` — `func_800E3390` case 0 `Player_ControlFreeze();` (the D_800F4805 chain master, quoted at :5268-5272). ✓

### (c) The arm-fire covers ONLY kind-0 drivers

`src/sh1_dms.c:5728-5754` (`sem_player_freeze_arm_fire`, the W181-S7 arm-time freeze fire, fired from `sh1_dms_driver_attach` at :4928): it scans `k_playerControlCalls` for a **kind-0** row matching the driver name and returns without a write if none (`if (!hasFreeze) return;` :5736). Kind 0 = `Player_ControlFreeze` (the walk's consumer `sem_player_calls` :5765-5766 — `if (r->kind == 0) { /* Player_ControlFreeze, player.c:266 */ sem_player_state(p, step, 52); }`), and the arm-fire's own comment (:5723-5727) names the no-freeze drivers: "NURSE2 func_800D7A60 — its case 0 never calls Player_ControlFreeze, map7_s01_2.c:411-435; AQSH1 func_800D2408, map4_s01_2.c:373-394; the END* per-file rows — the chain master froze before the segment, map7_s03_3.c:5272".

`k_playerControlCalls` (`src/sh1_player_state_map.h:202-285`) confirms the no-freeze set carries ONLY default-clause rows (step -1, kind 2/3): NURSE2 `:254 {NURSE2,0,-1,2}`; AQSH1 `:213`; ENDAA `:225`, ENDAB `:226`, ENDBA `:227`, ENDBB `:228`, ENDC `:229` — all `-1, kind 2/3`. No kind-0 rows. ✓

### (d) The visual consequence — first-hand ENDAA trace (both sides)

**Decomp ENDAA driver** `func_800E787C` (`map7_s03_3.c:7253`): case 0 (:7275-7277) is **BGM only** (`Bgm_CrossfadeToTrack(BgmCmd_Track35); break;` — no player write, no freeze); the first PLAYER SetState is `Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(), 176, false)` at **:7286 in case 1** — step 1. NURSE2's driver `func_800D7A60`: case 0 (`map7_s01_2.c:411-421`) = DMS read + `Chara_Spawn(Chara_BloodyLisa,...)` + timer reset — **no player anim write**; first PLAYER SetState 156 at **:425 in case 1** — step 1. The PoC's own data agrees: `k_semCStates` NURSE2 rows `{1,0,156,PLAYER}` (dr_tab line 2803), ENDAA `{1,0,176,PLAYER}` (2635), ENDBA `{1,0,176,PLAYER}` (2653).

**PoC run at HEAD** (`--cutscene-mode ENDAA`, HERO staged, `FOGPOC_ANM_TRACE` + `FOGPOC_CUTTRACE`):

```
[cuttrace] step 0: the BGM row fires (track BgmCmd_Track35, law 0)
[anm-trace] t000 low st=  4 ... row[  4] BLEND ... | up st=  4 ...
[anm-trace] t001 low st=  5 ... row[  5] LOOP kf     1..  23 | ...
[anm-trace] t002-t004: st=5 LOOP (walk loop advancing)
[cuttrace] step 1: the rumble row fires (window 1..13)
[anm-trace] t005 low st=106 ... row[106] BLEND ...   (PLAYER SetState 176 -> 106 lands)
```

At boot the player instance is armed with **status 4 → 5 (the WalkForward blend-in + walk loop)** and WALKS through the whole step-0 window (ticks t000-t004 here — the walk's step-0 hold; the rowless/BGM-crossfade hold), until the step-1 SetState (176→106) lands. In the engine the same window has Harry standing (the chain master froze him at :5272 before the END* segments — status 52 / the predecessor's inherited pose; never WalkForward). **The visual consequence is confirmed.**

### CORRECTION to the claim's driver list (does not invalidate the bug)

"their first PLAYER SetState comes at step 1" is correct for **NURSE2, ENDAA, ENDBA** (verified both sides), but:

| driver | first PLAYER SetState | decomp cite | PoC rows (k_semCStates) |
|---|---|---|---|
| NURSE2 | step 1 (state 156) | map7_s01_2.c:425 | {1,0,156} ✓ |
| ENDAA | step 1 (state 176) | map7_s03_3.c:7286 | {1,0,176} ✓ |
| ENDBA | step 1 (state 176) | (fn func_800E86BC, case 1) | {1,0,176} ✓ |
| **AQSH1** | **step 0** (state 51) — **NO step-0 window** | **map4_s01_2.c:382** (case 0 body) | {0,0,51} (line 2588) |
| ENDAB | **step 17** (state 51, version-gated) | map7_s03_3.c:7408 (case 17) | {17,0,51} (line 2646) |
| ENDBB | **step 4** (state 51) | map7_s03_3.c:7726 (case 4) | {4,0,51} (line 2655) |
| ENDC | **step 5** (state 173) | map7_s03_3.c:7931-7932 (case 5) | {5,0,173} (line 2659) |

AQSH1's case-0 body (`map4_s01_2.c:371-394`) writes `SetState(PLAYER, 51)` at :382 — its step 0 owns a player write, so it has NO exposed window. ENDAB/ENDBB/ENDC's windows are **larger** than claimed (steps 0-16 / 0-3 / 0-4), which strengthens the bug's blast radius rather than weakening it. The root cause, the engine law, the arm-fire scope, and the walking-in-place symptom are all verified; only the "step 1 for all seven drivers" detail is wrong (3 of 7 exact; AQSH1 wrongly included).

**Verdict: TRUE** (core mechanism, engine law, arm-fire scope, and the visual symptom all verified first-hand; the "first SetState at step 1" detail holds for NURSE2/ENDAA/ENDBA only — AQSH1 has no window, ENDAB/ENDBB/ENDC have bigger ones).

---

## CLAIM-2 — the phantom EndingCybil in the Bad ending → **PARTIAL**

### (a) The decomp case-33 body — quoted, and the guard is real

`map7_s03_3.c:6838-6856` (verbatim):

```c
case 33:
    if (Savegame_EventFlagGet(EventFlag_449))
    {
        func_800E941C();
        func_800E9444(Chara_EndingCybil, g_SysWork.npcs);   // g_SysWork.npcs == &NPC_CHARA(0)

        g_Cutscene_UpdateSibyl = true;
        Model_AnimFlagsClear(&NPC_CHARA(0).model, 2);       // 2 = AnimFlag_Visible (anim.h:14)

        SysWork_StateStepIncrement(0);
    }
    else
    {
#if VERSION_EQUAL_OR_NEWER(JAP1) // @bugfix?
        func_800E941C();
#endif
        SysWork_StateStepSet(0, 38);
    }
    break;
```

The Cybil spawn (into NPC0), the `AnimFlagsClear`, and the anim writes sit **ONLY on the flag-449-true branch**; the else merely jumps to step 38. ✓ (The claim paraphrases `func_800E9444(Chara_EndingCybil, g_SysWork.npcs)` as `Chara_Spawn(Chara_EndingCybil,0,...)` — func_800E9444 at :8078-8086 is the bzero+charaId+`AnimFlag_Visible` slot-seed, equivalent in effect.)

**BUT the driver attribution in the claim is wrong**: the enclosing fn is `func_800E62CC` (`map7_s03_3.c:6601`), whose case 0 does `Dms_HeaderFixOffsets(FS_BUFFER_20)` (:6615) — it plays **LAST4.DMS** (the master loads LAST3→BUFFER_18 at :5390 and LAST4→BUFFER_20 at :5398; `func_800E514C` :6111 is the LAST3/BUFFER-18 driver, which hands off to LAST4 at its case 56 :6533). The PoC's own data and comments agree: the case-33 jump comment (`sh1_dms.c:8089-8090`) says "**LAST4** case 33, map7_s03_3.c:6838-6856", and LAST4's driver entry owns spawns2 rows +43..+52 and the one jump row. The claim's header "the decomp's LAST3 driver case 33" is a mislabel — and internally inconsistent with the claim's own case-27 half, which correctly says "the LAST4 case-27".

### (b) The PoC rows + the fire order + the jump — all verified

- `k_semCSpawns2+48` = `{ 33, 0, 1, 0, NULL, "Chara_EndingCybil" }` (`src/sh1_dms_dr_tab.h:2983`; the table starts :2934) — step 33, fnGroup 0, **kind 1 = the slotSpawn** (func_800E9444's twin). The struct `Sh1SemCSpawn2` (:1036) has **NO guard field**, and `sem_spawn2_fire` (:4636-4706) does no guard check — the row is structurally unguardable. It belongs to LAST4 (driver entry :6859: `k_semCSpawns2 + 43, 10`). ✓
- `k_semCAnimFlags+40` = `{ 33, 0, 0, "NPC0" }` (`sh1_dms_dr_tab.h:5626`; table starts :5585) — step 33, **set=0 = Model_AnimFlagsCLEAR** (the decomp's :6845 write). **The claim calls this a "show row" — it is a HIDE row.** The show row is `+41 = {34,0,1,"NPC0"}` (the decomp's case-34 `Model_AnimFlagsSet` at :6860), which never fires on the flags-FALSE route because the 33→38 jump skips step 34.
- Fire order inside `sem_enter_step` (`sh1_dms.c:6631`): `sem_animflag_fire` at **:6635** → the spawns2 loop at **:6734-6748** (embed rows first, compiled rows via `sem_cdrv` otherwise) — and `sem_enter_step` is called from the walk loop at **:8071**, BEFORE the jump loop at **:8083-8121**. ✓
- The jump: `k_semCJumps+5` = `{ 33, 38, 0, 2, 0 }` (LAST4's only jump, :5396) — `sem_guard_pass(2) == 1` (:4604-4608 — "the FALSE else-branch — fires"), and the jump's own comment (:8086-8092) documents the flag guard verbatim: "LAST4 case 33, map7_s03_3.c:6838-6856: `if (EventFlag_449) {...} else { SysWork_StateStepSet(0, 38); }` — the default walk jumps 33 -> 38". ✓

### (c) The flags-FALSE route at step 33 — first-hand run at HEAD

My own boot (`--cutscene-mode LAST4`, room ER02FC, shot t=105, log excerpts in order):

```
[cutscene] step 27: func_800E9260(Chara_EndingCybil, -2) — the modelLoad ...   <- BOTH loads fire
[cutscene] step 27: func_800E9260(Chara_EndingKaufmann, -2) — the modelLoad ...
[cutscene] step 33: NPC0 Model_AnimFlagsClear(Cybil, AnimFlag_Visible) — the chara DRAW gate   <- +40 (CLEAR)
[cutscene] step 33: func_800E9444(Chara_EndingCybil, &NPC_CHARA(0)) — the slot spawn           <- +48 (UNGUARDED)
[cuttrace] step 33: StateStepSet -> 38 (the JUMP law — row 0/1 fg=0)
[cutscene] step 38: Fs_QueueStartRead(FILE_ANIM_ENDAA_DMS) — the guard branch not taken (class 1, the headless flags-FALSE default) — skipped
[cutscene] .../ENDBA: ... Fs_QueueStartRead(FILE_ANIM_ENDBA_DMS, FS_BUFFER_18) — the other buffer
[cutscene] step 38: func_800E9444(Chara_EndingKaufmann, &NPC_CHARA(3)) — the slot spawn
```

The route IS the flags-FALSE Bad ending (the class-1 ENDAload is rejected; ENDBA loads), and the step-33 rows (animflag Clear, then the phantom Cybil slotSpawn into NPC0) fire BEFORE the class-2 jump re-points to 38. ✓ The same trace exists in the repo's own evidence (`evidence/w179/last4_walk_before.log:752-764,738`).

The visual "shows": in an **unstaged** boot the spawn is print-only (no staged chara row — the w179 log's "no staged instance" lines); in a **staged** boot (my run, `glbs_chara/SIBYL.glb` present) the SIBYL instance is live from the boot's auto-actor staging (flags 3 — sh1_anm.c:3094-3095) and its items still pass the draw gates at t=105 (`FOGPOC_ITDBG` shows `SIBYL_mesh` items in the draw list), but the step-33 **Clear** row actually clears her instance's `AnimFlag_Visible` — i.e. the unguarded animflag row *hides*, not shows. My sampled frames (t=85/93/99, VLM-inspected) show one figure — no visible Cybil confirmation in those camera angles. So the phantom is real as a **spawn/slot-table attribution** (NPC0 = "EndingCybil" for the rest of the walk), but "the walk spawns+shows a Cybil" is not established by the cited rows — if anything, +40 reduces her visibility.

### (d) The LAST4 case-27 double modelLoad — both sides quoted

Decomp `map7_s03_3.c:6798-6813` (verbatim core):

```c
case 27:
    Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &NPC_CHARA(5), 8, false);

    if (Savegame_EventFlagGet(EventFlag_449))
    {
        func_800E9260(Chara_EndingCybil, 4);
    }
    else
    {
        func_800E9260(Chara_EndingKaufmann, 4);
    }
    ...
```

**ONE model load**, chosen by the 449 branch (func_800E9260 case 4 = the func_800E94C0 `*_LAST` swap window + `Fs_CharaAnimDataAlloc` + `WorldGfx_CharaLoad` + the func_800E94F4 restore, :8033-8067). The PoC fires **BOTH** rows at step 27 — `k_semCSpawns2+46 = {27,0,0,-2,"SBL_LAST","Chara_EndingCybil"}` (:2981) and `+47 = {27,0,0,-2,"KAU_LAST","Chara_EndingKaufmann"}` (:2982) — kind 0 = the modelLoad, whose fire body swaps the chara's ANM file (`sh1_anm_chara_anim_file_swap(chara, swapStem)`, `sem_spawn2_fire` :4641-4657). First-hand run: BOTH `func_800E9260` rows print at step 27 (above), and both swap attempts fire (the w179 log shows both "anim file swap for 'EndingCybil'/'EndingKaufmann'" lines). On the flags-FALSE route the engine loads/swaps ONLY Kaufmann (KAU_LAST); the PoC swaps Cybil's SBL_LAST too. ✓ TRUE.

### (e) "NPC0 stays empty in the real ENDBA/ENDBB ending" — TRUE

The Bad-ending chain after the case-33 else: LAST4 case 38 spawns only Kaufmann (`func_800E9444(Chara_EndingKaufmann, &NPC_CHARA(3))`, :6886) and dispatches ENDBA (BUFFER_18). The ENDBA driver `func_800E86BC` (:7660) writes no NPC0 spawn (its case 1 queues ENDBB into BUFFER_20 at :7690; its case 4 = the ENDBB half, SetState PLAYER 51 + NPC5 11 only, :7717-7742 — no spawn). The one case-0 `func_800E9444(Chara_EndingCybil, ...)` in the endings cluster belongs to `func_800E8D20` (:7882) = **ENDC's** driver (the 449-true LAST5 route — its cases 1/5/8 match the PoC's ENDC rows), not the Bad route. So in the engine's ENDBA and ENDBB, **NPC0 stays empty**. ✓

### Claim-2 verdict: **PARTIAL**

TRUE and verified first-hand: the 449 guard on the case-33 spawn (:6838-6856); the unguarded PoC spawn row `k_semCSpawns2+48`; the animflag row at step 33; the fire order (animflag :6635 → spawns2 :6734-6748 → jump :8083-8121); the class-2 jump (k_semCJumps+5, `sem_guard_pass(2)=1`) with its documented guard; the case-27 double modelLoad (both rows + both `*_LAST` swap windows fire on the else route); NPC0 empty in the engine's ENDBA/ENDBB.

WRONG in the claim: (1) the driver is **LAST4** (`func_800E62CC`, plays LAST4.DMS via FS_BUFFER_20), not LAST3 — the claim's own case-27 half says LAST4; (2) `k_semCAnimFlags+40` is a **CLEAR/hide** row `{33,0,0,"NPC0"}` (the decomp's `Model_AnimFlagsClear`), not a "show row" — the show row (+41, step 34) is skipped by the jump; so "spawns+shows" overstates — the spawn is real, the "shows" is not established by the cited rows (in a staged boot the phantom's on-stage presence comes from the boot's auto-actor staging, and the +40 row actively *hides* her instance).

---

## CLAIM-3 — the AnimLock/AnimUnlock family unmodeled → **TRUE** (one wording note)

### (a) The engine law — both sites quoted

`player.c:636-649` (decomp, verbatim):

```c
636: void Player_AnimLock(void)
637: {
638:     Player_AnimFlagsClear(AnimFlag_Unlocked);
639: }
...
646: void Player_AnimUnlock(void)
647: {
648:     Player_AnimFlagsSet(AnimFlag_Unlocked);
649: }
```

`Player_AnimFlagsSet/Clear` (`player.h:523-533/:539-546`) apply to **BOTH** `PLAYER_CHARA().model` and `PLAYER_EXTRA().model`.

`anim.c` — `Anim_TimestepGet` (:17-29; the claim's ":22-28" is the gate + the zero return):

```c
22:    if (model->anim.flags & AnimFlag_Unlocked)
23:    {
24:        duration = Anim_DurationGet(model, animInfo);
25:        return Q12_MULT_PRECISE(duration, g_DeltaTime);
26:    }
27:
28:    return Q12(0.0f);
```

Unlocked cleared ⇒ timestep 0 ⇒ the anim holds its pose (every playback fn runs on `timestep = Anim_TimestepGet(...)`, anim.c:236/:309/:362/:422). ✓ (The lock is invoked via `Event_CharaAnimCmdExecute(CharaAnimCmd_AnimLock/Unlock, &PLAYER_CHARA(), ...)`, events_util.c:97-113.)

### (b) Corpus sites — all verified at the exact cited lines

- **CAFE** `map0_s01_events.c`: :196 `Event_CharaAnimCmdExecute(CharaAnimCmd_AnimLock, &PLAYER_CHARA(), NULL, false);` (case 3), :204 `...AnimUnlock...` (case 5). ✓
- **POOL1** `map5_s02_2.c`: :552 `...AnimLock...` (case 1), :557 `...AnimUnlock...` (case 2). ✓
- **SQSU** `map4_s01_2.c`: :1172 `...AnimLock...` (case 0, right after `SetState(PLAYER,124)` :1171), :1195 `...AnimUnlock...` (case 2). ✓
- **HSPTL2** `map3_s06_2.c`: :172 `...AnimLock...` (case 2), :189 `...AnimUnlock...` (case 5). ✓
- **AQRM** `map4_s01_2.c:527` `...AnimUnlock...` (case 28, followed by `SetState(PLAYER,51)` :528). ✓
- **UFO5-fn2** `map6_s02_2.c:1791` `...AnimLock...` (`func_800D32D0` case 0, immediately after `Player_ControlFreeze();` :1790). ✓

### (c) The PoC's absence

- `grep src/ for AnimLock|AnimUnlock`: **0 hits** — no row kind, no consumer. `k_playerControlCalls` carries only kinds 0-3 ("kind 0: Player_ControlFreeze, 1: AnimReset, 2/3: Player_ControlUnfreeze(false/true)", `sh1_player_state_map.h:198-200`; the consumer `sem_player_calls` :5758-5775 handles exactly those). The generated tables (`sh1_dms_dr_tab.h`) and `driver_semantics.json` carry no lock rows.
- Wording note: the claim says "grep ... unlocked — verify" implies 0 hits; in fact `unlocked` matches exist — the ported flag enum `AnmFlag_Unlocked` (`sh1_anm.c:308`) and the **ported timestep gate** `anm_timestep_get` (`sh1_anm.c:325-330`, verbatim `Anim_TimestepGet`) — i.e. the LAW is ported at the playback layer; what is missing is the DRIVER-ROW surface that would ever clear the flag. The claim's substance (the family unmodeled, nothing fires it) is correct.
- **The flags default 3**: `sh1_anm.c:3090-3095` — comment "AnimFlag_Unlocked|Visible — the chara load sets both" + `inst->lower.flags = 3; inst->upper.flags = 3;` — 3 = AnmFlag_Unlocked(1) | AnmFlag_Visible(2). ✓

### (d) The visual consequence — the PoC's Harry keeps advancing through every pose-hold window: TRUE

Mechanism: the only runtime writes to the instance flags anywhere in the PoC are `AnmFlag_Visible` set/clear (`sh1_anm.c:3838-3842` player + `:3860-3864` NPC — the draw-gate rows); **nothing ever clears `AnmFlag_Unlocked`** after the init to 3 (grep: zero `&= ~AnmFlag_Unlocked` sites). Since `anm_timestep_get` gates on `model->flags & AnmFlag_Unlocked` (:327) and the flag is always set, the per-tick advance `duration * dt` always runs — through CAFE's steps 3-5, POOL1's 1-2, SQSU's 0-2, HSPTL2's 2-5, AQRM's pre-28 window, and UFO5-fn2's step 0, the PoC's Harry anim keeps playing where the engine freezes the pose. CONFIRMED divergence (same class as CLAIM-1's symptom: wrong-animation-in-cutscene).

**Verdict: TRUE** (the law, all six corpus sites, the total absence of the row surface, the flags-3 default, and the keeps-advancing consequence all verified; only the "0 hits for 'unlocked'" phrasing needs the nuance above).

---

## Next actions (for the fixer — not done here, per the audit contract)

1. CLAIM-1 fix (one line, per CS-4 C3): default the player to `ANIM_STATUS(HA_Idle, false)` (= 52) at `sh1_anm.c:3007`, or fire the state-52 write at the arm for chain-inheriting no-freeze segments.
2. CLAIM-2 fix: add a guard field to the A7 spawns2/animflags rows (or branch-bundle them per the 449 pairs: case 27's one-of-two modelLoad, case 33's spawn+clear on the TRUE branch only) so the flags-FALSE route loads only Kaufmann and never seeds NPC0 with EndingCybil; note the case-33 clear/show pair belongs to the TRUE route (show at 34).
3. CLAIM-3 fix: capture `CharaAnimCmd_AnimLock/Unlock` rows in the generator, add kinds 4/5 to `k_playerControlCalls`, and consume them via a `sh1_anm_player_set_unlocked()` that ORs/ANDs `AnmFlag_Unlocked` on both halves (the timestep gate is already ported).
