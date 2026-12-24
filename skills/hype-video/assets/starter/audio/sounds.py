"""sounds.py: every effect a cue can ask for (scripts/film.py lists the names). make(cue) returns the samples and the onset, the point that has to
land on the frame. Finished sounds are kept in cache/ until this file, a recording or the cue changes.

Each sound is a few dry recordings cut hard and layered on one point, with a short tuned body under them. The recordings are in recordings/<name>.*,
recordings/README.md has the prompts. Where one is missing a synthetic stand-in plays, so timing and mix work from the first day. Stand-ins are
not good enough to publish, and check.py --final fails while one is in use.

What was learnt the hard way: a pitch that bends sounds like a cartoon spring, a short sine like a water drop, noise that swells and fades like a sigh,
a row of creaks like a frog, many low notes at once growl, and a tick with a tone in it beeps when it comes thirty times. Dry, short, cut hard.
"""
import glob
import hashlib
import json
import zlib

from common import HERE, SR, SPF, db, fades, film, g, hp, load, lp, np, os, pan, small_room
from scipy.signal import oaconvolve

CONFIG = json.load(open(f"{HERE}/config.json"))
ROOT_HZ = CONFIG["root_hz"]  # the key of the score, an octave where a kick lives. Every body is a multiple of it
RECORDINGS = ("blade", "button", "tick", "latch", "slab", "shear", "chip", "rail", "air", "switch", "collapse", "metal", "type")
stand_ins_used = set()
_loaded = {}

# ---------- the toolbox ----------


def env(m, ms=1.0):
    n = max(1, int(SR * ms / 1000))
    c = np.cumsum(np.r_[0, m * m])
    i = np.arange(len(m))
    a, b = np.maximum(0, i - n // 2), np.minimum(len(m), i + n - n // 2)
    return np.sqrt((c[b] - c[a]) / n)


def onset(x, share=0.25):
    """The first moment the 1 ms level passes a quarter of its peak."""
    e = env(x.mean(1) if x.ndim == 2 else x)
    return int(np.argmax(e > e.max() * share))


def unit(x):
    return x / (np.abs(x).max() + 1e-12)


def decay(x, ms):
    return x * np.exp(-np.arange(len(x)) / (ms * SR / 1000))[:, None]


def rec(name):
    """A recording at 48 kHz, or its stand-in."""
    if name not in _loaded:
        p = [q for q in sorted(glob.glob(f"{HERE}/recordings/{name}.*")) if not q.endswith(".md")]
        x = load(p[0]) if p else stand_in(name)
        if not p:
            stand_ins_used.add(name)
        _loaded[name] = x - x.mean(0)
    return _loaded[name]


def cut(name, ms, rate=1.0, pre=1.0, mono=1.0, skip=None):
    """A piece of a recording that starts `pre` ms before its strike (or at `skip` ms) and lasts `ms`. rate 0.5 is an octave down. mono 1 folds it to the middle."""
    x = rec(name)
    a = max(0, int((onset(x) if skip is None else skip * 48) - pre * 48))
    x = x[a : a + int(ms * rate * 48) + 8]
    if rate != 1:
        t = np.arange(0, len(x) - 1, rate)
        i = t.astype(int)
        f = (t - i)[:, None]
        x = lp(x, min(20000, 21000 / rate), 4) if rate > 1.1 else x
        x = x[i] * (1 - f) + x[np.minimum(i + 1, len(x) - 1)] * f
    x = x * (1 - mono) + x.mean(1, keepdims=True) * mono
    return unit(fades(x))


def body(f0, ms, drop=1.0, dms=12, ratios=(1,), amps=(1,)):
    """A struck mass: damped partials whose pitch starts `drop` times higher and settles within a few ms. Higher ones die sooner."""
    t = np.arange(int(ms * 6 * 48)) / SR
    o = np.zeros(len(t))
    for r, a in zip(ratios, amps):
        f = f0 * r * (1 + (drop - 1) * np.exp(-t / (dms / 1000)))
        o += a * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (ms / 1000 / r**0.6))
    o[:24] *= np.linspace(0, 1, 24)
    return fades(np.stack([o, o], 1), 0, 0.01)


def stack(*layers):
    """Layers as (samples, onset in samples or None, dB, delay in ms), put together with all onsets on one point."""
    L = [(x, onset(x) if o is None else o, d, int(late * 48)) for x, o, d, late in layers]
    z = max(max(o - late for _, o, _, late in L), 0)
    y = np.zeros((max(z - o + late + len(x) for x, o, _, late in L), 2))
    for x, o, d, late in L:
        k = z - o + late
        y[k : k + len(x)] += x * g(d)
    return y, z


def soft(r, semitones):
    """A little detuning, so that the same sound twice is not the same sound twice."""
    return 2 ** (r.uniform(-semitones, semitones) / 12)


# ---------- the sounds ----------


def shutter(c, r):
    """The signature of a screenshot tool: blade, the weight of a mirror under it, second blade 131 ms later and lower."""
    q = soft(r, 0.25)
    x = rec("blade")
    a = onset(x)
    later = x[a + int(0.08 * SR) : a + int(0.26 * SR)]
    second = (a + int(0.08 * SR) + onset(later)) / 48 if len(later) > 2400 and np.abs(later).max() > 0.2 * np.abs(x).max() else None
    one = lp(cut("blade", 90, q, mono=0.4), 12000)
    two = lp(cut("blade", 120, q, mono=0.4, skip=second) if second else cut("blade", 90, 0.86 * q, mono=0.4), 12000)

    def clunk(f, rate):  # without 300 to 700 Hz under them the blades alone sound like a mouse
        return stack((body(f * q, 15, 1.3, 4, (1, 1.47, 2.31), (1, 0.8, 0.55)), 0, 0, 0), (unit(lp(hp(cut("latch", 45, rate * q), 220), 1500)), None, -1, 0))

    (m, i), (n, j) = clunk(8 * ROOT_HZ, 0.62), clunk(6.8 * ROOT_HZ, 0.54)
    return stack((one, None, 0, 0), (cut("button", 110, 0.84 * q), None, -3, 0), (unit(m), i, -4, 0), (two, None, -3, 131), (unit(n), j, -6, 131))


def lock(c, r):
    q = soft(r, 0.2)
    return stack((cut("button", 130, q), None, 0, 0), (cut("tick", 30, 0.9), None, -9, 0), (body(4 * ROOT_HZ, 14, 1.5, 6), 0, -7, 0))


def snap(c, r):
    q = soft(r, 0.2)
    return stack((cut("latch", 70, 0.92 * q, mono=0.7), None, 0, 0), (cut("button", 80, 1.26 * q), None, -6, 0), (body(6 * ROOT_HZ, 11, 1.6, 5), 0, -8, 0))


def land(c, r):
    """Type that weighs something."""
    q = (1.06 - 0.12 * c["v"]) * soft(r, 0.15)
    return stack((unit(hp(cut("slab", 190, 1.9 * q), 110)), None, -3, 0), (cut("button", 150, 0.7 * q), None, 0, 0), (body(3 * ROOT_HZ, 26, 1.9, 9, (1, 2, 3.4), (1, 0.6, 0.3)), 0, -3, 0), (cut("tick", 25, 0.7), None, -12, 0), (unit(hp(cut("shear", 70, 0.95 * q), 180)), None, -4, 0))


def hit(c, r):
    """A result. Dry and short, it leaves the lowest octave to the drums of the score. With `ring` the last one of the film rings out."""
    L = [(unit(hp(cut("shear", 240, 0.72, mono=0.75), 180)), None, -1, 0), (unit(hp(cut("slab", 330, 1.15), 90)), None, 0, 0), (cut("button", 150, 0.56), None, 1, 0), (body(2 * ROOT_HZ, 60, 2.4, 11, (1, 2, 3, 4.1), (1, 0.8, 0.5, 0.3)), 0, 1, 0)]
    if c.get("ring"):
        t = np.arange(int(3.2 * SR)) / SR
        s = sum(a * np.sin(2 * np.pi * ROOT_HZ * k * t) * np.exp(-t / d) for k, a, d in ((1, 1, 1.0), (2, 0.45, 0.8), (3, 0.12, 0.6), (4.006, 0.10, 0.7))) * np.minimum(1, t / 0.003)
        L += [(fades(np.stack([s, s], 1), 0, 0.3), 0, -5, 0), (cut("metal", 2600, 0.94, mono=0), None, -4, 0)]
    return stack(*L)


def knock(c, r):
    """One block. Pitch, length and weight come from its size alone: a block with more in it is a bigger block."""
    s = (1 / max(0.02, c.get("weight", 0.4))) ** (1 / 3)
    L = 75 / s
    return stack((body(2 * ROOT_HZ * s, L, 1.6, 10 / s, (1, 1.93, 2.76, 3.95, 5.4), (1, 1.05, 0.85, 0.45, 0.25)), 0, 2, 0), (unit(hp(cut("slab", 260 / s, 1.25 * s), 60)), None, -2, 0), (cut("button", 140 / s, 0.62 * s**0.8), None, 0, 0), (cut("chip", 40, 1.0), None, -8 - 6 / s, 0))


def crop(c, r):
    """The blade. With weight it takes a mass with it and that mass hits the floor."""
    blade = [(unit(hp(cut("shear", 220, 1.02 - 0.2 * c["v"], mono=0.75), 180)), None, 0, 0), (cut("button", 120, 0.66), None, -3, 0), (body(2 * ROOT_HZ, 38, 2.2, 10, (1, 2, 3), (1, 0.7, 0.4)), 0, 0, 0)]
    if not c.get("weight"):
        return stack(*blade, (unit(hp(cut("slab", 200, 1.5), 80)), None, -5, 0))
    k, o = knock(c, r)
    x, z = stack(*blade, (unit(k), o, -1, 0), (unit(hp(cut("slab", 420, 0.9), 55)), None, 2, 0), (body(1.5 * ROOT_HZ, 90, 2.6, 16, (1, 2, 3.02, 4.1), (1, 0.9, 0.6, 0.35)), 0, 2, 0))
    return np.tanh(1.5 * unit(x)), z


def fall(c, r):
    """Many blocks come down: a real collapse over small knocks, heavy ones first, gone when `to` is reached. Under it 230 Hz is cut, the band needs that."""
    n = int(c["len"] * SR)
    T = np.arange(n) / n
    d = cut("collapse", c["len"] * 1000 + 60, mono=0.35)[:n]
    d = np.pad(d, ((0, n - len(d)), (0, 0))) * np.interp(T, [0, 0.1, 0.2, 0.66, 1], [0.35, 0.6, 1, 0.8, 0])[:, None]
    y = np.zeros((n + 4800, 2))
    for k in range(160):
        when = c["len"] * (0.04 + 0.9 * (k / 160) ** 0.8) + r.uniform(-0.02, 0.02)
        size = (1 - k / 160) ** 2
        w = decay(cut("chip" if size < 0.25 else "button", 50, (1.5 - 0.9 * size) * soft(r, 2)), 12 + 20 * size) * (0.15 + 0.85 * size) * r.uniform(0.5, 1)
        i = max(0, int(when * SR))
        w = pan(w, r.uniform(-0.8, 0.8))[: len(y) - i]
        y[i : i + len(w)] += w
    y = np.tanh(2 * unit(y[:n])) * np.interp(T, [0, 0.8, 1], [1, 0.8, 0])[:, None]
    x = np.tanh(2 * unit(d)) * g(-1) + y * g(-4)
    return hp(x - 0.5 * lp(hp(x, 170), 320), 95), 0


def notches(n, p, count, r):
    """A small click each time the handle has moved another notch. p is the way from 0 to 1 for every sample."""
    y, w = np.zeros((n + 2400, 2)), cut("tick", 12, 0.75)
    for i in np.searchsorted(p, np.arange(1, count) / count):
        y[i : i + len(w)] += w * r.uniform(0.7, 1)
    return y[:n]


def drag(c, r):
    """The rail of the tool: a click as it is grabbed, bearings that speed up with the picture, dead on arrival. If the note says it slows down, the other way round."""
    n = int(c["len"] * SR)
    t = np.arange(n) / n
    p = 1 - (1 - t) ** 4 if "slows down" in c.get("note", "") else t**3.4
    v = np.gradient(p) / np.gradient(p).max()
    x, a = rec("rail"), int(0.02 * SR)
    loop = min(len(x) - a - 4, int(0.36 * SR))
    j = (a + np.cumsum(0.75 + 0.55 * v) % loop).astype(int)
    m = hp(x[j], 350) * (0.06 + v**0.8)[:, None]
    k = int(0.004 * SR)
    m[-k:] *= np.linspace(1, 0, k)[:, None]
    m[:240] *= np.linspace(0, 1, 240)[:, None]
    return stack((unit(m), 0, 0, 0), (notches(n, p, 18, r), 0, -5, 0), (cut("latch", 30, 1.2), None, -4, 0))


def whoosh(c, r):
    """Something large goes past. It starts with a small click, that is what sits on the frame."""
    n = int(c["len"] * SR)
    T = np.arange(n) / n
    x = rec("air")
    j = np.linspace(int(0.03 * SR), min(len(x) - 2, int(0.62 * SR)), n).astype(int)
    e = np.where(T < 0.28, T / 0.28, (1 - T) / 0.72) ** 1.4
    return stack((unit(fades(hp(x[j], 110) * e[:, None])), 0, 0, 0), (cut("latch", 45, 0.8), None, -6, 0))


def dive(c, r):
    """The camera speeds up and stops dead: everything in it is cut off on the last frame. That cut is the arrival."""
    n = int(c["len"] * SR)
    T = np.arange(n) / n
    x = rec("air")
    y = unit(hp(x[np.linspace(len(x) * 0.55, 0, n).astype(int)], 90) * (T**2.2)[:, None])
    d, z = drag({"len": c["len"]}, r)
    d = np.pad(d[z : z + n], ((0, max(0, n - len(d[z:]))), (0, 0)))
    y = y + unit(d) * 0.5
    y[-240:] *= np.linspace(1, 0, 240)[:, None]
    return stack((unit(y), 0, 0, 0), (cut("latch", 45, 0.8), None, -8, 0))


def tick(c, r):
    q = 0.62 if c.get("low") else 1.0
    return stack((unit(lp(cut("tick", 20, 0.85 * q * soft(r, 0.25)), 7000)), None, 0, 0), (unit(decay(hp(cut("button", 30, 1.3 * q), 300), 8)), None, -4, 0))


def run(c, r):
    """n ticks at a constant rate. The rate is the measured one, so it is never eased, only the level breathes a little."""
    count, L = max(1, int(c.get("n", 16))), c["len"]
    y = np.zeros((int(L * SR) + 2400, 2))
    for k in range(count):
        # The bare tick has a tone in it. Once it is a tick, thirty times it is a beep. Filtered and mixed with a little of the button it isn't.
        w, _ = stack((unit(lp(cut("tick", 9, 0.8 * soft(r, 0.4)), 5500)), None, 0, 0), (unit(decay(hp(cut("button", 9, 1.4 * soft(r, 0.4)), 500), 4)), None, -2, 0))
        w = unit(w) * r.uniform(0.75, 1)
        i = int(k * L / count * SR)
        y[i : i + len(w)] += w
    return y, 48


def wake(c, r):
    """Two lids: two very small dry clicks 13 ms apart, the second one lower."""
    q = soft(r, 1.5)
    return stack((cut("tick", 12, 1.05 * q), None, -2, 0), (unit(decay(hp(cut("button", 20, 1.5 * q), 400), 6)), None, 0, 13))


def switch(c, r):
    """Spring on the frame, lever 28 ms later, and the small room around both. As one dry click it sounded like a mistake in the edit."""
    s, o = stack((cut("switch", 110), None, 0, 0), (cut("button", 90, 0.62), None, -2, 28), (body(3 * ROOT_HZ, 26, 1.6, 8), 0, -5, 28))
    h = small_room(260)
    y = np.stack([oaconvolve(s.mean(1), h[:, k]) for k in (0, 1)], 1) * g(-9)
    y[: len(s)] += s
    y = y[: 310 * 48]
    return y * (0.5 - 0.5 * np.cos(np.pi * np.interp(np.arange(len(y)) / 48, [0, 80, 310], [1, 1, 0])))[:, None], o


def key(c, r):
    return stack((cut("type", 60, soft(r, 0.8)), None, 0, 0), (cut("tick", 18, 0.7), None, -6, 0))


def stamp(c, r):
    """A picture comes in and opens: the shutter with a latch in front and the landing under it."""
    (x, o), (y, p) = shutter(c, r), land({"v": 0.9}, r)
    return stack((unit(x), o, 0, 0), (unit(hp(cut("latch", 40, 0.8), 900)), None, 0, 0), (unit(y), p, -4, 0))


MAKE = dict(shutter=shutter, lock=lock, snap=snap, land=land, hit=hit, crop=crop, knock=knock, fall=fall, drag=drag, whoosh=whoosh, dive=dive, run=run, tick=tick, wake=wake, switch=switch, key=key, stamp=stamp)
assert set(MAKE) == set(film.KINDS), "audio/sounds.py and scripts/film.py name different sounds"
#: sounds that last from `f` to `to`
LASTING = {"fall", "drag", "whoosh", "dive", "run"}
#: an unknown name with a note gets the known sound its note speaks of
WORDS = (("switch", "switch"), ("typ", "key"), ("stamp", "stamp"), ("click", "tick"), ("tick", "tick"), ("air", "whoosh"), ("fly", "whoosh"), ("flies", "whoosh"), ("camera", "whoosh"), ("fall", "fall"), ("slam", "hit"), ("hit", "hit"), ("block", "knock"), ("lock", "lock"), ("pull", "drag"), ("cut", "crop"), ("land", "land"), ("eye", "wake"))


def closest(c):
    if c["s"] in MAKE:
        return c["s"]
    t = (c["s"] + " " + c.get("note", "")).lower()
    hits = [(t.find(w), k) for w, k in WORDS if w in t]
    return min(hits)[1] if hits else ("land" if c.get("v", 0.5) > 0.5 else "tick")


_CODE = open(__file__, "rb").read() + repr(ROOT_HZ).encode() + repr([(p, os.path.getsize(p)) for p in sorted(glob.glob(f"{HERE}/recordings/*"))]).encode()


def make(c, seed):
    d = {k: v for k, v in c.items() if k not in ("film", "scene", "pan")}
    p = f"{HERE}/cache/{hashlib.md5(_CODE + seed.encode() + json.dumps(d, sort_keys=True).encode()).hexdigest()}.npz"
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        before = set(stand_ins_used)
        stand_ins_used.clear()
        _loaded.clear()
        x, o = MAKE[c["s"]](c, np.random.default_rng(zlib.crc32(seed.encode())))
        a = max(0, o - 72)  # nothing sounds before its frame
        x, o = x[a:].copy(), o - a
        if o:
            x[:o] *= np.linspace(0, 1, o + 1)[1:, None]
        t = f"{p}.{os.getpid()}.npz"
        np.savez(t, x=fades(x, 0, 0.004).astype(np.float32), o=o, missing=sorted(stand_ins_used))
        os.replace(t, p)
        stand_ins_used.update(before)
    z = np.load(p)
    stand_ins_used.update(z["missing"].tolist())
    return z["x"].astype(float), int(z["o"])


# ---------- stand-ins ----------


def stand_in(name):
    """A synthetic sketch of a recording, only good enough to hear when something happens."""
    r = np.random.default_rng(zlib.crc32(name.encode()))

    def burst(ms, lo, hi, tail):
        n = int(tail * 48)
        x = r.standard_normal((n, 1)) * np.exp(-np.arange(n) / (ms * 48))[:, None]
        return unit(lp(hp(x, lo), hi) * np.ones((1, 2)))

    def put(*parts, seconds=0.6):
        y = np.zeros((int(seconds * SR), 2))
        for x, late, dB in parts:
            i = int(late * 48)
            y[i : i + len(x)] += x[: len(y) - i] * g(dB)
        return y

    lead = 5
    if name == "tick":
        return put((burst(0.8, 2500, 14000, 12), lead, 0))
    if name == "button":
        return put((burst(1.5, 900, 7000, 20), lead, -4), (body(170, 16, 1.5, 4), lead, 0))
    if name == "latch":
        return put((burst(1.2, 2000, 12000, 20), lead, 0), (body(1150, 9, 1.0, 4, (1, 2.71), (1, 0.6)), lead, -6))
    if name == "blade":
        return put((burst(3, 1800, 14000, 40), lead, 0), (burst(4, 1500, 11000, 50), lead + 131, -3))
    if name == "slab":
        return put((burst(18, 60, 1200, 200), lead, 0), (body(74, 60, 1.6, 12, (1, 2.3, 3.7), (1, 0.6, 0.3)), lead, 2), seconds=1)
    if name == "shear":
        return put((burst(45, 500, 9000, 260), lead, 0), (body(420, 30, 1.0, 5, (1, 2.4, 3.9), (1, 0.7, 0.5)), lead, -8))
    if name == "chip":
        return put((body(1900, 8, 1.1, 2, (1, 2.6), (1, 0.4)), lead, 0), (burst(1, 3000, 14000, 10), lead, -4))
    if name in ("rail", "air"):
        n = int(0.8 * SR)
        x = r.standard_normal((n, 2))
        x = lp(hp(x, 700), 5000) if name == "rail" else lp(hp(x, 90), 900) * np.hanning(n)[:, None]
        return unit(x)
    if name == "switch":
        return put((burst(1.5, 1200, 9000, 20), lead, 0), (burst(3, 500, 5000, 40), lead + 24, -3))
    if name == "type":
        return put((burst(1, 1800, 11000, 14), lead, 0), (body(240, 12, 1.4, 3), lead, -2), (burst(1.5, 900, 6000, 20), lead + 60, -14))
    if name == "collapse":
        parts = [(body(60 + 500 * k / 90, 40 - 30 * k / 90, 1.6, 6, (1, 2.4), (1, 0.6)), lead + 1500 * (k / 90) ** 1.2 + r.uniform(0, 30), -14 * k / 90 - r.uniform(0, 6)) for k in range(90)]
        return put(*parts, (burst(400, 80, 2500, 1700), lead, -8), seconds=2.2)
    if name == "metal":
        t = np.arange(3 * SR) / SR
        x = sum(a * np.sin(2 * np.pi * f * t + p) * np.exp(-t / d) for f, a, d, p in ((211, 1, 1.1, 0), (389, 0.8, 0.9, 1), (613, 0.7, 0.7, 2), (947, 0.5, 0.5, 3), (1511, 0.35, 0.35, 4), (2713, 0.2, 0.2, 5)))
        return put((unit(np.stack([x, np.roll(x, 90)], 1)), lead, -3), (burst(5, 800, 9000, 60), lead, 0), seconds=3)
    raise KeyError(name)


if __name__ == "__main__":  # sounds.py [name ...]   writes each sound to out/sounds/<name>.wav and prints what it is made of
    import sys

    from common import OUT, write24

    os.makedirs(f"{OUT}/sounds", exist_ok=True)
    for name in sys.argv[1:] or MAKE:
        stand_ins_used.clear()
        x, o = make({"s": name, "v": 0.8, "note": "", "weight": 0.6, "ring": name == "hit", **({"len": 0.7} if name in LASTING else {})}, name)
        write24(f"{OUT}/sounds/{name}.wav", unit(x) * g(-3))
        m = np.pad(x.mean(1), (0, 9600))
        P = np.abs(np.fft.rfft(m)) ** 2
        f = np.fft.rfftfreq(len(m), 1 / SR)
        i = int(np.argmax(P))
        tone = P[(f > f[i] * 0.97) & (f < f[i] * 1.03)].sum() / P.sum()
        print(f"{name:9s}{(len(x) - o) / 48:6.0f} ms, strongest line {f[i]:6.0f} Hz with {tone * 100:3.0f} % of the energy" + (f", stand-ins: {', '.join(sorted(stand_ins_used))}" if stand_ins_used else ""))
