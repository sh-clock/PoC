#!/usr/bin/env python3
"""W134-A6/D2 — the per-cutscene LETTERBOX CLASS table generator.

THE ENGINE LAW (docs/cutscene_map/A5_camera.md §3.2, verbatim cites):
  Screen_CutsceneCameraStateUpdate (cutscene_border.c:80-183) runs every
  game tick; when a letterbox border is drawn while SysFlag_CutsceneActive
  is NOT set, the border tick overrides the projection EVERY tick:

      vcChangeProjectionValue(SCREEN_GEOM_DIST + Q12_MULT(377 - SCREEN_GEOM_DIST, shade));  // :179-182

  The flag is set ONLY by Event_ScreenFadeCmd(..., ScreenFadeType_Cutscene-
  Borders = 3, ...) (events_util.c:251-254) or by explicit driver writes.
  Everything else -- the ScreenBorders (type 2) entry fades and the bare
  CutsceneBorder_ForceShow() calls with no flag -- RUNS THE ZOOM. Cutscenes
  with a black/white entry fade (types 0/1) never arm the border: no bars,
  no zoom (the border state machine sits at None -- its early return at
  cutscene_border.c:170-171 precedes the zoom gate at :179).

THIS SWEEP walks every DMS cutscene driver row in tools/room_cutscene_
table.json (the decomp-proven driver map), extracts the driver function's
body from the decomp source (brace-matched), and derives the presentation
state AT CUTSCENE START (the moment the DMS camera feed begins):

  arm  = the LAST border trigger before the driver's first Dms_CameraTargets-
         Get (the "Control player and camera" step, map0_s00_2.c:226-233's
         form): CutsceneBorder_ForceShow -> FORCESHOW, CutsceneBorder_FadeIn-
         Start / a type-2 or type-3 Event_ScreenFadeCmd cover -> FADEIN,
         none -> NONE. LAST-wins is the engine's own state machine law: the
         drivers re-arm the presentation across their pre-roll steps (e.g.
         AMUSE1: case 0's type-2 fade at map6_s04_2.c:2464, then case 14's
         ForceShow + flag at :2477-2478 -- the state the border machine
         actually holds when the cutscene camera starts).
  flag = a SysFlag_CutsceneActive write or a type-3 cover fade anywhere in
         the entry region (the engine writes it next to the border arm --
         e.g. map0_s00_2.c:111 ForceShow + :114 the flag write).

CONTINUATION rows (the finale chain: the row's boot function is the
PREVIOUS driver that queues the DMS as its handoff -- room_cutscene_table's
own "the boot site is the ORIGINAL queue" note) ALSO sweep the boot
function: the handoff re-arms the presentation before the next driver runs
(e.g. func_800E3390's LAST12 handoff at map7_s03_3.c:5301-5303:
Screen_FadeTimestepReset + CutsceneBorder_ForceShow + the flag write, then
Fs_QueueStartRead(FILE_ANIM_LAST12_DMS)). The effective class = the LAST
arm in handoff order (the boot fn's arm, then the driver's own entry arms).

Output: src/sh1_cutscene_border_tab.h -- the boot honors it
(sh1_raster.c's sh1_cutscene_presentation_boot + the three boot sites in
sh1_main.c: the --cutscene arm, the K_R restart, the per-shot reset).
"""
import json
import logging
import os
import re
import sys

log = logging.getLogger("gen_cutscene_border_tab")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. This tool takes no positional argv — the -v/-vv tokens are
    only counted."""
    lvl = logging.WARNING
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/silent-hill-decomp")
TAB = os.path.join(ROOT, "tools", "room_cutscene_table.json")
OUT = os.path.join(ROOT, "src", "sh1_cutscene_border_tab.h")

# the presentation triggers, with their decomp meaning
RE_FADE = re.compile(r"Event_ScreenFadeCmd\s*\(\s*(ScreenFadeCmd_Start|ScreenFadeCmd_Auto)\s*,"
                     r"\s*(true|false)\s*,\s*([0-3]|false)\s*,")
RE_FORCESHOW = re.compile(r"CutsceneBorder_ForceShow\s*\(")
RE_FADEINSTART = re.compile(r"CutsceneBorder_FadeInStart\s*\(")
RE_FADEOUTSTART = re.compile(r"CutsceneBorder_FadeOutStart\s*\(")
# the flag write: the symbolic form AND the raw-bit form (SysFlag_CutsceneActive
# == 1 << 3, game.h:78 -- the map writers use BOTH idioms; the raw form is the
# HIDDEN1 driver's own: `g_SysWork.sysFlags |= 1 << 3;` map7_s02_2.c:1837)
RE_FLAGWRITE = re.compile(r"sysFlags[^=\n]*\|=\s*(?:SysFlag_CutsceneActive|1\s*<<\s*3)")
RE_FEED = re.compile(r"Dms_CameraTargetsGet\s*\(")

def fn_body(path, fn):
    """Extract the function body (brace-matched) from a decomp source file."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError as e:
        return None, "cannot read %s (%s)" % (path, e)
    start = None
    for i, ln in enumerate(lines):
        # a definition site: the name at a statement start (column 0 form
        # "void FN(void) // 0x..." -- the decomp's uniform style)
        if re.match(r"^[A-Za-z_][\w \t]*\*?\s*\b%s\s*\(" % re.escape(fn), ln):
            # skip pure prototypes (end with ");")
            if ln.rstrip().endswith(");"):
                continue
            start = i
            break
    if start is None:
        return None, "fn %s not found in %s" % (fn, path)
    # brace-match from the first '{' after the signature
    depth = 0
    body = []
    began = False
    for i in range(start, len(lines)):
        body.append(lines[i])
        for ch in lines[i]:
            if ch == '{':
                depth += 1
                began = True
            elif ch == '}':
                depth -= 1
        if began and depth == 0:
            return (start + 1, "".join(body)), None
    return None, "fn %s braces unbalanced in %s" % (fn, path)

def sweep_fn(path, fn):
    """All presentation triggers (with absolute lines) in one function."""
    body, err = fn_body(path, fn)
    if body is None:
        return None, err
    firstLine, text = body
    lines = text.split("\n")
    feedLine = None       # the first DMS feed line (absolute, 1-based)
    trig = []             # (absLine, kind, detail, raw)
    for i, ln in enumerate(lines):
        absL = firstLine + i
        if RE_FEED.search(ln) and feedLine is None:
            feedLine = absL
        m = RE_FADE.search(ln)
        if m:
            trig.append((absL, "fade", (m.group(1), m.group(2), m.group(3)), ln.strip()))
        if RE_FORCESHOW.search(ln):
            trig.append((absL, "forceshow", None, ln.strip()))
        if RE_FADEINSTART.search(ln):
            trig.append((absL, "fadeinstart", None, ln.strip()))
        if RE_FADEOUTSTART.search(ln):
            trig.append((absL, "fadeoutstart", None, ln.strip()))
        if RE_FLAGWRITE.search(ln):
            trig.append((absL, "flag", None, ln.strip()))
    return {"firstLine": firstLine, "feedLine": feedLine, "trig": trig,
            "nLines": len(lines)}, None

def arm_of(kind, detail):
    """One trigger -> its border-arm effect (None = not an arm)."""
    if kind == "forceshow":
        return "FORCESHOW"
    if kind == "fadeinstart":
        return "FADEIN"
    if kind == "fadeoutstart":
        return "RETRACT"
    if kind == "fade":
        cmd, out, typ = detail
        if out == "true" and typ in ("2", "3"):
            return "FADEIN"      # Event_ScreenFadeCmd's border cover form
    return None

def classify(sw, whole_body=False):
    """One function's presentation class.

    whole_body=True (the continuation/handoff sweep): the function's LAST
    border arm anywhere is the state it leaves the border machine in at
    the handoff. whole_body=False (the driver's entry sweep): only the
    triggers BEFORE the driver's own DMS feed count (the pre-roll)."""
    feed = sw["feedLine"]
    entry = sw["trig"] if whole_body else \
        [t for t in sw["trig"] if feed is None or t[0] < feed]
    flag = 0
    for (ln, kind, detail, raw) in entry:
        if kind == "flag":
            flag = 1
        elif kind == "fade" and detail[1] == "true" and detail[2] == "3":
            flag = 1                      # events_util.c:251-254 (type 3 sets it)
    arms = []
    for (ln, kind, detail, raw) in entry:
        a = arm_of(kind, detail)
        if a:
            arms.append((ln, a, raw))
    if arms:
        # the LAST border arm is the state at the handoff / camera start
        armLine, arm, cite = arms[-1][0], arms[-1][1], arms[-1][2]
        if arm == "RETRACT":
            arm, armLine, cite = "NONE", armLine, cite
    else:
        arm, armLine, cite = "NONE", None, None
    if arm == "NONE":
        flag = 0                          # no border -> the flag is moot
    return arm, flag, armLine, cite

def main():
    _log_setup(sys.argv[1:])
    tab = json.load(open(TAB, encoding="utf-8"))
    rows, seen, conflicts = [], {}, []
    for ov in sorted(tab["overlays"].keys()):
        for r in tab["overlays"][ov]:
            dms = r["dms"].split(".")[0].upper()      # OPEN.DMS -> OPEN
            drv = r["driver"].split(":")[-1].split("+")[0].strip()
            boot = r["boot"]["fn"]
            # the decomp source path: the row's own citations carry it
            src = None
            for c in r.get("citations", []):
                m = re.match(r"(src/maps/[\w/]+\.(c|h)):(\d+)", c)
                if m and os.path.exists(os.path.join(DECOMP, m.group(1))):
                    src = m.group(1)
                    break
            if src is None:
                log.warning("%s (%s): no decomp source in citations",
                            dms, r["driver"])
                continue
            sw, err = sweep_fn(os.path.join(DECOMP, src), drv)
            if sw is None:
                log.warning("%s (%s): %s", dms, drv, err)
                continue
            arm, flag, armLine, cite = classify(sw)
            # the CONTINUATION handoff: the boot fn (when different) is the
            # previous driver whose last arm + flag ride into this DMS
            hArm, hFlag, hLine = "NONE", 0, None
            if boot != drv:
                hsw, herr = sweep_fn(os.path.join(DECOMP, src), boot)
                if hsw is not None:
                    hArm, hFlag, hLine, _ = classify(hsw, whole_body=True)
            if arm == "NONE" and hArm != "NONE":
                arm, flag, armLine = hArm, (hFlag or flag), hLine
            if arm == "NONE":
                flag = 0
            row = {"dms": dms, "overlay": ov, "driver": drv, "boot": boot,
                   "driverList": [f.strip() for f in
                                  r["driver"].split(":")[-1].split("+")],
                   "arm": arm, "flag": flag, "src": src, "armLine": armLine,
                   "ownArm": arm}
            rows.append(row)
            if dms in seen:
                prev = seen[dms]
                if (prev["arm"], prev["flag"]) != (arm, flag):
                    conflicts.append((dms, prev, row))
                # first row wins (the primary driver); keep its class
            else:
                seen[dms] = row

    # THE FINALE CHAIN INHERITANCE: a row whose own driver and boot fn BOTH
    # carry no border arm still INHERITS the presentation the chain armed --
    # the engine's border state machine + SysFlag_* persist across the
    # driver handoffs (nothing between resets them; the handoffs re-arm
    # through small helpers, e.g. func_800E3B6C at map7_s03_3.c:5540-5542's
    # own ForceShow+flag). Two fixed-point rules:
    #   (1) lookback: my boot fn is some row's DRIVER fn -> that row's class
    #       (LAST3's boot E4714 = LAST12's driver);
    #   (2) shared driver fn: another row driven by MY driver fn has a class
    #       (ENDAB shares func_800E787C with ENDAA; the fn's own body arms
    #       once and the state rides into its later phase).
    for _ in range(8):
        changed = False
        for dms in list(seen.keys()):
            r = seen[dms]
            if r["arm"] != "NONE":
                continue
            for other in seen.values():
                if other is r or other["arm"] == "NONE":
                    continue
                hit = (r["boot"] in other["driverList"]) or \
                      (set(r["driverList"]) & set(other["driverList"]))
                if hit:
                    r["arm"], r["flag"] = other["arm"], other["flag"]
                    r["armLine"], r["src"] = other["armLine"], other["src"]
                    changed = True
                    break
        if not changed:
            break
    # ---- the report -----------------------------------------------------
    order = ["NONE", "FORCESHOW", "FADEIN"]
    counts = {a: sum(1 for r in seen.values() if r["arm"] == a) for a in order}
    log.info("drivers swept: %d rows -> %d distinct DMS", len(rows),
             len(seen))
    log.info("class counts: %s", counts)
    log.info("flag-set rows: %d",
             sum(1 for r in seen.values() if r["flag"]))
    for dms in sorted(seen.keys()):
        r = seen[dms]
        cite = "%s:%d" % (r["src"], r["armLine"]) if r["armLine"] else "(no border)"
        log.debug("%-8s arm=%-9s flag=%d  %s", r["dms"], r["arm"],
                  r["flag"], cite)
    for (dms, a, b) in conflicts:
        log.warning("CONFLICT %s: %s(%s) vs %s(%s)", dms, a["driver"],
                     a["arm"], b["driver"], b["arm"])
    emit(seen)
    return seen, rows

ARM_CODE = {"NONE": 0, "FORCESHOW": 1, "FADEIN": 2}

def emit(seen):
    """Write src/sh1_cutscene_border_tab.h (the boot class table)."""
    lines = []
    lines.append("/* GENERATED by tools/gen_cutscene_border_tab.py from")
    lines.append(" * tools/room_cutscene_table.json + the decomp map sources")
    lines.append(" * (%s/src/maps) -- do not edit by hand; regenerate" % DECOMP)
    lines.append(" * instead.")
    lines.append(" *")
    lines.append(" * W134-A6/D2: the per-cutscene LETTERBOX CLASS at cutscene")
    lines.append(" * start -- the engine's own flag law (A5_camera.md 3.2):")
    lines.append(" *   CutsceneBorder_ForceShow()/FadeInStart() arms the border;")
    lines.append(" *   SysFlag_CutsceneActive is set by the type-3 fade form")
    lines.append(" *   (events_util.c:251-254) or the driver's explicit write")
    lines.append(" *   (map0_s00_2.c:114); while a border draws WITHOUT the flag")
    lines.append(" *   the border tick runs the projection zoom every tick")
    lines.append(" *   (cutscene_border.c:179-182, SCREEN_GEOM_DIST->377);")
    lines.append(" *   with the flag the DMS projection stands (vc_main.c:314).")
    lines.append(" *   arm NONE = the driver never arms a border at entry (no")
    lines.append(" *   bars, no zoom; the engine's black/reveal entry fades).")
    lines.append(" *")
    lines.append(" * The sweep: the LAST border trigger before the driver's first")
    lines.append(" * Dms_CameraTargetsGet (the pre-roll steps re-arm -- AMUSE1:")
    lines.append(" * type-2 at map6_s04_2.c:2464 then ForceShow+flag at :2477),")
    lines.append(" * the flag over the whole entry region (matched in BOTH write")
    lines.append(" * idioms -- symbolic `|= SysFlag_CutsceneActive` and the raw")
    lines.append(" * bit `|= 1 << 3`, the same flag, game.h:78; HIDDEN1's raw")
    lines.append(" * write sits next to its ForceShow, map7_s02_2.c:1837); the")
    lines.append(" * finale continuation rows inherit the chain head's arm (the")
    lines.append(" * border state + the flag persist across the driver handoffs")
    lines.append(" * -- func_800E3390's LAST12 handoff at map7_s03_3.c:5301-5303).")
    lines.append(" *")
    lines.append(" * The sweep's verdict over the 44-DMS corpus: 43/44 letterboxed")
    lines.append(" * entries SET the flag, NURSE2 arms no border at all -- the")
    lines.append(" * engine's no-flag zoom sites (the 31 ScreenBorders census,")
    lines.append(" * A5_camera.md 3.2) are room-entry fades + non-DMS scripted")
    lines.append(" * cutscenes, NOT DMS entries (the open-Q1 per-driver answer).")
    lines.append(" * Per-row cite = the decomp site of the border arm (the flag")
    lines.append(" * write sits next to it when the row is flag-set).")
    lines.append(" */")
    lines.append("#ifndef SH1_CUTSCENE_BORDER_TAB_H")
    lines.append("#define SH1_CUTSCENE_BORDER_TAB_H")
    lines.append("")
    lines.append("enum {")
    lines.append("    CUTBORDER_NONE = 0,     /* no bars at cutscene start      */")
    lines.append("    CUTBORDER_FORCESHOW = 1, /* CutsceneBorder_ForceShow snap  */")
    lines.append("    CUTBORDER_FADEIN = 2    /* FadeInStart / the type-2/3 fade */")
    lines.append("};")
    lines.append("")
    lines.append("typedef struct {")
    lines.append("    const char *dms;    /* the .DMS base name (OPEN, HIDDEN1)    */")
    lines.append("    int8_t      arm;    /* CUTBORDER_* -- the border arm at start */")
    lines.append("    int8_t      flag;   /* SysFlag_CutsceneActive set at start    */")
    lines.append("    const char *cite;   /* the decomp file:line of the arm        */")
    lines.append("} Sh1CutsceneBorderRow;")
    lines.append("")
    lines.append("static const Sh1CutsceneBorderRow k_cutsceneBorderTab[] = {")
    for dms in sorted(seen.keys()):
        r = seen[dms]
        cite = "%s:%d" % (r["src"], r["armLine"]) if r["armLine"] else "no-border"
        lines.append('    { "%s", %d, %d, "%s" },' %
                     (r["dms"], ARM_CODE[r["arm"]], r["flag"], cite))
    lines.append("    { NULL, 0, 0, NULL }")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* SH1_CUTSCENE_BORDER_TAB_H */")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log.info("wrote %s (%d rows)", OUT, len(seen))

if __name__ == "__main__":
    main()
