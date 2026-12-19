"""Publishing: Instagram Reels (Graph API) and YouTube Shorts (Data API v3).

Instagram needs a Business/Creator account linked to a Facebook Page and a long-lived token:
  IG_USER_ID, IG_ACCESS_TOKEN   (optional IG_API_VERSION, default v21.0)
YouTube needs an OAuth refresh token for the channel:
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN
"""
import json
import os
import time
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com"


def _v():
    return os.environ.get("IG_API_VERSION", "v21.0")


def instagram_reel(video_path, caption, share_to_feed=True):
    uid, tok = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    size = Path(video_path).stat().st_size
    r = requests.post(f"{GRAPH}/{_v()}/{uid}/media", data=dict(
        media_type="REELS", upload_type="resumable", caption=caption, share_to_feed=str(share_to_feed).lower(), access_token=tok), timeout=60)
    r.raise_for_status()
    cid = r.json()["id"]
    with open(video_path, "rb") as f:
        up = requests.post(f"https://rupload.facebook.com/ig-api-upload/{_v()}/{cid}", data=f,
                           headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size)}, timeout=600)
    up.raise_for_status()
    for _ in range(60):
        st = requests.get(f"{GRAPH}/{_v()}/{cid}", params=dict(fields="status_code,status", access_token=tok), timeout=30).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram processing failed: {st}")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram processing timed out")
    pub = requests.post(f"{GRAPH}/{_v()}/{uid}/media_publish", data=dict(creation_id=cid, access_token=tok), timeout=60)
    pub.raise_for_status()
    return pub.json()["id"]


def _yt_token():
    r = requests.post("https://oauth2.googleapis.com/token", data=dict(
        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
        refresh_token=os.environ["YT_REFRESH_TOKEN"], grant_type="refresh_token"), timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def youtube_short(video_path, title, description, tags=None):
    tok = _yt_token()
    meta = dict(snippet=dict(title=title[:95], description=description + "\n\n#Shorts", tags=(tags or [])[:15], categoryId="24"),
                status=dict(privacyStatus=os.environ.get("YT_PRIVACY", "public"), selfDeclaredMadeForKids=False))
    size = Path(video_path).stat().st_size
    init = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                                  "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
                         data=json.dumps(meta), timeout=60)
    init.raise_for_status()
    with open(video_path, "rb") as f:
        up = requests.put(init.headers["Location"], data=f, headers={"Content-Type": "video/mp4", "Content-Length": str(size)}, timeout=1200)
    up.raise_for_status()
    return up.json()["id"]
