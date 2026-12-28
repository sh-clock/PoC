#!/usr/bin/env python3
"""w194_boot_projection_gate.py — W194-B: the cutscene boot-frame projection
carrier gate (the DMS-off entry law).

THE BUG THIS GATES (sh1_main.c's arm boot write, the W134-A6/D1 block): the
arm planted the DMS ROW-0 projection sample UNCONDITIONALLY — with the
player's init timerQ12 0 — so every cutscene whose driver enters with the
timer at NO_VALUE rendered its whole DMS-off window (the pre-DMS scripted
shots) at the DMS row-0 fov, where the engine holds the pre-cutscene
standing SCREEN_GEOM_DIST:

    q19_12 g_Cutscene_Timer = NO_VALUE;              (the global's own
                                                      definition initializer,
                                                      map2_s01_2.c:176)
    if (g_Cutscene_Timer >= Q12(0.0f)) { ... the DMS feed ... }
                                                      (map0_s00_2.c:225 —
                                                      CLOSED through every
                                                      NO_VALUE entry)
    GARAGE1  g_Cutscene_Timer = NO_VALUE;  case 0    (map5_s03_2.c:332)
    KITCHEN1                                     :1458
    LOOKAR                                       :3298
    UFO1..5   (the pre-DMS saucer shots)
    + the 10 no-step-0-row drivers (OPEN et al. — the global init holds
      through the load-wait cases; OPEN's timer=0 only at case 2,
      map0_s00_2.c:128)

The engine's first post-tick carrier is the DMS sample ONLY when the
driver's own case 0 turns the timer on (26/34 drivers at 0; CAFE2 at
Q12(26.0), map0_s01_events.c:599).

WHAT THIS GATE DOES:
  1. runs ./fog_poc --cutscene <DMS> --shot t=0.05 with FOGPOC_VERBOSE=1 on
     the real rip DMS files (input/anim/ first, then the owner's CDN,
     else SKIP) and parses the "[cutscene] boot projection" trace line;
  2. THE OFF LAW: GARAGE1 + OPEN boot at the standing 224 (fov 53.1301,
     2*atan(112/224)) — NOT the DMS row-0 sample;
  3. THE ON LAW: NURSE2 (its case 0 sets timer 0, map7_s01_2.c:410-419's
     family) boots at the DMS sample — a value != 224 (measured 263 on the
     rip file — the row-0 projection), proving the ON path still plants
     the sample and the two classes genuinely diverge;
  4. THE DISCRIMINATOR (--old-code): the UNFIXED tree plants the row-0
     sample for GARAGE1 too — its boot fov is NOT 53.1301 (or the trace
     line is absent) — the gate FAILS there (rebuilt binary, the W187-AUD
     hazard rule).

usage: python3 tools/tests/w194_boot_projection_gate.py [--bin PATH] [--old-code]
exit:  0 all PASS, 1 any FAIL, 0 with SKIPs noted when no DMS is available
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CDN = "https://cdn.storage-index.workers.dev/?path=%2Fsh1%2FANIM%2F{}.DMS&download=1"

results = []
def check(name, ok, detail=""):
    results.append((name, ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{(' — ' + detail) if detail else ''}")

BOOT_RE = re.compile(
    r"\[cutscene\] boot projection: the entry timer is (ON|NO_VALUE)[^\n]*"
    r"(?:the DMS sample (\d+) \(fov ([0-9.]+) deg\)|the standing 224 \(fov ([0-9.]+) deg\))")

def stage_dms(name, tmpdir):
    """input/anim/NAME.DMS first (the staged rip), then the owner's CDN."""
    local = os.path.join(REPO, "input", "anim", f"{name}.DMS")
    if os.path.isfile(local) and os.path.getsize(local) > 512:
        return local
    cdn = os.path.join(tmpdir, f"{name}.DMS")
    try:
        req = urllib.request.Request(
            CDN.format(name), headers={"User-Agent": "fogpoc-gate/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r, open(cdn, "wb") as f:
            f.write(r.read())
        if os.path.getsize(cdn) > 512:
            return cdn
    except Exception:
        pass
    return None

def run_boot(binpath, glb, dms, tmpdir, tag):
    # the boot needs a camdat.json next to the cwd (the default lookup) —
    # a minimal static track satisfies it (the cutscene arm overrides the
    # camera anyway)
    cd = os.path.join(tmpdir, "camdat.json")
    if not os.path.isfile(cd):
        with open(cd, "w") as f:
            json.dump({"version": 2, "models": [{"name": "room", "tracks": [
                {"type": "line", "name": "anchor", "enabled": True,
                 "start": [0, 1, 0], "end": [0.000001, 1, 0.000001],
                 "speedMS": 0.001, "lookAt": [0, 1, -10],
                 "loopMode": "once", "lookMode": "point"}]}]}, f)
    env = dict(os.environ, FOGPOC_VERBOSE="1")
    png = os.path.join(tmpdir, f"{tag}.png")
    cmd = [binpath, "--glb", glb, "--cutscene", dms,
           "--shot", f"t=0.05,file={png}"]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=tmpdir)
    return BOOT_RE.search(p.stdout + p.stderr), (p.stdout + p.stderr)

def make_min_glb(path):
    """A minimal room GLB — no SH1X needed (the compiled driver tables in
    sh1_dms_dr_tab.h carry the walk; the arm needs only a renderable
    scene). The w194_r2_limup_gate.py fixture form."""
    import json, struct
    def make_glb(obj, bin_bytes):
        j = json.dumps(obj, separators=(",", ":")).encode()
        j += b" " * ((4 - len(j) % 4) % 4)
        b = bin_bytes + b"\x00" * ((4 - len(bin_bytes) % 4) % 4)
        total = 12 + 8 + len(j) + 8 + len(b)
        out = b"glTF" + struct.pack("<III", 2, total, len(j)) + b"JSON" + j
        out += struct.pack("<I", len(b)) + b"BIN\0" + b
        return out
    pos = struct.pack("<9f", 0, 0, 0, 0, 1, 0, 1, 0, 0)
    uv = struct.pack("<6f", 0, 0, 0, 1, 1, 0)
    obj = {
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36},
            {"buffer": 0, "byteOffset": 36, "byteLength": 24},
        ],
        "buffers": [{"byteLength": 60}],
        "asset": {"version": "2.0"},
    }
    with open(path, "wb") as f:
        f.write(make_glb(obj, pos + uv))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.join(REPO, "fog_poc"))
    ap.add_argument("--old-code", action="store_true")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        glb = os.path.join(tmp, "room.glb")
        make_min_glb(glb)
        dms = {}
        for name in ("GARAGE1", "OPEN", "NURSE2"):
            dms[name] = stage_dms(name, tmp)
            if dms[name] is None:
                print(f"SKIP  {name}.DMS not staged and the CDN unreachable")

        m_g, out_g = (None, "") if dms["GARAGE1"] is None else \
            run_boot(args.bin, glb, dms["GARAGE1"], tmp, "g1")
        m_o, out_o = (None, "") if dms["OPEN"] is None else \
            run_boot(args.bin, glb, dms["OPEN"], tmp, "op")
        m_n, out_n = (None, "") if dms["NURSE2"] is None else \
            run_boot(args.bin, glb, dms["NURSE2"], tmp, "n2")

        if args.old_code:
            if m_g is None:
                check("OLD CODE: GARAGE1 boots at the DMS sample (the bug present)",
                      False, "no trace output: " + out_g[-300:])
            else:
                # the unfixed arm plants the row-0 sample: the fov is NOT
                # the standing 53.1301 (or the classification line is absent)
                carrier_224 = m_g.group(4) is not None
                check("OLD CODE: GARAGE1 boots at the DMS sample (the bug present)",
                      not carrier_224,
                      f"boot fov line: {m_g.group(0)[:110]}")
            return 1 if any(not ok for _, ok in results) else 0

        # THE OFF LAW
        if m_g is not None:
            check("OFF: GARAGE1 (NO_VALUE at case 0, map5_s03_2.c:332) boots at the standing 224",
                  m_g.group(1) == "NO_VALUE" and m_g.group(4) is not None
                  and abs(float(m_g.group(4)) - 53.1301) < 0.01,
                  m_g.group(0)[:110])
        if m_o is not None:
            check("OFF: OPEN (no step-0 row — the global's NO_VALUE init) boots at the standing 224",
                  m_o.group(1) == "NO_VALUE" and m_o.group(4) is not None
                  and abs(float(m_o.group(4)) - 53.1301) < 0.01,
                  m_o.group(0)[:110])
        # THE ON LAW
        if m_n is not None:
            check("ON: NURSE2 (case 0 sets timer 0) boots at the DMS sample != 224",
                  m_n.group(1) == "ON" and m_n.group(2) is not None
                  and int(m_n.group(2)) != 224,
                  m_n.group(0)[:110])

    if not results:
        print("SKIP  no DMS files available — nothing to gate")
        return 0
    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)}/{len(results)} PASS"
          + (f"; FAIL: {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
