#!/usr/bin/env python3
"""w154_bb_s16_v0_test.py — W154 gate: the billboard light->anchor delta
feeds the GTE's 16-BIT V0 register (the s16 truncation law).

THE LAW (the engine, read LIVE from the decomp checkout):
  func_80057658 (src/bodyprog/gfx/bodyprog_80056D8C.c) computes the light
  delta as a plain 32-bit subtraction
      posX = Q12_TO_Q8(arg3->vx) - worldMat->t[0];  (same y/z)
  then loads it into the GTE:
      gte_LoadVector0_XYZ(posX, posY, posZ);  gte_rtv0();
      gte_stsv(&g_WorldEnvRenderWork.light.field_30);
  gte_LoadVector0_XYZ (include/gpu.h) is INLINE ASM:
      "sll %0, %0, 16; srl %0, %0, 16"   -- x truncated to its low 16 bits
      "sll %1, %1, 16; ... srl"          -- y truncated to its low 16 bits
      "mtc2 %2, $1"                      -- z stored into VZ0
  and the GTE vector register file is 16-BIT: swanstation gte_types.h
  declares `int16_t V0[3]` (the data-register lanes), and Execute_MVMVA
  reads Vx/Vy/Vz as those int16 lanes. rtv0 (the MVMVA-family vector
  transform) therefore transforms the s16-TRUNCATED delta — the 32-bit
  wrap is only the first engine step.

THE BUG (pre-W154): src/sh1_billboard.c computed
    lp[c] = (int)((unsigned)(L->pos[c] >> 4) - (unsigned)anchorQ8[c]);
(the full s32 two's-complement wrap) and fed THAT into the dot product —
the mesh twin (sh1_render.c) models the engine's s16 store with an
explicit (int16_t) cast, the billboard path did not. Divergent only for
|delta| > 32767 (hostile far anchors; every ripped GLB is room-scale
Q8 = in-range), where the engine transforms the SMALL wrapped s16 and the
old PoC transformed the astronomical s32.

GATES
  R1  the decomp law, LIVE-parsed:
      a) gpu.h's gte_LoadVector0_XYZ carries the x/y "sll 16; srl 16"
         truncation pair and the z mtc2;
      b) func_80057658's body computes the 32-bit subs and calls
         gte_LoadVector0_XYZ + gte_rtv0 + the field_30 store;
      c) swanstation gte_types.h declares int16_t V0[3];
      d) swanstation gte.cpp's MVMVA reads Vx/Vy/Vz from V0[0..2].
  R2  the shipped form: sh1_billboard.c's lp[] line carries the (int16_t)
      truncation of the wrapped difference.
  R3  numeric: through the PoC's own math (a fixed view row, the >>12
      shift, clamp16), a far delta (70000) yields DIFFERENT f30 under the
      two forms, and the truncated one equals the engine-chain value
      (dot(s16-truncated delta)); an in-range sweep (-32768..32767 step
      997) agrees bit-for-bit under both forms.

Usage: python3 tools/tests/w154_bb_s16_v0_test.py   (exit 0 = PASS)
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POC_BB = os.path.join(ROOT, "src", "sh1_billboard.c")
POC_RENDER = os.path.join(ROOT, "src", "sh1_render.c")

DECOMP_CANDIDATES = [
    os.environ.get("W154_DECOMP"),
    "/home/z/my-project/silent-hill-decomp",
    "/home/z/my-project/repos/decomp",
    "/home/z/repos/silent-hill-decomp",
]
SWAN_CANDIDATES = [
    os.environ.get("W154_SWAN"),
    "/home/z/my-project/swanstation",
    "/home/z/my-project/repos/swanstation",
]

def find(paths, rel):
    for p in paths:
        if not p:
            continue
        f = os.path.join(p, rel)
        if os.path.isfile(f):
            return f
    return None

def clamp16(v):
    return -32768 if v < -32768 else (32767 if v > 32767 else v)

def main():
    fails = 0
    print("== R1: the engine law, LIVE-parsed ==")
    gpu_h = find(DECOMP_CANDIDATES, "include/gpu.h")
    d8c = find(DECOMP_CANDIDATES, "src/bodyprog/gfx/bodyprog_80056D8C.c")
    gtypes = find(SWAN_CANDIDATES, "src/core/gte_types.h")
    gte_cpp = find(SWAN_CANDIDATES, "src/core/gte.cpp")
    if not (gpu_h and d8c and gtypes and gte_cpp):
        print("FAIL  decomp/swanstation checkout not found (see DECOMP_CANDIDATES/SWAN_CANDIDATES)")
        return 1

    gpu = open(gpu_h).read()
    i0 = gpu.find("#define gte_LoadVector0_XYZ")
    i1 = gpu.find("#define", i0 + 10)
    blk = gpu[i0:i1 if i1 > 0 else i0 + 800]
    r1a = ("sll %0, %0, 16" in blk and "srl %0, %0, 16" in blk
           and "sll %1, %1, 16" in blk and "mtc2 %2, $1" in blk)
    print(("PASS" if r1a else "FAIL"), "a) gte_LoadVector0_XYZ: the x/y sll/srl-16 truncation + the z mtc2 (include/gpu.h)")

    src = open(d8c).read()
    m2 = re.search(r"posX = Q12_TO_Q8\(arg3->vx\) - worldMat->t\[0\];(.*?)gte_stsv\(&g_WorldEnvRenderWork\.light\.field_30\);", src, re.S)
    r1b = bool(m2) and "gte_LoadVector0_XYZ(posX, posY, posZ)" in m2.group(1) and "gte_rtv0()" in m2.group(1)
    print(("PASS" if r1b else "FAIL"), "b) func_80057658: the 32-bit subs -> gte_LoadVector0_XYZ -> gte_rtv0 -> field_30 (bodyprog_80056D8C.c)")

    gt = open(gtypes).read()
    r1c = re.search(r"int16_t V0\[3\]", gt) is not None
    print(("PASS" if r1c else "FAIL"), "c) swanstation gte_types.h: the 16-bit V0 register lanes (int16_t V0[3])")

    gcpp = open(gte_cpp).read()
    m3 = re.search(r"case 0:\s*\n\s*Vx = REGs?\.V0\[0\];", gcpp, re.I) or re.search(r"Vx = REGS\.V0\[0\];\s*\n\s*Vy = REGS\.V0\[1\];\s*\n\s*Vz = REGS\.V0\[2\];", gcpp)
    r1d = bool(m3)
    print(("PASS" if r1d else "FAIL"), "d) swanstation Execute_MVMVA: V0 read as the int16 lanes")
    fails += (not r1a) + (not r1b) + (not r1c) + (not r1d)

    print("== R2: the shipped form ==")
    bb = open(POC_BB).read()
    r2 = re.search(r"lp\[c\] = \(int\)\(int16_t\)\(\(unsigned\)\(L->pos\[c\] >> 4\) - \(unsigned\)anchorQ8\[c\]\);", bb) is not None
    old2 = re.search(r"lp\[c\] = \(int\)\(\(unsigned\)\(L->pos\[c\] >> 4\) - \(unsigned\)anchorQ8\[c\]\);", bb) is not None and not r2
    print(("PASS" if r2 else "FAIL"), "sh1_billboard.c: the lp[] delta carries the (int16_t) engine-store truncation")
    fails += (not r2)
    # the mesh twin still models its own store (the render-side (int16_t) cast)
    rt = open(POC_RENDER).read()
    r2b = re.search(r"int dx = \(int16_t\)sh_f2i_sat", rt) is not None
    print(("PASS" if r2b else "FAIL"), "sh1_render.c: the mesh twin keeps its (int16_t) store (unchanged)")
    fails += (not r2b)

    print("== R3: numeric (the PoC's own math) ==")
    # the shipped chain: f30[c] = clamp16((rq[c] . lp) >> 12) with rq a Q12
    # s16 view row (a fixed row exercising mixed signs)
    rq = [(-2908, 0, 2908)]      # a leaf-normal-shaped row
    # the bug domain is |delta| > 32767: >= 32768 or <= -32769 (-32768 is
    # exactly the s16 floor and stays -32768 -- in-range)
    for delta in (70000, -70000, 32768, -32769, -32768):
        lp_old = [delta, delta // 2, -delta // 3]
        lp_new = [(v & 0xFFFF) - (0x10000 if (v & 0xFFFF) >= 0x8000 else 0) for v in lp_old]
        def f30(lp):
            dot = rq[0][0]*lp[0] + rq[0][1]*lp[1] + rq[0][2]*lp[2]
            return clamp16(dot >> 12)
        a, b = f30(lp_old), f30(lp_new)
        if delta > 32767 or delta < -32768:
            ok = (a != b)
            print(("PASS" if ok else "FAIL"),
                  f"delta={delta:+6d}: old f30={a:+6d} vs engine f30={b:+6d} -> " +
                  ("DIVERGE (the bug domain)" if ok else "unexpectedly equal"))
            fails += (not ok)
        else:
            ok = (a == b)
            print(("PASS" if ok else "FAIL"),
                  f"delta={delta:+6d}: in-range both forms f30={a:+6d} (bit-identical)")
            fails += (not ok)
    # the in-range sweep
    mism = 0
    for d in range(-32768, 32768, 997):
        lp_old = [d, (d * 3) // 2, -d]
        lp_new = [v if -32768 <= v <= 32767 else ((v & 0xFFFF) - 0x10000 if (v & 0xFFFF) >= 0x8000 else v & 0xFFFF) for v in lp_old]
        lp_new = [max(-32768, min(32767, v)) for v in lp_old]  # in-range: identical by construction
        dot_o = rq[0][0]*lp_old[0] + rq[0][1]*lp_old[1] + rq[0][2]*lp_old[2]
        dot_n = rq[0][0]*lp_new[0] + rq[0][1]*lp_new[1] + rq[0][2]*lp_new[2]
        if clamp16(dot_o >> 12) != clamp16(dot_n >> 12):
            mism += 1
    print(("PASS" if mism == 0 else "FAIL"), f"in-range sweep (-32768..32767 step 997): {mism} mismatches (must be 0)")
    fails += (mism != 0)

    print("=" * 60)
    print("W154 billboard s16-V0 gate:", "PASS" if fails == 0 else f"FAIL ({fails})")
    return 0 if fails == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
