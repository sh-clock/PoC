#!/usr/bin/env python3
"""W236 law gate — the INDEPENDENT second transcription of swanstation's
reverb convolver (libretro/swanstation GPL-3.0, src/core/spu.c:806-951 at
HEAD b3ba834; the old C++ form spu.cpp:1551-1633 at 01a6ed6~1, identical).

The gate: gen vectors -> run the C harness (tools/rev_law_gate.c, which
includes src/sh1_reverb.h = transcription copy 1) -> check the C outputs
against THIS transcription (copy 2). Fuzz: random register sets, mbase
from the game's own _spu_rev_startaddr[10], impulse/sine/noise inputs,
plus the directed case the task names: the game's ROOM preset (the fixed
register set) + an impulse input.

Usage:
  python3 rev_law_gate.py gen    vectors.bin
  ./rev_law_gate vectors.bin out.bin
  python3 rev_law_gate.py check  vectors.bin out.bin
  python3 rev_law_gate.py all  [harness-path]     # gen+run+check, exit 1 on diff
"""
import struct, sys, math, random, subprocess, os

RAM_SIZE = 0x80000
ADDR_MASK = (RAM_SIZE - 1) // 2          # spu.c:806
TAPS = (-1, 2, -10, 35, -103, 266, -616, 1332, -2960, 10246, 10246,
        -2960, 1332, -616, 266, -103, 35, -10, 2, -1)   # spu.c:312-313

def s16(v):
    return ((v + 0x8000) & 0xFFFF) - 0x8000

def clamp16(v):                          # spu.c:99
    return -0x8000 if v < -0x8000 else (0x7FFF if v > 0x7FFF else v)

def apply_volume(sample, vol):           # spu.c:100
    return (sample * vol) >> 15

# The game's own ROOM preset, _spu_rev_param block 1 (smf_tables.h:6-29,
# entries 18..33 as LE u16 pairs — the same bytes sh1_audio.c's
# spu_reverb_room_regs16 extracts; cross-checked against the published SDK
# Space row: block 5 low/high pairs 033D 0231 7E00 5000 B400 B000 4C00).
ROOM_REV = [
    0x007D, 0x005B, 0x6D80, 0x54B8, 0xBED0, 0x0000, 0x0000, 0xBA80,
    0x5800, 0x5300, 0x04D6, 0x0333, 0x03F0, 0x0227, 0x0374, 0x01EF,
    0x0334, 0x01B5, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000,
    0x01B4, 0x0136, 0x00B8, 0x005C, 0x8000, 0x8000, 0x8000, 0x8000,
]
STARTADDR = [0xFEFF, 0xFB28, 0xFC18, 0xF6F8, 0xF204,
             0xEA44, 0xE128, 0xCFF8, 0xCFF8, 0xF880]  # s_rmp0.o .data

class Reverb:
    """The spu.c:144-171 / :336-338 / :355-366 state."""
    def __init__(self, rev, mbase_raw, vl, vr, enabled=1):
        self.c = [v & 0xFFFF for v in rev]           # rev[0..31], u16
        self.base = (mbase_raw << 2) & 0x3FFFF       # spu.c:1769
        self.cur = self.base                         # spu.c:1770
        self.pos = 0
        self.vl, self.vr = vl, vr
        self.en = enabled
        self.down = [[0] * 128 for _ in range(2)]
        self.up = [[0] * 64 for _ in range(2)]
        self.ram = bytearray(RAM_SIZE)

    # register views (spu.c:149-169)
    def a(self, i):        # address register, unsigned
        return self.c[i]
    def s(self, i):        # coefficient register, signed
        return s16(self.c[i])

    def mem_addr(self, address):                      # spu.c:810-815
        off = (self.cur + (address & ADDR_MASK)) & 0xFFFFFFFF
        off = (off + (self.base & (0xFFFFFFFF if (off >> 18) & 1 else 0))) \
              & 0xFFFFFFFF
        return (off & ADDR_MASK) * 2

    def read(self, address, off=0):                   # spu.c:817-822
        p = self.mem_addr(((address << 2) + (off & 0xFFFFFFFF)) & 0xFFFFFFFF)
        return s16(self.ram[p] | (self.ram[p + 1] << 8))

    def write(self, address, value):                  # spu.c:824-828
        p = self.mem_addr((address << 2) & 0xFFFFFFFF)
        v = value & 0xFFFF
        self.ram[p] = v & 0xFF
        self.ram[p + 1] = v >> 8

    def downsample(self, lr, i0):                     # spu.c:831-839
        b = self.down[lr]
        out = 0x4000 * b[i0 + 19]
        for i in range(20):
            out += TAPS[i] * b[i0 + i * 2]
        return clamp16(out >> 15)

    def upsample(self, lr, u0):                       # spu.c:842-850
        b = self.up[lr]
        out = 0
        for i in range(20):
            out += TAPS[i] * b[u0 + i]
        return clamp16(out >> 14)

    @staticmethod
    def revneg(s):                                    # spu.c:852
        return 0x7FFF if s == -32768 else -s

    @staticmethod
    def iiasm(alpha, sample):                         # spu.c:854-859
        if alpha == -32768:
            return 0 if sample == -32768 else sample * -65536
        return sample * (32768 - alpha)

    def step(self, lr, inp):                          # spu.c:862-908
        if self.en:
            in_ = (inp * self.s(30 + lr)) >> 14      # IN_COEF[lr]
            ia = clamp16((((self.read(self.a(16 + lr)) * self.s(7)) >> 14)
                          + in_) >> 1)               # IIR_SRC_A[lr], IIR_COEF
            ib = clamp16((((self.read(self.a(24 + (lr ^ 1))) * self.s(7)) >> 14)
                          + in_) >> 1)               # IIR_SRC_B[lr^1]
            iir_a = clamp16((((ia * self.s(2)) >> 14) +
                            ((self.iiasm(self.s(2),
                               self.read(self.a(10 + lr), -1)) >> 14))) >> 1)
            iir_b = clamp16((((ib * self.s(2)) >> 14) +
                            ((self.iiasm(self.s(2),
                               self.read(self.a(18 + lr), -1)) >> 14))) >> 1)
            self.write(self.a(10 + lr), iir_a)       # IIR_DEST_A[lr]
            self.write(self.a(18 + lr), iir_b)       # IIR_DEST_B[lr]
        acc = ((self.read(self.a(12 + lr)) * self.s(3)) >> 14) \
            + ((self.read(self.a(14 + lr)) * self.s(4)) >> 14) \
            + ((self.read(self.a(20 + lr)) * self.s(5)) >> 14) \
            + ((self.read(self.a(22 + lr)) * self.s(6)) >> 14)
        fb_a = self.read((self.a(26 + lr) - self.a(0)) & 0xFFFFFFFF)
        fb_b = self.read((self.a(28 + lr) - self.a(1)) & 0xFFFFFFFF)
        mda = clamp16((acc + ((fb_a * self.revneg(self.s(8))) >> 14)) >> 1)
        mdb = clamp16(fb_a + ((((mda * self.s(8)) >> 14) +
                              ((fb_b * self.revneg(self.s(9))) >> 14)) >> 1))
        if self.en:
            self.write(self.a(26 + lr), mda)         # MIX_DEST_A[lr]
            self.write(self.a(28 + lr), mdb)         # MIX_DEST_B[lr]
        return clamp16(fb_b + ((mdb * self.s(9)) >> 15))

    def process(self, l_in, r_in):                    # spu.c:910-951
        pos, half = self.pos, self.pos >> 1
        u0 = (half - 19) & 0x1F
        li, ri = s16(l_in), s16(r_in)
        self.down[0][pos] = self.down[0][pos | 0x40] = li
        self.down[1][pos] = self.down[1][pos | 0x40] = ri
        if pos & 1:
            for lr in (0, 1):
                inp = self.downsample(lr, (pos - 38) & 0x3F)
                res = s16(self.step(lr, inp))
                self.up[lr][half | 0x20] = self.up[lr][half] = res
            self.cur = (self.cur + 1) & 0x3FFFF
            if self.cur == 0:
                self.cur = self.base
            out = (self.upsample(0, u0), self.upsample(1, u0))
        else:
            out = (self.up[0][u0 + 9], self.up[1][u0 + 9])
        self.pos = (pos + 1) & 0x3F
        return apply_volume(out[0], self.vl), apply_volume(out[1], self.vr)

def fnv1a(buf):
    h = 0x811C9DC5
    for b in buf:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h

def gen_cases(n_random=95, n_frames=2048, seed=0x5EEDBEEF):
    rng = random.Random(seed)
    cases = []
    # The directed case: the game's ROOM preset + an impulse input
    # (mBASE 0xFB28, depth 20 -> vLOUT/vROUT 0x1400).
    inp = [(0x4000, 0)] + [(0, 0)] * (n_frames - 1)
    cases.append((list(ROOM_REV), 0xFB28, 0x1400, 0x1400, inp))
    for _ in range(n_random):
        rev = []
        for i in range(32):
            if i in (2, 3, 4, 5, 6, 7, 8, 9, 30, 31):
                rev.append(rng.randrange(0x10000))       # coefficients
            else:
                rev.append(rng.randrange(0, 0x4000))     # area offsets
        if rng.random() < 0.25: rev[2] = 0x8000          # iiasm edge
        if rng.random() < 0.25: rev[30] = 0x8000
        mbase = STARTADDR[rng.randrange(10)]
        vl = rng.randrange(0, 0x8000)
        vr = rng.randrange(0, 0x8000)
        kind = rng.randrange(3)
        inp = []
        if kind == 0:      # impulse + quiet noise
            inp = [(0x3000, -0x3000)] + [(rng.randrange(-64, 64),
                                          rng.randrange(-64, 64))
                                         for _ in range(n_frames - 1)]
        elif kind == 1:    # sine pair
            inp = [(int(12000 * math.sin(2 * math.pi * 440 * f / 44100)),
                    int(9000 * math.sin(2 * math.pi * 660 * f / 44100)))
                   for f in range(n_frames)]
        else:              # noise
            inp = [(rng.randrange(-32768, 32768),
                    rng.randrange(-32768, 32768)) for _ in range(n_frames)]
        cases.append((rev, mbase, vl, vr, inp))
    return cases

def write_vectors(path, cases):
    with open(path, "wb") as f:
        f.write(struct.pack("<I", len(cases)))
        for rev, mbase, vl, vr, inp in cases:
            f.write(struct.pack("<32H", *rev))
            f.write(struct.pack("<HHHH", mbase, vl, vr, len(inp)))
            for l, r in inp:
                f.write(struct.pack("<hh", l, r))

def run_python(cases):
    outs = []
    for rev, mbase, vl, vr, inp in cases:
        rv = Reverb(rev, mbase, vl, vr)
        frames = []
        for l, r in inp:
            lo, ro = rv.process(l, r)
            frames.append((lo, ro))
        outs.append((frames, fnv1a(rv.ram)))
    return outs

def read_harness_out(path, cases):
    outs = []
    with open(path, "rb") as f:
        n, = struct.unpack("<I", f.read(4))
        for k in range(n):
            nf = len(cases[k][4])
            raw = struct.unpack("<%di" % (2 * nf), f.read(8 * nf))
            frames = [(raw[2 * i], raw[2 * i + 1]) for i in range(nf)]
            h, = struct.unpack("<I", f.read(4))
            outs.append((frames, h))
    return outs

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    vec, out = "vectors.bin", "out.bin"
    harness = sys.argv[2] if len(sys.argv) > 2 else "./rev_law_gate"
    if cmd == "gen":
        write_vectors(vec, gen_cases())
        print("wrote", vec)
        return
    cases = gen_cases()
    if cmd == "check":
        py = run_python(cases)
        c = read_harness_out(out, cases)
        bad = 0
        for i, ((pf, ph), (cf, ch)) in enumerate(zip(py, c)):
            if pf != cf or ph != ch:
                bad += 1
                if bad <= 3:
                    for j, (a, b) in enumerate(zip(pf, cf)):
                        if a != b:
                            print(f"case {i} frame {j}: py {a} c {b}")
                            break
                    if ph != ch:
                        print(f"case {i} RAM fnv: py {ph:#x} c {ch:#x}")
        print(f"law gate: {len(cases) - bad}/{len(cases)} cases match"
              f" (frames + final RAM)")
        sys.exit(1 if bad else 0)
    if cmd == "all":
        write_vectors(vec, cases)
        subprocess.run([harness, vec, out], check=True)
        sys.argv = [sys.argv[0], "check"]
        main()

if __name__ == "__main__":
    main()
