# W179 — the ENDBA/ENDBB animation-attribution split: the evidence

The fix: `tools/cutscene_anim_status.json`'s ENDBA entry was a stale
`func_800E62CC` extraction (its 7 PLAYER rows = the six ending-B map anims
119/121/105/112/114/117 + the 10 NPC5/NPC3 SetStates — a full duplicate of
LAST4's entry, keyed by the ripper's one-step chain shift; W116 fixed the
ENDAA-keyed twin, this fixes the ENDBA-keyed one), and `func_800E86BC`'s
real PLAYER rows were all filed under ENDBB. The engine law (the buffer
selection, `D_800ED230[D_800F4806]`, every `Dms_HeaderFixOffsets` paired
with the same case's `D_800F4806` write: map7_s03_3.c:6615/:6617,
:7689/:7692, :7719/:7721, :7891/:7893 ...):

* `func_800E62CC` = the **LAST4** driver (case 0 fixes FS_BUFFER_20 =
  LAST4.DMS, :6615; queued at :6533 by `func_800E514C` case 56). Its
  case-38 ENDBA.DMS queue (:6903) is only the NEXT scene's preload.
* `func_800E86BC` (event[10] → `func_800E3C48` case 0's !flag-449 leg,
  map_events.c:86-92 → map7_s03_3.c:5577) plays **both** ending-B DMS
  files interleaved: the ENDBA.DMS windows are `D_800F4806=1`
  (FS_BUFFER_18) = cases 1-3 and 8-11; the ENDBB.DMS window is
  `D_800F4806=0` (FS_BUFFER_20) = cases 4-7. PLAYER SetStates: 176 at
  case 1 (:7687) and case 8 (:7764) → the ENDBA windows; 51 at case 4
  (:7729, USA+) → the ENDBB window.

So the ENDBA room's HERO plays only status 106 (twice) and the ENDBB
room's only 93 — the six ending-B map anims are the **LAST4 room's**
content, where the port's walk already fires them (the C5b F1 symptom
claim — "HERO misses the six anims in ENDBA" — was the audit's open Q1
resolved the OTHER way; the port's state map + driver_semantics + W137
interleaved walk were already right, and this fix aligns the TIMER-table
side with them).

## Files

* `endba_walk_before.log` / `endba_walk_after.log` — the headless
  ENDBA.DMS boot (ER02FC room GLB, FOGPOC_CUTTRACE): HERO 106 (case 1) →
  93 (case 4, the ENDBB window) → 106 (case 8) → the 52 idle at the END
  — **byte-identical before/after** (the fix corrects the dead
  timer-table data without touching the already-correct sem walk).
* `last4_walk_before.log` / `last4_walk_after.log` — the LAST4.DMS boot:
  the six ending-B map anims fire at the engine's steps
  (119@0/121@5/105@11/112@19/114@25/114@29/117@31 — `func_800E62CC`'s
  own SetState sites :6621/:6656/:6712/:6760/:6791/:6820/:6831).
* `endbb_walk_before.log` — the ENDBB.DMS boot: 93 (case 4) → the END.

The map-ANM payload render (HERO's HBM7_S03 clip) needs a HERO chara
GLB — no chara-GLB corpus is staged in this environment (the
anm_alias_last_swap gate SKIPs for the same reason), so the walk trace
(the task's prescribed fallback) is the evidence form. The reproducible
gate: `tools/tests/w179_endba_endbb_attribution_test.py` (23 checks —
the JSON/compiled/semantics/state-map attribution + the two E2E walks).
