#!/usr/bin/env python3
"""w231_ufo5_mergedcase_test.py — W231: the UFO5 fnGroup-1 merged-case
waits — the `steps[0] == N` guard owns the row, not the last label.

THE BUG (pre-W231): the extractor's stacked-label tracking attributed
calls inside a merged (stacked-label) case body to the LAST case label.
UFO5's fnGroup 1 (func_800D0500, map6_s02_2.c) splits its three merged
pairs' behavior with an explicit step guard — verbatim
(map6_s02_2.c:710-724; the same shape at :734-748 and :788-800):

    case 10:
    case 11:
        if (g_SysWork.sysStateSteps[0] == 10)
        {
            Event_WaitTimer(Q12(6.5f), false);              // :714 — step 10 ONLY
        }
        else
        {
            Event_ScreenFadeCmd(ScreenFadeCmd_Auto, true, 0, Q12(2.0f), false);  // :718 — step 11 ONLY
        }
        Gfx_MapMsg_Draw(18); ... break;

The engine law: step 10 holds 6.5 s (Event_WaitTimer's in-call increment
advances to 11 mid-tick — the if-branch already ran, so the Auto does NOT
fire that tick); step 11's first tick fires the Auto leg-0 (fade-to-black
Q12(2.0)) then per-tick leg-1 polls Screen_IsFadeFinished until the
advance to 12.  The pre-W231 data carried the waits at steps 11/15/21
(cite "case 11"/"case 15"/"case 21") — the guarded WaitTimer was
attributed to the LAST stacked label.  The walk then held step 10 on the
(f) rowless 1.0 s fallback (steps 10/14/20 carried ONLY falls rows),
suppressed the fade row's entry fire at 11/15/21 (!sem_wait_at), fired
it via the (c2) post-wait leg on the wait-completion tick with the step
ALREADY advanced, and dropped the fade's leg-1 completion gate: per site
+1.0 s phantom hold, -~0.53 s dropped gate.

THE FIX: tools/gen_driver_semantics.py's STEP_EQ_GUARD — the exact
`if (g_SysWork.sysStateSteps[0] == N)` guard form inside a resolved case
body attributes the TRUE branch's calls to step N (the corpus census:
the three UFO5 sites are the ONLY sites where the literal differs from
the active label; SIP case 37's `== 37` is a no-op, the map7_s03
pre-switch `== 0/== 31/== 8` sites carry their own guard-derived rows).

GATE SECTIONS (a missing DMS/compiler SKIPs; the decomp section SKIPs
without the tree):
  0. THE GROUND TRUTH — map6_s02_2.c:710-724/:734-748/:788-800 carry
     the verbatim merged-case guard form (the stacked labels, the
     `== 10/14/20` guard, the WaitTimer literals, the else Auto).
  A. the JSON: UFO5 waits[] carries (10, 6.5), (14, 4.2), (20, 4.0)
     with cites :714/:738/:792 "case 10/14/20" and NO waits at
     11/15/21; the fades at 11/15/21 keep their cites (:718/:742/:796).
  B. the compiled table: sh1_dms_dr_tab.h's k_semCWaits pool carries
     { 10, 1, 6.5 }/{ 14, 1, 4.2 }/{ 20, 1, 4 } and NOT the old
     { 11, 1, 6.5 }/{ 15, 1, 4.2 }/{ 21, 1, 4 }.
  C. THE WALK (the live proof — the REAL sh1_dms.c walk on the loose
     UFO5.DMS, fnGroup 1, FADEHOLD=90 — the harness's fade seam answers
     "not finished" for 90 polls after each fade-out fire, the engine's
     own Screen_IsFadeFinished timeline):
     (a) step 10 holds 195 ticks (Q12(6.5f) at DMS_DT_Q12=136/tick —
         26624/136 = 195.7, the 196th accumulation crosses, the step-9
         stepInc's falls=1 re-dispatch gives step 10 its first
         accumulation on the transition tick itself; BASE: 30 — the
         rowless 1.0 s fallback); same law at 14 (126 ticks, Q12(4.2f))
         and 20 (120 ticks, Q12(4.0f)); BASE: 30/30.
     (b) the :718 Auto (out=1 type=0 ts=8192) fires at the step-11
         ENTRY tick — the tick right after 10 -> 11, with the LIVE step
         still 11 (BASE: the (c2) post-wait fire at the 11 -> 12
         completion tick, LIVE step already 12).
     (c) step 11 advances ONLY when the fade finished: exactly 90
         step-11 FADEPOLLs return 0, the 91st returns 1 and the
         11 -> 12 transition lands on THAT tick (BASE: ZERO step-11
         polls — the wait row's !sem_wait_at suppressed the (d) gate
         and the completion gate was dropped); the same law at 15/21.

Usage: python3 tools/tests/w231_ufo5_mergedcase_test.py [ANIM_DIR]
Env:   SH1_ASSETS (the rip root; ANIM/ under it), CC,
       SH1_DECOMP (defaults /home/z/my-project/repos/silent-hill-decomp).
Exit 0 PASS / 1 FAIL.  CONTROL on pristine main: 0/A/B/C(a-c) all RED
(waits at 11/15/21, the phantom 1.0 s holds, the fade at the post-wait
tick, zero step-11 polls).
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
BIN = os.environ.get("CC", "cc")
_cand = ([sys.argv[1]] if len(sys.argv) > 1 else
         [os.path.join(os.environ.get("SH1_ASSETS",
                                      "/home/z/my-project/sh1_assets"),
                       "ANIM"),
          os.path.join(REPO, "input", "anim")])
ANIM = next((c for c in _cand if os.path.isdir(c)), _cand[0])
DECOMP = os.environ.get(
    "SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp")
FADEHOLD = 90

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name +
          ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


# ---- 0. the ground truth (the decomp verbatim) ---------------------------
print("[0] the ground truth — src/maps/map6_s02/map6_s02_2.c")
gt = os.path.join(DECOMP, "src", "maps", "map6_s02", "map6_s02_2.c")
if not os.path.isfile(gt):
    print("  SKIP — no decomp tree at %s" % DECOMP)
else:
    src = open(gt, encoding="utf-8", errors="replace").read().splitlines()

    def line(n):                        # 1-based, stripped
        return src[n - 1].strip() if 0 < n <= len(src) else ""

    for lo, hi, n, lit in ((710, 724, 10, "6.5f"),
                           (734, 748, 14, "4.2f"),
                           (788, 800, 20, "4.0f")):
        block = [line(i) for i in range(lo, hi + 1)]
        check("0. map6_s02_2.c:%d-%d the merged pair + the `== %d` guard "
              "owns the WaitTimer Q12(%s), the else owns the Auto" %
              (lo, hi, n, lit),
              line(lo) == "case %d:" % n and
              line(lo + 1) == "case %d:" % (n + 1) and
              "if (g_SysWork.sysStateSteps[0] == %d)" % n in " ".join(block) and
              "Event_WaitTimer(Q12(%s), false);" % lit in block and
              any("Event_ScreenFadeCmd(ScreenFadeCmd_Auto, true, 0, "
                  "Q12(2.0f), false);" in b for b in block),
              "labels %r/%r, guard %r" %
              (line(lo), line(lo + 1),
               next((b for b in block if "sysStateSteps[0] ==" in b), "")))

# ---- A. the JSON (tools/driver_semantics.json) ---------------------------
print("[A] the source of truth (tools/driver_semantics.json)")
import json
dspath = os.path.join(REPO, "tools", "driver_semantics.json")
if not os.path.isfile(dspath):
    check("A. driver_semantics.json present", False)
else:
    ds = json.load(open(dspath))
    ufo = ds["drivers"].get("UFO5")
    check("A1. UFO5 entry present", ufo is not None)
    if ufo:
        fg1 = [w for w in ufo["waits"] if w.get("fnGroup") == 1]
        want = {10: (6.5, ":714", "case 10"),
                14: (4.2, ":738", "case 14"),
                20: (4.0, ":792", "case 20")}
        for step, (sec, citefrag, casefrag) in sorted(want.items()):
            rows = [w for w in fg1 if w["step"] == step]
            check("A2. the wait row at step %d: %s s, cite %s (%s)" %
                  (step, sec, citefrag, casefrag),
                  len(rows) == 1 and
                  abs(rows[0]["secondsF"] - sec) < 1e-9 and
                  citefrag in rows[0]["cite"] and
                  casefrag in rows[0]["cite"],
                  str(rows[:1]))
        for step in (11, 15, 21):
            check("A3. NO wait row at step %d (the last-label "
                  "mis-attribution)" % step,
                  not [w for w in fg1 if w["step"] == step],
                  str([w for w in fg1 if w["step"] == step]))
        f151 = [f for f in ufo["fades"]
                if f.get("fnGroup") == 1 and f["step"] in (11, 15, 21)]
        check("A4. the fade rows STAY at 11/15/21 (the else leg's own "
              "steps), cites :718/:742/:796",
              sorted(f["step"] for f in f151) == [11, 15, 21] and
              any(":718" in f["cite"] for f in f151) and
              any(":742" in f["cite"] for f in f151) and
              any(":796" in f["cite"] for f in f151),
              str([(f["step"], f["cite"][-40:]) for f in f151]))

# ---- B. the compiled table (src/sh1_dms_dr_tab.h) ------------------------
print("[B] the compiled table (src/sh1_dms_dr_tab.h)")
hdrp = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
if not os.path.isfile(hdrp):
    check("B. sh1_dms_dr_tab.h present", False)
else:
    hdr = open(hdrp).read()
    m = re.search(r"static const Sh1SemCWait k_semCWaits\[\] = \{(.*?)\};",
                  hdr, re.S)
    pool = m.group(1) if m else ""
    rows = re.findall(r"\{\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*([\d.]+)\s*\}",
                      pool)
    tuples = {(int(a), int(b), float(c)) for a, b, c in rows}
    for t in ((10, 1, 6.5), (14, 1, 4.2), (20, 1, 4.0)):
        check("B1. k_semCWaits carries { %d, %d, %s } (the guard's step)"
              % t, t in tuples, "")
    for t in ((11, 1, 6.5), (15, 1, 4.2), (21, 1, 4.0)):
        check("B2. k_semCWaits does NOT carry the old { %d, %d, %s } "
              "(the last-label step)" % t, t not in tuples, "")

# ---- C. THE WALK (the live proof) ----------------------------------------
print("[C] THE WALK — the REAL sh1_dms.c walk on the loose UFO5.DMS "
      "(fnGroup 1, FADEHOLD=%d)" % FADEHOLD)
dms = os.path.join(ANIM, "UFO5.DMS")
harness = os.path.join(HERE, "w231_ufo5_mergedcase_harness.c")
if not (os.path.isfile(dms) and os.path.isfile(harness)):
    print("  SKIP — no %s / harness" % dms)
else:
    # C runs regardless of 0/A/B: the LIVE-WALK counterfactual is the
    # gate's own RED proof on pristine main (the phantom 1.0 s holds,
    # the (c2) post-wait fire, the dropped completion gate) — the data
    # sections and the walk section fail INDEPENDENTLY.
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "w231_walk")
        r = subprocess.run([BIN, "-O1", "-std=c99", "-I",
                            os.path.join(REPO, "src"), "-o", exe,
                            harness, "-lm"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            check("C0. harness compile", False, r.stderr[-400:])
            sys.exit(1)
        r = subprocess.run([exe, dms, "4000", "1", str(FADEHOLD)],
                           capture_output=True, text=True, timeout=300)
        out = r.stdout + r.stderr
    trans = [(int(m.group(1)), int(m.group(2)), int(m.group(3)))
             for m in re.finditer(r"STEP (\d+) (-?\d+) -> (-?\d+)", out)]
    fades = [(int(m.group(1)), int(m.group(2)), int(m.group(3)),
              int(m.group(4)), int(m.group(5)), int(m.group(6)))
             for m in re.finditer(
                 r"FADE (\d+) (\d+) cmd=(\d+) out=(\d+) "
                 r"type=(\d+) ts=(\d+)", out)]
    polls = [(int(m.group(1)), int(m.group(2)), int(m.group(3)))
             for m in re.finditer(r"FADEPOLL (\d+) (\d+) (\d+)", out)]
    ended = re.search(r"^END (\d+)", out, re.M) is not None

    def t_of(a, b):
        xs = [t for t in trans if t[1] == a and t[2] == b]
        return xs[0][0] if xs else None

    # (a) the three holds — the guard's own WaitTimer seconds
    for a, b, secs, want in ((10, 11, 6.5, 195),
                             (14, 15, 4.2, 126),
                             (20, 21, 4.0, 120)):
        enter = t_of(a - 1, a)
        if enter is None:              # entered by a jump, not a fall
            xs = [t for t in trans if t[2] == a]
            enter = xs[0][0] if xs else None
        leave = t_of(a, b)
        ok = enter is not None and leave is not None and \
            want - 1 <= leave - enter <= want + 1
        check("C(a). step %d holds ~%d ticks (Q12(%.1f) at 136/tick; "
              "BASE: 30 — the rowless 1.0 s fallback)" % (a, want, secs),
              ok, "entered %s, left %s (delta %s)" %
              (enter, leave,
               (leave - enter) if (enter is not None and
                                   leave is not None) else None))

    # (b) the :718 Auto fires at the step-11 ENTRY tick
    t1011 = t_of(10, 11)
    entry_fires = [f for f in fades if f[1] == 11 and f[3] == 1 and
                   f[4] == 0 and f[5] == 8192]
    late_fires = [f for f in fades if f[3] == 1 and f[4] == 0 and
                  f[5] == 8192 and f[1] not in (11, 15, 21)]
    check("C(b). the :718 Auto (out=1 type=0 ts=8192) fires at the "
          "step-11 ENTRY tick (t=%s+1, LIVE step 11; BASE: the (c2) "
          "post-wait fire at the 11->12 tick, LIVE step 12)" % t1011,
          t1011 is not None and len(entry_fires) == 1 and
          entry_fires[0][0] == t1011 + 1 and
          not [f for f in late_fires if f[0] <= t_of(11, 12)],
          "fires=%s late=%s" %
          (entry_fires[:2], [f for f in late_fires if f[0] <= t_of(11, 12)]))

    # (c) step 11 advances ONLY when the fade finished
    p11 = [p for p in polls if p[1] == 11]
    t1112 = t_of(11, 12)
    zero_before = [p for p in p11 if t1112 is None or p[0] < t1112]
    ok = (t1112 is not None and bool(p11) and
          all(p[2] == 0 for p in p11 if p[0] < t1112) and
          any(p[0] == t1112 and p[2] == 1 for p in p11) and
          len([p for p in p11 if p[0] < t1112]) == FADEHOLD)
    check("C(c). step 11 advances on the fade-completion poll: %d held "
          "polls return 0, the 91st returns 1 and the 11->12 transition "
          "lands on THAT tick (BASE: ZERO step-11 polls — the gate was "
          "dropped)" % FADEHOLD, ok,
          "t(11->12)=%s polls=%s" %
          (t1112, (len(p11), [p[2] for p in p11][:3],
                   [p[2] for p in p11][-3:] if p11 else [])))

    # (c2) the same law at the second/third sites
    for step, nxt in ((15, 16), (21, 22)):
        tn = t_of(step, nxt)
        ps = [p for p in polls if p[1] == step]
        check("C(c2). step %d advances on its fade-completion poll "
              "(the same law at the %s site)" % (step, step - 1),
              tn is not None and bool(ps) and
              all(p[2] == 0 for p in ps if p[0] < tn) and
              any(p[0] == tn and p[2] == 1 for p in ps),
              "t(%d->%d)=%s polls=%d" % (step, nxt, tn, len(ps)))

    # sanity: the walk still reaches its natural END
    check("C(s). the walk reaches its natural END", ended,
          "tail=%s" % out.splitlines()[-2:])

print("w231_ufo5_mergedcase_test: %d FAIL" % len(fails))
sys.exit(1 if fails else 0)
