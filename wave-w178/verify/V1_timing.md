# W178 / V1 — TIMING-FINDINGS VERIFICATION (zero-trust re-audit of C1-F1/F2/F3 + C9-F5 rider)

Auditor: V1 (research-only; no code changes). Ground truth: `/home/z/my-project/repos/silent-hill-decomp`
(henceforth "decomp", real paths are `src/maps/mapN_sMM/mapN_sMM_2.c` — C1's short cites `mapN_sMM_2.c:line`
verified at those exact lines). Port: `/home/z/my-project/repos/PoC` @ main. Every cite below re-read with full
context; every JSON/table dump re-parsed.

---

## FINDING C1-F1 — per-driver g_DeltaTime scalers unported

### VERDICT: **CONFIRMED** (substance exact; two amendments: the census is INCOMPLETE by 5 sites + a zero-out class, and "dead carrier" is imprecise for rateScaleQ12).

### (a) The verified decomp law

**DWSTWY** — `src/maps/map3_s02/map3_s02_2.c:181-190` (func_800D0608, the FIRST statement, runs EVERY tick
before the switch, all steps incl. default):
```c
void func_800D0608(void) // 0x800D0608
{
    ...
    // Weird code that changes g_DeltaTime, some kind of 50Hz/60Hz conversion trick?
    // Maybe cutscene was timed at wrong rate?
    g_DeltaTime = (g_DeltaTime * 4) / 5;              // :190  — s32 integer mult+div (NOT a Q12 multiply)
```
Timer rows at `:342` (case 2: `Event_CutsceneTimerAdvance(&D_800D1FEC, Q12(12.0f), Q12(0.0f), Q12(60.0f), false, true)`)
and `:347` (case 3: `(..., Q12(12.0f), Q12(0.0f), Q12(75.0f), true, false)`). Own timer `D_800D1FEC`: `= 0` case 0
(`:331`), `= NO_VALUE` default (`:370`), DMS feed gated `D_800D1FEC >= 0` (`:376`). ALL VERBATIM as claimed.
No msgs (msgs: 0 in the port JSON — matches the engine: no `Event_DisplayMapMsg*` in the fn).

**LOOKAR** — `src/maps/map6_s04/map6_s04_2.c:3316-3319` (func_800E558C, inside case 2, BEFORE the advance):
```c
case 2:
    g_DeltaTime = Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.65f);   // :3317
    Event_CutsceneTimerAdvance(&g_Cutscene_Timer, Q12(10.0f), Q12(0.0f), Q12(22.0f), true, true);  // :3318
```
Scope: case 2 ONLY. Case 4's row (`:3331`, 23→33 @3.5) runs on later ticks with UNSCALED dt. The `D_800ED5F0`
flash ramp at `:3277` (`+= Q12_MULT_PRECISE(g_DeltaTime, 64)`) sits BEFORE the switch → unscaled. Exact scale
arithmetic: `Q12_MULT_FLOAT_PRECISE` = `FP_MULTIPLY_PRECISE(a, TO_FIXED(0.65f,12), 12)` (fixed_point.h:196-215) =
`Q12_MULT_PRECISE(dt, 2662)` (0.65·4096 = 2662.4 → (s32) 2662 ≈ 0.64990×).

**HP1F03** — `src/maps/map3_s00/map3_s00_2.c:140-143` (func_800D0CF8, PRE-switch):
```c
if (g_SysWork.sysStateSteps[0] >= 24 && g_SysWork.sysStateSteps[0] < 28)
{
    g_DeltaTime = Q12_MULT_PRECISE(g_DeltaTime, Q12(1.5f));     // :142 — 64-bit (a*b)>>12, Q12(1.5)=6144
}
```
Steps 24-27 = cases 24,25,26,27 — the split-form rows at :347 (case 25), :371 (case 27) ride the ×1.5.

**Scope of the scaling (which consumers, verified by reading every dt consumer):**
| Consumer | dt source | Scaled? |
|---|---|---|
| The driver's timer advance (`Event_CutsceneTimerAdvance` / split `+=` form) | `g_DeltaTime` | **YES** |
| timer_C6 ramps (in-driver `NPC_CHARA(n).timer_C6 += Q12_MULT_PRECISE(g_DeltaTime, …)`) | `g_DeltaTime` | **YES** |
| `Event_WaitTimer` (events_util.c:81/:90: `sysStateStepData[1] += g_DeltaTimeRaw`) | RAW | no |
| msg page timer + rollout + select flash (map_msg.c:148/:161/:332) | RAW | no |
| screen fade (fade.c:83/:125: `± Q12_MULT_PRECISE(timestep, g_DeltaTimeRaw)`) | RAW | no |
| chara anim clock (chara/anim.c:25/:420: `Q12_MULT_PRECISE(duration, g_DeltaTime)`) | `g_DeltaTime` | **YES** (whole-frame leak — every g_DeltaTime consumer that runs AFTER the driver fn in the same frame sees the scaled dt; g_DeltaTime is reset only at the MainLoop head, game_main.c:292) |

So: the scale is a per-tick, per-frame-global mutation that affects the driver's own timer/C6 advance AND the
rest of that frame's g_DeltaTime consumers (notably the chara anim clocks — HP1F03's actors animate 1.5× during
steps 24-27, LOOKAR's 0.65× during case 2). Waits/msg pages/fades are exempt (RAW dt) — C1's question-2 split is
the correct law.

### (b) FULL census — every `g_DeltaTime` reassignment in `src/maps/**` (grep `g_DeltaTime\s*=[^=]` + compound forms)

**DMS-timeline drivers (the timer-affecting set):**
| Site | Fn / driver | Form | Affects own DMS timer? |
|---|---|---|---|
| map3_s02_2.c:190 | func_800D0608 = **DWSTWY** | `(dt*4)/5` (0.8×) | **YES** (fn-top, every tick) |
| map3_s00_2.c:142 | func_800D0CF8 = **HP1F03** | `Q12_MULT_PRECISE(dt, 6144)` (1.5×), steps 24-27 | **YES** |
| map6_s04_2.c:3317 | func_800E558C = **LOOKAR** | `Q12_MULT_FLOAT_PRECISE(dt, .65)` (0.65×), case 2 | **YES** |
| map7_s02_2.c:2066 | func_800DE1FC = **HIDDEN1** | `>>= 1` | **NO** — it sits INSIDE the post-switch DMS feed gate (`if (g_Cutscene_Timer >= 0) { g_DeltaTime >>= 1; Dms_CharacterTransformGet… }`), i.e. AFTER that tick's timer rows; HIDDEN1's timer is a set-only constant in the engine (set 0 @:1821, NO_VALUE @:2058, never advances — a frozen-frame scene), so the `>>=1` only leaks dt/2 to the rest of the frame. **MISSED by C1's census** (amendment #1). |

**Non-DMS map-event drivers (classified exactly as C1 did for map0_s00/map7_s01):**
- map7_s00_2.c:586/596/616/639 (`g_DeltaTime >>= 2;` ×4) — func_800D1604 (the map7_s00 pier-walk event: path
  walk + msgs + D_800D31DC/D_800D4370 drift ramps; NO DMS file — **MISSED by C1's census**, amendment #1).
  The drift ramps that FOLLOW each site are scaled (by design); `Event_WaitTimer` at :588 is RAW → unaf­fected.
- map0_s00_2.c:847/854/861 (`DIV_FAST(g_DeltaTime, 2)`) — func_800DB26C (alley Cheryl event; no Dms_/timer
  usage — verified by grep of the fn body). C1's classification correct.
- map7_s01_2.c:2075/2080 (`g_DeltaTime = g_DeltaTime >> 1;`) — func_800DCE20 (crate drift event; no DMS).
  C1's classification correct.
- Zero-out class (`g_DeltaTime = Q12(0.0f)` — "freeze the world while a plain msg/pickup displays", NOT a
  DMS-timeline scaler; **missed by C1's census**, amendment #1): map1_s00.c:133/139/145/232/238/244/331/405
  (Golden Sun MapEvents), map2_s00.c:360, map2_s02.c:133, map3_s04_2.c:145, map4_s03.c:104, plus the shared
  enemy-gated helpers in events_util.c:825/:1055/:1153.
- air_screamer.c:877/879 — a save/restore pair in a chara update (not a driver).
- map7_s00_2.c:2066-class comparisons in player.c:217 / particle.c / map1_s03.c:1931 / map4_s03.c:566 are READS
  (`== Q12(0)`), not reassignments.

**Answer to the task's question (b): among DMS-timeline drivers there are exactly the 3 claimed timer-scalers
(DWSTWY/HP1F03/LOOKAR) + HIDDEN1's no-op-on-own-timer `>>=1`. The non-DMS drivers (map7_s00 ×4, map0_s00 ×3,
map7_s01 ×2) and the zero-out class are outside F1's DMS scope but belong in the census.**

### (c) The verified port state

- `sh1_dms.c:6822` — the Event-form advance: `p->timerQ12 += DMS_Q12_MULT_PRECISE(DMS_DT_Q12(dt), t->rateQ12)`
  — raw dt. `:6810` — the handMin twin, same. `:4708` (`sem_timer_after_advance`) — same. `:6857-6858` — the
  timer_C6 ramps, same. `:4595-4596` — the LEGACY tab walk, same (see below).
- `rateScaleQ12` (decl :1081, init 1.0 at :1306): **AMENDMENT #2** — it is NOT strictly a dead carrier: it is
  the RUNTIME user-rate ladder's multiplier, WRITTEN by sh1_main.c:770/773 + :1628-1641 (UP/DOWN) and READ at
  sh1_dms.c:4595 (the legacy tab-row walk) and :7547 (the no-driver fallback). What is true: **the sem walk
  (the path all 44 drivers take) never reads it**, and nothing in the pipeline writes an ENGINE dt scaler into
  it. It cannot be reused as-is for the engine scale without conflating user-rate with engine-rate.
- Extractor `tools/gen_driver_semantics.py` CALL_PATTERNS: `timer` / `timerHandMin` / `timerHandMax` /
  `timerSet` / `timerSetNV` / `timerC6`(+clamps) — **NO `g_DeltaTime =` pattern** (C1's parenthetical omitted
  timerSet/timerSetNV/timerC6 — trivial wording, substance right). `driver_semantics.json` rows carry
  from/rate/cap/handMin/floor only — no dt-scale field. `gen_cutscene_drivers.py` emits none.
- Divergence math re-derived and CORRECT: DWSTWY whole timeline 0→75 @12 = 6.25 s intent → engine wall
  6.25/0.8 = 7.8125 s; port 6.25 s (25% fast). LOOKAR span 1: 22/(10×0.64990) = 3.385 s wall; port 2.2 s
  (~54% fast — C1 said 53% with 0.65; exact 2662/4096 gives 53.9%). HP1F03 steps 24-27: port runs 1/1.5 =
  66.7% of engine speed (33% slow). ✓
- WORKLOG grep for the scalers (`0.65`, `DIV_FAST` on cutscenes, dtScale): no known-remain mention. ✓ NOT a
  known remain.

### MINIMAL FAITHFUL FIX SPEC (F1)

1. **Extractor** (`gen_driver_semantics.py`): new bucket `dtScales` per driver fn — rows
   `{kind:"mul4div5"|"q12precise"|"q12floatprecise", argQ12, stepLo, stepHi, fnGroup, cite}`, with step ranges
   (DWSTWY: fn-wide incl. default = stepLo −2/stepHi +inf; HP1F03: 24..27; LOOKAR: 2..2). The regexes:
   `g_DeltaTime\s*=\s*\(\s*g_DeltaTime\s*\*\s*4\s*\)\s*/\s*5\s*;`, `g_DeltaTime\s*=\s*Q12_MULT_PRECISE\(g_DeltaTime,\s*Q12\(([\d.]+)f?\)\)`,
   `g_DeltaTime\s*=\s*Q12_MULT_FLOAT_PRECISE\(g_DeltaTime,\s*([\d.]+)f?\)` (guard: inside a driver fn; capture
   the enclosing `if (steps[0] >= A && < B)` step gate when present, else fn-top).
2. **Data path**: `driver_semantics.json` → `gen_cutscene_drivers.py` emits a `k_semCDtScales` table →
   `sh1_dms_dr_tab.h`; `glb_dms_embed.py` carries the same rows (embed/compiled parity law); `sh1_dms.c`'s
   embed loader + `sh1_dms_sem_load_compiled` parse them into `p->semDtScales[]`.
3. **Walk consumers** (apply the scale to the tick's dt BEFORE these and ONLY these): the (b) block's two
   advances (:6810 handMin, :6822 Event form), `sem_timer_after_advance` (:4708), and the (b1.5) timer_C6
   advance (:6857-6858). Do NOT scale: `semWaitAcc` (:7008), the msg page tick (`sh1_mapmsg_tick`), fades,
   `semHoldAcc`. Keep the runtime `rateScaleQ12` axis separate (it never applies on the sem walk today —
   leave that as-is).
   The per-site EXACT arithmetic must be preserved per kind: `(dt*4)/5` integer for DWSTWY,
   `DMS_Q12_MULT_PRECISE(dt, 6144)` for HP1F03, `DMS_Q12_MULT_PRECISE(dt, 2662)` for LOOKAR
   (`TO_FIXED(0.65f)` truncation — NOT 2662.4, NOT a float multiply).
4. **Gate test** (new `tools/tests/dt_scale_gate_test.py`, the `handmin_timer_test.py` A-E shape):
   A: live-parse the decomp — assert exactly 3 DMS-driver scaler sites with the exact forms/step gates (+ the
   documented non-DMS/zero-out census list); B: `driver_semantics.json` carries the rows with exact Q12 args;
   C: the compiled header + the GLB embed parity; D: the walk source consults the scale at the four sites;
   E: numeric TIMTRACE (`FOGPOC_TIMTRACE`) legs — DWSTWY 0→60 span ≈ 6.25 s wall (control today: 5.0),
   LOOKAR 0→22 ≈ 3.385 s (today 2.2), HP1F03 175→182 ≈ 0.311 s (today 0.467); the msg/waits in the same
   cutscenes must NOT shift (their raw-dt pacing is the control invariant). Existing coverage to extend:
   `dms_timer_law_test.py` (the NURSE2 trace — must be byte-identical CONTROL, NURSE2 has no scaler).
5. **Out of scope / follow-up notes** (do not fix in this PR): the whole-frame leak to the chara anim clocks
   (the port's ANM playback is DMS-timer-keyed, a different law — document the deviation), HIDDEN1's post-feed
   `>>=1` (no effect on its own timeline), the non-DMS drift-scale drivers, the zero-out class.

---

## FINDING C1-F2 — the split-statement timer form unextracted (CHRC/HP1F03 frozen)

### VERDICT: **CONFIRMED** (all cites exact; ONE amendment to the fix-spec detail: the `>= from` gate variant is NOT a "hold-below" form — its else branch WRITES the floor, making it semantically IDENTICAL to the clamp-up form; one sub-form covers both).

### (a) The verified decomp law — the three sub-variants (all = Event_CutsceneTimerAdvance semantics)

Census (grep `g_Cutscene_Timer\w*\s*\+=` over ALL of decomp `src/`): **exactly 20 sites in exactly 2 files** —
map2_s01_2.c (CHRC, func_800CED88) ×8 and map3_s00_2.c (HP1F03, func_800D0CF8) ×12. No other driver uses the
form. ✓ C1's site lists verified line-exact:
CHRC :271/:287/:344/:365/:381/:406/:420/:490; HP1F03 :186/:203/:221/:235/:245/:256/:270/:320/:333/:347/:371/:392.

Variant 1 — plain (`HP1F03 :186-192`, case 4; also :221/:235/:245/:256/:270/:333):
```c
g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(12.0f));
if (g_Cutscene_Timer > Q12(10.0f))
{
    g_Cutscene_Timer = Q12(10.0f);
    SysWork_StateStepIncrement(0);      // present at :186/:221; absent at :235/:245/:256/:270/:333
}
```
Law: NO floor gate (advances from wherever the prior case left it), strict `>`, clamp always written, inc
optional. = Event_CutsceneTimerAdvance(timer, rate, from=0/−∞, cap, clampToEnd=true, autoAdvance=inc).

Variant 2 — manual clamp-up (`HP1F03 :197-208`, case 5; also :313-325, :364-377, :385-397; CHRC :400-410, :414-426):
```c
if (g_Cutscene_Timer < Q12(11.0f))
{
    g_Cutscene_Timer = Q12(11.0f);            // the clamp-up tick does NOT advance
}
else
{
    g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(10.0f));
    if (g_Cutscene_Timer > Q12(25.0f)) { g_Cutscene_Timer = Q12(25.0f); }   // [+ SysWork_StateStepIncrement(0);]
}
```
= Event_CutsceneTimerAdvance(timer, rate, from=11, cap=25, clamp=true, autoAdvance=inc-presence). CHRC's
cases 6/7 (:265-276/:281-292) use the same logic with `if (< 1.0) { = 1.0; break; }` + a trailing UNconditional
advance (the `break` exits the case; the post-switch DMS feed still runs) — same law.

Variant 3 — the `>= from` gate (`HP1F03 :344-357` case 25; CHRC :342-354 case 19, :379-391 case 22):
```c
if (g_Cutscene_Timer >= Q12(175.0f))
{
    g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(15.0f));
    if (g_Cutscene_Timer > Q12(182.0f)) { g_Cutscene_Timer = Q12(182.0f); SysWork_StateStepIncrement(0); }
}
else
{
    g_Cutscene_Timer = Q12(175.0f);       // <- the FLOOR WRITE
}
```
**AMENDMENT to C1's F2/q3**: the else branch WRITES `from` — the timer does NOT "hold below from"; it jumps
to from on the first tick and advances from the second. For every reachable value this is logically IDENTICAL
to variant 2 (De Morgan) and to Event_CutsceneTimerAdvance's clamp-up. ONE sub-form (fromQ12 + advance)
covers variants 2 AND 3; no separate `floorQ12`/hold-below kind is needed.

**Cap/inc ordering (verified everywhere)**: `+=` first, then the strict `>` test, then the clamp write, then
the optional `SysWork_StateStepIncrement(0)` — i.e. the advance-tick's clamp and inc are same-tick (no `>=`
variant exists in this form; the `>=` belongs only to the handMin MIN() family, W156).

**The CHRC post-switch block (:480-495)** — a 9th site shape C1's list captures as :490 but the fix must model
its RANGE:
```c
if (step < 15) {
    if (step >= 10) {
        if (g_Cutscene_Timer < Q12(24.0f)) { g_Cutscene_Timer = Q12(24.0f); }
        else { g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(10.0f));
               if (g_Cutscene_Timer > Q12(141.0f)) { g_Cutscene_Timer = Q12(141.0f); } }
    }
    …
}
```
Runs EVERY tick while 10 ≤ step ≤ 14 (a step-RANGE row: from 24, rate 10, cap 141, clamp, no autoAdv). The
legacy table noted this (`room_cutscene_table.json` CHRC row step 10, "active during steps 10-14").

### (b) Census answer

Only CHRC (8 sites: steps 6, 7, 19, 20, 22, 24, 25 + the steps-10-14 post-switch range) and HP1F03 (12 sites:
steps 4, 5, 7, 9, 10, 11, 13, 22, 23, 25, 27, 29). Full engine value ladders:
- HP1F03: 0 →(12) 10 →[clamp-up 11]→ (10) 25 → hold(case 7, 1 tick) → (10) 109 → holds at 109 (msg-gated cases
  10/11/13) → timerSet 110 → 111 → [112] → (10) 174 → hold → (15×1.5) 175→182 → 175→220 → [221] → (10) 242 → 243.
- CHRC: 0 →[clamp-up 1]→ (5) 23 (steps 6-7, msg-gated) → [24] → (10) 141 (steps 10-14) → [142] → (10) 165
  (steps 19-20) → [166] → (15) 180 (step 22) → (15) 253 (steps 24-25, step 25 autoAdvances at 253).

### (c) The verified port state

- `driver_semantics.json`: **CHRC.timerSteps = 0 rows; HP1F03.timerSteps = 0 rows** (parsed directly).
  timerSets: CHRC {0@0, 142@19, 166@22, NO_VALUE@default}; HP1F03 {0@0, 110@15, 111@18, 243@30, 243@37,
  NO_VALUE@default}. NOTE: the clamp-up floor writes inside if-branches (`=1.0`@:267/:283, `=142`@:361,
  `=166`@:402/:416; `=11`@:199, `=112`@:316, `=175`@:367, `=221`@:388) were NOT captured as timerSets either
  (only the top-level else/fall-out writes :353/:390 were) — consistent with a nested-if statement-scan gap.
- Compiled `sh1_dms_dr_tab.h:6450/:6461`: CHRC `k_semCTimers + 80, 0`; HP1F03 `k_semCTimers + 119, 0` — 0
  timer rows, exactly as claimed (not "unresolved" — legitimately empty).
- `semWalk` gate `sh1_dms.c:7403-7405`: `semMsgsN > 0 || semTimersN > 0 || semStatesN > 0` → CHRC (12 msgs),
  HP1F03 (11 msgs) → **TRUE** → the legacy walks stand down.
- Walk behavior today: the (b) block (:6769-6841) finds no `t` → the timer NEVER advances; timerQ12 changes
  only at timerSets (applied at step entry). The steps DO advance: the walk's stepInc handling (:7325-7331)
  fires for any step in the stepInc table, and the `gated` flag loaded from the embed (:2229/:2238/:3547) is
  NEVER consulted — so HP1F03's guarded stepInc rows (cases 4/7/25/27, guard `if (g_Cutscene_Timer >
  Q12(cap))`) advance their steps IMMEDIATELY on entry; msg-gated cases hold per their pages. Net: the whole
  script plays — voices at full pace, DMS pose frozen at 0/110/111/243 (HP1F03) and 0/142/166 (CHRC). ✓ the
  C1 divergence claim.
- `room_cutscene_table.json` legacy `op:"add"` rows: CHRC 8, HP1F03 12 — the legacy extractor DID see the
  sites (rates/caps/steps all correct). **Could they be re-armed? NO** — (1) semWalk=TRUE stands them down
  (re-arming means giving up the msg/voice/step machine for these drivers — the msg-gated holds at cap 109
  have no legacy model: the compiled tab COLLAPSED cases 10/11/13's three identical rows into one 1-tick
  row); (2) some legacy `from` values are heuristic (the compiled HP1F03 row 4 `from 25` is right, but the
  JSON's step-9 `from 109` would clamp-up instantly vs the engine's 25→109 walk); (3) no per-row
  clamp/autoAdvance (they live in the separate k_dmsTabRowLaws by ROW INDEX, misaligned after the collapse).
  **New extraction is required.**

### MINIMAL FAITHFUL FIX SPEC (F2)

1. **Extractor**: new pattern `timerSplit` in CALL_PATTERNS:
   `g_Cutscene_Timer\s*\+=\s*Q12_MULT_PRECISE\(\s*g_DeltaTime\s*,\s*Q12\(([\d.]+)f?\)\s*\)` with the
   following `if (g_Cutscene_Timer > Q12(cap)) { [= Q12(cap);] [SysWork_StateStepIncrement(0);] }` parsed for
   cap/autoAdvance, plus two context passes: (a) the enclosing clamp-up — either the preceding
   `if (g_Cutscene_Timer < Q12(from)) { = Q12(from); [break;] }` (variant 2) or the trailing
   `else { = Q12(from); }` of a `>= from` gate (variant 3) — both emit the SAME row `{fromQ12, rateQ12, capQ12,
   clampToEnd: true, autoAdvance: inc-presence}`; plain sites emit fromQ12 = −1 (no clamp-up); (b) the
   post-switch step-range block (CHRC :480-495): emit per-step rows for steps 10-14 (the walk keys rows by
   single step — five rows models `10 ≤ step < 15` exactly).
2. **stepInc pairing pass** (the W156 precedent at gen_driver_semantics.py:3031-3054, generalized): a
   timerSplit row whose case carries a stepInc marker guarded by `g_Cutscene_Timer > Q12(<row cap>)` (note:
   STRICT `>`, the W156 regex matches `>=` only — needs its own match) OWNS the advance: set autoAdvance=true
   and DROP the stepInc marker (else the walk's unconditional stepInc fires on the entry tick). Sites:
   HP1F03 cases 4/7/25/27, CHRC case 25.
3. **Data path**: the new rows are ordinary timerSteps rows — they flow through the existing
   `k_semCTimers` compile, the GLB embed (`glb_dms_embed.py` already emits timerSteps
   fromQ12/rateQ12/capQ12 + flags), and the walk's (b) block UNCHANGED (the law is already verbatim there:
   clamp-up-no-advance / `+=` / strict `>` / clamp / autoAdv). NO walk change needed for F2 beyond F1's scale.
4. **Gate test** (new `tools/tests/splitform_timer_test.py`, the handmin A-E shape): A: live-parse the decomp
   — assert exactly 20 sites / 2 fns with the full (from, rate, cap, inc, variant) tuples + the CHRC steps-10-14
   range; B: driver_semantics.json carries 8+12 timerSteps rows with those constants and the paired stepInc
   markers dropped (CHRC stepInc 11→10 rows, HP1F03 19→15 after pairing); C: compiled `k_semCTimers` counts
   CHRC=8, HP1F03=12 (vs today's 0) + embed parity; D: the walk's (b) block already implements the law (assert
   no handMin flag on the new rows); E: numeric — a tick-by-tick Python simulation of the engine's step
   machine (the 20 rows + timerSets + the msg ~J0 page lengths from the texts) vs a `FOGPOC_TIMTRACE`
   `--cutscene HP1F03.DMS`/`CHRC.DMS` run: the timer ladder must hit 10/11/25/109/110/111/112/174/182/220/242/243
   (HP1F03) and 23/24…141/142…165/166…180/…253 (CHRC) at the engine's own tick counts (rate×dt=68/60 s
   arithmetic); CONTROL on pristine main shows the frozen ladder (0…110/111/243) and FAILs.
   Existing tests to extend: `chrc_step_rows_test.py` (add the timer-row leg), `driver_semantics_test.py`,
   `dms_timer_law_test.py` (the other 42 drivers' traces = unchanged CONTROL).

---

## FINDING C1-F3 — the msg-page XA-load gate

### VERDICT: **CONFIRMED** (law, false premise, and the port's unused model all verified; the "window" is exactly the stop-walk + load-walk the port already models, plus the real CD seek the port models nominally).

### (a) The verified decomp law

`map_msg.c:122-139` (the TRUE case — the per-tick body, in full):
```c
case true:
    if (g_SysWork.bgmStatusFlags & BgmStatusFlag_VoiceDialog)
    {
        if (Sd_AudioStreamingCheck() == AudioStreamingState_XaLoadPending)
        {
            loadAudio = false;                       // the one-shot observation latch
            break;                                   // <- the WHOLE per-tick body is skipped
        }
        if (loadAudio)
        {
            break;                                   // <- armed-but-not-yet-observed: also skipped
        }
    }
    else
    {
        loadAudio = false;
    }
    // :141-157 rollout (displayLength += 2, CLAMP), :159-163 the page timer:
    if (g_MapMsg_AudioType != MapMsgAudioType_None && g_SysWork.mapMsgTimer > Q12(0.0f))
    {
        g_SysWork.mapMsgTimer -= g_DeltaTimeRaw;     // RAW dt, clamped >= 0
        …
```
- The `break` skips rollout AND timer AND selection — the page is fully FROZEN (not even the text rollout
  advances) on every tick where (i) the check returns XaLoadPending, or (ii) the `loadAudio` latch is still
  set (the window from the audioCmd fire until the FIRST XaLoadPending observation).
- **When does the timer start vs the load**: `mapMsgTimer = NO_VALUE` at INIT (:82); the ~J tag parse (during
  the page's string draw) arms it; the decrement runs only on gate-open TRUE ticks — i.e. the tagged length
  counts from the first tick the XA line is actually streaming. The INIT tick (:118-120) arms `loadAudio=true`
  and returns Finish (the FIRST audioCmd fires there — the caller's `SD_Call`), so the gate opens on the first
  TRUE tick at the earliest.
- **What "XaLoadPending" is** (sd_call.c:151-187 `Sd_AudioStreamingCheck`): `xaAudioIdx != 0` → XaPlaying
  short-circuit; `isAudioLoading` → VabPlaying; `xaPreLoadState != 0` → XaLoading; `!g_Sd_XaTaskPending &&
  currentTask == 0` → None; `!g_Sd_XaTaskPending` (a task still walks) → AudioTaskPending; else →
  **XaLoadPending** — the window where an XA play task is queued (`g_Sd_XaTaskPending` set at the task add,
  sd_call.c:834) but the stream has not started. Critical ordering (sd_call.c:828-844): the fire sets
  xaAudioIdx SYNCHRONOUSLY (:840) → the check returns XaPlaying during the OLD line's stop walk (the stop
  task queued first at :838) → the stop's Cleanup clears xaAudioIdx (:1127) → THEN the play task's load walk
  (Sd_XaAudioPlay, one state per Sd tick: Initialize→SetMode→PrepareFilter→SetFilter→CalculateLba→Seek→
  StartRead→EnableAudio) — XaLoadPending until StartRead clears the flag (:962), AudioTaskPending until
  EnableAudio re-sets xaAudioIdx (:968). So the load window per line = the stop walk + the load walk's first
  ~6 states — on hardware stretched by the real CD seek (CdlSeekL/CdlReadN); the loadAudio latch guarantees at
  least one XaLoadPending observation per armed page.
- The gate applies to EVERY cutscene msg page — `Event_DisplayMapMsgWithAudio` (events_util.c:564-580) sets
  `BgmStatusFlag_VoiceDialog` UNCONDITIONALLY (:568) before `Gfx_MapMsg_Draw`; the ~J0/~J1/~J2 tag only picks
  audioType 1/2/3 (the input-unskippable bit is bit0 of the type — ~J0/~J2 unskippable), never the flag.
- Page advance (:229-283): the ~J2 form sets `loadAudio=false` + returns Idle (NO new audioCmd, no SD_Call(19)
  — the single stream spans the cutscene); every OTHER advance fires `SD_Call(19)` (if VoiceDialog) +
  `loadAudio=true` + returns Finish → the NEXT audioCmds[] line fires at the advance tick. Whole-msg FINISH
  (:303-317) re-arms `loadAudio=true` for the next msg.

### (b) The verified port state

- `sh1_mapmsg.c:87-89` (the header's "deliberately not ported" list):
  `the XA voice-stream branch (BgmStatusFlag_VoiceDialog + Sd_Audio* streaming — map_msg.c:123-139): the
  cutscene drivers' ~J0 form is the no-voice path; the mapMsgTimer law is identical either way` — **the premise
  is FALSE** (refuted above: the flag rides the CALLER, not the tag; every cutscene msg is the VoiceDialog
  path; the timer law differs by exactly the load window). ✓ C1's premise-error claim CONFIRMED.
- `sh1_mapmsg_tick` (:526-641): unconditionally `m->displayLength += MAPMSG_ROLLOUT_ADVANCE` (:532) and
  decrements `m->timerQ12` (:539-541) from the first display tick; the struct (:147-213) has NO voiceDialog/
  loadAudio fields; nothing in sh1_mapmsg.c consults the XA state (grep: 0 hits).
- The walk's (a) block (:6640-6694) calls `sh1_mapmsg_tick(&p->msg, dt)` once per game tick with no gate.
- The W166 model EXISTS and is engine-faithful in structure: the fire arms `g_xaStopTicks` +
  `g_xaTaskPending=1; g_xaIdxEngine=sfxId; g_xaLoadTicks=8` (sh1_audio.c:5114-5122), the clock
  (:5252-5284) walks stop-then-load one state per tick (Cleanup clears idxEngine :5267; StartRead clears
  taskPending at loadTicks==1 :5272; EnableAudio re-sets idxEngine :5274), and
  `sh1_audio_dialogue_xa_check()` (:5237-5246) returns the exact ladder (PLAYING/NONE/TASK_PENDING/
  LOAD_PENDING). The clock is ticked once per sem-walk tick (:6283) — tick-coherent with the msg tick. The
  (d) audio-gate block already consumes the ladder (:7115-7157) — **the msg path alone ignores it**. ✓
- Divergence: each ~J page in the port lasts (rollout + tagged seconds); in the engine it lasts (load window
  ≈ stop-walk + ~7 load ticks ≈ 0.15-0.3 s + tagged seconds) — every page ends one load-window early, each
  next audioCmd fires early, cumulative over 12-32 pages/cutscene (CHRC 12 msgs, HP1F03 11, AQSH1 up to
  10-15 pages/msg) → seconds of voice-vs-picture desync. ✓ (magnitude is an estimate only insofar as the
  hardware CD seek is unmoddeled — the port's deterministic window is the 8-tick + stop-walk walk).

### MINIMAL FAITHFUL FIX SPEC (F3)

1. **`sh1_mapmsg.c`**: add two fields to `Sh1MapMsg` — `voiceDialog` (set by the caller for every
   WithAudio msg) and `loadAudio` (the latch). In `sh1_mapmsg_tick`, before the rollout/timer body, transcribe
   map_msg.c:122-139: if `voiceDialog` and (`sh1_audio_dialogue_xa_check() == SH1_XA_CHK_LOAD_PENDING` →
   `loadAudio = 0; return 0`) or (`loadAudio` → `return 0`); else proceed. Arm `loadAudio = 1` at
   `sh1_mapmsg_start` (INIT — map_msg.c:118), on each ~J0/~J1 page advance (the chain tick — :282), and at the
   whole-msg FINISH (:314); NOT on ~J2 (VoiceStream) page advances (:273). Plain msgs (voiceDialog=0) clear
   the latch and run unchanged (map_msg.c:136-139).
2. **`sh1_dms.c`**: the walk's (a) block sets `p->msg.voiceDialog = 1` at every sem msg start (every sem msg
   is `Event_DisplayMapMsgWithAudio`); the INIT tick itself already returns before the tick body
   (`sh1_mapmsg_start` — the two-tick lead law stays).
3. **XA-state coherence**: the gate consults the same `sh1_audio_dialogue_xa_check` the (d) audio gates use;
   the clock is already ticked at :6283 BEFORE the walk's case loop — verify the ordering (clock-then-check
   within one tick) mirrors the engine's Sd executor placement (documented W166).
4. **Policy (C1's question 1)**: use the port's own deterministic window (stop walk + 8-tick load) — the
   engine's real CD seek is unmoddeled hardware latency, consistently with the port's documented W122
   fire-synchronous-audio approximation. State the window length in the doc comment (≈0.12-0.28 s/line).
5. **Gate test** (new `tools/tests/mapmsg_xa_loadgate_test.py`): A: decomp-side — assert the gate text +
   the latch arm/clear sites (map_msg.c:118/:127/:131/:138/:273/:282/:314) match the transcription; B: a
   synthetic Sh1MapMsg + XA state sequence — INIT tick fires audioCmd 1 (sem_fire_next), the page holds while
   check==LOAD_PENDING (no displayLength/timer change), the timer starts only after; each page's Finish →
   next audioCmd exactly one load-window later than today; C: full-cutscene legs — CHRC/HP1F03
   `--cutscene-dump`-style traces (or FOGPOC_CUTTRACE): the audioCmd fire ticks shift by the window per page
   and the final msg-end step count grows by N_pages × window; D: CONTROL — plain msgs (no voice) unchanged.
   Existing coverage to extend: `mapevent_xa_test.py`, `cutscene_dialogue_test.py`, `msg_concurrency_test.py`,
   `xa_stream_clock_test.py`, `mapmsg_walk_forms_test.py` (the plain-msg paths must all stay green), and
   `camtrack_xa_align_harness.mjs` if the voice-fire cadence feeds it.

---

## RIDER C9-F5 — camtrack importDmsCsv default rate

### VERDICT: **CONFIRMED** (both cites exact; the CSV indeed lacks any rate column; the minimal faithful default is the C's own 10.0, with the per-step schedule readable from the room GLB embed as the faithful follow-up).

### Verified facts

- `tools/camtrack.html:19740` — `rate: 1, /* the event-step rate (DMS frames / s) */` in `importDmsCsv`'s track
  record; consumed by `dmsTrackFrame` (:8169-8170, `rate = Math.max(tr.rate || 1, …)`) and the duration
  `T = (frames-1)/rate` (:8205) — a fresh import previews at 1 fr/s wall-clock.
- `src/sh1_main.c:3101` — `double cutRate = 10.0; /* --cutscene-rate R (playback fr/s) … the corpus's
  dominant engine rate */` — the C's default. 10× slower preview confirmed.
- The CSV (`--cutscene-dump` writer, sh1_dms.c:8125-8126): columns
  `frame,time_s,cam_px,cam_py,cam_pz,cam_lx,cam_ly,cam_lz,projDist,fovDeg,actor,ax,ay,az,arx_deg,ary_deg,arz_deg`
  — **NO rate/schedule column** (the schedule is not in the CSV at all).
- The engine's real clock is the per-step schedule (verified OPEN map0_s00_2.c:142-177: MIN-form rates 10/8/4
  across steps — C9's "10x/8x/5x/4/1" list is the same class); the schedule data EXISTS in the room GLB embed
  (glb_dms_embed.py emits the driver rows `{fromQ12,rateQ12,capQ12}` — the gen_cutscene_drivers output) and
  `importDmsCsv` already resolves the room GLB by DMS name for the fire schedule (`dmsResolveFireSchedule`,
  :19752) — the same resolution could feed the rate.
- NOTE: the existing gate `tools/tests/camtrack_dms_audit.mjs` ASSERTS rate==1 today (":65 — import: rate 1
  (the neutral event rate)") — the fix must update this leg.

### MINIMAL FAITHFUL FIX SPEC

1. **Minimal (this PR)**: `importDmsCsv` sets `rate: 10` (cite sh1_main.c:3101 in the comment); update
   `camtrack_dms_audit.mjs`'s rate leg + the `t=X == CSV frame` legs to the 10 fr/s domain. The "Event rate"
   numRow (:20245) keeps the user override.
2. **Faithful follow-up (spec)**: at import, resolve the room GLB's `SH1X.cutscenes[NAME].driver` rows
   (fromQ12/rateQ12/capQ12 — present for all 44 drivers; CHRC/HP1F03 carry the LEGACY collapsed 5/10-row
   schedules, so their previews stay approximate until F2's extractor feeds the embed richer rows) and drive
   `dmsTrackFrame` through the piecewise schedule — a t→frame map built from the rows (the same collapse law
   gen_cutscene_drivers uses), falling back to 10.0 when the embed/name resolution misses. The voice-fire
   schedule's `at` domain (DMS frames) is rate-independent — unaffected either way.

---

## CROSS-CUTTING NOTES (for the fix PRs' ordering)

- F2 must land BEFORE F1's HP1F03 leg matters (F1's scale rides rows that F2 creates — HP1F03 cases 25/27
  are split-form rows; landing F1 alone changes nothing for HP1F03, landing F2 alone leaves steps 24-27 at
  2/3 speed). DWSTWY/LOOKAR are F1-only (their rows exist today). C1-F4's "both or 9% fast" framing is right.
- F3 is independent of F1/F2 (the msg page clock vs the driver timer clock) but its gate test's expected
  timelines for CHRC/HP1F03 interlock with F2 (frozen vs walking timer).
- The port's msg page timer uses raw dt in BOTH worlds (engine map_msg.c:161 raw; port tick dt) — F1's scale
  must NOT reach it (spec'd above).
- Tests that must stay green as CONTROL: `dms_timer_law_test.py` (NURSE2 trace), `handmin_timer_test.py`
  (19 sites), `chrc_step_rows_test.py` (its msg/wait/state legs), `step_data_waits_test.py`,
  `msg_concurrency_test.py`, `cutscene_dialogue_test.py`, `t2_camtrack_drivers_test.mjs`.

## WHAT THE C1/C8 AGENTS GOT WRONG (all minor; substance stands)

1. **C1 a.8 census**: missed `map7_s00_2.c:586/596/616/639` (`>>= 2`, non-DMS pier event), `map7_s02_2.c:2066`
   (HIDDEN1's post-switch `>>=1` — a DMS-driver fn but with NO effect on its own timeline), and the
   ~13-site `g_DeltaTime = Q12(0.0f)` freeze-world class (map1_s00/map2_s00/map2_s02/map3_s04/map4_s03 +
   events_util.c:825/:1055/:1153). None change F1's 3-driver conclusion.
2. **C1 F2/q3 (the `>=` gate variant)**: claimed "has NO clamp-up — the timer holds below from — needs its
   own sub-form". REFUTED in detail: the else branch WRITES the floor (`= Q12(175.0f)` etc.) — identical law
   to the clamp-up variant; one sub-form suffices (simplifies the fix).
3. **C1 F1 / C8 F7 "rateScaleQ12 … a dead carrier / initialized 1.0 and never written"**: imprecise — it is
   the RUNTIME user-rate ladder (written by sh1_main.c:1628-1641, read by the LEGACY tab walk :4595 and the
   no-driver fallback :7547); only the SEM walk never reads it. Don't reuse it for the engine scale.
4. **C1 F1 wording**: "CALL_PATTERNS has timer/timerHandMin/timerHandMax only" — it also has timerSet/
   timerSetNV/timerC6 (the missing-dt-pattern substance is right).
5. **C1 F3**: its "(1) one XaLoadPending observation … and (2) the load-pending state ends" is correct, but
   the observation window is subtler than written: the check returns XaPlaying from the fire until the OLD
   line's stop-walk Cleanup (xaAudioIdx is set synchronously at the task add, sd_call.c:840) — the port's
   W166 fire order models exactly this; no correction needed, just precision for the spec.
