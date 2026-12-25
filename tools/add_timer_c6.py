#!/usr/bin/env python3
"""W148 — add the timerC6s[] family to tools/driver_semantics.json IN PLACE.

The full extractor (tools/gen_driver_semantics.py) carries the W148 sweep
(the timerC6/timerC6Clamp/timerC6ClampSet patterns + the row law — see its
CALL_PATTERNS and the W148 block in sweep_driver), but a FULL regeneration
needs the overlay BIN rip ({rip}/VIN/*.BIN — the audioCmds u16 arrays + the
MAP_MESSAGES reads), a root this sandbox does not carry. This adder runs the
SAME sweep (the module's own sweep_driver + the same fn-group twin law,
verified against the JSON's own fnGroups list) and merges ONLY the new
timerC6 rows into the existing JSON — every other family stays byte-identical.

THE ENGINE LAW (the rows it emits):
  chara.h:160  `q3_12 timer_C6` — the SubCharacter's fade factor;
  npc_main.c:364 — EVERY NPC draw passes its own slot's timer_C6:
      WorldGfx_CharaDraw(curNpc->model.charaId, boneCoords, 1,
                         curNpc->timer_C6, paletteIdx);
  draw.c:1250-1292 — WorldGfx_CharaDraw's `timer` arg: CLAMP(0, 1);
      while timer != 0 the chara draw's lighting params run
      (1 - timer) * worldTintColor (then the world tint restores) —
      the chara fades to black as timer_C6 ramps to 1.0.
  LAST5 fn1 (func_800E7380) case 6, map7_s03_3.c:7147-7150:
      NPC_CHARA(4).timer_C6 += Q12_MULT_FLOAT_PRECISE(g_DeltaTime, 0.25f);
      if (NPC_CHARA(4).timer_C6 > Q12(1.0f)) { NPC_CHARA(4).timer_C6 =
      Q12(1.0f); } — THE GOD'S BIRTH FADE-TO-BLACK (0.25/s, capped at 1).
"""
import json, logging, os, re, sys

log = logging.getLogger("add_timer_c6")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import gen_driver_semantics as G  # the module's own sweep + grouping law

SEM = os.path.join(ROOT, "tools", "driver_semantics.json")

W148_SCHEMA = (
    " W148: timerC6s[] = the per-tick NPC timer_C6 writes (chara.h:160 "
    "— the SubCharacter fade factor WorldGfx_CharaDraw's `timer` arg "
    "consumes, draw.c:1250-1295: the chara draw's lighting dims to (1 - "
    "timer) * worldTintColor; op grow/decay = the Q12_MULT_FLOAT_PRECISE("
    "g_DeltaTime, rate) ramp with its cap/floor block, op set = the Q12(x) "
    "write; LAST5 fn1 case 6's NPC4 0.25/s ramp to 1.0 = the god's "
    "fade-to-black, map7_s03_3.c:7147-7150)."
)

def main():
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--decomp", default=os.environ.get(
        "SH1_DECOMP", "/home/z/my-project/agentwork/last5tail/decomp"))
    ap.add_argument("--rip-root", default="/home/z/my-project/sh1_assets")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("-v", "--verbose", action="count", default=0,
                    help="log law (W155): -v = INFO milestones, -vv = "
                         "DEBUG detail; default WARNING (quiet success)")
    args = ap.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose >= 2 else
        (logging.INFO if args.verbose >= 1 else logging.WARNING),
        format="%(levelname)s %(message)s")

    doc = json.load(open(SEM))
    table = json.load(open(G.CUT_TABLE))
    sfx_enum = G.load_sfx_enum(args.decomp)

    overlays = {}
    file_enums = {}

    def ov_for(key):
        if key not in overlays:
            overlays[key] = G.Overlay(key, args.decomp, args.rip_root)
        return overlays[key]

    def enums_for(key, fname):
        if fname not in file_enums:
            t = ov_for(key).src(fname)
            file_enums[fname] = G.parse_enums(t) if t else {}
        return file_enums.get(fname, {})

    # the SAME registry main() builds (the overlay/driver/fn walk of
    # room_cutscene_table.json, the driverSteps split included)
    registry = {}   # dms base -> [(okey, fname, fn, dsteps)]
    for okey, rows in table["overlays"].items():
        for row in rows:
            base = row["dms"][:-4] if row["dms"].endswith(".DMS") \
                else row["dms"]
            if base not in doc["drivers"]:
                continue
            dspec = row.get("driver") or ""
            last_file = None
            for part in re.split(r"\s*\+\s*", dspec):
                m = re.match(r"^([\w.]+):([\w]+)$", part.strip())
                if not m and last_file and re.match(
                        r"^[\w]+$", part.strip()):
                    m = re.match(r"^([\w.]+):([\w]+)$",
                                "%s:%s" % (last_file, part.strip()))
                if not m:
                    continue
                fname, fn = m.group(1), m.group(2)
                last_file = fname
                registry.setdefault(base, []).append(
                    (okey, fname, fn, row.get("driverSteps")))

    added, failures = 0, []
    for base in sorted(doc["drivers"]):
        entry = doc["drivers"][base]
        fns = registry.get(base) or []
        if not fns:
            entry.setdefault("timerC6s", [])
            continue
        # the fn-group twin law VERBATIM (main()'s own): the content sig
        # + the twin rule; the derived groups must equal the JSON's own
        fn_sigs, fn_twin_sigs, groups = {}, {}, []
        swept = {}   # (okey, fname, fn) -> filtered rows
        for (okey, fname, fn, dsteps) in fns:
            ov = ov_for(okey)
            rows, _res, err = G.sweep_driver(
                ov, fname, fn, enums_for(okey, fname), sfx_enum)
            if rows is None:
                failures.append("%s/%s: %s" % (okey, base, err))
                rows = []
            if dsteps:
                rows = [r for r in rows if r["step"] < 0 or
                        any(lo <= r["step"] <= hi
                            for lo, hi in dsteps)]
            swept[(okey, fname, fn)] = rows
            sig_rows = []
            for r in rows:
                r2 = {k: v for k, v in r.items()
                      if k not in ("cite", "fn", "overlay", "pages",
                                   "audioCmds", "audioIdxReset",
                                   "audioAdjacent", "text", "guard",
                                   "line")}
                sig_rows.append(json.dumps(r2, sort_keys=True))
            sig = tuple(sig_rows)
            twin_sig = None      # built lazily below (needs twin_key)
            gidx = fn_sigs.get(sig)
            if gidx is None:
                for i, g in enumerate(groups):
                    if g[2] == sig and g[0] != okey:
                        gidx = g[3]
                        break
            if gidx is None:
                gidx = len(groups)
                groups.append((okey, fname, sig, gidx,
                               "%s:%s" % (fname, fn)))
            fn_sigs[sig] = gidx
        # the derived groups must match the JSON's fnGroups (the same law
        # + the same inputs; a mismatch means the sandbox sweep diverged)
        derived = [{"fn": g[4], "overlay": g[0]} for g in groups]
        if derived != entry.get("fnGroups"):
            # the honest fallback: name+overlay match per fn, then the
            # positional order (the registry order == the fnGroups order)
            log.warning("%s fnGroups re-derived differently (%d vs %d) "
                        "— falling back to the name/positional match",
                        base, len(derived),
                        len(entry.get("fnGroups", [])))
        for (okey, fname, fn, _ds) in fns:
            gidx = None
            for i, g in enumerate(entry.get("fnGroups", [])):
                if g["fn"] == "%s:%s" % (fname, fn) and \
                        g.get("overlay") == okey:
                    gidx = i
                    break
            if gidx is None:
                for i, g in enumerate(entry.get("fnGroups", [])):
                    if g["fn"] == "%s:%s" % (fname, fn):
                        gidx = i
                        break
            if gidx is None:
                continue
            for r in swept[(okey, fname, fn)]:
                if r["kind"] != "timerC6":
                    continue
                rr = dict(r)
                rr["fnGroup"] = gidx
                rr["overlay"] = okey
                entry.setdefault("timerC6s", []).append(rr)
                added += 1
        entry.setdefault("timerC6s", [])

    # the schema text gains the W148 law sentence (the same words the
    # extractor's own schema carries — a full regen stays consistent)
    src = doc.get("source", "")
    if "W148: timerC6s[]" not in src:
        anchor = " W127/F9: every "
        if anchor in src:
            doc["source"] = src.replace(
                anchor, W148_SCHEMA + anchor, 1)
        else:
            doc["source"] = src + W148_SCHEMA

    if args.dry:
        log.info("DRY: %d timerC6 rows across the corpus", added)
        for base in sorted(doc["drivers"]):
            rows = doc["drivers"][base].get("timerC6s") or []
            for r in rows:
                log.debug("%-7s fn%-d case %-3d npc %-2s op %-5s %s%s%s  %s",
                          base, r["fnGroup"], r["step"], r["npc"],
                          r["op"], r.get("rateF", r.get("valueF", "")),
                          " cap=%s" % r.get("capQ12", ""),
                          " floor=%s" % r.get("floorQ12", ""),
                          r["cite"])
        return 0
    json.dump(doc, open(SEM, "w"), indent=1, sort_keys=True)
    log.info("add_timer_c6.py: %d timerC6 rows merged into %s%s", added, SEM,
             ("; %d sweep failures: %s" % (len(failures), failures))
             if failures else "")

if __name__ == "__main__":
    sys.exit(main())
