#!/usr/bin/env python3
"""W94-A item 3 A/B diff — PRE (main) vs POST (the E-10-1 port) renders."""
import os, struct, zlib, sys

def png(path):
    d = open(path, 'rb').read(); pos = 8; w = h = None; idat = b''
    while pos < len(d):
        ln = struct.unpack('>I', d[pos:pos+4])[0]; typ = d[pos+4:pos+8]
        body = d[pos+8:pos+8+ln]; pos += 12 + ln
        if typ == b'IHDR': w, h = struct.unpack('>II', body[:8])
        if typ == b'IDAT': idat += body
    raw = zlib.decompress(idat); stride = w * 3
    px = bytearray(w*h*3); prev = bytearray(stride); i = 0
    for y in range(h):
        f = raw[i]; i += 1; line = bytearray(raw[i:i+stride]); i += stride
        if f == 1:
            for x in range(3, stride): line[x] = (line[x]+line[x-3]) & 255
        elif f == 2:
            for x in range(stride): line[x] = (line[x]+prev[x]) & 255
        elif f == 3:
            for x in range(stride): line[x] = (line[x]+((line[x-3] if x>=3 else 0)+prev[x])//2) & 255
        elif f == 4:
            for x in range(stride):
                a = line[x-3] if x >= 3 else 0; b = prev[x]; c = prev[x-3] if x >= 3 else 0
                p = a+b-c; pa = abs(p-a); pb = abs(p-b); pc = abs(p-c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x]+pr) & 255
        px[y*stride:(y+1)*stride] = line; prev = line
    return w, h, bytes(px)

def bbox(a, b, w):
    xs = []; ys = []
    for i in range(0, len(a), 3):
        if a[i:i+3] != b[i:i+3]:
            xs.append((i//3) % w); ys.append((i//3)//w)
    if not xs: return None
    return min(xs), min(ys), max(xs), max(ys)

pre, post = '/tmp/w94a_pre/shots', '/tmp/w94a_post/shots'
for f in sorted(os.listdir(pre)):
    pa, pb = os.path.join(pre, f), os.path.join(post, f)
    w, h, a = png(pa); _, _, b = png(pb)
    diff = sum(1 for i in range(0, len(a), 3) if a[i:i+3] != b[i:i+3])
    bb = bbox(a, b, w)
    bbs = f"bbox=({bb[0]},{bb[1]})-({bb[2]},{bb[3]})" if bb else "IDENTICAL"
    print(f"{f:24s} {diff:6d}/{w*h} px ({100.0*diff/(w*h):5.2f}%)  {bbs}")
