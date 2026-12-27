# Does a change to the skill make better films?

The other folders in `evals/` judge the plan. This one judges the making. Three parts:

**The same film, timed.** `bench.py` runs the sample film of both workshops through the same steps on the same machine: stills after an edit, check, draft, 1080p, 4K.

```sh
python3 bench.py <remotion project> <bloodshot project> bench.json
```

**The same faults, planted.** `faults.py` puts five faults into the sample film of both workshops and says which check reports them before anything is rendered.

```sh
python3 faults.py <remotion project> <bloodshot project>
```

**The same plan, built twice.** `run.py` gives three finished plans to fresh agents, once with the skill as it was and once as it is, and compares the films: done or not, minutes, dollars, render time, whether each hit is on its frame in the finished file, whether every word can be read, faults, and which film blind judges would publish.

```sh
cp -r ~/.agents/skills/hype-video /somewhere/skill-before       # before you change the skill
OLD=/somewhere/skill-before python3 run.py build /somewhere/work # 6 agents, two at a time
python3 run.py measure /somewhere/work
python3 run.py judge /somewhere/work                             # 12 comparisons and 6 readers
python3 run.py report /somewhere/work
```

| Case | What it asks of the workshop |
| --- | --- |
| `backlog` | 1,200 blocks that fall with weight, and a large number |
| `page` | A real picture, a camera that flies into it, a value that changes |
| `window` | A performer, light, and words on the screen. No numbers |

The agents get no user settings, notes, skills or servers, and both arms start from a workshop that already runs. Nobody hears anything: the sound is not part of it.

**How to read it.** Three films an arm show a large difference and nothing smaller, and one agent more or less lucky moves everything. "Better" needs most of the votes and no loss in hits, words or faults. The judges see frames, not motion. Look at the films yourself.

## What came out in December 2026

16 cores, no graphics card, other work on the machine. Old is the skill with Remotion, new the skill with Bloodshot.

| | Old | New |
| --- | --- | --- |
| Planted faults the check reports | 0 of 5 | 4 of 5 (not: one line on top of another) |
| Films finished, hits on their frame, words readable | 6 of 6, 32 of 32, 32 of 32 | the same |
| Blind votes, "which would you publish" | 9 of 24 | 15 of 24 |
| Pairs of films won | 2 of 6 | 4 of 6 |
| An agent's time and cost for a film, mean | 5.5 min, $1.73 | 7.6 min, $2.44 |
| Check, sample film | 2.9 s | 2.1 s, and it looks at every frame |
| 12 stills after an edit | 3.0 s, half size | 6.3 s, full size with motion blur |
| Draft of the sample film | 23 s, half size | 30 s, full size |
| Render of the sample film, 1080p and 4K | 51 s, 187 s | 145 s, 637 s |

The votes don't show better films: the first round went 11 to 1 for the new skill, the second 8 to 4 for the old one, and most reasons were choices of the agent, not of the renderer. Between the rounds the new workshop got small fixes, and in the first round both arms could read the notes of the machine's owner. What is shown: Bloodshot films come out complete and on the frame, faults are reported before the render, and it costs time.
