import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const pipeline = require("../static/js/notes_pipeline.js");

function loadVendorLibs() {
  const ctx = { window: {}, console };
  ctx.globalThis = ctx;
  ctx.self = ctx;
  vm.createContext(ctx);
  const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
  vm.runInContext(fs.readFileSync(path.join(root, "static/vendor/marked.min.js"), "utf8"), ctx);
  vm.runInContext(fs.readFileSync(path.join(root, "static/vendor/katex.min.js"), "utf8"), ctx);
  return { marked: ctx.marked, katex: ctx.katex };
}

test("stripBom and utf8ByteLength handle BOM and CRLF", () => {
  assert.equal(pipeline.stripBom("\uFEFF# Hello\r\nWorld\rNext"), "# Hello\nWorld\nNext");
  assert.equal(pipeline.utf8ByteLength("₹"), 3);
  assert.equal(pipeline.utf8ByteLength("abc"), 3);
});

test("sanitizeFilename removes illegal filename characters", () => {
  assert.equal(pipeline.sanitizeFilename('  Calc / ML: "Notes"? *2026*  '), "Calc ML Notes 2026");
  assert.equal(pipeline.sanitizeFilename("", "Study-Notes"), "Study-Notes");
});

test("stripStyleAndAtPage removes style blocks, Marp style YAML, and nested @page rules", () => {
  const input = [
    "# Heading",
    "<style>body { display: none; }</style>",
    "@page { size: A4; @bottom-center { content: 'x'; } }",
    "Body paragraph",
  ].join("\n");
  const out = pipeline.stripStyleAndAtPage(input);
  assert.ok(!out.includes("<style"));
  assert.ok(!out.includes("@page"));
  assert.ok(out.includes("# Heading"));
  assert.ok(out.includes("Body paragraph"));
});

test("autoFormatMathAndSymbols respects toggles and ignores code fences", () => {
  const raw = "A ∩ B ⇒ x — y\n```python\nalpha = 1  # ∀\n```\nWARNING";
  const def = pipeline.autoFormatMathAndSymbols(raw);
  assert.ok(def.includes("\\cap"));
  assert.ok(def.includes("\\implies"));
  assert.ok(def.includes("x - y"));
  assert.ok(def.includes("> [!WARNING]"));
  assert.ok(def.includes("# ∀"), "fenced code block should remain untouched");

  const disabled = pipeline.autoFormatMathAndSymbols(raw, {
    normalizeDashes: false,
    unicodeToLatex: false,
    autoCalloutHeaders: false,
    wrapLatex: false,
  });
  assert.equal(disabled, raw);
});

test("cleanMarkdownText handles frontmatter, OCR fixes, pagebreaks, citations, and toggles", () => {
  const raw = [
    "---",
    "marp: true",
    "theme: default",
    "---",
    "First paragraph \\frac{a}3 and \\sqrt2.",
    "<!-- pagebreak -->",
    "Middle \\pagebreak section \\newpage end",
    "Shortcut: Use substitution",
    "Answer: 42 [cite: 12]",
  ].join("\n");

  const cleaned = pipeline.cleanMarkdownText(raw);
  assert.ok(!cleaned.includes("marp: true"));
  assert.ok(cleaned.includes("\\frac{a}{3}"));
  assert.ok(cleaned.includes("\\sqrt{2}"));
  assert.ok(!cleaned.includes("[cite: 12]"));
  assert.ok(cleaned.includes("**Answer:** <mark>42</mark>"));
  assert.ok(cleaned.includes("> [TRICK]"));

  const withTexBreaks = pipeline.cleanMarkdownText("Before\n\\pagebreak\nMid\n\\newpage\nAfter");
  assert.equal((withTexBreaks.match(/<div class="page-break"><\/div>/g) || []).length, 2);

  const keepFrontmatter = pipeline.cleanMarkdownText("---\ntitle: Keep\n---\nHello", {
    stripFrontmatterAndCss: false,
  });
  assert.ok(keepFrontmatter.includes("title: Keep"));
});

test("protectMathAndCode and restoreMathAndCode follow Pandoc $ rules", () => {
  const sample = "Prices are ₹5 and $10, or $5 and $10 total. Formula $x + y$ and $$z = 1$$ plus `$code$`.";
  const { protectedText, preservedBlocks, mathEntries } = pipeline.protectMathAndCode(sample);
  assert.ok(protectedText.includes("₹5 and $10"), "currency $10 must not open math");
  assert.ok(protectedText.includes("$5 and $10"), "space before closing $ must not close math");
  assert.ok(protectedText.includes("`$code$`"), "inline code must remain untouched");
  assert.equal(mathEntries.length, 2);
  assert.equal(mathEntries[0].tex, "z = 1");
  assert.equal(mathEntries[0].display, true);
  assert.equal(mathEntries[1].tex, "x + y");
  assert.equal(mathEntries[1].display, false);

  const restored = pipeline.restoreMathAndCode(protectedText, preservedBlocks);
  assert.equal(restored, sample);
});

test("renderMathHtml renders valid KaTeX and falls back safely on invalid TeX", () => {
  const { katex } = loadVendorLibs();
  const ok = pipeline.renderMathHtml("x^2 + y^2", false, katex);
  assert.ok(ok.includes('class="katex"'));
  const bad = pipeline.renderMathHtml("\\nonexistentcommandxyz", false, katex);
  assert.ok(bad.includes("ef-math-fallback"));
  assert.ok(bad.includes("\\nonexistentcommandxyz"));
});

test("image URI validators allow img:KEY and small data URIs, and flag remote URLs", () => {
  assert.equal(pipeline.isSafeNoteImageUri("img:abc_123"), true);
  assert.equal(pipeline.isSafeNoteImageUri("data:image/png;base64,iVBORw0KGgo="), true);
  assert.equal(pipeline.isSafeNoteImageUri("https://example.com/a.png"), false);
  assert.equal(pipeline.isRemoteImageUrl("https://example.com/a.png"), true);
  assert.equal(pipeline.isRemoteImageUrl("img:abc_123"), false);
});

test("computeStats, extractTitleFromMarkdown, extractDocMeta, and buildTableOfContents", () => {
  const md = "# Graph Theory Notes\n## Trees\n### Spanning Trees\nOne two three four.";
  const stats = pipeline.computeStats(md, "medium");
  assert.ok(stats.words >= 10);
  assert.equal(stats.estimatedPages, 1);
  assert.equal(pipeline.extractTitleFromMarkdown(md), "Graph Theory Notes");
  assert.deepEqual(pipeline.extractDocMeta(md), {
    title: "Graph Theory Notes",
    pdfFilename: "Graph Theory Notes.pdf",
  });
  const toc = pipeline.buildTableOfContents(md);
  assert.equal(toc.length, 3);
  assert.deepEqual(toc.map((t) => t.level), [1, 2, 3]);
});

test("renderMarkdownToCleanHtml neutralizes XSS, blocks remote images, and renders GFM + KaTeX", () => {
  const { marked, katex } = loadVendorLibs();
  const md = [
    "# Linear Algebra",
    "<script>alert(1)</script><img src=x onerror=alert(2)>",
    "Cost: ₹5 and $10; eigenvalue $\\lambda_1$.",
    "![remote](https://evil.example/img.png)",
    "![local](img:diagram_1)",
    "",
    "| A | B |",
    "| - | - |",
    "| 1 | 2 |",
    "",
    "- [x] Done task",
  ].join("\n");

  const res = pipeline.renderMarkdownToCleanHtml(md, { marked, katex });
  assert.ok(!res.html.includes("<script>alert(1)</script>"));
  assert.ok(!res.html.includes("onerror=alert(2)"));
  assert.ok(res.html.includes("₹5 and $10"));
  assert.ok(res.html.includes('class="katex"'));
  assert.deepEqual(res.blockedRemoteImages, ["https://evil.example/img.png"]);
  assert.ok(res.html.includes('src="img:diagram_1"'));
  assert.ok(res.html.includes('<th scope="col">A</th>'));
  assert.ok(res.html.includes('type="checkbox"'));
});

test("buildPrintCss and buildPrintHtmlDocument include print settings and exclude Studio banners", () => {
  const html = pipeline.buildPrintHtmlDocument({
    title: "Exam Sheet",
    palette: "emerald",
    density: "small",
    twoColumn: true,
    tocItems: [{ level: 1, text: "Intro", id: "intro" }],
    printSettings: {
      paperSize: "Letter",
      orientation: "landscape",
      marginMm: 8,
      headerText: "MATH 101",
      showFooter: true,
      includeToc: true,
      includeTitleBlock: true,
      printCodeTheme: "light",
      printBackgrounds: false,
      baseFont: "serif",
    },
    contentHtml: '<h1 id="intro">Intro</h1><p>Body</p>',
  });

  assert.ok(!html.includes("Pro NoteCraft"));
  assert.ok(html.includes("size: letter landscape;"));
  assert.ok(html.includes("margin: 8mm;"));
  assert.ok(html.includes('@top-center { content: "MATH 101"'));
  assert.ok(html.includes("counter(page)"));
  assert.ok(html.includes('data-theme="emerald"'));
  assert.ok(html.includes('data-size="small"'));
  assert.ok(html.includes("ef-print-toc"));
  assert.ok(html.includes("hljs-github.min.css"));
  assert.ok(html.includes("two-column"));
});

