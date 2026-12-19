"""Text-to-speech with word timings. Providers: edge (free), elevenlabs, none (silent, for tests)."""
import asyncio
import base64
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from . import audio

LEAD = 0.45  # seconds of silence before the first word


def _to_wav(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", str(audio.SR), "-ac", "1", str(dst)], check=True)


def align_to_script(script_words, tts_words):
    """TTS engines split/merge words differently from us; map their times onto our words."""
    n, m = len(script_words), len(tts_words)
    if n == m:
        return [dict(w=sw, start=tw["start"], end=tw["end"]) for sw, tw in zip(script_words, tts_words)]
    out = []
    for i, sw in enumerate(script_words):
        a, b = i / n * m, (i + 1) / n * m
        ia, ib = min(m - 1, int(a)), min(m - 1, max(int(a), int(b - 1e-9)))
        out.append(dict(w=sw, start=tts_words[ia]["start"], end=max(tts_words[ia]["start"] + 0.05, tts_words[ib]["end"])))
    return out


def _edge(text, wav_path):
    import edge_tts

    voice = os.environ.get("STORY_VOICE", "en-GB-RyanNeural")
    rate = os.environ.get("STORY_RATE", "-6%")
    pitch = os.environ.get("STORY_PITCH", "-3Hz")

    async def run():
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
        except TypeError:
            comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        buf, words = bytearray(), []
        async for ch in comm.stream():
            if ch["type"] == "audio":
                buf += ch["data"]
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                words.append(dict(w=ch["text"], start=s, end=s + ch["duration"] / 1e7))
        return bytes(buf), words

    last = None
    for attempt in range(4):
        try:
            data, words = asyncio.run(run())
            break
        except Exception as e:  # cloud IPs are sometimes throttled; retry
            last = e
            import time
            time.sleep(5 * (attempt + 1))
    else:
        raise RuntimeError(f"edge-tts failed after retries: {last}")
    if not words:
        raise RuntimeError("edge-tts returned no word boundaries; upgrade edge-tts (pip install -U edge-tts)")
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(data)
    _to_wav(f.name, wav_path)
    return words


def _eleven(text, wav_path):
    import requests

    key, vid = os.environ["ELEVENLABS_API_KEY"], os.environ["ELEVENLABS_VOICE_ID"]
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps",
        headers={"xi-api-key": key},
        json={"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")},
        timeout=180,
    )
    r.raise_for_status()
    j = r.json()
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(base64.b64decode(j["audio_base64"]))
    _to_wav(f.name, wav_path)
    al = j["alignment"]
    words, cur, st, en = [], "", None, None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append(dict(w=cur, start=st, end=en))
            cur, st = "", None
        else:
            cur += ch
            st = s if st is None else st
            en = e
    if cur:
        words.append(dict(w=cur, start=st, end=en))
    return words


def synthesize(script_words, wav_path, provider=None):
    """Returns (words_with_times_incl_lead, voice_array, voice_seconds)."""
    provider = provider or os.environ.get("STORY_TTS", "edge")
    text = " ".join(script_words)
    if provider == "none":
        words = audio.estimate_words(script_words, lead=LEAD)
        n = int((words[-1]["end"] + 0.3) * audio.SR)
        return words, np.zeros(n, np.float32), n / audio.SR
    raw = _edge(text, wav_path) if provider == "edge" else _eleven(text, wav_path)
    words = align_to_script(script_words, raw)
    for w in words:
        w["start"] = round(w["start"] + LEAD, 3)
        w["end"] = round(w["end"] + LEAD, 3)
    v = audio.read_wav(wav_path)
    v = np.concatenate([np.zeros(int(LEAD * audio.SR), np.float32), v])
    return words, v, len(v) / audio.SR
