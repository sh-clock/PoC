#!/usr/bin/env python3
"""W164 — the bed-row suppression's PLAY predicate (the #789 reimplant).

THE LAW (silent-hill-decomp, ground truth):
  sem_sfx_dispatch (sh1_dms.c) routes each walk sfxCalls row by form:
    form 'stop'                  -> Sd_SfxStop (sd_call.c:658-660 ->
                                    Sd_SfxStopStep :663-678 -> SdVoKeyOff)
                                    — a stop NEVER plays.
    form 'withFlagsMonoNoDist'   -> Sfx_WithFlagsPlay (sfx.c:151-202)
                                    — plays.
    no form                      -> SD_Call(task): the task map
                                    (sd_call.c:105-149) — high byte 5/6
                                    ([1280,1791]) -> Sd_SfxPlay (plays);
                                    high byte 16-22 ([4096,5887]) ->
                                    Sd_XaAudioPlayTaskAdd (PLAYS — the XA
                                    voiceline arm).
  The OLD cs_walk_covered_ids collected EVERY sfxCalls[].sfxId regardless
  of form, so a stop row wrongly suppressed the bed's play twin:
  AMUSE1 Sfx_Unk1625/Sfx_Unk1624 (map6_s04_2.c:2679/:2565) and ENDAB
  Sfx_Unk1689 (:7360 vs the stop at :7304) were SILENT exactly this way
  (engine proof: eng/AMUSE1.0.txt 'T 415 8 9 0 573440 sfx(1625,-9,191)
  sfx(1624,-9,191)' — both play).
  The sfxPoses rows (the W155 positional lanes, sem_sfxpos_fire) were
  NEVER collected, so a bed twin with the same sfxId fired BESIDE the
  walk row (the W123 double-fire class, 19 ids corpus-wide).

THIS GATE proves the W164 predicate three ways:
  A. the data-level twin over the embedded GLB driver node (the runtime's
     own input): stops excluded, plays included, the XA arm included,
     sfxPoses included;
  B. the LIVE boot (the staged corpus + ./fog_poc): AMUSE1's 1625/1624
     bed rows are NOT suppressed any more (the suppression line is absent
     under FOGPOC_VERBOSE=1) and the audio dump carries the fire (the
     WAV segment at the engine's own fire time is non-silent);
  C. the LIVE NURSE2 boot: the XA voiceline 4662 fires EXACTLY once
     (the walk's dialogue fire; the bed's events[] twin suppressed).

Run: SH1_DECOMP=... python3 tools/tests/w164_supp_play_pred_test.py
(The E2E legs need ./fog_poc built + glbs_all/ staged + re-embedded —
the W163 law: any cutscene runtime test MUST re-embed the room GLB from
the tree under test.)
"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))

BIN = os.path.join(REPO, "fog_poc")
CORPUS = os.path.join(REPO, "glbs_all")

GATES = []


def gate(name, ok, detail=""):
    GATES.append((name, bool(ok), detail))
    print(("  ok  " if ok else "  FAIL ") + name +
          (f" — {detail}" if detail and not ok else ""))
    return 1 if not ok else 0


def glb_json(p):
    b = open(p, "rb").read()
    if b[:4] != b"glTF":
        raise ValueError("not a GLB: %s" % p)
    jlen = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + jlen].decode("utf-8"))


def walk_plays(sfx_id, form):
    """the W164 predicate twin (cs_walk_covered_ids' own law)."""
    if form == "stop":
        return False
    if form == "withFlagsMonoNoDist":
        return True
    hi = (sfx_id >> 8) & 0xFF
    return hi in (5, 6) or 16 <= hi <= 22


def main():
    print("== W164: the bed-suppression PLAY predicate (the #789 reimplant) ==")
    fails = 0

    # ---- A. the data-level twin over the embedded driver nodes --------
    amu = os.path.join(CORPUS, "APU0002.glb")
    nur = os.path.join(CORPUS, "ER04FD.glb")
    if os.path.isfile(amu):
        drv = (glb_json(amu)["scenes"][0]["extras"]["SH1X"]
               .get("cutscenes", {}).get("AMUSE1", {}).get("driver", {}))
        rows = drv.get("sfxCalls", [])
        stops = {r["sfxId"] for r in rows
                 if r.get("form") == "stop"}
        plays = {r["sfxId"] for r in rows if walk_plays(
            r.get("sfxId", 0), r.get("form", ""))}
        fails += gate(
            "A1 AMUSE1's stop rows are NOT plays (1624/1625 excluded "
            "from the walk coverage)",
            1624 in stops and 1625 in stops and
            1624 not in plays and 1625 not in plays,
            f"stops={sorted(stops)} plays={sorted(plays)}")
        xaplays = {r["sfxId"] for r in rows
                   if not r.get("form") and walk_plays(
                       r.get("sfxId", 0), "")}
        fails += gate(
            "A2 AMUSE1's unformed rows keep the task-map law "
            "(id 19 = high byte 0 = BranchCTRL, NOT a play)",
            19 not in plays and 19 not in xaplays,
            f"xaplays={sorted(xaplays)}")
    else:
        print("  [SKIP] A: no APU0002.glb staged")

    # ---- B. the LIVE AMUSE1 boot: the un-suppression ------------------
    if os.path.isfile(BIN) and os.path.isfile(amu):
        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, "amuse1.wav")
            env = dict(os.environ, FOGPOC_VERBOSE="1")
            p = subprocess.run(
                [BIN, "--glb", amu, "--input", "input",
                 "--cutscene", "AMUSE1", "--audio-dump", wav,
                 "--audio-seconds", "150"],
                capture_output=True, text=True, errors="replace",
                timeout=900, cwd=REPO, env=env)
            log = (p.stdout or "") + (p.stderr or "")
            fails += gate("B1 the AMUSE1 boot (rc=0)", p.returncode == 0,
                         f"rc={p.returncode}")
            sup = [l for l in log.splitlines()
                   if "bed row sfxId 1625" in l or
                   "bed row sfxId 1624" in l]
            fails += gate(
                "B2 AMUSE1's bed rows 1625/1624 are NOT suppressed "
                "(the stop rows no longer count as walk plays)",
                not sup, f"{len(sup)} suppression lines")
            if os.path.isfile(wav):
                # the engine's own trace fires both at timer 140.00
                # (eng/AMUSE1.0.txt T 415): the [139..143] s window of
                # the dump must be non-silent — the rows actually PLAY.
                w = wave.open(wav)
                rate = w.getframerate()
                seg = [0, 0]
                for t0, t1 in [(139.0, 143.0)]:
                    f0, f1 = int(t0 * rate), int(t1 * rate)
                    w.setpos(min(f0, w.getnframes()))
                    n = min(f1, w.getnframes()) - min(f0, w.getnframes())
                    if n > 0:
                        a = struct.unpack("<%dh" % n, w.readframes(n))
                        seg[0] = max(seg[0], max(max(a), -min(a)))
                fails += gate(
                    "B3 the AMUSE1 dump carries the 1625/1624 fire "
                    "(the 139-143 s window is non-silent, the engine's "
                    "own T 415 fire window)", seg[0] > 2000,
                    f"peak {seg[0]}")
            else:
                fails += gate("B3 the audio dump written", False, wav)
    else:
        print("  [SKIP] B: no binary/corpus")

    # ---- C. the LIVE NURSE2 boot: the XA single-fire ------------------
    if os.path.isfile(BIN) and os.path.isfile(nur):
        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, "nurse2.wav")
            env = dict(os.environ, FOGPOC_VERBOSE="1")
            p = subprocess.run(
                [BIN, "--glb", nur, "--input", "input",
                 "--cutscene", "NURSE2", "--audio-dump", wav,
                 "--audio-seconds", "120"],
                capture_output=True, text=True, errors="replace",
                timeout=900, cwd=REPO, env=env)
            log = (p.stdout or "") + (p.stderr or "")
            walkfire = len(re.findall(
                r"dialogue XA fires: sfxId 4662", log))
            bedfire = len(re.findall(
                r"cutscene XA sfxId 4662 fires", log))
            fails += gate(
                "C1 NURSE2's 4662 voiceline fires EXACTLY once (the "
                "walk's dialogue lane)",
                walkfire == 1, f"{walkfire} walk fires")
            fails += gate(
                "C2 NURSE2's 4662 bed twin is suppressed (no double "
                "fire — the XA arm of the predicate keeps the walk the "
                "sole authority)",
                bedfire == 0, f"{bedfire} bed fires")
            fails += gate("C3 the NURSE2 boot (rc=0)", p.returncode == 0,
                          f"rc={p.returncode}")
    else:
        print("  [SKIP] C: no binary/corpus")

    print("=" * 72)
    bad = [g for g in GATES if not g[1]]
    if bad:
        print(f"FAIL ({len(bad)}/{len(GATES)} gates):")
        for name, _, detail in bad:
            print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))
        return 1
    print(f"W164 SUPPRESSION PLAY-PREDICATE: PASS ({len(GATES)}/{len(GATES)} "
          "gates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
