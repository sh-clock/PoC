#!/usr/bin/env python3
"""w198_inflate_oom_gate.py — the W198 OOM gate for the in-app inflate +
PNG decoder (src/sh1_inflate.c): the W176 clean-refuse law (the #917/#985
class) proven over EVERY allocation of the decode.

THE BUG (audit W198-C F1, [BUG-oom]): all seven allocation sites were
unchecked (:277 :154 :173 :311 :384 :445 :509). An injected NULL at any
of them was either an immediate SEGV (the PNG path: 8/8 allocations
crash; the six crash lines 155/180/312/386/456/529 cover every site) or
— on stored-block-first streams — the MASKED variant: the next grow's
realloc(NULL, ..) "recovers", the old block is ORPHANED (the assignment
destroyed the last pointer to it), and the decode returns BOGUS SUCCESS
(with an uninitialized head returned as decoded bytes when the failure
hit mid-stream). Never a clean refuse.

THE LAW: every allocation checked; the grow reallocs take the
temp-pointer form (never assign over the owner); the failure paths free
what is owned and return the module's existing failure contract (NULL /
probe 0 — the callers sh1_sh1x_ot.c:546/:558 already warn + mark w/h -1
+ continue). No behavior change on any success path.

THE GATE (tools/tests/w198_inflate_oom_harness.c — the REAL component,
unity-included, driven by a deterministic #define allocator interposer
with a live-set leak detector):
  A. plain build: for every corpus case (a zlib-crafted mixed-filter
     RGBA PNG, a stored-block-first PNG, a 3-way-split-IDAT PNG, and
     three raw zlib streams — fixed-huffman / all-stored /
     stored-head+dynamic-tail) the FULL FAILN SWEEP: the control decode
     must succeed with the python-oracle FNV (the success path is
     byte-locked), and for EVERY allocation ordinal N the Nth failure
     must produce ONE clean refuse + an EMPTY live-set (no orphaned
     block). The probe twin png_probe_rgba rides the same law.
  B. -fsanitize=address build: the same battery must be ASan/LSan-clean.
  C. the GLB-corpus identity leg: every PNG payload in every GLB of the
     checkout (root, glbs/, input/) is decoded and its output line must
     equal the golden map (w198_inflate_oom_golden.json — recorded from
     PRISTINE origin/main, so this leg proves the fix did not perturb
     the decode of any shipped asset); payloads missing from the map
     (new assets) must still decode successfully.

CONTROL (pristine main, i.e. WITHOUT the W198 fixes): the same gate
FAILS — the first injected failure SEGVs the harness (rc 139), and on
the stored-first cases the masked variant prints BOGUS-SUCCESS + leak
FAILs before the sweep dies. Recorded: the sweep on raw_stored fails
FAILN=1 (bogus success) and FAILN=2..4 (bogus success + live-set 1) and
SEGVs at FAILN=5.

Usage: python3 -I tools/tests/w198_inflate_oom_gate.py
"""
import os
import subprocess
import sys
import tempfile
import struct
import zlib
import random
import hashlib
import json
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w198_inflate_oom_harness.c")
GOLDEN = os.path.join(HERE, "w198_inflate_oom_golden.json")


# ---------------------------------------------------------------- corpus
def fnv1a64(b):
    h = 1469598103934665603
    for x in b:
        h ^= x
        h = (h * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def filter_rows(px, w, h, filters, bpp=4):
    out = bytearray()
    stride = w * bpp
    for y in range(h):
        f = filters[y % len(filters)]
        row = px[y * stride:(y + 1) * stride]
        prev = px[(y - 1) * stride:y * stride] if y else bytes(stride)
        out.append(f)
        if f == 0:
            out += row
        elif f == 1:
            for x in range(stride):
                a = row[x - bpp] if x >= bpp else 0
                out.append((row[x] - a) & 255)
        elif f == 2:
            for x in range(stride):
                out.append((row[x] - prev[x]) & 255)
        elif f == 3:
            for x in range(stride):
                a = row[x - bpp] if x >= bpp else 0
                out.append((row[x] - ((a + prev[x]) >> 1)) & 255)
        else:
            for x in range(stride):
                a = row[x - bpp] if x >= bpp else 0
                c = prev[x - bpp] if x >= bpp else 0
                out.append((row[x] - paeth(a, prev[x], c)) & 255)
    return bytes(out)


def chunk(typ, data):
    return (struct.pack(">I", len(data)) + typ + data +
            struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF))


def make_png(w, h, filtered, level=9, idat_split=1):
    comp = zlib.compress(filtered, level)
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
    if idat_split == 1:
        png += chunk(b"IDAT", comp)
    else:
        third = (len(comp) + idat_split - 1) // idat_split
        for i in range(0, len(comp), third):
            png += chunk(b"IDAT", comp[i:i + third])
    png += chunk(b"IEND", b"")
    return png


def craft_corpus(tmp):
    """deterministic corpus (seeded) + the expected decode lines (the
    python oracle: the decode must return exactly the pre-filter pixels)"""
    cases = []          # (name, path, mode, expected-line)
    rng = random.Random(1987)

    # acc_rgba_mixed.png — 64x64 RGBA, all five filters, compressible
    # pixels -> dynamic blocks (the literal/match grow family)
    w, h = 64, 64
    px = bytes(b for y in range(h) for x in range(w)
               for b in ((x * 7 + y * 13) & 255, (x * 3 + y * 5 + 7) & 255,
                         (x * 11 + y * 2 + 29) & 255, (x + y) & 255))
    filt = filter_rows(px, w, h, [0, 1, 2, 3, 4])
    p = os.path.join(tmp, "acc_rgba_mixed.png")
    open(p, "wb").write(make_png(w, h, filt, 9))
    cases.append(("acc_rgba_mixed", p, "png",
                  "PNG OK %d %d %d" % (w, h, fnv1a64(px))))

    # acc_stored.png — 48x48 RGBA, stored-block-first IDAT (level 0):
    # drives the stored-block grow (the masked-variant site)
    w2, h2 = 48, 48
    px2 = bytes(rng.randrange(256) for _ in range(w2 * h2 * 4))
    filt2 = filter_rows(px2, w2, h2, [0, 2])
    p = os.path.join(tmp, "acc_stored.png")
    open(p, "wb").write(make_png(w2, h2, filt2, 0))
    cases.append(("acc_stored", p, "png",
                  "PNG OK %d %d %d" % (w2, h2, fnv1a64(px2))))

    # acc_multiidat.png — same pixels as mixed, IDAT in 3 chunks
    p = os.path.join(tmp, "acc_multiidat.png")
    open(p, "wb").write(make_png(64, 64, filt, 9, 3))
    cases.append(("acc_multiidat", p, "png",
                  "PNG OK 64 64 %d" % fnv1a64(px)))

    # raw streams: fixed-huffman one-literal / all-stored / stored+dynamic
    p = os.path.join(tmp, "raw_tiny.bin")
    open(p, "wb").write(zlib.compress(b"X"))
    cases.append(("raw_tiny", p, "raw",
                  "RAW OK 1 %d" % fnv1a64(b"X")))
    rnd = bytes(rng.randrange(256) for _ in range(100000))
    p = os.path.join(tmp, "raw_stored.bin")
    open(p, "wb").write(zlib.compress(rnd, 0))
    cases.append(("raw_stored", p, "raw",
                  "RAW OK %d %d" % (len(rnd), fnv1a64(rnd))))
    dyn = bytes(rng.randrange(256) for _ in range(60000)) + b"A" * 170000
    p = os.path.join(tmp, "raw_dyn.bin")
    open(p, "wb").write(zlib.compress(dyn, 9))
    cases.append(("raw_dyn", p, "raw",
                  "RAW OK %d %d" % (len(dyn), fnv1a64(dyn))))
    return cases


# ------------------------------------------------------------------ build
def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-parameter",
         "-Wno-unused-function", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w198_inflate_oom_gate: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def run(bin_, *args, timeout=300):
    return subprocess.run([bin_] + list(args), cwd=REPO,
                          capture_output=True, text=True, timeout=timeout)


def fail(msg):
    print("w198_inflate_oom_gate: FAIL (%s)" % msg)
    return 1


# ------------------------------------------------------- the GLB identity leg
def glb_png_payloads():
    """every PNG payload in every GLB of the checkout (root, glbs/,
    input/) — [(glb, idx, payload)]"""
    out = []
    for pat in ("*.glb", "glbs/*.glb", "input/*.glb"):
        for g in sorted(glob.glob(os.path.join(REPO, pat))):
            try:
                d = open(g, "rb").read()
                (jlen,) = struct.unpack_from("<I", d, 12)
                js = json.loads(d[20:20 + jlen].decode("utf-8", "replace"))
            except Exception as e:
                print("  (skipping unparseable %s: %s)" % (g, e))
                continue
            off = 20 + jlen
            bin_off = 0
            while off + 8 <= len(d):
                clen, ctype = struct.unpack_from("<II", d, off)
                off += 8
                if ctype == 0x004E4942:
                    bin_off = off
                off += clen
            bvs = js.get("bufferViews", [])
            for i, img in enumerate(js.get("images", [])):
                bvi = img.get("bufferView", -1)
                if bvi < 0 or bvi >= len(bvs):
                    continue
                o = bvs[bvi].get("byteOffset", 0) + bin_off
                l = bvs[bvi].get("byteLength", 0)
                p = d[o:o + l]
                if p[:8] == b"\x89PNG\r\n\x1a\n":
                    out.append((os.path.basename(g), i, p))
    return out


def identity_leg(bin_):
    payloads = glb_png_payloads()
    if not payloads:
        print("  C. GLB corpus: SKIP (no GLB PNG payloads in this checkout)")
        return 0
    golden = json.load(open(GOLDEN))
    uniq, seen = [], set()
    for (g, i, p) in payloads:
        md5 = hashlib.md5(p).hexdigest()
        if md5 not in seen:
            seen.add(md5)
            uniq.append((g, i, p, md5))
    known = unknown = 0
    with tempfile.TemporaryDirectory(prefix="w198glb_") as tmp:
        for (g, i, p, md5) in uniq:
            fn = os.path.join(tmp, md5 + ".png")
            open(fn, "wb").write(p)
            r = run(bin_, "decode", "png", fn)
            line = r.stdout.strip()
            if md5 in golden:
                known += 1
                if r.returncode != 0 or line != golden[md5]:
                    print("  C. MISMATCH %s img%d: got [%s] want [%s]"
                          % (g, i, line, golden[md5]))
                    return fail("GLB corpus identity (%s img%d)" % (g, i))
            else:
                unknown += 1
                if r.returncode != 0 or not line.startswith("PNG OK"):
                    print("  C. NEW-ASSET DECODE FAIL %s img%d: [%s]"
                          % (g, i, line))
                    return fail("GLB new-asset decode (%s img%d)" % (g, i))
    print("  C. GLB corpus: %d/%d unique payloads byte-identical to the "
          "pristine-main golden map (%d new-asset decodes OK)"
          % (known, len(uniq), unknown))
    return 0


# ------------------------------------------------------------------- main
def main():
    if not os.path.isfile(HARNESS):
        return fail("harness missing")
    with tempfile.TemporaryDirectory(prefix="w198io_") as tmp:
        cases = craft_corpus(tmp)

        plain = build(tmp, "w198io_plain")
        if plain is None:
            return 1
        print("  A. plain build — the FAILN sweep over every allocation:")
        for (name, path, mode, expect) in cases:
            fnv = expect.split()[-1]
            r = run(plain, "sweep", mode, path, fnv)
            last = (r.stdout or "").strip().splitlines()[-1:] or ["<no output>"]
            print("     %-16s rc=%d | %s" % (name, r.returncode, last[0]))
            if r.returncode != 0:
                for l in (r.stdout or "").splitlines():
                    if l.startswith("FAIL"):
                        print("       " + l)
                return fail("sweep %s" % name)
            # the decode line vs the python oracle
            r = run(plain, "decode", mode, path)
            if r.returncode != 0 or r.stdout.strip() != expect:
                return fail("decode %s: got [%s] want [%s]"
                            % (name, r.stdout.strip(), expect))
        for (name, path, mode, expect) in cases:
            if mode != "png":
                continue
            r = run(plain, "sweepprobe", path)
            last = (r.stdout or "").strip().splitlines()[-1:] or ["<no output>"]
            print("     probe %-10s rc=%d | %s" % (name, r.returncode, last[0]))
            if r.returncode != 0:
                return fail("sweepprobe %s" % name)
        print("     A. ALL PASS (decode + probe sweeps, python-oracle FNVs)")

        asan = build(tmp, "w198io_asan", "-fsanitize=address")
        if asan is None:
            return 1
        print("  B. ASan/LSan build — the same battery:")
        for (name, path, mode, expect) in cases:
            fnv = expect.split()[-1]
            r = run(asan, "sweep", mode, path, fnv, timeout=600)
            if r.returncode != 0:
                print("     %s rc=%d" % (name, r.returncode))
                for l in (r.stderr or "").splitlines()[:8]:
                    print("       " + l)
                return fail("ASAN sweep %s" % name)
        r = run(asan, "sweepprobe",
                os.path.join(tmp, "acc_stored.png"), timeout=600)
        bad = [l for l in (r.stderr or "").splitlines()
               if "ERROR: AddressSanitizer" in l or "LeakSanitizer" in l]
        if r.returncode != 0 or bad:
            for l in bad[:8]:
                print("       " + l)
            return fail("ASAN sweepprobe")
        print("     B. ALL PASS (no ASan/LSan errors, no leaks)")

        print("  C. GLB corpus identity (golden = pristine origin/main):")
        return identity_leg(plain)


if __name__ == "__main__":
    rc = main()
    if rc == 0:
        print("w198_inflate_oom_gate: ALL PASS")
    sys.exit(rc)
