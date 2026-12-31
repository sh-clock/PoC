# PR BODY — w222-xa-supersede-fade: the XA supersede routes through the engine's stop-walk fade (Voice-BUG-1)

## The bug (verified, not trusted)

The owner's "voices skip ahead and bug out" family — the audible half: at every
chained dialogue page the port's fire (`xa_stop_supersede`, `src/sh1_audio.c`)
hard-cut the OLD XA line to `playing = 0` at the fire tick, while the ENGINE
fades it and keeps it audible through the whole stop+load window.

**The engine, verbatim** (`decomp/src/bodyprog/sound/sd_call.c`):

- The fire — `Sd_XaAudioPlayTaskAdd` (`:828-844`): `Sd_TaskPoolAdd(2)` **FIRST**
  (the stop task), then the synchronous `xaAudioIdx` write (`:840`), then
  `Sd_TaskPoolAdd(1)` (the play task). The old line is NOT touched at the fire.
- The stop walk — `Sd_XaAudioStop` (`:1088-1142`), one state per
  `Sd_TaskPoolExecute` tick: `XaStopState_FadeOut` (`:1094-1103`):
  `Sd_XaVolumeSet(volumeXa, volumeXa); volumeXa -= 24; ...` — the OLD line
  keeps streaming at the fading serial volume (84→60→36→12, `-24/tick`);
  `XaStopState_Mute` (`:1105-1113`): `volumeXa = volumeXaToSet = Q7(0)`,
  `Sd_XaVolumeSet(0,0)`, **`SdSetSerialAttr(0,0,0)`** — the CD-mix cut, the old
  line's audible END; then PauseDisc, Cleanup (`xaAudioIdx = 0`, `:1125-1137`).
- The new line — the 8-state load walk (`:860-979`); audible only at the LAST
  state, `XaLoadState_EnableAudio` (`:967-978`): **`SdSetSerialAttr(0,0,1)`**
  (`:970`). The load walk's FIRST state, `Initialize` (`:862-904`), writes
  `volumeXa = volumeXaToSet = the line's value` (`:900-901`) and drops
  `volumeBgm` to 24 (`:861-866`) — i.e. AFTER the whole stop walk (the pool
  order: the stop task pops at its Cleanup `:1135` before the play task runs).

So at a chained page the ENGINE plays the old line's tail, fading −24/tick,
for the whole S-tick stop walk, while the new line loads; the old line ends at
the walk's Mute (fire+S−2 ticks), the new line starts at fire+S+8. The port cut
the tail at fire+0 — **S+8 ticks (~0.2-0.4 s at the load-following rung) of
clipped silence per chained page** where the engine still plays the old line.

**The port before the fix** (`src/sh1_audio.c:6018-6027`, the W122/W153-A
"synchronous collapse"): `xa_stop_supersede` → `dlg_playing_end(-1)` — every
playing dialogue voice hard-cleared (`playing = 0` NOW) at the fire tick. The
four-state stop machine existed and was verbatim for the standalone
`SD_Call(19)` path — the supersede simply bypassed it.

## The fix

`src/sh1_audio.c` — the supersede now ARMS the SAME four-state machine the
standalone `SD_Call(19)` arms (the engine's fire IS a stop task add — one law,
two callers):

- `xa_stop_supersede`: completes any in-flight machine (the port's documented
  single-walk collapse of the engine's double-stop class), then arms the
  machine on the OLD playing line (`g_xaStopping = 1` per `sd_call.c:1090`,
  `g_xaStopGen` = the old stream's generation, the voice-finding scan, the
  fade origin `g_xaStopVol` = the OLD standing serial volume, state = FadeOut);
  the `dlg_playing_end(g_xaStopVoice)` sweep stays as the machine-external
  saturation guard, and `g_xaKeyonVoice = -1` stays (the staged key-on of the
  superseded-but-unkeyed line dies — the engine's task-1 removal,
  `sd_call.c:1203-1220`).
- The walk (`sh1_audio_dialogue_xa_clock`): the FadeOut/Mute ride the machine's
  own fade volume `g_xaStopVol` (the engine's `volumeXa` as the stop walk sees
  it). The shared `g_xaVol`/`g_xaVolToSet` pair steps/zeroes ONLY on the
  standalone walk (the machine's stream still current); a superseded walk
  leaves the pair at the new fire's Initialize value — exactly the engine's
  post-walk standing (`:900-901` lands after the Mute). The Mute ends the OLD
  voice (`gain = 0`, `playing = 0` — the `SdSetSerialAttr(0,0,0)` audible law)
  at fire+S−2.
- `xa_stop_machine_complete`: the Cleanup's BGM restore (`sh1_bgm_xa_duck(0)`,
  the `:1130-1133` law) joins the existing stream-end generation guard — a
  machine that stopped an OLDER stream restores nothing (the engine's own pool
  order runs the restore-40 BEFORE the new play's Initialize re-drop to 24 —
  the NET window over the new line is the duck; the port's fire-time `duck(1)`
  already owns it).
- The load walk's Initialize re-assert (the clock's first load-walk tick): the
  staged voice's gain re-asserts `g_xaVol/128` at the engine's own position
  (`:900-901` mid-load-walk) — a same-slot re-key's audible gain was zeroed by
  the fade's Mute; the engine's mid-walk write is what restores the full
  serial volume before the EnableAudio key-on (the W153-A law stays true).

**The key-on timing does not shift**: the W166 arm (`g_xaStopTicks =
xa_stop_walk_ticks(g_xaVol)` — read BEFORE the Initialize write — the OLD
standing volume) and the 8-state load counter are untouched; the staged key-on
still lands at the EnableAudio edge, fire+S+8 (gated: w207 C2/C10,
xa_stop_law D2b/D8b). The old line ends at the Mute (fire+S−2), so the single
serial stream never overlaps two lines at full scale — the exclusivity law
holds via the gain fade itself plus the sweep.

## Tests (before/after, the same sandbox)

- `tools/tests/xa_stop_law_test.py` — **ALL PASS 36/36** on the branch (B3/B5
  updated to the fade-volume form; B10 the supersede's arm; D8/D8b new: the
  old line `oldPlaying=1` AT the fire, the −24/tick chain 83→59→35→11→0, the
  end at the Mute tick 5, the duck STAYS 24 through the walk, the new key-on
  at call 15 = S(7)+8, the old never returns). Control on pristine `main`
  (`XA_STOP_LAW_REPO`): **4 FAIL** (B3/B5/B10/D0 — the old hard-cut form).
- `tools/tests/w207_xaanchor_test.py` — **ALL PASS** (C9/C10 updated to the
  fade law + the new C10b gain-chain gate; the real NURSE2 walk on ER04FD:
  the key-on still lands fire+S+8, D1/D2).
- `tools/tests/mapmsg_xa_hold_test.py` — **ALL PASS 14/14**.
- `tools/tests/xa_bgm_duck_gate.py` — **ALL PASS 30/30**.
- `xa_stream_clock_test`, `mapmsg_chain_bound_test`,
  `dialogue_cmd_dispatch_test`, `xa_stitch_gate_test` — **ALL PASS**.
- Pre-existing failures, byte-identical on pristine main with the same staged
  corpus (NOT regressions): `w187_clk_xawindow_test` P2b (614 vs 609 — the
  formula's expectation, unchanged by this branch: the NURSE2 steptrace is
  line-identical control-vs-fix), `w197_xa_boot_form_test` D1 (HSPTL2 replay
  harness), `b4_voice_corpus_test` C (harness build), `mapevent_xa_test`
  (FileNotFoundError — the decomp path), `cutscene_dialogue_test`
  (environment-blocked: the NURSE1 factory corpus is absent in this sandbox —
  no messages start at all on the staged glbs), `w183_xatails`/`sfx_rrstop`
  (SKIP: no rip).
- `camtrack_xa_stopfade_harness.mjs` — skipped: the camtrack player's own JS
  law twin (its header: "no corpus GLBs, no browser"), not the PoC's
  `src/sh1_audio.c` surface.

## The targeted A/B (the old line's tail)

- **The envelope harness (the mid-payload fire — the audible class)**:
  `xa_stop_law_test` D — the re-keyed line runs LIVE (keyed, playing), then a
  different line fires. BEFORE (pristine main): the old line ends at the fire
  (`oldPlaying=0`, no fade). AFTER (this branch): `oldPlaying=1` at the fire,
  the old line's gain walks 0.648438 → 0.460938 → 0.273438 → 0.085938 → 0
  (−24/tick, sd_call.c:1094-1103), `playing` flips 0 at the Mute (walk tick 5)
  and never returns, the duck stays 24 (the gen-guarded Cleanup), the new line
  keys at its own edge (call 15).
- **The real-corpus walk (the page-timed class)**: AMUSE1 on APU0002 (11
  chained dialogue fires, 200 s, `--audio-dump`): BEFORE and AFTER wavs are
  **bit-identical** (md5 `40fbace028ff70a1a015d6d495100ffd` both) — the
  deterministic page-timed walk is unchanged (its fires land after the old
  PCM ends; the engine's serial input is past the sector data there too — the
  audible supersede class is the mid-payload fire: the J1 skip, the
  under-reported `~J` (BUG-2's domain), the rapid chains — exactly what the
  D8b harness gates). No timing shift anywhere in the corpus walk.

## Corpus note

The audible tail the engine fades is the OLD line's PCM content at the fire.
Page-timed chains whose `~J` ≥ the line's length fire after the PCM ends (no
audible divergence on either side — the AMUSE1 A/B); the mid-payload fire is
the audible class and is what the fix restores (the D8b harness + every skip /
under-reported-`~J` page).

Branch: `w222-xa-supersede-fade` (from `origin/main` @ b8485d5).
Files: `src/sh1_audio.c`, `tools/tests/xa_stop_law_test.py`,
`tools/tests/w207_xaanchor_test.py`, `evidence/w220-fixes/xafade.md`.
