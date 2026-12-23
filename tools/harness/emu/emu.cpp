/* emu.cpp — runs Silent Hill's ORIGINAL code (BODYPROG.BIN + a map overlay, NTSC-U 1.1) and prints what a cutscene does per tick.
 *
 * CPU: a plain R3000A interpreter. GTE: swanstation's src/core/gte.cpp, unchanged. The PSY-Q part of the main executable is
 * linked from the decomp's objects (link_main.py). The host answers for hardware only: vertical blanks, CD files, GPU
 * uploads, SPU, pads, memory cards. Files load on the next queue update; a tick is two vertical blanks (30 fps). */
#include "gte.h"
#include "cpu_core.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdarg>
#include <csignal>
#include <unistd.h>
#include <string>
#include <vector>
#include <map>
#include <functional>
#include <unordered_map>
#include <algorithm>
using namespace std; typedef uint32_t u32; typedef int32_t s32; typedef uint16_t u16; typedef int16_t s16; typedef uint8_t u8; typedef int8_t s8; typedef int64_t s64; typedef uint64_t u64;
CPU::State CPU::g_state; Settings g_settings; HostInterface* g_host_interface;
static u8 ram[0x200000], spad[0x400], io[0x3000], spuram[0x80000]; static u16 vram[512][1024];
static u32 r[32], hi, lo, pc, npc; static u64 icount; static string g_rip, g_out;
static map<string, u32> sym; static map<u32, string> nam;
static string where(u32 a) { auto i = nam.upper_bound(a); if (i == nam.begin()) return "?"; --i; char b[200]; snprintf(b, 200, "%s+0x%X", i->second.c_str(), a - i->first); return b; }
static void die(const char* m, u32 a) { fflush(stdout); fprintf(stderr, "EMU: %s %08X at pc %08X %s ra %08X %s\n", m, a, pc, where(pc).c_str(), r[31], where(r[31]).c_str()); exit(9); }
static void segv(int) { fflush(stdout); fprintf(stderr, "EMU: host fault at pc %08X %s ra %08X %s sp %08X a0 %08X a1 %08X a2 %08X\n", pc, where(pc).c_str(), r[31], where(r[31]).c_str(), r[29], r[4], r[5], r[6]); _exit(9); }
/* ---- memory ---- */
static map<u32, int> s_iolog; static u32 iord(u32 a, int n); static void iowr(u32 a, u32 v, int n);
static inline u8* mem(u32 a) { u32 p = a & 0x1FFFFFFF; if (p < 0x800000) return ram + (p & 0x1FFFFF); if (p - 0x1F800000u < 0x400) return spad + (p - 0x1F800000u); return 0; }
static inline u32 rd32(u32 a) { u8* m = mem(a); if (!m) return iord(a, 4); return *(u32*)m; }
static inline u32 rd16(u32 a) { u8* m = mem(a); if (!m) return iord(a, 2); return *(u16*)m; }
static inline u32 rd8(u32 a) { u8* m = mem(a); if (!m) return iord(a, 1); return *m; }
static inline void wr32(u32 a, u32 v) { u8* m = mem(a); if (!m) { iowr(a, v, 4); return; } *(u32*)m = v; }
static inline void wr16(u32 a, u32 v) { u8* m = mem(a); if (!m) { iowr(a, v, 2); return; } *(u16*)m = v; }
static inline void wr8(u32 a, u32 v) { u8* m = mem(a); if (!m) { iowr(a, v, 1); return; } *m = v; }
static u32 g_vb;
static u32 iord(u32 a, int n) { u32 p = a & 0x1FFFFFFF; if (p - 0x1F801000u >= sizeof io) die("read", a);
    if (p == 0x1F801DAE) return *(u16*)&io[0xDAA] & 0x3F; if (p == 0x1F801814) return 0x1C000000 | (g_vb & 1) << 31; if (p == 0x1F801070) return 1; if (p == 0x1F801810) return 0;
    u32 v = 0; memcpy(&v, &io[p - 0x1F801000], n); if ((p & ~3u) == 0x1F801088 || (p & 0xF) == 8 && p >= 0x1F801080 && p < 0x1F8010F0) v &= ~0x01000000; return v; }
static vector<pair<u32, u32>> g_spuw;
static void iowr(u32 a, u32 v, int n) { u32 p = a & 0x1FFFFFFF; if (p - 0x1F801000u >= sizeof io) die("write", a); memcpy(&io[p - 0x1F801000], &v, n); if (p >= 0x1F801C00 && p < 0x1F801E00) g_spuw.push_back({ p, v & 0xFFFF }); }
/* ---- CPU ---- */
typedef void (*Hle)(); static unordered_map<u32, Hle> hle; static vector<u8> hmap(0x200000 / 4);
#define HALT 0xBFC0DEA0u
static void run(u32 stop);
static u32 call(u32 f, u32 a = 0, u32 b = 0, u32 c = 0, u32 d = 0) { u32 s[32], h = hi, l = lo, p = pc, q = npc; memcpy(s, r, sizeof s); r[4] = a; r[5] = b; r[6] = c; r[7] = d; r[29] = (r[29] - 128) & ~7u; r[31] = HALT; pc = f; npc = f + 4; run(HALT); u32 v = r[2]; memcpy(r, s, sizeof s); hi = h; lo = l; pc = p; npc = q; return v; }
static u32 S(const char* n) { auto i = sym.find(n); if (i == sym.end()) { u32 a; if (sscanf(n, "%*[a-zA-Z]_%x", &a) == 1 && a >= 0x80000000u) return sym[n] = a; fprintf(stderr, "no symbol %s\n", n); exit(9); } return i->second; }
static u32 calln(const char* n, u32 a = 0, u32 b = 0, u32 c = 0, u32 d = 0) { return call(S(n), a, b, c, d); }
static void bios(u32 t); static u32 cop2r(u32 i) { return GTE::ReadRegister(i); }
static struct { bool on; } g_tr; static unordered_map<u32, string> trc; static int g_tick = -1;
static void run(u32 stop) {
    while (pc != stop) {
        u32 p = pc & 0x1FFFFFFF;
        if (p < 0x200) { bios(p); pc = r[31]; npc = pc + 4; continue; }
        if (p >= 0x200000 || pc & 3) die("jump to", pc);
        if (hmap[p >> 2]) { if (hmap[p >> 2] & 2) { printf("  [%d] %s(%d,%d,%d,%d) from %s\n", g_tick, trc[p].c_str(), r[4], r[5], r[6], r[7], where(r[31]).c_str()); }
            if (hmap[p >> 2] & 1) { Hle f = hle[p]; u32 ra = r[31]; f(); if ((pc & 0x1FFFFFFF) == p) { pc = ra; npc = pc + 4; } continue; } }
        u32 w = *(u32*)(ram + p), here = pc; icount++; pc = npc; npc += 4;
        u32 rs = w >> 21 & 31, rt = w >> 16 & 31, rd = w >> 11 & 31, sh = w >> 6 & 31; s32 im = (s16)w; u32 ui = w & 0xFFFF, a;
        switch (w >> 26) {
        case 0: switch (w & 63) {
            case 0: r[rd] = r[rt] << sh; break; case 2: r[rd] = r[rt] >> sh; break; case 3: r[rd] = (s32)r[rt] >> sh; break;
            case 4: r[rd] = r[rt] << (r[rs] & 31); break; case 6: r[rd] = r[rt] >> (r[rs] & 31); break; case 7: r[rd] = (s32)r[rt] >> (r[rs] & 31); break;
            case 8: npc = r[rs]; break; case 9: a = r[rs]; r[rd] = here + 8; npc = a; break;
            case 12: break; case 13: fprintf(stderr, "BREAK %X at %08X %s\n", w >> 6, here, where(here).c_str()); break;
            case 16: r[rd] = hi; break; case 17: hi = r[rs]; break; case 18: r[rd] = lo; break; case 19: lo = r[rs]; break;
            case 24: { s64 v = (s64)(s32)r[rs] * (s32)r[rt]; lo = v; hi = v >> 32; break; } case 25: { u64 v = (u64)r[rs] * r[rt]; lo = v; hi = v >> 32; break; }
            case 26: { s32 n = r[rs], d = r[rt]; if (!d) { hi = n; lo = n >= 0 ? -1 : 1; } else if ((u32)n == 0x80000000u && d == -1) { hi = 0; lo = 0x80000000u; } else { hi = n % d; lo = n / d; } break; }
            case 27: if (!r[rt]) { hi = r[rs]; lo = -1; } else { u32 n = r[rs], d = r[rt]; hi = n % d; lo = n / d; } break;
            case 32: case 33: r[rd] = r[rs] + r[rt]; break; case 34: case 35: r[rd] = r[rs] - r[rt]; break; case 36: r[rd] = r[rs] & r[rt]; break; case 37: r[rd] = r[rs] | r[rt]; break; case 38: r[rd] = r[rs] ^ r[rt]; break; case 39: r[rd] = ~(r[rs] | r[rt]); break;
            case 42: r[rd] = (s32)r[rs] < (s32)r[rt]; break; case 43: r[rd] = r[rs] < r[rt]; break; default: die("op", w); } break;
        case 1: { bool t = rt & 1 ? (s32)r[rs] >= 0 : (s32)r[rs] < 0; if (rt & 16) r[31] = here + 8; if (t) npc = here + 4 + im * 4; break; }
        case 2: npc = (here & 0xF0000000) | (w & 0x3FFFFFF) << 2; break; case 3: r[31] = here + 8; npc = (here & 0xF0000000) | (w & 0x3FFFFFF) << 2; break;
        case 4: if (r[rs] == r[rt]) npc = here + 4 + im * 4; break; case 5: if (r[rs] != r[rt]) npc = here + 4 + im * 4; break; case 6: if ((s32)r[rs] <= 0) npc = here + 4 + im * 4; break; case 7: if ((s32)r[rs] > 0) npc = here + 4 + im * 4; break;
        case 8: case 9: r[rt] = r[rs] + im; break; case 10: r[rt] = (s32)r[rs] < im; break; case 11: r[rt] = r[rs] < (u32)im; break; case 12: r[rt] = r[rs] & ui; break; case 13: r[rt] = r[rs] | ui; break; case 14: r[rt] = r[rs] ^ ui; break; case 15: r[rt] = ui << 16; break;
        case 16: if (rs == 0) r[rt] = 0; break;
        case 18: if (rs & 16) GTE::ExecuteInstruction(w); else if (rs == 0) r[rt] = cop2r(rd); else if (rs == 2) r[rt] = cop2r(rd + 32); else if (rs == 4) GTE::WriteRegister(rd, r[rt]); else if (rs == 6) GTE::WriteRegister(rd + 32, r[rt]); break;
        case 32: r[rt] = (s8)rd8(r[rs] + im); break; case 33: r[rt] = (s16)rd16(r[rs] + im); break; case 35: a = r[rs] + im; if (a & 3) die("lw", a); r[rt] = rd32(a); break; case 36: r[rt] = rd8(r[rs] + im); break; case 37: r[rt] = rd16(r[rs] + im); break;
        case 34: a = r[rs] + im; { u32 v = rd32(a & ~3u); int k = a & 3; r[rt] = (r[rt] & (k == 3 ? 0 : 0x00FFFFFFu >> k * 8)) | v << (24 - k * 8); } break;
        case 38: a = r[rs] + im; { u32 v = rd32(a & ~3u); int k = a & 3; r[rt] = (r[rt] & (k == 0 ? 0 : 0xFFFFFF00u << (24 - k * 8))) | v >> k * 8; } break;
        case 40: wr8(r[rs] + im, r[rt]); break; case 41: wr16(r[rs] + im, r[rt]); break; case 43: a = r[rs] + im; if (a & 3) die("sw", a); wr32(a, r[rt]); break;
        case 42: a = r[rs] + im; { u32 v = rd32(a & ~3u); int k = a & 3; wr32(a & ~3u, (v & (k == 3 ? 0 : 0xFFFFFF00u << k * 8)) | r[rt] >> (24 - k * 8)); } break;
        case 46: a = r[rs] + im; { u32 v = rd32(a & ~3u); int k = a & 3; wr32(a & ~3u, (v & (k == 0 ? 0 : 0x00FFFFFFu >> (24 - k * 8))) | r[rt] << k * 8); } break;
        case 50: GTE::WriteRegister(rt, rd32(r[rs] + im)); break; case 58: wr32(r[rs] + im, cop2r(rt)); break;
        default: die("op", w); }
        r[0] = 0; } }
#define A0 r[4]
#define A1 r[5]
#define A2 r[6]
#define A3 r[7]
#define V0 r[2]
#define H(n, ...) { auto i = sym.find(n); if (i == sym.end()) fprintf(stderr, "HLE: no %s\n", n); else { u32 p = i->second & 0x1FFFFFFF; hle[p] = [] { __VA_ARGS__; }; hmap[p >> 2] |= 1; } }
static string cstr(u32 a) { return string((char*)mem(a)); }
static void bios(u32 t) { u32 f = r[9] & 255; if (t == 0xA0) switch (f) {
    case 0x15: strcat((char*)mem(A0), (char*)mem(A1)); V0 = A0; return; case 0x17: V0 = strcmp((char*)mem(A0), (char*)mem(A1)); return; case 0x19: strcpy((char*)mem(A0), (char*)mem(A1)); V0 = A0; return; case 0x1A: strncpy((char*)mem(A0), (char*)mem(A1), A2); V0 = A0; return; case 0x18: V0 = strncmp((char*)mem(A0), (char*)mem(A1), A2); return; case 0x1B: V0 = strlen((char*)mem(A0)); return;
    case 0x28: memset(mem(A0), 0, A1); V0 = A0; return; case 0x2A: memcpy(mem(A0), mem(A1), A2); V0 = A0; return; case 0x2B: memset(mem(A0), A1, A2); V0 = A0; return; case 0x3F: fprintf(stderr, "printf: %s", cstr(A0).c_str()); V0 = 0; return; case 0x44: return; case 0x70: case 0x71: case 0x72: V0 = 0; return; }
    V0 = 0; static map<u32, int> seen; if (!seen[t << 8 | f]++) fprintf(stderr, "BIOS %X:%02X from %s\n", t, f, where(r[31]).c_str()); }
/* ---- files ---- */
struct FileRow { string path; u32 lba, blocks; }; static vector<FileRow> files; static map<u32, int> bylba;
static vector<u8> slurp(const string& p) { vector<u8> v; FILE* f = fopen(p.c_str(), "rb"); if (!f) return v; fseek(f, 0, 2); v.resize(ftell(f)); rewind(f); fread(v.data(), 1, v.size(), f); fclose(f); return v; }
static int g_evn; static string g_ev; static void ev(const char* f, ...) { char b[400]; va_list a; va_start(a, f); vsnprintf(b, 400, f, a); va_end(a); g_ev += b; }
static void loadfile(int i, u32 dst) { vector<u8> d = slurp(g_rip + "/" + files[i].path); if (d.empty()) { fprintf(stderr, "EMU: missing file %s\n", files[i].path.c_str()); ev(" MISSING(%s)", files[i].path.c_str()); return; } u8* m = mem(dst); if (!m || m + d.size() > ram + sizeof ram) die("load to", dst); memcpy(m, d.data(), d.size()); }
struct Q { int file, op, post; u32 dst; u16 tpage, uv, cx, cy; int slot, chara; u32 bones; }; static vector<Q> q; static int q_done, q_seq; static map<u32, string> g_vramsrc;
static void loadimg(int x, int y, int w, int h, u32 src) { for (int j = 0; j < h; j++) for (int i = 0; i < w; i++) vram[(y + j) & 511][(x + i) & 1023] = rd16(src + 2 * (j * w + i)); }
static void posttim(const Q& e) { u32 p = e.dst + 4, fl = rd32(p); p += 4; u32 cl = 0, clx = 0, cly = 0, clw = 0, clh = 0; if (fl & 8) { clx = rd16(p + 4); cly = rd16(p + 6); clw = rd16(p + 8); clh = rd16(p + 10); cl = p + 12; p += rd32(p); }
    int x = rd16(p + 4), y = rd16(p + 6), w = rd16(p + 8), h = rd16(p + 10); u8 tp = e.tpage >> 8, u = e.uv & 255, v = e.uv >> 8; if (u != 0xFF) { x = u + ((tp & 15) << 6); y = v + ((tp << 4) & 0x100); }
    loadimg(x, y, w, h, p + 12); if (cl) { if (e.cx != 0xFFFF) { clx = e.cx; cly = e.cy; } loadimg(clx, cly, clw, clh, cl); } }
static void qupd() { while (q_done < (int)q.size()) { Q e = q[q_done]; if (e.op == 1) { loadfile(e.file, e.dst); if (e.post == 1) posttim(e); if (e.post == 2) calln("Fs_CharaAnimDataUpdate", e.slot, e.chara, e.dst, e.bones); } q_done++; } }
static int enq(int file, int op, int post, u32 dst) { Q e = {}; e.file = file; e.op = op; e.post = post; e.dst = dst; q.push_back(e); if (op == 1) ev(" file(%s)", files[file].path.c_str()); return q.size() - 1; }
/* ---- the tick ---- */
struct Quit {}; static function<void()> on_tick; static void vblank() { g_vb++; if (sym.count("Screen_VSyncCallback")) calln("Screen_VSyncCallback"); }
static u32 g_loc; static vector<pair<string, u32>> g_xa;
static u32 bcd(u32 b) { return (b >> 4) * 10 + (b & 15); }
static void rdsect(u32 lba, u32 n, u32 dst) { auto i = bylba.upper_bound(lba); if (i == bylba.begin()) return; --i; const FileRow& f = files[i->second]; vector<u8> d = slurp(g_rip + "/" + f.path); u32 off = (lba - f.lba) * 2048; ev(" cdread(%s+%u,%u)", f.path.c_str(), off, n); for (u32 k = 0; k < n * 2048 && off + k < d.size(); k++) wr8(dst + k, d[off + k]); }
static void cdctl() { u32 c = A0; if (c == 2 && A1) g_loc = (bcd(rd8(A1)) * 60 + bcd(rd8(A1 + 1))) * 75 + bcd(rd8(A1 + 2)) - 150; if (c == 0x1B) ev(" XA(%u)", g_loc); if (c == 9) ev(" CdPause"); if (c == 13 && A1) ev(" filter(%u,%u)", rd8(A1), rd8(A1 + 1)); if (A2) { wr8(A2, 0); } V0 = 1; }
static void drawot(u32 a);
static const char* EXT[] = { ".TIM", ".VAB", ".BIN", ".DMS", ".ANM", ".PLM", ".IPD", ".ILM", ".TMD", ".DAT", ".KDT", ".CMP" };
static string base(int i) { const string& p = files[i].path; return p.substr(p.rfind('/') + 1); }
static int ftype(int i) { string b = base(i); size_t d = b.rfind('.'); if (d != string::npos) for (int k = 0; k < 12; k++) if (b.substr(d) == EXT[k]) return k; return -1; }
static string stem(string b) { size_t d = b.find('.'); return d == string::npos ? b : b.substr(0, d); }
static u32 enc(const string& n, int o) { u32 v = 0; for (int i = 0; i < 4 && o + i < (int)n.size(); i++) v |= (u32)(n[o + i] - 32) << 6 * i; return v; }
static void install() {
    H("Fs_GetFileName", strcpy((char*)mem(A0), base(A1).c_str())) H("Fs_GetFileInfoName", strcpy((char*)mem(A0), base((A1 - S("g_FileTable")) / 12).c_str())) H("Fs_EncodeFileName", string n = stem(cstr(A2)); wr32(A0, enc(n, 0)); wr32(A1, enc(n, 4)))
    H("Fs_FindNextFile", string n = stem(cstr(A0)); int f = -1; for (int i = A2; i < (int)files.size(); i++) if (ftype(i) == (s32)A1 && stem(base(i)) == n) { f = i; break; } V0 = f)
    H("Fs_FindNextFileOfType", int d = (s32)A2 < 0 ? -1 : 1, c = A1 + d, f = -1, m = files.size(); for (int i = 0; i < m; i++) { if ((u32)c >= (u32)m) c = d < 0 ? m - 1 : 0; if (ftype(c) == (s32)A0) { f = c; break; } c += d; } V0 = f)
    H("Fs_DecryptOverlay", u32 k = 0; for (int i = 0; i < (s32)A2 >> 2; i++) { k = (k + 0x01309125) * 0x03A452F7; wr32(A0 + 4 * i, rd32(A1 + 4 * i) ^ k); })
    H("Fs_QueueInitialize", q.clear(); q_done = 0; V0 = 0) H("Fs_QueueIsEntryLoaded", V0 = (s32)A0 < q_done) H("Fs_QueueGetLength", V0 = q.size() - q_done) H("Fs_QueueWaitForEmpty", qupd(); V0 = 0) H("Fs_QueueUpdate", qupd(); V0 = 0) H("Fs_QueueReset", q_done = q.size(); V0 = 0)
    H("Fs_QueueChunksLoad", wr32(S("g_Demo_IsLoadingChunks"), 1); u32 v = 0; if (q_done == (int)q.size()) v = calln("WorldGfx_ChunksInitCheck") != 0; V0 = v)
    H("Fs_QueueStartSeek", V0 = enq(A0, 0, 0, 0)) H("Fs_QueueStartRead", V0 = enq(A0, 1, 0, A1)) H("Fs_QueueStartReadTim", int i = enq(A0, 1, 1, A1); Q& e = q[i]; if (A2) { e.tpage = rd16(A2); e.uv = rd16(A2 + 2); e.cx = rd16(A2 + 4); e.cy = rd16(A2 + 6); } else { e.tpage = 0; e.uv = 0xFFFF; e.cx = e.cy = 0xFFFF; } V0 = i)
    H("Fs_QueueStartReadAnm", u32 slot = A0, ch = A1, d = A2, b = A3; int f = rd16(S("CHARA_FILE_INFOS") + 16 * ch); int i = enq(f, 1, 2, d); q[i].slot = slot; q[i].chara = ch; q[i].bones = b; V0 = i)
    H("Fs_GetFileSize", V0 = files[A0].blocks * 256) H("Fs_GetFileSectorAlignedSize", V0 = (files[A0].blocks * 256 + 2047) & ~2047u)
    H("memcpy", memmove(mem(A0), mem(A1), A2); V0 = A0) H("Mem_Move32", memmove(mem(A0), mem(A1), A2); V0 = A0)
    H("Rng_Rand32", u32 s = S("g_RngSeed"); u32 v = rd32(s) * 1664525 + 1013904223; wr32(s, v); V0 = v) H("Rng_Rand16", u32 s = S("g_RngSeed"); u32 v = rd32(s) * 1664525 + 1013904223; wr32(s, v); V0 = v >> 17) H("Rng_GetSeed", V0 = rd32(S("g_RngSeed"))) H("Rng_SetSeed", wr32(S("g_RngSeed"), A0)) H("Rng_Rand12", u32 s = S("g_RngSeed"); u32 v = rd32(s) * 1664525 + 1013904223; wr32(s, v); V0 = v >> 20)
    H("EnterCriticalSection", V0 = 1) H("ExitCriticalSection", V0 = 0) H("OpenEvent", static u32 n; V0 = 0xF1000000 | ++n) H("EnableEvent", V0 = 1) H("DisableEvent", V0 = 1) H("CloseEvent", V0 = 1) H("TestEvent", V0 = 0) H("WaitEvent", V0 = 1) H("DeliverEvent", V0 = 0)
    H("ResetCallback", V0 = 0) H("InterruptCallback", V0 = 0) H("DMACallback", V0 = 0) H("VSyncCallback", V0 = 0) H("StopCallback", V0 = 0) H("RestartCallback", V0 = 0) H("CheckCallback", V0 = 0)
    H("VSync", if ((s32)A0 == -1) V0 = g_vb; else { vblank(); V0 = 263; }) H("GsInitVcount", V0 = 0) H("GsClearVcount", V0 = 0) H("GsGetVcount", V0 = 526)
    H("CdInit", V0 = 1) H("CdReset", V0 = 1) H("CdControl", cdctl()) H("CdControlF", cdctl()) H("CdControlB", cdctl()) H("CdSync", V0 = 2) H("CdReady", V0 = 0) H("CdMix", V0 = 1) H("CdDataSync", V0 = 0) H("CdFlush", V0 = 0) H("CdSyncCallback", V0 = 0) H("CdReadyCallback", V0 = 0) H("CdReadCallback", V0 = 0) H("CdDataCallback", V0 = 0) H("CdStatus", V0 = 2) H("CdReadBreak", V0 = 0)
    H("CdRead", rdsect(g_loc, A0, A1); g_loc += A0; V0 = 1) H("CdReadSync", V0 = 0)
    H("SpuInit", V0 = 0) H("_SpuInit", V0 = 0) H("_spu_init", V0 = 0) H("_spu_Fw", u32 d = rd16(S("_spu_tsa")) << 3; for (u32 i = 0; i < A1 && d + i < sizeof spuram; i++) spuram[d + i] = rd8(A0 + i); V0 = A1) H("_spu_Fr", V0 = A1) H("SpuIsTransferCompleted", V0 = 1)
    H("ResetGraph", V0 = 0) H("SetGraphDebug", V0 = 0) H("SetDispMask", V0 = 0) H("DrawSync", V0 = 0) H("DrawSyncCallback", V0 = 0) H("PutDispEnv", V0 = A0) H("PutDrawEnv", V0 = A0) H("DrawPrim", V0 = 0) H("DrawOTag", drawot(A0); V0 = 0) H("DrawOTag2", drawot(A0); V0 = 0) H("DrawOTagEnv", drawot(A0); V0 = 0) H("MoveImage", V0 = 0) H("MoveImage2", V0 = 0) H("StoreImage", V0 = 0) H("StoreImage2", V0 = 0)
    H("LoadImage", loadimg(rd16(A0), rd16(A0 + 2), rd16(A0 + 4), rd16(A0 + 6), A1); V0 = 0) H("LoadImage2", loadimg(rd16(A0), rd16(A0 + 2), rd16(A0 + 4), rd16(A0 + 6), A1); V0 = 0) H("ClearImage", V0 = 0) H("ClearImage2", V0 = 0)
    H("ClearOTagR", for (u32 i = 1; i < A1; i++) wr32(A0 + 4 * i, (A0 + 4 * (i - 1)) & 0xFFFFFF); wr32(A0, 0xFFFFFF); V0 = A0) H("ClearOTag", for (u32 i = 0; i + 1 < A1; i++) wr32(A0 + 4 * i, (A0 + 4 * (i + 1)) & 0xFFFFFF); wr32(A0 + 4 * (A1 - 1), 0xFFFFFF); V0 = A0)
    H("PadInitDirect", V0 = 0) H("PadStartCom", V0 = 0) H("PadStopCom", V0 = 0) H("PadGetState", V0 = 0) H("PadInfoMode", V0 = 0) H("PadInfoAct", V0 = 0) H("PadInfoComb", V0 = 0) H("PadSetActAlign", V0 = 0) H("PadSetMainMode", V0 = 0) H("PadSetAct", V0 = 0) H("PadChkVsync", V0 = 0) H("PadEnableCom", V0 = 0)
    H("MemCard_SysInit", V0 = 0) H("MemCard_SysEnable", V0 = 0) H("MemCard_SysDisable", V0 = 0) H("MemCard_InitStatus", V0 = 0) H("MemCard_Update", V0 = 0) H("MemCard_ElementsUpdate", V0 = 1)
    H("_patch_gte", V0 = 0) H("_patch_card", V0 = 0) H("_patch_card2", V0 = 0)
    H("SetRCnt", V0 = 1) H("GetRCnt", V0 = 0) H("StartRCnt", V0 = 1) H("StopRCnt", V0 = 1) H("ResetRCnt", V0 = 1)
}
static void drawot(u32 a) {}
static void loadsyms(const string& f, u32 lo_, u32 hi_) { FILE* h = fopen(f.c_str(), "r"); char l[600], n[300]; u32 a; if (!h) { fprintf(stderr, "no %s\n", f.c_str()); exit(9); } while (fgets(l, 600, h)) if (sscanf(l, " %299[A-Za-z0-9_.] = 0x%x", n, &a) == 2) { if (!sym.count(n)) sym[n] = a; if (a >= lo_ && a < hi_ && !nam.count(a)) nam[a] = n; } fclose(h); }
#include "scene.inc"
