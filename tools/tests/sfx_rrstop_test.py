#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sfx_rrstop_test.py — W187-B F3: Sd_AllSfxWithRRStop's own form.

THE LAW (sd_call.c:680-698): the engine has TWO all-off forms and they
differ audibly:
  Sd_AllSfxStop        (task 16 + the 20-family): SdUtKeyOffV per voice
                        — the tone's OWN release tail rings out;
  Sd_AllSfxWithRRStop  (task 17 + the 21 head): SdUtKeyOffVWithRROff
                        (smf_snd.c:1682-1705) — rr_off FIRST (ADSR 0/0 +
                        a_mode 5, smf_io.c:808-816), then the key-off:
                        the near-instant KILL (the release-rate-0
                        envelope collapses within a couple of ticks).

The old port collapsed both onto the natural-release form with a banner
claiming "the port's stop_all IS the RR form" — task 17's real call
sites (song_control.c:172 — Sd_BgmControl's stop-everything) hard-cut
in the engine but let the release tails ring in the port.

THE GATE (the sfx_dispatch_test.py fixture pattern — the synthetic room
GLB + the staged slot-0 BASE.VAB, fired through FOGPOC_SFXTEST):
  W1 task 17 cuts dead: "stop-all-rr: N voice(s) cut dead".
  W2 task 16 releases: the plain "released (Sd_AllSfxStop's plain
     form" line (the release-tail form).
  W3 the RR cut is immediate: the dumped WAV's non-silent sample count
     after a task-17 stop is SMALLER than after a task-16 stop from the
     same fire (the tail rings vs the cut) — the audible discriminator.

Usage: python3 tools/tests/sfx_rrstop_test.py   (needs the built fog_poc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from sfx_dispatch_test import BIN, BANK, boot, make_room_glb

# the slot-0 bank resolution (self-contained — the sfx_radio_test.py
# twin; BASE.VAB via $SH1_BASE_VAB, the rip dirs, or the owner's CDN)
CDN_BASE = ("https://cdn.storage-index.workers.dev/?path=%2Fsh1%2F1ST%2F"
            "BASE.VAB&download=1")


def find_base_vab():
    import urllib.request
    for c in (os.environ.get("SH1_BASE_VAB"),
              "/home/z/my-project/sh1_assets/SND/BASE.VAB",
              "/home/z/my-project/sh1_assets/1ST/BASE.VAB"):
        if c and os.path.isfile(c):
            return c, False
    try:
        dst = os.path.join(tempfile.gettempdir(), "w187_base_vab",
                           "BASE.VAB")
        if not os.path.isfile(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with urllib.request.urlopen(CDN_BASE, timeout=60) as r:
                open(dst, "wb").write(r.read())
        return dst, True
    except Exception:
        return None, False

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1



def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        return 0
    if not os.path.isfile(BANK):
        print("SKIP: no tracked bank")
        return 0
    base_src, _ = find_base_vab()
    if not base_src:
        print("SKIP: no BASE.VAB (set $SH1_BASE_VAB or stage the rip)")
        return 0
    fails = 0

    with tempfile.TemporaryDirectory(prefix="w187_rr_") as tmp:
        glb = make_room_glb(open(BANK, "rb").read(), 4149)
        glb_path = os.path.join(tmp, "room.glb")
        open(glb_path, "wb").write(glb)
        os.makedirs(os.path.join(tmp, "glbs_chara"), exist_ok=True)
        shutil.copy(glb_path, os.path.join(tmp, "glbs_chara", "room.glb"))
        os.makedirs(os.path.join(tmp, "input", "SND"), exist_ok=True)
        shutil.copy(base_src, os.path.join(tmp, "input", "SND", "BASE.VAB"))

        # fire the footstep (a BaseAudio row with the base bank staged)
        # then the stop task; 0.6 s window — task 17 FIRST so its dump
        # state is measured before the plain form's run
        logs = {}
        for task, want_line, tag in (
                (17, "stop-all-rr: ", "the RR form"),
                (16, "stop-all: ", "the plain form")):
            dump = os.path.join(tmp, f"out{task}.wav")
            rc, log = boot(tmp, "room.glb",
                           {"FOGPOC_SFXTEST": f"1311,{task}"},
                           dump, secs=0.6)
            logs[task] = log
            ok = (rc == 0 and
                  any(l.startswith(f"[sfx] {want_line.rstrip(': ')}")
                      for l in log.splitlines()))
            fails += gate(f"task {task} fires {tag} ({want_line}...)",
                          ok, f"rc={rc}")
        # W3: the audible discriminator — the port's own dump gate: the
        # RR cut kills every playing voice IMMEDIATELY, so the dump
        # path finds nothing playable ("nothing to dump"); the plain
        # form's release tail is STILL RINGING at the dump check (the
        # footstep's ADSR 0x80FF/0xDFF5 tail spans the window) and the
        # WAV is written. (The old code — both tasks the plain form —
        # wrote BOTH dumps.)
        fails += gate("the RR cut leaves nothing playable at dump time "
                      "(the near-instant kill vs the ringing tail)",
                      ("nothing to dump" in logs[17]) and
                      ("nothing to dump" not in logs[16]) and
                      os.path.isfile(os.path.join(tmp, "out16.wav")))
        # W4: the cut voice count matches the fired voice count
        l17 = next((l for l in logs[17].splitlines()
                    if l.startswith("[sfx] stop-all-rr")), "")
        fails += gate("the RR cut's voice count is the fired count",
                      "1 voice(s) cut dead" in l17, l17)

    print("=" * 72)
    if fails:
        print(f"FAILURES: {fails}")
        return 1
    print(f"ALL PASS — {len(GATES)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
