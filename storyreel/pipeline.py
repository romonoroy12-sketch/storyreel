"""script -> voice -> audio mix -> video."""
import json
import re
from pathlib import Path

from . import audio, render, tts

ROOT = Path(__file__).resolve().parent.parent


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "story"


def make(story, out_dir=None, provider=None, scale=1.0, theme=None):
    out = Path(out_dir or ROOT / "out" / slug(story["title"]))
    out.mkdir(parents=True, exist_ok=True)
    script_words = " ".join(b["text"] for b in story["beats"]).split()
    words, voice, vsec = tts.synthesize(script_words, out / "voice.wav", provider)
    duration = min(89.0, vsec + 1.3)
    th = theme or story.get("theme", "horror")
    beat_times, idx = [], 0
    for b in story["beats"]:
        n = len(b["text"].split())
        if idx > 0:
            beat_times.append(words[idx]["start"])
        idx += n
    mix_path = audio.mix(voice, duration, beat_times, th, out / "mix.wav")
    video = render.render_video(story, words, duration, mix_path, out / "reel.mp4", theme=th, scale=scale)
    (out / "story.json").write_text(json.dumps(story, indent=1))
    tags = " ".join("#" + h.lstrip("#") for h in story.get("hashtags", []))
    (out / "caption.txt").write_text(f"{story.get('caption', '')}\n\n{tags}\n")
    return Path(video)
