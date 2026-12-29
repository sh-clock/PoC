#!/usr/bin/env python3
"""w207_camclip_test.py — the W207 camtrack near-plane law gate.

THE BLOCK (the W203 record's remains item 7): camtrack.html's three.js
camera near plane vs the PS1 engine's clip law. The PS1 has NO near plane
in the projection sense: the GTE RTPS saturates (PushSZ clamps a negative
depth to SZ3 = 0, UNRDivide saturates the reciprocal to 0x1FFFF, PushSXY
pins the screen coord to the [-1024,1023] FIFO window) and the quad is
drawn STRETCHED at its clamped OTZ bucket — Gfx_MeshDraw keeps a quad
whose MAX-vertex OTZ is <= 32 at 32 (`<= 32 -> 32`, bodyprog_80056D8C.c:
726-728) and addPrim's it; only `<= 0` (all-behind) and `> field_1C`
(far) skip (:721/:731-733). The C twin implements this verbatim
(sh1_render.c:1217-1254 the w77 stretch; sh1_water.c:5782-5794 the
"THE PS1 HAS NO NEAR PLANE" law note).

THE DEFECT this gate proves fixed: camtrack.html's faithful RT pass
(the "TRACK CAM" PiP) carries every kept quad at its flat OT slab as the
clip w (SH_VERT: gl_Position = (ndc*slab, zclip(slab), slab), slab =
(MAX_SZ_Q8>>3)/32 + 1/64 >= 9/64 m — the `OTZ <= 32 -> 32' floor), so the
GPU near clip drops a quad WHOLE exactly when near > its slab (all of the
quad's vertices share the one slab). frameModel's old law set the hero
camera's near to the ORBIT camera's editor heuristic
(near = max(diag/2000, 0.005)), which exceeds the 9/64 m slab floor for
every room GLB with box diag > 281.25 m — THRF9FD (diag 300.26 m) drew at
near 0.15013 m and DROPPED the `OTZ <= 32 -> 32' clamped quads (the
at-camera stretch class) the engine always draws. The old small-room
floor (0.005 m) sat below the depth-precision floor (adjacent OT buckets
must stay separable in the RT's 24-bit depth buffer at the far-cull slab
60.890625 m: n >= 32*d^2*2^-24 = 0.0070718 m) — the z-fight class.

THE FIX: near = 1/32 m (ONE OT BUCKET, the Q8>>3 grid unit) at the three
faithful-path sites (the rtCam + pipCam constructions, frameModel's
pipCam.near — decoupled from the orbit camera's editor heuristic), from
the two bounds:
  (upper) near < 9/64 m keeps the whole slab grid inside the clip volume
          (1/32 = 2/64: a 3.5-bucket margin);
  (lower) near >= 32*d_far^2*2^-24 with a ~4-ULP float32 rounding margin
          (1/32 gives a 4.42-ULP adjacent-bucket gap at 60.890625 m).

GATE SECTIONS
  A. the engine law from the LIVE sources (the C twin + the decomp +
     swanstation; the read-only refs skip loudly when absent);
  B. the camtrack.html near-plane site census == the fix (every camera
     near site classified; the mirror + the slab law + the depth law
     intact; every script block still parses);
  C. the A/B: the shipped root GLBs' diags measured live, then the REAL
     embedded three.js r170 (imported from the page's own importmap by
     node) computes z_ndc(9/64) under the pristine laws vs the branch —
     pristine THRF9FD DROPS the min-slab quad, the branch keeps it — plus
     the independent python arithmetic cross-check. (WebGL rasterization
     itself is not headless-runnable here — same disclosure as the W128-D
     gate: the numeric A/B runs the page's own three.js matrix code path,
     not the GPU rasterizer.);
  D. the self-contained camtrack battery (no regressions).

usage: python3 tools/tests/w207_camclip_test.py [pooroot] [decomp] [swanstation]
exit:  0 all PASS, 1 any FAIL
"""
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))   # .../tools/tests -> the repo root
if len(sys.argv) > 1 and os.path.isdir(os.path.join(sys.argv[1], "tools")):
    ROOT = os.path.abspath(sys.argv[1])
HTML = os.path.join(ROOT, "tools", "camtrack.html")
DEC = sys.argv[2] if len(sys.argv) > 2 else os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/decomp")
SWAN = sys.argv[3] if len(sys.argv) > 3 else "/home/z/my-project/repos/swanstation"

PASS = FAIL = SKIP = 0


def ok(msg):
    global PASS
    PASS += 1
    print("  PASS  " + msg)


def bad(msg):
    global FAIL
    FAIL += 1
    print("  **FAIL " + msg)


def skip(msg):
    global SKIP
    SKIP += 1
    print("  SKIP  " + msg + " (loudly disclosed)")


def check(cond, msg):
    ok(msg) if cond else bad(msg)


def rd(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


print("== W207 camtrack near-clip law gate ==")
print("   camtrack.html: " + HTML)
html = rd(HTML)

# --------------------------------------------------------------------------
print("\n[A] THE ENGINE LAW (the live sources)")
# A1 — the C twin's w77 no-near-clip stretch (sh1_render.c)
r = os.path.join(ROOT, "src", "sh1_render.c")
if os.path.exists(r):
    src = rd(r)
    i = src.find("w77 — THE PS1 NO-NEAR-CLIP STRETCH")
    check(i >= 0, "A1: sh1_render.c carries the w77 no-near-clip stretch law block")
    seg = src[max(0, i - 300):i + 4000] if i >= 0 else ""
    check("if (cw <= 1e-6f) {" in seg and "o->z = 0.0f;" in seg,
          "A1: the behind-camera branch (cw <= 1e-6f) pins Sx/Sy to the "
          "GTE_SAT window and saturates z to SZ3 = 0")
    check("GTE_SAT_X_MAX" in seg and "GTE_SAT_Y_MIN" in seg,
          "A1: the PushSXY window pins are the shared GTE_SAT_* constants")
    check("gte.cpp:382-399" in src and "gte.cpp:416-420" in src
          and "gte.cpp:353-380" in src,
          "A1: the swanstation cites (PushSZ :382-399, UNR :416-420, "
          "PushSXY :353-380) present at the law block")
else:
    skip("A1: src/sh1_render.c not found")

# A2 — the C twin's ps1-mode law note (sh1_water.c)
r = os.path.join(ROOT, "src", "sh1_water.c")
if os.path.exists(r):
    src = rd(r)
    check("w77 — THE PS1 HAS NO NEAR PLANE" in src,
          "A2: sh1_water.c carries the 'THE PS1 HAS NO NEAR PLANE' law note")
    check("!R->opts.ps1 && (a->z <= 0.05f || b->z <= 0.05f || c->z <= 0.05f)" in src,
          "A2: the 0.05 per-tri discard is --modern-ONLY (never the ps1 path)")
else:
    skip("A2: src/sh1_water.c not found")

# A3 — the C twin's oversized-primitive DROP (sh1_raster.c): the clip the
# GPU DOES perform after the saturation — drop, not clip
r = os.path.join(ROOT, "src", "sh1_raster.c")
if os.path.exists(r):
    src = rd(r)
    check("GPU_MAX_PRIMITIVE_WIDTH" in src and "GPU_MAX_PRIMITIVE_HEIGHT" in src,
          "A3: sh1_raster.c carries the 1024x512 oversized-primitive drop")
    check("oversized primitive is dropped, not clipped" in src,
          "A3: the size-limit law note (drop, not clip) is present")
else:
    skip("A3: src/sh1_raster.c not found")

# A4 — the decomp's OTZ law (Gfx_MeshDraw)
p = os.path.join(DEC, "src", "bodyprog", "gfx", "bodyprog_80056D8C.c")
if os.path.exists(p):
    src = rd(p)
    lines = src.splitlines()

    def at(n):  # 1-based decomp line
        return lines[n - 1] if 0 < n <= len(lines) else ""
    check("field_18 <= 0" in at(721) and "continue;" in at(723),
          "A4: decomp bodyprog_80056D8C.c:721-723 — MAX-vertex OTZ `<= 0 -> continue'")
    check("field_18 <= 32" in at(726) and "field_18 = 32;" in at(728),
          "A4: decomp bodyprog_80056D8C.c:726-728 — the `<= 32 -> 32' clamp "
          "(the min-slab class the engine DRAWS)")
    check("field_18 > scratchData->field_380.s_0.field_1C" in at(731),
          "A4: decomp bodyprog_80056D8C.c:731-733 — the far cull `> field_1C -> continue'")
    check("gte_NormalClip" in at(736),
          "A4: decomp bodyprog_80056D8C.c:736 — the dual gte_NormalClip backface test")
else:
    skip("A4: the decomp checkout not found at " + DEC)

# A5 — swanstation's saturation laws (the ground truth the cites name)
p = os.path.join(SWAN, "src", "core", "gte.cpp")
if os.path.exists(p):
    src = rd(p)
    check("static void PushSXY" in src and "x = -1024" in src and "x = 1023" in src,
          "A5: swanstation gte.cpp:353-380 — PushSXY saturates to [-1024,1023]")
    check("static void PushSZ" in src and "value = 0;" in src,
          "A5: swanstation gte.cpp:381-399 — PushSZ clamps a negative depth to 0")
    check("static uint32_t UNRDivide" in src and "return 0x1FFFF;" in src,
          "A5: swanstation gte.cpp:414-420 — UNRDivide rhs*2 <= lhs -> 0x1FFFF")
else:
    skip("A5: the swanstation checkout not found at " + SWAN)

# --------------------------------------------------------------------------
print("\n[B] THE CAMTRACK NEAR-PLANE SITE CENSUS (== the fix)")

# B1 — enumerate EVERY camera-near site: the PerspectiveCamera
# constructions (the near is the 3rd positional argument) + the .near=
# assignments (skip the base64 importmap blob line)
sites = []
for m in re.finditer(r"(?m)^.*(?:new (?:three|THREE)\.PerspectiveCamera\(|\.near\s*=).*$",
                     html):
    line = m.group(0)
    if len(line) > 400 or "base64," in line:
        continue
    s = line.strip()
    # comments and the orbit-view FOG distance (a different law) are not
    # camera near-plane sites
    if s.startswith("*") or s.startswith("//") or "scene.fog.near" in s:
        continue
    sites.append(s)
print("   the camera near sites found (constructions + assignments):")
for s in sites:
    print("     | " + s[:150])
joined = "\n".join(sites)
check(len(sites) == 6,
      "B1: exactly 6 camera-near sites (3 constructions + the frameModel pair "
      "+ the per-frame mirror; got %d)" % len(sites))
check("V.rtCam = new three.PerspectiveCamera(60, V.RT_W / V.RT_H, 1.0 / 32.0, 120);" in joined,
      "B1: the rtCam construction near == 1/32 m (the RT camera — the faithful pass)")
check("pipCam = new THREE.PerspectiveCamera(60, 4 / 3, 1.0 / 32.0, 100);" in joined,
      "B1: the pipCam construction near == 1/32 m (the hero camera)")
check("orbitCam = new THREE.PerspectiveCamera(55, 1, 0.05, 100);" in joined and
      "orbitCam.near = Math.max(diag / 2000, 0.005);" in joined,
      "B1: the ORBIT camera keeps its own editor heuristic (the plain-material "
      "editor view — not an engine surface; unchanged by design)")
check("pipCam.near = 1.0 / 32.0;" in joined,
      "B1: frameModel sets pipCam.near = 1/32 m — the engine-derived constant, "
      "DECOUPLED from the orbit camera")
check("pipCam.near = orbitCam.near;" not in html,
      "B1: the old coupling (pipCam.near = orbitCam.near) is GONE")
check("V.rtCam.near = cam.near; V.rtCam.far = cam.far;" in html,
      "B1: syncAndDraw's per-frame mirror (rtCam.near = cam.near) is INTACT — "
      "the RT pass follows the hero camera")
check("pipCam.far = orbitCam.far;" in html,
      "B1: the far plane keeps the editor's diag*40 (the engine far cull caps "
      "every drawn slab at 60.89 m — far only remaps depth monotonically)")

# B2 — the slab law the near plane must not break (SH_VERT + the walk)
check("gl_Position = vec4(ndc * bucketDepth, zclip, bucketDepth);" in html,
      "B2: SH_VERT carries every quad at its flat OT slab as the clip w "
      "(the all-or-nothing near-clip precondition)")
check("if (mz < 32) mz = 32;        /* engine: OTZ <= 32 -> 32 */" in html,
      "B2: the walk's `OTZ <= 32 -> 32' clamp (the min-slab class) is intact")
check("slabM = (mz >> 3) / 32 + (1.0 / 64.0);" in html
      and "slabM = (cq8 >> 3) / 32 + (1.0 / 64.0);" in html,
      "B2: the slab expressions (OPAQUE max-vertex / MASK anchor) are intact")
check("float zclip = projectionMatrix[2].z * (-bucketDepth) + projectionMatrix[3].z;" in html,
      "B2: SH_VERT's zclip is the projection of the SLAB (the near plane only "
      "remaps it — never clips a legal slab)")
check("depthFunc: three.LessDepth" in html,
      "B2: the shMat depth law (LESS — the within-bucket LIFO tie) is intact")

# B3 — every script block still parses (the W128-D gate's form)
node = subprocess.run(["node", "-e", """
const { readFileSync } = require('fs');
const html = readFileSync(process.argv[1], 'utf8');
const re = /<script\\b[^>]*>([\\s\\S]*?)<\\/script>/gi;
let m, i = 0, bad = 0;
while ((m = re.exec(html))) {
  try { new Function(m[1]); } catch (e) { if (i > 0) bad++; }
  i++;
}
console.log(bad + ' ' + i);
""", HTML], capture_output=True, text=True)
if node.returncode == 0:
    nbad, ntot = node.stdout.split()
    check(nbad == "0",
          "B3: every camtrack.html script block parses (%s blocks, 0 broken)" % ntot)
else:
    skip("B3: node unavailable — the script-block parse check did not run")

# --------------------------------------------------------------------------
print("\n[C] THE A/B (the shipped GLBs measured live + the real embedded three.js)")

SLAB_MIN = 9.0 / 64.0          # (32>>3)/32 + 1/64 — the `OTZ <= 32 -> 32' floor
FAR_CULL_SLAB = 1948.0 / 32 + 1.0 / 64.0   # (0x79C<<3 Q8)>>3 /32 + 1/64 = 60.890625
ULP24 = 2.0 ** -24


def glb_diag(path):
    """the room GLB's Box3 diagonal — the camtrack editor's own loaded.diag
    (three.js Box3.setFromObject over every POSITION accessor's min/max)."""
    with open(path, "rb") as f:
        data = f.read()
    magic, _, length = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        return None
    off, js = 12, None
    while off < length:
        clen, ctype = struct.unpack("<II", data[off:off + 8])
        if ctype == 0x4E4F534A:
            js = json.loads(data[off + 8:off + 8 + clen])
        off += 8 + clen
    gmin, gmax = [1e30] * 3, [-1e30] * 3
    for acc in js.get("accessors", []):
        if acc.get("type") == "VEC3" and "min" in acc:
            for i in range(3):
                gmin[i] = min(gmin[i], acc["min"][i])
                gmax[i] = max(gmax[i], acc["max"][i])
    return math.sqrt(sum((gmax[i] - gmin[i]) ** 2 for i in range(3)))


diags = {}
for name in ("THRF9FD", "SPU0401", "DRU0100"):
    p = os.path.join(ROOT, name + ".glb")
    if os.path.exists(p):
        diags[name] = glb_diag(p)
if diags:
    for k, v in diags.items():
        old_near = max(v / 2000.0, 0.005)
        verdict = "VIOLATES the 9/64 slab floor" if old_near > SLAB_MIN else "was inside"
        print("   %s: box diag %.2f m -> old near %.5f m (%s) -> new near 0.03125 m"
              % (k, v, old_near, verdict))
    check("THRF9FD" in diags and max(diags["THRF9FD"] / 2000.0, 0.005) > SLAB_MIN,
          "C1: the THRF9FD class measured live — the OLD law's near (%.5f m) "
          "exceeds the 9/64 m minimum slab"
          % max(diags["THRF9FD"] / 2000.0, 0.005))
else:
    skip("C1: no root GLBs found — the live diag measurement did not run")

# C2 — the REAL embedded three.js (imported from the page's own importmap)
m = re.search(r"<script type=\"importmap\">\s*(\{.*?\})\s*</script>", html, re.S)
b64 = None
if m:
    try:
        b64 = json.loads(m.group(1))["imports"]["three"].split("base64,", 1)[1]
    except Exception:
        b64 = None
diag = diags.get("THRF9FD", 300.26)
FAR = diag * 40.0
if b64:
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False) as tf:
        tf.write("""/* the page's OWN three.js r170 — the REAL PerspectiveCamera code path */
const THREE = await import('data:text/javascript;base64,' + %r);
const SLAB_MIN = %r, FAR = %r, FAR_CULL_SLAB = %r, ULP24 = %r;
function proj(near, far) {
  const c = new THREE.PerspectiveCamera(60, 320 / 224, near, far);
  c.updateProjectionMatrix();
  return c.projectionMatrix.elements;
}
/* SH_VERT verbatim: zclip = P[2].z*(-slab) + P[3].z; z_ndc = zclip/slab */
function zndc(near, far, slab) {
  const p = proj(near, far);
  return (p[10] * (-slab) + p[14]) / slab;
}
function win(near, far, d) {
  const p = proj(near, far);
  return ((p[10] * (-d) + p[14]) / d + 1) / 2;
}
const out = {
  rev: THREE.REVISION,
  pristine_thrff9fd: zndc(%r, FAR, SLAB_MIN),      /* near = diag/2000   */
  pristine_construction: zndc(0.05, FAR, SLAB_MIN), /* the old 0.05 const */
  pristine_smallfloor: zndc(0.005, FAR, SLAB_MIN),  /* the old 0.005 floor */
  branch: zndc(1 / 32, FAR, SLAB_MIN),
  sep_branch_ulp: (win(1 / 32, FAR, FAR_CULL_SLAB) - win(1 / 32, FAR, FAR_CULL_SLAB - 1 / 32)) / ULP24,
  sep_old005_ulp: (win(0.005, FAR, FAR_CULL_SLAB) - win(0.005, FAR, FAR_CULL_SLAB - 1 / 32)) / ULP24,
};
console.log(JSON.stringify(out));
""" % (b64, SLAB_MIN, FAR, FAR_CULL_SLAB, ULP24,
       max(diag / 2000.0, 0.005)))
        script = tf.name
    r = subprocess.run(["node", script], capture_output=True, text=True,
                       timeout=120)
    os.unlink(script)
    if r.returncode == 0:
        res = json.loads(r.stdout.strip().splitlines()[-1])
        print("   the embedded three.js r%s A/B (THRF9FD: near %.5f, far %.1f):"
              % (res["rev"], max(diag / 2000.0, 0.005), FAR))
        print("     pristine diag law   z_ndc(9/64) = %+.6f  -> %s"
              % (res["pristine_thrff9fd"],
                 "DROPPED (wholly outside the near clip)" if res["pristine_thrff9fd"] < -1 else "kept"))
        print("     pristine 0.05 const z_ndc(9/64) = %+.6f  -> kept"
              % res["pristine_construction"])
        print("     pristine 0.005 floor z_ndc(9/64) = %+.6f  -> kept"
              % res["pristine_smallfloor"])
        print("     BRANCH near=1/32   z_ndc(9/64) = %+.6f  -> kept"
              % res["branch"])
        print("     adjacent-bucket gap @ %.6f m: branch %.2f ULP / old 0.005 floor %.2f ULP"
              % (FAR_CULL_SLAB, res["sep_branch_ulp"], res["sep_old005_ulp"]))
        check(res["pristine_thrff9fd"] < -1.0,
              "C2: PRISTINE THRF9FD law DROPS the min-slab quad (z_ndc < -1) — "
              "the engine draws it stretched (the defect, reproduced)")
        check(res["pristine_construction"] > -1.0,
              "C2: the old 0.05 construction constant was NOT the defect "
              "(the frameModel diag law was)")
        check(res["branch"] > -1.0,
              "C2: the BRANCH keeps the min-slab quad (z_ndc > -1) — the "
              "no-near-clip stretch class survives")
        check(res["sep_branch_ulp"] >= 4.0,
              "C2: the branch's adjacent-OT-bucket depth gap at the far-cull "
              "slab is %.2f ULP (>= 4 — above the float32 zclip rounding "
              "floor; the v5/W128-D bucket-order contract holds)" % res["sep_branch_ulp"])
        check(res["sep_old005_ulp"] < 1.0,
              "C2: the OLD 0.005 small-room floor's gap was %.2f ULP (< 1 — "
              "the adjacent-bucket collision/z-fight class the constant also "
              "repairs)" % res["sep_old005_ulp"])
    else:
        bad("C2: the embedded-three A/B failed to run: " + r.stderr[:200])
else:
    skip("C2: the importmap three module not found — the embedded-three A/B "
         "did not run (the C3 arithmetic below still enforces the law)")

# C3 — the independent python cross-check (the exact three.js
# makePerspective formula: P[10] = (f+n)/(n-f), P[14] = 2fn/(n-f))
def py_zndc(near, far, d):
    p10 = (far + near) / (near - far)
    p14 = 2 * far * near / (near - far)
    zclip = p10 * (-d) + p14
    return zclip / d


def py_win(near, far, d):
    return (py_zndc(near, far, d) + 1) / 2


check(abs(py_zndc(0.05, 120, 0.05) + 1.0) < 1e-9 and abs(py_zndc(0.05, 120, 120) - 1.0) < 1e-9,
      "C3: the python cross-check formula pins near->-1 / far->+1 exactly "
      "(the three.js makePerspective law)")
v_pristine = py_zndc(max(diag / 2000.0, 0.005), FAR, SLAB_MIN)
v_branch = py_zndc(1 / 32, FAR, SLAB_MIN)
check(v_pristine < -1.0 and v_branch > -1.0,
      "C3: python cross-check — pristine %.6f (< -1, dropped) vs branch "
      "%+.6f (kept)" % (v_pristine, v_branch))
sep = py_win(1 / 32, FAR, FAR_CULL_SLAB) - py_win(1 / 32, FAR, FAR_CULL_SLAB - 1 / 32)
check(sep >= 4 * ULP24,
      "C3: the branch adjacent-bucket gap %.3e >= 4 ULP (%.2f ULP)"
      % (sep, sep / ULP24))
# the threshold + floor arithmetic (the derivation the comment carries)
thr = 2000.0 * SLAB_MIN
check(abs(thr - 281.25) < 1e-9,
      "C3: the violation threshold diag = 2000*9/64 = %.2f m (THRF9FD's "
      "%.2f m is the shipped flagship over it)" % (thr, diag))
floor1ulp = 32 * FAR_CULL_SLAB ** 2 * ULP24
check(abs(floor1ulp - 0.0070713) < 2e-6,
      "C3: the 1-ULP precision floor n = 32*d^2*2^-24 = %.7f m (the old "
      "0.005 floor sat below it; 1/32 = 0.03125 sits 4.42x above it)" % floor1ulp)
check(1.0 / 32.0 < SLAB_MIN and 1.0 / 32.0 > floor1ulp,
      "C3: near = 1/32 m sits inside the legal window (%.7f, %.7f)"
      % (floor1ulp, SLAB_MIN))

# --------------------------------------------------------------------------
print("\n[D] THE CAMTRACK BATTERY (the self-contained gates; no regressions)")
BATTERY = [
    ("w128_d3_camtrack_audit.mjs", []),          # the W128-D law gate (21 checks)
    ("camtrack_w154_bb_family_test.mjs", []),    # the billboard family
    ("camtrack_bedgain_harness.mjs", []),
    ("camtrack_ambient_embed_gate.mjs", []),
    ("camtrack_cli_weather_gate.mjs", []),
    ("camtrack_bgm_cc7_gate.mjs", []),           # the W137 stream-CC7 carry
    ("camtrack_xa_align_harness.mjs", []),
    ("camtrack_xa_volserial_harness.mjs", []),
    ("camtrack_xa_cap640_harness.mjs", []),
    ("camtrack_xa_stopfade_harness.mjs", []),
    ("camtrack_w127_roombed_audit.mjs", []),
]
for script, extra in BATTERY:
    p = os.path.join(HERE, script)
    if not os.path.exists(p):
        skip("D: %s not found" % script)
        continue
    # the .mjs gates resolve their fixtures relative to the repo root or
    # their own dir; camtrack_w154 reads 'tools/camtrack.html' (cwd=root)
    r = subprocess.run(["node", p] + extra, capture_output=True, text=True,
                       timeout=240, cwd=ROOT)
    npass = len(re.findall(r"(?m)^\s*PASS\b", r.stdout))
    nfail = len(re.findall(r"(?m)^\s*\*{0,2}FAIL\b", r.stdout))
    check(r.returncode == 0 and nfail == 0,
          "D: %-36s %s (%d pass lines)" % (script,
          "GREEN" if r.returncode == 0 and nfail == 0 else "FAILED", npass))
    if r.returncode != 0:
        print("        " + r.stdout.strip().splitlines()[-1][:160])

print("\n== W207 camclip gate: %d pass, %d fail, %d skip ==" % (PASS, FAIL, SKIP))
sys.exit(1 if FAIL else 0)
