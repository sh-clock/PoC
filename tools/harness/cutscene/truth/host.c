/* host layer: PS1 address space (scratchpad, 2 MB RAM), reads through null pointers see zeroes (the PS1 has RAM at 0), MIPS division by zero */
#define _GNU_SOURCE
#include <signal.h>
#include <sys/mman.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <execinfo.h>
#include <string.h>
#include <ucontext.h>
static char* zp; int t_faults;
static const int R[16] = { REG_RAX, REG_RCX, REG_RDX, REG_RBX, REG_RSP, REG_RBP, REG_RSI, REG_RDI, REG_R8, REG_R9, REG_R10, REG_R11, REG_R12, REG_R13, REG_R14, REG_R15 };
static void die(int s, siginfo_t* i) { void* b[24]; int n = backtrace(b, 24), k; char c[2000]; char p[256]; fflush(stdout);
    ssize_t m = readlink("/proc/self/exe", p, 255); p[m] = 0; int o = sprintf(c, "addr2line -f -s -p -e %s", p);
    for (k = 3; k < n; k++) o += sprintf(c + o, " %p", (char*)b[k] - (k > 3)); strcat(c, " 1>&2"); fprintf(stderr, "SIGNAL %d at %p\n", s, i->si_addr); system(c); _exit(99); }
static void h(int s, siginfo_t* i, void* u) { greg_t* g = ((ucontext_t*)u)->uc_mcontext.gregs; unsigned char* p = (void*)g[REG_RIP], *q = p; int rex = 0, op, m, mod, rm, base, idx = -1, len; t_faults++;
    while (*q == 0x66 || *q == 0xF2 || *q == 0xF3) q++; if ((*q & 0xF0) == 0x40) rex = *q++; op = *q++; if (op == 0x0F) { op = *q++; if (op == 0x38 || op == 0x3A) q++; }
    m = *q++; mod = m >> 6; rm = m & 7; base = rm | (rex & 1) << 3; if (mod != 3 && rm == 4) { int sib = *q++; base = (sib & 7) | (rex & 1) << 3; idx = ((sib >> 3) & 7) | (rex & 2) << 2; if ((sib & 7) == 5 && mod == 0) { base = -1; q += 4; } }
    if (mod == 1) q += 1; else if (mod == 2 || (mod == 0 && rm == 5)) q += 4; len = q - p;
    if (s == SIGFPE) { int num = (int)g[REG_RAX]; if ((m >> 3 & 6) != 6) die(s, i); g[REG_RDX] = num; g[REG_RAX] = (m >> 3 & 1) ? (num < 0 ? 1 : 0xFFFFFFFFu) : 0xFFFFFFFFu; g[REG_RIP] += len; return; }
    if (s == SIGSEGV && (unsigned long)i->si_addr < 0x100000 || (long)i->si_addr < 0 && (long)i->si_addr > -0x100000) {
        if (base >= 0 && g[R[base]] < 0x100000 && g[R[base]] > -0x100000) { g[R[base]] += (long)zp + 0x100000; return; }
        if (idx >= 0 && idx != 4 && g[R[idx]] < 0x100000) { g[R[idx]] += (long)zp + 0x100000; return; } }
    die(s, i); }
__attribute__((constructor)) static void init(void) { struct sigaction a; void* b[2]; mmap((void*)0x1f800000, 0x1000, 3, 0x32, -1, 0); mmap((void*)0x80000000, 0x200000, 3, 0x32, -1, 0); zp = mmap(0, 0x300000, 3, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); backtrace(b, 2);
    memset(&a, 0, sizeof a); a.sa_sigaction = h; a.sa_flags = SA_SIGINFO | SA_NODEFER; sigaction(SIGSEGV, &a, 0); sigaction(SIGFPE, &a, 0); sigaction(SIGBUS, &a, 0); setvbuf(stdout, 0, _IOFBF, 1 << 16); }
/* the CD drive: commands answer by the next tick, a seek takes swanstation's CDROM::GetTicksForSeek (cdrom.cpp:709), a pause 2000000 clocks (:1159) */
#include <math.h>
extern int t_vb; static int busy, lba, rd = -1; int t_cdInstant;
static int bcd(int b) { return (b >> 4) * 10 + (b & 15); }
static int curlba(void) { return rd >= 0 ? lba + (t_vb - rd) * 150 / 60 : lba; }
int CdSync(int m, unsigned char* r) { return t_vb < busy ? 0 : 2; }
int CdControlB(int c, unsigned char* p, unsigned char* r) { return 1; }
int CdControl(int c, unsigned char* p, unsigned char* r) { double s;
    if (c == 0x15) { int n = (bcd(p[0]) * 60 + bcd(p[1])) * 75 + bcd(p[2]) - 150, cur = curlba(), d = n > cur ? n - cur : cur - n; float dd = 0.2323384936f * logf((float)((n / 4500) + 1u));
        if (d < 32) s = (d == 0 ? 4 : d < 5 ? d : 5) / 150.0; else if (d <= 75) s = 0.03f + d / 75.f * 0.03f + dd * 0.03f; else if (d <= 4500) s = 0.15f + d / 4500.f * 0.03f + dd * 0.05f; else s = 0.2f + d / (72.f * 4500.f) * 0.4f;
        s += 20000 / 33868800.0; busy = t_vb + (int)ceil(s * 60); lba = n; rd = -1; if (getenv("T_CDLOG")) printf("   seek %d -> %d: %.3f s\n", cur, n, s); }
    else if (c == 0x06) rd = t_vb; else if (c == 0x09) { lba = curlba(); rd = -1; busy = t_vb + 4; }
    if (t_cdInstant) busy = 0; return 1; }
