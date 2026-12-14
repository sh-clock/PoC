# AUDIT W10-C — lively W98 twin-sync fidelity (01062fb9) + A5 flags re-verify

- Auditor: Audit_Fleet_W10C_LivelyTwin (Task ID W10-C)
- Date: 2026-12-13 (session v47)
- lively repo: /home/z/my-project/repos/lively, branch **core-separation**, HEAD **01062fb9** (2026-12-13 11:01:42 +0000), previous audit point df58076f (W97). Working tree clean (`git status --porcelain` empty).
- PoC reference: 7d77b2e (twin-sync reference), baseline pair 0ad09c3 (W97 reference).
- Method: read-only on both repos; the only writes were /tmp build artifacts + this evidence dir; the PoC worktree was added at /tmp/poc_7d77 and REMOVED after the parity build (verified: `git worktree list` shows only the main repo; /tmp/poc_7d77 gone).

---

## (a) The 6 claimed byte-copy TUs — ALL VERIFIED IDENTICAL

Command per TU:
```
diff <(git -C /home/z/my-project/repos/PoC show 7d77b2e:src/<TU>) \
     /home/z/my-project/repos/lively/src/Lively/Lively.Player.Sh1/<TU>
```

| TU | result |
|---|---|
| sh1_anm.c                 | IDENTICAL (diff rc=0, zero output) |
| sh1_camdat.c              | IDENTICAL |
| sh1_dms.c                 | IDENTICAL |
| sh1_playback_selfview.c   | IDENTICAL |
| sh1_render.c              | IDENTICAL |
| sh1_tvnoise.c             | IDENTICAL |

**Pre-existing drift check** (PoC 0ad09c3 vs twin df58076f, same TU): NONE — all six
were already byte-identical to the PoC W97 vintage before W98. So there is no
pre-existing-drift caveat at all: twin HEAD == PoC 7d77b2e byte-for-byte on all six.

**Delta-applied check** (twin df58076f→01062fb9 content lines vs PoC 0ad09c3→7d77b2e
content lines, `^[+-]` minus file headers): IDENTICAL for all six TUs (rc=0). The W98
delta on these TUs is exactly the PoC delta.

## (b) sh1_main.c 3-way — VERIFIED

Facts at HEAD (7525 lines) vs W97 (7375 lines) vs PoC 7d77b2e (5864 lines) vs PoC 0ad09c3 (5714 lines):

1. **Seam regions untouched (a):** 11 `#ifdef LIVELY_PLAYER` / `#if defined(LIVELY_PLAYER)` guarded
   regions in both twin vintages, all byte-identical HEAD vs W97:

   | # | HEAD lines | W97 lines | size | body |
   |---|---|---|---|---|
   | 1 | 1915–3342 | 1800–3227 | 1428 | IDENTICAL |
   | 2 | 3344–3357 | 3229–3242 | 14 | IDENTICAL |
   | 3 | 3503–3519 | 3388–3404 | 17 | IDENTICAL |
   | 4 | 5095–5119 | 4975–4999 | 25 | IDENTICAL |
   | 5 | 5271–5444 | 5151–5324 | 174 | IDENTICAL |
   | 6 | 5933–5936 | 5791–5794 | 4 | IDENTICAL |
   | 7 | 6835–6837 | 6685–6687 | 3 | IDENTICAL |
   | 8 | 6897–6899 | 6747–6749 | 3 | IDENTICAL |
   | 9 | 6943–6945 | 6793–6795 | 3 | IDENTICAL |
   | 10 | 6978–6980 | 6828–6830 | 3 | IDENTICAL |
   | 11 | 7000–7002 | 6850–6852 | 3 | IDENTICAL |

   The commit's "19 markers" = the 19 lines containing `LIVELY_PLAYER` (13 preprocessor
   conditional lines: 11 openers + 2 commented `#endif`s; + 6 comment/string lines).
   Counted 19 at HEAD and 19 at W97 — "19 markers counted pre == post" VERIFIED.
   (Note: 11 actual guarded regions, not 19 — the 19 counts marker LINES.)

2. **The delta == the PoC delta (b):**
   - twin delta df58076f→01062fb9: 371 diff-file lines = 4 header lines + 16 hunks +
     351 body lines (177 additions, 27 deletions, 147 context). **204 changed lines** —
     matches the claim "204 changed lines both sides" exactly.
   - PoC delta 0ad09c3→7d77b2e: identical shape (16 hunks, 177+/27-/147 ctx, 371 lines).
   - Content-line comparison (`^[+-]` minus file headers): **IDENTICAL**.
   - The 367-line delta bodies (diff minus the 4 file-identity header lines) differ ONLY
     in the `@@` hunk-offset numbers (the twin's hunks are shifted by seam-region line
     counts, e.g. twin `@@ -300,13 +324,21 @@` vs PoC `@@ -308,13 +332,21 @@`). Zero
     content-line differences — the claim "the 367-line delta body cmp-identical … with
     only blob-hash/hunk-offset header differences" VERIFIED.
   - Graft markers in the twin diff: `grep -ciE 'graft|<<<<<<<|>>>>>>>|======='` = **0**.
   - **No twin delta hunk overlaps ANY seam region** (checked against both the before-side
     W97 seam ranges and the after-side HEAD seam ranges): NONE. The 16 hunks sit entirely
     in non-seam engine code.

3. **Hunks neither seam nor claimed delta: NONE.** The residual twin-vs-PoC differences
   (diff PoC 7d77b2e vs twin HEAD = 20 hunks, 1762 diff lines) decompose exactly into:
   the 11 seam regions + seam-adjacent scaffolding (the `#elif defined(_WIN32)` dispatch
   at HEAD 3344-3348; the W73 comment block at HEAD 5929-5932) + 5 pre-existing
   comment-only drift areas (HEAD ~295-311, ~358, 6122, 6154-6174, 6245 — comment wording
   and internal line-number references, e.g. the PoC's longer W96 case-0 boot comment vs
   the twin's shortened one, and `:4189's` vs `:5758's` line refs). Proof: the same 20-hunk
   diff between PoC 0ad09c3 and twin W97 has **byte-identical hunk bodies** (all 20 match,
   only line numbers shifted) — i.e. W98 introduced NOTHING outside the PoC delta, and all
   non-delta differences pre-date W98.

## (c) Parity build — REPRODUCED, md5 MATCHES THE CLAIM

Method (the established one, per V46_A4 evidence): full link of the unity TU from inside
each src dir, `gcc -O2 -std=c99 -Wall -Wextra -Wno-unused-parameter -o <out> fog_poc.c -lm`.

- PoC at 7d77b2e (`git worktree add /tmp/poc_7d77 7d77b2e`):
  `cd /tmp/poc_7d77/src && gcc -O2 -std=c99 -Wall -Wextra -Wno-unused-parameter -o /tmp/poc_7d77_fog_poc fog_poc.c -lm`
  → EXIT=0, **0 warnings**.
- lively HEAD:
  `cd lively/src/Lively/Lively.Player.Sh1 && gcc … -o /tmp/lively_fog_poc fog_poc.c -lm`
  → EXIT=0, **0 warnings**.
- md5s:
  ```
  122574a469af23c4968f813b4ffd42e6  /tmp/poc_7d77_fog_poc
  122574a469af23c4968f813b4ffd42e6  /tmp/lively_fog_poc
  ```
  `cmp` → BYTE-IDENTICAL. **The claimed parity md5 122574a469af23c4968f813b4ffd42e6
  reproduces on both sides** (W65/W68 contract: 0 warnings both).
- Worktree cleaned up: `git -C …/PoC worktree remove --force /tmp/poc_7d77` → OK,
  `git worktree list` shows only the main repo.
- Bonus (the W98 host-build claim): `-DLIVELY_PLAYER` gcc build (Linux → LP_POSIX_STUB)
  `gcc -O2 -std=c99 -DLIVELY_PLAYER -o /tmp/lively_lp fog_poc.c -lm -lpthread` →
  EXIT=0, exactly **1 warning**: `sh1_main.c:2579:17: warning: cast from pointer to
  integer of different size [-Wpointer-to-int-cast] / switch ((int)wp);` — the known
  lp_wndproc W87-V4 warning, as claimed.

## (d) The four A5 flags at HEAD 01062fb9

### A5-M1 actorless cutscene boot — **FIXED** (engine-side, by the W98-synced GLB-dir probe)

The probe list at HEAD (sh1_main.c:5818-5823):
```c
5818:            const char *dirs[4] = { "glbs_chara", "input",
5819:                                   g_cutGlbDir[0] ? g_cutGlbDir : NULL, NULL };
...
5822:            for (int d = 0; dirs[d] && !found; d++) {
5823:                snprintf(cand, sizeof(cand), "%s/%s.glb", dirs[d], roster[a]);
```
vs W97 (df58076f, sh1_main.c:5683-5686) — the flag's original condition:
```c
5683:            const char *dirs[3] = { "glbs_chara", "input", NULL };
```
(the first two probes stay CWD-relative, but a third probe was added).

`g_cutGlbDir` is the booted GLB's own dir (sh1_main.c:5715):
```c
5715:    sh1_cutscene_dir_of(g_cutGlbDir, sizeof(g_cutGlbDir), glbPath);
```
and in the app context the seam resolves glbPath from the wallpaper dir
(sh1_main.c:5427-5433, inside the LIVELY_PLAYER seam):
```c
5427:        if (g_lp_scene_new[0]) {
5428:            char p[512];
5429:            snprintf(p, sizeof(p), "%s" LP_SEP "sh1" LP_SEP "%s.glb",
5430:                     g_lp_input_dir ? g_lp_input_dir : ".", g_lp_scene_new);
```
so the probe is wallpaper-dir-relative — and the shipped bundle stages HERO.glb exactly
there (2.zip: `sh1-wallpaper/sh1/HERO.glb` + AR/SRL/COC GLBs + 44 DMS files, 118 entries).

Live proof (run by this audit, CWD=/tmp/w10c_smoke — NO glbs_chara/, NO input/):
```
$ /tmp/lively_fog_poc --glb <bundle>/sh1/THRF9FD.glb --camdat <bundle>/sh1/camdat.json \
      --cutscene <bundle>/sh1/OPEN.DMS --benchmark 80 --save-final …
[cutscene] …/OPEN.DMS: 1 segments, 73 playback frames (2.43 s @30), … 1 actor: HERO(67 kf/2 holds)
cutscene: camera track active, rate 1 playback frames / s (total 14.20 s wall) [driver script: the per-step rates]
[cutscene] auto-actor HERO -> …/sh1/HERO.glb (the DMS roster's own chara load)
[anm-chara] …/HERO.glb: 'Harry' (charaId 1), 18 joints, bones 0..17
[anm-chara] …/HERO.glb: bind invariant max |dev| 0 m over 1079 verts (PASS)
[anm-chara] …/HERO.glb: 1 instance(s) merged at vertex 28788 (1079 verts)
[anm-chara] DMS entry 'HERO' -> chara 'Harry'
[anm-chara] map ANM …/HB_M0S00.ANM: 351 kf at global 676 (chara 'Harry')
EXIT=0
```
— the W98 smoke claims (73 playback frames, 14.20 s wall, auto-actor HERO via the DMS
roster, HB_M0S00.ANM 351 kf at global 676) all reproduce verbatim.

The C# host still passes NO --chara (Sh1Wallpaper.cs:69-96 builds only
`--wallpaper-path <dir> [<user arguments>] --wallpaper-property <path>`; the bundle
LivelyInfo.json `"Arguments": ""`) — but it is no longer needed for the auto-actor path.
The "unresolvable explicit --chara hard-exits 1" claim also verified live:
```
$ … --chara /tmp/w10c_smoke/NOSUCH.glb --benchmark 2
cannot open chara GLB /tmp/w10c_smoke/NOSUCH.glb
EXIT=1
```
(engine: sh1_main.c:5872-5876 `int ci = sh1_chara_add(...); if (ci < 0) { scene_free(&sc); return 1; }`).

Verdict: **FIXED** — the actorless `--cutscene OPEN.DMS` boot now finds Harry on the
shipped layout via the booted-GLB-dir probe (a custom layout whose GLB dir lacks the
chara GLBs still degrades gracefully by design — the "no staged chara GLB … skipped" note).

### A5-M2 Z/Tab keys dead in the lively host — **STILL-OPEN**

lp_wndproc at HEAD (sh1_main.c:2549-2596; unchanged from W97 — it lives inside seam
region 1, proven byte-identical above). The key routing (2566-2596):
```c
2566:    /* w5-audit (A7-4, reimplemented NARROWED): the V49 runtime USER
…
2577:     * never contains — the wallpaper never terminates on a light key. */
2578:    if ((msg == WM_KEYDOWN || msg == WM_KEYUP) && g_lp_app) {
2579:        LiveKey k = K_NONE;
2580:        switch ((int)wp) {
2581:        case 'I': k = K_LFWD;   break;
2582:        case 'K': k = K_LBACK;  break;
2583:        case 'J': k = K_LLEFT;  break;
2584:        case 'O': k = K_LRIGHT; break;
2585:        case 'U': k = K_LUP;    break;
2586:        case 'C': k = K_LDOWN;  break;
2587:        case 'T': k = K_LPITUP; break;
2588:        case 'G': k = K_LPITDN; break;
2589:        case 'A': k = K_LYAWL;  break;
2590:        case 'E': k = K_LYAWR;  break;
2591:        default: break;
2592:        }
2593:        if (k != K_NONE) {
2594:            live_action(g_lp_app, k, msg == WM_KEYDOWN ? 1 : 0);
2595:            return 0;
2596:        }
2597:    }
2598:    return DefWindowProcA(hwnd, msg, wp, lp);
```
Only the 10 USER LIGHT keys are routed. **No `case 'Z'` (K_Z), no VK_TAB (K_TAB)** —
Z/Tab fall to `default:` → DefWindowProcA; the engine's K_Z handler
(sh1_main.c:1079-1085 `case K_Z: live_cutscene_toggle(A);`) is unreachable from the
lively window. The comment's stated reason (LP_POSIX_STUB lacks VK_TAB/VK_UP/… defines,
sh1_main.c:2567-2570) does not apply to `'Z'` — a plain letter needing no VK_ define.

The app side CAN deliver keystrokes to the player hwnd
(WinDesktopCore.cs:1226-1242 `RawInput_KeyboardClickRaw` →
`InputUtil.ForwardMessageKeyboard(wallpaper.InputHandle, …)` when
`InputForward == mousekeyboard`; `WallpaperType.sh1 => true` in
WallpaperExtensions.cs:43) — the messages reach lp_wndproc, which then drops Z/Tab.

The W98 engine additions are engine-side only and real (verified at HEAD, absent at W97):
the key-edge repeat filter (sh1_main.c:498-511, `static unsigned char keyHeld[128]; …
if (down && keyHeld[k]) return 0; /* an OS repeat: ignore */`) and the Z default
OPEN.DMS (sh1_main.c:6628-6636, "B4-F7: the documented default is OPEN.DMS … select
OPEN explicitly when present"). But the host pump still never forwards them.

Verdict: **STILL-OPEN** (host-side; the boot log still advertises "Z arms the browser
selection, Tab's CUTSCENES rows pick another" — reachable only on the plain/SDL window,
not the LIVELY_PLAYER window).

### A5-M3 audio device unwired — **STILL-OPEN**

Every audio-device call site is in the SDL window runner only:
```
sh1_main.c:1500:    if (sh1_audio_device_open(44100))            (run_window_sdl)
sh1_main.c:1535:        sh1_audio_tick();      /* W95: the ambient bed top-up (150 ms) */
sh1_main.c:1696:    sh1_audio_device_close();   /* W95: the SDL2 audio device */
```
The LIVELY_PLAYER seam intercepts the window dispatch BEFORE the SDL/win32 runners
(sh1_main.c:3344-3351):
```c
3344:#ifdef LIVELY_PLAYER
3345:    (void)winW; (void)winH;
3346:    return run_window_lively(A, g_lp_glb_path, g_lp_camdat_path,
3347:                             g_lp_input_dir, g_lp_props_path);
3348:#elif defined(_WIN32)
3349:    return run_window_win32(A, winW, winH);
3350:#else
3351:    if (run_window_sdl(A, winW, winH)) return 1;
```
`run_window_lively` (sh1_main.c:2717-3345) contains **zero** `sh1_audio_*` calls
(grep over the range: no `audio` token at all). The boot still arms the bed and prints
the status (sh1_main.c:6861-6865):
```c
6861:        sh1_audio_bed_start(bclass & 2 ? 1 : 0);
6862:        if (audioMute) sh1_audio_mute(1);
…
6864:        sh1_audio_status(astat, (int)sizeof(astat));
6865:        printf("[audio] %s\n", astat);
```
The device path exists in the engine (sh1_audio.c:345-403: dlopen SDL2.dll /
libSDL2-2.0.so.0 → SDL_OpenAudioDevice + SDL_QueueAudio; the JNI getters for the
Android AudioTrack twin) but is never invoked on the lively host path.

The C# host has no audio either — Sh1Wallpaper.cs:163-171:
```csharp
163:        public void SetVolume(int volume)
165:            // silent engine — accepted for contract parity, no-op.
168:        public void SetMute(bool mute)
170:            // silent engine — no-op.
```
(no waveOut/WASAPI/NAudio/AudioTrack anywhere in Sh1Wallpaper.cs).

Verdict: **STILL-OPEN** — the engine parses + mixes the ambient bed ("[audio] PLAYING
…") but the lively wallpaper host never opens an output device; the wallpaper stays silent.

### A5-M4 no crash-recovery watchdog — **STILL-OPEN**

- Sh1Wallpaper.cs Proc_Exited (210-222): logs the exit code, sets IsExited, completes
  the TCSs, disposes the process, fires `Exited` — **no restart**:
```csharp
210:        private void Proc_Exited(object sender, EventArgs e)
212:            Logger.Info($"Sh1{uniqueId}: Process exited with exit code: {process?.ExitCode}");
213:            if (!isInitialized) { … tcsProcessWait.TrySetResult(new InvalidOperationException(…)); }
218:            IsExited = true;
221:            Exited?.Invoke(this, EventArgs.Empty);
```
- The app's only reaction: WinDesktopCore.cs:435-438
```csharp
435:        private void Wallpaper_Exited(object sender, EventArgs e)
437:            RefreshDesktop();
```
  and the creation catch blocks (401-428) log + fire WallpaperError + Dispose — no retry.
- The "watchdog" that exists is the OPPOSITE direction: Lively.Utility.Watchdog/Program.cs:12
  "Kills external application type wallpapers in the event lively main pgm is killed by
  taskmanager/other programs." (Program.cs:54-64: `parentProcess.WaitForExit();` then
  `Process.GetProcessById(item).Kill();` for every watched pid). The sh1 pid IS added
  (WinDesktopCore.cs:332/353/376 `watchdog.Add(pid)`) — registering it for ORPHAN-KILL
  when Lively dies, not for restart when the player dies.
- No `restart`/`watchdog`/retry logic for a crashed sh1 player anywhere in the .cs tree.

Verdict: **STILL-OPEN** (a crashed Lively.Player.Sh1.exe leaves a dead wallpaper until
the user manually re-selects it).

## (e) Delta scope — VERIFIED

`git -C lively diff --name-status df58076f..01062fb9`:
```
M	src/Lively/Lively.Player.Sh1/sh1_anm.c
M	src/Lively/Lively.Player.Sh1/sh1_camdat.c
M	src/Lively/Lively.Player.Sh1/sh1_dms.c
M	src/Lively/Lively.Player.Sh1/sh1_main.c
M	src/Lively/Lively.Player.Sh1/sh1_playback_selfview.c
M	src/Lively/Lively.Player.Sh1/sh1_render.c
M	src/Lively/Lively.Player.Sh1/sh1_tvnoise.c
```
— exactly the 7 engine TUs, nothing else (no assets, no .cs, no zip, no version bump:
LivelyInfo.json "Version": 1 unchanged on disk and in 2.zip). Cross-check: the PoC
src/ delta 0ad09c3..7d77b2e is exactly the same 7 TUs; sh1_fx_pass.c / sh1_lens_flare.c /
sh1_preview.c (+ hud/scene/raster) have NO PoC delta in that range — correctly untouched
in the twin. The rest of the PoC delta (README, tools/, animtests/match/shots deletions,
RUN_CUTSCENE) is PoC-only surface — correctly not ported.

## (f) NEW verified bugs — NONE found

No new defects found in this audit. Notes (not bugs):
1. A5-M2 nuance: `'Z'` needs no VK_ define — the lp_wndproc narrowed-set rationale
   (sh1_main.c:2567-2570) covers VK_TAB/VK_UP/… but not the missing `case 'Z'`.
   A one-line `case 'Z': k = K_Z; break;` (+ a stub `#define VK_TAB 0x09` for Tab)
   would close the flag; the K_Z path and the app-side key forwarding both already work.
2. A5-M1 residual: the first two auto-actor probes remain CWD-relative (harmless on the
   shipped layout — the third probe resolves; a bare-filename --glb boot degrades to the
   graceful no-chara note, which matches the PoC's own behavior, so parity is preserved).

## Verdict table

| Check | Result |
|---|---|
| 6 byte-copy TUs | VERIFIED (all cmp-identical to PoC 7d77b2e; no pre-drift; delta == PoC delta) |
| sh1_main.c 3-way | VERIFIED (11 seams byte-identical, 19 marker lines pre==post, delta == PoC delta 204 lines, 0 grafts, no hunk outside the delta) |
| Parity build | VERIFIED (both md5 122574a469af23c4968f813b4ffd42e6, 0 warnings, byte-identical) |
| A5-M1 | FIXED (GLB-dir auto-actor probe, live-proven on the shipped layout) |
| A5-M2 | STILL-OPEN (lp_wndproc routes only the 10 light keys; no Z/Tab) |
| A5-M3 | STILL-OPEN (audio device only opened in run_window_sdl; lively path silent) |
| A5-M4 | STILL-OPEN (Exited → RefreshDesktop only; the watchdog is an orphan-killer) |
| Delta scope | VERIFIED (exactly the 7 TUs; matches the PoC src/ delta 1:1) |
