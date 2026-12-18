import { summarize } from "./activity.mjs";

const names = new Set([
  /*SKILLS*/
]);
const OPEN_KEY = "tinderbox.panel.open";

// Lucide icons, the set T3 uses. Static markup only.
const ICONS = {
  flame:
    '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  preference:
    '<line x1="21" x2="14" y1="4" y2="4"/><line x1="10" x2="3" y1="4" y2="4"/><line x1="21" x2="12" y1="12" y2="12"/><line x1="8" x2="3" y1="12" y2="12"/><line x1="21" x2="16" y1="20" y2="20"/><line x1="12" x2="3" y1="20" y2="20"/><line x1="14" x2="14" y1="2" y2="6"/><line x1="8" x2="8" y1="10" y2="14"/><line x1="16" x2="16" y1="18" y2="22"/>',
  skill:
    '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
  arrow: '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  added: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  removed: '<path d="M5 12h14"/>',
  chose: '<path d="M20 6 9 17l-5-5"/>',
  declined: '<circle cx="12" cy="12" r="9"/><path d="m5.6 5.6 12.8 12.8"/>',
};

const STYLE = `
:host{display:block;min-width:0;font:inherit;font-size:12px;line-height:1.4;color:var(--foreground,currentColor);
  --tb-muted:var(--muted-foreground,color-mix(in srgb,currentColor 62%,transparent));
  --tb-line:var(--border,color-mix(in srgb,currentColor 12%,transparent));
  --tb-fill:color-mix(in srgb,var(--foreground,currentColor) 4.5%,transparent);
  --tb-hover:var(--accent,color-mix(in srgb,currentColor 7%,transparent));
  border-top:1px solid var(--tb-line);-webkit-app-region:no-drag}
:host([hidden]){display:none}
*{box-sizing:border-box}
svg{width:14px;height:14px;flex:none;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer;text-align:left}
button:focus-visible,summary:focus-visible{outline:2px solid var(--ring,currentColor);outline-offset:1px}
.head{display:flex;align-items:center;gap:7px;width:100%;padding:9px 12px;font-weight:500}
.head:hover{background:var(--tb-hover)}
.head .mark{color:var(--tb-muted)}
.head .sum{margin-left:auto;color:var(--tb-muted);font-weight:400;font-size:11px;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.head .chev{color:var(--tb-muted);transition:transform .15s ease;width:13px;height:13px}
.head[aria-expanded="false"] .chev{transform:rotate(-90deg)}
.head .busy{width:6px;height:6px;border-radius:50%;background:var(--tb-muted);opacity:.7;animation:pulse 1s ease-in-out infinite alternate}
@keyframes pulse{to{opacity:.15}}
@media (prefers-reduced-motion:reduce){.head .busy{animation:none}.head .chev{transition:none}}
.body{padding:0 12px 12px;max-height:min(62vh,640px);overflow:auto;overscroll-behavior:contain}
.body[hidden]{display:none}
h4{display:flex;align-items:baseline;gap:6px;margin:12px 0 6px;font-size:11px;font-weight:500;color:var(--tb-muted)}
h4:first-child{margin-top:2px}
h4 .n{font-variant-numeric:tabular-nums;opacity:.8}
.quiet{margin:2px 0 0;color:var(--tb-muted);font-size:11px}
.change{padding:8px 10px;border-radius:8px;background:var(--tb-fill)}
.change+.change{margin-top:5px}
.src{display:flex;align-items:center;gap:6px;min-width:0}
.src svg{width:13px;height:13px;color:var(--tb-muted)}
.src .key{font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.src .target{color:var(--tb-muted);white-space:nowrap}
.src time{margin-left:auto;color:var(--tb-muted);font-size:11px;font-variant-numeric:tabular-nums;white-space:nowrap}
.value{display:flex;align-items:center;flex-wrap:wrap;gap:4px 6px;margin-top:6px;overflow-wrap:anywhere}
.value .v{display:inline-flex;align-items:center;gap:5px;min-width:0}
.value .old{color:var(--tb-muted);text-decoration:line-through;text-decoration-color:color-mix(in srgb,currentColor 55%,transparent)}
.value .to{color:var(--tb-muted);width:12px;height:12px}
.value.diff{display:grid;grid-template-columns:13px minmax(0,1fr);gap:3px 6px;align-items:center}
.value .gut{width:13px}
.value .act{width:13px;height:13px}
.act.added{color:var(--success,currentColor)}
.act.removed{color:var(--destructive,currentColor)}
.act.chose{color:var(--info,currentColor)}
.act.declined{color:var(--warning,currentColor)}
.swatch{width:11px;height:11px;border-radius:3px;flex:none;box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--foreground,currentColor) 22%,transparent)}
.note{margin-top:4px;color:var(--tb-muted);font-size:11px;line-height:1.45;overflow-wrap:anywhere}
.change.has-rule{cursor:pointer}
.change.has-rule:hover{background:color-mix(in srgb,var(--foreground,currentColor) 7%,transparent)}
.change:focus-visible{outline:2px solid var(--ring,currentColor);outline-offset:1px}
.why{margin-top:6px;padding-top:6px;border-top:1px solid var(--tb-line);color:var(--tb-muted);font-size:11px;line-height:1.45}
.why[hidden]{display:none}
.caption{margin-top:6px;color:var(--tb-muted);font-size:10.5px}
.chips{display:flex;flex-wrap:wrap;gap:4px}
.chip{display:inline-flex;align-items:center;gap:5px;padding:2px 8px 2px 6px;border-radius:999px;background:var(--tb-fill);font-size:11px;white-space:nowrap}
.chip svg{width:12px;height:12px;color:var(--tb-muted)}
.chip .x{color:var(--tb-muted);font-variant-numeric:tabular-nums}
.chip.read{background:none;box-shadow:inset 0 0 0 1px var(--tb-line);color:var(--tb-muted)}
.rule{display:block;width:100%;padding:5px 6px;margin:0 -6px;width:calc(100% + 12px);border-radius:6px}
.rule:hover{background:var(--tb-hover)}
.rule .top{display:flex;align-items:center;gap:6px;min-width:0}
.rule .key{font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rule .text{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;margin-top:1px;color:var(--tb-muted);font-size:11px;line-height:1.45}
.rule[aria-expanded="true"] .text{display:block}
.pill{margin-left:auto;padding:1px 7px;border-radius:999px;font-size:10px;font-weight:500;white-space:nowrap}
.pill.active{color:var(--success-foreground,currentColor);background:color-mix(in srgb,var(--success,currentColor) 15%,transparent)}
.pill.pending{color:var(--warning-foreground,currentColor);background:color-mix(in srgb,var(--warning,currentColor) 16%,transparent)}
.pill.off{color:var(--tb-muted);background:var(--tb-fill)}
details{margin-top:6px}
summary{display:flex;align-items:center;gap:5px;cursor:pointer;list-style:none;color:var(--tb-muted);font-size:11px;padding:3px 0;width:max-content}
summary::-webkit-details-marker{display:none}
summary svg{width:12px;height:12px;transition:transform .15s ease;transform:rotate(-90deg)}
details[open] summary svg{transform:none}
.warn{margin-top:10px;color:var(--warning-foreground,var(--tb-muted));font-size:11px}
`;

function svg(name, cls) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  node.setAttribute("viewBox", "0 0 24 24");
  node.setAttribute("aria-hidden", "true");
  if (cls) node.setAttribute("class", cls);
  node.innerHTML = ICONS[name];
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
  for (const child of children.flat())
    if (child != null && child !== false)
      node.append(typeof child === "string" ? document.createTextNode(child) : child);
  return node;
}

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const shortSkill = (name) => String(name).split(":").at(-1);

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

function when(created) {
  const time = created && Date.parse(created.replace(" ", "T") + "Z");
  if (!time || Number.isNaN(time)) return null;
  const minutes = Math.round((Date.now() - time) / 60000);
  const label =
    minutes < 1
      ? "now"
      : minutes < 60
        ? minutes + "m"
        : minutes < 60 * 24
          ? Math.round(minutes / 60) + "h"
          : new Date(time).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  return h("time", { datetime: new Date(time).toISOString(), title: new Date(time).toLocaleString(), text: label });
}

function valueChip(text, cls) {
  if (!text) return null;
  const color = colorOf(text);
  const swatch = color ? h("span", { class: "swatch", "aria-hidden": "true" }) : null;
  if (swatch) swatch.style.background = color;
  return h("span", { class: "v " + (cls ?? "") }, swatch, h("span", { text }));
}

function changeCard(d) {
  const [kind, key] = d.source.split(":");
  const value = h("div", { class: "value" });
  if (d.action === "changed") {
    value.classList.add("diff");
    value.append(
      h("span", { class: "gut" }),
      valueChip(d.from, "old"),
      svg("arrow", "to"),
      valueChip(d.to),
    );
  } else {
    const text = d.action === "removed" || d.action === "declined" ? d.from ?? d.to : d.to ?? d.from;
    value.append(
      svg(d.action, "act " + d.action),
      valueChip(text, d.action === "removed" ? "old" : ""),
    );
  }
  value.setAttribute(
    "aria-label",
    d.action === "changed" ? `Changed from ${d.from} to ${d.to}` : `${d.action[0].toUpperCase()}${d.action.slice(1)} ${d.to ?? d.from}`,
  );
  const rule = d.rule ? h("div", { class: "why", hidden: true, text: d.rule }) : null;
  const card = h(
    "li",
    { class: "change" + (rule ? " has-rule" : "") },
    h(
      "div",
      { class: "src" },
      svg(kind === "skill" ? "skill" : "preference"),
      h("span", { class: "key", text: key }),
      h("span", { class: "target", text: "· " + d.target }),
      when(d.created),
    ),
    value,
    d.note ? h("div", { class: "note", text: d.note }) : null,
    rule,
  );
  if (rule) {
    card.tabIndex = 0;
    card.setAttribute("role", "button");
    card.setAttribute("aria-expanded", "false");
    const flip = () => {
      rule.hidden = !rule.hidden;
      card.setAttribute("aria-expanded", String(!rule.hidden));
    };
    card.onclick = flip;
    card.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        flip();
      }
    };
  }
  return card;
}

function ruleRow(key, text, pill) {
  const row = h(
    "button",
    { class: "rule", type: "button", "aria-expanded": "false" },
    h("div", { class: "top" }, h("span", { class: "key", text: key }), pill),
    text ? h("div", { class: "text", text }) : null,
  );
  row.onclick = () =>
    row.setAttribute("aria-expanded", String(row.getAttribute("aria-expanded") !== "true"));
  return row;
}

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
      svg("flame", "mark"),
      h("span", { text: "Tinderbox" }),
      this.busy,
      this.sum,
      svg("chevron", "chev"),
    );
    this.head.onclick = () => this.toggle();
    this.body = h("div", { class: "body", id: "tb-body" });
    root.append(h("style", { text: STYLE }), this.head, this.body);
  }

  // A constructor may not add attributes: document.createElement, which React
  // uses, throws if it does. Start hidden once attached instead.
  connectedCallback() {
    if (!this.snapshot && !this.live) this.hidden = true;
  }

  toggle() {
    this.open = !this.open;
    try {
      localStorage.setItem(OPEN_KEY, String(this.open));
    } catch {
      /* Storage can be unavailable. */
    }
    this.update();
    if (this.open) this.request();
    else clearTimeout(this.timer);
  }

  disconnectedCallback() {
    this.pending?.abort();
    clearTimeout(this.timer);
  }

  bindThread(target, items, load) {
    const { environmentId, threadId } = target;
    const key = JSON.stringify([environmentId, threadId]);
    if (this.key !== key) {
      this.pending?.abort();
      this.pending = null;
      this.snapshot = null;
      this.partial = false;
      this.revision = null;
      this.live = null;
      this.key = key;
    }
    this.available = !!items;
    this.load = load;
    this.target = { environmentId, input: { threadId } };
    const live = (items ?? []).filter(
      (i) =>
        i.threadId === threadId &&
        (i.type === "command_execution" || i.type === "dynamic_tool") &&
        i.status === "completed",
    );
    const revision = live
      .filter((i) =>
        i.type === "command_execution"
          ? /\btb\b|SKILL\.md/i.test(i.input)
          : /^(skill|use_skill|read|read_file)$/i.test(i.toolName),
      )
      .map((i) => i.id)
      .join("\n");
    if (!this.live || this.revision !== revision) {
      const first = !this.live;
      this.live = summarize(live, names);
      this.revision = revision;
      this.snapshot = null;
      if (first) this.request();
      else this.schedule();
    }
    this.update();
  }

  schedule() {
    clearTimeout(this.timer);
    if (this.open && this.isConnected)
      this.timer = setTimeout(() => this.request(), 1800);
  }

  async request() {
    if (this.pending || !this.target || !this.load || !this.open) return;
    clearTimeout(this.timer);
    const controller = new AbortController();
    const revision = this.revision;
    this.pending = controller;
    this.update();
    try {
      const result = await this.load(this.target, { signal: controller.signal });
      if (controller.signal.aborted || this.revision !== revision) return;
      const id = this.target.input.threadId;
      if (result._tag !== "Success" || result.value.threadId !== id) throw Error();
      const entries = result.value.items
        .filter((row) => row.visibility !== "inherited")
        .map((row) => row.item)
        .filter((i) => i?.threadId === id);
      this.snapshot = summarize(entries, names);
      this.partial = false;
    } catch {
      if (controller.signal.aborted) return;
      this.snapshot = null;
      this.partial = true;
    } finally {
      if (this.pending === controller) {
        this.pending = null;
        this.update();
        if (revision !== this.revision) this.schedule();
      }
    }
  }

  update() {
    const data = this.snapshot ?? this.live;
    if (!data) {
      this.hidden = true;
      return;
    }
    const { skills, learned, applied, returned, lookups, unread, decisions = [] } = data;
    const loaded = [...returned].filter(([key]) => !applied.has(key));
    const anything =
      decisions.length || learned.size || skills.size || applied.size || returned.size || lookups;
    this.hidden = !this.available || !anything;
    if (this.hidden) return;

    this.head.setAttribute("aria-expanded", String(this.open));
    this.busy.hidden = !this.pending;
    const parts = [];
    if (decisions.length) parts.push(plural(decisions.length, "change"));
    if (learned.size) parts.push(learned.size + " learned");
    if (skills.size) parts.push(plural(skills.size, "skill"));
    if (!parts.length && returned.size) parts.push(plural(returned.size, "preference"));
    this.sum.textContent = this.open ? "" : parts.slice(0, 2).join(" · ");
    this.body.hidden = !this.open;
    if (!this.open) {
      this.body.replaceChildren();
      return;
    }

    const out = [];
    const section = (title, count, ...content) =>
      out.push(
        h("h4", {}, title, count != null ? h("span", { class: "n", text: String(count) }) : null),
        ...content.flat(),
      );

    if (decisions.length) {
      section(
        "Changes",
        decisions.length,
        h("ul", { style: "list-style:none;margin:0;padding:0" }, decisions.map(changeCard)),
        h("div", { class: "caption", text: "As reported by the agent." }),
      );
    } else {
      out.push(h("p", { class: "quiet", text: "No changes recorded in this thread yet." }));
    }

    if (learned.size) {
      section(
        "Learned",
        null,
        [...learned].map(([key, r]) => {
          const [label, cls] =
            r.change === "undo"
              ? ["Undone", "off"]
              : r.active || r.change === "restore"
                ? ["Active", "active"]
                : ["Needs a repeat", "pending"];
          return ruleRow(key, r.rule, h("span", { class: "pill " + cls, text: label }));
        }),
      );
    }

    if (skills.size) {
      section(
        "Skills",
        null,
        h(
          "div",
          { class: "chips" },
          [...skills].map(([name, { reads, calls }]) =>
            h(
              "span",
              {
                class: "chip" + (calls ? "" : " read"),
                title: [calls && plural(calls, "call"), reads && plural(reads, "read")]
                  .filter(Boolean)
                  .join(" · ") + (calls ? "" : ". Read, not invoked."),
              },
              svg("skill"),
              shortSkill(name),
              calls > 1 ? h("span", { class: "x", text: "×" + calls }) : null,
            ),
          ),
        ),
      );
    }

    // Preferences behind a change are already shown with it.
    const changed = new Set(
      decisions.filter((d) => d.source.startsWith("preference:")).map((d) => d.source.slice(11)),
    );
    const shaped = [...applied].filter((key) => !changed.has(key));
    if (shaped.length || loaded.length) {
      const rows = shaped.map((key) => ruleRow(key, returned.get(key)));
      const more = loaded.length
        ? h(
            "details",
            {},
            h(
              "summary",
              {},
              svg("chevron"),
              shaped.length
                ? `${loaded.length} more loaded`
                : applied.size
                  ? `${plural(loaded.length, "other preference")} loaded`
                  : `${plural(loaded.length, "preference")} loaded, none applied`,
            ),
            loaded.map(([key, rule]) => ruleRow(key, rule)),
          )
        : null;
      section("Preferences", null, rows, more);
    }

    if (this.partial) out.push(h("p", { class: "warn", text: "Older activity may be missing." }));
    else {
      if (unread?.changes)
        out.push(h("p", { class: "warn", text: `${plural(unread.changes, "more change")} recorded here couldn't be read.` }));
      if (unread?.learned)
        out.push(h("p", { class: "warn", text: `${plural(unread.learned, "saved preference")} couldn't be confirmed.` }));
    }

    const scroll = this.body.scrollTop;
    const openMore = this.body.querySelector("details")?.open;
    this.body.replaceChildren(...out);
    if (openMore) this.body.querySelector("details")?.setAttribute("open", "");
    this.body.scrollTop = scroll;
  }
}
customElements.define("tinderbox-panel", Panel);
