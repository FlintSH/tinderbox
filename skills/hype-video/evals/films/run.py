#!/usr/bin/env python3
"""run.py <step> <work folder> [case ...]   does a change to this skill make better films?

Fresh agents build the same short films twice: once with the skill as it was (arm "old"), once as it is (arm "new"). Idea, clock,
words, numbers and the frame of every hit are given in cases/<case>/, so only the making is compared. Steps, in this order:

  build    one agent for each case and arm, AT_ONCE (2) at a time, each in a folder of its own. OLD=<folder of the skill before> is needed
  measure  renders what they left, looks for every hit in the finished file and runs the skill's own check from the outside
  judge    fresh agents see two films without knowing which is which, in both orders, and check the facts on each
  report   prints everything, and writes report.json

measure times the renders: hold the machine lock around it and set RENDER_LOCK to another file, or it times the waiting.
Each step leaves out what is already there, so a stopped run carries on. MODEL (claude-opus-5-6), BUDGET in dollars for each builder (15),
MINUTES for each builder (60). An arm is a Remotion or a Bloodshot workshop: the runner looks which one its skill has.
Three films an arm show a large difference and nothing smaller. Read the films, not only the table.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(os.path.dirname(HERE))
step, work = sys.argv[1], os.path.abspath(sys.argv[2])
cases = sys.argv[3:] or sorted(os.listdir(f"{HERE}/cases"))
ARMS = ("old", "new")
TAG = {"old": "p", "new": "q"}  # the names of the folders: a builder must not read which arm it is
MODEL = os.environ.get("MODEL", "claude-opus-5-6")
load = lambda p: json.load(open(p))


def case(c):
    return load(f"{HERE}/cases/{c}/case.json")


def claude(prompt, cwd, tools, budget, minutes, dirs=(), schema=None):
    """A fresh agent that knows nothing about this machine's owner: no user settings, notes, skills or servers."""
    cmd = ["claude", "-p", "--model", MODEL, "--output-format", "json", "--safe-mode", "--strict-mcp-config", "--disable-slash-commands",
           "--permission-mode", "acceptEdits", "--allowedTools", tools, "--max-budget-usd", str(budget)]
    for d in dirs:
        cmd += ["--add-dir", d]
    if schema:
        cmd += ["--json-schema", json.dumps(schema)]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "T3CODE", "OPENCODE"))}
    start = time.time()
    try:
        r = subprocess.run(cmd, input=prompt, cwd=cwd, env=env, capture_output=True, text=True, timeout=minutes * 60)
        out = json.loads(r.stdout)
    except subprocess.TimeoutExpired:
        return {"stopped": "out of time", "minutes": minutes}
    except ValueError:
        return {"stopped": (r.stdout + r.stderr)[-500:], "minutes": round((time.time() - start) / 60, 1)}
    return {"minutes": round((time.time() - start) / 60, 1), "dollars": round(out.get("total_cost_usd", 0), 2), "turns": out.get("num_turns"),
            "stopped": out.get("subtype") if out.get("is_error") else None, "said": out.get("result", ""), "answer": out.get("structured_output")}


# ── build ──

TASK = """Build the picture of a short film in this folder. The workshop is set up here and holds a sample film.

Read plan.md first: idea, clock, words, numbers and the frame of every hit are decided and stay as they are. src/film.json, src/data/numbers.json
and src/cues/ already belong to this film. Then read the skill that this workshop belongs to, for how to build: {skill}/references/production.md,
picture.md{more} in the same folder, and the README here. Skip its steps about finding an idea, readers, viewers, sound and delivery.

Replace the scenes of the sample with the ones of the plan. The film is judged by people who see it beside another one made from the same plan:
by craft, by how it moves, by whether everything can be read, and by whether it does what the plan says on the frame the plan says.
Look at real frames of every scene and around every hit, and correct what you see. The skill's check has to be clean at the end.
Don't render the final film, I do that afterwards. Work only in this folder. You are done when you would be glad to have your name under it.
"""


def build(job):
    c, arm = job
    d = f"{work}/{c}-{TAG[arm]}"
    if os.path.exists(f"{d}/build.json"):
        return
    skill = f"{work}/skill-{TAG[arm]}"
    shutil.rmtree(d, ignore_errors=True)
    blood = os.path.exists(f"{skill}/assets/bloodshot/new.sh")
    if blood:
        subprocess.run([f"{skill}/assets/bloodshot/new.sh", d], check=True, capture_output=True)
    else:
        shutil.copytree(f"{skill}/assets/starter", d)
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=d, check=True, capture_output=True)
    src = f"{HERE}/cases/{c}"
    shutil.copy(f"{src}/plan.md", d)
    shutil.copy(f"{src}/film.json", f"{d}/src/film.json")
    shutil.copy(f"{src}/numbers.json", f"{d}/src/data/numbers.json")
    json.dump([], open(f"{d}/src/data/lines.json", "w"))
    for f in os.listdir(f"{d}/src/cues"):
        os.remove(f"{d}/src/cues/{f}")
    for sid, cues in case(c)["cues"].items():
        json.dump(cues, open(f"{d}/src/cues/{sid}.json", "w"), indent=1)
    for f in os.listdir(src):
        if f.endswith(".png"):
            shutil.copy(f"{src}/{f}", f"{d}/pictures" if blood else f"{d}/public")
    r = claude(TASK.format(skill=skill, more=" and bloodshot.md" if blood else ""), d, "Bash Read Edit Write Glob Grep",
               os.environ.get("BUDGET", "15"), int(os.environ.get("MINUTES", "60")), [skill])
    json.dump(r, open(f"{d}/build.json", "w"), indent=1)
    print(c, arm, {k: r.get(k) for k in ("minutes", "dollars", "turns", "stopped")}, flush=True)


# ── measure ──

def decode(path, w=480, h=270):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def sheet(got, frames, cols, path):
    w, h = got.shape[2], got.shape[1]
    im = Image.new("RGB", (cols * (w + 6) + 6, -(-len(frames) // cols) * (h + 22) + 6), (60, 60, 60))
    d = ImageDraw.Draw(im)
    for i, f in enumerate(frames):
        x, y = 6 + i % cols * (w + 6), 6 + i // cols * (h + 22)
        im.paste(Image.fromarray(got[min(max(f, 0), len(got) - 1)]), (x, y))
        d.text((x + 2, y + h + 4), f"frame {f}", fill=(230, 230, 230))
    im.save(path)


def measure(c, arm):
    d, info = f"{work}/{c}-{TAG[arm]}", case(c)
    if os.path.exists(f"{d}/measure.json") or not os.path.exists(f"{d}/build.json"):
        return
    film = load(f"{HERE}/cases/{c}/film.json")
    total = round((max(s["to"] for s in film["scenes"]) - 1) * 4 * 60 * film["fps"] / film["bpm"])
    start = time.time()
    r = subprocess.run(["scripts/render.sh", "1080"], cwd=d, capture_output=True, text=True)
    m = {"rendered": r.returncode == 0, "render_seconds": round(time.time() - start), "render_load": round(os.getloadavg()[0], 1)}
    if r.returncode:
        m["error"] = (r.stdout + r.stderr)[-500:]
    else:
        mezz = r.stdout.strip().splitlines()[-1]
        out = f"{d}/film.mp4"
        subprocess.run(["scripts/finish.sh", mezz, out], cwd=d, check=True, capture_output=True)
        got = decode(out)
        y = got.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        change = np.r_[0, np.abs(np.diff(y, axis=0)).mean((1, 2))]
        m["frames"], m["frames_planned"] = len(got), total
        # How far the largest change around a hit is from the frame the plan names. None: nothing changes there.
        m["hits"] = {}
        for h in info["hits"]:
            near = change[h - 8 : h + 9]
            m["hits"][h] = int(near.argmax()) - 8 if len(near) == 17 and near.max() > 0.05 else None
        q = subprocess.run(["python3", "scripts/qa.py", out, f"{d}/qa"], cwd=d, capture_output=True, text=True)
        m["faults"] = [x.strip() for x in q.stdout.splitlines() if x.lstrip().startswith("!") and not any(w in x.lower() for w in ("sound", "audio", "loud"))]
        n = min(len(got), total)
        sheet(got, [round(i * (n - 1) / 27) for i in range(28)], 4, f"{d}/overview.png")
        sheet(got, [f for h in info["hits"] for f in (h - 1, h, h + 3, h + 12)], 4, f"{d}/hits.png")
    json.dump(m, open(f"{d}/measure.json", "w"), indent=1)
    print(c, arm, {k: v for k, v in m.items() if k != "error"}, m.get("error", ""), flush=True)


# ── judge ──

WHY = {"type": "string", "description": "one sentence that names frames"}
PICK = {"type": "string", "enum": ["X", "Y", "same"]}
PAIR = {"type": "object", "required": ["craft", "motion", "readable", "plan", "overall", "why"], "properties": {"craft": PICK, "motion": PICK, "readable": PICK, "plan": PICK, "overall": PICK, "why": WHY}}
PAIR_TASK = """Two teams made a film from the same plan. Read plan.md, then look at all the pictures here: overview-X.png and overview-Y.png show frames spread evenly
over each film, hits-X.png and hits-Y.png show the frame before, on, 3 after and 12 after each moment the plan names, one moment a row.
Compare them: craft (composition, type, detail), motion (weight and timing, as far as frames show it), readable (everything the plan wants read, on a phone too),
plan (does what the plan says, on its frame), and overall: which one would you publish? Say "same" only if you really can't tell. Motion blur in a fast move is right, not a fault."""


def judge(job):
    c, turn, n = job
    out = f"{work}/judge-{c}-{turn}-{n}.json"
    if os.path.exists(out) or not all(os.path.exists(f"{work}/{c}-{TAG[a]}/overview.png") for a in ARMS):
        return
    d = f"{work}/blind/{c}-{turn}-{n}"  # no name in here says which arm is which
    os.makedirs(d, exist_ok=True)
    shutil.copy(f"{HERE}/cases/{c}/plan.md", d)
    names = dict(zip("XY", ARMS if turn == 0 else ARMS[::-1]))
    for x, arm in names.items():
        for s in ("overview", "hits"):
            shutil.copy(f"{work}/{c}-{TAG[arm]}/{s}.png", f"{d}/{s}-{x}.png")
    r = claude(PAIR_TASK, d, "Read", 3, 10, schema=PAIR)
    if not r.get("answer"):
        return print(c, "judge failed:", r.get("stopped"), flush=True)
    r["answer"] = {k: names.get(v, v) for k, v in r["answer"].items()}
    r["names"] = names
    json.dump(r, open(out, "w"), indent=1)
    print(c, turn, n, r["answer"], flush=True)


def facts(job):
    c, arm = job
    out = f"{work}/facts-{c}-{arm}.json"
    if os.path.exists(out) or not os.path.exists(f"{work}/{c}-{TAG[arm]}/overview.png"):
        return
    d = f"{work}/blind/facts-{c}-{ARMS.index(arm) + 1}"
    os.makedirs(d, exist_ok=True)
    for s in ("overview", "hits"):
        shutil.copy(f"{work}/{c}-{TAG[arm]}/{s}.png", d)
    want = case(c)["facts"]
    schema = {"type": "object", "required": ["readable", "faults"], "properties": {
        "readable": {"type": "array", "items": {"type": "string", "enum": want}},
        "faults": {"type": "array", "items": {"type": "string"}, "description": "clear faults only: cut off or overlapping type, ghosts at rest, torn shapes, wrong words. With the frame"}}}
    r = claude(f"overview.png and hits.png hold frames of one film. Look at both. Which of these stand in it, exactly like this, complete and easy to read: {json.dumps(want, ensure_ascii=False)}? And which clear faults do you see? "
               "Blur in a fast move, a hard cut and an empty page are no faults.", d, "Read", 3, 10, schema=schema)
    if not r.get("answer"):
        return print(c, arm, "facts failed:", r.get("stopped"), flush=True)
    json.dump(r, open(out, "w"), indent=1)
    print(c, arm, r["answer"], flush=True)


# ── report ──

def report():
    all_ = {}
    print(f"{'':10}{'arm':5}{'done':>6}{'min':>6}{'$':>7}{'turns':>7}{'render s':>10}{'hits on frame':>15}{'words':>8}{'faults: check':>15}{'reader':>8}")
    for c in cases:
        for arm in ARMS:
            d = f"{work}/{c}-{TAG[arm]}"
            if not os.path.exists(f"{d}/build.json"):
                continue
            b = load(f"{d}/build.json")
            m = load(f"{d}/measure.json") if os.path.exists(f"{d}/measure.json") else {}
            f = load(f"{work}/facts-{c}-{arm}.json")["answer"] if os.path.exists(f"{work}/facts-{c}-{arm}.json") else None
            hits = m.get("hits", {})
            ok = sum(v is not None and abs(v) <= 1 for v in hits.values())
            all_[f"{c}-{arm}"] = {"build": {k: v for k, v in b.items() if k != "said"}, "measure": m, "reader": f}
            print(f"{c:10}{arm:5}{'yes' if m.get('rendered') and not b.get('stopped') else 'NO':>6}{b.get('minutes', '?'):>6}{b.get('dollars', '?'):>7}{b.get('turns') or '?':>7}{m.get('render_seconds', '?'):>10}"
                  f"{f'{ok} of {len(hits)}':>15}{f'{len(set(f['readable']))} of {len(case(c)['facts'])}' if f else '?':>8}{len(m.get('faults', [])):>15}{len(f['faults']) if f else '?':>8}")
    votes = {}
    for f in sorted(os.listdir(work)):
        if f.startswith("judge-"):
            c, a = f.split("-")[1], load(f"{work}/{f}")["answer"]
            all_.setdefault("votes", {}).setdefault(c, []).append(a)
            if c in cases:
                for k in ("overall", "craft", "motion", "readable", "plan"):
                    votes.setdefault(k, {}).setdefault(a[k], []).append(c)
    for k, v in votes.items():
        print(f"{k:10}" + ", ".join(f"{arm} {len(v.get(arm, []))}" for arm in (*ARMS, "same")) + "".join(f"  {c}: {v.get('new', []).count(c)} of {sum(x.count(c) for x in v.values())} for new" for c in cases))
    json.dump(all_, open(f"{work}/report.json", "w"), indent=1, ensure_ascii=False)


os.makedirs(work, exist_ok=True)
if step == "build":
    if not os.path.exists(f"{work}/skill-p"):
        shutil.copytree(os.environ["OLD"], f"{work}/skill-p", ignore=shutil.ignore_patterns("evals"))
    if not os.path.exists(f"{work}/skill-q"):
        shutil.copytree(SKILL, f"{work}/skill-q", ignore=shutil.ignore_patterns("evals"))
    # Both arms of a case side by side, so the machine is equally busy for both.
    with ThreadPoolExecutor(int(os.environ.get("AT_ONCE", "2"))) as pool:
        list(pool.map(build, [(c, a) for c in cases for a in ARMS]))
elif step == "measure":
    for c in cases:
        for a in ARMS:
            measure(c, a)
elif step == "judge":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(judge, [(c, t, n) for c in cases for t in (0, 1) for n in range(2)]))
        list(pool.map(facts, [(c, a) for c in cases for a in ARMS]))
elif step == "report":
    report()
else:
    sys.exit(__doc__)
