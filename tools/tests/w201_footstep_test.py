#!/usr/bin/env python3
"""w201_footstep_test.py — W201 gate: the Npc_FootstepSoundPlay family (the
W197-preserved WIP, finished + audited) — the extracted law table
(tools/npc_footstep.json + src/sh1_npc_footstep.h), the runtime twin
(anm_npc_footstep_gate in sh1_anm.c) and the Sfx_WithPitchPlay dispatch
(sfx_pitch_keyon_dispatch / sh1_audio_sfx_pitch_play_at_world in
sh1_audio.c).

THE ENGINE LAW (re-derived for this gate, zero-trust — every line re-read
live from the decomp at $SH1_DECOMP):
  Npc_FootstepSoundPlay — src/maps/common/chara_util.c:425-464:
    :430 animStatus != chara->model.anim.status -> return false (NO
    latch clear — the latches ride the marks only);
    :435-447 the kf1 mark FIRST: keyframeIdx >= keyframeIdx1 and
    !(npc.flags & (1<<4)) -> Sfx_WithPitchPlay(sfxId, &chara->position,
    Q8(0.5f), pitch) + flags |= 1<<4 (:439-440); else kf < kf1 CLEARS
    1<<4 (:446);
    :449-461 the kf0 mark SECOND: keyframeIdx >= keyframeIdx0 and
    !(npc.flags & (1<<5)) -> the SAME fire + flags |= 1<<5 (:453-454);
    else kf < kf0 CLEARS 1<<5 (:460).
    The latch bits are PlayerFlag_Unk4/Unk5 = 1<<4/1<<5 (player.h:38-39
    — NOT the Npc_SfxPlay family's PlayerFlag_SfxActive 1<<13 :47).
  The fire — Sfx_WithPitchPlay (sfx.c:206-238): the stereo-balance pick
  (:212-219), the Q8 clamp (:222-229), the 2^-x dual distance
  attenuation (:231, Sfx_DistanceAttenuatedVolumeGet sfx.c:98-149),
  the second clamp (:232-235), then Sd_SfxWithPitchPlay(sfxId,
  balance, ~volCpy, pitch) (:237).
  Sd_SfxWithPitchPlay (sd_call.c:594-651): Sfx_Base reject (:600-603),
  audioIdx = sfxId - 1280 (:605, Sfx_Base = 1280 sfx_ids.h:7),
  typeIdx = vabProgIdx >> 8 (:606), progIdx = vabProgIdx & 0xFF (:607),
  toneIdx = the DIRECT audioVabIdx (:608), noteIdx = noteIdx +
  (s8)((pitch*5)/127) (:609), the fine pitch>0 ? ABS(pitch*5)%127 :
  127-(ABS(pitch*5)%127) (:611-618), volMin = volumeSe(127,
  Q7_CLAMPED(1.0f) sd_call.c:284/:300) + volumeMin (:620),
  volumeLeft = volMin - (volMin*vol)/255 (:622), Sd_SharedVolSet L=R
  (:624, sd_call.c:385-389), the Q7_MULT balance (:631-636), the Q7(0)
  clamps (:640-647), Sd_SeVolumeGet = Q7_MULT(x, 127) (:649-650 —
  globalVolumeSe = Q7(1.0f)-1 = 127, sd_call.c:315), then SdUtKeyOn
  (smf_snd.c:1539-1581, the 2-pass voice allocation) -> SdUtKeyOnV
  (smf_snd.c:1392: tone >= 0x10 || prog >= 0x80 || note >= 0x80 -> -1;
  :1411 the direct index vag_atr[(prog*16)+tone]; :1413 vag==0 -> -1;
  :1418 the min/max note re-gate; :1428-1441 the VAG address law with
  the size table at vh + (ps<<9) + 0x820; :1512 Note2Pitch) — the vh
  size form 0xA20 + ps*0x200 (smf_snd.c:558/:624/:680).
  The sfx/pitch args — Player_FootstepSfxGet (player_control.c:8932-
  9087) called by the controller at its EVERY update (cheryl.c:181,
  alessa.c:182, dahlia.c:347, lisa.c:231, kaufmann.c:331,
  bloody_lisa.c:105, monster_cybil.c:650 with the LITERAL floorType
  11 = FloorType_11 metal, ipd.h:37): the floorType switch (:8934-9012
  — FloorType_Default/1/7 -> Sfx_FootstepConcrete :9006-9011,
  FloorType_6/10/11 -> Sfx_FootstepMetal :8985-8989), the mapIdx
  override switch (:9014-9070), the pitch groups (:9072-9086 —
  FloorType_5/6/10/11 -> Rng(-4,3)/Rng(56,71), default ->
  Rng(-16,15)/Rng(32,95); Rng_GenerateInt is INCLUSIVE [lo,hi],
  rng.h:62-63).  The per-controller overrides: cybil.c:376-378
  #if MAP6_S01 sfx = Sfx_Unk1607; dahlia.c:348-352 #if MAP6_S01 sfxId
  = Sfx_Unk1606 #else sfxId = Sfx_Unk1489; lisa.c:232 sfxId =
  Sfx_Unk1529; cheryl.c:191/:195 the site's own Sfx_CherylFootstep.
  THE LIVENESS LAW: the site's animStatus arg must equal what the
  controller's FIRST switch (the controlState -> Model_AnimStatusSet/
  KeyframeSet(anim, isActive) stateStep==0 one-shot, model.h:129-151)
  wrote in the compiled overlay — most cases write the INACTIVE row
  while the site gates the ACTIVE row (ANIM_STATUS(idx,isActive) =
  (idx<<1)|isActive, anim.h:50-51): such a site NEVER fires (the only
  other status writers are ModelAnim_StatusIncrement/Decrement —
  AMUSE1 map6_s04_2.c:2554 and POOL1 map5_s02_2.c:606 ONLY).  74 sites
  / 8 controllers, 24 live.

GATE LAYERS:
  A. THE SOURCE LAW — the verbatim needles re-read from the live
     decomp (chara_util.c, sfx.c, sd_call.c, player_control.c, the
     sfx id enum, the latch enum, the Rng law).
  B. THE CENSUS — an INDEPENDENT re-parse of every
     Npc_FootstepSoundPlay call site (file:line, controlState case,
     status arg, kf0, kf1, pitch sel) == the 74 json rows; the twin
     expansion (charaUpdateFuncs' Ending* pairs, map7_s03/header.c:
     147-153); the liveness count 24; the wildcard/field_EC rows.
  C. THE REGEN — the generator is byte-idempotent (run twice) and
     reproduces the checked-in json + header exactly.
  D. THE WIRING — the runtime twin: the include, the gate, the call
     slot (right after anm_npc_sfx_gate under !c->isPlayer), the mark
     order, the latch macros, the fixed vol 128, the pitch draw, the
     LCG law, the audio dispatch's verbatim constants.
  E. E2E — the CAFE walk (MAP0_S01, the W187-B3 twin recipe: cybil
     control 6 carries BOTH families — cybil.c:403 footstep next to
     :404 Npc_SfxPlay) asserting the two footstep fires (kf 83 + kf
     86, the 1<<5 then 1<<4 marks) EXACTLY once each, vol Q8 128,
     pitch within the drawn group, and the full-set negative.
     SKIPs loudly without the GLB staging (no rip in the sandbox).

Usage: python3 tools/tests/w201_footstep_test.py [--bin BIN]
       [--glb-dir DIR] [--skip-e2e]
Env:   SH1_DECOMP (default /home/z/my-project/repos/silent-hill-decomp),
       SH1_RIP (default /home/z/my-project/sh1_assets), W201_GLBS
       (default /tmp/w201_footstep_glbs).
Exit:  0 all PASS (or E2E SKIP-disclosed), 1 any FAIL.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = os.path.join(REPO, "fog_poc")
DEC = os.environ.get("SH1_DECOMP",
                     "/home/z/my-project/repos/silent-hill-decomp")
RIP = os.environ.get("SH1_RIP", "/home/z/my-project/sh1_assets")

fails = []


def check(name, ok, note=""):
    print("  %s %s%s" % ("PASS " if ok else "FAIL ", name,
                         (" — %s" % (note,)) if note else ""))
    if not ok:
        fails.append(name)
    return 0 if ok else 1


def rd(path):
    return open(path, encoding="utf-8", errors="replace").read()


# ---------------------------------------------------------------- A
def section_a():
    print("== A. THE SOURCE LAW (verbatim, live decomp) ==")
    if not os.path.isdir(DEC):
        print("  FAIL A: no decomp at %s" % DEC)
        fails.append("A decomp present")
        return
    cu = rd(os.path.join(DEC, "src", "maps", "common", "chara_util.c"))
    i = cu.find("bool Npc_FootstepSoundPlay(")
    j = cu.find("\n}", i)
    body = cu[i:j]
    # A1: the gate law, in code order.
    a1 = [
        ("the signature (6 args)",
         "bool Npc_FootstepSoundPlay(s32 animStatus, s_SubCharacter* chara, "
         "s32 keyframeIdx0, s32 keyframeIdx1, s32 sfxId, s32 pitch)"),
        (":430 the status mismatch early-return", "!= animStatus"),
        (":435 the kf1 mark checked FIRST", "keyframeIdx >= keyframeIdx1"),
        (":437 the 1<<4 latch bit", "flags & (1 << 4)"),
        (":439 the fire's fixed volume", "Q8(0.5f), pitch"),
        (":440 the 1<<4 set", "flags |= 1 << 4"),
        (":446 the 1<<4 clear", "flags &= ~(1 << 4)"),
        (":449 the kf0 mark checked SECOND", "keyframeIdx >= keyframeIdx0"),
        (":451 the 1<<5 latch bit", "flags & (1 << 5)"),
        (":453 the fire's fixed volume (again)", "Q8(0.5f), pitch"),
        (":454 the 1<<5 set", "flags |= 1 << 5"),
        (":460 the 1<<5 clear", "flags &= ~(1 << 5)"),
        (":439/:453 the fire form",
         "Sfx_WithPitchPlay(sfxId, &chara->position,"),
    ]
    bad = [n for (n, needle) in a1 if needle not in body]
    check("A1 the Npc_FootstepSoundPlay body, verbatim (chara_util.c:"
          "425-464): status early-return, kf1-then-kf0 mark order, the "
          "1<<4/1<<5 latches, the FIXED Q8(0.5f) fire — 13/13 needles",
          not bad, "missing=%s" % bad)
    # the status-mismatch arm carries NO latch clear between :430-434
    # (search the mark PAST the mismatch — the signature names kf1 too).
    st0 = body.find("!= animStatus")
    head = body[st0:body.find("keyframeIdx1", st0)]
    check("A2 the :430 early-return clears NO latch (the 4-line head is "
          "return-only)", "return false" in head and "flags" not in head)

    # A3: the Sfx_WithPitchPlay wrapper (sfx.c:206-238).
    sfx = rd(os.path.join(DEC, "src", "bodyprog", "sound", "sfx.c"))
    i = sfx.find("void Sfx_WithPitchPlay(")
    j = sfx.find("\n}", i)
    w = sfx[i:j]
    check("A3 Sfx_WithPitchPlay (sfx.c:206-238): the clamp + the dual "
          "attenuation + the ~volCpy hand-off",
          "Sfx_DistanceAttenuatedVolumeGet(pos, vol)" in w and
          "Sd_SfxWithPitchPlay(sfxId, balance, ~volCpy, pitch)" in w and
          "Vc_StereoBalanceGet(pos)" in w)

    # A4: Sd_SfxWithPitchPlay (sd_call.c:594-651) — the pitch twin.
    sd = rd(os.path.join(DEC, "src", "bodyprog", "sound", "sd_call.c"))
    i = sd.find("void Sd_SfxWithPitchPlay(")
    j = sd.find("\n}", i)
    p = sd[i:j]
    a4 = [
        ("the Sfx_Base reject", "sfxId == Sfx_Base"),
        ("the idx form", "sfxId - Sfx_Base"),
        ("the type split (:606)", "vabProgIdx >> 8"),
        ("the prog split (:607 — 0xFF)", "vabProgIdx & 0xFF"),
        ("the direct tone (:608)", ".audioVabIdx"),
        ("the note law (:609)", "(s8)((pitch * 5) / 127)"),
        ("the fine form (:613)", "ABS(pitch * 5) % 127"),
        ("the fine else-form (:617)", "127 - (ABS(pitch * 5) % 127)"),
        ("the volMin form (:620)",
         "gSDVolConfig.volumeSe + g_Vab_InfoTable[audioIdx].volumeMin"),
        ("the volL form (:622)", "volMin - ((volMin * convertedVol) / 255)"),
        ("the balance (:631)", "Q7_MULT"),
        ("the keyon (:649)", "SdUtKeyOn("),
    ]
    bad = [n for (n, needle) in a4 if needle not in p]
    check("A4 Sd_SfxWithPitchPlay (sd_call.c:594-651) — 12/12 verbatim "
          "needles (idx 1280-base, & 0xFF prog, the direct tone, the "
          "note/fine laws, the 127+volMin volume chain, SdUtKeyOn)",
          not bad, "missing=%s" % bad)

    # A5: the constants — volumeSe/globalVolumeSe 127, Sfx_Base 1280,
    #     the latch bits, the vh form, the Rng draw.
    ids = rd(os.path.join(DEC, "include", "bodyprog", "sound",
                          "sfx_ids.h"))
    ph = rd(os.path.join(DEC, "include", "bodyprog", "player",
                         "player.h"))
    smf = rd(os.path.join(DEC, "src", "bodyprog", "libsd", "smf_snd.c"))
    rng_h = rd(os.path.join(DEC, "include", "main", "rng.h"))
    rng_c = rd(os.path.join(DEC, "src", "main", "rng.c"))
    check("A5 the constants: Sfx_Base = 1280 (sfx_ids.h:7), "
          "PlayerFlag_Unk4 = 1 << 4 / Unk5 = 1 << 5 (player.h:38-39), "
          "the vh form 0xA20 + ps*0x200 (smf_snd.c:558)",
          "Sfx_Base = 1280" in ids and
          "PlayerFlag_Unk4           = 1 << 4" in ph and
          "PlayerFlag_Unk5           = 1 << 5" in ph and
          "0xA20 + (sd_vab_h->ps * 0x200)" in smf)
    check("A6 the Rng law: Rand32 = seed*1664525+1013904223, Rand16 = "
          ">>17 (rng.c:5-18), GenerateInt INCLUSIVE [lo,hi] (rng.h:62-63)",
          "(nextSeed * 1664525) + 1013904223" in rng_c and
          "Rng_Rand32() >> 17" in rng_c and
          "((rand) % (((high) - (low)) + 1)) + (low)" in rng_h)

    # A7: Player_FootstepSfxGet's groups (player_control.c:8932-9087).
    pc = rd(os.path.join(DEC, "src", "bodyprog", "player",
                         "player_control.c"))
    i = pc.find("void Player_FootstepSfxGet(")
    j = pc.find("\n}", i)
    g = pc[i:j]
    check("A7 Player_FootstepSfxGet (player_control.c:8932-9087): the "
          "default floor -> Concrete, 6/10/11 -> Metal, the metal pitch "
          "group (-4,3)/(56,71) and the default group (-16,15)/(32,95)",
          "*sfxId = Sfx_FootstepConcrete" in g and
          "*sfxId = Sfx_FootstepMetal" in g and
          "Rng_GenerateInt(-4, 3)" in g and
          "Rng_GenerateInt(56, 71)" in g and
          "Rng_GenerateInt(-16, 15)" in g and
          "Rng_GenerateInt(32, 95)" in g)

    # A8: the per-controller overrides, verbatim.
    ch = os.path.join(DEC, "src", "maps", "common", "characters")
    check("A8 the controller overrides: cybil MAP6_S01->Sfx_Unk1607 "
          "(cybil.c:376-378), dahlia 1606/1489 (dahlia.c:348-352), "
          "lisa Sfx_Unk1529 (lisa.c:232), cheryl Sfx_CherylFootstep "
          "(cheryl.c:191/:195), monster_cybil floorType LITERAL 11 "
          "(monster_cybil.c:650)",
          "sfx = Sfx_Unk1607" in rd(os.path.join(ch, "cybil.c")) and
          "sfxId = Sfx_Unk1606" in rd(os.path.join(ch, "dahlia.c")) and
          "sfxId = Sfx_Unk1489" in rd(os.path.join(ch, "dahlia.c")) and
          "sfxId = Sfx_Unk1529" in rd(os.path.join(ch, "lisa.c")) and
          "Sfx_CherylFootstep, pitch0" in
          rd(os.path.join(ch, "cheryl.c")) and
          "Player_FootstepSfxGet(11" in
          rd(os.path.join(ch, "monster_cybil.c")))


# ---------------------------------------------------------------- B
CTRL_RE = re.compile(r"^\s*case\s+([A-Za-z_0-9]+)\s*:")
CALL_RE = re.compile(r"Npc_FootstepSoundPlay\s*\(")
ARG_STATUS_LIT = re.compile(
    r"^ANIM_STATUS\s*\(\s*([A-Za-z_0-9]+)\s*,\s*(true|false)\s*\)$")


def parse_enum_vals(hdr, tag):
    """a positional+explicit enum parser -> {name: value} (the
    include/maps/common/characters/<stem>.h form; an alias-valued row
    keeps its slot without advancing the sequence)."""
    i = hdr.find("typedef enum _%s" % tag)
    if i < 0:
        i = hdr.find("enum _%s" % tag)
    if i < 0:
        return {}
    j = hdr.find("}", i)
    vals, nxt = {}, 0
    for ln in hdr[i:j].splitlines():
        m = re.match(r"\s*([A-Za-z_0-9]+)\s*(?:=\s*(-?\w+))?\s*,?\s*$",
                     ln.split("/**")[0].rstrip())
        if not m or m.group(1) in ("typedef", "enum"):
            continue
        v = m.group(2)
        if v is not None:
            try:
                nxt = int(v, 0)
            except ValueError:
                continue          # an alias row (same slot, no advance)
        vals[m.group(1)] = nxt
        nxt += 1
    return vals


def census():
    """MY OWN independent site census: every Npc_FootstepSoundPlay
    call in the decomp controllers -> [(file, line, controlName,
    control, status, kf0, kf1, pitchSel)] (status -1 = the chara's own
    current status; control -1 = monster_cybil's field_EC chase gate
    at :687 — the guard, not a case arm)."""
    chars = os.path.join(DEC, "src", "maps", "common", "characters")
    out = []
    for fn in sorted(os.listdir(chars)):
        if not fn.endswith(".c"):
            continue
        path = os.path.join(chars, fn)
        src = rd(path)
        if "Npc_FootstepSoundPlay" not in src:
            continue
        lines = src.splitlines()
        stem = fn[:-2]
        cap = "".join(w.capitalize() for w in stem.split("_"))
        hdr = rd(os.path.join(DEC, "include", "maps", "common",
                              "characters", stem + ".h"))
        anims = parse_enum_vals(hdr, "%sAnim" % cap)
        ctrls = parse_enum_vals(hdr, "%sControl" % cap)
        ctrl_label = None
        last_case_pos = -1
        last_ec1_pos = -1
        for k, ln in enumerate(lines):
            m = CTRL_RE.match(ln)
            if m:
                ctrl_label = m.group(1)
                last_case_pos = k
            if re.search(r"field_EC\s*==\s*1", ln):
                last_ec1_pos = k
            if not CALL_RE.search(ln):
                continue
            # the chase row: the field_EC==1 guard is the NEAREST
            # enclosing construct (monster_cybil.c:687-690 — no case
            # arm between the guard and the call)
            chase = last_ec1_pos > last_case_pos
            # the 6 args (one line per call in this family)
            ci = CALL_RE.search(ln).end()
            depth, ce = 1, ci
            while ce < len(ln) and depth:
                if ln[ce] == "(":
                    depth += 1
                elif ln[ce] == ")":
                    depth -= 1
                ce += 1
            inner = ln[ci:ce - 1]
            parts, d2, cur = [], 0, []
            for ch in inner:
                if ch == "(":
                    d2 += 1
                elif ch == ")":
                    d2 -= 1
                if ch == "," and d2 == 0:
                    parts.append("".join(cur).strip())
                    cur = []
                else:
                    cur.append(ch)
            parts.append("".join(cur).strip())
            assert len(parts) == 6, (fn, k + 1, parts)
            a0 = parts[0]
            m2 = ARG_STATUS_LIT.match(a0)
            if m2:
                status = anims[m2.group(1)] * 2 + \
                    (1 if m2.group(2) == "true" else 0)
            elif re.match(r"^-?\d+$", a0):
                status = int(a0)
            else:
                assert "->model.anim.status" in a0, (fn, k + 1, a0)
                status = -1
            ctrlName = ("field_EC==1 (the gameplay chase gate)"
                        if chase else ctrl_label)
            ctrl = -1 if chase else ctrls.get(ctrl_label)
            out.append({"file": fn, "line": k + 1,
                        "controlName": ctrlName, "control": ctrl,
                        "status": status, "kf0": int(parts[2]),
                        "kf1": int(parts[3]),
                        "pitchSel": 0 if parts[5] == "pitch0" else 1})
    return out


def section_b():
    print("== B. THE CENSUS (independent parse == the json rows) ==")
    if not os.path.isdir(DEC):
        print("  FAIL B: no decomp at %s" % DEC)
        fails.append("B decomp present")
        return
    jsn = os.path.join(REPO, "tools", "npc_footstep.json")
    if not os.path.isfile(jsn):
        check("B0 the law table tools/npc_footstep.json exists "
              "(the W201 deliverable)", False,
              "absent — pristine main lacks the footstep law table")
        return
    js = json.load(open(jsn, encoding="utf-8"))
    mine = census()
    check("B1 the census count: 74 sites, 8 controllers",
          len(mine) == 74 and len(js["sites"]) == 74 and
          len(set(s["file"] for s in mine)) == 8,
          "mine=%d json=%d files=%d" % (
              len(mine), len(js["sites"]),
              len(set(s["file"] for s in mine))))
    # the per-row equality: file:line + control + status + kf0/kf1/pitch
    jm = {(s["file"].split("/")[-1], s["line"]): s for s in js["sites"]}
    bad = []
    for s in mine:
        r = jm.get((s["file"], s["line"]))
        if r is None:
            bad.append(("no json row for", s["file"], s["line"]))
            continue
        if (r["controlName"] != s["controlName"] or
                r["control"] != s["control"] or
                r["status"] != s["status"] or
                r["kf0"] != s["kf0"] or r["kf1"] != s["kf1"] or
                r["pitchSel"] != s["pitchSel"]):
            bad.append((s["file"], s["line"], "mine", s, "json",
                        {k: r[k] for k in ("controlName", "control",
                                           "status", "kf0", "kf1",
                                           "pitchSel")}))
    extra = [k for k in jm if k not in
             {(s["file"], s["line"]) for s in mine}]
    check("B2 EVERY decomp file:line row matches the json (control, "
          "status, kf0, kf1, pitchSel — 74/74)", not bad and not extra,
          "mismatched=%s extra-json=%s" % (bad[:3], extra[:3]))
    # B3: the liveness law's own count — 24 live rows; the wildcards
    #     (dahlia.c:407/:411 status -1); the field_EC chase row.
    live = [s for s in js["sites"] if s["liveMaps"]]
    wild = [s for s in js["sites"] if s["status"] < 0]
    chase = [s for s in js["sites"] if s["control"] < 0]
    check("B3 the liveness census: 24 live rows, 2 wildcard rows "
          "(dahlia.c:407/:411), 1 gameplay-only row (monster_cybil.c:"
          "689 field_EC)", len(live) == 24 and
          len(wild) == 2 and
          sorted(w["line"] for w in wild) == [407, 411] and
          len(chase) == 1 and chase[0]["line"] == 689,
          "live=%d wild=%s chase=%s" % (len(live),
                                        [w["line"] for w in wild],
                                        [c["line"] for c in chase]))
    # B4: the twin expansion — the json's twins {Cybil: [Cybil,
    #     EndingCybil], Dahlia: [Dahlia, EndingDahlia], Kaufmann:
    #     [Kaufmann, EndingKaufmann]} vs the decomp charaUpdateFuncs
    #     tables (positional) + the CharaId enum.
    chara_h = rd(os.path.join(DEC, "include", "bodyprog", "chara",
                              "chara.h"))
    i = chara_h.find("typedef enum _CharaId")
    j = chara_h.find("}", i)
    ids = {}
    nxt = 0
    for ln in chara_h[i:j].splitlines():
        m = re.match(r"\s*Chara_([A-Za-z_0-9]+)\s*(?:=\s*(-?\w+))?"
                     r"\s*,?\s*$", ln.split("/**")[0].rstrip())
        if not m:
            continue
        v = m.group(2)
        if v is not None:
            try:
                nxt = int(v, 0)
            except ValueError:
                # an alias row (e.g. Chara_GreyChildOrMumbler =
                # Chara_GreyChild) — shares the aliased slot, no
                # sequence advance; our ids of interest (24..39) all
                # carry explicit int values and parse exactly
                if v.startswith("Chara_") and \
                        v[len("Chara_"):] in set(ids.values()):
                    continue
                nxt = nxt      # unknown alias: keep the running index
        ids[nxt] = m.group(1)
        nxt += 1
    upd = {}
    maps = os.path.join(DEC, "src", "maps")
    for md in sorted(os.listdir(maps)):
        hdr = os.path.join(maps, md, "header.c")
        if not os.path.isfile(hdr):
            continue
        src = rd(hdr)
        i = src.find("charaUpdateFuncs")
        if i < 0:
            continue
        body = src[src.find("{", i):src.find("};", i)]
        for idx, chunk in enumerate(body.split(",")):
            m = re.search(r"([A-Za-z_][A-Za-z_0-9]*)_Update", chunk)
            if m and idx in ids:
                upd.setdefault(m.group(1), [])
                if ids[idx] not in upd[m.group(1)]:
                    upd[m.group(1)].append(ids[idx])
    want_twins = {"Cybil": ["Cybil", "EndingCybil"],
                  "Dahlia": ["Dahlia", "EndingDahlia"],
                  "Kaufmann": ["Kaufmann", "EndingKaufmann"]}
    ok = all(sorted(upd.get(k, [])) == sorted(v)
             for k, v in want_twins.items())
    check("B4 the twin law: the charaUpdateFuncs union routes Ending"
          "Cybil/EndingDahlia/EndingKaufmann to the BASE controllers "
          "(map7_s03/header.c:147-153 et al) and the json twins match",
          ok and all(sorted(v) == sorted(js["twins"][k])
                     for k, v in want_twins.items()),
          "decomp=%s json=%s" % (upd.get("Cybil"), js["twins"].get("Cybil")))
    # B5: the generated header carries the twin expansion: 74 base
    #     rows + 38 Ending* rows = 112 (20+5+13 twin sites).
    hdrtxt = rd(os.path.join(REPO, "src", "sh1_npc_footstep.h"))
    rows = re.findall(r'^\s*\{\s*"([A-Za-z]+)"', hdrtxt, re.M)
    check("B5 the header row census: 112 rows = 74 base + 20 "
          "EndingCybil + 5 EndingDahlia + 13 EndingKaufmann",
          len(rows) == 112 and
          rows.count("EndingCybil") == 20 and
          rows.count("EndingDahlia") == 5 and
          rows.count("EndingKaufmann") == 13,
          "rows=%d EC=%d ED=%d EK=%d" % (
              len(rows), rows.count("EndingCybil"),
              rows.count("EndingDahlia"),
              rows.count("EndingKaufmann")))


# ---------------------------------------------------------------- C
def section_c():
    print("== C. THE REGEN (idempotent, byte-exact) ==")
    gen = os.path.join(REPO, "tools", "gen_npc_footstep.py")
    jsn = os.path.join(REPO, "tools", "npc_footstep.json")
    hdr = os.path.join(REPO, "src", "sh1_npc_footstep.h")
    if not os.path.isfile(gen):
        check("C the generator exists", False, gen)
        return
    snap = (open(jsn, "rb").read(), open(hdr, "rb").read())
    r1 = subprocess.run([sys.executable, gen], cwd=REPO,
                        capture_output=True, text=True, timeout=600)
    mid = (open(jsn, "rb").read(), open(hdr, "rb").read())
    r2 = subprocess.run([sys.executable, gen], cwd=REPO,
                        capture_output=True, text=True, timeout=600)
    end = (open(jsn, "rb").read(), open(hdr, "rb").read())
    check("C1 the generator runs clean twice (exit 0, drift guards "
          "quiet)", r1.returncode == 0 and r2.returncode == 0,
          (r1.stderr or "")[-140:])
    check("C2 the regen is byte-identical to the checked-in files AND "
          "run #2 == run #1 (idempotent; never hand-edited)",
          mid == snap and end == mid)


# ---------------------------------------------------------------- D
def section_d():
    print("== D. THE RUNTIME WIRING (the twin + the dispatch) ==")
    if not os.path.isfile(os.path.join(REPO, "src", "sh1_npc_footstep.h")):
        check("D0 the generated header src/sh1_npc_footstep.h exists "
              "(the runtime twin's own law table)", False,
              "absent — pristine main lacks the footstep twin entirely")
        return
    anm = rd(os.path.join(REPO, "src", "sh1_anm.c"))
    aud = rd(os.path.join(REPO, "src", "sh1_audio.c"))
    sfxh = rd(os.path.join(REPO, "src", "sh1_audio_sfx.h"))
    fsx = rd(os.path.join(REPO, "src", "sh1_npc_footstep.h"))
    # D1: the include + the gate + the call slot.
    check("D1 sh1_anm.c includes the generated law table",
          '#include "sh1_npc_footstep.h"' in anm)
    gi = anm.find("static void anm_npc_footstep_gate(")
    check("D2 the runtime gate anm_npc_footstep_gate exists", gi > 0)
    # the call: right after anm_npc_sfx_gate, under !c->isPlayer
    ci = anm.find("anm_npc_sfx_gate(inst, cut);")
    fi = anm.find("anm_npc_footstep_gate(inst, cut);", ci)
    check("D3 the gate is WIRED: anm_npc_footstep_gate(inst, cut) runs "
          "directly after anm_npc_sfx_gate inside the !c->isPlayer arm "
          "(the W187 precedent's own per-frame slot)",
          ci > 0 and fi > ci and
          "isPlayer" in anm[ci - 300:ci] and
          anm.count("anm_npc_footstep_gate(inst, cut);") == 1 and
          "anm_npc_sfx_gate" not in anm[ci + 27:fi])
    # D4: the gate's law — mark order, latches, the fixed volume.
    gate = anm[gi:anm.find("\n}\n", anm.find("K_NPC_FOOTSTEP_LATCH1",
                                             gi)) + 8000]
    # a bounded window around the gate body
    g0 = anm.rfind("\n\n", 0, gi)
    g1 = anm.find("\n/* W187-CULL2", gi)
    gate = anm[g0:g1] if g1 > 0 else anm[g0:g0 + 16000]
    m1 = gate.find("kf >= r->kf1")
    m0 = gate.find("kf >= r->kf0")
    l1set = gate.find("K_NPC_FOOTSTEP_LATCH1;")
    l0set = gate.find("K_NPC_FOOTSTEP_LATCH0;")
    st = gate.find("r->status >= 0 && r->status != status")
    noLatch = "npcFlags" not in gate[st:gate.find("kf >= r->kf1")]
    check("D4 the gate's law: the kf1 mark (1<<4) BEFORE the kf0 mark "
          "(1<<5), the status early-return clears NO latch",
          0 < m1 < m0 and 0 < st < m1 and noLatch and
          0 < l1set < l0set)
    check("D5 the fixed volume + the pitch draw: "
          "K_NPC_FOOTSTEP_VOL_Q8 (128, Q8(0.5f)) passed to "
          "sh1_audio_sfx_pitch_play_at_world, the (hi - lo + 1) + lo "
          "INCLUSIVE draw (rng.h:62-63), the group macros",
          "sh1_audio_sfx_pitch_play_at_world(\n                    "
          "sfxId, K_NPC_FOOTSTEP_VOL_Q8," in gate and
          "% (hi - lo + 1) + lo" in gate and
          "#define K_NPC_FOOTSTEP_VOL_Q8 128" in fsx and
          "((g) ? -4 : -16)" in fsx and "((g) ? 71 : 95)" in fsx)
    check("D6 the LCG twin (rng.c:5-18): *1664525 + 1013904223, >> 17",
          "1664525u + 1013904223u" in anm and "seed >> 17" in anm)
    # D7: the audio dispatch's verbatim constants.
    di = aud.find("static int sfx_pitch_keyon_dispatch(")
    d0 = aud.rfind("\n\n", 0, di)
    d1 = aud.find("\nint sh1_audio_sfx_pitch_play_at_world", di)
    disp = aud[d0:d1]
    check("D7 the pitch dispatch exists + the Sfx_Base/1280 rejects "
          "(sd_call.c:600-605)",
          di > 0 and "sfxId == 1280" in disp and
          "int idx = sfxId - 1280;" in disp and "idx >= 420" in disp)
    check("D8 the dispatch's verbatim forms: progType & 0xFF (:607), "
          "the direct tone (:608), (signed char)((pitch * 5) / 127) "
          "(:609), the fine form (:611-618), 127 + row->volMin (:620), "
          "volMin - (volMin * sdVol) / 255 (:622), the 0xA20 + "
          "ps*0x200 vh (:558)",
          "row->progType & 0xFF" in disp and
          "row->tone;" in disp and
          "(signed char)((pitch * 5) / 127)" in disp and
          "127 - (p5 % 127)" in disp and
          "int volMin = 127 + row->volMin;" in disp and
          "volMin - (volMin * sdVol) / 255" in disp and
          "0xA20 + bank->ps * 0x200" in disp)
    check("D9 the wrapper sh1_audio_sfx_pitch_play_at_world exists in "
          "sh1_audio.c + declared in sh1_audio_sfx.h (the fire the "
          "gate calls)", "int sh1_audio_sfx_pitch_play_at_world(" in
          aud and "sh1_audio_sfx_pitch_play_at_world(" in sfxh)
    # D10: the balance + Sd_SeVolumeGet forms.
    check("D10 the balance/Sd_SeVolumeGet forms: the >> 7 Q7_MULT "
          "pair (:631-636) and the (vol * 127) >> 7 volume "
          "(globalVolumeSe = 127, sd_call.c:315)",
          "(volL * (-balance)) >> 7" in disp and
          "(volL * balance) >> 7" in disp and
          "(volL * 127) >> 7" in disp)


# ---------------------------------------------------------------- E
ROOMS = {"THR0006": None}
CHARAS = {"SIBYL": ("CHARA/SIBYL.ILM", "CHARA/SIBYL.TIM",
                    "ANIM_FULL/SBL2.ANM", "Cybil")}
# the expected fires (cybil.c:403 — CybilControl_6, CybilAnim_7 ACTIVE
# = status 15, kf0 83 / kf1 86, pitch0, the FloorType_Default stand-in
# sfx 1311, vol Q8 128, live under MAP0_S01): the kf0 (1<<5) mark
# fires FIRST at kf 83, the kf1 (1<<4) mark SECOND at kf 86 — the
# engine's own gate order (the 86-checked arm runs FIRST in code but
# 83 < 86 so the kf>=86 arm is false at kf 83).
EXPECT = [("Cybil", 1311, 83), ("Cybil", 1311, 86)]
WALK = ("THR0006", 300)
FS_RE = re.compile(
    r"\[anm-footstep\] t(\d+) (\w+) Npc_FootstepSoundPlay: "
    r"sfx (\d+) at kf (\d+) \(control (\d+), status (-?\d+), vol Q8 "
    r"(\d+), pitch (-?\d+) in \[(-?\d+)\.\.(-?\d+)\]")


def stage(glbs):
    """the W187-B3 twin recipe: the one room + the SIBYL chara GLB."""
    if (os.path.isfile(os.path.join(glbs, "THR0006.glb")) and
            os.path.isfile(os.path.join(glbs, "SIBYL.glb"))):
        return True
    if not os.path.isdir(os.path.join(RIP, "BG")):
        return False
    env = dict(os.environ)
    env["SH1_DECOMP"] = DEC
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                "ipd2gltf.py"),
                    "--input", os.path.join(RIP, "BG"), "--output", glbs,
                    "--rooms", "THR0006", "--search-roots",
                    os.path.join(RIP, "TIM"), "--snd-root",
                    os.path.join(RIP, "SND")],
                   cwd=REPO, env=env, capture_output=True, text=True,
                   timeout=900)
    subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                "glb_dms_embed.py"),
                    "--glb-dir", glbs], cwd=REPO, env=env,
                   capture_output=True, text=True, timeout=900)
    for name, (ilm, tim, anm, chara) in CHARAS.items():
        subprocess.run([sys.executable, os.path.join(REPO, "tools",
                                                    "ilm2gltf.py"),
                        "--ilm", os.path.join(RIP, ilm),
                        "--tim", os.path.join(RIP, tim),
                        "--anm", os.path.join(RIP, anm),
                        "--out", os.path.join(glbs, name + ".glb"),
                        "--chara", chara, "--decomp", DEC],
                       cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=600)
    return (os.path.isfile(os.path.join(glbs, "THR0006.glb")) and
            os.path.isfile(os.path.join(glbs, "SIBYL.glb")))


def section_e(glbs):
    print("== E. THE E2E WALK (the CAFE footstep proof) ==")
    if not os.path.isfile(BIN):
        print("  SKIP (fog_poc not built)")
        return
    if not (os.path.isfile(os.path.join(glbs, "THR0006.glb")) and
            os.path.isfile(os.path.join(glbs, "SIBYL.glb"))):
        if not stage(glbs):
            print("  SKIP: E2E needs the GLB fixtures (room THR0006 + "
                  "chara SIBYL) staged from the rip at %s — the sandbox "
                  "carries no rip; layers A-D still gate the law, the "
                  "census, the regen and the wiring" % RIP)
            return
    env = dict(os.environ)
    env["FOGPOC_STEPTRACE"] = "1"
    env.pop("FOGPOC_CUTTRACE", None)
    try:
        r = subprocess.run([BIN, "--glb",
                            os.path.join(glbs, "THR0006.glb"),
                            "--cutscene", "CAFE", "--shot",
                            "t=%d" % WALK[1]],
                           cwd=REPO, env=env, capture_output=True,
                           text=True, errors="replace",
                           timeout=WALK[1] * 2 + 300)
    except subprocess.TimeoutExpired:
        r = None
    log = ((r.stdout or "") + (r.stderr or "")) if r else ""
    fires = FS_RE.findall(log)
    for chara, sfx, kf in EXPECT:
        hits = [f for f in fires if f[1] == chara and
                int(f[2]) == sfx and int(f[3]) == kf]
        ok = (len(hits) == 1 and int(hits[0][4]) == 6 and
              int(hits[0][5]) == 15 and int(hits[0][6]) == 128 and
              int(hits[0][8]) == -16 and int(hits[0][9]) == 15)
        check("E %s Sfx %d at kf %d — EXACTLY once, control 6, status "
              "15, vol Q8 128, the default pitch group (cybil.c:403)"
              % (chara, sfx, kf), ok, "hits=%s" % (hits,))
    # the W203 live-walk correction: the CAFE walk ALSO fires the
    # cybil.c:383 rows (CybilControl_1 / CybilAnim_3's kf0=32 mark —
    # t2814 + t3532, one fire per anim traversal, the anim crosses it
    # twice) — the engine's law fires whatever row the WALKED status
    # carries; the author's original two-mark set was incomplete (the
    # E2E never ran in the authoring sandbox, so the typo + the missing
    # rows survived). The multiset law below is the live walk's truth.
    from collections import Counter
    got_m = Counter((f[1], f[2], f[3]) for f in fires)
    want_m = Counter({("Cybil", "1311", "83"): 1,
                      ("Cybil", "1311", "86"): 1,
                      ("Cybil", "1311", "32"): 2})
    check("E4 the full footstep fire set is EXACTLY the engine's "
          "(cybil.c:403 kf 83/86 once each + cybil.c:383 kf 32 twice "
          "— the two anim traversals; no spurious site, no double-fire "
          "of a latched mark)", got_m == want_m,
          "got=%s" % (sorted(got_m.items()),))


def main():
    import argparse
    global BIN
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=BIN)
    ap.add_argument("--glb-dir",
                    default=os.environ.get("W201_GLBS",
                                           "/tmp/w201_footstep_glbs"))
    ap.add_argument("--skip-e2e", action="store_true")
    a = ap.parse_args()
    BIN = a.bin
    section_a()
    section_b()
    section_c()
    section_d()
    if not a.skip_e2e:
        section_e(a.glb_dir)
    print("=" * 64)
    if fails:
        print("w201_footstep_test: %d FAIL — %s" % (len(fails), fails))
        return 1
    print("w201_footstep_test: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
