# ExamForge Format V1.2 Specification (STEM, ML & Deep Learning)

Format **V1.2** extends Format V1 and V1.1 cleanly with full support for rich STEM Markdown, LaTeX math, runnable-looking (never executed) code blocks, tables, confusion matrices, interactive charts, Mermaid & GNN graph diagrams, shared context groups, hierarchical taxonomy (`topic_path`), tags, year/source metadata, and rubric-graded short/long written answers. Format V1 and V1.1 files continue to work unchanged.

---

## 1. Document Header

Place metadata lines at the top before headings or `Q1.`:

```markdown
FORMAT: V1.2
EXAM TITLE: Deep Learning & ML Comprehensive Mock (30 Q)
EXAM TYPE: 1h
MARKS PER CORRECT: 4
NEGATIVE MARKING: 1
SUBMIT UNLOCK: 0
```

Alternatively use a top-level `# Test Title` heading.

---

## 2. Section & Topic Hierarchy (`topic_path`)

Headings outside fenced code blocks set the taxonomy path automatically:

- `## Deep Learning` -> `subject = "Deep Learning"`
- `### CNN` -> `topic_path = "Deep Learning / CNN"`, `topic = "CNN"`
- `#### Pooling` -> `topic_path = "Deep Learning / CNN / Pooling"`, `topic = "Pooling"`

You can also override per question with `[Topic: Deep Learning / CNN / Pooling]` or `{topic_path="Deep Learning / CNN / Pooling"}`.

---

## 3. Shared Context Groups (`:::group ... :::`)

Share a Verbal Reading Comprehension passage, Decision Making caselet, Data Interpretation dataset/table/chart, architecture description, or figure across consecutive questions without duplicating text:

```markdown
:::group 10-12 title="Residual Block Passage (Q10-Q12)"
Consider $y = \mathcal{F}(x, \{W_i\}) + x$ where $x \in \mathbb{R}^{32 \times 64 \times 28 \times 28}$.
:::
```

Specify the question range `<start>-<end>` right after `:::group` (e.g. `:::group 1-3 title="DI: Sales Share"`), and place GFM tables or ```` ```chart ```` blocks cleanly inside the group fence. Classic `Passage (Q. 10-12):` syntax is also supported and stored cleanly as a shared group. For DI quarter labels (`Q1:`–`Q4:`), keep them in a Markdown pipe table or on one inline line rather than letting `Q4:` start a wrapped continuation line.

---

## 4. Question Syntax & Attribute Tags

Questions start with `Q1.`, `Q2.`, or `1.`, `2.` and support BOTH bracket tags `[Key: Val]` and brace attributes `{key=val ...}`:

- **Choice types:** `mcq` (`single_correct`), `msq` / `multi` (`multiple_correct`), `tf` (`true_false`), `assertion_reason`, `match_following`, `passage` (2 to 10 contiguous options `A)`–`J)` one per line; never place `---` directly below an option).
- **Grammar, Blanks & PYQs:** Use `<u>phrase</u>` or `++phrase++` for underlines, `_____` (3+ underscores; multi-blank keys use `ans1 ;; ans2`), and `(1)`/`(2)` or `I.`/`II.` for inner numbered statements. Store exam provenance in `year=2024 source="SNAP 2024"` rather than cluttering stems.
- **Typed auto-graded (`tita`, `fill_blank`):**
  - Numbers with tolerance, scientific notation, sig figs, units: `1.5e-4`, `25%`, `120 ms`, `3.14 ±0.05`, `0.693 [SigFigs: 3]`
  - Tensor shapes / tuples: `answer_kind=tuple` -> `(32, 64, 28, 28)` (matches `32x64x28x28`, `32 × 64 × 28 × 28`)
  - Unordered sets: `answer_kind=set` or `;unordered` -> `SGD | AdamW | RMSprop ;unordered`
  - Matrices: `answer_kind=matrix` -> `[[1, 0], [0, 1]]` or `1 0; 0 1`
- **Written types (`short_answer`, `long_answer`):**
  - Specify `{type=short_answer marks=4 word_min=20 word_max=150}` or `{type=long_answer marks=6 word_min=60 word_max=350}`
  - Provide `Model answer:` and bulleted `Rubric:` with point marks and hint `[keywords: ...]`:

```markdown
Q5. Explain vanishing gradients in sigmoid activations. {type=short_answer marks=4 word_min=20 word_max=150 tags="backprop,activations" year=2025 source="ExamForge Bank"}
Model answer: Sigmoid derivative $\sigma'(z) = \sigma(z)(1-\sigma(z)) \le 0.25$, so chaining many layers shrinks gradients exponentially.
Rubric:
- State $\sigma'(z) \le 0.25$ bound (2m) [keywords: 0.25, derivative]
- Explain exponential shrinkage across depth (2m) [keywords: chain rule, vanishing]
```

---

## 5. Rich Media Blocks (`content_format = 'md'`)

- **Math (Pandoc dollar rule):** `$x^2$` inline, `$$...$$` display (`₹5 and $10` renders literally as currency).
- **Code blocks:** ```` ```python ```` (supported: `python`, `javascript`, `typescript`, `java`, `c`, `cpp`, `sql`, `bash`, `json`, `yaml`, `r`, `matlab`, `latex`). Lines inside code fences never split questions.
- **GFM tables & Confusion Matrix:** standard `| col |` tables or ```` ```confusion ```` JSON (`{"labels":["Pos","Neg"],"matrix":[[45,5],[3,47]]}`).
- **Charts (```` ```chart ````):** schema-validated Chart.js JSON (`line`, `bar`, `scatter`, `pie`, max 2,000 points, optional `xLabel`, `yLabel`, and `yScale: "logarithmic"`). Accepts both flat `{"type":"pie","labels":[...],"datasets":[...]}` and standard nested `{"type":"pie","data":{"labels":[...],"datasets":[...]}}`. Any `QuestionGroup` mentioning `pie chart` alongside a 2+ column `%` Markdown table is also auto-enriched with an interactive pie chart on repair/backfill.
- **Diagrams:** ```` ```mermaid ```` (`flowchart`, `sequence`, `class`, `state`), ```` ```graph ```` (`{directed, layout: "circular"|"force"|"layers", nodes, edges}`), and sanitized ```` ```svg ````.
- **Local/ZIP Figures:** `![Clear alt text](images/plot.png "Optional caption")` or `fig:KEY`. Always provide descriptive alt text.

---

## 6. Answer Key & Solutions

```markdown
=== ANSWER KEY ===
1. B
2. (32, 64, 14, 14)
3. AdamW | RMSprop | SGD ;unordered

=== SOLUTIONS ===
S1. Answer: B. Multi-paragraph explanations are preserved across blank lines.
Takeaway: One short sentence stating the rule or formula, maximum 140 characters.
```

You can also use `Rule:`, `Key idea:`, or `Remember:` lines inside an `S<n>.` block (or inline under `Explanation:`); ExamForge parses them directly into `questions.takeaway`.

