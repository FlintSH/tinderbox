// Render the README: the animated header GIF, live CLI terminal captures,
// dual-theme SVG diagrams, and README.md from README.template.md + copy.md.
//   cd readme && npm install && npm run render [-- panel ...]
import { createServer } from "node:http";
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, readdirSync, existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, extname, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
import { PNG } from "pngjs";
import gifenc from "gifenc";
import { repoData, readCopy } from "./data.mjs";
import { flowSvg, flowAlt } from "./flow.mjs";
import {
  compareSvg,
  compareAlt,
  preferencesSvg,
  preferencesAlt,
  taskflowSvg,
  taskflowAlt,
  toolkitSvg,
  toolkitAlt,
  defaultsSvg,
  defaultsAlt,
} from "./diagrams.mjs";

const { GIFEncoder, quantize, applyPalette } = gifenc;
const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const OUT = join(ROOT, "assets/readme");
const ANIMATED = new Set(["header"]);
const FRAME_MS = 60; // blue-bg.gif's own frame delay

// Convert truecolor ANSI SGR output from bin/tb into clean HTML spans.
function ansiToHtml(raw) {
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  let fg = null, bg = null, bold = false, dim = false;
  let out = "";
  const re = /\x1b\[([0-9;]*)m/g;
  let last = 0, m;
  const emit = (chunk) => {
    if (!chunk) return;
    const styles = [];
    if (fg) styles.push(`color:${fg}`);
    if (bg) styles.push(`background:${bg}`);
    if (bold) styles.push("font-weight:700");
    if (dim) styles.push("opacity:.7");
    const safe = esc(chunk);
    out += styles.length ? `<span style="${styles.join(";")}">${safe}</span>` : safe;
  };
  while ((m = re.exec(raw)) !== null) {
    emit(raw.slice(last, m.index));
    last = re.lastIndex;
    const codes = (m[1] || "0").split(";").map((n) => parseInt(n, 10) || 0);
    for (let i = 0; i < codes.length; i++) {
      const c = codes[i];
      if (c === 0) { fg = null; bg = null; bold = false; dim = false; }
      else if (c === 1) bold = true;
      else if (c === 2) dim = true;
      else if (c === 22) { bold = false; dim = false; }
      else if (c === 38 && codes[i + 1] === 2) { fg = `rgb(${codes[i + 2]},${codes[i + 3]},${codes[i + 4]})`; i += 4; }
      else if (c === 48 && codes[i + 1] === 2) { bg = `rgb(${codes[i + 2]},${codes[i + 3]},${codes[i + 4]})`; i += 4; }
      else if (c === 39) fg = null;
      else if (c === 49) bg = null;
    }
  }
  emit(raw.slice(last));
  return out.trimEnd();
}

// Capture real bin/tb output inside a disposable sandbox HOME so CLI panels stay truthful.
function captureCli() {
  const home = mkdtempSync(join(tmpdir(), "tb-readme-"));
  try {
    for (const d of [".claude", ".codex", ".config/opencode", ".gemini/config"]) {
      mkdirSync(join(home, d), { recursive: true });
    }
    const env = {
      ...process.env,
      HOME: home,
      TB_FORMAT: "pretty",
      FORCE_COLOR: "1",
      COLORTERM: "truecolor",
      TB_SKIP_PLUGIN_CLI: "1",
    };
    for (const k of [
      "T3CODE_THREAD_ID", "T3CODE_HOME", "OPENCODE_SESSION_ID", "CLAUDECODE",
      "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT", "NO_COLOR", "TB_NO_COLOR", "CI",
      "TINDERBOX_DATABASE_URL", "TINDERBOX_BIN_DIR", "TINDERBOX_MODE",
      "TB_FLARE_BRIDGE", "TB_CLIENT", "TB_COLOR",
    ]) delete env[k];
    const run = (args) => execFileSync(join(ROOT, "bin/tb"), args, { cwd: ROOT, env, encoding: "utf8" });
    const clean = (s) => s.split(home).join("~");

    const setupRaw = clean(run(["setup", "--defaults", "--dry-run", "--pretty"]));
    run(["setup", "--defaults", "--no-upstream", "--pretty"]);
    const doctorRaw = clean(run(["doctor", "--pretty"]));
    run(["learn", "record", "commit-style", "write one short lowercase line per commit", "--task", "task-1"]);
    run(["learn", "record", "commit-style", "write one short lowercase line per commit", "--task", "task-2"]);
    run(["learn", "record", "real-browser-qa", "verify ui changes in a real headless browser", "--task", "task-3", "--explicit"]);
    run(["learn", "record", "api-validation", "validate request payloads at route edges", "--task", "task-4", "--project", "--explicit"]);
    const learnRaw = clean(run(["learn", "list", "--pretty"]));

    return {
      setup: ansiToHtml(setupRaw),
      doctor: ansiToHtml(doctorRaw),
      learn: ansiToHtml(learnRaw),
    };
  } finally {
    rmSync(home, { recursive: true, force: true });
  }
}

// Read all 10 workflow defaults directly from cli/config.py (single source of truth).
function readDefaultsCatalog() {
  const raw = execFileSync(
    "python3",
    ["-c", `import json, sys; sys.path.insert(0, ${JSON.stringify(join(ROOT, "cli"))}); import config; print(json.dumps(config.DEFAULTS_CATALOG))`],
    { cwd: ROOT, encoding: "utf8" }
  );
  return JSON.parse(raw);
}

const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".gif": "image/gif", ".woff2": "font/woff2", ".ttf": "font/ttf" };
const server = createServer((req, res) => {
  const file = join(ROOT, decodeURIComponent(new URL(req.url, "http://x").pathname));
  if (!file.startsWith(ROOT) || !existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": TYPES[extname(file)] || "application/octet-stream" });
  res.end(readFileSync(file));
}).listen(0, "127.0.0.1");
await new Promise((r) => server.once("listening", r));
const base = `http://127.0.0.1:${server.address().port}/readme/panels/`;

const TBX = { copy: readCopy(join(HERE, "copy.md")), data: repoData(ROOT), captures: captureCli() };
const wanted = process.argv.slice(2);
const panels = readdirSync(join(HERE, "panels")).filter((f) => f.endsWith(".html")).map((f) => f.slice(0, -5))
  .filter((p) => !wanted.length || wanted.includes(p));

const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({ viewport: { width: 960, height: 1000 }, deviceScaleFactor: 2 });
await page.addInitScript((tbx) => { window.TBX = tbx; }, TBX);
mkdirSync(OUT, { recursive: true });

const encodeGif = (frames) => {
  const { width, height } = frames[0];
  const sample = new Uint8Array(frames.reduce((n, f) => n + f.data.length / 4, 0) / 4 * 4 | 0);
  let o = 0;
  for (const f of frames) for (let i = 0; i < f.data.length && o < sample.length; i += 16) sample.set(f.data.subarray(i, i + 4), o), (o += 4);
  const palette = quantize(sample.subarray(0, o), 255, { format: "rgb565" });
  const T = palette.length; palette.push([0, 0, 0]);
  const gif = GIFEncoder();
  let prev = null;
  for (const f of frames) {
    const idx = applyPalette(f.data, palette.slice(0, T), "rgb565");
    const out = new Uint8Array(idx.length);
    for (let i = 0; i < idx.length; i++) {
      const clear = f.data[i * 4 + 3] < 128;
      out[i] = clear ? T : prev && prev[i] === idx[i] ? T : idx[i];
      if (clear) idx[i] = T;
    }
    gif.writeFrame(out, width, height, { palette, delay: FRAME_MS, transparent: true, transparentIndex: T, dispose: 1, repeat: 0 });
    prev = idx;
  }
  gif.finish();
  return gif.bytes();
};

for (const name of panels) {
  await page.goto(base + name + ".html");
  await page.evaluate(() => window.panelReady);
  const shot = page.locator("#shot");
  if (ANIMATED.has(name)) {
    const n = await page.evaluate(() => window.frameCount);
    const frames = [];
    for (let i = 0; i < n; i++) {
      await page.evaluate((k) => window.setFrame(k), i);
      frames.push(PNG.sync.read(await shot.screenshot({ omitBackground: true })));
    }
    const bytes = encodeGif(frames);
    writeFileSync(join(OUT, name + ".gif"), bytes);
    console.log(`${name}.gif  ${frames[0].width}x${frames[0].height}  ${n} frames  ${(bytes.length / 1024).toFixed(0)} KB`);
  } else {
    const buf = await shot.screenshot({ omitBackground: true });
    writeFileSync(join(OUT, name + ".png"), buf);
    console.log(`${name}.png  ${(buf.length / 1024).toFixed(0)} KB`);
  }
}
await browser.close();
server.close();

// README.md from the template, plus dual-theme SVG diagrams.
const { copy, data } = TBX;
const txt = (k) => (copy[k] === "NONE" ? "" : !copy[k] || copy[k] === "TODO" ? `TODO: ${k}` : copy[k].replace(/\n\s*\n/g, "\n\n"));
const cell = (s) => s.replace(/\|/g, "\\|").replace(/\s+/g, " ").trim();
const skillPath = (name) => data.router.some((s) => s.name === name)
  ? `plugins/tinderbox/skills/${name}/SKILL.md` : `skills/${name}/SKILL.md`;
const link = (name) => `[${name}](${skillPath(name)})`;

const readDescription = (file) => {
  const fm = readFileSync(file, "utf8").match(/^---\n([\s\S]*?)\n---/)[1];
  const m = fm.match(/^description:[ \t]*(.*(?:\n[ \t]+.*)*)/m);
  return m ? m[1].replace(/^(>-?|\|-?)\s*/, "").replace(/\s+/g, " ").replace(/^["']|["']$/g, "").trim() : "";
};
const upstreamDesc = (src, name) => {
  const [owner, repo] = src.source.replace(/\/$/, "").split("/").slice(-2);
  const sub = (JSON.parse(readFileSync(join(ROOT, "upstream/sources.json"), "utf8")).skills
    .find((s) => s.source === src.source).skills.find((k) => k.name === name) || {}).path;
  for (const f of [join(process.env.HOME, ".local/share/tinderbox/sources", `${repo}-${owner}`, sub || "", "SKILL.md"),
    join(process.env.HOME, ".agents/skills", name, "SKILL.md")]) {
    try { return readDescription(f); } catch {}
  }
  return "";
};

// Human-friendly 1-line summaries for people reading the README (fallback to SKILL.md description).
const SKILL_BLURBS = {
  "commit-style": "keep git commit messages to one short, plain, lowercase line",
  "fl1nt-design-v2": "apply the fl1nt.dev v2 midnight violet design language when explicitly requested",
  "flint-mode": "optional personal engineering mode for development tasks and handoffs",
  "hype-video": "make a trailer or release video from the idea to a rendered, checked mp4",
  "learn": "turn repeated corrections and explicit rules into shared preferences",
  "share-file": "upload deliverables and hand back a verified share link",
  "swarm": "coordinate parallel agent swarms when maximum parallelism is requested",
  "ui-content": "tighten screen copy, hierarchy and wording before and after building ui",
  "visual-polish-loop": "iterative browser visual polish loop with independent review passes",
  "council": "run multi-model reviews across claude, codex and gemini",
  "file-pr": "format and validate pull request titles and bodies",
  "leaving-pr-comments": "write direct, grounded github pull request comments",
  "delivery": "own a task end to end in an isolated worktree through verification",
  "pr-follow-through": "see open prs through ci, inline comments and review bots",
  "render-qa": "verify code-rendered video, canvas and media deliverables visually",
  "visual-qa": "check changed web ui in headless playwright on desktop and mobile",
  "vercel-react-best-practices": "react and next.js performance optimization patterns",
  "vercel-composition-patterns": "scalable react component composition patterns",
  "web-design-guidelines": "web interface accessibility and ux compliance review",
};
const blurb = (name, fallback) => SKILL_BLURBS[name] || fallback || "";

// Single source of truth for all 10 workflow defaults from cli/config.py.
const ENFORCER_META = {
  deliver: { label: "delivery", link: link("delivery"), kind: "pink" },
  visual_qa: { label: "visual-qa", link: link("visual-qa"), kind: "pink" },
  worktrees: { label: "delivery", link: link("delivery"), kind: "pink" },
  identity: { label: "router/core", link: "[router/core.md](router/core.md)", kind: "purp" },
  pr_follow_through: { label: "pr-follow-through", link: link("pr-follow-through"), kind: "pink" },
  git_asked: { label: "delivery", link: link("delivery"), kind: "pink" },
  official_docs: { label: "context7", link: "[context7](https://github.com/upstash/context7)", kind: "cyan" },
  ui_content: { label: "ui-content", link: link("ui-content"), kind: "pink" },
  share_files: { label: "share-file", link: link("share-file"), kind: "pink" },
  swarm: { label: "swarm", link: link("swarm"), kind: "pink" },
};
const defaultItems = readDefaultsCatalog().map((d) => {
  const m = ENFORCER_META[d.id] || { label: "router/core", link: "[router/core.md](router/core.md)", kind: "purp" };
  return { ...d, enforcerLabel: m.label, enforcerLink: m.link, enforcerKind: m.kind };
});
const defaultsTable =
  "| default | what it does | enforced by |\n| --- | --- | --- |\n" +
  defaultItems.map((d) => `| **${cell(d.label)}** (\`${d.id}\`) | ${cell(d.detail)} | ${d.enforcerLink} |`).join("\n");

// Skill-layer architecture diagram (inside spoiler under "how a task flows").
const kits = data.pinned.filter((s) => !/tstack/i.test(s.name)).flatMap((s) => s.skills);
const LAYERS = [
  { name: "always loaded", nodes: ["CLAUDE.md", "AGENTS.md", "tb learn list"].map((name) => ({ name, kind: "own" })) },
  { name: "router", hub: { name: "delivery", kind: "own" },
    nodes: data.router.map((s) => s.name).filter((n) => n !== "delivery").map((name) => ({ name, kind: "own" })) },
  { name: "method", nodes: [{ name: "tb", kind: "own" }, { name: "tstack", kind: "up" },
    ...data.own.map((s) => ({ name: s.name, kind: "own" }))] },
  { name: "domain kits", nodes: kits.map((name) => ({ name, kind: "up" })) },
];

for (const theme of ["dark", "light"]) {
  writeFileSync(join(OUT, `flow-${theme}.svg`), flowSvg(ROOT, LAYERS, theme));
  writeFileSync(join(OUT, `compare-${theme}.svg`), compareSvg(ROOT, theme));
  writeFileSync(join(OUT, `preferences-${theme}.svg`), preferencesSvg(ROOT, theme));
  writeFileSync(join(OUT, `taskflow-${theme}.svg`), taskflowSvg(ROOT, theme));
  writeFileSync(join(OUT, `toolkit-${theme}.svg`), toolkitSvg(ROOT, theme));
  writeFileSync(join(OUT, `defaults-${theme}.svg`), defaultsSvg(ROOT, defaultItems, theme));
}
console.log("flow, compare, preferences, taskflow, toolkit, defaults SVGs (dark + light)");

const short = (s) => s.name.replace("Theo Browne's ", "").replace(" agent skills", "");
const repoLink = (s) => `[${s.source.replace("https://github.com/", "")}](${s.source})`;
const inside = [
  "| | skills |", "| --- | --: |",
  `| **mine** · [skills/](skills) | ${data.own.length} |`,
  `| **tinderbox plugin** · [plugins/tinderbox/](plugins/tinderbox) | ${data.router.length} |`,
  ...data.pinned.map((s) => { const n = data.modified.filter((m) => m.from === s.name).length;
    return `| **${short(s).toLowerCase()}** · ${repoLink(s)} @ \`${s.pin.slice(0, 7)}\`${n ? `, ${n} modified` : ""} | ${s.skills.length} |`; }),
  `| **total** | **${data.counts.total}** |`,
].join("\n");

// Deduplicated skill tables: modified upstream skills appear once under their upstream source.
const table = (title, rows) => `**${title}**\n\n| skill | what it does |\n| --- | --- |\n` + rows.map(([n, d]) => `| ${n} | ${cell(d || "")} |`).join("\n");
const tables = [
  table("mine", data.own.map((s) => [link(s.name), blurb(s.name, s.description)])),
  table("tinderbox plugin", data.router.map((s) => [link(s.name), blurb(s.name, s.description)])),
  ...data.pinned.map((s) =>
    table(
      `${short(s).toLowerCase()} (${s.license.replace("see upstream LICENSE", "upstream license").toLowerCase()})`,
      s.skills.map((n) => {
        const mod = data.modified.find((m) => m.name === n);
        return mod
          ? [`${link(n)} · modified`, blurb(n, mod.description)]
          : [`\`${n}\``, blurb(n, upstreamDesc(s, n))];
      })
    )
  ),
].join("\n\n");

const vars = {
  ...Object.fromEntries(Object.keys(copy).map((k) => [k, txt(k)])),
  "defaults-table": defaultsTable,
  "inside-table": inside,
  "skill-tables": tables,
  "flow-alt": flowAlt(LAYERS),
  "compare-alt": compareAlt,
  "preferences-alt": preferencesAlt,
  "taskflow-alt": taskflowAlt,
  "toolkit-alt": toolkitAlt,
  "defaults-alt": defaultsAlt(defaultItems),
  "count-total": String(data.counts.total),
  "count-mine": String(data.counts.own + data.counts.router),
  "count-pinned": String(data.counts.pinned),
  "manual": data.manual.map((m) => m.replace(/ \(.*\)$/, "").toLowerCase()).join(" and "),
};
const readme = readFileSync(join(HERE, "README.template.md"), "utf8")
  .replace(/\{\{([\w-]+)\}\}/g, (_, k) => (k in vars ? vars[k] : `{{${k}}}`))
  .replace(/\n{3,}/g, "\n\n");
writeFileSync(join(ROOT, "README.md"), readme);
console.log("README.md");
