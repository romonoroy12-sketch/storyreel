"""Stock footage for each beat (Pexels API, free key) with a local cache.

Set PEXELS_API_KEY (free at pexels.com/api). For offline tests or your own clips, set
STORY_FOOTAGE_DIR to a folder of .mp4 files and clips are picked from there instead.
"""
import os
import random
from pathlib import Path

import requests

CACHE = Path(os.environ.get("STORY_CACHE", Path(__file__).resolve().parent.parent / "cache" / "footage"))


def available():
    return bool(os.environ.get("PEXELS_API_KEY") or os.environ.get("PIXABAY_API_KEY") or os.environ.get("STORY_FOOTAGE_DIR"))


def _download(url, vid_id):
    p = CACHE / f"{vid_id}.mp4"
    if not p.exists():
        with requests.get(url, stream=True, timeout=120) as d:
            d.raise_for_status()
            with open(p, "wb") as fh:
                for chunk in d.iter_content(1 << 20):
                    fh.write(chunk)
    return p


def _pixabay(query, n, used, rng):
    """Pixabay videos (free key). Mostly landscape, so the renderer crops to 9:16."""
    key = os.environ["PIXABAY_API_KEY"]
    hits = []
    for q in (query, query.split()[0]):
        r = requests.get("https://pixabay.com/api/videos/", params=dict(key=key, q=q, per_page=20, safesearch="true"), timeout=30)
        r.raise_for_status()
        hits += [h for h in r.json().get("hits", []) if h["id"] not in {x["id"] for x in hits}]
        if len(hits) >= n * 2:
            break
    hits = [h for h in hits if h["id"] not in used and 4 <= h.get("duration", 0) <= 60]
    rng.shuffle(hits)
    out = []
    for h in hits:
        v = h["videos"].get("large") or h["videos"].get("medium")
        if not v or not v.get("url"):
            continue
        out.append(_download(v["url"], f"px{h['id']}"))
        used.add(h["id"])
        if len(out) == n:
            break
    if not out:
        raise RuntimeError(f"no footage found for '{query}'")
    while len(out) < n:
        out.append(out[len(out) % len(out)])
    return out


def _local(n, rng):
    files = sorted(Path(os.environ["STORY_FOOTAGE_DIR"]).glob("*.mp4"))
    rng.shuffle(files)
    return [files[i % len(files)] for i in range(n)]


def _best_file(video):
    """Pick a portrait file around 1080p; small enough to download quickly."""
    cands = [f for f in video["video_files"] if f.get("file_type") == "video/mp4" and f.get("height", 0) >= f.get("width", 0)]
    cands = cands or [f for f in video["video_files"] if f.get("file_type") == "video/mp4"]
    cands.sort(key=lambda f: abs((f.get("height") or 0) - 1920))
    return cands[0] if cands else None


def search(query, n, used, rng):
    """Return n distinct clip paths for a search query (downloaded into the cache)."""
    if os.environ.get("STORY_FOOTAGE_DIR"):
        return _local(n, rng)
    CACHE.mkdir(parents=True, exist_ok=True)
    if not os.environ.get("PEXELS_API_KEY"):
        return _pixabay(query, n, used, rng)
    key = os.environ["PEXELS_API_KEY"]
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                     params=dict(query=query, orientation="portrait", size="medium", per_page=15), timeout=30)
    r.raise_for_status()
    vids = [v for v in r.json().get("videos", []) if 4 <= v.get("duration", 0) <= 40 and v["id"] not in used]
    if len(vids) < n:  # nothing portrait for this query: fall back to a broader one-word search
        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                         params=dict(query=query.split()[0], orientation="portrait", per_page=15), timeout=30)
        r.raise_for_status()
        vids += [v for v in r.json().get("videos", []) if v["id"] not in used and v not in vids]
    rng.shuffle(vids)
    out = []
    for v in vids:
        f = _best_file(v)
        if not f:
            continue
        p = CACHE / f"{v['id']}.mp4"
        if not p.exists():
            with requests.get(f["link"], stream=True, timeout=120) as d:
                d.raise_for_status()
                with open(p, "wb") as fh:
                    for chunk in d.iter_content(1 << 20):
                        fh.write(chunk)
        used.add(v["id"])
        out.append(p)
        if len(out) == n:
            break
    if not out:
        raise RuntimeError(f"no footage found for '{query}'")
    while len(out) < n:
        out.append(out[len(out) % max(1, len(out))])
    return out
