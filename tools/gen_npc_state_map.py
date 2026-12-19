#!/usr/bin/env python3
"""gen_npc_state_map.py — W123/E1: the NPC controller SetState map.

THE LAW: the drivers fire Event_CharaAnimCmdExecute(CharaAnimCmd_SetState,
NPC_CHARA(n), N, false) — Chara_AnimStateSet writes properties.npc.
controlState (src/maps/common/chara_util.c:58-66) — and the NPC's OWN
controller maps the controlState to the anim: the controller's switch
over controlState runs `case <Name>Control_N:` ->
Model_AnimStatusSet(&model, <Name>Anim_M, bool) /
Model_AnimStatusKeyframeSet(model, <Name>Anim_M, true, ..., 0) — the
packed ANIM_STATUS(M, active) = M*2 + active (anim.h:50-51).

This tool sweeps EVERY controller under <decomp>/src/maps/common/
characters/*.c (ANY switch over a controlState member — the fn names
vary: <X>_AnimStateUpdate / <X>_ControlUpdate / ...), extracts the
(controlState -> anim idx + active) table verbatim (the first
Model_AnimStatus* write in the case group = the entry anim), and emits:
  tools/npc_state_map.json   — the evidence (per row: chara, control,
                                anim, active, status, cite)
  src/sh1_npc_state_map.h    — the compiled table for the player's walk
                                (regenerated; never hand-edited)

The consumer (src/sh1_dms.c's sem walk) resolves target NPCn -> the
DMS roster name -> ANM_DMS_NAMES -> the chara name -> this table ->
the packed status -> sh1_anm_npc_set_status.
"""
import json
import os
import re
import sys

DECOMP = sys.argv[1] if len(sys.argv) > 1 else \
    "/home/z/my-project/repos/silent-hill-decomp"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ANIM_CALL = re.compile(
    r"Model_AnimStatus(?:Keyframe)?Set\s*\(\s*[^;]*?,\s*"
    r"([A-Za-z_]+)_([A-Za-z0-9_]+)\s*,\s*(true|false)\s*[,)]")
CASE_LINE = re.compile(r"^\s*case\s+([A-Za-z_0-9]+)\s*:")
SWITCH = re.compile(r"switch\s*\(\s*\w+(?:Props)?\.controlState\s*\)")


def parse_enum(header, prefix):
    """The <Prefix>Control / <Prefix>Anim enums -> ({name: value},
    [order])."""
    src = open(header, encoding="utf-8", errors="replace").read()
    out = {}
    for kind in ("Control", "Anim"):
        i = src.find("typedef enum _%s%s" % (prefix, kind))
        if i < 0:
            i = src.find("enum _%s%s" % (prefix, kind))
        if i < 0:
            continue
        j = src.find("}", i)
        body = src[i:j]
        rows, order, nxt = {}, [], 0
        for ln in body.splitlines():
            m = re.match(r"\s*([A-Za-z_0-9]+)\s*(?:=\s*(-?\w+))?\s*,?\s*$",
                         ln)
            if not m:
                continue
            nm = m.group(1)
            if nm in ("typedef", "enum"):
                continue
            v = m.group(2)
            if v is not None:
                v = int(v, 0)
                nxt = v + 1
            else:
                v = nxt
                nxt = v + 1
            rows[nm] = v
            order.append(nm)
        out[kind] = (rows, order)
    return out.get("Control", ({}, [])), out.get("Anim", ({}, []))


def switch_span(src, start):
    """The {..} span of the switch whose header is at `start`."""
    b = src.find("{", start)
    depth, end = 0, len(src)
    for k in range(b, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return b + 1, k
    return b + 1, end


def split_cases(body):
    """The switch body -> [(caseLabels, body), ...] (fall-through labels
    share one group; nested switches flattened — the first-write rule
    handles the alternates honestly)."""
    groups, cur_labels, cur_body, started = [], [], [], False
    for ln in body.splitlines():
        if ln.strip().startswith("case "):
            m = CASE_LINE.match(ln)
            if m:
                if cur_labels and cur_body:
                    # a NON-empty body closes the group; an empty one is
                    # a fall-through label stack (case A: case B: body)
                    groups.append((cur_labels, "\n".join(cur_body)))
                    cur_labels = []
                if not cur_labels:
                    cur_labels = []
                cur_labels.append(m.group(1))
                cur_body = []
                started = True
                continue
        if ln.strip().startswith("default:"):
            if cur_labels:
                groups.append((cur_labels, "\n".join(cur_body)))
            cur_labels, cur_body = ["default"], []
            started = True
            continue
        if started:
            cur_body.append(ln)
    if cur_labels:
        groups.append((cur_labels, "\n".join(cur_body)))
    return groups


def main():
    chars_dir = os.path.join(DECOMP, "src/maps/common/characters")
    inc_dir = os.path.join(DECOMP, "include/maps/common/characters")
    rows, skipped = [], []
    for f in sorted(os.listdir(chars_dir)):
        if not f.endswith(".c"):
            continue
        stem = f[:-2]
        if stem == "player":   # the PLAYER rides the map-ANM rows
            continue           # (the W120-A1 resolved-status law)
        src = open(os.path.join(chars_dir, f),
                   encoding="utf-8", errors="replace").read()
        switches = [m.start() for m in SWITCH.finditer(src)]
        if not switches:
            skipped.append((stem, "no controlState switch"))
            continue
        enums = {}          # prefix -> (ctrl map, anim map)
        n_rows = 0
        for sw in switches:
            a, b = switch_span(src, sw)
            body = src[a:b]
            for labels, gbody in split_cases(body):
                if labels == ["default"]:
                    continue
                if not labels or "Control" not in labels[0]:
                    continue
                prefix = labels[0].split("Control")[0]
                if prefix not in enums:
                    hdr = os.path.join(inc_dir, stem + ".h")
                    cmap, amap = {}, {}
                    if os.path.isfile(hdr):
                        (crows, _corder), (arows, _aorder) = \
                            parse_enum(hdr, prefix)
                        cmap, amap = crows, arows
                    enums[prefix] = (cmap, amap)
                ctrl, anim = enums[prefix]
                m = ANIM_CALL.search(gbody)
                if not m:
                    continue
                anim_name = "%s_%s" % (m.group(1), m.group(2))
                active = m.group(3) == "true"
                for lbl in labels:
                    if not lbl.startswith(prefix + "Control"):
                        continue
                    cv = ctrl.get(lbl)
                    if cv is None:
                        mm = re.search(r"(\d+)$", lbl)
                        cv = int(mm.group(1)) if mm else None
                    if cv is None:
                        continue
                    ai = anim.get(anim_name)
                    if ai is None:
                        mm = re.search(r"(\d+)$", anim_name)
                        if mm:
                            ai = int(mm.group(1))
                    if ai is None:
                        continue
                    rows.append({
                        "chara": prefix, "control": cv, "anim": ai,
                        "active": active,
                        "status": ai * 2 + (1 if active else 0),
                        "animEnum": anim_name,
                        "cite": "src/maps/common/characters/%s.c (%s)" %
                                (stem, lbl),
                    })
                    n_rows += 1
        if n_rows == 0:
            skipped.append((stem, "no case mapped"))
    rows.sort(key=lambda r: (r["chara"], r["control"]))
    uniq = {}
    for r in rows:
        uniq[(r["chara"], r["control"])] = r
    rows = [uniq[k] for k in sorted(uniq, key=lambda k: (k[0], k[1]))]
    json.dump({"law": __doc__, "rows": rows, "skipped": skipped},
              open(os.path.join(REPO, "tools/npc_state_map.json"), "w"),
              indent=1)
    by_chara = {}
    for r in rows:
        by_chara.setdefault(r["chara"], []).append(r)
    h = ["/* sh1_npc_state_map.h — GENERATED by tools/gen_npc_state_map.py",
         " * (the decomp controllers' own SetState->anim law; NEVER hand-",
         " * edit — regenerate).  The engine: Chara_AnimStateSet writes",
         " * properties.npc.controlState (chara_util.c:58-66); the NPC's",
         " * own controller switch maps it to Model_AnimStatusSet(model,",
         " * <P>Anim_M, active) -> the packed ANIM_STATUS(M, active) =",
         " * M*2+active (anim.h:50-51).  The consumer: sh1_dms.c's sem",
         " * walk (target NPCn -> roster -> ANM_DMS_NAMES -> chara name",
         " * -> this table -> sh1_anm_npc_set_status).",
         " */"]
    h.append("typedef struct { const char *chara; int control; int status; "
             "const char *cite; } Sh1NpcStateMapRow;")
    h.append("static const Sh1NpcStateMapRow k_npcStateMap[] = {")
    for name in sorted(by_chara):
        h.append("    /* %s */" % name)
        for r in by_chara[name]:
            h.append('    { "%s", %d, %d, "%s" },' %
                     (name, r["control"], r["status"], r["cite"]))
    h.append("};")
    h.append("#define K_NPC_STATE_MAP_N "
             "((int)(sizeof(k_npcStateMap)/sizeof(k_npcStateMap[0])))")
    open(os.path.join(REPO, "src/sh1_npc_state_map.h"), "w").write(
        "\n".join(h) + "\n")
    print("gen_npc_state_map: %d rows across %d charas (%d skipped: %s)"
          % (len(rows), len(by_chara), len(skipped),
             "; ".join("%s(%s)" % s for s in skipped[:8])))
    for name in sorted(by_chara):
        print("  %-18s %d states" % (name, len(by_chara[name])))


if __name__ == "__main__":
    main()
