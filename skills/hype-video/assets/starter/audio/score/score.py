#!/usr/bin/env python3
"""score.py [A] [B] ...   builds scores from the functions of the same name below and writes score/stems/<name>-<bus>.npy and out/score-<name>.wav.

A is a SKETCH. It is played by the desk alone, costs nothing and works for every film: it only looks at what "music" says for each scene in
film.json and at the big hits among the cues. So the rough cut has sound from the first minute, whatever the scenes are called.

For the film: ask for takes (plan.py), read them (take.py), cut the best bars out of them with D.take(...), keep hits of your own on the frames
that matter, write a second score B that is really different, and let listeners who don't know which is which decide. A score of your own names
its scenes, and a scene that moves takes its music along:

    def B():
        D = Desk()
        for k, bar in enumerate(bars("race")):            # every bar of the scene
            D.take(bar, 0, "B2", 5 + k, 0, 16)             # one bar each out of take B2, from its bar 5 on
        D.slam(first("race"), 0, 3)                        # and the first hit is our own
        return D
"""
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor

from desk import HERE, N, SPF, Desk, at, crash, film, g, grind, hat, kick, midi, np, pluck, snare, stab, sub
from common import OUT, db, lufs, os, write24

SCENES = {sid: (a / film.BAR + 1, b / film.BAR + 1) for sid, a, b in film.SCENES}


def first(scene):
    return SCENES[scene][0]


def bars(scene):
    """The first beat of every bar of a scene, the last one too if the scene ends in the middle of it."""
    a, b = SCENES[scene]
    return [a + k for k in range(math.ceil(b - a - 1e-6))]


# ---------- the sketch ----------
QUESTION = ("Eb4", "Gb4", "F4", "Ab4")
ANSWER = ("Bb4", "Ab4", "Gb4", "Eb4")
SPOTS = (0, 3, 6, 10)  # the rhythm of the motif, in steps. It stays the same all film long


def fifth(n):
    return [midi(n), midi(n) + 7, midi(n) - 12]


def groove(D, bar, busy=0, db=0.0, note="Eb1"):
    """Half time: kick on one, snare on three. That is what makes 150 BPM sound big instead of fast."""
    D.put("drums", bar, 0, kick(), db)
    D.put("drums", bar, 8, snare(), db - 1)
    D.put("bass", bar, 0, sub(note, 0.42), db - 2)
    D.put("drums", bar, 11, kick(0.8), db - 4)
    for s in range(0, 16, 4 if busy == 0 else 2 if busy == 1 else 1):
        D.put("drums", bar, s, hat(0.9 if s % 4 == 0 else 0.55), db - 6, side=(-0.3, 0.3)[s // 2 % 2])


def quiet(D, scene):
    """A question, one key at a time, with a lot of room for the voice."""
    for k, bar in enumerate(bars(scene)):
        if k % 4 == 0:
            D.put("hits", bar, 0, sub("Eb1", 0.3), -6)
        for s, n in (((10, "F3"), (14, "Ab3")) if k % 2 else ((0, "Eb3"), (6, "Gb3"))):
            D.put("lead", bar, s, pluck(n), -4)


def drop(D, scene):
    """Everything on the first frame."""
    for k, bar in enumerate(bars(scene)):
        groove(D, bar, 1, 1)
        for i, (s, n) in enumerate(zip(SPOTS, ANSWER if k % 2 else QUESTION)):
            D.put("lead", bar, s, stab(fifth(n), 0.9, 0.12 if i < 3 else 0.2), -6)
    D.slam(first(scene), 0, 3, length=0.9)
    D.put("hits", first(scene), 0, crash(), -8)


def drive(D, scene):
    """It runs: the bass becomes a motor."""
    for k, bar in enumerate(bars(scene)):
        groove(D, bar, 2, -2)
        for s in range(16):
            D.put("bass", bar, s, grind(("Eb1", "Gb1", "Ab1")[k % 3], 1 if s % 4 == 0 else 0.6, 0.06, 0.5 + 0.12 * (k % 3)), -5)


def light(D, scene):
    """Suddenly small: the motif on one string."""
    D.put("hits", first(scene), 0, sub("Eb1", 0.12), -4)
    for k, bar in enumerate(bars(scene)):
        for s, n in zip(SPOTS, ANSWER if k % 2 else QUESTION):
            D.put("lead", bar, s, pluck(n, 0.7, 0.6), -9)


def full(D, scene):
    """Everything there is."""
    for k, bar in enumerate(bars(scene)):
        groove(D, bar, 2, 1)
        for s, n in zip(SPOTS, ANSWER if k % 2 else QUESTION):
            D.put("lead", bar, s, stab(fifth(n), 0.95, 0.12, 1.2), -5)


def end(D, scene):
    """One hit, and it rings."""
    D.slam(first(scene), 0, 3, length=1.0)
    D.put("hits", first(scene), 0, crash(), -5)
    D.put("lead", first(scene), 0, stab(["Eb2", "Bb2", "Eb3", "Bb3"], 1, 0.7), -4)


def A():
    D = Desk()
    play = {"quiet": quiet, "drop": drop, "drive": drive, "light": light, "full": full, "end": end}
    for scene, mood in film.MUSIC.items():
        if mood in play:  # "none" is really nothing
            play[mood](D, scene)
    # The music strikes along with the biggest things in the picture.
    last = 0
    for c in film.cues()[0]:
        big = c["s"] in ("hit", "land", "stamp") and c.get("v", 0.6) >= 0.8 and film.MUSIC[c["scene"]] in ("drop", "drive", "light", "full")
        if big and c["f"] > 0 and c["film"] - last >= 2 * film.STEP:
            D.slam(1, c["film"] / film.STEP, -3, length=0.25)
            last = c["film"]
    return D, "sketch"


# ---------- from here on it is the same for every score ----------


def build(name):
    made = globals()[name]()
    D, kind = made if isinstance(made, tuple) else (made, "")
    parts = {k: v[:N].copy() for k, v in D.bus.items()}
    for scene, a, b in film.SCENES:  # what still rings when a scene without music begins is cut there, here and in the mix
        if film.MUSIC[scene] == "none":
            for v in parts.values():
                v[a * SPF : b * SPF] = 0
    gain = g(-15 - lufs(sum(parts.values())))
    os.makedirs(f"{HERE}/stems", exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(f"{HERE}/stems"):
        if old.startswith(f"{name}-") or old == f"{name}.json":
            os.remove(f"{HERE}/stems/{old}")
    for k, v in parts.items():
        np.save(f"{HERE}/stems/{name}-{k}.npy", (v * gain).astype(np.float32))
    json.dump({"sketch": kind == "sketch", "takes": sorted(D.takes)}, open(f"{HERE}/stems/{name}.json", "w"))
    y = sum(parts.values()) * gain
    write24(f"{OUT}/score-{name}.wav", y)
    rows = [f"score {name}{', a sketch' if kind == 'sketch' else ''}", f"{'scene':10s}{'music':>7s}{'LUFS':>7s}{'peak':>7s}   " + " ".join(k.rjust(6) for k in parts)]
    for sid, (a, b) in SCENES.items():
        q = slice(at(a), at(b))
        cell = lambda v, w: f"{lufs(v, False):{w}.1f}" if np.abs(v).max() > 1e-6 else "-".rjust(w)
        rows.append(f"{sid:10s}{film.MUSIC[sid] or '?':>7s}{cell(y[q], 7)}{float(db(np.abs(y[q]).max())):7.1f}   " + " ".join(cell(v[q] * gain, 6) for v in parts.values()))
    return "\n".join(rows)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        for text in pool.map(build, sys.argv[1:] or ["A"]):
            print(text)
