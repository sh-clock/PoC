#!/usr/bin/env python3
"""w198_anm_reject_gate.py — the W198-G F2 sh1_chara_add usedEmbedded
reject-restore gate.

Builds crafted chara GLBs (a valid F1b-shaped skin + the hostile
extras.chara.anm.anmRaw embeds), compiles the REAL src/sh1_anm.c through
tools/tests/w198_anm_reject_harness.c (the w190_animlock unity-prefix
law), and drives sh1_chara_add one GLB per process:

  REJECT legs (the usedEmbedded reject — the skin parse must SUCCEED so
  the add reaches the ANM resolution, then the embedded anmRaw fails
  sh1_anm_load_buf's own reject paths):
    bad_bone_count  — anmRaw >= 26 B with boneCount 1  (the :195 reject)
    bad_kds         — keyframeDataSize != rot*9+tra*3  (the :200 reject)
    bad_overrun     — dataOffset+kds*kf > size         (the :209 reject)
  assertions per leg: rc == -1, g_anmCharaCount == 0, the slot's anmRaw
  == NULL (THIS branch — pristine main re-stores the pointer
  sh1_anm_load_buf already freed: DANGLING-RESTORE), hasAnm == 0.

  HANDOFF control (the untouched success half of the same path): the
  embed is the REAL input/HB_BASE.ANM — the load succeeds, ownership
  moves to c->anm.buf, anmRaw stays NULL, hasAnm == 1.

  The harness itself (both legs): if the slot's anmRaw is non-NULL it
  (a) DEREFERENCES it — ASan heap-use-after-free on pristine main (the
  live proof the restored pointer is post-free) — and (b) runs the
  REAL sh1_chara_shutdown over a forced g_anmCharaCount = 1 (the
  "slot ever gets counted" future): free() of the dangling pointer =
  the latent double-free, live under ASan on pristine main.  On this
  branch the same forced-count shutdown is the cleanup (free(NULL) +
  the never-counted slot's staged buffers reclaimed through the real
  shutdown) — ASan/LSan clean.

CONTROL (pristine main, REBUILT): every reject leg FAILS (anmRaw
non-NULL — the dangling restore), the ASan run aborts with
heap-use-after-free at the deref.

Usage: python3 -I tools/tests/w198_anm_reject_gate.py
"""
import base64
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HARNESS = os.path.join(HERE, "w198_anm_reject_harness.c")

NJOINT = 18   # == HB_BASE.ANM's boneCount (the handoff boneCount gate)


def b64(b):
    return base64.b64encode(b).decode()


def hostile_anm(kind):
    """A >= 26 B malformed ANM payload — one per sh1_anm_load_buf reject."""
    b = bytearray(30)
    struct.pack_into('<H', b, 0, 404)    # dataOffset
    b[2] = 1                             # rotationBoneCount
    b[3] = 1                             # translationBoneCount
    struct.pack_into('<H', b, 4, 12)     # keyframeDataSize (1*9 + 1*3)
    b[6] = 2                             # boneCount (passes the >= 2 gate)
    struct.pack_into('<H', b, 16, 1)     # keyframeCount
    if kind == 'bad_bone_count':
        b[6] = 1                         # < 2 -> the :195 reject
    elif kind == 'bad_kds':
        struct.pack_into('<H', b, 4, 99)  # != 12 -> the :200 reject
    elif kind == 'bad_overrun':
        struct.pack_into('<H', b, 16, 60000)  # 404+12*60000 > 30 -> :209
    else:
        raise ValueError(kind)
    return bytes(b)


def build_glb(path, anm_raw, anm_file=b"HB_BASE.ANM"):
    """A chara GLB with a VALID F1b-shaped skin and the given anmRaw embed.

    nodes[0] = the skinned mesh node ({mesh:0, skin:0}, the scene root);
    nodes[1..18] = the joints (extras.sh1xAnmBone 0..17);
    one primitive with POSITION/TEXCOORD_0/JOINTS_0/WEIGHTS_0 (4 verts,
    rigid (1,0,0,0) weights); skins[0] with the 18 joints + a MAT4
    identity IBM accessor; extras.chara carries the anmRaw + one
    mapAnims file (the embed payloads the reject paths own).
    """
    nverts = 4
    pos = b''.join(struct.pack('<3f', 0.0, 0.0, float(i))
                   for i in range(nverts))
    uv = b''.join(struct.pack('<2f', 0.25 * i, 0.0) for i in range(nverts))
    jn = b''.join(bytes((i % NJOINT, 0, 0, 0)) for i in range(nverts))
    wt = b''.join(struct.pack('<4f', 1.0, 0.0, 0.0, 0.0)
                  for i in range(nverts))
    ident = bytearray(16 * 4)
    struct.pack_into('<f', ident, 0, 1.0)
    struct.pack_into('<f', ident, 5 * 4, 1.0)
    struct.pack_into('<f', ident, 10 * 4, 1.0)
    struct.pack_into('<f', ident, 15 * 4, 1.0)
    ibm = bytes(ident) * NJOINT
    blob = pos + uv + jn + wt + ibm
    offs = [0, len(pos), len(pos) + len(uv), len(pos) + len(uv) + len(jn),
            len(pos) + len(uv) + len(jn) + len(wt)]

    def bv(o, l):
        return {"buffer": 0, "byteOffset": o, "byteLength": l}

    doc = {
        "scene": 0,
        "scenes": [{
            "name": "harness_chara",
            "nodes": [0],
            "extras": {"chara": {
                "name": "HarnessChara",
                "charaFileInfo": {"animFile": anm_file.decode()},
                "anm": {"anmRaw": b64(anm_raw)},
                "mapAnims": {"files": [
                    {"file": "HB_M0S00.ANM",
                     "bytes": b64(b"MAPANM-TEST-PAYLOAD-0123456789")},
                ]},
            }},
        }],
        "nodes": ([{"mesh": 0, "skin": 0}] +
                  [{"extras": {"sh1xAnmBone": k},
                    "translation": [0.0, 0.0, 0.02 * k]}
                   for k in range(NJOINT)]),
        "meshes": [{"primitives": [{
            "attributes": {"POSITION": 0, "TEXCOORD_0": 1,
                           "JOINTS_0": 2, "WEIGHTS_0": 3},
        }]}],
        "skins": [{"joints": list(range(1, NJOINT + 1)),
                   "inverseBindMatrices": 4}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": nverts,
             "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": nverts,
             "type": "VEC2"},
            {"bufferView": 2, "componentType": 5121, "count": nverts,
             "type": "VEC4"},
            {"bufferView": 3, "componentType": 5126, "count": nverts,
             "type": "VEC4"},
            {"bufferView": 4, "componentType": 5126, "count": NJOINT,
             "type": "MAT4"},
        ],
        "bufferViews": [
            bv(offs[0], len(pos)), bv(offs[1], len(uv)), bv(offs[2], len(jn)),
            bv(offs[3], len(wt)), bv(offs[4], len(ibm)),
        ],
        "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(doc).encode()
    js += b' ' * ((4 - len(js) % 4) % 4)
    bin_ = blob + b'\0' * ((4 - len(blob) % 4) % 4)
    out = (b'glTF' + struct.pack('<II', 2, 20 + 8 + len(js) + 8 + len(bin_)) +
           struct.pack('<I', len(js)) + b'JSON' + js +
           struct.pack('<I', len(bin_)) + b'BIN\x00' + bin_)
    with open(path, 'wb') as f:
        f.write(out)


def build(tmp, name, *extra):
    bin_ = os.path.join(tmp, name)
    cc = subprocess.run(
        ["cc", "-O1", "-std=c99", "-w", "-I", "src", "-o", bin_, *extra,
         os.path.relpath(HARNESS, REPO), "-lm"],
        cwd=REPO, capture_output=True, text=True)
    if cc.returncode != 0:
        print("w198_anm_reject_gate: FAIL (%s build)" % name)
        print(cc.stderr[:2000])
        return None
    return bin_


def run(bin_, glb):
    return subprocess.run([bin_, glb], cwd=REPO, capture_output=True,
                          text=True, timeout=120)


def parse(out):
    d = {}
    for line in out.splitlines():
        if line.startswith("ADD "):
            for tok in line.split()[1:]:
                k, _, v = tok.partition('=')
                d[k] = v
    return d


def main():
    if not os.path.isfile(HARNESS):
        print("w198_anm_reject_gate: FAIL (harness missing)")
        return 1
    with tempfile.TemporaryDirectory(prefix="w198ar_") as tmp:
        # ---- the crafted GLBs -----------------------------------------
        glbs = {}
        for kind in ('bad_bone_count', 'bad_kds', 'bad_overrun'):
            glbs[kind] = os.path.join(tmp, kind + '.glb')
            build_glb(glbs[kind], hostile_anm(kind))
        hb = os.path.join(REPO, "input", "HB_BASE.ANM")
        if not os.path.isfile(hb):
            print("w198_anm_reject_gate: FAIL (input/HB_BASE.ANM missing)")
            return 1
        glbs['handoff'] = os.path.join(tmp, 'handoff.glb')
        build_glb(glbs['handoff'], open(hb, 'rb').read())

        fails = []

        def check(kind, plain_r, san_r):
            d = parse(plain_r.stdout)
            ds = parse(san_r.stdout)
            if not d:
                fails.append("%s: no ADD line (plain rc=%d)" %
                             (kind, plain_r.returncode))
                return
            print("[%s] plain: rc=%s count=%s anmRaw=%s hasAnm=%s "
                  "anmBuf=%s" % (kind, d.get('rc'), d.get('count'),
                                 d.get('anmRaw'), d.get('hasAnm'),
                                 d.get('anmBuf')))
            if kind == 'handoff':
                # the untouched SUCCESS half of the embed path: the load
                # succeeds, ownership moves to c->anm.buf, anmRaw NULL
                if d.get('hasAnm') != '1' or d.get('anmRaw') != '(nil)':
                    fails.append("handoff: hasAnm!=1 or anmRaw!=NULL")
                if d.get('anmBuf') == '(nil)':
                    fails.append("handoff: c->anm.buf NULL (no handoff)")
            else:
                if d.get('rc') != '-1' or d.get('count') != '0':
                    fails.append("%s: rc!=%s or count!=0" % (kind, '-1'))
                if d.get('hasAnm') != '0':
                    fails.append("%s: hasAnm != 0" % kind)
                if d.get('anmRaw') != '(nil)':
                    fails.append("%s: the slot's anmRaw != NULL — the "
                                 "dangling restore (the freed pointer "
                                 "re-stored)" % kind)
            # the ASan run: no UAF / no double-free / no leaks (the
            # branch); pristine aborts at the deref (heap-use-after-free)
            # or the forced shutdown (double-free)
            bad = [l for l in (san_r.stderr or "").splitlines()
                   if "ERROR: AddressSanitizer" in l or "LeakSanitizer" in l]
            if san_r.returncode != 0 or bad:
                fails.append("%s: ASAN run rc=%d %s" %
                             (kind, san_r.returncode, bad[:2]))
            elif not ds:
                fails.append("%s: no ADD line (asan)" % kind)

        plain = build(tmp, "w198ar_plain")
        san = build(tmp, "w198ar_asan", "-fsanitize=address")
        if plain is None or san is None:
            return 1
        for kind in ('bad_bone_count', 'bad_kds', 'bad_overrun', 'handoff'):
            check(kind, run(plain, glbs[kind]), run(san, glbs[kind]))

        if fails:
            print("w198_anm_reject_gate: FAIL")
            for f in fails:
                print("  " + f)
            return 1
        print("w198_anm_reject_gate: ALL PASS (rejects leave nothing "
              "dangling; the handoff owns; ASAN/LSAN clean)")
        return 0


if __name__ == "__main__":
    sys.exit(main())
