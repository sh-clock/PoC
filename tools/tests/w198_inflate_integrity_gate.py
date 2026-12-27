#!/usr/bin/env python3
"""w198_inflate_integrity_gate.py — the W198-I integrity gate for the
in-app PNG/zlib decoder (src/sh1_inflate.c): PNG chunk CRC32 (RFC 2083
§5.5) + zlib adler32 (RFC 1950 §2.2) verification, the #936
loud-rejection law reaching the texture decode.

THE BUG (audit W198-C F3, [BUG-png] integrity): neither checksum was
ever verified — every chunk's CRC field was skipped and the adler32
trailer blindly skipped; a corrupt-but-inflatable rip decoded
"successfully" with silently wrong pixels (the exact failure the
formats' checksums exist to catch).

THE LENIENCY PRECONDITION (the no-asset-breakage law): the integrity
checks ship ONLY because 100% of the in-repo assets pass them — the
scan (python3, every PNG payload in every GLB of glbs/, glbs_chara_full/
(where present), input/ and the tracked root GLBs; 201 payload
instances, 78 unique) verified every chunk CRC32 and every zlib adler32
before a line was changed. The golden leg below re-proves it live on
whatever GLBs the checkout carries.

THE GATE (tools/tests/w198_inflate_integrity_harness.c — the REAL
component, unity-included):
  A. controls: valid crafted PNGs (dynamic-block and stored-block IDATs)
     and a raw zlib stream decode OK with the python-oracle FNV.
  B. the corrupt fixtures — one single-bit flip per check class, each
     must be REJECTED with exactly ONE clean failure (exit 1, a single
     FAIL line — no double penalty, no crash):
       F1 IHDR data flip (stale chunk CRC)     -> chunk CRC
       F2 IHDR CRC-field flip                  -> chunk CRC
       F3 IDAT CRC-field flip                  -> chunk CRC
       F4 stored-IDAT payload flip, chunk CRC
          RECOMPUTED (data sums lie)           -> adler32 (or decode)
       F5 adler trailer flip, IDAT chunk CRC
          RECOMPUTED                           -> adler32
       F6 raw zlib stream, adler flip (no PNG) -> adler32
       F7 ancillary PLTE CRC flip              -> chunk CRC
       F8 IEND CRC flip                        -> chunk CRC
     The probe twin png_probe_rgba must reject the identical set (the
     W111 acceptance-set identity law).
  C. the GLB corpus identity leg: every PNG payload in every GLB of the
     checkout decodes byte-identical to the golden map
     (w198_inflate_integrity_golden.json — recorded from PRISTINE
     origin/main BEFORE the checks landed: the fix must not perturb the
     decode of any valid asset).
  D. ASan/LSan build of the same battery: clean.

CONTROL (pristine main, i.e. WITHOUT the checks): the same gate FAILS —
F2/F5/F6/F8 (checksum-field flips, decode-neutral) decode "successfully"
(PNG OK / RAW OK) on the old code; F1 accepts with corrupted header
fields. The old code's decode-neutrality of every flipped checksum byte
is exactly the finding.

Usage: python3 -I tools/tests/w198_inflate_integrity_gate.py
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
HARNESS = os.path.join(HERE, "w198_inflate_integrity_harness.c")
GOLDEN = os.path.join(HERE, "w198_inflate_integrity_golden.json")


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


def filter_rows(px, w, h, filters, bpp):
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


def build_png(w, h, filtered, level, plte=None, trns=None, idat_split=1):
    """returns (png_bytes, chunk_map) — chunk_map[name] = list of
    (data_start, crc_start) absolute offsets for the fixture flips"""
    png = b"\x89PNG\r\n\x1a\n"
    cmap = {}
    def add(name, data):
        nonlocal png
        off = len(png)
        png += chunk(name.encode(), data)
        cmap.setdefault(name, []).append((off + 8, off + 8 + len(data)))
    add("IHDR", struct.pack(">IIBBBBB", w, h, 8,
                            3 if plte else 6, 0, 0, 0))
    if plte:
        add("PLTE", plte)
    if trns:
        add("tRNS", trns)
    comp = zlib.compress(filtered, level)
    if idat_split == 1:
        add("IDAT", comp)
    else:
        third = (len(comp) + idat_split - 1) // idat_split
        for i in range(0, len(comp), third):
            add("IDAT", comp[i:i + third])
    add("IEND", b"")
    return png, cmap


def craft(tmp):
    """the valid corpus + fixtures; returns [(name, path, mode, expect)]
    where expect = the required harness line (OK... for controls,
    'REJECT' for fixtures)"""
    rng = random.Random(1987)
    out = []

    # good_rgba.png — 32x32 RGBA, all five filters, dynamic blocks
    w, h = 32, 32
    px = bytes(b for y in range(h) for x in range(w)
               for b in ((x * 5 + y * 11) & 255, (x * 3 + y * 7) & 255,
                         (x * 13 + y * 2 + 41) & 255, (x + y) & 255))
    png, cm = build_png(w, h, filter_rows(px, w, h, [0, 1, 2, 3, 4], 4), 9)
    p = os.path.join(tmp, "good_rgba.png")
    open(p, "wb").write(png)
    out.append(("control_rgba", p, "png", "PNG OK %d %d %d" % (w, h, fnv1a64(px))))

    # good_stored.png — 24x24 RGBA, level 0: stored-block IDAT (the
    # single-byte-flip -> silently-wrong-pixels class lives here)
    w2, h2 = 24, 24
    px2 = bytes(rng.randrange(256) for _ in range(w2 * h2 * 4))
    png2, cm2 = build_png(w2, h2, filter_rows(px2, w2, h2, [0, 2], 4), 0)
    p = os.path.join(tmp, "good_stored.png")
    open(p, "wb").write(png2)
    out.append(("control_stored", p, "png",
                "PNG OK %d %d %d" % (w2, h2, fnv1a64(px2))))

    # good_pal.png — 8x8 palette + tRNS (the ancillary-chunk CRC class)
    w3, h3 = 8, 8
    pidx = bytes((x + y) % 4 for y in range(h3) for x in range(w3))
    plte = bytes(b for c in ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0))
                 for b in c)
    trns = bytes((255, 200, 100, 0))
    rgba3 = bytearray()
    for i in pidx:
        rgba3 += bytes((plte[i * 3], plte[i * 3 + 1], plte[i * 3 + 2],
                        trns[i]))
    rgba3 = bytes(rgba3)
    png3, cm3 = build_png(w3, h3, filter_rows(pidx, w3, h3, [0], 1),
                          9, plte=plte, trns=trns)
    p = os.path.join(tmp, "good_pal.png")
    open(p, "wb").write(png3)
    out.append(("control_pal", p, "png",
                "PNG OK %d %d %d" % (w3, h3, fnv1a64(rgba3))))

    # raw_good.bin — a plain zlib stream (the raw adler leg)
    rnd = bytes(rng.randrange(256) for _ in range(9000))
    p = os.path.join(tmp, "raw_good.bin")
    open(p, "wb").write(zlib.compress(rnd, 0))
    out.append(("control_raw", p, "raw",
                "RAW OK %d %d" % (len(rnd), fnv1a64(rnd))))

    def flip(src, off, mask=0x01):
        b = bytearray(src)
        b[off] ^= mask
        return bytes(b)

    def rechunk_crc(png_bytes, data_start, crc_start):
        """recompute the chunk CRC of the chunk whose data starts at
        data_start and whose CRC field starts at crc_start (a stale-CRC ->
        consistent-CRC rewrite for the adler-isolation fixtures: the DATA
        is corrupted but the CRC lies consistently, so only the adler32
        can catch it)"""
        b = bytearray(png_bytes)
        ln = crc_start - data_start
        typ = bytes(b[crc_start - ln - 4:crc_start - ln])
        data = bytes(b[crc_start - ln:crc_start])
        b[crc_start:crc_start + 4] = struct.pack(
            ">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return bytes(b)

    # F1: IHDR data flip (bit 0 of the width high byte), CRC left stale
    ihdr_data = cm["IHDR"][0][0]
    p = os.path.join(tmp, "F1_ihdr_data.png")
    open(p, "wb").write(flip(png, ihdr_data))
    out.append(("F1_ihdr_data", p, "png", "REJECT"))

    # F2: IHDR CRC-field flip
    ihdr_crc = cm["IHDR"][0][1]
    p = os.path.join(tmp, "F2_ihdr_crc.png")
    open(p, "wb").write(flip(png, ihdr_crc))
    out.append(("F2_ihdr_crc", p, "png", "REJECT"))

    # F3: IDAT CRC-field flip
    idat_crc = cm["IDAT"][0][1]
    p = os.path.join(tmp, "F3_idat_crc.png")
    open(p, "wb").write(flip(png, idat_crc))
    out.append(("F3_idat_crc", p, "png", "REJECT"))

    # F4: stored-IDAT payload flip + RECOMPUTED chunk CRC (only the
    # adler/decode can catch it — the silently-wrong-pixels class)
    idat_data, idat_crc = cm2["IDAT"][0]
    # flip a byte in the MIDDLE of the stored payload (past the zlib
    # header + block header: >= 2+5 bytes in)
    mid = idat_data + 2 + 5 + 64
    flipped = flip(png2, mid)
    p = os.path.join(tmp, "F4_idat_payload.png")
    open(p, "wb").write(rechunk_crc(flipped, idat_data, idat_crc))
    out.append(("F4_idat_payload", p, "png", "REJECT"))

    # F5: adler trailer flip (last 4 bytes of the IDAT data) + RECOMPUTED
    # chunk CRC — the pure adler isolation
    adler_off = idat_crc - 4   # first byte of the 4-byte trailer
    flipped = flip(png2, adler_off)
    p = os.path.join(tmp, "F5_adler.png")
    open(p, "wb").write(rechunk_crc(flipped, idat_data, idat_crc))
    out.append(("F5_adler", p, "png", "REJECT"))

    # F6: raw zlib stream, adler flip (no PNG chunks involved at all)
    raw = zlib.compress(rnd, 0)
    p = os.path.join(tmp, "F6_raw_adler.bin")
    open(p, "wb").write(flip(raw, len(raw) - 4))
    out.append(("F6_raw_adler", p, "raw", "REJECT"))

    # F7: ancillary PLTE CRC flip (the palette control's PLTE)
    plte_crc = cm3["PLTE"][0][1]
    p = os.path.join(tmp, "F7_plte_crc.png")
    open(p, "wb").write(flip(png3, plte_crc))
    out.append(("F7_plte_crc", p, "png", "REJECT"))

    # F8: IEND CRC flip
    iend_crc = cm["IEND"][0][1]
    p = os.path.join(tmp, "F8_iend_crc.png")
    open(p, "wb").write(flip(png, iend_crc))
    out.append(("F8_iend_crc", p, "png", "REJECT"))

    return out


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-function",
         "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w198_inflate_integrity_gate: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def run(bin_, mode, path, timeout=120):
    return subprocess.run([bin_, mode, path], cwd=REPO,
                          capture_output=True, text=True, timeout=timeout)


def fail(msg):
    print("w198_inflate_integrity_gate: FAIL (%s)" % msg)
    return 1


def glb_png_payloads():
    out = []
    for pat in ("*.glb", "glbs/*.glb", "input/*.glb",
                "glbs_chara_full/**/*.glb"):
        for g in sorted(glob.glob(os.path.join(REPO, pat), recursive=True)):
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
    with tempfile.TemporaryDirectory(prefix="w198ii_") as tmp:
        for (g, i, p, md5) in uniq:
            fn = os.path.join(tmp, md5 + ".png")
            open(fn, "wb").write(p)
            r = run(bin_, "png", fn)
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
                    print("  C. ASSET-FAILED-CHECKS %s img%d: [%s]"
                          % (g, i, line))
                    return fail("GLB asset rejected by the integrity checks "
                                "(%s img%d) — the leniency precondition is "
                                "violated" % (g, i))
    print("  C. GLB corpus: %d/%d unique payloads byte-identical to the "
          "pristine-main golden map; %d newer assets still decode"
          % (known, len(uniq), unknown))
    return 0


def battery(bin_, tag):
    with tempfile.TemporaryDirectory(prefix="w198iib_") as tmp:
        cases = craft(tmp)
        for (name, path, mode, expect) in cases:
            r = run(bin_, mode, path)
            line = r.stdout.strip()
            lines = (r.stdout or "").strip().splitlines()
            if expect == "REJECT":
                if r.returncode != 1 or line not in ("PNG FAIL", "RAW FAIL",
                                                     "PROBE FAIL"):
                    return fail("%s %s: expected ONE clean reject, got "
                                "rc=%d [%s]" % (tag, name, r.returncode, line))
                if len(lines) != 1:
                    return fail("%s %s: double penalty (%d output lines)"
                                % (tag, name, len(lines)))
            else:
                if r.returncode != 0 or line != expect:
                    return fail("%s %s: got rc=%d [%s] want [%s]"
                                % (tag, name, r.returncode, line, expect))
        # the probe twin rejects the identical fixture set (W111 law)
        for (name, path, mode, expect) in cases:
            if mode != "png":
                continue
            r = run(bin_, "probe", path)
            rejected = r.stdout.strip() == "PROBE FAIL" and r.returncode == 1
            accepted = r.stdout.strip().startswith("PROBE OK") and r.returncode == 0
            if expect == "REJECT" and not rejected:
                return fail("%s probe %s: the twin must reject (got [%s])"
                            % (tag, name, r.stdout.strip()))
            if expect != "REJECT" and not accepted:
                return fail("%s probe %s: the twin must accept (got [%s])"
                            % (tag, name, r.stdout.strip()))
        print("  %s. fixtures: %d controls accept + %d corrupt classes "
              "reject (one clean failure each; probe twin identical)"
              % (tag, sum(1 for c in cases if c[3] != "REJECT"),
                 sum(1 for c in cases if c[3] == "REJECT")))
    return 0


def main():
    if not os.path.isfile(HARNESS):
        return fail("harness missing")
    with tempfile.TemporaryDirectory(prefix="w198ii_") as tmp:
        plain = build(tmp, "w198ii_plain")
        if plain is None:
            return 1
        if battery(plain, "A/B"):
            return 1
        asan = build(tmp, "w198ii_asan", "-fsanitize=address")
        if asan is None:
            return 1
        # D. the ASan/LSan build of the same battery must be clean
        if battery(asan, "D"):
            return 1
        print("  C. GLB corpus identity (golden = pristine origin/main):")
        return identity_leg(plain)


if __name__ == "__main__":
    rc = main()
    if rc == 0:
        print("w198_inflate_integrity_gate: ALL PASS")
    sys.exit(rc)
