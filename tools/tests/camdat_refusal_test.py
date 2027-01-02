#!/usr/bin/env python3
"""camdat_refusal_test.py — the W114-AU1 CAMDAT-REFUSAL LAW gate (permanent).

The law (the owner's own boot-log trap, demanded again): an AUTO-DISCOVERED
camdat (camdat.json found in the CWD/input dir — no --camdat given) whose
model does NOT match the booted GLB must be REFUSED entirely — never fly a
camera track authored for another world (the black-void frame). Then the
W114-AU1 fix order: (a) cutscene mode — the DMS camera track owns the view;
(b) the GLB's own SH1X.cameras — boot fixcam 0; (c) neither — a LOUD
actionable message + the best-effort static view (the room from its map
center — NOT a black void, NOT the wrong world). The engine's own camera
law behind it: the camera data belongs to the BOOTED map overlay
(vcInitCamera -> vcInitVCSystem(map_overlay_ptr->cameraPaths), decomp
src/bodyprog/view/vc_util.c:25; the per-map tables src/maps/mapN_sXX/
header.c `.cameraPaths = { #include "camera_paths.h" }` — 43 tables,
2355 records per the audit_camera_verbatim.py census) and the cutscene
camera owns the view through VC_USER_CAM_F (the drivers'
Dms_CameraTargetsGet -> vcUserCamTarget form, decomp map5_s03_2.c:594-595;
vcExecCamera skips the auto renewal, decomp vc_main.c:337-340).

CHECKS (all must pass; a check whose fixture GLB is absent is SKIPPED):
  1. CUTSCENE  — ER04FD.glb --cutscene-mode <the GLB's own cutscene>: the
                 old trap WARNINGs are GONE ("flies the WRONG world" /
                 "no usable fallback camera selected"), the REFUSED note +
                 "the CUTSCENE camera owns the view" prints, the cutscene
                 camera is active, and the shot is NOT a void.
  2. MATCHED   — THRF9FD.glb plain (the camdat's own authored model): NO
                 refusal anywhere; the camdat track flies (unchanged).
                 (W237: the track still DRIVES HARRY; the DEFAULT camera
                 is the road runtime — the check's law is the no-refusal/
                 no-trap/no-WARNING contract, unchanged by the flip.)
  3. FALLBACK  — ER04FD.glb --no-vcam (0 room cameras): the REFUSED WARNING
                 + the "fallback view: the room's map center" message with
                 the printed eye/watch, the room renders (not a void), and
                 the fallback frame is EXACTLY the explicit --cam boot at
                 the printed pose (the identity proof: the fallback camera
                 is a real camera pose in THIS room — never the wrong
                 world's track). W237: the static tier-(b)/(c) fallbacks
                 are the --no-vcam opt-out law now; a SECOND plain-boot
                 leg asserts the W237 default (the road camera, or the
                 loud fixed fallback on a zone-less GLB — never a hard
                 exit, never a void).
  4. ROOMCAM   — DR01FE.glb --no-vcam (has room cameras): the REFUSED
                 WARNING + "auto-fixcam: booting the room's own camera 0"
                 (tier b, the opt-out leg).
  5. EXPLICIT — ER04FD.glb --camdat camdat.json (the user's EXPLICIT
                 intent): NO refusal — the explicit camdat flies untouched.
  6. VCAM     — ER04FD.glb --vcam: the REFUSED WARNING names the user's
                 --vcam camera as the owner; Harry boots IN the room (the
                 placeholder's map-center pose), never the wrong world.

usage: python3 tools/tests/camdat_refusal_test.py [BIN] [LAYOUT]
       BIN     default $FOGPOC_BIN or the repo's ./fog_poc
       LAYOUT  default $FOGPOC_LAYOUT or /home/z/my-project/riptest/e2e
               (the e2e test layout: ER04FD/THRF9FD/DR01FE/SU0203 .glb +
               a camdat.json authored for THRF9FD + ERFFFE)
exit:  0 all PASS (skips allowed), 1 any FAIL
"""
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = (sys.argv[1] if len(sys.argv) > 1 else
       os.environ.get("FOGPOC_BIN") or os.path.join(REPO, "fog_poc"))
LAYOUT = (sys.argv[2] if len(sys.argv) > 2 else
          os.environ.get("FOGPOC_LAYOUT") or
          "/home/z/my-project/riptest/e2e")

# pngstat.py — the sibling minimal PNG reader (the brightness stats + the
# pixel-level frame compare; the same import style vcam_convergence.py uses
# for camera_roads.py)
_spec = importlib.util.spec_from_file_location(
    "pngstat", os.path.join(HERE, "pngstat.py"))
pngstat = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pngstat)

TRAP_LINE_A = "flies the WRONG world"      # the old wrong-world WARNING
TRAP_LINE_B = "no usable fallback camera selected"   # the old dead-end line


def run(glb, extra, outdir, name, t="t=10"):
    """one deterministic --shot boot in the layout dir; returns
    (rc, png, combined stdout+stderr)"""
    png = os.path.join(outdir, name + ".png")
    cmd = [BIN, "--glb", glb, "--shot", t + ",file=" + name + ".png",
           "--out", outdir] + extra
    p = subprocess.run(cmd, cwd=LAYOUT, capture_output=True, text=True,
                       timeout=300)
    return p.returncode, png, (p.stdout or "") + (p.stderr or "")


def stats(png):
    """(max, mean) grayscale stats of a shot (pngstat's own rd)"""
    w, h, px = pngstat.rd(png)
    mx = 0; s = 0; n = 0
    for y in range(h):
        for x in range(w):
            v = (px[y][x * 3] + px[y][x * 3 + 1] + px[y][x * 3 + 2]) // 3
            mx = max(mx, v); s += v; n += 1
    return mx, s / n


def frames_close(a, b, frac_tol=0.005, per_tol=8):
    """pixel-level frame identity with a rounding tolerance (the --cam CLI
    re-parses the printed 3-decimal pose; the raster quantization eats the
    sub-millimeter rest — md5-identical in practice, tolerant by contract)"""
    if hashlib.md5(open(a, "rb").read()).hexdigest() == \
       hashlib.md5(open(b, "rb").read()).hexdigest():
        return True, "md5-identical"
    w, h, pa = pngstat.rd(a)
    w2, h2, pb = pngstat.rd(b)
    if (w, h) != (w2, h2):
        return False, f"size {w}x{h} vs {w2}x{h2}"
    n = w * h; over = 0
    for y in range(h):
        for x in range(w):
            va = (pa[y][x * 3] + pa[y][x * 3 + 1] + pa[y][x * 3 + 2]) // 3
            vb = (pb[y][x * 3] + pb[y][x * 3 + 1] + pb[y][x * 3 + 2]) // 3
            if abs(va - vb) > per_tol:
                over += 1
                if over > frac_tol * n:
                    return False, f"{100.0 * over / n:.2f}% pixels > +-{per_tol}"
    return True, f"{100.0 * over / n:.3f}% pixels > +-{per_tol} (tolerance)"


def glb_cutscene(glb_path):
    """the first cutscene NAME the room GLB embeds (extras.SH1X.cutscenes)
    — the test boots the room's OWN cutscene, never a foreign one"""
    try:
        d = open(glb_path, "rb").read()
        length = struct.unpack_from("<I", d, 8)[0]
        off = 12; j = None
        while off < length:
            clen, ctype = struct.unpack_from("<II", d, off)
            if ctype == 0x4E4F534A:      # 'JSON'
                j = json.loads(d[off + 8:off + 8 + clen]
                               .decode("utf-8", "replace"))
            off += 8 + clen
        cs = j["scenes"][0]["extras"]["SH1X"].get("cutscenes", {})
        names = list(cs.keys()) if isinstance(cs, dict) else []
        return names[0] if names else None
    except Exception:
        return None


def main():
    fails = 0
    skips = 0

    def check(label, ok, detail=""):
        nonlocal fails
        print(f"[{'PASS' if ok else 'FAIL'}] {label}"
              f"{(' — ' + detail) if detail else ''}")
        if not ok:
            fails += 1

    def skip(label, why):
        nonlocal skips
        print(f"[SKIP] {label} — {why}")

    def have(name):
        return os.path.isfile(os.path.join(LAYOUT, name))

    if not os.path.isfile(BIN):
        print(f"FAIL camdat_refusal_test: binary {BIN} not found")
        return 1
    if not have("camdat.json"):
        print(f"FAIL camdat_refusal_test: no camdat.json in {LAYOUT}")
        return 1

    with tempfile.TemporaryDirectory(prefix="w114au1_") as tmp:
        # -- 1. CUTSCENE: the DMS camera owns the view ------------------
        if have("ER04FD.glb"):
            cut = glb_cutscene(os.path.join(LAYOUT, "ER04FD.glb")) or "NURSE2"
            rc, png, log = run("ER04FD.glb", ["--cutscene-mode", cut],
                               tmp, "q9v_cutscene")
            # the exact gate-i law: NO WARNING about the wrong-world camdat
            bad_warn = [ln for ln in log.splitlines()
                        if "WARNING" in ln and "camdat" in ln.lower()]
            ok = (rc == 0 and os.path.isfile(png)
                  and TRAP_LINE_A not in log and TRAP_LINE_B not in log
                  and "cutscene: camera track active" in log
                  and "REFUSED" in log
                  and "the CUTSCENE camera owns the view" in log
                  and not bad_warn)
            detail = f"rc={rc} cutscene={cut} badWARN={len(bad_warn)}"
            if ok and os.path.isfile(png):
                mx, mean = stats(png)
                ok = mx >= 100 and mean >= 15
                detail += f" shot max={mx} mean={mean:.1f}"
            check("CUTSCENE: the refused camdat never fights the DMS "
                  "camera (no wrong-world WARNING)", ok, detail)
        else:
            skip("CUTSCENE", "ER04FD.glb not in the layout")

        # -- 2. MATCHED: the authored model flies (unchanged) ------------
        if have("THRF9FD.glb"):
            rc, png, log = run("THRF9FD.glb", [], tmp, "q9v_matched")
            ok = (rc == 0 and os.path.isfile(png) and "REFUSED" not in log
                  and TRAP_LINE_A not in log and TRAP_LINE_B not in log
                  and "WARNING" not in log)
            check("MATCHED: THRF9FD boots its own camdat track "
                  "(no refusal, no trap)", ok, f"rc={rc}")
        else:
            skip("MATCHED", "THRF9FD.glb not in the layout")

        # -- 3. FALLBACK: the map-center static view (tier c) -------------
        # W237 (the --vcam default flip): the tier-(b)/(c) static fallbacks
        # are the --no-vcam law now — the plain boot renders the DEFAULT
        # road camera when the GLB has a zones table (and the loud
        # fixed-angle fallback when it has not), so the tier assertions
        # run on the OPT-OUT leg (the pre-W237 surface, restored verbatim),
        # and the plain leg asserts the new default: never a hard exit,
        # never the wrong world's track, never a void.
        if have("ER04FD.glb"):
            rc, png, log = run("ER04FD.glb", ["--no-vcam"], tmp, "q9v_fallback")
            ok = (rc == 0 and os.path.isfile(png)
                  and TRAP_LINE_A not in log and TRAP_LINE_B not in log
                  and "REFUSED" in log
                  and "fallback view: the room's map center" in log
                  and "0 room camera(s)" in log)
            detail = f"rc={rc}"
            if ok and os.path.isfile(png):
                mx, mean = stats(png)
                ok = mx >= 100 and mean >= 10      # not a void
                detail += f" shot max={mx} mean={mean:.1f}"
            # the IDENTITY proof: the fallback frame == the explicit --cam
            # boot at the pose the engine printed in the message
            if ok:
                pose = None
                for ln in log.splitlines():
                    if ln.startswith("fallback view: the room's map center"):
                        seg = ln.split("(eye ")[1].split(")")[0]
                        vals = [v.strip() for v in seg.replace(
                            " watch ", ",").replace(" fov ", ",").split(",")]
                        pose = ",".join(vals)
                        break
                if pose:
                    rc2, png2, log2 = run("ER04FD.glb", ["--cam", pose],
                                          tmp, "q9v_fallback_ref")
                    same, why = frames_close(png, png2)
                    check("FALLBACK IDENTITY: the fallback frame == the "
                          "explicit --cam boot at the printed pose (the "
                          "camera is a real pose in THIS room)",
                          rc2 == 0 and same, why)
                else:
                    check("FALLBACK IDENTITY: the printed pose parsed", False,
                          "no 'fallback view: ... (eye ...)' line")
            check("FALLBACK: ER04FD (0 room cameras) boots the map-center "
                  "static view with the loud actionable message (--no-vcam "
                  "opt-out leg)", ok, detail)
            # W237: the plain DEFAULT boot — the road camera owns the view
            # when the zones table is healthy; a zone-less GLB falls back
            # to the same fixed-angle law with the loud W237 warning. The
            # invariant either way: rc 0, the refusal named, no trap lines,
            # a rendered (non-void) frame.
            rc, png, log = run("ER04FD.glb", [], tmp, "q9v_fallback_def")
            ok = (rc == 0 and os.path.isfile(png)
                  and TRAP_LINE_A not in log and TRAP_LINE_B not in log
                  and "REFUSED" in log
                  and ("vcam: " in log
                       or "falling back to the room's own fixed camera law" in log))
            detail = f"rc={rc}"
            if ok and os.path.isfile(png):
                mx, mean = stats(png)
                ok = mx >= 100 and mean >= 10      # not a void
                detail += f" shot max={mx} mean={mean:.1f}"
            check("FALLBACK (W237 DEFAULT): the plain boot renders the road "
                  "camera (or the loud fixed fallback), never a hard exit, "
                  "never a void", ok, detail)
        else:
            skip("FALLBACK", "ER04FD.glb not in the layout")

        # -- 4. ROOMCAM: the GLB's own camera 0 (tier b) -----------------
        if have("DR01FE.glb"):
            rc, png, log = run("DR01FE.glb", ["--no-vcam"], tmp, "q9v_roomcam")
            ok = (rc == 0 and os.path.isfile(png)
                  and "REFUSED" in log
                  and "auto-fixcam: booting the room's own camera 0" in log
                  and TRAP_LINE_A not in log and TRAP_LINE_B not in log)
            if ok and os.path.isfile(png):
                mx, mean = stats(png)
                ok = mx >= 100 and mean >= 10
            check("ROOMCAM: DR01FE (has room cameras) boots the room's own "
                  "camera 0 after the refusal (tier b, --no-vcam opt-out "
                  "leg)", ok, f"rc={rc}")
        else:
            skip("ROOMCAM", "DR01FE.glb not in the layout")

        # -- 5. EXPLICIT: the user's --camdat is never refused -----------
        if have("ER04FD.glb"):
            rc, png, log = run("ER04FD.glb", ["--camdat", "camdat.json"],
                                tmp, "q9v_explicit")
            ok = (rc == 0 and os.path.isfile(png) and "REFUSED" not in log
                  and "camdat camdat.json: model" in log)
            check("EXPLICIT: --camdat camdat.json flies untouched (the "
                  "refusal law is the AUTO-discovered camdat's only)", ok,
                  f"rc={rc}")
        else:
            skip("EXPLICIT", "ER04FD.glb not in the layout")

        # -- 6. VCAM: the game road-camera runtime owns the view ----------
        if have("ER04FD.glb"):
            rc, png, log = run("ER04FD.glb", ["--vcam"], tmp, "q9v_vcam")
            ok = (rc == 0 and os.path.isfile(png)
                  and "REFUSED" in log
                  and "your --vcam camera owns the view" in log
                  and TRAP_LINE_A not in log and TRAP_LINE_B not in log
                  and "vcam: " in log)
            check("VCAM: the refused camdat leaves --vcam the view (Harry "
                  "boots on the placeholder pose, in THIS room)", ok,
                  f"rc={rc}")
        else:
            skip("VCAM", "ER04FD.glb not in the layout")

    print(f"camdat_refusal_test: "
          f"{'ALL PASS' if fails == 0 else str(fails) + ' FAIL'}"
          f" ({skips} skipped)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
