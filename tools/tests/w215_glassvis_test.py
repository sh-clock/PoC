#!/usr/bin/env python3
"""w215_glassvis_test.py — the W215-GLASSVIS gate: the glass BREAK VISUAL
driven from the cutscene driver walk (the W178 CS-P audit's D.3 fix).

THE LAW (verified live at the decomp @ae9ba34f3, every cite re-read):
  sharedFunc_800CCB8C_0_s01 (glass.c:32-158, the header comment :28-30
  "Glass-breaking particle effect? ... Called by cutscene event code")
  has EXACTLY THREE call sites in the whole decomp src/:
    map0_s01_events.c:688  (MapEvent_AirScreamerIntroCutscene case 15 --
                            the CAFE2.DMS driver, the Air Screamer dive)
    map0_s01_events.c:701  (the same fn, case 17 -- the second window)
    map7_s01_2.c:962       (func_800D8FF8 case 6 -- the Nowhere clock MAP
                            EVENT, g_MapEventFuncs[18] @map7_s01/header.c:43;
                            NOT a driver fn: the file's DMS driver is
                            func_800DAE00 :1661 (FILE_ANIM_DRIVR_DMS :1676)
                            and carries NO glass call -- the W208 glassfx
                            A11 precedent: a non-driver site is out of the
                            corpus family BY DEFINITION, never a row)
  The engine fires the break from the DRIVER CASE ONLY -- no room-level
  path exists. The rows own the cutscene path; the fixed-tick room
  stand-in (the W117 event clock, ticks 227/253) must NOT also fire
  (the DOUBLE-FIRE question) and a glass-less driver of the same room
  (CAFE.DMS in the cafe) fires NOTHING (MapEvent_CafeCutscene
  :140/:174 has no glass call).

Layers:
  A  the decomp law (live reads: the consts, the calls, the census, the
     Q12 truncation law fixed_point.h:30-31, the clock scoping, the CAFE
     no-fire law) -- passes on pristine main too (the decomp's own truth)
  B  the generated rows (driver_semantics.json CAFE2 == the A-layer
     re-derivation; the compiled k_semCGlassBreaks; the module table
     parity; the other 43 drivers' no-rows verdict; the embed writer)
  C  the wiring (the walk dispatch, the hold arm, the double-fire
     stand-down, the dump path tick, the embed field + loader)
  D  the E2E (the real walks, the canonical fleet form):
       D1 the CAFE2 dump walk -- EXACTLY 2 breaks at steps 15/17, the
          exact Q12 args in the trace, NO stand-in fire (the double-fire
          suppression), and the dump path's own family tick (W178 C.2)
       D2 the live-with-room walk (THRFF03, the staged MAP0_S01 + Glass
          room) -- the rows fire inside the MODULE (the live consume)
       D3 the CAFE negative (the same room) -- NOTHING fires: the
          engine's own law (a walk firing the room stand-in is the
          engine violation -- the CAFE fix, gate-leg D3)
       D4 the plain no-cutscene render -- the stand-in KEEPS firing at
          its event tick (the coexistence law's other half: the
          stand-in's home is the no-walk preview ONLY)
  E  the embed one-room proof (the W208 D6 recipe): a REAL writer run on
     a THR0006-shaped GLB -- glassBreaks lands in the CAFE2 driver node,
     the BIN chunk md5 unchanged, idempotent. The fixture GLB is a
     SYNTHESIZED minimal container (the sandbox's 13-room corpus lacks
     THR0006 -- the W214 wipe; the real-corpus re-embed is the
     coordinator's roll-out step, the W208 precedent) -- disclosed.
  F  the compiled-header regen idempotence (gen_cutscene_drivers.py
     byte-identical; the JSON's own idempotence is the battery's
     section 10, tools/tests/driver_semantics_test.py)

DISCRIMINATION (proven on pristine main): B fails (no rows), C fails
(no wiring), D1/D2/D4 fail (no breaks / no module fire / no beacon),
E fails (no writer field) -- the A layer + F pass there by design (the
decomp's own truth / the generator invariants; the W208 precedent).
"""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools"))

DEC = os.environ.get("SH1_DECOMP", "")
if not DEC:
    for _c in ("/home/z/my-project/silent-hill-decomp",
              "/home/z/my-project/repos/silent-hill-decomp"):
        if os.path.isdir(_c):
            DEC = _c
            break
BIN = os.environ.get("FOG_POC_BIN", os.path.join(REPO, "fog_poc"))
SEM = os.path.join(REPO, "tools", "driver_semantics.json")
THRFF03 = os.path.join("/home/z/my-project/work/corpus/glbs_all",
                       "THRFF03.glb")

fails = []
passes = 0


def ok(msg, cond, extra=""):
    global passes
    if cond:
        passes += 1
        print("  ok  %s" % msg)
    else:
        fails.append(msg)
        print("  FAIL %s%s" % (msg, (" -- " + extra) if extra else ""))


def q12(x):
    """TO_FIXED(x, 12) = (s32)((x) * (1 << 12)) -- the C cast truncates
    toward ZERO (fixed_point.h:30-31): Q12(0.8f) = 3276 NOT 3277."""
    return int(x * 4096.0)


# ---------------------------------------------------------------- A
def layer_a():
    print("== A. the decomp law (live reads @%s) ==" % DEC)
    if not os.path.isdir(DEC):
        print("  SKIP -- the decomp root absent (the law legs need it)")
        return
    ev = os.path.join(DEC, "src/maps/map0_s01/map0_s01_events.c")
    m7 = os.path.join(DEC, "src/maps/map7_s01/map7_s01_2.c")
    glass = os.path.join(DEC, "src/maps/common/particles/glass.c")
    fp = os.path.join(DEC, "include/bodyprog/math/fixed_point.h")

    # A1 -- the truncation law itself
    fp_txt = open(fp).read()
    ok("A1 TO_FIXED = (s32)((x) * (1 << shift)) -- the C-cast floor law "
       "(fixed_point.h:30-31)",
       "#define TO_FIXED(x, shift)" in fp_txt and
       "(s32)((x) * (1 << (shift)))" in fp_txt)
    # the gate's own re-derivation (the exact ints the engine passes)
    ok("A1b the Q12 truncation table (C-cast toward zero)",
       q12(0.8) == 3276 and q12(-1.4) == -5734 and q12(267.7) == 1096499
       and q12(0.3) == 1228 and q12(273.9) == 1121894
       and q12(2.5) == 10240 and q12(0.05) == 204 and q12(0.6) == 2457
       and q12(0.4) == 1638 and q12(0.1) == 409 and q12(3.0) == 12288
       and q12(0.08) == 327 and q12(0.058) == 237)

    ev_txt = open(ev).read()
    ev_lines = ev_txt.splitlines()

    # A2 -- the six const VECTOR3 decls (the file-level block :570-575)
    def decl(n):
        for i, l in enumerate(ev_lines):
            if l.startswith("const VECTOR3 %s " % n):
                m = re.findall(r"Q12\((-?[\d.]+)f?\)", l)
                return (i + 1, [q12(float(v)) for v in m]) if m else None
        return None
    d1c, d28 = decl("D_800CCA1C"), decl("D_800CCA28")
    d40, d4c = decl("D_800CCA40"), decl("D_800CCA4C")
    ok("A2 the pane/normal consts (map0_s01_events.c:570-571): "
       "D_800CCA1C=(3276,-5734,1096499) D_800CCA28=(1228,-5734,1096499)",
       d1c is not None and d1c[0] == 570 and d28 is not None and d28[0] == 571
       and d1c[1] == [3276, -5734, 1096499]
       and d28[1] == [1228, -5734, 1096499])
    ok("A2b the second window (map0_s01_events.c:573-574): "
       "D_800CCA40=(3276,-5734,1121894) D_800CCA4C=(1228,-5734,1121894)",
       d40 is not None and d40[0] == 573 and d4c is not None and d4c[0] == 574
       and d40[1] == [3276, -5734, 1121894]
       and d4c[1] == [1228, -5734, 1121894])

    # A3/A4 -- the two calls, verbatim
    call15 = ("sharedFunc_800CCB8C_0_s01(&D_800CCA1C, &D_800CCA28, "
              "Q12(2.5f), Q12(0.05f), Q12(0.6f), Q12(0.4f), Q12(0.1f), 0);")
    call17 = ("sharedFunc_800CCB8C_0_s01(&D_800CCA40, &D_800CCA4C, "
              "Q12(3.0f), Q12(0.08f), Q12(0.4f), Q12(0.4f), Q12(0.058f), 0);")
    ln15 = [i + 1 for i, l in enumerate(ev_lines) if call15 in l]
    ln17 = [i + 1 for i, l in enumerate(ev_lines) if call17 in l]
    ok("A3 the case-15 call verbatim @ map0_s01_events.c:688", ln15 == [688],
       str(ln15))
    ok("A4 the case-17 call verbatim @ map0_s01_events.c:701", ln17 == [701],
       str(ln17))
    # the case labels + the immediate increments (the once-per-visit law)
    ok("A4b the cases advance the same tick (:687/:690, :700/:704)",
       ev_lines[686].strip() == "case 15:" and
       "SysWork_StateStepIncrement(0);" in ev_lines[689] and
       ev_lines[699].strip() == "case 17:" and
       "SysWork_StateStepIncrement(0);" in ev_lines[703])

    # A5 -- the WHOLE-CORPUS census: exactly three call sites in src/
    n_sites = 0
    for root, _dirs, files in os.walk(os.path.join(DEC, "src")):
        for f in files:
            if not f.endswith(".c"):
                continue
            txt = open(os.path.join(root, f), errors="replace").read()
            n_sites += len(re.findall(
                r"\bsharedFunc_800CCB8C_0_s01\s*\(", txt))
    n_sites -= 1   # the definition itself (glass.c:32)
    ok("A5 the whole-decomp census: exactly THREE call sites "
       "(map0 :688/:701 + the map7 clock event :962)", n_sites == 3,
       "found %d" % n_sites)

    # A6 -- the clock event scoping (a MAP EVENT, not a driver)
    m7_txt = open(m7, errors="replace").read()
    m7_lines = m7_txt.splitlines()
    fn_line = [i + 1 for i, l in enumerate(m7_lines)
               if l.startswith("void func_800D8FF8")]
    glass_line = [i + 1 for i, l in enumerate(m7_lines)
                  if "sharedFunc_800CCB8C_0_s01(" in l]
    ok("A6 the Nowhere clock site map7_s01_2.c:962 sits inside "
       "func_800D8FF8 (:891)", fn_line == [891] and glass_line == [962],
       "%s %s" % (fn_line, glass_line))
    hdr = os.path.join(DEC, "src/maps/map7_s01/header.c")
    hdr_txt = open(hdr, errors="replace").read()
    ok("A6b func_800D8FF8 is a g_MapEventFuncs entry "
       "(map7_s01/header.c:43) -- a MAP EVENT, never a driver row",
       "func_800D8FF8," in hdr_txt)
    drv_line = [i + 1 for i, l in enumerate(m7_lines)
                if l.startswith("void func_800DAE00")]
    ok("A6c the file's DMS driver func_800DAE00 (:1661, "
       "FILE_ANIM_DRIVR_DMS :1676) has NO glass call",
       drv_line == [1661] and
       len(re.findall(r"\bsharedFunc_800CCB8C_0_s01\s*\(", m7_txt)) == 1
       and "Fs_QueueStartRead(FILE_ANIM_DRIVR_DMS" in m7_txt)
    m7s02 = os.path.join(DEC, "src/maps/map7_s02/map7_s02_2.c")
    s02_txt = open(m7s02, errors="replace").read()
    ok("A6d the S02 twin (func_800E0CB4, the DRIVR family) has no glass "
       "call either", "sharedFunc_800CCB8C_0_s01(" not in s02_txt)

    # A7 -- CAFE's own driver never calls the family (the no-fire law)
    fn_cafe = [i + 1 for i, l in enumerate(ev_lines)
               if l.startswith("void MapEvent_CafeCutscene")]
    ok("A7 CAFE's driver MapEvent_CafeCutscene (:140, loads "
       "FILE_ANIM_CAFE_DMS :174) never calls the glass family -- a walk "
       "firing the room stand-in is the engine violation",
       fn_cafe == [140] and ev_txt.count("sharedFunc_800CCB8C_0_s01(") == 2
       and "Fs_QueueStartRead(FILE_ANIM_CAFE_DMS" in ev_txt)

    # A8 -- the glass family's own header comment + signature
    gl_txt = open(glass, errors="replace").read()
    ok("A8 glass.c:28-32 -- the 'Called by cutscene event code' header "
       "comment + the 8-arg signature",
       "Called by cutscene event code" in gl_txt and
       "void sharedFunc_800CCB8C_0_s01(VECTOR* arg0, VECTOR* arg1, "
       "s16 arg2, s32 arg3, s16 arg4, s16 arg5, s32 arg6, s32 arg7)"
       in gl_txt)


# ---------------------------------------------------------------- B
def layer_b():
    print("== B. the generated rows (the JSON + the compiled table + the "
          "module parity) ==")
    if not os.path.isfile(SEM):
        print("  SKIP -- %s absent (run the canonical regen)" % SEM)
        return
    sem = json.load(open(SEM))
    drivers = sem["drivers"]

    # B1 -- exactly one driver carries rows
    with_rows = sorted(n for n, e in drivers.items()
                       if e.get("glassBreaks"))
    ok("B1 exactly ONE driver carries glassBreaks rows: CAFE2",
       with_rows == ["CAFE2"], str(with_rows))
    rows = drivers.get("CAFE2", {}).get("glassBreaks", [])

    # B2/B3 -- the exact args (the A-layer re-derivation)
    want = [
        dict(step=15, fnGroup=0, overlay="MAP0_S01", breakIdx=0, slot=0,
             oxQ12=3276, oyQ12=-5734, ozQ12=1096499,
             nxQ12=1228, nyQ12=-5734, nzQ12=1096499,
             forceQ12=10240, sizeQ12=204, halfWQ12=2457, halfHQ12=1638,
             gridQ12=409),
        dict(step=17, fnGroup=0, overlay="MAP0_S01", breakIdx=1, slot=0,
             oxQ12=3276, oyQ12=-5734, ozQ12=1121894,
             nxQ12=1228, nyQ12=-5734, nzQ12=1121894,
             forceQ12=12288, sizeQ12=327, halfWQ12=1638, halfHQ12=1638,
             gridQ12=237),
    ]
    for i, w in enumerate(want):
        r = rows[i] if i < len(rows) else {}
        got = {k: r.get(k) for k in w}
        ok("B%d CAFE2 row %d == the decomp verbatim (%s)" %
           (2 + i, i, "step %d: pane/normal/force/size/halfW/halfH/grid/"
            "slot" % w["step"]), got == w,
           "got %s" % sorted(got.items()))
    # the provenance: the const initializers (the W208 sfxPosNamed order)
    have2 = len(rows) == 2
    ok("B4 the positions resolve through the const VECTOR3 initializers "
       "(map0_s01_events.c:570/:571/:573/:574 -- the W208 named-const "
       "law; no BIN fallback needed)",
       have2 and
       all("const VECTOR3 initializer" in
           (rows[i].get("oxSource") or "") and
           "const VECTOR3 initializer" in
           (rows[i].get("nxSource") or "") for i in range(len(rows)))
       and "map0_s01_events.c:570" in (rows[0].get("oxSource") or "")
       and "map0_s01_events.c:574" in (rows[1].get("nxSource") or ""))
    ok("B4b the cites: the calls' own lines (:688/:701)",
       have2 and
       rows[0].get("cite", "").endswith("case 15)") and
       "map0_s01_events.c:688" in rows[0].get("cite", "") and
       "map0_s01_events.c:701" in rows[1].get("cite", ""))

    # B5 -- the compiled table (k_semCGlassBreaks + the CAFE2 binding)
    hdr = open(os.path.join(REPO, "src/sh1_dms_dr_tab.h")).read()
    tab = re.search(r"static const Sh1SemCGlassBreak k_semCGlassBreaks"
                    r"\[\]\s*=\s*\{(.*?)\};", hdr, re.S)
    got_tab = []
    if tab:
        # flatten: 2 rows x 16 fields
        nums = [int(v) for v in re.findall(r"-?\d+", tab.group(1))]
        got_tab = [nums[i * 16:(i + 1) * 16] for i in range(len(nums) // 16)]
    exp_tab = [[w["step"], w["fnGroup"], 0, w["breakIdx"], w["slot"],
                w["oxQ12"], w["oyQ12"], w["ozQ12"], w["nxQ12"],
                w["nyQ12"], w["nzQ12"], w["forceQ12"], w["sizeQ12"],
                w["halfWQ12"], w["halfHQ12"], w["gridQ12"]]
               for w in want]
    ok("B5 the compiled k_semCGlassBreaks == the JSON rows (2 rows, the "
       "16 fields verbatim)", got_tab == exp_tab,
       "got %s" % got_tab)
    cafe2 = [l for l in hdr.splitlines() if '"CAFE2"' in l and
             "k_semCDisp" in l]
    ok("B5b the CAFE2 driver binds k_semCGlassBreaks + 0, 2",
        len(cafe2) == 1 and "k_semCGlassBreaks + 0, 2" in cafe2[0])
    ok("B5c the struct + the family comment (the clock-event scoping "
       "carried into the table's own law text)",
        "int16_t step, fnGroup, overlay, breakIdx," in hdr and
        "int32_t oxQ12, oyQ12, ozQ12;" in hdr and
        "Sh1SemCGlassBreak;" in hdr and
        "NON-driver map event" in hdr)

    # B6 -- the module table parity (the runtime hand fires the module's
    # OWN verbatim table -- the row args must BE the table's values)
    gsrc = open(os.path.join(REPO, "src/sh1_glass.c")).read()
    tab0 = re.search(r"kGlassBreakMap0S01\[2\]\s*=\s*\{(.*?)\};",
                     gsrc, re.S)
    ok("B6 the module's kGlassBreakMap0S01 exists (the verbatim table)",
        tab0 is not None)
    if tab0:
        pairs = re.findall(r"GLASS_Q12F\((-?[\d.]+)f?\)", tab0.group(1))
        flat = [q12(float(v)) for v in pairs]
        # row 0/row 1: o(3) + n(3) + force,size,halfW,halfH,grid (5) each
        row0 = dict(oxQ12=flat[0], oyQ12=flat[1], ozQ12=flat[2],
                    nxQ12=flat[3], nyQ12=flat[4], nzQ12=flat[5],
                    forceQ12=flat[6], sizeQ12=flat[7], halfWQ12=flat[8],
                    halfHQ12=flat[9], gridQ12=flat[10])
        row1 = dict(oxQ12=flat[11], oyQ12=flat[12], ozQ12=flat[13],
                    nxQ12=flat[14], nyQ12=flat[15], nzQ12=flat[16],
                    forceQ12=flat[17], sizeQ12=flat[18], halfWQ12=flat[19],
                    halfHQ12=flat[20], gridQ12=flat[21])
        jrow0 = {k: (rows[0].get(k) if rows else None) for k in row0}
        jrow1 = {k: (rows[1].get(k) if len(rows) > 1 else None)
                 for k in row1}
        ok("B6b the module table == the rows (the walk's hand fires the "
           "verbatim break table -- byte-equal args)",
           row0 == jrow0 and row1 == jrow1,
           "module %s/%s vs rows %s/%s" % (row0, row1, jrow0, jrow1))

    # B7 -- the other 43 drivers: no rows (the census verdict)
    n_drivers = len(drivers)
    ok("B7 the other %d drivers carry NO glassBreaks rows (the "
       "800CCB8C sweep verdict)" % (n_drivers - 1),
       n_drivers >= 44 and
       sum(1 for n, e in drivers.items() if e.get("glassBreaks")) == 1 and
       all(not e.get("glassBreaks") for n, e in drivers.items()
           if n != "CAFE2"))

    # B8 -- the embed writer emits the field (the W208 sfxPoses data path)
    try:
        import glb_dms_embed as GE
    except ImportError:
        ok("B8 the embed writer module", False, "import failed")
        return
    fields = GE.semantics_fields("CAFE2", sem)
    gb = fields.get("glassBreaks") if isinstance(fields, dict) else None
    ok("B8 semantics_fields emits glassBreaks (2 rows, the exact args)",
       isinstance(gb, list) and len(gb) == 2 and
       gb[0].get("step") == 15 and gb[0].get("breakIdx") == 0 and
       gb[0].get("forceQ12") == 10240 and gb[1].get("step") == 17 and
       gb[1].get("breakIdx") == 1 and gb[1].get("gridQ12") == 237 and
       gb[0].get("overlay") == "MAP0_S01")
    census_src = open(os.path.join(REPO, "tools/glb_dms_embed.py")).read()
    ok("B8b family_census names glassBreaks (the embed completeness "
       "check)", '"glassBreaks"' in
       census_src[census_src.index("def family_census"):])


# ---------------------------------------------------------------- C
def layer_c():
    print("== C. the wiring (the walk fire + the double-fire resolution "
          "+ the dump path) ==")
    dms = open(os.path.join(REPO, "src/sh1_dms.c")).read()
    gls = open(os.path.join(REPO, "src/sh1_glass.c")).read()
    main_c = open(os.path.join(REPO, "src/sh1_main.c")).read()
    prev = open(os.path.join(REPO, "src/sh1_preview.c")).read()
    emb = open(os.path.join(REPO, "tools/glb_dms_embed.py")).read()

    ok("C1 the row struct + the loud-reject bound + the player fields",
        "Sh1DmsSemGlassBreak;" in dms and
        "#define SH1_DMS_SEM_GLASSBREAKS 4" in dms and
        "Sh1DmsSemGlassBreak semGlassBreaks[SH1_DMS_SEM_GLASSBREAKS];"
        in dms and "semGlassHoldArmed;" in dms)
    ok("C2 the GLB tab loader parses the embed's glassBreaks (the "
       "embed-first route)",
       'const JValue *gj = jarr(drv, "glassBreaks");' in dms)
    ok("C3 the reset clears the rows + re-arms the latch + the module "
       "reset (the stale PENDING clear; the HOLD survives -- the CAFE "
       "law)",
       "p->semGlassBreaksN = 0;" in dms and
       "p->semGlassHoldArmed = 0;" in dms and
       "sh1_glass_cutscene_reset();" in dms)
    ok("C4 the compiled loader copies the rows + the patch class "
       "back-fills them (every published embed predates the family)",
       "sh1_dms_sem_load_compiled" in dms and
       "sh1_dms_sem_load_glassbreaks(p, semc);" in dms and
       'if (!d || p->semGlassBreaksN > 0)' in dms)
    ok("C5 the step-entry fire (sem_glass_group) rides the case-body "
       "one-shot law (sem_enter_step)",
       "sem_glass_group(p, step);" in dms and
       "static void sem_glass_group(Sh1DmsPlayer *p, int step)" in dms and
       "sem_glass_break_apply" in dms)
    ok("C6 the walk-top hold arm (the latch; BEFORE any step dispatch)",
       "sem_glass_hold_arm(p);" in dms and
       "static void sem_glass_hold_arm(Sh1DmsPlayer *p)" in dms and
       "p->semGlassHoldArmed" in dms)
    ok("C7 the module hands: hold / break / reset / dump_tick",
        "void sh1_glass_cutscene_hold(int overlay)" in gls and
        "void sh1_glass_cutscene_break(int overlay, int breakIdx)" in gls
        and "void sh1_glass_cutscene_reset(void)" in gls and
        "void sh1_glass_cutscene_dump_tick(int stall)" in gls)
    ok("C8 the double-fire stand-down (glass_reset) + the consume belt "
        "(glass_cutscene_consume: the coexistence law, ANY armed hold)",
        "if (g_glassCsHold && g_glassCsHoldOverlay == G->overlay)"
        in gls and
        "G->breakTick = -1;" in gls and
        "static void glass_cutscene_consume(Glass *G)" in gls)
    ok("C9 the live sync consumes the pending rows (the head of every "
       "glass_sync_live / _stall -- the driver-then-family order) + the "
       "preview family block unchanged",
        "glass_cutscene_consume(G);           /* W215: the walk's "
        "pending rows */" in gls and
        "glass_sync_live(Glass *G, double t)" in gls and
        "glass_sync_live_stall(Glass *G, double t)" in gls and
        "glass_sync_live(&A->glass, A->play.t);" in prev)
    ok("C10 the dump path tick (W178 C.2 closed: the family's FIRST dump "
       "tick)",
        "sh1_glass_cutscene_dump_tick(dtQ12 > 200);" in main_c)
    ok("C11 the boot arm (ANY armed cutscene in a glass room stands the "
       "stand-in down) + the runtime re-arm",
        "if (ovr.cut && sc.sh1x.glassOverlay >= 0)" in main_c and
        "sh1_glass_cutscene_hold(sc.sh1x.glassOverlay);" in main_c and
        "sh1_glass_cutscene_hold(A->sc->sh1x.glassOverlay);" in main_c)
    ok("C12 the embed field (the writer) + the dump instance's "
       "bind-only-when-armed law (the CAFE dump ticks NOTHING)",
        '"glassBreaks": [' in emb and
        "if (g_glassCsHoldOverlay >= 0 &&" in gls and
        "if (g_glassDumpBound < 0) return;" in gls)


# ---------------------------------------------------------------- D
def _run(args, room=None, verbose=True, cuttrace=True):
    cmd = [BIN]
    if room:
        cmd += ["--glb", room]
    cmd += args
    env = dict(os.environ)
    if cuttrace:
        env["FOGPOC_CUTTRACE"] = "1"
    if verbose:
        env["FOGPOC_VERBOSE"] = "1"
    r = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, timeout=300)
    return (r.stdout or "") + (r.stderr or "")


def layer_d():
    print("== D. the E2E (the real walks, the canonical fleet form) ==")
    if not os.path.isfile(BIN):
        print("  SKIP -- build ./fog_poc first (FOG_POC_BIN can point at "
              "it)")
        return
    # D1 -- the CAFE2 dump walk (the mission's own form)
    with tempfile.TemporaryDirectory() as td:
        out = _run(["--cutscene", "input/anim/CAFE2.DMS", "--no-hud",
                    "--audio-dump", os.path.join(td, "c2.wav"),
                    "--audio-seconds", "20"])
        n = out.count("the glass broke")
        ok("D1a the CAFE2 dump walk shows EXACTLY 2 breaks (CAFE2's "
           "trace law)", n == 2, "got %d" % n)
        m15 = re.search(r"step 15: the glass broke — "
                        r"sharedFunc_800CCB8C_0_s01\(pane=\((3276, -5734,"
                        r" 1096499)\)Q12, normal=\((1228, -5734, "
                        r"1096499)\)Q12, force=10240, size=204, "
                        r"halfW=2457, halfH=1638, grid=409, slot=0\)"
                        r" \(break 0 of overlay 0", out)
        m17 = re.search(r"step 17: the glass broke — "
                        r"sharedFunc_800CCB8C_0_s01\(pane=\((3276, -5734,"
                        r" 1121894)\)Q12, normal=\((1228, -5734, "
                        r"1121894)\)Q12, force=12288, size=327, "
                        r"halfW=1638, halfH=1638, grid=237, slot=0\)"
                        r" \(break 1 of overlay 0", out)
        ok("D1b the step-15 break carries the decomp's exact Q12 args",
           m15 is not None)
        ok("D1c the step-17 break carries the decomp's exact Q12 args",
           m17 is not None)
        ns = out.count("room-stand-in break")
        ok("D1d NO fixed-tick double fire (the stand-in stood down: 0 "
           "beacons)", ns == 0, "got %d" % ns)
        nd = out.count("the walk's glassBreak row fired")
        ok("D1e the dump path ticks the family (W178 C.2: the module "
           "consumed both rows headlessly)", nd == 2, "got %d" % nd)
        hold = out.count("the glass stand-in stood down")
        ok("D1f the hold arm trace (the coexistence law made "
           "measurable)", hold >= 1, "got %d" % hold)

    # D2/D3/D4 -- the live family (the room bind as the enable)
    if not os.path.isfile(THRFF03):
        print("  SKIP D2-D4 -- %s absent (the staged room corpus; the "
              "sandbox's 13-room W207 set)" % THRFF03)
        return
    out2 = _run(["--cutscene", "input/anim/CAFE2.DMS", "--no-hud",
                 "--duration", "25",
                 "--shot", "t=25,file=/dev/null"], room=THRFF03)
    n2 = out2.count("the glass broke")
    ok("D2a the live-with-room walk (THRFF03: MAP0_S01 + Glass): exactly "
       "2 breaks", n2 == 2, "got %d" % n2)
    ok("D2b the MODULE fires both rows (the live consume path)",
       out2.count("the walk's glassBreak row fired") == 2)
    ok("D2c no double fire on the live path (0 stand-in beacons)",
       out2.count("room-stand-in break") == 0)
    mboot = re.search(r"\[glass\] enabled \(.*breaks=2 @tick (-?\d+)",
                      out2)
    ok("D2d the booted family stands the stand-in down AT BOOT "
       "(breaks=2 @tick -1)",
       mboot is not None and mboot.group(1) == "-1",
       mboot.group(0) if mboot else "no boot line")

    out3 = _run(["--cutscene", "input/anim/CAFE.DMS", "--no-hud",
                 "--duration", "30",
                 "--shot", "t=30,file=/dev/null"], room=THRFF03)
    ok("D3 the CAFE negative (the same cafe room): NOTHING fires -- "
       "the engine's own law (MapEvent_CafeCutscene never calls the "
       "family; a walk firing the room stand-in is the engine "
       "violation)",
       out3.count("the glass broke") == 0 and
       out3.count("room-stand-in break") == 0 and
       out3.count("the walk's glassBreak row fired") == 0)

    out4 = _run(["--no-hud", "--duration", "12",
                 "--shot", "t=12,file=/dev/null"], room=THRFF03)
    ok("D4 the plain no-cutscene render keeps the stand-in (the "
       "coexistence law's other half: the preview home)",
       out4.count("room-stand-in break") == 2 and
       "fired at tick 227" in out4)


# ---------------------------------------------------------------- E
def layer_e():
    print("== E. the embed one-room proof (the W208 D6 recipe; the "
          "fixture is a SYNTHESIZED minimal THR0006-shaped GLB -- the "
          "sandbox's 13-room corpus lacks the real THR0006 (the W214 "
          "wipe); the writer/validator round-trip is the proof, the "
          "real-corpus re-embed is the coordinator's roll-out) ==")
    try:
        import glb_dms_embed as GE
    except ImportError:
        ok("E0 the embed writer module", False, "import failed")
        return
    pairs, by_room = GE.dms_room_map()
    if "THR0006" not in by_room or "CAFE2" not in by_room["THR0006"]:
        ok("E0 THR0006 owns CAFE2 in the room map", False,
           str(by_room.get("THR0006")))
        return
    with tempfile.TemporaryDirectory() as td:
        glb = os.path.join(td, "THR0006.glb")
        js_b = json.dumps({"asset": {"version": "2.0"},
                           "scenes": [{"extras": {"SH1X": {}}}]}).encode()
        bin_b = b"W215-SYNTHETIC-ROOM-BIN-CHUNK"
        out = struct.pack("<III", GE.GLTF_MAGIC, 2,
                          12 + 8 + len(js_b) + 8 + len(bin_b))
        out += struct.pack("<II", len(js_b), GE.CHUNK_JSON) + js_b
        out += struct.pack("<II", len(bin_b), GE.CHUNK_BIN) + bin_b
        open(glb, "wb").write(out)
        bin_md5 = __import__("hashlib").md5(bin_b).hexdigest()
        # the REAL writer run (the same call main() makes)
        old, new, changed, report = GE.embed_room(glb, by_room["THR0006"])
        ok("E1 the writer embeds THR0006's cutscenes (incl. CAFE2)",
           changed and "CAFE2" in report[0])
        js2, bin2 = GE.read_glb(glb)
        node = (((json.loads(js2.rstrip(b" ")).get("scenes") or [{}])[0]
                 .get("extras", {}).get("SH1X") or {})
                .get("cutscenes") or {}).get("CAFE2") or {}
        drv = node.get("driver") or {}
        gb = drv.get("glassBreaks")
        ok("E2 the CAFE2 driver node carries glassBreaks (2 rows, the "
           "exact args)", isinstance(gb, list) and len(gb) == 2 and
           gb[0].get("step") == 15 and gb[0].get("forceQ12") == 10240 and
           gb[1].get("step") == 17 and gb[1].get("gridQ12") == 237 and
           gb[0].get("overlay") == "MAP0_S01")
        ok("E3 the BIN chunk is untouched (md5 verified)",
            __import__("hashlib").md5(bin2).hexdigest() == bin_md5)
        # E4 -- idempotence: the second run changes nothing
        old2, new2, changed2, _ = GE.embed_room(glb, by_room["THR0006"])
        ok("E4 the second run is IDEMPOTENT (no re-write)",
           not changed2 and old2 == new2 == os.path.getsize(glb))
        # E5 -- the walk-side consumer parses the same node (the loader
        # field is checked in C2; here the emitted node IS the loader's
        # input shape): every row the loader reads, field-for-field
        # against the JSON's own CAFE2 rows
        jrows = (json.load(open(SEM))["drivers"]
                 .get("CAFE2", {}).get("glassBreaks", [])) \
            if os.path.isfile(SEM) else []
        _E5_FIELDS = ("step", "fnGroup", "overlay", "breakIdx", "slot",
                      "oxQ12", "oyQ12", "ozQ12", "nxQ12", "nyQ12", "nzQ12",
                      "forceQ12", "sizeQ12", "halfWQ12", "halfHQ12",
                      "gridQ12")
        ok("E5 the emitted rows match the JSON rows verbatim (every "
           "loader-read field, both rows)",
           isinstance(gb, list) and len(gb) == len(jrows) == 2 and
           all(gb[i].get(k) == jrows[i].get(k)
               for i in range(len(gb)) for k in _E5_FIELDS))


# ---------------------------------------------------------------- F
def layer_f():
    print("== F. the compiled-header regen idempotence ==")
    gen2 = os.path.join(REPO, "tools", "gen_cutscene_drivers.py")
    if not os.path.isfile(gen2):
        ok("F0 the generator exists", False)
        return
    hdr = os.path.join(REPO, "src/sh1_dms_dr_tab.h")
    before = open(hdr, "rb").read()
    r = subprocess.run([sys.executable, "-I", gen2], cwd=REPO,
                       capture_output=True, text=True, timeout=600)
    after = open(hdr, "rb").read()
    ok("F1 the dr_tab regen == the committed bytes (idempotent, no "
       "drift)", r.returncode == 0 and after == before,
       r.stderr[-200:] if r.returncode else "")


def main():
    if not os.path.isdir(DEC):
        print("w215_glassvis_test.py: the decomp root not found — the A "
              "layer needs the live decomp @ae9ba34f3")
        return 1
    layer_a()
    layer_b()
    layer_c()
    layer_d()
    layer_e()
    layer_f()
    print("")
    if fails:
        print("GATE FAILED (%d failures): %s" % (len(fails),
                                                 "; ".join(fails)[:800]))
        return 1
    print("GATE PASSED (%d ok, 0 failures)" % passes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
