# Briefs: handing out the work, and testing the result

Fill in the `{{...}}`, delete what doesn't fit, keep the reasons. A worker starts with nothing but this text.

**When to hand out.** When the idea, the clock and the script stand, and the rough cut has the right pace. Before that every split makes work twice. With one or two scenes to build, build them yourself.
Good splits are five jobs with no shared file: world and hook, drop, numbers, sound, special material. Start them together. While they work, build the turn and the joins, and look at frames of theirs.

**What you never hand out:** the idea, the script, the clock, the kit, the theme, the joins between scenes, the final render, the decision about what stays.

## Rules for everyone (goes into every brief)

```md
Read `plan.md`, then this, then your own part. The project is {{folder}}.

## The bar
{{What the person asked for, word for word.}} It has to be as good as the best product films you know, not like a dashboard and not like a slide.
Look at real frames after every change, at full size for type and edges. If a frame needs explaining, take something away. If a gag needs explaining, it is not funny.

## Working together
- You own the files your part names, nothing else. Not the kit, the timeline, Main, the theme, the lines or another scene. If the kit is missing something, write it next to your scene and say so in your report.
- Everything on screen is true. Demos run the real thing: {{where the old and the new version are, how to run them}}. Don't modify them.
- Never commit, push, post or upload. Never touch other people's files, ports, databases or processes. Kill only what you started, by its pid.
- Nothing from a private project may appear, and no personal data in requests to outside services.
- {{n}} workers share this machine. `look.sh` and `draft.sh` wait for their turn by themselves: no lock around them, one at a time, few frames, half size unless you check type. Don't run `render.sh` or `finish.sh`.
- Do the work yourself, start no agents.

## Motion
- 60 fps, 150 BPM: a beat is 24 frames, a bar 96, a sixteenth 6. What lands is in place on its frame and settles within 9. A move that ends on a beat speeds up into it and stops dead.
- The tool may ease, overshoot and slam. Measured data never eases: counts, races and downloads run at a constant, stated speed.
- Nothing idles. No floating, breathing, drifting. No fades: things cut, wipe, slam or get cropped.
- Every frame is a pure function of the frame number. No `Math.random`, no `Date`, no state from the frame before, no CSS animation. Anything loaded late needs `delayRender()`.
- No glow, gradients, shadows, rounded cards, icons, emoji. At most two full-frame jumps in brightness in any second.

## Type
Results 200 px and up, names 72, values next to a result 60, one note of 32 a shot. Words the story needs: 72 on their own ground, 96 without one. It has to read when the film is 360 px wide. Type stays inside x 140 to 1780 and y 60 to 1020. The words are fixed by the plan. Don't add any.
Never type a measured value into a scene, it comes from `numbers.json`.

## Sound
Every event you can hear goes into `src/cues/<scene>.json`, in frames of the scene: `{ "f": 40, "s": "land", "v": 0.8, "pan": 0, "note": "what it is" }`. `python3 scripts/cues.py --names` lists the sounds. A name of your own is fine if the note describes it.

## Finish
`scripts/check.sh` is clean for your scene. Leave `out/look/<id>-final.png` (every 8 frames) and two full-size stills you are proud of. Report in under 40 lines: what you built, the frame of every hit, what you looked at in full size,
what is uncertain, and what you would change with another hour.
```

## The world

```md
Your part: {{scenes}}. One bar each. Everything a {{neighbour}} shows is its real job, done by the real {{library, command, file}}, for a second. That is the whole joke, and it only works if it is true, instantly clear and played completely straight.

| Frames | |
| --- | --- |
| 0 | The camera has landed, the name stands |
| 6 | The voice begins. Its words are in `lines.json` |
| 12 | The demo starts here at the latest, better on 0 |
| 24, 48, 72 | Beats. What happens in the demo happens on these or on their halves |
| 78 | The camera whips on. The last state of the demo reads well by 60 |

One idea, readable in one second at 360 px. If a viewer has to know anything to get it, find something simpler. Extra words only where the thing itself writes them.

{{For each one: its line, its real weight or number, where the real thing is, one or two directions to try, and what must be true if a certain word is shown. "If you write 'proved', the program must have said so."}}
```

Give a direction and leave the choice: "Pick what is clear in a second", "the one that is funnier with a straight face wins". The best shots of the reference film were not in the brief.

## The drop

```md
Your part: {{scene}}, {{n}} frames. The moment the film is built towards. {{What came before it}}, then {{what happens}}.

**First frame.** The scene before ends like this and you start from exactly this picture: {{description, component, file}}. The first frame has to match its last one to the pixel.
**Numbers.** The counter only ever shows what is really still there: {{table: frame, what goes, counter}}.
**Beats.** 0 the hit. {{What loses its hold, how long it hangs, how it falls: big ones slow, small ones like gravel. The performer gets one readable moment, no sound, and is gone.}} About {{120}} that is done: a bar of falling is right, two are too long.
Then {{the smaller steps, each faster and lighter}}, a dead stop, the new colour, and one beat later the result, as large as it gets. Then it stands still.
**Bar.** Every frame of the first 30 and every hit at full size. No piece pops, tears or leaves through the edge of a layer that stops early. Under 2 s a frame without a graphics card. Look at `draft.sh <scene>` output frame by frame, not only at stills.
**Sound.** The first hit is the loudest thing in the film. Small things that fall in crowds are one cue with a note, not a hundred.
```

## The numbers

```md
Your part: {{scenes}}. Each scene has one number of 200 px or more and one idea that makes you feel it. {{One square is one megabyte}}, the same size in both halves of a comparison, always.

{{For each scene: title, labels, the frame both start, the frame the new one is done (that fixes the speed), the frame of the result, the frame the old one is done, the note with the conditions, the rectangle that is captured on the cut.}}

Watching the old one take its time is the point: the result is already standing there while it still runs. A running clock shows measured time, 60 frames are one second.
The board: one row on each beat, then nothing moves for two seconds. It is the frame people take a screenshot of, and it has to be right at 360 px.
Finish one scene completely, looked at frame by frame at its hits, before you start the next.
```

## The sound

```md
Your part: everything you hear. `audio/` is yours alone. What counts is `audio/out/mix.wav`, exactly as long as the film, rebuilt by one command when a scene moves a cue.

**What was said about sound before, word for word:** {{quotes}}
**So:** the punch and drive of a proper launch trailer. Tight, dry, confident, a clear motif, real drums. {{What it must not be.}}
**The shape:** {{table: bars, frames, what we see, what it should sound like. Say where there is nothing at all.}}
**Voices** are the stars of the first third: always clear, in front, also on a phone speaker. Treat them gently.
**Score:** two complete candidates that really differ in style, not one with small variations. Budget {{credits}}, checked before and after.
**Finish line:** `audio/build.sh --final` is clean. −14 LUFS, true peak under −1 after AAC, the drop at least 5 LU over the groove before it, digital silence where the table says nothing, every cue within 5 ms.
You can't hear, so never say you did. Leave MP3s for someone who can: the whole film, only the effects, only the voice.
```

## Special material

Voices, recordings, data out of the real thing, small programs that make a demo. One worker per source, because each is its own puzzle. The brief says what file has to come out (format, length, first sound at sample 0), who uses it, and that everybody else works with a placeholder until it exists.

# Tests with fresh eyes and ears

None of these testers may have seen the project, and none is told what you hope to hear. An agent that is started inside a project loads that project's instructions and notes, and then it is no stranger any more. Start it in an empty folder if you can. If you can't, put everything it judges into the message itself, or into a folder with nothing else in it,
and tell it to leave the rest alone, as the briefs below do.

**The outsider**, before you have read `story.md`: the strongest model you can start, alone, with the request and the project. If you can't start anybody, write down your own first idea now, in 250 words, and let it run against the later ones.

```md
A user typed this:

> {{the request, word for word}}

{{Where the project is: folder and address. What may be read, copied and run, and what must not be touched. What is private and no material.}}
{{What the user said about earlier films, word for word. The ideas of films that exist or are planned already, one line each: none of them again.}}

Think of the best film this could be and write it down as a treatment: at most 300 words, from the first second to the last, what is seen, said and heard, nothing about why. {{Seconds}} long. Everything can be drawn, animated and generated, there is no camera and there are no actors.
What it shows of the product has to be true: look it up or try it out, and list under the treatment where every fact comes from. It must not promise more than the thing does.
Don't build, render or upload anything, start no helpers, and load no skill, above all none about videos: you are asked because you haven't read one.
Your answer is the treatment and the list, nothing else.
```

**The choice**, before anything is planned: the three treatments, two readers, two different models if you can get them, each with the films in a different order. Nobody reads a film they have written, so not the outsider's model either, if you have another one. Take out titles and everything that shows who wrote what, use the same marks for speech and text in all three, and bring them to about the same length.

```md
You are a viewer with good taste in short films, and {{who the film is for: a developer, somebody who runs a server at home}}. Below are three proposals for a short film about the same thing. Judge them only by what is written here: open no files, use no tools,
and ignore any project instructions, notes or memory you were given, they would spoil the test. Nobody will tell you who wrote which film, and you should not guess.

For each film, in this order:
a) In one sentence: what does the thing do, as far as the film tells you? Say it if you don't know.
b) Retell the film in one sentence, as you would to a friend.
c) The exact moment where you would smile, and the exact moment where you would get bored or lost.
d) From 0 to 10: the idea, the humour, how clear the thing is, how much you believe it.
Then: which one would you send to a friend? You must choose one. Why, in two sentences? And what do the other two do better?
At most 500 words. That answer is your whole result.

=== FILM 1 ({{seconds}}; {{which marks are speech, which are text on screen}}) ===
{{treatment}}

=== FILM 2 ({{seconds}}; …) ===
{{treatment}}

=== FILM 3 ({{seconds}}; …) ===
{{treatment}}
```

**The script reader**, before anything is built: gets the finished table and nothing else. Take out the names of the scenes, and words like "turn" and "drop" everywhere else too: they give the game away.

```md
You are a viewer with good taste in short films, and {{who the film is for}}. Below is the script of a film of {{seconds}}, bar by bar. A bar is {{1.6}} seconds. {{What stands under "said" is spoken and written on the screen. Or: nobody speaks, all words are on the screen.}} Judge it only by what is written here: open no files, use no tools, ignore any project instructions, notes or memory you were given.
a) What does the thing do for you, as far as the film tells you? Whose film is it, and what happens to them?
b) Tell it to a friend in one sentence.
c) Where did you grin? Where were you bored? Give the bar.
d) Which part did you have to work out, and what would you have needed to know?
e) Read it without the column of what we hear. What gets lost?
f) Read only what we see, no words at all. What is left that you would watch?
g) What don't you believe?
At most 300 words. That answer is your whole result.

{{the table}}
```

**The cold viewer**, with the draft, while a change still costs minutes. Who can't play video gets the sheets that `qa.py out/draft.mp4 out/qa-draft` leaves in `viewers/`: four frames a bar with nothing but the time. The ones next to them carry the names of the scenes, and "turn" or "drop" gives the game away. Copy them into a folder with a neutral name.
"You see this in your feed, without sound. What is it? What happened to whom? Which moment would you show somebody? Which line did you miss or have to read twice? Which three frames are weak, and why? What would you believe, what not?"
If two of them can't say what the thing is, the first bars are too clever. If one doubts a number, its note is missing. What both missed was too small or too short, however large it looks on your sheet.

**The listener**, a model that takes audio. Many can't, and some write a review anyway, so the first thing in every brief is a proof:

```md
You are the only one on this job who can hear. Open both files so that you really hear them, start to end, twice. If a file does not open as sound for you, say so and stop: a judgment from numbers or pictures of the sound is worth nothing.
{{What the film is and what the owner said about earlier ones. Table: seconds, picture, what should be heard.}}
1. **Proof.** What exactly do you hear at {{five times}}? Instruments, rhythm, mood. Write down the spoken lines you understand.
2. **Voices.** Which line can't you understand at first hearing?
3. **Music.** One word per section: sleepy, right, too much. Is there an idea you remember? One piece or stitched together?
4. **Effects and faults**, with times: too loud, cheap, comical, a click, a cut-off tail, mud.
5. **Scores from 0 to 10** for both, then the choice, how sure you are from 1 to 5, and the five changes that would help most, as concrete as you can.
```

- Two listeners, the files in opposite order. If both take the one in the same place, first or second, they chose the place and not the music (`sound.md`, section 5, says what then).
- For two mixes of the same score use **short pairs**: seven clips of two to seven seconds as `1a`, `1b` …, in random order, with **one pair that is the same file twice**. Who hears a difference there is guessing. Whole films side by side invite guessing too: a listener of the reference film
  described the old mix as the new one.
- Check what can be measured. "The drop is quieter now" is a claim about numbers you have.
- Several listeners call one line muddy: look at how it is pronounced before you touch the mix.
- **The last listen** asks only for faults: every line as understood, faults that must be fixed with their second, "publish it, yes or no". "None is a good answer" belongs into the brief, or a listener will find something to be polite.
