import { summarize } from "./activity.mjs";

const names = new Set([
  /*SKILLS*/
]);
function element(tag, text, cls) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

class Panel extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    const style = element(
      "style",
      `
      :host{display:block;min-width:0;font:inherit;font-size:13px;color:inherit;-webkit-app-region:no-drag}
      :host([hidden]){display:none}
      details{padding:6px 10px;border-top:1px solid color-mix(in srgb,currentColor 10%,transparent)}
      summary,.row{display:flex;align-items:center;gap:7px}
      summary{cursor:pointer;padding:6px 9px;border-radius:7px;list-style:none;font-weight:500}
      summary:hover,button:hover{background:color-mix(in srgb,currentColor 7%,transparent)}
      summary:after{content:"";width:5px;height:5px;border:solid currentColor;border-width:0 1px 1px 0;flex-shrink:0;transform:rotate(-45deg);opacity:.65;margin-right:3px}
      details[open] > summary:after{transform:rotate(45deg)}
      summary small{margin-right:2px;overflow:hidden;text-overflow:ellipsis}small,button{margin-left:auto;font:inherit;font-size:11px;opacity:.75;white-space:nowrap}
      section details{border:0;padding:0;margin-top:9px}section summary{padding:4px 0;font-size:11px;opacity:.8}section summary:after{margin-left:auto}
      section{max-height:min(42vh,410px);overflow:auto;overscroll-behavior:contain;padding:0 10px 6px}
      h4,p{margin:0}h4{margin:11px 0 4px;font-size:11px;opacity:.7;font-weight:550}
      .row{justify-content:space-between;overflow-wrap:anywhere;margin-top:5px;font-size:12px}
      p{font-size:11px;opacity:.75;line-height:1.45;overflow-wrap:anywhere;margin-top:2px}
      button{border:none;background:none;border-radius:5px;color:inherit;padding:4px;cursor:pointer}
      .actions{display:flex;align-items:center;margin-top:8px}
    `,
    );
    this.details = element("details", "");
    this.label = element("small", "");
    const summary = element("summary", "Tinderbox");
    summary.append(this.label);
    this.body = element("section", "");
    this.details.append(summary, this.body);
    root.append(style, this.details);
    this.details.ontoggle = () => {
      if (this.details.open) {
        this.update();
        this.request();
      } else clearTimeout(this.timer);
    };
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
      this.details.open = false;
      this.snapshot = null;
      this.partial = false;
      this.body.replaceChildren();
      this.revision = null;
      this.key = key;
    }
    this.hidden = !items;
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
      this.live = summarize(live, names);
      this.revision = revision;
      this.snapshot = null;
      this.schedule();
    }
    this.update();
  }

  schedule() {
    clearTimeout(this.timer);
    if (this.details.open && this.isConnected)
      this.timer = setTimeout(() => this.request(), 1800);
  }

  async request() {
    if (this.pending || !this.target || !this.details.open) return;
    clearTimeout(this.timer);
    const controller = new AbortController();
    const revision = this.revision;
    this.pending = controller;
    this.update();
    try {
      const result = await this.load(this.target, {
        signal: controller.signal,
      });
      if (controller.signal.aborted || this.revision !== revision) return;
      const id = this.target.input.threadId;
      if (result._tag !== "Success" || result.value.threadId !== id)
        throw Error();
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
    const {
      skills,
      learned,
      applied,
      decisions = [],
      returned,
      lookups,
      missing,
      unverified,
    } = this.snapshot ?? this.live;
    const total = skills.size + learned.size + applied.size + decisions.length;
    const count =
      learned.size || decisions.length || applied.size || skills.size;
    const label = learned.size
      ? "recorded"
      : decisions.length
        ? decisions.length === 1
          ? "decision"
          : "decisions"
        : applied.size
          ? "applied"
          : skills.size === 1
            ? "skill"
            : "skills";
    this.label.textContent = this.pending
      ? "Reading…"
      : count
        ? count + " " + label
        : lookups
          ? "Checked"
          : "";
    if (!this.details.open) {
      this.body.replaceChildren();
      return;
    }
    const content = document.createDocumentFragment();
    const heading = (text) => content.append(element("h4", text));
    const note = (text) => content.append(element("p", text));
    function row(key, detail, rule) {
      const line = element("div", key, "row");
      line.append(element("small", detail));
      content.append(line);
      if (rule) note(rule);
    }
    if (this.partial)
      note("Full history unavailable. Showing loaded activity only.");
    if (learned.size) {
      heading("Recorded here");
      for (const [key, r] of learned)
        row(
          key,
          r.change === "undo"
            ? "Undone"
            : r.change === "restore"
              ? "Restored"
              : r.active
                ? "Active then"
                : "Pending then",
          r.rule,
        );
    }
    if (decisions.length) {
      heading("Decisions · agent reported");
      for (const d of decisions) {
        const change =
          d.from && d.to ? d.from + " → " + d.to : d.to || d.from || "";
        row(
          d.source,
          d.action + " " + d.target,
          [change, d.note].filter(Boolean).join(" · "),
        );
      }
    }
    if (unverified.size) {
      heading("Recording unconfirmed");
      for (const key of unverified) row(key, "");
    }
    if (applied.size) {
      heading("Applied · agent reported");
      for (const key of applied) row(key, "", returned.get(key));
    }
    if (skills.size) {
      heading("Skills");
      for (const [name, { reads, calls }] of skills)
        row(
          name,
          [
            calls && calls + " call" + (calls === 1 ? "" : "s"),
            reads && reads + " read" + (reads === 1 ? "" : "s"),
          ]
            .filter(Boolean)
            .join(" · "),
        );
    }
    const other = [...returned].filter(([key]) => !applied.has(key));
    if (other.length) {
      const group = element("details", "");
      group.open =
        this.body.querySelector("details")?.open ?? other.length <= 2;
      group.append(
        element("summary", "Retrieved · " + other.length + " unconfirmed"),
      );
      for (const [key, rule] of other) {
        group.append(element("div", key, "row"), element("p", rule));
      }
      content.append(group);
    }
    if (!total && !returned.size && !unverified.size && !this.pending)
      note("No recorded preferences or skill activity.");
    if (missing) note("Some preference results were unavailable.");
    const actions = element("div", "", "actions");
    const refresh = element("button", "Refresh");
    refresh.disabled = !!this.pending;
    refresh.onclick = () => this.request();
    actions.append(
      element(
        "p",
        lookups
          ? lookups + " preference lookup" + (lookups === 1 ? "" : "s")
          : "No preference lookup seen",
      ),
      refresh,
    );
    content.append(actions);
    this.body.replaceChildren(content);
  }
}
customElements.define("tinderbox-panel", Panel);
