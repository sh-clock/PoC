#!/usr/bin/env python3
"""W233 gate — the env_effects.c RESIDUE families (the W227/W233 six-family
split's PR-A half): the DEATH-BLOOD spray func_800622B8 (:1803-1859), the
ROOM-RESET clear func_8005E650 (:283-309, the game_boot.c:297 boot twin)
and the DEAD draw-offset prims func_8005E414 (:233-281) + the type-3 pool
draw deltas in func_80062708 (:1898-1910 var_s7 / the NPC free, :1912-1922
the shrink timer).

THE LAW (verbatim, live decomp — every constant re-parsed from
$SH1_DECOMP, never hardcoded from a report):
  * the death spray: extraBloodColor == 14 -> return; the color through
    func_8005F55C; the count D_800AE5CC[animStatus+1] -
    D_800AE5CC[animStatus]; per particle the slot claim, TWO raw
    Rng_Rand16 scatter draws (s3 = Rand16 % F0[s0*4] + F0[s0*4+1],
    s2 = Rand16 % F0[s0*4+2] + F0[s0*4+3], s0 = CC[anim]+i-1), the
    sin/cos scatter around chara->position, the surface test
    ABS_DIFF(floor, chara.vy) > Q12(0.15f) -> the freed slot, the
    survivors' radius D_800AE700[animStatus] + Rand16 % (>> 2), the
    sheet row Rng_GenerateUInt(4, 7), the npc idx, the age
    Rng_GenerateUInt(0, 8191).
  * the type-3 draw deltas: var_s7 = 0xC (the OT bucket bias) and the
    advance-head free when the owner's model reads Chara_None; the
    shrink-timer branch that consumes the spawn's bit-2 rows BEFORE any
    draw (the DRAWN rows are 0..3 — the decomp's own flow; the old
    session-spec's "rows 4..7 are drawn" reading was wrong, and the
    256-tall pool region is the spawn-addressed superset).
  * the room reset: EVERY slot's field_A = 0 (the UNFILTERED clear —
    the type-4 pools die too, unlike func_8005E70C's type set), every
    bloodSplat NO_VALUE, g_Particle_ActiveCount 0, D_800C4414 0, then
    the overlay's initWorldObjects.
  * the dead prims: ClearImage(&D_800AE5A8[2]) + two SetDrawArea + two
    SetDrawOffset prims at the OT slots ORDERING_TABLE_SIZE-1 and
    orgIdx, buffer 0 taking the [1] row — and ZERO callers in the whole
    decomp (the definition + the header decl only).

CHECKS
  A   the live tables == the port's tables (D_800AE5CC/F0/700 vs
      k_bloodDeath*), element for element
  B   the live law strings in func_800622B8/80062708/8005E650 + the
      port's own law forms (sh1_blood.c / sh1_water.c / sh1_main.c)
  C   the dead-code proof: func_8005E414 has exactly 2 decomp hits
      (def + decl), the port carries the tables + the transcribed law
      + ZERO dispatch
  D   the extractor: POOL_H 256, the regenerated header's pool rows ==
      the BLD.TIM decode (the verbatim rip check), the shrink-timer
      finding documented
  E   the fixed-seed RNG stream: the C harness's DEATH records == the
      independent python replication of the engine stream (Rand32 =
      seed*1664525 + 1013904223, Rand16 = Rand32 >> 17,
      Rng_GenerateUInt(lo,hi) = Rand16 % (hi-lo+1) + lo — rng.c/rng.h)
  F   the harness's module-law exit code (the count law, the break, the
      filtered-vs-unfiltered clears, the NPC free, the shrink law)
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    os.path.join(os.path.dirname(ROOT), "silent-hill-decomp"))
ENV_C = os.path.join(DECOMP, "src", "bodyprog", "gfx", "env_effects.c")
BOOT_C = os.path.join(DECOMP, "src", "bodyprog", "game_boot",
                      "game_boot.c")
BLOOD_C = os.path.join(ROOT, "src", "sh1_blood.c")
WATER_C = os.path.join(ROOT, "src", "sh1_water.c")
MAIN_C = os.path.join(ROOT, "src", "sh1_main.c")
ENVPORT_C = os.path.join(ROOT, "src", "sh1_env.c")
EXTRACT = os.path.join(ROOT, "tools", "extract_blood_tim.py")
BLD_H = os.path.join(ROOT, "src", "blood_bld_data.h")
BLD_TIM = os.path.join(ROOT, "input", "BLD.TIM")
SINE_H = os.path.join(ROOT, "src", "sh_sine_table.h")
HARNESS = os.path.join(HERE, "w233_envfx_residue_harness.c")

fails = []


def ok(msg):
    print("  PASS  " + msg)


def bad(msg):
    print("  FAIL  " + msg)
    fails.append(msg)


def need(cond, msg):
    if cond:
        ok(msg)
    else:
        bad(msg)


def read(p):
    with open(p, "r", errors="replace") as f:
        return f.read()


def body_of(text, name):
    """the function's DEFINITION body (the w181 gate's helper)."""
    m = re.search(r"\b(?:void|bool|s32|u32|int|q19_12)\s+%s\s*\(" %
                  re.escape(name), text)
    if not m:
        return None
    i = text.find("{", m.end())
    depth, j = 0, i
    while j < len(text):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
        j += 1
    return None


def c_int_array(text, name):
    """parse a C static array's integer elements (0x.. or decimal)."""
    m = re.search(r"\b%s\s*\[\s*\d*\s*\]\s*(?:=\s*)?\{" % re.escape(name),
                  text)
    if not m:
        return None
    end = text.find("};", m.end())
    if end < 0:
        return None
    body = text[m.end():end]
    return [int(t, 0) for t in re.findall(r"-?\b0[xX][0-9a-fA-F]+\b|-?\b\d+\b",
                                          body)]


def c_int_array2d(text, name):
    """parse a flat C 2-D array body's integer elements."""
    m = re.search(r"\b%s\s*\[\s*\d+\s*\]\s*\[\s*\d+\s*\]\s*=\s*\{" %
                  re.escape(name), text)
    if not m:
        return None
    end = text.find("};", m.end())
    if end < 0:
        return None
    body = text[m.end():end]
    return [int(t, 0) for t in re.findall(r"-?\b0[xX][0-9a-fA-F]+\b|-?\b\d+\b",
                                          body)]


def signed16(v):
    v &= 0xFFFF
    return v - 0x10000 if v >= 0x8000 else v


def q12_mult(a, b):
    """BLOOD_Q12_MULT: the 32-bit-truncating product, arithmetic >> 12."""
    prod = ((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF)) & 0xFFFFFFFF
    if prod >= 0x80000000:
        prod -= 0x100000000
    return prod >> 12


print("W233 envfx-residue gate (live decomp %s)" % DECOMP)
if not os.path.isdir(DECOMP):
    print("SKIP: no decomp at %s (set $SH1_DECOMP)" % DECOMP)
    sys.exit(0)

env = read(ENV_C)
boot = read(BOOT_C)
blood_c = read(BLOOD_C)
water_c = read(WATER_C)
main_c = read(MAIN_C)
envport = read(ENVPORT_C)
extract = read(EXTRACT)
bld_h = read(BLD_H)

# ---------------------------------------------------- A: the tables, 1:1
cc_decomp = c_int_array(env, "D_800AE5CC")
f0_decomp = c_int_array(env, "D_800AE5F0")
s7_decomp = c_int_array(env, "D_800AE700")
cc_port = c_int_array(blood_c, "k_bloodDeathCC")
f0_port = c_int_array(blood_c, "k_bloodDeathF0")
s7_port = c_int_array(blood_c, "k_bloodDeath700")
need(cc_decomp is not None and len(cc_decomp) == 18,
     "A1 the live D_800AE5CC[18] parsed (%d elems)" %
     (len(cc_decomp) if cc_decomp else -1))
need(f0_decomp is not None and len(f0_decomp) == 136,
     "A2 the live D_800AE5F0[136] parsed (%d elems)" %
     (len(f0_decomp) if f0_decomp else -1))
need(s7_decomp is not None and len(s7_decomp) == 16,
     "A3 the live D_800AE700[16] parsed (%d elems)" %
     (len(s7_decomp) if s7_decomp else -1))
need(cc_port == cc_decomp,
     "A4 the port's k_bloodDeathCC == the live table, element for element")
need(f0_port == f0_decomp,
     "A5 the port's k_bloodDeathF0 == the live table, element for element")
need(s7_port == s7_decomp,
     "A6 the port's k_bloodDeath700 == the live table, element for element")

# ------------------------------------------- B: the law strings, both sides
spray = body_of(env, "func_800622B8")
need(spray is not None, "B1 func_800622B8 body found (env_effects.c)")
if spray:
    need("config.extraBloodColor == 14" in spray,
         "B2 the extraBloodColor == 14 gate (:1812)")
    need("D_800AE5CC[animStatus + 1] - D_800AE5CC[animStatus]" in spray,
         "B3 the CC-delta count (:1820)")
    need(re.search(r"Rng_Rand16\(\) % D_800AE5F0\[temp_s0 \* 4\]", spray)
         is not None,
         "B4 the raw Rand16 scatter draws (:1831-1832)")
    need("ABS_DIFF(surface.floorHeight, chara->position.vy) > Q12(0.15f)"
         in spray,
         "B5 the ABS_DIFF Q12(0.15) surface test (:1846)")
    need("Rng_GenerateUInt(4, 7)" in spray,
         "B6 the sheet row Rng(4,7) — bit 2 = the shrink timer (:1852)")
    need("Rng_GenerateUInt(0, 8191)" in spray,
         "B7 the age Rng(0,8191) (:1854)")
    need("Math_Sin(chara->rotation.vy)" in spray and
         "Math_Cos(chara->rotation.vy)" in spray,
         "B8 the sin/cos scatter (:1834/:1838)")
need("blood_rand16(B) % (int)k_bloodDeathF0[f0]" in blood_c and
     "blood_gen(B, 4, 7)" in blood_c and "blood_gen(B, 0, 8191)" in blood_c,
     "B9 the port's deathspray carries the same draw forms (sh1_blood.c)")
need("BLOOD_ABS(floorHeight - cy) > BLOOD_Q12F(0.15f)" in blood_c,
     "B10 the port's ABS_DIFF surface test stand-in")

pool = body_of(env, "func_80062708")
need(pool is not None, "B11 func_80062708 body found")
if pool:
    need("var_s7 = 0xC" in pool,
         "B12 the type-3 var_s7 = 0xC OT bias (:1900)")
    need("var_s7 = 0x100" in pool,
         "B13 the type-4 var_s7 = 0x100 OT bias")
    need("model.charaId == Chara_None" in pool and
         "field_A             = 0" in pool.replace("\n", " ") or
         re.search(r"Chara_None[\s\S]{0,200}field_A = 0", pool) is not None,
         "B14 the type-3 advance-head NPC free (:1898-1910)")
    need("field_B & (1 << 2)" in pool and "field_B         -= 4" in
         pool.replace("\n", " "),
         "B15 the shrink-timer branch — bit 2 of the spawn's Rng(4,7) "
         "rows is consumed BEFORE any draw (:1912-1922)")
    need(re.search(r"field_210 = \(g_MapOverlayHdr\.particleBuffer\[idx\]"
                   r"\.field_B << 13\) \+ 224", pool) is not None,
         "B16 the RAW field_B sheet row (field_210 << 13 = v*256, "
         ":1995) — NOT field_B & 3")
need("(p->type == 3 ? 0xC : 0x100)" in water_c,
     "B17 the port's collect bucket carries var_s7 (sh1_water.c)")
need(re.search(r"int sheetRow = p->flags;", water_c) is not None,
     "B18 the port's collect reads the RAW field_B sheet row")
need("shrink-timer flag" in water_c,
     "B19 the collect documents the shrink-consumes-rows-4..7 finding")

reset = body_of(env, "func_8005E650")
need(reset is not None, "B20 func_8005E650 body found")
if reset:
    need(re.search(r"particleBuffer\[i\]\.field_A = 0;", reset) is not
         None and "switch" not in reset,
         "B21 the UNFILTERED slot clear (no type switch, :289-296)")
    need("bloodSplats[i].field_0 = NO_VALUE" in reset,
         "B22 the bloodSplat NO_VALUE clear (:297-302)")
    need("g_Particle_ActiveCount = 0" in reset and "D_800C4414 = 0"
         in reset,
         "B23 the activeCount + D_800C4414 resets (:303-304)")
    need("initWorldObjects()" in reset,
         "B24 the initWorldObjects tail (:306-308)")
need("func_8005E650(mapOvlId);" in boot,
     "B25 the game_boot.c:297 boot caller (GameBoot_InGameInit)")
need("sh1_blood_boot_reset" in blood_c and
     re.search(r"for \(i = 0; i < BLOOD_COUNT_MAX; i\+\+\) \{\s*"
               r"B->p\[i\]\.type = 0;", blood_c) is not None,
     "B26 the port's boot_reset frees EVERY slot (the unfiltered law)")
need(re.search(r"blood_init\(&A\.blood\);[\s\S]{0,700}"
               r"sh1_blood_boot_reset\(&A\.blood\);", main_c) is not None,
     "B27 the boot wiring: sh1_blood_boot_reset after blood_init "
     "(sh1_main.c, the engine's own boot order)")

# ------------------------------------------------ C: the dead-code proof
hits = [m.start() for m in re.finditer(r"\bfunc_8005E414\b",
                                       env)]
decl = os.path.join(DECOMP, "include", "bodyprog", "gfx", "env_effects.h")
decl_hits = len(re.findall(r"\bfunc_8005E414\b", read(decl)))
total = 0
for dirpath, _dirs, files in os.walk(os.path.join(DECOMP, "src")):
    for fn in files:
        with open(os.path.join(dirpath, fn), "r", errors="replace") as f:
            total += len(re.findall(r"\bfunc_8005E414\b", f.read()))
need(len(hits) == 1 and decl_hits == 1 and total == 1,
     "C1 func_8005E414 has ZERO callers in the decomp (1 definition in "
     "src + 1 header decl, %d src hits + %d decl)" % (total, decl_hits))
area = c_int_array2d(envport, "k_envDrawArea")
off = c_int_array2d(envport, "k_envDrawOffset")
need(area == [0, 32, 320, 224, 0, 256, 320, 224, 320, 256, 320, 224],
     "C2 the port's D_800AE5A8 tables (NTSC: SCREEN_FRAMEBUFFER_Y_"
     "INTERLACED 32, 224, 320 — screen/data.h:10-24)")
need(off == [160, 144, 160, 368, 480, 368],
     "C3 the port's D_800AE5C0 NTSC offsets")
need("sh1_env_draw_offset_prims" in envport and
     "ZERO callers" in envport,
     "C4 the transcribed law + the dead-code note (sh1_env.c)")
port_calls = 0
for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "src")):
    for fn in files:
        if fn.endswith(".c"):
            with open(os.path.join(dirpath, fn), "r",
                      errors="replace") as f:
                port_calls += len(re.findall(
                    r"sh1_env_draw_offset_prims\s*\(", f.read()))
need(port_calls == 1,
     "C5 the port wires NO dispatch (1 hit = the definition itself, "
     "%d)" % port_calls)

# ---------------------------------------- D: the extractor + the regen
need(re.search(r"POOL_U,\s*POOL_W,\s*POOL_H = 224, 32, 256", extract)
     is not None,
     "D1 the extractor's POOL_H 256 (the spawn-addressed superset)")
need(re.search(r"#define BLOOD_TIM_POOL_H\s+256", bld_h) is not None and
     re.search(r"g_bloodPoolIdx\[256\]\[32\]", bld_h) is not None,
     "D2 the regenerated header's pool region 256x32")
need("shrink" in extract and "2.5 s shrink-timer" in extract,
     "D3 the extractor documents the shrink-timer finding (the rows "
     "4..7 are addressed but never drawn)")


def parse_bld(path):
    """the extractor's own TIM decode (parse_tim, 4bpp + the 16x16 clut)."""
    import struct
    data = open(path, "rb").read()
    magic, flag = struct.unpack_from("<II", data, 0)
    assert magic == 0x10 and (flag & 3) == 0 and (flag & 8)
    off = 8
    (blen, _cx, _cy, cw, ch) = struct.unpack_from("<IHHHH", data, off)
    off = 8 + blen
    (_blen2, _px, _py, pw, ph) = struct.unpack_from("<IHHHH", data, off)
    pix_off = off + 12
    pixels = []
    for y in range(ph):
        words = struct.unpack_from("<%dH" % pw, data, pix_off + y * pw * 2)
        row = []
        for w in words:
            row += [w & 0xF, (w >> 4) & 0xF, (w >> 8) & 0xF, (w >> 12) & 0xF]
        pixels.append(row)
    return pixels


def pool_row_from_header(h, v):
    """the header's g_bloodPoolIdx row v (the 32 nibbles)."""
    m = re.search(r"g_bloodPoolIdx\[256\]\[32\] = \{", h)
    end = h.find("};", m.end())
    body = h[m.end():end]
    rows = re.findall(r"\{([0-9,]+)\},", body)
    return [int(t) for t in rows[v].split(",")]


if os.path.exists(BLD_TIM):
    pixels = parse_bld(BLD_TIM)
    mism = 0
    for v in list(range(0, 256, 16)) + list(range(128, 160)):
        want = [pixels[v][224 + u] for u in range(32)]
        if pool_row_from_header(bld_h, v) != want:
            mism += 1
    need(mism == 0,
         "D4 the header's pool rows == the BLD.TIM decode (17 rows "
         "spot-checked, rows 128..159 whole — the muzzle twin region)")
else:
    bad("D4 input/BLD.TIM missing — cannot verify the header rows")

# --------------------------- E: the fixed-seed stream (the C vs python law)
print("  ....  building the module harness")
hbin = "/tmp/w233_envfx_residue"
build = subprocess.run(
    ["cc", "-O2", "-std=c99", "-Isrc", "-o", hbin, HARNESS, "-lm"],
    cwd=ROOT, capture_output=True, text=True)
need(build.returncode == 0,
     "E1 the harness builds (cc -Isrc %s -lm)" %
     os.path.basename(HARNESS))
if build.returncode != 0:
    print(build.stderr[:2000])
else:
    run = subprocess.run([hbin], capture_output=True, text=True, cwd=ROOT)
    need(run.returncode == 0,
         "E2 the harness's module-law checks ALL PASS (exit 0)")
    death = {}
    for line in run.stdout.splitlines():
        if line.startswith("DEATH "):
            f = line.split()
            death[int(f[1])] = [int(x) for x in f[2:]]
    need(len(death) == 2,
         "E3 the stream record: 2 DEATH rows (animStatus 5's CC delta)")

    # the independent python replication of the engine stream (rng.c)
    class Rng:
        def __init__(self, seed):
            self.seed = seed & 0xFFFFFFFF

        def rng(self):
            self.seed = (self.seed * 1664525 + 1013904223) & 0xFFFFFFFF
            return self.seed

        def rand16(self):
            return self.rng() >> 17

        def gen(self, lo, hi):
            n = (hi - lo) + 1
            return self.rand16() % n + lo

    sine = c_int_array(read(SINE_H), "kSineTable")
    need(sine is not None and len(sine) == 5120,
         "E4 the verbatim sine LUT parsed (5120 entries)")

    def deathspray(seed, cx, cy, cz, rot_y, anim, color, npc):
        r = Rng(seed)
        out = []
        n = cc_decomp[anim + 1] - cc_decomp[anim]
        sin_r = sine[rot_y & 0xFFF]
        cos_r = sine[(rot_y & 0xFFF) + 0x400]
        while n > 0:
            s0 = cc_decomp[anim] + n - 1
            s3 = r.rand16() % signed16(f0_decomp[s0 * 4]) + \
                signed16(f0_decomp[s0 * 4 + 1])
            s2 = r.rand16() % signed16(f0_decomp[s0 * 4 + 2]) + \
                signed16(f0_decomp[s0 * 4 + 3])
            x = cx + q12_mult(s3, sin_r) - q12_mult(s2, cos_r)
            z = cz + q12_mult(s3, cos_r) + q12_mult(s2, sin_r)
            # the flat-floor stand-in: floor == cy -> ABS_DIFF 0 <= 614,
            # every slot survives (the else branch's draws follow)
            radius = s7_decomp[anim] + \
                (r.rand16() % (s7_decomp[anim] >> 2))
            flags = r.gen(4, 7)
            age = r.gen(0, 8191)
            out.append([x, cy, z, radius & 0xFFFF, color, flags, age, npc])
            n -= 1
        return out

    want = deathspray(1, 40960, 0, -12288, 1536, 5, 0, 4)
    got = [death[k] for k in sorted(death)]
    need(got == want,
         "E5 the C module's stream == the independent python "
         "replication (all 8 fields x 2 slots): C=%r py=%r" % (got, want))

print()
if fails:
    print("W233 ENVFX RESIDUE GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W233 ENVFX RESIDUE GATE: ALL PASS")
