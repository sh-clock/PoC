#!/usr/bin/env python3
"""w154_bb_veil_gate_test.py — W154 gate: the BILLBOARD fog-veil gate is
isFogEnabled ALONE (the engine's Gfx_BillboardDraw law).

THE LAW (the decomp, read LIVE):
  - Gfx_BillboardDraw (src/bodyprog/gfx/billboard.c, the fog-veil block
    at :303): `if (worldEngWork1->isFogEnabled)` — the semi-trans G4 veil
    is emitted whenever fog is ON, with NO fog-color-nonzero test.
  - Gfx_MeshDraw (src/bodyprog/gfx/bodyprog_80056D8C.c:697-698): the mesh
    twin gates on `lightMode != None && isFogEnabled` AND then
    `if (*(s32*)&scratchData->field_380.s_0.field_C & 0xFFFFFF)` — and
    field_C IS the fog color (assigned `= g_WorldEnvRenderWork.fog.color`
    at :681). The color test is the MESH path's own.

THE BUG (pre-W154): the PoC gated the BILLBOARD veil (both the bbVeil
computation and the per-vertex application) on `fogOn && fogColNZ` —
inventing the mesh twin's color test for the billboard path, where the
engine has none. Output-neutral in the current additive veil model (a
zero fog color yields ocol = 0 -> orr = 0, same as the skip), but the
control flow diverged from the engine law and a future veil-model change
would silently inherit a gate the billboard path never had.

GATES
  R1  the decomp law, LIVE-parsed:
      a) billboard.c's veil block gates on isFogEnabled and carries NO
         fog-color test between the gate and the G4 emit;
      b) bodyprog_80056D8C.c assigns field_C = fog.color and the mesh
         STP branch tests BOTH lightMode/isFogEnabled AND field_C's RGB.
  R2  the shipped form: sh1_render.c's BILLBOARD veil sites gate on
      `if (fogOn)` alone (2 sites); the MESH site keeps
      `if (fogOn && fogColNZ)` (1 site); fogColNZ still defined.
  R3  the census: exactly one `fogOn && fogColNZ` remains (the mesh site).

Usage: python3 tools/tests/w154_bb_veil_gate_test.py   (exit 0 = PASS)
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POC_RENDER = os.path.join(ROOT, "src", "sh1_render.c")

DECOMP_CANDIDATES = [
    os.environ.get("W154_DECOMP"),
    "/home/z/my-project/silent-hill-decomp",
    "/home/z/my-project/repos/decomp",
    "/home/z/repos/silent-hill-decomp",
]

def find(rel):
    for p in DECOMP_CANDIDATES:
        if not p:
            continue
        f = os.path.join(p, rel)
        if os.path.isfile(f):
            return f
    return None

def main():
    fails = 0
    print("== R1: the decomp law, LIVE-parsed ==")
    bb = find("src/bodyprog/gfx/billboard.c")
    d8c = find("src/bodyprog/gfx/bodyprog_80056D8C.c")
    if not (bb and d8c):
        print("FAIL  decomp checkout not found (see DECOMP_CANDIDATES)")
        return 1
    bbs = open(bb).read()
    # the veil block: from the isFogEnabled gate to the G4 emit
    m = re.search(r"if \(worldEngWork1->isFogEnabled\)\s*\{(.*?)setPolyG4", bbs, re.S)
    r1a = bool(m) and ("fog.color" in m.group(1)) and ("& 0xFFFFFF" not in m.group(1))
    print(("PASS" if r1a else "FAIL"), "a) billboard.c: the veil gates on isFogEnabled; NO fog-color test before the G4 emit")
    d8 = open(d8c).read()
    r1b = ("scratchData->field_380.s_0.field_C    = g_WorldEnvRenderWork.fog.color;" in d8
           and re.search(r"lightMode != WorldEnvLightMode_None && g_WorldEnvRenderWork\.isFogEnabled\)\s*\{\s*if \(\*\(s32\*\)&scratchData->field_380\.s_0\.field_C & 0xFFFFFF\)", d8) is not None)
    print(("PASS" if r1b else "FAIL"), "b) bodyprog_80056D8C.c: field_C = fog.color; the mesh STP branch tests lightMode+isFogEnabled AND field_C RGB")
    fails += (not r1a) + (not r1b)

    print("== R2: the shipped form ==")
    rt = open(POC_RENDER).read()
    lines = rt.splitlines()
    # the billboard sites: 'if (fogOn) {' preceded within 6 lines by bbVeil context
    bb_gates = 0
    for i, l in enumerate(lines):
        if l.strip() == "if (fogOn) {":
            # the gate must actually USE bbVeil within the next 4 lines
            # (the computation site: 'int nq' + the loop; the application
            # site: 'int q = i >> 2' + the ocol stores)
            body = "\n".join(lines[i + 1:i + 13])
            if "bbVeil" in body or "int q = i >> 2" in body \
                    or "int nq = it->vcount" in body:
                bb_gates += 1
    r2a = bb_gates == 2
    print(("PASS" if r2a else "FAIL"), f"the billboard veil gates are 'if (fogOn)' alone (found {bb_gates}, expect 2)")
    fails += (not r2a)
    r2b = "const int fogColNZ" in rt
    print(("PASS" if r2b else "FAIL"), "fogColNZ still defined (the mesh site needs it)")
    fails += (not r2b)

    print("== R3: the census ==")
    n_mesh = rt.count("if (fogOn && fogColNZ) {")
    r3 = n_mesh == 1
    print(("PASS" if r3 else "FAIL"), f"exactly one 'fogOn && fogColNZ' remains (the MESH site): found {n_mesh}")
    fails += (not r3)
    # the mesh site must sit OUTSIDE the isBillboard branch: find its
    # context — it computes ocol from fogColor*fq12 (the per-vertex mesh veil)
    m2 = re.search(r"if \(fogOn && fogColNZ\) \{\s*\n\s*o->ocol\[0\] = \(R->fog->fogColor\[0\] \* fq12\) >> 12;", rt)
    r3b = bool(m2)
    print(("PASS" if r3b else "FAIL"), "the remaining gate is the per-vertex MESH veil (fogColor*fq12 form)")
    fails += (not r3b)

    print("=" * 60)
    print("W154 billboard veil-gate law:", "PASS" if fails == 0 else f"FAIL ({fails})")
    return 0 if fails == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
