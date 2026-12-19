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
      const next = src[i + 1];
      const escapes =
        quote === '"'
          ? next != null && '"\\$`\n'.includes(next)
          : next != null && /[\s'"`\\;&|<>()$#]/.test(next);
      word += escapes ? src[++i] : c;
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

const READS = new Set(["read", "read_file", "view", "view_file"]);
const CALLS = new Set(["skill", "use_skill"]);

// Whether an item can carry tinderbox activity once it finishes: a skill or
// read tool, or a command that names tb or a skill file.
export function carries(item) {
  if (item?.type === "dynamic_tool") {
    const tool =
      typeof item.toolName === "string" ? item.toolName.toLowerCase() : "";
    return READS.has(tool) || CALLS.has(tool);
  }
  return (
    item?.type === "command_execution" &&
    typeof item.input === "string" &&
    /SKILL\.md|\btb\b/i.test(item.input)
  );
}

// The tinderbox activity of one thread, with nothing in it yet. `seen` holds
// the items already counted, so adding the same item again changes nothing.
export function blank() {
  return {
    seen: new Set(),
    skills: new Map(),
    learned: new Map(),
    returned: new Map(),
    applied: new Set(),
    decisions: [],
    lookups: 0,
    missing: 0,
    // Unread writes matter to the reader; an unread lookup hides nothing shown.
    unread: { changes: 0, learned: 0 },
    unverified: new Set(),
  };
}

const FORMAT_FLAGS = new Set(["--json", "--pretty"]);

function recordPositionals(args) {
  const pos = [];
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === "--task" || a === "--check") {
      i++;
      continue;
    }
    if (a.startsWith("--")) continue;
    pos.push(a);
  }
  return pos;
}

// Add finished items to it, in the order they ran, and say how many were new.
// Only those are worked on.
export function fold(sum, items, names) {
  const {
    seen,
    skills,
    learned,
    returned,
    applied,
    unverified,
    decisions,
    unread,
  } = sum;
  let added = 0;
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
    if (item?.status !== "completed" || !carries(item) || seen.has(item.id))
      continue;
    seen.add(item.id);
    added++;
    if (item.outputIndicatesFailure) continue;
    if (item.type === "dynamic_tool") {
      if (item.output?.success === false) continue;
      const input = item.input;
      const tool = item.toolName.toLowerCase();
      if (READS.has(tool))
        read(
          input?.file_path ??
            input?.path ??
            input?.Path ??
            input?.AbsolutePath ??
            input?.filePath,
        );
      else skill(input?.skill ?? input?.name ?? input?.id, "calls");
      continue;
    }
    if ((item.exitCode ?? 0) !== 0) continue;
    const actions = [];
    for (const segment of commands(item.input)) {
      const [path, ...args] = segment;
      const base = path.split(/[\\/]/).at(-1);
      const tool = /^tb(?:\.(?:cmd|exe))?$/i.test(base) ? "tb" : base;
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
      if (tool === "tb") {
        const tbArgs = args.filter((a) => !FORMAT_FLAGS.has(a));
        if (tbArgs[0] === "skill" && tbArgs.length === 2)
          skill(tbArgs[1], "reads");
        if (tbArgs[0] === "decision") actions.push(["decision", tbArgs[1]]);
        if (
          tbArgs[0] === "learn" &&
          [
            "list",
            "record",
            "history",
            "undo",
            "restore",
            "activity",
            "applied",
          ].includes(tbArgs[1])
        ) {
          if (tbArgs[1] === "record") {
            const [recKey, recRule] = recordPositionals(tbArgs.slice(2));
            actions.push([
              "record",
              recKey,
              {
                explicitProject: tbArgs.includes("--project"),
                explicitGlobal: tbArgs.includes("--global"),
                rule: recRule,
              },
            ]);
          } else {
            actions.push([tbArgs[1], tbArgs[2], null]);
          }
        }
      }
    }
    if (!actions.length) continue;
    const results = collections(plain(item.output));
    for (const [index, [action, key, scope]] of actions.entries()) {
      const rows = results.length === actions.length ? results[index] : null;
      if (action === "decision") {
        const row = rows?.length === 1 && decisionRow(rows[0]) ? rows[0] : null;
        if (!row) {
          sum.missing++;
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
          sum.missing++;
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
        sum.lookups++;
        if (!rows) sum.missing++;
        for (const row of rows ?? [])
          if (row.active) returned.set(row.key, row.rule);
      } else if (action === "applied") {
        const rule = rows?.find((r) => r.key === key && r.active);
        if (rule) {
          applied.add(key);
          returned.set(key, rule.rule);
        } else sum.missing++;
      } else if (
        action === "record" &&
        /^[a-z0-9][a-z0-9-]{1,63}$/.test(key ?? "")
      ) {
        let row = null;
        if (rows) {
          if (scope?.explicitProject) {
            row = rows.find((r) => r.key === key && r.scope !== "global");
          } else if (scope?.explicitGlobal) {
            row = rows.find((r) => r.key === key && r.scope === "global");
          } else {
            const matches = rows.filter((r) => r.key === key);
            const newest = (list) => {
              let best = null;
              let bestId = -1;
              for (const r of list) {
                const maxId =
                  typeof r.ids === "string"
                    ? Math.max(
                        -1,
                        ...r.ids
                          .split(",")
                          .map((n) => Number.parseInt(n, 10))
                          .filter(Number.isFinite),
                      )
                    : -1;
                if (maxId > bestId) {
                  best = r;
                  bestId = maxId;
                }
              }
              return best;
            };
            const ruleMatches =
              scope?.rule != null
                ? matches.filter((r) => r.rule === scope.rule)
                : [];
            const pool = ruleMatches.length ? ruleMatches : matches;
            row =
              pool.length <= 1
                ? (pool[0] ?? null)
                : (newest(pool) ??
                  pool.find((r) => r.scope === "global") ??
                  pool[0]);
          }
        }
        if (row) learned.set(key, { rule: row.rule, active: row.active });
        else {
          unverified.add(key);
          sum.missing++;
          unread.learned++;
        }
      }
    }
  }
  for (const key of learned.keys()) unverified.delete(key);
  return added;
}

export function summarize(items, names) {
  const sum = blank();
  fold(sum, items, names);
  return sum;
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
      item: item.id,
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

// Put a subagent among the ones already known: where it stood if this is the
// same run, last if it is new or ran again. Says whether anything changed.
export function place(refs, ref) {
  const at = refs.findIndex((known) => known.key === ref.key);
  if (at < 0) refs.push(ref);
  else if (refs[at].item !== ref.item) {
    refs.splice(at, 1);
    refs.push(ref);
  } else if (refs[at].stamp === ref.stamp && refs[at].title === ref.title)
    return false;
  else refs[at] = ref;
  return true;
}

// What is known of one thread. `sum` is its activity and `subs` the subagents
// it started. `whole` says it was read from start to end and nothing was
// missed since. `tip` is the newest finished item it has taken in: finding
// that among the loaded items later shows nothing was missed in between.
// `rev` goes up whenever what it holds changes.
export function record() {
  return { sum: blank(), subs: [], whole: false, tip: null, rev: 0 };
}

// Start a record over from the thread's own items, all of them.
export function fill(rec, items, environmentId, names) {
  rec.sum = summarize(items, names);
  rec.subs = subagents(items, environmentId);
  rec.whole = true;
  rec.tip = null;
  for (let i = items.length; i-- > 0 && rec.tip == null;)
    if (items[i]?.status === "completed") rec.tip = items[i].id;
  rec.rev = (rec.rev ?? 0) + 1;
  return rec;
}

// One watch over a thread's loaded items. The first `size` of them were looked
// at, and are where they were for as long as the last of them is. `open` are
// the ones among them that can still change: tools that have not finished,
// and subagents. With `trust`, the record was just read whole, so the loaded
// items need not show where it ended.
export function watching(trust = false) {
  return { size: 0, anchor: null, open: [], trust };
}

// Take in the items T3 has loaded for a thread, which may be only its recent
// part. Only what is new since the last look is worked on: items that were
// added, tools that finished and subagents that changed. A record whose tip
// is no longer loaded has a hole before the loaded part, or the thread was
// rolled back: it stops being whole until the thread is read again. Returns
// how many items were added and whether the subagents changed.
export function take(rec, items, thread, environmentId, names, watch) {
  const count = items.length;
  let { open } = watch;
  let from = watch.size;
  let fresh = null;
  let changed = false;
  let held = from <= count && (!from || items[from - 1]?.id === watch.anchor);
  let kept = 0;
  for (let i = 0; held && i < open.length; i++) {
    const entry = open[i];
    const item = items[entry.at];
    if (item?.id !== entry.id) held = false;
    else if (entry.kid) {
      if (
        item !== entry.item ||
        item.status !== entry.status ||
        item.updatedAt !== entry.time
      ) {
        entry.item = item;
        entry.status = item.status;
        entry.time = item.updatedAt;
        changed = true;
      }
      open[kept++] = entry;
    } else if (item.status !== "completed") open[kept++] = entry;
    else if (carries(item)) (fresh ??= []).push(item);
  }
  if (held) open.length = kept;
  else {
    // The loaded items moved: look at all of them again.
    open = watch.open = [];
    from = 0;
    changed = true;
  }
  for (let at = from; at < count; at++) {
    const item = items[at];
    if (item?.threadId !== thread) continue;
    const { id, type, status } = item;
    if (type === "subagent") {
      open.push({ at, id, kid: true, item, status, time: item.updatedAt });
      changed = true;
    } else if (type === "command_execution" || type === "dynamic_tool") {
      if (status !== "completed") open.push({ at, id, kid: false });
      else if (carries(item)) (fresh ??= []).push(item);
    }
  }
  watch.size = count;
  watch.anchor = count ? items[count - 1]?.id : null;

  let tip = null;
  let joined = watch.trust;
  for (let i = count; i-- > 0;) {
    const item = items[i];
    if (item?.threadId !== thread || item.status !== "completed") continue;
    tip ??= item.id;
    if (joined || rec.tip == null) break;
    if (item.id === rec.tip) joined = true;
  }
  if (tip != null) {
    watch.trust = false;
    if (!joined) rec.whole = false;
    rec.tip = tip;
  }

  const added = fresh ? fold(rec.sum, fresh, names) : 0;
  let moved = false;
  if (changed) {
    const kids = [];
    for (const entry of open) if (entry.kid) kids.push(entry.item);
    for (const ref of subagents(kids, environmentId))
      if (place(rec.subs, ref)) moved = true;
  }
  if (added || moved) rec.rev = (rec.rev ?? 0) + 1;
  return { added, moved };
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
