#!/usr/bin/env python3
"""dms_glb_test.py — the W114-R2 gate: the DMS bytes + driver tables INTO
the room GLBs, and the GLB-FIRST player read (the owner's law, verbatim:
"the DMS bytes into the room GLBs (the room GLB = the only file for its
cutscenes — the law's room half)" + "The DMS cutscene driver tables as
GLB extras").

The precedent mirrored: tools/tests/cutscene_mode_test.py (the W95-P4b
byte-identity gate) + the W113 map-ANM law's GLB-only proof (the
HB_M0S01-hidden render).

CHECKS (all must pass):
  1. EMBED      — tools/glb_dms_embed.py (idempotent) over the whole
                  28-room corpus: every one of the 44 input/anim/*.DMS
                  files is embedded in its authored room's GLB
                  (scenes[0].extras.SH1X.cutscenes.<NAME>) byte-exact
                  (base64 + dmsSize + dmsSha256 vs the rip file), with
                  the driver node (rows/anims/mapAnm).
  2. TABLE      — the GLB driver rows == the compiled fallback's rows
                  (src/sh1_dms_dr_tab.h, the gen_cutscene_drivers
                  output) for the 43 non-OPEN files; OPEN's rows == the
                  table's OPEN rate laws + the s_openAnims statuses.
  3. ROOMMAP    — the compiled k_dmsRoom map (src/sh1_dms.c) == the
                  fresh W93-D derivation (room_cutscene_table.json +
                  room_env_table.json + the DMS camera extents) — no
                  drift.
  4. RENDER     — 3 cutscenes end-to-end via the built binary
                  (RUN_CUTSCENE.sh's own flags: --glb <room>.glb
                  --cutscene <NAME> --input input --shot t=4,file=...),
                  with input/anim HIDDEN on disk: the boot works from
                  the ROOM GLB alone and the PNG is md5-IDENTICAL to the
                  loose-file run (OPEN on THRFF03 — the compiled full
                  driver; CAFE on THR0006 + NURSE2 on ER04FD — the GLB
                  generic table files).
  5. RUN_CUTSCENE.sh FORM — the package launcher's own --cutscene-mode
                  NAME boot (RUN_CUTSCENE.sh --test's exact flag set,
                  corpus present): the mode boot == the --cutscene boot
                  (the W95-P4b byte-identity law) — both serve the bytes
                  from the ROOM GLB embed. REMAINS: with the corpus
                  hidden, --cutscene-mode's own NAME resolver
                  (sh1_main.c's W95-P4b probe, a file outside this
                  wave's ownership) is still disk-only and degrades to
                  the graceful no-op — the primary's 1-call-site fix; the
                  --cutscene form (check 4) boots the embed either way.

Usage: python3 -I dms_glb_test.py [BIN]
       BIN defaults to the repo's ./fog_poc (built by `make` here).
Exit 0 PASS / 1 FAIL. The renders go to a temp dir; input/anim is
renamed away and ALWAYS restored (the finally path).
"""
import base64
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
ANIM = os.path.join(REPO, "input", "anim")
ANIM_HIDDEN = os.path.join(REPO, "input", "anim__w114r2_hidden")
EMBED = os.path.join(REPO, "tools", "glb_dms_embed.py")
CUT_TABLE = os.path.join(REPO, "tools", "room_cutscene_table.json")
ENV_TABLE = os.path.join(REPO, "tools", "room_env_table.json")
DR_TAB_H = os.path.join(REPO, "src", "sh1_dms_dr_tab.h")
DMS_C = os.path.join(REPO, "src", "sh1_dms.c")
GLB_DIR = os.path.join(REPO, "glbs_all")
T = "t=4"        # RUN_CUTSCENE.sh --test's own shot time
# (room, cutscene, expects-GLB-driver-table): OPEN keeps the compiled FULL
# driver (the W99 map-message sub-machine); CAFE/NURSE2 ride the GLB table.
TRIO = [("THRFF03", "OPEN", False),
        ("THR0006", "CAFE", True),
        ("ER04FD", "NURSE2", True)]


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sh1x_of(path):
    d = open(path, "rb").read()
    clen, ctype = struct.unpack_from("<II", d, 12)
    js = json.loads(d[20:20 + clen])
    return (js.get("scenes") or [{}])[0].get("extras", {}).get("SH1X", {})


def dms_room_map():
    """the W93-D law, verbatim from package_release.sh (the same rule
    tools/glb_dms_embed.py runs): DMS base -> authored room."""
    import collections
    cut = json.load(open(CUT_TABLE))
    env = json.load(open(ENV_TABLE))
    ov_tags = collections.defaultdict(collections.Counter)
    for room, row in env.items():
        if isinstance(row, dict) and "overlay" in row and len(room) >= 6:
            ov_tags[row["overlay"]][room[:-4]] += 1
    dms_ov = {}
    for ov, rows in cut.get("overlays", {}).items():
        for row in rows:
            key = str(row.get("dms", "")).upper()
            if key.endswith(".DMS"):
                key = key[:-4]
            dms_ov.setdefault(key, ov)
    real = set(env.keys()) | {f[:-4] for f in os.listdir(GLB_DIR)
                              if f.endswith(".glb")}
    pairs = {}
    for f in sorted(os.listdir(ANIM)):
        name = f.upper()
        if not name.endswith(".DMS"):
            continue
        name = name[:-4]
        ov = dms_ov.get(name)
        tags = ov_tags.get(ov)
        if not ov or not tags:
            continue
        d = open(os.path.join(ANIM, f), "rb").read()
        ox, oy, oz = struct.unpack_from("<iii", d, 12)
        k, = struct.unpack_from("<h", d, 28)
        ko, = struct.unpack_from("<I", d, 40)
        xs, zs = [], []
        for i in range(k):
            kf = struct.unpack_from("<8h", d, ko + 16 * i)
            xs.append((kf[0] + ox) / 256.0)
            zs.append((kf[2] + oz) / 256.0)
        cx = math.floor((min(xs) + max(xs)) / 2 / 40.0)
        cz = math.floor((min(zs) + max(zs)) / 2 / 40.0)
        room = "%s%02X%02X" % (tags.most_common(1)[0][0], cx & 0xFF, cz & 0xFF)
        if room in real:
            pairs[name] = room
    return pairs


def parse_dr_tab_h():
    txt = open(DR_TAB_H).read()
    rows = []
    body = txt[txt.index("k_dmsTabRows[] = {"):]
    body = body[:body.index("};")]
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("{"):
            rows.append(tuple(int(x) for x in line.strip("{ },").split(",")))
    anims = []
    body = txt[txt.index("k_dmsTabAnims[] = {"):]
    body = body[:body.index("};")]
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("{"):
            anims.append(tuple(int(x) for x in line.strip("{ },").split(",")))
    files = {}
    body = txt[txt.index("k_dmsTabFiles[] = {"):]
    body = body[:body.index("};")]
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        p = [x.strip() for x in line.strip("{ },").split(",")]
        if p[0].strip('"') == "NULL":
            continue
        files[p[0].strip('"')] = {
            "rows": rows[int(p[1]):int(p[1]) + int(p[2])],
            "anims": anims[int(p[3]):int(p[3]) + int(p[4])],
            "mapAnm": None if p[5] == "NULL" else p[5].strip('"'),
            "baseKf": int(p[6]),
        }
    return files


def parse_c_room_map():
    """the compiled k_dmsRoom rows from src/sh1_dms.c (the drift gate).
    The C table packs TWO rows per source line — finditer both."""
    txt = open(DMS_C).read()
    body = txt[txt.index("k_dmsRoom[] = {"):]
    body = body[:body.index("};")]
    out = {}
    for m in re.finditer(r'\{\s*"([A-Z0-9_]+)"\s*,\s*"([A-Z0-9]+)"\s*\}', body):
        out[m.group(1)] = m.group(2)
    return out


def render(tmp, room, name, extra_dms, mode=False):
    """one deterministic shot; mode=True swaps --cutscene for
    --cutscene-mode (RUN_CUTSCENE.sh --test's own form — the same boot
    block per the W95-P4b byte-identity law)."""
    png = os.path.join(tmp, "%s_%s.png" % (room, name))
    cmd = [BIN, "--glb", os.path.join(GLB_DIR, room + ".glb"),
           "--cutscene-mode" if mode else "--cutscene", extra_dms,
           "--input", "input",
           "--shot", T + ",file=" + png, "--out", tmp]
    p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True,
                       timeout=600)
    log = (p.stdout or "") + (p.stderr or "")
    return p.returncode, png, log


def check(tag, ok, detail=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", tag,
                         (" — " + detail) if detail else ""))
    return 0 if ok else 1


def main():
    fails = 0
    if not os.path.isdir(ANIM):
        print("[FAIL] %s: the DMS corpus is missing" % ANIM)
        return 1
    # ---- 0. the build (make) ------------------------------------------
    b = subprocess.run(["make"], cwd=REPO, capture_output=True, text=True,
                       timeout=600)
    fails += check("BUILD", b.returncode == 0,
                   ("make rc=%d" % b.returncode) if b.returncode else "clean")
    if b.returncode != 0:
        print(b.stdout[-2000:])
        return 1
    if not os.path.isfile(BIN):
        fails += check("BIN present", False, BIN)
        return 1

    # ---- 1. the EMBED (idempotent run + the byte-exactness gate) -------
    e = subprocess.run([sys.executable, EMBED], cwd=REPO,
                       capture_output=True, text=True, timeout=900)
    fails += check("EMBED run", e.returncode == 0,
                   e.stdout.strip().splitlines()[-1] if e.stdout else "")
    pairs = dms_room_map()
    by_room = {}
    for n, r in pairs.items():
        by_room.setdefault(r, []).append(n)
    rooms_ok, payloads_ok, drivers_ok = 0, 0, 0
    for room, names in sorted(by_room.items()):
        sh = sh1x_of(os.path.join(GLB_DIR, room + ".glb"))
        cs = sh.get("cutscenes") or {}
        if sorted(cs.keys()) == sorted(names):
            rooms_ok += 1
        for n in names:
            node = cs.get(n) or {}
            raw = open(os.path.join(ANIM, n + ".DMS"), "rb").read()
            if (base64.b64decode(node.get("dmsBytes", "")) == raw and
                    node.get("dmsSize") == len(raw) and
                    node.get("dmsSha256") ==
                    hashlib.sha256(raw).hexdigest()):
                payloads_ok += 1
            if isinstance(node.get("driver"), dict):
                drivers_ok += 1
    fails += check("EMBED rooms", rooms_ok == len(by_room),
                   "%d/%d rooms carry their exact cutscene set"
                   % (rooms_ok, len(by_room)))
    fails += check("EMBED payloads byte-exact", payloads_ok == len(pairs),
                   "%d/44 dmsBytes+dmsSize+dmsSha256 match the rip files"
                   % payloads_ok)
    fails += check("EMBED driver nodes", drivers_ok == len(pairs),
                   "%d/44 cutscenes carry a .driver node" % drivers_ok)

    # ---- 2. the TABLE (the GLB rows == the compiled fallback rows) -----
    drtab = parse_dr_tab_h()
    same = 0
    for n, rec in drtab.items():
        room = pairs.get(n)
        if not room:
            continue
        node = (sh1x_of(os.path.join(GLB_DIR, room + ".glb"))
                .get("cutscenes", {}).get(n) or {})
        drv = node.get("driver") or {}
        rows_g = [(r["fromQ12"], r["rateQ12"], r["capQ12"])
                  for r in drv.get("rows", [])]
        anims_g = [(a["atQ12"], a["status"]) for a in drv.get("anims", [])]
        ma = drv.get("mapAnm")
        ma = ma if isinstance(ma, dict) else {}
        # the no-mapAnm rows carry baseKf only as the generator's default
        # (676) in the compiled table — compare it only when a mapAnm
        # exists (the embed omits the key when the name is null)
        if (rows_g == list(rec["rows"]) and anims_g == list(rec["anims"]) and
                (ma.get("name") or None) == rec["mapAnm"] and
                (rec["mapAnm"] is None or
                 ma.get("baseKf") == rec["baseKf"])):
            same += 1
    fails += check("GLB driver rows == compiled table", same == len(drtab),
                   "%d/%d files' rows/anims/mapAnm identical to "
                   "src/sh1_dms_dr_tab.h" % (same, len(drtab)))
    # OPEN: the rows == the table json's OPEN rates + the s_openAnims statuses
    cut = json.load(open(CUT_TABLE))
    open_rates = [(0.0, 10.0, 22.0), (22.0, 8.0, 26.0), (26.0, 4.0, 72.0)]
    drv = (sh1x_of(os.path.join(GLB_DIR, "THRFF03.glb"))
           .get("cutscenes", {}).get("OPEN") or {}).get("driver") or {}
    rows_g = [(r["fromQ12"], r["rateQ12"], r["capQ12"]) for r in drv.get("rows", [])]
    anims_g = [(a["atQ12"], a["status"]) for a in drv.get("anims", [])]
    q12 = lambda v: int(round(v * 4096.0))
    fails += check("OPEN rows (the compiled s_openDriver twin)",
                   rows_g == [(q12(a), q12(b), q12(c)) for a, b, c in open_rates]
                   and anims_g == [(0, 4), (q12(22.0), 104)]
                   and drv.get("mapAnm", {}).get("name") == "HB_M0S00.ANM",
                   "%d rows, %d anims" % (len(rows_g), len(anims_g)))

    # ---- 3. the ROOMMAP (the compiled k_dmsRoom drift gate) ------------
    cmap = parse_c_room_map()
    fails += check("compiled k_dmsRoom == the fresh W93-D derivation",
                   cmap == pairs,
                   "%d rows; drift: %s" % (len(cmap),
                   {k: (cmap.get(k), pairs.get(k)) for k in
                    set(cmap) | set(pairs)
                    if cmap.get(k) != pairs.get(k)} or "none"))

    # ---- 4. the RENDER pairs (loose run vs input/anim hidden) ----------
    with tempfile.TemporaryDirectory(prefix="w114r2_") as tmp:
        loose = {}
        for room, name, _ in TRIO:
            rc, png, log = render(tmp, room, name, name + ".DMS")
            ok = (rc == 0 and os.path.isfile(png) and
                  "served from the ROOM GLB embed" in log and
                  "cutscene: camera track active" in log)
            fails += check("LOOSE run %s@%s" % (name, room), ok,
                           "rc=%d png=%s" % (rc, os.path.isfile(png)))
            if ok:
                loose[(room, name)] = (png, md5(png), log)
        hidden_ok = True
        try:
            os.rename(ANIM, ANIM_HIDDEN)
            for room, name, want_tab in TRIO:
                rc, png, log = render(tmp, room, name + "_h", name)
                ok = (rc == 0 and os.path.isfile(png) and
                      "served from the ROOM GLB embed" in log and
                      "cutscene: camera track active" in log)
                fails += check("HIDDEN run %s@%s" % (name, room), ok,
                               "rc=%d png=%s" % (rc, os.path.isfile(png)))
                if not ok:
                    hidden_ok = False
                    continue
                if want_tab:
                    tab_ok = "driver table from the ROOM GLB embed" in log
                    fails += check("HIDDEN driver table GLB-first (%s)"
                                   % name, tab_ok,
                                   "the GLB driver rows drive the file")
                _, m5l, _ = loose[(room, name)]
                m5h = md5(png)
                fails += check("MD5 %s@%s (loose == hidden)" % (name, room),
                               m5l == m5h, "%s == %s" % (m5l, m5h))
        finally:
            if os.path.isdir(ANIM_HIDDEN):
                os.rename(ANIM_HIDDEN, ANIM)

        # ---- 5. the RUN_CUTSCENE.sh --test FORM (--cutscene-mode NAME,
        #      the package launcher's exact flags; corpus present): the
        #      mode boot == the --cutscene boot (W95-P4b's own
        #      byte-identity), both serving the ROOM GLB embed. (With
        #      the corpus hidden the mode's NAME resolver — sh1_main.c's
        #      W95-P4b disk-only probe, outside this wave's ownership —
        #      degrades to the graceful no-op; REMAINS for the primary.)
        rc, png, log = render(tmp, "THRFF03", "OPEN_mode", "OPEN", mode=True)
        ok = (rc == 0 and os.path.isfile(png) and
              "served from the ROOM GLB embed" in log and
              "cutscene: camera track active" in log)
        fails += check("RUN_CUTSCENE form (--cutscene-mode OPEN@THRFF03)",
                       ok, "rc=%d png=%s" % (rc, os.path.isfile(png)))
        if ok and ("THRFF03", "OPEN") in loose:
            m5l = loose[("THRFF03", "OPEN")][1]
            fails += check("RUN_CUTSCENE form md5 == --cutscene boot",
                           md5(png) == m5l, "%s == %s" % (md5(png), m5l))
        print("dms_glb_test: %s (md5 pairs: %s)" % (
            "ALL PASS" if fails == 0 else "FAILURES",
            ", ".join("%s=%s" % (n, md5(p)) for (r, n), (p, _, _)
                      in loose.items())))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
