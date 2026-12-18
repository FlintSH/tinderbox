// Parse simple shell sequences without evaluating them. Ignore quoted examples,
// heredocs and control structures. A pipeline can hide a command's result.
function commands(input) {
  const text = input.trim();
  const shell = text.match(
    /^(?:\S*\/)?(?:bash|sh|zsh|fish)\s+-l?c\s+(['"])([\s\S]*)\1$/,
  );
  const src = shell ? shell[2] : text;
  if (src.includes("<<") || src.length > 65536) return [];
  const result = [];
  let quote = "",
    word = "",
    args = [];
  function flush() {
    if (word) args.push(word);
    word = "";
  }
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\\" && quote !== "'") {
      word += src[++i] ?? "";
      continue;
    }
    if (quote) {
      if (c === quote) quote = "";
      else word += c;
      continue;
    }
    if (c === "'" || c === '"' || c === "`") {
      quote = c;
      continue;
    }
    if (c === "#" && !word) {
      while (i < src.length && src[i] !== "\n") i++;
      i--;
      continue;
    }
    if (";&|\n".includes(c)) {
      flush();
      if (args.length) result.push(args);
      args = [];
      continue;
    }
    if (/\s/.test(c)) flush();
    else word += c;
  }
  if (quote) return [];
  flush();
  if (args.length) result.push(args);
  return result.map(command).filter((args) => args.length);
}

// Drop what runs before the command itself: shell keywords from if, while and
// for, a leading time or env, and VAR=value assignments.
const PREFIX = new Set([
  "if",
  "then",
  "else",
  "elif",
  "while",
  "until",
  "do",
  "!",
  "{",
  "(",
  "time",
  "env",
  "command",
  "exec",
  "nohup",
]);
function command(args) {
  let i = 0;
  const env = [];
  while (i < args.length) {
    const assignment = /^([A-Za-z_]\w*)=/.exec(args[i]);
    if (assignment) env.push(assignment[1]);
    else if (!PREFIX.has(args[i])) break;
    i++;
  }
  const rest = args.slice(i);
  rest.env = env;
  return rest;
}

// A tb run that points at another home, store or thread is a test or a
// look elsewhere, not this thread's activity.
const ELSEWHERE =
  /^(HOME|XDG_\w+|T3CODE_THREAD_ID|T3CODE_HOME|OPENCODE_SESSION_ID|TINDERBOX_\w+)$/;

// Antigravity reports "Command exited with code N." and "Command output:"
// ahead of the output, with CRLF line ends from its terminal.
function plain(output) {
  if (typeof output !== "string") return output;
  return output
    .replace(/\r\n?/g, "\n")
    .replace(/^Command exited with code \d+\.\n+(?:Command output:\n)?/, "");
}

const DECISION_SOURCE = /^(preference|skill):[a-z0-9][a-z0-9-]{1,63}$/;

function decisionRow(r) {
  const text = (v) => v == null || (typeof v === "string" && v.length <= 120);
  return (
    typeof r?.source === "string" &&
    DECISION_SOURCE.test(r.source) &&
    typeof r.action === "string" &&
    typeof r.target === "string" &&
    text(r.from) &&
    text(r.to) &&
    text(r.note) &&
    (r.rule == null || (typeof r.rule === "string" && r.rule.length <= 400))
  );
}

// Tinderbox emits pretty JSON. Recover complete arrays from mixed command
// output only when all entries match the lesson schema.
function collections(output) {
  if (typeof output !== "string" || output.length > 2_000_000) return [];
  const result = [];
  for (const [match] of output.matchAll(
    /^\[(?:[^\n]*\]|\s*\n[\s\S]*?^\])\s*$/gm,
  )) {
    try {
      const rows = JSON.parse(match);
      if (
        Array.isArray(rows) &&
        (rows.every(
          (r) =>
            typeof r?.key === "string" &&
            typeof r.active === "boolean" &&
            typeof r.rule === "string" &&
            r.rule.length <= 400,
        ) ||
          (rows.length === 1 && decisionRow(rows[0])))
      )
        result.push(rows);
    } catch {
      /* Incomplete or unrelated output. */
    }
  }
  return result;
}

export function summarize(items, names) {
  const seen = new Set(),
    skills = new Map(),
    learned = new Map(),
    returned = new Map();
  const applied = new Set(),
    unverified = new Set(),
    decisions = [];
  let lookups = 0,
    missing = 0;
  // Unread writes matter to the reader; an unread lookup hides nothing shown.
  const unread = { changes: 0, learned: 0 };
  function skill(name, kind) {
    if (typeof name !== "string" || !names.has(name.split(":").at(-1))) return;
    const counts = skills.get(name) ?? { reads: 0, calls: 0 };
    counts[kind]++;
    skills.set(name, counts);
  }
  function read(path) {
    const match =
      typeof path === "string" &&
      path.match(/(?:^|[\\/])skills[\\/]([\w-]+)[\\/]SKILL\.md$/i);
    if (match) skill(match[1], "reads");
  }
  for (const item of items) {
    if (
      !item ||
      item.status !== "completed" ||
      seen.has(item.id) ||
      item.outputIndicatesFailure
    )
      continue;
    seen.add(item.id);
    if (item.type === "dynamic_tool") {
      if (item.output?.success === false) continue;
      const input = item.input;
      const tool = item.toolName?.toLowerCase();
      if (["read", "read_file", "view", "view_file"].includes(tool))
        read(
          input?.file_path ??
            input?.path ??
            input?.Path ??
            input?.AbsolutePath ??
            input?.filePath,
        );
      if (tool === "skill" || tool === "use_skill")
        skill(input?.skill ?? input?.name ?? input?.id, "calls");
      continue;
    }
    if (
      item.type !== "command_execution" ||
      (item.exitCode ?? 0) !== 0 ||
      typeof item.input !== "string" ||
      !/SKILL\.md|\btb\b/i.test(item.input)
    )
      continue;
    const actions = [];
    for (const segment of commands(item.input)) {
      const [path, ...args] = segment;
      const tool = path.split("/").at(-1);
      if (tool === "tb" && segment.env.some((name) => ELSEWHERE.test(name)))
        continue;
      if (
        [
          "cat",
          "head",
          "tail",
          "sed",
          "bat",
          "less",
          "more",
          "nl",
          "awk",
        ].includes(tool)
      )
        args.forEach(read);
      if (tool === "tb" && args[0] === "decision")
        actions.push(["decision", args[1]]);
      if (
        tool === "tb" &&
        args[0] === "learn" &&
        [
          "list",
          "record",
          "history",
          "undo",
          "restore",
          "activity",
          "applied",
        ].includes(args[1])
      )
        actions.push([args[1], args[2], args.includes("--project")]);
    }
    if (!actions.length) continue;
    const results = collections(plain(item.output));
    for (const [index, [action, key, project]] of actions.entries()) {
      const rows = results.length === actions.length ? results[index] : null;
      if (action === "decision") {
        const row = rows?.length === 1 && decisionRow(rows[0]) ? rows[0] : null;
        if (!row) {
          missing++;
          unread.changes++;
          continue;
        }
        decisions.push(row);
        const [kind, name] = row.source.split(":");
        if (kind === "preference") {
          applied.add(name);
          if (row.rule) returned.set(name, row.rule);
        }
      } else if (action === "activity") {
        if (!rows) {
          missing++;
          continue;
        }
        for (const row of rows) {
          if (row.event === "retrieved" || row.event === "applied")
            returned.set(row.key, row.rule);
          if (row.event === "applied") applied.add(row.key);
          if (row.event === "recorded")
            learned.set(row.key, { rule: row.rule, active: row.active });
          if (row.event === "undo" || row.event === "restore") {
            const entry = learned.get(row.key);
            if (entry) entry.change = row.event;
          }
        }
      } else if (action === "list") {
        lookups++;
        if (!rows) missing++;
        for (const row of rows ?? [])
          if (row.active) returned.set(row.key, row.rule);
      } else if (action === "applied") {
        const rule = rows?.find((r) => r.key === key && r.active);
        if (rule) {
          applied.add(key);
          returned.set(key, rule.rule);
        } else missing++;
      } else if (
        action === "record" &&
        /^[a-z0-9][a-z0-9-]{1,63}$/.test(key ?? "")
      ) {
        const row = rows?.find(
          (r) => r.key === key && (r.scope !== "global") === project,
        );
        if (row) learned.set(key, { rule: row.rule, active: row.active });
        else {
          unverified.add(key);
          missing++;
          unread.learned++;
        }
      }
    }
  }
  for (const key of learned.keys()) unverified.delete(key);
  return {
    skills,
    learned,
    returned,
    applied,
    decisions,
    lookups,
    missing,
    unread,
    unverified,
  };
}

// A subagent is one item in its parent thread, naming the thread it ran in:
// on the same machine, or on a linked one for a remote task. A thread that is
// sent more work gets an item per run, so the latest one stands for it.
const WORKING = new Set(["pending", "running", "waiting"]);

function instant(value) {
  if (value == null) return "";
  // T3 decodes times to objects in the app and keeps strings in its store.
  if (typeof value.epochMillis === "number") return String(value.epochMillis);
  return String(value);
}

export function subagents(items, environmentId) {
  const found = new Map();
  for (const item of items ?? []) {
    if (item?.type !== "subagent") continue;
    const remote = item.remoteChild?.threadId ? item.remoteChild : null;
    const environment = remote ? remote.environmentId : environmentId;
    const thread = remote ? remote.threadId : item.childThreadId;
    if (typeof thread !== "string" || typeof environment !== "string") continue;
    const key = environment + "\n" + thread;
    const working = WORKING.has(item.status);
    found.delete(key);
    found.set(key, {
      key,
      environmentId: environment,
      threadId: thread,
      title: String(item.title || remote?.title || "").trim() || "Subagent",
      machine:
        remote && environment !== environmentId
          ? remote.label || "another machine"
          : null,
      working,
      // Changes once the run settles, not with each progress update.
      stamp: working
        ? "working"
        : item.status + " " + instant(item.updatedAt ?? item.completedAt),
    });
  }
  return [...found.values()];
}

// The subagents to show for a thread: the ones it started, each followed by
// the ones that subagent started in turn, named by the path down to it. `seen`
// holds what was read from each subagent's thread. Past the limit, the most
// recent are kept and `skipped` counts the rest.
export function tree(refs, seen, { limit = 60, depth = 3, root } = {}) {
  const taken = new Set(root ? [root] : []);
  const groups = [];
  let count = 0;
  function walk(ref, path, machine, level, group) {
    if (taken.has(ref.key) || count >= limit) return;
    taken.add(ref.key);
    count++;
    const node = {
      ...ref,
      name: path ? path + " › " + ref.title : ref.title,
      machine: ref.machine ?? machine,
      entry: seen.get(ref.key) ?? null,
    };
    group.push(node);
    if (level < depth)
      for (const child of node.entry?.subs ?? [])
        walk(child, node.name, node.machine, level + 1, group);
  }
  let next = refs.length;
  while (next > 0 && count < limit) {
    const group = [];
    walk(refs[--next], "", null, 1, group);
    if (group.length) groups.push(group);
  }
  return { nodes: groups.reverse().flat(), total: refs.length, skipped: next };
}

// Changes that say the same thing are one change, made more than once.
const SAME = ["action", "target", "from", "to", "note"];
const order = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

// A thread at a glance: one entry for each preference and skill that it and
// its subagents drew on. `rows` changed something or were learned here, `used`
// were invoked or applied without a recorded change, `loaded` were only
// returned by a lookup. `agents` are the subagents read so far, by name; each
// entry lists the ones behind it.
export function overview(own, agents = []) {
  const entries = new Map();
  const unread = { changes: 0, learned: 0 };
  let changes = 0;
  function entry(kind, name) {
    const id = kind + ":" + name;
    if (!entries.has(id))
      entries.set(id, {
        id,
        kind,
        name,
        rule: null,
        changes: [],
        total: 0,
        learned: null,
        uses: [],
        applied: [],
        agents: [],
      });
    return entries.get(id);
  }
  for (const { name: by = null, summary } of [{ summary: own }, ...agents]) {
    unread.changes += summary.unread.changes;
    unread.learned += summary.unread.learned;
    for (const decision of summary.decisions) {
      const [kind, name] = decision.source.split(":");
      const item = entry(kind, name);
      item.rule ??= decision.rule ?? null;
      item.total++;
      changes++;
      const created = decision.created ?? "";
      const same = item.changes.find((change) =>
        SAME.every((f) => change[f] === (decision[f] ?? null)),
      );
      if (same) {
        if (by && !same.by.includes(by)) same.by.push(by);
        if (!by) same.own = true;
        if (created > same.created) same.created = created;
        continue;
      }
      const change = { created, by: by ? [by] : [], own: !by };
      for (const field of SAME) change[field] = decision[field] ?? null;
      item.changes.push(change);
    }
    for (const [skill, { calls, reads }] of summary.skills) {
      // A skill can be named with or without its plugin.
      const item = entry("skill", skill.split(":").at(-1));
      const use = item.uses.find((u) => u.by === by);
      if (use) {
        use.calls += calls;
        use.reads += reads;
      } else item.uses.push({ by, calls, reads });
    }
    for (const [key, rule] of summary.returned)
      entry("preference", key).rule ??= rule ?? null;
    for (const key of summary.applied)
      entry("preference", key).applied.push(by);
    for (const [key, { rule, active, change }] of summary.learned) {
      const item = entry("preference", key);
      item.learned ??= { active, change: change ?? null, by };
      item.rule ??= rule ?? null;
    }
  }
  const rows = [];
  const used = [];
  const loaded = [];
  for (const item of entries.values()) {
    item.changes.sort((a, b) => order(a.created, b.created));
    // The subagents behind what the entry shows.
    const behind = (names) => [...new Set(names.filter(Boolean))];
    if (item.total || item.learned) {
      item.agents = behind([
        ...item.changes.flatMap((change) => change.by),
        item.learned?.by,
      ]);
      rows.push(item);
    } else if (item.uses.length || item.applied.length) {
      item.agents = behind([
        ...item.uses.map((use) => use.by),
        ...item.applied,
      ]);
      used.push(item);
    } else loaded.push(item);
  }
  // In the order each first changed something; what was only learned is last.
  const first = (item) => item.changes[0]?.created ?? "￿";
  rows.sort((a, b) => order(first(a), first(b)));
  // Skills, then preferences, each with the thread's own first.
  const rank = (item) =>
    (item.kind === "skill" ? 0 : 2) + (item.agents.length ? 1 : 0);
  used.sort((a, b) => rank(a) - rank(b));
  const all = [...entries.values()];
  return {
    rows,
    used,
    loaded,
    changes,
    unread,
    skills: all.filter((item) => item.kind === "skill").length,
    learned: all.filter((item) => item.learned).length,
    preferences: all.filter((item) => item.kind === "preference").length,
  };
}
