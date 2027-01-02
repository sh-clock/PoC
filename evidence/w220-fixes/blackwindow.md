# w234-blackwindow — the LAST5 god-birth black window (t≈150.4-188.7): FIXED

## PR body

### The complaint
The LAST5 god-birth finale renders nothing — a pure-black window over the
whole fn1 storm (case 6, timer 145-201 @ rate 12) where the god is born.

### The measurement (main @ origin/main, `--glb glbs_all/ER03FD.glb
--cutscene LAST5 --shot t=N`, fixed-cam boots; CUTTRACE+STEPTRACE ticks):

| t | main render | after this fix |
|---|---|---|
| 155,160,165,170,175,185,187 | mean=0.0 max=0 (PURE BLACK) | render (see stats below) |
| 190,195,200,220,240 | render (~30.4/255) | render (~30.3/255; the frozen END frame — see the edge note) |

The true black window on main was **t≈150.4-188.7 (~38 s)** — wider than
the previously-reported t=160-185 (t=155 was inside it too).

The CUTTRACE timeline on main (ticks counted off `[steptrace]`):
- LAST5 fn0 case-7 `Event_ScreenFadeCmd(Auto, true, 0, Q12(0), false)`
  fires the black fade-OUT at **t=150.40**, completes t=150.80 (the (d)
  live-state poll — correct, matches the engine's Wait leg);
- the fg0→fg1 chain-seg hand-off at **t=151.33** fires the Dahlia hide +
  the charaArm rows — and **NO fade rows**;
- fn1 walks the whole god-birth storm **under the held FadeOutComplete
  black tile**;
- fn1 case-12's own fade-OUT fires at t=188.63; the walk END follows at
  t=188.70; the post-END edge stops drawing the fade tile (t=190+ render
  on main already, unchanged by this fix).

### The root cause (verified against the decomp)
`sem_chain_default_fades` (src/sh1_dms.c, def. with the full W222b law
comment) — the MASTER's own default-clause fade rows
`Event_ScreenFadeCmd(ScreenFadeCmd_Start, false, 0, Q12(0), false)`
(map7_s03_3.c:5510, the BLACK FADE-IN that clears the ending fn's own
fade-OUT) + `(Start, false, 2, ...)` (:5511, the border retract) — was
called ONLY on the NON-chain fn-group concat path. Under LAST5's chain
walk that path is dead code: the fg0→fg1 boundary routes through the
CHAIN-SEGMENT hand-off (the `if (p->semChain)` block), which never called
it. So the master's fade-IN never fired.

The engine's true boundary law (verbatim, map7_s03_3.c):
- fn0's `default:` (func_800E70F0 :7064-7070): `g_SysWork.sysStateSteps[0]
  = 0; D_800F4805++;` (+ the Dahlia hide :7066) — the bump 3→4;
- the MASTER func_800E3390's switch (:5268) has NO case 4 — the tick
  falls straight into the master's `default:` clause (:5493-5522), whose
  body fires the :5510 BLACK FADE-IN + :5511 border retract before the
  next fn arms (func_800E3D18's event — the fn1 walk);
- so the ENGINE blacks only the fade-out (~1/3 s at the timestep-0
  fallback) + the fade-in (~1/3 s) around the boundary — the god-birth
  storm RENDERS.

The port's (c)/(d) machinery already reproduces fn0 case-7's Auto→Start
fire + Wait-hold + completion advance (measured: fire t=150.40, complete
t=150.80 — the steps[2] twin is NOT needed for this window; the only gap
was the missing master-default fade-IN at the boundary).

### The fix (the lost W226 call-site move, restored)
One call added in the chain-seg hand-off (src/sh1_dms.c, after the
charaArm rows, before `p->semSeg++`): `sem_chain_default_fades(p);` —
the port's model of the engine's master-default boundary. The function's
OWN master-state gate (the current fn is a chain seg AND the next fn
group is the FOLLOWING seg of the SAME driver) restricts the fire to
exactly the LAST5 fg0→fg1 class: the LAST segment's END (at+1 >= nSegs)
and the LAST12 fn1→fn0 master-case hops (no master default between —
the engine's case 1→2→3 chain) never fire it, and the walk's END stack
is untouched.

### The tests
Render battery (fixed build vs control=main):
- t=160: 0.0/0 → 145.5/255 (mid fade-in bright scene); t=165: 61.1/255;
  t=170: 35.2/255; t=175: 29.2/255; t=185: 33.1/248 — the god-birth
  storm RENDERS (was max=0 at every one of these on main).
- The trace proof: `[cutscene] the fn boundary: Event_ScreenFadeCmd(Start,
  false, 0, ...)` + `(Start, false, 2, ...)` — the MASTER's own
  default-clause fade rows — now fire at the fg0→fg1 boundary (t≈151.33,
  completing ≈0.33 s later per the timestep-0 fallback law).
- The remaining black is engine-true: t≈150.4-151.7 (the fade-out +
  fade-in pair the engine itself runs at this boundary) and t≥188.63
  (fn1 case-12's own ending fade-OUT — the engine's farewell black).
- t=190-240: the frozen END frame. Identical scene, but ~2 rows of
  vertical camera settle differ (46% of pixels by ≤16 mean row delta,
  max 222 at high-contrast edges): main retracts the letterbox at its
  walk END (t=188.70) and its frozen frame catches the retract's zoom
  mid-settle; this fix retracts at the engine's own boundary time
  (t≈151.3, :5511) so the freeze is fully settled — the ENGINE's own
  state. The final settled letterbox state is identical.
- Gates (fix binary vs the control=main binary, identical invocations):
  cutscene_mode, w197_last5_chain, mapmsg_xa_hold, bgm_crossfade — PASS
  on BOTH. w217_skipgate — FAIL on BOTH, identically: the harness itself
  does not compile (`sh_f2i_sat` used but never defined under the
  harness's partial-compile of sh1_billboard.c, w217_skipgate_harness.c
  include line 37) — a pre-existing environment failure, never reaching
  the walk. w215_census --sample — FAIL on BOTH with the IDENTICAL
  message ("the table is stale or tampered (7 mismatch(es))") —
  pre-existing on the control, unchanged by this fix (the class counts
  the brief asks for ride the walk's END census, identical here).

### The verdict
FIXED. The god-birth window renders (t=160-185 all max>0); the only
remaining black is the engine's own boundary pair (~1.3 s) and the
engine's own farewell fade-out (t≥188.63). No gate regressions.
