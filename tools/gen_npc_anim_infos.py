#!/usr/bin/env python3
"""gen_npc_anim_infos.py (W124-A5/F1): generate src/sh1_anm_npc_infos.h —
the per-chara NPC anim-info tables for EVERY staged cutscene chara.

THE LAW: the engine's Anim_InfoGet (anim.c:181-203) reads the chara's own
<k_npcAnimInfos> table (passed at Chara_AnimUpdate — e.g. lisa.c:48,
kaufmann.c's controller).  The PoC's sh1_anm.c registered only
BloodyLisa + Lisa (ANM_CHARA_NPC_INFOS) — every OTHER staged NPC (Kaufmann,
Cybil, Dahlia, GhostChildAlessa, Incubator, Parasite, ...) fell to the
synthetic PlayLoop [94..N-1] default = the owner's "the models play their
default animations in sequence" symptom (the A5 audit's F1).

THE SOURCE: tools/chara_anim_infos.json — the same transcription the ripper's
_emit_standard_animations consumes (each ANM's subAnims rows: the playback
kind, the /false|/true status halves, the link status, the Q12 rate, the
kf range).  The generated row form matches sh1_anm.c's hand tables
(the NPC_LISA_ANIM_INFOS law):
    { playback, ANIM_STATUS(idx, active), hasVarDur, linkStatus,
      ANIM_Q12(rate), kfStart|ANIM_NO_VALUE, kfEnd }

Status packing: ANIM_STATUS(animIdx << 1 | isActive) (anim.h:50-51).
The linkStatus: NO_VALUE stays; "<name>/<bool>" resolves to the packed
status of the referenced row (the /false blend rows link their /true
active half — the engine's transition law).
"""
import json, logging, os, re, sys

log = logging.getLogger("gen_npc_anim_infos")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. This tool takes no positional argv — the -v/-vv tokens are
    only counted."""
    lvl = logging.WARNING
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")



HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "src", "sh1_anm_npc_infos.h")

PLAYBACK = {
    "Anim_BlendLinear": "anm_blend_linear",
    "Anim_PlayLoop": "anm_play_loop",
    "Anim_PlayOnce": "anm_play_once",
    # W170-B: the engine tables' NULL-playback spacer rows (the vendor
    # Still/false sentinel, and CLD2's Anim_6/true + Anim_16/true): the
    # playbackFunc is NULL in the binary; the port's tick NULL-guards it
    # (anm_playback_exec, W113) and the controllers never write those
    # statuses as active plays. Emitted verbatim as 0.
    "NULL": "0",
}

def q12(v):
    # W185: the engine's TO_FIXED law is TRUNCATION (the decomp Q12 macro
    # (s32)(x*4096)); the old round-half-up corrupted every NEGATIVE Q12
    # rate (-12.0 -> -49151) and pushed +1-too-high values onto non-exact
    # decimals (1.8 -> 7373 vs the ROM's 7372).
    return int(v * 4096.0)

def row_status(name):
    """'LisaAnim_2/true' -> (2, 1)."""
    m = re.match(r"^(.*)/true$", name)
    if m:
        base = m.group(1)
    else:
        base = name[:-6] if name.endswith("/false") else name
    # the anim index from the numeric tail if present
    m2 = re.search(r"_(\d+)$", base)
    return (int(m2.group(1)), 0 if name.endswith("/false") else 1) if m2 else None

def packed_status(row):
    """The row's own packed status, exactly as the emitter writes it.

    A numeric-suffix name (``LisaAnim_2/true``) carries its anim index; a
    non-numeric name (``AlessaAnim_Kneel/true``, ``1/true``) falls back to
    the pair order ``idx // 2``. This is the SAME status the row body gets,
    so a link resolved through the name map lands on the row the engine's
    table links to."""
    st = row_status(row.get("name", ""))
    if st is not None:
        return st
    idx = int(row.get("idx", 0)) // 2
    active = 0 if str(row.get("name", "")).endswith("/false") else 1
    return (idx, active)

def link_status(link, name_to_status, anm_name, row_idx):
    """Resolve a linkStatus token to a packed (animIdx, active) pair.

    The JSON names the target by its own row name; some transcriptions
    omit the target row (the ``Still`` half of CAT/MTH, the no-value
    leading row of the numeric-named tables). Those still encode the anim
    index numerically. Anything unresolvable is a generator ERROR — never
    a silent self-link (the old ``or st`` fallback produced 480 wrong
    blend links across 32 tables, freezing the NPC on the blend pose)."""
    if link in (None, "NO_VALUE", ""):
        return None
    if link in name_to_status:
        return name_to_status[link]
    m = re.search(r"_(\d+)/(true|false)$", link)
    if m:
        return (int(m.group(1)), 1 if m.group(2) == "true" else 0)
    m = re.match(r"^(\d+)/(true|false)$", link)
    if m:
        return (int(m.group(1)), 1 if m.group(2) == "true" else 0)
    # the Still anim is index 0 by convention in every table that omits
    # its true half (CAT.ANM, MTH.ANM); the leading no-value row's link.
    m = re.match(r"^([A-Za-z0-9]+)Anim_Still/(true|false)$", link)
    if m:
        return (0, 1 if m.group(2) == "true" else 0)
    raise ValueError(
        "%s row %d: linkStatus %r has no row in the table and no "
        "numeric anim index" % (anm_name, row_idx, link))

def main():
    _log_setup(sys.argv[1:])
    d = json.load(open(os.path.join(HERE, "chara_anim_infos.json")))
    out = []
    out.append("/* sh1_anm_npc_infos.h — GENERATED by tools/gen_npc_anim_infos.py")
    out.append(" * (W124-A5/F1).  The per-chara NPC anim-info tables (the")
    out.append(" * engine's Anim_InfoGet law, anim.c:181-203; the same rows the")
    out.append(" * ripper's chara_anim_infos.json carries).  Do not hand-edit.")
    out.append(" *")
    out.append(" * W217-E3: the VARIABLE-duration rows (hasVariableDuration=1) hold")
    out.append(" * the FROZEN NPCINF_Q12(0.0f) stand-in — the PoC has no NPC")
    out.append(" * controllers; the engine's variableFunc runs 10-72 kf/s")
    out.append(" * (air_screamer.c:13142-13148 the per-status arms + the :13198-")
    out.append(" * 13199 default Q12(10.0f)) or is physics-dependent (the 77D0")
    out.append(" * family). NO corpus driver writes an NPC SetState on these")
    out.append(" * charas — the rows are latent for the DMS walk.")
    out.append(" */")
    out.append("#ifndef SH1_ANM_NPC_INFOS_H")
    out.append("#define SH1_ANM_NPC_INFOS_H")
    out.append("")
    out.append("/* sh1_anm.c's AnmInfo + ANIM_STATUS/ANIM_Q12/ANIM_NO_VALUE laws */")
    out.append("/* W185: the engine's TO_FIXED law is TRUNCATION - (s32)(x*4096), the")
    out.append(" * decomp Q12 macro; the old +0.5f broke every NEGATIVE Q12 rate")
    out.append(" * (CLD2 row91 -12.0 -> -49151 vs the ROM's -49152, MonsterCybil")
    out.append(" * rows 21/23) - ROM-verified, audit/w185/reports/rom_sweep.md */")
    out.append("#define NPCINF_Q12(v) ((int32_t)((v) * 4096.0f))")
    out.append("")

    registry = []
    # ====================================================================
    # W162: THE ANIM-INFO TABLE IS INDEXED BY PACKED STATUS, NOT BY LIST
    # POSITION.  The engine reads `animInfo = &TABLE[chara->model.anim.
    # status]` (src/maps/common/chara_util.c:144/:150/:626/:632 — e.g.
    # `animInfo = &KAUFMANN_ANIM_INFOS[chara->model.anim.status]`), so the
    # emitted C array MUST place every row at its own `idx`.  This generator
    # appended the decoded rows in LIST order, and the ripper's binary decode
    # of the two Ending* tables is SPARSE, so every row after the first gap
    # landed at the WRONG array index and every status past the first gap
    # read the WRONG animation entry — the owner's "incorrect animations".
    # Measured in the shipped tools/chara_anim_infos.json:
    #   DA2.ANM  entries=45  idx 0..51  MISSING idx 21..27
    #   KAU2.ANM entries=34  idx 0..44  MISSING idx 19..29
    # The rows themselves PROVE the game's array is dense — their own recorded
    # source addresses advance by exactly 16 bytes per idx unit across each gap:
    #   DA2  idx=20 @MAP7_S03.BIN 0x800EA720 -> idx=28 @0x800EA7A0
    #        delta 0x80 = 128 B = 8 rows * 16, idx delta 8
    #   KAU2 idx=18 @0x800EADA0             -> idx=30 @0x800EAE60
    #        delta 0xC0 = 192 B = 12 rows * 16, idx delta 12
    # (s_AnimInfo is 16 bytes — include/bodyprog/chara/anim.h:27-41.) So a
    # missing idx is a TRANSCRIPTION GAP, not a hole in the game; the gaps are
    # filled verbatim from the overlay binary at the address the surviving
    # rows themselves record (tableVA + idx*16).
    BIN_VA_BASE = 0x800C9578   # the overlay load base (the repo's own law)
    RIP_ROOTS = [os.environ.get("SH1_RIP") or "",
                 os.path.join(HERE, "..", "..", "rip"),
                 os.path.join(HERE, "..", "game-rip"),
                 os.path.join(HERE, "..", "rip")]
    _bin_cache = {}

    def _overlay_bin(name):
        if name in _bin_cache:
            return _bin_cache[name]
        data = None
        for root in RIP_ROOTS:
            if not root:
                continue
            f = os.path.join(root, "VIN", name)
            if os.path.exists(f):
                data = open(f, "rb").read()
                break
        _bin_cache[name] = data
        return data

    def _table_va(entry):
        """(binName, arrayBaseVA) from the surviving rows' own srcLine."""
        best = None
        for r in (entry.get("subAnims") or []):
            m = re.match(r"([A-Za-z0-9_]+\.BIN)@(0x[0-9A-Fa-f]+)",
                         str(r.get("srcLine") or ""))
            if not m:
                continue
            va = int(m.group(2), 16) - int(r.get("idx", 0) or 0) * 16
            if best is None or va < best[1]:
                best = (m.group(1), va)
        return best

    def _fill_gaps(entry, rows):
        """The rows indexed 0..max(idx); returns (rows, ok)."""
        by_idx = {}
        for r in rows:
            by_idx[int(r.get("idx", 0) or 0)] = r
        top = max(by_idx)
        missing = [i for i in range(top + 1) if i not in by_idx]
        if not missing:
            return [by_idx[i] for i in range(top + 1)], True
        tv = _table_va(entry)
        if not tv:
            return [by_idx[i] for i in sorted(by_idx)], False
        binname, base = tv
        data = _overlay_bin(binname)
        if data is None:
            return [by_idx[i] for i in sorted(by_idx)], False
        for i in missing:
            o = base + i * 16 - BIN_VA_BASE
            if o < 0 or o + 16 > len(data):
                return [by_idx[i] for i in sorted(by_idx)], False
            raw = data[o:o + 16]
            fn = int.from_bytes(raw[0:4], "little")
            link = raw[6]
            dur = int.from_bytes(raw[8:12], "little")
            k0 = int.from_bytes(raw[12:14], "little", signed=True)
            k1 = int.from_bytes(raw[14:16], "little", signed=True)
            pb = {0x80044CA4: "Anim_BlendLinear",
                  0x80044B38: "Anim_PlayLoop",
                  0x800449F0: "Anim_PlayOnce"}.get(fn, "Anim_PlayLoop")
            by_idx[i] = {
                "idx": i,
                "name": "%d/%s" % (i, "true" if (i & 1) else "false"),
                "playback": pb,
                "linkStatus": "NO_VALUE" if link == 255 else str(link),
                "rate": (dur / 4096.0) if dur else 0.0,
                "kfStart": None if k0 < 0 else k0, "kfEnd": k1,
                "srcLine": "%s@0x%08X (W162 gap fill, verbatim)"
                           % (binname, base + i * 16),
                "_binLink": link,
            }
        return [by_idx[i] for i in range(top + 1)], True

    # the hand-corrected tables (the W119 law; the registry rows first)
    registry.append(("BloodyLisa", "NPC_BLOODY_LISA_ANIM_INFOS", 4))
    registry.append(("Lisa", "NPC_LISA_ANIM_INFOS", 36))
    for anm_name, entry in sorted(d["anims"].items()):
        charas = entry.get("charas") or []
        rows = entry.get("subAnims") or []
        if not charas or not rows:
            continue
        # W162: every row at its OWN idx, the transcription gaps filled
        # verbatim from the overlay binary.
        rows, _gapok = _fill_gaps(entry, rows)
        if not _gapok:
            log.warning("%s: the anim-info transcription gaps could NOT be "
                        "filled (no overlay BIN staged) — the rows stay packed "
                        "in list order and every status past the first gap "
                        "reads the WRONG entry",
                        entry.get("animInfoTable"))
        # build the name -> packed status map (for linkStatus resolution).
        # EVERY row contributes — the old map kept only numeric-suffix
        # names, so a link like 'AlessaAnim_Kneel/true' or '1/true' was
        # never found and fell back to the row's own status (a blend row
        # linked to its own FALSE half -> the NPC froze on the blend pose).
        name_to_status = {}
        for r in rows:
            name_to_status[r.get("name", "")] = packed_status(r)
        # W170-B: the seven tables CAT/CLD2/DOG/FAT/JACK/MTH/SLT are
        # RESTORED (the follow-up the old comment promised): their JSON
        # transcriptions dropped the engine arrays' NULL-playback rows
        # (the Still/false spacer at position 1; CLD2 also Anim_6/true
        # and Anim_16/true), so every emitted row sat one-or-more
        # positions off its packed status and links were kept as
        # self-links. The JSON now carries those rows verbatim from the
        # overlay BINs, idx is the engine position, and the name map
        # below applies to them like every other table — the old
        # NO_VALUE special case is gone.
        for ch in charas:
            # Harry: the hand HARRY table; Lisa/BloodyLisa: the W119 hand
            # tables (the row-0 linkStatus corrections) — referenced in the
            # registry but NOT regenerated here
            if ch in ("Harry", "Lisa", "BloodyLisa"):
                continue
            tbl = "NPC_%s_ANIM_INFOS" % ch.upper()
            nrows = len(rows)
            # W221 (R1-A2-F2): emit the FULL animInfoSource note — the old
            # [:60] truncation cut the W185/ROM-decode disclosures mid-word
            # in the shipped header (DA.ANM's 5-of-6 majority vs the
            # map2_s01@0x800CFDEC per-map variant, the VIN .data VA
            # anchors, the NO-ENGINE-TABLE verdicts), destroying exactly
            # the provenance a future auditor/consumer needs where they
            # look for it. Wrap at 76 (the file's own comment width) with
            # the note's newlines folded to spaces; the data rows are
            # UNTOUCHED (comment-only regeneration).
            note = " ".join(str(entry.get("animInfoSource") or
                                entry.get("source") or "transcription").split())
            if not note:
                note = "transcription"
            # C-comment safety: the JSON notes can quote verbatim C
            # comment fragments (CKN.ANM's "'Chicken /** @unused */'")
            # — an embedded */ would TERMINATE the header comment early
            # and leak the rest as code (the W221 build break), and the
            # bare /* trips -Wcomment. Fold both (single pass so the two
            # forms cannot re-create each other): */ -> '* /', /* -> '/ *'.
            note = re.sub(r"\*/|/\*",
                          lambda m: "* /" if m.group(0) == "*/" else "/ *",
                          note)
            import textwrap as _tw
            wrapped = _tw.wrap("(%s)" % note, width=76,
                              break_long_words=True,
                              break_on_hyphens=False) or ["()"]
            out.append("/* %s — %s, %d statuses" % (tbl, anm_name, nrows))
            for _wl in wrapped:
                out.append(" * %s" % _wl)
            out.append(" */")
            out.append("static const AnmInfo %s[] = {" % tbl)
            for r in rows:
                # W170-B: the NO_VALUE spacer's status BYTE in the binary
                # is 255 (NO_VALUE) — emitted as ANM_NO_VALUE (the field
                # is uint8_t, so -1 wraps to the engine's 255 verbatim).
                # The field is never read (Anim_InfoGet is positional,
                # anim.c:202); this keeps the emitted row byte-true.
                # W185: the SAME 255/0 sentinel pair rules every NULL-spacer
                # table (the '<X>Anim_Still/false' + NULL '<X>Anim_Still/true'
                # layout of WRM/BFLU/BOS/ICU/COC/ROD/CLD1/PRS/DEAD/LITL): the
                # ROM's row-0 status byte is 255 and row-1's is 0 - the old
                # idx//2 fallback emitted 0/1 there (ROM-verified across all
                # copies, audit/w185/reports/rom_sweep.md; the field is inert).
                null_spacer = len(rows) > 1 and rows[1].get("playback") == "NULL"
                ri = int(r.get("idx", 0) or 0)
                if r.get("name") == "NO_VALUE" or (null_spacer and ri == 0):
                    status = "ANM_NO_VALUE"
                elif null_spacer and ri == 1:
                    status = "ANIM_STATUS(0, 0)"
                else:
                    status = "ANIM_STATUS(%d, %d)" % packed_status(r)
                pb = PLAYBACK.get(r.get("playback", ""), "anm_play_loop")
                hasvar = 0
                link = r.get("linkStatus", "NO_VALUE")
                if r.get("_binLink") is not None:
                    # W162: a row decoded verbatim from the overlay binary.
                    # The engine's linkStatus IS the packed status byte itself
                    # (include/bodyprog/chara/anim.h:32 `u8 linkStatus;
                    # /** Packed anim status link target. */`), so it is
                    # emitted directly — there is no name to resolve.
                    ls = None if r["_binLink"] == 255 else \
                        (r["_binLink"] >> 1, r["_binLink"] & 1)
                else:
                    ls = link_status(link, name_to_status, anm_name,
                                     r.get("idx", 0))
                links = "ANM_NO_VALUE" if ls is None else \
                    "ANIM_STATUS(%d, %d)" % ls
                rate = r.get("rate", 0.0) or 0.0
                try:
                    ratef = float(rate)
                    dur = "NPCINF_Q12(%sf)" % repr(float(ratef))
                except (TypeError, ValueError):
                    # W217-E3: the variable-duration row — the engine's
                    # variableFunc sets it per-frame (hasVariableDuration=1,
                    # the s_AnimInfo union's fn pointer). The PoC has no
                    # NPC controllers, so the row holds the FROZEN 0.0f
                    # stand-in: anm_timestep_get returns 0 and the pose
                    # stays at its seed. The engine's live values, cited:
                    # the 7714 family (AirScreamer) runs 10-72 kf/s
                    # (air_screamer.c:13142-13148 the per-status arms
                    # 15/30/..., :13198-13199 the default Q12(10.0f));
                    # the 77D0 family is physics-dependent. The corpus
                    # census (driver_semantics charaStates): NO driver
                    # writes an NPC SetState on these charas — the rows
                    # are latent for the DMS walk; the W148 player-side
                    # law does not extend here (no single matched branch
                    # exists for a multi-status controller fn).
                    hasvar = 1
                    dur = "NPCINF_Q12(0.0f)"
                ks = r.get("kfStart")
                kf_s = "ANM_NO_VALUE" if ks is None else str(int(ks))
                # W185: kfEnd None is the transcriber's NO_VALUE marker (the
                # BIRD rows 0/1 form) - emit ANM_NO_VALUE, symmetric with the
                # kfStart law above (ROM: -1, MAP0_S01@0x800CAA98).
                ke = r.get("kfEnd")
                kf_e = "ANM_NO_VALUE" if ke is None else str(int(ke))
                out.append("    { %s, %s, %d, %s, %s, %s, %s }," %
                           (pb, status, hasvar, links, dur, kf_s, kf_e))
            out.append("};")
            out.append("")
            registry.append((ch, tbl, nrows))

    out.append("/* the registry: every staged cutscene chara (the F1 closure —")
    out.append(" * the A5 audit's finding: only BloodyLisa+Lisa were registered) */")
    out.append("static const struct { const char *chara; const AnmInfo *infos; int count; }")
    out.append("ANM_CHARA_NPC_INFOS_ALL[] = {")
    for ch, tbl, n in sorted(registry):
        out.append('    { "%s", %s, %d },' % (ch, tbl, n))
    out.append("    { NULL, NULL, 0 }")
    out.append("};")
    out.append("")
    out.append("#endif /* SH1_ANM_NPC_INFOS_H */")
    open(OUT, "w").write("\n".join(out) + "\n")
    log.info("wrote %s: %d charas", OUT, len(registry))
    for ch, tbl, n in sorted(registry):
        log.debug("%-22s %3d rows", ch, n)

if __name__ == "__main__":
    main()
