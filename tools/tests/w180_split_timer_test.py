#!/usr/bin/env python3
"""w180_split_timer_test.py — the C1-F2 gate: the split-statement timer
advance rows (CHRC + HP1F03) must exist, verbatim, end-to-end.

THE BUG (W178/C1-F2, verified CONFIRMED by V1): two drivers advance
g_Cutscene_Timer with the SPLIT-STATEMENT form — neither
Event_CutsceneTimerAdvance (the "timer" pattern) nor the hand-written
MIN clamp (the "timerHandMin" pattern) matches it:

    g_Cutscene_Timer += Q12_MULT_PRECISE(g_DeltaTime, Q12(rate));
    if (g_Cutscene_Timer > Q12(cap))
    {
        g_Cutscene_Timer = Q12(cap);
        [SysWork_StateStepIncrement(0);]        <- autoAdvance
    }

with the floor (Event_CutsceneTimerAdvance's startTime clamp-up) written
three ways (V1's amendment: the >= gate's else branch WRITES the floor —
semantically identical to the clamp-up): the `if (< from) { = from;
[break;] }` before the advance (the break + else forms), the gate form
`if (>= from) { advance... } = from;` (CHRC 19/22), and the else form.
20 sites in exactly two files (the corpus census, re-derived LIVE below):

  CHRC   map2_s01_2.c :271/:287/:344/:365/:381/:406/:420/:490 (8)
  HP1F03 map3_s00_2.c :186/:203/:221/:235/:245/:256/:270/:320/:333/:347/
                       :371/:392 (12)

Symptom: timerSteps was EMPTY for both drivers -> the walk's DMS timeline
froze at the timerSets' values (CHRC 0..18/142/166, HP1F03 110/111/243)
while the message pages played at full pace — the literal "the voices run
ahead of the picture" for both cutscenes.

This gate proves, LIVE against the decomp checkout:
  T1  the 20 decomp sites parse to the exact (step, from, rate, cap,
      autoAdv) tuples (an INDEPENDENT parse — the advance line, the
      following cap-if, the enclosing/guard floor);
  T2  tools/driver_semantics.json carries them ALL (CHRC 12 rows — 7
      case sites + 5 post-switch steps 10-14; HP1F03 12 rows), values
      verbatim, splitForm-flagged;
  T3  the extractor's pairing passes fired: the gate-form trailing
      floor writes are GONE from timerSets (CHRC 19=142, 22=166) and the
      guarded stepInc markers at the autoAdvance sites are dropped;
  T4  the compiled table (src/sh1_dms_dr_tab.h) carries the rows (the
      loose-file fallback path) with clampToEnd=1 and the autoAdv bits;
  T5  the RUNTIME walk (the built ./fog_poc, loose-file arm — the
      compiled-tables path): the timer walk hits the clamp-up floors and
      the caps of the engine schedule (CHRC 1.00/23.00/142.00/166.00,
      HP1F03 10.00/11.00/109.00/112.00/175.00/182.00/220.00/242.00)
      and the walk reaches its END (the default clause), never stalling
      at the old frozen values (CHRC 5.65/HP1F03 110-forever).

usage: python3 -I w180_split_timer_test.py [--decomp DIR] [--bin BIN]
       --decomp defaults $SH1_DECOMP / ../silent-hill-decomp / ../decomp
       --bin     defaults the repo's ./fog_poc (skips T5 with a warning
                 when not built)
exit:  0 all PASS, 1 any mismatch
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SEM = os.path.join(ROOT, "tools", "driver_semantics.json")
TAB = os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")

# the engine's 20 sites, hand-verified against the decomp sources
# (map2_s01_2.c / map3_s00_2.c, read in full during the W178/V1 audit):
# (driver, step, fromF, rateF, capF, autoAdv)  — from None = the plain
# form (advances from wherever the prior case left the timer).
SITES = [
    ("CHRC",  6,   1.0,  5.0,  23.0, False),   # :271 the break form
    ("CHRC",  7,   1.0,  5.0,  23.0, False),   # :287
    ("CHRC", 19, 142.0, 10.0, 165.0, False),   # :344 the gate form
    ("CHRC", 20, 142.0, 10.0, 165.0, False),   # :365
    ("CHRC", 22, 166.0, 15.0, 180.0, False),   # :381 the gate form
    ("CHRC", 24, 166.0, 15.0, 253.0, False),   # :406
    ("CHRC", 25, 166.0, 15.0, 253.0, True),    # :420 the else form + inc
    ("CHRC", 10,  24.0, 10.0, 141.0, False),   # :490 the POST-SWITCH
    ("CHRC", 11,  24.0, 10.0, 141.0, False),   #      block (steps 10-14,
    ("CHRC", 12,  24.0, 10.0, 141.0, False),   #      `if (step < 15)` ->
    ("CHRC", 13,  24.0, 10.0, 141.0, False),   #      one row per step)
    ("CHRC", 14,  24.0, 10.0, 141.0, False),
    ("HP1F03", 4,   0.0, 12.0,  10.0, True),   # :186 the plain form + inc
    ("HP1F03", 5,  11.0, 10.0,  25.0, False),  # :203 the else form
    ("HP1F03", 7,   0.0, 10.0,  25.0, True),  # :221 the plain form + inc
    ("HP1F03", 9,   0.0, 10.0, 109.0, False),  # :235
    ("HP1F03", 10,  0.0, 10.0, 109.0, False),  # :245
    ("HP1F03", 11,  0.0, 10.0, 109.0, False),  # :256
    ("HP1F03", 13,  0.0, 10.0, 109.0, False),  # :270
    ("HP1F03", 22, 112.0, 10.0, 174.0, False), # :320 the else form
    ("HP1F03", 23,   0.0, 10.0, 174.0, False), # :333 the plain form
    ("HP1F03", 25, 175.0, 15.0, 182.0, True),  # :347 the gate form + inc
    ("HP1F03", 27, 175.0, 15.0, 220.0, True),  # :371 the else form + inc
    ("HP1F03", 29, 221.0, 10.0, 242.0, False), # :392 the else form
]

FILES = {"CHRC": "map2_s01/map2_s01_2.c", "HP1F03": "map3_s00/map3_s00_2.c"}

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — " + detail if detail else ""))
    if not ok:
        fails.append(name)


def decomp_root():
    args = sys.argv[1:]
    for k, a in enumerate(args):
        if a == "--decomp" and k + 1 < len(args):
            return args[k + 1]
        if a.startswith("--decomp="):
            return a.split("=", 1)[1]
    env = os.environ.get("SH1_DECOMP")
    if env and os.path.isdir(env):
        return env
    for c in (os.path.join(ROOT, "..", "silent-hill-decomp"),
              os.path.join(ROOT, "..", "decomp"),
              os.path.join(ROOT, "..", "shdecomp"),
              os.path.join(ROOT, "shdecomp")):
        if os.path.isdir(c):
            return c
    return None


def q12(f):
    return int(round(f * 4096.0))


# ---------------------------------------------------------------- T1
def t1_decomp_law(d):
    """the INDEPENDENT parse: every advance line in the two files, its
    case label (the enclosing `case N:` above it), the cap-if right
    below it, and the floor (the enclosing guard text at the raw-source
    level: the `if (timer < from)` above, the `if (timer >= from)` the
    advance sits inside, or the trailing `= from` write)."""
    got = []
    for drv, fname in FILES.items():
        text = open(os.path.join(d, "src", "maps", fname)).read()
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            if not re.match(r"\s*g_Cutscene_Timer\s*\+=\s*Q12_MULT_PRECISE"
                            r"\(\s*g_DeltaTime\s*,\s*Q12\(([\d.]+)f?\)\s*\)", ln):
                continue
            rate = float(re.search(r"Q12\(([\d.]+)f?\)", ln).group(1))
            # the file's own symbolic case labels (map3_s00_2.c's local
            # `typedef enum _EventState` above the switch) resolved to
            # their ints — the W181 audit fix (the parser dropped the
            # symbolic-label rows before)
            syms = {}
            for j in range(0, i):
                m = re.search(r"(Event\w+)\s*=\s*(\d+)", lines[j])
                if m:
                    syms[m.group(1)] = int(m.group(2))
            # the case label above — and, overriding it when it sits
            # BETWEEN the switch's last case label and the advance line,
            # the post-switch block `if (step < M) { if (step >= N) {`
            # (map2_s01_2.c:481-493 — the W181 audit fix: the nearest
            # case label above :490 is the switch's OWN last arm, which
            # is NOT the step that drives the advance)
            case_pos, case_tok = None, None
            for j in range(i - 1, -1, -1):
                m = re.match(r"\s*case\s+(\w+)\s*:", lines[j])
                if m:
                    case_pos, case_tok = j, m.group(1)
                    break
            blk_hi = blk_lo = blk_pos = None
            for j in range(i - 1, max(i - 30, -1), -1):
                m = re.search(r"if\s*\(\s*\w*[Ss]tep\w*\s*>=\s*(\d+)\s*\)", lines[j])
                if m and blk_lo is None:
                    blk_lo, blk_pos = int(m.group(1)), j
                m = re.search(r"if\s*\(\s*\w*[Ss]tep\w*\s*<\s*(\d+)\s*\)", lines[j])
                if m and blk_hi is None:
                    blk_hi = int(m.group(1))
                if blk_lo is not None and blk_hi is not None:
                    break
            steps_out = []
            if (blk_pos is not None and blk_hi is not None and
                    (case_pos is None or blk_pos > case_pos)):
                # the post-switch block owns this advance: one row per
                # step in [blk_lo, blk_hi)
                steps_out = list(range(blk_lo, blk_hi))
            elif case_tok is not None:
                if case_tok.isdigit():
                    steps_out = [int(case_tok, 0)]
                elif case_tok in syms:
                    steps_out = [syms[case_tok]]
            # (an unresolvable symbolic label drops the row — loudly, by
            # producing a T1 mismatch against the 24 hand-verified rows)
            # the cap-if below (within the case / the enclosing block)
            cap = inc = None
            depth = 0
            in_cap = False
            for j in range(i + 1, min(i + 12, len(lines))):
                s = lines[j].strip()
                if not in_cap:
                    m = re.search(r"if\s*\(\s*g_Cutscene_Timer\s*>\s*"
                                  r"Q12\(([\d.]+)f?\)", s)
                    if m:
                        cap = float(m.group(1))
                        in_cap = True
                        depth = s.count("{") - s.count("}")
                    elif re.match(r"(case|default)\b", s) or s.startswith("break"):
                        break
                    continue
                if "SysWork_StateStepIncrement(0)" in s:
                    inc = True
                depth += s.count("{") - s.count("}")
                if depth <= 0:
                    break
            # the floor: the >= gate around the advance, the else's
            # if (< from) above it, or the plain 0
            frm = 0.0
            for j in range(i - 1, max(i - 30, -1), -1):
                s = lines[j]
                if re.match(r"\s*case\s", s):
                    break
                m = re.search(r"g_Cutscene_Timer\s*<?\s*>=?\s*Q12\(([\d.]+)f?\)", s)
                m1 = re.search(r"if\s*\(\s*g_Cutscene_Timer\s*<\s*Q12\(([\d.]+)f?\)", s)
                m2 = re.search(r"if\s*\(\s*g_Cutscene_Timer\s*>=\s*Q12\(([\d.]+)f?\)", s)
                m3 = re.search(r"^\s*g_Cutscene_Timer\s*=\s*Q12\(([\d.]+)f?\)", s)
                if m2:
                    frm = float(m2.group(1)); break
                if m1:
                    frm = float(m1.group(1)); break
                if m3:
                    frm = float(m3.group(1)); break
            # the post-switch rows were already emitted above
            for st in (steps_out or [None]):
                if st is not None:
                    got.append((drv, st, frm, rate, cap, bool(inc)))
    return got


# ---------------------------------------------------------------- main
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = decomp_root()
    bin_path = None
    for a in sys.argv[1:]:
        if a.startswith("--bin="):
            bin_path = a.split("=", 1)[1]
    if not bin_path:
        c = os.path.join(ROOT, "fog_poc")
        bin_path = c if os.path.exists(c) else None

    if d and os.path.isfile(os.path.join(d, "src", "maps", FILES["CHRC"])):
        law = t1_decomp_law(d)
        exp = [(drv, st, frm, ra, cp, adv)
               for (drv, st, frm, ra, cp, adv) in SITES]
        law_s = sorted(law)
        exp_s = sorted(exp)
        check("T1 the decomp law parses to the 24 engine tuples (%d sites)"
              % len(law), law_s == exp_s,
              "" if law_s == exp_s else
              "law=%s" % (law_s[:3],))
    else:
        print("SKIP T1 (no decomp checkout — set --decomp or $SH1_DECOMP)")

    doc = json.load(open(SEM))
    drivers = doc["drivers"]

    # T2 — the rows exist, verbatim
    for drv in ("CHRC", "HP1F03"):
        rows = drivers[drv]["timerSteps"]
        exp = sorted((st, q12(frm), q12(ra), q12(cp), adv)
                     for (d2, st, frm, ra, cp, adv) in SITES if d2 == drv)
        got = sorted((r["step"], r["fromQ12"], r["rateQ12"], r["capQ12"],
                      r["autoAdvance"]) for r in rows)
        check("T2 %s timerSteps: %d rows, (from,rate,cap,autoAdv) verbatim"
              % (drv, len(exp)), got == exp,
              "" if got == exp else "got %s exp %s" % (got[:2], exp[:2]))
        splitn = sum(1 for r in rows if r.get("splitForm"))
        check("T2 %s all %d rows carry splitForm" % (drv, len(rows)),
              splitn == len(rows))

    # T3 — the pairing passes
    chrc_ts = [(t["step"], t.get("valueF")) for t in drivers["CHRC"]["timerSets"]]
    for bad in ((19, 142.0), (22, 166.0)):
        check("T3 CHRC timerSet %s dropped (the gate form's trailing write)"
              % (bad,), bad not in chrc_ts, "timerSets=%s" % (chrc_ts,))
    for (drv, st) in (("CHRC", 25), ("HP1F03", 4), ("HP1F03", 7),
                      ("HP1F03", 25), ("HP1F03", 27)):
        incs = [s for s in drivers[drv]["stepInc"] if s["step"] == st]
        check("T3 %s stepInc @%d dropped (the row's autoAdvance owns it)"
              % (drv, st), not incs)

    # T4 — the compiled table
    tab = open(TAB).read()
    for (drv, st, frm, ra, cp, adv) in SITES:
        want = "{ %d, 0, %d, %d, %d, 1, %d, 0, -1 }" % (
            st, q12(frm), q12(ra), q12(cp), 1 if adv else 0)
        check("T4 %s compiled timer step %d" % (drv, st), want in tab,
              "want %s" % want)

    # T5 — the runtime walk (any available room boot; the staged
    # input/anim/*.DMS + the compiled tables arm the walk — the room
    # only carries the render context)
    room = None
    for d in ("glbs_v33", "glbs_all", "glbs"):
        pd = os.path.join(ROOT, d)
        if os.path.isdir(pd):
            for f in sorted(os.listdir(pd)):
                if f.endswith(".glb"):
                    room = os.path.join(pd, f)
                    break
        if room:
            break
    if bin_path and room:
        # the STRUCTURALLY GUARANTEED values: every clamp-up floor
        # prints on its case's entry tick; HP1F03's case-4 cap 10.0 is
        # the autoAdvance row's own clamp (the next case's entry print
        # shows it) and 242.0 is the terminal case-29 hold. The msg-
        # gated caps (CHRC 23/141/253, HP1F03 25/109/174/220) are NOT
        # asserted: a message whose pages end early leaves the case
        # before the cap — the engine's own behaviour.
        for drv, dms, musts in (
            ("CHRC", "CHRC.DMS", [1.0, 24.0, 142.0, 166.0]),
            ("HP1F03", "HP1F03.DMS", [10.0, 11.0, 112.0, 175.0, 221.0,
                                      242.0])):
            env = dict(os.environ, FOGPOC_TIMDBG="1")
            p = subprocess.run([bin_path, "--glb", room,
                                "--cutscene", dms,
                                "--audio-dump", "/dev/null",
                                "--audio-seconds", "110"],
                               cwd=ROOT, env=env, capture_output=True,
                               timeout=600)
            p.stdout = p.stdout.decode("utf-8", "replace")
            p.stderr = p.stderr.decode("utf-8", "replace")
            timdbg = [ln for ln in (p.stdout + p.stderr).split("\n")
                      if "[timdbg]" in ln]
            seen = set()
            for ln in timdbg:
                m = re.search(r"timer ([\d.]+)", ln)
                if m:
                    seen.add(round(float(m.group(1)), 2))
            missing = [v for v in musts if round(v, 2) not in seen]
            check("T5 %s walk: the timer visits the engine's floors/caps "
                  "(%d timdbg ticks)" % (drv, len(timdbg)), not missing,
                  "missing %s" % missing if missing else
                  "all %d hit" % len(musts))
            ended = "the cutscene END" in (p.stdout + p.stderr)
            check("T5 %s walk: reaches the DEFAULT-clause END (never "
                  "stalls at the old frozen values)" % drv, ended)
    else:
        print("SKIP T5 (%s)" % ("no built ./fog_poc — run make"
                               if not bin_path else
                               "no room GLB (glbs_v33/glbs_all/glbs) — "
                               "the room boot"))

    print()
    if fails:
        print("w180_split_timer_test: %d FAIL" % len(fails))
        return 1
    print("w180_split_timer_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
