#!/usr/bin/env python3
"""audio_passthrough_proof.py — W117: THE PASS-THROUGH LOSSLESS PROOF.

THE OWNER'S DEMAND (verbatim): "Check if the audio is being passed
through without loss."  This test proves bit-exactness at EVERY hop of
the chain, for THREE lines (BLISA 4662 — the Lisa death cutscene's own,
HERO 4149 — the school phone call's first line, SIBYL 4108 — Cybil's
cafe line):

  HOP A  raw rip sectors -> the GLB's embedded xaBytes (md5):
          tools/xa_adpcm.py's XaRip.decode_stream (the SwanStation
          cd_xa.cpp:10-106 decoder + the cdrom.cpp:2260-2283 drive
          filter law, ported verbatim) re-extracts the raw 2304 B/sector
          sound-group payload from the rip file; the GLB's xaBytes
          payload must be MD5-identical — the game data passes through
          the GLB embedding UNTOUCHED.
  HOP B  the GLB's embedded wav/wav44/xaBytes vs the INDEPENDENT decode:
          the same decoder re-decodes the same rip from the decomp's own
          gSDXATable row (parsed LIVE from sd_dat.c, never hardcoded) —
          the wav (the 37800 Hz stereo SwanStation decode) and the wav44
          (the 44100 Hz zigzag output-stage form: CDROM::ResampleXAADPCM
          + ZigZagInterpolate + s_zigzag_table, cdrom.cpp:2160-2237) must
          be BYTE-IDENTICAL to the embedded twins.
  HOP C  THE ENGINE DECODE: the NURSE2 cutscene boots twice with
          --audio-dump (WITH BLISA.glb and WITHOUT it — the A/B isolates
          the 4662 line exactly); the delta must equal, EVERY FRAME,
              clamp16(B[i] + int(mono44[k] * gain)) - B[i]
          where mono44 = the (L+R)/2 downmix of the embedded wav44
          (the player's own law, sh1_audio.c xa_wav_parse), gain =
          83/128 (4662 & 0xFFF = 566 -> the default branch of the
          engine's XA volume chain, BOTH Q7 multiplications: 84 ->
          Q7_MULT(84,127) = 83, sd_call.c:896/:900-901/:1170-1172), and
          clamp16 = the DAC's saturation (spu.h:307).  The only
          transformations between the embedded payload and the DAC are
          the DOCUMENTED ones: the output-stage zigzag resample (the
          wav44 form itself), the (L+R)/2 mono collapse, the per-frame
          (int)(pcm*gain) truncation, and the Clamp16 at the DAC — the
          test QUANTIFIES each (the clamped-frame count; the truncation
          is in the prediction) and asserts ZERO unexplained divergence.
  HOP D  THE MIX LAW vs swanstation spu.cpp — no wrap possible: the
          source citations read LIVE (the int32 accumulator +
          ApplyVolume(Clamp16(sum), main_volume) at spu.cpp:1726 +
          Clamp16 at spu.h:307 + ApplyVolume at spu.h:309; the PoC's
          mix_frame_at DAC loop asserted byte-exact in the source), and
          the BEHAVIORAL proof: hop C's byte-exact equality holds at
          every frame INCLUDING the saturating frames — a 16-bit wrap
          (the old W109 bug class) would produce sign-inverted frames
          and break the equality.

Usage: python3 tools/tests/audio_passthrough_proof.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The decomp root is
       $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp; the
       raw rip root is $SH1_RIP or /home/z/my-project/riptest/game-rip
       (the XA/ dir; input/xa/ is the fallback).
Exit 0 PASS / 1 FAIL.  The dumps go to a temp dir (never the repo).
"""
import base64
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/riptest/game-rip")
if not os.path.isdir(os.path.join(RIP, "XA")):
    RIP = os.path.join(REPO, "input", "xa")     # the fallback layout
DUMP_SEC = 115.0            # past the 4662 fire (DMS t=104.0) + the line
NURSE2_ROOM = os.path.join(REPO, "glbs_all", "ER04FD.glb")
CAMPASS = os.path.join(REPO, "input", "camdat.json")

fails = 0


def ok(cond, name, detail=""):
    global fails
    stat = "PASS" if cond else "FAIL"
    if not cond:
        fails += 1
    print(f"[{stat}] {name}" + (f" — {detail}" if detail else ""))
    return cond


def glb_json(path):
    d = open(path, "rb").read()
    l = 0
    while True:
        clen, ctype = struct.unpack("<II", d[12 + 8 * l:20 + 8 * l])
        if ctype == 0x4E4F534A:              # 'JSON'
            return json.loads(d[20 + 8 * l:20 + 8 * l + clen])
        l += 1


def wav_data(b):
    """The 'data' chunk bytes of a RIFF blob."""
    off = 12
    while off + 8 <= len(b):
        cid = b[off:off + 4]
        sz = struct.unpack("<I", b[off + 4:off + 8])[0]
        if cid == b"data":
            return b[off + 8:off + 8 + sz]
        off += 8 + sz + (sz & 1)
    return b""


def clamp16(x):
    return -0x8000 if x < -0x8000 else (0x7FFF if x > 0x7FFF else x)


def pcm_of(path):
    w = wave.open(path)
    assert w.getnchannels() == 1 and w.getframerate() == 44100, \
        "the dump is the mono 44100 render"
    n = w.getnframes()
    return list(struct.unpack("<%dh" % n, w.readframes(n)))


sys.path.insert(0, os.path.join(REPO, "tools"))
from xa_adpcm import (XaRip, parse_gsd_xa_table, parse_file_xa_loc,   # noqa
                     parse_xa_file_table, wav_bytes, resample_44100)

# the three lines: (sfxId, chara GLB, the gSDXATable row index)
LINES = [
    (4662, os.path.join(REPO, "glbs_chara", "BLISA.glb"), 566),
    (4149, os.path.join(REPO, "glbs_chara", "HERO.glb"), 53),
    (4108, os.path.join(REPO, "glbs_chara", "SIBYL.glb"), 12),
]

rows = parse_gsd_xa_table(os.path.join(
    DECOMP, "src/bodyprog/sound/sd_dat.c"))
locs = parse_file_xa_loc(os.path.join(DECOMP, "src/main/file_info.c"))
ftab = parse_xa_file_table(os.path.join(
    DECOMP, "include/main/file_table.USA.inc"))
by_lba = {f["lba"]: f["name"] for f in ftab}


def boot_nurse2(tmp, with_blisa, dump):
    """One NURSE2 boot from a scratch dir: ER04FD.glb (the room-embed DMS
    law) + a glbs_chara symlink farm (BLISA included or not — the A/B)."""
    cwd = os.path.join(tmp, "bootA" if with_blisa else "bootB")
    os.makedirs(os.path.join(cwd, "glbs_chara"), exist_ok=True)
    if not os.path.exists(os.path.join(cwd, "ER04FD.glb")):
        os.symlink(NURSE2_ROOM, os.path.join(cwd, "ER04FD.glb"))
    for f in sorted(os.listdir(os.path.join(REPO, "glbs_chara"))):
        if not f.endswith(".glb") or (f == "BLISA.glb" and not with_blisa):
            continue
        dst = os.path.join(cwd, "glbs_chara", f)
        if not os.path.lexists(dst):
            os.symlink(os.path.join(REPO, "glbs_chara", f), dst)
    p = subprocess.run(
        [BIN, "--glb", "ER04FD.glb", "--camdat", CAMPASS,
         "--cutscene", "NURSE2", "--audio-dump", dump,
         "--audio-seconds", str(DUMP_SEC)],
        cwd=cwd, capture_output=True, text=True, timeout=900,
        env=dict(os.environ, FOGPOC_VERBOSE="1"))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


print("== THE PASS-THROUGH LOSSLESS PROOF (3 lines: BLISA 4662, "
      "HERO 4149, SIBYL 4108) ==")

dec = {}          # the independent decode, per sfxId
for sfx, glb, row_idx in LINES:
    r = rows[row_idx]
    xaf = by_lba[locs[r["xaFileIdx"]]]            # "XA/35_26008"
    rip_path = os.path.join(RIP, "XA", xaf.split("/")[-1])
    ok(os.path.isfile(rip_path),
       f"sfx {sfx}: the raw rip file {xaf} is staged "
       f"({rip_path})" if os.path.isfile(rip_path) else
       f"MISSING rip {rip_path}")
    rip = XaRip(rip_path)
    pcm, frames, rate, payload, nsec, stereo = rip.decode_stream(
        r["field_8_24_file"], r["field_4_24_chan"],
        sector_start=r["sector"], audio_length=r["audioLength"])
    wav = wav_bytes(pcm, rate, 2 if stereo else 1)
    wav44 = wav_bytes(resample_44100(pcm, frames, stereo, rate == 18900),
                      44100, 2 if stereo else 1)
    dec[sfx] = {
        "pcm": pcm, "frames": frames, "rate": rate, "payload": payload,
        "nsec": nsec, "stereo": stereo, "wav": wav, "wav44": wav44,
        "row": r, "rip": rip_path, "xaf": xaf,
    }

    j = glb_json(glb)
    voices = {v["sfxId"]: v for v in
              j["scenes"][0]["extras"]["chara"]["voices"]}
    v = voices.get(sfx)
    ok(v is not None and v.get("payload"),
       f"sfx {sfx}: the {os.path.basename(glb)} row carries the full "
       f"payload (the owner's embed law)")
    if not v or not v.get("payload"):
        continue
    p = v["payload"]

    # ---- HOP A: raw rip sectors -> the GLB's xaBytes (md5) --------------
    xb = base64.b64decode(p["xaBytes"])
    md5_rip = hashlib.md5(payload).hexdigest()
    md5_glb = hashlib.md5(xb).hexdigest()
    ok(md5_rip == md5_glb and len(payload) == len(xb),
       f"HOP A sfx {sfx}: rip sectors -> GLB xaBytes BIT-EXACT (md5)",
       f"{len(payload)} B in both, md5 {md5_rip}"
       if md5_rip == md5_glb else
       f"rip {len(payload)} B {md5_rip} vs GLB {len(xb)} B {md5_glb}")
    ok(len(xb) == nsec * 2304,
       f"HOP A sfx {sfx}: xaBytes = whole 2304 B sound-group sectors "
       f"({nsec} sectors)",
       f"{len(xb)} B")

    # ---- HOP B: the embedded wav/wav44 vs the independent decode --------
    ok(base64.b64decode(p["wav"]) == wav,
       f"HOP B sfx {sfx}: the embedded wav == the independent SwanStation "
       f"decode, BYTE-IDENTICAL",
       f"{len(wav)} B @ {rate} Hz")
    ok(base64.b64decode(p["wav44"]) == wav44,
       f"HOP B sfx {sfx}: the embedded wav44 == the independent zigzag "
       f"output-stage decode, BYTE-IDENTICAL",
       f"{len(wav44)} B @ 44100 Hz")
    ok(p.get("sectors") == nsec and p.get("wavFrames") == frames
       and p.get("wavRate") == rate,
       f"HOP B sfx {sfx}: the payload's own metadata matches the decode "
       f"(sectors/frames/rate)",
       f"GLB {p.get('sectors')}/{p.get('wavFrames')}/{p.get('wavRate')} "
       f"vs decode {nsec}/{frames}/{rate}")
    # the row law itself (the decomp's own gSDXATable row, parsed live)
    ok(v["row"]["sector"] == r["sector"]
       and v["row"]["field_4_24_chan"] == r["field_4_24_chan"]
       and v["row"]["audioLength"] == r["audioLength"]
       and v["row"]["field_8_24_file"] == r["field_8_24_file"],
       f"HOP B sfx {sfx}: the GLB row == gSDXATable[{row_idx}] "
       f"(sd_dat.c, parsed live)",
       f"sector={r['sector']} chan={r['field_4_24_chan']} "
       f"len={r['audioLength']} file={r['field_8_24_file']}")

print("== HOP C: THE ENGINE DECODE (the NURSE2 E2E, --audio-dump A/B) ==")
with tempfile.TemporaryDirectory(prefix="w117pp_") as tmp:
    wavA = os.path.join(tmp, "A.wav")
    rcA, logA = boot_nurse2(tmp, True, wavA)
    ok(rcA == 0 and "cutscene XA sfxId 4662 bound" in logA
       and "gain 0.648" in logA,
       "the WITH-BLISA boot: 4662 bound at the engine's own serial gain "
       "83/128 (the default branch's TWO Q7 mults)",
       logA.split("bound (row 0)")[1].split("\n")[0]
       if "bound (row 0)" in logA else "no bind line")
    A = pcm_of(wavA)
    wavB = os.path.join(tmp, "B.wav")
    rcB, logB = boot_nurse2(tmp, False, wavB)
    ok(rcB == 0 and "no chara-GLB voice payload staged" in logB,
       "the WITHOUT-BLISA control boot: the row is data-only")
    B = pcm_of(wavB)

    n = min(len(A), len(B))
    D = [a - b for a, b in zip(A[:n], B[:n])]
    nz = [i for i, x in enumerate(D) if x != 0]
    ok(len(nz) > 0, "the A/B delta is non-empty (the line itself)")

    # the fire frame: the cutscene timeline fires the row at DMS t=104.0 —
    # the dump's tick precedes the mix per 1024-frame chunk, so the serial
    # stream starts at a CHUNK BOUNDARY (F0), the line's own silent head
    # possibly delaying the first NONZERO delta frame a few frames in.
    F0 = (nz[0] // 1024) * 1024
    mono44 = [int((l + r) / 2) for l, r in
              struct.iter_unpack("<hh",
                                 wav_data(dec[4662]["wav44"]))]
    GAIN = 83.0 / 128.0    # 4662 & 0xFFF = 566: the default branch
    L = [int(x * GAIN) for x in mono44]      # the engine's (int) truncation
    mism = 0
    clamped = 0
    first_bad = None
    for k in range(len(L)):
        i = F0 + k
        if i >= n:
            break
        pred = clamp16(B[i] + L[k]) - B[i]
        if D[i] != pred:
            mism += 1
            if first_bad is None:
                first_bad = (i, D[i], pred)
        if B[i] + L[k] > 0x7FFF or B[i] + L[k] < -0x8000:
            clamped += 1
    # past the line's end the two boots must be byte-identical
    tail_bad = sum(1 for i in range(min(F0 + len(L), nz[-1] + 1),
                                   nz[-1] + 1) if D[i] != 0)
    ok(mism == 0 and tail_bad == 0,
       "HOP C: the ENGINE's 4662 window == clamp16(B + int(mono44*83/128)) "
       "- B at EVERY frame (byte-exact)",
       f"{len(L)} frames checked, {mism} mismatches"
       + (f", first bad {first_bad}" if first_bad else "")
       + f"; tail mismatches {tail_bad}")
    ok(clamped <= len(L) * 0.01,
       "the documented divergence QUANTIFIED: the Clamp16 at the DAC "
       "saturates exactly the clamped frames (a wrap would break the "
       "byte-exact law above)",
       f"{clamped} clamped frames of {len(L)} "
       f"({100.0 * clamped / max(1, len(L)):.3f}%)")
    t0, t1 = nz[0] / 44100.0, nz[-1] / 44100.0
    ok(abs((t1 - t0) - 9.23) < 0.4,
       "the delta spans the 4662 line's own duration (the engine's "
       "audioLength budget 554+32 ticks = 9.23 s)",
       f"[{t0:.3f}, {t1:.3f}] = {t1 - t0:.3f} s")
    # the documented divergences (the only transformations applied):
    print(f"     the applied laws (all documented, all cited): the "
          f"output-stage zigzag (cdrom.cpp:2192-2237 — the wav44 form "
          f"itself, byte-exact from hop B), the (L+R)/2 mono collapse "
          f"(sh1_audio.c xa_wav_parse, C truncation), the per-frame "
          f"(int)(pcm*gain) truncation, the Clamp16 DAC ({clamped} "
          f"frames), the gain 83/128 (sd_call.c:896/:900-901/:1170-1172).")

print("== HOP D: THE MIX LAW vs swanstation spu.cpp (no wrap possible) ==")
spu = open(os.path.join(os.path.dirname(DECOMP), "swanstation",
                        "src/core/spu.cpp"), encoding="utf-8",
           errors="replace").read().splitlines()
spuh = open(os.path.join(os.path.dirname(DECOMP), "swanstation",
                         "src/core/spu.h"), encoding="utf-8",
            errors="replace").read().splitlines()
SWAN = os.path.join(os.path.dirname(DECOMP), "swanstation")
if not os.path.exists(SWAN):                    # the sibling-tree fallback
    for c in ("/home/z/my-project/repos/swanstation",):
        if os.path.exists(c):
            SWAN = c
            spu = open(os.path.join(SWAN, "src/core/spu.cpp"),
                       encoding="utf-8", errors="replace").read().splitlines()
            spuh = open(os.path.join(SWAN, "src/core/spu.h"),
                        encoding="utf-8", errors="replace").read().splitlines()
ok("ApplyVolume(Clamp16(left_sum), m_main_volume_left.current_level)" in
   spu[1725],
   "swanstation spu.cpp:1726 (0-based 1725): the output frame is "
   "ApplyVolume(Clamp16(left_sum), main_volume) — the SUM IS CLAMPED "
   "BEFORE the master volume",
   spu[1725].strip()[:100])
ok("(value < -0x8000) ? -0x8000 : (value > 0x7FFF) ? 0x7FFF : value" in
   " ".join(spuh[305:309]),
   "swanstation spu.h:307: Clamp16 = -0x8000..0x7FFF (the saturating "
   "DAC — NO WRAP)",
   " ".join(spuh[305:309])[:110])
ok("(sample * int32_t(volume)) >> 15" in " ".join(spuh[305:311]),
   "swanstation spu.h:309: ApplyVolume = (sample*vol)>>15 — the serial "
   "volume domain the game's Q7 (<<8, SdSetSerialVol smf_snd.c:473-486) "
   "lands in: Q7*256/32768 = Q7/128 exactly")
smf = open(os.path.join(DECOMP, "src/bodyprog/libsd/smf_snd.c"),
           encoding="utf-8", errors="replace").read()
ok("v_left  = voll << 8" in smf,
   "the decomp's SdSetSerialVol writes the Q7 value at voll<<8 "
   "(smf_snd.c:473-486) — the 83/128 gain IS the engine's own register "
   "level")
# the PoC's own DAC law (the source-level no-wrap proof)
aud = open(os.path.join(REPO, "src", "sh1_audio.c"),
           encoding="utf-8", errors="replace").read()
ok("int *acc = g_mixAcc;" in aud and
   "out[f] = (short)(s > 0x7FFF ? 0x7FFF :\n"
   "                             (s < -0x8000 ? -0x8000 : s));" in aud,
   "the PoC's mix_frame_at: the wide int accumulator + the saturating "
   "DAC loop — the spu.cpp:1726 law ported (no 16-bit wrap possible)",
   "sh1_audio.c mix_frame_at")
# the behavioral half: hop C's byte-exact law INCLUDES the saturating
# frames — a wrap (the old (short)(a+b) bug) would sign-invert the
# over-full frames and break the equality. hop C passing IS the proof.
pkA = max(max(A), -min(A))
ok(all(abs(x) <= 0x7FFF for x in A) and pkA <= 0x7FFF,
   "the dump's every sample is inside int16 (the saturating law; a wrap "
   "would still be 'inside' but hop C's equality is the true no-wrap "
   "proof)",
   f"peak {pkA}")

print(f"audio_passthrough_proof: "
      f"{'PASS' if fails == 0 else 'FAIL (%d)' % fails}")
sys.exit(0 if fails == 0 else 1)
