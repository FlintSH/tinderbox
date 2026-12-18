import { test } from "node:test";
import assert from "node:assert/strict";
import { summarize } from "./activity.mjs";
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
