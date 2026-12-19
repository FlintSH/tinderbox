import { test } from "node:test";
import assert from "node:assert/strict";
import {
  blank,
  carries,
  fill,
  fold,
  overview,
  place,
  record,
  subagents,
  summarize,
  take,
  tree,
  watching,
} from "./activity.mjs";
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
test("missing results and failed lookups return nothing, a clean write is worked out from its command", () => {
  const result = summarize(
    [
      cmd(1, "tb learn list"),
      cmd(2, 'tb learn record mobile "Check mobile" --task x'),
      { ...cmd(3, "tb learn list", [rule]), status: "failed" },
    ],
    names,
  );
  assert.equal(result.missing, 1);
  assert.equal(result.returned.size, 0);
  // Not explicit, so it needs a repeat before it is active.
  assert.deepEqual(
    [...result.learned],
    [["mobile", { rule: "Check mobile", active: false }]],
  );
});
test("recover structured results in compound commands, a list piped away is only missing", () => {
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
  // Nothing says the mark failed, so it is worked out from the command.
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.equal(result.missing, 1);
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
  // A row that is not tb's is not read; the third is worked out from its
  // command instead. The failed fourth shows nothing.
  assert.deepEqual(
    result.decisions.map((d) => [d.source, d.action, d.to]),
    [
      ["preference:mobile", "changed", "teal"],
      ["skill:delivery", "added", "mobile capture"],
      ["skill:delivery", "added", "x"],
    ],
  );
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.equal(result.returned.get("mobile"), "Check mobile.");
  assert.equal(result.missing, 0);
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
test("only writes that can be neither read nor worked out are reported as unread", () => {
  const result = summarize(
    [
      cmd(1, "tb learn list | head -5"),
      cmd(2, "tb learn applied mobile >/dev/null"),
      cmd(3, "tb decision skill:delivery --added check --what x | grep status"),
      cmd(4, 'tb learn record focus "Keep focus" --task t | tail -1'),
      // A loop variable or a command substitution cannot be filled in.
      cmd(5, 'for k in a b; do tb learn record "$k" "Rule." --task t; done'),
      cmd(6, "tb decision $(cat source) --added check --what x | tail -1"),
    ],
    names,
  );
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.deepEqual(
    result.decisions.map((d) => d.to),
    ["x"],
  );
  assert.deepEqual([...result.learned.keys()], ["focus"]);
  assert.equal(result.missing, 3);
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
      cmd(6, 'tb decision "$source" --added check --what y | tail -1'),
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

// A thread as T3 holds it: every item names its thread.
const T = "thread";
const own = (item) => ({ ...item, threadId: T });
const decided = (id, status = "completed") =>
  own({
    ...cmd(id, "tb decision skill:delivery --added check --what " + id, [
      {
        source: "skill:delivery",
        action: "added",
        target: "check",
        from: null,
        to: String(id),
        note: null,
        rule: null,
        created: "2026-12-18 05:00:00",
      },
    ]),
    status,
  });
const said = (id, status = "completed") =>
  own({ type: "assistant_message", id, status, text: "…" });
const built = (id, status = "completed") =>
  own({ ...cmd(id, "npm test"), status });
const targets = (sum) => sum.decisions.map((d) => d.to).sort();
const look = (rec, items, watch) => take(rec, items, T, "env-a", names, watch);

test("adding items a few at a time comes to the same as all at once", () => {
  const items = [
    decided("a"),
    cmd("b", "tb learn list", [rule]),
    {
      type: "dynamic_tool",
      id: "c",
      status: "completed",
      toolName: "Skill",
      input: { skill: "delivery" },
    },
    decided("d"),
    cmd("e", "tb learn applied mobile", [rule]),
  ];
  const sum = blank();
  assert.equal(fold(sum, items.slice(0, 2), names), 2);
  assert.equal(fold(sum, items.slice(1, 4), names), 2);
  // Nothing is counted twice, and what has not finished waits.
  assert.equal(fold(sum, [...items, decided("f", "running")], names), 1);
  assert.deepEqual(sum, summarize(items, names));
  assert.equal(sum.skills.get("delivery").calls, 1);
  assert.equal(fold(sum, [decided("f")], names), 1);
  assert.deepEqual(targets(sum), ["a", "d", "f"]);

  assert.equal(carries(decided("x", "running")), true);
  assert.equal(carries(built("x")), false);
  assert.equal(carries(said("x")), false);
  assert.equal(
    carries({ type: "dynamic_tool", toolName: "Read", input: {} }),
    true,
  );
  assert.equal(carries({ type: "dynamic_tool", toolName: "Bash" }), false);
  assert.equal(carries(cmd("x", "cat skills/learn/SKILL.md")), true);
});

test("a watch works only on what is new", () => {
  const rec = record();
  const watch = watching();
  let looked = 0;
  // Reading a command's input is how it is told apart: count it.
  const counted = (item) =>
    Object.defineProperty({ ...item }, "input", {
      get() {
        looked++;
        return item.input;
      },
    });
  let items = [];
  for (let i = 0; i < 500; i++)
    items.push(
      counted(i % 50 ? built("b" + i) : decided("d" + i)),
      said("m" + i),
    );
  assert.deepEqual(look(rec, items, watch), { added: 10, moved: false });
  assert.equal(rec.rev, 1);
  const before = looked;

  // The agent keeps talking: the newest item is replaced as it grows.
  for (let i = 0; i < 50; i++) {
    items = [...items.slice(0, -1), said("m499", "running")];
    assert.deepEqual(look(rec, items, watch), { added: 0, moved: false });
  }
  assert.equal(looked, before);
  assert.equal(rec.rev, 1);

  // A command starts, and counts once it has finished.
  items = [...items, counted(decided("new", "running"))];
  assert.equal(look(rec, items, watch).added, 0);
  items = [...items, said("after", "running")];
  assert.equal(look(rec, items, watch).added, 0);
  items = items.map((item) =>
    item.id === "new" ? counted(decided("new")) : item,
  );
  assert.equal(look(rec, items, watch).added, 1);
  assert.equal(look(rec, items, watch).added, 0);
  assert.equal(rec.rev, 2);
  // The one new command, and none of the thousand before it.
  assert.ok(looked - before <= 8, "looked at " + (looked - before));
  assert.equal(rec.sum.decisions.length, 11);
  assert.equal(rec.tip, "new");

  // Items of another thread, as a fork carries, are not this thread's.
  items = [...items, { ...decided("theirs"), threadId: "parent" }];
  assert.equal(look(rec, items, watch).added, 0);
});

test("a record is whole while what is loaded reaches back to where it ended", () => {
  const all = [decided("a"), said("b"), decided("c"), said("d")];
  const rec = fill(record(), all, "env-a", names);
  assert.deepEqual([rec.whole, rec.tip, rec.rev], [true, "d", 1]);

  // Just read: what is loaded may lag behind it.
  let watch = watching(true);
  look(rec, all.slice(0, 3), watch);
  assert.deepEqual([rec.whole, rec.tip], [true, "c"]);
  look(rec, all, watch);
  assert.deepEqual([rec.whole, rec.tip], [true, "d"]);
  assert.equal(rec.sum.decisions.length, 2);

  // Opened again with only the recent part loaded: it still joins up.
  watch = watching();
  const more = [...all, decided("e"), said("f", "running")];
  assert.equal(look(rec, more.slice(3), watch).added, 1);
  assert.deepEqual([rec.whole, rec.tip], [true, "e"]);

  // Opened again past where it ended: something in between was missed.
  const later = [...more.slice(0, 5), said("g"), decided("h"), said("i")];
  watch = watching();
  assert.equal(look(rec, later.slice(7), watch).added, 0);
  assert.deepEqual([rec.whole, rec.tip], [false, "i"]);
  look(rec, later.slice(7), watch);
  assert.equal(rec.whole, false);

  // Reading the thread again makes it whole.
  fill(rec, later, "env-a", names);
  watch = watching(true);
  look(rec, later.slice(7), watch);
  assert.deepEqual([rec.whole, targets(rec.sum)], [true, ["a", "c", "e", "h"]]);

  // Rolled back: where it ended is gone.
  look(rec, later.slice(0, 5), watch);
  assert.equal(rec.whole, false);

  // A record that was never read is not whole, however much it watched.
  const fresh = record();
  watch = watching();
  look(fresh, all, watch);
  assert.deepEqual([fresh.whole, fresh.sum.decisions.length], [false, 2]);

  // An empty thread, read and then watched from its first item.
  const empty = fill(record(), [], "env-a", names);
  watch = watching(true);
  look(empty, [], watch);
  look(empty, [decided("a", "running")], watch);
  look(empty, [decided("a")], watch);
  assert.deepEqual([empty.whole, empty.tip], [true, "a"]);
  assert.equal(empty.sum.decisions.length, 1);
  // Found again later with more in it, there is no telling what was missed.
  const blind = fill(record(), [], "env-a", names);
  look(blind, [decided("a")], watching());
  assert.equal(blind.whole, false);
});

test("loaded items that move are looked at again without counting twice", () => {
  const all = [];
  for (let i = 0; i < 40; i++) all.push(decided("d" + i), said("m" + i));
  const rec = fill(record(), all.slice(0, 60), "env-a", names);
  const watch = watching(true);
  // The recent part, then older items loaded ahead of it, then fewer again.
  assert.equal(look(rec, all.slice(40, 70), watch).added, 5);
  assert.equal(look(rec, all.slice(10, 72), watch).added, 1);
  assert.equal(look(rec, all, watch).added, 4);
  assert.equal(look(rec, all.slice(30), watch).added, 0);
  assert.deepEqual([rec.whole, rec.sum.decisions.length], [true, 40]);
  assert.deepEqual(rec.sum, summarize(all, names));
});

test("subagents are followed as they start, settle and run again", () => {
  const kid = (id, fields) => own(sub(id, fields));
  const rec = record();
  const watch = watching();
  const a = kid("a", { status: "running" });
  let items = [said("m"), a];
  assert.deepEqual(look(rec, items, watch), { added: 0, moved: true });
  assert.deepEqual(
    rec.subs.map((r) => [r.threadId, r.working, r.item]),
    [["thread:subagent:a", true, "a"]],
  );
  // Progress on a running subagent changes nothing worth a look.
  items = [said("m"), { ...a, updatedAt: "2026-12-18T05:01:00.000Z" }];
  assert.deepEqual(look(rec, items, watch), { added: 0, moved: false });
  assert.equal(rec.rev, 1);
  // The same item changed where it is, as a store that edits in place would.
  a.status = "completed";
  a.updatedAt = "2026-12-18T05:02:00.000Z";
  items = [said("m"), a, kid("b")];
  assert.deepEqual(look(rec, items, watch), { added: 0, moved: true });
  assert.deepEqual(
    rec.subs.map((r) => [r.item, r.stamp]),
    [
      ["a", "completed 2026-12-18T05:02:00.000Z"],
      ["b", "completed 2026-12-18T05:00:00.000Z"],
    ],
  );
  assert.deepEqual(look(rec, items, watch), { added: 0, moved: false });
  // Sent more work, a thread gets another item and moves to the end.
  items = [...items, kid("a2", { childThreadId: "thread:subagent:a" })];
  assert.deepEqual(look(rec, items, watch), { added: 0, moved: true });
  assert.deepEqual(
    rec.subs.map((r) => r.item),
    ["b", "a2"],
  );

  // A record read whole keeps subagents that are no longer loaded.
  const whole = fill(record(), items, "env-a", names);
  look(whole, items.slice(3), watching(true));
  assert.deepEqual(
    whole.subs.map((r) => r.item),
    ["b", "a2"],
  );

  const refs = [];
  const one = { key: "k", item: "1", stamp: "working", title: "One" };
  assert.equal(place(refs, one), true);
  assert.equal(place(refs, { ...one }), false);
  assert.equal(place(refs, { ...one, stamp: "completed 5" }), true);
  assert.equal(
    place(refs, { key: "j", item: "2", stamp: "", title: "" }),
    true,
  );
  assert.equal(place(refs, { ...one, item: "3" }), true);
  assert.deepEqual(
    refs.map((r) => r.item),
    ["2", "3"],
  );
});

test("whatever a thread does, a whole record has all of it", () => {
  // The same sequence each run.
  let state = 7;
  const rand = (n) => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return (((t ^ (t >>> 14)) >>> 0) % n) | 0;
  };
  let reads = 0;
  for (let round = 0; round < 150; round++) {
    const failed = new Set();
    let thread = [];
    let next = 0;
    let start = 0;
    const rec = record();
    let watch = watching();
    const working = () => thread.findIndex((item) => item.status === "running");
    const truth = () =>
      thread
        .filter((item) => item.status !== "running" && carries(item))
        .map((item) => item.id)
        .sort();
    for (let step = 0; step < 120; step++) {
      const roll = rand(20);
      if (roll < 6) thread = [...thread, said("m" + next++)];
      else if (roll < 10) {
        const item = decided("d" + next++, ["running", "completed", "failed"][rand(3)]);
        if (item.status === "failed") failed.add(item.id);
        thread = [...thread, item];
      }
      else if (roll < 12)
        thread = [
          ...thread,
          built("b" + next++, rand(2) ? "running" : "failed"),
        ];
      else if (roll < 14) {
        const at = working();
        if (at >= 0)
          thread = thread.map((item, i) =>
            i === at ? { ...item, status: "completed" } : item,
          );
      } else if (roll < 15)
        thread = [...thread, own(sub("s" + next++, { status: "running" }))];
      else if (roll < 17) {
        // Only the recent part stays loaded, never without what still runs.
        const at = working();
        start = rand(thread.length + 1);
        if (at >= 0) start = Math.min(start, at);
      } else if (roll < 18) watch = watching();
      else if (roll < 19 && working() < 0) {
        // Rolled back while nothing runs.
        thread = thread.slice(0, thread.length - rand(4));
        start = Math.min(start, thread.length);
      }
      const loaded = thread.slice(start);
      look(rec, loaded, watch);
      if (!rec.whole && rand(3) === 0) {
        reads++;
        fill(rec, thread, "env-a", names);
        watch = watching(true);
        look(rec, loaded, watch);
      }
      const seen = [...rec.sum.seen].sort();
      if (rec.whole)
        assert.deepEqual(seen, truth(), `round ${round} step ${step}`);
      // Whole or not, nothing loaded and finished is left out.
      for (const item of loaded)
        if (item.status !== "running" && carries(item))
          assert.ok(rec.sum.seen.has(item.id), `round ${round} step ${step}`);
      // A failed tb decision did not go through.
      const through = [...rec.sum.seen].filter((id) => !failed.has(id));
      assert.equal(rec.sum.decisions.length, through.length);
    }
  }
  assert.ok(reads > 100, "reads " + reads);
});

test("bundled skill reads require a successful command in this environment", () => {
  const item = cmd(1, "/bin/bash -lc 'tb skill delivery'", []);
  const result = summarize([
    item, item, cmd(2, "echo tb skill learn", []),
    { ...cmd(3, "tb skill learn", []), exitCode: 1 },
    cmd(4, "HOME=/tmp/test tb skill learn", []),
  ], names);
  assert.deepEqual([...result.skills], [["delivery", { reads: 1, calls: 0 }]]);
});

test("tb learn record respects explicit scope flags and accepts project-scoped default rows", () => {
  const projectRow = {
    key: "focus",
    scope: "proj-hash-abc123",
    rule: "Keep focus.",
    active: false,
  };
  const globalRow = {
    key: "focus",
    scope: "global",
    rule: "Global focus.",
    active: true,
  };

  // No --project or --global flag when default_scope is "project": matches project hash cleanly.
  const defaultProject = summarize(
    [cmd(1, 'tb learn record focus "Keep focus." --task t1', [projectRow])],
    names,
  );
  assert.deepEqual(
    [...defaultProject.learned],
    [["focus", { rule: "Keep focus.", active: false }]],
  );
  assert.equal(defaultProject.missing, 0);
  assert.equal(defaultProject.unverified.size, 0);
  assert.deepEqual(defaultProject.unread, { changes: 0, learned: 0 });

  // No explicit flag when both global and project rows exist: prefers matching rule / project row.
  const bothRows = summarize(
    [
      cmd(2, 'tb learn record focus "Keep focus." --task t2', [
        globalRow,
        projectRow,
      ]),
    ],
    names,
  );
  assert.deepEqual(
    [...bothRows.learned],
    [["focus", { rule: "Keep focus.", active: false }]],
  );
  assert.equal(bothRows.missing, 0);

  // Explicit --global matches global scope and ignores project-scoped row.
  const explicitGlobal = summarize(
    [
      cmd(3, 'tb learn record focus "Global focus." --global --task t3', [
        projectRow,
        globalRow,
      ]),
    ],
    names,
  );
  assert.deepEqual(
    [...explicitGlobal.learned],
    [["focus", { rule: "Global focus.", active: true }]],
  );
  assert.equal(explicitGlobal.missing, 0);

  // Explicit --global with only a project row returned is marked missing/unverified.
  const globalMismatch = summarize(
    [
      cmd(4, 'tb learn record focus "Global focus." --global --task t4', [
        projectRow,
      ]),
    ],
    names,
  );
  assert.equal(globalMismatch.learned.size, 0);
  assert.equal(globalMismatch.missing, 1);
  assert.deepEqual([...globalMismatch.unverified], ["focus"]);

  // Explicit --project with only a global row returned is marked missing/unverified.
  const projectMismatch = summarize(
    [
      cmd(5, 'tb learn record focus "Keep focus." --project --task t5', [
        globalRow,
      ]),
    ],
    names,
  );
  assert.equal(projectMismatch.learned.size, 0);
  assert.equal(projectMismatch.missing, 1);
  assert.deepEqual([...projectMismatch.unverified], ["focus"]);

  // Identical global and project rules without explicit flag picks the newest recorded observation id.
  const identicalGlobalNewer = summarize(
    [
      cmd(6, 'tb learn record focus "Same rule." --task t6', [
        { key: "focus", scope: "proj-abc", rule: "Same rule.", ids: "1", active: false },
        { key: "focus", scope: "global", rule: "Same rule.", ids: "2,5", active: true },
      ]),
    ],
    names,
  );
  assert.deepEqual(
    [...identicalGlobalNewer.learned],
    [["focus", { rule: "Same rule.", active: true }]],
  );

  // When identical-rule rows lack ids, falls back cleanly to the global row.
  const identicalNoIds = summarize(
    [
      cmd(7, 'tb learn record focus "Same rule." --task t7', [
        { key: "focus", scope: "proj-abc", rule: "Same rule.", active: false },
        { key: "focus", scope: "global", rule: "Same rule.", active: true },
      ]),
    ],
    names,
  );
  assert.deepEqual(
    [...identicalNoIds.learned],
    [["focus", { rule: "Same rule.", active: true }]],
  );
});

test("normalizes tb executable variants and strips global format flags", () => {
  const decision = {
    source: "preference:mobile",
    action: "changed",
    target: "ui",
    from: "a",
    to: "b",
    note: null,
    rule: "Check mobile.",
    status: "stored",
  };
  const listVariants = [
    "tb learn list",
    "tb --json learn list",
    "tb learn --json list",
    "tb --pretty learn list",
    "tb.cmd learn list",
    "tb.exe --json learn list",
    "~/.local/bin/tb --json learn list",
    "C:\\tinderbox\\bin\\tb.cmd --json learn list",
    "\"C:\\tinderbox\\bin\\tb.cmd\" learn --json list",
  ];
  const expectedList = summarize([cmd(1, "tb learn list", [rule])], names);
  for (const [i, input] of listVariants.entries()) {
    const actual = summarize([cmd(1, input, [rule])], names);
    assert.deepEqual(actual, expectedList, `variant ${i}: ${input}`);
  }

  // Format flags and executable variants on decision, applied, record, activity, and skill.
  const result = summarize(
    [
      cmd(
        1,
        "tb --json decision preference:mobile --changed ui --from a --to b",
        [decision],
      ),
      cmd(2, "tb.cmd --json learn --pretty applied mobile", [rule]),
      cmd(
        3,
        '~/.local/bin/tb --json learn --json record focus "Keep focus" --task t',
        [{ key: "focus", scope: "proj-1", rule: "Keep focus", active: true }],
      ),
      cmd(4, "tb.exe --json skill delivery", []),
      cmd(5, "tb --json learn activity", [
        { ...rule, key: "focus", event: "undo" },
      ]),
    ],
    names,
  );
  assert.equal(result.decisions.length, 1);
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.deepEqual(
    [...result.learned],
    [["focus", { rule: "Keep focus", active: true, change: "undo" }]],
  );
  assert.deepEqual([...result.skills], [["delivery", { reads: 1, calls: 0 }]]);
  assert.equal(result.missing, 0);
});

// Synthetic transcripts modeled on how each provider records tb runs.
const pretty = (rows) => JSON.stringify(rows, null, 2);
const crlf = (text) => text.replace(/\n/g, "\r\n");
const said_ = (code, text) =>
  `Command exited with code ${code}.\r\n\r\nCommand output:\r\n` + crlf(text);
// Antigravity: the shape it records, with its header and CRLF.
const antigravity = (id, input, output, exitCode = 0) => ({
  type: "command_execution",
  status: "completed",
  id,
  input,
  exitCode,
  output: said_(exitCode, output),
});
// Claude Code: no exit code on a command that finished.
const claude = (id, input, output) => ({
  type: "command_execution",
  status: "completed",
  id,
  input,
  output,
  completedAt: "2026-12-18T05:20:00.000Z",
});
const codex = (id, script, output, exitCode = 0) => ({
  ...cmd(id, "/bin/bash -lc " + script),
  output,
  exitCode,
});
const lesson = (key, text, fields) => ({
  key,
  scope: "global",
  rule: text,
  observations: 1,
  explicit: 1,
  ids: "7",
  checks: "judgment",
  active: true,
  ...fields,
});
const event = (name, key, text) => ({
  event: name,
  key,
  rule: text,
  active: true,
  observation_id: 7,
  scope: "global",
  created: "2026-12-18 05:00:00",
});
const quiet = (sum) => [sum.unread.changes, sum.unread.learned];

test("help is not an action, for any provider", () => {
  const usage =
    "usage: tb decision [-h]\n                   (--changed TARGET | --added TARGET)\n                   source\n\npositional arguments:\n  source  preference:KEY or skill:NAME\n";
  const result = summarize(
    [
      claude(1, "tb decision --help", usage),
      claude(2, "tb learn record --help", "usage: tb learn record [-h] --task TASK key rule\n"),
      claude(3, "grep -n x a.mjs | head; tb decision --help 2>&1 | head -30", "1: x\n" + usage),
      codex(4, "'tb learn applied -h'", "usage: tb learn applied [-h] key\n"),
      antigravity(5, "./bin/tb learn record --help && ./bin/tb --help", "usage: tb learn record\n"),
      cmd(6, "tb learn record focus 'Keep focus' --task t --help", [rule]),
      cmd(7, "tb skill --help"),
      cmd(8, "tb --json learn --help"),
    ],
    names,
  );
  assert.deepEqual(
    [result.missing, result.lookups, result.decisions.length, result.learned.size, result.applied.size, result.skills.size],
    [0, 0, 0, 0, 0, 0],
  );
  assert.deepEqual(quiet(result), [0, 0]);
});

test("writes whose output was piped or filtered are read from the pieces left, or worked out", () => {
  const visible = "Report every tb command.";
  const fragment = pretty([lesson("visibility", visible)])
    .split("\n")
    .slice(1, -1)
    .join("\n");
  const result = summarize(
    [
      // Claude Code: two decisions, each piped through grep.
      claude(
        1,
        `cd ~/x && tb decision skill:delivery --removed copy --what "repeated rows" --note "said once" | grep -E '"(status|repo)"'; tb decision preference:mobile --removed ui --what "refresh button" --note "not needed" | grep -E '"(status|repo)"'`,
        '    "repo": "o/r",\n    "status": "stored"\n    "repo": "o/r",\n    "status": "stored",\n\nShell cwd was reset to /x',
      ),
      // Codex: a history grep, then a record filtered down to one row.
      codex(
        2,
        `"cd /x; tb learn history | grep -iE 'share' |cut -c1-160; tb learn record visibility '${visible}' --explicit --task t --check 'chat' |grep -B1 -A8 '\\"key\\": \\"visibility\\"'; git status --short|wc -l"`,
        fragment + ",\n22\n",
      ),
      // Claude Code: activity cut by tail.
      claude(
        3,
        "tb learn activity | tail -c 300",
        pretty([event("applied", "focus", "Keep focus."), event("applied", "mobile", "Check mobile.")]).slice(-260),
      ),
      claude(4, "tb learn applied tone >/dev/null && echo ok", "ok"),
      // A list cut by head keeps its whole rows.
      cmd(5, "tb learn list | head -14"),
    ],
    names,
  );
  result.decisions.sort((a, b) => (a.source < b.source ? -1 : 1));
  assert.deepEqual(
    result.decisions.map((d) => [d.source, d.action, d.target, d.from, d.to, d.note, d.created]),
    [
      ["preference:mobile", "removed", "ui", "refresh button", null, "not needed", "2026-12-18 05:20:00"],
      ["skill:delivery", "removed", "copy", "repeated rows", null, "said once", "2026-12-18 05:20:00"],
    ],
  );
  assert.deepEqual([...result.learned], [["visibility", { rule: visible, active: true }]]);
  assert.deepEqual([...result.applied].sort(), ["mobile", "tone"]);
  assert.deepEqual(quiet(result), [0, 0]);

  const listed = cmd(6, "tb learn list | head -14");
  listed.output = pretty([rule, lesson("focus", "Keep focus."), lesson("tone", "Plain.")])
    .split("\n")
    .slice(0, 14)
    .join("\n");
  const cut = summarize([listed], names);
  assert.deepEqual([...cut.returned.keys()], ["mobile"]);
  assert.equal(cut.missing, 0);
});

test("several tb calls in one command each find their own result", () => {
  const generic = "Avoid generic tells.";
  const result = summarize(
    [
      // Claude Code: a record, then a tail of the thread's activity.
      claude(
        1,
        `tb learn record generic "${generic}" --task t --explicit --check "Review new UI" 2>&1; echo; tb learn activity 2>&1 | tail -20`,
        pretty([rule, lesson("generic", generic)]) +
          "\n\n" +
          pretty([event("applied", "mobile", "Check mobile."), event("recorded", "generic", generic)])
            .split("\n")
            .slice(-20)
            .join("\n"),
      ),
      // OpenCode: a list piped into a script, an unrelated array, then a record.
      {
        ...cmd(
          2,
          "tb learn list | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'; gh pr list --json number; tb learn record focus 'Keep focus.' --task t",
        ),
        output: "3\n" + pretty([{ number: 12 }]) + "\n" + pretty([rule, lesson("focus", "Keep focus.", { explicit: 0, active: false })]),
      },
      // Codex: an undo between two writes takes its own list.
      codex(
        3,
        "'tb learn undo 4; tb learn record tone Plain. --task t; tb decision preference:tone --chose copy --what plain'",
        pretty([rule]) +
          "\n" +
          pretty([rule, lesson("tone", "Plain.")]) +
          "\n" +
          pretty([{ source: "preference:tone", action: "chose", target: "copy", from: null, to: "plain", note: null, rule: "Plain." }]),
      ),
    ],
    names,
  );
  assert.deepEqual(
    [...result.learned],
    [
      ["generic", { rule: generic, active: true }],
      ["focus", { rule: "Keep focus.", active: false }],
      ["tone", { rule: "Plain.", active: true }],
    ],
  );
  assert.deepEqual([...result.applied].sort(), ["mobile", "tone"]);
  assert.equal(result.decisions.length, 1);
  assert.equal(result.lookups, 1);
  // Only the list piped into a script went unread.
  assert.equal(result.missing, 1);
  assert.deepEqual(quiet(result), [0, 0]);
});

test("Antigravity output cut in the middle keeps the whole rows on each side", () => {
  const rows = [rule, lesson("focus", "Keep focus."), lesson("tone", "Plain."), lesson("voice", "First person.")];
  const text = pretty(rows);
  const cut = text.slice(0, text.indexOf('"tone"') + 20) + "\n<truncated 2048 bytes>\n" + text.slice(text.indexOf('"voice"') - 10);
  const head = "[Earlier output truncated]\n\n" + text.slice(text.lastIndexOf("  {", text.indexOf('"tone"')));
  const result = summarize(
    [
      antigravity("a1", "tb learn record voice 'First person.' --task t --explicit", cut),
      antigravity("a2", "tb learn list", head),
      antigravity("a3", 'tb learn list', "The tool's output was truncated due to its size.\n"),
    ],
    names,
  );
  assert.deepEqual([...result.learned], [["voice", { rule: "First person.", active: true }]]);
  assert.deepEqual([...result.returned.keys()], ["tone", "voice"]);
  assert.equal(result.lookups, 2);
  assert.equal(result.missing, 1);
  assert.deepEqual(quiet(result), [0, 0]);
});

test("Codex runs through bash wrappers, variables and Python scripts", () => {
  const visible = "Report every tb command.";
  const repr = (rows) =>
    "[" +
    rows
      .map(
        (r) =>
          "{" +
          Object.entries(r)
            .map(([k, v]) => `'${k}': ${v === true ? "True" : v === false ? "False" : v == null ? "None" : typeof v === "number" ? v : `'${v}'`}`)
            .join(", ") +
          "}",
      )
      .join(", ") +
    "]";
  const result = summarize(
    [
      // The quoting Codex uses for a script with a variable in it.
      codex(
        1,
        `"cd ~/x; set -eo pipefail\nrule='${visible}'\ntb learn record visibility \\""'$rule" --task v --explicit --check '"'User-visible activity' |python3 -c 'import json,sys; print([r for r in json.load(sys.stdin) if r[\\"key\\"]==\\"visibility\\"])'\nsleep 2\ntb learn list |python3 -c 'import json,sys;rows=json.load(sys.stdin);print(len(rows),[r[\\"key\\"] for r in rows])'"`,
        repr([lesson("visibility", visible)]) + "\n8 ['mobile', 'visibility']\n",
      ),
      // The variable is worked out even when the output is gone.
      codex(2, `"tone='Plain words.'; tb learn record tone \\"\\$tone\\" --task t --explicit >/dev/null"`, ""),
      codex(3, "'python3 bin/tb learn applied mobile'", pretty([rule])),
      codex(4, "'TB_CLIENT=codex ./bin/tb.cmd --json decision skill:delivery --chose workflow --what=worktree'", ""),
    ],
    names,
  );
  assert.deepEqual(
    [...result.learned],
    [
      ["visibility", { rule: visible, active: true }],
      ["tone", { rule: "Plain words.", active: true }],
    ],
  );
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.deepEqual(result.decisions.map((d) => [d.source, d.to]), [["skill:delivery", "worktree"]]);
  assert.equal(result.lookups, 1);
  assert.deepEqual(quiet(result), [0, 0]);
});

test("a failed write is never shown as done", () => {
  const result = summarize(
    [
      // Antigravity: tb refused it and exited 1.
      antigravity(
        1,
        "tb learn record mobile 'Other rule.' --task t",
        '{"ok": false, "error": "Reuse the exact existing rule for a repeat. Undo conflicting records first."}\n',
        1,
      ),
      // Claude Code: argparse rejected it.
      claude(
        2,
        'tb learn record focus "Keep focus."',
        "usage: tb learn record [-h] --task TASK key rule\ntb learn record: error: the following arguments are required: --task\n",
      ),
      // The command looked fine, but tb's own error names it.
      claude(
        3,
        "tb decision skill:delivery --chose workflow --what x --bogus 2>&1 | tail -3; tb decision $(echo skill:learn) --chose copy --what y 2>&1 | tail -2",
        "tb decision: error: unrecognized arguments: --bogus\ntb decision: error: one of the arguments is required\n",
      ),
      // A failed exit from the last command.
      { ...cmd(5, "tb decision skill:delivery --added check --what z"), exitCode: 1 },
      { ...cmd(6, 'tb learn record voice "First person." --task t'), exitCode: 2 },
      // tb was not there to run.
      { ...cmd(7, "tb learn applied mobile"), output: "bash: tb: command not found\n", exitCode: 127 },
      // tb would refuse these arguments.
      cmd(9, "tb decision preference:mobile --changed ui --to teal"),
      cmd(10, "tb decision skill:unknown --chose x --what y"),
      cmd(11, "tb learn record Bad_Key 'Rule.' --task t"),
      cmd(12, "tb decision preference:mobile --declined ui --what x"),
      // Claude Code marks a failed command as failed.
      { ...claude(13, "tb learn applied mobile", "Error: Exit code 1\n"), status: "failed" },
    ],
    names,
  );
  const crashed = summarize(
    [{ ...cmd(4, 'tb learn record tone "Plain." --task t'), output: "Traceback (most recent call last):\n  File x\nKeyError: 'tone'\n", exitCode: 1 }],
    names,
  );
  const errored = summarize(
    [{ ...cmd(8, "tb learn applied mobile 2>&1 | tail -1"), output: '{"ok": false, "error": "Expected exactly one active preference for this key"}\n' }],
    names,
  );
  for (const sum of [crashed, errored]) {
    assert.deepEqual([sum.learned.size, sum.applied.size, ...quiet(sum)], [0, 0, 0, 0]);
  }
  assert.deepEqual([result.learned.size, result.applied.size, result.decisions.length], [0, 0, 0]);
  assert.deepEqual(quiet(result), [0, 0]);
  // Without the error, nothing is against it: worked out.
  assert.equal(summarize([cmd(8, "tb learn applied mobile 2>&1 | tail -1")], names).applied.has("mobile"), true);
});

test("a write with doubt about it is unread, not done", () => {
  const result = summarize(
    [
      // A later command failed: the record may or may not have run.
      { ...cmd(1, "tb learn record focus 'Keep focus.' --task t; npm test"), exitCode: 1 },
      // Its script crashed reading the output.
      cmd(2, "tb decision skill:delivery --chose copy --what x | python3 -c 'import json'"),
      // What it printed names the key, but not as written.
      cmd(3, "tb learn record mobile 'New rule.' --task t", [rule]),
    ],
    names,
  );
  const crash = summarize(
    [{ ...cmd(2, "tb decision skill:delivery --chose copy --what x | python3 -c 'import json'"), output: "Traceback (most recent call last):\n  File \"<string>\"\nValueError\n" }],
    names,
  );
  assert.deepEqual(quiet(crash), [1, 0]);
  assert.equal(crash.decisions.length, 0);
  assert.deepEqual([...result.unverified].sort(), ["focus", "mobile"]);
  assert.equal(result.learned.size, 0);
  assert.deepEqual(result.unread.learned, 2);
});

test("an unread lookup is never a warning", () => {
  const result = summarize(
    [
      cmd(1, "tb learn list | wc -l"),
      antigravity(2, "tb learn list", "", 0),
      claude(3, "tb learn activity", "Output too large (32KB). Full output saved to: /x"),
    ],
    names,
  );
  assert.deepEqual([result.lookups, result.missing, ...quiet(result)], [2, 3, 0, 0]);
});

test("skill reads and calls look the same across providers", () => {
  const tool = (id, toolName, input, output) => ({ type: "dynamic_tool", status: "completed", id, toolName, input, output });
  const result = summarize(
    [
      tool("cc1", "Skill", { skill: "tinderbox:delivery" }, { success: true, commandName: "tinderbox:delivery" }),
      tool("cc2", "Read", { file_path: "/x/.claude/skills/learn/SKILL.md" }),
      tool("cc3", "Read", { file_path: "/x/skills/learn/SKILL.md" }, { success: false }),
      tool("ag1", "Read", { Path: "/x/skills/delivery/SKILL.md", path: "/x/skills/delivery/SKILL.md" }),
      tool("oc1", "skill", { id: "learn" }),
      tool("oc2", "read", { path: "/x/skills/delivery/SKILL.md" }),
      codex("cx1", "'sed -n 1,200p ~/.agents/skills/learn/SKILL.md'", "---\nname: learn\n"),
      codex("cx2", "\"cat > notes.md <<'EOF'\ncat skills/learn/SKILL.md\nEOF\ncat ~/.agents/skills/delivery/SKILL.md | head -80\"", "---"),
      codex("cx3", "'tb skill tinderbox:delivery'", "---"),
      // A shell some providers report as a tool.
      tool("sh1", "bash", { command: "tb learn applied mobile" }, { output: pretty([rule]), exitCode: 0 }),
      tool("sh2", "run_command", { command: ["tb", "learn", "list"] }, { stdout: pretty([rule]) }),
      // Writing a skill file is not reading it.
      cmd("w1", "cat > skills/learn/SKILL.md <<'EOF'\n# Learn\nEOF"),
    ],
    names,
  );
  assert.deepEqual(Object.fromEntries(result.skills), {
    "tinderbox:delivery": { reads: 1, calls: 1 },
    learn: { reads: 2, calls: 1 },
    delivery: { reads: 3, calls: 0 },
  });
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.equal(result.lookups, 1);
  assert.equal(carries({ type: "dynamic_tool", toolName: "bash", input: { command: "tb learn list" } }), true);
  assert.equal(carries({ type: "dynamic_tool", toolName: "bash", input: { command: "ls" } }), false);
});

test("tb runs exported to another home or thread stay out, wherever they are set", () => {
  const result = summarize(
    [
      codex(1, "'mkdir -p v3; cd v3; export HOME=$(mktemp -d); for t in a b;do tb learn record first \"Lead.\" --task $t --explicit;done'", ""),
      cmd(2, "unset T3CODE_THREAD_ID; tb decision skill:delivery --chose x --what y"),
      cmd(3, "env -u T3CODE_THREAD_ID tb learn applied mobile"),
      cmd(4, "TINDERBOX_DATABASE_URL=x; tb learn applied mobile"),
      // Reading the variable is not changing it.
      cmd(5, 'if [ -n "$T3CODE_THREAD_ID" ]; then tb learn applied mobile; fi', [rule]),
    ],
    names,
  );
  assert.deepEqual([result.learned.size, result.decisions.length, ...quiet(result)], [0, 0, 0, 0]);
  assert.deepEqual([...result.applied], ["mobile"]);
});

test("an item that changes after it finished is read again, once", () => {
  const sum = blank();
  const early = { ...cmd("x", "tb decision skill:delivery --added check --what x"), output: "" };
  assert.equal(fold(sum, [early], names), 1);
  // Nothing against it yet: worked out from the command.
  assert.deepEqual(sum.decisions.map((d) => d.to), ["x"]);
  assert.equal(fold(sum, [early, { ...early }], names), 0);
  // Its output lands: tb refused it after all.
  const late = { ...early, output: '{"ok": false, "error": "delivery is not a tinderbox skill"}', exitCode: 1 };
  assert.equal(fold(sum, [late], names), 1);
  assert.deepEqual([sum.decisions.length, ...quiet(sum)], [0, 0, 0]);
  // A new signature that reads the same changes nothing.
  assert.equal(fold(sum, [{ ...late, output: late.output + "\n" }], names), 0);
  // The same id twice in one read: the later one stands, in the first place.
  const both = summarize([cmd("b", "tb learn list", [rule]), early, late], names);
  assert.deepEqual([both.decisions.length, both.lookups, [...both.parts.keys()]], [0, 1, ["b", "x"]]);
  assert.deepEqual(summarize([late, early], names).decisions.length, 1);
});

test("a watch notices a finished command whose output lands later", () => {
  const rec = record();
  const watch = watching();
  const write = own({ ...cmd("w", 'tb learn record focus "Keep focus." --task t'), output: "" });
  let items = [said("m"), write];
  assert.equal(look(rec, items, watch).added, 1);
  assert.deepEqual([...rec.sum.learned], [["focus", { rule: "Keep focus.", active: false }]]);
  const rev = rec.rev;
  // Looked at again with nothing new: nothing is done.
  assert.equal(look(rec, items, watch).added, 0);
  assert.equal(rec.rev, rev);
  // A new object with the output.
  items = [said("m"), { ...write, output: pretty([lesson("focus", "Keep focus.")]) }];
  assert.equal(look(rec, items, watch).added, 1);
  assert.deepEqual([...rec.sum.learned], [["focus", { rule: "Keep focus.", active: true }]]);
  assert.equal(rec.rev, rev + 1);
  // The same object changed in place, as a store that edits in place would.
  items[1].output = '{"ok": false, "error": "Use a short, stable lowercase key"}';
  items[1].exitCode = 1;
  assert.equal(look(rec, items, watch).added, 1);
  assert.equal(rec.sum.learned.size, 0);
  assert.deepEqual(rec.sum, summarize(items, names));
});

test("a record kept from before items were kept apart only takes new items", () => {
  const old = blank();
  delete old.parts;
  old.seen.add("x");
  old.decisions.push({ source: "skill:delivery", action: "added", target: "check", from: null, to: "x", note: null });
  const late = { ...cmd("x", "tb decision skill:delivery --added check --what x"), output: '{"ok": false, "error": "no"}' };
  assert.equal(fold(old, [late, decided("y")], names), 1);
  assert.deepEqual(targets(old), ["x", "y"]);
});

test("a command split over lines with backslashes reads as one", () => {
  const result = summarize(
    [
      claude(1, 'tb learn record focus \\\n  "Keep focus." \\\n  --task t --explicit', pretty([lesson("focus", "Keep focus.")])),
      codex(2, '"tb learn applied \\\\\n  mobile"', pretty([rule])),
      antigravity(3, "tb decision skill:delivery \\\n  --chose copy --what plain", ""),
    ],
    names,
  );
  assert.deepEqual([...result.learned], [["focus", { rule: "Keep focus.", active: true }]]);
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.deepEqual(result.decisions.map((d) => d.to), ["plain"]);
});

test("options take their values the way argparse does", () => {
  const result = summarize(
    [
      // A value that looks like an option is not taken as one: argparse fails.
      cmd(1, 'tb learn record focus "Keep focus." --task --explicit'),
      cmd(2, "tb decision skill:delivery --chose copy --what -x"),
      // --p could be --project or --pretty: argparse fails.
      cmd(3, 'tb learn record tone "Plain." --task t --p'),
    ],
    names,
  );
  assert.deepEqual([result.learned.size, result.decisions.length, ...quiet(result)], [0, 0, 0, 0]);
  const fine = summarize(
    [
      // Text with a space in it is a value even when it starts with a dash.
      cmd(4, 'tb learn record voice "- first person" --task t'),
      cmd(5, 'tb decision skill:delivery --chose copy --what "- plain words"'),
      // Prefixes of --json and --pretty, anywhere.
      cmd(6, 'tb learn record focus "Keep focus." --task t --j'),
      cmd(7, "tb --j learn applied mobile --pre"),
    ],
    names,
  );
  assert.deepEqual([...fine.learned.keys()], ["voice", "focus"]);
  assert.deepEqual(fine.decisions.map((d) => d.to), ["- plain words"]);
  assert.deepEqual([...fine.applied], ["mobile"]);
});

test("a command whose output went to a file takes no other command's result", () => {
  const tone = lesson("tone", "Plain.");
  const result = summarize(
    [cmd(1, "tb learn list; tb learn applied mobile >/dev/null"), cmd(2, "tb learn applied tone > /tmp/x")].map((item, n) => ({
      ...item,
      output: n ? '{"ok": false, "error": "Expected exactly one active preference for this key"}\n' : pretty([rule, tone]),
    })),
    names,
  );
  assert.deepEqual([...result.returned.keys()], ["mobile", "tone"]);
  assert.equal(result.missing, 0);
  // Its errors still reach the transcript on stderr.
  assert.deepEqual([...result.applied], ["mobile"]);
});

test("a cancelled run wrote nothing", () => {
  const result = summarize(
    [{ ...cmd(1, "tb learn applied mobile 2>&1 | tail -1"), output: '{"ok": false, "cancelled": true}\n' }],
    names,
  );
  assert.deepEqual([result.applied.size, ...quiet(result)], [0, 0, 0]);
});

test("a list Antigravity cut in the middle keeps the rows after the cut", () => {
  const rows = Array.from({ length: 12 }, (_, i) => lesson("k" + i, "Rule number " + i + "."));
  const text = crlf(pretty(rows));
  const at = text.indexOf('"k3"') + 12;
  const to = text.indexOf('"k7"') + 20;
  const output =
    "Command exited with code 0.\r\n\r\nCommand output:\r\n" +
    text.slice(0, at) +
    `\n<truncated ${to - at} bytes>\n` +
    text.slice(to);
  const result = summarize([{ ...cmd(1, "tb learn list"), output }], names);
  assert.deepEqual([...result.returned.keys()], ["k0", "k1", "k2", "k8", "k9", "k10", "k11"]);
  assert.equal(result.missing, 0);
  // Two arrays either side of a cut stay apart.
  const two = pretty([rule]) + "\n<truncated 10 bytes>\n" + pretty([lesson("focus", "Keep focus.", { active: false })]);
  const apart = summarize([{ ...cmd(2, 'tb learn list; tb learn record focus "Keep focus." --task t'), output: two }], names);
  assert.deepEqual([...apart.returned.keys()], ["mobile"]);
  assert.deepEqual([...apart.learned], [["focus", { rule: "Keep focus.", active: false }]]);
  // Even when both were cut.
  const cut = pretty([rule, lesson("tone", "Plain.")]).slice(0, -30) + "\n<truncated 10 bytes>\n" + pretty([lesson("voice", "First.", { active: false }), rule]).slice(0, -20);
  const both = summarize([{ ...cmd(3, "tb learn list; tb learn history"), output: cut }], names);
  assert.deepEqual([...both.returned.keys()], ["mobile"]);
});

test("output and scripts built to be slow are read quickly", () => {
  const slow = [
    "[\n".repeat(30000),
    "[".repeat(30000),
    '{"a": \n'.repeat(8000),
    "[{".repeat(15000),
  ];
  let vars = "";
  for (let i = 0; vars.length < 60000; i++) vars += `a${i}=1;x;`;
  for (const output of slow) {
    const started = performance.now();
    summarize([{ ...cmd(1, "tb learn list"), output }], names);
    assert.ok(performance.now() - started < 500, output.slice(0, 8));
  }
  const started = performance.now();
  summarize([{ ...cmd(2, vars + "tb learn list"), output: "" }], names);
  assert.ok(performance.now() - started < 500);
});

test("a record stops being whole when nothing finished is loaded any more", () => {
  const rec = record();
  fill(rec, [], "env-a", names);
  let watch = watching(true);
  look(rec, [decided("d0")], watch);
  assert.equal(rec.whole, true);
  // Rolled back past everything it took in.
  look(rec, [], watch);
  assert.equal(rec.whole, false);
  // Read again whole, a part with nothing finished in it is trusted.
  fill(rec, [], "env-a", names);
  watch = watching(true);
  look(rec, [decided("r", "running")], watch);
  assert.equal(rec.whole, true);
});

test("a failed item shows only the writes tb confirmed for them", () => {
  const failed = (item) => ({ ...item, status: "failed" });
  const result = summarize(
    [
      // Codex: the record went through, then the tests failed.
      failed(codex(1, `'tb learn record focus "Keep focus." --task t --explicit; npm test'`, pretty([rule, lesson("focus", "Keep focus.")]) + "\n1 failing\n", 1)),
      // Antigravity: the same, with its header.
      failed(antigravity(2, "tb learn applied mobile && npm test", pretty([rule]) + "\n1 failing\n", 1)),
      // Claude Code: a decision, then a failing build.
      failed(claude(3, "tb decision skill:delivery --chose copy --what plain; npm run build", "Error: Exit code 2\n" + pretty([{ source: "skill:delivery", action: "chose", target: "copy", from: null, to: "plain", note: null, rule: null }]) + "\nbuild failed\n")),
    ],
    names,
  );
  assert.deepEqual([...result.learned], [["focus", { rule: "Keep focus.", active: true }]]);
  assert.deepEqual([...result.applied], ["mobile"]);
  assert.deepEqual(result.decisions.map((d) => d.to), ["plain"]);
  assert.deepEqual([result.lookups, result.missing, ...quiet(result)], [0, 0, 0, 0]);

  const none = summarize(
    [
      // argparse rejected the decision.
      failed(claude(4, "tb decision skill:delivery --chose", "Error: Exit code 2\nusage: tb decision [-h]\ntb decision: error: argument --chose: expected one argument\n")),
      // Its output was piped away, then something failed.
      failed(codex(5, `'tb learn record tone "Plain." --task t | tail -0; npm test'`, "1 failing\n", 1)),
      failed(antigravity(6, "tb decision skill:delivery --chose copy --what x >/dev/null; false", "", 1)),
      // Nothing printed: never worked out from the command.
      failed(codex(7, "'tb learn applied mobile; npm test'", "1 failing\n", 1)),
      // tb was the failing part, whatever it printed.
      failed(codex(8, "'tb learn applied mobile'", pretty([rule]), 1)),
      // A lookup in a failed item is not counted.
      failed(codex(9, "'tb learn list; npm test'", pretty([rule]), 1)),
      // tb's own error names it.
      failed(claude(10, "tb learn record focus 'Other.' --task t; npm test", "Error: Exit code 1\n" + '{"ok": false, "error": "Reuse the exact existing rule for a repeat."}\n')),
    ],
    names,
  );
  assert.deepEqual(
    [none.learned.size, none.applied.size, none.decisions.length, none.returned.size, none.lookups, none.missing, none.unverified.size, ...quiet(none)],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
  );
});

test("a skill read in a failed item counts only when another command failed", () => {
  const failed = (id, script) => ({ ...codex(id, script, "---\n", 1), status: "failed" });
  const result = summarize(
    [
      failed(1, "'cat skills/delivery/SKILL.md; npm test'"),
      failed(2, "'tb skill learn\nnpm test'"),
      // The read may have been what failed.
      failed(3, "'npm test; cat skills/learn/SKILL.md'"),
      failed(4, "'cat skills/learn/SKILL.md && npm test'"),
      failed(5, "'npm ci && cat skills/learn/SKILL.md; npm test'"),
      failed(6, "'set -e; cat skills/learn/SKILL.md; npm test'"),
      failed(7, "'cat skills/learn/SKILL.md | head; npm test'"),
      { ...failed(8, "-elc 'cat skills/learn/SKILL.md; npm test'"), input: "/bin/bash -elc 'cat skills/learn/SKILL.md; npm test'" },
      { type: "dynamic_tool", status: "failed", id: 9, toolName: "Read", input: { file_path: "/x/skills/learn/SKILL.md" } },
    ],
    names,
  );
  assert.deepEqual(Object.fromEntries(result.skills), {
    delivery: { reads: 1, calls: 0 },
    learn: { reads: 1, calls: 0 },
  });
});

test("a watch reads a command once it fails, and not while it runs", () => {
  const rec = record();
  const watch = watching();
  const write = own({ ...cmd("w", `tb learn record focus "Keep focus." --task t; npm test`), status: "running", output: "" });
  let items = [said("m"), write];
  assert.equal(look(rec, items, watch).added, 0);
  // Output streams in while it runs: nothing is read.
  items = [said("m"), { ...write, output: pretty([lesson("focus", "Keep focus.")]) }];
  assert.equal(look(rec, items, watch).added, 0);
  assert.equal(rec.sum.seen.size, 0);
  items = [said("m"), { ...items[1], status: "failed", exitCode: 1, output: items[1].output + "\n1 failing\n" }];
  assert.equal(look(rec, items, watch).added, 1);
  assert.deepEqual([...rec.sum.learned], [["focus", { rule: "Keep focus.", active: true }]]);
  assert.equal(look(rec, items, watch).added, 0);
  assert.equal(carries(items[1]), true);
  assert.deepEqual(rec.sum, summarize(items, names));
});
