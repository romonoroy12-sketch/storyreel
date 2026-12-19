"""Trend research through Apify (public data only, with a cost guard).

Actor: apify/instagram-hashtag-scraper, PAY_PER_EVENT at $0.0026 per result on the free tier
(checked in Dec 2026). The guard refuses runs above STORY_MAX_APIFY_USD (default 1.00).
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import llm

DATA = Path(__file__).resolve().parent.parent / "data"
ACTOR = "apify~instagram-hashtag-scraper"
PRICE_PER_RESULT = 0.0026
DEFAULT_TAGS = ["horrorstories", "scarystories", "truecrime", "darkhistory", "historyfacts", "untoldstories", "creepystories", "unsolvedmysteries"]


def estimate(tags, per_tag):
    return round(len(tags) * per_tag * PRICE_PER_RESULT, 3)


def run(tags=None, per_tag=20, days=14, confirm=False):
    tags = tags or DEFAULT_TAGS
    cost = estimate(tags, per_tag)
    cap = float(os.environ.get("STORY_MAX_APIFY_USD", "1.0"))
    print(f"Apify estimate: {len(tags)} tags x {per_tag} reels = {len(tags) * per_tag} results ~ ${cost}")
    if cost > cap and not confirm:
        raise SystemExit(f"Estimate ${cost} is above the ${cap} cap. Re-run with --yes to approve.")
    token = os.environ["APIFY_TOKEN"]
    r = requests.post(
        f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items",
        params={"token": token},
        json={"hashtags": tags, "resultsType": "reels", "resultsLimit": per_tag},
        timeout=600,
    )
    r.raise_for_status()
    items = r.json()
    since = datetime.now(timezone.utc) - timedelta(days=days)
    keep = []
    for it in items:
        ts = it.get("timestamp")
        try:
            when = datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
        except Exception:
            when = None
        if when and when < since:
            continue
        keep.append(dict(
            url=it.get("url"), caption=(it.get("caption") or "")[:600], likes=it.get("likesCount") or 0,
            comments=it.get("commentsCount") or 0, plays=it.get("videoPlayCount") or it.get("videoViewCount") or 0,
            owner=it.get("ownerUsername"), when=ts, hashtags=it.get("hashtags", [])[:15]))
    keep.sort(key=lambda x: (x["plays"], x["likes"] + 3 * x["comments"]), reverse=True)
    DATA.mkdir(exist_ok=True)
    (DATA / "research.json").write_text(json.dumps(keep[:150], indent=1))
    print(f"kept {len(keep)} reels from the last {days} days")
    return keep


def summarize(top=40):
    """Ask Claude what the top reels have in common; saved to data/trends.md and used when planning."""
    items = json.loads((DATA / "research.json").read_text())[:top]
    brief = "\n".join(f"- plays={i['plays']} likes={i['likes']} :: {i['caption'][:220]!r}" for i in items)
    md = llm.complete(
        "You analyse Instagram Reels for a faceless horror / history / untold-stories channel. Be concrete and brief.",
        f"Top reels from the last 14 days:\n{brief}\n\nWrite markdown with: 1) five story topics/angles trending now, 2) hook patterns that repeat, "
        "3) caption and hashtag patterns, 4) what to avoid. Public facts only; do not name private individuals.",
        max_tokens=1500)
    (DATA / "trends.md").write_text(md)
    return md
