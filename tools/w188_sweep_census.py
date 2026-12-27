#!/usr/bin/env python3
"""w188_sweep_census.py — W188: THE ALL-CUTSCENE SWEEP CENSUS PARSER.

THE MANDATE (the owner's top order — the sequential ALL-CUTSCENE SWEEP):
every cutscene of the 44-DMS corpus walked through the PoC's own headless
walk (the voiceline-coverage harness's build + walk, FOGPOC_VERBOSE=1 +
FOGPOC_STEPTRACE=1 + FOGPOC_CUTTRACE=1), then THIS tool re-reads the
per-cutscene logs + the PoC's own truth tables and emits the per-cutscene
defect census over the owner's eight axes:

  (a) VOICELINES  fired vs required (the message-gated audioCmds + every
                   DMS-bearing SD_Call XA site)      — coverage.json
  (b) ANIMATIONS  the per-target SetState sequence vs driver_semantics'
                   charaStates rows + the no-controller-map rows (the
                   RC-5 default-anim signal)          — logs + semantics
  (c) PACING      the walk's tick count vs tools/driver_cadence.json
                   (the engine's own measured ticks; flag [0.75,1.25]x)
  (d) CAMERA      the scripted-camera rows (Event_CameraPositionSet/
                   LookAtSet) + the DMS-feed markers vs camSets
  (e) SFX         the SD_Call/Sfx_WithFlagsPlay/Sd_SfxStop rows vs
                   sfxCalls + the Npc_SfxPlay anim-SFX family
  (f) BGM         the crossfade + sticky song-change rows
  (g) FADES + the chara spawn/despawn/visibility rows
  (h) EFFECTS     fire/blood/lens-flare/env/light/rumble/vib/lightning

USAGE
  tools/w188_sweep_census.py [--work DIR] [--poc DIR] [--out-md PATH]
                             [--out-json PATH]
  defaults: --work $WORK or /home/z/my-project/sweep188
            --poc   this repo
  Reads  $WORK/coverage.json + $WORK/logs/<NAME>.log (the harness run)
  Writes the JSON census (--out-json) + the human table (--out-md).

THE LAW (zero-truth): every number comes from a run this tool parses; a
cutscene that cannot boot is its own defect class (WALK_ERROR); families
whose engine rows are guarded-off in the headless walk (the DMS-load
guard-branch law) are counted as guarded-off, never as defects; the
ending-family pacing gap (no 1:1 engine cadence key for LAST12/LAST3/
LAST5/ENDAA/ENDAB/ENDBA/ENDBB — the emulator's FIN_good runs collapse to
1 tick) is reported as PACING_NO_ENGINE_KEY, an honest census gap.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------ regexes ----
# the walk's own trace formats (src/sh1_dms.c + sh1_anm.c + sh1_audio.c):
STEP_RE = re.compile(r"\[steptrace\] step=(-?\d+) fn=(\d+) timer=([0-9.]+)")
# the default-clause / END-restore stack fires under the "the END:" /
# "the DEFAULT clause:" print forms (no "step N:" prefix) — e.g.
# SIP.log:1006 "[cutscene] the DEFAULT clause: SD_Call(19)", :1015
# "the END: Event_ScreenFadeCmd(...) — the border retract", NURSE1.log:551
SFXEND_RE = re.compile(
    r"the (?:END|DEFAULT clause): (SD_Call|Sd_SfxStop|Sfx_WithFlagsPlay)"
    r"\((\d+)\)")
FADEEND_RE = re.compile(r"the END: Event_ScreenFadeCmd\(")
CLEAREND_RE = re.compile(
    r"the END: Chara_ModelCharaIdClear\(&NPC_CHARA\((\d+)\)\)")
LIGHTEND_RE = re.compile(
    r"the END: g_SysWork\.lightIntensity = ([0-9.-]+)")
END_RE = re.compile(r"the DEFAULT clause — the cutscene END")
FIRED_RE = re.compile(r"dialogue XA fires: sfxId (\d+)")
DATAONLY_RE = re.compile(r"dialogue XA sfxId (\d+): no payload staged")
SETSTATE_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (\S+)(?: \([^)]*\))? SetState (\d+)")
SETSTATE_CHARA_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (\S+) SetState (\d+) "
    r"\(Chara_AnimStateSet, chara_util\.c:58-66 — "
    r"(?:the slot chara is (\S+?);"
    r"|the slot has no attributed chara)")
NOMAP_RE = re.compile(r"NO controller map row")
MSGSTART_RE = re.compile(r"msg (\d+) starts at step (\d+)")
SFXROW_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (SD_Call|Sfx_WithFlagsPlay|Sd_SfxStop)"
    r"\((\d+)")
SFXPOS_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Sfx_WithFlagsPlay\((\d+), "
    r"Q12_VECTOR3")
NPCSFX_RE = re.compile(
    r"\[anm-sfx\] t(\d+) (\S+) Npc_SfxPlay: Sfx_Unk(\d+) at kf (\d+) "
    r"\(control (\d+), status (\d+), vol Q8 (\d+), flags (\d+)\)")
BGM_RE = re.compile(
    r"\[cutscene\] step (-?\d+): (Bgm_NewSongPlay|Bgm_CrossfadeToTrack)"
    r"\(([^)]*)\) — the BGM row fires")
SONGCHG_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Bgm_SongChange\(([^)]*)\)")
FADE_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): fade fire cmd=(\d+) out=(\d+) type=(\d+)"
    r" tsQ12=(-?\d+)")
CAMPOS_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Event_CameraPositionSet")
CAMLOOK_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Event_CameraLookAtSet")
CAMSHIFT_RE = re.compile(r"\[cutscene\] step (-?\d+): the camera SHIFT")
DMSLOAD_RE = re.compile(
    r"Fs_QueueStartRead\(FILE_ANIM_(\w+)_DMS\)(?! — the guard branch)")
DMSLOAD_GUARDED_RE = re.compile(
    r"Fs_QueueStartRead\(FILE_ANIM_(\w+)_DMS\) "
    r"— the guard branch not taken")
SPAWN2_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_800E9444\((\w+), &NPC_CHARA\((\d+)\)"
    r"\) — the slot spawn")
SPAWN_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Chara_Spawn (\w+)")
MODELLOAD_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_800E9260\((\w+), (\d+)\)")
DESPPAWN2_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_800E9490\(&NPC_CHARA\((\d+)\)\) — "
    r"the slot despawn")
CLEAR_RE = re.compile(
    r"\[cutscene\] step (-?\d+): Chara_ModelCharaIdClear\(&NPC_CHARA\((\d+)"
    r"\)\)")
TRANSP_RE = re.compile(
    r"\[cutscene\] step (-?\d+): WorldGfx_CharaModel(TransparentSet|"
    r"MaterialSet)\((\w+)")
FIRELIT_RE = re.compile(r"\[cutscene\] step (-?\d+): the fire lit")
FIREKILL_RE = re.compile(r"\[cutscene\] step (-?\d+): the fire killed")
BLOODSPL_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_8005F6B0\((\w+)")
BLOODPOOL_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_800625F4\(Q12")
BLOODCLR_RE = re.compile(
    r"\[cutscene\] step (-?\d+): func_8005E70C\(\) — the (\S+) blood clear")
LENS_RE = re.compile(
    r"\[cutscene\] step (-?\d+): LensFlare_LensFlare(Disable|Enable)")
ENVP_RE = re.compile(
    r"\[cutscene\] step (-?\d+): WorldEnv_PresetsSet\((\d+), (\d+)\)")
LIGHTINT_RE = re.compile(
    r"\[cutscene\] step (-?\d+): g_SysWork.lightIntensity = "
    r"([0-9.-]+) \(Q12 (-?\d+)\)")
RUMBLE_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): the rumble row fires \(window (-?\d+)"
    r"\.\.(-?\d+)\)")
VIB_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): the vibPlay row fires")
LNHOOK_RE = re.compile(r"the lightning hook \(act (\d+), arg (\d+)\)")
ANIMCLOCK_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): the anim clock writes ([0-9.]+)")
TIMERC6_RE = re.compile(
    r"\[cuttrace\] step (-?\d+): timer_C6 npc(\d+) = ([0-9.-]+)")
SKIPC_RE = re.compile(r"glbs_chara/(\S+)\.glb\) — skipped")

# the cadence key map (the ending family — the emulator FIN_* runs)
CADENCE = {
    "LAST4": "FIN_last4",      # func_800E3B6C wraps func_800E62CC 1:1
    "ENDC": "FIN_endc",        # func_800E3E84 wraps func_800E8D20 1:1
}
NO_CADENCE = ("LAST12", "LAST3", "LAST5", "ENDAA", "ENDAB", "ENDBA",
              "ENDBB")     # no 1:1 engine key (FIN_good collapses; the
                          # FIN chains mix several DMS in one boot)

# ------------------------------------------------------------- helpers ----
def rows_at(drv, fam, fn_groups, overlay=None):
    """the semantics rows of a family, filtered to the fn groups the walk
    covered AND the overlay the walk booted (the same DMS can boot from
    two overlays — NURSE1 rides MAP7_S01 and MAP7_S02 with its own driver
    fn each; the walk runs ONE authored room, so the other overlay's rows
    are a comparison artifact, never a defect)."""
    rows = drv.get(fam) or []
    out = []
    for r in rows:
        if r.get("fnGroup", 0) not in fn_groups:
            continue
        ov = r.get("overlay")
        if overlay and ov and ov != overlay:
            continue
        out.append(r)
    return out


# --------------------------------------------------------------- main ----
NPC_SFX_SITES = []    # tools/npc_anim_sfx.json sites (loaded in main)


def frozen_gates(err_text):
    """the stuck-gate census: steps re-entered >=100 ticks with the
    timer FROZEN at its modal value (>=90% of the entries, and the last
    entry the same) — the engine's msg-gated holds ADVANCE their own
    page timers while the DMS timer legitimately parks (the clamp-up/
    no-advance bools, Event_CutsceneTimerAdvance.h:17-43); a frozen
    timer with a HUGE tick count that the walk never leaves under its
    own gate is the stuck-gate signature (AQSH1 step 36 @122.00 x664,
    UFO5 step 11 @30.00 x468, AMUSE2 step 4 @0.00 x313)."""
    import collections
    by = collections.defaultdict(list)
    for st_, _fn, t in STEP_RE.findall(err_text):
        by[st_].append(float(t))
    out = []
    for st_, ts in by.items():
        if len(ts) >= 100:
            modal = collections.Counter(ts).most_common(1)[0]
            if modal[1] >= len(ts) * 0.9 and modal[0] == ts[-1]:
                out.append({"step": int(st_), "ticks": len(ts),
                            "timer": modal[0]})
    return sorted(out, key=lambda r: -r["ticks"])


def parse_log(text):
    out = {
        "nTicks": len(STEP_RE.findall(text)),
        "gates": frozen_gates(text),
        "ended": bool(END_RE.search(text)),
        "voicelinesFired": [int(m) for m in FIRED_RE.findall(text)],
        "dataOnly": [int(m) for m in DATAONLY_RE.findall(text)],
        "setstates": ["%s:%s" % (t, s)
                      for _, t, s in SETSTATE_RE.findall(text)],
        "setstateRows": SETSTATE_RE.findall(text),
        "setstateCharas": SETSTATE_CHARA_RE.findall(text),
        "noMap": len(NOMAP_RE.findall(text)),
        "msgStarts": MSGSTART_RE.findall(text),
        "sfxRows": SFXROW_RE.findall(text),
        "sfxPos": SFXPOS_RE.findall(text),
        "npcSfx": NPCSFX_RE.findall(text),
        "bgm": BGM_RE.findall(text),
        "songChange": SONGCHG_RE.findall(text),
        "fades": FADE_RE.findall(text),
        "camPos": CAMPOS_RE.findall(text),
        "camLook": CAMLOOK_RE.findall(text),
        "camShift": CAMSHIFT_RE.findall(text),
        "dmsLoads": DMSLOAD_RE.findall(text),
        "dmsLoadsGuarded": DMSLOAD_GUARDED_RE.findall(text),
        "spawn2": SPAWN2_RE.findall(text),
        "spawn": SPAWN_RE.findall(text),
        "modelLoad": MODELLOAD_RE.findall(text),
        "despawn2": DESPPAWN2_RE.findall(text),
        "clears": CLEAR_RE.findall(text),
        "transparent": TRANSP_RE.findall(text),
        "fireLit": FIRELIT_RE.findall(text),
        "fireKill": FIREKILL_RE.findall(text),
        "bloodSplash": BLOODSPL_RE.findall(text),
        "bloodPool": BLOODPOOL_RE.findall(text),
        "bloodClear": BLOODCLR_RE.findall(text),
        "lens": LENS_RE.findall(text),
        "envPair": ENVP_RE.findall(text),
        "lightInt": LIGHTINT_RE.findall(text),
        "rumble": RUMBLE_RE.findall(text),
        "vib": VIB_RE.findall(text),
        "lnHooks": LNHOOK_RE.findall(text),
        "animClock": ANIMCLOCK_RE.findall(text),
        "timerC6": TIMERC6_RE.findall(text),
        "skippedChara": sorted(set(SKIPC_RE.findall(text))),
        "sfxEnd": SFXEND_RE.findall(text),
        "fadeEnd": len(FADEEND_RE.findall(text)),
        "clearEnd": len(CLEAREND_RE.findall(text)),
        "lightEnd": len(LIGHTEND_RE.findall(text)),
    }
    return out


def engine_ticks(name, cad, fn_groups):
    """the engine cadence ticks for a corpus cutscene walk that covered
    fn_groups (0..maxFn): NAME.i keys summed; the ending family via the
    FIN_* 1:1 map; the no-key class returns (None, reason)."""
    if name in NO_CADENCE:
        return None, ("no 1:1 engine cadence key (the FIN_good-family "
                      "runs collapse; the FIN chains mix several DMS)")
    key = CADENCE.get(name, name)
    if key in cad:
        return int(cad[key]["ticks"]), "key %s" % key
    # the multi-fn-group drivers: sum the walked groups
    tot, ks = 0, []
    for i in sorted(fn_groups):
        k = "%s.%d" % (name, i)
        if k in cad:
            tot += int(cad[k]["ticks"])
            ks.append(k)
    if tot:
        return tot, "+".join(ks)
    return None, "no cadence key"


def census_cutscene(name, cov_row, log_text, sem, cad, animstatus):
    """one cutscene's census record over the eight axes."""
    # main() passes sem["drivers"] (the drivers dict itself) — index it
    # by name directly; the old (sem.get("drivers") or {}).get(name)
    # double-nesting always returned {} (every family compared against
    # an EMPTY expected set — the SETSTATE_EXTRA-everywhere artifact)
    drv = sem.get(name) or {}
    L = parse_log(log_text) if log_text is not None else None
    rec = {"name": name}
    rec["room"] = cov_row.get("room")
    defects = []
    if L is None:
        rec["error"] = cov_row.get("error", "no log")
        defects.append({"axis": "ALL", "class": "WALK_ERROR",
                        "count": 1,
                        "detail": rec["error"]})
        rec["defects"] = defects
        return rec
    # the fn groups the walk covered (the steptrace fn= field)
    fn_groups = set()
    for _, f, _t in STEP_RE.findall(log_text):
        fn_groups.add(int(f))
    if not fn_groups:
        fn_groups = {0}
    ov = cov_row.get("overlay")      # the authored room's overlay — the
                                     # one driver fn the walk actually ran

    # (a) VOICELINES ------------------------------------------------
    exp_vo = cov_row.get("expected") or []
    fired_vo = cov_row.get("fired") or []
    rec["voicelines"] = {
        "expected": len(exp_vo), "fired": len(fired_vo),
        "missing": cov_row.get("missing") or [],
        "extra": cov_row.get("extra") or [],
        "dataOnly": cov_row.get("dataOnly") or [],
    }
    if cov_row.get("missing"):
        defects.append({"axis": "VOICELINES", "class": "MISSING",
                        "count": len(cov_row["missing"]),
                        "detail": "ids %s" % cov_row["missing"]})
    if cov_row.get("extra"):
        defects.append({"axis": "VOICELINES", "class": "EXTRA",
                        "count": len(cov_row["extra"]),
                        "detail": "ids %s" % cov_row["extra"]})
    if cov_row.get("dataOnly"):
        defects.append({"axis": "VOICELINES", "class": "DATA_ONLY",
                        "count": len(cov_row["dataOnly"]),
                        "detail": "ids %s" % cov_row["dataOnly"]})
    if not cov_row.get("ended"):
        defects.append({"axis": "ALL", "class": "NOT_ENDED", "count": 1,
                        "detail": "the walk never reached the DEFAULT-"
                                  "clause END"})
    if cov_row.get("skippedChara"):
        defects.append({"axis": "VOICELINES", "class": "CHARA_GLB_SKIP",
                        "count": len(cov_row["skippedChara"]),
                        "detail": "%s" % cov_row["skippedChara"]})

    # (b) ANIMATIONS --------------------------------------------------
    cs_rows = rows_at(drv, "charaStates", fn_groups, ov)
    fired_pairs = ["%s:%s" % (t, s) for _, t, s in L["setstateRows"]]
    exp_pairs = ["%s:%s" % (r.get("target"), r.get("state"))
                 for r in cs_rows]
    from collections import Counter
    have = Counter(fired_pairs)
    want = Counter(exp_pairs)
    miss_pair = list((want - have).elements())
    extra_pair = list((have - want).elements())
    rec["animations"] = {
        "charaStateRows": len(cs_rows),
        "setstateFires": len(fired_pairs),
        "matchedRows": len(cs_rows) - len(miss_pair),
        "missingPairs": miss_pair,
        "extraPairs": extra_pair,
        "noMapRows": L["noMap"],
        "animStatusRows": len((animstatus.get(name) or {}).get("rows")
                              or []),
        "perTargetFired": {t: [s for tg, s in
                                ((a, b) for _, a, b in L["setstateRows"])
                                if tg == t]
                            for t in sorted(set(
                                a for _, a, _ in L["setstateRows"]))},
        "awaitAnimRows": len(rows_at(drv, "awaitAnims", fn_groups, ov)),
    }
    if miss_pair:
        defects.append({"axis": "ANIMATIONS", "class": "SETSTATE_MISSING",
                        "count": len(miss_pair),
                        "detail": "pairs %s" % miss_pair[:12]})
    if L["noMap"]:
        defects.append({"axis": "ANIMATIONS", "class": "NO_CONTROLLER_MAP",
                        "count": L["noMap"],
                        "detail": "SetState fires with NO controller map "
                                  "row — the RC-5 default-anim class"})
    if extra_pair:
        defects.append({"axis": "ANIMATIONS", "class": "SETSTATE_EXTRA",
                        "count": len(extra_pair),
                        "detail": "pairs %s" % extra_pair[:12]})

    # (c) PACING --------------------------------------------------------
    n_ticks = cov_row.get("nTicks") or L["nTicks"]
    eng, why = engine_ticks(name, cad, fn_groups)
    ratio = (round(n_ticks / eng, 3) if eng else None)
    rec["pacing"] = {
        "walkTicks": n_ticks, "engineTicks": eng, "engineKey": why,
        "ratio": ratio, "fnGroupsWalked": sorted(fn_groups),
    }
    if eng:
        if ratio < 0.75 or ratio > 1.25:
            defects.append({"axis": "PACING", "class": "OUT_OF_BAND",
                            "count": 1,
                            "detail": "walk %d vs engine %d = %.3fx "
                                      "(key %s)" % (n_ticks, eng, ratio,
                                                    why)})
    else:
        defects.append({"axis": "PACING", "class": "NO_ENGINE_KEY",
                        "count": 1,
                        "detail": why + " — walk ticks %d" % n_ticks})

    # (d) CAMERA ---------------------------------------------------------
    cam_rows = rows_at(drv, "camSets", fn_groups, ov)
    # the scripted rows: the generator's kind names camPosSet/camLookSet
    # (kind 0/1, sh1_dms.c:3148) at a REAL step — the step -2 rows are
    # the POST-SWITCH camera feed block (the every-tick block after the
    # switch, e.g. map6_s04_2.c's feed — consumed at LOAD, no per-step
    # fire), counted as the postSwitch class, never as missing
    scripted = [r for r in cam_rows
                if r.get("kind") in ("camPosSet", "camLookSet")
                and (r.get("step") is not None and r.get("step") >= 0)]
    post_switch = [r for r in cam_rows
                   if r.get("kind") in ("camPosSet", "camLookSet")
                   and (r.get("step") is None or r.get("step") < 0)]
    feed = [r for r in cam_rows if r.get("feed")]
    fired_pos = [int(s) for s, in L["camPos"]]
    fired_look = [int(s) for s, in L["camLook"]]
    scr_miss = [r for r in scripted
                if (r.get("kind") == "posSet"
                    and r.get("step") not in fired_pos)
                or (r.get("kind") == "lookSet"
                    and r.get("step") not in fired_look)]
    rec["camera"] = {
        "camSetRows": len(cam_rows),
        "scriptedRows": len(scripted),
        "postSwitchRows": len(post_switch),
        "scriptedFired": len(fired_pos) + len(fired_look),
        "scriptedMissing": [(r.get("kind"), r.get("step"))
                            for r in scr_miss],
        "dmsFeedRows": len(feed),
        "dmsLoadsFired": len(L["dmsLoads"]),
        "dmsLoadsGuardedOff": len(L["dmsLoadsGuarded"]),
        "camShifts": len(rows_at(drv, "camShifts", fn_groups, ov)),
        "camShiftsFired": len(L["camShift"]),
    }
    if scr_miss:
        defects.append({"axis": "CAMERA", "class": "SCRIPTED_CAM_MISSING",
                        "count": len(scr_miss),
                        "detail": ["%s@%s" % (r.get("kind"), r.get("step"))
                                   for r in scr_miss][:8]})
    # (e) SFX ----------------------------------------------------------
    sfx_rows = rows_at(drv, "sfxCalls", fn_groups, ov)
    fired_sfx = Counter("%s:%s" % (fn, i)
                        for _, fn, i in L["sfxRows"])
    # the default-clause END stack fires (the "the END:"/"the DEFAULT
    # clause:" print forms) count as fires of their own fn/id
    fired_sfx.update("%s:%s" % (fn, i) for fn, i in L["sfxEnd"])
    # the semantics rows' own form names (generator: "stop" ->
    # Sd_SfxStop, "withFlagsMonoNoDist" -> Sfx_WithFlagsPlay, else
    # SD_Call — the W157 form law, sh1_dms.c:7089-7092)
    def _form_name(r):
        f = r.get("form")
        return ("Sd_SfxStop" if f == "stop" else
                "Sfx_WithFlagsPlay" if f == "withFlagsMonoNoDist"
                else "SD_Call")
    exp_sfx = Counter("%s:%s" % (_form_name(r), r.get("sfxId"))
                      for r in sfx_rows)
    miss_sfx = list((exp_sfx - fired_sfx).elements())
    rec["sfx"] = {
        "sfxCallRows": len(sfx_rows),
        "sfxRowFires": sum(fired_sfx.values()),
        "missingRows": miss_sfx,
        "sfxPosRows": len(rows_at(drv, "sfxPoses", fn_groups, ov)),
        "sfxPosFires": len(L["sfxPos"]),
        "npcSfxFires": len(L["npcSfx"]),
        "npcSfxIds": sorted(set(int(i) for _, _, i, *_r in L["npcSfx"])),
    }
    if miss_sfx:
        defects.append({"axis": "SFX", "class": "SD_CALL_MISSING",
                        "count": len(miss_sfx),
                        "detail": miss_sfx[:10]})
    # the Npc_SfxPlay family (W187 #943): the sites whose controller
    # controlState the walk actually SetStates should fire while the
    # anim plays (chara_util.c:466-562); the sites table gives the
    # expected universe (tools/npc_anim_sfx.json)
    npc_sites = NPC_SFX_SITES
    # the fired SetState pairs: (the slot's chara NAME, the controlState
    # number) — the NPC controllers' sites key on the chara + its
    # controlState (the second switch over properties.npc.controlState,
    # dahlia.c:354-426), so the slot-chara group (4th) pairs with the
    # state (3rd), NOT the slot tag ("NPC0")
    fired_states = set(
        (c, int(s)) for _st, _tg, s, c in L["setstateCharas"] if c)
    exp_npc = sorted(set(
        "%s@%s" % (s.get("controller"), s.get("control"))
        for s in npc_sites
        if any(c == s.get("controller") and st == s.get("control")
               for c, st in fired_states)))
    got_npc = sorted(set(
        "%s@%s" % (nm, ctl)
        for _t, nm, _sid, _kf, ctl, _st, _v, _fl in L["npcSfx"]))
    rec["sfx"]["npcSfxExpectedSites"] = exp_npc
    rec["sfx"]["npcSfxFiredControls"] = got_npc
    miss_npc = [e for e in exp_npc if e not in got_npc]
    rec["sfx"]["npcSfxMissingSites"] = miss_npc
    if exp_npc and not got_npc:
        defects.append({"axis": "SFX", "class": "NPC_SFX_NONE",
                        "count": len(exp_npc),
                        "detail": "sites %s never fired their "
                                  "Npc_SfxPlay" % exp_npc[:8]})
    elif miss_npc:
        defects.append({"axis": "SFX", "class": "NPC_SFX_SITE_MISSING",
                        "count": len(miss_npc),
                        "detail": "sites %s SetState'd but no "
                                  "Npc_SfxPlay fire" % miss_npc[:8]})

    # (f) BGM -----------------------------------------------------------
    cf_rows = rows_at(drv, "crossfades", fn_groups, ov)
    sc_rows = rows_at(drv, "songChanges", fn_groups, ov)
    ns_rows = rows_at(drv, "newSongs", fn_groups, ov)
    rec["bgm"] = {
        "crossfadeRows": len(cf_rows) + len(ns_rows),
        "crossfadeFires": len(L["bgm"]),
        "songChangeRows": len(sc_rows),
        "songChangeFires": len(L["songChange"]),
    }
    if len(cf_rows) + len(ns_rows) > len(L["bgm"]):
        defects.append({"axis": "BGM", "class": "BGM_ROW_MISSING",
                        "count": len(cf_rows) + len(ns_rows) -
                                 len(L["bgm"]),
                        "detail": "expected %d crossfade/newSong rows, "
                                  "%d fired" % (len(cf_rows) + len(ns_rows),
                                                len(L["bgm"]))})
    if len(sc_rows) > len(L["songChange"]):
        defects.append({"axis": "BGM", "class": "SONGCHANGE_MISSING",
                        "count": len(sc_rows) - len(L["songChange"]),
                        "detail": "expected %d, fired %d" %
                                  (len(sc_rows), len(L["songChange"]))})
    # (g) FADES + spawn/despawn/visibility ------------------------------
    # the wait-form rows never fire (their branch only polls —
    # events_util.c:272-291; the census counts only Start/Auto forms)
    fade_rows = [r for r in rows_at(drv, "fades", fn_groups, ov)
                 if r.get("cmd") != "ScreenFadeCmd_Wait"]
    fired_steps = set(int(f[0]) for f in L["fades"])
    fade_missing = sorted(set(
        r.get("step") for r in fade_rows
        if r.get("step") not in fired_steps))
    rec["fades"] = {
        "rows": len(fade_rows),
        "fires": len(L["fades"]) + L["fadeEnd"],
        "missingSteps": fade_missing,
    }
    if len(L["fades"]) + L["fadeEnd"] < len(fade_rows):
        defects.append({"axis": "FADES", "class": "FADE_MISSING",
                        "count": len(fade_rows) - len(L["fades"]) -
                                 L["fadeEnd"],
                        "detail": "expected %d fade rows, %d fired "
                                  "(missing steps %s)" %
                                  (len(fade_rows),
                                   len(L["fades"]) + L["fadeEnd"],
                                   rec["fades"]["missingSteps"][:10])})
    sp_rows = [r for r in rows_at(drv, "spawns", fn_groups, ov)
               if r.get("kind") == 0]    # the Chara_Spawn first-free-slot
                                          # rows; kind 1/2 = Load/FsImageCalc
    sp2_rows = rows_at(drv, "spawns2", fn_groups, ov)
    cl_rows = rows_at(drv, "charaClears", fn_groups, ov)
    tr_rows = (rows_at(drv, "charaTransparents", fn_groups, ov) +
               rows_at(drv, "charaMaterialSets", fn_groups, ov))
    rec["spawnDespawn"] = {
        "spawnRows": len(sp_rows), "spawnFires": len(L["spawn"]),
        "slotSpawnRows": len([r for r in sp2_rows
                              if r.get("kind") == 1]),
        "slotSpawnFires": len(L["spawn2"]),
        "modelLoadRows": len([r for r in sp2_rows
                              if r.get("kind") == 0]),
        "modelLoadFires": len(L["modelLoad"]),
        "slotDespawnRows": len([r for r in sp2_rows
                                if r.get("kind") == 2]),
        "slotDespawnFires": len(L["despawn2"]),
        "charaClearRows": len(cl_rows),
        "charaClearFires": len(L["clears"]) + L["clearEnd"],
        "visibilityRows": len(tr_rows),
        "visibilityFires": len(L["transparent"]),
    }
    if len(sp_rows) > len(L["spawn"]):
        defects.append({"axis": "SPAWN", "class": "SPAWN_MISSING",
                        "count": len(sp_rows) - len(L["spawn"]),
                        "detail": "expected %d Chara_Spawn rows, %d fired"
                                  % (len(sp_rows), len(L["spawn"]))})
    if len(cl_rows) > len(L["clears"]) + L["clearEnd"]:
        defects.append({"axis": "SPAWN", "class": "CLEAR_MISSING",
                        "count": len(cl_rows) - len(L["clears"]) -
                                 L["clearEnd"],
                        "detail": "expected %d, fired %d" %
                                  (len(cl_rows),
                                   len(L["clears"]) + L["clearEnd"])})
    if len(tr_rows) > len(L["transparent"]):
        defects.append({"axis": "VISIBILITY", "class": "TRANSP_MISSING",
                        "count": len(tr_rows) - len(L["transparent"]),
                        "detail": "expected %d, fired %d" %
                                  (len(tr_rows), len(L["transparent"]))})
    # (h) EFFECTS --------------------------------------------------------
    rec["effects"] = {
        "fireStartRows": len(rows_at(drv, "fireStarts", fn_groups, ov)),
        "fireStartFires": len(L["fireLit"]),
        "fireKillRows": len(rows_at(drv, "fireKills", fn_groups, ov)),
        "fireKillFires": len(L["fireKill"]),
        "bloodSplashRows": len(rows_at(drv, "bloodSplashes", fn_groups, ov)),
        "bloodSplashFires": len(L["bloodSplash"]),
        "bloodPoolRows": len(rows_at(drv, "bloodPools", fn_groups, ov)),
        "bloodPoolFires": len(L["bloodPool"]),
        "bloodClearRows": len(rows_at(drv, "bloodClears", fn_groups, ov)),
        "bloodClearFires": len(L["bloodClear"]),
        "lensFlareRows": len(rows_at(drv, "lensFlares", fn_groups, ov)),
        "lensFlareFires": len(L["lens"]),
        "envPairRows": len(rows_at(drv, "worldEnvPairs", fn_groups, ov)),
        "envPairFires": len(L["envPair"]),
        "lightIntRows": len(rows_at(drv, "lightIntensities", fn_groups, ov)),
        "lightIntFires": len(L["lightInt"]) + L["lightEnd"],
        "rumbleRows": len(rows_at(drv, "rumbles", fn_groups, ov)),
        "rumbleFires": len(L["rumble"]),
        "vibRows": len(rows_at(drv, "vibPlays", fn_groups, ov)),
        "vibFires": len(L["vib"]),
        "lightningHooks": len(L["lnHooks"]),
        "animClockWrites": len(L["animClock"]),
        "timerC6Rows": len(rows_at(drv, "timerC6s", fn_groups, ov)),
        "timerC6Fires": len(L["timerC6"]),
    }
    for axis, rows_k, fire_k, cls in (
            ("FIRE", "fireStartRows", "fireStartFires", "FIRE_MISSING"),
            ("BLOOD", "bloodSplashRows", "bloodSplashFires",
             "BLOOD_SPLASH_MISSING"),
            ("LENS", "lensFlareRows", "lensFlareFires", "LENS_MISSING"),
            ("ENV", "envPairRows", "envPairFires", "ENV_PAIR_MISSING"),
            ("LIGHT", "lightIntRows", "lightIntFires",
             "LIGHT_INT_MISSING"),
            ("RUMBLE", "rumbleRows", "rumbleFires", "RUMBLE_MISSING")):
        if rec["effects"][rows_k] > rec["effects"][fire_k]:
            defects.append({"axis": axis, "class": cls,
                            "count": rec["effects"][rows_k] -
                                     rec["effects"][fire_k],
                            "detail": "expected %d, fired %d" %
                                      (rec["effects"][rows_k],
                                       rec["effects"][fire_k])})
    rec["ended"] = L["ended"]
    rec["gates"] = L["gates"][:8]
    rec["msgStarts"] = [list(m) for m in L["msgStarts"]]
    rec["rc"] = cov_row.get("rc")
    rec["wallS"] = cov_row.get("wallS")
    rec["defects"] = defects
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", default=os.environ.get(
        "WORK", "/home/z/my-project/sweep188"))
    ap.add_argument("--poc", default=os.path.abspath(
        os.path.join(HERE, "..")))
    ap.add_argument("--out-json", default="")
    ap.add_argument("--out-md", default="")
    args = ap.parse_args()

    covp = os.path.join(args.work, "coverage.json")
    cov = json.load(open(covp))
    sem = json.load(open(os.path.join(args.poc, "tools",
                                     "driver_semantics.json")))
    cad = json.load(open(os.path.join(args.poc, "tools",
                                      "driver_cadence.json")))
    animstatus = json.load(open(os.path.join(args.poc, "tools",
                                             "cutscene_anim_status.json")))
    global NPC_SFX_SITES
    NPC_SFX_SITES = json.load(open(os.path.join(
        args.poc, "tools", "npc_anim_sfx.json"))).get("sites") or []

    out = {"cutscenes": [], "summary": {}}
    nerr = 0
    for row in cov.get("corpus", []):
        name = row.get("name")
        logp = os.path.join(args.work, "logs", "%s.log" % name)
        text = None
        if os.path.isfile(logp):
            text = open(logp, errors="replace").read()
        rec = census_cutscene(name, row, text, sem["drivers"], cad,
                             animstatus)
        if "error" in rec:
            nerr += 1
        out["cutscenes"].append(rec)
        d = rec.get("defects") or []
        print("%-9s %-8s ticks=%-6s eng=%-6s ratio=%-6s END=%-3s "
              "defects=%d" % (
                  name, rec.get("room") or "?",
                  (rec.get("pacing") or {}).get("walkTicks"),
                  (rec.get("pacing") or {}).get("engineTicks"),
                  (rec.get("pacing") or {}).get("ratio"),
                  "yes" if rec.get("ended") else "NO",
                  len(d)))

    # the summary
    cs = out["cutscenes"]
    out["summary"] = {
        "cutscenes": len(cs),
        "walkErrors": nerr,
        "notEnded": sum(1 for r in cs if not r.get("ended")),
        "voicelineGaps": sum(1 for r in cs
                             if (r.get("voicelines") or {}).get("missing")),
        "voicelineMissingTotal": sum(len((r.get("voicelines") or {})
                                      .get("missing") or [])
                                     for r in cs),
        "voicelineExpectedTotal": sum((r.get("voicelines") or {})
                                      .get("expected") or 0 for r in cs),
        "voicelineFiredTotal": sum((r.get("voicelines") or {})
                                   .get("fired") or 0 for r in cs),
        "pacingOutOfBand": sum(1 for r in cs
                               if (r.get("pacing") or {}).get("ratio")
                               and (r["pacing"]["ratio"] < 0.75
                                    or r["pacing"]["ratio"] > 1.25)),
        "pacingNoKey": sum(1 for r in cs
                            if (r.get("pacing") or {})
                            .get("engineTicks") is None),
        "setStateMissing": sum(len((r.get("animations") or {})
                                 .get("missingPairs") or []) for r in cs),
        "noMapTotal": sum((r.get("animations") or {}).get("noMapRows") or 0
                          for r in cs),
        "defectTotal": sum(len(r.get("defects") or []) for r in cs),
    }
    oj = args.out_json or os.path.join(args.work, "census.json")
    json.dump(out, open(oj, "w"), indent=1)
    print("\nsummary:", json.dumps(out["summary"]))
    print("wrote", oj)
    return 0


if __name__ == "__main__":
    sys.exit(main())
