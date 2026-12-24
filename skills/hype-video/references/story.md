# Finding the idea

The reference film works because of something that was found, not made up. A file host's Docker image was being made smaller. Taking it apart turned up
that half of its 890 MB was there to grab one frame of a video, and that this half brought along a compiler, a theorem prover, a ham radio codec, an ASCII art player,
the measured ear of a plastic head, and a speech synthesizer with six voices. Nobody had ever heard those voices. So the film let one of them speak, for real, out of the published image:
"Hello. I live inside your Docker image." It introduces its neighbours. Then it finds out why the camera is here. "Oh no."

No sentence of that could be in a film about anything else. And nobody has to be told anything to follow it: something lives in *your* image, and it says hello. **That is the bar, and it has two halves.** With only the first half it is an inside joke, with only the second an advert.

The second half is the one that gets lost. An earlier version of this file asked for the first one only. Its films were called "funnier, stranger, more their own thing" by people who then chose the other film, because these began with a clever detail inside the product that had to be decoded first.

Contents: 1 the thing, 2 the person who watches, 3 ten ideas, 4 the questions, 5 let strangers choose, 6 the performer, 7 the script, 8 revisions and series

**Before you read on, send an outsider off** (`briefs.md`, "The outsider"): somebody who gets the request and the project, and has read none of this, writes a treatment of their own. In blind comparisons such treatments, written in five minutes, won every second time against films made with this file.
Who has read it thinks in its angles, who hasn't sees what is in front of them. You need both, and strangers choose.

## 1. Look at the real thing

Spend real time here. **Use it before you read about it:** getting the real thing to run takes longest and brings the best facts. Then read the diff, open the files, list what is inside, read the logs, the old issues, the comments, the
commit that started it. Write an inventory of facts, each with where it comes from. You are looking for:

- **Things that don't belong.** What is in there that nobody would expect? What did it drag along? What is the oldest, the largest, the strangest part?
- **Absurd ratios.** Everything that is only there for one tiny job. A thing that is smaller than its own logo.
- **Things that have been waiting.** Code that never ran, a voice that never spoke, a test at the end of the queue, a dialog with one line.
- **What the thing does all day.** The gesture at its core: capture, sort, send, draw, lock. That gesture will cut your film.
- **What it really looks and sounds like.** Its window, its grid, its keys, its colour, the noise it makes. You will build with these.
- **The numbers**, before and after, on the same machine, with units. Note what is not measured.

If the inventory is boring, you haven't looked closely enough. Go one level deeper: into the dependencies, the binary, the protocol, the history.

Run things as far as an idea depends on it: whatever the joke or the turn claims has to have happened twice, with two different examples, before you plan with it. What came out once is often a fluke, and what hasn't happened after five seconds may only be waiting in a queue. The rest of the measuring can wait until the plan stands.
If that takes an account, money or hours, write down what has to be run, how often, and what the film becomes if it turns out differently. Then it is the first thing you do after the script, before anything is built.
If the thing in the film is itself an AI agent, run it alone: in a folder of its own, with a demo account and only the tools the film shows, on whatever the user already pays for, and with short requests. Keep the logs. What it answers once is a line for the film only if it answers something like it every time.

Never use private data of a person, a customer or another project, however funny. Never make a fact up. If something is dramatized, it has to be obvious that it is.

## 2. Look at the person who watches

By now you have spent an hour in there, and what is funny to you needs that hour. They haven't, and they won't. So write a second list, as concrete as the first:

- **Five moments out of their day** in which they meet this thing, or miss it. What do they type, say, look for, wait for, do for the third time? Not "deploying is slow", but "you have read the same log line four times, and you know how the next one starts".
- **What is on their screen anyway.** The dialog, the file name, the sound, the sentence everybody who would want this has seen a hundred times. It needs no introduction, so it can be the first picture.
- **What they want.** One particular thing, not a benefit: this one photo, the answer to that message, the evening they lost.
- **What is different for them afterwards**, in their words. Not "supports resumable transfers", but "I closed the laptop, and it was still there in the morning".

## 3. Ten ideas, then throw out the obvious ones

**An idea is where the two lists meet:** something you found runs into something they know. A synthesizer nobody has ever used, and the image they download every week: "I live inside your Docker image." Cross the lists, look at each pair from a few of these angles, and write ten ideas of one sentence before you like any of them:

| Angle | Question | For a loading spinner that is no longer needed |
| --- | --- | --- |
| Their moment | What does everybody do there without noticing? | A hand reaches for the phone, because that is what it does while something loads. It's already there. The hand goes back |
| Wish | Which one thing does somebody want that only this can bring? | Behind it is the first picture of a grandchild. So far, grandmother has seen a circle |
| Own words | Which button, label or message says more than it was meant to? | "Just a moment." For the first time, it is one |
| Familiar scene | Which situation has everybody been in that works exactly like this? | The waiter who says "right away" every time they walk past |
| Performer | Who inside this thing would have something to say about it? | The spinner's last day at work |
| Loser | Who loses something because of it? | It has turned for nine years and nobody ever looked at it on purpose |
| Witness | What has seen all of it, silently? | The mouse pointer that had to wait next to it |
| Literal | What if the technical term was meant literally? | "Optimistic update": a very optimistic one |
| Real run | What happens if you just show it, at real speed? | Old and new load side by side. The new one is finished before its name is read |
| The film is the proof | Can the film itself be made with the thing, or be what it works on? | Every cut waits for a real page to load. After the drop the film has no gaps left |
| Scale | What does this number look like as a place or an object? | All the spinning of a year in one turn |
| Archaeology | What did you dig up? | The comment from 2017: "temporary" |

**Own words** has paid off most. In three of the four test films that strangers liked best, the line they quoted was a button, a label or a piece of small print the product already had. So read every string of the interface once, in the source and not on the screen: buttons, empty states, errors, the line under the progress bar.

The examples in this file show the angle, and as ideas they are used up. Don't take one because it happens to fit.

Out go, because everybody has seen them: a tour through the features, a day in the life, a movie trailer voice, "in a world where", a countdown, a rocket, a race car, a comparison with an elephant or a floppy disk,
a robot with a cute face, a person at a laptop, typing in a terminal as decoration, a glitch effect, exploding cubes, the logo that is assembled from particles, and the picture that the product's name already paints.
Out go ideas that only look clever: a chiptune because it is about computers, a race with times you worked out instead of measured, a gag that needs a second sentence, a joke for the people who built it.

## 4. The questions

Take the best two or three and answer all of them in one sentence each. An idea that fails one is not the idea yet.

1. **Can it be said in one sentence** that makes someone want to see it?
2. **Does it begin with something the viewer knows?** Count what they have to be told before the first joke works. Nothing is best. One thing is fine if the first line says it: "I live inside your Docker image." With two it is a film for the people who built it.
3. **Is it only possible for this subject?** Swap the product's name for another one. If the whole film still works, throw it away. When others have the same feature, the sentence may be true for them too. Then the best moment has to be from here and nowhere else: this product's own words, its window, something that was measured on it.
4. **Is it true?** Every fact in it was found or measured. The demos in it really run.
5. **Is there someone with something to lose, or one thing they want**, and a moment where they notice? That is the turn. Without it there are only facts in a row.
6. **Does the change cause the turn?** The drop has to be what happens to them, not a new topic. The voice is cropped away together with the 437 MB it came with.
7. **Is the best moment also the demonstration?** What people retell should show what the thing does for them, and the main thing, the one the request names. That it runs in the background is a detail. If the best joke still works with the product cut out of it, it is a gag about its insides.
8. **Does the end pay off the beginning?** In the reference film the screen is dark, the logo is gone, and two eyes open: "Hello?" The best ends make you want to see the beginning again.

And one for the tone: is it funny without anybody explaining it, winking, or saying that it is? Deadpan. The more absurd the fact, the drier it is told.

**Funny is one way, wanting is the other**, and nobody can say beforehand which one wins. In one comparison all four readers gave the funnier film more points for humour and would send the other one: somebody in it wants one particular thing, the viewer has almost forgotten it, and then it arrives, and only the product could bring it.
In the next one, about the same feature, a better joke won. So write both, each as good as you can make it. The one about wanting just as dry, without a sentimental word.

## 5. Let strangers choose

You can't judge your own idea any more, because you know what everything in it means. So before you plan anything, write two of them as treatments: 200 to 300 words each, from the first second to the last, what is seen, said and heard, and nothing about why.
Make them really different: one that makes people laugh and one in which somebody wants something, or two films that belong to two different people. Everything they claim about the product has already happened, or readers fall in love with the one thing that turns out to be wrong. Only what would take an account, money or hours may still be open, and what the film will be made of, a demo library for example.
The outsider's treatment is the third. Check its facts like your own, and leave its story alone. Give all three to two fresh readers, each in a different order (`briefs.md`, "The choice"). It takes minutes, and it is the best spent time of the whole job.

- Both choose the same one: that is the film, whoever wrote it. Look at what they praised in the others, and take a picture, a line or the end along if it serves the same idea.
- They disagree: a third reader gets those two, and two of three are enough. Something false may be put right in between, nothing else.
- **What do they say the thing does?** It has to be what the request says it is for. If they only name a side of it, the film is about that side: bring the main thing in, or take the film that has it.
- Then rebuild what they stumbled over, also the middle and the drop. As long as it is the same person's film with the same turn and the same end, it is the film they chose. If one of those changes, it is a new one: let it run against the winner once more.
- Both say "clever" and mean "I had to think", or neither can say what the thing does: back to 3. More labels don't repair an idea that has to be decoded.
- If the outsider's film wins, it is yours now. Bring it onto the clock and into the look of `format.md` and `picture.md`, and keep word for word what the readers quoted.

## 6. The performer

Something that is part of the subject and gets very little to act with: two eyes, a cursor, a lamp, a row that moves up by one. Less is funnier. In the reference film every voice is
its own tile on the map of the image with two square eyes. They look, they blink, they stop. No arms, no smile, no wobble. A hand, a pointer or the viewer's own screen can carry a film too.

- **One line introduces it:** who it is, and what it has to do with the person who watches. If that takes three, it is somebody only you know.
- **Try it with a voice.** People remember somebody they have heard. Readers who chose the film with a voice over a silent one chose it for the voice, and what they missed in the silent one was a person. So at least one of the two treatments has somebody who speaks.
- **The voice belongs to somebody in the story.** The speech synthesizer was the real one from the image. If the subject has none, it is whoever would do exactly this job if it were done by hand, and has done it too often: the porter, the referee, the one who has to sign for it. One trait, kept up dry to the end: tired, proud, nosy, exact.
  An announcer who praises the product is not a voice.
- **Without a voice the pictures have to do its work.** Then one character is there from the first second to the last, and what the thing would say it says with what it has: a prompt, a label, a log line, a notification.
- **It speaks plainly.** Short sentences, no jokes about being a joke. "I do not know why."
- **It never says what only the seller wants to hear.** "It's all private." and "And I don't even need an account?" sound like a commercial in anybody's mouth, however true they are. Show it, or leave it to the end card.
- **Everything it says is on the screen** in the product's own type, word by word as it is said. Most people see the film without sound.
- **It shows, it doesn't list.** Each neighbour does its real job for one second, with the real library: the compiler prints the machines it can build for, the prover proves something, the ASCII art player plays the product's logo.

## 7. The script

Write it as the table in `plan.md`: bar by bar, what is seen, said and heard. The words come last and get shorter with every pass. The reference film has 23 short lines in the first 22 seconds and then one more word,
in the dark at the very end. Once the numbers start, nobody talks over them.

- First picture: something the viewer recognizes and the film is about, large and still, readable as a poster. No logo, no title card, no fade in.
- First line within two seconds, spoken or written. It says whose film this is and what is odd about it.
- Three to five beats of the world, one a bar, each with its own proof. Then a pile-up: all of them at once.
- The reason, in near silence. "All of this, to grab one frame of a video."
- The turn, one or two words. Silence. The drop.
- After the drop: what it is now, in the largest type there is. Then the results, each shown by something that happens at real speed, not by a chart. A result is something somebody wants, not a capability: not "keeps the original", but the one photo that still opens.
- **A number nobody can place is not a result.** It needs its old value beside it, or something of the same size that everybody knows. Otherwise it stays out, however large it is. An exact number in large type also says "remember this": if nothing comes of it later, show none.
- With three results or more: all of them once more, still for two seconds, so that a screenshot of it is worth something.
- Name, logo, address. If something was staged, one small line says what is made up and what really ran. People believe the rest because of it.
- Then the last look at whoever was left behind. The endings people quote bring back something small from the beginning, and now it means something else.

**After the drop the story goes on.** In six treatments, nearly every reader named the same kind of place as the one where they were bored or lost: the point had landed, and the film showed one more thing it can do. A second example with a new problem in it, a row of other features, a huge file because huge files work too.
So whatever comes after the drop happens to somebody or something the film has already shown, and nothing in it has to be learned first. One result that does that beats three that don't.
And it ends once. When the point has landed: name, last look, out. Three charming endings in a row are weaker than the first of them alone.

**After every cut it is clear whose hand it is, and which screen.** Whoever acts right after a cut is taken for the person we saw last, and a page that looks like the one before is taken for the same page. All four readers of one film got lost at a thumb that typed one word, because it belonged to somebody else.
Show the new person before what they do, or give everybody a colour, a side or a place that is only theirs.

**The old state has to be lived in before it can be beaten.** "It used to miss these" and "one word in five" are release notes. Whoever never had the old version doesn't care, and both films about the same feature lost their readers at exactly that line. Make the old state the world of the first third, as the trouble somebody is in.
Then the difference needs no sentence, and people who have never heard of the thing get it too. A race of old against new works for the same reason: the old one is there, on the screen, losing.

How much fits: about three spoken words a second, so four or five in a bar, and a hole behind them.

**Then take things away and read it again.**
- *Without the sound column.* That is how most people see it. What is said is still there, as text. Is there still somebody, a problem and a joke?
- *Without any words, spoken or on the screen.* What is left to look at? Something has to fall, fill, open, race or arrive that is worth watching by itself. If nothing is left, it is a slide show with good timing: go back and give it a world.

Never say more than is true: who measured, on what, which platform. "next" as long as there is no version, the version number once there is one. Don't make the old version look like a mistake, and don't make fun of anybody else's work.

**The title.** Two to five words that make somebody press play. It comes out of the film, not out of the feature: a line, an object, the question it answers. Never the version, the result or the name of the product alone.
The reference film, about what is inside a Docker image, is called "What's in the box?". The title stands over the player wherever the film is published and in the file name, not in the picture: the first frame has something better to do.

When the table is finished, one fresh reader gets it (`briefs.md`, "The script reader"). Change what they didn't understand and where they were bored, even if you like it. If that is the very thing both readers of the choice had loved, make it shorter, keep it, and ask again with the draft. A new reader is only needed when the story itself changed: another performer, another turn, another end. Cuts and clearer labels are not that.
If they retell "a video that shows how much smaller it got", there are numbers and no film. Back to 3.

## 8. Revisions and series

The next film about the same product needs a new performer, a new joke and a new way to show size. Keep the clock, the tool that cuts the scenes, the colours and the end card. Look at what the earlier films did before you start, and don't repeat it.
