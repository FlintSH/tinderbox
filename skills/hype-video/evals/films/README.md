# Does a change to the skill make better films?

The other folders in `evals/` judge the plan. This one judges the making. Two parts:

**The same film, timed.** `bench.py` runs the sample film of both workshops through the same steps on the same machine: stills after an edit, check, draft, 1080p, 4K.

```sh
python3 bench.py <remotion project> <bloodshot project> bench.json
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
