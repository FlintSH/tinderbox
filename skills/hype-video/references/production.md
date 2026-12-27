# Making it: starter, order of work, rendering, checks

## The starter

`assets/bloodshot/` is a complete small film: 25.6 seconds with a clock, seven scenes, invented numbers, placeholder voices, stand-in effects and a sketch of a score. It renders as it is.
**It is the workshop, not the film.** Keep the clock, the kit, the scripts and the sound bench. Throw every scene away and write your own. If the finished film looks like the sample, the skill was used wrong.

```sh
<skill>/assets/bloodshot/setup.sh             # once per machine, and whenever something doesn't build
<skill>/assets/bloodshot/new.sh my-film && cd my-film      # where plan.md is already
audio/build.sh                 # lines, score, mix, check. The draft and the film need its mix.wav
scripts/check.sh               # builds, checks the cues, and the verifier looks at every frame
scripts/look.sh 0-1535/64      # a contact sheet of the whole film
scripts/draft.sh               # the whole film at half size, with sound
```

Then: `src/film.json` (tempo, scenes, what the music does in each of them, `"sample": false` once everything is yours), the colours at the top of `film/kit.blood`, the fonts in `film/main.blood`, `src/data/numbers.json`, the scenes in `film/main.blood` (one that has no function yet shows its name), `audio/voice/lines.json`. How scenes are written: `bloodshot.md`.
The sketch of the score plays from `film.json` alone, so your own rough cut has sound before you have written a note. `audio/config.json` still names a few places of the sample: whatever your film doesn't have is left out, and `check.py` lists it.

| Command | What for |
| --- | --- |
| `scripts/check.sh` | Seconds, for the whole film. After every edit, before you look |
| `scripts/look.sh <id>+0,<id>+24` | Frames on a sheet, `<id>+0-96/8` for every eighth. `COLS=1` for type and edges, `SIZE=4k` for the 4K file |
| `scripts/draft.sh <id>` | One scene as a small video. Look at it frame by frame around its hits |
| `scripts/draft.sh` | The whole film without motion blur, with sound. The first thing for judging pace |
| `python3 scripts/cues.py [--names]` | Checks and lists the cues, `--names` shows the seventeen sounds |
| `audio/build.sh [--final]` | Everything about the sound in about 15 seconds |
| `python3 audio/score/plan.py` | What to order from a music generator, and which bar of the take belongs to which scene |
| `python3 audio/split.py <recording>` | Cuts a recording of several words or readings into single files |
| `scripts/render.sh 4k` | The real render, in chunks. Stopped and started again, it carries on |
| `scripts/finish.sh <mezz> <out.mp4> <mix.wav>` | The encode. `HEIGHT=1080` makes the 1080p file out of the 4K one |
| `scripts/small.sh <mezz> <mix.wav> <out.mp4> [MB]` | A copy under a size limit, for GitHub and chats |
| `scripts/mux.sh <picture.mp4> <mix.wav> <out.mp4>` | A new mix under a finished picture, in seconds |
| `scripts/patch.sh` | Puts a few newly rendered chunks into an older render |
| `python3 scripts/qa.py <film.mp4> [folder]` | Checks a film from the outside and makes the sheets to look at. Two seconds for a draft: `qa.py out/draft.mp4 out/qa-draft` |

If something else is more natural for the subject (a game engine, the product itself), use that and keep the clock, the sound bench and the checks. They only need `film.json`, the cues and a video file. The same workshop in Remotion is `assets/starter/`, with its own README. `bloodshot.md` says when to take it.

## Order of work

| Step | Done when |
| --- | --- |
| **0. The work itself is finished** | What the film shows is merged or final, and every number is measured on the finished thing. A film about something that still changes is made twice |
| **1. The idea** (`story.md`) | One sentence that passes all the questions, a treatment that strangers chose out of three, and a script a cold reader grins at |
| **2. The clock** (`format.md`) | `plan.md` from `assets/plan-template.md`: scenes with bars, words, sounds, numbers, and what is not said |
| **3. The workshop** | The starter runs with your clock, colours, fonts and numbers. Every scene is a stub that says what will be seen |
| **4. Rough cut** | `draft.sh` with stubs, sketch score and placeholder voices has the right pace. This is the cheapest moment to throw something away. Change the clock now, not later |
| **5. Building** | Scenes, voices and score side by side. One owner for each file (`briefs.md`) |
| **6. Looking** | `qa.py` on the draft: every bar, every join and hit frame by frame, the first frame, the board at full size and at 360 px. Then cold viewers, then listeners. All of that before the 4K render, not after it |
| **7. Rendering and delivery** | See below |

Steps 1 to 4 are one person's work. In 5 up to five can work at once: the world and hook, the drop, the numbers, the sound, the special material (voices, data, demos). The one who coordinates owns the clock, the kit, the theme, the joins and the final render,
and looks at frames of every scene themselves instead of believing a report.

On one machine previews take turns by themselves (`scripts/turn.sh`). Set `RENDER_LOCK` to one file for all projects on the machine, and don't start a final render while others measure something.

## Rendering and delivery

1. `audio/build.sh --final` and `scripts/check.sh` are clean.
2. `scripts/render.sh 4k`. On eight cores without a GPU the reference film's 3,456 frames took 13 minutes: 3.5 to 12 frames a second for tiles and type, and 0.8 in the one scene with heavy 3D. The two encodes take five more.
3. `scripts/finish.sh` twice from the same 4K render: the 4K file, and `HEIGHT=1080` for the 1080p file. That is sharper than rendering 1080p. If a copy has to play on GitHub: `scripts/small.sh`.
4. `python3 scripts/qa.py` on each file. **Look at the sheets**: every cut, every hit, `phone-1.png`. Look at the frames it lists as empty or still. Every line that starts with `!` is a fault.
5. Share the 4K and the 1080p file and open both links once. A free GitHub account takes attachments of up to 10 MB: `gh pr comment <number> --attach film.mp4` (GitHub CLI 2.99) gives an address that plays in issues, pull requests and release notes. GitHub plays videos from nowhere else.
6. Keep the project folder. Remarks come, and a new label is ten minutes of work then.

Say what you delivered and what you didn't check. If nobody could hear the sound, say that.

## Changes to a finished film

- Change what was named, nothing else. "Directionally good" means: this cut, better. It doesn't mean a new concept. Keep the version before, people often like it more.
- A new mix: `audio/build.sh`, then `scripts/mux.sh`. No render.
- A new number or label: edit, render only the chunks it touches (`scripts/render.sh 4k 384-575`, on the borders of its chunks of 96), `scripts/patch.sh`, `scripts/finish.sh`. Then compare a frame outside the change with the old file: it has to be the same.
- A scene that gets longer moves everything behind it: change `film.json`, build the sound again, render everything behind it.

## Things that cost hours

- A number counted by hand. "25 of 25" was 31 of 31 once a script had counted. Whatever the film counts, a script counts, and its command goes into the plan as the source.
- A film length written into a script. It comes from `film.json`, everywhere.
- Fades, or a mix that fades in: the first frame is the poster and the first sound sits on frame 0.
- Two people editing the same file. One owner each, and new kit parts go next to the scene that needs them.
- Believing the sheet: one frame a beat hides a flash on the frame after it. Look at hits frame by frame.
- An upload that fails because the file is large. If 4K gets over about 100 MB raise `CRF` by one.
