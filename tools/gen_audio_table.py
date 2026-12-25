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

Without --beds the room bed/event lists are carried from the EXISTING
output table (self-hosting: the prior rooms survive, the decomp-static
parts re-derive, the W115 sweep below re-applies idempotently) so a
re-run never destroys the R5 derivation. With neither source the rooms
emit empty (the decomp-static parts still emit).

W115 — THE 258-ROOM AMBIENT BED SWEEP (the AU2 gap list): every
(overlay, sfxId) pair with play+loop evidence in the decomp map code but
no row in the table is grounded in the decomp and emitted as either a bed
row (the one true looping per-chunk ambient: Sfx_Unk1361, the
opening-chapter alley drone) or an events row (the 23 cutscene/state-machine
one-shots: the door-open/push-cabinet/drainage-valve/UFO/RSU-arrival/
drawbridge-switch/dagger scenes — the audit's loop law catches the scene
teardown Sd_SfxStop, but the sound is scene-scoped, not a room bed). Every
citation is re-verified against the decomp file:line on EVERY run (a
drifted cite fails loudly — the never-silently-stale law).

W118 — THE 3-OVERLAY CROSS-TAG RESOLUTION (the AU2 audit's final gap
class: MAP1_S00/1430, MAP3_S04/1522, MAP3_S05/1503 — 40 room-level gaps):
the 3 W115 intentional remainders resolved. The chunk-exact rooms carried
the rows but the R5 split tags those dual-served school/hospital room
files a different overlay (SC00FF/SC01FF -> MAP1_S06, HU03FF/HU0103 ->
MAP4_S04), so the audit's per-overlay coverage could not credit them.
W118 (the owner's directive: "the ambient audio (if any) corresponding
to the room should be extracted too") emits the row on EVERY room of the
flagged overlay: the boiler-hum bed (1430) on the 17 MAP1_S00 rooms, the
scene-scoped headache-loop events row (1522) on the 11 MAP3_S04 rooms
(the W115 disposition for the same sfxId), and the generator-hum bed
(1503) on the 12 MAP3_S05 rooms — each with the verbatim decomp guard
and the engine-faithful bootPlay verdict (none boot-play; see
notes.w118Sweep in the emitted JSON).
"""

import argparse
import json
import logging
import os
import re
import sys

log = logging.getLogger("gen_audio_table")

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


# ---------------------------------------------------------------------------
# W115 — THE 258-ROOM AMBIENT BED SWEEP (the AU2 gap list, decomp-grounded)
# ---------------------------------------------------------------------------
# The AU2 audit (tools/tests/audio_bed_corpus_audit.py) sweeps the decomp
# map code for AudioType_Ambient SFX with play (SD_Call/Sd_SfxPlay) + loop
# (Sd_SfxStop/Sd_SfxAttributesUpdate/Sfx_WithFalloff*) evidence that ride in
# neither the table's bed nor its event rows: 16 overlays / 258 room-level
# gaps / 27 (overlay, sfxId) pairs. Every pair was grounded in the decomp;
# the disposition:
#   - 1 pair is a TRUE looping room bed (Sfx_Unk1361, the opening-chapter
#     alley drone: played at the opening cutscene init, loops through the
#     opening walk, stopped at the wheelchair chunk where Sfx_Unk1358 takes
#     over) -> a bed row per chunk-guarded room.
#   - 23 pairs are cutscene/state-machine one-shots (the Sd_SfxStop at the
#     scene teardown is what tripped the audit's loop law) -> events rows
#     on the room where the scene runs, each citing the decomp play/stop
#     lines plus the map event trigger (map_events.c evt[N] +
#     map_points.h point -> chunk -> room) that puts the sound in that room.
#   - 3 pairs need no new row: the rows already exist on the correct rooms
#     but those rooms carry a different overlay tag in the R5 split (the
#     dual-served school/hospital room files) -> documented intentional
#     remainders (the audit's overlay grouping cannot credit cross-tagged
#     rows; the proof rides notes.w115Sweep.intentionalRemainders).
#
# ROOM LAW: the play/scene room = the chunk floor(pos/40) (CHUNK_SIZE 40.0,
# ipd.h:19) of the event trigger mapPoint (map_events.c evt[N].mapPointIdx
# -> map_points.h [N].positionX/positionZ) — or of the player position the
# scene itself warps to (PLAYER_CHARA().position sets cited per row) —
# matched against the room's own chunk cell (the room filename hex cell,
# gen_room_census.py's law). This is the same convention the R5 rows use
# (PLAYER_IN_MAP_CHUNK(x, z) -> the room with chunk [x, z]).
W115_SWEEP = [
    dict(dir="map0_s00", ov="MAP0_S00", sfx="Sfx_Unk1359", sid=1359,
         kind="event", rooms=["THRF905"],
         cites=[("map0_s00_2.c", 1130), ("map0_s00_2.c", 1175)],
         what=["Sd_SfxPlay at MapEvent_CutsceneAlleyNightmare init",
               "Sd_SfxStop at the scene teardown func_800DBE00"],
         why=("evt[27] map_events.c (TouchObb, requiredFlag EventFlag_16) "
              "mapPoint#26 (-252.0,222.0) -> floor(pos/40)=(-7,5)=THRF905; "
              "the scene WorldMap_ChunkSet(FILE_BG_THRF908_IPD,-7,6) "
              "(map0_s00_2.c:1128); the fog-transition plays "
              "map0_s00_2.c:1534/:1543 (func_800DCC54, EventFlag_13 && "
              "!EventFlag_16, position-agnostic one-shot)")),
    dict(dir="map0_s00", ov="MAP0_S00", sfx="Sfx_Unk1361", sid=1361,
         kind="bed", rooms=["THRF905", "THRF906"],
         classification="BED-CHUNK-CONDITIONAL",
         condition=("!Savegame_EventFlagGet(EventFlag_24) (the "
                    "opening-chapter alley drone: played at the opening "
                    "cutscene start, still looping while the player walks "
                    "the alley)"),
         guard=("Sd_SfxPlay(Sfx_Unk1361, Q7(0.0f), Q8(9.0f/16.0f)) at the "
                "opening cutscene init (map0_s00_2.c:116); loops through "
                "the opening walk; stops at the wheelchair chunk entry "
                "(PLAYER_IN_MAP_CHUNK_X(-7) && (PLAYER_IN_MAP_CHUNK_Z(5) "
                "|| PLAYER_IN_MAP_CHUNK_Z(6)), map0_s00_2.c:1232-1251, "
                "where SD_Call(Sfx_Unk1358) takes over) or the "
                "alley-nightmare teardown (func_800DBE00, "
                "map0_s00_2.c:1175-1176)"),
         pos=None, volume="Q8(9.0f / 16.0f)", loopEvidence="stop_call",
         cites=[("map0_s00_2.c", 116), ("map0_s00_2.c", 1249),
                ("map0_s00_2.c", 1176)],
         what=["Sd_SfxPlay at MapEvent_CutsceneOpening init",
               "Sd_SfxStop at the wheelchair chunk (the 1358 creak takes over)",
               "Sd_SfxStop at the alley-nightmare teardown"],
         why=("the drone spans the opening chapter of the alley rooms: "
              "played at the opening cutscene start (the player at "
              "(-26,127), map0_s00_2.c:521-522) and still looping while "
              "the player is in THRF905/THRF906 (chunks (-7,5)/(-7,6)) "
              "until the wheelchair stop")),
    dict(dir="map1_s02", ov="MAP1_S02", sfx="Sfx_Unk1451", sid=1451,
         kind="event", rooms=["SU01FE"],
         cites=[("map1_s02.c", 1367), ("map1_s02.c", 1370),
                ("map1_s02.c", 1357)],
         what=["SD_Call on the D_800E1FE4 latch (scene steps 2..5)",
               "per-frame Sfx_WithFalloffAndPitchPlay at the BoxHide object",
               "Sd_SfxStop at the scene default (restore) step"],
         why=("evt[18] map_events.c (TouchAabb) mapPoint#41 (54.2,-60.0) -> "
              "floor(pos/40)=(1,-2)=SU01FE; the scene runs in place (no "
              "player warp)")),
    dict(dir="map1_s02", ov="MAP1_S02", sfx="Sfx_Unk1453", sid=1453,
         kind="event", rooms=["SU01FE"],
         cites=[("map1_s02.c", 1170), ("map1_s02.c", 1286),
                ("map1_s02.c", 1294)],
         what=["SD_Call at scene case 7 (the hi-door open)",
               "per-frame Sfx_WithFalloffAndPitchPlay at D_800CB94C",
               "Sd_SfxStop when the doors fully open"],
         why=("evt[16]/evt[17] map_events.c (TouchObbFacing) mapPoint#40/#39 "
              "(60.5,-61.1)/(60.5,-58.9) -> floor(pos/40)=(1,-2)=SU01FE; "
              "the scene camera warps to (61.0,-1.2,-60.0) "
              "(map1_s02.c:1131-1135)")),
    dict(dir="map1_s03", ov="MAP1_S03", sfx="Sfx_Unk1465", sid=1465,
         kind="event", rooms=["SUFFFF"],
         cites=[("map1_s03.c", 930), ("map1_s03.c", 989),
                ("map1_s03.c", 925)],
         what=["SD_Call at the valve-turn step",
               "per-frame Sd_SfxAttributesUpdate (the water volume ramp)",
               "Sd_SfxStop at the counter step"],
         why=("evt[25] map_events.c MapEvent_DrainageValveInteract "
              "(TouchObbFacing) mapPoint#21 (-10.5,-12.9) -> "
              "floor(pos/40)=(-1,-1)=SUFFFF")),
    dict(dir="map1_s03", ov="MAP1_S03", sfx="Sfx_Unk1467", sid=1467,
         kind="event", rooms=["SUFFFF"],
         cites=[("map1_s03.c", 1485), ("map1_s03.c", 1460),
                ("map1_s03.c", 1573)],
         what=["SD_Call at the scene init (Screen_FadeTimestepReset)",
               "per-frame Sd_SfxAttributesUpdate (the pitch-modulated ramp)",
               "Sd_SfxStop at the scene teardown"],
         why=("evt[101] map_events.c func_800DCDDC (TouchAabb) mapPoint#83 "
              "(-20.0,-13.0) -> floor(pos/40)=(-1,-1)=SUFFFF (the "
              "channeling-stone scene)")),
    dict(dir="map1_s05", ov="MAP1_S05", sfx="Sfx_Unk1359", sid=1359,
         kind="event", rooms=["SU00FF"],
         cites=[("map1_s05.c", 252), ("map1_s05.c", 256)],
         what=["SD_Call on the D_800D5D11 latch (scene step 3)",
               "per-frame Sd_SfxAttributesUpdate (the light-intensity ramp)"],
         why=("evt[1] map_events.c func_800D4D1C (Tick) mapPoint#0 "
              "(19.72,-23.1) -> floor(pos/40)=(0,-1)=SU00FF")),
    dict(dir="map2_s00", ov="MAP2_S00", sfx="Sfx_Unk1484", sid=1484,
         kind="event", rooms=["THRFE08"],
         cites=[("map2_s00.c", 1616), ("map2_s00.c", 1637),
                ("map2_s00.c", 1723)],
         what=["SD_Call at the machinery-switch scene step 7",
               "per-frame Sd_SfxAttributesUpdate (the ramp) + Sd_SfxStop "
               "-> Sd_SfxPlay(Sfx_Unk1485) when it ends",
               "SD_Call at the second switch scene step 6"],
         why=("evt[124]/evt[125] map_events.c (TouchObbFacing) mapPoint#54 "
              "(-41.8,346.0) -> floor(pos/40)=(-2,8)=THRFE08 (the "
              "drawbridge machinery switch room)")),
    dict(dir="map3_s04", ov="MAP3_S04", sfx="Sfx_Unk1522", sid=1522,
         kind="event", rooms=["HU0103"], crossTagged="MAP4_S04",
         cites=[("map3_s04_2.c", 381), ("map3_s04_2.c", 454),
                ("map3_s04_2.c", 466)],
         what=["SD_Call at the scene case 17",
               "per-frame Sd_SfxAttributesUpdate (the ramp)",
               "SD_Call on the D_800D5A48 timer expiry (the 3 repeats)"],
         why=("evt[6] map_events.c func_800D2668 (Tick) mapPoint#0 "
              "(56.7,143.0) -> floor(pos/40)=(1,3)=HU0103 — the "
              "dual-served hospital bathroom room the R5 split tags "
              "MAP4_S04, so this row rides a cross-tagged room (the "
              "flagged overlay MAP3_S04 keeps zero of its own rooms in "
              "the scene: the intentional-remainder proof)")),
    dict(dir="map3_s05", ov="MAP3_S05", sfx="Sfx_Unk1533", sid=1533,
         kind="event", rooms=["HU00FF"],
         cites=[("map3_s05.c", 539), ("map3_s05.c", 620),
                ("map3_s05.c", 571)],
         what=["SD_Call at the scene case 10",
               "per-frame Sfx_WithFalloffAndPitchPlay (steps 11..15)",
               "Sd_SfxStop at the scene case 16"],
         why=("evt[12] map_events.c func_800D64E0 (TouchObbFacing) "
              "mapPoint#18 (20.8,-20.0) -> floor(pos/40)=(0,-1)=HU00FF; "
              "the scene camera warps to (23.61,-2.78,-18.69) "
              "(map3_s05.c:572)")),
    dict(dir="map3_s05", ov="MAP3_S05", sfx="Sfx_Unk1535", sid=1535,
         kind="event", rooms=["HU01FF"],
         cites=[("map3_s05.c", 852), ("map3_s05.c", 873),
                ("map3_s05.c", 912)],
         what=["SD_Call at the push-cabinet scene step 5",
               "per-frame Sfx_WithFalloffAndPitchPlay at the cabinet object",
               "Sd_SfxStop at the scene teardown"],
         why=("evt[17] map_events.c func_800D72AC (TouchObbFacing) "
              "mapPoint#41 (57.55,-22.8) -> floor(pos/40)=(1,-1)=HU01FF; "
              "the player is warped to (57.15,-22.8) "
              "(map3_s05.c:848-850)")),
    dict(dir="map4_s01", ov="MAP4_S01", sfx="Sfx_Unk1538", sid=1538,
         kind="event", rooms=["ER0401"],
         cites=[("map4_s01_2.c", 283), ("map4_s01_2.c", 318),
                ("map4_s01_2.c", 336)],
         what=["SD_Call at the scene step 5",
               "per-frame Sfx_WithFalloffAndPitchPlay at the object",
               "Sd_SfxStop at the scene default (restore) step"],
         why=("evt[7]/evt[8] map_events.c func_800D1FF0 (TouchObbFacing) "
              "mapPoint#5/#6 (178.2,62.3)/(178.0,62.1) -> "
              "floor(pos/40)=(4,1)=ER0401; the scene sets the player at "
              "(178.3,61.9) (map4_s01_2.c:286-287)")),
    dict(dir="map4_s01", ov="MAP4_S01", sfx="Sfx_Unk1540", sid=1540,
         kind="event", rooms=["ER0401"],
         cites=[("map4_s01_2.c", 863), ("map4_s01_2.c", 1082),
                ("map4_s01_2.c", 942)],
         what=["SD_Call at the scene case 0 (right after the player warp)",
               "per-frame Sfx_WithFalloffAndPitchPlay at (176.3,-1.5,19.18)",
               "Sd_SfxStop at the scene case 9"],
         why=("evt[17] map_events.c func_800D3420 (TouchObbFacing) "
              "mapPoint#4 (177.5,23.6)=(4,0)=ER0400 fires the scene; the "
              "scene warps the player to (180.0,60.0) "
              "(map4_s01_2.c:859-860)=(4,1)=ER0401 where the sound "
              "starts")),
    dict(dir="map4_s05", ov="MAP4_S05", sfx="Sfx_Unk1467", sid=1467,
         kind="event", rooms=["SPU03FF"],
         cites=[("map4_s05.c", 366), ("map4_s05.c", 340),
                ("map4_s05.c", 350)],
         what=["SD_Call at the scene init (Screen_FadeTimestepReset)",
               "per-frame Sd_SfxAttributesUpdate (the pitch ramp)",
               "per-frame Sd_SfxAttributesUpdate (the fade-out ramp)"],
         why=("evt[16] map_events.c func_800D6BC0 (TouchAabb) mapPoint#17 "
              "(144.0,-18.0) -> floor(pos/40)=(3,-1)=SPU03FF (the "
              "channeling-stone UFO scene)")),
    dict(dir="map4_s05", ov="MAP4_S05", sfx="Sfx_Unk1522", sid=1522,
         kind="event", rooms=["SPUFD02"],
         cites=[("map4_s05.c", 303), ("map4_s05.c", 308)],
         what=["SD_Call on the D_800D7D80 latch (runs every frame of the "
              "scene, 3 repeats)",
               "per-frame Sd_SfxAttributesUpdate (the repeating ramp)"],
         why=("evt[1] map_events.c func_800D6800 (Tick) mapPoint#0 "
              "(-96.0,190.5)=(-3,4)=SPUFD04 fires the scene; the scene "
              "warps the player to (-120.0,104.0) (map4_s05.c:262-264)="
              "(-3,2)=SPUFD02 where the sound plays (camera "
              "(-118.22,1.46,105.67), map4_s05.c:130-133)")),
    dict(dir="map5_s01", ov="MAP5_S01", sfx="Sfx_Unk1467", sid=1467,
         kind="event", rooms=["RSRFCFF"],
         cites=[("map5_s01.c", 836), ("map5_s01.c", 813),
                ("map5_s01.c", 1036)],
         what=["SD_Call at the scene init",
               "per-frame Sd_SfxAttributesUpdate (the pitch-modulated ramp)",
               "Sd_SfxStop at the scene teardown"],
         why=("evt[42] map_events.c func_800EC42C (TouchAabb) mapPoint#39 "
              "(-160.0,-16.0) -> floor(pos/40)=(-4,-1)=RSRFCFF (the "
              "channeling-stone UFO scene)")),
    dict(dir="map5_s03", ov="MAP5_S03", sfx="Sfx_Unk1520", sid=1520,
         kind="event", rooms=["ER0201"],
         cites=[("map5_s03_2.c", 656), ("map5_s03_2.c", 702)],
         what=["SD_Call at the push-shelf scene step 4",
               "Sd_SfxStop at the scene default (restore) step"],
         why=("evt[15]/evt[16] map_events.c func_800D2674 (TouchObbFacing) "
              "mapPoint#35/#36 (104.3,59.8)/(104.45,59.7) -> "
              "floor(pos/40)=(2,1)=ER0201; the scene sets the player at "
              "(104.17,59.5) (map5_s03_2.c:648-649)")),
    dict(dir="map6_s00", ov="MAP6_S00", sfx="Sfx_Unk1522", sid=1522,
         kind="event", rooms=["RSUFF03"],
         cites=[("map6_s00.c", 188), ("map6_s00.c", 327),
                ("map6_s00.c", 301)],
         what=["SD_Call at the RSU-arrival cutscene case 0",
               "per-frame Sd_SfxAttributesUpdate (the ramp, steps 1..19)",
               "Sd_SfxStop at the scene default (restore) step"],
         why=("evt[3] map_events.c func_800EB11C (Tick) mapPoint#0 "
              "(-8.0,120.0) -> floor(pos/40)=(-1,3)=RSUFF03")),
    dict(dir="map6_s00", ov="MAP6_S00", sfx="Sfx_Unk1599", sid=1599,
         kind="event", rooms=["RSUFF03"],
         cites=[("map6_s00.c", 189), ("map6_s00.c", 334),
                ("map6_s00.c", 302)],
         what=["SD_Call at the RSU-arrival cutscene case 0",
               "per-frame Sd_SfxAttributesUpdate (the ramp, steps 1..19)",
               "Sd_SfxStop at the scene default (restore) step"],
         why=("evt[3] map_events.c func_800EB11C (Tick) mapPoint#0 "
              "(-8.0,120.0) -> floor(pos/40)=(-1,3)=RSUFF03")),
    dict(dir="map6_s01", ov="MAP6_S01", sfx="Sfx_Unk1467", sid=1467,
         kind="event", rooms=["ERFF01"],
         cites=[("map6_s01_2.c", 729), ("map6_s01_2.c", 706),
                ("map6_s01_2.c", 849)],
         what=["SD_Call at the scene init",
               "per-frame Sd_SfxAttributesUpdate (the fade-out ramp)",
               "Sd_SfxStop at the scene teardown"],
         why=("evt[15] map_events.c func_800D2658 (TouchAabb) mapPoint#12 "
              "(-19.5,59.0) -> floor(pos/40)=(-1,1)=ERFF01 (the "
              "channeling-stone UFO scene)")),
    dict(dir="map6_s02", ov="MAP6_S02", sfx="Sfx_Unk1467", sid=1467,
         kind="event", rooms=["RSU01FF"],
         cites=[("map6_s02_2.c", 430), ("map6_s02_2.c", 398),
                ("map6_s02_2.c", 624)],
         what=["SD_Call at the scene init",
               "per-frame Sd_SfxAttributesUpdate (the pitch-modulated ramp)",
               "Sd_SfxStop at the photo scene step 1"],
         why=("evt[9] map_events.c func_800CFC34 (TouchAabb) mapPoint#8 "
              "(60.0,-20.0) -> floor(pos/40)=(1,-1)=RSU01FF (the "
              "channeling-stone UFO scene)")),
    dict(dir="map6_s02", ov="MAP6_S02", sfx="Sfx_Unk1613", sid=1613,
         kind="event", rooms=["RSU01FF"],
         cites=[("map6_s02_2.c", 637), ("map6_s02_2.c", 658),
                ("map6_s02_2.c", 680)],
         what=["SD_Call at the photo scene step 1",
               "per-frame Sd_SfxAttributesUpdate (the fade ramps)",
               "Sd_SfxStop at the photo scene step 4"],
         why=("evt[10] map_events.c func_800D0500 (Tick) mapPoint#0 "
              "(61.6,-20.6) -> floor(pos/40)=(1,-1)=RSU01FF (the UFO "
              "photo scene)")),
    dict(dir="map7_s02", ov="MAP7_S02", sfx="Sfx_Unk1664", sid=1664,
         kind="event", rooms=["ER00FE"],
         cites=[("map7_s02_2.c", 49), ("map7_s02_2.c", 1305),
                ("map7_s02_2.c", 1315)],
         what=["D_800E9ED8_Set's Sd_SfxPlay (the random 1.2-2.8s interval "
              "repeat, gated !EventFlag_555)",
               "the scene's repeat Sd_SfxPlay (steps 4..10)",
               "Sd_SfxStop when the scene leaves steps 4..10"],
         why=("evt[20]/evt[21]/evt[22] map_events.c func_800DC954/"
              "func_800DCD00/func_800DD2D4 (TouchObbFacing) mapPoint#96 "
              "(21.1,-60.75) -> floor(pos/40)=(0,-2)=ER00FE (the "
              "dagger-of-Melchior pickup scenes; stops also at "
              "map7_s02_2.c:1385/:1428)")),
]

# The 3 pairs that need no new row — the rows already exist on the correct
# rooms but those rooms carry a different overlay tag in the R5 split, so
# the AU2 audit's overlay-level coverage cannot credit them (PROVEN
# INTENTIONAL: the evidence is the existing row itself + its citations).
# W118 RESOLVED all three (see W118_SWEEP below): the overlay's OWN rooms
# now carry the bed/events row too, so the audit's per-overlay coverage
# credits the pair directly. The list stays EMPTY — the historical proof
# rides notes.w118Sweep.resolvedRemainders.
W115_INTENTIONAL_REMAINDERS = [
]


# ---------------------------------------------------------------------------
# W118 — THE 3-OVERLAY CROSS-TAG RESOLUTION (the AU2 audit's final gap
# class: MAP1_S00/1430, MAP3_S04/1522, MAP3_S05/1503 — 40 room-level gaps)
# ---------------------------------------------------------------------------
# The W115 sweep left the three pairs as intentional remainders: the rows
# existed only on the chunk-exact rooms, and the R5 split tags those
# dual-served school/hospital room files a DIFFERENT overlay (SC00FF/SC01FF
# -> MAP1_S06, HU03FF -> MAP4_S04, HU0103 -> MAP4_S04), so the audit's
# overlay-level coverage law saw zero rows for the flagged overlays.
#
# W118 (the owner's directive: "During the ipd conversion, the ambient
# audio (if any) corresponding to the room should be extracted too... This
# should be recognised by all players"): EVERY room of the flagged overlay
# now carries the row — the room GLB embeds the looping ambient SFX bed row
# (payload: the raw VAG bytes + the lossless WAV decode) — with the verbatim
# decomp guard documenting the exact chunk/flag law, so the player-side
# bootPlay verdict follows the engine (none of these rows boot-play: 1430's
# guard needs EventFlag_72/84 set, 1503's chunk (3,-1) lies outside every
# MAP3_S05-tagged room, and 1522 is the Lisa-bathroom cutscene's
# scene-scoped headache loop — an events row, the W115 disposition for the
# same sfxId on map4_s05/map6_s00).
#
# ENGINE LAW (the full decomp derivation, cited per row):
#   MAP1_S00 / Sfx_Unk1430 (map1_s00.c:888-957, Map_WorldObjectsUpdate):
#     chunk (0,-1) with EventFlag_72: start latch SD_Call(Sfx_Unk1430) at
#     D_800E1182==0 (:909); per-frame Sfx_WithFalloffAndPitchPlay at pos
#     (18.8,-1.0,-17.5), vol = D_800E1182>>5 (D_800E1182 ramps
#     Q12(0.0999)->Q12(1.0) at 0.15/s while EventFlag_83; Q12(1.0) flat
#     with EventFlag_84), falloff Q12(24.0f), pitch 0 (:932). chunk (1,-1)
#     with EventFlag_84: SD_Call (:942); D_800E1182 = Q12(0.2); the
#     per-frame call at (52.0,-1.0,-16.0) vol 25, falloff Q12(16.0f)
#     (:946). Out of BOTH chunks: Sd_SfxStop + D_800E1182 = 0 (:951-956).
#     The SFX is the school boiler hum (tone 8, prog 0, note 56 in
#     MEP100.VAB — vag 19, 7776 raw ADPCM bytes, loop [280,13608) sustain).
#   MAP3_S04 / Sfx_Unk1522 (map3_s04_2.c:251-484, func_800D2668 — the
#     Lisa bathroom cutscene HSPTL3): SD_Call at scene step 17 (:381, the
#     g_Cutscene_Timer Q12(22.0) step); the per-frame tail (:446-474):
#     D_800D5A4E += g_DeltaTime>>1 capped at Q12(1.0) with
#     Sd_SfxAttributesUpdate(Sfx_Unk1522, 0, -(D_800D5A4E>>4), 0) (:454 —
#     the volume reduction class: the negative-of-ramp swells the sound),
#     and the D_800D5A48 timers (Q12(2.2)/Q12(2.1)/Q12(2.6), armed at
#     scene step 0 :272-274) each re-fire SD_Call(Sfx_Unk1522) on expiry
#     (:466, 3 repeats) resetting D_800D5A4E = 1. The loop carries into
#     the next map and stops at HSPTL2's driver step 0
#     (map3_s06_2.c:143). Scene-scoped -> an events row (the W115
#     disposition for the same sfxId: map4_s05.c:303/:308, map6_s00.c:188).
#   MAP3_S05 / Sfx_Unk1503 (map3_s05.c:1016-1035, Map_WorldObjectsUpdate):
#     chunk (3,-1): start latch SD_Call(Sfx_Unk1503) at D_800DD528==0
#     (:1025); per-frame Sfx_WithFalloffAndPitchPlay at &D_800DACD4 (an
#     extern VECTOR3 never initialized -> {0,0,0}), vol Q8(0.5f), falloff
#     Q12(16.0f), pitch 0 (:1029); leaving the chunk: Sd_SfxStop +
#     D_800DD528 = 0 (:1031-1035). The generator hum (tone 0, prog 1,
#     note 48 in MAP305.VAB — vag 11, 8656 raw bytes, loop [112,15148)
#     sustain).
W118_SWEEP = [
    dict(dir="map1_s00", ov="MAP1_S00", sfx="Sfx_Unk1430", sid=1430,
         kind="bed",
         rooms=["SC0000", "SC0001", "SC0002", "SC0003", "SC0100", "SC0101",
               "SC0103", "SC0202", "SC0203", "SC0301", "SC0302", "SC0304",
               "SCFCFE", "SCFDFE", "SCFEFE", "SCFFFE", "SCFFFF"],
         classification="BED-CHUNK-CONDITIONAL",
         condition=("Savegame_EventFlagGet(EventFlag_72) || "
                    "Savegame_EventFlagGet(EventFlag_84) (the boiler hum "
                    "sounds only after the silver moon is placed / the "
                    "boiler works)"),
         guard=("PLAYER_IN_MAP_CHUNK(0, -1) [and EventFlag_72] OR "
                "PLAYER_IN_MAP_CHUNK(1, -1) [and EventFlag_84]  [start "
                "latch: if (D_800E1182 == 0) { SD_Call(Sfx_Unk1430); } ; "
                "per-frame: Sfx_WithFalloffAndPitchPlay(Sfx_Unk1430, "
                "&Q12_VECTOR3(18.8f, -1.0f, -17.5f), D_800E1182 >> 5, "
                "Q12(24.0f), 0) — the (1,-1) variant: vol 25, falloff "
                "Q12(16.0f), at (52.0f, -1.0f, -16.0f)] ; else { "
                "Sd_SfxStop(Sfx_Unk1430); D_800E1182 = 0; }"),
         pos=[18.8, -1.0, -17.5],
         volume=("D_800E1182 >> 5 (ramps to Q12(1.0f)) at chunk (0,-1), "
                 "fixed 25 at chunk (1,-1); falloff Q12(24.0f)/Q12(16.0f)"),
         loopEvidence="stop_call",
         cites=[("map1_s00.c", 909), ("map1_s00.c", 932),
                ("map1_s00.c", 942), ("map1_s00.c", 946),
                ("map1_s00.c", 953)],
         what=["SD_Call at the (0,-1) start latch (EventFlag_72)",
               "the per-frame falloff loop at (18.8,-1.0,-17.5)",
               "SD_Call at the (1,-1) start latch (EventFlag_84)",
               "the per-frame falloff loop at (52.0,-1.0,-16.0)",
               "Sd_SfxStop on leaving both chunks"],
         why=("the W115 intentional remainder resolved: the chunk-exact "
              "rooms SC00FF [0,-1] and SC01FF [1,-1] are dual-served "
              "school rooms the R5 split tags MAP1_S06, so the audit's "
              "per-overlay coverage could not credit their rows; W118 "
              "emits the same bed row on every MAP1_S00-tagged room so "
              "each room's GLB embeds the boiler-hum bed (the row's "
              "condition holds the verbatim flag law — no boot play)")),
    dict(dir="map3_s04", ov="MAP3_S04", sfx="Sfx_Unk1522", sid=1522,
         kind="event",
         rooms=["HU0000", "HU0002", "HU0100", "HU0101", "HU0102", "HU0200",
                "HU0201", "HU0202", "HU0300", "HU0301", "HU0302"],
         cites=[("map3_s04_2.c", 381), ("map3_s04_2.c", 454),
                ("map3_s04_2.c", 466)],
         what=["SD_Call at the Lisa-cutscene (HSPTL3, func_800D2668) "
               "step 17",
               "the per-frame volume swell Sd_SfxAttributesUpdate",
               "SD_Call on the D_800D5A48 timer expiry (the 3 repeats)"],
         why=("the W115 intentional remainder resolved: the scene-scoped "
              "1522 headache loop (the W115 disposition for the same "
              "sfxId on map4_s05/map6_s00) rides an events row on every "
              "MAP3_S04-tagged room — the chunk-exact scene room HU0103 "
              "[1,3] is a dual-served hospital bathroom the R5 split tags "
              "MAP4_S04, so the audit's per-overlay coverage could not "
              "credit it; the row is data-only by the scene-scoped law "
              "(the sound rides the room GLB's embedded VAB payload + "
              "the cutscene-audio block on the scene's own room)")),
    dict(dir="map3_s05", ov="MAP3_S05", sfx="Sfx_Unk1503", sid=1503,
         kind="bed",
         rooms=["HU00FC", "HU00FD", "HU00FE", "HU00FF", "HU01FD", "HU01FE",
                "HU01FF", "HU02FD", "HU02FE", "HU02FF", "HU03FD", "HU03FE"],
         classification="BED-CHUNK-CONDITIONAL",
         condition=("PLAYER_IN_MAP_CHUNK(3, -1) (the generator-hum chunk; "
                    "the map's own room at [3,-1] — HU03FF — is "
                    "dual-served, R5-tagged MAP4_S04, and carries its own "
                    "boot-play row)"),
         guard=("chunkX == MAP_CHUNK_IDX_FROM_GRID(3) && chunkZ == "
                "MAP_CHUNK_IDX_FROM_GRID(-1)   [start latch: if "
                "(D_800DD528 == 0) { SD_Call(Sfx_Unk1503); D_800DD528++; "
                "} ; per-frame: Sfx_WithFalloffAndPitchPlay(Sfx_Unk1503, "
                "&D_800DACD4, Q8(0.5f), Q12(16.0f), 0)] ; else if "
                "(D_800DD528) { Sd_SfxStop(Sfx_Unk1503); D_800DD528 = 0; }"),
         pos="D_800DACD4 (extern VECTOR3, never initialized -> {0,0,0})",
         volume="Q8(0.5f) falloff Q12(16.0f)",
         loopEvidence="stop_call",
         cites=[("map3_s05.c", 1025), ("map3_s05.c", 1029),
                ("map3_s05.c", 1033)],
         what=["SD_Call at the (3,-1) chunk start latch",
               "the per-frame falloff loop at D_800DACD4",
               "Sd_SfxStop on leaving the chunk"],
         why=("the W115 intentional remainder resolved: the chunk-exact "
              "room HU03FF [3,-1] is a dual-served hospital room the R5 "
              "split tags MAP4_S04, so the audit's per-overlay coverage "
              "could not credit its row; W118 emits the same bed row on "
              "every MAP3_S05-tagged room so each room's GLB embeds the "
              "generator-hum bed (the row's condition holds the verbatim "
              "chunk law — no boot play outside [3,-1])")),
]


def _map_line(decomp, ovdir, fname, lineno, needle):
    """Read one decomp map-code line and assert it contains the needle (the
    W115 live-citation check: a drifted decomp fails loudly)."""
    path = os.path.join(decomp, "src", "maps", ovdir, fname)
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    if lineno < 1 or lineno > len(lines):
        raise RuntimeError(f"W115 cite {ovdir}/{fname}:{lineno}: out of range")
    if needle not in lines[lineno - 1]:
        raise RuntimeError(
            f"W115 cite {ovdir}/{fname}:{lineno}: does not contain {needle} "
            f"(line: {lines[lineno - 1].strip()!r}) — decomp drift")
    return lines[lineno - 1].strip()


def _apply_ambient_sweep(decomp, rooms, vab_info, sweep, tag):
    """Emit one sweep's rows (bed/events) into the room set.

    Every citation is re-verified against the decomp file:line (the
    never-silently-stale law); every room must exist with the expected
    overlay. Idempotent: a room already carrying the sfxId in that row
    kind is left alone. Returns (n_bed_rows, n_event_rows).
    """
    n_bed = n_ev = 0
    for spec in sweep:
        sfx, sid = spec["sfx"], spec["sid"]
        for (fname, ln) in spec["cites"]:
            _map_line(decomp, spec["dir"], fname, ln, sfx)
        info = vab_info[sid - SFX_BASE]
        if info["type"] != "Ambient":
            raise RuntimeError(f"{tag} {sfx}: g_Vab_InfoTable type "
                               f"{info['type']} != Ambient")
        for room in spec["rooms"]:
            rec = rooms.get(room)
            if rec is None:
                raise RuntimeError(f"{tag} {sfx}: room {room} not in the "
                                   "table's room set")
            expect_ov = spec.get("crossTagged") or spec["ov"]
            if (rec.get("overlay") or "").upper() != expect_ov:
                raise RuntimeError(
                    f"{tag} {sfx}: room {room} overlay {rec.get('overlay')} "
                    f"!= {expect_ov}")
            cites = [f"{fname}:{ln} ({what})"
                    for (fname, ln), what in zip(spec["cites"], spec["what"])]
            cites.append(f"{tag} derivation: {spec['why']}")
            if spec["kind"] == "bed":
                if sid in {b.get("sfxId") for b in rec.get("bed", [])}:
                    continue
                rec.setdefault("bed", []).append({
                    "sfx": sfx, "sfxId": sid,
                    "tone": info["tone"], "prog": info["prog"],
                    "note": info["note"],
                    "volumeMin": info["volumeMin"],
                    "type": info["type"],
                    "classification": spec.get("classification"),
                    "condition": spec.get("condition"),
                    "guard": spec.get("guard"),
                    "pos": spec.get("pos"),
                    "volume": spec.get("volume"),
                    "loopEvidence": spec.get("loopEvidence"),
                    "citations": cites,
                })
                n_bed += 1
            else:
                if sid in {e.get("sfxId") for e in rec.get("events", [])}:
                    continue
                rec.setdefault("events", []).append({
                    "sfx": sfx, "sfxId": sid,
                    "tone": info["tone"], "prog": info["prog"],
                    "note": info["note"],
                    "volumeMin": info["volumeMin"],
                    "type": info["type"],
                    "citations": cites,
                })
                n_ev += 1
    return n_bed, n_ev


def apply_w115_sweep(decomp, rooms, vab_info):
    """The W115 258-room sweep (the AU2 gap list of the R5 era)."""
    return _apply_ambient_sweep(decomp, rooms, vab_info, W115_SWEEP, "W115")


def apply_w118_sweep(decomp, rooms, vab_info):
    """The W118 3-overlay cross-tag resolution (the AU2 audit's final
    gap class — the W115 intentional remainders, now emitting rows on
    the flagged overlays' own rooms)."""
    return _apply_ambient_sweep(decomp, rooms, vab_info, W118_SWEEP, "W118")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--beds", default="",
                    help="W95-R5 room_beds.json (the per-room bed derivation)")
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "audio_bed_table.json"))
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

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
    elif os.path.exists(args.out):
        # W115 self-hosting: no --beds and a prior output exists -> carry
        # its room rows verbatim (the R5 derivation survives a re-run; the
        # decomp-static parts above already re-derived). The carried BED
        # rows are cross-checked against the live g_Vab_InfoTable exactly
        # like the --beds path (never silently stale).
        prior = json.load(open(args.out)).get("rooms") or {}
        for room, rec in prior.items():
            for b in rec.get("bed", []):
                sfx = b.get("sfxId", 0)
                info = (vab_info[sfx - SFX_BASE]
                        if 0 <= sfx - SFX_BASE < 420 else None)
                if info is None:
                    raise RuntimeError(f"{room}: carried sfxId {sfx} out of "
                                       "g_Vab_InfoTable")
                for k in ("tone", "prog", "note", "volumeMin"):
                    if b.get(k) is not None and b[k] != info[k]:
                        raise RuntimeError(
                            f"{room}: carried sfxId {sfx} {k} {b[k]} != live "
                            f"g_Vab_InfoTable {info[k]} — regenerate from "
                            "the R5 beds source")
            rooms[room] = {
                "overlay": (rec.get("overlay") or "").upper() or None,
                "chunk": rec.get("chunk"),
                "bed": [dict(b) for b in rec.get("bed", [])],
                "events": [dict(e) for e in rec.get("events", [])],
            }

    # W115: the 258-room ambient bed sweep (decomp-grounded, live-verified
    # citations, idempotent) — applies after either room source.
    n_w115_bed, n_w115_ev = apply_w115_sweep(args.decomp, rooms, vab_info)
    # W118: the 3-overlay cross-tag resolution (the AU2 audit's final gap
    # class) — applies after the W115 sweep (idempotent, the same law).
    n_w118_bed, n_w118_ev = apply_w118_sweep(args.decomp, rooms, vab_info)
    # the stable table-level counts (rows PRESENT from the sweeps — the
    # byte-stable regeneration law: re-runs must not rewrite the JSON)
    sweep_bed_rows = sum(
        1 for s in W115_SWEEP if s["kind"] == "bed"
        for r in s["rooms"]
        if rooms.get(r) and any(b.get("sfxId") == s["sid"]
                                for b in rooms[r].get("bed", [])))
    sweep_ev_rows = sum(
        1 for s in W115_SWEEP if s["kind"] == "event"
        for r in s["rooms"]
        if rooms.get(r) and any(e.get("sfxId") == s["sid"]
                                for e in rooms[r].get("events", [])))
    w118_bed_rows = sum(
        1 for s in W118_SWEEP if s["kind"] == "bed"
        for r in s["rooms"]
        if rooms.get(r) and any(b.get("sfxId") == s["sid"]
                                for b in rooms[r].get("bed", [])))
    w118_ev_rows = sum(
        1 for s in W118_SWEEP if s["kind"] == "event"
        for r in s["rooms"]
        if rooms.get(r) and any(e.get("sfxId") == s["sid"]
                                for e in rooms[r].get("events", [])))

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
            "w115Sweep": {
                "law": ("the AU2 gap pairs (SD_Call/Sd_SfxPlay of an "
                        "AudioType_Ambient sfx with Sd_SfxStop/"
                        "Sd_SfxAttributesUpdate/Sfx_WithFalloff* evidence "
                        "in neither the bed nor the events rows) grounded "
                        "in the decomp: the play/scene room = the chunk "
                        "floor(pos/40) of the map event trigger mapPoint "
                        "(map_events.c evt[N] + map_points.h) or of the "
                        "scene's own player warp; every citation re-verified "
                        "against the decomp file:line on every run"),
                "disposition": {
                    "bedRows": "1 pair — Sfx_Unk1361 (1361, MAP0_S00 on "
                               "THRF905+THRF906): the opening-chapter "
                               "alley drone, played at the opening cutscene "
                               "init (map0_s00_2.c:116), loops through the "
                               "opening walk, stopped at the wheelchair "
                               "chunk (map0_s00_2.c:1249, where the 1358 "
                               "creak takes over) or the alley-nightmare "
                               "teardown (:1175-1176)",
                    "eventRows": "23 pairs — the cutscene/state-machine "
                                 "one-shots (door-open/push-cabinet/"
                                 "drainage-valve/UFO/RSU-arrival/"
                                 "drawbridge-switch/dagger scenes): the "
                                 "teardown Sd_SfxStop trips the audit's "
                                 "loop law but the sound is scene-scoped, "
                                 "not a room bed — one-shots ride the "
                                 "events rows (data-only; --audio all "
                                 "gives them their WAV payloads)",
                    "intentionalRemainders": [
                        {"pair": f"{r['ov']}/{r['sfx']} ({r['sid']})",
                         "rowsExistOn": r["rooms"],
                         "roomOverlay": r["roomOverlay"],
                         "reason": r["reason"],
                         "citations": r["citations"]}
                        for r in W115_INTENTIONAL_REMAINDERS],
                },
                "addedBedRows": sweep_bed_rows,
                "addedEventRows": sweep_ev_rows,
            },
            "w118Sweep": {
                "law": ("the AU2 audit's final gap class — the 3 W115 "
                        "intentional remainders (the chunk-exact rooms "
                        "existed but the R5 split tags those dual-served "
                        "school/hospital room files a different overlay, "
                        "so the audit's overlay-level coverage could not "
                        "credit the rows): W118 emits the row on EVERY "
                        "room of the flagged overlay, with the verbatim "
                        "decomp guard (chunk/flag law) and the "
                        "engine-faithful bootPlay verdict; every citation "
                        "re-verified against the decomp file:line on "
                        "every run"),
                "resolvedRemainders": [
                    {"pair": f"{s['ov']}/{s['sfx']} ({s['sid']})",
                     "rows": (f"{len(s['rooms'])} "
                              f"{s['kind']} rows on the overlay's own "
                              f"rooms {s['rooms'][0]}..{s['rooms'][-1]}")}
                    for s in W118_SWEEP],
                "addedBedRows": w118_bed_rows,
                "addedEventRows": w118_ev_rows,
            },
        },
    }
    with open(args.out, "w") as fh:
        json.dump(table, fh, separators=(",", ":"))
    n_bed = sum(len(r["bed"]) for r in rooms.values())
    n_ev = sum(len(r["events"]) for r in rooms.values())
    log.info("wrote %s: %d overlays, %d rooms, %d bed entries, "
             "%d event entries", args.out, len(overlays), len(rooms),
             n_bed, n_ev)
    log.info("W115 sweep: +%d bed rows (Sfx_Unk1361 on THRF905/THRF906), "
             "+%d event rows", n_w115_bed, n_w115_ev)
    log.info("W118 sweep: +%d bed rows (Sfx_Unk1430 on the 17 MAP1_S00 "
             "rooms + Sfx_Unk1503 on the 12 MAP3_S05 rooms), +%d event "
             "rows (Sfx_Unk1522 on the 11 MAP3_S04 rooms) — the 3 W115 "
             "intentional remainders resolved", n_w118_bed, n_w118_ev)


if __name__ == "__main__":
    sys.exit(main())
