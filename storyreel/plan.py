"""Weekly plan: 7 story ideas (one per evening) and the queue the daily job consumes."""
import json
from pathlib import Path

from . import llm

DATA = Path(__file__).resolve().parent.parent / "data"
Q = DATA / "queue.json"


def load():
    return json.loads(Q.read_text()) if Q.exists() else []


def save(q):
    DATA.mkdir(exist_ok=True)
    Q.write_text(json.dumps(q, indent=1))


def _read(name):
    p = DATA / name
    return p.read_text()[:3000] if p.exists() else ""


def make_week(n=7):
    posted = json.loads((DATA / "posted.json").read_text()) if (DATA / "posted.json").exists() else []
    queue = load()
    have = [q["logline"] for q in queue]
    ideas = llm.complete_json(
        "You plan a week of faceless storytelling Reels (horror, history, untold stories). Return a JSON array.",
        f"""Plan {n} reels, one per day, mixing categories (about 3 horror, 2 history, 2 untold). Each must be a REAL documented event or a famous legend
labelled as such, with a strong visual hook. Array items: {{"category": "horror|history|untold", "logline": "one sentence with the key twist", "day": 1..{n}}}.
Already posted: {[p['title'] for p in posted[-30:]]}
Already queued: {have}
Trending right now:\n{_read('trends.md') or '(none)'}
What worked on this account:\n{_read('learnings.md') or '(none)'}""",
        max_tokens=1500)
    for i in ideas[:n]:
        queue.append(dict(id=f"w{len(queue) + 1:04d}", category=i.get("category", "horror"), logline=i["logline"], status="queued"))
    save(queue)
    return queue


def next_item():
    for q in load():
        if q["status"] == "queued":
            return q
    return None


def mark(item_id, status, **extra):
    q = load()
    for it in q:
        if it["id"] == item_id:
            it.update(status=status, **extra)
    save(q)
