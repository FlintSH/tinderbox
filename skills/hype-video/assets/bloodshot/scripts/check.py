#!/usr/bin/env python3
"""check.py [binary]   asks Bloodshot's verifier about every frame, in about a second and without drawing one.

It says what is wrong, where and in which scene. Exit code 1 if anything is left. Two things are let through, and listed as
such: low contrast for fewer than 8 frames in a row (type that fades in, a line that passes) and whatever `Marks` declares.
"""
import collections
import json
import subprocess
import sys

import film

binary = sys.argv[1] if len(sys.argv) > 1 else f"{film.ROOT}/build/film"
found = collections.defaultdict(set)
where = {}


def ask(a, b):
    """The verifier names at most 64 faults, so a range that has more is halved."""
    r = subprocess.run([binary, "--lint", "--json", "--from", f"f{a}", "--to", f"f{b}"], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError:
        sys.exit(f"the verifier did not answer for frames {a} to {b}:\n{r.stdout[-600:]}{r.stderr[-600:]}")
    if len(d["defects"]) >= 64 and b - a > 2:
        m = (a + b) // 2
        return ask(a, m) + ask(m, b)
    # The first two frames of a range have nothing before them to be compared with, so ranges overlap.
    for x in d["defects"]:
        found[x["rule"]].add(x["frame"])
        where.setdefault((x["rule"], x["frame"]), (x["detail"], x.get("bbox")))
    if not d["clean"] and not d["defects"]:
        found["other"].add(a)
        where["other", a] = (json.dumps({k: v for k, v in d["findings"].items() if v}), None)
    return b - a


def runs(frames):
    out = []
    for f in sorted(frames):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return out


frames = sum(ask(a, b) for a, b in [(0, film.DURATION)])
bad = brief = 0
for rule, fs in sorted(found.items()):
    for a, b in runs(fs):
        if rule == "contrast_low" and b - a < 7:
            brief += 1
            continue
        bad += 1
        detail, box = where[rule, a]
        sid = film.scene_of(a)
        start = next(s for i, s, _ in film.SCENES if i == sid)
        at = f" at x {box['x']:.0f} y {box['y']:.0f}, {box['w']:.0f} x {box['h']:.0f}" if box else ""
        print(f"  ! {sid} f{a - start} (film {a}{f' to {b}' if b > a else ''}) {rule}{at}: {detail[:170]}")
print(f"{frames} frames checked, {bad} faults" + (f", {brief} short dips in contrast let through" if brief else ""))
sys.exit(1 if bad else 0)
