#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audio_bed_corpus_audit.py — W114-AU2 the ambient-audio E2E census + gap report.

The AU2 audit script (a NEW test under tools/tests/; READ-ONLY on src/ and
tools/*.py — this file only READS the corpus, the tables and the decomp).

WHAT IT DOES (run from the PoC root):

  1. THE BED CENSUS (glbs_all/*.glb, JSON chunk only): which rooms carry
     SH1X.audio, which carry a non-empty SH1X.audio.bed (with voices: the
     byte-exact raw vagBytes + the decoded wav + the replay metadata), which
     carry SH1X.audio.vab — and since W118 whether that block carries the
     RAW PAYLOAD (vabBytes: the byte-exact .VAB bank, base64 — the whole
     SFX bank the engine loads for the room's overlay) or is metadata-only
     (name/sha256/ps/ts/vs/mvol/fileSize, NO payload bytes — the pre-W118
     form, now only when the rip's SND dir was absent at rip time), the
     events rows (data-only under the default --audio bed conversion) and
     the cutscene blocks.

  2. THE GAME-LAW CROSS-CHECK (silent-hill-decomp, ground truth):
     every map's header.c .ambienceIdx -> g_AmbienceTaskLoad (song_control.c
     :38-44) -> the SD task -> g_AudioData[task-160] (sd_call.c:1296,
     audio_data.USA.inc) -> the per-map ambient VAB name/size. The GLB's
     SH1X.audio.src/SH1X.audio.vab metadata must match the law field-for-
     field (ambienceIdx, task, vab name, fileSize).

  3. THE BED GAP SWEEP (the AU2 independent re-derivation): sweep every
     src/maps/*/map code file for the ambient-SFX play wrappers
     (SD_Call / Sd_SfxPlay) cross-referenced with the loop evidence
     (Sd_SfxStop / Sd_SfxAttributesUpdate / Sfx_WithFalloff* per-frame
     updates), resolved through g_Vab_InfoTable (sd_dat.c:815,
     sfxId - Sfx_Base = 1280, sd_call.c:419) to AudioType_Ambient rows.
     Every such loop-evidenced ambient SFX that is in NEITHER
     tools/audio_bed_table.json's bed rows NOR its event rows for that
     overlay is a GAP: the game plays a looping ambient source there that
     the GLB cannot reproduce (no bed row, no payload).

  4. THE CHARA VOICELINE COMPLETENESS (glbs_chara/*.glb): count the
     embedded chara.voices lines, the payload law per line (xaBytes /
     wav / wav44 / sectors), the data-only lines, decode the embedded
     wav44 payloads' RMS/peak (non-silence), and cross-check against
     tools/chara_voice_table.json (the 21-site / 18-line decomp sweep +
     the ending-credits song note).

  5. THE BYTE-EXACTNESS SPOT CHECK: one bed voice's vagBytes re-read from
     the rip's own VAB file (input/SND/<name>.VAB, the engine's own address
     law: vh = 0xA20 + ps*0x200, addr = vh + sum(sizes[:vag])*8,
     len = sizes[vag]*8) — byte-for-byte. Skipped silently when the SND
     root is absent.

Emits tools/tests/audio_bed_corpus_audit_report.json and prints the summary
numbers. Exits non-zero only on a corpus/table/decomp parse failure (the
gap report itself is data, not a gate).

Usage:
    python3 tools/tests/audio_bed_corpus_audit.py
        [--decomp ../silent-hill-decomp] [--snd-root input/SND]
        [--out tools/tests/audio_bed_corpus_audit_report.json]
"""
import argparse
import base64
import collections
import glob
import json
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))          # tools/tests
ROOT = os.path.dirname(os.path.dirname(HERE))              # PoC root

SFX_BASE = 1280          # sd_call.c:419: audioIdx = sfxId - Sfx_Base
PLAY_KINDS = {"SD_Call", "Sd_SfxPlay"}
LOOP_KINDS = {"Sd_SfxStop", "Sd_SfxAttributesUpdate",
              "Sfx_WithFalloffAndPitchPlay", "Sfx_WithFalloffPlay"}


def _read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


# ---------------------------------------------------------------------------
# GLB JSON chunk parse (12-byte header + chunk len + 4-byte type + JSON)
# ---------------------------------------------------------------------------
def glb_json(path):
    with open(path, "rb") as fh:
        d = fh.read()
    if len(d) < 20 or d[16:20] != b"JSON":
        raise ValueError(f"{path}: not a GLB JSON chunk")
    jlen = struct.unpack("<I", d[12:16])[0]
    return json.loads(d[20:20 + jlen])


def room_audio(path):
    """scenes[0].extras.SH1X.audio of one room GLB (or None)."""
    j = glb_json(path)
    scenes = j.get("scenes") or [{}]
    extras = (scenes[0].get("extras") if scenes else None) or {}
    return ((extras.get("SH1X") or {}).get("audio")), j


# ---------------------------------------------------------------------------
# decomp parsing (all verbatim-table laws; mirrors gen_audio_table.py)
# ---------------------------------------------------------------------------
def parse_decomp(decomp):
    """g_AmbienceTaskLoad + g_AudioData + the per-map header ambienceIdx."""
    text = _read(os.path.join(decomp, "src/bodyprog/sound/song_control.c"))
    m = re.search(r"g_AmbienceTaskLoad\[40\]\s*=\s*\{(.*?)\};", text, re.S)
    if not m:
        raise RuntimeError("g_AmbienceTaskLoad not found (song_control.c)")
    tasks = [int(v, 0) for v in re.findall(r"\b\d+\b", m.group(1))]
    if len(tasks) != 40:
        raise RuntimeError("g_AmbienceTaskLoad: expected 40 values")

    inc = os.path.join(decomp, "include/bodyprog/sound/audio_data.USA.inc")
    if not os.path.exists(inc):
        inc = os.path.join(decomp, "include/bodyprog/sound/audio_data.JAP0.inc")
    rows = []
    for mm in re.finditer(
            r"(?:/\*\s*(?P<name>\S+)?\s*\*/)?\s*\{\s*(?:AudioType_(?P<typ>\w+)"
            r"|(?P<zero>0))\s*,\s*(?P<pad>-?\d+)\s*,\s*(?P<voff>\d+)\s*,"
            r"\s*(?P<size>\d+)\s*,\s*(?P<foff>\d+)\s*,?\s*\}", _read(inc)):
        rows.append({"name": mm.group("name"),
                    "vagDataOffset": int(mm.group("voff")),
                    "fileSize": int(mm.group("size"))})

    headers = {}
    maps_dir = os.path.join(decomp, "src/maps")
    for ov in sorted(os.listdir(maps_dir)):
        hp = os.path.join(maps_dir, ov, "header.c")
        if not os.path.isfile(hp):
            continue
        hm = re.search(r"\.ambienceIdx\s*=\s*(-?\d+)", _read(hp))
        headers[ov.upper()] = int(hm.group(1)) if hm else None
    return tasks, rows, headers


def parse_vab_info(decomp):
    """g_Vab_InfoTable (sd_dat.c:815): sfxId-1280 -> (tone, type, prog,
    note, volumeMin)."""
    text = _read(os.path.join(decomp, "src/bodyprog/sound/sd_dat.c"))
    m = re.search(r"g_Vab_InfoTable\[420\]\s*=\s*\{(.*?)\n\};", text, re.S)
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    body = body.replace("TYPE_AND_PROG_SFX(", "").replace(")", ",")
    out = []
    for rm in re.finditer(r"\{([^{}]*)\}", body):
        parts = [p.strip() for p in rm.group(1).split(",") if p.strip()]
        if len(parts) < 5:
            continue
        typ = parts[2][len("AudioType_"):] if parts[2].startswith("AudioType_") else "None"
        out.append({"tone": int(parts[0]), "type": typ, "prog": int(parts[3]) if typ != "None" else 0,
                    "note": int(parts[-2]), "volumeMin": int(parts[-1])})
    if len(out) != 420:
        raise RuntimeError("g_Vab_InfoTable: expected 420 rows")
    return out


def parse_sfx_ids(decomp):
    text = _read(os.path.join(decomp, "include/bodyprog/sound/sfx_ids.h"))
    return {m.group(1): int(m.group(2))
            for m in re.finditer(r"(Sfx_\w+)\s*=\s*(\d+)", text)}


def sweep_ambient_calls(decomp, sfx_ids, vab_info):
    """Per-overlay ambient-type SFX usage in the map code: which wrappers
    (play/stop/update) touch which Sfx id, with file:line citations."""
    amb_ids = {SFX_BASE + i for i, r in enumerate(vab_info) if r["type"] == "Ambient"}
    calls = collections.defaultdict(lambda: collections.defaultdict(set))
    cites = collections.defaultdict(lambda: collections.defaultdict(list))
    maps_dir = os.path.join(decomp, "src/maps")
    for ov in sorted(os.listdir(maps_dir)):
        d = os.path.join(maps_dir, ov)
        if not os.path.isdir(d) or ov == "common":
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".c"):
                continue
            path = os.path.join(d, fn)
            ln = 0
            for line in open(path, errors="replace"):
                ln += 1
                for mm in re.finditer(
                        r"\b(SD_Call|Sd_SfxStop|Sd_SfxAttributesUpdate"
                        r"|Sfx_WithFalloff\w*|Sd_SfxPlay|Sd_SfxWithPitchPlay"
                        r"|Sd_LastSfxStop)\s*\(\s*(Sfx_\w+)", line):
                    kind, name = mm.group(1), mm.group(2)
                    if name in sfx_ids and sfx_ids[name] in amb_ids:
                        calls[ov][name].add(kind)
                        cites[ov][name].append(f"{fn}:{ln}")
    return calls, cites


# ---------------------------------------------------------------------------
# WAV measurement (the AU2 non-silence / distortion surface)
# ---------------------------------------------------------------------------
def wav_stats(blob):
    """RIFF PCM16 (mono or stereo) -> {ch, rate, n, rms, peak, fs, fsRun}."""
    if blob[:4] != b"RIFF":
        return None
    off, ch, rate, data = 12, 0, 0, None
    while off + 8 <= len(blob):
        cid = blob[off:off + 4]
        sz = struct.unpack("<I", blob[off + 4:off + 8])[0]
        body = blob[off + 8:off + 8 + sz]
        if cid == b"fmt ":
            ch = struct.unpack("<H", body[2:4])[0]
            rate = struct.unpack("<I", body[4:8])[0]
        elif cid == b"data":
            data = body
        off += 8 + sz + (sz & 1)
    if data is None or not ch:
        return None
    n = len(data) // 2
    s = struct.unpack("<%dh" % n, data)
    fs = sum(1 for x in s if abs(x) >= 32767)
    run = best = 0
    for x in s:
        if abs(x) >= 32767:
            run += 1
            best = max(best, run)
        else:
            run = 0
    rms = math.sqrt(sum(float(x) * x for x in s) / n) if n else 0.0
    return {"ch": ch, "rate": rate, "n": n,
            "rms": round(rms, 1), "peak": max((abs(x) for x in s), default=0),
            "fsSamples": fs, "fsPct": round(100.0 * fs / n, 4) if n else 0.0,
            "fsRun": best}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decomp", default=os.path.join(
        os.path.dirname(ROOT), "silent-hill-decomp"))
    ap.add_argument("--snd-root", default=os.path.join(ROOT, "input", "SND"))
    ap.add_argument("--out", default=os.path.join(HERE,
                     "audio_bed_corpus_audit_report.json"))
    args = ap.parse_args(argv)

    report = {"schema": "w114-au2-audio-bed-audit-1", "sections": {}}
    problems = []

    # ---- 1. THE BED CENSUS -------------------------------------------------
    # empty-corpus FATAL: with glbs_all absent/empty the census (and every
    # downstream section) is vacuous, and the old control flow ran on to
    # the spot check, which deref'd `name` unassigned — the ~line-586
    # UnboundLocalError.  Bail out loudly instead (cf. rowanims_test's
    # "FATAL: no GLBs").
    glb_paths = sorted(glob.glob(os.path.join(ROOT, "glbs_all", "*.glb")))
    if not glb_paths:
        print(f"FATAL: empty corpus — no *.glb under "
              f"{os.path.join(ROOT, 'glbs_all')}; the bed census is vacuous "
              "without it")
        return 1
    rooms = {}
    bed_rooms, bed_rows_total, bed_voices_total = [], 0, 0
    vab_meta_rooms, vab_payload_rooms = [], 0
    events_rooms, cutscene_rooms, bgm_rooms = [], [], []
    overlay_rooms = collections.defaultdict(list)
    for path in glb_paths:
        name = os.path.basename(path)
        try:
            aud, j = room_audio(path)
        except Exception as e:
            problems.append(f"{name}: GLB parse failed: {e}")
            continue
        if aud is None:
            problems.append(f"{name}: NO SH1X.audio block")
            rooms[name] = None
            continue
        src = aud.get("src") or {}
        bed = aud.get("bed") or []
        ev = aud.get("events") or []
        cs = aud.get("cutscenes") or {}
        vab = aud.get("vab") or {}
        ov = (src.get("overlay") or "").upper()
        overlay_rooms[ov].append(name)
        rows = {"overlay": ov, "ambienceIdx": src.get("ambienceIdx"),
                "task": src.get("task"),
                "vab": {"name": vab.get("name"), "sha256": vab.get("sha256"),
                        "ps": vab.get("ps"), "ts": vab.get("ts"),
                        "vs": vab.get("vs"), "mvol": vab.get("mvol"),
                        "fileSize": vab.get("fileSize"),
                        # W118: the RAW PAYLOAD (vabBytes — the byte-exact
                        # .VAB bank) vs the pre-W118 metadata-only form
                        "payload": base64.b64decode(vab["vabBytes"])
                        if vab.get("vabBytes") else None},
                "bedRows": len(bed), "bedVoices": 0,
                "eventsRows": len(ev), "cutsceneBlocks": len(cs),
                "bgm": 1 if aud.get("bgm") else 0}
        for b in bed:
            vs = b.get("voices") or []
            rows["bedVoices"] += len(vs)
            bed_voices_total += len(vs)
            for v in vs:
                if not v.get("vagBytes"):
                    problems.append(f"{name}: bed voice sfxId {b.get('sfxId')}"
                                    " lacks vagBytes")
                if not v.get("wav"):
                    problems.append(f"{name}: bed voice sfxId {b.get('sfxId')}"
                                    " lacks wav")
        bed_rows_total += len(bed)
        if bed:
            bed_rooms.append(name)
        if vab:
            vab_meta_rooms.append(name)
            if vab.get("vabBytes"):
                vab_payload_rooms += 1
                vb = base64.b64decode(vab["vabBytes"])
                # W118: the payload must be the whole bank — the fsize law
                # (g_AudioData[task-160].fileSize, the header's own size)
                if vb[:4] not in (b"pVAB", bytes((0x70, 0x42, 0x41, 0x56))):
                    problems.append(f"{name}: vab.vabBytes bad magic")
                elif len(vb) != vab.get("fileSize"):
                    problems.append(
                        f"{name}: vab.vabBytes {len(vb)} != fileSize "
                        f"{vab.get('fileSize')} — a truncated bank")
            elif "vabBytes" in vab or "payload" in vab:
                vab_payload_rooms += 1
        if ev:
            events_rooms.append(name)
        if cs:
            cutscene_rooms.append(name)
        if aud.get("bgm"):
            bgm_rooms.append(name)
        rooms[name] = rows
    census = {
        "glbs": len(rooms),
        "withAudioBlock": sum(1 for r in rooms.values() if r),
        "withBed": len(bed_rooms), "bedRows": bed_rows_total,
        "bedVoices": bed_voices_total,
        "withVabMeta": len(vab_meta_rooms),
        "withVabPayload": vab_payload_rooms,
        "withEventsRows": len(events_rooms),
        "withCutsceneBlocks": len(cutscene_rooms),
        "withBgm": len(bgm_rooms),
        "overlays": len(overlay_rooms),
        "bedFormat": ("dual law: vagBytes = raw 4-bit SPU-ADPCM blocks "
                      "base64 (byte-exact game payload) + wav = decoded "
                      "PCM16 mono WAV base64 + the replay metadata "
                      "(sampleRate 44100*pitch/0x1000, adsr, loop, mode, "
                      "pan, gain)"),
    }
    report["sections"]["census"] = census
    print("== BED CENSUS ==")
    for k in ("glbs", "withAudioBlock", "withBed", "bedRows", "bedVoices",
              "withVabMeta", "withVabPayload", "withEventsRows",
              "withCutsceneBlocks", "withBgm", "overlays"):
        print(f"   {k}: {census[k]}")

    # ---- 2. THE GAME-LAW CROSS-CHECK --------------------------------------
    law_ok = law_bad = 0
    law_mismatch = collections.Counter()
    voff_note = []
    if os.path.isdir(args.decomp):
        tasks, ad_rows, headers = parse_decomp(args.decomp)
        for name, row in rooms.items():
            if not row:
                continue
            ov = row["overlay"]
            if ov not in headers:
                law_mismatch["overlay-without-decomp-header"] += 1
                continue
            ai = headers[ov]
            task = tasks[ai] if 0 <= ai < 40 else 0
            ad = ad_rows[task - 160] if 160 <= task < 160 + len(ad_rows) else None
            exp = {"ambienceIdx": ai, "task": task,
                   "name": ad["name"] if ad else None,
                   "fileSize": ad["fileSize"] if ad else None}
            got = {"ambienceIdx": row["ambienceIdx"], "task": row["task"],
                   "name": row["vab"]["name"], "fileSize": row["vab"]["fileSize"]}
            if got == {k: (exp[k] if exp[k] is not None else got[k]) for k in exp}:
                law_ok += 1
            else:
                law_bad += 1
                for k in exp:
                    if got[k] != exp[k]:
                        law_mismatch[k] += 1
            if ad and row["vab"]["ps"] is not None:
                ps = row["vab"]["ps"]
                if 0xA20 + ps * 0x200 != ad["vagDataOffset"]:
                    voff_note.append({"room": name, "overlay": ov,
                                       "vab": ad["name"],
                                       "vabPsHeader": ps,
                                       "lawVagDataOffset": ad["vagDataOffset"],
                                       "vabBodyOff": 0xA20 + ps * 0x200})
        report["sections"]["law"] = {
            "checked": law_ok + law_bad, "match": law_ok,
            "mismatch": law_bad, "mismatchFields": dict(law_mismatch),
            "vabHeaderVsVagDataOffsetDivergence": voff_note,
            "note": ("the ripper follows the VAB file's OWN header ps "
                     "(the bank law) for the bed payload extraction; the "
                     "g_AudioData vagDataOffset divergence is informational "
                     "(the game's own table vs the file header)"),
        }
        print("== GAME-LAW CROSS-CHECK ==")
        print(f"   checked {law_ok + law_bad} GLBs vs header.c .ambienceIdx"
              f" -> g_AmbienceTaskLoad -> g_AudioData: {law_ok} match,"
              f" {law_bad} mismatch {dict(law_mismatch)}")
        print(f"   vab-header-vs-vagDataOffset divergence (ps law vs the "
              f"game table): {len(voff_note)} GLBs "
              f"({sorted(set(n['overlay'] for n in voff_note))})")
    else:
        print("== GAME-LAW CROSS-CHECK: SKIPPED (no decomp at %s) =="
              % args.decomp)

    # ---- 3. THE BED GAP SWEEP ---------------------------------------------
    gap = {}
    gap_rooms = 0
    if os.path.isdir(args.decomp):
        tbl_path = os.path.join(ROOT, "tools", "audio_bed_table.json")
        tbl = json.load(open(tbl_path))
        bed_ids = collections.defaultdict(set)
        ev_ids = collections.defaultdict(set)
        tbl_rooms = collections.defaultdict(list)
        for r, v in tbl["rooms"].items():
            ov = (v.get("overlay") or "").upper()
            tbl_rooms[ov].append(r)
            for b in v.get("bed", []):
                bed_ids[ov].add(b.get("sfxId"))
            for e in v.get("events", []):
                ev_ids[ov].add(e.get("sfxId"))
        sfx_ids = parse_sfx_ids(args.decomp)
        vab_info = parse_vab_info(args.decomp)
        calls, cites = sweep_ambient_calls(args.decomp, sfx_ids, vab_info)
        for ov, sfxs in sorted(calls.items()):
            ovc = ov.upper()
            covered = bed_ids.get(ovc, set()) | ev_ids.get(ovc, set())
            for sname, kinds in sorted(sfxs.items()):
                k = set(kinds)
                if not (k & PLAY_KINDS) or not (k & LOOP_KINDS):
                    continue
                sid = sfx_ids[sname]
                if sid in covered:
                    continue
                # room-level: every room of this overlay whose bed lacks sid
                hit_rooms = [r for r in tbl_rooms.get(ovc, [])
                             if sid not in {b.get("sfxId")
                                            for b in tbl["rooms"][r].get("bed", [])}]
                entry = gap.setdefault(ovc, {"roomsInOverlay": len(tbl_rooms.get(ovc, [])),
                                             "missingSfx": []})
                entry["missingSfx"].append({
                    "sfx": sname, "sfxId": sid,
                    "evidence": sorted(k & (PLAY_KINDS | LOOP_KINDS)),
                    "citations": cites[ov][sname][:3],
                    "roomsWithoutIt": len(hit_rooms),
                    "rooms": hit_rooms,
                })
                gap_rooms += len(hit_rooms)
        report["sections"]["bedGap"] = {
            "law": ("SD_Call/Sd_SfxPlay of an AudioType_Ambient sfx with "
                    "Sd_SfxStop / Sd_SfxAttributesUpdate / "
                    "Sfx_WithFalloff* per-frame evidence (a looping "
                    "ambient source) that is in neither the table's bed "
                    "nor its event rows"),
            "overlays": gap, "gapRoomEntries": gap_rooms,
        }
        print("== BED GAP SWEEP (the game plays a looping ambient SFX there; "
              "the GLB carries no bed row for it) ==")
        for ov in sorted(gap):
            ms = gap[ov]["missingSfx"]
            print(f"   {ov}: {len(ms)} sfx "
                  f"({', '.join(str(m['sfxId']) for m in ms)}), "
                  f"{gap[ov]['roomsInOverlay']} rooms in overlay, "
                  f"{sum(m['roomsWithoutIt'] for m in ms)} room-sfx gaps; "
                  f"e.g. {ms[0]['citations'][0]}")
        print(f"   TOTAL: {len(gap)} overlays, {gap_rooms} room-level gaps")

    # ---- 4. THE CHARA VOICELINE COMPLETENESS -------------------------------
    vtot = vpayload = vdataonly = 0
    speakers = collections.Counter()
    rms_bad = []
    payload_fields = collections.Counter()
    for path in sorted(glob.glob(os.path.join(ROOT, "glbs_chara", "*.glb"))):
        name = os.path.basename(path)
        j = glb_json(path)
        scenes = j.get("scenes") or [{}]
        ch = ((scenes[0].get("extras") or {}).get("chara") or {})
        for v in ch.get("voices") or []:
            vtot += 1
            speakers[v.get("speaker")] += 1
            pl = v.get("payload")
            if not pl:
                vdataonly += 1
                continue
            vpayload += 1
            for f in ("xaBytes", "wav", "wav44"):
                if pl.get(f):
                    payload_fields[f] += 1
            if pl.get("wav44"):
                st = wav_stats(base64.b64decode(pl["wav44"]))
                if st is None or st["n"] == 0 or st["rms"] <= 0.0:
                    rms_bad.append(name)
                v["__w44stats"] = st
            if pl.get("xaBytes"):
                xb = base64.b64decode(pl["xaBytes"])
                if len(xb) % 2304:
                    problems.append(f"{name}: xaBytes not sector-multiple")
    # the decomp expectation
    vt = json.load(open(os.path.join(ROOT, "tools", "chara_voice_table.json")))
    exp_lines = vt["counts"]["lines"]
    exp_sites = len({s.get("cite") for c in vt["charas"].values()
                    for l in c["lines"] for s in l.get("sites", [])
                    if s.get("cite")})
    emb = []
    for path in sorted(glob.glob(os.path.join(ROOT, "glbs_chara", "*.glb"))):
        j = glb_json(path)
        scenes = j.get("scenes") or [{}]
        ch = ((scenes[0].get("extras") or {}).get("chara") or {})
        for v in ch.get("voices") or []:
            emb.append((v.get("sfxEnum"), v.get("sfxId")))
    exp = sorted((l["sfxEnum"], l["sfxId"]) for c in vt["charas"].values()
                 for l in c["lines"])
    embu = sorted(set(emb))
    missing = [x for x in set(exp) if x not in set(emb)]
    extra = [x for x in embu if x not in set(exp)]
    report["sections"]["charaVoices"] = {
        "glbs": len(glob.glob(os.path.join(ROOT, "glbs_chara", "*.glb"))),
        "voicesEmbedded": vtot, "withPayload": vpayload,
        "dataOnly": vdataonly, "speakers": dict(speakers),
        "payloadFields": dict(payload_fields),
        "table": {"charas": vt["counts"]["charas"], "lines": exp_lines,
                  "sites": exp_sites},
        "linesMissingFromGLBs": [list(x) for x in missing],
        "linesExtraInGLBs": [list(x) for x in extra],
        "silentPayloads": rms_bad,
        "note": ("row 562 (Sfx_XaAudio562) rides data-only BY DESIGN — "
                 "the ending-credits song (payloadNote in HERO.glb); "
                 "wav44 is the player-consumed 44100 Hz zigzag form "
                 "(cdrom.cpp:2192-2237), xaBytes the raw sound-group "
                 "bytes (the vagBytes twin law)"),
    }
    print("== CHARA VOICELINES ==")
    print(f"   embedded lines: {vtot} ({vpayload} with payload, "
          f"{vdataonly} data-only) in "
          f"{len(glob.glob(os.path.join(ROOT, 'glbs_chara', '*.glb')))} GLBs")
    print(f"   table expectation: {exp_lines} lines / {exp_sites} sites; "
          f"missing: {[m[1] for m in missing] or 'none'}; "
          f"extra: {extra or 'none'}")
    print(f"   payload law: {dict(payload_fields)}; silent wav44 payloads: "
          f"{rms_bad or 'none'}")

    # ---- 5. THE BYTE-EXACTNESS SPOT CHECK ----------------------------------
    byteexact = "skipped (SND root absent)"
    bed_rooms_sorted = sorted(bed_rooms)
    # empty-corpus FATAL hardening: `name` binds only inside the sample
    # branch below; with no bed rooms (or no SND root) the trailing prints
    # used to deref it unassigned — the ~line-586 UnboundLocalError — or
    # silently pick up section 4's stale chara-voiceline `name`.  Bind it
    # None and skip the sample prints instead.
    name = None
    if bed_rooms_sorted and os.path.isdir(args.snd_root):
        name = bed_rooms_sorted[len(bed_rooms_sorted) // 2]
        try:
            aud, _ = room_audio(os.path.join(ROOT, "glbs_all", name))
            v = aud["bed"][0]["voices"][0]
            vab = aud["vab"]
            vabfile = vab["name"]
            if not vabfile.upper().endswith(".VAB"):
                vabfile += ".VAB"
            f = open(os.path.join(args.snd_root, vabfile), "rb").read()
            vh = 0xA20 + vab["ps"] * 0x200
            sizes = struct.unpack_from("<256H", f, 0x820 + vab["ps"] * 0x200)
            addr = vh + sum(sizes[:v["vag"]]) * 8
            n = sizes[v["vag"]] * 8
            raw = base64.b64decode(v["vagBytes"])
            byteexact = "OK" if (f[addr:addr + n] == raw and n == len(raw)) else \
                        f"FAILED ({vab['name']} vag {v['vag']}: {n} vs {len(raw)})"
            if byteexact != "OK":
                problems.append(f"{name}: bed vagBytes byte check {byteexact}")
            # W118: the RAW VAB PAYLOAD check — the embedded vabBytes must
            # be the disc file's first fsize bytes (the engine's own
            # file-size law: g_AudioData[task-160].fileSize; the disc image
            # pads past it) — the whole-bank twin of the vagBytes check.
            vabexact = "absent (no vabBytes — pre-W118 metadata-only)"
            if vab.get("vabBytes"):
                vb = base64.b64decode(vab["vabBytes"])
                fs = vab.get("fileSize")
                vabexact = "OK" if (vb == f[:fs] and fs == len(vb)) else \
                    f"FAILED ({vab['name']}: {len(vb)} vs {fs})"
                if vabexact != "OK":
                    problems.append(
                        f"{name}: vab.vabBytes whole-bank byte check {vabexact}")
        except Exception as e:
            byteexact = f"failed: {e}"
    if byteexact != "OK" and byteexact != "skipped (SND root absent)":
        problems.append(f"{name}: bed vagBytes byte check {byteexact}")
    report["sections"]["byteExact"] = {
        "sample": name if bed_rooms_sorted else None,
        "vagBytesVsVabFile": byteexact,
        # W118: the whole-bank check rides the same sample room
        "vabBytesVsVabFile": vabexact if bed_rooms_sorted and
        os.path.isdir(args.snd_root) else "skipped (SND root absent)",
        "law": ("vh = 0xA20 + ps*0x200; addr = vh + sum(sizes[:vag])*8; "
                "len = sizes[vag]*8 (the engine's own size table at "
                "0x820+ps*0x200); the W118 whole-bank law: vabBytes == "
                "the disc .VAB's first fileSize bytes "
                "(g_AudioData[task-160].fileSize)"),
    }
    if name:
        print(f"== BED vagBytes BYTE-EXACTNESS (sample {name}): {byteexact} ==")
        print(f"== VAB PAYLOAD BYTE-EXACTNESS (the whole-bank law, sample "
              f"{name}): "
              f"{report['sections']['byteExact']['vabBytesVsVabFile']} ==")
    else:
        print("== BED vagBytes BYTE-EXACTNESS: SKIPPED (no bed-room sample "
              "to spot-check) ==")

    report["problems"] = problems
    with open(args.out, "w") as fh:
        json.dump(report, fh, indent=1, sort_keys=True)
    print(f"\nreport: {args.out}")
    print(f"problems: {len(problems)}" + (f" ({problems[:5]})" if problems else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
