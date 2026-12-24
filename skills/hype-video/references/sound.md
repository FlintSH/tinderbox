# The sound

Half of the film. Nobody on the job may be able to hear it, so everything here is either measured or judged by listeners (section 5). Never say you listened if you only looked at levels.

Contents: 1 the order of work, 2 the score, 3 the effects, 4 the voice and the mix, 5 listeners, 6 what went wrong before

## 1. Order of work

1. The sketch score, placeholder voices and stand-in effects of the starter are there from the first minute. The sketch plays what `film.json` says about each scene (`"music"`: quiet, none, drop, drive, light, full, end) and strikes along with the big cues. Judge the rough cut with it (`audio/build.sh`, `scripts/draft.sh`).
2. As soon as the clock is fixed, start on the real sound. It takes as long as the picture and doesn't have to wait for it: scenes write their cues while you work, and `audio/build.sh` picks them up in seconds.
3. Two complete scores. Listeners choose blind. Then one round on what both of them named, and no more.

## 2. The score

**What it should be.** A proper launch trailer: dry, modern, confident, one motif of four notes that comes back all film long, real drums at half time, holes for the voice, one drop. It should make you sit up once. What it must not be: a rave (breakbeat, four on the floor,
supersaws, long risers), an advert (ukulele, claps and whistles, corporate piano), a film trailer (choir, braams). "Exciting" comes from the contrast with the quiet before it, not from more layers.

**Two that really differ.** For example a dry electronic one and a small band with fuzz bass and brass. The reference film sketched its first choice electronically, and two listeners independently preferred the band and called the other one club music. You can't know that from numbers.

**Generated takes.** `audio/score/plan.py` turns what `film.json` says about the scenes and what `plan.json` says about the sound into plans for the ElevenLabs music tool, and prints which bar of the take belongs to which scene. Any other generator that takes sections works the same way.
The folder a tool shall write to has to exist before you call it. What was measured on that model:

- It keeps the tempo exactly and starts about 25 ms after its own zero. `desk.py` corrects that.
- Tell it half the tempo for half time (75 for 150), with "kick on beats 1 and 3, snare on beats 2 and 4".
- Sections change on time with `context_adherence` "low" (24 of 27), rarely with "high" (5 of 24). Only the first section gets "high".
- A section is at least 3 seconds. It ignores everything shorter: dead stops, single hits, a bar of silence. `plan.py` leaves scenes without music out, nobody has to pay for silence. It often ignores the key too, `take.py` shows what it really plays.
- A drop often arrives without its bass. Look for the take whose first bar jumps by 6 dB in the low band, or take the drop from one take and the groove from another.
- It costs about 900 credits a minute. Ask for the plan's sections in three to five takes a score rather than one perfect one, and cut the best bars out.
- **With little money:** one take each of two scores, and the desk plays the rest: hits, motif, holes. All words of a voice in one or two requests, cut apart by `audio/split.py`. A film of 43 seconds needed 1,059 credits that way, music and voices together.
- Prompts describe only sound. Never the name of the product, the client or what the film is about. Say what you don't want in the negatives.

**Putting it together** (`score.py`). Cut whole bars on the bar line, with their attack on the grid. Then layer hits of your own on the frames that matter: kick, sub and a snap on one sample. Cut the dead stops yourself. Write the motif in where the takes don't have it. Let the arrangement
follow the picture: a hit on every row of the board, nothing under the two clocks.

**Shape in numbers.** The drop is 5 LU or more over the music before it, `check.py` says so if it isn't. The bar before the drop is at least 8 LU under it, and the last 12 to 18 frames before it are digital silence (`before_drop` in `config.json`).

## 3. The effects

Every event in the picture that has weight gets a cue in `src/cues/<scene>.json`, written by whoever builds the scene, on the frame where it lands. `audio/sounds.py` has seventeen of them, layered out of thirteen dry recordings (`audio/recordings/README.md` has the prompts).

- **Dry, short, cut hard.** One recording for the attack, one for the weight, a short tuned body under both. All of them on one sample.
- **The product's gesture gets the signature sound**, always the same, and it is the loudest effect besides the drop.
- **Tuned to the score**: the bodies are multiples of `root_hz`.
- Loudness is relative to the music at that moment, so that a tick is there in the drop and doesn't jump out in the quiet.
- Many small ones get quieter the more there are. Tiles that load are one `run`, not two hundred ticks.
- Two or three big hits in a film may push the music down for a fifth of a second (`duck`). If all of them do, none does.
- For another subject record or generate the sounds of that subject, and give them the jobs of the old ones.

## 4. The voice and the mix

- The line starts on its frame, and its words come up as they are said (`audio/lines.py`). Lines that talk into each other on purpose get `"overlap": true`.
- **Casting a generated voice:** look for a person with an age, a job and a mood, not for "a narrator". Let three of them read the same two lines, the driest one and the last one of the film, and let listeners choose blind, as with the score. Then ask for every line several times. The reading that sounds as if somebody has said this too often is rarely the first.
- A synthesizer says one single word badly. Let it say several, or the same one three ways ("Sync. Sync! Sync?"), in one request, and take the best (`audio/split.py`).
- The voice is in front: 8 to 10 dB over everything else between 300 Hz and 5 kHz. The mix takes music and effects down there, only there, and only while it speaks.
- A little body, a small dry room, a bit of place left or right (under 0.45), nothing else. If it is an old machine, it should sound like one.
- **Read what a synthesizer is going to say as phonemes before you use it.** One read "live" as in live TV and "compiler" as "kumpuhler". Spell such words the way they sound. Check generated lines with speech to text too.
- Target: −14 LUFS integrated, true peak under −1 dBTP after AAC, low end in the middle, digital silence where the plan says silence. `audio/check.py` measures all of it.

## 5. Listeners

Use a model that can really hear audio files, two of them for a choice. They know nothing about the project except the brief (`references/briefs.md` has it word for word). The method matters, because listeners like to write what they expect:

- **Blind.** Files are called `first` and `second`. The two listeners get them in opposite order. If both prefer "first", or both "second", they chose the place and not the music. Then a third one hears only the drop and the ten seconds around it, or you take the one with the clearer motif and say that nobody could tell.
- **Prove that it heard.** Ask for things only the sound can tell: at which second something happens, what an instrument does there. Compare with the cue list. A report without that is worth nothing.
- **Short pairs for details.** Two to seven seconds, `1a` and `1b`, in random order, with at least one pair that is the same file twice. A listener who hears a difference there isn't heard on anything else.
- **Act on what two of them name**, or one of them names and the measurements confirm. Change that, nothing else.
- **A last pass on the finished file**, faults only: clicks, cut-off tails, words nobody understands, something that jumps out.

If nothing on the machine can hear, say so in the delivery and send the user the sound first.

## 6. What went wrong before

- A pitch that bends sounds like a cartoon spring. A short sine sounds like a water drop. Noise that swells and fades sighs. A row of creaks croaks. Many low notes at once growl.
- A tick with a tone in it is a tick once and a beep thirty times. `python3 audio/sounds.py` prints how much of a sound is one single line: keep small sounds under 10 percent.
- A click that is cut off by a silence sounds like a mistake in the edit. A light switch needed its spring, its lever 28 ms later and a small room before it sounded like one.
- Shutters without anything between 300 and 700 Hz sound like a mouse click.
- Falling blocks and a band both live around 230 Hz. One of them has to go there.
- Brass between 2.5 and 5 kHz bites. `tame` in `config.json` holds a band back only where it stands out.
- The last hit before a new part should ring over the bar line, or the music sounds cut.
