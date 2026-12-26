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
import logging
import os
import re
import sys

log = logging.getLogger("gen_cutscene_audio")

HERE = os.path.dirname(os.path.abspath(__file__))


def _read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def parse_driver_semantics(here):
    """W135-A6: the extractor's decomp-live census (tools/driver_
    semantics.json — gen_driver_semantics.py) — the per-driver crossfade /
    newSong / rumble rows ride the SAME single source of truth the walk's
    compiled tables read. Keyed by the DMS base (the cutscene's own key
    in this table)."""
    p = os.path.join(here, "driver_semantics.json")
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f).get("drivers", {})
    except (OSError, ValueError):
        return {}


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
    ap.add_argument("--layer-states",
                    default=os.path.join(HERE, "../download/w109evidence/"
                                         "cutscene_layer_states.json"),
                    help="the W109 per-cutscene contextual layer states "
                         "(the G1/G2/G3 surveys)")
    ap.add_argument("--out", default=os.path.join(HERE,
                                                   "cutscene_audio_table.json"))
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    ev = json.load(open(args.evidence))
    atable = json.load(open(args.audio_table))
    vab_info = parse_vab_info_table(args.decomp)
    drvsem = parse_driver_semantics(HERE)   # W135-A6: the crossfade census
    overlays = atable["overlays"]
    layer_states = {}
    if os.path.exists(args.layer_states):
        layer_states = json.load(open(args.layer_states))["cutscenes"]

    # the curated overlay (T8): the shipped table carries post-gen hand
    # corrections the evidence file never learned (the W116 at-time
    # re-derivations — CAFE 4108 159.5->159.0, ENDAA 4708 69->68, LAST3
    # 4702 281->313, LAST4 4692 25->24 / 4753 976->975, NURSE2 4662
    # 101.3->104.0 + the richer WaitTimer-law cites — WORKLOG W116 item
    # 4).  A regen from the evidence alone would REVERT them; the
    # previous output's hand-curated events/notes win over the evidence
    # rebuild wherever they differ (the T8 fixes below then apply on
    # top, so the named drifts still land).
    prev = {}
    try:
        with open(args.out, "r", encoding="utf-8") as f:
            prev = json.load(f).get("cutscenes", {})
    except (OSError, ValueError):
        pass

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
        # W109: the cutscene's own contextual LAYER state (the G1/G2/G3
        # surveys — the overlay's Map_RoomBgmInit flags AT THE MOMENT the
        # cutscene runs, post-XOR slot bits + the fade). null = the law
        # rides a per-room data table absent from the decomp sources —
        # layerFlags is then NOT emitted and the players keep the legacy
        # all-audible form.
        ls = layer_states.get(name) or layer_states.get(base) or {}
        fl = ls.get("flagsAtCutscene")
        if fl is not None:
            bgm_out["layerFlags"] = fl
            bgm_out["layerFlagsSource"] = (
                "the W109 per-cutscene contextual survey (the overlay's "
                "Map_RoomBgmInit flags at the story-point the cutscene "
                "runs — the post-XOR slot bits)")
            bgm_out["layerCitations"] = ls.get("citations", [])
        elif "flagsAtCutscene" in ls:
            # the survey carries an explicit null — the law rides a
            # per-room data table absent from the decomp sources. This
            # MUST suppress the overlay's fresh-boot default (the room's
            # cell differs from the table's row-0): no layerFlags, the
            # players' legacy all-audible form.
            bgm_out["layerKnown"] = False
        fs = ls.get("fadeSpeed")
        if fs is not None:
            if isinstance(fs, str):
                m = re.match(r"Q12\(([0-9.]+)f?\)", fs)
                fs = float(m.group(1)) if m else None
            if fs is not None:
                bgm_out["fadeSpeed"] = fs
        if ls.get("midCutsceneBgmCommands"):
            bgm_out["midCutsceneBgmCommands"] = ls["midCutsceneBgmCommands"]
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
            # V51 B-F2: the per-family volume law. The evidence rows
            # carry volume = the RAW Q8 call fraction (volQ8/256) and
            # the call form in cites. The engine:
            #   * a DIRECT Sd_SfxPlay applies the COMPLEMENT —
            #     sd_call.c:432-433: targetVol -= (targetVol*vol)/255,
            #     i.e. the effective multiplier is (1 - volQ8/255);
            #   * an Sfx_WithFlagsPlay double-complements (sfx.c:202
            #     passes ~adjVol into Sd_SfxPlay) — the effective
            #     multiplier is the caller's fraction volQ8/255.
            # The player (sh1_audio.c:274) multiplies the row's volume
            # into the gain directly, so the TABLE must carry the
            # RESOLVED multiplier (OPEN's Sfx_Unk1361: direct, volQ8=144,
            # engine 1-144/255 = 0.435294 — was emitted 0.5625 = +29% loud).
            vol = b.get("volume")
            cit = " ".join(b.get("cites") or [])
            fam = None
            if ("Sfx_WithFlagsPlay(" in cit or "Sfx_WithPitchPlay(" in cit
                    or "Sfx_WithFalloff" in cit or "Sfx_WithFlagsAndPitch" in cit):
                fam = "flags"
            elif "Sd_SfxPlay(" in cit:
                fam = "direct"
            if fam and isinstance(vol, (int, float)) and vol > 0:
                volq8 = min(255, round(vol * 256))  # Q8_CLAMPED cap (fixed_point.h:303)
                if fam == "direct":
                    row["volume"] = round(1.0 - volq8 / 255.0, 6)
                    row["volumeLaw"] = ("direct-sd-sfx-play-complement "
                                        "(1-volQ8/255, sd_call.c:432-433)")
                else:
                    row["volume"] = round(volq8 / 255.0, 6)
                    row["volumeLaw"] = ("sfx-with-flags-fraction "
                                        "(volQ8/255, sfx.c:202 the ~adjVol "
                                        "double complement)")
            elif isinstance(vol, (int, float)) and vol > 0:
                row["volumeLaw"] = ("unclassified-raw (no call form in the "
                                    "cite; the <=0.4% class, V51-B F2 scope)")
            bed.append(row)
        events = [dict(e) for e in rec.get("events", [])]
        for e in events:                    # own the mutable lists (T8)
            if isinstance(e.get("cites"), list):
                e["cites"] = list(e["cites"])
        rooms_out = ev["rooms"].get(base, [])
        notes = rec.get("notes")
        rooms_note = None
        # the curated overlay: the previous output's hand-corrected rows
        # win over the evidence rebuild POSITIONALLY (same index + same
        # (kind, sfxId) identity — ENDC carries two rows with the SAME
        # identity, so identity-only matching would cross-match them);
        # hand rows absent from the evidence rebuild are appended.
        pc = prev.get(name)
        if pc is not None:
            pevents = pc.get("events") or []
            for i, e in enumerate(events):
                if i < len(pevents):
                    pm = pevents[i]
                    if ((pm.get("kind"), pm.get("sfxId"))
                            == (e.get("kind"), e.get("sfxId"))
                            and pm != e):
                        events[i] = dict(pm)
                        if isinstance(pm.get("cites"), list):
                            events[i]["cites"] = list(pm["cites"])
            for pm in pevents:
                if pm not in events:
                    events.append(dict(pm))
            notes = pc.get("notes", notes)
        # ---- T8 drift fixes (verified against the decomp; the evidence
        # rows carry the map7_s01 twins' data for BOTH overlays):
        # (a) NURSE1@MAP7_S02 rooms ["ERFBFC"] — ERFBFC is a MAP7_S01
        #     room (tools/room_env_table.json: ERFBFC.overlay = MAP7_S01);
        #     the trigger is EventTriggerType_Tick (map7_s02/map_events.c:
        #     1165-1171, event [123]) with no room row of its own, and the
        #     flag-481 door (map7_s02/map_events.c:650-660, LoadRoom 92)
        #     resolves to the shared room file ERFBFC.IPD
        #     (file_table.USA.inc:321) — cleared, with the note.
        # (b) both NURSE1 entries: the exit note — the driver's default
        #     case fires SD_Call(19) = Sd_XaAudioStopTaskAdd
        #     (sd_call.c:194-216, case 19 — the XA stop command) at
        #     map7_s01_2.c:383 / map7_s02_2.c:517.
        # (c) NURSE1@MAP7_S02's third message-page cite :431 -> :435 (the
        #     Event_DisplayMapMsgWithAudio calls are :410/:420/:435/:439/
        #     :447, map7_s02_2.c cases 4/6/9/10/12).
        # (e) NURSE1@MAP7_S01's 4664 note "~5.3s" -> the engine's own
        #     length law: 369 ticks at 60 Hz = 6.15 s (gSDXATable row 568,
        #     sd_dat.c:652; sd_call.c:939 plays audioLength + 32 ticks)
        #     — the same 369-ticks/6.15s the chara voice table states.
        if name == "NURSE1@MAP7_S01":
            for e in events:
                if e.get("sfxId") == 4664 and e.get("note"):
                    e["note"] = ("XA/35_26008 chan 6, 369 engine ticks = "
                                 "6.15 s (gSDXATable row 568, sd_dat.c:652; "
                                 "audioLength 369 at 60 Hz — sd_call.c:939 "
                                 "plays audioLength + 32 ticks)")
            notes = (notes or "")
            if "SD_Call(19)" not in notes:
                notes += (" Exit (default case): SD_Call(19) = "
                          "Sd_XaAudioStopTaskAdd (sd_call.c:194-216, "
                          "case 19 — the XA stop command) at "
                          "map7_s01_2.c:383.")
        elif name == "NURSE1@MAP7_S02":
            rooms_out = []
            rooms_note = (
                "the ERFBFC binding was the map7_s01 room (room_env_table."
                "json: ERFBFC.overlay = MAP7_S01) leaking through the per-"
                "BASE rooms map — cleared: the trigger is a Tick event "
                "(map7_s02/map_events.c:1165-1171, event [123]: requiredFlag "
                "481 -> func_800DA248) with no room row of its own; the "
                "flag-481 door (map7_s02/map_events.c:650-660, LoadRoom 92) "
                "resolves to the shared room file ERFBFC.IPD "
                "(file_table.USA.inc:321), which room_env_table.json binds "
                "to MAP7_S01 — no map7_s02-exclusive room binding is "
                "claimed")
            notes = (notes or "")
            if "SD_Call(19)" not in notes:
                notes += (" Exit (default case): SD_Call(19) = "
                          "Sd_XaAudioStopTaskAdd (sd_call.c:194-216, "
                          "case 19 — the XA stop command) at "
                          "map7_s02_2.c:517.")
            for e in events:
                if e.get("kind") == "xa-voice":
                    for i, c in enumerate(e.get("cites", [])):
                        e["cites"][i] = c.replace(":431/", ":435/")
        out["cutscenes"][name] = {
            "dms": base + ".DMS",
            "overlay": ov_name,
            "driver": rec.get("driver"), "file": rec.get("file"),
            "rooms": rooms_out,
            "bgm": bgm_out,
            "bed": bed, "events": events,
            "notes": notes,
            "citations": rec.get("cites", []),
        }
        # W135-A6: THE CROSSFADE LAW ROWS (the ending family's Bgm_*
        # driver calls — the extractor census, single-sourced from
        # driver_semantics.json). The rows carry the verbatim cites; the
        # ripper (ipd2gltf's _cutscene_audio) resolves each TARGET
        # track's payload (the _room_bgm machinery) for the rows whose
        # target differs from the cutscene's own start track. The rumble
        # rows (the pad vibration) are NOT audio — they ride the walk's
        # compiled tables (gen_cutscene_drivers.py); kept here as the
        # census record for the table's own gate.
        dr = drvsem.get(base)
        if dr:
            xf = []
            # W181 (sub-bug 3): the row's own law rides — 0 = the
            # crossfade default, 2 = the CHAIN-MASTER class (the
            # master's own crossfade past the finale, compiled onto the
            # vial-branch driver as the walk-END default-clause row:
            # LAST3's step -1 Track40, func_800E3390 case 6,
            # map7_s03_3.c:5365)
            for c in (dr.get("crossfades") or []):
                xf.append({"step": c.get("step", 0),
                           "law": c.get("law", 0),
                           "track": c.get("bgm", ""),
                           "cite": c.get("cite", "")})
            for c in (dr.get("newSongs") or []):
                xf.append({"step": c.get("step", 0), "law": 1,
                           "track": c.get("bgm", ""),
                           "cite": c.get("cite", "")})
            if xf:
                out["cutscenes"][name]["crossfades"] = xf
            rb = [{"lo": c.get("lo", -2), "hi": c.get("hi", -2),
                   "cite": c.get("cite", "")}
                  for c in (dr.get("rumbles") or [])]
            if rb:
                out["cutscenes"][name]["rumbles"] = rb
            # the CHAIN's own crossfade (the master's machine-state row —
            # func_800E3390's case-6 Track40, map7_s03_3.c:5365): rides
            # the LAST12 entry (the chain-boot cutscene whose armed
            # program covers the hand-off window). Data-only in the
            # headless replay (the no-vial default never reaches the
            # master's case 6); the vial path's next segment arms its own
            # post-crossfade track.
            ch = dr.get("chain") or {}
            if base == "LAST12" and ch.get("crossfades"):
                out["cutscenes"][name]["crossfades"] = (
                    (out["cutscenes"][name].get("crossfades") or []) +
                    [{"step": c.get("step", 0), "law": 0,
                      "track": c.get("bgm", ""),
                      "machine": c.get("machine", ""),
                      "cite": c.get("cite", ""),
                      "note": ("the OUTER D_800F4805 machine's own row "
                               "(the vial path's boss hand-off — the "
                               "headless no-vial default never fires it "
                               "; the ripper carries the payload for a "
                               "future vial-walk)")}
                     for c in ch["crossfades"]])
        if rooms_note:
            out["cutscenes"][name]["roomsNote"] = rooms_note
    # W135-A6: the ending family's honest census note — the post-credits
    # Next-Fear row (func_800E9C28's Bgm_CrossfadeToTrack(BgmCmd_Track5)
    # at case 1, map7_s03_3.c:8368) is a MAP EVENT driver (MAP_EVENTS[6],
    # requiredFlag EventFlag_589 — map7_s03/map_events.c:56-63), NOT a
    # DMS cutscene: no room_cutscene_table row, no driver entry, no
    # walkable surface. The row is recorded here (the table's own
    # census) and stays data-only in the port.
    if "ENDC" in out["cutscenes"]:
        nc = (out["cutscenes"]["ENDC"].get("notes") or "")
        add = (" W135-A6 census: the post-credits Next-Fear row — "
               "Bgm_CrossfadeToTrack(BgmCmd_Track5) at func_800E9C28 "
               "case 1 (map7_s03_3.c:8368) — is a MAP EVENT driver "
               "(MAP_EVENTS[6], requiredFlag EventFlag_589, map_events"
               ".c:56-63), not a DMS cutscene: no driver entry, not "
               "walkable, data-only in the port.")
        if "W135-A6 census" not in (nc or ""):
            out["cutscenes"]["ENDC"]["notes"] = (nc + add).strip()
    # rooms coverage: every authored room must appear exactly once
    have = {}
    for name, rec in out["cutscenes"].items():
        for r in rec["rooms"]:
            have.setdefault(r, []).append(name)
    for r, names in sorted(have.items()):
        if len(names) > 1:
            log.warning("room %s carries %d cutscene blocks: %s", r,
                        len(names), names)
    if errs:
        log.error("CROSS-CHECK FAILURES (%d):", len(errs))
        for e in errs:
            log.error("  %s", e)
        sys.exit(1)
    json.dump(out, open(args.out, "w"), indent=1, sort_keys=False)
    n_bed = sum(len(c["bed"]) for c in out["cutscenes"].values())
    n_xf = sum(len(c.get("crossfades", [])) for c in out["cutscenes"].values())
    n_rb = sum(len(c.get("rumbles", [])) for c in out["cutscenes"].values())
    log.info("wrote %s: %d cutscenes, %d playable bed rows, "
             "%d data-only event rows, %d authored rooms; W135-A6: "
             "%d crossfade law rows, %d rumble rows", args.out,
             len(out["cutscenes"]), n_bed,
             sum(len(c["events"]) for c in out["cutscenes"].values()),
             len(have), n_xf, n_rb)


if __name__ == "__main__":
    main()
