/* ==================================================================== */
/* w156_counter_walk_harness.c — the W156-D semantics-walk harness.       */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the same component prefix as          */
/* dms_dump_harness.c) and drives the REAL sh1_dms_player_step walk on a  */
/* loose .DMS — no authored-room GLB corpus needed (the live --cutscene   */
/* boot requires a room; the walk itself does not).  The harness prints   */
/* one line per step TRANSITION:                                          */
/*                                                                        */
/*   STEP <tick> <from> -> <to>                                           */
/*   END <tick>                                                           */
/*                                                                        */
/* The gate (tools/tests/w156_counter_walk_test.py) asserts the counter   */
/* laws: HSPTL2 8 -> 9 fires exactly the guard's Q12(2.0f) after step 8   */
/* is entered (map3_s06_2.c:224-231), UFO5 10 -> 11 fires exactly         */
/* Q12(8.0f) after step 10 (map6_s02_2.c:514-521, the flags-FALSE else    */
/* branch), and the flag-TRUE branch (10 -> 12) NEVER fires (the headless */
/* flags-FALSE default).                                                  */
/*                                                                        */
/* usage: w156_counter_walk_harness FILE.DMS [MAX_TICKS]                  */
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
/* W155 (the animFlags draw gate) — the harness does not include sh1_anm.c;
 * the walk fires the visibility rows through these two stubs. */
void sh1_anm_player_set_visible(int set) { (void)set; }
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}
/* W159/W160-F6 (#782's despawn + #805's statusInc — same law: the harness
 * does not include sh1_anm.c). */
int sh1_anm_chara_slot_despawn(const char *charaName) {
    (void)charaName; return 0;
}
int sh1_anm_chara_is_despawned(const char *charaName) {
    (void)charaName; return 0;
}
void sh1_anm_npc_status_increment(const char *charaName) {
    (void)charaName;
}
const char *sh1_anm_dms_chara_name(const char *dmsName) { return dmsName; }
void sh1_anm_player_set_status(int packedStatus) { (void)packedStatus; }
void sh1_anm_npc_timer_c6(const char *charaName, int32_t c6Q12) {
    (void)charaName; (void)c6Q12;
}
void sh1_anm_timer_c6_clear(void) {}
int sh1_anm_player_playback_end(void) { return 0; }
int sh1_anm_npc_playback_end(const char *charaName) { (void)charaName; return 0; }
int sh1_anm_npc_rebind(const char *from, const char *to) {
    (void)from; (void)to; return 0;
}
void sh1_chara_bind_dms(const Sh1Dms *dms) { (void)dms; }
int sh1_anm_chara_slot_spawn(const char *chara) { (void)chara; return 0; }
void sh1_anm_chara_anim_file_restore(void) {}

/* ---- the walk's own later-component seams (the live consumer lives in  */
/* sh1_raster.c / sh1_vcam.c / sh1_playback_selfview.c / sh1_lens_flare.c */
/* — this harness holds the walk only, the seams are the inert stubs) ---- */
int sh1_screen_is_fade_finished(void) { return 1; }
int sh1_screen_is_fade_none(void) { return 1; }
int sh1_cutscene_border_state(void) { return 21; /* Shown */ }
void sh1_cutscene_event_fade_cmd(int cmdStart, int fadeOut, int fadeType,
                                 int32_t fadeTimestep) {
    (void)cmdStart; (void)fadeOut; (void)fadeType; (void)fadeTimestep;
}
void vcam_cutscene_end(void) {}
void sh1_cutscene_light_restore(void) {}
void sh1_lens_flare_enable(void) {}
/* W171: the disable half of the same seam (lens_flare.c:36-39) */
void sh1_lens_flare_disable(void) {}

/* ---- the walk's fx seams (sh1_fx.c / sh1_anm.c later-component defs) -- */
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_state_set(int s) { (void)s; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: w156_counter_walk_harness FILE.DMS [MAX_TICKS]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 4000;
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
    /* the walk's compiled-tables route: the attach loaded the compiled
     * rows (sh1_dms_semc_find).  g_cutPlayer is the live consumer's own
     * player — the same struct the tick loop steps. */
    int prev = p->semStep;
    printf("STEP 0 0 -> 0\n");
    for (int tick = 1; tick <= maxTicks; tick++) {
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
