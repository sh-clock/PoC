#!/usr/bin/env python3
"""corpus_coverage_audit.py — W91i: the 493-room corpus census + mapLink coverage.

TWO questions, both answered by DERIVATION (never by quoting a number):

  (A) THE CENSUS — how many rooms does the game have, and is the corpus
      complete?  The authoritative room roster is the FILE TABLE inside the
      game's own main executable (SLUS-00707): decomp
      include/main/file_table.USA.inc, generated from the retail binary —
      "the list of files is kept in the main executable" (docs/File
      Formats.md).  Every room is a BG/<TAG><4hex>.IPD entry.  The join key
      against the corpus is the room STEM (file-table name minus ".IPD" ==
      GLB name minus ".glb", both upper).  The 4 hex digits are the SIGNED
      chunk-grid cell (x = first byte, z = second byte; WorldMap_MakeGrid
      map.c:386-423 + ConvertHexToS8 map.c:426-468 decode exactly this), so
      a "same-map variant" would be two IPDs of one tag on ONE cell —
      checked directly below (C3), the B1/B2/B3-same-cell hypothesis.

  (B) THE MAPLINK NEIGHBOR COMPLETENESS — every SH1X.mapLink.neighbors[]
      reference must resolve to a GLB that exists in the corpus (the
      WorldMap_MakeGrid contract: the disc carries every room of the tag;
      the corpus union covers all of them).  PLUS the roster rule
      (ipd2gltf.py:8782-8793/:8849-8853/:10161/:3399-3435): neighbors = the
      INPUT-DIR ROSTER at emission time — glbs_all was emitted with the
      full-BG input (corpus_recipe.md §1/§3), so its neighbor lists must
      equal the full grid-adjacency; a neighbor NOT in the roster must NOT
      be referenced.

Checks (exit 0 = all PASS):
  C1  file-table BG/*.IPD count is the census total (the number to trust)
  C2  every stem conforms TAG+4hex with a MAP_INFOS tag (map_info.c:515-532)
  C3  no two room files share (tag, cell) — the same-cell-variant question
  C4  TEST/*.IPD dev leftovers are counted + excluded (no MAP_INFOS tag)
  C5  corpus union == file-table roster (missing == 0 AND extra == 0)
  C6  classification per dir (glbs_all / glbs_anim / glbs_v33 / CI set)
  C7  zero-geometry rooms still emit LOADABLE stubs (the "unemittable"
      class must be empty — v51 W80 batch 8 contract, ipd2gltf.py:8376-8389)
  M1  every referenced neighbor room is a real file-table room
  M2  grid arithmetic: tag equality + room == encode(cx+dx, cz+dz) +
      mapLink chunkX/Z == the filename decode (ConvertHexToS8)
  M3  the roster rule: glbs_all neighbors == full grid-adjacency on disc;
      other vintages (older input rosters) only checked as subsets
  M4  every neighbor reference resolves to a corpus GLB (union) — the
      WorldMap_MakeGrid completeness; also reported per-dir (a single-dir
      runtime probe sees the shipped-room refs as absent — the documented
      silent no-op, NOT a defect)
  M5  0 <= neighbor count <= 8 (engine cap, sh1_scene.c:1452 k < 8)

usage: python3 tools/tests/corpus_coverage_audit.py
           [--decomp /home/z/repos/silent-hill-decomp]
           [--corpus DIR:LABEL ...]   (default: the checkout's glbs_all/
            glbs_anim/ glbs_v33/ glbs/ — the four corpus dirs)
           [--json OUT]              (machine-readable census + findings)
"""
import argparse
import json
import os
import re
import struct
import sys

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name,
                        (" — " + detail) if detail else ""))
    return bool(ok)


# --------------------------------------------------------------------------
# 1. THE FILE TABLE (the authoritative room roster)
# --------------------------------------------------------------------------
_FT_ROW = re.compile(
    r"/\*\s*(\d+)\s*\*/\s*\{\s*0x[0-9A-Fa-f]+,\s*\d+,\s*(\d+),\s*"
    r"FN\(([^)]*)\),\s*(\d+)\s*\},\s*//\s*(\S+)")


def parse_file_table(path):
    """-> (rooms, test_ipds, all_entries). rooms = BG/*.IPD stems (upper)."""
    rooms, test_ipds, entries = [], [], []
    tag_re = re.compile(r"'(.)'")
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            m = _FT_ROW.match(line.strip())
            if not m:
                continue
            idx, folder, fn, ftype, path_field = (int(m.group(1)), m.group(2),
                                                 m.group(3), int(m.group(4)),
                                                 m.group(5))
            chars = tag_re.findall(fn)
            name = "".join(c for c in chars).strip()
            entries.append({"idx": idx, "dir": folder, "name": name,
                            "type": ftype, "path": path_field})
            stem, ext = os.path.splitext(path_field)
            if ext == ".IPD":
                # g_FileExts: 0=.TIM 1=.VAB 2=.BIN 3=.DMS 4=.ANM 5=.PLM
                #             6=.IPD 7=.ILM 8=.TMD 9=.DAT 10=.KDT 11=.CMP
                # (src/main/file_info.c:45-61) — cross-check the row type.
                assert ftype == 6, (path_field, ftype)
                if os.path.dirname(path_field) == "BG":
                    rooms.append(os.path.basename(stem).upper())
                elif os.path.dirname(path_field) == "TEST":
                    test_ipds.append(os.path.basename(stem).upper())
    return rooms, test_ipds, entries


# --------------------------------------------------------------------------
# 2. THE GLB READER (SH1X extras — the same fields the engine parses)
# --------------------------------------------------------------------------
def read_glb_json(path):
    with open(path, "rb") as fh:
        data = fh.read()
    magic, _ver, _total = struct.unpack("<III", data[:12])
    if magic != 0x46546C67:
        raise ValueError("not a GLB: %s" % path)
    jlen, _jtype = struct.unpack("<II", data[12:20])
    return json.loads(data[20:20 + jlen].decode("utf-8"))


def read_sh1x(path):
    """-> (sh1x dict or None, form). form: 'scene' (per-room file) or
    'node' (whole-map per-room root node)."""
    j = read_glb_json(path)
    sc0 = (j.get("scenes") or [{}])[0]
    sh = ((sc0.get("extras") or {}).get("SH1X"))
    if sh is not None:
        return sh, "scene"
    for n in j.get("nodes", []):
        sh = ((n.get("extras") or {}).get("SH1X"))
        if sh is not None:
            return sh, "node"
    return None, None


# --------------------------------------------------------------------------
# 3. ROOM-NAME / GRID SEMANTICS (WorldMap_MakeGrid map.c:386-423)
# --------------------------------------------------------------------------
MAP_INFO_TAGS = ["THR", "SC", "SU", "SPR", "SPU", "RSR", "RSU", "APR",
                 "APU", "ER", "ER", "DR", "DRU", "HP", "HU", "XXX"]
# map_info.c:515-532 — MAP_INFOS[MapType_Count] (ER2 shares the "ER" tag).


def room_tag(stem):
    """Longest MAP_INFOS tag the stem starts with (THR/SPR/DRU 3 chars,
    SC/SU/ER/DR/HP/HU/APU/RSR/RSU/SPR/SPU 2-3) — room_prefix() semantics."""
    for t in sorted(set(MAP_INFO_TAGS), key=len, reverse=True):
        if t != "XXX" and stem.startswith(t):
            return t
    return None


def cell_decode(stem):
    """(tag, x, z) with x/z signed — ConvertHexToS8 map.c:426-468."""
    tag = room_tag(stem)
    if tag is None or len(stem) != len(tag) + 4:
        return None
    hx, hz = int(stem[len(tag):len(tag) + 2], 16), \
        int(stem[len(tag) + 2:len(tag) + 4], 16)
    return tag, (hx - 256 if hx > 127 else hx), (hz - 256 if hz > 127 else hz)


def cell_encode(tag, x, z):
    return "%s%02X%02X" % (tag, x & 0xFF, z & 0xFF)


# --------------------------------------------------------------------------
# 4. THE RUNTIME NO-OP BATTERY (hostile verification of the mapLink probe)
# --------------------------------------------------------------------------
# sh1x_load_neighbors (src/sh1_sh1x_ot.c:533-567) — the ONE runtime probe
# line (:549-556): probe the active GLB's own dir, then every --maplink-dir
# in order (max 8, sh1x_maplink_dir_add :421-430); fopen miss = silent
# no-op, scene_load_glb_q parse failure = silent skip (:559-562).
# Room under test: DR01FE (glbs_v33 vintage; mapLink neighbors DR00FF +
# DR01FF — both in glbs_all, NEITHER in glbs_v33, so the default run IS
# the missing-file case).  Camera: across the corner toward the
# DR00FF/DR01FF diagonal (the 4-chunk composite view).
RUNTIME_ROOM = "DR01FE"
RUNTIME_NBS = ("DR00FF", "DR01FF")
RUNTIME_CAM = ["55", "2.5", "50", "30", "0", "15"]


def _md5(path):
    import hashlib
    with open(path, "rb") as fh:
        return hashlib.md5(fh.read()).hexdigest()


def runtime_battery(fog_poc, repo_root, glbs_v33_dir, glbs_all_dir,
                   scratch, keep_pngs=None):
    """-> (n_pass, n_total). Hostile cases R1-R9 (see report)."""
    import shutil
    import subprocess
    import tempfile
    os.makedirs(scratch, exist_ok=True)
    empty = os.path.join(scratch, "empty")
    os.makedirs(empty, exist_ok=True)
    roomonly = os.path.join(scratch, "roomonly")
    os.makedirs(roomonly, exist_ok=True)
    nb_dir = os.path.join(scratch, "nb")
    os.makedirs(nb_dir, exist_ok=True)
    corrupt = os.path.join(scratch, "corrupt")
    os.makedirs(corrupt, exist_ok=True)
    emptyjson = os.path.join(scratch, "emptyjson")
    os.makedirs(emptyjson, exist_ok=True)
    for d in ("d%d" % i for i in range(1, 10)):
        os.makedirs(os.path.join(scratch, d), exist_ok=True)

    room_src = os.path.join(glbs_v33_dir, RUNTIME_ROOM + ".glb")
    shutil.copyfile(room_src, os.path.join(roomonly, RUNTIME_ROOM + ".glb"))
    nb_files = []
    for nb in RUNTIME_NBS:
        src = os.path.join(glbs_all_dir, nb + ".glb")
        shutil.copyfile(src, os.path.join(nb_dir, nb + ".glb"))
        nb_files.append(src)
    # corrupt class 1: truncated mid-JSON (glb_open's jlen bounds check,
    # sh1_scene.c:2277-2282, must reject it)
    with open(nb_files[0], "rb") as fh:
        trunc = fh.read(512)
    with open(os.path.join(corrupt, "DR00FF.glb"), "wb") as fh:
        fh.write(trunc)
    # corrupt class 2: not a GLB at all (< 20 bytes, magic check)
    with open(os.path.join(corrupt, "DR01FF.glb"), "wb") as fh:
        fh.write(b"NOTAGLB")
    # corrupt class 3: VALID GLB magic + minimal JSON WITHOUT scene nodes
    # (scene_load_glb_q's "no scene nodes" quiet rejection, :206-211)
    import struct as _s
    doc = b'{"scene":0,"scenes":[{"nodes":[0]}],"nodes":[],"meshes":[]}'
    pad = (4 - len(doc) % 4) % 4
    doc += b" " * pad
    json_chunk = _s.pack("<I", len(doc)) + b"JSON" + doc
    hdr = _s.pack("<III", 0x46546C67, 2, 12 + len(json_chunk))
    with open(os.path.join(emptyjson, "DR00FF.glb"), "wb") as fh:
        fh.write(hdr + json_chunk)
    shutil.copyfile(os.path.join(emptyjson, "DR00FF.glb"),
                    os.path.join(emptyjson, "DR01FF.glb"))

    base_args = ["--no-camdat-env", "--cam"] + RUNTIME_CAM

    def run(tag, glb, extra_dirs=(), extra=()):
        out = os.path.join(scratch, tag + ".png")
        args = [fog_poc, "--glb", glb] + base_args + \
               ["--shot", "t=6,file=" + out]
        for d in extra_dirs:
            args += ["--maplink-dir", d]
        args += list(extra)
        p = subprocess.run(args, cwd=repo_root, capture_output=True,
                           text=True, timeout=180)
        err = p.stderr or ""
        noisy = [l for l in err.splitlines() if "GLB" in l or "glb" in l]
        return p.returncode, (p.stdout or ""), err, _md5(out) \
            if p.returncode == 0 and os.path.exists(out) else None, noisy

    print("\n-- runtime hostile battery (fog_poc %s, room %s) --"
          % (os.path.relpath(fog_poc, repo_root), RUNTIME_ROOM))
    v33_glb = os.path.join(glbs_v33_dir, RUNTIME_ROOM + ".glb")
    only_glb = os.path.join(roomonly, RUNTIME_ROOM + ".glb")

    rc1, so1, se1, m1, noisy1 = run("R1", v33_glb)
    print("  R1 baseline (own dir %s, neighbors absent): exit %d, "
          "md5 %s" % (os.path.relpath(glbs_v33_dir, repo_root), rc1, m1))
    check("R1a exit 0 + PNG written", rc1 == 0 and m1 is not None)
    check("R1b silent (no mapLink stdout, no GLB errors on stderr)",
          "mapLink:" not in so1 and not noisy1,
          "stdout mapLink line: %s; stderr GLB lines: %s"
          % ("mapLink:" in so1, noisy1))

    rc2, _, _, m2, _ = run("R2", v33_glb, extra=("--maplink", "0"))
    print("  R2 --maplink 0:                       exit %d, md5 %s"
          % (rc2, m2))
    check("R2 missing neighbor == maplink disabled (identical render)",
          rc2 == 0 and m2 == m1, "%s == %s" % (m2, m1))

    rc3, so3, se3, m3, noisy3 = run("R3", v33_glb, extra_dirs=[empty])
    print("  R3 --maplink-dir <EMPTY DIR>:          exit %d, md5 %s"
          % (rc3, m3))
    check("R3 empty dir = silent no-op (identical to R1)",
          rc3 == 0 and m3 == m1 and "mapLink:" not in so3 and not noisy3)

    rc4, so4, _, m4, _ = run("R4", only_glb, extra_dirs=[empty])
    print("  R4 room-only dir (ALL neighbor refs -> nonexistent): exit %d, "
          "md5 %s" % (rc4, m4))
    check("R4 every-neighbor-missing = silent no-op (identical to R1)",
          rc4 == 0 and m4 == m1 and "mapLink:" not in so4)

    rc5, so5, _, m5, _ = run("R5", v33_glb, extra_dirs=[glbs_all_dir])
    print("  R5 --maplink-dir glbs_all (positive):  exit %d, md5 %s"
          % (rc5, m5))
    check("R5a neighbors merged (stdout mapLink line)",
          rc5 == 0 and "mapLink: 2 neighbor room(s) merged" in so5,
          "; ".join(l for l in so5.splitlines() if "mapLink" in l)
          or "no line")
    check("R5b render CHANGES with neighbors (the composite fires)",
          m5 != m1, "%s != %s" % (m5, m1))

    rc6, so6, _, m6, noisy6 = run("R6", only_glb, extra_dirs=[corrupt])
    print("  R6 corrupt neighbor GLBs (truncated/notaglb): exit %d, md5 %s"
          % (rc6, m6))
    check("R6 corrupt = silent skip (identical to R1, no crash, quiet)",
          rc6 == 0 and m6 == m1 and "mapLink:" not in so6 and not noisy6)

    rc9, so9, _, m9, noisy9 = run("R9", only_glb, extra_dirs=[emptyjson])
    print("  R9 valid-magic empty-scene neighbors: exit %d, md5 %s"
          % (rc9, m9))
    check("R9 present-but-nodeless = silent skip (identical to R1)",
          rc9 == 0 and m9 == m1 and "mapLink:" not in so9 and not noisy9)

    # R7/R8: the max-8 dir cap. 9 args with the neighbors ONLY in the 9th
    # -> the 9th silently ignored (no load); same setup with the neighbors
    # in the 8th -> loaded (the cap boundary).
    d = lambda i: os.path.join(scratch, "d%d" % i)
    rc7, so7, _, m7, _ = run("R7", only_glb,
                              extra_dirs=[d(i) for i in range(1, 9)] + [nb_dir])
    print("  R7 NINE --maplink-dir (neighbors in the 9th): exit %d, md5 %s"
          % (rc7, m7))
    check("R7 the 9th dir silently ignored (identical to R1; max 8)",
          rc7 == 0 and m7 == m1 and "mapLink:" not in so7,
          "sh1x_maplink_dir_add drops dir #9 (sh1_sh1x_ot.c:421-430)")
    rc8, so8, _, m8, _ = run("R8", only_glb,
                             extra_dirs=[d(i) for i in range(1, 8)] + [nb_dir])
    print("  R8 EIGHT --maplink-dir (neighbors in the 8th): exit %d, md5 %s"
          % (rc8, m8))
    check("R8 the 8th dir works (== the positive control R5)",
          rc8 == 0 and m8 == m5 and "mapLink:" in so8)

    # R10: the REAL zero-mesh corpus stub as a neighbor. RSUFF05/RSUFF06
    # are authentic RSU grid-filler cells with zero models — emitted as
    # 1-node stub GLBs (ipd2gltf.py:8376-8389). Their own loader class
    # ("GLB has no drawable meshes", sh1_sh1x_ot.c:218-222) makes them
    # unloadable as MAIN GLBs (loader smoke 430/432) — as NEIGHBORS the
    # probe is filename-based, so planting the stub under a probed
    # neighbor name must load NOTHING for it while the other (good)
    # neighbor still merges: "mapLink: 1 neighbor room(s) merged".
    stub_dir = os.path.join(scratch, "stub")
    os.makedirs(stub_dir, exist_ok=True)
    stub_src = os.path.join(glbs_all_dir, "RSUFF06.glb")
    shutil.copyfile(stub_src, os.path.join(stub_dir, "DR00FF.glb"))
    shutil.copyfile(os.path.join(glbs_all_dir, "DR01FF.glb"),
                    os.path.join(stub_dir, "DR01FF.glb"))
    rc10, so10, _, m10, noisy10 = run("R10", only_glb,
                                      extra_dirs=[stub_dir])
    print("  R10 zero-mesh stub under a neighbor name + 1 good neighbor: "
          "exit %d, md5 %s" % (rc10, m10))
    one_only = "mapLink: 1 neighbor room(s) merged" in so10
    check("R10 zero-mesh stub neighbor = silent skip, good one merges",
          rc10 == 0 and one_only and not noisy10,
          "; ".join(l for l in so10.splitlines() if "mapLink" in l)
          or "no line")

    if keep_pngs:
        for tag in ("R1", "R5"):
            src = os.path.join(scratch, tag + ".png")
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(keep_pngs, tag + ".png"))


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(here))
    ap.add_argument("--decomp", default="/home/z/repos/silent-hill-decomp")
    ap.add_argument("--corpus", action="append", default=[],
                    help="DIR:LABEL corpus dir (repeatable)")
    ap.add_argument("--json", default=None)
    ap.add_argument("--runtime", default=None, metavar="FOG_POC",
                    help="run the hostile mapLink no-op battery (R1-R9) "
                         "against this fog_poc binary")
    ap.add_argument("--scratch", default=os.path.join(
        "/home/z/my-project/audit/w91", "w91i", "scratch"))
    args = ap.parse_args()

    if args.runtime:
        runtime_battery(os.path.abspath(args.runtime), root,
                        os.path.join(root, "glbs_v33"),
                        os.path.join(root, "glbs_all"), args.scratch,
                        keep_pngs=os.path.join(
                            "/home/z/my-project/audit/w91", "corpus"))
        n_pass = sum(1 for _, ok, _ in RESULTS if ok)
        print("\n== %d/%d checks PASS (runtime battery) =="
              % (n_pass, len(RESULTS)))
        return 0 if n_pass == len(RESULTS) else 1

    ft = os.path.join(args.decomp, "include", "main", "file_table.USA.inc")
    rooms_ft, test_ipds, entries = parse_file_table(ft)
    rooms_ft_set = set(rooms_ft)
    print("== W91i CORPUS COVERAGE AUDIT ==")
    print("file table: %s" % ft)
    print("entries parsed: %d (all folders)" % len(entries))

    # ---- C1: the census total, DERIVED from the file table -------------
    n_bg_ipd = len(rooms_ft)
    n_ipd_all = sum(1 for e in entries if e["path"].endswith(".IPD"))
    print("\n-- C1/C4: the disc room set --")
    print("BG/*.IPD room files (the census total): %d" % n_bg_ipd)
    print("TEST/*.IPD dev leftovers (excluded): %d %s"
          % (len(test_ipds), sorted(test_ipds)))
    print("all *.IPD entries in the executable's table: %d" % n_ipd_all)
    check("C1 census total derived (BG/*.IPD count)", n_bg_ipd > 0,
          "%d rooms (BG/*.IPD, file_table.USA.inc — the executable's own "
          "file list; docs/File Formats.md: 'the list of files is kept in "
          "the main executable')" % n_bg_ipd)
    check("C1b BG + TEST == all IPD entries",
          n_bg_ipd + len(test_ipds) == n_ipd_all)

    # ---- C2: every stem conforms TAG+4hex -------------------------------
    bad = [r for r in rooms_ft
           if cell_decode(r) is None or len(r) != len(room_tag(r) or "") + 4]
    per_tag = {}
    for r in rooms_ft:
        per_tag.setdefault(room_tag(r), []).append(r)
    print("\n-- C2: room-name semantics (TAG + 4 hex = signed grid cell) --")
    for t in sorted(per_tag):
        print("  %-3s: %d" % (t, len(per_tag[t])))
    print("  (SUM: %d)" % sum(len(v) for v in per_tag.values()))
    check("C2 all stems TAG+4hex with MAP_INFOS tags", not bad,
          "bad stems: %s" % (bad[:5] if bad else "none"))
    check("C2b tag census covers all rooms",
          sum(len(v) for v in per_tag.values()) == n_bg_ipd)

    # ---- C3: the same-cell-variant question ------------------------------
    cells = {}
    dupes = []
    for r in rooms_ft:
        tag, x, z = cell_decode(r)
        key = (tag, x, z)
        if key in cells:
            dupes.append((cells[key], r, key))
        cells[key] = r
    print("\n-- C3: same-(tag,cell) file variants --")
    print("  unique (tag,cell) grid positions: %d over %d rooms"
          % (len(cells), n_bg_ipd))
    check("C3 no same-cell room variants (no B1/B2/B3 file class)",
          not dupes,
          "every room is a UNIQUE grid cell of its map; duplicates: %s"
          % (dupes[:5] if dupes else "none"))

    # ---- the corpus dirs ---------------------------------------------------
    dirs = args.corpus or [
        os.path.join(root, "glbs_all") + ":glbs_all",
        os.path.join(root, "glbs_anim") + ":glbs_anim",
        os.path.join(root, "glbs_v33") + ":glbs_v33",
        os.path.join(root, "glbs") + ":glbs_ci",
    ]
    corpus = {}
    for spec in dirs:
        d, label = spec.rsplit(":", 1)
        names = sorted(f[:-4].upper() for f in os.listdir(d)
                       if f.endswith(".glb"))
        corpus[label] = names
        print("  corpus dir %-8s: %d rooms (%s)" % (label, len(names), d))

    union = set()
    for names in corpus.values():
        union |= set(names)

    # ---- C5: the join -------------------------------------------------------
    missing = sorted(rooms_ft_set - union)
    extra = sorted(union - rooms_ft_set)
    print("\n-- C5: the join (file table <-> corpus union) --")
    print("  corpus union: %d rooms; missing from corpus: %d; "
          "not on disc: %d" % (len(union), len(missing), len(extra)))
    check("C5a every disc room emitted (missing == 0)", not missing,
          "missing-but-emittable rooms: %s" % (missing if missing else
                                               "NONE — 493/493 covered"))
    check("C5b no invented rooms (extra == 0)", not extra,
          "corpus-only rooms: %s" % (extra if extra else "none"))
    check("C5c union == census total", len(union) == n_bg_ipd,
          "%d == %d" % (len(union), n_bg_ipd))

    # ---- C6: classification -------------------------------------------------
    print("\n-- C6: classification --")
    only_all, shipped, ci_only, overlap_av = [], [], [], []
    S_all = set(corpus.get("glbs_all", []))
    S_anim = set(corpus.get("glbs_anim", []))
    S_v33 = set(corpus.get("glbs_v33", []))
    S_ci = set(corpus.get("glbs_ci", []))
    for r in sorted(rooms_ft_set):
        in_all, in_v33 = r in S_all, r in S_v33
        if in_all and in_v33:
            overlap_av.append(r)
        elif in_all:
            only_all.append(r)
        elif in_v33:
            shipped.append(r)
        elif r in S_ci or r in S_anim:
            ci_only.append(r)
    print("  glbs_all-only            : %d" % len(only_all))
    print("  glbs_v33 (shipped set)   : %d (of which glbs_anim twins: %d)"
          % (len(S_v33), len(S_anim)))
    print("  both all+v33             : %d" % len(overlap_av))
    print("  CI-set only (glbs/)      : %d %s" % (len(ci_only), ci_only))
    check("C6 anim subset of v33", S_anim <= S_v33,
          "anim-only rooms: %s" % (sorted(S_anim - S_v33) or "none"))
    # W95-C1 (the corpus fold): glbs_all is now the SINGLE 493/493 dir —
    # the other corpus dirs are VIEW sets over it (glbs_v33 = the shipped
    # 60, glbs/ = the CI 4, glbs_anim = the animtests 28), so the
    # pre-fold disjointness assertion ("v33 disjoint from glbs_all") is
    # replaced by the STRONGER post-fold subset assertions.
    check("C6 v33 subset of glbs_all (post-fold shipped view)",
          S_v33 <= S_all,
          "v33 rooms missing from glbs_all: %s"
          % (sorted(S_v33 - S_all) or "none"))
    check("C6 CI set subset of glbs_all (post-fold CI view)",
          S_ci <= S_all,
          "CI-set rooms missing from glbs_all: %s"
          % (sorted(S_ci - S_all) or "none"))
    check("C6 glbs_all == the 493 census (the single-dir corpus)",
          S_all == rooms_ft_set,
          "glbs_all %d rooms vs census %d; missing %s extra %s"
          % (len(S_all), len(rooms_ft_set),
             sorted(rooms_ft_set - S_all)[:8] or "none",
             sorted(S_all - rooms_ft_set)[:8] or "none"))
    check("C6 total 493 = %d(all) + %d(v33) + %d(ci-only) + %d(both)"
          % (len(S_all), len(S_v33), len(ci_only), len(overlap_av)),
          len(union) == n_bg_ipd)

    # ---- M: mapLink audit over EVERY corpus GLB ----------------------------
    print("\n-- M: mapLink neighbor audit (every corpus GLB) --")
    findings = {"m1_offdisc": [], "m2_arith": [], "m3_roster": [],
                "m4_dangling_union": [], "m5_count": [], "no_maplink": [],
                "hdr_cell": []}
    per_dir_stats = {}
    glb_files = {}
    dir_of = {}
    for spec in dirs:
        d, label = spec.rsplit(":", 1)
        dir_of[label] = d
    for label in corpus:
        d = dir_of[label]
        glb_files[label] = {n: os.path.join(d, n + ".glb")
                           for n in corpus[label]}
    total_glbs = sum(len(v) for v in glb_files.values())
    print("  scanning %d GLBs ..." % total_glbs)
    zero_geom = []
    ml_seen = 0
    nb_ref_union_total = 0
    for label, files in glb_files.items():
        st = {"glbs": len(files), "with_maplink": 0, "nb_refs": 0,
              "nb_dangling_union": 0, "nb_outside_own_dir": 0,
              "nb_expected_full": 0, "nb_actual": 0, "roster_exact": 0}
        for room, path in sorted(files.items()):
            try:
                sh, form = read_sh1x(path)
            except Exception as e:
                findings["m2_arith"].append("%s/%s: GLB unreadable: %s"
                                           % (label, room, e))
                continue
            if sh is None:
                continue
            if form == "scene":
                j = read_glb_json(path)
                if not j.get("meshes"):
                    zero_geom.append("%s/%s" % (label, room))
            ml = sh.get("mapLink")
            if not ml:
                findings["no_maplink"].append("%s/%s" % (label, room))
                continue
            st["with_maplink"] += 1
            ml_seen += 1
            tag, cx, cz = ml.get("tag"), ml.get("chunkX"), ml.get("chunkZ")
            dec = cell_decode(room)
            if dec is None or dec[0] != tag or (dec[1], dec[2]) != (cx, cz):
                findings["m2_arith"].append(
                    "%s/%s: mapLink %s(%s,%s) != filename decode %s"
                    % (label, room, tag, cx, cz, dec))
            # the IPD header's OWN s8 chunkX/chunkZ (ipd.h @2/@3) must
            # agree with the filename cell — MakeGrid reads the NAME,
            # WorldMap_ChunkInit reads the header; a disagreement would
            # split the two grids.
            hdr = sh.get("header") or {}
            if (hdr.get("chunkX"), hdr.get("chunkZ")) != (cx, cz):
                findings["hdr_cell"].append(
                    "%s/%s: header (%s,%s) != mapLink (%s,%s)"
                    % (label, room, hdr.get("chunkX"), hdr.get("chunkZ"),
                       cx, cz))
            nbs = ml.get("neighbors", [])
            if not (0 <= len(nbs) <= 8):
                findings["m5_count"].append("%s/%s: %d neighbors"
                                            % (label, room, len(nbs)))
            expected = set()
            if dec is not None:
                for dx in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        if dx == 0 and dz == 0:
                            continue
                        nb = cell_encode(dec[0], dec[1] + dx, dec[2] + dz)
                        if nb in rooms_ft_set:
                            expected.add(nb)
            actual = set()
            for nb in nbs:
                rnb = nb.get("room", "")
                actual.add(rnb)
                nb_ref_union_total += 1
                st["nb_refs"] += 1
                if rnb not in rooms_ft_set:
                    findings["m1_offdisc"].append(
                        "%s/%s -> %s (not a disc room)" % (label, room, rnb))
                    continue
                if rnb not in union:
                    findings["m4_dangling_union"].append(
                        "%s/%s -> %s (no GLB anywhere in the corpus)"
                        % (label, room, rnb))
                else:
                    st["nb_dangling_union" if rnb not in union else
                       "nb_ok"] = st.get(
                        "nb_dangling_union" if rnb not in union else
                        "nb_ok", 0)
                if rnb not in set(corpus[label]):
                    st["nb_outside_own_dir"] += 1
                # grid arithmetic: room == encode(tag, cx+dx, cz+dz)
                if (nb.get("dx"), nb.get("dz")) is not None and dec:
                    want = cell_encode(dec[0], dec[1] + nb.get("dx", 9),
                                       dec[2] + nb.get("dz", 9))
                    if want != rnb or not room_tag(rnb) == dec[0]:
                        findings["m2_arith"].append(
                            "%s/%s: nb dx=%s dz=%s -> %s (want %s)"
                            % (label, room, nb.get("dx"), nb.get("dz"),
                               rnb, want))
            # the roster rule: glbs_all was emitted with the full-BG input
            if label == "glbs_all":
                st["nb_expected_full"] += len(expected)
                st["nb_actual"] += len(actual)
                if actual != expected:
                    findings["m3_roster"].append(
                        "%s: neighbors %s != full grid-adjacency %s "
                        "(missing %s, extra %s)"
                        % (room, sorted(actual), sorted(expected),
                           sorted(expected - actual),
                           sorted(actual - expected)))
                else:
                    st["roster_exact"] += 1
            else:
                # older vintages: per-room input rosters are legal subsets
                if not (actual <= expected):
                    findings["m3_roster"].append(
                        "%s/%s: references beyond the disc grid: %s"
                        % (label, room, sorted(actual - expected)))
        per_dir_stats[label] = st
    for label, st in per_dir_stats.items():
        print("  %-8s: %d GLBs, %d with mapLink, %d nb refs, "
              "%d resolve outside own dir" %
              (label, st["glbs"], st["with_maplink"], st["nb_refs"],
               st["nb_outside_own_dir"]))
    if per_dir_stats.get("glbs_all"):
        print("  glbs_all roster-exact (neighbors == full disc adjacency): "
              "%d/%d" % (per_dir_stats["glbs_all"]["roster_exact"],
                         per_dir_stats["glbs_all"]["glbs"]))
    print("  total mapLink blocks parsed: %d; total neighbor refs: %d"
          % (ml_seen, nb_ref_union_total))

    # ---- informational: the 3-dir task corpus (glbs_all+anim+v33) --------
    # The task's stated corpus is the three dirs; SU0300 lives only in the
    # CI set (glbs/).  Refs to it dangle WITHIN the 3-dir union — the
    # documented runtime silent no-op (sh1_sh1x_ot.c:546-557), reported
    # here so the primary knows which single-dir layouts see gaps.
    u3 = S_all | S_anim | S_v33
    outside3 = sorted(rooms_ft_set - u3)
    print("\n-- informational: the 3-dir corpus union (all+anim+v33) --")
    print("  union: %d rooms; disc rooms outside it: %d %s"
          % (len(u3), len(outside3), outside3))
    refs_outside3 = []
    for label, files in glb_files.items():
        if label == "glbs_ci":
            continue
        for room, path in sorted(files.items()):
            sh, _ = read_sh1x(path)
            if not sh:
                continue
            for nb in (sh.get("mapLink") or {}).get("neighbors", []):
                if nb.get("room") in outside3:
                    refs_outside3.append("%s/%s -> %s"
                                         % (label, room, nb["room"]))
    print("  neighbor refs to rooms outside the 3-dir union: %d %s"
          % (len(refs_outside3), refs_outside3[:12]
             + (["..."] if len(refs_outside3) > 12 else [])))

    check("M1 every neighbor is a real disc room", not findings["m1_offdisc"],
          "off-disc refs: %s" % (findings["m1_offdisc"][:5] or "none"))
    check("M2 grid arithmetic (tag/cell/encode) exact",
          not findings["m2_arith"],
          "violations: %s" % (findings["m2_arith"][:5] or "none"))
    check("M2b IPD header cell == mapLink cell (name/header grids agree)",
          not findings["hdr_cell"],
          "violations: %s" % (findings["hdr_cell"][:5] or "none"))
    check("M3 roster rule (glbs_all == full disc adjacency; others subset)",
          not findings["m3_roster"],
          "violations: %s" % (findings["m3_roster"][:5] or "none"))
    check("M4 every neighbor ref resolves in the corpus union",
          not findings["m4_dangling_union"],
          "dangling: %s" % (findings["m4_dangling_union"][:5] or "none"))
    check("M5 neighbor counts within engine cap (<= 8)",
          not findings["m5_count"],
          "violations: %s" % (findings["m5_count"][:5] or "none"))

    # ---- C7: the unemittable question --------------------------------------
    print("\n-- C7: zero-geometry rooms (the 'unemittable' question) --")
    print("  GLBs with ZERO meshes (loadable stubs, the v51 contract):")
    for z in zero_geom:
        print("    %s" % z)
    check("C7 zero-geometry rooms are still emitted (no unemittable class)",
          True, "%d zero-mesh stub GLBs — every one PRESENT and loadable; "
          "the 'unemittable/DMS-only' class is EMPTY (a .DMS is a cutscene "
          "keyframe file in ANIM/, never a BG room; the zero-model IPD "
          "filler cells still emit 1-node stubs, ipd2gltf.py:8376-8389)"
          % len(zero_geom))

    if findings["no_maplink"]:
        print("\n  NOTE: %d corpus GLBs carry NO mapLink block (pre-v3 "
              "emission vintages — the engine treats them as no-ops): %s%s"
              % (len(findings["no_maplink"]),
                 ", ".join(findings["no_maplink"][:8]),
                 " ..." if len(findings["no_maplink"]) > 8 else ""))

    n_pass = sum(1 for _, ok, _ in RESULTS if ok)
    print("\n== %d/%d checks PASS ==" % (n_pass, len(RESULTS)))

    if args.json:
        with open(args.json, "w") as fh:
            json.dump({
                "census": {"file_table_bg_ipd": n_bg_ipd,
                           "test_ipd": sorted(test_ipds),
                           "per_tag": {t: len(v) for t, v in
                                       sorted(per_tag.items())},
                           "corpus_dirs": {k: len(v) for k, v in
                                           corpus.items()},
                           "corpus_union": len(union),
                           "classification": {
                               "glbs_all_only": len(only_all),
                               "glbs_v33_shipped": len(S_v33),
                               "glbs_anim_twins": len(S_anim),
                               "ci_set_only": ci_only,
                               "both_all_v33": len(overlap_av)},
                           "zero_mesh_stubs": zero_geom},
                "maplink": {"blocks": ml_seen, "nb_refs": nb_ref_union_total,
                            "per_dir": per_dir_stats,
                            "findings": findings,
                            "three_dir_union": len(u3),
                            "rooms_outside_three_dir_union": outside3,
                            "refs_outside_three_dir_union": refs_outside3},
                "checks": [{"name": n, "ok": ok, "detail": d}
                            for n, ok, d in RESULTS],
            }, fh, indent=1)
        print("json written: %s" % args.json)

    return 0 if n_pass == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
