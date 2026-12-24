#!/usr/bin/env python3
"""take.py NAME ...   reads generated music in score/takes for someone who can't play it back: tempo, how late it starts, how far it is off pitch,
and one line a bar with loudness, four bands, where kick, snare and hat fall on the sixteen steps, and the bass note of every eighth.

Pick the bars you want to cut from this table. `#` is a strong hit, `o` a medium one, `.` a weak one. A drop is worth something when its first
bar has a `#` for the kick on step 1 and the low band jumps by 6 dB or more. A model often lands a drop without its bass: that shows here.
"""
import sys

from desk import STEP, film, np, take
from common import SR, db, hp, lp, lufs

NOTE = "C Db D Eb E F Gb G Ab A Bb B".split()
BAR = STEP * 16


def note(m):
    m = int(round(m))
    return f"{NOTE[m % 12]}{m // 12 - 1}"


def band(m, lo, hi):
    return lp(hp(m, lo), hi)


def attacks(m, lo, hi):
    """How much a band rises within 25 ms, every 5 ms. Low bands are smoothed first, or every swing of a bass note looks like a hit."""
    e = band(m, lo, hi)[:, 0] ** 2
    e = e[: len(e) // 240 * 240].reshape(-1, 240).mean(1)
    n = max(1, int(round(200 / lo)))
    e = np.sqrt(np.convolve(e, np.ones(n) / n, "same"))
    before = np.minimum.reduce([np.r_[np.full(k, e[0]), e[:-k]] for k in range(1, 6)])
    return np.maximum(0, e - before - 0.35 * before)


def tempo(m):
    f = sum(q / (q.max() + 1e-9) for q in (attacks(m, 40, 120), attacks(m, 1500, 9000)))
    t = np.arange(len(f)) * 240 / SR
    base = 60 * film.FPS / film.BEAT
    tries = base * np.linspace(0.996, 1.004, 81)
    return tries[int(np.argmax([np.abs((f * np.exp(-2j * np.pi * t * b * 4 / 60)).sum()) for b in tries]))]


def pitch(s, lo, hi):
    """The strongest line between two frequencies as a MIDI number with cents."""
    if len(s) < 2400:
        return None, 0.0
    n = 1 << 17
    S = np.abs(np.fft.rfft(s * np.hanning(len(s)), n))
    f = np.arange(len(S)) * SR / n
    S = np.where((f > lo) & (f < hi), S, 0)
    i = int(S.argmax())
    return 69 + 12 * np.log2(max(f[i], 1) / 440), float(S[i])


for name in sys.argv[1:]:
    x, late = take(name)
    m = x.mean(1, keepdims=True)
    y = x[late:]
    v = y.mean(1, keepdims=True)
    lines = [pitch(v[k : k + BAR // 2, 0], 60, 1200) for k in range(0, max(1, len(v) - BAR // 2), BAR // 2)]
    strong = max((s for _, s in lines), default=0)
    off = [(p - round(p)) * 100 for p, s in lines if p is not None and s > 0.2 * strong]
    print(f"== {name}: {len(x) / SR:.2f} s, {tempo(m):.2f} BPM (the film counts {60 * film.FPS / film.BEAT:g}), starts {late / SR * 1000:.0f} ms late, {np.median(off) if off else 0:+.0f} cents, {lufs(x):.1f} LUFS, peak {db(np.abs(x).max()):.1f}")
    print("bar  LUFS |  low lomid himid high |kick            |snare           |hat             | bass on the eighths")
    drums = [attacks(v, *b) for b in ((38, 110), (1200, 5000), (7000, 15000))]
    top = [np.percentile(d, 99.7) + 1e-12 for d in drums]
    parts = [band(v, *b)[:, 0] ** 2 for b in ((30, 120), (120, 500), (500, 2500), (2500, 12000))]
    for b in range(int(np.ceil(len(v) / BAR - 0.1))):
        rows = []
        for d, t in zip(drums, top):
            r = ""
            for k in range(16):
                c = (b * BAR + k * STEP) // 240
                w = d[max(0, c - 4) : c + 10]
                w = w.max() if len(w) else 0
                r += "#" if w > 0.55 * t else "o" if w > 0.25 * t else "." if w > 0.1 * t else " "
            rows.append(r)
        bass = [pitch(v[b * BAR + k * 2 * STEP + 600 : b * BAR + (k + 1) * 2 * STEP, 0], 33, 175) for k in range(8)]
        loud = max([s for _, s in bass] + [1e-9])
        names = " ".join((note(p) if p is not None and s > 0.12 * loud else "-").ljust(3) for p, s in bass)
        level = [db(np.sqrt(p[b * BAR : (b + 1) * BAR].mean() + 1e-15)) for p in parts]
        print(f"{b + 1:3d} {lufs(y[b * BAR : (b + 1) * BAR], False):5.1f} | " + "".join(f"{q:5.0f}" for q in level) + f" |{rows[0]}|{rows[1]}|{rows[2]}| {names}")
