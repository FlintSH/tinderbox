# Recordings

`audio/sounds.py` builds every effect of the film from these thirteen. Put each one here as `<name>.wav`, `.flac` or `.mp3`. Until
then a synthetic stand-in plays, and `audio/check.py --final` refuses the film.

They can come from a sound effect generator (the prompts below were written for ElevenLabs), from a library whose licence allows it,
or from a microphone. What counts: one event, very close, bone dry, no room, no music, no tail that isn't the object itself. Get two or three of each and
keep the one with the hardest attack. `python3 audio/sounds.py` writes all finished effects to `audio/out/sounds/`.

| Name | Seconds | Prompt |
| --- | --- | --- |
| `blade` | 0.6 | Precise electronic camera shutter, a single fast metallic blade snap with a soft low thump under it, studio recording, dry, premium |
| `button` | 0.5 | Solid industrial push button pressed once, low thock with a tight click, dry, close |
| `tick` | 0.5 | Single dry click, one tiny sharp transient |
| `latch` | 0.5 | Bank vault bolt snapping home once, precise heavy steel click, dry, close, no reverb |
| `slab` | 1 | Heavy granite slab dropped flat once onto concrete, massive dull thud, dry, close, no echo |
| `shear` | 0.8 | Industrial metal shear cutting a steel sheet in one stroke, hard snap and heavy thud, dry, close |
| `chip` | 0.5 | One small ceramic tile chip dropped on stone, single tiny knock, close, dry |
| `rail` | 0.8 | Precision steel rail sliding fast on ball bearings, short, close, dry, mechanical |
| `air` | 0.8 | Large heavy object flying past the camera very fast and very close, low short air displacement, dry |
| `switch` | 1 | One old bakelite wall light switch flipped once, a firm snappy click clack, very close microphone, bone dry, no room, no hum |
| `collapse` | 3 | A truckload of heavy concrete blocks and wooden crates collapses and crashes down on a concrete floor, big low impacts first, then smaller pieces, close and dry, no reverb, no explosion |
| `metal` | 3 | Heavy steel door slam, one huge metallic clang with long dark ringing tail, instant attack |
| `type` | 2 | Old mechanical teletype printer typing a fast burst of characters, metal type hitting paper, very close microphone, bone dry, no room, no bell |

The palette is a shutter, steel, stone and small switches, because the film it comes from was about a screenshot tool. For another subject ask for the
sounds of that subject: its keys, its motor, its paper. Keep the names, they only say what job a sound has.

A prompt describes a sound and nothing else. Don't send the name of the product or what the film is about to a generator.
