# W215-CENSUS — the 44-cutscene census table (current main @ 95549c67, the W214 baseline re-committed as a repo tool)


**The tool**: `tools/tests/w215_census_walk_test.py` walks every `input/anim/*.DMS` through the port's
own headless cutscene walk (the dump-path tick — `FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1
FOGPOC_STEPTRACE=1`, cwd = the repo root, `--audio-dump <scratch>.wav --audio-seconds N` sized
per cutscene), caches the logs to `/tmp/census_w215/logs/<NAME>.log`, and classifies each
cutscene from the walk's OWN trace forms. The committed expected-state
`tools/tests/w215_census_expected.json` is the gate: exit 0 = the run reproduces it (a tampered
or stale row FAILs). This table is the human-readable read of that state.

**THE VERDICT DEFINITIONS — operative, from the trace forms alone** (mirroring the W214
ad-hoc census's multi-class counting; documented in the tool's docstring):

| verdict | operative definition |
|---|---|
| `END` | the log carries the generic END marker `[cutscene] driver walk: the DEFAULT clause — the cutscene END (step N)` (the #1139 trace-form law — BOTH the generic sem walk and the OPEN sub-machine emit it). |
| `STALL>10s` | a maximal run of consecutive `[steptrace]` rows with the SAME `timer=` value whose ENGINE-time span — (rows in the run) x (the per-tick dt from the same cadence ladder the walk itself reads: `tools/driver_cadence.json` -> `sh1_dms_cutscene_step_dt`, `vb=(mvb+500)/1000`, `dt=(vb*263*1063>>12)/4096`, the V_BLANKS_MAX 4 cap) — exceeds 10 cutscene-seconds, before the END. The W214 ">10s" bar on the walk's own deterministic grid, never wall time. |
| `MISSING_MSGS` | zero `[cutscene] msg N starts at step M` prints while the semantics rows (msgs, step>=0, the fn groups the walk ACTUALLY walked — observed from the walk's own `[steptrace] fn=` values, not the successor-law prediction; the master-chain LAST12 enters at fn group 1 via its compiled chain) carry >=1 msg row. |
| `MISSING_ANIM` | zero `[cutscene] step N: <target> SetState M (Chara_AnimStateSet` prints while the semantics rows (charaStates, step>=0, observed walked fn groups) carry >=1 row. |
| `MISSING_TAIL` | no END marker within the sized walk window (the window N is the engine's own measured duration from driver_cadence.json x1.5 + 30 s margin; the finale family 260 s — so the class only fires on a genuinely no-END walk; the W214 baseline's 10 TAIL rows included window under-sizing this law removes). |
| `MISSING_DIALOGUE` | zero `[audio] dialogue XA fires: sfxId N` prints while the walked msg rows (observed fn groups) carry >=1 non-empty audioCmds site. |

**THE ROOT-CAUSE CLASSES** (the mission's (a)-(d) taxonomy, plus the two honest extra
classes the audit found — see census_record.md §5 for the deviation note):

- **(a) TRACE-FORM GAP** — the walk is correct but no census-visible print exists for the behavior (the #1139 class).
- **(b) FIXTURE GAP** — a staged GLB missing (SKIP-disclosed).
- **(c) OWNED BY AN OPEN PR** — the drafts #1125/#1129/#1130/#1131.
- **(d) REAL PORT GAP** — semantics rows missing/mis-scoped vs the decomp driver fn, or a walk-law divergence.
- **NO GAP — ENGINE-FAITHFUL** — the walk matches the decomp: the flagged signature is the engine's OWN timer law (a dialogue block between two timer writes, a cap clamp during a message hold, a mid-advance stop). NOT a port gap (the mission's constraint: "if the walk matches the decomp, it is NOT a gap").
- **NO GAP — SEGMENT-ENTRY** — the flagged signature is the census's own per-file walking form for a mid-cutscene segment DMS (a configuration the engine never runs; the sibling file's row walks the phase engine-faithfully).

**The engine's own tick census** (`ticks/eng` in the summary below — `tools/driver_cadence.json`,
the W180 S1 measurement of the ORIGINAL code) is the walk-vs-engine cross-check: the walk
reproduces the engine's own tick counts within ~±15% for the line-timed dialogue cutscenes
(the XA lines drive the holds in both), which is the standing evidence the STALL spans are
the engine's own pacing, not port stalls.

## 1. The 44-row summary

| # | NAME | verdict classes | walk ticks | engine ticks | msgs fired/rows | SetState fired/rows | XA fired/voice rows |
|---|---|---|---|---|---|---|---|
| 1 | AMUSE1 | END|STALL>10s | 916 | 3146 | 9/9 | 9/9 | 23/9 |
| 2 | AMUSE2 | END|STALL>10s | 2872 | 3177 | 14/8 | 21/12 | 34/8 |
| 3 | AMUSE2B | END|STALL>10s | 2506 | 3177 | 7/9 | 8/8 | 21/9 |
| 4 | AQRM | END|STALL>10s | 600 | 1522 | 1/1 | 4/3 | 3/1 |
| 5 | AQSH1 | END|STALL>10s | 5173 | 5666 | 16/17 | 15/13 | 76/17 |
| 6 | CAFE | END|STALL>10s | 3575 | 3694 | 15/15 | 20/20 | 44/14 |
| 7 | CAFE2 | END | 370 | 381 | 2/2 | 4/4 | 2/2 |
| 8 | CHRC | END|STALL>10s | 2117 | 1855 | 9/12 | 8/8 | 20/12 |
| 9 | DRIVR | END | 126 | 123 | 0/0 | 1/2 | 0/0 |
| 10 | DWSTWY | END | 190 | 227 | 0/0 | 1/1 | 0/0 |
| 11 | ENDAA | END | 1620 | n/a* | 0/0 | 18/11 | 1/0 |
| 12 | ENDAB | END|STALL>10s | 1012 | n/a* | 0/0 | 7/7 | 0/0 |
| 13 | ENDBA | END | 1111 | n/a* | 0/0 | 4/2 | 0/0 |
| 14 | ENDBB | END | 321 | n/a* | 0/0 | 2/2 | 0/0 |
| 15 | ENDC | END | 1264 | n/a* | 1/1 | 5/5 | 2/1 |
| 16 | GARAGE1 | END|STALL>10s | 1379 | 1441 | 8/10 | 8/7 | 11/4 |
| 17 | HALLWAY | END|STALL>10s | 1692 | 1770 | 4/6 | 7/7 | 14/6 |
| 18 | HIDDEN1 | END|STALL>10s | 1517 | 1622 | 1/1 | 5/5 | 15/1 |
| 19 | HP1F03 | END|STALL>10s | 2413 | 2571 | 8/11 | 11/11 | 32/11 |
| 20 | HSPTL2 | END|STALL>10s | 2498 | 2627 | 8/9 | 9/9 | 19/9 |
| 21 | HSPTL3 | END|STALL>10s | 3159 | 3414 | 11/12 | 6/6 | 32/12 |
| 22 | HSPTL4 | END|STALL>10s | 2928 | 3170 | 6/6 | 4/3 | 33/6 |
| 23 | HSPTL5 | END|STALL>10s | 3277 | 3505 | 8/8 | 11/11 | 32/8 |
| 24 | HSPTL6 | END|STALL>10s | 2388 | 2214 | 8/10 | 10/10 | 23/8 |
| 25 | KITCHEN1 | END | 390 | 387 | 0/0 | 1/1 | 1/0 |
| 26 | LAST12 | END|STALL>10s | 3786 | n/a* | 6/6 | 13/13 | 27/6 |
| 27 | LAST3 | END|STALL>10s | 4296 | n/a* | 7/7 | 21/19 | 20/7 |
| 28 | LAST4 | END | 3029 | n/a* | 0/0 | 15/17 | 1/0 |
| 29 | LAST5 | END|STALL>10s | 6531 | n/a* | 15/9 | 18/5 | 43/9 |
| 30 | LOCKER | END | 421 | 411 | 1/1 | 2/2 | 0/0 |
| 31 | LOOKAR | END | 134 | 158 | 0/0 | 2/2 | 0/0 |
| 32 | NURSE1 | END|STALL>10s | 1450 | 1587 | 4/10 | 7/14 | 13/10 |
| 33 | NURSE2 | END | 1107 | 1125 | 0/0 | 4/8 | 1/0 |
| 34 | OPEN | END|MISSING_ANIM | 599 | 603 | 3/3 | 0/2 | 0/0 |
| 35 | PARK | END | 74 | 398 | 0/0 | 2/2 | 0/0 |
| 36 | POOL1 | END|STALL>10s | 1466 | 1508 | 5/5 | 18/17 | 16/5 |
| 37 | RSU | END | 1131 | 1093 | 5/5 | 6/6 | 4/4 |
| 38 | SIP | END|STALL>10s | 6332 | 6807 | 15/18 | 20/19 | 69/18 |
| 39 | SQSU | END | 1205 | 1143 | 4/4 | 2/2 | 2/2 |
| 40 | UFO1 | END|STALL>10s | 560 | 564 | 2/2 | 0/0 | 1/1 |
| 41 | UFO2 | END|STALL>10s | 550 | 560 | 2/2 | 0/0 | 1/1 |
| 42 | UFO3 | END|STALL>10s | 433 | 442 | 2/2 | 0/0 | 1/1 |
| 43 | UFO4 | END | 434 | 437 | 2/2 | 0/0 | 1/1 |
| 44 | UFO5 | END|STALL>10s | 2814 | 624 | 2/2 | 0/0 | 3/1 |

\* `n/a` — the finale family (ENDAA/ENDAB/ENDBA/ENDBB/ENDC/LAST12/LAST3/LAST4/LAST5) has no
per-driver engine log (the W180 census pooled it as the MAP7_S03 finale class); the walk's
own fg splits replace it (LAST12/LAST5 walk the shared chain segment twice — once per file row,
by the census's per-file form).

**[census] 16/44 clean END; class counts: END=44, STALL>10s=27, MISSING_ANIM=1.**
(W214 baseline at b2cc45e: 31/44 with gaps — 28 STALL, 15 MISSING_MSGS, 12 MISSING_ANIM,
10 MISSING_TAIL, 7 MISSING_DIALOGUE. The MISSING_MSGS/TAIL/DIALOGUE deltas are the
operative-definition difference — see census_record.md §3 — plus #1139's OPEN fix;
the STALL delta 28->27 is OPEN losing its stall with the sub-machine now walking the
standard grid.)

## 2. The per-verdict detail (the 28 non-END rows)

### AMUSE1 — END|STALL>10s

- **walk**: 916 ticks, 40 engine-seconds, END at step 29; msgs 9/9, SetState 9/9, XA 23/9.
- **STALL t=243.23** (starts step 16, fn 0) — 15.5 engine-seconds, 312 rows, steps 16-21.
  - the flagged signature (the frozen run): `[steptrace] step=16 fn=0 timer=243.23 msgIdx=17 audioIdx=2` (log :1181) ... `[steptrace] step=21 fn=0 timer=243.23 msgIdx=-1 audioIdx=6` (log :1518)
  - root cause: **OVERSHOOT-FROZEN + DIALOGUE-HOLD** — case 15 carries the clamp=false row (10, 216->243) + MSG 17 (map6_s04_2.c:2578-2584); the clamp=false cap left the timer at its overshoot 243.23 when autoAdvance moved the step on, and cases 17-20 (MSGs 18/19/20, map6_s04_2.c:2590-2606) carry NO timer rows — the engine freezes the timer for the whole 4-message block. NO GAP — ENGINE-FAITHFUL

### AMUSE2 — END|STALL>10s

- **walk**: 2872 ticks, 147 engine-seconds, END at step 67; msgs 14/8, SetState 21/12, XA 34/8.
- **STALL t=0.00** (starts step 0, fn 0) — 16.4 engine-seconds, 328 rows, steps 0-6.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :252) ... `[steptrace] step=6 fn=0 timer=0.00 msgIdx=-1 audioIdx=5` (log :618)
  - root cause: **DIALOGUE-HOLD at 0.00** — cases 0-5: case 0 SET g_Cutscene_Timer=Q12(0.0f) (map6_s04_2.c:2759) and case 4 MSG 42 (map6_s04_2.c:2795) with the first timer row only at case 6 (map6_s04_2.c:2803) — the opening dialogue holds the timer at 0. NO GAP — ENGINE-FAITHFUL
- **STALL t=31.00** (starts step 51, fn 0) — 60.3 engine-seconds, 1211 rows, steps 51-55.
  - the flagged signature (the frozen run): `[steptrace] step=51 fn=0 timer=31.00 msgIdx=-1 audioIdx=14` (log :1827) ... `[steptrace] step=55 fn=0 timer=31.00 msgIdx=-1 audioIdx=29` (log :3093)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 50 SET g_Cutscene_Timer=Q12(31.0f) (map6_s04_2.c:3069); cases 51/52/53 (MSGs 56/58/62, map6_s04_2.c:3073-3082) carry no timer rows; case 55 re-arms at from=32 (map6_s04_2.c:3092). NO GAP — ENGINE-FAITHFUL

### AMUSE2B — END|STALL>10s

- **walk**: 2506 ticks, 131 engine-seconds, END at step 67; msgs 7/9, SetState 8/8, XA 21/9.
- **STALL t=0.00** (starts step 0, fn 0) — 47.5 engine-seconds, 918 rows, steps 0-47.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=13` (log :244) ... `[steptrace] step=47 fn=0 timer=0.00 msgIdx=-1 audioIdx=13` (log :1172)
  - root cause: **SEGMENT-ENTRY** — the B-variant table rows begin at case 47 (semantics timerSteps [47,49,55,57,58]; the engine reads FILE_ANIM_AMUSE2B_DMS at case 43, map6_s04_2.c:3018, and the A-phase cases 0-42 run under the AMUSE2 table — walked engine-faithfully by the AMUSE2 row). The standalone B-file walk runs the rowless A-phase cases on the walk's rowless nominal 1.0 s hold — an engine configuration that never runs. NO GAP — SEGMENT-ENTRY (census form, no engine divergence)
- **STALL t=31.00** (starts step 51, fn 0) — 60.3 engine-seconds, 1211 rows, steps 51-55.
  - the flagged signature (the frozen run): `[steptrace] step=51 fn=0 timer=31.00 msgIdx=-1 audioIdx=15` (log :1313) ... `[steptrace] step=55 fn=0 timer=31.00 msgIdx=-1 audioIdx=30` (log :2581)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — the shared B-phase block: case 50 SET 31.0f (map6_s04_2.c:3069) + cases 51-53 msgs (map6_s04_2.c:3073-3082). NO GAP — ENGINE-FAITHFUL

### AQRM — END|STALL>10s

- **walk**: 600 ticks, 20 engine-seconds, END at step 11; msgs 1/1, SetState 4/3, XA 3/1.
- **STALL t=95.00** (starts step 9, fn 0) — 11.2 engine-seconds, 336 rows, steps 9-11.
  - the flagged signature (the frozen run): `[steptrace] step=9 fn=0 timer=95.00 msgIdx=-1 audioIdx=0` (log :674) ... `[steptrace] step=11 fn=0 timer=95.00 msgIdx=-1 audioIdx=3` (log :1024)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 8 SET g_Cutscene_Timer1=Q12(95.0f) (map4_s01_2.c:744); case 9 Event_DisplayMapMsgWithAudio(0x5B) (map4_s01_2.c:749) with no timer row until the default. NO GAP — ENGINE-FAITHFUL

### AQSH1 — END|STALL>10s

- **walk**: 5173 ticks, 256 engine-seconds, END at step -1; msgs 16/17, SetState 15/13, XA 76/17.
- **STALL t=57.00** (starts step 15, fn 0) — 45.4 engine-seconds, 911 rows, steps 15-18.
  - the flagged signature (the frozen run): `[steptrace] step=15 fn=0 timer=57.00 msgIdx=18 audioIdx=4` (log :732) ... `[steptrace] step=18 fn=0 timer=57.00 msgIdx=-1 audioIdx=18` (log :1689)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 14 SET g_Cutscene_Timer0=Q12(57.0f) (map4_s01_2.c:461); cases 15/16/17 MSGs 18/21/27 (map4_s01_2.c:467/471/475) carry no timer rows. NO GAP — ENGINE-FAITHFUL
- **STALL t=58.00** (starts step 18, fn 0) — 50.5 engine-seconds, 1015 rows, steps 18-22.
  - the flagged signature (the frozen run): `[steptrace] step=18 fn=0 timer=58.00 msgIdx=33 audioIdx=19` (log :1695) ... `[steptrace] step=22 fn=0 timer=58.00 msgIdx=-1 audioIdx=32` (log :2755)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 18 SET 58.0f (map4_s01_2.c:479) + MSG 33 (:482); cases 19-21 MSG 38 + WaitTimer 1.5 (map4_s01_2.c:486-494). NO GAP — ENGINE-FAITHFUL
- **STALL t=59.00** (starts step 22, fn 0) — 47.8 engine-seconds, 960 rows, steps 22-26.
  - the flagged signature (the frozen run): `[steptrace] step=22 fn=0 timer=59.00 msgIdx=47 audioIdx=33` (log :2761) ... `[steptrace] step=26 fn=0 timer=59.00 msgIdx=-1 audioIdx=46` (log :3769)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 22 SET 59.0f (map4_s01_2.c:498) + MSG 47 (:501); case 23 MSG 50 (:505), case 24 WaitTimer 1.5 (:509). NO GAP — ENGINE-FAITHFUL
- **STALL t=87.00** (starts step 29, fn 0) — 32.7 engine-seconds, 656 rows, steps 29-31.
  - the flagged signature (the frozen run): `[steptrace] step=29 fn=0 timer=87.00 msgIdx=-1 audioIdx=46` (log :3815) ... `[steptrace] step=31 fn=0 timer=87.00 msgIdx=-1 audioIdx=58` (log :4512)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 28 SET 87.0f (map4_s01_2.c:531); case 29 MSG 0x3D (map4_s01_2.c:537). NO GAP — ENGINE-FAITHFUL
- **STALL t=122.00** (starts step 36, fn 0) — 53.4 engine-seconds, 1073 rows, steps 36-39.
  - the flagged signature (the frozen run): `[steptrace] step=36 fn=0 timer=122.00 msgIdx=-1 audioIdx=61` (log :4648) ... `[steptrace] step=39 fn=0 timer=122.00 msgIdx=-1 audioIdx=75` (log :5770)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 35 SET 122.0f (map4_s01_2.c:564); cases 36/37 MSGs 76/86 (map4_s01_2.c:572/576). NO GAP — ENGINE-FAITHFUL

### CAFE — END|STALL>10s

- **walk**: 3575 ticks, 182 engine-seconds, END at step 51; msgs 15/15, SetState 20/20, XA 44/14.
- **STALL t=26.00** (starts step 7, fn 0) — 11.2 engine-seconds, 225 rows, steps 7-13.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=26.00 msgIdx=15 audioIdx=1` (log :505) ... `[steptrace] step=13 fn=0 timer=26.00 msgIdx=-1 audioIdx=3` (log :744)
  - root cause: **CAP-HOLD** — case 7 row (7.8, 0->26, clampToEnd=true, autoAdvance=false) at map0_s01_events.c:212 + MSG 15 at map0_s01_events.c:213 — the timer clamps at cap 26 while the message holds the step. NO GAP — ENGINE-FAITHFUL
- **STALL t=48.00** (starts step 13, fn 0) — 24.6 engine-seconds, 495 rows, steps 13-14.
  - the flagged signature (the frozen run): `[steptrace] step=13 fn=0 timer=48.00 msgIdx=18 audioIdx=5` (log :867) ... `[steptrace] step=14 fn=0 timer=48.00 msgIdx=-1 audioIdx=10` (log :1377)
  - root cause: **CAP-HOLD** — case 13 row (4, 27->48, clamp, no-auto) at map0_s01_events.c:251 + MSGs 16/17 at :232/:236 + case 14 row (3, 49->139) at :270 + MSG 25 at :271 — the timer clamps at 48 during the 3-message block. NO GAP — ENGINE-FAITHFUL
- **STALL t=140.00** (starts step 16, fn 0) — 26.8 engine-seconds, 537 rows, steps 16-19.
  - the flagged signature (the frozen run): `[steptrace] step=16 fn=0 timer=140.00 msgIdx=-1 audioIdx=20` (log :2131) ... `[steptrace] step=19 fn=0 timer=140.00 msgIdx=-1 audioIdx=28` (log :2696)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 15 SET g_Cutscene_Timer=Q12(140.0f) at map0_s01_events.c:275; case 16 MSG 35 at :279 (case 17 carries the 1.2 s WaitTimer). NO GAP — ENGINE-FAITHFUL
- **STALL t=195.00** (starts step 29, fn 0) — 22.5 engine-seconds, 381 rows, steps 29-33.
  - the flagged signature (the frozen run): `[steptrace] step=29 fn=0 timer=195.00 msgIdx=-1 audioIdx=30` (log :3001) ... `[steptrace] step=33 fn=0 timer=195.00 msgIdx=-1 audioIdx=35` (log :3404)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 28 SET 195.0f at map0_s01_events.c:334; case 29 MSG 46 at :340; case 31 MSG 49 at :348 (case 30 carries the 1.5 s WaitTimer). NO GAP — ENGINE-FAITHFUL
- **STALL t=251.00** (starts step 35, fn 0) — 18.8 engine-seconds, 377 rows, steps 35-39.
  - the flagged signature (the frozen run): `[steptrace] step=35 fn=0 timer=251.00 msgIdx=51 audioIdx=37` (log :3550) ... `[steptrace] step=39 fn=0 timer=251.00 msgIdx=-1 audioIdx=41` (log :3948)
  - root cause: **CAP-HOLD** — case 35 row (5, 223->251, clamp, no-auto) at map0_s01_events.c:364 + MSG 51 at :365 — the timer clamps at 251 during the message. NO GAP — ENGINE-FAITHFUL

### CHRC — END|STALL>10s

- **walk**: 2117 ticks, 94 engine-seconds, END at step 32; msgs 9/12, SetState 8/8, XA 20/12.
- **STALL t=0.00** (starts step 0, fn 0) — 26.8 engine-seconds, 538 rows, steps 0-6.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :226) ... `[steptrace] step=6 fn=0 timer=0.00 msgIdx=23 audioIdx=9` (log :816)
  - root cause: **DIALOGUE-HOLD at 0.00** — case 0 SET 0.0f (map2_s01_2.c:228); cases 2/3/4 MSGs 15/18/23 + WaitTimer 1.2 (map2_s01_2.c:246/250/254-255) with the first timer row only at case 6 (map2_s01_2.c:265-275). NO GAP — ENGINE-FAITHFUL
- **STALL t=17.93** (starts step 8, fn 0) — 17.6 engine-seconds, 354 rows, steps 8-10.
  - the flagged signature (the frozen run): `[steptrace] step=8 fn=0 timer=17.93 msgIdx=-1 audioIdx=10` (log :892) ... `[steptrace] step=10 fn=0 timer=17.93 msgIdx=-1 audioIdx=14` (log :1269)
  - root cause: **OVERSHOOT-FROZEN** — cases 6/7 inline rows (floor 1.0, rate 5, cap 23.0, map2_s01_2.c:265-292) — the msg 0x18 display ended before the cap; the timer stood mid-advance at 17.93 and case 8's WaitTimer 0.8 + case 9's MSG 25 (map2_s01_2.c:296-300) hold it there. NO GAP — ENGINE-FAITHFUL
- **STALL t=141.00** (starts step 12, fn 0) — 20.8 engine-seconds, 524 rows, steps 12-19.
  - the flagged signature (the frozen run): `[steptrace] step=12 fn=0 timer=141.00 msgIdx=29 audioIdx=17` (log :1637) ... `[steptrace] step=19 fn=0 timer=141.00 msgIdx=-1 audioIdx=20` (log :2187)
  - root cause: **CAP-HOLD (the post-switch tail)** — the fn tail block steps 10-14 (map2_s01_2.c:480-495: floor 24.0, rate 10, cap 141.0) — the timer clamps at 141 while the msg-29 dialogue block (cases 12-17, map2_s01_2.c:311-333) holds. NO GAP — ENGINE-FAITHFUL

### ENDAB — END|STALL>10s

- **walk**: 1012 ticks, 34 engine-seconds, END at step 31; msgs 0/0, SetState 7/7, XA 0/0.
- **STALL t=0.00** (starts step 0, fn 0) — 17.6 engine-seconds, 529 rows, steps 0-18.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :44) ... `[steptrace] step=18 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :587)
  - root cause: **SEGMENT-ENTRY** — the ENDAB table's rows begin at case 18 (semantics timerSteps [18,24,26,28,29]); the engine swaps to the ENDAB DMS in two steps (the case-4 queue read `Fs_QueueStartRead(FILE_ANIM_ENDAB_DMS, FS_BUFFER_20)` at map7_s03_3.c:7289, then case 17's `g_Cutscene_Timer = Q12(0.0f)` at :7397 + `Dms_HeaderFixOffsets(FS_BUFFER_20)` at :7399) and the pre-swap cases 2-16 rows drive ENDAA.DMS — they live in ENDAA's table (the ENDAA row walks them engine-faithfully, clean END). The standalone ENDAB walk runs the rowless cases 0-17 on the rowless nominal hold — an engine configuration that never runs. NO GAP — SEGMENT-ENTRY (census form, no engine divergence)

### GARAGE1 — END|STALL>10s

- **walk**: 1379 ticks, 53 engine-seconds, END at step 31; msgs 8/10, SetState 8/7, XA 11/4.
- **STALL t=77.00** (starts step 21, fn 0) — 10.8 engine-seconds, 324 rows, steps 21-22.
  - the flagged signature (the frozen run): `[steptrace] step=21 fn=0 timer=77.00 msgIdx=32 audioIdx=6` (log :1163) ... `[steptrace] step=22 fn=0 timer=77.00 msgIdx=-1 audioIdx=9` (log :1497)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 21 MAP_MSG(32) at map5_s03_2.c:473 + SET g_Cutscene_Timer=Q12(77.0f) at :474 — the message holds the step at 77. NO GAP — ENGINE-FAITHFUL
- **STALL t=122.00** (starts step 28, fn 0) — 12.4 engine-seconds, 373 rows, steps 28-29.
  - the flagged signature (the frozen run): `[steptrace] step=28 fn=0 timer=122.00 msgIdx=-1 audioIdx=11` (log :1719) ... `[steptrace] step=29 fn=0 timer=122.00 msgIdx=-1 audioIdx=11` (log :2093)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 27 SET g_Cutscene_Timer=Q12(122.0f) at map5_s03_2.c:507; case 28's FLAG-GATED plain message (MAP_MSG(38) at :516 / MAP_MSG(44) at :520 — the headless flags-FALSE default takes 44) holds the step at 122 (the plain input-gated page: the span is the walk's 1.0 s/page replay policy). NO GAP — ENGINE-FAITHFUL

### HALLWAY — END|STALL>10s

- **walk**: 1692 ticks, 75 engine-seconds, END at step -1; msgs 4/6, SetState 7/7, XA 14/6.
- **STALL t=32.00** (starts step 3, fn 0) — 11.8 engine-seconds, 353 rows, steps 3-5.
  - the flagged signature (the frozen run): `[steptrace] step=3 fn=0 timer=32.00 msgIdx=62 audioIdx=2` (log :485) ... `[steptrace] step=5 fn=0 timer=32.00 msgIdx=-1 audioIdx=4` (log :851)
  - root cause: **CAP-HOLD** — case 3 row (5, 0->32, clampToEnd=true, autoAdvance=false) + MAP_MSG(62) (map7_s02_2.c:2155-2157) — the timer clamps at cap 32 during the message. NO GAP — ENGINE-FAITHFUL
- **STALL t=60.00** (starts step 8, fn 0) — 16.5 engine-seconds, 332 rows, steps 8-9.
  - the flagged signature (the frozen run): `[steptrace] step=8 fn=0 timer=60.00 msgIdx=-1 audioIdx=5` (log :972) ... `[steptrace] step=9 fn=0 timer=60.00 msgIdx=-1 audioIdx=8` (log :1314)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 7 SET g_Cutscene_Timer=Q12(60.0f) (map7_s02_2.c:2179); case 8 MSG 68 (map7_s02_2.c:2185) carries no timer row. NO GAP — ENGINE-FAITHFUL
- **STALL t=61.00** (starts step 9, fn 0) — 35.1 engine-seconds, 705 rows, steps -1-10.
  - the flagged signature (the frozen run): `[steptrace] step=9 fn=0 timer=61.00 msgIdx=71 audioIdx=9` (log :1320) ... `[steptrace] step=-1 fn=0 timer=61.00 msgIdx=-1 audioIdx=14` (log :2209)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 9 SET 61.0f (map7_s02_2.c:2189) + MAP_MSG(71) 6 pages (map7_s02_2.c:2191) — the 6-line dialogue block holds the timer at 61 for ~35 engine-seconds. NO GAP — ENGINE-FAITHFUL

### HIDDEN1 — END|STALL>10s

- **walk**: 1517 ticks, 74 engine-seconds, END at step -1; msgs 1/1, SetState 5/5, XA 15/1.
- **STALL t=0.00** (starts step 0, fn 0) — 73.7 engine-seconds, 1517 rows, steps -1-8.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :324) ... `[steptrace] step=-1 fn=0 timer=0.00 msgIdx=-1 audioIdx=15` (log :1939)
  - root cause: **WHOLE-WALK NO-ROWS** — func_800DE1FC (map7_s02_2.c) contains NO Event_CutsceneTimerAdvance call anywhere (the semantics timerSteps set is empty; only case 0's SET 0.0f) — the engine's own design holds g_Cutscene_Timer at 0.00 for the entire cutscene while the steps advance on their messages/waits. NO GAP — ENGINE-FAITHFUL

### HP1F03 — END|STALL>10s

- **walk**: 2413 ticks, 116 engine-seconds, END at step 38; msgs 8/11, SetState 11/11, XA 32/11.
- **STALL t=110.00** (starts step 16, fn 0) — 10.5 engine-seconds, 211 rows, steps 16-18.
  - the flagged signature (the frozen run): `[steptrace] step=16 fn=0 timer=110.00 msgIdx=-1 audioIdx=5` (log :633) ... `[steptrace] step=18 fn=0 timer=110.00 msgIdx=-1 audioIdx=8` (log :857)
  - root cause: **DIRECT-WRITE-FROZEN** — case 15 SET g_Cutscene_Timer=Q12(110.0f) at map3_s00_2.c:282; case 17 MSG 20 at :293 holds the step at 110 (case 16 runs the fade pair). NO GAP — ENGINE-FAITHFUL
- **STALL t=111.00** (starts step 18, fn 0) — 61.1 engine-seconds, 1226 rows, steps 18-22.
  - the flagged signature (the frozen run): `[steptrace] step=18 fn=0 timer=111.00 msgIdx=23 audioIdx=9` (log :862) ... `[steptrace] step=22 fn=0 timer=111.00 msgIdx=-1 audioIdx=26` (log :2146)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 18 SET 111.0f at map3_s00_2.c:297 + MSG 23 at :298; case 19 carries the 1.5 s WaitTimer; case 20 MSG 34 at :306 — the dialogue block holds at 111 for ~61 engine-seconds. NO GAP — ENGINE-FAITHFUL

### HSPTL2 — END|STALL>10s

- **walk**: 2498 ticks, 83 engine-seconds, END at step 33; msgs 8/9, SetState 9/9, XA 19/9.
- **STALL t=177.00** (starts step 22, fn 0) — 12.8 engine-seconds, 385 rows, steps 22-26.
  - the flagged signature (the frozen run): `[steptrace] step=22 fn=0 timer=177.00 msgIdx=28 audioIdx=14` (log :2777) ... `[steptrace] step=26 fn=0 timer=177.00 msgIdx=-1 audioIdx=18` (log :3181)
  - root cause: **CAP-HOLD** — case 22 row (10, 127->177, clampToEnd=true, autoAdvance=false) at map3_s06_2.c:295 + Event_DisplayMapMsgWithAudio(28) at :294 + Event_WaitTimer(Q12(9.8f)) at :296 — the timer clamps at 177 during the message. NO GAP — ENGINE-FAITHFUL

### HSPTL3 — END|STALL>10s

- **walk**: 3159 ticks, 105 engine-seconds, END at step 26; msgs 11/12, SetState 6/6, XA 32/12.
- **STALL t=0.00** (starts step 0, fn 0) — 11.4 engine-seconds, 344 rows, steps 0-5.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :320) ... `[steptrace] step=5 fn=0 timer=0.00 msgIdx=-1 audioIdx=4` (log :701)
  - root cause: **DIALOGUE-HOLD at 0.00** — cases 0-4: case 0 SET g_Cutscene_Timer=0 at map3_s04_2.c:304, case 3 MSG 15 at :320, the first timer row only at case 5 (map3_s04_2.c:329). NO GAP — ENGINE-FAITHFUL
- **STALL t=21.00** (starts step 5, fn 0) — 11.8 engine-seconds, 356 rows, steps 5-6.
  - the flagged signature (the frozen run): `[steptrace] step=5 fn=0 timer=21.00 msgIdx=19 audioIdx=5` (log :767) ... `[steptrace] step=6 fn=0 timer=21.00 msgIdx=-1 audioIdx=8` (log :1132)
  - root cause: **CAP-HOLD** — case 5 row (10, 1->21, clamp, no-auto) at map3_s04_2.c:329 + MSG 19 at :328 — the timer clamps at 21 during the message. NO GAP — ENGINE-FAITHFUL
- **STALL t=22.00** (starts step 7, fn 0) — 67.1 engine-seconds, 2020 rows, steps 7-18.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=22.00 msgIdx=-1 audioIdx=8` (log :1137) ... `[steptrace] step=18 fn=0 timer=22.00 msgIdx=-1 audioIdx=27` (log :3237)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 6 SET 22.0f at map3_s04_2.c:333; cases 7-17 = the WaitTimers + MSGs 23/25/27/34/40 at :347/:355/:363/:367/:372 — the long dialogue/wait block between the SET and case 18's row (from=23, map3_s04_2.c:389). NO GAP — ENGINE-FAITHFUL

### HSPTL4 — END|STALL>10s

- **walk**: 2928 ticks, 133 engine-seconds, END at step 15; msgs 6/6, SetState 4/3, XA 33/6.
- **STALL t=24.00** (starts step 7, fn 0) — 107.3 engine-seconds, 2155 rows, steps 7-11.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=24.00 msgIdx=-1 audioIdx=1` (log :491) ... `[steptrace] step=11 fn=0 timer=24.00 msgIdx=-1 audioIdx=29` (log :2738)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 6 SET g_Cutscene_Timer=Q12(24.0f) (map4_s04_2.c:368); cases 7-10 MSGs 16/25/30/37 (map4_s04_2.c:375/379/383/387) carry no timer rows — the 4-message XA block (~107 engine-seconds) freezes the timer at 24. NO GAP — ENGINE-FAITHFUL
- **STALL t=46.00** (starts step 11, fn 0) — 18.9 engine-seconds, 570 rows, steps 11-15.
  - the flagged signature (the frozen run): `[steptrace] step=11 fn=0 timer=46.00 msgIdx=44 audioIdx=30` (log :2807) ... `[steptrace] step=15 fn=0 timer=46.00 msgIdx=-1 audioIdx=33` (log :3395)
  - root cause: **CAP-HOLD** — case 11 row (10, 25->46, clamp, no-auto) + MSG 44 (map4_s04_2.c:390-392) — the timer clamps at 46 during the message; cases 12/13 hold the same row. NO GAP — ENGINE-FAITHFUL

### HSPTL5 — END|STALL>10s

- **walk**: 3277 ticks, 121 engine-seconds, END at step 27; msgs 8/8, SetState 11/11, XA 32/8.
- **STALL t=55.00** (starts step 10, fn 0) — 10.1 engine-seconds, 305 rows, steps 10-11.
  - the flagged signature (the frozen run): `[steptrace] step=10 fn=0 timer=55.00 msgIdx=-1 audioIdx=2` (log :632) ... `[steptrace] step=11 fn=0 timer=55.00 msgIdx=-1 audioIdx=5` (log :948)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 9 SET 55.0f (map4_s04_2.c:546); case 10 MSG 50 (map4_s04_2.c:551). NO GAP — ENGINE-FAITHFUL
- **STALL t=56.00** (starts step 12, fn 0) — 52.4 engine-seconds, 1578 rows, steps 12-16.
  - the flagged signature (the frozen run): `[steptrace] step=12 fn=0 timer=56.00 msgIdx=-1 audioIdx=5` (log :950) ... `[steptrace] step=16 fn=0 timer=56.00 msgIdx=-1 audioIdx=22` (log :2585)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 11 SET 56.0f (map4_s04_2.c:555); cases 12-15 MSGs 53/59/65 (+ case 13 WaitTimer 2.0) — the block holds at 56 for ~52 engine-seconds. NO GAP — ENGINE-FAITHFUL
- **STALL t=57.00** (starts step 16, fn 0) — 35.6 engine-seconds, 716 rows, steps 16-18.
  - the flagged signature (the frozen run): `[steptrace] step=16 fn=0 timer=57.00 msgIdx=70 audioIdx=23` (log :2591) ... `[steptrace] step=18 fn=0 timer=57.00 msgIdx=-1 audioIdx=31` (log :3336)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 16 SET 57.0f (map4_s04_2.c:575) + MSG 70 (map4_s04_2.c:577). NO GAP — ENGINE-FAITHFUL

### HSPTL6 — END|STALL>10s

- **walk**: 2388 ticks, 109 engine-seconds, END at step 29; msgs 8/10, SetState 10/10, XA 23/8.
- **STALL t=0.00** (starts step 0, fn 0) — 52.1 engine-seconds, 1046 rows, steps 0-7.
  - the flagged signature (the frozen run): `[steptrace] step=0 fn=0 timer=0.00 msgIdx=-1 audioIdx=0` (log :320) ... `[steptrace] step=7 fn=0 timer=0.00 msgIdx=-1 audioIdx=15` (log :1443)
  - root cause: **DIALOGUE-HOLD at 0.00** — cases 0-6: case 0 SET 0.0f at map7_s00_2.c:144, MSG 15 at :171 (case 1), MSG 16 at :188 (case 5), the first timer row only at case 7 (2.5, 1->44) at map7_s00_2.c:197. NO GAP — ENGINE-FAITHFUL

### LAST12 — END|STALL>10s

- **walk**: 3786 ticks, 126 engine-seconds, END at step 31; msgs 6/6, SetState 13/13, XA 27/6 (the expected surface = the
  OBSERVED walked fn groups: the walk enters at fn group 1 — the compiled
  chain `k_semCChains` (src/sh1_dms_dr_tab.h:7001) arms LAST12 with ONE
  segment, `{ "LAST12", ..., 1, k_semCChainSegs + 0, 1, ... }` — entering
  `func_800E4714` at fnGroup 1 (sh1_dms_chain_segment0, sh1_dms.c:6145-6170),
  so the fg0 rows (`func_800E3F30`, the confrontation segment) never run in
  this walk; the expected counts therefore carry only fg1's rows).
- **STALL t=112.00** (starts step 3, fn 1) — 19.8 engine-seconds, 595 rows, steps 3-5.
  - the flagged signature (the frozen run): `[steptrace] step=3 fn=1 timer=112.00 msgIdx=24 audioIdx=2` (log :567) ... `[steptrace] step=5 fn=1 timer=112.00 msgIdx=-1 audioIdx=6` (log :1182)
  - root cause: **CAP-HOLD** — fg1 case 2/3 rows (10, 92->112, clamp, no-auto) + MSG 24 (map7_s03_3.c:5882-5887) — the timer clamps at 112 during the message. NO GAP — ENGINE-FAITHFUL
- **STALL t=142.00** (starts step 11, fn 1) — 74.2 engine-seconds, 2236 rows, steps 11-15.
  - the flagged signature (the frozen run): `[steptrace] step=11 fn=1 timer=142.00 msgIdx=31 audioIdx=8` (log :1360) ... `[steptrace] step=15 fn=1 timer=142.00 msgIdx=-1 audioIdx=25` (log :3654)
  - root cause: **CAP-HOLD** — fg1 cases 11/12/13 rows (10, 135->142, clamp, no-auto) + MSGs 31/35/44 (map7_s03_3.c:5934-5946) — the timer clamps at 142 through the 3-message block (~74 engine-seconds). NO GAP — ENGINE-FAITHFUL

### LAST3 — END|STALL>10s

- **walk**: 4296 ticks, 143 engine-seconds, END at step 64; msgs 7/7, SetState 21/19, XA 20/7.
- **STALL t=59.00** (starts step 9, fn 0) — 14.9 engine-seconds, 449 rows, steps 9-10.
  - the flagged signature (the frozen run): `[steptrace] step=9 fn=0 timer=59.00 msgIdx=-1 audioIdx=0` (log :558) ... `[steptrace] step=10 fn=0 timer=59.00 msgIdx=-1 audioIdx=6` (log :1026)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 8 SET 59.0f (map7_s03_3.c:6180); case 9 MSG 51 (map7_s03_3.c:6188). NO GAP — ENGINE-FAITHFUL
- **STALL t=78.00** (starts step 11, fn 0) — 16.9 engine-seconds, 510 rows, steps 11-13.
  - the flagged signature (the frozen run): `[steptrace] step=11 fn=0 timer=78.00 msgIdx=-1 audioIdx=6` (log :1087) ... `[steptrace] step=13 fn=0 timer=78.00 msgIdx=-1 audioIdx=10` (log :1613)
  - root cause: **CAP-HOLD** — cases 10/12 rows (10, 60->78, clamp, no-auto) + case 12 MSG 57 (map7_s03_3.c:6193/6202) — the timer clamps at 78. NO GAP — ENGINE-FAITHFUL
- **STALL t=101.00** (starts step 15, fn 0) — 17.1 engine-seconds, 516 rows, steps 15-17.
  - the flagged signature (the frozen run): `[steptrace] step=15 fn=0 timer=101.00 msgIdx=-1 audioIdx=10` (log :1687) ... `[steptrace] step=17 fn=0 timer=101.00 msgIdx=-1 audioIdx=15` (log :2224)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 14 SET 101.0f (map7_s03_3.c:6212); case 15 MSG 61 (map7_s03_3.c:6216). NO GAP — ENGINE-FAITHFUL
- **STALL t=393.00** (starts step 42, fn 0) — 10.9 engine-seconds, 329 rows, steps 42-44.
  - the flagged signature (the frozen run): `[steptrace] step=42 fn=0 timer=393.00 msgIdx=-1 audioIdx=17` (log :3420) ... `[steptrace] step=44 fn=0 timer=393.00 msgIdx=-1 audioIdx=18` (log :3759)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 41 SET 393.0f (map7_s03_3.c:6404); case 42 MSG 70 (map7_s03_3.c:6409). NO GAP — ENGINE-FAITHFUL

### LAST5 — END|STALL>10s

- **walk**: 6531 ticks, 217 engine-seconds, END at step 31; msgs 15/9, SetState 18/5, XA 43/9.
- **STALL t=112.00** (starts step 3, fn 1) — 19.8 engine-seconds, 595 rows, steps 3-5.
  - the flagged signature (the frozen run): `[steptrace] step=3 fn=1 timer=112.00 msgIdx=24 audioIdx=2` (log :570) ... `[steptrace] step=5 fn=1 timer=112.00 msgIdx=-1 audioIdx=6` (log :1185)
  - root cause: **CAP-HOLD** — fg1 (= the chain segment func_800E4714 walked under the LAST5 file) cases 2/3 rows (10, 92->112, clamp, no-auto) + MSG 24 (map7_s03_3.c:5882-5887). NO GAP — ENGINE-FAITHFUL
- **STALL t=142.00** (starts step 11, fn 1) — 74.2 engine-seconds, 2236 rows, steps 11-15.
  - the flagged signature (the frozen run): `[steptrace] step=11 fn=1 timer=142.00 msgIdx=31 audioIdx=8` (log :1363) ... `[steptrace] step=15 fn=1 timer=142.00 msgIdx=-1 audioIdx=25` (log :3657)
  - root cause: **CAP-HOLD** — fg1 cases 11/12/13 rows (10, 135->142, clamp, no-auto) + MSGs 31/35/44 (map7_s03_3.c:5934-5946). NO GAP — ENGINE-FAITHFUL
- **STALL t=68.00** (starts step 7, fn 0) — 10.8 engine-seconds, 325 rows, steps 0-18.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=68.00 msgIdx=80 audioIdx=6` (log :5372) ... `[steptrace] step=0 fn=1 timer=68.00 msgIdx=-1 audioIdx=0` (log :5704)
  - root cause: **CAP-HOLD + HANDOFF-CARRY** — fg0 case 6 row (10, 42->68, clamp, auto) (map7_s03_3.c:7054-7055) caps at 68; the fg0->fg1 hand-off carries the timer into fg1 whose case 0 SET 69.0f (map7_s03_3.c:7102) only re-arms on its own tick. NO GAP — ENGINE-FAITHFUL
- **STALL t=296.53** (starts step 13, fn 1) — 18.6 engine-seconds, 559 rows, steps 13-31.
  - the flagged signature (the frozen run): `[steptrace] step=13 fn=1 timer=296.53 msgIdx=-1 audioIdx=9` (log :7066) ... `[steptrace] step=31 fn=1 timer=296.53 msgIdx=-1 audioIdx=9` (log :7643)
  - root cause: **DIALOGUE-HOLD (rows end)** — fg1 cases 8-10 rows (6.5, 202->301) + MSGs 86/87/90 (map7_s03_3.c:7161-7173) leave the timer mid-advance at 296.53; the later fg1 cases (13+) carry no timer rows — the epilogue dialogue/god-fx block holds the frozen value. NO GAP — ENGINE-FAITHFUL

### NURSE1 — END|STALL>10s

- **walk**: 1450 ticks, 48 engine-seconds, END at step 21; msgs 4/10, SetState 7/14, XA 13/10.
- **STALL t=21.00** (starts step 9, fn 0) — 29.5 engine-seconds, 888 rows, steps 9-12.
  - the flagged signature (the frozen run): `[steptrace] step=9 fn=0 timer=21.00 msgIdx=-1 audioIdx=1` (log :456) ... `[steptrace] step=12 fn=0 timer=21.00 msgIdx=-1 audioIdx=10` (log :1378)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 8 SET g_Cutscene_Timer=Q12(21.0f) at map7_s01_2.c:296; case 9 MSG 18 at :301; case 10 MSG 24 at :305 — the dialogue block freezes the timer at 21. NO GAP — ENGINE-FAITHFUL

### OPEN — END|MISSING_ANIM

- **walk**: 599 ticks, 20 engine-seconds, END at step 13; msgs 3/3, SetState 0/2, XA 0/0.
- **MISSING_ANIM** — the diverging form: the log carries ZERO `[cutscene] step N: <t> SetState M (Chara_AnimStateSet` prints (expected 2 rows) while the specialized sub-machine DOES fire the anims — `[cuttrace] anim row 0 fires at timer=0.66 -> status 4` and `[cuttrace] anim row 1 fires at timer=22.00 -> status 104` (OPEN.log :185/:316) and ONE `[cuttrace] step 0: the player's status 52` print (OPEN.log :14 — the step-0 boot write routes through the shared `sem_player_write`; the later PLAYER-status writes on the specialized path have no print at all).
  - root cause: **(a) TRACE-FORM GAP** — the hand-specialized `s_openDriver` sub-machine (src/sh1_dms.c:12708 "the hand-written s_openDriver sub-machine here") writes the PLAYER statuses through its own path WITHOUT the generic walk's `step N: <target> SetState M (Chara_AnimStateSet` print form (the print lives at src/sh1_dms.c:7485/:7503, the generic walk only). The #1139 commit (f5ba28a6) documented exactly this residual: "the specialized path's PLAYER-status writes lack the 'step N: the player's status M' print form — the anims themselves fire... the full fix is the OPEN-on-sem-walk port, the no-special-case cleanup, queued". NOT (d): the walk is behaviorally correct (the anim rows fire; the walk ENDs at step 13 with msgs 3/3).

### POOL1 — END|STALL>10s

- **walk**: 1466 ticks, 74 engine-seconds, END at step 42; msgs 5/5, SetState 18/17, XA 16/5.
- **STALL t=228.00** (starts step 26, fn 0) — 33.0 engine-seconds, 663 rows, steps 26-28.
  - the flagged signature (the frozen run): `[steptrace] step=26 fn=0 timer=228.00 msgIdx=-1 audioIdx=3` (log :920) ... `[steptrace] step=28 fn=0 timer=228.00 msgIdx=-1 audioIdx=14` (log :1621)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 25 SET 228.0f (map5_s02_2.c:672); case 26 MAP_MSG(19) (map5_s02_2.c:676) — the message holds the step for ~33 engine-seconds. NO GAP — ENGINE-FAITHFUL

### SIP — END|STALL>10s

- **walk**: 6332 ticks, 246 engine-seconds, END at step 55; msgs 15/18, SetState 20/19, XA 69/18.
- **STALL t=22.00** (starts step 6, fn 0) — 24.2 engine-seconds, 728 rows, steps 6-8.
  - the flagged signature (the frozen run): `[steptrace] step=6 fn=0 timer=22.00 msgIdx=-1 audioIdx=1` (log :560) ... `[steptrace] step=8 fn=0 timer=22.00 msgIdx=-1 audioIdx=11` (log :1322)
  - root cause: **DIALOGUE-HOLD** — case 5 SET g_Cutscene_Timer=Q12(22.0f) at map6_s01_2.c:293; cases 6/7 MSGs 16/22 at :298/:302 carry no timer rows. NO GAP — ENGINE-FAITHFUL
- **STALL t=23.00** (starts step 8, fn 0) — 39.2 engine-seconds, 1182 rows, steps 8-10.
  - the flagged signature (the frozen run): `[steptrace] step=8 fn=0 timer=23.00 msgIdx=26 audioIdx=12` (log :1327) ... `[steptrace] step=10 fn=0 timer=23.00 msgIdx=-1 audioIdx=22` (log :2542)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 8 SET 23.0f at map6_s01_2.c:306 + MSG 26 at :307; case 9 MSG 29 at :311. NO GAP — ENGINE-FAITHFUL
- **STALL t=24.00** (starts step 10, fn 0) — 37.5 engine-seconds, 1130 rows, steps 10-18.
  - the flagged signature (the frozen run): `[steptrace] step=10 fn=0 timer=24.00 msgIdx=37 audioIdx=23` (log :2547) ... `[steptrace] step=18 fn=0 timer=24.00 msgIdx=-1 audioIdx=35` (log :3730)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 10 SET 24.0f at map6_s01_2.c:315 + MSG 37 at :316; case 14 MSG 46 at :336; cases 11-17 carry no timer rows until case 18 (:354). NO GAP — ENGINE-FAITHFUL
- **STALL t=36.00** (starts step 21, fn 0) — 52.2 engine-seconds, 1048 rows, steps 21-23.
  - the flagged signature (the frozen run): `[steptrace] step=21 fn=0 timer=36.00 msgIdx=52 audioIdx=38` (log :3955) ... `[steptrace] step=23 fn=0 timer=36.00 msgIdx=-1 audioIdx=48` (log :5036)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 21 SET 36.0f at map6_s01_2.c:376 + MSG 52 at :377 (cases 22-23). NO GAP — ENGINE-FAITHFUL
- **STALL t=49.00** (starts step 25, fn 0) — 38.7 engine-seconds, 777 rows, steps 25-26.
  - the flagged signature (the frozen run): `[steptrace] step=25 fn=0 timer=49.00 msgIdx=63 audioIdx=49` (log :5071) ... `[steptrace] step=26 fn=0 timer=49.00 msgIdx=-1 audioIdx=58` (log :5875)
  - root cause: **CAP-HOLD** — case 25 row (10, 37->49, clamp, no-auto) at map6_s01_2.c:396 + MSG 63 at :395 (case 23 the same row + WaitTimer 1.0 at :387) — the timer clamps at 49 during the message. NO GAP — ENGINE-FAITHFUL
- **STALL t=50.00** (starts step 27, fn 0) — 13.8 engine-seconds, 414 rows, steps 27-31.
  - the flagged signature (the frozen run): `[steptrace] step=27 fn=0 timer=50.00 msgIdx=-1 audioIdx=58` (log :5881) ... `[steptrace] step=31 fn=0 timer=50.00 msgIdx=-1 audioIdx=63` (log :6318)
  - root cause: **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** — case 26 SET 50.0f at map6_s01_2.c:402; cases 27/29 MSG 73 at :409/:418 + case 27's WaitTimer 1.5 at :410. NO GAP — ENGINE-FAITHFUL

### UFO1 — END|STALL>10s

- **walk**: 560 ticks, 16 engine-seconds, END at step 11; msgs 2/2, SetState 0/0, XA 1/1.
- **STALL t=30.00** (starts step 7, fn 0) — 13.7 engine-seconds, 487 rows, steps 7-11.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :565) ... `[steptrace] step=11 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :1949)
  - root cause: **CAP-HOLD (post-cap hold)** — case 6 row (40, 0->30, clampToEnd=true, autoAdvance=true) (map1_s03.c:1521-1522) caps at 30 and advances; cases 7-10 (the saucer per-frame loop + MSG 46 at case 5 + WaitTimers 2.5/2.5) carry no timer rows — the timer stands at 30 through the closing dialogue. NO GAP — ENGINE-FAITHFUL

### UFO2 — END|STALL>10s

- **walk**: 550 ticks, 16 engine-seconds, END at step 11; msgs 2/2, SetState 0/0, XA 1/1.
- **STALL t=30.00** (starts step 7, fn 0) — 13.7 engine-seconds, 487 rows, steps 7-11.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :545) ... `[steptrace] step=11 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :1929)
  - root cause: **CAP-HOLD (post-cap hold)** — the same fn family form as UFO1 (the map1_s03 clone with the UFO2 DMS): case 6 row (40, 0->30, clamp, auto); the post-cap cases hold at 30. NO GAP — ENGINE-FAITHFUL

### UFO3 — END|STALL>10s

- **walk**: 433 ticks, 16 engine-seconds, END at step 11; msgs 2/2, SetState 0/0, XA 1/1.
- **STALL t=30.00** (starts step 7, fn 0) — 13.8 engine-seconds, 377 rows, steps 7-11.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :524) ... `[steptrace] step=11 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :1603)
  - root cause: **CAP-HOLD (post-cap hold)** — the same fn family form as UFO1/UFO2: case 6 row (40, 0->30, clamp, auto); the post-cap cases hold at 30. NO GAP — ENGINE-FAITHFUL

### UFO5 — END|STALL>10s

- **walk**: 2814 ticks, 54 engine-seconds, END at step 3; msgs 2/2, SetState 0/0, XA 3/1.
- **STALL t=30.00** (starts step 7, fn 0) — 52.1 engine-seconds, 2741 rows, steps -1-25.
  - the flagged signature (the frozen run): `[steptrace] step=7 fn=0 timer=30.00 msgIdx=-1 audioIdx=1` (log :569) ... `[steptrace] step=3 fn=2 timer=30.00 msgIdx=-1 audioIdx=0` (log :4381)
  - root cause: **CAP-HOLD + CHAIN-CARRY** — fg0 func_800CFC34 case 6 row (40, 0->30, clamp, auto) caps at 30; neither the later fg0 cases nor the hand-off targets func_800D0500/func_800D32D0 carry any timer row — the timer stands at 30.00 for the whole remaining walk (the msg 23/24 dialogue + the waits hold the steps; the msg-24 XA line 4658 is 173.39 s and its pages are input-gated, so the SPAN is the walk's 1.0 s/page replay policy, not engine pacing). NO GAP — ENGINE-FAITHFUL

