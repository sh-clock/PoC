/* ---- the scene: boots the game to the map, then starts one of its events ---- */
#include "offs.h"
#define SW S("g_SysWork")
#define GW S("g_GameWork")
#define HDR 0x800C957Cu
#define PL (SW + O_s_SysWork_playerWork + O_s_PlayerWork_player)
#define PX (SW + O_s_SysWork_playerWork + O_s_PlayerWork_extra)
#define ANIM(c) ((c) + O_s_SubCharacter_model + O_s_Model_anim)
static const char* E(const char* k) { const char* v = getenv(k); return v && *v ? v : 0; }
static string who(u32 c) { if (c == PL) return "PLAYER"; char b[40]; int k = (int)(c - SW - O_s_SysWork_npcs) / Z_s_SubCharacter; if (k >= 0 && k < 6) snprintf(b, 40, "NPC%d:%d", k, rd8(c)); else snprintf(b, 40, "%08X", c); return b; }
static void gamestate(u32 st) { wr32(GW + O_s_GameWork_gameState, st); for (int i = 0; i < 3; i++) wr32(GW + O_s_GameWork_gameStateSteps + 4 * i, 0); wr32(SW + O_s_SysWork_gameStateCounter, 0); wr32(SW + O_s_SysWork_gameStateStepCounter, 0); wr32(SW + O_s_SysWork_sysState, 0); for (int i = 0; i < 3; i++) wr32(SW + O_s_SysWork_sysStateSteps + 4 * i, 0); }
static void rowtick(FILE* o, int t, int in, int insub, u32 tm) {
    fprintf(o, "T %d %d %d %d %d%s\n", t, in, rd32(SW + O_s_SysWork_sysStateSteps), insub, tm ? (s32)rd32(tm) : 0, g_ev.c_str()); g_ev.clear();
    u32 v = S("GsWSMATRIX"); fprintf(o, "C"); for (int i = 0; i < 9; i++) fprintf(o, " %d", (s16)rd16(v + 2 * i)); for (int i = 0; i < 3; i++) fprintf(o, " %d", (s32)rd32(v + 20 + 4 * i));
    fprintf(o, " H %d F %d %d B %d L %d %d %d %d %d %d %d\n", (s32)rd32(S("g_GameWork") + 0) * 0 + (int)(CPU::g_state.gte_regs.H), rd32(S("g_Screen_FadeStatus")), rd32(S("g_Screen_FadeProgress")), rd32(SW + O_s_SysWork_cutsceneBorderState), (s32)rd32(SW + O_s_SysWork_lightPosition), (s32)rd32(SW + O_s_SysWork_lightPosition + 4), (s32)rd32(SW + O_s_SysWork_lightPosition + 8), (s16)rd16(SW + O_s_SysWork_lightRotation), (s16)rd16(SW + O_s_SysWork_lightRotation + 2), (s16)rd16(SW + O_s_SysWork_lightRotation + 4), (s16)rd16(SW + O_s_SysWork_lightIntensity));
    for (int k = -1; k < 6; k++) { u32 c = k < 0 ? PL : SW + O_s_SysWork_npcs + k * Z_s_SubCharacter; if (k >= 0 && !rd8(c)) continue; u32 a = ANIM(c);
        fprintf(o, "P %d %d s%d/%d f%X st%d k%d a%d t%d pos %d %d %d rot %d %d %d", k, (s8)rd8(c), rd8(c + 2), rd8(c + 3), rd16(a + O_s_ModelAnim_flags), rd8(a), (s16)rd16(a + O_s_ModelAnim_keyframeIdx), (s16)rd16(a + O_s_ModelAnim_alpha), (s32)rd32(a + O_s_ModelAnim_time), (s32)rd32(c + O_s_SubCharacter_position), (s32)rd32(c + O_s_SubCharacter_position + 4), (s32)rd32(c + O_s_SubCharacter_position + 8), (s16)rd16(c + O_s_SubCharacter_rotation), (s16)rd16(c + O_s_SubCharacter_rotation + 2), (s16)rd16(c + O_s_SubCharacter_rotation + 4));
        if (k < 0) { u32 x = PX + O_s_PlayerExtra_model + O_s_Model_anim; fprintf(o, " x st%d k%d a%d t%d state %d %d %d", rd8(x), (s16)rd16(x + O_s_ModelAnim_keyframeIdx), (s16)rd16(x + O_s_ModelAnim_alpha), (s32)rd32(x + O_s_ModelAnim_time), rd32(PX + O_s_PlayerExtra_state), rd32(PX + O_s_PlayerExtra_upperBodyState), rd32(PX + O_s_PlayerExtra_lowerBodyState)); }
        fprintf(o, "\n"); } }
int main(int argc, char** argv) {
    if (argc < 4) { fprintf(stderr, "emu MAP2_S01 FUNCTION TICKS [OUT]   env: SH1_DECOMP RIP EMU, E_TIMER=symbol, E_ROW=event row, E_CALLS=f,g (trace), E_FLAGS=n,n (event flags set before), E_WARM=ticks\n"); return 2; }
    string map = argv[1], fn = argv[2], D = E("SH1_DECOMP") ? E("SH1_DECOMP") : ".", O = E("EMU") ? E("EMU") : "."; g_rip = E("RIP") ? E("RIP") : "."; int n = atoi(argv[3]); FILE* out = argc > 4 ? fopen(argv[4], "w") : stdout; string ml = map; for (auto& c : ml) c = tolower(c);
    loadsyms(D + "/configs/USA/maps/sym." + ml + ".txt", 0x800C9578, 0x80100000); loadsyms(D + "/configs/USA/sym.main.txt", 0x80010000, 0x80024B60); loadsyms(D + "/configs/USA/sym.bodyprog.txt", 0x80024B60, 0x800C9578);
    { FILE* f = fopen((O + "/files.txt").c_str(), "r"); char p[200]; int i, l, b; while (f && fscanf(f, "%d %199s %d %d", &i, p, &l, &b) == 4) { bylba[l] = files.size(); files.push_back({ p, (u32)l, (u32)b }); } if (files.empty()) { fprintf(stderr, "no files.txt (setup.sh)\n"); return 2; } }
    { auto m = slurp(O + "/main.img"), b = slurp(g_rip + "/1ST/BODYPROG.BIN"); if (m.empty() || b.empty()) { fprintf(stderr, "main.img or BODYPROG.BIN missing\n"); return 2; } memcpy(ram + 0x10000, m.data(), m.size()); memcpy(ram + 0x24B60, b.data(), b.size()); }
    signal(SIGSEGV, segv); install(); int mapIdx = -1; for (auto& f : files) if (f.path == "VIN/" + map + ".BIN") mapIdx = &f - &files[0]; for (auto& f : files) if (f.path == "VIN/MAP0_S00.BIN") mapIdx -= &f - &files[0];
    if (E("E_CALLS")) { string l = E("E_CALLS"); size_t p = 0; while (p < l.size()) { size_t e = l.find(',', p); if (e == string::npos) e = l.size(); string s = l.substr(p, e - p); u32 a = S(s.c_str()) & 0x1FFFFFFF; trc[a] = s; hmap[a >> 2] |= 2; p = e + 1; } }
    static int phase, warm, t, in, insub, wn = E("E_WARM") ? atoi(E("E_WARM")) : 60; static u32 timer, row, param; static bool noevents = true;
    timer = E("E_TIMER") ? S(E("E_TIMER")) : sym.count("g_Cutscene_Timer") ? S("g_Cutscene_Timer") : 0;
    { u32 a = S("Event_Update") & 0x1FFFFFFF; hle[a] = [] { if (noevents) wr32(S("g_MapEventSysState"), 15); else { hmap[(S("Event_Update") & 0x1FFFFFFF) >> 2] = 0; u32 ra = r[31]; calln("Event_Update", A0); } }; hmap[a >> 2] |= 1; }
    { u32 a = S("SD_Call") & 0x1FFFFFFF; static u32 back; hle[a] = [] { ev(" SD_Call(%u)", A0 & 0xFFFF); u32 p = S("SD_Call") & 0x1FFFFFFF; hmap[p >> 2] &= ~1; u32 v = calln("SD_Call", A0); hmap[p >> 2] |= 1; V0 = v; }; hmap[a >> 2] |= 1; }
    static u32 pad = 0; auto pads = [&] { u32 c = GW + O_s_GameWork_rawController; wr8(c, 0); wr8(c + 1, 0x41); wr16(c + 2, ~pad); wr32(c + 4, 0x80808080); };
    on_tick = [&] { pads();
        g_vb = (g_vb + 1) & ~1u; u32 gs = rd32(GW + O_s_GameWork_gameState); g_tick++;
        if (phase == 0 && gs == 1) { phase = 1; u32 sg = GW + O_s_GameWork_savegame;
            calln("WorldGfx_HarryCharaLoad"); calln("GameFs_BgItemLoad"); calln("Map_EffectTexturesLoad", -1); for (int i = 0; i < (int)files.size(); i++) if (files[i].path == "ANIM/HB_BASE.ANM") enq(i, 1, 0, 0x8010A600); calln("Settings_RestoreDefaults"); calln("GameFs_BgEtcGfxLoad"); qupd();
            calln("Settings_ScreenAndVolUpdate"); calln("Screen_Init", 320, 0); calln("GameBoot_SavegameInitialize", mapIdx, 0); if (!E("E_NPCS")) for (int i = 0; i < 45; i++) wr32(sg + O_s_Savegame_mapEnemyStates + 4 * i, 0);
            calln("GameBoot_WorldInit"); wr32(SW + O_s_SysWork_processFlags, 4); calln("GameBoot_MapLoad", mapIdx); qupd();
            u32 ef = rd32(HDR + O_s_MapOverlayHdr_mapEventFuncs), ev_ = rd32(HDR + O_s_MapOverlayHdr_mapEvents), f = S(fn.c_str()); param = 999; for (int i = 0; i < 60; i++) if (rd32(ef + 4 * i) == f) { param = i; break; }
            if (param == 999) { fprintf(stderr, "%s is not in the event function table\n", fn.c_str()); exit(3); }
            row = 0; int want = E("E_ROW") ? atoi(E("E_ROW")) : -1; for (int i = 0; i < 200; i++) { u32 e = ev_ + 12 * i, w = rd32(e + 8); if (rd8(e + 4) == 0xFF) break; if ((w & 31) == 10 && (w >> 5 & 255) == param && (want < 0 || want == i)) { row = e; fprintf(stderr, "event row %d: required %d complete %d point %d\n", i, (s16)rd16(e), (s16)rd16(e + 2), rd8(e + 5)); break; } }
            if (!row) { fprintf(stderr, "no event row for function %d\n", param); } if (E("E_FLAGS")) { string l = E("E_FLAGS"); size_t p = 0; while (p < l.size()) { int k = atoi(l.c_str() + p); u32 a = sg + O_s_Savegame_eventFlags + 4 * (k >> 5); wr32(a, rd32(a) | 1u << (k & 31)); size_t e = l.find(',', p); if (e == string::npos) break; p = e + 1; } }
            int pt = E("E_POINT") ? atoi(E("E_POINT")) : row ? rd8(row + 5) : 0; calln("Game_PlayerMapPositionSet", rd32(HDR + O_s_MapOverlayHdr_mapPoints) + 12 * pt); gamestate(10); }
        else if (phase == 1 && gs == 11 && ++warm >= wn) { phase = 2; g_ev.clear(); wr32(S("g_MapEventData"), row); wr32(S("g_MapEventParam"), param); wr32(SW + O_s_SysWork_sysState, 10); wr32(SW + O_s_SysWork_sysStateCounter, 0); for (int i = 0; i < 3; i++) wr32(SW + O_s_SysWork_sysStateSteps + 4 * i, 0); wr32(SW + O_s_SysWork_sysStateStepData, 0); wr32(SW + O_s_SysWork_sysStateStepData + 4, 0); in = 0; g_tick = -1; fprintf(stderr, "event starts after %d ticks\n", warm); }
        else if (phase == 2) { rowtick(out, t, in, insub, timer); in = rd32(SW + O_s_SysWork_sysStateSteps); insub = rd32(SW + O_s_SysWork_sysStateSteps + 4); t++; if (rd32(SW + O_s_SysWork_sysState) != 10) { fprintf(out, "END %d sysState %d\n", t, rd32(SW + O_s_SysWork_sysState)); fclose(out); throw Quit(); } }
        if (phase < 2 && g_tick > 4000) { fprintf(stderr, "stuck: gameState %d step %d\n", gs, rd32(GW + O_s_GameWork_gameStateSteps)); throw Quit(); }
        if (t >= n) { fprintf(out, "STOP %d step %d\n", t, rd32(SW + O_s_SysWork_sysStateSteps)); fclose(out); throw Quit(); } };
    H("GsSwapDispBuff", on_tick(); V0 = 0)
    r[29] = 0x801FFF00; r[28] = 0x80022BB0; for (int i = 0; i < 0; i++); wr32(S("_stacksize"), 32768);
    memset(mem(GW + O_s_GameWork_rawController), 0xFF, 8); memset(mem(GW + O_s_GameWork_controllers), 0xFF, 8);
    try { calln("MainLoop"); } catch (Quit&) {} fprintf(stderr, "%llu instructions, step %d\n", (unsigned long long)icount, rd32(SW + O_s_SysWork_sysStateSteps)); return 0; }
