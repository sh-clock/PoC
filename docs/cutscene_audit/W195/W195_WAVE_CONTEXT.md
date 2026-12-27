# W195 WAVE CONTEXT (shared brief header — every agent reads this fully)

You are one agent of the W195 parallel wave on the Silent Hill 1 engine-faithful
port project. Your job: ONE small, well-defined defect block of the CUTSCENE
DISPLAY PATH (the census-driven fix wave), audited line-by-line against the
decompilation, fixed to PRODUCTION quality where a defect is CONFIRMED, with
every load-bearing claim cited against the decomp, gated, and filed as ONE
draft PR (or a report-only finding if no defect is real).

## THE COMMANDMENTS (standing, non-negotiable — embedded from the WORKLOG)
- PRIORITIZE ACCURACY ABOVE ALL ELSE. NO FALSE POSITIVES. Every claim must be
  re-derived from the actual sources by YOU — never trust a report, including
  this one. The census numbers below are MEASUREMENTS to explain, not laws.
- TEST ALL WORK PRIOR TO SHIPPING. A green build is not proof; run the named gates.
- ONE PR PER ISSUE. Cite the decomp file:line for every law you implement.
- VERBATIM CODE from the decomp where possible; verbatim logic at minimum. All
  constants, math, fixed-point shifts, wrap behavior EXACT. A 30-TICK law is
  NOT a 1.0-second law unless the tick rate is exactly 30 Hz.
- The project's aim is ACCURACY, NOT MODERNITY. PS1 quirks are LAWS to preserve.
- NEVER FORCE PUSH main. Your OWN branch may be pushed (--force-with-lease only
  if you must rewrite your own unmerged commits).
- REGENERATE the generated tables (tools/driver_semantics.json,
  src/sh1_dms_dr_tab.h, src/sh1_dms_cad_tab.h, tools/cutscene_audio_table.json,
  tools/room_cutscene_table.json, tools/player_state_map.json ...) via their
  generators after any semantics change — NEVER hand-edit generated files.
- RE-FETCH origin/main and re-check open PRs (avoid duplicates) right before
  opening your PR: the primary agent merges continuously.
- English only. No new high-level features beyond what the fix requires.
- If your gate FAILS or your verification disproves a defect: DO NOT SHIP A FIX.
  Report what you proved. A no-change report is a fine outcome; a false
  positive is NOT.
- READ RELEVANT CODE FULLY — DO NOT SKIM. Compare line by line.
- If CONTEXT is running out: STOP, write your report file, and return a summary.

## THE REPOS (read-only references; do NOT modify or push these)
- Decomp (the ground truth):  /home/z/my-project/repos/decomp   @ ae9ba34f3
  Key paths: src/bodyprog/{events,gfx,sound,player,world,chara,fx,text},
  src/maps/<map>/..., src/maps/common/..., include/...
- SwanStation (GPL ref):      /home/z/my-project/repos/swanstation @ 631f0fb
- The cutscene-emulator harness (the MEASUREMENT reference — read-only):
  fetched copies at /home/z/my-project/audit_cutscene/emu_README.md,
  emu.cpp, emu_scene.inc (originals: github.com/sh-clock/harnesses
  cutscene-emulator/). The cadence tables (tools/driver_cadence.json) were
  measured by THIS harness — its input laws are part of the reference truth.
- YOUR worktree:               /home/z/my-project/repos/PoC_w195_<name>
  (branch w195-<name>, based on main 9c0f9b3 = the post-#956 main)
- The shared checkout (READ-ONLY for you; do not build in it):
  /home/z/my-project/repos/PoC @ 9c0f9b3
- Asset rip (BIN/TIM/XA/SND/...): /home/z/my-project/sh1_assets
  (dirs BG TIM CHARA ANIM XA_stitched; being (re)fetched from the owner's CDN —
  if a dir is incomplete, poll/wait or report; do NOT re-download yourself)

## THE CENSUS (your block's input — PR #975, merged, on main)
- docs/cutscene_audit/W188/sweep_defects.md — the 44-cutscene manifest, the 8
  ranked root causes (RC-1..RC-8), the per-cutscene table.
- docs/cutscene_audit/W188/defects.json — the machine-readable records.
- The re-run harness: harnesses/voiceline-coverage/voiceline_coverage.py
  (the 44 walks, FOGPOC_VERBOSE=1 + STEPTRACE + CUTTRACE), parsed by
  tools/w188_sweep_census.py.

## THE COORDINATOR'S RC-1 DISCOVERIES (re-verify everything yourself — zero trust)
These are the coordinator's own reads this session; treat as HYPOTHESES to
re-derive, not facts:

1. THE PORT DELIBERATELY EXCLUDED THE SELECTION PATH. src/sh1_mapmsg.c:14-16
   ("the selection dialog path (~S2/~S3 menus) is out of scope: no
   controller") and :81. The engine's select law lives at
   decomp src/bodyprog/text/map_msg.c:165-316 (the per-tick machine),
   :321-437 (Gfx_MapMsg_SelectionUpdate — maxIdx=1 at :347, cancelIdx :348,
   the YesOrNo options are mapMessages[0]/[1] ("Yes"/"No" — ALL maps), the
   2/3-option prompts are mapMsgIdx+1..+n with the LAST being cancel, the
   up/down input :406-422, the return NO_VALUE :424), and text_draw.c's
   ~S2/~S3/~Y control codes (find the exact return-code cases yourself).
   The engine's select page exits ONLY via controller Cancel (:190-204) or
   Enter (:206-226) — the audio-timer auto-exit (:228-236) is in the
   `else if (curMenuSelection == curRolloutState)` branch that select pages
   never take (menuSelection == rolloutState == NO_VALUE).

2. THE REFERENCE EMULATOR'S ANSWER LAW (harness scene.inc:42, verbatim):
   a static `hold` counts ticks while (isMsgStringSet && g_MapMsg_AudioType
   == None), else resets to 0; every tick with `hold && hold % 30 == 0` the
   raw pad asserts clicked bit 0x4000 (Cross/X) for ONE tick; with E_YES=1
   (all.py sets it) selectedEntryIdx is FORCED to 0 (the write at
   g_MapMsg_Select+1) right before the click. The X click drives the
   engine's Enter path -> FINISH -> return selectedEntryIdx+1 (= 1 = the
   first option = "Yes"). NOTE the law covers VOICELESS pages (audioType
   None) — a select prompt page that INHERITS audioType != None from a
   chained voice page is NOT clicked by the emulator; re-derive what the
   engine does there (the timer exit :228-236 CAN fire for a NON-select
   page with audioType != None; for the select page with inherited audio
   the engine waits for input — check what the emulator's run actually did
   on such pages before assuming).

3. THE PORT'S CURRENT TAKE (sh1_dms.c:~8481, the W103-A block): a voiceless
   input-gated page is auto-advanced after semHoldAcc >= 1.0 s. The
   reference waits 30 TICKS. These coincide ONLY on 2.0-vb drivers; AQSH1
   runs at 2.98 vb/tick (tools/driver_cadence.json) where 30 ticks ~= 1.49 s
   — the port fires ~0.5 s early per gate. The 1.0 s constant is NOT exact.
   Also sh1_mapmsg_input_advance (sh1_mapmsg.c:873+) always takes the
   SelectEntry0 form — coincidentally equal to E_YES's answer, but the
   machinery (maxIdx/cancelIdx/selectedEntryIdx/option rendering) is absent.

4. THE DRIVER-SIDE SELECT BRANCHES: the drivers consume the
   Event_DisplayMapMsg return (1=Yes/option-0, 2=No/option-1, ...) in their
   case bodies to branch the dialogue (e.g. AQSH1's questionnaire). Check
   whether tools/gen_driver_semantics.py + the walk model those branch rows
   (the #988 PR found the same class for default-clause Chara_Spawn rows).
   Open PRs #987/#988 (w192) touch the walk's default-clause/fnGroup filter
   laws — read them BEFORE touching the same code (no duplicate fixes).

## OPEN PRs TO CHECK BEFORE YOUR OWN (avoid duplicates; the primary merges continuously)
#961 (bgm row-bound mx[] in both loaders), #964 (ALES->GhostChildAlessa),
#966 (AnimLock family), #973 (enemy-NPC distance culls), #955 (blood pool
regrow RNG), #987/#988 (w192 default-clause rows), #993 merged already.
Re-list open PRs via the API right before opening yours.

## BUILD + GATES (in YOUR worktree)
- Build: `make -j2` (gcc, -std=c99 -Wall -Wextra; unity build — src/fog_poc.c
  #includes every sh1_*.c component; edit components, not the stub).
- Gate runner form: `python3 tools/tests/<gate>.py` (read each gate's own
  header first; many need SH1_DECOMP=/home/z/my-project/repos/decomp).
- The cutscene battery: cutscene_clock_gate.py, mapmsg_tailpage_e2e_test.py,
  mapmsg_xa_hold_test.py, xa_stop_law_test.py, xa_bgm_duck_gate_test.py,
  dms_glb_test.py, w181_cadence_walk_test.py, cutscene_animstatus_gate.py,
  npc_anim_link_test.py, sfx_dispatch_test.py + YOUR block's own new gate.
- E2E room GLBs: the census recipe (corpus_recipe.md) —
  `python3 tools/ipd2gltf.py --input /home/z/my-project/sh1_assets/BG
  --search-roots /home/z/my-project/sh1_assets/TIM --output glbs_tmp
  --rooms <ROOM>` + `python3 tools/ilm2gltf.py --all-chara ...` (read the
  census manifest's staging section + corpus_recipe.md for the exact steps).
  Your block's rooms are named in the census table (e.g. AQSH1 -> ER0401).
- The walk instrumentation: FOGPOC_VERBOSE=1, FOGPOC_STEPTRACE=1,
  FOGPOC_CUTTRACE=1 (see existing gates for the exact env forms).

## YOUR REPORT + PR
- Write your report to /home/z/my-project/audit_cutscene/W195_<NAME>_report.md
  (findings table: decomp law -> port site -> verdict -> fix -> gate -> PR;
  the honest "what remains" section).
- PR: branch w195-<name>, title `[DRAFT — do not merge] fix(<area>): ...`,
  body = the findings table + the gates run + the census rows addressed.
  Push with your worktree's origin (it inherits the credential remote).
- NEVER touch main, NEVER force push, NEVER merge your own PR.
