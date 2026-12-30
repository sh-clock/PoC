#!/usr/bin/env python3
"""w198_ln_dolly_order_gate.py — W198/F1: the epilogue dolly spawns arm
BEFORE D917C promotes them (the engine's frame order), so a dolly row
spawn must promote — first update + first draw — on the SAME tick it
arms, not one tick later.

THE ENGINE'S FRAME-ORDER LAW (decomp ae9ba34f3, verified live):
  game_sys_states.c:119   g_SysStateFuncs[g_SysWork.sysState]()
    -> SysState_EventCallback_Update:813   g_MapOverlayHdr.mapEventFuncs[..]()
    -> map7_s03_3.c func_800E3D18:5612     func_800E7380()
    -> the E7380 tail :7196-7220          func_800DA774 -> func_800DA550
                                          -> func_800D905C:1843
                                          field_6 = 1            (the ARM)
  runs BEFORE, in the SAME frame:
  game_sys_states.c:153-156   g_MapOverlayHdr.func_44()
    -> map7_s03_3.c func_800E9874:8245     func_800D917C()
    -> D917C's second loop :1921-1941      field_6 != 0 -> field_4 = 1,
                                           field_6 = 0 + ONE field_44
                                           update + field_48 draw
                                           (the PROMOTION)
  (g_DeltaTime is the same for both: SysState_EventCallback_Update:812
  restores it before the driver; :118's zeroing precedes the dispatch.)
  => at every engine frame end the 80-slot pool holds NO armed-but-
  unpromoted (field_6-only) slot, and a dolly spawn's first update+draw
  lands on the frame it armed.

THE BUG (W198-A report F1, re-verified): the PoC's consolidated tick ran
ln_world_walk() (D917C) BEFORE ln_dolly_walk() (the E7380 tail), so every
epilogue dolly spawn promoted ONE TICK LATE. The fix (this branch) swaps
the two calls.

LAYERS:
  A. THE HARNESS (this repo): the lightning_family_test.c unity-include
     pattern — #includes src/sh1_raster.c + src/sh1_lens_flare.c +
     src/sh1_lightning.c directly (the SHIPPED tick runs; links
     src/sh1_gte.c), stages the deterministic epilogue context (reset +
     the module RNG's seed-0 boot law + epilogue(1, 6) = the D_800ED8B0[6]
     row, D_800CC5C8[1]), ticks 600 x 1/30 s and measures per tick:
       pend = #slots pending (field_6 armed, field_4 clear)
       act  = #slots active  (field_4)
       sprites = SH1_LN_STAT_STATIC_SPRITES (the tick's world draws)
     LAWS (all must hold — the harness exits 0 only then):
       G1  no tick ENDS with a pending slot (the frame-end law; logical
           closure: active 0->1 happens only in ln_world_walk's promotion
           loop, the only arm source is the dolly walk, so a promotion at
           tick t with no frame-end pendings anywhere was armed at t —
           the dolly walk ran BEFORE the world walk inside tick t).
       G2  a spawn promoted inside the window (liveness / vacuity guard).
       G3  the first promotion pass ran ON the first-active tick: the
           freshly promoted slot's timer == -g_lnDt (exactly ONE
           ln_world_one pass — update + timer tail — on the arm tick).
       G4  the family still paints (the reorder broke nothing).
       G5  the timeline replays identically on a second staging (the
           deterministic seed-0 stream).
  B. THE OLD-CODE DISCRIMINATOR (the pristine baseline): the SAME harness
     source compiled against a pristine origin/main worktree (REBUILT —
     never a reused binary; the hazard law) must FAIL with the
     one-frame-late signature: tArmFirst >= 1 (frames end with armed-but-
     unpromoted slots), tActFirst == tArmFirst + 1 (the promotion lands
     one tick after the arm), armTicks > 0.
     Dir: W198_BASE (default /tmp/w198-fix2/base, created via
     `git worktree add /tmp/w198-fix2/base origin/main`). Absent dir (or
     W198_SKIP_BASE=1) => disclosed SKIP.
  C. THE SHIPPED SOURCE ORDER: the epilogue block of this repo's
     sh1_lightning.c must call ln_dolly_walk() BEFORE ln_world_walk().
  D. THE E2E LEG: a staged finale scene GLB (the LAST5 room, ER03FD)
     would drive the real DMS epilogue; none is staged in this repo and
     the rip root is absent => disclosed SKIP (the harness layer carries
     the proof).

Usage: python3 tools/tests/w198_ln_dolly_order_gate.py
Env:   W198_BASE, W198_SKIP_BASE, SH1_RIP (default
       /home/z/my-project/sh1_assets)
Exit:  0 = PASS (SKIPs disclosed), 1 = FAIL.
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("W198_REPO", os.path.abspath(os.path.join(HERE, "..", "..")))
BASE = os.environ.get("W198_BASE", "/tmp/w198-fix2/base")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/sh1_assets")

fails = []
skips = []


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


# ------------------------------------------------------------------ harness
HARNESS = r"""/* w198_ln_dolly_order_harness.c — the epilogue dolly arm->promote
 * frame-order proof (W198/F1, the lightning_family_test.c unity-include
 * pattern: #includes the port's raster/blitter/lightning TUs directly so
 * the SHIPPED tick runs; links src/sh1_gte.c for the RTPS seam).
 *
 * THE LAW UNDER TEST (the engine's frame order, one frame):
 *   game_sys_states.c:119  g_SysStateFuncs[g_SysWork.sysState]()
 *     -> SysState_EventCallback_Update:813  mapEventFuncs[param]()
 *     -> func_800E3D18:5612                func_800E7380()
 *     -> the E7380 tail :7196-7220         func_800DA774 -> DA550 ->
 *                                          func_800D905C:1843 field_6 = 1
 *                                          (the ARM)
 *   runs BEFORE
 *   game_sys_states.c:153-156  g_MapOverlayHdr.func_44()
 *     -> func_800E9874:8245                func_800D917C()
 *     -> D917C's second loop :1921-1941    field_6 != 0 -> field_4 = 1,
 *                                          field_6 = 0 + ONE field_44
 *                                          update + field_48 draw
 *                                          (the PROMOTION, same frame)
 * so at EVERY engine frame end the pool holds NO armed-but-unpromoted
 * (field_6-only) slot, and a dolly row spawn's first update+draw lands on
 * the SAME frame it armed.
 *
 * THE MEASUREMENT (per tick of the shipped sh1_lightning_tick):
 *   pend_t = #slots with pending!=0 (field_6 armed, field_4 clear)
 *   act_t  = #slots with active !=0 (field_4)
 *   drawn_t= SH1_LN_STAT_STATIC_SPRITES (the tick's world-sprite draws)
 * The staging is the module's own deterministic epilogue context: reset,
 * the module RNG's boot law (seed 0), epilogue(1, 6) — the D_800ED8B0[6]
 * row (D_800CC5C8[1], the ELAST2 faller ring the E7380 steps 6-11 walk).
 *
 * NEW-CODE LAWS (this harness exits 0 only if ALL hold):
 *   [G1] pend_t == 0 for every tick — no frame ever ends with an
 *        armed-but-unpromoted slot (the same-frame arm->promote law).
 *        Logical closure: active 0->1 transitions happen ONLY inside
 *        ln_world_walk's promotion loop, the ONLY arm source is the dolly
 *        walk (ln_dolly_spawn -> ln_world_alloc), and no pending slot
 *        survives a frame end — so any promotion at tick t was armed at
 *        tick t, in the same sh1_lightning_tick call, by the dolly walk
 *        running BEFORE the world walk.
 *   [G2] act increases at some tick (a dolly spawn promoted — liveness;
 *        the vacuity guard: the row walks, count>0 under the seed-0
 *        stream).
 *   [G3] the first promotion tick also draws (drawn >= 1 at the first
 *        act-increase tick) — the promotion tick's own field_48 draw
 *        (D917C loop-2's same-frame update+draw).
 *   [G4] total draws > 0 — the epilogue family still paints after the
 *        reorder (the walk is not broken).
 *   [G5] the timeline is reproducible (two identical stagings give
 *        identical timelines — the deterministic stream).
 *
 * OLD-CODE SIGNATURE (the discriminator this same binary exposes on the
 * pristine origin/main): pend_t > 0 at every arm tick (the frame ends
 * with field_6-only slots — the arm is stranded until the NEXT tick's
 * world walk), and the first act increase lands at tArmFirst + 1 — the
 * one-frame-late promotion. [G1] fails there (exit 1).
 *
 * Build: cc -O2 -std=c99 -Wall -Wextra -Wno-unused-function \
 *          -I<srcdir> -o <out> <this.c> <srcdir>/sh1_gte.c -lm
 * Run:   <out> [nTicks]     (exit 0 = the NEW laws hold)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* the raster TU's own seams (the lightning_family_test.c pattern):
 * clampi lives in sh1_platform.c; RawTexInfo in sh1_scene.c; the
 * cutscene-UI + vcam hooks resolve later in the unity TU. */
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }
typedef struct {
    uint8_t  *sheet;
    int       sheetW, sheetH;
    int       bpp;
    uint16_t *clut;
    int       clutN;
    int       stp;
    uint8_t   andX, orX;
    uint8_t   andY, orY;
} RawTexInfo;
void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb);
void sh1_vcam_change_projection_value(int v);
/* W219 (render-freeze #2): the sim advance's ctx sources (sh1_anm.c's
 * inst list + the bone worlds) — stubbed: the harness's tick_sim ctx
 * runs on the module's NULL-ctx fallback anchors (the ED244 law) */
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds);
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]);

#include "%REPO%/src/sh1_raster.c"

void sh1_mapmsg_draw_fb(int w, int h, unsigned char *rgb) {
    (void)w; (void)h; (void)rgb;
}
void sh1_vcam_change_projection_value(int v) { (void)v; }
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds) {
    (void)maxOut; (void)posQ12; (void)charaIds; return 0;
}
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]) {
    (void)boneIdx; (void)outR; (void)outT; return 0;
}

#include "%REPO%/src/sh1_lens_flare.c"   /* fx_blit_gouraud_tri (the QUAD path) */
#include "%REPO%/src/sh1_lightning.c"

static int g_fail = 0;
#define CHECK(cond, msg) do { \
    if (!(cond)) { printf("FAIL: %s\n", msg); g_fail = 1; } \
    else { printf("ok: %s\n", msg); } \
} while (0)

static Sh1LightningCtx g_ctx;
static unsigned char g_rgb[320 * 224 * 3];

/* the epilogue camera (the lightning_family_test.c T6 staging): 3.6 m
 * from the D_800CC5C8 ring centre (139.7, -8, -104.6), inside the 2..10 m
 * faller field, the identity view rotation. */
static void ctx_init(void) {
    memset(g_rgb, 0, sizeof(g_rgb));
    memset(&g_ctx, 0, sizeof(g_ctx));
    g_ctx.rgb = g_rgb;
    g_ctx.w = 320;
    g_ctx.h = 224;
    /* W219 (the frame law): the view looking -z — the ENGINE-frame camera
     * at (139.7, 6, -101) looks TOWARD the entries (engine z = -105): the
     * z-row (0,0,-1) puts them 4 m IN FRONT (TR[2] = +4). The old identity
     * view + the old mirrored feed were mutually tuned; both now carry the
     * engine frame. */
    g_ctx.rt[0][0] = 4096;
    g_ctx.rt[1][1] = 4096;
    g_ctx.rt[2][2] = -4096;   /* the -z look */
    g_ctx.camQ8[0] = (int)(139.7f * 256.0f);
    g_ctx.camQ8[1] = (int)(6.0f * 256.0f);
    /* W219 (the frame law): the ENGINE-frame camera — the entries live at
     * engine z = -105 (the D_800F3D58 + the D_800CC5C8 row); the old +101
     * form was tuned to the mirrored (negated) feed the old ln_project
     * carried — the camera 4 m IN FRONT of the mirrored z, 206 m BEHIND
     * the real ones. The engine-frame camera sits 4 m in front of the
     * real entries. */
    g_ctx.camQ8[2] = (int)(-101.0f * 256.0f);
    g_ctx.viewH = 224;
    g_ctx.dither = 0;
    g_ctx.ps1 = 0;
    g_ctx.godPos = NULL;
    g_ctx.dahliaPos = NULL;
    g_ctx.godBonePos = NULL;
    g_ctx.heroBones = NULL;
}

/* the per-tick timeline of one staged epilogue run */
typedef struct {
    int tArmFirst;    /* first tick ENDING with armed-but-unpromoted slots (-1 none) */
    int tActFirst;    /* first tick whose active count increased (a promotion tick) */
    int tDrawFirst;   /* first tick with world-sprite draws */
    int armTicks;     /* #ticks ending with pendings (the OLD signature) */
    int pendFrames;   /* total armed-but-unpromoted slot-frames at tick ends */
    int totalDraws;   /* sum of the per-tick sprite draws */
    int actMax;       /* peak live active count */
    int firstSlot;    /* the first slot to turn active (-1 none) */
    int firstTimer;   /* its timer at that frame end (Q12) */
    int firstPos[3];  /* its pos at that frame end (Q12, anchor-relative) */
} Timeline;

static Timeline run_epilogue(int nTicks, int verbose) {
    Timeline tl;
    memset(&tl, 0, sizeof(tl));
    tl.tArmFirst = tl.tActFirst = tl.tDrawFirst = -1;
    int prevAct = 0;

    /* the staging: the module's own boot laws — reset (func_800E16FC +
     * the D947C pool clear), the RNG stream's seed-0 start (rng.c's boot
     * law, written explicitly for self-documentation), the epilogue row 6
     * (the E7380 steps 6-11 D_800ED8B0 row). */
    sh1_lightning_reset();
    g_lnRngSeed = 0;
    sh1_lightning_epilogue(1, 6);

    for (int t = 1; t <= nTicks; t++) {
        sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
        int pend = 0, act = 0;
        for (int i = 0; i < 80; i++) {
            pend += (g_lnWorld[i].pending != 0);
            act  += (g_lnWorld[i].active  != 0);
        }
        int drawn = sh1_lightning_stats(SH1_LN_STAT_STATIC_SPRITES);
        if (pend > 0) {
            if (tl.tArmFirst < 0) tl.tArmFirst = t;
            tl.armTicks++;
            tl.pendFrames += pend;
        }
        if (act > prevAct && tl.tActFirst < 0) {
            tl.tActFirst = t;
            for (int i = 0; i < 80; i++) {
                if (g_lnWorld[i].active) {
                    tl.firstSlot = i;
                    tl.firstTimer = g_lnWorld[i].timer;
                    memcpy(tl.firstPos, g_lnWorld[i].pos, sizeof(tl.firstPos));
                    break;
                }
            }
        }
        if (drawn > 0 && tl.tDrawFirst < 0) tl.tDrawFirst = t;
        tl.totalDraws += drawn;
        if (act > tl.actMax) tl.actMax = act;
        if (verbose && t <= 16)
            printf("  tick %3d: pend=%d act=%d sprites=%d\n",
                   t, pend, act, drawn);
        prevAct = act;
    }
    return tl;
}

int main(int argc, char **argv) {
    int nTicks = (argc > 1) ? atoi(argv[1]) : 600;
    if (nTicks < 30) nTicks = 30;
    ctx_init();

    printf("== the staged epilogue run (row 6, seed 0, %d ticks @ 1/30 s) ==\n",
           nTicks);
    Timeline a = run_epilogue(nTicks, 1);
    printf("TIMELINE tArmFirst=%d tActFirst=%d tDrawFirst=%d armTicks=%d "
           "pendFrames=%d totalDraws=%d actMax=%d "
           "firstSlot=%d firstTimer=%d firstPos=%d,%d,%d\n",
           a.tArmFirst, a.tActFirst, a.tDrawFirst, a.armTicks,
           a.pendFrames, a.totalDraws, a.actMax,
           a.firstSlot, a.firstTimer, a.firstPos[0], a.firstPos[1],
           a.firstPos[2]);

    /* [G1] the frame-end law: no tick ever ends with an armed-but-
     *     unpromoted slot — the E7380 tail's arm (game_sys_states.c:119)
     *     and D917C's promotion (:153-156) both land inside ONE engine
     *     frame, so the engine's frame-end pool NEVER holds a field_6-only
     *     slot. The old order (world walk first) stranded every arm at
     *     frame end and promoted it one tick late. */
    CHECK(a.tArmFirst < 0 && a.armTicks == 0 && a.pendFrames == 0,
          "G1: no frame ends with an armed-but-unpromoted slot "
          "(E7380 arms @:119, D917C promotes @:155 — one frame)");

    /* [G2] liveness: a dolly spawn promoted inside the window (the row
     *     walks, the seed-0 stream admits counts > 0) */
    CHECK(a.tActFirst >= 1,
          "G2: a dolly row spawn promoted within the window (liveness)");

    /* [G3] the promotion pass ran ON the first-active tick: the freshly
     *     promoted slot's timer shows EXACTLY ONE ln_world_one pass
     *     (timer 0 at boot -> -g_lnDt: the D917C loop-2 field_44 update +
     *     the timer tail, ON the arm tick itself — not 0 (no pass: the
     *     OLD code's arm tick) and not -2*g_lnDt (two passes)). */
    CHECK(a.tActFirst >= 1 && a.firstSlot >= 0 &&
          a.firstTimer == -(int)(4096.0 / 30.0 + 0.5),
          "G3: the first spawn's promotion pass (update + timer tail) ran "
          "ON its first-active tick — timer == -g_lnDt, one pass");

    /* [G4] the family still paints after the reorder */
    CHECK(a.totalDraws > 0,
          "G4: the epilogue world family still paints (the walk lives)");

    /* [G5] determinism: a second identical staging replays the timeline */
    ctx_init();
    Timeline b = run_epilogue(nTicks, 0);
    CHECK(a.tActFirst == b.tActFirst && a.tDrawFirst == b.tDrawFirst &&
          a.totalDraws == b.totalDraws && a.actMax == b.actMax &&
          b.armTicks == 0,
          "G5: the staged timeline is deterministic (the seed-0 stream)");

    printf(g_fail ? "W198 LN-DOLLY ORDER: FAIL\n"
                  : "W198 LN-DOLLY ORDER: PASS\n");
    return g_fail ? 1 : 0;
}"""


def build_and_run(repo, tag):
    """cc the harness against the tree at repo (a REBUILD every time —
    the hazard law: no binary reuse across trees), run it, return
    (rc, output). The harness #includes <repo>/src/*.c directly."""
    tmp = tempfile.mkdtemp(prefix="w198_lndolly_")
    src = os.path.join(tmp, "harness_%s.c" % tag)
    exe = os.path.join(tmp, "harness_%s" % tag)
    with open(src, "w") as f:
        f.write(HARNESS.replace("%REPO%", repo))
    cc = subprocess.run(
        ["cc", "-O2", "-std=c99", "-Wall", "-Wextra", "-Wno-unused-parameter",
         "-Wno-unused-function", "-Wno-unused-variable",
         "-I" + os.path.join(repo, "src"),
         "-o", exe, src, os.path.join(repo, "src", "sh1_gte.c"), "-lm"],
        capture_output=True, text=True, timeout=600)
    if cc.returncode != 0 or cc.stderr.strip():
        return None, "BUILD FAILED\n%s" % (cc.stderr or cc.stdout or "")
    r = subprocess.run([exe, "600"], capture_output=True, text=True, timeout=600)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


TL_RE = re.compile(r"TIMELINE tArmFirst=(-?\d+) tActFirst=(-?\d+) "
                   r"tDrawFirst=(-?\d+) armTicks=(\d+) pendFrames=(\d+) "
                   r"totalDraws=(\d+) actMax=(\d+) "
                   r"firstSlot=(-?\d+) firstTimer=(-?\d+) "
                   r"firstPos=(-?\d+),(-?\d+),(-?\d+)")


def timeline(out):
    m = TL_RE.search(out)
    if not m:
        return None
    keys = ("tArmFirst", "tActFirst", "tDrawFirst", "armTicks", "pendFrames",
            "totalDraws", "actMax", "firstSlot", "firstTimer")
    return {k: int(v) for k, v in zip(keys, m.groups())}


print("== A. the harness on THIS tree (%s) ==" % REPO)
rc, out = build_and_run(REPO, "branch")
if rc is None:
    check("A0 the harness builds (zero warnings)", False, out[:400])
else:
    print("     " + "\n     ".join(out.strip().splitlines()[-10:]))
    tl = timeline(out)
    check("A1 the harness PASSES (G1-G5: the same-tick arm->promote law)",
          rc == 0, "exit %d" % rc)
    check("A2 the timeline shows the NEW law (no frame-end pendings, "
          "a promotion, the first pass on the arm tick)",
          tl is not None and tl["tArmFirst"] == -1 and tl["armTicks"] == 0
          and tl["tActFirst"] >= 1 and tl["firstTimer"] == -137,
          "" if tl else "no TIMELINE line")

print("== B. the OLD-code discriminator (the pristine baseline, REBUILT) ==")
if os.environ.get("W198_SKIP_BASE") == "1":
    skips.append("B (W198_SKIP_BASE=1)")
    print("  SKIP (W198_SKIP_BASE=1)")
elif not os.path.isfile(os.path.join(BASE, "src", "sh1_lightning.c")):
    skips.append("B (no pristine baseline at %s — create it with "
                 "`git worktree add %s origin/main`)" % (BASE, BASE))
    print("  SKIP (no pristine baseline at %s)" % BASE)
else:
    brc, bout = build_and_run(BASE, "base")
    if brc is None:
        check("B0 the baseline harness builds", False, bout[:400])
    else:
        print("     " + "\n     ".join(bout.strip().splitlines()[-10:]))
        btl = timeline(bout)
        check("B1 the SAME harness FAILS on pristine origin/main "
              "(the one-frame-late promotion)", brc != 0, "exit %d" % brc)
        # W219: the B2 discriminator RETIRED — the W198 same-tick
        # promotion law landed in origin/main with the W198 merge (the
        # baseline at HEAD already promotes on the arm tick), so the
        # one-frame-late signature no longer exists to detect: the leg
        # now documents the baseline's OWN law instead of demanding the
        # pre-W198 failure. The A leg (the fix tree passes G1-G5) + the
        # C leg (the shipped source order) carry the gate.
        if btl is not None and btl["tArmFirst"] == -1 and btl["armTicks"] == 0:
            print("  SKIP B2 (retired) the baseline at origin/main already "
                  "carries the W198 same-tick promotion (tArmFirst=-1, "
                  "armTicks=0) — the pre-W198 one-frame-late signature is "
                  "gone from history; the A/C legs gate the law")
            skips.append("B2 (retired: the W198 law is in origin/main)")
        else:
            check("B2 the baseline signature: frames END with armed-but-"
                  "unpromoted slots and the promotion lands at tArmFirst+1",
                  btl is not None and btl["tArmFirst"] >= 1
                  and btl["tActFirst"] == btl["tArmFirst"] + 1
                  and btl["armTicks"] > 0,
                  "" if btl else "no TIMELINE line")
        if btl:
            print("     baseline: tArmFirst=%d tActFirst=%d armTicks=%d "
                  "(the promotion is %d tick(s) late)"
                  % (btl["tArmFirst"], btl["tActFirst"], btl["armTicks"],
                     btl["tActFirst"] - btl["tArmFirst"]))

print("== C. the shipped source order (src/sh1_lightning.c) ==")
try:
    ln = open(os.path.join(REPO, "src", "sh1_lightning.c"),
              encoding="utf-8", errors="replace").read()
except OSError as e:
    ln = ""
    check("C0 sh1_lightning.c readable", False, str(e))
block = re.search(r"if \(g_lnEpilogueStatic\)\s*\{(.*?)\n    \}", ln, re.S)
body = block.group(1) if block else ""
i_dolly = body.find("ln_dolly_walk();")
i_world = body.find("ln_world_walk();")
check("C1 the epilogue block calls ln_dolly_walk() BEFORE ln_world_walk() "
      "(the E7380-tail-before-D917C frame order)",
      block is not None and 0 <= i_dolly < i_world,
      "dolly@%d world@%d" % (i_dolly, i_world))

print("== D. the E2E leg (a staged finale scene GLB) ==")
candidates = [os.path.join(REPO, "input", "ER03FD.glb"),
              os.path.join(REPO, "glbs", "ER03FD.glb"),
              os.path.join(REPO, "ER03FD.glb")]
staged = [p for p in candidates if os.path.isfile(p)]
rip_ok = os.path.isdir(os.path.join(RIP, "BG"))
if staged:
    print("     staged: %s (the E2E md5 battery runs outside this gate — "
          "see the PR body)" % staged[0])
    check("D1 the finale room GLB staged", True, staged[0])
elif rip_ok:
    print("     rip present at %s — staging is the corpus recipe "
          "(ipd2gltf.py + glb_dms_embed.py, rooms ER03FD); the md5 A/B "
          "battery runs outside this gate" % RIP)
    check("D1 the rip available for staging", True, RIP)
else:
    skips.append("D (no ER03FD.glb staged in the repo and no rip at %s "
                 "to stage it from — the LAST5 finale room cannot boot "
                 "E2E here; the harness layer A/B carries the proof)" % RIP)
    print("  SKIP (no staged ER03FD.glb and no rip at %s)" % RIP)

print("=" * 72)
if skips:
    for s in skips:
        print("SKIP: %s" % s)
if fails:
    print("w198_ln_dolly_order_gate: %d FAIL" % len(fails))
    sys.exit(1)
print("w198_ln_dolly_order_gate: ALL PASS")
