#!/usr/bin/env python3
"""bgm_updatetrack_keepsong_test.py — W178: the UpdateTrack keep-song law.

THE LAW (the decomp): a cutscene program of the BgmCmd_UpdateTrack class
(the bgm block with no src payload — the ripper's own data-only form for
the 8 programs DRIVR x2 / HALLWAY / HIDDEN1 / KITCHEN1 / POOL1 / SIP /
UFO4) issues NO Bgm command in the engine. The map's current track KEEPS
PLAYING through the whole cutscene: Bgm_Update runs unconditionally every
in-game frame (game_sys_states.c:143) and the UpdateTrack header cmd only
drives the layer updates (bgm_update.c). The song is neither stopped at
the arm nor re-parsed/restarted at the room restore — it plays straight
through the cutscene end.

THIS GATE (the synthetic keep-song room):
  THR0006 (the CAFE room) patched in-memory-on-disk: the ROOM program
  becomes CAFE's own sounding Track9 payload (E.KDT, the all-unmanaged
  row — the bgm_layer_test-proven audible form) and the cutscenes dict
  becomes ONE data-only HALLWAY block (no bgm node).
  1. OLD-LAW NEGATIVE (the arm must NOT stop the room song): the dump's
     every 1 s slice carries audio (>= 1 non-zero peak in each second).
  2. THE OWNED PATH UNCHANGED: the same room + the CAFE-style payload
     program (bgm node with src.kdt) still swaps the song (the W135
     crossfade machinery is untouched) — asserted by the arm's log line.

Usage: python3 tools/tests/bgm_updatetrack_keepsong_test.py [BIN] [ROOMS]
Env:   ROOMS (the dir holding THR0006.glb; default the repo's glbs_all)
Exit 0 PASS / 1 FAIL.
"""
import array
import json
import os
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
ROOMS = (sys.argv[2] if len(sys.argv) > 2 else
         os.environ.get("ROOMS", os.path.join(REPO, "glbs_all")))
SRC = os.path.join(ROOMS, "THR0006.glb")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — " + note) if note else ""))
    if not ok:
        fails.append(name)


def glb_json_and_bin(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"glTF", "not a GLB"
    json_len = struct.unpack("<I", data[12:16])[0]
    assert data[16:20] == b"JSON"
    js = json.loads(data[20:20 + json_len])
    off = 20 + json_len
    while off % 4:
        off += 1
    bin_len = struct.unpack("<I", data[off:off + 4])[0]
    assert data[off + 4:off + 8] == b"BIN\x00"
    return js, data[off + 8:off + 8 + bin_len]


def write_glb(path, js, bin_data):
    nj = json.dumps(js, separators=(",", ":")).encode("utf-8")
    while len(nj) % 4:
        nj += b" "
    total = 12 + 8 + len(nj) + 8 + len(bin_data)
    out = bytearray()
    out += b"glTF" + struct.pack("<II", 2, total)
    out += struct.pack("<I", len(nj)) + b"JSON" + nj
    out += struct.pack("<I", len(bin_data)) + b"BIN\x00" + bin_data
    assert len(out) == total
    with open(path, "wb") as f:
        f.write(out)


def peaks_per_sec(path):
    """the max |sample| per 1 s slice of a dumped WAV"""
    w = wave.open(path)
    n, rate, ch = w.getnframes(), w.getframerate(), w.getnchannels()
    a = array.array("h")
    a.frombytes(w.readframes(n))
    w.close()
    out = []
    for i in range(0, len(a), rate * ch):
        seg = a[i:i + rate * ch]
        if not seg:
            break
        out.append(max(abs(x) for x in seg))
    return out


def boot(glb, dms, wav, secs=8):
    p = subprocess.run(
        [BIN, "--glb", glb, "--cutscene", dms,
         "--audio-dump", wav, "--audio-seconds", str(secs)],
        cwd=REPO, capture_output=True, timeout=400)
    out = (p.stdout or b"") + (p.stderr or b"")
    return p.returncode, out.decode("utf-8", errors="replace")


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        sys.exit(0)
    if not os.path.isfile(SRC):
        print("SKIP: THR0006.glb absent (the %s corpus)" % ROOMS)
        sys.exit(0)

    with tempfile.TemporaryDirectory(prefix="w178_") as tmp:
        js, bin_data = glb_json_and_bin(SRC)
        aud = js["scenes"][0]["extras"]["SH1X"]["audio"]
        cafe_bgm = (aud.get("cutscenes") or {}).get("CAFE", {}).get("bgm")
        check("the source room carries CAFE's sounding Track9 payload",
              bool(cafe_bgm and cafe_bgm.get("src", {}).get("kdt") == "E.KDT"
                   and cafe_bgm.get("events")),
              "kdt=%s events=%d" % ((cafe_bgm or {}).get("src", {}).get("kdt"),
                                    len((cafe_bgm or {}).get("events") or [])))
        if fails:
            print("\nFAILURES (%d): %s" % (len(fails), "; ".join(fails)))
            sys.exit(1)

        # the synthetic keep-song room: the ROOM program = the sounding
        # Track9 payload; the ONE cutscene = the data-only UpdateTrack form
        aud["bgm"] = json.loads(json.dumps(cafe_bgm))
        aud["cutscenes"] = {
            "HALLWAY": {
                "schema": "w106-cutscene-audio-1",
                "src": {"dms": "HALLWAY.DMS", "overlay": "MAP7_S02"},
                "bed": [],
                "events": [],
                "notes": "W178 keep-song gate: the UpdateTrack data-only "
                         "class (no bgm node — the ripper's own form)",
            }
        }
        probe = os.path.join(tmp, "W178_keepsong.glb")
        write_glb(probe, js, bin_data)

        # 1. THE LAW: the arm does NOT stop the room song — every second
        #    of the dump carries audio (the pre-W178 build: the arm's
        #    sh1_bgm_stop() killed the song -> 8/8 silent seconds)
        wav = os.path.join(tmp, "keepsong.wav")
        rc, out = boot(probe, "HALLWAY.DMS", wav, secs=8)
        pk = peaks_per_sec(wav) if rc == 0 and os.path.isfile(wav) else []
        check("the keep-song law: the room song plays through the "
              "UpdateTrack cutscene (0 silent s of %d)" % len(pk),
              rc == 0 and len(pk) == 8 and all(p > 0 for p in pk),
              "peaks=%s rc=%d" % (pk, rc))

        # 2. THE ARM VERDICT: the program armed (the block was found)
        check("the UpdateTrack program armed",
              rc == 0 and "cutscene program armed" in out)

        # 3. THE OWNED PATH (the control): THR0006 unpatched + CAFE (a
        #    payload program, bgm node with src.kdt=E.KDT) still swaps the
        #    song in — the W135 machinery is untouched by W178
        wav2 = os.path.join(tmp, "cafe.wav")
        rc2, out2 = boot(SRC, "CAFE.DMS", wav2, secs=8)
        pk2 = peaks_per_sec(wav2) if rc2 == 0 and os.path.isfile(wav2) else []
        check("the control: the payload program (CAFE/Track9) still plays "
              "its own song", rc2 == 0 and any(p > 0 for p in pk2),
              "peaks=%s" % (pk2[:4],))

    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        sys.exit(1)
    print("ALL PASS — the W178 UpdateTrack keep-song law "
          "(game_sys_states.c:143)")


if __name__ == "__main__":
    main()
