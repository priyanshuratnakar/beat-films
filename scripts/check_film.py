#!/usr/bin/env python3
"""Check a finished film: flashes, cuts on the beat, frozen or black stretches, loudness, repeated footage.

    python3 check_film.py film_4x3.mp4 --bpm 129 --film film.json

Exits with an error if the film flashes more than three times in any second, which
can trigger seizures (WCAG 2.3.1), so fix that before anything else.
"""
import argparse, json, re, subprocess, sys
import cv2, numpy as np
from analyze_pacing import find_cuts
from common import has_audio

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("video"); p.add_argument("--bpm", type=float); p.add_argument("--film")
a = p.parse_args()
cap = cv2.VideoCapture(a.video); fps = cap.get(cv2.CAP_PROP_FPS); w, h = int(cap.get(3)), int(cap.get(4)); L, still, prev = [], [], None
while True:
    ok, x = cap.read()
    if not ok: break
    g = cv2.resize(x, (48, int(48 * h / w)), interpolation=cv2.INTER_AREA).astype(np.float32) / 255; lin = np.where(g <= .04045, g / 12.92, ((g + .055) / 1.055) ** 2.4)
    L.append(lin @ np.float32([.0722, .7152, .2126])); still.append(0. if prev is None else float(np.abs(g - prev).mean())); prev = g
L = np.array(L); n = len(L); print(f"{a.video}: {w}x{h}, {n} frames, {n / fps:.2f} s")

# A flash is a pair of opposing changes of 10%+ in brightness, darker side under 0.8, over a quarter of the frame.
hi, lo, last, big = L[0].copy(), L[0].copy(), np.zeros(L.shape[1:]), []
for i in range(1, n):
    hi, lo = np.maximum(hi, L[i]), np.minimum(lo, L[i]); up = (L[i] - lo >= .1) & (lo < .8) & (last <= 0); dn = (hi - L[i] >= .1) & (L[i] < .8) & (last >= 0) & ~up; ch = up | dn
    last = np.where(up, 1, np.where(dn, -1, last)); hi, lo = np.where(ch, L[i], hi), np.where(ch, L[i], lo)
    if max(up.mean(), dn.mean()) >= .25: big.append((i, 1 if up.mean() > dn.mean() else -1))
worst, at = 0, 0
for s in range(n):
    k = q0 = 0
    for i, q in big:
        if s <= i < s + fps and q != q0: k += 1; q0 = q
    if k // 2 > worst: worst, at = k // 2, s / fps
print(f"flashes: at most {worst} in any second" + (f", around {at:.1f} s" if worst else "") + ("  FAIL, over 3" if worst > 3 else "  ok"))

_, _, cuts, _ = find_cuts(a.video)
print(f"cuts: {len(cuts)}, {len(cuts) / (n / fps):.2f} per second, {(cuts < 3).sum()} in the first 3 s")
if a.bpm and len(cuts):
    g = 60 / a.bpm / 4; off = np.abs((cuts / g + .5) % 1 - .5) * g * 1000; print(f"sync: cuts are a median {np.median(off):.0f} ms from the sixteenth-note grid (one frame is {1000 / fps:.0f} ms)" + ("  CHECK" if np.median(off) > 25 else "  ok"))
dark = L.mean((1, 2)) < .002
for name, m in (("black", dark), ("frozen", (np.array(still) < 2e-4) & ~dark)):
    e = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0])).reshape(-1, 2)
    for s, t in e:
        if (t - s) / fps > .5: print(f"{name}: {s / fps:.1f} to {t / fps:.1f} s (fine if you planned it)")
if has_audio(a.video):
    t = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.video, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr; I, P = re.findall(r"I:\s+(-?[\d.]+) LUFS", t)[-1], re.findall(r"Peak:\s+(-?[\d.]+) dBFS", t)[-1]
    print(f"sound: {I} LUFS, peak {P} dBFS" + ("  CHECK, may clip" if float(P) > -.5 else "  ok"))
else: print("sound: none  CHECK")
if a.film:
    cfg = json.load(open(a.film)); bpm = cfg["bpm"]; seen = {}; b = 0
    for q in cfg["shots"]:
        b0 = q.get("beat", b); b = b0 + q["beats"]
        if "src" in q: t = q.get("in", 0); seen.setdefault(q["src"], []).append((t, t + q["beats"] * 60 / bpm * q.get("speed", 1), b0))
    rep = {k: v for k, v in seen.items() if len(v) > 1}
    for k, v in rep.items():
        v.sort(); over = any(y[0] < x[1] for x, y in zip(v, v[1:])); print(f"repeat: {k} is used {len(v)} times, at beats {', '.join(f'{q[2]:g}' for q in sorted(v, key=lambda q: q[2]))}" + ("  SAME FOOTAGE" if over else ""))
    if not rep: print("repeats: none")
sys.exit(1 if worst > 3 else 0)
