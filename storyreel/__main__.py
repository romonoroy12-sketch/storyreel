"""CLI:  python -m storyreel <command>"""
import argparse
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import engage, pipeline, plan, publish, research, scriptgen

DATA = Path(__file__).resolve().parent.parent / "data"


def _posted():
    p = DATA / "posted.json"
    return json.loads(p.read_text()) if p.exists() else []


def _wait_until(hhmm, tz, max_wait_h=3):
    now = datetime.now(ZoneInfo(tz))
    h, m = map(int, hhmm.split(":"))
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    secs = (target - now).total_seconds()
    if 0 < secs <= max_wait_h * 3600:
        print(f"waiting {int(secs)}s until {hhmm} {tz}", flush=True)
        time.sleep(secs)


def cmd_make(a):
    if a.story:
        story = json.loads(Path(a.story).read_text())
    else:
        story = scriptgen.generate(a.logline, a.category)
    print(pipeline.make(story, provider=a.tts, scale=a.scale, style=a.style))


def _next_written_story():
    """Pre-written stories (stories/queue/*.json), taken in filename order. No API key needed."""
    done = {p.get("file") for p in _posted()}
    qdir = Path(__file__).resolve().parent.parent / "stories" / "queue"
    for f in sorted(qdir.glob("*.json")):
        if f.name not in done:
            return f
    return None


def cmd_daily(a):
    item, story_file = None, _next_written_story()
    if story_file:
        story = json.loads(story_file.read_text())
        item = dict(id=story_file.stem, category=story.get("theme", "horror"))
    elif os.environ.get("ANTHROPIC_API_KEY"):
        item = plan.next_item()
        if not item:
            print("queue empty; planning a new week")
            plan.make_week()
            item = plan.next_item()
        story = scriptgen.generate(item["logline"], item["category"])
    else:
        raise SystemExit("No unposted story in stories/queue/ and no ANTHROPIC_API_KEY. Add more story files.")
    video = pipeline.make(story, provider=a.tts)
    caption = (video.parent / "caption.txt").read_text()
    if a.dry_run:
        print("dry run, not publishing:", video)
        return
    _wait_until(a.at, a.tz)
    rec = dict(id=item["id"], file=story_file.name if story_file else None, title=story["title"], category=item["category"],
               hook=story["beats"][0]["text"], time=datetime.now(ZoneInfo(a.tz)).isoformat(timespec="minutes"))
    if os.environ.get("IG_ACCESS_TOKEN"):
        rec["ig_media_id"] = publish.instagram_reel(video, caption)
    if os.environ.get("YT_REFRESH_TOKEN") and not a.no_youtube:
        rec["yt_id"] = publish.youtube_short(video, story.get("yt_title", story["title"]), story.get("yt_description", ""), story.get("hashtags"))
    posted = _posted()
    posted.append(rec)
    DATA.mkdir(exist_ok=True)
    (DATA / "posted.json").write_text(json.dumps(posted, indent=1))
    if not story_file:
        plan.mark(item["id"], "posted")
    print("posted", rec)


def main():
    p = argparse.ArgumentParser(prog="storyreel")
    s = p.add_subparsers(dest="cmd", required=True)

    m = s.add_parser("make", help="make one reel")
    m.add_argument("--story", help="path to a story JSON (skips the LLM)")
    m.add_argument("--logline", help="story idea for Claude to write")
    m.add_argument("--category", default="horror", choices=["horror", "history", "untold"])
    m.add_argument("--tts", choices=["edge", "elevenlabs", "none"], help="default: $STORY_TTS or edge")
    m.add_argument("--style", choices=["footage", "stage", "blocky"], help="default: footage if PEXELS_API_KEY set")
    m.add_argument("--scale", type=float, default=1.0, help="0.5 = fast preview")
    m.set_defaults(f=cmd_make)

    d = s.add_parser("daily", help="take next queued idea -> script -> video -> publish at 7 PM IST")
    d.add_argument("--tts", choices=["edge", "elevenlabs", "none"])
    d.add_argument("--at", default="19:00")
    d.add_argument("--tz", default="Asia/Kolkata")
    d.add_argument("--dry-run", action="store_true")
    d.add_argument("--no-youtube", action="store_true")
    d.set_defaults(f=cmd_daily)

    r = s.add_parser("research", help="Apify trend research (shows a cost estimate first)")
    r.add_argument("--per-tag", type=int, default=20)
    r.add_argument("--days", type=int, default=14)
    r.add_argument("--yes", action="store_true", help="approve a run above the cost cap")
    r.add_argument("--tags", nargs="*")
    r.set_defaults(f=lambda a: (research.run(a.tags, a.per_tag, a.days, a.yes), print(research.summarize())))

    pl = s.add_parser("plan", help="plan 7 reels into the queue")
    pl.set_defaults(f=lambda a: print(json.dumps(plan.make_week(), indent=1)))

    c = s.add_parser("comments", help="draft (or post) replies")
    c.add_argument("--auto", action="store_true")
    c.set_defaults(f=lambda a: print("\n".join(engage.reply_to_comments(a.auto)) or "no new comments"))

    l = s.add_parser("learn", help="pull insights and write data/learnings.md")
    l.set_defaults(f=lambda a: print(engage.learn() or "no posts with insights yet"))

    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
