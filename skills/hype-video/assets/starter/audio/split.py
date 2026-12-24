#!/usr/bin/env python3
"""split.py <recording> [name] [--gap 160]   cuts one recording at its pauses into <name>-1.wav, <name>-2.wav ... in voice/takes/, and prints how each one is spoken.

A synthesizer says a single word better among others, and three readings of a short line in one request cost less than three requests: ask for
"Sync. Sync! Sync?" and choose. Copy the one you want to voice/<id>.wav. --gap is the shortest pause in ms that separates two pieces.
The pitch goes from the beginning of a piece to its end: rising is a question, falling is a full stop.
"""
import argparse

from common import HERE, SR, db, hp, load, np, os, write24

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("file")
ap.add_argument("name", nargs="?")
ap.add_argument("--gap", type=float, default=160)
o = ap.parse_args()
name = o.name or os.path.splitext(os.path.basename(o.file))[0]
x = load(o.file)
m = hp(x.mean(1, keepdims=True), 90)[:, 0]
e = np.sqrt(np.convolve(m**2, np.ones(960) / 960, "same"))
d = np.flatnonzero(np.diff(np.r_[0, (e > e.max() * 0.04).astype(int), 0]))
pieces = []
for a, b in zip(d[::2], d[1::2]):
    if pieces and a - pieces[-1][1] < o.gap * SR / 1000:
        pieces[-1][1] = b
    else:
        pieces.append([a, b])


def pitch(q):
    found = []
    for i in range(0, len(q) - 2400, 1200):
        s = q[i : i + 2400] * np.hanning(2400)
        c = np.correlate(s, s, "full")[2399:]
        k = 120 + int(np.argmax(c[120:640]))
        if c[k] > 0.45 * c[0] and c[0] > 1e-2:
            found.append(SR / k)
    return f"{np.median(found[: max(1, len(found) // 3)]):.0f} to {np.median(found[-max(1, len(found) // 3) :]):.0f} Hz" if found else "no clear pitch"


os.makedirs(f"{HERE}/voice/takes", exist_ok=True)
print(f"{o.file}: {len(x) / SR:.2f} s")
for i, (a, b) in enumerate([p for p in pieces if p[1] - p[0] > 0.12 * SR], 1):
    a, b = max(0, a - 480), min(len(x), b + 1200)
    write24(f"{HERE}/voice/takes/{name}-{i}.wav", x[a:b])
    print(f"  voice/takes/{name}-{i}.wav  from {a / SR:5.2f} s, {(b - a) / SR:.2f} s long, {db(np.sqrt((x[a:b] ** 2).mean())):.0f} dB, {pitch(m[a:b])}")
