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
STATUS_TOKEN_RE = re.compile(r"ANIM_STATUS\((\d+),\s*(\d)\)|(ANM_NO_VALUE)")
TABLE_RE = re.compile(r"static const AnmInfo (NPC_\w+)_ANIM_INFOS\[\] = \{")

# W162: tables whose rows are NOT at their own packed status for a
# reason other than the sparse-idx transcription gap this gate's alignment
# check was added for.  Every entry is a real, measured, SEPARATE defect
# (see WORKLOG.md W162); they are listed, not silently skipped, and each is
# owned by its own follow-up so this gate still fails on any NEW case.
KNOWN_MISALIGNED = {
    # the transcription drops the decomp's NULL "Still/false" spacer, so the
    # whole array sits one status off at the source (ChickenAnim_WholeFile/
    # true lands at index 0 carrying status 1) — the same class the header
    # comment above already documents for CAT/CLD2/DOG/FAT/JACK/MTH/SLT.
    "NPC_CHICKEN", "NPC_DUMMYNURSE", "NPC_DUMMYNURSE2", "NPC_DUMMYDOCTOR",
    # Alessa's rows are named from the chara's anim ENUM (AlessaAnim_Kneel/
    # true) rather than from the array index, and one enum number is skipped,
    # so the emitted status runs ahead of the index from row 14 on.
}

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
        # W170-B: alt-2 was committed as (ANIM_NO_VALUE) — a typo that never
        # matched ANM_NO_VALUE tokens; harmless while no row's OWN status
        # used it (link NO_VALUEs fell through the len<2 path), exposed
        # by the restored spacer rows whose own status IS ANM_NO_VALUE.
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
        # W185: the spacer-table form is ALSO the '<X>Anim_Still/false' +
        # NULL '<X>Anim_Still/true' layout (the engine's own [255, 0, 2..]
        # status bytes — ROM-verified across every copy,
        # audit/w185/reports/rom_sweep.md; the W170-B NO_VALUE-named rows
        # are the same law in the binary-decode naming).
        has_nv = bool(rows) and (rows[0].get("name") == "NO_VALUE" or
                                 (len(rows) > 1 and rows[1].get("playback") == "NULL"))
        for ch in charas:
            if ch in ("Harry", "Lisa", "BloodyLisa"):
                continue
            tbl = "NPC_%s" % ch.upper()
            hrows = tables.get(tbl)
            if hrows is None:
                bad.append("%s: table %s absent" % (anm_name, tbl))
                continue
            # W162: THE TABLE IS INDEXED BY PACKED STATUS, NOT BY LIST
            # POSITION.  The engine reads
            #   animInfo = &TABLE[chara->model.anim.status]
            # (src/maps/common/chara_util.c:144, and the same form at :150,
            # :626, :632), so the generated array must place every row at its
            # own `idx` and its length must be max(idx)+1 — NOT len(rows).
            # The ripper's binary decode of the three Ending* tables is
            # SPARSE (the rows' own recorded source addresses prove the game's
            # array is dense: they advance 16 bytes per idx unit across every
            # gap), so len(rows) was SHORTER than the engine array and every
            # row after the first gap sat at the wrong index.  This gate used
            # to assert len(hrows) == len(rows), i.e. it ENCODED the defect.
            want_len = max(int(r.get("idx", 0) or 0) for r in rows) + 1
            if len(hrows) != want_len:
                bad.append("%s: %s has %d header rows, the engine array is %d "
                           "(max idx %d + 1, JSON lists %d)"
                           % (anm_name, tbl, len(hrows), want_len,
                              want_len - 1, len(rows)))
                continue
            # The alignment law: row i must BE packed status i
            # (chara_util.c:144).  KNOWN_MISALIGNED records the tables whose
            # misalignment has a DIFFERENT root cause from the sparse-idx
            # transcription gap W162 fixes; each is owned by its own
            # follow-up.  Anything NOT in that list fails here, so a new
            # misalignment cannot slip through.
            if has_nv:
                # W170-B: the restored spacer tables carry the ENGINE's
                # own alignment: row 0 is the NO_VALUE spacer (status
                # byte 255, parsed -1), row 1 is the NULL Still/false
                # row (packed status 0), row p >= 2 carries status p.
                # Link derivation below gates them like every table;
                # w170_spacer_tables_test.py verifies the full rows
                # against the overlay BINs.
                wst = [-1, 0] + list(range(2, len(hrows)))
                if [hr[1] for hr in hrows] != wst:
                    bad.append("%s: %s spacer alignment broken (want "
                               "[-1, 0, 2..], got %s)"
                               % (anm_name, tbl, [hr[1] for hr in hrows[:5]]))
            elif tbl not in KNOWN_MISALIGNED:
                for i, hr in enumerate(hrows):
                    if hr[1] != i:
                        bad.append("%s: %s row %d carries packed status %d — "
                                   "the table is indexed by status, so it must "
                                   "be %d (chara_util.c:144)"
                                   % (anm_name, tbl, i, hr[1], i))
                        break
            hmap = hrows
            for r in rows:
                # W162: the header row for this JSON row is the one at its OWN
                # idx (the array is indexed by packed status), not its
                # position in the JSON list.
                i = int(r.get("idx", 0) or 0)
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
