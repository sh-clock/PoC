#!/usr/bin/env bash
# stage_game_rip.sh — W114-R1: stage the FULL game rip from the CDN.
#
# THE USER LAW: "You need to make the github worker build the glbs into the
# zip with the latest tools from the original files rather than just
# inputting them in yourself!" — the CI GLB factory (poc.yml :: glb-factory)
# needs the ORIGINAL disc files staged locally before the converters run;
# this script is that stager.
#
# The disc layout it stages is ENGINE LAW, not a convention:
#   * g_FilePaths (src/main/file_info.c:25-43) — \1ST\ \ANIM\ \BG\ \CHARA\
#     \ITEM\ \MISC\ \SND\ \TEST\ \TIM\ \VIN\ \XA\; the rip carries all but
#     MISC/TEST (dev files, not in the published rip) + the SLUS_007.07
#     boot image (the file table is "Generated from SLUS-00707 (NTAC 1.1)",
#     include/main/file_table.USA.inc:1).
#   * The CDN dir listing (?dir=%2Fsh1%2F<DIR>) is an HTML index; every file
#     row is fetched with the single-file pattern
#     ?path=%2Fsh1%2F<DIR>%2F<NAME>&download=1.
#
# Usage:
#   stage_game_rip.sh DEST [DIR ...]
#     DEST          the rip root to build (1ST/ BG/ ... created inside)
#     DIR ...       the disc dirs to stage (default: ALL of
#                   1ST ANIM BG CHARA ITEM SND TIM VIN XA)
#                   pass --no-slus anywhere to skip the SLUS_007.07 boot file
#
# Environment:
#   SH1_CDN_BASE   CDN base (default https://cdn.storage-index.workers.dev)
#   SH1_CDN_PAR    parallel fetchers (default 16)
#   SH1_CDN_ROOT   CDN sub-root (default sh1)
#
# Fetch law: parallel curl (xargs -P16), retry x3 per file, EVERY manifest
# entry re-verified size>0 on disk after the run; any failure aborts LOUDLY
# with the full missing list (the owner's word: no files are missing on the
# CDN — a miss is a real incident, never a silent skip).
set -euo pipefail

usage() { echo "usage: stage_game_rip.sh DEST [DIR ...] (--no-slus to skip the boot file)" >&2; }
[ $# -ge 1 ] || { usage; exit 2; }
DEST="$1"; shift
DIRS=()
NO_SLUS=0
for a in "$@"; do
  if [ "$a" = "--no-slus" ]; then NO_SLUS=1; else DIRS+=("$a"); fi
done
[ ${#DIRS[@]} -gt 0 ] || DIRS=(1ST ANIM BG CHARA ITEM SND TIM VIN XA)

CDN="${SH1_CDN_BASE:-https://cdn.storage-index.workers.dev}"
ROOT="${SH1_CDN_ROOT:-sh1}"
PAR="${SH1_CDN_PAR:-16}"

log()  { echo "stage_game_rip: $*"; }
die()  { echo "stage_game_rip: FATAL: $*" >&2; exit 1; }

command -v curl >/dev/null    || die "curl not found"
command -v python3 >/dev/null || die "python3 not found (the CDN listing parser)"

mkdir -p "$DEST"
MANIFEST="$(mktemp -t sh1_stage.XXXXXX.tsv)"
trap 'rm -f "$MANIFEST"' EXIT

urlenc() {  # urlenc STRING -> percent-encoded path segment list
  printf '%s' "$1" | python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.stdin.read(), safe=""))'
}

# ---- 1. the fetch manifest (dir <TAB> encoded-path <TAB> filename) -------
# Listing rows look like:
#   [   ] 17-Oct-2026 00:07  16.5K    <a href="/?path=%2Fsh1%2FBG%2FAPU0000.IPD&download=0">APU0000.IPD</a>
# Size suffixes run B/K/M/G — the plain-B rows (small files) are exactly the
# ones a naive [KMGT] regex drops, quietly "losing" files; this parser is
# suffix-complete on purpose.
for d in "${DIRS[@]}"; do
  enc_dir="$(urlenc "$ROOT/$d")"
  listing="$(mktemp -t sh1_listing.XXXXXX.html)"
  if ! curl -fsSL --max-time 120 "$CDN/?dir=$enc_dir" -o "$listing"; then
    die "cannot fetch the CDN listing for $d/"
  fi
  python3 - "$d" "$listing" >> "$MANIFEST" <<'PY' || die "$d/ listing parse failed"
import re, sys
d, path = sys.argv[1], sys.argv[2]
html = open(path, encoding="utf-8", errors="replace").read()
rows = re.findall(
    r'\[   \] \S+ +\S+ +([\d.]+)([KMGTB]?)\s*<a href="/\?path=([^"]+)">([^<]+)</a>',
    html)
if not rows:
    sys.stderr.write(f"stage_game_rip: FATAL: the {d}/ listing parsed to "
                     f"ZERO file rows — CDN listing format changed?\n")
    sys.exit(1)
for _size, _u, enc, name in rows:
    sys.stdout.write(f"{d}\t{enc}\t{name}\n")
PY
  rm -f "$listing"
done
TOTAL=$(wc -l < "$MANIFEST")
log "manifest: $TOTAL file(s) across ${DIRS[*]}"

# ---- 2. parallel fetch: xargs -P$PAR, retry x3 per file, size>0 required --
fetch_one() {
  local d="$1" enc="$2" name="$3" out attempt
  out="$DEST/$d/$name"
  mkdir -p "$DEST/$d"
  for attempt in 1 2 3; do
    if curl -fsSL --max-time 600 -o "$out.tmp" "$CDN/?path=$enc&download=1"; then
      if [ -s "$out.tmp" ]; then
        mv -f "$out.tmp" "$out"
        return 0
      fi
      echo "EMPTY $d/$name (attempt $attempt)" >&2
    else
      echo "FAIL  $d/$name (attempt $attempt)" >&2
    fi
    rm -f "$out.tmp"
    [ "$attempt" -lt 3 ] && sleep $((attempt * 2))
  done
  echo "MISSING $d/$name" >&2
  return 1
}
export -f fetch_one
export CDN DEST
xargs -P "$PAR" -n 3 bash -c 'fetch_one "$@"' _ < "$MANIFEST" \
  >/dev/null 2> "$MANIFEST.err" || true

# ---- 3. verify EVERY manifest entry landed with size>0 --------------------
MISSING=()
while IFS=$'\t' read -r d enc name; do
  [ -s "$DEST/$d/$name" ] || MISSING+=("$d/$name")
done < "$MANIFEST"
[ -s "$MANIFEST.err" ] && grep -E '^(MISSING|EMPTY|FAIL)' "$MANIFEST.err" >&2 || true

# the boot image (the file table's own source; the converters never read it,
# the census does) — a soft attempt: its absence downgrades the census note.
# NOTE the file-path law: the worker's ?path= wants the LEADING %2F (the
# dir listings' own hrefs carry it: /?path=%2Fsh1%2F...); without it the
# fetch 400s.
BOOT=""
if [ "$NO_SLUS" -eq 0 ]; then
  if curl -fsSL --max-time 120 -o "$DEST/SLUS_007.07" \
       "$CDN/?path=%2F$(urlenc "$ROOT")%2FSLUS_007.07&download=1" 2>/dev/null \
       && [ -s "$DEST/SLUS_007.07" ]; then
    BOOT="SLUS_007.07"
  else
    log "NOTE: SLUS_007.07 not staged (no converter consumes it; the rip census will report it absent)"
  fi
fi

if [ "${#MISSING[@]}" -gt 0 ]; then
  {
    echo "stage_game_rip: FATAL: ${#MISSING[@]} of $TOTAL file(s) FAILED to stage (3 attempts each):"
    printf '  %s\n' "${MISSING[@]}"
    echo "The disc law is the decomp file table (file_table.USA.inc, 2074"
    echo "rows, \"Generated from SLUS-00707\"; g_FilePaths file_info.c:25-43)"
    echo "— the CDN carries every non-zero-size row; a miss here is a CDN"
    echo "incident, never a silent skip."
  } >&2
  exit 1
fi

# ---- 4. the staging census (the converter's own census is the law) -------
for d in "${DIRS[@]}"; do
  log "staged $DEST/$d: $(ls -1 "$DEST/$d" 2>/dev/null | wc -l) file(s)"
done
log "OK: $TOTAL file(s) staged into $DEST${BOOT:+ (+ $BOOT)} — the rip is ready for the converters"
