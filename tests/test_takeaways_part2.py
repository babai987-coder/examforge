"""Part 2 tests: Takeaway extraction (>=50 sentence-pick cases), Jaccard dedupe, Markdown & PDF V1.x importer extraction."""

from __future__ import annotations

from services.importers.markdown_importer import parse_markdown
from services.importers.pdf_importer import PdfImporter
from services.takeaways import (
    dedupe_takeaways,
    extract_author_takeaway,
    resolve_question_takeaway,
    split_sentences,
    trim_preserving_math,
)


# 54 diverse sentence-pick test cases across Maths, Physics, Language, ML, no explanation,
# author lines, abbreviations (e.g., i.e., Fig., Eq.), decimals, $math$ preservation, and Devanagari.
SENTENCE_PICK_CASES = [
    # --- Priority & empty/none (5 cases) ---
    ("none_empty", "", "single_correct", None, None, None, None, "", "none"),
    ("none_ws", "   \n  ", "single_correct", None, None, None, None, "", "none"),
    ("user_overrides_all", "Rule: Always check sign.", "single_correct", None, "My custom rule", "user", "Author field", "My custom rule", "user"),
    ("author_field_overrides_auto", "Step 1. Do algebra. Always verify roots.", "single_correct", None, None, None, "Check extraneous roots.", "Check extraneous roots.", "author"),
    ("author_takeaway_in_exp", "Step 1. Compute $x$.\nTakeaway: Never divide by zero.", "single_correct", None, None, None, None, "Never divide by zero.", "author"),
    ("author_rule_in_exp", "We simplify the sum.\nRule: Linearity of expectation always holds.", "single_correct", None, None, None, None, "Linearity of expectation always holds.", "author"),
    ("author_key_idea_in_exp", "Consider triangle ABC.\nKey idea: Equal angles subtend equal sides.", "single_correct", None, None, None, None, "Equal angles subtend equal sides.", "author"),
    ("author_remember_in_exp", "First factorize.\nRemember: Always test boundary values x=0 and x=1.", "single_correct", None, None, None, None, "Always test boundary values x=0 and x=1.", "author"),

    # --- Maths (10 cases) ---
    ("math_quadratic_rule", "Given $x^2 - 5x + 6 = 0$. Let $a = 1$. Therefore the sum of roots always equals $-b/a = 5$.", "single_correct", None, None, None, None, "equals $-b/a = 5$", "auto"),
    ("math_vieta", "Step 1: Expand terms. Remember that Vieta's theorem links root products directly to $c/a$.", "single_correct", None, None, None, None, "Vieta's theorem", "auto"),
    ("math_log_domain", "Let $y = \\ln(x)$. By definition, the domain of a logarithm always requires strictly positive arguments $x > 0$.", "single_correct", None, None, None, None, "strictly positive", "auto"),
    ("math_trig_id", "We have $\\sin\\theta = 0.6$. The fundamental Pythagorean identity means $\\sin^2\\theta + \\cos^2\\theta = 1$.", "single_correct", None, None, None, None, "\\sin^2\\theta", "auto"),
    ("math_mod_arith", "Consider $7^k$. Note that Fermat's theorem guarantees $a^{p-1} \\equiv 1 \\pmod p$ whenever $\\gcd(a,p)=1$.", "single_correct", None, None, None, None, "Fermat's theorem", "auto"),
    ("math_ineq_amgm", "Step 1. Substitute $a,b$. By principle of AM-GM, $(a+b)/2 \\ge \\sqrt{ab}$ holds for all non-negative reals.", "single_correct", None, None, None, None, "AM-GM", "auto"),
    ("math_matrix_det", "Let A be 2x2. A square matrix is invertible only if its determinant $\\det(A) \\ne 0$.", "single_correct", None, None, None, None, "only if", "auto"),
    ("math_eigen_trace", "Given eigenvalues 2 and 5. The trace of any square matrix always equals the sum of its eigenvalues.", "single_correct", None, None, None, None, "sum of its eigenvalues", "auto"),
    ("math_prob_bayes", "Let event E occur. Bayes theorem states $P(A|B) = P(B|A)P(A)/P(B)$ for conditioning.", "single_correct", None, None, None, None, "Bayes theorem", "auto"),
    ("math_deriv_chain", "Consider $f(g(x))$. The chain rule requires multiplying outer derivative at $g(x)$ by $g'(x)$.", "single_correct", None, None, None, None, "chain rule", "auto"),

    # --- Physics (10 cases) ---
    ("phys_newton2", "Given m = 2 kg and a = 3 m/s^2. Newton's second law always gives net force $F = ma$.", "single_correct", None, None, None, None, "Newton's second law", "auto"),
    ("phys_ohm", "Consider a resistor. By Ohm's law $V = IR$ holds whenever temperature stays constant.", "single_correct", None, None, None, None, "$V = IR$", "auto"),
    ("phys_mirror", "Given R = 20 cm. Remember the paraxial mirror formula always sets $1/f = 1/v + 1/u$.", "single_correct", None, None, None, None, "$1/f = 1/v + 1/u$", "auto"),
    ("phys_gauss", "Let charge be q inside cube. Gauss's law states total electric flux equals $q/\\varepsilon_0$.", "single_correct", None, None, None, None, "electric flux equals", "auto"),
    ("phys_kepler", "We have planet orbit. Kepler's third law means $T^2 \\propto a^3$ for central gravity.", "single_correct", None, None, None, None, "$T^2 \\propto a^3$", "auto"),
    ("phys_bernoulli", "Step 1. Track streamlines. Bernoulli's principle shows static pressure drops whenever flow speed rises.", "single_correct", None, None, None, None, "Bernoulli's principle", "auto"),
    ("phys_lenz", "Consider coil flux change. Lenz's law implies induced current always opposes the change in flux.", "single_correct", None, None, None, None, "Lenz's law", "auto"),
    ("phys_photoelectric", "Let light hit metal. Note that stopping potential depends only on frequency, never intensity.", "single_correct", None, None, None, None, "never intensity", "auto"),
    ("phys_doppler", "Given source speed 10 m/s. Hence observed pitch rises whenever source moves toward the listener.", "single_correct", None, None, None, None, "toward the listener", "auto"),
    ("phys_thermo_carnot", "Consider reversible cycle. The Carnot theorem proves maximum efficiency $\\eta = 1 - T_c/T_h$.", "single_correct", None, None, None, None, "Carnot theorem", "auto"),

    # --- ML & Deep Learning (10 cases) ---
    ("ml_conv_out", "Given H=32, K=3. Therefore CNN spatial output size follows the formula $O = \\lfloor (W - K + 2P)/S \\rfloor + 1$.", "tita", None, None, None, None, "\\lfloor (W - K + 2P)/S", "auto"),
    ("ml_bn_eval", "During training batch stats normalize activations. In inference mode BatchNorm must use running mean and variance.", "single_correct", None, None, None, None, "must use running mean", "auto"),
    ("ml_resnet", "Deep nets suffer degradation. Residual skip connections $y = F(x) + x$ allow gradients to flow directly across layers.", "single_correct", None, None, None, None, "$y = F(x) + x$", "auto"),
    ("ml_softmax_temp", "Let logits z be large. Subtracting $\\max(z)$ before $\\exp$ guarantees numerical stability in softmax.", "single_correct", None, None, None, None, "numerical stability", "auto"),
    ("ml_attention_scale", "Consider dot products $QK^T$. Scaling by $1/\\sqrt{d_k}$ prevents vanishing softmax gradients for large $d_k$.", "single_correct", None, None, None, None, "$1/\\sqrt{d_k}$", "auto"),
    ("ml_adamw", "L2 penalty interacts with adaptive step sizes. AdamW decouples weight decay directly from the gradient update rule.", "single_correct", None, None, None, None, "decouples weight decay", "auto"),
    ("ml_dropout_scale", "Let drop prob be p. Inverted dropout scales active units by $1/(1-p)$ during training so inference stays unchanged.", "single_correct", None, None, None, None, "$1/(1-p)$", "auto"),
    ("ml_auc_roc", "Step 1: Sort predictions. Note that ROC-AUC measures ranking probability that a random positive outranks a negative.", "single_correct", None, None, None, None, "ROC-AUC", "auto"),
    ("ml_bias_var", "Given high training error and high val error. Underfitting means adding model capacity reduces bias.", "single_correct", None, None, None, None, "Underfitting means", "auto"),
    ("ml_gnn_over", "Stacking too many GCN layers hurts signal. Therefore over-smoothing means node embeddings converge.", "single_correct", None, None, None, None, "over-smoothing", "auto"),

    # --- Language & Grammar (6 cases) ---
    ("lang_subj_verb", "Inspect the phrase closely. Rule of proximity: 'neither A nor B' always takes a verb agreeing with the nearer subject B.", "single_correct", None, None, None, None, "nearer subject B", "auto"),
    ("lang_dangling", "Read the opening participle. An introductory participial phrase must always modify the subject immediately following the comma.", "single_correct", None, None, None, None, "immediately following the comma", "auto"),
    ("lang_subjunctive", "Notice the hypothetical clause. Conditional contrary-to-fact wishes always use 'were' instead of 'was'.", "single_correct", None, None, None, None, "always use 'were'", "auto"),
    ("lang_fewer_less", "Count the nouns carefully. Always use 'fewer' with countable plural nouns and 'less' with uncountable quantities.", "single_correct", None, None, None, None, "countable plural nouns", "auto"),
    ("lang_parallel", "Compare clauses A and B. Correlative conjunctions like 'not only ... but also' require parallel grammatical structures.", "single_correct", None, None, None, None, "parallel grammatical structures", "auto"),
    ("lang_active_concise", "Prefer clear direct verbs over nominalizations to keep prose concise and unambiguous.", "single_correct", None, None, None, None, "concise and unambiguous", "auto"),

    # --- Written answers & worked TITA (5 cases) ---
    ("long_ans_model", "Ignored long background note.", "long_answer", "Multiply Jacobians backward from the loss using the chain rule. Second sentence follows.", None, None, None, "Multiply Jacobians backward", "auto"),
    ("short_ans_model", "Ignored exp.", "short_answer", "Softmax converts arbitrary real logits into a valid probability distribution summing to 1.", None, None, None, "valid probability distribution", "auto"),
    ("tita_worked_formula", "Step 1. Substitute $N=6$. Step 2. Apply formula $\\text{Params} = (K^2 C_{in} + 1) C_{out} = 896$. Final check complete.", "tita", None, None, None, None, "\\text{Params} = (K^2 C_{in} + 1) C_{out} = 896", "auto"),
    ("num_worked_final_rule", "Given rate 0.1 and time 5. Step 1 multiply 0.1 by 5. Always remember interest compounds via $A = P(1+r)^t$.", "numerical", None, None, None, None, "$A = P(1+r)^t$", "auto"),
    ("fill_blank_formula", "Let $a=2, b=3$. Therefore the area is always given by $\\text{Area} = a \\times b$.", "fill_blank", None, None, None, None, "\\text{Area} = a \\times b", "auto"),

    # --- Abbreviations, Decimals, $math$ safety, Devanagari (8 cases) ---
    ("abbrev_eg_ie", "Consider models, e.g. trees or SVMs, i.e. non-linear learners. Always validate out-of-sample error.", "single_correct", None, None, None, None, "validate out-of-sample", "auto"),
    ("abbrev_fig_eq", "See Fig. 2 and Eq. 4 for details. Remember that energy is always conserved in an isolated system.", "single_correct", None, None, None, None, "conserved in an isolated system", "auto"),
    ("decimals_preserved", "Given tolerance 0.005 and factor 3.14159. Therefore round only at the final step to 3.14.", "single_correct", None, None, None, None, "final step to 3.14", "auto"),
    ("list_marker_stripped", "- 1. Always normalize input features before computing Euclidean KNN distances.", "single_correct", None, None, None, None, "Always normalize input features", "auto"),
    ("devanagari_danda", "यहाँ $a = 2$ दिया है। हमेशा याद रखें कि $\\sin^2\\theta + \\cos^2\\theta = 1$ होता है। अंतिम उत्तर 1 है।", "single_correct", None, None, None, None, "\\sin^2\\theta + \\cos^2\\theta = 1", "auto"),
    ("math_boundary_trim", "Always compute gradients carefully using the fundamental multivariable vector calculus chain identity $\\nabla_\\theta \\mathcal{L}(\\theta) = \\frac{1}{N}\\sum_{i=1}^N J_i^T e_i$ across batches.", "single_correct", None, None, None, None, "Always compute gradients carefully", "auto"),
]


def test_at_least_50_sentence_pick_cases_and_invariants():
    """Verify >= 50 sentence-pick cases and ensure math spans stay balanced and length <= 160."""
    assert len(SENTENCE_PICK_CASES) >= 50
    for name, exp, qtype, model_ans, user_txt, user_src, author_f, expected_sub, expected_src in SENTENCE_PICK_CASES:
        txt, src = resolve_question_takeaway(
            user_text=user_txt,
            user_source=user_src,
            author_field=author_f,
            explanation=exp,
            question_type=qtype,
            model_answer=model_ans,
        )
        assert src == expected_src, f"Case {name} expected source {expected_src}, got {src} (txt={txt!r})"
        if expected_sub:
            assert expected_sub in txt, f"Case {name} expected {expected_sub!r} inside {txt!r}"
        else:
            assert txt == ""
        if src == "auto":
            assert len(txt) <= 160, f"Case {name} exceeded 160 chars: {len(txt)}"
            # No unclosed inline $ math delimiter introduced by trimming
            # Count single $ delimiters outside $$...$$:
            no_disp = txt.replace("$$", "")
            assert no_disp.count("$") % 2 == 0, f"Case {name} split inside math delimiter: {txt!r}"


def test_split_sentences_protects_abbrevs_decimals_math_and_devanagari():
    """Abbreviation dots, decimals, inline math sentences, and Devanagari danda split accurately."""
    s1 = split_sentences("See Fig. 3 and Eq. 1.2 (e.g. Case A, i.e. $x = 1.5$). Therefore $y = 2.5$ holds! हिंदी वाक्य पूरा है। अगला वाक्य।")
    assert len(s1) == 4
    assert "Fig. 3" in s1[0] and "$x = 1.5$" in s1[0]
    assert "Therefore $y = 2.5$ holds!" == s1[1]
    assert s1[2].startswith("हिंदी वाक्य पूरा है")
    assert s1[3].startswith("अगला वाक्य")

    trimmed = trim_preserving_math(
        "This rule applies cleanly when evaluating the polynomial $f(x) = a_0 + a_1 x + a_2 x^2 + a_3 x^3$ at boundary points along the interval.",
        limit=85,
    )
    assert len(trimmed) <= 85
    assert trimmed.replace("$$", "").count("$") % 2 == 0


def test_day_dedupe_merges_jaccard_at_least_0_8_and_preserves_sources():
    """Identical or >=0.8 Jaccard takeaways merge into one item carrying all source references; distinct ones remain separate."""
    items = [
        {"question_id": 101, "number": 1, "attempt_id": 10, "exam_id": 1, "exam_title": "Mock A", "text": "Always check that matrix inner dimensions match before multiplying.", "is_error": True, "is_starred": False},
        {"question_id": 102, "number": 4, "attempt_id": 11, "exam_id": 2, "exam_title": "Mock B", "text": "Always check that matrix inner dimensions match before multiplying!", "is_error": True, "is_starred": False},
        {"question_id": 103, "number": 7, "attempt_id": 12, "exam_id": 3, "exam_title": "Mock C", "text": "Always check matrix inner dimensions match before multiplying.", "is_error": False, "is_starred": True},
        {"question_id": 104, "number": 9, "attempt_id": 12, "exam_id": 3, "exam_title": "Mock C", "text": "Softmax subtracts max(logits) for numerical stability.", "is_error": True, "is_starred": False},
        {"question_id": 105, "number": 10, "attempt_id": 12, "exam_id": 3, "exam_title": "Mock C", "text": "", "is_error": True, "is_starred": False},
    ]
    merged = dedupe_takeaways(items, threshold=0.8)
    assert len(merged) == 3  # 1 merged group (x3) + 1 softmax + 1 blank
    g_dim = next(m for m in merged if "inner dimensions" in m["text"])
    assert g_dim["occurrences"] == 3
    assert [s["question_id"] for s in g_dim["sources"]] == [101, 102, 103]
    assert g_dim["is_error"] is True and g_dim["is_starred"] is True


def test_importers_parse_takeaway_rule_key_idea_into_questions_takeaway(tmp_path):
    """Markdown & PDF V1.x S<n> blocks parse Takeaway:/Rule:/Key idea: lines into question.takeaway."""
    md_doc = "\n".join([
        "FORMAT: V1.2",
        "EXAM TITLE: Takeaway Importer Probe",
        "EXAM TYPE: 1h",
        "MARKS PER CORRECT: 4",
        "NEGATIVE MARKING: 1",
        "",
        "## Machine Learning",
        "Q1. What does L1 penalty encourage?",
        "A) Dense weights",
        "B) Sparse weights",
        "C) Higher learning rate",
        "D) Orthogonal layers",
        "",
        "Q2. Why scale dot-product attention?",
        "A) Keep variance at 1",
        "B) Remove bias",
        "C) Shrink batch size",
        "D) Skip normalization",
        "",
        "Q3. Which optimizer decouples weight decay?",
        "A) Momentum",
        "B) Adagrad",
        "C) AdamW",
        "D) Nesterov",
        "",
        "=== ANSWER KEY ===",
        "1. B",
        "2. A",
        "3. C",
        "",
        "=== SOLUTIONS ===",
        "S1. Answer: B. L1 norm pushes exact coordinates to zero.",
        "Takeaway: L1 regularization produces sparse feature weights.",
        "S2. Answer: A. Variance grows linearly with dimension d_k.",
        "Rule: Divide $QK^T$ by $\\sqrt{d_k}$ to stabilize softmax gradients.",
        "S3. Answer: C. Coupled L2 decay varies with adaptive moments.",
        "Key idea: AdamW applies weight decay directly outside Adam's adaptive denominator.",
    ])

    md_parsed = parse_markdown(md_doc)
    qs = md_parsed["questions"]
    assert len(qs) == 3
    assert qs[0]["takeaway"] == "L1 regularization produces sparse feature weights."
    assert qs[1]["takeaway"] == "Divide $QK^T$ by $\\sqrt{d_k}$ to stabilize softmax gradients."
    assert qs[2]["takeaway"] == "AdamW applies weight decay directly outside Adam's adaptive denominator."

    # Verify PDF V1.1 path with the exact same structured S<n> takeaway lines
    import pymupdf

    pdf_path = tmp_path / "v1_takeaways.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    pdf_lines = [
        "FORMAT: V1.1",
        "EXAM TITLE: PDF V1 Takeaway Test",
        "EXAM TYPE: 1 HOUR",
        "TOTAL QUESTIONS: 2",
        "Q1. Mirror equation relates f, u, and v as?",
        "A) 1/f = 1/v + 1/u",
        "B) f = u + v",
        "C) f = uv",
        "D) None",
        "Q2. Derivative of sin(x) is?",
        "A) -cos(x)",
        "B) cos(x)",
        "C) tan(x)",
        "D) sec(x)",
        "=== ANSWER KEY ===",
        "1. A",
        "2. B",
        "=== SOLUTIONS ===",
        "S1. Answer: A. Thin lens uses minus while mirror uses plus.",
        "Takeaway: Mirror formula is always 1/f = 1/v + 1/u.",
        "S2. Answer: B. Standard calculus derivative.",
        "Key idea: d/dx sin(x) = cos(x) and d/dx cos(x) = -sin(x).",
    ]
    for i, ln in enumerate(pdf_lines):
        page.insert_text((45, 45 + i * 16), ln, fontsize=9)
    doc.save(str(pdf_path))
    doc.close()

    importer = PdfImporter(upload_dir=tmp_path, job_id="tk_pdf_job")
    pqs = importer.parse(pdf_path)
    assert len(pqs) == 2
    assert pqs[0]["takeaway"] == "Mirror formula is always 1/f = 1/v + 1/u."
    assert pqs[1]["takeaway"] == "d/dx sin(x) = cos(x) and d/dx cos(x) = -sin(x)."
    assert extract_author_takeaway("Explanation here\nRemember: Check units.") == "Check units."


def test_take_away_spacing_bold_multiline_inline_and_non_false_positive():
    """Find spaced 'take away', bolded colons, dash/multiline/inline forms without matching arithmetic 'take away 5'."""
    assert extract_author_takeaway("Solution step.\nTake away: Always check domain.") == "Always check domain."
    assert extract_author_takeaway("**Take away:** Normalize probabilities first.") == "Normalize probabilities first."
    assert extract_author_takeaway("**Takeaway:** Check boundary conditions.") == "Check boundary conditions."
    assert extract_author_takeaway("**Take away**: Keep denominators nonzero.") == "Keep denominators nonzero."
    assert extract_author_takeaway("- **Take away:** Compare magnitudes before signs.") == "Compare magnitudes before signs."
    assert extract_author_takeaway("> Key take away — Scale dot products by 1/sqrt(d_k).") == "Scale dot products by 1/sqrt(d_k)."
    assert extract_author_takeaway("Take away - Check units first.") == "Check units first."
    assert extract_author_takeaway("### Take away:\nAlways test x = 0.") == "Always test x = 0."
    assert extract_author_takeaway("**Take away**\n- Avoid dividing by zero.") == "Avoid dividing by zero."
    assert extract_author_takeaway("Step 1 gives x=2. Take away: Reject extraneous roots.") == "Reject extraneous roots."
    assert extract_author_takeaway("Explanation note. (Take away: Use chain rule here.)") == "Use chain rule here."
    # Arithmetic subtraction prose must NOT match
    assert extract_author_takeaway("If you take away 5 apples from 12, 7 remain.") is None


def test_markdown_importer_inline_take_away_without_explanation_header_and_day_review_resolution():
    md = """# Title: Quick Test
Q1. Derivative of sin x?
A) cos x
B) -cos x
C) sin x
D) tan x
Take away: Derivative of sin x is always cos x.

=== ANSWER KEY ===
1. A
"""
    qs = parse_markdown(md)["questions"]
    assert len(qs) == 1
    assert qs[0]["options"]["D"] == "tan x"
    assert qs[0]["takeaway"] == "Derivative of sin x is always cos x."
    txt, src = resolve_question_takeaway(
        explanation="",
        question_text="Q1. Note.\nTake away: Remember edge cases.",
    )
    assert src == "author"
    assert txt == "Remember edge cases."


def test_solutions_section_with_qn_headers_and_key_takeaway():
    """Verify === SOLUTIONS === using 'Q1.' / 'Q2.' headers + 'KEY TAKEAWAY:' parses explanations & takeaways."""
    md = """FORMAT: V1.2
EXAM TITLE: XAT Grammar & Reasoning Check
EXAM TYPE: 1h
MARKS PER CORRECT: 1
NEGATIVE MARKING: 0.25

Q1. {type=mcq tags="VALR, Para-Jumble"}
Arrange sentences into a coherent paragraph:
A) 3, 1, 4, 5, 2
B) 3, 4, 1, 5, 2

Q2. {type=mcq tags="VALR, Grammar"}
Identify the grammatically accurate sentence:
A) Wrong sentence
B) Right sentence

=== ANSWER KEY ===
Q1: A
Q2: B

=== SOLUTIONS ===

Q1.
Sentence 3 introduces the physics concept; 1 pivots to membrane theory. Order: 3, 1, 4, 5, 2.
KEY TAKEAWAY: Chain definitional expansions and contrast pivots before fixing the order.

Q2.
Avoid double negatives and match conjunction polarity.
KEY TAKEAWAY: Pair 'different' with 'from' and avoid double negatives.
"""
    res = parse_markdown(md)
    qs = res["questions"]
    assert len(qs) == 2
    assert qs[0]["correct_option"] == "A"
    assert "Sentence 3 introduces the physics concept" in qs[0]["explanation"]
    assert qs[0]["takeaway"] == "Chain definitional expansions and contrast pivots before fixing the order."
    assert qs[1]["correct_option"] == "B"
    assert "Avoid double negatives" in qs[1]["explanation"]
    assert qs[1]["takeaway"] == "Pair 'different' with 'from' and avoid double negatives."



