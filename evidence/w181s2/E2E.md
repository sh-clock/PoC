# W181-S2 E2E — the XA-load hold (NURSE1, the sandbox corpus)

The run (both binaries, the same sandbox corpus — `glbs_all/ERFBFC.glb` +
`glbs_chara/LISA.glb`, whose 12 NURSE1 monologue audioCmds (4690…4671)
ALL carry payloads — the one cutscene whose whole voice chain is live
here):

```
FOGPOC_STEPTRACE=1 ./fog_poc --glb glbs_all/ERFBFC.glb \
    --cutscene NURSE1 --audio-dump <file> --audio-seconds 25
```

- BEFORE: `nurse1_hold_before.log` — pristine origin/main @6053d3f6.
- AFTER:  `nurse1_hold_after.log` — the W181-S2 branch.

The steptrace's message-gated step transitions (the DMS cutscene timer,
one trace row per walk tick — 0.17 s of timer per tick):

| transition | BEFORE (row, timer) | AFTER (row, timer) | delta |
|---|---|---|---|
| 6→7 (msg 17's page FINISH — 1 page)   | #129, 12.45 | #138, 13.95 | **+9 ticks** |
| 9→10 (msg 18's chain FINISH — 6 pages) | #1204, 21.00 | #1278, 21.00 | **+74 ticks** |

The arithmetic (the engine's own ladder, one `Sd_TaskPoolExecute` per
MainLoop iteration, sd_call.c:1686-1714):

- **+9 = the single-page hold**: the fire's queued STOP walk (2 states
  from the idle standing volume) + the load walk's 7-tick lead to the
  AudioTaskPending tick (the StartRead→EnableAudio gap, sd_call.c:958-
  977) — the countdown starts at the line's audible-key-on tick instead
  of the fire tick (map_msg.c:122-139).
- **+74 = 9 + 5×13**: msg 18's 6 chained pages — the FIRST page holds 9;
  every chained page re-arms the lead (map_msg.c:282) and its own line's
  re-fire stop walk is LONGER (6 fade states from the playing line's
  serial volume, sd_call.c:1094-1103) → 6+7 = 13 per successor page:
  9 + 5×13 = 74 exactly.

At the engine's 30 Hz MainLoop these are 0.30 s (single page) and 0.43 s
per chained page — the "~8 load-walk iterations later / ~0.3-0.5 s early
per line" of the CS-C report: the port used to fire every chained page's
line ~0.3-0.43 s BEFORE the engine's schedule (the "voices skip ahead"
root), and the hold restores the engine's own countdown origin.

The first audio segments (the first line's window) are byte-identical
between the two runs (the fire is synchronous — the port's documented
W122 approximation, sh1_audio.c:5223-5231: the approximation is about the
AUDIBLE start, which this fix does not touch; the hold moves the
countdown origin, i.e. the NEXT page's fire).

The NURSE2 E2E (`xa_stream_clock_test.py` — ER04FD + BLISA, line 4662)
still passes 4/4: the walk's own clock law (the W137 mute gate) is
unchanged by the hold.

Sandbox limitations (documented, pre-existing — identical on pristine
origin/main): the staged NURSE1 corpus + the factory pipeline are absent
(`cutscene_dialogue_test.py` fails identically before/after — the
environmental SKIP), `chara_voices_test.py` 26/26 identical failures (2
of the 38 ILM GLBs staged), `cutscene_mode_test.py` + `camtrack_audio_
audit.mjs` (missing THRFF03/THRF905 fixtures). The synthetic proof of
the hold law itself is `tools/tests/mapmsg_xa_hold_test.py` (14/14) —
the controllable Sd_AudioStreamingCheck-twin stub walks the exact W166
ladder tick by tick against the REAL `sh1_mapmsg.c`.
