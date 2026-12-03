#!/usr/bin/env python3
"""glbs_extras_refresh.py — refresh STALE SH1X extras blocks in shipped GLBs
through the ripper's OWN emission functions (no manual value authoring).

W63 (f3): the shipped GLB sets (glbs_v33 / glbs_anim) were emitted at various
ripper vintages. Two extras blocks can go stale against the CURRENT decomp
data without any geometry change:

  * SH1X.env        — emitted from tools/room_env_table.json. The W59
                      "accurate room-original environments" fix (15eaefc)
                      corrected the table (36 rain+ -> none, 2 snow+ -> none
                      + particle.c:64-73 MAP_PARTICLE_HAS_* citations) but
                      shipped GLBs emitted BEFORE that commit still carry
                      the stale weather label + src citation.
  * SH1X.propAnims  — emitted from the _PROP_ANIMS catalog. The v27
                      posPerInst-first-cell attach rule under-attached the
                      carousel horse sineBob entries (the engine adds them
                      OVERLAY-WIDE: map6_s04_2.c:3546-3645 has NO
                      PLAYER_IN_MAP_CHUNK; the per-frame add is gated by the
                      event flags + the per-instance
                      Vw_AabbVisibleInScreenCheck only). The W63-f3 ripper
                      fix restores the tag-manifest attach.

This tool refreshes ONLY those blocks, in place, through the CURRENT
ripper's own _room_env() / _room_prop_anims() (imported from
tools/ipd2gltf.py — the same code path a re-emission runs), and REFUSES to
write unless every other JSON value is byte-identical. It is the faithful
equivalent of re-running the ripper on the affected inputs when the
original conversion corpus (the full room roster that also feeds the
mapLink neighbor derivation) is no longer available — the GLB itself is
the byte-identical IPD+TIM source (tools/tests/sh1x_roundtrip.py proof).

Per file it prints the intended delta and exits non-zero on ANY unexpected
difference (the JSON chunk must round-trip byte-identically apart from the
declared fields).
"""
import argparse
import importlib.util
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))      # .../tools

_spec = importlib.util.spec_from_file_location("ipd2gltf",
                                               os.path.join(HERE, "ipd2gltf.py"))
ipd2gltf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ipd2gltf)

GLTF_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

ENV_ALLOWED_FIELDS = ("weather", "src")   # W63-f3: the ONLY editable env fields


def read_glb(path):
    d = open(path, "rb").read()
    magic, ver, total = struct.unpack("<III", d[:12])
    if magic != GLTF_MAGIC:
        raise SystemExit(f"{path}: not a GLB")
    off = 12
    js_b = None
    bin_b = b""
    while off < total:
        clen, ctype = struct.unpack("<II", d[off:off + 8])
        off += 8
        if ctype == CHUNK_JSON:
            js_b = d[off:off + clen]
        elif ctype == CHUNK_BIN:
            bin_b = d[off:off + clen]
        off += clen
    return js_b, bin_b


def serialize_json(js):
    """The ripper's own GLB JSON serialization (write_glb, verbatim)."""
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    padj = (4 - len(jb) % 4) % 4
    return jb + b" " * padj


def walk_diff(a, b, path="", out=None):
    if out is None:
        out = []
    if type(a) != type(b):
        out.append((path, "TYPE", a, b))
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((path + "/" + k, "ADDED", None, b[k]))
            elif k not in b:
                out.append((path + "/" + k, "REMOVED", a[k], None))
            else:
                walk_diff(a[k], b[k], path + "/" + k, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append((path, "LEN", len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            walk_diff(x, y, f"{path}[{i}]", out)
    else:
        if a != b:
            out.append((path, "VAL", a, b))
    return out


def refresh(path, do_env, do_anims, write):
    js_b, bin_b = read_glb(path)
    js = json.loads(js_b.rstrip(b" "))
    # sanity: reserializing the UNTOUCHED document must be byte-identical
    # (proves float/key-order stability under the ripper's serializer).
    if serialize_json(js) != js_b:
        raise SystemExit(f"{path}: JSON chunk does not round-trip byte-identically "
                         "- refusing to touch it")
    sh1x = js["scenes"][0]["extras"]["SH1X"]
    room = sh1x["room"]
    intended = []

    # ---- SH1X.env refresh (the W59 table fix rides through _room_env) ----
    if do_env:
        fresh = ipd2gltf._room_env(room)
        if fresh is None:
            raise SystemExit(f"{path}: {room} not in room_env_table.json")
        old = sh1x.get("env")
        if old is None:
            raise SystemExit(f"{path}: no SH1X.env block to refresh")
        for k in ("presetIdx0", "presetIdx1", "field16", "field17", "mapType",
                  "mapFlags", "overlay", "preset0", "preset1"):
            if old.get(k) != fresh.get(k):
                raise SystemExit(f"{path}: env.{k} differs from the table "
                                 f"({old.get(k)!r} vs {fresh.get(k)!r}) - this is "
                                 "NOT a label-only refresh; re-emit the room")
        for k in ENV_ALLOWED_FIELDS:
            if old.get(k) != fresh.get(k):
                intended.append(f"env.{k}: {old.get(k)!r} -> {fresh.get(k)!r}")
                old[k] = fresh[k]

    # ---- SH1X.propAnims completion (the W63-f3 attach fix rides through
    # _room_prop_anims; PRE-EXISTING entries must be emission-identical) ----
    if do_anims:
        cur = ipd2gltf._room_prop_anims(room)
        old = sh1x.get("propAnims", [])
        cur_keys = [(e.get("object"), e.get("driver"),
                     tuple(e.get("instRange") or ()), e.get("count"))
                    for e in cur]
        old_keys = [(e.get("object"), e.get("driver"),
                     tuple(e.get("instRange") or ()), e.get("count"))
                    for e in old]
        if len(set(cur_keys)) != len(cur_keys) or len(set(old_keys)) != len(old_keys):
            raise SystemExit(f"{path}: duplicate propAnims catalog keys - "
                             "cannot align; re-emit the room")
        for i, e in enumerate(old):
            if old_keys[i] not in cur_keys:
                raise SystemExit(f"{path}: shipped propAnims[{i}] "
                                  f"({e.get('object')}) is not in the current "
                                  "catalog - vintage drift; re-emit")
            j = cur_keys.index(old_keys[i])
            if json.dumps(e, sort_keys=True) != json.dumps(cur[j], sort_keys=True):
                raise SystemExit(f"{path}: shipped propAnims[{i}] "
                                  f"({e.get('object')}) differs from the current "
                                  f"emission (catalog index {j}) - vintage "
                                  "drift; re-emit")
        missing = [cur[j] for j in range(len(cur)) if cur_keys[j] not in old_keys]
        for m in missing:
            intended.append(f"propAnims + {m.get('object')} ({m.get('driver')})")
        if missing:
            # canonical emission order (the current catalog order); the
            # pre-existing entries are byte-identical members of it.
            sh1x["propAnims"] = cur

    if not intended:
        print(f"{room}: nothing stale - no change")
        return False
    new_js_b = serialize_json(js)
    # verify: diffing the new document against the ORIGINAL must yield
    # EXACTLY the intended field set - anything under SH1X.env besides
    # weather/src, or ANYTHING outside the SH1X extras, refuses the write.
    d = walk_diff(json.loads(js_b.rstrip(b" ")), json.loads(new_js_b.rstrip(b" ")))
    bad = [x for x in d
           if not x[0].startswith("/scenes[0]/extras/SH1X/propAnims")
           and not (x[0].startswith("/scenes[0]/extras/SH1X/env")
                    and any(x[0] == "/scenes[0]/extras/SH1X/env/" + f
                            for f in ENV_ALLOWED_FIELDS))]
    if bad or not d:
        for x in d:
            print("   DIFF", x[0], x[1], str(x[2])[:40], "->", str(x[3])[:40])
        raise SystemExit(f"{path}: UNEXPECTED differences - refusing to write")
    for line in intended:
        print(f"  {room}: {line}")
    if write:
        total = 12 + 8 + len(new_js_b) + (8 + len(bin_b) if bin_b else 0)
        out = struct.pack("<III", GLTF_MAGIC, 2, total)
        out += struct.pack("<II", len(new_js_b), CHUNK_JSON) + new_js_b
        if bin_b:
            out += struct.pack("<II", len(bin_b), CHUNK_BIN) + bin_b
        with open(path, "wb") as f:
            f.write(out)
        print(f"  -> wrote {path} ({total} B, BIN chunk byte-identical)")
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("glb", nargs="+")
    ap.add_argument("--env", action="store_true",
                    help="refresh SH1X.env weather/src from the current table")
    ap.add_argument("--anims", action="store_true",
                    help="complete SH1X.propAnims from the current catalog")
    ap.add_argument("--write", action="store_true",
                    help="write the refreshed GLB (default: dry-run)")
    args = ap.parse_args()
    if not (args.env or args.anims):
        ap.error("need --env and/or --anims")
    changed = 0
    for p in args.glb:
        if refresh(p, args.env, args.anims, args.write):
            changed += 1
    print(f"{changed}/{len(args.glb)} GLBs {'refreshed' if args.write else 'stale (dry-run)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
