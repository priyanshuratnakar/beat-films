#!/usr/bin/env python3
"""Measure how a film is cut: cuts, cuts per second, the first three seconds, tempo.

    python3 analyze_pacing.py reference.mp4 mine.mp4 --board pacing.png --json pacing.json

Run it on the reference before editing and on your own cut afterwards, so the
two are measured the same way.
"""
import argparse, json, os
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import read_audio, has_audio


def find_cuts(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    prev = prev_hist = None
    diff, hist_diff, thumbs = [], [], []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        small = cv2.resize(frame, (96, 72), interpolation=cv2.INTER_AREA)
        g = small.astype(np.float32) / 255
        h = cv2.calcHist([cv2.cvtColor(small, cv2.COLOR_BGR2HSV)], [0, 2], None, [12, 12], [0, 180, 0, 256]).flatten()
        h /= h.sum()
        diff.append(0 if prev is None else float(np.abs(g - prev).mean()))
        hist_diff.append(0 if prev_hist is None else float(np.abs(h - prev_hist).sum()))
        thumbs.append(small.mean(1).astype(np.uint8))   # one column of colour per frame
        prev, prev_hist = g, h
    diff, hist_diff = np.array(diff), np.array(hist_diff)
    cuts = []
    for i in range(1, len(diff)):
        near = np.r_[diff[max(0, i - 6):i], diff[i + 1:i + 7]]
        base = np.median(near) if len(near) else 0
        # a cut stands out from the motion around it AND changes the palette (or is simply huge)
        if diff[i] > .055 and diff[i] > 2.2 * base + .01 and (hist_diff[i] > .35 or diff[i] > .14):
            if not cuts or i - cuts[-1] >= 3:
                cuts.append(i)
    return fps, len(diff), np.array(cuts) / fps, np.array(thumbs)


def tempo(path, lo=70, hi=180):
    """Rough BPM from onset autocorrelation. Treat as a starting point and check by ear."""
    sr = 16000
    a = read_audio(path, sr)
    hop = 160
    n = len(a) // hop
    if n < 300:
        return None
    e = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1))
    on = np.maximum(0, np.diff(np.log(e + 1e-4)))
    on -= on.mean()
    ac = np.correlate(on, on, "full")[len(on) - 1:]
    best = max(((sum(np.interp(k * 60 / b * sr / hop, np.arange(len(ac)), ac) for k in (1, 2, 4)), b)
                for b in np.arange(lo, hi, .25)), key=lambda q: q[0])
    return float(best[1])


def measure(path):
    fps, n, cuts, thumbs = find_cuts(path)
    dur = n / fps
    shots = np.diff(np.r_[0, cuts, dur])
    r = dict(file=os.path.basename(path), seconds=round(dur, 1), cuts=len(cuts),
             cuts_per_second=round(len(cuts) / dur, 2), cuts_in_first_3s=int((cuts < 3).sum()),
             median_shot=round(float(np.median(shots)), 2), longest_shot=round(float(shots.max()), 2),
             bpm_estimate=tempo(path) if has_audio(path) else None, cut_times=[round(float(c), 3) for c in cuts])
    return r, thumbs


def board(rows, out):
    W, rh, pad = 1800, 210, 50
    im = Image.new("RGB", (W, pad * 2 + rh * len(rows)), (14, 14, 16))
    d = ImageDraw.Draw(im)
    f, s = ImageFont.load_default(26), ImageFont.load_default(20)
    longest = max(r["seconds"] for r, _ in rows)
    for k, (r, th) in enumerate(rows):
        y = pad + k * rh
        w = int((W - 2 * pad) * r["seconds"] / longest)
        strip = cv2.resize(th.transpose(1, 0, 2), (w, 96), interpolation=cv2.INTER_AREA)
        im.paste(Image.fromarray(cv2.cvtColor(strip, cv2.COLOR_BGR2RGB)), (pad, y + 42))
        for c in r["cut_times"]:
            x = pad + int(w * c / r["seconds"])
            d.line([(x, y + 142), (x, y + 166)], fill=(240, 60, 45), width=2)
        d.text((pad, y), f'{r["file"]}   {r["seconds"]} s   {r["cuts_per_second"]} cuts/s   '
                         f'{r["cuts_in_first_3s"]} cuts in first 3 s', font=f, fill=(240, 240, 240))
        d.text((pad, y + 170), f'median shot {r["median_shot"]} s, longest {r["longest_shot"]} s', font=s, fill=(150, 150, 155))
    im.save(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("videos", nargs="+")
    p.add_argument("--json")
    p.add_argument("--board", help="write a side-by-side timeline picture")
    a = p.parse_args()
    rows = [measure(v) for v in a.videos]
    for r, _ in rows:
        print({k: v for k, v in r.items() if k != "cut_times"})
    if a.json:
        json.dump([r for r, _ in rows], open(a.json, "w"), indent=1)
    if a.board:
        board(rows, a.board)
