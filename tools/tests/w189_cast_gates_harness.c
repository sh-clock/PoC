/* w189_cast_gates_harness.c — the W189-L unguarded double->int cast sweep.
 *
 * THE BUG (audit W189-C8, the same C11 6.3.1.4 class PR #965 gated at the
 * sh1_sh1x_ot.c/sh1_dms.c seams): 28 sites in src/sh1_scene.c fed a raw
 * JV_NUM double (or an sscanf-%f float, or a float quantized through a
 * JSON rot0) straight into `(int)` — no isfinite, no range check.  A
 * hostile GLB JSON chunk carries 1e999 (grammar-legal under the ECMA-262
 * JSONNumber production; strtod -> inf), and `(int)inf` is
 * float-cast-overflow UB — the practical x86-64 cvttsd2si result is the
 * "integer indefinite" INT_MIN, so every platform build so far survived
 * BY LUCK.  The masked clut forms ((unsigned short)((int)x & 0xFFFF))
 * punted INT_MIN to 0x0000 and the (uint8_t) forms to 0 — the sweep
 * routes every site through jd2i (sh1_json.c, the W63 defined-cast law:
 * == (int)x for every finite in-range double, INT_MIN otherwise), which
 * is bit-for-bit identical in-range and DEFINED for inf/NaN/out-of-range.
 *
 * THE GATE: drives the REAL sh1x_load (unity-included, no stub, no copy)
 * over two docs:
 *   1. the HOSTILE doc — 1e999 planted at every swept site family
 *      (modelOrder, billboard offsets, the 8 clut blocks waterFloor/
 *      waterTex/fireTex/glassTex/acidTex/smokeTex/ufoTex/drWave, the
 *      tvPaint cA/cB corners + paletteStrip, the wfSeg stream fields,
 *      vzBase, instRange, the sscanf-sourced driveGate string, the
 *      chunkGate pair, and rot0 through the driver-0 accumulator +
 *      rawVy quantizers), asserting each lands on the DEFINED value
 *      (INT_MIN, or its masked/truncated low bits) — the exact practical
 *      x86-64 result, now defined;
 *   2. the WELL-FORMED doc — the same sites with engine-domain values,
 *      asserting BIT-EXACT passthrough (jd2i(x) == (int)x for every
 *      in-range double: modelOrder (uint8_t) truncation, the clut
 *      & 0xFFFF masks, the Q12 quantizations -67174/6553/1024/1638/
 *      2048/204/409, Q12(19.7)=80691, the driveGate 8.0/20.0/-28.0/
 *      22.0 -> 32768/81920/-114688/90112, rot0 180deg -> rawVy 2048).
 *
 * THE UBSAN HALF of the gate lives in the driver
 * (tools/tests/w189_cast_gates_test.py): the SAME harness source is
 * compiled with -fsanitize=undefined,float-cast-overflow and the run
 * must be free of "runtime error:" lines.  CONTROL (recorded in the
 * W189-L commit body, reproduced on pristine main): the hostile doc
 * fires ~28 float-cast-overflow reports across the swept sites (one per
 * distinct parse line; the sanitized harness on main still PASSES the
 * value assertions — the practical result and the defined result agree
 * bit-for-bit, which is exactly the sweep's no-behavior-change
 * contract — the sanitizer stderr is the differential).
 *
 * usage: compiled + driven by tools/tests/w189_cast_gates_test.py
 *        (or standalone: cc -I src -o w189cg tools/tests/w189_cast_gates_harness.c -lm)
 */

#include "sh1_platform.c"
#include "sh1_perf.c"
#include "sh1_json.c"
#include "sh1_inflate.c"
#include "sh1_math.c"
#include "sh1_scene.c"
#include <string.h>

/* ---- the LATER-component seams (the dms_dump_harness / w189_subcell_oob
 * stub law: this prefix stops at sh1_scene.c, so the bodies the unity TU
 * serves from sh1_mapdata.c / sh1_vcam.c keep the link; both are inert
 * for this battery — the docs carry no mapData and no cameras). -------- */
static void sh1x_mapdata_parse(Sh1x *sx, const JValue *sh) {
    (void)sx; (void)sh;
}
int vcam_zone_from_json(const float sw[4], const float rd[4], const char *flags,
                        const char *area, const char *rd_type, const char *mv_y_type,
                        const char *cam_mv_type, float max_hy, float min_hy, float ofs_hy,
                        const char *lens_flare, float fix_x, float fix_y, int end,
                        VcRoadData *out) {
    (void)sw; (void)rd; (void)flags; (void)area; (void)rd_type; (void)mv_y_type;
    (void)cam_mv_type; (void)max_hy; (void)min_hy; (void)ofs_hy; (void)lens_flare;
    (void)fix_x; (void)fix_y; (void)end; (void)out;
    return 0;
}

static int fails = 0;

static void ok(int cond, const char *name) {
    if (!cond) { printf("FAIL: %s\n", name); fails++; }
    else printf("ok: %s\n", name);
}

/* ---- the doc builder: a tiny append-only string buffer ----------------
 * (the texture blocks need multi-KB base64 runs of 'A' — every 4 'A's
 * decode to 3 zero bytes through sh_b64_decode; runs keep the DOC a
 * runtime build instead of a 110 KB literal).                          */
static char doc[131072];
static char *dp;
static char *app(const char *s) { dp += sprintf(dp, "%s", s); return dp; }
static char *apprun(char c, int n) { while (n-- > 0) *dp++ = c; *dp = 0; return dp; }
/* N zero payload bytes -> the exact 'A'-run length that decodes to N
 * (3 bytes per 4 chars, +1 byte per 2 trailing chars / +2 per 3)       */
static char *appzeros(int nbytes) {
    int full = nbytes / 3, rem = nbytes % 3;
    apprun('A', full * 4 + (rem == 1 ? 2 : rem == 2 ? 3 : 0));
    return dp;
}

/* one clut row: [lead, 0, 0, ..., 0] (16 entries, the lead hostile or a
 * plain engine value in slot 1 for the row the asserts read)           */
static void clut_row(const char *lead, const char *one) {
    app("["); app(lead); app(","); app(one);
    for (int k = 2; k < 16; k++) app(",0");
    app("]");
}

int main(void) {
    /* ============ DOC 1: the hostile GLB (1e999 at every site) ======== */
    dp = doc;
    app("{\"scene\":0,\"scenes\":[{\"nodes\":[0],\"extras\":{\"SH1X\":{");
    app("\"header\":{\"chunkX\":0,\"chunkZ\":0},");
    /* Group T :1114 — modelOrder (the JV_NUM gate checks type, not range) */
    app("\"modelOrder\":[1e999,5],");
    app("\"modelBuffers\":[{\"billboardInstanceCount\":1,"
        "\"billboards\":[{\"offset\":[1e999,2.9,-3.9],\"idx\":7}],"
        "\"modelInstanceCount\":0,\"subchunkCount\":0}],");
    /* Group U :1343 — waterFloor.clut15 (a FLAT 16-entry array) */
    app("\"waterFloor\":{\"clut15\":[1e999,0");
    for (int k = 2; k < 16; k++) app(",0");
    app("]},");
    /* Group U :1374 — waterTex (8192-byte 4bpp sheet + 2 clut rows) */
    app("\"waterTex\":{\"pixels\":\""); appzeros(8192);
    app("\",\"clut\":["); clut_row("1e999", "0"); app(","); clut_row("0", "4660");
    app("]},");
    /* Group U :1417 — fireTex (>=128x136 4bpp) */
    app("\"fireTex\":{\"width\":128,\"height\":136,\"bpp\":4,\"pixels\":\"");
    appzeros((128 * 136) / 2); app("\",\"clut\":[");
    clut_row("1e999", "0"); app(","); clut_row("0", "4660"); app("]},");
    /* Group U :1459 — glassTex (>=64x64 4bpp) */
    app("\"glassTex\":{\"width\":64,\"height\":64,\"bpp\":4,\"pixels\":\"");
    appzeros((64 * 64) / 2); app("\",\"clut\":[");
    clut_row("1e999", "43981"); app("]},");
    /* Group U :1501 — acidTex (>=128x128 4bpp) */
    app("\"acidTex\":{\"width\":128,\"height\":128,\"bpp\":4,\"pixels\":\"");
    appzeros((128 * 128) / 2); app("\",\"clut\":[");
    clut_row("1e999", "0"); app(","); clut_row("0", "-1"); app("]},");
    /* Group U :1544 — smokeTex (>=32x96 4bpp) */
    app("\"smokeTex\":{\"width\":32,\"height\":96,\"bpp\":4,\"pixels\":\"");
    appzeros((32 * 96) / 2); app("\",\"clut\":[");
    clut_row("1e999", "32768"); app("]},");
    /* Group U :1586 — ufoTex (>=128x128 4bpp) */
    app("\"ufoTex\":{\"width\":128,\"height\":128,\"bpp\":4,\"pixels\":\"");
    appzeros((128 * 128) / 2); app("\",\"clut\":[");
    clut_row("1e999", "0"); app("]},");
    /* Group U :1634 — envEffects.waterRefract (4096-byte DR_WAVE sheet;
     * the block's gate wants effectTexFlag == "WaterRefract") */
    app("\"envEffects\":{\"effectTexFlag\":\"WaterRefract\","
        "\"waterRefract\":{\"pixels\":\""); appzeros(4096);
    app("\",\"clut\":["); clut_row("1e999", "0"); app(","); clut_row("0", "0");
    app("]}},");
    /* Group U :1844-1851/:1879 — tvPaint screens + paletteStrip */
    app("\"tvPaint\":{\"screens\":[{\"big\":0,"
        "\"cA\":[1e999,1e999,1e999],\"cB\":[1e999,0,0]}],"
        "\"styles\":[],\"paletteStrip\":[[1e999,17]]},");
    /* the anims: [0] driver-0 spinConst with hostile rot0 (Group D),
     * [1] particles carrying the wfSeg stream (Group T), vzBase,
     * instRange, the driveGate STRING (Group E) and chunkGate          */
    app("\"propAnims\":[");
    app("{\"object\":\"H0\",\"driver\":\"spinConst\",\"rot0\":[1e999,1e999,1e999]},");
    app("{\"object\":\"H1\",\"driver\":\"particles\",\"pos\":[0,0,0],"
        "\"stream\":{\"segments\":[{\"x\":1e999,\"y\":1e999,\"z\":1e999,"
        "\"len\":1e999,\"horizontal\":1,\"heading\":1e999,\"width\":1e999,"
        "\"tileLen\":1e999,\"scrollSpeed\":1e999,\"spread\":1e999,"
        "\"rampHalf\":1e999,\"flowBase\":1e999}],\"segmentCount\":1,"
        "\"droplets\":1},"
        "\"vzBase\":1e999,\"instRange\":[1e999],"
        "\"driveGate\":\"!Get(452) && PLAYER_NEAR_POS(vx,1e999,1e999) && "
        "PLAYER_NEAR_POS(vz,1e999,1e999)\","
        "\"chunkGate\":[1e999,1e999]}");
    app("]}}}],\"nodes\":[{}],\"meshes\":[]}");
    *dp = 0;

    JValue *j = json_parse(doc, (size_t)(dp - doc));
    ok(j != NULL, "hostile SH1X doc parses (1e999 is grammar-legal)");
    if (!j) { printf("W189 CASTGATES: FAIL (%d)\n", fails + 1); return 1; }

    static Sh1x sx;
    sh1x_load(&sx, j, 1);   /* quiet=1: no boot prints */

    /* the extras skeleton is live (the sites below were reached) */
    ok(sx.modelOrderSize == 2 && sx.nBuffers == 1 && sx.hasExtras == 1,
       "hostile doc: modelOrder 2 / buffers 1 / hasExtras 1");

    /* Group T :1114 — (uint8_t)jd2i(inf) == (uint8_t)INT_MIN == 0 */
    ok(sx.modelOrder[0] == 0 && sx.modelOrder[1] == 5,
       "modelOrder [1e999,5] -> {0,5} (INT_MIN & 0xFF, in-range passthrough)");

    /* Group U :1140-1142 — billboard offsets */
    ok(sx.bufs[0].billboards[0].off[0] == INT_MIN &&
       sx.bufs[0].billboards[0].off[1] == 2 &&
       sx.bufs[0].billboards[0].off[2] == -3 &&
       sx.bufs[0].billboards[0].idx == 7,
       "billboard off [1e999,2.9,-3.9] -> {INT_MIN,2,-3} (trunc in-range)");

    /* Group U :1343 — waterFloor clut */
    ok(sx.hasWaterFloorClut && sx.waterFloorClut[0] == 0 &&
       sx.waterFloorClut[1] == 0,
       "waterFloorClut[1e999,...] -> 0 (INT_MIN & 0xFFFF)");

    /* Group U :1374/:1417/:1501/:1544/:1586/:1634 — the tex clut rows */
    ok(g_waterTexClut[0][0] == 0 && g_waterTexClut[1][1] == 4660 &&
       g_waterTexInit == 2 && sx.hasWaterTex,
       "waterTexClut row0[1e999] -> 0, row1[4660] passthrough");
    ok(g_fireTexClut[0][0] == 0 && g_fireTexClut[1][1] == 4660 &&
       g_fireTexInit == 2,
       "fireTexClut row0[1e999] -> 0, row1[4660] passthrough");
    ok(g_glassTexClut[0] == 0 && g_glassTexClut[1] == 43981 &&
       g_glassTexInit == 2,
       "glassTexClut [1e999,43981,...] -> {0,43981}");
    ok(g_acidTexClut[0][0] == 0 && g_acidTexClut[1][1] == 65535 &&
       g_acidTexInit == 2,
       "acidTexClut row0[1e999] -> 0, row1[-1] -> 0xFFFF (negative wrap)");
    ok(g_smokeTexClut[0] == 0 && g_smokeTexClut[1] == 32768 &&
       g_smokeTexInit == 2,
       "smokeTexClut [1e999,32768,...] -> {0,32768}");
    ok(g_ufoTexClut[0] == 0 && g_ufoTexInit == 2,
       "ufoTexClut [1e999,...] -> 0");
    ok(g_drWaveClut[0][0] == 0 && sx.hasDrWave,
       "drWaveClut row0[1e999] -> 0");

    /* Group U :1844-1851/:1879 — tvPaint corners + strip */
    ok(sx.tvp.hasTv &&
       sx.tvp.cA[0][0] == INT_MIN && sx.tvp.cA[0][1] == INT_MIN &&
       sx.tvp.cA[0][2] == INT_MIN &&
       sx.tvp.cB[0][0] == INT_MIN && sx.tvp.cB[0][1] == 0 &&
       sx.tvp.cB[0][2] == 0,
       "tvPaint cA/cB [1e999,...] -> INT_MIN (jd2i, defined)");
    ok(sx.tvp.strip[0][0] == 0 && sx.tvp.strip[0][1] == 17,
       "paletteStrip [1e999,17] -> {0,17} ((unsigned short)INT_MIN = 0)");

    /* the anims parse results */
    ok(sx.nAnims == 2, "both hostile anims accepted (spinConst + particles)");

    /* Group D :2337/:2354 — rot0=inf through the driver-0 accumulator
     * and the rawVy quantizer (the (float)jat itself is defined: inf) */
    ok(sx.anims[0].driver == 0 && sx.anims[0].axis == 2 &&
       sx.anims[0].cur[2] == -2147483648.0f,
       "driver0 cur[axis] = (float)jd2i(inf/360*4096) -> (float)INT_MIN");
    ok(sx.anims[0].rawVy == INT_MIN,
       "rawVy = jd2i(rot0[1]=inf * 4096/360) -> INT_MIN");

    /* Group T :1994-2027 — the wfSeg stream Q12 quantizations */
    ok(sx.anims[1].wfSeg[0].x == INT_MIN &&
       sx.anims[1].wfSeg[0].y == INT_MIN &&
       sx.anims[1].wfSeg[0].z == INT_MIN &&
       sx.anims[1].wfSeg[0].len == 1,
       "wfSeg x/y/z [1e999] -> INT_MIN; len clamped <1 -> 1 (A5 law)");
    ok(sx.anims[1].wfSeg[0].heading == INT_MIN &&
       sx.anims[1].wfSeg[0].width == INT_MIN &&
       sx.anims[1].wfSeg[0].tileLen == 1,
       "wfSeg heading/width -> INT_MIN; tileLen clamped <1 -> 1");
    ok(sx.anims[1].wfSeg[0].scrollSpd == INT_MIN &&
       sx.anims[1].wfSeg[0].spread == INT_MIN &&
       sx.anims[1].wfSeg[0].rampHalf == INT_MIN &&
       sx.anims[1].wfSeg[0].flowBase == INT_MIN,
       "wfSeg scrollSpd/spread/rampHalf/flowBase -> INT_MIN");

    /* Group T :2138/:2168 — vzBase + instRange */
    ok(sx.anims[1].rwVzBaseQ12 == INT_MIN,
       "rwVzBaseQ12 = jd2i(1e999*4096) -> INT_MIN");
    ok(sx.anims[1].instBase == INT_MIN,
       "instBase = jd2i(1e999) -> INT_MIN");

    /* Group E :2265-2268 — the sscanf-sourced driveGate: inf -> the
     * gate is REFUSED (dgNear stays 0; the !dgNear engine literals own
     * the ride drivers), never fed to the (int) quantizers */
    ok(sx.anims[1].dgNear == 0,
       "driveGate PLAYER_NEAR_POS(vx,1e999,1e999)... -> refused (isfinite)");

    /* Group U :2315 — chunkGate else-branch */
    ok(sx.anims[1].hasChunkGate &&
       sx.anims[1].chunkGate[0] == INT_MIN &&
       sx.anims[1].chunkGate[1] == INT_MIN,
       "chunkGate [1e999,1e999] -> {INT_MIN,INT_MIN}");

    sh1x_free(&sx);
    jfree(j);

    /* ============ DOC 2: the well-formed GLB (bit-exact passthrough) == */
    dp = doc;
    app("{\"scene\":0,\"scenes\":[{\"nodes\":[0],\"extras\":{\"SH1X\":{");
    app("\"header\":{\"chunkX\":0,\"chunkZ\":0},");
    app("\"modelOrder\":[7,259],");
    app("\"modelBuffers\":[{\"billboardInstanceCount\":1,"
        "\"billboards\":[{\"offset\":[1.9,2.9,-3.9],\"idx\":3}]}],");
    app("\"waterFloor\":{\"clut15\":[43981,65535");
    for (int k = 2; k < 16; k++) app(",0");
    app("]},");
    app("\"tvPaint\":{\"screens\":[{\"big\":0,"
        "\"cA\":[10,20,30],\"cB\":[40,50,60]}],"
        "\"styles\":[],\"paletteStrip\":[[1234,5678]]},");
    app("\"propAnims\":[");
    /* [0] spinConst: valid driveGate + chunkGate + rot0 180/90 Q12 law */
    app("{\"object\":\"W0\",\"driver\":\"spinConst\",\"rot0\":[0,180,90],"
        "\"driveGate\":\"!Get(452) && PLAYER_NEAR_POS(vx,8.0,20.0) && "
        "PLAYER_NEAR_POS(vz,-28.0,22.0)\","
        "\"chunkGate\":[5,6]},");
    /* [1] particles: the verbatim v39 default-segment values */
    app("{\"object\":\"W1\",\"driver\":\"particles\",\"pos\":[0,0,0],"
        "\"stream\":{\"segments\":[{\"x\":-16.4,\"y\":0.1,\"z\":-51.2,"
        "\"len\":1.6,\"horizontal\":1,\"heading\":90,\"width\":0.4,"
        "\"tileLen\":0.5,\"scrollSpeed\":0.05,\"spread\":0.4,"
        "\"rampHalf\":0.5,\"flowBase\":0.1}]},"
        "\"vzBase\":19.7,\"instRange\":[6]}");
    app("]}}}],\"nodes\":[{}],\"meshes\":[]}");
    *dp = 0;

    j = json_parse(doc, (size_t)(dp - doc));
    ok(j != NULL, "well-formed SH1X doc parses");
    if (!j) { printf("W189 CASTGATES: FAIL (%d)\n", fails + 1); return 1; }
    memset(&sx, 0, sizeof(sx));
    sh1x_load(&sx, j, 1);

    ok(sx.modelOrder[0] == 7 && sx.modelOrder[1] == 3,
       "modelOrder [7,259] -> {7,3} ((uint8_t) trunc, unchanged)");
    ok(sx.bufs[0].billboards[0].off[0] == 1 &&
       sx.bufs[0].billboards[0].off[1] == 2 &&
       sx.bufs[0].billboards[0].off[2] == -3,
       "billboard off [1.9,2.9,-3.9] -> {1,2,-3} (trunc toward zero)");
    ok(sx.waterFloorClut[0] == 43981 && sx.waterFloorClut[1] == 65535,
       "waterFloorClut [43981,65535] -> {43981,65535} (bit-exact)");
    ok(sx.tvp.cA[0][0] == 10 && sx.tvp.cA[0][1] == 20 && sx.tvp.cA[0][2] == 30 &&
       sx.tvp.cB[0][0] == 40 && sx.tvp.cB[0][1] == 50 && sx.tvp.cB[0][2] == 60,
       "tvPaint cA/cB in-range passthrough");
    ok(sx.tvp.strip[0][0] == 1234 && sx.tvp.strip[0][1] == 5678,
       "paletteStrip [1234,5678] passthrough");

    ok(sx.anims[0].cur[2] == 1024.0f && sx.anims[0].rawVy == 2048,
       "rot0 [0,180,90] z-axis: cur=1024 (90deg), rawVy=2048 (180deg)");
    ok(sx.anims[0].dgNear == 1 &&
       sx.anims[0].dgBaseXQ12 == 32768 && sx.anims[0].dgTolXQ12 == 81920 &&
       sx.anims[0].dgBaseZQ12 == -114688 && sx.anims[0].dgTolZQ12 == 90112,
       "driveGate (8.0,20.0,-28.0,22.0) -> 32768/81920/-114688/90112");
    ok(sx.anims[0].hasChunkGate &&
       sx.anims[0].chunkGate[0] == 5 && sx.anims[0].chunkGate[1] == 6,
       "chunkGate [5,6] -> {5,6}");

    ok(sx.anims[1].wfSeg[0].x == -67174 && sx.anims[1].wfSeg[0].y == 409 &&
       sx.anims[1].wfSeg[0].z == -209715 && sx.anims[1].wfSeg[0].len == 6553,
       "wfSeg x/y/z/len (-16.4,0.1,-51.2,1.6) -> -67174/409/-209715/6553");
    ok(sx.anims[1].wfSeg[0].heading == 1024 &&
       sx.anims[1].wfSeg[0].width == 1638 &&
       sx.anims[1].wfSeg[0].tileLen == 2048,
       "wfSeg heading/width/tileLen (90,0.4,0.5) -> 1024/1638/2048");
    ok(sx.anims[1].wfSeg[0].scrollSpd == 204 &&
       sx.anims[1].wfSeg[0].spread == 1638 &&
       sx.anims[1].wfSeg[0].rampHalf == 2048 &&
       sx.anims[1].wfSeg[0].flowBase == 409,
       "wfSeg scroll/spread/rampHalf/flow (0.05,0.4,0.5,0.1) -> 204/1638/2048/409");
    ok(sx.anims[1].rwVzBaseQ12 == 80691,
       "vzBase 19.7 -> rwVzBaseQ12 80691 (the v43 catalog law)");
    ok(sx.anims[1].instBase == 6,
       "instRange [6] -> instBase 6 (in-range passthrough)");

    sh1x_free(&sx);
    jfree(j);
    printf(fails ? "W189 CASTGATES: FAIL (%d)\n" : "W189 CASTGATES: ALL PASS\n",
           fails);
    return fails != 0;
}
