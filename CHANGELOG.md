# Changelog

## v3.0.0 — Speed Optimization & My Arena
- **Performance**: Deferred heavy OCR/PDF imports for faster cold start (`1342 ms -> 885 ms`, `131 MB -> 89 MB` RSS), fixed gzip compression for `/static/` JS/CSS assets, added single-round-trip `GET /api/bootstrap` with `<head>` prefetch, single bundled shell (`app-shell.bundle.js`), lazy route views & deferred vendor libs (`EfVendor`), immutable `?v=` static cache headers, `Server-Timing`, `ETag`+`304`, indexed query plans across all hot endpoints (`<= 112 ms` p95 on 50x180 seeded DB), and per-user IndexedDB `swr_cache` + `arena_outbox`.
- **My Arena (`#/arena`, Strictly Owner-Only)**: Added 12 `arena_*` models + migration `e9b4f18a2c03`, Today's Plan (smart parser, live/manual timers with 4h cap, routines, yesterday carry-over, offline outbox sync, task windowing), Subjects & Topics (Import from My Tests, accuracy integration, mastery tracking), 7-day Week planner & 90-day focus heatmap, Manifestation suite (Goals + auto metrics + Milestones, Affirmations, Vision Board + local device photos + Visualization Slideshow), Daily Quick Note box (1s autosave, sanitized `<ef-rich>`, Error Notebook linker, templates, optional dictation, Send to Notes -> PDF, `.md`/print PDF export, list windowing), and lazy Deep Analysis tab (Progress Card, 10 Okabe-Ito Chart.js charts + accessible tables, rule-based insights, private achievements, Progress Report PDF).
- **Privacy Guarantee**: Arena tables and fields are blocked for non-owners (`403`/`404`) and completely excluded from `/api/admin/*` responses, CSV exports, user delete leaks, and admin SQLite/ZIP backups (`VACUUM` scrub).

## v2.10.0 — Notes -> PDF Studio
- Added `#/notes-pdf` Markdown-to-PDF studio (`notes_pipeline.js`, `NotesPdfView.js`), device IndexedDB drafts/images, and mobile `More` bottom sheet.

## v2.9.0 — STEM Format V1.2 & Rich Renderer
- Added `<ef-rich>` sanitized renderer (marked + DOMPurify + KaTeX + Chart.js + highlight.js + Mermaid), written short/long answer grading with rubrics, hierarchical `topic_path` analytics, and 30-question ML/DL sample bank.

## v2.8.0 — Admin PIN & User Session Management
- Added bcrypt-hashed server Admin PIN (`flask set-admin-pin`), session/login audit tracking, and Admin Users management drawer.

