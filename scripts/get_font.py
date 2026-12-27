#!/usr/bin/env python3
"""Fetch an open-licence font from the npm registry (Fontsource) as .ttf.

    python3 get_font.py cal-sans 600 fonts/title.ttf
    python3 get_font.py anton 400 fonts/slate.ttf

Only needed for a font other than the two bundled ones.
Needs npm, and `python3 -m pip install fonttools brotli`.
"""
import glob, os, subprocess, sys, tarfile, tempfile
from fontTools.ttLib import TTFont

name, weight, out = sys.argv[1:4]
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["npm", "pack", f"@fontsource/{name}", "--silent"], cwd=d, check=True, stdout=subprocess.DEVNULL)
    tarfile.open(glob.glob(d + "/*.tgz")[0]).extractall(d, filter="data")
    hits = sorted(glob.glob(f"{d}/package/files/{name}-latin-{weight}-normal.woff2"))
    if not hits:
        have = sorted({f.split("-latin-")[1].split("-")[0] for f in glob.glob(f"{d}/package/files/{name}-latin-*-normal.woff2") if "-latin-ext-" not in f})
        sys.exit(f"{name} has no weight {weight}; available: {', '.join(have)}")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    f = TTFont(hits[0]); f.flavor = None; f.save(out)
print("saved", out)
