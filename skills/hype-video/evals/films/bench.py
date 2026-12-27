#!/usr/bin/env python3
"""bench.py <remotion project> <bloodshot project> <results.json> [step ...]   times the same film in both renderers.

Both projects are fresh copies of the skill's starters, which are the same 25.6 seconds film. Steps: look (12 stills after an edit),
check, draft, 1080, 4k (the whole film). Quick steps run three times, in turns, renders once. A step that is already in the results is
left out, so a stopped run carries on. Hold the machine lock around it and set RENDER_LOCK to another file, or it waits for itself.
Every run keeps the load of the machine before it: with other work on the machine the numbers mean nothing.
"""
import json, os, re, shutil, subprocess, sys, time

remotion, bloodshot, out, *want = sys.argv[1:]
remotion, bloodshot = os.path.abspath(remotion), os.path.abspath(bloodshot)
want = want or ["look", "check", "draft", "1080", "4k"]
res = json.load(open(out)) if os.path.exists(out) else {}
FRAMES = "0,40,100,210,300,400,530,700,860,1010,1150,1500"
RUNS = {
    "look": [("remotion", remotion, ["node", "scripts/look.mjs", "Main", FRAMES]), ("bloodshot", bloodshot, ["scripts/look.sh", FRAMES])],
    "check": [("remotion", remotion, ["npm", "run", "check"]), ("bloodshot", bloodshot, ["scripts/check.sh"])],
    "draft": [("remotion", remotion, ["scripts/draft.sh"]), ("bloodshot", bloodshot, ["scripts/draft.sh"])],
    "1080": [("remotion", remotion, ["scripts/render.sh", "1080"]), ("bloodshot", bloodshot, ["scripts/render.sh", "1080"])],
    "4k": [("remotion", remotion, ["scripts/render.sh", "4k"]), ("bloodshot", bloodshot, ["scripts/render.sh", "4k"])],
}
EDIT = {"remotion": ("src/scenes/Race.tsx", "First download"), "bloodshot": ("film/race.blood", "First download")}


def edit(name, root, n):
    """Changes the title of one scene, as somebody working on the film would, so nothing can come from a cache."""
    path, text = f"{root}/{EDIT[name][0]}", EDIT[name][1]
    s = open(path).read()
    assert text in s, path
    open(path, "w").write(re.sub(text + r"\d*", f"{text}{n or ''}", s))


for step in want:
    for i in range(1 if step in ("1080", "4k") else 3):
        for name, root, cmd in RUNS[step] if i % 2 == 0 else RUNS[step][::-1]:
            runs = res.setdefault(step, {}).setdefault(name, [])
            if len(runs) > i:
                continue
            if step in ("1080", "4k"):
                shutil.rmtree(f"{root}/out/chunks", ignore_errors=True)
            else:
                edit(name, root, i + 1)
            load, t = os.getloadavg()[0], time.time()
            r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
            runs.append({"seconds": round(time.time() - t, 2), "load": round(load, 1), "ok": r.returncode == 0, "tail": (r.stdout + r.stderr)[-300:]})
            edit(name, root, 0)
            json.dump(res, open(out, "w"), indent=1)
            print(step, name, runs[-1]["seconds"], "s", "" if r.returncode == 0 else "FAILED " + runs[-1]["tail"], flush=True)
