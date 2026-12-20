"""Makes one audio file where several free voices each read the same hook, so you can pick by ear."""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from storyreel import tts  # noqa: E402

VOICES = ["en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural", "en-US-GuyNeural", "en-US-ChristopherNeural",
          "en-GB-RyanNeural", "en-GB-ThomasNeural", "en-IN-PrabhatNeural", "en-US-AriaNeural", "en-GB-SoniaNeural", "en-IN-NeerjaNeural"]
LINE = "December 1900. A supply ship reached a remote Scottish lighthouse, and nobody came out to greet it."
KOKORO = ["am_michael", "am_adam", "bm_george", "bm_lewis", "af_heart"]
out = Path("voices")
out.mkdir(exist_ok=True)
parts = []
for i, v in enumerate(VOICES, 1):
    os.environ["STORY_VOICE"] = v
    try:
        tts._edge(f"Voice {i}. {LINE}", out / f"{i:02d}.wav", "+0%", "+0Hz")
        parts.append(out / f"{i:02d}.wav")
        print("ok", i, v)
    except Exception as e:
        print("failed", v, e)
if tts.kokoro_ready():
    for j, kv in enumerate(KOKORO, len(VOICES) + 1):
        os.environ["STORY_KOKORO_VOICE"] = kv
        try:
            tts._kokoro(f"Voice {j}. {LINE}", out / f"{j:02d}.wav", "+0%", "+0Hz")
            parts.append(out / f"{j:02d}.wav")
            print("ok", j, "kokoro", kv)
        except Exception as e:
            print("kokoro failed", kv, repr(e))
else:
    print("Kokoro not installed here; only Microsoft voices tested")
lst = out / "list.txt"
lst.write_text("".join(f"file '{p.resolve()}'\nfile '{(out / 'gap.wav').resolve()}'\n" for p in parts))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "1.2", str(out / "gap.wav")], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-ar", "44100", "-b:a", "128k", "voices.mp3"], check=True)
names = [f"Voice {i}: {v}" for i, v in enumerate(VOICES, 1)] + [f"Voice {j}: kokoro {v}" for j, v in enumerate(KOKORO, len(VOICES) + 1)]
(out / "names.txt").write_text("\n".join(names))
print("done")
