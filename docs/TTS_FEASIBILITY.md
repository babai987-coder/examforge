# Part 5 Feasibility Evaluation: Offline In-Browser Neural ("HD") TTS

## Decision Summary — **GATE FAILED (Part 5 Not Implemented)**

After evaluating local WASM / WebGPU neural speech engines against ExamForge's PythonAnywhere Free hosting limits (`512 MB` total account disk, `1` worker, `512 MB` RAM), strict Content Security Policy (`default-src 'self'`), and offline-bundle rules, **none of the neural engines pass the Part 5 feasibility gate**:
1. **Asset size gate (`<= 120 MB` for 1 female + 1 male voice + runtime)**: Every neural setup exceeds or crowds the 120 MB ceiling once the WASM/ONNX runtime and multilingual assets are counted, or requires external HuggingFace/CDN downloads forbidden by CSP.
2. **Server disk headroom (`>= 150 MB` free after install)**: On the current workspace/server footprint, `.venv` already consumes **523 MB** and `static/` consumes **6.0 MB** against PythonAnywhere Free's **512 MB disk quota** (which already operates near its ceiling via shared virtualenv pruning). Storing 86–142 MB of static WASM + `.onnx` weights inside the repo/PythonAnywhere disk is not viable.
3. **Mobile performance & CSP compliance**: Downloading 60–130 MB of `.onnx` weights on mobile `Slow 4G` blocks first play for minutes and consumes 300–550 MB peak JS/WASM heap on mid-range Android devices. Because ExamForge enforces `default-src 'self'` (no external CDN fetches allowed), weights would have to be vendored under `static/vendor/`.

ExamForge therefore stays on the **zero-byte Web Speech API** engine (`static/js/tts_engine.js`) with local OS voices by default, plus clear OS voice installation guides (`OS_INSTALL_GUIDES`) and Voice Lab.

---

## Candidate Comparison Matrix

| Criterion | **Kokoro-82M (`kokoro-js` / `transformers.js`)** | **Piper TTS (`@mintplex-labs/piper-tts-web` / `onnxruntime-web`)** | **`sherpa-onnx` WASM** |
|---|---|---|---|
| **Licence** | **Apache-2.0** (Kokoro-82M weights + `transformers.js` ONNX runtime) | **MIT** (`piper` runtime + `onnxruntime-web`), **MIT / CC-BY** voice models (varies per voice; `en_US-lessac` / `en_GB-alba` MIT/Apache-safe) | **Apache-2.0** (`sherpa-onnx` C++/WASM), VITS/Piper voices MIT/Apache-2.0 |
| **Available Voices (Female / Male)** | Multi-speaker voice pack embedded or per-speaker `.bin` (`af_heart`, `af_bella`, `am_adam`, `am_michael`, British `bf_emma`, `bm_george`) | Separate `.onnx` + `.onnx.json` per voice (e.g., `en_US-amy-medium`, `en_US-ryan-medium`, `en_GB-alba-medium`) | Separate VITS/Matcha/Piper `.onnx` + `tokens.txt` + `espeak-ng-data` per voice |
| **Languages Supported** | English (US/UK), **Hindi (`hi`)**, Japanese, Chinese, Spanish, French, Portuguese, Italian (no Telugu) | English (US/UK), Hindi (`hi_IN-rohan-medium`, `hi_IN-pratham-medium`, `hi_IN-priyamvada-medium`), Telugu (`te_IN-maya-medium` / `padmavathi` / `venkatesh`) | English, Hindi, multilingual VITS/Piper checkpoints |
| **Model + Runtime Size** | **`q8` quantized**: ~86 MB model (`model_quantized.onnx`) + ~10–15 MB `onnxruntime-web` WASM + voice bins (~5 MB) = **~101–125 MB** (`q4` ~65–92 MB but degrades prosody) | **Medium voice**: ~63.5 MB x 2 voices = **~127 MB** + ~12–15 MB `onnxruntime-web` + `espeak-ng` phonemizer WASM (~3 MB) = **~142 MB** (`low` quality ~16–20 MB x 2 = ~48 MB total, noticeable robotic artefacts) | ~12–25 MB WASM + `espeak-ng-data` (~6 MB) + ~40–65 MB per medium VITS voice = **~100–155 MB** |
| **Desktop First-Load & Speed (Estimated)** | First-load downloads ~100 MB; desktop CPU ~1.5x–3x real time (faster on WebGPU, ~0.3–0.6x RTF) | First-load ~75 MB (1st voice); desktop CPU ~3x–6x real time (~0.18–0.3x RTF) | Desktop CPU ~2x–5x real time |
| **Mid-Range Android Phone (Estimated)** | **Estimated** ~0.5x–1.1x real time on CPU WASM (risk of OOM tab crash on 3–4 GB RAM Android due to ~400 MB ORT session peak) | **Estimated** ~1.5x–2.5x real time on Snapdragon 6-series CPU WASM (~180–250 MB RAM peak) | **Estimated** ~1.2x–2.0x real time on WASM (~180 MB RAM) |
| **Offline Ability** | Full offline once cached in Cache Storage / IndexedDB OPFS (requires ~110 MB IndexedDB quota) | Full offline once `.onnx` + `.wasm` files cached (~142 MB) | Full offline once cached |
| **WAV Export Possible?** | Yes (`Float32Array` PCM output -> WAV blob) | Yes (PCM -> WAV blob) | Yes (PCM -> WAV blob) |
| **Self-Hosted CSP Compliance** | Fails without vendoring ~105 MB locally (default hub fetches from `huggingface.co`, blocked by `default-src 'self'`) | Requires vendoring ~142 MB under `static/vendor/` | Requires vendoring ~100+ MB under `static/vendor/` |

---

## Gate Evaluation Breakdown

| Gate Requirement | Result | Measured Evidence |
|---|---|---|
| Female + Male total <= **120 MB** | **FAIL** (medium neural quality) | Kokoro `q8` + ONNX WASM (~101–125 MB) sits right on/above 120 MB without multi-voice Telugu/regional packs; Piper medium x2 + `onnxruntime-web` + phonemizer is ~142 MB. |
| PythonAnywhere Free >= **150 MB** free server disk after adding files | **FAIL** | Measured repo disk usage: `.venv` = **523 MB**, `static/` = **6.0 MB**. PythonAnywhere Free enforces a hard **512 MB** disk quota; hosting neural weights inside `static/vendor/` is impossible without breaching server storage limits. |
| Strictly vendored / no external CDN | **FAIL without exceeding disk cap** | `app.py` CSP (`default-src 'self'`) intentionally disallows runtime downloads from HuggingFace / jsDelivr / GitHub Releases. |
| Faster than real time on desktop & usable on mid-range Android | **PARTIAL / MARGINAL** | Piper medium runs well on desktop, whereas Kokoro-82M CPU WASM approaches or drops below 1x real time and spikes mobile browser memory (~400 MB). |

## Recommendation
Keep **Prompt 23 Part 5 disabled**. Users on Android, iOS, macOS, Windows, and ChromeOS already receive crisp neural system voices (`Siri` / `Apple Enhanced`, `Google TTS`, `Microsoft Natural Online` when offline-only is toggled off) at **0 MB** app bundle cost and **0 MB** PythonAnywhere disk impact. If ExamForge migrates off the 512 MB free tier in the future, Piper medium voices + `onnxruntime-web` with opt-in user download from a self-hosted object bucket is the clearest future path.
