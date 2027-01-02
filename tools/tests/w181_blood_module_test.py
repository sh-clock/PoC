#!/usr/bin/env python3
"""W181 gate — the env_effects.c BLOOD family (the splash func_8005F6B0 /
the pool func_800625F4 / the drawers func_80060044/func_800611C0/
func_80062708) and the corpus's four cutscene driver sites must be
extracted, compiled, embedded and consumed by the walk.

THE LAW (verbatim, live decomp — every constant re-read from
$SH1_DECOMP, never hardcoded from a report):
  * the SPLASH func_8005F6B0 (env_effects.c:782-1089): the size-1..9
    burst table (var_s5 spray quads / count floor splats / unkCount size
    class), the D_800C42E8[24] emitter claim for arg2 != 8, the spray
    spawn at pos ± Rng(-255,256) (size 9: the exact pos), the age
    rng(0,255), the depth bias 32 (Floatstinger 96, size 9 -> 33), the
    floor-splat half (pos ± Rng(-1023,1024)x / (-2047,2048)y, the
    stainable-or-below test), and the drawers' tpage/clut law.
  * the POOL func_800625F4 (env_effects.c:1861-1882): ParticleType_4,
    the radius through field_C.s_0.field_2, the color through
    func_8005F55C, field_B = Rng(0,3), age = arg3 * Q12(5.0f).
  * the CLEAR func_8005E70C (env_effects.c:311-344): the types
    {1,2,3,15,16,17,20,21,22} -> free + every bloodSplats -> NO_VALUE.
  * the SPRAY draw func_80060044: age += g_DeltaTime (x4 if
    extraBloodColor == 14, x2 if field_3 == 33), the death at age >=
    5233, u = ((field_0&7)+2)<<5, v = MIN(age/327, 7)<<5, the FOUR
    stacked lit quads ([0]/[3] tpage 0x2B=43 ABR-1, [1]/[2] tpage
    0x4B=75 ABR-2), clut (color << 6) | 0x13.
  * the POOL draw func_80062708: the 5x5 world lattice, the 4x4 = 16
    FT4 quads (corners idx, idx+1, idx+5, idx+6 of the lattice), u =
    224 + j*8, v = field_B*32 + i*8, the THREE lit quads with [0]/[2]
    clut 147 = (304,2) tpage 43 and [1] clut (color << 6) | 0x13
    tpage 0x4B, the (SZ + var_s7) >> 3 bucket.
  * the four driver sites: AMUSE1 case 2 (map6_s04_2.c:2493 — the
    helper func_800E73B4 re-fired EVERY tick, the window
    Q12(6.0f) < t < Q12(8.0f), the pos = Harry's right-hand bone +
    SVECTOR(10,-17,30) Q8, USA (..., 9, 15)); LAST3 case 49
    (map7_s03_3.c:6457-6470 — the accumulator re-fire, pos = NPC0 +
    Q12(0.2f, -0.9f, 0.2f), (..., 8, 1)) + the case-50 clear (:6487);
    HP1F03 case 0 x3 (map3_s00_2.c:163-165); POOL1 case 21
    (map5_s02_2.c:650) + the case-46 FILTERED type-1 clear (:789-793).

THE DEFECT THIS GATE PINS: the port had NO blood family at all — the
four corpus sites showed nothing ("Missing blood, glass and fire visual
effects", the CS-P audit's S6). The POOL1 case-45 twin is the SKIP-TAIL
form of the case-21 pool (the only route to case 43+ is the fn's own
pre-switch skip gate — Pad_ButtonClickedBind(skip) while the step is
3..40 -> SysWork_StateStepSet(0, 43), map5_s02_2.c:504-507, jumped
BEFORE case 21's D_800D94F4 = 2 write so case 44's !D_800D94F4 sets 1
and the case-45 == 1 guard PASSES on every route that reaches it) —
carried as a plain row (same args); the linear no-skip walk ends at
case 42's SysWork_StateStepReset -> the default END, so the skip-tail
rows (45/46) never fire in the linear playback.

CHECKS
  A  the live decomp law: the size table, the constants (5233, the
     bias 32/33, the tpage/clut words, the 16-quad lattice geometry)
     re-parsed from env_effects.c and matched against the port's
     src/sh1_blood.c / src/blood_bld_data.h / the sh1_water.c collect
  B  the extractor rows: tools/driver_semantics.json's bloodSplashes /
     bloodPools / bloodClears == the four sites' live-parsed constants
     (incl. the Q12 scalings), and the case-45 dead branch absent
  C  the compiled tables: k_semCBlood* == the JSON rows
  D  the embed + the walk: glb_dms_embed.py emits the families, and
     sh1_dms.c carries the row structs, the one-shot group, the per-tick
     window/interval re-fire, and the emitter-follow hand
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DECOMP = os.environ.get(
    "SH1_DECOMP",
    os.path.join(os.path.dirname(ROOT), "silent-hill-decomp"))
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")
BLOOD_C = os.path.join(ROOT, "src", "sh1_blood.c")
WATER_C = os.path.join(ROOT, "src", "sh1_water.c")
BLD_H = os.path.join(ROOT, "src", "blood_bld_data.h")
DMS_C = os.path.join(ROOT, "src", "sh1_dms.c")
EMBED = os.path.join(ROOT, "tools", "glb_dms_embed.py")
ENV_C = os.path.join(DECOMP, "src", "bodyprog", "gfx", "env_effects.c")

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
    """the function's DEFINITION body: from `void name(...)` (any
    return type) to the balanced close — a bare name match would find
    the dispatch's CALL sites first (func_80062708(&poly, i) at
    env_effects.c:578 precedes the definition at :1884)"""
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


print("W181 blood-module gate (live decomp %s)" % DECOMP)
if not os.path.isdir(DECOMP):
    print("SKIP: no decomp at %s (set $SH1_DECOMP)" % DECOMP)
    sys.exit(0)

env = read(ENV_C)
sem = json.load(open(SEM))
tab = read(TAB)
blood_c = read(BLOOD_C)
water_c = read(WATER_C)
bld_h = read(BLD_H)
dms_c = read(DMS_C)
embed = read(EMBED)

# ---------------------------------------------------------------- A: the law
splash = body_of(env, "func_8005F6B0")
need(splash is not None, "A1 func_8005F6B0 body found (env_effects.c)")
# the size table, LIVE-parsed
size_tab = {}
for m in re.finditer(
        r"case (\d+):\s*var_s5 = ([^;]+);\s*count = ([^;]+);\s*"
        r"unkCount = ([^;]+);", splash):
    size_tab[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip(),
                                 m.group(4).strip())
need(size_tab.get(8) == ("3", "0", "16"),
     "A2 the size-8 row (3 spray quads / 0 floor splats / class 16) — "
     "live: %r" % (size_tab.get(8),))
need(size_tab.get(9) == ("1", "0", "16"),
     "A3 the size-9 row (1 / 0 / 16) — live: %r" % (size_tab.get(9),))
need(size_tab.get(3) == ("3", "Rng_GenerateUInt(1, 2)", "18"),
     "A4 the size-3 row (3 / rng(1,2) / 18) — live: %r" % (size_tab.get(3),))
# the constants
need(">= 5233" in env, "A5 the spray's age death 5233 (env_effects.c)")
need("field_C.s_1.field_3 = 33" in splash and
     "field_C.s_1.field_3 = 96" in splash and
     "field_C.s_1.field_3 = 32" in splash,
     "A6 the depth-bias law 32 (Floatstinger 96, size 9 -> 33)")
# the emitter claim law
need(re.search(r"if \(arg2 != 8\)", splash) is not None,
     "A7 the D_800C42E8[24] emitter claim (arg2 != 8)")
# the Q12 spray-position scatter
need("Rng_AddGeneratedUInt(pos->vx, -255, 256)" in splash,
     "A8 the spray scatter Rng(-255, 256) (the exact pos at size 9)")

# the spray draw's tpage/clut + cell law
spray_draw = body_of(env, "func_80060044")
need(spray_draw is not None, "A9 func_80060044 body found")
need("+ 0x4B0000 +" in spray_draw or "+ 0x4B0000 +" in env,
     "A10 the spray's tpage 0x4B (75) ABR-2 pass")
need("0x2B0000 +" in spray_draw,
     "A11 the spray's tpage 0x2B (43) ABR-1 pass")
need("(g_MapOverlayHdr.particleBuffer[idx].field_C.s_1.field_2 << 6)"
     " | 0x13" in spray_draw.replace("\n", " ").replace("  ", " ") or
     re.search(r"field_2 << 6\)\s*\|\s*0x13", spray_draw) is not None,
     "A12 the spray's clut (color << 6) | 0x13 — VRAM (304, color)")
need(re.search(r"field_150 = \(\(g_MapOverlayHdr\.particleBuffer\[idx\]"
               r"\.field_C\.s_1\.field_0 & 0x7\) \+ 2\)", spray_draw)
     is not None,
     "A13 the spray's u cell (field_0 & 7) + 2")
need("CLAMP_LOW_THEN_MIN((ptr->field_148 / 327), 0, 7)" in spray_draw,
     "A14 the spray's v cell MIN(age/327, 7)")

# the pool draw's 16-quad lattice geometry
pool_draw = body_of(env, "func_80062708")
need(pool_draw is not None, "A15 func_80062708 body found")
need(re.search(r"for \(i = 0; i < 5; i\+\+\)", pool_draw) is not None,
     "A16 the pool's 5x5 world lattice (i loop 0..4)")
need(re.search(r"for \(j = 0; j < 5; j\+\+\)", pool_draw) is not None,
     "A17 the pool's 5x5 world lattice (j loop 0..4)")
need(re.search(r"temp_a1_3 = \(\(i \* 4\) \+ i\) \+ j", pool_draw)
     is not None,
     "A18 the pool's quad-corner law idx = i*5+j (the 5-wide lattice)")
need(re.search(r"for \(i = 0; i < 4; i\+\+\)", pool_draw) and
     re.search(r"for \(j = 0; j < 4; j\+\+\)", pool_draw),
     "A19 the pool's 4x4 = 16 FT4 quads")
need(re.search(r"temp_s2\s*=\s*\(j \* 8\) \+ \(i << 11\) "
               r"\+ ptr->field_210", pool_draw) is not None and
     re.search(r"ptr->field_210\s*=\s*\(g_MapOverlayHdr\."
               r"particleBuffer\[idx\]\.field_B << 13\)\s*\+\s*224",
               pool_draw) is not None,
     "A20 the pool's u = 224 + j*8, v = field_B*32 + i*8 (the packed "
     "u/v word, LIVE)")
need(re.search(r"\(\*poly\)\[0\]\.clut = \(\*poly\)\[2\]\.clut = 147;",
               pool_draw) is not None,
     "A21 the pool's lit [0]/[2] clut 147 = (304, 2)")
need("temp_s2 + 0x4B0007" in pool_draw,
     "A22 the pool's [1] tpage 0x4B (75) ABR-2 pass, u+7")
need("(*poly)[0].tpage = 43" in pool_draw,
     "A23 the pool's [0] tpage 43 (the same BLD page 11)")

# the pool spawn
pool = body_of(env, "func_800625F4")
need(pool is not None and "arg3 * Q12(5.0f)" in pool,
     "A24 the pool's age = arg3 * Q12(5.0f) (func_800625F4)")
need(pool is not None and
     re.search(r"Particle_FreeSlotGet\(ParticleType_4\)", pool)
     is not None and
     re.search(r"field_B\s*=\s*Rng_GenerateUInt\(0, 3\)", pool)
     is not None,
     "A25 the pool's ParticleType_4 + field_B = Rng(0,3)")

# the clear
clear = body_of(env, "func_8005E70C")
need(clear is not None and "case 1:" in clear and "case 22:" in clear and
     "bloodSplats[i].field_0 = NO_VALUE" in clear,
     "A26 the clear's type set {1,2,3,15,16,17,20,21,22} + the splats")

# ------------------------------------------------- A2: the port's constants
need("BLOOD_SPRAY_DEATH    5233" in blood_c or
     "BLOOD_SPRAY_DEATH 5233" in blood_c or
     re.search(r"#define BLOOD_SPRAY_DEATH\s+5233", blood_c) is not None,
     "A27 the port's spray death == the engine's 5233")
need(re.search(r"#define BLOOD_COUNT_MAX\s+300", blood_c) and
     re.search(r"#define BLOOD_SPLAT_COUNT\s+150", blood_c) and
     re.search(r"#define BLOOD_EMITTERS\s+24", blood_c),
     "A28 the port's buffer sizes 300/150/24 (the corpus maxima)")
need(re.search(r"p->c\[3\] = 33;", blood_c) and
     re.search(r"p->c\[3\] = 96;", blood_c) and
     re.search(r"p->c\[3\] = 32;", blood_c),
     "A29 the port's depth-bias law 32/96/33")
# the port's size table vs the live one
port_tab = {}
for m in re.finditer(
        r"case (\d+):\s*var_s5 = ([^;]+); count = ([^;]+);"
        r"\s*unkCount = ([^;]+);", blood_c):
    port_tab[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip(),
                                 m.group(4).strip())
for sz, live in size_tab.items():
    live_port = tuple(x.replace("blood_gen(B, ", "Rng_GenerateUInt(")
                       .replace(")", ")") for x in live)
    pv = port_tab.get(sz)
    pv2 = (pv[0], pv[1].replace("blood_gen(B, ", "Rng_GenerateUInt(")
            if pv else None, pv[2] if pv else None) if pv else None
    if pv is None:
        continue   # the engine's `case 0: default:` form only
    same = (pv[0] == live[0] and
            pv[1].replace("blood_gen(B, ", "Rng_GenerateUInt(") == live[1]
            and pv[2] == live[2])
    if sz in (1, 2, 8, 9):
        need(same, "A30 the port's size-%d burst row == the engine's "
             "(port %r vs live %r)" % (sz, pv, live))
# the port's 16-quad lattice + the clut-147 passes in the collect
need(re.search(r"for \(int ii = 0; ii < 5; ii\+\+\)", water_c) and
     re.search(r"for \(int jj = 0; jj < 5; jj\+\+\)", water_c) and
     re.search(r"for \(int ii = 0; ii < 4 && nPost < nPostCap; ii\+\+\)",
               water_c) and
     re.search(r"for \(int jj = 0; jj < 4 && nPost < nPostCap; jj\+\+\)",
               water_c),
     "A31 the port's collect carries the 5x5 lattice + the 16 quads")
need(re.search(r"\{ 1, 2, 0 \}, \{ 2, p?color, 1 \}, \{ 2, 2, 0 \}",
               water_c) is not None,
     "A32 the port's pool lit passes [0]/[2] ABR-1 clut row 2 "
     "(= (304,2) = clut 147) + [1] ABR-2 clut color")
# W233 (family 3): the OT bucket's var_s7 is TYPE-DEPENDENT — 0x100 for
# the type-4 pool, 0xC for the type-3 death-spray pool (func_80062708
# :1898-1910's head, consumed at :2100/:2111) — the old assert pinned the
# type-4 literal alone.
need(re.search(r"int bucket = \(int\)\(\(szAvg \+\s*"
               r"\(p->type == 3 \? 0xC : 0x100\)\) >> 3\);",
               water_c) is not None,
     "A33 the pool's (SZ + var_s7) >> 3 OT bucket — 0x100 type-4 / "
     "0xC type-3 (the W233 var_s7 split)")
# the spray's 4-pass stack — W183: the passes carry the clut column:
# [0] tp43/ABR-1/clut 147 (row 2) / [1] tp75/ABR-2/clut color /
# [2] tp75/ABR-2/clut 147 / [3] tp43/ABR-1/clut 147
# (env_effects.c:1352 u0 word 0x930000 → 147 on poly[0], the :1355
# copy carries it to [2]/[3], ONLY poly[1] gets the color row :1364)
need("{ 1, 2, 0 }, { 2, color, 1 }, { 2, 2, 0 }, { 1, 2, 0 }" in water_c,
     "A34 the spray's FOUR lit passes [0]43/ABR-1/clut147 + [1]75/ABR-2/"
     "clut-color + [2]75/ABR-2/clut147 + [3]43/ABR-1/clut147")
# W183: the SPLAT's 3-pass stack — [0] tp43/ABR-1/clut 147 /
# [1] tp75/ABR-2/clut color / [2] tp75/ABR-2/clut 147 (the :1764 copy
# precedes the :1766 tpage override, so [2] keeps the u1 word's 0x4B)
need("{ 1, 2, 0 }, { 2, color, 1 }, { 2, 2, 0 } };" in water_c,
     "A34b the splat's THREE lit passes [0]43/ABR-1/clut147 + "
     "[1]75/ABR-2/clut-color + [2]75/ABR-2/clut147 (the copy-order law)")
# W183: the spray's corner-0 — u0 += (a >= 4) ? 0x1F : 0 (field_168),
# v0 += cond_r ? 0 : 0x1F (field_154), env_effects.c:1186-1203/:1300-1304
need(re.search(r"int uc\[4\] = \{ \(a >= 4\) \? 0x1F : 0, cond_p", water_c)
     is not None and
     re.search(r"int vc\[4\] = \{ cond_r \? 0 : 0x1F, cond_q", water_c)
     is not None,
     "A34c the spray's corner-0 UV axes (u0 = the bit-2 pattern, "
     "v0 = the cond_r pattern — NOT the splat's arrangement)")
# W183: the splat's u base — the RAW UNMASKED cell (!(field_0 & 8)) << 5
need(re.search(r"int ub = \(!\(\(int\)p->c\[0\] & 8\)\) \? 32 : 0;", water_c)
     is not None,
     "A34d the splat's u base reads the RAW cell (u 32 for cells 0..7, "
     "env_effects.c:1599)")
# W183: the falling-splat invisibility (env_effects.c:1488 returns
# before any packet)
need(re.search(r"if \(!\(p->flags & 3\)\) continue;", water_c) is not None,
     "A34e the falling splat draws NOTHING (the engine's pre-packet "
     "return)")
# W183: the Q12(20) Manhattan culls (splat :1526-1537 kills recycled,
# pool :1942-1948 draw-only)
need(water_c.count("dx + dz > 20 * 4096") == 2 and
     "if (p->flags == 3) p->cullKill = 1;" in water_c,
     "A34f the Q12(20) Manhattan camera culls on BOTH the splat and "
     "the pool (the recycled-splat kill via cullKill)")
# the BLT sheet: the spray region must cover cell 6 (u 64..223)
need(re.search(r"#define BLOOD_TIM_SPRAY_W\s+160", bld_h) and
     re.search(r"#define BLOOD_TIM_SPRAY_U\s+64", bld_h),
     "A35 the spray sheet u 64..223 (W 160 — the spawn's cell table "
     "gives (field_0&7)+2 = 2..6, cell 6 = u 192..223)")
need(re.search(r"static const unsigned char g_bloodSprayIdx\[256\]\[160\]",
               bld_h) is not None,
     "A36 the spray sheet's 160-wide array")
# cell 6's texels are REAL (not blank) in the compiled-in rip
m = re.search(r"g_bloodSprayIdx\[256\]\[160\] = \{(.*?)\};", bld_h,
              re.DOTALL)
cell6_nz = 0
if m:
    rows = re.findall(r"\{([0-9,]+)\}", m.group(1))
    if len(rows) == 256:
        for r in rows:
            vals = [int(x) for x in r.split(",")]
            if len(vals) == 160:
                cell6_nz += sum(1 for v in vals[128:160] if v)
need(cell6_nz > 0,
     "A37 the rip's cell-6 column (u 192..223) carries real texels "
     "(%d nonzero — the W128-wide sheet would have dropped 25%% of "
     "the sprays)" % cell6_nz)

# -------------------------------------------------------- B: the site rows
amuse1 = read(os.path.join(DECOMP, "src", "maps", "map6_s04",
                           "map6_s04_2.c"))
helper = body_of(amuse1, "func_800E73B4")
need(helper is not None, "B1 the AMUSE1 helper func_800E73B4 body found")
hm = re.search(r"arg0 > Q12\(([\d.]+)f\).*?arg0 < Q12\(([\d.]+)f\)",
               helper, re.DOTALL)
om = re.search(r"SVECTOR\s+\w+\s*=\s*\{\s*(-?\d+)\s*,\s*(-?\d+)\s*,"
               r"\s*(-?\d+)\s*\}", helper)
am = re.search(r"func_8005F6B0\(\s*&NPC_CHARA\(0\)\s*,\s*&\w+\s*,"
               r"\s*(\d+)\s*,\s*(\d+)\s*\)", helper)
need(hm and om and am and
     float(hm.group(1)) == 6.0 and float(hm.group(2)) == 8.0,
     "B2 the AMUSE1 window (Q12(6.0f), Q12(8.0f)) strict — live")
need(om and (int(om.group(1)), int(om.group(2)), int(om.group(3))) ==
     (10, -17, 30), "B3 the AMUSE1 hand-bone offset (10,-17,30) Q8")
need(am and (int(am.group(1)), int(am.group(2))) == (9, 15),
     "B4 the AMUSE1 USA form (..., 9, 15)")
row = (sem["drivers"].get("AMUSE1", {}).get("bloodSplashes") or [None])[0]
need(row is not None, "B5 the AMUSE1 row extracted")
if row:
    need(row["step"] == 2 and row["size"] == 9 and row["type"] == 15 and
         row["posMode"] == "playerBone" and row["repeat"] == "window",
         "B6 the AMUSE1 row's step/size/type/posMode/repeat")
    need(row["offQ12"] == [10 * 16, -17 * 16, 30 * 16],
         "B7 the AMUSE1 offQ12 = the Q8 offset * 16 (Q8->Q12): %r"
         % (row["offQ12"],))
    need(row["winLoQ12"] == int(6.0 * 4096) and
         row["winHiQ12"] == int(8.0 * 4096),
         "B8 the AMUSE1 window Q12 %d..%d" %
         (row["winLoQ12"], row["winHiQ12"]))
need(re.search(r"case 2:.*?func_800E73B4\(g_Cutscene_Timer\);",
               amuse1, re.DOTALL) is not None,
     "B9 the AMUSE1 case-2 body re-fires the helper EVERY tick")

last3 = read(os.path.join(DECOMP, "src", "maps", "map7_s03",
                          "map7_s03_3.c"))
need(re.search(r"sysStateStepData\[0\] \+= g_DeltaTime;.*?"
               r"sysStateStepData\[0\] > Q12\(0\.3f\).*?"
               r"func_8005F6B0\(g_SysWork\.npcs, &pos, 8, 1\)",
               last3, re.DOTALL) is not None,
     "B10 the LAST3 case-49 accumulator + the direct call (..., 8, 1)")
need(re.search(r"pos\.vx\s*=\s*NPC_CHARA\(0\)\.position\.vx \+ "
               r"Q12\(0\.2f\);", last3) and
     re.search(r"pos\.vy\s*=\s*NPC_CHARA\(0\)\.position\.vy \+ "
               r"Q12\(-0\.9f\);", last3) and
     re.search(r"pos\.vz\s*=\s*NPC_CHARA\(0\)\.position\.vz \+ "
               r"Q12\(0\.2f\);", last3),
     "B11 the LAST3 pos build NPC0 + Q12(0.2, -0.9, 0.2)")
row = (sem["drivers"].get("LAST3", {}).get("bloodSplashes") or [None])[0]
need(row is not None and row["step"] == 49 and row["size"] == 8 and
     row["type"] == 1 and row["posMode"] == "npc0Offset" and
     row["repeat"] == "interval",
     "B12 the LAST3 row's step/size/type/posMode/repeat")
if row:
    need(row["offQ12"] == [int(round(0.2 * 4096)),
                           int(round(-0.9 * 4096)),
                           int(round(0.2 * 4096))],
         "B13 the LAST3 offQ12 Q12-scaled: %r" % (row["offQ12"],))
    need(row["intervalQ12"] == int(round(0.3 * 4096)),
         "B14 the LAST3 interval Q12(0.3) = %d" % row["intervalQ12"])
clr = sem["drivers"].get("LAST3", {}).get("bloodClears") or []
need(len(clr) == 1 and clr[0]["step"] == 50 and not clr[0]["filtered"],
     "B15 the LAST3 case-50 full clear row")
need("func_8005E70C();" in last3, "B16 the LAST3 case-50 call site live")

hp = read(os.path.join(DECOMP, "src", "maps", "map3_s00",
                       "map3_s00_2.c"))
hp_live = re.findall(
    r"func_800625F4\(&Q12_VECTOR3\(([-\d.]+)f, ([-\d.]+)f, ([-\d.]+)f\),"
    r"\s*(\w+), (\d+), (\d+)\);", hp)
hp_rows = sem["drivers"].get("HP1F03", {}).get("bloodPools") or []
need(len(hp_live) == 3 and len(hp_rows) == 3,
     "B17 the HP1F03 three pools (live %d, rows %d)" %
     (len(hp_live), len(hp_rows)))
for (lx, ly, lz, rad, col, gro), r in zip(hp_live, hp_rows):
    need((float(lx), float(ly), float(lz)) == (r["x"], r["y"], r["z"]) and
         r["radius"] == int(rad, 0) and r["colorArg"] == int(col) and
         r["growthArg"] == int(gro) and r["step"] == 0,
         "B18 the HP1F03 pool (%s,%s,%s) r=%s c=%s g=%s == the row" %
         (lx, ly, lz, rad, col, gro))

pool1 = read(os.path.join(DECOMP, "src", "maps", "map5_s02",
                          "map5_s02_2.c"))
p1_rows = sem["drivers"].get("POOL1", {}).get("bloodPools") or []
need(len(p1_rows) == 2 and
     p1_rows[0]["step"] == 21 and
     (p1_rows[0]["x"], p1_rows[0]["z"]) == (139.3, 23.6) and
     p1_rows[0]["radius"] == 120 and p1_rows[0]["colorArg"] == 3 and
     p1_rows[0]["growthArg"] == 1 and
     p1_rows[1]["step"] == 45 and
     (p1_rows[1]["x"], p1_rows[1]["z"]) == (139.3, 23.6) and
     p1_rows[1]["radius"] == 120 and p1_rows[1]["colorArg"] == 3 and
     p1_rows[1]["growthArg"] == 1,
     "B19 the POOL1 case-21 row + the case-45 skip-tail twin (139.3, "
     "0, 23.6) r 120 c 3 g 1 both carried")
need(re.search(r"case 45:.*?if \(D_800D94F4 == 1\).*?"
               r"func_800625F4\(&Q12_VECTOR3\(139\.3f, 0\.0f, 23\.6f\)",
               pool1, re.DOTALL) is not None and
     re.search(r"Pad_ButtonClickedBind\(skip\).*?"
               r"g_SysWork\.sysStateSteps\[0\] >= 3 &&.*?"
               r"g_SysWork\.sysStateSteps\[0\] < 41\).*?"
               r"SysWork_StateStepSet\(0, 43\);",
               pool1, re.DOTALL) is not None and
     re.search(r"case 42:\s*SysWork_StateStepReset\(\);", pool1)
     is not None,
     "B20 the skip-tail law live: the pre-switch skip gate jumps to "
     "case 43 from step 3..40 (so case 44's !D_800D94F4 sets 1 and the "
     "case-45 == 1 guard passes on the only route that reaches it); "
     "the linear walk ends at case 42's reset")
p1c = sem["drivers"].get("POOL1", {}).get("bloodClears") or []
need(len(p1c) == 1 and p1c[0]["step"] == 46 and p1c[0]["filtered"] == 1,
     "B21 the POOL1 case-46 FILTERED type-1 clear row")
need(re.search(r"if \(g_Particle_Buffer\[i\]\.field_A == 1\)", pool1)
     is not None,
     "B22 the POOL1 case-46 filtered head live (the FORWARD type-1 loop)")

# W222: the ending-wrapper clears (B23-B26)
m73 = read(os.path.join(DECOMP, "src", "maps", "map7_s03",
                       "map7_s03_3.c"))
_w1 = m73.find("void func_800E3B6C")
_w2 = m73.find("void func_800E3C48")
_w3 = m73.find("void func_800E3D18")
need(_w1 >= 0 and _w2 > _w1 and _w3 > _w2, "B23 the wrapper fns found")
need(re.search(r"case 0:.*?g_SysWork\.sysStateSteps\[0\] = 0;.*?"
               r"func_8005E70C\(\);.*?D_800F4805\+\+;"
               r"\s*case 1:\s*func_800E62CC\(\);",
               m73[_w1:_w2], re.DOTALL) is not None,
     "B24 the pre-LAST4 wrapper func_800E3B6C case 0 clears then falls "
     "into case 1 func_800E62CC (map7_s03_3.c:5546/:5551)")
need(re.search(r"case 0:.*?g_SysWork\.sysStateSteps\[0\] = 0;.*?"
               r"func_8005E70C\(\);.*?D_800F4805\+\+;"
               r"\s*case 1:\s*func_800E7380\(\);",
               m73[_w3:], re.DOTALL) is not None,
     "B25 the pre-LAST5 wrapper func_800E3D18 case 0 clears then falls "
     "into case 1 func_800E7380 (map7_s03_3.c:5608/:5612)")
need(m73.count("func_800E62CC()") == 1 and
     m73.count("func_800E7380()") == 1,
     "B26 each wrapper is the ONLY caller of its sub-driver (the clear "
     "belongs on the callee's entry)")
def _route_clears(d):
    e = sem["drivers"][d]
    chn = e.get("chain") or {}
    own = {}
    for gi, g in enumerate(e.get("fnGroups") or []):
        own.setdefault(str(g.get("fn", "")).split(":")[-1], gi)
    out = []
    for bc in (chn.get("bloodClears") or []):
        for c in (chn.get("calls") or []):
            if c.get("machine") != bc.get("machine"):
                continue
            if str(c.get("callee", "")) in own:
                out.append((0, own[str(c.get("callee", ""))],
                            1 if bc.get("filtered") else 0,
                            bc.get("machine")))
    return out
l4r = _route_clears("LAST4")
l5r = _route_clears("LAST5")
need(len(l4r) == 1 and l4r[0] == (0, 0, 0, "func_800E3B6C"),
     "B27 the LAST4 route: the wrapper's clear lands on its entry at "
     "step 0 fnGroup 0 (func_800E62CC, the wrapper's case-1 callee)")
need(len(l5r) == 1 and l5r[0] == (0, 1, 0, "func_800E3D18"),
     "B28 the LAST5 route: the wrapper's clear lands on its entry at "
     "step 0 fnGroup 1 (func_800E7380, the wrapper's case-1 callee)")
m4 = re.search(r'\{ "LAST4", k_semCDisp.*?k_semCBloodClears \+ (\d+), (\d+),',
               tab, re.DOTALL)
m5 = re.search(r'\{ "LAST5", k_semCDisp.*?k_semCBloodClears \+ (\d+), (\d+),',
               tab, re.DOTALL)
need(m4 is not None and (int(m4.group(1)), int(m4.group(2))) == (1, 1),
     "B29 the LAST4 driver entry carries its own clear-row span "
     "(k_semCBloodClears + 1, 1)")
need(m5 is not None and (int(m5.group(1)), int(m5.group(2))) == (2, 1),
     "B30 the LAST5 driver entry carries its own clear-row span "
     "(k_semCBloodClears + 2, 1)")

# ------------------------------------------------------ C: the compiled rows
m = re.search(r"k_semCBloodSplashes\[\] = \{(.*?)\};", tab, re.DOTALL)
need(m is not None, "C1 k_semCBloodSplashes compiled")
crows = re.findall(
    r"\{\s*(-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+), "
    r'"([^"]*)", (-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+)\s*\}',
    m.group(1)) if m else []
exp = []
for d in sorted(sem["drivers"].keys()):
    for r in sem["drivers"][d].get("bloodSplashes") or []:
        exp.append((r["step"], r.get("fnGroup", 0), r["size"], r["type"],
                    {"npc0Offset": 0, "playerBone": 1}[r["posMode"]],
                    {"once": 0, "window": 1, "interval": 2}[r["repeat"]],
                    r["dmsChara"],
                    (r.get("offQ12") or [0, 0, 0])[0],
                    (r.get("offQ12") or [0, 0, 0])[1],
                    (r.get("offQ12") or [0, 0, 0])[2],
                    r.get("winLoQ12", 0), r.get("winHiQ12", 0),
                    r.get("intervalQ12", 0)))
exp = sorted(exp)
got = sorted(tuple(int(x) if i != 6 else x
                   for i, x in enumerate(cr)) for cr in crows)
need(got == exp, "C2 the compiled splash rows == the JSON rows "
     "(%d rows)" % len(exp))
m = re.search(r"k_semCBloodPools\[\] = \{(.*?)\};", tab, re.DOTALL)
prows = re.findall(r"\{\s*(-?\d+), (-?\d+), (-?\d+), (-?\d+), (-?\d+), "
                   r"(-?\d+), (-?\d+), (-?\d+)\s*\}", m.group(1)) if m else []
exp_p = sorted((r["step"], r.get("fnGroup", 0), r["radius"],
                r["colorArg"], r["growthArg"],
                int(r["x"] * 4096.0),
                int(r["y"] * 4096.0),
                int(r["z"] * 4096.0))
               for d in sorted(sem["drivers"].keys())
               for r in sem["drivers"][d].get("bloodPools") or [])
# W224: the quantization rides the W183 truncation law — the SAME law the
# generator's q12() helper uses (gen_cutscene_drivers.py:82-86: `int(v *
# 4096.0)`, "C cast TRUNCATES toward zero — the old round() shifted every
# fractional literal up") and the engine's own Q12 macro (the C cast).
# #1154 (merged ae20486) moved BOTH the compiled table and the loader twin
# to the truncation law but left THIS expectation on int(round(...)) — C3
# has been RED on main since that merge, failing +1 on exactly the 4 pool
# coordinates whose float*4096 product crosses the round() boundary (x/z
# 392396/414801, 393420/413982, 570572/96665, 570572/96666 — the compiled
# truncated values are the ENGINE-correct ones; round() is the stale law).
# C2 is immune (it reads the JSON's pre-quantized offQ12/winLoQ12 fields).
got_p = sorted(tuple(int(x) for x in cr) for cr in prows)
need(got_p == exp_p, "C3 the compiled pool rows == the JSON rows "
     "(%d rows)" % len(exp_p))
m = re.search(r"k_semCBloodClears\[\] = \{(.*?)\};", tab, re.DOTALL)
crows2 = re.findall(r"\{\s*(-?\d+), (-?\d+), (-?\d+)\s*\}", m.group(1)) \
    if m else []
exp_c = sorted((r["step"], r.get("fnGroup", 0),
                1 if r.get("filtered") else 0)
               for d in sorted(sem["drivers"].keys())
               for r in sem["drivers"][d].get("bloodClears") or [])
# W222: the ending-wrapper clears routed onto the callee's entry (the
# generator's own law -- the wrapper's case-0 clear precedes the
# callee's case-0 body the same tick; the callee's step is 0 because
# the wrapper zeroed sysStateSteps[0] in the same case).
for d in sorted(sem["drivers"].keys()):
    e = sem["drivers"][d]
    chn = e.get("chain") or {}
    own = {}
    for gi, g in enumerate(e.get("fnGroups") or []):
        own.setdefault(str(g.get("fn", "")).split(":")[-1], gi)
    for bc in (chn.get("bloodClears") or []):
        for c in (chn.get("calls") or []):
            if c.get("machine") != bc.get("machine"):
                continue
            if str(c.get("callee", "")) in own:
                exp_c.append((0, own[str(c.get("callee", ""))],
                             1 if bc.get("filtered") else 0))
exp_c = sorted(exp_c)
got_c = sorted(tuple(int(x) for x in cr) for cr in crows2)
need(got_c == exp_c, "C4 the compiled clear rows == the JSON rows "
     "(%d rows)" % len(exp_c))

# --------------------------------------------------- D: the embed + the walk
need('"bloodSplashes"' in embed and '"bloodPools"' in embed and
     '"bloodClears"' in embed,
     "D1 the embed emits all three blood families")
need('"bloodSplashes", "bloodPools", "bloodClears",' in embed,
     "D2 the embed's family census names them")
need("Sh1DmsSemBloodSplash" in dms_c and
     "SH1_DMS_SEM_BLOODSPLASHES" in dms_c,
     "D3 the walk's row structs")
need("sem_blood_group(p, step);" in dms_c,
     "D4 the walk's ONE-SHOT fire (the pools/clears/once-splash at the "
     "step entry)")
need("sem_blood_tick(p, step, dt);" in dms_c,
     "D5 the walk's PER-TICK re-fire (the AMUSE1 window + the LAST3 "
     "accumulator, after the timer advance)")
need("sh1_blood_cutscene_splash" in dms_c and
     "sh1_blood_cutscene_pool" in dms_c and
     "sh1_blood_cutscene_clear" in dms_c,
     "D6 the walk hands the module its rows")
need("sh1_blood_emitter_follow" in dms_c,
     "D7 the walk feeds the live emitter target")
need("p->semBloodAccQ12 -= 819;" in dms_c and "% 409u)" in dms_c,
     "D8 the LAST3 re-fire law verbatim (Q12(0.2f) = 819 — the "
     "TO_FIXED truncation, fixed_point.h:30-31; "
     "Rng_GenerateIntFromInput(rand, 0, Q12(0.1f)-1) = rand % 409 — "
     "the inclusive-bounds RNG, rng.h:62-63; map7_s03_3.c:6467-6468)")
# W183: the pre-advance age snapshots — the splat/pool draw ramps read
# agePre (field_168/field_208, the #814 law)
need(re.search(r"int agePre = \(int\)p->agePre;", water_c) is not None and
     re.search(r"int age = \(int\)p->agePre;", water_c) is not None,
     "D8b the splat + pool draw ramps read the PRE-advance age "
     "(env_effects.c:1491/:1924 — the #814 decay-after-draw law)")

print("=" * 72)
if fails:
    print("w181_blood_module_test: %d FAIL" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("w181_blood_module_test: ALL PASS")
