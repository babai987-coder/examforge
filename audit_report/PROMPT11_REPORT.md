# Prompt 11 Verification & Evidence Report (ExamForge v2.6.0)

- **Repository:** `babai987-coder/examforge` (`/Users/jatinchakrabarty/Downloads/WTC`)
- **Commit SHA (Deployed & Verified):** `1d0d4c0efddea628f3b8cd20182190d0181239a0` (`v2.6.0`)
- **Alembic Schema Head:** `7b4e91c2a304`
- **Live URL:** `https://jatin0812.pythonanywhere.com` (`/health` -> `{"db":true,"status":"ok","version":"2.6.0"}`)
- **GitHub Actions CI Run:** `46968071010` (`success` in `49s`)
- **Local Quality Gate (`.venv/bin/python run_checks.py`):** **`ALL CHECKS PASSED`** (`155 passed, 0 failed, 0 skipped` in `164.20s`, Ruff passed, 14/14 JS files verified)
- **Accessibility (`axe-core`):** **0 violations** across all Playwright tests (Light & Dark themes, `1440x900` & `390x844` viewports)

---

## Summary Totals

| Metric | Count / Result |
|---|---|
| **DONE** | **20** |
| **PARTIAL** | **0** |
| **DEVIATED** | **0** |
| **NOT DONE** | **1** *(Part 7.2 live PA file-upload UI timing blocked by MCP `chrome_devtools/upload_file` workspace-root restriction)* |
| **Prompt 10 Section E (IndexedDB Device Storage)** | **DONE** |
| **Pytest Suite (`run_checks.py`)** | **155 passed, 0 failed, 0 skipped** (`164.20s`) |
| **15-Layout Synthetic Benchmark** | **100.0% Question / 100.0% Option / 100.0% Key** (14 native-text layouts + 100.0% local scanned OCR fallback) |

---

## Item-by-Item Status Matrix (Parts 0–8 + Prompt 10 Section E)

| Part / Item | Scope | Status | Files & Line Ranges | Verified Tests / Evidence |
|---|---|---|---|---|
| **Part 0.1** | Repo copyright & history check (`git ls-files`, `git log --all --name-only`) | **DONE** | [`.gitignore`](file:///Users/jatinchakrabarty/Downloads/WTC/.gitignore#L1-L42) | Tracked matches only `audit_report/03..06_*.pdf`, `tests/test_pdf_snap_regression.py`, `tests/test_snap_private_golden.py`; **0** real exam PDFs in working tree or git history |
| **Part 0.2** | `.gitignore` private fixtures (`tests/private_fixtures/`, `*.private.pdf`) + `skipif` guard | **DONE** | [`.gitignore`](file:///Users/jatinchakrabarty/Downloads/WTC/.gitignore#L28-L36), [`tests/test_snap_private_golden.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_snap_private_golden.py#L14-L18) | Verified via `git check-ignore -v` (`tests/private_fixtures/snap_mock.private.pdf` & `deploy_report/snap_parse.json` ignored); `skipif` skips cleanly if private PDF absent |
| **Part 0.3** | Public synthetic structural fixtures with original text | **DONE** | [`tests/test_pdf_snap_regression.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_pdf_snap_regression.py#L1-L267) | `test_synthetic_complex_mock_patterns_end_to_end`, `test_synthetic_duplicate_stem_and_v1_format_issue_warnings` |
| **Part 1.1** | Schema & Alembic migration (`Question.source_number`, `Question.answer_source`, `Exam.key_meta_json`) | **DONE** | [`models.py`](file:///Users/jatinchakrabarty/Downloads/WTC/models.py#L107-L196), [`migrations/versions/7b4e91c2a304_add_question_source_number_answer_source_and_exam_key_meta.py`](file:///Users/jatinchakrabarty/Downloads/WTC/migrations/versions/7b4e91c2a304_add_question_source_number_answer_source_and_exam_key_meta.py), [`routes/backup.py`](file:///Users/jatinchakrabarty/Downloads/WTC/routes/backup.py#L43-L240), [`services/hosting.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/hosting.py#L445-L485) | `BACKUP_SCHEMA_REVISION = "7b4e91c2a304"`; verified via `tests/test_backup_manifest_v2.py` (3 passed) and `tests/test_key_alignment_and_coverage.py` |
| **Part 1.2** | Ordered key entry parser (`1. C`, `1-C`, `1 C`, `Q1: C`, compact tables `1-C 2-B 3-A`, gaps, typed) | **DONE** | [`services/key_alignment.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/key_alignment.py#L51-L118) | `tests/test_key_alignment_and_coverage.py::test_parse_key_entries_formats_compact_tables_and_gaps` |
| **Part 1.3** | Strategy auto-detection (`BY_NUMBER`, `POSITIONAL`, ambiguous `None` ask-user) | **DONE** | [`services/key_alignment.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/key_alignment.py#L120-L176), [`services/importers/pdf_importer.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/importers/pdf_importer.py) | `tests/test_key_alignment_and_coverage.py::test_detect_key_strategy_and_shifts` |
| **Part 1.4** | `"Align Answer Key"` UI step + global/range shifts + mark missing + `"Problems only"` + page sync + reopen from Solutions | **DONE** | [`services/key_alignment.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/key_alignment.py#L226-L321), [`routes/exams.py`](file:///Users/jatinchakrabarty/Downloads/WTC/routes/exams.py#L450-L565), [`schemas.py`](file:///Users/jatinchakrabarty/Downloads/WTC/schemas.py#L515-L528), [`static/components/TakeTestView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/TakeTestView.js#L254-L345), [`static/components/SolutionsView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/SolutionsView.js#L254-L368) | `tests/test_key_alignment_and_coverage.py::test_coverage_unassigned_missing_options_api_no_key_scoring_and_backup`, `test_part1_part3_part4_alignment_coverage_missing_opts_playwright_and_axe` |
| **Part 1.5** | `"Auto-Fix Duplicate #s"` sequential renumbering + `"printed as Q..."` badge in Review, Solutions, Error Notebook | **DONE** | [`static/components/TakeTestView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/TakeTestView.js#L42-L48), [`static/components/TakeTestView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/TakeTestView.js#L1494-L1525), [`static/components/ExamRunnerView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/ExamRunnerView.js#L65-L75), [`static/components/SolutionsView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/SolutionsView.js#L86-L98), [`static/components/ErrorNotebookView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/ErrorNotebookView.js#L80-L115) | `tests/test_key_alignment_and_coverage.py::test_part1_part3_part4_alignment_coverage_missing_opts_playwright_and_axe` |
| **Part 1.6** | `"from PDF, unverified"`, out-of-options flag, `"no key"` excluded from scoring + Result/Solutions unscored count | **DONE** | [`models.py`](file:///Users/jatinchakrabarty/Downloads/WTC/models.py#L310-L366), [`models.py`](file:///Users/jatinchakrabarty/Downloads/WTC/models.py#L446-L479), [`routes/helpers.py`](file:///Users/jatinchakrabarty/Downloads/WTC/routes/helpers.py#L55-L190), [`static/components/SolutionsView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/SolutionsView.js#L28-L98) | `tests/test_key_alignment_and_coverage.py::test_coverage_unassigned_missing_options_api_no_key_scoring_and_backup`, `test_part1_part3_part4_alignment_coverage_missing_opts_playwright_and_axe` |
| **Part 1.7** | Synthetic + private SNAP key-alignment tests (pos 11 `A`, Q11 `B`, Q15 `C`, Q44 `C`, Q58 `D`, Q53 `None`) | **DONE** | [`tests/test_key_alignment_and_coverage.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_key_alignment_and_coverage.py#L48-L556), [`tests/test_snap_private_golden.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_snap_private_golden.py#L77-L84) | Both Playwright + API + private golden tests passed (`0` axe violations) |
| **Part 2** | Private SNAP golden regression (60 Qs, sections 15/25/20, Q4-Q5 4-opt, Q20 list, Q30/Q33/Q36 Roman, Q21-Q23 shared stem not duplicate, 0 typed Qs, exact 6 flagged Qs, 0 `[FORMAT ISSUE` leaks, `deploy_report/snap_parse.json`) | **DONE** | [`tests/test_snap_private_golden.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_snap_private_golden.py#L1-L103), `deploy_report/snap_parse.json` (gitignored) | `tests/test_snap_private_golden.py::test_private_snap_golden_regression_and_export` (`PASSED in 1.94s`; skips via `@pytest.mark.skipif` in CI) |
| **Part 3.1** | Per-page & overall character coverage + `<97%` overall / `<90%` page warning badge | **DONE** | [`services/importers/pdf_importer.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/importers/pdf_importer.py#L274-L355), [`static/components/TakeTestView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/TakeTestView.js#L116-L137) | `tests/test_key_alignment_and_coverage.py` (stray lines PDF -> Page 1 `<90%`, `below_threshold=True`, `#coverageBadge` verified) |
| **Part 3.2** | Triage card `"Text I couldn't place (N)"` (Attach, Make New Q, Ignore) | **DONE** | [`static/components/TakeTestView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/TakeTestView.js#L349-L373), [`services/job_manager.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/job_manager.py#L150-L185) | `tests/test_key_alignment_and_coverage.py::test_part1_part3_part4_alignment_coverage_missing_opts_playwright_and_axe` |
| **Part 3.3** | Stray-lines synthetic tests + `axe-core` coverage | **DONE** | [`tests/test_key_alignment_and_coverage.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_key_alignment_and_coverage.py#L139-L220), [`tests/test_key_alignment_and_coverage.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_key_alignment_and_coverage.py#L344-L556) | Passed + 0 `axe-core` violations Light/Dark `1440x900` & `390x844` |
| **Part 4** | `"Take As-Is"` missing options: placeholder cards (`"(option text missing in the source PDF)"`), auto-cropped full-width click-to-zoom image, Low Confidence badge, `"key may not be scoreable"` | **DONE** | [`models.py`](file:///Users/jatinchakrabarty/Downloads/WTC/models.py#L310-L366), [`services/importers/pdf_importer.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/importers/pdf_importer.py#L1554-L1575), [`static/components/ExamRunnerView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/ExamRunnerView.js#L76-L261), [`static/components/SolutionsView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/SolutionsView.js#L95-L96) | `tests/test_low_confidence_triage_playwright.py` (PASSED), `tests/test_key_alignment_and_coverage.py` (PASSED), 0 `axe-core` violations |
| **Part 5** | 24-question Sample V1.1 PDF + Page-1 legend + `Format V1.1 verified` (100% Q/keys/solutions) + synced AI formatter prompt | **DONE** | [`services/sample_pdf.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/sample_pdf.py#L1-L260), [`docs/GENERATOR_PROMPT_V1_1.txt`](file:///Users/jatinchakrabarty/Downloads/WTC/docs/GENERATOR_PROMPT_V1_1.txt#L1-L57), [`services/importers/pdf_importer.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/importers/pdf_importer.py#L102-L107) | `tests/test_sample_pdf_download.py` (2 passed + Playwright + axe); 24/24 Qs, 3 sections, 100.0% coverage, `v1_errors == []` |
| **Part 6** | 15-layout synthetic original benchmark (`>=95%` accuracy target + documented limits) | **DONE** | [`tests/test_multi_layout_benchmark.py`](file:///Users/jatinchakrabarty/Downloads/WTC/tests/test_multi_layout_benchmark.py#L1-L683), [`services/importers/pdf_importer.py`](file:///Users/jatinchakrabarty/Downloads/WTC/services/importers/pdf_importer.py#L773-L811), `deploy_report/multi_layout_benchmark.json` | **100.0%** Question / **100.0%** Option / **100.0%** Key across 14 native layouts & **100.0%** scanned OCR locally |
| **Part 7.1** | Version bump `2.6.0`, `run_checks.py`, git commit/push, GitHub CI, PA `pa_update.sh` + Reload + `/health` + Sample PDF & Prompt downloads + repo clean + error log inspection | **DONE** | [`app.py`](file:///Users/jatinchakrabarty/Downloads/WTC/app.py#L55), [`routes/helpers.py`](file:///Users/jatinchakrabarty/Downloads/WTC/routes/helpers.py#L22), [`scripts/pa_update.sh`](file:///Users/jatinchakrabarty/Downloads/WTC/scripts/pa_update.sh#L1-L56) | CI run `46968071010` (`success`), PA commit `1d0d4c0`, Alembic `7b4e91c2a304`, `/health` `{"db":true,"status":"ok","version":"2.6.0"}`, downloads HTTP `200`, 0 new error-log entries |
| **Part 7.2** | Live PA upload of synthetic alignment fixture (triage -> align -> publish) + live 13-page parse wall-clock timing on PA worker | **NOT DONE** | Live PA `#/take-test` (`https://jatin0812.pythonanywhere.com/#/take-test`) | **Blocked:** MCP `chrome_devtools/upload_file` denied workspace path access & `evaluate_script` is disabled by user deny rule. Local 13-page parse measured `1.697s` (60 Qs, 13 pages); full Playwright E2E verified locally on `1d0d4c0`. |
| **Part 8** | Report `/audit_report/PROMPT11_REPORT.md` + Light/Dark `1440x900` & `390x844` screenshots + Prompt 10 Section E status | **DONE** | [`audit_report/PROMPT11_REPORT.md`](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/PROMPT11_REPORT.md), `audit_report/screenshots/*.png` | Report written with raw tool outputs, line ranges, benchmark table, known limits, and 22+ PNG captures |
| **Prompt 10 Sec E** | IndexedDB Device Storage (migrations, `/api/import/<job>/assets/ack`, `<ef-asset>`, Settings card, ZIP export/import, quota modal, offline outbox, SW exclusions) | **DONE** | [`migrations/versions/46f48c5f8dca_add_assets_table_for_browser_device_.py`](file:///Users/jatinchakrabarty/Downloads/WTC/migrations/versions/46f48c5f8dca_add_assets_table_for_browser_device_.py), [`routes/assets.py`](file:///Users/jatinchakrabarty/Downloads/WTC/routes/assets.py#L1-L199), [`static/js/localdb.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/js/localdb.js#L1-L587), [`static/components/EfAsset.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/EfAsset.js#L1-L183), [`static/components/SettingsView.js`](file:///Users/jatinchakrabarty/Downloads/WTC/static/components/SettingsView.js#L103-L420) | `tests/test_indexeddb_storage.py` (2 passed), `tests/test_indexeddb_playwright.py` (`test_indexeddb_device_storage_restore_quota_and_sw_axe` PASSED + 0 axe violations after `<ef-asset>` contrast/label fix) |

---

## Raw Command Outputs & Live Verification Evidence

### 1. Part 0 — Git Copyright Hygiene (`git ls-files` & `git log --all --name-only`)
```text
$ git ls-files | grep -i -E "snap|sibm|\.pdf$"
audit_report/03_Screens_and_UI_Review.pdf
audit_report/04_Parser_Accuracy_Report.pdf
audit_report/05_Code_Reference.pdf
audit_report/06_Issues_and_Risks.pdf
tests/test_pdf_snap_regression.py
tests/test_snap_private_golden.py

$ git log --all --name-only | grep -i -E "snap|sibm" | sort -u
    v2.5.0: Robust SNAP-grade PDF parser, two-stage low-confidence triage, in-test warning badges, and downloadable Sample V1.1 PDF
tests/test_pdf_snap_regression.py
tests/test_snap_private_golden.py
```

### 2. Full Local Quality Gate (`.venv/bin/python run_checks.py` on `v2.6.0`)
```text
=== Ruff Lint Check ===
All checks passed!
[PASS] Ruff Lint Check

=== Pytest Suite (Unit, API, Reliability, 10-PDF Corpus & Playwright E2E) ===
155 passed, 133 warnings in 164.20s (0:02:44)
[PASS] Pytest Suite (Unit, API, Reliability, 10-PDF Corpus & Playwright E2E)

=== Frontend JS Global-Scope & Syntax Check ===
All 14 JS files verified.
[PASS] Frontend JS Global-Scope & Syntax Check

ALL CHECKS PASSED
```

### 3. Alembic Migration Chain (`FLASK_APP=wsgi:app .venv/bin/flask db history`)
```text
1852ef034c16 -> 7b4e91c2a304 (head), Add Question source_number, answer_source and Exam key_meta_json.
46f48c5f8dca -> 1852ef034c16, Add Question low_confidence and parse_warnings
31d9e89dd694 -> 46f48c5f8dca, Add assets table for browser device storage
4cd5090d8c5a -> 31d9e89dd694, Add TITA fill_blank grading and override columns
668ded671593 -> 4cd5090d8c5a, Add Question option_label_style
d44626a164c3 -> 668ded671593, Add Exam submit_unlock_minutes
272d31e3e471 -> d44626a164c3, Add Question difficulty and passage
cacad2bc285d -> 272d31e3e471, Add rev, partial index, error dedup, timezone, is_demo
<base> -> cacad2bc285d, Baseline multi-user schema
```

### 4. Part 2 — Private SNAP Golden Regression & 13-Page Local Parse Timing
- Test command: `.venv/bin/python -m pytest -v tests/test_snap_private_golden.py` -> `1 passed in 1.94s`
- Explicit 13-page parse timing benchmark (`tests/private_fixtures/snap_mock.private.pdf`): `LOCAL_13PAGE_PARSE_TIME: 1.697s for 60 Qs (13 pages)`
- Golden JSON written to gitignored `deploy_report/snap_parse.json` (`60` entries: `SNAP General English: 15`, `Analytical & Logical Reasoning: 25`, `QA, DI & Data Sufficiency: 20`; strategy `POSITIONAL`; key checks pos 11 `A`, Q11 `B`, Q15 `C`, Q44 `C`, Q58 `D`, Q53 `None`; exact 6 flagged items `[(8, 8), (10, 10), (11, 10), (30, 29), (31, 30), (47, 46)]`; 0 `[FORMAT ISSUE` leaks).

### 5. Part 6 — 15-Layout Synthetic Benchmark Results & Known Limits
Command: `.venv/bin/python -m pytest -vs tests/test_multi_layout_benchmark.py`
```text
1_two_col_cat                    | Q: 4/4 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
2_neet_numeric_opts              | Q: 4/4 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
3_single_row_opts                | Q: 4/4 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
4_passage_4q_2pages              | Q: 4/4 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
5_question_split_pages           | Q: 2/2 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
6_headers_footers_watermark      | Q: 3/3 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
7_diagram_between_stem_and_opts  | Q: 1/1 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
8_scanned_image_only_page        | Q: 1/1 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
9_hyphenated_wraps               | Q: 2/2 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
10_roman_statements              | Q: 2/2 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
11_numbered_list_stem            | Q: 2/2 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
12_match_following_table         | Q: 2/2 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
13_compact_key_table             | Q: 6/6 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
14_key_with_gaps                 | Q: 4/4 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
15_devanagari_text               | Q: 2/2 (100.0%) | Opt: 100.0% | Key: 100.0% | Extra: True
NATIVE AGGREGATE (14 layouts): Q=100.0% Opt=100.0% Key=100.0%
1 passed in 3.19s
```
**Known Limits:**
1. **Scanned / image-only PDFs (`8_scanned_image_only_page`):** Requires `pytesseract` + system `tesseract` binary (and language packs such as `hin` for scanned Devanagari); when `tesseract` is missing (such as minimal cloud images without system packages) or OCR yields garbled text, ExamForge falls back to low-confidence full-page / manual region snapshot crops.
2. **Legacy non-Unicode Hindi / KrutiDev PDFs:** Custom non-Unicode legacy encodings require font mapping that PyMuPDF cannot decode; UTF-8 Unicode Devanagari PDFs extract at 100%.
3. **2-column PDFs with interleaved mid-column banners:** Narrow left-aligned sub-banners beside right-column text stay in column-major order unless explicitly full-width or anchored as `=== ANSWER KEY ===` / `SECTION:` below overlapping right-column blocks (`_order_blocks_column_aware`).
4. **Heavy vector diagrams drawn purely as raw PDF drawing paths without nearby raster images** do not automatically crop unless missing-option/snapshot heuristics trigger, in which case the user draws the bbox crop directly in Review/Triage.

### 6. Part 7 — GitHub CI & PythonAnywhere Deployment Verification
```text
$ gh run watch 46968071010 --exit-status
✓ Run CI (46968071010) completed with 'success' (49s)

PythonAnywhere Bash Console (`bash ~/examforge/scripts/pa_update.sh`):
INFO  [alembic.runtime.migration] Running upgrade 1852ef034c16 -> 7b4e91c2a304, Add Question source_number, answer_source and Exam key_meta_json.
==> Reload triggered via /var/www/jatin0812_pythonanywhere_com_wsgi.py
==> Updated successfully to commit 1d0d4c0

$ git -C ~/examforge ls-files | grep -i -E "snap|sibm|\.pdf$"
audit_report/03_Screens_and_UI_Review.pdf
audit_report/04_Parser_Accuracy_Report.pdf
audit_report/05_Code_Reference.pdf
audit_report/06_Issues_and_Risks.pdf
tests/test_pdf_snap_regression.py
tests/test_snap_private_golden.py

GET https://jatin0812.pythonanywhere.com/health -> {"db":true,"status":"ok","version":"2.6.0"}
GET https://jatin0812.pythonanywhere.com/api/import/sample-pdf -> HTTP 200 (40902 bytes, ExamForge_Sample_V1_1_All_Types.pdf, 5 pages, 24 questions)
GET https://jatin0812.pythonanywhere.com/api/import/generator-prompt -> HTTP 200 (ExamForge_AI_Formatter_Prompt_V1_1.txt, 57 lines)
tail -n 50 /var/log/jatin0812.pythonanywhere.com.error.log -> Last entry remains historical `2026-12-02 13:58:22,987: OSError: write error`; 0 new errors/OOMs/timeouts during v2.6.0 deploy, reload, /health, and downloads.
```
**Unverified Live Item (NOT DONE):** Interactive live file upload (`live_align_fixture.pdf` triage -> align -> publish and `live_13page_benchmark.pdf` parse timing) on `https://jatin0812.pythonanywhere.com/#/take-test` was blocked by MCP `chrome_devtools/upload_file` workspace-root path restriction and the user `evaluate_script` deny rule. Local Playwright + Flask on commit `1d0d4c0` and the 13-page parse (`1.697s`) verified these code paths prior to push.

---

## Visual Evidence & Screenshots (Light & Dark, 1440x900 & 390x844, 0 `axe-core` Violations)

All screenshots below are saved under `audit_report/screenshots/`.

### Triage Stage 1 & "Text I couldn't place"
- Light `1440x900`: [triage_unassigned_1440_light.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/triage_unassigned_1440_light.png)
- Dark `1440x900`: [triage_unassigned_1440_dark.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/triage_unassigned_1440_dark.png)
- Light `390x844`: [triage_unassigned_390_light.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/triage_unassigned_390_light.png)
- Dark `390x844`: [triage_unassigned_390_dark.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/triage_unassigned_390_dark.png)

### Answer-Key Alignment Step
- Light `1440x900`: [align_key_1440_light.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/align_key_1440_light.png)
- Dark `1440x900`: [align_key_1440_dark.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/align_key_1440_dark.png)
- Light `390x844`: [align_key_390_light.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/align_key_390_light.png)
- Dark `390x844`: [align_key_390_dark.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/align_key_390_dark.png)

### In-Test Low-Confidence Warning Symbol & Missing-Option Placeholders + Click-to-Zoom Crop
- Light `1440x900`: [runner_missing_opts_1440_light.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/runner_missing_opts_1440_light.png)
- Dark `1440x900`: [runner_missing_opts_1440_dark.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/runner_missing_opts_1440_dark.png)
- Light `390x844`: [runner_missing_opts_390_light.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/runner_missing_opts_390_light.png)
- Dark `390x844`: [runner_missing_opts_390_dark.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/runner_missing_opts_390_dark.png)

### Downloadable Sample V1.1 PDF Opened (Page 1 Legend & Page 2 Sample Questions)
- Page 1 Legend: [sample_pdf_page1.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/sample_pdf_page1.png)
- Page 2 Passage / Questions: [sample_pdf_page2.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/sample_pdf_page2.png)

### Prompt 10 Section E — IndexedDB Device Storage & Missing-Image Restore
- Settings Device Storage (Light `1440x900`): [07_settings_device_storage_light_1440x900.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/07_settings_device_storage_light_1440x900.png)
- Settings Device Storage (Dark `390x844`): [07_settings_device_storage_dark_390x844.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/07_settings_device_storage_dark_390x844.png)
- Missing Image Restore Card (Light `1440x900`): [08_missing_image_restore_light_1440x900.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/08_missing_image_restore_light_1440x900.png)
- Missing Image Restore Card (Dark `390x844`): [08_missing_image_restore_dark_390x844.png](file:///Users/jatinchakrabarty/Downloads/WTC/audit_report/screenshots/08_missing_image_restore_dark_390x844.png)
