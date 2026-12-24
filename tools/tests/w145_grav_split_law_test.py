#!/usr/bin/env python3
"""w145_grav_split_law_test.py — W145: the LIVE g_GravitySpeed stall-split
law on the fallOnce (driver 18) and stoneChoreo (driver 10) ticks.

THE ENGINE LAW (read LIVE from the decomp by this gate, never hardcoded):
g_GravitySpeed is NOT a constant — it is recomputed EVERY frame from this
frame's vCount (src/bodyprog/sys/game_main.c):

    vCount        = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN);   // :287
    g_GravitySpeed = Q12_MULT(vCount, H_BLANKS_GRAVITY_SCALE);     // :294

with H_BLANKS_PER_FRAME_MIN = H_BLANKS_PER_SECOND / TICKS_PER_SECOND_MIN
(= 1052) and H_BLANKS_GRAVITY_SCALE = Q12(9.8f * H_BLANKS_TO_SEC_...) =
10419 (game_main.c:129-136). So the nominal 30Hz tick (vCount 526) runs
gravity Q12_MULT(526,10419) = 1337 while the V_BLANKS_MAX stall frame
(vCount 1052) runs Q12_MULT(1052,10419) = 2675. The consumers take it
LIVE per frame:

    map4 fence (fallOnce):  map4_s03.c:1701  var = ratan2(Q12_ANGLE(360.0f),
                                  FP_FROM(g_GravitySpeed * Math_Cos(...), Q12_SHIFT));
                            map4_s03.c:1706  D_800E05AE = MIN(Q12(15.0f),
                                  (D_800E05AE + g_GravitySpeed) + (g_GravitySpeed >> 4));
    map7 stone (stoneChoreo): map7_s01_2.c:1507 D_800E168E += g_GravitySpeed >> 1;
                              map7_s01_2.c:1539 D_800E168E += g_GravitySpeed;

THE BUG THIS GATES (W145, pre-fix — the CONTROL): the PoC pinned 1337 at
all 4 sites (the ratan2 gx product, the fallVel g+(g>>4) bump, the stone
g>>1 and g bumps), so on the stall frame the fence/stone ran at HALF the
engine's rate. The port's own waterfall already carries the correct law
in the SAME file (src/sh1_tvnoise.c:464-474, the W117 fix):
`int wfGrav = (dtRaw > 204) ? 2675 : 1337;` — dtRaw 136 (vCount 526)
=> 1337, dtRaw 273 (vCount 1052) => 2675.

THE GATE asserts, against the LIVE decomp + the PoC source:
  1. game_main.c: the :287 vCount MIN, the :294 g_GravitySpeed
     assignment, and the 1052/10419 macros — then computes the two
     Q12 products itself (1337 / 2675) from those decomp numbers;
  2. the 4 live consumers (map4_s03.c:1701/:1706,
     map7_s01_2.c:1507/:1539) read g_GravitySpeed directly;
  3. the PoC's 4 sites take the same per-frame split via the locals
     fallGrav / stoneGrav — `int fallGrav = (dtRaw > 204) ? 2675 : 1337;`
     (the gx product + the g+(g>>4) bump), `int stoneGrav = ...` (the
     g>>1 and g bumps). CONTROL: pristine main pins literal 1337 at all
     4 sites and FAILS every split assertion here;
  4. the waterfall's own split (the in-file precedent) still stands.

usage: python3 tools/tests/w145_grav_split_law_test.py
env:  SH1_DECOMP (default /home/z/my-project/silent-hill-decomp)
Exit 0 PASS / 1 FAIL.
"""
import os
import re
import sys

POC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def find_decomp():
    cands = [os.environ.get("SH1_DECOMP", ""),
             "/home/z/my-project/silent-hill-decomp",
             os.path.join(os.path.dirname(POC), "silent-hill-decomp"),
             "/home/z/my-project/repos/silent-hill-decomp"]
    for c in cands:
        if c and os.path.isfile(os.path.join(
                c, "src/bodyprog/sys/game_main.c")):
            return c
    print("FAIL: silent-hill-decomp not found (set SH1_DECOMP)")
    sys.exit(2)


DEC = find_decomp()


def read(p):
    return open(p, encoding="utf-8", errors="replace").read()


def line(src, n):
    return src.splitlines()[n - 1].strip()


dec_gm = read(os.path.join(DEC, "src/bodyprog/sys/game_main.c"))
dec_m4 = read(os.path.join(DEC, "src/maps/map4_s03/map4_s03.c"))
dec_m7 = read(os.path.join(DEC, "src/maps/map7_s01/map7_s01_2.c"))
poc_tv = read(os.path.join(POC, "src/sh1_tvnoise.c"))

fails = []


def check(label, ok, note=""):
    print(("  ok   " if ok else "  FAIL ") + label +
          ((" — " + note) if note else ""))
    if not ok:
        fails.append(label)


# ------------------- 1. the decomp clock law, LIVE -----------------------
check("game_main.c:287 vCount = MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN)",
      "MIN(GsGetVcount(), H_BLANKS_PER_FRAME_MIN)" in line(dec_gm, 287),
      line(dec_gm, 287))
check("game_main.c:294 g_GravitySpeed = Q12_MULT(vCount, H_BLANKS_GRAVITY_SCALE)",
      "g_GravitySpeed" in line(dec_gm, 294)
      and "Q12_MULT(vCount, H_BLANKS_GRAVITY_SCALE)" in line(dec_gm, 294),
      line(dec_gm, 294))
m_min = re.search(r"#define H_BLANKS_PER_FRAME_MIN\s+\(H_BLANKS_PER_SECOND"
                  r"\s*/\s*TICKS_PER_SECOND_MIN\)\s+//\s*(\d+)", dec_gm)
m_grav = re.search(r"#define H_BLANKS_GRAVITY_SCALE\s+Q12\(9\.8f \* "
                   r"H_BLANKS_TO_SEC_CONVERSION_FACTOR\)\s+//\s*(\d+)",
                   dec_gm)
check("game_main.c macros: H_BLANKS_PER_FRAME_MIN=1052 / "
      "H_BLANKS_GRAVITY_SCALE=10419",
      bool(m_min) and m_min.group(1) == "1052"
      and bool(m_grav) and m_grav.group(1) == "10419")
vcap = int(m_min.group(1)) if m_min else 0
gscale = int(m_grav.group(1)) if m_grav else 0
q12 = lambda a, b: (a * b) >> 12          # Q12_MULT (floor), engine macros.h
g30, gstall = q12(vcap // 2, gscale), q12(vcap, gscale)
check("the derived law: Q12_MULT(526,10419)=%d (the 30Hz tick) / "
      "Q12_MULT(1052,10419)=%d (the stall frame)" % (g30, gstall),
      g30 == 1337 and gstall == 2675)

# ------------------- 2. the 4 live consumers -----------------------------
check("map4_s03.c:1701 the fence torque takes g_GravitySpeed LIVE "
      "(ratan2(..., FP_FROM(g_GravitySpeed * Math_Cos(...))))",
      "g_GravitySpeed" in line(dec_m4, 1701) and "ratan2" in line(dec_m4, 1701),
      line(dec_m4, 1701))
check("map4_s03.c:1706 D_800E05AE = MIN(Q12(15.0f), (D_800E05AE + "
      "g_GravitySpeed) + (g_GravitySpeed >> 4))",
      "MIN(Q12(15.0f), (D_800E05AE + g_GravitySpeed) + "
      "(g_GravitySpeed >> 4))" in line(dec_m4, 1706),
      line(dec_m4, 1706))
check("map7_s01_2.c:1507 D_800E168E += g_GravitySpeed >> 1",
      re.fullmatch(r"D_800E168E\s*\+=\s*g_GravitySpeed\s*>>\s*1;",
                   line(dec_m7, 1507)) is not None,
      line(dec_m7, 1507))
check("map7_s01_2.c:1539 D_800E168E += g_GravitySpeed",
      re.fullmatch(r"D_800E168E\s*\+=\s*g_GravitySpeed;",
                   line(dec_m7, 1539)) is not None,
      line(dec_m7, 1539))

# ------------------- 3. the PoC's 4 sites (the W145 fix) ------------------
# CONTROL: pristine main pins the literal 1337 at all 4 sites
# (`int gx = ...1337 * cosV...`, `a->fallVel += 1337 + (1337 >> 4);`,
# `a->stoneVel += 1337 >> 1;`, `a->stoneVel += 1337;`) — every assertion
# in this section FAILs there (the stall frame runs at half the law).
check("case 18 takes the per-frame split: "
      "`int fallGrav = (dtRaw > 204) ? 2675 : 1337;`",
      re.search(r"int fallGrav = \(dtRaw > 204\) \? 2675 : 1337;",
                poc_tv) is not None)
check("case 18 gx: the ratan2 product uses fallGrav "
      "(`((int64_t)fallGrav * cosV) >> 12`)",
      re.search(r"int gx = \(int\)\(\(\(int64_t\)fallGrav \* cosV\) >> 12\);",
                poc_tv) is not None)
check("case 18 fallVel: `a->fallVel += fallGrav + (fallGrav >> 4);`",
      re.search(r"a->fallVel \+= fallGrav \+ \(fallGrav >> 4\);",
                poc_tv) is not None)
check("case 10 takes the per-frame split: "
      "`int stoneGrav = (dtRaw > 204) ? 2675 : 1337;`",
      re.search(r"int stoneGrav = \(dtRaw > 204\) \? 2675 : 1337;",
                poc_tv) is not None)
check("case 10 rise: `a->stoneVel += stoneGrav >> 1;` "
      "(g_GravitySpeed >> 1, map7_s01_2.c:1507)",
      re.search(r"a->stoneVel \+= stoneGrav >> 1;", poc_tv) is not None)
check("case 10 tumble: `a->stoneVel += stoneGrav;` "
      "(g_GravitySpeed, map7_s01_2.c:1539)",
      re.search(r"a->stoneVel \+= stoneGrav;", poc_tv) is not None)
stray = [i + 1 for i, ln in enumerate(poc_tv.splitlines())
         if re.search(r"(int64_t\)1337|1337 \+ \(1337|1337 >> 1;|\+= 1337;)",
                      ln)]
check("no pinned-1337 gravity site remains in the two drivers "
      "(case 9's discrete 30Hz step grid stays (526*10419)>>12 — "
      "the C2 audit's reasoned exclusion)",
      not stray, "stray pinned lines: %s" % stray)

# ------------------- 4. the in-file precedent -----------------------------
check("the waterfall's own split still stands "
      "(sh1_tvnoise.c:474 `int wfGrav = (dtRaw > 204) ? 2675 : 1337;`)",
      re.search(r"int wfGrav = \(dtRaw > 204\) \? 2675 : 1337;",
                poc_tv) is not None)

print("w145_grav_split_law_test: %s" %
      ("ALL PASS" if not fails else "%d FAIL" % len(fails)))
sys.exit(1 if fails else 0)
