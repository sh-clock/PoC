#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""w183_ambient_corpus_test.py — W183-AUD1: the per-room ambient corpus gate.

THE OWNER'S LAW (verbatim): "During the ipd conversion, the ambient audio
(if any) corresponding to the room should be extracted too. The ipd2gltf
ripper should embed this audio into the EXTRAs field of the gltf
generated. This should be recognised by all players. The audio should be
stored in a format that is as close to the original ps1 format as
possible. The ripper should be optimized to run in the default game rip
directory."

WHAT IT PROVES (LIVE, no shipped-corpus dependency — the rooms convert
fresh in a temp dir; the decomp is the ground truth, parsed live):

  A. THE RIPPER RUNS FROM THE DEFAULT GAME RIP DIRECTORY — the zero-flag
     run (no --input): the W127 auto-detect law picks $SH1_RIP_ROOT
     (this test sets it to the staged rip), descends into BG/, auto-adds
     the rip's SND + TIM roots, and converts the sampled rooms.

  B. THE PER-ROOM AMBIENT EMBED (SH1X.audio.ambient, schema
     w183-ambient-1) — for EVERY sampled room:
       * the RIGHT AMBIENCE IDENTITY — ambienceIdx == the decomp's own
         header.c .ambienceIdx of the room's overlay, task ==
         g_AmbienceTaskLoad[idx] (song_control.c:38-44), vab ==
         g_AudioData[task-160] (sd_call.c:1296) — the chain parsed LIVE
         from the decomp (the audio_bed_corpus_audit.parse_decomp law);
       * the RIGHT PROGRAM TABLE — the emitted programs[] match the disc
         .VAB's OWN ProgAtr[128] rows field-for-field (raw prog idx,
         tones/mvol/mpan/mode/prior — only the rows with tones != 0, the
         compacted law), each row's compact == the recomputed compacted
         index, and every toneRow == the VAB's own VagAtr row (tone, vag,
         center, shift, keyRange, toneVol, pan, mode, adsr); the room's
         BED rows' prog values all resolve in the table (the dispatch
         link: Sd_SfxPlay -> g_Vab_InfoTable -> prog -> this table);
       * NON-EMPTY, BYTE-EXACT SAMPLE BYTES — every vags[] row's bytes
         decode and are byte-exact the disc .VAB's own slice through the
         ENGINE'S OWN address law (vh = 0xA20 + ps*0x200; addr = vh +
         sum(size[0..vag))*8; len = size[vag]*8 — smf_snd.c:1428-33),
         the frames == 28*blocks law, the closure law sum(vags.size) ==
         fsize - vh, and the SPU loop points == the raw block flags'
         own scan (0x04/0x01/0x02) re-derived here independently.

  C. ONE PLAYER CONSUMES IT — the PoC engine (the first player of the
     contract) boots a sampled GLB headless and the [audio] status line
     reports the ambient embed — ", ambient progs=N vags=M" on the
     status tail (the W16X-A embed-marker precedent: the player NAMES
     what it recognized), beside the bed rows it reports. The graceful
     no-op law is verified too: a pre-W183 GLB (no ambient block) keeps
     its old status line, unchanged.

The sampled rooms (the W183 registration set): ERFBFC + THR0006 (the
named rooms — exteriors whose overlays carry an ambient VAB but no bed
rows), THRF905 + HU00FC + SC0000 + RSU01FF (known-ambience bed rooms),
ER0000 + DR01FE (more exteriors, the DR water-family one). The corpus
audits (tools/tests/audio_corpus_audit.py / audio_bed_corpus_audit.py)
still passing on the same fresh emission is the standing gate — this
test's section B is the same emission-identity law they carry, and the
battery re-runs both audits on the fresh corpus.

Usage: w183_ambient_corpus_test.py [sh1_assets_dir] [fog_poc]
       (defaults: $SH1_RIP_ROOT, then ../../sh1_assets, then
        /home/z/my-project/sh1_assets — needs BG/<rooms>.IPD + SND/;
        the decomp: $SH1_DECOMP, then ../../shdecomp, then
        /home/z/my-project/repos/shdecomp)
Exit 0 = all gates pass; 1 = any failure (a message names the gate).
"""
import base64
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))              # the PoC root
RIPPER = os.path.join(REPO, "tools", "ipd2gltf.py")
BIN = sys.argv[2] if len(sys.argv) > 2 and os.path.isfile(sys.argv[2]) \
    else os.path.join(REPO, "fog_poc")

# the W183 registration set (see the module docstring)
ROOMS = ["ERFBFC", "THR0006", "THRF905", "HU00FC", "SC0000",
          "RSU01FF", "ER0000", "DR01FE"]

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
        if cand and os.path.isfile(os.path.join(cand, "BG",
                                                ROOMS[0] + ".IPD")):
            return os.path.abspath(cand)
    return None


def find_decomp():
    for cand in (os.environ.get("SH1_DECOMP", ""),
                 os.path.join(REPO, "..", "shdecomp"),
                 "/home/z/my-project/repos/shdecomp"):
        if cand and os.path.isfile(os.path.join(
                cand, "src", "bodyprog", "sound", "song_control.c")):
            return os.path.abspath(cand)
    return None


def parse_decomp(decomp):
    """The ambience-chain ground truth (the audio_bed_corpus_audit law,
    carried here so the gate has no sibling-module import): g_Ambience-
    TaskLoad[40] + g_AudioData[127] + every overlay header.c .ambienceIdx."""
    def _read(p):
        with open(p, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    import re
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
    maps_dir = os.path.join(decomp, "src", "maps")
    for ov in sorted(os.listdir(maps_dir)):
        hp = os.path.join(maps_dir, ov, "header.c")
        if not os.path.isfile(hp):
            continue
        hm = re.search(r"\.ambienceIdx\s*=\s*(-?\d+)", _read(hp))
        headers[ov.upper()] = int(hm.group(1)) if hm else None
    return tasks, rows, headers


def vab_program_table(disc):
    """The disc .VAB's OWN program table, re-derived independently (the
    _VabBank law, verbatim): VabHdr ps@0x12 vs@0x16 mvol@0x18 fsize@0x0C,
    ProgAtr[128] @0x20 (16 B each: tones, mvol, mpan, mode, prior),
    VagAtr[16*ps] @0x820 (32 B each: prior, mode, vol, pan, center,
    shift, min, max ... adsr1 u16@16, adsr2@18, progA u16@20, vag@22)."""
    fsize = struct.unpack_from("<I", disc, 0x0C)[0]
    ps = struct.unpack_from("<H", disc, 0x12)[0]
    vs = struct.unpack_from("<H", disc, 0x16)[0]
    mvol = disc[0x18]
    vh = 0xA20 + ps * 0x200
    progs = {}
    for i in range(128):
        tones = disc[0x20 + i * 16]
        if tones == 0:
            continue
        progs[i] = {"tones": tones, "mvol": disc[0x21 + i * 16],
                    "mpan": disc[0x22 + i * 16],
                    "mode": disc[0x23 + i * 16],
                    "prior": disc[0x24 + i * 16]}
    vagatrs = []
    for i in range(16 * ps):
        o = 0x820 + i * 32
        prior, mode, vol, pan, center, shift, mn, mx = \
            struct.unpack_from("<8B", disc, o)
        adsr1, adsr2, prog_a, vag = struct.unpack_from("<HHHH", disc, o + 16)
        vagatrs.append({"progA": prog_a, "tone": i % 16, "vag": vag,
                         "vol": vol, "pan": pan, "center": center,
                         "shift": shift, "min": mn, "max": mx, "mode": mode,
                         "adsr1": adsr1, "adsr2": adsr2})
    sizes = struct.unpack_from("<256H", disc, 0x820 + ps * 0x200)
    return {"fsize": fsize, "ps": ps, "vs": vs, "mvol": mvol, "vh": vh,
            "progs": progs, "vagatrs": vagatrs, "sizes": sizes}


def vag_loop_scan(disc, off, size):
    """The SPU loop points re-derived from the RAW block flags alone."""
    ls = le = None
    le_flags = 0
    for bi in range(size // 16):
        f = disc[off + bi * 16 + 1]
        if f & 0x04:
            ls = bi
        if f & 0x01:
            le = bi
            le_flags = f
    return (28 * ls if ls is not None else None,
            28 * (le + 1) if le is not None else None,
            bool(le_flags & 0x02))


def main():
    rip = find_rip()
    if rip is None:
        print(f"SKIP: no rip carrying BG/{ROOMS[0]}.IPD (set $SH1_RIP_ROOT "
              "or pass the sh1_assets dir)")
        return 0                     # the environment lacks the assets
    decomp = find_decomp()
    if decomp is None:
        print("SKIP: no decomp found (set $SH1_DECOMP) — the ambience-"
              "chain ground truth is required")
        return 0
    tasks, ad_rows, headers = parse_decomp(decomp)
    print("=" * 72)
    print("W183-AUD1 AMBIENT CORPUS TEST (the per-room ambient embed, live)")
    print("=" * 72)
    tmp = tempfile.mkdtemp(prefix="w183_ambient_")
    fails = 0
    try:
        # ---- A. the zero-flag conversion from the default rip directory --
        out_dir = os.path.join(tmp, "out", "glbs_all")     # the W127 default
        env = dict(os.environ, SH1_RIP_ROOT=rip)
        p = subprocess.run([sys.executable, RIPPER, "-v", "--rooms",
                            ",".join(ROOMS)],
                           capture_output=True, text=True, cwd=tmp, env=env,
                           timeout=1800)
        log = (p.stdout or "") + (p.stderr or "")
        fails += gate("A the zero-flag ripper run (exit 0)",
                      p.returncode == 0, f"rc={p.returncode}")
        fails += gate("A --input defaulted to the standard rip layout "
                      "(the default game rip directory law)",
                      "W127 default --input:" in log and rip in log)
        for r in ROOMS:
            glb = os.path.join(out_dir, r + ".glb")
            if not os.path.isfile(glb):
                fails += gate(f"A the room GLB written ({r})", False, glb)
        glbs_ok = all(os.path.isfile(os.path.join(out_dir, r + ".glb"))
                      for r in ROOMS)
        if not glbs_ok:
            raise SystemExit(1)

        # ---- B. the per-room ambient embed contract ----------------------
        for r in ROOMS:
            aud = glb_json(os.path.join(out_dir, r + ".glb"))[
                "scenes"][0]["extras"]["SH1X"]["audio"]
            amb = aud.get("ambient") or {}
            ov = (aud.get("src") or {}).get("overlay", "")
            fails += gate(f"B {r}: SH1X.audio.ambient exists "
                          "(schema w183-ambient-1)",
                          amb.get("schema") == "w183-ambient-1",
                          f"schema={amb.get('schema')!r}")
            # the ambience identity vs the decomp's own chain
            ai = headers.get(ov)
            task = tasks[ai] if ai is not None and 0 <= ai < 40 else 0
            ad = ad_rows[task - 160] if 160 <= task < 160 + len(ad_rows) \
                else None
            asrc = amb.get("src") or {}
            fails += gate(f"B {r}: the right ambience identity "
                          "(.ambienceIdx/task/vab vs the decomp chain)",
                          asrc.get("ambienceIdx") == ai and
                          asrc.get("task") == task and
                          asrc.get("vab") == ad["name"] and
                          asrc.get("reverbDepth") ==
                          (aud.get("src") or {}).get("reverbDepth"),
                          f"idx={asrc.get('ambienceIdx')} task="
                          f"{asrc.get('task')} vab={asrc.get('vab')}")
            # the program table vs the disc .VAB's own
            vab_name = asrc.get("vab")
            if not str(vab_name).upper().endswith(".VAB"):
                vab_name += ".VAB"
            disc = open(os.path.join(rip, "SND", vab_name), "rb").read()
            vt = vab_program_table(disc)
            progs = amb.get("programs") or []
            exp = vt["progs"]
            ok = len(progs) == len(exp) and \
                all(p["prog"] in exp for p in progs)
            for p in progs:
                e = exp.get(p["prog"])
                if e is None:
                    ok = False
                    break
                for k in ("tones", "mvol", "mpan", "mode", "prior"):
                    if p.get(k) != e[k]:
                        ok = False
                        break
                # the compacted index recomputed (smf_snd.c:1240-46)
                comp = sum(1 for i in range(p["prog"])
                            if i in exp and exp[i]["tones"] != 0)
                if p.get("compact") != comp:
                    ok = False
                    break
                # the tone rows == the VAB's own VagAtr rows of that program
                mine = {t["tone"]: t for t in p.get("toneRows", [])}
                theirs = [a for a in vt["vagatrs"]
                          if a["progA"] == comp and a["vag"] != 0]
                if len(mine) != len(theirs):
                    ok = False
                    break
                for a in theirs:
                    t = mine.get(a["tone"])
                    if t is None or t.get("vag") != a["vag"] or \
                            t.get("center") != a["center"] or \
                            t.get("shift") != a["shift"] or \
                            t.get("keyRange") != [a["min"], a["max"]] or \
                            t.get("toneVol") != a["vol"] or \
                            t.get("pan") != a["pan"] or \
                            t.get("mode") != a["mode"] or \
                            t.get("adsr") != [a["adsr1"], a["adsr2"]]:
                        ok = False
                        break
            fails += gate(f"B {r}: the program table == the disc .VAB's own "
                          "ProgAtr/VagAtr rows (idx+fields+compact+tones)",
                          ok,
                          f"{len(progs)} programs vs {len(exp)} on the disc")
            # the bed rows' progs resolve in the table (the dispatch link)
            bed = aud.get("bed") or []
            pset = {p["prog"] for p in progs}
            fails += gate(f"B {r}: every bed row's prog resolves in the "
                          "ambient program table",
                          all((b.get("prog") in pset) for b in bed),
                          f"bed progs={[b.get('prog') for b in bed]} "
                          f"table={sorted(pset)}")
            # the samples: byte-exact the disc slices + the closure law
            vags = amb.get("vags") or []
            sz = vt["sizes"]
            vh = vt["vh"]
            byte_ok = loop_ok = frame_ok = True
            total = 0
            for v in vags:
                vag = v.get("vag")
                size = v.get("size")
                raw = base64.b64decode(v.get("bytes") or "")
                off = vh + 8 * sum(sz[0:vag])
                if raw != disc[off:off + size] or size != sz[vag] * 8:
                    byte_ok = False
                    break
                ls, le, sus = vag_loop_scan(disc, off, size)
                if v.get("loop") != {"start": ls, "end": le, "sustain": sus}:
                    loop_ok = False
                    break
                if v.get("frames") != 28 * (size // 16):
                    frame_ok = False
                    break
                total += size
            fails += gate(f"B {r}: the vags[] sample bytes are BYTE-EXACT "
                          "the disc .VAB (the engine address law)",
                          byte_ok and bool(vags),
                          f"{len(vags)} vags, {total} B")
            fails += gate(f"B {r}: the SPU loop points == the raw block "
                          "flags' own scan", loop_ok)
            fails += gate(f"B {r}: the frames law (28 samples per 16 B "
                          "block)", frame_ok)
            fails += gate(f"B {r}: the closure law (sum(vags.size) == "
                          "fsize - vh)", total == vt["fsize"] - vh,
                          f"{total} vs {vt['fsize'] - vh}")

        # ---- C. one player consumes it (the [audio] status print) --------
        if not os.path.isfile(BIN):
            print("  [SKIP] no ./fog_poc built — section C (the player "
                  "consumption) skipped; build with `make`")
        else:
            glb = os.path.join(out_dir, "ERFBFC.glb")
            p = subprocess.run([BIN, "--glb", glb, "--input", "input",
                                "--audio-status"],
                               capture_output=True, text=True, timeout=600,
                               cwd=REPO)
            clog = (p.stdout or "") + (p.stderr or "")
            amb = glb_json(glb)["scenes"][0]["extras"]["SH1X"]["audio"][
                "ambient"]
            np_, nv = len(amb["programs"]), len(amb["vags"])
            fails += gate("C the player boot (exit 0)", p.returncode == 0,
                          f"rc={p.returncode}")
            fails += gate("C the [audio] status line reports the ambient "
                          "embed (the recognition tail)",
                          f", ambient progs={np_} vags={nv}" in clog,
                          f"looking for ', ambient progs={np_} vags={nv}'")
            fails += gate("C the status line keeps the embed marker + the "
                          "bed-row head (the W16X-A tail law)",
                          ", embed SH1X-AMBIENT" in clog and
                          "audio: idle bed rows=0" in clog)
            # the graceful no-op law: a pre-W183 GLB parses unchanged
            old = glb_json(os.path.join(out_dir, "THRF905.glb"))
            old["scenes"][0]["extras"]["SH1X"]["audio"].pop("ambient", None)
            oldp = os.path.join(tmp, "THRF905_now183.glb")
            _rewrite_glb(oldp, old, os.path.join(out_dir, "THRF905.glb"))
            p2 = subprocess.run([BIN, "--glb", oldp, "--input", "input",
                                "--audio-status"],
                                capture_output=True, text=True, timeout=600,
                                cwd=REPO)
            clog2 = (p2.stdout or "") + (p2.stderr or "")
            fails += gate("C the graceful no-op law (a pre-W183 GLB "
                          "parses unchanged — no ambient tail, the old "
                          "status line verbatim)",
                          "ambient progs=" not in clog2 and
                          ", embed SH1X-AMBIENT)" in clog2 and
                          "bed rows=2" in clog2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 72)
    bad = [g for g in GATES if not g[1]]
    if bad:
        print(f"FAIL ({len(bad)}/{len(GATES)} gates):")
        for name, _, detail in bad:
            print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))
        return 1
    print(f"W183 AMBIENT CORPUS: PASS ({len(GATES)}/{len(GATES)} gates)")
    return 0


def _rewrite_glb(out_path, js, src_path):
    """Write js as the JSON chunk of a copy of the src GLB (the pre-W183
    no-op probe: same BIN chunk, the ambient key removed)."""
    d = open(src_path, "rb").read()
    total = struct.unpack_from("<I", d, 8)[0]
    off = 12
    while off < total:
        clen, ctype = struct.unpack_from("<II", d, off)
        if ctype == 0x4E4F534A:
            js_b = json.dumps(js, separators=(",", ":")).encode()
            pad = (4 - len(js_b) % 4) % 4
            js_b += b" " * pad
            nd = d[:off] + struct.pack("<II", len(js_b), ctype) + js_b + \
                d[off + 8 + clen:]
            open(out_path, "wb").write(nd)
            return
        off += 8 + clen


if __name__ == "__main__":
    sys.exit(main())
