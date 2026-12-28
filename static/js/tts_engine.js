/* Web Speech API Playback Queue Engine with Cross-Browser Workarounds & Wake Lock */
(function (root, factory) {
  "use strict";
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root && typeof root === "object") {
    root.TtsEngine = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  function discoverVoices(synth, options = {}) {
    const maxWaitMs = Number(options.maxWaitMs ?? 1500);
    const pollMs = Number(options.pollMs ?? 200);
    return new Promise((resolve) => {
      if (!synth || typeof synth.getVoices !== "function") {
        resolve([]);
        return;
      }
      const syncList = synth.getVoices() || [];
      if (syncList.length > 0) {
        resolve(syncList);
        return;
      }
      let settled = false;
      let timer = null;
      let poll = null;

      const finish = (list) => {
        if (settled) return;
        settled = true;
        if (timer) clearTimeout(timer);
        if (poll) clearInterval(poll);
        if (typeof synth.removeEventListener === "function") {
          try { synth.removeEventListener("voiceschanged", onChanged); } catch (_) {}
        }
        resolve(Array.isArray(list) ? list : []);
      };

      const onChanged = () => {
        const next = synth.getVoices() || [];
        if (next.length > 0) finish(next);
      };

      if (typeof synth.addEventListener === "function") {
        try { synth.addEventListener("voiceschanged", onChanged); } catch (_) {}
      } else if ("onvoiceschanged" in synth) {
        const prev = synth.onvoiceschanged;
        synth.onvoiceschanged = () => {
          if (typeof prev === "function") try { prev(); } catch (_) {}
          onChanged();
        };
      }

      poll = setInterval(() => {
        const cur = synth.getVoices() || [];
        if (cur.length > 0) finish(cur);
      }, pollMs);

      timer = setTimeout(() => {
        finish(synth.getVoices() || []);
      }, maxWaitMs);
    });
  }

  function createPlayer(deps = {}) {
    const synth = deps.speechSynthesis || (typeof window !== "undefined" ? window.speechSynthesis : null);
    const UtteranceCtor = deps.SpeechSynthesisUtterance || (typeof window !== "undefined" ? window.SpeechSynthesisUtterance : null);
    const catalog = deps.VoiceCatalog || (typeof root !== "undefined" ? root.VoiceCatalog : null);
    const nav = deps.navigator || (typeof navigator !== "undefined" ? navigator : null);

    let queue = [];
    let currentIndex = 0;
    let state = "idle"; // 'idle' | 'playing' | 'paused'
    let repeatMode = "off"; // 'off' | 'sentence' | 'all'
    let missingLangPolicy = "skip"; // 'skip' | 'fallback_english'
    let pauseFallbackMode = Boolean(deps.pauseFallbackMode);
    let getParamsFn = deps.getParams || (() => ({ presetGender: "female", rate: 1, pitch: 1, volume: 1, pauseScale: 1, offlineOnly: true }));
    let getVoicesFn = deps.getVoices || (() => (synth && synth.getVoices ? synth.getVoices() : []));
    let onEvent = deps.onEvent || (() => {});

    let pauseTimer = null;
    let keepAliveTimer = null;
    let sleepTimer = null;
    let sleepUntilEndOfText = false;
    let sleepEndTs = 0;
    let wakeLockSentinel = null;
    let retryUsedForChunk = false;
    let playSessionToken = 0;

    function emit(type, payload = {}) {
      try {
        onEvent({ type, state, index: currentIndex, total: queue.length, ...payload });
      } catch (_) {}
    }

    async function acquireWakeLock() {
      try {
        if (nav?.wakeLock && typeof nav.wakeLock.request === "function" && !wakeLockSentinel) {
          wakeLockSentinel = await nav.wakeLock.request("screen");
        }
      } catch (_) {}
    }

    async function releaseWakeLock() {
      try {
        if (wakeLockSentinel && typeof wakeLockSentinel.release === "function") {
          await wakeLockSentinel.release();
        }
      } catch (_) {}
      wakeLockSentinel = null;
    }

    function updateMediaSession(activeState, seg) {
      try {
        if (!nav?.mediaSession) return;
        if (typeof root?.MediaMetadata === "function" && seg) {
          nav.mediaSession.metadata = new root.MediaMetadata({
            title: seg.display?.slice(0, 80) || "ExamForge Listen",
            artist: "ExamForge Study Voice",
            album: "Listen Studio",
          });
        }
        nav.mediaSession.playbackState = activeState === "playing" ? "playing" : activeState === "paused" ? "paused" : "none";
        if (typeof nav.mediaSession.setActionHandler === "function") {
          nav.mediaSession.setActionHandler("play", () => resume());
          nav.mediaSession.setActionHandler("pause", () => pause());
          nav.mediaSession.setActionHandler("previoustrack", () => prevSentence());
          nav.mediaSession.setActionHandler("nexttrack", () => nextSentence());
          nav.mediaSession.setActionHandler("stop", () => stop());
        }
      } catch (_) {}
    }

    function clearStepTimers() {
      if (pauseTimer) { clearTimeout(pauseTimer); pauseTimer = null; }
      if (keepAliveTimer) { clearInterval(keepAliveTimer); keepAliveTimer = null; }
    }

    function clearSleepTimer() {
      if (sleepTimer) { clearTimeout(sleepTimer); sleepTimer = null; }
      sleepUntilEndOfText = false;
      sleepEndTs = 0;
    }

    function startKeepAlive() {
      if (keepAliveTimer) clearInterval(keepAliveTimer);
      // Guard Chrome's ~15s cutoff on long utterances by nudging active synthesis gently
      keepAliveTimer = setInterval(() => {
        if (state !== "playing" || !synth) return;
        try {
          if (synth.speaking && !synth.paused && typeof synth.pause === "function" && typeof synth.resume === "function") {
            synth.pause();
            synth.resume();
          }
        } catch (_) {}
      }, 11500);
    }

    function setQueue(segments) {
      queue = Array.isArray(segments) ? segments : [];
      if (currentIndex >= queue.length) currentIndex = 0;
      emit("queue_updated", { total: queue.length });
    }

    function setRepeatMode(mode) {
      repeatMode = ["off", "sentence", "all"].includes(mode) ? mode : "off";
      emit("repeat_changed", { repeatMode });
    }

    function setMissingLangPolicy(policy) {
      missingLangPolicy = policy === "fallback_english" ? "fallback_english" : "skip";
    }

    function setSleepTimer(option /* null | number (minutes) | 'end_of_text' */) {
      clearSleepTimer();
      if (!option) {
        emit("sleep_timer", { mode: null, remainingMs: 0 });
        return;
      }
      if (option === "end_of_text") {
        sleepUntilEndOfText = true;
        emit("sleep_timer", { mode: "end_of_text", remainingMs: 0 });
        return;
      }
      const mins = Number(option);
      if (!Number.isFinite(mins) || mins <= 0) return;
      const ms = Math.round(mins * 60 * 1000);
      sleepEndTs = Date.now() + ms;
      sleepTimer = setTimeout(() => {
        emit("sleep_timer_fired", { minutes: mins });
        stop("sleep_timer");
      }, ms);
      emit("sleep_timer", { mode: mins, remainingMs: ms });
    }

    function _speakCurrentChunk(token) {
      if (token !== playSessionToken || state !== "playing") return;
      if (!queue.length) {
        stop("empty");
        return;
      }
      if (currentIndex < 0) currentIndex = 0;
      if (currentIndex >= queue.length) {
        if (repeatMode === "all" && !sleepUntilEndOfText) {
          currentIndex = 0;
        } else {
          stop("completed");
          return;
        }
      }

      const seg = queue[currentIndex];
      const params = getParamsFn() || {};
      const allVoices = getVoicesFn() || [];
      let resolved = catalog
        ? catalog.resolveStudyVoice(allVoices, params.presetGender || "female", seg.lang || "en-IN", {
            offlineOnly: params.offlineOnly !== false,
          })
        : { voice: allVoices[0] || null, langMissing: false, usedPitchFallback: false, pitchMultiplier: 1.0, warning: "" };

      if (resolved.langMissing && seg.lang && !seg.lang.startsWith("en")) {
        if (missingLangPolicy === "fallback_english" && catalog) {
          resolved = catalog.resolveStudyVoice(allVoices, params.presetGender || "female", "en-IN", {
            offlineOnly: params.offlineOnly !== false,
          });
          emit("lang_warning", { lang: seg.lang, action: "fallback_english", warning: `No ${seg.lang} voice installed; reading with English voice.` });
        } else {
          emit("lang_warning", { lang: seg.lang, action: "skip", warning: resolved.warning });
          currentIndex += 1;
          _speakCurrentChunk(token);
          return;
        }
      } else if (resolved.warning) {
        emit("voice_notice", { warning: resolved.warning, usedPitchFallback: resolved.usedPitchFallback });
      }

      if (!synth || !UtteranceCtor) {
        emit("error", { code: "unsupported", message: "Browser speech synthesis is unavailable." });
        stop("unsupported");
        return;
      }

      const utter = new UtteranceCtor(seg.spoken);
      utter.lang = resolved.classified?.lang || seg.lang || "en-IN";
      if (resolved.voice && typeof resolved.voice === "object" && ("voiceURI" in resolved.voice || "name" in resolved.voice)) {
        utter.voice = resolved.voice;
      }
      const baseRate = Number(params.rate ?? 1.0);
      const basePitch = Number(params.pitch ?? 1.0);
      const baseVol = Number(params.volume ?? 1.0);
      utter.rate = Math.max(0.5, Math.min(2.0, baseRate));
      utter.pitch = Math.max(0.5, Math.min(2.0, Math.round(basePitch * Number(resolved.pitchMultiplier || 1.0) * 100) / 100));
      utter.volume = Math.max(0, Math.min(1, baseVol));

      emit("segment_start", { segment: seg, index: currentIndex, resolved });
      updateMediaSession("playing", seg);

      utter.onboundary = (ev) => {
        if (token !== playSessionToken || state !== "playing") return;
        emit("word_boundary", {
          index: currentIndex,
          charIndex: Number(ev?.charIndex ?? 0),
          charLength: Number(ev?.charLength ?? 0),
        });
      };

      utter.onend = () => {
        if (token !== playSessionToken || state !== "playing") return;
        retryUsedForChunk = false;
        emit("segment_end", { segment: seg, index: currentIndex });
        const pauseScale = Number(params.pauseScale ?? 1.0);
        const waitMs = Math.max(0, Math.round(Number(seg.pauseAfter_ms || 180) * pauseScale));
        const advance = () => {
          if (token !== playSessionToken || state !== "playing") return;
          if (repeatMode === "sentence") {
            _speakCurrentChunk(token);
          } else {
            currentIndex += 1;
            _speakCurrentChunk(token);
          }
        };
        if (waitMs > 0) {
          pauseTimer = setTimeout(advance, waitMs);
        } else {
          advance();
        }
      };

      utter.onerror = (ev) => {
        if (token !== playSessionToken) return;
        const errCode = String(ev?.error || "unknown");
        // Ignore expected cancel/interrupt notifications caused by seek, skip, or stop
        if (errCode === "canceled" || errCode === "interrupted") {
          return;
        }
        if (errCode === "synthesis-failed" && !retryUsedForChunk) {
          retryUsedForChunk = true;
          emit("retry", { index: currentIndex, reason: "synthesis-failed" });
          pauseTimer = setTimeout(() => _speakCurrentChunk(token), 80);
          return;
        }
        if (errCode === "not-allowed") {
          emit("error", { code: "not-allowed", message: "Tap Play directly to start speech playback (browser autoplay policy)." });
          stop("not-allowed");
          return;
        }
        emit("error", { code: errCode, message: `Speech playback error: ${errCode}` });
        stop(errCode);
      };

      try {
        synth.speak(utter);
      } catch (err) {
        emit("error", { code: "speak_threw", message: err?.message || "Speech failed to start." });
        stop("speak_threw");
      }
    }

    function play(segmentsArg, startIdx) {
      if (Array.isArray(segmentsArg)) {
        queue = segmentsArg;
      }
      if (!queue.length) return;
      if (typeof startIdx === "number" && startIdx >= 0 && startIdx < queue.length) {
        currentIndex = startIdx;
      }
      clearStepTimers();
      playSessionToken += 1;
      retryUsedForChunk = false;
      try { synth?.cancel(); } catch (_) {}
      state = "playing";
      acquireWakeLock();
      startKeepAlive();
      emit("state_change", { state: "playing" });
      _speakCurrentChunk(playSessionToken);
    }

    function pause() {
      if (state !== "playing") return;
      clearStepTimers();
      state = "paused";
      if (pauseFallbackMode) {
        playSessionToken += 1;
        try { synth?.cancel(); } catch (_) {}
      } else {
        try { synth?.pause(); } catch (_) {
          pauseFallbackMode = true;
          playSessionToken += 1;
          try { synth?.cancel(); } catch (_2) {}
        }
      }
      releaseWakeLock();
      updateMediaSession("paused", queue[currentIndex]);
      emit("state_change", { state: "paused" });
    }

    function resume() {
      if (state !== "paused") return;
      state = "playing";
      acquireWakeLock();
      startKeepAlive();
      emit("state_change", { state: "playing" });
      if (!pauseFallbackMode && synth?.paused) {
        try {
          synth.resume();
          updateMediaSession("playing", queue[currentIndex]);
          return;
        } catch (_) {}
      }
      // Reliable fallback: re-speak current chunk cleanly
      playSessionToken += 1;
      try { synth?.cancel(); } catch (_) {}
      _speakCurrentChunk(playSessionToken);
    }

    function stop(reason = "user") {
      clearStepTimers();
      clearSleepTimer();
      playSessionToken += 1;
      state = "idle";
      retryUsedForChunk = false;
      try { synth?.cancel(); } catch (_) {}
      releaseWakeLock();
      updateMediaSession("none", null);
      if (reason === "completed") currentIndex = 0;
      emit("state_change", { state: "idle", reason });
    }

    function seek(idx) {
      if (!queue.length) return;
      const clamped = Math.max(0, Math.min(queue.length - 1, Number(idx) || 0));
      currentIndex = clamped;
      emit("seek", { index: clamped });
      if (state === "playing") {
        play(queue, clamped);
      } else if (state === "paused") {
        playSessionToken += 1;
        try { synth?.cancel(); } catch (_) {}
        emit("segment_start", { segment: queue[clamped], index: clamped });
      }
    }

    function prevSentence() {
      seek(Math.max(0, currentIndex - 1));
    }

    function nextSentence() {
      if (!queue.length) return;
      seek(Math.min(queue.length - 1, currentIndex + 1));
    }

    function prevParagraph() {
      if (!queue.length) return;
      const curPara = queue[currentIndex]?.paraIndex ?? 0;
      let target = currentIndex - 1;
      while (target > 0 && queue[target].paraIndex === curPara) target -= 1;
      const destPara = queue[Math.max(0, target)]?.paraIndex ?? 0;
      while (target > 0 && queue[target - 1].paraIndex === destPara) target -= 1;
      seek(Math.max(0, target));
    }

    function nextParagraph() {
      if (!queue.length) return;
      const curPara = queue[currentIndex]?.paraIndex ?? 0;
      let target = currentIndex + 1;
      while (target < queue.length && queue[target].paraIndex === curPara) target += 1;
      if (target < queue.length) seek(target);
    }

    function getState() {
      return {
        state,
        index: currentIndex,
        total: queue.length,
        repeatMode,
        sleepUntilEndOfText,
        sleepRemainingMs: sleepEndTs ? Math.max(0, sleepEndTs - Date.now()) : 0,
      };
    }

    return {
      setQueue,
      setRepeatMode,
      setMissingLangPolicy,
      setSleepTimer,
      play,
      pause,
      resume,
      stop,
      seek,
      prevSentence,
      nextSentence,
      prevParagraph,
      nextParagraph,
      getState,
    };
  }

  return {
    discoverVoices,
    createPlayer,
  };
});
