---
name: story-visuals
description: Choose card types, theme and on-screen text for each beat so the 3D-style scene stays varied. Use when styling or restyling a reel.
---

# Visuals
Themes: horror (red/black), history (amber/sepia), untold (teal/indigo). Camera cycles push-in, pull-out, pan automatically.
Per beat pick a card: `title` (place/date), `stat` (one number), `quote` (<=80 chars, attributed), or `none`. Never more than 2 `none` in a row.
To change the look edit `THEMES` and `build_background()` in `storyreel/render.py`; the narrator "Wisp" is `draw_wisp()`. Preview cheaply with `--scale 0.5 --tts none`.
