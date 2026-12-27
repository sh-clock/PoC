#!/usr/bin/env python3
"""w197_amuse2_chain_test.py — W197-1 gate: the AMUSE2/AMUSE2B audioCmd
chain-fire law (the largest real voiceline defect family of the W188
census — AMUSE2 "12/34 fired", AMUSE2B "22/34 fired, 12 missing").

THE ENGINE LAW (silent-hill-decomp, re-derived line-by-line this wave):

  ONE driver plays BOTH DMS files — func_800E3EF4
  (src/maps/map6_s04/map6_s04_2.c:2719): AMUSE2.DMS queued at case 0
  (:2754), AMUSE2B.DMS at case 43 (:3018), the SAME FS_BUFFER_14.

  Event_DisplayMapMsgWithAudio (src/bodyprog/events/events_util.c:564-580):
      if (mapMsgState == MapMsgState_SelectEntry0) step++;
      else if (mapMsgState == MapMsgState_Finish)
          { SD_Call(audioCmds[*audioIdx]); *audioIdx += 1; }
  fires the NEXT audioCmd on EVERY MapMsgState_Finish return:
    - the INIT tick (map_msg.c:118-120: isMsgStringSet false->true
      returns Finish) — one fire per FRESH message start;
    - every page-chain advance (map_msg.c:282-283: the Terminate-form
      successor chain returns Finish) — one fire per chained page,
      EXCEPT the ~J2 (VoiceStream) successor whose advance returns Idle
      BEFORE the fire (map_msg.c:271-275).
  The FINAL page (~E form) finishes via SelectEntry0 (map_msg.c:303-317)
  — no fire, the step advances.

  THE CURSOR: D_800ED5AC resets ONLY at case 0 (`D_800ED5AC = 0`,
  map6_s04_2.c:2752). NOTHING resets it at the case-43 swap — the ONE
  machine's cursor carries 13 consumed fires into the AMUSE2B half, so
  the first AMUSE2B-phase fire is audioCmds[13] = 4656.

  THE CONTINUATION RULE (the W195 session's 27-fire claim was WRONG):
  a LATER row with the SAME msgIdx whose case runs while the prior
  instance is still live does NOT re-INIT (map_msg.c:74-77: the
  activeMapMsgIdx equality leaves isMsgStringSet armed) — no INIT fire.
  msg54@49 and msg71@57 are CONTINUATIONS: the case-47 timer row
  (:3052, 10.0 rate, 0.0->10.0, autoAdvance=true) advances the step at
  1.0 s while the 2-page msg54 needs ~5.5 s; the case-55 timer row
  (:3092, 10.0 rate, 32.0->80.0, autoAdvance=true) advances at 4.8 s
  while the 3-page msg71 needs ~10.6 s. msg47@7/@9 (AMUSE2 half) are
  BOTH fresh: the 1-page ~J0(1.0) message finishes ~1.7 s in, before
  the case-7 timer's 3.8 s auto-advance (:2808, (10.0, 1.0, 39.0,
  false, true)).

  ENGINE FIRE SEQUENCE (audioCmds = D_800EBA64[34] + the one-word
  read-past at idx 34 — the u16 at 0x800EE0C8 = D_800EBAA8, a bool
  written false at case 10 (:2826): SD_Call(0), a NO-OP):
    AMUSE2 phase (steps 4..42): 13 fires, idx 0-12
      msg42@4 (5 pages: 42,43,44,45,46), msg47@7 (1), msg47@9 (1),
      msg48@17 (1), msg49@20 (1), msg50@23 (1), msg51@33 (1),
      msg52@42 (2 pages: 52,53)
    AMUSE2B phase (steps 47..62): 22 fires, idx 13-34
      msg54 instance (2: the case-47 INIT + ONE chain — the case-49 row
      is a continuation), msg56@51 (2), msg58@52 (4), msg62@53 (9),
      msg71 instance (3: the case-55 INIT + TWO chains — the case-57
      row is a continuation), msg74@60 (1), msg75@62 (1)
    => the AMUSE2 walk (ONE machine, both halves) fires 35 values
       (idx 0-34); the STANDALONE AMUSE2B walk fires the SAME 22
       AMUSE2B-phase values (idx 13-34, the boot cursor seeded at 13).

THIS GATE:
  1. THE DECOMP LAW — the 17 Event_DisplayMapMsgWithAudio(&D_800EBA64)
     sites at their exact lines; D_800ED5AC = 0 ONLY at :2752; the two
     autoAdvance=true timer rows that make msg54@49/msg71@57
     continuations; the MAP_MESSAGES page chains (the ~E forms) for
     msgs 42-75; NO ~J2/~S2/~S3/~Y codes in the range (the plain
     voice-page class).
  2. THE STAGED TRUTH — tools/driver_semantics.json's D_800EBA64 values
     + audioAdjacent[0] == the pinned literals.
  3. THE SEED — src/sh1_dms.c carries the split-second-half boot seed
     (sem_boot_audio_seed + the walk-head one-shot).
  4. THE E2E — the AMUSE2 walk fires all 35 values IN ORDER, carries
     the cursor across the swap (no reset at steps 43-46), and reaches
     the DEFAULT-clause END; the AMUSE2B standalone walk seeds at 13
     and fires the 22 AMUSE2B-phase values IN ORDER. The AMUSE2B checks
     are the OLD-code discriminator: the unfixed tree armed the cursor
     at 0 and fired audioCmds[0] = 4633 first.

Usage: python3 tools/tests/w197_amuse2_chain_test.py [--bin <fog_poc>]
Env: SH1_DECOMP (default /home/z/my-project/repos/decomp).
Exit 0 PASS / 1 FAIL.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[sys.argv.index("--bin") + 1] if "--bin" in sys.argv else \
    os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/decomp")

# the D_800EBA64[34] staging (tools/driver_semantics.json arrays.D_800EBA64;
# the W120-proven BIN law) + the one read-past word (idx 34 = the u16 at
# 0x800EE0C8 = D_800EBAA8, false at every AMUSE2/AMUSE2B fire site).
VALUES = [4633, 4642, 4579, 4637, 4594, 4653, 4657, 4634, 4644, 4651, 4641,
          4627, 4596, 4656, 4626, 4620, 4648, 4582, 4647, 4610, 4574, 4632,
          4590, 4581, 4578, 4613, 4573, 4602, 4568, 4606, 4638, 4572, 4625,
          4650]
ADJ0 = 0

# the engine fire index sequence per walk (derived above)
AMUSE2_IDX = list(range(0, 35))          # 13 (AMUSE2 half) + 22 (AMUSE2B)
AMUSE2B_IDX = list(range(13, 35))        # the seeded standalone boot

fails = []


def check(name, cond, detail=""):
    print("[%s] %s%s" % ("PASS" if cond else "FAIL", name,
                         (" — " + detail) if detail else ""))
    if not cond:
        fails.append(name)
    return 0 if cond else 1


def fire_values(idxs):
    out = []
    for i in idxs:
        out.append(VALUES[i] if i < len(VALUES) else ADJ0)
    return out


# ---------------------------------------------------------------- 1. decomp
mapc_path = os.path.join(DECOMP, "src/maps/map6_s04/map6_s04_2.c")
if not os.path.isfile(mapc_path):
    print("[SKIP] no decomp at %s (set SH1_DECOMP)" % DECOMP)
else:
    src = open(mapc_path, encoding="utf-8", errors="replace").read()
    lines = src.splitlines()

    # (a) the 17 WithAudio(&D_800EBA64) sites at their exact lines
    SITES = [(4, 2795, 42), (7, 2807, 47), (9, 2820, 47), (17, 2860, 48),
             (20, 2880, 49), (23, 2898, 50), (33, 2955, 51), (42, 3002, 52),
             (47, 3051, 54), (49, 3060, 54), (51, 3074, 56), (52, 3078, 58),
             (53, 3082, 62), (55, 3091, 71), (57, 3100, 71), (60, 3114, 74),
             (62, 3124, 75)]
    bad = []
    for step, ln, msg in SITES:
        t = lines[ln - 1] if ln - 1 < len(lines) else ""
        if not re.search(r"Event_DisplayMapMsgWithAudio\(%d, &D_800ED5AC, "
                         r"&D_800EBA64\)" % msg, t):
            bad.append("case %d: line %d is %r" % (step, ln, t.strip()))
    check("1a the 17 msg sites (cases 4..62, &D_800ED5AC/&D_800EBA64)",
          not bad, "; ".join(bad) if bad else "all 17 pinned")

    # (b) D_800ED5AC = 0 ONLY at case 0's :2752 inside func_800E3EF4
    fn = src[src.index("void func_800E3EF4(void)"):]
    fn = fn[:fn.index("\nvoid ")]
    resets = [i + 1 for i, l in enumerate(fn.splitlines())
              if re.search(r"D_800ED5AC\s*=\s*0\s*;", l)]
    check("1b the audioIdx resets ONLY at case 0 (map6_s04_2.c:2752)",
          resets == [34] and "D_800ED5AC = 0;" in lines[2751],
          "resets at fn-relative %r (absolute 2752 expected only)"
          % [r + 2718 for r in resets])

    # (c) the two autoAdvance=true timer rows (the continuation makers)
    #     case 47's timer row is :3052; case 55's is :3092
    t47 = "".join(lines[3050:3054])
    t55 = "".join(lines[3090:3094])
    check("1c case 47's timer auto-advance (10.0, 0.0->10.0, true)",
          "Event_CutsceneTimerAdvance" in t47 and "Q12(10.0f), Q12(0.0f), "
          "Q12(10.0f), false, true" in t47,
          "the 1.0 s advance that leaves msg54 live at case 49")
    check("1c case 55's timer auto-advance (10.0, 32.0->80.0, true)",
          "Event_CutsceneTimerAdvance" in t55 and "Q12(10.0f), Q12(32.0f), "
          "Q12(80.0f), false, true" in t55,
          "the 4.8 s advance that leaves msg71 live at case 57")
    # case 7's own timer row (:2808) — the 3.8 s auto-advance BOTH msg47
    # rows are fresh against (the 1-page message finishes ~1.7 s in)
    t7 = "".join(lines[2805:2810])
    check("1c case 7's timer auto-advance (10.0, 1.0->39.0, true) — the "
          "msg47@9 row is a FRESH instance",
          "Event_CutsceneTimerAdvance" in t7 and "Q12(10.0f), Q12(1.0f), "
          "Q12(39.0f), false, true" in t7,
          "3.8 s > the 1-page ~J0(1.0) message's ~1.7 s")

    # (d) the MAP_MESSAGES page chains: rows 42..75, the ~E forms
    m = re.search(r"const char\* MAP_MESSAGES\[\] = \{(.*?)\n\};", src, re.S)
    rows = {}
    if m:
        for rm in re.finditer(r"/\* (\d+) \*/ \"(.*?)\"",
                              m.group(1), re.S):
            rows[int(rm.group(1))] = rm.group(2)
    check("1d the MAP_MESSAGES table parsed (rows 42..75)",
          all(i in rows for i in range(42, 76)), "%d rows" % len(rows))
    # a row ENDS the instance iff it carries ~E; else it chains to the
    # next overlay row (the engine's g_MapMsg_CurrentIdx++ walk)
    def chain_len(first):
        n, i = 1, first
        while i in rows and "~E" not in rows[i]:
            i, n = i + 1, n + 1
        return n if i in rows and "~E" in rows[i] else -1
    want_chain = {42: 5, 47: 1, 48: 1, 49: 1, 50: 1, 51: 1, 52: 2,
                  54: 2, 56: 2, 58: 4, 62: 9, 71: 3, 74: 1, 75: 1}
    got = {k: chain_len(k) for k in want_chain}
    check("1d the page chains (Terminate rows chain, ~E rows end)",
          got == want_chain, "got %r" % got)
    # no select / VoiceStream codes in the whole range (the plain class)
    codes = set()
    for i in range(42, 76):
        codes |= set(re.findall(r"~([A-Z0-9])", rows.get(i, "")))
    check("1d no ~J2/~S2/~S3/~Y codes in msgs 42..75 (the plain class)",
          codes <= {"J", "E", "N", "C", "D", "L", "H"},
          "codes: %s" % sorted(codes))

# ------------------------------------------------------- 2. the staged truth
sem_path = os.path.join(REPO, "tools", "driver_semantics.json")
if os.path.isfile(sem_path):
    sem = json.load(open(sem_path, encoding="utf-8"))
    arr = sem["drivers"]["AMUSE2"]["arrays"]["D_800EBA64"]
    check("2a the staged D_800EBA64 values == the pinned 34",
          arr["values"] == VALUES and arr["count"] == 34,
          "count %d" % arr.get("count", -1))
    m42 = [x for x in sem["drivers"]["AMUSE2"]["msgs"]
           if x.get("step") == 42][0]
    check("2b the staged audioAdjacent[0] == %d (D_800EBAA8's u16)" % ADJ0,
          m42.get("audioAdjacent", [None])[0] == ADJ0,
          "adjacent %r" % (m42.get("audioAdjacent", [])[:3],))
    # the walk's own staging: every AMUSE2/AMUSE2B msg row carries the
    # same 34-value array (the ONE machine's &D_800EBA64)
    same = all(x.get("audioCmds") == VALUES
               for x in sem["drivers"]["AMUSE2"]["msgs"] +
               sem["drivers"]["AMUSE2B"]["msgs"])
    check("2c both halves' rows stage the ONE array", same)
else:
    check("2 the staged driver_semantics.json present", False, sem_path)

# ------------------------------------------------------------- 3. the seed
dms_src = open(os.path.join(REPO, "src", "sh1_dms.c"),
               encoding="utf-8", errors="replace").read()
check("3 the split-second-half boot seed (sem_boot_audio_seed + the "
      "walk-head one-shot)",
      "static void sem_boot_audio_seed" in dms_src and
      "semAudioSeedDone = 1;\n        sem_boot_audio_seed(p);" in dms_src,
      "sh1_dms.c W197-1 block")

# ------------------------------------------------------------------ 4. E2E
def run_walk(name, frames):
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    glb = os.path.join(REPO, "glbs_all", "APUFFFF.glb")
    if not os.path.isfile(glb):
        return None, ""
    p = subprocess.run([BIN, "--glb", glb, "--cutscene", name, "--no-hud",
                        "--benchmark", str(frames), "--fps", "30"],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       errors="replace", timeout=580)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def fire_seq(log):
    """the fire sequence from the steptrace's audioIdx progression: each
    increment = one fire of the value at the PRIOR cursor (the engine's
    SD_Call(audioCmds[*audioIdx]); *audioIdx += 1)."""
    idxs = [int(m.group(1)) for m in re.finditer(
        r"\[steptrace\] step=\d+ fn=\d+ timer=\S+ msgIdx=-?\d+ "
        r"audioIdx=(\d+)", log)]
    seq, cur = [], None
    for i in idxs:
        if cur is not None and i > cur:
            for k in range(cur, i):
                seq.append(VALUES[k] if k < len(VALUES) else ADJ0)
        cur = i
    return seq, (idxs[0] if idxs else None), cur


rc, log = run_walk("AMUSE2", 4700)
if log == "":
    print("[SKIP] the E2E (no glbs_all/APUFFFF.glb staged)")
else:
    check("4a AMUSE2: the walk exits 0", rc == 0)
    seq, first, last = fire_seq(log)
    want = fire_values(AMUSE2_IDX)
    check("4a AMUSE2: all 35 engine values fire IN ORDER (idx 0-34)",
          seq == want, "fired %d: %r%s" %
          (len(seq), seq[:6], "..." if len(seq) > 6 else ""))
    # the swap carry: the cursor holds 13 across the case-43..46 window
    swaps = re.findall(r"\[steptrace\] step=4[3-6] fn=\d+ timer=\S+ "
                       r"msgIdx=-1 audioIdx=(\d+)", log)
    check("4a AMUSE2: the cursor carries 13 across the swap "
          "(no reset at cases 43-46)",
          swaps and all(s == "13" for s in swaps),
          "idx at 43-46: %r" % sorted(set(swaps)))
    check("4a AMUSE2: the DEFAULT-clause END",
          "the DEFAULT clause — the cutscene END" in log)

rc, log = run_walk("AMUSE2B", 4100)
if log == "":
    print("[SKIP] the E2E (no glbs_all/APUFFFF.glb staged)")
else:
    check("4b AMUSE2B: the walk exits 0", rc == 0)
    check("4b AMUSE2B: the boot seeds the cursor at 13 "
          "(the engine's ONE D_800ED5AC never resets at the swap)",
          "the audioCmds cursor seeded at 13" in log)
    seq, first, last = fire_seq(log)
    want = fire_values(AMUSE2B_IDX)
    check("4b AMUSE2B: the 22 AMUSE2B-phase values fire IN ORDER "
          "(idx 13-34; the first fire is 4656 — the OLD code fired 4633)",
          seq == want, "fired %d: %r%s" %
          (len(seq), seq[:6], "..." if len(seq) > 6 else ""))
    check("4b AMUSE2B: the DEFAULT-clause END",
          "the DEFAULT clause — the cutscene END" in log)

print("w197_amuse2_chain_test: %s" %
      ("ALL PASS" if not fails else "%d FAIL" % len(fails)))
sys.exit(0 if not fails else 1)
