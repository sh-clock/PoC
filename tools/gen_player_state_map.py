#!/usr/bin/env python3
"""gen_player_state_map.py — W137: Harry's cutscene states -> anim status.

A driver's Event_CharaAnimCmdExecute(CharaAnimCmd_SetState, &PLAYER_CHARA(),
N, false) runs once, at its STEP: Player_AnimStateSet (src/maps/common/
characters/player.c:597-629) sets PLAYER_EXTRA().state = N, and the overlay's
own copy of sharedFunc_800CDAA8_0_s02 writes the status in `case N`:

  func_8007FB94(player, extra, key)   status     = row.status      (player_control.c:8817)
  func_8007FC48(player, extra, key)   status     = row.status + 1  (player_control.c:8852)
  Model_AnimStatusSet(model, A, act)  status     = A * 2 + act     (model.h:146)

`row` is the first g_MapOverlayHdr.field_38 row with status_2 == key. The
case is compiled per map (#ifdef HAS_PlayerState_UnkN, #ifdef MAP1_S03 ...), so
the function is run through the preprocessor once per overlay. No case, or no
row: the engine writes nothing and the old animation goes on (status -1).

Reads the drivers' states from tools/driver_semantics.json, the decomp
(SH1_DECOMP) and the overlays (SH1_VIN); writes tools/player_state_map.json and
src/sh1_player_state_map.h. --check compares instead of writing.
"""
import json
import logging
import os
import re
import subprocess
import sys

log = logging.getLogger("gen_player_state_map")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dump_map_tables as dmt  # noqa: E402

DEC = os.environ.get("SH1_DECOMP", dmt.DEFAULT_DECOMP)
VIN = os.environ.get("SH1_VIN", dmt.DEFAULT_VIN)
SHARED = "include/maps/common/shared/sharedFunc_800CDAA8_0_s02.h"
ANIM_STATUS = os.path.join(HERE, "cutscene_anim_status.json")
RESET = 52          # PlayerState_Reset, player.h:124


def enum_values(path, prefix):
    """the plain `Name = N` / `Name` list of one enum"""
    out, n = {}, 0
    for line in open(path, errors="replace"):
        m = re.match(r"\s*(" + prefix + r"\w+)\s*(?:=\s*(\d+|NO_VALUE))?\s*,?\s*(?://.*)?$", line)
        if m:
            n = -1 if m[2] == "NO_VALUE" else int(m[2]) if m[2] else n
            out[m[1]] = n
            n += 1
    return out


def preprocessed(overlay):
    """the first switch of the shared function as `overlay` compiles it:
    {state name: [(line, body text)]}"""
    m = overlay.lower()
    hdr = open(f"{DEC}/include/decomp/version.h").read() + "\n" + \
        open(f"{DEC}/include/maps/{m.split('_')[0]}/{m}.h").read()
    src = open(f"{DEC}/{SHARED}").read()
    text = "\n".join(l for l in hdr.split("\n") if not re.match(r"\s*#\s*include", l))
    text += '\n#line 1 "shared"\n' + "\n".join(
        "" if re.match(r"\s*#\s*include", l) else l for l in src.split("\n"))
    out = subprocess.run([os.environ.get("CC", "cc"), "-E", "-x", "c", "-undef",
                          "-nostdinc", "-DVER_USA", f"-D{overlay}", "-"], input=text,
                         capture_output=True, text=True, check=True).stdout
    line, cases, cur, seen = 0, {}, None, 0
    for l in out.split("\n"):
        k = re.match(r'# (\d+) "shared"', l)
        if k:
            line = int(k[1]) - 1
            continue
        line += 1
        if re.match(r"\s*switch \(.*\.state\)|\s*switch \(PLAYER_EXTRA", l):
            seen += 1
        if seen != 1:
            continue
        c = re.match(r" {8}case (PlayerState_\w+):", l)
        if c:
            cur = cases.setdefault(c[1], [])
        elif re.match(r" {8}default:", l):
            cur = None
        elif cur is not None:
            cur.append((line, l))
    return cases


def resolve(state, name, cases, table, anims):
    if name not in cases:
        return {"status": -1, "form": "no-case",
                "cite": f"no `case {name}` in this overlay (its map header has no HAS_{name})"}
    body = cases[name]
    hits = []
    for n, l in body:
        k = re.search(r"func_8007F(B94|C48)\(player, extra, (?:ANIM_STATUS\((\d+), (true|false)\)|(\d+))\)", l)
        if k:
            key = int(k[4]) if k[4] else int(k[2]) * 2 + (k[3] == "true")
            hits.append(("f" + k[1].lower()[-3:], key, n))
        k = re.search(r"Model_AnimStatusSet\(&player->model, (HarryAnim_\w+), (true|false)\)", l)
        if k:
            hits.append(("direct", anims[k[1]] * 2 + (k[2] == "true"), n))
    hits = list(dict.fromkeys(hits))
    if len({h[:2] for h in hits}) != 1:
        raise SystemExit(f"{name}: {len(hits)} status writes in one case: {hits}")
    form, key, n = hits[0]
    cite = f"{SHARED}:{n}"
    if form == "direct":
        return {"status": key, "form": form, "cite": cite}
    for i, r in enumerate(table[:40]):
        if r[1] == key:
            return {"status": (r[0] & 0xFF) + (form == "fc48"), "form": form, "key": key,
                    "row": i, "cite": cite + f", g_MapHeaderTable_38 row {i}"}
    return {"status": -1, "form": form, "key": key, "cite": cite + ", no table row"}


def main():
    global _argv
    # log law (W155): default WARNING (quiet success); -v INFO; -vv DEBUG.
    # --check stays first-class; the -v/-vv tokens ride along harmlessly.
    _lvl = logging.WARNING
    _argv = list(sys.argv[1:])
    for _a in list(_argv):
        if _a in ("-v", "--verbose"):
            _lvl = logging.INFO
            _argv.remove(_a)
        elif _a in ("-vv", "--debug"):
            _lvl = logging.DEBUG
            _argv.remove(_a)
    logging.basicConfig(level=_lvl, format="%(levelname)s %(message)s")
    _sem = json.load(open(f"{HERE}/driver_semantics.json"))
    D = dict(_sem["drivers"])
    # W222-B1 (THE FREEZE SEAM): the eventFns entries ride the SAME body
    # scan. The composite '<OVERLAY>/<fnName>' keys cannot collide with a
    # DMS base (the stems never carry '/'), and every family this loop
    # reads (fnGroups/charaStates/awaitAnims) exists on the eventFns form
    # (the collector's SAME per-family sweep, W221). Before this merge the
    # pier pilot's own Player_ControlFreeze (map6_s02_2.c:166, case 0 of
    # func_800CF0B8) produced NO k_playerControlCalls row -- the walk never
    # froze Harry at step 0 (and no Unfreeze/kf-gate rows for the family's
    # later scenes). The runtime lookup keys by the staged base name, which
    # for the event-fn arm IS the composite name (sh1_dms_driver_attach's
    # no-DMS branch, W221) -- the rows resolve on the same walk.
    D.update(_sem.get("eventFns") or {})
    states = {v: k for k, v in enum_values(f"{DEC}/include/bodyprog/player/player.h", "PlayerState_").items()}
    anims = enum_values(f"{DEC}/include/maps/common/characters/harry.h", "HarryAnim_")
    out, resets, nexts, cache = {}, [], [], {}
    for name, d in sorted(D.items()):
        for gi, g in enumerate(d["fnGroups"]):
            ov, (src, fn) = g["overlay"], g["fn"].split(":")
            want = {RESET}
            for r in d["charaStates"] + d["awaitAnims"]:
                if (r["target"] == "PLAYER" and r["fnGroup"] == gi and r["overlay"] == ov
                        and r.get("state") is not None):
                    want.add(r["state"])
            if ov not in cache:
                cache[ov] = (preprocessed(ov), dmt.dump_map(VIN, f"{DEC}/configs/USA/maps", ov.lower())["rows"])
            cases, rows = cache[ov]
            # a case may leave for another state at a keyframe (161 -> 189)
            for st in sorted(want):
                body = "\n".join(l for _, l in cases.get(states[st], []))
                k = re.search(r"if \(player->model\.anim\.keyframeIdx == (\d+)\)\s*\{\s*"
                              r"PLAYER_EXTRA\(\)\.state|if \(player->model\.anim\.keyframeIdx == (\d+)\)\s*"
                              r"\{\s*Player_ExtraStateSet\(player, extra, (PlayerState_\w+)\)", body)
                if k and k[3]:
                    n = next(v for v, name_ in states.items() if name_ == k[3])
                    want.add(n)
                    nexts.append({"name": name, "fnGroup": gi, "state": st, "keyframe": int(k[2]), "next": n,
                                  "cite": f"{SHARED}:{next(i for i, l in cases[states[st]] if 'Player_ExtraStateSet' in l)}"})
            for s in sorted(want):
                out.setdefault(name, {}).setdefault(str(gi), {})[str(s)] = dict(
                    resolve(s, states[s], cases, rows, anims), overlay=ov)
            # the calls that change his state without a SetState:
            #  0 Player_ControlFreeze: state 52 at once (player.c:266)
            #  1 CharaAnimCmd_AnimReset, on every tick of the step: asks for state 52
            #    (player.c:631), the running case grants it at its end (player.h:569)
            #  2 Player_ControlUnfreeze(false): gameplay's idle, by a blend (player.c:323)
            #  3 Player_ControlUnfreeze(true): the idle pose itself (player.c:305-320)
            text = open(f"{DEC}/src/maps/{ov.lower()}/{src}").read()
            a = re.search(r"^void " + fn + r"\(void\)[^\n]*\n\{", text, re.M)
            body, step, gate = text[a.end():text.index("\n}", a.end())], None, 0
            # W219-A1: the pointer variables this fn aliases PLAYER_CHARA()
            # to (CybilDeath's `player = &PLAYER_CHARA();`, cases 4/5) -- the
            # kf-gated AnimLock/Unlock form targets them.
            pl_vars = set(re.findall(r"(\w+) = &PLAYER_CHARA\(\);", body))
            kf_gate = 0
            steps = enum_values(f"{DEC}/src/maps/{ov.lower()}/{src}", "EventState_") if "EventState_" in body else {}
            for i, l in enumerate(body.split("\n")):
                c = re.match(r"\s*case (\w+):", l)
                if c:
                    # W187: a NESTED switch's case label (UFO5's
                    # `switch (g_Screen_FadeStatus)` — case ScreenFadeState_
                    # Reset/None/FadeOutComplete, map6_s02_2.c:941-958 — the
                    # decomp grew it after the last generation) is NOT a
                    # driver step: the label resolves through no EventState_
                    # enum, and the KeyError killed the whole generator
                    # (the w167_nurse2_mapanm gate's [D] --check leg, stale
                    # since). Keep the CURRENT step (the pre-switch parse's
                    # own behavior — the nested labels change nothing).
                    step = int(c[1]) if c[1].isdigit() else steps.get(c[1], step)
                    gate = 0
                elif "default:" in l:
                    step = -1
                    gate = 0
                elif re.match(r"\s*(if|else|while|for)\b", l) and gate == 0:
                    # W190: the case body's OWN branch block -- a row
                    # inside it is GATED (fires at the branch's own
                    # crossing, not the step entry). The corpus's gated
                    # forms: HIDDEN1 case 6's decay-crossing AnimLock
                    # (map7_s02_2.c:2015-2021 -- `if (D_800E9EDC < 0)
                    # { SysWork_StateStepIncrement(0); ...AnimLock... }`),
                    # OPEN's skip-steered default pair (:202/:213), UFO5
                    # fn0's else-branch unfreeze (:562). The close brace
                    # ends the block; a new case/default resets too.
                    gate = 1
                elif re.match(r"^\s*\}", l):
                    gate = kf_gate = 0
                # W190: kinds 4/5 -- CharaAnimCmd_AnimLock/AnimUnlock on
                # the PLAYER (events_util.c:135-155 -> Player_AnimLock/
                # Unlock, player.c:636-649 -> Player_AnimFlagsClear/Set
                # (AnimFlag_Unlocked) on BOTH models, player.h:523-538:
                # Anim_TimestepGet returns 0 -- the pose-hold). The
                # literal-&PLAYER_CHARA() form lands as gate 0/1; the
                # POINTER-VARIABLE kf-gated form (PARK-2's `player` at
                # map6_s04_2.c:2351/:2361 -- the case body's own
                # `keyframeIdx > 1282` poll) lands as gate 2 below
                # (W219-A1 -- the poll that finally landed).
                k = [c in l for c in ("Player_ControlFreeze();", "CharaAnimCmd_AnimReset, &PLAYER_CHARA()",
                                      "Player_ControlUnfreeze(false);", "Player_ControlUnfreeze(true);",
                                      "CharaAnimCmd_AnimLock, &PLAYER_CHARA()", "CharaAnimCmd_AnimUnlock, &PLAYER_CHARA()")]
                if any(k):
                    resets.append({"name": name, "fnGroup": gi, "step": step, "kind": k.index(True),
                                   "gate": gate, "cite":
                                   f"src/maps/{ov.lower()}/{src}:{text[:a.end()].count(chr(10)) + 1 + i}"})
                # W219-A1 (gate 2): the KEYFRAME-GATED pointer form -- the
                # engine's own case-body poll `if (<pl>->model.anim.
                # keyframeIdx > N) { ...AnimLock/Unlock... }` (PARK-2
                # CybilDeath's cases 4/5, map6_s04_2.c:2349-2362). The row
                # fires at the step's OWN entry when the CURRENT player
                # keyframe is past N -- the same-breath read the engine
                # runs (the driver body BEFORE Player_Update, the W187
                # tick order; a pending SetState write has not landed).
                # The threshold rides the companion k_playerKfGates table
                # the header emit writes below. Only rows INSIDE the kf-if
                # block match (kf_gate armed by the if line, cleared by the
                # block's closing brace above).
                if pl_vars:
                    km = re.match(r"\s*if \((\w+)->model\.anim\.keyframeIdx > (\d+)\)", l)
                    if km and km[1] in pl_vars:
                        kf_gate = int(km[2])
                    else:
                        kp = re.search(r"CharaAnimCmd_(AnimLock|AnimUnlock), (%s)\b"
                                       % "|".join(sorted(pl_vars)), l)
                        if kp and kf_gate:
                            resets.append({"name": name, "fnGroup": gi, "step": step,
                                           "kind": 4 if kp[1] == "AnimLock" else 5,
                                           "gate": 2, "kf": kf_gate, "cite":
                                           f"src/maps/{ov.lower()}/{src}:{text[:a.end()].count(chr(10)) + 1 + i}"})
    data = {"states": out, "calls": resets, "next": nexts}
    js = json.dumps(data, indent=1, sort_keys=True) + "\n"
    h = ["/* sh1_player_state_map.h — GENERATED by tools/gen_player_state_map.py",
         " * (Harry's cutscene state -> packed anim status, per driver; NEVER",
         " * hand-edit). -1: the engine writes nothing. The consumer: sh1_dms.c's",
         " * sem_player_state.",
         " * mapAnm: the cutscene_anim_status.json mapAnm name when the driver",
         " * owns one (its own Fs_QueueStartRead swap site, cited there --",
         " * e.g. NURSE1/NURSE2 HBM7_SLS, PARK HBM6_S4B, LOOKAR HBM6_S4C);",
         " * otherwise the overlay's own file, HB_M<map>.ANM",
         " * (GameFs_PlayerMapAnimLoad, player_control.c:8290-8306) */",
         "typedef struct { const char *name; int fnGroup, state, status; const char *mapAnm; } Sh1PlayerStateRow;",
         "static const Sh1PlayerStateRow k_playerStateMap[] = {"]
    # mapAnm name: the status source wins (the driver's own swap site
    # is cited there); the HB_M<map> formula is only the no-swap default
    anim_status = json.load(open(ANIM_STATUS))
    for n, gs in sorted(out.items()):
        src_name = ((anim_status.get(n) or {}).get("mapAnm") or {}).get("name")
        for gi, rows in sorted(gs.items()):
            for s, r in sorted(rows.items(), key=lambda x: int(x[0])):
                manm = src_name or f'HB_M{r["overlay"][3:].replace("_", "")}.ANM'
                h.append(f'    {{ "{n}", {gi}, {s}, {r["status"]}, "{manm}" }},   /* {r["form"]}'
                         + (f' {r["key"]}' if "key" in r else "") + " */")
    h += ["    { 0, 0, 0, -1, 0 }", "};",
          "/* the other calls on him, by step (-1: the default clause). kind 0:",
          " * Player_ControlFreeze, 1: AnimReset (every tick of the step), 2/3:",
          " * Player_ControlUnfreeze(false/true), 4/5: CharaAnimCmd_AnimLock/",
          " * AnimUnlock (events_util.c:135-155 -> Player_AnimLock/Unlock,",
          " * player.c:636-649: AnimFlag_Unlocked cleared/set on BOTH models,",
          " * player.h:523-538 -- Anim_TimestepGet returns 0, anim.c:17-29: the",
          " * anim holds its pose). gate: the call sits inside the case body's",
          " * own if/else block -- the row fires at the block's own crossing",
          " * (the wait fire, sh1_dms.c's W190 gate block), not the step entry;",
          " * consumed for kinds 4/5 (kinds 0-3 record it only -- OPEN's",
          " * skip-steered default pair / UFO5 fn0's else unfreeze keep their",
          " * end-fire law). gate 2 (W219-A1): the KEYFRAME gate -- the",
          " * engine's own case-body test `player->model.anim.keyframeIdx",
          " * > N`; the row fires at the step's OWN entry when the current",
          " * player keyframe is past the k_playerKfGates threshold (the",
          " * same-breath read -- the driver body runs before",
          " * Player_Update, the W187 tick order). */",
          "typedef struct { const char *name; int fnGroup, step, kind, gate; } Sh1PlayerCallRow;",
          "static const Sh1PlayerCallRow k_playerControlCalls[] = {"]
    h += [f'    {{ "{r["name"]}", {r["fnGroup"]}, {r["step"]}, {r["kind"]}, {r["gate"]} }},   /* {r["cite"]} */' for r in resets]
    h += ["    { 0, 0, 0, 0, 0 }", "};",
          "/* W219-A1: the keyframe-gate companions -- a k_playerControlCalls",
          " * gate=2 row's threshold: the engine's own case-body test",
          " * `player->model.anim.keyframeIdx > N` (PARK-2 CybilDeath cases",
          " * 4/5, map6_s04_2.c:2349/:2359), polled at the step entry on the",
          " * CURRENT player keyframe (the same-breath read -- the driver",
          " * body runs BEFORE Player_Update, the W187 tick order). */",
          "typedef struct { const char *name; int fnGroup, step, kf; } Sh1PlayerKfGateRow;",
          "static const Sh1PlayerKfGateRow k_playerKfGates[] = {"]
    h += [f'    {{ "{r["name"]}", {r["fnGroup"]}, {r["step"]}, {r["kf"]} }},   /* {r["cite"]} */'
          for r in resets if r["gate"] == 2]
    h += ["    { 0, 0, 0, 0 }", "};",
          "/* a state that goes on to another one by itself, at a keyframe */",
          "typedef struct { const char *name; int fnGroup, state, keyframe, next; } Sh1PlayerNextRow;",
          "static const Sh1PlayerNextRow k_playerStateNext[] = {"]
    h += [f'    {{ "{r["name"]}", {r["fnGroup"]}, {r["state"]}, {r["keyframe"]}, {r["next"]} }},   /* {r["cite"]} */'
          for r in nexts]
    h += ["    { 0, 0, 0, 0, 0 }", "};", ""]
    for path, text in ((f"{HERE}/player_state_map.json", js),
                       (f"{HERE}/../src/sh1_player_state_map.h", "\n".join(h))):
        if "--check" in _argv:
            if open(path).read() != text:
                raise SystemExit(f"{path} is stale")
        else:
            open(path, "w").write(text)
    n = sum(len(r) for g in out.values() for r in g.values())
    log.info("%d rows, %d without a write, %d other calls", n,
             sum(r['status'] < 0 for g in out.values() for x in g.values()
                 for r in x.values()), len(resets))


if __name__ == "__main__":
    main()
