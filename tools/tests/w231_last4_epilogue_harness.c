/* ==================================================================== */
/* w231_last4_epilogue_harness.c — the W231 LAST4 epilogue-static        */
/* lifecycle harness: the REAL semantics walk (the w156_counter_walk_     */
/* harness's include/stub chain) driving the REAL lightning module (the   */
/* lightning_family_test.c unity-include pattern: sh1_raster.c +         */
/* sh1_lens_flare.c + sh1_lightning.c in the SAME TU, so the module's    */
/* statics are probeable), fused per tick exactly as the engine frames   */
/* them: the update phase (game_sys_states.c:119 -> the map-event fn —   */
/* sh1_dms_player_step, whose sem_enter_step fires the k_semLnHooks      */
/* rows), then the draw phase (:153-156 -> func_800E9874 —              */
/* sh1_lightning_tick) with the frame's fade advance between them        */
/* (the live frame's own call, sh1_main.c:712).                          */
/*                                                                        */
/* THE LAW UNDER TEST (map7_s03_3.c, verified against the decomp):        */
/*   func_800E62CC (LAST4's fn) case 0 (:6624): D_800F4820 = 0 — the      */
/*      fn-ENTRY clear; case 11 (:6716-6720): SysWork_StateStepIncrement */
/*      (0); D_800F4820 = 1; D_800F4824 = 0; flag 593 — the ARM (after    */
/*      the increment, consumed by the same tick's per-frame hook         */
/*      func_800E9874 :8233-8252 — D5E78 interference + D7D08 noise grid */
/*      + D917C the 80-slot static pool; NO dolly rows: the              */
/*      D_800ED8B0[step] walk is func_800E7380's OWN tail :7196-7220,    */
/*      the ONLY D_800ED8B0 walker in the overlay).                      */
/*   Contrast LAST5 (func_800E7380): case 5 arms the same flag            */
/*   (:7138-7139) AND its own tail walks the dolly rows every tick        */
/*   (:7196-7220).                                                       */
/*   The map boot: Map_WorldObjectsInit (:8142) resets the family at      */
/*   every map load (D_800F4820 = 0 :8172 + func_800E16FC :8175).         */
/*                                                                        */
/* LAWS (exit 0 only if ALL hold — the gate's markers):                   */
/*   [A1] the LAST4 walk reaches step 11 (the walk itself is sound).      */
/*   [A2] the family arms at STEP 11's visit (the arm marker's step is    */
/*        11 — BASE: never arms, no marker).                             */
/*   [A3] the interference tick RUNS during the armed window (the staged  */
/*        D_800F2418 slot decays — func_800D5E78 under the E9874 gate;    */
/*        BASE: the slot never decays).                                  */
/*   [B1] the dolly-feed isolation: through the whole LAST4 walk NO       */
/*        world-pool slot ever pendings/actives (the E7380-tail-only      */
/*        law; the regression guard for a naive act-3 reuse).            */
/*   [C1] the LAST5 contrast walk arms at its case 5 (the E7380 surface   */
/*        still lives) and the dolly rows DO feed it (pendings armed —    */
/*        the LAST5-only law's positive half).                           */
/*   [C2] the consecutive-walk law: LAST4's case-0 visit CLEARS the       */
/*        family LAST5 left armed (BASE: the stale arm persists).        */
/*   [C3] the cleared family RE-ARMS at LAST4's own case 11 (the full     */
/*        clear->arm cycle in one process).                              */
/*   [D1] the production reset's module law: sh1_lightning_reset (the    */
/*        function sh1_main.c's new Map_WorldObjectsInit stand-in calls) */
/*        clears the armed family + the pool (the call SITE itself is     */
/*        the gate's Layer-C source check).                              */
/*                                                                        */
/* usage: w231_last4_epilogue_harness LAST4.DMS LAST5.DMS [MAX_TICKS]     */
/* ==================================================================== */
#include <stdarg.h>
#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include "sh1_audio.c"
#include "sh1_bgm.c"
#include "sh1_sh1x_ot.c"
#include "sh1_camdat.c"
#include "sh1_camera.c"
#include "sh1_fog.c"
#include "sh1_env.c"
#include "sh1_gte.c"
#include "sh1_billboard.c"
#include "sh1_snow.c"
#include "sh1_rain.c"
#include "sh1_glyph.c"
#include "sh1_mapmsg.c"
#include "sh1_ufo.c"
/* W231: the lightning module's own unity chain (the lightning_family_
 * test.c pattern) — raster BEFORE lens_flare BEFORE lightning (the
 * module's static-blitter contract), all BEFORE sh1_dms.c (whose walk
 * consumes the module through sh1_lightning.h). The REAL module runs
 * under the walk — the six w156 lightning stubs are GONE. */
#include "sh1_raster.c"
#include "sh1_lens_flare.c"
#include "sh1_lightning.c"
/* W233 tier repair: sh1_dms.c's W219-A1 keyframe gate (landed with
 * #1239's 1e36d62) calls sh1_anm_player_keyframe (sh1_dms.c:7693); this
 * harness does not include sh1_anm.c, so the stub stands in (return 0 =
 * no playing anim — the gate never passes, the pre-gate walk behavior
 * the harness's own expectations were built on; the harnesses that DO
 * include sh1_anm.c resolve the real export natively — the #1258 law). */
int sh1_anm_player_keyframe(void) { return 0; }

/* W234 tier repair: #1274's KITCHEN1 synth clock (sh1_dms.c:13270's
 * sh1_anm_player_clock_synth_q12 call — the instanced clock's no-player
 * stand-in) re-broke this tier the same way #1239's keyframe gate did:
 * this harness does not include sh1_anm.c, so the stub stands in
 * (return 0 = no armed map row for the seeded status — the walk's own
 * documented never-stall hold, the pre-#1274 behavior this harness's
 * expectations were built on; the harnesses that DO include sh1_anm.c
 * resolve the real export natively — the #1258 seam law). */
int sh1_anm_player_clock_synth_q12(int status, double dt,
                                    int32_t *outClockQ12,
                                    int *outActiveBit) {
    (void)status; (void)dt; (void)outClockQ12; (void)outActiveBit;
    return 0;
}
#include "sh1_dms.c"

/* W205: the 9444 controller-seed stub (the no-sh1_anm.c link law) */
void sh1_anm_chara_spawn_seed(const char *charaName,
                              const char *controllerName, int stateStep) {
    (void)charaName; (void)controllerName; (void)stateStep;
}

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
const char *sh1_anm_dms_chara_name(const char *dmsName) { return dmsName; }
/* the lightning module's host-data seams (sh1_lightning.c's tick_sim
 * consumes them — the w228 harness stubs; no staged charas headless) */
int sh1_chara_inst_list(int maxOut, int32_t posQ12[][3], int *charaIds) {
    (void)maxOut; (void)posQ12; (void)charaIds; return 0;
}
int sh1_anm_player_bone_world(int boneIdx, int32_t outR[9], int32_t outT[3]) {
    (void)boneIdx; (void)outR; (void)outT; return 0;
}
/* W227: the boot-visibility pass's seam (sh1_anm.c:6060 — inert here) */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}
void sh1_anm_player_set_visible(int set) { (void)set; }
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}
int sh1_anm_chara_slot_despawn(const char *charaName) {
    (void)charaName; return 0;
}
void sh1_anm_chara_transparent_set(const char *charaName, int set) {
    (void)charaName; (void)set;
}
void sh1_anm_chara_blend_mode_set(const char *charaName, int abr) {
    (void)charaName; (void)abr;
}
void sh1_anm_transparent_clear(void) { }
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
void sh1_anm_npc_status_increment(const char *charaName) {
    (void)charaName;
}
void sh1_anm_npc_set_control_state(const char *charaName, int controlState) {
    (void)charaName; (void)controlState;
}
void sh1_anm_incubator_twin_set(int monsterTwin) { (void)monsterTwin; }
void sh1_anm_player_set_status(int packedStatus) { (void)packedStatus; }
void sh1_anm_npc_timer_c6(const char *charaName, int32_t c6Q12) {
    (void)charaName; (void)c6Q12;
}
void sh1_anm_timer_c6_clear(void) {}
int sh1_anm_player_anim_clock_q12(int32_t *outClockQ12,
                                  int *outStatusActiveBit) {
    (void)outClockQ12; (void)outStatusActiveBit; return 0;
}
int sh1_anm_player_playback_end(void) { return 0; }
void sh1_anm_player_set_unlocked(int set) { (void)set; }
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
void sh1_anm_npc_set_status_seed(const char *charaName, int packedStatus,
                                 int seedFrom) {
    (void)charaName; (void)packedStatus; (void)seedFrom;
}
void sh1_anm_npc_set_unlock(const char *charaName, int set) {
    (void)charaName; (void)set;
}
int sh1_anm_chara_slot_spawn_at(const char *n, int32_t x, int32_t z, int32_t r) { (void)n;(void)x;(void)z;(void)r; return 0; }
void sh1_anm_chara_spawn_pending(const char *charaName) { (void)charaName; }
void sh1_anm_chara_spawn_place(const char *charaName, int hasPos,
                               int32_t xQ12, int32_t zQ12,
                               int32_t rotYQ312, int stateStep) {
    (void)charaName; (void)hasPos; (void)xQ12; (void)zQ12;
    (void)rotYQ312; (void)stateStep;
}
void sh1_anm_chara_anim_file_restore(void) {}

/* ---- the walk's later-component seams (sh1_vcam.c /                     */
/* ---- sh1_playback_selfview.c — NOT in this TU; the raster/lens_flare    */
/* ---- halves of the W135-A4 END-restore stack they stub in w156 are the  */
/* ---- REAL ones here — sh1_raster.c/sh1_lens_flare.c are included) ------ */
void vcam_cutscene_end(void) {}
void sh1_vcam_change_projection_value(int32_t v) { (void)v; }
void sh1_cutscene_light_restore(void) {}
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}

/* W179/W197/W181/W215: the fire/smoke/blood/glass seams (sh1_fire.c,
 * sh1_smoke.c, sh1_blood.c, sh1_glass.c — the w156 inert stubs; none is
 * LAST4/LAST5's schedule). */
void sh1_fire_cutscene_start(int cfgOverlay, int mode) {
    (void)cfgOverlay; (void)mode;
}
void sh1_fire_kill(void) { }
void sh1_smoke_cutscene_hold(void) { }
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type, int charaId,
                               int charaNpcIdx, int32_t cx, int32_t cy,
                               int32_t cz) {
    (void)px; (void)py; (void)pz; (void)size; (void)type; (void)charaId;
    (void)charaNpcIdx; (void)cx; (void)cy; (void)cz;
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int32_t radius, int32_t colorArg,
                             int32_t growthArg) {
    (void)px; (void)py; (void)pz; (void)radius; (void)colorArg;
    (void)growthArg;
}
void sh1_blood_cutscene_clear(int filtered) { (void)filtered; }
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y,
                              int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}
void sh1_anm_npc_status_decrement(const char *charaName) {
    (void)charaName;
}
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }

/* ---- the harness itself ------------------------------------------------ */

static Sh1LightningCtx g_ctx;
static unsigned char g_rgb[320 * 224 * 3];

/* the camera: (139.7, 6, -101) looking -z — the w228 staging (the static
 * anchor (64, 0, -64) sits behind it; the paints still run, the pool
 * probes below are position-independent) */
static void ctx_init(void) {
    memset(g_rgb, 0, sizeof(g_rgb));
    memset(&g_ctx, 0, sizeof(g_ctx));
    g_ctx.rgb = g_rgb;
    g_ctx.w = 320;
    g_ctx.h = 224;
    g_ctx.rt[0][0] = 4096;
    g_ctx.rt[1][1] = 4096;
    g_ctx.rt[2][2] = -4096;   /* the -z look */
    g_ctx.camQ8[0] = (int)(139.7f * 256.0f);
    g_ctx.camQ8[1] = (int)(6.0f * 256.0f);
    g_ctx.camQ8[2] = (int)(-101.0f * 256.0f);
    g_ctx.viewH = 224;
    g_ctx.dither = 0;
    g_ctx.ps1 = 0;
    g_ctx.godPos = NULL;
    g_ctx.dahliaPos = NULL;
    g_ctx.godBonePos = NULL;
    g_ctx.heroBones = NULL;
}

/* the engine's fused frame: the update phase (the walk's map-event fn —
 * sem_enter_step fires the k_semLnHooks rows) -> the frame's border +
 * fade advances (the main loop's own pumps, sh1_main.c:708-709, verbatim
 * order) -> the draw phase (the per-frame FX hook func_800E9874 —
 * game_sys_states.c:153-156) */
static void fused_frame(Sh1DmsPlayer *p) {
    const double dt = 1.0 / 30.0;
    const int32_t dtQ12 = (int32_t)(dt * 4096.0);
    sh1_dms_player_step(p, dt);
    sh1_cutscene_border_tick(dtQ12);
    sh1_screen_fade_tick(dtQ12, 0);
    sh1_lightning_tick((float)dt, &g_ctx);
}

/* the live arm's own sequence (sh1_main.c:5902 load -> :823 player_init
 * -> :827 attach -> :901 presentation boot); fnGroup > 0 = the w156
 * event-dispatched-group form (LAST5's E7380 walk is fn group 1). */
static int walk_load(Sh1DmsPlayer *p, const char *path, int fnGroup) {
    sh1_dms_free(&p->dms);
    memset(p, 0, sizeof(*p));
    if (!sh1_dms_load(&p->dms, path)) {
        printf("LOAD_FAIL %s\n", path);
        return 0;
    }
    sh1_dms_player_init(p, 1.0);
    sh1_dms_driver_attach(p);
    if (!p->semC) {
        printf("NO_SEMANTICS %s\n", path);
        return 0;
    }
    if (fnGroup > 0) {
        if (fnGroup >= p->semFnGroups) {
            printf("NO_FNGROUP %s %d\n", path, fnGroup);
            return 0;
        }
        p->semFnIdx = fnGroup;
        p->semStep = 0;
    }
    sh1_cutscene_presentation_boot(path);
    return 1;
}

/* the law-marker helper: prints the marker line, counts the FAILs (the
 * exit code mirrors the laws; the gate py parses the markers itself) */
static int g_lawFails = 0;
static void law(const char *name, int ok, const char *fmt, ...) {
    va_list ap;
    printf("%s %s ", name, ok ? "ok" : "FAIL");
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    printf("\n");
    if (!ok) g_lawFails++;
}

static int g_poolLive(void) {
    for (int i = 0; i < 80; i++)
        if (g_lnWorld[i].active || g_lnWorld[i].pending) return 1;
    return 0;
}

/* the step-ENTRY probe: diff semEntered[] across the tick. The ln
 * hooks fire inside sem_enter_step's ONE-SHOT block (after the
 * semEntered guard), so the arming tick is EXACTLY the tick whose
 * diff contains the row's step — immune to the fall-through chains
 * and sem_leave_step's own semAtStep writes (the engine's case-11
 * body increments to 12 then arms, all on the step-11 dispatch tick;
 * the walk fires the hook at step 11's ENTRY, the same tick's draw
 * phase renders the family — the equivalence the row's comment in
 * sh1_dms.c documents). */
static int entered_this_tick(Sh1DmsPlayer *p, const unsigned char *pre,
                             int step) {
    if (step < 0 || step >= SH1_DMS_SEM_STEPS) return 0;
    return !pre[step] && p->semEntered[step];
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: w231_last4_epilogue_harness "
                        "LAST4.DMS LAST5.DMS [MAX_TICKS]\n");
        return 2;
    }
    int maxTicks = argc > 3 ? atoi(argv[2]) : 60000;
    Sh1DmsPlayer *p4 = &g_cutPlayer;         /* the LAST4 walks */
    unsigned char pre[SH1_DMS_SEM_STEPS];

    /* ---- [A]+[B] the LAST4 walk: the case-11 arm, the interference
     * tick, the dolly-feed isolation ------------------------------- */
    sh1_lightning_reset();
    ctx_init();
    g_lnInterference[3] = LN_Q12(2.0f);   /* the staged D_800F2418 decay
                                           * probe (func_800D5E78's slot) */
    if (!walk_load(p4, argv[1], 0)) return 1;
    {
        const int32_t probe0 = LN_Q12(2.0f);
        int reached11 = 0, armed = 0, armStep11 = 0;
        int poolEver = 0, ended = 0;
        for (int tick = 1; tick <= maxTicks; tick++) {
            memcpy(pre, p4->semEntered, sizeof(pre));
            fused_frame(p4);
            if (g_poolLive()) poolEver = 1;
            if (!armed && g_lnEpilogueStatic) {
                armed = 1;
                armStep11 = entered_this_tick(p4, pre, 11);
            }
            if (p4->ended) { ended = 1; break; }
            if (p4->semStep >= 12) reached11 = 1;
            if (reached11 && armed) break;   /* both laws observed */
        }
        law("A1", reached11, "(step %d, ended=%d)", p4->semStep, ended);
        law("A2", armed && armStep11,
            "(armed %d, step 11 entered on the arm tick %d)", armed,
            armStep11);
        law("A3", g_lnInterference[3] < probe0,
            "(interference %d -> %d)", (int)probe0,
            (int)g_lnInterference[3]);
        law("B1", !poolEver, "(poolEver %d — the dolly-feed isolation)",
            poolEver);
    }

    /* ---- [C1] the E7380 surface arms WITH the dolly feed (the
     * LAST5-positive half of the dolly-feed law). The FULL LAST5 DMS
     * walk stalls headlessly inside its container chain (the staged
     * finale room GLB — the w198 gate's Layer-D documented limitation:
     * "a staged finale scene GLB (the LAST5 room, ER03FD) would drive
     * the real DMS epilogue; none is staged in this repo"), so the arm
     * is staged through the E7380 surface ITSELF — the same
     * sh1_lightning_epilogue(1, step) call the walk's case-5 hook row
     * (k_semLnHooks act 3) and the W148 per-tick tail feed make — the
     * w198 harness's own staging form (reset + the seed-0 boot law +
     * epilogue(1, 6) = the D_800ED8B0[6] row). The walk-leg is still
     * ATTEMPTED below as the disclosed diagnostic (C1-WALK, never the
     * assertion): on a staged-GLB environment it arms through the real
     * case-5 row and the diagnostic flips to armed. */
    {
        static Sh1DmsPlayer s_p5;         /* the LAST5 walk-leg attempt */
        int walkArmed = 0;
        if (walk_load(&s_p5, argv[2], 0)) {
            for (int tick = 1; tick <= 4000; tick++) {
                fused_frame(&s_p5);
                if (g_lnEpilogueStatic) { walkArmed = 1; break; }
                if (s_p5.ended) break;
            }
        }
        printf("C1-WALK %s (the LAST5 E2E walk-leg: %s — the w198 Layer-D "
               "documented SKIP class, never the assertion)\n",
               walkArmed ? "armed" : "stalled",
               walkArmed ? "the real case-5 row armed the family" :
               "the headless container chain stalls before fn1 step 5");
    }
    sh1_lightning_reset();
    ctx_init();
    g_lnRngSeed = 0;                     /* the seed-0 boot law (w228) */
    sh1_lightning_epilogue(1, 6);        /* the E7380 case-5 arm + tail */
    {
        int pool5 = 0;
        for (int t = 0; t < 600 && !pool5; t++) {
            sh1_lightning_tick(1.0f / 30.0f, &g_ctx);
            if (g_poolLive()) pool5 = 1;
        }
        law("C1", g_lnEpilogueStatic && pool5,
            "(armed %d pool5 %d — the E7380 surface arms WITH the feed)",
            (int)g_lnEpilogueStatic, pool5);
    }
    /* ---- [C2]+[C3] the consecutive-walk law: LAST4's case-0 visit
     * CLEARS the family the E7380 arm left (BASE: the stale arm
     * persists), then LAST4's own case 11 re-arms it ---------------- */
    {
        int cleared = 0, rearm = 0, rearmStep11 = 0;
        law("C-PRE", g_lnEpilogueStatic != 0,
            "(pre-LAST4 armed %d — the W220 survival law)",
            (int)g_lnEpilogueStatic);
        if (!walk_load(p4, argv[1], 0)) return 1;
        /* the FIRST tick is the case-0 visit: the clear must land */
        fused_frame(p4);
        cleared = !g_lnEpilogueStatic;
        law("C2", cleared, "(cleared %d — the case-0 clear)", cleared);
        /* continue: the family re-arms at LAST4's own case 11 */
        for (int tick = 2; tick <= maxTicks; tick++) {
            memcpy(pre, p4->semEntered, sizeof(pre));
            fused_frame(p4);
            if (!rearm && g_lnEpilogueStatic) {
                rearm = 1;
                rearmStep11 = entered_this_tick(p4, pre, 11);
            }
            if (p4->ended) break;
            if (rearm) break;
        }
        law("C3", rearm && rearmStep11,
            "(rearm %d, step 11 entered on the rearm tick %d)", rearm,
            rearmStep11);
    }

    /* ---- [D] the production reset's module law (the site is the
     * gate's Layer-C source check on sh1_main.c) ------------------- */
    {
        sh1_lightning_reset();
        int dead = !g_lnEpilogueStatic && !g_poolLive();
        for (int i = 0; i < 6; i++)
            if (g_lnInterference[i] != 0) dead = 0;
        law("D1", dead, "(reset clears the armed family + pools)");
    }
    /* the exit code mirrors the laws (the C1-WALK diagnostic above is
     * never an assertion): g_lawFails counts every FAIL marker */
    if (g_lawFails) {
        printf("w231_last4_epilogue: FAIL (%d law(s))\n", g_lawFails);
        return 1;
    }
    printf("w231_last4_epilogue: ALL PASS\n");
    return 0;
}
