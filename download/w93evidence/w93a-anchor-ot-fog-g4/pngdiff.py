#!/usr/bin/env python3
"""W93-A evidence helper: decode two PNGs (RGB8, any filter) and report the
pixel differences (count, bbox, mean per-channel delta of A-B)."""
import struct, zlib, sys

def png(p):
    d = open(p, 'rb').read()
    pos = 8; w = h = None; idat = b''
    while pos < len(d):
        ln = struct.unpack('>I', d[pos:pos+4])[0]
        typ = d[pos+4:pos+8]; dat = d[pos+8:pos+8+ln]
        if typ == b'IHDR': w, h = struct.unpack('>II', dat[:8])
        if typ == b'IDAT': idat += dat
        pos += 12 + ln
    raw = zlib.decompress(idat); stride = w*3
    prev = bytearray(stride); off = 0; rows = []
    for y in range(h):
        f = raw[off]; off += 1
        line = bytearray(raw[off:off+stride]); off += stride
        if f == 1:
            for i in range(3, stride): line[i] = (line[i]+line[i-3]) & 255
        elif f == 2:
            for i in range(stride): line[i] = (line[i]+prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i-3] if i >= 3 else 0
                line[i] = (line[i]+((a+prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i-3] if i >= 3 else 0
                b = prev[i]; c = prev[i-3] if i >= 3 else 0
                pp = a+b-c; pa = abs(pp-a); pb = abs(pp-b); pc = abs(pp-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i]+pr) & 255
        rows.append(bytes(line)); prev = line
    return w, h, rows

a, b = sys.argv[1], sys.argv[2]
wa, ha, A = png(a); wb, hb, B = png(b)
assert (wa, ha) == (wb, hb), 'size mismatch'
n = 0; pts = []; dr = dg = db = 0
for y in range(ha):
    for x in range(wa):
        pa = A[y][x*3:x*3+3]; pb = B[y][x*3:x*3+3]
        if pa != pb:
            n += 1; pts.append((x, y))
            dr += pa[0]-pb[0]; dg += pa[1]-pb[1]; db += pa[2]-pb[2]
print(f'{a} vs {b}: {wa}x{ha}, diff px {n}')
if n:
    print(f'  bbox x {min(p[0] for p in pts)}..{max(p[0] for p in pts)} '
          f'y {min(p[1] for p in pts)}..{max(p[1] for p in pts)}')
    print(f'  mean delta A-B per diff px: r {dr/n:+.2f} g {dg/n:+.2f} b {db/n:+.2f} '
          f'(mean over all: r {dr/(wa*ha):+.4f} g {dg/(wa*ha):+.4f} b {db/(wa*ha):+.4f})')
