import { test } from "node:test";
import assert from "node:assert/strict";
import { overview, subagents, summarize, tree } from "./activity.mjs";
const names = new Set(["delivery", "learn"]);
const rule = {
  key: "mobile",
  rule: "Check mobile.",
  scope: "global",
  active: true,
};
const cmd = (id, input, rows) => ({
  type: "command_execution",
  status: "completed",
  id,
  input,
  exitCode: 0,
  output: JSON.stringify(rows),
});
test("only the written preference is recorded, list is not application", () => {
  const list = cmd(1, "/usr/bin/bash -lc 'tb learn list'", [rule]);
  const record = cmd(2, 'tb learn record focus "Keep focus" --task task', [
    rule,
    { key: "focus", scope: "global", rule: "Keep focus", active: false },
  ]);
  const result = summarize(
    [list, list, record, cmd(3, "tb learn history", [rule])],
    names,
  );
  assert.deepEqual(
    [...result.learned],
    [["focus", { rule: "Keep focus", active: false }]],
  );
  assert.deepEqual([...result.returned], [["mobile", "Check mobile."]]);
  assert.equal(result.lookups, 1);
  assert.equal(result.applied.size, 0);
  assert.deepEqual(
    [...summarize([cmd(4, "tb learn applied mobile", [rule])], names).applied],
    ["mobile"],
  );
});
test("counts calls separately from reads and ignores unrelated, failed and duplicated events", () => {
  const read = {
    type: "dynamic_tool",
    id: 1,
    status: "completed",
    toolName: "Read",
    input: { file_path: "~/.agents/skills/delivery/SKILL.md" },
  };
  const call = {
    ...read,
    id: 2,
    toolName: "Skill",
    input: { skill: "tinderbox:delivery" },
  };
  const result = summarize(
    [
      read,
      read,
      call,
      cmd(3, "cat ~/.claude/skills/delivery/SKILL.md"),
      cmd(4, "cat skills/other/SKILL.md"),
      { ...read, id: 5, status: "failed" },
      { ...read, id: 6, type: "user_message" },
      cmd(7, "echo cat skills/learn/SKILL.md"),
      { ...cmd(8, "tb learn applied mobile"), exitCode: 1 },
    ],
    names,
  );
  assert.deepEqual(
    [...result.skills],
    [
      ["delivery", { reads: 2, calls: 0 }],
      ["tinderbox:delivery", { reads: 0, calls: 1 }],
    ],
  );
  assert.equal(result.applied.size, 0);
});
test("missing results and failed lookups do not create lessons", () => {
  const result = summarize(
    [
      cmd(1, "tb learn list"),
      cmd(2, 'tb learn record mobile "Check mobile" --task x'),
      { ...cmd(3, "tb learn list", [rule]), status: "failed" },
    ],
    names,
  );
  assert.equal(result.missing, 2);
  assert.equal(result.returned.size + result.learned.size, 0);
});
test("recover structured results in compound commands, never infer use from a pipe", () => {
  const item = cmd(
    1,
    `/bin/bash -lc "cat skills/learn/SKILL.md; tb learn list; pwd"`,
  );
  item.output = "before\n" + JSON.stringify([rule], null, 2) + "\nafter";
  const result = summarize(
    [
      item,
      cmd(2, "tb learn list | head -5"),
      cmd(3, "echo 'tb learn list'"),
      cmd(4, "tb learn applied mobile; true"),
    ],
    names,
  );
  assert.equal(result.lookups, 2);
  assert.equal(result.skills.get("learn").reads, 1);
  assert.equal(result.returned.get("mobile"), rule.rule);
  assert.equal(result.applied.size, 0);
  assert.equal(result.missing, 2);
});
test("keep two writes separate and exclude unrelated existing lessons", () => {
  const item = cmd(
    1,
    "tb learn record mobile 'Check mobile.' --task x; tb learn record other 'Other' --task y",
  );
  item.output =
    JSON.stringify([rule]) +
    "\n" +
    JSON.stringify([rule, { ...rule, key: "other", rule: "Other" }]);
  assert.deepEqual(
    [...summarize([item], names).learned.keys()],
    ["mobile", "other"],
  );
});

test("agent-host activity supplies missing results and explicit acknowledgements", () => {
  const rows = [
    { ...rule, event: "retrieved" },
    { ...rule, event: "applied" },
    { ...rule, key: "other", event: "recorded" },
    { ...rule, key: "other", event: "undo" },
  ];
  const result = summarize(
    [cmd(1, "tb learn activity", rows), cmd(2, "tb learn activity", rows)],
    names,
  );
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.equal(result.learned.size, 1);
  assert.equal(result.learned.get("other").change, "undo");
});

test("decisions are read from tb decision results and imply application", () => {
  const decision = {
    source: "preference:mobile",
    action: "changed",
    target: "ui",
    from: "green accent",
    to: "teal",
    note: null,
    rule: "Check mobile.",
    status: "stored",
  };
  const skill = {
    source: "skill:delivery",
    action: "added",
    target: "check",
    from: null,
    to: "mobile capture",
    note: null,
    status: "queued",
  };
  const result = summarize(
    [
      cmd(
        1,
        'tb decision preference:mobile --changed ui --from "green accent" --to teal',
        [decision],
      ),
      cmd(
        2,
        "tb decision skill:delivery --added check --what 'mobile capture'",
        [skill],
      ),
      cmd(3, "tb decision skill:delivery --added check --what x", [
        { ...skill, source: "skill:Delivery!" },
      ]),
      {
        ...cmd(4, "tb decision preference:mobile --added ui --what x"),
        exitCode: 1,
      },
    ],
    names,
  );
  assert.deepEqual(
    result.decisions.map((d) => [d.source, d.action, d.to]),
    [
      ["preference:mobile", "changed", "teal"],
      ["skill:delivery", "added", "mobile capture"],
    ],
  );
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.equal(result.returned.get("mobile"), "Check mobile.");
  assert.equal(result.missing, 1);
});
test("reads every provider's shapes as T3 records them", () => {
  const tool = (id, toolName, input) => ({
    type: "dynamic_tool",
    status: "completed",
    id,
    toolName,
    input,
  });
  const antigravity = (id, input, rows) => ({
    ...cmd(id, input),
    output:
      "Command exited with code 0.\n\nCommand output:\n" +
      JSON.stringify(rows, null, 2).replace(/\n/g, "\r\n") +
      "\r\n",
  });
  const result = summarize(
    [
      // OpenCode
      tool("o1", "skill", { id: "delivery" }),
      tool("o2", "read", { path: "/x/skills/learn/SKILL.md" }),
      // Antigravity
      tool("a1", "Read", {
        Path: "/x/skills/delivery/SKILL.md",
        path: "/x/skills/delivery/SKILL.md",
      }),
      antigravity("a2", "tb learn list", [rule]),
      antigravity(
        "a3",
        "if tb learn applied mobile >/dev/null; then echo ok; fi",
        [rule],
      ),
      // Codex
      cmd("c1", "/bin/bash -lc 'cat /x/skills/learn/SKILL.md'"),
      cmd("c2", "/bin/bash -lc 'TB_CLIENT=codex tb learn applied mobile'", [
        rule,
      ]),
    ],
    names,
  );
  assert.deepEqual(Object.fromEntries(result.skills), {
    delivery: { reads: 1, calls: 1 },
    learn: { reads: 2, calls: 0 },
  });
  assert.equal(result.lookups, 1);
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.deepEqual([...result.returned], [["mobile", "Check mobile."]]);
});
test("tb runs aimed at another home, store or thread are not this thread's activity", () => {
  const result = summarize(
    [
      cmd(1, "HOME=/tmp/x tb learn list"),
      cmd(2, "T3CODE_THREAD_ID= tb learn list | python3 -c 'print(1)'"),
      cmd(
        3,
        "env TINDERBOX_DATABASE_URL=postgresql://x tb learn applied mobile",
        [rule],
      ),
      cmd(
        4,
        "cd /x && HOME=/tmp/y ./bin/tb decision skill:delivery --added check --what x",
      ),
      cmd(5, "TB_CLIENT=codex tb learn applied mobile", [rule]),
    ],
    names,
  );
  assert.equal(result.missing, 0);
  assert.equal(result.lookups, 0);
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.equal(result.decisions.length, 0);
});
test("only unread writes are reported as unread", () => {
  const result = summarize(
    [
      cmd(1, "tb learn list | head -5"),
      cmd(2, "tb learn applied mobile >/dev/null"),
      cmd(3, "tb decision skill:delivery --added check --what x | grep status"),
      cmd(4, 'tb learn record focus "Keep focus" --task t | tail -1'),
    ],
    names,
  );
  assert.equal(result.missing, 4);
  assert.deepEqual(result.unread, { changes: 1, learned: 1 });
});

const sub = (id, fields) => ({
  type: "subagent",
  id,
  status: "completed",
  title: "Review diff",
  childThreadId: "thread:subagent:" + id,
  updatedAt: "2026-12-18T05:00:00.000Z",
  ...fields,
});
test("finds the thread each subagent ran in, here or on a linked machine", () => {
  const remoteChild = {
    environmentId: "env-b",
    threadId: "mcp:launch:1",
    label: "seraphis",
    title: "build there",
  };
  const found = subagents(
    [
      sub("a"),
      cmd(1, "tb learn list", [rule]),
      sub("b", { title: null, childThreadId: null, remoteChild }),
      sub("c", { childThreadId: null }),
      sub("d", { status: "running", title: " Explore " }),
      // The same thread, sent more work: the later run stands for it.
      sub("a2", {
        childThreadId: "thread:subagent:a",
        title: "Review diff again",
        status: "failed",
        updatedAt: { epochMillis: 5 },
      }),
    ],
    "env-a",
  );
  assert.deepEqual(
    found.map((f) => [f.environmentId, f.threadId, f.title, f.machine]),
    [
      ["env-b", "mcp:launch:1", "build there", "seraphis"],
      ["env-a", "thread:subagent:d", "Explore", null],
      ["env-a", "thread:subagent:a", "Review diff again", null],
    ],
  );
  assert.deepEqual(
    found.map((f) => [f.working, f.stamp]),
    [
      [false, "completed 2026-12-18T05:00:00.000Z"],
      [true, "working"],
      [false, "failed 5"],
    ],
  );
  assert.equal(new Set(found.map((f) => f.key)).size, 3);
  assert.deepEqual(subagents(undefined, "env-a"), []);
});
test("names nested subagents by their path and keeps the most recent past the limit", () => {
  const ref = (key, title, machine = null) => ({ key, title, machine });
  const [a, b, c] = [ref("a", "A"), ref("b", "B", "seraphis"), ref("c", "C")];
  const seen = new Map([
    // A started X, which started Y, which started Z and names A again.
    ["a", { subs: [ref("x", "X"), ref("root", "Self")] }],
    ["x", { subs: [ref("y", "Y")] }],
    ["y", { subs: [ref("z", "Z"), a] }],
    ["b", { subs: [ref("r", "R")] }],
  ]);
  const all = tree([a, b, c], seen, { root: "root" });
  assert.deepEqual(
    all.nodes.map((n) => [n.name, n.machine]),
    [
      ["A", null],
      ["A › X", null],
      ["A › X › Y", null],
      ["B", "seraphis"],
      ["B › R", "seraphis"],
      ["C", null],
    ],
  );
  assert.equal(all.nodes[0].entry, seen.get("a"));
  assert.equal(all.nodes.at(-1).entry, null);
  assert.deepEqual([all.total, all.skipped], [3, 0]);
  const some = tree([a, b, c], seen, { limit: 3 });
  assert.deepEqual(
    some.nodes.map((n) => n.name),
    ["B", "B › R", "C"],
  );
  assert.deepEqual([some.total, some.skipped], [3, 1]);
});
test("a thread at a glance is one entry per preference and skill, with who was behind it", () => {
  const decide = (id, source, to, created, note = null) =>
    cmd(id, `tb decision ${source} --added check --what x`, [
      {
        source,
        action: "added",
        target: "check",
        from: null,
        to,
        note,
        rule: source === "preference:mobile" ? "Check mobile." : null,
        created,
      },
    ]);
  const tool = (id, toolName, input) => ({
    type: "dynamic_tool",
    status: "completed",
    id,
    toolName,
    input,
  });
  const listing = [
    rule,
    { ...rule, key: "focus", rule: "Keep focus." },
    { ...rule, key: "tone", rule: "Plain words." },
  ];
  const own = summarize(
    [
      cmd(1, "tb learn list", listing),
      decide(2, "skill:delivery", "worktree", "2026-12-18 05:00:00"),
      decide(3, "preference:mobile", "phone capture", "2026-12-18 05:10:00"),
      tool(4, "Skill", { skill: "tinderbox:delivery" }),
      tool(5, "Read", { file_path: "/x/skills/delivery/SKILL.md" }),
      cmd(6, "tb decision skill:learn --added check --what y | tail -1"),
    ],
    names,
  );
  const worker = (id) =>
    summarize(
      [
        cmd(1, "tb learn list", listing),
        // The same change from two subagents, and one that differs.
        decide(2, "preference:mobile", "phone capture", "2026-12-18 05:0" + id),
        decide(3, "preference:mobile", "tablet capture", "2026-12-18 04:00:00"),
        tool(4, "Skill", { skill: "learn" }),
        cmd(5, "tb learn applied focus", listing),
        cmd(6, 'tb learn record voice "First person" --task t', [
          {
            key: "voice",
            scope: "global",
            rule: "First person",
            active: false,
          },
        ]),
      ],
      names,
    );
  const view = overview(own, [
    { name: "A", summary: worker(1) },
    { name: "A › B", summary: worker(2) },
    { name: "Idle", summary: summarize([], names) },
  ]);
  assert.deepEqual(
    view.rows.map((r) => [r.id, r.total, r.agents]),
    [
      ["preference:mobile", 5, ["A", "A › B"]],
      ["skill:delivery", 1, []],
      ["preference:voice", 0, ["A"]],
    ],
  );
  const [mobile, delivery, voice] = view.rows;
  assert.equal(mobile.rule, "Check mobile.");
  assert.deepEqual(
    mobile.changes.map((c) => [c.to, c.by, c.own, c.created]),
    [
      ["tablet capture", ["A", "A › B"], false, "2026-12-18 04:00:00"],
      ["phone capture", ["A", "A › B"], true, "2026-12-18 05:10:00"],
    ],
  );
  // Called with its plugin name and read by path: one skill, one use.
  assert.deepEqual(delivery.uses, [{ by: null, calls: 1, reads: 1 }]);
  assert.deepEqual(voice.learned, { active: false, change: null, by: "A" });
  assert.equal(voice.rule, "First person");
  assert.deepEqual(
    view.used.map((u) => [u.id, u.agents, u.uses, u.applied]),
    [
      [
        "skill:learn",
        ["A", "A › B"],
        [
          { by: "A", calls: 1, reads: 0 },
          { by: "A › B", calls: 1, reads: 0 },
        ],
        [],
      ],
      ["preference:focus", ["A", "A › B"], [], ["A", "A › B"]],
    ],
  );
  assert.deepEqual(
    view.loaded.map((l) => [l.id, l.rule]),
    [["preference:tone", "Plain words."]],
  );
  assert.deepEqual(
    [view.changes, view.skills, view.learned, view.preferences],
    [6, 2, 1, 4],
  );
  assert.deepEqual(view.unread, { changes: 1, learned: 0 });
  // The thread's own summary is left as it was.
  assert.equal(own.decisions.length, 2);
  assert.deepEqual(own.unread, { changes: 1, learned: 0 });

  const alone = overview(own);
  assert.deepEqual(
    alone.rows.map((r) => [r.id, r.total, r.agents]),
    [
      ["skill:delivery", 1, []],
      ["preference:mobile", 1, []],
    ],
  );
  assert.deepEqual([alone.used, alone.changes], [[], 2]);
  assert.deepEqual(
    alone.loaded.map((l) => [l.name, l.agents]),
    [
      ["focus", []],
      ["tone", []],
    ],
  );
});
