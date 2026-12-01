# ExamForge Audit Summary

**Audit Date:** 2026-11-30 07:22:10 | **Mode:** Read-Only Audit (Zero code/data modified)

## Deliverables (`/audit_report/`)
1. `01_Overview_and_Architecture.pdf`
2. `02_Feature_Checklist_and_Test_Results.pdf`
3. `03_Screens_and_UI_Review.pdf`
4. `04_Parser_Accuracy_Report.pdf`
5. `05_Code_Reference.pdf`
6. `06_Issues_and_Risks.pdf`

## Test Pass / Fail Totals
- **Automated `pytest` + 10-PDF Corpus + JS Global Check (`run_checks.py`):** **21 passed, 0 failed** (`12.18s`)
- **Hand-Calculated Scoring Cases:** **5 / 5 passed**
- **Upload Hardening Cases:** **5 / 5 blocked with HTTP 400** (note: corrupt PDF leaked temp path in message -> ISS-002)
- **Format V1 + Edge Case Parser Bench:** **7 / 8 questions parsed** (Physics 2/2, Chemistry 3/3, Edge Cases 2/3)
- **Live Browser Screenshots / Lighthouse / Linters:** **NOT TESTED** (Playwright, Lighthouse, ruff/flake8/mypy not installed; Chrome DevTools remote debugging disabled)

## Top 10 Most Serious Issues
1. **ISS-004 (High):** `/uploads/<filename>` checks login but not per-user ownership (potential IDOR).
2. **ISS-001 (High):** `migrations/` directory missing (`flask db init` not run).
3. **ISS-003 (High):** `Edge_Cases_Mixed.pdf` missed Q1 and failed to flag duplicate Q3 in `summary_banner`.
4. **ISS-002 (Medium):** Corrupt PDF upload leaks internal temp path in JSON error response.
5. **ISS-005 (Medium):** CDN libraries lack local `static/vendor/` fallbacks for offline first boot.
6. **ISS-006 (Medium):** Playwright, Lighthouse, and linters not installed; browser E2E not executed.
7. **ISS-007 (Medium):** `app.create_app` is 1,044 lines; 8 swallowed `except: pass` blocks found.
8. **ISS-008 (Low):** Format V1 `[Topic: ...]` / `[Difficulty: ...]` tags remain in question text.
9. **ISS-009 (Low):** Cookie-authenticated JSON APIs lack explicit CSRF token validation.
10. **ISS-010 (Low):** Soft-deleting an exam does not reclaim `user.storage_bytes`.

## PDF Verification Results
- `01_Overview_and_Architecture.pdf`: 11 pages, 195.8 KB, 15,502 selectable chars, blank pages: None
- `02_Feature_Checklist_and_Test_Results.pdf`: 5 pages, 125.1 KB, 12,072 selectable chars, blank pages: None
- `03_Screens_and_UI_Review.pdf`: 2 pages, 109.4 KB, 2,515 selectable chars, blank pages: None
- `04_Parser_Accuracy_Report.pdf`: 2 pages, 151.8 KB, 1,884 selectable chars, blank pages: None
- `05_Code_Reference.pdf`: 127 pages, 1459.8 KB, 380,807 selectable chars, blank pages: None
- `06_Issues_and_Risks.pdf`: 3 pages, 113.3 KB, 4,774 selectable chars, blank pages: None
