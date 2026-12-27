---
name: hype-video
description: 'Make a trailer, hype video, teaser, promo, launch film or release video, from the idea to a finished, rendered and shared MP4: a short film that tells one true story about the thing, funny or moving, with its own music, sound and voice, and measured numbers that land on the beat. Use it whenever someone asks for a trailer, hype video, promo, teaser, launch or release video, "a video about this release", "a video with your findings", something to post about a project, or wants a feature, PR, benchmark or product shown off in motion, even if they only say "make a video about it". Also for changing a film that was made this way. Not for tutorials, screen recordings, narrated walkthroughs, captions, or editing footage somebody shot.'
---

# Hype video

You make a film of 30 to 60 seconds that people send to each other. Not a slide show with music, and not a dashboard that moves. It has one idea that is only possible for this subject and that nobody needs to have explained,
somebody in it who has something to lose or wants something badly, a moment where everything goes quiet, a drop, and numbers that are true.

The reference is a trailer for a Docker image that got 77 % smaller. [Watch it](https://cdn.fl1nt.dev/GAGE1/wBb2Kt.mp4) if you can, and look at all three sheets in `assets/reference/` before you write a word. While taking the old image apart,
someone found a speech synthesizer in it that nobody had ever used. It tells the story in its own real voice, shows its neighbours at work, finds out why the camera has come, says "Oh no.", and falls off the screen together with the 437 MB it came with.
After that nobody talks any more, the numbers do.

That film is the bar for the craft. It is not a template for the content.

| Stays the same | New every time |
| --- | --- |
| The shape: hook, world, pile-up, the reason, the turn, silence, drop, proof, numbers and their board if there are any, name, last look | The idea, the performer, what is at stake |
| The clock: 60 fps, 150 BPM at half time, picture and sound on one grid | The world everything happens in |
| Near black, flat, white for tool and words, and one colour with one meaning: the new thing next to a quiet old one, or whatever everybody in the film is after | Which colour that is. The type and the gesture of this product |
| Told dead straight. Everything shown is real and did run | The joke, or what somebody wants |
| Few things on screen, huge, sharp, on the beat. Data never eases | How size, time or amount becomes something you can see |
| Own music, effects and voice, −14 LUFS, a drop that comes out of silence | The motif, the sounds, who speaks |
| All numbers from one file with their source. A 4K and a 1080p file, checked from the outside | The last look |

**Never take from the reference:** the two square eyes, the talking tile, the falling tiles as the drop, the parade of neighbours with one line each, somebody lost who says "Hello?" in the dark. (One more look after the name stays, but at something of your own.) If your film could be mistaken for a sequel, start again.

## Before you start

- **Can people get it?** Look at the last release, the main branch and the state of its pull request before you do anything else. If it isn't finished, merged or measured, finish that first: a film about something that still changes is made twice.
  If it was turned down or never shipped, say so at once. Make the plan if you like (run its branch in a copy, and write down how far that is from today's main), and build nothing: nobody who sees the film could use it.
- Read `~/.config/hype-video/local.md` if it exists. It has what is special about this machine: earlier films (no idea twice), recordings, which model can listen, how to share, limits.
- Read what was asked, word for word, and earlier remarks about films or music. Write them into the plan as quotes. What somebody said about the last film counts more than anything in here.
- Check what the request takes for granted. "New", "now" and "faster" are claims too. If the history says something else, the film says what is true, and you mention it when you hand it over.
- Pick the length from what there is to say: one strange fact and one number is 30 seconds, a whole release 60. When a length was asked for, that is it, to the nearest bar, and "under 45" is a limit, not a target.

## The order of work

Each step has a gate. The early ones decide whether the film is any good, the later ones only whether it is clean. Spend a third of the effort on 1 and 2.

**1. Find it.** With the quotes and the earlier ideas you have just collected, send an outsider off: a fresh agent who gets the request and the project, has read none of this, and writes a film of its own (`references/briefs.md`, "The outsider"). Then read `references/story.md`, all of it. Take the subject apart yourself: run it, unpack it, read its history. Then look at the other side, the day of the person who watches. Two lists: what you found, and what they know. Ten ideas out of where the two meet, the obvious ones out,
all questions for the best two or three. Then two treatments of your own, one that makes people laugh and one in which somebody wants something, at least one of them with a voice. Two fresh readers choose blind among the three (`references/briefs.md`, "The choice").
*Gate: one sentence that makes somebody want to see the film and that needs no second one, and a best moment that can only come from this product. Strangers would send this film to a friend, and what they say the thing does is what the request says it is for.*

**2. Write it.** Read `references/format.md`, "The look" and "The tool" in `references/picture.md` and the first paragraph of "The score" in `references/sound.md`. Make a folder for the film (`local.md` may say where) and copy `assets/plan-template.md` into it as `plan.md`: the clock, what is seen, said and heard in every bar, the numbers, and what is not said. One more fresh reader gets the finished script (`references/briefs.md`, "The script reader").
*Gate: they retell a story, and you changed what they didn't understand. If they say "a video that shows how much faster it got", go back to 1.*

**3. Set it up.** Read `references/production.md`. Read `references/bloodshot.md` with it: films are drawn by Bloodshot. `assets/bloodshot/new.sh <folder>` puts the workshop into the same folder. Put in your clock, colours, type and numbers, make a stub of every scene, and render a rough cut with the sketch score and placeholder voices.
*Gate: the pace is right with grey boxes. Change the clock now, later it costs hours.*

**4. Build it.** Read `references/picture.md` and `references/sound.md`. After every edit `scripts/check.sh`, then real frames with `scripts/look.sh`. Scenes, voice, effects and score side by side. With more than two scenes and a way to run other agents, hand parts out as in `references/briefs.md`. You keep the idea, the clock, the joins and the last word.
Look at real frames all the time, yours and theirs.
*Gate: every scene at full size, every hit frame by frame, each demo really run.*

**5. Test it, as a draft.** `scripts/draft.sh`, `qa.py` on it, and your own eyes on every sheet. Then cold viewers who say what they saw, and listeners who can really hear, both as in `references/briefs.md`. Change what two of them name or what a measurement confirms.
*Gate: a stranger can say what the thing is, what happened, and which moment they would show somebody.*

**6. Finish it.** `audio/build.sh --final`, `scripts/check.sh`, the 4K render, both encodes, `qa.py` on each file, and your own eyes on its sheets.
*Gate: nothing marked `!`, no sample data, and you have looked at every cut.*

**7. Hand it over.** Share the file and open the link once. Answer with the title and the link first, then two sentences: the idea, and what is measured. Say what you couldn't check, for example that no one has heard the sound. Add the film to `local.md` with its idea, so the next one is different.

## Taste, when nothing else decides

- **Found beats invented.** The strangest true thing about the subject is always better than the cleverest thing you can make up. If you have no strange true thing, you haven't looked closely enough.
- **It comes to them.** The strange thing is worth as much as the viewer's way to it is short. Begin with what they know, and let what you found walk in.
- **One idea.** The second good idea goes into the next film. After the drop nothing new has to be learned.
- **Deadpan.** Nobody winks, nothing explains the joke, nothing wobbles to be cute. The more absurd the fact, the drier it is told.
- **Show it running.** A real race at real speed beats any chart. "Same frame." beats "no quality loss".
- **Quiet makes loud.** A drop is as big as the silence before it. If the film feels flat, take something out before it instead of adding to it.
- **Take away.** Words, layers, sounds, scenes, in that order. When unsure, one thing less and hold it longer.
- **Exciting is not frantic.** A proper launch trailer, not a rave: it cuts fast while the music walks.
- **Generous.** The film is proud of its subject and doesn't make fun of anybody else's work, the old version included.

## Honesty

- Every number is measured, on the finished thing, with its unit and its conditions on screen once. Comparisons use the same unit at the same size on the same machine. Not measured means not in the film.
- A number that was already published with its conditions is measured. Take it with its source instead of measuring again, and don't compare it with one of your own.
- Demos run the real program. If something has to be staged, it is obvious, or one small line at the end says what is made up and what really ran.
- Slowed down or sped up time says so on the screen.
- No private data, names of customers, unreleased plans or other people's projects, however funny. Logos and voices only where they may be used, with the credit they ask for.
- Never claim you listened if you only measured.

## When to ask

Deliver the finished film without check-ins. Someone who asks for a trailer wants to be surprised, and an idea in one sentence sounds worse than it will look. Ask before you start only if

- it would show something that is not public yet, or that people can't get,
- it needs more money than was agreed (the reference film took about 7,100 ElevenLabs credits, sound and all),
- a real person is named, quoted or imitated,
- or you can't tell which product or which audience is meant.

If nothing can generate music or effects here, the starter's own drums, bass and stand-in sounds carry a film too. Say so when you hand it over.

## Changing a finished film

Change what was named and nothing else, and keep the version before. "Directionally good" means this cut, only better, not a new concept. If a remark contradicts what is written here, the remark wins. New sound, numbers and labels don't need a new render, see the end of `references/production.md`.

## Other skills

The films are drawn by Bloodshot. Its own skill lies in its checkout and `references/bloodshot.md` says what to read there. A Remotion skill is only for the fallback, and for films that were made with it. Skills for charts, dashboards and interfaces solve a different problem, a film shows one number at a time. Use a skill for sharing files for the last step.

## What is in here

| File | Read it |
| --- | --- |
| `references/story.md` | Before anything else: the two lists, the idea, the choice, the performer, the script |
| `references/format.md` | For the plan: the clock, the beat sheet, other lengths |
| `references/production.md` | When you set up: the starter, commands, rendering, delivery, later changes |
| `references/bloodshot.md` | Before the first line of Blood: setup, commands, the kit, what the verifier wants, when to use the fallback |
| `references/picture.md` | When you build scenes: look, motion, what worked |
| `references/sound.md` | When you build the sound: score, effects, voice, mix, what went wrong before |
| `references/briefs.md` | For every test with readers, viewers and listeners, and when you hand out work |
| `assets/plan-template.md` | The plan |
| `assets/reference/` | The reference film, four frames a bar, on three sheets |
| `assets/bloodshot/` | A small complete film to build in, and `new.sh`, which copies it. Its scenes are samples and all of them go |
| `assets/starter/` | The same film in Remotion, for the cases `references/bloodshot.md` names. The sound bench and the checks of both live here |
| `evals/films/` | Measures whether films made with this skill get better or worse after a change to it |

For planning: the reference film took about four hours from the first idea to the delivered file, with up to five workers on eight cores and no graphics card. The 4K render was 13 minutes of that. A shorter film saves time in building and rendering, not in finding the idea.
