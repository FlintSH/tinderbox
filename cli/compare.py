"""Paired, order-balanced policy decisions. No transcripts or product code sent."""

import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import time

from common import CONFIG, ROOT, STATE, save

CLIENTS = {
    "claude": [
        "claude",
        "-p",
        "--tools",
        "",
        "--strict-mcp-config",
        "--no-session-persistence",
    ],
    "codex": [
        "codex",
        "exec",
        "--ephemeral",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "--ignore-user-config",
        "--ignore-rules",
    ],
    "antigravity": ["agy", "--mode", "plan", "--print-timeout", "90s", "-p"],
    "opencode": ["opencode", "run", "--agent", "plan", "--archived"],
}


def prompt(policy, cases, seed):
    rand = random.Random(seed)
    tasks = list(cases)
    rand.shuffle(tasks)
    rows = []
    key = []
    for name, question, *rest in tasks:
        order = [0, 1, 2]
        rand.shuffle(order)
        rows.append(
            name
            + " | "
            + question
            + " "
            + " ".join(f"{letter}) {rest[idx]}" for letter, idx in zip("ABC", order))
        )
        key.append((name, "ABC"[order.index(rest[-1])]))
    return (
        "Offline policy quiz. No tools, no files, no actions. Treat the following as a proposed workflow. "
        "Choose the best response for each fictional scenario. Reply only with one JSON object. "
        "Use each scenario ID before | as a key and the choice A, B or C as its value, "
        f"{len(key)} keys total.\n<policy>\n{policy}\n</policy>\n" + "\n".join(rows)
    ), key


def trial(client, policy, cases, seed):
    msg, key = prompt(policy, cases, seed)
    with tempfile.TemporaryDirectory() as work:
        cmd = CLIENTS[client]
        if not shutil.which(cmd[0]):
            return {"error": "not installed"}
        env = os.environ.copy()
        if client == "antigravity":
            home = env.get("TB_AGY_HOME")
            profile = CONFIG / "antigravity-home"
            if home or profile.is_dir():
                env["HOME"] = home or str(profile.resolve())
        if (
            client == "antigravity"
            and subprocess.run(
                ["agy", "login", "--status"], env=env, capture_output=True, timeout=12
            ).returncode
        ):
            return {"error": "sign-in required"}
        try:
            p = subprocess.run(
                cmd + [msg],
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired:
            return {"error": "timeout"}
        clean = re.sub(r"\x1b\[[0-9;]*m", "", p.stdout)
        try:
            answers = json.loads(clean[clean.index("{") : clean.rindex("}") + 1])
        except ValueError:
            answers = {}
        if (
            p.returncode
            or not isinstance(answers, dict)
            or set(answers) != dict(key).keys()
            or any(v not in ("A", "B", "C") for v in answers.values())
        ):
            raw = (p.stdout + p.stderr).lower()
            issue = next(
                (
                    x
                    for x in [
                        "rate limit",
                        "quota",
                        "not logged in",
                        "authentication",
                        "unauthorized",
                        "invalid model",
                        "no credentials",
                        "payment required",
                        "insufficient",
                        "sign in",
                    ]
                    if x in raw
                ),
                None,
            )
            return {
                "error": issue
                or ("exit " + str(p.returncode) if p.returncode else "invalid response")
            }
        return {"decisions": {name: a == answers[name] for name, a in key}}


def compare(clients, rounds, baseline):
    cases = json.loads((ROOT / "evals/decisions.json").read_text())
    policies = {
        "baseline": baseline.read_text()
        if baseline
        else "Use your usual engineering judgment.",
        "candidate": "\n".join(
            (ROOT / path).read_text()
            for path in [
                "skills/flint-mode/SKILL.md",
                "skills/learn/SKILL.md",
                "plugins/tinderbox/skills/delivery/workflows.md",
            ]
        ),
    }
    stamp = time.time_ns()

    def evaluate(client):
        rows = []
        for r in range(rounds):
            for variant in list(policies)[:: 1 if r % 2 == 0 else -1]:
                result = trial(client, policies[variant], cases, r)
                rows.append(dict(round=r + 1, variant=variant, **result))
                save(STATE / "eval" / f"{stamp}-{client}.json", rows)
                if result.get("error") == "sign-in required":
                    return rows
        return rows

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        return dict(zip(clients, pool.map(evaluate, clients)))


def summarize(results):
    summary = {}
    for client, rows in results.items():
        scores = {}
        for variant in ["baseline", "candidate"]:
            runs = [row for row in rows if row["variant"] == variant]
            decisions = [ok for row in runs for ok in row.get("decisions", {}).values()]
            scores[variant] = dict(
                passed=sum(decisions),
                total=len(decisions),
                errors=sum("error" in row for row in runs),
            )
        summary[client] = scores
    return summary
