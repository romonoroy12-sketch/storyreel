---
name: story-publish
description: Publish the rendered reel to Instagram and YouTube Shorts at 7 PM IST. Use only when the user has asked to publish.
---

# Publish
Needs `IG_USER_ID`, `IG_ACCESS_TOKEN` (Business/Creator account) and optionally the YouTube OAuth trio. See README for setup.
Run `python -m storyreel daily --dry-run` first and show the video. Publishing is public and not undoable by Claude: get an explicit go-ahead for each new account or first run. The scheduled GitHub job runs `python -m storyreel daily` and waits until 19:00 Asia/Kolkata.
