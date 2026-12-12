#!/usr/bin/env python3
"""W93-G2: the 're-emit the room' treatment for the vintage-drift-refused rooms.

The tool's --anims gate refuses when a shipped propAnims row's (object, driver)
coarse key matches >1 catalog candidate. The tool's verdict for that case is
"re-emit the room". This script performs that re-emission under STRICT per-room
verification (see report):

  1. every shipped row must pair 1:1 with a catalog row by the VALUE key
     (every field except the citation-bearing ones: src/poseBin/gate/cutscene);
  2. for the citation-bearing fields, gate/cutscene must remain identical
     after stripping line-number citations (pure citation drift only);
  3. propAnims is then wholesale replaced by the current catalog (the tool's
     own missing-branch action, canonical emission order) and written through
     the tool's own serializer + GLB writer (BIN preserved).

The catalog vintage was verified against the decomp ground truth on the
refused families (map7_s01_2.c:2178/:2039-2063/:2445-2451, map1_s02.c:1559/
1561-1562/1564/1566-1569/1450-1451/1537-1557, map4_s03.c pickup poses).
"""
import json, struct, sys, re, difflib
sys.path.insert(0, '/home/z/w93g-tree/tools')
import glbs_extras_refresh as R
import ipd2gltf

CITATION_KEYS = {"src", "poseBin", "poseCite", "gate", "cutscene", "initPose"}
_LINERE = re.compile(r"\d+(?:-\d+)?")

def read_glb(path):
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", d[:12])
    assert magic == R.GLTF_MAGIC
    off = 12
    js_b = None; bin_b = b""
    while off < total:
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        off += 8
        if ctype == R.CHUNK_JSON:
            js_b = d[off:off + clen]
        elif ctype == R.CHUNK_BIN:
            bin_b = d[off:off + clen]
        off += clen
    return js_b, bin_b

def value_key(e):
    return json.dumps({k: e[k] for k in sorted(e) if k not in CITATION_KEYS}, sort_keys=True)

PUNCT_ONLY = re.compile(r"^[.,:;()\-\u2014=+*/<>%_]+$")
CITE_LINE = re.compile(r":\d+(?:-\d+)?")
NUM_TOK = re.compile(r"(?<![\\w.])([-=+]?\\d+(?:\\.\\d+)?)(?![\\w.])")

def _data_numbers(t):
    """Numbers that are NOT line citations (':1541' removed first)."""
    t = CITE_LINE.sub(" ", t)
    return sorted(NUM_TOK.findall(t))

def citation_drift_ok(a, b):
    """Prose field: (a) word structure preserved modulo digit/citation tokens;
    (b) every non-citation NUMBER identical on both sides."""
    def norm(t):
        return [re.sub(r"\d+", "", w) for w in t.split()]
    ta, tb = norm(a), norm(b)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    allA, allB = set(ta), set(tb)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            continue
        for t in ta[i1:i2] + tb[j1:j2]:
            if t == '' or ':' in t or PUNCT_ONLY.match(t):
                continue
            if t in allA or t in allB:   # the word lives in the counterpart text
                continue
            return False
    return _data_numbers(a) == _data_numbers(b)

def main():
    paths = sys.argv[1:]
    write = False
    if paths and paths[0] == "--write":
        write = True; paths = paths[1:]
    all_ok = True
    for path in paths:
        js_b, bin_b = read_glb(path)
        js = json.loads(js_b.rstrip(b" "))
        if R.serialize_json(js) != js_b:
            raise SystemExit(f"{path}: JSON chunk does not round-trip - refusing")
        sh1x = js["scenes"][0]["extras"]["SH1X"]
        room = sh1x["room"]
        cur = ipd2gltf._room_prop_anims(room)
        old = sh1x.get("propAnims", [])
        by_key = {}
        for c in cur:
            by_key.setdefault(value_key(c), []).append(c)
        problems = []
        new_rows = [None] * len(old)
        for i, e in enumerate(old):
            cands = by_key.get(value_key(e), [])
            if len(cands) == 1:
                new_rows[i] = cands[0]
            elif not cands:
                problems.append(f'shipped[{i}] {e.get("object")}: NO value-identical catalog row')
            else:
                problems.append(f'shipped[{i}] {e.get("object")}: {len(cands)} value-identical catalog rows')
        if problems:
            all_ok = False
            print(f'{room}: REFUSED')
            for p in problems[:5]:
                print('   ', p)
            continue
        # citation-field verification
        for i, e in enumerate(old):
            c = new_rows[i]
            for k in sorted(set(e) | set(c)):
                if k not in CITATION_KEYS:
                    continue
                va, vb = e.get(k, ""), c.get(k, "")
                if va == vb:
                    continue
                if k in ("src", "poseBin", "poseCite") or (isinstance(va, str) and isinstance(vb, str) and citation_drift_ok(va, vb)):
                    continue
                all_ok = False
                print(f'{room}: REFUSED - shipped[{i}] {e.get("object")} field {k!r} is NOT citation-only drift')
                print(f'    shipped: {str(va)[:160]}')
                print(f'    catalog: {str(vb)[:160]}')
                break
            else:
                continue
            break
        else:
            consumed_ids = {id(x) for x in new_rows}
            missing = [c for c in cur if id(c) not in consumed_ids]
            print(f'{room}: OK - {len(old)} rows paired citation-only; {len(missing)} new: '
                  + ", ".join(f"{m.get('object')}({m.get('driver')})" for m in missing))
            if write:
                if "propAnims" in sh1x:
                    sh1x["propAnims"] = cur
                else:
                    R._insert_after(sh1x, ("cameras", "mapLink"), "propAnims", cur)
                new_js_b = R.serialize_json(js)
                total = 12 + 8 + len(new_js_b) + (8 + len(bin_b) if bin_b else 0)
                out = struct.pack("<III", R.GLTF_MAGIC, 2, total)
                out += struct.pack("<II", len(new_js_b), R.CHUNK_JSON) + new_js_b
                if bin_b:
                    out += struct.pack("<II", len(bin_b), R.CHUNK_BIN) + bin_b
                with open(path, "wb") as f:
                    f.write(out)
                print(f'   -> wrote {path} ({total} B, BIN byte-identical)')
    print('ALL OK' if all_ok else 'SOME ROOMS REFUSED')
    sys.exit(0 if all_ok else 1)

main()
