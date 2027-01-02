/* ==================================================================== */
/* w181_cadence_walk_harness.c — the per-step cadence walk gate harness.  */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the same component prefix as          */
/* tools/tests/dms_dump_harness.c — unity-included in the same order       */
/* sh1_dms.c sits at in src/fog_poc.c) and drives the W181 per-step        */
/* cadence walk law against it:                                           */
/*                                                                        */
/*   probe mode: `w181_cadence_walk_harness FILE.DMS probe NAME FN STEP    */
/*               SEMWALK` — synthesizes the player state (the armed       */
/*               name/fnGroup/step, the semantics-walk arm) on a LOADED   */
/*               player and prints sh1_dms_cutscene_step_dt's answer —    */
/*               the exhaustive table/ladder/fallback proof runs in the   */
/*               Python gate for every driver_cadence.json row.           */
/*                                                                        */
/*   walk mode:  `w181_cadence_walk_harness FILE.DMS walk NTICKS` — the   */
/*               REAL walk (sh1_dms_load + player_init + driver_attach +  */
/*               sh1_dms_player_step), each tick's dt resolved through    */
/*               sh1_dms_cutscene_step_dt BEFORE the tick (the dump       */
/*               path's own law: the step the tick STARTS in) — prints    */
/*               the per-tick (name, fn, step, dt) series the Python      */
/*               gate checks against tools/driver_cadence.json.          */
/*                                                                        */
/* The walk mode drives the step machine directly; the LATER-component   */
/* consumers the real dump path ticks alongside it (sh1_chara_tick, the  */
/* audio timeline, the fade/border pair) are the binary's own — the      */
/* walk's step progression here is the driver-data law (the compiled      */
/* tables arm identically; the chara-playback awaits hold at their step  */
/* exactly like the engine's would without the playback feeding them,   */
/* which the dump path's same-tick chara pair resolves).                */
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
/* W231 harness repair: the walk's consumer surface grew on main (the
 * W227 boot-visibility law, b6389b2/#1234, added the first-tick
 * sh1_anm_chara_spawn_pending_boot call) and this harness stopped
 * linking — the stub restores it (return 0 = no instances to hold, the
 * inert pre-pass law; the harness does not model the anm instance
 * table, the same seam law as the stubs above). */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}
/* W231 forward-compat: the LAST4 epilogue arm (#1257) adds the walk's
 * sh1_lightning_epilogue_arm call (the k_semLnHooks dispatch) — this
 * stub is inert until that lands (an unused non-static definition) and
 * keeps the link whole after it does (the harnesses that DO include
 * sh1_lightning.c resolve the real export natively). */
void sh1_lightning_epilogue_arm(int on) { (void)on; }
/* W195R harness repair: the walk's consumer surface grew on main again
 * (sh1_dms.c's W190 animlock pose block reads the hero's live keyframe
 * through sh1_anm_player_keyframe) and this harness stopped linking.
 * The stub returns the kf503 idle law (player.c:295-320's stand-up
 * frame — the inert no-anm answer; the harness does not include
 * sh1_anm.c, the same seam law as the stubs above). */
int sh1_anm_player_keyframe(void) { return 503; }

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

/* W205: the cross-module stubs — sh1_dms.c's later-component extern
 * families (the no-sh1_ufo.c / no-sh1_anm.c / no-selfview link law):
 * (a) the W199 UFO cutscene block (sh1_dms.c:867-874, defined in
 *     sh1_ufo.c — commit 2506fc0 added the walk's calls without these
 *     stubs; the harness link broke at ld);
 * (b) the W206 seed variants (sh1_anm_npc_set_status_seed / set_unlock,
 *     sh1_dms.c:838-840, defined in sh1_anm.c);
 * (c) the W206 lightcon carrier (sh1_cutscene_light_fixed_pose,
 *     sh1_dms.c:7438, defined in sh1_playback_selfview.c).
 * The signatures mirror the externs VERBATIM; the inert bodies keep this
 * harness's own proof surface untouched. */
void sh1_ufo_cutscene_hold(void) {}
void sh1_ufo_cutscene_arm(int overlayIdx) { (void)overlayIdx; }
void sh1_ufo_cutscene_spawn(int sizeQ12, int jitterQ12, int flagsMode,
                            uint32_t mask) {
    (void)sizeQ12; (void)jitterQ12; (void)flagsMode; (void)mask;
}
void sh1_ufo_cutscene_emitter_get(int idx, int32_t *x, int32_t *y,
                                  int32_t *z) {
    (void)idx; if (x) *x = 0; if (y) *y = 0; if (z) *z = 0;
}
void sh1_ufo_cutscene_emitter_set(int idx, int32_t x, int32_t y, int32_t z) {
    (void)idx; (void)x; (void)y; (void)z;
}
int  sh1_ufo_cutscene_skip(int idx) { (void)idx; return 0; }
int  sh1_ufo_cutscene_count(void) { return 0; }
int32_t sh1_ufo_cutscene_ring_vy(int idx) { (void)idx; return 0; }
void sh1_anm_npc_set_status_seed(const char *charaName, int packedStatus,
                                 int seedFrom) {
    (void)charaName; (void)packedStatus; (void)seedFrom;
}
void sh1_anm_npc_set_unlock(const char *charaName, int set) {
    (void)charaName; (void)set;
}
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return ""; }
int sh1_log_verbose(void) { return 0; }

/* ---- the sh1_anm.c animation surface (the DMS component's consumers) -- */
void sh1_anm_npc_set_status(const char *charaName, int packedStatus) {
    (void)charaName; (void)packedStatus;
}
/* W187 (the #896 table's runtime hook, step 2 of #802): sh1_dms.c's
 * sem_setstate_apply stages the NPC controlState word through this call;
 * this harness does not include sh1_anm.c, so the stub keeps the link
 * (w187_npc_animsfx_test.py owns the real-build proofs). */
void sh1_anm_npc_set_control_state(const char *charaName, int controlState) {
    (void)charaName; (void)controlState;
}

/* W207 (the spawnmap/twin salvage): the controller twin setter
 * (sh1_anm.c — the twin bit's anm-side seam). Inert here: the
 * harness's walk surface never reads the anm twin (the dms-side
 * bit carries the traces this harness proves). */
void sh1_anm_incubator_twin_set(int monsterTwin) { (void)monsterTwin; }


const char *sh1_anm_dms_chara_name(const char *dmsName) { return dmsName; }
void sh1_anm_player_set_status(int packedStatus) { (void)packedStatus; }
void sh1_anm_npc_timer_c6(const char *charaName, int32_t c6Q12) {
    (void)charaName; (void)c6Q12;
}
void sh1_anm_timer_c6_clear(void) {}
/* W187: the hero's own anim clock (the harness does not include
 * sh1_anm.c; 0 = no staged player instance — the walk's documented
 * no-chara hold path, never the anim-clock advance) */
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
/* W196 stub: the #950 position-law seam (PRV-D fixup) */
int sh1_anm_chara_slot_spawn_at(const char *n, int32_t x, int32_t z, int32_t r) { (void)n;(void)x;(void)z;(void)r; return 0; }
/* W187 (the Chara_Spawn payload law — the walk's kind-0 fire + the
 * spawn-pending pass; the harness does not include sh1_anm.c) */
void sh1_anm_chara_spawn_pending(const char *charaName) { (void)charaName; }
void sh1_anm_chara_spawn_place(const char *charaName, int hasPos,
                               int32_t xQ12, int32_t zQ12,
                               int32_t rotYQ312, int stateStep) {
    (void)charaName; (void)hasPos; (void)xQ12; (void)zQ12;
    (void)rotYQ312; (void)stateStep;
}

void sh1_anm_chara_anim_file_restore(void) {}
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
/* the WALK-mode extension of the same surface: the sem walk's fire sites
 * that live in sh1_anm.c/sh1_vcam.c/sh1_lens_flare.c/sh1_lightning.c/
 * sh1_main.c (all LATER components than sh1_dms.c in the unity TU). They
 * are inert observers here: the walk's OWN state (the step machine the
 * dt law keys on) never reads back from them — the real dump path ticks
 * the real ones alongside (the same iteration), which only changes WHEN
 * gated holds release, not the per-step dt law this harness proves.
 * The two fade queries return the no-fade-active state (the dump path
 * ticks the fade machine in the same iteration, so its gates pass). */
int sh1_anm_chara_slot_despawn(const char *chara) { (void)chara; return 0; }
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_anm_npc_set_visible(const char *charaName, int visible) {
    (void)charaName; (void)visible;
}
void sh1_anm_player_set_visible(int visible) { (void)visible; }
void sh1_anm_npc_status_increment(const char *charaName) { (void)charaName; }
void sh1_anm_npc_status_decrement(const char *charaName) { (void)charaName; }
/* W179/W181 (the #867/#869 union on the rebase base): the chara-
 * transparency + fire module API the sem walk's enter/step rows fire
 * (the registered-model state + the fireStart/fireKill rows) — the
 * harness does not include sh1_anm.c/sh1_fire.c; the same stub form as
 * the W179 harnesses (w161_animflag_fire_harness.c). They are inert
 * observers here for the same reason as the rest of this surface: the
 * walk's step machine (the dt law's axis) never reads back from them. */
void sh1_anm_chara_transparent_set(const char *charaName, int state) {
    (void)charaName; (void)state;
}
void sh1_anm_chara_blend_mode_set(const char *charaName, int abr) {
    (void)charaName; (void)abr;
}
void sh1_anm_transparent_clear(void) {}
void sh1_fire_cutscene_start(int cfg, int mode) {
    (void)cfg; (void)mode;
}
void sh1_fire_kill(void) {}
/* W187 (the salvage's harness-sync fix): the bloodSplash/bloodPool rows'
 * dispatch (sh1_dms.c's externs, the W181-W blood family). The base's
 * harness predates the family's landing in sh1_dms.c and the link died
 * (undefined sh1_blood_cutscene_splash) — the same stub form as the
 * other three walk harnesses (dms_dump/w156_counter/w161_animflag).
 * Inert here for the same reason: no room is booted, the blood rows'
 * own drivers are not this harness's schedule (the W181 cadence walk). */
void sh1_blood_cutscene_splash(int32_t px, int32_t py, int32_t pz,
                               int size, int type,
                               int charaId, int charaNpcIdx,
                               int32_t cx, int32_t cy, int32_t cz) {
    (void)px; (void)py; (void)pz; (void)size; (void)type;
    (void)charaId; (void)charaNpcIdx; (void)cx; (void)cy; (void)cz;
}
void sh1_blood_cutscene_pool(int32_t px, int32_t py, int32_t pz,
                             int32_t radius, int32_t colorArg,
                             int32_t growthArg) {
    (void)px; (void)py; (void)pz; (void)radius;
    (void)colorArg; (void)growthArg;
}
void sh1_blood_cutscene_clear(int filtered) { (void)filtered; }
/* W197 (vfxwire): the cutscene smoke seams (sh1_smoke.c) — the same
 * inert stub form as the blood family (the smoke rows' own driver —
 * AMUSE1 — is not this harness's cadence schedule). */
void sh1_smoke_cutscene_hold(void) {}
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y, int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}
/* W215 (glassvis): the cutscene glass seams (sh1_glass.c) — the same
 * inert stub form as the smoke family (sh1_dms.c's walk hands for the
 * glassBreak rows; CAFE2 — the glass driver — is not this harness's
 * cadence schedule, and no room is booted so the module's own pane
 * could never bind anyway). The signatures mirror the externs
 * VERBATIM. */
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }
void vcam_cutscene_end(void) {}
void sh1_cutscene_event_fade_cmd(int cmdStart, int fadeOut, int fadeType,
                                 int32_t fadeTimestep) {
    (void)cmdStart; (void)fadeOut; (void)fadeType; (void)fadeTimestep;
}
void sh1_cutscene_light_restore(void) {}
void sh1_lens_flare_disable(void) {}
void sh1_lens_flare_enable(void) {}
int sh1_cutscene_border_state(void) { return 0; }
int sh1_screen_is_fade_none(void) { return 1; }
int sh1_screen_is_fade_finished(void) { return 1; }
void sh1_lightning_state_set(int state) { (void)state; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_ground_static(int on) { (void)on; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_reset(void) {}

static int load_player(Sh1DmsPlayer *p, const char *path) {
    memset(p, 0, sizeof(*p));
    return sh1_dms_load(&p->dms, path);
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: %s FILE.DMS probe NAME FN STEP SEMWALK\n"
                        "       %s FILE.DMS walk NTICKS\n", argv[0], argv[0]);
        return 2;
    }
    if (!strcmp(argv[2], "probe")) {
        if (argc < 7) { fprintf(stderr, "probe needs NAME FN STEP SEMWALK\n"); return 2; }
        Sh1DmsPlayer p;
        if (!load_player(&p, argv[1])) { fprintf(stderr, "load failed\n"); return 2; }
        const char *name = argv[3];
        int fn = atoi(argv[4]), step = atoi(argv[5]), semwalk = atoi(argv[6]);
        /* the synthesized arm: the lookup reads (dms.buf, the name axis,
         * the fn axis, the step axis, the semantics-walk counts) — the
         * walk-data arrays themselves are never touched by the lookup */
        if (semwalk) { p.semMsgsN = 1; }
        if (name[0] != '!') {         /* "!NAME" = the no-semSegDms form */
            snprintf(p.semSegDms, sizeof(p.semSegDms), "%s", name);
        } else {
            /* the name derives from the file's own path: re-point it */
            snprintf(p.dms.path, sizeof(p.dms.path), "input/anim/%s.DMS",
                     name + 1);
        }
        p.semFnIdx = fn;
        p.semStep = step;
        const double dt = sh1_dms_cutscene_step_dt(&p);
        printf("LOOKUP name=%s fn=%d step=%d semwalk=%d dt=%.9f q12=%d\n",
               name, fn, step, semwalk, dt, (int)(dt * 4096.0 + 0.5));
        return 0;
    }
    if (!strcmp(argv[2], "walk")) {
        int nticks = atoi(argv[3]);
        if (nticks < 1) { fprintf(stderr, "bad NTICKS\n"); return 2; }
        Sh1DmsPlayer p;
        if (!load_player(&p, argv[1])) { fprintf(stderr, "load failed\n"); return 2; }
        sh1_dms_player_init(&p, 1.0);
        sh1_dms_driver_attach(&p);
        double walked = 0.0;
        for (int t = 0; t < nticks && !p.ended; t++) {
            /* the dump path's own law: the dt resolved at the walk-call
             * TOP — the step the tick STARTS in */
            const double dt = sh1_dms_cutscene_step_dt(&p);
            printf("WALK tick=%d name=%s fn=%d step=%d dt=%.9f q12=%d\n",
                   t, p.semSegDms[0] ? p.semSegDms : "-", p.semFnIdx,
                   p.semStep, dt, (int)(dt * 4096.0 + 0.5));
            sh1_dms_player_step(&p, dt);
            walked += dt;
        }
        printf("WALKEND name=%s ticks<=%d walked=%.6f endTimer=%.3f ended=%d\n",
               p.semSegDms[0] ? p.semSegDms : "-", nticks, walked,
               (double)p.timerQ12 / 4096.0, p.ended);
        return 0;
    }
    fprintf(stderr, "unknown mode %s\n", argv[2]);
    return 2;
}
