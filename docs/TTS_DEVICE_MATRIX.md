# Listen TTS Studio — Multi-Device Testing Matrix

This table tracks manual verification of ExamForge's Web Speech API (`#/listen`) across real operating systems and browsers. Because `speechSynthesis.getVoices()` varies significantly by OS TTS packs, hardware, and browser privacy policies, device testing outside headless Chrome is recorded below.

| Device / Browser | Female Voice Picked | Male Voice Picked | Hindi (`hi-IN`) Voice | Telugu (`te-IN`) Voice | Long Text (2k+ words) Works | Pause & Resume Works | Screen Lock Behaviour | Notes |
|---|---|---|---|---|---|---|---|---|
| **macOS Chrome (Agent Env)** | `Veena` (`en-IN`, local) / `Samantha` | `Rishi` (`en-IN`, local) / `Daniel` | `Lekha` (local, if downloaded) | System pack if installed | _To verify_ | _To verify_ | _Desktop — awake via Wake Lock_ | Agent Chromium voice list captured in [`docs/voice_report_agent.json`](voice_report_agent.json) (180 system voices; Headless shell reports 0 unless audio/TTS session active). |
| **macOS Safari** | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _To verify_ | _To verify_ | _Desktop_ | Safari returns voices synchronously without needing `voiceschanged`. |
| **Windows 11 Edge** | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _To verify_ | _To verify_ | _Desktop_ | Natural/Online voices (`Microsoft Neerja Online (Natural)`) appear when **Offline voices only** is turned OFF. |
| **Windows 11 Chrome** | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _To verify_ | _To verify_ | _Desktop_ | Chrome uses 15-second utterance keep-alive + <=180-char chunking. |
| **Android Chrome** | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _To verify_ | _To verify_ | _Often pauses when locked_ | Android Google TTS service packs may be offline or network-backed depending on phone settings. |
| **iPhone Safari (iOS)** | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _To verify_ | _To verify_ | _Pauses when screen locks_ | iOS requires starting speech strictly from a direct tap (`not-allowed` guard). |
| **Firefox (Desktop)** | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _Manual check needed_ | _To verify_ | _To verify_ | _Desktop_ | Linux Speech Dispatcher may provide only 1 robotic voice (`espeak-ng`), triggering automatic pitch offsets (`1.15` female / `0.85` male). |

## How to Submit Your Device Voice Report
1. Open **Listen** (`#/listen`) on your phone or laptop.
2. Click **Advanced: all device voices** in the top-right header.
3. Click **Copy device voice report** to copy the anonymised JSON list (`user_agent`, `platform`, `voice_count`, and installed voice names/languages/local flags).
4. Paste the JSON when reporting a missing voice, wrong gender guess, or platform playback glitch so `VOICE_CLASSIFICATION_RULES` in [`static/js/voice_catalog.js`](../static/js/voice_catalog.js) can be updated.

## Agent Environment Verification Scope
- **Automated unit & fake-engine verification (`tests/tts_engine.test.mjs`, `tests/test_listen_playwright.py`)**: Verified all 7 device voice fixtures (macOS, iOS, Windows 11 Edge, Android Chrome, Linux Chrome, Firefox on Linux, empty voice list), queue ordering, <=180-char chunking, Chrome pause/cancel/retry recovery, sleep timer, Hindi `hi-IN` switching, Offline-only toggle, desktop + mobile layout, and `axe-core` zero violations in Light and Dark themes.
- **Not tested automatically in the agent environment**: Real OS audio hardware output, screen-lock behaviour on physical Android/iOS phones, real mobile Safari `not-allowed` gesture quirks, and Windows Edge Natural neural streaming audio quality.
