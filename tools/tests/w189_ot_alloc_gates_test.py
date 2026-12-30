#!/usr/bin/env python3
"""w189_ot_alloc_gates_test.py — the W189-M catch-up for the sh1_sh1x_ot.c
allocation family (the Task 4-A audit finding: scene_load_glb_q's unchecked
mat/tex/imgBlobDead callocs + the two texBlob grow loops + the flat-tex
realloc; scene_merge's six grow reallocs).

Compiles tools/tests/w189_ot_alloc_gates_harness.c (the unity-prefix
battery over the REAL src/sh1_sh1x_ot.c scene_load_glb_q + scene_merge —
no stub, no copy; calloc/realloc are deterministically interposable for
the sh1x_ot component only, by call index) and requires ALL PASS:

  1. the LOADER SWEEP over the shipped THRF9FD.glb — every interposed
     calloc/realloc index refused in turn: the unchecked trio (mat #1,
     tex #C-1, imgBlobDead #C) must come back as the clean 0-return
     refuse; the CHECKED clut callocs in between keep the load alive
     (the W103 RGBA8-fallback control); every interposed realloc (the
     blob grow family) must refuse.
  2. the same sweep over two driver-built corner GLBs (the same JSON
     surgery idiom as chunkstream_ab_test.py):
       - one material's baseColorTexture stripped -> the flat-tex
         realloc path runs;
       - the images array emptied + every baseColorTexture stripped ->
         the flat-texel blob grow runs FROM A NULL BLOB (the :613
         twin's only reachable shape).
  3. the MERGE SWEEP — scene_merge(dst, src) with every pre-flight
     grow refused: rc==0, dst's counts + content unchanged, src
     untouched (rawTex ownership never moved); after the last refusal
     the SAME pair merges (the LIVE-room-uncorrupted contract). Both
     a THR+DRU pair (src's blob empty — 5 grows) and a THR+THR pair
     (the texBlob grow — 6 grows) run.
  4. the zero-count corner (the realloc(ptr,0) false-OOM guard).

The second build runs the same battery under -fsanitize=address: the
refuse paths must be free of leaks (the loader's SELF-CLEANING 0-return
contract — the callers free the struct only) and OOB/double-free.

CONTROL (pristine main, i.e. WITHOUT the fixes): the recorded control
is the main-worktree run below — the same harness over main's unchecked
code SEGVs at the first injected failure (the NULL-deref the audit
found); run it manually with:
  git worktree add <dir> main && cp tools/tests/w189_ot_alloc_gates_harness.c \
      <dir>/tools/tests/ && cd <dir> && cc -O1 -std=c99 -w -I src -o /tmp/w189ot_main \
      tools/tests/w189_ot_alloc_gates_harness.c -lm && /tmp/w189ot_main

Usage: python3 -I tools/tests/w189_ot_alloc_gates_test.py
"""
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w189_ot_alloc_gates_harness.c")
THR = os.path.join(REPO, "THRF9FD.glb")
DRU = os.path.join(REPO, "DRU0100.glb")


def read_glb(path):
    d = open(path, "rb").read()
    assert d[:4] == b"glTF", "not a GLB"
    jlen = struct.unpack_from("<I", d, 12)[0]
    js = json.loads(d[20:20 + jlen])
    rest = d[20 + jlen:]
    return js, rest


def write_glb(path, js, rest):
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    while len(jb) % 4:
        jb += b" "
    total = 12 + 8 + len(jb) + len(rest)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(jb), 0x4E4F534A) + jb + rest
    with open(path, "wb") as f:
        f.write(out)


def build_variants(tmp):
    """the flat-path corner GLBs (the shipped rooms are fully textured,
    so the flat-tex realloc / the flat-texel blob grow never run on
    them — the driver builds the two shapes the loader needs):
      flat  — ONE material's baseColorTexture stripped (flatN = 1: the
              flat-tex realloc runs);
      nul   — the images array emptied + EVERY baseColorTexture stripped
              (nImgs = 0, flatN = all: the image loop never grows the
              blob, so the first flat texel grows it FROM NULL — the
              :613 twin's only reachable shape)."""
    js, rest = read_glb(THR)

    jf = json.loads(json.dumps(js))
    pm = jf["materials"][0].get("pbrMetallicRoughness", {})
    pm.pop("baseColorTexture", None)
    jf["materials"][0]["pbrMetallicRoughness"] = pm
    flat = os.path.join(tmp, "thr_flat1.glb")
    write_glb(flat, jf, rest)

    jn = json.loads(json.dumps(js))
    jn["images"] = []
    for m in jn["materials"]:
        pm = m.get("pbrMetallicRoughness", {})
        pm.pop("baseColorTexture", None)
        m["pbrMetallicRoughness"] = pm
    nul = os.path.join(tmp, "thr_nulimg.glb")
    write_glb(nul, jn, rest)
    return flat, nul


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w189_ot_alloc_gates_test: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def main():
    if not os.path.isfile(HARNESS):
        print("w189_ot_alloc_gates_test: FAIL (harness missing)")
        return 1
    if not os.path.isfile(THR):
        print("w189_ot_alloc_gates_test: FAIL (THRF9FD.glb not in the repo root)")
        return 1
    if not os.path.isfile(DRU):
        print("w189_ot_alloc_gates_test: FAIL (DRU0100.glb not in the repo root)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w189ot_") as tmp:
        flat, nul = build_variants(tmp)
        plain = build(tmp, "w189ot_plain")
        if plain is None:
            return 1
        r = subprocess.run([plain, THR, DRU, flat, nul], cwd=REPO,
                           capture_output=True, text=True, timeout=1200)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            print("w189_ot_alloc_gates_test: FAIL (assertions)")
            return 1

        san = build(tmp, "w189ot_asan", "-fsanitize=address")
        if san is None:
            return 1
        r2 = subprocess.run([san, THR, DRU, flat, nul], cwd=REPO,
                            capture_output=True, text=True, timeout=3600)
        sys.stdout.write(r2.stdout)
        bad = [l for l in (r2.stderr or "").splitlines()
               if "ERROR: AddressSanitizer" in l or "LeakSanitizer" in l]
        if r2.returncode != 0 or bad:
            print("w189_ot_alloc_gates_test: FAIL (ASAN)")
            for l in bad[:10]:
                print("  " + l)
            return 1
        print("w189_ot_alloc_gates_test: ALL PASS (refuses + ASAN clean)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
