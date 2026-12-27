#!/usr/bin/env python3
"""Render a film from film.json: hard cuts on the beat, year counter, labels, logo wall, end slate.

    python3 render_film.py film.json --board board.jpg              # one frame per shot, to look at first
    python3 render_film.py film.json --stills 0.5,12,31             # full-size frames at these beats
    python3 render_film.py film.json --shape 4x3 --audio track.wav --out film_4x3.mp4
    python3 render_film.py film.json --shape 9x16 --audio track.wav --out film_9x16.mp4
    python3 render_film.py --remux film_4x3.mp4 --audio new.wav --out film_4x3_b.mp4   # new sound, no re-render

Every position is in beats, never seconds, so picture and music cannot drift apart.
See references/config.md for every field.
"""
import argparse, glob, json, os, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import pop_times

FPS = 30
SHAPES = {"4x3": (1440, 1080), "9x16": (1080, 1920), "16x9": (1920, 1080), "1x1": (1080, 1080)}
FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")   # used unless film.json names its own
PHOTO = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")
ease = lambda x: 1 - (1 - np.clip(x, 0, 1)) ** 3


def hexbgr(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (4, 2, 0))


def text_mask(s, font, pad=20):
    a, d = font.getmetrics()
    im = Image.new("L", (int(font.getlength(s)) + pad * 2, a + d + pad * 2), 0)
    ImageDraw.Draw(im).text((pad, pad), s, font=font, fill=255)
    return np.array(im)


def blend(im, mask, x, y, a=1., col=(255, 255, 255)):
    h, w = mask.shape; x0, y0, x1, y1 = max(0, x), max(0, y), min(im.shape[1], x + w), min(im.shape[0], y + h)
    if x1 <= x0 or y1 <= y0: return
    m = (mask[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) * (a / 255.))[..., None]
    im[y0:y1, x0:x1] = (im[y0:y1, x0:x1] * (1 - m) + np.float32(col) * m).astype(np.uint8)


def text_on(im, mask, x, y, shadow=.6):
    if shadow:   # soft shadow: keeps white type readable on bright footage without a box behind it
        m = cv2.GaussianBlur(cv2.copyMakeBorder(mask, 48, 48, 48, 48, cv2.BORDER_CONSTANT, value=0), (0, 0), 16)
        blend(im, m, x - 48, y - 48, shadow, (0, 0, 0))
    blend(im, mask, x, y)


class Film:
    def __init__(s, path, shape):
        s.cfg = json.load(open(path)); s.dir = os.path.dirname(os.path.abspath(path)); s.B = 60 / s.cfg["bpm"]; s.shape = shape
        s.W, s.H = SHAPES[shape]; s.tall = s.H > s.W; s.k = min(s.W, s.H) / 1080
        b = 0; s.shots = []
        for q in s.cfg["shots"]:
            q = dict(q); q.setdefault("beat", b); q.setdefault("type", "clip"); b = q["beat"] + q["beats"]; s.shots.append(q)
        for p, q in zip(s.shots, s.shots[1:]):
            if abs(p["beat"] + p["beats"] - q["beat"]) > 1e-6: sys.exit(f'gap or overlap between beat {p["beat"]} (+{p["beats"]}) and beat {q["beat"]}')
        s.beats = b; s.NF = int(round((b * s.B + s.cfg.get("tail", .15)) * FPS))
        s.starts = np.array([q["beat"] for q in s.shots]); s.cache = {}; s.fonts = {}; s.borders = {}; s.masks = {}
        r = np.random.default_rng(3); g = [cv2.GaussianBlur((r.normal(0, 1, (s.H + 64, s.W + 64)) * 22).astype(np.float32), (0, 0), .8) for _ in range(6)]
        s.gp = [np.clip(q, 0, None).astype(np.uint8) for q in g]; s.gn = [np.clip(-q, 0, None).astype(np.uint8) for q in g]; s.rng = r
        u = np.arange(256) / 255.; s.curve = (np.clip(u - .034 * np.sin(2 * np.pi * u), 0, 1) ** 1.02 * 255).astype(np.uint8); s.odometer()

    # ---- helpers
    def path(s, p): return p if os.path.isabs(p) else os.path.join(s.dir, p)
    def font(s, role, size):
        k = (role, int(size))
        if k not in s.fonts:
            own = s.cfg.get("fonts", {}); f = own.get(role) or (own.get("title") if role == "credit" else None)
            f = s.path(f) if f else os.path.join(FONTS, "Anton-Regular.ttf" if role == "slate" else "CalSans-SemiBold.ttf")
            s.fonts[k] = ImageFont.truetype(f, int(size))
        return s.fonts[k]
    def mask(s, t, role, size):
        k = (t, role, int(size))
        if k not in s.masks: s.masks[k] = text_mask(t, s.font(role, size))
        return s.masks[k]

    # ---- footage
    def border(s, p):
        """Black bars and film-gate edges, from the brightest value each row and column ever reaches.

        Only keyframes are decoded, which stays fast on long or 4K sources.
        """
        if p not in s.borders:
            c = cv2.VideoCapture(p); w, h = int(c.get(3)), int(c.get(4)); sw = min(w, 480) // 2 * 2; sh = max(2, round(h * sw / w / 2) * 2)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-noautorotate", "-skip_frame", "nokey", "-i", p, "-an", "-fps_mode", "passthrough", "-vf", f"scale={sw}:{sh},format=gray", "-frames:v", "40", "-f", "rawvideo", "-"], capture_output=True).stdout
            f = np.frombuffer(raw, np.uint8); f = f[:len(f) // (sw * sh) * sw * sh].reshape(-1, sh, sw); s.borders[p] = (0, 0, w, h)
            if len(f) >= 3:   # with fewer samples a dark scene could be mistaken for a border
                M = f.max(0); y, x = np.where(np.median(M, 1) > 38)[0], np.where(np.median(M, 0) > 38)[0]; k = w / sw
                if len(x) > sw * .4 and len(y) > sh * .4: s.borders[p] = (int(x[0] * k), int(y[0] * k), min(w, int((x[-1] + 1) * k)), min(h, int((y[-1] + 1) * k)))
        return s.borders[p]
    def load(s, q):
        p = s.path(q["src"])
        if not os.path.exists(p): sys.exit("missing source: " + p)
        l, t, r, b = q.get("trim", (0, 0, 0, 0))
        def cut(x, box): x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0; return x[int(y0 + t * h):int(y1 - b * h), int(x0 + l * w):int(x1 - r * w)].copy()
        if p.lower().endswith(PHOTO):
            x = cv2.imread(p); h, w = x.shape[:2]; k = 2600 / min(h, w)
            if k < 1: x = cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
            return [cut(x, (0, 0, x.shape[1], x.shape[0]))], 30.
        cap = cv2.VideoCapture(p); fps = cap.get(cv2.CAP_PROP_FPS) or 30.; box = s.border(p); fit = max(s.W / (box[2] - box[0]), s.H / (box[3] - box[1])) * 1.3 * max(1, q.get("zoom", 1), q.get("zoom_tall", 1)); cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(q.get("in", 0) * fps))); out = []
        for _ in range(int(q["beats"] * s.B * q.get("speed", 1) * fps) + 3):
            ok, x = cap.read()
            if not ok: break
            x = cut(x, box); out.append(cv2.resize(x, None, fx=fit, fy=fit, interpolation=cv2.INTER_AREA) if fit < .8 else x)   # do not hold 4K frames in memory
        if not out: sys.exit(f'{q["src"]}: nothing at {q.get("in", 0)} s')
        need = q["beats"] * s.B * q.get("speed", 1) * fps
        if len(out) < need - 1: print(f'warning: {q["src"]} runs out {(need - len(out)) / fps:.2f} s early at beat {q["beat"]}; the last frame freezes')
        return out, fps
    def picture(s, i, b, w, h):
        """One frame of shot i, filled to w x h: slow push in, plus a small kick of zoom right on the cut."""
        q = s.shots[i]
        if i not in s.cache: s.cache.clear(); s.cache[i] = s.load(q)
        fr, fps = s.cache[i]; t = (b - q["beat"]) * s.B; im = fr[min(len(fr) - 1, int(t * q.get("speed", 1) * fps + .3))]; ih, iw = im.shape[:2]
        v = lambda k, d: q.get(k + "_tall", q.get(k, d)) if s.tall and h > w else q.get(k, d); p = (b - q["beat"]) / q["beats"]
        z = max(w / iw, h / ih) * v("zoom", 1.) * (1 + q.get("push", .035) * p) * (1 + q.get("punch", .055) * np.exp(-t * 15)); vw, vh = w / z, h / z
        cx = v("cx", .5); cx += (q.get("cx_to", cx) - cx) * p if not (s.tall and "cx_tall" in q) else 0; x = np.clip(cx * iw, vw / 2, max(vw / 2, iw - vw / 2)); y = np.clip(v("cy", .5) * ih, vh / 2, max(vh / 2, ih - vh / 2))
        o = cv2.warpAffine(im, np.float32([[z, 0, w / 2 - x * z], [0, z, h / 2 - y * z]]), (w, h), flags=cv2.INTER_CUBIC if z > .8 else cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
        if z > 1.3: o = cv2.addWeighted(o, 1.55, cv2.GaussianBlur(o, (0, 0), .8 * min(z, 3.2)), -.55, 0)   # old, small footage: put some edge back
        if q.get("levels"): a, c = q["levels"]; o = cv2.LUT(o, (np.clip((np.arange(256) - a) / (c - a), 0, 1) * 245).astype(np.uint8))
        if q.get("exposure", 1) != 1: o = cv2.convertScaleAbs(o, alpha=q["exposure"])
        o = cv2.LUT(o, s.curve)
        if q.get("bw"): g = cv2.cvtColor(o, cv2.COLOR_BGR2GRAY); o = cv2.merge([cv2.convertScaleAbs(g, alpha=.95), g, g])
        if q.get("mute"): g = cv2.cvtColor(cv2.cvtColor(o, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); o = cv2.multiply(cv2.addWeighted(o, .86, g, .14, 0), (.955, .99, 1.02, 0))
        return o
    def grain(s, im, i, a=1.):
        a *= s.cfg.get("grain", 1)
        if a <= 0: return im
        k = i % 6; oy, ox = s.rng.integers(0, 64, 2); c = lambda g: cv2.merge([cv2.convertScaleAbs(g[oy:oy + im.shape[0], ox:ox + im.shape[1]], alpha=a)] * 3); return cv2.subtract(cv2.add(im, c(s.gp[k])), c(s.gn[k]))

    # ---- year counter: digits roll like a milometer
    def odometer(s):
        s.cnt = s.cfg.get("counter")
        if not s.cnt: return
        f = s.font("title", (176 if s.tall else 104) * s.k); s.DW = int(max(f.getlength(c) for c in "0123456789")); bb = f.getbbox("0"); s.DH = bb[3] - bb[1] + 8; s.adv = [f.getlength(str(d)) for d in range(10)]; s.strip = np.zeros((s.DH * 10, s.DW), np.uint8)
        for d in range(10):
            t = Image.new("L", (s.DW, s.DH), 0); ImageDraw.Draw(t).text(((s.DW - s.adv[d]) / 2, 4 - bb[1]), str(d), font=f, fill=255); s.strip[d * s.DH:(d + 1) * s.DH] = np.array(t)
    def year(s, b):
        st = s.cnt["stops"]; j = max([k for k, q in enumerate(st) if b >= q[0] - 1e-6] or [0]); cur, prev, b0 = st[j][1], st[max(0, j - 1)][1], st[j][0]; n = len(str(max(q[1] for q in st))); P, C = str(prev).rjust(n), str(cur).rjust(n); p = 1. if prev == cur else float(ease((b - b0) * s.B / .10)); cols = []
        for a0, a1 in zip(P, C):
            if a0 == a1 == " ": continue
            if " " in (a0, a1): d = int(a1 if a0 == " " else a0); q = p if a0 == " " else 1 - p; pos, w = d - (1 - q), max(1, int(s.adv[d] * q))
            else: d0, d1 = int(a0), int(a1); pos = d0 + (d1 - d0) % 10 * p; w = int(round(s.adv[d0] + (s.adv[d1] - s.adv[d0]) * p))
            y = int(pos * s.DH); c = s.strip[np.arange(y, y + s.DH) % (s.DH * 10)]; x = max(0, (s.DW - w) // 2); cols.append(c[:, x:x + w])
        return np.hstack(cols + [np.zeros((s.DH, 6), np.uint8)])
    def captions(s, im, b, sh=.6):
        x, base = int(60 * s.k), s.H - int(440 * s.k) if s.tall else s.H - int(58 * s.k) - getattr(s, "DH", 0); yw = 0   # tall: kept above the buttons Reels and Shorts draw at the bottom
        if s.cnt and s.cnt["from"] <= b < s.cnt["to"]: m = s.year(b); yw = m.shape[1]; text_on(im, m, x, base, sh)
        for b0, b1, t in s.cfg.get("labels", []):
            if b0 - 1e-6 <= b < b1 - 1e-6:
                m = s.mask(t, "title", 84 * s.k)
                if s.tall: text_on(im, m, x - 20, base + (s.DH + 2 if yw else -40), sh)
                else: text_on(im, m, x + (yw + int(30 * s.k) if yw else 0) - 20, base + getattr(s, "DH", 0) - 24 - s.font("title", 84 * s.k).getmetrics()[0], sh)
        for b0, b1, t in s.cfg.get("quotes", []):
            if b0 <= b < b1: m = s.mask(t, "title", 74 * s.k); text_on(im, m, (s.W - m.shape[1]) // 2, int(s.H * (.62 if s.tall else .74)), sh)

    # ---- special shots
    def inset(s, i, b):
        """A small picture on black that grows slowly. For the quiet moment before the payoff."""
        q = s.shots[i]; p = (b - q["beat"]) / q["beats"]; w = int(s.W * (q.get("size", .42) + (.26 if s.tall else 0) + .14 * p)) // 4 * 4; h = w * 3 // 4; im = np.zeros((s.H, s.W, 3), np.uint8); y = (s.H - h) // 2 - int(90 * s.k); im[y:y + h, (s.W - w) // 2:(s.W - w) // 2 + w] = s.picture(i, b, w, h); return im
    def wall(s, i, b):
        """Logos pop in one by one, faster and faster, while the camera pulls back to show them all."""
        q = s.shots[i]
        if "wall" not in s.cache or s.cache["wall"]["i"] != i:
            fs = sorted(f for f in glob.glob(s.path(q["folder"]) + "/*") if f.lower().endswith(PHOTO)); n = len(fs)
            if not n: sys.exit("no logo pictures in " + q["folder"])
            AH = s.H - int((480 if s.tall else 170) * s.k); C = min(range(1, n + 1), key=lambda c: (abs(np.log((s.W / c) / (AH / -(-n // c)) / 1.38)) + .9 * (-(-n // c) * c - n) / n)); R = -(-n // C); cw, ch = s.W / C, AH / R; big = (int(cw * 2), int(ch * 2)); tiles = []
            for f in fs:
                a = cv2.imread(f, cv2.IMREAD_UNCHANGED); a = cv2.cvtColor(a, cv2.COLOR_GRAY2BGR) if a.ndim == 2 else a
                if a.shape[2] == 4: k = a[..., 3:].astype(np.float32) / 255; a = (a[..., :3] * k + 252 * (1 - k)).astype(np.uint8)
                bg = np.median(np.vstack([a[0], a[-1], a[:, 0], a[:, -1]]), 0); ys, xs = np.where(np.abs(a.astype(int) - bg).max(2) > 22); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1] if len(ys) else a
                h, w = a.shape[:2]; k = min(.80 * big[0] / w, .52 * big[1] / h, (.24 * big[0] * big[1] / (w * h)) ** .5); a = cv2.resize(a, (max(1, int(w * k)), max(1, int(h * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC); t = np.empty((big[1], big[0], 3), np.uint8); t[:] = bg.astype(np.uint8); y, x = (big[1] - a.shape[0]) // 2, (big[0] - a.shape[1]) // 2; t[y:y + a.shape[0], x:x + a.shape[1]] = a; tiles.append(t)
            cells = sorted([(c, r) for r in range(R) for c in range(C)], key=lambda q: max(abs(q[0] - (C - 1) / 2) / C, abs(q[1] - (R - 1) / 2) / R)); last = [c for c in cells if c[1] == R - 1]; cells = [c for c in cells if c[1] < R - 1] + last if len(cells) > n else cells; cells = sorted(cells[:n], key=lambda q: max(abs(q[0] - (C - 1) / 2) / C, abs(q[1] - (R - 1) / 2) / R))
            s.cache.clear(); s.cache["wall"] = dict(i=i, t=tiles, c=cells, P=pop_times(q["beat"], q["beats"] - q.get("rest", 1), n), cw=cw, ch=ch, AH=AH, big=big, base=np.zeros((AH * 2, s.W * 2, 3), np.uint8), done=0)
        w = s.cache["wall"]; n = int((w["P"] <= b + 1e-6).sum()); C = w["base"]
        def paste(dst, k, g=1.):
            t = w["t"][k]; t = t if g == 1 else cv2.resize(t, None, fx=g, fy=g, interpolation=cv2.INTER_LINEAR); cx, cy = (w["c"][k][0] + .5) * w["cw"] * 2, (w["c"][k][1] + .5) * w["ch"] * 2; m = 3 if g == 1 else 0; t = t[m:t.shape[0] - m, m:t.shape[1] - m]; x, y = int(cx - t.shape[1] / 2), int(cy - t.shape[0] / 2); x0, y0, x1, y1 = max(0, x), max(0, y), min(dst.shape[1], x + t.shape[1]), min(dst.shape[0], y + t.shape[0]); dst[y0:y1, x0:x1] = t[y0 - y:y1 - y, x0 - x:x1 - x]
        age = lambda k: (b - w["P"][k]) * s.B
        while w["done"] < n and age(w["done"]) > .25: paste(C, w["done"]); w["done"] += 1
        D = C.copy() if w["done"] < n else C
        for k in range(w["done"], n): paste(D, k, 1 + .28 * np.exp(-age(k) * 18))
        p = np.clip((b - q["beat"]) / (q["beats"] - q.get("rest", 1)), 0, 1); z = 1 + (q.get("start_zoom", 2.6) - 1) * (1 - p) ** 2; vw, vh = D.shape[1] / z, D.shape[0] / z; x, y = (D.shape[1] - vw) / 2, (D.shape[0] - vh) / 2; src = D if z > 1.4 else cv2.GaussianBlur(D, (3, 3), 0); k = s.W / vw
        im = np.zeros((s.H, s.W, 3), np.uint8); im[:w["AH"]] = cv2.warpAffine(src, np.float32([[k, 0, -x * k], [0, k, -y * k]]), (s.W, w["AH"]), flags=cv2.INTER_LINEAR)
        if q.get("noun"):
            total = q.get("total", len(w["P"])); c = max(1, round(n / len(w["P"]) * total)); t = f'{c} {q["noun"]}'; m = s.mask(t, "title", (84 if s.tall else 104) * s.k) if n == len(w["P"]) else text_mask(t, s.font("title", (84 if s.tall else 104) * s.k)); base = s.H - int(440 * s.k) if s.tall else s.H - int(58 * s.k) - getattr(s, "DH", 0)
            if s.tall: blend(im, m, int(60 * s.k) - 20, base + getattr(s, "DH", 0) + 2)
            else: blend(im, m, s.W - m.shape[1] - int(40 * s.k), base + getattr(s, "DH", 0) - 24 - s.font("title", 104 * s.k).getmetrics()[0])   # same baseline as the year
        return im
    def slate(s, i, b):
        """End slate: words land one per hit, all lines locked to one width, coloured light bleeding off the letters."""
        q = s.shots[i]; col = np.float32(hexbgr(q.get("color", "#E42A20"))); rows = [r.split(" ") for r in q["lines"]]; words = sum(map(len, rows)); at = q.get("word_beats") or [q["beat"] + 1.5 + .5 * k for k in range(words)]
        if len(at) != words: sys.exit(f"slate has {words} words but {len(at)} word_beats")
        if "slate" not in s.cache:
            W0 = s.W * (.84 if s.tall else .64); lay = []
            for r in rows:
                f0 = s.font("slate", 400); size = int(400 * W0 / f0.getlength(" ".join(r))); f = s.font("slate", size); bb = f.getbbox(" ".join(r)); x = 0; L = []
                for t in r: im1 = Image.new("L", (int(W0) + 80, bb[3] - bb[1] + 40), 0); ImageDraw.Draw(im1).text((40 + x, 20 - bb[1]), t, font=f, fill=255); L.append(np.float32(im1) / 255); x += f.getlength(t + " ")
                lay.append((L, bb[3] - bb[1]))
            tot = sum(h for _, h in lay) + .016 * s.W * (len(lay) - 1); k = min(1, s.H * .62 / tot); s.cache.clear(); s.cache["slate"] = (lay, W0, k)
        lay, W0, k = s.cache["slate"]; gap = .016 * s.W; tot = sum(h for _, h in lay) * k + gap * (len(lay) - 1); y = (s.H - tot) / 2 - 30 * s.k; m = np.zeros((s.H, s.W), np.float32); n = 0
        for L, h in lay:
            for t in L:
                a = np.clip((b - at[n]) * s.B / .06, 0, 1); n += 1
                if a > 0:
                    t = t if k == 1 else cv2.resize(t, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); X = int((s.W - t.shape[1]) / 2); Y = int(y) - int(20 * k); m[Y:Y + t.shape[0], X:X + t.shape[1]] = np.maximum(m[Y:Y + t.shape[0], X:X + t.shape[1]], t * a)
            y += h * k + gap
        if q.get("credit"):
            f = s.font("credit", 30 * s.k); c = text_mask(q["credit"], f).astype(np.float32) / 255 * np.clip((b - at[-1] - 1) * s.B / .35, 0, 1); X, Y = (s.W - c.shape[1]) // 2, int(y - gap + 34 * s.k) - 20; m[Y:Y + c.shape[0], X:X + c.shape[1]] = np.maximum(m[Y:Y + c.shape[0], X:X + c.shape[1]], c)
        push = 1 + .018 * np.clip((b - at[0]) / 6.5, 0, 1); m = cv2.warpAffine(m, np.float32([[push, 0, s.W / 2 * (1 - push)], [0, push, s.H / 2 * (1 - push)]]), (s.W, s.H)); last = max([q for q in at if b >= q] or [0]); hit = 1 + .9 * np.exp(-(b - last) * s.B * 7) if last else 0
        g = cv2.resize(m, (s.W // 4, s.H // 4), interpolation=cv2.INTER_AREA); g = sum(cv2.GaussianBlur(g, (0, 0), r) * a for r, a in ((4, .55), (14, .6), (44, .55))); im = cv2.resize(g, (s.W, s.H))[..., None] * col * .78 * hit; e = cv2.GaussianBlur(m, (0, 0), 1.2)[..., None]; im = im * (1 - e) + col * e; return np.clip(im, 0, 255).astype(np.uint8)

    # ---- one frame
    def shot_at(s, b): return int(np.searchsorted(s.starts, b + 1e-6, side="right") - 1)
    def frame(s, i):
        b = (i + .5) / FPS / s.B; k = s.shot_at(b); q = s.shots[k]; t = q["type"]
        if t == "slate": return s.grain(s.slate(k, b), i, .45)
        if t == "wall": im = s.grain(s.wall(k, b), i, .5 * q.get("grain", 1)); s.captions(im, b, 0); return im
        if t == "black": im = np.zeros((s.H, s.W, 3), np.uint8); s.captions(im, b, 0); return im
        if t == "inset": im = s.inset(k, b); s.captions(im, b, 0); return s.grain(im, i, .35)
        im = s.picture(k, b, s.W, s.H); s.captions(im, b); return s.grain(im, i, q.get("grain", 1))

    def render(s, out):
        tmp = out[:-4] + ".tmp.mp4"
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{s.W}x{s.H}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-maxrate", "14M", "-bufsize", "20M",
                              "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-g", "60", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
        for i in range(s.NF): p.stdin.write(cv2.cvtColor(s.frame(i), cv2.COLOR_BGR2RGB).tobytes())
        p.stdin.close()
        if p.wait(): sys.exit("ffmpeg failed")
        os.replace(tmp, out); return out


def mux(video, audio, out):
    tmp = out[:-4] + ".mux.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-aac_coder", "fast", "-b:a", "320k", "-ar", "48000", "-shortest", "-movflags", "+faststart", tmp], check=True); os.replace(tmp, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film", nargs="?"); p.add_argument("--shape", default="4x3", choices=SHAPES); p.add_argument("--audio"); p.add_argument("--out"); p.add_argument("--stills"); p.add_argument("--board"); p.add_argument("--remux")
    a = p.parse_args()
    if a.remux: mux(a.remux, a.audio, a.out); print(a.out); sys.exit()
    f = Film(a.film, a.shape)
    if a.board:
        cells = []
        for q in f.shots:
            b = q["beat"] + q["beats"] * (.93 if q["type"] in ("wall", "slate") else .5); im = f.frame(int(b * f.B * FPS)); im = cv2.resize(im, (300, int(300 * f.H / f.W)), interpolation=cv2.INTER_AREA); t = f'beat {q["beat"]:g}  {b * f.B:.1f}s'; cv2.rectangle(im, (0, 0), (len(t) * 8 + 8, 20), (0, 0, 0), -1); cv2.putText(im, t, (4, 15), 0, .45, (255, 255, 255), 1, cv2.LINE_AA); cells.append(im)
        n = 6 if not f.tall else 8; cells += [np.zeros_like(cells[0])] * (-len(cells) % n); cv2.imwrite(a.board, np.vstack([np.hstack(cells[i:i + n]) for i in range(0, len(cells), n)]), [1, 88]); print(a.board)
    elif a.stills:
        for b in map(float, a.stills.split(",")): o = f"still_{a.shape}_{b:06.2f}.jpg"; cv2.imwrite(o, f.frame(min(f.NF - 1, int(round(b * f.B * FPS)))), [1, 92]); print(o)
    else:
        if not a.out: p.error("--out is needed to render")
        f.render(a.out); a.audio and mux(a.out, a.audio, a.out); print(f"{a.out}: {f.NF} frames, {f.NF / FPS:.2f} s")
