# evidence/w182s1 — the S1 E_VB=0 re-baseline evidence (W182, PR #880)

The W180 record's precondition for S1's implementation PR ("the primary's
sign-off on §4 + the cmpsteps/cmpanim re-baseline on E_VB=0 traces"):
the E_VB=0 battery logs at /var/tmp/eng_out were wiped on recycle; this
directory re-generates them ON THIS BOX (the W180 §1 recipe, fully
reproducible — every command below ran locally this session) and carries
the fresh traces + the derived census + the cmpanim engine-vs-port
artifacts. The debt that could NOT run here is named in
docs/cutscene_audit/W182_S1_REBASELINE.md (the COORDINATION record).

## 1. The fresh E_VB=0 battery (eng_out/ — 48 logs, gzipped byte-exact)

The recipe (docs/cutscene_audit/W180/S1_cadence_census.md §1), as run:

    # the emulator build (harnesses @ 51cbae5, swanstation @ 9e0b275 via
    # the codeload tarball; SH1_DECOMP = the decomp checkout):
    export SH1_DECOMP=/home/z/my-project/repos/shdecomp \
           SWAN=<swanstation 9e0b275 checkout> \
           RIP=/home/z/my-project/sh1_assets EMU=/var/tmp/emu
    bash cutscene-emulator/setup.sh /var/tmp/emu
    # the rip: the local CDN rip + the FULL ANIM dir re-staged from the
    # live CDN (the partial local ANIM dir made the first battery attempt
    # diverge — missing .ANM files cost extra ticks; after
    # `tools/stage_game_rip.sh /home/z/my-project/sh1_assets ANIM` (152
    # files) the runs matched, see W182_S1_REBASELINE.md):
    # THE BATTERY:
    cd cutscene-emulator
    SEM=<PoC>/tools/driver_semantics.json E_VB=0 TICKS=15000 \
        python3 all.py /var/tmp/eng_out

    # THE CENSUS RE-DERIVATION (the W180 §1 byte-reproducibility claim):
    python3 tools/eng_cadence_profile.py /var/tmp/eng_out > fresh.json
    diff fresh.json tools/driver_cadence.json   # -> byte-identical

Result: 48 logs (the 46-census driver set + FIN_good/FIN_good_plus whose
1-tick runs profile to nothing — the same two the W180 JSON omits), 0
"NO END LINE" failures. `eng_out/*.txt.gz` = the raw traces (lossless
gzip; `gunzip` restores the exact bytes), `eng_out/battery_run.log` =
all.py's own per-run END lines + instruction counts.

## 2. THE RE-DERIVATION PROOF (driver_cadence_fresh.json)

`driver_cadence_fresh.json` is the profile tool's output over the fresh
battery. Compared to the committed `tools/driver_cadence.json`: ALL 46
drivers byte-identical — every meanVB, every ticks count, every per-step
mean. The only textual difference is the committed file's own missing
trailing newline (the tool's print adds one). THE CENSUS IS
BYTE-REPRODUCIBLE on a fresh local run — the walk's compiled grid
(src/sh1_dms_cad_tab.h) is re-proven against fresh measurements.

## 3. cmpanim on E_VB=0 traces (cmpanim/ + port_out/)

The port-side traces were produced with the PR's own tree (the per-step
cadence walk): the harness's port_state.sh targets the pre-W181
fixed-rate tree (its asserts on the 1.0/30.0 pair fail on this tree —
documented in W182_S1_REBASELINE.md), so the local adaptation patched
dump_cs_tick's own pair (h_in/h_fn before sh1_dms_player_step, h_state()
after sh1_chara_tick — the same T/P emission). Runs:

    cd <RUN dir with glbs_all/>   # the 28-room corpus
    E_STATE=<out>.txt <portbin> --glb glbs_all/<ROOM>.glb \
        --cutscene <DRIVER> --audio-dump /dev/null --audio-seconds <SECS>
    python3 cmpanim.py <eng_out/DRIVER.0.txt> <out>.txt

The representative subset (the census extremes + the W180 anchors),
`cmpanim/*.cmpanim.txt` + `cmpanim/AMUSE1.0_cmpanim2.txt`:

| pair (engine E_VB=0 vs port) | status sequences |
|---|---|
| DRIVR.0 ↔ DRIVR | **0 of 12 differ** (the exactly-2.00-vb class matches the port's walk) |
| CHRC.0 ↔ CHRC | 9 of 57 |
| HSPTL6.0 ↔ HSPTL6 | 12 of 54 |
| NURSE2.0 ↔ NURSE2 | 18 of 54 |
| AMUSE1.0 ↔ AMUSE1.0 | 58 of 92 |
| AMUSE2.0 ↔ AMUSE2 | 236 of 355 |
| FIN_last5b ↔ LAST5 (the master-chain cross) | 51 of 67 |

These are the PRE-EXISTING divergence classes on the new baseline (the
C1-F3 msg/XA pacing family — the queue's S2 item; the unmeasured-actor/
model classes), NOT regressions of this PR: DRIVR — the one driver whose
measured cadence is exactly the port's old fixed 30 Hz — matches 100%,
which is the per-step walk's own signal: where the engine's grid is flat
2.0 the port's walk now matches it exactly. The remaining classes ride
the queued S2-S8 work, measured now against the engine's TRUE cadence.

`port_out/*.txt.gz` = the port traces the comparisons consumed (lossless
gzip).
