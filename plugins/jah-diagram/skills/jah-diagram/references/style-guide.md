# Style Guide (neutral default)

**The single source of truth for colors, typography, and tokens.** Every diagram draws from this file, never from hex values inlined elsewhere. Type references (`type-*.md`) and SKILL.md say `accent`, not `#C2410C`.

**This is the neutral default skin. There is no onboarding step and no first-run gate.** To use your own brand, change the hex values and font names in this file, then make the same change in the `:root` block of each `assets/template*.html`. Keep the roles (paper, ink, accent, link) the same so the rules below still make sense.

After a change, run `python3 scripts/lint-skin.py --all` so every shipped asset still matches this file.

---

## Tokens

### Semantic roles

Two skins ship: **light** (warm ivory paper, the default and the screenshot-ready one) and **dark** (near-black canvas, the jahvis.ai surface look). Pick one per diagram; never mix.

| Role | Purpose | Light | Dark |
|---|---|---|---|
| `paper` | Page background, default node fill | `#FAF9F6` (bone) | `#0E0F12` (near-black) |
| `paper-2` | Secondary fill, container bg when framed | `#F2F0EB` (ivory) | `#16181C` (panel) |
| `raised` | Lifted node fill, summary cards | `#FFFFFF` | `#1E2026` |
| `ink` | Primary text, primary stroke | `#1C1C1E` | `#F2F0EB` (ivory) |
| `muted` | Secondary text, default arrow stroke | `#55595F` | `#7A7F87` |
| `soft` | Sublabels, boundary labels, tertiary | `#7A7F87` | `rgba(122,127,135,0.85)` |
| `rule` | Hairline borders | `rgba(28,28,30,0.12)` | `rgba(96,165,250,0.08)` |
| `rule-solid` | Stronger borders, chart baselines | `#E4E4E0` | `#2A2D33` |
| `accent` | Focal, 1 to 2 elements max per diagram | `#C2410C` (accent orange) | `#F59E0B` (accent orange) |
| `accent-tint` | Fill for accent-bordered boxes | `rgba(194,65,12,0.10)` | `rgba(245,158,11,0.12)` |
| `link` | HTTP/API calls, external arrows, data movement | `#2563EB` (blue-deep) | `#60A5FA` (electric-blue) |
| `link-tint` | Fill for link-bordered boxes | `rgba(37,99,235,0.08)` | `rgba(96,165,250,0.10)` |
| `ok` | Pass / allowed / healthy, status types only | `#15803D` | `#4ADE80` |
| `warn` | Degraded / partial, status types only | `#A16207` | `#FBBF24` |
| `risk` | Fail / denied / at-risk, status types only | `#B91C1C` | `#F87171` |
| `on-fill` | Text sitting on an `accent` or `link` solid fill | `#FFFFFF` | `#0E0F12` |
| `dim` | Disabled, decommissioned, inactive | `#B4B8BF` | `#3F434B` |

> **Color roles in one line:** blue carries `link` and appears often; orange carries `accent` and appears rarely. `ink`, `paper`, and the greys do everything else.

**Focal rule:** `accent` goes on 1 to 2 elements. Everything else is `ink` / `muted` / `soft`. If you want to accent four things, you have not decided what is focal yet.

**Status rule:** `ok` / `warn` / `risk` are for diagram types that genuinely encode a verdict (DP security matrix, IT current-state, risk quadrants). They are not a general palette. Using them for decoration is the same failure as accenting everything.

### Inversion rule (light to dark)

Any `rgba(28,28,30,X)` in light becomes `rgba(242,240,235,X)` in dark. Same opacity, ink flipped. The accent and link both step one rung brighter on dark paper (`#C2410C` to `#F59E0B`, `#2563EB` to `#60A5FA`), so they keep their contrast.

### Series palette (multi-series chart types only)

For chart types that must distinguish several overlapping entities (radar, multi-series line, grouped bar). The 1-focal rule still holds: `accent` is reserved for the focal series, this palette covers the rest.

| Token | Light | Dark | Notes |
|---|---|---|---|
| `series-1` | `#2563EB` | `#60A5FA` | Non-focal series |
| `series-2` | `#C2410C` | `#F59E0B` | Non-focal series |
| `series-3` | `#16A34A` | `#16A34A` | Non-focal series |
| `series-4` | `#DC2626` | `#DC2626` | Non-focal series |
| `series-5` | `#7A7F87` | `#93C5FD` | Non-focal series |

Fills sit at `0.18` opacity light, `0.22` dark; strokes use the full color. **Do not backfill these into non-chart types.** Architecture, swimlane, process and the rest keep the muted-ink ramp.

### Terminal skin (opt-in alternate)

The CLI-window register for dev-tool posts and technical social cards (see [primitive-terminal.md](primitive-terminal.md)). It uses the dark skin tokens so the whole skill lints against one palette.

| Token | Hex | Purpose |
|---|---|---|
| `terminal-page` | `#0E0F12` | Page background behind the window |
| `terminal-paper` | `#16181C` | Window body, node fill |
| `terminal-bar` | `#1E2026` | Titlebar strip |
| `terminal-border` | `#2A2D33` | Window border, hairlines |
| `terminal-ink` | `#F2F0EB` | Primary text, primary stroke |
| `terminal-muted` | `#7A7F87` | Secondary text, sublabels, ring stroke |
| `terminal-soft` | `#3F434B` | Tertiary, inactive dots, spokes |
| `terminal-accent` | `#F59E0B` | The one accent: focal station, prompt sign, active dot |
| `terminal-accent-tint` | `rgba(245,158,11,0.12)` | Fill for accent-bordered boxes |

**1-accent rule still holds.** Anything that is not ink or muted/soft is `terminal-accent`. Never introduce a second hue.

### Contrast, measured

Checked against the values above, not assumed. Re-check if you change the palette.

| Pair | Ratio | Verdict |
|---|---|---|
| `ink` on `paper` (light) | 16.2:1 | AAA |
| `muted` on `paper` (light) | 6.7:1 | AA, all sizes |
| `link` on `paper` (light) | 4.9:1 | AA, all sizes |
| `accent` on `paper` (light) | 4.9:1 | AA, all sizes |
| `ink` on `paper` (dark) | 16.8:1 | AAA |
| `muted` on `paper` (dark) | 4.8:1 | AA, all sizes |
| `link` on `paper` (dark) | 7.5:1 | AAA |
| `accent` on `paper` (dark) | 8.9:1 | AAA |

The one consequence to remember: **in light mode `accent` is a stroke and fill color, not a text color.** Focal node names stay `ink`; the orange does the signalling through the border and tint. In dark mode orange text is fine.

---

## Typography

Four families. Instrument Serif gives the title its contrast against the Inter body text.

| Role | Family | Size | Weight | Usage |
|---|---|---|---|---|
| `title` | Instrument Serif | 1.75rem | 400 | Page H1 only |
| `node-name` | Inter | 12px | 600 | Human-readable labels |
| `sublabel` | JetBrains Mono | 9px | 400 | Port, protocol, URL, field type |
| `eyebrow` | JetBrains Mono | 7 to 8px | 500, tracked 0.15em, uppercase | Type tags, axis labels |
| `arrow-label` | JetBrains Mono | 8px | 400, tracked 0.06em | Arrow annotations |
| `callout` | Inter *italic* | 14px | 400 | Editorial asides |
| `flourish` | Caveat | 20px+ | 400 | Signature flourish only, max 4 words, never technical |

### Font stack

```html
<link href="https://fonts.googleapis.com/css2?family=Caveat&family=Instrument+Serif:ital@0;1&family=JetBrains+Mono:wght@400;500;600&family=Inter:wght@300..800&display=swap" rel="stylesheet">
```

```css
--font-display: 'Instrument Serif', system-ui, sans-serif;
--font-sans:    'Inter', system-ui, sans-serif;
--font-mono:    'JetBrains Mono', ui-monospace, monospace;
--font-script:  'Caveat', cursive;
```

**Load-bearing rules:**

- Mono is for *technical* content: ports, commands, URLs, field types. Names go in Inter.
- Instrument Serif is display only. It is a display face; it reads poorly below ~20px and must never carry body copy, node names, or sublabels.
- Caveat is decorative. A short flourish, never a label, never anything a reader has to parse.
- Use only the four families in this file. Add a new family here first if your brand needs one.

### Deterministic rendering

The Google Fonts link is correct for a shared, self-contained HTML diagram, and it is the one external request the lint permits. When a diagram is going into a deterministic render path (video frames, PNG export where the exact glyphs matter), swap the `<link>` for `@font-face` rules pointing at local font files you own and note the change in the file. Do not do both.

---

## Stroke, radius, spacing

| Token | Value | Use |
|---|---|---|
| `stroke-thin` | `0.8` | Tag-box outlines, leaf nodes |
| `stroke-default` | `1` | Most strokes |
| `stroke-strong` | `1.2` | Emphasis strokes |
| `radius-sm` | `4` | Small tags (4 keeps the grid) |
| `radius-md` | `8` | Node boxes  |
| `radius-lg` | `16` | Containers, zone rings  |
| `grid` | `4` | Every coord, size, and gap is divisible by 4 (hard rule) |

A pill radius (999px) is for UI chips and is **not** used in diagrams. Type tags stay rectangular at `rx=2`.

---

## Node type to treatment

Reference these by name in type specs.

| Type | Fill (light) | Fill (dark) | Stroke |
|---|---|---|---|
| `focal` (1 to 2 max) | `accent-tint` | `accent-tint` | `accent` |
| `backend` | `raised` `#FFFFFF` | `raised` `#1E2026` | `ink` |
| `store` | `ink @ 0.05` | `paper-2` | `muted` |
| `external` | `ink @ 0.03` | `paper-2` | `ink @ 0.30` |
| `input` | `muted @ 0.10` | `muted @ 0.10` | `soft` |
| `optional` | `ink @ 0.02` | `paper-2` | `ink @ 0.20` dashed `4,3` |
| `security` | `accent @ 0.05` | `accent @ 0.08` | `accent @ 0.50` dashed `4,4` |
| `service` | `link-tint` | `link-tint` | `link` |

---

## Constraints (do not break these)

- **The palette lives here.** If a diagram needs a color that is not here, the answer is a different diagram, not a new hex. To change the palette, edit this file and the templates together.
- **One accent.** Orange is focal. Blue is connective. Adding a third hue erases both signals.
- **No pure black, no pure-black-derived rgba.** `#000000` is not in the palette; `ink` is `#1C1C1E` light and `#F2F0EB` dark. The linter fails on pure black.
- **No shadows.** Borders and hairlines only. This survives from upstream unchanged and keeps surfaces flat.
- **Paper is warm, never pure white.** `#FAF9F6` is warm paper, `#F2F0EB` is ivory. `#FFFFFF` exists only as the `raised` node fill, for lift without a shadow.
- **Dot pattern is opt-in, not default.** When enabled it sits at ~10% `ink` on `paper`.
- **Container is clean by default.** The SVG sits directly on the page paper. The framed variant (`paper-2` bg, `rule` border, 8px radius, padding) is opt-in for card-heavy layouts.
- **Contrast floors:** `ink` and `muted` must hit AA on `paper`. `accent` and `link` pass AA (4.9:1) in light mode; if you change them, re-check before setting small text in them.

---

## Verifying a diagram against this file

```bash
python3 <skill-dir>/scripts/lint-skin.py <file.html>
```

The linter reads the three tables above (`### Semantic roles`, `### Series palette`, `### Terminal skin`) and fails any hex, rgba, or font family that is not derived from them, plus pure black, `<script>` tags, and external assets other than the Google Fonts link. **Zero findings is the bar**, and it is a mechanical check, not a taste check. The taste gate is SKILL.md section 9 and still has to be run by hand.
