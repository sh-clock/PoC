#!/usr/bin/env python3
"""Download the sh1 sample rip from the user's CDN into sh1_assets/."""
import os, re, sys, urllib.request, urllib.parse

BASE = "https://cdn.storage-index.workers.dev/"
OUT = "/home/z/my-project/sh1_assets"

def listing(path):
    url = BASE + "?dir=" + urllib.parse.quote(path)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=60).read().decode()
    files = re.findall(r'href="/\?path=([^&"]+)&download=0"', html)
    dirs = re.findall(r'href="/\?dir=([^"]+)"', html)
    return [urllib.parse.unquote(f) for f in files], [urllib.parse.unquote(d) for d in dirs]

def fetch(rel):
    dest = os.path.join(OUT, rel.lstrip("/"))
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = BASE + "?path=" + urllib.parse.quote(rel) + "&download=1"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
                f.write(r.read())
            os.replace(dest + ".part", dest)
            return
        except Exception as e:
            print(f"retry {rel}: {e}", file=sys.stderr)
    print(f"FAILED {rel}", file=sys.stderr)

dirs = sys.argv[1:] if len(sys.argv) > 1 else ["ANIM", "CHARA", "SND", "XA", "BG", "TIM", "1ST", "MISC"]
for d in dirs:
    top = "/sh1/" + d
    files, subdirs = listing(top)
    for f in files:
        fetch(f)
    # recurse one level
    for sd in subdirs:
        if sd == top: continue
        f2, _ = listing(sd)
        for f in f2:
            fetch(f)
    print(f"done {d}: {len(files)} files")
