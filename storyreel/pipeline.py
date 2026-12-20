"""script -> voice -> audio mix -> video."""
import json
import os
import re
from pathlib import Path

from . import audio, footage, render, render_footage, tts

ROOT = Path(__file__).resolve().parent.parent
DISCLOSURE = "Dramatised with stock footage and an AI-assisted voice."


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "story"


def voice_envelope(voice, duration, fps=render.FPS):
    """0..1 loudness per video frame, used to move the narrator character's mouth."""
    import numpy as np
    n = int(duration * fps)
    win = audio.SR // fps
    env = np.zeros(n, np.float32)
    for i in range(n):
        seg = voice[i * win:(i + 1) * win]
        if len(seg):
            env[i] = float(np.sqrt(np.mean(seg ** 2)))
    ref = np.percentile(env[env > 0], 90) if (env > 0).any() else 1.0
    env = np.clip(env / (ref + 1e-6), 0, 1)
    k = np.array([0.25, 0.5, 0.25], np.float32)
    return np.convolve(env, k, "same").tolist()


def make(story, out_dir=None, provider=None, scale=1.0, theme=None, style=None):
    """style: 'footage' (stock clips, cinematic cuts) | 'stage' (procedural scene). Default: footage if available."""
    out = Path(out_dir or ROOT / "out" / slug(story["title"]))
    out.mkdir(parents=True, exist_ok=True)
    style = style or os.environ.get("STORY_STYLE") or ("footage" if footage.available() else "stage")
    if style == "blocky":
        os.environ["STORY_STYLE"] = "blocky"
        style = "footage"
    beat_texts = [b["text"] for b in story["beats"]]
    words, voice, vsec = tts.synthesize(beat_texts, out / "voice.wav", provider)
    duration = min(89.0, vsec + 1.3)
    th = theme or story.get("theme", "horror")
    beat_times, idx = [], 0
    for b in story["beats"]:
        n = len(b["text"].split())
        if idx > 0:
            beat_times.append(words[idx]["start"])
        idx += n
    holder = []
    if style == "footage":
        # build the renderer first so audio can hit the exact cut times
        r = render_footage.FootageRenderer(story, words, duration, th)
        cuts = r.cut_times()
        r.close()
        riser_at = beat_times[-2] if len(beat_times) >= 2 else None
        mix_path = audio.mix(voice, duration, [], th, out / "mix.wav", cut_times=cuts, riser_at=riser_at, sfx_gain=0.12)
        video = render_footage.render_video(story, words, duration, mix_path, out / "reel.mp4", theme=th, scale=scale, voice_env=voice_envelope(voice, duration))
    else:
        mix_path = audio.mix(voice, duration, beat_times, th, out / "mix.wav")
        video = render.render_video(story, words, duration, mix_path, out / "reel.mp4", theme=th, scale=scale)
    (out / "story.json").write_text(json.dumps(story, indent=1))
    tags = " ".join("#" + h.lstrip("#") for h in story.get("hashtags", []))
    note = f"\n{story.get('disclosure', DISCLOSURE)}" if style == "footage" else ""
    (out / "caption.txt").write_text(f"{story.get('caption', '')}\n{note}\n\n{tags}\n")
    for f in ("voice.wav", "voice_fx.wav"):
        (out / f).unlink(missing_ok=True)
    return Path(video)
