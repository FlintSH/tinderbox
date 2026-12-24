# Original assets and font resources (v2)

Resolve all paths relative to this skill directory. Exact byte sizes, dimensions, frame counts, and SHA-256 hashes are recorded in [manifest.json](evidence/manifest.json). Always reuse these authentic files rather than generating substitute wordmarks, avatars, or icons.

## Identity graphics

| File | Dimensions & frames | Role & verified v2 notes |
|---|---|---|
| [logo.png](../assets/images/logo.png) | `280x60`, RGBA, 1 frame | Primary `FlintSH` slanted pixel wordmark (cyan/blue upper strokes into violet lower strokes, transparent ground). Preserve exact aspect ratio and crisp pixel edges. Displayed at `30px` height on mobile, full proportion on desktop. |
| [avatarv3-og.png](../assets/images/avatarv3-og.png) | `82x82`, RGB, 1 frame | Original pixel portrait used on Home and About. Keep crisp (`image-rendering: pixelated`); never upscale with blur or reinterpret into a new character. |
| [mybutton.gif](../assets/images/mybutton.gif) | `88x31`, 38 frames, `240ms` delay | **New v2 animated 88x31 personal-web button**: smoothly transitions between full-color `FlintSH` (matching the wordmark palette) and crisp lowercase `fl1nt.dev` on a Midnight Violet frame. Replaces the static 1-frame v1 button. |
| [favicon.ico](../assets/images/favicon.ico) | `48x48`, RGBA | **New v2 pixel favicon**: redesigned pixel icon matching the v2 Midnight Violet identity. |

## Backgrounds, texture, and contextual assets

| File | Dimensions & frames | Role |
|---|---|---|
| [blue-bg.gif](../assets/images/blue-bg.gif) | `640x400`, 40 frames, `60ms` delay | Primary pixel night-sky animation. On v2 web, placed on `html::before` (`center bottom / cover no-repeat`, `image-rendering: pixelated`, `filter: saturate(0.82) hue-rotate(16deg) brightness(0.86)`) beneath the quiet indigo `html::after` veil. |
| [blue-bg.png](../assets/images/blue-bg.png) | Static PNG | Static desktop wallpaper counterpart (used by Hyprlock and static graphics). |
| [blue-bg-2560.png](../assets/images/blue-bg-2560.png) | Static PNG (`2560px` wide) | High-resolution static pixel-sky asset for wide banners, decks, or wallpapers. |
| [terminal-scanlines.png](../assets/images/terminal-scanlines.png) | `1x2` tile | Kitty terminal scanline tile (`(13,11,22)` and `(0,0,0)` rows); for terminal rice only, not web cards. |
| [enderman.gif](../assets/images/enderman.gif) | `188x200`, 12 frames, `150ms` delay | Contextual `fl1nt.dev` game-character flourish (desktop sidebar bottom; hidden on mobile). Not a general brand mascot. |
| [cursors/Normal.png](../assets/images/cursors/Normal.png) (+ 16 role PNGs) | PNG cursor set | Original site remote-cursor set preserved unchanged in v2 (`Normal`, `Link_Select`, `Text_Select`, `Busy`, `Waiting_In_Background`, `Move`, `Precision_Select`, `Unavailable`, `Help_Select`, `Alternate_Select`, resize variants, `Handwriting`, `Location_Select`, `Person_Select`). |

**Boundary note:** `tinderbox-mark.svg` on the `fl1nt.dev` homepage belongs to the `tinderbox` product, not the `fl1nt.dev` personal brand, so it is intentionally omitted from this personal identity asset pack. Other sites' webring buttons and music album covers are likewise external content.

## Fonts

Bundled under `assets/fonts/`:

- **v2 Display (bespoke):**
  - `flint-pixel.woff2` (`3,520` bytes) and `flint-pixel.ttf` (`9,008` bytes): custom **`Flint Pixel`** display font created specifically for `fl1nt.dev` v2 headings, post titles, and big telemetry counters (replaces v1 `Handjet`). Register with `font-family: 'Flint Pixel'; font-weight: 400 800; font-display: swap;`.
- **v2 UI, prose, and code:**
  - **`JetBrains Mono`** (`400`, `500`, `600`, `700`, plus italic `400`): primary web body, UI, navigation, `//` headings, and code font (loaded via Google Fonts stylesheet in v2 web or installed locally). Fallback stack: `ui-monospace, SFMono-Regular, monospace`.
- **Desktop rice & legacy terminal compatibility:**
  - `terminusttf-4.49.3-webfont.woff2` / `.woff`, `TerminusTTF-*.ttf`, and [OFL-Terminus.txt](../assets/fonts/OFL-Terminus.txt) (SIL OFL 1.1). Retained for the desktop/Kitty rice baseline and SVG diagrams that depend on Terminus advance metrics; do not use Terminus as the primary v2 web body font.
  - `SpaceMono-*.ttf` and [OFL-SpaceMono.txt](../assets/fonts/OFL-SpaceMono.txt) (SIL OFL 1.1). Retained alongside desktop rice fallbacks.

Keep `OFL-*.txt` license files beside any copied third-party font files. Always verify in the rendered renderer/browser that `Flint Pixel` and `JetBrains Mono` actually loaded instead of silently falling back to system monospace.

## Token exports

- [tokens.css](../assets/tokens.css): verbatim v2 `:root` custom properties block from `src/css/style-new.css`.
- [tokens.json](../assets/tokens.json): machine-readable JSON mirror of the exact same `:root` properties.
