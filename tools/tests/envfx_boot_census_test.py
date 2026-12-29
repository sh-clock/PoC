#!/usr/bin/env python3
"""envfx_boot_census_test.py — the W117 envEffects BOOT CENSUS gate.

The owner's demanded content addition (the m31 WeatherFx task 2): the
fire/glass/acid/smoke/drool particle families' BOOT gating must be each
ROOM's OWN law (the GLB EXTRAs' unbiased data + the game's own gating
law), never a default-off/manual switch. This gate asserts the census
line-by-line against the decomp.

THE LAW (verbatim, parsed LIVE — never hardcoded):
  1. src/bodyprog/gfx/env_effects.c:105-231 Map_EffectTexturesLoad — the
     per-mapIdx effect-texture rows at map load:
       NO_VALUE   -> BLD.TIM (the ripple sheet)
       MAP0_S01   -> Glass         while !EventFlag_47 (:130-135)
       MAP1_S02/S03 -> Water      (:137-140)
       MAP1_S05   -> Fire | Ef     (:142-144)
       MAP3_S05   -> Fire          while !EventFlag_284 (:146-151)
       MAP4_S01   -> Fire          while !EventFlag_306 (:153-158)
       MAP4_S05   -> Blood         (:160-162)
       MAP5_S00 / MAP6_S03 -> WaterRefract (:164-167)
     every other overlay -> NO row (effectTexFlags == None -> return).
  2. The family compilation is the overlay's own #include of the
     particle .c (the same per-overlay compile discipline as the weather
     gate, particle.c:64-76):
       glass.c  <- map0_s01_2.c:14  + map7_s01_2.c:23   (MAP0_S01, MAP7_S01)
       fire.c   <- map1_s05.c:61, map3_s05.c:15, map4_s01_2.c:14
       acid.c   <- map4_s03.c:18, map4_s05.c:18
       smoke.c  <- map1_s01.c:19, map6_s04_2.c:27
       drool.c  <- map1_s05.c:63, map1_s06.c:17
  3. The glass BREAK is event-gated, at the event's OWN clock:
       MAP7_S01 func_800D8FF8 (map7_s01_2.c:886-992): the break at step 6
         (:962) after step 4's five beats (D_800E1680 == 5 at :939, the
         Q12(1.4f) stepData reset at :951) and step 5's
         Event_WaitTimer(Q12(2.5f)) (:958) -> W185 (PR #910): on the
         engine's own Q12 frame grid (g_DeltaTime = 136) a beat cycle is
         44 frames (the beat frame's bare ++ sets stepData = 1, then 43
         accumulate frames to exceed Q12(1.4) = 5734: 1 + 43*136 = 5849)
         -- 4*44 + 76 + 1 = 253 ticks (the old 243 was the flat
         seconds-grid 4*1.4 + 2.5 s x 30).
       MAP0_S01 MapEvent_AirScreamerIntroCutscene (map0_s01_events.c:
         577-745): the break at step 15 (:688) after case 0's HEAD START
         g_Cutscene_Timer = Q12(26.0f) (:599 -- W185/PR #910: the old
         derivation started at 0 and overstated by the full 26/15 s) and
         the ramp chain 26->37->52 (+Q12(15)/s, :619/:643), case 6's
         Event_WaitTimer(Q12(0.5f)) (:631 — a DETERMINISTIC wait the
         old flat form omitted), the jump to 53 +
         Event_WaitTimer(Q12(1.5f)) (:651-655), 53->75 (:663), the
         jump to 76 (:675), 76->115 (+Q12(18)/s, :680) — on the engine's
         own Q12 frame grid: ceil(11*4096/2040) + (2048//136+1) +
         ceil(15*4096/2040) + (6144//136+1) + ceil(22*4096/2040) +
         ceil(39*4096/2448) = 23+16+31+46+45+66 = 227 ticks (the old
         206 was the flat seconds-grid); break 2 (:701) at timer 146 =
         +52 ticks (the case-15 -> case-16 FALL-THROUGH).

CHECKS (exit 0 = all PASS):
  E1  the decomp env_effects rows parse LIVE (the 8 mapIdx rows + the
      event-flag gates 47/284/306).
  E2  the overlay family bindings parse LIVE from the #include sites.
  E3  per staged room: the GLB's envEffects block == the decomp row keyed
      by the room's overlay (absent where the decomp has no row).
  E4  per staged room: the player's boot census line for each family
      (enabled/disabled) == the room's own data law:
      fire  = flag contains Fire AND the overlay binds fire.c
      glass = the overlay binds glass.c AND (MAP7_S01 OR flag == Glass)
      acid / smoke / drool = the overlay binds the family's .c
  E5  the ER04FD specifics: glass ENABLED with breaks=1 @ the event tick
      (the LIVE-derived MAP7_S01 clock); fire/acid/smoke/drool disabled.
  E6  the event-clock derivation: the ticks re-derived LIVE from the two
      decomp event sources == the module's constants (253 / 227 / +52),
      and the player's logged glass tick == the derived MAP7_S01 number.
  E7  the ripper's _OVERLAY_ENV_FX table (tools/ipd2gltf.py) == the
      decomp rows (the flag names, the TIM lists, the event gates).

usage: python3 tools/tests/envfx_boot_census_test.py
           [--decomp DIR] (default /home/z/my-project/repos/decomp)
           [--rooms DIR]  (default /home/z/my-project/riptest/e2e)
           [--bin BIN]    (default $FOGPOC_BIN, ./fog_poc, /tmp/wfx/fog_poc)
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DECOMP_CANDIDATES = ["/home/z/my-project/repos/decomp",
                     "/home/z/repos/silent-hill-decomp"]
DEFAULT_ROOMS = "/home/z/my-project/riptest/e2e"

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("       — %s" % detail)
    return bool(ok)


# --------------------------------------------------------------------------
# 1. THE DECOMP LAW, parsed LIVE
# --------------------------------------------------------------------------
ENV_EFFECTS_C = os.path.join("src", "bodyprog", "gfx", "env_effects.c")


def parse_env_effect_rows(decomp):
    """-> {mapIdx: (flags, tim list or None, eventFlag or None)} from
    Map_EffectTexturesLoad's switch (env_effects.c:123-169) LIVE."""
    path = os.path.join(decomp, ENV_EFFECTS_C)
    if not os.path.isfile(path):
        sys.exit("FATAL: env_effects.c not found: %s (use --decomp)" % path)
    text = open(path, encoding="utf-8").read()
    m = re.search(r"void Map_EffectTexturesLoad\(s32 mapIdx\)(.*?)\n    if \(effectTexFlags == EffectTextureFlag_None\)",
                  text, re.S)
    if not m:
        sys.exit("FATAL: Map_EffectTexturesLoad's switch did not parse")
    body = m.group(1)
    rows = {}
    # split the switch into case-groups at each `break;` — a group holds
    # 1+ `case X:` labels, at most one effectTexFlags assignment, and its
    # own EventFlag gate (the fallthrough labels share the row)
    for segm in re.split(r"break;", body)[1:]:
        labels = re.findall(r"case (MapIdx_\w+|NO_VALUE):", segm)
        if not labels:
            continue
        am = re.search(r"effectTexFlags = ([^;]+);", segm)
        ev = re.search(r"EventFlag_(\d+)", segm)
        for idx in labels:
            rows[idx] = (am and am.group(1).strip(), ev and ev.group(1))
    return rows


FLAG_TIMS = {          # env_effects.c:194-227 Fs_QueueStartReadTim per flag
    "EffectTextureFlag_Glass": ["GLASS.TIM"],
    "EffectTextureFlag_WaterRefract": ["DR_WAVE.TIM"],
    "EffectTextureFlag_Water": ["WATER.TIM"],
    "EffectTextureFlag_Fire": ["FIRE.TIM"],
    "EffectTextureFlag_Blood": ["BLOOD.TIM"],
}


def parse_family_bindings(decomp):
    """-> {family: set(overlay)} from the per-overlay #include of the
    particle .c files (the compile discipline verbatim)."""
    fams = {}
    maps_root = os.path.join(decomp, "src", "maps")
    for fam in ("fire", "glass", "acid", "smoke", "drool"):
        ovls = set()
        for dirpath, _dirs, files in os.walk(maps_root):
            for f in files:
                if not f.endswith(".c"):
                    continue
                p = os.path.join(dirpath, f)
                try:
                    t = open(p, encoding="utf-8").read()
                except Exception:
                    continue
                if ('particles/%s.c"' % fam) in t:
                    mo = re.search(r"(map\d+_s\d+)", dirpath)
                    if mo:
                        ovls.add(mo.group(1).upper())
        fams[fam] = ovls
    return fams


def derive_event_ticks(decomp):
    """The two glass-break event clocks, re-derived LIVE from the event
    sources: (map7 tick, map0 tick, pair spacing)."""
    p7 = os.path.join(decomp, "src", "maps", "map7_s01", "map7_s01_2.c")
    t7 = open(p7, encoding="utf-8").read()
    m = re.search(r"void func_800D8FF8\(void\)(.*?)\n\}", t7, re.S)
    if not m:
        return None, None, None
    body = m.group(1)
    beats = re.search(r"D_800E1680 == (\d+)", body)
    gap = re.search(r"Q12\((1\.\d+)f\)\)\s*$", body, re.M)   # the > Q12(1.4) reset
    wait = re.search(r"Event_WaitTimer\(Q12\((2\.\d+)f\)", body)
    if not (beats and gap and wait):
        return None, None, None
    # W185 (PR #910): the engine's own Q12 frame grid (g_DeltaTime =
    # 136): a beat cycle is 44 frames (1 + 43 accumulate frames to
    # exceed Q12(1.4) = 5734; 1 + 43*136 = 5849), the wait takes
    # ceil(wait*4096/136) frames, the case-6 frame is the +1st.
    t = ((int(beats.group(1)) - 1) * 44
         + -(-int(float(wait.group(1)) * 4096) // 136) + 1)
    p0 = os.path.join(decomp, "src", "maps", "map0_s01", "map0_s01_events.c")
    t0 = open(p0, encoding="utf-8").read()
    # the verbatim ramp stations (the anchored literal strings)
    anchors = [
        r"g_Cutscene_Timer = Q12\(26\.0f\);",
        r"MIN\(g_Cutscene_Timer \+ Q12_MULT_PRECISE\(g_DeltaTime, Q12\(15\.0f\)\), Q12\(37\.0f\)\)",
        r"MIN\(g_Cutscene_Timer \+ Q12_MULT_PRECISE\(g_DeltaTime, Q12\(15\.0f\)\), Q12\(52\.0f\)\)",
        r"g_Cutscene_Timer = MAX\(g_Cutscene_Timer, Q12\(53\.0f\)\)",
        r"Event_WaitTimer\(Q12\(0\.5f\), false\)",
        r"Event_WaitTimer\(Q12\(1\.5f\), false\)",
        r"MIN\(g_Cutscene_Timer \+ Q12_MULT_PRECISE\(g_DeltaTime, Q12\(15\.0f\)\), Q12\(75\.0f\)\)",
        r"g_Cutscene_Timer = Q12\(76\.0f\);",
        r"MIN\(g_Cutscene_Timer \+ Q12_MULT_PRECISE\(g_DeltaTime, Q12\(18\.0f\)\), Q12\(115\.0f\)\)",
        r"MIN\(g_Cutscene_Timer \+ Q12_MULT_PRECISE\(g_DeltaTime, Q12\(18\.0f\)\), Q12\(146\.0f\)\)",
    ]
    if not all(re.search(a, t0) for a in anchors):
        return round(t), None, None
    # W208 (the grid re-derivation, the same law as MAP7's 253): every
    # phase counts on the engine's own Q12 frame grid (g_DeltaTime =
    # 136; the ramps advance Q12_MULT_PRECISE(136, Q12(v)) = 2040/2448
    # per tick, the MIN cap lands the >= target on the ceil tick;
    # Event_WaitTimer accumulates g_DeltaTimeRaw into stepData[1] --
    # which every SysWork_StateStepIncrement RESETS, game.h:448-468 --
    # and completes when acc > delay, i.e. delay//136 + 1 frames).
    # Phase by phase (the case-6 Q12(0.5f) wait is a DETERMINISTIC wait
    # the old flat-seconds form omitted):
    #   case 4  26->37 @2040 : ceil(11*4096/2040)  = 23
    #   case 6  wait Q12(0.5): 2048//136 + 1       = 16
    #   case 9  37->52 @2040 : ceil(15*4096/2040)  = 31
    #   case 10 wait Q12(1.5): 6144//136 + 1       = 46
    #   case 12 53->75 @2040 : ceil(22*4096/2040)  = 45
    #   case 14 76->115 @2448: ceil(39*4096/2448)  = 66
    # the phases are contiguous from the chain's tick 0 and each one's
    # completion tick carries the increment -- the case-15 frame IS
    # the sum: 227 (the old 206 was the flat seconds-grid form, 21
    # ticks early).
    def _ramp(a, b, v):
        return -(-((b - a) * 4096) // ((136 * (v * 4096)) >> 12))
    def _wait(sec):
        return int(sec * 4096) // 136 + 1
    secs = (_ramp(26, 37, 15) + _wait(0.5) + _ramp(37, 52, 15)
            + _wait(1.5) + _ramp(53, 75, 15) + _ramp(76, 115, 18))
    # the pair spacing (the GLASS_BREAK2_DTICKS derivation, W208): the
    # timer grows Q12_MULT_PRECISE(g_DeltaTime=136, Q12(18)) = 2448 Q12
    # units per tick; covering the 146-115 = 31-unit span takes
    # ceil(31*4096/2448) = 52 step-16 updates -- and case 15 has NO
    # break (events :688-:697): it FALLS THROUGH into case 16, so update
    # #1 runs on the case-15 fire tick itself, #52 on fire+51, and the
    # step-17 frame (the break) is fire+52 (the old 53 assumed the ramp
    # started the tick AFTER the fire).
    pair = -(-31 * 4096 // 2448)
    return round(t), round(secs), pair


# --------------------------------------------------------------------------
# 2. THE GLB READER + THE PLAYER BOOT
# --------------------------------------------------------------------------
def read_glb_sh1x(path):
    data = open(path, "rb").read()
    magic, _ver, _tot = struct.unpack("<III", data[:12])
    jlen, _jt = struct.unpack("<II", data[12:20])
    j = json.loads(data[20:20 + jlen].decode("utf-8"))
    sc0 = (j.get("scenes") or [{}])[0]
    sh = ((sc0.get("extras") or {}).get("SH1X"))
    if sh is None:
        for n in j.get("nodes", []):
            sh = ((n.get("extras") or {}).get("SH1X"))
            if sh is not None:
                break
    return sh or {}


def player_census(binp, glb, camdat):
    """-> the raw boot stdout (the census lines live in it)."""
    cmd = [binp, "--glb", glb]
    if camdat and os.path.isfile(camdat):
        cmd += ["--camdat", camdat]
    try:
        return subprocess.run(cmd + ["--shot", "t=0,file=/dev/null"],
                             capture_output=True, text=True, timeout=180).stdout
    except Exception as e:
        return ""


def census_state(out, fam):
    m = re.search(r"\[%s\] (enabled|disabled)" % fam, out)
    return m and m.group(1)


# --------------------------------------------------------------------------
# 3. THE GATE
# --------------------------------------------------------------------------
STAGED = ["THRF9FD", "SU0203", "ER04FD", "DR01FE",
          # W130: the e2e corpus's OWN acid + second-fire rooms — the
          # staged set now covers every family the local rooms carry
          # (SPU0401 = MAP4_S03 the ACID binding; HU00FC = MAP3_S05 the
          # eventFlag-284 FIRE row — both verified against the LIVE decomp
          # rows + the player census below, exactly like the four above).
          "SPU0401", "HU00FC"]
IDX_TO_OVERLAY = {                      # include/bodyprog/map/map.h:26-68
    "MapIdx_MAP0_S01": "MAP0_S01", "MapIdx_MAP1_S02": "MAP1_S02",
    "MapIdx_MAP1_S03": "MAP1_S03", "MapIdx_MAP1_S05": "MAP1_S05",
    "MapIdx_MAP3_S05": "MAP3_S05", "MapIdx_MAP4_S01": "MAP4_S01",
    "MapIdx_MAP4_S05": "MAP4_S05", "MapIdx_MAP5_S00": "MAP5_S00",
    "MapIdx_MAP6_S03": "MAP6_S03",
}


def expected_row(overlay, decomp_rows):
    """The envEffects row the decomp law gives the overlay's rooms
    (None = no row -> the block must be absent)."""
    for idx, (flag, ev) in decomp_rows.items():
        if IDX_TO_OVERLAY.get(idx) == overlay:
            return (flag, ev)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decomp", default=None)
    ap.add_argument("--rooms", default=DEFAULT_ROOMS)
    ap.add_argument("--bin", dest="binp", default=None)
    args = ap.parse_args()
    decomp = args.decomp or next(
        (c for c in DECOMP_CANDIDATES
         if os.path.isdir(os.path.join(c, "src", "maps"))),
        DECOMP_CANDIDATES[0])
    binp = (args.binp or os.environ.get("FOGPOC_BIN")
            or (os.path.join(REPO, "fog_poc")
                if os.path.isfile(os.path.join(REPO, "fog_poc")) else None)
            or "/tmp/wfx/fog_poc")

    print("== E1: the decomp Map_EffectTexturesLoad rows (parsed LIVE) ==")
    rows = parse_env_effect_rows(decomp)
    for idx, (flag, ev) in sorted(rows.items()):
        print("    %-16s %-42s eventFlag=%s" % (idx, flag, ev or "-"))
    doc = {"MapIdx_MAP0_S01": ("EffectTextureFlag_Glass", "47"),
           "MapIdx_MAP1_S02": ("EffectTextureFlag_Water", None),
           "MapIdx_MAP1_S03": ("EffectTextureFlag_Water", None),
           "MapIdx_MAP1_S05": ("EffectTextureFlag_Fire | EffectTextureFlag_Ef", None),
           "MapIdx_MAP3_S05": ("EffectTextureFlag_Fire", "284"),
           "MapIdx_MAP4_S01": ("EffectTextureFlag_Fire", "306"),
           "MapIdx_MAP4_S05": ("EffectTextureFlag_Blood", None),
           "MapIdx_MAP5_S00": ("EffectTextureFlag_WaterRefract", None),
           "MapIdx_MAP6_S03": ("EffectTextureFlag_WaterRefract", None)}
    bad = [k for k, v in doc.items() if rows.get(k) != v]
    check("E1: the 9 documented rows parse verbatim (the flags + the 47/"
          "284/306 gates, env_effects.c:123-169)", not bad,
          "; ".join("%s -> %s (expected %s)" % (k, rows.get(k), doc[k])
                    for k in bad))

    print("")
    print("== E2: the overlay family bindings (the #include sites) ==")
    fams = parse_family_bindings(decomp)
    for f in ("fire", "glass", "acid", "smoke", "drool"):
        print("    %-6s <- %s" % (f, " ".join(sorted(fams[f])) or "(none)"))
    docf = {"fire": {"MAP1_S05", "MAP3_S05", "MAP4_S01"},
            "glass": {"MAP0_S01", "MAP7_S01"},
            "acid": {"MAP4_S03", "MAP4_S05"},
            "smoke": {"MAP1_S01", "MAP6_S04"},
            "drool": {"MAP1_S05", "MAP1_S06"}}
    badf = [f for f in docf if fams.get(f) != docf[f]]
    check("E2: the 5 families bind exactly the documented overlays (the "
          "#include compile discipline)", not badf,
          "; ".join("%s -> %s (expected %s)"
                    % (f, sorted(fams.get(f, [])), sorted(docf[f]))
                    for f in badf))

    print("")
    print("== E6 (first half): the glass event clocks re-derived LIVE ==")
    t7, t0, pair = derive_event_ticks(decomp)
    print("    MAP7_S01 (the Nowhere window): %s ticks" % t7)
    print("    MAP0_S01 (the cafe): %s ticks; break2 +%s" % (t0, pair))
    check("E6a: the decomp event sources derive the module's ticks "
          "(253 / 227 / +52)",
          t7 == 253 and t0 == 227 and pair == 52,
          "derived %s / %s / +%s — the decomp event text drifted vs the "
          "sh1_glass.c W185/W208 constants (PR #910 / the grid "
          "re-derivation)" % (t7, t0, pair))

    print("")
    print("== E3/E4/E5: the staged rooms' census ==")
    camdat = os.path.join(args.rooms, "camdat.json")
    for room in STAGED:
        glb = os.path.join(args.rooms, room + ".glb")
        if not os.path.isfile(glb):
            check("E3/%s: staged" % room, False, glb)
            continue
        sh = read_glb_sh1x(glb)
        env = sh.get("env") or {}
        ef = sh.get("envEffects")
        ov = env.get("overlay")
        # E3: the GLB envEffects block == the decomp row for the overlay
        exp = expected_row(ov, rows)
        if exp is None:
            check("E3/%s (%s): NO envEffects block (the decomp switch has "
                  "no row)" % (room, ov), ef is None,
                  "the GLB carries %r" % (ef,))
        elif exp[0] is None:
            check("E3/%s (%s): the decomp row carries no effect flag"
                  % (room, ov), True)
        else:
            flag_s = exp[0].replace("EffectTextureFlag_", "") \
                             .replace(" | EffectTextureFlag_", "|")
            tims = FLAG_TIMS.get(exp[0]) or \
                (["FIRE.TIM", "EF.TIM"]
                 if exp[0].startswith("EffectTextureFlag_Fire |") else None)
            ok = (ef is not None
                  and ef.get("effectTexFlag") == flag_s
                  and (ef.get("tim") == tims or ef.get("tim") in tims)
                  and (str(ef.get("eventFlag") or "") == (exp[1] or "")))
            check("E3/%s (%s): envEffects {flag=%s, tim=%s, eventFlag=%s} "
                  "== the decomp row" % (room, ov, flag_s, tims, exp[1]),
                  ok, "the GLB carries %r" % (ef,))
        # E4: the census states == the room's own data law
        out = player_census(binp, glb, camdat)
        fl = (ef or {}).get("effectTexFlag") or ""
        want = {
            "fire": ("Fire" in fl) and ov in fams["fire"],
            "glass": (ov in fams["glass"]) and
                     (ov == "MAP7_S01" or fl == "Glass"),
            "acid": ov in fams["acid"],
            "smoke": ov in fams["smoke"],
            "drool": ov in fams["drool"],
        }
        for fam, want_on in want.items():
            got = census_state(out, fam)
            check("E4/%s/%s: %s" % (room, fam,
                                     "enabled" if want_on else "disabled"),
                  got == ("enabled" if want_on else "disabled"),
                  "the census line says %r (overlay=%s, flag=%r)"
                  % (got, ov, fl or "(absent)"))
        # E5: the ER04FD glass event tick
        if room == "ER04FD":
            m = re.search(r"\[glass\] enabled .*breaks=(\d+) @tick (\d+)", out)
            check("E5/ER04FD: glass enabled with breaks=1 @ the EVENT tick "
                  "%d (the func_800D8FF8 clock)" % (t7 or 253),
                  m is not None and int(m.group(1)) == 1
                  and int(m.group(2)) == (t7 or 253),
                  "the census line says %r" % (m and m.group(0)))

    print("")
    print("== E7: the ripper's _OVERLAY_ENV_FX == the decomp rows ==")
    rip = os.path.join(REPO, "tools", "ipd2gltf.py")
    rtext = open(rip, encoding="utf-8").read()
    m = re.search(r"_OVERLAY_ENV_FX = \{(.*?)\n\}", rtext, re.S)
    bad7 = []
    if not m:
        check("E7: the ripper table parses", False, "_OVERLAY_ENV_FX")
    else:
        for om in re.finditer(r'"(MAP\d+_S\d+)":\s*\("([^"]+)",\s*\[([^\]]*)\],\s*(\w+)\)', m.group(1)):
            ov, flag, tims, ev = om.group(1), om.group(2), om.group(3), om.group(4)
            flag_s = flag.replace("EffectTextureFlag_", "")
            ev = None if ev == "None" else re.sub(r"\D", "", ev)
            exp = expected_row(ov, rows)
            exp_flag = exp and exp[0].replace("EffectTextureFlag_", "") \
                                     .replace(" | ", "|")
            exp_ev = exp and exp[1]
            if flag_s != exp_flag or (ev or None) != (exp_ev or None):
                bad7.append("%s: ripper (%s, ev=%s) vs decomp (%s, ev=%s)"
                            % (ov, flag_s, ev, exp_flag, exp_ev))
        check("E7: the ripper's _OVERLAY_ENV_FX rows == the decomp "
              "Map_EffectTexturesLoad rows (flags + event gates)",
              not bad7, "; ".join(bad7))

    print("")
    failed = [r for r in RESULTS if not r[1]]
    print("ENVFX BOOT CENSUS TEST: %d checks, %d pass, %d fail"
          % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("FAILURES:")
        for n, _ok, d in failed:
            print("  - %s — %s" % (n, d))
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
