#!/usr/bin/env python3
"""w197_last5_chain_test.py — W197-LAST5: THE 4696 CHAIN-LINE GATE.

THE BLOCK (the W188 census's LAST5 E2E fail "the LAST12 4696 chain line"):
booting `--cutscene LAST5` on ER03FD is NOT a standalone walk — the engine's
finale master chains THREE sub-drivers in one boot, and the census (branch
wt/w188-sweep @ 99b8282, docs/cutscene_audit/W188/defects.json) measured the
chain walk firing only LAST5's own 16 lines: the LAST12 god-birth prelude
segment (its 26 message pages + the 4696 direct XA) never ran. That tree
predated the W134 chain-prelude commit 9073c4d2 (LAST5's compiled chain
gained the [LAST12 fg1] first segment); this gate pins the FIXED law at
runtime so the prelude segment can never silently drop again (the W153
own-fns filter dropped it once — nothing in the repo's battery would have
caught it: driver_semantics_test checks the chain DATA only, and the
standalone 4696 assertion lives in chara_voices_test.py's LAST12 row).

THE LAW (silent-hill-decomp @ ae9ba34f3, src/maps/map7_s03/map7_s03_3.c —
the no-vial default, every savegame flag FALSE, the headless walk's path):
  1. The master func_800E3390 (:5256) case 0 queues LAST12.DMS into
     FS_BUFFER_20 (:5307); case 1 with EventFlag_449 CLEAR runs
     `D_800F4805++; func_800E4714();` (:5331-5332) — the god-birth walks
     FIRST in the chain boot. (The 449-TRUE prelude func_800E3F30 (:5666,
     msgs 15/21/22/23, table D_800ED768) never runs headless.)
  2. func_800E4714 (the god-birth, fn group 1, timer 0..341) plays msgs
     24/30/31/35/44/49 at steps 3/5/11/12/13/15 with the ONE shared
     audioCmds array g_Cutscene_MapMsgAudioCmds (the cursor
     g_Cutscene_MapMsgAudioIdx reset to 0 at its case 0, :5863) — 26
     finished pages = array idx 0..25:
       4811 4717 4773 4787 4725 4783 | 4761 | 4804 4736 4813 4805 |
       4748 4730 4763 4738 4707 4744 4754 4737 4766 | 4715 4757 4760
       4727 4726 | 4709
     (msgs 24 = 6 pages, 30 = 1, 31 = 4, 35 = 9, 44 = 5, 49 = 1).
  3. THE 4696 LINE: step 16 (:5967-5969) `SD_Call(Sfx_XaAudio600)` =
     4696 (include/bodyprog/sound/sfx_ids.h:412) — a DIRECT XA fire,
     UNGUARDED by any flag, then SysWork_StateStepIncrement(0).
  4. Step 29 (:6082-6091): vial -> LAST3.DMS else LAST5.DMS (FS_BUFFER_18);
     the headless flags-FALSE default queues LAST5 (:6089). default
     (:6099-6102): steps[0]=0; D_800F4805++ -> the master's case 3.
  5. Case 3 no-vial (:5347) -> func_800E70F0 (LAST5 fn 0, timer 0..68):
     its case 0 (:7019) RESETS g_Cutscene_MapMsgAudioIdx = 0 and uses its
     OWN table D_800ED88C — msgs 74/76/78/80 at steps 1/2/3/4 fire
       4756 4758 4791 4740 4705 4695 (6 pages).
     THE CURSOR-RESET LAW: the god-birth's leftover array tail (idx 26 =
     4735, idx 27 = the 0 terminator) is NEVER consumed — 4735 is a dead
     tail entry in the no-vial chain (the W195-LAST12 derivation's "4735
     left for the NEXT player" claim is disproven by :7019: the index
     resets AND the table swaps; no later player reads
     g_Cutscene_MapMsgAudioCmds again).
  6. The Incubator-death continuation (event 582 ->
     func_800E3D18 :5594 -> func_800E7380 :5612, fn group 1): case 0
     resets the idx (:7101), writes timer Q12(69.0) (:7102), fires
     `SD_Call(Sfx_XaAudio602)` = 4698 (:7104, sfx_ids.h:414), then msgs
     82/84/86/87/90 at steps 3/4/8/9/10 fire D_800ED898's 9:
       4808 4803 4790 4810 4779 4798 4789 4755 4797.
  => THE FULL CHAIN, IN ORDER: 26 pages + 4696 + 6 pages + 4698 + 9 pages
     = 43 XA dialogue lines. (The compiled chain:
     src/sh1_dms_dr_tab.h k_semCChains "LAST5" -> [LAST12 fg1, LAST5 fn0,
     LAST5 fn1]; the walk's segment hand-off resets the audio cursor each
     segment, src/sh1_dms.c sh1_dms_chain_segment0/:8676-8679.)

THIS GATE: boots ER03FD + LAST5 headless (the voiceline-coverage harness's
own chain boot, 420 s = the CHAIN_FLOOR budget) and asserts the runtime
sequence above. The fire lines are matched in BOTH print forms — the
payload-backed "[audio] dialogue XA fires: sfxId N" (sh1_audio.c:5737) and
the data-only "[audio] dialogue XA sfxId N: no payload staged ...
the fire COMPLETES" (sh1_audio.c:5656, the rip's chara-GLB payload gap —
the fire's task-pool timeline arms either way) — so the gate holds on any
corpus vintage, with or without glbs_chara staged.

Usage: python3 tools/tests/w197_last5_chain_test.py [BIN]
       BIN defaults to the repo's ./fog_poc.  The room GLB comes from
       $W197_LAST5_GLB or glbs_all/ER03FD.glb (the staged corpus).
Exit 0 PASS / 1 FAIL.  The dump goes to a temp dir (never the repo).
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))   # tools/tests
REPO = os.path.dirname(os.path.dirname(HERE))      # the repo root

BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
GLB = os.environ.get("W197_LAST5_GLB") or \
    os.path.join(REPO, "glbs_all", "ER03FD.glb")

# ------------------------------------------------------------ the law ----
# the god-birth's 26 pages (g_Cutscene_MapMsgAudioCmds idx 0..25) + 4696,
# then LAST5 fn0's 6 (D_800ED88C), 4698, then fn1's 9 (D_800ED898)
CHAIN_XA = [
    4811, 4717, 4773, 4787, 4725, 4783,              # msg 24 (6 pages)
    4761,                                             # msg 30 (1 page)
    4804, 4736, 4813, 4805,                           # msg 31 (4 pages)
    4748, 4730, 4763, 4738, 4707, 4744, 4754, 4737,   # msg 35 (9 pages)
    4766,
    4715, 4757, 4760, 4727, 4726,                     # msg 44 (5 pages)
    4709,                                             # msg 49 (1 page)
    4696,                                             # :5968 the 4696 line
    4756, 4758, 4791, 4740, 4705, 4695,               # msgs 74/76/78/80
    4698,                                             # :7104 the 4698 line
    4808, 4803, 4790, 4810, 4779, 4798, 4789, 4755,   # msgs 82..90
    4797,
]
# the message starts, in walk order: (msgIdx, step) — the fn-group steps
# repeat across segments (msg 24 @ step 3 in LAST12 fg1 vs msg 78 @ step 3
# in LAST5 fn0), so the ORDER of the prints is the load-bearing signal
CHAIN_MSGS = [(24, 3), (30, 5), (31, 11), (35, 12), (44, 13), (49, 15),
              (74, 1), (76, 2), (78, 3), (80, 4),
              (82, 3), (84, 4), (86, 8), (87, 9), (90, 10)]

FIRED_RE = re.compile(
    r"\[audio\] dialogue XA (?:fires: sfxId (\d+)|sfxId (\d+): no payload "
    r"staged)")
MSGSTART_RE = re.compile(r"msg (\d+) starts at step (\d+)")
STEPTRACE_RE = re.compile(r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.]+)")

fails = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % note) if note else ""))
    if not ok:
        fails.append(name)


def main():
    if not os.path.isfile(BIN):
        print("FATAL: no built binary at %s (run `make`)" % BIN)
        return 1
    if not os.path.isfile(GLB):
        print("FATAL: no staged ER03FD corpus at %s (the glbs_all staging; "
              "or set W197_LAST5_GLB)" % GLB)
        return 1

    tmp = tempfile.mkdtemp(prefix="w197l5_")
    wav = os.path.join(tmp, "dlg_last5.wav")
    env = dict(os.environ)
    # the [audio] fire lines are LOG_DBG (sh1_log.h:37 — the verbose tier);
    # the [cutscene] row prints ride sh1_dms_step_trace() (sh1_dms.c:218-222
    # — verbose || FOGPOC_CUTTRACE).  Both families are needed.
    env["FOGPOC_VERBOSE"] = "1"
    env["FOGPOC_CUTTRACE"] = "1"
    env["FOGPOC_STEPTRACE"] = "1"   # the stderr [steptrace] fn/timer ticks
    env.setdefault("SH1_DECOMP", "/home/z/my-project/repos/decomp")
    cmd = [BIN, "--glb", GLB, "--cutscene", "LAST5",
           "--audio-dump", wav, "--audio-seconds", "420"]
    p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True,
                       text=True, errors="replace", timeout=900)
    out = (p.stdout or "") + (p.stderr or "")
    with open(os.path.join(tmp, "chain.log"), "w") as f:
        f.write(out)

    check("the chain boot (rc=0, %s)" % " ".join(cmd[1:3]), p.returncode == 0,
          "rc=%s" % p.returncode)

    # 1. THE 4696 CHAIN LINE + the full ordered sequence -----------------
    fired = [int(a or b) for a, b in FIRED_RE.findall(out)]
    check("the chain fires all %d XA dialogue lines in the engine order "
          "(26 god-birth pages + 4696 + 6 + 4698 + 9)" % len(CHAIN_XA),
          fired == CHAIN_XA,
          "got %d: %s%s" % (len(fired), " ".join(map(str, fired[:16])),
                            " ..." if len(fired) > 16 else ""))
    check("THE 4696 CHAIN LINE fires inside the chain "
          "(func_800E4714 case 16, map7_s03_3.c:5968 — UNGUARDED)",
          4696 in fired)
    check("the 4698 line fires (func_800E7380 case 0, :7104)",
          4698 in fired)
    # 2. the row prints (the walk's own SD_Call rows) --------------------
    check("the step-16 row prints: [cutscene] step 16: SD_Call(4696)",
          "[cutscene] step 16: SD_Call(4696)" in out)
    check("the fn1-case-0 row prints: [cutscene] step 0: SD_Call(4698)",
          "[cutscene] step 0: SD_Call(4698)" in out)
    # 3. THE CURSOR-RESET LAW (:7019/:7101) ------------------------------
    # the god-birth's leftover array tail (idx 26 = 4735) never fires —
    # func_800E70F0's case 0 resets the audioIdx AND swaps to D_800ED88C
    check("the 4735 dead tail NEVER fires (the :7019 cursor reset + the "
          "D_800ED88C table swap — no player reads "
          "g_Cutscene_MapMsgAudioCmds again)",
          4735 not in fired)
    # 4. the message starts, in walk order -------------------------------
    starts = [(int(a), int(b)) for a, b in MSGSTART_RE.findall(out)]
    check("the 15 message starts fire in chain order "
          "(24/30/31/35/44/49 -> 74/76/78/80 -> 82/84/86/87/90)",
          starts == CHAIN_MSGS, "got %s" % starts)
    # 5. the 3-segment fn-group walk (the compiled chain) ----------------
    fns = []
    for _, fn, _t in STEPTRACE_RE.findall(out):
        if not fns or fns[-1] != int(fn):
            fns.append(int(fn))
    check("the fn-group walk is the 3-segment chain LAST12 fg1 -> LAST5 "
          "fn0 -> LAST5 fn1 (k_semCChains, src/sh1_dms_dr_tab.h)",
          fns == [1, 0, 1], "got %s" % fns)
    # 6. the container law ------------------------------------------------
    check("the master's case-0 LAST12 queue fires (the chain boot's own "
          "container load, :5307)",
          "Fs_QueueStartRead(FILE_ANIM_LAST12_DMS, FS_BUFFER_20)" in out)
    check("the god-birth's case-29 LAST5 queue fires (the no-vial default, "
          ":6089)",
          "Fs_QueueStartRead(FILE_ANIM_LAST5_DMS, FS_BUFFER_18)" in out)
    check("the case-29 vial branch is correctly NOT taken (the headless "
          "flags-FALSE default, :6082-6086)",
          re.search(r"step 29: Fs_QueueStartRead\(FILE_ANIM_LAST3_DMS\) — "
                    r"the guard branch not taken", out) is not None)
    # 7. the END ----------------------------------------------------------
    check("the chain walk reaches its END (the DEFAULT clause)",
          "the DEFAULT clause — the cutscene END" in out)
    # 8. W203: the default-clause HIDE rows --------------------------------
    # the god-birth fn0's own `default:` body (map7_s03_3.c:7062-7068) runs
    # `D_800F4805++; func_800E9490(&NPC_CHARA(1))` — the Dahlia HIDE —
    # BEFORE the master advances to the farewell segment: she is GONE
    # before "Thank you daddy" plays (the owner's "characters that are
    # supposed to be visible only at a specific time never disappear"
    # defect class; the 8-site family: LAST5 :7066, LAST3 :6574-6575,
    # LAST4 :6925, LAST12 :5832, ENDAA/ENDAB :7601, ENDC :7985 — the
    # W203 sem_default_spawns2_rows fire at the chain hand-off)
    i_hide = out.find("[cutscene] step -1: func_800E9490(&NPC_CHARA(1))")
    check("the fn0 default-clause Dahlia HIDE fires (the step -1 "
          "spawns2 row, map7_s03_3.c:7066)", i_hide >= 0)
    i_ep = out.find("msg 82 starts at step")
    check("the HIDE precedes the farewell's first line (the engine's "
          "sub-fn default -> master advance order)",
          0 <= i_hide < i_ep if (i_hide >= 0 and i_ep >= 0) else False)

    print()
    print("log: %s" % os.path.join(tmp, "chain.log"))
    if fails:
        print("FAILURES (%d): %s" % (len(fails), "; ".join(fails)))
        return 1
    print("ALL PASS — the LAST5 chain law (26 pages + 4696 + 6 + 4698 + 9, "
          "the 4735 dead tail never fired)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
