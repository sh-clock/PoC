/* ==================================================================== */
/* w156f_sfxpos_fire_harness.c — the W156-F positional-SFX FIRE harness.  */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c walk (the w156_counter_walk_harness    */
/* unity pattern) and CAPTURES the sh1_audio_sfx_play_at_world calls via  */
/* the linker --wrap seam: one line per fire                              */
/*                                                                        */
/*   SFX <tick> <sfxId> <sx> <sy> <sz> vol=<volQ8> flags=<flags>          */
/*                                                                        */
/* The gate (tools/tests/w156f_sfxpos_varpos_test.py) asserts the W156-F  */
/* position-source laws at fire time:                                     */
/*   NURSE2 steps 6/8 — the door Sfx_DoorOpenM7S01/CloseM7S01 (1336/1337) */
/*   fire at the driver's own DMS-track world object (form 1: the ADOOR   */
/*   track's live sample; pre-gate the WorldObject_Init pose == the track */
/*   kf 0 — 182.5247, 0.0, -106.064, map7_s01_2.c:2155/:559).             */
/*   AMUSE1 step 8 — Sfx_Unk1625/1624 fire at the same-case Chara_Spawn   */
/*   fill (spawn.c:76-79: (20, floor, 100) — the DMS Y-origin plane),     */
/*   volume = the bare q23_8 int 32 VERBATIM.                             */
/*                                                                        */
/* usage: w156f_sfxpos_fire_harness FILE.DMS [MAX_TICKS]                  */
/* (build: see w156f_sfxpos_varpos_test.py — gcc -Wl,--wrap)              */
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
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
void sh1_anm_player_set_visible(int set) { (void)set; }
void sh1_anm_npc_set_visible(const char *charaName, int set) {
    (void)charaName; (void)set;
}

/* ---- the walk's own later-component seams ------------------------------ */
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
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_state_set(int s) { (void)s; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: w156f_sfxpos_fire_harness FILE.DMS [MAX_TICKS]\n");
        return 2;
    }
    int maxTicks = argc > 2 ? atoi(argv[2]) : 4000;
    /* the fire trace prints one [sfxpos] line per fire (FOGPOC_SFXTRACE);
     * the STEP lines carry the transitions for the gate's correlation */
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
    int prev = p->semStep;
    for (int tick = 1; tick <= maxTicks; tick++) {
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->semStep != prev) {
            printf("STEP %d %d -> %d\n", tick, prev, p->semStep);
            prev = p->semStep;
        }
        if (p->ended) {
            printf("END %d\n", tick);
            break;
        }
    }
    if (!p->ended) {
        printf("STALL %d (still at step %d)\n", maxTicks, p->semStep);
        return 1;
    }
    return 0;
}
