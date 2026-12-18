import { fill, overview, record, take, tree, watching } from "./activity.mjs";

const names = new Set([
  /*SKILLS*/
]);
const OPEN_KEY = "tinderbox.panel.open";
const LIMIT = 60;
const POLL = 60_000;
const RETRY = 5 * 60_000;

// What is known of each thread, the one in view and the ones its subagents ran
// in: see record() in activity.mjs. A record is added to as items finish, and
// the thread is read from its transcript only when the record has a hole. The
// browser keeps a copy, so a thread opened again, even after a restart, shows
// at once what it showed before.
const KNOWN = new Map();
const KEEP = 400;
const DB = "tinderbox";
const STORE = "threads";
// Stored records are dropped when this changes. Raise the number when a record
// is shaped differently or items are read differently. A build that knows
// other skills counts too.
const SIGN = "1 " + [...names].sort().join(" ");

let db = null;
let warm = false;
const unsaved = new Set();
let saving = 0;
let savingAt = Infinity;

const settle = (request) =>
  new Promise((done, fail) => {
    request.onsuccess = request.oncomplete = () => done(request.result);
    request.onerror = request.onabort = () => fail(request.error);
  });

async function recall() {
  const opening = indexedDB.open(DB, 1);
  opening.onupgradeneeded = () => opening.result.createObjectStore(STORE);
  const base = await settle(opening);
  base.onversionchange = () => {
    base.close();
    if (db === base) db = null;
  };
  // One record at a time, so that a full store never holds the page up. The
  // format is the first key: nothing after it is read if it does not match.
  const walk = base.transaction(STORE).objectStore(STORE).openCursor();
  const found = [];
  let match = false;
  walk.onsuccess = () => {
    const at = walk.result;
    if (!at) return;
    const rec = at.value;
    if (at.key === "") match = rec === SIGN;
    // What was read meanwhile is newer than what was stored.
    else if (!KNOWN.has(at.key) && rec?.sum?.seen instanceof Set && Array.isArray(rec.subs)) found.push([at.key, rec]);
    if (match) at.continue();
  };
  await settle(walk.transaction);
  if (match) {
    found.sort((a, b) => (a[1].at ?? 0) - (b[1].at ?? 0));
    for (const [key, rec] of found) KNOWN.set(key, rec);
  } else {
    const fresh = base.transaction(STORE, "readwrite").objectStore(STORE);
    fresh.clear();
    fresh.put(SIGN, "");
  }
  db = base;
  if (unsaved.size) later(1000);
}

// Storage is a convenience. Without it, or when it is slow to open, a thread
// is read when it is opened.
const ready = Promise.race([recall().catch(() => {}), new Promise((done) => setTimeout(done, 1000))]).then(() => {
  warm = true;
});

function later(wait) {
  const at = Date.now() + wait;
  if (at >= savingAt) return;
  clearTimeout(saving);
  savingAt = at;
  saving = setTimeout(flush, wait);
}

// Write what changed, all of it at once. A write that is lost costs little:
// the record it leaves behind is older, and is caught up or read again.
function flush() {
  clearTimeout(saving);
  savingAt = Infinity;
  if (!db || !unsaved.size) return;
  try {
    // Nothing here is worth waiting for the disk.
    const store = db.transaction(STORE, "readwrite", { durability: "relaxed" }).objectStore(STORE);
    for (const key of unsaved) {
      const rec = KNOWN.get(key);
      if (rec) store.put(rec, key);
      else store.delete(key);
    }
  } catch {
    /* Storage can fail or fill up. */
  }
  unsaved.clear();
}
addEventListener("pagehide", flush);
document.addEventListener("visibilitychange", () => document.hidden && flush());

// Hold on to a record, the most recent last, and let the oldest go.
function keep(key, rec, wait = 1000) {
  rec.at = Date.now();
  KNOWN.delete(key);
  KNOWN.set(key, rec);
  if (KNOWN.size > KEEP) {
    const [oldest] = KNOWN.keys();
    KNOWN.delete(oldest);
    unsaved.add(oldest);
  }
  unsaved.add(key);
  later(wait);
}

// A thread's own items from its transcript. A fork also carries its parent's.
function ownItems(result, id) {
  if (result?._tag !== "Success" || result.value?.threadId !== id) throw Error();
  return result.value.items
    .filter((row) => row.visibility !== "inherited")
    .map((row) => row.item)
    .filter((i) => i?.threadId === id);
}

// A settled subagent is read once. One still working can record more: it is
// read again, less often while nothing new turns up. A failed read gets
// another try later. A record that lost its place since, as the thread in
// view, is read again too.
function due(node, now) {
  const entry = node.entry;
  if (!entry || entry.stamp !== node.stamp) return true;
  if (entry.failed) return now - entry.read >= RETRY;
  if (!entry.whole) return true;
  return node.working && now - entry.read >= POLL * 2 ** Math.min(entry.quiet ?? 0, 4);
}

// What a read of a subagent's thread found, to tell when one finds nothing new.
const found = (entry) => entry.sum.seen.size + " " + entry.subs.map((ref) => ref.key + " " + ref.stamp).join("\n");

// Lucide icons, the set T3 uses. Static markup only.
const ICONS = {
  box:
    '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  preference:
    '<line x1="21" x2="14" y1="4" y2="4"/><line x1="10" x2="3" y1="4" y2="4"/><line x1="21" x2="12" y1="12" y2="12"/><line x1="8" x2="3" y1="12" y2="12"/><line x1="21" x2="16" y1="20" y2="20"/><line x1="12" x2="3" y1="20" y2="20"/><line x1="14" x2="14" y1="2" y2="6"/><line x1="8" x2="8" y1="10" y2="14"/><line x1="16" x2="16" y1="18" y2="22"/>',
  skill:
    '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
  changed: '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  added: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  removed: '<path d="M5 12h14"/>',
  chose: '<path d="M20 6 9 17l-5-5"/>',
  declined: '<circle cx="12" cy="12" r="9"/><path d="m5.6 5.6 12.8 12.8"/>',
  learned:
    '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
  bot: '<path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>',
};

const STYLE = `
:host{display:block;min-width:0;font:inherit;font-size:12px;line-height:1.4;color:var(--foreground,currentColor);
  --tb-muted:var(--muted-foreground,color-mix(in srgb,currentColor 62%,transparent));
  --tb-line:var(--border,color-mix(in srgb,currentColor 12%,transparent));
  --tb-fill:color-mix(in srgb,var(--foreground,currentColor) 4.5%,transparent);
  --tb-press:color-mix(in srgb,var(--foreground,currentColor) 9%,transparent);
  --tb-hover:var(--accent,color-mix(in srgb,currentColor 7%,transparent));
  border-top:1px solid var(--tb-line);-webkit-app-region:no-drag}
:host([hidden]){display:none}
*{box-sizing:border-box}
svg{width:13px;height:13px;flex:none;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer;text-align:left}
button:focus-visible{outline:2px solid var(--ring,currentColor);outline-offset:1px}
.head:focus-visible,.row:focus-visible{outline-offset:-2px}
.head{display:flex;align-items:center;gap:7px;width:100%;padding:9px 12px;font-weight:500}
.head .mark{width:14px;height:14px;color:var(--tb-muted)}
.head .sum{margin-left:auto;color:var(--tb-muted);font-weight:400;font-size:11px;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chev{width:12px;height:12px;color:var(--tb-muted);transition:transform .15s ease}
.head .chev{width:13px;height:13px}
[aria-expanded="false"]>.chev,[aria-expanded="false"]>.tail .chev{transform:rotate(-90deg)}
.head .busy{width:6px;height:6px;border-radius:50%;background:var(--tb-muted);opacity:.7;animation:pulse 1s ease-in-out infinite alternate}
@keyframes pulse{to{opacity:.15}}
.body{padding:0 12px 10px;max-height:min(62vh,640px);overflow:auto;overscroll-behavior:contain}
.body[hidden]{display:none}
.rows{list-style:none;margin:0;padding:0}
.row{display:grid;grid-template-columns:13px minmax(0,1fr) auto;align-items:center;gap:1px 7px;width:calc(100% + 12px);margin:0 -6px;padding:4px 6px;border-radius:6px}
.row>svg{color:var(--tb-muted)}
.row .name{font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fx{grid-column:2/-1;display:flex;align-items:center;gap:5px;min-width:0;white-space:nowrap}
.fx svg{width:12px;height:12px}
.fx .v span{overflow:hidden;text-overflow:ellipsis}
.fx .n{flex:none;margin-left:auto;padding-left:6px;color:var(--tb-muted);font-size:11px;font-variant-numeric:tabular-nums}
.tail{display:flex;align-items:center;gap:4px;color:var(--tb-muted)}
.tail svg{width:12px;height:12px}
.bots{display:inline-flex}
.v{display:inline-flex;align-items:center;gap:5px;min-width:0}
.old{color:var(--tb-muted);text-decoration:line-through;text-decoration-color:color-mix(in srgb,currentColor 55%,transparent)}
.swatch{width:11px;height:11px;border-radius:3px;flex:none;box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--foreground,currentColor) 22%,transparent)}
.act.changed,.act.chose{color:var(--info-foreground,var(--info,currentColor))}
.act.added,.act.on{color:var(--success-foreground,var(--success,currentColor))}
.act.removed{color:var(--destructive-foreground,var(--destructive,currentColor))}
.act.declined,.act.wait{color:var(--warning-foreground,var(--warning,currentColor))}
.act.off{color:var(--tb-muted)}
.chips{display:flex;flex-wrap:wrap;gap:4px}
.rows:not(:empty)+.chips:not(:empty){margin-top:8px}
.chip{display:inline-flex;align-items:center;gap:5px;max-width:100%;padding:2px 8px 2px 6px;border-radius:999px;background:var(--tb-fill);font-size:11px;white-space:nowrap}
.chip svg{width:12px;height:12px;color:var(--tb-muted)}
.chip .x{color:var(--tb-muted);font-variant-numeric:tabular-nums}
.chip.quiet{background:none;box-shadow:inset 0 0 0 1px var(--tb-line);color:var(--tb-muted)}
.chip.bare{padding-left:8px}
.chip[aria-expanded="true"]{box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--foreground,currentColor) 45%,transparent);color:inherit}
.chip.more[aria-expanded="true"]{background:var(--tb-fill);box-shadow:none}
.head:active,.row:active{background:var(--tb-hover)}
.chip:active,.chip.quiet:active,.chip.more:active{background:var(--tb-press)}
@media (hover:hover){.head:hover,.row:hover{background:var(--tb-hover)}.chip:hover,.chip.quiet:hover,.chip.more:hover{background:var(--tb-press)}}
.detail{margin:2px 0 6px;padding:9px 10px;border-radius:8px;background:var(--tb-fill)}
.spot>.detail{margin:8px 0 0}
.detail.fresh{animation:rise .14s ease-out}
@keyframes rise{from{opacity:0;transform:translateY(-3px)}}
.title{display:flex;align-items:center;gap:6px;font-weight:500}
.title svg{color:var(--tb-muted)}
.blk+.blk{margin-top:8px;padding-top:8px;border-top:1px solid var(--tb-line)}
.title+.blk{margin-top:4px}
.value{display:flex;align-items:flex-start;gap:6px;overflow-wrap:anywhere}
.value .act,.value .to{margin-top:2px}
.value .v{align-items:flex-start}
.value .swatch{margin-top:3px}
.value.diff{display:grid;grid-template-columns:13px minmax(0,1fr);gap:3px 6px}
.value .gut{width:13px}
.value .to{width:12px;height:12px;color:var(--tb-muted)}
.note,.meta,.rule{color:var(--tb-muted);font-size:11px;line-height:1.45;overflow-wrap:anywhere}
.note,.meta{margin-top:4px}
.meta time{white-space:nowrap}
.by{display:flex;gap:5px;min-width:0;margin-top:4px;color:var(--tb-muted);font-size:11px;line-height:1.45}
.by:first-child{margin-top:0}
.by svg{width:12px;height:12px;margin-top:2px}
.by.self{padding-left:17px}
.by .who{overflow-wrap:anywhere}
.by .r{margin-left:auto;padding-left:8px;white-space:nowrap}
.quiet-line,.warn{margin:8px 0 0;font-size:11px;line-height:1.45}
.quiet-line{color:var(--tb-muted)}
.warn{color:var(--warning-foreground,var(--tb-muted))}
.quiet-line+.quiet-line,.warn+.warn,.quiet-line+.warn{margin-top:2px}
@media (pointer:coarse){.head{padding-block:12px}.row{padding-block:8px}.chips{gap:8px}.chip{padding-block:6px}}
@media (prefers-reduced-motion:reduce){.head .busy,.detail.fresh{animation:none}.chev{transition:none}}
`;

// An icon is decoration unless a label says it carries meaning of its own.
// Each one is parsed once and copied from then on.
const SHAPES = {};
function svg(name, cls, label) {
  let shape = SHAPES[name];
  if (!shape) {
    shape = SHAPES[name] = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    shape.setAttribute("viewBox", "0 0 24 24");
    shape.innerHTML = ICONS[name] ?? "";
  }
  const node = shape.cloneNode(true);
  if (label) {
    node.setAttribute("role", "img");
    node.setAttribute("aria-label", label);
  } else node.setAttribute("aria-hidden", "true");
  if (cls) node.setAttribute("class", cls);
  return node;
}

function h(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props ?? {})) {
    if (value == null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat(2))
    if (child != null && child !== false)
      node.append(typeof child === "string" ? document.createTextNode(child) : child);
  return node;
}

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const KIND = { preference: "Preference", skill: "Skill" };
const ACTION = { changed: "Changed to", added: "Added", removed: "Removed", chose: "Chose", declined: "Declined" };

// A value like "green accent #22c55e" or "teal" gets a swatch of that color.
const NOT_COLORS = new Set(["transparent", "currentcolor", "inherit", "initial", "unset", "revert", "none", "auto"]);
export function colorOf(text) {
  if (typeof text !== "string" || typeof CSS === "undefined") return null;
  const hex = text.match(/#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b/i);
  if (hex) return hex[0];
  const fn = text.match(/\b(?:rgba?|hsla?|oklch|oklab|lab|lch)\([^)]*\)/i);
  if (fn && CSS.supports("color", fn[0])) return fn[0];
  for (const word of text.toLowerCase().match(/[a-z]{3,}/g) ?? [])
    if (!NOT_COLORS.has(word) && CSS.supports("color", word)) return word;
  return null;
}

function ago(time) {
  const minutes = Math.round((Date.now() - time) / 60000);
  return minutes < 1
    ? "now"
    : minutes < 60
      ? minutes + "m"
      : minutes < 60 * 24
        ? Math.round(minutes / 60) + "h"
        : new Date(time).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function when(created) {
  const time = created && Date.parse(created.replace(" ", "T") + "Z");
  if (!time || Number.isNaN(time)) return null;
  return h("time", { datetime: new Date(time).toISOString(), title: new Date(time).toLocaleString(), text: ago(time) });
}

function swatch(color) {
  const node = h("span", { class: "swatch", "aria-hidden": "true" });
  node.style.background = color;
  return node;
}

function value(text, cls) {
  if (!text) return null;
  const color = colorOf(text);
  return h("span", { class: "v " + (cls ?? "") }, color ? swatch(color) : null, h("span", { text }));
}

// What a change left behind: the text that was removed or turned down, or
// the text that came in.
const outcome = ({ action, from, to }) =>
  action === "removed" || action === "declined" ? from ?? to : to ?? from;

// A change in one line. A change of color keeps the swatch it came from.
function effect(change) {
  const { action } = change;
  const was = action === "changed" ? colorOf(change.from) : null;
  return [
    was ? swatch(was) : null,
    svg(action, "act " + action, ACTION[action] ?? action),
    value(outcome(change), action === "removed" ? "old" : ""),
  ];
}

function lesson({ active, change }) {
  const [cls, text] =
    change === "undo"
      ? ["off", "Undone"]
      : active || change === "restore"
        ? ["on", "Learned"]
        : ["wait", "Noted, needs a repeat"];
  return [svg("learned", "act " + cls), h("span", { class: "v" }, h("span", { text }))];
}

// Marks an entry that subagents are behind. Their names are a hover away, and
// in the detail.
function bots(agents) {
  if (!agents.length) return null;
  return h(
    "span",
    { class: "bots", title: agents.join("\n") },
    svg("bot", null, "From " + plural(agents.length, "subagent")),
  );
}

// A preference or skill that changed something: its name, then its latest
// change in one line, with how many more there are.
function row(item, open) {
  return h(
    "button",
    {
      class: "row",
      type: "button",
      "data-id": item.id,
      "aria-expanded": String(open),
      "aria-controls": open && "tb-detail",
    },
    svg(item.kind, null, KIND[item.kind]),
    h("span", { class: "name", text: item.name }),
    h("span", { class: "tail" }, bots(item.agents), svg("chevron", "chev")),
    // Open, the detail below says it in full.
    open && item.total
      ? null
      : h(
          "span",
          { class: "fx" },
          item.total ? effect(item.changes.at(-1)) : lesson(item.learned),
          item.total > 1
            ? h("span", { class: "n", title: plural(item.total, "change"), text: "+" + (item.total - 1) })
            : null,
        ),
  );
}

// One that was used without a recorded change. An outline means it went no
// further than being read, for a skill, or loaded, for a preference.
function chip(item, open) {
  const calls = item.uses.reduce((sum, use) => sum + use.calls, 0);
  const loaded = item.kind === "preference" && !item.applied.length;
  return h(
    "button",
    {
      class: "chip" + (loaded ? " quiet bare" : item.kind === "skill" && !calls ? " quiet" : ""),
      type: "button",
      "data-id": item.id,
      "aria-expanded": String(open),
      "aria-controls": open && "tb-detail",
    },
    loaded ? null : svg(item.kind, null, KIND[item.kind]),
    item.name,
    calls > 1 ? h("span", { class: "x", text: "×" + calls }) : null,
    bots(item.agents),
  );
}

// Who something came from. A subagent started by another is named by the path
// down to it.
function who(by, right) {
  return h(
    "div",
    { class: "by" + (by ? "" : " self") },
    by ? svg("bot", null, "Subagent") : null,
    h("span", { class: "who", text: by ?? "This thread" }),
    right ? h("span", { class: "r", text: right }) : null,
  );
}

const usage = ({ calls, reads }) =>
  [calls && plural(calls, "call"), reads && plural(reads, "read")].filter(Boolean).join(" · ");

function changeBlock(change) {
  const { action, from, to } = change;
  const line = h("div", { class: "value" });
  if (action === "changed") {
    line.classList.add("diff");
    line.append(h("span", { class: "gut" }), value(from, "old") ?? "", svg("changed", "to"), value(to) ?? "");
    line.setAttribute("aria-label", `Changed from ${from} to ${to}`);
  } else {
    line.append(svg(action, "act " + action), value(outcome(change), action === "removed" ? "old" : "") ?? "");
    line.setAttribute("aria-label", `${ACTION[action] ?? action} ${outcome(change)}`);
  }
  const time = when(change.created);
  return h(
    "div",
    { class: "blk" },
    line,
    change.note ? h("div", { class: "note", text: change.note }) : null,
    h("div", { class: "meta" }, change.target, time ? " · " : null, time),
    change.own && change.by.length ? who(null) : null,
    change.by.map((name) => who(name)),
  );
}

// Everything about one entry: its changes in full with who made them, the
// rule behind a preference, and how a skill was used. Under the chips it also
// says which chip it is for.
function detail(item, titled) {
  // Changes already name their subagents; a skill without any names its users.
  const users = item.total ? [] : item.uses.filter((use) => use.by);
  const total = item.uses.reduce(
    (sum, use) => ({ calls: sum.calls + use.calls, reads: sum.reads + use.reads }),
    { calls: 0, reads: 0 },
  );
  const appliers = item.total ? [] : item.applied.filter(Boolean);
  return h(
    "div",
    { class: "detail", id: "tb-detail" },
    titled ? h("div", { class: "title" }, svg(item.kind), item.name) : null,
    item.changes.map(changeBlock),
    item.rule ? h("div", { class: "blk rule", text: item.rule }) : null,
    item.learned?.by ? h("div", { class: "blk" }, who(item.learned.by)) : null,
    users.length
      ? h("div", { class: "blk" }, item.uses.map((use) => who(use.by, usage(use))))
      : item.uses.length
        ? h("div", { class: "blk rule", text: total.calls ? usage(total) : "Read, not invoked" })
        : null,
    appliers.length ? h("div", { class: "blk" }, appliers.map((name) => who(name))) : null,
  );
}

// Bring a container's children in line with the blocks it should hold. A block
// that reads the same as before keeps its node, so only what changed is drawn.
function patch(box, blocks) {
  const wanted = new Set();
  for (const block of blocks) wanted.add(block.key);
  const old = new Map();
  for (const node of [...box.children]) {
    if (wanted.has(node.tbKey)) old.set(node.tbKey, node);
    else node.remove();
  }
  let at = box.firstElementChild;
  for (const { key, sig, make } of blocks) {
    const was = old.get(key);
    if (was?.tbSig === sig) {
      if (was === at) at = at.nextElementSibling;
      else box.insertBefore(was, at);
      continue;
    }
    const node = make();
    node.tbKey = key;
    node.tbSig = sig;
    if (was && was === at) {
      at = at.nextElementSibling;
      was.replaceWith(node);
    } else {
      was?.remove();
      box.insertBefore(node, at);
    }
  }
}

// Written only when it differs, so a redraw that changes nothing costs nothing.
const attr = (node, name, value) => node.getAttribute(name) !== value && node.setAttribute(name, value);
const text = (node, value) => node.textContent !== value && (node.textContent = value);

class Panel extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    let stored = null;
    try {
      stored = localStorage.getItem(OPEN_KEY);
    } catch {
      /* Storage can be unavailable. */
    }
    this.open = stored !== "false";
    this.busy = h("span", { class: "busy", hidden: true, "aria-hidden": "true" });
    this.sum = h("span", { class: "sum" });
    this.head = h(
      "button",
      { class: "head", type: "button", "aria-controls": "tb-body" },
      svg("box", "mark"),
      h("span", { text: "Tinderbox" }),
      this.busy,
      this.sum,
      svg("chevron", "chev"),
    );
    this.head.onclick = () => this.toggle();
    this.rows = h("ul", { class: "rows" });
    this.chips = h("div", { class: "chips" });
    this.spot = h("div", { class: "spot" });
    this.notes = h("div", { class: "notes" });
    this.body = h("div", { class: "body", id: "tb-body" }, this.rows, this.chips, this.spot, this.notes);
    // One entry is open at a time: selecting another moves the detail to it.
    this.body.onclick = (event) => {
      const id = event.target.closest?.("[data-id]")?.dataset.id;
      if (!id) return;
      if (id === "loaded") this.more = !this.more;
      else this.fresh = this.focus = this.focus === id ? null : id;
      this.update();
    };
    root.append(h("style", { text: STYLE }), this.head, this.body);
  }

  // A constructor may not add attributes: document.createElement, which React
  // uses, throws if it does. Start hidden once attached instead.
  connectedCallback() {
    if (!this.rec) this.hidden = true;
    else {
      this.request();
      this.check();
    }
  }

  toggle() {
    this.open = !this.open;
    try {
      localStorage.setItem(OPEN_KEY, String(this.open));
    } catch {
      /* Storage can be unavailable. */
    }
    if (!this.open) this.rest();
    this.update();
    if (this.open) {
      this.until = 0;
      this.request();
      this.check();
    }
  }

  // Stop reading subagents while nothing shows them.
  rest() {
    clearTimeout(this.soon);
    clearTimeout(this.again);
    clearTimeout(this.ticking);
    this.ticking = 0;
    this.checking?.abort();
    this.checking = null;
    this.reading = false;
  }

  leave() {
    clearTimeout(this.retry);
    this.pending?.abort();
    this.pending = null;
    this.rest();
  }

  disconnectedCallback() {
    this.leave();
  }

  bindThread(target, items, load) {
    const { environmentId, threadId } = target;
    this.load = load;
    if (this.environment !== environmentId || this.thread !== threadId) {
      this.leave();
      const root = (this.root = environmentId + "\n" + threadId);
      this.environment = environmentId;
      this.thread = threadId;
      this.target = { environmentId, input: { threadId } };
      this.items = items ?? null;
      this.focus = this.fresh = null;
      this.more = false;
      this.rec = null;
      if (warm) this.enter();
      else {
        this.update();
        ready.then(() => this.root === root && !this.rec && this.enter());
      }
    } else if (items && items !== this.items) {
      // A moment without the loaded items changes nothing that is known.
      this.items = items;
      if (this.rec) this.look();
    }
  }

  // Start from what is known of the thread, if anything.
  enter() {
    const known = KNOWN.get(this.root);
    this.rec = known ?? record();
    this.watch = watching();
    this.rev = this.rec.rev;
    this.drawn = null;
    this.until = this.reads = 0;
    this.missing = false;
    if (known) keep(this.root, known, 10_000);
    this.look();
    this.check();
  }

  // Take in what T3 has loaded, and show it if that added anything.
  look() {
    const rec = this.rec;
    // Read again from elsewhere, as another thread's subagent: what this
    // watch had looked at no longer counts.
    if (rec.rev !== this.rev) this.watch = watching(rec.whole);
    const tip = rec.tip;
    const moved =
      !!this.items && take(rec, this.items, this.thread, this.environment, names, this.watch).moved;
    if (rec.rev !== this.rev) keep(this.root, rec);
    else if (rec.tip !== tip) keep(this.root, rec, 10_000);
    this.rev = rec.rev;
    if (!rec.whole) this.request();
    if (moved) this.trace();
    if (this.drawn !== rec.rev) this.update();
  }

  // The subagents changed: read the ones that need it. A subagent's last
  // items can land just after it settles.
  trace() {
    clearTimeout(this.soon);
    this.soon = setTimeout(() => this.check(), 1500);
  }

  lineage() {
    return tree(this.rec.subs, KNOWN, { limit: LIMIT, root: this.root });
  }

  // The dot says more is on its way: the thread is being read, or a subagent
  // that nothing is known of yet.
  pulse() {
    const busy = !!this.pending || !!this.reading;
    if (this.busy.hidden === busy) this.busy.hidden = !busy;
  }

  // Read each subagent's thread that needs it, one at a time, through the
  // same transcript read as the thread itself.
  async check() {
    if (this.checking || !this.open || !this.load || !this.rec || !this.isConnected) return;
    clearTimeout(this.again);
    const controller = new AbortController();
    const began = Date.now();
    this.checking = controller;
    try {
      for (;;) {
        const node = this.lineage().nodes.find((n) => due(n, Date.now()));
        if (!node) break;
        this.reading = !node.entry?.whole;
        this.pulse();
        let items = null;
        try {
          items = ownItems(
            await this.load(
              { environmentId: node.environmentId, input: { threadId: node.threadId } },
              { signal: controller.signal },
            ),
            node.threadId,
          );
        } catch {
          /* What an earlier read found stays. */
        }
        if (controller.signal.aborted) return;
        const entry = node.entry ?? record();
        const was = entry.whole ? found(entry) : null;
        if (items) fill(entry, items, node.environmentId, names);
        const same = !!items && found(entry) === was;
        entry.quiet = same ? (entry.quiet ?? 0) + 1 : 0;
        const lost = !items && !entry.failed;
        entry.failed = !items;
        entry.stamp = node.stamp;
        entry.read = Date.now();
        keep(node.key, entry);
        if (lost || (items && !same)) this.update();
        await new Promise((done) => setTimeout(done, 100));
        if (controller.signal.aborted) return;
      }
    } finally {
      if (this.checking === controller) {
        this.checking = null;
        this.reading = false;
        this.pulse();
        // One still working can record more: look again later, less often
        // when reading is slow.
        if (this.lineage().nodes.some((n) => n.working)) {
          const wait = Math.max(POLL, 20 * (Date.now() - began));
          const look = () => {
            if (document.hidden) this.again = setTimeout(look, POLL);
            else this.check();
          };
          this.again = setTimeout(look, wait);
        }
      }
    }
  }

  // Read the whole thread. Only a record with a hole needs it: one never
  // read, or one that missed items while nothing was watching.
  async request() {
    const rec = this.rec;
    if (this.pending || !rec || rec.whole || !this.load || !this.open || !this.isConnected) return;
    if (Date.now() < this.until) return;
    clearTimeout(this.retry);
    const controller = new AbortController();
    this.pending = controller;
    this.pulse();
    let items = null;
    try {
      items = ownItems(await this.load(this.target, { signal: controller.signal }), this.thread);
    } catch {
      /* Tried again below. */
    }
    if (this.pending !== controller) return;
    this.pending = null;
    this.pulse();
    if (items) {
      fill(rec, items, this.environment, names);
      // What finished since is in the loaded items: take those in again.
      this.watch = watching(true);
      this.rev = rec.rev;
      this.until = this.reads = 0;
      this.missing = false;
      keep(this.root, rec);
      this.look();
      this.check();
    } else {
      // Try again, later each time.
      const wait = Math.min(30_000 * 2 ** this.reads++, 30 * 60_000);
      this.until = Date.now() + wait;
      this.retry = setTimeout(() => this.request(), wait);
      this.missing = true;
      this.update();
    }
  }

  update() {
    const rec = this.rec;
    this.drawn = rec?.rev;
    const { nodes, total, skipped } = rec ? this.lineage() : { nodes: [] };
    const view =
      rec &&
      overview(
        rec.sum,
        nodes.filter((node) => node.entry).map((node) => ({ name: node.name, summary: node.entry.sum })),
      );
    const { rows, used, loaded, unread } = view ?? {};
    const hide = !view || !(rows.length || used.length || loaded.length || unread.changes || unread.learned);
    if (this.hidden !== hide) this.hidden = hide;
    if (hide) return;

    attr(this.head, "aria-expanded", String(this.open));
    this.pulse();
    const parts = [];
    if (view.changes) parts.push(plural(view.changes, "change"));
    if (view.learned) parts.push(view.learned + " learned");
    if (view.skills) parts.push(plural(view.skills, "skill"));
    if (!parts.length && view.preferences) parts.push(plural(view.preferences, "preference"));
    // Open, the entries speak for themselves: only the total stays.
    text(this.sum, this.open ? (view.changes ? parts[0] : "") : parts.slice(0, 2).join(" · "));
    if (this.body.hidden === this.open) this.body.hidden = !this.open;
    // Closed, the entries wait as they are until they are shown again.
    if (!this.open) return;

    const open = (item) => item.id === this.focus;
    // An entry is drawn from nothing but what it holds and whether it is open.
    const block = (item, make) => ({ key: item.id, sig: JSON.stringify(item) + open(item), make });
    const active = this.shadowRoot.activeElement;
    patch(
      this.rows,
      rows.map((item) =>
        block(item, () => h("li", {}, row(item, open(item)), open(item) ? detail(item, false) : null)),
      ),
    );
    const named = [...rows, ...used].some((item) => item.kind === "preference");
    const label = named ? `+${loaded.length} loaded` : `${plural(loaded.length, "preference")} loaded`;
    const shown = this.more ? loaded : [];
    patch(this.chips, [
      ...used.map((item) => block(item, () => chip(item, open(item)))),
      ...(loaded.length
        ? [
            {
              key: "loaded",
              sig: label + !!this.more,
              make: () =>
                h(
                  "button",
                  { class: "chip quiet more", type: "button", "data-id": "loaded", "aria-expanded": String(!!this.more) },
                  svg("preference"),
                  label,
                ),
            },
          ]
        : []),
      ...shown.map((item) => block(item, () => chip(item, open(item)))),
    ]);
    const picked = [...used, ...shown].find(open);
    patch(this.spot, picked ? [block(picked, () => detail(picked, true))] : []);

    const lines = [];
    const lost = nodes.filter((node) => node.entry?.failed && !node.entry.whole);
    const away = lost.filter((node) => node.machine);
    if (lost.length > away.length)
      lines.push(["quiet-line", `${plural(lost.length - away.length, "subagent")} couldn't be read.`]);
    if (away.length) {
      const machine = new Set(away.map((node) => node.machine)).size === 1 ? away[0].machine : "other machines";
      lines.push(["quiet-line", `Can't reach ${plural(away.length, "subagent")} on ${machine}.`]);
    }
    if (skipped) lines.push(["quiet-line", `Read the ${total - skipped} most recent of ${total} subagents.`]);
    if (this.missing && !rec.whole) lines.push(["warn", "Older activity may be missing."]);
    else {
      if (unread.changes) lines.push(["warn", `${plural(unread.changes, "change")} couldn't be read.`]);
      if (unread.learned)
        lines.push(["warn", `${plural(unread.learned, "saved preference")} couldn't be confirmed.`]);
    }
    patch(
      this.notes,
      lines.map(([cls, line]) => ({ key: cls + line, sig: "", make: () => h("p", { class: cls, text: line }) })),
    );

    // The keyboard stays on an entry that was drawn again.
    if (active?.dataset?.id && !active.isConnected)
      [...this.body.querySelectorAll("[data-id]")]
        .find((node) => node.dataset.id === active.dataset.id)
        ?.focus({ preventScroll: true });
    if (this.fresh) this.reveal();
    this.fresh = null;
    if (!this.ticking) this.tick();
  }

  // Times are told from now: keep the ones in sight current.
  tick() {
    this.ticking = 0;
    if (!this.open || !this.isConnected) return;
    const times = this.body.querySelectorAll("time");
    for (const node of times) text(node, ago(Date.parse(node.dateTime)));
    if (times.length) this.ticking = setTimeout(() => this.tick(), 60_000);
  }

  // A detail that was just opened rises in. Below the fold of the panel, it
  // comes into view as far as its entry can stay in sight.
  reveal() {
    const detail = this.body.querySelector("#tb-detail");
    if (!detail) return;
    detail.classList.add("fresh");
    // An entry that is kept as it is must not rise again when it is moved.
    detail.addEventListener("animationend", () => detail.classList.remove("fresh"), { once: true });
    const box = this.body.getBoundingClientRect();
    const entry = (detail.previousElementSibling?.matches(".row") ? detail.previousElementSibling : detail).getBoundingClientRect();
    const by = Math.min(detail.getBoundingClientRect().bottom + 6 - box.bottom, entry.top - box.top);
    if (by > 0)
      this.body.scrollBy({ top: by, behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
  }
}
customElements.define("tinderbox-panel", Panel);
