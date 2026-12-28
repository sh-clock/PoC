#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sfx_keyon2gate_test.py — W187-B F5: SdUtKeyOnV's direct-index min/max
re-gate (smf_snd.c:1411-1418).

THE LAW: SdVoKeyOn walks the program's tones with the COMPACTED index
(vag_atr[(c*16)+tone], c = the count of non-empty programs before the
target — smf_snd.c:1252), then calls SdUtKeyOnV per in-range tone, which
re-reads the DIRECT index (vag_atr[(prog*16)+tone], :1411) and gates
BOTH:
  vag == 0                                        (:1413 -> -1)
  note >= min && max >= note                      (:1418 -> NO_VALUE)
On a WELL-formed bank (every earlier program carries tones, c == prog)
the two indices coincide and the re-gate is a no-op. On an ILL-FORMED
bank (an earlier program with tones == 0, c != prog) a tone whose
compacted atr covers the note but whose DIRECT atr does not is SKIPPED
by the engine — the old port fired it (the comment claimed "the quirk
is ported verbatim" while only the index arithmetic was).

THE GATE (a crafted ill-formed bank — the W118 header law + the real
ADPCM body of the tracked MAP000.VAB's first VAG):
  K1 the bank parses (ps=2, the closure holds).
  K2 the fire: Sfx row 1323 (prog 1, note 54, type 0) through the
     ambient-fallback bank — the walk's gate atr (index 0: min 40,
     max 60, covers 54) passes but the DIRECT atr (index 16: min 10,
     max 20, rejects 54) kills the tone -> the no-fire REJECT line.
     The OLD code fired 1 voice here (the discriminator).
  K3 the well-formed control: the same bank with prog 0 given one tone
     (c == prog — both indices coincide, min/max both covering) fires.

Usage: python3 tools/tests/sfx_keyon2gate_test.py  (needs the built fog_poc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from sfx_dispatch_test import BIN, BANK, boot, make_room_glb

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def make_illformed_vab(body, wellformed=False):
    """ps=2 programs: prog0 { tones 0 (or 1 for the control) }, prog1
    { tones 1 }. VagAtr[32]: index 0 (the compacted gate for prog1's
    tone 0 when c=0) covers note 54; index 16 (the DIRECT atr for
    prog1 tone 0) rejects it (min 10, max 20) — in the well-formed
    control, c=1 and index 16 IS the gate (both cover)."""
    ps, vs = 2, 1
    vh = 0xA20 + ps * 0x200
    body_len = len(body) & ~7
    fsize = vh + body_len
    buf = bytearray(vh + body_len)
    buf[0:4] = b"pVAB"
    struct.pack_into("<I", buf, 0x0C, fsize)
    struct.pack_into("<H", buf, 0x12, ps)   # ps
    struct.pack_into("<H", buf, 0x14, 16)   # ts
    struct.pack_into("<H", buf, 0x16, vs)  # vs
    buf[0x18] = 127                         # mvol
    # ProgAtr[2] @ 0x20: {tones, mvol, ...}, 16 bytes each
    p0 = 0x20
    buf[p0] = 1 if wellformed else 0        # prog0 tones
    buf[0x20 + 16] = 1                      # prog1 tones
    # VagAtr[32] @ 0x820 (ps*16 entries, 32 bytes each)
    a = 0x820
    # index 0 — the COMPACTED gate atr (c=0 for the ill-formed bank):
    # vag 1, min 40, max 60 (covers note 54), adsr = a simple pair
    struct.pack_into("<H", buf, a + 22, 1)  # vag
    buf[a + 6] = 40                         # min
    buf[a + 7] = 60                         # max
    buf[a + 4] = 60                         # center
    buf[a + 5] = 0                          # shift
    struct.pack_into("<H", buf, a + 16, 0x80FF)  # adsr1
    struct.pack_into("<H", buf, a + 18, 0xDFF5)  # adsr2
    # index 16 — the DIRECT atr (prog1 tone0):
    d = a + 16 * 32
    struct.pack_into("<H", buf, d + 22, 1)
    if wellformed:
        # the control: the direct atr ALSO covers (c == prog anyway)
        buf[d + 6], buf[d + 7] = 40, 60
    else:
        # the ill-formed case: the direct atr REJECTS note 54
        buf[d + 6], buf[d + 7] = 10, 20
    buf[d + 4], buf[d + 5] = 60, 0
    struct.pack_into("<H", buf, d + 16, 0x80FF)
    struct.pack_into("<H", buf, d + 18, 0xDFF5)
    # the size table @ 0x820 + ps*0x200: size[0]=0, size[1]=body_len/8
    sz = 0x820 + ps * 0x200
    struct.pack_into("<H", buf, sz, 0)
    struct.pack_into("<H", buf, sz + 2, body_len // 8)
    # the VAG body
    buf[vh:vh + body_len] = body[:body_len]
    return bytes(buf)


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        return 0
    if not os.path.isfile(BANK):
        print("SKIP: no tracked bank")
        return 0
    fails = 0

    # a real ADPCM body: the tracked bank's first VAG
    src = open(BANK, "rb").read()
    src_ps = struct.unpack_from("<H", src, 0x12)[0]
    src_vh = 0xA20 + src_ps * 0x200
    # the tracked bank's first REAL VAG body (VAG numbering starts at
    # 1 — size[0] is the unused slot, 0 blocks)
    ssz = 0x820 + src_ps * 0x200
    n1 = struct.unpack_from("<H", src, ssz + 2)[0]
    body = src[src_vh:src_vh + n1 * 8]

    with tempfile.TemporaryDirectory(prefix="w187_k2_") as tmp:
        for tag, well in (("ill", False), ("well", True)):
            vab = make_illformed_vab(body, well)
            glb = make_room_glb(vab, 4149)
            glb_path = os.path.join(tmp, f"room_{tag}.glb")
            open(glb_path, "wb").write(glb)
            os.makedirs(os.path.join(tmp, f"g_{tag}"), exist_ok=True)
            shutil.copy(glb_path, os.path.join(tmp, f"g_{tag}",
                                               "room.glb"))
            rc, log = boot(os.path.join(tmp, f"g_{tag}"), "room.glb",
                           {"FOGPOC_SFXTEST": "1323"},
                           os.path.join(tmp, f"o_{tag}.wav"))
            if tag == "ill":
                fails += gate("K1/K2 the ill-formed bank: the DIRECT "
                              "re-gate rejects (smf_snd.c:1418 — no "
                              "voice fired)",
                              rc == 0 and
                              "1323 REJECT: no tone of program 1 covers "
                              "note 54" in log and
                              "1323: 1 voice(s) fired" not in log)
            else:
                fails += gate("K3 the well-formed control (c == prog): "
                              "the tone fires (both indices cover)",
                              rc == 0 and
                              "1323: 1 voice(s) fired" in log)

    print("=" * 72)
    if fails:
        print(f"FAILURES: {fails}")
        return 1
    print(f"ALL PASS — {len(GATES)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
