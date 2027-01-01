/* ==================================================================== */
/* w198_anm_shiftmask_harness.c — THE BONE-ACTIVE MASK 5-BIT WRAP GATE.  */
/*                                                                        */
/* THE LAW (the W198-F F1 finding, independently re-verified): the       */
/* engine's Anim_BonesUpdate gate is                      */
/*     if (activeBoneFlags & (1 << boneIdx))   -- anim.c:119             */
/* with u32 activeBoneFlags (anim.c:75/:107). On the MIPS target the     */
/* `1 << boneIdx` compiles to SLLV, which MASKS THE VARIABLE SHIFT       */
/* AMOUNT TO THE LOW 5 BITS — the engine tests bit (boneIdx & 31), so    */
/* bones 32..63 re-test bits 0..31 of the mask. The PoC's old bare       */
/* `1u << boneIdx` was UB in ISO C for boneIdx >= 32: x86-64's SHL       */
/* happens to apply the same 5-bit count mask (the accidental match —    */
/* PROVEN by this gate's plain leg passing identically before/after),    */
/* but AArch64's LSL does NOT mask (shift >= 32 yields 0), so bones      */
/* 32+ never take their channels there and keep the zero-init matrices  */
/* (the collapse: anm_bones_init only writes m for rotIdx < 0 bones).    */
/* The fix is the engine's own wrap spelled as defined C:                */
/*     if (activeBoneFlags & (1u << (boneIdx & 31)))                     */
/*                                                                        */
/* REACHABILITY (measured on the real corpus, input/anim/): MTH.ANM      */
/* (Floatstinger) boneCount=44, activeBoneFlags=0xFFFFFFFF, bones        */
/* 32..43 ALL carry rot channels (rotIdx 31..42 — the tentacle           */
/* segments); WRM.ANM (Twinfeeler) boneCount=53, 0xFFFFFFFF, bones       */
/* 32..52 ALL carry rot channels (rotIdx 31..35). Every other corpus     */
/* ANM has boneCount <= 26.                                              */
/*                                                                        */
/* THE GATE (this harness = the VALUE half; the UBSan half lives in      */
/* tools/tests/w198_anm_shiftmask_gate.py, the w189_cast_gates law):     */
/*   A. MTH with the file's OWN 0xFFFFFFFF (the shipped boot state):    */
/*      every bone 1..43 gated in (flg cleared), and every               */
/*      channel-bearing bone >= 32 landed its rotation data (a nonzero   */
/*      m slot) — the anti-collapse law.                                 */
/*   B. the wrapped-bit law, MTH, flags = 0xFFFFFFFD (bit 1 — the        */
/*      wrapped bit of bone 33 — CLEAR, all others set): bone 33 NOT     */
/*      animated, its LOW TWIN bone 1 (the same wrapped bit 1) NOT       */
/*      animated either, bones 32/34/31/43 (wrapped bits 0/2/31/11)     */
/*      animated, bone 33's m still all-zero (channel skipped).          */
/*   C. the full wrap sweep, MTH: for EVERY bone b in 1..43, flags =     */
/*      all-ones minus bit (b&31) -> bone b AND its twin b-32 stay out;  */
/*      flags = ONLY bit (b&31) -> exactly the bones sharing that        */
/*      wrapped bit animate (the count law).                             */
/*   D/E. the WRM twins of A and B (53 bones, bones 33..52 the           */
/*      beyond-MTH half of the class).                                   */
/*                                                                        */
/* The UBSan leg (in the .py driver): the SAME harness under
 * -fsanitize=shift-exponent must run with ZERO "runtime error:" lines
 * (the NEW form is defined C). The scope is surgical: the
 * shift-EXPONENT class is the architectural-divergence class this fix
 * owns (x86 SHL masks the count to 5 bits; AArch64 LSL does NOT). The
 * TU's two interp sites (`*f0 << 5` / `*f0 << scaleLog2` on negative
 * s8 channel bytes — anim.c:135-136/:160-161 verbatim) are the separate
 * shift-BASE class: C99 6.5.7p4 UB but hardware-UNIFORM (x86 SHL and
 * AArch64 LSL give the identical two's-complement bit pattern for a
 * negative left shift), so it cannot diverge by platform — disclosed
 * in the PR body as the follow-up, out of this minimal fix's scope.
 * On the OLD bare `1u << boneIdx` form the leg-A/D updates fire       */
/*     shift exponent NN is too large for 32-bit type 'unsigned int'    */
/* at the gate line for every bone 32..43 / 32..52 — the discriminator  */
/* (pristine main FAILS this gate through that leg).                    */
/*                                                                        */
/* Compiles the REAL src/sh1_anm.c (unity-included, no stub, no copy —   */
/* the w190_animlock_pose_harness.c law: the component prefix through    */
/* sh1_dms.c + the later-component seams stubbed; the "used but never    */
/* defined" warnings for the prefix's dormant statics are the            */
/* dms_dump_harness-documented boundary artifact).                       */
/*                                                                        */
/* usage: driven by tools/tests/w198_anm_shiftmask_gate.py               */
/*   (or standalone: cc -O2 -std=c99 -I src -o /tmp/w198a                */
/*      tools/tests/w198_anm_shiftmask_harness.c -lm                     */
/*    and run from the repo root: /tmp/w198a [MTH.ANM] [WRM.ANM])        */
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
/* serves from sh1_render.c and beyond keep the link; none is called on  */
/* this path — the harness drives sh1_anm_load_buf + anm_bones_update    */
/* directly) --------------------------------------------------------- */

/* sh1x_rot_matrix_zxy_neg (sh1_render.c — the bone-0 builder the skin   */
/* write uses; not called here, kept for the link, w190's verbatim copy) */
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

/* W188 (post-W190 seams sh1_anm.c externs from sh1_mapdata.c — the      */
/* spawn floor probe + the main room's plane; never called on this path, */
/* the link needs them)                                                  */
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

/* ==================================================================== */
/* the gate                                                              */
/* ==================================================================== */
static int g_fail = 0, g_ok = 0;

static void check(int ok, const char *msg) {
    if (ok) { g_ok++; printf("  ok   %s\n", msg); }
    else    { g_fail++; printf("  FAIL %s\n", msg); }
}

/* the sentinel init: m/t zeroed (the bss-zero collapse state the old
 * AArch64 form left channel-bearing bones 32+ in), flg = 1 so the
 * gate's `c->flg = 0` write (anim.c:121) is the observable */
static void coords_sentinel(AnmBoneCoord *c, int n) {
    for (int i = 0; i < n; i++) {
        memset(&c[i], 0, sizeof(c[i]));
        c[i].flg = 1;
    }
}

static int gated_in(const AnmBoneCoord *c) { return c->flg == 0; }
static int m_nonzero(const AnmBoneCoord *c) {
    for (int i = 0; i < 9; i++)
        if (c->m[i] != 0) return 1;
    return 0;
}

/* one bones-update pass over the sentinel coords with the NPC mask law
 * (anim.c:107 — anmHdr->activeBoneFlags); returns a COPY of the coords
 * the caller asserts on (kf 0->1, alpha 2048 — the mid interpolation) */
static AnmBoneCoord *run_update(const Sh1Anm *a, uint32_t flags) {
    static AnmBoneCoord coords[ANM_MAX_BONES];
    static AnmModel model;   /* isPlayer 0: the NPC else-branch */
    AnmBoneCoord *ret = (AnmBoneCoord *)malloc(sizeof(coords));
    if (!ret) { fprintf(stderr, "OOM\n"); exit(2); }
    memset(&model, 0, sizeof(model));
    coords_sentinel(coords, ANM_MAX_BONES);
    /* const_cast dance kept local: anm_bones_update takes const Sh1Anm*
     * and reads a->activeBoneFlags for the NPC — the harness pins the
     * mask through the same field the loader filled (the file's own
     * 0xFFFFFFFF stays untouched in legs A/D) */
    ((Sh1Anm *)a)->activeBoneFlags = flags;
    anm_bones_update(a, &model, coords, 0, 1, 2048);
    memcpy(ret, coords, sizeof(coords));
    return ret;
}

static void leg_channel_law(const Sh1Anm *a, const char *tag,
                            int expectBones, int firstHighBone) {
    char buf[128];
    AnmBoneCoord *c = run_update(a, a->activeBoneFlags);  /* the file's own */
    snprintf(buf, sizeof(buf),
             "%s A1: the file's own mask 0x%08X gates in EVERY bone 1..%d "
             "(flg cleared)", tag, a->activeBoneFlags, a->boneCount - 1);
    int all = 1;
    for (int b = 1; b < a->boneCount; b++) all &= gated_in(&c[b]);
    check(all, buf);

    int chanBones = 0, chanOk = 1;
    for (int b = firstHighBone; b < a->boneCount; b++) {
        if (a->rotIdx[b] >= 0) {
            chanBones++;
            chanOk &= m_nonzero(&c[b]);   /* the channel landed */
        }
    }
    snprintf(buf, sizeof(buf),
             "%s A2: all %d channel-bearing bones >= %d landed rotation "
             "data (a nonzero m slot — the anti-collapse law)", tag,
             chanBones, firstHighBone);
    check(chanBones > 0 && chanOk, buf);
    (void)expectBones;
    free(c);
}

static void leg_wrapped_bit(const Sh1Anm *a, const char *tag) {
    char buf[128];
    /* bit 1 = the wrapped bit of bone 33 CLEAR, all others set */
    AnmBoneCoord *c = run_update(a, 0xFFFFFFFDu);
    check(!gated_in(&c[33]) && !m_nonzero(&c[33]),
          "B1: bone 33 NOT animated under 0xFFFFFFFD (its wrapped bit "
          "(33&31)=1 is clear) and its m stays zero (channel skipped)");
    check(!gated_in(&c[1]),
          "B2: bone 1 (the LOW TWIN — the same wrapped bit 1) NOT animated "
          "either: bone 33's gate IS bone 1's gate, the wrap identity");
    check(gated_in(&c[32]) && gated_in(&c[34]) && gated_in(&c[31]) &&
          gated_in(&c[a->boneCount - 1]),
          "B3: bones 32/34/31 and the last bone (wrapped bits 0/2/31) "
          "still animate — only bit 1's class is out");
    free(c);
}

static void leg_wrap_sweep(const Sh1Anm *a, const char *tag) {
    char buf[128];
    int okNeg = 1, okPos = 1, okCount = 1;
    for (int b = 1; b < a->boneCount; b++) {
        uint32_t k = (uint32_t)b & 31u;
        /* all-ones minus the bone's wrapped bit: b and its low twin out */
        AnmBoneCoord *c = run_update(a, 0xFFFFFFFFu & ~(1u << k));
        okNeg &= !gated_in(&c[b]);
        if (b >= 32) okNeg &= !gated_in(&c[b - 32]);
        free(c);
        /* ONLY the wrapped bit: b and its low twin in, every other
         * bone out — and the animated-count law (exactly the bones
         * sharing wrapped bit k) */
        c = run_update(a, 1u << k);
        okPos &= gated_in(&c[b]);
        /* the low twin b-32 shares the wrapped bit; bone 0 (b == 32's
         * twin) is the ROOT the engine's loop itself skips (anim.c:110
         * "Skip root bone (index 0) and start processing from bone 1") */
        if (b >= 33) okPos &= gated_in(&c[b - 32]);
        int want = 0, got = 0;
        for (int x = 1; x < a->boneCount; x++) {
            if (((uint32_t)x & 31u) == k) want++;
            if (gated_in(&c[x])) got++;
        }
        okCount &= (want == got);
        free(c);
    }
    snprintf(buf, sizeof(buf),
             "%s C1: the all-ones-minus-(b&31) sweep — every bone b in "
             "1..%d stays out, its low twin b-32 too (the wrapped-bit law)",
             tag, a->boneCount - 1);
    check(okNeg, buf);
    snprintf(buf, sizeof(buf),
             "%s C2: the single-bit-(b&31) sweep — every bone b in 1..%d "
             "animates, its low twin too, and the animated set is EXACTLY "
             "the wrapped-bit class (the count law)",
             tag, a->boneCount - 1);
    check(okPos && okCount, buf);
}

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
    const char *mthPath = argc > 1 ? argv[1] : "input/anim/MTH.ANM";
    const char *wrmPath = argc > 2 ? argv[2] : "input/anim/WRM.ANM";
    long lenM = 0, lenW = 0;
    uint8_t *bufM = read_whole_file(mthPath, &lenM);
    uint8_t *bufW = read_whole_file(wrmPath, &lenW);
    if (!bufM || !bufW) {
        fprintf(stderr, "w198 harness: cannot read %s / %s\n",
                mthPath, wrmPath);
        return 2;
    }
    Sh1Anm anmM, anmW;
    if (!sh1_anm_load_buf(&anmM, bufM, (size_t)lenM, mthPath) ||
        !sh1_anm_load_buf(&anmW, bufW, (size_t)lenW, wrmPath)) {
        fprintf(stderr, "w198 harness: the real corpus parse failed\n");
        return 2;
    }
    printf("[harness] MTH.ANM: %d bones, activeBoneFlags 0x%08X, %d kf\n",
           anmM.boneCount, anmM.activeBoneFlags, anmM.keyframeCount);
    printf("[harness] WRM.ANM: %d bones, activeBoneFlags 0x%08X, %d kf\n",
           anmW.boneCount, anmW.activeBoneFlags, anmW.keyframeCount);
    check(anmM.boneCount == 44 && anmM.activeBoneFlags == 0xFFFFFFFFu,
          "A0: MTH.ANM is the 44-bone / 0xFFFFFFFF corpus file (the "
          "gate's reachability ground)");
    check(anmW.boneCount == 53 && anmW.activeBoneFlags == 0xFFFFFFFFu,
          "D0: WRM.ANM is the 53-bone / 0xFFFFFFFF corpus file");

    printf("-- LEG A/B/C: MTH.ANM (Floatstinger, bones 32..43 past 31) --\n");
    leg_channel_law(&anmM, "MTH", 44, 32);
    leg_wrapped_bit(&anmM, "MTH");
    leg_wrap_sweep(&anmM, "MTH");

    printf("-- LEG D/E: WRM.ANM (Twinfeeler, bones 32..52 past 31) --\n");
    leg_channel_law(&anmW, "WRM", 53, 32);
    leg_wrapped_bit(&anmW, "WRM");

    printf("\n%d ok, %d FAIL\n", g_ok, g_fail);
    return g_fail ? 1 : 0;
}
