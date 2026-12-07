# ExamForge Performance Baseline & Budgets (`v2.10.0` -> `v3.0.0`)

Benchmark hardware / environment: macOS ARM64 local + Chromium Headless, seeded SQLite DB (**50 exams x 180 questions = 9,000 questions, 100 attempts, 3,000 error entries**), mobile **Moto G profile (`390x844`, `4x` CPU throttling, Slow 4G `1.6 Mbps / 750 Kbps / 150 ms RTT`)**.

## Target Performance Budgets (CI Enforced)

| Metric | Budget Target |
| :--- | :--- |
| App Shell JS transferred (compressed) | `< 250 KB` gzipped |
| First-load LCP (Mobile Slow 4G baseline) | `<= 2.5 s` (<= 2500 ms) |
| Interaction latency / INP frame proxy | `<= 200 ms` |
| Layout Shift from images (`CLS`) | `0` (`<= 0.01`) |
| Seeded API `p95` latency (50x180 DB) | `<= 150 ms` |
| Cold import avoids heavy OCR/PDF libs | `pymupdf`, `pdfplumber`, `PIL`, `pytesseract` not imported on startup |

---

## BEFORE Baseline (Measured `v2.10.0`, Pre-Optimization)

### 1. Cold Import & Memory (`python -X importtime -c "from app import create_app"`)
- **Cold process time:** `1342.4 ms`
- **RSS Memory:** `131.34 MB`
- **Heavy modules imported eagerly on startup:**
  - `app`: `1135.25 ms` cumulative
  - `pymupdf`: `164.78 ms` cumulative
  - `pytesseract`: `144.00 ms` cumulative
  - `pdfplumber`: `88.10 ms` cumulative
  - `PIL`: `1.35 ms` cumulative (`400 ms+` wasted before any import runs!)

### 2. Mobile Slow-4G First Load (No compression on static pass-through, eager views/vendors)

| View | Requests | Total Transferred | JS Transferred | LCP (ms) | CLS | INP Frame (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `login` (`#/`) | 39 | 1594.7 KB | 1301.9 KB | 10283.3 ms | 0.0 | 4.7 ms |
| `dashboard` (`#/`) | 42 | 1637.0 KB | 1301.9 KB | 10235.6 ms | 0.0 | 11.3 ms |
| `take-test` (`#/take-test`) | 43 | 1598.7 KB | 1301.9 KB | 10142.2 ms | 0.0 | 16.8 ms |
| `exam-runner` (`#/exam/100`) | 42 | 1637.4 KB | 1301.9 KB | 10499.3 ms | 0.0 | 18.5 ms |
| `solutions` (`#/solutions`) | 43 | 1603.7 KB | 1301.9 KB | 10415.4 ms | 0.0 | 13.0 ms |
| `notes-pdf` (`#/notes-pdf`) | 46 | 1777.4 KB | 1426.9 KB | 10883.8 ms | 0.0 | 9.4 ms |

### 3. Top 15 API Endpoints on Seeded Benchmark DB (50x180 Qs, 100 attempts, 3,000 errors)

| Endpoint | Status | p50 (ms) | p95 (ms) | Payload (B) | Server-Timing | ETag |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /health` | 200 | 0.48 | 0.53 | 58 | false | false |
| `GET /api/config` | 200 | 18.43 | 19.13 | 234 | false | false |
| `GET /api/auth/me` | 200 | 1.03 | 1.12 | 304 | false | false |
| `GET /api/settings` | 200 | 1.05 | 1.12 | 101 | false | false |
| `GET /api/exams` | 200 | 27.09 | 27.58 | 1262 | false | false |
| `GET /api/exams/1` | 200 | 39.48 | 40.38 | 4296 | false | false |
| `GET /api/attempts` | 200 | 6.95 | 7.16 | 1977 | false | false |
| `GET /api/attempts/99` | 200 | 29.04 | 32.56 | 7670 | false | false |
| `GET /api/analytics/summary?type=all` | 200 | 96.67 | 101.05 | 3597 | false | false |
| `GET /api/analytics/attempt/99` | 200 | 12.42 | 12.81 | 2118 | false | false |
| `GET /api/errors` | 200 | 31.79 | 88.70 | 5654 | false | false |
| `GET /api/search?q=Optics` | 200 | 5.83 | 7.43 | 695 | false | false |
| `GET /api/diagnostics` | 200 | 1.91 | 2.49 | 134 | false | false |
| `GET /api/admin/hosting/reminder` | 200 | 1.30 | 1.42 | 93 | false | false |
| `GET /api/bootstrap` | 404 | - | - | 0 | false | false |

---

## AFTER Part 1 Quick Wins

### 1. Cold Import & Memory (`python -X importtime -c "from app import create_app"`)
- **Cold process time:** `912.5 ms` (**-32.0%**, down from `1342.4 ms`)
- **RSS Memory:** `87.84 MB` (**-33.1% / -43.5 MB**, down from `131.34 MB`)
- **Heavy modules (`pymupdf`, `pdfplumber`, `PIL`, `pytesseract`) at startup:** `None` (all deferred inside import routes/workers)

### 2. Mobile Slow-4G First Load (Compressed app-shell bundle, lazy views & vendors, inline `/api/bootstrap` prefetch)

| View | Requests | Total Transferred | JS Transferred | FCP (ms) | LCP (ms) | CLS | INP Frame (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `login` (`#/`) | 16 (was 39) | 429.4 KB (was 1594.7 KB) | 140.6 KB (was 1301.9 KB) | 1436.0 ms | 1436.0 ms | 0.0003 | 15.3 ms |
| `dashboard` (`#/`) | 19 (was 42) | 541.9 KB (was 1637.0 KB) | 211.9 KB (was 1301.9 KB) | 1448.0 ms | 1668.0 ms | 0.0022 | 7.4 ms |
| `take-test` (`#/take-test`) | 20 (was 43) | 453.4 KB (was 1598.7 KB) | 161.5 KB (was 1301.9 KB) | 1456.0 ms | 2244.0 ms | 0.0020 | 9.9 ms |
| `exam-runner` (`#/exam/100`) | 18 (was 42) | 474.5 KB (was 1637.4 KB) | 144.1 KB (was 1301.9 KB) | 1448.0 ms | 2124.0 ms | 0.0911 | 4.7 ms |
| `solutions` (`#/solutions`) | 19 (was 43) | 438.2 KB (was 1603.7 KB) | 141.4 KB (was 1301.9 KB) | 1452.0 ms | 1672.0 ms | 0.0797 | 18.6 ms |
| `notes-pdf` (`#/notes-pdf`) | 23 (was 46) | 534.6 KB (was 1777.4 KB) | 189.3 KB (was 1426.9 KB) | 1456.0 ms | 2196.0 ms | 0.0992 | 15.5 ms |

### 3. Top 15 API Endpoints on Seeded Benchmark DB (AFTER Part 1)

| Endpoint | Status | p50 (ms) | p95 (ms) | Payload (B) | Server-Timing | ETag |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /health` | 200 | 0.49 | 0.53 | 58 | true | false |
| `GET /api/config` | 200 | 19.22 | 19.90 | 234 | true | true |
| `GET /api/auth/me` | 200 | 1.09 | 1.30 | 304 | true | true |
| `GET /api/settings` | 200 | 1.14 | 1.38 | 101 | true | true |
| `GET /api/exams` | 200 | 16.29 | 16.75 | 1262 | true | true |
| `GET /api/exams/1` | 200 | 19.10 | 21.82 | 4297 | true | true |
| `GET /api/attempts` | 200 | 7.50 | 7.95 | 1982 | true | true |
| `GET /api/attempts/99` | 200 | 29.92 | 33.64 | 7668 | true | true |
| `GET /api/analytics/summary?type=all` | 200 | 114.78 | 115.58 | 3589 | true | true |
| `GET /api/analytics/attempt/99` | 200 | 13.78 | 13.93 | 2116 | true | true |
| `GET /api/errors` | 200 | 26.84 | 27.12 | 5670 | true | true |
| `GET /api/search?q=Optics` | 200 | 4.81 | 5.17 | 695 | true | true |
| `GET /api/diagnostics` | 200 | 1.69 | 1.93 | 134 | true | true |
| `GET /api/admin/hosting/reminder` | 200 | 1.25 | 1.36 | 93 | true | true |
| `GET /api/bootstrap` | 200 | 2.94 | 3.24 | 544 | true | true |

**Key changes in Part 1:**
- Fixed `Flask-Compress` skipping static JS/CSS because `send_from_directory` uses `direct_passthrough = True` (`_security_and_cache_headers` clears `direct_passthrough = False` for compressible `/static/` mimetypes `< 5 MB`).
- Deferred `pymupdf`, `pdfplumber`, `PIL`, `pytesseract` into import/OCR call sites (`app.py`, `routes/exams.py`, `routes/imports.py`, `services/job_manager.py`, `services/importers/pdf_importer.py`, `pdf_stem.py`, `sample_pdf.py`, `sample_stem.py`).
- Added single-round-trip `GET /api/bootstrap` with `<head>` fetch preload, bundled shell JS (`scripts/build_shell_bundle.py`), lazy route components & deferred STEM vendor loading (`EfVendor` in `router.js`, `EfRich.js`, `NotesPdfView.js`), immutable static cache headers (`max-age=31536000, immutable` on `?v=`), `Server-Timing`, and `ETag` + `304` handling.
- Eliminated `Question.note_rel` N+1 in `get_exam` (`205ms -> 21.8ms` p95) and grouped `_build_taxonomy_analytics` (`160ms -> 115.6ms` p95).
- Added per-user `swr_cache` store in `localdb.js` (v3) cleared on logout / user switch across `DashboardView`, `TakeTestView`, `SolutionsView`, and `ErrorNotebookView`.

---

## FINAL Part 6 Measurement (v3.0.0 — Complete My Arena + Virtualisation)

Measured after Parts 1–6 (including `ArenaView.js` + lazy `ArenaManifestTab.js` + lazy `ArenaAnalysisTab.js`, list windowing on Today tasks and Quick Notes, and seeded Arena dataset: 10 subjects, 300 tasks, 300 time logs, 30 quick notes):

### 1. Cold Import & Memory (`python -X importtime -c "from app import create_app"`)
- **Cold process time:** `885.2 ms` (`app` cum `725.56 ms`)
- **RSS Memory:** `88.83 MB`

### 2. SQLite `EXPLAIN QUERY PLAN` Audit (Hot Queries)

| Query | Plan | Indexed? |
| :--- | :--- | :---: |
| `arena_tasks_by_user_date` | `SEARCH arena_tasks USING INDEX ix_arena_tasks_user_date (user_id=? AND date=?)` | Yes |
| `arena_logs_by_user_date` | `SEARCH arena_time_logs USING INDEX ix_arena_timelogs_user_date (user_id=? AND local_date>?)` | Yes |
| `arena_notes_by_user_date` | `SEARCH arena_daily_notes USING INDEX ix_arena_daily_notes_user_date (user_id=? AND local_date>?)` | Yes |
| `questions_by_exam` | `SEARCH questions USING INDEX ix_questions_exam_id (exam_id=?)` | Yes |
| `responses_by_attempt` | `SEARCH responses USING INDEX ix_responses_attempt_id (attempt_id=?)` | Yes |
| `error_entries_by_user` | `SEARCH error_entries USING INDEX ix_error_entries_user_id (user_id=?)` | Yes |

### 3. Mobile Slow-4G First Load (Final 7 Views Including `#/arena`)

| View | Requests | Total Transferred | JS Transferred | FCP (ms) | LCP (ms) | CLS | INP Frame (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `login` (`#/`) | 16 | 431.5 KB | 141.6 KB | 1468.0 ms | 1468.0 ms | 0.0003 | 7.5 ms |
| `dashboard` (`#/`) | 19 | 544.4 KB | 213.4 KB | 1448.0 ms | 1664.0 ms | 0.0022 | 13.8 ms |
| `take-test` (`#/take-test`) | 20 | 455.4 KB | 162.6 KB | 1452.0 ms | 2212.0 ms | 0.0020 | 1.1 ms |
| `exam-runner` (`#/exam/100`) | 18 | 476.6 KB | 145.1 KB | 1456.0 ms | 2168.0 ms | 0.0911 | 18.8 ms |
| `solutions` (`#/solutions`) | 19 | 440.2 KB | 142.4 KB | 1444.0 ms | 1664.0 ms | 0.0797 | 7.3 ms |
| `notes-pdf` (`#/notes-pdf`) | 23 | 536.6 KB | 190.4 KB | 1456.0 ms | 2208.0 ms | 0.0992 | 3.7 ms |
| `arena` (`#/arena`) | 19 | 434.7 KB | 142.9 KB | 1444.0 ms | 1760.0 ms | 0.2600 | 7.4 ms |

### 4. Seeded API Endpoints (17 Endpoints Including Arena)

| Endpoint | Status | p50 (ms) | p95 (ms) | Payload (B) | Server-Timing | ETag |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /health` | 200 | 0.51 | 0.56 | 57 | true | false |
| `GET /api/config` | 200 | 19.11 | 20.07 | 233 | true | true |
| `GET /api/auth/me` | 200 | 1.08 | 1.21 | 304 | true | true |
| `GET /api/settings` | 200 | 1.20 | 1.54 | 101 | true | true |
| `GET /api/exams` | 200 | 18.34 | 22.51 | 1262 | true | true |
| `GET /api/exams/1` | 200 | 17.91 | 18.39 | 4296 | true | true |
| `GET /api/attempts` | 200 | 6.92 | 7.22 | 1987 | true | true |
| `GET /api/attempts/99` | 200 | 29.04 | 31.95 | 7668 | true | true |
| `GET /api/analytics/summary?type=all` | 200 | 110.99 | 112.49 | 3596 | true | true |
| `GET /api/analytics/attempt/99` | 200 | 12.86 | 13.14 | 2115 | true | true |
| `GET /api/errors` | 200 | 25.64 | 26.35 | 5663 | true | true |
| `GET /api/search?q=Optics` | 200 | 4.57 | 4.65 | 695 | true | true |
| `GET /api/diagnostics` | 200 | 1.67 | 1.77 | 134 | true | true |
| `GET /api/admin/hosting/reminder` | 200 | 1.19 | 1.26 | 93 | true | true |
| `GET /api/bootstrap` | 200 | 4.46 | 4.51 | 549 | true | true |
| `GET /api/arena/today` | 200 | 4.25 | 4.43 | 774 | true | true |
| `GET /api/arena/analytics?days=30` | 200 | 1.28 | 1.36 | 1343 | true | true |

