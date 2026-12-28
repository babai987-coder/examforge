# Third-Party Libraries & Notices

ExamForge vendors all frontend assets locally under `static/vendor/` with zero runtime CDNs.

| Package | Version | License | Purpose in ExamForge | Source / Location |
|---|---|---|---|---|
| **Vue 3** (`vue.global.prod.js`) | 3.x | MIT | Reactive UI framework | `static/vendor/vue.global.prod.js` |
| **Vue Router 4** (`vue-router.global.prod.js`) | 4.x | MIT | Client hash routing | `static/vendor/vue-router.global.prod.js` |
| **Bootstrap + Bootstrap Icons** | 5.x / 1.x | MIT | Layout grid, utility classes, icons (`bi-*`) | `static/vendor/bootstrap*` |
| **marked** | 12.x / 15.x | MIT | Markdown lexer/parser for `<ef-rich>`, Notes -> PDF, and Listen (`speech_pipeline.js`) | `static/vendor/marked.min.js` |
| **DOMPurify** | 3.x | Apache-2.0 / MPL-2.0 | HTML & SVG XSS sanitization | `static/vendor/purify.min.js` |
| **KaTeX + auto-render** | 0.16.x | MIT | LaTeX math typesetting | `static/vendor/katex*` |
| **Chart.js** | 4.x | MIT | Interactive charts in `<ef-rich>` and Arena Deep Analysis | `static/vendor/chart.umd.min.js` |
| **highlight.js** | 11.x | BSD-3-Clause | Code syntax highlighting (lazy-loaded) | `static/vendor/highlight*` |
| **Mermaid** | 10.x / 11.x | MIT | Diagrams rendered with `securityLevel: 'strict'` (lazy-loaded) | `static/vendor/mermaid.min.js` |
| **canvas-confetti** | 1.x | ISC | Reduced-motion-safe celebration trigger | `static/vendor/confetti.browser.min.js` |
| **axe-core** (dev/test via `axe-playwright-python`) | 4.x | MPL-2.0 | Automated WCAG accessibility auditing in Playwright tests | Test dependency only (`pyproject.toml` / dev venv) |

## Evaluated (Not Vendored — Part 5 Feasibility Gate Failed)
See [`docs/TTS_FEASIBILITY.md`](TTS_FEASIBILITY.md) for the full licensing and size audit:
- **Kokoro-82M / `kokoro-js`** (Apache-2.0) — Not vendored (~101–125 MB quantized + ORT WASM; breaches 512 MB PythonAnywhere disk limit).
- **Piper TTS (`@mintplex-labs/piper-tts-web` + `onnxruntime-web`)** (MITRuntime; MIT/CC-BY voices) — Not vendored (~142 MB for Female + Male medium voices + WASM; breaches disk and 120 MB asset gate).
- **`sherpa-onnx` WASM** (Apache-2.0) — Not vendored (~100–155 MB WASM + models).
