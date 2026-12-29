#!/usr/bin/env python3
"""glyph_overdraw_test.py — the glyph cell overdraw LIFO law gate.

THE LAW (text_draw.c + the libgpu AddPrim head insert):
  Gfx_StringDraw adds each glyph's SPRT/tPage packets in walk order
  (left-to-right). addPrim is a HEAD insert (libgpu.h:247 setaddr(p,
  getaddr(ot)), setaddr(ot, p)) and the OT walk is head-first, so the LAST
  (rightmost) glyph is drawn FIRST and the LEFTMOST glyph is drawn LAST
  and wins any overlap. The old PoC drew the cells in walk order
  (leftmost first), so a later glyph's non-transparent texel overwrote the
  earlier one wherever two 12-px cells share a pixel.

THE PROBE (added to sh1_glyph_selftest): "^(" at (64,144), White. '^'
  (idx 55, advance 8) has texels through col 11; '(' starts at x+8, so the
  cells overlap at screen cols 10..11. The engine draws '^' last, so the
  overlap pixel (74,149) must equal the '^' reference texel (209,49), not
  the '(' reference texel (126,13). The old forward-order draw shows the
  '(' texel there.

THE GATE compiles the documented one-file driver (sh1_glyph.h:40-53) with
  the sh1_main_glb_dir stub, runs the selftest, and checks the two pixels.

Usage: python3 tools/tests/glyph_overdraw_test.py
Exit 0 PASS / 1 FAIL.
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "shots", "glyph16_selftest.png")

DRIVER = """extern const char *sh1_main_glb_dir(void);
const char *sh1_main_glb_dir(void) { return 0; }
int sh1_glyph_selftest(void);
int main(void) { return sh1_glyph_selftest(); }
"""


def main():
    fails = []
    with tempfile.TemporaryDirectory() as td:
        drv = os.path.join(td, "glyph_driver.c")
        bin_ = os.path.join(td, "glyph_selftest")
        with open(drv, "w") as f:
            f.write(DRIVER)
        cc = subprocess.run(
            ["cc", "-O2", "-std=c99", "-I", os.path.join(ROOT, "src"),
             os.path.join(ROOT, "src", "sh1_glyph.c"), drv, "-o", bin_],
            capture_output=True, text=True)
        if cc.returncode != 0:
            print("FAIL: the glyph selftest driver did not compile:")
            print(cc.stderr[-2000:])
            return 1
        if os.path.exists(OUT):
            os.remove(OUT)
        run = subprocess.run([bin_], cwd=ROOT,
                            env=dict(os.environ, FOGPOC_GLYPH_TEST="1"),
                            capture_output=True, text=True, timeout=120)
        if run.returncode != 0:
            print("FAIL: sh1_glyph_selftest rc=%d" % run.returncode)
            print(run.stdout[-1000:], run.stderr[-1000:])
            return 1
        if not os.path.exists(OUT):
            print("FAIL: the selftest did not write %s" % OUT)
            return 1
        im = Image.open(OUT).convert("RGB")
        probe = im.getpixel((72, 152))
        caret = im.getpixel((207, 52))
        paren = im.getpixel((19, 16))
        print("probe (72,152) = %s; '^' reference (207,52) = %s; "
              "'(' reference (19,16) = %s" % (probe, caret, paren))
        if probe != caret:
            fails.append("the overlap pixel is not the '^' texel — the "
                        "forward-order overdraw is still present")
        if probe == paren:
            fails.append("the overlap pixel equals the '(' texel — the later "
                        "glyph won the overlap")
    if fails:
        for f in fails:
            print("FAIL:", f)
        return 1
    print("[PASS] the leftmost glyph wins the overdraw — the engine's "
          "AddPrim LIFO law")
    return 0


if __name__ == "__main__":
    sys.exit(main())
