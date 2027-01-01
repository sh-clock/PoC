/* ==================================================================== */
/* w190_animlock_pose_harness.c — W190 AnimLock POSE-HOLD proof harness. */
/*                                                                        */
/* Compiles the REAL src/sh1_dms.c walk AND the REAL src/sh1_anm.c        */
/* playback (the verbatim anim.c timestep gates) with the HERO chara       */
/* staged from the real GLB — then drives a lock-driver walk and dumps    */
/* the player's anim keyframe per tick. THE LAW (player.c:636-649 +       */
/* anim.c:17-29): while AnimFlag_Unlocked is cleared, Anim_TimestepGet   */
/* returns 0 — the keyframe/time HOLD; the unlock resumes the advance.   */
/*                                                                        */
/* usage: w190_pose FILE.DMS HEROCHARA.GLB HOSTROOM.GLB [MAX_TICKS] [JUMP_STEPS] */
/*   JUMP_STEPS: comma list of steps to force-skip past (the no-XA msg    */
/*   hold class — the engine paces those pages on their XA lines; the    */
/*   jump fires only after 40 stalled ticks, so the pre-jump window is  */
/*   unaffected)                                                        */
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
/* W231 forward-compat: the LAST4 epilogue arm (#1257) adds the walk's
 * sh1_lightning_epilogue_arm call (the k_semLnHooks dispatch) — this
 * stub is inert until that lands (an unused non-static definition) and
 * keeps the link whole after it does (the harnesses that DO include
 * sh1_lightning.c resolve the real export natively). */
void sh1_lightning_epilogue_arm(int on) { (void)on; }
#include "sh1_dms.c"

/* W205: the cross-module stubs — sh1_dms.c's later-component extern
 * families this harness does not include: the W199 UFO cutscene block
 * (sh1_dms.c:867-874, defined in sh1_ufo.c) + the W206 lightcon carrier
 * (sh1_dms.c:7438, sh1_cutscene_light_fixed_pose, defined in
 * sh1_playback_selfview.c). The seed variants (sh1_anm_npc_set_status_
 * seed/set_unlock) are NOT stubbed — this harness includes the REAL
 * src/sh1_anm.c below, the definitions are live. */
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
void sh1_cutscene_light_fixed_pose(const int32_t posQ12[3],
                                   const int32_t rotQ12[3], int hasRot) {
    (void)posQ12; (void)rotQ12; (void)hasRot;
}
/* W205 (w190-specific): the sh1_mapdata.c pair this harness's link also
 * needs (sh1_anm.c externs both — the floor datum + the W188 probe).
 * g_mapdataPlaneY defined inert (the -1e30 unset sentinel value, the
 * same initializer sh1_mapdata.c:678 carries); the probe stub returns
 * the datum's own fallback floor. The harness's pose proofs ride the
 * prebuilt 'pose' binary (its runner compiles nothing), so these are
 * link-closure stubs only. */
float g_mapdataPlaneY = -1e30f;
float sh1x_floor_at_engine(float x, float zEngine) {
    (void)x; (void)zEngine; return 0.0f;
}
/* ---- the sh1_render.c / other-module pieces the unity TU serves ---- */
/* sh1x_rot_matrix_zxy_neg (sh1_render.c:2764-2798, VERBATIM) */
static void sh1x_rot_matrix_zxy_neg_impl(const int rotQ12[3], int m9[9]) {
    const int nA = -rotQ12[0], nB = -rotQ12[1], nC = -rotQ12[2];
    const int aMask = nA & 0xFFF;
    const int S0 = kSineTable[aMask];
    const int idx1 = (nC + nB) & 0xFFF;
    const int S1 = kSineTable[idx1];
    const int C1 = kSineTable[idx1 + 0x400];
    const int idx2 = (nC - nB) & 0xFFF;
    const int S2 = kSineTable[idx2];
    const int C2 = kSineTable[idx2 + 0x400];
    const int P1 = (int)(((int64_t)S1 * (S0 + 4096)) >> 12);
    const int P2 = (int)(((int64_t)C1 * (S0 + 4096)) >> 12);
    const int P3 = (int)(((int64_t)-C2 * (S0 - 4096)) >> 12);
    const int P4 = (int)(((int64_t)S2 * (S0 - 4096)) >> 12);
    const int r0_t0 = S0;
    const int r0_t1 = (P1 + P4) / 2;
    const int r0_t2 = (P3 + P2) / 2;
    const int r0_t3 = (P3 - P2) / 2;
    const int r0_t4 = (P1 - P4) / 2;
    const int cA = kSineTable[aMask + 0x400];
    const int cC = kSineTable[(nC & 0xFFF) + 0x400];
    const int sC = kSineTable[nC & 0xFFF];
    const int cB = kSineTable[(nB & 0xFFF) + 0x400];
    const int sB = kSineTable[nB & 0xFFF];
    const int r1_t0 = (int)(((int64_t)cB * cA) >> 12);
    const int r1_t1 = (int)(((int64_t)(-sB) * cA) >> 12);
    const int r1_t2 = (int)(((int64_t)(-sC) * cA) >> 12);
    const int r1_t3 = (int)(((int64_t)cC * cA) >> 12);
    m9[0] = r0_t2; m9[1] = r0_t4; m9[2] = r1_t1;
    m9[3] = r1_t2; m9[4] = r1_t3; m9[5] = r0_t0;
    m9[6] = r0_t1; m9[7] = r0_t3; m9[8] = r1_t0;
}
void sh1x_rot_matrix_zxy_neg(const int rotQ12[3], int m9[9]) {
    sh1x_rot_matrix_zxy_neg_impl(rotQ12, m9);
}
void sh1_lens_flare_disable(void) {}
void sh1_lens_flare_enable(void) {}
void sh1_fire_kill(void) {}
void sh1_fire_cutscene_start(int cfgOverlay, int mode) { (void)cfgOverlay; (void)mode; }
void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) { (void)sx; (void)sh; }
void sh1_lightning_state_set(int state) { (void)state; }
void sh1_lightning_static_on(int on) { (void)on; }
void sh1_lightning_ground_static(int on) { (void)on; }
void sh1_lightning_epilogue(int on, int step) { (void)on; (void)step; }
void sh1_lightning_reset(void) {}
void sh1_lightning_set_dt(double dt) { (void)dt; }
void vcam_cutscene_end(void) {}
void sh1_blood_emitter_follow(int npcIdx, int32_t x, int32_t y, int32_t z) {
    (void)npcIdx; (void)x; (void)y; (void)z;
}
int sh1_screen_is_fade_finished(void) { return 1; }
int sh1_screen_is_fade_none(void) { return 1; }
int sh1_cutscene_border_state(void) { return 0; }
int vcam_zone_from_json(const float sw[4], const float rd[4], const char *flags,
                        const char *area, const char *rd_type, const char *mv_y_type,
                        const char *cam_mv_type, float max_hy, float min_hy,
                        float ofs_watch_hy, const char *lens_flare, float fix_x,
                        float fix_y, int end, VcRoadData *out) {
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type; (void)mv_y_type;
    (void)cam_mv_type; (void)max_hy; (void)min_hy; (void)ofs_watch_hy;
    (void)lens_flare; (void)fix_x; (void)fix_y; (void)end; (void)out;
    return 0;
}
void sh1_gpu_texwindow(uint32_t value,
                       uint8_t *andX, uint8_t *orX,
                       uint8_t *andY, uint8_t *orY) {
    (void)value; (void)andX; (void)orX; (void)andY; (void)orY;
}
void sh1x_anims_bind_scene_reset(void) {}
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
    (void)px; (void)py; (void)pz; (void)radius; (void)colorArg; (void)growthArg;
}
void sh1_blood_cutscene_clear(int filtered) { (void)filtered; }
#include "sh1_anm.c"

/* ---- the sh1_main.c accessors (sh1_main.c is NOT included here) ------- */
const char *sh1_main_glb_dir(void) { return "input"; }
int sh1_log_verbose(void) { return 0; }

/* the main-loop pieces referenced from the included components */
void sh1_cutscene_light_restore(void) {}
void sh1_cutscene_ui_reset(void) {}
void sh1_cutscene_anim_script_reset(void) {}
void sh1_cutscene_event_fade_cmd(int a, int b, int c, int d) { (void)a;(void)b;(void)c;(void)d; }



/* W215 (glassvis): the cutscene glass seams (sh1_glass.c) — the same
 * inert stub form as the smoke family (sh1_dms.c's walk hands for the
 * glassBreak rows; CAFE2 — the glass driver — is not this harness's
 * schedule, and no room is booted so the module's own pane could never
 * bind anyway). The signatures mirror the externs VERBATIM. */
void sh1_glass_cutscene_hold(int overlay) { (void)overlay; }
void sh1_glass_cutscene_break(int overlay, int breakIdx) {
    (void)overlay; (void)breakIdx;
}
void sh1_glass_cutscene_reset(void) {}
void sh1_glass_cutscene_dump_tick(int stall) { (void)stall; }

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: %s FILE.DMS HEROCHARA.GLB HOSTROOM.GLB [MAX_TICKS] [JUMP_STEPS]\n", argv[0]); return 2; }
    const char *hostGlb = argv[3];
    int maxTicks = argc > 4 ? atoi(argv[4]) : 900;
    int jumps[64]; int nJumps = 0;
    if (argc > 5) {
        char *tok = strtok(argv[5], ",");
        while (tok && nJumps < 64) { jumps[nJumps++] = atoi(tok); tok = strtok(NULL, ","); }
    }

    Scene sc;
    if (!scene_load_glb(&sc, hostGlb)) {
        fprintf(stderr, "host scene load FAILED (%s)\n", hostGlb); return 2;
    }
    int ci = sh1_chara_add(argv[2], NULL, &sc, 1);
    if (ci < 0) { fprintf(stderr, "chara add FAILED\n"); return 2; }
    printf("[harness] HERO staged (chara %d)\n", ci);

    Sh1DmsPlayer *p = &g_cutPlayer;
    if (!sh1_dms_load(&p->dms, argv[1])) { fprintf(stderr, "DMS load FAILED\n"); return 2; }
    printf("[harness] DMS loaded\n");
    sh1_dms_player_init(p, 1.0);
    sh1_dms_driver_attach(p);

    int lastStep = -99, stall = 0;
    for (int t = 0; t < maxTicks; t++) {
        sh1_dms_player_step(p, 1.0 / 30.0);
        if (p->semStep == lastStep) stall++;
        else stall = 0;
        if (stall > 40) {
            for (int j = 0; j < nJumps; j++)
                if (jumps[j] == p->semStep) {
                    printf("[harness] step %d stalled %d ticks — the no-XA msg hold; jumping (the engine paces it on the XA line)\n",
                           p->semStep, stall);
                    p->semStep++;
                    stall = 0;
                }
        }
        lastStep = p->semStep;
        sh1_chara_tick(1.0 / 30.0, p);
        int st = -1;
        sh1_anm_player_anim_status(&st);
        printf("t%04d step=%d st=%d kf=%d\n", t, p->semStep, st,
               sh1_anm_player_keyframe());
        if (p->semStep < -1) break;   /* the END */
    }
    return 0;
}

/* W197 (vfxwire): the cutscene smoke seams (sh1_smoke.c) — the inert
 * stub form (the smoke rows' own driver — AMUSE1 — is not this
 * harness's schedule). */
void sh1_smoke_cutscene_hold(void) {}
void sh1_smoke_cutscene_stage(int overlay, int stage,
                              int32_t x, int32_t y, int32_t z) {
    (void)overlay; (void)stage; (void)x; (void)y; (void)z;
}
