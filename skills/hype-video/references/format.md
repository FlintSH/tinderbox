# The format: clock, beat sheet, lengths

## The clock

150 BPM, felt at half time: the heavy beat on one, the snare on three. 60 frames a second. A beat is 24 frames, a bar 96 (1.6 s), a sixteenth 6. Everything that
happens in the picture or in the sound happens on this grid, and both read it from the same file (`src/film.json` in the starter). That is what makes the film feel like one thing.

Half time is why it feels like a trailer and not like a rave: the picture can cut fast while the music walks. Other tempos need whole frames for a sixteenth: 75, 90, 100, 112.5, 150 or 180 BPM at 60 fps.

## The beat sheet of the reference film

57.6 seconds, 36 bars. This is the shape to keep. What is in it is new every time.

| Bars | Seconds | Part | What it does | In the reference film |
| --- | --- | --- | --- | --- |
| 1–5 | 0–8 | **Hook** | One picture, one performer, one odd true sentence | "Hello. I live inside your Docker image." |
| 6–10 | 8–16 | **World** | One proof a bar, each a hard cut or one camera move, each doing its real job | A compiler, a theorem prover, a ham radio, ASCII art, a plastic ear |
| 11 | 16–17.6 | **Pile-up** | Everything at once, a new one every eighth, cut off dead | Eight voices at the same time |
| 12–13 | 17.6–20.8 | **The reason** | Near silence. The absurd truth in one sentence | "All of this, to grab one frame of a video." |
| 14 | 20.8–22.4 | **The turn** | The performer notices. One or two words, then 12 frames of nothing at all | "Oh no." |
| 15–18 | 22.4–28.8 | **The drop** | The change itself, physically, with everything the music has. The first big number on the second or third bar | 437 MB fall off the screen. −77% |
| 19–20 | 28.8–32 | **Proof** | Suddenly small and precise: it still does what it did | "Same frame." |
| 21–30 | 32–48 | **Numbers** | Three or four results, two or three bars each, each shown by something happening at real speed | A download race, a size that has to be zoomed in on, two clocks |
| 31–33 | 48–52.8 | **Board** | All of them once more, one on each beat, then two seconds of nothing moving | Four numbers |
| 34–35 | 52.8–56 | **Name** | Logo, name, address. One hit that rings out | |
| 36 | 56–57.6 | **Last look** | One more picture after the name: something small from the beginning, and now it means something else | Dark. Two eyes. "Hello?" |

The proportions behind it: a good third story, a tenth drop, four tenths proof and numbers, a tenth ending. The drop comes at 39 percent, in a film of 30 seconds at 47, because the story needs its bars. Loud parts are only loud because of the quiet part right before them:
the reference film measures −20 LUFS in the reason and the turn and −11 in the drop.

## Other lengths

Starting points, not forms to fill in. Bars that a film has no use for go to the world or the drop, or it is shorter. "Results" are numbers or moments in which the thing does its job.

| Length | Bars | Hook | World | Reason and turn | Drop | Proof and numbers | Board | End |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 30 s | 19 | 3 | 4 with the pile-up | 2 | 3 | 4: one result, or two short moments | none, the last picture stands for two seconds | 3 |
| 45 s | 28 | 4 | 5 with the pile-up | 2 | 4 | 7: two results | 3, or those bars go to the world | 3 |
| 60 s | 36 | 5 | 6 with the pile-up | 3 | 4 | 12: up to four results | 3 | 3 |
| 90 s | 56 | 7 | 9 | 4 | 6 | 20, with a second quiet moment and a second, smaller drop | 5 | 5 |

For a length in between take the shorter row, and give what is left to the world, the drop or the one moment that wants to be held. 40 seconds, for example, are the row of 45 without its board. The drop falls somewhere between 36 and 48 percent, the shorter the film, the later. The three bars of the end are two seconds of name that nobody shortens, and the last look.

Pick the length from what there is to say. One strange fact and one number: 30 seconds. A whole release: 60. When in doubt, take the shorter one. Above 90 seconds it's no trailer.

**The part after the drop is where people stop watching.** Nearly every reader and viewer who got bored so far got bored there. A result gets its bars only if it is as good as the one before it and happens to somebody the film has already shown (`story.md`, section 7). Two that land beat four that are complete, and the rest has a place in the text next to the film.

**When there is no big number.** Not every subject got smaller or faster. Then the drop is the thing itself doing its job for the first time, at full size, and "Numbers" becomes two or three moments out of the viewer's day in which it does that job, each shown for real.
There is no board then, or it is those moments once more. Don't invent a percentage.

**When it covers a whole release.** One story, not a list. Take the change with the best story for hook, turn and drop. Another change gets a shot after the drop only if it can happen to the same people in the same world. Everything else is in the changelog and stays out of the film: nobody misses it there, and a row of features is where they leave.

## Rules of the clock

- A hit lands on the frame of its beat. What lands is in place on that frame and settles within 9. An ease-out that ends on the beat feels late.
- A move that ends on a beat speeds up into it and stops dead.
- The four beats of a bar are not all used. Leave holes, the next hit needs them.
- Something new every bar, at most two new things at a time. Every scene gets one idea.
- Silence is a scene. Twelve frames of digital zero before the drop do more than any riser.
- Hold the board and the name for real: two seconds without anything moving.
- At least every second shot shows a thing and not a sentence.
- Never two scenes in a row with the same layout, the same size of type or the same direction of movement.
- Shots that show a measured thing run at its real speed. If a second is shown slower or faster, the screen says so ("8× slower"). A demo with a measured time ends on a beat, so count back from there: 0.58 s are 35 frames, it starts 35 frames before the hit.
