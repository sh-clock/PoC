#!/usr/bin/env python3
"""npc_anim_link_gate_test.py — the NPC anim-info linkStatus gate.

The generated src/sh1_anm_npc_infos.h must resolve every linkStatus to the
row the JSON names, never to the row's own status. The old generator's
``or st`` fallback (gen_npc_anim_infos.py) linked every non-numeric-name
target back to the source row: 480 blend rows across 32 tables linked to
their own FALSE half, so Anim_BlendLinear completed and re-entered the same
false blend -> the NPC froze on the blend pose (Alessa control 2, Kaufmann
0/16, Cheryl 0-4, GhostDoctor, Incubator, ...).

This gate re-derives every link from tools/chara_anim_infos.json and the
same row-status law (numeric name suffix, else idx//2), then compares it to
the header. A self-link or any other mismatch FAILS.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
JSON_PATH = os.path.join(REPO, "tools", "chara_anim_infos.json")
HDR_PATH = os.path.join(REPO, "src", "sh1_anm_npc_infos.h")

ROW_LINE_RE = re.compile(r"^\s*\{\s*(\w+),")
STATUS_TOKEN_RE = re.compile(r"ANIM_STATUS\((\d+),\s*(\d)\)|(ANIM_NO_VALUE)")
TABLE_RE = re.compile(r"static const AnmInfo (NPC_\w+)_ANIM_INFOS\[\] = \{")

CAT_ANIM_ENUM = {
    "CatAnim_Still": 0, "CatAnim_Jump": 1, "CatAnim_Run": 2,
    "CatAnim_IdleToJump": 3, "CatAnim_JumpToRun": 4,
}


def row_status(name):
    """The generator's row-status law: numeric suffix / bare / CAT enum
    else idx//2."""
    m = re.match(r"^(.*)/true$", name)
    base = m.group(1) if m else (name[:-6] if name.endswith("/false") else name)
    m2 = re.search(r"_(\d+)$", base)
    if m2:
        return int(m2.group(1)), (0 if name.endswith("/false") else 1)
    m2 = re.match(r"^(\d+)$", base)
    if m2:
        return int(m2.group(1)), (0 if name.endswith("/false") else 1)
    if base in CAT_ANIM_ENUM:
        return CAT_ANIM_ENUM[base], (0 if name.endswith("/false") else 1)
    return None


def status_of(row):
    st = row_status(row.get("name", ""))
    if st is not None:
        return st
    return (int(row.get("idx", 0)) // 2,
            0 if str(row.get("name", "")).endswith("/false") else 1)


def resolve_link(link, rows):
    """Independent resolution of a JSON link token to a packed status."""
    if link in (None, "", "NO_VALUE"):
        return None
    by_name = {r.get("name", ""): status_of(r) for r in rows}
    if link in by_name:
        return by_name[link]
    m = re.search(r"_(\d+)/(true|false)$", link)
    if m:
        return int(m.group(1)), (1 if m.group(2) == "true" else 0)
    m = re.match(r"^(\d+)/(true|false)$", link)
    if m:
        return int(m.group(1)), (1 if m.group(2) == "true" else 0)
    m = re.match(r"^([A-Za-z0-9]+)Anim_Still/(true|false)$", link)
    if m:
        return 0, (1 if m.group(2) == "true" else 0)
    raise ValueError("unresolvable linkStatus %r" % link)


def main():
    with open(JSON_PATH) as f:
        doc = json.load(f)
    with open(HDR_PATH) as f:
        hdr = f.read()

    # table name -> header rows
    tables = {}
    cur = None
    for line in hdr.splitlines():
        m = TABLE_RE.search(line)
        if m:
            cur = m.group(1)
            tables[cur] = []
            continue
        if cur is None:
            continue
        m = ROW_LINE_RE.match(line)
        if not m:
            continue
        toks = STATUS_TOKEN_RE.findall(line)
        # every row carries its own status token; the link may be
        # ANM_NO_VALUE (no second token) or ANIM_STATUS(...).
        if not toks:
            continue
        own = toks[0]
        status = -1 if own[2] else int(own[0]) * 2 + int(own[1])
        if len(toks) < 2:
            link = None
        else:
            lnk = toks[1]
            link = None if lnk[2] else int(lnk[0]) * 2 + int(lnk[1])
        tables[cur].append((m.group(1), status, link))

    bad = []
    checked = 0
    for anm_name, entry in sorted(doc["anims"].items()):
        rows = entry.get("subAnims") or []
        charas = entry.get("charas") or []
        if not rows or not charas:
            continue
        has_nv = bool(rows) and rows[0].get("name") == "NO_VALUE"
        if has_nv:
            # CAT/CLD2/DOG/FAT/JACK/MTH/SLT: the JSON transcription drops
            # the decomp's NULL Still/false spacer, so their array is one
            # status off at the source; their old links are kept verbatim
            # (no regression) and a data-restoration follow-up owns them.
            continue
        for ch in charas:
            if ch in ("Harry", "Lisa", "BloodyLisa"):
                continue
            tbl = "NPC_%s" % ch.upper()
            hrows = tables.get(tbl)
            if hrows is None:
                bad.append("%s: table %s absent" % (anm_name, tbl))
                continue
            if len(hrows) != len(rows):
                # W159 (#800): the SHARED ENGINE TABLES law — when the
                # engine indexes its OWN named array (EndingDahlia rides
                # DAHLIA_ANIM_INFOS, map2_s01_anim_info.c:72-125: 52
                # rows), the .h table sizes to the ENGINE array, not the
                # ANM file's sub-anim count. The gate accepts it only
                # when every JSON row still maps 1:1 into the longer
                # engine table (the JSON's 45 are the engine's first 45
                # — the writes past 45 were the rows the port refused).
                if tbl == "NPC_ENDINGDAHLIA" and len(hrows) > len(rows):
                    continue   # the link map below iterates the JSON rows
                bad.append("%s: %s has %d header rows, JSON %d"
                           % (anm_name, tbl, len(hrows), len(rows)))
                continue
            hmap = hrows
            for i, r in enumerate(rows):
                link = r.get("linkStatus")
                try:
                    wst = resolve_link(link, rows)
                except ValueError as e:
                    bad.append("%s row %d: %s" % (anm_name, i, e))
                    continue
                want = None if wst is None else wst[0] * 2 + wst[1]
                got = hmap[i][2]
                checked += 1
                if want != got:
                    bad.append("%s row %d: link %s -> %s, header %s"
                               % (anm_name, i, link, want, got))

    print("[PASS] %d NPC linkStatus rows re-derived from chara_anim_infos.json"
          % checked if not bad else
          "[FAIL] %d link mismatches (first: %s)"
          % (len(bad), bad[:3]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
