---
name: fl1nt-design-v2
description: Apply the fl1nt.dev v2 design language (Midnight Violet surfaces, Flint Pixel display type, JetBrains Mono UI/reading type, 1px hairline craft, embedded tabs, compact telemetry widgets, and verified personal brand assets) to interfaces, websites, dashboards, graphics, documents, and themes. Use when the user asks for fl1nt.dev branding, fl1nt-design-v2, or consistency with Flint's visual language; do not apply merely because a project belongs to Flint.
---

# fl1nt.dev design language (v2)

Treat fl1nt.dev as the user's personal brand across media. This skill replaces the retired v1 `fl1nt-design` skill and records the redesigned v2 web language inspected on **2026-12-24**, paired with the desktop rice baseline inspected on **2026-09-20**. It provides verified tokens, custom fonts, original identity assets, component grammar, screenshots, and strict fidelity guardrails so any agent can build v2-caliber UI consistently.

## Workflow

1. Read [foundations](references/foundations.md) for the Midnight Violet palette, `Flint Pixel` + `JetBrains Mono` type hierarchy, surface elevation ladder, 1px hairline geometry, and crisp pixel-sky layering.
2. Read the application references needed for the deliverable: [web components](references/web-components.md), [motion and theming](references/motion.md), [voice, guardrails, and transfer](references/voice-and-transfer.md), [asset specifications](references/assets.md), or [desktop and terminal rice](references/rice.md).
3. Start from [exact CSS tokens](assets/tokens.css) or [JSON tokens](assets/tokens.json) rather than re-typing hex values or inventing new surfaces. Never hardcode surface hexes inside components when a semantic variable exists.
4. Build the deliverable for its real purpose and viewport. Carry over the verified tokens, typography, craft discipline, and component relationships; state new layout or interaction choices explicitly as adaptations rather than pretending they came from the website.
5. Inspect the rendered result at both desktop and mobile viewports. Verify `Flint Pixel` and `JetBrains Mono` actually loaded, pixel assets stayed crisp (`image-rendering: pixelated`), live numeric readouts never cause layout shift, contrast is clean, and interactive states (`:hover`, `:focus-visible`, active/selected) work properly.

## Shared v2 baseline

- **Midnight Violet canvas and elevation ladder:** `#070611` canvas (`--bg-canvas`), `#0b0a17` inset/input ground (`--bg-primary`), `rgba(12, 11, 23, 0.93)` panels (`--bg-secondary`), `#141225` chrome bars and nested cards (`--bg-tertiary`), `#1b1831` elevated hover/popover surfaces (`--bg-elevated`), and `#0c0b17` embedded active-tab fill (`--active-tab-bg`).
- **Primary violet:** `#9b72ff` (`--primary`), `#794ce6` (`--primary-dim`), `#c1a3ff` (`--primary-bright`), with `--primary-rgb: 155, 114, 255` for alpha borders, tints, and restrained focus/active accents.
- **Calibrated semantic accents (no raw 100% neon):** rose pink `#f472b6` (`--secondary`), ice cyan `#38bdf8` (`--accent`), emerald `#34d399` (`--success`), warm amber `#fbbf24` (`--warning`), coral red `#f87171` (`--error`). Assign each color by role instead of scattering accents evenly.
- **Soft violet-tinted ink:** `#f4f3ff` primary text, `#cbc8e6` secondary copy, `#a7a3c9` dim metadata and timestamps.
- **Typography:** custom **`Flint Pixel`** (`assets/fonts/flint-pixel.woff2` / `.ttf`) for display headings, hero titles, post titles, and monumental numeric counters; **`JetBrains Mono`** (400/500/600/700) for all body prose, UI controls, `//` section/widget headings, navigation, code, and tabular readouts. Keep smooth antialiasing on text and reserve `image-rendering: pixelated` strictly for pixel art.
- **Architectural 1px geometry:** 1px hairlines (`--border-subtle` at 24% primary, `--border-color` at 46%, `--border-hover` at 86%), tiered radii (`10px` panels, `7px` nested cards, `5px` controls), deep dark panel drop shadows (`--shadow-panel`), and disciplined local glow reserved for active/focused states.
- **Pixel sky without visual noise:** fixed `blue-bg.gif` pixel art on its own `html::before` layer harmonized through an indigo veil on `html::after`. No CRT strobe flicker, no muddy body text-shadows, and no scanlines obscuring photos or content cards.
- **Intentional desktop and mobile structure:** embedded folder-tab navigation with concave fillets on desktop (`--active-tab-bg`); half-scale logo, quiet status pill, and a contained matte segmented nav rail on mobile (`<= 859px`); compact purpose-built sidebar widgets; stepped pixel data visualizations with `tabular-nums` and reserved `ch` widths to eliminate layout shift.

## Hard guardrails and fidelity boundaries

- **Brand spelling and assets:** use **`fl1nt.dev`** (digit `1`) for the domain brand and **`FlintSH`** for the handle/wordmark. Reuse the real bundled assets (`logo.png`, `avatarv3-og.png`, animated `mybutton.gif`, v2 `favicon.ico`, `flint-pixel.woff2`); never redraw the logo or substitute generic icons.
- **No zero-padded numbering:** never use `01`, `02`, `03` in UI labels, lists, or step indicators.
- **No decorative clutter:** avoid eyebrow labels, generic taglines, redundant helper text, rainbow mesh gradients, glowing blob backdrops, decorative emoji/stock icons, and identical filler card grids. Improve layout and interaction first.
- **Honest third-party marks:** represent external provider or brand icons in their real colors on dark surfaces (for example, keep OpenAI/Codex monochrome white rather than tinting it green).
- **Theme-token discipline:** drive all component surfaces and borders from CSS custom properties so seasonal or alternate themes (such as Christmas or `/home`) inherit layout polish cleanly without color leaks.
- **Retired v1 profiles:** `/listening` (vinyl room) and `/hypersignal` are retired and not part of the active brand. Handjet is retired in favor of `Flint Pixel`; Terminus (TTF) stays in `assets/fonts/` only for desktop rice and terminal/SVG compatibility.
- **No em dashes** in user-facing prose by default.
- **Scope boundary:** applying `fl1nt-design-v2` never authorizes copying personal biographical data, live telemetry numbers, third-party product marks (such as `tinderbox`'s own icon), or unrelated website features into another product.

## Portable resources

- [Exact CSS tokens](assets/tokens.css) and [JSON tokens](assets/tokens.json): verbatim `:root` declarations from v2 `style-new.css`.
- [Assets](references/assets.md): `Flint Pixel` font files, v2 animated `mybutton.gif`, v2 `favicon.ico`, original wordmark/avatar/sky/cursors, dimensions, hashes, and licenses.
- [Evidence](references/evidence.md): v2 desktop and mobile screenshots, live Chromium computed styles, interaction captures, source snapshots, and rice provenance.

This folder is self-contained and portable across harnesses. Do not load the entire source snapshot archive unless exact selector reproduction is needed.
