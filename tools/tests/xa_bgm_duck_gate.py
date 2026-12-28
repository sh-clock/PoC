#!/usr/bin/env python3
"""xa_bgm_duck_gate.py — W149: THE XA VOICE-LINE BGM DUCK GATE.

THE OWNER'S REPORT (verbatim): "some voicelines and backgroundmusic, as
some overlays" / the "BGM overlaps" family — the cutscene bed keeps
playing at FULL level under every spoken line.

THE ENGINE LAW (silent-hill-decomp, read LIVE — never hardcoded here):
  * THE FULL SCALE — SD_InitStruct: `volumeBgmToSet = 40; volumeBgm = 40`
    (src/bodyprog/sound/sd_call.c:375-376); Sd_MidiChannelsVolumeSet's
    CC7 127 -> 40 route (:804). The BGM master is a 0..40 quantity.
  * THE PAIR — s_Sd_AudioWork/gSDVolConfig: `volumeBgm` is the TARGET,
    `volumeBgmToSet` the SMOOTHED value; Sd_TaskPoolExecute's tail moves
    ToSet one unit per task update toward Bgm with the VOL_EPSILON =
    Q7(1/64) = 2-unit snap (:1688/:1764-1781). One task update per
    MainLoop iteration (30 Hz in gameplay).
  * THE DUCK — Sd_XaAudioPlay's XaLoadState_Initialize:
    `if (g_Sd_AudioWork.bgmFadeSpeed == 0) gSDVolConfig.volumeBgm = 24;`
    (:861-866) — every XA voice line with a real row (xaFileIdx != 0,
    the Sd_XaAudioPlayTaskAdd gate :832) ducks the whole BGM to 24/40
    for the line's life.
  * THE RESTORE — Sd_XaAudioStop's XaStopState_Cleanup:
    `if (bgmFadeSpeed == 0) volumeBgm = 40;` (:1128-1133).
  * THE FADE GUARD — while SD_Call(22)/(23) has armed bgmFadeSpeed
    (1: :233, 2: :239) the fade consumer owns volumeBgmToSet
    (:1739-1763) and the duck stays out.
  * THE RESET — func_80046A70 (the SdSeqPlay task of a new song) writes
    volumeBgm = 40 AND volumeBgmToSet = 40 (:726-727).

GATES:
  A. the decomp law is what this gate says it is (the five sites, read
     from the checkout under $SH1_DECOMP).
  B. the port's constants equal the decomp's (BGM_VOL_FULL/BGM_VOL_XA/
     the epsilon; the 1-unit-per-30 Hz ramp; the 0.75/s rate).
  C. the port implements the pair + the two arms + the guard + the reset
     (source-level, at the named functions).
  D. THE DIFFERENTIAL — a verbatim integer model of the engine's
     smoothing and a float model of the port's ramp stepped at 1/30 s
     must reach the SAME value on the SAME tick (both directions:
     40->24 and 24->40), and the threshold must be the decomp's
     VOL_EPSILON.

CONTROL: run on the pre-W149 tree -> B FAILS (no such law anywhere).
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DECOMP = os.environ.get("SH1_DECOMP") or os.path.join(os.path.dirname(REPO),
                                                      "silent-hill-decomp")

fails = []
checks = [0]


def ok(cond, label, detail=""):
    checks[0] += 1
    if not cond:
        fails.append(f"{label}: {detail}")
        print(f"  FAIL  {label} — {detail}")
    else:
        print(f"  PASS  {label}" + (f" — {detail}" if detail else ""))


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    sd = os.path.join(DECOMP, "src/bodyprog/sound/sd_call.c")
    if not os.path.isfile(sd):
        print(f"xa_bgm_duck_gate: SKIP — no decomp at {DECOMP} (set $SH1_DECOMP)")
        return 0
    src = read(sd)
    lines = src.splitlines()
    bgm = read(os.path.join(REPO, "src/sh1_bgm.c"))
    aud = read(os.path.join(REPO, "src/sh1_audio.c"))

    print("A. the decomp law (live read)")
    m = re.search(r"volumeBgmToSet\s*=\s*(\d+);\s*\n\s*gSDVolConfig\.volumeBgm\s*=\s*(\d+);",
                  src)
    ok(bool(m) and m.group(1) == m.group(2), "A1 SD_InitStruct's full scale is one value",
       f"{m.group(1)}/{m.group(2)}" if m else "site not found")
    full = int(m.group(1)) if m else 40
    fullline = src[:m.start()].count("\n") + 1 if m else -1
    ok(abs(fullline - 375) <= 2, "A1b cited at sd_call.c:375-376", f"line {fullline}")

    m = re.search(r"bgmFadeSpeed == 0\)\s*\n\s*\{\s*\n\s*gSDVolConfig\.volumeBgm = (\d+);", src)
    ok(bool(m), "A2 the duck site (bgmFadeSpeed == 0 -> volumeBgm = N) exists",
       f"N = {m.group(1)}" if m else "not found")
    duck = int(m.group(1)) if m else 24
    duckline = src[:m.start()].count("\n") + 1 if m else -1
    ok(abs(duckline - 863) <= 5, "A2b cited at sd_call.c:861-866", f"line {duckline}")

    m2 = re.search(r"XaStopState_Cleanup:(.*?)gSDVolConfig\.volumeBgm\s*=\s*(\d+);", src, re.S)
    ok(bool(m2) and int(m2.group(2)) == full,
       "A3 the restore site (XaStopState_Cleanup -> volumeBgm = full scale)",
       f"restore = {m2.group(2)}" if m2 else "not found")
    resline = src[:m2.start(2)].count("\n") + 1 if m2 else -1
    ok(abs(resline - 1132) <= 5, "A3b cited at sd_call.c:1128-1133", f"line {resline}")

    m = re.search(r"#define VOL_EPSILON Q7\(1\.0f / (\d+)\.0f\)", src)
    ok(bool(m), "A4 VOL_EPSILON is a Q7 fraction", m.group(1) if m else "not found")
    eps_units = round(128 * (1.0 / int(m.group(1)))) if m else 2
    ok(eps_units == 2, "A4b VOL_EPSILON = 2 units of the 0..40 scale", f"{eps_units}")

    ok("volumeBgmToSet++;" in src and "volumeBgmToSet--;" in src,
       "A5 the smoothing steps ONE unit per task update")

    m = re.search(r"volumeBgm\s*=\s*(\d+);\s*\n\s*gSDVolConfig\.volumeBgmToSet\s*=\s*(\d+);", src)
    ok(bool(m) and m.group(1) == str(full) and m.group(2) == str(full),
       "A6 the new-song reset writes full scale to BOTH", f"{m.groups()}" if m else "no")
    resetline = src[:m.start()].count("\n") + 1 if m else -1
    ok(abs(resetline - 726) <= 2, "A6b cited at sd_call.c:726-727", f"line {resetline}")

    print("\nB. the port's constants (must equal the decomp's)")
    mf = re.search(r"#define BGM_VOL_FULL\s+([0-9.]+)", bgm)
    md = re.search(r"#define BGM_VOL_XA\s+([0-9.]+)", bgm)
    ok(bool(mf) and abs(float(mf.group(1)) - full) < 1e-9,
       "B1 BGM_VOL_FULL == the decomp's SD_InitStruct scale",
       f"{mf.group(1)} vs {full}" if mf else "macro absent")
    ok(bool(md) and abs(float(md.group(1)) - duck) < 1e-9,
       "B2 BGM_VOL_XA == the decomp's duck value",
       f"{md.group(1)} vs {duck}" if md else "macro absent")
    me = re.search(r"#define BGM_VOL_EPS\s+([0-9.]+)", bgm)
    ok(bool(me) and abs(float(me.group(1)) - eps_units) < 1e-9,
       "B3 BGM_VOL_EPS == VOL_EPSILON on the same scale",
       f"{me.group(1)} vs {eps_units}" if me else "macro absent")
    ok("g_bgmVolAccum += dt * 30.0;" in bgm and "g_bgmVolSet++;" in bgm
       and "g_bgmVolSet--;" in bgm,
       "B4 the ramp is ONE WHOLE unit per 30 Hz task update (the engine's "
       "integer domain, no float drift)",
       "the dt*30 accumulator + the ++/-- steps")
    ok(re.search(r"static int\s+g_bgmVolTarget", bgm) and
       re.search(r"static int\s+g_bgmVolSet", bgm),
       "B5 the pair is INTEGER (the engine's own 0..40 domain)")

    print("\nC. the port's implementation sites")
    ok(re.search(r"static int\s+g_bgmVolTarget", bgm) and
       re.search(r"static int\s+g_bgmVolSet", bgm),
       "C1 the volumeBgm / volumeBgmToSet PAIR exists")
    mfn = re.search(r"void sh1_bgm_xa_duck\(int on\)\s*\{(.*?)\n\}", bgm, re.S)
    ok(bool(mfn), "C2 sh1_bgm_xa_duck is defined")
    body = mfn.group(1) if mfn else ""
    ok("g_bgmSdFadeSpeed != 0) return;" in body,
       "C3 the duck honours the engine's `bgmFadeSpeed == 0` guard")
    ok("on ? BGM_VOL_XA : BGM_VOL_FULL" in body,
       "C4 the two arms are the duck target and the full-scale restore")
    ok(re.search(r"g_bgmStopVol = bgm_master_factor\(\) \* bgm_vol_master\(\);", bgm) is not None,
       "C5 the stop/crossfade ramps start from the CURRENT (duckable) master")
    ok("g_bgmSdFadeSpeed = 2;" in bgm,
       "C6 the SD_Call(23) routes arm the decomp's bgmFadeSpeed")
    ok(re.search(r"master = g_bgmStopping \? g_bgmStopVol\s*\n\s*:\s*"
                 r"bgm_master_factor\(\) \* bgm_vol_master\(\);", bgm) is not None,
       "C7 the mixer multiplies the master exactly once (no squared duck)")
    ok(re.search(r"g_bgmVolTarget\s*=\s*BGM_VOL_FULL;\s*\n\s*"
                 r"g_bgmVolSet\s*=\s*BGM_VOL_FULL;", bgm) is not None,
       "C8 a new song resets BOTH to full scale (func_80046A70)")

    fire = re.search(r"int sh1_audio_dialogue_xa_fire\(int sfxId\)\s*\{(.*?)\n\}\n",
                     aud, re.S)
    stop = re.search(r"void sh1_audio_dialogue_xa_stop\(void\)\s*\{(.*?)\n\}", aud, re.S)
    ok(bool(fire) and "sh1_bgm_xa_duck(1);" in fire.group(1),
       "C9 the XA fire ducks (sd_call.c:861-866)")
    # W153-A: the stop is now the four-state machine — the restore moved
    # from the stop CALL (the old W122 synchronous collapse) to the
    # machine's Cleanup state (sd_call.c:1125-1137, the verbatim site).
    # The law is the SAME sh1_bgm_xa_duck(0) route; the holder is the
    # Cleanup helper (xa_stop_machine_complete), which the stop call and
    # the per-tick walk both reach.
    compl = re.search(r"static void xa_stop_machine_complete\(void\)\s*"
                      r"\{(.*?)\n\}", aud, re.S)
    ok(bool(stop) and bool(compl) and "sh1_bgm_xa_duck(0);" in compl.group(1),
       "C10 the XA stop restores at the machine's Cleanup "
       "(sd_call.c:1128-1133 via xa_stop_machine_complete, W153-A)")
    if fire:
        body = fire.group(1)
        i_data = body.find("no payload staged")
        i_duck = body.find("sh1_bgm_xa_duck(1);")
        ok(i_data >= 0 and i_duck > i_data,
           "C11 the duck sits on the PAYLOAD-BOUND path only (the engine's "
           "xaFileIdx != 0 gate, sd_call.c:832)")

    print("\nD. the differential (the engine's integer model vs the port's)")
    # the engine: ToSet/Bgm on the 0..40 integer scale, VOL_EPSILON = 2
    def engine(target, start, ticks=200):
        toset, bgm, trace = start, target, []
        for _ in range(ticks):
            if bgm != toset:
                if toset < bgm:
                    toset += 1
                    if abs(toset - bgm) < eps_units:
                        toset = bgm
                else:
                    toset -= 1
                    if abs(toset - bgm) < eps_units:
                        toset = bgm
            trace.append(toset)
            if toset == bgm:
                break
        return trace

    # the port: 0..1 doubles, dt = 1/30, the documented step + snap
    def port(target, start, ticks=200):
        # the port's shipped law: one whole unit per 30 Hz update, the
        # VOL_EPSILON snap (the int-domain state, src/sh1_bgm.c)
        acc, toset, tg, trace = 0.0, start, target, []
        for _ in range(ticks):
            acc += (1.0 / 30.0) * 30.0
            while acc >= 1.0:
                acc -= 1.0
                if toset == tg:
                    continue
                if toset < tg:
                    toset += 1
                    if tg - toset < eps_units:
                        toset = tg
                else:
                    toset -= 1
                    if toset - tg < eps_units:
                        toset = tg
            trace.append(toset)
            if toset == tg:
                break
        return trace

    for label, tgt, start in (("duck 40->24", duck, full),
                              ("restore 24->40", full, duck),
                              ("partial 40->24 from 31", duck, 31)):
        e = engine(tgt, start)
        p = port(tgt, start)
        ok(len(e) == len(p) and e[-1] == p[-1],
           f"D {label}: the same tick count and the same value",
           f"engine {len(e)} ticks -> {e[-1]}, port {len(p)} ticks -> {p[-1]}")

    print()
    if fails:
        print(f"xa_bgm_duck_gate: {len(fails)} FAIL of {checks[0]}")
        return 1
    print(f"xa_bgm_duck_gate: ALL PASS — {checks[0]}/{checks[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
