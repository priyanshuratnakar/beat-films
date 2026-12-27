#!/usr/bin/env python3
"""Write an original track in code, section by section, on an exact beat grid.

    python3 make_track.py track.json track.wav

Every sound is synthesised here, so there are no samples to clear. The melody is
generated from `seed` unless you give `hook`, so change the seed to get a new tune.
See references/config.md for every field.
"""
import json, os, sys
import numpy as np, soundfile as sf
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt
from common import pop_times, read_audio

SR = 48000
KEYS = dict(zip("C C# D D# E F F# G G# A A# B".split(), [-2, -1, 0, 1, 2, 3, 4, 5, -6, -5, -4, -3]))


def hz(m): return 440 * 2 ** ((m - 69) / 12)
def filt(x, kind, f, order=2): return sosfilt(butter(order, np.array(f) / (SR / 2), kind, output="sos"), x, axis=0)
def T(sec): return np.arange(int(sec * SR)) / SR


class Track:
    def __init__(s, cfg):
        s.cfg, s.B = cfg, 60 / cfg["bpm"]
        s.beats = sum(q["beats"] for q in cfg["sections"])
        s.N = int((s.beats * s.B + 1.0) * SR)
        s.rng = np.random.default_rng(cfg.get("seed", 1))
        s.key = KEYS[cfg.get("key", "D")]
        s.bus = {k: np.zeros((s.N, 2)) for k in ("pluck", "saw", "lead", "bass", "kick", "perc", "fx")}
        s.ducks, s.gates, s.cache = [], [], {}
        dhol = cfg.get("drums", "dhol") == "dhol"
        s.K, s.CL, s.HC, s.HO, s.SN = s.kick(), s.clap(), s.hat(.05, 95), s.hat(.2, 20), s.snare()
        s.LO, s.HI = (s.dhol_low(), s.dhol_high()) if dhol else (s.tom(95), s.rim())
        s.chords = [[c + s.key for c in q] for q in cfg.get("chords", [
            [50, 57, 62, 65, 69], [46, 58, 62, 65, 70], [53, 57, 60, 65, 69], [48, 55, 60, 64, 67]])]
        s.hook_notes = [[n + s.key for n in bar] for bar in cfg["hook"]] if cfg.get("hook") else s.write_hook()

    # ---- placing sounds
    def add(s, bus, x, beat, gain=1., pan=0.):
        i = int(round(beat * s.B * SR))
        if x.ndim == 1:
            x = np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)], 1) * 1.2
        n = min(len(x), s.N - i)
        if i >= 0 and n > 0:
            s.bus[bus][i:i + n] += x[:n] * gain

    # ---- drums
    def kick(s):
        t = T(.48); f = 47 + 150 * np.exp(-t * 34) + 260 * np.exp(-t * 190)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8.5) + .35 * filt(s.rng.standard_normal(len(t)) * np.exp(-t * 380), "high", 2500)
        return np.tanh(x * 2.1) * .8 * np.minimum(1, (.48 - t) * 60)
    def dhol_low(s):
        t = T(.36); f = 72 + 70 * np.exp(-t * 20)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9.5) + .45 * np.sin(2 * np.pi * np.cumsum(f * 1.59) / SR) * np.exp(-t * 17)
        return np.tanh((x + .3 * filt(s.rng.standard_normal(len(t)) * np.exp(-t * 90), "band", (300, 2200))) * 1.7) * .7
    def dhol_high(s):
        t = T(.15); x = .55 * np.sin(2 * np.pi * 430 * t) * np.exp(-t * 42) + .4 * np.sin(2 * np.pi * 905 * t) * np.exp(-t * 60)
        return np.tanh((x + .95 * filt(s.rng.standard_normal(len(t)) * np.exp(-t * 85), "band", (1400, 7500))) * 1.6) * .5
    def tom(s, f0):
        t = T(.3); return np.tanh(np.sin(2 * np.pi * np.cumsum(f0 + 60 * np.exp(-t * 30)) / SR) * np.exp(-t * 11) * 1.6) * .6
    def rim(s):
        t = T(.09); return (np.sin(2 * np.pi * 1650 * t) * np.exp(-t * 90) + .6 * filt(s.rng.standard_normal(len(t)) * np.exp(-t * 130), "high", 2500)) * .4
    def clap(s):
        t = T(.26); e = np.exp(-t * 20) * .7
        for d in (0, .011, .022): e = e + np.where(t >= d, np.exp(-np.maximum(0, t - d) * 220), 0)
        return filt(s.rng.standard_normal(len(t)) * e, "band", (900, 7800)) * .6
    def hat(s, d, k):
        t = T(d); return filt(s.rng.standard_normal(len(t)) * np.exp(-t * k), "high", 7500) * .45
    def snare(s):
        t = T(.2); return (np.sin(2 * np.pi * (185 + 90 * np.exp(-t * 60)) * t) * np.exp(-t * 26) * .6 + filt(s.rng.standard_normal(len(t)) * np.exp(-t * 24), "high", 1500) * .75) * .6
    def crash(s, d=3.2):
        t = T(d); return np.stack([filt(s.rng.standard_normal(len(t)), "high", 3200) for _ in "lr"], 1) * (np.exp(-t * 1.7) * np.minimum(1, t * 900))[:, None] * .4
    def boom(s, d=3.):
        t = T(d); return np.tanh(np.sin(2 * np.pi * np.cumsum(31 + 62 * np.exp(-t * 5)) / SR) * np.exp(-t * 1.5) * 1.8) * .9
    def riser(s, beats, g):
        n = int(beats * s.B * SR); u = np.linspace(0, 1, n); x = s.rng.standard_normal((n, 2)); out = np.zeros((n, 2)); S = 40
        for k in range(S):
            a, b = k * n // S, (k + 1) * n // S; c = 300 * 30 ** (k / S); w = max(0, a - 2000)
            out[a:b] = filt(x[w:b], "band", (c * .7, min(c * 1.6, 20000)))[a - w:]
        tone = np.sin(2 * np.pi * np.cumsum(200 * 2 ** (u * 2.2)) / SR)
        return (out * .8 + .16 * tone[:, None]) * (u ** 2.1)[:, None] * g

    # ---- pitched sounds
    def pluck(s, m, dur=1.6, glide=0, bright=1., dec=1.):
        """The melodic voice: sitar (buzzing, glides into the note), bell, or synth."""
        k = (m, dur, glide, bright, dec)
        if k in s.cache: return s.cache[k]
        kind = s.cfg.get("lead", "sitar"); t = T(dur); f0 = hz(m); out = np.zeros(len(t))
        if kind == "bell":
            for r, a, d in ((1, 1, 2.2), (2, .5, 3.5), (2.76, .42, 5), (5.4, .22, 9), (8.9, .1, 14)):
                if f0 * r < 16000: out += a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * d * dec)
            out *= .75
        elif kind == "synth":
            out = filt(sum(2 * ((f0 * q * t) % 1) - 1 for q in (.996, 1, 1.004)), "low", min(9000, 1200 + 3500 * bright)) * np.exp(-t * 4 * dec) * .55
        else:
            f = f0 * 2 ** ((glide * np.exp(-t * 38)) / 12) * (1 + .0016 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t * 3, 0, 1))
            ph = 2 * np.pi * np.cumsum(f) / SR; peak = 2.5 + 11 * bright * np.exp(-t * 5.5)
            for h in range(1, min(26, int(15000 / f0)) + 1):
                a = (1 / h ** .9) * np.exp(-t * dec * (1.7 + .33 * h)) * (1 + 2.6 * np.exp(-((h - peak) / 2.1) ** 2))
                out += a * np.sin(ph * h * np.sqrt(1 + .00009 * h * h) + h * 1.3)
            out = np.tanh((out + filt(s.rng.standard_normal(len(t)) * np.exp(-t * 420) * .5, "high", 1800)) * .55)
        s.cache[k] = out * np.minimum(1, t * 2500) * np.minimum(1, (dur - t) * 40) * .55
        return s.cache[k]
    def drone_note(s, m, dur=3.4):
        t = T(dur); f0 = hz(m); out = np.zeros(len(t)); pk = 3 + 16 * np.exp(-t * 1.5)
        for h in range(1, 30):
            if f0 * h > 9000: break
            out += (1 / h) * np.exp(-t * (.55 + .045 * h)) * (1 + 3 * np.exp(-((h - pk) / 2.4) ** 2)) * np.sin(2 * np.pi * f0 * h * t + h)
        return out * np.minimum(1, t * 60) * np.minimum(1, (dur - t) * 4) * .12
    def saws(s, notes, dur, det=.13, v=7, cut=(9000, 9000), seed=1):
        r = np.random.default_rng(seed); n = int(dur * SR); t2 = np.arange(n * 2) / (SR * 2); L = np.zeros(n * 2); R = np.zeros(n * 2)
        for m in notes:
            for i in range(v):
                d = (i - (v - 1) / 2) / ((v - 1) / 2 or 1) * det; w = 2 * ((hz(m + d) * t2 + r.random()) % 1) - 1; p = i / (v - 1 or 1)
                L += w * (1 - p * .8); R += w * (.2 + p * .8)
        x = np.stack([resample_poly(L, 1, 2), resample_poly(R, 1, 2)], 1) / (len(notes) * v) ** .5
        if cut[0] == cut[1]: x = filt(x, "low", cut[0])
        else:   # opening filter: crossfade between short, differently filtered slices
            out = np.zeros_like(x); S = 24
            for k in range(S):
                a, b = k * n // S, (k + 1) * n // S; w0 = max(0, a - 3000)
                seg = filt(x[w0:min(n, b + 500)], "low", cut[0] * (cut[1] / cut[0]) ** (k / (S - 1)))[a - w0:]; e = min(len(seg), b - a + 400); f = np.ones(e)
                if k: f[:400] = np.linspace(0, 1, 400)[:len(f[:400])]
                if k < S - 1 and e > 400: f[-400:] *= np.linspace(1, 0, 400)
                out[a:a + e] += seg[:e] * f[:, None]
            x = out
        t = np.arange(n) / SR; return x * (np.minimum(1, t * 200) * np.minimum(1, (dur - t) * 120))[:, None] * .3
    def bassnote(s, m, dur, cut=900, dist=2.4):
        t = T(dur); f = hz(m); x = filt(.55 * (2 * ((f * t) % 1) - 1) + .45 * (2 * ((f * 1.006 * t + .3) % 1) - 1), "low", cut)
        return np.tanh((x + .9 * np.sin(2 * np.pi * f * t)) * dist) * .5 * np.minimum(1, t * 300) * np.minimum(1, (dur - t) * 90)

    # ---- the tune
    def write_hook(s):
        """Four bars of eighths: chord notes on the accents, steps of the scale in between."""
        r = np.random.default_rng(s.cfg.get("seed", 1) + 100); scale = [n + s.key for n in range(60, 90) if (n - 50) % 12 in (0, 2, 3, 5, 7, 8, 10)]
        bars, last = [], 74 + s.key
        for ch in s.chords:
            tones = [n for n in range(67 + s.key, 82 + s.key) if n % 12 in {c % 12 for c in ch}]; bar = []
            for k in range(8):
                if k in (0, 3, 6): opts = sorted(tones, key=lambda n: abs(n - last) + (3 if n == last else 0))[:3]
                else: opts = [n for n in scale if 1 <= abs(n - last) <= 4 and 67 + s.key <= n <= 81 + s.key] or tones
                last = int(r.choice(opts)); bar.append(last)
            bars.append(bar)
        return bars
    ACC = [1, .55, .62, .95, .55, .62, .9, .6]
    def hook(s, b0, b1, g=1., bright=1., up=0, bus="pluck", ornament=True, bar0=0, echo=.3):
        for k in range(int((b1 - b0) * 2)):
            b = b0 + k / 2; m = s.hook_notes[(k // 8 + bar0) % 4][k % 8] + up; gl = (-2 if k % 8 == 3 else 1 if k % 8 == 6 else 0) if ornament else 0
            x = s.pluck(m, 1.5, gl, bright); p = .35 * np.sin(k * 1.9); a = g * s.ACC[k % 8]
            s.add(bus, x, b, a, p); s.add(bus, x, b + .75, a * echo, -p * 1.6); s.add(bus, x, b + 1.5, a * echo * .42, p * 1.6)
    def drone(s, b0, b1, g):
        if s.cfg.get("drone", True):
            for k in range(int((b1 - b0) / 2)): s.add("pluck", s.drone_note([57, 62, 62, 50][k % 4] + s.key), b0 + 2 * k, g * .36, [-.3, .3, -.1, .1][k % 4])
    def slow_line(s, b0, notes, dur=2.6):
        for b, m, g in notes:
            x = s.pluck(m, dur, -2 if b == notes[0][0] else 0, .75, .7)
            for d, q, p in ((0, 1, 0), (.75, .33, .5), (1.5, .17, -.5)): s.add("pluck", x, b0 + b + d, g * q, p)
    def hands(s, b, k=1.):
        """One bar of sixteenths for the low and high hand drum."""
        for i in range(16):
            s.add("perc", s.HC, b + i / 4, [.46, .2, .4, .24][i % 4] * k, .25 if i % 2 else -.2)
            if i in (0, 3, 6, 8, 11, 14): s.add("perc", s.LO, b + i / 4, .66 * k, -.1)
            elif i in (2, 4, 7, 10, 12, 13, 15): s.add("perc", s.HI, b + i / 4, .5 * k, .2)

    # ---- sections; b0 is the first beat, n the length in beats
    def prologue(s, b0, n):
        """Big single hits with drums walking under them. For a cold open."""
        s.drone(b0, b0 + n, 1.); s.add("fx", s.boom(3.), b0, .8)
        for k in range(n):
            m = s.hook_notes[k // 8 % 4][k % 8]; x = s.pluck(m, 2.2, -2 if k % 6 == 0 else 0, .95, .8); s.add("pluck", x, b0 + k, .72, .25 * np.sin(2 * k)); s.add("pluck", x, b0 + k + .75, .22, -.4)
            if k: s.add("kick", s.K, b0 + k, .7); s.add("perc", s.LO, b0 + k, .6, -.1); s.add("perc", s.HI, b0 + k + .5, .34, .2)
        for k in range(4): s.add("perc", s.HI, b0 + n - 1 + k / 4, .6 + .05 * k, -.3 + .2 * k)
    def intro(s, b0, n):
        """Melody nearly alone. Pulse arrives half way."""
        h = b0 + n / 2; s.drone(b0, b0 + n, .8); s.hook(b0, h, .62, .55); s.hook(h, b0 + n, .76, .8, bar0=int(n / 2) // 4)
        for k in range(n // 3, n): s.add("kick", s.K, b0 + k, .34 if k % 2 == 0 else .22)
        for k in range(n // 2, n): s.add("perc", s.HI, b0 + k + .5, .28, .2)
        for q in (2, 1.5, 1, .75, .5, .25): s.add("perc", s.HC, b0 + n - q, .4, .2)
    def groove(s, b0, n):
        s.hook(b0, b0 + n, .8, 1.)
        for k in range(n):
            b = b0 + k; s.add("kick", s.K, b, .78); s.ducks.append((b, .45, .3))
            for o, g, p in ((.5, .55, .25), (.25, .22, -.3), (.75, .26, -.2)): s.add("perc", s.HC, b + o, g, p)
            if k % 2: s.add("perc", s.CL, b, .55); s.add("perc", s.HI, b + .5, .42, -.25)
            if k % 4 == 0: s.add("perc", s.LO, b, .5)
        for i in range(0, n, 4):
            r = s.chords[i // 4 % 4]; d = min(4, n - i); s.add("bass", s.bassnote(r[0] - 12, d * s.B * .97, 380, 1.6), b0 + i, .42); s.add("saw", s.saws(r[1:], d * s.B, cut=(500, 1500), seed=i + 1), b0 + i, .6)
    def hold(s, b0, n):
        """Everything stops but a slow line: the breath before the build."""
        s.drone(b0, b0 + n, .95); s.slow_line(b0, [(k, 74 + s.key - [0, 2, 5, 9][k % 4], [.95, .7, .75, .8][k % 4]) for k in range(n)]); s.add("fx", s.boom(2.4), b0, .55); s.add("fx", s.riser(n / 2, .35), b0 + n / 2)
    def build(s, b0, n):
        s.hook(b0, b0 + n - 4, .8, 1.15); s.hook(b0 + n - 4, b0 + n, .8, 1.2, bar0=3); s.hook(b0 + n - 4, b0 + n, .34, 1.3, 12, ornament=False, bar0=3, echo=.2); s.add("fx", s.crash(1.6), b0, .55)
        bars = n // 4
        for i in range(bars):
            r = s.chords[i % 4]; b = b0 + 4 * i; lo, hi = 900 * 7.2 ** (i / bars), 900 * 7.2 ** ((i + 1) / bars); s.add("saw", s.saws(r[1:], 4 * s.B, cut=(lo, hi), seed=10 + i), b, .78)
            for e in range(8): s.add("bass", s.bassnote(r[0] - 12 + (12 if e in (3, 7) else 0), s.B * .46, 420 * 2.8 ** (i / bars), 2.), b + e / 2, .5)
            for k in range(4 if i < bars - 1 else 2): s.add("kick", s.K, b + k, .95); s.ducks.append((b + k, .6, .34)); (k % 2 and i < bars - 1) and s.add("perc", s.CL, b + k, .66)
            s.hands(b, .8 if i else .6)
        for k in range(8): s.add("perc", s.SN, b0 + n - 4 + k / 4, .3 + .03 * k)
        for k in range(16): s.add("perc", s.SN, b0 + n - 2 + k / 8, .42 + .024 * k)
        s.add("fx", s.riser(min(8, n), .62), b0 + n - min(8, n))
    def silence(s, b0, n):
        """A real stop. One low thud, room for one spoken line, then the drop."""
        s.gates.append((b0, b0 + n)); s.add("fx", s.boom(1.8), b0, .62); low = filt(s.K, "low", 140)
        for k in (1, 2):
            if k < n: s.add("kick", low, b0 + k, .34); s.add("kick", low, b0 + k + .3, .2)
    def drop(s, b0, n, up=0):
        s.add("fx", s.boom(3.2), b0, .95); s.add("fx", s.crash(3.6), b0, .95)
        for i in range(n // 4):
            r = [q + up for q in s.chords[i % 4]]; b = b0 + 4 * i; top = [r[1], r[2], r[3], r[4], r[2] + 12]
            if i and i % 2 == 0: s.add("fx", s.crash(2.6), b, .7)
            for st, ln in ((0, 1.42), (1.5, 1.42), (3, .96)): s.add("saw", s.saws(top, ln * s.B, det=.17, cut=(10500, 10500), seed=30 + i), b + st, 1.12)
            for e in range(8): s.add("bass", s.bassnote(r[0] - 12 + (12 if e == 7 else 0), s.B * .47, 1500, 3.2), b + e / 2, .74 if e % 2 else .6)
            for k in range(4):
                s.add("kick", s.K, b + k, 1.12); s.ducks.append((b + k, .82, .36)); s.add("perc", s.HO, b + k + .5, .62, .15)
                if k % 2: s.add("perc", s.CL, b + k, .85); s.add("perc", s.SN, b + k, .35)
            s.hands(b, 1.05)
            for k in range(8): s.add("lead", s.saws([s.hook_notes[i % 4][k] + up], s.B * .46, det=.1, v=3, cut=(6500, 6500), seed=k + 1), b + k / 2, .4 * s.ACC[k])
        s.hook(b0, b0 + n, .92, 1.4, up, "lead"); s.hook(b0, b0 + n, .42, 1.4, 12 + up, "lead", ornament=False, echo=.22)
    def lift(s, b0, n): s.drop(b0, n, up=2); s.top = 2
    def wall(s, b0, n):
        """Strip back, then stack up. Sits under a logo wall or a fast list."""
        s.add("fx", s.boom(2.6), b0, .7); s.add("fx", s.crash(1.8), b0, .45); s.hook(b0, b0 + n, .7, 1.2, 0, "lead", bar0=2); bars = n // 4
        for i in range(bars):
            r = s.chords[(2 + i) % 4]; b = b0 + 4 * i; s.add("saw", s.saws(r[1:], 4 * s.B, cut=(700 * 12 ** (i / bars), 700 * 12 ** ((i + 1) / bars)), seed=50 + i), b, .95)
            for e in range(8): s.add("bass", s.bassnote(r[0] - 12 + (12 if e in (3, 7) else 0), s.B * .46, 500 * 2.6 ** (i / bars), 2.6), b + e / 2, .56)
            for k in range(4):
                if b + k < b0 + n - 1.5: s.add("kick", s.K, b + k, 1.); s.ducks.append((b + k, .6, .34)); k % 2 and s.add("perc", s.CL, b + k, .7)
            s.hands(b, .9)
        for k in range(16): s.add("perc", s.SN, b0 + n - 2 + k / 8, .44 + .026 * k)
        s.add("fx", s.riser(n, .66), b0)
    def end(s, b0, n):
        """One last hit, then the melody alone says the title."""
        up = getattr(s, "top", 0); fade = lambda x: x * np.linspace(1, 0, len(x)).reshape([-1] + [1] * (x.ndim - 1)) ** 1.3
        s.add("kick", s.K, b0, 1.05); s.add("fx", s.boom(3.4), b0, .9); s.add("fx", s.crash(3.4), b0, .6)
        s.add("saw", fade(s.saws([c + up for c in s.chords[0]], 3.4 * s.B, det=.15, cut=(7000, 500), seed=77)), b0, 1.05); s.add("bass", fade(s.bassnote(s.chords[0][0] - 12 + up, 2.2 * s.B, 500, 2.)), b0, .5); s.drone(b0, b0 + n, .95)
        h = 74 + s.key + up; s.slow_line(b0, [(b, h + d, g) for b, d, g in ((1.5, 0, .7), (2, 2, .65), (2.5, 3, .7), (3.5, 2, .5), (4, -2, .6), (5, 0, .85)) if b < n], 3.2)

    # ---- mix and master
    LEVEL = dict(prologue=.95, intro=.7, groove=.66, hold=.62, build=.61, silence=.62, drop=.55, lift=.55, wall=.6, end=.75)
    def mix(s):
        b = 0; pts = []
        for q in s.cfg["sections"]:
            if q["type"] in ("build", "drop", "lift", "wall") and q["beats"] % 4: sys.exit(f'{q["type"]} needs a multiple of 4 beats')
            getattr(s, q["type"])(b, q["beats"]); v = q.get("level", 1) * s.LEVEL[q["type"]]; pts += [(b + .01, v), (b + q["beats"], v)]; b += q["beats"]
        sc = np.ones(s.N); gate = np.ones(s.N)
        for b, depth, rel in s.ducks:
            i = int(b * s.B * SR); n = int(rel * SR); e = 1 - depth * (1 - np.linspace(0, 1, n)) ** 1.6; j = min(s.N, i + n); sc[i:j] = np.minimum(sc[i:j], e[:j - i])
        for a, b in s.gates:
            i, j, f = int(a * s.B * SR), int(b * s.B * SR), int(.006 * SR); gate[i:j] = 0; gate[max(0, i - f):i] = np.linspace(1, 0, f)[-min(f, i):] if i else gate[:0]
        def room(d, lp, seed):
            t = T(d); x = np.random.default_rng(seed).standard_normal((len(t), 2)) * np.exp(-t * 6.9 / d)[:, None]; x[:int(.012 * SR)] *= .2; x = filt(filt(x, "low", lp), "high", 260); return x / np.sqrt((x ** 2).sum(0))
        rev = lambda x, I: np.stack([fftconvolve(x[:, c], I[:, c])[:s.N] for c in (0, 1)], 1)
        hall, small = room(2.8, 6500, 3), room(.7, 8000, 4); u = s.bus; g, S = gate[:, None], sc[:, None]; lev = np.interp(np.arange(s.N) / SR / s.B, *zip(*pts))[:, None]
        p, w, l, d = u["pluck"] * g, u["saw"] * g * S, u["lead"] * g * (.55 + .45 * S), u["perc"] * g
        m = (p + rev(p, hall) * .42) * .95 * lev * (.6 + .4 * S) + (w + rev(w, hall) * .22) * 2. + (l + rev(l, hall) * .3) * 1.15 + filt(u["bass"] * g, "high", 28) * S * 1.25 + u["kick"] * .92 + (d + rev(d, small) * .22) * .74 + (u["fx"] + rev(u["fx"], hall) * .25) * .5
        return m / np.abs(m).max()
    def extras(s, m):
        """Logo-wall pops and any real recording laid over the music."""
        def put(x, t, g):
            i = int(t * SR); n = min(len(x), s.N - i)
            if i >= 0 and n > 0: m[i:i + n] += x[:n] * g
        steps = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24]; t = T(.12)
        for q in s.cfg.get("pops", []):
            P = pop_times(q["beat"], q["beats"], q["count"])
            for k, b in enumerate(P):
                f = 520 * 2 ** (steps[int(k / len(P) * len(steps))] / 12); x = np.sin(2 * np.pi * f * t * (1 + .25 * np.exp(-t * 60))) * np.exp(-t * 48) + .9 * filt(s.rng.standard_normal(len(t)) * np.exp(-t * 230), "band", (2200, 9000))
                pan = .6 * np.sin(k * 2.3); put(np.stack([x * (1 - pan) * .8, x * (1 + pan) * .8], 1), b * s.B, .115 / max(1, (np.abs(P - b) < .25).sum()) ** .42)
        for q in s.cfg.get("overlays", []):
            x = read_audio(q["file"], SR); x = x[int(q.get("in", 0) * SR):int(q["out"] * SR) if "out" in q else None]
            x = filt(x, "band", (110, 7500)); x /= np.abs(x).max(); x = np.tanh(x * 2.4) / np.tanh(2.4); f = min(len(x) // 4, int(.04 * SR)); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
            t0 = q["end_beat"] * s.B - len(x) / SR if "end_beat" in q else q["beat"] * s.B; put(np.stack([x, x], 1), t0, q.get("gain", .42)); print(f'overlay {os.path.basename(q["file"])}: beats {t0 / s.B:.2f} to {t0 / s.B + len(x) / SR / s.B:.2f}')
        return m
    def master(s, m, ceil=.84):
        H = 48; a = np.abs(m).max(1); a = a[:len(a) // H * H].reshape(-1, H).max(1); e = np.zeros(len(a)); up, dn, p = np.exp(-H / SR / .012), np.exp(-H / SR / .16), 0.
        for i, q in enumerate(a): c = up if q > p else dn; p = c * p + (1 - c) * q; e[i] = p
        e = np.interp(np.arange(len(m)), np.arange(len(e)) * H + H / 2, e); m = m * np.where(e > .3, (np.maximum(e, 1e-9) / .3) ** -.45, 1.)[:, None]
        m = np.tanh(m * s.cfg.get("loudness", 1.95) * .9) / .9; a = np.abs(m).max(1); L = 240; pk = sliding_window_view(np.r_[a, np.zeros(L)], L + 1).max(1); g = np.minimum(1, ceil / np.maximum(pk, 1e-9)); k = np.hanning(2 * L + 1); g = np.convolve(np.pad(g, L, mode="edge"), k / k.sum(), "valid")
        m = m * np.minimum(g, ceil / np.maximum(a, 1e-9))[:, None]
        true_peak = max(np.abs(resample_poly(m[:, c], 4, 1)).max() for c in (0, 1)); m *= min(1, .80 / true_peak)   # about -2 dB between samples: AAC adds up to 1.5 dB and must not clip
        i = int(.9 * SR); m[-i:] *= (np.linspace(1, 0, i) ** 1.5)[:, None]; return m


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    cfg = json.load(open(sys.argv[1])); tr = Track(cfg); out = tr.master(tr.extras(tr.mix())); sf.write(sys.argv[2], out.astype(np.float32), SR, subtype="PCM_24")
    b = 0; print(f'{sys.argv[2]}: {len(out) / SR:.2f} s, {tr.beats} beats at {cfg["bpm"]} BPM')
    for q in cfg["sections"]:
        i, j = int(b * tr.B * SR), int((b + q["beats"]) * tr.B * SR); print(f'  beat {b:>5} {q["type"]:<9} {q["beats"]:>3} beats  {b * tr.B:6.2f} s  level {20 * np.log10(np.sqrt((out[i:j] ** 2).mean()) + 1e-9):6.1f} dB'); b += q["beats"]
    print("melody (MIDI):", tr.hook_notes)
