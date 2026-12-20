# storyreel: faceless story reels, fully automated

Makes a 9:16 reel (3D-look dark stage, lantern-spirit narrator "Wisp", prop cards, word-by-word captions, voiceover, ambient bed) from an idea, and posts one a day at **7:00 PM IST** to Instagram Reels and YouTube Shorts. Also researches trends, plans the week, replies to comments and learns from results.

```
Mon 09:00 IST  weekly.yml   (needs keys) Apify research -> insights -> plan 7 ideas
Daily          daily.yml    next story in stories/queue -> voice -> render -> wait -> publish 19:00 IST
09:00 / 21:00  comments.yml draft (or post) replies
```

## Realistic look (free)
Add a free `PIXABAY_API_KEY` secret (pixabay.com/api/docs, instant signup) or `PEXELS_API_KEY` (Pexels paused new keys in Dec 2026) and reels use real stock footage per beat: a cut about every 2 seconds, slow-motion hook, punch-zoom, camera shake, glitch and flash on each cut, impact sound on every cut, a riser before the reveal, a darker cinematic grade. Without the key it falls back to the stylised stage. Captions state "Dramatised with stock footage" so viewers are not misled.
Cartoon cast (OFF by default, enable with `STORY_CAST=1`): each story has a `cast` (up to 3 silent cartoon characters). They act out the spoken words with body language: rows at "boat", knocks at "door", shivers at "snow", dances at "dancing", vanishes at "gone" (word list in `storyreel/cartoon.py`). Set `STORY_WISP=1` for an extra silent flame mascot.
Picture matches speech: when the narrator says a filmable word (boat, door, snow, submarine...) the video cuts to matching footage at that moment (word list in `storyreel/keywords.py`, easy to extend).
Voice: Kokoro (free, natural, runs in the GitHub job) with automatic fallback to Microsoft edge-tts. Set repo variable `STORY_KOKORO_VOICE` (am_michael, am_adam, bm_george, bm_lewis, af_heart). Each beat is spoken at its own pace (slow ominous hook, fast build, slow reveal) with pauses, then given a low-end boost, compression and a short echo. Change the voice with repo variable `STORY_VOICE` (try `en-US-GuyNeural`, `en-GB-RyanNeural`, `en-US-AndrewNeural`) and the pace with `STORY_RATE_SHIFT` (e.g. `5` for faster).

## Free mode (no paid API key)
The daily job first looks in `stories/queue/` for the next story file that has not been posted yet (filename order) and uses it, so **no Anthropic key is needed**. Voice is free (edge-tts), GitHub Actions and the Instagram API are free. Write or paste new story files into `stories/queue/` once a week (the format is in `stories/queue/01-flannan-isles.json`). Only add an `ANTHROPIC_API_KEY` secret later if you want fully automatic script writing, trend planning and comment replies.
`stories/sample-fictional-test-only.json` is invented, for testing the look only. Never post it.

## Try it locally (no accounts needed)
```bash
pip install -r requirements.txt        # needs ffmpeg installed
python -m storyreel make --story stories/sample.json --tts none --scale 0.5   # silent preview, ~1 min
python -m storyreel make --story stories/sample.json                          # real voice (edge-tts, free)
export ANTHROPIC_API_KEY=...
python -m storyreel make --logline "Three sailors row toward a lighthouse that is not on any chart" --category horror
```
Output goes to `out/<slug>/` (`reel.mp4`, `caption.txt`, `story.json`).

## Go fully automatic
1. Push this folder to a **private** GitHub repo.
2. Repo > Settings > Secrets > Actions:
   - `ANTHROPIC_API_KEY` (scripts, planning, comment replies)
   - `IG_USER_ID`, `IG_ACCESS_TOKEN`: Instagram **Business or Creator** account linked to a Facebook Page; Meta developer app with `instagram_content_publish` and `instagram_manage_comments`; use a long-lived token (refresh about every 60 days).
   - `APIFY_TOKEN` (research). Runs show a cost estimate first and refuse above `STORY_MAX_APIFY_USD` (default $1). The default actor costs $0.0026 per result; the default run is 160 reels = about $0.42.
   - Optional YouTube: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`. Note that videos uploaded by an unaudited Google API project are forced private until the project passes audit.
   - Optional `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` and repo variable `STORY_TTS=elevenlabs`.
3. Actions > daily-reel > Run workflow with dry_run on. Download the video and check it. Then let the schedule run.
4. Comments are only **drafted** until you set repo variable `REPLY_MODE=auto`.

## Not yet tested on a live account
The renderer and audio were tested end to end here. These parts call external services and were written from the API docs but **not run** (no network or credentials in the build environment): edge-tts/ElevenLabs voice, Claude script generation, the Instagram resumable upload and publish, YouTube upload, comment replies, insights. Expect to fix small things on the first dry run. The Instagram upload path is the most likely to need a tweak; if `rupload.facebook.com` is rejected, host the MP4 at a public URL and use the classic `video_url` flow.

## Rules baked in
Real, checkable stories only; "reportedly" or "legend says" when uncertain; no invented facts about living people; no gore. Instagram and YouTube both expect AI-generated or synthetic content to be disclosed where it could be mistaken for real: turn on the AI label when you publish.

## Layout
`storyreel/render.py` visuals, `audio.py` music/sfx/mix, `tts.py` voice and word timings, `scriptgen.py` prompts, `research.py` Apify, `plan.py` queue, `publish.py` IG/YT, `engage.py` comments and learning, `skills/` the 11 Claude skills (copy into your Claude skills folder).
