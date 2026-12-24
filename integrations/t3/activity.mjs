// Raise when items are read differently, so the panel drops stored records.
export const FORMAT = 1;

// A `$` the shell would expand, told apart from a literal one so that a
// variable set earlier in the same command can be filled in, and anything else
// is known to be unknown.
const EXPAND = "\u0000";

// Split a shell script into simple commands without running anything. Each
// one keeps the operator after it and its redirections, so a pipe or a write
// to a file is known to hide the command's output. Quotes, escapes, comments
// and heredoc bodies are honoured. A script with an open quote gives nothing.
function scan(src) {
  if (src.length > 65536) return [];
  const segments = [];
  let quote = "",
    word = "",
    started = false,
    words = [],
    heres = [];
  function flush() {
    if (!started) return;
    const last = words.at(-1);
    if (last?.redirect && last.target == null) last.target = word;
    else words.push(word);
    word = "";
    started = false;
  }
  function end(op) {
    flush();
    if (words.length) segments.push({ words, op });
    words = [];
  }
  // A heredoc body is data, not commands: skip to the line that ends it.
  function skip(i) {
    let at = i + 1;
    for (const here of heres) {
      const stop = here.target ?? "";
      while (at < src.length) {
        let nl = src.indexOf("\n", at);
        if (nl < 0) nl = src.length;
        let line = src.slice(at, nl);
        if (here.redirect === "<<-") line = line.replace(/^\t+/, "");
        at = nl + 1;
        if (line === stop) break;
      }
    }
    heres = [];
    return at - 1;
  }
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (quote === "'") {
      if (c === "'") quote = "";
      else word += c;
      continue;
    }
    if (c === "\\") {
      const next = src[i + 1];
      // A line continuation joins the lines and starts no word.
      if (next === "\n") {
        i++;
        continue;
      }
      started = true;
      // Outside quotes only what the shell treats specially is escaped, so
      // a Windows path such as C:\tinderbox\bin\tb.cmd keeps its backslashes.
      const escapes =
        quote === '"'
          ? next != null && '"\\$`'.includes(next)
          : next != null && /[\s'"`\\;&|<>()$#]/.test(next);
      word += escapes ? src[++i] : c;
      continue;
    }
    if (c === "$" && src[i + 1] === "(") {
      // Command substitution is never resolved.
      let depth = 0;
      let j = i + 1;
      for (; j < src.length; j++) {
        if (src[j] === "(") depth++;
        else if (src[j] === ")" && --depth === 0) break;
      }
      word += EXPAND + "(";
      started = true;
      i = j;
      continue;
    }
    if (c === "$" && !quote && src[i + 1] === "'") {
      quote = "'";
      started = true;
      i++;
      continue;
    }
    if (c === "$") {
      word += EXPAND;
      started = true;
      continue;
    }
    if (c === "`") {
      const j = src.indexOf("`", i + 1);
      if (j < 0) return [];
      word += EXPAND + "(";
      started = true;
      i = j;
      continue;
    }
    if (quote === '"') {
      if (c === '"') quote = "";
      else word += c;
      continue;
    }
    if (c === "'" || c === '"') {
      quote = c;
      started = true;
      continue;
    }
    if (c === "#" && !started) {
      while (i + 1 < src.length && src[i + 1] !== "\n") i++;
      continue;
    }
    if (c === "\n") {
      end("\n");
      if (heres.length) i = skip(i);
      continue;
    }
    if (c === ";" || c === "(" || c === ")") {
      end(";");
      continue;
    }
    if (c === "&" && src[i + 1] !== ">") {
      end(src[i + 1] === "&" ? "&&" : "&");
      if (src[i + 1] === "&") i++;
      continue;
    }
    if (c === "|") {
      const op = src[i + 1] === "|" ? "||" : src[i + 1] === "&" ? "|&" : "|";
      end(op);
      i += op.length - 1;
      continue;
    }
    if (c === ">" || c === "<" || c === "&") {
      // A number right before it names the stream: 2>&1 keeps the output.
      let fd = null;
      if (started && /^\d+$/.test(word)) {
        fd = word;
        word = "";
        started = false;
      } else flush();
      const op = /^(?:&>>|&>|<<<|<<-|<<|<>|<&|>>|>&|>\||<|>)/.exec(
        src.slice(i, i + 3),
      )[0];
      const marker = { redirect: op, fd, target: null };
      words.push(marker);
      if (op === "<<" || op === "<<-") heres.push(marker);
      i += op.length - 1;
      continue;
    }
    if (/\s/.test(c)) flush();
    else {
      word += c;
      started = true;
    }
  }
  if (quote) return [];
  end(null);
  return segments.map(({ words, op }) => {
    const redirects = words.filter((w) => typeof w !== "string");
    const rest = command(words.filter((w) => typeof w === "string"));
    rest.op = op;
    rest.redirects = redirects;
    return rest;
  });
}

// Drop what runs before the command itself: shell keywords from if, while and
// for, a leading time or env, and VAR=value assignments, which are kept.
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
  "time",
  "env",
  "command",
  "exec",
  "nohup",
]);
function command(args) {
  let i = 0;
  const env = [];
  const assigns = [];
  while (i < args.length) {
    const assignment = /^([A-Za-z_]\w*)=([\s\S]*)$/.exec(args[i]);
    if (assignment) {
      env.push(assignment[1]);
      assigns.push([assignment[1], assignment[2]]);
    } else if (args[i] === "env") {
      // env -i clears the environment and -u drops one variable: either
      // can take the thread away.
      while (/^-/.test(args[i + 1] ?? "")) {
        const flag = args[++i];
        if (flag === "-u") env.push(args[++i] ?? "");
        else if (flag.startsWith("-u")) env.push(flag.slice(2));
        else if (flag === "-i" || flag === "-") env.push("T3CODE_THREAD_ID");
      }
    } else if (!PREFIX.has(args[i])) break;
    i++;
  }
  const rest = args.slice(i);
  rest.env = env;
  rest.assigns = assigns;
  return rest;
}

const SHELLS = /^(?:bash|sh|zsh|dash|fish|ksh)$/;
const WINDOWS = /^(?:powershell|pwsh|cmd)$/;

// A command as an agent sends it: often a shell started with its script, as
// Codex runs `/bin/bash -lc "..."`. Unwrap those to the script inside.
function script(input, depth = 0) {
  const segments = scan(input);
  if (segments.length !== 1 || depth > 2) return segments;
  const [args] = segments;
  const base = (args[0] ?? "")
    .split(/[\\/]/)
    .at(-1)
    .toLowerCase()
    .replace(/\.exe$/, "");
  let at = -1;
  if (SHELLS.test(base)) {
    for (let i = 1; i < args.length; i++) {
      if (/^-[a-z]*c[a-z]*$/.test(args[i])) {
        at = i + 1;
        break;
      }
      if (!args[i].startsWith("-") && args[i - 1] !== "-o") break;
    }
  } else if (WINDOWS.test(base)) {
    const i = args.findIndex((a, n) => n > 0 && /^[-/](?:c|command)$/i.test(a));
    if (i > 0) at = i + 1;
  }
  if (at < 0 || typeof args[at] !== "string") return segments;
  // sh -c takes one script; PowerShell and cmd join the rest into one.
  const inner = SHELLS.test(base) ? args[at] : args.slice(at).join(" ");
  return script(inner, depth + 1);
}

// A tb run that points at another home, store or thread is a test or a
// look elsewhere, not this thread's activity.
const ELSEWHERE =
  /^(HOME|XDG_\w+|T3CODE_THREAD_ID|T3CODE_HOME|OPENCODE_SESSION_ID|TINDERBOX_\w+)$/;
const EXPORTS = new Set(["export", "declare", "typeset", "local", "readonly"]);
const CLOSERS = new Set(["fi", "done", "esac", "}", "true", ":"]);

// Fill in variables set earlier in the same command. Anything else, such as a
// loop variable or a command substitution, is unknown: null.
function expand(word, vars) {
  if (typeof word !== "string") return null;
  if (!word.includes(EXPAND)) return word;
  let unknown = false;
  const value = word.replace(
    /\u0000(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))/g,
    (_, braced, bare) => {
      const known = vars.get(braced ?? bare);
      if (known == null) unknown = true;
      return known ?? "";
    },
  );
  return unknown || value.includes(EXPAND) ? null : value;
}

// The commands a shell input runs, in order, with what matters for reading
// each one's result: whether it ran in this thread's environment, whether
// its output reached the transcript, and whether it is the last command, so
// that the exit code is its own.
function calls(input) {
  const segments = script(input);
  const vars = new Map();
  let away = false;
  const real = segments.filter((s) => s.length && !CLOSERS.has(s[0]));
  // With errexit, any command that fails stops the script there.
  const errexit = /(?:^|[\s;&|'"])-[a-zA-Z]*e[a-zA-Z]*(?=[\s;&|)'"]|$)|errexit/.test(input);
  const result = [];
  for (const [k, segment] of segments.entries()) {
    if (!segment.length) {
      for (const [name, value] of segment.assigns) {
        vars.set(name, expand(value, vars));
        if (ELSEWHERE.test(name)) away = true;
      }
      continue;
    }
    if (EXPORTS.has(segment[0]) || segment[0] === "unset") {
      for (const arg of segment.slice(1)) {
        const set = /^([A-Za-z_]\w*)=([\s\S]*)$/.exec(arg);
        const name = set ? set[1] : arg;
        if (set) vars.set(name, expand(set[2], vars));
        if (ELSEWHERE.test(name) && (set || segment[0] === "unset"))
          away = true;
      }
      continue;
    }
    const hidden = segment.redirects.some(
      (r) =>
        /^(?:>|>>|>\||&>|&>>)$/.test(r.redirect) &&
        (r.fd == null || r.fd === "1") &&
        !/^&\d$/.test(r.target ?? ""),
    );
    result.push({
      args: segment,
      // Only a tb run reads them, and a script can set thousands.
      vars: tbArgs(segment) ? new Map(vars) : null,
      here: !away && !segment.env.some((name) => ELSEWHERE.test(name)),
      last: segment === real.at(-1) && segment.op !== "&",
      shown: !hidden && segment.op !== "|" && segment.op !== "|&",
      // Its output went to a file: only its errors, on stderr, can show.
      filed: hidden,
      // It ran whatever came before, and what came after ran whatever it
      // did, so a failed exit is not its own.
      clear:
        !errexit &&
        segment !== real.at(-1) &&
        [";", "\n"].includes(segment.op) &&
        [undefined, ";", "\n"].includes(segments[k - 1]?.op),
    });
  }
  return result;
}

// tb itself, a bundled copy or a checkout's bin/tb, also run through Python.
function tbArgs(args) {
  const name = (arg) => (arg ?? "").split(/[\\/]/).at(-1);
  if (/^tb(?:\.(?:cmd|exe))?$/i.test(name(args[0]))) return args.slice(1);
  if (/^(?:python(?:3(?:\.\d+)?)?|py)(?:\.exe)?$/i.test(name(args[0]))) {
    let i = 1;
    while (/^-[A-Za-z0-9]+$/.test(args[i] ?? "") && !/^-[mc]$/.test(args[i]))
      i++;
    if (/^tb$/i.test(name(args[i]))) return args.slice(i + 1);
  }
  return null;
}

// The options of each tb command this reads, as its argparse parser takes
// them. A run that argparse would reject did nothing.
const SPECS = {
  skill: { pos: 1 },
  decision: {
    pos: 1,
    values: [
      "changed",
      "added",
      "removed",
      "chose",
      "declined",
      "from",
      "to",
      "what",
      "note",
    ],
  },
  "learn record": {
    pos: 2,
    values: ["task", "check"],
    flags: ["explicit", "project", "global"],
  },
  "learn applied": { pos: 1 },
  "learn undo": { pos: 1 },
  "learn restore": { pos: 1 },
  "learn list": { pos: 0, flags: ["full"] },
  "learn history": { pos: 0 },
  "learn activity": { pos: 0 },
};
// Every tb parser also takes these.
const COMMON = ["json", "pretty", "help"];
const DECISION_ACTIONS = ["changed", "added", "removed", "chose", "declined"];

// What argparse makes of one word: a positional value, a known option (with
// any value given after =), or an option it rejects. A long option can be cut
// to any prefix that names only one of the parser's options.
function word(t, known) {
  if (!t.startsWith("-") || t === "-") return { value: t };
  if (t === "-h") return { option: "help" };
  if (t.startsWith("--") && t.length > 2) {
    const eq = t.indexOf("=");
    const name = eq < 0 ? t.slice(2) : t.slice(2, eq);
    const inline = eq < 0 ? undefined : t.slice(eq + 1);
    if (known.includes(name)) return { option: name, inline };
    const matches = known.filter((k) => k.startsWith(name));
    if (matches.length === 1) return { option: matches[0], inline };
    if (matches.length > 1) return { option: null };
  }
  if (/^-\d+$|^-\d*\.\d+$/.test(t) || t.includes(" ")) return { value: t };
  return { option: null };
}

// Options given ahead of a command, as in `tb --json learn list`.
function lead(tokens, at) {
  while (at < tokens.length) {
    const w = word(tokens[at], COMMON);
    if (w.value != null) break;
    if (w.option === "help") return { help: true };
    if (!w.option || w.inline != null) return { bad: true };
    at++;
  }
  return { at };
}

function parse(tokens) {
  let start = lead(tokens, 0);
  if (start.at == null) return start.help ? start : null;
  let cmd = tokens[start.at];
  if (cmd == null) return { help: false };
  let at = start.at + 1;
  if (cmd === "learn") {
    start = lead(tokens, at);
    if (start.at == null) return start.help ? start : null;
    if (tokens[start.at] == null) return null;
    cmd = "learn " + tokens[start.at];
    at = start.at + 1;
  }
  const spec = SPECS[cmd];
  if (!spec) return null;
  const values = spec.values ?? [];
  const flags = [...(spec.flags ?? []), ...COMMON];
  const known = [...values, ...flags];
  const opts = {};
  const pos = [];
  let bad = false;
  for (let i = at; i < tokens.length; i++) {
    const t = tokens[i];
    if (t === "--") {
      pos.push(...tokens.slice(i + 1));
      break;
    }
    const w = word(t, known);
    if (w.value != null) {
      pos.push(w.value);
      continue;
    }
    if (w.option === "help") return { help: true };
    if (!w.option) {
      bad = true;
      continue;
    }
    if (values.includes(w.option)) {
      // The next word is its value only if argparse would not read it as an
      // option of its own.
      let value = w.inline;
      if (value == null && i + 1 < tokens.length && tokens[i + 1] !== "--") {
        const next = word(tokens[i + 1], known);
        if (next.value != null) value = tokens[++i];
        else if (next.option === "help") return { help: true };
      }
      if (value == null) bad = true;
      else if (w.option in opts && DECISION_ACTIONS.includes(w.option)) bad = true;
      else opts[w.option] = value;
    } else if (w.inline != null) bad = true;
    else if (w.option !== "json" && w.option !== "pretty") opts[w.option] = true;
  }
  if (pos.length !== spec.pos) bad = true;
  if (opts.project && opts.global) bad = true;
  if (cmd === "decision") {
    const chosen = DECISION_ACTIONS.filter((a) => a in opts);
    if (chosen.length !== 1) bad = true;
  }
  if (cmd === "learn record" && !("task" in opts)) bad = true;
  return { cmd, opts, pos, bad };
}

// Tinderbox refuses text with links, home paths or secrets. A value it would
// refuse means the run failed.
const UNSAFE =
  /[\r\n]|Bearer |flr_|ghp_|github_pat_|\bsk-[a-zA-Z0-9_-]{12,}|:\/\/|\/(?:home|Users)\/|password\s*=/i;
const KEY = /^[a-z0-9][a-z0-9-]{1,63}$/;
const SOURCE = /^(preference|skill):(?:tinderbox:)?([a-z0-9][a-z0-9-]{1,63})$/;
const TARGET = /^[a-z][a-z0-9-]{0,23}$/;

function clean(value, limit = 120) {
  if (value == null) return null;
  const text = value.trim();
  if (!text) return null;
  if (text.length > limit || UNSAFE.test(text)) throw new Error();
  return text;
}

// The row `tb decision` would print, worked out from its arguments the way
// the command does. Throws when tb would refuse them.
function decided(source, opts, names) {
  const match = SOURCE.exec(source.trim().toLowerCase());
  if (!match) throw new Error();
  const [, kind, key] = match;
  const action = DECISION_ACTIONS.find((a) => a in opts);
  const target = opts[action];
  if (!TARGET.test(target)) throw new Error();
  let from = clean(opts.from);
  let to = clean(opts.to);
  const what = clean(opts.what);
  const note = clean(opts.note);
  if (action === "changed") {
    if (what || !(from && to)) throw new Error();
  } else if (what) {
    if (action === "removed" || action === "declined") {
      if (from) throw new Error();
      from = what;
    } else {
      if (to) throw new Error();
      to = what;
    }
  }
  if (!(from || to)) throw new Error();
  if (action === "declined" && !note) throw new Error();
  if (kind === "skill" && !names.has(key)) throw new Error();
  return { source: kind + ":" + key, action, target, from, to, note };
}

function recorded(key, rule, opts) {
  if (!KEY.test(key)) throw new Error();
  clean(rule, 400) ?? fail();
  clean(typeof opts.check === "string" ? opts.check : "judgment", 400) ??
    fail();
  if (!opts.task?.trim()) throw new Error();
  return { rule, active: !!opts.explicit };
}
function fail() {
  throw new Error();
}

// ---- Reading results

// Tinderbox prints pretty JSON. A pipe, a head or tail, a provider's
// truncation or a Python script can leave only part of it, or print it as a
// Python literal. This reads JSON and Python literals alike, and keeps the
// whole rows of an array that was cut off.
const WORDS = new Map([
  ["true", true],
  ["True", true],
  ["false", false],
  ["False", false],
  ["null", null],
  ["None", null],
]);
const ESCAPES = { n: "\n", t: "\t", r: "\r", b: "\b", f: "\f" };

// Deeper than anything tinderbox prints. Past it, a value is not a result:
// this keeps each try short, so a long run of unclosed brackets costs no more
// than reading it once for each level.
const DEPTH = 4;

function literal(s, start, top) {
  let i = start;
  let depth = 0;
  const stop = () => {
    throw i;
  };
  const nest = (read, ...args) => {
    if (++depth > DEPTH) stop();
    const v = read(...args);
    depth--;
    return v;
  };
  const space = () => {
    while (i < s.length && (s[i] === " " || s[i] === "\n" || s[i] === "\t"))
      i++;
  };
  function string() {
    const q = s[i++];
    let out = "";
    for (;;) {
      const c = s[i++];
      if (c == null || c === "\n") stop();
      if (c === q) return out;
      if (c !== "\\") {
        out += c;
        continue;
      }
      const e = s[i++];
      if (e === "u" || e === "x") {
        const n = e === "u" ? 4 : 2;
        const hex = s.slice(i, i + n);
        if (!/^[0-9a-fA-F]+$/.test(hex) || hex.length !== n) stop();
        out += String.fromCharCode(parseInt(hex, 16));
        i += n;
      } else if (e == null) stop();
      else out += ESCAPES[e] ?? e;
    }
  }
  function value() {
    space();
    const c = s[i];
    if (c === "{") return nest(object);
    if (c === "[") return nest(array);
    if (c === '"' || c === "'") return string();
    const m =
      /^(?:-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null|True|False|None)/.exec(
        s.slice(i, i + 40),
      );
    if (!m) stop();
    i += m[0].length;
    return WORDS.has(m[0]) ? WORDS.get(m[0]) : Number(m[0]);
  }
  function object() {
    i++;
    const out = {};
    space();
    if (s[i] === "}") {
      i++;
      return out;
    }
    for (;;) {
      space();
      if (s[i] !== '"' && s[i] !== "'") stop();
      const key = string();
      space();
      if (s[i++] !== ":") stop();
      const v = value();
      if (key !== "__proto__") out[key] = v;
      space();
      const c = s[i++];
      if (c === "}") return out;
      if (c !== ",") stop();
    }
  }
  function array(cut) {
    i++;
    const out = [];
    space();
    if (s[i] === "]") {
      i++;
      return out;
    }
    for (;;) {
      const at = i;
      try {
        out.push(value());
        space();
      } catch (error) {
        if (!cut) throw error;
        i = at;
        out.cut = true;
        return out;
      }
      const c = s[i];
      if (c === "]") {
        i++;
        return out;
      }
      if (c !== "," || !cut) {
        if (!cut) stop();
        out.cut = true;
        return out;
      }
      i++;
    }
  }
  const v = s[i] === "[" ? nest(array, top) : nest(object);
  return { value: v, end: i };
}

const lessonRow = (r) =>
  r != null &&
  typeof r === "object" &&
  !Array.isArray(r) &&
  typeof r.key === "string" &&
  typeof r.active === "boolean" &&
  typeof r.rule === "string" &&
  r.rule.length <= 400;
const isLesson = (r) => lessonRow(r) && r.event === undefined;
const isEvent = (r) => lessonRow(r) && typeof r.event === "string";

function decisionRow(r) {
  const text = (v) => v == null || (typeof v === "string" && v.length <= 120);
  return (
    r != null &&
    typeof r.source === "string" &&
    /^(preference|skill):[a-z0-9][a-z0-9-]{1,63}$/.test(r.source) &&
    typeof r.action === "string" &&
    typeof r.target === "string" &&
    text(r.from) &&
    text(r.to) &&
    text(r.note) &&
    (r.rule == null || (typeof r.rule === "string" && r.rule.length <= 400))
  );
}

function kindOf(rows) {
  if (!rows.length) return "empty";
  if (rows.every(isLesson)) return "lessons";
  if (rows.every(isEvent)) return "events";
  if (rows.length === 1 && decisionRow(rows[0])) return "decision";
  return null;
}

// What lies between two parts of one cut-off array: punctuation, and the
// note a provider leaves where it cut, with what is left of the rows it cut
// through when the part after it starts with a row. tb starts and ends its
// arrays at the start of a line, so a gap with one there holds the end of
// one array and the start of another.
const TRUNCATED = /^.*truncated.*$/gim;
function joined(gap, row) {
  const rest = gap.replace(TRUNCATED, "");
  if (/^[\s,[\]]*$/.test(rest)) return true;
  return row && rest.length < gap.length && !/^[[\]]/m.test(rest);
}

// The results tinderbox printed in a command's output, in order: lesson
// lists, activity, decisions, errors and queued changes. Pieces of one array
// that was cut or filtered come back together as one result.
function results(text) {
  if (text.length > 2_000_000) return [];
  const found = [];
  let i = 0;
  let after = 0;
  while (i < text.length) {
    let j = i;
    while (text[j] === " " || text[j] === "\t") j++;
    let got = null;
    if (text[j] === "[" || text[j] === "{") {
      try {
        got = literal(text, j, true);
      } catch {
        /* Not a result, or one cut short. */
      }
    }
    if (got) {
      keep(got.value, text.slice(after, j));
      i = after = got.end;
      continue;
    }
    const nl = text.indexOf("\n", i);
    if (nl < 0) break;
    i = nl + 1;
  }
  return found;

  function keep(value, gap) {
    let chunk = null;
    if (Array.isArray(value)) {
      const kind = kindOf(value);
      if (kind == null || (value.cut && kind === "empty")) return;
      chunk = { kind, rows: value, piece: !!value.cut };
    } else if (value.ok === false && ("error" in value || value.cancelled))
      chunk = { kind: "error" };
    else if (value.ok === true && typeof value.queued === "string")
      chunk = { kind: "queued" };
    else if (isLesson(value) || isEvent(value) || decisionRow(value))
      chunk = { kind: kindOf([value]), rows: [value], piece: true };
    if (!chunk) return;
    const last = found.at(-1);
    if (
      chunk.piece &&
      last?.piece &&
      joined(gap, !Array.isArray(value)) &&
      (chunk.kind === "lessons" || chunk.kind === "events") &&
      last.kind === chunk.kind
    ) {
      last.rows = [...last.rows, ...chunk.rows];
      return;
    }
    found.push(chunk);
  }
}

// The output and exit code as the provider recorded them. Antigravity puts
// "Command exited with code N." and "Command output:" ahead of the output,
// with CRLF line ends from its terminal; Claude Code starts a failed one with
// "Error: Exit code N". A shell tool may keep its output in an object.
function outcome(item) {
  let text = item.output;
  let exit = item.exitCode;
  if (text != null && typeof text === "object") {
    exit ??= text.exitCode ?? text.exit_code ?? text.metadata?.exit;
    text = [text.output, text.stdout, text.stderr]
      .filter((v) => typeof v === "string")
      .join("\n");
  }
  if (typeof text !== "string") text = "";
  text = text.replace(/\r\n?/g, "\n");
  const head =
    /^Command exited with code (-?\d+)\.\n+(?:Command output:\n)?/.exec(text) ??
    /^Error: Exit code (\d+)\n/.exec(text);
  if (head) {
    exit ??= Number(head[1]);
    text = text.slice(head[0].length);
  }
  return { text, exit: Number(exit ?? 0) || 0 };
}

// Error text from tb itself: argparse names the command it rejected.
const REJECTED = /^(tb(?: [a-z-]+)*): error: /gm;
const CRASHED = /^Traceback \(most recent call last\):/m;
const ABSENT =
  /\btb(?:\.cmd|\.exe)?: (?:command )?not found|'tb' is not recognized|^\[err\] python/m;

// ---- Reading items

const READS = new Set(["read", "read_file", "view", "view_file"]);
const CALLS = new Set(["skill", "use_skill"]);
// Shell tools some providers report as tools rather than as commands.
const SHELL_TOOLS = new Set([
  "bash",
  "shell",
  "run_command",
  "run_shell_command",
  "execute_command",
  "exec_command",
  "terminal",
  "run_terminal_cmd",
]);
const READERS = new Set([
  "cat",
  "head",
  "tail",
  "sed",
  "bat",
  "less",
  "more",
  "nl",
  "awk",
]);

function shellInput(item) {
  if (item?.type === "command_execution")
    return typeof item.input === "string" ? item.input : null;
  if (item?.type !== "dynamic_tool") return null;
  const tool =
    typeof item.toolName === "string" ? item.toolName.toLowerCase() : "";
  if (!SHELL_TOOLS.has(tool)) return null;
  const command = item.input?.command ?? item.input?.cmd;
  if (typeof command === "string") return command;
  if (Array.isArray(command) && command.every((a) => typeof a === "string"))
    return command.map((a) => "'" + a.replace(/'/g, "'\\''") + "'").join(" ");
  return null;
}

// Whether an item can carry tinderbox activity once it finishes: a skill or
// read tool, or a command that names tb or a skill file.
export function carries(item) {
  const input = shellInput(item);
  if (input != null) return /SKILL\.md|\btb\b/i.test(input);
  if (item?.type !== "dynamic_tool") return false;
  const tool =
    typeof item.toolName === "string" ? item.toolName.toLowerCase() : "";
  return READS.has(tool) || CALLS.has(tool);
}

// The tinderbox activity of one thread, with nothing in it yet. `seen` holds
// the items already counted and `parts` what each one added, so an item that
// arrives again unchanged changes nothing, and one that changed, as when its
// output lands after it finished, replaces what it added before.
export function blank() {
  return {
    seen: new Set(),
    parts: new Map(),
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

// When the item finished, in the form tinderbox stores times.
function stamp(item) {
  const v = item.completedAt ?? item.updatedAt ?? item.startedAt;
  const ms =
    typeof v?.epochMillis === "number"
      ? v.epochMillis
      : typeof v === "string"
        ? Date.parse(v)
        : NaN;
  return Number.isFinite(ms)
    ? new Date(ms).toISOString().slice(0, 19).replace("T", " ")
    : null;
}

// The row tinderbox printed for a recorded preference: the one with this
// key and rule in the scope the command asked for.
function lessonFor(rows, action) {
  const { key, rule, opts } = action;
  let matches = rows.filter(
    (r) => r.key === key && (rule == null || r.rule === rule),
  );
  if (opts.project) return matches.find((r) => r.scope !== "global") ?? null;
  if (opts.global) return matches.find((r) => r.scope === "global") ?? null;
  if (matches.length <= 1) return matches[0] ?? null;
  let best = null;
  let bestId = -1;
  for (const r of matches) {
    const id =
      typeof r.ids === "string"
        ? Math.max(-1, ...r.ids.split(",").map(Number).filter(Number.isFinite))
        : -1;
    if (id > bestId) [best, bestId] = [r, id];
  }
  return best ?? matches.find((r) => r.scope === "global") ?? matches[0];
}

// Whether a result is certainly the one this command printed: it names the
// command's key, rule or source.
function holds(chunk, a) {
  if (a.filed) return false;
  if (a.cmd === "learn record")
    return (
      chunk.kind === "lessons" && a.rule != null && !!lessonFor(chunk.rows, a)
    );
  if (a.cmd === "learn applied")
    return (
      chunk.kind === "lessons" &&
      chunk.rows.some((r) => r.key === a.key && r.active)
    );
  if (a.cmd === "decision")
    return chunk.kind === "decision" && chunk.rows[0].source === a.source;
  return false;
}

// Whether a result is of the kind this command prints.
function fits(chunk, a) {
  if (chunk.kind === "error") return true;
  if (a.filed) return false;
  switch (a.cmd) {
    case "learn list":
      return (
        chunk.kind === "empty" ||
        (chunk.kind === "lessons" && chunk.rows.every((r) => r.active))
      );
    case "learn activity":
      return chunk.kind === "empty" || chunk.kind === "events";
    case "learn undo":
    case "learn restore":
      return ["empty", "lessons", "queued"].includes(chunk.kind);
    case "learn record":
      return (
        chunk.kind === "queued" ||
        (chunk.kind === "lessons" && chunk.rows.some((r) => r.key === a.key))
      );
    default:
      return false;
  }
}

// Pair each command with the result it printed. Results are matched by what
// they hold, not by how many there are, so a command whose output was piped
// away, or another command's array, never shifts the rest. Commands that name
// a key go first; the others take the next result of their kind between
// their neighbours.
function pair(actions, found) {
  const at = actions.map(() => -1);
  const taken = found.map(() => false);
  let floor = -1;
  for (const [n, a] of actions.entries()) {
    if (a.bad) continue;
    for (let k = floor + 1; k < found.length; k++)
      if (holds(found[k], a)) {
        at[n] = floor = k;
        taken[k] = true;
        // What it printed names it: this result is certainly its own.
        a.sure = true;
        break;
      }
  }
  for (const [n, a] of actions.entries()) {
    if (at[n] >= 0 || a.bad) continue;
    let lo = -1;
    let hi = found.length;
    for (let m = n - 1; m >= 0 && lo < 0; m--) if (at[m] >= 0) lo = at[m];
    for (let m = n + 1; m < actions.length && hi === found.length; m++)
      if (at[m] >= 0) hi = at[m];
    for (let k = lo + 1; k < hi; k++)
      if (!taken[k] && fits(found[k], a)) {
        at[n] = k;
        taken[k] = true;
        break;
      }
  }
  return at;
}

const WRITES = new Set(["decision", "learn record", "learn applied"]);
const COUNTED = new Set([
  ...WRITES,
  "learn list",
  "learn activity",
  "learn undo",
  "learn restore",
]);

// What one finished item adds to a thread's activity, as a list of steps.
function read(item, names) {
  const ops = [];
  function skill(name, kind) {
    if (typeof name !== "string" || !names.has(name.split(":").at(-1))) return;
    ops.push(["skill", name, kind]);
  }
  function file(path) {
    const match =
      typeof path === "string" &&
      path.match(/(?:^|[\\/])skills[\\/]([\w-]+)[\\/]SKILL\.md$/i);
    if (match) skill(match[1], "reads");
  }
  // A failed item shows only what tb itself printed for a write.
  const failed = item.status === "failed";
  const input = shellInput(item);
  if (input == null) {
    if (failed || item.outputIndicatesFailure || item.output?.success === false)
      return ops;
    const args = item.input;
    if (READS.has(item.toolName.toLowerCase()))
      file(
        args?.file_path ??
          args?.path ??
          args?.Path ??
          args?.AbsolutePath ??
          args?.filePath,
      );
    else skill(args?.skill ?? args?.name ?? args?.id, "calls");
    return ops;
  }
  const { text, exit } = outcome(item);
  const broke =
    failed ||
    exit !== 0 ||
    !!item.outputIndicatesFailure ||
    item.output?.success === false;
  const actions = [];
  for (const call of calls(input)) {
    if (!call.here) continue;
    const tb = tbArgs(call.args);
    // A failed command may not have read what it named. In a failed item,
    // one whose exit could not have been the item's still did.
    const read = !broke || (failed && call.clear);
    if (!tb) {
      const tool = call.args[0].split(/[\\/]/).at(-1);
      if (read && READERS.has(tool))
        for (const arg of call.args.slice(1)) file(arg.replaceAll(EXPAND, "$"));
      continue;
    }
    const parsed = parse(tb);
    // Help, and commands this does not read, did nothing worth showing.
    if (!parsed || parsed.help) continue;
    const value = (v) => (v === true ? true : expand(v, call.vars));
    if (parsed.cmd === "skill") {
      if (read && !parsed.bad) skill(value(parsed.pos[0]), "reads");
      continue;
    }
    if (!COUNTED.has(parsed.cmd)) continue;
    const opts = {};
    for (const [k, v] of Object.entries(parsed.opts)) opts[k] = value(v);
    const [first, second] = parsed.pos.map(value);
    const a = {
      cmd: parsed.cmd,
      bad: parsed.bad,
      opts,
      last: call.last,
      shown: call.shown,
      filed: call.filed,
    };
    if (a.cmd === "decision" && first != null) {
      const match = SOURCE.exec(first.trim().toLowerCase());
      a.source = match ? match[1] + ":" + match[2] : first;
    }
    if (a.cmd === "learn record" || a.cmd === "learn applied") a.key = first;
    if (a.cmd === "learn record") a.rule = second;
    a.known =
      first !== null &&
      second !== null &&
      Object.values(opts).every((v) => v !== null);
    actions.push(a);
  }
  if (!actions.length) return ops;

  // Evidence that a write failed. tb's own error text names the command; a
  // crash or a failed exit belongs to the last command only.
  const found = results(text);
  const at = pair(actions, found);
  const blamed = new Set();
  for (const [, prog] of text.matchAll(REJECTED)) {
    const cmd = prog.replace(/^tb ?/, "");
    const named = (a, n) =>
      at[n] < 0 && !blamed.has(a) && (!cmd || a.cmd.startsWith(cmd));
    // A run argparse would reject is the likely one; then any other unread.
    const a =
      actions.find((a, n) => a.bad && named(a, n)) ?? actions.find(named);
    if (a) blamed.add(a);
  }
  const crashed = CRASHED.test(text);
  const absent = ABSENT.test(text);
  for (const a of actions) {
    if (a.bad || absent || blamed.has(a)) a.failed = true;
    else if (broke || crashed) {
      if (a.last && a.shown) a.failed = true;
      else a.doubt = true;
    }
  }

  for (const [n, a] of actions.entries()) {
    const chunk = at[n] >= 0 ? found[at[n]] : null;
    const rows = chunk?.rows;
    if (chunk?.kind === "error") a.failed = true;
    // A failed item counts no lookups and warns of nothing: only a write
    // whose own printed result is there, with nothing against it, shows.
    if (failed) {
      if (WRITES.has(a.cmd) && a.sure && !a.failed) write(a, chunk);
      continue;
    }
    if (a.cmd === "learn list") {
      ops.push(["lookup"]);
      if (!rows) ops.push(["missing"]);
      for (const row of rows ?? [])
        if (row.active) ops.push(["returned", row.key, row.rule]);
    } else if (a.cmd === "learn activity") {
      if (!rows) ops.push(["missing"]);
      for (const row of rows ?? []) {
        if (row.event === "retrieved" || row.event === "applied")
          ops.push(["returned", row.key, row.rule]);
        if (row.event === "applied") ops.push(["applied", row.key]);
        if (row.event === "recorded")
          ops.push([
            "learned",
            row.key,
            { rule: row.rule, active: row.active },
          ]);
        if (row.event === "undo" || row.event === "restore")
          ops.push(["change", row.key, row.event]);
      }
    } else if (WRITES.has(a.cmd)) write(a, chunk);
  }
  return ops;

  // A write shows what tb printed for it. Without that, it is worked out
  // from the command itself, unless something says it failed. Only a write
  // that can be neither read nor worked out is reported as unread.
  function write(a, chunk) {
    const rows = chunk?.kind === "queued" ? null : chunk?.rows;
    let row = null;
    if (rows && a.cmd === "decision") row = rows[0];
    if (rows && a.cmd === "learn applied")
      row = rows.find((r) => r.key === a.key && r.active) ?? null;
    if (rows && a.cmd === "learn record") {
      row = lessonFor(rows, a);
      // Its key is there in another form: what it printed says otherwise.
      if (!row) a.doubt = true;
    }
    // Never worked out from the command in a failed item.
    if (failed && !row) return;
    if (!row && !a.failed && !a.doubt && a.known) {
      try {
        if (a.cmd === "decision")
          row = { ...decided(a.source, a.opts, names), created: stamp(item) };
        else if (a.cmd === "learn record")
          row = recorded(a.key, a.rule, a.opts);
        else if (KEY.test(a.key)) row = { key: a.key };
        else a.failed = true;
      } catch {
        // tb would have refused it.
        a.failed = true;
      }
    }
    if (a.failed && !row) return;
    if (a.cmd === "decision") {
      if (!row) {
        ops.push(["missing"], ["unread", "changes"]);
        return;
      }
      ops.push(["decision", row]);
      const [kind, name] = row.source.split(":");
      if (kind === "preference") {
        ops.push(["applied", name]);
        if (row.rule) ops.push(["returned", name, row.rule]);
      }
    } else if (a.cmd === "learn applied") {
      if (!row) ops.push(["missing"]);
      else {
        ops.push(["applied", a.key]);
        if (row.rule) ops.push(["returned", a.key, row.rule]);
      }
    } else if (!row) {
      if (typeof a.key === "string") ops.push(["unverified", a.key]);
      ops.push(["missing"], ["unread", "learned"]);
    } else ops.push(["learned", a.key, { rule: row.rule, active: row.active }]);
  }
}

function apply(sum, ops) {
  for (const [op, a, b] of ops) {
    if (op === "skill") {
      const counts = sum.skills.get(a) ?? { reads: 0, calls: 0 };
      counts[b]++;
      sum.skills.set(a, counts);
    } else if (op === "decision") sum.decisions.push(a);
    else if (op === "applied") sum.applied.add(a);
    else if (op === "returned") sum.returned.set(a, b);
    else if (op === "learned") sum.learned.set(a, { ...b });
    else if (op === "change") {
      const entry = sum.learned.get(a);
      if (entry) entry.change = b;
    } else if (op === "lookup") sum.lookups++;
    else if (op === "missing") sum.missing++;
    else if (op === "unread") sum.unread[a]++;
    else if (op === "unverified") sum.unverified.add(a);
  }
}

// Work the activity out again from what each item added, in the order the
// items first came. Few items carry activity, so this is cheap.
function rebuild(sum) {
  sum.skills.clear();
  sum.learned.clear();
  sum.returned.clear();
  sum.applied.clear();
  sum.unverified.clear();
  sum.decisions.length = 0;
  sum.lookups = sum.missing = 0;
  sum.unread = { changes: 0, learned: 0 };
  for (const { ops } of sum.parts.values()) apply(sum, ops);
}

// What an item's result depends on. An item that comes again with the same
// signature is read the same way.
function signature(item) {
  if (shellInput(item) == null)
    return `${item.status}|${item.outputIndicatesFailure ? 1 : 0}|${item.output?.success}`;
  let text = item.output;
  if (text != null && typeof text !== "string") {
    try {
      text = JSON.stringify(text);
    } catch {
      text = "";
    }
  }
  text ??= "";
  return [
    item.status,
    item.exitCode ?? "",
    item.outputIndicatesFailure ? 1 : 0,
    text.length,
    text.slice(0, 48),
    text.slice(-96),
  ].join("\u0001");
}

// Add finished items to it, in the order they ran, and say how many were new
// or changed. Only those are worked on.
// Items that will not change status again. A failed one can still hold a
// write that went through before a later command failed.
const FINAL = new Set(["completed", "failed"]);
const final = (item) => FINAL.has(item?.status);

export function fold(sum, items, names) {
  // A record kept from before items were kept apart cannot be worked out
  // again: it only takes new items.
  if (!sum.parts) {
    sum.parts = new Map();
    if (sum.seen.size) sum.legacy = true;
  }
  let added = 0;
  let stale = false;
  for (const item of items) {
    if (!final(item) || !carries(item)) continue;
    const sig = signature(item);
    if (sum.seen.has(item.id)) {
      const part = sum.parts.get(item.id);
      if (!part || part.sig === sig || sum.legacy) continue;
      part.sig = sig;
      const ops = read(item, names);
      if (JSON.stringify(ops) === JSON.stringify(part.ops)) continue;
      part.ops = ops;
      stale = true;
      added++;
      continue;
    }
    sum.seen.add(item.id);
    added++;
    const ops = read(item, names);
    sum.parts.set(item.id, { sig, ops });
    if (!stale) apply(sum, ops);
  }
  if (stale) rebuild(sum);
  for (const key of sum.learned.keys()) sum.unverified.delete(key);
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
    if (final(items[i])) rec.tip = items[i].id;
  rec.rev = (rec.rev ?? 0) + 1;
  return rec;
}

// One watch over a thread's loaded items. The first `size` of them were looked
// at, and are where they were for as long as the last of them is. `open` are
// the ones among them that can still change: tools that have not finished,
// finished tools that carry activity, whose output can land after they
// finish, and subagents. With `trust`, the record was just read whole, so the
// loaded items need not show where it ended.
export function watching(trust = false) {
  return { size: 0, anchor: null, open: [], trust };
}

const watched = (item) => ({
  kid: false,
  done: true,
  item,
  output: item.output,
  exit: item.exitCode,
});

// Take in the items T3 has loaded for a thread, which may be only its recent
// part. Only what is new since the last look is worked on: items that were
// added, tools that finished or whose output changed, and subagents that
// changed. A record whose tip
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
    } else if (entry.done) {
      // Looked at again only when T3 gave it new content, in a new object or
      // in place.
      if (
        item !== entry.item ||
        item.output !== entry.output ||
        item.exitCode !== entry.exit
      ) {
        Object.assign(entry, watched(item));
        if (final(item)) (fresh ??= []).push(item);
      }
      open[kept++] = entry;
    } else if (!final(item)) open[kept++] = entry;
    else if (carries(item)) {
      (fresh ??= []).push(item);
      open[kept++] = { at: entry.at, id: entry.id, ...watched(item) };
    }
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
      if (!final(item)) open.push({ at, id, kid: false });
      else if (carries(item)) {
        (fresh ??= []).push(item);
        open.push({ at, id, ...watched(item) });
      }
    }
  }
  watch.size = count;
  watch.anchor = count ? items[count - 1]?.id : null;

  let tip = null;
  let joined = watch.trust;
  for (let i = count; i-- > 0;) {
    const item = items[i];
    if (item?.threadId !== thread || !final(item)) continue;
    tip ??= item.id;
    if (joined || rec.tip == null) break;
    if (item.id === rec.tip) joined = true;
  }
  if (tip != null) {
    watch.trust = false;
    if (!joined) rec.whole = false;
    rec.tip = tip;
  }
  // Nothing finished is loaded, yet the record ended somewhere: rolled back
  // past it, or loaded from after it.
  else if (rec.tip != null && !watch.trust) rec.whole = false;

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
