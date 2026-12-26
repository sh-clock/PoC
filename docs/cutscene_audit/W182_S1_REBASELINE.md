# W182 — THE S1 E_VB=0 RE-BASELINE: what ran, what it proves, what the merge carries

Status: **COORDINATION RECORD + EVIDENCE DELIVERED** (the W180 record's
precondition for PR #880's sign-off: "S1's implementation PR needs the
primary's sign-off on §4 + the cmpsteps/cmpanim re-baseline on E_VB=0
traces"). The E_VB=0 battery logs at /var/tmp/eng_out were wiped on
recycle; the W182 repair session re-ran the recipe ON THIS BOX and
committed the fresh traces: **evidence/w182s1/** (the README there is
the full how-to-run). This file is the coordination truth: what is
MEASURED, what REMAINS, and the debt the merge carries.

## 1. MEASURED THIS SESSION (the evidence in evidence/w182s1/)

* **The fresh E_VB=0 battery** — 48 logs, 0 failed runs, every driver
  ENDs (battery_run.log carries all.py's own END lines). The rip had to
  be completed first (the local CDN rip's ANIM dir was partial at 49
  files; `tools/stage_game_rip.sh <rip> ANIM` re-staged the full 152 —
  the first attempt with the partial rip had diverged by missing-file
  retry ticks, e.g. AMUSE1 3159 vs 3146; after the staging the traces
  matched).
* **The census re-derivation** — `python3 tools/eng_cadence_profile.py
  /var/tmp/eng_out` re-derives `tools/driver_cadence.json` **byte-identical
  on all 46 drivers** (every meanVB, ticks, per-step mean; the only
  textual delta is the committed file's own missing trailing newline).
  The W180 §1 byte-reproducibility claim is CONFIRMED locally — the
  compiled walk grid (src/sh1_dms_cad_tab.h) is proven against fresh
  measurements, not just the wiped session's word.
* **cmpanim on E_VB=0 traces, engine-vs-port, on THIS PR's tree** — the
  representative subset (DRIVR/CHRC/HSPTL6/NURSE2/AMUSE1/AMUSE2 direct +
  FIN_last5b↔LAST5 master-chain cross). DRIVR (the exactly-2.00-vb class)
  matches with **zero** status-sequence differences; the others carry the
  pre-existing classes (C1-F3 msg/XA pacing, actor-model families) —
  the new baseline's numbers are in evidence/w182s1/README.md §3.

## 2. REMAINS BEFORE SIGN-OFF (the debt the merge carries — explicit)

1. **cmpsteps** — the per-step entry/timer/duration comparator is NOT in
   the harnesses repo (it lived at /home/user/w/cmpsteps.py, the
   primary's session-local tool; WORKLOG W178-era). The cmpsteps HALF of
   the W180 precondition could not run here. The primary runs it over
   the SAME fresh traces now committed under evidence/w182s1/eng_out/
   (gunzip first) against the port traces regenerated per §3 of the
   evidence README.
2. **The full 44-driver cmpanim sweep** — this session's subset covers
   the census extremes + the anchors; the full sweep (all rooms, all
   groups) is the primary's sign-off battery on the new baseline.
3. **harnesses port_state.sh W181-tree update** — the harness's patcher
   asserts the pre-W181 fixed-rate pair (`sh1_chara_tick(1.0/30.0, ...)`
   / `sh1_dms_player_step(..., 1.0/30.0)`); this PR's tree runs the
   walk inside dump_cs_tick with the per-step tickDt. The local
   adaptation used for the evidence is documented in the evidence README
   (h_in/h_fn + h_state() around dump_cs_tick's own pair); the
   harnesses-repo fix (the same form, upstreamed) is a coordination
   item — WITHOUT it, no one can regenerate the port traces on this
   tree without re-deriving the adaptation.
4. **W180 §5 Q1** (the harnesses-repo + gates decision: the E_VB=0
   battery as the NEW cmpanim baseline, replacing the E_VB=2-era
   traces) — the fresh E_VB=0 traces are now IN-TREE (the
   evidence/w182s1/eng_out/ form); the harnesses-repo/gates move is the
   primary's call, evidenced but not decided here.

## 3. THE HONEST BOUNDARY

No evidence was fabricated: every number above is either a committed
trace, a tool's output over a committed trace, or a named gap. The
battery/census re-derivation is fully reproduced; the cmpanim half is
partial (subset) and the cmpsteps half is absent (the tool is not
public) — both named, both runnable by the primary from the committed
traces.
