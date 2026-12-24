# Evidence, coverage, and verification (v2)

Primary v2 web investigation date: **2026-12-24** (verified on branch `feat/flint-reimagined`, PR #107).
Desktop rice baseline date: **2026-09-20** (carried forward from the retired v1 capture).

## How v2 facts were established

1. Built the v2 CSS and JS bundles (`bun build.js`) and verified the full repository test suite (`548 pass, 0 fail` across 52 files).
2. Booted the real application server in core theme mode (`?xmas=off`) with disposable seeded data and live multi-agent Token Burn telemetry.
3. Loaded every core public route in headless Chromium at both **Desktop (`1440x1100`)** and **Mobile (`390x844`)**, waited for `document.fonts.ready` (confirming `Flint Pixel` and `JetBrains Mono` weights `400/500/600/700` loaded), checked `0px` horizontal overflow and `0` console/page errors, recorded computed styles (`evidence/computed.json`) and hover interactions (`evidence/interactions.json`), and **visually inspected every captured screenshot**.
4. Verified seasonal Christmas 2026 alignment, `/home` analog horror surface compatibility, and live `/cave` fourth-wall Enderman fight compatibility in headless Chromium to confirm the v2 token architecture cleanly supports alternate theme layers.
5. Measured all bundled assets (`Flint Pixel`, v2 animated `mybutton.gif`, v2 `favicon.ico`, `logo.png`, `avatarv3-og.png`, `blue-bg.gif`, cursors) and recorded exact byte lengths, dimensions, frame counts, and SHA-256 hashes in [manifest.json](evidence/manifest.json).

## Verification artifacts

| Artifact | What it establishes |
|---|---|
| [computed.json](evidence/computed.json) | Live Chromium computed typography, colors, borders, radii, shadows, loaded fonts, and `0px` overflow across desktop and mobile v2 routes |
| [interactions.json](evidence/interactions.json) | Measured hover states on inactive nav links and `.banner-cta` |
| [manifest.json](evidence/manifest.json) | Exact file sizes, dimensions, frame counts, frame delays, and SHA-256 hashes for all 40 bundled asset files |
| [hypr-runtime.json](evidence/hypr-runtime.json), [rofi-resolved.rasi](evidence/rofi-resolved.rasi), [rofi-fonts.txt](evidence/rofi-fonts.txt) | Carried-forward 2026-09-20 desktop rice runtime evidence |

## Visually reviewed screenshots

| Screenshot | Viewport | Scope |
|---|---|---|
| [home.png](screenshots/home.png) | `1440x1100` | Masthead, embedded folder-tab nav, profile card with inline repo links, tinderbox banner, Token Burn pixel chart, compact sidebar widgets |
| [home-telemetry.png](screenshots/home-telemetry.png) | `1440x1100` | Rolling Token Burn odometer, provider ribbon + live rates, IRC chat, Click Counter, toggle Settings |
| [home-mobile.png](screenshots/home-mobile.png) | `390x844` | Compact mobile masthead (`30px` logo + presence pill), matte segmented nav rail, stacked profile/tinderbox/Token Burn (`0px` overflow) |
| [about.png](screenshots/about.png) | `1440x1100` | `about_flint.sh` terminal card, narrative prose cards |
| [about-mobile.png](screenshots/about-mobile.png) | `390x844` | Clean mobile terminal header, avatar/info stack, narrative prose (`0px` overflow) |
| [blog.png](screenshots/blog.png) | `1440x1100` | `~/web/blog_schedule.js` editor hero and v2 `Flint Pixel` post cards |
| [post.png](screenshots/post.png) | `1440x1100` | Browser-window article frame, `Flint Pixel` title, `JetBrains Mono` reading rhythm |
| [guestbook.png](screenshots/guestbook.png) | `1440x1100` | Compose form, `--bg-primary` inputs, solid `--primary` submit button, clean hairline entry list |
| [journal.png](screenshots/journal.png) | `1440x1100` | `~/journal.log` hero, Midnight Violet heatmap intensity ramp, feed entries |
| [kitty.png](screenshots/kitty.png), [rofi.png](screenshots/rofi.png) | Desktop | 2026-09-20 desktop terminal and launcher captures |

## Source snapshots

Bundled under `references/source/web/` (v2): `style-new.css`, `mobile.css`, `crt.css`, `index.ejs`, `about.ejs`, `blog.ejs`, `post.ejs`, `guestbook.ejs`, `journal.ejs`, and `partials/{header,nav,sidebar,footer,metadata}.ejs`.
Bundled under `references/source/rice/` (2026-09-20 baseline): Hyprland, Waybar, Kitty, Starship, Rofi, SwayNC, Btop, Cava, Quickshell, and toolkit configs.

## Coverage limits

- **No light-mode palette or CMYK print spec** exists in v2; adapt deliberately and disclose it when a deliverable requires light mode or print.
- **Desktop rice configs** were last captured on 2026-09-20 under v1 tokens; use [rice.md](rice.md)'s v2 color mapping table when styling new desktop or terminal components in v2 Midnight Violet.
- **Retired v1 routes** (`/listening`, `/hypersignal`) are intentionally omitted.
