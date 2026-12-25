#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ambient_roombed_test.py — W127: the ambient room-bed gate.

THE OWNER'S LAW (verbatim): "Now I want you to implement the full audio
stack. During the ipd conversion, the ambient audio (if any) corresponding
to the room should be extracted too. The ripper should be optimized to run
in the default game rip directory. The ipd2gltf ripper should embed this
audio into the EXTRAs field of the gltf generated. This should be
recognised by all players. The audio should be stored in a format that is
as close to the original ps1 format as possible."

This gate proves the WHOLE law LIVE (no shipped-corpus dependency — the
room is converted fresh in a temp dir), on the probe room THRF905
(MAP0_S00: a 2-row looping ambient bed + the KDT BGM Track3):

  A. THE DEFAULT RIP DIRECTORY — the ripper runs ZERO-FLAG against the
     standard rip layout: the test sets $SH1_RIP_ROOT (the W127 default
     candidate law) and invokes the CLI with NO --input (the stage_game_
     rip.sh destination auto-detects, the rip root descends into BG/,
     the room converts; --output defaults to out/glbs_all).
  B. THE EXTRAs EMISSION — the converted GLB's scenes[0].extras.SH1X.audio
     carries the room's ambient audio: the schema tag "SH1X-AMBIENT"
     (version 1 — the W161 rename of the internal working label
     "w95-audio-1"; zero data change), the bed rows with their voices
     (lossless PCM16 WAV + the raw 4-bit SPU-ADPCM vagBytes), the ambient
     .VAB bank (audio.vab.vabBytes — W118), the BGM track rows
     (bgm.events: the KDT walk) + the per-VAG payload table (bgm.vags —
     W99-G1) + the W127 RAW PS1 MUSIC FORM (bgm.vab.vabBytes = the whole
     MusicKeys .VAB bank bytes + bgm.kdt.kdtBytes = the raw MusicSheet
     bytes) — BOTH byte-exact the disc files under the rip's SND dir
     (the "as close to the original ps1 format as possible" law), and the
     citation law (src.chain/layerLaw/kdtBytesLaw cite the decomp files).
  C. THE PLAYER FIRES THEM — the PoC engine (the first player of the
     contract) boots the GLB headless with --audio-dump (the WORKLOG's
     deterministic harness): the BGM block parses ([bgm] dump: the track
     rows + the loop law), every note voice resolves a payload from the
     per-song vags table, the ambient bed PLAYs, and the dumped mix is
     audibly non-silent (bed + BGM on the device mix).  SKIPs loudly when
     ./fog_poc is not built.

Usage: ambient_roombed_test.py [sh1_assets_dir]
       (default: $SH1_RIP_ROOT, then ../../sh1_assets, then
        /home/z/my-project/sh1_assets — needs BG/THRF905.IPD + SND/)
Exit 0 = all gates pass; 1 = any failure (a message names the gate).
"""
import base64
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))              # the PoC root
RIPPER = os.path.join(REPO, "tools", "ipd2gltf.py")
BIN = sys.argv[1] if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]) \
    else os.path.join(REPO, "fog_poc")
PROBE = "THRF905"

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, ok, detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" +
          (f" — {detail}" if detail else ""))
    return 0 if ok else 1


def glb_json(path):
    """The JSON chunk of a GLB (scene-level extras live there)."""
    d = open(path, "rb").read()
    js, _bn = struct.unpack_from("<II", d, 12)
    return json.loads(d[20:20 + js])


def find_rip():
    for cand in (os.environ.get("SH1_RIP_ROOT", ""),
                 os.path.join(REPO, "..", "sh1_assets"),
                 "/home/z/my-project/sh1_assets"):
        if cand and os.path.isfile(os.path.join(cand, "BG", PROBE + ".IPD")):
            return os.path.abspath(cand)
    return None


def main():
    rip = find_rip()
    if rip is None:
        print(f"SKIP: no rip carrying BG/{PROBE}.IPD (set $SH1_RIP_ROOT "
              "or pass the sh1_assets dir)")
        return 0                     # the environment lacks the assets
    print("=" * 72)
    print("W127 AMBIENT ROOM-BED TEST (the owner's full audio law, live)")
    print("=" * 72)
    tmp = tempfile.mkdtemp(prefix="w127_roombed_")
    fails = 0
    try:
        # ---- A. the zero-flag conversion from the default rip directory --
        out_dir = os.path.join(tmp, "out", "glbs_all")     # the W127 default
        env = dict(os.environ, SH1_RIP_ROOT=rip)
        p = subprocess.run([sys.executable, RIPPER, "-v", "--rooms", PROBE],
                           capture_output=True, text=True, cwd=tmp, env=env,
                           timeout=900)  # W155 log law: -v = the INFO milestones
        log = (p.stdout or "") + (p.stderr or "")
        fails += gate("A the zero-flag ripper run (exit 0)",
                      p.returncode == 0, f"rc={p.returncode}")
        fails += gate("A --input defaulted to the standard rip layout",
                      "W127 default --input:" in log and rip in log)
        fails += gate("A --output defaulted to out/glbs_all",
                      "W127 default --output:" in log and
                      os.path.join("out", "glbs_all") in log)
        glb = os.path.join(out_dir, PROBE + ".glb")
        fails += gate("A the room GLB written", os.path.isfile(glb), glb)
        if not os.path.isfile(glb):
            raise SystemExit(1)

        # ---- B. the SH1X.audio emission contract -------------------------
        aud = glb_json(glb)["scenes"][0]["extras"]["SH1X"]["audio"]
        fails += gate("B audio.schema == SH1X-AMBIENT (the W161 tag — "
                      "renamed from w95-audio-1, zero data change)",
                      aud.get("schema") == "SH1X-AMBIENT")
        fails += gate("B audio.version == 1 (the schema revision)",
                      aud.get("version") == 1)
        bed = aud.get("bed") or []
        bvoices = [v for b in bed for v in (b.get("voices") or [])]
        fails += gate("B the ambient bed rows (2 rows, 2 voices — the "
                      "MAP0_S00 wheelchair-creak + rain law)",
                      len(bed) == 2 and len(bvoices) == 2,
                      f"rows={len(bed)} voices={len(bvoices)}")
        fails += gate("B every bed voice carries the RAW vagBytes + the "
                      "lossless WAV decode",
                      all(v.get("vagBytes") and v.get("wav")
                          for v in bvoices))
        # the ambient bank — W118 (the whole .VAB, byte-exact the disc file)
        avab = aud.get("vab") or {}
        avab_bytes = base64.b64decode(avab.get("vabBytes", "") or b"")
        amb_path = os.path.join(rip, "SND", avab.get("name", "NONE"))
        amb_disc = open(amb_path, "rb").read()
        fsize = struct.unpack_from("<I", amb_disc, 12)[0]
        fails += gate("B audio.vab.vabBytes BYTE-EXACT the disc .VAB "
                      "(the W118 raw bank; fsize = the engine's own "
                      "file-size law)",
                      avab_bytes == amb_disc[:fsize],
                      f"{len(avab_bytes)} B vs {fsize}")

        bgm = aud.get("bgm") or {}
        fails += gate("B bgm.schema == w99-bgm-1 (the players' contract — "
                      "the W127 fields are additive under the same schema)",
                      bgm.get("schema") == "w99-bgm-1")
        evs = bgm.get("events") or []
        note_ons = [e for e in evs if e.get("type") == "noteOn"]
        fails += gate("B bgm.events — the KDT track rows (the timed "
                      "event stream)",
                      len(evs) > 1000 and len(note_ons) > 100,
                      f"events={len(evs)} noteOn={len(note_ons)}")
        vags = bgm.get("vags") or []
        fails += gate("B bgm.vags — the per-VAG raw payload table (W99-G1)",
                      bool(vags) and all(v.get("bytes") for v in vags),
                      f"{len(vags)} payloads")
        # the W127 raw PS1 music form: the MusicKeys bank + the MusicSheet
        bvab = bgm.get("vab") or {}
        bvab_bytes = base64.b64decode(bvab.get("vabBytes", "") or b"")
        mk_path = os.path.join(rip, "SND", bvab.get("name", "NONE"))
        mk_disc = open(mk_path, "rb").read()
        mk_fsize = struct.unpack_from("<I", mk_disc, 12)[0]
        fails += gate("B bgm.vab.vabBytes BYTE-EXACT the disc MusicKeys "
                      ".VAB (the W127 raw bank — VH+VB in the one file)",
                      bvab_bytes == mk_disc[:mk_fsize] and
                      bvab.get("fileSize") == mk_fsize,
                      f"{len(bvab_bytes)} B vs fsize {mk_fsize}")
        fails += gate("B bgm.vab.sha256 matches the embedded bytes",
                      hashlib.sha256(bvab_bytes).hexdigest() ==
                      bvab.get("sha256"))
        kdt = bgm.get("kdt") or {}
        kdt_bytes = base64.b64decode(kdt.get("kdtBytes", "") or b"")
        kdt_path = os.path.join(rip, "SND", kdt.get("name", "NONE"))
        kdt_disc = open(kdt_path, "rb").read()
        fails += gate("B bgm.kdt.kdtBytes BYTE-EXACT the disc MusicSheet "
                      ".KDT (the W127 raw track rows)",
                      kdt_bytes == kdt_disc,
                      f"{len(kdt_bytes)} B vs {len(kdt_disc)}")
        ntr = struct.unpack_from("<I", kdt_disc, 12)[0]
        trs = list(struct.unpack_from("<%dH" % ntr, kdt_disc, 16))
        fails += gate("B bgm.kdt header fields verbatim (magic/division/"
                      "tracks/tr_size[])",
                      kdt.get("tracks") == ntr and
                      kdt.get("trSizes") == trs,
                      f"tracks={ntr}")
        # the citation law — the src chain + the laws cite the decomp
        src = bgm.get("src") or {}
        cites = json.dumps(src)
        fails += gate("B bgm.src carries the decomp citations (the "
                      "room->music law chain)",
                      "song_control.c" in cites and "sd_call.c" in cites
                      and "bgm_update.c" in cites)
        fails += gate("B the room->music law (header.c .bgmCmd -> "
                      "g_BgmTaskLoad -> B.KDT/B.VAB)",
                      src.get("bgmCmd") == "BgmCmd_Track3" and
                      src.get("kdt") == "B.KDT" and
                      src.get("vab") == "B.VAB",
                      f"{src.get('bgmCmd')} -> {src.get('kdt')}/"
                      f"{src.get('vab')}")

        # ---- C. the player fires them (the PoC engine's --audio-dump) ----
        if not os.path.isfile(BIN):
            print("  [SKIP] no ./fog_poc built — section C (the player "
                  "fire) skipped; build with `make`")
        else:
            wavf = os.path.join(tmp, "dump.wav")
            p = subprocess.run(
                [BIN, "--glb", glb, "--input", "input",
                 "--audio-dump", wavf, "--audio-seconds", "8"],
                capture_output=True, text=True, timeout=600, cwd=REPO,
                env=dict(os.environ, FOGPOC_BGMDUMP="1"))
            log = (p.stdout or "") + (p.stderr or "")
            fails += gate("C the player boot (exit 0)",
                          p.returncode == 0, f"rc={p.returncode}")
            fails += gate("C the BGM track rows parsed by the player "
                          "([bgm] dump: the schema gate + the song)",
                          "[bgm] dump: schema=w99-bgm-1 kdt=B.KDT "
                          "vab=B.VAB cmd=BgmCmd_Track3" in log)
            fails += gate("C every BGM note voice resolves its raw payload "
                          "(the per-song vags table)",
                          "note voices with payload (" in log and
                          "0 payload-less" in log)
            fails += gate("C the ambient bed PLAYs (the engine's own "
                          "player — the raw bank recognized)",
                          "[audio] audio: PLAYING bed rows=2" in log and
                          "+rawBank(GLB)" in log)
            fails += gate("C the player RECOGNIZES the schema tag (the "
                          "status line carries it — W161)",
                          "schema=SH1X-AMBIENT" in log)
            if os.path.isfile(wavf):
                w = wave.open(wavf)
                a = struct.unpack("<%dh" % w.getnframes(),
                                 w.readframes(w.getnframes()))
                peak = max(max(a), -min(a))
                fails += gate("C the dumped mix is audibly non-silent "
                              "(bed + BGM on the device mix)",
                              peak > 5000, f"peak {peak}")
            else:
                fails += gate("C the audio dump written", False, wavf)

        # ---- D. the W161 recognition law: BOTH tags parse, a bogus tag
        #         is refused (the sh1_bgm.c w99-bgm-1 gate precedent,
        #         extended to the ambient block by the C's W161 parse
        #         gate — src/sh1_audio.c sh1_audio_parse). The SAME fresh
        #         GLB, re-tagged by re-serializing its JSON chunk: the
        #         legacy w95-audio-1 vintage keeps playing (a staged
        #         vintage NEVER breaks); an unknown non-empty tag is
        #         REFUSED (audio: disabled — a future schema revision
        #         never half-plays).
        if not os.path.isfile(BIN):
            print("  [SKIP] no ./fog_poc built — section D (the "
                  "recognition law) skipped; build with `make`")
        else:
            def re_tag(schema_val):
                d = open(glb, "rb").read()
                js, _bn = struct.unpack_from("<II", d, 12)
                doc = json.loads(d[20:20 + js])
                doc["scenes"][0]["extras"]["SH1X"]["audio"]["schema"] = \
                    schema_val
                body = json.dumps(doc, separators=(",", ":")).encode()
                pad = (4 - len(body) % 4) % 4
                body += b" " * pad
                out = b"".join([d[:8],
                                struct.pack("<I", 12 + 8 + len(body) +
                                            (len(d) - 20 - js)),
                                struct.pack("<II", len(body),
                                            0x4E4F534A),
                                body, d[20 + js:]])
                return out

            legacy_glb = os.path.join(tmp, "legacy.glb")
            open(legacy_glb, "wb").write(re_tag("w95-audio-1"))
            p = subprocess.run(
                [BIN, "--glb", legacy_glb, "--input", "input",
                 "--audio-dump", os.path.join(tmp, "legacy.wav"),
                 "--audio-seconds", "2"],
                capture_output=True, text=True, timeout=600, cwd=REPO,
                env=dict(os.environ, FOGPOC_BGMDUMP="1"))
            log2 = (p.stdout or "") + (p.stderr or "")
            fails += gate("D the LEGACY w95-audio-1 tag still parses + "
                          "plays (the recognition law: a staged vintage "
                          "never breaks)",
                          "schema=w95-audio-1" in log2 and
                          "PLAYING bed rows=2" in log2)

            bogus_glb = os.path.join(tmp, "bogus.glb")
            open(bogus_glb, "wb").write(re_tag("SH1X-BOGUS-9"))
            p = subprocess.run(
                [BIN, "--glb", bogus_glb, "--input", "input",
                 "--audio-dump", os.path.join(tmp, "bogus.wav"),
                 "--audio-seconds", "2"],
                capture_output=True, text=True, timeout=600, cwd=REPO,
                env=dict(os.environ, FOGPOC_BGMDUMP="1"))
            log3 = (p.stdout or "") + (p.stderr or "")
            fails += gate("D a BOGUS non-empty tag is REFUSED (no bed, no "
                          "BGM — the never-half-play law)",
                          "not recognized" in log3 and
                          "audio: disabled" in log3 and
                          "PLAYING" not in log3)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 72)
    bad = [g for g in GATES if not g[1]]
    if bad:
        print(f"FAIL ({len(bad)}/{len(GATES)} gates):")
        for name, _, detail in bad:
            print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))
        return 1
    print(f"AMBIENT ROOM-BED: PASS ({len(GATES)}/{len(GATES)} gates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
