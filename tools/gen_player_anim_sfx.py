#!/usr/bin/env python3
"""gen_player_anim_sfx.py — W197: the PLAYER per-keyframe anim-SFX law table.

THE LAW (silent-hill-decomp, src/bodyprog/player/player_control.c:817-878,
func_80071620 — VERBATIM):

    bool func_80071620(u32 animStatus, s_SubCharacter* player,
                       s32 keyframeIdx, e_SfxId sfxId)
    {
        if (player->model.anim.status != animStatus)                // :819
            return false;
        if (player->model.anim.keyframeIdx >= keyframeIdx)          // :824
        {
            if (PLAYER_PROPS().flags & PlayerFlag_SfxActive)        // :826
                return false;
            switch (sfxId) { <the volume arms> }                    // :831-865
            PLAYER_PROPS().flags |= PlayerFlag_SfxActive;           // :867
            return true;
        }
        PLAYER_PROPS().flags &= ~PlayerFlag_SfxActive;              // :872
        return false;
    }

PlayerFlag_SfxActive = 1 << 13 (include/bodyprog/player/player.h:47 — the
PLAYER_PROPS().flags word; ONE latch bit shared by EVERY site, cleared only
by a below-the-mark tick of the SELECTED arm's own mark).

THE VOLUME ARMS (player_control.c:831-865 — parsed, never hand-copied):
    Sfx_Stumble0/Unk1316/Unk1318/Unk1319/Stumble1 -> 0x80, None, f10C=0x40
    Sfx_Unk1283                                   -> 0xC8, NoDistAtten, f10C=0
    Sfx_Unk1628                                   -> 0x40, Mono,  (no f10C)
    Sfx_Unk1626                                   -> 0xFF, Mono,  (no f10C)
    Sfx_Unk1638                                   -> 0xFF, NoDistAtten, (no f10C)
    default (HarryHeavyBreath/DoorJammed/...)     -> 0x40, NoDistAtten, f10C=0
(SfxFlag_None=0, Mono=1<<0, NoDistAtten=1<<1, include/bodyprog/sound/sfx.h:9-12.)

THE CALL SITES — 24, in TWO families:

  A. THE GAMEPLAY HALF (8 sites, player_control.c — NOT cutscene-reachable):
     Player_Update runs the LogicUpdate half ONLY under
     !g_Player_DisableControl (player_control.c:909-911 -> Player_LogicUpdate,
     whose PlayerState_Unk36 (:2284/:2288) and PlayerState_Death (:2316/:2320)
     cases call func_80071620) and Player_UpperBodyUpdate (:2705/:2709/:2716/
     :2723 — called ONLY from Player_LogicUpdate:1394).  A cutscene FREEZES
     control at its driver's case 0 (Player_ControlFreeze, player.c:245-293 —
     g_Player_DisableControl = true, :257), so during every DMS cutscene the
     func_B8 branch (:913-915) runs INSTEAD — the 8 sites are gameplay-only
     (hurt-react groans, the death rattle, the stumble grunts, the exhausted
     heavy breath).  The port has no gameplay player-control loop; these rows
     are censused (JSON + the header's documentation array) but NOT wired.

  B. THE CUTSCENE HALF (16 sites, include/maps/common/shared/
     sharedFunc_800CDAA8_0_s02.h — the func_B8 the frozen player runs, wired
     as .func_B8 by every map overlay header — e.g. map6_s04/header.c:91):
     the function's SECOND `switch (PLAYER_EXTRA().state)` (the per-state SFX
     switch, after Collision_SurfaceGet/Player_FootstepSfxGet :1751-1752)
     calls func_80071620 once per tick (its own if/else ladder picks the one
     arm) in 10 states, each compiled only under the map's own
     `#ifdef HAS_PlayerState_<N>` guard (include/maps/<map>/<map>.h):

       MAP0_S01: Unk76 (:1821/:1825), Unk93 (:1878)
       MAP1_S02: Unk97 (:1911)
       MAP4_S01: Unk118 (:2002)
       MAP5_S02: Unk165 (:2370)
       MAP6_S04: Unk149 (:2153/:2159/:2168/:2172), Unk150 (:2190),
                 Unk151 (:2217/:2221), Unk162 (:2356 — the #else arm),
                 Unk170 (:2431)
       MAP7_S03: Unk162 (:2354 — the #ifdef MAP7_S03 arm; the case's
                 keyframeIdx base is the map's own KEYFRAME_PlayerState_
                 Unk162 837 override, map7/map7_s03.h:30, vs the 1237
                 default, sharedFunc_800CDAA8_0_s02.h:62-68)

     The kf marks are `keyframeIdx + N` on the case's OWN base (the FIRST
     switch's `keyframeIdx = <base>;` for the same state).  The sites' extra
     gates, all parsed verbatim: the ANIM_STATUS_IS_ACTIVE(status) wrap
     (:1817/:1876/:2000/:2213/:2351), the `kf < base+N` if/else ladders
     (:1819/:2151/:2157/:2166) and the `(base+N) >= kf` form (:2215).
     NOTE the `Q12(0.4f)` sfxId args (:2159/:2190) ARE Sfx_Unk1638
     (TO_FIXED(0.4f,12) = (s32)1638.4 = 1638, fixed_point.h:30-31/:311-312).

The cutscene-reachable corpus subset (the drivers' PLAYER SetState rows,
driver_semantics.json -> the decomp drivers verified live): CAFE 76/93
(map0_s01_events.c:287/:380), AQSH1 118 (map4_s01_2.c:416), AMUSE1 151/170
(map6_s04_2.c:2555/:2487), AMUSE2 149/150 (:2812/:2848), PARK-3 162
(MapEvent_CutsceneCybilDeath, map6_s04_2.c:2340), LAST5 162 (func_800E7380,
map7_s03_3.c:7155).  Unk97 (MAP1_S02) and Unk165 (MAP5_S02) have NO corpus
driver row (rows kept, corpus=0 — the no-false-positives law).

Writes tools/player_anim_sfx.json + src/sh1_player_anim_sfx.h.
--check compares instead of writing.  Env: SH1_DECOMP (the decomp root).
The drift discipline: the site census is asserted (8 + 16 = 24, the exact
per-state arms) — a decomp edit that moves a site FAILS the regen loudly.
"""
import json
import logging
import os
import re
import subprocess
import sys

log = logging.getLogger("gen_player_anim_sfx")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def _log_setup(argv):
    lvl, kept = logging.WARNING, []
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
        elif a == "--check":
            continue
        else:
            kept.append(a)
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")
    return kept


_argv = _log_setup(sys.argv[1:])
DEC = (_argv[0] if len(_argv) > 0 else
       os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/silent-hill-decomp"))
# NOTE: --check must be read from the RAW argv — _log_setup filters it out of
# _argv, so `"--check" in _argv` could never be true (the dead-agent bug).
CHECK = "--check" in sys.argv

PLAYER_CONTROL = os.path.join(DEC, "src/bodyprog/player/player_control.c")
SHARED = "include/maps/common/shared/sharedFunc_800CDAA8_0_s02.h"
SHARED_PATH = os.path.join(DEC, SHARED)
SFX_IDS_H = os.path.join(DEC, "include/bodyprog/sound/sfx_ids.h")
SFX_H = os.path.join(DEC, "include/bodyprog/sound/sfx.h")
MAPS_INC = os.path.join(DEC, "include/maps")

# the drift discipline — the decomp's own census (re-derived at every run)
EXPECT_GAMEPLAY_SITES = 8     # player_control.c
EXPECT_CUTSCENE_SITES = 16    # sharedFunc_800CDAA8_0_s02.h (over all overlays)
EXPECT_VOLUME_ARMS = 6        # the switch(sfxId) classes (5 named + default)

CALL = re.compile(r"func_80071620\s*\(")
CASE = re.compile(r"^\s*case\s+(PlayerState_\w+|PlayerUpperBodyState_\w+):\s*$")
KF_BASE = re.compile(r"^\s*keyframeIdx\s*=\s*(\d+)\s*;$")
IF_HEAD = re.compile(r"^\s*if\s*\((.*)\)\s*$")
ELSE_LINE = re.compile(r"^\s*else\s*$")
BRACE_OPEN = re.compile(r"^\s*\{\s*$")
BRACE_CLOSE = re.compile(r"^\s*\}\s*$")
COND_ACTIVE = "ANIM_STATUS_IS_ACTIVE(player->model.anim.status)"
COND_KF_LT = re.compile(r"player->model\.anim\.keyframeIdx\s*<\s*"
                        r"\(?keyframeIdx \+ (\d+)\)?")
COND_BASE_GE = re.compile(r"\(keyframeIdx \+ (\d+)\)\s*>=\s*"
                          r"player->model\.anim\.keyframeIdx")
CALL_ARGS = re.compile(
    r"func_80071620\(player->model\.anim\.status, player, "
    r"(keyframeIdx(?: \+ (\d+))?), (Sfx_\w+|Q12\(0\.4f\))\)")

SFX_OF_Q12 = "Sfx_Unk1638"   # TO_FIXED(0.4f, 12) = (s32)1638.4 = 1638


def sfx_enum_ids():
    """{Sfx_Name: id} from sfx_ids.h (Sfx_Base = 1280, sfx_ids.h:7)."""
    out, base = {}, 1280
    for ln in open(SFX_IDS_H, errors="replace"):
        m = re.match(r"^\s*Sfx_Base\s*=\s*(\d+)\s*,", ln)
        if m:
            base = int(m[1])
            out["Sfx_Base"] = base
            continue
        m = re.match(r"^\s*(Sfx_\w+)\s*=\s*Sfx_Base\s*\+\s*(0x[0-9A-Fa-f]+|\d+)\s*,", ln)
        if m:
            out[m[1]] = base + int(m[2], 0)
            continue
        m = re.match(r"^\s*(Sfx_\w+)\s*=\s*(\d+)\s*,", ln)
        if m:
            out[m[1]] = int(m[2])
    return out


def sfx_flags():
    """{SfxFlag_Name: bits} from sfx.h (:9-12)."""
    out = {}
    for ln in open(SFX_H, errors="replace"):
        m = re.match(r"^\s*(SfxFlag_\w+)\s*=\s*([^,]+),", ln)
        if m:
            val = m[2].strip()
            b = re.match(r"1\s*<<\s*(\d+)$", val)
            out[m[1]] = 0 if val == "0" else (1 << int(b[1]) if b else None)
    return out


# ---------------------------------------------------------------- A. the law
def parse_the_gate():
    """func_80071620's own body (player_control.c:817-878): the volume arms."""
    lines = open(PLAYER_CONTROL, errors="replace").read().split("\n")
    start = next((i for i, ln in enumerate(lines)
                  if re.match(r"^bool func_80071620\(", ln)), None)
    if start is None:
        raise SystemExit("func_80071620 not found in " + PLAYER_CONTROL)
    depth, body = 0, []
    for i in range(start, len(lines)):
        body.append((i + 1, lines[i]))
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0 and i > start:
            break
    arms, cur = [], None
    for n, ln in body:
        m = re.match(r"\s*(?:case (Sfx_\w+):|default:)\s*$", ln)
        if m:
            # consecutive labels fall through into ONE arm (the group —
            # `default:` itself leads its own group, player_control.c:859-861)
            if m[1] and cur is not None and cur["vol"] is None:
                cur["labels"].append(m[1])
                cur["lines"].append(n)
                continue
            cur = {"labels": [m[1]] if m[1] else ["default:"],
                   "vol": None, "flag": None, "f10c": None, "lines": [n]}
            arms.append(cur)
            continue
        if cur is None:
            continue
        cur["lines"].append(n)
        m = re.search(r"Sfx_WithFlagsPlay\(sfxId, &player->position, "
                      r"(0x[0-9A-Fa-f]+|\d+), (SfxFlag_\w+)\)", ln)
        if m:
            cur["vol"], cur["flag"] = int(m[1], 0), m[2]
        m = re.search(r"player->properties\.player\.field_10C"
                      r"\s*=\s*(0x[0-9A-Fa-f]+|\d+);", ln)
        if m:
            cur["f10c"] = int(m[1], 0)
    return arms, body[0][0]


def parse_volume_arms():
    arms, gate_line = parse_the_gate()
    flags = sfx_flags()
    if len(arms) != EXPECT_VOLUME_ARMS:
        raise SystemExit("volume switch: %d arms (expected %d)"
                         % (len(arms), EXPECT_VOLUME_ARMS))
    rows = []
    for a in arms:
        if a["vol"] is None or a["flag"] is None:
            raise SystemExit("arm without the play call: %r" % (a,))
        rows.append({
            "sfxIds": a["labels"], "volQ8": a["vol"],
            "flags": flags[a["flag"]], "flagName": a["flag"],
            "field10C": a["f10c"] if a["f10c"] is not None else -1,
            "cite": "%s:%d-%d" % (os.path.basename(PLAYER_CONTROL),
                                  a["lines"][0], a["lines"][-1]),
        })
    return rows, gate_line


# ------------------------------------------------- B. the gameplay 8 sites
def _logic_arm(lines, i):
    """the `(time + N) >= kf` branch arm for a LogicUpdate call: 0 = the if
    arm (the early mark), 1 = the else arm (the late mark)."""
    for k in range(i - 1, max(0, i - 14), -1):
        if re.search(r"\(g_MapOverlayHdr\.field_38\[D_800AF220\]\.time \+ \d+\)"
                     r"\s*>=\s*player->model\.anim\.keyframeIdx", lines[k]):
            return 0
        if ELSE_LINE.match(lines[k]):
            return 1
    return -1


def parse_gameplay_sites():
    """the 8 player_control.c calls (the !DisableControl half)."""
    lines = open(PLAYER_CONTROL, errors="replace").read().split("\n")
    sites, fn, state = [], None, None
    for i, ln in enumerate(lines):
        m = re.match(r"^(?:void|bool|s32|int) (\w+)\(", ln)
        if m:
            fn, state = m[1], None
        m = CASE.match(ln)
        if m:
            state = m[1]
        if not CALL.search(ln):
            continue
        if re.match(r"^bool func_80071620\(", ln):
            continue    # the definition itself, not a call site
        n = i + 1
        if fn == "Player_LogicUpdate":
            mark = re.search(
                r"func_80071620\(player->model\.anim\.status, player, "
                r"g_MapOverlayHdr\.field_38\[D_800AF220\]\.time \+ (\d+), "
                r"(Sfx_\w+)\)", ln)
            if not mark:
                raise SystemExit("LogicUpdate site %d: unparseable" % n)
            sites.append({
                "family": "gameplay", "fn": fn, "state": state,
                "status": -1, "base": -1, "markOff": int(mark[1]),
                "markIsRuntimeBase": 1, "sfx": mark[2],
                "activeGate": 1, "branch": "runtime-time",
                "branchArm": _logic_arm(lines, i),
                "cite": "src/bodyprog/player/player_control.c:%d" % n,
            })
        elif fn == "Player_UpperBodyUpdate":
            mark = re.search(
                r"func_80071620\((\d+), player, (\d+), "
                r"(Sfx_\w+|stumbleSfxId)\)", ln)
            if not mark:
                raise SystemExit("UpperBody site %d: unparseable" % n)
            sites.append({
                "family": "gameplay", "fn": fn, "state": state,
                "status": int(mark[1]), "base": 0,
                "markOff": int(mark[2]), "markIsRuntimeBase": 0,
                "sfx": mark[3],
                "activeGate": 0, "branch": "none", "branchArm": 0,
                "sfxIsFloorTypePick": 1 if mark[3] == "stumbleSfxId" else 0,
                "cite": "src/bodyprog/player/player_control.c:%d" % n,
            })
        else:
            raise SystemExit("func_80071620 call in unexpected fn %s:%d"
                             % (fn, n))
    if len(sites) != EXPECT_GAMEPLAY_SITES:
        raise SystemExit("gameplay sites: %d (expected %d)"
                         % (len(sites), EXPECT_GAMEPLAY_SITES))
    return sites


# ------------------------------------------------ C. the cutscene 16 sites
def site_overlays():
    """{overlay: [PlayerState names with a site case]} from the map headers
    (the shared function's cases are compiled per map under the map header's
    own `#define HAS_PlayerState_<N>` guards)."""
    site_states = ["Unk76", "Unk93", "Unk97", "Unk118", "Unk149", "Unk150",
                   "Unk151", "Unk162", "Unk165", "Unk170"]
    ov_states = {}
    for grp in sorted(os.listdir(MAPS_INC)):
        d = os.path.join(MAPS_INC, grp)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".h"):
                continue
            ov, has = f[:-2].upper(), []
            for ln in open(os.path.join(d, f), errors="replace"):
                m = re.match(r"#define\s+HAS_PlayerState_(\w+)", ln)
                if m and m[1] in site_states:
                    has.append("PlayerState_" + m[1])
            if has:
                ov_states[ov] = sorted(set(has))
    return ov_states


def preprocessed(overlay):
    """both state switches of the shared function as `overlay` compiles it:
    ({state: [(line, text)]} for switch #1, the same for switch #2 — the
    gen_player_state_map.preprocessed form, extended to both switches)."""
    m = overlay.lower()
    hdr = open(f"{DEC}/include/decomp/version.h").read() + "\n" + \
        open(f"{DEC}/include/maps/{m.split('_')[0]}/{m}.h").read()
    src = open(SHARED_PATH).read()
    text = "\n".join(l for l in hdr.split("\n") if not re.match(r"\s*#\s*include", l))
    text += '\n#line 1 "shared"\n' + "\n".join(
        "" if re.match(r"\s*#\s*include", l) else l for l in src.split("\n"))
    out = subprocess.run([os.environ.get("CC", "cc"), "-E", "-x", "c", "-undef",
                          "-nostdinc", "-DVER_USA", f"-D{overlay}", "-"], input=text,
                         capture_output=True, text=True, check=True).stdout
    line, switches, cur, seen = 0, [{}, {}], None, 0
    for l in out.split("\n"):
        k = re.match(r'# (\d+) "shared"', l)
        if k:
            line = int(k[1]) - 1
            continue
        line += 1
        if re.match(r"\s*switch \(.*\.state\)|\s*switch \(PLAYER_EXTRA", l):
            if seen < 2:
                seen += 1
                cur = None
            continue
        if seen not in (1, 2):
            continue
        c = re.match(r" {8}case (PlayerState_\w+):", l)
        if c:
            cur = switches[seen - 1].setdefault(c[1], [])
        elif re.match(r" {8}default:", l):
            cur = None
        elif cur is not None:
            cur.append((line, l))
    return switches


def _cond_kind(text):
    """(kind, arg) of one if-header: 'active' / 'kf_lt' / 'base_ge' / 'other'."""
    if COND_ACTIVE in text:
        return "active", -1
    m = COND_KF_LT.search(text)
    if m:
        return "kf_lt", int(m[1])
    m = COND_BASE_GE.search(text)
    if m:
        return "base_ge", int(m[1])
    return "other", -1


def _block_span(lines, i):
    """lines[i] is `{`; the index of its matching `}` line."""
    depth = 0
    for k in range(i, len(lines)):
        depth += lines[k][1].count("{") - lines[k][1].count("}")
        if depth == 0:
            return k
    return len(lines) - 1


def _walk(lines, path, out):
    """the statement walk: collect every func_80071620 call with the FULL
    if/else path (the ladder's own conditions) that reaches it."""
    i = 0
    while i < len(lines):
        n, ln = lines[i]
        m = IF_HEAD.match(ln)
        if m and i + 1 < len(lines) and BRACE_OPEN.match(lines[i + 1][1]):
            kind, arg = _cond_kind(m[1])
            end = _block_span(lines, i + 1)
            step = [("active", -1, 1)] if kind == "active" else (
                [(kind, arg, 1)] if kind != "other" else [])
            # the `if (func_80071620(...) != false)` wrapper: the call IS
            # the condition — it fires on the path as-is (the != false only
            # gates the vibration inside, sharedFunc :2159/:2190)
            mm = CALL_ARGS.search(m[1])
            if mm:
                out.append({"line": n,
                            "markOff": int(mm[2]) if mm[2] else 0,
                            "sfx": SFX_OF_Q12 if mm[3].startswith("Q12")
                            else mm[3],
                            "path": list(path)})
            _walk(lines[i + 2:end], path + step, out)
            i = end + 1
            # the else arm (a bare `else` line + its own block)
            if i < len(lines) and ELSE_LINE.match(lines[i][1]):
                if i + 1 < len(lines) and BRACE_OPEN.match(lines[i + 1][1]):
                    end2 = _block_span(lines, i + 1)
                    step = [("active", -1, 0)] if kind == "active" else (
                        [(kind, arg, 0)] if kind != "other" else [])
                    _walk(lines[i + 2:end2], path + step, out)
                    i = end2 + 1
                else:
                    i += 1
            continue
        # the `if (func_80071620(...) != false)` wrapper form: the call IS
        # the condition — it fires on the path as-is (the != false only
        # gates the vibration that follows, sharedFunc :2159/:2190)
        if m and CALL_ARGS.search(m[1]):
            mm = CALL_ARGS.search(m[1])
            out.append({"line": n, "markOff": int(mm[2]) if mm[2] else 0,
                        "sfx": SFX_OF_Q12 if mm[3].startswith("Q12") else mm[3],
                        "path": list(path)})
            i += 1
            continue
        mm = CALL_ARGS.search(ln)
        if mm:
            out.append({"line": n, "markOff": int(mm[2]) if mm[2] else 0,
                        "sfx": SFX_OF_Q12 if mm[3].startswith("Q12") else mm[3],
                        "path": list(path)})
        i += 1


def parse_cutscene_sites(ov_states):
    sites = []
    for ov, states in sorted(ov_states.items()):
        sw1, sw2 = preprocessed(ov)
        for st in states:
            base = next((int(m[1]) for n, l in sw1.get(st, [])
                         for m in [KF_BASE.match(l)] if m), None)
            body = sw2.get(st, [])
            if base is None:
                raise SystemExit("%s %s: no keyframeIdx base in switch 1"
                                 % (ov, st))
            found = []
            _walk([x for x in body if x[1].strip()], [], found)
            for f in found:
                active = any(k == "active" and s for k, a, s in f["path"])
                conds = [(k, a, s) for k, a, s in f["path"]
                         if k in ("kf_lt", "base_ge")]
                sites.append({
                    "family": "cutscene", "overlay": ov, "state": st,
                    "base": base, "markOff": f["markOff"], "sfx": f["sfx"],
                    "activeGate": 1 if active else 0,
                    "conds": [list(c) for c in conds],
                    "cite": "%s:%d" % (SHARED, f["line"]),
                })
    if len(sites) != EXPECT_CUTSCENE_SITES:
        raise SystemExit("cutscene sites: %d (expected %d)"
                         % (len(sites), EXPECT_CUTSCENE_SITES))
    return sites


# ------------------------------------------------------------ D. emit
def main():
    vol, gate_line = parse_volume_arms()
    ids = sfx_enum_ids()
    game = parse_gameplay_sites()
    ov_states = site_overlays()
    cut = parse_cutscene_sites(ov_states)

    # the corpus reachability (driver_semantics.json charaStates, PLAYER)
    reach = set()
    try:
        D = json.load(open(os.path.join(HERE, "driver_semantics.json")))["drivers"]
        for name, d in sorted(D.items()):
            for r in d.get("charaStates", []):
                if r.get("target") == "PLAYER" and r.get("state") is not None:
                    reach.add((r["overlay"], int(r["state"])))
    except (OSError, KeyError):
        log.warning("driver_semantics.json unreadable — reachability unknown")
    for s in cut:
        st = int(s["state"].replace("PlayerState_Unk", ""))
        s["corpusDriver"] = 1 if (s["overlay"], st) in reach else 0
        s["sfxId"] = ids[s["sfx"]]
    for s in game:
        s["sfxId"] = ids.get(s["sfx"], -1)  # stumbleSfxId is a runtime pick

    doc = {
        "schema": "w197-player-anim-sfx/1",
        "law": {
            "fn": "func_80071620",
            "cite": "src/bodyprog/player/player_control.c:%d-%d" % (
                gate_line, gate_line + 61),
            "latch": "PlayerFlag_SfxActive = 1 << 13 (player.h:47)",
            "latchWord": "PLAYER_PROPS().flags (properties.player.flags)",
            "volumeArms": vol,
        },
        "sites": {"gameplay": game, "cutscene": cut},
        "notes": [
            "the gameplay 8 run ONLY under !g_Player_DisableControl "
            "(player_control.c:909-911); a cutscene freezes control at the "
            "driver's case 0 (Player_ControlFreeze, player.c:257) — during "
            "every DMS cutscene the func_B8 branch (:913-915) runs instead",
            "the cutscene 16 live in the func_B8's SECOND switch (the "
            "per-state SFX switch), per-map #ifdef HAS_PlayerState guarded",
            "Q12(0.4f) as an sfxId arg IS Sfx_Unk1638 (TO_FIXED truncation)",
            "the Unk149 ladder's third arm (mark base+3, Sfx_Unk1627) is the "
            "engine's own DEAD arm on a monotonic pass — the 1638 fire at "
            "base+6 latches and the base+3 mark can never re-arm below it",
        ],
    }
    js = json.dumps(doc, indent=1, sort_keys=True) + "\n"

    # ---- src/sh1_player_anim_sfx.h
    h = [
        "/* sh1_player_anim_sfx.h — GENERATED by tools/gen_player_anim_sfx.py",
        " * (the PLAYER per-keyframe anim-SFX law; NEVER hand-edit —",
        " * regenerate).  The consumer: sh1_anm.c's anm_player_sfx_gate.",
        " *",
        " * THE LAW — src/bodyprog/player/player_control.c:%d (func_80071620):" % gate_line,
        " *   if (player->model.anim.status == animStatus)               :819",
        " *       if (player->model.anim.keyframeIdx >= keyframeIdx)     :824",
        " *           if (!(PLAYER_PROPS().flags & PlayerFlag_SfxActive))//:826",
        " *               switch (sfxId) { the volume arms }      :831-865",
        " *               PLAYER_PROPS().flags |= PlayerFlag_SfxActive;  :867",
        " *               return true;                                  :868",
        " *           else PLAYER_PROPS().flags &= ~PlayerFlag_SfxActive;:872",
        " *",
        " * PlayerFlag_SfxActive = 1 << 13 (player.h:47).  The CUTSCENE",
        " * callers are the frozen player's func_B8 (sharedFunc_800CDAA8_0_s02,",
        " * wired as .func_B8 by every map overlay header) — its per-state SFX",
        " * switch runs BEFORE Player_AnimUpdate (Player_Update:915/:927), so",
        " * the gate reads the keyframeIdx the PREVIOUS tick advanced (the",
        " * #943 ControlUpdate-before-AnimUpdate lesson).",
        " *",
        " * The GAMEPLAY 8 (player_control.c:2284/:2288/:2316/:2320/:2705/:2709/",
        " * :2716/:2723 — Player_LogicUpdate + Player_UpperBodyUpdate) run only",
        " * under !g_Player_DisableControl (:909-911): a cutscene freezes",
        " * control at its driver's case 0 (player.c:257), so they are",
        " * gameplay-only and NOT wired here (the documentation array below). */",
        "#ifndef SH1_PLAYER_ANIM_SFX_H",
        "#define SH1_PLAYER_ANIM_SFX_H",
        "",
        "/* ONE cutscene site row — an arm of its state's own if/else ladder",
        " * (the engine calls func_80071620 at most ONCE per tick: the ladder",
        " * picks the one arm whose full condition path holds).",
        " *   condKind[i] 1 (kf_lt)   — `kf < base+condArg[i]`, sense 1 as",
        " *                             written / 0 the else path",
        " *   condKind[i] 2 (base_ge) — `base+condArg[i] >= kf`, same senses",
        " *   condKind[i] 0 — no condition at this slot (end of the path).",
        " * activeGate: the case wraps the call in",
        " *   ANIM_STATUS_IS_ACTIVE(status) (status & 1, anim.h:66-67). */",
        "typedef struct {",
        "    const char *overlay;    /* the map the case compiles under */",
        "    int         state;      /* PLAYER_EXTRA().state (PlayerState_N) */",
        "    int         base;       /* the case's own `keyframeIdx = N` */",
        "    int         markOff;    /* the kf mark: base + markOff */",
        "    int         sfxId;      /* the sfxId arg */",
        "    int         activeGate; /* 1 = the ANIM_STATUS_IS_ACTIVE wrap */",
        "    int         condKind[3];",
        "    int         condArg[3];",
        "    int         condSense[3];   /* 1 as written / 0 the else path */",
        "    int         corpus;     /* 1 = a corpus driver SetState reaches it */",
        "    const char *cite;       /* the verbatim decomp site */",
        "} Sh1PlayerAnimSfxRow;",
        "",
        "static const Sh1PlayerAnimSfxRow k_playerAnimSfx[] = {",
    ]
    for s in sorted(cut, key=lambda r: (r["overlay"], r["state"],
                                        r["cite"])):
        st = int(s["state"].replace("PlayerState_Unk", ""))
        kinds, args, senses = [], [], []
        for k, a, sense in s["conds"]:
            kinds.append({"kf_lt": 1, "base_ge": 2}[k])
            args.append(a)
            senses.append(sense)
        while len(kinds) < 3:
            kinds.append(0)
            args.append(0)
            senses.append(0)
        h.append('    { "%s", %d, %d, %d, %d, %d, '
                 '{%d,%d,%d}, {%d,%d,%d}, {%d,%d,%d}, %d, "%s" },'
                 % (s["overlay"], st, s["base"], s["markOff"], s["sfxId"],
                    s["activeGate"],
                    kinds[0], kinds[1], kinds[2],
                    args[0], args[1], args[2],
                    senses[0], senses[1], senses[2],
                    s["corpusDriver"], s["cite"]))
    h += [
        "};",
        "static const int k_playerAnimSfxCount =",
        "    (int)(sizeof k_playerAnimSfx / sizeof k_playerAnimSfx[0]);",
        "",
        "/* THE VOLUME LAW — func_80071620's own switch (player_control.c:831-",
        " * 865), parsed from the decomp: vol Q8 / SfxFlag bits / the",
        " * properties.player.field_10C side-write (-1 = the arm writes none).",
        " * SfxFlag_None=0, Mono=1<<0, NoDistAtten=1<<1 (sfx.h:9-12).  The",
        " * field_10C feed (air_screamer.c:1203, collision/chara.c:40, the",
        " * >>=1 decay player_control.c:1316) has NO port consumer — recorded",
        " * for the law, not stored. */",
        "typedef struct { int sfxId; int volQ8; int flags; int field10C; }",
        "    Sh1PlayerSfxVolRow;",
        "static const Sh1PlayerSfxVolRow k_playerSfxVol[] = {",
    ]
    for a in vol:
        for name in a["sfxIds"]:
            if name == "default:":
                continue
            h.append('    { %d, %d, %d, %d },  /* %s%s — %s */'
                     % (ids[name], a["volQ8"], a["flags"], a["field10C"],
                        name, " (the default arm)" if "default:" in a["sfxIds"]
                        else "", a["cite"]))
    dflt = next(a for a in vol if "default:" in a["sfxIds"])
    h += [
        "};",
        "static const int k_playerSfxVolCount =",
        "    (int)(sizeof k_playerSfxVol / sizeof k_playerSfxVol[0]);",
        "/* the default arm itself (player_control.c:859-864): every sfxId",
        " * with no row above takes these — Q8(0.25)=0x40,",
        " * SfxFlag_NoDistAtten, field_10C = 0 */",
        "#define K_PLAYER_SFX_VOL_DEFAULT_Q8 %d" % dflt["volQ8"],
        "#define K_PLAYER_SFX_VOL_DEFAULT_FLAGS %d" % dflt["flags"],
        "#define K_PLAYER_SFX_F10C_DEFAULT %d" % dflt["field10C"],
        "",
        "/* THE GAMEPLAY 8 (census only — NOT wired; they run under",
        " * !g_Player_DisableControl, bypassed during every cutscene).",
        " * status -1 = the site passes the player's own current status;",
        " * the mark is g_MapOverlayHdr.field_38[D_800AF220].time + markOff",
        " * (the per-map runtime table). */",
        "typedef struct { int status; int mark; const char *sfx;",
        "    const char *cite; } Sh1PlayerAnimSfxGameplayRow;",
        "static const Sh1PlayerAnimSfxGameplayRow k_playerAnimSfxGameplay[] = {",
    ]
    for s in game:
        sfx = s["sfx"] if s["sfx"] != "stumbleSfxId" else \
            "stumbleSfxId /*FloorType_10 ? Sfx_Stumble1 : Sfx_Stumble0*/"
        h.append('    { %d, %d, "%s", "%s" },'
                 % (s["status"], s["markOff"], sfx, s["cite"]))
    h += [
        "};",
        "static const int k_playerAnimSfxGameplayCount =",
        "    (int)(sizeof k_playerAnimSfxGameplay /",
        "           sizeof k_playerAnimSfxGameplay[0]);",
        "",
        "#endif /* SH1_PLAYER_ANIM_SFX_H */",
        "",
    ]

    for path, text in ((os.path.join(HERE, "player_anim_sfx.json"), js),
                       (os.path.join(REPO, "src", "sh1_player_anim_sfx.h"),
                        "\n".join(h))):
        if CHECK:
            if open(path).read() != text:
                raise SystemExit("%s is stale" % path)
        else:
            open(path, "w").write(text)
    n_c = sum(1 for s in cut if s["corpusDriver"])
    log.info("%d volume arms, %d gameplay sites, %d cutscene sites "
             "(%d rows in corpus drivers' reach)", len(vol), len(game),
             len(cut), n_c)


if __name__ == "__main__":
    main()
