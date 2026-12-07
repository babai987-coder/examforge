# ExamForge UX Learnability & Calmness Checklist

Prompt 21 targets **understandability in 5 seconds** and **core workflow mastery in 30 seconds** without removing any existing feature or hurting speed budgets.

## Automated Checks (Verified per Screen)

| Screen | 5-Second Question (H1 + Primary CTA + Max-Width <= 1120px) | 30-Second Learnability Cue | Help Popover / Coach Mark | Status |
|---|---|---|---|---|
| **Dashboard** (`#/`) | `Your Study Dashboard` + `Open My Arena` / `Resume Test`, hero metrics (`ef-tabular`), plain chart titles | First-run 4-step auto-ticked checklist (`Upload -> Test -> Mistakes -> Arena`), calm `<ef-empty-state>` | `"How this works"` popover on header | [x] Automated + Axe Light/Dark |
| **Take Test** (`#/take-test`) | `Take Test` + exam duration `<ef-segmented>`, drag/drop PDF or Markdown editor | 3-step import breadcrumb (`1. Uploaded -> 2. Triage/Align/Review -> 3. Publish Test`) | `"How this works"` popover on header | [x] Automated + Axe Light/Dark |
| **Exam Runner** (`#/exam/:id`) | Distraction-free dark header: Q counter, sync badge, tabular countdown, Submit button | Clear option cards, live word counter on written answers, single-key shortcuts (`N`, `M`) | `"How this test runner works"` popover | [x] Automated + Axe Light/Dark |
| **Solutions** (`#/solutions`) | `Answers & Solutions` + attempt selector + Answer Key/Solutions actions | Segmented filters (`All / Wrong / Skipped / Correct / Marked / Needs Review`) | `"How this works"` popover on header | [x] Automated + Axe Light/Dark |
| **Error Analysis** (`#/errors`) | `Error Analysis` + `Practice these mistakes (N)` primary CTA + 4 status stat chips | Exam->Subject accordions (first open), compact 2-line preview cards, filter sheet, One-by-One Quick Review modal | `"How this works"` popover + 3-step dismissible coach marks | [x] Automated + Axe Light/Dark |
| **My Arena** (`#/arena`) | Greeting + `You have X task(s) left today` + `<ef-progress-ring>` + streak chip | 6 clean tabs (`Today`, `Subjects`, `Week`, `Manifest`, `Notes`, `Progress`), progressive disclosures, focus drawers (`ef-sheet`) | `"How My Arena works"` popover + 3-step dismissible coach marks | [x] Automated + Axe Light/Dark |
| **Notes -> PDF** (`#/notes-pdf`) | `Notes -> PDF` + `Export PDF` primary CTA + word/page counter | Slide-over `PDF Page Setup` `<ef-sheet>`, live sanitized split preview, device-scoped drafts | `"How Notes -> PDF works"` popover | [x] Automated + Axe Light/Dark |
| **How to Use** (`#/help`) | `How to Use ExamForge` + filterable topic cards (`Upload -> Take -> Score -> Master`) | Instant `#helpSearchInput` topic search + Format V1.1 sample download | `"How this works"` popover on header | [x] Automated + Axe Light/Dark |
| **Settings & Data** (`#/settings`) | `Settings & Data` grouped into `Appearance`, `Scoring Defaults`, `Per-Type Marks & Study Options`, `Device Storage` | Clear 3-card field grouping without dense 15-field slabs | `"How this works"` popover on header | [x] Automated + Axe Light/Dark |
| **Admin Console** (`#/admin`) | PIN Lock screen (`Unlock with Admin PIN`) -> `Admin Console` tabs | Explicit idle/max unlock timer bar + segregated tabs | `"How this works"` popover on header | [x] Automated + Axe Light/Dark |

---

## Owner Manual Review Checklist (Fill-In After Walkthrough)
- [ ] **First impression (5s test):** Open `Dashboard`, `My Arena`, and `Error Analysis` on both desktop and phone — verify the primary action stands out within 5 seconds without visual noise.
- [ ] **First-time flow (30s test):** Create a test student account -> verify 4-step checklist auto-ticks as you upload, submit, review an error, and add a task in My Arena.
- [ ] **Dark mode comfort:** Toggle Low-Glare Dark Mode across `#/`, `#/errors`, `#/arena`, `#/notes-pdf` in evening lighting and confirm soft navy elevation feels restful.
- [ ] **Mobile thumb reach (`390x844`):** Verify bottom nav + `"More"` sheet and all primary buttons/toggles feel spacious and easy to tap.

