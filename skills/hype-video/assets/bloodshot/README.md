# A film of {{seconds}} seconds about {{subject}}

The clock, the scenes and the words are in `plan.md`. The picture is a program in Blood, drawn by Bloodshot. What you see and hear comes from these files:

| File | What is in it |
| --- | --- |
| `src/film.json` | Tempo, which scene runs in which bars, and what the music does in it (`quiet`, `none`, `drop`, `drive`, `light`, `full`, `end`). Picture, sound and checks all read it |
| `film/main.blood` | Which function is which scene, its marks, and which part of its last frame is captured on the cut |
| `film/<scene>.blood` | One file a scene: a function that draws it at any moment, and one that declares its hits and hard cuts |
| `film/kit.blood` | Shared parts: colours, type, shapes, pictures, camera, selection, the spoken line, easing |
| `film/fall.blood`, `film/sample.blood` | The falling blocks and the invented package of the sample |
| `src/cues/*.json` | What can be heard in a scene, in frames of that scene: `{ "f": 40, "s": "land", "v": 0.8, "pan": 0 }` |
| `src/data/numbers.json` | Every number, with where it was measured: `before` and `after`, or one `value`. Scenes never contain one: entry `size` is the function `size()` |
| `src/data/lines.json` | Written by `audio/lines.py`: when each word is said, and the wave of the voice |
| `pictures/`, `fonts/` | Real pictures, and static font files with their licence |
| `audio/` | Words, recordings, score, mix. `audio/config.json` has levels and places |

```sh
audio/build.sh                          # all of the sound, 10 to 15 seconds
scripts/check.sh                        # builds, checks the cues, and the verifier looks at every frame. Seconds
scripts/look.sh race+0-96/8             # frames of a scene on one sheet, in out/look/
scripts/draft.sh race                   # a scene as a small video. Without a name the whole film, with sound
```

The finished files:

```sh
audio/build.sh --final                  # stops if something is still a sample or a stand-in
scripts/render.sh 4k                    # says where the file is. Started again, it carries on
scripts/finish.sh out/film-4k-0-<last>.mezz.mp4 out/film-4k.mp4 audio/out/mix.wav
HEIGHT=1080 scripts/finish.sh out/film-4k-0-<last>.mezz.mp4 out/film-1080.mp4 audio/out/mix.wav
python3 scripts/qa.py out/film-4k.mp4   # faults, and sheets to look at in out/qa/. Takes a draft too
```

**Later changes.** Sound only: `audio/build.sh`, then `scripts/mux.sh`. A number or a label: edit, render only those frames with the same CHUNK borders (`scripts/render.sh 4k 384-575`), `scripts/patch.sh`, `scripts/finish.sh`.

Until everything is yours, `src/film.json` says `"sample": true`: the scenes, the numbers, the words and the score in here are examples.
