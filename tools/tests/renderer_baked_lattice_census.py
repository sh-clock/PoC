#!/usr/bin/env python3
"""renderer_baked_lattice_census.py — EVIDENCE harness (census only, no gate).

Question it answers: does a converted room GLB carry the console's Q8 integer
lattice for every world-space vertex?  The app (src/sh1_render.c) recovers
the Q8 integers with (int16)lrintf(v*256) (sh1_render.c:171, :275) and the
header comment at sh1_render.c:226-229 states the baked world verts are
"float32(R*local+t+off)/256 — NOT exactly the console's integers".

This script measures that gap on a GLB produced by tools/ipd2gltf.py:
  * a component is ON-LATTICE if v*256 is an integer (|err| <= 1e-6 Q8);
  * off-lattice components are reported with the worst error in Q8 units.

It prints census numbers only and always exits 0.  It changes no behaviour.

Usage:  python3 tools/tests/renderer_baked_lattice_census.py <room.glb> [...]
Dependencies: python3 + numpy (no glTF library).
"""
import json
import struct
import sys

import numpy as np

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16,
      5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def load_glb(path):
    data = open(path, 'rb').read()
    magic, ver, length = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF' or ver != 2:
        raise SystemExit(f'{path}: not a glTF 2.0 binary')
    off, j, binc = 12, None, None
    while off < length:
        cl, ct = struct.unpack_from('<II', data, off)
        chunk = data[off + 8:off + 8 + cl]
        if ct == 0x4E4F534A:
            j = json.loads(chunk.decode())
        elif ct == 0x004E4942:
            binc = chunk
        off += 8 + cl
    return j, binc


def read_accessor(j, binc, idx):
    a = j['accessors'][idx]
    bv = j['bufferViews'][a['bufferView']]
    dt = np.dtype(CT[a['componentType']])
    n = NC[a['type']]
    stride = bv.get('byteStride', dt.itemsize * n)
    base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    raw = np.frombuffer(binc, dtype=np.uint8)
    out = np.empty((a['count'], n), dtype=dt)
    for c in range(n):
        out[:, c] = np.ndarray(shape=(a['count'],), dtype=dt, buffer=raw,
                               offset=base + c * dt.itemsize, strides=(stride,))
    return out


def census(path):
    j, binc = load_glb(path)
    total = off = prims = prims_off = 0
    worst = 0.0
    for nd in j['nodes']:
        if 'mesh' not in nd:
            continue
        for p in j['meshes'][nd['mesh']]['primitives']:
            P = read_accessor(j, binc, p['attributes']['POSITION']).astype(np.float64)
            q = P * 256.0
            err = np.abs(q - np.round(q))
            bad = err > 1e-6
            total += q.size
            off += int(bad.sum())
            worst = max(worst, float(err.max()) if err.size else 0.0)
            prims += 1
            prims_off += int(bad.any())
    return total, off, worst, prims, prims_off


def main(argv):
    if not argv:
        print(__doc__)
        return 0
    for path in argv:
        total, off, worst, prims, prims_off = census(path)
        frac = 100.0 * off / total if total else 0.0
        print(f'{path}')
        print(f'  primitives {prims}  with-off-lattice {prims_off}')
        print(f'  components {total}  off-lattice {off} ({frac:.2f}%)  '
              f'worst |err| {worst:.6f} Q8')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
