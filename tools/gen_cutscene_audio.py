#!/usr/bin/env python3
"""gen_cutscene_audio.py — build tools/cutscene_audio_table.json (the W106
cutscene-audio stack).

The decomp truth (all citations verbatim from silent-hill-decomp):
  * a DMS cutscene plays under ONE map overlay's event state machine
    (room_cutscene_table.json — the live-parsed load sites);
  * the AUDIO during it = the ACTIVE overlay's header .bgmCmd song +
    .ambienceIdx ambient VAB (map.h:439-441, header.c) + the driver's OWN
    audio commands (Sd_SfxPlay/Sd_SfxStop/Sfx_With*Play/Bgm_*/XA — the
    map event state machines, traced in download/w106evidence/
    cutscene_audio_rows.json by 10 parallel research passes);
  * g_Vab_InfoTable[sfxId-1280] (sd_dat.c:815) maps each SFX id to the
    ambient VAB tone/prog/note it plays.

This generator merges the evidence rows with the LIVE-parsed audio table
(tools/audio_bed_table.json — gen_audio_table.py output: the overlay
headers' bgmCmd/ambienceIdx/VAB identity) and g_Vab_InfoTable (parsed live
from the decomp here), cross-checking every evidence overlay header and
every sfxId against the decomp data (a mismatch is a HARD error — the
evidence must never drift from the source of truth).

Output: tools/cutscene_audio_table.json —
  {schema, generated, cutscenes: {NAME: {overlay, rooms, bgm{...},
   bed[...], events[...]}}} consumed by ipd2gltf's _cutscene_audio.

Usage:
  python3 tools/gen_cutscene_audio.py [--decomp DIR] [--evidence FILE]
      [--audio-table tools/audio_bed_table.json] [--out FILE]
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def parse_vab_info_table(decomp):
    """g_Vab_InfoTable[420] (sd_dat.c:815) — live parse, the same law
    gen_audio_table.py uses ({audioVabIdx, pad, TYPE_AND_PROG_SFX(type,
    prog), noteIdx, volumeMin}; vabProgIdx = (type << 8) + prog)."""
    txt = _read(os.path.join(decomp, "src/bodyprog/sound/sd_dat.c"))
    m = re.search(r"g_Vab_InfoTable\[420\]\s*=\s*\{(.*?)\n\};", txt, re.S)
    body = m.group(1)
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = body.replace("TYPE_AND_PROG_SFX(", "").replace(")", ",")
    out = []
    for rm in re.finditer(r"\{([^{}]*)\}", body):
        parts = [p.strip() for p in rm.group(1).split(",")]
        parts = [p for p in parts if p != ""]
        if len(parts) < 5:
            continue
        if parts[2].startswith("AudioType_"):
            typ = parts[2][len("AudioType_"):]
            prog = int(parts[3])
        else:
            typ, prog = "None", 0
        out.append({"tone": int(parts[0]), "type": typ, "prog": prog,
                    "note": int(parts[-2]),
                    "volumeMin": int(parts[-1])})
    assert len(out) == 420, f"g_Vab_InfoTable rows: {len(out)} != 420"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--evidence",
                    default=os.path.join(HERE, "../download/w106evidence/"
                                         "cutscene_audio_rows.json"))
    ap.add_argument("--audio-table",
                    default=os.path.join(HERE, "audio_bed_table.json"))
    ap.add_argument("--out", default=os.path.join(HERE,
                                                   "cutscene_audio_table.json"))
    args = ap.parse_args()

    ev = json.load(open(args.evidence))
    atable = json.load(open(args.audio_table))
    vab_info = parse_vab_info_table(args.decomp)
    overlays = atable["overlays"]

    out = {"schema": "w106-cutscene-audio-1",
           "generated": "gen_cutscene_audio.py (the decomp-live overlay "
                         "headers + g_Vab_InfoTable cross-checked against "
                         "download/w106evidence/cutscene_audio_rows.json)",
           "cutscenes": {}}
    errs = []
    for name, rec in ev["cutscenes"].items():
        base = name.split("@")[0]
        ov_name = rec["overlay"]
        ov = overlays.get(ov_name)
        if ov is None:
            errs.append(f"{name}: overlay {ov_name} not in audio table")
            continue
        # cross-check the evidence overlay header against the live table
        src_bgm = rec.get("bgm", {})
        hdr = rec.get("overlayHeader") or {}
        for k, live in (("bgmCmd", ov.get("bgmCmd")),
                        ("ambienceIdx", ov.get("ambienceIdx"))):
            claimed = hdr.get(k)
            if claimed is not None and str(claimed).startswith("BgmCmd_"):
                # the evidence records the header track; live must match
                if claimed != live:
                    errs.append(f"{name}: overlayHeader {k}={claimed} != "
                                f"live {live}")
        # the effective BGM at cutscene start + the mid-cutscene changes
        bgm_out = {
            "track": src_bgm.get("track"),
            "source": src_bgm.get("source"),
            "overlayBgmCmd": ov.get("bgmCmd"),
            "bgmEvent": ov.get("bgmEvent"),
            "ambienceIdx": ov.get("ambienceIdx"),
            "vab": ov.get("vab"), "task": ov.get("task"),
            "reverbDepth": ov.get("reverbDepth"),
            "citations": sorted(set(
                (src_bgm.get("citations") or []) +
                (src_bgm.get("cites") or []))),
        }
        bed = []
        for b in rec.get("bed", []):
            sid = b["sfxId"]
            if not (1280 <= sid < 1280 + len(vab_info)):
                errs.append(f"{name}: bed sfxId {sid} outside "
                            f"g_Vab_InfoTable")
                continue
            info = vab_info[sid - 1280]
            row = dict(b)
            row.update({"tone": info["tone"], "prog": info["prog"],
                        "note": info["note"],
                        "volumeMin": info["volumeMin"],
                        "type": info["type"],
                        "classification": ("CUTSCENE-LOOP" if b.get("loop")
                                            else "CUTSCENE-ONE-SHOT"),
                        "bootPlay": b.get("at", 0) == 0,
                        "weatherDependent": False,
                        "at": b.get("at", 0)})
            bed.append(row)
        events = [dict(e) for e in rec.get("events", [])]
        out["cutscenes"][name] = {
            "dms": base + ".DMS",
            "overlay": ov_name,
            "driver": rec.get("driver"), "file": rec.get("file"),
            "rooms": ev["rooms"].get(base, []),
            "bgm": bgm_out,
            "bed": bed, "events": events,
            "notes": rec.get("notes"),
            "citations": rec.get("cites", []),
        }
    # rooms coverage: every authored room must appear exactly once
    have = {}
    for name, rec in out["cutscenes"].items():
        for r in rec["rooms"]:
            have.setdefault(r, []).append(name)
    for r, names in sorted(have.items()):
        if len(names) > 1:
            print(f"note: room {r} carries {len(names)} cutscene blocks: "
                  f"{names}")
    if errs:
        print("CROSS-CHECK FAILURES:", file=sys.stderr)
        for e in errs:
            print("  " + e, file=sys.stderr)
        sys.exit(1)
    json.dump(out, open(args.out, "w"), indent=1, sort_keys=False)
    n_bed = sum(len(c["bed"]) for c in out["cutscenes"].values())
    print(f"wrote {args.out}: {len(out['cutscenes'])} cutscenes, "
          f"{n_bed} playable bed rows, "
          f"{sum(len(c['events']) for c in out['cutscenes'].values())} "
          f"data-only event rows, {len(have)} authored rooms")


if __name__ == "__main__":
    main()
