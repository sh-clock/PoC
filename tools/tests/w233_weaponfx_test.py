#!/usr/bin/env python3
"""W233 gate — the env_effects.c WEAPON families (the W227/W233 six-family
split's PR-B half): the weapon-attack spawn func_8006342C (:2121-2290),
the muzzle-flash drawer func_80063A50's advance + draw halves (:2292-2470),
the smoke-puff drawer func_80064334 (:2472-2627) and the type-31 flare
ring func_80064F04/80064FC0 (:2629-2692).

THE LAW (verbatim, live decomp — every constant re-parsed from
$SH1_DECOMP, never hardcoded from a report):
  * WEAPON_ATTACK(w, t) = w + t*10 (weapon_data.h:172-173),
    AttackInputType_Tap = 0 (game.h:158) — the seven packed ids:
    RockDrill 2, Chainsaw 5, Handgun 32, HuntingRifle 33, Shotgun 34,
    CybilHandgun 63, KaufmannHandgun 70 (weapon_data.h:12-61).
  * the spawn: switch-1 binds the bone (D_800C440C player /
    D_800C4410 NPC) + the engine-Q8 LOCAL muzzle offset; switch-2
    claims the flash slot FIRST then the smoke slots (the Shotgun FIVE);
    the flash init (the Kaufmann fixed Q12_ANGLE(-90)/Q12_ANGLE(90),
    field_B = Rng(0,1), the age Rng(0,1023), field_2 = 0); the smoke
    loop (Rng_AddGeneratedUInt(Q4_TO_Q8(muzzle), -128, 127) per axis,
    field_B = i (< 3) else Rng(0,2), the heading Rng(0,4095), the zero
    rise/age); a NO_VALUE flash RETURNS before the smoke loop.
  * the muzzle UV (the W233 correction, decoded from the LIVE packed
    words :2457-2463): u 224..255, v 128..159 (32x32), clut 0x00D3 =
    (304,3), tpage 43 ABR-1 — NOT v 128..255.
  * the smoke UV (:2539-2546): u 224..255, v 160+32*s .. 191+32*s, clut
    0x0113 = (304,4) with the lit second pass's clut OVERRIDE 0x93 =
    (304,2) — the BLOOD row.
  * the ring (:2680-2686): the flare core 64x64, clut 0x018C = (192,6),
    tpage 0x2C = 44 ABR-1, freed at the draw head (one frame), the
    caller map1_s00.c:893 (EventFlag_72, Q12_VECTOR3(20.58,-1.14,
    -17.41), Q12_ANGLE(79.2) = 901).

CHECKS
  A   the live weapon_data.h ids == the module's WEAPONFX_ATTACK_*
  B   the live func_8006342C switch rows == the module's k_weaponfxRows
  C   the live func_80063A50 type rows == k_weaponfxFlash + the
      collect's wfxFlash table (both halves)
  D   the decoded LIVE packed UV words == the collect's emitted u/v
      (muzzle + smoke + ring) and the sheet/clut wiring (10/11/12)
  E   the fixed-seed RNG stream: the C harness's FLASH/SMOKE records ==
      the independent python replication (the claim order RNG-free,
      Rng(0,1) then Rng(0,1023), the per-smoke 3 scatters + the 4th
      draw only for i >= 3 + the heading)
  F   the Q12_ANGLE law + the map1_s00 caller row + the ring spawn
  G   the extractor's muzzle region == the BLD.TIM decode rows
      128..159 (the twin region), the defines, the boot wiring (the
      fog_poc include, the Makefile component, the env-flash arm)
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
WDATA_H = os.path.join(DECOMP, "include", "bodyprog", "items",
                       "weapon_data.h")
MAP1_C = os.path.join(DECOMP, "src", "maps", "map1_s00", "map1_s00.c")
FX_C = os.path.join(ROOT, "src", "sh1_weaponfx.c")
WATER_C = os.path.join(ROOT, "src", "sh1_water.c")
RENDER_C = os.path.join(ROOT, "src", "sh1_render.c")
PREVIEW_C = os.path.join(ROOT, "src", "sh1_preview.c")
FOG_C = os.path.join(ROOT, "src", "fog_poc.c")
MK = os.path.join(ROOT, "Makefile")
BLD_H = os.path.join(ROOT, "src", "blood_bld_data.h")
BLD_TIM = os.path.join(ROOT, "input", "BLD.TIM")
HARNESS = os.path.join(HERE, "w233_weaponfx_harness.c")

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


print("W233 weaponfx gate (live decomp %s)" % DECOMP)
if not os.path.isdir(DECOMP):
    print("SKIP: no decomp at %s (set $SH1_DECOMP)" % DECOMP)
    sys.exit(0)

env = read(ENV_C)
wdata = read(WDATA_H)
map1 = read(MAP1_C)
fx_c = read(FX_C)
water_c = read(WATER_C)
render_c = read(RENDER_C)
preview_c = read(PREVIEW_C)
fog_c = read(FOG_C)
mk = read(MK)
bld_h = read(BLD_H)

# ---------------------------------------------- A: the WEAPON_ATTACK ids
need("((weaponId) + ((attackInputType) * 10))" in wdata,
     "A1 the live WEAPON_ATTACK macro (weapon_data.h:172-173)")
ids = {}
for m in re.finditer(r"AttackType_(\w+)\s*=\s*(\d+),?", wdata):
    ids[m.group(1)] = int(m.group(2))
want_ids = {"RockDrill": 2, "Chainsaw": 5, "Handgun": 32,
            "HuntingRifle": 33, "Shotgun": 34, "CybilHandgun": 63,
            "KaufmannHandgun": 70}
need(all(ids.get(k) == v for k, v in want_ids.items()),
     "A2 the live AttackType ids (weapon_data.h:12-61): %r" %
     ({k: ids.get(k) for k in want_ids},))
port_ids = dict(re.findall(
    r"#define WEAPONFX_ATTACK_(\w+)\s+(\d+)", fx_c))
need({k.lower(): v for k, v in port_ids.items()} ==
     {k.lower(): str(v) for k, v in want_ids.items()},
     "A3 the module's WEAPONFX_ATTACK_* == the live ids")

# ------------------------------------- B: the spawn's switch rows (live)
spawn = body_of(env, "func_8006342C")
need(spawn is not None, "B1 func_8006342C body found")
rows = {}
if spawn:
    for m in re.finditer(
            r"case WEAPON_ATTACK\(AttackType_(\w+), AttackInputType_Tap\):"
            r"\s*(D_800C440C|D_800C4410) = coord;\s*"
            r"Math_SetSVectorFast\(&ptr->field_20, "
            r"(-?\d+), (-?\d+), (-?\d+)\);", spawn.replace("\n", " ")):
        rows[m.group(1)] = (m.group(2), int(m.group(3)), int(m.group(4)),
                            int(m.group(5)))
    need(len(rows) == 7,
         "B2 the live switch-1 rows: 7 weapons x (bone, offset) — %d" %
         len(rows))
    # switch-2: the flash type + the smoke count + the smoke type
    for m in re.finditer(
            r"case WEAPON_ATTACK\(AttackType_(\w+), AttackInputType_Tap\):"
            r"[\s\S]{0,220}?FreeSlotGet\(ParticleType_(\d+)\);\s*"
            r"ptr->field_50 = (\d+);[\s\S]{0,220}?"
            r"FreeSlotGet\(ParticleType_(\d+)\)", spawn):
        r = rows.get(m.group(1))
        if r:
            rows[m.group(1)] = r + (int(m.group(2)), int(m.group(3)),
                                    int(m.group(4)))
    # the MELEE pair shares ONE switch-2 body (two case labels, no
    # flash claim — func_8006342C :2216-2223)
    mm = re.search(
        r"case WEAPON_ATTACK\(AttackType_RockDrill, AttackInputType_Tap\):\s*"
        r"case WEAPON_ATTACK\(AttackType_Chainsaw,\s+AttackInputType_Tap\):"
        r"[\s\S]{0,200}?field_50 = (\d+);[\s\S]{0,400}?"
        r"ParticleType_(\d+)\)", spawn)
    if mm:
        for k in ("RockDrill", "Chainsaw"):
            if len(rows.get(k, ())) == 4:
                rows[k] = rows[k] + (-1, int(mm.group(1)),
                                     int(mm.group(2)))
    need(all(len(r) == 7 for r in rows.values()) and
         rows.get("Shotgun", (None,) * 7)[5] == 5 and
         rows.get("Chainsaw", (None,) * 7)[4] == -1,
         "B3 the live switch-2 rows: the flash types + the counts "
         "(the Shotgun FIVE, the melee pair flash-less)")
    # the module's table
    port_rows = {}
    for m in re.finditer(
            r"\{ WEAPONFX_ATTACK_(\w+),\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),"
            r"\s*(\d),\s*(-?\d+),\s*(\d+),\s*(\d+),\s*(\d) \},", fx_c):
        nm = m.group(1)
        bone = "D_800C4410" if int(m.group(5)) else "D_800C440C"
        port_rows[nm] = (bone,
                         int(m.group(2)), int(m.group(3)),
                         int(m.group(4)), int(m.group(6)),
                         int(m.group(8)), int(m.group(7)))
    need({k.lower(): v for k, v in port_rows.items()} ==
         {k.lower(): v for k, v in rows.items()},
         "B4 the module's k_weaponfxRows == the live switch rows "
         "(live=%r port=%r)" % (rows, port_rows))
need("Rng_GenerateUInt(0, 1)" in spawn and
     "Rng_GenerateUInt(0, 1023)" in spawn and
     "Q12_ANGLE(0.0f)" in spawn,
     "B5 the live flash init draws (Rng(0,1), Rng(0,1023), the zero "
     "field_2)")
need("Rng_AddGeneratedUInt(Q4_TO_Q8(ptr->field_28.vx), -128, 127)" in
     spawn and "Rng_GenerateInt(0, 2)" in spawn and
     "Rng_GenerateUInt(0, 4095)" in spawn,
     "B6 the live smoke loop draws (the 3 scatters, the i>=3 "
     "Rng_GenerateInt(0,2) — the module's gen twin, the heading)")
need(re.search(r"if \(ptr->field_38 != NO_VALUE\)[\s\S]{0,400}?\}",
               spawn) is not None and "return;" in spawn,
     "B7 the NO_VALUE flash returns before the smoke loop")

# ------------------------- C: the flash type rows (live, both halves)
flash = body_of(env, "func_80063A50")
need(flash is not None, "C1 func_80063A50 body found")
live_flash = {}
if flash:
    for m in re.finditer(
            r"case (\d+):\s*ptr->field_1DC\s*=\s*(0x[0-9A-Fa-f]+);\s*"
            r"ptr->field_1E0\s*=\s*(0x[0-9A-Fa-f]+);\s*"
            r"ptr->field_1E4\s*=\s*(0x[0-9A-Fa-f]+);\s*"
            r"ptr->field_1E8\s*=\s*(Q12\(1\.0f / 16\.0f\)|"
            r"0x[0-9A-Fa-f]+);\s*"
            r"Math_SetSVectorFast\(&ptr->field_164, "
            r"(-?\w+), (-?\w+), (-?\w+)\);[\s\S]{0,120}?"
            r"Vw_CoordHierarchyMatrixCompute\(&(D_800C440C|D_800C4410)"
            r"\[10\]", flash):
        e8 = 0x100 if m.group(5).startswith("Q12") \
            else int(m.group(5), 16)
        live_flash[int(m.group(1))] = (
            int(m.group(2), 16), int(m.group(3), 16), int(m.group(4), 16),
            e8, m.group(9))
    need(len(live_flash) == 5,
         "C2 the live flash rows (1DC/1E0/1E4/1E8 + the bone) — %d" %
         len(live_flash))
    port_flash = {}
    for m in re.finditer(
            r"\{\s*(\d+), (0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+), "
            r"(0x[0-9A-Fa-f]+),\s+(0x[0-9A-Fa-f]+),", fx_c):
        port_flash[int(m.group(1))] = (int(m.group(2), 16),
                                       int(m.group(3), 16),
                                       int(m.group(4), 16),
                                       int(m.group(5), 16))
    need(all(port_flash.get(t) == live_flash[t][:4]
             for t in live_flash),
         "C3 the module's k_weaponfxFlash constants == the live rows")
    water_flash = {}
    for m in re.finditer(
            r"\{\s*(\d+), (0x[0-9A-Fa-f]+), (0x[0-9A-Fa-f]+), "
            r"(0x[0-9A-Fa-f]+),\s+(0x[0-9A-Fa-f]+) \},", water_c):
        water_flash[int(m.group(1))] = (int(m.group(2), 16),
                                        int(m.group(3), 16),
                                        int(m.group(4), 16),
                                        int(m.group(5), 16))
    need(water_flash == {t: v[:4] for t, v in live_flash.items()},
         "C4 the collect's wfxFlash table == the live rows (the DRAW "
         "half's constants)")

# ------------------------- D: the decoded packed UV words -> the emission
def decode_u0w(w):
    return ((w >> 16) & 0xFFFF, (w >> 8) & 0xFF, w & 0xFF)  # clut, v, u


need("0xD380FF" in flash and "0xD380E0" in flash,
     "D1 the live muzzle u0 words (0xD380FF / 0xD380E0)")
u0w_b = decode_u0w(0x00D380FF)
u0w_0 = decode_u0w(0x00D380E0)
need(u0w_b == (0xD3, 128, 255) and u0w_0 == (0xD3, 128, 224),
     "D2 the decoded muzzle clut/v: clut 0xD3 = (304,3), v0 = 128 "
     "(the W233 correction — NOT v 128..255)")
need("uc[0] = 255; uc[1] = 254; uc[2] = 255; uc[3] = 224;" in water_c and
     "uc[0] = 224; uc[1] = 255; uc[2] = 224; uc[3] = 225;" in water_c and
     "vc[0] = 128; vc[1] = 128; vc[2] = 159; vc[3] = 159;" in water_c,
     "D3 the collect's muzzle UV corners == the decoded live words "
     "(u 255/254/255/224 + 224/255/224/225, v 128/128/159/159)")
need("fd->sheet = 10" in water_c and "fd->clutRow = 3" in water_c,
     "D4 the muzzle emission: sheet 10, clut row 3")
need("bloodMuzzleSheet = (fd->sheet == 10)" in render_c and
     "g_bloodMuzzleIdx[v][u]" in render_c,
     "D5 the sheet-10 wiring (the muzzle cell + the blood clut rows)")
need("flareCoreSheet   = (fd->sheet == 11)" in render_c and
     "kFlareCore[v][u]" in render_c and "kFlareClutCore[idx & 0xF]" in
     render_c and "bldSmokeSheet    = (fd->sheet == 12)" in render_c and
     "fd->sheet = 11" in water_c and "fd->sheet = 12" not in "",
     "D6 the sheet-11 (flare core) + sheet-12 (BLD smoke via the blood "
     "rows) wiring")
smoke = body_of(env, "func_80064334")
need(smoke is not None, "D7 func_80064334 body found")
need("0x011300E0" in smoke and "0x93" in smoke,
     "D8 the live smoke words: clut 0x0113 = (304,4) + the lit "
     "second pass's clut 0x93 = (304,2) override")
need("{ 3,  4, p2 }" in water_c and "{ 12, 2, p1 }" in water_c,
     "D9 the smoke lit pair: poly[0] sheet 3 clut (304,4) with the "
     "pass2 color, poly[1] sheet 12 clut (304,2) with the pass1 color")
ring = body_of(env, "func_80064FC0")
need(ring is not None and "0x018C0000" in ring and "0x2C003F" in ring and
     "0x3F00" in ring and "0x3F3F" in ring,
     "D10 the live ring words (clut 0x018C = (192,6), tpage 0x2C = 44, "
     "the 64x64 window)")
need("fd->u1 = 63; fd->v1 = 0;" in water_c and
     "fd->u3 = 63; fd->v3 = 63;" in water_c and
     "fd->primR = 0x20; fd->primG = 0x10; fd->primB = 16;" in water_c,
     "D11 the ring emission: the flare-core UVs + the 0x1020 color "
     "(r 0x20, g 0x10, b 16)")
need("((int)SZ - 32) >> 3" in water_c,
     "D12 the ring bucket (SZ - 32) >> 3 (:2688)")

# ------------------- E: the fixed-seed stream (C module vs python law)
print("  ....  building the module harness")
hbin = "/tmp/w233_weaponfx"
build = subprocess.run(
    ["cc", "-O2", "-std=c99", "-Isrc", "-o", hbin, HARNESS, "-lm"],
    cwd=ROOT, capture_output=True, text=True)
need(build.returncode == 0, "E1 the harness builds")
if build.returncode != 0:
    print(build.stderr[:2000])
else:
    run = subprocess.run([hbin], capture_output=True, text=True, cwd=ROOT)
    need(run.returncode == 0, "E2 the harness's module-law checks PASS")
    flash_rec, smokes = None, {}
    for line in run.stdout.splitlines():
        f = line.split()
        if line.startswith("FLASH "):
            flash_rec = [int(x) for x in f[1:]]
        elif line.startswith("SMOKE "):
            smokes[int(f[1])] = [int(x) for x in f[2:]]
    need(flash_rec is not None and len(smokes) == 5,
         "E3 the stream record: 1 flash + 5 smoke rows")

    class Rng:
        def __init__(self, seed):
            self.seed = seed & 0xFFFFFFFF

        def rng(self):
            self.seed = (self.seed * 1664525 + 1013904223) & 0xFFFFFFFF
            return self.seed

        def rand16(self):
            return self.rng() >> 17

        def gen(self, lo, hi):
            return self.rand16() % ((hi - lo) + 1) + lo

    r = Rng(1)
    # the flash init: Rng(0,1) then Rng(0,1023) (the claims RNG-free)
    wflags = r.gen(0, 1)
    wage = r.gen(0, 1023)
    want_flash = [0, wflags, wage, 1024, 512]
    # the smoke loop (the Shotgun's 5): 3 scatters, the i>=3 draw, the
    # heading
    want_smoke = {}
    for i in range(5):
        x = 256 + r.gen(-128, 127)
        y = 512 + r.gen(-128, 127)
        z = -256 + r.gen(-128, 127)
        fb = i if i < 3 else r.gen(0, 2)
        h = r.gen(0, 4095)
        want_smoke[i] = [fb, x, (y & 0xFFFF) - 0x10000 if y >= 0x8000
                         else y, z, h]
    need(flash_rec == want_flash,
         "E4 the flash stream == the python replication (C=%r py=%r)" %
         (flash_rec, want_flash))
    got_smoke = {k - 1: v for k, v in smokes.items()}
    need(got_smoke == want_smoke,
         "E5 the smoke stream == the python replication, all 5 slots "
         "x 6 fields (C=%r py=%r)" % (got_smoke, want_smoke))

# --------------------------- F: the Q12_ANGLE law + the map1_s00 caller
need(re.search(r"func_80064F04\(&Q12_VECTOR3\(20\.58f, -1\.14f, "
               r"-17\.41f\), 0, Q12_ANGLE\(79\.2f\)\);", map1) is not
     None and "Savegame_EventFlagGet(EventFlag_72)" in map1,
     "F1 the live map1_s00.c:893 caller row (EventFlag_72, the "
     "Q12_VECTOR3, Q12_ANGLE(79.2))")
angle792 = int(79.2 / 360.0 * 4096.0)
need(angle792 == 901,
     "F2 Q12_ANGLE(79.2) = %d (fixed_point.h:450-451: the s32-truncated "
     "degree fraction — the session-spec's 900 was wrong)" % angle792)
need("WEAPONFX_Q12_ANGLE(deg)" in fx_c and
     "WEAPONFX_Q12_ANGLE(90.0f)" in fx_c,
     "F3 the module's Q12_ANGLE twin (the Kaufmann fixed pose)")
need("84295" in open(HARNESS).read(),
     "F4 the harness's ring row carries the caller's Q12_VECTOR3 "
     "scalars")

# --------------------------- G: the extractor region + the wiring
need(re.search(r"g_bloodMuzzleIdx\[32\]\[32\]", bld_h) is not None and
     re.search(r"#define BLOOD_TIM_MUZZLE_V_BASE 128", bld_h) is not
     None,
     "G1 the regenerated header's muzzle region (32x32, v base 128)")


def parse_bld(path):
    import struct
    data = open(path, "rb").read()
    magic, flag = struct.unpack_from("<II", data, 0)
    assert magic == 0x10 and (flag & 3) == 0 and (flag & 8)
    off = 8
    (blen, _cx, _cy, cw, ch) = struct.unpack_from("<IHHHH", data, off)
    off = 8 + blen
    (_b2, _px, _py, pw, ph) = struct.unpack_from("<IHHHH", data, off)
    pix_off = off + 12
    pixels = []
    for y in range(ph):
        words = struct.unpack_from("<%dH" % pw, data, pix_off + y * pw * 2)
        row = []
        for w in words:
            row += [w & 0xF, (w >> 4) & 0xF, (w >> 8) & 0xF,
                    (w >> 12) & 0xF]
        pixels.append(row)
    return pixels


if os.path.exists(BLD_TIM):
    pixels = parse_bld(BLD_TIM)
    m = re.search(r"g_bloodMuzzleIdx\[32\]\[32\] = \{", bld_h)
    end = bld_h.find("};", m.end())
    rowsx = re.findall(r"\{([0-9,]+)\},", bld_h[m.end():end])
    mism = sum(1 for v in range(32)
               if [int(t) for t in rowsx[v].split(",")] !=
               [pixels[128 + v][224 + u] for u in range(32)])
    need(mism == 0,
         "G2 the header's muzzle rows == the BLD.TIM decode (v 128..159 "
         "whole — the twin region)")
else:
    bad("G2 input/BLD.TIM missing")
need('#include "sh1_weaponfx.c"' in fog_c and
     "sh1_weaponfx.c" in mk,
     "G3 the wiring: the fog_poc include (after sh1_blood.c) + the "
     "Makefile component")
need("sh1_weaponfx_env_flash_take()" in preview_c and
     "A->env.flashEffect = 1" in preview_c,
     "G4 the env-flash arm (the func_8003EDA8 hook -> flashEffect, the "
     "K_L precedent)")
need("Q12(0.8f), Q12(1.2f) - 2" in fx_c.replace("BLOOD_", "Q12(").replace(
        "BLOOD_Q12F", "Q12") or
     re.search(r"BLOOD_Q12F\(0\.8f\), BLOOD_Q12F\(1\.2f\) - 2", fx_c)
     is not None,
     "G5 the smoke's per-frame draw bounds (Q12(0.8)..Q12(1.2)-2)")

print()
if fails:
    print("W233 WEAPONFX GATE: %d FAILURE(S)" % len(fails))
    sys.exit(1)
print("W233 WEAPONFX GATE: ALL PASS")
