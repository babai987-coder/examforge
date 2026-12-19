# Changelog

## v3.1.4 — Error Analysis: Test Selector Layout & "To practice" Labels
- **Error Analysis Test-First Layout (`ErrorNotebookView.js`)**: Added a top `Select test` dropdown (`#errExamSelect`, matching `Answers & Solutions`) + Selected Test summary header showing that test's wrong questions & explanations, scoped `Review one by one` and `Practice these mistakes` to the selected test (with an `All Tests` option), and renamed all visible `"Unresolved"` chips/badges/filters to `"To practice"`.

## v3.1.3 — Error Analysis: Wrong Attempts Only + Direct Question & Explanation View
- **Backend & Counts (`services/error_entries.py`, `routes/helpers.py`, `routes/errors.py`, `routes/auth.py`, `routes/arena.py`, `services/analytics.py`, `services/arena.py`)**:
  - `sync_error_entries_for_attempt` now creates `ErrorEntry` rows ONLY for genuinely attempted wrong answers (`resp.is_correct is False` and non-empty `chosen_option` / `answer_text` / attachments); skipped or unsolved questions are excluded.
  - Applied `apply_wrong_attempt_error_filter` across `/api/errors`, `/api/errors/retry`, `/api/bootstrap`, and Arena/Dashboard analytics counts, and added `flask purge-unsolved-errors` (also integrated into `flask repair-imported-metadata`) to clean existing skipped/unsolved error rows.
- **Error Analysis UI (`static/components/ErrorNotebookView.js`)**:
  - Each mistake card now renders the full Question stem (`<ef-rich>`), Options grid, wrong/correct summary pills, Model Answer, and Explanation directly on load with no extra click required, while keeping Reason tags, Mastery status, Takeaway note, and grade override controls neatly inside a collapsed `Review tools` toggle.

## v3.1.2 — Deep Cause-and-Effect PDF Wrap, Quant Word-Problem & Markdown Divider Fixes
- **PDF Inline Statement & Wrapped `(B)` Fixes (`pdf_importer.py`, `core.py`)**: Stopped `_split_inline_options` and `is_plausible_alpha_option` from shredding wrapped or single-line `(A) and (B)` reasoning stems (`EX14/EX15/EX27 Q18` bug) into premature `A/B` duplicate options.
- **Markdown Word Problems, Bold/Bullet Wrappers & Dividers (`core.py`)**: Tightened `multiple_correct` detection (`"bought more than one of each type"` no longer overrides MCQs), prevented `---` / `***` Markdown horizontal rules from appending onto option `D` (`"495\n---"`), supported bold/bullet `**Q1.**` / `- **A)**` headers, and added `flask repair-imported-metadata` (`repair_stored_question_metadata`) to cleanly extract stored `{...}` tags & fix misclassified types across already-imported exams without data loss.

## v3.1.1 — Grammar/PYQ Parser Fixes, Safe Underlines & Blanks, Markdown Screenshot Cropper
- **Importer Core & PDF Extraction (`core.py`, `pdf_stem.py`, `pdf_importer.py`)**:
  - Parse `{key=val ...}` metadata attributes anywhere on question lines (leading, inline, trailing, and continuation lines) without leaving raw `{...}` text merged into stems or ignoring `type=mcq` / `type=tita` / `year` / `source` / `tags`.
  - Extract trailing/leading exam+year PYQ citations (e.g. `(SNAP 2013 Q94)`, `(XAT 2022)`, `[GATE 2022]`) into `year` & `source` metadata pills rather than merging them into question prose, while leaving historical dates untouched.
  - Fix false `match_following` detection when `"match"` and `"following"` appear in unrelated grammar sentences, preserve inner `(1)/(2)` & `1./2.` numbering inside open stems, and automatically fold lowercase `(a)..(d)` sentence parts / `(A)..(B)` statement blocks back into stems when uppercase `A)..D)` real options follow (eliminating duplicate-option low-confidence errors).
  - Detect PyMuPDF word-level vector underlines (`<u>...</u>`) and spaced/vector fill-in-the-blank lines (`______`) without disturbing question numbering or vector diagram clustering.
- **Safe Rich Rendering (`EfRich.js`, `styles.css`)**: Render `<u>...</u>`, `++...++`, and grammar `__phrase__` cleanly as `.ef-underline`, and protect `____` / `_ _ _ _` blanks inside `.ef-blank` spans so pairs of blanks never collapse text into emphasis or `<hr>`.
- **Markdown Screenshot & Cropper Studio (`TakeTestView.js`, `FormatPanel.js`)**: Paste screenshots (`Ctrl+V`), drag-drop images, or click `+ Screenshot` / Review crop controls to drag-crop and attach `![alt](fig:KEY)` assets backed by `/api/assets/upload` + IndexedDB cache.

## v3.1.0 — Calm Study-Companion UX Redesign (Zero Feature Loss)
- **Design System & Shell (`EfUi.js`, `styles.css`, `app.js`)**: Centered `<= 1120 px` content canvas, soft `#F5F7FC` / `#FFFFFF` Light and low-glare `#0E1220` / `#151B2C` Dark surfaces, 16 px soft cards, Outfit + Inter (`16 px`) typography with tabular numerals, grouped collapsible `Learn`/`Grow`/`More` sidebar (`3 px` left accent indicator), Pomodoro & Account header popovers, and 15 reusable accessible shared components (`EfPageHeader`, `EfSectionCard`, `EfStatChip`, `EfSegmented`, `EfFilterChip`, `EfChip`, `EfEmptyState`, `EfDisclosure`, `EfSheet`, `EfProgressRing`, `EfTabs`, `EfDatePick`, `EfFilePick`, `EfIconButton`, `EfSkeleton`).
- **My Arena (`#/arena`)**: Time-of-day greeting, `tasksLeftText`, progress ring, 6 uncluttered tabs (`Today`, `Subjects`, `Week`, `Manifest`, `Notes`, `Progress`), quick-add with `More options` disclosure, row overflow popovers (`+25m focus`, `Delete`), `<ef-sheet>` drawers (Date, Routines, Add Subject, Add Goal, Goal Detail, Manage Affirmations, Add Vision Card, Notes Filters), 5-face Mood & 3-step Energy selector, focus-expanding Daily Reflection composer, and reduced-motion celebration confetti.
- **Error Analysis (`#/errors`)**: `<ef-page-header>` with `"Practice these mistakes (N)"` CTA, 4 clickable status filter chips, `<ef-segmented>` exam-length pills, Filter Mistakes slide-over `<ef-sheet>`, Exam -> Subject accordions (first open by default), compact expandable cards (icon reason chips, 3-step status pills, 1-line expanding takeaway note; override actions hidden on skipped answers), and keyboard-friendly One-by-One Quick Review modal.
- **Cross-App Learnability & Polish**: 4-step auto-ticked first-run Dashboard checklist, `"How this works"` 1-sentence help popovers on all views, 3-step dismissible coach marks on Error Analysis & My Arena, searchable Help topics (`#helpSearchInput`), slide-over Page Setup sheet in Notes -> PDF, grouped Settings cards, `<ef-empty-state>` illustrations, `<ef-skeleton>` loaders, `docs/UX_CHECKLIST.md`, and automated baseline UI reachability guard (`tests/test_ui_reachability.py`).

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

