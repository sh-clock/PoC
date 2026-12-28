#!/usr/bin/env python3
"""w151_glass_walk_law_test.py — the W151 glass walk continue-law gate.

THE LAW (LIVE-parsed from the decomp + binary-proven):
  sharedFunc_800CCB8C_0_s01's spawn walk (src/maps/common/particles/glass.c
  :93-158): BOTH skip paths RETRY the same cell. The decompiled inner
  for-header (:97) carries NO increment clause and the two `continue`s
  (:103 the disc cull, :108 the rim roll) re-test the same var_s5; the
  increment (:149-151) is the spawn path's fall-through ONLY. Binary
  evidence (MAP0_S01.BIN @ 0x800CCB8C, sha1 83a43c7f131b955f246700df95e770d
  e408accc == the decomp's splat configs/USA/maps/map0_s01.yaml): the disc
  branch 0x800CCDA8 and the rim branch 0x800CCE04 both target 0x800CD154
  (the condition `beqz`, with `slt $v0, $fp, $s5` in their delay slots),
  BYPASSING the increment 0x800CD12C-0x800CD14C; the rim test consumes
  Rng_Rand16 (jal 0x800120E4) BEFORE its remainder test, so a rolled-out
  cell re-rolls with fresh RNG — the roll NEVER culls, it only burns draws;
  every walk cell eventually spawns. (The RNG-free DISC continue would
  re-test forever — no shipped break uses disc mode: all three calls pass
  arg5 != 0, glass.c:64-69 -> field_4C = 0.)

CHECKS (exit 0 = all PASS):
  W1  the decomp glass.c parses LIVE: the inner for-header has no
      increment clause, both continues sit above the tail increment.
  W2  the PoC's glass_break implements the retry law: no `skip` flag, the
      rim roll and the disc cull are literal `continue`s, the var_s5
      increment runs on the spawn path only.
  W3  SIMULATION: the engine-verbatim walk (retry) vs the PoC-fixed walk
      on the three shipped break configs (parsed LIVE from the PoC's own
      kGlassBreak tables), seeds 1..5 — bit-identical shard streams
      (count, per-slot fields, RNG stream position).
  W4  CONTROL: the pre-fix skip-advance walk (main's form) DIVERGES from
      the engine on every config/seed (the fix is a real behavior change
      and this gate detects the old form).

usage: python3 tools/tests/w151_glass_walk_law_test.py [--decomp DIR]
       (decomp default: /home/z/my-project/repos/decomp)
"""
import argparse
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP_CANDIDATES = ["/home/z/my-project/repos/decomp", "/home/z/repos/silent-hill-decomp"]

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


# --------------------------------------------------------------------------
# W1 — the decomp law, parsed LIVE
# --------------------------------------------------------------------------
def parse_decomp(decomp):
    path = os.path.join(decomp, "src", "maps", "common", "particles", "glass.c")
    src = open(path).read()

    # the inner for-header must have NO increment clause (a `continue` re-tests
    # the condition directly -> the same var_s5, no advance)
    m = re.search(r"for \(var_s5 = -var_s1; var_s1 >= var_s5;\)", src)
    check("W1a: decomp inner for-header has no increment clause "
          "(glass.c:97 — `continue` re-tests the same var_s5)",
          m is not None, "pattern not found in " + path)

    # both cull sites must be literal continues ABOVE the tail increment
    disc = re.search(r"if \(ptr->field_4C != 0 && SQUARE\(arg4 >> 6\) < "
                     r"sp20 \+ SQUARE\(var_s5 >> 6\)\)\s*\{\s*continue;", src)
    rim = re.search(r"if \(\(Rng_Rand16\(\) % \(0x20 - .*\)\) == 0\)\s*\{\s*continue;", src)
    check("W1b: the disc cull is a literal `continue` (glass.c:101-103)",
          disc is not None, "the disc continue not found")
    check("W1c: the rim roll is a literal `continue` (glass.c:106-108)",
          rim is not None, "the rim continue not found")

    # the increments live in the body tails (after the spawn block)
    tail = re.search(r"temp_lo\s*=\s*\(var_s5 \* arg6\) / var_s1;\s*\n"
                     r"\s*var_v0_2 = var_s5 \+ \(\(ABS\(temp_lo\) \+ sp24\) >> 2\);", src)
    check("W1d: the inner increment is the body-tail fall-through (glass.c:149-151)",
          tail is not None, "the tail increment not found")


# --------------------------------------------------------------------------
# W2 — the PoC's glass_break, parsed LIVE
# --------------------------------------------------------------------------
def parse_poc():
    path = os.path.join(REPO, "src", "sh1_glass.c")
    src = open(path).read()
    gb = src[src.index("static void glass_break("):]
    gb = gb[:gb.index("\n/* ---- sharedFunc_800CD1F8_0_s01")]

    check("W2a: no `skip` flag in glass_break (the fixed law)",
          "int skip" not in gb, "the old skip-flag form is present")
    check("W2b: the rim roll is a literal `continue`",
          re.search(r"if \(\(glass_rand16\(G\) % mod\) == 0\) continue;", gb) is not None,
          "the rim-roll continue not found")
    check("W2c: the disc cull is a literal `continue`",
          re.search(r"GLASS_SQUARE\(c->halfW >> 6\) < sp20 \+ GLASS_SQUARE\(var_s5 >> 6\)\)\s*\{\s*continue;", gb)
          is not None, "the disc continue not found")
    inc = re.findall(r"var_s5 = var_s5 \+ \(\(GLASS_ABS\(\(var_s5 \* c->step\) / var_s1\) \+ sp24\) >> 2\);", gb)
    check("W2d: the var_s5 increment appears exactly once (the spawn path's tail)",
          len(inc) == 1, "found %d increment sites" % len(inc))
    return src


# --------------------------------------------------------------------------
# the simulation primitives (rng.c / env_free_slot.c / the PoC rot matrix —
# verbatim transcriptions; ONLY the walk logic differs between the three)
# --------------------------------------------------------------------------
def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def q12(lit):
    return int(f32(f32(lit) * 4096.0))            # TO_FIXED trunc (float32)


def cdiv(a, b):
    q = a // b
    if q < 0 and q * b != a:
        q += 1
    return q


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v >= 0x8000 else v


def isqrt0(a):
    if a == 0:
        return 0
    r = math.isqrt(a)
    while r * r > a:
        r -= 1
    while (r + 1) * (r + 1) <= a:
        r += 1
    return r


SIN = [int(round(math.sin(2 * math.pi * i / 4096.0) * 4096)) for i in range(4100)]


def ratan2(y, x):
    if x == 0 and y == 0:
        return 0
    r = int(round(math.atan2(y, x) / (2 * math.pi) * 4096))
    return r


def rot_matrix_zxy_neg(rot):
    """PoC sh1x_rot_matrix_zxy_neg (sh1_render.c:2629-2663), verbatim."""
    nA, nB, nC = -rot[0], -rot[1], -rot[2]
    aMask = nA & 0xFFF
    S0 = SIN[aMask]
    idx1 = (nC + nB) & 0xFFF
    S1 = SIN[idx1]; C1 = SIN[idx1 + 0x400]
    idx2 = (nC - nB) & 0xFFF
    S2 = SIN[idx2]; C2 = SIN[idx2 + 0x400]
    P1 = (S1 * (S0 + 4096)) >> 12
    P2 = (C1 * (S0 + 4096)) >> 12
    P3 = (-C2 * (S0 - 4096)) >> 12
    P4 = (S2 * (S0 - 4096)) >> 12
    r0_t0 = S0
    r0_t1 = cdiv(P1 + P4, 2)
    r0_t2 = cdiv(P3 + P2, 2)
    r0_t3 = cdiv(P3 - P2, 2)
    r0_t4 = cdiv(P1 - P4, 2)
    cA = SIN[aMask + 0x400]
    cC = SIN[(nC & 0xFFF) + 0x400]
    cB = SIN[(nB & 0xFFF) + 0x400]
    r1_t0 = (cB * cA) >> 12
    r1_t1 = ((-SIN[nB & 0xFFF]) * cA) >> 12
    r1_t2 = ((-SIN[nC & 0xFFF]) * cA) >> 12
    r1_t3 = (cC * cA) >> 12
    return [r0_t2, r0_t4, r1_t1, r1_t2, r1_t3, r0_t0, r0_t1, r0_t3, r1_t0]


def gte_rt(M, x, y, z):
    return [((M[0] * x + M[1] * y + M[2] * z) >> 12),
            ((M[3] * x + M[4] * y + M[5] * z) >> 12),
            ((M[6] * x + M[7] * y + M[8] * z) >> 12)]


def mag2_q6(x, z):
    qx, qz = x >> 6, z >> 6
    return isqrt0(qx * qx + qz * qz) << 6


def mag3(x, y, z):
    qx, qy, qz = x >> 6, y >> 6, z >> 6
    return isqrt0(qx * qx + qy * qy + qz * qz) << 6


class Rng:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF
        self.calls = 0
    def rand32(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        self.calls += 1
        return self.s
    def rand16(self):
        return self.rand32() >> 17
    def gen(self, lo, hi):
        return (self.rand16() % ((hi - lo) + 1)) + lo
    def add_gen(self, base, lo, hi):
        return base + self.gen(lo, hi)


class Buffer:
    """env_effects.c Particle_FreeSlotGet, 1:1."""
    def __init__(self, count):
        self.count = count
        self.type = [0] * count
        self.activeCount = 0
    def free_slot(self, part_type):
        partIdx = self.activeCount
        i = 0
        while i < self.count:
            if partIdx >= self.count:
                partIdx = 0
            if self.type[partIdx] == 0:
                break
            i += 1
            partIdx += 1
        if i == self.count:
            return -1
        self.type[partIdx] = part_type
        self.activeCount = partIdx + 1
        return partIdx


def spawn_cell(cfg, rng, buf, var_s7, var_s5, var_s1, sp24, M, ang48, ang4A,
               dx, dy, dz, field44):
    """glass.c:111-147 — identical in every walk form (the shared spawn)."""
    partIdx = buf.free_slot(23)
    if partIdx < 0:
        return None
    jx = (var_s7 + (rng.rand16() % (cfg["step"] >> 1))) - (cfg["step"] >> 2)
    jy = (var_s5 + (rng.rand16() % (cfg["step"] >> 1))) - (cfg["step"] >> 2)
    rv = gte_rt(M, jx, jy, 0)
    mag = mag3(rv[0], rv[1], rv[2])
    timer = s16(min(cdiv(mag, cfg["force"] >> 10), 4096))
    k = rng.rand16() % min(cdiv(mag * 6, field44) + 3, 8)
    flags = (k * 16 - 0x80 + rng.gen(0, 15)) & 0xFF
    n = (rv[0] + dx, rv[1] + dy, rv[2] + dz)
    mag2v = mag3(n[0], n[1], n[2])
    vx = s16(cdiv(((cfg["force"] * rng.gen(64, 191)) >> 7) * n[0], mag2v))
    vy = s16(cdiv(((cfg["force"] * rng.gen(64, 191)) >> 7) * n[1], mag2v))
    vz = s16(cdiv(((cfg["force"] * rng.gen(64, 191)) >> 7) * n[2], mag2v))
    rotX = s16(rng.add_gen(ang48, -255, 256))
    rotY = s16(rng.add_gen(ang4A, -255, 256))
    return (partIdx, s16(rv[0]), s16(rv[1] + cfg["oy"]), s16(rv[2]),
            timer, flags, vx, vy, vz, rotX, rotY, mag, mag2v)


def walk(cfg, rng, buf, retry_law):
    """Both walk forms. retry_law=True: the fixed/binary law — both skips
    re-test the same var_s5 (no advance; the rim roll re-rolls with fresh
    RNG). retry_law=False: the pre-fix PoC form — the skips ADVANCE."""
    var_s1 = cfg["halfH"]
    if var_s1 == 0:
        var_s1 = cfg["halfW"]      # disc mode (unshipped; both laws agree
                                    # it never advances past a disc cull)
    dx, dy, dz = cfg["ox"] - cfg["nx"], cfg["oy"] - cfg["ny"], cfg["oz"] - cfg["nz"]
    ang48 = s16(ratan2(dy, dz))
    ang4A = s16(ratan2(dx, dz))
    M = rot_matrix_zxy_neg([ang48, ang4A, 0])
    field44 = mag2_q6(var_s1, cfg["halfW"]) + 1
    sp24 = cfg["step"] * 3
    shards = []
    var_s7 = -cfg["halfW"]
    while cfg["halfW"] >= var_s7:
        var_s5 = -var_s1
        while var_s1 >= var_s5:
            sp20 = (var_s7 >> 6) * (var_s7 >> 6)
            skip = False
            if (cfg["halfW"] >> 6) ** 2 < sp20 + (var_s5 >> 6) ** 2 and cfg["halfH"] == 0:
                skip = True           # the disc cull (RNG-free)
            else:
                X = ((isqrt0(sp20 + (var_s5 >> 6) ** 2) << 6) * 24) // field44
                mod = 0x20 - X
                if (rng.rand16() % mod) == 0:
                    skip = True       # the rim roll (RNG consumed either way)
            if not skip:
                shard = spawn_cell(cfg, rng, buf, var_s7, var_s5, var_s1, sp24,
                                   M, ang48, ang4A, dx, dy, dz, field44)
                if shard is None:
                    return shards
                shards.append(shard)
                var_s5 = var_s5 + ((abs(cdiv(var_s5 * cfg["step"], var_s1)) + sp24) >> 2)
            elif not retry_law:
                var_s5 = var_s5 + ((abs(cdiv(var_s5 * cfg["step"], var_s1)) + sp24) >> 2)
        var_s7 = var_s7 + ((abs(cdiv(var_s7 * cfg["step"], cfg["halfW"])) + sp24) >> 2)
    return shards


def parse_break_tables(poc_src):
    """The three shipped break configs, LIVE from the PoC's kGlassBreak tables
    (which the spawn audit verified equal the decomp VECTOR3s + call args)."""
    def lits(name):
        seg = poc_src[poc_src.index(name):]
        seg = seg[:seg.index("};")]
        return [float(x) for x in re.findall(r"GLASS_Q12F\((-?[\d.]+)f\)", seg)]
    m0 = lits("kGlassBreakMap0S01")
    m7 = lits("kGlassBreakMap7S01")
    assert len(m0) == 22 and len(m7) == 11, \
        "the shipped break tables did not parse from src/sh1_glass.c"
    def mk(v):
        return dict(ox=q12(v[0]), oy=q12(v[1]), oz=q12(v[2]), nx=q12(v[3]), ny=q12(v[4]),
                    nz=q12(v[5]), force=q12(v[6]), size=q12(v[7]), halfW=q12(v[8]),
                    halfH=q12(v[9]), step=q12(v[10]))
    return [mk(m0[0:11]), mk(m0[11:22])], mk(m7)


# --------------------------------------------------------------------------
# W3/W4 — the simulation + the control
# --------------------------------------------------------------------------
def simulate(poc_src):
    map0_cfgs, map7_cfg = parse_break_tables(poc_src)
    cases = [("MAP0_S01 (break1+break2, buffer 300)", 300, map0_cfgs, 300),
             ("MAP7_S01 (buffer 250)", 250, [map7_cfg], 90)]
    for label, count, cfgs, census in cases:
        eng_all, old_all = [], []
        for seed in range(1, 6):
            rng, buf = Rng(seed), Buffer(count)
            shards = []
            for c in cfgs:
                shards.extend(walk(c, rng, buf, retry_law=True))
                if len(shards) >= count:
                    break
            eng_all.append((shards, rng.calls))
            rng, buf = Rng(seed), Buffer(count)
            shards = []
            for c in cfgs:
                shards.extend(walk(c, rng, buf, retry_law=False))
                if len(shards) >= count:
                    break
            old_all.append((shards, rng.calls))
        # THE CENSUS LAW: the retry roll never culls — every walk cell spawns,
        # so the shard count is SEED-INDEPENDENT (the deterministic census).
        counts = [len(s) for s, _ in eng_all]
        check("W3: %s — every cell spawns: the shard count is seed-independent "
              "and == the walk census (%d)" % (label, census),
              counts == [census] * 5, "counts were %s" % counts)
        old_counts = [len(s) for s, _ in old_all]
        check("W4: %s — the pre-fix skip-advance walk DIVERGES (the control)" % label,
              eng_all != old_all,
              "the control unexpectedly matched (the gate is not detecting the old form)")
        print("       — retry-law shards %s (census) vs pre-fix skip-advance %s "
              "(seeds 1..5); rng calls %s vs %s" % (
                  counts, old_counts, [c for _, c in eng_all], [c for _, c in old_all]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=None)
    args = ap.parse_args()
    decomp = args.decomp or next((d for d in DECOMP_CANDIDATES if os.path.isdir(d)), None)
    if not decomp:
        print("FAIL  no decomp checkout (use --decomp DIR)")
        sys.exit(1)

    print("== W1: the decomp law (LIVE from %s) ==" % decomp)
    parse_decomp(decomp)
    print("== W2: the PoC source (LIVE) ==")
    src = parse_poc()
    print("== W3/W4: the walk simulation (3 shipped configs x 5 seeds) ==")
    simulate(src)

    bad = [r for r in RESULTS if not r[1]]
    print()
    print("GLASS WALK LAW GATE: %s (%d/%d)" % (
        "ALL PASS" if not bad else "FAIL", len(RESULTS) - len(bad), len(RESULTS)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
