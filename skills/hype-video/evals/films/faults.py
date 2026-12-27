#!/usr/bin/env python3
"""faults.py <remotion project> <bloodshot project>   plants the same faults in the sample film of both workshops, one at a time,
and says whether the check of each workshop reports it before anything is rendered. Both projects are fresh copies and are left as
they were. A check that only reads code can't see most of these: there somebody has to look at the right frame.
"""
import subprocess
import sys

remotion, bloodshot = sys.argv[1:]
SCENE = {"remotion": f"{remotion}/src/scenes/Race.tsx", "bloodshot": f"{bloodshot}/film/race.blood"}
AT = {"remotion": "        <Title>First download</Title>\n", "bloodshot": "pub fn race(rig: Rig, q: Pen, mut stage: bloodshot.Stage, mut v: ui.View<bloodshot.PreviewMsg>) {\n"}
CHECK = {"remotion": (["npm", "run", "check"], remotion), "bloodshot": (["scripts/check.sh"], bloodshot)}


def line(x, y, text="planted", ink=("#ffffff", "INK"), when=("f >= 0", "q.n >= 0"), dx=("0", "0.0")):
    """The same line of type in both languages: 48 points, bold."""
    return {"remotion": f'        {{({when[0]}) && <div style={{{{ ...label, position: "absolute", left: {x} + ({dx[0]}), top: {y}, fontSize: 48, color: "{ink[0]}" }}}}>{text}</div>}}\n',
            "bloodshot": f'    if {when[1]} {{ let _ = q.text(mut stage, mut v, "planted", rig.faces.bold, "{text}", {x}.0 + {dx[1]}, {y}.0, Type {{ size: 48.0, ink: {ink[1]} }}) }}\n'}


FAULTS = {
    "nothing planted": {"remotion": "", "bloodshot": ""},
    "type runs off the page": line(1700, 160, "planted and too long"),
    "type nobody can read (1.2 to 1)": line(900, 160, ink=("#1b1e25", "Ink { r: 27.0, g: 30.0, b: 37.0 }")),
    "one line on top of another": line(150, 246),
    "gone for one frame": line(900, 160, when=("f !== 150", "q.n != 150")),
    "jumps 300 px for one frame": line(900, 160, dx=("f === 150 ? 300 : 0", "(if q.n == 150 { 300.0 } else { 0.0 })")),
}
print(f"{'':36}{'remotion':>12}{'bloodshot':>12}")
for name, lines in FAULTS.items():
    row, said = [], ""
    for w in ("remotion", "bloodshot"):
        old = open(SCENE[w]).read()
        assert old.count(AT[w]) == 1, SCENE[w]
        try:
            open(SCENE[w], "w").write(old.replace(AT[w], AT[w] + lines[w]))
            r = subprocess.run(CHECK[w][0], cwd=CHECK[w][1], capture_output=True, text=True)
        finally:
            open(SCENE[w], "w").write(old)
        out = r.stdout + r.stderr
        if "error" in out.lower():
            sys.exit(f"{name}, {w}: this didn't build:\n{out[-800:]}")
        row.append("reported" if r.returncode else "silent")
        if w == "bloodshot":
            said = next((x.strip() for x in out.splitlines() if x.strip().startswith("!")), "")
    print(f"{name:36}{row[0]:>12}{row[1]:>12}   {said[:110]}", flush=True)
