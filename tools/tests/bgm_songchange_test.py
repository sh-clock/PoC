#!/usr/bin/env python3
"""bgm_songchange_test.py — W181 (S3/BGM): the sticky map-header song change.

THE LAW (the decomp): Bgm_SongChange(bgmIdx) (bgm_update.c:361-367) writes
the map overlay header's sticky cmd — `if (bgmIdx != BgmCmd_UpdateLayers)
g_MapOverlayHdr.bgmCmd = bgmIdx;` — with NO playback change at the call site.
The consumer is the next load/boot BGM control pass (Sd_BgmControl,
song_control.c:46-89): Sd_BgmUpdate (:137-143) re-runs the map's bgmEvent
re-decision ONLY when the sticky cmd is BgmCmd_UpdateTrack — any OTHER value
overrides the map's per-room default — then Sd_ActiveBgmCheck (:91-103): the
target already playing => the seamless no-op (the music continues straight
through the cutscene end), else the stop + Sd_BgmSet.

THE CORPUS (the only two driver sites — twin overlays of one law): NURSE1
case 0's Bgm_SongChange(BgmCmd_Track4) at map7_s01_2.c:257 +
map7_s02_2.c:393, both immediately before case 1's
Bgm_CrossfadeToTrack(BgmCmd_Track4) (:261/:397): the crossfade makes Track4
current during the cutscene and the sticky write makes the post-cutscene map
KEEP it.

THIS GATE (the synthetic room — the W178 keep-song gate's form): THR0006
patched in a temp dir AS THR0006.glb (the GLB-first resolution probes the
booted GLB's own dir first — k_dmsRoom CAFE -> THR0006): the ROOM program
becomes the data-only BgmCmd_UpdateTrack form (ERFBFC's own room shape) and
the CAFE driver becomes a 1-second walk whose case 0 carries the sticky
song-change row targeting the armed song (Track9 — the real sounding
payload, the bgm_layer_test-proven form).
  1. THE FIRE: the step trace shows Bgm_SongChange(BgmCmd_Track9).
  2. THE LAW: the song plays THROUGH the walk AND past the cutscene end —
     every second of the 6 s dump carries audio (the pre-W181 law: the
     disarm's sh1_bgm_stop + the room re-parse's data-only UpdateTrack
     default = silence from the end on).
  3. THE CONTROL: the same room WITHOUT the song-change row = the old law —
     the dump goes silent after the end (the latch is what carries it).
  4. THE GUARD: a BgmCmd_UpdateLayers row latches NOTHING (bgm_update.c:363)
     — the control's silence again + the guard's own trace line.

Usage: python3 tools/tests/bgm_songchange_test.py [BIN] [ROOMS]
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


def boot(glb, wav, secs=6):
    p = subprocess.run(
        [BIN, "--glb", glb, "--cutscene", "CAFE",
         "--audio-dump", wav, "--audio-seconds", str(secs), "--verbose"],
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

    with tempfile.TemporaryDirectory(prefix="w181_") as tmp:
        js, bin_data = glb_json_and_bin(SRC)
        sh = js["scenes"][0]["extras"]["SH1X"]
        # the SH1X.cutscenes DRIVER embed (the DMS-side table the synthetic
        # walk below patches — a DIFFERENT embed from audio.cutscenes): a
        # vintage corpus GLB carries the audio programs (CAFE's Track9
        # payload) but predates the driver embed, and the sh["cutscenes"]
        # patch below would KeyError (a crash, not a verdict) — SKIP the
        # same way the THR0006-absent corpus skips.
        if not isinstance(sh.get("cutscenes"), dict) or \
                "CAFE" not in sh["cutscenes"]:
            print("SKIP: the corpus THR0006 carries no SH1X.cutscenes "
                  "driver embed (the CAFE DMS driver block)")
            sys.exit(0)
        aud = sh["audio"]
        cafe_bgm = (aud.get("cutscenes") or {}).get("CAFE", {}).get("bgm")
        check("the source room carries CAFE's sounding Track9 payload",
              bool(cafe_bgm and cafe_bgm.get("src", {}).get("kdt") == "E.KDT"
                   and cafe_bgm.get("events")),
              "kdt=%s events=%d" % ((cafe_bgm or {}).get("src", {}).get("kdt"),
                                    len((cafe_bgm or {}).get("events") or [])))
        if fails:
            print("\nFAILURES (%d): %s" % (len(fails), "; ".join(fails)))
            sys.exit(1)

        # the data-only UpdateTrack ROOM program (ERFBFC's own room shape:
        # bgmCmd BgmCmd_UpdateTrack, NO src payload — the ripper's own
        # data-only form for the 8 W178 programs)
        aud["bgm"] = {
            "schema": "w99-bgm-1",
            "src": {"bgmEvent": "Map_RoomBgmInit",
                    "bgmCmd": "BgmCmd_UpdateTrack", "bgmIdx": 1,
                    "task": None, "kdt": None, "vab": None, "kdtRow": None,
                    "vabRow": None, "layerChannels": None,
                    "layerFlags": None, "fadeSpeed": 0.1,
                    "channelSetIdx": None},
            "events": [],
        }
        # the CUTSCENE keeps CAFE's real payload program (its own Track9
        # song — the armed identity the sticky row must target)
        aud["cutscenes"] = {"CAFE": (aud.get("cutscenes") or {})["CAFE"]}

        def synth_driver(track):
            """the 1-second walk: one autoAdvance timer row at step 0 + the
            sticky song-change row (the engine's NURSE1 case-0/1 shape in
            miniature: the write at case 0, the walk ends one step later)"""
            drv = {"rows": [{"fromQ12": 0, "rateQ12": 4096, "capQ12": 4096}],
                   "anims": [], "mapAnm": None,
                   "timerSteps": [{"step": 0, "fromQ12": 0,
                                   "rateQ12": 40960, "capQ12": 4096,
                                   "clampToEnd": True, "autoAdvance": True,
                                   "handMin": False, "floorQ12": -1,
                                   "fnGroup": 0}]}
            if track is not None:
                drv["songChanges"] = [{"step": 0, "fnGroup": 0,
                                       "track": track}]
            return drv

        # 1+2. THE LAW: the sticky row latches the armed song past the end
        sh["cutscenes"]["CAFE"]["driver"] = synth_driver("BgmCmd_Track9")
        probe = os.path.join(tmp, "THR0006.glb")   # the GLB-first dir probe
        write_glb(probe, js, bin_data)
        wav = os.path.join(tmp, "law.wav")
        rc, out = boot(probe, wav, secs=6)
        pk = peaks_per_sec(wav) if rc == 0 and os.path.isfile(wav) else []
        check("the sticky row fires: Bgm_SongChange(BgmCmd_Track9)",
              rc == 0 and "step 0: Bgm_SongChange(BgmCmd_Track9)" in out,
              "rc=%d" % rc)
        check("the keep law: the song plays through the cutscene end "
              "(0 silent s of %d; the pre-W181 law silenced it at the "
              "end)" % len(pk),
              rc == 0 and len(pk) == 6 and all(p > 0 for p in pk),
              "peaks=%s rc=%d" % (pk, rc))
        check("the restore's sticky form (the ended edge)",
              rc == 0 and "restored (the sticky song-change form" in out)

        # 3. THE CONTROL: no song-change row = the old law (the room's
        #    data-only re-parse: silence after the end)
        sh["cutscenes"]["CAFE"]["driver"] = synth_driver(None)
        write_glb(probe, js, bin_data)
        wav2 = os.path.join(tmp, "control.wav")
        rc2, out2 = boot(probe, wav2, secs=6)
        pk2 = peaks_per_sec(wav2) if rc2 == 0 and os.path.isfile(wav2) else []
        post = pk2[3:]
        check("the control: WITHOUT the row the end restores the data-only "
              "room program (silence from the end on)",
              rc2 == 0 and len(pk2) == 6 and any(p > 0 for p in pk2[:3])
              and all(p == 0 for p in post),
              "peaks=%s rc=%d" % (pk2, rc2))

        # 4. THE GUARD: BgmCmd_UpdateLayers latches nothing (bgm_update.c:363)
        sh["cutscenes"]["CAFE"]["driver"] = synth_driver(
            "BgmCmd_UpdateLayers")
        write_glb(probe, js, bin_data)
        wav3 = os.path.join(tmp, "guard.wav")
        rc3, out3 = boot(probe, wav3, secs=6)
        pk3 = peaks_per_sec(wav3) if rc3 == 0 and os.path.isfile(wav3) else []
        check("the guard: Bgm_SongChange(BgmCmd_UpdateLayers) writes "
              "nothing (bgm_update.c:363) — the control's silence",
              rc3 == 0 and "the engine's own no-write guard" in out3
              and len(pk3) == 6 and all(p == 0 for p in pk3[3:]),
              "peaks=%s rc=%d" % (pk3, rc3))

    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        sys.exit(1)
    print("ALL PASS — the W181 sticky song-change law (bgm_update.c:361-367 "
          "+ song_control.c:46-103)")


if __name__ == "__main__":
    main()
