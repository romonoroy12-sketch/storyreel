"""Audio: word timing helpers, procedural dark-ambient bed, whooshes, mixing."""
import re
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter

SR = 44100


def estimate_words(text_words, total=None, wps=2.5, lead=0.35):
    """Fallback timing when the TTS gives none: spread words by length."""
    weights = [max(2, len(re.sub(r"\W", "", w))) + (4 if w[-1:] in ".?!" else 2 if w[-1:] in ",;:" else 0) for w in text_words]
    dur = sum(weights) / (wps * (sum(weights) / len(weights)))
    if total:
        dur = total - lead - 0.4
    t, out = lead, []
    for w, k in zip(text_words, weights):
        d = dur * k / sum(weights)
        out.append(dict(w=w, start=round(t, 3), end=round(t + d * 0.92, 3)))
        t += d
    return out


def read_wav(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if x.dtype != np.float32 or np.abs(x).max() > 1.5:
        x /= 32768.0
    if sr != SR:
        n = int(len(x) * SR / sr)
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    wavfile.write(path, SR, (x * 32767).astype(np.int16))


def _lp(x, hz, order=2):
    b, a = butter(order, hz / (SR / 2), "low")
    return lfilter(b, a, x)


def ambient(duration, theme="horror", seed=1):
    n = int(duration * SR)
    t = np.arange(n) / SR
    rng = np.random.RandomState(seed)
    base = {"horror": 55.0, "history": 65.4, "untold": 49.0}.get(theme, 55.0)
    x = np.zeros(n, np.float32)
    for k, (mult, amp) in enumerate([(1, .5), (1.5, .25), (2.0, .18), (2.997, .09)]):
        lfo = 0.6 + 0.4 * np.sin(2 * np.pi * (0.05 + 0.03 * k) * t + k)
        x += amp * lfo * np.sin(2 * np.pi * base * mult * t + 0.3 * np.sin(2 * np.pi * 0.11 * t + k))
    noise = _lp(rng.randn(n).astype(np.float32), 700) * 0.5
    x += noise * (0.35 + 0.25 * np.sin(2 * np.pi * 0.08 * t))
    if theme == "horror":  # slow heartbeat
        bpm = 58
        beat = np.zeros(n, np.float32)
        for bt in np.arange(0.5, duration, 60 / bpm):
            for off, g in ((0, 1.0), (0.28, 0.6)):
                i = int((bt + off) * SR)
                L = int(0.22 * SR)
                if i + L < n:
                    env = np.exp(-np.arange(L) / (0.05 * SR))
                    beat[i:i + L] += g * env * np.sin(2 * np.pi * 48 * np.arange(L) / SR)
        x += 0.55 * beat
    x /= np.abs(x).max() + 1e-6
    return x.astype(np.float32)


def whoosh(length=0.7, seed=0):
    n = int(length * SR)
    rng = np.random.RandomState(seed)
    x = rng.randn(n).astype(np.float32)
    out = np.zeros(n, np.float32)
    # sweep a low-pass upward
    chunks = 24
    for i in range(chunks):
        a, b = i * n // chunks, (i + 1) * n // chunks
        out[a:b] = _lp(x[a:b], 300 + 3500 * (i / chunks) ** 2, 1)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (out * env / (np.abs(out).max() + 1e-6)).astype(np.float32)


def impact(length=1.1, seed=0):
    """Cinematic hit: pitch-dropping sub boom + noise burst."""
    n = int(length * SR)
    t = np.arange(n) / SR
    f = 38 + 90 * np.exp(-t * 14)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    rng = np.random.RandomState(seed)
    burst = _lp(rng.randn(n).astype(np.float32), 2500, 1) * np.exp(-t * 18)
    x = boom * 0.9 + burst * 0.5
    return (x / (np.abs(x).max() + 1e-6)).astype(np.float32)


def riser(length=1.6):
    n = int(length * SR)
    t = np.arange(n) / SR
    rng = np.random.RandomState(3)
    x = rng.randn(n).astype(np.float32)
    out = np.zeros(n, np.float32)
    chunks = 32
    for i in range(chunks):
        a, b = i * n // chunks, (i + 1) * n // chunks
        out[a:b] = _lp(x[a:b], 200 + 6000 * (i / chunks) ** 2.2, 1)
    tone = np.sin(2 * np.pi * np.cumsum(120 + 500 * (t / length) ** 2) / SR) * 0.3
    y = (out / (np.abs(out).max() + 1e-6) * 0.7 + tone) * (t / length) ** 1.6
    return (y / (np.abs(y).max() + 1e-6)).astype(np.float32)


def mix(voice, duration, beat_times, theme, out_path, music_gain=0.20, sfx_gain=0.22, cut_times=None, riser_at=None):
    n = int(duration * SR)
    music = ambient(duration, theme)
    fade = np.minimum(1, np.minimum(np.arange(n) / (SR * 1.5), (n - np.arange(n)) / (SR * 2.0)))
    music = music[:n] * fade
    v = np.zeros(n, np.float32)
    if voice is not None:
        v[: min(n, len(voice))] = voice[:n]
    # duck music under voice
    env = np.abs(v)
    k = int(0.12 * SR)
    env = np.convolve(env, np.ones(k) / k, "same")
    duck = 1.0 - 0.6 * np.clip(env / 0.08, 0, 1)
    out = music * music_gain * duck + v * 0.95
    for i, bt in enumerate(beat_times):
        w = whoosh(0.6, seed=i) * sfx_gain
        s = max(0, int((bt - 0.25) * SR))
        e = min(n, s + len(w))
        out[s:e] += w[: e - s]
    for i, ct in enumerate(cut_times or []):
        w = impact(0.9, seed=i) * 0.55
        st = max(0, int(ct * SR))
        e = min(n, st + len(w))
        out[st:e] += w[: e - st]
    if riser_at:
        w = riser(1.5) * 0.35
        st = max(0, int((riser_at - 1.5) * SR))
        e = min(n, st + len(w))
        out[st:e] += w[: e - st]
    peak = np.abs(out).max()
    if peak > 0.98:
        out *= 0.98 / peak
    write_wav(out_path, out)
    return out_path
