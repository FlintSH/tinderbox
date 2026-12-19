// Phone-first dual-theme SVG diagrams for the README (dark + light GitHub canvases).
// Every diagram uses a 520px viewBox and >= 14.5px Terminus monospace type so body copy
// stays >= 10px even on a 390px phone screen (358px GitHub content width).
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

const W = 520;
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");

function wrapSvg(root, h, title, body, renderW = 766) {
  const font = readFileSync(
    join(root, "skills/fl1nt-design/assets/fonts/terminusttf-4.49.3-webfont.woff2")
  ).toString("base64");
  const outH = Math.round((renderW * h) / W);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${renderW}" height="${outH}" viewBox="0 0 ${W} ${h}" role="img">
<title>${esc(title)}</title>
<style>@font-face{font-family:"tbx-mono";src:url(data:font/woff2;base64,${font}) format("woff2")}text{font-family:"tbx-mono",ui-monospace,"SFMono-Regular",Menlo,monospace}</style>
${body}
</svg>
`;
}

function pill(x, y, text, color, fill, fs = 14) {
  const pw = Math.round(text.length * (fs * 0.5) + 18);
  const ph = 24;
  return {
    w: pw,
    svg:
      `<rect x="${x}" y="${y}" width="${pw}" height="${ph}" rx="4" fill="${fill}" stroke="${color}" stroke-width="1.25"/>` +
      `<text x="${x + pw / 2}" y="${y + 17}" text-anchor="middle" font-size="${fs}" fill="${color}" font-weight="700">${esc(text)}</text>`,
  };
}

function pillRight(rightX, y, text, color, fill, fs = 14) {
  const pw = Math.round(text.length * (fs * 0.5) + 18);
  return pill(rightX - pw, y, text, color, fill, fs);
}

// 1. Without tinderbox vs with tinderbox
export const compareAlt =
  "Comparison of a task without tinderbox versus with tinderbox. Without tinderbox: your fixes stay in one agent and new sessions forget your rules, agents guess and drift, you repeat the same corrections, and switching agents resets everything. With tinderbox: global rules and active preferences load on start, the delivery router owns worktrees and verification, repeated corrections promote into active rules, and Claude Code, Codex, OpenCode and Antigravity all share the gain.";

export function compareSvg(root, theme) {
  const t = THEMES[theme];
  const out = [];

  const renderBlock = (y0, heading, headingColor, outerFill, outerStroke, arrowColor, stepColors, steps) => {
    const stepH = 54;
    const stepGap = 14;
    const boxH = 50 + steps.length * stepH + (steps.length - 1) * stepGap + 14;
    out.push(
      `<rect x="8" y="${y0}" width="${W - 16}" height="${boxH}" rx="8" fill="${outerFill}" stroke="${outerStroke}" stroke-width="1.75"/>`
    );
    out.push(
      `<text x="24" y="${y0 + 32}" font-size="18" fill="${headingColor}" font-weight="700">${esc(heading)}</text>`
    );

    steps.forEach(([title, sub], i) => {
      const sy = y0 + 48 + i * (stepH + stepGap);
      const sc = stepColors[i];
      out.push(
        `<rect x="22" y="${sy}" width="${W - 44}" height="${stepH}" rx="6" fill="${t.card}" stroke="${sc}" stroke-width="1.4"/>` +
          `<text x="36" y="${sy + 23}" font-size="16" fill="${t.text}" font-weight="700">${esc(title)}</text>` +
          `<text x="36" y="${sy + 43}" font-size="15" fill="${t.sub}">${esc(sub)}</text>`
      );
      if (i < steps.length - 1) {
        const ay1 = sy + stepH;
        const ay2 = sy + stepH + stepGap - 2;
        out.push(`<line x1="260" y1="${ay1}" x2="260" y2="${ay2}" stroke="${arrowColor}" stroke-width="1.75"/>`);
        out.push(
          `<path d="M254 ${ay2 - 6} L260 ${ay2 + 1} L266 ${ay2 - 6}" fill="none" stroke="${arrowColor}" stroke-width="1.75"/>`
        );
      }
    });
    return y0 + boxH;
  };

  const yMid = renderBlock(
    8,
    "x  without tinderbox",
    t.err,
    t.mutedCard,
    t.mutedBorder,
    t.mutedArrow,
    [t.mutedBorder, t.mutedBorder, t.mutedBorder, t.err],
    [
      ["your fixes stay in one agent", "new sessions forget your rules"],
      ["agent guesses and drifts", "wrong commit format, skipped checks"],
      ["you repeat yourself again", "same corrections on every task"],
      ["switch agents, start over", "claude never teaches codex"],
    ]
  );

  const yEnd = renderBlock(
    yMid + 16,
    "+  with tinderbox",
    t.ok,
    t.hubFill,
    t.dot,
    t.dot,
    [t.head, t.dot, t.own, t.ok],
    [
      ["context loads on start", "global rules + active preferences"],
      ["delivery router owns the task", "worktree, browser qa, verify and pr"],
      ["repeated corrections stick", "tb learn record promotes your rules"],
      ["every agent shares the gain", "claude · codex · opencode · antigravity"],
    ]
  );

  return wrapSvg(root, yEnd + 8, compareAlt, out.join("\n"));
}

// 2. How tinderbox learns preferences and uses them in future sessions
export const preferencesAlt =
  "How tinderbox learns preferences and uses them in future sessions. Step 1, first task in Claude Code: you ask for short lowercase commit messages and Claude runs tb learn record. Step 2, second task in any agent: the same correction comes up again, or you pass --explicit once, and tinderbox promotes it to an active preference. Step 3, future sessions across Claude Code, Codex, OpenCode and Antigravity: tb learn list loads it at session start and Codex suggests 'fix mobile nav' with no reminder needed.";

export function preferencesSvg(root, theme) {
  const t = THEMES[theme];
  const out = [];

  const steps = [
    {
      tag: "1 · first task",
      agent: "claude code",
      color: t.own,
      l1: 'you: "keep commits short and lowercase"',
      l2: "claude saves it with tb learn record",
      foot: "saved as observation (waiting for 2nd task)",
      footColor: t.dim,
    },
    {
      tag: "2 · second task",
      agent: "any agent",
      color: t.head,
      l1: "same correction comes up once more",
      l2: "or pass --explicit to activate right away",
      foot: "promoted -> active preference",
      footColor: t.ok,
    },
    {
      tag: "3 · future sessions",
      agent: "all 4 agents",
      color: t.up,
      l1: "tb learn list loads it at session start",
      l2: 'codex suggests "fix mobile nav"',
      foot: "claude · codex · opencode · antigravity",
      footColor: t.sub,
    },
  ];

  let y = 8;
  steps.forEach((s, i) => {
    const h = 116;
    out.push(
      `<rect x="8" y="${y}" width="${W - 16}" height="${h}" rx="8" fill="${t.fill}" stroke="${s.color}" stroke-width="1.5"/>`
    );
    const pLeft = pill(22, y + 14, s.tag, s.color, t.card, 14);
    const pRight = pillRight(W - 22, y + 14, s.agent, t.dim, t.card, 14);
    out.push(pLeft.svg, pRight.svg);
    out.push(`<text x="22" y="${y + 62}" font-size="16" fill="${t.text}" font-weight="700">${esc(s.l1)}</text>`);
    out.push(`<text x="22" y="${y + 84}" font-size="15" fill="${t.sub}">${esc(s.l2)}</text>`);
    out.push(`<text x="22" y="${y + 105}" font-size="14.5" fill="${s.footColor}">${esc(s.foot)}</text>`);

    y += h;
    if (i < steps.length - 1) {
      out.push(`<line x1="260" y1="${y}" x2="260" y2="${y + 16}" stroke="${t.dot}" stroke-width="2"/>`);
      out.push(`<path d="M254 ${y + 10} L260 ${y + 17} L266 ${y + 10}" fill="none" stroke="${t.dot}" stroke-width="2"/>`);
      y += 18;
    }
  });

  // Bottom qualitative compounding callout (no fake chart)
  y += 16;
  out.push(
    `<rect x="8" y="${y}" width="${W - 16}" height="96" rx="8" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.75"/>`
  );
  out.push(`<text x="24" y="${y + 28}" font-size="17" fill="${t.head}" font-weight="700">// compounds as you work</text>`);
  out.push(
    `<text x="24" y="${y + 54}" font-size="15" fill="${t.text}">each correction sharpens your shared rules, so</text>` +
      `<text x="24" y="${y + 76}" font-size="15" fill="${t.text}">agents hit your standards without hand-holding.</text>`
  );
  y += 108;

  // Real CLI config modes strip
  const p1 = pill(8, y, "two-tasks · one-task · explicit-only", t.dim, t.fill, 14);
  const p2 = pillRight(W - 8, y, "global / project", t.dim, t.fill, 14);
  out.push(p1.svg, p2.svg);
  y += 32;

  return wrapSvg(root, y + 6, preferencesAlt, out.join("\n"));
}

// 3. Concrete task walkthrough: "fix the mobile nav"
export const taskflowAlt =
  "Concrete walkthrough of a task flowing through tinderbox: 'fix the mobile nav'. 1, load context: global rules and active preferences load via tb learn list. 2, isolate work: delivery creates a clean git worktree. 3, build and qa: agent edits the code and visual-qa checks desktop and mobile in a real browser. 4, verify and ship: tb verify runs checks and pr-follow-through monitors CI and reviews if asked. 5, learn: any correction runs tb learn record so future sessions improve.";

export function taskflowSvg(root, theme) {
  const t = THEMES[theme];
  const out = [];

  // Task header
  out.push(
    `<rect x="8" y="8" width="${W - 16}" height="46" rx="8" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.75"/>` +
      `<text x="24" y="37" font-size="17" fill="${t.head}" font-weight="700">task:</text>` +
      `<text x="80" y="37" font-size="17" fill="${t.text}">"fix the mobile nav"</text>`
  );

  const steps = [
    { n: "1", title: "load context", desc: "global rules + active preferences", tag: "tb learn list", color: t.head },
    { n: "2", title: "isolate work", desc: "starts a clean git worktree", tag: "delivery", color: t.dot },
    { n: "3", title: "build & browser qa", desc: "edits code, checks desktop + mobile", tag: "visual-qa", color: t.own },
    { n: "4", title: "verify & pr", desc: "runs checks; tracks ci if asked", tag: "tb verify", color: t.up },
    { n: "5", title: "learn", desc: "records any correction for next time", tag: "tb learn record", color: t.ok },
  ];

  const xSpine = 28;
  let y = 72;
  const dots = [];
  steps.forEach((s) => {
    const h = 62;
    dots.push({ y: y + h / 2, color: s.color });
    out.push(
      `<rect x="52" y="${y}" width="${W - 60}" height="${h}" rx="7" fill="${t.fill}" stroke="${s.color}" stroke-width="1.4"/>`
    );
    const tag = pillRight(W - 22, y + 10, s.tag, s.color, t.card, 14);
    out.push(tag.svg);
    out.push(`<text x="66" y="${y + 27}" font-size="16" fill="${t.text}" font-weight="700">${esc(s.title)}</text>`);
    out.push(`<text x="66" y="${y + 49}" font-size="15" fill="${t.sub}">${esc(s.desc)}</text>`);
    y += h + 14;
  });

  // Left vertical spine connecting steps
  const yStart = 54;
  const yEnd = dots[dots.length - 1].y;
  out.push(`<line x1="${xSpine}" y1="${yStart}" x2="${xSpine}" y2="${yEnd}" stroke="${t.spine}" stroke-width="2"/>`);
  dots.forEach((d, i) => {
    out.push(`<line x1="${xSpine}" y1="${d.y}" x2="52" y2="${d.y}" stroke="${t.spine}" stroke-width="1.5"/>`);
    out.push(`<circle cx="${xSpine}" cy="${d.y}" r="11" fill="${t.card}" stroke="${d.color}" stroke-width="2"/>`);
    out.push(`<text x="${xSpine}" y="${d.y + 5}" text-anchor="middle" font-size="14" fill="${d.color}" font-weight="700">${i + 1}</text>`);
  });

  return wrapSvg(root, y, taskflowAlt, out.join("\n"));
}

// 4. One toolkit, every agent
export const toolkitAlt =
  "Tinderbox shared toolkit architecture: Claude Code, Codex, OpenCode and Antigravity connect to one shared context layer with learned preferences, workflow defaults and the tb CLI, backed by local SQLite or optional Postgres sync on Linux, macOS and Windows.";

export function toolkitSvg(root, theme) {
  const t = THEMES[theme];
  const out = [];

  // 2x2 agent grid at top
  const agents = [
    ["claude code", 8, 8],
    ["codex", 266, 8],
    ["opencode", 8, 58],
    ["antigravity", 266, 58],
  ];
  const aw = 246;
  const ah = 40;
  agents.forEach(([name, x, y]) => {
    out.push(
      `<rect x="${x}" y="${y}" width="${aw}" height="${ah}" rx="6" fill="${t.fill}" stroke="${t.spine}" stroke-width="1.5"/>` +
        `<text x="${x + aw / 2}" y="${y + 26}" text-anchor="middle" font-size="16" fill="${t.text}" font-weight="700">${esc(name)}</text>`
    );
  });

  // Downward connector + OS caption
  out.push(`<line x1="131" y1="98" x2="131" y2="112" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<line x1="389" y1="98" x2="389" y2="112" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<line x1="131" y1="112" x2="389" y2="112" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<line x1="260" y1="112" x2="260" y2="136" stroke="${t.dot}" stroke-width="2"/>`);
  out.push(`<path d="M254 130 L260 137 L266 130" fill="none" stroke="${t.dot}" stroke-width="2"/>`);
  out.push(`<text x="242" y="130" text-anchor="end" font-size="14" fill="${t.dim}">pick any of the 4</text>`);
  out.push(`<text x="278" y="130" text-anchor="start" font-size="14" fill="${t.dim}">linux · macos · windows</text>`);

  // Center shared context box with 3 clean full-width rows
  out.push(`<rect x="8" y="142" width="${W - 16}" height="216" rx="8" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="2"/>`);
  out.push(`<text x="24" y="170" font-size="18" fill="${t.head}" font-weight="700">// tinderbox</text>`);
  out.push(`<text x="${W - 24}" y="170" text-anchor="end" font-size="14.5" fill="${t.dim}">shared context layer</text>`);

  const pillars = [
    { name: "preferences", color: t.own, desc: "learns from corrections, loads on start" },
    { name: "workflows", color: t.head, desc: "delivery, browser qa, pr follow-through" },
    { name: "tb cli", color: t.up, desc: "setup, doctor, verify · tty + --json" },
  ];
  pillars.forEach((p, i) => {
    const py = 184 + i * 54;
    out.push(
      `<rect x="22" y="${py}" width="${W - 44}" height="44" rx="6" fill="${t.card}" stroke="${p.color}" stroke-width="1.4"/>`
    );
    const badge = pill(32, py + 10, p.name, p.color, t.fill, 14);
    out.push(badge.svg);
    out.push(`<text x="${32 + badge.w + 12}" y="${py + 27}" font-size="14.5" fill="${t.text}">${esc(p.desc)}</text>`);
  });

  // Bottom storage split
  out.push(`<line x1="260" y1="358" x2="260" y2="372" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<line x1="131" y1="372" x2="389" y2="372" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<line x1="131" y1="372" x2="131" y2="384" stroke="${t.spine}" stroke-width="1.5"/>`);
  out.push(`<line x1="389" y1="372" x2="389" y2="384" stroke="${t.spine}" stroke-width="1.5"/>`);

  out.push(
    `<rect x="8" y="384" width="246" height="44" rx="6" fill="${t.fill}" stroke="${t.ok}" stroke-width="1.5"/>` +
      `<text x="131" y="411" text-anchor="middle" font-size="15" fill="${t.text}" font-weight="700">sqlite (local default)</text>`
  );
  out.push(
    `<rect x="266" y="384" width="246" height="44" rx="6" fill="${t.fill}" stroke="${t.spine}" stroke-width="1.5"/>` +
      `<text x="389" y="411" text-anchor="middle" font-size="15" fill="${t.sub}">postgres (optional sync)</text>`
  );

  return wrapSvg(root, 438, toolkitAlt, out.join("\n"));
}

// 5. All 10 real workflow defaults (single source of truth from cli/config.py)
export function defaultsAlt(items) {
  return (
    `All ${items.length} opinionated workflow defaults pre-filled in tb setup: ` +
    items.map((d) => `${d.label} (${d.enforcerLabel})`).join(", ") +
    "."
  );
}

export function defaultsSvg(root, items, theme) {
  const t = THEMES[theme];
  const out = [];
  const rowH = 38;
  const rowGap = 8;
  const rowsBottom = 52 + items.length * rowH + (items.length - 1) * rowGap;
  const totalH = rowsBottom + 44;

  out.push(
    `<rect x="8" y="8" width="${W - 16}" height="${totalH - 16}" rx="8" fill="${t.hubFill}" stroke="${t.dot}" stroke-width="1.75"/>`
  );
  out.push(
    `<text x="24" y="36" font-size="18" fill="${t.head}" font-weight="700">// workflow defaults (${items.length})</text>`
  );
  out.push(
    `<text x="${W - 24}" y="36" text-anchor="end" font-size="14" fill="${t.dim}">toggle any in tb setup</text>`
  );

  items.forEach((d, i) => {
    const y = 52 + i * (rowH + rowGap);
    const pColor = d.enforcerKind === "cyan" ? t.up : d.enforcerKind === "purp" ? t.head : t.own;
    out.push(
      `<rect x="20" y="${y}" width="${W - 40}" height="${rowH}" rx="5" fill="${t.card}" stroke="${t.sep}" stroke-width="1.25"/>`
    );
    out.push(`<text x="32" y="${y + 24}" font-size="15" fill="${t.ok}" font-weight="700">[x]</text>`);
    out.push(`<text x="68" y="${y + 24}" font-size="15" fill="${t.text}">${esc(d.label)}</text>`);
    const tag = pillRight(W - 30, y + 7, d.enforcerLabel, pColor, t.fill, 13.5);
    out.push(tag.svg);
  });

  // Compact legend explaining badge colors (skill, rule, mcp)
  const ly = rowsBottom + 24;
  let lx = 24;
  for (const [label, c] of [["skill", t.own], ["rule file", t.head], ["mcp", t.up]]) {
    out.push(
      `<rect x="${lx}" y="${ly - 11}" width="12" height="12" rx="2" fill="${t.fill}" stroke="${c}" stroke-width="1.4"/>` +
        `<text x="${lx + 18}" y="${ly}" font-size="14" fill="${t.dim}">${label}</text>`
    );
    lx += 18 + Math.round(label.length * 7) + 22;
  }

  return wrapSvg(root, totalH, defaultsAlt(items), out.join("\n"));
}
