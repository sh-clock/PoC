#!/usr/bin/env python3
"""w189_bgm_stealstat_test.py — W189-I: the bgm steal stat was dead.

The FOGPOC_BGMDUMP walk's voice-reuse accounting (src/sh1_bgm.c
bgm_fire) classified a slot reuse by `v->evSeq != keyOnSeq` (rekey) vs
the else (steal).  The else was UNREACHABLE on any real input:

  * pass 1 (the identity retrigger, sh1_bgm.c:648-651) returns only
    slots with `evSeq != keyOnSeq` — its own condition;
  * pass 2 (a free slot, :652-654) returns `!inUse`, which the
    accounting's `v->inUse && v->playing` live-guard rejects;
  * pass 3 (the oldest steal, :655-658) takes the MINIMUM startSeq —
    every slot carrying the CURRENT keyOnSeq was assigned this fire,
    and each assignment bumps ++g_bgmSeq to the newest value, so no
    current-key-on slot can be the oldest (the one degenerate escape
    is a single noteOn event with >= 25 voices — and even there the
    pass-3 handback IS an oldest steal of a live voice).

So every oldest-steal of a LIVE voice incremented g_bgmStatRekeys and
the dump's "voice starts N (rekeys R, steals S)" (bgm_selfcheck,
:2014-2017) always printed steals=0 — the rekey/steal split was
misclassified.  The fix classifies by the PASS that took the slot:
bgm_voice_alloc sets *stolen only on the pass-3 handback; a steal is
a steal.

THIS GATE compiles tools/tests/w189_bgm_stealstat_harness.c (the REAL
src/sh1_bgm.c on a synthetic w99-bgm-1 song — no GLB corpus needed)
and asserts the three phases of the pass law:

  1. free:   one noteOn on an all-free bank counts NEITHER
             (starts only);
  2. rekey:  the SAME (channel,note) re-fired takes the identity pass
             — rekeys+1, steals+0 (unchanged semantics);
  3. steal:  30 distinct notes with one live slot: 23 free fills +
             7 oldest-steals of LIVE voices — rekeys stays 1,
             steals == 7, 24 live at the end.

Usage: python3 tools/tests/w189_bgm_stealstat_test.py
Env:   CC (the compiler, default cc)
Exit 0 PASS / 1 FAIL.  CONTROL on pristine main: phase=steal prints
rekeys=8 steals=0 (all 7 steals misclassified as rekeys — the dead
stat) and the gate FAILS.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CC = os.environ.get("CC", "cc")

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name +
          ((" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


with tempfile.TemporaryDirectory() as td:
    exe = os.path.join(td, "w189_harness")
    r = subprocess.run([CC, "-O1", "-std=c99", "-I",
                       os.path.join(REPO, "src"), "-o", exe,
                       os.path.join(HERE, "w189_bgm_stealstat_harness.c"),
                       "-lm"], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print("  FAIL harness compile:", r.stderr[-800:])
        sys.exit(1)
    # a clean audio env: FOGPOC_AUDIO=0 would disable the parse
    # (sh1_bgm.c's own gate), FOGPOC_BGMDUMP would run the self-check
    env = dict(os.environ)
    env.pop("FOGPOC_AUDIO", None)
    env.pop("FOGPOC_BGMDUMP", None)
    out = subprocess.run([exe], capture_output=True, text=True,
                         timeout=120, env=env)

stats = {}
for m in re.finditer(r"STATS phase=(\S+)\s+starts=(\d+) rekeys=(\d+) "
                     r"steals=(\d+)", out.stdout):
    stats[m.group(1)] = (int(m.group(2)), int(m.group(3)),
                         int(m.group(4)))
live = re.search(r"LIVE live=(\d+)", out.stdout)

check("harness ran (parse + start + tick)", out.returncode == 0,
      "rc=%d stderr=%s" % (out.returncode, out.stderr[-300:]))
check("1a. a free-slot fire counts NEITHER (starts only, the bank "
      "was all-free)", stats.get("free") == (1, 0, 0),
      "free=%s" % (stats.get("free"),))
check("1b. the identity-pass retrigger of the SAME key counts as a "
      "rekey (the W137 held-note restart)", stats.get("rekey") == (2, 1, 0),
      "rekey=%s" % (stats.get("rekey"),))
check("1c. the 7 oldest-steals of LIVE voices count as STEALS "
      "(23 free fills + 1 live slot = the 24-slot bank; rekeys "
      "stays 1)", stats.get("steal") == (32, 1, 7),
      "steal=%s (pristine main: 32, 8, 0 — the dead stat)" %
      (stats.get("steal"),))
check("1d. the bank is full at the end (24 live)", live is not None
      and int(live.group(1)) == 24, "live=%s" % live)

print("w189_bgm_stealstat_test.py: %d ok, %d FAIL"
      % (5 - len(fails), len(fails)))
sys.exit(1 if fails else 0)
