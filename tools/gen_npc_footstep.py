#!/usr/bin/env python3
"""gen_npc_footstep.py — W197/FOOTSTEP: the NPC FOOTSTEP animation-SFX law
table (the Npc_FootstepSoundPlay family — the #943 generator's twin).

THE LAW (silent-hill-decomp, src/maps/common/chara_util.c:425-464, VERBATIM):

    bool Npc_FootstepSoundPlay(s32 animStatus, s_SubCharacter* chara,
                               s32 keyframeIdx0, s32 keyframeIdx1,
                               s32 sfxId, s32 pitch)
    {
        if (chara->model.anim.status != animStatus)                // :430
            return false;
        if (chara->model.anim.keyframeIdx >= keyframeIdx1)         // :435
        {
            if (!(chara->properties.npc.flags & (1 << 4)))         // :437
            {
                Sfx_WithPitchPlay(sfxId, &chara->position,         // :439
                                  Q8(0.5f), pitch);
                chara->properties.npc.flags |= 1 << 4;             // :440
                return true;
            }
        }
        else
            chara->properties.npc.flags &= ~(1 << 4);              // :446
        if (chara->model.anim.keyframeIdx >= keyframeIdx0)         // :449
        {
            if (!(chara->properties.npc.flags & (1 << 5)))         // :451
            {
                Sfx_WithPitchPlay(sfxId, &chara->position,         // :453
                                  Q8(0.5f), pitch);
                chara->properties.npc.flags |= 1 << 5;             // :454
                return true;
            }
        }
        else
            chara->properties.npc.flags &= ~(1 << 5);              // :460
        return false;
    }

- TWO marks, TWO latches — bits 1<<4 (mark1 = keyframeIdx1, checked
  FIRST :435-447) and 1<<5 (mark0 = keyframeIdx0 :449-461);
  include/bodyprog/player/player.h:38-39 (PlayerFlag_Unk4/Unk5).
- the volume is FIXED Q8(0.5f) = 128 — NO per-overlay switch (the
  Npc_SfxPlay twin's chara_util.c:474-550 volume switch does NOT exist
  here); the sound rides Sfx_WithPitchPlay (sfx.c:206-238 — the
  2^-x dual distance attenuation, then Sd_SfxWithPitchPlay
  sd_call.c:594-651: note += (s8)((pitch*5)/127), the
  pitch>0 ? ABS(pitch*5)%127 : 127-(ABS(pitch*5)%127) fine form, the
  DIRECT tone (audioVabIdx) SdUtKeyOnV dispatch).
- the sfxId/pitch args come from Player_FootstepSfxGet
  (player_control.c:8932-9087) at the controller's EVERY update:
  the floorType switch -> sfxId (+ the mapIdx override switch
  :9014-9070: MAP6_S02 r20/21, MAP4_S03+MAP6_S00, MAP6_S01 r18,
  MAP6_S04 -> Sfx_FootstepMetal), then the pitch groups
  (:9072-9086): floorType 5/6/10/11 -> pitch0=Rng(-4,3),
  pitch1=Rng(56,71); default -> pitch0=Rng(-16,15), pitch1=Rng(32,95).
  Per-controller overrides (parsed below):
    cybil.c:376-378        #if MAP6_S01  sfx = Sfx_Unk1607
    dahlia.c:348-352       #if MAP6_S01 sfxId = Sfx_Unk1606
                           #else        sfxId = Sfx_Unk1489
    lisa.c:232             sfxId = Sfx_Unk1529 (unconditional)
    cheryl.c:191/195       Sfx_CherylFootstep (the site's own arg —
                           the Player_FootstepSfxGet sfx result unused)
    monster_cybil.c:650    Player_FootstepSfxGet(11, ...) — floorType
                           LITERAL 11 (metal) + the metal pitch group

THE LIVENESS LAW (this family's own gate — the reason most of the 74
sites are engine-DEAD): the site fires only when the chara's anim
status EQUALS the site's animStatus arg, and during a cutscene the
status is written by the SAME controller's FIRST switch (the
controlState -> Model_AnimStatusSet/KeyframeSet(animIdx, isActive)
one-shot at stateStep==0, model.h:129-151 — the driver's
Chara_AnimStateSet writes ONLY controlState, chara_util.c:58-66).
ANIM_STATUS(idx, active) = idx*2+active (anim.h:50).  The first switch
writes the INACTIVE row (false) for most cases while the footstep site
gates the ACTIVE row (true) — the status is then off by one FOREVER
(the playback advances time/keyframes, never the status; the only
status writers are ModelAnim_StatusIncrement/Decrement — used by
AMUSE1 map6_s04_2.c:2554 and POOL1 map5_s02_2.c:606 ONLY).  Such a
site can NEVER fire in the engine: the port must NOT fire it either
(the no-false-positives law).  The generator derives, for every site,
the set of overlays whose compiled first-switch arm writes the site's
status (liveMaps; the wildcard sites — dahlia.c:407/:411 pass the
chara's own current status — match whatever the first switch wrote).

THE CALL SITES — the NPC's OWN controller, the per-frame SECOND
switch (properties.npc.controlState), one Npc_FootstepSoundPlay call
per frame picked by the case's own if/elif/else arms on the SAME
keyframeIdx the gate reads.  74 sites / 8 controllers:
  cybil.c:383-483 (12 case-groups), dahlia.c:357-411 (4),
  kaufmann.c:336-403 (9), alessa.c:187-233 (4), lisa.c:237-334 (9),
  cheryl.c:191-195 (2 — the g_Player_DisableControl cutscene arm),
  bloody_lisa.c:112-120 (1 group, 3 arms), monster_cybil.c:655/:689 (2).

THE TWIN LAW — every charaId whose per-map charaUpdateFuncs entry
routes to the site's controller (ALL map overlays' header.c tables,
unioned — the Ending* twins share the BASE controller:
map7_s03/header.c:147-153 Chara_Kaufmann AND Chara_EndingKaufmann ->
Kaufmann_Update).

Drift discipline: the decomp's own census re-derived at every run
(EXPECT_SITES=74, EXPECT_CONTROLLERS=8); a controller edit that moves
a site FAILS the regen loudly.

Usage: python3 tools/gen_npc_footstep.py [DECOMP] [-v]
Env:   SH1_DECOMP (default /home/z/my-project/repos/silent-hill-decomp)
Emits: src/sh1_npc_footstep.h (NEVER hand-edit) + tools/npc_footstep.json
Exit:  0 ok, 1 drift/unparsable
"""
import json
import logging
import os
import subprocess
import re
import sys

log = logging.getLogger("gen_npc_footstep")


def _log_setup(argv):
    lvl, kept = logging.WARNING, []
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
        else:
            kept.append(a)
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")
    return kept


_argv = _log_setup(sys.argv[1:])
DECOMP = (_argv[0] if len(_argv) > 0 else
          os.environ.get("SH1_DECOMP",
                          "/home/z/my-project/repos/silent-hill-decomp"))
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DECOMP_PIN = "unpinned"
try:  # the decomp checkout's own SHA — the stable machine-independent pin
    _sha = subprocess.check_output(["git", "-C", DECOMP, "rev-parse",
                                     "--short", "HEAD"], text=True,
                                    stderr=subprocess.DEVNULL).strip()
    if _sha:
        DECOMP_PIN = "git " + _sha
except Exception:
    pass

CHARS_DIR = os.path.join(DECOMP, "src", "maps", "common", "characters")
INC_DIR = os.path.join(DECOMP, "include", "maps", "common", "characters")
CHARA_UTIL = os.path.join(DECOMP, "src", "maps", "common", "chara_util.c")
PLAYER_CONTROL = os.path.join(DECOMP, "src", "bodyprog", "player",
                              "player_control.c")
MAPS_DIR = os.path.join(DECOMP, "src", "maps")
CHARA_H = os.path.join(DECOMP, "include", "bodyprog", "chara", "chara.h")

EXPECT_SITES = 74
EXPECT_CONTROLLERS = 8
EXPECT_LIVE = 24            # the live site rows (MC9 the 24th; the union of liveMaps)

CALL = re.compile(r"Npc_FootstepSoundPlay\s*\(")
SWITCH = re.compile(r"switch\s*\(\s*\w+(?:Props)?\.controlState\s*\)")
CASE_LINE = re.compile(r"^\s*case\s+([A-Za-z_0-9]+)\s*:")
IF_LINE = re.compile(r"^\s*if\s*\((.*?)\)\s*$")
ELSEIF_LINE = re.compile(r"^\s*else\s+if\s*\((.*?)\)\s*$")
ELSE_LINE = re.compile(r"^\s*else\s*$")
COND_KF_LE = re.compile(r"\w+->model\.anim\.keyframeIdx\s*<=\s*(\d+)")
COND_KF_LT = re.compile(r"\w+->model\.anim\.keyframeIdx\s*<\s*(\d+)")
COND_KF_GE = re.compile(r"\w+->model\.anim\.keyframeIdx\s*>=\s*(\d+)")
ARG_STATUS_SELF = re.compile(r"^(\w+)->model\.anim\.status$")
ARG_STATUS_LIT = re.compile(
    r"^ANIM_STATUS\s*\(\s*([A-Za-z_]+)_([A-Za-z0-9_]+)\s*,\s*(true|false)\s*\)$")
ARG_INT = re.compile(r"^(-?\d+)$")
PP_IF = re.compile(r"^\s*#\s*if\s+defined\s*\(\s*(\w+)\s*\)")
PP_IFDEF_ANY = re.compile(r"^\s*#\s*if\s+(.*)$")
PP_ELIF = re.compile(r"^\s*#\s*elif\b")
PP_ELSE = re.compile(r"^\s*#\s*else\b")
PP_ENDIF = re.compile(r"^\s*#\s*endif\b")
ANIM_SET = re.compile(
    r"Model_AnimStatusSet\s*\(\s*&?\w+(?:->model|\.model)?\s*,\s*"
    r"([A-Za-z_0-9]+)\s*,\s*(true|false)\s*\)")
ANIM_KFSET = re.compile(
    r"Model_AnimStatusKeyframeSet\s*\(\s*\w+(?:\.model|->model)?\s*,\s*"
    r"([A-Za-z_0-9]+)\s*,\s*(true|false)\s*,")
INCLUDED_IN = re.compile(r"Included in:\s*\n((?:\s*\*?\s*MAP\d_S\d+\s*\n)+)")


def parse_enum(header, prefix, kind):
    """the <Prefix><Kind> enum -> ({name: value}, [order])."""
    try:
        src = open(header, encoding="utf-8", errors="replace").read()
    except OSError:
        return {}, []
    for tag in ("typedef enum _%s%s" % (prefix, kind),
                "enum _%s%s" % (prefix, kind)):
        i = src.find(tag)
        if i >= 0:
            break
    else:
        return {}, []
    j = src.find("}", i)
    rows, order, nxt = {}, [], 0
    for ln in src[i:j].splitlines():
        m = re.match(r"\s*([A-Za-z_0-9]+)\s*(?:=\s*(-?\w+))?\s*,?\s*$", ln)
        if not m or m.group(1) in ("typedef", "enum"):
            continue
        v = m.group(2)
        if v is not None:
            v = int(v, 0)
            nxt = v + 1
        else:
            v = nxt
            nxt = v + 1
        rows[m.group(1)] = v
        order.append(m.group(1))
    return rows, order


def switch_span(src, start):
    b = src.find("{", start)
    depth = 0
    for k in range(b, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return b + 1, k
    return b + 1, len(src)


def split_cases(body):
    """the switch body -> [(labels, lines, gstart)] — gstart = the
    group's first body-line index within the body (the cite's own
    anchor; the #943 generator's W183-repaired form)."""
    lines = body.splitlines()
    groups, cur_labels, cur_lines, started = [], [], [], False
    cur_start = 0
    for idx, ln in enumerate(lines):
        if ln.strip().startswith("case "):
            m = CASE_LINE.match(ln)
            if m:
                if cur_labels and cur_lines:
                    groups.append((cur_labels, cur_lines, cur_start))
                    cur_labels, cur_lines = [], []
                if not cur_lines:
                    cur_start = idx + 1   # the body starts after the label
                cur_labels.append(m.group(1))
                started = True
                continue
        if ln.strip().startswith("default:"):
            if cur_labels:
                groups.append((cur_labels, cur_lines, cur_start))
            cur_labels, cur_lines, cur_start = ["default"], [], idx + 1
            started = True
            continue
        if started:
            if not cur_lines:
                cur_start = idx    # the first body line of the group
            cur_lines.append(ln)
    if cur_labels:
        groups.append((cur_labels, cur_lines, cur_start))
    return groups


# ---------------------------------------------------------------- the branch
# tree -> per-site kf windows.  The engine picks ONE call per frame by
# the case's own if/elif/else chain on keyframeIdx; every leaf carries
# its window [lo, hi) (None = open).  `<= K` closes at K+1 (inclusive);
# the complementary arm opens at K+1.  `< K` closes at K (exclusive).
def _cond_bound(cond):
    m = COND_KF_LE.search(cond)
    if m:
        return int(m.group(1)) + 1, True      # (bound, takenWhenBelow)
    m = COND_KF_LT.search(cond)
    if m:
        return int(m.group(1)), True
    m = COND_KF_GE.search(cond)
    if m:
        return int(m.group(1)), False         # taken when kf >= bound
    return None, None


def _isect(lo, hi, bound, below):
    """intersect the window [lo, hi) with the condition's half-line
    (below: kf < bound; else kf >= bound)."""
    if bound is None:
        return lo, hi
    if below:
        return lo, (bound if hi is None or bound < hi else hi)
    return (bound if lo is None or bound > lo else lo), hi


def branch_windows(lines):
    """[(lineIdx, (lo, hi))] for every Npc_FootstepSoundPlay leaf —
    the branch interval resolver (the if/elif/else chains on
    keyframeIdx, one nesting level: cybil.c:453-479, alessa.c:190-216)."""
    out = []

    def walk_stmts(i, lo, hi):
        """a statement list until the closing '}' (returned index PAST
        it) or the end; a nested if-chain rides walk_chain."""
        while i < len(lines):
            ln = lines[i]
            if ln.strip() == "}":
                return i + 1
            if IF_LINE.match(ln):
                i = walk_chain(i, lo, hi)
                continue
            if CALL.search(ln):
                out.append((i, (lo, hi)))
            i += 1
        return i

    def walk_chain(i, lo, hi):
        """an if/elif/else chain starting at lines[i] (the `if` header).
        Returns the index past the chain's last arm."""
        cur = i
        nLo, nHi = lo, hi          # the NOT-taken window so far
        while cur < len(lines):
            ln = lines[cur]
            m = IF_LINE.match(ln) or ELSEIF_LINE.match(ln)
            if m:
                bound, below = _cond_bound(m.group(1))
                tLo, tHi = _isect(nLo, nHi, bound, below)
                b = cur + 1
                if b < len(lines) and lines[b].strip() == "{":
                    b += 1
                e = walk_stmts(b, tLo, tHi)
                nLo, nHi = _isect(nLo, nHi, bound,
                                  False if below else True)
                cur = e
                if cur < len(lines) and (ELSEIF_LINE.match(lines[cur]) or
                                         ELSE_LINE.match(lines[cur])):
                    continue
                return cur
            if ELSE_LINE.match(ln):
                b = cur + 1
                if b < len(lines) and lines[b].strip() == "{":
                    b += 1
                return walk_stmts(b, nLo, nHi)
            return cur
        return cur

    walk_stmts(0, None, None)
    return out


# ---------------------------------------------------------------- pp guards
def pp_guard_stack(lines):
    """per 0-based line index: the ACTIVE `#if defined(X)` guard name
    (the innermost enclosing, no #else taken), else None."""
    stack, out = [], [None] * len(lines)
    for i, ln in enumerate(lines):
        m = PP_IF.match(ln)
        if m:
            stack.append([m.group(1), True])
            continue
        if PP_IFDEF_ANY.match(ln) and not PP_ELIF.match(ln):
            # a non-defined() #if (e.g. `#if defined(A) || defined(B)`
            # already matched PP_IF above; anything else starts a block
            # whose site visibility we do not model) — keep it open
            stack.append([None, True])
            continue
        if PP_ELIF.match(ln):
            if stack:
                stack[-1] = [None, False]
            continue
        if PP_ELSE.match(ln):
            if stack:
                stack[-1] = [None, False]
            continue
        if PP_ENDIF.match(ln):
            if stack:
                stack.pop()
            continue
        if stack:
            out[i] = stack[-1][0] if stack[-1][1] and stack[-1][0] else None
    return out


def pp_if_arms(lines):
    """the FIRST-switch #if arm model: [(startLine, endLine, names,
    isElse)] for `#if defined(X) || defined(Y)` / `#elif defined(...)` /
    `#else` groups (FLAT — the one nesting form at dahlia.c:210-216
    carries no footstep site; a non-defined() `#if` opens an UNKNOWN
    arm (names [None]) whose writes never match an overlay)."""
    arms = []
    cur = None                  # (names, isElse)
    start = 0
    for i, ln in enumerate(lines):
        if PP_IF.match(ln) or (PP_IFDEF_ANY.match(ln) and
                               not PP_ELIF.match(ln)):
            if cur is not None:
                arms.append((start, i, cur[0], cur[1]))
            names = [x for x in
                     re.findall(r"defined\s*\(\s*(\w+)\s*\)", ln)]
            cur, start = ((names or [None]), False), i
            continue
        if PP_ELIF.match(ln):
            if cur is not None:
                arms.append((start, i, cur[0], cur[1]))
            names = [x for x in
                     re.findall(r"defined\s*\(\s*(\w+)\s*\)", ln)]
            cur, start = ((names or [None]), False), i
            continue
        if PP_ELSE.match(ln):
            if cur is not None:
                arms.append((start, i, cur[0], cur[1]))
            cur, start = (["*ELSE*"], True), i
            continue
        if PP_ENDIF.match(ln):
            if cur is not None:
                arms.append((start, i, cur[0], cur[1]))
            cur = None
            continue
    if cur is not None:
        arms.append((start, len(lines), cur[0], cur[1]))
    return arms


# ---------------------------------------------------------------- the sites
def parse_sites():
    """every Npc_FootstepSoundPlay site + the first-switch liveness law,
    verbatim from the decomp."""
    sites = []
    for f in sorted(os.listdir(CHARS_DIR)):
        if not f.endswith(".c"):
            continue
        stem = f[:-2]
        path = os.path.join(CHARS_DIR, f)
        src = open(path, encoding="utf-8", errors="replace").read()
        if "Npc_FootstepSoundPlay" not in src:
            continue
        lines = src.splitlines()
        guards = pp_guard_stack(lines)
        # the controller's overlay list (the doc comment's Included in;
        # monster_cybil.c carries NO comment — the map #include scan is
        # the fallback: the controller compiles wherever a map source
        # #includes it)
        inc = INCLUDED_IN.search(src)
        if inc:
            overlays = re.findall(r"MAP\d_S\d+", inc.group(1))
        else:
            overlays = []
            for mapdir in sorted(os.listdir(MAPS_DIR)):
                for mapsrc in sorted(os.listdir(
                        os.path.join(MAPS_DIR, mapdir))):
                    if not mapsrc.endswith(".c"):
                        continue
                    mp = os.path.join(MAPS_DIR, mapdir, mapsrc)
                    try:
                        mtxt = open(mp, encoding="utf-8",
                                    errors="replace").read()
                    except OSError:
                        continue
                    incNeedle = 'characters/%s.c"' % stem
                    if re.search(r'#include\s+"[^"]*%s' % incNeedle, mtxt):
                        overlays.append(mapdir.upper())
                        break
                if mapdir.upper() in overlays:
                    continue
        enums = {}
        switches = [m.start() for m in SWITCH.finditer(src)]
        first_switch_writes = {}      # controlVal -> [(maps|'*ELSE*', anim, active)]
        hdr = os.path.join(INC_DIR, stem + ".h")
        for sw in switches:
            a, b = switch_span(src, sw)
            off = src[:a].count("\n")
            body = src[a:b]
            for labels, glines, gstart in split_cases(body):
                if labels == ["default"] or not labels:
                    continue
                if "Control" not in labels[0]:
                    continue
                prefix = labels[0].split("Control")[0]
                if prefix not in enums:
                    (crows, _c), (arows, _a) = (
                        parse_enum(hdr, prefix, "Control"),
                        parse_enum(hdr, prefix, "Anim"))
                    enums[prefix] = (crows, arows)
                ctrl, anim = enums[prefix]
                # ---- the FIRST switch: the Model_AnimStatus* writes
                # (the liveness law's own source)
                if sw == switches[0]:
                    arms = pp_if_arms(glines)
                    defaultWrite = None
                    armWrites = []

                    def _resolve_anim(name):
                        """the anim arg -> its enum VALUE (the bare-int
                        form is monster_cybil's literal index)."""
                        if re.match(r"^-?\d+$", name):
                            return int(name)
                        if name in anim:
                            return anim[name]
                        return None

                    for gi, ln in enumerate(glines):
                        m = ANIM_SET.search(ln) or None
                        mk = ANIM_KFSET.search(ln)
                        if m:
                            nm = _resolve_anim(m.group(1))
                            w = (nm, m.group(2) == "true")
                        elif mk:
                            nm = _resolve_anim(mk.group(1))
                            w = (nm, mk.group(2) == "true")
                        else:
                            continue
                        if nm is None:
                            continue
                        # which #if arm is this line in (None = every)
                        armNames, isElse = None, False
                        for (s0, s1, names, els) in arms:
                            if s0 <= gi < s1:
                                armNames, isElse = names, els
                                break
                        if armNames is None and not isElse:
                            if defaultWrite is None:
                                defaultWrite = w
                        else:
                            armWrites.append((armNames, isElse, w, gi))
                    for lbl in labels:
                        cv = ctrl.get(lbl)
                        if cv is None:
                            mm = re.search(r"(\d+)$", lbl)
                            cv = int(mm.group(1)) if mm else None
                        if cv is None:
                            continue
                        # merge: unconditional write + arm writes
                        rows = []
                        if defaultWrite is not None and not armWrites:
                            rows.append(("*ALL*", defaultWrite))
                        elif armWrites:
                            # the arms partition; the #else arm = the rest
                            for (names, isElse, w, gi) in armWrites:
                                rows.append((names, w))
                            if defaultWrite is not None:
                                rows.append((["*ELSE*"], defaultWrite))
                        first_switch_writes[cv] = rows
                # ---- the SECOND switch: the Npc_FootstepSoundPlay sites
                for li, ln in enumerate(glines):
                    if not CALL.search(ln):
                        continue
                    win = None
                    for (idx, w) in branch_windows(glines):
                        if idx == li:
                            win = w
                            break
                    if win is None:
                        log.error("%s: site at body line %d outside the "
                                  "branch resolver", f, li)
                        sys.exit(1)
                    ci = CALL.search(ln).end()
                    depth, ce = 1, ci
                    while ce < len(ln) and depth:
                        if ln[ce] == "(":
                            depth += 1
                        elif ln[ce] == ")":
                            depth -= 1
                        ce += 1
                    if depth:
                        log.error("%s: unparsable call line %d: %r",
                                  f, off + li + 1, ln)
                        sys.exit(1)
                    inner = ln[ci:ce - 1]
                    args, d2, cur = [], 0, []
                    for ch in inner:
                        if ch == "(":
                            d2 += 1
                        elif ch == ")":
                            d2 -= 1
                        if ch == "," and d2 == 0:
                            args.append("".join(cur).strip())
                            cur = []
                        else:
                            cur.append(ch)
                    args.append("".join(cur).strip())
                    if len(args) != 6:
                        log.error("%s: unexpected arity %d: %r",
                                  f, len(args), ln.strip())
                        sys.exit(1)
                    a0 = args[0]
                    status = None
                    m2 = ARG_STATUS_SELF.match(a0)
                    if m2:
                        status = -1
                    else:
                        m2 = ARG_STATUS_LIT.match(a0)
                        if m2:
                            animName = "%s_%s" % (m2.group(1), m2.group(2))
                            if animName not in anim:
                                log.error("%s: unknown anim enum %s",
                                          f, animName)
                                sys.exit(1)
                            status = anim[animName] * 2 + (
                                1 if m2.group(3) == "true" else 0)
                            animRef = animName
                        else:
                            m2 = ARG_INT.match(a0)
                            if m2:
                                status = int(m2.group(1))
                                animRef = "packed:%d" % status
                            else:
                                log.error("%s: unparsable animStatus %r",
                                          f, a0)
                                sys.exit(1)
                    kf0 = int(args[2])
                    kf1 = int(args[3])
                    sfxArg = args[4]
                    pitchArg = args[5]
                    if pitchArg not in ("pitch0", "pitch1"):
                        log.error("%s: unparsable pitch arg %r",
                                  f, pitchArg)
                        sys.exit(1)
                    ctrlName = labels[0]
                    ctrlVal = ctrl.get(ctrlName)
                    if ctrlVal is None:
                        mm = re.search(r"(\d+)$", ctrlName)
                        ctrlVal = int(mm.group(1)) if mm else None
                    if ctrlVal is None:
                        log.error("%s: unknown control enum %s",
                                  f, ctrlName)
                        sys.exit(1)
                    lineNo = off + gstart + li + 1   # 1-based in the file
                    # (the #943 generator's W183 repair: gstart anchors
                    # each case group's own first body line — the naive
                    # off+li+1 clusters every case's cites at the switch
                    # head)
                    sites.append({
                        "file": "src/maps/common/characters/%s" % f,
                        "line": lineNo,
                        "controller": prefix,
                        "control": ctrlVal,
                        "controlName": ctrlName,
                        "status": status,
                        "statusRef": (animRef if status >= 0 else
                                      "own current status (wildcard)"),
                        "kf0": kf0,
                        "kf1": kf1,
                        "sfxArg": sfxArg,
                        "pitchSel": 0 if pitchArg == "pitch0" else 1,
                        "kfLo": win[0],
                        "kfHi": win[1],
                        "mapGuard": guards[lineNo - 1],
                        "cite": "src/maps/common/characters/%s:%d (%s)"
                                % (f, lineNo, ctrlName),
                        "_stem": stem,
                        "_overlays": overlays,
                    })
        # stash the first-switch writes on each site of this controller
        for s in sites:
            if s["_stem"] != stem:
                continue
            s["_firstSwitch"] = first_switch_writes.get(s["control"])
        # the OUT-OF-SWITCH site: monster_cybil.c:687-690's field_EC form
        # (the gameplay chase path — `if (monsterCybilProps.field_EC == 1)`
        # at :687, the flag MC4's EventFlag_445 branch sets at :528-537;
        # NO cutscene driver ever writes field_EC, so the port's runtime
        # never fires it — control -1 documents the gate).
        for i, ln in enumerate(lines):
            if not CALL.search(ln):
                continue
            if any(s["line"] == i + 1 for s in sites):
                continue
            guardTxt = ""
            for j in range(i - 1, max(i - 6, -1), -1):
                if "field_EC" in lines[j]:
                    guardTxt = lines[j].strip()
                    break
            if "field_EC" not in guardTxt:
                log.error("%s: an unowned site at :%d — extend the parser",
                          f, i + 1)
                sys.exit(1)
            ci = CALL.search(ln).end()
            depth, ce = 1, ci
            while ce < len(ln) and depth:
                if ln[ce] == "(":
                    depth += 1
                elif ln[ce] == ")":
                    depth -= 1
                ce += 1
            inner = ln[ci:ce - 1]
            args = [x.strip() for x in
                    re.split(r",(?![^()]*\))", inner)]
            if len(args) != 6:
                log.error("%s: unparsable out-of-switch arity: %r",
                          f, ln.strip())
                sys.exit(1)
            sites.append({
                "file": "src/maps/common/characters/%s" % f,
                "line": i + 1,
                "controller": "MonsterCybil",
                "control": -1,
                "controlName": "field_EC==1 (the gameplay chase gate)",
                "status": int(args[0]),
                "statusRef": "packed:%s" % args[0],
                "kf0": int(args[2]),
                "kf1": int(args[3]),
                "sfxArg": args[4],
                "pitchSel": 0 if args[5] == "pitch0" else 1,
                "kfLo": None,
                "kfHi": None,
                "mapGuard": guards[i],
                "cite": "src/maps/common/characters/%s:%d (%s)" % (
                    f, i + 1, guardTxt),
                "_stem": stem,
                "_overlays": overlays,
            })
    return sites


def liveness(site):
    """the set of the controller's overlays where the first switch
    writes the site's status (the site can fire)."""
    ov = site["_overlays"]
    if site["control"] < 0:
        return []                # the gameplay-only gate (field_EC)
    writes = site.get("_firstSwitch")
    if site["status"] < 0:
        # the wildcard form: matches whatever the first switch wrote —
        # live wherever the controller compiles the case at all
        if not writes:
            return []
        return list(ov)
    if not writes:
        return []
    live = []
    for o in ov:
        # which write applies under overlay o?
        w = None
        for (names, write) in writes:
            if names == "*ALL*":
                w = write
                break
            if "*ELSE*" in names:
                w = write          # the fallback arm
                continue
            if o in names:
                w = write
                break
        if w is None:
            continue
        statusVal = w[0] * 2 + (1 if w[1] else 0)
        if statusVal == site["status"]:
            live.append(o)
    return live


# ---------------------------------------------------- the sfx selection law
SFX_LAW = {
    # controller -> (law, sfxId, sfxIdMap6S01, pitchGroup, cite)
    "Cybil": (2, 1311, 1607, 0,
              "cybil.c:374-378 (Player_FootstepSfxGet + #if MAP6_S01 "
              "sfx = Sfx_Unk1607)"),
    "Dahlia": (2, 1489, 1606, 0,
               "dahlia.c:347-352 (#if MAP6_S01 sfxId = Sfx_Unk1606 "
               "#else sfxId = Sfx_Unk1489)"),
    "Kaufmann": (0, 1311, None, 0, "kaufmann.c:331"),
    "Alessa": (0, 1311, None, 0, "alessa.c:182"),
    "Lisa": (1, 1529, None, 0, "lisa.c:231-232 (sfxId = Sfx_Unk1529)"),
    "Cheryl": (1, 1353, None, 0,
               "cheryl.c:191/195 (Sfx_CherylFootstep — the site's own arg)"),
    "BloodyLisa": (0, 1311, None, 0, "bloody_lisa.c:105"),
    "MonsterCybil": (3, 1332, None, 1,
                     "monster_cybil.c:650 (Player_FootstepSfxGet(11) — "
                     "floorType LITERAL 11: Sfx_FootstepMetal + the "
                     "5/6/10/11 pitch group)"),
}


def parse_gate_law():
    """verify the Npc_FootstepSoundPlay body against the verbatim law
    (the drift gate's own anchor)."""
    src = open(CHARA_UTIL, encoding="utf-8", errors="replace").read()
    i = src.find("bool Npc_FootstepSoundPlay(")
    j = src.find("\n}", i)
    body = src[i:j]
    checks = [
        ("status != animStatus", "chara->model.anim.status != animStatus"),
        ("mark1 checked first", "keyframeIdx >= keyframeIdx1"),
        ("latch1 bit", "flags & (1 << 4)"),
        ("the fire", "Sfx_WithPitchPlay(sfxId, &chara->position,"),
        ("the fixed volume", "Q8(0.5f), pitch"),
        ("latch1 set", "flags |= 1 << 4"),
        ("latch1 clear", "flags &= ~(1 << 4)"),
        ("mark0 second", "keyframeIdx >= keyframeIdx0"),
        ("latch0 bit", "flags & (1 << 5)"),
        ("latch0 set", "flags |= 1 << 5"),
        ("latch0 clear", "flags &= ~(1 << 5)"),
    ]
    bad = [name for (name, needle) in checks if needle not in body]
    if bad:
        raise SystemExit("DRIFT: the gate body lost %s" % bad)
    return True


def parse_footstep_sfx_get():
    """Player_FootstepSfxGet's floorType switch -> the sfx table + the
    pitch groups (the Default-floor stand-in's own evidence) — a LINE
    SCANNER (the nested FloorType_8 switch's own `default:` at :8949
    must not shadow the outer default arm at :9006)."""
    src = open(PLAYER_CONTROL, encoding="utf-8", errors="replace").read()
    i = src.find("void Player_FootstepSfxGet(")
    j = src.find("\n}", i)
    body = src[i:j]
    out = {"cite": "player_control.c:8932-9087", "floors": [],
           "pitch": []}
    labels = []
    lines2 = body.splitlines()
    for lix, ln in enumerate(lines2):
        m = re.match(r"\s*case\s+(\w+):", ln)
        if m:
            labels.append(m.group(1))
            continue
        if re.match(r"\s*default:", ln):
            labels.append("default")
            continue
        m = re.search(r"\*sfxId\s*=\s*(Sfx_\w+);", ln)
        if m:
            if labels:
                out["floors"].append({"labels": list(labels),
                                      "sfx": m.group(1)})
            labels = []
            continue
        m = re.search(r"\*pitch0\s*=\s*Rng_GenerateInt\((-?\d+),\s*(-?\d+)\);",
                      ln)
        if m:
            grp = {"labels": list(labels),
                   "p0": [int(m.group(1)), int(m.group(2))]}
            # the pitch1 draw sits on the NEXT line (:9079/:9084)
            if lix + 1 < len(lines2):
                m2 = re.search(
                    r"\*pitch1\s*=\s*Rng_GenerateInt\((-?\d+),\s*(-?\d+)\);",
                    lines2[lix + 1])
                if m2:
                    grp["p1"] = [int(m2.group(1)), int(m2.group(2))]
            out["pitch"].append(grp)
            labels = []
            continue
    # the resolved arms the port's stand-in needs
    for e in out["floors"]:
        if "FloorType_Default" in e["labels"]:
            out["default"] = e["sfx"]
    for e in out["floors"]:
        if "FloorType_11" in e["labels"]:
            out["metal"] = e["sfx"]
    for g in out["pitch"]:
        if "FloorType_11" in g["labels"]:
            out["pitchMetal"] = g["p0"] + g["p1"]
        if "default" in g["labels"] and "FloorType_11" not in g["labels"]:
            out["pitchDefault"] = g["p0"] + g["p1"]
    return out


# ---------------------------------------------------------------- the twins
def parse_chara_update_funcs_all():
    """EVERY map overlay's charaUpdateFuncs -> {controller fn prefix:
    [charaId names]} (the union — the Ending* twins across all maps)."""
    ids = {}
    hsrc = open(CHARA_H, encoding="utf-8", errors="replace").read()
    k = hsrc.find("typedef enum _CharaId")
    if k < 0:
        k = hsrc.find("_e_CharaId")
    k = hsrc.find("{", k)
    e = hsrc.find("}", k)
    nxt = 0
    for ln in hsrc[k:e].splitlines():
        m = re.match(r"\s*Chara_([A-Za-z_0-9]+)\s*(?:=\s*(-?\w+))?\s*,?\s*$",
                     ln)
        if not m:
            continue
        v = m.group(2)
        if v is None:
            v = nxt
            nxt += 1
        else:
            try:
                v = int(v, 0)
                nxt = v + 1
            except ValueError:
                continue
        ids[v] = m.group(1)
    out = {}
    for mapdir in sorted(os.listdir(MAPS_DIR)):
        hdr = os.path.join(MAPS_DIR, mapdir, "header.c")
        if not os.path.isfile(hdr):
            continue
        src = open(hdr, encoding="utf-8", errors="replace").read()
        i = src.find("charaUpdateFuncs")
        if i < 0:
            continue
        i = src.find("{", i)
        j = src.find("};", i)
        body = src[i:j]
        idx = 0
        for chunk in body.split(","):
            m = re.search(r"([A-Za-z_][A-Za-z_0-9]*)_Update", chunk)
            nm = m.group(1) if m else None
            if nm and idx in ids:
                out.setdefault(nm, [])
                if ids[idx] not in out[nm]:
                    out[nm].append(ids[idx])
            idx += 1
    return out


# ---------------------------------------------------------------- emit
def emit_header(sites, twins, live, sfxGet):
    def cstr(s):
        return '"%s"' % str(s).replace('"', '\\"')

    out = []
    out.append("""/* sh1_npc_footstep.h — GENERATED by tools/gen_npc_footstep.py
 * (the NPC FOOTSTEP animation SFX law; NEVER hand-edit — regenerate).
 *
 * THE LAW — src/maps/common/chara_util.c:425-464 (Npc_FootstepSoundPlay),
 * run from the NPC's OWN controller every update (the per-frame
 * controlState switch's SECOND half — the same switch the Npc_SfxPlay
 * family rides; npc_main.c:356 charaUpdateFuncs, game_sys_states.c:183):
 *
 *   if (chara->model.anim.status != animStatus)  return false;      :430
 *   if (kf >= kf1) { if (!(flags & (1<<4))) {                      :435-437
 *       Sfx_WithPitchPlay(sfxId, &pos, Q8(0.5f), pitch);            :439
 *       flags |= 1<<4; return true; }                               :440
 *   } else flags &= ~(1<<4);                                        :446
 *   if (kf >= kf0) { if (!(flags & (1<<5))) {                      :449-451
 *       Sfx_WithPitchPlay(sfxId, &pos, Q8(0.5f), pitch);            :453
 *       flags |= 1<<5; return true; }                               :454
 *   } else flags &= ~(1<<5);                                        :460
 *
 * TWO marks, TWO latches (bits 1<<4 / 1<<5 — player.h:38-39; the
 * Npc_SfxPlay twin's PlayerFlag_SfxActive 1<<13 is a DIFFERENT bit —
 * do not conflate).  The volume is FIXED Q8(0.5f) (no per-overlay
 * switch).  The sound rides Sfx_WithPitchPlay (sfx.c:206-238 ->
 * Sd_SfxWithPitchPlay sd_call.c:594-651 — the DIRECT-tone SdUtKeyOnV
 * dispatch with note += (s8)((pitch*5)/127) and the
 * pitch>0 ? ABS(pitch*5)%127 : 127-ABS(pitch*5)%127 fine form).
 *
 * THE LIVENESS LAW (this family's own no-false-positives gate): the
 * site fires only when the chara's anim status EQUALS the site's
 * animStatus arg — and the controller's FIRST switch (the
 * controlState -> Model_AnimStatusSet/KeyframeSet(anim, isActive)
 * stateStep==0 one-shot, model.h:129-151) is what writes it.  Most
 * first-switch cases write the INACTIVE row while the site gates the
 * ACTIVE row — the status is then off by one FOREVER (the only other
 * status writers are ModelAnim_StatusIncrement/Decrement, used by
 * AMUSE1 map6_s04_2.c:2554 and POOL1 map5_s02_2.c:606 only).  Such a
 * site can NEVER fire in the engine: liveMaps carries, per site, the
 * overlays whose compiled arm DOES write the site's status; a row
 * with liveMaps NULL under a known overlay does not fire.  The
 * WILDCARD rows (status -1 — dahlia.c:407/:411 pass the chara's own
 * current status) match whatever the first switch wrote.
 *
 * THE SFX/PITCH LAW — Player_FootstepSfxGet (player_control.c:8932-
 * 9087) at the controller's EVERY update: the floorType switch ->
 * sfxId, the mapIdx override switch (:9014-9070), then the pitch
 * groups (:9072-9086).  The port loads no IPD collision mesh (the
 * port's own documented no-mesh stand-in: it never runs
 * Collision_SurfaceGet, so no floorType exists to read — the
 * stand-in is FloorType_Default -> Sfx_FootstepConcrete + the
 * default pitch group); monster_cybil's floorType is the LITERAL 11
 * (metal).
 * The per-controller overrides (cybil MAP6_S01 -> 1607, dahlia ->
 * 1489/1606, lisa -> 1529, cheryl -> Sfx_CherylFootstep) are carried
 * as the sfxLaw/sfxId/sfxIdOverlay fields.
 */""")
    out.append("#ifndef SH1_NPC_FOOTSTEP_H")
    out.append("#define SH1_NPC_FOOTSTEP_H")
    out.append("")
    out.append("""/* sfxLaw — the site's sfxId selection law (the controller's own
 * Player_FootstepSfxGet + override block):
 *   0  FOOTSTEP_FLOOR — Player_FootstepSfxGet(floorType); the port's
 *                       no-mesh stand-in: FloorType_Default -> sfxId
 *   1  FIXED          — the controller's own unconditional override
 *   2  OVERLAY_PAIR   — the MAP6_S01 override pair (sfxIdOverlay under
 *                       MAP6_S01, else sfxId)
 *   3  METAL_LIT      — monster_cybil's literal floorType 11
 * pitchGroup — 0 the default draw group (pitch0 [-16,15], pitch1
 * [32,95]); 1 the metal group (5/6/10/11: pitch0 [-4,3], pitch1
 * [56,71]) — player_control.c:9072-9086. */""")
    out.append("typedef struct {")
    out.append("    const char *chara;      /* the port chara name (the twin law) */")
    out.append("    int         control;    /* the properties.npc.controlState case */")
    out.append("    int         status;     /* the animStatus arg (-1 = own current) */")
    out.append("    int         kf0;        /* the FIRST mark (the 1<<5 latch) */")
    out.append("    int         kf1;        /* the SECOND mark (the 1<<4 latch, checked FIRST) */")
    out.append("    int         pitchSel;   /* 0 pitch0 / 1 pitch1 */")
    out.append("    int         kfLo;       /* the branch window lo (INCLUSIVE; -1 open) */")
    out.append("    int         kfHi;       /* the branch window hi (EXCLUSIVE; -1 open) */")
    out.append("    int         sfxLaw;     /* the selection law (above) */")
    out.append("    int         sfxId;      /* the id (laws 1/2/3, the stand-in for 0) */")
    out.append("    int         sfxIdOverlay; /* law 2's MAP6_S01 id */")
    out.append("    int         pitchGroup; /* 0 default / 1 metal */")
    out.append("    const char *liveMaps;   /* '|'-joined overlays the site can fire under; NEVER = engine-dead (the first switch never writes the site's status) */")
    out.append("    const char *cite;       /* the verbatim decomp site */")
    out.append("} Sh1NpcFootstepRow;")
    out.append("")
    out.append("static const Sh1NpcFootstepRow k_npcFootstep[] = {")
    for s in sites:
        for cn in twins.get(s["controller"], [s["controller"]]):
            law, sid, sidOv, pg, lawCite = SFX_LAW[s["controller"]]
            lm = s.get("liveMaps") or []
            lms = "|".join(lm) if lm else "NEVER"   # dead rows: no
            # overlay ever matches "NEVER" — the runtime never fires
            # the cite note: the branch window + the liveness
            note = []
            if s["kfLo"] is not None or s["kfHi"] is not None:
                note.append("the arm kf %s..%s" %
                            (s["kfLo"] if s["kfLo"] is not None else "-inf",
                             (s["kfHi"] - 1) if s["kfHi"] is not None else "+inf"))
            if not lm:
                note.append("ENGINE-DEAD (the first switch never writes "
                            "status %d)" % s["status"])
            cite = s["cite"] + (("(" + s["statusRef"] + ")") if s["status"] >= 0
                                else "(wildcard)")
            if note:
                cite += " — " + "; ".join(note)
            out.append(
                "    { %-16s %3d, %4d, %4d, %4d, %d, %5d, %5d, %d, %4d, "
                "%4d, %d, %-30s %s }," % (
                    "%s," % cstr(cn), s["control"], s["status"],
                    s["kf0"], s["kf1"], s["pitchSel"],
                    s["kfLo"] if s["kfLo"] is not None else -1,
                    s["kfHi"] if s["kfHi"] is not None else -1,
                    law, sid, sidOv if sidOv is not None else -1, pg,
                    '"%s",' % lms,
                    cstr(cite)))
    out.append("};")
    out.append("static const int k_npcFootstepCount =")
    out.append("    (int)(sizeof k_npcFootstep / sizeof k_npcFootstep[0]);")
    out.append("")
    out.append("""/* the branch-window law: the engine calls Npc_FootstepSoundPlay at
 * most ONCE per chara per frame; the case's own if/elif/else chain on
 * keyframeIdx picks the ONE call — kfLo/kfHi above model that window
 * (kf in [kfLo, kfHi); -1 = open).  The gate must find EXACTLY ONE
 * matching row per (chara, control, kf) — the resolver's own law. */
/* the fixed volume (chara_util.c:439/:453): Q8(0.5f) */
#define K_NPC_FOOTSTEP_VOL_Q8 128
/* the latch bits (player.h:38-39) */
#define K_NPC_FOOTSTEP_LATCH1 (1u << 4)   /* the kf1 mark */
#define K_NPC_FOOTSTEP_LATCH0 (1u << 5)   /* the kf0 mark */
/* the pitch draw groups (player_control.c:9072-9086; the engine draws
 * from the global kernel LCG at the controller's every update — the
 * port draws at the fire from its own kernel-LCG twin, the documented
 * stand-in: the engine's stream position is session-wide and
 * unprovable in the cutscene walk) */
#define K_NPC_FOOTSTEP_P0_LO(g)  ((g) ? -4 : -16)
#define K_NPC_FOOTSTEP_P0_HI(g)  ((g) ? 3 : 15)
#define K_NPC_FOOTSTEP_P1_LO(g)  ((g) ? 56 : 32)
#define K_NPC_FOOTSTEP_P1_HI(g)  ((g) ? 71 : 95)
""")
    out.append("#endif /* SH1_NPC_FOOTSTEP_H */")
    return "\n".join(out) + "\n"


def main():
    parse_gate_law()
    sites = parse_sites()
    twins = parse_chara_update_funcs_all()
    sfxGet = parse_footstep_sfx_get()

    for s in sites:
        s["liveMaps"] = liveness(s)

    controllers = sorted(set(s["controller"] for s in sites))
    liveRows = sum(1 for s in sites if s["liveMaps"])
    log.info("sites %d, controllers %d, live %d",
             len(sites), len(controllers), liveRows)

    ok = True
    if len(sites) != EXPECT_SITES:
        log.error("DRIFT: %d sites (expected %d)", len(sites), EXPECT_SITES)
        ok = False
    if len(controllers) != EXPECT_CONTROLLERS:
        log.error("DRIFT: %d controllers (expected %d)",
                  len(controllers), EXPECT_CONTROLLERS)
        ok = False
    if liveRows != EXPECT_LIVE:
        log.error("DRIFT: %d live sites (expected %d)", liveRows, EXPECT_LIVE)
        ok = False
    if sfxGet.get("default") != "Sfx_FootstepConcrete":
        log.error("DRIFT: the Default floor arm is %r",
                  sfxGet.get("default"))
        ok = False
    if sfxGet.get("pitchDefault") != [-16, 15, 32, 95]:
        log.error("DRIFT: the default pitch group is %r",
                  sfxGet.get("pitchDefault"))
        ok = False
    if sfxGet.get("pitchMetal") != [-4, 3, 56, 71]:
        log.error("DRIFT: the metal pitch group is %r",
                  sfxGet.get("pitchMetal"))
        ok = False
    if not ok:
        return 1

    # the evidence JSON
    ev = {
        "schema": "SH1X-NPCFOOTSTEP",
        "decomp": "silent-hill-decomp (" +
                 (DECOMP_PIN) + ")",
        "law": "Npc_FootstepSoundPlay (chara_util.c:425-464): the "
               "animStatus/two-mark/two-latch gate, the fixed Q8(0.5f) "
               "volume, the Sfx_WithPitchPlay fire",
        "latches": "1<<4 (kf1) / 1<<5 (kf0) — player.h:38-39",
        "liveness": "the first switch's Model_AnimStatus*(anim, isActive) "
                    "write must equal the site's animStatus arg in the "
                    "compiled overlay (model.h:129-151, anim.h:50)",
        "sfxLaw": "Player_FootstepSfxGet (player_control.c:8932-9087) + "
                  "the per-controller overrides; the port's no-mesh "
                  "stand-in: FloorType_Default",
        "twinLaw": "every map overlay's charaUpdateFuncs (the union — "
                   "the Ending* twins share the BASE controller)",
        "sites": sites,
        "twins": twins,
        "footstepSfxGet": sfxGet,
    }
    for s in ev["sites"]:
        for k in ("_stem", "_overlays", "_firstSwitch"):
            s.pop(k, None)
    with open(os.path.join(REPO, "tools", "npc_footstep.json"), "w") as f:
        json.dump(ev, f, indent=1, sort_keys=True)
    hdr = emit_header(sites, twins, liveRows, sfxGet)
    with open(os.path.join(REPO, "src", "sh1_npc_footstep.h"), "w") as f:
        f.write(hdr)
    log.info("emitted src/sh1_npc_footstep.h (%d site rows x the twin law, "
             "%d live) + tools/npc_footstep.json",
             len(sites), liveRows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
