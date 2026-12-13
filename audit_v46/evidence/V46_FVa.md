# V46-FVa — Gate: the three cutscene fix branches (V46-F2's A2 fix wave)

- Agent: V46-FVa (gate agent, PS1-accuracy fleet, wave V46).
- Base: `f704ada` (the branches' merge-base with main — the task's "origin/main @
  f704ada"; note the REMOTE `origin/main` has since advanced to `a7c13b8`, see
  §4). Worktrees: `/tmp/v46fva1` (end-state), `/tmp/v46fva2` (per-row-caps),
  `/tmp/v46fva3` (zdefault-open), all sparse (`src tools glbs_chara input docs
  glbs` + the two gate-only GLB extractions below); comparison builds: `f704ada`
  (pre-fix baseline) and `a7c13b8` (current origin/main).
- Source of truth: `/home/z/my-project/download/v46_evidence/V46_A2.md` (H-1,
  M-1, M-2, m-1) + `V46_A3.md` (MEDIUM-4, MINOR-3, MINOR-6).
- Method: diff-vs-intent review per branch, decomp law re-read
  (`/home/z/my-project/repos/decomp/src/maps/map0_s00/map0_s00_2.c:105-223`),
  clean builds (warning-gated), the W97 smoke, per-tick runtime TRACES (temp
  instrumentation applied + reverted, `git status` clean of tracked changes on
  all three at the end; every gated number below is from the CLEAN builds), and
  the two standing test batteries.
- The W97 smoke (room + CLI, from the repo's own gates/docs): the OPEN.DMS
  authoring room is **THRFF03.glb** (W93-D's cell (-1,3) derivation,
  `tools/tests/cutscene_mode_test.py`'s default GLB; A6's probe form) →
  `./fog_poc --glb glbs_all/THRFF03.glb --cutscene OPEN.DMS --chara
  glbs_chara/HERO.glb --shot t=<T>,file=...` (THRFF03.glb extracted from git
  into each worktree — it lives in the sparse-excluded `glbs_all/`).

## VERDICTS

| branch | commit | claim | verdict | fixes pushed on top |
|---|---|---|---|---|
| `audit-v46/cutscene-end-state` | `31ec5da` | A2 H-1: `ended` = the driver's LAST row cap (72), not totalFrames (73) | **PASS** (all gates green) | none — nothing red |
| `audit-v46/cutscene-per-row-caps` | `2c2a5df` | A2 M-1: each rate row applies its OWN cap (map0_s00_2.c:142/154) | **PASS** (all gates green) | none — nothing red |
| `audit-v46/cutscene-zdefault-open` | `dd82dd9` | A2 M-2 + A3 MEDIUM-4/m-1(MINOR-6)/MINOR-3: Z default = OPEN.DMS BY NAME; HUD true count; the TRUNCATED prose | **PASS** (all gates green) | none — nothing red |

No branch red anything; no commits were made; nothing was pushed. The three
worktrees are left in place (built, HEADs = the pushed tips, `git status`
clean of tracked modifications).

---

## 1. audit-v46/cutscene-end-state — PASS (A2 H-1)

### 1.1 Diff vs intent — CORRECT

`git diff origin/main...origin/audit-v46/cutscene-end-state` (2 files):

- NEW public `int32_t sh1_dms_player_end(const Sh1DmsPlayer *p)`
  (`src/sh1_dms.c:636-641`): `end = DMS_Q12(totalFrames)`, then **clamped DOWN
  to the last driver row's `capQ12`** when a script is attached
  (`if (cap < end) end = cap`). `totalFrames` stays the UPPER bound — a driver
  row can never run past the file's own keyframe data (OPEN: min(72,73)=72).
- `sh1_dms_player_step` uses it for `end` (the `timer >= end → ended = 1`
  predicate) — parking at the last cap now sets `ended`.
- `sh1_dms_scrub` (`sh1_main.c:377`) uses the SAME helper — the scrub and the
  natural playback now agree on where the cutscene ends (the old scrub could
  cross 73 while playback never could).
- No other behavior change: rates, caps, row derivation, the arm/boot chain
  untouched.

### 1.2 The decomp law — CONFIRMED in-source (map0_s00_2.c)

- Steps 7–10 (`:162-180`): `g_Cutscene_Timer = MIN(timer + dt*Q12(4.0),
  Q12(72.0))` per step; **step 10's exit is `if (timer >= Q12(72.0))
  SysWork_StateStepIncrement(0)`** — the engine ENDS at the final row's cap 72,
  never at totalFrames (73; the segment count, not an index).
- The default case (`:199-223`) then runs the end chain incl.
  `Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 2, Q12(0.0f), false)` at
  **:217** — the type-2 ScreenBorders fade the PoC's `(1, 0, 2, 0)` call
  mirrors (args VERBATIM, A2 table).
- The boot chain (`:108-131`, ForceShow + TimestepReset + the Q12(3.0) black
  fade) is untouched by the branch (A2 VERIFIED-CLEAN 7 stands).

### 1.3 Gates

| gate | result |
|---|---|
| `make -j2` | rc=0, **0 warnings** (re-verified after the trace instrumentation was reverted) |
| W97 smoke (THRFF03 + OPEN.DMS + HERO) | rc=0; `[cutscene] input/anim/OPEN.DMS: 1 segments, **73 playback frames** (2.43 s @30)`; `cutscene: camera track active, rate 1 playback frames / s (**total 14.20 s wall**) [driver script: the per-step rates]`; HERO auto-loads from the roster (18 joints, 1079 verts, bind-invariant PASS); 44 cutscene(s) staged |
| **end state fires** (t=20, past 14.20 s) | **YES — three independent proofs:** (a) TRACE: `ended` flips at **tick 427** of the 600-tick t=20 run (427/30 = **14.23 s wall**), timer parked at exactly **Q12(72.0) = 294912 = 72.0000 pf** (endQ12=294912; never exceeds it; pre-fix the timer parked at the same 294912 but end was 299008 → `ended` unreachable); (b) TRACE: the type-2 border-fade cmd fires **EXACTLY ONCE** (first ended tick, bs(pre)=21 `Shown`, shade 4095 → FadeOutStart → ~30-tick retract → None; the state-stabilized guard holds); (c) PIXELS: t=20 letterbox bars **top16=124.45 / bot16=41.69** mean luminance (scene showing through) vs **0.00 / 0.00** on the pre-fix `f704ada` build — the A2 H-1 pitch-black-forever reproduced on the baseline and fixed on the branch. Current origin/main (`a7c13b8`, W98's equivalent fix) measures 124.42/41.61 — the branch matches main's post-fix behavior. |
| pre-end regression | t=10 render **md5-identical** to the pre-fix baseline (`9d94a8ce112c5e221ccf0b0de861ddcd` both) — nothing before the end changes |
| non-driver regression | AMUSE1.DMS (244 frames, NO driver) at `--cutscene-rate 30`, t=8.5 (past its 8.13 s end): bars retracted (top16=103.54) and the render **md5-identical** to the baseline (`5791fbe7ae2dc3d4ed5adce77647b68f`) — the totalFrames end law for driver-less files is untouched |
| `node tools/tests/t2_camtrack_drivers_test.mjs` | **passed checks: 3294, warns: 0, FAILS: 0** |
| `python3 tools/tests/cutscene_mode_test.py` | **ALL PASS** (boot a/b, IDENTITY md5 `f041b9bb30c9a4c28472b60b4db4f49a` == `f041b9bb...`, ARMED, NEGATIVE ×2) |

---

## 2. audit-v46/cutscene-per-row-caps — PASS (A2 M-1)

### 2.1 Diff vs intent — CORRECT

One functional line in `sh1_dms_player_step` (`src/sh1_dms.c`):
`cap = p->driver->rates[row].capQ12;` (was
`rates[rateCount-1].capQ12`), keeping the `if (cap > end) cap = end` totalFrames
guard — exactly the engine's per-step `MIN(timer + dt*rate, OWN cap)` law
(map0_s00_2.c:142 `Q12(22.0)`, :154 `Q12(26.0)`, :162-178 `Q12(72.0)`), with
the row re-derived from the timer every tick (parking at 22.0 moves the
derivation to row 1 — the step advance). The overstated "VERBATIM" comment is
re-worded to the accurate per-step-MIN claim (A2's fix-shape option B).

### 2.2 Gates

| gate | result |
|---|---|
| `make -j2` | rc=0, **0 warnings** |
| W97 smoke | rc=0; **73 playback frames / total 14.20 s wall** prints identical |
| **boundaries park exactly** (timer trace, 600 ticks to t=20) | **YES:** 22-boundary: `21.9141 → 22.0000` (the park tick) `→ 22.2656` (row 1's rate 8 takes over — the engine's step-5-falls-through-to-step-6 shape); 26-boundary: `25.9844 → 26.0000 → 26.1328` (row 2's rate 4); final cap: **72.0000** reached at **tick 430** and parked on every tick after (max pf = 72.0000). **Pre-fix (f704ada) trace: the first value ≥22 is 22.2461 and the first ≥26 is 26.2305 — NO exact-boundary tick ever existed; 72 reached at tick 427 (3 ticks early)** — the overshoot values match A2's simulation digit-for-digit, and the branch comment's "reach the final cap 3 ticks early" claim is exactly 430−427=3. A2's engine-side table says the engine reaches 72 at tick 430 — the branch now matches the engine tick-for-tick. |
| end-state scope note | `ended` still requires totalFrames(73) on THIS branch (t=20 bars stay 0.00/0.00) — correct and expected: H-1 is branch 1's scope; the two branches are complementary (see §4 merge note) |
| `node tools/tests/t2_camtrack_drivers_test.mjs` | **passed checks: 3294, warns: 0, FAILS: 0** |
| `python3 tools/tests/cutscene_mode_test.py` | **ALL PASS** (IDENTITY md5 `a4346d64...` — the render differs from branch 1's `f041b9bb...` because the timer law legitimately shifted sub-frame past the 22/26 boundaries; the --cutscene vs --cutscene-mode byte-identity itself holds exactly) |

Residual (accepted, documented, NOT this branch's claim): the SetState(74)
anim row still fires on the SAME tick the boundary is crossed (the engine runs
step 5 the tick after step 4 parks) — one game tick (1/30 s) early, the nit A2
folded into M-1's context and left open via "accept and re-word" (option B,
taken). The scrub's rate (session rate vs row rate) is likewise unchanged —
that is main's W98 B4-F12, out of this branch's scope.

---

## 3. audit-v46/cutscene-zdefault-open — PASS (A2 M-2 + A3 MEDIUM-4/m-1/MINOR-3)

### 3.1 Diff vs intent — CORRECT

- `sh1_main.c` boot: `A.cutDmsSel = 0;` then a by-name scan
  `if (!sh1_cut_cicmp(A.cutDmsNames[i], "OPEN.DMS")) { sel = i; break; }` —
  `sh1_cut_cicmp` returns 0 on case-insensitive equality (verified,
  `sh1_main.c:173-181`), so the default lands on OPEN.DMS wherever it sits in
  the sorted list, with the documented fallback 0 when not staged.
- The boot log now prints the default: `— Z arms the browser selection
  (default %s)`.
- `sh1_hud.c` m-1 fix: the `& 63` mask is gone —
  `A->cutDmsCount > 64 ? 64 : A->cutDmsCount` with plain `%d` (64 now prints
  "64", not the "--"-reserved "0"; the clamp is belt-and-braces for the
  struct cap).
- `sh1_preview.c` prose: the self-contradictory 32-cap story rewritten (the
  first-32-in-readdir-order rule, not alphabetical; OPEN at index 33, past
  even the alphabetical first 32).
- The Z-key comment and `cutDmsSel` field comments updated to the by-name law.

### 3.2 Gates

| gate | result |
|---|---|
| `make -j2` | rc=0, **0 warnings** |
| W97 smoke | rc=0; **73 playback frames / total 14.20 s wall**; boot line: `[cutscene] 44 cutscene(s) staged (input/anim, input, the GLB dir) — Z arms the browser selection **(default OPEN.DMS)**, ...` |
| **Z selection lands on OPEN.DMS** (staged 44-DMS layout) | **YES:** `FOGPOC_CUTTEST=1` under Xvfb (the scripted-key harness, the REAL live_action path): frame 10's Z press arms **`[cutscene] input/anim/OPEN.DMS: 1 segments, 73 playback frames ...`**. **Pre-fix (f704ada) same run arms `input/anim/AMUSE1.DMS: 7 segments, 244 playback frames`** — M-2's wrong-file default reproduced on the baseline, fixed on the branch. Frame 50 TAB → "browser open, **44 DMS rows**". |
| **HUD count prints 44** | **YES:** `FOGPOC_HUDSNAP=0` (the HUD-frame capture) decoded by exact-color font-template match against `SH_FONT8` (the HUD glyphs are drawn by overwrite at (150,150,158)): the status line reads **`TAB menu H hud Y r2 V Z cut 44 + arrows`**. The m-1 latent case was also exercised: with a 64-file staged corpus (44 + 20 renamed copies), the branch prints **"Z cut 64"** while the baseline prints **"Z cut 0"** (the `64 & 63` mask bug reproduced + fixed); both boots log "64 cutscene(s) staged" and the branch's default line still reads "(default OPEN.DMS)". |
| prose/data claims | Verified by direct enumeration of `input/anim` under the engine's own sort (`sh1_cut_cicmp` insertion): 44 DMS; **entry 0 = AMUSE1.DMS; OPEN.DMS at index 33; last = UFO5.DMS; the alphabetical first 32 = AMUSE1..NURSE1 (index 31)** — every enumeration claim in the new comments is exact. (A3 MINOR-3's variant "NURSE2 at 31 / OPEN at 32" is itself off by one against the real list; the branch's prose correctly follows A2/the enumeration.) |
| `node tools/tests/t2_camtrack_drivers_test.mjs` | **passed checks: 3294, warns: 0, FAILS: 0** |
| `python3 tools/tests/cutscene_mode_test.py` | **ALL PASS** (IDENTITY md5 `f041b9bb30c9a4c28472b60b4db4f49a`, == branch 1's — this branch does not touch the playback law) |

---

## 4. Context for the owner (not gate failures)

1. **The remote has moved.** The branches are based on `f704ada`; `origin/main`
   is now `a7c13b8` (4 commits: two version bumps + W98 `5c4d23e` + W98-b
   `07abf43`). W98's B-fleet independently landed the same three laws:
   B3-F1 (end = last row's cap), B3-F2 (per-row caps — identical one-line
   form), B4-F7 (the same OPEN-by-name scan loop). All three branches gate
   green on their own AND are semantically aligned with what main already
   carries (my `a7c13b8` build's t=20 bars: 124.42/41.61 ≈ branch 1's
   124.45/41.69). Merging notes if these branches are taken forward:
   branches 1+2 edit the same `sh1_dms_player_step` block (trivial textual
   conflict; take both); branch 1's scrub keeps the session rate while main's
   B4-F12 scrub uses the row rate — pick one at merge time; **branch 3's
   HUD-mask fix and the preview prose rewrite are NOT on main** (`f704ada..
   a7c13b8` touches neither `sh1_hud.c` nor `sh1_preview.c`), so branch 3
   carries unique value beyond W98.
2. **Trace instrumentation was temporary.** The per-tick timer log
   (`sh1_dms_player_step`) and the guarded fade-fire log
   (`sh1_playback_selfview.c`) were applied, built, run, then reverted with
   `git checkout`; the worktrees were rebuilt clean (0 warnings) and every
   gated number above (t2, cutscene_mode, smokes, pixels) comes from the clean
   builds. Final `git status` on all three worktrees: no tracked modifications;
   untracked = the gate-only GLB extractions (`glbs_v33/` t2 rooms,
   `glbs_all/THRFF03.glb`), `shots/hudsnap_0.png`, `t2_ref/`, `fog_poc`.
3. **Gate artifacts kept:** `/tmp/shots1/` (b0/b1/b2 smoke logs + traces +
   PNGs, `bm_*` = the a7c13b8 comparison), `/tmp/shots3/` (b3/b0 cuttest +
   HUD logs), and the decode/measure tools under `/home/z/tmp_fva/`
   (`rowstat.py`, `hud_decode.py`, `fva_patch.py`).
