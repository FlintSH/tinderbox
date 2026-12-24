"""desk.py: the bench on which the score is put together. Time is film bar and step (16 a bar), both as in the plan: bar 1, step 0 is the first frame.

Two things go on it. Pieces cut out of generated takes: `D.take(...)`. And hits of its own, made here, layered on the frames that matter:
a generated take comes close to a drop, but it never lands exactly on the frame, and often it lands without its bass.
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from common import N, SPF, SR, fades, film, g, hp, load, lp, np, zp  # noqa: E402

STEP = film.STEP * SPF  # samples of a sixteenth
PRE = 192  # every sound on this desk has its attack on this sample
CENTS = 0  # takes are often a few cents off. take.py prints how many, and everything made here follows
TAIL = SR  # room behind the last frame


def at(bar, step=0):
    return int(round(((bar - 1) * 16 + step) * STEP))


# ---------- pieces of takes ----------
_takes = {}


def lead(x):
    """How late a take is, from its strongest attacks near the steps. Generated music starts about 27 ms after its own zero."""
    e = np.convolve(np.abs(hp(x.mean(1, keepdims=True), 900)[:, 0]), np.ones(48) / 48, "same")
    r = []
    for k in range(4, int(len(x) / STEP) - 2, 4):
        c = k * STEP + int(0.027 * SR)
        w, before = e[c - 960 : c + 960], e[c - 2400 : c - 1100].max()
        if w.max() > 5 * before and w.max() > 0.15 * e.max():
            r.append(c - 960 + int(np.argmax(w > 0.3 * w.max())) - k * STEP)
    return int(np.median(r)) if r else int(0.027 * SR)


def take(name):
    if name not in _takes:
        p = glob.glob(f"{HERE}/takes/{name}.*")
        if not p:
            raise SystemExit(f"there is no take called {name} in audio/score/takes")
        x = load(p[0])
        _takes[name] = (x, lead(x))
    return _takes[name]


def cut(name, bar, step, steps, out=0.004):
    """`steps` sixteenths out of a take, from bar.step of the take, with the attack where it has to be."""
    x, late = take(name)
    pre = int(0.003 * SR)
    a = late + at(bar, step) - pre
    y = x[max(0, a) : a + int(steps * STEP) + pre]
    y = np.vstack([np.zeros((max(0, -a), 2)), y])
    return np.vstack([np.zeros((PRE - pre, 2)), fades(y, 0.0012, out)])


def bands(y, lo=0, mid=0, hi=0, split=(140, 2600)):
    """Three faders in dB without any shift in phase, so that parts of a take can make room for hits of our own."""
    a, c = zp(y, "low", split[0]), zp(y, "high", split[1])
    return a * g(lo) + (y - a - c) * g(mid) + c * g(hi)


# ---------- sounds made here ----------
NOTES = {"C": 0, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "Gb": 6, "G": 7, "Ab": 8, "A": 9, "Bb": 10, "B": 11}


def midi(n):
    return n if not isinstance(n, str) else 12 * (int(n[-1]) + 1) + NOTES[n[:-1]]


def hz(n):
    return 440 * 2 ** ((midi(n) + CENTS / 100 - 69) / 12)


def ready(x):
    x = np.stack([x, x], 1) if x.ndim == 1 else x
    return np.vstack([np.zeros((PRE, 2)), fades(x, 0.0002, 0.008)])


def seconds(s):
    return np.arange(int(s * SR)) / SR


def kick(v=1.0):
    t = seconds(0.42)
    f = 47 * (1 + 3.2 * np.exp(-t / 0.018) + 0.6 * np.exp(-t / 0.06))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.13)
    click = hp(np.random.default_rng(3).standard_normal((len(t), 1)), 1800)[:, 0] * np.exp(-t / 0.0018)
    return ready(np.tanh(2.2 * (body + 0.25 * click)) * 0.8 * v)


def snare(v=1.0):
    t = seconds(0.3)
    n = np.random.default_rng(5).standard_normal((len(t), 2))
    n = lp(hp(n, 900), 9500) * (0.75 * np.exp(-t / 0.045) + 0.25 * np.exp(-t / 0.11))[:, None]
    f = 188 * (1 + 0.5 * np.exp(-t / 0.01))
    b = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.05)
    return ready(np.tanh(1.6 * (n * 0.5 + b[:, None] * 0.7)) * 0.7 * v)


def hat(v=1.0, open_=0.0):
    t = seconds(0.05 + 0.2 * open_)
    n = np.random.default_rng(7).standard_normal((len(t), 2))
    return ready(hp(n, 7200, 4) * np.exp(-t / (0.009 + 0.06 * open_))[:, None] * 0.35 * v)


def crash(v=1.0):
    t = seconds(2.4)
    n = np.random.default_rng(9).standard_normal((len(t), 2))
    return ready(lp(hp(n, 2600), 11000) * (0.6 * np.exp(-t / 0.12) + 0.4 * np.exp(-t / 0.7))[:, None] * 0.35 * v)


def sub(n, length=0.5, v=1.0, punch=1.2):
    """A sine an ear feels more than it hears. `punch` lets its first moment start higher."""
    t = seconds(length + 0.12)
    f = hz(n) * (1 + punch * np.exp(-t / 0.022))
    x = np.tanh(1.5 * np.sin(2 * np.pi * np.cumsum(f) / SR)) + 0.12 * np.sin(4 * np.pi * np.cumsum(f) / SR)
    return ready(x * np.minimum(1, t / 0.002) * np.where(t > length, np.exp(-(t - length) / 0.03), 1) * 0.5 * v)


def partials(f, t, cutoff, top=11000, odd=1.0):
    """A saw made of its partials, so nothing folds back. The filter can move."""
    x = np.zeros(len(t))
    for k in range(1, int(min(60, top / f)) + 1):
        x += np.sin(2 * np.pi * f * k * t + k) / k * (1 + (f * k / cutoff) ** 4) ** -0.5 * (odd if k % 2 else 1)
    return x


def pluck(n, v=0.8, ring=1.0):
    """A dry muted key: the higher a partial, the sooner it is gone."""
    f, t = hz(n), seconds(0.8 * ring)
    x = sum(np.sin(2 * np.pi * f * k * (1 + 0.00018 * k * k) * t + k) * k**-1.15 * (1 if k % 2 else 0.55) * np.exp(-t / (0.2 * ring / (1 + 0.42 * (k - 1)))) for k in range(1, int(min(40, 9000 / f)) + 1))
    x = x + hp(np.random.default_rng(int(f)).standard_normal((len(t), 1)), 2500)[:, 0] * np.exp(-t / 0.0016) * 0.5 * v
    return ready(np.tanh(1.6 * x * np.minimum(1, t / 0.0004)) / 1.6 * 0.4 * v)


def stab(notes, v=0.8, length=0.11, bright=1.0):
    """A hard short chord: detuned saws, a filter that snaps shut, then the drive."""
    t = seconds(length + 0.07)
    cutoff = (700 + 5200 * bright * np.exp(-t / 0.045) + 1400 * bright) * (0.6 + 0.5 * v)
    y = np.zeros((len(t), 2))
    for n in notes:
        for d, p in ((-7, -0.6), (0, 0), (7, 0.6)):
            y += partials(hz(n) * 2 ** (d / 1200), t, cutoff)[:, None] * np.array([1 - p, 1 + p]) * 0.3
    y = np.tanh(3 * y / np.sqrt(len(notes))) * 0.5
    return ready(hp(y, 130) * (np.minimum(1, t / 0.0006) * np.where(t > length, np.exp(-(t - length) / 0.012), 1))[:, None] * v)


def grind(n, v=0.8, length=0.09, bright=1.0):
    """The bass of a machine: a filtered saw, driven, with a clean octave under it."""
    f, t = hz(n), seconds(length + 0.05)
    x = np.tanh(3.2 * partials(f, t, 160 + 1700 * bright * np.exp(-t / 0.05) + 420 * bright, 7000, 1.4)) * 0.42
    x = x + 0.35 * np.sin(2 * np.pi * (f if f < 60 else f / 2) * t)
    return ready(x * np.minimum(1, t / 0.0012) * np.where(t > length, np.exp(-(t - length) / 0.008), 1) * v)


class Desk:
    """Buses of sound on the grid of the film. Each bus becomes a stem."""

    def __init__(self):
        self.bus = {}
        self.takes = set()

    def put(self, bus, bar, step, y, db=0.0, side=0.0, ms=0.0):
        a = at(bar, step) - PRE + int(ms * 48)
        size = N + TAIL
        o, e = max(0, -a), min(len(y), size - a)
        if e > o:
            b = self.bus.setdefault(bus, np.zeros((size, 2)))
            b[a + o : a + e] += y[o:e] * g(db) * np.array([1 - max(0, side), 1 + min(0, side)])

    def take(self, bar, step, name, from_bar, from_step, steps, lo=0, mid=0, hi=0, db=0.0, out=0.004):
        """Puts `steps` sixteenths of a take on bar.step of the film. lo, mid, hi are faders in dB, -60 is out."""
        y = cut(name, from_bar, from_step, steps, out)
        self.takes.add(name)
        self.put("take", bar, step, bands(y, lo, mid, hi) if lo or mid or hi else y, db)

    def slam(self, bar, step=0, db=0.0, note="Eb1", length=0.55):
        """The hit for the frames that matter: kick, sub and a snap on one sample. Layer it over the take."""
        self.put("hits", bar, step, kick(), db)
        self.put("hits", bar, step, sub(note, length), db - 1)
        self.put("hits", bar, step, snare(0.7), db - 8)
