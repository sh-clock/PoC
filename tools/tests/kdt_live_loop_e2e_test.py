#!/usr/bin/env python3
"""kdt_live_loop_e2e_test.py — W234 GATE 2: the NRPN loop E2E + the
hostile-stub rejects.

THE LAWS (the decomp, src/bodyprog/libsd/):
  smf_mid.c:931-973  the loop capture/jump: flag 2 captures EVERY
      track's (data_loc, delta, hosei, eof, status) AFTER the marker
      tick's batch read+decremented the next delta — the saved pair
      reproduces the exact mid-tick state, so the loop-start tick's
      events do NOT replay (the (startTick, endTick] law); flag 1
      jumps every track (song-global), loop_count 127 = infinite,
      per-track eof stays dead; CC6 while nrpn_msb == 0x14 sets the
      count (the finite-loop law, smf_mid.c:511-528).
  smf_main.c:131-157 + smf_mid.c:873-887  the tick law: 600*tempo2/256
      Hz — the loop cycles at the tempo-true rate, zero drift.

THE GATE (A2.KDT: loop 0..14398, tempo2 122 → 285.9375 Hz, 50.3535 s
per cycle; UFO.KDT: the duplicated-body file — size_4 170 < the 256-B
file, the walk bounds by the header, the 86-B tail never plays):
  1. A2 plays PAST its first loop at the tempo-true rate (>= 2 jumps,
     each at n*50.3535 s +- 1.5).
  2. No double-fired marker-tick events: every pass-2 event carries
     tick > startTick (0) — the start-marker batch never replays.
  3. The 600 s session cap still stops the walk (the viewer
     convenience, BGM_SESSION_CAP — the engine loops forever).
  4. UFO.KDT's walk bounds by tr_size/size_4, not the file length: the
     pass-1 event count == the bake's (no duplicated-body events).
  5. The hostile stubs reject-not-crash (the W102 A6-F1 precedent):
     a bad magic, a tr_size overflow, size_4 > kdtBytes, tracks > 32,
     and the minimum-tempo law (tempo2 = 2 — the 0x47 law's floor; the
     defensive tempo2 >= 1 clamp is logged when a hostile operand
     would stall the clock — unreachable through the law itself).

Usage: python3 tools/tests/kdt_live_loop_e2e_test.py [BIN]
Exit 0 PASS / 1 FAIL.
"""
import base64
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
SND = os.path.join(REPO, "input", "SND")
sys.path.insert(0, os.path.join(REPO, "tools"))
from kdt_bgm import KdtBank, tick_hz  # noqa: E402
from kdt_live_law_test import (glb_json_and_bin, write_glb, synth_glb,  # noqa: E402
                               boot, parse_trace)

A2_CYCLE_S = 14398 / (600.0 * 122 / 256.0)   # 50.3535 s (the tempo law)

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def make_stub_kdt(tracks=1, tr_sizes=None, body=b"\x00\xff\xff",
                  magic=b"KDT1", size_4=None, division=480):
    tr_sizes = tr_sizes if tr_sizes is not None else [len(body)]
    hdr = magic + struct.pack("<III", 0, division, tracks)
    n = min(tracks, 32) if magic == b"KDT1" else 32
    hdr += b"".join(struct.pack("<H", s) for s in (tr_sizes + [0] * 32)[:n])
    data_start = 16 + n * 2 if magic == b"KDT1" else 0x50
    blob = hdr + b"\x00" * (data_start - len(hdr)) + body
    if size_4 is None:
        size_4 = data_start + sum(tr_sizes)
    blob = blob[:4] + struct.pack("<I", size_4) + blob[8:]
    return blob


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        sys.exit(0)
    if not os.path.isdir(SND):
        print("SKIP: input/SND absent")
        sys.exit(0)
    with tempfile.TemporaryDirectory(prefix="w234e2e_") as tmp:
        # ---- 1-2. A2: past the first loop, the tempo-true rate ------
        a2 = os.path.join(tmp, "A2.glb")
        synth_glb(os.path.join(SND, "A2.KDT"),
                  os.path.join(SND, "A2.VAB"), a2)
        p = boot(a2, 99, 115, tmp)
        evs, vos, jumps, walk = parse_trace((p.stdout or "") +
                                            (p.stderr or ""))
        check("A2 boots + the walk line", walk is not None,
              "rc=%d" % p.returncode)
        check("A2 plays past its first loop (>= 2 jumps in 115 s)",
              len(jumps) >= 2, "jumps=%d %s" % (len(jumps), jumps[:4]))
        ratebad = ""
        for i, step in enumerate(jumps[:4]):
            sec = step / 600.0
            want = (i + 1) * A2_CYCLE_S
            if abs(sec - want) > 1.5:
                ratebad += " jump%d %.2fs != %.2fs;" % (i + 1, sec, want)
        check("A2 the tempo-true rate (600*122/256 Hz, zero drift)",
              not ratebad, ratebad or "cycle=%.4f s" % A2_CYCLE_S)
        p2 = [r for r in evs if r["p"] == 2]
        p1 = [r for r in evs if r["p"] == 1]
        check("A2 pass-2 events exist (the loop body replays)",
              len(p2) > 100, "pass2=%d pass1=%d" % (len(p2), len(p1)))
        mint = min((r["t"] for r in p2), default=-1)
        check("A2 no double-fired marker-tick events (the "
              "(startTick, endTick] law — tick 0 never replays)",
              mint >= 1, "min pass-2 tick=%d" % mint)
        # the pass-2 body == the pass-1 body at the same keys
        from kdt_live_law_test import groups
        g1 = groups(p1)
        g2 = groups(p2)
        bad = [k for k in g2 if k in g1 and g2[k] != g1[k]]
        missing = len([k for k in g1 if k[1] > 0 and k not in g2])
        check("A2 pass-2 body == pass-1 body at the same (track,tick)",
              not bad and missing == 0,
              "diff=%d missing=%d" % (len(bad), missing))

        # ---- 3. the 600 s session cap --------------------------------
        p = boot(a2, 99, 620, tmp)
        evs, vos, jumps, walk = parse_trace((p.stdout or "") +
                                            (p.stderr or ""))
        secs = float(walk.split("secs=")[1].split()[0]) if walk else -1
        loops = int(walk.split("loops=")[1].split()[0]) if walk else -1
        playing = int(walk.split("playing=")[1]) if walk else -1
        check("the 600 s session cap stops the infinite walk",
              595.0 < secs <= 606.0 and playing == 0 and loops >= 11,
              "secs=%.1f loops=%d playing=%d" % (secs, loops, playing))

        # ---- 4. UFO: bound by tr_size, not the file length -----------
        ufo = os.path.join(tmp, "UFO.glb")
        synth_glb(os.path.join(SND, "UFO.KDT"),
                  os.path.join(SND, "UFO.VAB"), ufo)
        p = boot(ufo, 1, 60, tmp)
        evs, vos, jumps, walk = parse_trace((p.stdout or "") +
                                            (p.stderr or ""))
        bank = KdtBank(os.path.join(SND, "UFO.KDT"))
        want = len(bank.events)
        got = len([r for r in evs if r["p"] == 1])
        check("UFO the duplicated-body bounds by tr_size (the pass-1 "
              "count == the bake's; the 86-B tail never walks)",
              got == want, "live=%d bake=%d (file 256 B, size_4 170)" %
              (got, want))

        # ---- 5. the hostile stubs reject-not-crash -------------------
        vab = open(os.path.join(SND, "A2.VAB"), "rb").read()
        cases = []
        cases.append(("bad magic",
                      make_stub_kdt(magic=b"XXXX"), True))
        cases.append(("tr_size overflow",
                      make_stub_kdt(tr_sizes=[0x7FFF]), True))
        cases.append(("size_4 > kdtBytes",
                      make_stub_kdt(size_4=0x7FFFFFF0), False))
        cases.append(("tracks > 32 (the cap law, smf_mid.c:271-274)",
                      make_stub_kdt(tracks=40,
                                    tr_sizes=[2] * 40), False))
        cases.append(("the minimum tempo law (tempo2 = 2, the 0x47 "
                      "floor — no stall)",
                      make_stub_kdt(body=b"\x00\xc7\x00\xff\xff"),
                      False))
        for label, kdt, want_reject in cases:
            glb = os.path.join(tmp, "stub.glb")
            synth_glb(os.path.join(SND, "A2.KDT"),
                      os.path.join(SND, "A2.VAB"), glb,
                      kdt_bytes=kdt, vab_bytes=vab)
            p = boot(glb, 1, 5, tmp)
            out = (p.stdout or "") + (p.stderr or "")
            n_evs = out.count("[kdtlive] ev ")
            rejected = ("REJECTED" in out) or ("clamped" in out) or n_evs == 0
            ok = p.returncode == 0 and (rejected if want_reject else True)
            check("stub: %s — reject-not-crash" % label, ok,
                  "rc=%d rejected=%s evs=%d" %
                  (p.returncode, rejected, n_evs))

    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        sys.exit(1)
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
