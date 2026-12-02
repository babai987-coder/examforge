# ExamForge Format V1.1 Specification

Format V1.1 extends Format V1 with variable option counts (2 to 10 contiguous options `A`–`J`), explicit question-type tags (`MCQ`, `MULTI`, `TF`, `TITA`, `FILL`), per-question marking overrides, and typed answer-key syntax. Legacy Format V1 files continue to validate and display `"Format V1 verified"`.

---

## 1. Document Header

Place header lines at the top of the PDF before any `Q1.` line:

```text
FORMAT: V1.1
EXAM TITLE: JEE / CAT Full Mock Test 01
EXAM TYPE: 3 HOURS
TOTAL QUESTIONS: 5
MARKS PER CORRECT: 4.0
NEGATIVE MARKING: 1.0
SUBMIT UNLOCK: 10
```

- `FORMAT: V1.1` (optional; automatically inferred if any V1.1 tag, non-4 option count, `SUBMIT UNLOCK:`, or typed answer syntax is used).
- `EXAM TYPE`: `1 HOUR` (`1h`), `2 HOURS` (`2h`), or `3 HOURS` (`3h`).
- `MARKS PER CORRECT` / `NEGATIVE MARKING`: exam defaults (note: `TITA` and `FILL` questions default negative marking to `0` unless overridden at the type or question level).
- `SUBMIT UNLOCK`: minutes before the end of the exam when the Submit button unlocks (`0` = always unlocked).

---

## 2. Sections & Question Header Tags

Optional section headings apply to subsequent questions:

```text
SECTION: Physics
```

Each question starts with `Q<n>.` followed by optional bracket tags in any order:

```text
Q1. [Topic: Kinematics] [Difficulty: Easy] [Type: MCQ] [Marks: 4] [Negative: 1] Question text...
```

Supported bracket tags:
- `[Topic: <name>]`: topic label (defaults to `General`).
- `[Difficulty: Easy|Medium|Hard]`: difficulty tag.
- `[Type: MCQ|MULTI|TF|TITA|FILL]` (also accepts `single_correct`, `multiple_correct`, `true_false`, `tita`, `fill_blank`, `assertion_reason`, `match_following`, `passage`):
  - `MCQ`: Single correct choice (`2..10` options `A..J`).
  - `MULTI`: Multiple correct choices (`2..10` options `A..J`).
  - `TF`: True / False (`2` options; defaults to `A) True`, `B) False` if omitted).
  - `TITA`: Type In The Answer (no options; numeric or text).
  - `FILL`: Fill in the Blank (no options; use `____` per blank).
- `[Marks: <number>]`: optional per-question positive marks override (`>= 0`).
- `[Negative: <number>]`: optional per-question negative marks override (`>= 0`).

---

## 3. Options (`A`–`J`, 2 to 10 Contiguous)

Choice questions (`MCQ`, `MULTI`, `TF`) must use contiguous options starting from `A`:
- Prefix formats supported: `A) ...` through `J) ...` or `(a) ...` through `(j) ...`.
- Count range: minimum 2 options (`A..B`), maximum 10 options (`A..J`).
- Gaps (e.g. `A, B, D`) or duplicates trigger validation errors.
- Typed questions (`TITA`, `FILL`) must have zero letter options.

---

## 4. `=== ANSWER KEY ===` Section

```text
=== ANSWER KEY ===
1. B
2. A, C, E
3. A
4. 3.5 ±0.1
5. 0.75 | 3/4
6. photosynthesis ;; chloroplast | chloroplasts
```

Syntax by type:
- `MCQ` / `TF`: single letter `A`..`J`.
- `MULTI`: comma-separated letters (`A,C` or `A, C, E`).
- `TITA` (number): exact number (`42`), tolerance suffix (`3.5 ±0.1` or `3.5 +/-0.1`), or accepted alternatives separated by `|` (`0.75 | 3/4`).
- `TITA` / `FILL` (text): exact phrase, alternatives separated by `|` (`chloroplast | chloroplasts`), or ordered multi-blank groups separated by `;;` matching blank order (`blank1 ;; blank2 | alt2`).

---

## 5. `=== SOLUTIONS ===` Section

Every numbered question should have a matching `S<n>.` solution entry whose `Answer:` matches the `=== ANSWER KEY ===` section:

```text
=== SOLUTIONS ===
S1. Answer: B. Short explanation of why B is correct.
S2. Answer: A, C, E. Multi-select reasoning.
S3. Answer: A. Statement is true.
S4. Answer: 3.5 ±0.1. Rounded to one decimal place.
S5. Answer: 0.75 | 3/4. Equivalent rational value.
S6. Answer: photosynthesis ;; chloroplast | chloroplasts. First blank is the process, second is the organelle.
```

---

## 6. Validation Banners

- Legacy V1 PDFs (4 options `A..D`, no V1.1 tags/syntax) with zero errors display **`Format V1 verified`**.
- V1.1 PDFs with zero errors display **`Format V1.1 verified`**.
- Any mismatch, gap, duplicate option, invalid tag, missing key/solution, or blank count mismatch produces an explicit diagnostic banner listing the errors.

