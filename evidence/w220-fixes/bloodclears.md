# PR BODY — w222-bloodclears: the pre-LAST4/LAST5 wrapper blood clears

Fixes VFX-BUG-1 of `evidence/w220-cutscene-audit/vfx.md` §3 (C3/C4).

## The finding (CONFIRMED, zero-trust re-verified this session)

The engine fires a FULL particle clear (`func_8005E70C`, env_effects.c:311
— the 9-type wipe: 1/2/3/15/16/17/20/21) at the two ending-dispatch
wrappers' case 0, immediately before the ending sub-drivers run:

`src/maps/map7_s03/map7_s03_3.c:5533-5562` — `func_800E3B6C` (the
pre-LAST4 wrapper; `g_MapEventFuncs[3]`, header.c:34, map_events.c:75
eventParam 3), verbatim:

```c
    case 0:
        Player_ControlFreeze();
        CutsceneBorder_ForceShow();
        g_SysWork.sysStateSteps[0] = 0;        // :5541
        g_SysWork.sysFlags       |= SysFlag_CutsceneActive;
        func_8003D03C();
        Player_EmptyWeaponHandSet();
        func_8005E70C();                        // :5546
        D_800F4805++;
    case 1:
        func_800E62CC();                        // :5551  (LAST4's driver @:6601)
```

`src/maps/map7_s03/map7_s03_3.c:5594-5634` — `func_800E3D18` (the
pre-LAST5 wrapper; `g_MapEventFuncs[5]`, header.c:36, map_events.c:98
eventParam 5): the same law — `g_SysWork.sysStateSteps[0] = 0;` at
:5603, `func_8005E70C();` at :5608, `D_800F4805++;` at :5609, case 1
`func_800E7380();` at :5612 (LAST5's fn1 driver @:7082).

Each wrapper is the ONLY caller of its sub-driver (grep of map7_s03_3.c:
`func_800E62CC()` appears at :5551 alone, `func_800E7380()` at :5612
alone).

## The defect

The port compiled NO rows for these two sites. Pristine origin/main:

- `src/sh1_dms_dr_tab.h:6476-6479` — `k_semCBloodClears[]` had exactly
  TWO rows: `{ 50, 0, 0 }` (LAST3 case 50, map7_s03_3.c:6487) and
  `{ 46, 0, 1 }` (POOL1's filtered case-46 clear, map5_s02_2.c:789-793).
- The LAST4 and LAST5 driver entries both read
  `k_semCBloodClears + 1, 0` — pointer offset 1, **count 0**: no rows
  attached, so the walk never fired a clear. On a route entering the
  finale with blood decals alive, the engine wipes them at the wrapper
  and the port did not — stale blood through the whole LAST4/LAST5
  playback.

False-positive checks performed (all negative — the finding is real):

1. The full `k_semCBloodClears` table read in situ — no wrapper rows
   exist anywhere in it (pristine origin/main AND the working tree).
2. The only runtime consumers of a clear are `sem_blood_group`'s two
   loops (sh1_dms.c:9038-9059 → `sh1_blood_cutscene_clear`,
   sh1_blood.c:984-985); grep of `sh1_blood_cutscene_clear`/`
   g_bloodReqClear` across src/ shows no other fire path.
3. No GLB embed can carry the rows: glbs_all has no ER2 (map7_s03)
   room GLB, and strings over glbs_chara/*.glb show 0 bloodClears —
   the compiled table is the only row source for the ending walks.
4. The decomp sub-drivers themselves (`func_800E62CC` :6601+,
   `func_800E7380` :7082+) contain no `func_8005E70C` call — the clear
   is genuinely the wrapper's, NOT the driver's; a row on the driver's
   own case-body site would be wrong (the wrapper's clear precedes the
   callee's case-0 body the SAME tick, which is exactly what the row
   models).
5. The master `func_800E3390`'s own case-8 launch of `func_800E70F0`
   (LAST5 fn0, :5435/:5441) carries NO clear — the master's case 0
   (:5316-5321) runs `func_8003D03C + Player_EmptyWeaponHandSet +
   E94AC + E94F4`, no `func_8005E70C` — so LAST5 fnGroup 0 correctly
   gets NO row.

## The root cause in the toolchain

`tools/driver_semantics.py`'s extractor ALREADY collects the two sites —
every map7_s03-family entry's `chain.bloodClears[]` carries

```json
{"machine": "func_800E3B6C", "fn": "func_800E3B6C", "step": 0,
 "filtered": 0, "cite": "src/maps/map7_s03/map7_s03_3.c:5546 (func_800E3B6C, case 0)"}
{"machine": "func_800E3D18", "fn": "func_800E3D18", "step": 0,
 "filtered": 0, "cite": "src/maps/map7_s03/map7_s03_3.c:5608 (func_800E3D18, case 0)"}
```

(gen_driver_semantics.py:5433-5442 — the W183 note there says the rows
were "EXTRACTED by the sweep then silently DROPPED here (no branch)";
the note is half-right: the sweep kept them in chain.bloodClears, but
the COMPILE step — tools/gen_cutscene_drivers.py — never read
`chain["bloodClears"]`. The chain family compile (:2531-2555:
dmsLoads/timerSets/dmsIndexWrites/machineSets/spawns2/...) has NO
bloodClears branch, and the per-driver row build (:1845-1850) only
compiles the entry's OWN case-body rows. The two rows were dead data.)

## The fix (3 files)

1. **tools/gen_cutscene_drivers.py** — in the per-driver `sem_rows`
   loop, route the chain machines' own boot-clears onto the CALLEE's
   driver entry (the wrapper's case-1 callee must be one of this
   entry's own fnGroups — the W153 own-fns law): the row lands at
   `step 0` (the wrapper zeroed the callee's `sysStateSteps[0]` in the
   same case, :5541/:5603, and falls into case 1 which calls the
   sub-driver — the clear precedes the callee's case-0 body the SAME
   tick) with the callee's fnGroup and the row's `filtered` flag. The
   routing block quotes the decomp verbatim; an `out.append` block
   emits the full law comment into the generated header above
   `k_semCBloodClears`.
   Result: LAST4 fnGroup 0 (func_800E62CC) gains `{ step 0, fnGroup 0,
   filtered 0 }`; LAST5 fnGroup 1 (func_800E7380) gains
   `{ step 0, fnGroup 1, filtered 0 }`. The JSON is untouched (the
   generator cannot run in this sandbox — the VIN overlay BINs are
   absent — so the compile-side routing is the only executable fix; the
   JSON's chain.bloodClears remains the generator-side source of truth).
2. **src/sh1_dms_dr_tab.h** — regenerated:
   `k_semCBloodClears[]` is now 4 rows in driver order —
   `{ 50, 0, 0 }` (LAST3), `{ 0, 0, 0 }` (LAST4, the wrapper's),
   `{ 0, 1, 0 }` (LAST5, the wrapper's), `{ 46, 0, 1 }` (POOL1) — and
   the driver entries read `LAST3 +0/1, LAST4 +1/1, LAST5 +2/1,
   POOL1 +3/1`. The emitted W222 comment block above the table carries
   the decomp quotes verbatim.
3. **tools/tests/w181_blood_module_test.py** — the C4 expected-set now
   includes the chain-routed rows (the same routing law, re-derived from
   the JSON's chain data); new pins B23-B30: the two wrapper case-0
   bodies live-verified in the decomp (clear → `D_800F4805++` → case 1
   callee), each wrapper the ONLY caller of its sub-driver, the routed
   rows land at step 0 fnGroup 0/1, and the LAST4/LAST5 driver entries
   carry their own spans (+1/1, +2/1).

The runtime consumer needed NO change: `sem_blood_group` (sh1_dms.c:9038)
already fires bloodClear rows at the step's entry with fnGroup matching
— the LAST4 standalone walk starts at fnGroup 0 step 0, and the LAST5
chain walk hands off into fnGroup 1 (segments LAST12 fg1 → LAST5 fg0 →
LAST5 fg1) with `semFnIdx = seg->fnGroup; semStep = 0` and the entered
latch cleared (sh1_dms.c:11592-11596) — exactly the two places the
engine's wrappers fire.

## Gate results (worktree w222-bloodclears, built `make -j4` rc=0)

- `tools/tests/w181_blood_module_test.py`: **PASS except C3** — C3
  (pool rows) fails IDENTICALLY on pristine origin/main in this
  sandbox (committed-JSON/decomp snapshot drift — pre-existing, not
  this change). Before the fix the gate showed only that same C3
  failure; after it, only C3 fails: no regression, B23-B30 all green,
  C4 green over the 4-row table.
- `tools/tests/cutscene_fire_rows_test.py`: **ALL PASS**.
- `tools/tests/w187_bgm_rowbound_test.py`: **ALL PASS** (row-bound
  families incl. bloodClears — step-0 rows cannot raise any bound).
- `tools/tests/w195_trailing_rows_test.py`: only A1 fails — **identical
  failure on pristine origin/main** (fade-row JSON<->compiled env drift,
  pre-existing). The compiled bound sweep A3 passes.
- `tools/tests/w215_census_walk_test.py --sample`: class counts
  **IDENTICAL to pristine main** (END=8, MISSING_ANIM=1, STALL>10s=6 —
  same counts, same single environment-coupled CAFE2 census mismatch
  before and after): the clear rows shift no timing.

## Runtime evidence (FOGPOC_VERBOSE=1 walks)

- BEFORE (pristine origin/main binary): `--cutscene
  input/anim/LAST4.DMS` and `--cutscene input/anim/LAST5.DMS` produce
  NO `func_8005E70C` line at any step (the only grep -i blood hits are
  incidental BloodyIncubator model-load lines).
- AFTER (this branch): LAST4 — `[cutscene] step 0: func_8005E70C() —
  the full blood clear (the embed's row)` fires at the walk's first
  step (the wrapper's clear precedes func_800E62CC's case 0, engine
  tick-for-tick). LAST5 — the walk runs the chain segments (LAST12 fg1
  → LAST5 fg0 func_800E70F0), and at the hand-off into LAST5 fg1
  (func_800E7380) the same `step 0: func_8005E70C() — the full blood
  clear` line fires — exactly between E70F0's END and E7380's walk,
  where the engine's func_800E3D18 sits.

## Notes

- The LAST5 clear fires at fnGroup 1 only — fnGroup 0
  (func_800E70F0, the master's own case-8 launch) takes no row, per
  the false-positive check #5 above.
- Not touched: WORKLOG.md, tools/driver_semantics.json (the extractor
  side already carries the rows; regenerating the JSON requires the
  full rip root, absent in this sandbox).
