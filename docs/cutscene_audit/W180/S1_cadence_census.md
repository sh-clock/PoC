# W180 — THE S1 CADENCE CENSUS: the cutscene tick domain, re-measured (DRAFT, the S1 ground truth)

Status: **DRAFT — the evidence deliverable of the plan's S1 item** (the
W178 map's own gate: "a fresh eng-battery re-run to confirm the cadence
per driver BEFORE committing"). The battery was rebuilt and re-run this
session (49 logs — the 44-driver corpus + the FIN_* ending runs); the
census below is the measured answer. **It corrects the S1 premise**:
the cadence is NOT a uniform 30 Hz — it is per-driver (and per-step),
1.21 to 4.00 vblanks per tick. The corrected design lands at the end.

## 1. The measurement (the recipe — fully reproducible)

* The harness: `sh-clock/harnesses` `cutscene-emulator` — the ORIGINAL
  game machine code (the decomp's PSY-Q objects linked at their real
  addresses), with swanstation's `gte.cpp` and its GPU/CD **timing**
  (`gpu.h`/`gpu_commands.cpp` per-primitive cycle counts, `dma.cpp`,
  `cdrom.cpp` seek times).
* **`E_VB=0`** — the load-following mode (the harness README's "lets the
  original take the time it needs"): the frame's CPU+GPU cost is counted
  per tick; a frame whose work exceeds the vblank period takes 2+ vblanks,
  and `GsGetVcount` returns the real elapsed hblanks — exactly the
  hardware's law (`game_main.c:282-295`, `vCount = MIN(GsGetVcount(),
  1052)` → `g_DeltaTime = Q12_MULT(vCount, 1063) >> 12`).
  The default `E_VB=2` is a FIXED 30 Hz **model** (the W137-era port's
  own rate — the README says so: "2 (default) is the port's fixed
  rate"), NOT the engine's truth.
* The battery: `E_VB=0 TICKS=15000 python3 all.py /var/tmp/eng_out` —
  49 logs; `tools/eng_cadence_profile.py` (this PR) derives
  `tools/driver_cadence.json` from them (byte-reproducible).

## 2. THE CENSUS (46 drivers, full assets, the standard battery config)

(Tallies recomputed from `tools/driver_cadence.json` at the W181 audit —
the first draft's 9/15/21 rows double-counted: OPEN.0 is 1.998 (the
in-band class, not "exactly 2.00"), and AQRM.1/UFO3.0/SIP.0/GARAGE1.0
(all >2.25) were listed under the ~2.0 row; HIDDEN1.0/PARK.3 were
missing entirely. 8+15+20+3 = 46 = the JSON's driver count.)

| class | drivers | the evidence |
|---|---|---|
| exactly 2.00 vb (30.0 Hz) | 8 | AQRM.0, DRIVR.0, DWSTWY.0, HSPTL3.0, KITCHEN1.0, LOCKER.0, NURSE1.0, SQSU.0 |
| ~2.0 (1.75–2.25) | 15 more | OPEN.0 1.998, FIN_bad 1.99, FIN_last5b 2.00, RSU.0 2.01, HSPTL2.0 2.01, the FIN_* family 2.01–2.02, AMUSE1.0 2.19, HSPTL5.0 2.22, PARK.0, UFO2.0, UFO5.0 |
| >2.25 (the heavy class) | 20 | UFO3.0 2.31, AQRM.1 2.32, SIP.0 2.34, GARAGE1.0 2.35, HALLWAY 2.70, CHRC 2.72, HSPTL4 2.74, HSPTL6 2.74, HP1F03 2.92, HIDDEN1.0 2.93, LOOKAR 2.94, AQSH1 2.98, PARK.2 2.99, PARK.3 3.00, CAFE2 3.05, POOL1 3.06, CAFE 3.09, AMUSE2/AMUSE2B 3.13, PARK.1 **4.00** |
| <1.75 (the light class) | 3 | NURSE2 **1.21** (890 of 1125 ticks at ONE vblank — ~50 Hz!), UFO1 1.73, UFO4 1.65 |

Per-STEP cadence (the profile's real granularity — `tools/driver_cadence.json`
carries every step):
* HSPTL6: steps 1–14 at **3.0**, the rest at 2.0 (the harness README's
  own note: "HSPTL6 runs at 3 vblanks per tick until step 14. Forced to
  2, its message 30 ends before the timer does, is shown twice and the
  scene hangs").
* NURSE2: steps 3–16 at **1.0** for 11 of the 14 (steps 3/7/8 at
  1.66/1.89/2.0 — the corridor walk's own per-step mix) — the port's
  60.24 Hz walk is CLOSER to NURSE2's truth than any fixed 30 Hz model
  would be.
* CHRC: the msg/dialogue steps at 3.0, the tail at 2.0.

## 3. THE CORRECTIONS (three W178 claims retired by the fresh data)

1. **"The measured cutscene cadence is ~30 Hz/136, anchored four
   independent ways"** — the four anchors (NURSE2 fade 122 ticks/4.00 s
   etc.) are 30 Hz × the engine's known wall durations, i.e. they
   ASSUMED the E_VB=2 grid (or quoted prior E_VB=2-era traces). The
   load-following measurement contradicts them: NURSE2's real cadence
   is 1.21 vb/tick — a 4.00 s fade there takes ~198 engine ticks, not
   122. The anchors prove the E_VB=2 model's internal consistency, not
   the hardware's cadence.
2. **"Dump/shot paths should walk at the k=2 rung (136 Q12, 30 Hz)"**
   (the W178 S1 as planned) — right for the 24-driver ~2.0 class,
   WRONG for the other 22: a fixed 30 Hz walk runs **PARK.1 2x too
   fast, CAFE/POOL1/AQSH1 ~1.5x too fast, and NURSE2/UFO1/UFO4 up to
   1.65x too slow** — the tick-count-keyed laws (the message text
   rollout, the XA task walk, the fade/border steps) would diverge
   MORE, not less, for 22 of 46 drivers.
3. **The 2.008x port/engine tick ratio** (the W175 measurement,
   "NURSE2: 694 eng ticks vs ~1225 port ticks") — the engine's NURSE2
   at 1.21 vb/tick runs ~49.6 Hz; the port at 60.24 Hz: the pure-grid
   ratio is 1.21x, and the observed 1.75-1.9x is that grid ratio
   COMPOUNDED with the msg/XA pacing differences (the C1-F3 class) —
   not a single "2x" defect.

## 4. THE CORRECTED S1 DESIGN (for the primary's sign-off)

The engine's own law is per-frame dt = the ACTUAL elapsed hblanks. The
port cannot emulate GPU load — but the battery MEASURES it, so the
cadence is DATA:

* `tools/driver_cadence.json` (this PR): per driver, per step, the
  measured mean vblanks/tick.
* The dump/shot walks: per-step `dt = sh1_dms_cutscene_tick_dt(
  round(profile[driver][step]))` — the engine's own ladder (68/136/
  204/273 Q12 at 1/2/3/4 vblanks), no new tick law, only a per-step
  vcount source. The dt-integrated laws stay wall-exact (they consume
  dt); the tick-count laws move to each driver's true grid.
* The dead-state citation retires with it: `GameState_MapEvent` is
  never entered (the W178 finding — no `Game_StateSetNext(
  GameState_MapEvent)` site exists); the actual cutscene state is
  `SysState_EventCallback` on the Gameplay interval — the W155 comment
  block in `src/sh1_dms.c` (the "interval=1 → 68 Q12 nominal" premise)
  needs the rewrite this design replaces.
* The re-baseline (the plan's own gate list): `cmpsteps`/`cmpanim` move
  to E_VB=0 battery baselines + the port's per-step profile walk — the
  per-driver tick counts then match the engine's by construction.

The 8 exactly-2.00 drivers keep 136 Q12 (the plan's S1 value) — the
other 38 get their measured grid. One number per driver is the minimum
viable S1; the per-step table is the exact form (HSPTL6's 3.0-then-2.0
split is the documented hang when forced flat).

## 5. OPEN QUESTIONS for the primary

1. The E_VB=0 battery as the NEW cmpanim baseline (replacing the
   E_VB=2-era traces) — a harnesses-repo + gates decision.
2. The cadence data's pipeline home: this PR ships the measured JSON
   (a stable artifact — the battery is deterministic); regenerating it
   needs the harness (the harnesses repo), not the decomp. Confirm the
   JSON-in-tree form (like `driver_semantics.json`) vs a battery-side
   build step.
3. The within-step variance (e.g. AMUSE2's 2/3/4/5 mix) — the mean per
   step is the model; a finer per-tick profile would need the engine's
   load state, which is not reproducible data. The mean is the honest
   bound.
