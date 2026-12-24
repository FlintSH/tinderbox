// Compact, 1:1 dual-theme SVG diagrams for the README (dark + light GitHub canvases).
// Designed at 680px width (<= 270px tall) so every diagram stays crisp and proportional
// on GitHub desktop instead of blowing up into giant full-screen blocks.
import { readFileSync } from "node:fs";
import { join } from "node:path";

const THEMES = {
  dark: {
    text: "#ffffff",
    sub: "#d0d0e0",
    dim: "#a2a2ba",
    head: "#a499ff",
    dot: "#867cff",
    spine: "#6b63cc",
    sep: "#2f2b5a",
    own: "#ff69b4",
    up: "#00e5e5",
    ok: "#00ff41",
    err: "#ff6b6b",
    fill: "#14122a",
    card: "#0d0b1d",
    mutedCard: "#12151d",
    mutedBorder: "#484f58",
    mutedArrow: "#8b949e",
    hubFill: "#1b173a",
  },
  light: {
    text: "#1f2328",
    sub: "#3b434d",
    dim: "#57606a",
    head: "#4a41c4",
    dot: "#5b52d6",
    spine: "#756ce0",
    sep: "#d4d0f2",
    own: "#c2185b",
    up: "#00796b",
    ok: "#157330",
    err: "#cf222e",
    fill: "#f7f6ff",
    card: "#ffffff",
    mutedCard: "#f6f8fa",
    mutedBorder: "#8c959f",
    mutedArrow: "#57606a",
    hubFill: "#eeebfe",
  },
};

const W = 680;
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");

function wrapSvg(root, h, title, body) {
  const font = readFileSync(
    join(root, "skills/fl1nt-design-v2/assets/fonts/terminusttf-4.49.3-webfont.woff2")
  ).toString("base64");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" role="img">
<title>${esc(title)}</title>
<style>@font-face{font-family:"tbx-mono";src:url(data:font/woff2;base64,${font}) format("woff2")}text{font-family:"tbx-mono",ui-monospace,"SFMono-Regular",Menlo,monospace}</style>
${body}
</svg>
`;
}

function pill(x, y, text, color, fill, fs = 11.5, ph = 20) {
  const pw = Math.round(text.length * (fs * 0.5) + 14);
  return {
    w: pw,
    svg:
      `<rect x="${x}" y="${y}" width="${pw}" height="${ph}" rx="4" fill="${fill}" stroke="${color}" stroke-width="1.15"/>` +
      `<text x="${x + pw / 2}" y="${y + Math.round(ph * 0.7)}" text-anchor="middle" font-size="${fs}" fill="${color}" font-weight="700">${esc(text)}</text>`,
  };
}

function pillRight(rightX, y, text, color, fill, fs = 11.5, ph = 20) {
  const pw = Math.round(text.length * (fs * 0.5) + 14);
  return pill(rightX - pw, y, text, color, fill, fs, ph);
}

// 1. Without tinderbox vs with tinderbox (compact 2-column, 680x264)
export const compareAlt =
  "Comparison of a task without tinderbox versus with tinderbox. Without tinderbox: your fixes stay in one agent and new sessions forget your rules, agents guess and drift, you repeat the same corrections, and switching agents resets everything. With tinderbox: global rules and active preferences load on start, the delivery router owns worktrees and verification, repeated corrections promote into active rules, and Claude Code, Codex, OpenCode and Antigravity all share the gain.";

export function compareSvg(root, theme) {
  const t = THEMES[theme];
  const H = 264;
  const colW = 332;
  const out = [];

  const drawCol = (x0, heading, hColor, outerFill, outerStroke, arrowColor, stepColors, steps) => {
    out.push(
      `<rect x="${x0}" y="2" width="${colW}" height="${H - 4}" rx="8" fill="${outerFill}" stroke="${outerStroke}" stroke-width="1.5"/>`
    );
    out.push(`<text x="${x0 + 14}" y="26" font-size="14.5" fill="${hColor}" font-weight="700">${esc(heading)}</text>`);
    steps.forEach(([title, sub], i) => {
      const y = 38 + i * 55;
      out.push(
        `<rect x="${x0 + 12}" y="${y}" width="${colW - 24}" height="43" rx="5" fill="${t.card}" stroke="${stepColors[i]}" stroke-width="1.25"/>` +
          `<text x="${x0 + 22}" y="${y + 18}" font-size="13" fill="${t.text}" font-weight="700">${esc(title)}</text>` +
          `<text x="${x0 + 22}" y="${y + 34}" font-size="12" fill="${t.sub}">${esc(sub)}</text>`
      );
      if (i < steps.length - 1) {
        const cx = x0 + colW / 2;
        out.push(`<line x1="${cx}" y1="${y + 43}" x2="${cx}" y2="${y + 53}" stroke="${arrowColor}" stroke-width="1.5"/>`);
        out.push(`<path d="M${cx - 4} ${y + 49} L${cx} ${y + 54} L${cx + 4} ${y + 49}" fill="none" stroke="${arrowColor}" stroke-width="1.5"/>`);
      }
    });
  };

  drawCol(
    0,
    "x  without tinderbox",
    t.err,
    t.mutedCard,
    t.mutedBorder,
    t.mutedArrow,
    [t.mutedBorder, t.mutedBorder, t.mutedBorder, t.err],
    [
      ["your fixes stay in one agent", "new sessions forget your rules"],
      ["agent guesses and drifts", "wrong commits, skipped checks"],
      ["you repeat corrections", "same feedback on every task"],
      ["switch agents, start over", "claude never teaches codex"],
    ]
  );

  drawCol(
    348,
    "+  with tinderbox",
    t.ok,
    t.hubFill,
    t.dot,
    t.dot,
    [t.head, t.dot, t.own, t.ok],
    [
      ["context loads on start", "global rules + active preferences"],
      ["router owns the task", "worktree, browser qa, verify, pr"],
      ["repeated fixes stick", "tb learn record promotes rules"],
      ["every agent gets smarter", "claude · codex · opencode · antigravity"],
    ]
  );

  return wrapSvg(root, H, compareAlt, out.join("\n"));
}

// 2. How tinderbox learns preferences and reuses them (compact horizontal, 680x216)
export const preferencesAlt =
  "How tinderbox learns preferences and uses them in future sessions. Step 1, first task in Claude Code: you ask for short lowercase commit messages and Claude runs tb learn record. Step 2, second task in any agent: the same correction comes up again, or you pass --explicit once, and tinderbox promotes it to an active preference. Step 3, future sessions across Claude Code, Codex, OpenCode and Antigravity: tb learn list loads it at session start and Codex suggests 'fix mobile nav' with no reminder needed.";

export function preferencesSvg(root, theme) {
  const t = THEMES[theme];
  const H = 216;
  const out = [];
  const cardW = 212;
  const gap = 22;

  const steps = [
    {
      tag: "1 · task 1",
      who: "claude",
      color: t.own,
      l1: '"short lowercase commits"',
      l2: "tb learn record",
      foot: "saved, waiting for 2nd task",
      footColor: t.dim,
    },
    {
      tag: "2 · task 2",
      who: "any agent",
      color: t.head,
      l1: "repeats (or --explicit)",
      l2: "promoted to active rule",
      foot: "active preference",
      footColor: t.ok,
    },
    {
      tag: "3 · later",
      who: "all 4",
      color: t.up,
      l1: "tb learn list on start",
      l2: 'codex suggests:',
      foot: '"fix mobile nav"',
      footColor: t.text,
    },
  ];

  steps.forEach((s, i) => {
    const x = i * (cardW + gap);
    out.push(`<rect x="${x}" y="2" width="${cardW}" height="122" rx="7" fill="${t.fill}" stroke="${s.color}" stroke-width="1.4"/>`);
    const p1 = pill(x + 10, 12, s.tag, s.color, t.card, 11.5, 20);
    const p2 = pillRight(x + cardW - 10, 12, s.who, t.dim, t.card, 11, 20);
    out.push(p1.svg, p2.svg);
    out.push(`<text x="${x + 12}" y="54" font-size="12.5" fill="${t.text}" font-weight="700">${esc(s.l1)}</text>`);
    out.push(`<text x="${x + 12}" y="74" font-size="12" fill="${t.sub}">${esc(s.l2)}</text>`);
    out.push(`<line x1="${x + 12}" y1="90" x2="${x + cardW - 12}" y2="90" stroke="${t.sep}" stroke-width="1"/>`);
    out.push(`<text x="${x + 12}" y="110" font-size="12" fill="${s.footColor}">${esc(s.foot)}</text>`);

    if (i < 2) {
      const ax1 = x + cardW + 3;
      const ax2 = x + cardW + gap - 3;
      out.push(`<line x1="${ax1}" y1="63" x2="${ax2}" y2="63" stroke="${t.dot}" stroke-width="1.75"/>`);
      out.push(`<path d="M${ax2 - 5} 58 L${ax2} 63 L${ax2 - 5} 68" fill="none" stroke="${t.dot}" stroke-width="1.75"/>`);
    }
  });

  // Compact compounding banner
  out.push(`<rect x="0" y="138" width="${W}" height="40" rx="6" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.4"/>`);
  out.push(`<text x="14" y="162" font-size="13" fill="${t.head}" font-weight="700">// compounds as you work:</text>`);
  out.push(`<text x="206" y="162" font-size="12.5" fill="${t.text}">shared across claude, codex, opencode and antigravity</text>`);

  // Mode chips
  const c1 = pill(0, 190, "two-tasks · one-task · explicit-only", t.dim, t.fill, 11.5, 22);
  const c2 = pill(c1.w + 10, 190, "global / project", t.dim, t.fill, 11.5, 22);
  const c3 = pillRight(W, 190, "tb learn undo <id>", t.dim, t.fill, 11.5, 22);
  out.push(c1.svg, c2.svg, c3.svg);

  return wrapSvg(root, H, preferencesAlt, out.join("\n"));
}

// 3. Concrete task walkthrough: "fix the mobile nav" (compact 2-row flow, 680x214)
export const taskflowAlt =
  "Concrete walkthrough of a task flowing through tinderbox: 'fix the mobile nav'. 1, load context: global rules and active preferences load via tb learn list. 2, isolate work: delivery creates a clean git worktree. 3, build and qa: agent edits the code and visual-qa checks desktop and mobile in a real browser. 4, verify and ship: tb verify runs checks and pr-follow-through monitors CI and reviews if asked. 5, learn: any correction runs tb learn record so future sessions improve.";

export function taskflowSvg(root, theme) {
  const t = THEMES[theme];
  const H = 214;
  const out = [];

  // Header strip
  out.push(
    `<rect x="0" y="2" width="${W}" height="34" rx="6" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.5"/>` +
      `<text x="14" y="24" font-size="14" fill="${t.head}" font-weight="700">task:</text>` +
      `<text x="60" y="24" font-size="14" fill="${t.text}">"fix the mobile nav"</text>` +
      `<text x="${W - 14}" y="24" text-anchor="end" font-size="12" fill="${t.dim}">prompt -> verified result</text>`
  );

  // Row 1: steps 1 -> 2 -> 3
  const r1 = [
    { n: "1", title: "load context", desc: "rules + active preferences", tag: "tb learn list", color: t.head },
    { n: "2", title: "isolate work", desc: "clean git worktree", tag: "delivery", color: t.dot },
    { n: "3", title: "build & qa", desc: "desktop + mobile browser", tag: "visual-qa", color: t.own },
  ];
  const w1 = 212;
  const g1 = 22;
  r1.forEach((s, i) => {
    const x = i * (w1 + g1);
    const y = 50;
    out.push(`<rect x="${x}" y="${y}" width="${w1}" height="68" rx="6" fill="${t.fill}" stroke="${s.color}" stroke-width="1.35"/>`);
    out.push(`<text x="${x + 12}" y="${y + 22}" font-size="13" fill="${t.text}" font-weight="700">${s.n} · ${esc(s.title)}</text>`);
    out.push(`<text x="${x + 12}" y="${y + 40}" font-size="12" fill="${t.sub}">${esc(s.desc)}</text>`);
    const tag = pill(x + 12, y + 46, s.tag, s.color, t.card, 11, 17);
    out.push(tag.svg);
    if (i < 2) {
      const ax1 = x + w1 + 3;
      const ax2 = x + w1 + g1 - 3;
      out.push(`<line x1="${ax1}" y1="${y + 34}" x2="${ax2}" y2="${y + 34}" stroke="${t.dot}" stroke-width="1.75"/>`);
      out.push(`<path d="M${ax2 - 5} ${y + 29} L${ax2} ${y + 34} L${ax2 - 5} ${y + 39}" fill="none" stroke="${t.dot}" stroke-width="1.75"/>`);
    }
  });

  // Connector from row 1 to row 2
  out.push(`<path d="M574 118 V129 H164 V138" fill="none" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<path d="M159 134 L164 140 L169 134" fill="none" stroke="${t.spine}" stroke-width="1.5"/>`);

  // Row 2: steps 4 -> 5
  const r2 = [
    { n: "4", title: "verify & ship", desc: "runs checks; tracks ci & reviews if asked", tag: "tb verify", color: t.up },
    { n: "5", title: "learn", desc: "records any correction for future runs", tag: "tb learn record", color: t.ok },
  ];
  const w2 = 328;
  const g2 = 24;
  r2.forEach((s, i) => {
    const x = i * (w2 + g2);
    const y = 142;
    out.push(`<rect x="${x}" y="${y}" width="${w2}" height="68" rx="6" fill="${t.fill}" stroke="${s.color}" stroke-width="1.35"/>`);
    const tag = pillRight(x + w2 - 12, y + 10, s.tag, s.color, t.card, 11.5, 20);
    out.push(tag.svg);
    out.push(`<text x="${x + 12}" y="${y + 24}" font-size="13.5" fill="${t.text}" font-weight="700">${s.n} · ${esc(s.title)}</text>`);
    out.push(`<text x="${x + 12}" y="${y + 49}" font-size="12.5" fill="${t.sub}">${esc(s.desc)}</text>`);
    if (i === 0) {
      const ax1 = x + w2 + 3;
      const ax2 = x + w2 + g2 - 3;
      out.push(`<line x1="${ax1}" y1="${y + 34}" x2="${ax2}" y2="${y + 34}" stroke="${t.dot}" stroke-width="1.75"/>`);
      out.push(`<path d="M${ax2 - 5} ${y + 29} L${ax2} ${y + 34} L${ax2 - 5} ${y + 39}" fill="none" stroke="${t.dot}" stroke-width="1.75"/>`);
    }
  });

  return wrapSvg(root, H, taskflowAlt, out.join("\n"));
}

// 4. One toolkit, every agent (compact horizontal, 680x240)
export const toolkitAlt =
  "Tinderbox shared toolkit architecture: Claude Code, Codex, OpenCode and Antigravity connect to one shared context layer with learned preferences, workflow defaults and the tb CLI, backed by local SQLite or optional Postgres sync on Linux, macOS and Windows.";

export function toolkitSvg(root, theme) {
  const t = THEMES[theme];
  const H = 240;
  const out = [];

  // Top 4 agent pills
  const agents = ["claude code", "codex", "opencode", "antigravity"];
  const aw = 161;
  const ag = 12;
  const centers = [];
  agents.forEach((name, i) => {
    const x = i * (aw + ag);
    const cx = x + aw / 2;
    centers.push(cx);
    out.push(
      `<rect x="${x}" y="2" width="${aw}" height="34" rx="5" fill="${t.fill}" stroke="${t.spine}" stroke-width="1.4"/>` +
        `<text x="${cx}" y="24" text-anchor="middle" font-size="14" fill="${t.text}" font-weight="700">${esc(name)}</text>`
    );
    out.push(`<line x1="${cx}" y1="36" x2="${cx}" y2="46" stroke="${t.spine}" stroke-width="1.4"/>`);
  });

  // Bus + labels
  out.push(`<line x1="${centers[0]}" y1="46" x2="${centers[3]}" y2="46" stroke="${t.spine}" stroke-width="1.4"/>`);
  out.push(`<line x1="340" y1="46" x2="340" y2="62" stroke="${t.dot}" stroke-width="1.75"/>`);
  out.push(`<path d="M335 57 L340 63 L345 57" fill="none" stroke="${t.dot}" stroke-width="1.75"/>`);
  out.push(`<text x="328" y="60" text-anchor="end" font-size="11.5" fill="${t.dim}">pick any of the 4</text>`);
  out.push(`<text x="352" y="60" text-anchor="start" font-size="11.5" fill="${t.dim}">linux · macos · windows</text>`);

  // Center box with 3 side-by-side cards
  out.push(`<rect x="0" y="66" width="${W}" height="114" rx="8" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.75"/>`);
  out.push(`<text x="14" y="88" font-size="15" fill="${t.head}" font-weight="700">// tinderbox</text>`);
  out.push(`<text x="${W - 14}" y="88" text-anchor="end" font-size="12.5" fill="${t.dim}">shared context layer &amp; agent toolkit</text>`);

  const pillars = [
    { title: "preferences", color: t.own, l1: "learns from fixes", l2: "loads on every run" },
    { title: "workflows", color: t.head, l1: "qa · pr · worktrees", l2: "toggle in tb setup" },
    { title: "tb cli", color: t.up, l1: "setup · doctor · verify", l2: "pretty tty · --json" },
  ];
  const pw = 210;
  const pg = 11;
  pillars.forEach((p, i) => {
    const x = 14 + i * (pw + pg);
    out.push(
      `<rect x="${x}" y="100" width="${pw}" height="68" rx="6" fill="${t.card}" stroke="${p.color}" stroke-width="1.35"/>` +
        `<text x="${x + 12}" y="120" font-size="13.5" fill="${p.color}" font-weight="700">${esc(p.title)}</text>` +
        `<text x="${x + 12}" y="140" font-size="12" fill="${t.text}">${esc(p.l1)}</text>` +
        `<text x="${x + 12}" y="157" font-size="11.5" fill="${t.dim}">${esc(p.l2)}</text>`
    );
  });

  // Bottom storage split
  out.push(`<line x1="340" y1="180" x2="340" y2="191" stroke="${t.spine}" stroke-width="1.4"/>`);
  out.push(`<line x1="210" y1="191" x2="470" y2="191" stroke="${t.spine}" stroke-width="1.4"/>`);
  out.push(`<line x1="210" y1="191" x2="210" y2="202" stroke="${t.spine}" stroke-width="1.4"/>`);
  out.push(`<line x1="470" y1="191" x2="470" y2="202" stroke="${t.spine}" stroke-width="1.4"/>`);

  out.push(
    `<rect x="90" y="202" width="240" height="34" rx="5" fill="${t.fill}" stroke="${t.ok}" stroke-width="1.4"/>` +
      `<text x="210" y="224" text-anchor="middle" font-size="13" fill="${t.text}" font-weight="700">sqlite (local default)</text>`
  );
  out.push(
    `<rect x="350" y="202" width="240" height="34" rx="5" fill="${t.fill}" stroke="${t.spine}" stroke-width="1.4"/>` +
      `<text x="470" y="224" text-anchor="middle" font-size="13" fill="${t.sub}">postgres (optional sync)</text>`
  );

  return wrapSvg(root, H, toolkitAlt, out.join("\n"));
}

// 5. All 10 real workflow defaults (compact 2-column 5x2 grid, 680x268)
export function defaultsAlt(items) {
  return (
    `All ${items.length} opinionated workflow defaults pre-filled in tb setup: ` +
    items.map((d) => `${d.label} (${d.enforcerLabel})`).join(", ") +
    "."
  );
}

export function defaultsSvg(root, items, theme) {
  const t = THEMES[theme];
  const rows = Math.ceil(items.length / 2);
  const rowH = 34;
  const rowGap = 6;
  const gridBottom = 40 + rows * rowH + (rows - 1) * rowGap;
  const H = gridBottom + 34;
  const colW = 322;
  const colGap = 12;
  const out = [];

  out.push(`<rect x="0" y="2" width="${W}" height="${H - 4}" rx="8" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.5"/>`);
  out.push(`<text x="14" y="26" font-size="15" fill="${t.head}" font-weight="700">// workflow defaults (${items.length})</text>`);
  out.push(`<text x="${W - 14}" y="26" text-anchor="end" font-size="12" fill="${t.dim}">toggle any in tb setup</text>`);

  items.forEach((d, i) => {
    const col = i % 2;
    const row = Math.floor(i / 2);
    const x = 12 + col * (colW + colGap);
    const y = 40 + row * (rowH + rowGap);
    const pColor = d.enforcerKind === "cyan" ? t.up : d.enforcerKind === "purp" ? t.head : t.own;
    out.push(`<rect x="${x}" y="${y}" width="${colW}" height="${rowH}" rx="5" fill="${t.card}" stroke="${t.sep}" stroke-width="1.15"/>`);
    out.push(`<text x="${x + 10}" y="${y + 21}" font-size="12" fill="${t.ok}" font-weight="700">[x]</text>`);
    out.push(`<text x="${x + 36}" y="${y + 21}" font-size="12" fill="${t.text}">${esc(d.label)}</text>`);
    const tag = pillRight(x + colW - 8, y + 7, d.enforcerLabel, pColor, t.fill, 10.5, 20);
    out.push(tag.svg);
  });

  // Legend
  const ly = gridBottom + 21;
  let lx = 14;
  for (const [label, c] of [["skill", t.own], ["rule file", t.head], ["mcp", t.up]]) {
    out.push(
      `<rect x="${lx}" y="${ly - 10}" width="11" height="11" rx="2" fill="${t.fill}" stroke="${c}" stroke-width="1.25"/>` +
        `<text x="${lx + 16}" y="${ly}" font-size="12" fill="${t.dim}">${label}</text>`
    );
    lx += 16 + Math.round(label.length * 6) + 18;
  }

  return wrapSvg(root, H, defaultsAlt(items), out.join("\n"));
}
