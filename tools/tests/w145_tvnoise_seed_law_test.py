#!/usr/bin/env python3
"""w145_tvnoise_seed_law_test.py — W145: the TV-noise LCG's POWER-ON SEED law
(the BIN-extracted boot state of D_800DB914 / D_800DB918).

THE ENGINE LAW (read LIVE from the decomp by this gate, never hardcoded):
the map4 TV-noise LCG func_800D7394 (src/maps/map4_s03/map4_s03.c:406-415) is

    if (g_DeltaTime != Q12(0.0f)) {
        D_800DB914 = ((s32)(D_800DB918 * 0x7169AC35) >> 3) ^ 0xA547B39E;
        D_800DB918 = ((u32)(D_800DB914 * 0x892D719C) >> 3) ^ 0xC65A4B97;
    }
    return (u16)D_800DB914 & SHRT_MAX;

so the s1 slot is D_800DB914 (the RETURNED masked state, computed FROM s2)
and the s2 slot is D_800DB918 — the PoC's sh_tv_lcg (src/sh1_tvnoise.c:46-54)
maps lcgS1<->D_800DB914 / lcgS2<->D_800DB918 by the same body shape. Both are
FILE-BACKED .data (overlay base 0x800C9578, no .bss segment — configs/USA/
maps/map4_s03.yaml; only func_800D7394 writes them, the map init func_800D7408
does NOT reset them), so the POWER-ON seeds are the compiled overlay's bytes:
VIN/MAP4_S03.BIN offset 0x1239C (D_800DB914) = 0x00000000 and offset 0x123A0
(D_800DB918) = 0x0007A120 = 500000 (95488-byte BIN, re-extracted by the W145
agent with struct.unpack; set $W145_MAP4_S03_BIN to re-extract locally).

THE BUG THIS GATES (W145, pre-fix — the CONTROL): src/sh1_scene.c seeded
`a->lcgS1 = 0; a->lcgS2 = 0;` — the port's s2 boots 0 where the engine boots
500000, so EVERY TV-noise LCG draw (the 3 per-screen paint UV windows, the
state-machine draws) diverges from the engine from the FIRST draw (control
harness: draw1/draw2/draw3 = 13214/6976/27002 at s2=0 vs 2282/24948/6992 at
s2=500000). The exact in-repo precedent: the map7 strike LCG's BIN-extracted
seeds D_800ED73C = 0 / D_800ED740 = 500000 (src/sh1_lightning.c:215-218,
`static int32_t g_lnStrikeS2 = 500000;`).

THE GATE asserts, against the LIVE decomp + the PoC sources:
  1. the decomp LCG body: the s1-from-s2 multiplier 0x7169AC35 + XOR
     0xA547B39E, the s2-from-s1 multiplier 0x892D719C + XOR 0xC65A4B97,
     the D_800DB914->D_800DB918 dependency order, and the SHRT_MAX mask;
  2. the PoC's sh_tv_lcg carries the same FORM (lcgS1 computed FROM lcgS2,
     lcgS2 from lcgS1, the 0x7FFF mask) and the defaults in sh1_scene.c's
     parser are the same four engine literals;
  3. src/sh1_scene.c seeds lcgS1 = 0 AND lcgS2 = 500000 (pristine main
     seeds s2 = 0 and FAILS here — the CONTROL);
  4. the lightning precedent still seeds its own strike LCG s2 = 500000;
  5. (optional, $W145_MAP4_S03_BIN) the BIN words at 0x1239C/0x123A0 are
     0/500000 — SKIPped when the BIN is not staged locally.

usage: python3 tools/tests/w145_tvnoise_seed_law_test.py
env:   SH1_DECOMP (default /home/z/my-project/silent-hill-decomp),
       W145_MAP4_S03_BIN (optional VIN/MAP4_S03.BIN re-extraction).
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import struct
import sys

POC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def find_decomp():
    cands = [os.environ.get("SH1_DECOMP", ""),
             "/home/z/my-project/silent-hill-decomp",
             os.path.join(os.path.dirname(POC), "silent-hill-decomp"),
             "/home/z/my-project/repos/silent-hill-decomp"]
    for c in cands:
        if c and os.path.isfile(os.path.join(
                c, "src/maps/map4_s03/map4_s03.c")):
            return c
    print("FAIL: silent-hill-decomp not found (set SH1_DECOMP)")
    sys.exit(2)


DEC = find_decomp()


def read(p):
    return open(p, encoding="utf-8", errors="replace").read()


def lines_of(src, pat):
    """1-based line numbers of every line matching pat."""
    return [i + 1 for i, ln in enumerate(src.splitlines())
            if re.search(pat, ln)]


dec_map4 = read(os.path.join(DEC, "src/maps/map4_s03/map4_s03.c"))
poc_scene = read(os.path.join(POC, "src/sh1_scene.c"))
poc_tv = read(os.path.join(POC, "src/sh1_tvnoise.c"))
poc_ln = read(os.path.join(POC, "src/sh1_lightning.c"))

fails = []


def check(label, ok, note=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + note) if note else ""))
    if not ok:
        fails.append(label)


# ------------------- 1. the decomp LCG body, LIVE ------------------------
def fn_body(src, name):
    """the DEFINITION of name (a return-type-led line, not a call site),
    from the signature line through the closing brace at column 0."""
    lines = src.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if re.match(r"^[A-Za-z_][\w\s\*]*\b%s\(" % name, ln):
            start = i
            break
    if start is None:
        return None
    j = start
    while "{" not in lines[j]:
        j += 1
    for k in range(j + 1, len(lines)):
        if lines[k].startswith("}"):
            return "\n".join(lines[start:k + 1])
    return None


lcg_body = fn_body(dec_map4, "func_800D7394")
check("decomp func_800D7394 found (map4_s03.c:%s)" %
      lines_of(dec_map4, r"s16 func_800D7394"), lcg_body is not None)
if lcg_body is None:
    print("FAIL: cannot proceed without the decomp LCG body")
    sys.exit(1)
s1_line = re.search(r"D_800DB914\s*=\s*\(\(s32\)\(D_800DB918\s*\*\s*"
                    r"(0x[0-9A-Fa-f]+)\)\s*>>\s*3\)\s*\^\s*(0x[0-9A-Fa-f]+)",
                    lcg_body)
s2_line = re.search(r"D_800DB918\s*=\s*\(\(u32\)\(D_800DB914\s*\*\s*"
                    r"(0x[0-9A-Fa-f]+)\)\s*>>\s*3\)\s*\^\s*(0x[0-9A-Fa-f]+)",
                    lcg_body)
check("decomp LCG: s1 = ((s32)(D_800DB918 * 0x7169AC35) >> 3) ^ 0xA547B39E",
      bool(s1_line) and s1_line.group(1).lower() == "0x7169ac35"
      and s1_line.group(2).lower() == "0xa547b39e",
      s1_line.group(0) if s1_line else "not found")
check("decomp LCG: s2 = ((u32)(D_800DB914 * 0x892D719C) >> 3) ^ 0xC65A4B97",
      bool(s2_line) and s2_line.group(1).lower() == "0x892d719c"
      and s2_line.group(2).lower() == "0xc65a4b97",
      s2_line.group(0) if s2_line else "not found")
check("decomp LCG: returns (u16)D_800DB914 & SHRT_MAX (the s1 slot)",
      re.search(r"return\s*\(u16\)D_800DB914\s*&\s*SHRT_MAX", lcg_body)
      is not None)

# ------------------- 2. the PoC's sh_tv_lcg form ------------------------
tv_body = fn_body(poc_tv, "sh_tv_lcg")
check("PoC sh_tv_lcg found (src/sh1_tvnoise.c:%s)" %
      lines_of(poc_tv, r"static int sh_tv_lcg"), tv_body is not None)
if tv_body:
    check("PoC LCG: lcgS1 computed FROM lcgS2 (the s1<->D_800DB914 map)",
          re.search(r"uint32_t p = a->lcgS2 \* a->lcgA;"
                    r"\s*a->lcgS1 = \(uint32_t\)\(\(\(int32_t\)p >> 3\) "
                    r"\^ \(int32_t\)a->lcgXorA\)", tv_body) is not None)
    check("PoC LCG: lcgS2 computed FROM lcgS1 (the s2<->D_800DB918 map)",
          re.search(r"uint32_t q = a->lcgS1 \* a->lcgB;"
                    r"\s*a->lcgS2 = \(q >> 3\) \^ a->lcgXorB", tv_body)
          is not None)
    check("PoC LCG: returns (unsigned short)lcgS1 & 0x7FFF (SHRT_MAX)",
          re.search(r"return \(int\)\(\(unsigned short\)a->lcgS1 & 0x7FFF\)",
                    tv_body) is not None)
for name, dec_c in (("lcgA", "0x7169AC35"), ("lcgXorA", "0xA547B39E"),
                    ("lcgB", "0x892D719C"), ("lcgXorB", "0xC65A4B97")):
    m = re.search(r'a->%s = juint\(e, "%s", (0x[0-9A-Fa-f]+)u?\)' % (name, name),
                  poc_scene)
    check("PoC parser default %s == the decomp literal %s" % (name, dec_c),
          bool(m) and m.group(1).lower() == dec_c.lower(),
          m.group(0) if m else "not found")

# ------------------- 3. THE SEED (the W145 fix) --------------------------
# CONTROL: pristine main seeds `a->lcgS1 = 0; a->lcgS2 = 0;` — the s2=0
# word FAILS the assertion below (the engine's D_800DB918 boots 500000,
# BIN-extracted at VIN/MAP4_S03.BIN offset 0x123A0).
m = re.search(r"a->lcgS1 = 0; a->lcgS2 = (\d+);", poc_scene)
check("src/sh1_scene.c seeds the TV-noise LCG lcgS1=0 / lcgS2=500000 "
      "(the BIN-extracted boot state D_800DB914/918)",
      bool(m) and m.group(1) == "500000",
      m.group(0) if m else "seed line not found")

# ------------------- 4. the lightning precedent --------------------------
m = re.search(r"static int32_t g_lnStrikeS2 = (\d+);", poc_ln)
check("the precedent: sh1_lightning.c's strike LCG s2 seeds 500000 "
      "(D_800ED740)", bool(m) and m.group(1) == "500000",
      m.group(0) if m else "not found")

# ------------------- 5. optional BIN re-extraction -----------------------
binp = os.environ.get("W145_MAP4_S03_BIN", "")
if binp and os.path.isfile(binp):
    blob = open(binp, "rb").read()
    w1, w2 = struct.unpack_from("<ii", blob, 0x1239C)
    check("VIN/MAP4_S03.BIN: offset 0x1239C (D_800DB914) = 0 / "
          "offset 0x123A0 (D_800DB918) = 500000 (%d bytes)" % len(blob),
          w1 == 0 and w2 == 500000, "words = %d / %d" % (w1, w2))
else:
    print("  skip VIN/MAP4_S03.BIN re-extraction "
          "(set W145_MAP4_S03_BIN to a staged BIN)")

print("w145_tvnoise_seed_law_test: %s" %
      ("ALL PASS" if not fails else "%d FAIL" % len(fails)))
sys.exit(1 if fails else 0)
