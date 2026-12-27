#!/usr/bin/env python3
"""sfx_driver_rows_test.py — W157: THE DRIVER SFX PLAY/STOP ROWS GATE.

THE BUG (AMUSE2/AMUSE2B chunk audit, map6_s04_2.c func_800E3EF4): the
driver-semantics extractor's sfx pattern matched ONLY SD_Call(...) sites
(gen_driver_semantics.py CALL_PATTERNS["sd"]), so every
Sfx_WithFlagsPlay / Sd_SfxStop call inside the 44 cutscene driver
functions was DROPPED — AMUSE2's Flauros screech rows (1635@22, 1636@25,
1634@31, 1633@35), their Sd_SfxStop stops (@31), and AMUSE2B's closing
Sd_SfxStop(1636)@63 never fired in any player.

THE LAW (silent-hill-decomp, read live):
  Sd_SfxStop(id)            sound/sd_call.c:658-660 -> Sd_SfxStopStep
                            (:663-678 SdVoKeyOff).
  Sfx_WithFlagsPlay(id, NULL, Q8_CLAMPED(1.0f), Mono|NoDistAtten)
                            sound/sfx.c:151-202: Mono -> balance Q7(0)
                            (:168-175); NoDistAtten -> adjVol = vol
                            (:184-191); vol 255 -> Sd_SfxPlay(id, 0,
                            ~255-as-u8 = 0) (:202). CHARA_FORCE_FREE_ALL
                            = 0xFF (chara/chara.h:18) is the same vol.

CHECKS:
  A. The JSON rows: AMUSE2/AMUSE2B carry the exact form rows; corpus
     counts (33 stop rows = 30 unique cites + ENDBA/ENDBB segment
     twins, 12 withFlagsMonoNoDist rows; W197: 31 -> 33 at the Dec-26
     #882/#884 UFO-rows merge 71ca1af5 — the count snapshot updated
     to the live census C1/C2 keep authoritative); no form row is
     atExit.
  B. Every form row's cite resolves to a LIVE decomp line holding the
     call + enum token, and its sfxId equals sfx_ids.h's enum value.
  C. The LIVE census: every Sd_SfxStop / NULL-Mono-NoDist
     Sfx_WithFlagsPlay site inside the 44 driver fns (re-derived from
     driverFns[]) is cited by exactly the JSON form rows (unique-cite
     sets equal) — nothing dropped, nothing invented. The positional
     WithFlagsPlay sites stay uncaptured by design (no position source
     in the rows) and are counted here as the honest remainder.
  D. The compiled tab: Sh1SemCSfx carries form; every driver's tab
     slice equals its JSON rows (deduped by the generator's key).
  E. The C walk: both loaders carry form, sem_sfx_dispatch routes the
     three forms to sd_call / sfx_stop / sfx_play(id,0,0), and both
     firing sites (step-entry + default clause) use it.

Env: POC_REPO (default: this file's repo root), SH1_DECOMP (default:
<root>/../decomp, else <root>/../silent-hill-decomp; the decomp-live
checks B/C skip with a notice when absent).
"""
import glob
import json
import os
import re
import sys

ROOT = os.environ.get(
    "POC_REPO",
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
DEC = None
for cand in (os.environ.get("SH1_DECOMP", ""),
             os.path.join(os.path.dirname(ROOT), "decomp"),
             os.path.join(os.path.dirname(ROOT), "silent-hill-decomp")):
    if cand and os.path.isdir(os.path.join(cand, "src", "maps")):
        DEC = cand
        break

FAILS = []


def check(label, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + label + ((" — " + detail) if detail
                                                  and not ok else ""))
    if not ok:
        FAILS.append(label)


def form_triples(rows):
    return [(r["step"], r.get("form", "sd"), r["sfxId"]) for r in rows]


def main():
    sem = json.load(open(os.path.join(ROOT, "tools",
                                      "driver_semantics.json")))
    drivers = sem["drivers"]

    # --- A: the AMUSE2/AMUSE2B rows, exact -------------------------------
    exp2 = [(22, "withFlagsMonoNoDist", 1635), (25, "withFlagsMonoNoDist",
                                                  1636),
            (31, "stop", 1636), (31, "stop", 1635),
            (31, "withFlagsMonoNoDist", 1634),
            (35, "withFlagsMonoNoDist", 1633),
            (42, "sd", 19), (-1, "sd", 19)]
    got2 = form_triples(drivers["AMUSE2"]["sfxCalls"])
    check("A1 AMUSE2 sfx rows exact (plays@22/25/31/35, stops@31, "
          "SD19@42/default)", got2 == exp2, str(got2))
    exp2b = [(63, "stop", 1636), (-1, "sd", 19)]
    got2b = form_triples(drivers["AMUSE2B"]["sfxCalls"])
    check("A2 AMUSE2B sfx rows exact (Sd_SfxStop(1636)@63 + default "
          "SD19)", got2b == exp2b, str(got2b))

    all_form = []
    for name, drv in drivers.items():
        for r in drv["sfxCalls"]:
            if "form" in r:
                all_form.append((name, r))
    nstop = sum(1 for _, r in all_form if r["form"] == "stop")
    nmono = sum(1 for _, r in all_form if r["form"] == "withFlagsMonoNoDist")
    check("A3 corpus form counts (33 stop rows / 12 mono rows — the "
          "live census C1/C2 stays authoritative)",
          (nstop, nmono) == (33, 12), "%d/%d" % (nstop, nmono))
    check("A4 no form row carries atExit",
          all("atExit" not in r for _, r in all_form))

    # --- B/C: live decomp verification -----------------------------------
    if DEC:
        enum_p = os.path.join(DEC, "include", "bodyprog", "sound",
                              "sfx_ids.h")
        enum_txt = open(enum_p).read()
        bad = []
        for name, r in all_form:
            m = re.match(r"(.+):(\d+) \(", r["cite"])
            lines = open(os.path.join(DEC, m.group(1))).read().splitlines()
            line = lines[int(m.group(2)) - 1]
            call = ("Sd_SfxStop" if r["form"] == "stop"
                    else "Sfx_WithFlagsPlay")
            if call not in line or r.get("sfxEnum", "") not in line:
                bad.append((name, r["cite"], line.strip()))
            elif r.get("sfxEnum"):
                em = re.search(r"\b%s\s*=\s*(\d+)" % re.escape(r["sfxEnum"]),
                               enum_txt)
                if not em or int(em.group(1)) != r["sfxId"]:
                    bad.append((name, r["cite"], "enum value mismatch"))
        check("B every form row's cite holds the live decomp call + "
              "sfx_ids.h value", not bad, str(bad[:3]))

        # the live census inside the 44 driver fns
        pairs = {}
        for name, drv in drivers.items():
            for f in drv["driverFns"]:
                base, fn = f.split(":")
                pairs.setdefault((base, fn), set()).add(name)
        pathmap = {}
        for p in glob.glob(os.path.join(DEC, "src", "maps", "**", "*.c"),
                           recursive=True):
            pathmap.setdefault(os.path.basename(p), []).append(p)

        def body(path, fn):
            lines = open(path, errors="replace").read().splitlines()
            start = None
            for i, l in enumerate(lines):
                if re.search(r"\b" + re.escape(fn) + r"\s*\(", l) \
                        and not l.strip().startswith("//") \
                        and (not l[0].isspace() or "void " + fn in l
                             or "bool " + fn in l):
                    start = i
                    break
            if start is None:
                return []
            depth = 0
            begun = False
            out = []
            for i in range(start, len(lines)):
                out.append((i + 1, lines[i]))
                depth += lines[i].count("{") - lines[i].count("}")
                if "{" in lines[i]:
                    begun = True
                if begun and depth <= 0:
                    break
            return out

        mono_re = re.compile(
            r"Sfx_WithFlagsPlay\(\s*([A-Za-z_]\w*)\s*,\s*NULL\s*,\s*"
            r"(?:Q8_CLAMPED\(1\.0f\)|0xFF|CHARA_FORCE_FREE_ALL)\s*,\s*"
            r"SfxFlag_Mono\s*\|\s*SfxFlag_NoDistAtten\s*\)")
        census_stop, census_mono, census_pos = set(), set(), 0
        for (base, fn) in pairs:
            for path in pathmap.get(base, []):
                rel = os.path.relpath(path, DEC)
                for ln, l in body(path, fn):
                    if re.search(r"\bSd_SfxStop\s*\(", l):
                        census_stop.add("%s:%d" % (rel, ln))
                    elif mono_re.search(l):
                        census_mono.add("%s:%d" % (rel, ln))
                    elif re.search(r"\bSfx_WithFlagsPlay\s*\(", l):
                        census_pos += 1
        json_stop = set()
        json_mono = set()
        for _, r in all_form:
            cite = r["cite"].split(" (")[0]
            (json_stop if r["form"] == "stop" else json_mono).add(cite)
        check("C1 unique stop cites == the live Sd_SfxStop census",
              json_stop == census_stop,
              "json-only=%s census-only=%s" % (sorted(json_stop -
                                                     census_stop)[:3],
                                              sorted(census_stop -
                                                     json_stop)[:3]))
        check("C2 unique mono cites == the live NULL/Mono/NoDist census",
              json_mono == census_mono,
              "json-only=%s census-only=%s" % (sorted(json_mono -
                                                     census_mono)[:3],
                                              sorted(census_mono -
                                                     json_mono)[:3]))
        print("INFO positional WithFlagsPlay sites in driver fns left "
              "uncaptured (no position source in the rows): %d" % census_pos)
    else:
        print("SKIP B/C decomp-live checks (no decomp checkout found)")

    # --- D: the compiled tab ---------------------------------------------
    tab = open(os.path.join(ROOT, "src", "sh1_dms_dr_tab.h")).read()
    check("D0 Sh1SemCSfx carries the form field (+ W159-F2 timer guard)",
          "int32_t sfxId; int8_t form; int32_t timerGuardQ12; "
          "int8_t timerGuardOp; } Sh1SemCSfx;" in tab)
    arr_m = re.search(r"k_semCSfx\[\] = \{(.*?)\n\};", tab, re.S)
    tab_rows = []
    if arr_m:
        # W159-F2: the row carries two trailing timer-guard fields (Q12,
        # op); the form comparison below reads the first four only
        for rm in re.finditer(r"\{\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),"
                              r"\s*(-?\d+)(?:,\s*-?\d+,\s*-?\d+)?\s*\}",
                              arr_m.group(1)):
            tab_rows.append(tuple(int(x) for x in rm.groups()))
    # per-driver slices from k_semCDrivers (the sfx span is positional:
    # name, disp, nG, msgs, nM, states, nS, spawns, nSp, spawns2, nSp2,
    # waits, nW, sfx, nSfx, ...)
    span_re = re.compile(
        r'\{\s*"(\w+)",\s*k_semCDisp \+ \d+, \d+, (?:k_semCMsgs|NULL) \+ '
        r'\d+, \d+, (?:k_semCStates|NULL) \+ \d+, \d+, (?:k_semCSpawns|NULL)'
        r' \+ \d+, \d+, (?:k_semCSpawns2|NULL) \+ \d+, \d+, '
        r'(?:k_semCWaits|NULL) \+ \d+, \d+, k_semCSfx \+ (\d+), (\d+),')
    spans = {m.group(1): (int(m.group(2)), int(m.group(3)))
             for m in span_re.finditer(tab)}
    form_code = {None: 0, "stop": 1, "withFlagsMonoNoDist": 2}
    bad = []
    for name, drv in drivers.items():
        if name not in spans:
            # OPEN is the hand-written s_openDriver (sh1_dms.c) — it has
            # no k_semCDrivers entry and its JSON sfxCalls are empty.
            if name == "OPEN" and not drv["sfxCalls"]:
                continue
            bad.append((name, "no tab span"))
            continue
        off, n = spans[name]
        seen = {}
        for r in drv["sfxCalls"]:
            key = (r["fnGroup"], r["step"], r["sfxId"], r.get("form"))
            seen[key] = (r["step"], r["fnGroup"], r["sfxId"],
                         form_code[r.get("form")])
        want = sorted(seen.values())
        got = sorted(tab_rows[off:off + n])
        if got != want:
            bad.append((name, want, got))
    check("D1 every driver's tab sfx slice == its JSON rows (form codes)",
          not bad, str(bad[:2]))

    # --- E: the C walk ----------------------------------------------------
    dms = open(os.path.join(ROOT, "src", "sh1_dms.c")).read()
    check("E1 Sh1DmsSemSfx carries form (+ W159-F2 timer guard, pend)",
          "int sfxId; int form;" in dms
          and "int tgQ12; int tgOp; int pend; } Sh1DmsSemSfx;" in dms)
    check("E2 sem_sfx_dispatch routes all three forms",
          "static void sem_sfx_dispatch(int form, int sfxId)" in dms
          and "sh1_audio_sfx_stop(sfxId)" in dms
          and "sh1_audio_sfx_play(sfxId, 0, 0)" in dms
          and "sh1_audio_sd_call(sfxId)" in dms)
    check("E3 all firing sites dispatch through sem_sfx_dispatch "
          "(step-entry + W159-F2 timer gate + default clause)",
          dms.count("sem_sfx_dispatch(s->form, s->sfxId);") == 3,
          str(dms.count("sem_sfx_dispatch(s->form, s->sfxId);")))
    check("E4 both loaders carry form (JSON strcmp + compiled copy)",
          '"stop"' in dms and '"withFlagsMonoNoDist"' in dms
          and "s->form = d->sfx[i].form;" in dms)
    gen_h = open(os.path.join(ROOT, "tools",
                              "gen_cutscene_drivers.py")).read()
    check("E5 the generator emits the form field from the closed set",
          "SFX_FORMS" in gen_h and "_sfx_form(r)" in gen_h)
    ext = open(os.path.join(ROOT, "tools",
                            "gen_driver_semantics.py")).read()
    check("E6 the extractor carries the stop/mono patterns",
          '"sfxStop"' in ext and '"sfxFlagsMono"' in ext)

    print("---")
    if FAILS:
        print("%d FAIL: %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
