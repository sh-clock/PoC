/* ==================================================================== */
/* w198_anm_reject_harness.c — THE sh1_chara_add usedEmbedded REJECT      */
/* OWNERSHIP GATE (W198-G F2).                                           */
/*                                                                       */
/* THE BUG (independently re-verified before this gate was written):     */
/* sh1_chara_add's usedEmbedded path handed the decoded extras.anm.anmRaw*/
/* buffer to sh1_anm_load_buf with the buffer ownership REMOVED from the */
/* slot:                                                                 */
/*                                                                       */
/*     uint8_t *buf = c->anmRaw;                                         */
/*     c->anmRaw = NULL;                                                 */
/*     if (!sh1_anm_load_buf(&c->anm, buf, c->anmRawSize, anmUse)) {     */
/*         c->anmRaw = buf;   <-- the RESTORE re-stored a FREED pointer  */
/*         return -1;                                                    */
/*     }                                                                 */
/*                                                                       */
/* sh1_anm_load_buf's OWN ownership law frees `buf` on EVERY reject      */
/* (its :177 len<26, :197 boneCount, :206 header-consistency, :214 data- */
/* overrun, :237 bind-index paths) — so the restored c->anmRaw is        */
/* DANGLING.  The failed slot is never counted (g_anmCharaCount++ only   */
/* at the success tail), so sh1_chara_shutdown's loop (:5522, i <        */
/* g_anmCharaCount) never visits it: the restore is a DEAD STORE today   */
/* — but it is a LATENT DOUBLE-FREE the moment the slot ever gets        */
/* counted (the shutdown's free(c->anmRaw) at :5528 would free the       */
/* already-freed buffer).  The sibling caller sh1_anm_alias_stage        */
/* (:1344-1347) already spells the correct law for the SAME reject:      */
/* "the parse's own loud reject freed the buffer — the entry is skipped" */
/* — no restore.                                                         */
/*                                                                       */
/* THE FIX: the reject returns WITHOUT re-storing the freed pointer      */
/* (c->anmRaw stays NULL — the slot keeps its never-counted state, and   */
/* nothing dangling is left in it).                                      */
/*                                                                       */
/* THE GATE (one GLB per process — LSan isolation per reject class):     */
/*   1. sh1_chara_add(GLB, NULL, &sc, 1) over a crafted chara GLB whose  */
/*      skin parses CLEAN but whose embedded anmRaw is a malformed ANM   */
/*      (>= 26 B so the embed path is taken; boneCount < 2 etc. — the    */
/*      load_buf reject classes).                                        */
/*   2. The slot state is printed (rc / count / anmRaw / mapCount /      */
/*      hasAnm / anm.buf); the DRIVER asserts anmRaw == NULL on this     */
/*      branch — on pristine main it is the dangling restore (non-NULL). */
/*   3. THE HAZARD LEGS (run only when anmRaw != NULL — pristine):       */
/*      a volatile dereference of the stored pointer (ASan:              */
/*      heap-use-after-free — the restored pointer points into freed     */
/*      memory, the live proof the "restore for the shutdown free"       */
/*      comment's pointer is dead); then the HYPOTHETICAL-COUNT leg —    */
/*      g_anmCharaCount is forced to 1 (the "slot ever gets counted"     */
/*      future) and the REAL sh1_chara_shutdown runs: free() of the      */
/*      dangling anmRaw = the double-free, live under ASan.              */
/*   4. On THIS branch (anmRaw == NULL) the same forced-count shutdown   */
/*      is the CLEANUP: the REAL shutdown frees the slot's remaining     */
/*      staged buffers (the never-counted state reclaimed through the   */
/*      engine's own path) — and free(NULL) proves the counter never     */
/*      sees a freed pointer (the double-free class impossible).         */
/*                                                                       */
/* The GLBs are crafted by tools/tests/w198_anm_reject_gate.py (a valid  */
/* F1b-shaped skin — 18 joints with sh1xAnmBone extras, POSITION/        */
/* TEXCOORD_0/JOINTS_0/WEIGHTS_0 accessors, MAT4 IBM — plus the hostile  */
/* extras.chara.anm.anmRaw; the handoff control embeds the REAL          */
/* input/HB_BASE.ANM bytes).                                             */
/*                                                                       */
/* usage: w198_anm_reject_harness GLB                                    */
/*   (built by tools/tests/w198_anm_reject_gate.py; standalone:          */
/*    cc -O1 -std=c99 -w -I src -o /tmp/w198ar tools/tests/              */
/*      w198_anm_reject_harness.c -lm)                                   */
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

/* ---- the later-component seams (the w190_animlock_pose_harness stub   */
/* law: this prefix stops at sh1_dms.c, so the bodies the unity TU       */
/* serves from sh1_render.c and beyond keep the link — none is called    */
/* on this path except sh1x_rot_matrix_zxy_neg, the verbatim w190 copy)  */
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

/* W188 (post-W190 seams sh1_anm.c externs from sh1_mapdata.c) */
float g_mapdataPlaneY = 0.0f;
float sh1x_floor_at_engine(float x, float zEngine) {
    (void)x; (void)zEngine; return g_mapdataPlaneY;
}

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
    if (argc < 2) {
        fprintf(stderr, "usage: %s CHARA.GLB\n", argv[0]);
        return 2;
    }
    Scene sc;
    memset(&sc, 0, sizeof(sc));
    int rc = sh1_chara_add(argv[1], NULL, &sc, 1);
    const AnmChara *c = &g_anmCharas[0];
    printf("ADD rc=%d count=%d anmRaw=%p mapCount=%d hasAnm=%d "
           "anmBuf=%p ibm=%p bindPos=%p joint=%p\n",
           rc, g_anmCharaCount, (void *)c->anmRaw, c->mapCount,
           c->hasAnm, (void *)c->anm.buf, (void *)c->ibm,
           (void *)c->bindPos, (void *)c->joint);
    fflush(stdout);

    if (c->anmRaw != NULL) {
        /* THE HAZARD, live: the restored pointer points into memory
         * sh1_anm_load_buf already freed — ASan proves it (the plain
         * build reads freed bytes; the DRIVER fails the NULL assertion
         * regardless). W198_NO_DEREF=1 skips to the forced-shutdown
         * double-free leg (the evidence pair for the PR body). */
        printf("DANGLING-RESTORE anmRaw=%p (the restored pointer is "
               "post-free)\n", (void *)c->anmRaw);
        fflush(stdout);
        if (!getenv("W198_NO_DEREF")) {
            volatile uint8_t probe = *(volatile uint8_t *)c->anmRaw;
            (void)probe;
        }
        /* THE HYPOTHETICAL-COUNT FUTURE: were this slot ever counted,
         * sh1_chara_shutdown's free(c->anmRaw) double-frees it. */
        g_anmCharaCount = 1;
        sh1_chara_shutdown();
        g_anmCharaCount = 0;
        printf("FORCED-SHUTDOWN-OVER-DANGLING completed (the latent "
               "double-free fired or corrupted silently)\n");
    } else {
        /* THE BRANCH: nothing dangling; the same forced-count shutdown
         * is the CLEANUP — the REAL shutdown reclaims the never-counted
         * slot's staged buffers, and free(NULL) proves the counter
         * never sees a freed pointer. */
        g_anmCharaCount = 1;
        sh1_chara_shutdown();
        g_anmCharaCount = 0;
        printf("FORCED-SHUTDOWN-CLEAN completed (anmRaw NULL — "
               "free(NULL); the staged buffers reclaimed through the "
               "real shutdown)\n");
    }
    /* the merged host scene (a SUCCESSFUL add grows sc's heap arrays —
     * the merge-refused reject path leaves sc untouched); the harness
     * owns the dst Scene, so it frees it (LSan clean) */
    scene_free(&sc);
    fflush(stdout);
    return 0;
}
