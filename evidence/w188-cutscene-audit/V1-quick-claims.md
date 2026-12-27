# V1 — Quick-Claims Re-Verification (W188 second-opinion wave)

Agent: V1 · PoC HEAD `b76ce38a84e7f144fa7da4ae562afec36a7d9495` (verified `git rev-parse HEAD`; working tree clean) · decomp read-only at `/home/z/my-project/work/silent-hill-decomp`.
All facts re-derived from scratch; every quote is from the file at HEAD unless labeled "decomp".

---

## CLAIM-1 — the embed audioGate class map drops `notXaPlaying`

### VERDICT: TRUE

### (a) The three code sites, re-read

**The GLB-embed loader** — `src/sh1_dms.c`, inside `sh1_dms_glb_tab_load()` (fn starts :2026; reads `scenes[0].extras.SH1X.cutscenes.<name>.driver`, :2030-2036):

```c
2661                    const char *cls = jstr(av, "class", "");
2662                    int c = cls && !strcmp(cls, "playing") ? 1 : 0;
```

Only `"playing"` maps to 1; **every other string — including `"notXaPlaying"` — maps to 0 (the "none" class)**. The rows land in `p->semAGates[]` (:2668-2672), the same array the walk consults.

**The compiled-table generator** — `tools/gen_cutscene_drivers.py` (emitting `k_semCAGates`, "Sh1SemCAGate", :1559-1570):

```python
1568                         {"none": 0, "playing": 1,
1569                          "notXaPlaying": 2}.get(r.get("class"), 0),
```

Class 2 for `notXaPlaying`. The generated table agrees: `src/sh1_dms_dr_tab.h:5407` has the LAST3 rows `{ 31, 2, 0 }` (step 31, **cls 2**), `{ 32, 1, 0 }`, `{ 36, 0, 0 }`, and the scene table :6858 binds `"LAST3" -> k_semCAGates + 4, 3` — the compiled side carries cls 2 for step 31. **The embed loader and the generator disagree for class 2.**

**The walk's class consumption** — `src/sh1_dms.c:8720-8741`:

```c
8738            int chk = sh1_audio_dialogue_xa_check();
8739            int open = (ag->cls == 0) ? (chk == SH1_XA_CHK_NONE)
8740                    : (ag->cls == 1) ? (chk == SH1_XA_CHK_PLAYING)
8741                    :                   (chk != SH1_XA_CHK_PLAYING);
```

cls 0 → `== NONE`, cls 1 → `== XaPlaying`, cls 2 → `!= XaPlaying` (doc comment :8732-8737 states the same three-class law). ✓

### (b) The embed factory writes the class verbatim

`tools/glb_dms_embed.py:902-907` (factory input = `tools/driver_semantics.json`, :83 `SEM_JSON`):

```python
902        "audioGates": [{"step": g["step"], "class": g.get("class"),
903                        "cmp": g.get("cmp"), "state": g.get("state"),
...
```

`g.get("class")` — the string `"notXaPlaying"` is written **verbatim** into the GLB embed. And `tools/driver_semantics.json` carries exactly one such row (re-parsed the whole JSON myself):

```
drivers.LAST3.audioGates[0] = {step: 31, class: "notXaPlaying", cmp: "!=",
  state: "AudioStreamingState_XaPlaying",
  cite: "src/maps/map7_s03/map7_s03_3.c:6319 (func_800E514C, case 31)", fnGroup: 0}
```

### (c) A room GLB carrying that row EXISTS (in the work tree, not inside the PoC repo dir)

- Inside the PoC repo: **no `.glb` files at all** (`find` over the repo; `input/` holds TIM/IPD/ANM only; `glbs_chara_full` is a dangling symlink → `/tmp/w183_f34/glbs_chara`, absent).
- In the surrounding work tree: **`/home/z/my-project/work/fixtures/ER03FD.glb`** (and a byte-copy at `/home/z/my-project/work/poc-802/glbs_all/ER03FD.glb`) — I parsed the GLB JSON chunk myself. Its `scenes[0].extras.SH1X.cutscenes.LAST3.driver.audioGates` carries **verbatim**:
  `{step: 31, class: "notXaPlaying", cmp: "!=", state: "AudioStreamingState_XaPlaying", cite: ".../map7_s03_3.c:6319 (func_800E514C, case 31)", fnGroup: 0}` (+ step 32 "playing", step 36 "none").
- Loadability: `sh1_dms.c:4964-4989` — the **GLB-first law**: when the DMS label is `<glbpath>/<NAME>`, `sh1_dms_glb_tab_load` fills the walk arrays and the embed **stands** (the compiled table is only the fallback; `else if (semc && !(p->semMsgsN > 0 …))` at :4986-4989 does not fire once the embed armed semantics). LAST3's chain entry is **armed 0** (`sh1_dms_dr_tab.h:6769`, field 4 of `Sh1SemCChain` = `armed`, struct :6413-6416), so the chain-segment-0 compiled replacement (:4984-4985) does **not** apply — the embed's rows, with the mis-mapped gate, are what the walk runs. `tools/tests/chara_voices_test.py:580-588,562` boots exactly this path (`BIN --glb glbs_all/ER03FD.glb --cutscene LAST3`), i.e. the embed path is the live path whenever a room GLB is used.

### (d) The engine's gate law (decomp, my own read)

`src/maps/map7_s03/map7_s03_3.c:6317-6323` (decomp):

```c
6317        case 31:
6318            Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(281.0f), Q12(320.0f), true, false);
6319            if (Sd_AudioStreamingCheck() != AudioStreamingState_XaPlaying)
6320            {
6321                SysWork_StateStepIncrement(0);
6322            }
6323            break;
```

Advance on `!= XaPlaying` — the `notXaPlaying` class. (Claim cited :6315-6324; the case-31 block is :6317-6323 — substance identical.) The step-30 fire is `SD_Call(Sfx_XaAudio606)` at :6314.

### The behavioral consequence (static end-to-end)

PoC XA-check model `src/sh1_audio.c:5596-5605`: `NONE` requires `idx==0 && !taskPending && stopTicks==0 && loadTicks==0`. Timeline after the step-30 fire (:5436-5478): idx set synchronously (`:840` twin, :5439/:5475), stop task (from the standing vol) + 8-tick load walk queue. At the implicit-stop walk's Cleanup tick idx clears (:5623-5627) but `taskPending==1` → check returns `LOAD_PENDING` ≠ `PLAYING` ≠ `NONE`:
- **cls 2 (compiled, engine-faithful):** opens at that Cleanup edge — `xa_stop_walk_ticks(vol)=fade ticks+3` (`sh1_audio.c:501-505`; 3 ticks from vol 0, 7 from the standing vol 82 of line idx 606, `xa_line_serial_vol` :4438-4451) — the "~stop-walk Cleanup edge" of the claim.
- **cls 0 (embed, mis-mapped):** `==NONE` first holds only after the line's full stream window (`audioLength+32` VBlanks, :5508) **plus** the line-end auto-stop walk (:5639-5642) — i.e. the FULL line window, exactly as claimed.

The three-class law is pinned in-repo too: `tools/tests/cutscene_clock_gate.py:1081-1085` `"LAST3": {(31, "notXaPlaying"), (32, "playing"), (36, "none")}` with the comment "it passes at the stop walk's Cleanup tick, NOT at the fire's own tick and NOT only at None".

**Verdict TRUE** — loader :2662 drops `notXaPlaying`→cls 0 (vs generator cls 2 / compiled `{31,2,0}`), the factory writes it verbatim, a room GLB with that row exists in the work tree (`fixtures/ER03FD.glb`), and cls 0 vs cls 2 provably differ by the full line window in the PoC's own XA model.

---

## CLAIM-2 — the w181 harness fails to LINK at HEAD

### VERDICT: TRUE (one citation correction: the w156 harness file is `w156_counter_walk_harness.c`, not `w156_walk_harness.c` — the line range 135-158 is exact)

### Re-derived, both sides

**The 4 undefined symbols.** `src/sh1_dms.c` declares the blood seam extern (:870-878) and calls:

- `:6377` `sh1_blood_cutscene_splash(...)` — in `sem_blood_splash_apply` (fn :6367)
- `:6432` (and `:6446`) `sh1_blood_cutscene_pool(...)` — in `sem_blood_group` (fn :6394)
- `:6460` (and `:6471`) `sh1_blood_cutscene_clear(...)` — in `sem_blood_group`
- `:6521` (and `:6568`) `sh1_blood_emitter_follow(...)` — in `sem_blood_tick` (fn :6492)

**The w181 harness has no stubs for them.** Read `tools/tests/w181_cadence_walk_harness.c` in full (193 lines): its stub surface covers sh1_main accessors (:54-55), sh1_anm (:58-96), the #867/#869 transparency+fire surface (:104-114), fade/lens-flare/lightning (:115-131) — **no `sh1_blood_*` anywhere** (grep: 0 matches).

**The w156 harness has exactly those 4 stubs at :135-158** (file `tools/tests/w156_counter_walk_harness.c`; no file named `w156_walk_harness.c` exists — `ls tools/tests/ | grep w156`): `sh1_blood_cutscene_splash` :135, `sh1_blood_cutscene_pool` :144, `sh1_blood_cutscene_clear` :151, `sh1_blood_emitter_follow` :156 — same signatures as sh1_dms.c's externs.

### The build, actually run (the test's own command line)

`tools/tests/w181_cadence_walk_test.py:140-142` builds `cc -O2 -std=c99 -w -Isrc -o /var/tmp/w181_walk_harness tools/tests/w181_cadence_walk_harness.c -lm`. I ran it verbatim at HEAD:

```
/usr/bin/ld: ... in function `sem_blood_splash_apply':
  undefined reference to `sh1_blood_cutscene_splash'
/usr/bin/ld: ... in function `sem_enter_step':      (sem_blood_group inlined)
  undefined reference to `sh1_blood_cutscene_pool'
  undefined reference to `sh1_blood_cutscene_clear'   (x2 call sites)
/usr/bin/ld: ... in function `main':               (sem_blood_tick inlined)
  undefined reference to `sh1_blood_emitter_follow'   (x2 call sites)
collect2: error: ld returned 1 exit status
```

Exit 1 — the link fails with exactly the 4 symbols the w156 harness stubs.

### The test run at HEAD

`python3 -I tools/tests/w181_cadence_walk_test.py --no-e2e` → 4× PASS (gen-sync), then:

```
[FAIL] 2 the harness compiles (the real src/sh1_dms.c) — /usr/bin/ld: ... undefined reference to `sh1_blood_cutscene_splash' ...
cannot continue without the harness
```

Exit 1. (E2E skipped via `--no-e2e`; no `glbs_all/` in the repo anyway — the E2E leg would SKIP loudly, not fail.)

**Verdict TRUE** — the harness fails to link at HEAD for exactly the 4 blood-seam symbols; the w156 harness (correctly named `w156_counter_walk_harness.c`) carries the 4 stubs at :135-158; the failing test check is "2 the harness compiles".

---

## CLAIM-3 — gen_player_state_map.py crashes at :172; the header is stale (UFO5 fn1/fn2 rows); w167 reports 1 FAIL

### VERDICT: TRUE (all five sub-points verified; one clarification: the nested fade-status switch sits in UFO5 **fn1**'s body, not fn2's)

### (a) The generator run at HEAD — reproduced

Invocation (no positional args; env roots, `--check` to compare without writing): `SH1_DECOMP=/home/z/my-project/work/silent-hill-decomp python3 tools/gen_player_state_map.py --check`:

```
Traceback (most recent call last):
  File "tools/gen_player_state_map.py", line 231, in <module> main()
  File "tools/gen_player_state_map.py", line 172, in main
    step = int(c[1]) if c[1].isdigit() else steps[c[1]]
                                            ~~~~~^^^^^^
KeyError: 'ScreenFadeState_Reset'
```

Exit 1. (`SH1_VIN` default `/home/z/my-project/sh1_assets/VIN` exists; `DEFAULT_DECOMP` env override needed since the built-in default `/home/z/my-project/repos/silent-hill-decomp` is absent.)

### (b) The step-mapping code at :172 — the KeyError class confirmed

`tools/gen_player_state_map.py:169-172`: the `resets` scan walks the fn body line-by-line matching **any** `case (\w+):` — including labels of **nested** switches — and maps named labels through `steps`, the file's `EventState_` enum (`:168`). `map6_s02_2.c` contains **zero** `EventState_` names (`rg EventState_` → no hits), so `steps` cannot resolve `ScreenFadeState_Reset` — a label of the nested `switch (g_Screen_FadeStatus)` — → KeyError at `steps[c[1]]` (:172). The only `case ScreenFadeState_Reset:` in the whole decomp maps tree is map6_s02_2.c:944.

### (c) The decomp sites — read with my own eyes

- **UFO5 fn2 = func_800D32D0** (fnGroups per `tools/driver_semantics.json`: 0→func_800CFC34, 1→func_800D0500, 2→func_800D32D0). `map6_s02_2.c:1783-1811`: `case 0:` at :1789 calls **`Player_ControlFreeze()` at :1790** ✓, then `Event_CharaAnimCmdExecute(CharaAnimCmd_AnimLock, &PLAYER_CHARA(), 0, false)` :1791.
- **The nested fade switch at :941-957** — `switch (g_Screen_FadeStatus)` :942, `case ScreenFadeState_Reset:` :944, `case ScreenFadeState_None:` :945, `case ScreenFadeState_FadeOutComplete:` :953 — is the tail of **func_800D0500 (:604-959) = UFO5 fnGroup 1** (fnGroup 0's scan completes first: its labels are digits). It is fn1's body that crashes the generator.
- **Does the freeze's status-52 write depend on the rows?** YES. Consumption in `src/sh1_dms.c`: `sem_player_calls` :5760-5773 — a kind-0 (`Player_ControlFreeze`) `k_playerControlCalls` row at its step fires `sem_player_state(p, step, 52)` (:5765-5766); `sem_player_state` :5688-5698 then resolves state 52 through the **`k_playerStateMap`** {name, fnGroup, 52} row and writes its status (`sem_player_write`). Without `{UFO5,2,0,0}` the fn2 walk never fires the freeze; without `{UFO5,2,52}` the state-52 lookup writes nothing (the arm-time fire `sem_player_freeze_arm_fire` :5728-5754 only covers fnGroup 0 via the existing `{UFO5,0,52,52}` row). In the engine the same chain is Player_ControlFreeze → `Player_ExtraStateSet(PlayerState_Reset)` (player.c:266) → the overlay's Reset case `Model_AnimStatusSet(HarryAnim_Idle, false)` = status 52 (sharedFunc_800CDAA8_0_s02.h — the would-be generator row cites :306, form direct, status 52).

### The staleness — proven by regenerating with only the crash neutralized (outputs to /tmp, repo untouched)

I copied the generator to `/var/tmp/v1/gen_probe.py` with exactly two changes — `steps.get(c[1], -2)` at the :172 lookup, and both output paths redirected to `/var/tmp/v1/` — and ran it to completion. Diff of the WOULD-BE output vs the in-tree `src/sh1_player_state_map.h`:

```
196,197d195
<     { "UFO5", 1, 52, 52, "HB_M6S02.ANM" },   /* direct */
<     { "UFO5", 2, 52, 52, "HB_M6S02.ANM" },   /* direct */
286d283
<     { "UFO5", 2, 0, 0 },   /* src/maps/map6_s02/map6_s02_2.c:1790 */
```

**Exactly the three rows the claim names** — the fn1/fn2 state-52 rows and the fn2 kind-0 call row (cite :1790, the Player_ControlFreeze) — and nothing else differs (the JSON twin shows the same three entries). So the in-tree header is stale **precisely** for the UFO5 fn1/fn2 rows.

### (d) w167_nurse2_mapanm_test.py at HEAD — reproduced

`python3 tools/tests/w167_nurse2_mapanm_test.py`: sections A/B/C/E all `ok` (14 checks), section D:

```
[D] regeneration stability (--check)
  FAIL gen_player_state_map.py --check clean — Traceback ... KeyError: 'ScreenFadeState_Reset'
w167_nurse2_mapanm_test: 1 FAIL
```

Exit 1 — **exactly 1 FAIL**, the D-section regeneration gate, failing via the generator crash. ✓

### (e) UFO5 rows in the in-tree header

`src/sh1_player_state_map.h` DOES contain UFO5 rows — but only fnGroup 0's: `:195 { "UFO5", 0, 52, 52, "HB_M6S02.ANM" }` (k_playerStateMap) and `:282-283 { "UFO5", 0, 0, 0 }` / `{ "UFO5", 0, -1, 2 }` (k_playerControlCalls). The fn1/fn2 rows are the missing ones, exactly as claimed.

**Verdict TRUE** — crash reproduced at :172 (`KeyError: 'ScreenFadeState_Reset'`, the nested fade switch in UFO5 fn1's body); the header is stale missing exactly `{UFO5,1,52}/{UFO5,2,52}` + `{UFO5,2,0,0}` (cite map6_s02_2.c:1790, the fn2 case-0 Player_ControlFreeze); w167 reports exactly 1 FAIL on HEAD because of it; and the freeze's status-52 write in the PoC does depend on those rows (sh1_dms.c :5765-5766 → :5692-5696).

---

## CLAIM-4 — the envfx boot census gate is stale vs PR #910 (glass-break clocks)

### VERDICT: TRUE (dynamically reproduced: E5 fails — the binary prints @tick 253, the test expects 243)

### The two sides, re-read with my own eyes

**The test's OLD clocks — `tools/tests/envfx_boot_census_test.py`:**

- Docstring law (:30-40): "the break at step 6 (:962) after step 4's five beats … -> **243 ticks**" (:34) and "… 76->115 (+Q12(18)/s, :680) -> **258 ticks**; break 2 (:701) at timer 146 = +53 ticks" (:39-40).
- `derive_event_ticks` (:157-197) re-derives LIVE with the OLD flat-seconds-grid arithmetic: MAP7 `t = ((beats-1)*1.4 + 2.5) * 30` (:171-172) → (4×1.4+2.5)×30 = **243**; MAP0 `secs = (37/15)+(15/15)+1.5+(22/15)+(39/18)` (:190) — the chain started at 0, no Q12(26.0f) head start — → 8.6 s×30 = **258**; pair = ceil(31×4096/2448)+1 = **+53** (:196).
- The assertion E6a (:319-323): `check("E6a: the decomp event sources derive the module's ticks (243 / 258 / +53)", t7 == 243 and t0 == 258 and pair == 53, …)`.
- E5 (:377-384) expects the ER04FD census line's tick == `(t7 or 243)`.

I ran the test's own `derive_event_ticks` against `/home/z/my-project/work/silent-hill-decomp`: **t7=243, t0=258, pair=53** — E6a self-consistently PASSES at HEAD (the decomp event text hasn't drifted; only the arithmetic model is the old one).

**The module's #910-corrected clocks — `src/sh1_glass.c:201-202`:**

```c
201:#define GLASS_BREAK_EVENT_TICK_MAP7_S01 253
202:#define GLASS_BREAK_EVENT_TICK_MAP0_S01 206
```

The W185 banner (:169-200) documents both corrections: MAP7 "the case-6 frame is the 253rd: 4 * 44 + 76 + 1 = 253 ticks (**the old 243 was the flat seconds-grid 4*1.4 + 2.5 = 8.1 s x 30**)" (:184-185); MAP0 "case 0's head start g_Cutscene_Timer = Q12(26.0f) (:599 — **the old derivation started the chain at 0 and overstated the wait by the full 26/15 s**) … = 206 ticks" (:188-196). `glass_event_tick` (:608-617) returns these; `glass_reset` seeds `G->breakTick = glass_event_tick(G)` (:633-635); `sh1_main.c:7374-7380` prints the census line `breaks=%d @tick %d` from it.

### The run (dynamically reproduced)

Environment honestly noted: the default `--rooms /home/z/my-project/riptest/e2e` does NOT exist in this sandbox; of the six staged rooms only **THRF9FD and ER04FD** are present (work-tree `fixtures/`); SU0203/DR01FE/SPU0401/HU00FC are not. I ran:

```
python3 tools/tests/envfx_boot_census_test.py \
  --decomp /home/z/my-project/work/silent-hill-decomp \
  --rooms /home/z/my-project/work/fixtures --bin ./fog_poc   (prebuilt, make: up to date)
```

Result — 21 checks, 16 pass, **5 fail**: the 4 environmental `E3/<room>: staged` FAILs (missing GLBs) plus the claim's substance:

```
FAIL  E5/ER04FD: glass enabled with breaks=1 @ the EVENT tick 243 (the func_800D8FF8 clock)
       — the census line says '[glass] enabled (SH1X.envEffects.effectTexFlag=absent
         (MAP7_S01 overlay bind), overlay=MAP7_S01, buffer=250, seed=1, breaks=1 @tick 253'
```

**The binary prints `@tick 253` (the #910-corrected clock); the test expects 243 → E5 FAILS on a corpus run.** E6a itself passes (its own old arithmetic vs its own literals); E5 is where the corrected module collides with the stale gate. (The other 4 FAILs are corpus-absence artifacts of this sandbox, not the claim.)

**Verdict TRUE** — the test asserts 243/258 (E6a :319-323 + docstring :34/:39-40, derived at :157-197) while `src/sh1_glass.c:201-202` carries 253/206, and E5 verifiably fails with the binary's `@tick 253` vs the expected 243.

---

# SUMMARY

| Claim | Verdict | Decisive evidence |
|---|---|---|
| 1 — embed audioGate drops `notXaPlaying` | **TRUE** | sh1_dms.c:2662 (`c = …!strcmp(cls,"playing") ? 1 : 0`) vs gen_cutscene_drivers.py:1568-1569 (`"notXaPlaying": 2`) / sh1_dms_dr_tab.h:5407 `{31,2,0}`; walk ladder :8739-8741; factory glb_dms_embed.py:902-907 verbatim; fixtures/ER03FD.glb carries the row; decomp map7_s03_3.c:6319 `!= XaPlaying` |
| 2 — w181 harness fails to link | **TRUE** | link reproduced: 4 undefined refs `sh1_blood_cutscene_splash/_pool/_clear` + `sh1_blood_emitter_follow` (call sites sh1_dms.c:6377/:6432/:6460/:6521); stubs present in w156_counter_walk_harness.c:135-158 (claim's filename "w156_walk_harness.c" is off — the line range is exact); w181_cadence_walk_test.py FAIL "2 the harness compiles", exit 1 |
| 3 — state-map generator crash + stale UFO5 rows + w167 FAIL | **TRUE** | reproduced `KeyError: 'ScreenFadeState_Reset'` at gen_player_state_map.py:172; decomp map6_s02_2.c:1790 (`Player_ControlFreeze()` in UFO5 fn2 func_800D32D0 case 0) + nested fade switch :942-957 in fn1 func_800D0500 (:944 `case ScreenFadeState_Reset:`); fixed-copy regeneration diff = exactly `{UFO5,1,52}/{UFO5,2,52}` + `{UFO5,2,0,0}` missing from src/sh1_player_state_map.h; w167_nurse2_mapanm_test.py → exactly 1 FAIL (section D) |
| 4 — envfx census gate stale vs #910 | **TRUE** | test asserts 243/258 (envfx_boot_census_test.py:319-323 E6a; derivation :157-197) vs sh1_glass.c:201-202 `253`/`206`; reproduced: E5/ER04FD FAIL — "the census line says … breaks=1 @tick 253" vs expected 243 |

