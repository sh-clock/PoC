#!/usr/bin/env python3
"""w201_ufo3timer_test.py — the W201 gate: UFO3's case-3 timerSet gap.

THE BUG (the W199-D finding, re-verified live at W201): the five
Channeling-Stone drivers arm the DMS camera identically at case 3 —
`g_Cutscene_Timer = Q12(0.0f);` in UFO1/2/4/5 (map1_s03.c:1505,
map4_s05.c:386, map6_s01_2.c:756, map6_s02_2.c:452) — but UFO3's driver
spells the SAME write with the folded raw int: `g_Cutscene_Timer = 0;`
(map5_s01.c:857, func_800EC42C case 3). The extractor's timerSet pattern
(tools/gen_driver_semantics.py) matched ONLY the Q12(...) form — the row
never landed, so the walk's timer stayed NO_VALUE (-1) through steps 1-5:
the `g_Cutscene_Timer >= Q12(0.0f)` feed gate (map5_s01.c:1040) stayed
closed (the DMS camera + hero transform + the -20 m camShift NEVER ran
through the msg-18 scene), and step 6's Event_CutsceneTimerAdvance
(map5_s01.c:878, (40.0f, 0.0f, 30.0f, true, true)) burned its first tick
on the from-clamp (-1 < 0 -> = 0, RETURN — Event_CutsceneTimerAdvance.h:
21-25) instead of advancing.

THE FIX (the generator, never the generated file): the timerSetBare
CALL_PATTERN + its handler — a bare integer IS the raw q19_12 (no
TO_FIXED scale: `= 0` == Q12(0.0f)), under the same guard law as the Q12
form. The corpus-wide census (F1 below): exactly TWO such sites in the
whole decomp — UFO3's case 3 (map5_s01.c:857) + the sibling HSPTL3 case
0 (map3_s04_2.c:304, func_800D2668 — its own feed gate :476 froze the
HERO+LISA transforms + camera through the msg-15 scene the same way;
its entry moves the entry-timer probe's ON class 26 -> 27 drivers).

LAYERS (exit 0 = all PASS; source layers run unconditionally):
  A  the source law verbatim (the decomp, read LIVE):
     A1  UFO3's case-3 body carries the BARE `g_Cutscene_Timer = 0;`
         (line 857 — NOT the Q12 form, NOT NO_VALUE).
     A2  the four sibling UFO drivers' case-3 bodies carry the Q12 form.
     A3  Event_CutsceneTimerAdvance.h:17-43 — the freeze law: the
         below-start clamp-up RETURNS (no advance), the advance adds
         Q12_MULT_PRECISE(g_DeltaTime, rate), the cap clamps +
         auto-advances.
     A4  the feed gate + consumption tail (map5_s01.c:1040-1053) +
         NO_VALUE == -1 (types.h:44).
     A5  HSPTL3's twin site (map3_s04_2.c:304, case 0) + its feed
         gate (:476-483, HERO + LISA + the camera).
     A6  the sibling-miss census: the corpus-wide raw re-walk — exactly
         the two bare-int timer sites.
  B  the extracted row equality (tools/driver_semantics.json + the
     compiled src/sh1_dms_dr_tab.h):
     B1  UFO3 timerSets == [(0,-1),(3,0),(-1,-1)] — the case-3 row
         valueQ12 0 / valueF 0.0 / var g_Cutscene_Timer / the
         map5_s01.c:857 cite.
     B2  HSPTL3 timerSets == [(0,0),(6,90112),(-1,-1)] — the case-0
         row, the map3_s04_2.c:304 cite.
     B3  the compiled k_semCTimerSets slices (both drivers, the
         {step, fnGroup, valueQ12, guard} shapes).
     B4  the corpus totals: 156 timerSet rows (154 pristine + the 2
         bare-form rows); the entry-ON class 27 drivers.
  C  the generator idempotence: two fresh runs byte-identical; the
     committed JSON == a fresh regen modulo the decomp/ripRoot
     provenance fields; the compiled header re-regen byte-identical.
  D  the walk consumption (the compiled tables + the re-embedded room
     GLB; needs the staged fixtures — SKIPs loudly without them):
     D1  the compiled-path E2E (no room GLB, the loose UFO3.DMS): the
         step-3 DIRECT write prints, msg 18 starts at timer Q12 0, and
         step 6's FIRST tick is the advance (incoming 0.00 — NO
         "-0.00" from-clamp tick).
     D2  the embed-path E2E (the W137 actor-shift law): the re-embedded
         RSRFCFF.glb (tools/glb_dms_embed.py from the regenerated JSON)
         runs the feed — Harry's mean x == -167.78 (the DMS pose -147.78
         + the feed's own -20.0 shift, map5_s01.c:1044); the AS-STAGED
         (stale) fixture shows the freeze (x ~ 0 — the control).

CONTROL: on pristine main A passes (the law is unchanged) but B1-B4,
C2 (the committed JSON diverges) and D1/D2 FAIL — the rows are absent
and the walk still freezes. Verified from a detached origin/main
worktree.

usage: python3 tools/tests/w201_ufo3timer_test.py [BIN]
       Env: SH1_DECOMP (default /home/z/my-project/repos/silent-
       hill-decomp), SH1_ASSETS (the generator's rip root; default
       /home/z/my-project/sh1_assets, fallback .../work/game-rip),
       GLB_DIR (the staged fixtures; default /home/z/my-project/glbs_ufo).
"""
import base64
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DEC = os.environ.get(
    "SH1_DECOMP",
    next((p for p in (
        "/home/z/my-project/repos/silent-hill-decomp",
        "/home/z/my-project/silent-hill-decomp") if os.path.isdir(p)),
        "/home/z/my-project/repos/silent-hill-decomp"))
RIP = os.environ.get("SH1_ASSETS", "")
for _p in (RIP, "/home/z/my-project/sh1_assets",
           "/home/z/my-project/work/game-rip"):
    if _p and os.path.isdir(os.path.join(_p, "VIN")):
        RIP = _p
        break
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
    os.path.join(REPO, "fog_poc")
GLB_DIR = os.environ.get("GLB_DIR", "/home/z/my-project/glbs_ufo")
ROOM_GLB = os.path.join(GLB_DIR, "RSRFCFF.glb")
HERO_GLB = os.path.join(GLB_DIR, "HERO.glb")
SEM = os.path.join(REPO, "tools", "driver_semantics.json")
TAB = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")

fails = []
passes = 0


def check(name, ok, detail=""):
    global passes
    print("%-4s %s%s" % ("ok" if ok else "FAIL", name,
                         (" — " + detail) if detail else ""))
    if ok:
        passes += 1
    else:
        fails.append(name)


def fn_body(path, fn):
    """the C fn body as [(lineno, line)] — brace-matched from the
    signature (independent of the extractor's own machinery)."""
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    head = re.compile(r"^void\s+%s\s*\(" % re.escape(fn))
    out, depth, started = [], 0, False
    for i, l in enumerate(lines):
        if not started:
            if head.match(l):
                started = True
            else:
                continue
        out.append((i + 1, l))
        depth += l.count("{") - l.count("}")
        if started and depth <= 0 and len(out) > 1:
            break
    return out


def case_body(body, case_no):
    """the statements of `case N:` up to the next case/default label."""
    out, on = [], False
    for ln, l in body:
        s = l.strip()
        if re.match(r"^case\s+%d\s*:" % case_no, s):
            on = True
            continue
        if on and re.match(r"^(case\s+\d+\s*:|case\s+\w+\s*:|default\s*:)",
                           s):
            break
        if on:
            out.append((ln, s))
    return out


def main():
    m5 = os.path.join(DEC, "src", "maps", "map5_s01", "map5_s01.c")
    m3 = os.path.join(DEC, "src", "maps", "map3_s04", "map3_s04_2.c")
    ev = os.path.join(DEC, "include", "maps", "common", "shared",
                      "Event_CutsceneTimerAdvance.h")
    ty = os.path.join(DEC, "include", "decomp", "types.h")

    # ---- A: the source law verbatim --------------------------------------
    print("A. the source law (the decomp, read live)")
    if not (os.path.isfile(m5) and os.path.isfile(m3) and
            os.path.isfile(ev) and os.path.isfile(ty)):
        print("     SKIP A (the decomp root %s absent)" % DEC)
    else:
        body = fn_body(m5, "func_800EC42C")
        c3 = case_body(body, 3)
        bare = [(ln, s) for ln, s in c3
               if re.match(r"^g_Cutscene_Timer\s*=\s*-?\d+\s*;$", s)]
        check("A1 UFO3 case 3 carries the BARE `g_Cutscene_Timer = 0;` "
              "@ map5_s01.c:857 (func_800EC42C — the folded raw int, "
              "not Q12/NO_VALUE)",
              len(bare) == 1 and bare[0][0] == 857 and
              bare[0][1] == "g_Cutscene_Timer = 0;",
              "got %r" % (bare,))
        sib = [
            ("map1_s03/map1_s03.c", "func_800DCDDC", 1505),
            ("map4_s05/map4_s05.c", "func_800D6BC0", 386),
            ("map6_s01/map6_s01_2.c", "func_800D2658", 756),
            ("map6_s02/map6_s02_2.c", "func_800CFC34", 452),
        ]
        for f, fn, ln_want in sib:
            p = os.path.join(DEC, "src", "maps", f)
            b = fn_body(p, fn)
            c = case_body(b, 3)
            hit = [(ln, s) for ln, s in c if "g_Cutscene_Timer = Q12(0.0f);" in s]
            check("A2 %s case 3 carries the Q12 twin @ :%d" % (f, ln_want),
                  len(hit) == 1 and hit[0][0] == ln_want,
                  "got %r" % (hit,))
        ev_txt = open(ev, encoding="utf-8").read()
        check("A3 Event_CutsceneTimerAdvance.h: the freeze law verbatim "
              "(the below-start clamp-up RETURNS — no advance)",
              "if (*timer < startTime)" in ev_txt and
              "*timer = startTime;" in ev_txt and
              "*timer += Q12_MULT_PRECISE(g_DeltaTime, rate);" in ev_txt and
              "if (clampToEnd)" in ev_txt and
              "if (autoAdvance)" in ev_txt)
        m5_lines = open(m5, encoding="utf-8").read().splitlines()
        gate = m5_lines[1039].strip() if len(m5_lines) > 1039 else ""
        check("A4 map5_s01.c:1040 the feed gate "
              "`if (g_Cutscene_Timer >= Q12(0.0f))` (NO_VALUE = -1 closes "
              "it through steps 1-5 without the case-3 write)",
              gate == "if (g_Cutscene_Timer >= Q12(0.0f))" and
              "#define NO_VALUE -1" in
              open(ty, encoding="utf-8").read(), "got %r" % gate)
        b3 = fn_body(m3, "func_800D2668")
        c0 = case_body(b3, 0)
        hit3 = [(ln, s) for ln, s in c0
                if re.match(r"^g_Cutscene_Timer\s*=\s*-?\d+\s*;$", s)]
        m3_lines = open(m3, encoding="utf-8").read().splitlines()
        gate3 = m3_lines[475].strip() if len(m3_lines) > 475 else ""
        check("A5 HSPTL3's twin @ map3_s04_2.c:304 (case 0) + its feed "
              "gate :476 (HERO + LISA + the camera)",
              len(hit3) == 1 and hit3[0][0] == 304 and
              hit3[0][1] == "g_Cutscene_Timer = 0;" and
              gate3 == "if (g_Cutscene_Timer >= Q12(0.0f))",
              "site %r gate %r" % (hit3, gate3))
        # the corpus-wide census: every bare-int timer write in src/maps
        census = []
        pat = re.compile(r"\bg_Cutscene_Timer\w*\s*=\s*(-?\d+)\s*;")
        for root, _dirs, files in os.walk(os.path.join(DEC, "src", "maps")):
            for f in files:
                if not f.endswith(".c"):
                    continue
                p = os.path.join(root, f)
                for i, l in enumerate(open(p, encoding="utf-8",
                                           errors="replace").read()
                                      .splitlines()):
                    if pat.search(l):
                        rel = os.path.relpath(p, os.path.join(
                            DEC, "src", "maps"))
                        census.append("%s:%d" % (rel, i + 1))
        check("A6 the sibling-miss census: exactly TWO bare-int timer "
              "sites in the whole decomp (UFO3 case 3 + HSPTL3 case 0)",
              sorted(census) == ["map3_s04/map3_s04_2.c:304",
                                 "map5_s01/map5_s01.c:857"],
              "got %r" % (sorted(census),))

    # ---- B: the extracted row equality -----------------------------------
    print("B. the extracted rows (driver_semantics.json + the compiled "
          "table)")
    sem = json.load(open(SEM, encoding="utf-8"))
    tsets = lambda n: [(r.get("step"), r.get("valueQ12"))
                       for r in sem["drivers"][n].get("timerSets", [])]
    check("B1 UFO3 timerSets == [(0,-1),(3,0),(-1,-1)] — the case-3 "
          "row valueQ12 0 / valueF 0.0 / the :857 cite",
          tsets("UFO3") == [(0, -1), (3, 0), (-1, -1)] and
          all(r.get("var") == "g_Cutscene_Timer" and
              r.get("valueF") == 0.0 and "map5_s01.c:857" in r["cite"]
              for r in sem["drivers"]["UFO3"]["timerSets"]
              if r.get("step") == 3))
    check("B2 HSPTL3 timerSets == [(0,0),(6,90112),(-1,-1)] — the "
          "case-0 row, the :304 cite",
          tsets("HSPTL3") == [(0, 0), (6, 90112), (-1, -1)] and
          all("map3_s04_2.c:304" in r["cite"]
              for r in sem["drivers"]["HSPTL3"]["timerSets"]
              if r.get("step") == 0))
    tab = open(TAB, encoding="utf-8").read()

    def compiled_slice(name):
        line = next((l for l in tab.splitlines()
                     if '"%s"' % name in l and "k_semCDisp" in l), None)
        if not line:
            return None
        off, cnt = map(int, re.search(
            r"k_semCTimerSets \+ (\d+), (\d+)", line).groups())
        head = tab.split("k_semCTimerSets[]", 1)[1]
        rows = re.findall(r"\{ (-?\d+), (-?\d+), (-?\d+), (-?\d+) \}",
                         head.split("};", 1)[0])
        return [[int(x) for x in rows[off + i]] for i in range(cnt)]
    check("B3 the compiled k_semCTimerSets: UFO3 "
          "[[0,0,-1,0],[3,0,0,0],[-1,0,-1,0]] + HSPTL3 "
          "[[0,0,0,0],[6,0,90112,0],[-1,0,-1,0]]",
          compiled_slice("UFO3") == [[0, 0, -1, 0], [3, 0, 0, 0],
                                     [-1, 0, -1, 0]] and
          compiled_slice("HSPTL3") == [[0, 0, 0, 0], [6, 0, 90112, 0],
                                      [-1, 0, -1, 0]],
          "UFO3 %r HSPTL3 %r" % (compiled_slice("UFO3"),
                                 compiled_slice("HSPTL3")))
    total = sum(len(v.get("timerSets", []))
                for v in sem["drivers"].values())
    check("B4 the corpus totals: 156 timerSet rows (154 + the 2 bare) + "
          "the entry-ON class 27 drivers (HSPTL3 joined)",
          total == 156 and 27 == sum(
              1 for v in sem["drivers"].values()
              if any(r.get("fnGroup") == 0 and r.get("step") == 0 and
                     r.get("valueQ12", -1) >= 0
                     for r in v.get("timerSets", []))),
          "total %d" % total)

    # ---- C: the generator idempotence ------------------------------------
    print("C. the generator idempotence")
    gen = os.path.join(REPO, "tools", "gen_driver_semantics.py")
    if not (os.path.isfile(gen) and os.path.isdir(DEC) and
            os.path.isdir(RIP)):
        print("     SKIP C (the decomp %s / rip root %s absent)" % (DEC, RIP))
    else:
        with tempfile.TemporaryDirectory() as td:
            o1, o2 = os.path.join(td, "a.json"), os.path.join(td, "b.json")
            for o in (o1, o2):
                r = subprocess.run(
                    [sys.executable, gen, "--decomp", DEC,
                     "--rip-root", RIP, "--out", o],
                    capture_output=True, text=True, timeout=900)
                if r.returncode:
                    check("C0 gen_driver_semantics.py exits 0", False,
                          r.stderr[-200:])
                    break
            else:
                check("C1 two fresh runs are byte-identical "
                      "(idempotent — the timerSetBare form is "
                      "deterministic)",
                      open(o1, "rb").read() == open(o2, "rb").read())

                def norm(p):
                    b = open(p, "rb").read()
                    b = re.sub(b'"decomp": "[^"]*"', b'"decomp": <path>', b)
                    b = re.sub(b'"ripRoot": "[^"]*"',
                               b'"ripRoot": <path>', b)
                    return b
                check("C2 the committed driver_semantics.json == a fresh "
                      "regen (modulo the decomp/ripRoot provenance "
                      "fields)",
                      norm(o1) == norm(SEM))
        before = open(TAB, "rb").read()
        r = subprocess.run([sys.executable, os.path.join(
            REPO, "tools", "gen_cutscene_drivers.py")],
            capture_output=True, text=True, timeout=600, cwd=REPO)
        ok3 = r.returncode == 0 and open(TAB, "rb").read() == before
        check("C3 gen_cutscene_drivers.py re-regens the compiled header "
              "byte-identically (the k_semCTimerSets insertions + the "
              "offset shifts are the generator's own)", ok3,
              r.stderr[-200:] if r.returncode else "")

    # ---- D: the walk consumption -----------------------------------------
    print("D. the walk consumption (the compiled tables + the embed)")
    if not os.path.isfile(BIN):
        print("     SKIP D (no binary %s — build first)" % BIN)
    elif not os.path.isfile(ROOM_GLB):
        print("     SKIP D (no staged fixture %s)" % ROOM_GLB)
    else:
        with tempfile.TemporaryDirectory() as td:
            # D1: the compiled-path E2E — the loose UFO3.DMS (the
            # dmsBytes payload of the staged room GLB) + a NEUTRAL room
            # GLB boot (THRF9FD owns no UFO3 embed), run from a cwd with
            # NO glbs_all/: the arm finds no owning room GLB, so the
            # COMPILED tables arm the walk themselves.
            boot = None
            for _cand in (os.path.join(REPO, "THRF9FD.glb"),
                         os.path.join(REPO, "glbs_all", "THRF9FD.glb")):
                if os.path.isfile(_cand):
                    boot = _cand
                    break
            if not (boot and os.path.isdir(os.path.join(REPO, "input"))):
                print("     skip D1 (no neutral boot room THRF9FD.glb / "
                      "no input dir — the compiled-path leg)")
            else:
                d = open(ROOM_GLB, "rb").read()
                ln = struct.unpack("<I", d[12:16])[0]
                js = json.loads(d[20:20 + ln].decode("utf-8"))
                cs = js["scenes"][0]["extras"]["SH1X"]["cutscenes"]["UFO3"]
                dms = os.path.join(td, "UFO3.DMS")
                open(dms, "wb").write(base64.b64decode(cs["dmsBytes"]))
                env = dict(os.environ)
                env["FOGPOC_CUTTRACE"] = "1"
                env["FOGPOC_TIMDBG"] = "1"
                r = subprocess.run(
                    [BIN, "--input", os.path.join(REPO, "input"),
                     "--glb", boot, "--cutscene", dms, "--shot", "t=20"],
                    cwd=td, env=env, capture_output=True, text=True,
                    timeout=880)
                out = r.stdout + r.stderr
                check("D1a the compiled path serves (the no-embed "
                      "fallback — no owning room GLB in the cwd)",
                      "armed from the COMPILED tables" in out)
                check("D1b step 3: the DIRECT case-body write fires "
                      "(g_Cutscene_Timer = 0.000)",
                      "step 3: g_Cutscene_Timer = 0.000 (the DIRECT "
                      "case-body write)" in out)
                check("D1c msg 18 starts at timer Q12 0 (the engine's "
                      "case-3 restart, map5_s01.c:857 -> :874)",
                      "msg 18 start: step 5 timer Q12 0" in out)
                t6 = [l for l in out.splitlines()
                      if l.startswith("[timdbg] step 6:")]
                check("D1d step 6's FIRST tick is the ADVANCE (incoming "
                      "0.00 — the from-clamp tick is gone; the engine's "
                      "timer was 0 from case 3, Event_CutsceneTimerAdvance."
                      "h:21-25 never fires)",
                      bool(t6) and t6[0].startswith(
                          "[timdbg] step 6: timer 0.00") and
                      not any("timer -" in l for l in t6),
                      "first %r" % (t6[0] if t6 else None,))

            # D2: the embed-path E2E — the W137 actor-shift law through a
            # room GLB re-embedded from the regenerated JSON.
            if not os.path.isfile(HERO_GLB):
                print("     skip D2 (no staged HERO chara GLB)")
            else:
                import shutil
                fixed = os.path.join(td, "fixed")
                os.makedirs(fixed)
                shutil.copy(ROOM_GLB, os.path.join(fixed, "RSRFCFF.glb"))
                r = subprocess.run(
                    [sys.executable, os.path.join(
                        REPO, "tools", "glb_dms_embed.py"),
                     "--glb-dir", fixed, "--rooms", "RSRFCFF"],
                    capture_output=True, text=True, timeout=600, cwd=REPO)
                d = open(os.path.join(fixed, "RSRFCFF.glb"), "rb").read()
                ln = struct.unpack("<I", d[12:16])[0]
                js = json.loads(d[20:20 + ln].decode("utf-8"))
                emb = (js["scenes"][0]["extras"]["SH1X"]
                       ["cutscenes"]["UFO3"]["driver"]["timerSets"])
                check("D2a the re-embedded room GLB carries the case-3 "
                      "row (valueQ12 0)",
                      any(r.get("step") == 3 and r.get("valueQ12") == 0
                          for r in emb) and r.returncode == 0,
                      "rows %r" % ([(x.get("step"), x.get("valueQ12"))
                                   for x in emb],))
                os.symlink(HERO_GLB, os.path.join(fixed, "HERO.glb"))
                vdump = os.path.join(fixed, "v.csv")

                def harry_x(glb_dir):
                    subprocess.run(
                        [BIN, "--glb", os.path.join(glb_dir, "RSRFCFF.glb"),
                         "--cutscene", "UFO3", "--no-hud",
                         "--chara-vert-dump", vdump,
                         "--shot", "t=3,file=" + os.path.join(
                             glb_dir, "s.png")],
                        cwd=REPO, capture_output=True, timeout=880)
                    xs = []
                    for l in open(vdump):
                        if l.startswith("#"):
                            continue
                        rr = l.split(",")
                        if len(rr) > 5 and rr[1] == "Harry" and rr[0] == "60":
                            xs.append(float(rr[5]))
                    return (sum(xs) / len(xs)) if xs else 0.0
                xfix = harry_x(fixed)
                check("D2b the re-embedded walk runs the feed: Harry's "
                      "mean x == -167.78 (the DMS pose -147.78 + the "
                      "-20.0 shift, map5_s01.c:1044 — the W137 law "
                      "restored)",
                      abs(xfix + 167.78) < 0.5, "got %.2f" % xfix)
                stale = os.path.join(td, "stale")
                os.makedirs(stale)
                shutil.copy(ROOM_GLB, os.path.join(stale, "RSRFCFF.glb"))
                os.symlink(HERO_GLB, os.path.join(stale, "HERO.glb"))
                xstale = harry_x(stale)
                check("D2c the as-staged (stale) fixture shows the freeze "
                      "(the CONTROL: the published corpus's embed lacks "
                      "the row — the feed never runs, Harry stands at "
                      "the spawn ~0)",
                      abs(xstale) < 10.0, "got %.2f" % xstale)

    print("\nw201_ufo3timer_test.py: %d ok, %d FAIL"
          % (passes, len(fails)))
    if fails:
        for f in fails:
            print("  FAILED: %s" % f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
