# A film of {{seconds}} seconds about {{subject}}

The clock, the scenes and the words are in `plan.md`. What you see and hear comes from these files:

| File | What is in it |
| --- | --- |
| `src/film.json` | Tempo, size, which scene runs in which bars, and what the music does in it (`quiet`, `none`, `drop`, `drive`, `light`, `full`, `end`). Picture, sound and checks all read it |
| `src/timeline.ts` | Which component is which scene, and which part of its last frame is captured on the cut |
| `src/scenes/*.tsx` | One file a scene. `useCurrentFrame()` starts at 0 in each |
| `src/cues/*.json` | What can be heard in a scene, in frames of that scene: `{ "f": 40, "s": "land", "v": 0.8, "pan": 0 }` |
| `src/data/numbers.json` | Every number, with where it was measured: `before` and `after`, or one `value` (`"value": 31, "of": 31`). Scenes never contain one |
| `src/data/lines.json` | Written by `audio/lines.py`: when each word is said, and the wave of the voice |
| `src/theme.ts`, `src/fonts.ts` | Colours and type |
| `src/kit/` | Shared parts: layers for canvas, three.js, shaders and particles, the selection, the spoken line, a typed line, type, motion |
| `audio/voice/lines.json` | The words, on which frame they start, how loud and where. Recordings lie next to it as `<id>.wav` or `<id>.mp3` |
| `audio/recordings/` | Short dry recordings the effects are layered from. Its README has the list. Without them there are stand-ins |
| `audio/score/` | The music: generated takes, own drums and synths, and `score.py`, which puts them on the clock |
| `audio/config.json` | Levels, places in the room, which score is in the film |

```sh
npm ci
audio/build.sh                                    # all of the sound, 10 to 15 seconds
npm run check                                     # types, lint, cues
node scripts/look.mjs scene-hook 0,24,48          # frames of a scene on one sheet, in out/look/
scripts/motion.sh hook                            # a scene as a small video
scripts/draft.sh                                  # the whole film at half size, with sound
npm run studio                                    # a player in the browser
```

The finished files:

```sh
audio/build.sh --final                            # stops if something is still a sample or a stand-in
scripts/render.sh 4k                              # says where the file is. Started again, it carries on
scripts/finish.sh out/Main-4k-0-<last>.mezz.mp4 out/film-4k.mp4 audio/out/mix.wav
HEIGHT=1080 scripts/finish.sh out/Main-4k-0-<last>.mezz.mp4 out/film-1080.mp4 audio/out/mix.wav
python3 scripts/qa.py out/film-4k.mp4             # faults, and sheets to look at in out/qa/. Takes a draft too
```

**Later changes.** Sound only: `audio/build.sh`, then `scripts/mux.sh`. A number or a label: edit, render only those frames (`CHUNK=192 scripts/render.sh 4k Main 384-575`), `scripts/patch.sh`, `scripts/finish.sh`.

Until everything is yours, `src/film.json` says `"sample": true`: the scenes, the numbers, the words and the score in here are examples.
