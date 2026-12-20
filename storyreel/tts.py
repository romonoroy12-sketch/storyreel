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


def _edge(text, wav_path, rate=None, pitch=None):
    import edge_tts

    voice = os.environ.get("STORY_VOICE", "en-US-AndrewMultilingualNeural")
    rate = rate or "+0%"
    pitch = pitch or "+0Hz"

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


_KOKORO = None


def kokoro_ready():
    root = Path(os.environ.get("KOKORO_DIR", Path(__file__).resolve().parent.parent / "models"))
    return (root / "kokoro-v1.0.onnx").exists() and (root / "voices-v1.0.bin").exists()


def _kokoro(text, wav_path, rate=None, pitch=None):
    """Kokoro-82M via kokoro-onnx: free, offline, natural. It gives no word timings, so timings
    are spread over the trimmed audio by word length (good enough for captions)."""
    global _KOKORO
    import soundfile as sf
    from kokoro_onnx import Kokoro

    root = Path(os.environ.get("KOKORO_DIR", Path(__file__).resolve().parent.parent / "models"))
    if _KOKORO is None:
        _KOKORO = Kokoro(str(root / "kokoro-v1.0.onnx"), str(root / "voices-v1.0.bin"))
    speed = 1.0 + int((rate or "+0%").strip("%+")) / 100
    samples, sr = _KOKORO.create(text, voice=os.environ.get("STORY_KOKORO_VOICE", "am_michael"), speed=max(0.7, min(1.3, speed)), lang="en-us")
    x = np.asarray(samples, np.float32)
    idx = np.where(np.abs(x) > 0.01)[0]
    if len(idx):  # trim leading/trailing silence so word timing lines up
        x = x[max(0, idx[0] - int(0.03 * sr)): idx[-1] + int(0.08 * sr)]
    tmp = Path(str(wav_path) + ".k.wav")
    sf.write(tmp, x, sr)
    _to_wav(tmp, wav_path)
    tmp.unlink(missing_ok=True)
    dur = len(x) / sr
    return audio.estimate_words(text.split(), total=dur + 0.4, lead=0.0)


def _eleven(text, wav_path, rate=None, pitch=None):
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


def delivery(i, n):
    """Natural pacing per beat (no pitch tricks, they sounded robotic): calm hook, steady build,
    slower reveal, clean outro. Returns (rate, pitch, gap_after_seconds).
    STORY_RATE_SHIFT nudges every beat (e.g. 5 = faster); STORY_PITCH sets a fixed pitch like -2Hz."""
    shift = int(os.environ.get("STORY_RATE_SHIFT", "0"))
    pitch = os.environ.get("STORY_PITCH", "+0Hz")
    if i == 0:
        r, g = -3, 0.38
    elif i == n - 1:
        r, g = 0, 0.0
    elif i == n - 2:
        r, g = -7, 0.45
    elif i == n - 3:
        r, g = 3, 0.35
    else:
        r, g = 4, 0.16
    return f"{r + shift:+d}%", pitch, g


def voice_fx(src, dst):
    """Light polish only: remove rumble, gentle presence, mild compression, loudness."""
    chain = ("highpass=f=80,equalizer=f=150:t=q:w=1.0:g=1.5,equalizer=f=3200:t=q:w=1.2:g=1.0,"
             "acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2,"
             "loudnorm=I=-15:TP=-1.5:LRA=9,aresample=%d" % audio.SR)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", chain, "-ac", "1", str(dst)], check=True)


def synthesize(beat_texts, wav_path, provider=None):
    """One take per beat with pauses between. provider: kokoro | edge | elevenlabs | none | auto (default:
    Kokoro when installed, falling back to Microsoft edge-tts if Kokoro fails)."""
    provider = provider or os.environ.get("STORY_TTS", "auto")
    if provider == "auto":
        if kokoro_ready():
            try:
                return _synth(beat_texts, wav_path, "kokoro")
            except Exception as e:  # never leave the daily post without a voice
                print(f"WARNING: Kokoro failed ({e!r}); falling back to edge-tts", flush=True)
        return _synth(beat_texts, wav_path, "edge")
    return _synth(beat_texts, wav_path, provider)


def _synth(beat_texts, wav_path, provider):
    """Returns (words, voice_array, seconds)."""
    n = len(beat_texts)
    words, chunks, cursor = [], [], LEAD
    chunks.append(np.zeros(int(LEAD * audio.SR), np.float32))
    tmp = Path(wav_path).parent
    for i, text in enumerate(beat_texts):
        sw = text.split()
        rate, pitch, gap = delivery(i, n)
        if provider == "none":
            est = audio.estimate_words(sw, lead=0.0, wps=2.9 if i not in (0, n - 2) else 2.3)
            raw, v = est, np.zeros(int((est[-1]["end"] + 0.15) * audio.SR), np.float32)
        else:
            bp = tmp / f"beat{i}.wav"
            raw = {"edge": _edge, "kokoro": _kokoro, "elevenlabs": _eleven}[provider](text, bp, rate, pitch)
            v = audio.read_wav(bp)
            bp.unlink(missing_ok=True)
        for w in align_to_script(sw, raw):
            words.append(dict(w=w["w"], start=round(w["start"] + cursor, 3), end=round(w["end"] + cursor, 3)))
        chunks.append(v)
        pad = np.zeros(int(gap * audio.SR), np.float32)
        chunks.append(pad)
        cursor += len(v) / audio.SR + gap
    voice = np.concatenate(chunks)
    if provider != "none":
        audio.write_wav(wav_path, voice)
        fx = Path(str(wav_path).replace(".wav", "_fx.wav"))
        voice_fx(wav_path, fx)
        voice = audio.read_wav(fx)
    return words, voice, len(voice) / audio.SR
