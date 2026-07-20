---
name: WithBuddy v2 design system
description: Catppuccin CSS variables, utility classes, animation patterns, component conventions
type: project
---

# Themes

Catppuccin Mocha (dark default) / Latte (light) via `data-theme` on `<html>`.

Key CSS variables: `--bg`, `--bg2`, `--bg3`, `--surface`, `--surface2`, `--border`, `--border2`, `--text`, `--text2`, `--text3`, `--accent`, `--accent2`, `--accent3`, `--green`, `--yellow`, `--red`, `--card`, `--input-bg`, `--shadow`, `--shadow2`, `--glow`

# Utility classes (globals.css)

- `.animate-fade-in` — opacity+translateY(8px) → 0, 0.35s
- `.animate-slide-in-left` — translateX(-16px) → 0, 0.4s
- `.animate-slide-in-right` — translateX(16px) → 0, 0.4s
- `.bounce-dot` — 7px circle with bounce animation; nth-child(2/3) stagger delays
- `.card` — var(--card) bg, var(--border) border, 16px radius, shadow
- `.input-base` — var(--input-bg) bg, 1.5px border, 12px radius, focus glow
- `.btn-primary` — var(--accent) bg, white text, brightness/scale/shadow on hover
- `.buddy-img` — pixelated image rendering
- `.prose-message` — 0.875rem, 1.65 leading, pre-wrap, inline code styling

# Border radius conventions

- Cards / panels: 16–20px
- Buttons: 10–12px
- Chips / pills: 99px
- Chat bubbles: 4px on the corner adjacent to avatar, 16px elsewhere
- Sidebar sections: 10–12px

# Mascot (buddy.png)

Pixel art dog, blue goggles/cape. Always render with `.buddy-img` class.
For avatar use: width=36 height=50, objectFit cover, objectPosition top (crops to face).
For large display: width=100–140, height=100–140, objectFit cover objectPosition top.
