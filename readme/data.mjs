// Facts the panels show, read from the repo so they never drift from what ships.
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { join } from "node:path";

const frontmatter = (file) => {
  const m = readFileSync(file, "utf8").match(/^---\n([\s\S]*?)\n---/);
  const out = {};
  if (!m) return out;
  let key = null;
  for (const line of m[1].split("\n")) {
    const kv = line.match(/^([\w-]+):\s*(.*)$/);
    if (kv) { key = kv[1]; out[key] = kv[2].replace(/^(>-?|\|-?)$/, "").replace(/^["']|["']$/g, ""); }
    else if (key && /^\s/.test(line)) out[key] = (out[key] + " " + line.trim()).trim();
  }
  return out;
};

const skillsIn = (dir) => existsSync(dir)
  ? readdirSync(dir).filter((n) => existsSync(join(dir, n, "SKILL.md"))).sort()
      .map((name) => ({ name, description: frontmatter(join(dir, name, "SKILL.md")).description || "" }))
  : [];

// Counts only what scripts/install.sh --all installs: your skills, the router
// plugin, pinned git skills (not the manual Remotion/Playwright steps).
export function repoData(root) {
  const published = skillsIn(join(root, "skills"));
  const router = skillsIn(join(root, "plugins/tinderbox/skills"));
  const sources = JSON.parse(readFileSync(join(root, "upstream/sources.json"), "utf8"));
  const pinned = sources.skills.filter((s) => s.source.startsWith("https://")).map((s) => ({
    name: s.name, source: s.source, pin: s.pin, license: s.license,
    skills: s.skills.map((k) => (typeof k === "string" ? k : k.name)),
  }));
  const manual = sources.skills.filter((s) => !s.source.startsWith("https://")).map((s) => s.name);
  const pinnedCount = pinned.reduce((n, s) => n + s.skills.length, 0);
  // skills/<name> that shares a pinned skill's name is your modified copy of it;
  // it counts once, under its upstream source.
  const upstreamOf = (name) => pinned.find((s) => s.skills.includes(name));
  const own = published.filter((s) => !upstreamOf(s.name));
  const modified = published.filter((s) => upstreamOf(s.name)).map((s) => ({ ...s, from: upstreamOf(s.name).name }));
  return {
    own, modified, router, pinned, manual,
    counts: {
      own: own.length, modified: modified.length, router: router.length, pinned: pinnedCount,
      total: own.length + router.length + pinnedCount,
    },
  };
}

// readme/copy.md: one "## key" heading per piece of copy, the text below it.
// A value of TODO renders as a visible placeholder.
export function readCopy(file) {
  const copy = {};
  let key = null;
  for (const line of readFileSync(file, "utf8").split("\n")) {
    const h = line.match(/^## (\S+)\s*$/);
    if (h) { key = h[1]; copy[key] = ""; continue; }
    if (key && !line.startsWith("<!--")) copy[key] += line + "\n";
  }
  for (const k of Object.keys(copy)) copy[k] = copy[k].trim();
  return copy;
}
