#!/usr/bin/env python3
"""kdt_live_law_test.py — W234 GATE 1: the live KDT interpreter vs the
offline bake (kdt_bgm.py) on the whole 40-KDT corpus — the
divergence-closure proof (the last NOT-PORTED audio item,
CUTSCENE_LOADER_DESIGN.md §6 item 14).

THE LAW UNDER TEST (the decomp, src/bodyprog/libsd/):
  smf_main.c:131-157   smf_vsync: 10x midi_smf_main per 60 Hz vsync
  smf_mid.c:873-887    the tempo_14 accumulator (tick = 600*tempo2/256 Hz)
  smf_mid.c:890-919    the readtrack2 batch + the chain rule
  smf_mid.c:438-531    chanmessage: the NRPN loop markers + the CC6 law
  smf_mid.c:931-973    the loop capture/jump (loop_count, per-track eof)
  smf_mid.c:700-747    delta_time_conv (480: /4 with the carried hosei)

THE GATE: for each of the 40 input/SND/*.KDTs, a synthetic GLB (the
SPU0401 base patched with the target's byte-exact kdtBytes/vabBytes —
the W127 embed contract, no ripper change) boots the built binary with
FOGPOC_KDTDUMP=1; the fired-event trace must agree with the bake
(KdtBank._walk) on (type, track, channel, note, vel, ctrl, value,
tick) for pass 1, diverging ONLY at the documented frozen points:
  (a) TIME — compared as TICKS (the accumulator grid vs continuous),
  (b) pass >= 2 — the bake emits one pass; the live pass-2 body must
      equal the pass-1 body at the same (track, tick) keys,
  (c) the NRPN 0x10 boilerplate rows — engine no-ops BOTH sides keep
      as controlChange rows (they agree),
plus the live voice resolution (vag/tone/pitch, the bend-adjusted
Note2Pitch) vs the bake's render_events voices — divergence item 4.

GATE 4 (the embed sha sweep) rides along: every shipped room GLB's
bgm.kdt.kdtBytes sha256 == input/SND/<src.kdt>'s (the W127 contract).

Usage: python3 tools/tests/kdt_live_law_test.py [BIN]
Exit 0 PASS / 1 FAIL.
"""
import base64
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
SND = os.path.join(REPO, "input", "SND")
BASE_GLB = os.path.join(REPO, "SPU0401.glb")
sys.path.insert(0, os.path.join(REPO, "tools"))
from kdt_bgm import KdtBank, KdtRenderer, _note2_pitch, PITCH_TBL  # noqa: E402

EV_RE = re.compile(
    r"\[kdtlive\] ev p=(\d+) t=(-?\d+) tr=(\d+) ty=(\S+) ch=(-?\d+) "
    r"n=(-?\d+) v=(-?\d+) c=(-?\d+) val=(-?\d+) pr=(-?\d+)")
VO_RE = re.compile(
    r"\[kdtlive\] vo p=(\d+) t=(-?\d+) tr=(\d+) vag=(\d+) tone=(\d+) "
    r"pitch=(-?\d+) vol=(-?\d+) adsr=(-?\d+),(-?\d+)")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def glb_json_and_bin(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"glTF", "not a GLB"
    json_len = struct.unpack("<I", data[12:16])[0]
    assert data[16:20] == b"JSON"
    js = json.loads(data[20:20 + json_len])
    off = 20 + json_len
    while off % 4:
        off += 1
    bin_len = struct.unpack("<I", data[off:off + 4])[0]
    assert data[off + 4:off + 8] == b"BIN\x00"
    return js, data[off + 8:off + 8 + bin_len]


def write_glb(path, js, bin_data):
    nj = json.dumps(js, separators=(",", ":")).encode("utf-8")
    while len(nj) % 4:
        nj += b" "
    total = 12 + 8 + len(nj) + 8 + len(bin_data)
    out = bytearray()
    out += b"glTF" + struct.pack("<II", 2, total)
    out += struct.pack("<I", len(nj)) + b"JSON" + nj
    out += struct.pack("<I", len(bin_data)) + b"BIN\x00" + bin_data
    with open(path, "wb") as f:
        f.write(out)


def synth_glb(kdt_path, vab_path, out, kdt_bytes=None, vab_bytes=None):
    """Patch the base GLB's bgm embed with the target song's raw bytes
    (kdt_bytes/vab_bytes override the file reads — the hostile stubs)."""
    js, bin_data = glb_json_and_bin(BASE_GLB)
    bgm = js["scenes"][0]["extras"]["SH1X"]["audio"]["bgm"]
    stem = os.path.basename(kdt_path)[:-4].upper()
    kd = kdt_bytes if kdt_bytes is not None else open(kdt_path, "rb").read()
    vb = vab_bytes if vab_bytes is not None else open(vab_path, "rb").read()
    magic = kd[:4].decode("ascii", "replace")
    trk = struct.unpack_from("<I", kd, 12)[0] if len(kd) >= 16 else 0
    ntr = min(trk, 32) if magic == "KDT1" else 32
    trs = list(struct.unpack_from("<%dH" % ntr, kd, 16)) if len(kd) >= 16 + 2 * ntr else []
    bgm["kdt"] = {
        "name": stem + ".KDT", "sha256": hashlib.sha256(kd).hexdigest(),
        "size": len(kd), "magic": magic,
        "division": struct.unpack_from("<I", kd, 8)[0] if len(kd) >= 12 else 480,
        "tracks": trk, "trSizes": trs,
        "kdtBytes": base64.b64encode(kd).decode("ascii"),
        "kdtBytesSize": len(kd),
        "kdtBytesLaw": "raw .KDT bytes, base64 (the test's synthetic embed)",
    }
    bgm["vab"]["vabBytes"] = base64.b64encode(vb).decode("ascii")
    bgm["vab"]["vabBytesSize"] = len(vb)
    bgm["vab"]["sha256"] = hashlib.sha256(vb).hexdigest()
    bgm["src"]["kdt"] = stem + ".KDT"
    bgm["src"]["vab"] = stem + ".VAB"
    write_glb(out, js, bin_data)


def boot(glb, passes, walk, tmp, env_extra=None):
    env = dict(os.environ)
    env["FOGPOC_KDTDUMP"] = "1"
    env["FOGPOC_KDTPASSES"] = str(passes)
    env["FOGPOC_KDTWALK"] = str(walk)
    if env_extra:
        env.update(env_extra)
    wav = os.path.join(tmp, "dump.wav")
    p = subprocess.run(
        [BIN, "--glb", glb, "--input", "input",
         "--audio-dump", wav, "--audio-seconds", "0.2"],
        env=env, capture_output=True, text=True, timeout=900, cwd=REPO)
    return p


def parse_trace(out):
    evs, vos, jumps, caps, walk = [], [], [], [], None
    for line in out.splitlines():
        m = EV_RE.search(line)
        if m:
            evs.append({"p": int(m.group(1)), "t": int(m.group(2)),
                        "tr": int(m.group(3)), "ty": m.group(4),
                        "ch": int(m.group(5)), "n": int(m.group(6)),
                        "v": int(m.group(7)), "c": int(m.group(8)),
                        "val": int(m.group(9)), "pr": int(m.group(10))})
            continue
        m = VO_RE.search(line)
        if m:
            vos.append({"p": int(m.group(1)), "t": int(m.group(2)),
                        "tr": int(m.group(3)), "vag": int(m.group(4)),
                        "tone": int(m.group(5)), "pitch": int(m.group(6)),
                        "vol": int(m.group(7))})
            continue
        if line.startswith("[kdtlive] jump"):
            jumps.append(int(line.split("step=")[1]))
        elif line.startswith("[kdtlive] cap"):
            caps.append(line)
        elif line.startswith("[kdtlive] walk"):
            walk = line
    return evs, vos, jumps, walk


def bake_stream(bank):
    """KdtBank._walk's events → the normalized compare tuples."""
    out = []
    for ev in bank.events:
        ty = ev["type"]
        row = {"tr": ev["track"], "t": ev["tick"], "ty": ty,
               "ch": -1, "n": -1, "v": -1, "c": -1, "val": -1, "pr": -1}
        if ty in ("noteOn", "noteOff"):
            row["n"] = ev["note"]
            row["v"] = ev["vel"]
            row["ch"] = ev["channel"]
            row["pr"] = ev.get("prog", 0)
        elif ty == "keyOff":
            row["n"] = ev.get("note") if ev.get("note") is not None else 0
            row["ch"] = ev["channel"]
        elif ty == "midiChannel":
            row["ch"] = ev["channel"]
        elif ty == "tempo":
            row["val"] = ev["value"]
        elif ty == "pitchBend":
            row["val"] = ev["value"]
            row["ch"] = ev["channel"]
        elif ty == "programChange":
            row["val"] = ev["prog"]
            row["ch"] = ev["channel"]
        elif ty == "controlChange":
            row["c"] = ev["ctrl"]
            row["val"] = ev["value"]
            row["ch"] = ev["channel"]
        out.append(row)
    return out


def groups(stream):
    """(track,tick) → the ordered event-tuple list (the within-key order
    is the file/fire order on both sides)."""
    g = {}
    for r in stream:
        key = (r["tr"], r["t"])
        g.setdefault(key, []).append(
            (r["ty"], r["ch"], r["n"], r["v"], r["c"], r["val"]))
    return g


def kdt_of(name):
    return os.path.join(SND, name + ".KDT")


def vab_of(name):
    return os.path.join(SND, name + ".VAB")


def main():
    if not os.path.isfile(BIN):
        print("SKIP: fog_poc not built")
        sys.exit(0)
    if not os.path.isdir(SND):
        print("SKIP: input/SND absent")
        sys.exit(0)
    kdt_names = sorted(f[:-4] for f in os.listdir(SND)
                       if f.upper().endswith(".KDT"))

    # ---- GATE 4: the embed sha sweep (the W127 contract) -------------
    print("== gate 4: the embed sha sweep (the shipped room GLBs) ==")
    for glb in ("DRU0100", "SPU0401", "THRF9FD"):
        path = os.path.join(REPO, glb + ".glb")
        if not os.path.isfile(path):
            check("%s.glb present" % glb, False, "absent")
            continue
        js, _ = glb_json_and_bin(path)
        bgm = js["scenes"][0]["extras"]["SH1X"]["audio"]["bgm"]
        src = os.path.basename(bgm["src"]["kdt"]) if bgm["src"].get("kdt") else None
        kb = base64.b64decode(bgm["kdt"]["kdtBytes"])
        emb_sha = hashlib.sha256(kb).hexdigest()
        disk = kdt_of(os.path.splitext(src)[0]) if src else None
        disk_sha = hashlib.sha256(open(disk, "rb").read()).hexdigest() \
            if disk and os.path.isfile(disk) else None
        ok = (disk_sha is not None and emb_sha == disk_sha
              and bgm["kdt"]["sha256"] == emb_sha)
        check("%s embed sha == input/SND/%s" % (glb, src), ok,
              "embed=%s disk=%s" % (emb_sha[:12],
                                    (disk_sha or "MISSING")[:12]))

    # ---- GATE 1: the 40/40 law comparison ----------------------------
    print("== gate 1: the live walk vs the bake (40 KDTs) ==")
    total = passed = 0
    with tempfile.TemporaryDirectory(prefix="w234law_") as tmp:
        for name in kdt_names:
            total += 1
            kp, vp = kdt_of(name), vab_of(name)
            if not os.path.isfile(vp):
                check("%s: the paired VAB" % name, False, "absent")
                continue
            glb = os.path.join(tmp, name + ".glb")
            synth_glb(kp, vp, glb)
            p = boot(glb, 2, 620, tmp)
            if p.returncode != 0:
                check("%s: the boot" % name, False,
                      "rc=%d %s" % (p.returncode, p.stderr[-200:]))
                continue
            evs, vos, jumps, walk = parse_trace(
                (p.stdout or "") + (p.stderr or ""))
            if not evs:
                check("%s: the trace fired" % name, False, walk or "no evs")
                continue
            bank = KdtBank(kp)
            lp = bank.loop()
            end = lp["endTick"] if lp else None
            start = lp["startTick"] if lp else None
            bake = bake_stream(bank)
            if end is not None:
                bake = [r for r in bake if r["t"] <= end]
            g1 = groups([r for r in evs if r["p"] == 1])
            gb = groups(bake)
            bad = []
            keys1, keysb = set(g1), set(gb)
            if keys1 != keysb:
                bad.append("keys %d vs %d (+%d/-%d)" %
                           (len(keys1), len(keysb), len(keys1 - keysb),
                            len(keysb - keys1)))
            for k in sorted(keys1 & keysb):
                if g1[k] != gb[k]:
                    bad.append("group %s: %s vs %s" % (k, g1[k][:2], gb[k][:2]))
            # the pass-2 body == the pass-1 body at the same keys
            p2bad = ""
            if lp:
                p2 = [r for r in evs if r["p"] == 2]
                g2 = groups(p2)
                want = {k: v for k, v in g1.items()
                        if start is not None and k[1] > start}
                for k in set(g2) & set(want):
                    if g2[k] != want[k]:
                        p2bad += " group %s differs;" % (k,)
                if set(g2) - set(want):
                    p2bad += " extra keys %s;" % (sorted(set(g2) - set(want))[:3],)
            # the voice resolution (vag/tone + the bend-adjusted pitch):
            # per-NOTE pairs — the nth noteOn at a (tick,track) key maps
            # to the bake's nth noteOn there (the file order = the fire
            # order within a key), each with its OWN note + the pbend
            # state at its fire moment.
            vbad = ""
            try:
                rend = KdtRenderer(kp, {name + ".VAB": vp})
                baked_evs = rend.render_events()
                bake_notes = {}
                for be in baked_evs:
                    if be["type"] != "noteOn":
                        continue
                    if end is not None and be["tick"] > end:
                        continue
                    bake_notes.setdefault(
                        (be["tick"], be["track"]), []).append(be)
                live_notes = {}
                pbend = {c: 0x40 for c in range(16)}
                for r in evs:
                    if r["ty"] == "pitchBend":
                        pbend[r["ch"]] = r["val"]
                        continue
                    if r["ty"] != "noteOn" or r["p"] != 1:
                        continue
                    live_notes.setdefault(
                        (r["t"], r["tr"]), []).append((r, dict(pbend)))
                for key in sorted(set(bake_notes) | set(live_notes)):
                    wants = bake_notes.get(key, [])
                    gots = live_notes.get(key, [])
                    if len(wants) != len(gots):
                        vbad += " t%d/tr%d notes %d/%d;" % (
                            key[0], key[1], len(gots), len(wants))
                        continue
                    # the live vo lines of this key, in fire order
                    kvo = [v for v in vos
                           if v["p"] == 1 and v["t"] == key[0]
                           and v["tr"] == key[1]]
                    pos = 0
                    for (lr, pb), be in zip(gots, wants):
                        bvs = be.get("voices", [])
                        lvs = kvo[pos:pos + len(bvs)]
                        pos += len(bvs)
                        if len(lvs) != len(bvs):
                            vbad += " t%d voices %d/%d;" % (
                                key[0], len(lvs), len(bvs))
                            continue
                        for lv, bv in zip(lvs, bvs):
                            if lv["vag"] != bv["vag"] or \
                                    lv["tone"] != bv["tone"]:
                                vbad += " t%d vag/tone %d/%d vs %d/%d;" % (
                                    key[0], lv["vag"], lv["tone"],
                                    bv["vag"], bv["tone"])
                                break
                            # the bend-adjusted expected pitch (the key-on
                            # law, smf_io.c:1163-1173; pbmin/pbmax from the
                            # raw VAB — the fields the bake does not carry)
                            idx = rend.vab.compact_prog(
                                be.get("prog", 0)) * 16 + bv["tone"]
                            base = 0x820 + idx * 32
                            pbmin = rend.vab.data[base + 12]
                            pbmax = rend.vab.data[base + 13]
                            pit = pb.get(lr["ch"], 0x40)
                            # pitch_bend_calc (smf_io.c:413-446; the
                            # products stay < 32768 — the (short) cast
                            # never bites)
                            if pit < 0x40:
                                bc = -(pbmin * 2) * (0x40 - pit) \
                                    if pbmin else 0
                            elif pit == 0x40:
                                bc = 0
                            else:
                                bc = (pbmax * 2) * (pit - 0x3F) \
                                    if pbmax else 0
                            temp = ((lr["n"] & 0x7F) << 7) + bc
                            exp = _note2_pitch(temp >> 7, temp & 0x7F,
                                               bv["center"], bv["shift"],
                                               PITCH_TBL)
                            exp = max(0, min(0x3FFF, exp))
                            if lv["pitch"] != exp:
                                vbad += " t%d pitch %d!=%d;" % (
                                    key[0], lv["pitch"], exp)
                                break
            except Exception as e:
                vbad = "harness: %s" % e
            ok = not bad and not p2bad and not vbad
            if ok:
                passed += 1
            note = "evs=%d bake=%d loops=%d" % (len(evs), len(bake),
                                                len(jumps))
            if bad:
                note += " | PASS1 " + "; ".join(bad[:3])
            if p2bad:
                note += " | PASS2 " + p2bad[:120]
            if vbad:
                note += " | VOICES " + vbad[:160]
            check("%s: 40/40 law row" % name, ok, note)
    check("the 40/40 corpus gate", passed == total and total > 0,
          "%d/%d" % (passed, total))

    # ---- the FOGPOC_BGMDUMP A/B smoke (the keep-green pair) ---------
    print("== the FOGPOC_BGMDUMP A/B on DRU0100 (baked vs live) ==")
    if os.path.isfile(os.path.join(REPO, "DRU0100.glb")):
        with tempfile.TemporaryDirectory(prefix="w234ab_") as tmp:
            stats = {}
            for mode, env in (("baked", {"FOGPOC_KDTLIVE": "0"}),
                              ("live", {"FOGPOC_KDTLIVE": "1"})):
                e = dict(env)
                e["FOGPOC_BGMDUMP"] = "1"
                p = subprocess.run(
                    [BIN, "--glb", os.path.join(REPO, "DRU0100.glb"),
                     "--input", "input", "--audio-dump",
                     os.path.join(tmp, mode + ".wav"),
                     "--audio-seconds", "10"],
                    env=e, capture_output=True, text=True, timeout=600,
                    cwd=REPO)
                out = (p.stdout or "") + (p.stderr or "")
                fired = noteons = loops = None
                for line in out.splitlines():
                    if line.startswith("[bgm] walk: 10.0 s"):
                        try:
                            fired = int(line.split("fired ")[1].split()[0])
                            noteons = int(line.split("noteOn ")[1].
                                          split(",")[0])
                        except Exception:
                            pass
                    if line.startswith("[bgm] walk:") and "loops" in line:
                        try:
                            loops = int(line.split("loops ")[1].
                                        split(";")[0])
                        except Exception:
                            pass
                stats[mode] = (fired, noteons, loops)
            f0, n0, l0 = stats.get("baked", (None, None, None))
            f1, n1, l1 = stats.get("live", (None, None, None))
            check("the A/B fired counts (baked %s vs live %s)" % (f0, f1),
                  f0 is not None and f1 is not None and abs(f1 - f0) <= 2,
                  "baked=%s live=%s" % (f0, f1))
            check("the A/B noteOn counts", n0 is not None and
                  n1 is not None and n1 == n0,
                  "baked=%s live=%s" % (n0, n1))
            check("the A/B loops (±1)", l0 is not None and l1 is not None
                  and abs(l1 - l0) <= 1,
                  "baked=%s live=%s" % (l0, l1))

    print()
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails[:12])))
        sys.exit(1)
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
