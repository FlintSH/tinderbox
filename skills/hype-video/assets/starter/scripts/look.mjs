#!/usr/bin/env node
// look.mjs <composition> <frames> [out.png]   renders chosen frames and puts them on a contact sheet, more than one if they don't fit
//   composition: Main, or scene-<id>. frames: "0,40,80", "0-240/20", or both, comma separated
//   SCALE=0.5 (default) is quick, four frames in a row. SCALE=1 is for type and edges, one frame a row. SCALE=2 is the 4K file, each frame for itself.
//   COLS=2 sets the frames in a row. SINGLE=1 also keeps every frame.
//   USER_TAG=<name> gives each person on a shared checkout a bundle of their own.
// Bundles again only when the source changed. Waits for its turn on the machine by itself (scripts/turn.sh).
import { spawnSync } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { entryFor, root } from "./entry.mjs";

if (!process.env.IN_TURN) {
  const r = spawnSync(path.join(root, "scripts/turn.sh"), [process.execPath, ...process.argv.slice(1)], { stdio: "inherit" });
  process.exit(r.status ?? 1);
}
const [id, spec, outArg] = process.argv.slice(2);
if (!id || !spec) throw new Error("usage: look.mjs <Main | scene-id> <frames> [out.png]");
const frames = spec.split(",").flatMap((p) => {
  const m = p.match(/^(\d+)-(\d+)(?:\/(\d+))?$/);
  if (!m) return [Number(p)];
  const out = [];
  for (let i = +m[1]; i <= +m[2]; i += +(m[3] ?? 1)) out.push(i);
  return out;
});
const scale = Number(process.env.SCALE ?? 0.5);
const { bundle } = await import("@remotion/bundler");
const { openBrowser, renderStill, selectComposition } = await import("@remotion/renderer");

const hash = crypto.createHash("sha1");
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)).forEach((e) => {
  const p = path.join(d, e.name);
  if (e.isDirectory()) return walk(p);
  const s = fs.statSync(p);
  hash.update(`${p} ${s.size} ${s.mtimeMs}\n`);
});
walk(path.join(root, "src"));
walk(path.join(root, "public"));
const key = hash.digest("hex").slice(0, 12);
const entryPoint = (id.startsWith("scene-") && entryFor(id.slice(6))) || path.join(root, "src/index.ts");
const serveUrl = path.join(root, "build", `look-${process.env.USER_TAG ?? "x"}-${path.basename(entryPoint).split(".")[0]}`);
const mark = path.join(serveUrl, ".key");
if (!fs.existsSync(mark) || fs.readFileSync(mark, "utf8") !== key) {
  fs.rmSync(serveUrl, { recursive: true, force: true });
  await bundle({ entryPoint, outDir: serveUrl, rspack: true });
  fs.writeFileSync(mark, key);
}
const dir = path.join(root, "out", "look", `${id}-${process.env.USER_TAG ?? "x"}`);
fs.mkdirSync(dir, { recursive: true });
const browser = await openBrowser("chrome");
const composition = await selectComposition({ serveUrl, id, puppeteerInstance: browser });
const files = [];
const queue = [...new Set(frames)].filter((f) => f >= 0 && f < composition.durationInFrames);
const worker = async () => {
  for (let f = queue.shift(); f !== undefined; f = queue.shift()) {
    const output = path.join(dir, `f${String(f).padStart(4, "0")}.png`);
    await renderStill({ composition, serveUrl, output, frame: f, scale, puppeteerInstance: browser, overwrite: true, timeoutInMilliseconds: 120000 });
    files.push([f, output]);
  }
};
await Promise.all(Array.from({ length: Math.min(4, queue.length) }, worker));
await browser.close({ silent: true });
files.sort((a, b) => a[0] - b[0]);
if (!files.length) throw new Error(`no such frames, ${id} has 0 to ${composition.durationInFrames - 1}`);
if (files.length === 1 || scale > 1) for (const [, p] of files) console.log(p);
else {
  const out = path.resolve(outArg ?? path.join(root, "out", "look", `${id}.png`));
  const cols = String(process.env.COLS ?? (scale < 1 ? 4 : 1));
  const r = spawnSync("python3", [path.join(root, "scripts/sheet.py"), out, cols, ...files.map(([f, p]) => `${f}=${p}`)], { stdio: "inherit" });
  if (r.status) process.exit(r.status);
  if (!process.env.SINGLE) for (const [, p] of files) fs.rmSync(p);
}
