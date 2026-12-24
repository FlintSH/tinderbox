# Web component specifications (v2)

All measurements come from [v2 core CSS](source/web/style-new.css), [v2 mobile CSS](source/web/mobile.css), [templates](source/web/index.ejs), [computed styles](evidence/computed.json), and visually reviewed v2 captures.

## Masthead and embedded folder-tab navigation

### Desktop (`>= 860px`)

- **Header (`.site-header` / `.header-grid`)**: transparent over the veiled pixel sky (subtle top-down darkening via `#crt::before`), `max-width: var(--page-max)` (`1220px`), `grid-template-columns: 1fr auto`, `padding: 24px 0 14px`.
- **Identity**: `logo.png` (`280x60` aspect ratio preserved, crisp pixelated) paired with a quiet `13px` tagline (`--text-secondary`).
- **Status strip (`.status-grid`)**: four compact readouts (`STATUS`, `LOCAL TIME`, `TEMP`, `MOOD`) separated by quiet vertical hairlines, `10px` uppercase `--text-dim` labels above `13px` `600` tabular values colored by semantic state.
- **Embedded folder tabs (`.main-nav`)**:
  - Left group (`home`, `about`, `blog`, `guestbook`, `journal`) sits directly flush with the top edge of the main content column.
  - **Active tab (`.nav-link.active`)**: solid `--active-tab-bg` (`#0c0b17`), `1px` top/left/right border (`--border-color`), `border-bottom: 0`, `border-radius: 8px 8px 0 0`, and two concave bottom fillets (`::before` / `::after`) that physically fuse the tab into the top card border.
  - **Inactive tabs (`.nav-link:not(.active):not(.external)`)**: quiet transparent resting state (`--text-dim`), lighting up softly on hover without creating heavy button clutter.
  - **External links (`discord ↗`, `github ↗`, `contact ↗`)**: aligned horizontally across the `290px` sidebar column on the right (`justify-content: space-between` / centered over the sidebar), no awkward divider line spanning the gap between columns.

### Mobile (`<= 859px`)

- **Masthead**: single clean row (`grid-template-columns: auto minmax(0, 1fr)`), half-scale `30px`-tall `FlintSH` wordmark on the left, quiet live presence badge on the right (`padding: 5px 9px`, `6px` radius, `6px` status dot). Tagline, clock, temperature, and raw mood decimals stay desktop-only to avoid phone information density.
- **Segmented nav rail (`.nav-links`)**: full-width contained matte bar (`background: var(--bg-secondary)`, `1px solid var(--border-subtle)`, `border-radius: 8px`, `padding: 3px`, `gap: 2px`).
  - Inactive tabs are transparent flex pills (`12.5px`, `500`, `--text-dim`, `padding: 8px 6px`).
  - Active tab is a clean violet-tinted pill (`background: rgba(var(--primary-rgb), 0.18)`, `border-color: rgba(var(--primary-rgb), 0.42)`, `--text-primary`).
  - External links move into the footer on mobile.
- **Zero horizontal overflow (`0px`)** verified at `390x844` across all pages.

## Profile card and inline hover repo cards

- **`.profile-card`**: `background: var(--bg-secondary)`, `1px solid var(--border-color)`, `10px` radius, `padding: 26px 30px 20px`, two-column grid (`auto minmax(0, 1fr)`) with `28px` column gap.
- **Avatar (`#avatar`)**: `10px` radius, `1px` border, crisp `image-rendering: pixelated`, height aligned cleanly with the intro text block.
- **Title + metadata**: `Flint Pixel` `2.3rem` (`36.8px`) hero title with animated `[ username ]` / `[ irl ]` switcher and violet-to-rose gradient handle (`FlintSH` / `Zach`). Role, company, and location sit cleanly on a single scannable metadata line rather than stacked pill clutter.
- **Inline expandable project links (`.hero-repo` / `.hero-repo-card`)**: notable repos appear naturally inside the bio prose (`Flare`, `tinderbox`, `Reve-SDK`, `Disclone`) with quiet underlines (`--primary-bright`) and **no superscript star clutter**. Hovering or focusing reveals a clean `--bg-elevated` card (`border: 1px solid var(--border-color)`, `7px` radius) showing `owner/repo`, a crisp `14px` star icon + count, one-line description, language dot, and `github ↗`.
- **Stats footer (`.hero-stats`)**: clean horizontal row under a subtle hairline (`total visits`, `unique visitors`, `online now`) with bold tabular violet numbers (`15px`) and quiet `12px` labels, **no redundant green dot** on the online count.

## Interactive showcase banner (tinderbox pattern)

When featuring a flagship project or toolkit, use a structured two-zone card (`.promo-banner.tinderbox-banner`) instead of a static ad block:

- **Top utility bar (`.tbx-topbar`)**: `--bg-tertiary` strip (`padding: 10px 24px`, `1px solid var(--border-subtle)` bottom divider) holding a `//` label on the left and honest, colored compatibility/ecosystem icons (`.banner-providers`) with dark tooltips on the right. Keep provider icons in their authentic colors (e.g., Claude terracotta, OpenAI/Codex monochrome white, Antigravity multicolor mark, OpenCode light/slate mark) without hover boxes that jump or misfire.
- **Main body (`.banner-content`)**: `Flint Pixel` `h3` title + crisp single-line pitch on the left, paired with a vertically centered unified CTA button (`.banner-cta`) on the right that embeds the product mark directly inside the button (`--bg-tertiary`, `1px` border, `6px` radius).
- **Hover interactive story (`.tbx-viz`)**: hovering or focusing the banner smoothly crossfades the left copy into a high-level, self-explanatory visual workflow (for example, showing a user correction -> saved to memory -> recalled on the next task -> mistake never repeated) with a thin 4-segment progress bar. Keep step tags plain English and high-level; never use `01`/`02`/`03` labels.

## Live telemetry & data visualization grammar (Token Burn)

The Token Burn observatory (`.token-burn-section`) establishes the v2 visual language for real-time metrics and charts:

- **Section header**: uppercase `// AI-DEV · TOKEN BURN` on the left, compact range switcher tabs (`TODAY`, `7 DAYS`, `ALL TIME`, `role="tablist"`) on the right (`11px`, `5px` radius, `--bg-tertiary` inactive, solid `--primary` fill + `--bg-canvas` bold ink when active).
- **Primary readout row (`.tb-top-row`)**:
  - Left: monumental `Flint Pixel` `39.2px` rolling odometer total (`#tbTotalTokens`) with `tabular-nums`, smooth vertical digit reels when updating, and a quiet range caption beside it (`tokens · last 7 days`).
  - Right: aligned two-line telemetry stack with inline 3-bar animated equalizer (`.tb-live-eq`) + active agent count (`46 agents`) + separator + live generation speed (`2.70K tok/s` in `--success`), above a compact `in / cache / out` breakdown (`12px` mono).
  - **Zero-layout-shift rule**: reserve explicit `ch` widths (`min-width: 11.5ch` on `.tb-rate-readout`, `min-width: 5.5ch` on `.tb-breakdown b`, `min-width: 6ch` on `.tb-leg-rate`) with `font-variant-numeric: tabular-nums` so fast-changing live metrics never shift adjacent text horizontally.
- **Stepped pixel bar chart (`.tb-pixel-chart`)**:
  - Recessed `--bg-primary` box (`7px` radius, `1px solid var(--border-subtle)`, `padding: 16px 16px 12px`).
  - 28 columns of stacked `7px`-tall discrete pixel blocks (`2px` gap) colored by elevation ramp:
    - Base: `rgba(var(--primary-rgb), 0.34)`
    - `.mid`: `var(--primary)` (`#9b72ff`)
    - `.hi`: `var(--primary-bright)` (`#c1a3ff`)
    - `.peak`: `var(--secondary)` (`#f472b6`)
  - Interactive hover/focus highlights the active day's columns, dims peers (`opacity: 0.42`), and floats a `--bg-tertiary` tooltip (`.tb-chart-tooltip`) with exact date, total, breakdown, and per-provider shares.
- **Segmented share ribbon & legend (`.tb-ribbon-track` / `.tb-ribbon-legend`)**: `10px`-tall segmented horizontal bar (`4px` radius, `2px` gaps) over a 4-column legend with `9px` square swatches, provider percentages, and fixed-width live per-provider rates.
- **Footer strip**: active repository chips (`<code>` pills in `--bg-primary` with `--border-subtle`) left, peak day summary right.

## Compact sidebar widgets

Widgets sit in a `290px` right column (`gap: 16px`, `padding: 16px 18px`, `--bg-secondary`, `10px` radius, `1px solid var(--border-color)`). Each widget feels like a purpose-built miniature instrument rather than a generic text box:

- **Now Playing (`.music`)**: square cover art (`image-container`, no vinyl disc gimmick), live equalizer bars when playing, track/artist lines, and a bottom metadata bar with `Last:` timestamp left and `last.fm ↗` right.
- **Recent Posts (`.blog-widget`)**: clean stacked rows separated by `1px` subtle hairlines, compact date above bold post title, crisp `14px` geometric right arrow (`.post-arrow`) that nudges `2px` on hover, **no zero-padded numbering**.
- **Webring & Links (`.webring-widget`)**: continuous 88×31 pixel button marquee inside `.button-carousel` with soft left/right edge fade masks (`mask-image`), followed by the animated `mybutton.gif` (`88x31`) paired cleanly with a compact `Copy Code` button.
- **Latest Commits (`.commits-widget`)**: vertical git-rail timeline with commit dot nodes (`.commit-node`), repo name + muted 7-char SHA + compact age (`1h`, `10h`) on line 1, commit message on line 2, `View GitHub →` footer link.
- **Click Counter (`.counter-widget`)**: compact inline readout (clicks + contributors) beside the tactile square pixel button, with `Last clicked` footer line.
- **Settings (`.settings-widget`)**: custom `28x16px` slide toggle checkboxes (`3px` radius, `--bg-primary` track, violet tint + bright thumb when checked).

## Window metaphors, forms, and journal

- **Terminal (`about_flint.sh`), Editor (`~/web/blog_schedule.js`), Browser (blog post), Journal (`~/journal.log`)**: keep the signature 1px `--border-color` frame (`10px` radius, `--shadow-panel`) and `--bg-tertiary` header bar (`border-bottom: 1px solid var(--border-subtle)`) with classic `11px` traffic-light dots (`#ff5f57`, `#ffbd2e`, `#28ca42`).
- **Inputs & primary buttons**:
  - Inputs (`.gb-input`): `--bg-primary`, `13.5px` `JetBrains Mono`, `1px solid var(--border-subtle)`, `5px` radius, `--text-primary` text, `--border-hover` on focus.
  - Primary solid submit (`.gb-submit`, `#message-input button`, `.filter-badge.active`): `--primary` fill (`#9b72ff`) with high-contrast dark ink (`--bg-canvas` `#070611`, `font-weight: 700`).
  - Secondary / utility buttons (`.copy-button`, `.banner-cta`, `.action-button`): `--bg-tertiary` fill, `1px solid var(--border-color)`, `--text-primary` ink, shifting to `--bg-elevated` and `--border-hover` on hover.
- **Journal heatmap (`.cal-day`)**: `3px` radius cells with refined Midnight Violet intensity ramp:
  - `lvl-0`: `rgba(255, 255, 255, 0.043)`
  - `lvl-1`: `rgba(155, 114, 255, 0.28)`
  - `lvl-2`: `rgba(155, 114, 255, 0.54)`
  - `lvl-3`: `rgba(186, 128, 232, 0.80)`
  - `lvl-4`: `#f472b6` (`--secondary`)
  - `mood-only`: `rgba(56, 189, 248, 0.46)` (`--accent`)
  - `excused`: warm amber diagonal hatch (`--warning`)
