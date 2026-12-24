#!/usr/bin/env python3
"""plan.py [A] [B]   turns score/plan.json into one composition plan a score (out/plan-A.json, out/plan-B.json), in the shape the music tool of ElevenLabs takes.

The sections come from film.json: what "music" says for each scene, as long as the scene. Neighbours of the same kind become one section, and "none"
is left out, because nobody has to pay for silence: score.py puts it back. Every section is made as long as a whole number of bars and at least three
seconds, so a take can be longer than the film. What is printed says on which bar of the take each scene begins, and that is what D.take() wants.

A generator keeps the first section closest to what it was asked for. After that a strict setting ("high") makes it late: with "low" 24 of 27
changes came on time, with "high" 5 of 24. It has no idea of anything shorter than a section: dead stops and single hits are layered in score.py.
"""
import json
import math
import sys

from desk import HERE, SPF, SR, film
from common import OUT, os

SHORTEST = 3000  # ms a section has to have
bar = film.BAR * SPF / SR * 1000
plan = json.load(open(f"{HERE}/plan.json"))
if any(m not in film.MOODS for m in film.MUSIC.values()):
    sys.exit(f'every scene in film.json needs "music", one of {", ".join(film.MOODS)}')

parts, last = [], None
for sid, a, b in film.SCENES:
    kind = film.MUSIC[sid]
    if kind != "none" and kind == last:
        parts[-1]["scenes"].append((sid, a, b))
    elif kind != "none":
        parts.append({"kind": kind, "scenes": [(sid, a, b)]})
    last = kind
at = 0
for p in parts:
    exact = (p["scenes"][-1][2] - p["scenes"][0][1]) / film.BAR
    p["from"], at = at, at + max(math.ceil(exact - 1e-6), math.ceil(SHORTEST / bar))
    p["bars"] = at - p["from"]

os.makedirs(OUT, exist_ok=True)
for name in sys.argv[1:] or plan["scores"]:
    score, chunks = plan["scores"][name], []
    for n, p in enumerate(parts):
        kind = p["kind"]
        if kind == "end":
            yes = ["one massive hit struck once on the very first beat", "kick, crash cymbal, low bass note together", "then it rings out alone", "long natural decay into silence"]
            no = [*(x for x in plan["never"] if x != "fade out"), "drum beat", "hi hats", "bass line", "rhythm", "second hit"]
        else:
            yes = [f"{plan['tempo_told']} BPM", *score["always"], *score[kind]]
            no = [*plan["never"], *(["drums", "build up"] if kind == "quiet" else ["build up", "intro", "breakdown"])]
        ms = round((p["from"] + p["bars"]) * bar) - round(p["from"] * bar)
        chunks.append({"text": plan["texts"][kind], "duration_ms": ms, "positive_styles": yes, "negative_styles": no, "context_adherence": "low" if n else "high"})
    json.dump({"chunks": chunks}, open(f"{OUT}/plan-{name}.json", "w"), indent=1)
    total = sum(c["duration_ms"] for c in chunks) / 1000
    print(f"{OUT}/plan-{name}.json: {len(chunks)} sections, {total:.1f} s, about {total * 15:.0f} credits a take")
print(f"\n{'music':8s}{'take, bars':>12s}{'at':>9s}   scenes, with the bar of the film they start on")
for p in parts:
    print(f"{p['kind']:8s}{p['from'] + 1:>7d} to {p['from'] + p['bars']:<2d}{p['from'] * bar / 1000:7.1f} s   " + ", ".join(f"{sid} {a / film.BAR + 1:g} (take {p['from'] + 1 + (a - p['scenes'][0][1]) / film.BAR:g})" for sid, a, _ in p["scenes"]))
