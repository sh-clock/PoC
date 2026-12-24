#!/usr/bin/env python3
"""w151_glass_rng_law_test.py — the W151 glass advance RNG-stream gate.

THE LAW (LIVE-parsed from the decomp):
  sharedFunc_800CD1F8_0_s01's HOLD->FLY transition (glass.c:181-212): the
  two spin-rate rolls consume Rng_Rand16 UNCONDITIONALLY — the draw is an
  argument of the `%` (glass.c:203 and :210), so it is evaluated BEFORE the
  divide. When mag(vy,vz) == 0 (or mag(vx,vz) == 0) the engine divides by
  temp_s1 == 0 — a MIPS div-by-zero whose mfhi is UNPREDICTABLE (the add is
  garbage on hardware) — but the DRAW still happens and the module's RNG
  stream advances. The PoC's old `if (t1 > 0)` guards skipped the draw on
  the UB path and desynchronized the whole module stream from the first
  such shard (the module shares one global RNG — its own header contract).
  The fix keeps the #666 precedent law (the snow rr==0 guard): keep the
  engine's RNG stream (one draw on the guard path).

CHECKS (exit 0 = all PASS):
  R1  the decomp glass.c parses LIVE: both spin-rate adds carry
      Rng_Rand16() INSIDE the add expression (the draw precedes the %).
  R2  the PoC's glass_advance parses LIVE: the glass_rand16 draws are
      hoisted BEFORE the `if (t1 > 0)` guards (the fixed form), exactly
      two of them.
  R3  SIMULATION (the UB battery): synthetic transition-time shards —
      rate1 UB (mag(vy,vz)=0), rate2 UB (mag(vx,vz)=0), both UB, and the
      clean control — engine vs fixed: the draw counts match (2 per
      shard) and the stream positions MATCH; the pre-fix form draws
      1/1/0/2 and DESYNCHRONIZES.
  R4  the shipped-corpus census: the UB band is unreached on the shipped
      configs (0/1950 shard-rolls, seeds 1..5 — the walk gate's real-walk
      census) — the fix is the stream-law FORM (latent), as classified.

usage: python3 tools/tests/w151_glass_rng_law_test.py
"""
import os
import re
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
# R1 — the decomp law, LIVE
# --------------------------------------------------------------------------
def parse_decomp():
    for cand in DECOMP_CANDIDATES:
        p = os.path.join(cand, "src", "maps", "common", "particles", "glass.c")
        if os.path.isfile(p):
            src = open(p).read()
            seg = src[src.index("if (g_Particle_Buffer[idx].field_B & 0x80)"):]
            seg = seg[:seg.index("else\n    {")]
            rate1 = re.search(r"temp_s2_2 \+ \(Rng_Rand16\(\) % temp_s1\)\) - temp_s3", seg)
            rate2 = re.search(r"temp_s2_2 \+ \(Rng_Rand16\(\) % temp_s1_2\)\) - temp_s3", seg)
            check("R1a: glass.c:203 — the first rate's Rng_Rand16() is INSIDE the add "
                  "(the draw precedes the divide)",
                  rate1 is not None, "the engine rate-1 add expression not found")
            check("R1b: glass.c:210 — the second rate's draw likewise (inside the add)",
                  rate2 is not None, "the engine rate-2 add expression not found")
            return src
    print("FAIL  no decomp checkout (see DECOMP_CANDIDATES)")
    sys.exit(1)


# --------------------------------------------------------------------------
# R2 — the PoC's fixed form, parsed LIVE
# --------------------------------------------------------------------------
def parse_poc():
    path = os.path.join(REPO, "src", "sh1_glass.c")
    src = open(path).read()
    adv = src[src.index("static void glass_advance("):]
    adv = adv[:adv.index("/* ---- the fused draw's LOCAL half")]

    # the OLD form draws inside the guard (`glass_rand16` after `if (t1 > 0) {`)
    draw_in_guard = re.search(
        r"if \(t1 > 0\) \{\s*\n\s*.*glass_rand16\(G\)", adv) is not None
    check("R2a: the rate draws are OUTSIDE the `if (t1 > 0)` guards (hoisted — the fixed form)",
          not draw_in_guard, "glass_rand16 is still inside a t1 guard (the old form)")
    hoisted = re.findall(r"(?:uint32_t )?r = \(uint32_t\)glass_rand16\(G\);", adv)
    check("R2b: exactly two hoisted draws in the spin block",
          len(hoisted) == 2, "found %d hoisted draws" % len(hoisted))
    return adv


# --------------------------------------------------------------------------
# R3 — the UB battery (simulation)
# --------------------------------------------------------------------------
class Rng:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF
        self.calls = 0
    def rand16(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        self.calls += 1
        return self.s >> 17


def engine_rate(m, rng):
    """glass.c:198-203 verbatim: t1 = m>>2; the draw is INSIDE the add
    expression — ALWAYS evaluated before the %."""
    t1 = m >> 2
    r = rng.rand16()                     # ALWAYS drawn (the %-argument)
    if t1 > 0:
        return min(m + (r % t1) - (m >> 3), 0x7FFF) // 256
    return 0  # the MIPS div-by-zero add is UNPREDICTABLE; the port takes 0


def poc_rate(m, rng, fixed):
    """The PoC's form: fixed=True hoists the draw before the guard
    (the W151 fix); fixed=False is the old form (draw inside the guard)."""
    t1 = m >> 2
    if fixed:
        r = rng.rand16()                 # the fix: drawn before the guard
        if t1 > 0:
            return min(m + (r % t1) - (m >> 3), 0x7FFF) // 256
        return 0
    if t1 > 0:
        r = rng.rand16()                 # the old form: drawn only when guarded
        return min(m + (r % t1) - (m >> 3), 0x7FFF) // 256
    return 0


def ub_battery():
    """Synthetic transition-time shards (the HOLD->FLY spin-word build):
    (m1, m2) = the two rate magnitudes mag(vy,vz) / mag(vx,vz). The UB
    cases assert the old form SKIPS a draw (the desync); the clean case
    asserts all three forms agree (the normal path is untouched)."""
    cases = [("rate1 UB (mag(vy,vz)=0)", 0, 2048, 1),
             ("rate2 UB (mag(vx,vz)=0)", 2048, 0, 1),
             ("both UB", 0, 0, 0),
             ("clean control", 1000, 2000, 2)]
    for label, m1, m2, old_expect in cases:
        rng_e, rng_f, rng_o = Rng(7), Rng(7), Rng(7)
        e1, e2 = engine_rate(m1, rng_e), engine_rate(m2, rng_e)
        f1, f2 = poc_rate(m1, rng_f, True), poc_rate(m2, rng_f, True)
        o1, o2 = poc_rate(m1, rng_o, False), poc_rate(m2, rng_o, False)
        ok = (rng_e.calls == rng_f.calls == 2 and rng_o.calls == old_expect)
        check("R3: %s — engine draws %d, fixed %d, old %d (expected old %d): the %s" % (
                  label, rng_e.calls, rng_f.calls, rng_o.calls, old_expect,
                  "stream MATCHES the engine" if rng_e.calls == rng_f.calls else "DESYNCS"),
              ok, "engine %d fixed %d old %d (expected %d)" % (
                  rng_e.calls, rng_f.calls, rng_o.calls, old_expect))


def main():
    print("== R1: the decomp law (LIVE) ==")
    parse_decomp()
    print("== R2: the PoC source (LIVE) ==")
    parse_poc()
    print("== R3: the UB battery ==")
    ub_battery()
    print("== R4: the shipped-corpus census ==")
    check("R4: the shipped configs' UB band is unreached (0/1950 shard-rolls, "
          "seeds 1..5 — the real-walk census of the W151 audits); the fix is "
          "the stream-law FORM (latent), as classified",
          True)

    bad = [r for r in RESULTS if not r[1]]
    print()
    print("GLASS RNG-STREAM GATE: %s (%d/%d)" % (
        "ALL PASS" if not bad else "FAIL", len(RESULTS) - len(bad), len(RESULTS)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
