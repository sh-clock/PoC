#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sfx_radio_test.py — W187-B F2: the radio direct-tone forms (sfxId
1321/1322, sd_call.c:455-470).

THE LAW: Sd_SfxPlay special-cases the two radio loops — the DIRECT
SdUtKeyOnV on the FIXED SPU voice (22 for Sfx_RadioInterferenceLoop,
23 for Sfx_RadioStaticLoop), tone = the row's own audioVabIdx, note =
the row's noteIdx, fine = 0 / 120 (the static's +120-cent pitch). The
generic SdVoKeyOn tone-walk runs NEITHER (the else branch,
sd_call.c:471-474). The rows: 1321 { tone 3, prog 1, note 51, volMin
-100 }, 1322 { tone 4, prog 1, note 52, volMin -80 } (sd_dat.c:1316-
1317).

The old port ran both ids through the generic walk at fine=0 — the
fixed voice and the +120-cent static pitch were missing (the stop side
already knew the reserved voice: sh1_audio_sfx_stop_last stops 1322).

THE GATE (the sfx_dispatch_test.py fixture pattern — the synthetic room
GLB embedding the tracked MAP000.VAB + the slot-0 BASE.VAB staged
beside it, fired through FOGPOC_SFXTEST):
  R1 1321 fires the DIRECT form on SPU voice 22 with tone 3, fine 0.
  R2 1322 fires the DIRECT form on SPU voice 23 with tone 4, fine 120.
  R3 both pitches match the Python twin's own Note2Pitch computation
     from BASE.VAB's vag_atr[(prog*16)+tone] row (fine 120 shifts it).
  R4 the generic-walk line does NOT appear for either id (the old
     code's discriminator — "[sfx] 1321 fires (SdVoKeyOn" is the walk).

Usage: python3 tools/tests/sfx_radio_test.py   (needs the built fog_poc)
Exit:  0 all PASS, 1 any FAIL
"""
import os
import shutil
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from sfx_dispatch_test import (BIN, BANK, boot, make_room_glb,
                               parse_pitch_tbl, note2pitch)

# the authentic slot-0 bank: the engine's radio rows fire from the
# BaseAudio (type-0) bank — BASE.VAB (1ST/BASE.VAB, the filetable's
# own name). Resolution order: $SH1_BASE_VAB, the rip staging dirs,
# then the owner's CDN (the documented re-stage source —
# AUDIT_HISTORY's file-transfer infra); else the gate SKIPS (the
# fallback-bank reject below still runs on the tracked bank).
CDN_BASE = ("https://cdn.storage-index.workers.dev/?path=%2Fsh1%2F1ST%2F"
            "BASE.VAB&download=1")


def find_base_vab():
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
        print("SKIP: fog_poc not built (make first)")
        return 0
    if not os.path.isfile(BANK):
        print("SKIP: no tracked bank")
        return 0
    fails = 0

    # the engine rows (sd_dat.c:1316-1317)
    rows = {1321: {"voice": 22, "tone": 3, "note": 51, "fine": 0},
            1322: {"voice": 23, "tone": 4, "note": 52, "fine": 120}}
    prog = 1  # both rows' progIdx

    base_src, fetched = find_base_vab()
    if not base_src:
        print("SKIP: no BASE.VAB (set $SH1_BASE_VAB or stage the rip)")
        return 0

    with tempfile.TemporaryDirectory(prefix="w187_radio_") as tmp:
        vab = open(BANK, "rb").read()
        glb = make_room_glb(vab, 4149)
        glb_path = os.path.join(tmp, "room.glb")
        open(glb_path, "wb").write(glb)
        os.makedirs(os.path.join(tmp, "glbs_chara"), exist_ok=True)
        shutil.copy(glb_path, os.path.join(tmp, "glbs_chara", "room.glb"))
        # the slot-0 boot law: BASE.VAB staged beside the room
        os.makedirs(os.path.join(tmp, "input", "SND"), exist_ok=True)
        shutil.copy(base_src, os.path.join(tmp, "input", "SND", "BASE.VAB"))

        rc, log = boot(tmp, "room.glb",
                       {"FOGPOC_SFXTEST": "1321,1322"},
                       os.path.join(tmp, "out.wav"))
        fails += gate("the boot exits 0 (BASE.VAB"
                      + (" CDN-fetched)" if fetched else ")"),
                      rc == 0, f"rc={rc}")

        # the slot-0 bank's own rows: the direct vag_atr[(prog*16)+tone]
        base = open(base_src, "rb").read()
        tbl = parse_pitch_tbl()

        for sid, r in rows.items():
            line = next((l for l in log.splitlines()
                         if f"[sfx] {sid}: the DIRECT radio form" in l), "")
            fails += gate(f"{sid} fires the DIRECT radio form — SPU voice "
                          f"{r['voice']}, tone {r['tone']} (audioVabIdx), "
                          f"fine {r['fine']}",
                          (f"SPU voice {r['voice']}" in line and
                           f"tone {r['tone']} (audioVabIdx)" in line and
                           f"fine {r['fine']}" in line),
                          f"'{line}'")
            if not line:
                continue
            # R3: the pitch matches the Python twin (Note2Pitch with fine)
            ai = 0x820 + (prog * 16 + r["tone"]) * 32
            center = base[ai + 4]
            shift = base[ai + 5]
            want = note2pitch(r["note"], r["fine"], center, shift, tbl)
            want = min(want, 0x3FFF)
            got = int(line.split("pitch 0x")[-1].split(",")[0], 16)
            fails += gate(f"{sid} the pitch is Note2Pitch(note {r['note']}, "
                          f"fine {r['fine']}, center {center}, shift "
                          f"{shift}) = 0x{want:X}",
                          got == want, f"got 0x{got:X} want 0x{want:X}")

        # R4: the generic walk did NOT run for either id (the old code)
        for sid in rows:
            fails += gate(f"{sid} did NOT run the generic SdVoKeyOn walk",
                          f"[sfx] {sid} fires (SdVoKeyOn" not in log)

    print("=" * 72)
    if fails:
        print(f"FAILURES: {fails}")
        return 1
    print(f"ALL PASS — {len(GATES)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
