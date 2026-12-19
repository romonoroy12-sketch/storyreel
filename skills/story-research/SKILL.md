---
name: story-research
description: Find what is trending in horror, history and untold-story Reels right now using Apify public data, with a cost estimate first. Use when asked what to post, what is trending, or for topic research.
---

# Story research
1. Decide hashtags (default: horrorstories, scarystories, truecrime, darkhistory, historyfacts, untoldstories, creepystories, unsolvedmysteries).
2. Tell the user the estimate before running: tags x reels per tag x $0.0026 (apify/instagram-hashtag-scraper, free tier). Ask before anything above $1.
3. Run `python -m storyreel research --per-tag 20`. Public data only; never profile private individuals.
4. Read `data/trends.md`: five topics, repeating hook patterns, caption/hashtag patterns, what to avoid.
5. Output: a short ranked list of angles with one-line reasons. Do not copy another creator's script; use their topic only as a signal.
