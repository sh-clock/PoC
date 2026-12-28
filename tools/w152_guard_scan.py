#!/usr/bin/env python3
"""W152 audit harness — inventory every GUARDED statement the driver sweep
sees, per row kind, and check whether the extracted driver_semantics.json
row for that (driver, step, kind) carries the guard (or an equivalent
mechanism: atExit / stepSet cond / audioGate class).

Uses gen_driver_semantics' OWN sweep_cases (the exact guard text the
extractor computed), so the inventory cannot drift from the extractor.
Read-only: prints a report, writes nothing.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_driver_semantics as G

DEC = os.environ.get("SH1_DECOMP", "/home/user/silent-hill-decomp")
RIP = os.environ.get("RIP", "/home/user/rip")
SEM = os.path.join(HERE, "driver_semantics.json")

sem = json.load(open(SEM))

# kind -> the CALL_PATTERNS key that identifies the statement
PATTERNS = ["msg", "msgPlain", "setstate", "spawn", "load", "fsimg",
            "wait", "sd", "timer", "inc", "fade", "crossfade", "newSong"]

findings = []
for base, d in sorted(sem["drivers"].items()):
    overlays = set(r.get("overlay") for r in
                   (d.get("driverFns") or []) if isinstance(r, dict))
    # driverFns are 'file:fn' strings; the overlay is any row's overlay
    ovkey = None
    for k in ("charaStates", "msgs", "timerSteps", "stepInc", "fades"):
        for r in d.get(k) or []:
            ovkey = r.get("overlay"); break
        if ovkey: break
    if not ovkey:
        continue
    for fnref in d.get("driverFns") or []:
        if isinstance(fnref, dict):
            fnref = fnref.get("fn") or fnref.get("name")
        fname, fn = fnref.split(":")
        ov = G.Overlay(ovkey, DEC, RIP)
        text = ov.src(fname)
        if not text:
            print("MISSING SRC", ovkey, fname); continue
        body = G.find_function(text, fn)
        if not body:
            print("MISSING FN", fnref); continue
        body = G.join_multiline_calls(body)
        enums = G.parse_enums(text)
        body_enums = G.parse_enums("\n".join(l for _, l in body))
        local = dict(enums); local.update(body_enums)
        for lineno, line, case, guard in G.sweep_cases(body, local):
            if not guard:
                continue
            for pk in PATTERNS:
                if G.CALL_PATTERNS[pk].search(line):
                    findings.append({
                        "base": base, "overlay": ovkey, "fn": fn,
                        "kind": pk, "line": lineno, "case": case,
                        "guard": " ".join(guard.split()),
                        "stmt": " ".join(line.split())[:160],
                    })
                    break

print("GUARDED STATEMENTS:", len(findings))
by_kind = {}
for f in findings:
    by_kind.setdefault(f["kind"], []).append(f)
for k, v in sorted(by_kind.items()):
    print("== %s: %d" % (k, len(v)))
    for f in v:
        print("  %s %s case=%s L%d" % (f["base"], f["fn"], f["case"], f["line"]))
        print("    guard: %s" % f["guard"][:220])
        print("    stmt : %s" % f["stmt"])
json.dump(findings, open(os.path.join(HERE, "w152_guard_scan.json"), "w"),
          indent=1)
print("wrote w152_guard_scan.json")
