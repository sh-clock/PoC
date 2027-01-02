#!/usr/bin/env python3
"""credits_roll_test.py — W222-A4: the STAFF ROLL port's gates.

Three gates:
  1. THE DATA GATE — src/sh1_credits_data.h vs VIN/STF_ROLL.BIN re-read:
     the 401-slot g_CreditList (pointer array + string heap), the
     D_801E5BD0 tail, the widths table — the extractor's claims
     re-derived independently here.
  2. THE SCROLL-LAW GATE — FOGPOC_CREDITS_DUMP=1 ./fog_poc's sampled
     (clock, firstIdx, lastIdx, yFirst, tailY) rows vs this script's own
     recomputation of func_801E3684's fixed-point law from the
     D_801E5558 params (credits.c:17-54 + :62-78 + :457-491).
  3. THE XA-TABLE GATE — the per-ending rows 723-726 (id, scrollDelay,
     length) exactly the engine's D_801E5558.
  4. THE E2E SMOKE — --credits-boot renders two shots that DIFFER (the
     roll scrolled between t1 and t2) and both carry content.

Usage:  python3 tools/tests/credits_roll_test.py [repo_root] [BIN_path]
"""
import hashlib
import os
import re
import struct
import subprocess
import sys
import tempfile

ROOT = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
    ROOT, "..", "sh1_assets", "VIN", "STF_ROLL.BIN")
if not os.path.isfile(BIN):
    BIN = "/home/z/my-project/sh1_assets/VIN/STF_ROLL.BIN"

fails = []


def check(name, ok, detail=""):
    print("%-52s %s%s" % (name, "PASS" if ok else "FAIL",
                          (" — " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


# ---------------------------------------------------------------- gate 1
def gate_data():
    data = open(BIN, "rb").read()
    BASE = 0x801E2600
    # locate the tables exactly as the extractor's signatures do
    tail_sig = bytes([0xD0, 0xD0, 0xF0, 0xA0, 0xA1, 0xA2, 0xA2, 0xA2, 0xBF])
    tail_off = data.find(tail_sig)
    check("data: D_801E5BD0 tail signature in the BIN", tail_off >= 0)
    tail_end = data.find(b"\x00\x00\x00\x00", tail_off)
    tail = data[tail_off:tail_end]
    # the count 400 immediately before the widths table
    sig = struct.pack("<8h", *([0] * 8)) + struct.pack("<hh", -6, 16)
    widths_off = data.find(sig)
    check("data: widths signature in the BIN", widths_off >= 0)
    (cnt,) = struct.unpack_from("<i", data, widths_off - 4)
    check("data: D_801E5C20 == 400", cnt == 400, str(cnt))
    list_off = tail_off - 4 * 401
    ptrs = []
    for i in range(401):
        (p,) = struct.unpack_from("<I", data, list_off + 4 * i)
        ptrs.append(0 if p == 0 else p - BASE)
    ok_ptrs = all(0 <= r < len(data) for r in ptrs)
    check("data: 401 in-file pointers", ok_ptrs)

    def row(i):
        r = ptrs[i]
        if r == 0:
            return b""
        e = data.find(b"\x00", r)
        return data[r:e]

    check("data: row 1 = Executive Producer",
          row(1) == b"\xD0\xF0Executive Producer\xD8")
    check("data: row 4 = Makoto Y+macron+ano",
          row(4) == b"\xD0\xF0Makoto Y\x18ano\xD8")
    check("data: row 397 = Emi Kori", row(397) == b"\xD0\xF0Emi Kori\xD8")
    check("data: rows 0/400 are the empty line", row(0) == b"" and row(400) == b"")

    # vs the generated header
    hdr = open(os.path.join(ROOT, "src", "sh1_credits_data.h")).read()
    lit = re.findall(r'^\s*((?:"(?:[^"\\]|\\.)*"\s*)+),$', hdr, re.M)
    check("data: header row count 401", len(lit) == 401, str(len(lit)))

    def unesc(s):
        out = b""
        for piece in re.findall(r'"((?:[^"\\]|\\.)*)"', s):
            i = 0
            while i < len(piece):
                if piece[i] == "\\" and piece[i + 1] == "x":
                    out += bytes([int(piece[i + 2:i + 4], 16)])
                    i += 4
                elif piece[i] == "\\":
                    out += piece[i + 1].encode()
                    i += 2
                else:
                    out += piece[i].encode()
                    i += 1
        return out

    mism = sum(1 for i in range(401) if unesc(lit[i]) != row(i))
    check("data: header rows byte-equal the BIN's", mism == 0,
          "%d rows differ" % mism)
    # the tail + the widths in the header
    tl = re.search(r'g_CreditsTailLine\[\] = ((?:"(?:[^"\\]|\\.)*"\s*)+);', hdr)
    check("data: header tail byte-equal the BIN's",
          tl is not None and unesc(tl.group(1)) == tail + b"\x00")
    wm = re.search(r"g_Credits_Widths\[256\] = \{(.*?)\};", hdr, re.S)
    wvals = [int(x) for x in re.findall(r"-?\d+", wm.group(1))]
    bin_w = struct.unpack_from("<256h", data, widths_off)
    check("data: header widths == the BIN's 256 s16s", wvals == list(bin_w))
    check("data: widths[184:192] == the KCET second set",
          list(bin_w[184:192]) == [5, 13, 15, 13, 12, 9, 11, 5])


# ---------------------------------------------------------------- gate 2+3
def gate_law():
    # the engine's D_801E5558 (credits.c:17-54; SECONDS_TO_FRAMES = *60,
    # the NTSC vblank rate — the field_4 == roll-duration consistency)
    ENG = {1: (723, -2400, 8400), 2: (724, -900, 8700),
           3: (725, -180, 8520), 4: (726, -180, 8820)}
    env = dict(os.environ)
    env["FOGPOC_CREDITS_DUMP"] = "1"
    out = subprocess.run([os.path.join(ROOT, "fog_poc")], env=env,
                         capture_output=True, text=True, timeout=120).stdout
    rows = re.findall(
        r"ending (\d+) clock (-?\d+) firstIdx (-?\d+) lastIdx (-?\d+) "
        r"yFirst (-?\d+) tailY (-?\d+)", out)
    check("law: dump has 44 sample rows (11 per ending)", len(rows) == 44,
          str(len(rows)))
    nbad = 0
    for e, clk, f, l, y, t in rows:
        e = int(e); clk = int(clk)
        xa, delay, ln = ENG[e]
        var1 = ln * 2 - 504
        var0 = var1 // 400
        tailBase = var0 * 400 + 480
        rate = 0x10000 // var0
        temp = clk * 2
        s0 = ((temp - 504) * rate) >> 16
        if s0 < 0:
            s0 = 0
        v1 = (temp * rate) >> 16
        if v1 >= 400:
            v1 = 399
        yF = (s0 * var0) - temp + 240
        tY = (tailBase - temp) + 240
        if (int(f), int(l), int(y), int(t)) != (s0, v1, yF, tY):
            nbad += 1
    check("law: all 40 sampled rows match the engine math", nbad == 0,
          "%d rows differ" % nbad)
    # gate 3: the per-ending XA table rows in the dump
    ok = True
    for e, (xa, delay, ln) in ENG.items():
        m = re.search(r"ending %d xa %d delay %d len %d " % (e, xa, delay, ln),
                      out)
        ok = ok and m is not None
    check("xa: the D_801E5558 rows 723-726 (id/delay/length)", ok)
    # the skip law's coherence: the target must pass the finish threshold
    for e, (xa, delay, ln) in ENG.items():
        var1 = ln * 2 - 504
        var0 = var1 // 400
        tailBase = var0 * 400 + 480
        finish = (tailBase + 263) // 2 + 1
        target = ln + tailBase // 2
        check("xa: ending %d skip target %d past finish %d" % (e, target, finish),
              target >= finish)


# ---------------------------------------------------------------- gate 4
def gate_e2e():
    with tempfile.TemporaryDirectory() as td:
        p1 = os.path.join(td, "a.png")
        p2 = os.path.join(td, "b.png")
        r = subprocess.run(
            [os.path.join(ROOT, "fog_poc"), "--credits-boot", "--credits-ending",
             "bad", "--shot", "t=5,file=" + p1, "--shot", "t=65,file=" + p2],
            capture_output=True, text=True, timeout=300, cwd=ROOT)
        log = r.stdout + r.stderr
        ok_log = ("GameState_Credits" in log and "SD_Call(726)" in log and
                  "THE ROLL begins" in log)
        check("e2e: the arm -> XA 726 fire -> roll-began logs", ok_log)
        h1 = hashlib.md5(open(p1, "rb").read()).hexdigest() if os.path.isfile(p1) else ""
        h2 = hashlib.md5(open(p2, "rb").read()).hexdigest() if os.path.isfile(p2) else ""
        check("e2e: two shots written", h1 != "" and h2 != "")
        check("e2e: the roll scrolled between the shots", h1 != h2)


gate_data()
gate_law()
gate_e2e()
print()
if fails:
    print("credits_roll_test: %d FAIL: %s" % (len(fails), ", ".join(fails)))
    sys.exit(1)
print("credits_roll_test: ALL PASS")
