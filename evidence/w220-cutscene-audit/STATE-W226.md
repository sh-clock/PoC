# W226 SESSION STATE (the fix wave) — read on resume

START: main af9974c (v33.404). PR #1213 [OPEN] created for w225-pageclamp-reshape
(the #1190 regression revert — D4 24 PASS/0 FAIL, full battery green).
RE-MEASURED on v33.404: the LAST5 black window t=170/185/200 (max=0) STILL LIVE
(persisted through #1204's merge); the HALLWAY D4 regression still live (PR #1213
is the fix, awaiting the primary's merge). Census on v33.404: 44/44 END, class
counts identical to expected (stable).
NOTE: image viewing is NOT available in this model config — visual audits must
use quantitative pixel analysis (pngstat, region diffs, histogram analysis).

THE 4 RUNNING AGENTS (launched; branches w226-*):
1. w226-last5-blackwindow: debug WHY #1197's sem_chain_default_fades never fires
   (no "fn boundary" trace line) + the fade-IN boundary law (map7_s03_3.c:5491/
   :5510) + the steps[2] twin if measured. THE flagship.
2. w226-chara-mean-cull: the verified recipe (MEAN-of-4 STRICT, GT3 (z0+z1+2·z2)
   >>2, no 32-clamp for charas; rooms keep MAX) — engine func_8005AC50 vs port
   sh1_water.c:5571-5609.
3. w226-bgm-persist-track29: BUG 1 (the disarm stop vs the engine's no-stop
   master default — LAST5 silent from t=204) + BUG 4 (ipd2gltf.py:4392-4396's
   xtr==track skip drops LAST3's Track29 payload).
4. w226-vfx-render-audit: the VISUAL verification of CAFE2 glass/AMUSE1 smoke/
   POOL1 blood/HP1F03 pools/LAST3 splash (trace the step→t, render, pixel-verify).

IF NOT PUSHED AT RESUME: re-run from these briefs. The prior diagnosis docs:
download/w225_steps2_saved_findings.md, download/culling.md, download/bgm-overlap.md,
evidence/w220-cutscene-audit/vfx.md.
