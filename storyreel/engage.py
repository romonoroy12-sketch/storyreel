"""Comment replies and learning from past posts (Instagram Graph API)."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import llm
from .publish import GRAPH, _v

DATA = Path(__file__).resolve().parent.parent / "data"

PERSONA = """You reply to comments on a faceless storytelling account (horror, history, untold stories).
Voice: warm, a little mysterious, brief (max 25 words), at most one emoji. Never argue, never give medical/legal advice, never share links,
never reveal you are automated unless asked directly (then say a small team plus AI tools help make the videos).
If a comment is spam, hateful, a scam, or asks for personal info, output exactly SKIP. If it asks for a source, point to the sources in the video caption.
If a comment suggests a story, thank them and say it's noted."""


def _posted():
    p = DATA / "posted.json"
    return json.loads(p.read_text()) if p.exists() else []


def reply_to_comments(auto=False, limit=15, max_age_posts=7):
    tok = os.environ["IG_ACCESS_TOKEN"]
    replied_path = DATA / "replied.json"
    replied = set(json.loads(replied_path.read_text())) if replied_path.exists() else set()
    drafts, sent = [], 0
    for post in _posted()[-max_age_posts:]:
        mid = post.get("ig_media_id")
        if not mid:
            continue
        r = requests.get(f"{GRAPH}/{_v()}/{mid}/comments", params=dict(fields="id,text,username,timestamp", access_token=tok), timeout=30)
        if not r.ok:
            continue
        for c in r.json().get("data", []):
            if c["id"] in replied:
                continue
            ans = llm.complete(PERSONA, f'Video: "{post["title"]}"\nComment by @{c["username"]}: {c["text"]}', max_tokens=120).strip()
            replied.add(c["id"])
            if ans == "SKIP":
                continue
            drafts.append(f'- @{c["username"]}: {c["text"]}\n  -> {ans}')
            if auto and sent < limit:
                requests.post(f"{GRAPH}/{_v()}/{c['id']}/replies", data=dict(message=ans, access_token=tok), timeout=30).raise_for_status()
                sent += 1
    replied_path.write_text(json.dumps(sorted(replied)))
    (DATA / "reply_drafts.md").write_text("\n".join(drafts))
    return drafts


METRICS = ["reach", "saved", "shares", "likes", "comments", "views"]


def learn():
    """Pull insights for recent posts and let Claude write data/learnings.md for the next scripts."""
    tok = os.environ["IG_ACCESS_TOKEN"]
    rows = []
    for post in _posted()[-30:]:
        mid = post.get("ig_media_id")
        if not mid:
            continue
        row = dict(title=post["title"], category=post.get("category"), hook=post.get("hook"))
        for m in METRICS:  # one metric per call: unsupported ones simply fail
            r = requests.get(f"{GRAPH}/{_v()}/{mid}/insights", params=dict(metric=m, access_token=tok), timeout=30)
            if r.ok and r.json().get("data"):
                row[m] = r.json()["data"][0]["values"][0]["value"]
        rows.append(row)
    if not rows:
        return ""
    (DATA / "insights.json").write_text(json.dumps(rows, indent=1))
    md = llm.complete(
        "You are the analytics brain of a faceless storytelling Instagram account. Be specific and short.",
        f"Post performance:\n{json.dumps(rows, indent=1)}\n\nWrite markdown 'learnings' (max 250 words): which categories, hooks and openings earn reach, saves and shares; "
        "what to do more of and less of in the next 7 scripts. Flag if the sample is too small to conclude anything.",
        max_tokens=800)
    (DATA / "learnings.md").write_text(f"_updated {datetime.now(timezone.utc):%Y-%m-%d}_\n\n{md}")
    return md
