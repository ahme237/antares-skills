# Jarvis — Voice + Clap Wake: Plan (v2)

Ahmed chose voice/clap first (28 Nov 2026). Goal: expo-ready voice Jarvis on his Windows PC.

## What will be built
1. **Wake:** double-clap detection (energy spikes, <0.6s apart) OR wake word "يا جارفيس" / "jarvis". Double-clap is primary — reliable, no training data needed. Single clap / door / TV must NOT wake it (require 2 spikes + quiet gap).
2. **Listen:** microphone via HP H100 USB headset. Speech-to-text: offline-first attempt (Vosk small Arabic+English models if feasible), fallback to online recogniser. Arabic (Egyptian) + English.
3. **Speak:** text-to-speech, Arabic + English, male voice, medium pitch. Offline pyttsx3 first; note its Arabic voice quality on Windows is weak — test and report honestly.
4. **Loop:** wake → "نعم يا أحمد؟" → listen command → run existing jarvis.py logic (safe/dangerous gates unchanged) → speak reply → back to listening for 10s → sleep. "قف" stops everything, voice too.
5. **Safety:** voice commands go through the SAME approval gate — dangerous commands still need spoken "نعم" and are never auto-executed. Voice never bypasses the backend filter.

## Testing (must be honest about limits)
- Unit tests with synthetic WAV files: double-clap detected, single clap ignored, silence ignored, noise ignored.
- Live mic test can ONLY run on Ahmed's Windows PC — this VM has no mic. Deliver a `test_mic.py` he runs once: prints mic level, clap detection live.
- Expo fallback: if mic fails on stage, `--text` mode still works.

## Files to add (v2)
- `voice/wake.py` — clap detector (pure Python, no heavy deps)
- `voice/listen.py` — STT wrapper
- `voice/speak.py` — TTS wrapper
- `voice/jarvis_voice.py` — voice loop wiring into jarvis.py
- `voice/test_mic.py` — one-command mic check for Ahmed's PC
- `tests/test_voice.py` — synthetic-audio tests
- Update `requirements.txt` (pinned), `README.md` (Windows run steps)
