#!/usr/bin/env python3
"""clock.py <out.blood> <namespace> <fonts dir>   writes the clock, the measured numbers and the spoken lines for Blood.

Everything comes from src/film.json, src/data/numbers.json and src/data/lines.json, the same files the sound tools read.
scripts/film.sh runs it before every build, so never edit what it writes and never type one of these values into a scene.
Each entry of numbers.json becomes a function with its name, each line is line("id"),
each file in pictures/ is picture("name.png").
"""
import json
import os
import re
import sys

import film

out, space, fonts = sys.argv[1:]
q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$") + '"'
num = lambda v: f"{float(v):.6f}"


def text(v, m):
    return f"{v:,.{m.get('digits', 2 if m.get('unit') == 's' else 0)}f}"


body = [f"/// Written by scripts/clock.py from src/film.json and src/data. Do not edit.\nnamespace {space}\n",
        f"pub const FONTS: str = {q(fonts)}", f"pub const TITLE: str = {q(film.FILM['title'])}",
        f"pub const FPS: f32 = {num(film.FPS)}", f"pub const BEAT: f32 = {num(film.BEAT)}", f"pub const BAR: f32 = {num(film.BAR)}",
        f"pub const DURATION: i64 = {film.DURATION}\n",
        "pub struct Shot { pub id: str, pub file: str, pub start: i64, pub end: i64 }", "pub fn scenes() -> Vec<Shot> {\n    ["]
for s in film.FILM["scenes"]:
    body.append(f"        Shot {{ id: {q(s['id'])}, file: {q(s['file'])}, start: {film.at(s['from'])}, end: {film.at(s['to'])} }}")
body.append("    ]\n}\npub fn scene_at(n: i64) -> u64 {")
for i, (_, a, _) in reversed(list(enumerate(film.SCENES))):
    body.append(f"    if n >= {a} {{ return {i} }}" if i else "    0\n}")
body.append("pub fn start_of(id: str) -> i64 {\n    match id {")
body += [f"        {q(i)} => {a}" for i, a, _ in film.SCENES] + ["        _ => 0\n    }\n}\n"]
body.append("/// Something measured. `percent` is \"−75%\", `times` \"4.0×\", `headline` the one it is shown with: a cut for things that\n"
            "/// shrank, a factor for things that grew. An entry with one `value` has it in `after`, `after_text` and `headline`.\n"
            "pub struct Metric { pub before: f32, pub after: f32, pub before_text: str, pub after_text: str, pub unit: str, pub percent: str, pub times: str, pub headline: str }")
for k, m in json.load(open(f"{film.ROOT}/src/data/numbers.json")).items():
    if not re.fullmatch(r"[a-z][a-z0-9_]*", k):
        sys.exit(f"numbers.json: {k!r} has to be lower case letters, digits and _ to be a name in Blood")
    if "value" in m:
        t = text(m["value"], m)
        row = (m.get("of", 0), m["value"], text(m.get("of", 0), m), t, m["unit"], "", "", f"{t} of {text(m['of'], m)}" if "of" in m else t)
    else:
        a, b = m["before"], m["after"]
        ratio = b / a if m["better"] == "higher" else a / b
        cut = f"−{round((1 - b / a) * 100)}%"
        row = (a, b, text(a, m), text(b, m), m["unit"], cut, f"{ratio:.1f}×", f"{ratio:.1f}×" if m["better"] == "higher" else cut)
    names = ("before", "after", "before_text", "after_text", "unit", "percent", "times", "headline")
    body.append(f"/// {m.get('what', '')} ({m.get('source', 'no source')})\npub fn {k}() -> Metric {{ Metric {{ " + ", ".join(f"{n}: {num(v) if i < 2 else q(v)}" for i, (n, v) in enumerate(zip(names, row))) + " } }")
body.append("\n/// Something spoken. `at` is the film frame of the first sound, `words` the frame each word ends on, counted from `at`.\n"
            "/// `level` is one loudness a frame from 0 to 1, for a mouth, a lamp or a meter.\n"
            "pub struct Line { pub text: str, pub at: i64, pub frames: i64, pub words: Vec<i64>, pub level: Vec<f32> }\npub fn line(id: str) -> Line {\n    match id {")
for l in json.load(open(f"{film.ROOT}/src/data/lines.json")):
    body.append(f"        {q(l['id'])} => Line {{ text: {q(l['text'])}, at: {l['at']}, frames: {l['frames']}, words: [{', '.join(map(str, l['words']))}], level: [{', '.join(num(x) for x in l['level'])}] }}")
body.append('        _ => Line { text: "", at: 1000000, frames: 0, words: [], level: [] }\n    }\n}\n')
from PIL import Image

found = sorted(f for f in (os.listdir(f"{film.ROOT}/pictures") if os.path.isdir(f"{film.ROOT}/pictures") else []) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))
if len(found) > 64:
    sys.exit("pictures/: Bloodshot holds 64 pictures at most, there are " + str(len(found)))
for f in sorted(os.listdir(f"{film.ROOT}/film")):
    for name in re.findall(r'"([^"$]+\.(?:png|jpe?g|webp))"', open(f"{film.ROOT}/film/{f}").read()):
        if name not in found:
            sys.exit(f"film/{f}: there is no {name} in pictures/")
body.append("/// A file of pictures/ by its name, with its size in pixels.\npub struct Picture { pub slot: u32, pub w: f32, pub h: f32 }\npub fn picture(name: str) -> Picture {\n    match name {")
for i, f in enumerate(found):
    w, h = Image.open(f"{film.ROOT}/pictures/{f}").size
    body.append(f"        {q(f)} => Picture {{ slot: {i + 1}u32, w: {num(w)}, h: {num(h)} }}")
body.append('        _ => Picture { slot: 0u32, w: 1.0, h: 1.0 }\n    }\n}\npub fn pictures() -> Vec<bloodshot.ImageSpec> {\n    [')
body += [f"        bloodshot.ImageSpec {{ slot: {i + 1}u32, path: {q(film.ROOT + '/pictures/' + f)} }}" for i, f in enumerate(found)]
body.append("    ]\n}\n")
new = "\n".join(body)
try:
    if open(out).read() == new:
        sys.exit()
except FileNotFoundError:
    pass
open(out, "w").write(new)
