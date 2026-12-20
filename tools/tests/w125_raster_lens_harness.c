/* ==================================================================== */
/* W125 — raster/lens-flare UV+color numerical harness.                 */
/*                                                                      */
/* Re-derives, side by side and from the sources only:                  */
/*   (A) SwanStation's software GPU polygon path (GPL-3.0,              */
/*       src/core/gpu_sw_backend.cpp DrawPolygon/DrawTriangle/DrawSpan/  */
/*       CalcIDeltas/AddIDeltas + gpu_types.h COORD_FBS) — a verbatim   */
/*       integer-for-integer port of the parts that decide the sampled  */
/*       texel and the gouraud color.                                   */
/*   (B) the PoC's fx_blit_sprite_quad UV solve (src/sh1_lens_flare.c)  */
/*   (C) the PoC's raster_tri UV DDA + gouraud interpolation            */
/*       (src/sh1_raster.c).                                            */
/*                                                                      */
/* Build:  cc -O2 -std=c99 -Wall -o /tmp/w125 tools/tests/w125_raster_lens_harness.c */
/* Run:    /tmp/w125                                                     */
/* ==================================================================== */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>

/* the real flare sheets (extracted from BG_ETC.TIM) */
#include "../../src/flare_tim_data.h"

/* -------------------------------------------------------------------- */
/* (A) SwanStation GPU_SW_Backend — verbatim port                        */
/* -------------------------------------------------------------------- */
#define COORD_FBS 12
#define COORD_MF_INT(n) ((n) << COORD_FBS)
#define COORD_POST_PADDING 12

typedef struct { int32_t x, y; uint8_t u, v, r, g, b; } SVtx;

static int64_t MakePolyXFP(int32_t x)
{
  return ((uint64_t)x << 32) + ((1ULL << 32) - (1 << 11));
}
static int64_t MakePolyXFPStep(int32_t dx, int32_t dy)
{
  int64_t dx_ex = (uint64_t)dx << 32;
  if (dx_ex < 0) dx_ex -= dy - 1;
  if (dx_ex > 0) dx_ex += dy - 1;
  return dx_ex / dy;
}
static int32_t GetPolyXFP_Int(int64_t xfp) { return (int32_t)(xfp >> 32); }
static int32_t TruncGPUVertexPosition(int32_t x)
{
  return (int32_t)((uint32_t)x << 21) >> 21;
}

typedef struct {
  uint32_t du_dx, dv_dx, dr_dx, dg_dx, db_dx;
  uint32_t du_dy, dv_dy, dr_dy, dg_dy, db_dy;
} IDeltas;
typedef struct { uint32_t u, v, r, g, b; } IGroup;

#define CALCIS(A, B, C, x, y) \
  (((B->x - A->x) * (C->y - B->y)) - ((C->x - B->x) * (B->y - A->y)))

static int CalcIDeltas(IDeltas *idl, const SVtx *A, const SVtx *B, const SVtx *C)
{
  int32_t denom = CALCIS(A, B, C, x, y);
  if (!denom) return 0;
  idl->dr_dx = (uint32_t)(CALCIS(A, B, C, r, y) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->dr_dy = (uint32_t)(CALCIS(A, B, C, x, r) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->dg_dx = (uint32_t)(CALCIS(A, B, C, g, y) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->dg_dy = (uint32_t)(CALCIS(A, B, C, x, g) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->db_dx = (uint32_t)(CALCIS(A, B, C, b, y) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->db_dy = (uint32_t)(CALCIS(A, B, C, x, b) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->du_dx = (uint32_t)(CALCIS(A, B, C, u, y) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->du_dy = (uint32_t)(CALCIS(A, B, C, x, u) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->dv_dx = (uint32_t)(CALCIS(A, B, C, v, y) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  idl->dv_dy = (uint32_t)(CALCIS(A, B, C, x, v) * (1 << COORD_FBS) / denom) << COORD_POST_PADDING;
  return 1;
}

static void AddDX(IGroup *ig, const IDeltas *idl, uint32_t count)
{
  ig->u += idl->du_dx * count; ig->v += idl->dv_dx * count;
  ig->r += idl->dr_dx * count; ig->g += idl->dg_dx * count; ig->b += idl->db_dx * count;
}
static void AddDY(IGroup *ig, const IDeltas *idl, uint32_t count)
{
  ig->u += idl->du_dy * count; ig->v += idl->dv_dy * count;
  ig->r += idl->dr_dy * count; ig->g += idl->dg_dy * count; ig->b += idl->db_dy * count;
}

/* per-pixel sink */
typedef struct {
  int x, y;
  int u, v;              /* texel coords (Truncate8 of the Q24 accumulator) */
  int r, g, b;           /* gouraud color (Truncate8)                       */
} SSample;

static SSample g_samples[1 << 20];
static int g_nsamples;
static int32_t g_area_left, g_area_right, g_area_top, g_area_bottom;

static void DrawSpan(IGroup ig, const IDeltas *idl,
                     int32_t y, int32_t x_start, int32_t x_bound)
{
  int32_t x_ig_adjust = x_start;
  int32_t w = x_bound - x_start;
  int32_t x = TruncGPUVertexPosition(x_start);
  if (x < g_area_left) { int32_t d = g_area_left - x; x_ig_adjust += d; x += d; w -= d; }
  if ((x + w) > (g_area_right + 1)) w = g_area_right + 1 - x;
  if (w <= 0) return;
  AddDX(&ig, idl, (uint32_t)x_ig_adjust);
  AddDY(&ig, idl, (uint32_t)y);
  do {
    SSample *s = &g_samples[g_nsamples++];
    s->x = x; s->y = y;
    s->u = (int)(uint8_t)(ig.u >> (COORD_FBS + COORD_POST_PADDING));
    s->v = (int)(uint8_t)(ig.v >> (COORD_FBS + COORD_POST_PADDING));
    s->r = (int)(uint8_t)(ig.r >> (COORD_FBS + COORD_POST_PADDING));
    s->g = (int)(uint8_t)(ig.g >> (COORD_FBS + COORD_POST_PADDING));
    s->b = (int)(uint8_t)(ig.b >> (COORD_FBS + COORD_POST_PADDING));
    x++;
    AddDX(&ig, idl, 1);
  } while (--w > 0);
}

static void DrawTriangle(SVtx *vv0, SVtx *vv1, SVtx *vv2)
{
  const SVtx *v0 = vv0, *v1 = vv1, *v2 = vv2;
  uint32_t core_vertex;
  {
    uint32_t cvtemp = 0;
    if (v1->x <= v0->x) {
      if (v2->x <= v1->x) cvtemp = (1 << 2); else cvtemp = (1 << 1);
    } else if (v2->x < v0->x) cvtemp = (1 << 2);
    else cvtemp = (1 << 0);

    if (v2->y < v1->y) {
      const SVtx *t = v2; v2 = v1; v1 = t;
      cvtemp = ((cvtemp >> 1) & 0x2) | ((cvtemp << 1) & 0x4) | (cvtemp & 0x1);
    }
    if (v1->y < v0->y) {
      const SVtx *t = v1; v1 = v0; v0 = t;
      cvtemp = ((cvtemp >> 1) & 0x1) | ((cvtemp << 1) & 0x2) | (cvtemp & 0x4);
    }
    if (v2->y < v1->y) {
      const SVtx *t = v2; v2 = v1; v1 = t;
      cvtemp = ((cvtemp >> 1) & 0x2) | ((cvtemp << 1) & 0x4) | (cvtemp & 0x1);
    }
    core_vertex = cvtemp >> 1;
  }
  if (v0->y == v2->y) return;

  int64_t base_coord = MakePolyXFP(v0->x);
  int64_t base_step = MakePolyXFPStep((v2->x - v0->x), (v2->y - v0->y));
  int64_t bound_coord_us, bound_coord_ls;
  int right_facing;
  if (v1->y == v0->y) { bound_coord_us = 0; right_facing = (v1->x > v0->x); }
  else {
    bound_coord_us = MakePolyXFPStep((v1->x - v0->x), (v1->y - v0->y));
    right_facing = (bound_coord_us > base_step);
  }
  if (v2->y == v1->y) bound_coord_ls = 0;
  else bound_coord_ls = MakePolyXFPStep((v2->x - v1->x), (v2->y - v1->y));

  IDeltas idl;
  if (!CalcIDeltas(&idl, v0, v1, v2)) return;

  const SVtx *vertices[3] = {v0, v1, v2};
  IGroup ig;
  ig.u = (COORD_MF_INT(vertices[core_vertex]->u) + (1 << (COORD_FBS - 1))) << COORD_POST_PADDING;
  ig.v = (COORD_MF_INT(vertices[core_vertex]->v) + (1 << (COORD_FBS - 1))) << COORD_POST_PADDING;
  ig.r = (COORD_MF_INT(vertices[core_vertex]->r) + (1 << (COORD_FBS - 1))) << COORD_POST_PADDING;
  ig.g = (COORD_MF_INT(vertices[core_vertex]->g) + (1 << (COORD_FBS - 1))) << COORD_POST_PADDING;
  ig.b = (COORD_MF_INT(vertices[core_vertex]->b) + (1 << (COORD_FBS - 1))) << COORD_POST_PADDING;
  AddDX(&ig, &idl, (uint32_t)-vertices[core_vertex]->x);
  AddDY(&ig, &idl, (uint32_t)-vertices[core_vertex]->y);

  struct TriangleHalf {
    uint64_t x_coord[2]; uint64_t x_step[2];
    int32_t y_coord, y_bound; int dec_mode;
  } tripart[2];

  uint32_t vo = 0, vp = 0;
  if (core_vertex != 0) vo = 1;
  if (core_vertex == 2) vp = 3;

  {
    struct TriangleHalf *tp = &tripart[vo];
    tp->y_coord = vertices[0 ^ vo]->y;
    tp->y_bound = vertices[1 ^ vo]->y;
    tp->x_coord[right_facing] = (uint64_t)MakePolyXFP(vertices[0 ^ vo]->x);
    tp->x_step[right_facing] = (uint64_t)bound_coord_us;
    tp->x_coord[!right_facing] = (uint64_t)(base_coord + ((vertices[vo]->y - vertices[0]->y) * base_step));
    tp->x_step[!right_facing] = (uint64_t)base_step;
    tp->dec_mode = (int)vo;
  }
  {
    struct TriangleHalf *tp = &tripart[vo ^ 1];
    tp->y_coord = vertices[1 ^ vp]->y;
    tp->y_bound = vertices[2 ^ vp]->y;
    tp->x_coord[right_facing] = (uint64_t)MakePolyXFP(vertices[1 ^ vp]->x);
    tp->x_step[right_facing] = (uint64_t)bound_coord_ls;
    tp->x_coord[!right_facing] =
      (uint64_t)(base_coord + ((vertices[1 ^ vp]->y - vertices[0]->y) * base_step));
    tp->x_step[!right_facing] = (uint64_t)base_step;
    tp->dec_mode = (int)vp;
  }

  for (uint32_t i = 0; i < 2; i++) {
    int32_t yi = tripart[i].y_coord, yb = tripart[i].y_bound;
    uint64_t lc = tripart[i].x_coord[0], ls = tripart[i].x_step[0];
    uint64_t rc = tripart[i].x_coord[1], rs = tripart[i].x_step[1];
    if (tripart[i].dec_mode) {
      while (yi > yb) {
        yi--; lc -= ls; rc -= rs;
        int32_t y = TruncGPUVertexPosition(yi);
        if (y < g_area_top) break;
        if (y > g_area_bottom) continue;
        DrawSpan(ig, &idl, yi, GetPolyXFP_Int((int64_t)lc), GetPolyXFP_Int((int64_t)rc));
      }
    } else {
      while (yi < yb) {
        int32_t y = TruncGPUVertexPosition(yi);
        if (y > g_area_bottom) break;
        if (y >= g_area_top)
          DrawSpan(ig, &idl, yi, GetPolyXFP_Int((int64_t)lc), GetPolyXFP_Int((int64_t)rc));
        yi++; lc += ls; rc += rs;
      }
    }
  }
}

static void DrawPolygon(SVtx v[4])
{
  DrawTriangle(&v[0], &v[1], &v[2]);
  DrawTriangle(&v[2], &v[1], &v[3]);
}

/* -------------------------------------------------------------------- */
/* (B) the PoC's fx_blit_sprite_quad (UV solve only, both branches)      */
/* -------------------------------------------------------------------- */
static int fx_tri_covers_px(int px, int py, int x0, int y0, int x1, int y1, int x2, int y2)
{
  long area = (long)(x1 - x0) * (y2 - y0) - (long)(x2 - x0) * (y1 - y0);
  if (area == 0) return 0;
  if (area < 0) { int sx = x1, sy = y1; x1 = x2; y1 = y2; x2 = sx; y2 = sy; }
  long w0 = (long)(x1 - px) * (y2 - py) - (long)(x2 - px) * (y1 - py);
  long w1 = (long)(x2 - px) * (y0 - py) - (long)(x0 - px) * (y2 - py);
  long w2 = (long)(x0 - px) * (y1 - py) - (long)(x1 - px) * (y0 - py);
  if (w0 < 0 || w1 < 0 || w2 < 0) return 0;
  if (w0 == 0 && (y2 > y1 || (y2 == y1 && x2 < x1))) return 0;
  if (w1 == 0 && (y0 > y2 || (y0 == y2 && x0 < x2))) return 0;
  if (w2 == 0 && (y1 > y0 || (y1 == y0 && x1 < x0))) return 0;
  return 1;
}

typedef struct { int x, y, u, v; } FS;

static FS g_fs[1 << 16];
static int g_nfs;

/* returns the sampled sheet texel per covered pixel; u==v==-1 => the
 * PoC's [0,sw)x[0,sh) window rejected the pixel                        */
static void fsq(int x0, int y0, int x1, int y1, int x2, int y2, int x3, int y3,
                int sw, int sh, int affine_fix)
{
  int minX = x0, maxX = x0, minY = y0, maxY = y0;
  int xs[4] = { x0, x1, x2, x3 }, ys[4] = { y0, y1, y2, y3 };
  for (int i = 1; i < 4; i++) {
    if (xs[i] < minX) minX = xs[i];
    if (xs[i] > maxX) maxX = xs[i];
    if (ys[i] < minY) minY = ys[i];
    if (ys[i] > maxY) maxY = ys[i];
  }
  if (maxX < 0 || minX >= 320 || maxY < 0 || minY >= 224) return;
  if (minX < 0) minX = 0;
  if (minY < 0) minY = 0;
  if (maxX >= 320) maxX = 319;
  if (maxY >= 224) maxY = 223;
  double ax1 = (double)x1 - x0, ay1 = (double)y1 - y0;
  double ax2 = (double)x2 - x0, ay2 = (double)y2 - y0;
  double det = ax1 * ay2 - ax2 * ay1;
  int axisAligned = (y1 == y0 && x2 == x0);
  double du_dx = 0.0, dv_dy = 0.0;
  if (axisAligned) {
    du_dx = (double)(sw - 0) / (double)(x1 - x0 + 0.0001);
    dv_dy = (double)(sh - 0) / (double)(y2 - y0 + 0.0001);
  } else if (fabs(det) < 1e-9) {
    return;
  }
  for (int py = minY; py <= maxY; py++) {
    for (int px = minX; px <= maxX; px++) {
      int inside = 0;
      for (int tsel = 0; tsel < 2 && !inside; tsel++) {
        const int ai = (tsel == 0) ? 0 : 2;
        const int ci = (tsel == 0) ? 2 : 3;
        inside = fx_tri_covers_px(px, py, xs[ai], ys[ai], xs[1], ys[1], xs[ci], ys[ci]);
      }
      if (!inside) continue;
      double rx = (double)px - x0, ry = (double)py - y0;
      int u, v;
      if (axisAligned) {
        u = (int)(rx * du_dx);
        v = (int)(ry * dv_dy);
      } else {
        double ua = (ay2 * rx - ax2 * ry) / det;
        double vb = (ax1 * ry - ay1 * rx) / det;
        if (affine_fix) {           /* the proposed W125-R1 mapping */
          u = (int)(ua * (sw - 1) + 0.5);
          v = (int)(vb * (sh - 1) + 0.5);
        } else {                    /* the shipped W117-J mapping */
          u = (int)(ua * sw + 0.5);
          v = (int)(vb * sh + 0.5);
        }
      }
      if (u < 0 || u >= sw || v < 0 || v >= sh) { u = v = -1; }
      FS *s = &g_fs[g_nfs++];
      s->x = px; s->y = py; s->u = u; s->v = v;
    }
  }
}

/* -------------------------------------------------------------------- */
/* (C) the PoC's raster_tri UV DDA + gouraud (native scale 1.0)          */
/* -------------------------------------------------------------------- */
typedef struct {
  int x, y, u, v;         /* u,v = -1 when the DDA is inactive            */
  int vr, vg, vb;
  int orr, og, ob;
} PS;

static PS g_ps[1 << 20];
static int g_nps;

/* mode: bit0 = W125-R3 fix (core chosen on the PACKET order, gpu_sw_
 * backend.cpp:410-447 cvtemp), bit1 = W125-R4 fix (the truncated color
 * DDA, gpu_sw_backend.cpp:300-307/:495-500)                          */
static void poc_raster_tri(int ax, int ay, int au, int av, const int ac[3], const int aoc[3],
                           int bx, int by, int bu, int bv, const int bc[3], const int boc[3],
                           int cx, int cy, int cu, int cv, const int cc[3], const int coc[3],
                           int mode)
{
  /* canonicalize like the PoC (swap V1/V2 on negative area) */
  int px[3] = { ax, bx, cx }, py[3] = { ay, by, cy };
  int pu[3] = { au, bu, cu }, pv[3] = { av, bv, cv };
  int pr[3][3], po[3][3];
  memcpy(pr[0], ac, sizeof(int) * 3); memcpy(pr[1], bc, sizeof(int) * 3); memcpy(pr[2], cc, sizeof(int) * 3);
  memcpy(po[0], aoc, sizeof(int) * 3); memcpy(po[1], boc, sizeof(int) * 3); memcpy(po[2], coc, sizeof(int) * 3);
  float area = (float)(px[1] - px[0]) * (float)(py[2] - py[0]) -
               (float)(px[2] - px[0]) * (float)(py[1] - py[0]);
  if (area == 0.0f) return;
  int swapped = 0;
  if (area < 0.0f) {
    swapped = 1;
    int t;
    t = px[1]; px[1] = px[2]; px[2] = t;
    t = py[1]; py[1] = py[2]; py[2] = t;
    t = pu[1]; pu[1] = pu[2]; pu[2] = t;
    t = pv[1]; pv[1] = pv[2]; pv[2] = t;
    int tc[3];
    memcpy(tc, pr[1], sizeof tc); memcpy(pr[1], pr[2], sizeof tc); memcpy(pr[2], tc, sizeof tc);
    memcpy(tc, po[1], sizeof tc); memcpy(po[1], po[2], sizeof tc); memcpy(po[2], tc, sizeof tc);
    area = -area;
  }
  float inv = 1.0f / area;

  /* the PoC's UV DDA block (sh1_raster.c:616-697) at engScale 1.0 */
  uint32_t ddaU0 = 0, ddaV0 = 0, ddaDudx = 0, ddaDudy = 0, ddaDvdx = 0, ddaDvdy = 0;
  int64_t ddaX0 = 0, ddaY0 = 0;
  int ddaValid = 0;
  uint32_t ddaCsx[6] = {0}, ddaCsy[6] = {0}, ddaC0[6] = {0};
  int ddaCValid = 0;
  int32_t ex[3], ey[3], iu[3], iv[3];
  for (int k = 0; k < 3; k++) {
    ex[k] = px[k]; ey[k] = py[k]; iu[k] = pu[k]; iv[k] = pv[k];
  }
  int32_t det = (ex[1]-ex[0])*(ey[2]-ey[1]) - (ex[2]-ex[1])*(ey[1]-ey[0]);
  if (det != 0) {
    int32_t det_ux = (ex[1]-ex[0])*(iu[2]-iu[1]) - (ex[2]-ex[1])*(iu[1]-iu[0]);
    int32_t det_uy = (iu[1]-iu[0])*(ey[2]-ey[1]) - (iu[2]-iu[1])*(ey[1]-ey[0]);
    int32_t det_vx = (ex[1]-ex[0])*(iv[2]-iv[1]) - (ex[2]-ex[1])*(iv[1]-iv[0]);
    int32_t det_vy = (iv[1]-iv[0])*(ey[2]-ey[1]) - (iv[2]-iv[1])*(ey[1]-ey[0]);
    ddaDudx = (uint32_t)(int32_t)((int64_t)det_uy * 4096 / det) << 12;
    ddaDudy = (uint32_t)(int32_t)((int64_t)det_ux * 4096 / det) << 12;
    ddaDvdx = (uint32_t)(int32_t)((int64_t)det_vy * 4096 / det) << 12;
    ddaDvdy = (uint32_t)(int32_t)((int64_t)det_vx * 4096 / det) << 12;
    int core;
    if (mode & 1) {
      /* W125-R3: the chain on the PACKET order (pre-canonicalization),
       * then the slot mapped back through the area<0 V1<->V2 swap  */
      int p1 = swapped ? ex[2] : ex[1], p2 = swapped ? ex[1] : ex[2];
      int k;
      if (p1 <= ex[0]) { k = (p2 <= p1) ? 2 : 1; }
      else if (p2 < ex[0]) k = 2;
      else k = 0;
      if (swapped) { if (k == 1) k = 2; else if (k == 2) k = 1; }
      core = k;
    } else {
      if (ex[1] <= ex[0]) {
        if (ex[2] <= ex[1]) core = 2;
        else                core = 1;
      } else if (ex[2] < ex[0]) core = 2;
      else                      core = 0;
    }
    ddaU0 = ((uint32_t)(uint8_t)iu[core] << 24) + (2048u << 12);
    ddaV0 = ((uint32_t)(uint8_t)iv[core] << 24) + (2048u << 12);
    ddaX0 = (int64_t)ex[core] * 4096;
    ddaY0 = (int64_t)ey[core] * 4096;
    ddaValid = 1;
    if (mode & 2) {
      /* W125-R4: the same truncated DDA on the six color planes */
      int chan[6][3];
      for (int c = 0; c < 3; c++) {
        chan[c][0] = pr[0][c]; chan[c][1] = pr[1][c]; chan[c][2] = pr[2][c];
        chan[3 + c][0] = po[0][c]; chan[3 + c][1] = po[1][c]; chan[3 + c][2] = po[2][c];
      }
      for (int c = 0; c < 6; c++) {
        int32_t ndx = (chan[c][1] - chan[c][0]) * (ey[2] - ey[1]) - (chan[c][2] - chan[c][1]) * (ey[1] - ey[0]);
        int32_t ndy = (ex[1] - ex[0]) * (chan[c][2] - chan[c][1]) - (ex[2] - ex[1]) * (chan[c][1] - chan[c][0]);
        ddaCsx[c] = (uint32_t)(int32_t)((int64_t)ndx * 4096 / det) << 12;
        ddaCsy[c] = (uint32_t)(int32_t)((int64_t)ndy * 4096 / det) << 12;
        ddaC0[c] = ((uint32_t)(uint8_t)chan[c][core] << 24) + (2048u << 12);
      }
      ddaCValid = 1;
    }
  }

  int minx = px[0], maxx = px[0], miny = py[0], maxy = py[0];
  for (int k = 1; k < 3; k++) {
    if (px[k] < minx) minx = px[k];
    if (px[k] > maxx) maxx = px[k];
    if (py[k] < miny) miny = py[k];
    if (py[k] > maxy) maxy = py[k];
  }
  if (minx < 0) minx = 0;
  if (miny < 0) miny = 0;
  if (maxx >= 320) maxx = 319;
  if (maxy >= 224) maxy = 223;
  if (minx > maxx || miny > maxy) return;

  for (int y = miny; y <= maxy; y++) {
    for (int x = minx; x <= maxx; x++) {
      float fx = (float)x, fy = (float)y;
      float w0 = ((px[1] - fx) * (py[2] - fy) - (px[2] - fx) * (py[1] - fy)) * inv;
      float w1 = ((px[2] - fx) * (py[0] - fy) - (px[0] - fx) * (py[2] - fy)) * inv;
      float w2 = ((px[0] - fx) * (py[1] - fy) - (px[1] - fx) * (py[0] - fy)) * inv;
      if (w0 < 0.0f || w1 < 0.0f || w2 < 0.0f) continue;
      if (w0 == 0.0f && (py[2] > py[1] || (py[2] == py[1] && px[2] < px[1]))) continue;
      if (w1 == 0.0f && (py[0] > py[2] || (py[0] == py[2] && px[0] < px[2]))) continue;
      if (w2 == 0.0f && (py[1] > py[0] || (py[1] == py[0] && px[1] < px[0]))) continue;
      PS *s = &g_ps[g_nps++];
      s->x = x; s->y = y;
      int64_t dxq = (int64_t)(x * 4096) - ddaX0;
      int64_t dyq = (int64_t)(y * 4096) - ddaY0;
      if (ddaValid) {
        int64_t usum = (int64_t)ddaU0
                     + (((int64_t)(int32_t)ddaDudx * dxq) >> 12)
                     + (((int64_t)(int32_t)ddaDudy * dyq) >> 12);
        int64_t vsum = (int64_t)ddaV0
                     + (((int64_t)(int32_t)ddaDvdx * dxq) >> 12)
                     + (((int64_t)(int32_t)ddaDvdy * dyq) >> 12);
        s->u = (int)((uint32_t)usum >> 24) & 0xFF;
        s->v = (int)((uint32_t)vsum >> 24) & 0xFF;
      } else { s->u = s->v = -1; }
      float gw0 = ((px[1] - fx) * (py[2] - fy) - (px[2] - fx) * (py[1] - fy)) * inv;
      float gw1 = ((px[2] - fx) * (py[0] - fy) - (px[0] - fx) * (py[2] - fy)) * inv;
      float gw2 = 1.0f - gw0 - gw1;
      if (ddaCValid) {
        int cout[6];
        for (int c = 0; c < 6; c++) {
          int64_t csum = (int64_t)ddaC0[c]
                       + (((int64_t)(int32_t)ddaCsx[c] * dxq) >> 12)
                       + (((int64_t)(int32_t)ddaCsy[c] * dyq) >> 12);
          cout[c] = (int)((uint32_t)csum >> 24) & 0xFF;
        }
        s->vr = cout[0]; s->vg = cout[1]; s->vb = cout[2];
        s->orr = cout[3]; s->og = cout[4]; s->ob = cout[5];
      } else {
        s->vr = (int)(gw0 * pr[0][0] + gw1 * pr[1][0] + gw2 * pr[2][0] + 0.5f);
        s->vg = (int)(gw0 * pr[0][1] + gw1 * pr[1][1] + gw2 * pr[2][1] + 0.5f);
        s->vb = (int)(gw0 * pr[0][2] + gw1 * pr[1][2] + gw2 * pr[2][2] + 0.5f);
        s->orr = (int)(gw0 * po[0][0] + gw1 * po[1][0] + gw2 * po[2][0] + 0.5f);
        s->og = (int)(gw0 * po[0][1] + gw1 * po[1][1] + gw2 * po[2][1] + 0.5f);
        s->ob = (int)(gw0 * po[0][2] + gw1 * po[1][2] + gw2 * po[2][2] + 0.5f);
      }
    }
  }
}

/* -------------------------------------------------------------------- */
static void resetSamples(void) { g_nsamples = 0; }
static const SSample *findSample(int x, int y)
{
  for (int i = 0; i < g_nsamples; i++)
    if (g_samples[i].x == x && g_samples[i].y == y) return &g_samples[i];
  return NULL;
}

/* ==================================================================== */
/* FINDING 1 — the rotated streak kite's affine UV span                  */
/* ==================================================================== */
static void finding1(void)
{
  printf("=== FINDING 1: rotated streak kite, affine UV span ===\n");
  /* streak corners (decomp lens_flare.c:304-309 pos[]) at rotation 0deg
   * (cos=4096, sin=0 -> identity), light at engine (0,0) -> screen
   * (160,112); FX_TO_PX/FX_TO_PY at scale 1 == the GPU screen lattice.  */
  int posx[4] = { -4, 43, 43, 90 }, posy[4] = { 0, -47, 47, 0 };
  int X[4], Y[4];
  for (int k = 0; k < 4; k++) { X[k] = 160 + posx[k]; Y[k] = 112 + posy[k]; }
  printf("corners: V0(%d,%d) V1(%d,%d) V2(%d,%d) V3(%d,%d)\n",
         X[0], Y[0], X[1], Y[1], X[2], Y[2], X[3], Y[3]);

  /* GPU: tpage 44, window u[32,63] v[64,95] (setUV4 lens_flare.c:424) */
  SVtx q[4] = {
    { X[0], Y[0], 32, 64, 0,0,0 }, { X[1], Y[1], 63, 64, 0,0,0 },
    { X[2], Y[2], 32, 95, 0,0,0 }, { X[3], Y[3], 63, 95, 0,0,0 },
  };
  resetSamples();
  DrawPolygon(q);
  printf("GPU samples: %d px\n", g_nsamples);

  for (int fix = 0; fix < 2; fix++) {
    g_nfs = 0;
    fsq(X[0], Y[0], X[1], Y[1], X[2], Y[2], X[3], Y[3], 32, 32, fix);
    int both = 0, uvDiff = 0, pocReject = 0, idxDiff = 0, pocRejectVisible = 0;
    int shown = 0;
    for (int i = 0; i < g_nsamples; i++) {
      const SSample *g = &g_samples[i];
      const FS *f = NULL;
      for (int j = 0; j < g_nfs; j++)
        if (g_fs[j].x == g->x && g_fs[j].y == g->y) { f = &g_fs[j]; break; }
      if (!f) continue;
      both++;
      int gu = g->u - 32, gv = g->v - 64;   /* sheet-relative GPU texel  */
      if (f->u < 0) {
        pocReject++;
        /* the GPU paints this pixel; the PoC's window reject drops it.
         * visible iff the GPU's texel is not the transparent 0 index  */
        if (kFlareStreak[gv][gu] != 0) pocRejectVisible++;
        continue;
      }
      if (f->u != gu || f->v != gv) {
        uvDiff++;
        /* the VISIBLE delta: the CLUT index the sheet holds at each texel
         * (kFlareStreak[v][u] == BG_ETC.TIM texel (32+u, 64+v))          */
        if (kFlareStreak[f->v][f->u] != kFlareStreak[gv][gu]) idxDiff++;
        if (shown < 12) {
          printf("  %s px(%3d,%3d) GPU texel(%2d,%2d)  PoC texel(%2d,%2d)%s\n",
                 fix ? "FIXED " : "SHIPPED", g->x, g->y, gu, gv, f->u, f->v,
                 (f->u != gu) ? "  <-- U" : "  <-- V");
          shown++;
        }
      }
    }
    printf("%s: covered-by-both %d, texel coord differs %d, "
           "CLUT index (visible color) differs %d, PoC window-rejected %d (%d visible)\n",
           fix ? "affine fix u=(sw-1)*a+0.5" : "shipped u=sw*a+0.5",
           both, uvDiff, idxDiff, pocReject, pocRejectVisible);
  }
  printf("\n");
}

/* ==================================================================== */
/* FINDING 2 — the 22-px axis-aligned core quad (the A2c control)        */
/* ==================================================================== */
static void finding2(void)
{
  printf("=== FINDING 2: 22-px axis-aligned core quad (A2c control variant) ===\n");
  int half = 11, cx = 160, cy = 112;
  int X[4] = { cx - half, cx + half, cx - half, cx + half };
  int Y[4] = { cy - half, cy - half, cy + half, cy + half };
  SVtx q[4] = {
    { X[0], Y[0], 0, 0, 0,0,0 }, { X[1], Y[1], 63, 0, 0,0,0 },
    { X[2], Y[2], 0, 63, 0,0,0 }, { X[3], Y[3], 63, 63, 0,0,0 },
  };
  resetSamples();
  DrawPolygon(q);
  printf("quad %dx%d px, UV window 0..63 (lens_flare.c:336)\n", 2*half, 2*half);
  printf("GPU row-by-row u (y=%d..%d):\n", Y[0], Y[0]+3);
  for (int y = Y[0]; y <= Y[0] + 3; y++) {
    printf("  y=%3d: ", y);
    for (int x = X[0]; x <= X[1]; x++) {
      const SSample *s = findSample(x, y);
      printf("%2d ", s ? s->u : -1);
    }
    printf("\n");
  }
  g_nfs = 0;
  fsq(X[0], Y[0], X[1], Y[1], X[2], Y[2], X[3], Y[3], 64, 64, 0);
  printf("PoC axis-aligned path (shipped, u=(int)(rx*64/(w+1e-4))):\n");
  for (int y = Y[0]; y <= Y[0] + 3; y++) {
    printf("  y=%3d: ", y);
    for (int x = X[0]; x <= X[1]; x++) {
      const FS *f = NULL;
      for (int j = 0; j < g_nfs; j++)
        if (g_fs[j].x == x && g_fs[j].y == y) { f = &g_fs[j]; break; }
      printf("%2d ", f ? f->u : -1);
    }
    printf("\n");
  }
  int diff = 0, both = 0;
  for (int i = 0; i < g_nsamples; i++) {
    const SSample *s = &g_samples[i];
    const FS *f = NULL;
    for (int j = 0; j < g_nfs; j++)
      if (g_fs[j].x == s->x && g_fs[j].y == s->y) { f = &g_fs[j]; break; }
    if (!f) continue;
    both++;
    if (f->u != s->u || f->v != s->v) diff++;
  }
  printf("texel coord differs on %d of %d doubly-covered px\n\n", diff, both);
}

/* ==================================================================== */
/* FINDING 3 — the core-vertex tie-break (x-tie, negative area)          */
/* ==================================================================== */
static void finding3_one(int H, int uA, int uB, int uC, const char *tag, int mode)
{
  /* A(5,0) B(5,H) C(10,H/2): x-tie A/B, area<0 -> the GPU anchors at B
   * (packet-order tie-break, slot 1), the PoC (post-canonicalization
   * order) at A.                                                         */
  int ax = 5, ay = 0, bx = 5, by = H, cx = 10, cy = H / 2;
  SVtx t[3] = {
    { ax, ay, (uint8_t)uA, 0, 0,0,0 }, { bx, by, (uint8_t)uB, 0, 0,0,0 },
    { cx, cy, (uint8_t)uC, 0, 0,0,0 },
  };
  resetSamples();
  DrawTriangle(&t[0], &t[1], &t[2]);
  int c0[3] = {0,0,0}, c1[3] = {0,0,0}, c2[3] = {0,0,0};
  g_nps = 0;
  poc_raster_tri(ax, ay, uA, 0, c0, c0, bx, by, uB, 0, c1, c1, cx, cy, uC, 0, c2, c2, mode);
  int both = 0, diff = 0, shown = 0;
  for (int i = 0; i < g_nsamples; i++) {
    const SSample *s = &g_samples[i];
    const PS *p = NULL;
    for (int j = 0; j < g_nps; j++)
      if (g_ps[j].x == s->x && g_ps[j].y == s->y) { p = &g_ps[j]; break; }
    if (!p) continue;
    both++;
    if (p->u != s->u || p->v != s->v) {
      diff++;
      if (shown < 6) {
        printf("  px(%3d,%3d) GPU u=%3d  PoC u=%3d\n", s->x, s->y, s->u, p->u);
        shown++;
      }
    }
  }
  printf("%s%s H=%3d uv=(%d,%d,%d): both-covered %4d, texel differs %4d\n",
         (mode & 1) ? "R3-FIXED " : "shipped  ", tag, H, uA, uB, uC, both, diff);
}

static void finding3(void)
{
  printf("=== FINDING 3: core-vertex x-tie, negative area ===\n");
  finding3_one(10, 0, 40, 20, "tie A/B", 0);
  finding3_one(400, 0, 40, 20, "tie A/B", 0);
  finding3_one(400, 0, 200, 100, "tie A/B", 0);
  finding3_one(400, 0, 255, 128, "tie A/B", 0);
  finding3_one(400, 0, 40, 20, "tie A/B", 1);
  finding3_one(400, 0, 200, 100, "tie A/B", 1);
  finding3_one(400, 0, 255, 128, "tie A/B", 1);
  /* the mirror tie: A.x == C.x < B.x, area<0 -> GPU slot 0 (A), PoC slot 1
   * (C) after the canonicalization swap                            */
  for (int mode = 0; mode < 2; mode++) {
    /* A.x == C.x < B.x with area<0: the GPU chain (packet order) picks
     * slot 0 (A), the PoC's post-swap chain slot 1 (C).                    */
    int ax = 5, ay = 400, bx = 400, by = 200, cx = 5, cy = 0;
    SVtx t[3] = {
      { ax, ay, 0, 0, 0,0,0 }, { bx, by, 40, 0, 0,0,0 }, { cx, cy, 200, 0, 0,0,0 },
    };
    resetSamples();
    DrawTriangle(&t[0], &t[1], &t[2]);
    int c0[3] = {0,0,0};
    g_nps = 0;
    poc_raster_tri(ax, ay, 0, 0, c0, c0, bx, by, 40, 0, c0, c0, cx, cy, 200, 0, c0, c0, mode);
    int both = 0, diff = 0;
    for (int i = 0; i < g_nsamples; i++) {
      const SSample *s = &g_samples[i];
      for (int j = 0; j < g_nps; j++)
        if (g_ps[j].x == s->x && g_ps[j].y == s->y) {
          both++;
          if (g_ps[j].u != s->u) diff++;
          break;
        }
    }
    printf("%s tie A/C (A(5,400) B(400,200) C(5,0)): both-covered %d, u differs %d\n",
           (mode & 1) ? "R3-FIXED" : "shipped ", both, diff);
  }
  printf("\n");
}

/* ==================================================================== */
/* FINDING 4 — the gouraud color plane                                   */
/* ==================================================================== */
static void finding4(void)
{
  printf("=== FINDING 4: gouraud color plane vs the truncated color DDA ===\n");
  int ax = 20, ay = 20, bx = 300, by = 40, cx = 60, cy = 210;
  int c0[3] = { 0, 0, 0 }, c1[3] = { 255, 200, 90 }, c2[3] = { 100, 255, 7 };
  int o0[3] = { 0, 0, 0 }, o1[3] = { 0, 0, 0 }, o2[3] = { 0, 0, 0 };
  SVtx t[3] = {
    { ax, ay, 0, 0, (uint8_t)c0[0], (uint8_t)c0[1], (uint8_t)c0[2] },
    { bx, by, 0, 0, (uint8_t)c1[0], (uint8_t)c1[1], (uint8_t)c1[2] },
    { cx, cy, 0, 0, (uint8_t)c2[0], (uint8_t)c2[1], (uint8_t)c2[2] },
  };
  resetSamples();
  DrawTriangle(&t[0], &t[1], &t[2]);
  for (int mode = 0; mode < 3; mode++) {
  g_nps = 0;
  poc_raster_tri(ax, ay, 0, 0, c0, o0, bx, by, 0, 0, c1, o1, cx, cy, 0, 0, c2, o2, mode);
  int both = 0, dr = 0, dg = 0, db = 0, shown = 0;
  int maxdr = 0, maxdg = 0, maxdb = 0;
  int f5diff = 0;
  static const int DM[4][4] = { {-4,0,-3,1},{2,-2,3,-1},{-3,1,-4,0},{3,-1,2,-2} };
  for (int i = 0; i < g_nsamples; i++) {
    const SSample *s = &g_samples[i];
    const PS *p = NULL;
    for (int j = 0; j < g_nps; j++)
      if (g_ps[j].x == s->x && g_ps[j].y == s->y) { p = &g_ps[j]; break; }
    if (!p) continue;
    both++;
    int d0 = p->vr - s->r, d1 = p->vg - s->g, d2 = p->vb - s->b;
    if (d0) { dr++; if (abs(d0) > maxdr) maxdr = abs(d0); }
    if (d1) { dg++; if (abs(d1) > maxdg) maxdg = abs(d1); }
    if (d2) { db++; if (abs(d2) > maxdb) maxdb = abs(d2); }
    /* the final 5-bit modulated texel: clamp5((texel5 * color8 >> 4) + D) */
    for (int ch = 0; ch < 3; ch++) {
      int poc = (ch == 0) ? p->vr : (ch == 1) ? p->vg : p->vb;
      int gpu = (ch == 0) ? s->r : (ch == 1) ? s->g : s->b;
      int tex5 = 16;   /* a mid-gray texel */
      int D = DM[s->y & 3][s->x & 3];
      int qp = tex5 * poc, qg = tex5 * gpu;
      int lp = ((qp >> 4) + D) >> 3, lg = ((qg >> 4) + D) >> 3;
      if (lp < 0) lp = 0;
      if (lp > 31) lp = 31;
      if (lg < 0) lg = 0;
      if (lg > 31) lg = 31;
      if (lp != lg) f5diff++;
    }
    if ((d0 || d1 || d2) && shown < 10) {
      printf("  px(%3d,%3d) GPU rgb=(%3d,%3d,%3d)  PoC rgb=(%3d,%3d,%3d)\n",
             s->x, s->y, s->r, s->g, s->b, p->vr, p->vg, p->vb);
      shown++;
    }
  }
  printf("%s: both-covered %d px: r differs %d (max |d| %d), g differs %d (max %d), "
         "b differs %d (max %d); final 5-bit modulated channel differs on %d channel-samples\n",
         (mode & 2) ? "R4-FIXED (color DDA)" : (mode & 1) ? "R3-only             " : "shipped            ",
         both, dr, maxdr, dg, maxdg, db, maxdb, f5diff);
  }
  printf("\n");
}

int main(void)
{
  g_area_left = 0; g_area_right = 319; g_area_top = 0; g_area_bottom = 223;
  finding1();
  finding2();
  finding3();
  finding4();
  return 0;
}
