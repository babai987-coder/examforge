"""Part 6: 15-layout synthetic original-text parser accuracy benchmark."""

from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import pymupdf

from services.importers.pdf_importer import PdfImporter


def _new_doc_with_lines(pages_lines: list[list[str]], font_size: float = 10.5) -> bytes:
    doc = pymupdf.open()
    for lines in pages_lines:
        p = doc.new_page(width=595, height=842)
        y = 48
        for ln in lines:
            p.insert_text((44, y), ln, fontsize=font_size)
            y += 16
    return doc.tobytes()


def _build_two_col_cat_pdf() -> bytes:
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_text((40, 36), "EXAM TITLE: Synthetic Two-Column Layout", fontsize=11)
    left = [
        "Q1. Which gas is most abundant in air?",
        "A) Nitrogen",
        "B) Neon",
        "C) Argon",
        "D) Krypton",
        "Q2. What is 12 multiplied by 8?",
        "A) 84",
        "B) 96",
        "C) 104",
        "D) 88",
    ]
    right = [
        "Q3. Which planet has prominent icy rings?",
        "A) Mercury",
        "B) Venus",
        "C) Saturn",
        "D) Mars",
        "Q4. What is the cube root of 27?",
        "A) 2",
        "B) 3",
        "C) 4",
        "D) 9",
    ]
    y = 66
    for ln in left:
        p.insert_text((40, y), ln, fontsize=10)
        y += 16
    y = 66
    for ln in right:
        p.insert_text((315, y), ln, fontsize=10)
        y += 16
    y_key = 280
    for ln in ["=== ANSWER KEY ===", "1. A", "2. B", "3. C", "4. B"]:
        p.insert_text((40, y_key), ln, fontsize=10)
        y_key += 16
    return doc.tobytes()


def _build_neet_numeric_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Synthetic NEET Numeric Options",
            "1. Which blood cells carry oxygen via hemoglobin?",
            "(1) Platelets",
            "(2) Erythrocytes",
            "(3) Leukocytes",
            "(4) Monocytes",
            "2. What is the SI unit of electrical resistance?",
            "(1) Watt",
            "(2) Volt",
            "(3) Joule",
            "(4) Ohm",
            "3. Which organelle generates ATP inside eukaryotic cells?",
            "(1) Mitochondrion",
            "(2) Golgi apparatus",
            "(3) Lysosome",
            "(4) Vacuole",
            "4. At what Celsius temperature does pure water freeze at 1 atm?",
            "(1) -4",
            "(2) 4",
            "(3) 0",
            "(4) 100",
            "=== ANSWER KEY ===",
            "1. 2",
            "2. 4",
            "3. 1",
            "4. 3",
        ]
    ])


def _build_single_row_opts_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Single Row Options Benchmark",
            "Q1. What is 15 + 25?",
            "A) 30    B) 40    C) 45    D) 50",
            "Q2. Which continent contains the Sahara Desert?",
            "A) Asia    B) Europe    C) Africa    D) Oceania",
            "Q3. How many sides does a regular hexagon have?",
            "A) 5    B) 6    C) 7    D) 8",
            "Q4. What is the chemical symbol for Sodium?",
            "A) So    B) Sd    C) Na    D) K",
            "=== ANSWER KEY ===",
            "1. B",
            "2. C",
            "3. B",
            "4. C",
        ]
    ])


def _build_passage_2pages_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Multi-Page Passage Benchmark",
            "Passage (Q. 1-4): Tidal turbines harvest kinetic energy from predictable ocean currents driven by",
            "lunar gravity. Unlike wind gusts, submerged current speeds shift smoothly over twelve-hour cycles,",
            "allowing coastal grids to forecast baseline generation weeks ahead with minimal storage overhead.",
            "Q1. What force primarily drives the ocean currents described in the passage?",
            "A) Geothermal vents",
            "B) Lunar gravity",
            "C) Solar flares",
            "D) Tectonic drift",
            "Q2. Why do submerged tidal currents ease grid forecasting?",
            "A) Their speeds vary over predictable twelve-hour cycles",
            "B) They freeze during winter",
            "C) They depend solely on wind gusts",
            "D) They reverse every five seconds",
        ],
        [
            "Q3. How is storage overhead affected by predictable tidal cycles?",
            "A) It doubles every day",
            "B) It becomes impossible",
            "C) It stays minimal",
            "D) It requires fossil backup always",
            "Q4. Which medium do tidal turbines operate within?",
            "A) Upper stratosphere",
            "B) Submerged ocean currents",
            "C) Desert sand dunes",
            "D) Dry riverbeds",
            "=== ANSWER KEY ===",
            "1. B",
            "2. A",
            "3. C",
            "4. B",
        ],
    ])


def _build_split_question_pdf() -> bytes:
    doc = pymupdf.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((44, 48), "EXAM TITLE: Split Question Benchmark", fontsize=11)
    y = 710
    for ln in [
        "Q1. Which metal remains liquid near standard room temperature?",
        "A) Copper",
        "B) Mercury",
    ]:
        p1.insert_text((44, y), ln, fontsize=10.5)
        y += 18

    p2 = doc.new_page(width=595, height=842)
    y = 48
    for ln in [
        "C) Aluminum",
        "D) Tungsten",
        "Q2. What is the square root of 169?",
        "A) 11",
        "B) 12",
        "C) 13",
        "D) 14",
        "=== ANSWER KEY ===",
        "1. B",
        "2. C",
    ]:
        p2.insert_text((44, y), ln, fontsize=10.5)
        y += 18
    return doc.tobytes()


def _build_headers_footers_watermark_pdf() -> bytes:
    doc = pymupdf.open()
    pages_content = [
        [
            "Q1. Which instrument measures electric current?",
            "A) Barometer",
            "B) Ammeter",
            "C) Hygrometer",
            "D) Altimeter",
            "Q2. How many degrees are in a right angle?",
            "A) 45",
            "B) 60",
            "C) 90",
            "D) 180",
        ],
        [
            "Q3. Which planet orbits closest to the asteroid belt inside the inner solar system?",
            "A) Mars",
            "B) Venus",
            "C) Mercury",
            "D) Earth",
            "=== ANSWER KEY ===",
            "1. B",
            "2. C",
            "3. A",
        ],
    ]
    for p_idx, lines in enumerate(pages_content, start=1):
        p = doc.new_page(width=595, height=842)
        p.insert_text((44, 24), "SYNTHETIC MOCK ARCHIVE - HEADER", fontsize=9)
        p.insert_text((220, 420), "CONFIDENTIAL DRAFT WATERMARK", fontsize=14, color=(0.8, 0.8, 0.8))
        y = 70
        for ln in lines:
            p.insert_text((44, y), ln, fontsize=10.5)
            y += 18
        p.insert_text((250, 820), f"Page {p_idx} of 2", fontsize=9)
    return doc.tobytes()


def _build_diagram_between_stem_and_opts_pdf() -> bytes:
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    p.insert_text((44, 48), "EXAM TITLE: Embedded Diagram Between Stem & Options", fontsize=11)
    p.insert_text((44, 80), "Q1. Look at the shaded triangle region below. How many vertices does it have?", fontsize=10.5)
    # Create a real raster diagram PNG via a temp PyMuPDF page and embed between stem and options
    fig_doc = pymupdf.open()
    fp = fig_doc.new_page(width=180, height=90)
    fp.draw_polyline([(20, 75), (90, 15), (160, 75), (20, 75)], color=(0.1, 0.3, 0.7), width=2.5)
    png_bytes = fp.get_pixmap(dpi=120).tobytes("png")
    fig_doc.close()
    p.insert_image(pymupdf.Rect(60, 96, 240, 186), stream=png_bytes)
    y = 205
    for ln in [
        "A) Two",
        "B) Three",
        "C) Four",
        "D) Five",
        "=== ANSWER KEY ===",
        "1. B",
    ]:
        p.insert_text((44, y), ln, fontsize=10.5)
        y += 18
    return doc.tobytes()


def _build_scanned_image_only_pdf() -> bytes:
    src = pymupdf.open()
    sp = src.new_page(width=595, height=842)
    y = 60
    for ln in [
        "Q1. Which ocean borders western South America?",
        "A) Atlantic",
        "B) Indian",
        "C) Pacific",
        "D) Arctic",
        "=== ANSWER KEY ===",
        "1. C",
    ]:
        sp.insert_text((50, y), ln, fontsize=14)
        y += 26
    pix = sp.get_pixmap(dpi=160)
    src.close()

    img_doc = pymupdf.open()
    p = img_doc.new_page(width=595, height=842)
    p.insert_image(p.rect, stream=pix.tobytes("png"))
    return img_doc.tobytes()


def _build_hyphenated_wraps_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Hyphenated Line Wraps Benchmark",
            "Q1. Which classical branch of physics explains electro-",
            "magnetism through Maxwell's equations?",
            "A) Classical electro-",
            "dynamics",
            "B) Thermal acoustics",
            "C) Fluid statics",
            "D) Crystal optics",
            "Q2. Plants convert light into glucose via photo-",
            "synthesis inside chloroplasts?",
            "A) Respiration",
            "B) Fermentation",
            "C) Light photo-",
            "synthesis",
            "D) Transpiration",
            "=== ANSWER KEY ===",
            "1. A",
            "2. C",
        ]
    ])


def _build_roman_statements_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Roman Numerals & Syllogism Benchmark",
            "Q1. Consider the statements below:",
            "Statements:",
            "All rivers are streams. Some streams are canals.",
            "Conclusions:",
            "I. Some canals are streams.",
            "II. All streams are rivers.",
            "A) Only conclusion I follows",
            "B) Only conclusion II follows",
            "C) Both I and II follow",
            "D) Neither I nor II follows",
            "Q2. Consider the assertion and premises below:",
            "Statements:",
            "I. Coastal cities experience moderate temperature swings.",
            "II. Water has high specific heat capacity.",
            "A) Both I and II are independent",
            "B) I is supported by II",
            "C) Neither statement holds",
            "D) II contradicts I",
            "=== ANSWER KEY ===",
            "1. A",
            "2. B",
        ]
    ])


def _build_numbered_list_stem_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Numbered List Inside Stems Benchmark",
            "Q1. Arrange these elements by increasing atomic number:",
            "1. Carbon",
            "2. Helium",
            "3. Oxygen",
            "4. Hydrogen",
            "A) 4, 2, 1, 3",
            "B) 2, 4, 1, 3",
            "C) 4, 1, 2, 3",
            "D) 1, 2, 3, 4",
            "Q2. Order these units from smallest to largest:",
            "1. Meter",
            "2. Kilometer",
            "3. Millimeter",
            "4. Centimeter",
            "A) 1, 2, 3, 4",
            "B) 3, 4, 1, 2",
            "C) 4, 3, 1, 2",
            "D) 2, 1, 4, 3",
            "=== ANSWER KEY ===",
            "1. A",
            "2. B",
        ]
    ])


def _build_match_following_table_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Match the Following Table Benchmark",
            "Q1. [Type: Match_Following] Match List I (Quantity) with List II (Unit):",
            "1. Force        (i) Joule",
            "2. Work         (ii) Watt",
            "3. Power        (iii) Newton",
            "4. Charge       (iv) Coulomb",
            "A) 1-(iii), 2-(i), 3-(ii), 4-(iv)",
            "B) 1-(i), 2-(iii), 3-(ii), 4-(iv)",
            "C) 1-(iii), 2-(ii), 3-(i), 4-(iv)",
            "D) 1-(iv), 2-(i), 3-(ii), 4-(iii)",
            "Q2. [Type: Match_Following] Match List I (Gas) with List II (Formula):",
            "1. Ammonia      (i) CH4",
            "2. Methane      (ii) NH3",
            "3. Ozone        (iii) O3",
            "4. Nitrogen     (iv) N2",
            "A) 1-(i), 2-(ii), 3-(iii), 4-(iv)",
            "B) 1-(ii), 2-(i), 3-(iii), 4-(iv)",
            "C) 1-(iii), 2-(i), 3-(ii), 4-(iv)",
            "D) 1-(ii), 2-(iii), 3-(i), 4-(iv)",
            "=== ANSWER KEY ===",
            "1. A",
            "2. B",
        ]
    ])


def _build_compact_key_table_pdf() -> bytes:
    lines = ["EXAM TITLE: Compact Key Table Benchmark"]
    for idx in range(1, 7):
        lines.extend([
            f"Q{idx}. Compact key test question number {idx}: compute {idx} + 1?",
            f"A) {idx}",
            f"B) {idx + 1}",
            f"C) {idx + 2}",
            f"D) {idx + 3}",
        ])
    lines.extend([
        "=== ANSWER KEY ===",
        "1-B 2-B 3-B",
        "4-B 5-B 6-B",
    ])
    return _new_doc_with_lines([lines])


def _build_gapped_key_pdf() -> bytes:
    return _new_doc_with_lines([
        [
            "EXAM TITLE: Key With Gaps Benchmark",
            "Q1. What is 2 + 2?",
            "A) 3",
            "B) 4",
            "C) 5",
            "D) 6",
            "Q2. What is 3 + 3?",
            "A) 5",
            "B) 6",
            "C) 7",
            "D) 8",
            "Q3. Question with missing key entry?",
            "A) Alpha",
            "B) Beta",
            "C) Gamma",
            "D) Delta",
            "Q4. What is 5 + 5?",
            "A) 9",
            "B) 11",
            "C) 12",
            "D) 10",
            "=== ANSWER KEY ===",
            "1. B",
            "2. B",
            # 3 skipped intentionally
            "4. D",
        ]
    ])


def _build_devanagari_pdf() -> bytes:
    candidates = [
        "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
        "/System/Library/Fonts/Supplemental/ITFDevanagari.ttc",
        *glob.glob("/usr/share/fonts/**/*Devanagari*.ttf", recursive=True),
        *glob.glob("/usr/share/fonts/**/Lohit-Devanagari.ttf", recursive=True),
        *glob.glob("/usr/share/fonts/**/FreeSerif.ttf", recursive=True),
    ]
    fontfile = next((c for c in candidates if os.path.exists(c)), None)

    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    lines = [
        "EXAM TITLE: Hindi Devanagari Script Benchmark",
        "Q1. भारत की राजधानी क्या है?",
        "A) मुंबई",
        "B) नई दिल्ली",
        "C) कोलकाता",
        "D) चेन्नई",
        "Q2. सौर मंडल का सबसे बड़ा ग्रह कौन सा है?",
        "A) पृथ्वी",
        "B) मंगल",
        "C) बृहस्पति",
        "D) शनि",
        "=== ANSWER KEY ===",
        "1. B",
        "2. C",
    ]
    if fontfile:
        p.insert_font(fontname="devfont", fontfile=fontfile)
        y = 48
        for ln in lines:
            p.insert_text((44, y), ln, fontname="devfont", fontsize=11)
            y += 18
    else:
        html = "<div style='font-size:11pt;line-height:1.5'>" + "".join(f"<p>{ln}</p>" for ln in lines) + "</div>"
        p.insert_htmlbox(pymupdf.Rect(40, 40, 555, 790), html)
    return doc.tobytes()


LAYOUT_SPECS = [
    {
        "name": "1_two_col_cat",
        "builder": _build_two_col_cat_pdf,
        "expected_qs": 4,
        "expected_opts": [4, 4, 4, 4],
        "expected_keys": ["A", "B", "C", "B"],
    },
    {
        "name": "2_neet_numeric_opts",
        "builder": _build_neet_numeric_pdf,
        "expected_qs": 4,
        "expected_opts": [4, 4, 4, 4],
        "expected_keys": ["B", "D", "A", "C"],
    },
    {
        "name": "3_single_row_opts",
        "builder": _build_single_row_opts_pdf,
        "expected_qs": 4,
        "expected_opts": [4, 4, 4, 4],
        "expected_keys": ["B", "C", "B", "C"],
    },
    {
        "name": "4_passage_4q_2pages",
        "builder": _build_passage_2pages_pdf,
        "expected_qs": 4,
        "expected_opts": [4, 4, 4, 4],
        "expected_keys": ["B", "A", "C", "B"],
    },
    {
        "name": "5_question_split_pages",
        "builder": _build_split_question_pdf,
        "expected_qs": 2,
        "expected_opts": [4, 4],
        "expected_keys": ["B", "C"],
    },
    {
        "name": "6_headers_footers_watermark",
        "builder": _build_headers_footers_watermark_pdf,
        "expected_qs": 3,
        "expected_opts": [4, 4, 4],
        "expected_keys": ["B", "C", "A"],
    },
    {
        "name": "7_diagram_between_stem_and_opts",
        "builder": _build_diagram_between_stem_and_opts_pdf,
        "expected_qs": 1,
        "expected_opts": [4],
        "expected_keys": ["B"],
    },
    {
        "name": "8_scanned_image_only_page",
        "builder": _build_scanned_image_only_pdf,
        "expected_qs": 1,
        "expected_opts": [4],
        "expected_keys": ["C"],
        "is_scanned": True,
    },
    {
        "name": "9_hyphenated_wraps",
        "builder": _build_hyphenated_wraps_pdf,
        "expected_qs": 2,
        "expected_opts": [4, 4],
        "expected_keys": ["A", "C"],
    },
    {
        "name": "10_roman_statements",
        "builder": _build_roman_statements_pdf,
        "expected_qs": 2,
        "expected_opts": [4, 4],
        "expected_keys": ["A", "B"],
    },
    {
        "name": "11_numbered_list_stem",
        "builder": _build_numbered_list_stem_pdf,
        "expected_qs": 2,
        "expected_opts": [4, 4],
        "expected_keys": ["A", "B"],
    },
    {
        "name": "12_match_following_table",
        "builder": _build_match_following_table_pdf,
        "expected_qs": 2,
        "expected_opts": [4, 4],
        "expected_keys": ["A", "B"],
    },
    {
        "name": "13_compact_key_table",
        "builder": _build_compact_key_table_pdf,
        "expected_qs": 6,
        "expected_opts": [4] * 6,
        "expected_keys": ["B"] * 6,
    },
    {
        "name": "14_key_with_gaps",
        "builder": _build_gapped_key_pdf,
        "expected_qs": 4,
        "expected_opts": [4, 4, 4, 4],
        "expected_keys": ["B", "B", None, "D"],
    },
    {
        "name": "15_devanagari_text",
        "builder": _build_devanagari_pdf,
        "expected_qs": 2,
        "expected_opts": [4, 4],
        "expected_keys": ["B", "C"],
    },
]


def test_multi_layout_15_synthetic_benchmark(tmp_path):
    """Run all 15 synthetic layout tests, compute per-layout & aggregate accuracy >= 95% on native-text layouts."""
    results: list[dict] = []

    for spec in LAYOUT_SPECS:
        name = spec["name"]
        pdf_path = tmp_path / f"{name}.pdf"
        pdf_path.write_bytes(spec["builder"]())

        imp = PdfImporter(upload_dir=tmp_path / f"u_{name}", job_id=f"bench-{name}", user_id=1)
        qs = imp.parse(pdf_path)

        exp_q = spec["expected_qs"]
        matched_q = min(len(qs), exp_q) if len(qs) <= exp_q else max(0, exp_q - (len(qs) - exp_q))
        q_acc = matched_q / exp_q

        opt_hits = sum(
            1
            for idx, exp_cnt in enumerate(spec["expected_opts"])
            if idx < len(qs) and len(qs[idx].get("options") or {}) == exp_cnt
        )
        opt_acc = opt_hits / exp_q

        key_hits = sum(
            1
            for idx, exp_k in enumerate(spec["expected_keys"])
            if idx < len(qs) and qs[idx].get("correct_option") == exp_k
        )
        key_acc = key_hits / exp_q

        # Extra layout-specific structural sanity assertions
        extra_ok = True
        if name == "4_passage_4q_2pages" and len(qs) == 4:
            extra_ok = len({q.get("passage_id") for q in qs}) == 1 and bool(qs[0].get("passage"))
        elif name == "6_headers_footers_watermark" and qs:
            extra_ok = all("WATERMARK" not in (q.get("text") or "").upper() for q in qs)
        elif name == "7_diagram_between_stem_and_opts" and qs:
            extra_ok = bool(qs[0].get("image_path"))
        elif name == "9_hyphenated_wraps" and len(qs) == 2:
            extra_ok = "electromagnetism" in (qs[0].get("text") or "").lower()
        elif name == "10_roman_statements" and len(qs) >= 1:
            extra_ok = "I." in (qs[0].get("text") or "") and "II." in (qs[0].get("text") or "")
        elif name == "11_numbered_list_stem" and len(qs) >= 1:
            extra_ok = "1. Carbon" in (qs[0].get("text") or "") and "4. Hydrogen" in (qs[0].get("text") or "")
        elif name == "15_devanagari_text" and len(qs) >= 1:
            extra_ok = "भारत" in (qs[0].get("text") or "")

        results.append(
            {
                "layout": name,
                "is_scanned": bool(spec.get("is_scanned")),
                "expected_qs": exp_q,
                "parsed_qs": len(qs),
                "question_accuracy": round(q_acc * 100, 1),
                "option_accuracy": round(opt_acc * 100, 1),
                "key_accuracy": round(key_acc * 100, 1),
                "extra_ok": extra_ok,
                "low_conf_count": sum(1 for q in qs if q.get("low_confidence")),
                "snapshots": sum(1 for q in qs if q.get("is_snapshot")),
            }
        )

    out_dir = Path(__file__).resolve().parent.parent / "deploy_report"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "multi_layout_benchmark.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Compute overall accuracy across the 14 native-text layouts + note scanned fallback separately
    native_rows = [r for r in results if not r["is_scanned"]]
    avg_q = sum(r["question_accuracy"] for r in native_rows) / len(native_rows)
    avg_o = sum(r["option_accuracy"] for r in native_rows) / len(native_rows)
    avg_k = sum(r["key_accuracy"] for r in native_rows) / len(native_rows)

    for r in results:
        print(
            f"{r['layout']:32s} | Q: {r['parsed_qs']}/{r['expected_qs']} ({r['question_accuracy']:5.1f}%) "
            f"| Opt: {r['option_accuracy']:5.1f}% | Key: {r['key_accuracy']:5.1f}% | Extra: {r['extra_ok']}"
        )
    print(f"NATIVE AGGREGATE (14 layouts): Q={avg_q:.1f}% Opt={avg_o:.1f}% Key={avg_k:.1f}%")

    # Verify scanned page at least produces a usable snapshot/OCR fallback question (>=1 item)
    scanned_row = next(r for r in results if r["is_scanned"])
    assert scanned_row["parsed_qs"] >= 1, "Scanned page should produce OCR text or snapshot fallback question"

    assert avg_q >= 95.0, f"Question accuracy below 95%: {avg_q:.1f}% -> {[r for r in native_rows if r['question_accuracy'] < 100]}"
    assert avg_o >= 95.0, f"Option accuracy below 95%: {avg_o:.1f}% -> {[r for r in native_rows if r['option_accuracy'] < 100]}"
    assert avg_k >= 95.0, f"Key accuracy below 95%: {avg_k:.1f}% -> {[r for r in native_rows if r['key_accuracy'] < 100]}"
    failed_extras = [r["layout"] for r in native_rows if not r["extra_ok"]]
    assert not failed_extras, f"Layout structural checks failed: {failed_extras}"

