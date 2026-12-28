#!/usr/bin/env python3
"""cutscene_restart_test.py — W137: R starts a cutscene over.

THE LAW (the K_R block of live_action, sh1_main.c): "the restart ==
fresh-session contract — a booted --cutscene replays from its frame 0".
The driver's step walk owns the scene, and R rewound only its clock: in
mid-scene the walk went on from the step it was in, and after the END the
scene ended again on the next tick.

This builds a small program around the repo's own unity source, walks a
cutscene, calls the real live_action(K_R) and compares the next 300 ticks
(group, step, timer, Harry's state and the status it writes) with the first
run's.

Usage: python3 tools/tests/cutscene_restart_test.py
Env: CORPUS (the dir holding glbs_all/; default the repo); CC.
Exit 0 PASS / 1 FAIL.
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CORPUS = os.environ.get("CORPUS", REPO)
SRC = r'''
#define main fog_poc_main
#include "%s"
#undef main
static int harry;
static void tick(void) {
    int steps, pose = 0;
    sh1_dms_player_step(&g_cutPlayer, 1.0 / 30.0);
    harry = sh1_dms_player_step_status(&g_cutPlayer, 0, &steps, &pose);
    harry = g_cutPlayer.semPlState * 1024 + harry * 2 + pose;
    sh1_cutscene_border_tick(136);
    sh1_screen_fade_tick(136, 0);
}
int main(int argc, char **argv) {
    static LiveApp A; static Scene sc; static int f[300][4];
    Sh1DmsPlayer *p = &g_cutPlayer;
    int n = atoi(argv[2]), k, bad = -1;
    A.R.sc = &sc;
    sh_env_set_pair(&A.env, 7, 7);
    if (argc < 3 || !sh1_dms_load(&p->dms, argv[1])) return 2;
    cutscene_arm_loaded(&A.ovr, 1.0, 0, argv[1]);
    for (k = 0; k < n && !p->ended; k++) {
        tick();
        if (k < 300) {
            f[k][0] = p->semFnIdx; f[k][1] = p->semStep;
            f[k][2] = p->timerQ12; f[k][3] = harry;
        }
    }
    int step = p->semStep, ended = p->ended;
    live_action(&A, K_R, 1);
    for (int i = 0; i < 300 && i < k; i++) {
        tick();
        if (bad < 0 && (f[i][0] != p->semFnIdx || f[i][1] != p->semStep ||
                        f[i][2] != p->timerQ12 || f[i][3] != harry)) bad = i;
    }
    printf("RESULT ticks=%%d step=%%d ended=%%d first=%%d\n", k, step, ended,
           bad);
    return 0;
}
'''
fails = 0
if not os.path.isfile(os.path.join(CORPUS, "glbs_all", "ER04FD.glb")):
    print("[SKIP] no GLB corpus under %s" % CORPUS)
    sys.exit(0)
with tempfile.TemporaryDirectory() as tmp:
    c, exe = os.path.join(tmp, "r.c"), os.path.join(tmp, "r")
    open(c, "w").write(SRC % os.path.join(REPO, "src", "fog_poc.c"))
    subprocess.run([os.environ.get("CC", "cc"), "-O1", "-std=c99", "-w",
                    "-o", exe, c, "-lm"], check=True)
    for name, ticks in (("NURSE2", 300), ("DWSTWY", 9000), ("HSPTL2", 600),
                        ("OPEN", 300)):
        out = subprocess.run([exe, name, str(ticks)], cwd=CORPUS,
                             capture_output=True, text=True,
                             errors="replace", timeout=280).stdout
        r = [ln for ln in out.split("\n") if ln.startswith("RESULT")]
        ok = bool(r) and r[0].endswith("first=-1")
        fails += not ok
        print("[%s] %s after %s ticks: R replays the scene from its first "
              "step — %s" % ("PASS" if ok else "FAIL", name, ticks,
                             r[0] if r else "no result"))
print("FAILURES: %d" % fails if fails else
      "ALL PASS — R starts a cutscene over")
sys.exit(1 if fails else 0)
