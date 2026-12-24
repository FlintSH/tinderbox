# Motion, theming, and retired surfaces (v2)

Sources: [v2 core CSS](source/web/style-new.css), [v2 mobile CSS](source/web/mobile.css), [CRT CSS](source/web/crt.css), [interaction captures](evidence/interactions.json), and desktop animation baseline.

## v2 motion philosophy

v2 replaces v1's constant visual jitter (CRT strobe flicker, blanket scanlines over images, loud hover jumps) with **quiet, purposeful micro-motion** that communicates live state without competing with reading:

| Pattern | Exact declaration / behavior |
|---|---|
| Standard transition token (`--transition`) | `all 0.22s cubic-bezier(0.22, 1, 0.36, 1)` (crisp ease-out settle, no rubbery bounce) |
| Fast control transition (`--transition-fast`) | `all 0.14s ease` |
| Card hover (`.blog-post-card:hover`) | `translateY(-2px)`, `--bg-elevated`, `--border-hover`, `--shadow-panel` |
| Sidebar post row arrow | `14px` geometric arrow nudges `2px` right on hover |
| Name switcher (`.name` / `.label`) | Smooth vertical fade crossfade every 3s between handle (`FlintSH`) and given name (`Zach`) |
| Rolling numeric odometer (`#tbTotalTokens`) | Vertical digit-reel rolls (`tabular-nums`) for fast-changing live counts so digits remain readable instead of flickering |
| Live equalizer bars (`.tb-live-eq`, `.music-eq`) | 3–4 tiny vertical bars pulsing cleanly only while actively streaming/playing; paused automatically on freeze/reduced-motion |
| Hover repo cards (`.hero-repo-card`) | Short vertical lift + opacity fade on link hover/focus; no layout shift |
| Interactive banner flow (`.tinderbox-banner`) | Hover/focus crossfades copy into a 4-step workflow diagram with animated wire pips and segmented progress bar |
| Webring marquee (`.button-track`) | Seamless continuous scroll over duplicated track items, masked cleanly at left/right edges; pauses on hover and degrades to horizontal scroll under `prefers-reduced-motion: reduce` |
| Toggle switches (`.setting-item input`) | `0.16s cubic-bezier(0.22, 1, 0.36, 1)` `12px` thumb slide |

## Reduced motion and zero-shift discipline

- **Honor `prefers-reduced-motion: reduce` everywhere**: disable continuous marquee scroll (exposing manual horizontal scroll so links stay reachable!), stop equalizer animations, skip rolling digit reel animation in favor of direct text swaps, and suppress non-essential transforms.
- **Zero layout shift during live updates**: whenever a live counter, speed readout, or status indicator updates, lock its numeric typography to `font-variant-numeric: tabular-nums` and reserve stable horizontal space (`min-width` in `ch` units) so neighboring elements never jitter left or right.

## Theme-layer compatibility (seasonal & alternate surfaces)

`fl1nt.dev` v2 is engineered so alternate themes layer cleanly on top of the core layout purely by overriding CSS tokens:

- **Seasonal themes (for example, Christmas 2026)**: override `--primary`, `--primary-rgb`, `--bg-canvas`, `--bg-secondary`, `--bg-tertiary`, `--active-tab-bg`, and add seasonal header spacing (`.site-masthead:has(.xmas-countdown) .main-nav`) while keeping the exact same v2 card hierarchy, embedded desktop folder tabs, mobile segmented nav rail, and zero-shift telemetry layout.
- **Analog horror surface (`/home`)**: overrides the same `:root` tokens to dried-blood crimson (`--primary: #8c1419`, `--bg-canvas: #020101`, `--active-tab-bg: #290709`), desaturates telemetry ribbons to match the palette, and cleanly restores the exact v2 Midnight Violet tokens during False Calm.
- **Cave Story fourth-wall takeover (`/cave`)**: uses the v2 Midnight Violet window accent (`#9b72ff` border, `#c1a3ff` `/dev/null` title) while dynamically lifting real v2 homepage panels (including `.promo-banner` and `.tb-footer-repos code`).

Because of this architecture, **never hardcode `#0c0b17`, `#141225`, or `#9b72ff` directly inside component rules** when `--bg-secondary`, `--bg-tertiary`, `--active-tab-bg`, or `rgba(var(--primary-rgb), ...)` can drive it.

## Retired v1 behaviors and routes

Do not re-introduce these retired v1 elements when building v2 artifacts:

- **Retired CRT noise**: continuous body `flicker` strobe animation, blurry body text-shadows, and animated scanlines covering avatars or photos.
- **Retired `/listening` room**: the vinyl record crate page and vinyl-disc overlay on Now Playing were explicitly retired; Now Playing now uses clean square cover art + a direct `last.fm ↗` link.
- **Retired `/hypersignal`**: removed entirely from the site; do not treat its neon wireframe/Press Start 2P palette as a current brand profile.
- **Retained separate experience**: `/origins` remains an independently styled green/cyan narrative experience when explicitly requested, never the default brand.
