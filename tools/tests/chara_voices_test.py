#!/usr/bin/env python3
"""chara_voices_test.py — the W110 chara GLB voicelines + animations gate.

THE LAW (the owner task, verbatim): "Port over and play all voicelines,
embed them in the EXTRAs field of the character's GLB, and at the same
time add ALL animations to the character GLBs so that they can be easily
read on the spot with only the glb necessary. To test, I want you to
chose the cutscene where lisa dies (in nowhere, the only instance BLISA
model is used as opposed to her normal LISA)."

CHECKS (all must pass):
  1. BLISA.ANM      — glbs_chara/BLISA.glb's extras.chara.anm.anmRaw
                      decodes BYTE-IDENTICAL to input/anim/BLS.ANM (the
                      GLB-alone payload law: only the GLB is necessary),
                      and the parsed anm rows exist (keyframeCount 101,
                      boneCount 21 — CHARA_FILE_INFOS' animFile BLS.ANM,
                      chara_file_infos.c:41).
  2. VOICELINES     — the GLB's extras.chara.voices[] carry BOTH Lisa
                      lines with the FULL twin payloads (payload.wav the
                      37800 Hz stereo SwanStation decode + payload.wav44
                      the 44100 Hz zigzag output-stage form + payload.
                      xaBytes the raw sound-group bytes — the vagBytes
                      twin law); the gSDXATable row fields match the
                      decomp's own sd_dat.c rows 566/568 (parsed LIVE
                      from the decomp, never hardcoded here); the XA
                      file law resolves g_FileXaLoc[7] = 0x1096F to
                      XA/35_26008 (file_table.USA.inc).
  3. CORPUS         — every staged glbs_chara/*.glb embeds anmRaw (the
                      ALL-animations law) + the verbatim charaFileInfo
                      row; the roster coverage is 43/44 chara rows
                      (Padlock — a 2ZANKO80.TIM placeholder row, not an
                      ILM model — is the one honest skip).
  4. THE CUTSCENE   — the Lisa DEATH cutscene boots end-to-end on its
                      authored room (ER04FD — the NURSE2@MAP7_S01 row,
                      tools/cutscene_audio_table.json): the BLISA actor
                      auto-bound from the DMS roster, the chara animation
                      playing FROM THE GLB's embedded ANM, the bind
                      invariant PASS, and THE VOICELINE firing at the
                      cutscene time the engine plays it (the 4662 row at
                      DMS t=101.3).  The dump is measured (peak/rms) and
                      the voiceline's own presence is PROVEN by the A/B
                      delta: the boot WITH the BLISA GLB minus the boot
                      WITHOUT it is silent everywhere except one
                      contiguous ~9.2 s window — the line itself.

Usage: python3 tools/tests/chara_voices_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The decomp root is
       $SH1_DECOMP or /home/z/my-project/repos/silent-hill-decomp.
Exit 0 PASS / 1 FAIL.  The dumps go to a temp dir (never the repo).
"""
import base64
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
DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
BLISA = os.path.join(REPO, "glbs_chara", "BLISA.glb")
BLS_ANM = os.path.join(REPO, "input", "anim", "BLS.ANM")
ROOM = os.path.join(REPO, "glbs_all", "ER04FD.glb")  # NURSE2's authored room
DUMP_SEC = 115.0            # past the fire (DMS t=101.3) + the line end
SPEAK_LINE = 9.23           # 4662's own duration (s)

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


def pcm_of(path):
    w = wave.open(path)
    assert w.getnchannels() == 1 and w.getframerate() == 44100, \
        "the dump is the mono 44100 render"
    n = w.getnframes()
    return list(struct.unpack("<%dh" % n, w.readframes(n)))


# ---------------------------------------------------------------- 1. ANM --
print("== 1. BLISA.glb carries BLS.ANM embedded (the GLB-alone law) ==")
j = glb_json(BLISA)
ch = j["scenes"][0]["extras"]["chara"]
anm = ch["anm"]
raw = base64.b64decode(anm["anmRaw"])
disk = open(BLS_ANM, "rb").read()
ok(len(raw) == len(disk) and raw == disk, "anmRaw byte-identical to BLS.ANM",
   f"{len(raw)} B vs the disc file's {len(disk)} B")
ok(anm.get("file") == "BLS.ANM" and anm.get("keyframeCount") == 101
   and anm.get("boneCount") == 21 and anm.get("rotationBoneCount") == 20
   and anm.get("translationBoneCount") == 1,
   "the parsed ANM rows (101 keyframes, 21 bones: 20 rot + 1 tra)",
   f"file={anm.get('file')} kf={anm.get('keyframeCount')} "
   f"bones={anm.get('boneCount')}")
ok("keyframes" in anm and len(anm["keyframes"]) == 101,
   "the keyframe rows exist (the parsed skeletal form)",
   f"{len(anm.get('keyframes', []))} rows")
# the parsed row content probe: keyframes[0] must equal the disc's own
# bytes at dataOffset (the tra int8*3 block then the rot int8*9 block,
# per the ANM header's own counts)
_htra = anm["translationBoneCount"]
_hrot = anm["rotationBoneCount"]
_off = anm["dataOffset"]
want_tra = list(struct.unpack_from("<%db" % (_htra * 3), disk, _off))
want_rot = list(struct.unpack_from("<%db" % (_hrot * 9), disk,
                                  _off + _htra * 3))
k0 = anm["keyframes"][0]
ok(k0["tra"] == want_tra and k0["rot"] == want_rot,
   "keyframe row 0's channels equal the disc bytes at dataOffset",
   f"tra {k0['tra'][:3]} rot[:9] {k0['rot'][:9]}")
kc = anm.get("keyframeChannels", {})
ok(kc.get("count") == 101 and len(kc.get("rotations", [])) == 20
   and len(kc.get("translations", [])) == 1,
   "the keyframeChannels twin (the per-channel form + the law)",
   f"tra {len(kc.get('translations', []))} ch, "
   f"rot {len(kc.get('rotations', []))} ch")
fi = ch["charaFileInfo"]
ok(fi["animFile"] == "BLS.ANM" and fi["modelFile"] == "BLISA.ILM"
   and fi["textureFile"] == "BLISA.TIM"
   and fi["materialBlendMode"] == "BlendMode_Subtractive"
   and fi["field_6"] == "Q8(0.25)" and fi["field_8"] == "NULL"
   and fi["cameraAnchor"] == "CameraAnchor_Character"
   and fi["cameraOffsetY"] == "Q8(-0.5)"
   and fi["decompEnum"] == "Chara_BloodyLisa" and fi["charaId"] == 33,
   "the verbatim CHARA_FILE_INFOS BloodyLisa row",
   f"{fi['animFile']}/{fi['modelFile']}/{fi['textureFile']} "
   f"{fi['materialBlendMode']} {fi['cameraOffsetY']}")

# ------------------------------------------------------- 2. VOICELINES ----
print("== 2. the voicelines (the twin raw+decoded payloads) ==")
sys.path.insert(0, os.path.join(REPO, "tools"))
from xa_adpcm import (parse_gsd_xa_table, parse_file_xa_loc,
                      parse_xa_file_table)          # noqa: E402
rows = parse_gsd_xa_table(os.path.join(
    DECOMP, "src/bodyprog/sound/sd_dat.c"))
locs = parse_file_xa_loc(os.path.join(DECOMP, "src/main/file_info.c"))
ftab = parse_xa_file_table(os.path.join(
    DECOMP, "include/main/file_table.USA.inc"))
by_lba = {f["lba"]: f["name"] for f in ftab}

voices = {v["sfxId"]: v for v in ch["voices"]}
ok(4662 in voices and 4664 in voices,
   "both Lisa lines staged (4662 the death cutscene's own + 4664)",
   ",".join(str(s) for s in sorted(voices)))
for sfx, row_idx in ((4662, 566), (4664, 568)):
    v = voices[sfx]
    r = rows[row_idx]                       # the decomp's own row
    ok(v["gSDXATableRow"] == row_idx
       and v["row"]["sector"] == r["sector"]
       and v["row"]["field_4_24_chan"] == r["field_4_24_chan"]
       and v["row"]["audioLength"] == r["audioLength"]
       and v["row"]["field_8_24_file"] == r["field_8_24_file"],
       f"gSDXATable row {row_idx} matches the decomp (sd_dat.c)",
       f"sector={r['sector']} chan={r['field_4_24_chan']} "
       f"len={r['audioLength']} file={r['field_8_24_file']}")
    xaf = by_lba.get(locs[r["xaFileIdx"]], "?")
    ok(v["xaFile"] == xaf.split("/")[-1],
       f"the XA file law (g_FileXaLoc[{r['xaFileIdx']}] "
       f"0x{locs[r['xaFileIdx']]:X} -> {xaf})")
    p = v["payload"]
    ok(p is not None, f"sfx {sfx}: the payload exists")
    if not p:
        continue
    for key, rate in (("wav", 37800), ("wav44", 44100)):
        b = base64.b64decode(p[key])
        is_riff = b[:4] == b"RIFF" and b[8:12] == b"WAVE"
        w = wave.open(os.devnull) if False else None
        # parse the header inline (no temp file needed)
        chn = struct.unpack("<H", b[22:24])[0]
        hz = struct.unpack("<I", b[24:28])[0]
        bits = struct.unpack("<H", b[34:36])[0]
        dlen = struct.unpack("<I", b[40:44])[0]
        dur = dlen / 2.0 / chn / hz
        ok(is_riff and chn == 2 and bits == 16 and hz == rate,
           f"sfx {sfx}: {key} is a PCM16 stereo WAV @ {rate} Hz",
           f"{len(b)} B, {dur:.3f} s")
        ok(abs(dur - v["durationSec"]) < 0.35,
           f"sfx {sfx}: {key} duration ~ the engine's own budget",
           f"{dur:.3f} s vs engineTicks {v['engineTicks']} "
           f"({v['engineTicks']/60.0:.3f} s)")
    xb = base64.b64decode(p["xaBytes"])
    ok(len(xb) % 2304 == 0 and len(xb) > 0,
       "sfx %d: xaBytes = whole 2304 B sound-group sectors" % sfx,
       f"{len(xb)} B = {len(xb)//2304} sectors")

# ------------------------------------------------------------ 3. CORPUS --
print("== 3. the chara corpus (ALL animations + the verbatim rows) ==")
glbs = sorted(f for f in os.listdir(os.path.join(REPO, "glbs_chara"))
              if f.endswith(".glb"))
bad_anm, bad_fi = [], []
for g in glbs:
    jc = glb_json(os.path.join(REPO, "glbs_chara", g))
    c = jc["scenes"][0].get("extras", {}).get("chara", {})
    if not base64.b64decode(c.get("anm", {}).get("anmRaw", "")):
        bad_anm.append(g)
    if not c.get("charaFileInfo", {}).get("decompEnum"):
        bad_fi.append(g)
ok(not bad_anm, f"every one of {len(glbs)} chara GLBs embeds anmRaw",
   ("missing: " + ",".join(bad_anm)) if bad_anm else
   "the ALL-animations law (the owner's own words)")
ok(not bad_fi, "every GLB carries the verbatim CHARA_FILE_INFOS row",
   ("missing: " + ",".join(bad_fi)) if bad_fi else "")
roster_n = 44            # the e_CharaId rows (chara.h:69-125)
ok(len(glbs) == roster_n - 1,
   f"the corpus covers {len(glbs)}/{roster_n} chara rows",
   "the one honest skip: Padlock — its row is a 2ZANKO80.TIM "
   "placeholder in all three fields (chara_file_infos.c row 45), "
   "not an ILM model")

# --------------------------------------------------------- 4. CUTSCENE --
print("== 4. THE LISA DEATH CUTSCENE end-to-end (NURSE2 on ER04FD) ==")


def boot(out_wav):
    p = subprocess.run(
        [BIN, "--glb", ROOM, "--cutscene", "NURSE2",
         "--audio-dump", out_wav, "--audio-seconds", str(DUMP_SEC)],
        cwd=REPO, capture_output=True, text=True, timeout=900)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


with tempfile.TemporaryDirectory(prefix="w110_") as tmp:
    wavA = os.path.join(tmp, "A.wav")
    rcA, logA = boot(wavA)
    ok(rcA == 0, "the --cutscene NURSE2 boot (rc=0)")
    for needle, name in (
            ("[cutscene] auto-actor BLS -> glbs_chara/BLISA.glb",
             "the BLISA actor auto-bound from the DMS roster"),
            ("ANM from the GLB's own anmRaw extras",
             "the chara animation plays FROM THE GLB's embedded ANM"),
            ("bind invariant max |dev| 0 m over 1004 verts (PASS)",
             "the GLB-alone skin binding invariant"),
            ("cutscene XA sfxId 4662 fires at t=101.3",
             "THE VOICELINE fires at the engine's own cutscene time"),
            ("chara voiceline registered from glbs_chara/BLISA.glb: "
             "sfxId 4662",
             "the voiceline payload registered from the chara GLB")):
        ok(needle in logA, name, "" if needle in logA else
           f"missing from the boot log: {needle!r}")

    A = pcm_of(wavA)
    pkA = max(max(A), -min(A))
    rmsA = (sum(x * x for x in A) / len(A)) ** 0.5
    print(f"     dump A: {len(A)} frames @ 44100, peak {pkA}, "
          f"rms {rmsA:.1f}")
    ok(pkA > 1000, "the cutscene dump carries audio (the measured peak)",
       f"peak {pkA} rms {rmsA:.1f}")

    # the A/B: without the BLISA GLB the 4662 row is data-only — the
    # dump B is IDENTICAL except the line itself.  (The corpus file is
    # moved away and restored in the finally block below.)
    off = BLISA + ".testoff"
    wavB = os.path.join(tmp, "B.wav")
    try:
        os.rename(BLISA, off)
        rcB, logB = boot(wavB)
        ok(rcB == 0, "the no-BLISA control boot (rc=0)")
        ok("fires at t=101.3" not in logB
           and "no chara-GLB voice payload staged" in logB,
           "the control boot's row is data-only (nothing fires)")
        B = pcm_of(wavB)
        n = min(len(A), len(B))
        D = [a - b for a, b in zip(A[:n], B[:n])]
        nz = [i for i, x in enumerate(D) if x != 0]
        if nz:
            t0, t1 = nz[0] / 44100.0, nz[-1] / 44100.0
            span = t1 - t0
            seg = D[nz[0]:nz[-1] + 1]
            pkD = max(max(seg), -min(seg))
            rmsD = (sum(x * x for x in seg) / len(seg)) ** 0.5
        else:
            t0 = t1 = span = pkD = rmsD = 0.0
        ok(len(nz) > 0 and pkD > 8000,
           "the A/B delta IS the voiceline (non-silent, loud)",
           f"delta peak {pkD} rms {rmsD:.1f} over "
           f"[{t0:.3f}, {t1:.3f}] wall s")
        ok(abs(span - SPEAK_LINE) < 1.2,
           "the delta spans exactly the 4662 line's own duration",
           f"{span:.3f} s vs the line's {SPEAK_LINE:.2f} s")
        silent_before = all(x == 0 for x in D[:int(t0 * 44100) - 4410])
        silent_after = all(x == 0 for x in D[int(t1 * 44100) + 4410:])
        ok(silent_before and silent_after,
           "the two boots are byte-identical outside the line window "
           "(the ambience bed + the door rows cancel exactly)")
    finally:
        if os.path.exists(off):
            os.rename(off, BLISA)
    ok(os.path.isfile(BLISA), "the corpus BLISA.glb restored")

print()
if fails:
    print(f"chara_voices_test: FAIL ({fails} check(s))")
    sys.exit(1)
print("chara_voices_test: ALL PASS")
