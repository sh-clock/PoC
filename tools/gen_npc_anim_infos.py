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
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "src", "sh1_anm_npc_infos.h")

PLAYBACK = {
    "Anim_BlendLinear": "anm_blend_linear",
    "Anim_PlayLoop": "anm_play_loop",
    "Anim_PlayOnce": "anm_play_once",
    "NULL": "NULL",
}

def q12(v):
    return int(round(v * 4096.0))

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

def emit(out, tbl, anm_name, rows, name_to_status, source):
    """one table; a row's place is its status (Anim_InfoGet indexes by it)"""
    out.append("/* %s — %s, %d statuses (%s) */" %
               (tbl, anm_name, len(rows), str(source)[:60].replace("\n", " ")))
    out.append("static const AnmInfo %s[] = {" % tbl)
    for i, r in enumerate(rows):
        st = packed_status(r)
        # (CKN.ANM, DUMMY.ANM: one stub row, no table in the engine)
        assert len(rows) == 1 or r["idx"] == i and st == (i >> 1, i & 1), (tbl, i, r["name"])
        pb = PLAYBACK.get(r.get("playback", ""), "anm_play_loop")
        hasvar = 0
        ls = link_status(r.get("linkStatus", "NO_VALUE"), name_to_status, anm_name, i)
        links = "ANM_NO_VALUE" if ls is None else "ANIM_STATUS(%d, %d)" % ls
        rate = r.get("rate", 0.0) or 0.0
        try:
            dur = "NPCINF_Q12(%sf)" % repr(float(rate))
        except (TypeError, ValueError):
            # the variable-duration row (the engine's fn sets it
            # per-frame; hasVariableDuration=1, the neutral constant)
            hasvar = 1
            dur = "NPCINF_Q12(0.0f)"
        ks = r.get("kfStart")
        kf_s = "ANM_NO_VALUE" if ks is None else str(int(ks))
        kf_e = str(int(r.get("kfEnd", 0) or 0))
        out.append("    { %s, ANIM_STATUS(%d, %d), %d, %s, %s, %s, %s }," %
                   (pb, *st, hasvar, links, dur, kf_s, kf_e))
    out.append("};")
    out.append("")

def main():
    d = json.load(open(os.path.join(HERE, "chara_anim_infos.json")))
    out = []
    out.append("/* sh1_anm_npc_infos.h — GENERATED by tools/gen_npc_anim_infos.py")
    out.append(" * (W124-A5/F1).  The per-chara NPC anim-info tables (the")
    out.append(" * engine's Anim_InfoGet law, anim.c:181-203; the same rows the")
    out.append(" * ripper's chara_anim_infos.json carries).  Do not hand-edit.")
    out.append(" */")
    out.append("#ifndef SH1_ANM_NPC_INFOS_H")
    out.append("#define SH1_ANM_NPC_INFOS_H")
    out.append("")
    out.append("/* sh1_anm.c's AnmInfo + ANIM_STATUS/ANIM_Q12/ANIM_NO_VALUE laws */")
    out.append("#define NPCINF_Q12(v) ((int32_t)((v) * 4096.0f))   /* Q12() truncates; a rate may be negative */")
    out.append("")

    registry = []
    # the hand-corrected tables (the W119 law; the registry rows first)
    registry.append(("BloodyLisa", "NPC_BLOODY_LISA_ANIM_INFOS", 4, None))
    registry.append(("Lisa", "NPC_LISA_ANIM_INFOS", 36, None))
    for anm_name, entry in sorted(d["anims"].items()):
        charas = entry.get("charas") or []
        rows = entry.get("subAnims") or []
        if not charas or not rows:
            continue
        # build the name -> packed status map (for linkStatus resolution).
        # EVERY row contributes — the old map kept only numeric-suffix
        # names, so a link like 'AlessaAnim_Kneel/true' or '1/true' was
        # never found and fell back to the row's own status (a blend row
        # linked to its own FALSE half -> the NPC froze on the blend pose).
        name_to_status = {}
        for r in rows:
            name_to_status[r.get("name", "")] = packed_status(r)
        for ch in charas:
            # Harry: the hand HARRY table; Lisa/BloodyLisa: the W119 hand
            # tables (the row-0 linkStatus corrections) — referenced in the
            # registry but NOT regenerated here
            if ch in ("Harry", "Lisa", "BloodyLisa"):
                continue
            tbl = "NPC_%s_ANIM_INFOS" % ch.upper()
            own = (entry.get("charaRows") or {}).get(ch)
            emit(out, tbl, anm_name, own or rows, name_to_status,
                 "the overlays' own rows, tools/restore_chara_anim_infos.py" if own else entry.get("animInfoSource"))
            registry.append((ch, tbl, len(own or rows), None))
            # W137: an overlay whose table differs in some rows
            for ov, diff in sorted((entry.get("overlayRows") or {}).items() if not own else []):
                at = {r["idx"]: r for r in diff}
                emit(out, "%s_%s" % (tbl, ov), anm_name, [at.get(r["idx"], r) for r in rows],
                     name_to_status, "as %s has it" % ov)
                registry.append((ch, "%s_%s" % (tbl, ov), len(rows), ov))

    out.append("/* the registry: every staged cutscene chara (the F1 closure —")
    out.append(" * the A5 audit's finding: only BloodyLisa+Lisa were registered) */")
    out.append("/* overlay: the map whose own table this is (NULL = every other one) */")
    out.append("static const struct { const char *chara; const AnmInfo *infos; int count; const char *overlay; }")
    out.append("ANM_CHARA_NPC_INFOS_ALL[] = {")
    registry.sort(key=lambda r: (r[0], r[3] is None, r[1]))
    for ch, tbl, n, ov in registry:
        out.append('    { "%s", %s, %d, %s },' % (ch, tbl, n, '"%s"' % ov if ov else "NULL"))
    out.append("    { NULL, NULL, 0, NULL }")
    out.append("};")
    out.append("")
    out.append("#endif /* SH1_ANM_NPC_INFOS_H */")
    open(OUT, "w").write("\n".join(out) + "\n")
    print("wrote %s: %d charas" % (OUT, len(registry)))
    for ch, tbl, n, ov in registry:
        print("  %-22s %3d rows %s" % (ch, n, ov or ""))

if __name__ == "__main__":
    main()
