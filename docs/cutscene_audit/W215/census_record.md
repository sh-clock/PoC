# W215-CENSUS — the record (agent W215-CENSUS, task 1 of the W215 sequential fleet)

Branch `w215-census` from origin/main @ 95549c67 (v33.387). **A mapping branch: NO engine
behavior change** — `src/*.c`, `gen_driver_semantics.py`, `gen_cutscene_drivers.py` untouched;
the deliverables are the repo tool + the committed expected-state + this audit.

## 1. The mission and the method

The W214 primary ran the all-cutscene census from an AD-HOC `/tmp/census_w214` runner (wiped
at the session close; the W214 record's own next-queue item 1 asked for exactly this work).
This session re-committed the census as a repo tool:

- **`tools/tests/w215_census_walk_test.py`** — walks all 44 `input/anim/*.DMS` through the
  port's own headless cutscene walk, caches the logs to `/tmp/census_w215/logs/<NAME>.log`,
  classifies every cutscene from the walk's OWN trace forms, prints the table + the summary
  count, and gates against the committed expected-state.
- **`tools/tests/w215_census_expected.json`** — the 44 rows from THIS branch; the gate
  (exit 0) verifies a run reproduces it.

**The walk form** (the coordinator's smoke-verified form + one documented extension):
`FOGPOC_CUTTRACE=1 FOGPOC_VERBOSE=1 FOGPOC_STEPTRACE=1 stdbuf -o0 -e0 ./fog_poc --cutscene
input/anim/<NAME>.DMS --no-hud --audio-dump <scratch>.wav --audio-seconds N`, cwd = the
worktree root. `FOGPOC_STEPTRACE` is the tool's one extension of the coordinator's
CUTTRACE+VERBOSE form: the generic semantics walk's per-tick grid IS the `[steptrace]
step= fn= timer=` row (sh1_dms.c:11022, the W128-C first-field form the E2E gates parse),
and the STALL verdict needs it (the OPEN sub-machine keeps its own `[cuttrace] t=` row;
both walks print the steptrace form). The wav is scratch (unlinked after the walk); the log
is the material. The window N is sized from the ENGINE's own measured duration
(`tools/driver_cadence.json` ticks x the ladder dt, x1.5 + 30 s margin, capped 300; the
finale family without a per-driver engine log walks the fixed 260).

**Verdict definitions**: operative, from the trace forms alone — documented in the tool's
docstring AND the table header (`docs/cutscene_audit/W215/census_table.md`); never wall time.

## 2. Build and environment

- `make -j4` at the branch: **zero warnings** (the log carries only the final link line —
  the tree was current; the branch touches no C file).
- The 44 DMS git-tracked at `input/anim/`, the 39-GLB chara corpus staged at
  `glbs_chara/` (git-ignored, never committed), the boot GLBs at the repo root —
  all verified present before the walks.
- Decompile ground truth: `/home/z/my-project/repos/silent-hill-decomp` @ ae9ba34f3,
  read live for every root-cause verdict below (25+ lines of context per driver fn).

## 3. The 44-row summary

```
[census] 16/44 clean END; class counts: END=44, STALL>10s=27, MISSING_ANIM=1
```

Every one of the 44 walks reaches the generic END marker (the #1139 law); 16 rows are
clean `END`; 27 rows carry `STALL>10s`; OPEN carries `MISSING_ANIM`. No `MISSING_MSGS`,
`MISSING_TAIL`, or `MISSING_DIALOGUE` fires.

**W214 baseline at b2cc45e** (the ad-hoc runner, now wiped): 31/44 with gaps — 28 STALL,
15 MISSING_MSGS, 12 MISSING_ANIM, 10 MISSING_TAIL, 7 MISSING_DIALOGUE. The deltas:

- **MISSING_ANIM 12 -> 1**: #1139 (f5ba28a6) fixed the trace-form class for the generic
  walks; the specialized OPEN sub-machine keeps the one residual (see §4a).
- **MISSING_MSGS 15 -> 0, MISSING_DIALOGUE 7 -> 0, MISSING_TAIL 10 -> 0**: the W214
  ad-hoc runner's definitions are unavailable (wiped); this tool's operative definitions
  are (i) zero msg-start prints vs >=1 walked msg row, (ii) zero XA fires vs >=1 walked
  voice row, (iii) no END within the sized window (the x1.5+30 sizing law removes the
  window-under-sizing artifact class). Under these definitions the classes do not fire:
  every walked msg row's family fires at least once, every voice row's family fires at
  least one XA line, and every walk ENDs within its window. The per-row "fired/rows"
  counts live in the table's summary; EVERY under-fire row was re-audited live against
  the decomp in the third-launch accuracy pass, and the full inventory is exactly:
  (i) **re-display rows** — the engine's own idiom of a twin case re-arming the SAME
  MAP_MSG one step later while it is still active (Event_DisplayMapMsgWithAudio on an
  active message is idempotent): HALLWAY steps 1/3 (msg 62, map7_s02_2.c:2147/:2156),
  AMUSE2 step 9 (msg 47, map6_s04_2.c:2807/:2820), AMUSE2B steps 49/57 (msgs 54/71,
  map6_s04_2.c:3060/:3100), AQSH1 step 15 (msg 18, map4_s01_2.c:467), CHRC steps 6/15/17
  (msgs 23/15/15, map2_s01_2.c:263/:327/:333), HSPTL2 step 24 (msg 28, map3_s06_2.c:304),
  HSPTL3 step 22 (msg 45, map3_s04_2.c:403/:414), HSPTL6 steps 14/19 (msgs 35/37,
  map7_s00_2.c:230/:259), HP1F03 steps 7/9/13 (msgs 15/15/17, map3_s00_2.c:219/:233/:268),
  SIP steps 25/29/41 (msgs 63/73/79, map6_s01_2.c:395/:418/:484), NURSE1 step 6 (msg 17,
  map7_s01_2.c:284); (ii) **skip-path-only rows** — the headless flags-FALSE default
  skips the case entirely: GARAGE1 step 7 ("Skip next step if event flag not set",
  map5_s03_2.c:378-380) and LAST4's SetState steps 34/36 (the EventFlag_449 branch's
  else `SysWork_StateStepSet(0, 38)`, map7_s03_3.c:6834-6852); (iii) **twin-fn rows** —
  NURSE1's func_800DA248 rows (5 msgs + 7 charaStates, map7_s02_2.c:410/:420/:435/:439/:447):
  the generator folds the map7_s02 twin fn's rows into fnGroup 0 beside the walked
  map7_s01_2.c:func_800D725C rows — the walk only walks the fnGroups' own fn; (iv) OPEN's
  SetState steps 3/5 — the (a) class below. The LAST12 fg0 rows (func_800E3F30) no
  longer count as expected at all: the third-launch fix derives the walked fn groups
  from the walk's OWN trace (§7b, the observed-fn-group law).

## 4. The root-cause census (the (a)/(b)/(c)/(d) counts)

Per the mission's taxonomy, PLUS the two honest extra classes the audit found (the
deviation note is §5):

| class | count | the rows |
|---|---|---|
| (a) TRACE-FORM GAP | **1** | OPEN `MISSING_ANIM` |
| (b) FIXTURE GAP (verdict-affecting) | **0** | — |
| (c) OWNED BY AN OPEN PR | **0** | — |
| (d) REAL PORT GAP | **0** | — |
| NO GAP — engine-faithful (extra class) | **26 rows / 58 stalls** | every STALL row except ENDAB (AMUSE2B's t=0 is segment-entry, its t=31 is engine-faithful) |
| NO GAP — segment-entry (extra class) | **2 rows / 2 stalls** | AMUSE2B `t=0.00` (47.5 s), ENDAB `t=0.00` (17.6 s) |

**(a) OPEN MISSING_ANIM** — the walk ENDs at step 13 with msgs 3/3, but the log carries
zero `[cutscene] step N: <target> SetState M (Chara_AnimStateSet` prints (2 rows expected)
while the specialized sub-machine DOES fire the anims: `[cuttrace] anim row 0 fires at
timer=0.66 -> status 4`, `anim row 1 fires at timer=22.00 -> status 104` (OPEN.log :185/:316)
+ ONE `[cuttrace] step 0: the player's status 52` print (OPEN.log :14 — the step-0 boot
write routes through the shared sem_player_write, sh1_dms.c:7054; the later
PLAYER-status writes on the specialized path print nothing). The hand-specialized `s_openDriver`
sub-machine writes the PLAYER statuses through its own path without the generic walk's
SetState print (the print lives at src/sh1_dms.c:7485/:7503, generic walk only; the
sub-machine's own comment block at sh1_dms.c:12708 documents the specialization). The #1139
commit message documented exactly this residual; the full fix is the queued
OPEN-on-sem-walk port (the no-special-case cleanup) — NOT this mapping branch.

**(b)** — three staged-corpus gaps, ALL verdict-neutral (each affected row is a clean
`END`): `glbs_chara/ADOO.glb` (NURSE2.log :23 "actor ADOO: no staged chara GLB — skipped"),
`glbs_chara/ENEM.glb` (KITCHEN1.log :23), `glbs_chara/BABY.glb` (LAST4.log :24). Also
disclosed: `BASE.VAB` unstaged in all 44 walks (the retained-ambient-bank fallback — the
sandbox fixture state, not a GLB) and the BGM crossfade payloads not staged (trace-only
fires in NURSE1/UFO5 et al.). None changes a verdict; all are SKIP-disclosed in the logs.

**(c)** — the four open drafts verified (fetched refs, subjects): #1125 "the env var must
win LAZILY", #1129 "the handMin advance's local continue bypasses the W152 falls/break law",
#1130 "the crossfade hold is a 4-TICK law", #1131 "the player timer boots NO_VALUE". None
of the census verdicts' root causes (the msg-hold timer laws, the specialized-sub-machine
print form) lives in those laws. Count 0.

**(d)** — none. Every candidate was re-verified live against the decomp driver fn before
any verdict: the STALL signatures decompose into the engine's OWN timer laws —
(i) **CAP-HOLD** (a row clamps at its cap with `clampToEnd=true, autoAdvance=false` while
the message holds the step: HALLWAY case 3 map7_s02_2.c:2157, CAFE case 7 map0_s01_events.c:212,
SIP case 25 map6_s01_2.c:396, LAST12/LAST5 fn1 cases 2/3 map7_s03_3.c:5882-5887, ...);
(ii) **DIRECT-WRITE-FROZEN + DIALOGUE-HOLD** (a case writes `g_Cutscene_Timer = Q12(n)`
directly and the following message/wait cases carry no timer row: AMUSE2 case 50
map6_s04_2.c:3069 + cases 51-53 :3073-3082, AQSH1 cases 14/18/22/28/35
map4_s01_2.c:461/:479/:498/:531/:564, HSPTL4 case 6 map4_s04_2.c:368 + cases 7-10
:375-:387, ...); (iii) **OVERSHOOT-FROZEN** (a `clampToEnd=false` row leaves the timer
past its cap when the step advances: AMUSE1 case 15 map6_s04_2.c:2579, CHRC cases 6/7
map2_s01_2.c:265-292); (iv) **the post-switch tail cap** (CHRC's steps 10-14 tail block
map2_s01_2.c:480-495); (v) **the whole-walk no-rows form** (HIDDEN1's func_800DE1FC
contains no Event_CutsceneTimerAdvance anywhere). The engine's own tick census
(driver_cadence.json, the W180 S1 measurement of the ORIGINAL code) corroborates: the
walk reproduces the engine's tick counts within ~±15% on the line-timed dialogue
cutscenes (HALLWAY 1692/1770, CAFE 3575/3694, SIP 6332/6807, HSPTL3 3159/3414...).

## 5. The taxonomy deviation note (why the extra classes)

The mission asked for every non-END verdict classified EXACTLY one of (a)-(d). The audit
found that would force false positives: 58 of the 60 stalls are the engine's own timer
law, verified line-by-line against the decomp — the mission's own hard constraint ("NO
false positives... if the walk matches the decomp, it is NOT a gap") takes precedence
(the W208 HALLWAY refuted-premise precedent: a refuted owner premise is a valid
deliverable). The two segment-entry stalls are the census's own per-file walking form
(AMUSE2B.DMS is a mid-cutscene segment read at map6_s04_2.c:3018, walked standalone from
case 0 under the B-variant table whose rows begin at case 47; ENDAB.DMS's buffer is fixed
at map7_s03_3.c:7399 (Dms_HeaderFixOffsets(FS_BUFFER_20), the queue read :7289) with the
pre-swap rows living in ENDAA's table — the sibling
rows AMUSE2/ENDAA walk those phases engine-faithfully, both clean END). The honest
label is "NO GAP", not a shoehorned (d).

## 6. THE HONEST REMAINS

1. **A walk-to-END is NOT visual accuracy.** The census gates the walk's step machine,
   its message/XA fires, and its timer law — nothing about the RENDER. The glass break,
   the SFX positions, the fog, the CLUT pipeline, the weather are not covered here.
2. **The input-gated page pacing is the walk's replay policy, not engine pacing.** The
   walk takes the engine's skip input every 1.0 s on ~J-less pages (the W103-A/W200-F1
   never-stall law). The STALL spans on such pages (AMUSE1's whole run — 916 walk ticks
   vs the W180 harness's 3146; UFO5's 173.39 s msg-24 monologue line 4658 advanced in
   ~52 s; GARAGE1's plain MAP_MSG(44) at map5_s03_2.c:520) are policy, and the W180
   harness's own input policy is likewise a measurement choice — the tick table's
   ±15% agreement holds for the line-timed pages, not these.
3. **The segment-entry rows walk configurations the engine never runs** (AMUSE2B
   cases 0-46 on the rowless nominal hold, ENDAB cases 0-17) — the per-file census form.
   The engine data defines no better standalone form for a mid-cutscene segment DMS.
4. **The census walks each file from case 0**: PARK's 4 event-dispatched fns (the
   never-auto-follow law, sh1_dms.c:11055-11063) walk fn0 only (74 ticks vs the engine's
   398 across 4 fns); the master-chain finales (LAST12/LAST5) walk the shared chain
   segment twice — once per file row; AQRM walks fn0 only.
5. **Three chara GLBs unstaged** (ADOO/ENEM/BABY — §4b) and BASE.VAB unstaged in all
   44 walks; UFO5's fn1/fn2 (func_800D0500/func_800D32D0) have no engine cadence rows
   (the W180 census never measured them as drivers).
6. **One wall-clock print in the logs** (the voices-corpus scan "N ms" line) makes
   fresh logs non-byte-identical on re-walk — the FULL-BATCH fresh re-walk measured
   37/44 logs byte-identical, the 7 differing logs (HSPTL6, LAST3, UFO1-UFO5) differ
   in exactly that one print — the classification never reads it; the gate is
   timing-free by construction.

## 7. The gate results

- `--from-logs --full`: **PASS (exit 0), 44/44 rows byte-identical** to the committed
  expected-state.
- Discrimination (the tamper test): a row flipped in the expected-state (HALLWAY's
  classes -> `MISSING_TAIL`; LAST12's classes -> `MISSING_TAIL` with the stall span
  also tampered) -> the gate FAILS (exit 1, the mismatch message naming the row);
  restored -> PASS.
- Reproducibility: a FRESH `--full --force` re-walk of ALL 44 cutscenes (the whole
  batch ~10 min on this sandbox) reproduces the committed classification exactly
  (GATE PASS on the fresh logs; 37/44 logs byte-identical — §6.6).
- The cheap leg: the default mode walks the SAMPLE (OPEN CAFE2 HALLWAY LAST5 ENDAB
  AMUSE1 HSPTL2 UFO5) when the cache is cold; `--full` walks all 44.

## 7b. The third-launch accuracy pass (the audit amendments)

The W215 fleet relaunched this branch for a full re-audit (every decomp cite re-read
live at ae9ba34f3, every under-fire row re-derived, the fresh-batch reproducibility
re-measured). Amendments over the first commit:

1. **The observed-fn-group law** (the one tool change): `walked_groups` now derives
   the walked fn groups from the walk's OWN `[steptrace] fn=` values instead of the
   successor-law prediction. The prediction is insufficient for the master-chain
   files: `k_semCChains` (src/sh1_dms_dr_tab.h:6995-7006) arms LAST12 with a ONE-
   segment chain entering at fnGroup 1 (`func_800E4714`, via sh1_dms_chain_segment0,
   sh1_dms.c:6145-6170), so the fg0 rows (func_800E3F30) never run — the predicted
   {0,1} mis-stated the walked surface and inflated LAST12's expected counts
   (msgs 6/10 -> 6/6, setstate 13/19 -> 13/13; walkedFnGroups [0,1] -> [1]). The
   other 43 rows are unchanged; no verdict class changed; the expected-state was
   regenerated and re-gated (PASS).
2. **The OPEN print count corrected**: the sub-machine's walk carries ONE
   `[cuttrace] step 0: the player's status 52` print (OPEN.log :14), not ten — the
   first commit's "10 prints" was wrong (the log was re-counted; the expected-state's
   `playerStatus: 1` was always right).
3. **Two decomp cite anchors corrected**: ENDAB's swap cite (Dms_HeaderFixOffsets
   is map7_s03_3.c:7399, the queue read :7289 — not :7396-7397, which are the
   case-17 timer zeroing lines) and GARAGE1's flag-gated message pair (MAP_MSG(38)/
   MAP_MSG(44) at :516/:520, not :518/:523).
4. **The under-fire inventory completed** (§3 above): every unfired msg/SetState
   row is now individually cited — the re-display idiom, the two skip-path sites,
   and the NURSE1 twin-fn rows (the first commit's summary omitted the twin-fn class
   and claimed "post-END rows", of which the audit found none).
5. **The (c) verification basis**: the GitHub API re-fetch of the four open drafts
   (#1125/#1129/#1130/#1131) was rate-limited (HTTP 403) from this sandbox at audit
   time; the subjects are taken from the session's binding FLEET_CONVENTIONS.md
   enumeration (timer NO_VALUE / crossfade 4-tick / handMin in-tick / clockgate
   decomproot) + the first commit's fetched titles, and none of the census verdict
   root causes (the cutscene driver's timer/message/anim-print laws) lives in those
   laws. Count 0 stands.

## 8. The next-session queue (ranked)

1. **The OPEN-on-sem-walk port** (the owner's queued no-special-case cleanup): retires
   `s_openDriver` into the generic semantics walk — closes the (a) row (OPEN
   MISSING_ANIM) and removes the last hand-specialized driver.
2. **The segment-entry walk form** (a census-tool extension, NOT an engine fix): walk a
   mid-cutscene segment DMS from its entry case (AMUSE2B from 43/47, ENDAB from 17/18)
   if the owner wants those two rows classified without the synthetic phase — or leave
   the rows as the documented census form.
3. **Fixture staging for visual accuracy**: ADOO/ENEM/BABY (+ BASE.VAB, the BGM crossfade
   payloads) from the CDN before any render-accuracy gate consumes the census.
4. **A finer MISSING_MSGS layer** (if wanted): per-row msg-fire accounting (the
   re-display rows, the skip-path-only cases, and the NURSE1 twin-fn rows are all
   shape-explained and cited in §3 today) — only worth it if the owner wants msg-level
   coverage flags.
