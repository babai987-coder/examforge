# ExamForge

A calm, student-friendly mock-test platform & study companion that extracts MCQs from PDFs or Markdown, lets you review & fix them side-by-side, runs timed exams with autosave, grades against uploaded answer keys & solutions PDFs, builds a spaced-repetition Error Analysis notebook, includes private daily planning in **My Arena**, and turns Markdown notes into print-ready PDFs via **Notes -> PDF**.

## Setup & Installation

1. Create and activate a Python 3.11+ virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   *(Optional for scanned PDFs: ensure `tesseract` is installed on your system, e.g. `brew install tesseract` on macOS.)*

3. Run the application (production WSGI server via Waitress):
   ```bash
   waitress-serve --host=127.0.0.1 --port=5050 --call app:create_app
   ```
   Or for local development:
   ```bash
   python app.py
   ```
   Open [http://127.0.0.1:5050](http://127.0.0.1:5050) in your browser. A 20-question demo exam and sample attempt are seeded automatically on first run.

## Running Quality Checks

```bash
python run_checks.py
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | *(required)* | Strong random Flask session key |
| `INVITE_CODE` | *(auto-generated)* | Sign-up invite code for new accounts |
| `ADMIN_USERNAME` | `admin` | Username auto-promoted to Admin on sign-up |
| `PERSISTENT_DIR` | `instance` | Persistent data folder for DB, uploads, cache, backups, logs |
| `DATABASE_URL` | *(empty = SQLite)* | Optional SQLAlchemy DB URL |
| `SQLITE_JOURNAL_MODE` | `WAL` | SQLite journal mode (`WAL` locally; `DELETE` on PythonAnywhere NFS) |
| `UPLOAD_DIR` | `instance/uploads` | Override path for uploaded PDFs and page images |
| `MAX_UPLOAD_MB` | `25` | Single-upload size limit (MB) |
| `STORAGE_QUOTA_MB` | `200` | Per-user upload storage limit (MB) |
| `MAX_TOTAL_STORAGE_MB` | `450` | Server-wide upload cap across all users; warns at 80% |
| `BACKUP_RETENTION_DAYS` | `7` | Days of daily SQLite snapshots to keep |
| `PARSE_EXECUTOR` | `process` | PDF parse mode: `process`, `thread`, or `inline` |
| `MAX_PDF_PAGES` | `200` | Page limit enforced on uploads (and `inline` executor) |
| `OCR_ENABLED` | `true` | Enable/disable Tesseract OCR fallback |
| `MARKDOWN_IMPORT` | `0` | Enable optional `"Paste Markdown"` exam importer (`1` to enable) |
| `SESSION_COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| `FLASK_DEBUG` | `false` | Flask debug mode (`false` in production) |
| `HOST` | `127.0.0.1` | Server bind address |
| `PORT` | `5050` | Server port |
| `CORS_ORIGINS` | `http://127.0.0.1:5050,http://localhost:5050` | Comma-separated allowed API origins |

## What's New: Format V1.1, Typed Questions & Device Storage

- **Format V1.1 Question Papers**: Supports 2–10 contiguous options (`A`–`J`), `MCQ`, `MULTI`, `TF`, `TITA` (numeric/short text with tolerances and `|` alternatives), and `FILL` (multi-blank with `;;` delimiters), plus per-question tags (`[Topic] [Difficulty] [Type] [Marks] [Negative]`) and `SUBMIT UNLOCK: <minutes>`. See [docs/FORMAT_V1_1.md](docs/FORMAT_V1_1.md) and [docs/GENERATOR_PROMPT_V1_1.txt](docs/GENERATOR_PROMPT_V1_1.txt).
- **Submit Safety Lock**: By default, Submit stays visible but locked until the final `10` minutes of a timed exam (configurable per exam and in **Settings**, never locked in Retry Mode).
- **Browser Device Storage (IndexedDB)**: Uploaded PDF page snapshots and diagrams can be stored locally in your browser's IndexedDB (`Settings -> Device storage`) so free servers save disk space. Export/import ZIP backups regularly—Safari may evict unpinned site storage after ~7 days of inactivity, and clearing browser site data removes unbacked local images.

## Staying Online on the Free Plan

Free PythonAnywhere accounts disable web apps roughly every 3 months (or monthly depending on plan) unless you sign in and click **Run until 3 months from today** on the Web tab, and free plans block outbound email. ExamForge reminds the admin inside the app without storing any PythonAnywhere credentials:

- Set `PARSE_EXECUTOR=thread` (or `inline` for single-worker environments where process pools are restricted) and `MAX_TOTAL_STORAGE_MB=450` in `.env` so the 512 MB free disk quota never fills unexpectedly.
- Open the **Dashboard** (or **Admin -> Hosting & Backups**) to set your PythonAnywhere expiry date, subscribe to an `.ics` calendar reminder, and download one-click **Full Backup ZIPs** (`examforge.db` + `uploads/` + `RESTORE.txt`).
- You can also promote/demote admins, configure hosting, or set/reset your Admin PIN from the CLI (do not put your PIN in the repo or `.env`):
  ```bash
  flask make-admin <username>
  flask remove-admin <username>
  flask hosting-status
  flask set-hosting --provider pythonanywhere --expiry 2026-12-31 --extend-url https://www.pythonanywhere.com/user/<name>/webapps/
  cd ~/examforge && source .venv/bin/activate && FLASK_APP=wsgi:app flask set-admin-pin
  # Emergency console reset if you forget the Admin PIN:
  cd ~/examforge && source .venv/bin/activate && FLASK_APP=wsgi:app flask clear-admin-pin
  ```

## How to Use

1. **Dashboard**: View your hero stats, score trends, subject accuracy, pacing vs ideal time, 90-day activity heatmap, and per-test deep analysis. Filter by `1 Hour`, `2 Hour`, `3 Hour`, or `All`.
2. **Take Test**:
   - Choose `1 Hour Test`, `2 Hour Test`, or `3 Hour Test`.
   - Drag & drop any question-paper PDF (up to 25 MB).
   - Use the **Review & Fix** side-by-side screen (original PDF page on the left, parsed questions on the right) to edit text, options, or subject tags, then click **Publish Test**.
   - During the test, use keyboard shortcuts (`A`–`D` select, `N` next, `P` previous, `M` mark for review, `C` clear). Progress autosaves every 5 seconds.
3. **Answers & Solutions (`#/solutions`, `#/solutions/<attemptId>`)**: Chronological date timeline with a monthly mini-calendar (activity dots) and clickable exam cards; inspect `All`, `Wrong`, `Skipped`, `Correct`, `Starred`, `Marked`, and `Needs Review` tabs, align Answer Keys, star questions, and add study notes.
4. **Error Analysis & Day Review (`#/errors`, `#/errors/<attemptId>`, `#/day/<YYYY-MM-DD>`)**: Browse mistake days with counts and takeaway summaries (excluding skipped questions), filter by reason/status/taxonomy, open per-day **Rules & takeaways** grouped by subject and topic (with edit/pin/exclude/2-minute review, Markdown/PDF export, and Send to **Notes -> PDF**), write synced **Day Notes**, press `G` then `D` (or click **Jump to date**) to open any day, and search across questions, takeaways, and day notes from the header bar (`/`). Takeaways, day notes, starred questions, and My Arena entries are strictly owner-only and never exposed in any `/api/admin/*` endpoint, admin overview, or admin export.
5. **Notes -> PDF Studio (`#/notes-pdf`)**: Paste, drag-drop, or upload `.md` / `.markdown` / `.txt` notes (up to 2 MB), customize palettes (`Sapphire Navy`, `Emerald Quant`, `Royal Purple`, `Warm Amber`), 1-column or 2-column A4/Letter densities, cleanup rules, KaTeX math, Mermaid diagrams, and Page Setup options, then export via an isolated print document. Drafts (up to 50 per account) are stored per user in IndexedDB (`localStorage` fallback); export drafts regularly via **Drafts JSON -> Export all drafts**.
6. **Listen TTS Studio (`#/listen`)**: Turn Markdown notes, speeches, LaTeX math, or Day Review takeaways into spoken study audio via the browser Web Speech API (`speech_pipeline.js`, `voice_catalog.js`, `tts_engine.js`). Includes Female & Male Study Voice cards (pitch/speed/volume/pause presets + OS voice install guides + **Voice Lab**), **Offline voices only** privacy toggle (ON by default), Hinglish/Hindi/Telugu/English script segmentation, pronunciation dictionary, sleep timer, keyboard shortcuts, and 25 tested speech fixtures (`docs/TTS_DEVICE_MATRIX.md`, `docs/TTS_FEASIBILITY.md`).
7. **My Arena (`#/arena`, Owner-Only)**: Private student workspace featuring daily planner with smart parser (`#Subject 45m !high`), live & quick timers, routines, yesterday carry-over, offline IndexedDB outbox queue, Subject & Topic mastery tracker (with Import from My Tests), 7-day Week view & 90-day focus heatmap, Manifestation suite (Goals + auto metrics + Milestones, Affirmations, Vision Board + calm Visualization Slideshow), Daily Quick Note composer (Markdown + KaTeX via `<ef-rich>`, Mood/Energy, Error Notebook links, local device photos, 1s autosave, Send to Notes -> PDF), and lazy-loaded Deep Analysis (Progress Card + 10 Okabe-Ito Chart.js visualizations with accessible table fallbacks + Progress Report PDF). All Arena data is strictly owner-only and excluded from admin endpoints, exports, and backups.
8. **Settings**: Customize theme (Light / Low-Glare Dark), accent palette (`Indigo`, `Emerald`, `Purple`, `Amber`), default marking scheme, daily goal, and JSON backup/restore.

## Performance Architecture (`v3.0.0`)
- Single-round-trip `GET /api/bootstrap` with `<head>` fetch preload, compressed app-shell bundle (`scripts/build_shell_bundle.py`), lazy route components & deferred STEM vendor assets (`EfVendor`), `max-age=31536000, immutable` versioned static caching, gzip compression, `ETag` + `304`, `Server-Timing`, deferred PDF/OCR imports for fast cold startup (`docs/PERF_BASELINE.md`), and per-user IndexedDB `swr_cache` + `arena_outbox`.

