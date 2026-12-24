#!/usr/bin/env python3
"""cues.py [--json out] [--names]   checks every src/cues/<scene>.json and merges them into one list in film frames.

Scene starts come from src/film.json, so the sound always follows the picture. --names lists the sounds a cue can ask for.
"""
import json
import sys

import film

if "--names" in sys.argv:
    for k, v in film.KINDS.items():
        print(f"{k:8s} {v}")
    sys.exit()
merged, faults = film.cues()
print(f"{len(merged)} cues in {len(film.SCENES)} scenes, film ends at frame {film.DURATION} ({film.DURATION / film.FPS:.2f} s)")
for f in faults:
    print("  !", f)
if "--json" in sys.argv:
    out = sys.argv[sys.argv.index("--json") + 1]
    json.dump(merged, open(out, "w"), indent=1)
    print(out)
