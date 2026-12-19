---
name: story-script
description: Write a 45-55 second narrated story script in the channel's JSON format, ready for the renderer. Use whenever a story script is needed.
---

# Story script
Output the JSON schema in `storyreel/scriptgen.py` (title, theme, beats with cards, caption, hashtags, yt_title, yt_description, sources).
- 115-150 spoken words, 5-8 beats, short sentences, spoken English.
- Beat 1 = hook (see story-hook). Escalate, turn at ~65%, end on an open loop then "Follow for part two."
- Real stories only; "reportedly"/"legend says" when uncertain; no invented facts about named living people; no graphic gore.
- Cards: title/stat/quote/none; use none on 1-2 beats.
- Save to `stories/<slug>.json`, test with `python -m storyreel make --story stories/<slug>.json --tts none --scale 0.5`.
