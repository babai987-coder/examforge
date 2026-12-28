/* Voice Catalog, Classification Rules, Offline Privacy & Fallback Resolver for ExamForge Listen */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root && typeof root === "object") {
    root.VoiceCatalog = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  // Editable pattern table: gender ('female'|'male') + base quality hint.
  // Never guesses gender when a voice name lacks a recognized gender signal.
  const VOICE_CLASSIFICATION_RULES = [
    // Explicit keywords
    { re: /\bfemale\b|\bwoman\b/i, gender: "female", qualityHint: null },
    { re: /\bmale\b|\bman\b/i, gender: "male", qualityHint: null },

    // macOS / iOS known voices
    { re: /\b(samantha|karen|moira|tessa|veena|lekha|vani|shruti|nicky|ava|allison|susan|victoria|kate|serena|fiona|tessa|kathy|alice|amelie|anna|helena|petra|yuna|kyoko|ting-ting|sin-ji|mei-jia|sara|nora|zoe)\b/i, gender: "female", qualityHint: "enhanced" },
    { re: /\b(alex|daniel|rishi|fred|oliver|arthur|aaron|thomas|luca|jorge|diego|carlos|nicolas|martin|markus|yannick|lee|xander|maged)\b/i, gender: "male", qualityHint: "enhanced" },

    // Windows / Microsoft Edge Neural & Desktop voices
    { re: /\b(zira|aria|jenny|sonia|neerja|libby|natasha|hazel|susan|eva|heera|kalpana|swara|nanami|xiaoxiao|clara|salma)\b/i, gender: "female", qualityHint: null },
    { re: /\b(david|mark|guy|ryan|prabhat|madhur|george|james|christopher|eric|steffan|hemant|ravi|liam|william|keita|yunxi)\b/i, gender: "male", qualityHint: null },

    // Android Chrome Google speech-services voice codes (curated known locales)
    { re: /\ben-in-x-(?:ena|enc|end)\b/i, gender: "female", qualityHint: null },
    { re: /\ben-in-x-(?:ene|ahp)\b/i, gender: "male", qualityHint: null },
    { re: /\ben-us-x-(?:sfg|tpf|iob|iom|iol|sfi)\b/i, gender: "female", qualityHint: null },
    { re: /\ben-us-x-(?:tpd|iol|iom)\b/i, gender: "male", qualityHint: null },
    { re: /\bhi-in-x-(?:hia|hic|hid)\b/i, gender: "female", qualityHint: null },
    { re: /\bhi-in-x-(?:hib|hie)\b/i, gender: "male", qualityHint: null },
    { re: /\bte-in-x-(?:tef|tea)\b/i, gender: "female", qualityHint: null },
    { re: /\bte-in-x-(?:tem|teb)\b/i, gender: "male", qualityHint: null },
  ];

  const OS_INSTALL_GUIDES = [
    { os: "macOS", steps: "System Settings -> Accessibility -> Spoken Content -> System Voice -> Manage Voices -> download Rishi (en-IN), Daniel (en-GB), or Lekha (hi-IN)." },
    { os: "iOS / iPadOS", steps: "Settings -> Accessibility -> Spoken Content -> Voices -> choose English (India) / Hindi -> download Enhanced voices." },
    { os: "Windows 11", steps: "Settings -> Time & language -> Speech -> Add voices (or use Microsoft Edge for Natural voices like Neerja and Prabhat)." },
    { os: "Android", steps: "Settings -> System -> Languages & input -> Text-to-speech output -> Speech Services by Google gear -> Install voice data." },
    { os: "Chromebook", steps: "Settings -> Accessibility -> Text-to-Speech -> ChromeOS TTS / Speech engine voice settings." },
  ];

  function classifyVoice(voice, customRules = VOICE_CLASSIFICATION_RULES) {
    const name = String(voice?.name || "");
    const uri = String(voice?.voiceURI || voice?.voiceUri || "");
    const combined = `${name} ${uri}`;
    let gender = "unknown";
    let matchedRuleHint = null;

    for (const rule of customRules) {
      if (rule.re.test(combined)) {
        gender = rule.gender;
        matchedRuleHint = rule.qualityHint || null;
        break;
      }
    }

    const low = combined.toLowerCase();
    let quality = "standard";
    let tier = 1;
    if (/\b(natural|neural|online\s*\(natural\)|wavenet|studio)\b/.test(low)) {
      quality = "natural";
      tier = 3;
    } else if (/\b(enhanced|premium|siri)\b/.test(low)) {
      quality = "enhanced";
      tier = 2.5;
    } else if (matchedRuleHint === "enhanced") {
      quality = "enhanced";
      tier = 2;
    } else if (/\b(espeak|robot|festival|mbrola|compact)\b/.test(low)) {
      quality = "robotic";
      tier = 0;
    }

    const isLocal = voice?.localService !== false;
    return {
      name,
      lang: normalizeLangTag(voice?.lang || "en-US"),
      voiceURI: uri || name,
      localService: isLocal,
      default: Boolean(voice?.default),
      gender,
      quality,
      tier,
      raw: voice,
    };
  }

  function normalizeLangTag(rawLang) {
    const s = String(rawLang || "").trim().replace(/_/g, "-");
    if (!s) return "en-US";
    const parts = s.split("-");
    if (parts.length >= 2) {
      return `${parts[0].toLowerCase()}-${parts[1].toUpperCase()}`;
    }
    return parts[0].toLowerCase();
  }

  function langMatchScore(voiceLangRaw, targetLangRaw) {
    const v = normalizeLangTag(voiceLangRaw).toLowerCase();
    const t = normalizeLangTag(targetLangRaw).toLowerCase();
    const vBase = v.split("-")[0];
    const tBase = t.split("-")[0];
    if (vBase !== tBase) return 0;

    if (tBase === "en") {
      if (v === t) return 10;
      if (v === "en-in") return 8;
      if (v === "en-gb") return 6;
      if (v === "en-us") return 5;
      return 3;
    }
    if (v === t) return 10;
    return 6;
  }

  function sortCandidates(list, targetLang) {
    return [...list].sort((a, b) => {
      // Quality tier highest first (natural/neural -> local enhanced -> default -> robotic)
      if (b.tier !== a.tier) return b.tier - a.tier;
      // Preferred locale ranking
      const la = langMatchScore(a.lang, targetLang);
      const lb = langMatchScore(b.lang, targetLang);
      if (lb !== la) return lb - la;
      // Local voices preferred over online when tiers tie
      if (a.localService !== b.localService) return a.localService ? -1 : 1;
      if (a.default !== b.default) return a.default ? -1 : 1;
      return a.name.localeCompare(b.name);
    });
  }

  function resolveStudyVoice(rawVoices, presetGender = "female", targetLang = "en-IN", opts = {}) {
    const offlineOnly = opts.offlineOnly !== false;
    const classified = (rawVoices || []).map((v) => classifyVoice(v));
    const allowed = offlineOnly ? classified.filter((v) => v.localService !== false) : classified;

    if (!classified.length) {
      return {
        voice: null,
        classified: null,
        langMissing: true,
        usedPitchFallback: false,
        pitchMultiplier: 1.0,
        warning: "No speech voices are installed on this device.",
        installGuides: OS_INSTALL_GUIDES,
      };
    }

    const langMatches = allowed.filter((v) => langMatchScore(v.lang, targetLang) > 0);
    const tNorm = normalizeLangTag(targetLang);

    if (!langMatches.length) {
      const anyLangInstalled = classified.some((v) => langMatchScore(v.lang, targetLang) > 0);
      return {
        voice: null,
        classified: null,
        langMissing: true,
        blockedByOfflineOnly: Boolean(offlineOnly && anyLangInstalled),
        usedPitchFallback: false,
        pitchMultiplier: 1.0,
        warning:
          offlineOnly && anyLangInstalled
            ? `Only online voices exist on this device for ${tNorm}; disable 'Offline voices only' or skip.`
            : `No voice is installed on this device for ${tNorm}.`,
        installGuides: OS_INSTALL_GUIDES,
      };
    }

    const genderDesired = presetGender === "male" ? "male" : "female";
    const genderMatches = langMatches.filter((v) => v.gender === genderDesired);

    if (genderMatches.length) {
      const best = sortCandidates(genderMatches, targetLang)[0];
      return {
        voice: best.raw || best,
        classified: best,
        langMissing: false,
        usedPitchFallback: false,
        pitchMultiplier: 1.0,
        warning: "",
        installGuides: OS_INSTALL_GUIDES,
      };
    }

    // Gender missing -> best available voice in language + pitch shift
    const fallbackBest = sortCandidates(langMatches, targetLang)[0];
    const pitchOffset = genderDesired === "male" ? 0.85 : 1.15;
    return {
      voice: fallbackBest.raw || fallbackBest,
      classified: fallbackBest,
      langMissing: false,
      usedPitchFallback: true,
      pitchMultiplier: pitchOffset,
      warning: `No ${genderDesired} voice is installed on this device; using a pitch-adjusted voice`,
      installGuides: OS_INSTALL_GUIDES,
    };
  }

  function buildVoiceReport(rawVoices, envInfo = {}) {
    const classified = (rawVoices || []).map((v) => {
      const c = classifyVoice(v);
      return {
        name: c.name,
        lang: c.lang,
        voiceURI: c.voiceURI,
        localService: c.localService,
        default: c.default,
        gender: c.gender,
        quality: c.quality,
        tier: c.tier,
      };
    });
    return {
      generated_at: new Date().toISOString(),
      user_agent: String(envInfo.userAgent || (typeof navigator !== "undefined" ? navigator.userAgent : "")),
      platform: String(envInfo.platform || (typeof navigator !== "undefined" ? navigator.platform : "")),
      voice_count: classified.length,
      voices: classified,
    };
  }

  return {
    VOICE_CLASSIFICATION_RULES,
    OS_INSTALL_GUIDES,
    classifyVoice,
    normalizeLangTag,
    langMatchScore,
    resolveStudyVoice,
    buildVoiceReport,
  };
});
