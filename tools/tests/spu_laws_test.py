#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spu_laws_test.py — W136-T3: the SPU voice-steal, 3D positional, and
reverb laws (W236: the registers + the WIRED convolver).

THE PORTED ITEM (CUTSCENE_LOADER_DESIGN.md §6, NOT-PORTED #13):
  "Reverb (data only), 3D positional SFX, the SPU voice steal law."
  (W236 closed the reverb half: the data is now CONSUMED — the verbatim
  swanstation process_reverb convolver, src/sh1_reverb.h, attached at
  mix_frame_at; this gate keeps proving the DATA laws verbatim.)

THE LAWS (silent-hill-decomp, read LIVE below — never hardcoded):

1. THE SPU VOICE-STEAL LAW — the law that governs every SFX key-on:
     SD_Init            sd_call.c:306-320  SdSetReservedVoice(
                                           SD_VOICE_COUNT) — 24 (libsd.h:11)
     SdVoKeyOn          smf_snd.c:1217-1295, 0x800A0AA0:
       pass 1 :1259-1268  vc = 0; while (SpuGetKeyStatus(spu_ch_tbl[vc])
                              != SPU_OFF) { if (++vc > 23) { vc = -1;
                              break; } } — the FIRST hardware-off voice
       pass 2 :1271-1285  while (SmfGetPort(vc)->stat_16 != 0) { ... }
                              — the FIRST driver-free voice: THE STEAL
                              (a voice whose release tail still sounds)
       drop   :1287-1290  vc = -1 — SdUtKeyOnV NEVER runs; Sd_SfxPlay's
                              u8 voiceIdx = 0xFF >= 24 -> NO_VALUE
                              (sd_call.c:488-496): the tone is dropped
     SdUtKeyOnV's kill  smf_snd.c:1420-1426  rr_off(vo) (ADSR 0/0 +
                              a_mode 5, smf_io.c:808-816) + SpuSetKey
                              SPU_OFF until status 2/0 — the stolen
                              voice's old sound is cut; the key-on
                              restarts it (Voice::KeyOn, spu.cpp:972-988)
     The unconditional tracking clear sd_call.c:477-484 — a dropped
                              key-on still unbinds the old voices.

2. THE 3D POSITIONAL LAW:
     Sfx_DistanceAttenuatedVolumeGet  sfx.c:98-149 — the 2^-x dual
                              attenuation (the W134-A9 port carried the
                              source term; the camera term collapses at
                              the port's camera-listener)
     Vc_StereoBalanceGet     vc_util.c:361-388, 0x80040A64 — the pan:
                              offset = sound - camPos (Q12_TO_Q6 :378-380),
                              VectorNormal (the GTE unit, 4096 = 1.0),
                              dot = Math_MultiplyMatrix(viewMat, dir)
                              (math.h:137-140 — the view matrix's FIRST
                              COLUMN dot, >> 17), balance = CLAMP(dot,
                              -127, 127); feeds Sd_SfxPlay's balance arg
                              (sfx.c:168 -> :202), where balance > 0 cuts
                              the LEFT channel (sd_call.c:441).

3. THE REVERB DATA (the registers the game writes — W236: now consumed
   by the verbatim convolver, src/sh1_reverb.h, cited at the site):
     SD_InitStruct      sd_call.c:322-345 — SdUtSetReverbType(1) (:327,
                        SPU_REV_MODE_ROOM, libspu.h:197), SpuClearReverb
                        WorkArea(1) (:328), SdUtReverbOn (:329), depth
                        20/20 (:332-334 — SdUtSetReverbDepth's (d<<16)>>8
                        form, smf_snd.c:1129-1138), serial reverb OFF
                        (:335)
     _spu_rev_param[172]  smf_tables.h:6-29 — the game's OWN preset
                        table (10 mode blocks of 17 u32; block 1's 32
                        coefficient u16 in swanstation's rev[0..31]
                        order, spu.h:270-305)
     _spu_rev_startaddr[10]  lib/libspu/s_rmp0.o .data — the work-area
                        starts (mode 1 = 0xFB28)
     sd_reverb_area_size[10]  smf_tables.h:1-4 (ROOM = 0x26C0)
     g_Sd_ReverbDepths[36]  sd_dat.c:31-37 + the ambient-task depth law
                        (sd_call.c:1314-1321 -> Sd_SetReverbDepth
                        :1256-1264)
     the per-voice gate   smf_snd.c:1520-1527 — VagAtr.mode & (1<<2) ->
                        SpuSetReverbVoice(true, voice)

THE PORT (src/sh1_audio.c, W136-T3): the g_spu24 24-voice table (the
allocation law above, verbatim, at sfx_keyon_dispatch); the pan law
(sfx_stereo_balance_get + the listener-basis surface
sh1_audio_sfx_listener_view, src/sh1_audio_sfx.h); the reverb data block
(SH1_SPU_REV_PARAM / STARTADDR / AREA_SIZE / SH1_SD_REVERB_DEPTHS + the
boot dump + the per-voice reverbOn bit).

CONTROL: on pristine main (a0fdbea5) this gate FAILS — the tables, the
spu/rev prints and the steal/pan forms did not exist (checks 2, 3, 5,
6 below are the branch's own).

Usage: python3 tools/tests/spu_laws_test.py [BIN]
       BIN defaults to the repo's ./fog_poc (SKIP when not built).
       The decomp root: $SH1_DECOMP or /home/z/my-project/repos/
       silent-hill-decomp (the legacy /home/z/my-project/silent-hill-
       decomp path is the fallback).
Exit 0 PASS / 1 FAIL.  Everything runs in a temp dir.
"""
import base64
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]) \
    else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", "") or next(
    (p for p in ("/home/z/my-project/repos/silent-hill-decomp",
                 "/home/z/my-project/silent-hill-decomp")
     if os.path.isdir(os.path.join(p, "src", "bodyprog"))),
    "/home/z/my-project/repos/silent-hill-decomp")
BANK = os.path.join(REPO, "input", "SND", "MAP000.VAB")   # the tracked bank

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def lines_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").readlines()


def text_of(path):
    return "".join(lines_of(path))


# ---------------------------------------------------------------- the law
def parse_vab_info_table():
    """g_Vab_InfoTable[420] (sd_dat.c:815+): {tone, type, prog, note,
    volumeMin} — the same parser as sfx_dispatch_test.py."""
    t = text_of(os.path.join(DECOMP, "src/bodyprog/sound/sd_dat.c"))
    m = re.search(r"g_Vab_InfoTable\[420\]\s*=\s*\{(.*?)\n\};", t, re.S)
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    body = body.replace("TYPE_AND_PROG_SFX(", "").replace(")", ",")
    TY = {"BaseAudio": 0, "Weapon": 1, "Ambient": 2, "MusicKeys": 3}
    rows = []
    for rm in re.finditer(r"\{([^{}]*)\}", body):
        parts = [p.strip() for p in rm.group(1).split(",") if p.strip()]
        if len(parts) < 5:
            continue
        if parts[2].startswith("AudioType_"):
            typ = TY[parts[2][len("AudioType_"):]]
            prog = int(parts[3])
        else:
            typ, prog = int(parts[2]) >> 8, int(parts[2]) & 0xFF
        rows.append((int(parts[0]), typ, prog, int(parts[-2]),
                     int(parts[-1])))
    assert len(rows) == 420, len(rows)
    return rows


class VabBank:
    """The .VAB header/program/tone parser (the VABHdr/ProgAtr/VagAtr
    layout, psyq libsnd.h:98-137) + the mode byte for the reverb gate."""

    def __init__(self, data):
        assert data[:4] in (b"pVAB", b"pBAV"), data[:4]
        self.data = data
        self.ps = struct.unpack_from("<H", data, 0x12)[0]
        self.ts = struct.unpack_from("<H", data, 0x14)[0]
        self.vs = struct.unpack_from("<H", data, 0x16)[0]
        self.mvol, self.pan = data[0x18], data[0x19]
        self.fsize = struct.unpack_from("<I", data, 0x0C)[0]
        self.progs = []
        for p in range(128):
            tones, mvol, prior, mode, mpan = struct.unpack_from(
                "<BBBBB", data, 0x20 + p * 16)
            self.progs.append({"tones": tones, "mvol": mvol,
                               "mpan": mpan})
        self.vagatrs = []
        for i in range(16 * self.ps):
            o = 0x820 + i * 32
            (prior, mode, vol, pan, center, shift, mn, mx) = \
                struct.unpack_from("<8B", data, o)
            adsr1, adsr2 = struct.unpack_from("<HH", data, o + 16)
            vag, = struct.unpack_from("<H", data, o + 22)
            self.vagatrs.append({
                "prior": prior, "mode": mode, "vol": vol, "pan": pan,
                "center": center, "shift": shift, "min": mn, "max": mx,
                "adsr1": adsr1, "adsr2": adsr2, "vag": vag})

    def compact_prog(self, prog):
        c = 0
        for p in range(prog):
            if self.progs[p]["tones"]:
                c += 1
        return c

    def tones_for_note(self, prog, note):
        """SdVoKeyOn's own selection (smf_snd.c:1250-1257)."""
        c = self.compact_prog(prog)
        out = []
        for tone in range(self.progs[prog]["tones"]):
            gi = c * 16 + tone
            if gi >= len(self.vagatrs):
                continue
            a = self.vagatrs[gi]
            if a["vag"] != 0 and a["min"] <= note <= a["max"]:
                out.append((tone, a))
        return out

    def tone_atr(self, prog, tone):
        """SdUtKeyOnV's direct index (prog*16)+tone (smf_snd.c:1411)."""
        return self.vagatrs[prog * 16 + tone]


def keyon_volume_gain(bank, prog, atr, voll, volr):
    """The SdUtKeyOnV volume chain twin (smf_snd.c:1469-1511): the pan
    sum, the double-mvol product, the mono collapse (sd_mono_st_flag,
    smf_snd.c:1503-1507)."""
    pan = (bank.pan + bank.progs[prog]["mpan"] + atr["pan"]) - 0x80
    pan = max(0, min(0x7F, pan))
    m = (bank.mvol * bank.progs[prog]["mvol"] * atr["vol"]) >> 7
    if pan >= 0x40:
        r = m
        l = ((0x40 - (pan & 0x3F)) * (r * 2)) >> 7
    else:
        l = m
        r = (pan * (l * 2)) >> 7
    l = (l * bank.mvol) >> 7
    r = (r * bank.mvol) >> 7
    lv = (l * voll) >> 7
    rv = (r * volr) >> 7
    mono = (lv + rv) >> 1
    return max(0, min(0x3FFF, mono))


# ------------------------------------------------------------- the fixture
def make_glb(obj, bin_bytes):
    j = json.dumps(obj, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    b = bin_bytes + b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(b)
    out = b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j
    out += struct.pack("<I", len(b)) + b"BIN\0" + b
    return out


def make_room_glb(vab_bytes, xa_id, reverb_depth):
    """The synthetic room GLB (the sfx_dispatch_test fixture form + the
    src block's own reverbDepth — the ambient task's depth row)."""
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    binb = pos + uv
    obj = {
        "scene": 0,
        "scenes": [{"nodes": [0], "extras": {
            "SH1X": {
                "audio": {
                    "src": {"vab": "MAP000.VAB",
                            "reverbDepth": reverb_depth},
                    "bed": [],
                    "events": [{"kind": "xa", "at": 1.0, "sfxId": xa_id}],
                    "vab": {"vabBytes": base64.b64encode(vab_bytes).decode()}
                }
            },
            "chara": {"voices": []}
        }}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{
            "attributes": {"POSITION": 0, "TEXCOORD_0": 1}
        }]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3,
             "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 1, "componentType": 5126, "count": 3,
             "type": "VEC2", "min": [0, 0], "max": [1, 1]},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36},
            {"buffer": 0, "byteOffset": 36, "byteLength": 24},
        ],
        "buffers": [{"byteLength": 60}],
        "asset": {"version": "2.0"},
    }
    return make_glb(obj, binb)


def boot(cwd, glb_name, env_extra, dump, secs=0.5):
    env = dict(os.environ)
    env.update(env_extra)
    # W143: the reverb boot-dump asserts want the VERBOSE tier
    env["FOGPOC_VERBOSE"] = "1"
    p = subprocess.run(
        [BIN, "--glb", glb_name,
         "--camdat", os.path.join(REPO, "input", "camdat.json"),
         "--audio-dump", dump, "--audio-seconds", str(secs)],
        cwd=cwd, capture_output=True, text=True, env=env, timeout=300)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    if not os.path.isfile(BIN):
        print(f"SKIP: {BIN} not built (make first)")
        return 0
    if not os.path.isdir(DECOMP):
        print(f"SKIP: no decomp at {DECOMP} (set $SH1_DECOMP)")
        return 0
    if not os.path.isfile(BANK):
        print(f"SKIP: no tracked bank {BANK}")
        return 0
    print("=" * 72)
    print("W136-T3 SPU LAWS TEST (the steal / the pan / the reverb data)")
    print("=" * 72)
    fails = 0
    tmp = tempfile.mkdtemp(prefix="w136_spu_")
    try:
        # ---- 1. THE DECOMP LAW (read LIVE) --------------------------------
        print("== 1. THE DECOMP LAW ==")
        sd = lines_of(os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c"))
        smf = lines_of(os.path.join(DECOMP, "src/bodyprog/libsd/smf_snd.c"))
        smf_io = lines_of(os.path.join(DECOMP, "src/bodyprog/libsd/smf_io.c"))
        vc = lines_of(os.path.join(DECOMP, "src/bodyprog/view/vc_util.c"))
        mathh = lines_of(os.path.join(
            DECOMP, "include/bodyprog/math/math.h"))
        libsd = lines_of(os.path.join(
            DECOMP, "include/bodyprog/libsd/libsd.h"))
        sfx = lines_of(os.path.join(DECOMP, "src/bodyprog/sound/sfx.c"))

        fails += gate("the reserved-voice law: SdSetReservedVoice("
                      "SD_VOICE_COUNT) (sd_call.c:311, libsd.h:11 = 24)",
                      "SdSetReservedVoice(SD_VOICE_COUNT)" in sd[310]
                      and "#define SD_VOICE_COUNT 24" in "".join(libsd[:12]))
        fails += gate("SdVoKeyOn pass 1 — the first hardware-SPU_OFF voice "
                      "(smf_snd.c:1259-1268)",
                      "while (SpuGetKeyStatus(spu_ch_tbl[vc]) != SPU_OFF)"
                      in "".join(smf[1258:1269]))
        fails += gate("SdVoKeyOn pass 2 — the first driver-free voice "
                      "(the steal, smf_snd.c:1271-1285)",
                      "while (SmfGetPort(vc)->stat_16 != 0)" in
                      "".join(smf[1270:1286]))
        fails += gate("SdVoKeyOn's drop — vc = -1, no key-on "
                      "(smf_snd.c:1287-1290)",
                      "if (vc != -1)" in "".join(smf[1286:1291])
                      and "vc = SdUtKeyOnV" in "".join(smf[1286:1291]))
        fails += gate("Sd_SfxPlay's NO_VALUE form — voiceIdx >= "
                      "SD_VOICE_COUNT (sd_call.c:488-496)",
                      "g_Sd_VabPlayingInfo.voiceIdx < SD_VOICE_COUNT" in
                      "".join(sd[487:497]))
        fails += gate("Sd_SfxPlay's unconditional tracking clear "
                      "(sd_call.c:477-484)",
                      "g_Sd_AudioPlayingIdxList[i] == sfxId" in
                      "".join(sd[476:485]))
        fails += gate("SdUtKeyOnV's steal kill — rr_off + the key-off "
                      "wait (smf_snd.c:1420-1426)",
                      "rr_off(vo);" in "".join(smf[1419:1427])
                      and "while (stat != 2 && stat != 0)" in
                      "".join(smf[1419:1427]))
        fails += gate("rr_off's own form — ADSR 0/0 + a_mode 5 "
                      "(smf_io.c:808-816)",
                      "s_attr.adsr1  = 0;" in "".join(smf_io[807:817])
                      and "a_mode = 5;" in "".join(smf_io[807:817]))

        fails += gate("the pan law — Math_MultiplyMatrix's first-column "
                      "dot >> 17 (math.h:137-140)",
                      "m[2][0] * (vec).vz)) >> 17" in
                      "".join(mathh[136:141]))
        fails += gate("Vc_StereoBalanceGet — the dot + CLAMP(-127,127) "
                      "(vc_util.c:361-388)",
                      "Math_MultiplyMatrix(viewMat, dir)" in
                      "".join(vc[360:389])
                      and "CLAMP(dot, -127, 127)" in "".join(vc[360:389]))
        fails += gate("the distance attenuation law — the 2^-x source "
                      "term (sfx.c:98-149)",
                      "Math_Pow2NegClamped" in "".join(sfx[97:150]))

        fails += gate("the reverb boot — mode 1 + depth 20/20 + the "
                      "serial reverb off (sd_call.c:326-335)",
                      "SdUtSetReverbType(1);" in "".join(sd[325:336])
                      and "SdUtSetReverbDepth(20, 20);" in
                      "".join(sd[325:336])
                      and "Sd_SetReverbEnable(0);" in "".join(sd[325:336]))
        fails += gate("the depth form — (ldepth << 0x10) >> 8 "
                      "(smf_snd.c:1129-1138)",
                      "(ldepth << 0x10) >> 8" in "".join(smf[1128:1139]))
        fails += gate("the ambient-task depth law (sd_call.c:1314-1321)",
                      "g_Sd_ReverbDepths[task - 170]" in
                      "".join(sd[1313:1322]))
        fails += gate("the per-voice reverb gate — VagAtr.mode & (1<<2) "
                      "(smf_snd.c:1520-1527)",
                      "sd_vag_atr->mode & (1 << 2)" in
                      "".join(smf[1519:1528]))

        # ---- 2. THE EMBEDDED TABLES (verbatim against the live decomp) --
        print("== 2. THE EMBEDDED TABLES ==")
        src = text_of(os.path.join(REPO, "src/sh1_audio.c"))
        tabs = text_of(os.path.join(
            DECOMP, "src/bodyprog/libsd/smf_tables.h"))
        m = re.search(r"_spu_rev_param\[172\] = \{(.*?)\};", tabs, re.S)
        vals = [int(x, 16) for x in re.findall(
            r"0x[0-9A-Fa-f]+", m.group(1))]
        em = re.search(r"SH1_SPU_REV_PARAM\[172\] = \{(.*?)\n\};",
                       src, re.S)
        em_vals = [int(x, 0) for x in re.findall(
            r"0x[0-9A-Fa-f]+", em.group(1))] if em else []
        fails += gate("SH1_SPU_REV_PARAM == _spu_rev_param verbatim "
                      "(172 u32, smf_tables.h:6-29)",
                      em_vals == vals, f"{len(em_vals)} values")
        m2 = re.search(r"sd_reverb_area_size\[10\] = \{(.*?)\};", tabs, re.S)
        area = [int(x, 16) for x in re.findall(
            r"0x[0-9A-Fa-f]+", m2.group(1))]
        em2 = re.search(r"SH1_SPU_REV_AREA_SIZE\[10\] = \{(.*?)\n\};",
                        src, re.S)
        em_area = [int(x, 0) for x in re.findall(
            r"0x[0-9A-Fa-f]+", em2.group(1))] if em2 else []
        fails += gate("SH1_SPU_REV_AREA_SIZE == sd_reverb_area_size "
                      "verbatim (10 entries, smf_tables.h:1-4)",
                      em_area == area, f"{len(em_area)} values")
        em3 = re.search(r"SH1_SPU_REV_STARTADDR\[10\] = \{(.*?)\n\};",
                        src, re.S)
        em_start = [int(x, 0) for x in re.findall(
            r"0x[0-9A-Fa-f]+", em3.group(1))] if em3 else []
        fails += gate("SH1_SPU_REV_STARTADDR == _spu_rev_startaddr "
                      "verbatim (lib/libspu/s_rmp0.o .data: mode 1 = "
                      "0xFB28)",
                      em_start[1] == 0xFB28 if len(em_start) == 10 else
                      False, f"{em_start}")
        sdd = text_of(os.path.join(DECOMP, "src/bodyprog/sound/sd_dat.c"))
        m4 = re.search(r"g_Sd_ReverbDepths\[36\] = \{(.*?)\};", sdd, re.S)
        depths = [int(x) for x in re.findall(r"\b\d+\b", m4.group(1))]
        em4 = re.search(r"SH1_SD_REVERB_DEPTHS\[36\] = \{(.*?)\n\};",
                        src, re.S)
        em_depths = [int(x) for x in re.findall(
            r"\b\d+\b", em4.group(1))] if em4 else []
        fails += gate("SH1_SD_REVERB_DEPTHS == g_Sd_ReverbDepths verbatim "
                      "(36 entries, sd_dat.c:31-37)",
                      em_depths == depths, f"{len(em_depths)} values")

        # ---- the chosen id: LIVE-resolved (1 tone, ADSR-carrying) -------
        table = parse_vab_info_table()
        bank = VabBank(open(BANK, "rb").read())
        chosen = None
        for i, (tone, typ, prog, note, vmin) in enumerate(table):
            if typ != 2 or note == 0:
                continue
            ts = bank.tones_for_note(prog, note)
            if len(ts) == 1 and (ts[0][1]["adsr1"] | ts[0][1]["adsr2"]):
                chosen = (1280 + i, prog, note, vmin, ts)
                break
        fails += gate("a live-resolved 1-tone ADSR-carrying Ambient id "
                      "exists in MAP000.VAB", chosen is not None,
                      f"id {chosen[0]}" if chosen else "none")
        if not chosen:
            raise SystemExit(1)
        cid, cprog, cnote, cvmin, ctones = chosen
        tone0, atr0 = ctones[0]
        print(f"   chosen id {cid}: prog {cprog} note {cnote} volMin "
              f"{cvmin} — tone {tone0} (mode {atr0['mode']}, adsr "
              f"0x{atr0['adsr1']:X}/0x{atr0['adsr2']:X})")

        # ---- 3. THE E2E — THE STEAL LAW ----------------------------------
        print("== 3. THE STEAL LAW E2E ==")
        glb_bytes = make_room_glb(open(BANK, "rb").read(), 4149, 60)
        glb_path = os.path.join(tmp, "room.glb")
        open(glb_path, "wb").write(glb_bytes)
        # 26 fires of the 1-tone id: 24 claim spu 0..23, 2 DROP; the
        # stop-all (task 16) frees the ports while the release tails
        # sound; the 27th fire STEALS voice 0
        idlist = [str(cid)] * 26 + ["16", str(cid)]
        rc, log = boot(tmp, "room.glb", {"FOGPOC_SFXTEST": ",".join(idlist)},
                       os.path.join(tmp, "out.wav"))
        fails += gate("the boot exits 0", rc == 0, f"rc={rc}")

        spu_seq = [int(m.group(1)) for m in re.finditer(
            r"\[sfx\]   tone \d+: .*? spu (\d+),", log)]
        fails += gate("the first 24 key-ons claim the SPU voices 0..23 "
                      "in order (the pass-1 first-off law, "
                      "smf_snd.c:1259-1268)",
                      spu_seq[:24] == list(range(24)),
                      f"{spu_seq[:27]}")
        drops = log.count("DROP: no SPU voice")
        fails += gate("the 25th/26th fires drop — NO_VALUE (the both-pass "
                      "failure, smf_snd.c:1261-1290)",
                      drops == 2, f"{drops} drop(s)")
        fails += gate("the drop's own return form prints (Sd_SfxPlay "
                      "returns NO_VALUE, sd_call.c:488-499)",
                      "0 voice(s) fired, 1 tone(s) dropped" in log)
        fails += gate("the stop-all releases 24 voices + frees the ports "
                      "(Sd_AllSfxWithRRStop, sd_call.c:690-698)",
                      "stop-all: 24 voice(s) released" in log)
        steals = [l for l in log.splitlines() if "STEAL: SPU voice" in l]
        fails += gate("the re-fire after the stop-all STEALS the "
                      "still-releasing voice 0 (stat_16 == 0, "
                      "smf_snd.c:1271-1285)",
                      len(steals) == 1 and "SPU voice 0 taken" in
                      steals[0], steals[0] if steals else "no steal line")
        fails += gate("the stolen voice's old sound is cut (rr_off + the "
                      "key-off wait, smf_snd.c:1420-1426; smf_io.c:808-"
                      "816)",
                      "the old sound cut (rr_off, smf_io.c:808-816" in
                      "".join(steals))
        last_tone = [l for l in log.splitlines()
                     if l.startswith(f"[sfx]   tone {tone0}:")]
        fails += gate("the stolen voice's tone line re-fires with the "
                      "full attr law (VAG/pitch/gain/adsr) on spu 0",
                      len(last_tone) == 25 and ", spu 0, rev "
                      in last_tone[-1],
                      f"{len(last_tone)} tone lines")

        # ---- 4. THE PAN LAW E2E ------------------------------------------
        print("== 4. THE PAN LAW E2E ==")
        # the Python twin of the full chain at d=10 (the 0.5 source
        # attenuation, sfx.c:124-126) with balance applied at the
        # Sd_SfxPlay site (sd_call.c:433-443)
        base_tv = 127 + cvmin - ((127 + cvmin) * 128) // 255
        def twin_gain(balance):
            volL = volR = base_tv
            if balance < 0:
                volR -= (volL * (-balance)) >> 7      # sd_call.c:437
            elif balance > 0:
                volL -= (volL * balance) >> 7         # sd_call.c:441
            voll = (volL * 127) >> 7
            volr = (volR * 127) >> 7
            return keyon_volume_gain(bank, cprog, atr0, voll, volr) / \
                16383.0
        g127 = twin_gain(127)
        g0 = twin_gain(0)
        for tag, view, pos, want in (
                ("right (dir +X, view col +X -> balance +127: the LEFT "
                 "channel cut, sd_call.c:441)",
                 "4096,0,0", f"{cid},10,0,0", g127),
                ("left (dir -X -> balance -127: the RIGHT channel cut, "
                 "sd_call.c:437)", "4096,0,0", f"{cid},-10,0,0", g127),
                ("perpendicular (dir +Z -> balance 0: centered)",
                 "4096,0,0", f"{cid},0,0,10", g0),
                ("mono default (no basis staged: the engine's own form, "
                 "vc_util.c:371-374)", None, f"{cid},10,0,0", g0)):
            env = {"FOGPOC_SFXAT": pos}
            if view:
                env["FOGPOC_SFXVIEW"] = view
            rc2, log2 = boot(tmp, "room.glb", env,
                             os.path.join(tmp, "out2.wav"))
            lines_at = [l for l in log2.splitlines()
                        if l.startswith(f"[sfx]   tone {tone0}:")]
            got = float(re.search(r"gain ([\d.]+)",
                                  lines_at[0]).group(1)) if lines_at else -1
            fails += gate(f"the pan form {tag}", len(lines_at) == 1
                          and abs(got - want) < 0.02,
                          f"expected gain {want:.3f}; got "
                          f"'{lines_at[0] if lines_at else 'no line'}'")
        rc3, log3 = boot(tmp, "room.glb",
                         {"FOGPOC_SFXVIEW": "4096,0,0",
                          "FOGPOC_SFXAT": f"{cid},10,0,0"},
                         os.path.join(tmp, "out3.wav"))
        fails += gate("the listener-basis surface prints its staging "
                      "(the FOGPOC_SFXVIEW harness knob)",
                      "listener view column staged (4096.0, 0.0, 0.0)" in
                      log3)
        fails += gate("the pan API is exposed in the audio header "
                      "(src/sh1_audio_sfx.h — the camera wiring point)",
                      "void sh1_audio_sfx_listener_view" in
                      text_of(os.path.join(REPO, "src/sh1_audio_sfx.h")))

        # ---- 5. THE REVERB DATA E2E --------------------------------------
        print("== 5. THE REVERB DATA E2E ==")
        regs = []
        for i in range(16):
            regs.append(vals[17 + 1 + i] & 0xFFFF)
            regs.append(vals[17 + 1 + i] >> 16)
        regs_s = " ".join(f"{r:04X}" for r in regs)
        fails += gate("the boot dump: mode 1 = SPU_REV_MODE_ROOM "
                      "(SdUtSetReverbType(1), sd_call.c:327)",
                      "the boot law: mode 1 = SPU_REV_MODE_ROOM" in log)
        fails += gate("the boot dump: mBASE 0xFB28 — the RAW startaddr "
                      "the game writes to 0x1F801DA2; the ROOM work area "
                      "at byte 0x7D940, size 0x26C0 (W236: the disasm-"
                      "verified units law, startaddr*8 + size = 0x80000)",
                      "mBASE 0xFB28 (the RAW _spu_rev_startaddr[1] the "
                      "game writes to 0x1F801DA2" in log
                      and "the work "
                      "area at byte 0x7D940, size 0x26C0" in log)
        fails += gate("the boot dump: depth L/R 0x1400 (the 20/20 boot "
                      "law, sd_call.c:334)",
                      "depth L/R 0x1400" in log)
        mline = next((l for l in log.splitlines()
                     if l.startswith("[reverb]   rev[0..31]")), "")
        fails += gate("the boot dump: the 32 coefficient registers are "
                      "the game's own ROOM preset verbatim (block 1 of "
                      "_spu_rev_param, the rev[0..31] order, "
                      "spu.h:270-305)",
                      mline.split("=")[-1].strip().startswith(regs_s),
                      f"expected {regs_s[:44]}...; got "
                      f"{mline[:70]}")
        fails += gate("the boot dump: master ON + the serial reverb OFF "
                      "(SdUtReverbOn / Sd_SetReverbEnable(0), "
                      "sd_call.c:329/:335)",
                      "master ON" in log and "serial-input reverb OFF"
                      in log)
        fails += gate("the room depth prints with its own vLOUT/vROUT "
                      "form (the ambient task's depth row — the fixture "
                      "carries reverbDepth 60 -> 60 << 8 = 0x3C00)",
                      f"room depth 60 (Sd_SetReverbDepth" in log and
                      "0x3C00" in log)
        fails += gate("the per-voice reverb bit rides the tone line "
                      "(VagAtr.mode & 4 — smf_snd.c:1520-1527)",
                      f"rev {1 if atr0['mode'] & 4 else 0}\n" in log)

        # ---- 6. THE SOURCE CITES -----------------------------------------
        print("== 6. THE SOURCE CITES ==")
        fails += gate("the port carries the 24-voice table with the "
                      "two-pass allocation (src/sh1_audio.c)",
                      "SH1_SPU_VOICE_COUNT 24" in src
                      and "spu24_busy" in src
                      and "g_spu24[vc].owner != 0" in src)
        fails += gate("the pan law carries the engine's exact forms "
                      "(the >>17 dot + the CLAMP)",
                      ">> 17" in src and "dot > 127" in src and
                      "dot < -127" in src)
        fails += gate("the reverb section documents the renderer's own "
                      "law (ProcessReverb, spu.cpp:1553-1633)",
                      "spu.cpp:1553-1633" in src)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    print("=" * 72)
    n = len(GATES)
    bad = sum(1 for _, ok, _ in GATES if not ok)
    print(f"{'ALL PASS' if bad == 0 else f'{bad} FAIL'} — {n - bad}/{n} gates")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
