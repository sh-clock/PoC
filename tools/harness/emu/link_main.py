#!/usr/bin/env python3
"""link_main.py OUTDIR : rebuild the main executable's image (0x80010000-0x80024B5F) from the decomp checkout.

SLUS_007.07 is not among the disc files, but the decomp carries the PSY-Q objects it was linked from (lib/) and their
places (configs/USA/main.yaml). This puts every object at its address, applies the MIPS relocations, and adds the file
table (src/main/file_info.c, compiled for its data only). The game's own C in this range (fs_queue, rng, memcpy) is
answered by the host (hle.c). Writes main.img, files.txt (index, path, first sector, size in 256-byte blocks)."""
import os, re, struct, subprocess, sys
D = os.environ['SH1_DECOMP']; OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
BASE = 0x80010000; img = bytearray(0x14B60)
syms = {}
for f in ('main', 'bodyprog'):
    for l in open(f'{D}/configs/USA/sym.{f}.txt', errors='ignore'):
        m = re.match(r'\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', l)
        if m: syms.setdefault(m.group(1), int(m.group(2), 16))
place = {}; order = []
for l in open(f'{D}/configs/USA/main.yaml'):
    m = re.match(r'\s*- \[(0x[0-9A-Fa-f]+),\s*o,\s*([\w/]+)(?:,\s*(\.\w+))?\]', l)
    if m:
        o = m.group(2); s = m.group(3) or '.text'
        if o not in place: place[o] = {}; order.append(o)
        place[o].setdefault(s, BASE + int(m.group(1), 16) - 0x800)
class Obj: pass
objs = {}
for o in order:
    b = open(f'{D}/lib/{o}.o', 'rb').read(); x = Obj(); x.name = o; objs[o] = x
    shoff, = struct.unpack_from('<I', b, 32); shent, shnum, shstr = struct.unpack_from('<HHH', b, 46)
    sh = [struct.unpack_from('<10I', b, shoff + i * shent) for i in range(shnum)]
    nm = lambda t, off: b[sh[t][4] + off:b.index(b'\0', sh[t][4] + off)].decode()
    x.sec = [(nm(shstr, s[0]), s) for s in sh]; x.b = b; x.addr = {}
    for i, (n, s) in enumerate(x.sec):
        k = '.rdata' if n in ('.rdata', '.rodata') else n
        if k in place[o]: x.addr[i] = place[o][k]
    x.sym = []
    for i, (n, s) in enumerate(x.sec):
        if s[1] == 2:
            for k in range(s[5] // 16):
                sn, val, sz, info, oth, shn = struct.unpack_from('<IIIBBH', b, s[4] + 16 * k); x.sym.append((nm(s[6], sn), val, info, shn))
    for n, val, info, shn in x.sym:
        if info >> 4 and shn in x.addr: syms.setdefault(n, x.addr[shn] + val)
miss = set(); nrel = 0
for o in order:
    x = objs[o]
    for i, a in x.addr.items():
        n, s = x.sec[i]
        if s[1] == 8: continue                                                          # .bss
        img[a - BASE:a - BASE + s[5]] = x.b[s[4]:s[4] + s[5]]
    for n, s in x.sec:
        if s[1] != 9 or s[7] not in x.addr: continue                                    # REL sections
        a = x.addr[s[7]]; rel = [struct.unpack_from('<II', x.b, s[4] + 8 * k) for k in range(s[5] // 8)]
        def sv(k):
            nn, val, info, shn = x.sym[k]
            if shn in x.addr: return x.addr[shn] + val
            if nn in syms: return syms[nn]
            miss.add((o, nn, shn)); return 0
        for k, (off, info) in enumerate(rel):
            p = a + off - BASE; w, = struct.unpack_from('<I', img, p); t = info & 255; S = sv(info >> 8); nrel += 1
            if t == 2: w = (w + S) & 0xFFFFFFFF
            elif t == 4:
                loc = x.sym[info >> 8][2] >> 4 == 0
                w = (w & 0xFC000000) | ((((w & 0x3FFFFFF) << 2) + (S & 0x0FFFFFFF)) >> 2 & 0x3FFFFFF)
            elif t == 5:
                lo = next((struct.unpack_from('<I', img, a + o2 - BASE)[0] & 0xFFFF for o2, i2 in rel[k + 1:] if i2 & 255 == 6 and i2 >> 8 == info >> 8), 0)
                A = ((w & 0xFFFF) << 16) + (lo - 65536 if lo & 0x8000 else lo); w = (w & 0xFFFF0000) | (((A + S + 0x8000) >> 16) & 0xFFFF)
            elif t == 6:
                lo = w & 0xFFFF; w = (w & 0xFFFF0000) | ((S + (lo - 65536 if lo & 0x8000 else lo)) & 0xFFFF)
            elif t == 7:
                lo = w & 0xFFFF; w = (w & 0xFFFF0000) | ((S + (lo - 65536 if lo & 0x8000 else lo) - 0x80022BB0) & 0xFFFF)
            else: print('reloc type', t, o)
            # the LO16s are rewritten after the HI16 that reads them: relocations are ordered HI, LO
            struct.pack_into('<I', img, p, w)
# the file table: 32-bit x86 lays the bit fields out as the console's compiler does
c = f'{OUT}/ft.c'
open(c, 'w').write('#include "main/file_info.h"\n#define FA2N(c) (((u8)(c) - 0x20) & 0x3f)\n#define FNP(a,b,c,d) (FA2N(a) | (FA2N(b) << 6) | (FA2N(c) << 12) | (FA2N(d) << 18))\n#define FN(a,b,c,d,e,f,g,h) FNP(a,b,c,d), FNP(e,f,g,h)\ns_FileInfo g_FileTable[] = {\n#include "main/file_table.USA.inc"\n};\n')
subprocess.run(['gcc', '-m32', '-c', '-w', '-std=gnu89', '-undef', '-D_LANGUAGE_C', '-DVER_USA', '-DSKIP_ASM', '-nostdinc', f'-I{D}/include', f'-I{D}/include/psyq', f'-I{D}/include/decomp', '-o', f'{OUT}/ft.o', c], check=True)
subprocess.run(['objcopy', '-O', 'binary', '-j', '.data', f'{OUT}/ft.o', f'{OUT}/ft.bin'], check=True)
ft = open(f'{OUT}/ft.bin', 'rb').read(); a = syms['g_FileTable'] - BASE; end = syms['g_FilePaths'] - BASE
assert len(ft) == end - a, (len(ft), end - a)
img[a:end] = ft
xa = re.search(r'g_FileXaLoc\[\] = \{\s*#if VERSION_IS\(USA\)(.*?)#', open(f'{D}/src/main/file_info.c').read(), re.S).group(1)
xa = [int(v, 16) for v in re.findall(r'0x[0-9A-Fa-f]+', xa)]; struct.pack_into(f'<{len(xa)}I', img, syms['g_FileXaLoc'] - BASE, *xa)
# main.c's own data (src/main/main.c:14-76)
struct.pack_into('<II', img, 0, 0x800C9578, 0x80024B60); struct.pack_into('<4Bhh', img, syms['g_MainImg0'] - BASE, 1, 13, 32, 0, 768, 480); struct.pack_into('<4Bhh', img, syms['g_MainImg1'] - BASE, 0, 20, 0, 240, 0, 0)
open(f'{OUT}/main.img', 'wb').write(img)
rows = re.findall(r'/\*\s*(\d+) \*/ \{ (0x[0-9a-f]+),\s*(\d+),.*?// (\S+)', open(f'{D}/include/main/file_table.USA.inc').read())
open(f'{OUT}/files.txt', 'w').write(''.join(f'{i} {p} {int(s, 16)} {n}\n' for i, s, n, p in rows))
print(len(order), 'objects,', nrel, 'relocations,', len(rows), 'files; unresolved:', sorted(miss)[:20])
