#!/usr/bin/env python3
"""gen_audio_table.py — build tools/audio_bed_table.json (the W95 audio stack).

The canonical per-room ambient-audio table consumed by tools/ipd2gltf.py
(SH1X.audio emission). Everything in it is either parsed LIVE from the
silent-hill-decomp source (the 1:1 ground truth) or carried from the W95-R5
bed derivation (evidence: download/w95evidence/w95r5_beds/ — every bed row
carries its own verbatim guard + file:line citations).

DECOMP-PARSED (verbatim, re-derived on every run):
  g_AmbienceTaskLoad[40]     song_control.c:38-44   (ambienceIdx -> SD task)
  g_AudioData[127]           sd_dat.c:24 + audio_data.USA.inc
                             (SD VAB task -> disc file + vagDataOffset/size)
  g_Sd_ReverbDepths[36]      sd_dat.c:19-27          (task-170 -> reverb depth)
  g_Vab_InfoTable[420]       sd_dat.c:815            (sfxId-1280 -> tone/prog/
                             note/volumeMin; TYPE_AND_PROG_SFX(type,prog))
  PitchTbl[12][128]          libsd/smf_tables.h:31   (Note2Pitch smf_io.c:27-57)
  the overlay headers        src/maps/mapN_sMM/header.c (.ambienceIdx/.bgmCmd/
                             .bgmEvent, map.h:439-441)

R5-DERIVED (documented evidence, per-entry citations inside the JSON):
  the per-room bed/event classification (PLAYER_IN_MAP_CHUNK guards etc.)

Usage:
  python3 tools/gen_audio_table.py --decomp /path/to/silent-hill-decomp \
      [--beds /path/to/room_beds.json] [--out tools/audio_bed_table.json]

Without --beds the room bed lists are emitted empty (the decomp-static parts
still emit) so the table is never silently stale.
"""

import argparse
import json
import os
import re
import sys

SFX_BASE = 1280  # Sd_SfxPlay: audioIdx = sfxId - Sfx_Base (sd_call.c:419)

TYPE_NAMES = {0: "BaseAudio", 1: "Weapon", 2: "Ambient", 3: "MusicKeys"}


def _read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def parse_ambience_task_load(decomp):
    """song_control.c:38-44 — g_AmbienceTaskLoad[40] (verbatim u16 list)."""
    text = _read(os.path.join(decomp, "src/bodyprog/sound/song_control.c"))
    m = re.search(r"g_AmbienceTaskLoad\[40\]\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        raise RuntimeError("g_AmbienceTaskLoad not found (song_control.c)")
    vals = [int(v, 0) for v in re.findall(r"\b\d+\b", m.group(1))]
    if len(vals) != 40:
        raise RuntimeError(f"g_AmbienceTaskLoad: expected 40 values, got {len(vals)}")
    return vals


def parse_reverb_depths(decomp):
    """sd_dat.c:19-27 — g_Sd_ReverbDepths[36] (u8, indexed task-170)."""
    text = _read(os.path.join(decomp, "src/bodyprog/sound/sd_dat.c"))
    m = re.search(r"g_Sd_ReverbDepths\[36\]\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        raise RuntimeError("g_Sd_ReverbDepths not found (sd_dat.c)")
    vals = [int(v, 0) for v in re.findall(r"\b\d+\b", m.group(1))]
    if len(vals) != 36:
        raise RuntimeError(f"g_Sd_ReverbDepths: expected 36, got {len(vals)}")
    return vals


def parse_audio_data(decomp):
    """g_AudioData[127] rows {typeIdx, vagDataOffset, fileSize, fileOffset}.

    Rows come from include/bodyprog/sound/audio_data.<VERSION>.inc (USA
    default); the name comment precedes each row. Sd_VabLoad maps SD task ->
    g_AudioData[task-160] (sd_call.c:1296).
    """
    inc = os.path.join(decomp, "include/bodyprog/sound/audio_data.USA.inc")
    if not os.path.exists(inc):
        inc = os.path.join(decomp, "include/bodyprog/sound/audio_data.JAP0.inc")
    text = _read(inc)
    rows = []
    # named rows first (AudioType_*), then splice the {0,0,0,0,0} placeholders
    # (audio_data.USA.inc:87/:128 — the unnamed gap rows) by line order.
    for m in re.finditer(
            r"(/\*\s*(?P<name>\S+)?\s*\*/)?\s*\{\s*(?:AudioType_(?P<typ>\w+)"
            r"|(?P<zero>0))\s*,\s*(?P<pad>-?\d+)\s*,"
            r"\s*(?P<voff>\d+)\s*,\s*(?P<size>\d+)\s*,\s*(?P<foff>\d+)\s*,?\s*\}",
            text):
        name = m.group("name")
        typ = m.group("typ") or ""
        # s_AudioItemData (sd_call.h:270-276): {typeIdx s8, pad s8,
        # vagDataOffset u16, fileSize u32, fileOffset s32} — the regex's 4
        # numeric fields are (pad, vagDataOffset, fileSize, fileOffset).
        if typ:
            rows.append({"name": name, "type": typ,
                         "vagDataOffset": int(m.group("voff")),
                         "fileSize": int(m.group("size")),
                         "fileOffset": int(m.group("foff"))})
        else:
            # the unnamed placeholder rows: { 0, 0, 0, 0, 0 } — no file
            rows.append({"name": None, "type": "None",
                         "vagDataOffset": 0, "fileSize": 0, "fileOffset": 0})
    if len(rows) != 127:
        raise RuntimeError(f"g_AudioData: expected 127 rows, got {len(rows)} ({inc})")
    return rows


def parse_vab_info_table(decomp):
    """sd_dat.c:815 — g_Vab_InfoTable[420] rows
    {audioVabIdx, pad, vabProgIdx, noteIdx, volumeMin}.

    vabProgIdx = TYPE_AND_PROG_SFX(type, prog) = (type << 8) | prog
    (sd_call.c:423-424: typeIdx = vabProgIdx >> 8; progIdx = & 0xFF).
    """
    text = _read(os.path.join(decomp, "src/bodyprog/sound/sd_dat.c"))
    m = re.search(r"g_Vab_InfoTable\[420\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise RuntimeError("g_Vab_InfoTable not found (sd_dat.c)")
    body = m.group(1)
    # Strip line comments to avoid picking numbers out of them, then expand
    # TYPE_AND_PROG_SFX(type, prog) = ((type << 8) + prog) (sd_call.h:78-79).
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = body.replace("TYPE_AND_PROG_SFX(", "").replace(")", ",")
    rows = []
    for rm in re.finditer(r"\{([^{}]*)\}", body):
        parts = [p.strip() for p in rm.group(1).split(",")]
        parts = [p for p in parts if p != ""]
        if len(parts) < 5:
            continue
        # { audioVabIdx, pad, TYPE_AND_PROG_SFX(AudioType_X, prog), note, volMin }
        # after the macro expansion the type+prog occupy parts[2:4]; a plain
        # 0 vabProgIdx row collapses to 5 numeric fields.
        if parts[2].startswith("AudioType_"):
            typ = parts[2][len("AudioType_"):]
            prog = int(parts[3])
        else:
            typ = "None"
            prog = 0
        rows.append({"tone": int(parts[0]), "type": typ, "prog": prog,
                     "note": int(parts[-2]), "volumeMin": int(parts[-1])})
    if len(rows) != 420:
        raise RuntimeError(f"g_Vab_InfoTable: expected 420 rows, got {len(rows)}")
    return rows


def parse_pitch_tbl(decomp):
    """libsd/smf_tables.h:31 — PitchTbl[12][128] (u16 semitone/cent table).

    Note2Pitch (smf_io.c:27-57) reads PitchTbl[note_diff % 12][cent_offset]
    with << / >> octave shifts.
    """
    text = _read(os.path.join(decomp, "src/bodyprog/libsd/smf_tables.h"))
    m = re.search(r"PitchTbl\[12\]\[128\]\s*=\s*\{(.*?)\n\};", text, re.S)
    if not m:
        raise RuntimeError("PitchTbl not found (smf_tables.h)")
    vals = [int(v, 0) for v in re.findall(r"0x[0-9A-Fa-f]+|\b\d+\b", m.group(1))]
    if len(vals) != 12 * 128:
        raise RuntimeError(f"PitchTbl: expected 1536 values, got {len(vals)}")
    return [vals[i * 128:(i + 1) * 128] for i in range(12)]


def parse_overlay_headers(decomp):
    """src/maps/mapN_sMM/header.c — .ambienceIdx/.bgmCmd/.bgmEvent
    (map.h:439-441) for every overlay."""
    maps_dir = os.path.join(decomp, "src/maps")
    out = {}
    for ov in sorted(os.listdir(maps_dir)):
        hp = os.path.join(maps_dir, ov, "header.c")
        if not os.path.isfile(hp):
            continue
        text = _read(hp)
        d = {}
        m = re.search(r"\.bgmEvent\s*=\s*(\w+)", text)
        if m:
            d["bgmEvent"] = m.group(1)
        m = re.search(r"\.bgmCmd\s*=\s*(\w+)", text)
        if m:
            d["bgmCmd"] = m.group(1)
        m = re.search(r"\.ambienceIdx\s*=\s*(-?\d+)", text)
        if m:
            d["ambienceIdx"] = int(m.group(1))
        if d:
            out[ov.upper()] = d
    return out


def note2_pitch(note, cent, sample_note, sample_cent, tbl):
    """Verbatim port of Note2Pitch (smf_io.c:27-57)."""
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--beds", default="",
                    help="W95-R5 room_beds.json (the per-room bed derivation)")
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "audio_bed_table.json"))
    args = ap.parse_args(argv)

    task_load = parse_ambience_task_load(args.decomp)
    reverb = parse_reverb_depths(args.decomp)
    audio_data = parse_audio_data(args.decomp)
    vab_info = parse_vab_info_table(args.decomp)
    pitch_tbl = parse_pitch_tbl(args.decomp)
    headers = parse_overlay_headers(args.decomp)

    # The special runtime overrides (song_control.c:157-167 map2_s00 and the
    # warm-boot FIRST.VAB) are recorded verbatim from the decomp by the
    # W95-R1 report; the static header value stays the unbiased default.
    overlays = {}
    for ov, hdr in headers.items():
        idx = hdr.get("ambienceIdx", 0)
        task = task_load[idx] if 0 <= idx < len(task_load) else 0
        row = audio_data[task - 160] if 160 <= task < 160 + len(audio_data) else None
        rev = reverb[task - 170] if 170 <= task < 170 + len(reverb) else None
        overlays[ov] = {
            "ambienceIdx": idx,
            "task": task,
            "vab": row["name"] if row else None,
            "vabType": row["type"] if row else None,
            "vagDataOffset": row["vagDataOffset"] if row else None,
            "vabFileSize": row["fileSize"] if row else None,
            "reverbDepth": rev,
            "bgmCmd": hdr.get("bgmCmd"),
            "bgmEvent": hdr.get("bgmEvent"),
        }

    rooms = {}
    if args.beds:
        beds = json.load(open(args.beds))
        for room, rec in beds.items():
            ov = (rec.get("overlay") or "").upper()
            bed = []
            for b in rec.get("bed", []):
                sfx = b.get("sfxId", 0)
                info = vab_info[sfx - SFX_BASE] if 0 <= sfx - SFX_BASE < 420 else None
                if info is None:
                    raise RuntimeError(f"{room}: sfxId {sfx} out of g_Vab_InfoTable")
                # cross-check R5's tone/prog/note/volumeMin vs the live table
                for k, rk in (("tone", "tone"), ("prog", "prog"),
                              ("note", "note"), ("volumeMin", "volumeMin")):
                    if b.get(rk) is not None and b[rk] != info[k]:
                        raise RuntimeError(
                            f"{room}: sfxId {sfx} {rk} {b[rk]} != live "
                            f"g_Vab_InfoTable {info[k]}")
                bed.append({
                    "sfx": b.get("sfx"), "sfxId": sfx,
                    "tone": info["tone"], "prog": info["prog"],
                    "note": info["note"], "volumeMin": info["volumeMin"],
                    "type": info["type"],
                    "classification": b.get("classification"),
                    "condition": b.get("condition"),
                    "guard": b.get("guard"),
                    "pos": b.get("pos"),
                    "volume": b.get("volume"),
                    "loopEvidence": b.get("loopEvidence"),
                    "citations": b.get("citations", []),
                })
            rooms[room] = {
                "overlay": ov,
                "chunk": rec.get("chunk"),
                "bed": bed,
                "events": [
                    {"sfx": e.get("sfx"), "sfxId": e.get("sfxId"),
                     "citations": e.get("citations", [])}
                    for e in rec.get("events", [])
                ],
            }

    table = {
        "schema": "w95-audio-1",
        "sfxBase": SFX_BASE,
        "pitchTbl": pitch_tbl,
        "overlays": overlays,
        "rooms": rooms,
        "notes": {
            "chain": "room -> overlay header.c .ambienceIdx (map.h:441) -> "
                     "g_AmbienceTaskLoad[40] (song_control.c:38-44) -> SD task "
                     "-> g_AudioData[task-160] (sd_call.c:1296, sd_dat.c:24) -> "
                     "the per-map ambient VAB (SPU VAB id 2)",
            "specialCases": "map2_s00 runtime override song_control.c:157-167 "
                            "(EventFlag_133/181 -> ambienceIdx 11 MAP200.VAB "
                            "else 4 MAP001_2.VAB); warm boot Sd_AmbienceSet(1) "
                            "sys/warm_boot.c:119 -> FIRST.VAB",
            "beds": "the W95-R5 derivation (PLAYER_IN_MAP_CHUNK guards; "
                    "loop evidence = explicit Sd_SfxStop calls in map code)",
            "pitch": "Note2Pitch(note, cent, center, shift) smf_io.c:27-57; "
                     "VAB rate law: sampleRate = 44100 * pitch / 0x1000",
        },
    }
    with open(args.out, "w") as fh:
        json.dump(table, fh, separators=(",", ":"))
    n_bed = sum(len(r["bed"]) for r in rooms.values())
    print(f"wrote {args.out}: {len(overlays)} overlays, {len(rooms)} rooms, "
          f"{n_bed} bed entries")


if __name__ == "__main__":
    sys.exit(main())
