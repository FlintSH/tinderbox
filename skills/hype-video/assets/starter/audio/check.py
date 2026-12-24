#!/usr/bin/env python3
"""check.py [NAME] [--final]   measures out/<NAME>.wav (mix) against the clock, the cues, the lines and config.json. Exit code 1 if something is wrong.

It finds what can be measured: too loud, too early, buried, cut off, sound where there should be none. Whether the sound is any good is a question
for listeners who don't know the film (references/sound.md of the skill).

--final also refuses what must not be published: sample data, placeholder voices, stand-in effects, a sketch of a score.
"""
import json
import sys
import wave
from concurrent.futures import ThreadPoolExecutor

from common import HERE, N, OUT, SPF, SR, db, film, hp, load, lufs, np, peak4, zp
from scipy.ndimage import median_filter
from scipy.signal import correlate

import mix as M
import sounds

args = [a for a in sys.argv[1:] if not a.startswith("--")]
name = args[0] if args else "mix"
cfg = M.config()
log = json.load(open(f"{OUT}/{name}.events.json"))
wrong, notes = [], []


def rule(ok, text):
    print(("ok    " if ok else "WRONG ") + text)
    if not ok:
        wrong.append(text)


with ThreadPoolExecutor(4) as pool:
    x, *stems = pool.map(load, [f"{OUT}/{name}.wav", *(f"{OUT}/{name}.{k}.wav" for k in ("score", "effects", "voice"))])
    score, effects, voice = stems

    with wave.open(f"{OUT}/{name}.wav") as w:
        rule((w.getframerate(), w.getsampwidth(), w.getnchannels(), w.getnframes()) == (SR, 3, 2, N), f"48 kHz, 24 bit, stereo, {N / SR:.3f} s, as long as the picture")
    loud, top, encoded = pool.submit(lufs, x), pool.submit(peak4, x), pool.submit(M.after_aac, x)
    rule(abs(loud.result() - cfg["target_lufs"]) < 0.3, f"loudness {loud.result():.1f} LUFS, wanted {cfg['target_lufs']}")
    rule(db(top.result().max()) < -1, f"true peak {db(top.result().max()):.2f} dBTP")
    rule(db(encoded.result().max()) <= -0.95, f"true peak after AAC {db(encoded.result().max()):.2f} dBTP, wanted under -1")
rule(np.abs(sum(stems) - x).max() < 1e-5, "score, effects and voice add up to the mix")

for (a, b), (_, _, where) in zip(M.spans(cfg["silences"]), cfg["silences"]):
    rule(not np.abs(x[a : b - 480]).any(), f"digital silence {where}")
for (a, b), (_, _, where) in zip(M.spans(cfg["no_music"]), cfg["no_music"]):
    rule(not np.abs(score[a : b - 480]).any(), f"no music {where}")

# ---------- are the effects where the picture is ----------
mono = effects.mean(1)
found, late, buried = 0, [], []
cues, events = film.cues()[0], [e for e in log["events"] if "sample" in e]
same = [(c["scene"], c["f"], c["s"]) for c in cues] == [(e["scene"], e["f"], e.get("asked_for", e["s"])) for e in log["events"]]
rule(same, f"the {len(cues)} cues of the picture are the ones in the mix" + ("" if same else ": build it again"))
for c, e in zip(cues, log["events"]):
    if "sample" not in e or not same:
        continue
    c = {**c, **{k: v for k, v in cfg["at"].get(f"{c['scene']}@{c['f']:g}", {}).items() if k != "db"}, "s": e["s"], "v": c.get("v", 0.6)}
    if e["s"] in sounds.LASTING:
        c["len"] = max(4, c.get("to", c["f"] + 30) - c["f"]) / film.FPS
    y, onset = sounds.make({k: v for k, v in c.items() if k not in ("f", "to", "duck", "free")}, f"{c['scene']} {c['f']:g} {c['s']}")
    y = hp(y.mean(1, keepdims=True), 300)[:4800, 0]
    a = e["sample"] - onset - 480
    piece = mono[max(0, a) : a + len(y) + 960]
    if a < 0:
        piece = np.r_[np.zeros(-a), piece]
    piece = hp(piece[:, None], 300)[:, 0]
    if len(piece) <= len(y) or not np.abs(piece).any():
        buried.append(e)
        continue
    r = np.abs(correlate(piece, y, "valid")) / (np.sqrt(np.convolve(piece**2, np.ones(len(y)), "valid") * (y**2).sum()) + 1e-12)
    k = int(np.argmax(r))
    if r[k] < 0.35:
        buried.append(e)
    elif abs(k - 480) > 48:
        late.append(f"{e['scene']}@{e['f']:g} {e['s']} {(k - 480) / 48:+.1f} ms")
    else:
        found += 1
rule(not late, f"{found} of {len(events)} effects found within 1 ms of their frame" + (": " + ", ".join(late) if late else ""))
if buried:
    notes.append(f"{len(buried)} of the effects can't be measured alone because others lie over them: " + ", ".join(f"{e['scene']}@{e['f']:g} {e['s']}" for e in buried[:8]))
if log["cue_faults"]:
    rule(False, "cues: " + "; ".join(log["cue_faults"]))
odd = sorted({e["asked_for"] for e in log["events"] if "asked_for" in e})
if odd:
    notes.append(f"names without a sound of their own, played by the closest one: {', '.join(odd)}")

# ---------- the voices ----------
speech = lambda q: zp(zp(q, "high", 300, 1), "low", 5000, 1)
v, rest = speech(voice), speech(score + effects)
for l in log["lines"]:
    a, b = l["sample"], min(N, l["end"])
    s = np.abs(voice[max(0, a - 480) : a + 2400]).max(1)
    begin = (np.argmax(s > max(s.max() * 0.02, 1e-4)) - min(480, a)) / 48
    hop = 960
    p, q = ((z[a : a + (b - a) // hop * hop] ** 2).sum(1).reshape(-1, hop).mean(1) for z in (v, rest))
    on = p > p.max() * 0.01
    over = float(np.median(10 * np.log10((p[on] + 1e-12) / (q[on] + 1e-12))))
    into = next((o["id"] for o in log["lines"] if o is not l and o["sample"] <= a < o["end"]), None)
    if into and l["overlap"]:  # its beginning lies under the other voice, nobody can measure it
        rule(over > 5, f"{l['id']}: speaks into {into} on purpose, {min(over, 99):.0f} dB over music and effects where words are")
    elif into:
        rule(False, f"{l['id']}: starts while {into} is still speaking. Move it, or give it \"overlap\": true in voice/lines.json")
    else:
        rule(abs(begin) < 6 and over > 5, f"{l['id']}: starts {begin:+.1f} ms from its frame, {min(over, 99):.0f} dB over everything else where words are")

# ---------- things nobody wants to hear ----------
low = lambda q: zp(q[:, None], "low", 110)[:, 0]
mid, side = low(x.mean(1)), low((x[:, 0] - x[:, 1]) / 2)
rule((side**2).sum() < 0.01 * (mid**2).sum(), f"below 110 Hz the sides are {10 * np.log10((mid**2).sum() / ((side**2).sum() + 1e-15)):.0f} dB under the middle")
z = np.abs(hp(x.mean(1, keepdims=True), 13000, 4))[:, 0]
z = z[: len(z) // 24 * 24].reshape(-1, 24).max(1)
spikes = np.flatnonzero((z > 0.004) & (z > 12 * (median_filter(z, 81) + 1e-5)))
step = film.STEP * SPF
# From here to there a click is expected: around the start of an effect, all through one that lasts, all through a line, and on the steps of the music.
meant = [(e["sample"] - 480, e["sample"] + (e["ms"] * 48 + 960 if e["s"] in sounds.LASTING else 7680)) for e in events] + [(l["sample"] - 480, l["end"] + 960) for l in log["lines"]]
lone = []
for i in spikes * 24:
    grid = abs((i + step / 2) % step - step / 2)
    if grid > 480 and not any(a <= i <= b for a, b in meant) and (not lone or i - lone[-1] > 2400):
        lone.append(i)
if lone:
    notes.append("sharp clicks that belong to nothing, listen or look there: frames " + ", ".join(f"{i / SPF:.0f}" for i in lone[:12]))

print(f"\n{'scene':10s}{'music':>7s}{'LUFS':>7s}{'score':>8s}{'effects':>9s}{'voice':>7s}")
before = -99.0
for sid, a, b in film.SCENES:
    cells = [lufs(q[a * SPF : b * SPF], False) for q in (x, *stems)]
    print(f"{sid:10s}{film.MUSIC[sid] or '?':>7s}" + "".join((f"{c:{w}.1f}" if c > -70 else "-".rjust(w)) for c, w in zip(cells, (7, 8, 9, 7))))
    if film.MUSIC[sid] == "drop" and before > -70 and cells[1] - before < 5:
        notes.append(f"the music of {sid} is only {cells[1] - before:.1f} LU over what played before it. A drop needs 5 or more: take something out before it")
    if cells[1] > -70:
        before = cells[1]
print(f"master {json.dumps(log['master'])}")

left = [*film.sample_left()]
if log["lost"]:
    left.append(f"config.json names what this film doesn't have, and the mix leaves it out: {', '.join(log['lost'])}")
left += [f"{l['id']} is spoken by the placeholder" for l in log["lines"] if l["placeholder"]]
if log["stand_ins"]:
    left.append(f"effects without a recording: {', '.join(log['stand_ins'])} (audio/recordings/README.md)")
if log["sketch"]:
    left.append(f"score {log['score']} is a sketch")
if left:
    print("\nnot ready to publish:" if "--final" in sys.argv else "\nstill to do before it can be published:")
    for l in left:
        print("  -", l)
for n in notes:
    print("note:", n)
if wrong or (left and "--final" in sys.argv):
    print(f"\n{len(wrong)} wrong" + (f", {len(left)} not finished" if "--final" in sys.argv else ""))
    sys.exit(1)
print("\nnothing wrong")
