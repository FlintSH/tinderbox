# Voice, craft guardrails, and transfer to other media (v2)

Sources: [v2 templates](source/web/index.ejs), [about](source/web/about.ejs), [blog](source/web/blog.ejs), [guestbook](source/web/guestbook.ejs), [journal](source/web/journal.ejs), and direct design direction established across the v2 redesign.

## Hard craft guardrails (non-negotiable)

Apply these rules whenever producing `fl1nt-design-v2` interfaces, dashboards, docs, or graphics:

1. **No zero-padded numbering (`01`, `02`, `03`)**: never use zero-padded numbers in UI labels, lists, blog cards, or step indicators. Use plain numbers or plain titles.
2. **No eyebrow labels or redundant filler**: avoid stacked decorative eyebrows, generic marketing taglines, helper text that restates the obvious, or slogan headings. Put the actual content or control first.
3. **No generic dark-mode AI tells**: avoid rainbow mesh gradients, glowing ambient blob backdrops, identical uniform card grids, decorative stock icons or emoji, and untouched component-kit defaults.
4. **Widgets should feel like real instruments**: sidebar and dashboard panels should be compact, dense with real signal, and purpose-built (git timeline, stepped pixel chart, compact equalizer + rate, clean toggles), never loose boxes of padded text.
5. **No layout shift on live metrics**: always apply `font-variant-numeric: tabular-nums` and reserve explicit `ch` widths on animated numbers and rates.
6. **Honest third-party marks**: never miscolor external provider icons to fit a theme (keep monochrome white marks white on dark surfaces, terracotta terracotta, etc.). Avoid noisy hover boxes around icon strips.
7. **Compact, purposeful mobile layouts**: rearrange the mobile header and nav specifically for phones (half-scale mark, single quiet status pill, contained matte segmented nav rail), never squeezing desktop metadata grids onto 390px screens or leaving stray decorative sprites dangling underneath every page.
8. **Token-driven surfaces**: wire colors, borders, and active-tab fills through `:root` variables so alternate themes inherit layout polish automatically.
9. **No em dashes** in user-facing prose by default.

## Observable voice and text grammar

Flint's writing is direct, conversational first-person, technically grounded, and completely free of hype or corporate marketing fluff.

| Pattern | Grounded example | Good reuse |
|---|---|---|
| Section / widget marker | `// AI-DEV · TOKEN BURN`, `// RECENT POSTS`, `// LATEST COMMITS` | Compact `11px`–`12.5px` uppercase mono section headers in `--primary-bright` |
| File / shell framing | `about_flint.sh`, `whoami --verbose`, `~/web/blog_schedule.js`, `~/journal.log` | Genuine terminal/editor/log metaphors when the UI actually represents code, logs, or telemetry |
| Bracketed micro-labels | `[ username ]`, `[ irl ]` | Compact state toggles or switcher cues |
| Direct human intro | `Hey, I'm FlintSH` + concise single-paragraph bio with inline hoverable repo links | Personal/founder pages where links carry rich detail on hover instead of cluttering the sentence |
| High-level interactive walkthroughs | Showing a real concrete example ("correction -> saved -> recalled -> never repeated") instead of insider CLI jargon | Product banners or onboarding diagrams that must make sense to an outsider at a glance |

### Casing discipline

- **Navigation tabs**: lowercase (`home`, `about`, `blog`, `guestbook`, `journal`, `discord ↗`).
- **Section titles, widget titles, range filters, compact metadata labels**: uppercase `JetBrains Mono` (`// LATEST COMMITS`, `7 DAYS`, `LOCAL TIME`).
- **Headings and body copy**: natural mixed case (`Flint Pixel` for display titles, `JetBrains Mono` for prose).

Do not fabricate biographical claims, live metrics, or personal endorsements when applying the brand to another product.

## Transferring v2 beyond the website

Keep the boundary explicit: **verified v2 tokens, fonts, and assets + adapted composition for the target medium**.

| Deliverable | Starting primitives from v2 | New decisions to adapt deliberately |
|---|---|---|
| Web app / developer dashboard | Full Midnight Violet surface ladder (`--bg-canvas` to `--bg-elevated`), 1px hairlines, `Flint Pixel` headers/counters, `JetBrains Mono` UI/prose, stepped pixel charts, zero-shift `tabular-nums`, embedded tabs (desktop) + segmented rail (mobile) | App IA, routing, data models, domain-specific actions |
| CLI / TUI | `//` section headers, compact tabular readouts, Midnight Violet / semantic ANSI roles (violet primary, rose secondary, ice cyan accent, emerald success, amber warning, coral error) | Command flags, keybindings, terminal width handling |
| Docs / technical writeup / deck | `Flint Pixel` cover/slide display titles, `JetBrains Mono` clean reading body, `--bg-secondary` cards with `1px` `--border-color`, original `logo.png` where personal branding belongs | Slide proportions, print contrast or light-theme adaptation if printed |
| Social banner / OG / graphics | Midnight Violet `#070611`–`#141225` surfaces, veiled `blue-bg.gif` pixel sky, `Flint Pixel` headline, original `logo.png` / `avatarv3-og.png` kept crisp (`pixelated`) | Platform aspect ratio, headline copy |
| Desktop / Linux theme | Adapt from the verified v2 Midnight Violet `:root` tokens (`#070611` canvas, `#0b0a17` inset, `#141225` chrome, `#9b72ff` primary, `#f4f3ff` ink) and `JetBrains Mono` / `Flint Pixel`; state it as a v2 adaptation | Compositor, bar, terminal, and toolkit rules |

## Pre-handoff quality checklist

- Did `Flint Pixel` and `JetBrains Mono` actually load and render in the inspected output?
- Are all surfaces built from the Midnight Violet elevation ladder via tokens (no flat `#000000` boxes, no hardcoded surface hex leaks)?
- Are borders crisp 1px hairlines (`--border-subtle` / `--border-color`) with restrained, purposeful glow only on active/focused controls?
- Are pixel assets (`logo.png`, `avatarv3-og.png`, `mybutton.gif`, `blue-bg.gif`) crisp (`image-rendering: pixelated`) while text stays smoothly antialiased?
- Are there zero `01`/`02`/`03` labels, zero redundant eyebrows/taglines, zero layout shifts on animated numbers, and zero horizontal overflow on desktop and mobile?
- Are contrast (`>= 4.5:1` body, `>= 3:1` UI) and `:focus-visible` states verified on real dark surfaces?
