---
name: story-plan
description: Plan the week's 7 reels (one per evening, 7 PM IST) as a queue of real, checkable stories. Use for weekly planning or 'what should I post this week'.
---

# Weekly plan
- Mix: ~3 horror, 2 history, 2 untold. No two consecutive days in the same category.
- Every idea needs: a real source or a famous legend labelled as legend, a one-sentence twist, and a strong visual (place, date, object).
- Skip anything already in `data/posted.json`; lean on `data/trends.md` and `data/learnings.md`.
- Run `python -m storyreel plan` (writes `data/queue.json`). Show the user the 7 loglines and the schedule: daily at 19:00 IST.
