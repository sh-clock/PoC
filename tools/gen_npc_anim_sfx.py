#!/usr/bin/env python3
"""gen_npc_anim_sfx.py — W183/Sfx802: the NPC per-keyframe anim-SFX law table.

THE LAW (silent-hill-decomp, src/maps/common/chara_util.c:466-562, VERBATIM):

    bool Npc_SfxPlay(s32 animStatus, s_SubCharacter* chara,
                     s32 keyframeIdx, s32 sfxId)
    {
        if (chara->model.anim.status == animStatus)                   // :468
        {
            if (chara->model.anim.keyframeIdx >= keyframeIdx)          // :470
            {
                if (!(chara->properties.npc.flags & PlayerFlag_SfxActive))  // :472
                {
                    switch (sfxId) { <the per-map volume arms> }       // :474-550
                    chara->properties.npc.flags |= PlayerFlag_SfxActive;    // :552
                    return true;                                       // :553
                }
            }
            else
            {
                chara->properties.npc.flags &= ~PlayerFlag_SfxActive;       // :558
            }
        }
        return false;                                                 // :561
    }

PlayerFlag_SfxActive = 1 << 13 (include/bodyprog/player/player.h:47).

THE CALL SITES — the NPC's OWN controller runs this EVERY update, from the
controller's SECOND `switch (properties.npc.controlState)` (the per-frame
switch that runs unconditionally — the FIRST switch's Model_AnimStatus*
writes are stateStep==0 one-shots, model.h:129-151).  The engine's frame
order: the driver's Chara_AnimStateSet (updateWorldObjects,
game_sys_states.c:139) -> Game_NpcUpdate (game_sys_states.c:183) ->
charaUpdateFuncs[charaId] (npc_main.c:356) -> <X>_Update ->
<X>_ControlUpdate (the Npc_SfxPlay gate) -> <X>_AnimUpdate (the keyframe
advance — the gate reads the PREVIOUS tick's keyframeIdx, dahlia.c:42-44).

This tool sweeps EVERY controller under <decomp>/src/maps/common/
characters/*.c for Npc_SfxPlay call sites, extracts each site's
(controlState case, animStatus argument, keyframeIdx, sfxId, the if/else
arm selection, the #if map guard) verbatim, and emits:
  tools/npc_anim_sfx.json        — the evidence (one row per site, with
                                   the file:line cite)
  src/sh1_npc_anim_sfx.h         — the compiled table (regenerated; NEVER
                                   hand-edited)

The chara names: every charaId whose per-map charaUpdateFuncs entry routes
to the site's controller (the twin law, map7_s03/header.c:147-153 —
Chara_Dahlia AND Chara_EndingDahlia -> Dahlia_Update; the same emission
law as tools/gen_npc_state_map.py).  The volume table
(chara_util.c:474-550) is parsed from the decomp switch itself, never
hand-transcribed.

Usage: python3 tools/gen_npc_anim_sfx.py [DECOMP_ROOT]
       (default $SH1_DECOMP or /home/z/my-project/repos/shdecomp;
       -v INFO, -vv DEBUG)
Exit 0 = the table emitted + the drift discipline (23 sites / 6
controllers / the 5 branched pairs) re-derived; 1 = any mismatch.
"""
import json
import logging
import os
import re
import sys

log = logging.getLogger("gen_npc_anim_sfx")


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
          os.environ.get("SH1_DECOMP", "/home/z/my-project/repos/shdecomp"))
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHARS_DIR = os.path.join(DECOMP, "src", "maps", "common", "characters")
INC_DIR = os.path.join(DECOMP, "include", "maps", "common", "characters")
CHARA_UTIL = os.path.join(DECOMP, "src", "maps", "common", "chara_util.c")
MAP7_S03_HDR = os.path.join(DECOMP, "src", "maps", "map7_s03", "header.c")
CHARA_H = os.path.join(DECOMP, "include", "bodyprog", "chara", "chara.h")

# the drift discipline — the decomp's own census (re-derived at every run;
# a controller edit that moves a site FAILS the regen loudly)
EXPECT_SITES = 23
EXPECT_CONTROLLERS = 6
EXPECT_BRANCHED = 5          # the kf if/else pairs (4) + the map pair (1)

CALL = re.compile(r"Npc_SfxPlay\s*\(")
SWITCH = re.compile(r"switch\s*\(\s*\w+(?:Props)?\.controlState\s*\)")
CASE_LINE = re.compile(r"^\s*case\s+([A-Za-z_0-9]+)\s*:")
IF_LINE = re.compile(r"^\s*if\s*\((.*?)\)\s*$")
ELSE_LINE = re.compile(r"^\s*else\s*$")
BRACE_OPEN = re.compile(r"\{")
BRACE_CLOSE = re.compile(r"\}")
COND_KF = re.compile(r"(\w+)->model\.anim\.keyframeIdx\s*<\s*(\d+)")
COND_MAP = re.compile(r"g_SavegamePtr->mapIdx\s*==\s*MapIdx_(\w+)")
ARG_STATUS_SELF = re.compile(r"^(\w+)->model\.anim\.status$")
ARG_STATUS_LIT = re.compile(
    r"^ANIM_STATUS\s*\(\s*([A-Za-z_]+)_([A-Za-z0-9_]+)\s*,\s*(true|false)\s*\)$")
ARG_INT = re.compile(r"^(-?\d+)$")
ARG_SFX = re.compile(r"^(Sfx_[A-Za-z0-9_]+)$")
PP_IF = re.compile(r"^\s*#\s*if\s+defined\s*\(\s*(\w+)\s*\)")
PP_ELIF = re.compile(r"^\s*#\s*elif\b")
PP_ELSE = re.compile(r"^\s*#\s*else\b")
PP_ENDIF = re.compile(r"^\s*#\s*endif\b")


def parse_enum(header, prefix, kind):
    """the <Prefix><Kind> enum -> ({name: value}, [order]) (the state map's
    own parser — the anim enums carry their own values, dahlia.h:39-67)."""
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


def pp_guard_stack(lines):
    """per 0-based line index: the ACTIVE #if defined() guard name (the
    innermost enclosing `#if defined(X)` with no #else taken), else None.
    Only the single-name `#if defined(X)` form occurs at these sites
    (lisa.c:287)."""
    stack, out = [], [None] * len(lines)
    for i, ln in enumerate(lines):
        m = PP_IF.match(ln)
        if m:
            stack.append(m.group(1))
            continue
        if PP_ELSE.match(ln):
            if stack:
                stack[-1] = None          # the #else arm: the site is OUT
            continue
        if PP_ENDIF.match(ln):
            if stack:
                stack.pop()
            continue
        out[i] = stack[-1] if stack and stack[-1] else (
            stack[-2] if len(stack) > 1 and stack[-2] else None) if stack else None
    return out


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
    """the switch body -> [(labels, lines, startLine)] (the state map's
    splitter, extended to keep the absolute line numbers for the cites)."""
    lines = body.splitlines()
    groups, cur_labels, cur_lines, started = [], [], [], False
    cur_start = 0                # the group's first body-line index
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


def arm_of(lines, idx, guards):
    """the Npc_SfxPlay call at lines[idx]: (branchKind, arm, branchArg).

    branchKind: '' unbranched / 'kf' the `keyframeIdx < K` if/else /
    'map' the `mapIdx == MapIdx_X` if/else.  arm: 0 = the if arm,
    1 = the else arm.  Walks BACKWARDS to the nearest unclosed `if (...)`
    header at the same nesting depth (these bodies are single-level)."""
    depth = 0
    for i in range(idx - 1, -1, -1):
        ln = lines[i]
        depth += len(BRACE_CLOSE.findall(ln)) - len(BRACE_OPEN.findall(ln))
        if depth < 0:
            # the enclosing `{` of an if/else arm — its header is above
            hdr = i - 1
            while hdr >= 0 and not IF_LINE.match(lines[hdr]) \
                    and not ELSE_LINE.match(lines[hdr]):
                hdr -= 1
            if hdr < 0:
                return "", 0, None
            if ELSE_LINE.match(lines[hdr]):
                # the else arm: its own `{` follows; the paired if is above
                h2 = hdr - 1
                while h2 >= 0 and not IF_LINE.match(lines[h2]):
                    h2 -= 1
                if h2 < 0:
                    return "", 0, None
                m = COND_KF.search(lines[h2])
                if m:
                    return "kf", 1, int(m.group(2))
                m = COND_MAP.search(lines[h2])
                if m:
                    return "map", 1, m.group(1)
                return "", 0, None
            m = COND_KF.search(lines[hdr])
            if m:
                return "kf", 0, int(m.group(2))
            m = COND_MAP.search(lines[hdr])
            if m:
                return "map", 0, m.group(1)
            return "", 0, None
    return "", 0, None


def parse_sites():
    """every Npc_SfxPlay site: the per-controller census with the branch
    law + the #if guard, verbatim from the decomp."""
    sites = []
    for f in sorted(os.listdir(CHARS_DIR)):
        if not f.endswith(".c"):
            continue
        stem = f[:-2]
        path = os.path.join(CHARS_DIR, f)
        src = open(path, encoding="utf-8", errors="replace").read()
        if "Npc_SfxPlay" not in src:
            continue
        lines = src.splitlines()
        guards = pp_guard_stack(lines)
        enums = {}                    # prefix -> (ctrl rows, anim rows)
        for m in SWITCH.finditer(src):
            a, b = switch_span(src, m.start())
            body = src[a:b]
            off = src[:a].count("\n")           # the body's first line idx
            for labels, glines, gstart in split_cases(body):
                if labels == ["default"] or not labels:
                    continue
                if "Control" not in labels[0]:
                    continue
                prefix = labels[0].split("Control")[0]
                if prefix not in enums:
                    hdr = os.path.join(INC_DIR, stem + ".h")
                    crows, _co = ({}, [])
                    arows, _ao = ({}, [])
                    if os.path.isfile(hdr):
                        (crows, _co), (arows, _ao) = (
                            parse_enum(hdr, prefix, "Control"),
                            parse_enum(hdr, prefix, "Anim"))
                    enums[prefix] = (crows, arows)
                ctrl, anim = enums[prefix]
                for li, ln in enumerate(glines):
                    if not CALL.search(ln):
                        continue
                    # balance the parens to the call's matching close (the
                    # ANIM_STATUS(...) argument carries its own pair; the
                    # `if (Npc_SfxPlay(...))` return-value form wraps the
                    # call in one more pair — cybil.c:485)
                    ci = CALL.search(ln).end()
                    depth, ce = 1, ci
                    while ce < len(ln) and depth:
                        if ln[ce] == "(":
                            depth += 1
                        elif ln[ce] == ")":
                            depth -= 1
                        ce += 1
                    if depth:
                        log.error("%s: unparsable Npc_SfxPlay line %d: %r",
                                  f, off + li + 1, ln)
                        sys.exit(1)
                    inner = ln[ci:ce - 1]
                    # split at TOP-LEVEL commas only (the ANIM_STATUS(...)
                    # argument carries its own comma)
                    args, depth, cur = [], 0, []
                    for ch in inner:
                        if ch == "(":
                            depth += 1
                        elif ch == ")":
                            depth -= 1
                        if ch == "," and depth == 0:
                            args.append("".join(cur).strip())
                            cur = []
                        else:
                            cur.append(ch)
                    args.append("".join(cur).strip())
                    if len(args) != 4:
                        log.error("%s: unexpected Npc_SfxPlay arity: %r",
                                  f, ln.strip())
                        sys.exit(1)
                    status = None
                    a0 = args[0]
                    m2 = ARG_STATUS_SELF.match(a0)
                    if m2:
                        status = -1        # the site's own current status
                    else:
                        m2 = ARG_STATUS_LIT.match(a0)
                        if m2:
                            animName = "%s_%s" % (m2.group(1), m2.group(2))
                            if not animName.startswith(prefix + "Anim"):
                                log.error("%s: anim enum %s outside the %s "
                                          "controller", f, animName, prefix)
                                sys.exit(1)
                            if animName not in anim:
                                log.error("%s: unknown anim enum %s",
                                          f, animName)
                                sys.exit(1)
                            status = anim[animName] * 2 + (
                                1 if m2.group(3) == "true" else 0)
                        else:
                            m2 = ARG_INT.match(a0)
                            if m2:
                                status = int(m2.group(1))   # the bare-int form
                            else:
                                log.error("%s: unparsable animStatus %r",
                                          f, a0)
                                sys.exit(1)
                    kf = int(args[2])
                    sfxName = args[3]
                    m3 = re.search(r"(\d+)", sfxName)
                    if not m3:
                        log.error("%s: sfxId carries no number: %r",
                                  f, sfxName)
                        sys.exit(1)
                    sfxId = int(m3.group(1))
                    kind, arm, barg = arm_of(glines, li, guards)
                    lineNo = off + gstart + li + 1   # 1-based in the file
                    # (W183 salvage repair: gstart = the case group's own
                    # first body-line index within the switch body — the
                    # old `off + li + 1` form offset EVERY case's lines
                    # from the SWITCH's first case, so all cites clus-
                    # tered at the switch head (dahlia's 8 rows all cited
                    # :357-362; the true calls sit at :371-:423).)
                    ctrlName = labels[0]
                    ctrlVal = ctrl.get(ctrlName)
                    if ctrlVal is None:
                        log.error("%s: unknown control enum %s",
                                  f, ctrlName)
                        sys.exit(1)
                    sites.append({
                        "file": "src/maps/common/characters/%s" % f,
                        "line": lineNo,
                        "controller": prefix,       # e.g. "Dahlia"
                        "control": ctrlVal,
                        "controlName": ctrlName,
                        "status": status,
                        "statusNote": ("own current status (trivially true)"
                                       if status < 0 else
                                       ("ANIM_STATUS(%s, %s) = %d"
                                        % (re.search(r"([A-Za-z_]+)_",
                                                     args[0]).group(0)[:-1],
                                           "true", status)
                                        if "ANIM_STATUS" in args[0]
                                        else "the bare packed int")),
                        "keyframe": kf,
                        "sfxId": sfxId,
                        "sfxName": sfxName,
                        "branchKind": kind,
                        "branchArm": arm,
                        "branchArg": barg,
                        "mapGuard": guards[lineNo - 1],
                        "cite": "src/maps/common/characters/%s:%d (%s)"
                                % (f, lineNo, ctrlName),
                    })
    return sites


def parse_chara_update_funcs():
    """map7_s03/header.c's charaUpdateFuncs -> {controller fn prefix:
    [charaId names]} — the twin law (the state map generator's own
    parser: the array is INDEXED by e_CharaId; the Ending*/Incubator
    twins share the BASE controller)."""
    src = open(MAP7_S03_HDR, encoding="utf-8", errors="replace").read()
    i = src.find("charaUpdateFuncs")
    i = src.find("{", i)
    j = src.find("};", i)
    body = src[i:j]
    ids = {}
    hsrc = open(CHARA_H, encoding="utf-8", errors="replace").read()
    # W187 repair: the enum anchor is the `typedef enum _CharaId` SITE —
    # a bare find("_CharaId") anchors on chara.h:19's `e_CharaId`
    # COMMENT ("`e_CharaId` of the last common enemy character") and
    # parses the CharaFlag enum instead (0 rows, twins={}, every row
    # emitted under the BASE name alone — the Ending* twin instances
    # of the LAST* finale never matched at the runtime hook).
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


# ---- the volume switch (chara_util.c:474-550) ---------------------------
VOL_CALL = re.compile(
    r"Sfx_WithFlagsPlay\s*\(\s*sfxId\s*,\s*[^,]*,\s*(Q8(?:_CLAMPED)?\([^)]*\))"
    r"\s*,\s*(SfxFlag_\w+)\s*\)")
CASE_LABEL = re.compile(r"^\s*case\s+(Sfx_\w+)\s*:")


def vol_of(txt):
    """Q8(x) -> the int Q8 value (Q8_CLAMPED clamps to 255,
    fixed_point.h:295-304)."""
    m = re.match(r"Q8_CLAMPED\s*\(\s*([0-9.]+)f?\s*\)", txt)
    if m:
        v = int(round(float(m.group(1)) * 256))
        return max(0, min(255, v))
    m = re.match(r"Q8\s*\(\s*([0-9.]+)f?\s*/\s*([0-9.]+)f?\s*\)", txt)
    if m:
        return int(round((float(m.group(1)) / float(m.group(2))) * 256))
    m = re.match(r"Q8\s*\(\s*([0-9.]+)f?\s*\)", txt)
    if m:
        return int(round(float(m.group(1)) * 256))
    raise SystemExit("unparsable volume %r" % txt)


def flag_of(txt):
    return {"SfxFlag_None": 0, "SfxFlag_Mono": 1,
            "SfxFlag_NoDistAtten": 2, "SfxFlag_UpdateAttribs": 4}[txt]


def parse_volume_switch():
    """chara_util.c:466-562's per-map switch -> [(maps, sfxId, volQ8,
    flags, cite)] + the default arm."""
    src = open(CHARA_UTIL, encoding="utf-8", errors="replace").read()
    lines = src.splitlines()
    rows, default = [], None
    maps = []            # the active #if/#elif arm's overlay list
    pending = []         # the case labels since the last call
    # W183 salvage repair: the scan is bounded to the Npc_SfxPlay BODY —
    # the whole-file form broke on the FIRST `default:` label of ANY
    # earlier function in chara_util.c (the premature-break bug: the
    # default arm stayed None => the drift gate red) — the decomp's own
    # definition site is the anchor (chara_util.c:466).
    fn_start = 0
    for k, ln in enumerate(lines):
        if ln.startswith("bool Npc_SfxPlay("):
            fn_start = k
            break
    for i, ln in enumerate(lines[fn_start:], start=fn_start):
        m = PP_IF.match(ln)
        if m:
            maps = [m.group(1)]
            pending = []
            continue
        if PP_ELIF.match(ln):
            # W187 repair: the `#elif defined(A) || defined(B) ...`
            # DISJUNCTION arms — the old PP_IF carried `elif`, so an
            # `#elif defined(MAP3_S00) || ...` line matched PP_IF FIRST
            # and kept only the FIRST overlay (chara_util.c:495/:504/
            # :509/:516 lost MAP5_S02/MAP5_S03, MAP4_S04/MAP7_S00,
            # MAP4_S01, MAP3_S06 — e.g. Cybil's 1368-1370 under
            # MAP4_S01 wrongly took the 128 default instead of 64).
            # Every defined() name of the arm, deduped, order kept.
            maps = []
            for x in re.findall(r"defined\s*\(\s*(\w+)\s*\)", ln):
                if x not in maps:
                    maps.append(x)
            pending = []
            continue
        if PP_ENDIF.match(ln):
            maps = []
            pending = []
            continue
        m = CASE_LABEL.match(ln)
        if m and maps:
            pending.append(int(re.search(r"(\d+)", m.group(1)).group(1)))
            continue
        if maps and pending:
            m = VOL_CALL.search(ln)
            if m:
                for sid in pending:
                    rows.append({
                        "maps": list(maps), "sfxId": sid,
                        "volQ8": vol_of(m.group(1)),
                        "flags": flag_of(m.group(2)),
                        "cite": "src/maps/common/chara_util.c:%d" % (i + 1),
                    })
                pending = []
            continue
        if not maps and "default:" in ln:
            # the default arm: the next Sfx_WithFlagsPlay line
            for j in range(i, min(i + 6, len(lines))):
                m = VOL_CALL.search(lines[j])
                if m:
                    default = {
                        "volQ8": vol_of(m.group(1)),
                        "flags": flag_of(m.group(2)),
                        "cite": "src/maps/common/chara_util.c:%d" % (j + 1),
                    }
                    break
            break
    return rows, default


def emit_header(sites, twins, volRows, default):
    def cstr(s):
        return '"%s"' % s.replace('"', '\\"')

    out = []
    out.append("""/* sh1_npc_anim_sfx.h — GENERATED by tools/gen_npc_anim_sfx.py
 * (the NPC per-keyframe animation SFX law; NEVER hand-edit — regenerate).
 *
 * THE LAW — src/maps/common/chara_util.c:466-562 (Npc_SfxPlay), run from
 * the NPC's OWN controller every update (the per-frame controlState
 * switch — e.g. dahlia.c:354-426's second switch, npc_main.c:356 the
 * charaUpdateFuncs dispatch, game_sys_states.c:183 Game_NpcUpdate inside
 * the cutscene's own EventCallback update):
 *
 *   if (chara->model.anim.status == animStatus)                     :468
 *       if (chara->model.anim.keyframeIdx >= keyframeIdx)           :470
 *           if (!(flags & PlayerFlag_SfxActive)) {                  :472
 *               switch (sfxId) { the per-map volume arms }          :474-550
 *               flags |= PlayerFlag_SfxActive;                      :552
 *           } else (kf < mark) flags &= ~PlayerFlag_SfxActive;     :558
 *
 * PlayerFlag_SfxActive = 1 << 13 (player.h:47 — the properties.npc.flags
 * word; the FOOTSTEP twin Npc_FootstepSoundPlay uses the DIFFERENT bits
 * 1<<4/1<<5, chara_util.c:437-460 — do not conflate them).
 *
 * The sounds fire from INSIDE the animation advance — the controller's
 * own ControlUpdate runs BEFORE its AnimUpdate (dahlia.c:42-44), so the
 * gate reads the keyframeIdx the PREVIOUS tick advanced.  The engine
 * measured form (the real-disc harness, LAST3): 1670 + 1674 + 1675 +
 * the SD_Call BGM families — the port's driver rows carry 1670 only
 * (map7_s03_3.c:6132); 1674/1675 are THIS law (DahliaControl_19, kf
 * 170/177 while ANIM_STATUS(DahliaAnim_19,true)=39).
 *
 * The chara names: every charaId whose per-map charaUpdateFuncs entry
 * routes to the site's controller (map7_s03/header.c:147-153 — the
 * Ending-family and Incubator twins share the BASE controller:
 * Chara_Dahlia AND
 * Chara_EndingDahlia -> Dahlia_Update).
 */""")
    out.append("#ifndef SH1_NPC_ANIM_SFX_H")
    out.append("#define SH1_NPC_ANIM_SFX_H")
    out.append("")
    out.append("""/* ONE site row.  branchKind/branchArm/branchArg model the site's own
 * if/else arm selection — the engine calls Npc_SfxPlay at most ONCE per
 * chara per frame, the arm chosen by the site's own condition:
 *   branchKind 0 (unbranched)  — the only call in the case
 *   branchKind 1 (kf)          — `keyframeIdx < branchArg` ? arm 0 : arm 1
 *   branchKind 2 (map)         — `mapIdx == branchArgName` ? arm 0 : arm 1
 * maps: NULL = the site compiles under EVERY overlay; else the '|'-joined
 * #if defined() guard list (the site exists only under those overlays). */""")
    out.append("typedef struct {")
    out.append("    const char *chara;      /* the port chara name(s) (the twin law) */")
    out.append("    int         control;    /* the properties.npc.controlState case */")
    out.append("    int         status;     /* the animStatus arg (-1 = the site's own current status) */")
    out.append("    int         keyframe;   /* the keyframeIdx arg (fires at >=) */")
    out.append("    int         sfxId;      /* the sfxId arg */")
    out.append("    int         branchKind; /* 0 none / 1 kf / 2 map */")
    out.append("    int         branchArm;  /* 0 the if arm / 1 the else arm */")
    out.append("    int         branchArg;  /* the kf threshold (kind 1) */")
    out.append("    const char *branchMap;  /* the map name (kind 2) */")
    out.append("    const char *maps;       /* the #if guard list (NULL = every) */")
    out.append("    const char *cite;       /* the verbatim decomp site */")
    out.append("} Sh1NpcAnimSfxRow;")
    out.append("")
    out.append("static const Sh1NpcAnimSfxRow k_npcAnimSfx[] = {")
    for s in sites:
        for cn in twins.get(s["controller"], [s["controller"]]):
            kind = {"": 0, "kf": 1, "map": 2}[s["branchKind"]]
            bmap = s["branchArg"] if s["branchKind"] == "map" else None
            barg = s["branchArg"] if s["branchKind"] == "kf" else -1
            note = []
            if s["branchKind"]:
                note.append("the %s arm of `%s`"
                            % ("if" if s["branchArm"] == 0 else "else",
                               ("keyframeIdx < %d" % s["branchArg"])
                               if s["branchKind"] == "kf"
                               else ("mapIdx == %s" % bmap)))
            if s["mapGuard"]:
                note.append("#if defined(%s)" % s["mapGuard"])
            cite = s["cite"]
            if note:
                cite += " — " + "; ".join(note)
            out.append("    { %-15s %3d, %4d, %4d, %4d, %d, %d, %4d, %-11s %-11s %s }," % (
                "%s," % cstr(cn), s["control"], s["status"], s["keyframe"],
                s["sfxId"], kind, s["branchArm"], barg,
                ("%s," % cstr(bmap)) if bmap else "NULL,",
                ("%s," % cstr(s["mapGuard"])) if s["mapGuard"] else "NULL,",
                cstr(cite)))
    out.append("};")
    out.append("static const int k_npcAnimSfxCount =")
    out.append("    (int)(sizeof k_npcAnimSfx / sizeof k_npcAnimSfx[0]);")
    out.append("")
    out.append("""/* THE VOLUME LAW — chara_util.c:474-550, parsed from the decomp switch
 * itself (never hand-transcribed).  The switch is compiled PER MAP
 * OVERLAY; the rows below are the arms, `maps` the |-joined overlay
 * list the arm compiles under.  The DEFAULT (chara_util.c:548-550) is
 * Q8(0.5f) / SfxFlag_None — k_npcSfxVolDefault.  A sound whose id has
 * no row under the CURRENT overlay takes the default (the engine's own
 * switch fall-through). */""")
    out.append("typedef struct { int sfxId; const char *maps; int volQ8; int flags; } Sh1NpcSfxVolRow;")
    out.append("static const Sh1NpcSfxVolRow k_npcSfxVol[] = {")
    for r in volRows:
        out.append('    { %4d, %-40s %3d, %d },  /* %s */' % (
            r["sfxId"], cstr("|".join(r["maps"])) + ",", r["volQ8"],
            r["flags"], r["cite"]))
    out.append("};")
    out.append("static const int k_npcSfxVolCount =")
    out.append("    (int)(sizeof k_npcSfxVol / sizeof k_npcSfxVol[0]);")
    out.append("/* the default arm (:548-550): Q8(0.5f), SfxFlag_None */")
    out.append("#define K_NPC_SFX_VOL_DEFAULT_Q8 %d" % default["volQ8"])
    out.append("#define K_NPC_SFX_VOL_DEFAULT_FLAGS %d" % default["flags"])
    out.append("")
    out.append("#endif /* SH1_NPC_ANIM_SFX_H */")
    return "\n".join(out) + "\n"


def main():
    sites = parse_sites()
    twins = parse_chara_update_funcs()
    volRows, default = parse_volume_switch()

    # ---- the drift discipline (the decomp's own census) ----------------
    controllers = sorted(set(s["controller"] for s in sites))
    branched = set()
    for s in sites:
        if s["branchKind"]:
            branched.add((s["file"], s["control"], s["branchKind"]))
    log.info("sites %d, controllers %d, branched pairs %d",
             len(sites), len(controllers), len(branched))
    ok = True
    if len(sites) != EXPECT_SITES:
        log.error("DRIFT: %d sites (expected %d) — re-audit the new site "
                  "against the runtime hook", len(sites), EXPECT_SITES)
        ok = False
    if len(controllers) != EXPECT_CONTROLLERS:
        log.error("DRIFT: %d controllers (expected %d)",
                  len(controllers), EXPECT_CONTROLLERS)
        ok = False
    if len(branched) != EXPECT_BRANCHED:
        log.error("DRIFT: %d branched pairs (expected %d)",
                  len(branched), EXPECT_BRANCHED)
        ok = False
    if default is None or default["volQ8"] != 128 or default["flags"] != 0:
        log.error("DRIFT: the default arm is %r (expected Q8(0.5)/None)",
                  default)
        ok = False
    if not ok:
        return 1

    # ---- the evidence JSON ---------------------------------------------
    ev = {
        "schema": "SH1X-NPCANIMSFX",
        "decomp": os.path.abspath(DECOMP),
        "law": "Npc_SfxPlay (chara_util.c:466-562): the animStatus/keyframeIdx/"
               "PlayerFlag_SfxActive gate + the per-map volume switch",
        "latch": "PlayerFlag_SfxActive = 1<<13 (player.h:47)",
        "callers": "the NPC controllers' per-frame controlState switch "
                   "(npc_main.c:356 charaUpdateFuncs dispatch, "
                   "game_sys_states.c:183 Game_NpcUpdate)",
        "twinLaw": "map7_s03/header.c:147-153 charaUpdateFuncs (the "
                   "Ending*/Incubator twins share the BASE controller)",
        "sites": sites,
        "twins": twins,
        "volumes": volRows,
        "volumeDefault": default,
    }
    with open(os.path.join(REPO, "tools", "npc_anim_sfx.json"), "w") as f:
        json.dump(ev, f, indent=1, sort_keys=True)
    hdr = emit_header(sites, twins, volRows, default)
    with open(os.path.join(REPO, "src", "sh1_npc_anim_sfx.h"), "w") as f:
        f.write(hdr)
    log.info("emitted src/sh1_npc_anim_sfx.h (%d site rows x the twin law, "
             "%d volume rows) + tools/npc_anim_sfx.json",
             len(sites), len(volRows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
