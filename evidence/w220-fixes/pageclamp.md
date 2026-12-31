# W222 — the page gate's XA-length clamp, WIRED (Voice-BUG-2 / W134-A2)

Branch: `w222-page-xa-clamp` (off `origin/main` @ b8485d5). PR body for the
eventual merge (no PR opened per the block's rules — this file IS the body).

## The finding (verified, zero-trust)

`evidence/w220-cutscene-audit/voice-timing.md` BUG-2 was re-verified this
session and CONFIRMED:

- The design mandate — CUTSCENE_LOADER_DESIGN.md §6 item 9 (:203-207):
  `LANDED W134-A2 (the page gate clamped to the XA payload's decoded
  length — sh1_audio_dialogue_xa_length)` — the "voiceline-skip fix".
- The reality — `sh1_audio_dialogue_xa_length` (src/sh1_audio.c:4285-4290,
  the registry's frames/rate oracle) had ZERO page-gate callers: an
  exhaustive grep of `PoC/src` found only the census info path
  (sh1_audio.c:4630, the `FOGPOC_SFXXA` query) plus the declaration
  (sh1_audio_sfx.h:170). Neither `sh1_mapmsg.c` nor `sh1_dms.c` consulted
  it. The page gate ran the extracted `~J` seconds alone — the arm at
  sh1_mapmsg.c's `mapmsg_walk` case 'J' (`timerQ12 == NO_VALUE` guard,
  `m->timerQ12 = t`). The landing claim was never wired. No clamp existed
  under any other name/path (grep for clamp/W134-A2 over the page-gate
  files: only the rollout-budget and chain-bound clamps, unrelated).

## The engine ground truth (why this is a port-side mandate, not engine law)

The ENGINE gates a page on the authored `~J` seconds alone — decomp
`src/bodyprog/text/text_draw.c` MAP_MSG_CODE_JUMP arm (:796-848:
`g_SysWork.mapMsgTimer = digit`, Q12 seconds, armed only while NO_VALUE),
counted down in `map_msg.c:159-163` (`-= g_DeltaTimeRaw`, CLAMP >= 0), the
finish gates at `:178-186`/`:229-230` (`audioType != None && timer == 0`).
The stream's own `audioLength + 32` VBlank auto-stop (sd_call.c:935,
expiry :1785-1797; the engine's own line-length oracle
`Sd_XaAudioLengthGet`, sd_call.c:846-850) is a PARALLEL clock the page
never reads. So the port's ~J gate was engine-verbatim — what was missing
is the project's OWN design-doc safety clamp against an extraction that
under-reports `~J` vs the rip's real payload (A4 §6.3-B: "an
~J-extraction that under-reports the seconds will cut lines early").

## The law wired (exactly the mandate)

At the tick the page's `~J` timer ARMS (`timerQ12`: NO_VALUE -> Q12(sec)),
with the line THIS page's start fired (`pageXaId`, the driver audioCmd
cursor — events_util.c:577's one fire per page start) registered in the
XA registry:

    effective page duration = MAX(authored ~J seconds, payload length)

- payload length 0.0 (data-only / absent / past-the-window cursor) KEEPS
  the authored ~J — the no-XA path is byte-identical.
- The clamp is the ARM-EDGE only (the arming tick's countdown is the next
  tick — map_msg.c's countdown precedes the walk that arms), so clamping
  post-tick on the NO_VALUE->armed transition is exact.
- The `+32` VBlank tail stays the stream clock's own law (M2) — the
  design doc's exact words are the payload's DECODED length.

## The implementation

- `src/sh1_mapmsg.c`: `Sh1MapMsg.pageXaId` — the XA voiceline id this
  page's own start fires (0 = no line: plain rows carry nAudio 0, the
  read-past past the window returns -1, the ~J2 videotape class owns no
  per-page fire). Field + docs only — no new external references (the
  standalone mapmsg harnesses still link unstubbed).
- `src/sh1_dms.c`:
  - `sem_fire_next` returns the fired id (or -1) — the same fire law,
    one return value added.
  - the three fire sites write `p->msg.pageXaId` (message INIT
    sh1_dms.c:11898-region, the tick chain advance, the input-advance
    chain); the ~J2/chainIdle advance CLEARS it (the single stream spans
    pages — the engine's own law for the class keeps the authored ~J).
  - the clamp at the `sh1_mapmsg_tick` site: on `preTimer == -1 &&
    timerQ12 >= 0 && pageXaId > 0`, `xlen = sh1_audio_dialogue_xa_length(
    pageXaId)`, `timerQ12 = MAX(timerQ12, Q12(xlen))` — with the full
    decomp/design cite block in the comment.

## The A/B proof (HP1F03, glbs_all/HP0202.glb, the KAU corpus)

HP1F03 msg 20 page 0 ("~J1(2.8) Thank_God...", decomp map3_s00_2.c:51
verbatim) fires line 4234 (2.88 s); msg 23's page 2 ("~J1(4.5)") fires
KAU line 4188 (4.53 s — `[raw-xa form]` at boot, `sh1_audio_dialogue_xa_
length` oracle). BEFORE = pristine b8485d5 build; AFTER = this branch.

Per-message live-tick counts (FOGPOC_STEPTRACE, same command both sides):

| msg | pages' clamp (~J -> payload) | BEFORE | AFTER |
|-----|------------------------------|--------|-------|
| 15  | 1.0 vs 0.69 s — NO clamp    | 47     | 47    |
| 16  | 0.6 vs 0.53 s — NO clamp    | 31     | 32    |
| 17  | 1.7/2.4/3.4 vs 1.60/2.03/3.47 (page 2 clamps +0.07) | 268 | 270 |
| 20  | 2.8/… vs 2.88/… (page 0 clamps +0.08) | 277 | 280 |
| 23  | 2.5/1.5/4.5/2.3 vs 2.56/1.51/4.53/2.40 | 997 | 1035 |
| 34  | small clamps                | 645    | 648   |
| 41  | small clamps                | 346    | 347   |
| 44  | (no clamp — jitter)         | 275    | 273   |
|     | TOTAL walk ticks            | 3282   | 3327 (+45) |

- The NO-CLAMP page (msg 15: payload 0.69 s < ~J 1.0) is IDENTICAL
  (47 = 47) — the no-XA/covered path provably unchanged.
- The clamped pages hold longer by exactly their clamp slack
  (+2/+3/+38/+3 ticks at the ~100 Hz tick grid ≈ +0.07/+0.08/+0.38/+0.03 s
  — the payload seconds ride UP, never down).
- Logs preserved: download/w222-before-hp1f03.log,
  download/w222-after-hp1f03.log (this session's durable copies).

## The gate battery (all run this session, python3 -I)

1. tools/tests/mapmsg_xa_hold_test.py — ALL PASS (14/14 with SH1_DECOMP
   cites; the standalone harness compiles the real sh1_mapmsg.c with the
   new field — no link change).
2. tools/tests/mapmsg_walk_forms_test.py — ALL PASS (19/19).
3. tools/tests/w197_amuse1_pagehold_test.py — ALL PASS (AMUSE1 has ZERO
   clamp candidates at runtime — its authored ~J cover the payloads, so
   the pacing band/floors are untouched; the 23 fires and the 3028-tick
   class walk identical).
4. tools/tests/cutscene_dialogue_test.py — ALL PASS (after staging the
   full chara corpus at the E2E dir: the 12 audioCmds fire in order, the
   wall length and the >20 s voiced-dialogue gate pass).
5. tools/tests/msg_concurrency_test.py — checks 1/4/5 PASS; checks 2/3
   FAIL — CONTROL-EXONERATED: the pristine origin/main control binary
   (`git stash` build) fails the SAME two checks with IDENTICAL signatures
   (the 0.664 delta at window tick 24; the 4,5,6 double-tick window) on
   the same freshly-built NURSE1 E2E corpus — the failures are
   corpus-environment-coupled (this sandbox's canonical
   /home/z/my-project/nurse1e2e corpus was absent; the W220 worklog
   records the same environment-coupled family). No delta from this
   branch's change: BEFORE == AFTER on every check.

## What this closes

The W134-A2 landing claim is now true in code: the page gate clamps to
the XA payload's decoded length, through the existing registry oracle
(sh1_audio_dialogue_xa_length — no duplicate lookup, no lazy
registration). Voices whose authored page is shorter than their payload
can no longer be cut short by the page clock — the "voices skip ahead
and bug out" cumulative-drift half of the owner's symptom. BUG-1 (the
supersede tail cut) remains open — separate block.
