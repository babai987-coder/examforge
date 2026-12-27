# Current State Review (Part 0)

Generated on branch `feature/review-days` from `HEAD = 3ddf6d1` (`v3.1.10`).
`git status` was clean prior to creating `feature/review-days`. `AGENTS.md` is not present in the repository; all conventions from `docs/PROGRESS.md`, `tests/test_ui_reachability.py`, and `docs/PERF_BASELINE.md` apply.

---

## 1. What Exists Today

### Routes & Shell (`static/js/router.js`, `static/js/app.js`, `templates/index.html`)
- `#/` (`DashboardView.js`), `#/take-test` (`TakeTestView.js` + `FormatPanel.js`), `#/exam/:attemptId` (`ExamRunnerView.js`), `#/solutions` (`SolutionsView.js`), `#/errors` (`ErrorNotebookView.js`), `#/arena` (`ArenaView.js`), `#/notes-pdf` (`NotesPdfView.js`), `#/help` (`HelpView.js`), `#/settings` (`SettingsView.js`), `#/admin` (`AdminView.js`).
- Shell bundle (`scripts/build_shell_bundle.py`) produces `static/dist/app-shell.bundle.js`; lazy route views load via `EfVendor.ensureComponent(...)`.
- Service worker (`static/sw.js`) precaches `/`, vendor assets, `EfRich.js`, `notes_pipeline.js`, `NotesPdfView.js`, `ArenaView.js`, `ArenaManifestTab.js`, and `app-shell.bundle.js`.
- Header global search queries `GET /api/search?q=...` (currently matches `Question` text/subject/topic/topic_path/tags/year/source and `Note.text`).

### Database Models & Migrations (`models.py`, `migrations/versions/`)
- Latest Alembic revision: `e9b4f18a2c03` (`migrations/versions/e9b4f18a2c03_add_arena_tables.py`).
- `users`: includes `timezone` (`String(64)`, default `"UTC"`), `is_admin`, etc.
- `exams`: `id`, `user_id`, `title`, `type` (`1h`/`2h`/`3h`), `duration_min`, `marks_correct`, `marks_negative`, `submit_unlock_minutes`, `marks_by_type_json`, `key_meta_json`, `created_at`, `deleted_at`.
- `questions`: `starred` (`Boolean`), `explanation`, `model_answer`, `rubric_json`, `topic`, `topic_path`, `tags_json`, `year`, `source`, `content_format`, `group_id`, `passage`, `deleted_at`. Does **not** yet have `starred_at` or `takeaway`.
- `attempts`: `started_at`, `submitted_at`, `ends_at`, `status` (`in_progress`/`submitted`), `score`, `max_score`, `is_retry`, etc. Does **not** yet have `local_date`.
- `error_entries`: `user_id`, `question_id`, `attempt_id`, `last_attempt_id`, `reason_tag`, `status` (`Unresolved`/`Revised`/`Mastered`), `note`, `next_review_at`, `times_retried`, `created_at`. `attempt_id` is `nullable=False`.
- `notes`: per-question study note (`user_id`, `question_id`, `text`, `updated_at`, `deleted_at`).
- `arena_daily_notes`: already stores user-scoped per-date Markdown notes (`user_id`, `local_date` string `YYYY-MM-DD`, `title`, `content_md`, `mood`, `energy`, `tags_json`, `linked_error_ids_json`, `attachments_json`, `created_at`, `updated_at`) indexed on `(user_id, local_date)` (`ix_arena_daily_notes_user_date`). Note: Arena allows multiple notes per day or a primary note per day, whereas `day_notes` in Part 1 asks for unique `(user_id, local_date)` + `rev` conflict detection (or reusing `arena_daily_notes` / syncing the day's note).

### Views & APIs (`SolutionsView.js`, `ErrorNotebookView.js`, `routes/attempts.py`, `routes/errors.py`, `routes/analytics.py`, `routes/backup.py`, `services/backup.py`)
- **`SolutionsView.js` (`#/solutions`)**:
  - Top actions: `#solutionsTestSearch`, `#solutionsSortSelect` (`newest`/`oldest`), `<select>` attempt picker, plus `#solutionsTestCardsGrid` (`v3.1.9` — date-wise submitted exam cards with date pill, duration/type chip, Delete button, score + correct/wrong/skipped chips, progress bar, click-to-load attempt).
  - Below cards: Action bar (Upload Answer Key PDF, Manual Key Grid, Align Answer Key, Upload Solutions PDF, `#solutionsDeleteExamBtn`), `<ef-segmented>` filter (`All`, `Wrong`, `Skipped`, `Correct`, `Marked`, `Needs Review`), `#solutionsQuestionSearch`, and the **question / answer / solution cards** (unchanged look needed for Part 3/4 extraction).
  - `toggleStar(q)` calls `PATCH /api/questions/<id> { starred }` and clears SWR cache.
- **`ErrorNotebookView.js` (`#/errors`)**:
  - `<ef-page-header>` (`Practice these mistakes`, `Review one by one`, Print/Quick Review overflow), coach marks, 4 `<ef-stat-chip>` status summaries (`To review`, `To practice`, `Revising`, `Mastered`), `#errTestCardsGrid` (`v3.1.7` — date-wise test cards with date pill, type, Delete button, `To practice`/`Revising`/`Mastered` counts, progress track), toolbar (`All`/`1h`/`2h`/`3h`, `Revise today`, `#errSearchInput`, `#errorsFiltersBtn` opening `<ef-sheet>` with Subject/Reason/Status/TopicPath/Tag/Year/Source), `#errMistakesPanel` grouped in exam+subject accordions with wrong-attempt cards + **Starred** questions (`v3.1.10`) and collapsed `Review tools`.
  - `GET /api/errors` unions valid wrong-attempt `ErrorEntry` rows (`apply_wrong_attempt_error_filter`) and non-deleted starred questions (`Question.starred == True`), plus `PATCH /api/errors/question/<qid>` and `POST /api/errors/retry` (`error_ids` + `question_ids`).
  - Does **not** yet support `attempt_id` query parameter filtering in `GET /api/errors`, `GET /api/attempts`, or `GET /api/attempts/<id>` wrapper consistency.
- **Backup & Admin Privacy**:
  - `routes/backup.py` (`/api/backup/export` & `/api/backup/import`, `BACKUP_MANIFEST_VERSION = 2`) exports/restores settings, exams, attempts, responses, errors, notes, stars, assets. Does not yet include `local_date`, `starred_at`, `takeaway`, `takeaways`, or `day_notes` (or `arena_daily_notes` in user ZIP backup).
  - `services/backup.py` `create_safe_snapshot` (`strip_arena=True`) currently strips tables matching `LIKE 'arena_%'`. Any new private tables (`takeaways`, `day_notes`, `exam_targets`) MUST also be stripped from admin SQLite snapshots and absent from all `/api/admin/*` endpoints and logs!

---

## 2. Recent Changes Since `v3.1.0` (`9d0ead4..3ddf6d1`)

1. **`v3.1.1`–`v3.1.5`**: Grammar/PYQ tags, underlines/blanks, screenshot cropper, PDF/Markdown shared `QuestionGroup` rendering & DI Chart.js fixes, `ErrorNotebookView` excluding unsolved/skipped attempts & showing Q+Options+Explanation directly.
2. **`v3.1.6`**: Strict date sorting & search inputs across Take Test, Solutions, Error Analysis, Dashboard; soft-delete cascade (`Exam.deleted_at`) + `Remove Test` buttons; Tidy Paste & parser-aligned prompts.
3. **`v3.1.7`**: Added `#errTestCardsGrid` date-wise clickable test cards + direct Delete buttons in `ErrorNotebookView.js` + cohesive CSS in `static/css/styles.css`.
4. **`v3.1.8`**: Updated V1.1 & V1.2 AI prompts, `FormatPanel.js` dual switcher & snippets, `HelpView.js`.
5. **`v3.1.9`**: Added custom `#reviewDurationMin` (`Timer (min)`) on Publish screen (`TakeTestView.js`) and `#solutionsTestCardsGrid` date-wise submitted exam cards in `SolutionsView.js`.
6. **`v3.1.10`**: Synced Starred questions from Answers & Solutions into `GET /api/errors`, `PATCH /api/errors/question/<qid>`, `POST /api/errors/retry`, `SolutionsView.js`, and `ErrorNotebookView.js`.

---

## 3. Diff Against Prompt Requirements (Parts 1–6)

| Area | Current State (`3ddf6d1`) | Needed Across Parts 1–6 |
|---|---|---|
| **DB Schema & Migrations** | No `attempts.local_date`, `questions.starred_at`, `questions.takeaway`, `takeaways` table, `day_notes` table, or `exam_targets` table. | Add idempotent Alembic migrations + backfills, timezone recomputation hook on `/api/settings` & auth timezone update. For Day Notes: reuse `arena_daily_notes` (primary note row / `rev` tracking) OR sync seamlessly so both My Arena & Day Page read/write the exact same day note (document decision cleanly!). |
| **Review Days API & Privacy** | Only `/api/attempts` (flat paginated list) & `/api/errors` (flat error+starred list). No `/api/review/days`, `/api/review/day/<date>`, `/api/review/day/<date>/note`, `/api/review/takeaways/*`, `/api/review/calendar`, or `attempt_id` filter on `/api/errors` & `/api/attempts`. | Build `services/review.py` + `routes/review.py` with SQL aggregates, ETag+304, user-timezone bucketing, strict owner-only checks, and scrub private tables (`takeaways`, `day_notes`, `exam_targets`, plus clearing `starred`/`starred_at`/`takeaway` notes if needed? Note: instructions specifically state "takeaways, day notes and stars are owner-only: never in any /api/admin/* response, admin export or log"). |
| **Takeaway Engine** | None; only raw `explanation` / `model_answer`. | Pure deterministic rule-based extractor + Jaccard (`>= 0.8`) day deduper in `services/takeaways.py`, plus `Takeaway:` / `Rule:` / `Key idea:` parsing in `core.py` & updates to `FORMAT_V1_2.md` & prompts. |
| **Question Card Look** | Embedded inline in `SolutionsView.js` and `ErrorNotebookView.js`. | Extract `<ef-solution-question-card>` & `<ef-error-question-card>` (preserving exact DOM markup/classes/styles; verified via Playwright DOM snapshot test!). |
| **Routes & Timelines** | `#/solutions` and `#/errors` have flat exam grids above a single selected test. `#/solutions/<attemptId>`, `#/errors/<attemptId>`, and `#/day/<date>` do not exist yet. | Upgrade `#/solutions` & `#/errors` into month-paginated date timelines with mini calendar dots + day groups + clickable exam cards ("Open solutions" / "Open mistakes"); add `#/solutions/:attemptId` (redirecting `#/solutions?attempt=ID` & post-submit navigation), `#/errors/:attemptId`, `#/day/:date` (Summary, Exams, Notes tabs, PDF/Markdown/Notes->PDF export, 2-min takeaway flashcard review). |
| **Search, Jump, Budgets & Extras** | Header `/api/search` only searches questions & per-question notes. No `exam_targets` countdown/planner. | Extend `/api/search` with takeaways & day notes; add `Jump to date` (`G` then `D`) modal/popover; update SW precache & docs; build `exam_targets`, Dashboard Countdown card, Rule-based Planner -> My Arena tasks, sidebar countdown chip & reminders; capture screenshots & write `/audit_report/PROMPT22_REPORT.md`. |

---

## 4. Conflicts & Implementation Plan

1. **`day_notes` vs `arena_daily_notes` Decision**:
   - Prompt Part 1 says: *"If the My Arena daily notes already store day notes, reuse that table and expose the same note in both places instead of creating a duplicate; document the decision."*
   - `ArenaDailyNote` (`arena_daily_notes`) ALREADY exists with `(user_id, local_date, title, content_md, mood, energy, tags_json, linked_error_ids_json, attachments_json, created_at, updated_at)`. Adding `rev` (`Integer, default=0`) and a Day-note lookup/upsert helper (using the primary day note for `(user_id, local_date)`, defaulting/ordering cleanly while preserving any additional Arena quick notes on that same day) exposes the exact same note in BOTH My Arena (`#/arena` Notes) and the Day Page (`#/day/<date>` Notes), while avoiding duplicate storage tables! Wait: we must also check tests/schemas checking for conflict `rev` handling (`409 Conflict` when client sends stale `rev`) cleanly on `ArenaDailyNote`.
2. **Existing Playwright Tests & Reachability Guard (`test_ui_reachability.py`, `test_shared_groups_and_di_charts.py`, `test_error_analysis_part3_playwright.py`, `test_submit_unlock_playwright.py`, `test_typed_questions_playwright.py`)**:
   - Notice `docs/ui_inventory_before.json` expects controls on `#/solutions` (`?attempt=ID`) and `#/errors`, and `test_submit_unlock_playwright.py` asserts `Answers & Solutions` appears after submitting (`#/solutions/<attemptId>` keeps `"Answers & Solutions"` in its breadcrumb/heading!).
   - Updating routes cleanly so `#/solutions?attempt=ID` redirects to `#/solutions/<ID>`, and keeping Question/Error card markup identical via extracted components, guarantees visual continuity and preserves Question Card DOM snapshots.
3. **Speed & Bundle Size Budget (`docs/PERF_BASELINE.md`)**:
   - `app-shell.bundle.js` MUST stay under 250 KB gzipped! New large views (`SolutionsTimelineView` / `SolutionExamView` / `DaySummaryView` / `ErrorExamView`) MUST be lazy-loaded via `EfVendor.ensureComponent(...)` in `router.js`, NOT bundled into `app-shell.bundle.js`. Only tiny reusable Question Card components (or lazy loaded with Solutions/Errors/Day views) belong appropriately so shell JS budget stays well below 250 KB.

### Execution Order
- **Part 0** (done): `feature/review-days` branch created, `docs/CURRENT_STATE_REVIEW.md` written.
- **Part 1**: Migration + timezone backfill + `takeaways` + `arena_daily_notes.rev` + `services/review.py` + `routes/review.py` + `attempt_id` filters + backup/restore + privacy guards + thorough unit/API/benchmark/privacy tests -> run checks -> commit checkpoint.
- **Part 2**: Pure `services/takeaways.py` engine + day Jaccard dedupe + importer/prompt updates + 50+ unit/importer tests -> run checks -> commit checkpoint.
- **Part 3**: Extracted Question Card component + DOM snapshot test + `#/solutions` date timeline + mini calendar + `#/solutions/:attemptId` + redirects + Playwright/axe tests -> run checks -> commit checkpoint.
- **Part 4**: Extracted Error Card component + DOM snapshot test + `#/errors` timeline + `#/day/:date` (Summary, Exams, Notes, export/Notes->PDF/2-min review) + `#/errors/:attemptId` + Playwright/PDF/axe tests -> run checks -> commit checkpoint.
- **Part 5**: Header search (takeaways & day notes), `Jump to date` (`G` then `D`), docs, SW precache, version bump.
- **Part 6**: `exam_targets` migration + owner-only privacy, Dashboard Countdown card + pace + trend projection + Rule-based Planner -> My Arena tasks + reminders + sidebar countdown chip + Playwright/axe/perf tests -> `python run_checks.py` -> push + green CI + PythonAnywhere deploy + live smoke test -> `/audit_report/PROMPT22_REPORT.md`.

