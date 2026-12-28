#!/usr/bin/env python3
"""gen_room_census.py — the game's IPD room census from the decomp file table.

Emits tools/room_census.json:
  {"tags": {"THR": ["THR0000", ...], ...}, "total": N,
   "src": "<the file table citation>"}

THE LAW (verbatim): WorldMap_MakeGrid (src/bodyprog/world/map.c:386-419)
builds the 8x8 chunk grid by iterating THE WHOLE g_FileTable —
`for (i = fileIdxStart; i < FS_FILE_COUNT; i++) if (g_FileTable[i].type ==
FileType_Ipd)` — attaching every BG/<TAG><XXXX>.IPD of the disc by its
filename hex cell (ConvertHexToS8). The grid is NOT built from the rooms
of the current conversion/load — it is the DISC's own IPD inventory.

W107 (the RUN_THR map-edge fix): ipd2gltf.py's mapLink derivation used
only the CURRENT conversion's emitted rooms as the neighbor census, so a
subset conversion (the release regeneration converts 5 demo rooms) wrote
an EMPTY neighbors list — the runtime merge (sh1x_load_neighbors, which
probes exactly the declared list) merged nothing and the map edge showed
the owner's cliff. The census table restores the engine's own law: the
neighbors declared are the disc's rooms in the 8 surrounding cells.

FileType_Ipd == 6 (include/main/file_info.h:36); the USA table:
include/main/file_table.USA.inc (SLUS-00707 NTSC 1.1), rows
{ lba, size, ?, FN('name'), type } — the trailing comment carries
"BG/<name>.IPD" for the type-6 rows.
"""
import json
import logging
import os
import re
import sys

log = logging.getLogger("gen_room_census")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. The -v/-vv tokens are stripped so the positional argv is
    unchanged (the CLI contract holds — only the flags are additive)."""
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
DECOMP = _argv[0] if len(_argv) > 0 else "/tmp/sh1_decomp"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "room_census.json")

ROW = re.compile(
    r"FN\(([^)]*)\)\s*,\s*(\d+)\s*\}\s*,\s*//\s*(\w+)/(\S+)")
CH = re.compile(r"'(.)'")


def fn_name(fnbody):
    # FN('T','H','R','0','0','0','0',' ') -> THR0000 (chars, no spaces)
    chars = [m.group(1) for m in CH.finditer(fnbody)]
    return "".join(c for c in chars if c != " ")


def main():
    inc = os.path.join(DECOMP, "include", "main", "file_table.USA.inc")
    if not os.path.isfile(inc):
        for cand in (os.path.join(DECOMP, "src", "main",
                                 "file_table.USA.inc"),):
            if os.path.isfile(cand):
                inc = cand
                break
        else:
            sys.exit(f"gen_room_census.py: {inc} not found")
    tags = {}
    total = 0
    for line in open(inc):
        m = ROW.search(line)
        if not m:
            continue
        ftype = int(m.group(2))
        fname = m.group(4)
        if ftype != 6 or not fname.upper().endswith(".IPD"):
            continue
        stem = fname[:-4].upper()
        g = re.match(r"^([A-Z]+)([0-9A-F]{4})$", stem)
        if not g:
            continue
        tags.setdefault(g.group(1), []).append(stem)
        total += 1
    census = {
        "tags": {t: sorted(rooms) for t, rooms in sorted(tags.items())},
        "total": total,
        "src": (
            "g_FileTable iteration (map.c:386-419 WorldMap_MakeGrid): every "
            "BG/*.IPD row of include/main/file_table.USA.inc (type "
            "FileType_Ipd=6, file_info.h:36) keyed by the filename hex cell "
            "(ConvertHexToS8) — the grid is the DISC's IPD inventory, not "
            "the current conversion's rooms (the W107 mapLink census law)"
        ),
    }
    with open(OUT, "w") as f:
        json.dump(census, f, indent=1, sort_keys=True)
        f.write("\n")
    log.info("gen_room_census.py: %s — %d rooms, %d tags", OUT, total,
             len(census["tags"]))


if __name__ == "__main__":
    main()
