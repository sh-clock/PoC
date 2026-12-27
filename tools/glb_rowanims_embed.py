#!/usr/bin/env python3
# ============================================================================
# glb_rowanims_embed.py — W114-R3: emit EVERY per-map HARRY_M*_S*_ANIM_INFOS
# status ROW as a STANDARD glTF animation inside that room's GLB
# (glbs_all/<ROOM>.glb) — the owner's law: animations live in the DEDICATED
# glTF animations[] field, NEVER in EXTRAs (EXTRAs carry metadata; the
# verbatim row rides per-animation extras.SH1X.mapRow as metadata only).
_TOOL_DESC = __doc__ or ("glb_rowanims_embed.py — W114-R3: emit every "
                        "per-map HARRY_M*_S*_ANIM_INFOS status row as a "
                        "standard glTF animation inside that room's GLB")
#
# GROUND TRUTH (silent-hill-decomp, every law cited at use):
#   * The per-map row tables: src/maps/<overlay>/<overlay>_anim_info.c
#     (s_AnimInfo HARRY_M*_S*_ANIM_INFOS) — transcribed VERBATIM into the
#     PoC's generated src/sh1_anm_map_infos.h (tools/gen_map_anim_infos.py,
#     43 overlays / 46 registry files). THIS tool parses the generated
#     header (the PoC's own emitted tables — the authoritative copy the
#     engine reads).
#   * The engine's arm law: func_8007E8C0 (player_control.c:8193-8205)
#     copies the CURRENT map's rows into HARRY_BASE_ANIM_INFOS[76+i] at
#     every map load — the room's map = the room's overlay's own table.
#   * The room -> map association, exactly as the PoC carries it: the room
#     GLB's own SH1X.env.overlay (fallback SH1X.mapData.overlay) — the
#     ripper's overlay binding; then the overlay -> map ANM FILE through
#     the e_MapIdx/FILE-enum registry law (gen_map_anim_infos.py:31-65:
#     the overlay at e_MapIdx position i loads FILE enum 60+i —
#     include/main/file_enum.USA.inc), the same binding
#     sh1_anm_map_table_arm() keys on (sh1_anm.c:681-699).
#   * The map ANM bytes: the HERO chara GLB's extras.chara.mapAnims[]
#     embed (the W113 ripper embed — the owner's GLB-only law; the
#     Fs_QueueStartRead payload of GameFs_PlayerMapAnimLoad,
#     player_control.c:8290-8304), input/anim/<FILE> as fallback. The
#     5 zero-byte map slots (HB_M1S04/HB_M2S03/HB_M4S00/HB_M4S06/
#     HB_M6S05) ship no bytes: those overlays' rows decode through the
#     NO-map-block law below.
#   * The keyframe decode law (Anim_BonesUpdate, anim.c:71-179; the PoC's
#     verbatim port sh1_anm.c:326-351 + :349-394): the UNIFIED keyframe
#     space — kf < 676 -> the BASE file (HB_BASE.ANM: dataOffset 404,
#     keyframeCount 568, keyframeDataSize 156), kf >= 676 -> the map
#     block (local kf = kf-676, usable kf = size/156, NO header — "the
#     BASE file's bone tables apply", sh1_anm.c:121-127). Out-of-range kf
#     CLAMP (the PoC's own B2-F1 law, sh1_anm.c:322-351: kf > base last ->
#     base last; kf >= mapKfBase+mapKfCount -> map last; a zero-byte/absent
#     map block is NEVER loaded (sh1_anm.c:2228-2231) so ALL its kfs read
#     the base file with the base clamp).
#   * Per kf frame: translationBoneCount*3 int8 then rotationBoneCount*9
#     int8. Per bone b (1..17): traIdx>=0 -> t = int8<<scaleLog2
#     (channel 0 additionally t[1] -= rootYOffset, anim.c:142-145);
#     rotIdx>=0 -> m = int8<<5 row-major 3x3 Q12 (anim.c:160-161).
#   * The channel/rotation ENCODING: the SAME idiom the W113 chara GLB
#     emission uses (tools/ilm2gltf.py _emit_standard_animations —
#     imported, not re-implemented: engine_to_gltf (the project-wide
#     (x,-y,-z)*SCALE=1/256 frame) + _quat_from_conjugated (the S M S
#     conjugation, S = diag(1,-1,-1)) + times=(kf-kfStart)/rate (the
#     engine's duration law: duration = keyframes/second —
#     Anim_TimestepGet anim.c:17-29, Q12(duration)*g_DeltaTime).
#
# EMISSION SCHEMA (this tool, per room GLB):
#   * The room's overlay O (e.g. "MAP0_S01") and its own map file F
#     (e.g. "HB_M0S01.ANM") select the table rows (every row with a kf
#     RANGE and rate > 0; the kfStart-less blend rows and the rate-0
#     static rows carry no samples of their own — the W113 chara law).
#   * Per row R: animation {"name": "<O>_<rowname>", "samplers": [...],
#     "channels": [...]} appended to the top-level "animations" array
#     (inserted after "buffers" in the key order — the chara GLB's own
#     order). W118 anim-spec: the samplers ride the animation's own
#     samplers[] array and channel.sampler is the INTEGER index into it
#     (glTF 2.0 §5.23 — the standard-viewer law; an inline-object
#     channel.sampler makes three.js GLTFLoader reject the whole GLB).
#     rowname = "st<status>_<playback>" (the status number IS the row's
#     engine identity — the per-map statuses 38..75 have no decomp enum
#     names, harry.h:44-46; playback = once|loop; unique per overlay:
#     the status is unique among a table's kf-ranged rows).
#   * Channels: per bone 1..17 — translation (bones whose base bind pose
#     traIdx >= 0: bones 1 and 11, both reading channel 0) + rotation
#     (all 17); each sampler {"input": <times accessor>,
#     "output": <out accessor>, "interpolation": "LINEAR"}; times accessor
#     named "<O>_<rowname>_t", outputs "<O>_<rowname>_b<bone>_t"/"_r"
#     (the chara accessor naming law). Accessors append NEW bufferViews
#     into the appended BIN region.
#   * Nodes: room GLBs carry no Harry skeleton, so each row gets its own
#     minimal null rig mirroring the ANM bone hierarchy (the Anim_
#     BonesInit parent chain, anim.c:31-69): the rig root
#     "<O>_rig_<rowname>" (bone 0 — the engine's game-driven actor root,
#     identity, no channel) + "<O>_rig_<rowname>_b<i>" for bones 1..17
#     (the channel targets; parents verbatim from the base bind poses).
#     The rig roots are appended to scenes[0].nodes so every target node
#     IS in the scene. Rig nodes carry NO rest TRS — the channels fully
#     drive the animated bones' local TRS.
#   * Per-animation extras.SH1X.mapRow = the VERBATIM row metadata
#     {file, overlay, status, playback, rate, kfStart, kfEnd} — metadata
#     only (the owner's law split), the identity the player-side status
#     drive resolves.
#   * Everything else preserved BYTE-EXACTLY: the pre-existing BIN bytes
#     untouched (new bytes APPENDED at the chunk tail); the JSON
#     re-serialized in the file's OWN dialect (separators (",",":") with
#     ensure_ascii=False — 488 of the 493 rooms — or ensure_ascii=True,
#     the 5 ER/HU vintages that escape non-ASCII; each asserted
#     round-trip byte-identical BEFORE any modification); pre-write
#     self-check: stripping the additions must re-serialize the original
#     JSON byte-identically. Write via temp file + os.replace (atomic);
#     re-parsed after write. The 2 BIN-less rooms (RSUFF05/RSUFF06) gain
#     their first BIN chunk + buffers[0] (glTF 2.0: buffer 0 binds the
#     GLB BIN chunk).
#
# The player-side consumption is the primary agent's follow-up (src/ is
# NOT touched by this tool). The cutscene specials (HBM6_S4B/S4C/
# HBM7_SLS — the DMS drivers' direct FS_BUFFER_4 loads,
# sh1_playback_selfview.c:267-293) stay in the HERO embed; a room's rows
# decode from its own overlay's file (the boot law).
#
# Usage:
#   python3 tools/glb_rowanims_embed.py --write glbs_all/*.glb
#   python3 tools/glb_rowanims_embed.py --rooms THR0307,APUFF00,SU0000 glbs_all
#   (default DRY-RUN: reports the intended emission + sizes, no write)
# ============================================================================

import argparse
import base64
import json
import logging
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# the W113 chara emission's OWN encoding functions — imported so the room
# emission is bit-identical to the chara GLBs' animations[] idiom
from ilm2gltf import engine_to_gltf, _quat_from_conjugated  # noqa: E402

import numpy as np  # noqa: E402

log = logging.getLogger("glb_rowanims")

GLTF_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A   # 'JSON' (little-endian)
CHUNK_BIN = 0x004E4942    # 'BIN'

DEC = os.environ.get(
    "SH1_DECOMP",
    next((p for p in (
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                     "silent-hill-decomp"),   # the fleet default
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                     "shdecomp"),             # W188 (GLB2): the sibling
        # checkout name — without this probe a bare local run FATALed
        # "e_MapIdx not found" (the overlay->file law must resolve; the
        # sibling probe is the same fix ilm2gltf.py's DECOMP_ROOT carries)
    ) if os.path.isdir(p)),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                     "silent-hill-decomp")))
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

# ----------------------------------------------------------------------------
# the generated per-map tables (src/sh1_anm_map_infos.h — the PoC's own
# emitted copy of the decomp's HARRY_M*_S*_ANIM_INFOS)
# ----------------------------------------------------------------------------

def _split_fields(src):
    """split a row initializer on depth-0 commas (gen_map_anim_infos.py's
    own conv_row splitter — ANIM_STATUS(...) args carry commas)."""
    fields, depth, cur = [], 0, ""
    for ch in src:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    return [f.strip() for f in fields]


def parse_map_infos(path):
    """src/sh1_anm_map_infos.h -> ({overlay: [row...]}, {file: overlay}).
    Row fields (the s_AnimInfo layout, anim.h / sh1_anm.c:281-289):
    playbackFunc, ANIM_STATUS(status, flag), hasVariableDuration,
    ANIM_STATUS(linkStatus, flag)|NO_VALUE, ANM_Q12(rate),
    kfStart|NO_VALUE, kfEnd|NO_VALUE."""
    txt = open(path, "r", encoding="utf-8").read()
    tables = {}
    for m in re.finditer(
            r"/\* (\w+) \((\w+)\) — (\d+) rows \*/\n"
            r"static const AnmInfo MI_(\w+)\[\] = \{\n(.*?)\n\};",
            txt, re.S):
        overlay, sym, nrows, key, body = m.groups()
        rows = []
        for line in body.splitlines():
            line = line.strip()
            rm = re.match(r"^\{(.*)\},?$", line)
            if not rm:
                continue
            fs = _split_fields(rm.group(1))
            if len(fs) != 7:
                continue
            st1 = re.match(r"ANIM_STATUS\((\d+), (\w+)\)", fs[1])
            rate = re.match(r"ANM_Q12\(([^)]*)\)", fs[4])
            if not st1 or not rate:
                continue          # the {0} zero rows / unparsable line
            rows.append({
                "playback": fs[0], "status": int(st1.group(1)),
                "flag": st1.group(2),
                "link": fs[3],
                "rate": float(rate.group(1).rstrip("f")),
                "kfStart": fs[5], "kfEnd": fs[6],
            })
        tables[overlay] = rows
    registry = {}
    for m in re.finditer(r'\{ "(\w+\.ANM)", MI_(\w+), (\d+) \}', txt):
        registry[m.group(1)] = m.group(2)
    if not tables or not registry:
        raise SystemExit("FATAL: %s parse failed (no tables/registry)" % path)
    return tables, registry


def overlay_own_file(overlay, registry, decomp_root=DEC):
    """The overlay's OWN map ANM file (the boot binding): the e_MapIdx
    position law — the overlay at enum position i loads FILE enum 60+i
    (gen_map_anim_infos.py:31-65, include/bodyprog/map/map.h e_MapIdx +
    include/main/file_enum.USA.inc). Parsed from the decomp live (the
    authoritative order); the header registry asserts the binding."""
    want = overlay.lower()          # map6_s04
    map_h = None
    for cand in (os.path.join(decomp_root, "include", "bodyprog", "map",
                              "map.h"),):
        if os.path.isfile(cand):
            map_h = open(cand, "r", errors="replace").read()
            break
    if map_h is None:
        for root, _dirs, files in os.walk(decomp_root):
            for f in files:
                if f == "map.h":
                    map_h = open(os.path.join(root, f), "r",
                                 errors="replace").read()
                    break
            if map_h:
                break
    if not map_h:
        raise SystemExit("FATAL: e_MapIdx not found under %s" % decomp_root)
    m = re.search(r"typedef\s+enum\s+_MapIdx\s*\{(.*?)\}\s*e_MapIdx\s*;",
                  map_h, re.S)
    if not m:
        raise SystemExit("FATAL: e_MapIdx parse failed")
    enum_body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    mapidx = [s.split("=")[0].strip() for s in enum_body.split(",")]
    mapidx = [x[len("MapIdx_"):] if x.startswith("MapIdx_") else x
              for x in mapidx]
    mapidx = [s for s in mapidx if re.match(r"^[A-Za-z_]\w*$", s)]
    pos = mapidx.index(want.upper())
    # FILE enum 60+i
    fe = open(os.path.join(decomp_root, "include", "main",
                           "file_enum.USA.inc"), "r",
              errors="replace").read()
    file_enum = {}
    for name, val in re.findall(r"(FILE_ANIM_\w+_ANM)\s*=\s*(\d+)", fe):
        file_enum[int(val)] = name
    ev = 60 + pos
    if ev not in file_enum:
        raise SystemExit("FATAL: FILE enum %d (overlay %s) missing" %
                         (ev, overlay))
    fname = file_enum[ev][len("FILE_ANIM_"):-len("_ANM")] + ".ANM"
    # the registry must bind that file to this overlay's table
    if registry.get(fname) != want:
        raise SystemExit("FATAL: registry mismatch: %s -> %s (want %s)" %
                         (fname, registry.get(fname), want))
    return fname


# ----------------------------------------------------------------------------
# the base ANM (HB_BASE.ANM) — the bone tables + the base-file keyframes
# ----------------------------------------------------------------------------

class BaseAnm:
    """The parsed HB_BASE.ANM header + bind poses (s_AnmHeader /
    s_AnmBindPose verbatim, anm.h:5-28; the AnmFile parse law of
    tools/ilm2gltf.py — the room emission reads the same fields the
    engine's map playback reads through the base file: 'one skeleton,
    two buffers', sh1_anm.c:121-127)."""

    def __init__(self, data):
        (self.data_offset, self.rotation_bone_count,
         self.translation_bone_count, self.keyframe_data_size,
         self.bone_count, _pad, self.active_bone_flags, self.file_size,
         self.keyframe_count, self.scale_log2,
         self.root_y_offset) = struct.unpack_from("<HBBHBBIIHBB", data, 0)
        want = (self.rotation_bone_count * 9 +
                self.translation_bone_count * 3)
        if self.keyframe_data_size != want:
            raise ValueError("keyframeDataSize %d != %d" %
                             (self.keyframe_data_size, want))
        self.parents = []
        self.rot_idx = []
        self.tra_idx = []
        for i in range(self.bone_count):
            p, r, t = struct.unpack_from("<bbb", data, 0x14 + 6 * i)
            self.parents.append(p)
            self.rot_idx.append(r)
            self.tra_idx.append(t)
        self.data = data
        if (self.data_offset + self.keyframe_data_size *
                self.keyframe_count) > len(data):
            raise ValueError("HB_BASE.ANM data overrun")


# ----------------------------------------------------------------------------
# the unified keyframe decode (the PoC player's own law, sh1_anm.c:326-351
# anm_frame_data + :349-394 anm_bones_update — Anim_BonesUpdate anim.c:71-179)
# ----------------------------------------------------------------------------

KF_MAP_BASE = 676    # the map ANM block's global kf (FS_BUFFER_4, the DMS
                     # table's own mapAnmBaseKf; sh1_dms.c:627 + the k_dmsTab
                     # rows; player_control.c:8290-8304)


def frame_offset(base, map_bytes, kf):
    """(buffer, byte offset) of one GLOBAL kf — the unified addressing with
    the PoC's own clamp discipline (sh1_anm.c:322-351):
      kf >= 676 -> the map block (local = kf-676; >= usable kf -> the LAST
                   map kf), when the block is loaded (a zero-byte/absent
                   file is never loaded, sh1_anm.c:2228-2231);
      kf < 676  -> the base file, clamped to its last kf (the weapon gap
                   568..675 and any unloaded-map kf ride the same clamp).
    Returns (bytes-object, offset)."""
    if map_bytes is not None and kf >= KF_MAP_BASE:
        usable = len(map_bytes) // base.keyframe_data_size
        local = kf - KF_MAP_BASE
        if local >= usable:
            local = usable - 1          # the pad-slack read (B2-F1)
        return map_bytes, base.keyframe_data_size * local
    kfb = kf
    if kfb > base.keyframe_count - 1:
        kfb = base.keyframe_count - 1
    return base.data, base.data_offset + base.keyframe_data_size * kfb


def decode_row(base, map_bytes, ks, ke, rate):
    """One kf-ranged row -> {"times": f32[N], "tra": {bone: f32[N,3]},
    "rot": {bone: f32[N,4]}} — the chara-GLB idiom EXACTLY
    (tools/ilm2gltf.py _emit_standard_animations: times=(kf-ks)/rate;
    translation int8<<scaleLog2 with channel-0's t[1]-=rootYOffset then
    engine_to_gltf (x,-y,-z)*SCALE; rotation int8<<5 -> the conjugated
    quaternion). Bones 1..17; traIdx/rotIdx from the base bind poses
    (the map block rides the base file's bone tables).
    W188 (GLB2): a NEGATIVE rate (the reverse-play class — none in the
    43 overlay tables today, the weapon region carries the law) emits
    REVERSED: kfs [ke..ks], times (ke-kf)/|rate| — the engine's
    Anim_PlayOnce with a negative timestep decrements anim.time from
    the END keyframe to the START (anim.c:236-263), so the reversed
    sample order with positive ascending times is the exact visual law."""
    if rate < 0:
        kfs = list(range(ke, ks - 1, -1))
        times = np.array([(ke - kf) / (-rate) for kf in kfs],
                         dtype=np.float32)
    else:
        kfs = list(range(ks, ke + 1))
        times = np.array([(kf - ks) / rate for kf in kfs], dtype=np.float32)
    tra, rot = {}, {}
    for b in range(1, base.bone_count):
        ti, ri = base.tra_idx[b], base.rot_idx[b]
        if ti >= 0:
            outs = []
            for kf in kfs:
                buf, off = frame_offset(base, map_bytes, kf)
                t0 = off + ti * 3
                tv = [struct.unpack_from("<b", buf, t0 + i)[0]
                      for i in range(3)]
                tv = [v << base.scale_log2 for v in tv]
                if ti == 0:
                    tv[1] -= base.root_y_offset   # anim.c:142-145
                outs.append([float(x) for x in
                             engine_to_gltf(np.array(tv, dtype=np.float64))])
            tra[b] = np.array(outs, dtype=np.float32)
        if ri >= 0:
            outs = []
            for kf in kfs:
                buf, off = frame_offset(base, map_bytes, kf)
                r0 = off + base.translation_bone_count * 3 + ri * 9
                m9 = [struct.unpack_from("<b", buf, r0 + i)[0]
                      for i in range(9)]
                m9 = [v << 5 for v in m9]        # anim.c:160-161
                q = _quat_from_conjugated(m9)
                outs.append([float(x) for x in q])
            rot[b] = np.array(outs, dtype=np.float32)
    return {"times": times, "tra": tra, "rot": rot}


# ----------------------------------------------------------------------------
# the HERO.glb map-ANM embed (the GLB-only source) + the disk fallback
# ----------------------------------------------------------------------------

def load_map_anims(hero_path, anim_dir):
    """{fileName: bytes} — the HERO chara GLB's extras.chara.mapAnims[]
    embed first (the owner's GLB-only law; the W113 ripper embed), the
    input/anim/ disk file as fallback. The 5 zero-byte slots are absent
    from both (documented, not silently dropped)."""
    out = {}
    if hero_path and os.path.isfile(hero_path):
        d = open(hero_path, "rb").read()
        clen, ctype = struct.unpack_from("<II", d, 12)
        if ctype != CHUNK_JSON:
            raise SystemExit("FATAL: %s: no JSON chunk" % hero_path)
        js = json.loads(d[20:20 + clen].decode("utf-8"))
        ch = (js.get("scenes") or [{}])[0].get("extras", {}).get("chara", {})
        for ent in (ch.get("mapAnims") or {}).get("files", []):
            fn, b64 = ent.get("file"), ent.get("bytes")
            if fn and b64:
                out[fn] = base64.b64decode(b64)
    if anim_dir and os.path.isdir(anim_dir):
        for fn in sorted(os.listdir(anim_dir)):
            if fn.upper().endswith(".ANM") and fn not in out:
                p = os.path.join(anim_dir, fn)
                if os.path.isfile(p):
                    out[fn] = open(p, "rb").read()
    return out


# ----------------------------------------------------------------------------
# the GLB reader/writer (the ripper's own container law —
# ipd2gltf.GltfBuilder.write_glb + glbs_extras_refresh.py read_glb/
# serialize_json: separators (",",":"), space-pad to 4)
# ----------------------------------------------------------------------------

def read_glb(path):
    """(json, bin_bytes, json_dialect) — the dialect is the file's OWN
    ensure_ascii mode, asserted by the round-trip below."""
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack_from("<III", d, 0)
    if magic != GLTF_MAGIC:
        raise SystemExit("%s: not a GLB" % path)
    off = 12
    js_b = None
    bin_b = None
    while off < total:
        clen, ctype = struct.unpack_from("<II", d, off)
        off += 8
        if ctype == CHUNK_JSON:
            js_b = d[off:off + clen]
        elif ctype == CHUNK_BIN:
            bin_b = d[off:off + clen]
        off += clen
    if js_b is None:
        raise SystemExit("%s: no JSON chunk" % path)
    js = json.loads(js_b.decode("utf-8"))
    # the file's own dialect — the pre-modification round-trip gate (the
    # 5 ER/HU vintages serialize with ensure_ascii=True; everything else
    # with the ripper's ensure_ascii=False)
    dialect = None
    for mode in (False, True):
        rt = json.dumps(js, separators=(",", ":"),
                        ensure_ascii=mode).encode("utf-8")
        pad = (4 - len(rt) % 4) % 4
        if rt + b" " * pad == js_b:
            dialect = mode
            break
    if dialect is None:
        raise SystemExit("%s: JSON does not round-trip in either dialect "
                         "- refusing" % path)
    return js, bin_b, dialect


def serialize_json(js, dialect):
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=dialect
                    ).encode("utf-8")
    pad = (4 - len(jb) % 4) % 4
    return jb + b" " * pad


# ----------------------------------------------------------------------------
# the emission
# ----------------------------------------------------------------------------

def room_overlay(js):
    sh1x = (js.get("scenes") or [{}])[0].get("extras", {}).get("SH1X", {})
    ov = (sh1x.get("env") or {}).get("overlay") or \
        (sh1x.get("mapData") or {}).get("overlay")
    return ov


def emit_room(path, js, bin_b, dialect, overlay, map_file, map_bytes,
              base, tables, decode_cache):
    """Append the overlay's kf-ranged rows as standard animations.
    Returns (report-dict, new_js, new_bin). The pre-existing BIN bytes and
    every pre-existing JSON value stay untouched — additions only."""
    rows = tables[overlay.lower()]
    # the emittable rows: a kf RANGE + rate != 0 (the W113 chara law — the
    # kfStart-less blend rows and the rate-0 static rows carry no samples
    # of their own; every such row is REPORTED, never silently dropped;
    # W188 (GLB2): the negative-rate reverse-play rows now EMIT as
    # reversed clips — the owner's ALL-animations law)
    emit_rows, skipped = [], []
    for r in rows:
        if r["kfStart"] == "ANM_NO_VALUE" or r["kfEnd"] == "ANM_NO_VALUE":
            skipped.append((r, "no kf range"))
            continue
        ks, ke = int(r["kfStart"]), int(r["kfEnd"])
        if r["rate"] == 0:
            skipped.append((r, "rate 0 (static row class)"))
            continue   # W188 (GLB2): the NEGATIVE rates now emit as
        # REVERSED clips (decode_row's W188 branch — the engine's
        # reverse-play law, anim.c:236-263); 0 rows in the 43 overlay
        # tables today, the law alignment only
        if ke < ks:
            skipped.append((r, "kfEnd < kfStart"))
            continue
        if ks < 0:
            skipped.append((r, "negative kf"))
            continue
        emit_rows.append(r)

    # the status is the row's unique identity among a table's kf-ranged
    # rows (asserted — the rowname and the decode cache key on it)
    sts = [r["status"] for r in emit_rows]
    assert len(set(sts)) == len(sts), \
        "overlay %s: duplicate status among kf-ranged rows %r" % \
        (overlay, sorted(s for s in sts if sts.count(s) > 1))

    # the per-row decode (cached per overlay row — every room of one
    # overlay shares the exact same samples)
    decoded = {}
    for r in emit_rows:
        ks, ke = int(r["kfStart"]), int(r["kfEnd"])
        key = (overlay.lower(), r["status"], ks, ke, r["rate"])
        if key not in decode_cache:
            decode_cache[key] = decode_row(base, map_bytes, ks, ke,
                                           r["rate"])
        decoded[r["status"]] = decode_cache[key]

    # the ORIGINAL counts (captured BEFORE any mutation — the self-check
    # and the report need the pre-emission sizes; js's lists are aliased)
    orig = {"nodes": len(js["nodes"]), "accessors": len(js["accessors"]),
            "bufferViews": len(js["bufferViews"]),
            "sceneNodes": list(js["scenes"][0].get("nodes", [])),
            "buffers": json.loads(json.dumps(js.get("buffers", []))),
            "jsonBytes": serialize_json(js, dialect),
            "keyOrder": list(js.keys()),
            "binBytes": len(bin_b) if bin_b else 0}

    # ---- the rig hierarchy (Anim_BonesInit parent chain, anim.c:31-69;
    # bone 0 = the engine's game-driven actor root, identity, no channel) --
    children = {b: [] for b in range(base.bone_count)}
    for b in range(1, base.bone_count):
        children[max(0, base.parents[b])].append(b)
    bone_children = {}
    for b in range(1, base.bone_count):
        bone_children[b] = [c for c in children[b] if c >= 1]

    new_js = {}
    for k in js.keys():
        new_js[k] = js[k]
        if k == "buffers" and "animations" not in js:
            new_js["animations"] = []
    if "animations" in js:
        new_js["animations"] = js["animations"]

    nodes = new_js["nodes"]
    accessors = new_js["accessors"]
    views = new_js["bufferViews"]
    buffers = new_js["buffers"]
    animations = new_js["animations"]
    scene_nodes = new_js["scenes"][0].setdefault("nodes", [])

    # ---- the appended BIN region (the existing bytes preserved verbatim;
    # new blobs appended after 4-byte alignment — the _add_view law) ------
    app = bytearray()
    if bin_b:
        app_base = len(bin_b)
    else:
        app_base = 0

    def add_view(blob):
        while len(app) % 4:
            app.extend(b"\0")
        off = app_base + len(app)
        app.extend(blob)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(blob)})
        return len(views) - 1

    def add_acc(arr, atype, name):
        view = add_view(np.ascontiguousarray(arr, dtype="<f4").tobytes())
        accessors.append({"bufferView": view, "componentType": 5126,
                          "count": int(arr.shape[0]), "type": atype,
                          "name": name})
        return len(accessors) - 1

    ov = overlay                       # e.g. "MAP0_S01"
    emitted = []
    for r in emit_rows:
        pb = {"anm_play_once": "once", "anm_play_loop": "loop",
              "anm_blend_linear": "blend"}.get(r["playback"],
                                               r["playback"])
        rowname = "st%d_%s" % (r["status"], pb)
        aname = "%s_%s" % (ov, rowname)
        d = decoded[r["status"]]

        # the rig: the root (bone 0 — the engine's game-driven actor root,
        # identity, no channel) + bones 1..17 (the channel targets), the
        # parents VERBATIM from the base bind poses
        bone_node = {}
        for b in range(1, base.bone_count):
            bone_node[b] = len(nodes)
            nd = {"name": "%s_rig_%s_b%d" % (ov, rowname, b)}
            if bone_children[b]:
                nd["children"] = [None]     # filled after the loop
            nodes.append(nd)
        for b in range(1, base.bone_count):
            if bone_children[b]:
                nodes[bone_node[b]]["children"] = [bone_node[c]
                                                   for c in bone_children[b]]
        rig_root_children = [bone_node[b] for b in range(1, base.bone_count)
                             if max(0, base.parents[b]) == 0]
        nodes.append({"name": "%s_rig_%s" % (ov, rowname),
                      "children": rig_root_children})
        rig_root = len(nodes) - 1
        scene_nodes.append(rig_root)

        # the samplers (the chara idiom: one times accessor per row, shared
        # by every channel; per-bone translation then rotation). W118
        # anim-spec: the glTF 2.0 §5.23 law — the samplers ride the
        # animation's OWN samplers[] array, channel.sampler is the INTEGER
        # index into it (the owner's directive: "the glbs should be viewable
        # through a standard gltf viewer without modification" — an
        # inline-object channel.sampler is NOT spec form and three.js
        # GLTFLoader rejects the whole GLB on it); identical
        # (input, output, interpolation) triples dedup to ONE sampler entry.
        t_acc = add_acc(d["times"], "SCALAR", "%s_t" % aname)
        channels, samplers, smp_of = [], [], {}
        def _sampler(inp, out):
            key = (inp, out, "LINEAR")
            if key not in smp_of:
                smp_of[key] = len(samplers)
                samplers.append({"input": inp, "output": out,
                                 "interpolation": "LINEAR"})
            return smp_of[key]
        for b in range(1, base.bone_count):
            if b in d["tra"]:
                o_acc = add_acc(d["tra"][b], "VEC3", "%s_b%d_t" % (aname, b))
                channels.append({"sampler": _sampler(t_acc, o_acc),
                                 "target": {"node": bone_node[b],
                                            "path": "translation"}})
            if b in d["rot"]:
                o_acc = add_acc(d["rot"][b], "VEC4", "%s_b%d_r" % (aname, b))
                channels.append({"sampler": _sampler(t_acc, o_acc),
                                 "target": {"node": bone_node[b],
                                            "path": "rotation"}})
        animations.append({
            "name": aname,
            "samplers": samplers,
            "channels": channels,
            "extras": {"SH1X": {"mapRow": {
                "file": map_file,
                "overlay": overlay,
                "status": r["status"],
                "playback": r["playback"],
                "rate": r["rate"],
                "kfStart": int(r["kfStart"]),
                "kfEnd": int(r["kfEnd"]),
                # W188 (GLB2): the reverse-play marker — a negative-rate
                # row's clip rides REVERSED sample order (the engine's
                # negative timestep, anim.c:236-263)
                **({"reverse": True} if r["rate"] < 0 else {}),
            }}},
        })
        emitted.append(aname)

    # ---- the buffer bookkeeping (BIN-less rooms gain their first chunk) --
    if bin_b:
        buffers[0]["byteLength"] = app_base + len(app)
    else:
        buffers.append({"byteLength": app_base + len(app)})
    new_bin = (bin_b or b"") + bytes(app)

    rep = {
        "room": os.path.basename(path),
        "overlay": overlay,
        "mapFile": map_file,
        "mapBytes": len(map_bytes) if map_bytes is not None else 0,
        "rowsTotal": len(rows),
        "rowsEmitted": len(emit_rows),
        "rowsSkipped": [{"status": r["status"], "why": why}
                        for r, why in skipped],
        "animations": emitted,
        "nodesAdded": len(nodes) - orig["nodes"],
        "kfSamples": sum(int((decoded[r["status"]]["times"]).shape[0])
                         for r in emit_rows),
        "binBytesAdded": len(app),
        "jsonBytesAdded": len(serialize_json(new_js, dialect)) -
            len(orig["jsonBytes"]),
        "orig": orig,
    }
    return rep, new_js, new_bin


# ----------------------------------------------------------------------------
# the write (temp + atomic rename; re-parsed after write)
# ----------------------------------------------------------------------------

def strip_additions(new_js, orig):
    """The pre-write self-check's strip: remove every addition and
    re-serialize — must equal the original JSON bytes (the in-place
    appends leave the original list tails as the untouched prefix)."""
    stripped = {}
    for k in orig["keyOrder"]:
        stripped[k] = new_js[k]
    stripped["nodes"] = new_js["nodes"][:orig["nodes"]]
    stripped["accessors"] = new_js["accessors"][:orig["accessors"]]
    stripped["bufferViews"] = new_js["bufferViews"][:orig["bufferViews"]]
    stripped["buffers"] = orig["buffers"]
    stripped["scenes"] = [dict(new_js["scenes"][0],
                              nodes=orig["sceneNodes"])]
    return stripped


def write_glb(path, new_js, new_bin, dialect, orig):
    """Serialize + the pre-write self-check + the atomic write + the
    post-write re-parse. Returns the final byte total."""
    js_b = serialize_json(new_js, dialect)
    # the self-check: strip the additions -> the ORIGINAL JSON chunk bytes
    # (orig["jsonBytes"] was captured before any mutation — the emit
    # mutates the parsed dicts in place, so the original must be the
    # pristine bytes, not the aliased object)
    stripped = strip_additions(new_js, orig)
    if serialize_json(stripped, dialect) != orig["jsonBytes"]:
        raise SystemExit("%s: self-check failed (strip != original)" % path)
    total = 12 + 8 + len(js_b) + (8 + len(new_bin) if new_bin else 0)
    out = struct.pack("<III", GLTF_MAGIC, 2, total)
    out += struct.pack("<II", len(js_b), CHUNK_JSON) + js_b
    if new_bin:
        out += struct.pack("<II", len(new_bin), CHUNK_BIN) + new_bin
    tmp = path + ".rowanims.tmp"
    with open(tmp, "wb") as f:
        f.write(out)
        f.flush()
        os.fsync(f.fileno())
    # the post-write re-parse (validate the container + the animations)
    d = open(tmp, "rb").read()
    magic, ver, tot = struct.unpack_from("<III", d, 0)
    if magic != GLTF_MAGIC or tot != len(out):
        os.unlink(tmp)
        raise SystemExit("%s: re-parse failed" % path)
    off = 12
    seen_json = seen_bin = False
    while off < tot:
        clen, ctype = struct.unpack_from("<II", d, off)
        off += 8
        if ctype == CHUNK_JSON:
            seen_json = True
            chk = json.loads(d[off:off + clen].decode("utf-8"))
        elif ctype == CHUNK_BIN:
            seen_bin = True
        off += clen
    if not seen_json or (new_bin and not seen_bin):
        os.unlink(tmp)
        raise SystemExit("%s: re-parse chunk check failed" % path)
    if not chk.get("animations"):
        os.unlink(tmp)
        raise SystemExit("%s: re-parse found no animations" % path)
    os.replace(tmp, path)
    return total


# ----------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=_TOOL_DESC)
    ap.add_argument("glb", nargs="+", help="room GLB(s) or a directory")
    ap.add_argument("--hero", default=os.path.join(ROOT, "glbs_chara",
                                                   "HERO.glb"),
                    help="the Harry chara GLB (the map ANM byte source)")
    ap.add_argument("--base", default=os.path.join(ROOT, "input", "anim",
                                                   "HB_BASE.ANM"),
                    help="HB_BASE.ANM (the bone tables + base keyframes)")
    ap.add_argument("--anim-dir", default=os.path.join(ROOT, "input", "anim"),
                    help="the disk fallback for map ANM files")
    ap.add_argument("--decomp", default=DEC,
                    help="silent-hill-decomp root (the e_MapIdx/FILE enum "
                         "overlay->file law)")
    ap.add_argument("--write", action="store_true",
                    help="write (default: dry-run report only)")
    ap.add_argument("--rooms", default=None,
                    help="comma-separated room names to restrict to")
    ap.add_argument("--json-out", default=None,
                    help="write the emission report JSON here")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    tables, registry = parse_map_infos(
        os.path.join(ROOT, "src", "sh1_anm_map_infos.h"))
    base = BaseAnm(open(args.base, "rb").read())
    map_anims = load_map_anims(args.hero, args.anim_dir)

    paths = []
    for g in args.glb:
        if os.path.isdir(g):
            paths += sorted(os.path.join(g, f) for f in os.listdir(g)
                            if f.endswith(".glb"))
        else:
            paths.append(g)
    if args.rooms:
        want = set(args.rooms.split(","))
        paths = [p for p in paths if os.path.basename(p)[:-4] in want]
    if not paths:
        raise SystemExit("no room GLBs selected")

    overlay_files = {}
    decode_cache = {}
    reports = []
    for path in paths:
        room = os.path.basename(path)[:-4]
        js, bin_b, dialect = read_glb(path)
        if js.get("animations"):
            # the idempotence guard: a room that already carries animations
            # (this wave's own prior pass over an interrupted run, or any
            # future emission) is NEVER double-emitted - skipped loudly
            log.info("%s: already carries %d animations - skipped (no "
                     "double emission)", room, len(js["animations"]))
            continue
        ov = room_overlay(js)
        if not ov:
            log.warning("%s: no overlay binding - skipped", room)
            continue
        ol = ov.lower()
        if ol not in tables:
            log.warning("%s: overlay %s has no table - skipped", room, ov)
            continue
        if ov not in overlay_files:
            overlay_files[ov] = overlay_own_file(ov, registry, args.decomp)
        map_file = overlay_files[ov]
        raw = map_anims.get(map_file)
        map_bytes = raw if (raw is not None and
                            len(raw) >= base.keyframe_data_size) else None
        if map_bytes is None:
            log.warning("%s: map ANM %s not staged/zero-byte - the rows "
                        "decode the BASE file with the no-map-block clamp "
                        "law (sh1_anm.c:2228-2231, :335-343)", room,
                        map_file)
        rep, new_js, new_bin = emit_room(
            path, js, bin_b, dialect, ov, map_file, map_bytes, base,
            tables, decode_cache)
        orig = rep.pop("orig")
        if args.write:
            total = write_glb(path, new_js, new_bin, dialect, orig)
            rep["bytes"] = total
            rep["binPreserved"] = orig["binBytes"]
            log.info("%s: %d rows emitted, %d kf samples, %d B BIN, "
                     "%d B JSON -> WROTE %d B", room, rep["rowsEmitted"],
                     rep["kfSamples"], rep["binBytesAdded"],
                     rep["jsonBytesAdded"], total)
            log.debug("%s: overlay %s via %s", room, ov, map_file)
        else:
            log.info("%s: %d rows (%d skipped) would emit, %d kf samples, "
                     "%d B BIN, %d B JSON (dry run)", room,
                     rep["rowsEmitted"], len(rep["rowsSkipped"]),
                     rep["kfSamples"], rep["binBytesAdded"],
                     rep["jsonBytesAdded"])
        reports.append(rep)

    tot = {
        "rooms": len(reports),
        "rows": sum(r["rowsEmitted"] for r in reports),
        "kfSamples": sum(r["kfSamples"] for r in reports),
        "binBytes": sum(r["binBytesAdded"] for r in reports),
        "jsonBytes": sum(r["jsonBytesAdded"] for r in reports),
    }
    log.info("TOTAL: %d rooms, %d animations, %d kf samples, %.2f MB BIN + "
             "%.2f MB JSON", tot["rooms"], tot["rows"], tot["kfSamples"],
             tot["binBytes"] / 1e6, tot["jsonBytes"] / 1e6)
    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump({"summary": tot, "rooms": reports}, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
