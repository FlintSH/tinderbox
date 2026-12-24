# The picture

## The look

One world, built from the real thing: the map of an image where every file is a tile, a wall of real screenshots, a log that scrolls, a queue. Decide which one before the first scene. Everything in the film happens in it or is made of it.
**Type alone is not a world**, however well it is set. A tool that has nothing but text to show still has the thing it works on, the pile it moves, the page that comes out, the desk of the person who uses it. Build that, and let the words happen in it.

- **Near black, flat.** One background for the whole film. No gradients, glow, shadows, glass, rounded cards, icons, emoji, stock pictures, particles as decoration.
- **A colour is a job.** One for the new thing (the product's own), a grey-blue for the old state, white for the words, the tool and the performer. Nothing else gets a colour, except real content such as a real screenshot. If orange means "new", nothing old is ever orange. If the old state is the loud one, let it be loud, and the noise is what stops. If nothing in the film is old or new, the colour belongs to the one thing everybody in it is after, and turns up nowhere else.
- **Type from the product** if the licence allows it, otherwise one strong grotesque and one mono. Results 200 px and up, names 72, values beside a result 60, one note of 32 a shot. All of that at 1080p, inside x 140 to 1780 and y 60 to 1020.
- **What has to be read to follow the story is larger than you think:** 72 px on a ground of its own, 96 px and up without one. Two of two viewers missed lines of 64 px on black, and with them the joke.
- **One thing to look at.** One number of 200 px or more in every numbers scene, one idea a shot, big empty areas around it. If a frame needs an explanation, take something away.
- **Areas are to scale.** If two things are compared, they use the same unit at the same size: one tile is one megabyte in both. A comparison that is drawn too kindly is a lie people notice.
- **It has to work at 360 px width and without sound.** Most people see it on a phone, muted. Look at `phone-1.png`.
- **The first frame is the poster.** Platforms show it, or the one at one second, before anybody presses play.
- **Contrast.** Small text against its own background at least 4.5 : 1, in the dark scenes too.

## The tool

The film is cut by the product's own gesture. For a screenshot tool that is the capture: crosshairs, a selection with its size label, the shutter, and what was captured shrinks into the corner while the next scene already runs. For a package manager it could be the lock, for an editor
the cursor, for a queue the next row. Find it, build it once as a component, and let it act in both halves of the film. It is also what does the drop: the tool crops the old weight away.

## Motion

- What lands is on its place on the frame of the beat and settles within 9 frames. Bigger things settle slower, never longer than a beat.
- Moves speed up into the beat and stop dead. Then nothing moves. Holding still is what gives a hit its weight.
- Nothing idles. No floating, breathing, drifting, slow zooms. The performer is the exception, and only its eyes, or whatever it has.
- No fades and no crossfades. Things cut, wipe, slam, get cropped or fall. Six frames of opacity are fine for one small line of text.
- **Measured data never eases.** Counters, races and loading run at one constant, stated speed. A bar that slows down at the end tells people the number is decoration.
- Weight: a large thing hangs for 3 to 5 frames before it falls, then it is fast. Shake the camera for 6 to 9 frames, a few pixels, only for the two or three heaviest hits, and check the edges of the layer.
- Motion blur only for what moves more than about 40 px a frame, as real sub-frames, not as a filter. It is what makes fast things look expensive, and it costs render time.
- At most two changes of brightness over the whole frame within a second. More than three is dangerous for some viewers, and `qa.py` counts them.
- One camera for scenes that share a world: compute it as one function of the film frame, so that a scene ends exactly where the next begins.

## Scenes that worked

Take the principle, not the scene.

| What it has to say | How it was shown |
| --- | --- |
| It weighs a lot | Every file as a tile, area is bytes, the whole frame full of them, all with their real names |
| All of it goes | The selection stays around the part that is kept, the rest loses its hold, hangs for a moment, and falls past the camera, heavy pieces slowly, small ones like gravel. The counter only ever shows what is still there |
| It still does the same | The old and the new version really grab the same frame of the same video, compared pixel by pixel. "Same frame." |
| It loads faster | Both load at the same speed, one tile a megabyte. The new one is done, the big percentage lands, and the old one is still loading. That wait is the joke |
| It is tiny | At the old scale it is five tiles on an empty screen. Hold that. Then fall into them until they fill the frame |
| It starts faster | Two clocks in real time, nothing else, no music. One stops |
| All of it | Four rows, one on each beat, bar, both values, percentage. Then two seconds of nothing |

## Rules for the code

- Every frame is a function of its number. No state from the last frame, no `Date`, no `Math.random` (seeds: `kit/random.ts`), no CSS animation or transition. Frames are rendered out of order by several browsers.
- Whatever loads late needs `delayRender()`: fonts, pictures, workers.
- Text and tiles on whole pixels while they stand still. Neighbouring tiles share an edge without a seam, also at 2×.
- Everything has to survive 4K: no bitmap that is only 1080p sharp, canvases at the scale of the render.
- No film grain and no dithering in near black. H.264 turns them into blotches or stripes. Flat stays flat.
- No measured value typed into a scene. It comes from `src/data/numbers.json` with its source.
- Aim for under two seconds a frame at 1080p in the heaviest place. Without a GPU, 2D canvas often beats WebGL.
