"""common.py: what every sound tool shares. 48 kHz, float arrays of shape (samples, 2). Nothing here depends on the film but its clock."""
import os

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(k, "2")
import subprocess
import sys
import wave

import numpy as np
from scipy.signal import butter, lfilter, resample_poly, sosfilt, sosfiltfilt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, f"{ROOT}/scripts")
import film  # noqa: E402

SR = 48000
SPF = SR // film.FPS  # samples a frame
N = film.DURATION * SPF
OUT = f"{HERE}/out"


def db(v):
    return 20 * np.log10(np.maximum(np.abs(v), 1e-12))


def g(d):
    return 10 ** (d / 20)


def load(path):
    """Any sound file as 48 kHz stereo. Raw 16 bit stereo at 44.1 kHz is recognised even when it is called .mp3: some generators send that."""
    head = open(path, "rb").read(12)
    known = head[:4] in (b"RIFF", b"OggS", b"fLaC") or head[:3] == b"ID3" or head[4:8] == b"ftyp" or (head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x06)
    raw = [] if known else ["-f", "s16le", "-ar", "44100", "-ac", "2"]
    r = subprocess.run(["ffmpeg", "-v", "error", *raw, "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).astype(float)


def write24(path, x):
    q = np.clip(np.round(x * 8388608), -8388608, 8388607).astype("<i4").reshape(-1, 1).view(np.uint8).reshape(-1, 4)[:, :3]
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(q.tobytes())


def hp(x, f, n=2):
    return sosfilt(butter(n, f, "high", fs=SR, output="sos"), x, axis=0)


def lp(x, f, n=2):
    return sosfilt(butter(n, f, "low", fs=SR, output="sos"), x, axis=0)


def zp(x, kind, f, n=2):
    """A filter without any shift in time, for measuring and for splitting bands that are added up again."""
    return sosfiltfilt(butter(n, f, kind, fs=SR, output="sos"), x, axis=0)


# ITU-R BS.1770: how loud something is to an ear, not to a meter
_K = [([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585]), ([1, -2, 1], [1, -1.99004745483398, 0.99007225036621])]


def kw(x):
    for b, a in _K:
        x = lfilter(b, a, x, axis=0)
    return x


def lufs(x, gate=True):
    y = kw(x) ** 2
    c = np.r_[0, np.cumsum(y.sum(1))]
    n = min(19200, len(x))
    i = np.arange(0, max(1, len(x) - n + 1), 4800)
    p = (c[i + n] - c[i]) / n
    if not gate:
        return float(-0.691 + 10 * np.log10(p.mean() + 1e-15))
    level = -0.691 + 10 * np.log10(p + 1e-15)
    p = p[level > -70]
    if not len(p):
        return -99.0
    rel = -0.691 + 10 * np.log10(p.mean()) - 10
    return float(-0.691 + 10 * np.log10(p[-0.691 + 10 * np.log10(p) > rel].mean()))


def peak4(x):
    """True peak around every sample, from four times the rate."""
    y = np.abs(resample_poly(x, 4, 1, axis=0)).max(1)
    return y[: len(y) // 4 * 4].reshape(-1, 4).max(1)


def fades(x, i=0.0005, o=0.006):
    x = x.copy()
    a, b = max(1, int(i * SR)), max(1, min(len(x) // 2, int(o * SR)))
    x[:a] *= np.linspace(0, 1, a)[:, None]
    x[-b:] *= (0.5 + 0.5 * np.cos(np.pi * np.arange(1, b + 1) / b))[:, None]
    return x


def pan(x, p):
    """Equal power around the middle, 0 dB in the centre. The far side of a stereo source folds over instead of getting lost."""
    p = float(np.clip(p, -1, 1))
    a = (p + 1) * np.pi / 4
    m, s = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * (1 - abs(p))
    return np.stack([m * np.cos(a) * 2**0.5 + s, m * np.sin(a) * 2**0.5 - s], 1)


def small_room(ms):
    """A furnished little room: a dozen early reflections and a short dark tail, different left and right."""
    r = np.random.default_rng(12)
    n = int(ms * 48 * 1.3)
    t = np.arange(n) / 48
    h = np.zeros((n, 2))
    for c in (0, 1):
        for k in range(14):
            d = 3.1 + 34 * (k / 14) ** 1.3 + r.uniform(-1.2, 1.2)
            h[int(d * 48), c] += r.choice((-1, 1)) * np.exp(-d / 30)
        h[:, c] += r.standard_normal(n) * np.exp(-t * 6.9 / ms) * 0.055 * (t > 9)
    h = lp(hp(h, 220), 4800) * np.interp(np.arange(n), [0, n * 0.8, n - 1], [1, 1, 0])[:, None]
    return h / np.sqrt((h**2).sum(0))
