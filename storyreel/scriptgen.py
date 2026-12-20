"""Story script generation with Claude. Output schema is what render.py consumes."""
import json
from pathlib import Path

from . import llm

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

CATEGORY_THEME = {"horror": "horror", "history": "history", "untold": "untold"}

SYSTEM = """You write 45-55 second narrated Instagram Reel / YouTube Short scripts for a faceless storytelling channel (horror, history, untold stories).

Rules
- 115-150 spoken words total across all beats. Short, punchy sentences. Spoken English, no stage directions.
- Beat 1 is the hook: a startling specific line that makes people stay (no "Have you ever wondered", no greetings, no channel name).
- Build in escalating beats; a turn or reveal around 60-70% in; final beat is an open-loop line then a short follow CTA ("Follow for part two.").
- Stories must be REAL and checkable (documented history, well-known legends labelled as legends, real untold events). Never invent facts about real, named living people. Use "reportedly" / "legend says" where the record is uncertain. No graphic gore, no hate, nothing sexual, no self-harm detail.
- Each beat has a prop 'card' shown on screen. card.kind is one of: title (place/date headline, card.text <= 28 chars, optional card.sub), stat (a number or short figure in card.text, card.sub explains), quote (card.text a short quote <= 80 chars, card.sub = who), none. Use 'none' on 1-2 beats so the visuals breathe.
- The picture cuts to stock footage whenever a concrete, filmable noun is spoken (boat, door, snow, lighthouse, coat, submarine, crowd). Use those nouns in the narration and avoid abstract wording where a concrete image works.
- Write for the ear: vary sentence length, use one short punchy sentence after a long one, and end beats on strong words (captions highlight them).
- theme must be one of: horror, history, untold.

JSON schema:
{"title": str (<=60 chars), "theme": str, "beats": [{"text": str, "visual": str (2-5 word stock-footage search, concrete and filmable: "stormy sea at night", "empty hospital corridor"; never people names or years), "card": {"kind": str, "tag": str (optional, 2 words max, e.g. "Case file"), "text": str, "sub": str}}],
 "caption": str (Instagram caption: 1-line hook, 2 lines context, ends with a question that invites comments),
 "hashtags": [str] (8-12, no #),
 "yt_title": str (<=70 chars), "yt_description": str (2-3 sentences),
 "sources": [str] (2-3 real references or search terms a viewer could use to verify)}"""


def _read(p, default=""):
    try:
        return Path(p).read_text()
    except FileNotFoundError:
        return default


def generate(logline, category="horror"):
    learnings = _read(DATA / "learnings.md")[:3000]
    posted = json.loads(_read(DATA / "posted.json", "[]"))
    past = ", ".join(p["title"] for p in posted[-25:])
    user = f"""Category: {category}
Story idea: {logline}
Titles already posted (do not repeat): {past or 'none yet'}
What has worked on this account so far:
{learnings or '(no data yet)'}"""
    story = llm.complete_json(SYSTEM, user, max_tokens=2500)
    story.setdefault("theme", CATEGORY_THEME.get(category, "horror"))
    validate(story)
    return story


def validate(story):
    words = sum(len(b["text"].split()) for b in story["beats"])
    if not (60 <= words <= 190):
        raise ValueError(f"script has {words} words; expected ~115-150")
    if story["theme"] not in CATEGORY_THEME.values():
        story["theme"] = "horror"
    for b in story["beats"]:
        b.setdefault("card", {"kind": "none"})
    return story
