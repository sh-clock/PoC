/* truth.c — runs a cutscene driver function VERBATIM (silent-hill-decomp) tick by tick and prints what it did.
 * Real code linked in: the map overlay's driver, events_util.c, map_msg.c, text_draw.c, fade.c, cutscene_border.c, bgm_utils.c,
 * song_control.c, sd_call.c, sd_dat.c. Hardware and gameplay are stubbed: the CD answers at once, files load at once, no pad input. */
#include "bodyprog/bodyprog.h"
#include "bodyprog/events/events_util.h"
#include "bodyprog/chara/anim.h"
#include "bodyprog/screen/data.h"
#include "bodyprog/screen/draw.h"
#include "bodyprog/sound/sd_call.h"
int printf(char*, ...); int sprintf(char*, char*, ...); int atoi(char*); void exit(int); char* getenv(char*); int strcmp(char*, char*); int fflush(void*);

s_SysWork g_SysWork; s_GameWork g_GameWork; s_GameWork* g_GameWorkPtr = &g_GameWork; s_GameWork* g_GameWorkConst = &g_GameWork;
extern u8 g_Sd_TaskPool[];
s_Savegame* g_SavegamePtr = &g_GameWork.savegame; static s_ControllerData s_ctl; s_ControllerData* g_Controller0 = &s_ctl;
s_MapOverlayHdr g_MapOverlayHdr; q19_12 g_DeltaTime, g_DeltaTimeRaw, g_ScreenFadeTimestep; typeof(g_Screen_FadeStatus) g_Screen_FadeStatus; typeof(g_ActiveBufferIdx) g_ActiveBufferIdx;
u8 g_OtMem[65536] __asm__("g_OtTags0"); static u8 s_pkt[1 << 20]; PACKET* GsOUT_PACKET_P;

typedef struct { char* name; s32 grp; void (*fn)(void); q19_12* timer; } s_Drv;
typedef struct { s32 idx; char* text; } s_Msg;
extern s_Drv t_drv[]; extern s_Msg t_msg[]; extern s32 t_mapIdx;
static char* s_msgs[256]; static s32 s_tick; s32 t_vb = 1000; extern s32 t_cdInstant; static char s_ev[16384]; static s32 s_evn; static s_Drv* s_cur;
static s32 s_wps = 1, s_animHold = 30;

char* strstr(char*, char*); extern s32 t_faults;
void t_ev(char* f, long a, long b, long c, long d) { char w[300]; sprintf(w, f, a, b, c, d); if (s_evn < 16000 && !strstr(s_ev, w)) s_evn += sprintf(s_ev + s_evn, "%s", w); }
char* t_who(void* p) { static char b[4][16]; static int k; char* r = b[k = (k + 1) & 3]; int i;
    if (p == (void*)&PLAYER_CHARA()) return "PLAYER";
    for (i = 0; i < 6; i++) if (p == (void*)&NPC_CHARA(i)) { sprintf(r, "NPC%d", i); return r; }
    return "?"; }
/* the animation playback model: End after s_animHold ticks of asking within one step (the port's own fallback when no character is loaded) */
static s32 s_holdStep = -99, s_holdN; static void* s_holdWho;
static s32 hold(void* who) { if (s_holdStep != g_SysWork.sysStateSteps[0] || s_holdWho != who) { s_holdStep = g_SysWork.sysStateSteps[0]; s_holdWho = who; s_holdN = 0; }
    return ++s_holdN >= s_animHold ? AnimPlaybackState_End : AnimPlaybackState_Active; }
void h_pSet(s32 st) { t_ev(" SetState(PLAYER,%ld)", st, 0, 0, 0); }
void h_cSet(s_SubCharacter* c, q19_12 st) { t_ev(" SetState(%s,%ld)", (long)t_who(c), st, 0, 0); }
s32 h_pPb(void) { return hold(0); }
s32 h_cPb(s_SubCharacter* c) { return hold(c); }
static bool h_zero(void) { return s_wps; }
static void h_n0(void) {} static void h_n1(long a) {} static s32 h_z(void) { return 0; }
static void h_cn(s_SubCharacter* c) {}
static void h_pReset(void) { t_ev(" AnimReset(PLAYER)", 0, 0, 0, 0); }
static void h_cReset(s_SubCharacter* c) { t_ev(" AnimReset(%s)", (long)t_who(c), 0, 0, 0); }
static bool h_way(void) { return true; }
static void setup(void) { int i;
    for (i = 0; i < (int)(sizeof g_MapOverlayHdr / 8); i++) ((void**)&g_MapOverlayHdr)[i] = 0;
    for (i = 0; i < 256; i++) s_msgs[i] = "?~E "; for (i = 0; t_msg[i].text; i++) s_msgs[t_msg[i].idx & 255] = t_msg[i].text;
    g_MapOverlayHdr.mapMessages = (void*)s_msgs; g_MapOverlayHdr.playerAnimStateSet = h_pSet; g_MapOverlayHdr.charaAnimStateSet = (void*)h_cSet;
    g_MapOverlayHdr.playerAnimPlaybackStateGet = h_pPb; g_MapOverlayHdr.charaAnimPlaybackStateGet = h_cPb; g_MapOverlayHdr.playerMoveSpeedIsZero = h_zero;
    g_MapOverlayHdr.playerAnimLock = h_n0; g_MapOverlayHdr.playerAnimUnlock = h_n0; g_MapOverlayHdr.playerAnimReset = (void*)h_pReset; g_MapOverlayHdr.playerAnimIsLocked = h_z;
    g_MapOverlayHdr.charaAnimLock = h_cn; g_MapOverlayHdr.charaAnimUnlock = h_cn; g_MapOverlayHdr.charaControlStateReset = h_cReset; g_MapOverlayHdr.charaAnimIsLocked = (void*)h_z;
    g_MapOverlayHdr.playerControlFreeze = (void*)h_n0; g_MapOverlayHdr.playerControlUnfreeze = (void*)h_n1; g_MapOverlayHdr.playerPathWaypointExecute = (void*)h_way; g_MapOverlayHdr.charaPathWaypointExecute = (void*)h_way;
    g_SavegamePtr->mapIdx = t_mapIdx; }
extern void Screen_CutsceneCameraStateUpdate(void); extern void Screen_FadeUpdate(void); extern void Sd_TaskPoolExecute(void); extern void SD_InitStruct(void);
void __real_SD_Call(u32 t); void __wrap_SD_Call(u32 t) { t_ev(" SD_Call(%ld)", t, 0, 0, 0); __real_SD_Call(t); }
s32 VSync(s32 m) { return m == -1 ? t_vb : 0; }
int main(int argc, char** argv) { int n = argc > 2 ? atoi(argv[2]) : 9000, grp = argc > 3 ? atoi(argv[3]) : -1, dt = 136, quiet, fast = getenv("T_SDFAST") != 0; char* e; s_Drv* d;
    if ((e = getenv("T_WPS"))) s_wps = atoi(e); if ((e = getenv("T_ANIM"))) s_animHold = atoi(e); if ((e = getenv("T_DT"))) dt = atoi(e); quiet = getenv("T_QUIET") != 0; t_cdInstant = fast || getenv("T_CD0") != 0;
    setup(); g_DeltaTimeRaw = g_DeltaTime = dt; g_GameWork.bgmIdx = 1;
    for (d = t_drv; d->name; d++) { s32 in, out, tin, last = -999; if (strcmp(d->name, argv[1]) || (grp >= 0 && d->grp != grp)) continue;
        s_cur = d; SysWork_StateSetNext(SysState_EventCallback); *d->timer = NO_VALUE; if ((e = getenv("T_STEP0"))) g_SysWork.sysStateSteps[0] = atoi(e); if ((e = getenv("T_TIMER0"))) *d->timer = atoi(e);
        for (s_tick = 0; s_tick < n && g_SysWork.sysState == SysState_EventCallback; s_tick++) { s_evn = 0; s_ev[0] = 0; GsOUT_PACKET_P = (PACKET*)s_pkt; t_vb += 2;
            g_DeltaTime = dt; g_SysWork.bgmStatusFlags = 0; in = g_SysWork.sysStateSteps[0]; tin = *d->timer;
            d->fn(); out = g_SysWork.sysStateSteps[0];
            if (g_SysWork.sysState != SysState_EventCallback || (out == 0 && in > 0)) out = -9; /* the END (the finale's parts only restart at step 0: their master picks the next one) */
            if (!quiet || s_evn || in != out) printf("%s %d %5d %3d %3d %8d%s\n", d->name, d->grp, s_tick, in, out, *d->timer, s_ev);
            s_evn = 0; if (out == -9) { s_tick++; break; } Screen_CutsceneCameraStateUpdate(); Screen_FadeUpdate(); Sd_TaskPoolExecute(); if (fast) { static int seen; int k; for (k = 0; k < 64 && g_Sd_TaskPool[0] == 2; k++) Sd_TaskPoolExecute(); if (g_Sd_TaskPool[0] == 0) seen = 0; else if (seen) { for (k = 0; k < 64 && g_Sd_TaskPool[0] != 0; k++) Sd_TaskPoolExecute(); seen = 0; } else seen = 1; } }
        printf("%s %d END tick %d step %d timer %d faults %d\n", d->name, d->grp, s_tick, g_SysWork.sysStateSteps[0], *d->timer, t_faults); t_faults = 0; }
    return 0; }
