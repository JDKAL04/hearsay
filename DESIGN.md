---
name: Hearsay
description: Steam games suggested by how your friends play, with the friend network behind them.
colors:
  paper: "oklch(0.16 0.012 250)"
  paper-2: "oklch(0.21 0.014 250)"
  ink: "oklch(0.97 0.005 150)"
  ink-2: "oklch(0.8 0.01 150)"
  rule: "oklch(0.34 0.012 250)"
  munich-green: "oklch(0.8 0.2 148)"
  band-ink: "oklch(0.17 0.03 150)"
  accent: "oklch(0.86 0.2 145)"
  on-accent: "oklch(0.17 0.03 150)"
  error: "oklch(0.78 0.16 28)"
  error-bg: "oklch(0.27 0.06 28)"
  group-blue: "oklch(0.76 0.16 245)"
  group-teal: "oklch(0.83 0.15 185)"
  group-orange: "oklch(0.8 0.17 55)"
  group-yellow: "oklch(0.9 0.17 100)"
  group-pink: "oklch(0.76 0.18 330)"
  group-other: "oklch(0.62 0.01 250)"
typography:
  display:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "40px"
    fontWeight: 720
    lineHeight: 1.1
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "33px"
    fontWeight: 720
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.2
  item:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 620
    lineHeight: 1.2
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
  detail:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1.5
  rank:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "23px"
    fontWeight: 700
    lineHeight: 1.1
    fontFeature: "tnum"
rounded:
  control: "2px"
spacing:
  s1: "4px"
  s2: "8px"
  s3: "16px"
  s4: "24px"
  s5: "32px"
  s6: "48px"
  s7: "64px"
components:
  header-band:
    backgroundColor: "{colors.munich-green}"
    textColor: "{colors.band-ink}"
    height: "56px"
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.control}"
    height: "48px"
    padding: "0 24px"
  button-primary-disabled:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink-2}"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "48px"
    padding: "0 16px"
  error-message:
    backgroundColor: "{colors.error-bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "16px"
  score-bar:
    backgroundColor: "{colors.paper-2}"
    height: "6px"
    width: "360px"
---

# Design System: Hearsay

## Overview

**Creative North Star: "The information sheet"**

Swiss International Style information design applied to word of mouth: a blue-black sheet, near-white grotesque ink, one committed bright green field across the top, and a small fixed set of flat colours that mean one thing each (a friend group). Everything sits on an 8 px grid, divided by hairline rules, with figures in tabular numerals. It is an Operate surface: the task comes first, the world shows in type, palette, density and one signature move.

The signature move: friend-group colour squares. Each friend group found in the network gets one flat colour; the same square marks that friend's line under every suggestion and fills their node in the network drawing, so a reader can see which group a suggestion came from.

Dark only, for every visitor (owner's decision, 2026-12-23): blue-black paper, near-white ink, a vivid green band with near-black type on it, and bright, high-contrast group colours.

**Key Characteristics:**
- Dark paper ground, light ink type, one bright green band; no shadows, no rounded cards.
- One family (Archivo, self-hosted, variable) carries every role.
- Ranked rows with fixed columns; rules, not boxes, separate content.
- Group colours carry data only; the accent carries live state only.

## Colors

- **Paper / paper-2:** the page and the quiet second layer (network panel, skeletons, bar tracks, disabled button).
- **Ink / ink-2:** primary text and secondary text (counts, help, definitions). ink-2 stays at 4.5:1 or better on paper.
- **Munich green (band):** the header band only, the one committed colour field.
- **Accent:** links, the primary button, focus rings, text selection, radio fill, open/close summaries. Nothing decorative.
- **Group colours (blue, teal, orange, yellow, pink, other):** friend groups, largest first; groups past the fifth and single-friend groups use "other". Used for swatches and network nodes, never for text or chrome.
- **Error / error-bg:** the error message box (full border plus tint).

## Typography

Archivo, one variable family, self-hosted under `web/src/fonts` (OFL licence beside it); no font CDN. Fixed px scale near 1.2 (12, 14, 15, 16, 17, 19, 23, 33, 40). Display 40 px (32 px under 600 px wide) is the landing headline only. Headline 33 px (28 px under 600 px wide), weight 720, tracking -0.02em, balanced wrapping. Numbers that are compared (ranks, legend counts, table) use tabular figures.

## Layout

- Container max 1200 px, side padding 24 px (16 px under 600 px).
- Intro block max 720 px; prose max 65ch.
- Results: suggestions and network side by side at 7:5 above 960 px, stacked below.
- Suggestion row: a 40 px rank column and the body; 24 px vertical padding; hairline rule between rows, a 1.5 px ink rule on top of the list.
- More space above a section than below its heading; spacing steps 4, 8, 16, 24, 32, 48, 64.

## Elevation & Depth

Flat. Depth comes from the paper / paper-2 tonal step and from rules. No shadows anywhere.

## Shapes

Square corners; controls take a 2 px radius. Swatches are 10 px squares. Network nodes are circles whose area follows the chosen centrality measure on a fixed ramp (radius 4 to 14 px); friends with private game details are drawn hollow.

## Components

- **Header band:** page tabs top right, then the name as a large wordmark (clamp 56–112 px on inner pages, 76–200 px on the landing, weight 820, tracking -0.04em). On the landing a small made-up friend network sits to the right of the name. The current tab carries a 3 px underline in band ink that grows from the left.
- **Lookup form:** label, input and button on one row (stacked under 480 px), help line below. Button text changes to "Looking…" and the button disables while a lookup runs.
- **Pending:** a status sentence plus skeleton bars in paper-2 that breathe in opacity.
- **Error:** a sentence in a tinted box with a full error-coloured border; it takes focus and is announced as an alert.
- **Suggestion:** rank, game name linked to its Steam store page, a score bar relative to the top suggestion (ink on paper-2), then up to three friend lines with group swatches and a native `<details>` for the rest.
- **Network:** "Size friends by" radios, the SVG drawing (labels on the five most central friends without overlaps, friends who know no one else in a row at the bottom), a legend, a definition list explaining each measure in one sentence, and a `<details>` table of the same data for keyboard and screen-reader use.
- **Landing:** display headline, a 19 px lede, the primary action as a link styled like the primary button plus a plain link to the demo; then "How a suggestion is made" as three ranked rows (stacked under 760 px) and "Tested before it went live" as three stat figures (33 px tabular numbers above a 15 px ink-2 label), all read from `results/`.
- **Write-up (`#how`):** a numbered contents list in two columns, sections 880 px max with prose at 65ch, a facts list (label left, tabular figure right, hairline rows), and tables with a left-aligned caption. Section links are `#how-…`.
- **Dot-and-interval chart:** one row per method (label, track, value), a 2 px ink line across the 95% interval and a 14 px dot at the mean ringed in paper, hairline gridlines and small ink-2 tick labels. One hue: ink; the live method alone takes the accent and a small outlined "live" tag, so it is never colour alone. Built from HTML, not SVG, so text stays at its real size on a phone. It zooms along the score axis only, with ticks recomputed for the visible range. Each chart has a table with the same numbers beside it.
- **Zoom frame:** every chart and the network sit in one shared frame (`web/src/Zoom.tsx`): zoom in, zoom out, reset, zoom level and full screen above the chart; drag to pan, pinch or Ctrl+scroll to zoom (plain scroll in full screen), double-click to zoom in, keys + − 0, arrows and F. Full screen uses the Fullscreen API with a fixed-overlay fallback; Esc closes both.
- **Network interaction:** hovering a friend lights their links in the accent and fades everyone else; clicking pins a small card with their knows / closeness / betweenness. Zoomed past 2.2× every name shows, with label size held constant on screen.
- **Motion** (owner asked for animation everywhere, scroll included, 2026-12-23). Easing `cubic-bezier(0.16, 1, 0.3, 1)` throughout. Focal moment: the wordmark letters rise in on load (blur to sharp, 55 ms apart), then the landing network assembles and a ripple of word-of-mouth travels out from "you" along friendships, each friend lighting as it is reached; the loop pauses off screen and in hidden tabs. Sections reveal on scroll (fade, rise, unblur), landing stats count up, steps stagger, chart intervals extend and dots drop in, suggestions arrive as a ranked list with score bars growing, the network settles from its starting spokes into its layout and node sizes ease when the measure changes, tab changes run a view transition with the masthead morphing. Content is visible by default; hidden start states apply only under `html.js`. With `prefers-reduced-motion: reduce`, nothing travels: fades only, the network draws in place, no ripple.

## Do's and Don'ts

- Do keep every colour doing one job: green band, accent for state, group colours for groups.
- Do label made-up data as made up.
- Do explain each network measure in one plain sentence beside the drawing.
- Don't add shadows, gradients, glass, rounded cards or game-art tiles.
- Don't hide content behind motion: every reveal starts from a visible default when scripts fail, and every animation has a reduced-motion path.
- Don't hand-copy result numbers; import them from `results/`.
- Don't load fonts or scripts from third parties, and don't store a looked-up profile anywhere.
