#!/usr/bin/env python3
"""lines.py [--wave]   turns the recorded voices into src/data/lines.json, where the picture and the mix read them.

voice/lines.json says who says what, and when the first sound comes ("at": "hook+66" is 66 frames into the scene hook).
"overlap": true belongs to a line that talks into the one before it on purpose. The recording of a line is voice/<id>.wav, .mp3, .flac, .ogg or .m4a. While there is none, a placeholder mumbles it for about
as long as it will take, so that picture and timing can go on.

Silence before the first sound is cut off, so a line starts exactly on its frame. Every word also needs the moment it ends,
because it comes up on the screen while it is said. The best source is the synthesizer itself: "words_ms" in voice/lines.json, the
end of each word in ms from the start of the recording. Without it they are worked out from the pauses in the recording and the length
of the words. On a clear synthetic voice half of 44 words were within 45 ms and nine in ten within 100. Check them once by looking and
listening, and write "words_ms" for the line that is off.
"""
import glob
import json
import re
import sys

from common import HERE, OUT, ROOT, SPF, SR, fades, film, g, hp, load, lp, lufs, np, os, write24

SAY = f"{HERE}/voice/lines.json"


def syllables(word):
    return max(1, len(re.findall(r"[aeiouy]+", re.sub(r"(?<=[^aeiouyl])e\b", "", word.lower())))) if re.search("[a-zA-Z]", word) else max(1, len(word.strip(".,?!")))


def mumble(text, seed):
    """Not speech, only its rhythm: one buzz a syllable, a small gap after a comma, a longer one after a full stop."""
    r = np.random.default_rng(seed)
    parts, ends = [], []
    for word in text.split():
        for _ in range(syllables(word)):
            n = int(r.uniform(0.13, 0.19) * SR)
            t = np.arange(n) / SR
            f = 118 * (1 + 0.12 * r.uniform(-1, 1)) * (1 - 0.08 * t / t[-1])
            buzz = sum(np.sin(2 * np.pi * np.cumsum(np.full(n, f[0] * k)) / SR) / k for k in range(1, 30))[:, None]
            a, b = r.uniform(350, 750), r.uniform(1000, 2100)
            v = lp(hp(buzz, a * 0.7), a * 1.4) + 0.5 * lp(hp(buzz, b * 0.8), b * 1.25)
            parts.append(v * np.sin(np.pi * np.linspace(0.04, 0.97, n))[:, None] ** 0.6)
        ends.append(sum(len(p) for p in parts))
        parts.append(np.zeros((int({",": 0.16, ".": 0.32, "?": 0.32, "!": 0.32}.get(word[-1], 0.03) * SR), 1)))
    x = np.vstack(parts)[: ends[-1]] * np.ones((1, 2))
    return x / np.abs(x).max() * 0.5, [e / SR * 1000 for e in ends]


def edges(x):
    """First and last sample that belong to the voice."""
    e = np.sqrt(np.convolve(hp(x.mean(1, keepdims=True), 90)[:, 0] ** 2, np.ones(240) / 240, "same"))
    on = np.flatnonzero(e > max(e.max() * 0.03, 10 ** (-60 / 20)))
    return max(0, on[0] - 96), min(len(x), on[-1] + 960)


SHORT = set("a an the of to is are am and in on it its this that we us i you be so or at by for with was were as my your".split())


def weight(word):
    """How long a word takes next to the others: its syllables and letters, and half of that for the words nobody stresses."""
    letters = re.sub(r"[^a-z']", "", word.lower())
    return (0.5 * syllables(word) + 0.16 * len(letters)) * (0.55 if letters in SHORT else 1)


def pauses(x):
    """(start, end) in ms of every quiet stretch of at least 50 ms."""
    hop = SR // 200
    e = np.sqrt(np.convolve(hp(x.mean(1, keepdims=True), 90)[:, 0] ** 2, np.ones(hop * 2) / (hop * 2), "same"))[::hop]
    quiet = np.r_[0, (e < e.max() * 10 ** (-32 / 20)).astype(int), 0]
    a, b = np.flatnonzero(np.diff(quiet) == 1), np.flatnonzero(np.diff(quiet) == -1)
    return [(i * 5, j * 5) for i, j in zip(a, b) if j - i >= 10 and i > 0 and j < len(e)]


def word_ends(x, words):
    """The end of each word in ms. Commas and full stops are pinned to the pauses that are really there, the words between them share the time by length."""
    size = np.array([weight(w) for w in words])
    marks = [i for i, w in enumerate(words[:-1]) if w[-1] in ",.?!;:"]
    rest = np.array([{",": 0.8, ";": 0.8, ":": 0.8}.get(words[i][-1], 1.44) if i in marks else 0 for i in range(len(words))])
    total, gaps, pins, left = len(x) / SR * 1000, pauses(x), [], 0
    want = (np.cumsum(size + rest) - rest) / (size + rest).sum() * total
    for i in marks:
        near = [(abs(a - want[i]) - (b - a), a, b) for a, b in gaps if a > left and abs(a - want[i]) < 0.3 * total]
        if near:
            _, a, b = min(near)
            pins.append((i, a, b))
            left = b
    ends, first, begin = [], 0, 0
    for i, stop, go_on in [*pins, (len(words) - 1, total, total)]:
        part = slice(first, i + 1)
        s = size[part] + np.where(np.arange(first, i + 1) < i, rest[part], 0)
        ends += list(begin + (stop - begin) * (np.cumsum(s) - np.where(np.arange(first, i + 1) < i, rest[part], 0)) / s.sum())
        first, begin = i + 1, go_on
    return [float(e) for e in ends]


def main():
    todo = json.load(open(SAY))
    os.makedirs(f"{OUT}/voice", exist_ok=True)
    out, warn = [], []
    for n, l in enumerate(todo):
        words = l["text"].split()
        found = [p for e in ("wav", "flac", "mp3", "ogg", "m4a") for p in glob.glob(f"{glob.escape(HERE)}/voice/{l['id']}.{e}")]
        if found:
            x = load(found[0])
            a, b = edges(x)
            x = fades(x[a:b], 0.001, 0.008)
            ends = [w - a / SR * 1000 for w in l["words_ms"]] if "words_ms" in l else word_ends(x, words)
        else:
            x, ends = mumble(l["text"], n + 1)
        if len(ends) != len(words):
            warn.append(f"{l['id']}: words_ms has {len(ends)} ends for {len(words)} words")
        write24(f"{OUT}/voice/{l['id']}.wav", x * g(-23 - lufs(x)) if np.abs(x).max() > 0 else x)
        at, frames = film.place(l["at"]), -(-len(x) // SPF)
        m = np.pad(x.mean(1), (0, frames * SPF - len(x))).reshape(frames, SPF)
        level = np.sqrt((m**2).mean(1))
        level = np.clip(level / (np.percentile(level, 95) + 1e-9), 0, 1) ** 0.7
        row = {"id": l["id"], "voice": l["voice"], "text": l["text"], "file": os.path.relpath(found[0], ROOT) if found else "placeholder", "at": at, "frames": frames, "words": [min(frames, round(w * film.FPS / 1000)) for w in ends], "level": [round(float(v), 2) for v in level]}
        if l.get("overlap"):
            row["overlap"] = True
        if "--wave" in sys.argv:  # lowest and highest value in eight parts of every frame, for a drawn waveform
            q = (m / (np.abs(m).max() + 1e-9)).reshape(frames, 8, -1)
            row["wave"] = [[round(float(v), 2) for p in f for v in (p.min(), p.max())] for f in q]
        out.append(row)
    out.sort(key=lambda l: l["at"])
    for l, after in zip(out, out[1:] + [None]):
        end = l["at"] + l["frames"]
        if end > film.DURATION:
            warn.append(f"{l['id']} is still speaking when the film ends")
        if after and end > after["at"] and not after.get("overlap"):
            warn.append(f"{l['id']} runs into {after['id']} for {end - after['at']:.0f} frames. If that is meant: \"overlap\": true for {after['id']} in voice/lines.json")
    json.dump(out, open(f"{ROOT}/src/data/lines.json", "w"), indent=1)
    print(f"{'line':12s}{'from':>7s}{'to':>7s}   {'scene':10s}{'words/s':>8s}  source")
    for l in out:
        print(f"{l['id']:12s}{l['at']:7g}{l['at'] + l['frames']:7g}   {film.scene_of(l['at']):10s}{len(l['words']) / (l['frames'] / film.FPS):8.1f}  {l['file']}")
    for w in warn:
        print("  !", w)


if __name__ == "__main__":
    main()
