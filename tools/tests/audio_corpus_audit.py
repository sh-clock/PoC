#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audio_corpus_audit.py — W95-C2 the audio corpus standing gate.

Verifies the refreshed GLB corpora (glbs_all / glbs_v33 / glbs /
glbs_anim) against the W95 audio stack:

  1. COVERAGE — every room GLB in the dirs carries
     scenes[0].extras.SH1X.audio, and the block is EMISSION-IDENTICAL to
     the ripper's own _room_audio(room) fresh emission (the same law a
     re-conversion would write). A room absent from
     tools/audio_bed_table.json keeps no block — the documented absence
     (the gate prints every such room; corpus-wide the expectation is
     ZERO — the table covers all 493 rooms).
     glbs_chara is NOT audited: the chara conversions emit the ILM-chara
     extras only (no SH1X — no room context, no ambient bed binding).

  2. BED ROWS — the bed rows match tools/audio_bed_table.json EXACTLY
     (room -> bed sfx/sfxId/tone/prog/note rows, the derived bootPlay +
     weatherDependent verdicts, and every voice's tone selection —
     subsumed by the emission-identity check, which compares the whole
     block field-for-field).

  3. WAV PAYLOADS — for every bed voice of the 52 bed rooms: the base64
     payload decodes, the RIFF parses, fmt is PCM16 mono, the sample
     rate == 44100*pitch/0x1000 recomputed from the voice's OWN pitch
     field, the smpl forward-loop chunk == the voice's loop field, and
     frames == 28*blocks recomputed from the VAB's own size table.
     SAMPLE-DECODE: 5 bed rooms (deterministic seeded pick) are fully
     re-decoded from the VAB through ipd2gltf's own ADPCM primitive
     (_vadpcm_decode_block over the bank's block table — the gate's own
     decode loop, NOT _VabBank.decode_vag) and the PCM data chunk is
     compared byte-for-byte against the embedded WAV.

  4. BIN BYTE-IDENTITY — every GLB's BIN chunk md5 matches the
     pre-refresh manifest (tools/tests/audio_corpus_pre_refresh_md5.json,
     generated at the dc8a892 corpus BEFORE the --audio refresh): the
     audio injection touched ONLY the JSON chunk's SH1X.audio sub-block.

Exits non-zero on ANY failure. Prints the census (rooms / audio blocks /
bed rooms / total WAV bytes).

Usage:
    python3 tools/tests/audio_corpus_audit.py [--snd-root DIR]
        [--dirs DIR ...] [--rooms N]
"""
import argparse
import base64
import importlib.util
import json
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))            # tools/tests
ROOT = os.path.dirname(os.path.dirname(HERE))                # repo root

_spec = importlib.util.spec_from_file_location(
    "ipd2gltf", os.path.join(ROOT, "tools", "ipd2gltf.py"))
ipd2gltf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ipd2gltf)

GLTF_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

# the deterministic sample-decode pick (5 bed rooms, seeded so the gate is
# reproducible run-to-run)
DECODE_SAMPLE = 5
SAMPLE_SEED = 95


def read_glb(path):
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", d[:12])
    if magic != GLTF_MAGIC:
        raise SystemExit(f"{path}: not a GLB")
    off = 12
    js_b = None
    bin_b = b""
    while off < total:
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        off += 8
        if ctype == CHUNK_JSON:
            js_b = d[off:off + clen]
        elif ctype == CHUNK_BIN:
            bin_b = d[off:off + clen]
        off += clen
    return json.loads(js_b.rstrip(b" ")), bin_b


def riff_parse(wav):
    """Parse a RIFF WAVE into {'fmt': {...}, 'data': bytes, 'smpl': ...}."""
    if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise ValueError("not a RIFF/WAVE")
    size = struct.unpack_from("<I", wav, 4)[0]
    if 8 + size > len(wav):
        raise ValueError(f"RIFF size {size} exceeds payload {len(wav)}")
    out = {}
    off = 12
    while off + 8 <= 12 + size:
        cid = wav[off:off + 4]
        clen = struct.unpack_from("<I", wav, off + 4)[0]
        body = wav[off + 8:off + 8 + clen]
        if cid == b"fmt ":
            (afmt, ch, rate, byterate, align, bits) = struct.unpack_from(
                "<HHIIHH", body, 0)
            out["fmt"] = {"format": afmt, "channels": ch, "rate": rate,
                          "byteRate": byterate, "align": align, "bits": bits}
        elif cid == b"data":
            out["data"] = body
        elif cid == b"smpl":
            (manuf, prod, smp, period, midi, smpte_f, smpte_o, nloops) = \
                struct.unpack_from("<8I", body, 0)
            loops = []
            o = 36          # 9 u32 header (manuf..samplerData), then loops
            for _ in range(nloops):
                cid2, typ2, start, end, frac, cnt = struct.unpack_from(
                    "<6I", body, o)
                loops.append({"id": cid2, "type": typ2, "start": start,
                              "end": end, "fraction": frac, "count": cnt})
                o += 24
            out["smpl"] = {"loops": loops}
        off += 8 + clen + (4 - clen % 4) % 4
    if "fmt" not in out or "data" not in out:
        raise ValueError("missing fmt/data chunk")
    return out


def gate_decode_vag(bank, vag_no):
    """The gate's OWN SPU ADPCM decode loop — the same primitive the
    ripper uses (ipd2gltf._vadpcm_decode_block, the swanstation
    spu.cpp:1211-1250 port) driven by an independent block walk over the
    bank's own size table (NOT _VabBank.decode_vag — the wiring here is
    re-derived so a decode_vag regression cannot hide)."""
    if not (1 <= vag_no <= 255):
        raise ValueError(f"vag #{vag_no} out of range")
    off = bank.body_off + 8 * sum(bank.size_tab[0:vag_no])
    size = 8 * bank.size_tab[vag_no]
    samples = []
    s1 = s2 = 0
    for bi in range(size // 16):
        blk = bank.data[off + bi * 16: off + bi * 16 + 16]
        sm, s1, s2 = ipd2gltf._vadpcm_decode_block(blk, s1, s2)
        samples.extend(sm)
    return samples


# W108: the default SND root walks the DEFAULT GAME RIP DIRECTORY
# (/home/z/my-project/sh1_assets — BG/SND/TIM, the mirrors-the-disc layout)
# FIRST, the legacy W95-C2 working dir second: the standing gate runs bare
# on a box that carries the project's rip, exactly like the ripper's own
# --input <rip> auto-discovery (ipd2gltf.py main:10671-10683). An explicit
# --snd-root always overrides both.
_DEFAULT_SND_ROOTS = ("/home/z/my-project/sh1_assets/SND",
                      "/home/z/sndfull")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--snd-root", default="", metavar="DIR",
                    help="the rip's SND dir with the ambient .VAB banks "
                         "(default: the DEFAULT GAME RIP DIRECTORY's SND "
                         "/home/z/my-project/sh1_assets/SND when present, "
                         "else the legacy /home/z/sndfull W95-C2 working "
                         "dir; the 34 ambient banks audio_bed_table's "
                         "overlays reference)")
    ap.add_argument("--dirs", nargs="+",
                    default=["glbs_all", "glbs_v33", "glbs", "glbs_anim"],
                    help="the GLB corpus dirs (repo-root-relative). "
                         "glbs_chara is excluded by design: the chara "
                         "conversions emit the ILM-chara extras only (no "
                         "SH1X — no room context)")
    ap.add_argument("--rooms", type=int, default=DECODE_SAMPLE,
                    help="the sample-decode pick size (default 5)")
    args = ap.parse_args()
    if not args.snd_root:
        args.snd_root = next((d for d in _DEFAULT_SND_ROOTS
                              if os.path.isdir(d)),
                             _DEFAULT_SND_ROOTS[-1])

    if not os.path.isdir(args.snd_root):
        ap.error(f"--snd-root {args.snd_root!r} is not a directory — the "
                 "audio corpus gate needs the ambient VAB banks (the "
                 "refresh tool's --snd-root)")
    import logging
    resolver = ipd2gltf.TextureResolver([os.path.abspath(args.snd_root)],
                                        log=logging.getLogger("audit"))
    resolver.audio_mode = "bed"
    resolver.audio_snd_root = os.path.abspath(args.snd_root)
    resolver._audio_excludes = ()

    table = ipd2gltf._audio_table()
    manifest = json.load(open(os.path.join(
        HERE, "audio_corpus_pre_refresh_md5.json")))["rooms"]

    import hashlib
    fails = []
    census = {"rooms": 0, "audio_blocks": 0, "bed_rooms": 0,
              "bed_rows": 0, "voices": 0, "wav_raw_bytes": 0,
              "wav_b64_chars": 0, "dirs": {}}
    absent = []          # rooms with no table entry (documented absences)
    bed_room_names = set()
    decode_picks = []

    for d in args.dirs:
        files = sorted(f for f in os.listdir(os.path.join(ROOT, d))
                       if f.endswith(".glb"))
        dstat = {"rooms": len(files), "audio": 0, "bed_rooms": 0,
                 "bed_rows": 0, "voices": 0, "wav_bytes": 0}
        for fn in files:
            rel = os.path.join(d, fn)
            js, bin_b = read_glb(os.path.join(ROOT, rel))
            census["rooms"] += 1
            # (4) BIN byte-identity vs the pre-refresh manifest
            m = manifest.get(rel)
            if m is None:
                fails.append(f"{rel}: not in the pre-refresh md5 manifest")
            else:
                bm = hashlib.md5(bin_b).hexdigest()
                if bm != m["bin_md5"]:
                    fails.append(f"{rel}: BIN chunk md5 {bm} != pre-refresh "
                                 f"{m['bin_md5']} — BIN DRIFT (SACRED "
                                 "contract broken)")
            sh1x = js["scenes"][0]["extras"]["SH1X"]
            room = sh1x["room"]
            aud = sh1x.get("audio")
            # (1) coverage + (2) emission identity
            if room not in table["rooms"]:
                if aud is not None:
                    fails.append(f"{rel}: room {room} not in audio_bed_table "
                                 "but carries SH1X.audio")
                absent.append(rel)
                continue
            rep = {}
            fresh = ipd2gltf._room_audio(room, resolver, rep)
            for p in rep.get("problems", []):
                fails.append(f"{rel}: {p}")
            if fresh is None:
                if aud is not None:
                    fails.append(f"{rel}: table emits no audio block but the "
                                 "GLB carries one")
                continue
            if aud is None:
                fails.append(f"{rel}: MISSING SH1X.audio (the table emits a "
                             f"block for {room})")
                continue
            census["audio_blocks"] += 1
            dstat["audio"] += 1
            # W106: the W106 cutscene-audio blocks ride INSIDE the audio
            # dict (audio.cutscenes) — compared separately below against
            # the ripper's own _cutscene_audio output; the room-audio
            # identity check excludes the key.
            cs_blk = aud.get("cutscenes")
            aud_cmp = {k: v for k, v in aud.items() if k != "cutscenes"}
            if json.dumps(aud_cmp, sort_keys=True) != json.dumps(fresh,
                                                                 sort_keys=True):
                fails.append(f"{rel}: SH1X.audio is NOT emission-identical "
                             "to the current _room_audio output")
            # (2b) the cutscene blocks: emission identity vs _cutscene_audio
            cs_fresh = ipd2gltf._cutscene_audio(room, resolver, rep)
            for p in rep.get("problems", []):
                fails.append(f"{rel}: {p}")
            if cs_fresh is None:
                if cs_blk is not None:
                    fails.append(f"{rel}: the table emits no cutscene blocks "
                                 "but the GLB carries audio.cutscenes")
            else:
                if cs_blk is None:
                    fails.append(f"{rel}: MISSING SH1X.audio.cutscenes "
                                 f"(the table emits blocks for {room})")
                elif json.dumps(cs_blk, sort_keys=True) != \
                        json.dumps(cs_fresh, sort_keys=True):
                    fails.append(f"{rel}: audio.cutscenes is NOT emission-"
                                 "identical to the current _cutscene_audio "
                                 "output")
                else:
                    census["cutscene_blocks"] = census.get(
                        "cutscene_blocks", 0) + len(cs_blk)
            # (3) the WAV payloads
            bed = aud.get("bed") or []
            tbed = table["rooms"][room].get("bed") or []
            if len(bed) != len(tbed):
                fails.append(f"{rel}: bed rows {len(bed)} != table {len(tbed)}")
            for i, (row, trow) in enumerate(zip(bed, tbed)):
                for k in ("sfx", "sfxId", "tone", "prog", "note"):
                    if row.get(k) != trow.get(k):
                        fails.append(f"{rel}: bed[{i}].{k} {row.get(k)!r} != "
                                     f"table {trow.get(k)!r}")
                bp, wd = ipd2gltf._audio_boot_play(trow.get("classification"),
                                                   trow.get("condition"))
                if row.get("bootPlay") != bp or \
                        row.get("weatherDependent") != wd:
                    fails.append(f"{rel}: bed[{i}] bootPlay/weatherDependent "
                                 f"{row.get('bootPlay')}/"
                                 f"{row.get('weatherDependent')} != table "
                                 f"derivation {bp}/{wd}")
                voices = row.get("voices") or []
                if not voices and trow:
                    fails.append(f"{rel}: bed[{i}] has NO voices (the VAB "
                                 "payload is missing — a refusal class)")
                for vi, v in enumerate(voices):
                    census["voices"] += 1
                    dstat["voices"] += 1
                    census["wav_b64_chars"] += len(v.get("wav") or "")
                    raw = base64.b64decode(v["wav"]) if v.get("wav") else b""
                    census["wav_raw_bytes"] += len(raw)
                    dstat["wav_bytes"] += len(raw)
                    try:
                        r = riff_parse(raw)
                    except ValueError as e:
                        fails.append(f"{rel}: bed[{i}].voices[{vi}] WAV "
                                     f"parse: {e}")
                        continue
                    f = r["fmt"]
                    if f["format"] != 1 or f["channels"] != 1 or \
                            f["bits"] != 16:
                        fails.append(f"{rel}: bed[{i}].voices[{vi}] fmt not "
                                     f"PCM16 mono: {f}")
                    # the rate law recomputed from the voice's OWN pitch
                    exp_rate = (44100 * v["pitch"] + 0x800) // 0x1000
                    if f["rate"] != v["sampleRate"] or f["rate"] != exp_rate:
                        fails.append(f"{rel}: bed[{i}].voices[{vi}] rate "
                                     f"{f['rate']} != sampleRate "
                                     f"{v['sampleRate']} != law {exp_rate}")
                    if len(r["data"]) != v["frames"] * 2:
                        fails.append(f"{rel}: bed[{i}].voices[{vi}] data "
                                     f"{len(r['data'])}B != frames*2 "
                                     f"{v['frames'] * 2}B")
                    # frames == 28 * blocks (the VAB's own size table)
                    bank = ipd2gltf._vab_for(resolver, aud["src"]["vab"])
                    if bank is not None:
                        blocks = (8 * bank.size_tab[v["vag"]]) // 16
                        if v["frames"] != 28 * blocks:
                            fails.append(f"{rel}: bed[{i}].voices[{vi}] "
                                         f"frames {v['frames']} != 28*"
                                         f"{blocks} (size table)")
                    # the smpl forward loop == the loop field
                    lp = v.get("loop") or {}
                    smpl = r.get("smpl")
                    if lp.get("sustain"):
                        if not smpl or not smpl["loops"]:
                            fails.append(f"{rel}: bed[{i}].voices[{vi}] "
                                         "sustain loop but no smpl chunk")
                        else:
                            sl = smpl["loops"][0]
                            if sl["start"] != lp["start"] or \
                                    sl["end"] != lp["end"]:
                                fails.append(
                                    f"{rel}: bed[{i}].voices[{vi}] smpl loop "
                                    f"({sl['start']},{sl['end']}) != loop "
                                    f"field ({lp['start']},{lp['end']})")
                    elif smpl:
                        fails.append(f"{rel}: bed[{i}].voices[{vi}] smpl "
                                     "chunk on a non-sustain voice")
            if bed:
                census["bed_rooms"] += 1
                census["bed_rows"] += len(bed)
                dstat["bed_rooms"] += 1
                dstat["bed_rows"] += len(bed)
                bed_room_names.add(room)
        census["dirs"][d] = dstat

    # the deterministic sample-decode pick over the distinct bed rooms
    pool = sorted(bed_room_names)
    pick = random.Random(SAMPLE_SEED).sample(
        pool, min(args.rooms, len(pool))) if pool else []
    for room in pick:
        # find the first dir carrying the room (all copies are identical
        # emission; decode one)
        rel = None
        for d in args.dirs:
            p = os.path.join(ROOT, d, room + ".glb")
            if os.path.exists(p):
                rel = os.path.join(d, room + ".glb")
                break
        if rel is None:
            fails.append(f"sample-decode: no GLB for bed room {room}")
            continue
        js, _bin = read_glb(os.path.join(ROOT, rel))
        aud = js["scenes"][0]["extras"]["SH1X"]["audio"]
        bank = ipd2gltf._vab_for(resolver, aud["src"]["vab"])
        if bank is None:
            fails.append(f"sample-decode {rel}: VAB {aud['src']['vab']} "
                         "unresolvable")
            continue
        decoded = 0
        for row in aud["bed"]:
            for v in row.get("voices", []):
                samples = gate_decode_vag(bank, v["vag"])
                raw = base64.b64decode(v["wav"])
                pcm = riff_parse(raw)["data"]
                expect = struct.pack("<%dh" % len(samples), *samples)
                if pcm != expect:
                    fails.append(f"sample-decode {rel}: VAG {v['vag']} PCM "
                                 f"{len(pcm)}B != re-decode {len(expect)}B")
                decoded += 1
        decode_picks.append((rel, decoded))

    # ---- the census ----
    print("=" * 72)
    print("W95-C2 AUDIO CORPUS CENSUS")
    print("=" * 72)
    for d, s in census["dirs"].items():
        print(f"  {d:10s}: {s['rooms']:3d} rooms, {s['audio']:3d} audio "
              f"blocks, {s['bed_rooms']:2d} bed rooms ({s['bed_rows']:2d} "
              f"rows), {s['voices']:2d} voices, WAV {s['wav_bytes']} B")
    print(f"  TOTAL     : {census['rooms']} room GLBs, "
          f"{census['audio_blocks']} audio blocks, "
          f"{census['bed_rooms']} bed-room copies "
          f"({len(bed_room_names)} distinct rooms), "
          f"{census['bed_rows']} bed rows, {census['voices']} voices")
    print(f"  WAV bytes : {census['wav_raw_bytes']} decoded PCM payload "
          f"({census['wav_b64_chars']} base64 chars embedded)")
    if absent:
        print(f"  DOCUMENTED ABSENCES ({len(absent)}): "
              + ", ".join(absent))
    else:
        print("  DOCUMENTED ABSENCES: none — every room GLB carries "
              "SH1X.audio (the 493-room table covers the corpus)")
    print(f"  SAMPLE-DECODE ({len(decode_picks)} rooms, seed {SAMPLE_SEED}): "
          + "; ".join(f"{r} ({n} voices re-decoded PCM byte-identical)"
                      for r, n in decode_picks))
    bed_list = sorted(bed_room_names)
    print(f"  BED ROOMS ({len(bed_list)}): {' '.join(bed_list)}")
    print("=" * 72)

    if fails:
        print(f"FAIL ({len(fails)}):")
        for f in fails[:40]:
            print("  FAIL", f)
        return 1
    print("AUDIO CORPUS AUDIT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
