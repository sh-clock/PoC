# W225 — the #1190 page-gate XA-clamp regression fix (the engine's ~J-only law restored)

Branch: `w225-pageclamp-reshape` (off `origin/main` @ 6e41291). PR body for the
eventual merge (no PR opened per the block's rules — this file IS the body).

## THE REGRESSION (verified this session, zero-trust)

PR #1190 (merge 761ef55, branch commit 2aa6d69 — the page-gate XA-length
clamp) broke a standing gate on merged main:

- `w208_hallway_test` on main @ 6e41291 (shared checkout, staged corpus):
  **23 PASS, 1 FAIL — D4** ("the render player-hide: no HERO transform
  while hidden (the t=2 frame), the transform returns before the t=20
  frame) — first HERO transform at line None, t=2 write 113, t=20 write
  719": the step-4 `Model_AnimFlagsSet(Visible)` restore landed past the
  probe's whole window — zero HERO transforms in the entire run.
- Bisect (proven last session, W224): the PRE-#1190 parent 6ec46dd passed
  **24/24 with the same staged corpus**; the only delta is #1190's clamp.
- Root cause: the clamp makes the effective page duration
  MAX(authored ~J, payload length). On HALLWAY msg 62 the ~J values are
  SHORTER than the payloads (page 3 ~J 6.3 vs audioCmd 4701's 8.0 s; page 0
  ~J 2.9 vs 4768's 3.3 s) — the clamp adds +1-2 s per page, the whole walk
  shifts LATE, and step 4's Visible restore lands past t=20.

## THE ENGINE LAW (re-read this session, decomp ground truth)

The page timer counts the authored ~J seconds ALONE:

- text_draw.c:802-848 — the ~J parse arms `g_SysWork.mapMsgTimer = digit`
  (Q12 seconds, :837) only while NO_VALUE (:802).
- map_msg.c:159-163 — the countdown `-= g_DeltaTimeRaw`, CLAMP >= 0; it
  reads ONLY the timer.
- The finish gates :178-186 and :229-230 fire on
  `audioType != None && mapMsgTimer == Q12(0.0f)` plus the input/pagination
  state — nothing else.
- The COMPLETE engine reference set of `mapMsgTimer` (grep over the whole
  decomp tree): map_msg.c:82, :159, :161-162, :179, :230, :243 +
  text_draw.c:802, :837, :1635, :1666 — **no reference reads the XA
  stream, its length, or its playing state**. `Sd_XaAudioLengthGet`
  (sd_call.c:846-850) has **ZERO callers engine-wide**.
- The stream's own `audioLength + 32` VBlank auto-stop (sd_call.c:935,
  expiry :1785-1797) is a PARALLEL clock the page never reads.
- Decisive for the fix form: the page advance CUTS the still-playing line —
  SD_Call(19) at map_msg.c:277-280 (the VoiceDialog gate) fires on the
  timer/input edge with NO wait for the stream tail. The engine never holds
  a page for its audio.

## THE FIX FORM: THE PURE REVERT (and why not the tail-hold)

The W224 STATE offered two shapes: (a) revert the clamp, or (b) keep the
authored ~J duration but hold the page's FINISH edge additionally while
the page's own fired XA line is still streaming. Shape (b) is NOT the
engine's law either — the engine's page gate never waits on the stream
(cites above; the advance itself cuts the line mid-flight), and a
finish-edge hold for the stream tail yields the SAME effective page
duration MAX(~J, payload) — the exact deviation that shifted HALLWAY late
and broke D4. Any mechanism that makes the page outlast its authored ~J
when a payload is longer reproduces the regression. The design mandate
(W134-A2 / CUTSCENE_LOADER_DESIGN.md §6 item 9) was mis-spec'd vs the
engine. The honest fix is the revert:

- The code hunks of 2aa6d69 in `src/sh1_dms.c` + `src/sh1_mapmsg.c`
  reverse-applied cleanly (`git show 2aa6d69 -- <files> | git apply -R`).
  After the revert `src/sh1_mapmsg.c` is **byte-identical to the pre-#1190
  parent 6ec46dd** (`git diff 6ec46dd -- src/sh1_mapmsg.c` = empty); the
  `src/sh1_dms.c` delta vs 6ec46dd is exactly the later merged #1193
  (lens-flare cites) + #1197 (master default-clause fades) hunks — #1190's
  pageXaId field, the sem_fire_next return-value change, the arm-edge
  clamp, and all three write sites are gone (grep `pageXaId` over src: 0).
- The mis-spec'd mandate corrected in CUTSCENE_LOADER_DESIGN.md §6 item 9:
  the W134-A2 "LANDED" claim struck through with the W225 note (the
  regression, the engine's ~J-only law with the complete reference-set
  proof, the retire of the under-reported-~J worry as a non-issue — the
  engine itself never protects it).

## GATES

1. **w208_hallway_test on this branch: 24 PASS, 0 FAIL** — D4 restored
   ("first HERO transform at line 681, t=2 write 113, t=20 write 708" —
   the step-4 Visible restore back inside the probe window). The exact
   pre-#1190 result.
2. HP1F03 A/B (the #1190 verification's own walk, `--cutscene HP1F03
   --audio-dump ... --audio-seconds 60`, FOGPOC_STEPTRACE+FOGPOC_CUTTRACE):
   BEFORE (main @ 6e41291) vs AFTER (this branch) — the message walks are
   tick-identical (msg 15: 37/37, msg 16: 26/26, msg 17: 196/195, msg 20:
   201/200, msg 23: 698/700 steps; every `[cutscene] msg N start` line at
   the same step with the same timer; logs `download/w225_hp1f03_before.log`
   / `download/w225_hp1f03_after.log`). NOTE this sandbox's XA voice
   registry reports `voices=0 playable=0` (the dialogue rip corpus is not
   staged here), so the clamp's clamp path is inert in BOTH runs — the A/B
   proves the revert changes nothing on the plain-walk path; the page-hold
   coverage #1190 wanted (HP1F03 msg 20 ~J 2.8 vs 2.88 payload, msg 23 ~J
   4.5 vs 4.53) is by design REMOVED with the clamp: the engine's own law
   cuts those pages at the authored ~J, exactly as the decomp does.
3. The battery (all on this branch, python3 -I, SH1_DECOMP set where needed):
   - mapmsg_xa_hold_test — **ALL PASS 14/14**
   - mapmsg_walk_forms_test — **ALL PASS 19/19**
   - w197_amuse1_pagehold_test — **ALL PASS**
   - cutscene_dialogue_test — rc=1 **PRE-EXISTING**: identical
     `ipd2gltf.py ... --input /home/z/my-project/sh1_assets` failure on the
     pristine-main control (the shared checkout, same command) — the
     sandbox's asset source directory is absent; no delta from this branch.
   - msg_concurrency_test — rc=1 **PRE-EXISTING**: the control on pristine
     main fails the same boot check (missing `/home/z/my-project/nurse1e2e`
     corpus); no delta from this branch.
   - xa_stop_law_test — **ALL PASS 36/36**
   - w215_census_walk_test --sample — classes **IDENTICAL to pristine
     main**: `END=8, MISSING_ANIM=1, STALL>10s=6` on both (1/8 clean END);
     the class set did not change.
   - w217_skipgate_test — **ALL PASS**
   - cutscene_mode_test — **ALL PASS**
   - w197_last5_chain_test — **ALL PASS** (the 4696 chain law intact)

## WHAT THIS CLOSES

The merged-main regression: the engine's own page-timer law (the authored
~J seconds alone) is restored verbatim; HALLWAY's walk timing is back on
the engine timeline; the mis-spec'd design mandate is corrected at its
source (the §6 item 9 claim). The under-reported-~J protection #1190 wanted
does not survive — deliberately: the engine itself provides none (the page
advance cuts the still-playing line, map_msg.c:277-280), and any port-side
hold past the authored ~J reproduces the D4 shift. If the owner ever wants
the protection back, it must be a render/audio-side tolerance (never the
page timer) — noted here so the mandate is not re-wired a third time.
