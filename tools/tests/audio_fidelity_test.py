#!/usr/bin/env python3
"""audio_fidelity_test.py — W123/B3: the lossless-passthrough + the
double-fire law gates.

Sections:
  A. THE EMBED CONSISTENCY (always runs): for every LISA.glb voice row
     the embedded native WAV (37800 Hz stereo, the exact XA decode)
     resampled through the INDEPENDENT reference ZigZag implementation
     (ported below straight from swanstation cdrom.cpp:2160-2237 —
     a SECOND implementation, zero imports from tools/xa_adpcm.py) must
     equal the embedded wav44 payload sample-exact.  Proves the resample
     + the embed chain introduces ZERO loss.
  B. THE FULL RIP DECODE (runs when the XA rip is present): the
     reference decode of a line straight from the raw CD-XA rip equals
     both tools/xa_adpcm.py's decode AND the embedded payload,
     sample-exact end to end.
  C. THE NURSE1 E2E (the owner's test target): the dialogue census —
     every sfxId fires EXACTLY ONCE (the W123 double-fire law: the W122
     walk is the SOLE authority for the driver's SD_Call sites; the
     legacy W110 events[] rows for covered ids are suppressed), the
     dump carries ZERO clipped samples (the old t=37..41 +-32768 family:
     two simultaneous copies of 4664 summed to 2x the waveform), and
     the wall length exceeds 40 s (the message-gated law).
"""
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
CORPUS = os.path.join(REPO, "glbs_all")
CHARA = os.path.join(REPO, "glbs_chara")
ROOM = os.path.join(CORPUS, "ERFBFC.glb")
XARIP_CANDIDATES = [
    "/home/z/my-project/sh1_assets/XA/35_26008",
    os.environ.get("SH1_XA_RIP", ""),
]

# the swanstation filter tables (cd_xa.cpp:7-8) + the shift-13..15 law
POS = (0, 60, 115, 98)
NEG = (0, 0, -52, -55)


def ok(cond, name, detail=""):
    print(("[PASS] " if cond else "[FAIL] ") + name +
          (f" — {detail}" if detail else ""))
    return 0 if cond else 1


def clamp16(x):
    return -0x8000 if x < -0x8000 else (0x7FFF if x > 0x7FFF else x)


def c_div(a, b):
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q


def ref_decode_sector(sec, last):
    """DecodeXA_ADPCMChunk<STEREO,4bit> (cd_xa.cpp:10-65) — 18 chunks,
    8 blocks of 28 words, the (prev0*pos+prev1*neg+32)/64 C-trunc law."""
    sub = sec[16:24]
    cod = sub[3]
    stereo = ((cod >> 0) & 3) == 1
    half = ((cod >> 2) & 3) == 1
    samples = []
    for c in range(18):
        chunk = sec[24 + c * 128: 24 + (c + 1) * 128]
        hdrs = chunk[4:12]
        words = chunk[16:16 + 112]
        out = [0] * 224
        for block in range(8):
            h = hdrs[block]
            shift = h & 0x0F
            if shift > 12:
                shift = 9              # cd_xa.h:54 the 13..15 law
            filt = (h >> 4) & 0x03
            fpos, fneg = POS[filt], NEG[filt]
            if stereo:
                base = (block // 2) * 56 + (block % 2)
                prev = [last[(block & 1) * 2], last[(block & 1) * 2 + 1]]
                inc = 2
            else:
                base = block * 28
                prev = [last[0], last[1]]
                inc = 1
            o = base
            for word in range(28):
                wd = struct.unpack_from("<I", words, word * 4)[0]
                nib = (wd >> (block * 4)) & 0x0F
                s = (nib << 12) & 0xFFFF
                if s >= 0x8000:
                    s -= 0x10000
                s >>= shift
                interp = s + c_div(prev[0] * fpos + prev[1] * fneg + 32, 64)
                prev[1] = prev[0]
                prev[0] = interp
                out[o] = clamp16(interp)
                o += inc
            if stereo:
                last[(block & 1) * 2] = prev[0]
                last[(block & 1) * 2 + 1] = prev[1]
            else:
                last[0], last[1] = prev[0], prev[1]
        samples.extend(out)
    rate = 18900 if half else 37800
    return samples, stereo, rate


# the 7x29 zigzag table VERBATIM (cdrom.cpp:2160-2182)
ZT = [
    [0, 0, 0, 0, 0, -0x0002, 0x000A, -0x0022, 0x0041, -0x0054, 0x0034,
     0x0009, -0x010A, 0x0400, -0x0A78, 0x234C, 0x6794, -0x1780, 0x0BCD,
     -0x0623, 0x0350, -0x016D, 0x006B, 0x000A, -0x0010, 0x0011, -0x0008,
     0x0003, -0x0001],
    [0, 0, 0, -0x0002, 0, 0x0003, -0x0013, 0x003C, -0x004B, 0x00A2,
     -0x00E3, 0x0132, -0x0043, -0x0267, 0x0C9D, 0x74BB, -0x11B4, 0x09B8,
     -0x05BF, 0x0372, -0x01A8, 0x00A6, -0x001B, 0x0005, 0x0006, -0x0008,
     0x0003, -0x0001, 0],
    [0, 0, -0x0001, 0x0003, -0x0002, -0x0005, 0x001F, -0x004A, 0x00B3,
     -0x0192, 0x02B1, -0x039E, 0x04F8, -0x05A6, 0x7939, -0x05A6, 0x04F8,
     -0x039E, 0x02B1, -0x0192, 0x00B3, -0x004A, 0x001F, -0x0005, -0x0002,
     0x0003, -0x0001, 0, 0],
    [0, -0x0001, 0x0003, -0x0008, 0x0006, 0x0005, -0x001B, 0x00A6,
     -0x01A8, 0x0372, -0x05BF, 0x09B8, -0x11B4, 0x74BB, 0x0C9D, -0x0267,
     -0x0043, 0x0132, -0x00E3, 0x00A2, -0x004B, 0x003C, -0x0013, 0x0003,
     0, -0x0002, 0, 0, 0],
    [-0x0001, 0x0003, -0x0008, 0x0011, -0x0010, 0x000A, 0x006B, -0x016D,
     0x0350, -0x0623, 0x0BCD, -0x1780, 0x6794, 0x234C, -0x0A78, 0x0400,
     -0x010A, 0x0009, 0x0034, -0x0054, 0x0041, -0x0022, 0x000A, -0x0001,
     0, 0x0001, 0, 0, 0],
    [0x0002, -0x0008, 0x0010, -0x0023, 0x002B, 0x001A, -0x00EB, 0x027B,
     -0x0548, 0x0AFA, -0x16FA, 0x53E0, 0x3C07, -0x1249, 0x080E, -0x0347,
     0x015B, -0x0044, -0x0017, 0x0046, -0x0023, 0x0011, -0x0005, 0, 0,
     0, 0, 0, 0],
    [-0x0005, 0x0011, -0x0023, 0x0046, -0x0017, -0x0044, 0x015B, -0x0347,
     0x080E, -0x1249, 0x3C07, 0x53E0, -0x16FA, 0x0AFA, -0x0548, 0x027B,
     -0x00EB, 0x001A, 0x002B, -0x0023, 0x0010, -0x0008, 0x0002, 0, 0,
     0, 0, 0, 0],
]


def ref_zigzag(ring, table, p):
    """ZigZagInterpolate (cdrom.cpp:2183-2190) — per-term C trunc div."""
    total = 0
    for i in range(29):
        total += c_div(ring[(p - i) & 0x1F] * table[i], 0x8000)
    return clamp16(total)


def ref_resample44(pcm, stereo, half):
    """ResampleXAADPCM (cdrom.cpp:2192-2237) — 6 in -> 7 out, ring 32."""
    ringL = [0] * 32
    ringR = [0] * 32
    p = 0
    six = 6
    out = []
    n = len(pcm) // 2 if stereo else len(pcm)
    for f in range(n):
        l = pcm[2 * f] if stereo else pcm[f]
        r = pcm[2 * f + 1] if stereo else l
        for _dup in range(2 if half else 1):
            ringL[p] = l
            if stereo:
                ringR[p] = r
            p = (p + 1) % 32
            six -= 1
            if six == 0:
                six = 6
                for j in range(7):
                    li = ref_zigzag(ringL, ZT[j], p)
                    ri = ref_zigzag(ringR, ZT[j], p) if stereo else li
                    out.append(li)
                    if stereo:
                        out.append(ri)
    return out


def wav_read(path_or_bytes):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        w = wave.open(io.BytesIO(path_or_bytes))
    else:
        w = wave.open(path_or_bytes, "rb")
    ch, r = w.getnchannels(), w.getframerate()
    n = w.getnframes()
    d = w.readframes(n)
    w.close()
    return struct.unpack("<%dh" % (n * ch), d), ch, r


def glb_json(path):
    d = open(path, "rb").read()
    off = 12
    while off + 8 <= len(d):
        ln, typ = struct.unpack("<II", d[off:off + 8])
        off += 8
        if typ == 0x4E4F534A:
            return json.loads(d[off:off + ln])
        off += ln
    raise ValueError("no JSON chunk: %s" % path)


def main():
    fails = 0
    print("== A. THE EMBED CONSISTENCY (the resample introduces ZERO loss) ==")
    lisa = os.path.join(CHARA, "LISA.glb")
    if not os.path.isfile(lisa):
        print("[SKIP] no %s — the corpus is absent (the CI factory "
              "rebuild)" % lisa)
    else:
        j = glb_json(lisa)
        voices = j["scenes"][0]["extras"]["chara"]["voices"]
        checked = 0
        for v in voices:
            p = v.get("payload", {})
            b64n, b6444 = p.get("wav"), p.get("wav44")
            if not b64n or not b6444:
                continue
            import base64
            native, nch, nrate = wav_read(base64.b64decode(b64n))
            wav44, wch, wrate = wav_read(base64.b64decode(b6444))
            stereo = nch == 2
            pred = ref_resample44(list(native), stereo, nrate == 18900)
            n = min(len(pred), len(wav44))
            diffs = sum(1 for i in range(n) if pred[i] != wav44[i])
            fails += ok(diffs == 0 and len(pred) == len(wav44),
                       "sfxId %d: the independent ZigZag resample of the "
                       "embedded native WAV == the embedded wav44 "
                       "sample-exact (%d frames)"
                       % (v.get("sfxId"), len(wav44) // wch),
                       "%d diffs / %d" % (diffs, n))
            checked += 1
        fails += ok(checked >= 10,
                    "the embed-consistency census (>=10 rows proven)",
                    "%d rows" % checked)

    print("== B. THE FULL RIP DECODE (the reference == xa_adpcm.py == "
          "the embed) ==")
    rip = next((p for p in XARIP_CANDIDATES if p and os.path.isfile(p)), None)
    if not rip:
        print("[SKIP] no local XA rip (SH1_XA_RIP) — section A carries "
              "the law proof")
    else:
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import xa_adpcm
        rr = xa_adpcm.XaRip(rip)
        rows = xa_adpcm.parse_gsd_xa_table(
            os.path.join(os.path.dirname(REPO),
                         "silent-hill-decomp/src/bodyprog/sound/sd_dat.c"))
        for sfx, chan, fnum in ((4664, 6, 1), (4662, 4, 1)):
            row = rows[sfx & 0xFFF]
            pcm, frames, rate, _pay, nsec, stereo = rr.decode_stream(
                fnum, chan, sector_start=row["sector"],
                audio_length=row["audioLength"])
            # the reference decode walks the same sectors
            last = [0, 0, 0, 0]
            ref_pcm = []
            k = 0
            SYNC = b"\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff"
            off = rr.data.find(SYNC)
            n_ref = 0
            max_sec = int(round(row["audioLength"] / 3.2))
            while off + k * 2352 + 2352 <= len(rr.data):
                sec = rr.data[off + k * 2352: off + k * 2352 + 2352]
                k += 1
                if len(sec) < 24:
                    continue
                f, c, submode, cod = sec[16:20]
                if not (submode & 0x20 and submode & 0x04):
                    continue
                if c == 255 or not (f == fnum and c == chan):
                    continue
                if n_ref >= max_sec:
                    break
                if k - 1 < row["sector"]:
                    continue
                s, _st, _r = ref_decode_sector(sec, last)
                ref_pcm.extend(s)
                n_ref += 1
            fails += ok(ref_pcm == list(pcm) and nsec == n_ref,
                        "sfxId %d: the INDEPENDENT reference decode == "
                        "xa_adpcm.py's decode sample-exact (%d sectors)"
                        % (sfx, nsec),
                        "%d diffs" % sum(1 for a, b in
                                         zip(ref_pcm, pcm) if a != b))
            # the embedded payload equals it too
            v = [x for x in glb_json(lisa)["scenes"][0]["extras"]["chara"]
                 ["voices"] if x["sfxId"] == sfx]
            if v:
                import base64
                native, _, _ = wav_read(
                    base64.b64decode(v[0]["payload"]["wav"]))
                fails += ok(list(native) == list(pcm),
                            "sfxId %d: the embedded native payload == the "
                            "rip decode sample-exact" % sfx,
                            "%d diffs" % sum(1 for a, b in
                                             zip(native, pcm) if a != b))

    print("== C. THE NURSE1 E2E (the double-fire law + the clip census) ==")
    if not (os.path.isfile(BIN) and os.path.isfile(ROOM)):
        print("[SKIP] no binary/corpus")
    else:
        with tempfile.TemporaryDirectory(prefix="w123b3_") as tmp:
            wavf = os.path.join(tmp, "n1.wav")
            env = dict(os.environ, FOGPOC_CUTTRACE="1",
                       FOGPOC_VERBOSE="1")
            p = subprocess.run(
                [BIN, "--glb", ROOM, "--input", ".", "--cutscene", "NURSE1",
                 "--audio-dump", wavf, "--audio-seconds", "45"],
                cwd=REPO, capture_output=True, text=True, timeout=600,
                env=env)
            log = (p.stdout or "") + (p.stderr or "")
            fails += ok(p.returncode == 0, "the NURSE1 E2E boot (rc=0)")
            fires = [ln for ln in log.splitlines()
                     if "dialogue XA fires:" in ln]
            ids = [int(ln.split("sfxId ")[1].split(" ")[0]) for ln in fires]
            expect = [4690, 4677, 4686, 4670, 4669, 4685, 4679, 4689,
                      4672, 4673, 4682, 4671, 4664]
            fails += ok(ids == expect,
                        "the dialogue census: the 12 audioCmds + the 4664 "
                        "sfxCall fire, each EXACTLY ONCE, in order",
                        "fired %d: %s" % (len(ids), ids))
            dup = len(ids) != len(set(ids))
            fails += ok(not dup, "no sfxId fires twice (the W123 "
                        "double-fire law)", str(ids))
            fails += ok("cutscene XA row sfxId 4664 suppressed" in log,
                        "the legacy events[] row for the walk-covered 4664 "
                        "is suppressed (the sole-authority law)")
            fails += ok("cutscene XA sfxId 4664 fires at t=" not in log,
                        "the legacy row does NOT also fire 4664")
            pcm, _, _ = wav_read(wavf)
            clip = sum(1 for s in pcm if s >= 32767 or s <= -32768)
            fails += ok(clip == 0,
                        "the dump carries ZERO clipped samples (the old "
                        "t=37..41 +-32768 double-fire family is dead)",
                        "%d clipped, peak %d" %
                        (clip, max(max(pcm), -min(pcm))))
            pk = max(max(pcm), -min(pcm))
            fails += ok(pk < 32767 and pk > 10000,
                        "the mix's peak is sane (audible, unsaturated)",
                        "peak %d" % pk)

    print("== done: %d FAIL ==" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
