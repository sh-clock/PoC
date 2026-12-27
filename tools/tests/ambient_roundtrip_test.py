#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ambient_roundtrip_test.py — W183-AUD2: the ambient embed ROUND-TRIP gate.

THE OWNER'S LAW (verbatim): "During the ipd conversion, the ambient audio
(if any) corresponding to the room should be extracted too. The ipd2gltf
ripper should embed this audio into the EXTRAs field of the gltf
generated. This should be recognised by all players. The audio should be
stored in a format that is as close to the original ps1 format as
possible. The ripper should be optimized to run in the default game rip
directory."

WHAT IT PROVES — THE FULL ROUND TRIP on ONE room, LIVE (nothing staged:
the room rips fresh in a temp dir from the default game rip directory,
the disc files are the ground truth):

  A. RIP (the default game rip directory): the zero-flag ripper run
     (the W127 law — $SH1_RIP_ROOT, the rip-root descent, the SND/TIM
     auto-add) -> the fresh GLB with the ambient embed.

  B. RIP -> EXTRAs (the near-PS1 storage law): the emitted
     SH1X.audio blocks are BYTE-EXACT the disc's own files —
       * audio.ambient.programs[] == the disc .VAB's ProgAtr/VagAtr rows
         (the program table, field-for-field) and audio.ambient.vags[]
         == the disc's own 4-bit SPU-ADPCM slices through the ENGINE'S
         OWN address law (vh = 0xA20 + ps*0x200; addr = vh +
         sum(size[0..vag))*8; len = size[vag]*8 — smf_snd.c:1428-33 /
         smf_io.c:1057-1062) + the closure law;
       * audio.vab.vabBytes (W118) == the disc ambient .VAB's first
         fsize bytes (the whole bank);
       * audio.bgm.kdt.kdtBytes (the W127 raw MusicSheet) == the disc
         .KDT byte-exact + audio.bgm.vab.vabBytes == the disc MusicKeys
         .VAB (the KDT(SEQ) + VAB-header/samples pair of the owner's
         "as close to the original ps1 format as possible" law).

  C. EXTRAs -> PLAYER 1 (the PoC engine C, src/sh1_audio.c): the player
     boots the GLB headless (--audio-status) and its status tail
     reports ", ambient progs=N vags=M" with N/M == the GLB JSON's OWN
     row counts — the parser read the same rows — and the player's own
     verification laws raised NO warning (the C's closure law + the
     first-VAG byte spot-check vs the retained bank ran clean, i.e.
     the C re-verified the SAME bytes the ripper embedded).

  D. EXTRAs -> PLAYER 2 (tools/camtrack.html, headless chromium): the
     camtrack gate's live leg (node camtrack_ambient_embed_gate.mjs)
     runs on the SAME fresh GLB ($CAMTRACK_FIXTURES) and its
     audioState().ambient == {schema w183-ambient-1, programs N, vags
     M, closure true, spot true} — the SAME counts as the C player
     reported + the player's own byte verification (the spot law)
     held against the GLB's embedded bank.

  E. PLAYERS 3 + 4 (the twins): the carried-TU identity law — the
     wallpaper twin (app/src/main/cpp/sh1_audio.c) and the lively twin
     (src/Lively/Lively.Player.Sh1/sh1_audio.c) run the PoC's own
     engine TU (the twin-carry law), so their ambient parse IS the C
     parse proven in C; the gate verifies each twin's file carries
     the SAME recognition surface (ambient_embed_parse + the
     ", ambient progs=" status tail + the W118 vabBytes retention the
     parse verifies against). Local checkout first, then the
     raw.githubusercontent fetch (the twin's main), SKIP loudly per
     twin when neither is available.

Usage: ambient_roundtrip_test.py [sh1_assets_dir]
       (default: $SH1_RIP_ROOT, then ../../sh1_assets, then
        /home/z/my-project/sh1_assets — needs BG/THRF905.IPD + SND/)
Exit 0 = all gates pass; 1 = any failure (a message names the gate).
"""
import base64
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))              # the PoC root
RIPPER = os.path.join(REPO, "tools", "ipd2gltf.py")
BIN = os.path.join(REPO, "fog_poc")
CAMGATE = os.path.join(HERE, "camtrack_ambient_embed_gate.mjs")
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


def disc_vag_slice(disc, vh, size_tab, vag):
    """The engine's own VAG address law (smf_io.c:1057-1062): the slice
    at vh + sum(size[0..vag))*8, len size[vag]*8 — re-derived here
    independently of the ripper's emitter."""
    off = vh + 8 * sum(size_tab[0:vag])
    size = 8 * size_tab[vag]
    return disc[off:off + size]


def main():
    rip = find_rip()
    if rip is None:
        print(f"SKIP: no rip carrying BG/{PROBE}.IPD (set $SH1_RIP_ROOT "
              "or pass the sh1_assets dir)")
        return 0                     # the environment lacks the assets
    print("=" * 72)
    print("W183-AUD2 AMBIENT ROUND-TRIP TEST (rip -> EXTRAs -> every "
          "player's parser)")
    print("=" * 72)
    tmp = tempfile.mkdtemp(prefix="w183_rt_")
    fails = 0
    try:
        # ---- A. the zero-flag rip from the default game rip directory --
        out_dir = os.path.join(tmp, "out", "glbs_all")     # the W127 default
        env = dict(os.environ, SH1_RIP_ROOT=rip)
        p = subprocess.run([sys.executable, RIPPER, "-v", "--rooms", PROBE],
                          capture_output=True, text=True, cwd=tmp, env=env,
                          timeout=900)
        log = (p.stdout or "") + (p.stderr or "")
        fails += gate("A the zero-flag ripper run (exit 0)",
                      p.returncode == 0, f"rc={p.returncode}")
        fails += gate("A the default game rip directory auto-detected "
                      "(the W127 law: --input defaulted, the rip root "
                      "descended, SND auto-added)",
                      "W127 default --input:" in log and rip in log,
                      log.splitlines()[0] if log else "")
        glb = os.path.join(out_dir, PROBE + ".glb")
        if not os.path.isfile(glb):
            fails += gate("A the room GLB written", False, glb)
            raise SystemExit(1)
        fails += gate("A the room GLB written", True, glb)

        # ---- B. rip -> EXTRAs (byte-exact the disc's own PS1 forms) ------
        aud = glb_json(glb)["scenes"][0]["extras"]["SH1X"]["audio"]
        amb = aud.get("ambient") or {}
        np_, nv = len(amb.get("programs") or []), len(amb.get("vags") or [])
        fails += gate("B audio.ambient rides (schema w183-ambient-1)",
                      amb.get("schema") == "w183-ambient-1",
                      f"schema={amb.get('schema')!r} progs={np_} vags={nv}")
        # the disc's own bank — the ground truth side of the round trip
        vab_name = (aud.get("src") or {}).get("vab")
        disc = open(os.path.join(rip, "SND", vab_name), "rb").read()
        fsize = struct.unpack_from("<I", disc, 12)[0]
        ps = struct.unpack_from("<H", disc, 0x12)[0]
        vh = 0xA20 + ps * 0x200                        # smf_snd.c:558
        size_tab = list(struct.unpack_from("<256H", disc,
                                           0x820 + ps * 0x200))
        disc = disc[:fsize]
        # the program table: field-for-field the disc's ProgAtr/VagAtr rows
        progs_ok = True
        for prow in amb.get("programs") or []:
            i = prow.get("prog")
            if not isinstance(i, int) or not (0 <= i < 128):
                progs_ok = False
                break
            tones, mvol, mpan, mode, prior = struct.unpack_from(
                "<BBBBB", disc, 0x20 + i * 16)[:5]
            if (prow.get("tones") != tones or prow.get("mvol") != mvol or
                    prow.get("mpan") != mpan or prow.get("mode") != mode or
                    prow.get("prior") != prior):
                progs_ok = False
                break
        fails += gate("B audio.ambient.programs == the disc .VAB's own "
                      "ProgAtr rows (field-for-field)",
                      progs_ok and np_ > 0,
                      f"{np_} programs vs the disc ProgAtr[128]")
        # the sample bytes: byte-exact the disc slices + the closure law
        vags_ok = closure_ok = True
        total = 0
        for v in amb.get("vags") or []:
            raw = base64.b64decode(v.get("bytes") or "")
            if raw != disc_vag_slice(disc, vh, size_tab, v.get("vag")):
                vags_ok = False
                break
            total += v.get("size", 0)
        closure_ok = (total == fsize - vh)
        fails += gate("B audio.ambient.vags BYTE-EXACT the disc .VAB "
                      "slices (the engine's own address law)",
                      vags_ok and nv > 0, f"{nv} vags")
        fails += gate("B the closure law (sum(vags.size) == fsize - vh)",
                      closure_ok, f"{total} vs {fsize - vh}")
        # the whole-bank archival form (W118)
        avab = aud.get("vab") or {}
        bank = base64.b64decode(avab.get("vabBytes") or "")
        fails += gate("B audio.vab.vabBytes BYTE-EXACT the disc .VAB "
                      "(the whole ambient bank — fsize law)",
                      bank == disc, f"{len(bank)} B vs {fsize}")
        # the KDT(SEQ) + MusicKeys VAB pair (the BGM side of the law)
        bgm = aud.get("bgm") or {}
        kdt = bgm.get("kdt") or {}
        kdt_bytes = base64.b64decode(kdt.get("kdtBytes") or "")
        kdt_disc = open(os.path.join(rip, "SND", kdt.get("name")), "rb").read()
        fails += gate("B bgm.kdt.kdtBytes BYTE-EXACT the disc MusicSheet "
                      ".KDT (the raw SEQ bytes)",
                      kdt_bytes == kdt_disc,
                      f"{len(kdt_bytes)} B vs {len(kdt_disc)}")
        bvab = bgm.get("vab") or {}
        mk_bytes = base64.b64decode(bvab.get("vabBytes") or "")
        mk_disc = open(os.path.join(rip, "SND", bvab.get("name")), "rb").read()
        mk_fsize = struct.unpack_from("<I", mk_disc, 12)[0]
        fails += gate("B bgm.vab.vabBytes BYTE-EXACT the disc MusicKeys "
                      ".VAB (the VAB header/samples pair)",
                      mk_bytes == mk_disc[:mk_fsize],
                      f"{len(mk_bytes)} B vs {mk_fsize}")

        # ---- C. EXTRAs -> PLAYER 1 (the PoC engine C) --------------------
        if not os.path.isfile(BIN):
            print("  [SKIP] no ./fog_poc built — section C (the C player's "
                  "parse) skipped; build with `make`")
        else:
            p1 = subprocess.run([BIN, "--glb", glb, "--input", "input",
                                 "--audio-status"],
                                capture_output=True, text=True, timeout=600,
                                cwd=REPO)
            clog = (p1.stdout or "") + (p1.stderr or "")
            fails += gate("C the C player boot (exit 0)",
                          p1.returncode == 0, f"rc={p1.returncode}")
            fails += gate("C the C player's status tail reports the SAME "
                          "counts the GLB JSON carries (', ambient progs=N "
                          f"vags={nv}')",
                          f", ambient progs={np_} vags={nv}" in clog,
                          "looking for the parsed-count tail")
            fails += gate("C the C player's own byte-verification laws "
                          "ran clean (no closure/spot warning — the parse "
                          "re-verified the SAME bytes)",
                          "closure law FAILED" not in clog and
                          "does not byte-match" not in clog,
                          "the C's ambient_embed_parse warnings absent")

        # ---- D. EXTRAs -> PLAYER 2 (camtrack.html, headless) --------------
        if not os.path.isfile(CAMGATE) or not os.path.isfile(BIN):
            print("  [SKIP] the camtrack gate or the C player absent — "
                  "section D skipped")
        else:
            pd = subprocess.run(
                ["node", CAMGATE],
                capture_output=True, text=True, timeout=600,
                env=dict(os.environ, CAMTRACK_FIXTURES=out_dir))
            dlog = (pd.stdout or "") + (pd.stderr or "")
            m = re.search(r'"programs":(\d+).*?"vags":(\d+)', dlog, re.S)
            fails += gate("D the camtrack gate ran on the fresh GLB "
                         "(exit 0)", pd.returncode == 0,
                         f"rc={pd.returncode}")
            fails += gate("D PLAYER 2 (camtrack) parses the SAME counts "
                          "the GLB JSON carries (programs/vags)",
                          bool(m) and int(m.group(1)) == np_ and
                          int(m.group(2)) == nv,
                          f"audioState().ambient={m.group(0) if m else None}"
                          f" vs GLB progs={np_} vags={nv}")
            fails += gate("D PLAYER 2's own byte-verification laws hold "
                         "(closure true + spot true — the JS parse "
                         "re-verified the SAME bytes against the "
                         "embedded bank)",
                          "W183-AUD2 the player's own verification laws "
                          "hold" in dlog and pd.returncode == 0,
                          "the mjs gate's closure+spot legs PASS")

        # ---- E. PLAYERS 3 + 4 (the twins — the carried-TU identity) ------
        twins = [
            ("the wallpaper twin",
             os.path.join(REPO, "..", "wallpaper",
                          "app", "src", "main", "cpp", "sh1_audio.c"),
             "https://raw.githubusercontent.com/sh-clock/wallpaper/main/"
             "app/src/main/cpp/sh1_audio.c"),
            ("the lively twin",
             os.path.join(REPO, "..", "lively", "src", "Lively",
                          "Lively.Player.Sh1", "sh1_audio.c"),
             "https://raw.githubusercontent.com/sh-clock/lively/main/"
             "src/Lively/Lively.Player.Sh1/sh1_audio.c"),
        ]
        marks = ("ambient_embed_parse",           # the parse (the C law)
                 "g_ambProgs = g_ambVags = 0",    # the counts' reset
                 ', ambient progs=%d vags=%d"')   # the status tail
        for label, local, url in twins:
            src_txt = None
            if os.path.isfile(local):
                src_txt = open(local, encoding="utf8", errors="replace").read()
            else:
                try:
                    import urllib.request
                    rq = urllib.request.Request(
                        url, headers={"User-Agent": "sh1-aud2-gate"})
                    src_txt = urllib.request.urlopen(
                        rq, timeout=15).read().decode("utf8", "replace")
                except Exception:
                    src_txt = None
            if src_txt is None:
                print(f"  [SKIP] {label}: no local checkout and the fetch "
                      "failed — the carried-TU identity leg skipped (the "
                      "twin's ambient parse IS the PoC TU this gate "
                      "proves in C; the twin-carry note rides the PR)")
                continue
            has = all(m in src_txt for m in marks)
            fails += gate(f"E {label} carries the same ambient recognition "
                          "surface (the carried PoC TU: the parse + the "
                          "counts + the status tail)",
                          has,
                          "ambient_embed_parse + g_ambProgs + "
                          "', ambient progs=%d vags=%d'")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 72)
    bad = [g for g in GATES if not g[1]]
    if bad:
        print(f"FAIL ({len(bad)}/{len(GATES)} gates):")
        for name, _, detail in bad:
            print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))
        return 1
    print(f"AMBIENT ROUND-TRIP: PASS ({len(GATES)}/{len(GATES)} gates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
