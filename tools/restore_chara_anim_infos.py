#!/usr/bin/env python3
"""restore_chara_anim_infos.py — W137: the characters' s_AnimInfo tables,
read from the map overlays.

THE LAW: a character's animation is `&animInfos[anim.status]` (Anim_InfoGet,
anim.c:181-203), so a table is indexed by status and may not lose a row. The
transcriptions in tools/chara_anim_infos.json did: KAU.ANM held 5 of 46 rows
(the comment block of kaufmann.h, "TODO: Not Kaufmann anims"), SBL.ANM both
branches of cybil.h's #if, seven tables no NULL row at status 1, and the
Ending tables no row past their trimmed ANM. Every later status played the
wrong animation or none.

This tool rewrites the rows of every ANM whose table has a symbol in the
decomp's configs/USA/maps/sym.<map>.txt from the overlay's own bytes
(VIN/<MAP>.BIN, load address 0x800C9578; 16 bytes per row). `overlayRows`
holds the rows in which another overlay's table differs from the one listed,
`charaRows` the table of a character that shares the ANM but not the table.
Then run tools/gen_npc_anim_infos.py.

Usage: python3 tools/restore_chara_anim_infos.py [--check]
Env: SH1_DECOMP, SH1_VIN (the disc's VIN folder).
"""
import glob
import json
import os
import re
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(REPO, "tools", "chara_anim_infos.json")
DECOMP, VIN = os.environ["SH1_DECOMP"], os.environ["SH1_VIN"]
BASE = 0x800C9578
SKIP = ("HB_BASE.ANM", "DUMMY.ANM", "CKN.ANM")   # Harry's own table; stubs without an own table
# without a symbol: the doctor's table, next to the nurse's (the stats at
# 0x800D5710 point to both; PuppetNurse_Init picks by isDoctor)
UNNAMED = {"PuppetDoctor": ("MAP3_S03", 0x800D5430), "PuppetNurse": ("MAP3_S03", 0x800D5150)}


def symbols(path):
    return {m[1]: int(m[2], 16) for m in re.finditer(r"^\s*(\w+)\s*=\s*0x([0-9A-Fa-f]+)", open(path).read(), re.M)}


FUNC = {a: n for n, a in symbols(os.path.join(DECOMP, "configs/USA/sym.bodyprog.txt")).items()
        if n in ("Anim_BlendLinear", "Anim_PlayLoop", "Anim_PlayOnce")}


def decode(overlay, addr):
    """a row's status is its index, except in the first two (NO_VALUE, or the
    unused pair); rows without a function occur. The table ends where that does"""
    data = open(os.path.join(VIN, overlay + ".BIN"), "rb").read()
    rows = []
    for off in range(addr - BASE, len(data) - 15, 16):
        fn, status, var, link, _, dur, start, last = struct.unpack_from("<IBBBBihh", data, off)
        i = len(rows)
        if fn not in FUNC and fn != 0 or status != i and i > 1 or var > 1:
            break
        rows.append((FUNC.get(fn), status, var, link, dur, start, last))
    return rows


def main():
    doc = json.load(open(PATH))
    tables = {}                                   # symbol -> {overlay: (address, rows)}
    for f in sorted(glob.glob(os.path.join(DECOMP, "configs/USA/maps/sym.map*.txt"))):
        ov = os.path.basename(f)[4:-4].upper()
        if not os.path.exists(os.path.join(VIN, ov + ".BIN")):
            continue
        syms = symbols(f)
        for name, addr in syms.items():
            if name.endswith("_ANIM_INFOS"):
                tables.setdefault(name, {})[ov] = (addr, decode(ov, addr))
    for ch, (ov, addr) in UNNAMED.items():
        own = re.sub(r"(?<!^)(?=[A-Z])", "_", ch).upper() + "_ANIM_INFOS"
        tables[own] = {ov: (addr, decode(ov, addr))}
    for anm, e in doc["anims"].items():
        sym = str(e.get("animInfoTable")).split()[0]
        if anm in SKIP or sym not in tables:
            continue
        found = tables[sym]
        if e["charas"][0].startswith("Ending"):
            found = {"MAP7_S03": found["MAP7_S03"]}
        lists = [r for _, r in found.values()]
        ov = max(found, key=lambda o: (lists.count(found[o][1]), [-ord(c) for c in o]))   # the commonest
        addr, rows = found[ov]
        old, stem = e["subAnims"], ""
        names, rate = {}, {}
        for r in old:                             # keep the names in use, by status
            m = re.search(r"^(.*_|)(\d+)/(true|false)$", r["name"])
            if m:
                st = int(m[2]) * 2 + (m[3] == "true")
                stem = m[1]
            elif r["name"] == "NO_VALUE":
                continue
            else:                                 # an enum name: its row is where the old order put it
                st = r["idx"] + (old[0]["name"] == "NO_VALUE" and r["idx"] > 0)
            names[st] = r["name"].rsplit("/", 1)[0] + ("/true" if st & 1 else "/false")
            if isinstance(r["rate"], str):
                rate[st] = r["rate"]              # hasVariableDuration: a function's name

        def name(st, own):
            return own and names.get(st) or "%s%d/%s" % (stem, st >> 1, "true" if st & 1 else "false")

        def row(i, r, src, own=True):
            fn, status, var, link, dur, start, last = r
            return {"idx": i, "name": name(i, own), "playback": fn or "NULL",
                    "linkStatus": "NO_VALUE" if link == 255 else name(link, own),
                    "rate": rate.get(i, "variable") if var else dur / 4096,
                    "kfStart": None if start == -1 else start, "kfEnd": last,
                    "kfCount": None if start == -1 else last - start + 1,
                    "srcLine": "%s.BIN@0x%08X" % (src[0], src[1] + 16 * i)}

        e["subAnims"] = [row(i, r, (ov, addr)) for i, r in enumerate(rows)]
        e["subAnimCount"] = len(rows)
        e["animInfoSource"] = "VIN/%s.BIN, %s = 0x%08X, %d rows (tools/restore_chara_anim_infos.py)" % (
            ov, sym, addr, len(rows))
        e.pop("overlayRows", None)
        other = {}
        for o, (a, rs) in found.items():
            assert len(rs) == len(rows), (anm, o, len(rs), len(rows))
            d = [row(i, r, (o, a)) for i, r in enumerate(rs) if r != rows[i]]
            if d:
                other[o] = d
        if other:
            e["overlayRows"] = other
        e.pop("charaRows", None)
        for ch in e["charas"]:
            own = re.sub(r"(?<!^)(?=[A-Z])", "_", ch).upper() + "_ANIM_INFOS"
            if own in tables and own != sym:
                o = min(tables[own])
                a, rs = tables[own][o]
                e.setdefault("charaRows", {})[ch] = [row(i, r, (o, a), False) for i, r in enumerate(rs)]
    js = json.dumps(doc, indent=1)
    if "--check" in sys.argv:
        ok = open(PATH).read() == js
        print("chara_anim_infos.json is the overlays' data" if ok else "chara_anim_infos.json differs from the overlays")
        return 0 if ok else 1
    open(PATH, "w").write(js)
    for anm, e in doc["anims"].items():
        if "restore" in str(e["animInfoSource"]):
            print("%-9s %-18s %2d rows %s%s" % (anm, e["charas"][0], e["subAnimCount"],
                                             {o: [r["idx"] for r in d] for o, d in e.get("overlayRows", {}).items()} or "",
                                             {c: len(d) for c, d in e.get("charaRows", {}).items()} or ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
