/* ==================================================================== */
/* w231_ufo5_mergedcase_harness.c — the W231 merged-case-wait walk        */
/* harness.                                                              */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the w156 harness's own include/stub   */
/* list — the same component prefix as dms_dump_harness.c) and drives     */
/* the REAL sh1_dms_player_step walk on a loose .DMS, one line per step   */
/* TRANSITION plus the W231 recording seams:                             */
/*                                                                        */
/*   STEP <tick> <from> -> <to>                                           */
/*   FADE <tick> <step> cmd=%d out=%d type=%d ts=%d   — every             */
/*        sh1_cutscene_event_fade_cmd dispatch (the W148 entry fire and   */
/*        the (c2) post-wait fire both land here; <step> is the LIVE      */
/*        g_cutPlayer.semStep at the dispatch — the (c2) fire prints the  */
/*        ALREADY-ADVANCED step, the entry fire the held one)             */
/*   FADEPOLL <tick> <step> <ret>                     — every             */
/*        sh1_screen_is_fade_finished poll (the (d) completion gate); a   */
/*        fade-out fire arms a hold window of FADEHOLD polls that answer  */
/*        0 before the window drains (the engine's Screen_IsFadeFinished  */
/*        false while the fade runs — the controllable seam the gate      */
/*        needs to prove the step holds FOR the fade)                     */
/*   END <tick>                                                           */
/*                                                                        */
/* usage: w231_ufo5_mergedcase_harness FILE.DMS [MAX_TICKS] [FN_GROUP]    */
/*        [FADEHOLD_POLLS]                                                */
/* ==================================================================== */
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
/* the W199 UFO family — part of the real walk (the w156 harness law) */
#include "sh1_ufo.c"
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
/* W233 tier repair: #1257's LAST4 epilogue arm (landed) added the
 * walk's sh1_lightning_epilogue_arm call (the k_semLnHooks dispatch);
 * this harness does not include sh1_lightning.c, so the stub keeps the
 * link whole (the w156 harness's own forward-compat form — inert for
 * the UFO5 walk, which never arms the epilogue). */
void sh1_lightning_epilogue_arm(int on) { (void)on; }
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
const char *sh1_anm_dms_chara_name(const char *dmsName) { return dmsName; }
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
/* the main-surface stub (the walk's consumer surface grew on main — the
 * W227 boot-visibility pass; the shared w156 harness carries the same
 * repair — without it the link dies at sh1_dms.c:10825) */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}
void sh1_anm_chara_spawn_pending(const char *charaName) { (void)charaName; }
void sh1_anm_chara_spawn_place(const char *charaName, int hasPos,
                               int32_t xQ12, int32_t zQ12,
                               int32_t rotYQ312, int stateStep) {
    (void)charaName; (void)hasPos; (void)xQ12; (void)zQ12;
    (void)rotYQ312; (void)stateStep;
}
void sh1_anm_chara_anim_file_restore(void) {}

/* ---- the walk's own later-component seams (inert, the w156 law) ------- */
int sh1_cutscene_border_state(void) { return 21; /* Shown */ }
void vcam_cutscene_end(void) {}
void sh1_cutscene_light_restore(void) {}
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}
void sh1_lens_flare_enable(void) {}
void sh1_lens_flare_disable(void) {}
int g_w179FireStartCfg = -1, g_w179FireStartMode = -1, g_w179FireKills = 0;
void sh1_fire_cutscene_start(int cfgOverlay, int mode) {
    (void)cfgOverlay; (void)mode;
}
void sh1_fire_kill(void) { }
int g_w197SmokeStageCount = 0;
int g_w197SmokeHold = 0;
void sh1_smoke_cutscene_hold(void) { }
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
int g_w181BloodSplashes = 0, g_w181BloodPools = 0;
int g_w181BloodClears = 0, g_w181BloodFullClears = 0;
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
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_state_set(int s) { (void)s; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }

/* ---- THE W231 RECORDING SEAMS (the gate's eyes) ----------------------- */
/* the tick counter (main maintains it) + the fade-hold window: a fade-OUT
 * dispatch (the Auto fade-to-black legs) arms FADEHOLD polls of
 * "not finished" before the seam answers finished — the engine's own
 * Screen_IsFadeFinished timeline (false while the Q12(2.0f) fade runs),
 * controllable from the gate's argv so the hold-for-the-fade law can be
 * probed at any window width. */
static int g_w231Tick = 0;
static int g_w231FadeHold = 60;
static int g_w231FadeLeft = 0;

void sh1_cutscene_event_fade_cmd(int cmdStart, int fadeOut, int fadeType,
                                 int32_t fadeTimestep) {
    /* <tick> <LIVE step> — the (c2) post-wait fire prints the step the
     * wait ALREADY advanced to; the W148 entry fire prints the held one
     * (the discriminator the W231 gate asserts) */
    printf("FADE %d %d cmd=%d out=%d type=%d ts=%d\n", g_w231Tick,
           g_cutPlayer.semStep, cmdStart, fadeOut, fadeType,
           (int)fadeTimestep);
    if (fadeOut)
        g_w231FadeLeft = g_w231FadeHold;
}

int sh1_screen_is_fade_finished(void) {
    int ret = 1;
    if (g_w231FadeLeft > 0) {
        g_w231FadeLeft--;
        ret = 0;
    }
    printf("FADEPOLL %d %d %d\n", g_w231Tick, g_cutPlayer.semStep, ret);
    return ret;
}

int sh1_screen_is_fade_none(void) { return 1; }

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: w231_ufo5_mergedcase_harness FILE.DMS "
                        "[MAX_TICKS] [FN_GROUP] [FADEHOLD_POLLS]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 6000;
    int fnGroup = argc > 3 ? atoi(argv[3]) : 0;
    if (argc > 4)
        g_w231FadeHold = atoi(argv[4]);
    Sh1DmsPlayer *p = &g_cutPlayer;
    memset(p, 0, sizeof(*p));
    if (!sh1_dms_load(&p->dms, argv[1])) {
        fprintf(stderr, "harness: DMS load failed: %s\n", argv[1]);
        return 2;
    }
    sh1_dms_driver_attach(p);
    if (!p->semC) {
        fprintf(stderr, "harness: no compiled SEMANTICS for %s\n", p->dms.path);
        return 2;
    }
    if (fnGroup > 0) {
        if (fnGroup >= p->semFnGroups) {
            fprintf(stderr, "harness: fn group %d out of range (%d groups)\n",
                    fnGroup, p->semFnGroups);
            return 2;
        }
        p->semFnIdx = fnGroup;
        p->semStep = 0;
    }
    int prev = p->semStep;
    printf("STEP 0 0 -> 0\n");
    for (int tick = 1; tick <= maxTicks; tick++) {
        g_w231Tick = tick;
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->ended) {
            printf("END %d\n", tick);
            break;
        }
        if (p->semStep != prev) {
            printf("STEP %d %d -> %d\n", tick, prev, p->semStep);
            prev = p->semStep;
        }
    }
    if (!p->ended) {
        printf("STALL %d (still at step %d)\n", maxTicks, p->semStep);
        return 1;
    }
    return 0;
}
