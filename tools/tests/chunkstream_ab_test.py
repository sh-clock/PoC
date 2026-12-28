#!/usr/bin/env python3
"""FLEET-5 (W108-a) — the chunk-stream A/B verification harness.

Proves the per-frame neighbour chunk-stream gate (sh1x_chunkstream_gate,
src/sh1_sh1x_ot.c — the WorldMap_ChunkLoad law, world/map.c:740-807) with
DETERMINISTIC --cam renders of THRF9FD + its THRF9FE neighbour:

  1. LAW TRACE (numeric): FOGPOC_SH1X_DEBUG=1 renders capture the gate's
     per-frame line — the camera's Q8 position, each merged cell's
     distance-to-edge and its ACTIVE flag. Asserted at two cameras:
       - 17 m OUTSIDE THRF9FE's cell  -> distQ8 4352 > 4096 -> DORMANT
       - INSIDE THRF9FE's cell        -> distQ8 0    <= 4096 -> ACTIVE
     (4096 = the engine's exterior pad, map.c:711 `dist -= Q12(1.0f)`
     subtracted on the Q8-scaled distance — see the port's comment.)
  2. PIXEL A/B: gate ON vs gate OFF at the SAME --cam.
       - a camera INSIDE the neighbour cell: gate ON == gate OFF
         (byte-identical) — the neighbour is VISIBLE within the pad.
       - a camera inside the neighbour cell with the neighbour's DECLARED
         cell mis-declared 3 cells away (the W102 A7-F1 hostile-GLB
         pattern, a variant GLB written to a temp dir): gate ON renders
         the room WITHOUT the neighbour — byte-identical to the --maplink
         0 (no-merge) render of the same view — while gate OFF renders
         it (the renders differ). This is the demanded INVISIBLE-outside /
         VISIBLE-within pair: the declared cell sits > the pad from the
         camera, so the gate skips the neighbour's items at render.
     The real-room caveat the harness documents: on the SHIPPED rooms the
     neighbour geometry is pixel-visible only from within ~10 m of its
     cell (the cross-street geometry occludes beyond), which the
     authentic 16 m pad always covers — so on true declarations the gate's
     toggles are always occluded (the real game's pop-in shows on views
     that see over the cross-geometry). The mis-declared variant is the
     deterministic lever that makes the gate's render skip VISIBLE.

Usage: python3 tools/tests/chunkstream_ab_test.py   (from the repo root)
"""
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ENGINE = os.path.join(ROOT, "fog_poc")
MAIN_GLB = os.path.join(ROOT, "glbs", "THRF9FD.glb")
ALL_DIR = os.path.join(ROOT, "glbs_all")       # the neighbour probe dir
CAM_INCELL = "-256.3,1.2,60,-256.3,1.2,50"   # inside THRF9FE's cell
CAM_OUTSIDE = "-256.3,1.2,97,-256.3,1.2,50"   # 17 m outside its cell


def read_glb(path):
    d = open(path, "rb").read()
    assert d[:4] == b"glTF", "not a GLB"
    jlen = struct.unpack_from("<I", d, 12)[0]
    js = json.loads(d[20:20 + jlen])
    rest = d[20 + jlen:]
    return js, rest


def write_glb(path, js, rest):
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    while len(jb) % 4:
        jb += b" "
    total = 12 + 8 + len(jb) + len(rest)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(jb), 0x4E4F534A) + jb + rest
    with open(path, "wb") as f:
        f.write(out)


def build_variant(outdir):
    """the W102-class hostile variants: THRF9FE's mapLink entry's declared
    cell moved 3 cells (dz 1 -> 4) off its baked geometry — the gate then
    tests the declared cell (the hostile-data lever that makes the render
    skip visible); plus a second variant with the FE entry REMOVED (the
    silent-no-op control: the merged-but-masked FE must contribute ZERO
    pixels — the two renders must be byte-identical, which also proves the
    merge itself is render-inert for the gated-out items)."""
    js, rest = read_glb(MAIN_GLB)
    ml = js["scenes"][0]["extras"]["SH1X"]["mapLink"]
    p = os.path.join(outdir, "THRF9FD_csprobe.glb")
    j2 = json.loads(json.dumps(js))
    for nb in j2["scenes"][0]["extras"]["SH1X"]["mapLink"]["neighbors"]:
        if nb["room"] == "THRF9FE":
            nb["dz"] = 4
    write_glb(p, j2, rest)
    q = os.path.join(outdir, "THRF9FD_nofe.glb")
    j3 = json.loads(json.dumps(js))
    ml3 = j3["scenes"][0]["extras"]["SH1X"]["mapLink"]
    ml3["neighbors"] = [nb for nb in ml3["neighbors"] if nb["room"] != "THRF9FE"]
    write_glb(q, j3, rest)
    return p, q


def render(glb, cam, out, chunk_stream=None, merge=None, debug=False):
    cmd = [ENGINE, "--glb", glb, "--input", os.path.join(ROOT, "input"),
           "--maplink-dir", ALL_DIR, "--out", os.path.dirname(out) or ".",
           "--cam", cam + ",60", "--shot", "t=0,file=" + os.path.basename(out)]
    env = dict(os.environ)
    if chunk_stream is not None:
        cmd += ["--chunk-stream", str(chunk_stream)]
    if merge is not None:
        cmd += ["--maplink", str(merge)]
    if debug:
        env["FOGPOC_SH1X_DEBUG"] = "1"
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    assert os.path.exists(out), "render failed: %s\n%s" % (out, r.stderr)
    return r


def gate_trace(r):
    """the [sh1x] chunk-stream line of a debug render"""
    for line in r.stderr.splitlines():
        if line.startswith("[sh1x] chunk-stream:"):
            return line
    return None


def png_diff(a, b):
    """a cheap pixel-diff count (decode via the engine? no — PIL if present;
    otherwise compare bytes and return None for 'differ' cases)"""
    try:
        from PIL import Image
    except ImportError:
        return None
    ia = Image.open(a).convert("RGB").load()
    ib = Image.open(b).convert("RGB").load()
    w, h = Image.open(a).size
    return sum(1 for y in range(h) for x in range(w) if ia[x, y] != ib[x, y])


def main():
    assert os.path.exists(ENGINE), "build fog_poc first (make)"
    assert os.path.exists(MAIN_GLB), MAIN_GLB + " missing"
    tmp = tempfile.mkdtemp(prefix="cs_ab_")
    out = lambda n: os.path.join(tmp, n)

    fails = []

    # ---- 1. the LAW TRACE (numeric) ------------------------------------
    r = render(MAIN_GLB, CAM_OUTSIDE, out("trace_outside.png"), debug=True)
    t = gate_trace(r)
    print("trace @ 17 m outside THRF9FE cell:\n  " + (t or "MISSING"))
    if not t or "cell(-7,-2)" not in t or "ACTIVE" in t:
        fails.append("law trace @ outside: THRF9FE must be dormant (distQ8 4352 > pad 4096)")
        print("  FAIL: THRF9FE dormant expected")
    else:
        print("  PASS: THRF9FE dormant (no ACTIVE)")

    r = render(MAIN_GLB, CAM_INCELL, out("trace_incell.png"), debug=True)
    t = gate_trace(r)
    print("trace @ inside THRF9FE cell:\n  " + (t or "MISSING"))
    if not t or "cell(-7,-2) distQ8 0" not in t or "ACTIVE" not in t:
        fails.append("law trace @ inside: THRF9FE must be ACTIVE at distQ8 0")
        print("  FAIL: THRF9FE ACTIVE at dist 0 expected")
    else:
        print("  PASS: THRF9FE ACTIVE (distQ8 0 <= pad)")

    # ---- 2. PIXEL A/B at the in-cell camera ---------------------------
    a = out("incell_gated.png")
    b = out("incell_nogate.png")
    render(MAIN_GLB, CAM_INCELL, a, chunk_stream=1)
    render(MAIN_GLB, CAM_INCELL, b, chunk_stream=0)
    same = open(a, "rb").read() == open(b, "rb").read()
    print("in-cell A/B: gate ON == gate OFF (neighbour VISIBLE within the pad): %s"
          % ("PASS" if same else "FAIL"))
    if not same:
        fails.append("in-cell: gate ON must equal the static merge render")

    # ---- 3. the DECLARED-CELL variant (the demanded invisible state) ---
    var, varNoFe = build_variant(tmp)
    c = out("variant_gated.png")
    d = out("variant_nogate.png")
    g = out("variant_nofe_gated.png")
    render(var, CAM_INCELL, c, chunk_stream=1)
    render(var, CAM_INCELL, d, chunk_stream=0)
    render(varNoFe, CAM_INCELL, g, chunk_stream=1)
    same_nofe = open(c, "rb").read() == open(g, "rb").read()
    differ = open(c, "rb").read() != open(d, "rb").read()
    print("variant A/B: gate ON == the no-FE control render (the merged-but-"
          "masked neighbour contributes ZERO pixels): %s"
          % ("PASS" if same_nofe else "FAIL"))
    print("variant A/B: gate ON != gate OFF (the skip is visible): %s"
          % ("PASS" if differ else "FAIL"))
    if not same_nofe:
        fails.append("variant: gate ON must equal the no-FE control render")
    if not differ:
        fails.append("variant: gate ON must differ from gate OFF")
    nd = png_diff(c, d)
    if nd is not None:
        print("  pixel diff gate ON vs OFF: %d px" % nd)

    # ---- summary --------------------------------------------------------
    print("\nchunkstream A/B: %s (%d fail%s)"
          % ("ALL PASS" if not fails else "FAIL",
             len(fails), "s" if len(fails) != 1 else ""))
    for f in fails:
        print("  - " + f)
    print("evidence dir: %s" % tmp)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
