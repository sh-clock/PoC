#!/usr/bin/env python3
"""weapon_anm_test.py — W135-A3 (RC-4): the WEAPON ANM region gate
(statuses 56..75, kf 568..675 — the FS_BUFFER_12 block).

THE LAWS (the ground truth, PoC/docs/cutscene_map/A3_anm_chara.md §2.1(d)
+ §3.2 + RC-4; the decomp verbatim):
  GameFs_WeaponInfoUpdate (player_control.c:8306-8468) — per equipped
  weapon the switch (:8317-8406) sets relAnimInfoIdx (the row offset into
  HARRY_WEAPON_ANIM_INFOS, weapon_anim_data.c:17-189 — 150 rows, 11
  AttackType sections), the copy loop (:8409-8412)
      for (i = 56; i < 76; i++)
          HARRY_BASE_ANIM_INFOS[i] = HARRY_WEAPON_ANIM_INFOS[(i-56)+relAnimInfoIdx];
  overwrites the table's 20 slots, and the Fs_QueueStartRead(FILE_ANIM_
  HB_WEP*_ANM, FS_BUFFER_12) sites (:8427-8464) read the weapon file's
  raw keyframes into the buffer = global kf 568 (FS_BUFFER_12 -
  FS_BUFFER_0 = 89012 = dataOffset + 568*156, fs_queue.h:23; the region
  ends at FS_BUFFER_4's 676 — 108 rows). NO cutscene driver fires these
  statuses (the A3 census: "none known, but gameplay attacks do") — the
  equip/attack events are gameplay input; the port's arming surface is
  the GameFs_WeaponInfoUpdate twin (--anm-weapon, the same copy + the
  same FS_BUFFER_12 assign).

THIS GATE (all must pass; a missing local corpus/decomp SKIPs):
  1. THE CENSUS (the decomp side): weapon_anim_data.c's 150 rows parse
     into the 11 AttackType sections; each section's offset MUST equal
     the switch's relAnimInfoIdx (player_control.c:8323-8406) — Axe 0,
     Hammer 10, SteelPipe 20, KitchenKnife 30, Katana 40, Chainsaw 50,
     RockDrill 64, Handgun 78, HuntingRifle 96, Shotgun 114,
     HyperBlaster 132. [the section/offset law]
  2. THE FACTORY: HERO rebuilt from the fresh rip (the primary's own
     command; ~6 min, cached under /tmp keyed on the factory+header
     md5s): every HB_WEP* file's row set emits into the DEDICATED
     animations[] field ("<STEM>_st<animIdx>_<playback>" — the W118
     namespace; animIdx 28..36) with the EXACT per-file counts from the
     decomp parse under the emission law (kf-bounded rows, rate > 0 —
     the W113 blend/rate-0 classes skip; Hammer AND SteelPipe both emit
     under HB_WEP2, player_control.c:8340-8357's shared case); the raw
     payload stays byte-exact in extras.chara.mapAnims (the W110-C dual
     law); mapAnimClipsRowless is now EMPTY for the WEP files (HB_WEPAL
     stays rowless — no load site, the A3 Q-4). [the owner's #1 law]
  3. THE RUNTIME DISPATCH: a headless boot (--anm-weapon Handgun +
     --anm-status 57, the CLI twin of the equip+attack events) arms the
     20 rows at slots 56..75 + assigns the FS_BUFFER_12 mirror (91 kf
     at global 568); the FOGPOC_ANM_TRACE two-pass line shows
     row[57] ONCE kf 570..579 and the live kf runs 570..579 — the
     weapon block's OWN bytes (the pre-W135 law clamped kfs 568..675 to
     the base file's last kf 567 — the frozen-base-tail RC-4 class);
     the status resolves the chara GLB's own animations[] clip
     (HB_WEP4_st28_once). The unarmed boot (--anm-status 57 alone)
     refuses loudly (the engine's uncopied-gap law); an unknown weapon
     rejects loudly. [the mechanism plays]
  4. THE REGISTRY: tools/gen_map_anim_infos.py regenerates
     src/sh1_anm_map_infos.h byte-identically, and the generated weapon
     table + registry == the decomp rows verbatim (150 rows + the 11
     AttackType bindings). [the generated-source gate]

Usage: python3 tools/tests/weapon_anm_test.py [BIN]
Env overrides: HERO_GLB (a prebuilt HERO — skips the factory build),
DECOMP, RIP (the sh1_assets root), ROOM_GLB (a bootable room GLB).
"""
import base64
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BIN = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "fog_poc")
DECOMP = os.environ.get("DECOMP", "/home/z/my-project/silent-hill-decomp")
RIP = os.environ.get("RIP", "/home/z/my-project/sh1_assets")
ROOM_GLB = os.environ.get("ROOM_GLB",
                          "/home/z/my-project/repos/nurse1e2e/ERFBFC.glb")
ILM2GLTF = os.path.join(REPO, "tools", "ilm2gltf.py")
GENMAP = os.path.join(REPO, "tools", "gen_map_anim_infos.py")
HDR = os.path.join(REPO, "src", "sh1_anm_map_infos.h")
CACHE_DIR = os.environ.get("W135A3_CACHE", "/tmp/w135a3")
BUILD_TIMEOUT = int(os.environ.get("W135A3_BUILD_TIMEOUT", "900"))

failures = []


def check(tag, ok, detail=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", tag,
                         (" — %s" % detail) if detail and not ok else ""))
    if not ok:
        failures.append(tag)
    return ok


def skip(reason):
    print("[SKIP] %s" % reason)
    sys.exit(0)


# ---------------------------------------------------------------- gates
if not os.path.isfile(BIN):
    skip("no built binary %s (run make)" % BIN)
if not os.path.isdir(DECOMP):
    skip("no decomp at %s" % DECOMP)
if not os.path.isdir(RIP):
    skip("no rip at %s" % RIP)

WAD = os.path.join(DECOMP, "src", "bodyprog", "player", "weapon_anim_data.c")
PC = os.path.join(DECOMP, "src", "bodyprog", "player", "player_control.c")
if not os.path.isfile(WAD) or not os.path.isfile(PC):
    skip("the decomp sources are missing (weapon_anim_data.c/player_control.c)")

# ---- 1. THE CENSUS (weapon_anim_data.c + the GameFs_WeaponInfoUpdate switch)
REL_ANIM_INFO_IDX = {          # player_control.c:8323-8406 (verbatim)
    "AttackType_KitchenKnife": 30, "AttackType_Axe": 0,
    "AttackType_Hammer": 10, "AttackType_SteelPipe": 20,
    "AttackType_Chainsaw": 50, "AttackType_RockDrill": 64,
    "AttackType_Katana": 40, "AttackType_Handgun": 78,
    "AttackType_HuntingRifle": 96, "AttackType_Shotgun": 114,
    "AttackType_HyperBlaster": 132,
}
WEP_FILES = {                 # the Fs_QueueStartRead sites :8427-8464
    "AttackType_KitchenKnife": "HB_WEP3", "AttackType_Axe": "HB_WEP1",
    "AttackType_Hammer": "HB_WEP2", "AttackType_SteelPipe": "HB_WEP2",
    "AttackType_Chainsaw": "HB_WEP6", "AttackType_RockDrill": "HB_WEP8",
    "AttackType_Katana": "HB_WEP9", "AttackType_Handgun": "HB_WEP4",
    "AttackType_HuntingRifle": "HB_WEP51", "AttackType_Shotgun": "HB_WEP52",
    "AttackType_HyperBlaster": "HB_WEP53",
}
# the engine's own switch-order cites (the emission order proof)
SWITCH_CITES = {
    "AttackType_KitchenKnife": "8323-8328", "AttackType_Axe": "8333-8338",
    "AttackType_Hammer": "8345-8348", "AttackType_SteelPipe": "8350-8353",
    "AttackType_Chainsaw": "8359-8364", "AttackType_RockDrill": "8366-8371",
    "AttackType_Katana": "8373-8378", "AttackType_Handgun": "8380-8385",
    "AttackType_HuntingRifle": "8387-8392", "AttackType_Shotgun": "8394-8399",
    "AttackType_HyperBlaster": "8401-8406",
}

ROW_RE = re.compile(
    r"^\s*(?:/\*.*?\*/\s*)?"                     # the /* N */ index comment
    r"\{\s*(Anim_\w+)\s*,\s*ANIM_STATUS\s*\(\s*(\d+)\s*,\s*(true|false)\s*\)"
    r"\s*,\s*(true|false)\s*,\s*(?:ANIM_STATUS\s*\(\s*(\d+)\s*,\s*(?:true|false)\s*\)|NO_VALUE)"
    r"\s*,\s*\{\s*Q12\s*\(\s*(-?[\d.]+)f?\s*\)\s*\}\s*,"
    r"\s*(NO_VALUE|-?\d+)\s*,\s*(NO_VALUE|-?\d+)\s*\}\s*,?\s*$")


def parse_weapon_rows():
    """The 150 HARRY_WEAPON_ANIM_INFOS rows + the AttackType sections."""
    txt = open(WAD, "r", errors="replace").read()
    m = re.search(r"const s_AnimInfo HARRY_WEAPON_ANIM_INFOS\[\] = \{(.*?)\n\};",
                  txt, re.S)
    if not m:
        return None, None, "HARRY_WEAPON_ANIM_INFOS not found"
    rows, sections = [], []
    for line in m.group(1).splitlines():
        sec = re.match(r"\s*/\*\s*`?(AttackType_\w+)`?\s*\*/\s*$", line)
        if sec:
            sections.append((sec.group(1), len(rows)))
            continue
        rm = ROW_RE.match(line)
        if rm:
            rows.append({
                "playback": rm.group(1),
                "status": int(rm.group(2)), "active": rm.group(3) == "true",
                "rate": float(rm.group(6)),
                "kfStart": rm.group(7), "kfEnd": rm.group(8)})
    return rows, sections, None


rows, sections, err = parse_weapon_rows()
if err:
    skip("weapon_anim_data.c parse failed: %s" % err)
check("census: 150 HARRY_WEAPON_ANIM_INFOS rows", len(rows) == 150,
      "got %d" % len(rows))
sec_of = dict(sections)
check("census: 11 AttackType sections", len(sections) == 11,
      "got %d" % len(sections))
off_ok = all(sec_of.get(a, -1) == o for a, o in REL_ANIM_INFO_IDX.items())
check("census: section offsets == relAnimInfoIdx (player_control.c:8323-8406)",
      off_ok, "sections %r" % (sections,))
own = {}
for si, (atk, off) in enumerate(sections):
    end = sections[si + 1][1] if si + 1 < len(sections) else len(rows)
    own[atk] = (off, end - off)
check("census: own row counts (Axe..HyperBlaster 10/10/10/10/10/14/14/18/18/18/18)",
      [own[a][1] for a in sorted(own)] ==
      [10, 14, 18, 10, 10, 10, 18, 10, 18, 10, 18]
      or sorted(own.values()) == sorted(
          [(0, 10), (10, 10), (20, 10), (30, 10), (40, 10), (50, 14),
           (64, 14), (78, 18), (96, 18), (114, 18), (132, 18)]),
      "own %r" % (own,))
# the emission law's expected per-file clip counts (the W127/W113 filter:
# kf-bounded rows with rate > 0; the /false blend rows carry NO_VALUE kfStart)
def clip_rows(atk):
    off, cnt = own[atk]
    out = []
    for r in rows[off:off + cnt]:
        if r["kfStart"] == "NO_VALUE" or r["kfEnd"] == "NO_VALUE":
            continue
        if r["rate"] <= 0 or int(r["kfEnd"]) < int(r["kfStart"]):
            continue
        out.append(r)
    return out


exp_per_file = {}
for atk, stem in WEP_FILES.items():
    exp_per_file.setdefault(stem + ".ANM", 0)
    exp_per_file[stem + ".ANM"] += len(clip_rows(atk))
check("census: the decomp clip counts per file (Axe 4 / HB_WEP2 8 / ... 56 total)",
      exp_per_file == {
          "HB_WEP1.ANM": 4, "HB_WEP2.ANM": 8, "HB_WEP3.ANM": 4,
          "HB_WEP4.ANM": 6, "HB_WEP6.ANM": 6, "HB_WEP8.ANM": 6,
          "HB_WEP9.ANM": 4, "HB_WEP51.ANM": 6, "HB_WEP52.ANM": 6,
          "HB_WEP53.ANM": 6} and sum(exp_per_file.values()) == 56,
      "exp %r" % (exp_per_file,))

# every weapon row's authored kf range lies in the region 568..675 AND
# inside its own file's rows (the FS_BUFFER_12 layout law)
KFD = 156
region_ok = True
for atk, stem in WEP_FILES.items():
    ripf = os.path.join(RIP, "ANIM_FULL", stem + ".ANM")
    if not os.path.isfile(ripf):
        skip("the rip misses %s" % ripf)
    nrows = os.path.getsize(ripf) // KFD
    for r in clip_rows(atk):
        ks, ke = int(r["kfStart"]), int(r["kfEnd"])
        if not (568 <= ks and ke < 676):
            region_ok = False
        if ke - 568 + 1 > nrows:     # the end+1 PlayOnce sample (B2-F1)
            region_ok = False
check("census: every weapon row's kf range inside the 568..675 region and "
      "its own file's rows", region_ok)

# ---- 4a. THE REGISTRY (the generator's own gate — run it, diff the header)
env = dict(os.environ)
env["SH1_DECOMP"] = DECOMP
cur_hdr = open(HDR, "rb").read()
p = subprocess.run([sys.executable, GENMAP], capture_output=True, text=True,
                   env=env, timeout=120)
new_hdr = open(HDR, "rb").read() if os.path.isfile(HDR) else b""
check("registry: gen_map_anim_infos.py exits 0", p.returncode == 0,
      p.stderr[-300:] if p.returncode else "")
check("registry: the regenerated header is byte-identical (the committed "
      "header == the decomp rows)", new_hdr == cur_hdr,
      "the regenerated header differs — regenerate + commit")
txt_hdr = new_hdr.decode("utf-8", errors="replace")
wm = re.search(r"static const AnmInfo MI_WEAPON_INFOS\[\] = \{\n(.*?)\n\};",
               txt_hdr, re.S)


def split_fields(src):
    """Depth-0 comma split (ANIM_STATUS(...)/ANM_Q12(...) carry commas) —
    the same splitter gen_map_anim_infos.py's conv_row carries."""
    fields, depth, cur = [], 0, ""
    for ch in src:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    return [f.strip() for f in fields]


gen_rows = []
for line in (wm.group(1).splitlines() if wm else []):
    rm = re.match(r"^\s*\{(.*)\},?\s*$", line)
    if not rm:
        continue
    fs = split_fields(rm.group(1))
    if len(fs) == 7:
        gen_rows.append(fs)
# the verbatim row law: the generated rows' (playback, status, rate, kf pair)
# must equal the decomp's own, position by position
hdr_row_ok = len(gen_rows) == 150
if hdr_row_ok:
    for i, fs in enumerate(gen_rows):
        pb = {"anm_blend_linear": "Anim_BlendLinear",
              "anm_play_once": "Anim_PlayOnce",
              "anm_play_loop": "Anim_PlayLoop"}[fs[0]]
        st = int(re.search(r"ANIM_STATUS\((\d+),", fs[1]).group(1))
        rate = float(re.search(r"ANM_Q12\(([^)]*)\)", fs[4]).group(1).rstrip("f"))
        ks = fs[5] if fs[5] == "ANM_NO_VALUE" else int(fs[5])
        ke = fs[6] if fs[6] == "ANM_NO_VALUE" else int(fs[6])
        d = rows[i]
        if (pb != d["playback"] or st != d["status"] or rate != d["rate"]
                or (ks == "ANM_NO_VALUE") != (d["kfStart"] == "NO_VALUE")
                or (ks != "ANM_NO_VALUE" and ks != int(d["kfStart"]))
                or (ke == "ANM_NO_VALUE") != (d["kfEnd"] == "NO_VALUE")
                or (ke != "ANM_NO_VALUE" and ke != int(d["kfEnd"]))):
            hdr_row_ok = False
            break
check("registry: the header's MI_WEAPON_INFOS rows == weapon_anim_data.c "
      "verbatim (150 rows)", hdr_row_ok)
reg_rows = re.findall(
    r'\{ "(AttackType_\w+)", "(HB_WEP\w+\.ANM)", &MI_WEAPON_INFOS\[(\d+)\], '
    r'(\d+), (\d+) \}', txt_hdr)
reg_ok = len(reg_rows) == 11 and all(
    atk in REL_ANIM_INFO_IDX and f == WEP_FILES[atk] + ".ANM"
    and int(o) == REL_ANIM_INFO_IDX[atk] and int(c) == own[atk][1]
    for atk, f, o, c in [(a, b, d, e) for a, b, _x, d, e in reg_rows])
check("registry: the 11 AttackType bindings (file + rowOffset + own count) "
      "== player_control.c:8323-8464", reg_ok, "got %r" % (reg_rows,))

# ---- 2. THE FACTORY (HERO from the fresh rip, cached under /tmp)
hero = os.environ.get("HERO_GLB", "")
need_build = True
if hero and os.path.isfile(hero):
    need_build = False
else:
    hero = os.path.join(CACHE_DIR, "HERO.glb")
    stamp = os.path.join(CACHE_DIR, "HERO.stamp")
    key = hashlib.md5(open(ILM2GLTF, "rb").read()).hexdigest()[:16] + \
        hashlib.md5(open(HDR, "rb").read()).hexdigest()[:16]
    if os.path.isfile(hero) and os.path.isfile(stamp) and \
            open(stamp).read().strip() == key:
        need_build = False
    else:
        os.makedirs(CACHE_DIR, exist_ok=True)
        cmd = [sys.executable, ILM2GLTF,
               "--chara", "Harry",
               "--ilm", os.path.join(RIP, "CHARA", "HERO.ILM"),
               "--tim", os.path.join(RIP, "CHARA", "HERO.TIM"),
               "--anm", os.path.join(RIP, "ANIM", "HB_BASE.ANM"),
               "--out", hero,
               "--json-out", os.path.join(CACHE_DIR, "hero_report.json")]
        env2 = dict(os.environ)
        env2["SH1_DECOMP"] = DECOMP
        print("[build] HERO from the fresh rip (~6 min): %s" % " ".join(cmd[2:8]))
        p = subprocess.run(cmd, capture_output=True, text=True, env=env2,
                           timeout=BUILD_TIMEOUT)
        if p.returncode != 0:
            check("factory: ilm2gltf HERO build", False,
                  (p.stderr or p.stdout or "")[-500:])
            need_build = False
        else:
            open(stamp, "w").write(key)

if not os.path.isfile(hero):
    skip("no HERO GLB to gate (the build was skipped/failed)")

data = open(hero, "rb").read()
jlen, = struct.unpack("<I", data[12:16])
js = json.loads(data[20:20 + jlen])
anims = js.get("animations", [])
wep_clips = [a for a in anims if a["name"].startswith("HB_WEP")]
per_file = {}
for a in wep_clips:
    fn = a["extras"]["SH1X"]["mapRow"]["file"]
    per_file[fn] = per_file.get(fn, 0) + 1
check("factory: the per-file weapon clip counts == the decomp census",
      per_file == exp_per_file, "GLB %r vs decomp %r" % (per_file, exp_per_file))
check("factory: 56 weapon clips in the dedicated animations[] field",
      len(wep_clips) == 56, "got %d" % len(wep_clips))
# the name law: <STEM>_st<animIdx>_<pb>, animIdx in 28..36
names_ok = all(re.match(r"^HB_WEP\d+_(AL_)?st(2[89]|3[0-6])_(once|loop|blend)$",
                        a["name"]) for a in wep_clips)
check("factory: the clip names follow the W118 <STEM>_ namespace "
      "(animIdx 28..36)", names_ok)
# the Hammer/SteelPipe shared file carries BOTH sets (8 clips, 4+4)
w2 = [a for a in wep_clips if a["extras"]["SH1X"]["mapRow"]["file"] == "HB_WEP2.ANM"]
atk2 = sorted(set(a["extras"]["SH1X"]["mapRow"]["attack"] for a in w2))
check("factory: HB_WEP2.ANM carries BOTH attacks' rows (Hammer + SteelPipe, "
      "player_control.c:8340-8357)", len(w2) == 8 and
      atk2 == ["AttackType_Hammer", "AttackType_SteelPipe"],
      "got %r %r" % (len(w2), atk2))
# the raw payload stays byte-exact (the W110-C dual law)
ch = js["scenes"][0]["extras"]["chara"]
maps = {e["file"]: e for e in ch["mapAnims"]["files"]}
raw_ok = True
for fn in sorted(maps):
    if not fn.startswith("HB_WEP"):
        continue
    ripf = os.path.join(RIP, "ANIM_FULL", fn)
    if not os.path.isfile(ripf):
        raw_ok = False
        continue
    if open(ripf, "rb").read() != base64.b64decode(maps[fn]["bytes"]):
        raw_ok = False
check("factory: the 11 HB_WEP raw payloads byte-exact in extras.chara.mapAnims",
      raw_ok and sum(1 for f in maps if f.startswith("HB_WEP")) == 11)
# the rowless report: the WEP files left the list
rep_path = os.path.join(CACHE_DIR, "hero_report.json")
if os.path.isfile(rep_path):
    rep = json.load(open(rep_path))
    e = rep[0] if isinstance(rep, list) else rep
    rowless = e.get("mapAnimClipsRowless", [])
    check("factory: mapAnimClipsRowless EMPTY for the WEP files",
          all(not f.startswith("HB_WEP") or f == "HB_WEPAL.ANM"
              for f in rowless) and "HB_WEPAL.ANM" in rowless,
          "rowless %r" % (rowless,))
    check("factory: the emission report's per-file counts == the census",
          {k: v for k, v in e.get("mapAnimClips", {}).items()
           if "WEP" in k} == exp_per_file)

# ---- 3. THE RUNTIME DISPATCH (the headless boot with the trace hook)
if not os.path.isfile(ROOM_GLB):
    skip("no bootable room GLB at %s" % ROOM_GLB)


def run(extra=(), trace=False):
    env3 = dict(os.environ)
    # W155: the armed-table asserts below parse the VERBOSE tier
    # (mapevent_xa_test.py's precedent since the owner's log prune)
    env3["FOGPOC_VERBOSE"] = "1"
    if trace:
        env3["FOGPOC_ANM_TRACE"] = "1"
    cmd = [BIN, "--glb", ROOM_GLB, "--chara", hero, "--shot", "t=1"]
    cmd += list(extra)
    p = subprocess.run(cmd, capture_output=True, timeout=300, text=True,
                       errors="replace", env=env3)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


rc, out = run(("--anm-weapon", "Handgun", "--anm-status", "57"), trace=True)
check("runtime: the armed boot exits 0", rc == 0, "rc %d" % rc)
check("runtime: the weapon table armed (20 rows at slots 56..75)",
      re.search(r"weapon table HB_WEP4\.ANM \(AttackType_Handgun\) armed: "
                r"20 rows at slots 56\.\.75", out) is not None)
check("runtime: the FS_BUFFER_12 mirror assigned (91 kf at global 568)",
      re.search(r"weapon ANM HB_WEP4\.ANM: 91 kf at global 568", out)
      is not None)
check("runtime: the status resolves the GLB's own clip "
      "(HB_WEP4_st28_once)", re.search(
          r"HB_WEP4\.ANM: status 57 \(anim 28\) served by the chara GLB's "
          r"animations\[\] clip 'HB_WEP4_st28_once'", out) is not None)
# the two-pass trace: row[57] ONCE kf 570..579 + the kf run inside the block
tr = re.findall(r"low st=\s*57 .*kf=\s*(\d+)", out)
tr = [int(k) for k in tr]
# the trace's FIRST line is the t=000 PRE-EXEC state (anm_player_two_pass
# prints BEFORE anm_playback_exec — keyframeIdx still the anim's init 0,
# the engine's own AnimStatus zero-init; not a weapon decode value)
if tr and tr[0] == 0:
    tr = tr[1:]
check("runtime: the trace's row[57] carries the weapon row's own kfs "
      "(570..579, rate 35)", re.search(
          r"row\[ 57\] ONCE kf\s+570\.\.\s*579", out) is not None)
check("runtime: the live kf runs 570..579 — the weapon block's OWN bytes "
      "(the pre-W135 law clamped them to the base tail 567)",
      570 in tr and 579 in tr and all(570 <= k <= 580 for k in tr),
      "kf samples %r" % (tr[:12],))
# the unarmed boot: the uncopied-gap refusal (the engine's own law)
rc2, out2 = run(("--anm-status", "57"), trace=True)
check("runtime: the UNARMED status 57 refuses loudly (the engine's "
      "uncopied FS_BUFFER_12 gap), exit 0",
      rc2 == 0 and re.search(r"status 57: no anim-info row", out2)
      is not None)
# the unknown weapon: the loud reject
rc3, out3 = run(("--anm-weapon", "Bazooka"))
check("runtime: an unknown weapon rejects loudly, exit 0",
      rc3 == 0 and re.search(r"weapon 'Bazooka': no AttackType registry row",
                             out3) is not None)
# a second weapon: the Shotgun row set (offset 114, kf 570..579 rate 40)
rc4, out4 = run(("--anm-weapon", "Shotgun", "--anm-status", "57"),
                 trace=True)
check("runtime: the Shotgun's row set arms (HB_WEP52.ANM, 75 kf) + its "
      "row[57] plays 570..579",
      rc4 == 0 and re.search(r"weapon ANM HB_WEP52\.ANM: 75 kf at global 568",
                             out4) is not None and
      re.search(r"row\[ 57\] ONCE kf\s+570\.\.\s*579", out4) is not None)

print("")
if failures:
    print("FAILURES (%d): %s" % (len(failures), ", ".join(failures)))
    sys.exit(1)
print("ALL PASS — the weapon ANM region gate (statuses 56..75, kf 568..675)")
sys.exit(0)
