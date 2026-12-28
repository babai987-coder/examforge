import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sp = require("../static/js/speech_pipeline.js");

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");

function loadMarked() {
  const ctx = { window: {}, console };
  ctx.globalThis = ctx;
  ctx.self = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(ROOT, "static/vendor/marked.min.js"), "utf8"), ctx);
  return ctx.marked;
}

const markedLib = loadMarked();

test("latexToSpeech speaks >=30 math formulas accurately without raw backslashes", () => {
  const formulas = [
    ["\\frac{a}{b}", "a over b"],
    ["\\dfrac{x+1}{y-1}", "x plus 1 over y"],
    ["x^2", "x squared"],
    ["x^{3}", "x cubed"],
    ["x^n", "x to the power n"],
    ["x^{-1}", "x inverse"],
    ["W^T", "W transpose"],
    ["\\sqrt{16}", "square root of 16"],
    ["\\sqrt[3]{27}", "3th root of 27"],
    ["\\sum_{i=1}^{n} i", "sum from i equals 1 to n of i"],
    ["\\prod_{k=1}^{m} k", "product from k equals 1 to m of k"],
    ["\\int_{0}^{1} x^2 dx", "integral from 0 to 1 of x squared dx"],
    ["\\lim_{x \\to 0} \\frac{\\sin x}{x}", "limit as x approaches 0 of"],
    ["\\frac{dy}{dx}", "derivative of y with respect to x"],
    ["\\frac{\\partial L}{\\partial w}", "partial derivative of L with respect to w"],
    ["\\nabla f", "gradient f"],
    ["\\alpha + \\beta", "alpha plus beta"],
    ["\\theta_1", "theta sub 1"],
    ["w_{ij}", "w sub i j"],
    ["\\sin(\\theta)", "sine"],
    ["\\cos(\\phi)", "cosine"],
    ["\\tan(x)", "tangent"],
    ["\\ln(x)", "natural log"],
    ["\\log_2(n)", "log base 2 of"],
    ["\\exp(-x)", "exponential of"],
    ["n!", "n factorial"],
    ["\\binom{n}{k}", "n choose k"],
    ["|x - 5|", "absolute value of"],
    ["\\vec{v}", "vector v"],
    ["\\hat{y}", "y hat"],
    ["\\bar{x}", "x bar"],
    ["A \\cup B \\cap C", "union"],
    ["x \\in \\mathbb{R}", "in"],
    ["x \\le y \\neq z", "is less than or equal to"],
    ["a \\pm b", "plus or minus"],
    ["A \\Rightarrow B", "implies"],
    ["\\infty", "infinity"],
    ["\\begin{bmatrix} 1 & 2 \\\\ 3 & 4 \\end{bmatrix}", "2 by 2 matrix: row 1: 1, 2; row 2: 3, 4"],
  ];
  assert.ok(formulas.length >= 30);
  for (const [tex, expectedSub] of formulas) {
    const warnings = [];
    const out = sp.latexToSpeech(tex, warnings);
    assert.ok(!out.includes("\\"), `Unexpected backslash in spoken formula for ${tex}: ${out}`);
    assert.ok(out.toLowerCase().includes(expectedSub.toLowerCase()), `Expected "${expectedSub}" in "${out}" for ${tex}`);
  }

  // Unknown LaTeX command is skipped cleanly with a debug warning
  const warn = [];
  const unk = sp.latexToSpeech("\\unknowncmd{x}", warn);
  assert.ok(!unk.includes("\\unknowncmd"));
  assert.equal(warn.length, 1);
});

test("normalizeTextForSpeech handles >=45 normalization edge cases (dates, numbers, currency, units, chemistry, abbrev, dict, options)", () => {
  const cases = [
    ["1,00,000", "1 lakh", {}],
    ["12,34,567", "12 lakh 34 thousand 567", {}],
    ["2,50,00,000", "2 crore 50 lakh", {}],
    ["₹500", "500 rupees", {}],
    ["Rs. 1,50,000", "1 lakh 50 thousand rupees", {}],
    ["$75", "75 dollars", {}],
    ["€40", "40 euros", {}],
    ["£12", "12 pounds", {}],
    ["03/04/2026", "3 April 2026", { dateFormat: "DMY" }],
    ["03/04/2026", "4 March 2026", { dateFormat: "MDY" }],
    ["2026-12-28", "28 December 2026", {}],
    ["1/2", "one half", {}],
    ["3/4", "three quarters", {}],
    ["5/8", "5 over 8", {}],
    ["10:30 pm", "10 30 P M", {}],
    ["9:00 am", "9 A M", {}],
    ["85.4%", "85.4 percent", {}],
    ["5 km/h", "5 kilometers per hour", {}],
    ["9.8 m/s^2", "9.8 meters per second squared", {}],
    ["25 degrees C", "25 degrees Celsius", {}],
    ["98.6°F", "98.6 degrees Fahrenheit", {}],
    ["72 kg", "72 kilograms", {}],
    ["440 Hz", "440 hertz", {}],
    ["H2O and CO2", "H 2 O and C O 2", {}],
    ["NaCl and H2SO4", "sodium chloride and H 2 S O 4", {}],
    ["Pages 5-10", "Pages 5 to 10", {}],
    ["e.g. active recall", "for example active recall", {}],
    ["i.e. practice daily", "that is practice daily", {}],
    ["apples vs. oranges", "apples versus oranges", {}],
    ["Fig. 3 and Eq. 2", "Figure 3 and Equation 2", {}],
    ["Dr. Verma", "Doctor Verma", {}],
    ["NASA and NEET", "Nasa and neet", {}],
    ["JEE and GATE", "J E E and gate", {}],
    ["CAT and SNAP", "cat and snap", {}],
    ["API and CPU", "A P I and C P U", {}],
    ["STOP SHOUTING NOW!!!???", "stop shouting now!", {}],
    ["[Open guide](https://example.com)", "Open guide", { readLinks: "text" }],
    ["Visit https://docs.example.com/a/b", "link to docs.example.com", { readLinks: "text" }],
    ["Visit https://docs.example.com/a/b", "link omitted", { readLinks: "skip" }],
    ["![Confusion Matrix](fig:k1)", "Image: Confusion Matrix.", { readAlt: true }],
    ["![Confusion Matrix](fig:k1)", "", { readAlt: false }],
    ["Hello 😀🔥🚀 world", "Hello world", { skipEmojis: true }],
    ["<script>alert(1)</script>Safe text", "Safe text", {}],
    ["3.14159", "3.14159", {}],
    ["1st, 2nd, 3rd", "1st, 2nd, 3rd", {}],
    ["Use ReLU and PyTorch", "Use rel you and pie torch", {}],
    ["Custom fooBar", "Custom foo baz", { customDictionary: [{ term: "fooBar", spoken: "foo baz", caseSensitive: true }] }],
  ];
  assert.ok(cases.length >= 45);
  for (const [inp, expected, opts] of cases) {
    const out = sp.normalizeTextForSpeech(inp, opts);
    assert.ok(out.includes(expected), `Input "${inp}" -> "${out}" did not include "${expected}"`);
  }
});

test("splitSentencesProtected protects abbreviations, decimals, ellipses, and splits on Devanagari danda", () => {
  const s1 = sp.splitSentencesProtected("Dr. Sharma measured 3.14159 e.g. pi... That worked! Next step.");
  assert.equal(s1.length, 3);
  assert.ok(s1[0].includes("3.14159"));

  const hi = sp.splitSentencesProtected("पहला वाक्य। दूसरा वाक्य। तीसरा वाक्य!");
  assert.equal(hi.length, 3);
});

test("language & Hinglish segmentation and [pause] markup work accurately", () => {
  const hinglish = sp.buildSpeechSegments("आज हम Gradient Descent पढ़ेंगे।", { langMode: "auto" }, markedLib);
  assert.ok(hinglish.detectedLangs.includes("hi-IN"));
  assert.ok(hinglish.detectedLangs.includes("en-IN"));

  const paused = sp.buildSpeechSegments("First part.\n\n[pause 2s]\n\nSecond part.", {}, markedLib);
  assert.equal(paused.segments.length, 2);
  assert.equal(paused.segments[0].pauseAfter_ms, 2000);
});

test("callouts, headings option, codeMode options, tableMode options, and <=180 char chunking", () => {
  const md = "# Title Heading\n\n> [!TIP]\n> Remember base cases.\n\n```js\nconsole.log(1)\n```\n\n| A | B |\n|---|---|\n| 1 | 2 |";
  const allOn = sp.buildSpeechSegments(md, { headings: true, codeMode: "announce", tableMode: "rows" }, markedLib);
  assert.ok(allOn.spokenText.includes("Title Heading"));
  assert.ok(allOn.spokenText.includes("Tip: Remember base cases"));
  assert.ok(allOn.spokenText.includes("Code block in js"));
  assert.ok(allOn.spokenText.includes("A is 1, B is 2"));

  const skipAll = sp.buildSpeechSegments(md, { headings: false, codeMode: "skip", tableMode: "skip" }, markedLib);
  assert.ok(!skipAll.spokenText.includes("Title Heading"));
  assert.ok(!skipAll.spokenText.includes("Code block"));
  assert.ok(!skipAll.spokenText.includes("A is 1"));

  const readCode = sp.buildSpeechSegments("```py\nprint(42)\n```", { codeMode: "read" }, markedLib);
  assert.ok(readCode.spokenText.includes("py code: print(42)"));

  const longWall = "word ".repeat(300);
  const res = sp.buildSpeechSegments(longWall, {}, markedLib);
  assert.ok(res.segments.length > 5);
  assert.ok(res.maxChunkLen <= 180);
  assert.ok(res.segments.every((seg) => seg.spoken.trim().length > 0 && seg.spoken.length <= 180));
});

test("all 25 Part 4 speech fixtures pass golden invariants (maxChunk<=180, no raw MD/LaTeX, order & langs)", () => {
  const fixDir = path.join(ROOT, "tests/fixtures/speeches");
  const manifest = JSON.parse(fs.readFileSync(path.join(fixDir, "manifest.json"), "utf8"));
  assert.ok(manifest.length >= 24);

  for (const item of manifest) {
    const raw = fs.readFileSync(path.join(fixDir, item.file), "utf8");
    const out = sp.buildSpeechSegments(raw, { codeMode: "announce", tableMode: "rows" }, markedLib);

    assert.ok(out.maxChunkLen <= (item.max_chunk_len || 180), `${item.file} maxChunkLen=${out.maxChunkLen}`);
    assert.ok(out.segments.length >= (item.min_segments || 0), `${item.file} segments=${out.segments.length}`);
    if (typeof item.exact_segments === "number") {
      assert.equal(out.segments.length, item.exact_segments, `${item.file} exact_segments mismatch`);
    }
    for (const seg of out.segments) {
      assert.ok(seg.spoken.trim().length > 0, `${item.file} had empty utterance`);
      assert.ok(seg.spoken.length <= 180, `${item.file} chunk > 180 chars`);
      assert.ok(!/[#*`|$\\_^]/.test(seg.spoken), `${item.file} leaked raw MD/LaTeX char in: ${seg.spoken}`);
    }
    for (const lang of item.expected_langs || []) {
      assert.ok(out.detectedLangs.includes(lang), `${item.file} missing detected lang ${lang}; got ${out.detectedLangs}`);
    }
    for (const phrase of item.must_contain || []) {
      assert.ok(out.spokenText.includes(phrase), `${item.file} missing phrase "${phrase}" in "${out.spokenText.slice(0, 200)}"`);
    }
  }
});
