# Bloodshot: what draws the film

[Bloodshot](https://github.com/anomalyco/bloodshot) (MIT) is a film studio in the language Blood. A film is one function from a moment to a picture, compiled into a program. For these films that gives three things:

- A **verifier** looks at every frame of the film in about a second without drawing one: type that touches or leaves the frame, contrast, jumps, flashes, stale layout.
- **Motion blur from real moments in between**, as many as the movement needs. Nothing to build.
- 3D with real light, liquid, cloth, breakage and grading in the same program, when a scene needs a real object.

It is young (0.1.1, nothing stays compatible before 1.0). `setup.sh` pins the version this kit was written for. Don't update it in the middle of a film.

## Setup

`assets/bloodshot/setup.sh` gets it, patches one crash of the adaptive motion blur, builds the sample and says whether everything works. Run it when `scripts/check.sh` complains about anything that isn't in your files. What only this machine needs goes into `~/.config/hype-video/bloodshot.env`.

**Take the Remotion workshop (`assets/starter/`) only if** setup fails here and can't be fixed in half an hour, the film has to show a real web page running live, or an older film made with it is changed. Say so in the handover.

## A scene

One file, two functions. `main.blood` has one line for each in `draw_scene` and `marks_of`.

```blood
namespace bloodshot.FILM

priv const COUNT_LANDS: f32 = 48.0

pub fn count(rig: Rig, p: Pen, mut stage: bloodshot.Stage, mut v: ui.View<bloodshot.PreviewMsg>) {
    let m = size()                                             // entry "size" of numbers.json
    let (ox, oy) = shake(p.f - COUNT_LANDS, 7.0, 4.0)
    let p = Pen { ox, oy, ..p }
    p.page(mut stage, v)                                       // from here everything shakes as one picture
    p.title(mut stage, mut v, rig.faces, "On disk")
    p.fill(mut stage, Box { x: 140.0, y: 300.0, w: lerp(0.0, 900.0, span(p.f, 0.0, 40.0)), h: 90.0 }, BEFORE, 1.0)
    if p.n >= 48 {
        p.zoom(mut stage, v, land(p.f, COUNT_LANDS, 1.18, 9.0), 960.0, 640.0)
        let _ = p.text(mut stage, mut v, "percent", rig.faces.heavy, m.percent, 960.0, 540.0, Type { size: 240.0, ink: AFTER, track: -0.03, center: true })
        p.done(mut stage, v)
    }
    p.done(mut stage, v)
}

pub fn count_marks(mut m: Marks) { m.hit(COUNT_LANDS) }
```

Read `film/kit.blood` once from top to bottom, 500 lines. `race.blood` is the best sample of a scene.

**What has to be right**

- **`p.f` for what moves, `p.n` for what steps.** `p.f` is the scene frame with its fraction, and the blur asks for several fractions of one frame. A digit, a count or an `if` that shows something hangs on `p.n`, or two states get mixed and the pop comes too early as a ghost.
- **Something large that crosses the page within a few frames** goes into a layer, with `smear` from the kit before the layer closes. Without it thin lines turn into stripes, one for each picture the blur takes. `main.blood` does it for the captured shot.
- **Declare what is sudden.** `m.cut(frame)` for a hard change, `m.hit(frame)` for a hit with its shake, `m.move_in(from, to)` for a whip, a slam or a capture. The blur never crosses a cut, and the verifier doesn't take these for mistakes. It doesn't tell you about a mark that is missing where nothing looks wrong to it, so look at the frame before every hit.
- **Order in a layer: shapes, then pictures, then type**, whatever order you draw them in. A shape over type or over a picture needs a layer of its own. Layers lie over everything that is in none, and don't nest.
- **Shakes move the page, not the lines** (`p.page`). A line of type whose own x or y changes has `moves: true`.
- **Names are shared by all files of the film**, also private ones. Constants begin with the name of the scene.
- **Whatever leaves the frame on purpose** stands between `stage.bleed_begin(v)` and `stage.bleed_end(v)`.
- Every key of a text is used once a frame. Text that comes twice needs two keys.
- At most 4096 triangles a frame (a `fill` is two), 64 layers, 64 pictures, about 500 pieces of type. Tracked type of 60 points and up, and tabular numbers, are one piece a letter.
- Measured numbers are functions from `numbers.json`, spoken lines are `line("id")`, pictures are `picture("name.png")`. A missing picture stops the build.

**Blood in a minute.** Everything is typed: `1.0` is a float and `1` isn't, `x.to_f32()` converts. Variables change with `=`, no `mut` in front of a `let`. What a function changes gets `mut` at the call: `p.fill(mut stage, ...)`. `Box { x: 1.0, ..r }` copies. `if` and `match` are values, `"$name ${a + b}"` puts values into text, `let _ =` drops a result. A string or a vector that moves out of a structure needs `.clone()`. No semicolons.

## The loop

```sh
scripts/check.sh                     # build, cues, verifier. A few seconds
scripts/look.sh race+0-96/8          # frames as they will be, with blur, on a sheet
scripts/draft.sh race                # a scene in motion
```

`check.sh` names the scene, the frame, the rule and the place. Fix the picture, not the verifier. `outside`, `overlap` and `contrast_low` are nearly always real. A `cut` or a `glide` is either a missing mark or a real jump. Low contrast shorter than 8 frames is let through and counted. **A clean check says nothing about whether the film is good.** Look at the frames.

**What it misses:** two lines of type that stand on top of each other. `overlap` was silent on that in our test. Look for it in stills of every scene.

A compile error stops at the first one and names file and line. Bloodshot's own search finds what exists: `"$BLOODSHOT_HOME/scripts/bloodshot" catalog "directional blur" --limit 5`, and the comments above each function in its `src/` are the manual.

## More than the kit

Before you invent a world, look at what is there. The kit is enough for a map, a race, a board and real pictures. Read the file in `$BLOODSHOT_HOME/skills/bloodshot/references/` for the thing you need, never all of them:

| For | Read |
| --- | --- |
| Outlined type, glass, ink in water, light beams, cursors, terminals | `graphics.md`, `type-effects.md` |
| A performer with a body, eyes, lip sync | `acting.md` |
| A real object in 3D, its material and light | `geometry.md`, `materials.md`, `lighting.md`, `camera.md` |
| Liquid, cloth, things that break | `liquid.md`, `simulation.md` |
| The look over everything | `grade.md` |

Those texts are written for people who work on Bloodshot itself. Here the clock is `film.json` and not its `Seq`, the sound comes from `audio/` and not from its synth, the page is 1920 × 1080 points at one pixel each and not 960 × 540, and nothing in its checkout is changed.

On Linux there are no SF Symbols, no `Medium3D`, `SphereCloud3D` or weathering of materials, no `--pick`, and no denoiser, so 3D needs more samples. Try one still of a 3D scene before you plan a film on it, and time it.

## Rendering

`scripts/render.sh 4k` as in `production.md`. The time goes into the blur: a frame with a shake or a fast camera is drawn up to 16 times, a still one once. If a render has to be quick, `BLUR=4` draws every frame four times and no more, and `BLUR=1` leaves the blur out. Changing the blur makes new chunks.

Without a graphics card a render takes longer than Remotion's: the sample film (25.6 s, 60 fps) took 145 s in 1080p and 637 s in 4K on 16 cores, Remotion 51 s and 187 s. Plan for it: judge with stills and drafts, render once.

Pictures are the same on every run, so a chunk rendered later fits into an older film.
