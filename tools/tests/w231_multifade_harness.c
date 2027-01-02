/* ==================================================================== */
/* w231_multifade_harness.c — the W231 multi-fade-row fire harness        */
/* (a w217_skipgate_harness.c derivative — the same include/stub set).    */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c (the same component prefix as          */
/* dms_dump_harness.c) and drives the REAL sh1_dms_player_step walk on a  */
/* loose .DMS, plus the REAL border/fade machines (sh1_raster.c) pumped   */
/* per tick exactly like the main loop (sh1_main.c:708-709:               */
/* sh1_cutscene_border_tick(dtQ12) then sh1_screen_fade_tick(dtQ12, 0)).  */
/*                                                                        */
/* The walk's per-tick line (all one stream, ordered):                    */
/*                                                                        */
/*   TICK <tick> fn=<fn> step=<step> border=<state>                       */
/*   ARMED <tick> fn=<fn>            (the E-SPLIT arm, park mode)         */
/*   END <tick>                                                                  */
/*                                                                        */
/* The border states are e_CutsceneBorderState verbatim (cutscene_border */
/* .h:5-17): 1 None / 18 FadeInStart / 19 FadingIn / 20 ForceShow /       */
/* 21 Shown / 22 FadeOutStart / 23 FadingOut.                              */
/*                                                                        */
/* usage: w231_multifade_harness FILE.DMS amuse2b|park [MAX_TICKS]        */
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
#include "sh1_ufo.c"
#include "sh1_raster.c"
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

void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }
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

/* ---- the walk's own later-component seams (inert stubs, the w217 law) - */
void vcam_cutscene_end(void) {}
void sh1_vcam_change_projection_value(int32_t v) { (void)v; }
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
int g_w197SmokeStages[8] = { -1, -1, -1, -1, -1, -1, -1, -1 };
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
                             int radius, int32_t colorArg,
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

/* ---- the walk's fx seams (sh1_fx.c / sh1_anm.c later-component defs) -- */
int sh1_anm_chara_anim_file_swap(const char *a, const char *b) {
    (void)a; (void)b; return 0;
}
/* W227: the boot-visibility pass's seam (sh1_anm.c:6060 — the harness
 * does not include sh1_anm.c; 0 = nothing kept live, the pass is inert) */
int sh1_anm_chara_spawn_pending_boot(const char *const *keep, int nKeep) {
    (void)keep; (void)nKeep; return 0;
}
/* W168+: the lightning epilogue's arm seam (sh1_lightning.c:2566 — the
 * harness does not include sh1_lightning.c; inert) */
void sh1_lightning_epilogue_arm(int on) { (void)on; }
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void sh1_lightning_state_set(int s) { (void)s; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }

static int w231_pump_tick(Sh1DmsPlayer *p, int tick) {
    sh1_dms_player_step(p, 1.0 / 30.0);
    /* the main loop's per-tick pumps (sh1_main.c:708-709, verbatim order):
     * the border machine first, then the fade machine — both at this
     * tick's dt (the PoC's fixed 30 Hz lockstep: g_DeltaTime ==
     * g_DeltaTimeRaw = Q12(1/30) = 136) */
    int32_t dtQ12 = (int32_t)((1.0 / 30.0) * 4096.0);
    sh1_cutscene_border_tick(dtQ12);
    sh1_screen_fade_tick(dtQ12, 0);
    printf("TICK %d fn=%d step=%d border=%d\n", tick, p->semFnIdx,
           p->semStep, sh1_cutscene_border_state());
    return p->ended;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: w231_multifade_harness FILE.DMS "
                        "amuse2b|park [MAX_TICKS]\n");
        return 2;
    }
    const char *mode = argv[2];
    int maxTicks = argc > 3 ? atoi(argv[3]) : 20000;
    Sh1DmsPlayer *p = &g_cutPlayer;
    memset(p, 0, sizeof(*p));
    if (!sh1_dms_load(&p->dms, argv[1])) {
        fprintf(stderr, "harness: DMS load failed: %s\n", argv[1]);
        return 2;
    }
    sh1_dms_driver_attach(p);
    if (!p->semC) {
        fprintf(stderr, "harness: no compiled SEMANTICS for %s\n",
                p->dms.path);
        return 2;
    }
    /* the engine's cutscene boot: the letterbox class arms at the entry
     * (sh1_main.c's cutscene boot -> sh1_cutscene_presentation_boot —
     * AMUSE2B's own row is the ForceShow the border tab pinned to its
     * case-0 CutsceneBorder_ForceShow, map6_s04_2.c:2763; the walk
     * itself never re-fires that arm — the direct call is not a fade
     * row) */
    sh1_cutscene_presentation_boot(argv[1]);
    int tick = 0;
    printf("TICK 0 fn=%d step=%d border=%d\n", p->semFnIdx, p->semStep,
           sh1_cutscene_border_state());
    if (!strcmp(mode, "amuse2b")) {
        /* (a) the AMUSE2B mid-clip retract: the letterbox is Shown from
         * the boot; the engine retracts it at case 61 (map6_s04_2.c:
         * 3118-3121) — the SECOND Event_ScreenFadeCmd of the double-
         * fade step. Walk to the clip's END. */
        while (tick < maxTicks) {
            tick++;
            if (w231_pump_tick(p, tick)) {
                printf("END %d\n", tick);
                break;
            }
        }
    } else if (!strcmp(mode, "park")) {
        /* (b) the PARK CybilDeath letterbox ARM: fn0 walks to its END
         * (the generic border retract fires there), the E-SPLIT seam
         * arms fn group 2 (the eventParam-7 row — MapEvent_Cutscene-
         * CybilDeath, the k_semCEventArms slice { 2, 7, 470, 447 }),
         * and fn group 2's case 2 (map6_s04_2.c:2331-2335) arms the
         * letterbox again — the SECOND row of ITS double-fade step. */
        while (tick < maxTicks) {
            tick++;
            if (w231_pump_tick(p, tick)) {
                printf("END %d\n", tick);
                break;
            }
        }
        if (!p->ended) {
            fprintf(stderr, "harness: fn0 never ENDed within %d ticks\n",
                    maxTicks);
            return 1;
        }
        /* settle the END's generic border retract (the 1.0 s fade-out
         * ladder, cutscene_border.c:161-171 — the engine's gameplay
         * window between the fn0 END and the CybilDeath map event) */
        while (tick < maxTicks && sh1_cutscene_border_state() != 1) {
            tick++;
            int32_t dtQ12 = (int32_t)((1.0 / 30.0) * 4096.0);
            sh1_dms_player_step(p, 1.0 / 30.0);
            sh1_cutscene_border_tick(dtQ12);
            sh1_screen_fade_tick(dtQ12, 0);
            printf("TICK %d fn=%d step=%d border=%d\n", tick, p->semFnIdx,
                   p->semStep, sh1_cutscene_border_state());
            if (tick > 200000) break;
        }
        /* THE E-SPLIT ARM — the w183 seam (sh1_dms_esplit_arm): the
         * map event's TouchObbFacing fire -> fn group 2, step 0 */
        if (!sh1_dms_esplit_arm(p, 7, "MapEvent_CutsceneCybilDeath")) {
            fprintf(stderr, "harness: the E-SPLIT arm refused\n");
            return 1;
        }
        printf("ARMED %d fn=%d\n", tick, p->semFnIdx);
        while (tick < maxTicks) {
            tick++;
            if (w231_pump_tick(p, tick)) {
                printf("END %d\n", tick);
                break;
            }
        }
    } else {
        fprintf(stderr, "harness: unknown mode %s\n", mode);
        return 2;
    }
    return 0;
}
