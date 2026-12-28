#!/usr/bin/env python3
"""embed_song_payload.py — W117: embed the 4658 ending-credits song payload
into HERO.glb (the one data-only voiceline row).

THE LAW (every claim cited):
  * The row: gSDXATable[562] (sd_dat.c) — SD_Call(4658) = Sfx_XaAudio562,
    the UFO ending's credits song (map6_s02_2.c:773, func_800D0500 case 17;
    audioLength 10404 ticks = 173.4 s).  The call site is a STATE-MACHINE
    row (the UFO ending chain — the W117 map-event playback port fires it
    at the machine's own case-17 time).
  * The embed law: the ripper's own decode_voice_line (tools/ilm2gltf.py:
    251-332) — the lossless twin payload {wav: the 37800 Hz stereo
    SwanStation decode, wav44: the 44100 Hz zigzag output-stage form the
    player consumes, xaBytes: the raw 2304 B/sector sound-group bytes}.
    The GLB conversion left the row data-only at ilm2gltf.py:353-373 (the
    `engineTicks > 3600` song-class gate, "to keep the corpus sane").
  * THE SOURCE XA IS LOCAL: the row's xaFile = 35_26008
    (g_FileXaLoc[7] = 0x1096F, file_table.USA.inc) — one of the 4 voice XA
    files staged in the local rip (/home/z/my-project/riptest/game-rip/XA/)
    and the repo's input/xa/.  The stream law: file=1 chan=0 sector=0
    (the drive filter delivers the whole chan-0 stream: 3205 sectors at
    EOF — under the 10404-tick budget round(10404*0.3125) = 3251).

THE PATCH: a SURGICAL byte replacement inside the GLB's JSON chunk — the
4658 row's `"payload":null,"payloadNote":"song-class XA ..."` substring is
replaced by the full payload dict (the exact key order of
decode_voice_line's emission); every other byte of the ~50 MB JSON is
untouched.  The GLB is rewritten [12B header (total length fixed)] +
[JSON chunk (new length)] + [BIN chunk (bytes verbatim, offset shifted)].

Usage:
  python3 tools/tests/embed_song_payload.py --glb HERO.glb \
      --rip /home/z/my-project/riptest/game-rip/XA/35_26008 [--decomp DIR]
Exit 0 on success (idempotent: an already-embedded row is verified, not
re-embedded).
"""
import argparse
import base64
import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, TOOLS)
from xa_adpcm import (XaRip, parse_gsd_xa_table, wav_bytes,  # noqa: E402
                      resample_44100)

DECOMP_DEFAULT = "/home/z/my-project/repos/silent-hill-decomp"
SFX = 4658
ROW = SFX & 0xFFF            # gSDXATable[562], sd_call.c:830's & 0xFFF law

# the payload dict — the EXACT key order of ilm2gltf.py's decode_voice_line
# emission (tools/ilm2gltf.py:300-331), so the patched GLB is byte-stylistic
# with the ripper's own rows.
WAV44_LAW = ("CDROM::ResampleXAADPCM (cdrom.cpp:2192-2237) + ZigZagInterpolate"
             " (:2183-2190) + s_zigzag_table (:2160-2181) — the 37800->44100 "
             "(44100/37800 = 7/6) zigzag resample, the byte stream the drive "
             "hands the SPU serial input; the player consumes this form at "
             "pitch 0x1000")
DECODE_LAW = ("tools/xa_adpcm.py — SwanStation cd_xa.cpp:10-65 "
              "DecodeXA_ADPCMChunk (filter tables :7-8, the trunc-/64 "
              "predictor :55), DecodeADPCMSector :83-106, the stream filter "
              "law cdrom.cpp:2260-2283; the raw payload = the 18x128B sound "
              "groups per sector (+24), re-decodable with the same law")
XABYTES_LAW = ("raw XA-ADPCM sound-group bytes, base64 — the byte-exact game "
               "payload (the vagBytes twin law); one sector = 2304 B = 2016 "
               "stereo frames at 37800 Hz")
W117_NOTE = ("the W117 embed: the song-class data-only row's payload embedded "
             "from the LOCAL rip (35_26008 is one of the 4 staged voice XA "
             "files); the fire rides the W117 map-event state-machine "
             "playback port (FOGPOC_MAPEVENT=func_800D0500) at the machine's "
             "case-17 time — map6_s02_2.c:773")


def glb_chunks(d):
    """The GLB chunk list: [(type, data)] in file order (glTF 2.0: the JSON
    chunk first, the BIN chunk after)."""
    out = []
    off = 12
    while off + 8 <= len(d):
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        if clen == 0 or off + 8 + clen > len(d):
            break
        out.append((ctype, d[off + 8:off + 8 + clen]))
        off += 8 + clen + (clen % 4)
    return out


def build_payload(rip, row):
    pcm, frames, rate, payload, nsec, stereo = rip.decode_stream(
        row["field_8_24_file"], row["field_4_24_chan"],
        sector_start=row["sector"], audio_length=row["audioLength"])
    wav = wav_bytes(pcm, rate, 2 if stereo else 1)
    wav44 = wav_bytes(resample_44100(pcm, frames, stereo, rate == 18900),
                      44100, 2 if stereo else 1)
    rms = int(round((sum(x * x for x in pcm) / max(1, len(pcm))) ** 0.5))
    peak = max(max(pcm), -min(pcm))
    p = {
        "wav": base64.b64encode(wav).decode("ascii"),
        "wav44": base64.b64encode(wav44).decode("ascii"),
        "wav44Rate": 44100,
        "wav44Law": WAV44_LAW,
        "wavChannels": 2,
        "wavRate": rate,
        "wavFrames": frames,
        "wavDurationSec": round(frames / float(rate), 3),
        "xaBytes": base64.b64encode(payload).decode("ascii"),
        "xaBytesSize": len(payload),
        "sectors": nsec,
        "decodeLaw": DECODE_LAW,
        "xaBytesLaw": XABYTES_LAW,
    }
    stats = {"rms": rms, "peak": peak, "nsec": nsec, "frames": frames,
             "rate": rate, "stereo": bool(stereo),
             "wavLen": len(wav), "wav44Len": len(wav44),
             "xaLen": len(payload),
             "wav44Md5": hashlib.md5(wav44).hexdigest(),
             "xaMd5": hashlib.md5(payload).hexdigest()}
    return p, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--glb", required=True, help="the HERO.glb to patch")
    ap.add_argument("--rip", required=True,
                    help="the local XA rip (35_26008)")
    ap.add_argument("--decomp", default=DECOMP_DEFAULT)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = parse_gsd_xa_table(os.path.join(
        args.decomp, "src/bodyprog/sound/sd_dat.c"))
    row = rows[ROW]
    if row["audioLength"] != 10404:
        print("FATAL: gSDXATable[%d] audioLength %d != 10404 (the decomp "
              "moved?)" % (ROW, row["audioLength"]))
        return 1
    rip = XaRip(args.rip)
    payload, stats = build_payload(rip, row)
    print("gSDXATable[%d] (sfx %d): file=%d chan=%d sector=%d len=%d" % (
        ROW, SFX, row["field_8_24_file"], row["field_4_24_chan"],
        row["sector"], row["audioLength"]))
    print("decoded: %d sectors, %d stereo frames @ %d Hz = %.1f s; wav %d B, "
          "wav44 %d B (md5 %s), xaBytes %d B (md5 %s)" % (
              stats["nsec"], stats["frames"], stats["rate"],
              stats["frames"] / float(stats["rate"]), stats["wavLen"],
              stats["wav44Len"], stats["wav44Md5"], stats["xaLen"],
              stats["xaMd5"]))

    d = open(args.glb, "rb").read()
    chunks = glb_chunks(d)
    if not chunks or chunks[0][1][:4] != b"{\"as":
        print("FATAL: %s: no JSON chunk" % args.glb)
        return 1
    js = chunks[0][1]
    j = json.loads(js)
    voices = j["scenes"][0]["extras"]["chara"]["voices"]
    v = next((x for x in voices if x.get("sfxId") == SFX), None)
    if v is None:
        print("FATAL: no sfxId %d row in %s" % (SFX, args.glb))
        return 1

    # the surgical target: the row's own payload-null substring
    marker = ('"payload":null,"payloadNote":"song-class XA (audioLength '
              '10404 ticks = 173.4 s) \u2014 the ending-credits music, not a '
              'voiceline; data-only (decode it with tools/xa_adpcm.py '
              '--rip input/xa/35_26008 --sfx 4658)"').encode("utf-8")
    if marker not in js:
        # idempotence: an already-embedded row verifies instead
        already = v.get("payload")
        if already and already.get("xaBytesSize") == stats["xaLen"] \
                and already.get("sectors") == stats["nsec"] \
                and base64.b64decode(already["wav44"]) and True:
            b44 = base64.b64decode(already["wav44"])
            xb = base64.b64decode(already["xaBytes"])
            ok44 = hashlib.md5(b44).hexdigest() == stats["wav44Md5"]
            okx = hashlib.md5(xb).hexdigest() == stats["xaMd5"]
            print("already embedded: wav44 md5 %s (%s), xaBytes md5 %s (%s)"
                  % (hashlib.md5(b44).hexdigest(),
                     "MATCH" if ok44 else "MISMATCH",
                     hashlib.md5(xb).hexdigest(), "MATCH" if okx else "MISMATCH"))
            return 0 if (ok44 and okx) else 1
        print("FATAL: the data-only marker substring not found (the row is "
              "neither the expected data-only form nor a matching embed)")
        return 1

    # the replacement: the payload dict (the ripper's own key order) + the
    # W117 note, compact-serialized exactly like the GLB's own JSON
    repl = ('"payload":' + json.dumps(payload, separators=(",", ":"),
                                      ensure_ascii=False) +
            ',"payloadNote":' + json.dumps(W117_NOTE, separators=(",", ":"),
                                           ensure_ascii=False)).encode(
                                               "utf-8")
    if js.count(marker) != 1:
        print("FATAL: the marker appears %d times (expected 1)"
              % js.count(marker))
        return 1
    newjs = js.replace(marker, repl)
    print("patch: %d B JSON -> %d B JSON (+%d B) at the sfxId %d row"
          % (len(js), len(newjs), len(newjs) - len(js), SFX))

    # the GLB rewrite: [12B header (total fixed)] [JSON] [BIN verbatim]
    binchunk = chunks[1] if len(chunks) > 1 else None
    parts = [d[:12]]
    pad = (4 - (len(newjs) % 4)) % 4
    parts.append(struct.pack("<II", len(newjs), 0x4E4F534A))
    parts.append(newjs)
    parts.append(b"\x00" * pad)
    if binchunk is not None:
        bpad = (4 - (len(binchunk[1]) % 4)) % 4
        parts.append(struct.pack("<II", len(binchunk[1]), binchunk[0]))
        parts.append(binchunk[1])
        parts.append(b"\x00" * bpad)
    total = sum(len(x) for x in parts)
    parts[0] = d[0:8] + struct.pack("<I", total)   # the total length
    if args.dry_run:
        print("dry run: would write %d B (%d chunks) to %s"
              % (total, 1 + (binchunk is not None), args.glb))
        return 0
    with open(args.glb, "wb") as f:
        f.write(b"".join(parts))
    print("wrote %s: %d B (was %d B); JSON chunk %d B; BIN chunk %d B "
          "verbatim (offset shifted only)" % (
              args.glb, total, len(d), len(newjs),
              len(binchunk[1]) if binchunk else 0))

    # the verification: re-read + parse + the row's payload sanity
    d2 = open(args.glb, "rb").read()
    c2 = glb_chunks(d2)
    j2 = json.loads(c2[0][1])
    v2 = next((x for x in j2["scenes"][0]["extras"]["chara"]["voices"]
               if x.get("sfxId") == SFX), None)
    p2 = v2["payload"]
    okA = base64.b64decode(p2["xaBytes"]) == base64.b64decode(
        payload["xaBytes"])
    okB = base64.b64decode(p2["wav44"]) == base64.b64decode(payload["wav44"])
    print("verify: re-parse OK; xaBytes %s, wav44 %s (%d frames @ %d Hz, "
          "%d sectors)" % ("MATCH" if okA else "MISMATCH",
                           "MATCH" if okB else "MISMATCH",
                           p2["wavFrames"], p2["wavRate"], p2["sectors"]))
    return 0 if (okA and okB) else 1


if __name__ == "__main__":
    sys.exit(main())
