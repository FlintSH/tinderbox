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
