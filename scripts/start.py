#!/usr/bin/env python3
"""Set up a new film, or render the demo to see that everything works.

    python3 start.py my-film      # makes a folder with a template edit, a track and a credits list
    python3 start.py --demo       # makes demo.mp4 from shapes drawn in code: no footage needed
"""
import os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PACKAGES = {"cv2": "opencv-python-headless", "numpy": "numpy", "scipy": "scipy", "soundfile": "soundfile", "PIL": "pillow"}


def ready():
    """Say exactly what is missing and how to get it."""
    ok = True
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        ok = False
        print("ffmpeg is missing. Install it with one of these:\n"
              "  Mac:      brew install ffmpeg\n  Windows:  winget install ffmpeg\n  Linux:    sudo apt install ffmpeg")
    missing = []
    for module, name in PACKAGES.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(name)
    if missing:
        ok = False
        print("Python packages are missing. Run:\n  python3 -m pip install " + " ".join(missing))
    return ok


def new_film(folder):
    if os.path.exists(os.path.join(folder, "film.json")):
        sys.exit(f"{folder} already has a film in it. Nothing was changed.")
    for d in ("clips", "photos", "logos"):
        os.makedirs(os.path.join(folder, d), exist_ok=True)
    for f in ("film.json", "track.json"):
        shutil.copy(os.path.join(ROOT, "examples", f), folder)
    with open(os.path.join(folder, "credits.md"), "w") as f:
        f.write("# Credits\n\n| File | What it shows | Source page | Author | Licence | Used at |\n|---|---|---|---|---|---|\n")
    print(f"{folder}/ is ready.\n  1. Put footage in clips/ and photos/, logos in logos/\n  2. Edit film.json and track.json so they use your files\n"
          f"  3. python3 {os.path.join(HERE, 'render_film.py')} {folder}/film.json --board board.jpg")


# ---- demo: every shot is drawn here, so there is nothing to download and nothing to license
def demo(folder="beat-films-demo"):
    import json
    import cv2, numpy as np
    W, H, N = 960, 720, 80
    red, cream, ink, blue, yellow, green, pink = [c[::-1] for c in ((228, 42, 32), (244, 239, 230), (18, 18, 20), (38, 78, 235), (255, 196, 0), (14, 142, 92), (255, 150, 182))]
    AA = cv2.LINE_AA
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)

    def base(c): im = np.empty((H, W, 3), np.uint8); im[:] = c; return im
    def fill(im, mask, c): m = np.clip(mask, 0, 1)[..., None]; return (im * (1 - m) + np.float32(c) * m).astype(np.uint8)
    def disc(im, cx, cy, r, c): cv2.circle(im, (int(cx * 16), int(cy * 16)), int(r * 16), c, -1, AA, 4)
    def poly(im, p, c): cv2.fillPoly(im, [np.int32(np.array(p) * 16)], c, AA, 4)

    def rings(t, a, b):
        r = np.hypot(x - W / 2, y - H / 2); return fill(base(a), np.sin((r - t * 190) / 34) * 6 + .5, b)
    def stripes(t, a, b): return fill(base(a), np.sin((x * .8 + y * .6 - t * 210) / 42) * 9 + .5, b)
    def dots(t, a, b):
        im = base(a)
        for i in range(12):
            for j in range(9): disc(im, 40 + i * 80, 40 + j * 80, 10 + 24 * (.5 + .5 * np.sin(t * 6 - np.hypot(i - 5.5, j - 4) * .8)), b)
        return im
    def square(t, a, b, c):
        im = base(a)
        for s, col, k in ((300, b, 1), (190, c, -1.4), (90, a, 2)):
            q = t * k * 1.2 + .4; poly(im, [(W / 2 + s * np.cos(q + n * np.pi / 2), H / 2 + s * np.sin(q + n * np.pi / 2)) for n in range(4)], col)
        return im
    def bars(t, a, b):
        im = base(a)
        for i in range(12): h = 90 + 480 * abs(np.sin(t * 3.4 + i * .7)) ** 1.5; cv2.rectangle(im, (24 + i * 78, int(H - h)), (24 + i * 78 + 54, H), b, -1)
        return im
    def tiles(t, a, b, c):
        im = base(a)
        for i in range(4):
            for j in range(3):
                q = np.degrees(np.clip(t * 2.2 - (i + j) * .12, 0, 1) ** 2 * np.pi / 2) + 90 * ((i * 3 + j * 5) % 4); cv2.ellipse(im, (120 + i * 240, 120 + j * 240), (112, 112), q, 0, 180, b if (i + j) % 2 else c, -1, AA)
        return im
    def ball(t, a, b):
        im = base(a); cv2.rectangle(im, (0, 600), (W, H), b, -1); u = (t * 1.6) % 1; disc(im, 140 + t * 360, 520 - 1500 * u * (1 - u), 80, b); return im
    def checks(t, a, b): return fill(base(a), (np.sin((x - t * 130) / 38) * np.sin((y + t * 40) / 38)) * 30 + .5, b)
    def sun(t, a, b, c):
        im = base(a)
        for k in range(12): q = k * np.pi / 6 + t * .5; poly(im, [(W / 2, 560), (W / 2 + 1100 * np.cos(q), 560 + 1100 * np.sin(q)), (W / 2 + 1100 * np.cos(q + .26), 560 + 1100 * np.sin(q + .26))], b)
        disc(im, W / 2, 560, 190 + 20 * t, c); return im
    def steps(t, a, b, c):
        im = base(a)
        for i in range(8): h = min(1, max(0, t * 3.2 - i * .16)) * (i + 1) * 78; cv2.rectangle(im, (i * 120, int(H - h)), (i * 120 + 121, H), b if i % 2 else c, -1)
        return im
    def planet(t, a, b, c):
        im = base(a); cv2.ellipse(im, (W // 2, H // 2), (380, 84), -18, 180, 360, c, 16, AA); disc(im, W / 2, H / 2, 200, b); cv2.ellipse(im, (W // 2, H // 2), (380, 84), -18, 0, 180, c, 16, AA); q = t * 1.6 + 2; disc(im, W / 2 + 430 * np.cos(q), H / 2 + 240 * np.sin(q), 26, c); return im

    looks = [("rings", rings, (cream, red)), ("square", square, (blue, cream, yellow)), ("dots", dots, (yellow, ink)), ("tiles", tiles, (cream, green, red)), ("planet", planet, (ink, yellow, cream)), ("ball", ball, (pink, red)),
             ("bars", bars, (blue, cream)), ("sun", sun, (yellow, pink, red)), ("steps", steps, (cream, blue, red)), ("checks", checks, (green, cream)), ("dots2", dots, (blue, pink)), ("stripes", stripes, (yellow, green)), ("bars2", bars, (pink, blue)),
             ("tiles2", tiles, (yellow, blue, red)), ("square2", square, (green, yellow, pink)), ("rings2", rings, (pink, blue)), ("moon", planet, (ink, cream, red)), ("sun2", sun, (blue, green, yellow)), ("stripes2", stripes, (red, pink)), ("tiles3", tiles, (ink, pink, yellow)), ("ball2", ball, (yellow, blue))]
    os.makedirs(folder + "/clips", exist_ok=True); os.makedirs(folder + "/logos", exist_ok=True)
    print("drawing the shots...")
    for name, f, colours in looks:
        v = cv2.VideoWriter(f"{folder}/clips/{name}.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 30, (W, H))
        for i in range(N): v.write(f(i / 30, *colours))
        v.release()
    r = np.random.default_rng(4); cols = [red, blue, green, yellow, pink, ink]
    for k in range(40):   # made-up marks for the wall
        m = np.zeros((400, 640, 4), np.uint8); c, d = cols[k % 6] + (255,), cols[(k * 5 + 2) % 6] + (255,); s = k % 8
        if s == 0: disc(m, 250, 200, 110, c); disc(m, 390, 200, 110, d)
        elif s == 1: poly(m, [(320, 70), (460, 310), (180, 310)], c)
        elif s == 2: [cv2.rectangle(m, (170 + 80 * i, 280 - 60 * i), (230 + 80 * i, 320), c if i % 2 else d, -1) for i in range(4)]
        elif s == 3: cv2.ellipse(m, (320, 200), (130, 130), 0, 30, 330, c, 52, AA)
        elif s == 4: [cv2.ellipse(m, (320, 200), (130, 130), 90 * i, 0, 90, (c, d)[i % 2], -1, AA) for i in range(4)]
        elif s == 5: poly(m, [(200, 200), (320, 80), (440, 200), (320, 320)], c); disc(m, 320, 200, 46, d)
        elif s == 6: [cv2.line(m, (200 + 60 * i, 310), (260 + 60 * i, 90), c if i % 2 else d, 30, AA) for i in range(4)]
        else: cv2.ellipse(m, (320, 260), (150, 150), 0, 180, 360, c, -1, AA); disc(m, 320, 300, 26, d)
        cv2.imwrite(f"{folder}/logos/{k:02d}.png", m)
    order = [("rings", .5), ("square", .5), ("sun", 1), ("dots", .5), ("tiles", .5), ("steps", 1), ("planet", 2), ("ball", 2), ("square2", 2), ("dots2", 2), ("stripes", 1), ("tiles2", 1), ("bars", 1), ("bars2", 1), ("checks", .5), ("rings2", .5), ("ball2", .5), ("tiles3", .5), ("stripes2", 2)]
    shots = [{"beats": b, "src": f"clips/{n}.mp4"} for n, b in order] + [{"beats": .5, "type": "black"}, {"beats": 3.5, "type": "inset", "src": "clips/moon.mp4"}, {"beats": 4, "src": "clips/sun2.mp4", "push": .12},
             {"beats": 8, "type": "wall", "folder": "logos", "noun": "shapes"}, {"beats": 7, "type": "slate", "lines": ["MADE ON", "THE BEAT"], "credit": "NO FOOTAGE, NO SAMPLES, ONLY CODE", "word_beats": [37.5, 38, 38.5, 39.5]}]
    film = {"bpm": 126, "grain": 0, "counter": {"from": 4, "to": 36, "stops": [[4, 1926], [6, 1947], [8, 1969], [10, 1984], [12, 1999], [14, 2008], [16, 2019], [24, 2026]]},
            "labels": [[4, 6, "a year counter"], [6, 8, "short labels"], [8, 10, "hard cuts"], [10, 12, "on the beat"]], "quotes": [[21.5, 24, "then it stops."]], "shots": shots}
    track = {"bpm": 126, "seed": 11, "key": "D", "lead": "synth", "drums": "kit", "sections": [{"type": t, "beats": b} for t, b in (("prologue", 4), ("intro", 8), ("build", 8), ("silence", 4), ("drop", 4), ("wall", 8), ("end", 7))], "pops": [{"beat": 28, "beats": 7, "count": 40}]}
    json.dump(film, open(f"{folder}/film.json", "w"), indent=1); json.dump(track, open(f"{folder}/track.json", "w"), indent=1)
    run = lambda s, *a: subprocess.run([sys.executable, os.path.join(HERE, s), *a], check=True)
    print("writing the music..."); run("make_track.py", f"{folder}/track.json", f"{folder}/track.wav")
    print("rendering, about a minute..."); run("render_film.py", f"{folder}/film.json", "--audio", f"{folder}/track.wav", "--out", f"{folder}/demo.mp4")
    run("check_film.py", f"{folder}/demo.mp4", "--bpm", "126", "--film", f"{folder}/film.json"); print(f"\nDone. Open {folder}/demo.mp4")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"): sys.exit(__doc__)
    if not ready(): sys.exit(1)
    demo() if sys.argv[1] == "--demo" else new_film(sys.argv[1])
