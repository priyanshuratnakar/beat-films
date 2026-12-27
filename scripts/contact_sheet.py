#!/usr/bin/env python3
"""Turn a long clip into a grid of time-stamped frames, to choose in-points by looking.

    python3 contact_sheet.py clip.mp4 sheet.jpg                    # whole clip
    python3 contact_sheet.py clip.mp4 sheet.jpg --start 60 --end 90 --count 48
"""
import argparse
import cv2, numpy as np

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("video"); p.add_argument("out")
p.add_argument("--start", type=float, default=0); p.add_argument("--end", type=float)
p.add_argument("--count", type=int, default=40); p.add_argument("--cols", type=int, default=8)
a = p.parse_args()
cap = cv2.VideoCapture(a.video)
fps = cap.get(cv2.CAP_PROP_FPS) or 30
end = min(a.end or 1e9, cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps - .05)
cells = []
for t in np.linspace(a.start, end, a.count):
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
    ok, f = cap.read()
    if not ok:
        continue
    f = cv2.resize(f, (240, int(240 * f.shape[0] / f.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.rectangle(f, (0, 0), (74, 20), (0, 0, 0), -1)
    cv2.putText(f, f"{t:.1f}s", (4, 15), cv2.FONT_HERSHEY_SIMPLEX, .48, (255, 255, 255), 1, cv2.LINE_AA)
    cells.append(f)
while len(cells) % a.cols:
    cells.append(np.zeros_like(cells[0]))
cv2.imwrite(a.out, np.vstack([np.hstack(cells[i:i + a.cols]) for i in range(0, len(cells), a.cols)]), [1, 88])
print(a.out, f"{a.start:.1f}-{end:.1f}s, {a.count} frames, source {fps:.2f} fps")
