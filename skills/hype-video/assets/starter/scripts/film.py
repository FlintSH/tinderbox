"""film.py: the clock of the film for the Python tools. Everything comes from src/film.json, src/cues and src/data."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILM = json.load(open(f"{ROOT}/src/film.json"))
FPS = FILM["fps"]
BEAT = round(60 * FPS / FILM["bpm"])
BAR = BEAT * 4
STEP = BEAT // 4  # a sixteenth


def at(bar, step=0):
    """Film frame of a bar (from 1) and a sixteenth in it (from 0)."""
    return round((bar - 1) * BAR + step * STEP)


#: (id, first frame, frame after the last one)
SCENES = [(s["id"], at(s["from"]), at(s["to"])) for s in FILM["scenes"]]
DURATION = max(end for _, _, end in SCENES)

#: What the music does in a scene. The sketch, the plans for a generator and the mix all work from this.
MOODS = {
    "quiet": "a few notes with a lot of room for the voice",
    "none": "no music at all. In front of a drop this is what makes the drop",
    "drop": "it comes in with everything on the first frame. `before_drop` frames of digital silence are cut in front of it",
    "drive": "it runs: busy drums, the bass is a motor",
    "light": "suddenly small, only the motif",
    "full": "the biggest part",
    "end": "one hit that rings out",
}
#: scene -> one of these words
MUSIC = {s["id"]: s.get("music") for s in FILM["scenes"]}


def place(p):
    """A film frame from a number or from a scene: "race" is where it starts, "race+60" and "end-12" count from there."""
    if isinstance(p, (int, float)):
        return p
    for sid, start, _ in sorted(SCENES, key=lambda s: -len(s[0])):
        m = re.fullmatch(re.escape(sid) + r"(?:([+-][\d.]+))?", p.replace(" ", ""))
        if m:
            f = start + float(m[1] or 0)
            return int(f) if f == int(f) else f
    raise ValueError(f'{p!r} is not a frame and not a scene of film.json with frames added, like "{SCENES[0][0]}+12"')


def scene_of(f):
    return next((s for s, a, b in SCENES if a <= f < b), SCENES[-1][0])


#: Every sound a cue can ask for by name. audio/sounds.py makes them. The first word of the meaning is what it is in the picture.
KINDS = {
    "shutter": "the capture, and the cut that goes with it",
    "lock": "something closes or stops on its frame",
    "snap": "a small thing clicks into place",
    "land": "type or an object lands on the beat",
    "hit": "a result lands. `ring` lets it ring out",
    "crop": "the blade. With `weight` 0 to 1 it takes a mass of things with it",
    "knock": "one block, `weight` 0 to 1 sets its size",
    "fall": "many blocks come down, from `f` to `to`",
    "drag": "the tool pulls something, from `f` to `to`",
    "whoosh": "something passes, or the camera moves, from `f` to `to`",
    "dive": "the camera speeds up and stops dead on `to`",
    "run": "`n` tiny ticks at a constant rate, from `f` to `to`",
    "tick": "one tiny dry tick. `low` for the lower of two clocks",
    "wake": "something opens its eyes or lights up",
    "switch": "a light or a voice is switched off or on",
    "key": "one key is typed",
    "stamp": "a picture lands and opens",
}


def cues():
    """Every cue of every scene in film frames, and what is wrong with them."""
    merged = []
    faults = [f"film.json: scene {sid} needs \"music\", one of {', '.join(MOODS)}" for sid, m in MUSIC.items() if m not in MOODS]
    for sid, start, end in SCENES:
        path = f"{ROOT}/src/cues/{sid}.json"
        if not os.path.exists(path):
            faults.append(f"{sid}: no cue file yet")
            continue
        for c in json.load(open(path)):
            where = f"{sid} f{c.get('f')}"
            if c.get("s") not in KINDS and not c.get("note"):
                faults.append(f"{where}: unknown sound {c.get('s')!r} without a note")
            if not 0 <= c["f"] <= end - start:
                faults.append(f"{where}: outside the scene (0 to {end - start})")
            if not 0 <= c.get("v", 0.5) <= 1:
                faults.append(f"{where}: strength outside 0 to 1")
            if "to" in c and c["to"] <= c["f"]:
                faults.append(f"{where}: ends before it starts")
            merged.append({**c, "scene": sid, "film": start + c["f"]})
    merged.sort(key=lambda c: c["film"])
    return merged, faults


def sample_left():
    """What still comes from the sample film. A film with anything in this list is not finished."""
    left = []
    if FILM.get("sample"):
        left.append('film.json still says "sample": true')
    numbers = json.load(open(f"{ROOT}/src/data/numbers.json"))
    left += [f"numbers.json: {k} is sample data" for k, v in numbers.items() if "SAMPLE" in v.get("source", "SAMPLE")]
    return left
