#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sfx_dispatch_test.py — W134-A9: the SdVoKeyOn SFX runtime dispatch gate.

THE OWNER'S BUG (verbatim): "sound effects are not here" + "Fix the sound
effects and voiceline production!" — the PoC retained the embedded VAB
banks (W118) but had NO runtime SFX dispatch: no SdVoKeyOn twin, so the
~420 SFX ids (doors, footsteps, weapons, one-shots, the cutscene
sfxCalls) never played, and the driver walk's SD_Call(1280..1791) rows
only PRINTED.

THE LAW (silent-hill-decomp, cited at each check — read LIVE below, never
hardcoded):
  SD_Call's task map        sd_call.c:105-149 (case 5/6 = Sfx play)
  Sd_SfxPlay               sd_call.c:406-500 (the resolution + volume law)
  SdVoKeyOn                smf_snd.c:1217-1295 (the ALL-TONES-IN-RANGE
                            walk + the 24-voice allocation)
  SdUtKeyOnV               smf_snd.c:1371-1450 (the VAG address law +
                            the ADSR/volume/pitch attr writes)
  g_Vab_InfoTable[420]     sd_dat.c:815+ (the id -> tone/prog/note/volMin)
  Sfx_Base = 1280          sfx_ids.h:7

THE PORT (src/sh1_audio.c, W134-A9): sh1_audio_sfx_play(id, sdVol,
balance) — the verbatim resolution law: sfxId-1280 -> SH1_VAB_INFO (the
embedded verbatim table) -> {type, prog, note, volumeMin} -> the bank in
scope (the retained ambient bank + the boot slot-0 BASE.VAB probed once
from the staged disk, game_main.c:36-41) -> the compacted-c tone walk ->
the VAG address (size-table prefix sum * 8) -> the DuckStation SPU-ADPCM
decode -> a pool voice with the verbatim ADSR pair + Note2Pitch pitch +
the full SdUtKeyOnV volume chain (mono-collapsed, the engine's own
sd_mono_st_flag law).  The API surface is exposed in src/sh1_audio_sfx.h
(W134-A9 contract: the primary wires sh1_dms.c's walk through
sh1_audio_sd_call later); a sfxId whose bank is not loaded REJECTS with a
print (the engine's own failed-task form).

THE VOICELINE PRODUCTION FIX (the same wave): the page-gate XA-length
query sh1_audio_dialogue_xa_length(sfxId) (the payload's decoded
duration — frames/rate populated at REGISTRATION time) + the EAGER
speaker registration (the room/cutscene boot pulls the corpus scan BEFORE
playback — the A4 root-cause-D mid-cutscene 266 MB re-scan freeze/OOM
family that skipped LAST5's voicelines).

THE FIXTURE (fully synthetic — no shipped-corpus dependency): a minimal
GLB (one triangle: scene_load's own mesh requirement) carrying
  scenes[0].extras.SH1X.audio.vab.vabBytes = input/SND/MAP000.VAB
      (the TRACKED bank — the ambient slot),
  scenes[0].extras.SH1X.audio.events = [{kind:"xa", sfxId:4149}]
      (the room-side eager speaker pass's trigger),
  scenes[0].extras.chara.voices = [{sfxId:4149, payload:{wav44: <0.5 s>}}]
      (the corpus-scan registration — the booted GLB's own dir),
  input/SND/BASE.VAB staged beside it (the engine's boot slot-0 law)
      when the local game rip carries one (the door/menu family).

CHECKS:
  1. THE DECOMP LAW  — Sd_SfxPlay/SdVoKeyOn/SdUtKeyOnV's own lines + the
       420-row table + Sfx_Base read LIVE from the decomp source.
  2. THE EMBEDDED TABLE — src/sh1_audio.c's SH1_VAB_INFO is the verbatim
       420-row g_Vab_InfoTable (row-by-row against the live decomp parse)
       and PitchTbl matches smf_tables.h (the Note2Pitch law's own table).
  3. THE E2E — the dispatch on the loaded bank: a chosen Ambient id
       (resolved LIVE from the decomp table against MAP000.VAB's own
       VagAtr key ranges) FIRES with the exact engine values (the VAG
       number, the decoded frame count, the Note2Pitch pitch, the full
       SdUtKeyOnV volume-chain gain — each recomputed here in the Python
       twin of the same law).
  4. THE REJECTS — the weapon slot (not loaded — the equip-time bank),
       the out-of-domain id, Sfx_Base itself (NO_VALUE), and the SFX stop
       families (the stop / stop-last / stop-all forms).
  5. THE SLOT-0 BOOT LAW — BASE.VAB staged: a BaseAudio row (the door
       family) fires through the boot slot-0 bank (game_main.c:36-41).
  6. THE VOICELINE LAW — the eager speaker pass runs at the ROOM BOOT
       (the print order: the eager pass BEFORE the length query), the
       synthetic line registers from the booted GLB's own chara extras,
       and sh1_audio_dialogue_xa_length returns the payload's own
       duration (0.5 s / 22050 frames @ 44100 Hz), 0 for a data-only id.
  7. THE TASK MAP (W153-A) — the COMPLETE SD_Call dispatch, live: the
       high-byte category switch's own arms (case 0 BranchCTRL, case 3/4
       the channel-set family, case 5/6-7/8-11/12 the SFX families, case
       16..22 the XA play family [4096,5887] ONLY, NO default — > 5887
       silent), the BranchCTRL rows verbatim (1/2 the mono/stereo
       Sd_AudioSystemSet forms with the CdMix matrices, 3/4 muteGame,
       16/17/18, the 21->20->19 FALL-THROUGH CHAINS, 22/23 the
       bgmFadeSpeed pair), the BGM laws (Sd_BgmStopTaskAdd -> the -Q7(
       1/32) ramp, func_80046A70's song-start 40/40), the port's shipped
       form, and the E2E rows (1/2/3/4/18/20/21/22/769 fire through the
       dispatch; 5887 fires the XA family's LAST reachable id; 5888/6000
       are the silent no-ops).

Usage: python3 tools/tests/sfx_dispatch_test.py [BIN]
       BIN defaults to the repo's ./fog_poc (SKIP when not built).
       The decomp root: $SH1_DECOMP or /home/z/my-project/silent-hill-decomp.
Exit 0 PASS / 1 FAIL.  Everything runs in a temp dir.
"""
import base64
import json
import math
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]) \
    else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/silent-hill-decomp")
BANK = os.path.join(REPO, "input", "SND", "MAP000.VAB")   # the tracked bank
BASE_SRC = "/home/z/my-project/sh1_assets/SND/BASE.VAB"   # the rip's slot-0

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


# ---------------------------------------------------------------- the law
def lines_of(path):
    return open(path, "r", encoding="utf-8", errors="replace").readlines()


def text_of(path):
    return "".join(lines_of(path))


def parse_vab_info_table():
    """sd_dat.c:815+ — g_Vab_InfoTable[420] rows
    {tone(audioVabIdx), type, prog, noteIdx, volumeMin} (the gen_audio_
    table.py:139-174 twin)."""
    import re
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
    """The _VabBank twin (ipd2gltf.py:3087-3187 — the SH1 VH layout)."""

    def __init__(self, data):
        assert data[:4] in (b"pVAB", b"pBAV"), data[:4]   # both magics
        self.data = data
        self.ps = struct.unpack_from("<H", data, 0x12)[0]
        self.ts = struct.unpack_from("<H", data, 0x14)[0]
        self.vs = struct.unpack_from("<H", data, 0x16)[0]
        self.mvol, self.pan = data[0x18], data[0x19]
        self.fsize = struct.unpack_from("<I", data, 0x0C)[0]
        self.vh = 0xA20 + self.ps * 0x200
        self.size_tab = struct.unpack_from("<256H", data, 0x820 + self.ps * 0x200)
        self.progs = []
        for i in range(128):
            tones, mvol, prior, mode, mpan = struct.unpack_from(
                "<BBBBB", data, 0x20 + i * 16)[:5]
            self.progs.append({"tones": tones, "mvol": mvol,
                               "mpan": mpan})
        self.vagatrs = []
        for i in range(16 * self.ps):
            o = 0x820 + i * 32
            (prior, mode, vol, pan, center, shift, mn, mx) = \
                struct.unpack_from("<8B", data, o + 0)
            adsr1, adsr2, prog_a, vag = struct.unpack_from("<HHHH", data, o + 16)
            self.vagatrs.append({
                "progA": prog_a, "vag": vag, "vol": vol, "pan": pan,
                "center": center, "shift": shift, "min": mn, "max": mx,
                "adsr1": adsr1, "adsr2": adsr2})
        body = sum(self.size_tab[1:self.vs + 1]) * 8
        assert body == self.fsize - self.vh, "closure law"

    def compact_prog(self, prog):
        n = 0
        for i in range(prog):
            if self.progs[i]["tones"] != 0:
                n += 1
        return n

    def tones_for_note(self, prog, note):
        """SdVoKeyOn's own selection (smf_snd.c:1250-1257): every tone of
        the program whose key range covers the note (the compacted-c
        positional law)."""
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

    def vag_extent(self, vag):
        off = 8 * sum(self.size_tab[0:vag])
        size = 8 * self.size_tab[vag]
        return off, size


def note2pitch(note, cent, sample_note, sample_cent, tbl):
    """Note2Pitch (smf_io.c:29-57) — the gen_audio_table.py:218-229 twin."""
    total_cent = cent + sample_cent
    pitch_steps = (total_cent + 127) if total_cent < 0 else total_cent
    pitch_steps = pitch_steps >> 7
    final_note = note + pitch_steps
    cent_offset = total_cent - (pitch_steps << 7)
    note_diff = final_note - sample_note
    if note_diff >= 0:
        return tbl[note_diff % 12][cent_offset] << (note_diff // 12)
    abs_diff = -note_diff
    return tbl[(12 - (abs_diff % 12)) % 12][cent_offset] >> ((abs_diff + 11) // 12)


def parse_pitch_tbl():
    import re
    t = text_of(os.path.join(DECOMP, "src/bodyprog/libsd/smf_tables.h"))
    m = re.search(r"PitchTbl\[12\]\[128\]\s*=\s*\{(.*?)\n\};", t, re.S)
    vals = [int(v, 0) for v in re.findall(r"0x[0-9A-Fa-f]+|\b\d+\b",
                                          m.group(1))]
    assert len(vals) == 1536
    return [vals[i * 128:(i + 1) * 128] for i in range(12)]


def keyon_volume_gain(bank, prog, atr, voll, volr):
    """The SdUtKeyOnV volume chain (smf_snd.c:1468-1511) — the Python twin
    of sh1_audio.c's sfx_keyon_volume, mono-collapsed."""
    pan = (bank.pan + bank.progs[prog]["mpan"] + atr["pan"]) - 0x80
    pan = max(0, min(0x7F, pan))
    m = (bank.mvol * bank.progs[prog]["mvol"] * atr["vol"]) >> 7
    if pan >= 0x40:
        r = m
        l = ((0x40 - (pan & 0x3F)) * (r * 2)) >> 7
    else:
        l = m
        r = pan
        r = (r * (l * 2)) >> 7
    l = (l * bank.mvol) >> 7
    r = (r * bank.mvol) >> 7
    lv = (l * voll) >> 7
    rv = (r * volr) >> 7
    mono = (lv + rv) >> 1
    mono = max(0, min(0x3FFF, mono))
    return mono


# ------------------------------------------------------------ the fixture
def make_wav44(frames, rate=44100):
    """A stereo 44100 WAV payload — the wav44 form (0.5 s square wave)."""
    data = bytearray()
    for i in range(frames):
        s = 8000 if (i // 220) % 2 == 0 else -8000
        data += struct.pack("<hh", s, s)
    hdr = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 2, rate, rate * 4, 4, 16)
    dt = b"data" + struct.pack("<I", len(data))
    return bytes(hdr + fmt + dt + bytes(data))


def make_glb(obj, bin_bytes):
    j = json.dumps(obj, separators=(",", ":")).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    b = bin_bytes + b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(b)
    out = b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j
    out += struct.pack("<I", len(b)) + b"BIN\0" + b
    return out


def make_room_glb(vab_bytes, xa_id):
    """One triangle (POSITION + TEXCOORD_0 — scene_load's own primitive
    contract) + the SH1X.audio / chara extras."""
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    binb = pos + uv
    wav = make_wav44(22050)          # 0.5 s @ 44100 stereo
    obj = {
        "scene": 0,
        "scenes": [{"nodes": [0], "extras": {
            "SH1X": {
                "audio": {
                    "src": {"vab": "MAP000.VAB"},
                    "bed": [],
                    "events": [{"kind": "xa", "at": 1.0, "sfxId": xa_id}],
                    "vab": {"vabBytes": base64.b64encode(vab_bytes).decode()}
                }
            },
            "chara": {"voices": [{
                "sfxId": xa_id, "sfxEnum": "Sfx_XaAudio53",
                "speaker": "TESTSYNTH",
                "payload": {"wav44": base64.b64encode(wav).decode()}
            }]}
        }}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{
            "attributes": {"POSITION": 0, "TEXCOORD_0": 1}
        }]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3,
             "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 1, "componentType": 5126, "count": 3,
             "type": "VEC2", "min": [0, 0], "max": [1, 1]}
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36},
            {"buffer": 0, "byteOffset": 36, "byteLength": 24}
        ],
        "buffers": [{"byteLength": 60}],
        "asset": {"version": "2.0"}
    }
    return make_glb(obj, binb)


def boot(cwd, glb_name, env_extra, dump, secs=1.0):
    env = dict(os.environ)
    env.update(env_extra)
    # W143: the per-row registration asserts want the VERBOSE tier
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
    print("W134-A9 SFX DISPATCH TEST (the SdVoKeyOn runtime law, live)")
    print("=" * 72)
    fails = 0
    tmp = tempfile.mkdtemp(prefix="w134_sfx_")
    try:
        # ---- 1. THE DECOMP LAW (read LIVE) --------------------------------
        print("== 1. THE DECOMP LAW ==")
        sd = lines_of(os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c"))
        smf = lines_of(os.path.join(DECOMP, "src/bodyprog/libsd/smf_snd.c"))
        fails += gate("Sd_SfxPlay's resolution reads g_Vab_InfoTable "
                      "(sd_call.c:423-425)",
                      "g_Vab_InfoTable[audioIdx].vabProgIdx >> 8" in sd[422]
                      and "g_Vab_InfoTable[audioIdx].noteIdx" in sd[424])
        fails += gate("SdVoKeyOn's all-tones-in-range walk "
                      "(smf_snd.c:1250-1257)",
                      "sd_vag_atr->vag == 0 || sd_vag_atr->min > note" in
                      "".join(smf[1249:1258]))
        fails += gate("SdUtKeyOnV's VAG address law (smf_snd.c:1428-1441)",
                      "0x820" in smf[1427] and "vag_offset" in smf[1438])
        ids = lines_of(os.path.join(DECOMP,
                                    "include/bodyprog/sound/sfx_ids.h"))
        fails += gate("Sfx_Base = 1280 (sfx_ids.h:7)",
                      "Sfx_Base = 1280" in "".join(ids[:8]))
        table = parse_vab_info_table()
        fails += gate("g_Vab_InfoTable parses 420 rows (sd_dat.c:815+)",
                      len(table) == 420, f"{len(table)} rows")

        # ---- 2. THE EMBEDDED TABLE (verbatim against the live decomp) --
        print("== 2. THE EMBEDDED TABLE ==")
        src = text_of(os.path.join(REPO, "src/sh1_audio.c"))
        import re
        em = re.search(r"SH1_VAB_INFO\[420\] = \{(.*?)\n\};", src, re.S)
        rows_c = []
        for rm in re.finditer(
                r"\{\s*(\d+),\s*0x([0-9A-Fa-f]{4}),\s*(\d+),\s*(-?\d+)\s*\}",
                em.group(1)):
            rows_c.append((int(rm.group(1)), int(rm.group(2), 16),
                           int(rm.group(3)), int(rm.group(4))))
        ok_tab = len(rows_c) == 420
        mism = ""
        for i, (tone, typ, prog, note, vmin) in enumerate(table):
            if i >= len(rows_c):
                break
            ct, cpt, cnote, cvmin = rows_c[i]
            if (ct != tone or cpt != (typ << 8) | prog or cnote != note
                    or cvmin != vmin):
                ok_tab = False
                mism = (f"row {i} (id {1280+i}): engine "
                        f"{(tone, (typ<<8)|prog, note, vmin)} vs C "
                        f"{(ct, cpt, cnote, cvmin)}")
                break
        fails += gate("SH1_VAB_INFO == g_Vab_InfoTable verbatim (420 rows)",
                      ok_tab, mism)
        pt = parse_pitch_tbl()
        em2 = re.search(r"SH1_PITCH_TBL\[12\]\[128\] = \{(.*?)\n\};",
                        src, re.S)
        vals_c = [int(v, 0) for v in re.findall(
            r"0x[0-9A-Fa-f]+|\b\d+\b", em2.group(1))]
        fails += gate("SH1_PITCH_TBL == PitchTbl verbatim (1536 entries)",
                      len(vals_c) == 1536 and vals_c ==
                      [v for row in pt for v in row],
                      f"{len(vals_c)} entries")

        # ---- the chosen id: LIVE-resolved from the decomp table --------
        bank = VabBank(open(BANK, "rb").read())
        chosen = None
        for i, (tone, typ, prog, note, vmin) in enumerate(table):
            if typ != 2 or note == 0:
                continue
            ts = bank.tones_for_note(prog, note)
            if ts:
                chosen = (1280 + i, prog, note, vmin, ts)
                break
        fails += gate("a live-resolved Ambient id exists in MAP000.VAB",
                      chosen is not None,
                      f"id {chosen[0]}" if chosen else "none")
        if not chosen:
            raise SystemExit(1)
        cid, cprog, cnote, cvmin, ctones = chosen

        # ---- the expected values (the Python twin of the same law) ----
        tone0, atr0 = ctones[0]
        vag_off, vag_len = bank.vag_extent(atr0["vag"])
        frames0 = (vag_len // 16) * 28
        pitch0 = note2pitch(cnote, 0, atr0["center"], atr0["shift"], pt)
        targetVol = 127 + cvmin
        voll = (targetVol * 127) >> 7
        mono0 = keyon_volume_gain(bank, cprog, atr0, voll, voll)
        gain0 = mono0 / 16383.0
        print(f"   chosen id {cid}: prog {cprog} note {cnote} volMin "
              f"{cvmin} — {len(ctones)} tone(s); tone {tone0}: VAG "
              f"{atr0['vag']} @{vag_off} len {vag_len} -> {frames0} frames, "
              f"pitch 0x{pitch0:X}, gain {gain0:.3f}")

        # ---- the fixture ----------------------------------------------
        print("== 3. THE E2E (the synthetic room GLB) ==")
        # ---- the door id resolution (the slot-0 family) — needs
        # BASE.VAB staged to appear in the fired list
        have_base = os.path.isfile(BASE_SRC)
        door_id = None
        if have_base:
            b = VabBank(open(BASE_SRC, "rb").read())
            for i, (tone, typ, prog, note, vmin) in enumerate(table):
                if typ != 0 or note == 0:
                    continue
                if b.tones_for_note(prog, note):
                    door_id = 1280 + i
                    break
            fails += gate("a live-resolved BaseAudio id exists in "
                          "BASE.VAB", door_id is not None,
                          f"id {door_id}" if door_id else "none")
        glb_bytes = make_room_glb(open(BANK, "rb").read(), 4149)
        glb_path = os.path.join(tmp, "room.glb")
        open(glb_path, "wb").write(glb_bytes)
        # the chara corpus dir (the scan's CWD-relative first probe — the
        # mapevent test's own symlink-farm law): the room GLB itself
        # carries the chara voices block)
        os.makedirs(os.path.join(tmp, "glbs_chara"), exist_ok=True)
        os.symlink(os.path.abspath(glb_path),
                   os.path.join(tmp, "glbs_chara", "room.glb"))
        if have_base:
            os.makedirs(os.path.join(tmp, "input", "SND"), exist_ok=True)
            open(os.path.join(tmp, "input", "SND", "BASE.VAB"), "wb").write(
                open(BASE_SRC, "rb").read())
        # the chosen rejects + the stop families (through the SD_Call
        # twin): a Weapon row (1283), an out-of-domain id (1700), Sfx_Base
        # (1280); the fired ids: the ambient id + 1311 (FootstepConcrete,
        # BaseAudio) + the door id when BASE.VAB is staged; then the stop
        # task 1792 (stops sfxId 1280 — never fired), the last-sfx stop
        # 2816, and the stop-all task 16 (releases everything fired)
        idlist = [str(cid), "1283", "1700", "1280", "1311"]
        if have_base and door_id:
            idlist.append(str(door_id))
        idlist += ["1792", "2816", "16"]
        # W153-A: the task map's OWN rows — the mono/stereo pair, the
        # mute pair (3 then 4: the boot's audio must UNMUTE before the
        # tail), the BGM stop task, the two FALL-THROUGH chains (20/21),
        # the speed-1 fade, the channel-set family's first task, and
        # the XA family's upper edge (5887 — the LAST reachable id, the
        # cat-22 arm) + the two SILENT no-ops (5888/6000 — no default)
        idlist += ["1", "2", "3", "4", "18", "20", "21", "22", "769",
                   "5887", "5888", "6000"]
        env = {"FOGPOC_SFXTEST": ",".join(idlist),
               "FOGPOC_SFXXA": "4149"}
        rc, log = boot(tmp, "room.glb", env, os.path.join(tmp, "out.wav"))
        fails += gate("the boot exits 0", rc == 0, f"rc={rc}")

        def has(pat):
            return pat in log

        fails += gate(f"the ambient id {cid} dispatches (the fires line)",
                      has(f"[sfx] {cid} fires"))
        tl = f"[sfx]   tone {tone0}: VAG {atr0['vag']} @ vh+{vag_off} " \
             f"len {vag_len} -> {frames0} frames"
        fails += gate("the VAG address + length law (the size-table "
                      "prefix sum * 8, smf_snd.c:1428-1441)",
                      has(tl), tl)
        pl = f"pitch 0x{pitch0:X}, gain {gain0:.3f}"
        line0 = next((l for l in log.splitlines()
                      if l.startswith(f"[sfx]   tone {tone0}:")), "")
        fails += gate("Note2Pitch + the full SdUtKeyOnV volume chain "
                      "(the Python twin's own values)",
                      pl in line0, f"{pl} vs '{line0}'")
        fails += gate("the ADSR pair written verbatim from VagAtr "
                      "(smf_snd.c:1443-1446)",
                      f"adsr 0x{atr0['adsr1']:X}/0x{atr0['adsr2']:X}"
                      in line0)

        # ---- the positional form: the 2^-x distance attenuation -------
        # FOGPOC_SFXAT fires the SAME id from distance 10 — the engine's
        # own curve gives 2^-((10-6)/4) = 0.5 EXACTLY (the Pow2Neg table
        # entry 0 shifted by intPart 1, sfx.c:14-24/:41-44)
        rc3, log3 = boot(tmp, "room.glb",
                         {"FOGPOC_SFXAT": f"{cid},10,0,0"},
                         os.path.join(tmp, "out3.wav"))
        lines_at = [l for l in log3.splitlines()
                    if l.startswith(f"[sfx]   tone {tone0}:")]
        adjVol = (255 * ((4096 * 2048) >> 12)) >> 12     # = 127 (Q8)
        sdVol = 255 - adjVol                             # the u8 ~ complement
        tv = 127 + cvmin - ((127 + cvmin) * sdVol) // 255
        vollA = (tv * 127) >> 7
        gainA = keyon_volume_gain(bank, cprog, atr0, vollA, vollA) / 16383.0
        ok_at = (len(lines_at) == 1 and
                 f"gain {gainA:.3f}" in lines_at[0] and
                 gainA < gain0 - 0.01)
        fails += gate("the positional form's 2^-x distance attenuation "
                      "(d=10 -> 0.5 exactly, sfx.c:98-149 + the ~adjVol "
                      "complement :202)", ok_at,
                      f"expected gain {gainA:.3f} < {gain0:.3f}; got "
                      f"'{lines_at[0] if lines_at else 'no line'}'")
        # ---- 4. THE REJECTS -------------------------------------------
        print("== 4. THE REJECTS ==")
        fails += gate("the Weapon slot rejects (the equip-time bank not "
                      "loaded — the engine's failed-task form)",
                      has("[sfx] 1283 REJECT") and
                      "Weapon slot's bank is not loaded" in log)
        fails += gate("the out-of-domain id rejects (the 420-row table's "
                      "own domain)",
                      has("[sfx] 1700 REJECT") and
                      "420-row g_Vab_InfoTable domain" in log)
        fails += gate("Sfx_Base itself is NO_VALUE (sd_call.c:414-417)",
                      has("[sfx] 1280 REJECT") and "NO_VALUE" in log)
        fails += gate("the SFX stop family dispatches (the stop task "
                      "1792 -> the never-fired sfxId 1280 — the loud "
                      "0-voice form, sd_call.c:663-678)",
                      has("[sfx] SFX 1280 stop: 0 voice(s) released"))
        m = re.search(r"\[sfx\] stop-all: (\d+) voice\(s\) released", log)
        fails += gate("the stop-all task 16 releases the fired voices "
                      "(Sd_AllSfxWithRRStop, sd_call.c:690-698)",
                      m is not None and int(m.group(1)) >= 1,
                      m.group(0) if m else "no stop-all line")
        fails += gate("the API surface is exposed in the audio header "
                      "(src/sh1_audio_sfx.h — the primary's sh1_dms.c "
                      "walk wiring point, the W134-A9 contract)",
                      "void sh1_audio_sd_call(int task);" in
                      text_of(os.path.join(REPO, "src/sh1_audio_sfx.h"))
                      and "sh1_audio_sfx.h" in
                      text_of(os.path.join(REPO, "src/sh1_audio.c")))

        # ---- 5. THE SLOT-0 BOOT LAW ------------------------------------
        print("== 5. THE SLOT-0 BOOT LAW (BASE.VAB) ==")
        if have_base:
            fails += gate("BASE.VAB retained (the boot slot-0 law, "
                          "task 160 — game_main.c:36-41)",
                          has("[sfx] BASE.VAB retained"))
            if door_id:
                fails += gate(f"the BaseAudio id {door_id} (the door "
                              "family) fires through the boot slot-0 bank",
                              has(f"[sfx] {door_id} fires") and
                              "base slot 0" in log)
        else:
            print("  (BASE.VAB not staged locally — the slot-0 gate "
                  "SKIPPED; the BaseAudio fallback law covers it)")
            fails += gate("the BaseAudio fallback note prints when "
                          "BASE.VAB is absent (the ripper's cross-type law)",
                          has("[sfx] BASE.VAB not staged"))

        # ---- 6. THE VOICELINE LAW --------------------------------------
        print("== 6. THE VOICELINE LAW (the page-gate XA length) ==")
        fails += gate("the eager speaker pass runs at the ROOM BOOT "
                      "(the A4 root-cause-D freeze family closed)",
                      has("[audio] the eager speaker pass: the ROOM's"))
        fails += gate("the synthetic line registers from the booted GLB's "
                      "own chara extras (the corpus scan)",
                      has("[audio] chara voiceline registered from"))
        ll = "[xa] length query sfxId 4149: 0.500000 s (22050 frames @ " \
             "44100 Hz)"
        fails += gate("sh1_audio_dialogue_xa_length returns the payload's "
                      "own duration (0.5 s)", has(ll), ll)
        # the data-only query: 0 for an unstaged id + the last-sfx stop
        # with nothing fired (the loud no-op form)
        rc2, log2 = boot(tmp, "room.glb",
                         {"FOGPOC_SFXXA": "4664",
                          "FOGPOC_SFXTEST": "2816"},
                         os.path.join(tmp, "out2.wav"))
        fails += gate("a data-only id returns 0.000000 (the page-gate's "
                      "own no-evidence form)",
                      "[xa] length query sfxId 4664: 0.000000" in log2)
        # W150-A: Sd_LastSfxStop = SdUtKeyOffV(23) is the RADIO-STATIC
        # reserved voice (Sfx_RadioStaticLoop 1322; the special-case key-on
        # at sd_call.c:463-469 binds voice 23), not the last fired sfx.
        # With nothing fired the radio-static bind is absent -> the loud
        # 0-voice no-op, and the stop targets 1322 (not g_sfxLastId).
        fails += gate("the last-sfx stop with nothing fired is the radio-"
                      "static 0-voice no-op (Sd_LastSfxStop = SdUtKeyOffV(23), "
                      "sd_call.c:653-656; the bind 1322 at :463-469)",
                      "[sfx] SFX 1322 stop: 0 voice(s) released" in log2)
        fails += gate("the eager pass print precedes the length query "
                      "(the registration happens BEFORE any playback — "
                      "never lazily mid-cutscene)",
                      log.find("the eager speaker pass") <
                      log.find("[xa] length query"))

        # ---- 7. THE TASK MAP (W153-A: the COMPLETE dispatch) ----------
        print("== 7. THE TASK MAP (W153-A: sd_call.c:105-149/194-262) ==")
        sdt = "".join(sd)
        bgm_src = text_of(os.path.join(REPO, "src/sh1_bgm.c"))
        # 7A. THE DECOMP LAW (live) — the category switch + BranchCTRL
        msc = re.search(r"void SD_Call\(u32 task\).*?\n\{(.*?)\n\}",
                        sdt, re.S)
        scall = msc.group(1) if msc else ""
        fails += gate("A1 the category switch is the engine's own "
                      "HIGH-BYTE form (sd_call.c:108)",
                      "switch ((task >> 8) & 0xFF)" in scall)
        fails += gate("A2 case 3/4 -> Sd_SetupBgmMidiChannels "
                      "(the [768,1279] family, :115-119)",
                      re.search(r"case 3:\s*\n\s*case 4:\s*\n\s*"
                                r"Sd_SetupBgmMidiChannels\(task\);", scall)
                      is not None)
        fails += gate("A3 case 16..22 -> Sd_XaAudioPlayTaskAdd "
                      "([4096,5887], the seven arms, :139-148)",
                      re.search(r"case 16:\s*\n\s*case 17:\s*\n\s*"
                                r"case 18:\s*\n\s*case 19:\s*\n\s*"
                                r"case 20:\s*\n\s*case 21:\s*\n\s*"
                                r"case 22:\s*\n\s*"
                                r"Sd_XaAudioPlayTaskAdd\(task\);", scall)
                      is not None)
        fails += gate("A4 NO default arm in SD_Call — > 5887 is the "
                      "SILENT no-op (:148)",
                      "default" not in scall)
        mbc = re.search(r"void SD_BranchCTRL\(u16 task\).*?\n\{(.*?)\n\}",
                        sdt, re.S)
        bc = mbc.group(1) if mbc else ""
        fails += gate("A5 BranchCTRL 1/2 -> Sd_AudioSystemSet "
                      "false/true (:198-204)",
                      re.search(r"case 1:.*?Sd_AudioSystemSet\(false\);", bc,
                                re.S) is not None and
                      re.search(r"case 2:.*?Sd_AudioSystemSet\(true\);", bc,
                                re.S) is not None)
        fails += gate("A6 BranchCTRL 3/4 -> muteGame true/false "
                      "(:242-248)",
                      re.search(r"case 3:\s*\n\s*g_Sd_AudioWork\.muteGame "
                                r"= true;", bc) is not None and
                      re.search(r"case 4:\s*\n\s*g_Sd_AudioWork\.muteGame "
                                r"= false;", bc) is not None)
        fails += gate("A7 BranchCTRL 18 -> Sd_BgmStopTaskAdd (:216-218)",
                      re.search(r"case 18:\s*\n\s*Sd_BgmStopTaskAdd\(\);",
                                bc) is not None)
        fails += gate("A8 the FALL-THROUGH chains verbatim: 21 (WithRR) "
                      "-> 20 (AllSfxStop+LastSfx+BgmStop) -> 19 "
                      "(XaAudioStopTaskAdd) (:220-230)",
                      re.search(r"case 21:\s*\n\s*Sd_AllSfxWithRRStop\(\);"
                                r"\s*\n\s*case 20:\s*\n\s*"
                                r"Sd_AllSfxStop\(\);\s*\n\s*"
                                r"Sd_LastSfxStop\(\);\s*\n\s*"
                                r"Sd_BgmStopTaskAdd\(\);\s*\n\s*"
                                r"case 19:\s*\n\s*"
                                r"Sd_XaAudioStopTaskAdd\(\);\s*\n\s*"
                                r"break;", bc) is not None)
        fails += gate("A9 BranchCTRL 22/23 -> bgmFadeSpeed 1/2 "
                      "(:232-240)",
                      re.search(r"case 22:\s*\n\s*g_Sd_AudioWork\.bgmFadeSpeed"
                                r"\s*=\s*1;", bc) is not None and
                      re.search(r"case 23:\s*\n\s*g_Sd_AudioWork\.bgmFadeSpeed"
                                r"\s*=\s*2;", bc) is not None)
        mas = re.search(r"void Sd_AudioSystemSet\(u8 isStereo\).*?\n\{(.*?)"
                        r"\n\}", sdt, re.S)
        asys = mas.group(1) if mas else ""
        fails += gate("A10 the mono CdMix 79/79 + the stereo "
                      "[Q7(1),0,Q7(1),0] + the volumeSe reset "
                      "(:271-302)",
                      re.search(r"vol\.val0 =\s*\n\s*vol\.val2 = 79;",
                                asys) is not None and
                      re.search(r"vol\.val0 =\s*\n\s*vol\.val2 = "
                                r"Q7_CLAMPED\(1\.0f\);.*?"
                                r"vol\.val1 =\s*\n\s*vol\.val3 = 0;",
                                asys, re.S) is not None and
                      len(re.findall(r"volumeSe\s+= Q7_CLAMPED\(1\.0f\)", asys))
                      == 2)
        fails += gate("A11 Sd_BgmStopTaskAdd: midiChannelsVolTask = "
                      "NO_VALUE + the pool task 8 (:733-737)",
                      "midiChannelsVolTask = NO_VALUE;" in sdt and
                      re.search(r"void Sd_BgmStopTaskAdd.*?\n\{.*?"
                                r"Sd_TaskPoolAdd\(8\);", sdt, re.S)
                      is not None)
        fails += gate("A12 Sd_BgmStop: the -Q7(1/32) ramp to the hard "
                      "stop (:739-755)",
                      "volumeBgmToSet -= Q7(1.0f / 32.0f);" in sdt and
                      re.search(r"if \(gSDVolConfig\.volumeBgmToSet <= "
                                r"Q7\(0\.0f\)\)\s*\{\s*\n\s*"
                                r"gSDVolConfig\.volumeBgmToSet = Q7\(0\.0f\);"
                                r"\s*\n\s*Sd_BgmStopStep\(\);", sdt,
                                re.S) is not None)
        fails += gate("A13 func_80046A70: SdSeqPlay(0,1,0) + the 40/40 "
                      "master reset (:720-731)",
                      "SdSeqPlay(0, 1, 0);" in sdt and
                      re.search(r"gSDVolConfig\.volumeBgm\s*=\s*40;\s*\n\s*"
                                r"gSDVolConfig\.volumeBgmToSet = 40;", sdt)
                      is not None)
        fails += gate("A14 Sd_SetupBgmMidiChannels's guard (the task "
                      "differs from BOTH work values, :711-718)",
                      re.search(r"if \(g_Sd_AudioWork\.midiChannelsVolTaskToSet"
                                r" != task && g_Sd_AudioWork\."
                                r"midiChannelsVolTask != task\)", sdt)
                      is not None)
        # 7B. THE PORT'S SHIPPED FORM
        fails += gate("B1 the dispatch is the engine's own high-byte "
                      "switch + the BranchCTRL route",
                      "switch ((task >> 8) & 0xFF)" in src and
                      "sh1_audio_sd_branch_ctrl(task);" in src)
        mdp = re.search(r"void sh1_audio_sd_call\(int task\)\s*\{(.*?)"
                        r"\n\}", src, re.S)
        disp = mdp.group(1) if mdp else ""
        fails += gate("B2 the XA play family's arm list is case 16..22 "
                      "([4096,5887] ONLY)",
                      "case 16: case 17: case 18: case 19: case 20: "
                      "case 21: case 22:" in disp)
        fails += gate("B3 the [768,1279] family routes to the channel-set "
                      "law",
                      re.search(r"case 3: case 4:.*?"
                                r"sh1_bgm_setup_midi_channels\(task\);",
                                disp, re.S) is not None)
        fails += gate("B4 the > 5887 tail is the documented silent no-op",
                      "silent no-op" in disp)
        mctl = re.search(r"static void sh1_audio_sd_branch_ctrl\(int task\)"
                         r"\s*\{(.*?)\n\}", src, re.S)
        ctl = mctl.group(1) if mctl else ""
        fails += gate("B5 BranchCTRL 1/2 -> the system-set twin "
                      "(mono/stereo)",
                      re.search(r"case 1:.*?sh1_audio_system_set\(0\);", ctl,
                                re.S) is not None and
                      re.search(r"case 2:.*?sh1_audio_system_set\(1\);", ctl,
                                re.S) is not None)
        fails += gate("B6 BranchCTRL 3/4 wire to the existing mute "
                      "surface",
                      re.search(r"case 3:.*?sh1_audio_mute_game\(1\);", ctl,
                                re.S) is not None and
                      re.search(r"case 4:.*?sh1_audio_mute_game\(0\);", ctl,
                                re.S) is not None and
                      "sh1_audio_mute(on);" in src)
        fails += gate("B7 BranchCTRL 18 -> sh1_bgm_stop_task_add",
                      re.search(r"case 18:.*?sh1_bgm_stop_task_add\(\);",
                                ctl, re.S) is not None)
        # W187-B F3: the 21 head is now the WithRR form (stop_all_rr,
        # sd_call.c:220-221); the fall-through 20 keeps the plain form
        fails += gate("B8 the 21 -> 20 -> 19 FALL-THROUGH chains "
                      "(the /* fall through */ comments)",
                      re.search(r"case 21:.*?sh1_audio_sfx_stop_all_rr\(\);.*?"
                                r"/\* fall through \*/.*?case 20:.*?"
                                r"sh1_audio_sfx_stop_all\(\);.*?"
                                r"sh1_audio_sfx_stop_last\(\);.*?"
                                r"sh1_bgm_stop_task_add\(\);.*?"
                                r"/\* fall through \*/.*?case 19:.*?"
                                r"sh1_audio_dialogue_xa_stop\(\);",
                                ctl, re.S) is not None)
        fails += gate("B9 BranchCTRL 22 -> the speed-1 fade twin; 23 the "
                      "W135-A7 law",
                      re.search(r"case 22:.*?sh1_bgm_fade_to_silence_speed1"
                                r"\(\);", ctl, re.S) is not None and
                      re.search(r"case 23:.*?sh1_bgm_fade_to_silence\(\);",
                                ctl, re.S) is not None)
        fails += gate("B10 sh1_bgm_fade_to_silence_speed1: the 0.75/s "
                      "rate + bgmFadeSpeed 1 (the 1/40*30 law)",
                      "void sh1_bgm_fade_to_silence_speed1(void)" in bgm_src
                      and "g_bgmStopRate = 0.75;" in bgm_src and
                      re.search(r"g_bgmSdFadeSpeed = 1;", bgm_src) is not None)
        fails += gate("B11 sh1_bgm_stop_task_add routes to the W2-D "
                      "stop ramp (the task 8 body twin)",
                      re.search(r"void sh1_bgm_stop_task_add\(void\)\s*\{"
                                r".*?sh1_bgm_stop\(\);", bgm_src, re.S)
                      is not None)
        fails += gate("B12 the channel-set law: the verbatim guard + the "
                      "song-start step",
                      "if (g_bgmMidiTaskToSet != task && g_bgmMidiTask != "
                      "task)" in bgm_src and
                      re.search(r"void sh1_bgm_setup_midi_channels\(int task\)"
                                r".*?sh1_bgm_start\(\);", bgm_src, re.S)
                      is not None)
        fails += gate("B13 the system-set twin's matrices: mono "
                      "79/79/79/79, stereo [127,0,127,0], volumeSe 127",
                      "g_sdCdMix[0] = g_sdCdMix[2] = 79;" in src and
                      "g_sdCdMix[1] = g_sdCdMix[3] = 79;" in src and
                      "g_sdCdMix[0] = g_sdCdMix[2] = 127;" in src and
                      "g_sdCdMix[1] = g_sdCdMix[3] = 0;" in src and
                      src.count("g_sdVolumeSe = 127;") == 3)
        fails += gate("B14 the mono-summed surface documented honestly "
                      "(no fake stereo)",
                      "MONO-SUMMED" in src and "NOT fake stereo" in src and
                      "progressive globalVolumeGame ramp" in src)
        # 7C. THE E2E — the rows fire through the dispatch at the boot
        fails += gate("C1 task 1 (mono): the CdMix 79/79/79/79 row + "
                      "the volumeSe reset",
                      has("[audio] SD_Call(1): the audio system set to "
                          "mono") and "CdMix [79,79,79,79], volumeSe 127"
                      in log)
        fails += gate("C2 task 2 (stereo): the [127,0,127,0] matrix",
                      has("[audio] SD_Call(2): the audio system set to "
                          "stereo") and "CdMix [127,0,127,0], volumeSe 127"
                      in log)
        fails += gate("C3 tasks 3/4: muteGame true/false (the pause "
                      "family)",
                      has("SD_Call(3): muteGame = true") and
                      has("SD_Call(4): muteGame = false"))
        fails += gate("C4 task 18: the BGM stop task row",
                      has("[bgm] SD_Call(18): the BGM stop task"))
        n18 = log.count("[bgm] SD_Call(18): the BGM stop task")
        nsa = log.count("stop-all:")          # the PLAIN form (16 + 20 + the 21 fall)
        nrr = log.count("stop-all-rr:")       # the WithRR form (21's head, W187-B F3)
        fails += gate("C5 the fall-through chains: 20 AND 21 each reach "
                      "the 18-row (3 task-18 prints; 21's chain fires BOTH "
                      "all-sfx forms — 3 plain stop-alls (16 + 20 + the "
                      "21 fall) + 1 RR (21's head))",
                      n18 == 3 and nsa == 3 and nrr == 1,
                      f"18-rows {n18}, plain {nsa}, rr {nrr}")
        fails += gate("C6 the channel-set family (769 = 0x300+1): the "
                      "empty-slot form",
                      has("[bgm] SD_Call(769): the MIDI channel set-up task")
                      and "no armed song (the empty-slot form)" in log)
        fails += gate("C7 the XA family's upper edge: 5887 (the LAST "
                      "reachable id, cat 22) fires the data-only reject",
                      has("[audio] dialogue XA sfxId 5887: no payload staged"))
        fails += gate("C8 > 5887 is SILENT (5888/6000 — the no-default "
                      "no-op)",
                      "sfxId 5888" not in log and "sfxId 6000" not in log
                      and "SD_Call(5888" not in log and
                      "SD_Call(6000" not in log)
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
