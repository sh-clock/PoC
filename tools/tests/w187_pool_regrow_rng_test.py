#!/usr/bin/env python3
"""w187_pool_regrow_rng_test.py — THE BLOOD POOL's REGROW RNG DRAW (W187).

THE UNCOVERED LAW (the W181 gate's own gap — it checks the pool's lattice /
u/v / clut laws but never the radius-ramp branch's RNG stream): the engine's
fused pool advance+draw func_80062708 consumes ONE Rng_GenerateUInt(0, 1)
EVERY FRAME a drawn pool's PRE-advance age (field_208) is below Q12(5.0f)
— the draw selects WHICH four surfaces the regrow check probes (the cross
env_effects.c:1963-1966 vs the corners :1970-1973), and BOTH probe sets
pass on the port's flat-floor stand-in, so the DRAW itself is the branch's
whole observable law at module level. The port (pre-W187) consumed ZERO
draws — a latent global-stream divergence for any later RNG consumer in
the family (the corpus's pool scenes — HP1F03's three pools, POOL1's one —
have no later blood draws, so the defect was invisible; the fix restores
the engine's exact stream).

Checks (all LIVE parses — the decomp oracle + the port's own sources):
  R1  the decomp law's SHAPE: inside func_80062708, the Q12(20.0f)
      Manhattan cull RETURN precedes the radius branch; the
      `ptr->field_208 >= Q12(5.0f)` branch takes the full radius with NO
      draw; the else (ramp) branch draws Rng_GenerateUInt(0, 1) BEFORE its
      first Collision_SurfaceGet.
  R2  the port's collect (sh1_water.c's pool branch) consumes the draw at
      the engine's own point: AFTER the Q12(20) Manhattan cull's continue,
      gated on the PRE-advance age < 4096*5, BEFORE the radius ramp.
  R3  sh1_blood.c's sh1_blood_pool_regrow_draw is exactly ONE
      blood_gen(B, 0, 1) draw (the Rng_GenerateUInt(0, 1) law, rng.h:90-91).
  R4  the draw rides the module's own LCG stream (1664525u/1013904223u —
      main/rng.c Rng_Rand32, the same discipline as the fire/snow/glass).

Env: SH1_DECOMP (default /home/z/my-project/repos/decomp).
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    os.path.join(REPO, "..", "decomp"))

fails = []


def need(name, cond, why=""):
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — %s" % why) if why else ""))
    if not cond:
        fails.append(name)


def body_of(text, sig, end=r"\n\}"):
    m = re.search(re.escape(sig) + r"(.*?)" + end, text, re.S)
    return m.group(1) if m else None


print("W187 pool-regrow RNG gate (live decomp %s)" % DECOMP)

# ---- R1: the decomp law -------------------------------------------------
env = os.path.join(DECOMP, "src/bodyprog/gfx/env_effects.c")
pool = None
if os.path.isfile(env):
    pool = body_of(open(env, encoding="utf-8").read(),
                   "bool func_80062708(POLY_FT4** poly, s32 idx)")
need("R1a the decomp func_80062708 body found", pool is not None)
if pool:
    cull = pool.find("Q12(20.0f)")
    ramp = pool.find("ptr->field_208 >= Q12(5.0f)")
    draw = pool.find("Rng_GenerateUInt(0, 1)")
    probe = pool.find("Collision_SurfaceGet(&surfaces[0]")
    need("R1b the Q12(20) cull precedes the radius branch",
         0 <= cull < ramp, "cull@%d ramp@%d" % (cull, ramp))
    need("R1c the ramp branch's draw precedes its first surface probe",
         ramp < draw < probe,
         "ramp@%d draw@%d probe@%d" % (ramp, draw, probe))
    # the >= Q12(5) branch (full radius) must carry NO draw before the
    # else's own — everything between `ramp` and the else is the full path
    else_pos = pool.find("else", ramp)
    full_branch = pool[ramp:else_pos if else_pos > ramp else ramp + 200]
    need("R1d the full-radius branch carries no RNG draw",
         "Rng_GenerateUInt" not in full_branch)

# ---- R2: the port's collect (the engine's own point) --------------------
water = open(os.path.join(REPO, "src/sh1_water.c"), encoding="utf-8").read()
m = re.search(r"/\* ---- the POOL \(type 4\) ---- \*/(.*?)"
              r"\n            \} else if", water, re.S)
poolport = m.group(1) if m else None
need("R2a the collect's pool branch found", poolport is not None)
if poolport:
    cullp = poolport.find("20 * 4096")
    drawp = poolport.find("sh1_blood_pool_regrow_draw(Bd)")
    agep = poolport.find("int age = (int)p->agePre")
    radp = poolport.find("int radius =")
    need("R2b the draw sits AFTER the Q12(20) cull and the age snapshot, "
         "BEFORE the radius ramp",
         0 <= cullp < agep < drawp < radp,
         "cull@%d age@%d draw@%d radius@%d" % (cullp, agep, drawp, radp))
    need("R2c the draw is gated on the PRE-advance age < Q12(5)",
         re.search(r"if \(age < 4096 \* 5\)\s*\n\s*"
                   r"sh1_blood_pool_regrow_draw\(Bd\);",
                   poolport) is not None)
    need("R2d the cull is the engine's draw-only Manhattan form (continue,"
         " no kill)",
         re.search(r"if \(dx \+ dz > 20 \* 4096\) \{\s*\n\s*nBloodCull\+\+;"
                   r"\s*\n\s*continue;", poolport) is not None)

# ---- R3: the module's draw helper ---------------------------------------
blood = open(os.path.join(REPO, "src/sh1_blood.c"), encoding="utf-8").read()
need("R3 sh1_blood_pool_regrow_draw is exactly ONE blood_gen(B, 0, 1) draw",
     re.search(r"void sh1_blood_pool_regrow_draw\(Blood \*B\) \{\s*\n"
               r"\s*blood_gen\(B, 0, 1\);\s*\n\}", blood) is not None)

# ---- R4: the stream discipline ------------------------------------------
need("R4 the draw rides the module's LCG (Rng_Rand32, main/rng.c)",
     "1664525u + 1013904223u" in blood and
     "blood_rng(B) >> 17" in blood)

print("=" * 72)
if fails:
    print("FAIL: %d check(s) failed" % len(fails))
    sys.exit(1)
print("W187 POOL-REGROW RNG GATE: ALL PASS")
