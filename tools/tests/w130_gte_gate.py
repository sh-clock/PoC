#!/usr/bin/env python3
"""w130_gte_gate.py — the W130 GTE fixed-point law differential gate (JS twin).

THE SCOPE: the owner's W130 mandate — the GTE fixed-point transform law in
BOTH renderers. The C renderer already carries it (the W80-b/c landing:
src/sh1_gte.c — swanstation gte.cpp RTPS/UNRDivide verbatim — wired as the
--ps1 default raster path in sh1_render.c/sh1_water.c, proven bit-exact by
the W112 gate tools/tests/gte_rtps_verbatim.py). The JS twin
(tools/camtrack.html — the browser viewer's SH_VERT vertex path) previously
had only a float-clip + post-hoc floor-snap + PushSXY-clamp APPROXIMATION;
W130 lands the verbatim fixed-point law there (the marker-delimited GTE
script block + the perVertexPass register construction + the shGtePos
attribute SH_VERT consumes).

THIS GATE proves the JS twin's arithmetic BIT-EXACT against a reference
computed with the same swanstation semantics on adversarial inputs:

  tools/tests/w130_gte_oracle.c compiles a reference transcribed VERBATIM
  from swanstation gte.cpp (UNRDivide :414-460, RTPS :632-698, MulMatVec
  :462-490, TruncateAndSetMAC/IR :83-126, PushSZ :382-399, PushSXY
  :353-380, CountLeadingZeros common/bitutils.h:11-28) — and CROSS-RUNS
  the PoC's own C TU (src/sh1_gte.c, the W112-proven twin) on every vector
  so the chain closes: JS == oracle == C TU == swanstation.

  The adversarial corpus (deterministic xorshift64*):
    [U] the full 65536-entry rhs sweep x 8 lhs values + the two documented
        quirk pairs (FE3Fh/7F20h, F015h/780Bh -> 20000h saturating to
        1FFFFh WITHOUT the overflow FLAG, gte.cpp:457-458) + the
        behind-camera UNRDivide(H, 0) = 1FFFFh (rhs*2 <= lhs, :416).
    [R] randomized register sets — RT full s16 (negative-heavy), TR full
        s32 (incl. the +-2^43-scale 44-bit MAC wrap corners), V full s16
        negative components, OFX/OFY s32, both sf encodings, both lm
        encodings — plus the saturation-corner battery (TR at the s32
        extremes, V at the s16 bounds, H in {0,1,16,224,0x8000,0xFFFF},
        the PushSXY edges, sz3 = 0 / negative / > 0xFFFF).
    [C] the engine's own compose (decomp vw_calc.c:264-280's
        ldclmv/rtir/stclmv + ldvl/rtirtr/stlvnl call order) — the >>12 MAC
        s32 store + the clamp16 s16 IR window + the s32 translation store,
        on randomized full-range view/model/cam registers.
    [V] the view-register construction (the C twin's gte_build_view on
        DOUBLE feeds — the s16 Q12 llrint quantize, the Q12_TO_Q8 camera
        grid, the u16 H register clamp), incl. the .5 banker's-tie edges.
    [L] the quantizer edges: llrint round-half-EVEN ties, the saturated
        cvt.w.s class (NaN-free hostile doubles).

  PLUS the structural wiring checks (the real camtrack.html text): the
  SH_VERT psx branch consumes shGtePos as the authoritative screen
  position; perVertexPass runs shGteRtps/shGteComposeView/shGteBuildView
  under the psxWobble gate; registerModel registers the shGtePos attribute
  + the node posedInst; the walk's nclip reads the GTE outputs.

usage: python3 tools/tests/w130_gte_gate.py [--rtps N] [--compose N]
       (defaults 300000 / 60000; needs gcc + node)
exit:  0 all PASS, 1 compile failure, oracle self-check failure, or any
       bit mismatch
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))   # tools/tests -> tools -> repo
HTML = os.path.join(ROOT, "tools", "camtrack.html")

# the node-side runner: extracts the W130 marker block from the REAL
# camtrack.html (the exact code the browser runs), evals it together with
# the differential runner below, and consumes the oracle's vector stream
# on stdin.
NODE_RUNNER = r"""
; (function () {
  const lines = DATA.split('\n');
  let nU = 0, nR = 0, nC = 0, nV = 0, nL = 0;
  let mU = 0, mR = 0, mRtu = 0, mC = 0, mV = 0, mL = 0;
  const shown = { U: 0, R: 0, C: 0, V: 0, L: 0 };
  const out = [0, 0, 0];
  const cOut = { rt: [[0, 0, 0], [0, 0, 0], [0, 0, 0]], tr: [0, 0, 0] };
  const vOut = { rt: [[0, 0, 0], [0, 0, 0], [0, 0, 0]], camQ8: [0, 0, 0], h: 0 };
  for (let li = 0; li < lines.length; li++) {
    const ln = lines[li].trim();
    if (!ln) continue;
    const f = ln.split(' ');
    if (f[0] === 'U') {
      const lhs = +f[1], rhs = +f[2], ref = +f[3];
      const got = shGteUnrDivide(lhs, rhs);
      nU++;
      if (got !== ref) {
        mU++;
        if (shown.U < 5) { shown.U++; console.log('MISMATCH U lhs=' + lhs + ' rhs=' + rhs + ' js=' + got + ' ref=' + ref); }
      }
    } else if (f[0] === 'R') {
      const v = [+f[1], +f[2], +f[3]];
      const rt = [[+f[4], +f[5], +f[6]], [+f[7], +f[8], +f[9]], [+f[10], +f[11], +f[12]]];
      const tr = [+f[13], +f[14], +f[15]];
      const h = +f[16], ofx = +f[17], ofy = +f[18], lm = +f[19], sf = +f[20];
      const rSx = +f[21], rSy = +f[22], rSz = +f[23];
      const tSx = +f[24], tSy = +f[25], tSz = +f[26];
      shGteRtps(v[0], v[1], v[2], rt, tr, h, ofx, ofy, lm, sf, out);
      nR++;
      if (out[0] !== rSx || out[1] !== rSy || out[2] !== rSz) {
        mR++;
        if (shown.R < 5) { shown.R++; console.log('MISMATCH R js=(' + out[0] + ',' + out[1] + ',' + out[2] + ') ref=(' + rSx + ',' + rSy + ',' + rSz + ') v=' + v + ' tr=' + tr + ' h=' + h + ' lm=' + lm + ' sf=' + sf); }
      }
      if (out[0] !== tSx || out[1] !== tSy || out[2] !== tSz) {
        mRtu++;
        if (shown.R < 5) { shown.R++; console.log('MISMATCH R-vs-C-TU js=(' + out[0] + ',' + out[1] + ',' + out[2] + ') tu=(' + tSx + ',' + tSy + ',' + tSz + ')'); }
      }
    } else if (f[0] === 'C') {
      const rtV = [[+f[1], +f[2], +f[3]], [+f[4], +f[5], +f[6]], [+f[7], +f[8], +f[9]]];
      const cam = [+f[10], +f[11], +f[12]];
      const rm = [[+f[13], +f[14], +f[15]], [+f[16], +f[17], +f[18]], [+f[19], +f[20], +f[21]]];
      const tm = [+f[22], +f[23], +f[24]];
      const exp = f.slice(25, 37).map(Number);
      shGteComposeView({ rt: rtV, camQ8: cam, h: 224 }, rm, tm, cOut);
      nC++;
      const got = [cOut.rt[0][0], cOut.rt[0][1], cOut.rt[0][2],
                   cOut.rt[1][0], cOut.rt[1][1], cOut.rt[1][2],
                   cOut.rt[2][0], cOut.rt[2][1], cOut.rt[2][2],
                   cOut.tr[0], cOut.tr[1], cOut.tr[2]];
      for (let k = 0; k < 12; k++) {
        if (got[k] !== exp[k]) {
          mC++;
          if (shown.C < 5) { shown.C++; console.log('MISMATCH C k=' + k + ' js=' + got[k] + ' ref=' + exp[k] + ' cam=' + cam + ' tm=' + tm); }
          break;
        }
      }
    } else if (f[0] === 'V') {
      const viewE = f.slice(1, 17).map(Number);
      const camPos = f.slice(17, 20).map(Number);
      const geomH = +f[20];
      const exp = f.slice(21, 34).map(Number);
      shGteBuildView(viewE, camPos, geomH, vOut);
      nV++;
      const got = [vOut.rt[0][0], vOut.rt[0][1], vOut.rt[0][2],
                   vOut.rt[1][0], vOut.rt[1][1], vOut.rt[1][2],
                   vOut.rt[2][0], vOut.rt[2][1], vOut.rt[2][2],
                   vOut.camQ8[0], vOut.camQ8[1], vOut.camQ8[2], vOut.h];
      for (let k = 0; k < 13; k++) {
        if (got[k] !== exp[k]) {
          mV++;
          if (shown.V < 5) { shown.V++; console.log('MISMATCH V k=' + k + ' js=' + got[k] + ' ref=' + exp[k] + ' camPos=' + camPos + ' geomH=' + geomH); }
          break;
        }
      }
    } else if (f[0] === 'L') {
      const which = f[1], v = +f[2], exp = +f[3];
      const got = which === 'llr' ? shGteLlr(v) : shGteF2i(v);
      nL++;
      if (got !== exp) {
        mL++;
        if (shown.L < 5) { shown.L++; console.log('MISMATCH L ' + which + ' v=' + v + ' js=' + got + ' ref=' + exp); }
      }
    }
  }
  console.log('[U] ' + nU + ' cases: ' + mU + ' mismatches');
  console.log('[R] ' + nR + ' cases: ' + mR + ' ref mismatches, ' + mRtu + ' C-TU mismatches');
  console.log('[C] ' + nC + ' cases: ' + mC + ' mismatches');
  console.log('[V] ' + nV + ' cases: ' + mV + ' mismatches');
  console.log('[L] ' + nL + ' cases: ' + mL + ' mismatches');
  const total = mU + mR + mRtu + mC + mV + mL;
  console.log((total ? 'FAIL' : 'PASS') + ': ' + total + ' total mismatches');
  process.exit(total ? 1 : 0);
})();
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rtps", type=int, default=300000)
    ap.add_argument("--compose", type=int, default=60000)
    args = ap.parse_args()

    # ---- extract the W130 block from the REAL camtrack.html -----------------
    with open(HTML, "r", encoding="utf-8") as fp:
        html = fp.read()
    m0 = html.find("/* ==== W130 GTE FIXED-POINT LAW (BEGIN) ==== */")
    m1 = html.find("/* ==== W130 GTE FIXED-POINT LAW (END) ==== */")
    if m0 < 0 or m1 < 0 or m1 < m0:
        print("FAIL: the W130 GTE marker block is missing from "
              "tools/camtrack.html (the gate cannot extract the JS twin)")
        return 1
    gte_js = html[m0 + len("/* ==== W130 GTE FIXED-POINT LAW (BEGIN) ==== */"):m1]

    # ---- compile the oracle -------------------------------------------------
    src = os.path.join(HERE, "w130_gte_oracle.c")
    binpath = tempfile.NamedTemporaryFile(prefix="w130_oracle_",
                                          suffix=".bin", delete=False)
    binpath.close()
    try:
        cc = subprocess.run(
            ["gcc", "-O2", "-Wall", "-Wextra", "-I", os.path.join(ROOT, "src"),
             "-o", binpath.name, src, "-lm"],
            capture_output=True, text=True)
        if cc.returncode != 0:
            print("oracle compile FAILED:\n%s" % cc.stderr)
            return 1

        # ---- run the oracle + the node differential -------------------------
        # node script = the extracted twin code + the runner (the runner
        # reads the whole vector stream from stdin via the DATA splice)
        node_script = gte_js + "\nconst DATA = require('fs').readFileSync(0, 'utf8');\n" + NODE_RUNNER
        nodefile = tempfile.NamedTemporaryFile(prefix="w130_node_", suffix=".js",
                                               delete=False, mode="w")
        nodefile.write(node_script)
        nodefile.close()
        try:
            oracle = subprocess.Popen([binpath.name, str(args.rtps), str(args.compose)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            node = subprocess.run(["node", nodefile.name],
                                  stdin=oracle.stdout,
                                  capture_output=True, text=True, timeout=600)
            oracle.stdout.close()
            oerr = oracle.stderr.read().decode("utf-8", "replace")
            oracle.wait()
            sys.stdout.write(node.stdout)
            if node.stderr.strip():
                sys.stderr.write("[node] %s\n" % node.stderr.strip())
            if oerr.strip():
                sys.stderr.write("[oracle] %s\n" % oerr.strip())
            if oracle.returncode != 0:
                print("GATE FAIL: the oracle self-check failed (the C twin "
                      "diverged from the swanstation transcription — the "
                      "vector stream is untrustworthy)")
                return 1
            if node.returncode != 0:
                print("GATE FAIL: JS-vs-swanstation bit mismatches above")
                return 1
        finally:
            try:
                os.unlink(nodefile.name)
            except OSError:
                pass

        # ---- the structural wiring checks (the real page text) -------------
        checks = [
            ("SH_VERT declares the shGtePos attribute",
             "attribute vec3 shGtePos;" in html),
            ("SH_VERT's psx branch consumes shGtePos as the screen position",
             re.search(r"if \(uPsx > 0\.5\) \{\s*/\* W130", html) is not None
             and "(160.0 + shGtePos.x)" in html),
            ("the old float-snap + stretch branches are GONE from SH_VERT "
             "(the particle shaders keep their own snap law)",
             (lambda sv: sv is not None and "uPsx > 0.5 && clip.w > 0.0" not in sv
              and "1183.0 / 320.0" not in sv)(re.search(
                  r"const SH_VERT = `.*?`;", html, re.S).group(0) if re.search(
                  r"const SH_VERT = `.*?`;", html, re.S) else None)),
            ("perVertexPass builds the GTE view state under psxWobble",
             "const gteOn = V.psxWobble;" in html
             and "shGteBuildView(viewE, V.camPos, 112 * projE[5]" in html),
            ("perVertexPass composes the per-mesh console registers",
             "shGteComposeView(gteV, RmQ12, tmQ8" in html
             and "shGteComposeView(gteV, IDENT, tinQ8" in html),
            ("perVertexPass runs the verbatim RTPS per vertex",
             "shGteRtps(shGteI16(shGteLlr(fx * 256))" in html),
            ("the W80-a2 far pre-cull + the a4 tin window are ported",
             "let hasNear = false;" in html
             and "tinW[c] < -32768 || tinW[c] > 32767" in html),
            ("registerModel registers the shGtePos attribute",
             "geo.setAttribute('shGtePos', shGtePos);" in html),
            ("registerModel resolves the node posedInst",
             "p.userData.ot_base !== undefined" in html
             and "posedInst" in html),
            ("the GTE outputs feed the walk's nclip coords",
             "a.qsx[i] = (160 + sx2) * gteScaleX;" in html),
            ("the GTE SZ3 feeds the exact fog depth",
             "depth = sz3 / 256;" in html),
        ]
        nbad = 0
        for name, ok in checks:
            print(("  PASS  " if ok else "  **FAIL ") + name)
            if not ok:
                nbad += 1
        if nbad:
            print("GATE FAIL: %d structural wiring checks failed" % nbad)
            return 1

        print("GATE PASS: the JS twin's GTE fixed-point law is bit-exact vs "
              "swanstation gte.cpp (and the C TU cross-check) on every "
              "adversarial family; the wiring is live")
        return 0
    finally:
        try:
            os.unlink(binpath.name)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
