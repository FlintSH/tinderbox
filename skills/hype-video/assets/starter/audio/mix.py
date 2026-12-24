#!/usr/bin/env python3
"""mix.py [A|B] [--out NAME]   puts score, effects and voices together: out/mix.wav, and out/mix.score.wav, .effects.wav and .voice.wav, which add up to it.

Cues come from src/cues, lines from src/data/lines.json (audio/lines.py), the score from score/stems (score/score.py), all levels
from config.json. Everything is placed on the sample, by the same clock as the picture. out/mix.events.json lists what went where,
check.py measures the result. Nothing in here has to change for a new film: change config.json.

An effect gets its level from the music around it, not from a fixed number. The same tick is quiet in a quiet scene and still there
over the drop.
"""
import argparse
import glob
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

from common import HERE, N, OUT, ROOT, SPF, SR, db, film, g, hp, kw, load, lp, lufs, np, os, pan, peak4, small_room, write24, zp
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import lfilter, oaconvolve

import sounds


def lk(p):
    return -0.691 + 10 * np.log10(p + 1e-15)


def power(x, ms, hop):
    """K weighted power in windows of `ms`, one every `hop` samples."""
    c = np.cumsum(np.r_[0, (kw(x) ** 2).sum(1)])
    n = int(SR / 1000 * ms)
    i = np.arange(0, max(1, len(x) - n + 1), hop)
    return (c[np.minimum(i + n, len(x))] - c[i]) / n


def loudest(x):
    """How loud the loudest 50 ms are."""
    return float(lk(power(np.vstack([x, np.zeros((2400, 2))]), 50, 240).max()))


def config():
    """config.json with every place as a film frame, and with what the scenes say themselves: no music where "music" is "none", and `before_drop`
    frames of nothing at all in front of a "drop". What names a scene, a cue or a line the film doesn't have is left out and listed in `lost`."""
    cfg = json.load(open(f"{HERE}/config.json"))
    lost = cfg["lost"] = []

    def frames(places, where):
        try:
            return [film.place(p) for p in places]
        except ValueError:
            lost.append(f"{where} {' to '.join(map(str, places))}")

    drops = [(sid, a) for sid, a, _ in film.SCENES if film.MUSIC[sid] == "drop" and a > 0]
    own = {
        "silences": [(a - cfg["before_drop"], a, f"in the last {cfg['before_drop']} frames before {sid}") for sid, a in drops if cfg["before_drop"]],
        "no_music": [(a, b, f"in {sid}") for sid, a, b in film.SCENES if film.MUSIC[sid] == "none"],
    }
    for key, first in own.items():
        cfg[key] = first + [(*at, f"from {where[0]} to {where[1]}") for where in cfg[key] if (at := frames(where, key))]
    cfg["rides"] = [{**r, "from": at[0], "to": at[1]} for r in cfg["rides"] if (at := frames((r["from"], r["to"]), "rides"))]
    have = {f"{c['scene']}@{c['f']:g}" for c in film.cues()[0]}
    lost += [f"at {k}" for k in cfg["at"] if k not in have]
    spoken = {l["id"] for l in json.load(open(f"{ROOT}/src/data/lines.json"))}
    lost += [f"{key} {i}" for key in ("place", "line_db", "leave_alone") for i in cfg[key] if i not in spoken]
    return cfg


def spans(where):
    return [(int(a * SPF), int(b * SPF)) for a, b, _ in where]


def window(where, fade_in=48, fade_out=240, early=160):
    """0 inside the spans, so it is digital silence there. The fade out ends where a span starts, sound is back a moment before the frame after it."""
    m = np.ones(N)
    for a, b in where:
        k = min(fade_out, a)
        m[a - k : a] = np.minimum(m[a - k : a], np.linspace(1, 0, k))
        b = min(N, b - early if b < N else b)
        m[a:b] = 0
        m[b : b + fade_in] = np.minimum(m[b : b + fade_in], np.linspace(0, 1, len(m[b : b + fade_in])))
    return m[:, None]


def knee(x, a, top):
    """Rounds peaks: nothing changes below `a` dBFS, nothing gets over `top`."""
    a, top = g(a), g(top)
    m = np.abs(x).max(1)
    y = np.where(m > a, a + (top - a) * np.tanh((m - a) / (top - a)), m)
    return x * uniform_filter1d(minimum_filter1d(y / np.maximum(m, 1e-9), 25), 25)[:, None]


def tame(x, o):
    """Holds a harsh band back where it stands out, by at most `most` dB."""
    m = zp(zp(x, "high", o["hz"][0]), "low", o["hz"][1])
    hop = 480
    e = lambda q, n: uniform_filter1d((q**2).sum(1), n)[::hop]
    d = 10 * np.log10((e(m, 2400) + 1e-10) / (e(zp(zp(x, "high", 200), "low", 1600), 4800) + 1e-10)) - o["over"]
    y = uniform_filter1d(maximum_filter1d(np.clip(d * 0.7, 0, o["most"]) * (e(x, 2400) > g(-38) ** 2), 3), 5)
    y = np.interp(np.arange(len(x)), np.arange(len(y)) * hop, y)
    return x - m * (1 - g(-y))[:, None]


# ---------- effects ----------


def effects(cfg, score, log):
    cues, log["cue_faults"] = film.cues()
    near = power(score, 50, SPF)
    low = zp(score.mean(1), "low", 150)
    r = np.sqrt(np.maximum(uniform_filter1d(low**2, 960), 0))
    f = np.arange(film.DURATION) * SPF
    now, before = r[np.minimum(f + 960, N - 1)], r[np.maximum(f - 1200, 0)]
    strikes = (now > 0.12) & (now > 1.8 * before)  # the music hits low on this very frame
    quiet = [a for a, _, _ in cfg["silences"]]

    def around(at):
        """How loud the music is there, seen from half a second. A silence that follows is not part of it."""
        stop = min([q for q in quiet if q > at] + [film.DURATION])
        wide = near[max(0, int(at) - 30) : max(1, int(min(stop, at + 30)))]
        close = near[max(0, int(at) - 6) : max(1, int(min(stop, at + 10)))]
        wide, close = wide[wide > 1e-9], close[close > 1e-9]
        if len(wide) < 9 or not len(close):
            return cfg["floor_lk"]
        return max(cfg["floor_lk"], min(lk(np.percentile(wide, 75)), lk(np.percentile(close, 80)) + 8))

    todo, events = [], []
    for c in cues:
        own = cfg["at"].get(f"{c['scene']}@{c['f']:g}", {})
        c = {**c, **{k: v for k, v in own.items() if k != "db"}}
        e = {k: c[k] for k in ("scene", "f", "film", "s", "note") if k in c}
        if c["s"] not in sounds.MAKE:
            e["asked_for"], c["s"] = c["s"], sounds.closest(c)
            e["s"] = c["s"]
        events.append(e)
        if c.get("mute"):
            e["muted"] = True
            continue
        c["v"] = c.get("v", 0.6)
        if c["s"] in sounds.LASTING:
            c["len"] = max(4, c.get("to", c["f"] + 30) - c["f"]) / film.FPS
        # Small sounds that come many at a time get quieter the more of them there are.
        lots = sum(q["s"] == c["s"] and abs(q["film"] - c["film"]) <= film.FPS / 4 for q in cues) if c["s"] in cfg["crowd"]["names"] else 1
        todo.append((c, e, own.get("db", 0) - 10 * np.log10(max(1, lots)) * cfg["crowd"]["times"]))
    with ThreadPoolExecutor(4) as pool:
        # `f` stays out of it, so that a scene that moves does not cost new sounds
        made = list(pool.map(lambda t: sounds.make({k: v for k, v in t[0].items() if k not in ("f", "to", "duck", "free")}, f"{t[0]['scene']} {t[0]['f']:g} {t[0]['s']}"), todo))

    fx, free, duck = np.zeros((N, 2)), np.zeros((N, 2)), np.zeros(N)
    for (c, e, more), (x, onset) in zip(todo, made):
        k, v = c["s"], c["v"]
        music = around(c["film"])
        want = music + cfg["level"][k] - cfg["range"].get(k, cfg["v_range"]) * (1 - v) + more
        if k in cfg["with_score_hit_db"] and strikes[min(int(c["film"]), film.DURATION - 1)]:
            want += cfg["with_score_hit_db"][k]
            e["with_score_hit"] = True
        at = int(round(c["film"] * SPF)) - onset
        if k in ("crop", "knock", "hit", "land", "shutter", "fall", "stamp") and at >= 0:
            # Turn it over if its low end would work against the drum under it.
            m = min(len(x), 4800, N - at)
            a, b = zp(np.pad(x[:m].mean(1), (0, 4800)), "low", 150)[:m], low[at : at + m]
            if (a * b).sum() < -0.15 * np.sqrt((a * a).sum() * (b * b).sum()):
                x = -x
        x = pan(x, 0.8 * c.get("pan", 0))
        x = x * g(want - loudest(x))
        top = g(cfg["peak_cap_db"])
        if np.abs(x).max() > 0.6 * top:
            x = top * np.tanh(x / top)
        a, b = max(0, -at), min(len(x), N - at)
        (free if c.get("free") else fx)[at + a : at + b] += x[a:b]
        e.update(sample=at + onset, level_lk=round(want, 1), music_lk=round(float(music), 1), ms=round((len(x) - onset) / SR * 1000))
        if "duck" in c or k in cfg["duck"]:
            d, hold, back = c.get("duck") or cfg["duck"][k]
            w = d * (1 if "duck" in c else v) * np.r_[np.linspace(0, 1, 144), np.ones(hold * 48), 0.5 + 0.5 * np.cos(np.pi * np.linspace(0, 1, back * 48))]
            s = max(0, at + onset - 144)
            w = w[: N - s]
            duck[s : s + len(w)] = np.maximum(duck[s : s + len(w)], w)
    log["events"] = events
    log["stand_ins"] = sorted(sounds.stand_ins_used)
    return fx, free, duck


# ---------- voices ----------


def peaking(x, hz, d, q):
    a, w = 10 ** (d / 40), 2 * np.pi * hz / SR
    s = np.sin(w) / 2 / q
    return lfilter(np.array([1 + s * a, -2 * np.cos(w), 1 - s * a]) / (1 + s / a), np.array([1, -2 * np.cos(w) / (1 + s / a), (1 - s / a) / (1 + s / a)]), x, axis=0)


def voices(cfg, up, log):
    """Every line on its frame. `up` is what the master is going to add, so voice_lufs is the loudness in the finished film."""
    out, room, log["lines"] = np.zeros((N, 2)), small_room(cfg["room_ms"]), []
    for l in json.load(open(f"{ROOT}/src/data/lines.json")):
        i, a = l["id"], int(round(l["at"] * SPF))
        x = load(f"{OUT}/voice/{i}.wav")
        want = cfg["voice_lufs"] - up + cfg["line_db"].get(i, 0)
        if i in cfg["leave_alone"]:
            y = x * g(want - lufs(x))
        else:
            b = cfg["body"]
            m = peaking(hp(x.mean(1, keepdims=True), 75)[:, 0], b["hz"], b["db"], b["q"])
            e = np.sqrt(uniform_filter1d(m**2, 1440))
            m = m * np.maximum(e / np.sqrt((m**2).mean()), 0.3) ** -0.22  # a light hand on the fader, loud syllables a little down
            m = m * g(want - lufs(np.stack([m, m], 1)))
            y = pan(np.stack([m, m], 1), cfg["place"].get(i, 0))
            wet = np.stack([oaconvolve(m * g(cfg["room_db"]), room[:, c]) for c in (0, 1)], 1)
            wet[: len(y)] += y
            y = wet
        y = y[: N - a]
        out[a : a + len(y)] += y
        log["lines"].append({"id": i, "at": l["at"], "sample": a, "end": a + len(x), "placeholder": l["file"] == "placeholder", "overlap": l.get("overlap", False)})
    return out


def make_way(x, v, o):
    """Takes 300 Hz to 5 kHz of x down where the voice needs it, and all of it a third as much. Looks 30 ms ahead and comes back in 160."""
    m = zp(zp(x, "high", 300, 1), "low", 5000, 1)
    w = zp(zp(v, "high", 300, 1), "low", 5000, 1)
    hop = 480
    e = lambda q: uniform_filter1d((q**2).sum(1), 2400)[::hop]
    a, b = e(w), e(m)
    if a.max() < 1e-9:
        return x
    d = np.where(a > a.max() * 1e-4, np.clip(o["goal"] - 10 * np.log10((a + 1e-12) / (b + 1e-12)), 0, o["most"]), 0)
    d = maximum_filter1d(d, 7)
    back = np.exp(-10 / 160)
    for i in range(1, len(d)):
        d[i] = max(d[i], d[i - 1] * back)
    y = np.interp(np.arange(N), np.arange(len(d)) * hop, uniform_filter1d(d, 5))[:, None]
    return (x - m * (1 - g(-y))) * g(-y / 3)


# ---------- master ----------


def limiter(top, gain, ceiling):
    p = top * gain
    fast = uniform_filter1d(minimum_filter1d(np.minimum(1, ceiling * g(1.5) / np.maximum(p, 1e-9)), 49), 49)
    need = -db(minimum_filter1d(np.minimum(1, ceiling / np.maximum(p * fast, 1e-9)), 291))
    h = maximum_filter1d(need, 16)[::16].copy()
    back = np.exp(-16 / (0.06 * SR))
    for i in range(1, len(h)):
        h[i] = max(h[i], h[i - 1] * back)
    slow = np.maximum(np.interp(np.arange(len(need)), np.arange(len(h)) * 16, h), need)
    return fast * uniform_filter1d(g(-slow), 145)


def after_aac(x):
    """True peak around every sample after a trip through the encoder the film uses. It adds a decibel now and then."""
    p = f"{OUT}/aac-{os.getpid()}"
    write24(f"{p}.wav", x)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{p}.wav", "-c:a", "aac", "-b:a", "320k", f"{p}.m4a"], check=True)
    y = load(f"{p}.m4a")[:N]
    os.remove(f"{p}.wav")
    os.remove(f"{p}.m4a")
    return peak4(np.pad(y, ((0, N - len(y)), (0, 0))))


def master(parts, cfg, log):
    """Brings the sum to the target loudness and keeps it under the ceiling. Every part gets the same curve, so they still add up."""
    ceiling, aac = g(cfg["ceiling_dbtp"]), g(cfg["aac_ceiling_dbtp"])
    mix = sum(parts.values())
    with ThreadPoolExecutor(4) as pool:
        top = np.maximum.reduce(list(pool.map(peak4, [mix, *(p * g(-1) for p in parts.values())])))
    gain = g(cfg["target_lufs"] - lufs(mix))
    for _ in range(6):
        w = gain * limiter(top, gain, ceiling)
        off = cfg["target_lufs"] - lufs(mix * w[:, None])
        if abs(off) < 0.03:
            break
        gain *= g(off)
    w = w * min(1, ceiling / peak4(mix * w[:, None]).max())
    for _ in range(6):  # only the spots where the encoder overshoots go down
        y = after_aac(mix * w[:, None])
        if y.max() <= aac:
            break
        w = w * uniform_filter1d(minimum_filter1d(np.minimum(1, aac * g(-0.1) / np.maximum(y, 1e-9)), 577), 289)
    else:
        raise SystemExit("the encoded sound still peaks too high")
    held = -db(w / gain)
    log["master"] = {"gain_db": round(float(db(gain)), 1), "limiter_most_db": round(float(held.max()), 1), "limiter_over_3_db_percent": round(float((held > 3).mean() * 100), 1), "aac_peak_dbtp": round(float(db(y.max())), 2)}
    return {k: v * w[:, None] for k, v in parts.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score", nargs="?", help="which score, by default the `pick` of config.json")
    ap.add_argument("--out", default="mix", help="name of the files in out/")
    o = ap.parse_args()
    cfg = config()
    which = o.score or cfg["pick"]
    os.makedirs(OUT, exist_ok=True)
    log = {"score": which, "lost": cfg["lost"]}

    stems = sorted(glob.glob(f"{HERE}/score/stems/{which}-*.npy"))
    if not stems:
        raise SystemExit(f"no score called {which}: python3 audio/score/score.py {which}")
    log["sketch"] = json.load(open(f"{HERE}/score/stems/{which}.json"))["sketch"]
    score = np.zeros((N, 2))
    for p in stems:
        x = np.load(p)[:N]
        score[: len(x)] += x
    score = knee(tame(score * g(cfg["score_db"]), cfg["tame"]), *cfg["score_knee"])
    for r in cfg["rides"]:
        if which in r.get("for", which):
            a, b, ramp = r["from"], r["to"], r.get("ramp", 0.3)
            score *= g(r["db"] * np.interp(np.arange(N) / SPF, [a - ramp, a, b - ramp, b], [0, 1, 1, 0]))[:, None]

    fx, free, duck = effects(cfg, score, log)
    score *= g(-duck)[:, None]

    def clean(x):
        """The low end sits in the middle, and nothing below hearing eats up level."""
        s = (x[:, 0] - x[:, 1]) / 2
        s = zp(s, "low", cfg["mono_below"])
        return zp(x - np.stack([s, -s], 1), "high", 18, 1)

    fx, free, score = clean(fx), clean(free), clean(score)
    shut, no_music = window(spans(cfg["silences"])), window(spans(cfg["no_music"]))
    up = 0.8
    for turn in range(2):  # twice, because the voice has to know what the master adds
        v = voices(cfg, up, log)
        parts = {
            "score": make_way(score, v, cfg["under_voice"]["score"]) * no_music * shut,
            "effects": (make_way(fx, v, cfg["under_voice"]["effects"]) + free) * shut,
            "voice": v * shut,
        }
        if turn == 0:
            up = cfg["target_lufs"] - lufs(sum(parts.values())) + 0.4
    parts = master(parts, cfg, log)
    mix = sum(parts.values())
    log["lufs"] = round(lufs(mix), 2)
    write24(f"{OUT}/{o.out}.wav", mix)
    for k, x in parts.items():
        write24(f"{OUT}/{o.out}.{k}.wav", x)
    json.dump(log, open(f"{OUT}/{o.out}.events.json", "w"), indent=1)
    print(f"{OUT}/{o.out}.wav: score {which}{' (a sketch)' if log['sketch'] else ''}, {len(log['events'])} cues, {len(log['lines'])} lines, {log['lufs']} LUFS, master {json.dumps(log['master'])}")


if __name__ == "__main__":
    main()
