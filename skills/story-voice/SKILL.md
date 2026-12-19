---
name: story-voice
description: Pick and tune the narration voice (edge-tts free, or ElevenLabs) and fix pronunciation. Use when the voice sounds wrong.
---

# Voice
Default: edge-tts `en-GB-RyanNeural`, rate -6%, pitch -3Hz (set STORY_VOICE / STORY_RATE / STORY_PITCH). Premium: STORY_TTS=elevenlabs with ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID.
List edge voices: `edge-tts --list-voices`. For hard names, respell phonetically in the script text only if the caption stays correct.
Always listen to a 10-second sample before changing the default.
