#!/usr/bin/env python3
"""qa.py <film.mp4> [outdir]   checks a film from the outside: only the file, the clock and the cues. Exit code 1 if something is wrong.

Writes to outdir (out/qa): report.txt, bars-N.png (one bar a row), cuts/<frame>-<scene>.png (every scene change, frame by frame),
hits-N.png (one big cue a row: the frame before, the frame, 4 and 10 after), phone-N.png (two frames a scene, 360 px wide).
Look at all of them. The numbers find what is broken, only looking finds what is ugly.
viewers/N.png are for people who don't know the film: four frames a bar with nothing but the time, no names of scenes that give something away.

It works for a draft just as well: qa.py out/draft.mp4 out/qa-draft

The film is decoded once, small, into memory. Everything reads from there side by side, a minute of 4K takes about 20 seconds.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

import film

SW = 480
SH = round(SW * film.FILM["height"] / film.FILM["width"] / 2) * 2
#: a picture on a sheet, and how many in a row
CELL, COLS = (480, 4) if SH <= SW else (240, 8)
#: cues with an attack that can be found again in the finished file, and big enough to be looked at
HITS = ("shutter", "land", "hit", "crop", "knock", "snap", "lock", "stamp", "switch")


def sheet(job):
    path, raw, n, frames, cols, width, tags = job
    got = np.memmap(raw, np.uint8, "r", shape=(n, SH, SW, 3))
    hh = width * SH // SW
    rows = -(-len(frames) // cols)
    im = Image.new("RGB", (cols * (width + 6) + 6, rows * (hh + 22) + 6), (60, 60, 60))
    d = ImageDraw.Draw(im)
    for i, f in enumerate(frames):
        x, y = 6 + (i % cols) * (width + 6), 6 + (i // cols) * (hh + 22)
        t = Image.fromarray(got[f])
        im.paste(t if width == SW else t.resize((width, hh), Image.LANCZOS), (x, y))
        d.text((x + 2, y + hh + 4), tags[i], fill=(230, 230, 230))
    im.save(path, compress_level=1)


def stats(job):
    """Mean, spread and change of a run of frames, from every second pixel."""
    raw, n, a, b = job
    got = np.memmap(raw, np.uint8, "r", shape=(n, SH, SW, 3))
    k = np.array([0.2126, 0.7152, 0.0722], np.float32)
    last = None if a == 0 else got[a - 1, ::2, ::2] @ k
    out = []
    for f in range(a, b):
        y = got[f, ::2, ::2] @ k
        out.append((y.mean(), y.std(), 0 if last is None else np.abs(y - last).mean()))
        last = y
    return out


def flashes(mean, least=25.5):
    """The brightness of the whole picture reduced to its turns. Two opposite turns of a tenth of full range or more are one flash."""
    turns, lo, hi, way = [], mean[0], mean[0], 0
    for f, m in enumerate(mean):
        hi = max(hi, m) if way >= 0 else hi
        lo = min(lo, m) if way <= 0 else lo
        if way >= 0 and hi - m >= least:
            turns.append((f, -1))
            way, lo, hi = -1, m, m
        elif way <= 0 and m - lo >= least:
            turns.append((f, 1))
            way, lo, hi = 1, m, m
    counts = [(sum(f <= g < f + film.FPS for g, _ in turns) // 2, f) for f, _ in turns] or [(0, 0)]
    worst, where = max(counts, key=lambda c: c[0])
    return turns, worst, where


def runs(mask):
    out, start = [], None
    for i, m in enumerate([*mask, False]):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((start, i - 1))
            start = None
    return out


def main():
    began = time.time()
    path = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else f"{film.ROOT}/out/qa")
    for d in ("cuts", "viewers"):
        shutil.rmtree(f"{out}/{d}", ignore_errors=True)
        os.makedirs(f"{out}/{d}")
    lines, wrong = [], []

    def say(*a, bad=False):
        s = " ".join(str(x) for x in a)
        lines.append(("! " if bad else "") + s)
        print(lines[-1], flush=True)
        if bad:
            wrong.append(s)

    need = film.DURATION * SW * SH * 3 * 1.05
    room = "/dev/shm" if os.path.isdir("/dev/shm") and shutil.disk_usage("/dev/shm").free > need else None
    raw = tempfile.NamedTemporaryFile(dir=room, prefix="qa-", suffix=".rgb", delete=False).name
    ff = ["ffmpeg", "-hide_banner", "-nostats"]
    pool = ThreadPoolExecutor(4)
    decode = pool.submit(subprocess.run, [*ff, "-v", "error", "-xerror", "-y", "-i", path, "-map", "0:v", "-vf", f"scale={SW}:{SH}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", raw], capture_output=True, text=True)
    probe = pool.submit(subprocess.check_output, ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_packets", "-of", "json", path])
    sound = pool.submit(subprocess.run, [*ff, "-v", "error", "-i", path, "-map", "0:a?", "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True)
    level = pool.submit(subprocess.run, [*ff, "-i", path, "-map", "0:a?", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    try:
        # ---------- the file ----------
        p = json.loads(probe.result())
        v = next(s for s in p["streams"] if s["codec_type"] == "video")
        a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
        N = int(v["nb_read_packets"])
        say(f"file      {path}  {int(p['format']['size']) / 1e6:.1f} MB  {float(p['format']['duration']):.3f} s  {int(p['format']['bit_rate']) / 1e6:.1f} Mbps")
        say(f"video     {v['codec_name']} {v['profile']} level {v['level']}  {v['width']}x{v['height']}  {v['r_frame_rate']}  {v['pix_fmt']}  {v.get('color_space')}/{v.get('color_transfer')}/{v.get('color_primaries')}  {N} frames", bad=N != film.DURATION or v["pix_fmt"] != "yuv420p")
        if N != film.DURATION:
            say(f"length    film.json has {film.DURATION} frames, the file {N}", bad=True)
        say("audio     " + (f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch {int(a.get('bit_rate', 0)) // 1000} kbps, {float(a['duration']):.3f} s" if a else "none"))
        fast = b"moov" in open(path, "rb").read(65536)
        say("faststart " + ("yes" if fast else "no, it only plays in a browser after it is loaded completely"), bad=not fast)
        err = decode.result().stderr.strip()
        got = os.path.getsize(raw) // (SW * SH * 3)
        say("decode    " + (err or "clean from start to end") + ("" if got == N else f", but {got} frames came out of {N}"), bad=bool(err) or got != N)
        N = min(N, got)

        # ---------- the sheets and what the frames say ----------
        cues, faults = film.cues()
        for f in faults:
            say("cues      " + f, bad=True)
        jobs = []

        def add(to, frames, cols=COLS, width=CELL, tag=str):
            frames = [int(f) for f in frames if 0 <= f < N]
            if frames:
                jobs.append((to, raw, got, frames, cols, width, [tag(f) for f in frames]))

        def pages(to, frames, tag=str, cols=COLS, width=CELL):
            """Sheets stay under 2000 px, or whoever looks at them gets them scaled down. What doesn't fit goes on the next one."""
            page = cols * max(1, 1980 // (width * SH // SW + 22))
            for k in range(0, len(frames), page):
                add(to.format(k // page + 1), frames[k : k + page], cols, width, tag)

        for old in os.listdir(out):
            if re.fullmatch(r"(bars|hits|phone)-\d+\.png", old):
                os.remove(f"{out}/{old}")
        beats = range(0, N, film.BEAT)
        pages(out + "/bars-{}.png", beats, lambda f: f"{f}  bar {f // film.BAR + 1}  {film.scene_of(f)}")
        pages(out + "/viewers/{}.png", [f + film.BEAT // 2 for f in beats], lambda f: f"{f / film.FPS:.1f} s")
        for sid, start, _ in film.SCENES[1:]:
            add(f"{out}/cuts/{start:05d}-{sid}.png", range(start - 6, start + 18), 6, 320 if SH <= SW else 200)
        pages(out + "/hits-{}.png", [int(c["film"]) + o for c in cues if c["s"] in HITS and c.get("v", 1) >= 0.5 for o in (-1, 0, 4, 10)])
        pages(out + "/phone-{}.png", [a + (b - a) * q for _, a, b in film.SCENES for q in (0.45, 0.85)], lambda f: f"{f} {film.scene_of(f)}", 4, 360)
        with ProcessPoolExecutor(3) as work:
            cut = [N * i // 6 for i in range(7)]
            st = [work.submit(stats, (raw, got, cut[i], cut[i + 1])) for i in range(6)]
            done = [work.submit(sheet, j) for j in jobs]
            mean, spread, step = np.array([r for s in st for r in s.result()]).T
            for d in done:
                d.result()

        say("\nempty     frames with almost nothing on them. Right in a deliberate dark, wrong anywhere else")
        for s, e in runs((spread < 4) & (mean < 25)):
            say(f"          {s} to {e} in {film.scene_of(s)}")
        say("still     pictures that don't move for more than a bar and a half")
        for s, e in runs(step < 0.02):
            if e - s > 1.5 * film.BAR:
                say(f"          {s} to {e} in {film.scene_of(s)}, {(e - s) / film.FPS:.1f} s")
        turns, worst, where = flashes(mean)
        say(f"flashes   {len(turns) // 2} in the film, at most {worst} within one second (from frame {where} in {film.scene_of(where)}). More than 3 can trigger seizures", bad=worst > 3)

        # ---------- does the sound sit on the picture ----------
        x = np.frombuffer(sound.result().stdout, np.float32) if a else np.zeros(0)
        if len(x):
            say(f"\nsound     {len(x) / 48000:.3f} s, picture {N / film.FPS:.3f} s", bad=abs(len(x) / 48000 - N / film.FPS) > 0.1)
            # How much the treble rises, millisecond by millisecond, in the encoded file. The low end would hide it.
            y = np.diff(x, prepend=0)
            e = np.sqrt(np.add.reduceat(y[: len(y) // 48 * 48] ** 2, np.arange(0, len(y) // 48 * 48, 48)) / 48) + 1e-6
            d = 20 * np.log10(e)
            off = []
            for c in cues:
                t = c["film"] / film.FPS * 1000
                i = int(t) - 40
                if c["s"] not in HITS or i < 12 or i + 90 > len(d):
                    continue
                rise = [d[j : j + 4].max() - np.median(d[j - 12 : j]) for j in range(i, i + 80)]
                k = int(np.argmax(rise))
                off.append((i + k + 2 - t, max(rise), c))
            good = np.array([o for o, r, _ in off if r > 6])
            if len(good):
                m = np.median(good)
                say(f"sync      {len(good)} of {len(off)} hits have a clear onset in the file, median {m:+.0f} ms from their frame, 90% within {np.percentile(np.abs(good - m), 90):.0f} ms of that", bad=abs(m) > 1000 / film.FPS)
                for o, r, c in off:
                    if r > 6 and abs(o - m) > 1000 / film.FPS:
                        say(f"          {c['film']:g} {c['scene']} {c['s']}: the strongest rise is {o:+.0f} ms away")
            log = level.result().stderr
            tail = log[log.rfind("Summary") :]
            m = {k: float(q[1]) for k in ("I", "LRA", "Peak") if (q := re.search(k + r":\s+(-?[\d.]+)", tail))}
            say(f"loudness  {m.get('I')} LUFS, range {m.get('LRA')} LU, true peak {m.get('Peak')} dBTP. Wanted: -14 and under -1", bad=abs(m.get("I", 0) + 14) > 1 or m.get("Peak", 0) > -1)
        for left in film.sample_left():
            say("not done  " + left)
    finally:
        os.unlink(raw)
    open(f"{out}/report.txt", "w").write("\n".join(lines) + "\n")
    print(f"\nsheets in {out}, {time.time() - began:.0f} s" + (f", {len(wrong)} WRONG" if wrong else ", nothing wrong"))
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
