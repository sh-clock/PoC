/* ==================================================================== */
/* w195_cap_advance_harness.c — the cap-advance family walk harness.      */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the same component order + stub       */
/* surface as tools/tests/w181_cadence_walk_harness.c) and drives the     */
/* W195-UFO5 law proofs:                                                  */
/*                                                                        */
/*   walk NTICKS       — the real walk (sh1_dms_load + player_init +      */
/*                       driver_attach + sh1_dms_player_step), stopping   */
/*                       at the cutscene's END like the dump path's own   */
/*                       consumers do; prints WALK rows + WALKEND.        */
/*   walkpast NTICKS   — the SAME walk but the loop KEEPS TICKING past    */
/*                       the END (the --audio-dump window's own law:      */
/*                       dump_cs_tick calls sh1_dms_player_step for every */
/*                       elapsed tick whatever p->ended says — the form   */
/*                       the W188 census caught as OPEN's "phase-99       */
/*                       post-END loop").  Prints one PAST row per tick   */
/*                       driven after the end latch (steptrace/cuttrace   */
/*                       markers) so the gate can count the post-END      */
/*                       churn: the engine's own exit law (the default    */
/*                       clause's SysWork_StateSetNext(Gameplay) ends     */
/*                       the SysState_EventCallback dispatch — the map    */
/*                       event fn NEVER TICKS AGAIN) demands ZERO.        */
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
#include "sh1_dms.c"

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
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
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
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y, int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}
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
        fprintf(stderr, "usage: %s FILE.DMS walk NTICKS\n"
                        "       %s FILE.DMS walkpast NTICKS\n",
                argv[0], argv[0]);
        return 2;
    }
    int past = !strcmp(argv[2], "walkpast");
    if (strcmp(argv[2], "walk") && !past) {
        fprintf(stderr, "unknown mode %s\n", argv[2]);
        return 2;
    }
    int nticks = atoi(argv[3]);
    if (nticks < 1) { fprintf(stderr, "bad NTICKS\n"); return 2; }
    Sh1DmsPlayer p;
    if (!load_player(&p, argv[1])) { fprintf(stderr, "load failed\n"); return 2; }
    sh1_dms_player_init(&p, 1.0);
    sh1_dms_driver_attach(&p);
    double walked = 0.0;
    int endedAt = -1;
    for (int t = 0; t < nticks; t++) {
        if (!past && p.ended) break;
        if (past && p.ended && endedAt < 0) endedAt = t;
        /* the dump path's own law: the dt resolved at the walk-call TOP */
        const double dt = sh1_dms_cutscene_step_dt(&p);
        printf("WALK tick=%d name=%s fn=%d step=%d dt=%.9f q12=%d\n",
               t, p.semSegDms[0] ? p.semSegDms : "-", p.semFnIdx,
               p.semStep, dt, (int)(dt * 4096.0 + 0.5));
        if (past && p.ended) {
            /* the post-END tick: if the stand-down holds, the walk does
             * NOTHING — one PAST row proves the tick ran and the walk
             * stayed silent (no steptrace, no cuttrace, no timer move) */
            int32_t before = p.timerQ12;
            sh1_dms_player_step(&p, dt);
            printf("PAST tick=%d frozen=%d\n", t,
                   (int)(p.timerQ12 == before));
            walked += dt;
            continue;
        }
        sh1_dms_player_step(&p, dt);
        walked += dt;
    }
    printf("WALKEND name=%s mode=%s ticks<=%d endedAt=%d walked=%.6f "
           "endTimer=%.3f ended=%d\n",
           p.semSegDms[0] ? p.semSegDms : "-", argv[2], nticks, endedAt,
           walked, (double)p.timerQ12 / 4096.0, p.ended);
    return 0;
}
