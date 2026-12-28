import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const vc = require("../static/js/voice_catalog.js");
const tts = require("../static/js/tts_engine.js");

const FIXTURES = {
  macos: [
    { name: "Samantha", lang: "en-US", voiceURI: "Samantha", localService: true, default: true },
    { name: "Daniel", lang: "en-GB", voiceURI: "Daniel", localService: true, default: false },
    { name: "Rishi", lang: "en-IN", voiceURI: "Rishi", localService: true, default: false },
    { name: "Veena", lang: "en-IN", voiceURI: "Veena", localService: true, default: false },
    { name: "Lekha", lang: "hi-IN", voiceURI: "Lekha", localService: true, default: false },
  ],
  ios: [
    { name: "Veena (Enhanced)", lang: "en-IN", voiceURI: "com.apple.voice.enhanced.en-IN.Veena", localService: true, default: true },
    { name: "Rishi (Enhanced)", lang: "en-IN", voiceURI: "com.apple.voice.enhanced.en-IN.Rishi", localService: true, default: false },
    { name: "Samantha", lang: "en-US", voiceURI: "com.apple.voice.compact.en-US.Samantha", localService: true, default: false },
  ],
  windows_edge: [
    { name: "Microsoft David - English (United States)", lang: "en-US", voiceURI: "Microsoft David", localService: true, default: false },
    { name: "Microsoft Zira - English (United States)", lang: "en-US", voiceURI: "Microsoft Zira", localService: true, default: true },
    { name: "Microsoft Neerja Online (Natural) - English (India)", lang: "en-IN", voiceURI: "NeerjaOnline", localService: false, default: false },
    { name: "Microsoft Prabhat Online (Natural) - English (India)", lang: "en-IN", voiceURI: "PrabhatOnline", localService: false, default: false },
    { name: "Microsoft Swara Online (Natural) - Hindi (India)", lang: "hi-IN", voiceURI: "SwaraOnline", localService: false, default: false },
  ],
  android_chrome: [
    { name: "Android en-in-x-enc-local", lang: "en-IN", voiceURI: "en-in-x-enc-local", localService: true, default: true },
    { name: "Android en-in-x-ene-network", lang: "en-IN", voiceURI: "en-in-x-ene-network", localService: false, default: false },
    { name: "Android hi-in-x-hia-local", lang: "hi-IN", voiceURI: "hi-in-x-hia-local", localService: true, default: false },
  ],
  linux_chrome: [
    { name: "Google US English", lang: "en-US", voiceURI: "Google US English", localService: false, default: true },
    { name: "Google UK English Female", lang: "en-GB", voiceURI: "Google UK English Female", localService: false, default: false },
    { name: "Google UK English Male", lang: "en-GB", voiceURI: "Google UK English Male", localService: false, default: false },
    { name: "Google हिन्दी", lang: "hi-IN", voiceURI: "Google हिन्दी", localService: false, default: false },
  ],
  firefox_linux_robotic: [
    { name: "eSpeak English", lang: "en-US", voiceURI: "espeak-en", localService: true, default: true },
  ],
  empty_device: [],
};

test("classifyVoice leaves unknown voice names as 'unknown' and detects online localService=false", () => {
  const unk = vc.classifyVoice({ name: "Custom Synth X", lang: "en-US", localService: true });
  assert.equal(unk.gender, "unknown");

  const googleUs = vc.classifyVoice({ name: "Google US English", lang: "en-US", localService: false });
  assert.equal(googleUs.gender, "unknown");
  assert.equal(googleUs.localService, false);

  const edgeNat = vc.classifyVoice({ name: "Microsoft Neerja Online (Natural) - English (India)", lang: "en-IN", localService: false });
  assert.equal(edgeNat.gender, "female");
  assert.equal(edgeNat.quality, "natural");
  assert.equal(edgeNat.localService, false);
});

test("Voice presets & fallback verification across all 7 OS/browser device fixtures", () => {
  // 1. macOS: picks local Veena (en-IN) & Rishi (en-IN), Lekha for Hindi
  assert.equal(vc.resolveStudyVoice(FIXTURES.macos, "female", "en-IN", { offlineOnly: true }).voice.name, "Veena");
  assert.equal(vc.resolveStudyVoice(FIXTURES.macos, "male", "en-IN", { offlineOnly: true }).voice.name, "Rishi");
  assert.equal(vc.resolveStudyVoice(FIXTURES.macos, "female", "hi-IN", { offlineOnly: true }).voice.name, "Lekha");

  // 2. iOS Enhanced en-IN
  assert.equal(vc.resolveStudyVoice(FIXTURES.ios, "female", "en-US", { offlineOnly: true }).voice.name, "Veena (Enhanced)");
  assert.equal(vc.resolveStudyVoice(FIXTURES.ios, "male", "en-US", { offlineOnly: true }).voice.name, "Rishi (Enhanced)");

  // 3. Windows 11 + Edge: offlineOnly=true uses Zira/David; offlineOnly=false ranks Natural en-IN Neerja/Prabhat first!
  assert.equal(vc.resolveStudyVoice(FIXTURES.windows_edge, "female", "en-IN", { offlineOnly: true }).voice.name, "Microsoft Zira - English (United States)");
  assert.equal(vc.resolveStudyVoice(FIXTURES.windows_edge, "male", "en-IN", { offlineOnly: true }).voice.name, "Microsoft David - English (United States)");
  assert.equal(vc.resolveStudyVoice(FIXTURES.windows_edge, "female", "en-IN", { offlineOnly: false }).voice.name, "Microsoft Neerja Online (Natural) - English (India)");
  assert.equal(vc.resolveStudyVoice(FIXTURES.windows_edge, "male", "en-IN", { offlineOnly: false }).voice.name, "Microsoft Prabhat Online (Natural) - English (India)");
  assert.equal(vc.resolveStudyVoice(FIXTURES.windows_edge, "female", "hi-IN", { offlineOnly: false }).voice.name, "Microsoft Swara Online (Natural) - Hindi (India)");

  // 4. Android Chrome: offlineOnly=true -> male voice not local -> pitch fallback 0.85 + notice
  const andMale = vc.resolveStudyVoice(FIXTURES.android_chrome, "male", "en-IN", { offlineOnly: true });
  assert.equal(andMale.usedPitchFallback, true);
  assert.equal(andMale.pitchMultiplier, 0.85);
  assert.match(andMale.warning, /No male voice is installed/);

  // 5. Linux Chrome: all voices online -> offlineOnly=true marks langMissing; offlineOnly=false chooses UK Female/Male + Hindi
  assert.equal(vc.resolveStudyVoice(FIXTURES.linux_chrome, "female", "en-US", { offlineOnly: true }).langMissing, true);
  assert.equal(vc.resolveStudyVoice(FIXTURES.linux_chrome, "female", "en-US", { offlineOnly: false }).voice.name, "Google UK English Female");
  assert.equal(vc.resolveStudyVoice(FIXTURES.linux_chrome, "male", "en-US", { offlineOnly: false }).voice.name, "Google UK English Male");

  // 6. Firefox Linux single robotic voice: Female shifts +1.15, Male shifts 0.85
  const ffF = vc.resolveStudyVoice(FIXTURES.firefox_linux_robotic, "female", "en-US", { offlineOnly: true });
  const ffM = vc.resolveStudyVoice(FIXTURES.firefox_linux_robotic, "male", "en-US", { offlineOnly: true });
  assert.equal(ffF.pitchMultiplier, 1.15);
  assert.equal(ffM.pitchMultiplier, 0.85);
  assert.equal(ffM.classified.quality, "robotic");

  // 7. Empty device -> langMissing=true
  assert.equal(vc.resolveStudyVoice(FIXTURES.empty_device, "female", "en-IN", { offlineOnly: true }).langMissing, true);
});

class FakeUtterance {
  constructor(text) {
    this.text = text;
    this.lang = "en-US";
    this.voice = null;
    this.rate = 1;
    this.pitch = 1;
    this.volume = 1;
    this.onboundary = null;
    this.onend = null;
    this.onerror = null;
  }
}

function makeFakeSynth(voices, options = {}) {
  let activeUtter = null;
  const spokenLog = [];
  const failFirstForText = new Set(options.failOnceTexts || []);
  const listeners = { voiceschanged: [] };

  const synth = {
    speaking: false,
    paused: false,
    getVoices: () => voices,
    addEventListener: (ev, fn) => {
      if (listeners[ev]) listeners[ev].push(fn);
    },
    removeEventListener: (ev, fn) => {
      if (listeners[ev]) listeners[ev] = listeners[ev].filter((f) => f !== fn);
    },
    emitVoicesChanged: (nextVoices) => {
      voices = nextVoices;
      listeners.voiceschanged.forEach((fn) => fn());
    },
    speak: (utter) => {
      activeUtter = utter;
      synth.speaking = true;
      synth.paused = false;
      spokenLog.push({ text: utter.text, lang: utter.lang, voice: utter.voice?.name, rate: utter.rate, pitch: utter.pitch, volume: utter.volume });
      if (failFirstForText.has(utter.text)) {
        failFirstForText.delete(utter.text);
        setTimeout(() => utter.onerror?.({ error: "synthesis-failed" }), 10);
        return;
      }
      if (options.autoFinish !== false) {
        setTimeout(() => {
          if (activeUtter === utter && synth.speaking) {
            utter.onboundary?.({ charIndex: 0, charLength: Math.min(4, utter.text.length) });
            synth.speaking = false;
            utter.onend?.();
          }
        }, 15);
      }
    },
    pause: () => {
      synth.paused = true;
    },
    resume: () => {
      synth.paused = false;
    },
    cancel: () => {
      const prev = activeUtter;
      activeUtter = null;
      synth.speaking = false;
      synth.paused = false;
      if (prev && options.fireCanceledError) {
        prev.onerror?.({ error: "canceled" });
      }
    },
    triggerError: (code) => {
      activeUtter?.onerror?.({ error: code });
    },
    get spokenLog() {
      return spokenLog;
    },
  };
  return synth;
}

test("discoverVoices supports Chrome lazy voiceschanged and Safari synchronous getVoices", async () => {
  const syncList = await tts.discoverVoices(makeFakeSynth(FIXTURES.macos));
  assert.equal(syncList.length, 5);

  const lazySynth = makeFakeSynth([]);
  setTimeout(() => lazySynth.emitVoicesChanged(FIXTURES.macos), 40);
  const lazyList = await tts.discoverVoices(lazySynth, { maxWaitMs: 500, pollMs: 25 });
  assert.equal(lazyList.length, 5);
});

test("TtsEngine queue order, Hindi voice choice, live param changes, pauseFallback, canceled error ignore, and synthesis-failed retry", async () => {
  const synth = makeFakeSynth(FIXTURES.macos, {
    failOnceTexts: ["Second"],
    fireCanceledError: true,
  });
  let rateVal = 1.0;
  let pitchVal = 1.0;
  const events = [];
  const player = tts.createPlayer({
    speechSynthesis: synth,
    SpeechSynthesisUtterance: FakeUtterance,
    VoiceCatalog: vc,
    pauseFallbackMode: true,
    getVoices: () => synth.getVoices(),
    getParams: () => ({ presetGender: "female", rate: rateVal, pitch: pitchVal, volume: 0.9, pauseScale: 0.1, offlineOnly: true }),
    onEvent: (ev) => events.push(ev),
  });

  const segs = [
    { id: "s0", spoken: "First", display: "First", lang: "en-IN", paraIndex: 0, pauseAfter_ms: 50 },
    { id: "s1", spoken: "नमस्ते", display: "नमस्ते", lang: "hi-IN", paraIndex: 0, pauseAfter_ms: 50 },
    { id: "s2", spoken: "Second", display: "Second", lang: "en-IN", paraIndex: 1, pauseAfter_ms: 50 },
  ];
  player.play(segs, 0);

  // Live speed & pitch update applies cleanly from next chunks!
  await new Promise((r) => setTimeout(r, 12));
  rateVal = 1.4;
  pitchVal = 1.1;

  await new Promise((r) => setTimeout(r, 260));

  assert.equal(events.filter((e) => e.type === "error").length, 0);
  assert.ok(events.some((e) => e.type === "retry" && e.reason === "synthesis-failed"));
  assert.ok(events.some((e) => e.type === "word_boundary"));
  // Verify Hindi segment picked Lekha, English segments picked Veena, and Second retried + got updated rate!
  assert.equal(synth.spokenLog[0].voice, "Veena");
  assert.equal(synth.spokenLog[1].voice, "Lekha");
  assert.equal(synth.spokenLog[1].rate, 1.4);
  assert.ok(synth.spokenLog.filter((x) => x.text === "Second").length === 2);

  // Pause & resume via cancel-respeak
  const synth2 = makeFakeSynth(FIXTURES.macos, { autoFinish: false, fireCanceledError: true });
  const p2 = tts.createPlayer({
    speechSynthesis: synth2,
    SpeechSynthesisUtterance: FakeUtterance,
    VoiceCatalog: vc,
    pauseFallbackMode: true,
    getVoices: () => synth2.getVoices(),
    getParams: () => ({ presetGender: "male", rate: 1, pitch: 1, volume: 1, pauseScale: 1, offlineOnly: true }),
  });
  p2.play([{ id: "a", spoken: "Hold steady", display: "Hold steady", lang: "en-IN", paraIndex: 0, pauseAfter_ms: 0 }], 0);
  assert.equal(p2.getState().state, "playing");
  p2.pause();
  assert.equal(p2.getState().state, "paused");
  p2.resume();
  assert.equal(p2.getState().state, "playing");
  assert.equal(synth2.spokenLog.length, 2);
  p2.stop();
});

test("TtsEngine sleep timer stops playback automatically", async () => {
  const synth = makeFakeSynth(FIXTURES.macos, { autoFinish: false });
  const evs = [];
  const p = tts.createPlayer({
    speechSynthesis: synth,
    SpeechSynthesisUtterance: FakeUtterance,
    VoiceCatalog: vc,
    getVoices: () => synth.getVoices(),
    onEvent: (e) => evs.push(e),
  });
  p.play([{ id: "x", spoken: "Long lecture", display: "Long lecture", lang: "en-IN", paraIndex: 0 }], 0);
  p.setSleepTimer(0.0008); // ~48ms
  await new Promise((r) => setTimeout(r, 90));
  assert.equal(p.getState().state, "idle");
  assert.ok(evs.some((e) => e.type === "sleep_timer_fired"));
});
