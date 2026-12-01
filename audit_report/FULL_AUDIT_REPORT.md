# ExamForge — Full QA Audit Report

**Audit Date:** 2026-11-30 07:25:11 | **Mode:** Read-Only Audit (Zero project code or data modified)

## Table of Contents

- [Report 1: Overview and Architecture](#report-1-overview-and-architecture)
- [Report 2: Feature Checklist and Test Results](#report-2-feature-checklist-and-test-results)
- [Report 3: Screens and UI Review](#report-3-screens-and-ui-review)
- [Report 4: Parser Accuracy Report](#report-4-parser-accuracy-report)
- [Report 5: Complete Code Reference](#report-5-complete-code-reference)
- [Report 6: Issues, Risks and Fix Plan](#report-6-issues-risks-and-fix-plan)

---

## Report 1: Overview and Architecture

- **Purpose:** ExamForge is a multi-user mock-test platform that parses MCQs from PDFs (with Snapshot Mode fallback), runs timed exams with server-authoritative timers and dual autosave, grades against Answer Key & Solutions PDFs, and tracks mistakes in an Error Analysis notebook.
- **Run Commands:** `waitress-serve --host=127.0.0.1 --port=5050 wsgi:app` or `gunicorn wsgi:app --workers 2 --threads 4 --bind 0.0.0.0:$PORT`
- **Python Version:** `3.14.6 (main, Jun 10 2026, 10:03:53) [Clang 21.0.0 (clang-2100.0.123.102)]`

### Installed Packages (`pip freeze`)
```text
alembic==1.20.1
annotated-types==0.8.0
bcrypt==5.0.0
blinker==1.9.0
brotli==1.2.1
cffi==2.1.1
charset-normalizer==3.5.3
click==8.5.1
cryptography==50.0.2
Flask==3.1.3
Flask-Compress==1.26
flask-cors==6.0.5
Flask-Login==0.6.3
Flask-Migrate==4.1.0
Flask-SQLAlchemy==3.1.1
flatbuffers==25.12.19
gunicorn==27.0.1
iniconfig==2.3.1
itsdangerous==2.2.0
Jinja2==3.1.6
Mako==1.4.3
MarkupSafe==3.0.4
networkx==3.7
numpy==2.5.5
onnxruntime==1.32.0
packaging==26.4
pdfminer.six==20260107
pdfplumber==0.11.11
pillow==13.0.0
pluggy==1.7.0
protobuf==7.36.2
psutil==7.2.2
psycopg2-binary==2.9.13
pycparser==3.12
pydantic==2.14.4
pydantic_core==2.50.5
Pygments==2.21.0
pymupdf==2.2
pymupdf4llm==2.2
pymupdf_layout==2.2
pypdfium2==5.15.2
pytesseract==0.3.13
pytest==9.2.0
python-dotenv==1.2.4
PyYAML==6.0.4
SQLAlchemy==2.1.9
tabulate==0.10.0
typing-inspection==0.4.5
typing_extensions==4.16.0
waitress==3.0.2
Werkzeug==3.1.9
```

### CDN Libraries & Local Fallbacks

| Library | Pinned Version | Local Fallback |
| :--- | :--- | :--- |
| Vue 3 | 3.4.38 (prod CDN) | No local fallback |
| Vue Router | 4.4.3 (prod CDN) | No local fallback |
| Bootstrap CSS & JS | 5.3.3 | No local fallback |
| Bootstrap Icons | 1.11.3 | No local fallback |
| Chart.js | 4.4.3 | No local fallback |
| KaTeX CSS & JS | 0.16.11 | No local fallback |
| canvas-confetti | 1.9.3 | No local fallback |
| DOMPurify | 3.1.6 | No local fallback |
| Google Fonts (Outfit, Inter, Fira Code) | Google Fonts CSS2 | System sans/mono fallback |

### Full Folder Tree (45 Project Files)

| File Path | Lines | Size (Bytes) |
| :--- | :---: | :---: |
| `.dockerignore` | 11 | 86 |
| `.env.example` | 12 | 349 |
| `DEPLOY.md` | 72 | 3,061 |
| `Dockerfile` | 19 | 483 |
| `FRIEND_GUIDE.md` | 32 | 1,737 |
| `Procfile` | 2 | 83 |
| `README.md` | 46 | 2,320 |
| `app.py` | 1238 | 52,058 |
| `models.py` | 360 | 16,553 |
| `render.yaml` | 22 | 563 |
| `requirements.txt` | 17 | 307 |
| `run_checks.py` | 52 | 2,393 |
| `runtime.txt` | 2 | 15 |
| `schemas.py` | 101 | 3,244 |
| `services/__init__.py` | 2 | 44 |
| `services/analytics.py` | 273 | 11,358 |
| `services/backup.py` | 50 | 1,571 |
| `services/importers/__init__.py` | 23 | 751 |
| `services/importers/base.py` | 36 | 879 |
| `services/importers/pdf_importer.py` | 778 | 33,694 |
| `services/job_manager.py` | 125 | 4,054 |
| `services/seed.py` | 314 | 13,435 |
| `static/components/DashboardView.js` | 404 | 16,269 |
| `static/components/ErrorNotebookView.js` | 243 | 9,688 |
| `static/components/ExamRunnerView.js` | 490 | 18,417 |
| `static/components/HelpView.js` | 63 | 2,818 |
| `static/components/SettingsView.js` | 296 | 12,842 |
| `static/components/SolutionsView.js` | 304 | 12,178 |
| `static/components/TakeTestView.js` | 670 | 28,067 |
| `static/css/styles.css` | 518 | 12,001 |
| `static/js/api.js` | 80 | 1,907 |
| `static/js/app.js` | 144 | 4,629 |
| `static/js/router.js` | 17 | 671 |
| `static/js/store.js` | 141 | 3,789 |
| `static/manifest.json` | 16 | 544 |
| `static/sw.js` | 46 | 1,322 |
| `templates/index.html` | 367 | 18,230 |
| `tests/conftest.py` | 62 | 1,761 |
| `tests/test_corpus.py` | 126 | 4,937 |
| `tests/test_full_api_coverage.py` | 174 | 6,395 |
| `tests/test_multiuser_and_security.py` | 120 | 4,867 |
| `tests/test_pdf_importer.py` | 139 | 3,687 |
| `tests/test_scoring_and_api.py` | 160 | 6,105 |
| `tests/test_section12_reliability.py` | 152 | 5,550 |
| `wsgi.py` | 7 | 132 |

### Environment Variables

| Variable | Purpose |
| :--- | :--- |
| `SECRET_KEY` | Flask session signing key (defaults to dev string if unset). |
| `INVITE_CODE` | Required registration invite code (defaults to STUDY2026). |
| `DATABASE_URL` | SQLAlchemy DB URI; supports SQLite (default) or PostgreSQL. |
| `PERSISTENT_DIR` | Base directory for DB, uploads, cache, backups, and logs. |
| `UPLOAD_DIR` | Override directory for uploaded PDFs and cropped images. |
| `MAX_UPLOAD_MB` | Max PDF upload size in MB (default 25). |
| `STORAGE_QUOTA_MB` | Per-user storage quota in MB (default 200). |
| `OCR_ENABLED` | Enables/disables pytesseract OCR fallback (default true). |
| `SESSION_COOKIE_SECURE` | Sets Secure flag on session cookies when behind HTTPS. |
| `CORS_ORIGINS` | Comma-separated allowed CORS origins for /api/*. |
| `OPENAI_API_KEY / GEMINI_API_KEY` | Optional Stage 4 LLM cleanup key (never required). |

### Database Schema, Journal Mode & Migrations

- **DB Exists:** True | **Size:** 4096 bytes | **Journal Mode:** `wal` | **`migrations/` dir exists:** False (ISS-001)

#### Table: `attempts` (Current rows: 0)
- **Indexes:** ix_attempts_submitted_at, ix_attempts_user_id, ix_attempts_status, ix_attempts_exam_id
- **Foreign Keys:** exam_id->exams.id, user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `user_id` | INTEGER | False | None |  |
| `exam_id` | INTEGER | False | None |  |
| `started_at` | DATETIME | False | None |  |
| `ends_at` | DATETIME | True | None |  |
| `submitted_at` | DATETIME | True | None |  |
| `status` | VARCHAR(20) | False | None |  |
| `score` | FLOAT | False | None |  |
| `max_score` | FLOAT | False | None |  |
| `time_spent_sec` | INTEGER | False | None |  |
| `remaining_sec` | INTEGER | False | None |  |
| `tab_switches` | INTEGER | False | None |  |
| `is_retry` | BOOLEAN | False | None |  |

#### Table: `error_entries` (Current rows: 0)
- **Indexes:** ix_error_entries_question_id, ix_error_entries_exam_type, ix_error_entries_attempt_id, ix_error_entries_user_id, ix_error_entries_next_review_at, ix_error_entries_status, ix_error_entries_reason_tag
- **Foreign Keys:** attempt_id->attempts.id, question_id->questions.id, user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `user_id` | INTEGER | False | None |  |
| `question_id` | INTEGER | False | None |  |
| `attempt_id` | INTEGER | False | None |  |
| `exam_type` | VARCHAR(10) | False | None |  |
| `reason_tag` | VARCHAR(50) | True | None |  |
| `status` | VARCHAR(20) | False | None |  |
| `note` | TEXT | False | None |  |
| `next_review_at` | DATETIME | True | None |  |
| `times_retried` | INTEGER | False | None |  |
| `created_at` | DATETIME | False | None |  |

#### Table: `exams` (Current rows: 0)
- **Indexes:** ix_exams_type, ix_exams_deleted_at, ix_exams_user_id, ix_exams_created_at
- **Foreign Keys:** user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `user_id` | INTEGER | False | None |  |
| `title` | VARCHAR(200) | False | None |  |
| `type` | VARCHAR(10) | False | None |  |
| `duration_min` | INTEGER | False | None |  |
| `marks_correct` | FLOAT | False | None |  |
| `marks_negative` | FLOAT | False | None |  |
| `shuffle_questions` | BOOLEAN | False | None |  |
| `shuffle_options` | BOOLEAN | False | None |  |
| `source` | VARCHAR(20) | False | None |  |
| `pdf_filename` | VARCHAR(255) | True | None |  |
| `created_at` | DATETIME | False | None |  |
| `deleted_at` | DATETIME | True | None |  |

#### Table: `notes` (Current rows: 0)
- **Indexes:** ix_notes_user_id, sqlite_autoindex_notes_1
- **Foreign Keys:** question_id->questions.id, user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `user_id` | INTEGER | False | None |  |
| `question_id` | INTEGER | False | None |  |
| `text` | TEXT | False | None |  |
| `updated_at` | DATETIME | False | None |  |
| `deleted_at` | DATETIME | True | None |  |

#### Table: `parse_jobs` (Current rows: 0)
- **Indexes:** ix_parse_jobs_sha256, ix_parse_jobs_user_id, sqlite_autoindex_parse_jobs_1
- **Foreign Keys:** user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | VARCHAR(32) | False | None | PK |
| `user_id` | INTEGER | False | None |  |
| `filename` | VARCHAR(255) | False | None |  |
| `sha256` | VARCHAR(64) | False | None |  |
| `status` | VARCHAR(20) | False | None |  |
| `cache_hit` | BOOLEAN | False | None |  |
| `report_json` | TEXT | False | None |  |
| `created_at` | DATETIME | False | None |  |

#### Table: `questions` (Current rows: 0)
- **Indexes:** ix_questions_exam_id, ix_questions_subject, ix_questions_deleted_at, ix_questions_number
- **Foreign Keys:** exam_id->exams.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `exam_id` | INTEGER | False | None |  |
| `number` | INTEGER | False | None |  |
| `question_type` | VARCHAR(30) | False | None |  |
| `text` | TEXT | False | None |  |
| `image_path` | VARCHAR(255) | True | None |  |
| `page_image_path` | VARCHAR(255) | True | None |  |
| `is_snapshot` | BOOLEAN | False | None |  |
| `options_json` | TEXT | False | None |  |
| `correct_option` | VARCHAR(60) | True | None |  |
| `explanation` | TEXT | True | None |  |
| `subject` | VARCHAR(100) | False | None |  |
| `topic` | VARCHAR(100) | False | None |  |
| `confidence` | FLOAT | False | None |  |
| `starred` | BOOLEAN | False | None |  |
| `deleted_at` | DATETIME | True | None |  |

#### Table: `responses` (Current rows: 0)
- **Indexes:** ix_responses_attempt_id, ix_responses_question_id, ix_responses_user_id
- **Foreign Keys:** question_id->questions.id, attempt_id->attempts.id, user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `user_id` | INTEGER | False | None |  |
| `attempt_id` | INTEGER | False | None |  |
| `question_id` | INTEGER | False | None |  |
| `chosen_option` | VARCHAR(60) | True | None |  |
| `status` | VARCHAR(30) | False | None |  |
| `marked` | BOOLEAN | False | None |  |
| `time_spent_sec` | INTEGER | False | None |  |
| `is_correct` | BOOLEAN | True | None |  |
| `updated_at` | DATETIME | False | None |  |

#### Table: `settings` (Current rows: 0)
- **Indexes:** ix_settings_key, ix_settings_user_id, sqlite_autoindex_settings_1
- **Foreign Keys:** user_id->users.id

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `user_id` | INTEGER | True | None |  |
| `key` | VARCHAR(100) | False | None |  |
| `value` | TEXT | False | None |  |

#### Table: `users` (Current rows: 0)
- **Indexes:** ix_users_username
- **Foreign Keys:** None

| Column | Type | Nullable | Default | Key |
| :--- | :--- | :---: | :--- | :---: |
| `id` | INTEGER | False | None | PK |
| `username` | VARCHAR(80) | False | None |  |
| `password_hash` | VARCHAR(255) | False | None |  |
| `is_admin` | BOOLEAN | False | None |  |
| `active` | BOOLEAN | False | None |  |
| `storage_bytes` | INTEGER | False | None |  |
| `onboarding_done` | BOOLEAN | False | None |  |
| `created_at` | DATETIME | False | None |  |

### REST API Inventory & Captured Responses

| Method | Path | Status | Captured Response |
| :--- | :--- | :---: | :--- |
| `GET` | `/health` | 200 | `{"db": true, "status": "ok", "version": "1.3.0"}` |
| `POST` | `/api/auth/register` | 201 | `{"user": {"created_at": "2026-11-30T01:50:41.330655", "id": 1, "is_active": true, "is_admin": true, "onboarding_done": false, "storage_bytes": 0, "storage_limit_bytes": 209715200, "username": "audit_admin"}}` |
| `GET` | `/api/auth/me` | 200 | `{"authenticated": true, "user": {"created_at": "2026-11-30T01:50:41.330655", "id": 1, "is_active": true, "is_admin": true, "onboarding_done": false, "storage_bytes": 0, "storage_limit_bytes": 209715200, "username": "audit_admin"}}` |
| `POST` | `/api/auth/onboarding-done` | 200 | `{"onboarding_done": true}` |
| `GET` | `/api/admin/users` | 200 | `{"invite_code": "AUDIT2026", "users": [{"created_at": "2026-11-30T01:50:41.330655", "id": 1, "is_active": true, "is_admin": true, "onboarding_done": true, "storage_bytes": 0, "storage_limit_bytes": 209715200, "username": "audit_admin"}]}` |
| `GET` | `/api/diagnostics` | 200 | `{"backup": {}, "cache_hits": 0, "last_filename": null, "last_parse_report": {}, "total_parses": 0, "version": "1.3.0"}` |
| `GET` | `/api/settings` | 200 | `{"settings": {"accent": "indigo", "daily_goal_questions": "30", "marks_correct": "4", "marks_negative": "0", "pomodoro_break_min": "5", "pomodoro_work_min": "25", "shuffle_options": "false", "shuffle_questions": "false", "theme": "system", "timer_sound": "true` |
| `PUT` | `/api/settings` | 200 | `{"settings": {"accent": "indigo", "daily_goal_questions": "35", "marks_correct": "4", "marks_negative": "0", "pomodoro_break_min": "5", "pomodoro_work_min": "25", "shuffle_options": "false", "shuffle_questions": "false", "theme": "system", "timer_sound": "true` |
| `POST` | `/api/import` | 202 | `{"cache_hit": false, "job_id": "5bcd2a47e841", "result": null, "status": "processing"}` |
| `GET` | `/api/import/status/5bcd2a47e841` | 200 | `{"cache_hit": "<bool>", "error": "<NoneType>", "filename": "<str>", "job_id": "<str>", "pages_done": "<int>", "result": "<dict>", "sha256": "<str>", "status": "<str>", "total_pages": "<int>"}` |
| `POST` | `/api/exams/publish` | 201 | `{"exam": {"attempt_count": 0, "best_score": null, "created_at": "2026-11-30T01:50:41.689868", "deleted_at": null, "duration_min": 60, "has_answer_key": true, "id": 2, "in_progress_attempt_id": null, "marks_correct": 4.0, "marks_negative": 0.0, "max_score": 4.0` |
| `GET` | `/api/exams` | 200 | `{"exams": "<list>", "page": "<int>", "total": "<int>"}` |
| `GET` | `/api/exams/2` | 200 | `{"exam": {"attempt_count": 0, "best_score": null, "created_at": "2026-11-30T01:50:41.689868", "deleted_at": null, "duration_min": 60, "has_answer_key": true, "id": 2, "in_progress_attempt_id": null, "marks_correct": 4.0, "marks_negative": 0.0, "max_score": 4.0` |
| `PATCH` | `/api/exams/2` | 200 | `{"exam": {"attempt_count": 0, "best_score": null, "created_at": "2026-11-30T01:50:41.689868", "deleted_at": null, "duration_min": 60, "has_answer_key": true, "id": 2, "in_progress_attempt_id": null, "marks_correct": 4.0, "marks_negative": 0.0, "max_score": 4.0` |
| `POST` | `/api/exams/2/attempts` | 201 | `{"attempt_id": 2, "resumed": false}` |
| `GET` | `/api/attempts/2` | 200 | `{"attempt": "<dict>", "exam": "<dict>", "questions": "<list>"}` |
| `POST` | `/api/attempts/2/autosave` | 200 | `{"remaining_sec": 3599, "saved": true, "server_now": "2026-11-30T01:50:41.718751"}` |
| `POST` | `/api/attempts/2/submit` | 200 | `{"attempt": {"correct_count": 0, "ends_at": "2026-11-30T02:50:41.709994", "exam_id": 2, "exam_title": "Audit Test 2", "exam_type": "1h", "id": 2, "is_retry": false, "max_score": 4.0, "remaining_sec": 0, "score": 0.0, "server_now": "2026-11-30T01:50:41.725750",` |
| `GET` | `/api/attempts` | 200 | `{"attempts": "<list>", "total": "<int>"}` |
| `POST` | `/api/exams/2/answer-key` | 200 | `{"answers": {"1": "B"}, "updated_questions": 1}` |
| `PATCH` | `/api/questions/21` | 200 | `{"question": {"confidence": 1.0, "correct_option": "B", "exam_id": 2, "explanation": "", "id": 21, "image_path": null, "is_snapshot": false, "note": "Newton is SI unit", "number": 1, "options": {"A": "Joule", "B": "Newton", "C": "Watt", "D": "Ohm"}, "page_imag` |
| `GET` | `/api/analytics/summary` | 200 | `{"charts": "<dict>", "heatmap": "<list>", "hero": "<dict>", "insights": "<list>", "recent_attempts": "<list>", "resume_attempt": "<NoneType>"}` |
| `GET` | `/api/analytics/attempt/2` | 200 | `{"attempt": {"correct_count": 0, "ends_at": "2026-11-30T02:50:41.709994", "exam_id": 2, "exam_title": "Audit Test 2", "exam_type": "1h", "id": 2, "is_retry": false, "max_score": 4.0, "remaining_sec": 0, "score": 0.0, "server_now": "2026-11-30T01:50:41.755174",` |
| `GET` | `/api/errors` | 200 | `{"errors": "<list>", "page": "<int>", "total": "<int>"}` |
| `PATCH` | `/api/errors/5` | 200 | `{"error_entry": {"attempt_id": 2, "chosen_option": "A", "created_at": "2026-11-30T01:50:41.724700", "exam_id": 2, "exam_title": "Audit Test 2", "exam_type": "1h", "id": 5, "next_review_at": "2026-12-01T01:50:41.724265", "note": "Newton is SI unit", "question":` |
| `POST` | `/api/errors/retry` | 201 | `{"attempt_id": 3, "question_count": 1}` |
| `GET` | `/api/search?q=Newton` | 200 | `{"results": [{"exam_id": 2, "exam_title": "Audit Test 2", "note": "Newton is SI unit", "number": 1, "question_id": 21, "starred": true, "subject": "General", "text": "Unit of force?", "topic": "General"}]}` |
| `GET` | `/api/backup/export` | 200 | `{"attempts": "<list>", "errors": "<list>", "exams": "<list>", "exported_at": "<str>", "settings": "<dict>"}` |
| `DELETE` | `/api/exams/2` | 200 | `{"can_undo": true, "deleted": true, "exam_id": 2}` |
| `POST` | `/api/exams/2/restore` | 200 | `{"exam": {"attempt_count": 1, "best_score": 0.0, "created_at": "2026-11-30T01:50:41.689868", "deleted_at": null, "duration_min": 60, "has_answer_key": true, "id": 2, "in_progress_attempt_id": 3, "marks_correct": 4.0, "marks_negative": 0.0, "max_score": 4.0, "p` |

### Security Headers Captured on `/health`
```json
{
  "Content-Type": "application/json",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "SAMEORIGIN",
  "Content-Security-Policy": "default-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com https://fonts.gstatic.com; script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:; img-src 'self' data: blob:; connect-src 'self';"
}
```

---

## Report 2: Feature Checklist and Test Results

| Requirement | Status | Verification | Evidence / Notes |
| :--- | :---: | :--- | :--- |
| Sec 1: Python 3.11+, Flask, SQLAlchemy, SQLite, CORS | **DONE** | Inspected requirements.txt & app.py | Python 3.14.6, Flask 3.1.3 |
| Sec 1: PyMuPDF, pdfplumber, pytesseract | **DONE** | Ran 10-PDF corpus + Format V1 | All 3 libraries installed & active |
| Sec 1: Vue 3 CDN, Bootstrap 5.3, Chart.js, KaTeX, Fonts | **DONE** | Inspected templates/index.html | Pinned CDN versions loaded |
| Sec 2-3: 1h/2h/3h tests, sticky timer, autosave 5s, resume | **DONE** | Tested API & ExamRunnerView.js | Server-authoritative ends_at + 5s autosave |
| Sec 4: BaseImporter + PdfImporter, Review & Fix, Answer Key & Solutions | **DONE** | Tested in pytest & api_audit | 30 API endpoints verified |
| Sec 5: Dashboard, Take Test, Solutions, Error Analysis | **DONE** | Verified APIs & JS components | Live browser screenshots NOT TESTED (no Chrome DevTools/Playwright) |
| Sec 6: Light/Dark theme, 4 palettes, A4 print | **PARTIAL** | Verified CSS & JS | Live visual contrast/axe-core NOT TESTED |
| Sec 11: Phase 2 Markdown NOT built in Phase 1 | **DONE** | test_import_endpoint_rejects_markdown_in_phase1 | Returns 400 in Phase 1 |
| Sec 12.1: 5-stage pipeline, Snapshot Mode, Crop, 8 types, 10-PDF corpus | **PARTIAL** | Ran corpus + 3 Format V1 PDFs | 10/10 corpus passed; 1 long-Q miss in Edge_Cases_Mixed.pdf (ISS-003) |
| Sec 12.2: <300ms upload, SHA-256 cache, WebP, WAL, Waitress | **PARTIAL** | Measured 5.31ms upload, WAL mode | No local CDN vendor fallback (ISS-005); Lighthouse NOT TESTED |
| Sec 12.3: Server timer, dual autosave, idempotent submit, backups | **PARTIAL** | Tested in pytest | migrations/ directory missing (ISS-001) |
| Sec 12.4: Upload hardening, DOMPurify, rate limit, CSP | **PARTIAL** | Tested 5 malicious PDFs | Corrupt PDF leaks temp path (ISS-002); /uploads/ lacks user check (ISS-004) |
| Sec 13: Multi-user auth, invite code, isolation, deploy files, docs | **DONE** | test_multiuser_and_security.py | 21/21 pytest passed; DEPLOY.md & FRIEND_GUIDE.md present |

### Full Raw Output: `pytest -v`
```text
============================= test session starts ==============================
platform darwin -- Python 3.14.6, pytest-9.2.0, pluggy-1.7.0 -- /Users/jatinchakrabarty/Downloads/WTC/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/jatinchakrabarty/Downloads/WTC
collecting ... collected 21 items

tests/test_corpus.py::test_10_pdf_parser_corpus PASSED                   [  4%]
tests/test_full_api_coverage.py::test_full_api_lifecycle_and_endpoints PASSED [  9%]
tests/test_multiuser_and_security.py::test_invite_code_auth_bcrypt_and_admin_role PASSED [ 14%]
tests/test_multiuser_and_security.py::test_strict_per_user_data_isolation_two_users PASSED [ 19%]
tests/test_multiuser_and_security.py::test_per_user_storage_limit_enforced PASSED [ 23%]
tests/test_pdf_importer.py::test_importer_registry_phase1 PASSED         [ 28%]
tests/test_pdf_importer.py::test_parse_multiple_question_and_option_formats PASSED [ 33%]
tests/test_pdf_importer.py::test_shared_passage_and_header_stripping PASSED [ 38%]
tests/test_pdf_importer.py::test_inline_answer_key_and_low_confidence PASSED [ 42%]
tests/test_pdf_importer.py::test_standalone_answer_key_and_solutions_pdf PASSED [ 47%]
tests/test_pdf_importer.py::test_reject_non_pdf_upload PASSED            [ 52%]
tests/test_scoring_and_api.py::test_scoring_negative_marking_and_auto_error_push PASSED [ 57%]
tests/test_scoring_and_api.py::test_rescore_when_answer_key_applied_later PASSED [ 61%]
tests/test_scoring_and_api.py::test_error_retry_advances_mastery PASSED  [ 66%]
tests/test_scoring_and_api.py::test_import_endpoint_rejects_markdown_in_phase1 PASSED [ 71%]
tests/test_scoring_and_api.py::test_index_page_renders_without_jinja_errors PASSED [ 76%]
tests/test_section12_reliability.py::test_health_diagnostics_pwa_and_security_headers PASSED [ 80%]
tests/test_section12_reliability.py::test_async_import_sha256_cache_and_manual_crop PASSED [ 85%]
tests/test_section12_reliability.py::test_server_timer_idempotent_submit_and_soft_delete_undo PASSED [ 90%]
tests/test_section12_reliability.py::test_pydantic_validation_returns_400 PASSED [ 95%]
tests/test_section12_reliability.py::test_expired_attempt_auto_finalizes_in_background PASSED [100%]

=============================== warnings summary ===============================
<frozen importlib._bootstrap>:491
<frozen importlib._bootstrap>:491
  <frozen importlib._bootstrap>:491: DeprecationWarning: builtin type SwigPyPacked has no __module__ attribute

<frozen importlib._bootstrap>:491
<frozen importlib._bootstrap>:491
  <frozen importlib._bootstrap>:491: DeprecationWarning: builtin type SwigPyObject has no __module__ attribute

<frozen importlib._bootstrap>:491
  <frozen importlib._bootstrap>:491: DeprecationWarning: builtin type swigvarlink has no __module__ attribute

.venv/lib/python3.14/site-packages/fitz/__init__.py:17
  /Users/jatinchakrabarty/Downloads/WTC/.venv/lib/python3.14/site-packages/fitz/__init__.py:17: FutureWarning: The `fitz` API is deprecated and will be removed in future. Use `import pymupdf` instead.
    warnings.warn(

tests/test_full_api_coverage.py: 1 warning
tests/test_multiuser_and_security.py: 6 warnings
tests/test_scoring_and_api.py: 5 warnings
tests/test_section12_reliability.py: 5 warnings
  /Users/jatinchakrabarty/Downloads/WTC/.venv/lib/python3.14/site-packages/flask_login/login_manager.py:488: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
    expires = datetime.utcnow() + duration

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 21 passed, 23 warnings in 12.00s =======================
<sys>:0: DeprecationWarning: builtin type swigvarlink has no __module__ attribute
```

### Full Raw Output: `run_checks.py`
```text
============================= test session starts ==============================
platform darwin -- Python 3.14.6, pytest-9.2.0, pluggy-1.7.0 -- /Users/jatinchakrabarty/Downloads/WTC/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/jatinchakrabarty/Downloads/WTC
collecting ... collected 21 items

tests/test_corpus.py::test_10_pdf_parser_corpus PASSED                   [  4%]
tests/test_full_api_coverage.py::test_full_api_lifecycle_and_endpoints PASSED [  9%]
tests/test_multiuser_and_security.py::test_invite_code_auth_bcrypt_and_admin_role PASSED [ 14%]
tests/test_multiuser_and_security.py::test_strict_per_user_data_isolation_two_users PASSED [ 19%]
tests/test_multiuser_and_security.py::test_per_user_storage_limit_enforced PASSED [ 23%]
tests/test_pdf_importer.py::test_importer_registry_phase1 PASSED         [ 28%]
tests/test_pdf_importer.py::test_parse_multiple_question_and_option_formats PASSED [ 33%]
tests/test_pdf_importer.py::test_shared_passage_and_header_stripping PASSED [ 38%]
tests/test_pdf_importer.py::test_inline_answer_key_and_low_confidence PASSED [ 42%]
tests/test_pdf_importer.py::test_standalone_answer_key_and_solutions_pdf PASSED [ 47%]
tests/test_pdf_importer.py::test_reject_non_pdf_upload PASSED            [ 52%]
tests/test_scoring_and_api.py::test_scoring_negative_marking_and_auto_error_push PASSED [ 57%]
tests/test_scoring_and_api.py::test_rescore_when_answer_key_applied_later PASSED [ 61%]
tests/test_scoring_and_api.py::test_error_retry_advances_mastery PASSED  [ 66%]
tests/test_scoring_and_api.py::test_import_endpoint_rejects_markdown_in_phase1 PASSED [ 71%]
tests/test_scoring_and_api.py::test_index_page_renders_without_jinja_errors PASSED [ 76%]
tests/test_section12_reliability.py::test_health_diagnostics_pwa_and_security_headers PASSED [ 80%]
tests/test_section12_reliability.py::test_async_import_sha256_cache_and_manual_crop PASSED [ 85%]
tests/test_section12_reliability.py::test_server_timer_idempotent_submit_and_soft_delete_undo PASSED [ 90%]
tests/test_section12_reliability.py::test_pydantic_validation_returns_400 PASSED [ 95%]
tests/test_section12_reliability.py::test_expired_attempt_auto_finalizes_in_background PASSED [100%]

=============================== warnings summary ===============================
<frozen importlib._bootstrap>:491
<frozen importlib._bootstrap>:491
  <frozen importlib._bootstrap>:491: DeprecationWarning: builtin type SwigPyPacked has no __module__ attribute

<frozen importlib._bootstrap>:491
<frozen importlib._bootstrap>:491
  <frozen importlib._bootstrap>:491: DeprecationWarning: builtin type SwigPyObject has no __module__ attribute

<frozen importlib._bootstrap>:491
  <frozen importlib._bootstrap>:491: DeprecationWarning: builtin type swigvarlink has no __module__ attribute

.venv/lib/python3.14/site-packages/fitz/__init__.py:17
  /Users/jatinchakrabarty/Downloads/WTC/.venv/lib/python3.14/site-packages/fitz/__init__.py:17: FutureWarning: The `fitz` API is deprecated and will be removed in future. Use `import pymupdf` instead.
    warnings.warn(

tests/test_full_api_coverage.py: 1 warning
tests/test_multiuser_and_security.py: 6 warnings
tests/test_scoring_and_api.py: 5 warnings
tests/test_section12_reliability.py: 5 warnings
  /Users/jatinchakrabarty/Downloads/WTC/.venv/lib/python3.14/site-packages/flask_login/login_manager.py:488: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
    expires = datetime.utcnow() + duration

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 21 passed, 23 warnings in 12.29s =======================
All 10 JS files verified.

=== Pytest Suite (Unit, API, Reliability & 10-PDF Corpus) ===
[PASS] Pytest Suite (Unit, API, Reliability & 10-PDF Corpus)

=== Frontend JS Global-Scope & Syntax Check ===
[PASS] Frontend JS Global-Scope & Syntax Check

ALL CHECKS PASSED
<sys>:0: DeprecationWarning: builtin type swigvarlink has no __module__ attribute
```

**Linters (`ruff`/`flake8`/`mypy`) & Playwright E2E:** NOT TESTED (not installed in environment).

### 5 Hand-Calculated Scoring Cases

| Case | Expected | Actual | Match |
| :--- | :---: | :---: | :---: |
| Case 1: All correct (+4/-1) | 16.0 | 16.0 | True |
| Case 2: 2 correct, 2 wrong (+4/-1) | 6.0 | 6.0 | True |
| Case 3: 1 correct, 1 wrong, 2 skipped (+4/-1) | 3.0 | 3.0 | True |
| Case 4: All wrong (+4/-1) | -4.0 | -4.0 | True |
| Case 5: 3 correct, 1 wrong (+2/-0.5) | 5.5 | 5.5 | True |

### Upload Hardening Tests

| Attack / Edge Case | HTTP Status | Raw JSON Response |
| :--- | :---: | :--- |
| Non-PDF renamed to .pdf | 400 | `{"error": "Invalid PDF file: missing %PDF header."}` |
| 0-byte PDF | 400 | `{"error": "Uploaded PDF file is empty."}` |
| Corrupt PDF | 400 | `{"error": "Failed to open file '/var/folders/r1/54kxr4c91yd_xbhl5y0d9hjr0000gn/T/tmpih8d2r_x/uploads/1adc4eef6ce9/b7b7c05997174d0685bdc792a628e335.pdf' as type pdf."}` |
| Password-protected PDF | 400 | `{"error": "This PDF is password-protected. Please unlock it before uploading."}` |
| 205-page PDF (>200 limit) | 400 | `{"error": "PDF has 205 pages, exceeding the 200-page limit."}` |

### Performance & Concurrency Measurements

- **Async Upload Response Time:** 5.31 ms (Target: < 300 ms)
- **Test Start Payload Size:** 1312 bytes (1-question sample)
- **10-Concurrent-User Load Test (20 requests):** All 200 OK = True, Avg = 5.59 ms, Max = 14.65 ms
- **Lighthouse (Desktop & Mobile):** NOT TESTED (`lighthouse` CLI not installed in environment).

---

## Report 3: Screens and UI Review

> **LIVE BROWSER SCREENSHOTS, AXE-CORE & LIGHTHOUSE: NOT TESTED.** Playwright (`playwright` / `npx playwright`) and Lighthouse are not installed on this host, and Chrome remote debugging (`DevToolsActivePort`) is not enabled on the user's Chrome profile.

### Static UI & Accessibility Code Audit

| Screen / File | Verified Behaviour | Static Findings / Risks |
| :--- | :--- | :--- |
| Auth Gate (`templates/index.html`) | Sign In / Sign Up tabs, Invite Code field, plain-language errors. | No password visibility toggle; no client-side min-length hint before submit. |
| Dashboard (`DashboardView.js`) | Hero stats, 4 Chart.js charts, 90-day heatmap, Deep Analysis modal. | Chart.js loaded eagerly via CDN in `index.html` instead of lazy-loaded per route. |
| Take Test (`TakeTestView.js`) | 1h/2h/3h tabs, async SSE upload, Validation banner, Manual Crop tool. | Manual crop uses mouse events only (`@mousedown/@mousemove/@mouseup`); touch events missing for mobile (ISS-011). |
| Exam Runner (`ExamRunnerView.js`) | No Submit button, server-authoritative timer, amber/red states, palette, offline sync badge. | Keyboard shortcuts work on desktop; mobile palette sits below question card. |
| Solutions (`SolutionsView.js`) | Answer key PDF + Manual Grid, Solutions PDF, filters, notes, star toggle. | Large solution lists are not windowed/paginated in DOM. |
| Error Analysis (`ErrorNotebookView.js`) | 1h/2h/3h/All tabs, spaced repetition toggle, Retry Mode, A4 print export, windowed 25-item render. | Clean A4 `@media print` rules in `styles.css`. |
| Settings & Admin (`SettingsView.js`) | Theme/accent, storage bar, JSON backup/restore, Diagnostics, Admin user/invite/reset-PW panel. | `confirm()` native dialog used on user delete. |

---

## Report 4: Parser Accuracy Report

- **Accuracy Formula:** `Question Detection Accuracy (%) = (Parsed Expected Questions / Total Expected Questions) * 100`
- **10-PDF Synthetic Corpus (`tests/test_corpus.py`):** 12 / 12 expected questions detected = **100.0%**
- **2 Strict Format V1 PDFs (Physics + Chemistry):** 5 / 5 questions + 5 / 5 answer keys + 5 / 5 solutions mapped = **100.0%**
- **Edge_Cases_Mixed.pdf:** 2 / 3 questions detected = **66.7%** (ISS-003: Q1 missed; duplicate Q3 not flagged in `summary_banner`)

| File | Pages | Expected | Parsed | Parse Time | Validation Banner |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `Format_V1_Physics.pdf` | 2 | 2 | 2 | 202.14 ms | 2 of 2 parsed cleanly. |
| `Format_V1_Chemistry.pdf` | 2 | 3 | 3 | 215.89 ms | 3 of 3 parsed cleanly. |
| `Edge_Cases_Mixed.pdf` | 3 | 3 | 2 | 900.94 ms | 2 of 2 parsed cleanly, 0 need attention. |

---

## Report 5: Complete Code Reference

### CSS Design Tokens
```css
/* ExamForge Design System — Light & Low-Glare Dark Themes + 4 Accent Palettes */

:root {
  --ef-font-heading: 'Outfit', system-ui, -apple-system, sans-serif;
  --ef-font-body: 'Inter', system-ui, -apple-system, sans-serif;
  --ef-font-mono: 'Fira Code', ui-monospace, monospace;

  --ef-bg: #f4f6fb;
  --ef-surface: #ffffff;
  --ef-surface-alt: #f8fafc;
  --ef-border: #e2e8f0;
  --ef-text: #1e293b;
  --ef-text-muted: #64748b;
  --ef-header-bg: #0f172a;
  --ef-header-text: #f1f5f9;
  --ef-shadow: 0 4px 20px rgba(15, 23, 42, 0.06);
  --ef-radius: 14px;
  --ef-radius-sm: 10px;

  --ef-accent: #4f46e5;
  --ef-accent-hover: #4338ca;
  --ef-accent-soft: rgba(79, 70, 229, 0.12);
  --ef-gradient: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
}

/* Accent Palettes */
[data-accent="indigo"] {
  --ef-accent: #4f46e5;
  --ef-accent-hover: #4338ca;
  --ef-accent-soft: rgba(79, 70, 229, 0.14);
  --ef-gradient: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
}
[data-accent="emerald"] {
  --ef-accent: #059669;
  --ef-accent-hover: #047857;
  --ef-accent-soft: rgba(5, 150, 105, 0.14);
  --ef-gradient: linear-gradient(135deg, #059669 0%, #10b981 100%);
}
[data-accent="purple"] {
  --ef-accent: #7c3aed;
  --ef-accent-hover: #6d28d9;
  --ef-accent-soft: rgba(124, 58, 237, 0.14);
  --ef-gradient: linear-gradient(135deg, #7c3aed 0%, #a855f7 100%);
}
[data-accent="amber"] {
  --ef-accent: #d97706;
  --ef-accent-hover: #b45309;
  --ef-accent-soft: rgba(217, 119, 6, 0.14);
  --ef-gradient: linear-gradient(135deg, #d97706 0%, #f59e0b 100%);
}

/* Low-glare Dark Theme (no pure black #000, no pure white #fff) */
[data-bs-theme="dark"] {
  --ef-bg: #111827;
  --ef-surface: #1e293b;
  --ef-surface-alt: #172033;
  --ef-border: #334155;
  --ef-text: #e2e8f0;
  --ef-text-muted: #94a3b8;
  --ef-header-bg: #0b1120;
  --ef-header-text: #e2e8f0;
  --ef-shadow: 0 6px 24px rgba(2, 6, 23, 0.4);
}

[v-cloak] { display: none !important; }

* {
  transition: background-color 200ms ease, border-color 200ms ease, color 150ms ease;
}
@media (prefers-reduced-motion: reduce) {
```

### Vue 3 Component Tree
```text
App (templates/index.html + static/js/app.js)
├── Auth Gate (Sign In / Sign Up + Invite Code)
├── 4-Step Onboarding Tour Modal
├── DashboardView (/)
├── TakeTestView (/take-test)
├── ExamRunnerView (/exam/:attemptId)
├── SolutionsView (/solutions)
├── ErrorNotebookView (/errors)
├── HelpView (/help)
└── SettingsView (/settings)
```

### File: `app.py` (1238 lines)
```py
   1: """ExamForge Flask Application — Multi-User Isolated & Deployment Ready."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import json
   6: import logging
   7: import os
   8: import random
   9: import secrets
  10: import time
  11: import uuid
  12: from collections import defaultdict
  13: from datetime import datetime, timedelta
  14: from functools import wraps
  15: from logging.handlers import RotatingFileHandler
  16: from pathlib import Path
  17: 
  18: from dotenv import load_dotenv
  19: from flask import Flask, Response as FlaskResponse, jsonify, render_template, request, send_file, send_from_directory
  20: from flask_compress import Compress
  21: from flask_cors import CORS
  22: from flask_login import LoginManager, current_user, login_required, login_user, logout_user
  23: from flask_migrate import Migrate
  24: from pydantic import ValidationError
  25: from sqlalchemy import text
  26: from werkzeug.middleware.proxy_fix import ProxyFix
  27: from werkzeug.utils import secure_filename
  28: 
  29: from models import Attempt, ErrorEntry, Exam, Note, ParseJob, Question, Response, Setting, User, db, utcnow
  30: from schemas import (
  31:     AutosaveSchema,
  32:     CropRegionSchema,
  33:     LoginSchema,
  34:     PublishExamSchema,
  35:     RegisterSchema,
  36:     UpdateErrorSchema,
  37:     UpdateExamSchema,
  38:     UpdateQuestionSchema,
  39: )
  40: from services.analytics import (
  41:     compute_next_review_at,
  42:     get_attempt_deep_analysis,
  43:     get_dashboard_summary,
  44: )
  45: from services.backup import ensure_daily_backup
  46: from services.importers.pdf_importer import PdfImporter, crop_page_region
  47: from services.job_manager import compute_sha256, get_job, submit_pdf_parse_job
  48: from services.seed import seed_demo_for_user
  49: 
  50: load_dotenv()
  51: 
  52: APP_VERSION = "1.3.0"
  53: DURATION_MAP = {"1h": 60, "2h": 120, "3h": 180}
  54: _RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
  55: 
  56: 
  57: def _check_rate_limit(key: str, max_calls: int = 30, window_sec: int = 60) -> bool:
  58:     now = time.time()
  59:     bucket = [t for t in _RATE_BUCKETS[key] if now - t < window_sec]
  60:     if len(bucket) >= max_calls:
  61:         _RATE_BUCKETS[key] = bucket
  62:         return False
  63:     bucket.append(now)
  64:     _RATE_BUCKETS[key] = bucket
  65:     return True
  66: 
  67: 
  68: def _is_answer_correct(question: Question, chosen: str | None) -> bool | None:
  69:     if not question.correct_option or not chosen:
  70:         return None
  71:     qtype = question.question_type or "single_correct"
  72:     expected = question.correct_option.strip()
  73:     actual = chosen.strip()
  74:     if qtype == "numerical":
  75:         try:
  76:             return abs(float(actual) - float(expected)) <= 1e-3
  77:         except ValueError:
  78:             return actual.lower() == expected.lower()
  79:     if qtype == "multiple_correct":
  80:         exp_set = {x.strip().upper() for x in expected.split(",") if x.strip()}
  81:         act_set = {x.strip().upper() for x in actual.split(",") if x.strip()}
  82:         return exp_set == act_set
  83:     return actual.upper() == expected.upper()
  84: 
  85: 
  86: def score_attempt_responses(attempt: Attempt) -> tuple[float, bool]:
  87:     exam = attempt.exam
  88:     active_qs = [q for q in exam.questions if q.deleted_at is None]
  89:     has_key = any(bool(q.correct_option) for q in active_qs)
  90:     total_score = 0.0
  91: 
  92:     for resp in attempt.responses:
  93:         q = resp.question
  94:         if not q or not q.correct_option:
  95:             resp.is_correct = None
  96:             continue
  97:         verdict = _is_answer_correct(q, resp.chosen_option)
  98:         resp.is_correct = verdict
  99:         if verdict is True:
 100:             total_score += float(exam.marks_correct)
 101:         elif verdict is False:
 102:             total_score -= float(exam.marks_negative)
 103: 
 104:     attempt.score = round(total_score, 2)
 105:     attempt.max_score = round(len(attempt.responses) * float(exam.marks_correct), 2)
 106:     return attempt.score, has_key
 107: 
 108: 
 109: def sync_error_entries_for_attempt(attempt: Attempt) -> None:
 110:     exam = attempt.exam
 111:     if not exam or not any(bool(q.correct_option) for q in exam.questions):
 112:         return
 113: 
 114:     for resp in attempt.responses:
 115:         q = resp.question
 116:         if not q or not q.correct_option:
 117:             continue
 118: 
 119:         if attempt.is_retry:
 120:             entries = ErrorEntry.query.filter_by(user_id=attempt.user_id, question_id=q.id).all()
 121:             for entry in entries:
 122:                 entry.times_retried += 1
 123:                 if resp.is_correct is True:
 124:                     if entry.status == "Unresolved":
 125:                         entry.status = "Revised"
 126:                     elif entry.status == "Revised" and entry.times_retried >= 2:
 127:                         entry.status = "Mastered"
 128:                     entry.next_review_at = compute_next_review_at(entry.times_retried)
 129:                 else:
 130:                     entry.status = "Unresolved"
 131:                     entry.next_review_at = compute_next_review_at(0)
 132:             continue
 133: 
 134:         if resp.is_correct is False or resp.chosen_option is None:
 135:             existing = ErrorEntry.query.filter_by(
 136:                 user_id=attempt.user_id, question_id=q.id, attempt_id=attempt.id
 137:             ).first()
 138:             if not existing:
 139:                 db.session.add(
 140:                     ErrorEntry(
 141:                         user_id=attempt.user_id,
 142:                         question_id=q.id,
 143:                         attempt_id=attempt.id,
 144:                         exam_type=exam.type,
 145:                         status="Unresolved",
 146:                         next_review_at=compute_next_review_at(0),
 147:                         times_retried=0,
 148:                     )
 149:                 )
 150: 
 151: 
 152: def finalize_expired_attempts(user_id: int | None = None) -> int:
 153:     now = utcnow()
 154:     query = Attempt.query.filter(
 155:         Attempt.status == "in_progress",
 156:         Attempt.ends_at.isnot(None),
 157:         Attempt.ends_at <= now,
 158:     )
 159:     if user_id is not None:
 160:         query = query.filter(Attempt.user_id == user_id)
 161:     expired = query.all()
 162:     for att in expired:
 163:         att.status = "submitted"
 164:         att.submitted_at = att.ends_at or now
 165:         att.remaining_sec = 0
 166:         score_attempt_responses(att)
 167:         sync_error_entries_for_attempt(att)
 168:     if expired:
 169:         db.session.commit()
 170:     return len(expired)
 171: 
 172: 
 173: def admin_required(fn):
 174:     @wraps(fn)
 175:     @login_required
 176:     def wrapper(*args, **kwargs):
 177:         if not current_user.is_admin:
 178:             return jsonify({"error": "Only the administrator can perform this action."}), 403
 179:         return fn(*args, **kwargs)
 180:     return wrapper
 181: 
 182: 
 183: def _get_active_invite_code(app: Flask) -> str:
 184:     row = Setting.query.filter_by(user_id=None, key="invite_code").first()
 185:     if row and row.value:
 186:         return row.value
 187:     return app.config["INVITE_CODE"]
 188: 
 189: 
 190: def create_app(test_config: dict | None = None) -> Flask:
 191:     app = Flask(__name__, instance_relative_config=True)
 192:     app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
 193: 
 194:     instance_dir = Path(os.getenv("PERSISTENT_DIR") or app.instance_path)
 195:     instance_dir.mkdir(parents=True, exist_ok=True)
 196:     upload_dir = Path(os.getenv("UPLOAD_DIR") or (instance_dir / "uploads"))
 197:     cache_dir = instance_dir / "cache"
 198:     backup_dir = instance_dir / "backups"
 199:     log_dir = instance_dir / "logs"
 200:     for d in (upload_dir, cache_dir, backup_dir, log_dir):
 201:         d.mkdir(parents=True, exist_ok=True)
 202: 
 203:     db_url = os.getenv("DATABASE_URL", "").strip()
 204:     if db_url.startswith("postgres://"):
 205:         db_url = db_url.replace("postgres://", "postgresql://", 1)
 206:     db_path = instance_dir / "examforge.db"
 207:     if not db_url:
 208:         db_url = f"sqlite:///{db_path}"
 209: 
 210:     max_upload_mb = int(os.getenv("MAX_UPLOAD_MB", "25"))
 211:     storage_quota_mb = int(os.getenv("STORAGE_QUOTA_MB", "200"))
 212: 
 213:     app.config.from_mapping(
 214:         SECRET_KEY=os.getenv("SECRET_KEY", "dev-examforge-secret-change-in-prod"),
 215:         INVITE_CODE=os.getenv("INVITE_CODE", "STUDY2026"),
 216:         SQLALCHEMY_DATABASE_URI=db_url,
 217:         SQLALCHEMY_TRACK_MODIFICATIONS=False,
 218:         MAX_CONTENT_LENGTH=(max_upload_mb + 1) * 1024 * 1024,
 219:         STORAGE_QUOTA_BYTES=storage_quota_mb * 1024 * 1024,
 220:         UPLOAD_FOLDER=str(upload_dir),
 221:         CACHE_FOLDER=str(cache_dir),
 222:         BACKUP_FOLDER=str(backup_dir),
 223:         DB_FILE_PATH=str(db_path),
 224:         SESSION_COOKIE_HTTPONLY=True,
 225:         SESSION_COOKIE_SAMESITE="Lax",
 226:         SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
 227:         COMPRESS_MIMETYPES=["text/html", "text/css", "application/json", "application/javascript"],
 228:     )
 229:     if test_config:
 230:         app.config.update(test_config)
 231: 
 232:     if not app.config.get("TESTING"):
 233:         handler = RotatingFileHandler(str(log_dir / "examforge.log"), maxBytes=2_000_000, backupCount=3)
 234:         handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
 235:         app.logger.addHandler(handler)
 236:         app.logger.setLevel(logging.INFO)
 237: 
 238:     allowed_origins = os.getenv("CORS_ORIGINS", "http://127.0.0.1:5050,http://localhost:5050").split(",")
 239:     CORS(app, supports_credentials=True, resources={r"/api/*": {"origins": allowed_origins}})
 240:     Compress(app)
 241:     db.init_app(app)
 242:     Migrate(app, db)
 243: 
 244:     login_manager = LoginManager()
 245:     login_manager.init_app(app)
 246: 
 247:     @login_manager.user_loader
 248:     def load_user(user_id: str):
 249:         return db.session.get(User, int(user_id))
 250: 
 251:     @login_manager.unauthorized_handler
 252:     def unauthorized():
 253:         return jsonify({"error": "Please sign in to continue."}), 401
 254: 
 255:     with app.app_context():
 256:         db.create_all()
 257:         if not app.config.get("TESTING") and db_url.startswith("sqlite"):
 258:             app.config["LAST_BACKUP_INFO"] = ensure_daily_backup(db_path, backup_dir)
 259: 
 260:     @app.after_request
 261:     def _security_and_cache_headers(resp):
 262:         resp.headers.setdefault("X-Content-Type-Options", "nosniff")
 263:         resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
 264:         resp.headers.setdefault(
 265:             "Content-Security-Policy",
 266:             "default-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com https://fonts.gstatic.com; "
 267:             "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
 268:             "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
 269:             "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:; "
 270:             "img-src 'self' data: blob:; "
 271:             "connect-src 'self';",
 272:         )
 273:         if request.path.startswith("/static/") or request.path.startswith("/uploads/"):
 274:             resp.headers["Cache-Control"] = "public, max-age=86400"
 275:         return resp
 276: 
 277:     @app.errorhandler(ValidationError)
 278:     def handle_pydantic_error(err: ValidationError):
 279:         return jsonify({"error": "Please check your input and try again.", "details": err.errors()}), 400
 280: 
 281:     @app.errorhandler(413)
 282:     def file_too_large(_err):
 283:         return jsonify({"error": "This file is too large. Please upload a PDF under 25 MB."}), 413
 284: 
 285:     @app.errorhandler(404)
 286:     def handle_not_found(_err):
 287:         if request.path.startswith("/api/"):
 288:             return jsonify({"error": "The requested item could not be found."}), 404
 289:         return render_template("index.html")
 290: 
 291:     @app.errorhandler(500)
 292:     def handle_server_error(err):
 293:         app.logger.exception("Unhandled server error: %s", err)
 294:         return jsonify({"error": "Something went wrong on our side. Please try again in a moment."}), 500
 295: 
 296:     @app.route("/")
 297:     def index():
 298:         return render_template("index.html")
 299: 
 300:     @app.route("/manifest.json")
 301:     def pwa_manifest():
 302:         return send_from_directory(os.path.join(app.root_path, "static"), "manifest.json")
 303: 
 304:     @app.route("/sw.js")
 305:     def pwa_sw():
 306:         resp = send_from_directory(os.path.join(app.root_path, "static"), "sw.js")
 307:         resp.headers["Content-Type"] = "application/javascript"
 308:         return resp
 309: 
 310:     @app.route("/uploads/<path:filename>")
 311:     @login_required
 312:     def serve_upload(filename: str):
 313:         return send_from_directory(app.config["UPLOAD_FOLDER"], filename)
 314: 
 315:     @app.get("/health")
 316:     def health_check():
 317:         try:
 318:             db.session.execute(text("SELECT 1"))
 319:             db_ok = True
 320:         except Exception:
 321:             db_ok = False
 322:         return jsonify({"status": "ok" if db_ok else "degraded", "version": APP_VERSION, "db": db_ok})
 323: 
 324:     # ------------------------------------------------------------------
 325:     # Authentication & Onboarding
 326:     # ------------------------------------------------------------------
 327:     @app.post("/api/auth/register")
 328:     def register():
 329:         body = RegisterSchema.model_validate(request.get_json(silent=True) or {})
 330:         expected_code = _get_active_invite_code(app)
 331:         if body.invite_code.strip() != expected_code:
 332:             return jsonify({"error": "That invite code is not valid. Ask your friend for the current invite code."}), 403
 333: 
 334:         uname = body.username.strip().lower()
 335:         if User.query.filter_by(username=uname).first():
 336:             return jsonify({"error": "That username is already taken. Please pick another one."}), 409
 337: 
 338:         is_first = User.query.count() == 0
 339:         user = User(username=uname, is_admin=is_first, active=True)
 340:         user.set_password(body.password)
 341:         db.session.add(user)
 342:         db.session.commit()
 343: 
 344:         seed_demo_for_user(user.id)
 345:         login_user(user, remember=True)
 346:         return jsonify({"user": user.to_dict(app.config["STORAGE_QUOTA_BYTES"])}), 201
 347: 
 348:     @app.post("/api/auth/login")
 349:     def login():
 350:         body = LoginSchema.model_validate(request.get_json(silent=True) or {})
 351:         uname = body.username.strip().lower()
 352:         user = User.query.filter_by(username=uname).first()
 353:         if not user or not user.check_password(body.password):
 354:             return jsonify({"error": "Incorrect username or password. Please try again."}), 401
 355:         if not user.active:
 356:             return jsonify({"error": "This account has been disabled. Contact the administrator."}), 403
 357:         login_user(user, remember=True)
 358:         return jsonify({"user": user.to_dict(app.config["STORAGE_QUOTA_BYTES"])})
 359: 
 360:     @app.post("/api/auth/logout")
 361:     @login_required
 362:     def logout():
 363:         logout_user()
 364:         return jsonify({"logged_out": True})
 365: 
 366:     @app.get("/api/auth/me")
 367:     def auth_me():
 368:         if not current_user.is_authenticated:
 369:             return jsonify({"authenticated": False, "user": None})
 370:         return jsonify({"authenticated": True, "user": current_user.to_dict(app.config["STORAGE_QUOTA_BYTES"])})
 371: 
 372:     @app.post("/api/auth/onboarding-done")
 373:     @login_required
 374:     def mark_onboarding_done():
 375:         current_user.onboarding_done = True
 376:         db.session.commit()
 377:         return jsonify({"onboarding_done": True})
 378: 
 379:     # ------------------------------------------------------------------
 380:     # Admin Endpoints (First User)
 381:     # ------------------------------------------------------------------
 382:     @app.get("/api/admin/users")
 383:     @admin_required
 384:     def admin_list_users():
 385:         users = User.query.order_by(User.created_at.asc()).all()
 386:         return jsonify({
 387:             "users": [u.to_dict(app.config["STORAGE_QUOTA_BYTES"]) for u in users],
 388:             "invite_code": _get_active_invite_code(app),
 389:         })
 390: 
 391:     @app.post("/api/admin/users/<int:uid>/toggle")
 392:     @admin_required
 393:     def admin_toggle_user(uid: int):
 394:         u = db.session.get(User, uid)
 395:         if not u:
 396:             return jsonify({"error": "User not found."}), 404
 397:         if u.id == current_user.id:
 398:             return jsonify({"error": "You cannot disable your own admin account."}), 400
 399:         u.active = not u.active
 400:         db.session.commit()
 401:         return jsonify({"user": u.to_dict(app.config["STORAGE_QUOTA_BYTES"])})
 402: 
 403:     @app.delete("/api/admin/users/<int:uid>")
 404:     @admin_required
 405:     def admin_delete_user(uid: int):
 406:         u = db.session.get(User, uid)
 407:         if not u:
 408:             return jsonify({"error": "User not found."}), 404
 409:         if u.id == current_user.id:
 410:             return jsonify({"error": "You cannot delete your own admin account."}), 400
 411:         ErrorEntry.query.filter_by(user_id=u.id).delete()
 412:         Response.query.filter_by(user_id=u.id).delete()
 413:         Attempt.query.filter_by(user_id=u.id).delete()
 414:         Note.query.filter_by(user_id=u.id).delete()
 415:         Exam.query.filter_by(user_id=u.id).delete()
 416:         Setting.query.filter_by(user_id=u.id).delete()
 417:         ParseJob.query.filter_by(user_id=u.id).delete()
 418:         db.session.delete(u)
 419:         db.session.commit()
 420:         return jsonify({"deleted": True})
 421: 
 422:     @app.post("/api/admin/users/<int:uid>/reset-password")
 423:     @admin_required
 424:     def admin_reset_password(uid: int):
 425:         u = db.session.get(User, uid)
 426:         if not u:
 427:             return jsonify({"error": "User not found."}), 404
 428:         temp_pw = secrets.token_urlsafe(8)
 429:         u.set_password(temp_pw)
 430:         db.session.commit()
 431:         return jsonify({"username": u.username, "temporary_password": temp_pw})
 432: 
 433:     @app.post("/api/admin/invite-code/regenerate")
 434:     @admin_required
 435:     def admin_regen_invite():
 436:         new_code = f"STUDY-{secrets.token_hex(3).upper()}"
 437:         Setting.set_many(None, {"invite_code": new_code})
 438:         return jsonify({"invite_code": new_code})
 439: 
 440:     @app.get("/api/admin/backup")
 441:     @admin_required
 442:     def admin_download_backup():
 443:         db_file = Path(app.config["DB_FILE_PATH"])
 444:         if not db_file.exists():
 445:             return jsonify({"error": "Database file not available for download."}), 404
 446:         return send_file(str(db_file), as_attachment=True, download_name="examforge_backup.db")
 447: 
 448:     # ------------------------------------------------------------------
 449:     # Diagnostics (Per-user)
 450:     # ------------------------------------------------------------------
 451:     @app.get("/api/diagnostics")
 452:     @login_required
 453:     def diagnostics():
 454:         jobs = ParseJob.query.filter_by(user_id=current_user.id).order_by(ParseJob.created_at.desc()).limit(10).all()
 455:         total_jobs = ParseJob.query.filter_by(user_id=current_user.id).count()
 456:         cache_hits = ParseJob.query.filter_by(user_id=current_user.id, cache_hit=True).count()
 457:         last_report = {}
 458:         if jobs:
 459:             try:
 460:                 last_report = json.loads(jobs[0].report_json or "{}")
 461:             except Exception:
 462:                 last_report = {}
 463:         return jsonify({
 464:             "version": APP_VERSION,
 465:             "total_parses": total_jobs,
 466:             "cache_hits": cache_hits,
 467:             "last_parse_report": last_report,
 468:             "last_filename": jobs[0].filename if jobs else None,
 469:             "backup": app.config.get("LAST_BACKUP_INFO", {}),
 470:         })
 471: 
 472:     # ------------------------------------------------------------------
 473:     # PDF Import (Per-user storage quota + Background worker + Cache)
 474:     # ------------------------------------------------------------------
 475:     @app.post("/api/import")
 476:     @login_required
 477:     def import_questions():
 478:         if not app.config.get("TESTING") and not _check_rate_limit(f"u{current_user.id}", max_calls=30, window_sec=60):
 479:             return jsonify({"error": "You are uploading too quickly. Please wait a minute and try again."}), 429
 480: 
 481:         source = (request.form.get("source") or (request.json.get("source") if request.is_json else None) or "pdf").strip().lower()
 482:         if source != "pdf":
 483:             return jsonify({"error": f"Import source '{source}' is not enabled in Phase 1. Only PDF upload is supported."}), 400
 484: 
 485:         if "file" not in request.files:
 486:             return jsonify({"error": "Please choose a PDF file to upload."}), 400
 487:         file = request.files["file"]
 488:         if not file or not file.filename:
 489:             return jsonify({"error": "No PDF file selected."}), 400
 490: 
 491:         orig_name = secure_filename(file.filename)
 492:         if not orig_name.lower().endswith(".pdf"):
 493:             return jsonify({"error": "Please upload a PDF file (.pdf). Other file types are not supported."}), 400
 494: 
 495:         job_id = uuid.uuid4().hex[:12]
 496:         job_dir = Path(app.config["UPLOAD_FOLDER"]) / job_id
 497:         job_dir.mkdir(parents=True, exist_ok=True)
 498:         saved_pdf = job_dir / f"{uuid.uuid4().hex}.pdf"
 499:         file.save(str(saved_pdf))
 500: 
 501:         file_size = saved_pdf.stat().st_size
 502:         quota = app.config["STORAGE_QUOTA_BYTES"]
 503:         if current_user.storage_bytes + file_size > quota:
 504:             saved_pdf.unlink(missing_ok=True)
 505:             return jsonify({"error": "You have reached your 200 MB storage limit. Delete old tests in Take Test to free up space."}), 413
 506: 
 507:         current_user.storage_bytes += file_size
 508:         db.session.commit()
 509: 
 510:         ocr_lang = (request.form.get("ocr_lang") or "eng").strip()
 511:         is_async = request.form.get("async") == "1"
 512:         file_hash = compute_sha256(saved_pdf)
 513: 
 514:         job_state = submit_pdf_parse_job(
 515:             job_id=job_id,
 516:             pdf_path=saved_pdf,
 517:             filename=orig_name,
 518:             upload_dir=app.config["UPLOAD_FOLDER"],
 519:             cache_dir=app.config["CACHE_FOLDER"],
 520:             ocr_lang=ocr_lang,
 521:             sha256=file_hash,
 522:         )
 523: 
 524:         if is_async:
 525:             if job_state["status"] == "completed" and job_state.get("result"):
 526:                 _record_parse_job(job_id, current_user.id, orig_name, file_hash, True, job_state["result"])
 527:             return jsonify({
 528:                 "job_id": job_id,
 529:                 "status": job_state["status"],
 530:                 "cache_hit": job_state["cache_hit"],
 531:                 "result": job_state.get("result"),
 532:             }), 202
 533: 
 534:         deadline = time.time() + 45.0
 535:         while time.time() < deadline:
 536:             cur = get_job(job_id)
 537:             if cur and cur["status"] == "completed":
 538:                 res = cur["result"]
 539:                 _record_parse_job(job_id, current_user.id, orig_name, file_hash, cur["cache_hit"], res)
 540:                 return jsonify(res)
 541:             if cur and cur["status"] == "failed":
 542:                 return jsonify({"error": cur["error"] or "Could not read this PDF. Please check that it is a valid PDF."}), 400
 543:             time.sleep(0.05)
 544: 
 545:         return jsonify({"error": "This PDF took too long to process. Try a smaller file."}), 504
 546: 
 547:     def _record_parse_job(job_id: str, user_id: int, filename: str, sha256: str, cache_hit: bool, result: dict) -> None:
 548:         if db.session.get(ParseJob, job_id):
 549:             return
 550:         report = result.get("validation_report") or {}
 551:         db.session.add(
 552:             ParseJob(
 553:                 id=job_id,
 554:                 user_id=user_id,
 555:                 filename=filename,
 556:                 sha256=sha256,
 557:                 status="completed",
 558:                 cache_hit=cache_hit,
 559:                 report_json=json.dumps(report),
 560:             )
 561:         )
 562:         db.session.commit()
 563: 
 564:     @app.get("/api/import/status/<job_id>")
 565:     @login_required
 566:     def import_status(job_id: str):
 567:         cur = get_job(job_id)
 568:         if not cur:
 569:             return jsonify({"error": "Import job not found."}), 404
 570:         if cur["status"] == "completed" and cur.get("result"):
 571:             _record_parse_job(job_id, current_user.id, cur["filename"], cur["sha256"], cur["cache_hit"], cur["result"])
 572:         return jsonify(cur)
 573: 
 574:     @app.get("/api/import/stream/<job_id>")
 575:     @login_required
 576:     def import_stream(job_id: str):
 577:         def _events():
 578:             for _ in range(300):
 579:                 cur = get_job(job_id)
 580:                 if not cur:
 581:                     yield f"data: {json.dumps({'status': 'not_found'})}\n\n"
 582:                     break
 583:                 payload = {"status": cur["status"], "pages_done": cur["pages_done"], "total_pages": cur["total_pages"], "cache_hit": cur["cache_hit"]}
 584:                 if cur["status"] == "completed":
 585:                     payload["result"] = cur["result"]
 586:                     yield f"data: {json.dumps(payload)}\n\n"
 587:                     break
 588:                 if cur["status"] == "failed":
 589:                     payload["error"] = cur["error"]
 590:                     yield f"data: {json.dumps(payload)}\n\n"
 591:                     break
 592:                 yield f"data: {json.dumps(payload)}\n\n"
 593:                 time.sleep(0.2)
 594: 
 595:         return FlaskResponse(_events(), mimetype="text/event-stream")
 596: 
 597:     @app.post("/api/import/crop")
 598:     @login_required
 599:     def manual_crop_question():
 600:         body = CropRegionSchema.model_validate(request.get_json(silent=True) or {})
 601:         out_rel = crop_page_region(app.config["UPLOAD_FOLDER"], body.page_image_path, body.x, body.y, body.w, body.h)
 602:         return jsonify({"image_path": out_rel})
 603: 
 604:     # ------------------------------------------------------------------
 605:     # Exams CRUD (Filtered by current_user.id)
 606:     # ------------------------------------------------------------------
 607:     @app.post("/api/exams/publish")
 608:     @login_required
 609:     def publish_exam():
 610:         payload = PublishExamSchema.model_validate(request.get_json(silent=True) or {})
 611:         exam = Exam(
 612:             user_id=current_user.id,
 613:             title=payload.title.strip(),
 614:             type=payload.type,
 615:             duration_min=payload.duration_min or DURATION_MAP[payload.type],
 616:             marks_correct=payload.marks_correct,
 617:             marks_negative=payload.marks_negative,
 618:             shuffle_questions=payload.shuffle_questions,
 619:             shuffle_options=payload.shuffle_options,
 620:             source=payload.source,
 621:             pdf_filename=payload.pdf_filename,
 622:         )
 623:         db.session.add(exam)
 624:         db.session.flush()
 625: 
 626:         for idx, qd in enumerate(payload.questions, start=1):
 627:             normalized_opts = {k: str(qd.options.get(k, "")).strip() for k in ("A", "B", "C", "D")}
 628:             q = Question(
 629:                 exam_id=exam.id,
 630:                 number=qd.number or idx,
 631:                 question_type=qd.question_type or "single_correct",
 632:                 text=qd.text.strip() or f"Question {idx}",
 633:                 image_path=qd.image_path,
 634:                 page_image_path=qd.page_image_path,
 635:                 is_snapshot=qd.is_snapshot,
 636:                 correct_option=(qd.correct_option or "").strip() or None,
 637:                 explanation=qd.explanation.strip(),
 638:                 subject=qd.subject.strip() or "General",
 639:                 topic=qd.topic.strip() or "General",
 640:                 confidence=qd.confidence,
 641:             )
 642:             q.options = normalized_opts
 643:             db.session.add(q)
 644: 
 645:         db.session.commit()
 646:         return jsonify({"exam": exam.to_dict(include_questions=True)}), 201
 647: 
 648:     @app.get("/api/exams")
 649:     @login_required
 650:     def list_exams():
 651:         finalize_expired_attempts(current_user.id)
 652:         exam_type = request.args.get("type")
 653:         page = max(1, request.args.get("page", 1, type=int))
 654:         per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))
 655:         query = Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).order_by(Exam.created_at.desc())
 656:         if exam_type in DURATION_MAP:
 657:             query = query.filter_by(type=exam_type)
 658:         pag = query.paginate(page=page, per_page=per_page, error_out=False)
 659:         return jsonify({"exams": [e.to_dict() for e in pag.items], "total": pag.total, "page": page})
 660: 
 661:     @app.get("/api/exams/<int:exam_id>")
 662:     @login_required
 663:     def get_exam(exam_id: int):
 664:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
 665:         if not exam:
 666:             return jsonify({"error": "Test not found."}), 404
 667:         return jsonify({"exam": exam.to_dict(include_questions=True)})
 668: 
 669:     @app.patch("/api/exams/<int:exam_id>")
 670:     @login_required
 671:     def update_exam(exam_id: int):
 672:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
 673:         if not exam:
 674:             return jsonify({"error": "Test not found."}), 404
 675:         body = UpdateExamSchema.model_validate(request.get_json(silent=True) or {})
 676:         for field, val in body.model_dump(exclude_none=True).items():
 677:             setattr(exam, field, val)
 678:         db.session.commit()
 679:         return jsonify({"exam": exam.to_dict()})
 680: 
 681:     @app.delete("/api/exams/<int:exam_id>")
 682:     @login_required
 683:     def delete_exam(exam_id: int):
 684:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).first()
 685:         if not exam:
 686:             return jsonify({"error": "Test not found."}), 404
 687:         exam.deleted_at = utcnow()
 688:         db.session.commit()
 689:         return jsonify({"deleted": True, "can_undo": True, "exam_id": exam_id})
 690: 
 691:     @app.post("/api/exams/<int:exam_id>/restore")
 692:     @login_required
 693:     def restore_exam(exam_id: int):
 694:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).first()
 695:         if not exam:
 696:             return jsonify({"error": "Test not found."}), 404
 697:         exam.deleted_at = None
 698:         db.session.commit()
 699:         return jsonify({"restored": True, "exam": exam.to_dict()})
 700: 
 701:     # ------------------------------------------------------------------
 702:     # Attempts (Filtered by current_user.id)
 703:     # ------------------------------------------------------------------
 704:     @app.post("/api/exams/<int:exam_id>/attempts")
 705:     @login_required
 706:     def start_or_resume_attempt(exam_id: int):
 707:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
 708:         if not exam:
 709:             return jsonify({"error": "Test not found."}), 404
 710:         data = request.get_json(silent=True) or {}
 711:         if not data.get("force_new", False):
 712:             existing = Attempt.query.filter_by(user_id=current_user.id, exam_id=exam.id, status="in_progress").first()
 713:             if existing:
 714:                 return jsonify({"attempt_id": existing.id, "resumed": True})
 715: 
 716:         now = utcnow()
 717:         active_qs = [q for q in exam.questions if q.deleted_at is None]
 718:         attempt = Attempt(
 719:             user_id=current_user.id,
 720:             exam_id=exam.id,
 721:             started_at=now,
 722:             ends_at=now + timedelta(minutes=exam.duration_min),
 723:             status="in_progress",
 724:             max_score=round(len(active_qs) * float(exam.marks_correct), 2),
 725:             remaining_sec=exam.duration_min * 60,
 726:         )
 727:         db.session.add(attempt)
 728:         db.session.flush()
 729: 
 730:         for q in active_qs:
 731:             db.session.add(
 732:                 Response(
 733:                     user_id=current_user.id,
 734:                     attempt_id=attempt.id,
 735:                     question_id=q.id,
 736:                     status="not_visited",
 737:                     marked=False,
 738:                     time_spent_sec=0,
 739:                     updated_at=now,
 740:                 )
 741:             )
 742:         db.session.commit()
 743:         return jsonify({"attempt_id": attempt.id, "resumed": False}), 201
 744: 
 745:     @app.get("/api/attempts")
 746:     @login_required
 747:     def list_attempts():
 748:         finalize_expired_attempts(current_user.id)
 749:         page = max(1, request.args.get("page", 1, type=int))
 750:         per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))
 751:         pag = Attempt.query.filter_by(user_id=current_user.id).order_by(Attempt.started_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
 752:         return jsonify({"attempts": [a.to_dict() for a in pag.items], "total": pag.total})
 753: 
 754:     @app.get("/api/attempts/<int:attempt_id>")
 755:     @login_required
 756:     def get_attempt(attempt_id: int):
 757:         finalize_expired_attempts(current_user.id)
 758:         attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
 759:         if not attempt:
 760:             return jsonify({"error": "Attempt not found."}), 404
 761:         exam = attempt.exam
 762:         include_answer = attempt.status == "submitted"
 763: 
 764:         resp_map = {r.question_id: r for r in attempt.responses}
 765:         ordered_qs = [q for q in exam.questions if q.deleted_at is None]
 766:         if exam.shuffle_questions and attempt.status == "in_progress":
 767:             random.Random(attempt.id).shuffle(ordered_qs)
 768: 
 769:         questions_out = []
 770:         for q in ordered_qs:
 771:             if attempt.is_retry and q.id not in resp_map:
 772:                 continue
 773:             qd = q.to_dict(include_answer=include_answer)
 774:             r = resp_map.get(q.id)
 775:             qd["response"] = r.to_dict() if r else None
 776:             questions_out.append(qd)
 777: 
 778:         return jsonify({"attempt": attempt.to_dict(), "exam": exam.to_dict(), "questions": questions_out})
 779: 
 780:     @app.post("/api/attempts/<int:attempt_id>/autosave")
 781:     @login_required
 782:     def autosave_attempt(attempt_id: int):
 783:         attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
 784:         if not attempt:
 785:             return jsonify({"error": "Attempt not found."}), 404
 786:         if attempt.status == "submitted":
 787:             return jsonify({"error": "This test has already ended."}), 400
 788: 
 789:         body = AutosaveSchema.model_validate(request.get_json(silent=True) or {})
 790:         if body.time_spent_sec is not None:
 791:             attempt.time_spent_sec = body.time_spent_sec
 792:         if body.tab_switches is not None:
 793:             attempt.tab_switches = body.tab_switches
 794:         attempt.remaining_sec = attempt.authoritative_remaining_sec()
 795: 
 796:         resp_map = {r.question_id: r for r in attempt.responses}
 797:         now = utcnow()
 798:         for item in body.responses:
 799:             r = resp_map.get(item.question_id)
 800:             if not r:
 801:                 continue
 802:             if item.updated_at:
 803:                 try:
 804:                     client_ts = datetime.fromisoformat(item.updated_at.replace("Z", "+00:00")).replace(tzinfo=None)
 805:                     if r.updated_at and client_ts < r.updated_at:
 806:                         continue
 807:                     r.updated_at = client_ts
 808:                 except ValueError:
 809:                     r.updated_at = now
 810:             else:
 811:                 r.updated_at = now
 812: 
 813:             r.chosen_option = item.chosen_option or None
 814:             r.marked = item.marked
 815:             r.status = item.status or r.status
 816:             r.time_spent_sec = item.time_spent_sec
 817: 
 818:         db.session.commit()
 819:         return jsonify({"saved": True, "remaining_sec": attempt.authoritative_remaining_sec(), "server_now": utcnow().isoformat()})
 820: 
 821:     @app.post("/api/attempts/<int:attempt_id>/submit")
 822:     @login_required
 823:     def submit_attempt(attempt_id: int):
 824:         attempt = Attempt.query.filter_by(id=attempt_id, user_id=current_user.id).first()
 825:         if not attempt:
 826:             return jsonify({"error": "Attempt not found."}), 404
 827:         if attempt.status == "submitted":
 828:             return jsonify({"attempt": attempt.to_dict(), "has_answer_key": any(bool(q.correct_option) for q in attempt.exam.questions), "is_personal_best": False})
 829: 
 830:         body = AutosaveSchema.model_validate(request.get_json(silent=True) or {})
 831:         if body.time_spent_sec is not None:
 832:             attempt.time_spent_sec = body.time_spent_sec
 833:         if body.tab_switches is not None:
 834:             attempt.tab_switches = body.tab_switches
 835:         if body.responses:
 836:             resp_map = {r.question_id: r for r in attempt.responses}
 837:             for item in body.responses:
 838:                 r = resp_map.get(item.question_id)
 839:                 if r:
 840:                     r.chosen_option = item.chosen_option or None
 841:                     r.marked = item.marked
 842:                     r.status = item.status or r.status
 843:                     r.time_spent_sec = item.time_spent_sec
 844: 
 845:         prev_best = (
 846:             db.session.query(db.func.max(Attempt.score))
 847:             .filter(Attempt.user_id == current_user.id, Attempt.exam_id == attempt.exam_id, Attempt.status == "submitted", Attempt.id != attempt.id)
 848:             .scalar()
 849:         )
 850: 
 851:         attempt.status = "submitted"
 852:         attempt.submitted_at = utcnow()
 853:         attempt.remaining_sec = 0
 854:         score, has_key = score_attempt_responses(attempt)
 855:         sync_error_entries_for_attempt(attempt)
 856:         db.session.commit()
 857: 
 858:         is_personal_best = bool(has_key and (prev_best is None or score > prev_best))
 859:         return jsonify({"attempt": attempt.to_dict(), "has_answer_key": has_key, "is_personal_best": is_personal_best})
 860: 
 861:     # ------------------------------------------------------------------
 862:     # Answer Key, Solutions & Questions (Filtered by current_user.id)
 863:     # ------------------------------------------------------------------
 864:     @app.post("/api/exams/<int:exam_id>/answer-key")
 865:     @login_required
 866:     def apply_answer_key(exam_id: int):
 867:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
 868:         if not exam:
 869:             return jsonify({"error": "Test not found."}), 404
 870:         answers: dict[int, str] = {}
 871: 
 872:         if request.is_json:
 873:             raw = (request.get_json(silent=True) or {}).get("answers") or {}
 874:             for k, v in raw.items():
 875:                 val = str(v or "").strip()
 876:                 if val:
 877:                     answers[int(k)] = val
 878:         elif "file" in request.files:
 879:             file = request.files["file"]
 880:             safe_name = secure_filename(file.filename or "answer_key.pdf")
 881:             tmp_path = Path(app.config["UPLOAD_FOLDER"]) / f"ak_{uuid.uuid4().hex[:8]}_{safe_name}"
 882:             file.save(str(tmp_path))
 883:             try:
 884:                 answers = PdfImporter.parse_answer_key_pdf(tmp_path)
 885:             except ValueError as exc:
 886:                 return jsonify({"error": str(exc)}), 400
 887:         else:
 888:             return jsonify({"error": "Please upload an answer-key PDF or fill in the manual grid."}), 400
 889: 
 890:         if not answers:
 891:             return jsonify({"error": "We couldn't find any answers (A/B/C/D) in that file."}), 400
 892: 
 893:         updated = 0
 894:         for q in exam.questions:
 895:             if q.number in answers:
 896:                 q.correct_option = answers[q.number]
 897:                 updated += 1
 898: 
 899:         for att in exam.attempts:
 900:             if att.status == "submitted":
 901:                 score_attempt_responses(att)
 902:                 sync_error_entries_for_attempt(att)
 903: 
 904:         db.session.commit()
 905:         return jsonify({"updated_questions": updated, "answers": answers})
 906: 
 907:     @app.post("/api/exams/<int:exam_id>/solutions")
 908:     @login_required
 909:     def upload_solutions_pdf(exam_id: int):
 910:         exam = Exam.query.filter_by(id=exam_id, user_id=current_user.id).filter(Exam.deleted_at.is_(None)).first()
 911:         if not exam:
 912:             return jsonify({"error": "Test not found."}), 404
 913:         if "file" not in request.files:
 914:             return jsonify({"error": "Please select a solutions PDF file."}), 400
 915: 
 916:         file = request.files["file"]
 917:         safe_name = secure_filename(file.filename or "solutions.pdf")
 918:         tmp_path = Path(app.config["UPLOAD_FOLDER"]) / f"sol_{uuid.uuid4().hex[:8]}_{safe_name}"
 919:         file.save(str(tmp_path))
 920: 
 921:         try:
 922:             parsed = PdfImporter.parse_solutions_pdf(tmp_path, upload_dir=app.config["UPLOAD_FOLDER"])
 923:         except ValueError as exc:
 924:             return jsonify({"error": str(exc)}), 400
 925: 
 926:         solutions_map: dict[int, str] = parsed.get("solutions", {})
 927:         sol_pages: list[str] = parsed.get("page_images", [])
 928:         mapped_count = 0
 929: 
 930:         for idx, q in enumerate(exam.questions):
 931:             if q.number in solutions_map and solutions_map[q.number].strip():
 932:                 q.explanation = solutions_map[q.number].strip()
 933:                 mapped_count += 1
 934:             elif sol_pages and not q.page_image_path:
 935:                 q.page_image_path = sol_pages[min(idx, len(sol_pages) - 1)]
 936: 
 937:         db.session.commit()
 938:         return jsonify({"mapped_count": mapped_count, "total_questions": len(exam.questions), "fallback_pages": sol_pages})
 939: 
 940:     @app.patch("/api/questions/<int:question_id>")
 941:     @login_required
 942:     def update_question(question_id: int):
 943:         q = Question.query.join(Exam).filter(Question.id == question_id, Exam.user_id == current_user.id, Question.deleted_at.is_(None)).first()
 944:         if not q:
 945:             return jsonify({"error": "Question not found."}), 404
 946:         body = UpdateQuestionSchema.model_validate(request.get_json(silent=True) or {})
 947: 
 948:         if body.starred is not None:
 949:             q.starred = body.starred
 950:         if "correct_option" in (request.get_json(silent=True) or {}):
 951:             q.correct_option = body.correct_option
 952:         if body.explanation is not None:
 953:             q.explanation = body.explanation
 954:         if body.subject is not None:
 955:             q.subject = body.subject.strip() or "General"
 956:         if body.topic is not None:
 957:             q.topic = body.topic.strip() or "General"
 958:         if body.note is not None:
 959:             if q.note_rel:
 960:                 q.note_rel.text = body.note
 961:                 q.note_rel.deleted_at = None
 962:             else:
 963:                 db.session.add(Note(user_id=current_user.id, question_id=q.id, text=body.note))
 964:             for err in q.error_entries:
 965:                 if err.user_id == current_user.id:
 966:                     err.note = body.note
 967: 
 968:         db.session.commit()
 969:         return jsonify({"question": q.to_dict(include_answer=True)})
 970: 
 971:     @app.delete("/api/questions/<int:question_id>")
 972:     @login_required
 973:     def delete_question(question_id: int):
 974:         q = Question.query.join(Exam).filter(Question.id == question_id, Exam.user_id == current_user.id).first()
 975:         if not q:
 976:             return jsonify({"error": "Question not found."}), 404
 977:         q.deleted_at = utcnow()
 978:         db.session.commit()
 979:         return jsonify({"deleted": True, "can_undo": True, "question_id": question_id})
 980: 
 981:     @app.post("/api/questions/<int:question_id>/restore")
 982:     @login_required
 983:     def restore_question(question_id: int):
 984:         q = Question.query.join(Exam).filter(Question.id == question_id, Exam.user_id == current_user.id).first()
 985:         if not q:
 986:             return jsonify({"error": "Question not found."}), 404
 987:         q.deleted_at = None
 988:         db.session.commit()
 989:         return jsonify({"restored": True, "question": q.to_dict()})
 990: 
 991:     # ------------------------------------------------------------------
 992:     # Analytics, Errors, Search, Settings, Backup (Per-user)
 993:     # ------------------------------------------------------------------
 994:     @app.get("/api/analytics/summary")
 995:     @login_required
 996:     def analytics_summary():
 997:         finalize_expired_attempts(current_user.id)
 998:         exam_type = request.args.get("type", "all")
 999:         return jsonify(get_dashboard_summary(current_user.id, exam_type))
1000: 
1001:     @app.get("/api/analytics/attempt/<int:attempt_id>")
1002:     @login_required
1003:     def analytics_attempt(attempt_id: int):
1004:         return jsonify(get_attempt_deep_analysis(attempt_id, current_user.id))
1005: 
1006:     @app.get("/api/errors")
1007:     @login_required
1008:     def list_errors():
1009:         finalize_expired_attempts(current_user.id)
1010:         exam_type = request.args.get("type", "all")
1011:         subject = request.args.get("subject", "").strip()
1012:         status = request.args.get("status", "").strip()
1013:         tag = request.args.get("tag", "").strip()
1014:         query_text = request.args.get("q", "").strip().lower()
1015:         due_today = request.args.get("due_today") == "1"
1016:         page = max(1, request.args.get("page", 1, type=int))
1017:         per_page = min(200, max(1, request.args.get("per_page", 100, type=int)))
1018: 
1019:         q = ErrorEntry.query.filter_by(user_id=current_user.id).order_by(ErrorEntry.created_at.desc())
1020:         if exam_type in DURATION_MAP:
1021:             q = q.filter(ErrorEntry.exam_type == exam_type)
1022:         if status:
1023:             q = q.filter(ErrorEntry.status == status)
1024:         if tag:
1025:             q = q.filter(ErrorEntry.reason_tag == tag)
1026:         if due_today:
1027:             q = q.filter(
1028:                 ErrorEntry.status != "Mastered",
1029:                 (ErrorEntry.next_review_at.is_(None)) | (ErrorEntry.next_review_at <= utcnow()),
1030:             )
1031: 
1032:         entries = q.all()
1033:         if subject:
1034:             entries = [e for e in entries if e.question and e.question.subject.lower() == subject.lower()]
1035:         if query_text:
1036:             entries = [
1037:                 e
1038:                 for e in entries
1039:                 if (e.question and query_text in e.question.text.lower())
1040:                 or query_text in (e.note or "").lower()
1041:                 or (e.question and query_text in e.question.topic.lower())
1042:             ]
1043: 
1044:         total = len(entries)
1045:         start = (page - 1) * per_page
1046:         sliced = entries[start : start + per_page]
1047:         return jsonify({"errors": [e.to_dict() for e in sliced], "total": total, "page": page})
1048: 
1049:     @app.patch("/api/errors/<int:error_id>")
1050:     @login_required
1051:     def update_error(error_id: int):
1052:         entry = ErrorEntry.query.filter_by(id=error_id, user_id=current_user.id).first()
1053:         if not entry:
1054:             return jsonify({"error": "Error entry not found."}), 404
1055:         body = UpdateErrorSchema.model_validate(request.get_json(silent=True) or {})
1056:         if body.reason_tag is not None:
1057:             entry.reason_tag = body.reason_tag or None
1058:         if body.status is not None:
1059:             entry.status = body.status
1060:         if body.note is not None:
1061:             entry.note = body.note
1062:             if entry.question:
1063:                 if entry.question.note_rel:
1064:                     entry.question.note_rel.text = entry.note
1065:                     entry.question.note_rel.deleted_at = None
1066:                 else:
1067:                     db.session.add(Note(user_id=current_user.id, question_id=entry.question.id, text=entry.note))
1068:         db.session.commit()
1069:         return jsonify({"error_entry": entry.to_dict()})
1070: 
1071:     @app.post("/api/errors/retry")
1072:     @login_required
1073:     def create_retry_quiz():
1074:         data = request.get_json(silent=True) or {}
1075:         error_ids = data.get("error_ids") or []
1076:         exam_type = data.get("exam_type", "all")
1077: 
1078:         query = ErrorEntry.query.filter_by(user_id=current_user.id)
1079:         if error_ids:
1080:             query = query.filter(ErrorEntry.id.in_(error_ids))
1081:         elif exam_type in DURATION_MAP:
1082:             query = query.filter(ErrorEntry.exam_type == exam_type, ErrorEntry.status != "Mastered")
1083:         else:
1084:             query = query.filter(ErrorEntry.status != "Mastered")
1085: 
1086:         entries = query.all()
1087:         unique_questions: list[Question] = []
1088:         seen_qids: set[int] = set()
1089:         for e in entries:
1090:             if e.question and e.question.deleted_at is None and e.question.id not in seen_qids:
1091:                 seen_qids.add(e.question.id)
1092:                 unique_questions.append(e.question)
1093: 
1094:         if not unique_questions:
1095:             return jsonify({"error": "No unresolved error questions available to practice right now."}), 400
1096: 
1097:         base_exam = unique_questions[0].exam
1098:         now = utcnow()
1099:         rem_sec = max(len(unique_questions) * 90, 300)
1100:         attempt = Attempt(
1101:             user_id=current_user.id,
1102:             exam_id=base_exam.id,
1103:             started_at=now,
1104:             ends_at=now + timedelta(seconds=rem_sec),
1105:             status="in_progress",
1106:             max_score=round(len(unique_questions) * float(base_exam.marks_correct), 2),
1107:             remaining_sec=rem_sec,
1108:             is_retry=True,
1109:         )
1110:         db.session.add(attempt)
1111:         db.session.flush()
1112: 
1113:         for q in unique_questions:
1114:             db.session.add(
1115:                 Response(
1116:                     user_id=current_user.id,
1117:                     attempt_id=attempt.id,
1118:                     question_id=q.id,
1119:                     status="not_visited",
1120:                     marked=False,
1121:                     time_spent_sec=0,
1122:                     updated_at=now,
1123:                 )
1124:             )
1125:         db.session.commit()
1126:         return jsonify({"attempt_id": attempt.id, "question_count": len(unique_questions)}), 201
1127: 
1128:     @app.get("/api/search")
1129:     @login_required
1130:     def global_search():
1131:         q_str = (request.args.get("q") or "").strip().lower()
1132:         if not q_str:
1133:             return jsonify({"results": []})
1134: 
1135:         results = []
1136:         for q in Question.query.join(Exam).filter(Exam.user_id == current_user.id, Question.deleted_at.is_(None)).all():
1137:             note_txt = q.note_rel.text if q.note_rel and q.note_rel.deleted_at is None else ""
1138:             if q_str in q.text.lower() or q_str in note_txt.lower() or q_str in q.subject.lower() or q_str in q.topic.lower():
1139:                 results.append({
1140:                     "question_id": q.id,
1141:                     "exam_id": q.exam_id,
1142:                     "exam_title": q.exam.title if q.exam else "",
1143:                     "number": q.number,
1144:                     "subject": q.subject,
1145:                     "topic": q.topic,
1146:                     "text": q.text,
1147:                     "note": note_txt,
1148:                     "starred": q.starred,
1149:                 })
1150:         return jsonify({"results": results[:40]})
1151: 
1152:     @app.get("/api/settings")
1153:     @login_required
1154:     def get_settings():
1155:         return jsonify({"settings": Setting.get_all_dict(current_user.id)})
1156: 
1157:     @app.put("/api/settings")
1158:     @login_required
1159:     def update_settings():
1160:         data = request.get_json(silent=True) or {}
1161:         Setting.set_many(current_user.id, data)
1162:         return jsonify({"settings": Setting.get_all_dict(current_user.id)})
1163: 
1164:     @app.get("/api/backup/export")
1165:     @login_required
1166:     def export_backup():
1167:         payload = {
1168:             "exported_at": utcnow().isoformat(),
1169:             "settings": Setting.get_all_dict(current_user.id),
1170:             "exams": [e.to_dict(include_questions=True) for e in Exam.query.filter_by(user_id=current_user.id).filter(Exam.deleted_at.is_(None)).all()],
1171:             "attempts": [a.to_dict() for a in Attempt.query.filter_by(user_id=current_user.id).all()],
1172:             "errors": [
1173:                 {
1174:                     "question_id": e.question_id,
1175:                     "attempt_id": e.attempt_id,
1176:                     "exam_type": e.exam_type,
1177:                     "reason_tag": e.reason_tag,
1178:                     "status": e.status,
1179:                     "note": e.note,
1180:                     "times_retried": e.times_retried,
1181:                 }
1182:                 for e in ErrorEntry.query.filter_by(user_id=current_user.id).all()
1183:             ],
1184:         }
1185:         return jsonify(payload)
1186: 
1187:     @app.post("/api/backup/import")
1188:     @login_required
1189:     def import_backup():
1190:         data = request.get_json(silent=True) or {}
1191:         if "settings" in data and isinstance(data["settings"], dict):
1192:             Setting.set_many(current_user.id, data["settings"])
1193: 
1194:         imported_exams = 0
1195:         for ed in data.get("exams") or []:
1196:             exam = Exam(
1197:                 user_id=current_user.id,
1198:                 title=ed.get("title", "Imported Exam"),
1199:                 type=ed.get("type", "1h"),
1200:                 duration_min=int(ed.get("duration_min", 60)),
1201:                 marks_correct=float(ed.get("marks_correct", 4.0)),
1202:                 marks_negative=float(ed.get("marks_negative", 0.0)),
1203:                 shuffle_questions=bool(ed.get("shuffle_questions", False)),
1204:                 shuffle_options=bool(ed.get("shuffle_options", False)),
1205:                 source=ed.get("source", "pdf"),
1206:                 pdf_filename=ed.get("pdf_filename"),
1207:             )
1208:             db.session.add(exam)
1209:             db.session.flush()
1210:             for qd in ed.get("questions") or []:
1211:                 q = Question(
1212:                     exam_id=exam.id,
1213:                     number=int(qd.get("number", 1)),
1214:                     question_type=qd.get("question_type", "single_correct"),
1215:                     text=qd.get("text", ""),
1216:                     image_path=qd.get("image_path"),
1217:                     page_image_path=qd.get("page_image_path"),
1218:                     is_snapshot=bool(qd.get("is_snapshot", False)),
1219:                     correct_option=qd.get("correct_option"),
1220:                     explanation=qd.get("explanation", ""),
1221:                     subject=qd.get("subject", "General"),
1222:                     topic=qd.get("topic", "General"),
1223:                     confidence=float(qd.get("confidence", 1.0)),
1224:                     starred=bool(qd.get("starred", False)),
1225:                 )
1226:                 q.options = qd.get("options") or {}
1227:                 db.session.add(q)
1228:             imported_exams += 1
1229: 
1230:         db.session.commit()
1231:         return jsonify({"imported_exams": imported_exams})
1232: 
1233:     return app
1234: 
1235: 
1236: if __name__ == "__main__":
1237:     application = create_app()
1238:     application.run(host="127.0.0.1", port=5050, debug=True)
```

### File: `wsgi.py` (7 lines)
```py
   1: """WSGI entry point for Gunicorn / PythonAnywhere / Waitress."""
   2: 
   3: from app import create_app
   4: 
   5: app = create_app()
   6: application = app
   7: 
```

### File: `schemas.py` (101 lines)
```py
   1: """Pydantic request validation schemas for ExamForge REST API."""
   2: 
   3: from __future__ import annotations
   4: 
   5: from typing import Literal
   6: from pydantic import BaseModel, Field, field_validator
   7: 
   8: 
   9: class QuestionInput(BaseModel):
  10:     number: int = Field(ge=1, default=1)
  11:     question_type: str = "single_correct"
  12:     text: str = Field(default="")
  13:     options: dict[str, str] = Field(default_factory=dict)
  14:     correct_option: str | None = None
  15:     explanation: str = ""
  16:     subject: str = "General"
  17:     topic: str = "General"
  18:     confidence: float = Field(default=1.0, ge=0.0, le=1.0)
  19:     image_path: str | None = None
  20:     page_image_path: str | None = None
  21:     is_snapshot: bool = False
  22: 
  23: 
  24: class PublishExamSchema(BaseModel):
  25:     title: str = Field(min_length=1, max_length=200)
  26:     type: Literal["1h", "2h", "3h"] = "1h"
  27:     duration_min: int | None = Field(default=None, ge=1, le=600)
  28:     marks_correct: float = Field(default=4.0, ge=0.0, le=100.0)
  29:     marks_negative: float = Field(default=0.0, ge=0.0, le=100.0)
  30:     shuffle_questions: bool = False
  31:     shuffle_options: bool = False
  32:     source: str = "pdf"
  33:     pdf_filename: str | None = None
  34:     questions: list[QuestionInput] = Field(min_length=1)
  35: 
  36: 
  37: class UpdateExamSchema(BaseModel):
  38:     title: str | None = Field(default=None, min_length=1, max_length=200)
  39:     marks_correct: float | None = Field(default=None, ge=0.0, le=100.0)
  40:     marks_negative: float | None = Field(default=None, ge=0.0, le=100.0)
  41:     shuffle_questions: bool | None = None
  42:     shuffle_options: bool | None = None
  43: 
  44: 
  45: class ResponseItemSchema(BaseModel):
  46:     question_id: int
  47:     chosen_option: str | None = None
  48:     marked: bool = False
  49:     status: str = "not_visited"
  50:     time_spent_sec: int = Field(default=0, ge=0)
  51:     updated_at: str | None = None
  52: 
  53: 
  54: class AutosaveSchema(BaseModel):
  55:     remaining_sec: int | None = Field(default=None, ge=0)
  56:     time_spent_sec: int | None = Field(default=None, ge=0)
  57:     tab_switches: int | None = Field(default=None, ge=0)
  58:     responses: list[ResponseItemSchema] = Field(default_factory=list)
  59: 
  60: 
  61: class CropRegionSchema(BaseModel):
  62:     page_image_path: str = Field(min_length=1)
  63:     x: float = Field(ge=0.0, le=1.0)
  64:     y: float = Field(ge=0.0, le=1.0)
  65:     w: float = Field(gt=0.0, le=1.0)
  66:     h: float = Field(gt=0.0, le=1.0)
  67: 
  68: 
  69: class UpdateQuestionSchema(BaseModel):
  70:     starred: bool | None = None
  71:     correct_option: str | None = None
  72:     explanation: str | None = None
  73:     subject: str | None = None
  74:     topic: str | None = None
  75:     note: str | None = None
  76: 
  77:     @field_validator("correct_option")
  78:     @classmethod
  79:     def clean_correct(cls, v: str | None) -> str | None:
  80:         if v is None:
  81:             return None
  82:         s = v.strip()
  83:         return s if s else None
  84: 
  85: 
  86: class UpdateErrorSchema(BaseModel):
  87:     reason_tag: str | None = None
  88:     status: Literal["Unresolved", "Revised", "Mastered"] | None = None
  89:     note: str | None = None
  90: 
  91: 
  92: class RegisterSchema(BaseModel):
  93:     username: str = Field(min_length=2, max_length=60)
  94:     password: str = Field(min_length=4, max_length=128)
  95:     invite_code: str = Field(min_length=1, max_length=64)
  96: 
  97: 
  98: class LoginSchema(BaseModel):
  99:     username: str = Field(min_length=1, max_length=60)
 100:     password: str = Field(min_length=1, max_length=128)
 101: 
```

### File: `models.py` (360 lines)
```py
   1: """SQLAlchemy database models, multi-user isolation, and SQLite WAL mode setup."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import json
   6: from datetime import datetime, timezone
   7: import bcrypt
   8: from flask_login import UserMixin
   9: from flask_sqlalchemy import SQLAlchemy
  10: from sqlalchemy import event
  11: from sqlalchemy.engine import Engine
  12: 
  13: db = SQLAlchemy()
  14: 
  15: 
  16: def utcnow() -> datetime:
  17:     """Return current UTC datetime (naive for SQLite/Postgres compatibility)."""
  18:     return datetime.now(timezone.utc).replace(tzinfo=None)
  19: 
  20: 
  21: @event.listens_for(Engine, "connect")
  22: def _set_sqlite_pragmas(dbapi_connection, _connection_record):
  23:     """Enable SQLite WAL mode, foreign keys, and NORMAL sync when using SQLite."""
  24:     if dbapi_connection.__class__.__module__.startswith("sqlite3"):
  25:         try:
  26:             cursor = dbapi_connection.cursor()
  27:             cursor.execute("PRAGMA journal_mode=WAL;")
  28:             cursor.execute("PRAGMA synchronous=NORMAL;")
  29:             cursor.execute("PRAGMA foreign_keys=ON;")
  30:             cursor.close()
  31:         except Exception:
  32:             pass
  33: 
  34: 
  35: class User(UserMixin, db.Model):
  36:     __tablename__ = "users"
  37: 
  38:     id = db.Column(db.Integer, primary_key=True)
  39:     username = db.Column(db.String(80), unique=True, nullable=False, index=True)
  40:     password_hash = db.Column(db.String(255), nullable=False)
  41:     is_admin = db.Column(db.Boolean, nullable=False, default=False)
  42:     active = db.Column(db.Boolean, nullable=False, default=True)
  43:     storage_bytes = db.Column(db.Integer, nullable=False, default=0)
  44:     onboarding_done = db.Column(db.Boolean, nullable=False, default=False)
  45:     created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
  46: 
  47:     @property
  48:     def is_active(self) -> bool:  # Flask-Login required property
  49:         return bool(self.active)
  50: 
  51:     def set_password(self, password: str) -> None:
  52:         self.password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
  53: 
  54:     def check_password(self, password: str) -> bool:
  55:         try:
  56:             return bcrypt.checkpw(password.encode("utf-8"), self.password_hash.encode("utf-8"))
  57:         except Exception:
  58:             return False
  59: 
  60:     def to_dict(self, storage_limit_bytes: int = 200 * 1024 * 1024) -> dict:
  61:         return {
  62:             "id": self.id,
  63:             "username": self.username,
  64:             "is_admin": bool(self.is_admin),
  65:             "is_active": bool(self.active),
  66:             "storage_bytes": int(self.storage_bytes or 0),
  67:             "storage_limit_bytes": storage_limit_bytes,
  68:             "onboarding_done": bool(self.onboarding_done),
  69:             "created_at": self.created_at.isoformat() if self.created_at else None,
  70:         }
  71: 
  72: 
  73: class Exam(db.Model):
  74:     __tablename__ = "exams"
  75: 
  76:     id = db.Column(db.Integer, primary_key=True)
  77:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
  78:     title = db.Column(db.String(200), nullable=False)
  79:     type = db.Column(db.String(10), nullable=False, default="1h", index=True)
  80:     duration_min = db.Column(db.Integer, nullable=False, default=60)
  81:     marks_correct = db.Column(db.Float, nullable=False, default=4.0)
  82:     marks_negative = db.Column(db.Float, nullable=False, default=0.0)
  83:     shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
  84:     shuffle_options = db.Column(db.Boolean, nullable=False, default=False)
  85:     source = db.Column(db.String(20), nullable=False, default="pdf")
  86:     pdf_filename = db.Column(db.String(255), nullable=True)
  87:     created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
  88:     deleted_at = db.Column(db.DateTime, nullable=True, index=True)
  89: 
  90:     questions = db.relationship(
  91:         "Question", backref="exam", cascade="all, delete-orphan", order_by="Question.number", lazy=True
  92:     )
  93:     attempts = db.relationship(
  94:         "Attempt", backref="exam", cascade="all, delete-orphan", order_by="Attempt.started_at.desc()", lazy=True
  95:     )
  96: 
  97:     def to_dict(self, include_questions: bool = False) -> dict:
  98:         active_qs = [q for q in self.questions if q.deleted_at is None]
  99:         submitted = [a for a in self.attempts if a.status == "submitted"]
 100:         best_score = max((a.score for a in submitted), default=None)
 101:         in_progress = next((a for a in self.attempts if a.status == "in_progress"), None)
 102:         data = {
 103:             "id": self.id,
 104:             "user_id": self.user_id,
 105:             "title": self.title,
 106:             "type": self.type,
 107:             "duration_min": self.duration_min,
 108:             "marks_correct": self.marks_correct,
 109:             "marks_negative": self.marks_negative,
 110:             "shuffle_questions": self.shuffle_questions,
 111:             "shuffle_options": self.shuffle_options,
 112:             "source": self.source,
 113:             "pdf_filename": self.pdf_filename,
 114:             "created_at": self.created_at.isoformat() if self.created_at else None,
 115:             "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
 116:             "question_count": len(active_qs),
 117:             "attempt_count": len(submitted),
 118:             "best_score": best_score,
 119:             "max_score": round(len(active_qs) * self.marks_correct, 2),
 120:             "in_progress_attempt_id": in_progress.id if in_progress else None,
 121:             "has_answer_key": any(bool(q.correct_option) for q in active_qs),
 122:         }
 123:         if include_questions:
 124:             data["questions"] = [q.to_dict() for q in active_qs]
 125:         return data
 126: 
 127: 
 128: class Question(db.Model):
 129:     __tablename__ = "questions"
 130: 
 131:     id = db.Column(db.Integer, primary_key=True)
 132:     exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
 133:     number = db.Column(db.Integer, nullable=False, index=True)
 134:     question_type = db.Column(db.String(30), nullable=False, default="single_correct")
 135:     text = db.Column(db.Text, nullable=False)
 136:     image_path = db.Column(db.String(255), nullable=True)
 137:     page_image_path = db.Column(db.String(255), nullable=True)
 138:     is_snapshot = db.Column(db.Boolean, nullable=False, default=False)
 139:     options_json = db.Column(db.Text, nullable=False, default="{}")
 140:     correct_option = db.Column(db.String(60), nullable=True)
 141:     explanation = db.Column(db.Text, nullable=True)
 142:     subject = db.Column(db.String(100), nullable=False, default="General", index=True)
 143:     topic = db.Column(db.String(100), nullable=False, default="General")
 144:     confidence = db.Column(db.Float, nullable=False, default=1.0)
 145:     starred = db.Column(db.Boolean, nullable=False, default=False)
 146:     deleted_at = db.Column(db.DateTime, nullable=True, index=True)
 147: 
 148:     note_rel = db.relationship("Note", backref="question", uselist=False, cascade="all, delete-orphan", lazy=True)
 149:     responses = db.relationship("Response", backref="question", cascade="all, delete-orphan", lazy=True)
 150:     error_entries = db.relationship("ErrorEntry", backref="question", cascade="all, delete-orphan", lazy=True)
 151: 
 152:     @property
 153:     def options(self) -> dict[str, str]:
 154:         try:
 155:             parsed = json.loads(self.options_json or "{}")
 156:             return parsed if isinstance(parsed, dict) else {}
 157:         except (ValueError, TypeError):
 158:             return {}
 159: 
 160:     @options.setter
 161:     def options(self, value: dict[str, str]) -> None:
 162:         self.options_json = json.dumps(value or {}, ensure_ascii=False)
 163: 
 164:     def to_dict(self, include_answer: bool = True) -> dict:
 165:         note_txt = ""
 166:         if self.note_rel and self.note_rel.deleted_at is None:
 167:             note_txt = self.note_rel.text
 168:         data = {
 169:             "id": self.id,
 170:             "exam_id": self.exam_id,
 171:             "number": self.number,
 172:             "question_type": self.question_type or "single_correct",
 173:             "text": self.text,
 174:             "image_path": self.image_path,
 175:             "page_image_path": self.page_image_path,
 176:             "is_snapshot": bool(self.is_snapshot),
 177:             "options": self.options,
 178:             "subject": self.subject,
 179:             "topic": self.topic,
 180:             "confidence": round(float(self.confidence or 0.0), 2),
 181:             "starred": bool(self.starred),
 182:             "note": note_txt,
 183:         }
 184:         if include_answer:
 185:             data["correct_option"] = self.correct_option
 186:             data["explanation"] = self.explanation or ""
 187:         return data
 188: 
 189: 
 190: class Attempt(db.Model):
 191:     __tablename__ = "attempts"
 192: 
 193:     id = db.Column(db.Integer, primary_key=True)
 194:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
 195:     exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False, index=True)
 196:     started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
 197:     ends_at = db.Column(db.DateTime, nullable=True)
 198:     submitted_at = db.Column(db.DateTime, nullable=True, index=True)
 199:     status = db.Column(db.String(20), nullable=False, default="in_progress", index=True)
 200:     score = db.Column(db.Float, nullable=False, default=0.0)
 201:     max_score = db.Column(db.Float, nullable=False, default=0.0)
 202:     time_spent_sec = db.Column(db.Integer, nullable=False, default=0)
 203:     remaining_sec = db.Column(db.Integer, nullable=False, default=0)
 204:     tab_switches = db.Column(db.Integer, nullable=False, default=0)
 205:     is_retry = db.Column(db.Boolean, nullable=False, default=False)
 206: 
 207:     responses = db.relationship("Response", backref="attempt", cascade="all, delete-orphan", lazy=True)
 208: 
 209:     def authoritative_remaining_sec(self) -> int:
 210:         if self.status == "submitted":
 211:             return 0
 212:         if self.ends_at is not None:
 213:             delta = (self.ends_at - utcnow()).total_seconds()
 214:             return max(0, int(delta))
 215:         return max(0, int(self.remaining_sec or 0))
 216: 
 217:     def to_dict(self) -> dict:
 218:         correct_count = sum(1 for r in self.responses if r.is_correct is True)
 219:         wrong_count = sum(1 for r in self.responses if r.chosen_option and r.is_correct is False)
 220:         skipped_count = max(0, len(self.responses) - correct_count - wrong_count)
 221:         return {
 222:             "id": self.id,
 223:             "user_id": self.user_id,
 224:             "exam_id": self.exam_id,
 225:             "exam_title": self.exam.title if self.exam else "",
 226:             "exam_type": self.exam.type if self.exam else "1h",
 227:             "started_at": self.started_at.isoformat() if self.started_at else None,
 228:             "ends_at": self.ends_at.isoformat() if self.ends_at else None,
 229:             "server_now": utcnow().isoformat(),
 230:             "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
 231:             "status": self.status,
 232:             "score": round(float(self.score or 0.0), 2),
 233:             "max_score": round(float(self.max_score or 0.0), 2),
 234:             "time_spent_sec": self.time_spent_sec,
 235:             "remaining_sec": self.authoritative_remaining_sec(),
 236:             "tab_switches": self.tab_switches,
 237:             "is_retry": self.is_retry,
 238:             "correct_count": correct_count,
 239:             "wrong_count": wrong_count,
 240:             "skipped_count": skipped_count,
 241:             "total_questions": len(self.responses),
 242:         }
 243: 
 244: 
 245: class Response(db.Model):
 246:     __tablename__ = "responses"
 247: 
 248:     id = db.Column(db.Integer, primary_key=True)
 249:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
 250:     attempt_id = db.Column(db.Integer, db.ForeignKey("attempts.id"), nullable=False, index=True)
 251:     question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
 252:     chosen_option = db.Column(db.String(60), nullable=True)
 253:     status = db.Column(db.String(30), nullable=False, default="not_visited")
 254:     marked = db.Column(db.Boolean, nullable=False, default=False)
 255:     time_spent_sec = db.Column(db.Integer, nullable=False, default=0)
 256:     is_correct = db.Column(db.Boolean, nullable=True)
 257:     updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)
 258: 
 259:     def to_dict(self) -> dict:
 260:         return {
 261:             "id": self.id,
 262:             "attempt_id": self.attempt_id,
 263:             "question_id": self.question_id,
 264:             "chosen_option": self.chosen_option,
 265:             "status": self.status,
 266:             "marked": bool(self.marked),
 267:             "time_spent_sec": self.time_spent_sec,
 268:             "is_correct": self.is_correct,
 269:             "updated_at": self.updated_at.isoformat() if self.updated_at else None,
 270:         }
 271: 
 272: 
 273: class ErrorEntry(db.Model):
 274:     __tablename__ = "error_entries"
 275: 
 276:     id = db.Column(db.Integer, primary_key=True)
 277:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
 278:     question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
 279:     attempt_id = db.Column(db.Integer, db.ForeignKey("attempts.id"), nullable=False, index=True)
 280:     exam_type = db.Column(db.String(10), nullable=False, default="1h", index=True)
 281:     reason_tag = db.Column(db.String(50), nullable=True, index=True)
 282:     status = db.Column(db.String(20), nullable=False, default="Unresolved", index=True)
 283:     note = db.Column(db.Text, nullable=False, default="")
 284:     next_review_at = db.Column(db.DateTime, nullable=True, index=True)
 285:     times_retried = db.Column(db.Integer, nullable=False, default=0)
 286:     created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
 287: 
 288:     attempt = db.relationship("Attempt", lazy=True)
 289: 
 290:     def to_dict(self) -> dict:
 291:         q = self.question
 292:         resp = None
 293:         if self.attempt_id and q:
 294:             resp = Response.query.filter_by(attempt_id=self.attempt_id, question_id=q.id).first()
 295:         return {
 296:             "id": self.id,
 297:             "question_id": self.question_id,
 298:             "attempt_id": self.attempt_id,
 299:             "exam_id": q.exam_id if q else None,
 300:             "exam_title": q.exam.title if q and q.exam else "",
 301:             "exam_type": self.exam_type,
 302:             "reason_tag": self.reason_tag or "",
 303:             "status": self.status,
 304:             "note": self.note or (q.note_rel.text if q and q.note_rel and q.note_rel.deleted_at is None else ""),
 305:             "next_review_at": self.next_review_at.isoformat() if self.next_review_at else None,
 306:             "times_retried": self.times_retried,
 307:             "created_at": self.created_at.isoformat() if self.created_at else None,
 308:             "chosen_option": resp.chosen_option if resp else None,
 309:             "time_spent_sec": resp.time_spent_sec if resp else 0,
 310:             "question": q.to_dict(include_answer=True) if q else None,
 311:         }
 312: 
 313: 
 314: class Note(db.Model):
 315:     __tablename__ = "notes"
 316: 
 317:     id = db.Column(db.Integer, primary_key=True)
 318:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
 319:     question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), unique=True, nullable=False)
 320:     text = db.Column(db.Text, nullable=False, default="")
 321:     updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
 322:     deleted_at = db.Column(db.DateTime, nullable=True)
 323: 
 324: 
 325: class Setting(db.Model):
 326:     __tablename__ = "settings"
 327:     __table_args__ = (db.UniqueConstraint("user_id", "key", name="uq_user_setting_key"),)
 328: 
 329:     id = db.Column(db.Integer, primary_key=True)
 330:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
 331:     key = db.Column(db.String(100), nullable=False, index=True)
 332:     value = db.Column(db.Text, nullable=False, default="")
 333: 
 334:     @classmethod
 335:     def get_all_dict(cls, user_id: int | None) -> dict[str, str]:
 336:         return {row.key: row.value for row in cls.query.filter_by(user_id=user_id).all()}
 337: 
 338:     @classmethod
 339:     def set_many(cls, user_id: int | None, updates: dict) -> None:
 340:         for k, v in updates.items():
 341:             row = cls.query.filter_by(user_id=user_id, key=str(k)).first()
 342:             val_str = json.dumps(v) if isinstance(v, (bool, dict, list)) else str(v)
 343:             if row:
 344:                 row.value = val_str
 345:             else:
 346:                 db.session.add(cls(user_id=user_id, key=str(k), value=val_str))
 347:         db.session.commit()
 348: 
 349: 
 350: class ParseJob(db.Model):
 351:     __tablename__ = "parse_jobs"
 352: 
 353:     id = db.Column(db.String(32), primary_key=True)
 354:     user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
 355:     filename = db.Column(db.String(255), nullable=False)
 356:     sha256 = db.Column(db.String(64), nullable=False, index=True)
 357:     status = db.Column(db.String(20), nullable=False, default="queued")
 358:     cache_hit = db.Column(db.Boolean, nullable=False, default=False)
 359:     report_json = db.Column(db.Text, nullable=False, default="{}")
 360:     created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
```

### File: `services/__init__.py` (2 lines)
```py
   1: """Service layer package for ExamForge."""
   2: 
```

### File: `services/analytics.py` (273 lines)
```py
   1: """Per-user analytics, insights, spaced repetition, and per-test deep analysis."""
   2: 
   3: from __future__ import annotations
   4: 
   5: from collections import defaultdict
   6: from datetime import date, datetime, timedelta
   7: 
   8: from models import Attempt, ErrorEntry, Exam, Setting, utcnow
   9: 
  10: REVIEW_INTERVALS_DAYS = [1, 3, 7, 21]
  11: 
  12: 
  13: def compute_next_review_at(times_retried: int, base_time: datetime | None = None) -> datetime:
  14:     now = base_time or utcnow()
  15:     idx = min(max(times_retried, 0), len(REVIEW_INTERVALS_DAYS) - 1)
  16:     return now + timedelta(days=REVIEW_INTERVALS_DAYS[idx])
  17: 
  18: 
  19: def estimate_question_difficulty(time_spent_sec: int, ideal_sec: float, is_correct: bool | None) -> str:
  20:     if is_correct is True:
  21:         if time_spent_sec <= ideal_sec * 0.85:
  22:             return "Easy"
  23:         if time_spent_sec <= ideal_sec * 1.4:
  24:             return "Medium"
  25:         return "Hard"
  26:     if is_correct is False:
  27:         return "Medium" if time_spent_sec < ideal_sec * 0.6 else "Hard"
  28:     return "Medium"
  29: 
  30: 
  31: def _compute_streak(attempts: list[Attempt]) -> int:
  32:     active_days = {(a.submitted_at or a.started_at).date() for a in attempts if a.submitted_at or a.started_at}
  33:     if not active_days:
  34:         return 0
  35:     today = utcnow().date()
  36:     cursor = today if today in active_days else (today - timedelta(days=1))
  37:     if cursor not in active_days:
  38:         return 0
  39:     streak = 0
  40:     while cursor in active_days:
  41:         streak += 1
  42:         cursor -= timedelta(days=1)
  43:     return streak
  44: 
  45: 
  46: def get_dashboard_summary(user_id: int, exam_type: str = "all") -> dict:
  47:     """Build hero stats, chart datasets, heatmap, and insights strictly for user_id."""
  48:     query = Attempt.query.filter_by(user_id=user_id, status="submitted").join(Exam)
  49:     if exam_type in {"1h", "2h", "3h"}:
  50:         query = query.filter(Exam.type == exam_type)
  51:     attempts = query.order_by(Attempt.submitted_at.asc()).all()
  52: 
  53:     all_submitted = Attempt.query.filter_by(user_id=user_id, status="submitted").all()
  54:     streak_days = _compute_streak(all_submitted)
  55: 
  56:     tests_taken = len(attempts)
  57:     total_study_time_sec = sum(a.time_spent_sec or 0 for a in attempts)
  58: 
  59:     score_pcts: list[float] = []
  60:     score_trend: list[dict] = []
  61:     correct_total = 0
  62:     wrong_total = 0
  63:     skipped_total = 0
  64:     correct_times: list[int] = []
  65:     wrong_times: list[int] = []
  66:     ideal_times: list[float] = []
  67: 
  68:     subject_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"correct": 0, "wrong": 0, "skipped": 0})
  69:     topic_misses: dict[str, int] = defaultdict(int)
  70: 
  71:     for att in attempts:
  72:         pct = round((att.score / att.max_score) * 100, 1) if att.max_score else 0.0
  73:         score_pcts.append(pct)
  74:         dt_label = (att.submitted_at or att.started_at).strftime("%b %d")
  75:         score_trend.append(
  76:             {
  77:                 "attempt_id": att.id,
  78:                 "label": f"{att.exam.title[:18]} ({dt_label})",
  79:                 "date": dt_label,
  80:                 "score_pct": pct,
  81:                 "score": round(att.score, 2),
  82:                 "max_score": round(att.max_score, 2),
  83:                 "exam_type": att.exam.type,
  84:             }
  85:         )
  86:         q_count = max(len(att.responses), 1)
  87:         ideal_times.append((att.exam.duration_min * 60) / q_count)
  88: 
  89:         for r in att.responses:
  90:             subj = r.question.subject if r.question else "General"
  91:             topic = r.question.topic if r.question else "General"
  92:             if r.is_correct is True:
  93:                 correct_total += 1
  94:                 subject_stats[subj]["correct"] += 1
  95:                 if r.time_spent_sec:
  96:                     correct_times.append(r.time_spent_sec)
  97:             elif r.chosen_option and r.is_correct is False:
  98:                 wrong_total += 1
  99:                 subject_stats[subj]["wrong"] += 1
 100:                 topic_misses[f"{subj}: {topic}"] += 1
 101:                 if r.time_spent_sec:
 102:                     wrong_times.append(r.time_spent_sec)
 103:             else:
 104:                 skipped_total += 1
 105:                 subject_stats[subj]["skipped"] += 1
 106: 
 107:     attempted_total = correct_total + wrong_total
 108:     avg_score_pct = round(sum(score_pcts) / len(score_pcts), 1) if score_pcts else 0.0
 109:     accuracy_pct = round((correct_total / attempted_total) * 100, 1) if attempted_total else 0.0
 110: 
 111:     subject_accuracy = []
 112:     for subj, counts in sorted(subject_stats.items()):
 113:         att_cnt = counts["correct"] + counts["wrong"]
 114:         acc = round((counts["correct"] / att_cnt) * 100, 1) if att_cnt else 0.0
 115:         subject_accuracy.append(
 116:             {
 117:                 "subject": subj,
 118:                 "accuracy_pct": acc,
 119:                 "correct": counts["correct"],
 120:                 "wrong": counts["wrong"],
 121:                 "skipped": counts["skipped"],
 122:                 "attempted": att_cnt,
 123:             }
 124:         )
 125: 
 126:     avg_correct_time = round(sum(correct_times) / len(correct_times), 1) if correct_times else 0.0
 127:     avg_wrong_time = round(sum(wrong_times) / len(wrong_times), 1) if wrong_times else 0.0
 128:     all_q_times = correct_times + wrong_times
 129:     avg_time_per_q = round(sum(all_q_times) / len(all_q_times), 1) if all_q_times else 0.0
 130:     ideal_time_per_q = round(sum(ideal_times) / len(ideal_times), 1) if ideal_times else 90.0
 131: 
 132:     today = utcnow().date()
 133:     today_q_count = 0
 134:     day_counts: dict[date, int] = defaultdict(int)
 135:     for att in all_submitted:
 136:         d = (att.submitted_at or att.started_at).date()
 137:         cnt = sum(1 for r in att.responses if r.chosen_option)
 138:         day_counts[d] += max(cnt, 1)
 139:         if d == today:
 140:             today_q_count += cnt
 141: 
 142:     goal_row = Setting.query.filter_by(user_id=user_id, key="daily_goal_questions").first()
 143:     daily_goal = int(goal_row.value) if goal_row and goal_row.value.isdigit() else 30
 144: 
 145:     heatmap = [{"date": (today - timedelta(days=o)).isoformat(), "count": day_counts.get(today - timedelta(days=o), 0)} for o in range(89, -1, -1)]
 146: 
 147:     insights: list[dict[str, str]] = []
 148:     if topic_misses:
 149:         worst_topic, worst_cnt = max(topic_misses.items(), key=lambda kv: kv[1])
 150:         insights.append(
 151:             {
 152:                 "type": "warning",
 153:                 "title": "Biggest Mark Leak",
 154:                 "text": f"You lose most marks in {worst_topic} ({worst_cnt} wrong answers). Review your Error Notebook for this topic.",
 155:             }
 156:         )
 157:     if avg_correct_time > 0 and avg_wrong_time > avg_correct_time * 1.15:
 158:         pct_longer = round(((avg_wrong_time - avg_correct_time) / avg_correct_time) * 100)
 159:         insights.append(
 160:             {
 161:                 "type": "info",
 162:                 "title": "Pacing Signal",
 163:                 "text": f"Your wrong answers take {pct_longer}% longer ({avg_wrong_time:.0f}s) than your correct ones ({avg_correct_time:.0f}s).",
 164:             }
 165:         )
 166:     if len(score_pcts) >= 2:
 167:         delta = round(score_pcts[-1] - score_pcts[-2], 1)
 168:         if delta > 0:
 169:             insights.append({"type": "success", "title": "Upward Momentum", "text": f"Your latest score improved by +{delta}% compared to your previous test."})
 170:         elif delta < 0:
 171:             insights.append({"type": "warning", "title": "Recent Dip", "text": f"Your latest score was {abs(delta)}% lower than your previous test."})
 172: 
 173:     due_count = ErrorEntry.query.filter(
 174:         ErrorEntry.user_id == user_id,
 175:         ErrorEntry.status != "Mastered",
 176:         (ErrorEntry.next_review_at.is_(None)) | (ErrorEntry.next_review_at <= utcnow()),
 177:     ).count()
 178:     if due_count > 0:
 179:         insights.append(
 180:             {
 181:                 "type": "primary",
 182:                 "title": "Spaced Revision Due",
 183:                 "text": f"You have {due_count} error-notebook question{'s' if due_count != 1 else ''} scheduled for revision today.",
 184:             }
 185:         )
 186: 
 187:     if not insights:
 188:         insights.append({"type": "info", "title": "Ready to Build Momentum", "text": "Complete a timed test to unlock personalized pacing and topic-level insights."})
 189: 
 190:     in_progress = Attempt.query.filter_by(user_id=user_id, status="in_progress").order_by(Attempt.started_at.desc()).first()
 191: 
 192:     return {
 193:         "hero": {
 194:             "tests_taken": tests_taken,
 195:             "avg_score_pct": avg_score_pct,
 196:             "accuracy_pct": accuracy_pct,
 197:             "total_study_time_sec": total_study_time_sec,
 198:             "streak_days": streak_days,
 199:             "today_questions": today_q_count,
 200:             "daily_goal_questions": daily_goal,
 201:         },
 202:         "charts": {
 203:             "score_trend": score_trend,
 204:             "subject_accuracy": subject_accuracy,
 205:             "time_comparison": {
 206:                 "avg_time_per_q": avg_time_per_q,
 207:                 "ideal_time_per_q": ideal_time_per_q,
 208:                 "avg_correct_time": avg_correct_time,
 209:                 "avg_wrong_time": avg_wrong_time,
 210:             },
 211:             "breakdown": {"correct": correct_total, "wrong": wrong_total, "skipped": skipped_total},
 212:         },
 213:         "heatmap": heatmap,
 214:         "insights": insights,
 215:         "resume_attempt": in_progress.to_dict() if in_progress else None,
 216:         "recent_attempts": [a.to_dict() for a in reversed(attempts[-5:])],
 217:     }
 218: 
 219: 
 220: def get_attempt_deep_analysis(attempt_id: int, user_id: int) -> dict:
 221:     attempt = Attempt.query.filter_by(id=attempt_id, user_id=user_id).first_or_404()
 222:     exam = attempt.exam
 223:     responses = sorted(attempt.responses, key=lambda r: r.question.number if r.question else 0)
 224:     q_count = max(len(responses), 1)
 225:     ideal_sec = (exam.duration_min * 60) / q_count
 226: 
 227:     silly_mistakes = 0
 228:     concept_gaps = 0
 229:     question_rows = []
 230: 
 231:     for r in responses:
 232:         q = r.question
 233:         difficulty = estimate_question_difficulty(r.time_spent_sec, ideal_sec, r.is_correct)
 234:         mistake_type = None
 235:         if r.is_correct is False:
 236:             if r.time_spent_sec < ideal_sec * 0.75:
 237:                 mistake_type = "Silly mistake"
 238:                 silly_mistakes += 1
 239:             else:
 240:                 mistake_type = "Concept gap"
 241:                 concept_gaps += 1
 242: 
 243:         question_rows.append(
 244:             {
 245:                 "question_id": q.id if q else r.question_id,
 246:                 "number": q.number if q else 0,
 247:                 "subject": q.subject if q else "General",
 248:                 "topic": q.topic if q else "General",
 249:                 "chosen_option": r.chosen_option,
 250:                 "correct_option": q.correct_option if q else None,
 251:                 "is_correct": r.is_correct,
 252:                 "time_spent_sec": r.time_spent_sec,
 253:                 "ideal_sec": round(ideal_sec, 1),
 254:                 "difficulty": difficulty,
 255:                 "mistake_type": mistake_type,
 256:             }
 257:         )
 258: 
 259:     other_attempts = Attempt.query.filter(Attempt.user_id == user_id, Attempt.status == "submitted", Attempt.id != attempt.id).all()
 260:     hist_pcts = [(a.score / a.max_score) * 100 for a in other_attempts if a.max_score]
 261:     current_pct = round((attempt.score / attempt.max_score) * 100, 1) if attempt.max_score else 0.0
 262:     hist_avg_pct = round(sum(hist_pcts) / len(hist_pcts), 1) if hist_pcts else current_pct
 263: 
 264:     return {
 265:         "attempt": attempt.to_dict(),
 266:         "ideal_sec_per_q": round(ideal_sec, 1),
 267:         "current_pct": current_pct,
 268:         "historical_avg_pct": hist_avg_pct,
 269:         "delta_vs_history": round(current_pct - hist_avg_pct, 1),
 270:         "silly_mistakes": silly_mistakes,
 271:         "concept_gaps": concept_gaps,
 272:         "questions": question_rows,
 273:     }
```

### File: `services/backup.py` (50 lines)
```py
   1: """Automatic daily SQLite backup with 7-day retention."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import logging
   6: import shutil
   7: from datetime import datetime, timedelta, timezone
   8: from pathlib import Path
   9: 
  10: logger = logging.getLogger("examforge.backup")
  11: 
  12: RETENTION_DAYS = 7
  13: 
  14: 
  15: def ensure_daily_backup(db_path: str | Path, backup_dir: str | Path) -> dict:
  16:     """Create today's SQLite backup if missing, and prune backups older than 7 days."""
  17:     src = Path(db_path)
  18:     bdir = Path(backup_dir)
  19:     bdir.mkdir(parents=True, exist_ok=True)
  20: 
  21:     today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
  22:     dest = bdir / f"examforge_{today_str}.db"
  23: 
  24:     created = False
  25:     if src.exists() and not dest.exists():
  26:         try:
  27:             shutil.copy2(src, dest)
  28:             created = True
  29:             logger.info("Created daily SQLite backup: %s", dest.name)
  30:         except Exception as exc:
  31:             logger.warning("Daily backup failed: %s", exc)
  32: 
  33:     # Prune backups older than RETENTION_DAYS
  34:     cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
  35:     for item in bdir.glob("examforge_*.db"):
  36:         try:
  37:             mtime = datetime.fromtimestamp(item.stat().st_mtime, tz=timezone.utc)
  38:             if mtime < cutoff:
  39:                 item.unlink()
  40:         except Exception:
  41:             pass
  42: 
  43:     backups = sorted(bdir.glob("examforge_*.db"), reverse=True)
  44:     return {
  45:         "created_today": created,
  46:         "latest_backup": backups[0].name if backups else None,
  47:         "backup_count": len(backups),
  48:         "retention_days": RETENTION_DAYS,
  49:     }
  50: 
```

### File: `services/importers/__init__.py` (23 lines)
```py
   1: """Importer registry for ExamForge."""
   2: 
   3: from __future__ import annotations
   4: 
   5: from services.importers.base import BaseImporter, QuestionDict
   6: from services.importers.pdf_importer import PdfImporter
   7: 
   8: IMPORTERS: dict[str, type[BaseImporter]] = {
   9:     "pdf": PdfImporter,
  10: }
  11: 
  12: 
  13: def get_importer(source_type: str, **kwargs) -> BaseImporter:
  14:     """Return an importer instance for the requested source type."""
  15:     key = (source_type or "").strip().lower()
  16:     if key not in IMPORTERS:
  17:         supported = ", ".join(sorted(IMPORTERS.keys()))
  18:         raise ValueError(f"Unsupported import source '{source_type}'. Supported in Phase 1: {supported}.")
  19:     return IMPORTERS[key](**kwargs)
  20: 
  21: 
  22: __all__ = ["BaseImporter", "QuestionDict", "PdfImporter", "get_importer"]
  23: 
```

### File: `services/importers/base.py` (36 lines)
```py
   1: """Abstract base importer and normalized QuestionDict format."""
   2: 
   3: from __future__ import annotations
   4: 
   5: from abc import ABC, abstractmethod
   6: from typing import Any, TypedDict
   7: 
   8: 
   9: class QuestionDict(TypedDict, total=False):
  10:     number: int
  11:     question_type: str
  12:     text: str
  13:     options: dict[str, str]
  14:     correct_option: str | None
  15:     explanation: str
  16:     subject: str
  17:     topic: str
  18:     confidence: float
  19:     image_path: str | None
  20:     page_image_path: str | None
  21:     page_thumb_path: str | None
  22:     is_snapshot: bool
  23:     page_number: int
  24:     low_confidence: bool
  25:     warnings: list[str]
  26: 
  27: 
  28: class BaseImporter(ABC):
  29:     """Common interface for all question-source importers."""
  30: 
  31:     source_type: str = "base"
  32: 
  33:     @abstractmethod
  34:     def parse(self, source: Any) -> list[QuestionDict]:
  35:         """Parse a source into normalized QuestionDicts."""
  36:         raise NotImplementedError
```

### File: `services/importers/pdf_importer.py` (778 lines)
```py
   1: """5-Stage PDF Importer for ExamForge.
   2: 
   3: Stages:
   4: 1. Layout-aware extraction (PyMuPDF blocks, 1/2-column detection, reading order, header/footer removal)
   5: 2. Rule-based question/option & question-type detection
   6: 3. OCR stage (pytesseract at 300 DPI, configurable languages)
   7: 4. Optional LLM cleanup for low-confidence questions (only when .env API key is set)
   8: 5. Snapshot Mode fallback (cropped page-region image + clickable A/B/C/D options)
   9: """
  10: 
  11: from __future__ import annotations
  12: 
  13: import logging
  14: import os
  15: import re
  16: import shutil
  17: import uuid
  18: from collections import Counter
  19: from pathlib import Path
  20: from typing import Any, Callable
  21: 
  22: import fitz  # PyMuPDF
  23: import pdfplumber
  24: import pytesseract
  25: from PIL import Image
  26: 
  27: from services.importers.base import BaseImporter, QuestionDict
  28: 
  29: logger = logging.getLogger("examforge.pdf_importer")
  30: 
  31: MAX_PDF_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
  32: MAX_PDF_PAGES = 200
  33: 
  34: QUESTION_START_RE = re.compile(
  35:     r"^\s*(?:"
  36:     r"Question\s*(?:No\.?)?\s*(\d{1,3})\s*[:.)\-]?"
  37:     r"|Q\.?\s*(?:No\.?)?\s*(\d{1,3})\s*[:.)\-]"
  38:     r"|Q\.?\s*(\d{1,3})\b"
  39:     r"|\((\d{1,3})\)\s+"
  40:     r"|(\d{1,3})\s*[.)]\s+"
  41:     r")(.*)$",
  42:     re.IGNORECASE,
  43: )
  44: 
  45: ALPHA_OPT_LINE_RE = re.compile(r"^\s*(?:\(([A-Da-d])\)|([A-Da-d])\s*[).:])\s*(.*)$")
  46: NUM_OPT_LINE_RE = re.compile(r"^\s*(?:\(([1-4])\)|([1-4])\s*[).:])\s*(.*)$")
  47: INLINE_ALPHA_OPT_RE = re.compile(r"(?:^|\s{2,}|\t)(?:\(([A-Da-d])\)|([A-Da-d])\s*[).])(?=\s|$)")
  48: INLINE_NUM_OPT_RE = re.compile(r"(?:^|\s{2,}|\t)(?:\(([1-4])\)|([1-4])\s*[).])(?=\s|$)")
  49: 
  50: PAGE_NOISE_RE = re.compile(
  51:     r"^\s*(?:page\s*\d+(?:\s*(?:of|/)\s*\d+)?|[-–—]\s*\d+\s*[-–—]|\d+\s*/\s*\d+|\d{1,3})\s*$",
  52:     re.IGNORECASE,
  53: )
  54: PASSAGE_HEADER_RE = re.compile(
  55:     r"^\s*(?:Passage|Comprehension|Directions?\s*(?:\([^)]*\))?)\s*[:\-]?\s*(.*)$",
  56:     re.IGNORECASE,
  57: )
  58: PASSAGE_RANGE_RE = re.compile(r"(?:Q\.?\s*(?:Nos?\.?)?\s*)?(\d{1,3})\s*(?:to|[-–])\s*(\d{1,3})", re.IGNORECASE)
  59: ANSWER_KEY_HEADER_RE = re.compile(r"^\s*(?:answer\s*key|answers|correct\s*answers|key)\s*[:\-]?\s*$", re.IGNORECASE)
  60: ANSWER_PAIR_RE = re.compile(r"(?:Q\.?\s*)?(\d{1,3})\s*[:.)\-–]?\s*\(?([A-Da-d1-4])\)?", re.IGNORECASE)
  61: SOLUTION_START_RE = re.compile(
  62:     r"^\s*(?:Solution|Sol\.?|Explanation|Ans(?:wer)?\.?)\s*(?:for\s*)?(?:Q\.?\s*)?(\d{1,3})\s*[:.)\-]?\s*(.*)$",
  63:     re.IGNORECASE,
  64: )
  65: 
  66: MATH_SYMBOL_RE = re.compile(r"[∫∑∏√∞±×÷≠≤≥≈∂∇∆θλμπσφαβγ∈∉⊂∪∩→⇒⇔^_{}\\]")
  67: 
  68: 
  69: def _ocr_available() -> bool:
  70:     """Return True only when OCR_ENABLED is true and tesseract binary exists."""
  71:     enabled = os.getenv("OCR_ENABLED", "true").strip().lower() not in {"0", "false", "no"}
  72:     return enabled and shutil.which("tesseract") is not None
  73: 
  74: 
  75: def _num_to_letter(label: str) -> str:
  76:     mapping = {"1": "A", "2": "B", "3": "C", "4": "D"}
  77:     upper = label.strip().upper()
  78:     return mapping.get(upper, upper)
  79: 
  80: 
  81: def validate_pdf_file(pdf_path: str | Path, max_pages: int = MAX_PDF_PAGES) -> Path:
  82:     """Validate existence, .pdf extension, %PDF- magic bytes, 25 MB limit, and page count."""
  83:     path = Path(pdf_path)
  84:     if not path.exists() or not path.is_file():
  85:         raise ValueError("Uploaded PDF file was not found on disk.")
  86:     if path.suffix.lower() != ".pdf":
  87:         raise ValueError("Only PDF files (.pdf) are supported.")
  88:     size = path.stat().st_size
  89:     if size == 0:
  90:         raise ValueError("Uploaded PDF file is empty.")
  91:     if size > MAX_PDF_SIZE_BYTES:
  92:         raise ValueError("PDF exceeds the 25 MB maximum file size limit.")
  93:     with path.open("rb") as fh:
  94:         magic = fh.read(5)
  95:     if magic != b"%PDF-":
  96:         raise ValueError("Invalid PDF file: missing %PDF header.")
  97:     doc = fitz.open(str(path))
  98:     try:
  99:         if len(doc) > max_pages:
 100:             raise ValueError(f"PDF has {len(doc)} pages, exceeding the {max_pages}-page limit.")
 101:     finally:
 102:         doc.close()
 103:     return path
 104: 
 105: 
 106: def crop_page_region(
 107:     upload_dir: str | Path, page_image_rel: str, x: float, y: float, w: float, h: float
 108: ) -> str:
 109:     """Crop a normalized (0..1) rectangle from a rendered page image and return relative path."""
 110:     base = Path(upload_dir)
 111:     src = base / page_image_rel
 112:     if not src.exists():
 113:         raise ValueError("Source page image not found.")
 114:     with Image.open(src) as img:
 115:         iw, ih = img.size
 116:         left = max(0, min(iw - 1, int(x * iw)))
 117:         top = max(0, min(ih - 1, int(y * ih)))
 118:         right = max(left + 10, min(iw, int((x + w) * iw)))
 119:         bottom = max(top + 10, min(ih, int((y + h) * ih)))
 120:         cropped = img.crop((left, top, right, bottom))
 121:         out_name = f"crop_{uuid.uuid4().hex[:10]}.webp"
 122:         out_rel = f"{src.parent.name}/{out_name}"
 123:         cropped.save(str(base / out_rel), format="WEBP", quality=85)
 124:         return out_rel
 125: 
 126: 
 127: def _detect_question_type(text: str, opts: dict[str, str], has_passage: bool) -> str:
 128:     """Classify into one of the 8 supported question types."""
 129:     low = text.lower()
 130:     if has_passage:
 131:         return "passage"
 132:     if "assertion" in low and "reason" in low:
 133:         return "assertion_reason"
 134:     if "match" in low and ("column" in low or "list" in low or "following" in low):
 135:         return "match_following"
 136:     if "true or false" in low or (
 137:         opts.get("A", "").lower() == "true" and opts.get("B", "").lower() == "false"
 138:     ):
 139:         return "true_false"
 140:     if "one or more" in low or "multiple correct" in low or "more than one" in low:
 141:         return "multiple_correct"
 142:     if "____" in text or "fill in the blank" in low:
 143:         return "fill_blank"
 144:     present = sum(1 for v in opts.values() if v.strip())
 145:     if present == 0 and ("integer" in low or "numerical" in low or "value of" in low or "find " in low):
 146:         return "numerical"
 147:     return "single_correct"
 148: 
 149: 
 150: def build_validation_report(questions: list[QuestionDict]) -> dict[str, Any]:
 151:     """Build a structured parse validation report with summary banner."""
 152:     total = len(questions)
 153:     nums = [q["number"] for q in questions if isinstance(q.get("number"), int)]
 154:     counts = Counter(nums)
 155:     duplicates = sorted([n for n, c in counts.items() if c > 1])
 156: 
 157:     missing_numbers: list[int] = []
 158:     if nums:
 159:         min_n, max_n = min(nums), max(nums)
 160:         if max_n - min_n < 300:
 161:             num_set = set(nums)
 162:             missing_numbers = [n for n in range(min_n, max_n + 1) if n not in num_set]
 163: 
 164:     low_option_questions = [
 165:         q["number"]
 166:         for q in questions
 167:         if q.get("question_type", "single_correct") in {"single_correct", "multiple_correct"}
 168:         and sum(1 for v in (q.get("options") or {}).values() if v.strip()) < 2
 169:     ]
 170:     low_confidence_ids = [q["number"] for q in questions if q.get("low_confidence")]
 171:     need_attention = sorted(set(low_confidence_ids + low_option_questions))
 172:     clean_count = max(0, total - len(need_attention))
 173: 
 174:     if total == 0:
 175:         banner = "0 questions detected — Snapshot Mode or manual crop available."
 176:     elif not need_attention and not missing_numbers and not duplicates:
 177:         banner = f"{total} of {total} parsed cleanly."
 178:     else:
 179:         banner = f"{clean_count} of {total} parsed cleanly, {len(need_attention)} need attention."
 180: 
 181:     return {
 182:         "total_detected": total,
 183:         "clean_count": clean_count,
 184:         "missing_numbers": missing_numbers,
 185:         "low_option_questions": low_option_questions,
 186:         "duplicates": duplicates,
 187:         "low_confidence_ids": low_confidence_ids,
 188:         "summary_banner": banner,
 189:     }
 190: 
 191: 
 192: class PdfImporter(BaseImporter):
 193:     """5-stage PDF extraction pipeline with Snapshot Mode and WebP previews."""
 194: 
 195:     source_type = "pdf"
 196: 
 197:     def __init__(
 198:         self,
 199:         upload_dir: str | Path | None = None,
 200:         job_id: str | None = None,
 201:         ocr_lang: str = "eng",
 202:         progress_cb: Callable[[dict[str, Any]], None] | None = None,
 203:     ):
 204:         self.upload_dir = Path(upload_dir) if upload_dir else None
 205:         self.job_id = job_id or uuid.uuid4().hex[:12]
 206:         self.ocr_lang = (ocr_lang or "eng").strip()
 207:         self.progress_cb = progress_cb
 208:         self.last_metadata: dict[str, Any] = {}
 209: 
 210:     @staticmethod
 211:     def _sort_blocks_reading_order(blocks: list[tuple], page_width: float) -> tuple[list[tuple], bool]:
 212:         """Detect 2-column layout by x0 clustering and sort blocks in reading order."""
 213:         if len(blocks) < 4:
 214:             return sorted(blocks, key=lambda b: (round(b[1], 1), round(b[0], 1))), False
 215: 
 216:         mid_x = page_width * 0.48
 217:         left_blocks = [b for b in blocks if b[2] <= page_width * 0.56 and b[0] < mid_x]
 218:         right_blocks = [b for b in blocks if b[0] >= page_width * 0.46]
 219:         spanning = [b for b in blocks if b not in left_blocks and b not in right_blocks]
 220: 
 221:         # Two-column layout if both columns have substantial vertical blocks
 222:         if len(left_blocks) >= 2 and len(right_blocks) >= 2:
 223:             spanning.sort(key=lambda b: round(b[1], 1))
 224:             left_blocks.sort(key=lambda b: round(b[1], 1))
 225:             right_blocks.sort(key=lambda b: round(b[1], 1))
 226:             return spanning + left_blocks + right_blocks, True
 227: 
 228:         return sorted(blocks, key=lambda b: (round(b[1], 1), round(b[0], 1))), False
 229: 
 230:     def parse(self, source: str | Path) -> list[QuestionDict]:
 231:         """Run the 5-stage PDF pipeline and return normalized QuestionDict items."""
 232:         pdf_path = validate_pdf_file(source)
 233:         page_images: list[str] = []
 234:         page_thumbs: list[str] = []
 235:         warnings: list[str] = []
 236:         pages_lines: list[dict[str, Any]] = []
 237: 
 238:         job_dir = (self.upload_dir / self.job_id) if self.upload_dir else None
 239:         if job_dir:
 240:             job_dir.mkdir(parents=True, exist_ok=True)
 241: 
 242:         doc = fitz.open(str(pdf_path))
 243:         total_pages = len(doc)
 244:         try:
 245:             if doc.is_encrypted and not doc.authenticate(""):
 246:                 raise ValueError("This PDF is password-protected. Please unlock it before uploading.")
 247: 
 248:             plumber_doc = None
 249:             try:
 250:                 plumber_doc = pdfplumber.open(str(pdf_path))
 251:             except Exception as exc:
 252:                 logger.warning("pdfplumber open failed: %s", exc)
 253: 
 254:             for page_idx in range(total_pages):
 255:                 page = doc[page_idx]
 256:                 page_num = page_idx + 1
 257:                 page_img_rel = None
 258:                 page_thumb_rel = None
 259: 
 260:                 # Render WebP page preview & thumbnail (fast, lightweight)
 261:                 if job_dir is not None:
 262:                     pix = page.get_pixmap(dpi=115)
 263:                     img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
 264:                     page_img_name = f"page_{page_num}.webp"
 265:                     img.save(str(job_dir / page_img_name), format="WEBP", quality=80)
 266:                     page_img_rel = f"{self.job_id}/{page_img_name}"
 267:                     page_images.append(page_img_rel)
 268: 
 269:                     thumb = img.copy()
 270:                     thumb.thumbnail((240, 340))
 271:                     thumb_name = f"thumb_{page_num}.webp"
 272:                     thumb.save(str(job_dir / thumb_name), format="WEBP", quality=70)
 273:                     page_thumb_rel = f"{self.job_id}/{thumb_name}"
 274:                     page_thumbs.append(page_thumb_rel)
 275: 
 276:                 # Stage 1: Layout-aware PyMuPDF extraction + 1/2-column detection
 277:                 raw_blocks = page.get_text("blocks") or []
 278:                 text_blocks = [
 279:                     b for b in raw_blocks if len(b) >= 5 and isinstance(b[4], str) and b[4].strip()
 280:                 ]
 281:                 sorted_blocks, is_two_col = self._sort_blocks_reading_order(text_blocks, page.rect.width)
 282:                 fitz_text = "\n".join(b[4].strip() for b in sorted_blocks)
 283: 
 284:                 used_ocr = False
 285:                 has_tables = False
 286:                 lines_with_y: list[tuple[float, str]] = []
 287: 
 288:                 # pdfplumber table & sparse-page fallback
 289:                 plumber_tables_text = ""
 290:                 if plumber_doc and page_idx < len(plumber_doc.pages):
 291:                     p_page = plumber_doc.pages[page_idx]
 292:                     try:
 293:                         tables = p_page.extract_tables() or []
 294:                         if tables:
 295:                             has_tables = True
 296:                             rows = []
 297:                             for tbl in tables:
 298:                                 for row in tbl:
 299:                                     cells = [str(c or "").strip().replace("\n", " ") for c in row]
 300:                                     if any(cells):
 301:                                         rows.append(" | ".join(cells))
 302:                             if rows:
 303:                                 plumber_tables_text = "\n".join(rows)
 304:                     except Exception:
 305:                         pass
 306: 
 307:                     if len(fitz_text.strip()) < 40:
 308:                         try:
 309:                             p_text = p_page.extract_text() or ""
 310:                             if len(p_text.strip()) > len(fitz_text.strip()):
 311:                                 fitz_text = p_text
 312:                                 sorted_blocks = [
 313:                                     (0, i * 14, 500, (i + 1) * 14, ln)
 314:                                     for i, ln in enumerate(p_text.splitlines())
 315:                                     if ln.strip()
 316:                                 ]
 317:                         except Exception:
 318:                             pass
 319: 
 320:                 # Stage 3: OCR at 300 DPI for scanned or garbled pages (gracefully skipped if disabled/unavailable)
 321:                 if len(fitz_text.strip()) < 40 and _ocr_available():
 322:                     try:
 323:                         ocr_pix = page.get_pixmap(dpi=300)
 324:                         ocr_img = Image.frombytes("RGB", [ocr_pix.width, ocr_pix.height], ocr_pix.samples)
 325:                         ocr_text = pytesseract.image_to_string(ocr_img, lang=self.ocr_lang) or ""
 326:                         if len(ocr_text.strip()) > len(fitz_text.strip()):
 327:                             used_ocr = True
 328:                             sorted_blocks = [
 329:                                 (0, i * 14, 500, (i + 1) * 14, ln)
 330:                                 for i, ln in enumerate(ocr_text.splitlines())
 331:                                 if ln.strip()
 332:                             ]
 333:                     except Exception as exc:
 334:                         logger.warning("OCR stage failed on page %d: %s", page_num, exc)
 335:                         warnings.append(f"OCR stage failed on page {page_num}.")
 336: 
 337:                 for b in sorted_blocks:
 338:                     y0 = float(b[1])
 339:                     for ln in b[4].splitlines():
 340:                         cleaned = ln.strip()
 341:                         if cleaned:
 342:                             lines_with_y.append((y0, cleaned))
 343: 
 344:                 if plumber_tables_text and len(fitz_text.strip()) < 100:
 345:                     for idx, ln in enumerate(plumber_tables_text.splitlines()):
 346:                         lines_with_y.append((500.0 + idx, ln))
 347: 
 348:                 extracted_images = (
 349:                     self._extract_page_images(doc, page, page_num, job_dir) if job_dir else []
 350:                 )
 351: 
 352:                 pages_lines.append(
 353:                     {
 354:                         "page_num": page_num,
 355:                         "page_image_path": page_img_rel,
 356:                         "page_thumb_path": page_thumb_rel,
 357:                         "lines": lines_with_y,
 358:                         "images": extracted_images,
 359:                         "used_ocr": used_ocr,
 360:                         "has_tables": has_tables,
 361:                         "is_two_col": is_two_col,
 362:                     }
 363:                 )
 364: 
 365:                 if self.progress_cb:
 366:                     self.progress_cb(
 367:                         {
 368:                             "pages_done": page_num,
 369:                             "total_pages": total_pages,
 370:                             "page_image": page_img_rel,
 371:                         }
 372:                     )
 373: 
 374:             if plumber_doc:
 375:                 plumber_doc.close()
 376:         finally:
 377:             doc.close()
 378: 
 379:         # Strip headers/footers/watermarks & extract inline answer key
 380:         pages_lines = self._strip_headers_footers(pages_lines)
 381:         pages_lines, detected_answers = self._extract_inline_answer_key(pages_lines)
 382: 
 383:         # Stage 2: Rule-based parsing
 384:         questions = self._parse_questions_from_pages(pages_lines, detected_answers)
 385: 
 386:         # Stage 4: Optional LLM cleanup (only if .env key exists & low-confidence items exist)
 387:         questions = self._optional_llm_cleanup(questions)
 388: 
 389:         # Stage 5: Snapshot Mode safety net if zero questions were parsed
 390:         if not questions and pages_lines:
 391:             for p in pages_lines:
 392:                 questions.append(
 393:                     QuestionDict(
 394:                         number=p["page_num"],
 395:                         question_type="single_correct",
 396:                         text=f"Snapshot Question (Page {p['page_num']})",
 397:                         options={"A": "Option A", "B": "Option B", "C": "Option C", "D": "Option D"},
 398:                         correct_option=detected_answers.get(p["page_num"]),
 399:                         explanation="",
 400:                         subject="General",
 401:                         topic="General",
 402:                         confidence=0.5,
 403:                         image_path=p["page_image_path"],
 404:                         page_image_path=p["page_image_path"],
 405:                         page_thumb_path=p["page_thumb_path"],
 406:                         is_snapshot=True,
 407:                         page_number=p["page_num"],
 408:                         low_confidence=True,
 409:                         warnings=["Snapshot Mode: text extraction failed; page image attached."],
 410:                     )
 411:                 )
 412:             warnings.append("Activated Snapshot Mode because no structured text questions were detected.")
 413: 
 414:         validation_report = build_validation_report(questions)
 415:         self.last_metadata = {
 416:             "job_id": self.job_id,
 417:             "page_images": page_images,
 418:             "page_thumbs": page_thumbs,
 419:             "detected_answers": detected_answers,
 420:             "warnings": warnings,
 421:             "total_pages": total_pages,
 422:             "validation_report": validation_report,
 423:         }
 424:         return questions
 425: 
 426:     def _optional_llm_cleanup(self, questions: list[QuestionDict]) -> list[QuestionDict]:
 427:         """Stage 4: Optional LLM cleanup for low-confidence questions when API key is in .env."""
 428:         api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")
 429:         if not api_key:
 430:             return questions
 431:         # Hook reserved for optional external cleanup; never required or blocking
 432:         return questions
 433: 
 434:     def _extract_page_images(
 435:         self, doc: fitz.Document, page: fitz.Page, page_num: int, job_dir: Path
 436:     ) -> list[tuple[float, str]]:
 437:         results: list[tuple[float, str]] = []
 438:         seen_xrefs: set[int] = set()
 439:         for idx, img_info in enumerate(page.get_images(full=True)):
 440:             xref = img_info[0]
 441:             if xref in seen_xrefs:
 442:                 continue
 443:             seen_xrefs.add(xref)
 444:             try:
 445:                 base_img = doc.extract_image(xref)
 446:                 if base_img.get("width", 0) < 60 or base_img.get("height", 0) < 45:
 447:                     continue
 448:                 rects = page.get_image_rects(xref)
 449:                 y_pos = float(rects[0].y0) if rects else 0.0
 450:                 ext = base_img.get("ext", "png")
 451:                 fname = f"p{page_num}_img{idx + 1}.{ext}"
 452:                 (job_dir / fname).write_bytes(base_img["image"])
 453:                 results.append((y_pos, f"{self.job_id}/{fname}"))
 454:             except Exception:
 455:                 pass
 456:         return results
 457: 
 458:     def _strip_headers_footers(self, pages_lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
 459:         if len(pages_lines) >= 2:
 460:             edge_counts: Counter[str] = Counter()
 461:             for p in pages_lines:
 462:                 lines = [ln for _, ln in p["lines"]]
 463:                 for e in set(lines[:2] + lines[-2:]):
 464:                     if len(e) > 2:
 465:                         edge_counts[e] += 1
 466:             repeated = {
 467:                 txt
 468:                 for txt, cnt in edge_counts.items()
 469:                 if cnt >= max(2, len(pages_lines) // 2) and not QUESTION_START_RE.match(txt)
 470:             }
 471:         else:
 472:             repeated = set()
 473: 
 474:         for p in pages_lines:
 475:             p["lines"] = [
 476:                 (y, ln) for y, ln in p["lines"] if ln not in repeated and not PAGE_NOISE_RE.match(ln)
 477:             ]
 478:         return pages_lines
 479: 
 480:     def _extract_inline_answer_key(
 481:         self, pages_lines: list[dict[str, Any]]
 482:     ) -> tuple[list[dict[str, Any]], dict[int, str]]:
 483:         detected: dict[int, str] = {}
 484:         key_found = False
 485:         for p in pages_lines:
 486:             new_lines = []
 487:             for y, ln in p["lines"]:
 488:                 if ANSWER_KEY_HEADER_RE.match(ln):
 489:                     key_found = True
 490:                     continue
 491:                 if key_found:
 492:                     for m in ANSWER_PAIR_RE.finditer(ln):
 493:                         q_num = int(m.group(1))
 494:                         opt = _num_to_letter(m.group(2))
 495:                         if opt in {"A", "B", "C", "D"}:
 496:                             detected[q_num] = opt
 497:                 else:
 498:                     new_lines.append((y, ln))
 499:             p["lines"] = new_lines
 500:         return pages_lines, detected
 501: 
 502:     def _parse_questions_from_pages(
 503:         self, pages_lines: list[dict[str, Any]], detected_answers: dict[int, str]
 504:     ) -> list[QuestionDict]:
 505:         raw_questions: list[dict[str, Any]] = []
 506:         current: dict[str, Any] | None = None
 507:         current_opt: str | None = None
 508:         active_passage = ""
 509:         passage_range: tuple[int, int] | None = None
 510:         reading_passage = False
 511: 
 512:         def flush_current() -> None:
 513:             nonlocal current, current_opt
 514:             if current is not None:
 515:                 raw_questions.append(current)
 516:                 current = None
 517:                 current_opt = None
 518: 
 519:         for p in pages_lines:
 520:             page_num = p["page_num"]
 521:             page_img = p["page_image_path"]
 522:             page_thumb = p["page_thumb_path"]
 523:             used_ocr = p["used_ocr"]
 524:             has_tables = p["has_tables"]
 525: 
 526:             for y, line in p["lines"]:
 527:                 pm = PASSAGE_HEADER_RE.match(line)
 528:                 if pm:
 529:                     flush_current()
 530:                     reading_passage = True
 531:                     rm = PASSAGE_RANGE_RE.search(line)
 532:                     passage_range = (int(rm.group(1)), int(rm.group(2))) if rm else None
 533:                     active_passage = pm.group(1).strip()
 534:                     continue
 535: 
 536:                 qm = QUESTION_START_RE.match(line)
 537:                 if qm:
 538:                     q_num_str = next((g for g in qm.groups()[:5] if g is not None), None)
 539:                     rest = (qm.group(6) or "").strip()
 540:                     if q_num_str:
 541:                         q_num = int(q_num_str)
 542:                         is_numeric_opt = (
 543:                             current is not None
 544:                             and re.match(r"^\s*\(?[1-4]\)?[).]\s+", line)
 545:                             and q_num in (1, 2, 3, 4)
 546:                             and len(current["options"]) < 4
 547:                             and (q_num == 1 or len(current["options"]) > 0)
 548:                         )
 549:                         if not is_numeric_opt:
 550:                             flush_current()
 551:                             reading_passage = False
 552:                             q_text = rest
 553:                             has_passage = False
 554:                             if active_passage:
 555:                                 if passage_range is None or (passage_range[0] <= q_num <= passage_range[1]):
 556:                                     q_text = f"[Passage] {active_passage}\n\n{q_text}".strip()
 557:                                     has_passage = True
 558:                                 else:
 559:                                     active_passage = ""
 560:                                     passage_range = None
 561: 
 562:                             current = {
 563:                                 "number": q_num,
 564:                                 "text": q_text,
 565:                                 "options": {},
 566:                                 "page_number": page_num,
 567:                                 "page_image_path": page_img,
 568:                                 "page_thumb_path": page_thumb,
 569:                                 "y_pos": y,
 570:                                 "used_ocr": used_ocr,
 571:                                 "has_tables": has_tables,
 572:                                 "has_passage": has_passage,
 573:                                 "image_path": None,
 574:                             }
 575:                             continue
 576: 
 577:                 if reading_passage:
 578:                     active_passage = (active_passage + " " + line).strip()
 579:                     continue
 580: 
 581:                 if current is None:
 582:                     continue
 583: 
 584:                 inline_matches = list(INLINE_ALPHA_OPT_RE.finditer(line))
 585:                 if len(inline_matches) >= 2:
 586:                     self._extract_inline_options(line, inline_matches, current["options"])
 587:                     current_opt = list(current["options"].keys())[-1]
 588:                     continue
 589: 
 590:                 am = ALPHA_OPT_LINE_RE.match(line)
 591:                 if am:
 592:                     opt_key = _num_to_letter(am.group(1) or am.group(2))
 593:                     current["options"][opt_key] = (am.group(3) or "").strip()
 594:                     current_opt = opt_key
 595:                     continue
 596: 
 597:                 inline_num_matches = list(INLINE_NUM_OPT_RE.finditer(line))
 598:                 if len(inline_num_matches) >= 2:
 599:                     self._extract_inline_options(line, inline_num_matches, current["options"])
 600:                     current_opt = list(current["options"].keys())[-1]
 601:                     continue
 602: 
 603:                 nm = NUM_OPT_LINE_RE.match(line)
 604:                 if nm and (len(current["options"]) > 0 or (nm.group(1) or nm.group(2)) == "1"):
 605:                     opt_key = _num_to_letter(nm.group(1) or nm.group(2))
 606:                     current["options"][opt_key] = (nm.group(3) or "").strip()
 607:                     current_opt = opt_key
 608:                     continue
 609: 
 610:                 if current_opt and current_opt in current["options"]:
 611:                     current["options"][current_opt] = f"{current['options'][current_opt]} {line}".strip()
 612:                 else:
 613:                     current["text"] = f"{current['text']} {line}".strip()
 614: 
 615:             if p["images"]:
 616:                 page_qs = [q for q in raw_questions + ([current] if current else []) if q["page_number"] == page_num]
 617:                 for img_y, img_rel in p["images"]:
 618:                     if page_qs:
 619:                         nearest = min(page_qs, key=lambda q: abs(q["y_pos"] - img_y))
 620:                         if not nearest["image_path"]:
 621:                             nearest["image_path"] = img_rel
 622: 
 623:         flush_current()
 624: 
 625:         normalized: list[QuestionDict] = []
 626:         prev_num = 0
 627:         for q in raw_questions:
 628:             opts = {k: q["options"].get(k, "") for k in ("A", "B", "C", "D")}
 629:             q_type = _detect_question_type(q["text"], opts, q["has_passage"])
 630:             present_opts = sum(1 for v in opts.values() if v.strip())
 631:             warnings: list[str] = []
 632:             conf = 1.0
 633: 
 634:             if q_type in {"single_correct", "multiple_correct"} and present_opts < 4:
 635:                 conf -= 0.35
 636:                 warnings.append(f"Only {present_opts}/4 options detected")
 637:             if len(q["text"].strip()) < 12:
 638:                 conf -= 0.20
 639:                 warnings.append("Question text looks unusually short")
 640:             if q["used_ocr"]:
 641:                 conf -= 0.15
 642:                 warnings.append("Extracted via OCR — please verify text")
 643:             if prev_num and q["number"] != prev_num + 1:
 644:                 conf -= 0.10
 645:                 warnings.append(f"Non-sequential number (follows Q{prev_num})")
 646: 
 647:             # Auto-switch to Snapshot Mode if heavy math symbols or tables are present
 648:             math_density = len(MATH_SYMBOL_RE.findall(q["text"]))
 649:             is_snapshot = False
 650:             img_path = q["image_path"]
 651:             if (math_density >= 6 or q["has_tables"]) and not img_path and q["page_image_path"]:
 652:                 is_snapshot = True
 653:                 img_path = q["page_image_path"]
 654:                 warnings.append("Heavy math/table detected — page snapshot attached")
 655: 
 656:             conf = max(0.1, round(conf, 2))
 657:             prev_num = q["number"]
 658: 
 659:             normalized.append(
 660:                 QuestionDict(
 661:                     number=q["number"],
 662:                     question_type=q_type,
 663:                     text=q["text"].strip(),
 664:                     options=opts,
 665:                     correct_option=detected_answers.get(q["number"]),
 666:                     explanation="",
 667:                     subject="General",
 668:                     topic="General",
 669:                     confidence=conf,
 670:                     image_path=img_path,
 671:                     page_image_path=q["page_image_path"],
 672:                     page_thumb_path=q["page_thumb_path"],
 673:                     is_snapshot=is_snapshot,
 674:                     page_number=q["page_number"],
 675:                     low_confidence=conf < 0.75,
 676:                     warnings=warnings,
 677:                 )
 678:             )
 679:         return normalized
 680: 
 681:     @staticmethod
 682:     def _extract_inline_options(line: str, matches: list[re.Match], target_opts: dict[str, str]) -> None:
 683:         for idx, m in enumerate(matches):
 684:             raw_label = m.group(1) or m.group(2)
 685:             opt_key = _num_to_letter(raw_label)
 686:             start = m.end()
 687:             end = matches[idx + 1].start() if idx + 1 < len(matches) else len(line)
 688:             target_opts[opt_key] = line[start:end].strip()
 689: 
 690:     @staticmethod
 691:     def parse_answer_key_pdf(pdf_path: str | Path) -> dict[int, str]:
 692:         path = validate_pdf_file(pdf_path)
 693:         doc = fitz.open(str(path))
 694:         full_text = []
 695:         try:
 696:             for page in doc:
 697:                 txt = page.get_text("text") or ""
 698:                 if len(txt.strip()) < 20 and _ocr_available():
 699:                     try:
 700:                         pix = page.get_pixmap(dpi=220)
 701:                         img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
 702:                         ocr_txt = pytesseract.image_to_string(img) or ""
 703:                         if len(ocr_txt.strip()) > len(txt.strip()):
 704:                             txt = ocr_txt
 705:                     except Exception:
 706:                         pass
 707:                 full_text.append(txt)
 708:         finally:
 709:             doc.close()
 710: 
 711:         answers: dict[int, str] = {}
 712:         for line in "\n".join(full_text).splitlines():
 713:             for m in ANSWER_PAIR_RE.finditer(line):
 714:                 q_num = int(m.group(1))
 715:                 opt = _num_to_letter(m.group(2))
 716:                 if opt in {"A", "B", "C", "D"}:
 717:                     answers[q_num] = opt
 718:         return answers
 719: 
 720:     @staticmethod
 721:     def parse_solutions_pdf(
 722:         pdf_path: str | Path, upload_dir: str | Path | None = None, job_id: str | None = None
 723:     ) -> dict[str, Any]:
 724:         path = validate_pdf_file(pdf_path)
 725:         job = job_id or f"sol_{uuid.uuid4().hex[:10]}"
 726:         job_dir = (Path(upload_dir) / job) if upload_dir else None
 727:         if job_dir:
 728:             job_dir.mkdir(parents=True, exist_ok=True)
 729: 
 730:         doc = fitz.open(str(path))
 731:         solutions: dict[int, str] = {}
 732:         page_images: list[str] = []
 733:         current_q: int | None = None
 734: 
 735:         try:
 736:             for page_idx, page in enumerate(doc):
 737:                 page_num = page_idx + 1
 738:                 if job_dir:
 739:                     pix = page.get_pixmap(dpi=115)
 740:                     img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
 741:                     img_name = f"sol_page_{page_num}.webp"
 742:                     img.save(str(job_dir / img_name), format="WEBP", quality=80)
 743:                     page_images.append(f"{job}/{img_name}")
 744: 
 745:                 txt = page.get_text("text") or ""
 746:                 if len(txt.strip()) < 25 and _ocr_available():
 747:                     try:
 748:                         ocr_pix = page.get_pixmap(dpi=220)
 749:                         img = Image.frombytes("RGB", [ocr_pix.width, ocr_pix.height], ocr_pix.samples)
 750:                         ocr_txt = pytesseract.image_to_string(img) or ""
 751:                         if len(ocr_txt.strip()) > len(txt.strip()):
 752:                             txt = ocr_txt
 753:                     except Exception:
 754:                         pass
 755: 
 756:                 for raw_line in txt.splitlines():
 757:                     line = raw_line.strip()
 758:                     if not line or PAGE_NOISE_RE.match(line):
 759:                         continue
 760:                     sm = SOLUTION_START_RE.match(line)
 761:                     if sm:
 762:                         current_q = int(sm.group(1))
 763:                         solutions[current_q] = (sm.group(2) or "").strip()
 764:                         continue
 765:                     qm = QUESTION_START_RE.match(line)
 766:                     if qm:
 767:                         q_num_str = next((g for g in qm.groups()[:5] if g is not None), None)
 768:                         if q_num_str:
 769:                             current_q = int(q_num_str)
 770:                             solutions[current_q] = (qm.group(6) or "").strip()
 771:                             continue
 772:                     if current_q is not None:
 773:                         prev = solutions.get(current_q, "")
 774:                         solutions[current_q] = f"{prev} {line}".strip()
 775:         finally:
 776:             doc.close()
 777: 
 778:         return {"solutions": solutions, "page_images": page_images}
```

### File: `services/job_manager.py` (125 lines)
```py
   1: """Background ThreadPoolExecutor job manager & SHA-256 parse cache."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import hashlib
   6: import json
   7: import threading
   8: from concurrent.futures import ThreadPoolExecutor
   9: from pathlib import Path
  10: from typing import Any
  11: 
  12: from services.importers import get_importer
  13: 
  14: _EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ef-pdf-worker")
  15: _JOBS_LOCK = threading.Lock()
  16: _JOBS: dict[str, dict[str, Any]] = {}
  17: 
  18: 
  19: def compute_sha256(file_path: str | Path) -> str:
  20:     h = hashlib.sha256()
  21:     with open(file_path, "rb") as fh:
  22:         for chunk in iter(lambda: fh.read(65536), b""):
  23:             h.update(chunk)
  24:     return h.hexdigest()
  25: 
  26: 
  27: def get_job(job_id: str) -> dict[str, Any] | None:
  28:     with _JOBS_LOCK:
  29:         job = _JOBS.get(job_id)
  30:         return dict(job) if job else None
  31: 
  32: 
  33: def submit_pdf_parse_job(
  34:     job_id: str,
  35:     pdf_path: str | Path,
  36:     filename: str,
  37:     upload_dir: str | Path,
  38:     cache_dir: str | Path,
  39:     ocr_lang: str = "eng",
  40:     sha256: str | None = None,
  41: ) -> dict[str, Any]:
  42:     """Check SHA-256 cache first; if miss, enqueue background parse and return immediately."""
  43:     file_hash = sha256 or compute_sha256(pdf_path)
  44:     cache_file = Path(cache_dir) / f"{file_hash}.json"
  45: 
  46:     if cache_file.exists():
  47:         try:
  48:             cached = json.loads(cache_file.read_text(encoding="utf-8"))
  49:             job_state = {
  50:                 "job_id": job_id,
  51:                 "status": "completed",
  52:                 "cache_hit": True,
  53:                 "sha256": file_hash,
  54:                 "filename": filename,
  55:                 "pages_done": cached.get("total_pages", 1),
  56:                 "total_pages": cached.get("total_pages", 1),
  57:                 "result": cached,
  58:                 "error": None,
  59:             }
  60:             with _JOBS_LOCK:
  61:                 _JOBS[job_id] = job_state
  62:             return dict(job_state)
  63:         except Exception:
  64:             pass
  65: 
  66:     job_state = {
  67:         "job_id": job_id,
  68:         "status": "queued",
  69:         "cache_hit": False,
  70:         "sha256": file_hash,
  71:         "filename": filename,
  72:         "pages_done": 0,
  73:         "total_pages": 0,
  74:         "result": None,
  75:         "error": None,
  76:     }
  77:     with _JOBS_LOCK:
  78:         _JOBS[job_id] = job_state
  79: 
  80:     def _worker() -> None:
  81:         with _JOBS_LOCK:
  82:             _JOBS[job_id]["status"] = "processing"
  83: 
  84:         def _on_progress(prog: dict[str, Any]) -> None:
  85:             with _JOBS_LOCK:
  86:                 _JOBS[job_id]["pages_done"] = prog.get("pages_done", 0)
  87:                 _JOBS[job_id]["total_pages"] = prog.get("total_pages", 0)
  88: 
  89:         try:
  90:             importer = get_importer(
  91:                 "pdf",
  92:                 upload_dir=upload_dir,
  93:                 job_id=job_id,
  94:                 ocr_lang=ocr_lang,
  95:                 progress_cb=_on_progress,
  96:             )
  97:             questions = importer.parse(pdf_path)
  98:             meta = getattr(importer, "last_metadata", {})
  99:             payload = {
 100:                 "source": "pdf",
 101:                 "filename": filename,
 102:                 "job_id": job_id,
 103:                 "sha256": file_hash,
 104:                 "cache_hit": False,
 105:                 "questions": questions,
 106:                 "page_images": meta.get("page_images", []),
 107:                 "page_thumbs": meta.get("page_thumbs", []),
 108:                 "detected_answers": meta.get("detected_answers", {}),
 109:                 "warnings": meta.get("warnings", []),
 110:                 "total_pages": meta.get("total_pages", 0),
 111:                 "validation_report": meta.get("validation_report", {}),
 112:             }
 113:             Path(cache_dir).mkdir(parents=True, exist_ok=True)
 114:             cache_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
 115:             with _JOBS_LOCK:
 116:                 _JOBS[job_id]["status"] = "completed"
 117:                 _JOBS[job_id]["result"] = payload
 118:         except Exception as exc:
 119:             with _JOBS_LOCK:
 120:                 _JOBS[job_id]["status"] = "failed"
 121:                 _JOBS[job_id]["error"] = str(exc)
 122: 
 123:     _EXECUTOR.submit(_worker)
 124:     return dict(job_state)
 125: 
```

### File: `services/seed.py` (314 lines)
```py
   1: """Seed initial settings and a 20-question demo exam for a user."""
   2: 
   3: from __future__ import annotations
   4: 
   5: from datetime import timedelta
   6: from models import Attempt, ErrorEntry, Exam, Note, Question, Response, Setting, db, utcnow
   7: 
   8: DEFAULT_SETTINGS = {
   9:     "theme": "system",
  10:     "accent": "indigo",
  11:     "marks_correct": "4",
  12:     "marks_negative": "0",
  13:     "timer_sound": "true",
  14:     "shuffle_questions": "false",
  15:     "shuffle_options": "false",
  16:     "daily_goal_questions": "30",
  17:     "pomodoro_work_min": "25",
  18:     "pomodoro_break_min": "5",
  19: }
  20: 
  21: DEMO_QUESTIONS = [
  22:     {
  23:         "number": 1,
  24:         "subject": "Physics",
  25:         "topic": "Kinematics",
  26:         "text": "A particle starts from rest with uniform acceleration $a = 2\\text{ m/s}^2$. What is the distance covered in the first $5\\text{ s}$?",
  27:         "options": {"A": "10 m", "B": "20 m", "C": "25 m", "D": "50 m"},
  28:         "correct_option": "C",
  29:         "explanation": "Using $s = ut + \\frac{1}{2}at^2$ with $u = 0$: $s = 0 + \\frac{1}{2}(2)(5^2) = 25\\text{ m}$.",
  30:     },
  31:     {
  32:         "number": 2,
  33:         "subject": "Physics",
  34:         "topic": "Optics",
  35:         "text": "A concave mirror has a focal length of $15\\text{ cm}$. Where should an object be placed to obtain a real image of magnification $-1$?",
  36:         "options": {"A": "15 cm", "B": "30 cm", "C": "45 cm", "D": "60 cm"},
  37:         "correct_option": "B",
  38:         "explanation": "A real image of unit magnification ($m = -1$) is formed when the object is at the centre of curvature $R = 2f = 30\\text{ cm}$.",
  39:     },
  40:     {
  41:         "number": 3,
  42:         "subject": "Physics",
  43:         "topic": "Electrostatics",
  44:         "text": "Two point charges $+2\\,\\mu\\text{C}$ and $+8\\,\\mu\\text{C}$ are separated by $30\\text{ cm}$. At what distance from $+2\\,\\mu\\text{C}$ is the net electric field zero?",
  45:         "options": {"A": "10 cm", "B": "15 cm", "C": "20 cm", "D": "5 cm"},
  46:         "correct_option": "A",
  47:         "explanation": "Setting $\\frac{2}{x^2} = \\frac{8}{(30 - x)^2}$ gives $\\frac{30-x}{x} = 2 \\implies x = 10\\text{ cm}$.",
  48:     },
  49:     {
  50:         "number": 4,
  51:         "subject": "Physics",
  52:         "topic": "Thermodynamics",
  53:         "text": "An ideal monoatomic gas undergoes an isothermal expansion at $300\\text{ K}$. What is the change in its internal energy $\\Delta U$?",
  54:         "options": {"A": "Positive", "B": "Negative", "C": "Zero", "D": "Depends on volume"},
  55:         "correct_option": "C",
  56:         "explanation": "For an ideal gas, internal energy $U$ depends only on temperature $T$. Since $\\Delta T = 0$, $\\Delta U = 0$.",
  57:     },
  58:     {
  59:         "number": 5,
  60:         "subject": "Physics",
  61:         "topic": "Modern Physics",
  62:         "text": "The work function of a metal is $2.2\\text{ eV}$. If light of photon energy $3.5\\text{ eV}$ is incident on it, what is the maximum kinetic energy of emitted photoelectrons?",
  63:         "options": {"A": "1.3 eV", "B": "2.2 eV", "C": "5.7 eV", "D": "0.8 eV"},
  64:         "correct_option": "A",
  65:         "explanation": "By Einstein's photoelectric equation, $K_{\\max} = h\\nu - \\phi_0 = 3.5 - 2.2 = 1.3\\text{ eV}$.",
  66:     },
  67:     {
  68:         "number": 6,
  69:         "subject": "Chemistry",
  70:         "topic": "Atomic Structure",
  71:         "text": "Which set of quantum numbers $(n, l, m_l, m_s)$ is NOT permissible for an electron in an atom?",
  72:         "options": {"A": "$(3, 2, -2, +1/2)$", "B": "$(4, 0, 0, -1/2)$", "C": "$(3, 3, -1, +1/2)$", "D": "$(2, 1, 0, -1/2)$"},
  73:         "correct_option": "C",
  74:         "explanation": "The azimuthal quantum number $l$ must satisfy $0 \\le l \\le n - 1$. For $n=3$, $l=3$ is invalid.",
  75:     },
  76:     {
  77:         "number": 7,
  78:         "subject": "Chemistry",
  79:         "topic": "Chemical Bonding",
  80:         "text": "What is the hybridisation and shape of $\\text{SF}_4$ according to VSEPR theory?",
  81:         "options": {"A": "$sp^3$, Tetrahedral", "B": "$sp^3d$, See-saw", "C": "$sp^3d^2$, Square planar", "D": "$sp^2$, Trigonal planar"},
  82:         "correct_option": "B",
  83:         "explanation": "Sulfur in $\\text{SF}_4$ has 4 bond pairs and 1 lone pair, giving $sp^3d$ hybridisation and a see-saw geometry.",
  84:     },
  85:     {
  86:         "number": 8,
  87:         "subject": "Chemistry",
  88:         "topic": "Equilibrium",
  89:         "text": "What is the pH of a $10^{-3}\\text{ M}$ aqueous solution of $\\text{HCl}$ at $298\\text{ K}$?",
  90:         "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
  91:         "correct_option": "C",
  92:         "explanation": "$\\text{HCl}$ is a strong acid, so $[\\text{H}^+] = 10^{-3}\\text{ M}$ and $\\text{pH} = 3$.",
  93:     },
  94:     {
  95:         "number": 9,
  96:         "subject": "Chemistry",
  97:         "topic": "Organic Chemistry",
  98:         "text": "Which of the following carbocations is the most stable?",
  99:         "options": {"A": "$\\text{CH}_3^+$", "B": "$\\text{CH}_3\\text{CH}_2^+$", "C": "$(\\text{CH}_3)_2\\text{CH}^+$", "D": "$(\\text{CH}_3)_3\\text{C}^+$"},
 100:         "correct_option": "D",
 101:         "explanation": "Tertiary carbocation $(\\text{CH}_3)_3\\text{C}^+$ is stabilized by 9 $\\alpha$-hydrogens via hyperconjugation.",
 102:     },
 103:     {
 104:         "number": 10,
 105:         "subject": "Chemistry",
 106:         "topic": "Electrochemistry",
 107:         "text": "In the Daniell cell, which species undergoes oxidation at the anode?",
 108:         "options": {"A": "$\\text{Cu}(s)$", "B": "$\\text{Zn}(s)$", "C": "$\\text{Cu}^{2+}(aq)$", "D": "$\\text{Zn}^{2+}(aq)$"},
 109:         "correct_option": "B",
 110:         "explanation": "Zinc has a lower reduction potential than copper, so $\\text{Zn}(s) \\to \\text{Zn}^{2+}(aq) + 2e^-$ occurs at the anode.",
 111:     },
 112:     {
 113:         "number": 11,
 114:         "subject": "Mathematics",
 115:         "topic": "Calculus",
 116:         "text": "Evaluate the definite integral $\\int_0^1 (3x^2 + 2x)\\,dx$.",
 117:         "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
 118:         "correct_option": "B",
 119:         "explanation": "The antiderivative is $x^3 + x^2$. Evaluating from $0$ to $1$ gives $2$.",
 120:     },
 121:     {
 122:         "number": 12,
 123:         "subject": "Mathematics",
 124:         "topic": "Algebra",
 125:         "text": "If the roots of $x^2 - 5x + k = 0$ differ by $1$, what is the value of $k$?",
 126:         "options": {"A": "4", "B": "6", "C": "8", "D": "12"},
 127:         "correct_option": "B",
 128:         "explanation": "$(\\alpha - \\beta)^2 = (\\alpha + \\beta)^2 - 4\\alpha\\beta \\implies 1 = 25 - 4k \\implies k = 6$.",
 129:     },
 130:     {
 131:         "number": 13,
 132:         "subject": "Mathematics",
 133:         "topic": "Matrices",
 134:         "text": "If $A = \\begin{pmatrix} 2 & 3 \\\\ 1 & 4 \\end{pmatrix}$, what is $\\det(A)$?",
 135:         "options": {"A": "5", "B": "8", "C": "11", "D": "-5"},
 136:         "correct_option": "A",
 137:         "explanation": "$\\det(A) = (2)(4) - (3)(1) = 5$.",
 138:     },
 139:     {
 140:         "number": 14,
 141:         "subject": "Mathematics",
 142:         "topic": "Probability",
 143:         "text": "Two fair dice are rolled simultaneously. What is the probability of getting a sum equal to $7$?",
 144:         "options": {"A": "$1/12$", "B": "$1/6$", "C": "$1/9$", "D": "$5/36$"},
 145:         "correct_option": "B",
 146:         "explanation": "6 favorable outcomes out of 36 total outcomes: $6/36 = 1/6$.",
 147:     },
 148:     {
 149:         "number": 15,
 150:         "subject": "Mathematics",
 151:         "topic": "Trigonometry",
 152:         "text": "What is the principal value of $\\sin^{-1}\\left(\\frac{\\sqrt{3}}{2}\\right)$?",
 153:         "options": {"A": "$\\pi/6$", "B": "$\\pi/4$", "C": "$\\pi/3$", "D": "$\\pi/2$"},
 154:         "correct_option": "C",
 155:         "explanation": "Since $\\sin(\\pi/3) = \\sqrt{3}/2$, the principal value is $\\pi/3$.",
 156:     },
 157:     {
 158:         "number": 16,
 159:         "subject": "Biology",
 160:         "topic": "Cell Biology",
 161:         "text": "Which organelle is responsible for ATP synthesis through oxidative phosphorylation in eukaryotic cells?",
 162:         "options": {"A": "Golgi apparatus", "B": "Lysosome", "C": "Mitochondrion", "D": "Peroxisome"},
 163:         "correct_option": "C",
 164:         "explanation": "The inner mitochondrial membrane houses the electron transport chain and ATP synthase.",
 165:     },
 166:     {
 167:         "number": 17,
 168:         "subject": "Biology",
 169:         "topic": "Genetics",
 170:         "text": "In a classic Mendelian monohybrid cross between two heterozygotes ($Tt \\times Tt$), what is the phenotypic ratio in the $F_2$ generation?",
 171:         "options": {"A": "1 : 1", "B": "2 : 1", "C": "3 : 1", "D": "9 : 3 : 3 : 1"},
 172:         "correct_option": "C",
 173:         "explanation": "The $F_2$ genotypes yield a $3:1$ dominant-to-recessive phenotypic ratio.",
 174:     },
 175:     {
 176:         "number": 18,
 177:         "subject": "Biology",
 178:         "topic": "Plant Physiology",
 179:         "text": "Where do the light-dependent reactions of photosynthesis take place inside a chloroplast?",
 180:         "options": {"A": "Stroma", "B": "Thylakoid membrane", "C": "Outer envelope", "D": "Matrix"},
 181:         "correct_option": "B",
 182:         "explanation": "Photosystems I and II are embedded in the thylakoid membranes.",
 183:     },
 184:     {
 185:         "number": 19,
 186:         "subject": "Biology",
 187:         "topic": "Human Physiology",
 188:         "text": "Which valve prevents backflow of blood from the left ventricle into the left atrium?",
 189:         "options": {"A": "Tricuspid valve", "B": "Pulmonary valve", "C": "Bicuspid (Mitral) valve", "D": "Aortic valve"},
 190:         "correct_option": "C",
 191:         "explanation": "The bicuspid (mitral) valve guards the left atrioventricular opening.",
 192:     },
 193:     {
 194:         "number": 20,
 195:         "subject": "Biology",
 196:         "topic": "Ecology",
 197:         "text": "In a terrestrial food chain, approximately what percentage of energy is transferred from one trophic level to the next?",
 198:         "options": {"A": "1%", "B": "10%", "C": "25%", "D": "50%"},
 199:         "correct_option": "B",
 200:         "explanation": "According to Lindeman's 10% law, about 10% of energy is transferred to the next level.",
 201:     },
 202: ]
 203: 
 204: 
 205: def seed_demo_for_user(user_id: int) -> None:
 206:     """Seed default settings and a 20-question demo exam for a newly registered user."""
 207:     Setting.set_many(user_id, DEFAULT_SETTINGS)
 208: 
 209:     if Exam.query.filter_by(user_id=user_id).count() > 0:
 210:         return
 211: 
 212:     exam = Exam(
 213:         user_id=user_id,
 214:         title="STEM Foundation Mock Test #1 (Demo)",
 215:         type="1h",
 216:         duration_min=60,
 217:         marks_correct=4.0,
 218:         marks_negative=1.0,
 219:         shuffle_questions=False,
 220:         shuffle_options=False,
 221:         source="pdf",
 222:         pdf_filename="demo_stem_mock_1.pdf",
 223:         created_at=utcnow() - timedelta(days=2),
 224:     )
 225:     db.session.add(exam)
 226:     db.session.flush()
 227: 
 228:     q_objs = []
 229:     for item in DEMO_QUESTIONS:
 230:         q = Question(
 231:             exam_id=exam.id,
 232:             number=item["number"],
 233:             text=item["text"],
 234:             subject=item["subject"],
 235:             topic=item["topic"],
 236:             correct_option=item["correct_option"],
 237:             explanation=item["explanation"],
 238:             confidence=1.0,
 239:         )
 240:         q.options = item["options"]
 241:         db.session.add(q)
 242:         q_objs.append(q)
 243:     db.session.flush()
 244: 
 245:     started = utcnow() - timedelta(days=1, hours=2)
 246:     submitted = started + timedelta(minutes=34)
 247:     attempt = Attempt(
 248:         user_id=user_id,
 249:         exam_id=exam.id,
 250:         started_at=started,
 251:         ends_at=started + timedelta(minutes=60),
 252:         submitted_at=submitted,
 253:         status="submitted",
 254:         score=0.0,
 255:         max_score=len(q_objs) * 4.0,
 256:         time_spent_sec=34 * 60,
 257:         remaining_sec=0,
 258:         tab_switches=0,
 259:     )
 260:     db.session.add(attempt)
 261:     db.session.flush()
 262: 
 263:     score = 0.0
 264:     wrong_choices = {2: "A", 8: "B", 12: "A"}
 265:     skipped_nums = {18}
 266:     reason_map = {
 267:         2: ("Concept gap", "Unresolved", "Remember magnification m = -1 means u = 2f."),
 268:         8: ("Calculation error", "Revised", "Check -log10(10^-3) carefully."),
 269:         12: ("Silly mistake", "Unresolved", "Used sum of roots instead of difference."),
 270:         18: ("Time pressure", "Unresolved", "Skipped during first pass; review chloroplast structure."),
 271:     }
 272: 
 273:     for q in q_objs:
 274:         if q.number in skipped_nums:
 275:             chosen, is_corr, status, t_sec = None, None, "not_answered", 42
 276:         elif q.number in wrong_choices:
 277:             chosen, is_corr, status, t_sec = wrong_choices[q.number], False, "answered", 115
 278:             score -= exam.marks_negative
 279:         else:
 280:             chosen, is_corr, status, t_sec = q.correct_option, True, "answered", 68
 281:             score += exam.marks_correct
 282: 
 283:         db.session.add(
 284:             Response(
 285:                 user_id=user_id,
 286:                 attempt_id=attempt.id,
 287:                 question_id=q.id,
 288:                 chosen_option=chosen,
 289:                 status=status,
 290:                 marked=(q.number in {2, 18}),
 291:                 time_spent_sec=t_sec,
 292:                 is_correct=is_corr,
 293:             )
 294:         )
 295: 
 296:         if is_corr is False or chosen is None:
 297:             tag, err_status, note_txt = reason_map[q.number]
 298:             db.session.add(
 299:                 ErrorEntry(
 300:                     user_id=user_id,
 301:                     question_id=q.id,
 302:                     attempt_id=attempt.id,
 303:                     exam_type=exam.type,
 304:                     reason_tag=tag,
 305:                     status=err_status,
 306:                     note=note_txt,
 307:                     next_review_at=utcnow(),
 308:                     times_retried=0,
 309:                 )
 310:             )
 311:             db.session.add(Note(user_id=user_id, question_id=q.id, text=note_txt))
 312: 
 313:     attempt.score = round(score, 2)
 314:     db.session.commit()
```

### File: `static/css/styles.css` (518 lines)
```css
   1: /* ExamForge Design System — Light & Low-Glare Dark Themes + 4 Accent Palettes */
   2: 
   3: :root {
   4:   --ef-font-heading: 'Outfit', system-ui, -apple-system, sans-serif;
   5:   --ef-font-body: 'Inter', system-ui, -apple-system, sans-serif;
   6:   --ef-font-mono: 'Fira Code', ui-monospace, monospace;
   7: 
   8:   --ef-bg: #f4f6fb;
   9:   --ef-surface: #ffffff;
  10:   --ef-surface-alt: #f8fafc;
  11:   --ef-border: #e2e8f0;
  12:   --ef-text: #1e293b;
  13:   --ef-text-muted: #64748b;
  14:   --ef-header-bg: #0f172a;
  15:   --ef-header-text: #f1f5f9;
  16:   --ef-shadow: 0 4px 20px rgba(15, 23, 42, 0.06);
  17:   --ef-radius: 14px;
  18:   --ef-radius-sm: 10px;
  19: 
  20:   --ef-accent: #4f46e5;
  21:   --ef-accent-hover: #4338ca;
  22:   --ef-accent-soft: rgba(79, 70, 229, 0.12);
  23:   --ef-gradient: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
  24: }
  25: 
  26: /* Accent Palettes */
  27: [data-accent="indigo"] {
  28:   --ef-accent: #4f46e5;
  29:   --ef-accent-hover: #4338ca;
  30:   --ef-accent-soft: rgba(79, 70, 229, 0.14);
  31:   --ef-gradient: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%);
  32: }
  33: [data-accent="emerald"] {
  34:   --ef-accent: #059669;
  35:   --ef-accent-hover: #047857;
  36:   --ef-accent-soft: rgba(5, 150, 105, 0.14);
  37:   --ef-gradient: linear-gradient(135deg, #059669 0%, #10b981 100%);
  38: }
  39: [data-accent="purple"] {
  40:   --ef-accent: #7c3aed;
  41:   --ef-accent-hover: #6d28d9;
  42:   --ef-accent-soft: rgba(124, 58, 237, 0.14);
  43:   --ef-gradient: linear-gradient(135deg, #7c3aed 0%, #a855f7 100%);
  44: }
  45: [data-accent="amber"] {
  46:   --ef-accent: #d97706;
  47:   --ef-accent-hover: #b45309;
  48:   --ef-accent-soft: rgba(217, 119, 6, 0.14);
  49:   --ef-gradient: linear-gradient(135deg, #d97706 0%, #f59e0b 100%);
  50: }
  51: 
  52: /* Low-glare Dark Theme (no pure black #000, no pure white #fff) */
  53: [data-bs-theme="dark"] {
  54:   --ef-bg: #111827;
  55:   --ef-surface: #1e293b;
  56:   --ef-surface-alt: #172033;
  57:   --ef-border: #334155;
  58:   --ef-text: #e2e8f0;
  59:   --ef-text-muted: #94a3b8;
  60:   --ef-header-bg: #0b1120;
  61:   --ef-header-text: #e2e8f0;
  62:   --ef-shadow: 0 6px 24px rgba(2, 6, 23, 0.4);
  63: }
  64: 
  65: [v-cloak] { display: none !important; }
  66: 
  67: * {
  68:   transition: background-color 200ms ease, border-color 200ms ease, color 150ms ease;
  69: }
  70: @media (prefers-reduced-motion: reduce) {
  71:   * { transition: none !important; animation: none !important; }
  72: }
  73: 
  74: body {
  75:   font-family: var(--ef-font-body);
  76:   background-color: var(--ef-bg);
  77:   color: var(--ef-text);
  78:   margin: 0;
  79:   min-height: 100vh;
  80: }
  81: 
  82: h1, h2, h3, h4, h5, h6, .ef-heading {
  83:   font-family: var(--ef-font-heading);
  84:   letter-spacing: -0.015em;
  85: }
  86: 
  87: .ef-mono { font-family: var(--ef-font-mono); }
  88: 
  89: /* Sticky Dark Header */
  90: .ef-header {
  91:   background: var(--ef-header-bg);
  92:   color: var(--ef-header-text);
  93:   height: 64px;
  94:   display: flex;
  95:   align-items: center;
  96:   border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  97:   z-index: 1030;
  98: }
  99: 
 100: .ef-brand {
 101:   color: #f8fafc;
 102:   font-family: var(--ef-font-heading);
 103:   font-weight: 700;
 104:   font-size: 1.25rem;
 105: }
 106: 
 107: .ef-brand-icon {
 108:   width: 34px;
 109:   height: 34px;
 110:   border-radius: 10px;
 111:   background: var(--ef-gradient);
 112:   display: inline-flex;
 113:   align-items: center;
 114:   justify-content: center;
 115:   color: #fff;
 116:   font-size: 1.05rem;
 117: }
 118: 
 119: .ef-badge-subtle {
 120:   background: rgba(255, 255, 255, 0.1);
 121:   color: #cbd5e1;
 122:   font-weight: 500;
 123: }
 124: 
 125: .ef-badge-accent {
 126:   background: var(--ef-accent-soft);
 127:   color: var(--ef-accent);
 128:   font-weight: 600;
 129: }
 130: 
 131: .ef-icon-btn {
 132:   color: var(--ef-header-text);
 133:   background: rgba(255, 255, 255, 0.07);
 134:   border: 1px solid rgba(255, 255, 255, 0.1);
 135:   border-radius: 10px;
 136:   padding: 6px 10px;
 137: }
 138: .ef-icon-btn:hover {
 139:   background: rgba(255, 255, 255, 0.15);
 140:   color: #fff;
 141: }
 142: 
 143: .ef-palette-dot {
 144:   width: 14px;
 145:   height: 14px;
 146:   border-radius: 50%;
 147:   display: inline-block;
 148:   border: 2px solid rgba(255, 255, 255, 0.7);
 149: }
 150: .ef-palette-dot[data-palette="indigo"] { background: #4f46e5; }
 151: .ef-palette-dot[data-palette="emerald"] { background: #059669; }
 152: .ef-palette-dot[data-palette="purple"] { background: #7c3aed; }
 153: .ef-palette-dot[data-palette="amber"] { background: #d97706; }
 154: 
 155: /* Search */
 156: .ef-search-wrap { position: relative; }
 157: .ef-search-icon {
 158:   position: absolute;
 159:   left: 12px;
 160:   color: #94a3b8;
 161:   pointer-events: none;
 162: }
 163: .ef-search-input {
 164:   padding-left: 34px;
 165:   background: rgba(255, 255, 255, 0.08);
 166:   border: 1px solid rgba(255, 255, 255, 0.14);
 167:   color: #f8fafc;
 168:   border-radius: 10px;
 169: }
 170: .ef-search-input::placeholder { color: #94a3b8; }
 171: .ef-search-input:focus {
 172:   background: rgba(255, 255, 255, 0.14);
 173:   color: #fff;
 174:   border-color: var(--ef-accent);
 175:   box-shadow: 0 0 0 3px var(--ef-accent-soft);
 176: }
 177: .ef-search-dropdown {
 178:   position: absolute;
 179:   top: 110%;
 180:   left: 0;
 181:   right: 0;
 182:   background: var(--ef-surface);
 183:   color: var(--ef-text);
 184:   border: 1px solid var(--ef-border);
 185:   border-radius: var(--ef-radius-sm);
 186:   max-height: 360px;
 187:   overflow-y: auto;
 188:   z-index: 1050;
 189: }
 190: .ef-search-item {
 191:   border: none;
 192:   background: transparent;
 193:   padding: 10px 14px;
 194:   border-bottom: 1px solid var(--ef-border);
 195:   color: var(--ef-text);
 196: }
 197: .ef-search-item:hover { background: var(--ef-accent-soft); }
 198: 
 199: /* Shell & Sidebar */
 200: .ef-shell {
 201:   display: flex;
 202:   min-height: calc(100vh - 64px);
 203: }
 204: .ef-shell-focus {
 205:   min-height: 100vh;
 206: }
 207: .ef-sidebar {
 208:   width: 248px;
 209:   flex-shrink: 0;
 210:   background: var(--ef-surface);
 211:   border-right: 1px solid var(--ef-border);
 212:   padding: 20px 14px;
 213:   position: sticky;
 214:   top: 64px;
 215:   height: calc(100vh - 64px);
 216: }
 217: .ef-nav-list {
 218:   display: flex;
 219:   flex-direction: column;
 220:   gap: 6px;
 221: }
 222: .ef-nav-item {
 223:   display: flex;
 224:   align-items: center;
 225:   gap: 12px;
 226:   padding: 11px 14px;
 227:   border-radius: 12px;
 228:   text-decoration: none;
 229:   color: var(--ef-text-muted);
 230:   font-weight: 500;
 231: }
 232: .ef-nav-item:hover {
 233:   background: var(--ef-accent-soft);
 234:   color: var(--ef-accent);
 235: }
 236: .ef-nav-item.active {
 237:   background: var(--ef-gradient);
 238:   color: #fff;
 239:   box-shadow: 0 4px 12px var(--ef-accent-soft);
 240: }
 241: .ef-mini-goal-card {
 242:   background: var(--ef-surface-alt);
 243:   border: 1px solid var(--ef-border);
 244:   border-radius: var(--ef-radius-sm);
 245:   padding: 12px;
 246: }
 247: 
 248: .ef-main {
 249:   flex: 1;
 250:   padding: 24px;
 251:   max-width: 1440px;
 252:   margin: 0 auto;
 253:   width: 100%;
 254:   padding-bottom: 84px;
 255: }
 256: 
 257: /* Mobile Bottom Nav */
 258: .ef-bottom-nav {
 259:   position: fixed;
 260:   bottom: 0;
 261:   left: 0;
 262:   right: 0;
 263:   height: 64px;
 264:   background: var(--ef-surface);
 265:   border-top: 1px solid var(--ef-border);
 266:   display: flex;
 267:   justify-content: space-around;
 268:   align-items: center;
 269:   z-index: 1030;
 270: }
 271: .ef-bottom-link {
 272:   display: flex;
 273:   flex-direction: column;
 274:   align-items: center;
 275:   font-size: 0.72rem;
 276:   text-decoration: none;
 277:   color: var(--ef-text-muted);
 278:   gap: 2px;
 279: }
 280: .ef-bottom-link i { font-size: 1.2rem; }
 281: .ef-bottom-link.active { color: var(--ef-accent); font-weight: 600; }
 282: 
 283: /* Cards & Buttons */
 284: .ef-card {
 285:   background: var(--ef-surface);
 286:   border: 1px solid var(--ef-border);
 287:   border-radius: var(--ef-radius);
 288:   box-shadow: var(--ef-shadow);
 289:   padding: 20px;
 290: }
 291: 
 292: .btn-ef-primary {
 293:   background: var(--ef-gradient);
 294:   border: none;
 295:   color: #fff;
 296:   font-weight: 600;
 297:   border-radius: 10px;
 298:   padding: 8px 18px;
 299: }
 300: .btn-ef-primary:hover {
 301:   filter: brightness(1.06);
 302:   color: #fff;
 303: }
 304: 
 305: /* Upload Dropzone */
 306: .ef-dropzone {
 307:   border: 2px dashed var(--ef-border);
 308:   border-radius: var(--ef-radius);
 309:   padding: 32px 20px;
 310:   text-align: center;
 311:   background: var(--ef-surface-alt);
 312:   cursor: pointer;
 313: }
 314: .ef-dropzone.dragging, .ef-dropzone:hover {
 315:   border-color: var(--ef-accent);
 316:   background: var(--ef-accent-soft);
 317: }
 318: 
 319: /* Exam Runner */
 320: .ef-exam-topbar {
 321:   position: sticky;
 322:   top: 0;
 323:   z-index: 1040;
 324:   background: var(--ef-header-bg);
 325:   color: #f8fafc;
 326:   padding: 12px 20px;
 327:   border-bottom: 1px solid rgba(255, 255, 255, 0.1);
 328: }
 329: .ef-timer-pill {
 330:   font-family: var(--ef-font-mono);
 331:   font-size: 1.45rem;
 332:   font-weight: 700;
 333:   padding: 6px 16px;
 334:   border-radius: 12px;
 335:   background: rgba(255, 255, 255, 0.1);
 336:   color: #f8fafc;
 337: }
 338: .ef-timer-pill.amber { background: #d97706; color: #fff; }
 339: .ef-timer-pill.red { background: #dc2626; color: #fff; animation: efPulse 1s infinite; }
 340: 
 341: @keyframes efPulse {
 342:   0%, 100% { opacity: 1; }
 343:   50% { opacity: 0.78; }
 344: }
 345: 
 346: .ef-option-card {
 347:   display: flex;
 348:   align-items: flex-start;
 349:   gap: 14px;
 350:   padding: 14px 18px;
 351:   border: 2px solid var(--ef-border);
 352:   border-radius: 12px;
 353:   background: var(--ef-surface);
 354:   cursor: pointer;
 355:   width: 100%;
 356:   text-align: left;
 357:   color: var(--ef-text);
 358: }
 359: .ef-option-card:hover {
 360:   border-color: var(--ef-accent);
 361:   background: var(--ef-accent-soft);
 362: }
 363: .ef-option-card.selected {
 364:   border-color: var(--ef-accent);
 365:   background: var(--ef-accent-soft);
 366:   box-shadow: 0 0 0 3px var(--ef-accent-soft);
 367: }
 368: .ef-option-badge {
 369:   width: 32px;
 370:   height: 32px;
 371:   border-radius: 8px;
 372:   background: var(--ef-surface-alt);
 373:   border: 1px solid var(--ef-border);
 374:   display: inline-flex;
 375:   align-items: center;
 376:   justify-content: center;
 377:   font-weight: 700;
 378:   flex-shrink: 0;
 379: }
 380: .ef-option-card.selected .ef-option-badge {
 381:   background: var(--ef-accent);
 382:   color: #fff;
 383:   border-color: var(--ef-accent);
 384: }
 385: 
 386: /* Question Palette */
 387: .ef-palette-grid {
 388:   display: grid;
 389:   grid-template-columns: repeat(5, 1fr);
 390:   gap: 8px;
 391: }
 392: .ef-q-btn {
 393:   height: 38px;
 394:   border-radius: 10px;
 395:   border: 1px solid var(--ef-border);
 396:   font-weight: 600;
 397:   font-size: 0.85rem;
 398:   background: var(--ef-surface-alt);
 399:   color: var(--ef-text);
 400: }
 401: .ef-q-btn.current { outline: 2px solid var(--ef-accent); outline-offset: 2px; }
 402: .ef-q-btn.not_visited { background: var(--ef-surface-alt); color: var(--ef-text-muted); }
 403: .ef-q-btn.not_answered { background: #fee2e2; color: #b91c1c; border-color: #fca5a5; }
 404: .ef-q-btn.answered { background: #dcfce7; color: #15803d; border-color: #86efac; }
 405: .ef-q-btn.marked { background: #fef3c7; color: #b45309; border-color: #fcd34d; }
 406: .ef-q-btn.answered_marked { background: #e0e7ff; color: #4338ca; border-color: #a5b4fc; }
 407: 
 408: /* Heatmap */
 409: .ef-heatmap {
 410:   display: flex;
 411:   flex-wrap: wrap;
 412:   gap: 4px;
 413: }
 414: .ef-heat-cell {
 415:   width: 14px;
 416:   height: 14px;
 417:   border-radius: 3px;
 418:   background: var(--ef-border);
 419: }
 420: .ef-heat-cell.lvl-1 { background: #a5b4fc; }
 421: .ef-heat-cell.lvl-2 { background: #6366f1; }
 422: .ef-heat-cell.lvl-3 { background: #4338ca; }
 423: 
 424: /* Mastered Error Fade */
 425: .ef-error-mastered {
 426:   opacity: 0.58;
 427: }
 428: 
 429: /* Toast & Modal */
 430: .ef-toast-container {
 431:   position: fixed;
 432:   bottom: 80px;
 433:   right: 20px;
 434:   z-index: 1080;
 435:   display: flex;
 436:   flex-direction: column;
 437:   gap: 10px;
 438: }
 439: .ef-toast {
 440:   display: flex;
 441:   align-items: center;
 442:   gap: 10px;
 443:   padding: 12px 16px;
 444:   border-radius: 12px;
 445:   background: var(--ef-surface);
 446:   border: 1px solid var(--ef-border);
 447:   min-width: 260px;
 448: }
 449: .ef-toast-success { border-left: 4px solid #10b981; }
 450: .ef-toast-error { border-left: 4px solid #ef4444; }
 451: .ef-toast-info { border-left: 4px solid var(--ef-accent); }
 452: 
 453: .ef-modal-backdrop {
 454:   position: fixed;
 455:   inset: 0;
 456:   background: rgba(15, 23, 42, 0.55);
 457:   backdrop-filter: blur(3px);
 458:   display: flex;
 459:   align-items: center;
 460:   justify-content: center;
 461:   z-index: 1090;
 462:   padding: 16px;
 463: }
 464: .ef-modal-card {
 465:   background: var(--ef-surface);
 466:   color: var(--ef-text);
 467:   border: 1px solid var(--ef-border);
 468:   border-radius: var(--ef-radius);
 469:   padding: 24px;
 470:   width: 100%;
 471:   max-width: 560px;
 472:   max-height: 90vh;
 473:   overflow-y: auto;
 474: }
 475: 
 476: /* Skeleton Loader */
 477: .ef-skeleton {
 478:   background: linear-gradient(90deg, var(--ef-border) 25%, var(--ef-surface-alt) 50%, var(--ef-border) 75%);
 479:   background-size: 200% 100%;
 480:   animation: efShimmer 1.4s infinite;
 481:   border-radius: 8px;
 482: }
 483: @keyframes efShimmer {
 484:   0% { background-position: 200% 0; }
 485:   100% { background-position: -200% 0; }
 486: }
 487: 
 488: /* Focus rings */
 489: :focus-visible {
 490:   outline: 2px solid var(--ef-accent);
 491:   outline-offset: 2px;
 492: }
 493: 
 494: /* A4 Print Styles for Error Notebook Export */
 495: @media print {
 496:   @page {
 497:     size: A4 portrait;
 498:     margin: 14mm;
 499:   }
 500:   body {
 501:     background: #fff !important;
 502:     color: #000 !important;
 503:   }
 504:   .ef-header, .ef-sidebar, .ef-bottom-nav, .no-print {
 505:     display: none !important;
 506:   }
 507:   .ef-main {
 508:     padding: 0 !important;
 509:     max-width: 100% !important;
 510:   }
 511:   .ef-card {
 512:     box-shadow: none !important;
 513:     border: 1px solid #cbd5e1 !important;
 514:     break-inside: avoid;
 515:     margin-bottom: 12px !important;
 516:   }
 517: }
 518: 
```

### File: `static/js/api.js` (80 lines)
```js
   1: /* Lightweight Fetch API wrapper for ExamForge */
   2: 
   3: const api = {
   4:   async request(url, options = {}) {
   5:     const res = await fetch(url, options);
   6:     let data = {};
   7:     const ct = res.headers.get("content-type") || "";
   8:     if (ct.includes("application/json")) {
   9:       data = await res.json();
  10:     } else {
  11:       const txt = await res.text();
  12:       data = { error: txt || res.statusText };
  13:     }
  14:     if (!res.ok) {
  15:       throw new Error(data.error || `Request failed (${res.status})`);
  16:     }
  17:     return data;
  18:   },
  19: 
  20:   get(url) {
  21:     return this.request(url);
  22:   },
  23: 
  24:   post(url, body) {
  25:     return this.request(url, {
  26:       method: "POST",
  27:       headers: { "Content-Type": "application/json" },
  28:       body: JSON.stringify(body || {}),
  29:     });
  30:   },
  31: 
  32:   patch(url, body) {
  33:     return this.request(url, {
  34:       method: "PATCH",
  35:       headers: { "Content-Type": "application/json" },
  36:       body: JSON.stringify(body || {}),
  37:     });
  38:   },
  39: 
  40:   put(url, body) {
  41:     return this.request(url, {
  42:       method: "PUT",
  43:       headers: { "Content-Type": "application/json" },
  44:       body: JSON.stringify(body || {}),
  45:     });
  46:   },
  47: 
  48:   del(url) {
  49:     return this.request(url, { method: "DELETE" });
  50:   },
  51: 
  52:   upload(url, formData) {
  53:     return this.request(url, {
  54:       method: "POST",
  55:       body: formData,
  56:     });
  57:   },
  58: };
  59: 
  60: function sanitizeText(str) {
  61:   if (!str) return "";
  62:   if (window.DOMPurify) return window.DOMPurify.sanitize(String(str), { ALLOWED_TAGS: [] });
  63:   return String(str);
  64: }
  65: 
  66: function renderMathIn(el) {
  67:   if (!el || typeof window.renderMathInElement !== "function") return;
  68:   try {
  69:     window.renderMathInElement(el, {
  70:       delimiters: [
  71:         { left: "$$", right: "$$", display: true },
  72:         { left: "$", right: "$", display: false },
  73:         { left: "\\(", right: "\\)", display: false },
  74:         { left: "\\[", right: "\\]", display: true },
  75:       ],
  76:       throwOnError: false,
  77:     });
  78:   } catch (_) {}
  79: }
  80: 
```

### File: `static/js/app.js` (144 lines)
```js
   1: /* Root Vue 3 Application — Auth, Onboarding Tour, Search & PWA Install */
   2: 
   3: const app = Vue.createApp({
   4:   setup() {
   5:     const { ref, reactive, computed, onMounted } = Vue;
   6:     const route = VueRouter.useRoute();
   7:     const routerInst = VueRouter.useRouter();
   8: 
   9:     const searchQuery = ref("");
  10:     const searchResults = ref([]);
  11:     const searchOpen = ref(false);
  12:     const searchLoading = ref(false);
  13:     const searchInputRef = ref(null);
  14:     const shortcutsModalOpen = ref(false);
  15: 
  16:     // Auth form state
  17:     const authMode = ref("login");
  18:     const authLoading = ref(false);
  19:     const authError = ref("");
  20:     const authForm = reactive({ username: "", password: "", invite_code: "" });
  21: 
  22:     // 4-Step Onboarding Tour state
  23:     const onboardingStep = ref(0);
  24:     const onboardingSteps = [
  25:       { title: "1. Upload Any Question PDF", text: "Go to Take Test, pick 1 Hour, 2 Hour, or 3 Hour, and upload your PDF. Review and fix questions side-by-side before starting." },
  26:       { title: "2. Take Your Timed Test", text: "Your progress autosaves every 5 seconds and the timer runs cleanly in the background until time ends." },
  27:       { title: "3. Upload Answer Key & Solutions", text: "After the test finishes, open Answers & Solutions to upload the answer key PDF (or use the quick grid) and view explanations." },
  28:       { title: "4. Master Mistakes in Error Analysis", text: "Every wrong or skipped question is saved automatically. Tag your mistake reason and practice only your errors with Retry Mode!" },
  29:     ];
  30: 
  31:     let searchTimer = null;
  32:     const isExamFocusMode = computed(() => Boolean(route.meta && route.meta.focusMode));
  33: 
  34:     async function submitAuth() {
  35:       authError.value = "";
  36:       authLoading.value = true;
  37:       try {
  38:         const endpoint = authMode.value === "register" ? "/api/auth/register" : "/api/auth/login";
  39:         const res = await api.post(endpoint, authForm);
  40:         store.user = res.user;
  41:         await store.loadSettings();
  42:         store.toast(`Welcome, ${res.user.username}!`, "success");
  43:       } catch (err) {
  44:         authError.value = err.message;
  45:       } finally {
  46:         authLoading.value = false;
  47:       }
  48:     }
  49: 
  50:     async function finishOnboarding() {
  51:       try {
  52:         await api.post("/api/auth/onboarding-done", {});
  53:       } catch (_) {}
  54:       if (store.user) store.user.onboarding_done = true;
  55:     }
  56: 
  57:     function installPwa() {
  58:       if (!store.installPrompt) return;
  59:       store.installPrompt.prompt();
  60:       store.installPrompt.userChoice?.finally(() => { store.installPrompt = null; });
  61:     }
  62: 
  63:     function onSearchInput() {
  64:       clearTimeout(searchTimer);
  65:       const q = searchQuery.value.trim();
  66:       if (!q) {
  67:         searchResults.value = [];
  68:         return;
  69:       }
  70:       searchLoading.value = true;
  71:       searchOpen.value = true;
  72:       searchTimer = setTimeout(async () => {
  73:         try {
  74:           const res = await api.get(`/api/search?q=${encodeURIComponent(q)}`);
  75:           searchResults.value = res.results || [];
  76:         } catch (_) {
  77:           searchResults.value = [];
  78:         } finally {
  79:           searchLoading.value = false;
  80:         }
  81:       }, 220);
  82:     }
  83: 
  84:     function openSearchResult(_item) {
  85:       searchOpen.value = false;
  86:       routerInst.push("/solutions");
  87:     }
  88: 
  89:     onMounted(async () => {
  90:       await store.checkAuth();
  91:       if (store.user) {
  92:         await store.loadSettings();
  93:       }
  94:       window.addEventListener("beforeinstallprompt", (e) => {
  95:         e.preventDefault();
  96:         store.installPrompt = e;
  97:       });
  98:       window.addEventListener("keydown", (e) => {
  99:         if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
 100:           if (e.key === "Escape") {
 101:             searchOpen.value = false;
 102:             document.activeElement.blur();
 103:           }
 104:           return;
 105:         }
 106:         if (e.key === "?") {
 107:           e.preventDefault();
 108:           shortcutsModalOpen.value = !shortcutsModalOpen.value;
 109:         } else if (e.key === "/") {
 110:           e.preventDefault();
 111:           searchInputRef.value?.focus();
 112:         } else if (e.key === "Escape") {
 113:           shortcutsModalOpen.value = false;
 114:           searchOpen.value = false;
 115:         }
 116:       });
 117:     });
 118: 
 119:     return {
 120:       store,
 121:       isExamFocusMode,
 122:       authMode,
 123:       authLoading,
 124:       authError,
 125:       authForm,
 126:       submitAuth,
 127:       onboardingStep,
 128:       onboardingSteps,
 129:       finishOnboarding,
 130:       installPwa,
 131:       searchQuery,
 132:       searchResults,
 133:       searchOpen,
 134:       searchLoading,
 135:       searchInputRef,
 136:       shortcutsModalOpen,
 137:       onSearchInput,
 138:       openSearchResult,
 139:     };
 140:   },
 141: });
 142: 
 143: app.use(router);
 144: app.mount("#app");
```

### File: `static/js/router.js` (17 lines)
```js
   1: /* Vue Router Configuration (Hash History) */
   2: 
   3: const routes = [
   4:   { path: "/", name: "dashboard", component: DashboardView },
   5:   { path: "/take-test", name: "take-test", component: TakeTestView },
   6:   { path: "/exam/:attemptId", name: "exam-runner", component: ExamRunnerView, meta: { focusMode: true } },
   7:   { path: "/solutions", name: "solutions", component: SolutionsView },
   8:   { path: "/errors", name: "errors", component: ErrorNotebookView },
   9:   { path: "/help", name: "help", component: HelpView },
  10:   { path: "/settings", name: "settings", component: SettingsView },
  11: ];
  12: 
  13: const router = VueRouter.createRouter({
  14:   history: VueRouter.createWebHashHistory(),
  15:   routes,
  16: });
  17: 
```

### File: `static/js/store.js` (141 lines)
```js
   1: /* Reactive Global Store for ExamForge (Vue 3) */
   2: 
   3: const store = Vue.reactive({
   4:   user: null,
   5:   authChecked: false,
   6:   installPrompt: null,
   7:   theme: localStorage.getItem("ef_theme") || "system",
   8:   accent: localStorage.getItem("ef_accent") || "indigo",
   9:   settings: {
  10:     marks_correct: "4",
  11:     marks_negative: "0",
  12:     timer_sound: "true",
  13:     shuffle_questions: "false",
  14:     shuffle_options: "false",
  15:     daily_goal_questions: "30",
  16:   },
  17:   streakDays: 0,
  18:   toasts: [],
  19:   pomodoro: {
  20:     totalSeconds: 25 * 60,
  21:     secondsLeft: 25 * 60,
  22:     running: false,
  23:     _interval: null,
  24:   },
  25: 
  26:   get effectiveTheme() {
  27:     if (this.theme === "system") {
  28:       return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
  29:         ? "dark"
  30:         : "light";
  31:     }
  32:     return this.theme;
  33:   },
  34: 
  35:   get pomodoroFormatted() {
  36:     const m = String(Math.floor(this.pomodoro.secondsLeft / 60)).padStart(2, "0");
  37:     const s = String(this.pomodoro.secondsLeft % 60).padStart(2, "0");
  38:     return `${m}:${s}`;
  39:   },
  40: 
  41:   applyTheme() {
  42:     document.documentElement.setAttribute("data-bs-theme", this.effectiveTheme);
  43:     document.documentElement.setAttribute("data-accent", this.accent);
  44:   },
  45: 
  46:   setTheme(mode) {
  47:     this.theme = mode;
  48:     localStorage.setItem("ef_theme", mode);
  49:     this.applyTheme();
  50:   },
  51: 
  52:   toggleTheme() {
  53:     const next = this.effectiveTheme === "dark" ? "light" : "dark";
  54:     this.setTheme(next);
  55:     api.put("/api/settings", { theme: next }).catch(() => {});
  56:   },
  57: 
  58:   setAccent(pal) {
  59:     this.accent = pal;
  60:     localStorage.setItem("ef_accent", pal);
  61:     this.applyTheme();
  62:     api.put("/api/settings", { accent: pal }).catch(() => {});
  63:   },
  64: 
  65:   toast(message, type = "info", undoFn = null) {
  66:     const id = Date.now() + Math.random();
  67:     const icons = {
  68:       success: "bi-check-circle-fill text-success",
  69:       error: "bi-exclamation-triangle-fill text-danger",
  70:       info: "bi-info-circle-fill text-primary",
  71:     };
  72:     this.toasts.push({ id, message, type, icon: icons[type] || icons.info, undoFn });
  73:     setTimeout(() => this.dismissToast(id), undoFn ? 7000 : 4000);
  74:   },
  75: 
  76:   dismissToast(id) {
  77:     const idx = this.toasts.findIndex((t) => t.id === id);
  78:     if (idx !== -1) this.toasts.splice(idx, 1);
  79:   },
  80: 
  81:   togglePomodoro() {
  82:     if (this.pomodoro.running) {
  83:       clearInterval(this.pomodoro._interval);
  84:       this.pomodoro.running = false;
  85:       return;
  86:     }
  87:     this.pomodoro.running = true;
  88:     this.pomodoro._interval = setInterval(() => {
  89:       if (this.pomodoro.secondsLeft > 0) {
  90:         this.pomodoro.secondsLeft -= 1;
  91:       } else {
  92:         clearInterval(this.pomodoro._interval);
  93:         this.pomodoro.running = false;
  94:         this.toast("Pomodoro complete! Take a 5-minute break.", "success");
  95:       }
  96:     }, 1000);
  97:   },
  98: 
  99:   resetPomodoro() {
 100:     clearInterval(this.pomodoro._interval);
 101:     this.pomodoro.running = false;
 102:     this.pomodoro.secondsLeft = this.pomodoro.totalSeconds;
 103:   },
 104: 
 105:   async checkAuth() {
 106:     try {
 107:       const res = await api.get("/api/auth/me");
 108:       this.user = res.authenticated ? res.user : null;
 109:     } catch (_) {
 110:       this.user = null;
 111:     } finally {
 112:       this.authChecked = true;
 113:     }
 114:   },
 115: 
 116:   async logout() {
 117:     try {
 118:       await api.post("/api/auth/logout", {});
 119:     } catch (_) {}
 120:     this.user = null;
 121:   },
 122: 
 123:   async loadSettings() {
 124:     try {
 125:       const res = await api.get("/api/settings");
 126:       if (res.settings) {
 127:         Object.assign(this.settings, res.settings);
 128:         if (!localStorage.getItem("ef_theme") && res.settings.theme) {
 129:           this.theme = res.settings.theme;
 130:         }
 131:         if (!localStorage.getItem("ef_accent") && res.settings.accent) {
 132:           this.accent = res.settings.accent;
 133:         }
 134:         this.applyTheme();
 135:       }
 136:     } catch (_) {}
 137:   },
 138: });
 139: 
 140: store.applyTheme();
 141: 
```

### File: `static/components/DashboardView.js` (404 lines)
```js
   1: /* Section 1: Dashboard & Analysis */
   2: 
   3: const DashboardView = {
   4:   template: `
   5:     <div>
   6:       <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
   7:         <div>
   8:           <h2 class="mb-1">Dashboard &amp; Performance</h2>
   9:           <p class="text-muted mb-0">Track your mock-test scores, pacing, and daily study streak.</p>
  10:         </div>
  11:         <div class="btn-group" role="group" aria-label="Filter by exam duration">
  12:           <button
  13:             v-for="opt in [{k:'all', l:'All'}, {k:'1h', l:'1 Hour'}, {k:'2h', l:'2 Hour'}, {k:'3h', l:'3 Hour'}]"
  14:             :key="opt.k"
  15:             class="btn btn-sm"
  16:             :class="filterType === opt.k ? 'btn-ef-primary' : 'btn-outline-secondary'"
  17:             @click="setFilter(opt.k)"
  18:           >{{ opt.l }}</button>
  19:         </div>
  20:       </div>
  21: 
  22:       <!-- Resume In-Progress Test Banner -->
  23:       <div v-if="summary && summary.resume_attempt" class="ef-card mb-4 border-warning d-flex flex-wrap justify-content-between align-items-center gap-3">
  24:         <div>
  25:           <span class="badge bg-warning text-dark me-2">In Progress</span>
  26:           <strong>{{ summary.resume_attempt.exam_title }}</strong>
  27:           <span class="text-muted small ms-2">({{ formatTime(summary.resume_attempt.remaining_sec) }} remaining)</span>
  28:         </div>
  29:         <button class="btn btn-ef-primary btn-sm" @click="$router.push('/exam/' + summary.resume_attempt.id)">
  30:           <i class="bi bi-play-fill me-1"></i>Resume Test
  31:         </button>
  32:       </div>
  33: 
  34:       <!-- Loading Skeleton -->
  35:       <div v-if="loading" class="row g-3 mb-4">
  36:         <div class="col-6 col-md-4 col-xl-2" v-for="i in 5" :key="i">
  37:           <div class="ef-card"><div class="ef-skeleton" style="height: 64px;"></div></div>
  38:         </div>
  39:       </div>
  40: 
  41:       <template v-else-if="summary">
  42:         <!-- Hero Stats -->
  43:         <div class="row g-3 mb-4">
  44:           <div class="col-6 col-md-4 col-xl">
  45:             <div class="ef-card h-100">
  46:               <div class="text-muted small mb-1"><i class="bi bi-journal-check me-1"></i>Tests Taken</div>
  47:               <div class="fs-3 fw-bold ef-heading">{{ summary.hero.tests_taken }}</div>
  48:             </div>
  49:           </div>
  50:           <div class="col-6 col-md-4 col-xl">
  51:             <div class="ef-card h-100">
  52:               <div class="text-muted small mb-1"><i class="bi bi-graph-up-arrow me-1"></i>Avg Score</div>
  53:               <div class="fs-3 fw-bold ef-heading">{{ summary.hero.avg_score_pct }}%</div>
  54:             </div>
  55:           </div>
  56:           <div class="col-6 col-md-4 col-xl">
  57:             <div class="ef-card h-100">
  58:               <div class="text-muted small mb-1"><i class="bi bi-bullseye me-1"></i>Accuracy</div>
  59:               <div class="fs-3 fw-bold ef-heading">{{ summary.hero.accuracy_pct }}%</div>
  60:             </div>
  61:           </div>
  62:           <div class="col-6 col-md-6 col-xl">
  63:             <div class="ef-card h-100">
  64:               <div class="text-muted small mb-1"><i class="bi bi-clock-history me-1"></i>Study Time</div>
  65:               <div class="fs-3 fw-bold ef-heading">{{ formatDuration(summary.hero.total_study_time_sec) }}</div>
  66:             </div>
  67:           </div>
  68:           <div class="col-12 col-md-6 col-xl">
  69:             <div class="ef-card h-100">
  70:               <div class="d-flex justify-content-between align-items-center mb-1">
  71:                 <span class="text-muted small"><i class="bi bi-fire text-warning me-1"></i>Streak &amp; Goal</span>
  72:                 <span class="badge ef-badge-accent">{{ summary.hero.streak_days }}d streak</span>
  73:               </div>
  74:               <div class="small fw-semibold mb-1">{{ summary.hero.today_questions }} / {{ summary.hero.daily_goal_questions }} Qs today</div>
  75:               <div class="progress" style="height: 6px;">
  76:                 <div class="progress-bar" :style="{ width: goalPct + '%', background: 'var(--ef-accent)' }"></div>
  77:               </div>
  78:             </div>
  79:           </div>
  80:         </div>
  81: 
  82:         <!-- Insight Cards -->
  83:         <div class="row g-3 mb-4">
  84:           <div class="col-md-6" v-for="(ins, idx) in summary.insights" :key="idx">
  85:             <div class="ef-card h-100 d-flex align-items-start gap-3">
  86:               <span class="badge rounded-pill p-2" :class="'bg-' + ins.type">
  87:                 <i class="bi" :class="ins.type === 'warning' ? 'bi-exclamation-triangle' : ins.type === 'success' ? 'bi-trophy' : 'bi-lightbulb'"></i>
  88:               </span>
  89:               <div>
  90:                 <div class="fw-semibold mb-1">{{ ins.title }}</div>
  91:                 <div class="small text-muted">{{ ins.text }}</div>
  92:               </div>
  93:             </div>
  94:           </div>
  95:         </div>
  96: 
  97:         <!-- Charts Row -->
  98:         <div class="row g-3 mb-4" v-if="summary.hero.tests_taken > 0">
  99:           <div class="col-lg-6">
 100:             <div class="ef-card h-100">
 101:               <h6 class="mb-3">Score Trend (%)</h6>
 102:               <div style="height: 240px;"><canvas ref="trendCanvas"></canvas></div>
 103:             </div>
 104:           </div>
 105:           <div class="col-lg-6">
 106:             <div class="ef-card h-100">
 107:               <h6 class="mb-3">Accuracy by Subject (%)</h6>
 108:               <div style="height: 240px;"><canvas ref="subjectCanvas"></canvas></div>
 109:             </div>
 110:           </div>
 111:           <div class="col-lg-6">
 112:             <div class="ef-card h-100">
 113:               <h6 class="mb-3">Time per Question vs Ideal (sec)</h6>
 114:               <div style="height: 220px;"><canvas ref="timeCanvas"></canvas></div>
 115:             </div>
 116:           </div>
 117:           <div class="col-lg-6">
 118:             <div class="ef-card h-100">
 119:               <h6 class="mb-3">Response Breakdown</h6>
 120:               <div style="height: 220px;"><canvas ref="donutCanvas"></canvas></div>
 121:             </div>
 122:           </div>
 123:         </div>
 124: 
 125:         <!-- Empty State if no tests taken -->
 126:         <div v-else class="ef-card text-center py-5 mb-4">
 127:           <i class="bi bi-bar-chart-line fs-1 text-muted d-block mb-2"></i>
 128:           <h5>No Completed Tests Yet</h5>
 129:           <p class="text-muted mb-3">Take your first mock test to see score trends, subject accuracy, and pacing insights.</p>
 130:           <router-link to="/take-test" class="btn btn-ef-primary">Go to Take Test</router-link>
 131:         </div>
 132: 
 133:         <!-- Study Activity Heatmap + Recent Attempts -->
 134:         <div class="row g-3">
 135:           <div class="col-lg-5">
 136:             <div class="ef-card h-100">
 137:               <h6 class="mb-2">90-Day Study Activity</h6>
 138:               <p class="text-muted small mb-3">Each square represents one day of practice.</p>
 139:               <div class="ef-heatmap">
 140:                 <div
 141:                   v-for="cell in summary.heatmap"
 142:                   :key="cell.date"
 143:                   class="ef-heat-cell"
 144:                   :class="cell.count >= 20 ? 'lvl-3' : cell.count >= 10 ? 'lvl-2' : cell.count > 0 ? 'lvl-1' : ''"
 145:                   :title="cell.date + ': ' + cell.count + ' questions'"
 146:                 ></div>
 147:               </div>
 148:             </div>
 149:           </div>
 150:           <div class="col-lg-7">
 151:             <div class="ef-card h-100">
 152:               <h6 class="mb-3">Recent Attempts</h6>
 153:               <div v-if="summary.recent_attempts.length === 0" class="text-muted small">No attempts recorded yet.</div>
 154:               <div v-else class="table-responsive">
 155:                 <table class="table table-sm align-middle mb-0">
 156:                   <thead>
 157:                     <tr>
 158:                       <th>Test</th>
 159:                       <th>Type</th>
 160:                       <th>Score</th>
 161:                       <th>Correct / Wrong</th>
 162:                       <th></th>
 163:                     </tr>
 164:                   </thead>
 165:                   <tbody>
 166:                     <tr v-for="att in summary.recent_attempts" :key="att.id">
 167:                       <td class="fw-medium">{{ att.exam_title }}</td>
 168:                       <td><span class="badge ef-badge-accent">{{ att.exam_type }}</span></td>
 169:                       <td class="ef-mono">{{ att.score }} / {{ att.max_score }}</td>
 170:                       <td class="small">
 171:                         <span class="text-success">{{ att.correct_count }}✓</span> ·
 172:                         <span class="text-danger">{{ att.wrong_count }}✗</span>
 173:                       </td>
 174:                       <td class="text-end">
 175:                         <button class="btn btn-sm btn-outline-primary" @click="openDeepAnalysis(att.id)">
 176:                           Deep Analysis
 177:                         </button>
 178:                       </td>
 179:                     </tr>
 180:                   </tbody>
 181:                 </table>
 182:               </div>
 183:             </div>
 184:           </div>
 185:         </div>
 186:       </template>
 187: 
 188:       <!-- Per-Test Deep Analysis Modal -->
 189:       <div class="ef-modal-backdrop" v-if="deepAnalysis" @click.self="deepAnalysis = null">
 190:         <div class="ef-modal-card shadow-lg" style="max-width: 780px;">
 191:           <div class="d-flex justify-content-between align-items-center mb-3">
 192:             <div>
 193:               <h5 class="mb-0">{{ deepAnalysis.attempt.exam_title }} — Deep Analysis</h5>
 194:               <small class="text-muted">Ideal pace: {{ deepAnalysis.ideal_sec_per_q }}s / question</small>
 195:             </div>
 196:             <button class="btn-close" @click="deepAnalysis = null"></button>
 197:           </div>
 198:           <div class="row g-2 mb-3">
 199:             <div class="col-4">
 200:               <div class="ef-mini-goal-card text-center">
 201:                 <div class="small text-muted">vs History</div>
 202:                 <div class="fw-bold" :class="deepAnalysis.delta_vs_history >= 0 ? 'text-success' : 'text-danger'">
 203:                   {{ deepAnalysis.delta_vs_history >= 0 ? '+' : '' }}{{ deepAnalysis.delta_vs_history }}%
 204:                 </div>
 205:               </div>
 206:             </div>
 207:             <div class="col-4">
 208:               <div class="ef-mini-goal-card text-center">
 209:                 <div class="small text-muted">Silly Mistakes</div>
 210:                 <div class="fw-bold text-warning">{{ deepAnalysis.silly_mistakes }}</div>
 211:               </div>
 212:             </div>
 213:             <div class="col-4">
 214:               <div class="ef-mini-goal-card text-center">
 215:                 <div class="small text-muted">Concept Gaps</div>
 216:                 <div class="fw-bold text-danger">{{ deepAnalysis.concept_gaps }}</div>
 217:               </div>
 218:             </div>
 219:           </div>
 220:           <div class="table-responsive" style="max-height: 360px;">
 221:             <table class="table table-sm align-middle">
 222:               <thead>
 223:                 <tr><th>Q#</th><th>Subject / Topic</th><th>Time</th><th>Difficulty</th><th>Result</th></tr>
 224:               </thead>
 225:               <tbody>
 226:                 <tr v-for="q in deepAnalysis.questions" :key="q.question_id">
 227:                   <td>Q{{ q.number }}</td>
 228:                   <td class="small">{{ q.subject }} · <span class="text-muted">{{ q.topic }}</span></td>
 229:                   <td class="ef-mono small">{{ q.time_spent_sec }}s</td>
 230:                   <td><span class="badge bg-secondary">{{ q.difficulty }}</span></td>
 231:                   <td>
 232:                     <span v-if="q.is_correct === true" class="badge bg-success">Correct</span>
 233:                     <span v-else-if="q.is_correct === false" class="badge bg-danger">{{ q.mistake_type || 'Wrong' }}</span>
 234:                     <span v-else class="badge bg-secondary">Skipped</span>
 235:                   </td>
 236:                 </tr>
 237:               </tbody>
 238:             </table>
 239:           </div>
 240:         </div>
 241:       </div>
 242:     </div>
 243:   `,
 244: 
 245:   setup() {
 246:     const { ref, computed, onMounted, nextTick } = Vue;
 247:     const filterType = ref("all");
 248:     const loading = ref(true);
 249:     const summary = ref(null);
 250:     const deepAnalysis = ref(null);
 251: 
 252:     const trendCanvas = ref(null);
 253:     const subjectCanvas = ref(null);
 254:     const timeCanvas = ref(null);
 255:     const donutCanvas = ref(null);
 256:     let chartInstances = [];
 257: 
 258:     const goalPct = computed(() => {
 259:       if (!summary.value) return 0;
 260:       const g = summary.value.hero.daily_goal_questions || 30;
 261:       return Math.min(100, Math.round((summary.value.hero.today_questions / g) * 100));
 262:     });
 263: 
 264:     function destroyCharts() {
 265:       chartInstances.forEach((c) => c.destroy());
 266:       chartInstances = [];
 267:     }
 268: 
 269:     function renderCharts() {
 270:       destroyCharts();
 271:       if (!summary.value || summary.value.hero.tests_taken === 0) return;
 272: 
 273:       const charts = summary.value.charts;
 274:       if (trendCanvas.value) {
 275:         chartInstances.push(
 276:           new Chart(trendCanvas.value, {
 277:             type: "line",
 278:             data: {
 279:               labels: charts.score_trend.map((d) => d.label),
 280:               datasets: [{
 281:                 label: "Score %",
 282:                 data: charts.score_trend.map((d) => d.score_pct),
 283:                 borderColor: "#4f46e5",
 284:                 backgroundColor: "rgba(79, 70, 229, 0.15)",
 285:                 fill: true,
 286:                 tension: 0.3,
 287:               }],
 288:             },
 289:             options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100 } } },
 290:           })
 291:         );
 292:       }
 293:       if (subjectCanvas.value) {
 294:         chartInstances.push(
 295:           new Chart(subjectCanvas.value, {
 296:             type: "bar",
 297:             data: {
 298:               labels: charts.subject_accuracy.map((s) => s.subject),
 299:               datasets: [{
 300:                 label: "Accuracy %",
 301:                 data: charts.subject_accuracy.map((s) => s.accuracy_pct),
 302:                 backgroundColor: ["#4f46e5", "#10b981", "#f59e0b", "#8b5cf6", "#06b6d4"],
 303:                 borderRadius: 6,
 304:               }],
 305:             },
 306:             options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100 } } },
 307:           })
 308:         );
 309:       }
 310:       if (timeCanvas.value) {
 311:         const tc = charts.time_comparison;
 312:         chartInstances.push(
 313:           new Chart(timeCanvas.value, {
 314:             type: "bar",
 315:             data: {
 316:               labels: ["Your Avg", "Ideal Pace", "Correct Qs", "Wrong Qs"],
 317:               datasets: [{
 318:                 label: "Seconds",
 319:                 data: [tc.avg_time_per_q, tc.ideal_time_per_q, tc.avg_correct_time, tc.avg_wrong_time],
 320:                 backgroundColor: ["#6366f1", "#94a3b8", "#10b981", "#ef4444"],
 321:                 borderRadius: 6,
 322:               }],
 323:             },
 324:             options: { responsive: true, maintainAspectRatio: false },
 325:           })
 326:         );
 327:       }
 328:       if (donutCanvas.value) {
 329:         const b = charts.breakdown;
 330:         chartInstances.push(
 331:           new Chart(donutCanvas.value, {
 332:             type: "doughnut",
 333:             data: {
 334:               labels: ["Correct", "Wrong", "Skipped"],
 335:               datasets: [{
 336:                 data: [b.correct, b.wrong, b.skipped],
 337:                 backgroundColor: ["#10b981", "#ef4444", "#94a3b8"],
 338:               }],
 339:             },
 340:             options: { responsive: true, maintainAspectRatio: false },
 341:           })
 342:         );
 343:       }
 344:     }
 345: 
 346:     async function load() {
 347:       loading.value = true;
 348:       try {
 349:         summary.value = await api.get(`/api/analytics/summary?type=${filterType.value}`);
 350:         store.streakDays = summary.value.hero.streak_days || 0;
 351:         loading.value = false;
 352:         await nextTick();
 353:         renderCharts();
 354:       } catch (err) {
 355:         store.toast(err.message, "error");
 356:         loading.value = false;
 357:       }
 358:     }
 359: 
 360:     function setFilter(k) {
 361:       filterType.value = k;
 362:       load();
 363:     }
 364: 
 365:     async function openDeepAnalysis(attemptId) {
 366:       try {
 367:         deepAnalysis.value = await api.get(`/api/analytics/attempt/${attemptId}`);
 368:       } catch (err) {
 369:         store.toast(err.message, "error");
 370:       }
 371:     }
 372: 
 373:     function formatDuration(sec) {
 374:       const hrs = Math.floor(sec / 3600);
 375:       const mins = Math.floor((sec % 3600) / 60);
 376:       return hrs > 0 ? `${hrs}h ${mins}m` : `${mins}m`;
 377:     }
 378: 
 379:     function formatTime(sec) {
 380:       const m = Math.floor(sec / 60);
 381:       const s = sec % 60;
 382:       return `${m}m ${s}s`;
 383:     }
 384: 
 385:     onMounted(load);
 386: 
 387:     return {
 388:       filterType,
 389:       loading,
 390:       summary,
 391:       deepAnalysis,
 392:       goalPct,
 393:       trendCanvas,
 394:       subjectCanvas,
 395:       timeCanvas,
 396:       donutCanvas,
 397:       setFilter,
 398:       openDeepAnalysis,
 399:       formatDuration,
 400:       formatTime,
 401:     };
 402:   },
 403: };
 404: 
```

### File: `static/components/ErrorNotebookView.js` (243 lines)
```js
   1: /* Section 4: Error Analysis (Mistake Notebook) */
   2: 
   3: const ErrorNotebookView = {
   4:   template: `
   5:     <div>
   6:       <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4 no-print">
   7:         <div>
   8:           <h2 class="mb-1">Error Analysis Notebook</h2>
   9:           <p class="text-muted mb-0">Wrong and skipped questions are captured automatically for spaced-repetition mastery.</p>
  10:         </div>
  11:         <div class="d-flex gap-2">
  12:           <button class="btn btn-outline-secondary btn-sm" @click="exportPrintPdf" :disabled="errors.length === 0">
  13:             <i class="bi bi-printer me-1"></i>Export Printable PDF
  14:           </button>
  15:           <button class="btn btn-ef-primary btn-sm" @click="startRetryQuiz" :disabled="unresolvedCount === 0">
  16:             <i class="bi bi-arrow-repeat me-1"></i>Retry Mode ({{ unresolvedCount }})
  17:           </button>
  18:         </div>
  19:       </div>
  20: 
  21:       <!-- Exam Type Tabs -->
  22:       <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3 no-print">
  23:         <div class="btn-group" role="group">
  24:           <button
  25:             v-for="t in [{k:'all', l:'All Errors'}, {k:'1h', l:'1 Hour Errors'}, {k:'2h', l:'2 Hour Errors'}, {k:'3h', l:'3 Hour Errors'}]"
  26:             :key="t.k"
  27:             class="btn btn-sm"
  28:             :class="activeType === t.k ? 'btn-ef-primary' : 'btn-outline-secondary'"
  29:             @click="activeType = t.k; loadErrors()"
  30:           >{{ t.l }}</button>
  31:         </div>
  32:         <div class="form-check form-switch">
  33:           <input class="form-check-input" type="checkbox" id="dueTodaySwitch" v-model="dueTodayOnly" @change="loadErrors" />
  34:           <label class="form-check-label small fw-semibold" for="dueTodaySwitch">Revise Today (Spaced Repetition)</label>
  35:         </div>
  36:       </div>
  37: 
  38:       <!-- Search & Filters -->
  39:       <div class="ef-card mb-4 no-print">
  40:         <div class="row g-2">
  41:           <div class="col-md-4">
  42:             <input type="search" class="form-control form-control-sm" placeholder="Search question or note..." v-model="searchText" @input="loadErrors" />
  43:           </div>
  44:           <div class="col-6 col-md-3">
  45:             <select class="form-select form-select-sm" v-model="filterSubject" @change="loadErrors">
  46:               <option value="">All Subjects</option>
  47:               <option v-for="s in availableSubjects" :key="s" :value="s">{{ s }}</option>
  48:             </select>
  49:           </div>
  50:           <div class="col-6 col-md-3">
  51:             <select class="form-select form-select-sm" v-model="filterTag" @change="loadErrors">
  52:               <option value="">All Reason Tags</option>
  53:               <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
  54:             </select>
  55:           </div>
  56:           <div class="col-12 col-md-2">
  57:             <select class="form-select form-select-sm" v-model="filterStatus" @change="loadErrors">
  58:               <option value="">All Status</option>
  59:               <option value="Unresolved">Unresolved</option>
  60:               <option value="Revised">Revised</option>
  61:               <option value="Mastered">Mastered</option>
  62:             </select>
  63:           </div>
  64:         </div>
  65:       </div>
  66: 
  67:       <!-- Empty State -->
  68:       <div v-if="!loading && errors.length === 0" class="ef-card text-center py-5">
  69:         <i class="bi bi-journal-check fs-1 text-success d-block mb-2"></i>
  70:         <h5>No Errors Found</h5>
  71:         <p class="text-muted mb-0">Great work! Either you haven't missed any questions in this filter, or you've cleared your queue.</p>
  72:       </div>
  73: 
  74:       <!-- Grouped Error Cards (Windowed / Virtualized) -->
  75:       <div v-else ref="errListRef" class="d-flex flex-column gap-3">
  76:         <div
  77:           v-for="err in visibleErrors"
  78:           :key="err.id"
  79:           class="ef-card"
  80:           :class="{ 'ef-error-mastered': err.status === 'Mastered' }"
  81:         >
  82:           <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2 pb-2 border-bottom">
  83:             <div class="d-flex flex-wrap align-items-center gap-2">
  84:               <span class="badge ef-badge-accent">{{ err.exam_type }}</span>
  85:               <span class="fw-semibold small">{{ err.exam_title }}</span>
  86:               <span class="badge bg-secondary-subtle text-body">{{ err.question?.subject }} · {{ err.question?.topic }}</span>
  87:             </div>
  88:             <div class="d-flex align-items-center gap-2 no-print">
  89:               <select class="form-select form-select-sm" style="width: auto;" v-model="err.reason_tag" @change="updateEntry(err)">
  90:                 <option value="">Reason Tag...</option>
  91:                 <option v-for="tag in reasonTags" :key="tag" :value="tag">{{ tag }}</option>
  92:               </select>
  93:               <select class="form-select form-select-sm" style="width: auto;" v-model="err.status" @change="updateEntry(err)">
  94:                 <option value="Unresolved">Unresolved</option>
  95:                 <option value="Revised">Revised</option>
  96:                 <option value="Mastered">Mastered</option>
  97:               </select>
  98:             </div>
  99:           </div>
 100: 
 101:           <div class="fw-medium mb-2" style="white-space: pre-line;">
 102:             <strong>Q{{ err.question?.number }}.</strong> {{ err.question?.text }}
 103:           </div>
 104: 
 105:           <div class="d-flex flex-wrap gap-3 small mb-2">
 106:             <span>
 107:               Your Answer:
 108:               <strong class="text-danger">{{ err.chosen_option || 'Skipped' }}</strong>
 109:             </span>
 110:             <span>
 111:               Correct Answer:
 112:               <strong class="text-success">{{ err.question?.correct_option || '—' }}</strong>
 113:             </span>
 114:             <span class="text-muted">Retries: {{ err.times_retried }}</span>
 115:           </div>
 116: 
 117:           <div v-if="err.question?.explanation" class="p-2 rounded bg-body-tertiary border small mb-2">
 118:             <strong>Explanation:</strong> {{ err.question.explanation }}
 119:           </div>
 120: 
 121:           <div class="input-group input-group-sm no-print">
 122:             <span class="input-group-text"><i class="bi bi-sticky"></i></span>
 123:             <input
 124:               type="text"
 125:               class="form-control"
 126:               placeholder="Write takeaway / mistake note..."
 127:               v-model="err.note"
 128:               @change="updateEntry(err)"
 129:             />
 130:           </div>
 131:           <div v-if="err.note" class="d-none d-print-block small mt-1">
 132:             <strong>Note:</strong> {{ err.note }}
 133:           </div>
 134:         </div>
 135:         <div v-if="visibleCount < errors.length" class="text-center py-2 no-print">
 136:           <button class="btn btn-outline-secondary btn-sm" @click="visibleCount += 25">
 137:             Show More ({{ errors.length - visibleCount }} remaining)
 138:           </button>
 139:         </div>
 140:       </div>
 141:     </div>
 142:   `,
 143: 
 144:   setup() {
 145:     const { ref, computed, onMounted, nextTick } = Vue;
 146:     const router = VueRouter.useRouter();
 147: 
 148:     const activeType = ref("all");
 149:     const dueTodayOnly = ref(false);
 150:     const searchText = ref("");
 151:     const filterSubject = ref("");
 152:     const filterTag = ref("");
 153:     const filterStatus = ref("");
 154:     const loading = ref(true);
 155:     const errors = ref([]);
 156:     const visibleCount = ref(25);
 157:     const errListRef = ref(null);
 158: 
 159:     const visibleErrors = computed(() => errors.value.slice(0, visibleCount.value));
 160: 
 161:     const reasonTags = ["Concept gap", "Silly mistake", "Calculation error", "Time pressure", "Guess"];
 162: 
 163:     const availableSubjects = computed(() => {
 164:       const set = new Set(errors.value.map((e) => e.question?.subject).filter(Boolean));
 165:       return Array.from(set).sort();
 166:     });
 167: 
 168:     const unresolvedCount = computed(() => errors.value.filter((e) => e.status !== "Mastered").length);
 169: 
 170:     async function loadErrors() {
 171:       loading.value = true;
 172:       try {
 173:         const params = new URLSearchParams({ type: activeType.value });
 174:         if (filterSubject.value) params.set("subject", filterSubject.value);
 175:         if (filterTag.value) params.set("tag", filterTag.value);
 176:         if (filterStatus.value) params.set("status", filterStatus.value);
 177:         if (searchText.value.trim()) params.set("q", searchText.value.trim());
 178:         if (dueTodayOnly.value) params.set("due_today", "1");
 179: 
 180:         const res = await api.get(`/api/errors?${params.toString()}`);
 181:         errors.value = res.errors || [];
 182:         loading.value = false;
 183:         await nextTick();
 184:         renderMathIn(errListRef.value);
 185:       } catch (err) {
 186:         store.toast(err.message, "error");
 187:         loading.value = false;
 188:       }
 189:     }
 190: 
 191:     async function updateEntry(err) {
 192:       try {
 193:         await api.patch(`/api/errors/${err.id}`, {
 194:           reason_tag: err.reason_tag,
 195:           status: err.status,
 196:           note: err.note,
 197:         });
 198:         store.toast("Error entry updated.", "success");
 199:       } catch (e) {
 200:         store.toast(e.message, "error");
 201:       }
 202:     }
 203: 
 204:     async function startRetryQuiz() {
 205:       const ids = errors.value.filter((e) => e.status !== "Mastered").map((e) => e.id);
 206:       if (ids.length === 0) return;
 207:       try {
 208:         const res = await api.post("/api/errors/retry", { error_ids: ids });
 209:         router.push(`/exam/${res.attempt_id}`);
 210:       } catch (err) {
 211:         store.toast(err.message, "error");
 212:       }
 213:     }
 214: 
 215:     function exportPrintPdf() {
 216:       window.print();
 217:     }
 218: 
 219:     onMounted(loadErrors);
 220: 
 221:     return {
 222:       activeType,
 223:       dueTodayOnly,
 224:       searchText,
 225:       filterSubject,
 226:       filterTag,
 227:       filterStatus,
 228:       loading,
 229:       errors,
 230:       visibleCount,
 231:       visibleErrors,
 232:       errListRef,
 233:       reasonTags,
 234:       availableSubjects,
 235:       unresolvedCount,
 236:       loadErrors,
 237:       updateEntry,
 238:       startRetryQuiz,
 239:       exportPrintPdf,
 240:     };
 241:   },
 242: };
 243: 
```

### File: `static/components/ExamRunnerView.js` (490 lines)
```js
   1: /* Section 2b: Exam Runner (Server-Authoritative Timer + Dual Offline Autosave) */
   2: 
   3: const ExamRunnerView = {
   4:   template: `
   5:     <div v-if="loading" class="p-5 text-center">
   6:       <div class="spinner-border text-primary" role="status"></div>
   7:       <div class="mt-2 text-muted">Loading exam...</div>
   8:     </div>
   9: 
  10:     <div v-else-if="attempt && exam">
  11:       <!-- Sticky Exam Topbar -->
  12:       <div class="ef-exam-topbar d-flex flex-wrap justify-content-between align-items-center gap-2">
  13:         <div class="d-flex align-items-center gap-3">
  14:           <button class="btn btn-sm ef-icon-btn" @click="$router.push('/take-test')" title="Exit (progress is autosaved)">
  15:             <i class="bi bi-arrow-left"></i>
  16:           </button>
  17:           <div>
  18:             <div class="fw-bold">{{ exam.title }}</div>
  19:             <div class="small text-secondary">
  20:               Q {{ currentIdx + 1 }} of {{ questions.length }}
  21:               <span v-if="tabSwitches > 0" class="ms-2 text-warning">
  22:                 <i class="bi bi-exclamation-triangle me-1"></i>Tab switches: {{ tabSwitches }}
  23:               </span>
  24:             </div>
  25:           </div>
  26:         </div>
  27: 
  28:         <div class="d-flex align-items-center gap-3">
  29:           <span class="badge" :class="syncStatus === 'Saved' ? 'bg-success-subtle text-success' : 'bg-warning text-dark'">
  30:             <i class="bi" :class="syncStatus === 'Saved' ? 'bi-cloud-check' : 'bi-wifi-off'"></i>
  31:             {{ syncStatus }}
  32:           </span>
  33:           <div class="ef-timer-pill" :class="timerStateClass" aria-live="polite">
  34:             <i class="bi bi-clock me-2"></i>{{ formattedTimer }}
  35:           </div>
  36:           <button class="btn btn-sm ef-icon-btn d-none d-md-inline-flex" @click="toggleFullscreen" title="Toggle Fullscreen">
  37:             <i class="bi" :class="isFullscreen ? 'bi-fullscreen-exit' : 'bi-fullscreen'"></i>
  38:           </button>
  39:         </div>
  40:       </div>
  41: 
  42:       <!-- Main Exam Body -->
  43:       <div class="container-fluid py-4 px-3 px-lg-4">
  44:         <div class="row g-4">
  45:           <div class="col-lg-8">
  46:             <div class="ef-card" v-if="currentQ" ref="questionCardRef">
  47:               <div class="d-flex justify-content-between align-items-center mb-3 pb-2 border-bottom">
  48:                 <div class="d-flex align-items-center gap-2">
  49:                   <span class="badge ef-badge-accent fs-6">Question {{ currentQ.number }}</span>
  50:                   <span class="badge bg-secondary-subtle text-body">{{ currentQ.subject }} · {{ currentQ.topic }}</span>
  51:                 </div>
  52:                 <div class="small text-muted">
  53:                   +{{ exam.marks_correct }} / -{{ exam.marks_negative }}
  54:                 </div>
  55:               </div>
  56: 
  57:               <div class="fs-5 mb-4 lh-base" style="white-space: pre-line;" dir="auto">{{ currentQ.text }}</div>
  58: 
  59:               <div v-if="currentQ.image_path" class="mb-4 text-center">
  60:                 <img :src="'/uploads/' + currentQ.image_path" class="img-fluid rounded border" style="max-height: 320px;" alt="Question diagram" />
  61:               </div>
  62: 
  63:               <!-- Numerical / Fill Blank Input -->
  64:               <div v-if="currentQ.question_type === 'numerical' || currentQ.question_type === 'fill_blank'" class="mb-4">
  65:                 <label class="form-label fw-semibold">Enter your answer:</label>
  66:                 <input
  67:                   type="text"
  68:                   class="form-control form-control-lg ef-mono"
  69:                   style="max-width: 260px;"
  70:                   :value="currentResp.chosen_option || ''"
  71:                   @input="setNumerical($event.target.value)"
  72:                   placeholder="Type answer..."
  73:                 />
  74:               </div>
  75: 
  76:               <!-- Clickable Option Cards (Single / Multiple / Snapshot) -->
  77:               <div v-else class="d-flex flex-column gap-3 mb-4">
  78:                 <button
  79:                   v-for="opt in ['A', 'B', 'C', 'D']"
  80:                   :key="opt"
  81:                   class="ef-option-card"
  82:                   :class="{ selected: isOptionSelected(opt) }"
  83:                   @click="selectOption(opt)"
  84:                 >
  85:                   <span class="ef-option-badge">{{ opt }}</span>
  86:                   <span class="pt-1" dir="auto">{{ currentQ.options[opt] || 'Option ' + opt }}</span>
  87:                 </button>
  88:               </div>
  89: 
  90:               <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 pt-3 border-top">
  91:                 <div class="d-flex gap-2">
  92:                   <button class="btn btn-outline-secondary btn-sm" @click="prevQuestion" :disabled="currentIdx === 0">
  93:                     <i class="bi bi-chevron-left me-1"></i>Previous (P)
  94:                   </button>
  95:                   <button
  96:                     class="btn btn-sm"
  97:                     :class="currentResp.marked ? 'btn-warning' : 'btn-outline-warning'"
  98:                     @click="toggleMark"
  99:                   >
 100:                     <i class="bi bi-bookmark-fill me-1"></i>{{ currentResp.marked ? 'Marked' : 'Mark for Review (M)' }}
 101:                   </button>
 102:                   <button class="btn btn-outline-danger btn-sm" @click="clearOption" :disabled="!currentResp.chosen_option">
 103:                     Clear (C)
 104:                   </button>
 105:                 </div>
 106:                 <button class="btn btn-ef-primary btn-sm" @click="nextQuestion" :disabled="currentIdx === questions.length - 1">
 107:                   Save &amp; Next (N)<i class="bi bi-chevron-right ms-1"></i>
 108:                 </button>
 109:               </div>
 110:             </div>
 111:           </div>
 112: 
 113:           <div class="col-lg-4">
 114:             <div class="ef-card sticky-top" style="top: 84px;">
 115:               <h6 class="mb-3">Question Palette</h6>
 116:               <div class="ef-palette-grid mb-3">
 117:                 <button
 118:                   v-for="(q, idx) in questions"
 119:                   :key="q.id"
 120:                   class="ef-q-btn"
 121:                   :class="[responses[q.id]?.status || 'not_visited', { current: idx === currentIdx }]"
 122:                   @click="goTo(idx)"
 123:                 >
 124:                   {{ idx + 1 }}
 125:                 </button>
 126:               </div>
 127:               <div class="row g-2 small text-muted">
 128:                 <div class="col-6"><span class="badge bg-success me-1">&nbsp;</span>Answered ({{ counts.answered }})</div>
 129:                 <div class="col-6"><span class="badge bg-danger me-1">&nbsp;</span>Not Answered ({{ counts.not_answered }})</div>
 130:                 <div class="col-6"><span class="badge bg-warning me-1">&nbsp;</span>Marked ({{ counts.marked }})</div>
 131:                 <div class="col-6"><span class="badge bg-secondary me-1">&nbsp;</span>Not Visited ({{ counts.not_visited }})</div>
 132:               </div>
 133:               <div class="mt-3 pt-2 border-top small text-muted d-flex justify-content-between">
 134:                 <span>Auto-submits when timer ends</span>
 135:                 <span>{{ lastSavedLabel }}</span>
 136:               </div>
 137:             </div>
 138:           </div>
 139:         </div>
 140:       </div>
 141:     </div>
 142:   `,
 143: 
 144:   setup() {
 145:     const { ref, reactive, computed, onMounted, onUnmounted, nextTick } = Vue;
 146:     const route = VueRouter.useRoute();
 147:     const router = VueRouter.useRouter();
 148: 
 149:     const loading = ref(true);
 150:     const attempt = ref(null);
 151:     const exam = ref(null);
 152:     const questions = ref([]);
 153:     const responses = reactive({});
 154:     const currentIdx = ref(0);
 155:     const remainingSec = ref(3600);
 156:     const totalDurationSec = ref(3600);
 157:     const elapsedSec = ref(0);
 158:     const tabSwitches = ref(0);
 159:     const submitModalOpen = ref(false);
 160:     const submitting = ref(false);
 161:     const isFullscreen = ref(false);
 162:     const syncStatus = ref("Saved");
 163:     const lastSavedLabel = ref("Synced");
 164:     const questionCardRef = ref(null);
 165: 
 166:     let serverDeadlineMs = 0;
 167:     let tickTimer = null;
 168:     let autosaveTimer = null;
 169:     let resyncTimer = null;
 170: 
 171:     const currentQ = computed(() => questions.value[currentIdx.value] || null);
 172:     const currentResp = computed(() => (currentQ.value ? responses[currentQ.value.id] : {}));
 173:     const localMirrorKey = () => `ef_attempt_${route.params.attemptId}`;
 174: 
 175:     const formattedTimer = computed(() => {
 176:       const s = Math.max(0, remainingSec.value);
 177:       const hrs = Math.floor(s / 3600);
 178:       const mins = Math.floor((s % 3600) / 60);
 179:       const secs = s % 60;
 180:       const pad = (n) => String(n).padStart(2, "0");
 181:       return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`;
 182:     });
 183: 
 184:     const timerStateClass = computed(() => {
 185:       const ratio = totalDurationSec.value > 0 ? remainingSec.value / totalDurationSec.value : 1;
 186:       if (ratio <= 0.1) return "red";
 187:       if (ratio <= 0.25) return "amber";
 188:       return "";
 189:     });
 190: 
 191:     const counts = computed(() => {
 192:       const c = { answered: 0, not_answered: 0, marked: 0, answered_marked: 0, not_visited: 0 };
 193:       for (const q of questions.value) {
 194:         const st = responses[q.id]?.status || "not_visited";
 195:         c[st] = (c[st] || 0) + 1;
 196:       }
 197:       return c;
 198:     });
 199: 
 200:     function mirrorLocal() {
 201:       try {
 202:         localStorage.setItem(localMirrorKey(), JSON.stringify({
 203:           savedAt: Date.now(),
 204:           responses: Object.values(responses),
 205:         }));
 206:       } catch (_) {}
 207:     }
 208: 
 209:     function updateStatus(qid) {
 210:       const r = responses[qid];
 211:       if (!r) return;
 212:       r.updated_at = new Date().toISOString();
 213:       if (r.chosen_option && r.marked) r.status = "answered_marked";
 214:       else if (r.chosen_option) r.status = "answered";
 215:       else if (r.marked) r.status = "marked";
 216:       else r.status = "not_answered";
 217:       mirrorLocal();
 218:     }
 219: 
 220:     function markVisited(idx) {
 221:       const q = questions.value[idx];
 222:       if (!q) return;
 223:       const r = responses[q.id];
 224:       if (r && r.status === "not_visited") {
 225:         r.status = "not_answered";
 226:       }
 227:     }
 228: 
 229:     function goTo(idx) {
 230:       if (idx < 0 || idx >= questions.value.length) return;
 231:       currentIdx.value = idx;
 232:       markVisited(idx);
 233:       nextTick(() => renderMathIn(questionCardRef.value));
 234:     }
 235: 
 236:     function isOptionSelected(opt) {
 237:       const val = currentResp.value?.chosen_option || "";
 238:       if (currentQ.value?.question_type === "multiple_correct") {
 239:         return val.split(",").includes(opt);
 240:       }
 241:       return val === opt;
 242:     }
 243: 
 244:     function selectOption(opt) {
 245:       const q = currentQ.value;
 246:       if (!q) return;
 247:       if (q.question_type === "multiple_correct") {
 248:         const cur = new Set((responses[q.id].chosen_option || "").split(",").filter(Boolean));
 249:         if (cur.has(opt)) cur.delete(opt);
 250:         else cur.add(opt);
 251:         responses[q.id].chosen_option = Array.from(cur).sort().join(",") || null;
 252:       } else {
 253:         responses[q.id].chosen_option = opt;
 254:       }
 255:       updateStatus(q.id);
 256:     }
 257: 
 258:     function setNumerical(val) {
 259:       const q = currentQ.value;
 260:       if (!q) return;
 261:       responses[q.id].chosen_option = val.trim() || null;
 262:       updateStatus(q.id);
 263:     }
 264: 
 265:     function clearOption() {
 266:       const q = currentQ.value;
 267:       if (!q) return;
 268:       responses[q.id].chosen_option = null;
 269:       updateStatus(q.id);
 270:     }
 271: 
 272:     function toggleMark() {
 273:       const q = currentQ.value;
 274:       if (!q) return;
 275:       responses[q.id].marked = !responses[q.id].marked;
 276:       updateStatus(q.id);
 277:     }
 278: 
 279:     function nextQuestion() {
 280:       if (currentIdx.value < questions.value.length - 1) goTo(currentIdx.value + 1);
 281:     }
 282: 
 283:     function prevQuestion() {
 284:       if (currentIdx.value > 0) goTo(currentIdx.value - 1);
 285:     }
 286: 
 287:     function syncServerClock(att) {
 288:       if (att.ends_at && att.server_now) {
 289:         const serverNowMs = new Date(att.server_now + "Z").getTime();
 290:         const endsMs = new Date(att.ends_at + "Z").getTime();
 291:         const offset = serverNowMs - Date.now();
 292:         serverDeadlineMs = endsMs - offset;
 293:         remainingSec.value = Math.max(0, Math.floor((serverDeadlineMs - Date.now()) / 1000));
 294:       } else {
 295:         remainingSec.value = att.remaining_sec ?? totalDurationSec.value;
 296:         serverDeadlineMs = Date.now() + remainingSec.value * 1000;
 297:       }
 298:     }
 299: 
 300:     async function saveProgress() {
 301:       if (!attempt.value || attempt.value.status === "submitted") return;
 302:       mirrorLocal();
 303:       if (!navigator.onLine) {
 304:         syncStatus.value = "Offline, will sync";
 305:         return;
 306:       }
 307:       try {
 308:         const res = await api.post(`/api/attempts/${attempt.value.id}/autosave`, {
 309:           time_spent_sec: elapsedSec.value,
 310:           tab_switches: tabSwitches.value,
 311:           responses: Object.values(responses),
 312:         });
 313:         syncStatus.value = "Saved";
 314:         if (typeof res.remaining_sec === "number") {
 315:           remainingSec.value = res.remaining_sec;
 316:           serverDeadlineMs = Date.now() + res.remaining_sec * 1000;
 317:         }
 318:         lastSavedLabel.value = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
 319:       } catch (_) {
 320:         syncStatus.value = "Offline, will sync";
 321:       }
 322:     }
 323: 
 324:     async function submitTest() {
 325:       if (submitting.value) return;
 326:       submitting.value = true;
 327:       try {
 328:         const res = await api.post(`/api/attempts/${attempt.value.id}/submit`, {
 329:           time_spent_sec: elapsedSec.value,
 330:           tab_switches: tabSwitches.value,
 331:           responses: Object.values(responses),
 332:         });
 333:         localStorage.removeItem(localMirrorKey());
 334:         if (res.is_personal_best && typeof window.confetti === "function") {
 335:           window.confetti({ particleCount: 90, spread: 70, origin: { y: 0.6 } });
 336:           store.toast("New Personal Best! Great job!", "success");
 337:         } else {
 338:           store.toast("Test submitted! View your solutions and error analysis.", "success");
 339:         }
 340:         router.push(`/solutions?attempt=${attempt.value.id}`);
 341:       } catch (err) {
 342:         store.toast(err.message, "error");
 343:         submitting.value = false;
 344:       }
 345:     }
 346: 
 347:     function toggleFullscreen() {
 348:       if (!document.fullscreenElement) {
 349:         document.documentElement.requestFullscreen?.().catch(() => {});
 350:         isFullscreen.value = true;
 351:       } else {
 352:         document.exitFullscreen?.().catch(() => {});
 353:         isFullscreen.value = false;
 354:       }
 355:     }
 356: 
 357:     function onVisibilityChange() {
 358:       if (document.hidden && attempt.value?.status === "in_progress") {
 359:         tabSwitches.value += 1;
 360:         store.toast("Tab switch detected and recorded.", "error");
 361:       } else if (!document.hidden) {
 362:         saveProgress();
 363:       }
 364:     }
 365: 
 366:     function onKeyDown(e) {
 367:       if (["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
 368:       const k = e.key.toUpperCase();
 369:       if (["A", "B", "C", "D"].includes(k)) selectOption(k);
 370:       else if (k === "N") nextQuestion();
 371:       else if (k === "P") prevQuestion();
 372:       else if (k === "M") toggleMark();
 373:       else if (k === "C") clearOption();
 374:     }
 375: 
 376:     onMounted(async () => {
 377:       try {
 378:         const res = await api.get(`/api/attempts/${route.params.attemptId}`);
 379:         attempt.value = res.attempt;
 380:         exam.value = res.exam;
 381:         if (attempt.value.status === "submitted") {
 382:           store.toast("Test time ended — moved to Completed Tests.", "info");
 383:           router.replace(`/solutions?attempt=${attempt.value.id}`);
 384:           return;
 385:         }
 386:         questions.value = res.questions || [];
 387:         totalDurationSec.value = (exam.value.duration_min || 60) * 60;
 388:         elapsedSec.value = attempt.value.time_spent_sec || 0;
 389:         tabSwitches.value = attempt.value.tab_switches || 0;
 390:         syncServerClock(attempt.value);
 391: 
 392:         for (const q of questions.value) {
 393:           responses[q.id] = q.response || {
 394:             question_id: q.id,
 395:             chosen_option: null,
 396:             status: "not_visited",
 397:             marked: false,
 398:             time_spent_sec: 0,
 399:             updated_at: new Date(0).toISOString(),
 400:           };
 401:         }
 402: 
 403:         // Reconcile any newer offline answers from localStorage (latest-timestamp-wins)
 404:         try {
 405:           const rawLocal = localStorage.getItem(localMirrorKey());
 406:           if (rawLocal) {
 407:             const parsed = JSON.parse(rawLocal);
 408:             for (const lr of parsed.responses || []) {
 409:               const cur = responses[lr.question_id];
 410:               if (cur && lr.updated_at && (!cur.updated_at || lr.updated_at > cur.updated_at)) {
 411:                 Object.assign(cur, lr);
 412:               }
 413:             }
 414:           }
 415:         } catch (_) {}
 416: 
 417:         markVisited(0);
 418:         loading.value = false;
 419:         await nextTick();
 420:         renderMathIn(questionCardRef.value);
 421: 
 422:         // Server-authoritative countdown tick
 423:         tickTimer = setInterval(() => {
 424:           const secsLeft = Math.max(0, Math.floor((serverDeadlineMs - Date.now()) / 1000));
 425:           remainingSec.value = secsLeft;
 426:           elapsedSec.value += 1;
 427:           const cq = currentQ.value;
 428:           if (cq && responses[cq.id]) {
 429:             responses[cq.id].time_spent_sec = (responses[cq.id].time_spent_sec || 0) + 1;
 430:           }
 431:           if (secsLeft <= 0) {
 432:             clearInterval(tickTimer);
 433:             submitTest();
 434:           }
 435:         }, 1000);
 436: 
 437:         autosaveTimer = setInterval(saveProgress, 5000);
 438:         resyncTimer = setInterval(saveProgress, 30000);
 439:         window.addEventListener("online", saveProgress);
 440:         document.addEventListener("visibilitychange", onVisibilityChange);
 441:         window.addEventListener("keydown", onKeyDown);
 442:       } catch (err) {
 443:         store.toast(err.message, "error");
 444:         loading.value = false;
 445:       }
 446:     });
 447: 
 448:     onUnmounted(() => {
 449:       clearInterval(tickTimer);
 450:       clearInterval(autosaveTimer);
 451:       clearInterval(resyncTimer);
 452:       window.removeEventListener("online", saveProgress);
 453:       document.removeEventListener("visibilitychange", onVisibilityChange);
 454:       window.removeEventListener("keydown", onKeyDown);
 455:       saveProgress();
 456:     });
 457: 
 458:     return {
 459:       loading,
 460:       attempt,
 461:       exam,
 462:       questions,
 463:       responses,
 464:       currentIdx,
 465:       currentQ,
 466:       currentResp,
 467:       remainingSec,
 468:       formattedTimer,
 469:       timerStateClass,
 470:       tabSwitches,
 471:       counts,
 472:       submitModalOpen,
 473:       submitting,
 474:       isFullscreen,
 475:       syncStatus,
 476:       lastSavedLabel,
 477:       questionCardRef,
 478:       goTo,
 479:       isOptionSelected,
 480:       selectOption,
 481:       setNumerical,
 482:       clearOption,
 483:       toggleMark,
 484:       nextQuestion,
 485:       prevQuestion,
 486:       submitTest,
 487:       toggleFullscreen,
 488:     };
 489:   },
 490: };
```

### File: `static/components/HelpView.js` (63 lines)
```js
   1: /* Beginner-Friendly "How to Use" Help Page */
   2: 
   3: const HelpView = {
   4:   template: `
   5:     <div>
   6:       <div class="mb-4">
   7:         <h2 class="mb-1">How to Use ExamForge</h2>
   8:         <p class="text-muted mb-0">A simple 4-step guide to turning any question PDF into a timed mock test.</p>
   9:       </div>
  10: 
  11:       <div class="row g-3">
  12:         <div class="col-md-6">
  13:           <div class="ef-card h-100">
  14:             <div class="d-flex align-items-center gap-2 mb-2">
  15:               <span class="badge ef-badge-accent fs-6">1</span>
  16:               <h5 class="mb-0">Upload Your Question PDF</h5>
  17:             </div>
  18:             <p class="small text-muted mb-0">
  19:               Open <strong>Take Test</strong>, pick <strong>1 Hour</strong>, <strong>2 Hour</strong>, or <strong>3 Hour</strong>, and tap or drag your PDF file. ExamForge reads the questions automatically and shows them side-by-side with the original PDF page so you can fix anything before starting.
  20:             </p>
  21:           </div>
  22:         </div>
  23: 
  24:         <div class="col-md-6">
  25:           <div class="ef-card h-100">
  26:             <div class="d-flex align-items-center gap-2 mb-2">
  27:               <span class="badge ef-badge-accent fs-6">2</span>
  28:               <h5 class="mb-0">Take the Timed Test</h5>
  29:             </div>
  30:             <p class="small text-muted mb-0">
  31:               Tap an option card to answer, or mark tricky questions for later review. Your progress saves automatically every 5 seconds. The timer runs until time is up and then moves your test to <strong>Answers &amp; Solutions</strong>.
  32:             </p>
  33:           </div>
  34:         </div>
  35: 
  36:         <div class="col-md-6">
  37:           <div class="ef-card h-100">
  38:             <div class="d-flex align-items-center gap-2 mb-2">
  39:               <span class="badge ef-badge-accent fs-6">3</span>
  40:               <h5 class="mb-0">Check Answers &amp; Solutions</h5>
  41:             </div>
  42:             <p class="small text-muted mb-0">
  43:               Open <strong>Answers &amp; Solutions</strong> after your test finishes. Upload the Answer Key PDF (or tap the Manual Key Grid) and Solutions PDF to see your score, explanations, and add personal notes.
  44:             </p>
  45:           </div>
  46:         </div>
  47: 
  48:         <div class="col-md-6">
  49:           <div class="ef-card h-100">
  50:             <div class="d-flex align-items-center gap-2 mb-2">
  51:               <span class="badge ef-badge-accent fs-6">4</span>
  52:               <h5 class="mb-0">Master Your Mistakes</h5>
  53:             </div>
  54:             <p class="small text-muted mb-0">
  55:               Every wrong or skipped question goes automatically into <strong>Error Analysis</strong>. Tag why you missed it, use <strong>Retry Mode</strong> to practice only your mistakes, or export a clean printable PDF.
  56:             </p>
  57:           </div>
  58:         </div>
  59:       </div>
  60:     </div>
  61:   `,
  62: };
  63: 
```

### File: `static/components/SettingsView.js` (296 lines)
```js
   1: /* Settings, Storage Quota, Diagnostics, Backup & Admin Panel */
   2: 
   3: const SettingsView = {
   4:   template: `
   5:     <div>
   6:       <div class="mb-4">
   7:         <h2 class="mb-1">Settings &amp; Data</h2>
   8:         <p class="text-muted mb-0">Customize your study environment, view storage usage, and manage local backups.</p>
   9:       </div>
  10: 
  11:       <div class="row g-4">
  12:         <div class="col-lg-7">
  13:           <div class="ef-card">
  14:             <h5 class="mb-3">Preferences</h5>
  15:             <div class="row g-3">
  16:               <div class="col-md-6">
  17:                 <label class="form-label small fw-semibold">Theme</label>
  18:                 <select class="form-select" v-model="form.theme" @change="store.setTheme(form.theme)">
  19:                   <option value="system">System Preference</option>
  20:                   <option value="light">Light Mode</option>
  21:                   <option value="dark">Low-Glare Dark Mode</option>
  22:                 </select>
  23:               </div>
  24:               <div class="col-md-6">
  25:                 <label class="form-label small fw-semibold">Accent Palette</label>
  26:                 <select class="form-select" v-model="form.accent" @change="store.setAccent(form.accent)">
  27:                   <option value="indigo">Indigo</option>
  28:                   <option value="emerald">Emerald</option>
  29:                   <option value="purple">Purple</option>
  30:                   <option value="amber">Amber</option>
  31:                 </select>
  32:               </div>
  33:               <div class="col-md-4">
  34:                 <label class="form-label small fw-semibold">Default Marks (+)</label>
  35:                 <input type="number" step="0.5" class="form-control" v-model="form.marks_correct" />
  36:               </div>
  37:               <div class="col-md-4">
  38:                 <label class="form-label small fw-semibold">Default Negative (-)</label>
  39:                 <input type="number" step="0.25" class="form-control" v-model="form.marks_negative" />
  40:               </div>
  41:               <div class="col-md-4">
  42:                 <label class="form-label small fw-semibold">Daily Goal (Questions)</label>
  43:                 <input type="number" class="form-control" v-model="form.daily_goal_questions" />
  44:               </div>
  45:               <div class="col-12 d-flex flex-wrap gap-4 pt-2">
  46:                 <div class="form-check form-switch">
  47:                   <input class="form-check-input" type="checkbox" id="sndSwitch" v-model="timerSoundBool" />
  48:                   <label class="form-check-label" for="sndSwitch">Timer Sound</label>
  49:                 </div>
  50:                 <div class="form-check form-switch">
  51:                   <input class="form-check-input" type="checkbox" id="shufQSet" v-model="shuffleQBool" />
  52:                   <label class="form-check-label" for="shufQSet">Shuffle Questions by Default</label>
  53:                 </div>
  54:                 <div class="form-check form-switch">
  55:                   <input class="form-check-input" type="checkbox" id="shufOSet" v-model="shuffleOBool" />
  56:                   <label class="form-check-label" for="shufOSet">Shuffle Options by Default</label>
  57:                 </div>
  58:               </div>
  59:             </div>
  60:             <div class="mt-4">
  61:               <button class="btn btn-ef-primary" @click="saveSettings">Save Settings</button>
  62:             </div>
  63:           </div>
  64: 
  65:           <!-- Admin Panel (First User Only) -->
  66:           <div class="ef-card mt-4" v-if="store.user?.is_admin">
  67:             <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
  68:               <h5 class="mb-0"><i class="bi bi-shield-lock me-2"></i>Admin Panel</h5>
  69:               <div class="d-flex gap-2">
  70:                 <button class="btn btn-sm btn-outline-primary" @click="regenInvite">Regenerate Invite Code</button>
  71:                 <a href="/api/admin/backup" class="btn btn-sm btn-outline-secondary">Download DB Backup</a>
  72:               </div>
  73:             </div>
  74:             <div class="alert alert-info py-2 small d-flex justify-content-between align-items-center">
  75:               <span><strong>Active Invite Code:</strong> <code class="fs-6">{{ adminInviteCode }}</code></span>
  76:               <span class="text-muted">Share this code with friends to let them sign up.</span>
  77:             </div>
  78:             <div v-if="tempPasswordInfo" class="alert alert-warning py-2 small">
  79:               Temporary password for <strong>{{ tempPasswordInfo.username }}</strong>:
  80:               <code class="fs-6 ms-1">{{ tempPasswordInfo.temporary_password }}</code>
  81:               (share this once so she can sign in)
  82:             </div>
  83:             <div class="table-responsive">
  84:               <table class="table table-sm align-middle mb-0">
  85:                 <thead>
  86:                   <tr><th>Username</th><th>Storage</th><th>Status</th><th class="text-end">Actions</th></tr>
  87:                 </thead>
  88:                 <tbody>
  89:                   <tr v-for="u in adminUsers" :key="u.id">
  90:                     <td class="fw-medium">{{ u.username }} <span v-if="u.is_admin" class="badge ef-badge-accent ms-1">Admin</span></td>
  91:                     <td class="small">{{ formatMb(u.storage_bytes) }} MB</td>
  92:                     <td><span class="badge" :class="u.is_active ? 'bg-success' : 'bg-secondary'">{{ u.is_active ? 'Active' : 'Disabled' }}</span></td>
  93:                     <td class="text-end">
  94:                       <div class="btn-group btn-group-sm" v-if="!u.is_admin">
  95:                         <button class="btn btn-outline-secondary" @click="resetUserPw(u.id)">Reset PW</button>
  96:                         <button class="btn btn-outline-warning" @click="toggleUser(u.id)">{{ u.is_active ? 'Disable' : 'Enable' }}</button>
  97:                         <button class="btn btn-outline-danger" @click="deleteUser(u.id)">Delete</button>
  98:                       </div>
  99:                     </td>
 100:                   </tr>
 101:                 </tbody>
 102:               </table>
 103:             </div>
 104:           </div>
 105:         </div>
 106: 
 107:         <div class="col-lg-5">
 108:           <!-- Storage Quota Card -->
 109:           <div class="ef-card mb-4" v-if="store.user">
 110:             <h5 class="mb-2"><i class="bi bi-hdd me-2"></i>Your Storage</h5>
 111:             <div class="small text-muted mb-2">
 112:               {{ formatMb(store.user.storage_bytes) }} MB used of {{ formatMb(store.user.storage_limit_bytes) }} MB
 113:             </div>
 114:             <div class="progress" style="height: 8px;">
 115:               <div class="progress-bar" :style="{ width: storagePct + '%', background: 'var(--ef-accent)' }"></div>
 116:             </div>
 117:           </div>
 118: 
 119:           <div class="ef-card">
 120:             <h5 class="mb-2">Backup &amp; Restore</h5>
 121:             <p class="text-muted small mb-3">Export all your exams, questions, attempts, and error notebook entries to a JSON file, or restore from a previous backup.</p>
 122:             <div class="d-flex flex-column gap-2">
 123:               <button class="btn btn-outline-primary" @click="exportBackup">
 124:                 <i class="bi bi-download me-2"></i>Export My Data (JSON)
 125:               </button>
 126:               <label class="btn btn-outline-secondary mb-0">
 127:                 <i class="bi bi-upload me-2"></i>Import Backup (JSON)
 128:                 <input type="file" accept=".json,application/json" class="d-none" @change="importBackup" />
 129:               </label>
 130:             </div>
 131:           </div>
 132: 
 133:           <!-- Diagnostics Card -->
 134:           <div class="ef-card mt-4" v-if="diagnostics">
 135:             <div class="d-flex justify-content-between align-items-center mb-2">
 136:               <h5 class="mb-0"><i class="bi bi-activity me-2"></i>Diagnostics</h5>
 137:               <span class="badge ef-badge-accent">v{{ diagnostics.version }}</span>
 138:             </div>
 139:             <div class="small text-muted d-flex flex-column gap-1">
 140:               <div><strong>Total PDF Parses:</strong> {{ diagnostics.total_parses }} ({{ diagnostics.cache_hits }} cache hits)</div>
 141:               <div v-if="diagnostics.last_filename">
 142:                 <strong>Last Parse:</strong> {{ diagnostics.last_filename }} — {{ diagnostics.last_parse_report?.summary_banner || 'OK' }}
 143:               </div>
 144:               <div>
 145:                 <strong>Daily SQLite Backup:</strong>
 146:                 {{ diagnostics.backup?.latest_backup || 'Pending' }} ({{ diagnostics.backup?.backup_count || 0 }} stored, {{ diagnostics.backup?.retention_days || 7 }}d retention)
 147:               </div>
 148:             </div>
 149:           </div>
 150:         </div>
 151:       </div>
 152:     </div>
 153:   `,
 154: 
 155:   setup() {
 156:     const { ref, reactive, computed, onMounted } = Vue;
 157:     const diagnostics = ref(null);
 158:     const adminUsers = ref([]);
 159:     const adminInviteCode = ref("");
 160:     const tempPasswordInfo = ref(null);
 161: 
 162:     const form = reactive({
 163:       theme: store.theme,
 164:       accent: store.accent,
 165:       marks_correct: store.settings.marks_correct || "4",
 166:       marks_negative: store.settings.marks_negative || "0",
 167:       daily_goal_questions: store.settings.daily_goal_questions || "30",
 168:       timer_sound: store.settings.timer_sound || "true",
 169:       shuffle_questions: store.settings.shuffle_questions || "false",
 170:       shuffle_options: store.settings.shuffle_options || "false",
 171:     });
 172: 
 173:     const timerSoundBool = computed({
 174:       get: () => form.timer_sound === "true",
 175:       set: (v) => { form.timer_sound = v ? "true" : "false"; },
 176:     });
 177:     const shuffleQBool = computed({
 178:       get: () => form.shuffle_questions === "true",
 179:       set: (v) => { form.shuffle_questions = v ? "true" : "false"; },
 180:     });
 181:     const shuffleOBool = computed({
 182:       get: () => form.shuffle_options === "true",
 183:       set: (v) => { form.shuffle_options = v ? "true" : "false"; },
 184:     });
 185: 
 186:     const storagePct = computed(() => {
 187:       if (!store.user || !store.user.storage_limit_bytes) return 0;
 188:       return Math.min(100, Math.round((store.user.storage_bytes / store.user.storage_limit_bytes) * 100));
 189:     });
 190: 
 191:     function formatMb(bytes) {
 192:       return ((bytes || 0) / (1024 * 1024)).toFixed(1);
 193:     }
 194: 
 195:     async function saveSettings() {
 196:       try {
 197:         await api.put("/api/settings", form);
 198:         Object.assign(store.settings, form);
 199:         store.toast("Settings saved!", "success");
 200:       } catch (err) {
 201:         store.toast(err.message, "error");
 202:       }
 203:     }
 204: 
 205:     async function loadAdmin() {
 206:       if (!store.user?.is_admin) return;
 207:       try {
 208:         const res = await api.get("/api/admin/users");
 209:         adminUsers.value = res.users || [];
 210:         adminInviteCode.value = res.invite_code || "";
 211:       } catch (_) {}
 212:     }
 213: 
 214:     async function regenInvite() {
 215:       const res = await api.post("/api/admin/invite-code/regenerate", {});
 216:       adminInviteCode.value = res.invite_code;
 217:       store.toast("New invite code generated!", "success");
 218:     }
 219: 
 220:     async function resetUserPw(uid) {
 221:       const res = await api.post(`/api/admin/users/${uid}/reset-password`, {});
 222:       tempPasswordInfo.value = res;
 223:     }
 224: 
 225:     async function toggleUser(uid) {
 226:       await api.post(`/api/admin/users/${uid}/toggle`, {});
 227:       loadAdmin();
 228:     }
 229: 
 230:     async function deleteUser(uid) {
 231:       if (!confirm("Delete this user and all her data?")) return;
 232:       await api.del(`/api/admin/users/${uid}`);
 233:       loadAdmin();
 234:     }
 235: 
 236:     async function exportBackup() {
 237:       try {
 238:         const data = await api.get("/api/backup/export");
 239:         const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
 240:         const url = URL.createObjectURL(blob);
 241:         const a = document.createElement("a");
 242:         a.href = url;
 243:         a.download = `examforge-backup-${new Date().toISOString().slice(0, 10)}.json`;
 244:         a.click();
 245:         URL.revokeObjectURL(url);
 246:         store.toast("Backup downloaded.", "success");
 247:       } catch (err) {
 248:         store.toast(err.message, "error");
 249:       }
 250:     }
 251: 
 252:     async function importBackup(e) {
 253:       const f = e.target.files?.[0];
 254:       if (!f) return;
 255:       try {
 256:         const text = await f.text();
 257:         const parsed = JSON.parse(text);
 258:         const res = await api.post("/api/backup/import", parsed);
 259:         store.toast(`Restored ${res.imported_exams} exam(s) from backup.`, "success");
 260:       } catch (err) {
 261:         store.toast("Invalid backup JSON: " + err.message, "error");
 262:       }
 263:       e.target.value = "";
 264:     }
 265: 
 266:     onMounted(async () => {
 267:       await store.loadSettings();
 268:       Object.assign(form, store.settings, { theme: store.theme, accent: store.accent });
 269:       try {
 270:         diagnostics.value = await api.get("/api/diagnostics");
 271:       } catch (_) {}
 272:       loadAdmin();
 273:     });
 274: 
 275:     return {
 276:       store,
 277:       form,
 278:       diagnostics,
 279:       adminUsers,
 280:       adminInviteCode,
 281:       tempPasswordInfo,
 282:       storagePct,
 283:       formatMb,
 284:       timerSoundBool,
 285:       shuffleQBool,
 286:       shuffleOBool,
 287:       saveSettings,
 288:       regenInvite,
 289:       resetUserPw,
 290:       toggleUser,
 291:       deleteUser,
 292:       exportBackup,
 293:       importBackup,
 294:     };
 295:   },
 296: };
```

### File: `static/components/SolutionsView.js` (304 lines)
```js
   1: /* Section 3: Answers & Solutions */
   2: 
   3: const SolutionsView = {
   4:   template: `
   5:     <div>
   6:       <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
   7:         <div>
   8:           <h2 class="mb-1">Answers &amp; Solutions</h2>
   9:           <p class="text-muted mb-0">Upload an answer key or solutions PDF, review your responses, and add study notes.</p>
  10:         </div>
  11:         <select class="form-select form-select-sm" style="max-width: 320px;" v-model="selectedAttemptId" @change="loadAttempt">
  12:           <option v-for="att in attempts" :key="att.id" :value="att.id">
  13:             {{ att.exam_title }} · {{ att.score }}/{{ att.max_score }} ({{ att.exam_type }})
  14:           </option>
  15:         </select>
  16:       </div>
  17: 
  18:       <div v-if="attempts.length === 0" class="ef-card text-center py-5">
  19:         <i class="bi bi-check2-square fs-1 text-muted d-block mb-2"></i>
  20:         <h5>No Submitted Attempts Yet</h5>
  21:         <p class="text-muted mb-3">Complete a mock test first, then return here to upload answer keys and review solutions.</p>
  22:         <router-link to="/take-test" class="btn btn-ef-primary">Take a Test</router-link>
  23:       </div>
  24: 
  25:       <template v-else-if="detail">
  26:         <!-- Answer Key & Solutions Action Bar -->
  27:         <div class="ef-card mb-4">
  28:           <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
  29:             <div>
  30:               <h5 class="mb-1">{{ detail.exam.title }}</h5>
  31:               <div class="small text-muted">
  32:                 Score: <strong class="text-body">{{ detail.attempt.score }} / {{ detail.attempt.max_score }}</strong> ·
  33:                 <span class="text-success">{{ detail.attempt.correct_count }} Correct</span> ·
  34:                 <span class="text-danger">{{ detail.attempt.wrong_count }} Wrong</span> ·
  35:                 <span>{{ detail.attempt.skipped_count }} Skipped</span>
  36:               </div>
  37:             </div>
  38:             <div class="d-flex flex-wrap gap-2">
  39:               <label class="btn btn-outline-primary btn-sm mb-0">
  40:                 <i class="bi bi-key me-1"></i>Upload Answer Key PDF
  41:                 <input type="file" accept=".pdf" class="d-none" @change="uploadAnswerKeyPdf" />
  42:               </label>
  43:               <button class="btn btn-outline-secondary btn-sm" @click="openManualKeyModal">
  44:                 <i class="bi bi-grid-3x3-gap me-1"></i>Manual Key Grid
  45:               </button>
  46:               <label class="btn btn-ef-primary btn-sm mb-0">
  47:                 <i class="bi bi-file-earmark-text me-1"></i>Upload Solutions PDF
  48:                 <input type="file" accept=".pdf" class="d-none" @change="uploadSolutionsPdf" />
  49:               </label>
  50:             </div>
  51:           </div>
  52:         </div>
  53: 
  54:         <!-- Filters -->
  55:         <div class="d-flex flex-wrap gap-2 mb-3">
  56:           <button
  57:             v-for="f in ['All', 'Wrong', 'Skipped', 'Correct', 'Marked']"
  58:             :key="f"
  59:             class="btn btn-sm"
  60:             :class="filter === f ? 'btn-ef-primary' : 'btn-outline-secondary'"
  61:             @click="filter = f"
  62:           >{{ f }}</button>
  63:         </div>
  64: 
  65:         <!-- Question Cards -->
  66:         <div ref="listRef" class="d-flex flex-column gap-3">
  67:           <div v-for="q in filteredQuestions" :key="q.id" class="ef-card">
  68:             <div class="d-flex justify-content-between align-items-center mb-2">
  69:               <div class="d-flex align-items-center gap-2">
  70:                 <span class="badge ef-badge-accent">Q{{ q.number }}</span>
  71:                 <span class="badge" :class="statusChipClass(q)">{{ statusLabel(q) }}</span>
  72:                 <span class="small text-muted"><i class="bi bi-clock me-1"></i>{{ q.response?.time_spent_sec || 0 }}s</span>
  73:               </div>
  74:               <button class="btn btn-sm btn-link p-0 text-decoration-none" @click="toggleStar(q)" title="Star question">
  75:                 <i class="bi fs-5" :class="q.starred ? 'bi-star-fill text-warning' : 'bi-star text-muted'"></i>
  76:               </button>
  77:             </div>
  78: 
  79:             <div class="mb-3 fw-medium" style="white-space: pre-line;">{{ q.text }}</div>
  80:             <div v-if="q.image_path" class="mb-3">
  81:               <img :src="'/uploads/' + q.image_path" class="img-fluid rounded border" style="max-height: 220px;" alt="Question diagram" />
  82:             </div>
  83: 
  84:             <div class="row g-2 mb-3">
  85:               <div class="col-md-6" v-for="opt in ['A', 'B', 'C', 'D']" :key="opt">
  86:                 <div class="p-2 rounded border small d-flex align-items-center gap-2" :class="optionHighlight(q, opt)">
  87:                   <strong>{{ opt }})</strong>
  88:                   <span>{{ q.options[opt] }}</span>
  89:                 </div>
  90:               </div>
  91:             </div>
  92: 
  93:             <div v-if="q.explanation" class="p-3 rounded bg-body-tertiary border small mb-2">
  94:               <div class="fw-semibold mb-1"><i class="bi bi-lightbulb me-1 text-warning"></i>Explanation</div>
  95:               <div>{{ q.explanation }}</div>
  96:             </div>
  97:             <div v-else-if="q.page_image_path" class="mb-2">
  98:               <small class="text-muted d-block mb-1">Solution page fallback:</small>
  99:               <img :src="'/uploads/' + q.page_image_path" class="img-fluid rounded border" style="max-height: 240px;" alt="Page fallback" />
 100:             </div>
 101: 
 102:             <!-- Personal Note -->
 103:             <div class="input-group input-group-sm mt-2">
 104:               <span class="input-group-text"><i class="bi bi-pencil"></i></span>
 105:               <input
 106:                 type="text"
 107:                 class="form-control"
 108:                 placeholder="Add your personal study note..."
 109:                 v-model="q.note"
 110:                 @change="saveNote(q)"
 111:               />
 112:             </div>
 113:           </div>
 114:         </div>
 115:       </template>
 116: 
 117:       <!-- Manual Answer Key Grid Modal -->
 118:       <div class="ef-modal-backdrop" v-if="manualKeyOpen" @click.self="manualKeyOpen = false">
 119:         <div class="ef-modal-card shadow-lg" style="max-width: 640px;">
 120:           <div class="d-flex justify-content-between align-items-center mb-3">
 121:             <h5 class="mb-0">Manual Answer Key Grid</h5>
 122:             <button class="btn-close" @click="manualKeyOpen = false"></button>
 123:           </div>
 124:           <div class="row g-2 mb-3" style="max-height: 400px; overflow-y: auto;">
 125:             <div class="col-6 col-sm-4" v-for="q in detail.questions" :key="q.id">
 126:               <div class="border rounded p-2 d-flex justify-content-between align-items-center">
 127:                 <span class="small fw-bold">Q{{ q.number }}</span>
 128:                 <div class="btn-group btn-group-sm">
 129:                   <button
 130:                     v-for="opt in ['A', 'B', 'C', 'D']"
 131:                     :key="opt"
 132:                     class="btn px-2"
 133:                     :class="manualGrid[q.number] === opt ? 'btn-success' : 'btn-outline-secondary'"
 134:                     @click="manualGrid[q.number] = opt"
 135:                   >{{ opt }}</button>
 136:                 </div>
 137:               </div>
 138:             </div>
 139:           </div>
 140:           <div class="d-flex justify-content-end gap-2">
 141:             <button class="btn btn-outline-secondary btn-sm" @click="manualKeyOpen = false">Cancel</button>
 142:             <button class="btn btn-ef-primary btn-sm" @click="saveManualKey">Apply &amp; Re-score</button>
 143:           </div>
 144:         </div>
 145:       </div>
 146:     </div>
 147:   `,
 148: 
 149:   setup() {
 150:     const { ref, reactive, computed, onMounted, nextTick } = Vue;
 151:     const route = VueRouter.useRoute();
 152: 
 153:     const attempts = ref([]);
 154:     const selectedAttemptId = ref(null);
 155:     const detail = ref(null);
 156:     const filter = ref("All");
 157:     const manualKeyOpen = ref(false);
 158:     const manualGrid = reactive({});
 159:     const listRef = ref(null);
 160: 
 161:     const filteredQuestions = computed(() => {
 162:       if (!detail.value) return [];
 163:       return detail.value.questions.filter((q) => {
 164:         const r = q.response || {};
 165:         if (filter.value === "Wrong") return r.chosen_option && r.is_correct === false;
 166:         if (filter.value === "Skipped") return !r.chosen_option;
 167:         if (filter.value === "Correct") return r.is_correct === true;
 168:         if (filter.value === "Marked") return !!r.marked;
 169:         return true;
 170:       });
 171:     });
 172: 
 173:     async function loadAttempts() {
 174:       const res = await api.get("/api/attempts");
 175:       attempts.value = (res.attempts || []).filter((a) => a.status === "submitted");
 176:       const qAttempt = parseInt(route.query.attempt, 10);
 177:       if (qAttempt && attempts.value.some((a) => a.id === qAttempt)) {
 178:         selectedAttemptId.value = qAttempt;
 179:       } else if (attempts.value.length > 0) {
 180:         selectedAttemptId.value = attempts.value[0].id;
 181:       }
 182:       if (selectedAttemptId.value) await loadAttempt();
 183:     }
 184: 
 185:     async function loadAttempt() {
 186:       if (!selectedAttemptId.value) return;
 187:       detail.value = await api.get(`/api/attempts/${selectedAttemptId.value}`);
 188:       await nextTick();
 189:       renderMathIn(listRef.value);
 190:     }
 191: 
 192:     function statusLabel(q) {
 193:       const r = q.response || {};
 194:       if (!r.chosen_option) return "Skipped";
 195:       if (r.is_correct === true) return "Correct";
 196:       if (r.is_correct === false) return "Wrong";
 197:       return "Attempted";
 198:     }
 199: 
 200:     function statusChipClass(q) {
 201:       const lbl = statusLabel(q);
 202:       if (lbl === "Correct") return "bg-success";
 203:       if (lbl === "Wrong") return "bg-danger";
 204:       return "bg-secondary";
 205:     }
 206: 
 207:     function optionHighlight(q, opt) {
 208:       const chosen = q.response?.chosen_option;
 209:       if (q.correct_option === opt) return "border-success bg-success-subtle";
 210:       if (chosen === opt && q.correct_option && chosen !== q.correct_option) return "border-danger bg-danger-subtle";
 211:       return "";
 212:     }
 213: 
 214:     async function uploadAnswerKeyPdf(e) {
 215:       const f = e.target.files?.[0];
 216:       if (!f) return;
 217:       const fd = new FormData();
 218:       fd.append("file", f);
 219:       try {
 220:         const res = await api.upload(`/api/exams/${detail.value.exam.id}/answer-key`, fd);
 221:         store.toast(`Applied answer key to ${res.updated_questions} questions & re-scored!`, "success");
 222:         await loadAttempts();
 223:       } catch (err) {
 224:         store.toast(err.message, "error");
 225:       }
 226:       e.target.value = "";
 227:     }
 228: 
 229:     function openManualKeyModal() {
 230:       for (const q of detail.value.questions) {
 231:         manualGrid[q.number] = q.correct_option || "";
 232:       }
 233:       manualKeyOpen.value = true;
 234:     }
 235: 
 236:     async function saveManualKey() {
 237:       try {
 238:         const res = await api.post(`/api/exams/${detail.value.exam.id}/answer-key`, { answers: manualGrid });
 239:         store.toast(`Updated ${res.updated_questions} answers & re-scored!`, "success");
 240:         manualKeyOpen.value = false;
 241:         await loadAttempts();
 242:       } catch (err) {
 243:         store.toast(err.message, "error");
 244:       }
 245:     }
 246: 
 247:     async function uploadSolutionsPdf(e) {
 248:       const f = e.target.files?.[0];
 249:       if (!f) return;
 250:       const fd = new FormData();
 251:       fd.append("file", f);
 252:       try {
 253:         const res = await api.upload(`/api/exams/${detail.value.exam.id}/solutions`, fd);
 254:         store.toast(`Mapped solutions for ${res.mapped_count} / ${res.total_questions} questions.`, "success");
 255:         await loadAttempt();
 256:       } catch (err) {
 257:         store.toast(err.message, "error");
 258:       }
 259:       e.target.value = "";
 260:     }
 261: 
 262:     async function toggleStar(q) {
 263:       try {
 264:         await api.patch(`/api/questions/${q.id}`, { starred: !q.starred });
 265:         q.starred = !q.starred;
 266:       } catch (err) {
 267:         store.toast(err.message, "error");
 268:       }
 269:     }
 270: 
 271:     async function saveNote(q) {
 272:       try {
 273:         await api.patch(`/api/questions/${q.id}`, { note: q.note });
 274:         store.toast("Note saved.", "success");
 275:       } catch (err) {
 276:         store.toast(err.message, "error");
 277:       }
 278:     }
 279: 
 280:     onMounted(loadAttempts);
 281: 
 282:     return {
 283:       attempts,
 284:       selectedAttemptId,
 285:       detail,
 286:       filter,
 287:       filteredQuestions,
 288:       manualKeyOpen,
 289:       manualGrid,
 290:       listRef,
 291:       loadAttempt,
 292:       statusLabel,
 293:       statusChipClass,
 294:       optionHighlight,
 295:       uploadAnswerKeyPdf,
 296:       openManualKeyModal,
 297:       saveManualKey,
 298:       uploadSolutionsPdf,
 299:       toggleStar,
 300:       saveNote,
 301:     };
 302:   },
 303: };
 304: 
```

### File: `static/components/TakeTestView.js` (670 lines)
```js
   1: /* Section 2: Take Test (Async PDF Upload, SSE Progress, Validation Banner, Crop Tool & Test Library) */
   2: 
   3: const TakeTestView = {
   4:   template: `
   5:     <div>
   6:       <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
   7:         <div>
   8:           <h2 class="mb-1">Take Test</h2>
   9:           <p class="text-muted mb-0">Upload a question PDF, review extracted questions side-by-side, and launch a timed mock.</p>
  10:         </div>
  11:         <div class="btn-group" role="group" aria-label="Exam duration type">
  12:           <button
  13:             v-for="t in examTypes"
  14:             :key="t.key"
  15:             class="btn"
  16:             :class="activeType === t.key ? 'btn-ef-primary' : 'btn-outline-secondary'"
  17:             @click="switchType(t.key)"
  18:           >
  19:             <i class="bi bi-stopwatch me-1"></i>{{ t.label }}
  20:           </button>
  21:         </div>
  22:       </div>
  23: 
  24:       <!-- Review & Fix Split Screen -->
  25:       <div v-if="reviewDraft" class="ef-card mb-4">
  26:         <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 pb-3 mb-3 border-bottom">
  27:           <div>
  28:             <h4 class="mb-0">Review &amp; Fix Extracted Questions</h4>
  29:             <small class="text-muted">Verify options, crop diagrams/snapshots, or tag subjects before publishing.</small>
  30:           </div>
  31:           <div class="d-flex gap-2">
  32:             <button class="btn btn-outline-secondary btn-sm" @click="reviewDraft = null">Cancel</button>
  33:             <button class="btn btn-ef-primary btn-sm" @click="publishExam" :disabled="publishing">
  34:               <i class="bi bi-check-lg me-1"></i>{{ publishing ? 'Publishing...' : 'Publish Test (' + reviewDraft.questions.length + ' Qs)' }}
  35:             </button>
  36:           </div>
  37:         </div>
  38: 
  39:         <!-- Validation Report Banner -->
  40:         <div v-if="reviewDraft.validation_report" class="alert alert-info py-2 small d-flex flex-wrap justify-content-between align-items-center gap-2">
  41:           <div>
  42:             <i class="bi bi-clipboard-check me-1"></i>
  43:             <strong>{{ reviewDraft.validation_report.summary_banner }}</strong>
  44:             <span v-if="reviewDraft.cache_hit" class="badge bg-success ms-2">Instant Cache Hit</span>
  45:           </div>
  46:           <div v-if="reviewDraft.validation_report.low_confidence_ids?.length" class="d-flex flex-wrap gap-1 align-items-center">
  47:             <span class="text-muted">Jump to:</span>
  48:             <button
  49:               v-for="qnum in reviewDraft.validation_report.low_confidence_ids"
  50:               :key="qnum"
  51:               class="btn btn-xs btn-warning py-0 px-2"
  52:               @click="jumpToQuestion(qnum)"
  53:             >Q{{ qnum }}</button>
  54:           </div>
  55:         </div>
  56: 
  57:         <!-- Exam Settings Row -->
  58:         <div class="row g-2 mb-3">
  59:           <div class="col-md-4">
  60:             <label class="form-label small fw-semibold">Test Title</label>
  61:             <input type="text" class="form-control form-control-sm" v-model="reviewDraft.title" />
  62:           </div>
  63:           <div class="col-6 col-md-2">
  64:             <label class="form-label small fw-semibold">Marks (+)</label>
  65:             <input type="number" step="0.5" class="form-control form-control-sm" v-model.number="reviewDraft.marks_correct" />
  66:           </div>
  67:           <div class="col-6 col-md-2">
  68:             <label class="form-label small fw-semibold">Negative (-)</label>
  69:             <input type="number" step="0.25" class="form-control form-control-sm" v-model.number="reviewDraft.marks_negative" />
  70:           </div>
  71:           <div class="col-md-4 d-flex align-items-end gap-3 pb-1">
  72:             <div class="form-check">
  73:               <input class="form-check-input" type="checkbox" id="shufQ" v-model="reviewDraft.shuffle_questions" />
  74:               <label class="form-check-label small" for="shufQ">Shuffle Qs</label>
  75:             </div>
  76:             <div class="form-check">
  77:               <input class="form-check-input" type="checkbox" id="shufO" v-model="reviewDraft.shuffle_options" />
  78:               <label class="form-check-label small" for="shufO">Shuffle Options</label>
  79:             </div>
  80:           </div>
  81:         </div>
  82: 
  83:         <!-- Side-by-Side Split: PDF Page Preview + Manual Crop (Left) | Question Editor (Right) -->
  84:         <div class="row g-3">
  85:           <div class="col-lg-5">
  86:             <div class="border rounded p-2 bg-body-tertiary">
  87:               <div class="d-flex justify-content-between align-items-center mb-2">
  88:                 <span class="small fw-semibold">
  89:                   Page {{ activePageIdx + 1 }} / {{ reviewDraft.page_images.length || 1 }}
  90:                   <span v-if="cropTargetIdx !== null" class="badge bg-warning text-dark ms-1">Drag to Crop for Q{{ reviewDraft.questions[cropTargetIdx]?.number }}</span>
  91:                 </span>
  92:                 <div class="btn-group btn-group-sm" v-if="reviewDraft.page_images.length > 1">
  93:                   <button class="btn btn-outline-secondary" :disabled="activePageIdx <= 0" @click="activePageIdx--">&laquo;</button>
  94:                   <button class="btn btn-outline-secondary" :disabled="activePageIdx >= reviewDraft.page_images.length - 1" @click="activePageIdx++">&raquo;</button>
  95:                 </div>
  96:               </div>
  97:               <div
  98:                 class="position-relative text-center select-none"
  99:                 style="max-height: 600px; overflow-y: auto; user-select: none;"
 100:                 @mousedown="startCrop"
 101:                 @mousemove="moveCrop"
 102:                 @mouseup="endCrop"
 103:               >
 104:                 <img
 105:                   v-if="reviewDraft.page_images[activePageIdx]"
 106:                   ref="cropImgRef"
 107:                   :src="'/uploads/' + reviewDraft.page_images[activePageIdx]"
 108:                   class="img-fluid rounded border"
 109:                   draggable="false"
 110:                   alt="PDF page preview"
 111:                 />
 112:                 <div v-else class="text-muted py-5 small">No page preview available.</div>
 113:                 <div
 114:                   v-if="cropBox.active"
 115:                   class="position-absolute border border-2 border-primary bg-primary bg-opacity-25"
 116:                   :style="{ left: cropBox.left + 'px', top: cropBox.top + 'px', width: cropBox.width + 'px', height: cropBox.height + 'px', pointerEvents: 'none' }"
 117:                 ></div>
 118:               </div>
 119:             </div>
 120:           </div>
 121: 
 122:           <div class="col-lg-7" style="max-height: 650px; overflow-y: auto;">
 123:             <div class="d-flex justify-content-between align-items-center mb-2">
 124:               <span class="small text-muted">{{ lowConfCount }} low-confidence questions flagged</span>
 125:               <div class="d-flex gap-2">
 126:                 <button class="btn btn-sm btn-outline-secondary" @click="addSnapshotQuestion">
 127:                   <i class="bi bi-crop me-1"></i>New Snapshot Q
 128:                 </button>
 129:                 <button class="btn btn-sm btn-outline-primary" @click="addBlankQuestion">
 130:                   <i class="bi bi-plus-lg me-1"></i>Add Question
 131:                 </button>
 132:               </div>
 133:             </div>
 134: 
 135:             <div
 136:               v-for="(q, idx) in reviewDraft.questions"
 137:               :key="idx"
 138:               :id="'review-q-' + q.number"
 139:               class="border rounded p-3 mb-3"
 140:               :class="q.low_confidence ? 'border-warning' : ''"
 141:               @focusin="syncPreviewPage(q)"
 142:             >
 143:               <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 gap-2">
 144:                 <div class="d-flex align-items-center gap-2">
 145:                   <span class="badge ef-badge-accent">Q{{ q.number }}</span>
 146:                   <span class="badge" :class="q.confidence >= 0.75 ? 'bg-success-subtle text-success' : 'bg-warning text-dark'">
 147:                     {{ Math.round((q.confidence || 1) * 100) }}% conf
 148:                   </span>
 149:                   <span v-if="q.is_snapshot" class="badge bg-info text-dark">Snapshot</span>
 150:                 </div>
 151:                 <div class="btn-group btn-group-sm">
 152:                   <button
 153:                     class="btn"
 154:                     :class="cropTargetIdx === idx ? 'btn-warning' : 'btn-outline-secondary'"
 155:                     @click="cropTargetIdx = (cropTargetIdx === idx ? null : idx)"
 156:                     title="Draw rectangle on PDF page to crop image"
 157:                   >
 158:                     <i class="bi bi-crop"></i>
 159:                   </button>
 160:                   <button class="btn btn-outline-secondary" v-if="idx < reviewDraft.questions.length - 1" @click="mergeWithNext(idx)">Merge</button>
 161:                   <button class="btn btn-outline-secondary" @click="splitQuestion(idx)">Split</button>
 162:                   <button class="btn btn-outline-danger" @click="removeQuestion(idx)"><i class="bi bi-trash"></i></button>
 163:                 </div>
 164:               </div>
 165: 
 166:               <div class="row g-2 mb-2">
 167:                 <div class="col-4">
 168:                   <select class="form-select form-select-sm" v-model="q.question_type">
 169:                     <option value="single_correct">Single Correct</option>
 170:                     <option value="multiple_correct">Multiple Correct</option>
 171:                     <option value="numerical">Numerical</option>
 172:                     <option value="true_false">True / False</option>
 173:                     <option value="assertion_reason">Assertion-Reason</option>
 174:                     <option value="match_following">Match Following</option>
 175:                     <option value="passage">Passage</option>
 176:                     <option value="fill_blank">Fill Blank</option>
 177:                   </select>
 178:                 </div>
 179:                 <div class="col-4">
 180:                   <input type="text" class="form-control form-control-sm" v-model="q.subject" placeholder="Subject" />
 181:                 </div>
 182:                 <div class="col-4">
 183:                   <input type="text" class="form-control form-control-sm" v-model="q.topic" placeholder="Topic" />
 184:                 </div>
 185:               </div>
 186: 
 187:               <textarea class="form-control form-control-sm mb-2" rows="2" v-model="q.text" placeholder="Question text"></textarea>
 188: 
 189:               <div v-if="q.image_path" class="mb-2">
 190:                 <img :src="'/uploads/' + q.image_path" class="img-thumbnail" style="max-height: 120px;" alt="Question diagram" />
 191:               </div>
 192: 
 193:               <div class="row g-2 mb-2" v-if="q.question_type !== 'numerical'">
 194:                 <div class="col-6" v-for="opt in ['A', 'B', 'C', 'D']" :key="opt">
 195:                   <div class="input-group input-group-sm">
 196:                     <span class="input-group-text fw-bold">{{ opt }}</span>
 197:                     <input type="text" class="form-control" v-model="q.options[opt]" />
 198:                   </div>
 199:                 </div>
 200:               </div>
 201: 
 202:               <div class="d-flex align-items-center gap-2">
 203:                 <span class="small text-muted">Answer:</span>
 204:                 <input v-if="q.question_type === 'numerical' || q.question_type === 'fill_blank'" type="text" class="form-control form-control-sm" style="max-width: 140px;" v-model="q.correct_option" placeholder="Exact value" />
 205:                 <div v-else class="btn-group btn-group-sm">
 206:                   <button
 207:                     v-for="opt in ['A', 'B', 'C', 'D']"
 208:                     :key="opt"
 209:                     type="button"
 210:                     class="btn"
 211:                     :class="q.correct_option === opt ? 'btn-success' : 'btn-outline-secondary'"
 212:                     @click="q.correct_option = (q.correct_option === opt ? null : opt)"
 213:                   >{{ opt }}</button>
 214:                 </div>
 215:               </div>
 216:             </div>
 217:           </div>
 218:         </div>
 219:       </div>
 220: 
 221:       <!-- PDF Upload Zone -->
 222:       <div v-else class="ef-card mb-4">
 223:         <div class="d-flex justify-content-end align-items-center gap-2 mb-2">
 224:           <label class="small text-muted mb-0">OCR Language:</label>
 225:           <select class="form-select form-select-sm" style="width: auto;" v-model="ocrLang">
 226:             <option value="eng">English (eng)</option>
 227:             <option value="eng+hin">English + Hindi</option>
 228:             <option value="eng+fra">English + French</option>
 229:             <option value="eng+ara">English + Arabic</option>
 230:           </select>
 231:         </div>
 232:         <div
 233:           class="ef-dropzone"
 234:           :class="{ dragging: isDragging }"
 235:           @dragover.prevent="isDragging = true"
 236:           @dragleave.prevent="isDragging = false"
 237:           @drop.prevent="onDropFile"
 238:           @click="$refs.pdfInput.click()"
 239:           role="button"
 240:           tabindex="0"
 241:           aria-label="Upload question PDF"
 242:         >
 243:           <input ref="pdfInput" type="file" accept=".pdf,application/pdf" class="d-none" @change="onFileSelected" />
 244:           <i class="bi bi-cloud-arrow-up fs-1 mb-2 d-block" style="color: var(--ef-accent);"></i>
 245:           <h5 class="mb-1">Upload {{ activeTypeLabel }} Question Paper (PDF)</h5>
 246:           <p class="text-muted small mb-2">Drag &amp; drop a PDF here or click to browse (max 25 MB). Background worker + SHA-256 instant cache.</p>
 247:           <span class="btn btn-ef-primary btn-sm">Choose PDF File</span>
 248: 
 249:           <div v-if="uploading" class="mt-3 mx-auto" style="max-width: 380px;">
 250:             <div class="progress" style="height: 8px;">
 251:               <div
 252:                 class="progress-bar progress-bar-striped progress-bar-animated"
 253:                 :style="{ width: uploadPct + '%', background: 'var(--ef-accent)' }"
 254:               ></div>
 255:             </div>
 256:             <div class="small text-muted mt-1">{{ uploadStatusText }}</div>
 257:           </div>
 258:         </div>
 259:       </div>
 260: 
 261:       <!-- Test Library -->
 262:       <div class="d-flex justify-content-between align-items-center mb-3">
 263:         <h5 class="mb-0">{{ activeTypeLabel }} Test Library</h5>
 264:         <span class="text-muted small">{{ exams.length }} test{{ exams.length === 1 ? '' : 's' }}</span>
 265:       </div>
 266: 
 267:       <div v-if="loadingExams" class="row g-3">
 268:         <div class="col-md-6 col-xl-4" v-for="i in 3" :key="i">
 269:           <div class="ef-card"><div class="ef-skeleton" style="height: 120px;"></div></div>
 270:         </div>
 271:       </div>
 272: 
 273:       <div v-else-if="exams.length === 0" class="ef-card text-center py-5">
 274:         <i class="bi bi-folder2-open fs-1 text-muted d-block mb-2"></i>
 275:         <h5>No {{ activeTypeLabel }} Tests Yet</h5>
 276:         <p class="text-muted mb-0">Upload a PDF above to create your first {{ activeTypeLabel }} mock test.</p>
 277:       </div>
 278: 
 279:       <div v-else class="row g-3">
 280:         <div class="col-md-6 col-xl-4" v-for="exam in exams" :key="exam.id">
 281:           <div class="ef-card h-100 d-flex flex-column justify-content-between">
 282:             <div>
 283:               <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
 284:                 <h5 class="mb-0">{{ exam.title }}</h5>
 285:                 <span class="badge ef-badge-accent">{{ exam.type }}</span>
 286:               </div>
 287:               <div class="d-flex flex-wrap gap-3 small text-muted mb-3">
 288:                 <span><i class="bi bi-list-ol me-1"></i>{{ exam.question_count }} Qs</span>
 289:                 <span><i class="bi bi-clock me-1"></i>{{ exam.duration_min }} min</span>
 290:                 <span><i class="bi bi-award me-1"></i>+{{ exam.marks_correct }} / -{{ exam.marks_negative }}</span>
 291:               </div>
 292:               <div class="small mb-3">
 293:                 <span class="text-muted">Attempts:</span> <strong>{{ exam.attempt_count }}</strong>
 294:                 <span class="mx-2">·</span>
 295:                 <span class="text-muted">Best:</span>
 296:                 <strong>{{ exam.best_score !== null ? exam.best_score + ' / ' + exam.max_score : '—' }}</strong>
 297:               </div>
 298:             </div>
 299:             <div class="d-flex gap-2">
 300:               <button class="btn btn-ef-primary btn-sm flex-grow-1" @click="startExam(exam)">
 301:                 <i class="bi bi-play-fill me-1"></i>{{ exam.in_progress_attempt_id ? 'Resume Test' : 'Start Test' }}
 302:               </button>
 303:               <button class="btn btn-outline-danger btn-sm" @click="deleteExam(exam.id)" title="Delete test">
 304:                 <i class="bi bi-trash"></i>
 305:               </button>
 306:             </div>
 307:           </div>
 308:         </div>
 309:       </div>
 310:     </div>
 311:   `,
 312: 
 313:   setup() {
 314:     const { ref, reactive, computed, onMounted } = Vue;
 315:     const router = VueRouter.useRouter();
 316: 
 317:     const examTypes = [
 318:       { key: "1h", label: "1 Hour Test", duration: 60 },
 319:       { key: "2h", label: "2 Hour Test", duration: 120 },
 320:       { key: "3h", label: "3 Hour Test", duration: 180 },
 321:     ];
 322:     const activeType = ref("1h");
 323:     const ocrLang = ref("eng");
 324:     const exams = ref([]);
 325:     const loadingExams = ref(true);
 326:     const isDragging = ref(false);
 327:     const uploading = ref(false);
 328:     const uploadPct = ref(20);
 329:     const uploadStatusText = ref("Uploading PDF...");
 330:     const publishing = ref(false);
 331:     const reviewDraft = ref(null);
 332:     const activePageIdx = ref(0);
 333: 
 334:     // Manual crop state
 335:     const cropTargetIdx = ref(null);
 336:     const cropImgRef = ref(null);
 337:     const cropBox = reactive({ active: false, startX: 0, startY: 0, left: 0, top: 0, width: 0, height: 0 });
 338: 
 339:     const activeTypeLabel = computed(() => {
 340:       const found = examTypes.find((t) => t.key === activeType.value);
 341:       return found ? found.label : "1 Hour Test";
 342:     });
 343: 
 344:     const lowConfCount = computed(() => {
 345:       if (!reviewDraft.value) return 0;
 346:       return reviewDraft.value.questions.filter((q) => q.low_confidence).length;
 347:     });
 348: 
 349:     async function loadExams() {
 350:       loadingExams.value = true;
 351:       try {
 352:         const res = await api.get(`/api/exams?type=${activeType.value}`);
 353:         exams.value = res.exams || [];
 354:       } catch (err) {
 355:         store.toast(err.message, "error");
 356:       } finally {
 357:         loadingExams.value = false;
 358:       }
 359:     }
 360: 
 361:     function switchType(t) {
 362:       activeType.value = t;
 363:       loadExams();
 364:     }
 365: 
 366:     function onDropFile(e) {
 367:       isDragging.value = false;
 368:       const f = e.dataTransfer?.files?.[0];
 369:       if (f) uploadPdf(f);
 370:     }
 371: 
 372:     function onFileSelected(e) {
 373:       const f = e.target.files?.[0];
 374:       if (f) uploadPdf(f);
 375:       e.target.value = "";
 376:     }
 377: 
 378:     function openReviewFromResult(res, fileName) {
 379:       const dur = examTypes.find((t) => t.key === activeType.value)?.duration || 60;
 380:       reviewDraft.value = {
 381:         title: fileName.replace(/\.pdf$/i, "").replace(/[_-]+/g, " "),
 382:         type: activeType.value,
 383:         duration_min: dur,
 384:         marks_correct: parseFloat(store.settings.marks_correct || "4"),
 385:         marks_negative: parseFloat(store.settings.marks_negative || "0"),
 386:         shuffle_questions: store.settings.shuffle_questions === "true",
 387:         shuffle_options: store.settings.shuffle_options === "true",
 388:         pdf_filename: res.filename,
 389:         page_images: res.page_images || [],
 390:         warnings: res.warnings || [],
 391:         validation_report: res.validation_report || null,
 392:         cache_hit: Boolean(res.cache_hit),
 393:         questions: res.questions || [],
 394:       };
 395:       activePageIdx.value = 0;
 396:       uploading.value = false;
 397:       store.toast(
 398:         res.cache_hit ? "Instant cache hit! Ready for review." : `Extracted ${reviewDraft.value.questions.length} questions.`,
 399:         "success"
 400:       );
 401:     }
 402: 
 403:     async function uploadPdf(file) {
 404:       if (!file.name.toLowerCase().endsWith(".pdf")) {
 405:         store.toast("Please upload a valid .pdf file.", "error");
 406:         return;
 407:       }
 408:       uploading.value = true;
 409:       uploadPct.value = 15;
 410:       uploadStatusText.value = "Uploading PDF...";
 411:       try {
 412:         const fd = new FormData();
 413:         fd.append("source", "pdf");
 414:         fd.append("exam_type", activeType.value);
 415:         fd.append("ocr_lang", ocrLang.value);
 416:         fd.append("async", "1");
 417:         fd.append("file", file);
 418:         const initRes = await api.upload("/api/import", fd);
 419: 
 420:         if (initRes.status === "completed" && initRes.result) {
 421:           openReviewFromResult(initRes.result, file.name);
 422:           return;
 423:         }
 424: 
 425:         // Stream progress via SSE with polling fallback
 426:         uploadStatusText.value = "Parsing PDF in background...";
 427:         const es = new EventSource(`/api/import/stream/${initRes.job_id}`);
 428:         es.onmessage = (evt) => {
 429:           const msg = JSON.parse(evt.data || "{}");
 430:           if (msg.total_pages > 0) {
 431:             uploadPct.value = Math.min(95, Math.round((msg.pages_done / msg.total_pages) * 100));
 432:             uploadStatusText.value = `Parsing page ${msg.pages_done} of ${msg.total_pages}...`;
 433:           }
 434:           if (msg.status === "completed" && msg.result) {
 435:             es.close();
 436:             openReviewFromResult(msg.result, file.name);
 437:           } else if (msg.status === "failed") {
 438:             es.close();
 439:             uploading.value = false;
 440:             store.toast(msg.error || "PDF parse failed.", "error");
 441:           }
 442:         };
 443:         es.onerror = () => {
 444:           es.close();
 445:           const poll = setInterval(async () => {
 446:             try {
 447:               const st = await api.get(`/api/import/status/${initRes.job_id}`);
 448:               if (st.status === "completed" && st.result) {
 449:                 clearInterval(poll);
 450:                 openReviewFromResult(st.result, file.name);
 451:               } else if (st.status === "failed") {
 452:                 clearInterval(poll);
 453:                 uploading.value = false;
 454:                 store.toast(st.error || "PDF parse failed.", "error");
 455:               }
 456:             } catch (_) {
 457:               clearInterval(poll);
 458:               uploading.value = false;
 459:             }
 460:           }, 400);
 461:         };
 462:       } catch (err) {
 463:         uploading.value = false;
 464:         store.toast(err.message, "error");
 465:       }
 466:     }
 467: 
 468:     function startCrop(e) {
 469:       if (cropTargetIdx.value === null || !cropImgRef.value) return;
 470:       const rect = cropImgRef.value.getBoundingClientRect();
 471:       cropBox.active = true;
 472:       cropBox.startX = e.clientX - rect.left;
 473:       cropBox.startY = e.clientY - rect.top;
 474:       cropBox.left = cropBox.startX;
 475:       cropBox.top = cropBox.startY;
 476:       cropBox.width = 0;
 477:       cropBox.height = 0;
 478:     }
 479: 
 480:     function moveCrop(e) {
 481:       if (!cropBox.active || !cropImgRef.value) return;
 482:       const rect = cropImgRef.value.getBoundingClientRect();
 483:       const curX = Math.max(0, Math.min(rect.width, e.clientX - rect.left));
 484:       const curY = Math.max(0, Math.min(rect.height, e.clientY - rect.top));
 485:       cropBox.left = Math.min(cropBox.startX, curX);
 486:       cropBox.top = Math.min(cropBox.startY, curY);
 487:       cropBox.width = Math.abs(curX - cropBox.startX);
 488:       cropBox.height = Math.abs(curY - cropBox.startY);
 489:     }
 490: 
 491:     async function endCrop() {
 492:       if (!cropBox.active || !cropImgRef.value) return;
 493:       cropBox.active = false;
 494:       if (cropBox.width < 12 || cropBox.height < 12) return;
 495:       const rect = cropImgRef.value.getBoundingClientRect();
 496:       const pageRel = reviewDraft.value.page_images[activePageIdx.value];
 497:       try {
 498:         const res = await api.post("/api/import/crop", {
 499:           page_image_path: pageRel,
 500:           x: cropBox.left / rect.width,
 501:           y: cropBox.top / rect.height,
 502:           w: cropBox.width / rect.width,
 503:           h: cropBox.height / rect.height,
 504:         });
 505:         const q = reviewDraft.value.questions[cropTargetIdx.value];
 506:         q.image_path = res.image_path;
 507:         q.is_snapshot = true;
 508:         cropTargetIdx.value = null;
 509:         store.toast(`Cropped image attached to Q${q.number}!`, "success");
 510:       } catch (err) {
 511:         store.toast(err.message, "error");
 512:       }
 513:     }
 514: 
 515:     function jumpToQuestion(qnum) {
 516:       document.getElementById("review-q-" + qnum)?.scrollIntoView({ behavior: "smooth", block: "center" });
 517:     }
 518: 
 519:     function syncPreviewPage(q) {
 520:       if (q.page_number && q.page_number >= 1) {
 521:         activePageIdx.value = Math.min(q.page_number - 1, Math.max(0, reviewDraft.value.page_images.length - 1));
 522:       }
 523:     }
 524: 
 525:     function addBlankQuestion() {
 526:       const qs = reviewDraft.value.questions;
 527:       const nextNum = qs.length ? qs[qs.length - 1].number + 1 : 1;
 528:       qs.push({
 529:         number: nextNum,
 530:         question_type: "single_correct",
 531:         text: "",
 532:         options: { A: "", B: "", C: "", D: "" },
 533:         correct_option: null,
 534:         subject: "General",
 535:         topic: "General",
 536:         confidence: 1.0,
 537:         low_confidence: false,
 538:       });
 539:     }
 540: 
 541:     function addSnapshotQuestion() {
 542:       const qs = reviewDraft.value.questions;
 543:       const nextNum = qs.length ? qs[qs.length - 1].number + 1 : 1;
 544:       qs.push({
 545:         number: nextNum,
 546:         question_type: "single_correct",
 547:         text: `Snapshot Question ${nextNum}`,
 548:         options: { A: "Option A", B: "Option B", C: "Option C", D: "Option D" },
 549:         correct_option: null,
 550:         image_path: reviewDraft.value.page_images[activePageIdx.value] || null,
 551:         is_snapshot: true,
 552:         subject: "General",
 553:         topic: "General",
 554:         confidence: 1.0,
 555:         low_confidence: false,
 556:       });
 557:       cropTargetIdx.value = qs.length - 1;
 558:       store.toast("Drag a rectangle on the PDF page to crop this question.", "info");
 559:     }
 560: 
 561:     function mergeWithNext(idx) {
 562:       const qs = reviewDraft.value.questions;
 563:       if (idx >= qs.length - 1) return;
 564:       qs[idx].text = (qs[idx].text + "\n" + qs[idx + 1].text).trim();
 565:       qs.splice(idx + 1, 1);
 566:     }
 567: 
 568:     function splitQuestion(idx) {
 569:       const qs = reviewDraft.value.questions;
 570:       const parts = qs[idx].text.split(/\n+/);
 571:       if (parts.length < 2) {
 572:         store.toast("Add a newline where you want to split the question.", "info");
 573:         return;
 574:       }
 575:       const mid = Math.ceil(parts.length / 2);
 576:       const secondText = parts.slice(mid).join("\n").trim();
 577:       qs[idx].text = parts.slice(0, mid).join("\n").trim();
 578:       qs.splice(idx + 1, 0, {
 579:         number: qs[idx].number + 1,
 580:         question_type: qs[idx].question_type || "single_correct",
 581:         text: secondText,
 582:         options: { A: "", B: "", C: "", D: "" },
 583:         correct_option: null,
 584:         subject: qs[idx].subject || "General",
 585:         topic: qs[idx].topic || "General",
 586:         confidence: 0.8,
 587:         low_confidence: false,
 588:       });
 589:     }
 590: 
 591:     function removeQuestion(idx) {
 592:       reviewDraft.value.questions.splice(idx, 1);
 593:     }
 594: 
 595:     async function publishExam() {
 596:       if (!reviewDraft.value || reviewDraft.value.questions.length === 0) return;
 597:       publishing.value = true;
 598:       try {
 599:         await api.post("/api/exams/publish", reviewDraft.value);
 600:         store.toast("Test published to your library!", "success");
 601:         reviewDraft.value = null;
 602:         await loadExams();
 603:       } catch (err) {
 604:         store.toast(err.message, "error");
 605:       } finally {
 606:         publishing.value = false;
 607:       }
 608:     }
 609: 
 610:     async function startExam(exam) {
 611:       try {
 612:         const res = await api.post(`/api/exams/${exam.id}/attempts`, {});
 613:         router.push(`/exam/${res.attempt_id}`);
 614:       } catch (err) {
 615:         store.toast(err.message, "error");
 616:       }
 617:     }
 618: 
 619:     async function deleteExam(examId) {
 620:       try {
 621:         await api.del(`/api/exams/${examId}`);
 622:         store.toast("Test moved to trash.", "info", async () => {
 623:           await api.post(`/api/exams/${examId}/restore`, {});
 624:           loadExams();
 625:         });
 626:         loadExams();
 627:       } catch (err) {
 628:         store.toast(err.message, "error");
 629:       }
 630:     }
 631: 
 632:     onMounted(loadExams);
 633: 
 634:     return {
 635:       examTypes,
 636:       activeType,
 637:       ocrLang,
 638:       activeTypeLabel,
 639:       exams,
 640:       loadingExams,
 641:       isDragging,
 642:       uploading,
 643:       uploadPct,
 644:       uploadStatusText,
 645:       publishing,
 646:       reviewDraft,
 647:       activePageIdx,
 648:       lowConfCount,
 649:       cropTargetIdx,
 650:       cropImgRef,
 651:       cropBox,
 652:       switchType,
 653:       onDropFile,
 654:       onFileSelected,
 655:       startCrop,
 656:       moveCrop,
 657:       endCrop,
 658:       jumpToQuestion,
 659:       syncPreviewPage,
 660:       addBlankQuestion,
 661:       addSnapshotQuestion,
 662:       mergeWithNext,
 663:       splitQuestion,
 664:       removeQuestion,
 665:       publishExam,
 666:       startExam,
 667:       deleteExam,
 668:     };
 669:   },
 670: };
```

### File: `templates/index.html` (367 lines)
```html
   1: <!DOCTYPE html>
   2: <html lang="en" data-bs-theme="light" data-accent="indigo">
   3: <head>
   4:   <meta charset="UTF-8" />
   5:   <meta name="viewport" content="width=device-width, initial-scale=1.0" />
   6:   <title>ExamForge — Smart Mock Test &amp; Error Analysis Platform</title>
   7:   <link rel="manifest" href="/manifest.json" />
   8:   <meta name="theme-color" content="#4f46e5" />
   9: 
  10:   <!-- Google Fonts: Outfit, Inter, Fira Code -->
  11:   <link rel="preconnect" href="https://fonts.googleapis.com" />
  12:   <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  13:   <link href="https://fonts.googleapis.com/css2?family=Fira+Code:wght@500;600;700&family=Inter:wght@400;500;600;700&family=Outfit:wght@500;600;700;800&display=swap" rel="stylesheet" />
  14: 
  15:   <!-- Bootstrap 5.3 & Bootstrap Icons -->
  16:   <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet" />
  17:   <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" rel="stylesheet" />
  18: 
  19:   <!-- KaTeX for Math Rendering -->
  20:   <link href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" rel="stylesheet" />
  21: 
  22:   <!-- Custom Design System -->
  23:   <link href="/static/css/styles.css" rel="stylesheet" />
  24: </head>
  25: <body>
  26:   {% raw %}
  27:   <div id="app" v-cloak>
  28:     <!-- Auth Gate (Sign In / Sign Up with Invite Code) -->
  29:     <div v-if="!store.authChecked" class="min-vh-100 d-flex align-items-center justify-content-center">
  30:       <div class="spinner-border text-primary" role="status"></div>
  31:     </div>
  32: 
  33:     <div v-else-if="!store.user" class="min-vh-100 d-flex align-items-center justify-content-center p-3">
  34:       <div class="ef-card shadow-lg" style="max-width: 420px; width: 100%;">
  35:         <div class="text-center mb-4">
  36:           <span class="ef-brand-icon mb-2" style="width: 48px; height: 48px; font-size: 1.4rem;"><i class="bi bi-mortarboard-fill"></i></span>
  37:           <h3 class="mb-1">ExamForge</h3>
  38:           <p class="text-muted small mb-0">Sign in or create an account with your invite code.</p>
  39:         </div>
  40: 
  41:         <div class="btn-group w-100 mb-3">
  42:           <button class="btn btn-sm" :class="authMode === 'login' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="authMode = 'login'; authError = ''">Sign In</button>
  43:           <button class="btn btn-sm" :class="authMode === 'register' ? 'btn-ef-primary' : 'btn-outline-secondary'" @click="authMode = 'register'; authError = ''">Sign Up</button>
  44:         </div>
  45: 
  46:         <div v-if="authError" class="alert alert-danger py-2 small">{{ authError }}</div>
  47: 
  48:         <form @submit.prevent="submitAuth" class="d-flex flex-column gap-3">
  49:           <div>
  50:             <label class="form-label small fw-semibold">Username</label>
  51:             <input type="text" class="form-control" v-model="authForm.username" required autocomplete="username" placeholder="e.g. priya" />
  52:           </div>
  53:           <div>
  54:             <label class="form-label small fw-semibold">Password</label>
  55:             <input type="password" class="form-control" v-model="authForm.password" required autocomplete="current-password" placeholder="At least 4 characters" />
  56:           </div>
  57:           <div v-if="authMode === 'register'">
  58:             <label class="form-label small fw-semibold">Invite Code</label>
  59:             <input type="text" class="form-control" v-model="authForm.invite_code" required placeholder="Ask your friend for the code" />
  60:           </div>
  61:           <button type="submit" class="btn btn-ef-primary w-100 py-2" :disabled="authLoading">
  62:             {{ authLoading ? 'Please wait...' : (authMode === 'register' ? 'Create Account' : 'Sign In') }}
  63:           </button>
  64:         </form>
  65:       </div>
  66:     </div>
  67: 
  68:     <template v-else>
  69:     <!-- Sticky Header -->
  70:     <header class="ef-header sticky-top" v-if="!isExamFocusMode">
  71:       <div class="container-fluid px-3 px-lg-4 d-flex align-items-center justify-content-between gap-3">
  72:         <div class="d-flex align-items-center gap-3">
  73:           <router-link to="/" class="ef-brand text-decoration-none d-flex align-items-center gap-2">
  74:             <span class="ef-brand-icon"><i class="bi bi-mortarboard-fill"></i></span>
  75:             <span>ExamForge</span>
  76:           </router-link>
  77:           <span class="badge ef-badge-subtle d-none d-md-inline-flex">Phase 1 · PDF Engine</span>
  78:         </div>
  79: 
  80:         <!-- Global Search -->
  81:         <div class="ef-search-wrap d-none d-md-flex align-items-center flex-grow-1" style="max-width: 420px;">
  82:           <i class="bi bi-search ef-search-icon"></i>
  83:           <input
  84:             type="search"
  85:             class="form-control form-control-sm ef-search-input"
  86:             placeholder="Search questions, topics, or notes... ( / )"
  87:             v-model="searchQuery"
  88:             @input="onSearchInput"
  89:             @focus="searchOpen = true"
  90:             aria-label="Global search"
  91:             ref="searchInputRef"
  92:           />
  93:           <div class="ef-search-dropdown shadow-lg" v-if="searchOpen && searchQuery.trim().length > 0">
  94:             <div class="d-flex justify-content-between align-items-center px-3 py-2 border-bottom">
  95:               <small class="text-muted fw-semibold">Search Results</small>
  96:               <button class="btn btn-sm btn-link p-0 text-decoration-none" @click="searchOpen = false">Close</button>
  97:             </div>
  98:             <div v-if="searchLoading" class="p-3 text-center text-muted small">Searching...</div>
  99:             <div v-else-if="searchResults.length === 0" class="p-3 text-center text-muted small">No matching questions or notes found.</div>
 100:             <div v-else class="ef-search-list">
 101:               <button
 102:                 v-for="item in searchResults"
 103:                 :key="item.question_id"
 104:                 class="ef-search-item text-start w-100"
 105:                 @click="openSearchResult(item)"
 106:               >
 107:                 <div class="d-flex justify-content-between align-items-center mb-1">
 108:                   <span class="badge ef-badge-accent">Q{{ item.number }} · {{ item.subject }}</span>
 109:                   <small class="text-muted">{{ item.exam_title }}</small>
 110:                 </div>
 111:                 <div class="small text-truncate">{{ item.text }}</div>
 112:                 <div v-if="item.note" class="small text-muted fst-italic text-truncate">Note: {{ item.note }}</div>
 113:               </button>
 114:             </div>
 115:           </div>
 116:         </div>
 117: 
 118:         <!-- Header Controls: Pomodoro, Accent Palette, Theme Toggle, Shortcuts -->
 119:         <div class="d-flex align-items-center gap-2">
 120:           <!-- Pomodoro Widget -->
 121:           <div class="ef-pomodoro d-none d-lg-flex align-items-center gap-2" title="Study Pomodoro Timer">
 122:             <button
 123:               class="btn btn-sm ef-icon-btn"
 124:               @click="store.togglePomodoro()"
 125:               :aria-label="store.pomodoro.running ? 'Pause Pomodoro' : 'Start Pomodoro'"
 126:             >
 127:               <i class="bi" :class="store.pomodoro.running ? 'bi-pause-fill text-warning' : 'bi-stopwatch'"></i>
 128:             </button>
 129:             <span class="ef-mono small fw-semibold">{{ store.pomodoroFormatted }}</span>
 130:             <button
 131:               v-if="store.pomodoro.running || store.pomodoro.secondsLeft !== store.pomodoro.totalSeconds"
 132:               class="btn btn-sm ef-icon-btn"
 133:               @click="store.resetPomodoro()"
 134:               title="Reset Pomodoro"
 135:             >
 136:               <i class="bi bi-arrow-counterclockwise"></i>
 137:             </button>
 138:           </div>
 139: 
 140:           <!-- Accent Palette Selector -->
 141:           <div class="dropdown">
 142:             <button
 143:               class="btn btn-sm ef-icon-btn dropdown-toggle"
 144:               type="button"
 145:               data-bs-toggle="dropdown"
 146:               aria-label="Select accent color"
 147:               title="Accent Palette"
 148:             >
 149:               <span class="ef-palette-dot" :data-palette="store.accent"></span>
 150:             </button>
 151:             <ul class="dropdown-menu dropdown-menu-end ef-dropdown-menu">
 152:               <li class="dropdown-header small">Accent Palette</li>
 153:               <li v-for="pal in ['indigo', 'emerald', 'purple', 'amber']" :key="pal">
 154:                 <button
 155:                   class="dropdown-item d-flex align-items-center gap-2 text-capitalize"
 156:                   :class="{ active: store.accent === pal }"
 157:                   @click="store.setAccent(pal)"
 158:                 >
 159:                   <span class="ef-palette-dot" :data-palette="pal"></span>
 160:                   <span>{{ pal }}</span>
 161:                 </button>
 162:               </li>
 163:             </ul>
 164:           </div>
 165: 
 166:           <!-- Theme Toggle -->
 167:           <button
 168:             class="btn btn-sm ef-icon-btn"
 169:             @click="store.toggleTheme()"
 170:             :aria-label="store.effectiveTheme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'"
 171:             title="Toggle Light / Dark Theme"
 172:           >
 173:             <i class="bi" :class="store.effectiveTheme === 'dark' ? 'bi-sun-fill text-warning' : 'bi-moon-stars-fill'"></i>
 174:           </button>
 175: 
 176:           <!-- Install App (PWA) -->
 177:           <button
 178:             v-if="store.installPrompt"
 179:             class="btn btn-sm ef-icon-btn"
 180:             @click="installPwa"
 181:             title="Install on Home Screen"
 182:           >
 183:             <i class="bi bi-phone me-1"></i><span class="d-none d-md-inline">Install</span>
 184:           </button>
 185: 
 186:           <!-- Keyboard Shortcuts Modal Trigger -->
 187:           <button
 188:             class="btn btn-sm ef-icon-btn d-none d-sm-inline-flex"
 189:             @click="shortcutsModalOpen = true"
 190:             aria-label="Keyboard shortcuts"
 191:             title="Keyboard Shortcuts (?)"
 192:           >
 193:             <i class="bi bi-keyboard"></i>
 194:           </button>
 195: 
 196:           <!-- Sign Out -->
 197:           <button class="btn btn-sm ef-icon-btn" @click="store.logout()" title="Sign Out">
 198:             <i class="bi bi-box-arrow-right"></i>
 199:           </button>
 200:         </div>
 201:       </div>
 202:     </header>
 203: 
 204:     <!-- Main Layout: Sidebar + Content -->
 205:     <div class="ef-shell" :class="{ 'ef-shell-focus': isExamFocusMode }">
 206:       <!-- Desktop Sidebar -->
 207:       <aside class="ef-sidebar d-none d-lg-flex flex-column justify-content-between" v-if="!isExamFocusMode">
 208:         <nav class="ef-nav-list" aria-label="Main navigation">
 209:           <router-link to="/" class="ef-nav-item" exact-active-class="active">
 210:             <i class="bi bi-grid-1x2-fill"></i>
 211:             <span>Dashboard</span>
 212:           </router-link>
 213:           <router-link to="/take-test" class="ef-nav-item" active-class="active">
 214:             <i class="bi bi-file-earmark-arrow-up-fill"></i>
 215:             <span>Take Test</span>
 216:           </router-link>
 217:           <router-link to="/solutions" class="ef-nav-item" active-class="active">
 218:             <i class="bi bi-check2-square"></i>
 219:             <span>Answers &amp; Solutions</span>
 220:           </router-link>
 221:           <router-link to="/errors" class="ef-nav-item" active-class="active">
 222:             <i class="bi bi-journal-x"></i>
 223:             <span>Error Analysis</span>
 224:           </router-link>
 225:           <router-link to="/help" class="ef-nav-item" active-class="active">
 226:             <i class="bi bi-question-circle"></i>
 227:             <span>How to Use</span>
 228:           </router-link>
 229:           <router-link to="/settings" class="ef-nav-item" active-class="active">
 230:             <i class="bi bi-sliders"></i>
 231:             <span>Settings</span>
 232:           </router-link>
 233:         </nav>
 234: 
 235:         <!-- Sidebar Study Streak Mini Card -->
 236:         <div class="ef-sidebar-footer">
 237:           <div class="ef-mini-goal-card">
 238:             <div class="d-flex justify-content-between align-items-center mb-1">
 239:               <span class="small fw-semibold"><i class="bi bi-fire text-warning me-1"></i>Study Streak</span>
 240:               <span class="badge ef-badge-accent">{{ store.streakDays }}d</span>
 241:             </div>
 242:             <div class="small text-muted">Press <kbd>?</kbd> for shortcuts</div>
 243:           </div>
 244:         </div>
 245:       </aside>
 246: 
 247:       <!-- Route Content -->
 248:       <main class="ef-main">
 249:         <router-view></router-view>
 250:       </main>
 251:     </div>
 252: 
 253:     <!-- Mobile Bottom Tab Bar -->
 254:     <nav class="ef-bottom-nav d-lg-none" v-if="!isExamFocusMode" aria-label="Mobile navigation">
 255:       <router-link to="/" class="ef-bottom-link" exact-active-class="active">
 256:         <i class="bi bi-grid-1x2-fill"></i>
 257:         <span>Dashboard</span>
 258:       </router-link>
 259:       <router-link to="/take-test" class="ef-bottom-link" active-class="active">
 260:         <i class="bi bi-play-circle-fill"></i>
 261:         <span>Tests</span>
 262:       </router-link>
 263:       <router-link to="/solutions" class="ef-bottom-link" active-class="active">
 264:         <i class="bi bi-check2-square"></i>
 265:         <span>Solutions</span>
 266:       </router-link>
 267:       <router-link to="/errors" class="ef-bottom-link" active-class="active">
 268:         <i class="bi bi-journal-x"></i>
 269:         <span>Errors</span>
 270:       </router-link>
 271:       <router-link to="/settings" class="ef-bottom-link" active-class="active">
 272:         <i class="bi bi-sliders"></i>
 273:         <span>Settings</span>
 274:       </router-link>
 275:     </nav>
 276: 
 277:     <!-- Toast Stack -->
 278:     <div class="ef-toast-container" aria-live="polite">
 279:       <div
 280:         v-for="toast in store.toasts"
 281:         :key="toast.id"
 282:         class="ef-toast shadow"
 283:         :class="'ef-toast-' + toast.type"
 284:       >
 285:         <i class="bi" :class="toast.icon"></i>
 286:         <span>{{ toast.message }}</span>
 287:         <button v-if="toast.undoFn" class="btn btn-sm btn-link p-0 fw-semibold text-decoration-none" @click="toast.undoFn(); store.dismissToast(toast.id)">Undo</button>
 288:         <button class="btn-close btn-close-sm ms-auto" @click="store.dismissToast(toast.id)" aria-label="Dismiss"></button>
 289:       </div>
 290:     </div>
 291: 
 292:     <!-- Keyboard Shortcuts Modal -->
 293:     <div class="ef-modal-backdrop" v-if="shortcutsModalOpen" @click.self="shortcutsModalOpen = false">
 294:       <div class="ef-modal-card shadow-lg">
 295:         <div class="d-flex justify-content-between align-items-center mb-3">
 296:           <h5 class="mb-0"><i class="bi bi-keyboard me-2"></i>Keyboard Shortcuts</h5>
 297:           <button class="btn-close" @click="shortcutsModalOpen = false" aria-label="Close"></button>
 298:         </div>
 299:         <div class="row g-3 small">
 300:           <div class="col-6">
 301:             <div class="fw-semibold mb-2 text-muted">Exam Runner</div>
 302:             <div class="d-flex justify-content-between py-1 border-bottom"><span>Select Option A–D</span><span><kbd>A</kbd> <kbd>B</kbd> <kbd>C</kbd> <kbd>D</kbd></span></div>
 303:             <div class="d-flex justify-content-between py-1 border-bottom"><span>Next Question</span><kbd>N</kbd></div>
 304:             <div class="d-flex justify-content-between py-1 border-bottom"><span>Previous Question</span><kbd>P</kbd></div>
 305:             <div class="d-flex justify-content-between py-1 border-bottom"><span>Mark for Review</span><kbd>M</kbd></div>
 306:             <div class="d-flex justify-content-between py-1"><span>Clear Response</span><kbd>C</kbd></div>
 307:           </div>
 308:           <div class="col-6">
 309:             <div class="fw-semibold mb-2 text-muted">Global</div>
 310:             <div class="d-flex justify-content-between py-1 border-bottom"><span>Focus Search</span><kbd>/</kbd></div>
 311:             <div class="d-flex justify-content-between py-1 border-bottom"><span>Show Shortcuts</span><kbd>?</kbd></div>
 312:             <div class="d-flex justify-content-between py-1"><span>Close Modal</span><kbd>Esc</kbd></div>
 313:           </div>
 314:         </div>
 315:       </div>
 316:     </div>
 317: 
 318:     <!-- 4-Step Welcome Onboarding Tour -->
 319:     <div class="ef-modal-backdrop" v-if="store.user && !store.user.onboarding_done">
 320:       <div class="ef-modal-card shadow-lg">
 321:         <div class="d-flex justify-content-between align-items-center mb-2">
 322:           <span class="badge ef-badge-accent">Welcome to ExamForge · Step {{ onboardingStep + 1 }} of 4</span>
 323:           <button class="btn btn-sm btn-link text-muted text-decoration-none" @click="finishOnboarding">Skip Tour</button>
 324:         </div>
 325:         <h4 class="mb-2">{{ onboardingSteps[onboardingStep].title }}</h4>
 326:         <p class="text-muted mb-4">{{ onboardingSteps[onboardingStep].text }}</p>
 327:         <div class="d-flex justify-content-between align-items-center">
 328:           <button class="btn btn-outline-secondary btn-sm" :disabled="onboardingStep === 0" @click="onboardingStep--">Back</button>
 329:           <button v-if="onboardingStep < 3" class="btn btn-ef-primary btn-sm" @click="onboardingStep++">Next</button>
 330:           <button v-else class="btn btn-success btn-sm fw-semibold" @click="finishOnboarding">Get Started!</button>
 331:         </div>
 332:       </div>
 333:     </div>
 334:     </template>
 335:   </div>
 336:   {% endraw %}
 337: 
 338:   <!-- CDN Libraries -->
 339:   <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
 340:   <script src="https://cdn.jsdelivr.net/npm/vue@3.4.38/dist/vue.global.prod.js"></script>
 341:   <script src="https://cdn.jsdelivr.net/npm/vue-router@4.4.3/dist/vue-router.global.prod.js"></script>
 342:   <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
 343:   <script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
 344:   <script src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
 345:   <script src="https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.3/dist/confetti.browser.min.js"></script>
 346:   <script src="https://cdn.jsdelivr.net/npm/dompurify@3.1.6/dist/purify.min.js"></script>
 347:   <script>
 348:     if ("serviceWorker" in navigator) {
 349:       navigator.serviceWorker.register("/sw.js").catch(() => {});
 350:     }
 351:   </script>
 352: 
 353:   <!-- App Scripts -->
 354:   <script src="/static/js/api.js"></script>
 355:   <script src="/static/js/store.js"></script>
 356:   <script src="/static/components/DashboardView.js"></script>
 357:   <script src="/static/components/TakeTestView.js"></script>
 358:   <script src="/static/components/ExamRunnerView.js"></script>
 359:   <script src="/static/components/SolutionsView.js"></script>
 360:   <script src="/static/components/ErrorNotebookView.js"></script>
 361:   <script src="/static/components/HelpView.js"></script>
 362:   <script src="/static/components/SettingsView.js"></script>
 363:   <script src="/static/js/router.js"></script>
 364:   <script src="/static/js/app.js"></script>
 365: </body>
 366: </html>
 367: 
```

### File: `tests/conftest.py` (62 lines)
```py
   1: """Pytest fixtures for ExamForge (multi-user authenticated + anonymous clients)."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import pytest
   6: 
   7: from app import create_app
   8: from models import db
   9: 
  10: 
  11: @pytest.fixture()
  12: def app(tmp_path):
  13:     db_file = tmp_path / "test.db"
  14:     upload_dir = tmp_path / "uploads"
  15:     cache_dir = tmp_path / "cache"
  16:     backup_dir = tmp_path / "backups"
  17:     for d in (upload_dir, cache_dir, backup_dir):
  18:         d.mkdir(parents=True, exist_ok=True)
  19: 
  20:     flask_app = create_app(
  21:         {
  22:             "TESTING": True,
  23:             "INVITE_CODE": "STUDY2026",
  24:             "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
  25:             "UPLOAD_FOLDER": str(upload_dir),
  26:             "CACHE_FOLDER": str(cache_dir),
  27:             "BACKUP_FOLDER": str(backup_dir),
  28:             "DB_FILE_PATH": str(db_file),
  29:         }
  30:     )
  31:     with flask_app.app_context():
  32:         db.create_all()
  33:     yield flask_app
  34:     with flask_app.app_context():
  35:         db.session.remove()
  36: 
  37: 
  38: @pytest.fixture()
  39: def anon_client(app):
  40:     return app.test_client()
  41: 
  42: 
  43: @pytest.fixture()
  44: def client(app):
  45:     """Authenticated client for single-user API/scoring tests."""
  46:     c = app.test_client()
  47:     res = c.post(
  48:         "/api/auth/register",
  49:         json={"username": "testuser", "password": "secret123", "invite_code": "STUDY2026"},
  50:     )
  51:     assert res.status_code == 201
  52:     # Remove seeded demo data for clean isolated assertions in existing tests
  53:     from models import Attempt, ErrorEntry, Exam, Note, Question, Response, db
  54:     with app.app_context():
  55:         ErrorEntry.query.delete()
  56:         Response.query.delete()
  57:         Attempt.query.delete()
  58:         Note.query.delete()
  59:         Question.query.delete()
  60:         Exam.query.delete()
  61:         db.session.commit()
  62:     return c
```

### File: `tests/test_corpus.py` (126 lines)
```py
   1: """10-PDF synthetic parser test corpus with golden-output assertions and accuracy logging."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import logging
   6: import fitz
   7: from PIL import Image, ImageDraw
   8: 
   9: from services.importers.pdf_importer import PdfImporter
  10: 
  11: logger = logging.getLogger("examforge.corpus")
  12: 
  13: 
  14: def _build_text_pdf(path, pages: list[list[tuple[int, int, str]]]) -> None:
  15:     doc = fitz.open()
  16:     for items in pages:
  17:         page = doc.new_page(width=595, height=842)
  18:         for x, y, txt in items:
  19:             page.insert_text((x, y), txt, fontsize=10)
  20:     doc.save(str(path))
  21:     doc.close()
  22: 
  23: 
  24: def _build_image_only_pdf(path, tmp_dir) -> None:
  25:     img_path = tmp_dir / "blank_scan.png"
  26:     im = Image.new("RGB", (600, 800), "white")
  27:     draw = ImageDraw.Draw(im)
  28:     draw.rectangle([40, 40, 560, 300], outline="black", width=3)
  29:     im.save(img_path)
  30: 
  31:     doc = fitz.open()
  32:     page = doc.new_page(width=595, height=842)
  33:     page.insert_image(fitz.Rect(30, 30, 565, 800), filename=str(img_path))
  34:     doc.save(str(path))
  35:     doc.close()
  36: 
  37: 
  38: def test_10_pdf_parser_corpus(tmp_path):
  39:     corpus = []
  40: 
  41:     # 1. Single column
  42:     p1 = tmp_path / "01_single_col.pdf"
  43:     _build_text_pdf(p1, [[(45, 50, "1. Unit of energy?"), (45, 68, "A) Joule"), (45, 84, "B) Watt"), (45, 100, "C) Volt"), (45, 116, "D) Ohm")]])
  44:     corpus.append(("01_single_col", p1, 1, "single_correct"))
  45: 
  46:     # 2. Two-column layout
  47:     p2 = tmp_path / "02_two_col.pdf"
  48:     _build_text_pdf(
  49:         p2,
  50:         [[
  51:             (40, 50, "1. Left col Q1?"), (40, 66, "A) One"), (40, 82, "B) Two"), (40, 98, "C) Three"), (40, 114, "D) Four"),
  52:             (320, 50, "2. Right col Q2?"), (320, 66, "A) Red"), (320, 82, "B) Blue"), (320, 98, "C) Green"), (320, 114, "D) Yellow"),
  53:         ]],
  54:     )
  55:     corpus.append(("02_two_col", p2, 2, "single_correct"))
  56: 
  57:     # 3. Options in a single row
  58:     p3 = tmp_path / "03_row_opts.pdf"
  59:     _build_text_pdf(p3, [[(45, 50, "1. Value of 5 * 5?"), (45, 68, "a. 10   b. 20   c. 25   d. 30")]])
  60:     corpus.append(("03_row_opts", p3, 1, "single_correct"))
  61: 
  62:     # 4. Passage-based
  63:     p4 = tmp_path / "04_passage.pdf"
  64:     _build_text_pdf(
  65:         p4,
  66:         [[
  67:             (45, 50, "Passage (Q. 1-2): Water boils at 100 C at 1 atm."),
  68:             (45, 72, "1. Boiling point of water?"), (45, 88, "A) 0 C  B) 50 C  C) 100 C  D) 200 C"),
  69:             (45, 110, "2. Pressure assumed?"), (45, 126, "A) 1 atm  B) 2 atm  C) 5 atm  D) 10 atm"),
  70:         ]],
  71:     )
  72:     corpus.append(("04_passage", p4, 2, "passage"))
  73: 
  74:     # 5. Math-heavy (auto-snapshot attachment)
  75:     p5 = tmp_path / "05_math_heavy.pdf"
  76:     _build_text_pdf(p5, [[(45, 50, "1. Evaluate ∫∑√∞±×÷≠≤≥ x dx."), (45, 68, "A) 1  B) 2  C) 3  D) 4")]])
  77:     corpus.append(("05_math_heavy", p5, 1, "single_correct"))
  78: 
  79:     # 6. Assertion-Reason
  80:     p6 = tmp_path / "06_assertion_reason.pdf"
  81:     _build_text_pdf(
  82:         p6,
  83:         [[
  84:             (45, 50, "1. Assertion (A): Metals conduct electricity. Reason (R): They have free electrons."),
  85:             (45, 68, "A) Both true  B) Both false  C) A true R false  D) A false R true"),
  86:         ]],
  87:     )
  88:     corpus.append(("06_assertion_reason", p6, 1, "assertion_reason"))
  89: 
  90:     # 7. True / False
  91:     p7 = tmp_path / "07_true_false.pdf"
  92:     _build_text_pdf(p7, [[(45, 50, "1. True or False: The Earth orbits the Sun."), (45, 68, "A) True  B) False  C) N/A  D) Unknown")]])
  93:     corpus.append(("07_true_false", p7, 1, "true_false"))
  94: 
  95:     # 8. Fill in the blank
  96:     p8 = tmp_path / "08_fill_blank.pdf"
  97:     _build_text_pdf(p8, [[(45, 50, "1. The chemical formula for water is ____."), (45, 68, "A) H2O  B) CO2  C) NaCl  D) O2")]])
  98:     corpus.append(("08_fill_blank", p8, 1, "fill_blank"))
  99: 
 100:     # 9. Numerical question
 101:     p9 = tmp_path / "09_numerical.pdf"
 102:     _build_text_pdf(p9, [[(45, 50, "1. Numerical value of 12 + 30 is equal to what integer?")]])
 103:     corpus.append(("09_numerical", p9, 1, "numerical"))
 104: 
 105:     # 10. Snapshot-only (0 text -> Snapshot Mode fallback)
 106:     p10 = tmp_path / "10_snapshot_only.pdf"
 107:     _build_image_only_pdf(p10, tmp_path)
 108:     corpus.append(("10_snapshot_only", p10, 1, "single_correct"))
 109: 
 110:     total_expected = 0
 111:     total_detected = 0
 112:     for name, pdf_path, expected_cnt, expected_type in corpus:
 113:         imp = PdfImporter(upload_dir=tmp_path, job_id=name)
 114:         qs = imp.parse(pdf_path)
 115:         total_expected += expected_cnt
 116:         total_detected += len(qs)
 117:         assert len(qs) == expected_cnt, f"{name}: expected {expected_cnt}, got {len(qs)}"
 118:         assert qs[0]["question_type"] == expected_type, f"{name}: expected {expected_type}, got {qs[0]['question_type']}"
 119:         if name == "10_snapshot_only":
 120:             assert qs[0]["is_snapshot"] is True
 121:             assert qs[0]["image_path"] is not None
 122: 
 123:     accuracy = (total_detected / total_expected) * 100.0
 124:     logger.info("Corpus parse accuracy: %.1f%% (%d/%d)", accuracy, total_detected, total_expected)
 125:     assert accuracy == 100.0
 126: 
```

### File: `tests/test_full_api_coverage.py` (174 lines)
```py
   1: """Comprehensive API endpoint coverage tests for ExamForge."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import fitz
   6: 
   7: 
   8: def _make_pdf_bytes(tmp_path, name: str, text: str) -> str:
   9:     p = tmp_path / name
  10:     doc = fitz.open()
  11:     page = doc.new_page()
  12:     y = 50
  13:     for line in text.splitlines():
  14:         page.insert_text((45, y), line, fontsize=11)
  15:         y += 16
  16:     doc.save(str(p))
  17:     doc.close()
  18:     return str(p)
  19: 
  20: 
  21: def test_full_api_lifecycle_and_endpoints(client, tmp_path):
  22:     # 1. Settings GET & PUT
  23:     s_get = client.get("/api/settings")
  24:     assert s_get.status_code == 200
  25:     s_put = client.put("/api/settings", json={"daily_goal_questions": "40", "theme": "dark"})
  26:     assert s_put.status_code == 200
  27:     assert s_put.get_json()["settings"]["daily_goal_questions"] == "40"
  28: 
  29:     # 2. PDF Import via POST /api/import
  30:     q_pdf = _make_pdf_bytes(
  31:         tmp_path,
  32:         "quiz.pdf",
  33:         "1. Speed of sound in air?\nA) 343 m/s\nB) 100 m/s\nC) 500 m/s\nD) 1000 m/s\n"
  34:         "2. Chemical symbol for Gold?\nA) Ag\nB) Au\nC) Fe\nD) Cu",
  35:     )
  36:     with open(q_pdf, "rb") as fh:
  37:         imp_res = client.post(
  38:             "/api/import",
  39:             data={"source": "pdf", "exam_type": "2h", "file": (fh, "quiz.pdf")},
  40:             content_type="multipart/form-data",
  41:         )
  42:     assert imp_res.status_code == 200
  43:     imp_data = imp_res.get_json()
  44:     assert len(imp_data["questions"]) == 2
  45:     assert len(imp_data["page_images"]) == 1
  46: 
  47:     # 3. Publish Exam & Exams CRUD (GET list, GET single, PATCH)
  48:     pub_res = client.post(
  49:         "/api/exams/publish",
  50:         json={
  51:             "title": "API Coverage 2h Test",
  52:             "type": "2h",
  53:             "duration_min": 120,
  54:             "marks_correct": 4.0,
  55:             "marks_negative": 1.0,
  56:             "questions": imp_data["questions"],
  57:         },
  58:     )
  59:     assert pub_res.status_code == 201
  60:     exam = pub_res.get_json()["exam"]
  61:     exam_id = exam["id"]
  62:     qs = exam["questions"]
  63: 
  64:     list_res = client.get("/api/exams?type=2h")
  65:     assert list_res.status_code == 200
  66:     assert any(e["id"] == exam_id for e in list_res.get_json()["exams"])
  67: 
  68:     get_res = client.get(f"/api/exams/{exam_id}")
  69:     assert get_res.status_code == 200
  70:     assert get_res.get_json()["exam"]["title"] == "API Coverage 2h Test"
  71: 
  72:     patch_res = client.patch(f"/api/exams/{exam_id}", json={"title": "Renamed 2h Test"})
  73:     assert patch_res.status_code == 200
  74:     assert patch_res.get_json()["exam"]["title"] == "Renamed 2h Test"
  75: 
  76:     # 4. Start Attempt, Resume Attempt, Autosave, Submit
  77:     start1 = client.post(f"/api/exams/{exam_id}/attempts", json={}).get_json()
  78:     assert start1["resumed"] is False
  79:     att_id = start1["attempt_id"]
  80: 
  81:     start2 = client.post(f"/api/exams/{exam_id}/attempts", json={}).get_json()
  82:     assert start2["resumed"] is True
  83:     assert start2["attempt_id"] == att_id
  84: 
  85:     auto_res = client.post(
  86:         f"/api/attempts/{att_id}/autosave",
  87:         json={
  88:             "remaining_sec": 7100,
  89:             "time_spent_sec": 100,
  90:             "tab_switches": 1,
  91:             "responses": [
  92:                 {"question_id": qs[0]["id"], "chosen_option": "A", "marked": True, "status": "answered_marked", "time_spent_sec": 45},
  93:                 {"question_id": qs[1]["id"], "chosen_option": "A", "marked": False, "status": "answered", "time_spent_sec": 55},
  94:             ],
  95:         },
  96:     )
  97:     assert auto_res.status_code == 200
  98:     assert auto_res.get_json()["saved"] is True
  99: 
 100:     sub_res = client.post(f"/api/attempts/{att_id}/submit", json={})
 101:     assert sub_res.status_code == 200
 102: 
 103:     # List attempts
 104:     atts_res = client.get("/api/attempts")
 105:     assert atts_res.status_code == 200
 106:     assert any(a["id"] == att_id for a in atts_res.get_json()["attempts"])
 107: 
 108:     # 5. Upload Answer Key PDF & Solutions PDF
 109:     ak_pdf = _make_pdf_bytes(tmp_path, "ak.pdf", "1. A\n2. B")
 110:     with open(ak_pdf, "rb") as fh:
 111:         ak_res = client.post(
 112:             f"/api/exams/{exam_id}/answer-key",
 113:             data={"file": (fh, "ak.pdf")},
 114:             content_type="multipart/form-data",
 115:         )
 116:     assert ak_res.status_code == 200
 117:     assert ak_res.get_json()["updated_questions"] == 2
 118: 
 119:     sol_pdf = _make_pdf_bytes(tmp_path, "sol.pdf", "Solution 1: 343 m/s at 20C.\nSolution 2: Au is gold.")
 120:     with open(sol_pdf, "rb") as fh:
 121:         sol_res = client.post(
 122:             f"/api/exams/{exam_id}/solutions",
 123:             data={"file": (fh, "sol.pdf")},
 124:             content_type="multipart/form-data",
 125:         )
 126:     assert sol_res.status_code == 200
 127:     assert sol_res.get_json()["mapped_count"] == 2
 128: 
 129:     # 6. Question PATCH (note, star, subject/topic) & Global Search
 130:     q_patch = client.patch(
 131:         f"/api/questions/{qs[1]['id']}",
 132:         json={"starred": True, "note": "Remember Au = Aurum", "subject": "Chemistry", "topic": "Elements"},
 133:     )
 134:     assert q_patch.status_code == 200
 135:     assert q_patch.get_json()["question"]["starred"] is True
 136: 
 137:     search_res = client.get("/api/search?q=Aurum")
 138:     assert search_res.status_code == 200
 139:     assert len(search_res.get_json()["results"]) == 1
 140: 
 141:     # 7. Analytics Summary & Deep Attempt Analysis
 142:     sum_res = client.get("/api/analytics/summary?type=2h")
 143:     assert sum_res.status_code == 200
 144:     assert sum_res.get_json()["hero"]["tests_taken"] == 1
 145: 
 146:     deep_res = client.get(f"/api/analytics/attempt/{att_id}")
 147:     assert deep_res.status_code == 200
 148:     assert len(deep_res.get_json()["questions"]) == 2
 149: 
 150:     # 8. Error Notebook filtering & PATCH
 151:     err_list = client.get("/api/errors?type=2h").get_json()["errors"]
 152:     assert len(err_list) == 1
 153:     err_id = err_list[0]["id"]
 154:     err_patch = client.patch(
 155:         f"/api/errors/{err_id}",
 156:         json={"reason_tag": "Silly mistake", "status": "Revised", "note": "Confused Ag and Au"},
 157:     )
 158:     assert err_patch.status_code == 200
 159:     assert err_patch.get_json()["error_entry"]["reason_tag"] == "Silly mistake"
 160: 
 161:     # 9. Backup Export & Import
 162:     exp_res = client.get("/api/backup/export")
 163:     assert exp_res.status_code == 200
 164:     backup_json = exp_res.get_json()
 165:     assert len(backup_json["exams"]) >= 1
 166: 
 167:     imp_bkp = client.post("/api/backup/import", json=backup_json)
 168:     assert imp_bkp.status_code == 200
 169:     assert imp_bkp.get_json()["imported_exams"] >= 1
 170: 
 171:     # 10. Delete Exam
 172:     del_res = client.delete(f"/api/exams/{exam_id}")
 173:     assert del_res.status_code == 200
 174:     assert del_res.get_json()["deleted"] is True
```

### File: `tests/test_multiuser_and_security.py` (120 lines)
```py
   1: """Tests for multi-user auth, invite codes, admin actions, storage limits, and data isolation."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import fitz
   6: from models import User
   7: 
   8: 
   9: def _make_pdf(path, text="1. Sample?\nA) 1  B) 2  C) 3  D) 4"):
  10:     doc = fitz.open()
  11:     p = doc.new_page()
  12:     p.insert_text((45, 50), text, fontsize=11)
  13:     doc.save(str(path))
  14:     doc.close()
  15: 
  16: 
  17: def test_invite_code_auth_bcrypt_and_admin_role(app, anon_client):
  18:     # Unauthenticated access is blocked
  19:     assert anon_client.get("/api/exams").status_code == 401
  20: 
  21:     # Wrong invite code rejected
  22:     bad = anon_client.post(
  23:         "/api/auth/register",
  24:         json={"username": "alice", "password": "pw1234", "invite_code": "WRONG"},
  25:     )
  26:     assert bad.status_code == 403
  27: 
  28:     # First valid user becomes admin; password hashed with bcrypt
  29:     ok1 = anon_client.post(
  30:         "/api/auth/register",
  31:         json={"username": "alice", "password": "pw1234", "invite_code": "STUDY2026"},
  32:     )
  33:     assert ok1.status_code == 201
  34:     assert ok1.get_json()["user"]["is_admin"] is True
  35: 
  36:     with app.app_context():
  37:         u = User.query.filter_by(username="alice").first()
  38:         assert u.password_hash != "pw1234"
  39:         assert u.password_hash.startswith("$2")
  40: 
  41:     # Admin regenerates invite code
  42:     regen = anon_client.post("/api/admin/invite-code/regenerate", json={})
  43:     assert regen.status_code == 200
  44:     new_code = regen.get_json()["invite_code"]
  45:     assert new_code != "STUDY2026"
  46: 
  47:     # Old code no longer works for second user
  48:     c2 = app.test_client()
  49:     old_attempt = c2.post(
  50:         "/api/auth/register",
  51:         json={"username": "priya", "password": "pw5678", "invite_code": "STUDY2026"},
  52:     )
  53:     assert old_attempt.status_code == 403
  54: 
  55:     # New code works; second user is NOT admin
  56:     ok2 = c2.post(
  57:         "/api/auth/register",
  58:         json={"username": "priya", "password": "pw5678", "invite_code": new_code},
  59:     )
  60:     assert ok2.status_code == 201
  61:     assert ok2.get_json()["user"]["is_admin"] is False
  62:     assert c2.get("/api/admin/users").status_code == 403
  63: 
  64:     # Admin can reset Priya's password and Priya can log in with the temp password
  65:     priya_id = ok2.get_json()["user"]["id"]
  66:     reset = anon_client.post(f"/api/admin/users/{priya_id}/reset-password", json={})
  67:     assert reset.status_code == 200
  68:     temp_pw = reset.get_json()["temporary_password"]
  69: 
  70:     c2.post("/api/auth/logout", json={})
  71:     login_ok = c2.post("/api/auth/login", json={"username": "priya", "password": temp_pw})
  72:     assert login_ok.status_code == 200
  73: 
  74: 
  75: def test_strict_per_user_data_isolation_two_users(app):
  76:     client_a = app.test_client()
  77:     client_b = app.test_client()
  78: 
  79:     client_a.post("/api/auth/register", json={"username": "user_a", "password": "passA1", "invite_code": "STUDY2026"})
  80:     client_b.post("/api/auth/register", json={"username": "user_b", "password": "passB1", "invite_code": "STUDY2026"})
  81: 
  82:     # User A creates an exam and takes an attempt
  83:     pub = client_a.post(
  84:         "/api/exams/publish",
  85:         json={
  86:             "title": "Alice Secret Mock",
  87:             "type": "1h",
  88:             "questions": [
  89:                 {"number": 1, "text": "Secret Q?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_option": "B"}
  90:             ],
  91:         },
  92:     ).get_json()["exam"]
  93:     a_exam_id = pub["id"]
  94:     a_q_id = pub["questions"][0]["id"]
  95:     a_att_id = client_a.post(f"/api/exams/{a_exam_id}/attempts", json={}).get_json()["attempt_id"]
  96:     client_a.post(f"/api/attempts/{a_att_id}/submit", json={"responses": [{"question_id": a_q_id, "chosen_option": "A", "status": "answered"}]})
  97: 
  98:     # User B cannot see, edit, delete, or search User A's data
  99:     b_exams = client_b.get("/api/exams").get_json()["exams"]
 100:     assert all(e["id"] != a_exam_id for e in b_exams)
 101:     assert client_b.get(f"/api/exams/{a_exam_id}").status_code == 404
 102:     assert client_b.patch(f"/api/exams/{a_exam_id}", json={"title": "Hacked"}).status_code == 404
 103:     assert client_b.delete(f"/api/exams/{a_exam_id}").status_code == 404
 104:     assert client_b.get(f"/api/attempts/{a_att_id}").status_code == 404
 105:     assert client_b.patch(f"/api/questions/{a_q_id}", json={"note": "Hacked"}).status_code == 404
 106:     assert client_b.get("/api/search?q=Secret").get_json()["results"] == []
 107: 
 108: 
 109: def test_per_user_storage_limit_enforced(app, tmp_path):
 110:     app.config["STORAGE_QUOTA_BYTES"] = 500  # tiny quota for test
 111:     c = app.test_client()
 112:     c.post("/api/auth/register", json={"username": "quotagirl", "password": "pw1234", "invite_code": "STUDY2026"})
 113: 
 114:     pdf_path = tmp_path / "over_quota.pdf"
 115:     _make_pdf(pdf_path)
 116:     with open(pdf_path, "rb") as fh:
 117:         res = c.post("/api/import", data={"source": "pdf", "file": (fh, "over_quota.pdf")}, content_type="multipart/form-data")
 118:     assert res.status_code == 413
 119:     assert "storage limit" in res.get_json()["error"].lower()
 120: 
```

### File: `tests/test_pdf_importer.py` (139 lines)
```py
   1: """Tests for PdfImporter and BaseImporter interface."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import fitz
   6: import pytest
   7: 
   8: from services.importers import BaseImporter, PdfImporter, get_importer
   9: 
  10: 
  11: def _make_pdf(path, pages_text: list[str]) -> None:
  12:     doc = fitz.open()
  13:     for txt in pages_text:
  14:         page = doc.new_page(width=595, height=842)
  15:         y = 50
  16:         for line in txt.splitlines():
  17:             page.insert_text((45, y), line, fontsize=11)
  18:             y += 16
  19:     doc.save(str(path))
  20:     doc.close()
  21: 
  22: 
  23: def test_importer_registry_phase1():
  24:     imp = get_importer("pdf")
  25:     assert isinstance(imp, BaseImporter)
  26:     with pytest.raises(ValueError, match="Phase 1"):
  27:         get_importer("markdown")
  28: 
  29: 
  30: def test_parse_multiple_question_and_option_formats(tmp_path):
  31:     pdf_path = tmp_path / "multi_format.pdf"
  32:     text = """ExamForge Header
  33: 1. What is the SI unit of force?
  34: A) Joule
  35: B) Newton
  36: C) Watt
  37: D) Pascal
  38: 
  39: Q2. Which gas is most abundant in Earth's atmosphere?
  40: (a) Oxygen
  41: (b) Carbon dioxide
  42: (c) Nitrogen
  43: (d) Argon
  44: 
  45: (3) Evaluate 2 + 3 * 4.
  46: a. 14   b. 20   c. 24   d. 10
  47: 
  48: Question 4: Which planet is closest to the Sun?
  49: 1) Venus
  50: 2) Mars
  51: 3) Mercury
  52: 4) Earth
  53: Page 1"""
  54:     _make_pdf(pdf_path, [text])
  55: 
  56:     imp = PdfImporter(upload_dir=tmp_path)
  57:     qs = imp.parse(pdf_path)
  58: 
  59:     assert len(qs) == 4
  60:     assert qs[0]["number"] == 1 and qs[0]["options"]["B"] == "Newton"
  61:     assert qs[1]["number"] == 2 and qs[1]["options"]["C"] == "Nitrogen"
  62:     assert qs[2]["number"] == 3 and qs[2]["options"]["A"] == "14" and qs[2]["options"]["D"] == "10"
  63:     assert qs[3]["number"] == 4 and qs[3]["options"]["C"] == "Mercury"
  64:     assert all(q["confidence"] >= 0.75 for q in qs)
  65: 
  66: 
  67: def test_shared_passage_and_header_stripping(tmp_path):
  68:     pdf_path = tmp_path / "passage.pdf"
  69:     p1 = """Mock Test Series 2026
  70: Passage (Q. 1-2): A train travels at a constant speed of 60 km/h.
  71: 1. How far does it travel in 2 hours?
  72: A) 60 km
  73: B) 120 km
  74: C) 180 km
  75: D) 90 km
  76: - 1 -"""
  77:     p2 = """Mock Test Series 2026
  78: 2. How long does it take to cover 30 km?
  79: A) 15 min
  80: B) 30 min
  81: C) 45 min
  82: D) 60 min
  83: - 2 -"""
  84:     _make_pdf(pdf_path, [p1, p2])
  85: 
  86:     imp = PdfImporter(upload_dir=tmp_path)
  87:     qs = imp.parse(pdf_path)
  88:     assert len(qs) == 2
  89:     assert "60 km/h" in qs[0]["text"]
  90:     assert "60 km/h" in qs[1]["text"]
  91:     assert "Mock Test Series" not in qs[0]["text"]
  92: 
  93: 
  94: def test_inline_answer_key_and_low_confidence(tmp_path):
  95:     pdf_path = tmp_path / "with_key.pdf"
  96:     text = """1. Capital of France?
  97: A) Berlin
  98: B) Madrid
  99: C) Paris
 100: D) Rome
 101: 
 102: 2. Incomplete?
 103: A) Yes
 104: B) No
 105: 
 106: Answer Key
 107: 1. C
 108: 2. A"""
 109:     _make_pdf(pdf_path, [text])
 110: 
 111:     imp = PdfImporter(upload_dir=tmp_path)
 112:     qs = imp.parse(pdf_path)
 113:     assert len(qs) == 2
 114:     assert qs[0]["correct_option"] == "C"
 115:     assert qs[1]["correct_option"] == "A"
 116:     assert qs[1]["low_confidence"] is True
 117:     assert qs[1]["confidence"] < 0.75
 118: 
 119: 
 120: def test_standalone_answer_key_and_solutions_pdf(tmp_path):
 121:     ak_path = tmp_path / "key.pdf"
 122:     _make_pdf(ak_path, ["1. B  2. D  3. A"])
 123:     answers = PdfImporter.parse_answer_key_pdf(ak_path)
 124:     assert answers == {1: "B", 2: "D", 3: "A"}
 125: 
 126:     sol_path = tmp_path / "solutions.pdf"
 127:     _make_pdf(sol_path, ["Solution 1: Force equals mass times acceleration.\nSol. 2: Kinetic energy is 0.5*m*v^2."])
 128:     parsed = PdfImporter.parse_solutions_pdf(sol_path, upload_dir=tmp_path)
 129:     assert "mass times acceleration" in parsed["solutions"][1]
 130:     assert "0.5*m*v^2" in parsed["solutions"][2]
 131: 
 132: 
 133: def test_reject_non_pdf_upload(tmp_path):
 134:     bad_file = tmp_path / "notes.txt"
 135:     bad_file.write_text("not a pdf")
 136:     imp = PdfImporter()
 137:     with pytest.raises(ValueError, match="Only PDF files"):
 138:         imp.parse(bad_file)
 139: 
```

### File: `tests/test_scoring_and_api.py` (160 lines)
```py
   1: """Tests for exam publishing, scoring, negative marking, error notebook, and retry flow."""
   2: 
   3: from __future__ import annotations
   4: 
   5: from models import ErrorEntry
   6: 
   7: 
   8: def _publish_sample_exam(client, marks_correct=4.0, marks_negative=1.0, with_key=True):
   9:     payload = {
  10:         "title": "Pytest Physics Mock",
  11:         "type": "1h",
  12:         "duration_min": 60,
  13:         "marks_correct": marks_correct,
  14:         "marks_negative": marks_negative,
  15:         "questions": [
  16:             {
  17:                 "number": 1,
  18:                 "text": "Unit of power?",
  19:                 "options": {"A": "Joule", "B": "Watt", "C": "Newton", "D": "Volt"},
  20:                 "correct_option": "B" if with_key else None,
  21:                 "subject": "Physics",
  22:                 "topic": "Work & Energy",
  23:             },
  24:             {
  25:                 "number": 2,
  26:                 "text": "Unit of charge?",
  27:                 "options": {"A": "Coulomb", "B": "Ampere", "C": "Ohm", "D": "Tesla"},
  28:                 "correct_option": "A" if with_key else None,
  29:                 "subject": "Physics",
  30:                 "topic": "Electrostatics",
  31:             },
  32:             {
  33:                 "number": 3,
  34:                 "text": "Speed of light in vacuum?",
  35:                 "options": {"A": "3e6 m/s", "B": "3e7 m/s", "C": "3e8 m/s", "D": "3e9 m/s"},
  36:                 "correct_option": "C" if with_key else None,
  37:                 "subject": "Physics",
  38:                 "topic": "Optics",
  39:             },
  40:         ],
  41:     }
  42:     res = client.post("/api/exams/publish", json=payload)
  43:     assert res.status_code == 201
  44:     return res.get_json()["exam"]
  45: 
  46: 
  47: def test_scoring_negative_marking_and_auto_error_push(client, app):
  48:     exam = _publish_sample_exam(client, marks_correct=4.0, marks_negative=1.0, with_key=True)
  49:     qs = exam["questions"]
  50: 
  51:     start_res = client.post(f"/api/exams/{exam['id']}/attempts", json={})
  52:     assert start_res.status_code == 201
  53:     attempt_id = start_res.get_json()["attempt_id"]
  54: 
  55:     # Q1 correct (+4), Q2 wrong (-1), Q3 skipped (0) -> total = 3.0
  56:     submit_res = client.post(
  57:         f"/api/attempts/{attempt_id}/submit",
  58:         json={
  59:             "remaining_sec": 3000,
  60:             "time_spent_sec": 600,
  61:             "responses": [
  62:                 {"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered", "time_spent_sec": 30},
  63:                 {"question_id": qs[1]["id"], "chosen_option": "C", "status": "answered", "time_spent_sec": 45},
  64:                 {"question_id": qs[2]["id"], "chosen_option": None, "status": "not_answered", "time_spent_sec": 15},
  65:             ],
  66:         },
  67:     )
  68:     assert submit_res.status_code == 200
  69:     data = submit_res.get_json()
  70:     assert data["attempt"]["score"] == 3.0
  71:     assert data["attempt"]["correct_count"] == 1
  72:     assert data["attempt"]["wrong_count"] == 1
  73:     assert data["attempt"]["skipped_count"] == 1
  74:     assert data["is_personal_best"] is True
  75: 
  76:     # Q2 and Q3 should be pushed to ErrorEntry
  77:     err_res = client.get("/api/errors?type=1h")
  78:     errors = err_res.get_json()["errors"]
  79:     assert len(errors) == 2
  80: 
  81: 
  82: def test_rescore_when_answer_key_applied_later(client):
  83:     exam = _publish_sample_exam(client, marks_correct=4.0, marks_negative=0.0, with_key=False)
  84:     qs = exam["questions"]
  85: 
  86:     attempt_id = client.post(f"/api/exams/{exam['id']}/attempts", json={}).get_json()["attempt_id"]
  87:     sub = client.post(
  88:         f"/api/attempts/{attempt_id}/submit",
  89:         json={
  90:             "responses": [
  91:                 {"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered"},
  92:                 {"question_id": qs[1]["id"], "chosen_option": "A", "status": "answered"},
  93:                 {"question_id": qs[2]["id"], "chosen_option": "D", "status": "answered"},
  94:             ]
  95:         },
  96:     ).get_json()
  97:     assert sub["has_answer_key"] is False
  98:     assert sub["attempt"]["score"] == 0.0
  99: 
 100:     # Now apply manual answer key
 101:     ak_res = client.post(
 102:         f"/api/exams/{exam['id']}/answer-key",
 103:         json={"answers": {"1": "B", "2": "A", "3": "C"}},
 104:     )
 105:     assert ak_res.status_code == 200
 106:     assert ak_res.get_json()["updated_questions"] == 3
 107: 
 108:     updated_att = client.get(f"/api/attempts/{attempt_id}").get_json()["attempt"]
 109:     assert updated_att["score"] == 8.0
 110:     assert updated_att["correct_count"] == 2
 111:     assert updated_att["wrong_count"] == 1
 112: 
 113: 
 114: def test_error_retry_advances_mastery(client, app):
 115:     exam = _publish_sample_exam(client, marks_correct=4.0, marks_negative=0.0, with_key=True)
 116:     qs = exam["questions"]
 117: 
 118:     att1 = client.post(f"/api/exams/{exam['id']}/attempts", json={}).get_json()["attempt_id"]
 119:     client.post(
 120:         f"/api/attempts/{att1}/submit",
 121:         json={
 122:             "responses": [
 123:                 {"question_id": qs[0]["id"], "chosen_option": "A", "status": "answered"},
 124:                 {"question_id": qs[1]["id"], "chosen_option": "A", "status": "answered"},
 125:                 {"question_id": qs[2]["id"], "chosen_option": "C", "status": "answered"},
 126:             ]
 127:         },
 128:     )
 129: 
 130:     errors = client.get("/api/errors").get_json()["errors"]
 131:     assert len(errors) == 1
 132:     assert errors[0]["status"] == "Unresolved"
 133: 
 134:     # Launch retry quiz and answer correctly
 135:     retry = client.post("/api/errors/retry", json={"error_ids": [errors[0]["id"]]}).get_json()
 136:     retry_att_id = retry["attempt_id"]
 137:     client.post(
 138:         f"/api/attempts/{retry_att_id}/submit",
 139:         json={"responses": [{"question_id": qs[0]["id"], "chosen_option": "B", "status": "answered"}]},
 140:     )
 141: 
 142:     errors_after = client.get("/api/errors").get_json()["errors"]
 143:     assert errors_after[0]["status"] == "Revised"
 144:     assert errors_after[0]["times_retried"] == 1
 145: 
 146: 
 147: def test_import_endpoint_rejects_markdown_in_phase1(client):
 148:     res = client.post("/api/import", json={"source": "markdown", "content": "## Q1"})
 149:     assert res.status_code == 400
 150:     assert "Phase 1" in res.get_json()["error"]
 151: 
 152: 
 153: def test_index_page_renders_without_jinja_errors(client):
 154:     res = client.get("/")
 155:     assert res.status_code == 200
 156:     html = res.get_data(as_text=True)
 157:     assert "ExamForge" in html
 158:     assert "{{ item.number }}" in html
 159: 
 160: 
```

### File: `tests/test_section12_reliability.py` (152 lines)
```py
   1: """Tests for Section 12 reliability, security, timer, cache, crop, and soft-delete."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import time
   6: import fitz
   7: 
   8: 
   9: def _make_pdf(path, text="1. Sample Q?\nA) 1  B) 2  C) 3  D) 4"):
  10:     doc = fitz.open()
  11:     p = doc.new_page()
  12:     p.insert_text((45, 50), text, fontsize=11)
  13:     doc.save(str(path))
  14:     doc.close()
  15: 
  16: 
  17: def test_health_diagnostics_pwa_and_security_headers(client):
  18:     h = client.get("/health")
  19:     assert h.status_code == 200
  20:     assert h.get_json()["status"] == "ok"
  21:     assert h.headers.get("X-Content-Type-Options") == "nosniff"
  22:     assert h.headers.get("X-Frame-Options") == "SAMEORIGIN"
  23:     assert "Content-Security-Policy" in h.headers
  24: 
  25:     diag = client.get("/api/diagnostics")
  26:     assert diag.status_code == 200
  27:     assert "version" in diag.get_json()
  28: 
  29:     assert client.get("/manifest.json").status_code == 200
  30:     assert client.get("/sw.js").status_code == 200
  31: 
  32: 
  33: def test_async_import_sha256_cache_and_manual_crop(client, tmp_path):
  34:     pdf_path = tmp_path / "cached.pdf"
  35:     _make_pdf(pdf_path)
  36: 
  37:     t0 = time.perf_counter()
  38:     with open(pdf_path, "rb") as fh:
  39:         res1 = client.post(
  40:             "/api/import",
  41:             data={"source": "pdf", "async": "1", "file": (fh, "cached.pdf")},
  42:             content_type="multipart/form-data",
  43:         )
  44:     elapsed_ms = (time.perf_counter() - t0) * 1000
  45:     assert res1.status_code == 202
  46:     assert elapsed_ms < 300.0
  47:     job_id = res1.get_json()["job_id"]
  48: 
  49:     # Poll until completed
  50:     result = None
  51:     for _ in range(50):
  52:         st = client.get(f"/api/import/status/{job_id}").get_json()
  53:         if st["status"] == "completed":
  54:             result = st["result"]
  55:             break
  56:         time.sleep(0.05)
  57:     assert result is not None
  58:     assert len(result["questions"]) == 1
  59:     assert result["validation_report"]["total_detected"] == 1
  60: 
  61:     # Second upload of identical file must hit SHA-256 cache immediately
  62:     with open(pdf_path, "rb") as fh:
  63:         res2 = client.post(
  64:             "/api/import",
  65:             data={"source": "pdf", "async": "1", "file": (fh, "cached.pdf")},
  66:             content_type="multipart/form-data",
  67:         )
  68:     assert res2.status_code == 202
  69:     assert res2.get_json()["cache_hit"] is True
  70: 
  71:     # Manual crop endpoint
  72:     page_img = result["page_images"][0]
  73:     crop_res = client.post(
  74:         "/api/import/crop",
  75:         json={"page_image_path": page_img, "x": 0.05, "y": 0.05, "w": 0.5, "h": 0.3},
  76:     )
  77:     assert crop_res.status_code == 200
  78:     assert crop_res.get_json()["image_path"].endswith(".webp")
  79: 
  80: 
  81: def test_server_timer_idempotent_submit_and_soft_delete_undo(client):
  82:     pub = client.post(
  83:         "/api/exams/publish",
  84:         json={
  85:             "title": "Timer & Undo Test",
  86:             "type": "1h",
  87:             "questions": [
  88:                 {"number": 1, "text": "2+2?", "options": {"A": "3", "B": "4", "C": "5", "D": "6"}, "correct_option": "B"}
  89:             ],
  90:         },
  91:     ).get_json()["exam"]
  92:     eid = pub["id"]
  93:     qid = pub["questions"][0]["id"]
  94: 
  95:     att_id = client.post(f"/api/exams/{eid}/attempts", json={}).get_json()["attempt_id"]
  96:     att = client.get(f"/api/attempts/{att_id}").get_json()["attempt"]
  97:     assert att["ends_at"] is not None
  98:     assert att["remaining_sec"] > 3500
  99: 
 100:     # Submit twice (idempotent)
 101:     s1 = client.post(f"/api/attempts/{att_id}/submit", json={"responses": [{"question_id": qid, "chosen_option": "B", "status": "answered"}]})
 102:     s2 = client.post(f"/api/attempts/{att_id}/submit", json={"responses": [{"question_id": qid, "chosen_option": "A", "status": "answered"}]})
 103:     assert s1.status_code == 200 and s2.status_code == 200
 104:     assert s2.get_json()["attempt"]["score"] == 4.0
 105: 
 106:     # Soft delete + Undo restore
 107:     del_res = client.delete(f"/api/exams/{eid}")
 108:     assert del_res.status_code == 200 and del_res.get_json()["can_undo"] is True
 109:     assert client.get(f"/api/exams/{eid}").status_code == 404
 110: 
 111:     res_restore = client.post(f"/api/exams/{eid}/restore", json={})
 112:     assert res_restore.status_code == 200
 113:     assert client.get(f"/api/exams/{eid}").status_code == 200
 114: 
 115: 
 116: def test_pydantic_validation_returns_400(client):
 117:     bad = client.post("/api/exams/publish", json={"title": "", "type": "9h", "questions": []})
 118:     assert bad.status_code == 400
 119:     assert "input" in bad.get_json()["error"].lower()
 120: 
 121: 
 122: def test_expired_attempt_auto_finalizes_in_background(client, app):
 123:     from datetime import timedelta
 124:     from models import Attempt, db, utcnow
 125: 
 126:     pub = client.post(
 127:         "/api/exams/publish",
 128:         json={
 129:             "title": "Auto-Finalize Test",
 130:             "type": "1h",
 131:             "questions": [
 132:                 {"number": 1, "text": "1+1?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_option": "B"}
 133:             ],
 134:         },
 135:     ).get_json()["exam"]
 136:     att_id = client.post(f"/api/exams/{pub['id']}/attempts", json={}).get_json()["attempt_id"]
 137:     qid = pub["questions"][0]["id"]
 138:     client.post(f"/api/attempts/{att_id}/autosave", json={"responses": [{"question_id": qid, "chosen_option": "B", "status": "answered"}]})
 139: 
 140:     # Simulate time passing beyond ends_at while user is away
 141:     with app.app_context():
 142:         att = db.session.get(Attempt, att_id)
 143:         att.ends_at = utcnow() - timedelta(seconds=5)
 144:         db.session.commit()
 145: 
 146:     # Fetching completed/attempts list auto-finalizes it
 147:     atts = client.get("/api/attempts").get_json()["attempts"]
 148:     found = next(a for a in atts if a["id"] == att_id)
 149:     assert found["status"] == "submitted"
 150:     assert found["score"] == 4.0
 151: 
 152: 
```

### File: `run_checks.py` (52 lines)
```py
   1: """Single quality-gate command: runs pytest, 10-PDF corpus, and JS global-scope verification."""
   2: 
   3: from __future__ import annotations
   4: 
   5: import subprocess
   6: import sys
   7: 
   8: 
   9: def main() -> int:
  10:     checks = [
  11:         ("Pytest Suite (Unit, API, Reliability & 10-PDF Corpus)", [sys.executable, "-m", "pytest", "-v"]),
  12:         (
  13:             "Frontend JS Global-Scope & Syntax Check",
  14:             [
  15:                 "node",
  16:                 "-e",
  17:                 (
  18:                     'const fs=require("fs"),vm=require("vm");'
  19:                     'const files=["static/js/api.js","static/js/store.js",'
  20:                     '"static/components/DashboardView.js","static/components/TakeTestView.js",'
  21:                     '"static/components/ExamRunnerView.js","static/components/SolutionsView.js",'
  22:                     '"static/components/ErrorNotebookView.js","static/components/HelpView.js","static/components/SettingsView.js",'
  23:                     '"static/js/router.js","static/js/app.js"];'
  24:                     'const ctx=vm.createContext({window:{matchMedia:()=>({matches:false}),addEventListener:()=>{}},'
  25:                     'document:{documentElement:{setAttribute:()=>{}}},localStorage:{getItem:()=>null,setItem:()=>{}},'
  26:                     'Vue:{reactive:(o)=>o,computed:(f)=>f,ref:(v)=>({value:v}),createApp:()=>({use:()=>{},mount:()=>{}}),onMounted:()=>{},onUnmounted:()=>{},nextTick:()=>Promise.resolve()},'
  27:                     'VueRouter:{createRouter:()=>({}),createWebHashHistory:()=>({}),useRoute:()=>({meta:{}}),useRouter:()=>({push:()=>{}})},'
  28:                     'fetch:()=>Promise.resolve({ok:true,headers:{get:()=>"application/json"},json:()=>({})}),setTimeout:()=>{},clearTimeout:()=>{},setInterval:()=>{},clearInterval:()=>{}});'
  29:                     'for(const f of files) vm.runInContext(fs.readFileSync(f,"utf8"),ctx,{filename:f});'
  30:                     'console.log("All 10 JS files verified.");'
  31:                 ),
  32:             ],
  33:         ),
  34:     ]
  35: 
  36:     all_ok = True
  37:     for label, cmd in checks:
  38:         print(f"\n=== {label} ===")
  39:         proc = subprocess.run(cmd)
  40:         if proc.returncode != 0:
  41:             all_ok = False
  42:             print(f"[FAIL] {label}")
  43:         else:
  44:             print(f"[PASS] {label}")
  45: 
  46:     print("\n" + ("ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED"))
  47:     return 0 if all_ok else 1
  48: 
  49: 
  50: if __name__ == "__main__":
  51:     raise SystemExit(main())
  52: 
```

### File: `.env.example` (12 lines)
```example
   1: # ExamForge Environment Configuration
   2: # Copy this file to .env and customize before deploying.
   3: 
   4: SECRET_KEY=change-me-to-a-long-random-string
   5: INVITE_CODE=STUDY2026
   6: DATABASE_URL=sqlite:///instance/examforge.db
   7: UPLOAD_DIR=instance/uploads
   8: MAX_UPLOAD_MB=25
   9: STORAGE_QUOTA_MB=200
  10: OCR_ENABLED=true
  11: CORS_ORIGINS=http://127.0.0.1:5050,http://localhost:5050
  12: 
```

### File: `Dockerfile` (19 lines)
```text
   1: FROM python:3.12-slim
   2: 
   3: RUN apt-get update && apt-get install -y --no-install-recommends \
   4:     tesseract-ocr \
   5:     tesseract-ocr-eng \
   6:     && rm -rf /var/lib/apt/lists/*
   7: 
   8: WORKDIR /app
   9: COPY requirements.txt .
  10: RUN pip install --no-cache-dir -r requirements.txt
  11: 
  12: COPY . .
  13: 
  14: ENV PERSISTENT_DIR=/data
  15: RUN mkdir -p /data/uploads /data/cache /data/backups /data/logs
  16: 
  17: EXPOSE 5050
  18: CMD ["gunicorn", "wsgi:app", "--workers", "2", "--threads", "4", "--timeout", "120", "--bind", "0.0.0.0:5050"]
  19: 
```

### File: `Procfile` (2 lines)
```text
   1: web: gunicorn wsgi:app --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT
   2: 
```

### File: `render.yaml` (22 lines)
```yaml
   1: services:
   2:   - type: web
   3:     name: examforge
   4:     runtime: python
   5:     buildCommand: pip install -r requirements.txt
   6:     startCommand: gunicorn wsgi:app --workers 2 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT
   7:     disk:
   8:       name: examforge-data
   9:       mountPath: /var/data
  10:       sizeGB: 1
  11:     envVars:
  12:       - key: PERSISTENT_DIR
  13:         value: /var/data
  14:       - key: SECRET_KEY
  15:         generateValue: true
  16:       - key: INVITE_CODE
  17:         value: STUDY2026
  18:       - key: SESSION_COOKIE_SECURE
  19:         value: "true"
  20:       - key: OCR_ENABLED
  21:         value: "false"
  22: 
```

### File: `requirements.txt` (17 lines)
```txt
   1: Flask==3.1.3
   2: Flask-SQLAlchemy==3.1.1
   3: Flask-CORS==6.0.5
   4: Flask-Compress==1.26
   5: Flask-Migrate==4.1.0
   6: Flask-Login==0.6.3
   7: bcrypt==5.0.0
   8: gunicorn==27.0.1
   9: waitress==3.0.2
  10: pydantic==2.14.4
  11: python-dotenv==1.2.4
  12: PyMuPDF==2.2
  13: pdfplumber==0.11.11
  14: pytesseract==0.3.13
  15: Pillow==13.0.0
  16: psycopg2-binary==2.9.13
  17: pytest==9.2.0
```

---

## Report 6: Issues, Risks and Fix Plan

### Master Issues Table (11 Findings)

| ID | Severity | Area | Description | Location | Suggested Fix |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **ISS-001** | High | Database / Migrations | No migrations/ directory exists despite Flask-Migrate being initialized. | `app.py:217` | Run `flask db init && flask db migrate`. |
| **ISS-002** | Medium | Security / UX | Corrupt PDF upload leaks internal server temp file path in JSON error. | `pdf_importer.py:85` | Catch `fitz.FileDataError` and return friendly message. |
| **ISS-003** | High | PDF Parser | Edge_Cases_Mixed.pdf detected 2/3 questions and did not flag duplicate Q3 in summary_banner. | `pdf_importer.py:165` | Include duplicates and missing_numbers in need_attention count. |
| **ISS-004** | High | Security / IDOR | /uploads/<filename> checks login but not ownership by current_user.id. | `app.py:278` | Verify `ParseJob.user_id == current_user.id` before serving. |
| **ISS-005** | Medium | Offline / Performance | CDN libraries lack local static/vendor/ fallbacks. | `index.html:10-270` | Bundle pinned minified JS/CSS into `static/vendor/`. |
| **ISS-006** | Medium | QA / Tooling | Playwright, Lighthouse, axe-core, ruff/flake8/mypy are not installed. | `requirements-dev.txt` | Install Playwright Chromium and linters for CI. |
| **ISS-007** | Medium | Code Quality | create_app() is 1,044 lines; 8 swallowed `except Exception: pass` blocks exist. | `app.py:190` | Split routes into Flask Blueprints and log exceptions. |
| **ISS-008** | Low | PDF Parser | Format V1 `[Topic: X] [Difficulty: Y]` tags remain inside question text. | `pdf_importer.py:550` | Extract tags into metadata and strip from text. |
| **ISS-009** | Low | Security / CSRF | Cookie-auth JSON APIs rely on SameSite=Lax without explicit CSRF token. | `app.py:210` | Add CSRFProtect or custom X-CSRF-Token header check. |
| **ISS-010** | Low | Storage Quota | Soft-deleting an exam does not reclaim `user.storage_bytes`. | `app.py:520` | Reclaim disk & quota on permanent purge. |
| **ISS-011** | Low | Mobile UX | Manual crop tool uses mouse events only; no touch events. | `TakeTestView.js:90` | Switch to Pointer Events (`pointerdown/move/up`). |

### Technical Debt Summary
- **Functions > 50 lines:** 13 (largest: `app.create_app` at 1,044 lines)
- **Swallowed `except ...: pass` blocks:** models.py:31, services/backup.py:40, services/importers/pdf_importer.py:454, services/importers/pdf_importer.py:304, services/importers/pdf_importer.py:705, services/importers/pdf_importer.py:753, services/importers/pdf_importer.py:317, services/job_manager.py:63
- **TODO/FIXME comments:** 0

### Prioritised Fix Plan (Top 11)
1. **[M]** Fix IDOR on `/uploads/<filename>` by verifying `ParseJob.user_id == current_user.id` (`ISS-004`).
2. **[S]** Run `flask db init && flask db migrate` and commit `migrations/` (`ISS-001`).
3. **[S]** Catch `fitz.FileDataError` so corrupt PDFs never leak temp file paths (`ISS-002`).
4. **[S]** Include `duplicates` and `missing_numbers` in `validation_report.summary_banner` (`ISS-003`).
5. **[M]** Split `create_app()` into Flask Blueprints (`ISS-007`).
6. **[M]** Bundle local CDN vendor fallbacks in `static/vendor/` (`ISS-005`).
7. **[S]** Switch crop tool from mouse events to Pointer Events for mobile touch support (`ISS-011`).
8. **[M]** Install Playwright + Lighthouse in dev environment and run full browser/axe-core suite (`ISS-006`).
9. **[S]** Extract `[Topic: ...]` and `[Difficulty: ...]` tags in `PdfImporter` (`ISS-008`).
10. **[M]** Add explicit CSRF header protection for cookie-authenticated mutations (`ISS-009`).
11. **[S]** Reclaim `storage_bytes` on permanent exam purge (`ISS-010`).
