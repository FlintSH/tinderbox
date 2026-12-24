# Desktop and terminal rice baseline

> [!NOTE]
> The local Linux desktop rice snapshots below were captured and visually verified on **2026-09-20** (when the website was on v1 `#867cff` / `#000000` / `Terminus`). The website has since moved to **v2 Midnight Violet** (`#9b72ff` / `#070611` / `Flint Pixel` + `JetBrains Mono`). When updating or building **new** desktop/terminal themes in the v2 language, carry forward the desktop geometry and structural grammar below while substituting the v2 Midnight Violet palette from [tokens.css](../assets/tokens.css) unless exact historical rice reproduction is requested.

Sources are bundled under [source/rice](source/rice/hypr/hyprland.lua); runtime and screenshot evidence are indexed in [evidence](evidence.md).

## Compositor and wallpaper (2026-09-20 capture)

Hyprland uses `configProvider: lua` (`lua/settings.lua`, `lua/animations.lua`, `lua/brand.lua`), explicitly commenting that its palette tracks the website's `:root` tokens.

| Property | Captured v1 baseline | v2 Midnight Violet adaptation |
|---|---|---|
| Active / inactive border | `#867cff` / `#6b63cc`, solid | `#9b72ff` / `#794ce6`, solid |
| Border width | `1px` | `1px` (matches v2 web!) |
| Inner / outer gaps | `6px` / `12px` | `6px` / `12px` |
| Window rounding | `10px` | `10px` (matches v2 `--radius-panel`!) |
| Active / inactive opacity | `1.0` / `0.95` | `1.0` / `0.95` |
| Blur size / passes | `6` / `2` | `6` / `2` |
| Wallpaper | `blue-bg.gif` (static `blue-bg.png` for Hyprlock) | Same pixel sky family |

Hyprland animation parameters (Hyprland units, not milliseconds): windows/windowsIn/windowsMove `4` (`wind`/`winIn`, slide), windowsOut `2` (`smoothOut`, slide), fade `2` (`smoothOut`), workspaces `3` (`overshot`), border `1` (`liner`).

## Waybar

Active bar style (`[TOP] fl1nt Desktop` / `[Extra] Modern-Combined - Transparent.css`):
- Top exclusive bar, transparent outer shell (`6px` radius), centered dark island (`8px`–`10px` radius, `8px 10px` padding, violet outline).
- Left: crisp `280x60` `logo.png` wordmark (`min-width: 100px; min-height: 30px; contain`), media player, active window.
- Center: notification group, compact workspace pills (`.4` opacity inactive, `1.0` active), clock, idle inhibitor.
- Right: tray, recording pulse, update indicator (expands smoothly on hover), network, power profile, thermal/audio readouts.

## Kitty terminal and Starship prompt

Kitty (`kitty-themes/fl1nt.conf`) uses `Terminus (TTF)` Medium `15pt` (native `20px`) with explicit Nerd Font icon fallback ranges, `1x2px` tiled `terminal-scanlines.png` at `.55` tint, `.9` background opacity, `6px` padding, purple block cursor (`.75s` blink, `trail 1`), and slanted Powerline tabs.

**Starship grammar** (`source/rice/starship.toml`):
- Line 1: dim-violet `//` prefix, bold-violet directory, compact bracketed `[git]` / language readouts, right-aligned `%T` clock via fill.
- Line 2: `❯` cyan on success, red on failure (`❮` pink in vim command mode).
- Blank line before prompt enabled; command duration shown after `3s` in dim ink.

When porting Kitty/ANSI slots to v2 Midnight Violet:
- Background: `#0b0a17` (`--bg-primary`), foreground `#f4f3ff` (`--text-primary`)
- Blue 4/12: `#9b72ff` / `#c1a3ff`
- Magenta 5/13: `#f472b6` / `#f9a8d4`
- Cyan 6/14: `#38bdf8` / `#7dd3fc`
- Green 2/10: `#34d399` / `#6ee7b7`
- Yellow 3/11: `#fbbf24` / `#fde68a`
- Red 1/9: `#f87171` / `#fca5a5`

## Rofi, SwayNC, Hyprlock, Btop, and scope boundaries

- **Rofi (`KooL_style-4.rasi`)**: centered `35%` width, `10px` radius, `20px` padding, dim-violet search bar + vertical mode rail beside a 6-row results list with bright-violet selected row. Note: resolved config uses `Fira Code SemiBold 12` due to import order; v2 ports should prefer `JetBrains Mono`.
- **SwayNC**: already uses `JetBrains Mono Nerd Font` bold `1rem`, `1px` control-center border, `10px` radius.
- **Btop / Cava**: Btop uses semantic ramps (temp `success -> warning -> error`, CPU `primary-dim -> primary -> accent`, memory `primary-dim -> primary -> primary-bright`, upload/download rose/violet ramps).
- **Non-branded coexisting tools**: GTK (`Breeze`), Qt6ct (`Catppuccin-Mocha`), Neovim (`Catppuccin`), and Zed (`Ayu Dark`) coexist on the desktop and are NOT part of the `fl1nt.dev` brand specification.
