# Foundations (v2)

Sources: [v2 core CSS](source/web/style-new.css), [v2 mobile CSS](source/web/mobile.css), [computed styles](evidence/computed.json), and [verified screenshots](evidence.md).

## Identity and direction

The v2 design language reimagines `fl1nt.dev` as modern, artisanal developer craft without losing its unmistakable personal-web identity:

- **Midnight Violet depth over pure black:** deep indigo-black surfaces (`#070611` to `#1b1831`) replace v1's flat `#000000` boxes, establishing a real elevation ladder so panels, chrome bars, inset charts, and popovers separate quietly without loud neon outlines.
- **Custom pixel display + crisp monospace reading:** bespoke **`Flint Pixel`** headings and big telemetry counters preserve the retro-pixel soul, while **`JetBrains Mono`** handles body copy, controls, navigation, and metadata with smooth antialiasing and high legibility.
- **1px architectural hairlines over 2px neon boxes:** primary panels use crisp 1px violet hairlines (`rgba(155, 114, 255, 0.46)`) and subtle dark depth shadows (`--shadow-panel`), keeping glow disciplined for active, focused, and primary interactive states.
- **Clean atmosphere without noise:** the original `blue-bg.gif` pixel night sky lives on a dedicated fixed `html::before` layer (`image-rendering: pixelated`) harmonized through a quiet indigo veil (`html::after`), while CRT strobe flicker, muddy text-shadows, and photo scanlines are retired.

The brand spellings remain distinct: **`fl1nt.dev`** (with digit `1`) for the domain/site brand, and **`FlintSH`** for the handle and pixel wordmark (`logo.png`).

## Exact Midnight Violet palette

Every property below is verbatim from `style-new.css :root`.

| Token | Exact value | Role |
|---|---|---|
| `--primary` | `#9b72ff` | Primary brand violet, active filter/submit fills, primary links, active accents |
| `--primary-dim` | `#794ce6` | Secondary depth violet, hover/pressed fills, subtle gradient stops |
| `--primary-bright` | `#c1a3ff` | Section/widget headings (`//`), hero links, `:focus-visible` outline, high-contrast violet ink |
| `--primary-rgb` | `155, 114, 255` | RGB channels for alpha borders, subtle hovers, and theme-aware tints |
| `--secondary` | `#f472b6` | Calibrated rose pink: hero name gradient end, chart peaks, level-4 heatmap, owner chat |
| `--secondary-rgb` | `244, 114, 182` | RGB channels for rose-tinted accents |
| `--accent` | `#38bdf8` | Calibrated ice cyan: inline code, mood-only heatmap cells, selected metadata highlights |
| `--accent-rgb` | `56, 189, 248` | RGB channels for cyan accents |
| `--success` | `#34d399` | Live streaming rate (`tok/s`), online presence, nonnegative mood, saved confirmation |
| `--warning` | `#fbbf24` | Idle presence, excused heatmap days, correction/warning callouts |
| `--error` | `#f87171` | Offline/DND presence, negative mood, destructive actions, error states |
| `--bg-canvas` | `#070611` | Root page canvas behind pixel sky and dark cutout edges |
| `--bg-primary` | `#0b0a17` | Recessed interiors: inputs, charts, chat log, code editor body, nested inset blocks |
| `--bg-secondary` | `rgba(12, 11, 23, 0.93)` | Primary panels: `.profile-card`, `.section-card`, `.widget`, `.promo-banner`, `.terminal-window`, `.browser-window`, `.journal-hero` |
| `--bg-tertiary` | `#141225` | Chrome headers (`.tbx-topbar`, `.terminal-header`, `.editor-header`, `.browser-header`, `.hero-bar`), nested cards (`.blog-post-card`), filter buttons, tooltips |
| `--bg-elevated` | `#1b1831` | Hover lift surfaces (`.blog-post-card:hover`), floating popovers, `.hero-repo-card`, elevated controls |
| `--bg-overlay` | `rgba(var(--primary-rgb), 0.06)` | Very subtle violet surface wash on interactive rows and active tints |
| `--active-tab-bg` | `#0c0b17` | Embedded desktop active nav tab and its concave bottom fillets (overridden by seasonal and `/home` themes) |
| `--text-primary` | `#f4f3ff` | Primary reading ink, active labels, headings |
| `--text-secondary` | `#cbc8e6` | Descriptions, body prose, secondary readouts |
| `--text-dim` | `#a7a3c9` | Timestamps, uppercase metadata labels, inactive tabs, placeholders |

## Surface elevation and border ladder

Build every layout from this explicit five-step surface stack rather than ad-hoc transparency:

1. **Canvas (`--bg-canvas` `#070611`)**: page ground beneath `html::before` pixel sky and `html::after` indigo veil.
2. **Recessed inset (`--bg-primary` `#0b0a17`)**: charts, text inputs, chat history, code body, checkbox tracks.
3. **Primary panel (`--bg-secondary` `rgba(12, 11, 23, 0.93)`)**: main cards and sidebar widgets, framed by `1px solid var(--border-color)` and `--shadow-panel`.
4. **Chrome & nested card (`--bg-tertiary` `#141225`)**: top bars, nested post cards, filter buttons, chart tooltips, framed by `1px solid var(--border-subtle)`.
5. **Elevated interactive / popover (`--bg-elevated` `#1b1831`)**: card hover states, floating tooltips, inline repo hover cards (`.hero-repo-card`), framed by `var(--border-hover)` on interaction.

Border tokens:

- `--border-subtle`: `rgba(var(--primary-rgb), 0.24)` for interior dividers, nested cards, input resting states, mobile nav rail shell.
- `--border-color`: `rgba(var(--primary-rgb), 0.46)` for outer panels, widgets, active controls.
- `--border-hover`: `rgba(var(--primary-rgb), 0.86)` for hovered cards, focused inputs, active CTA frames.

Always derive component colors from these tokens (and `var(--primary-rgb)`) so alternate themes (Christmas 2026 warm pine/gold, `/home` dried-blood horror, or a future light/seasonal skin) adapt automatically without leftover Midnight Violet patches.

## Typography

`Flint Pixel` is a bespoke pixel display font designed specifically for `fl1nt.dev` v2 to replace `Handjet`. It pairs with `JetBrains Mono` for all UI and prose.

| Role | Family | Computed size / weight / line-height | Notes |
|---|---|---|---|
| Root `html` | System default | `16px` | `rem` units resolve against 16px |
| Default `body` | `JetBrains Mono` | `14px` / `400` / `23.24px` (~1.66) | Smoothly antialiased (`-webkit-font-smoothing: antialiased`) |
| Hero title (`.hero-title`) | **`Flint Pixel`** | `36.8px` (`2.3rem`) / `700` / `39px` | Name switcher highlights handle with violet-to-rose gradient |
| Monumental counter (`#tbTotalTokens`) | **`Flint Pixel`** | `39.2px` (`2.45rem`) / `700` / `41.16px` | `font-variant-numeric: tabular-nums`, animated rolling digits |
| Promo / banner headline (`.tinderbox-banner h3`) | **`Flint Pixel`** | `24px` (`1.5rem`) / `700` | Tight display tracking |
| Blog / post card title (`.blog-post-card .post-title`) | **`Flint Pixel`** | `19.2px` (`1.2rem`) / `700` / `1.28` | Inline `>` prefix in `--primary` |
| Article hero title (`.page-title`) | **`Flint Pixel`** | `35.2px`–`40px` / `700` / `1.15` | Inside `.browser-window` |
| Section heading (`.section-title`) | `JetBrains Mono` | `12.5px` / `600` / `20.75px` | Uppercase, `0.09em` tracking, `--primary-bright`, `//` prefix |
| Widget heading (`.widget-title`) | `JetBrains Mono` | `11px` / `600` | Uppercase, `0.09em` tracking, `--primary-bright`, `//` prefix |
| Hero bio (`.hero-description`) | `JetBrains Mono` | `14px` / `400` / `21.84px` (`1.56`) | `--text-secondary`, inline expandable repo links |
| Article reading prose (`.page-content p`) | `JetBrains Mono` | `14.5px`–`15px` / `400` / `1.78` | Generous line measure and vertical rhythm |
| Header tagline (`.header-tagline`) | `JetBrains Mono` | `13px` / `400` | `--text-secondary`, hidden between 860px and 1023px |
| Header status label / value | `JetBrains Mono` | `10px` uppercase dim / `13px` `600` | Tabular numerals for clock, temp, mood |
| Nav links (`.nav-link`) | `JetBrains Mono` | `13px` (`12.5px` mobile) / `500`–`600` | Lowercase internal tabs, external links append `↗` |
| Filter tabs / compact buttons | `JetBrains Mono` | `11px` / `500`–`700` | Uppercase, tight `5px` radius |

Register `Flint Pixel` via `@font-face` using `assets/fonts/flint-pixel.woff2` (with `.ttf` fallback, `font-weight: 400 800; font-display: swap;`). Load `JetBrains Mono` weights `400`, `500`, `600`, `700` (plus italic `400`).

## Geometry, spacing, and focus

- **Page frame:** `--page-max: 1220px`, `--sidebar-width: 290px`, desktop two-column grid `minmax(0, 1fr) var(--sidebar-width)` with `24px` gap (`280px` sidebar under 1200px, single column at `<= 859px` with `12px` outer gutter).
- **Spacing scale:** `xs=4px`, `sm=8px`, `md=16px`, `lg=24px`, `xl=32px`, `xxl=48px`.
- **Border width:** `1px` everywhere (`--border-width: 1px`).
- **Radius scale:** `--radius-panel: 10px`, `--radius-card: 7px`, `--radius-control: 5px`.
- **Shadows:** `--shadow-panel: 0 10px 26px rgba(3, 2, 10, 0.48)` for outer shells; `--shadow-card: 0 2px 10px rgba(3, 2, 10, 0.28)` for nested cards.
- **Global focus ring:** `:focus-visible { outline: 2px solid var(--primary-bright); outline-offset: 2px; }`. Never remove focus indicators without a high-contrast replacement.
- **Selection:** `::selection { background: rgba(var(--primary-rgb), 0.3); color: var(--text-primary); }`.

## Pixel sky background layering

Keep pixel art crisp without degrading UI typography:

```css
html { background: var(--bg-canvas); }
html::before {
  content: "";
  position: fixed;
  inset: 0;
  z-index: -2;
  background: url("/images/blue-bg.gif") center bottom / cover no-repeat;
  image-rendering: pixelated;
  filter: saturate(0.82) hue-rotate(16deg) brightness(0.86);
  pointer-events: none;
}
html::after {
  content: "";
  position: fixed;
  inset: 0;
  z-index: -1;
  background: linear-gradient(180deg, rgba(7, 6, 17, 0.42) 0%, rgba(7, 6, 17, 0.56) 54%, rgba(7, 6, 17, 0.74) 100%);
  pointer-events: none;
}
```

Apply `image-rendering: pixelated` only to pixel graphics (`.main-logo`, `#avatar`, `.button-track img`, `#my-button`, `#enderman`, pixel sprites, and `html::before`). Never set `-webkit-font-smoothing: none` globally on v2 prose.
