/* Notes -> PDF rendering & sanitization pipeline (no raw innerHTML assignment; safe for browser + Node). */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.NotesPipeline = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const MAX_NOTES_BYTES = 2 * 1024 * 1024;
  const MAX_IMAGE_BYTES = 300 * 1024;
  const MAX_DRAFTS_PER_USER = 50;

  const PALETTES = {
    navy: { label: "Sapphire Navy", accent: "#1e3a8a" },
    emerald: { label: "Emerald Quant", accent: "#065f46" },
    purple: { label: "Royal Purple", accent: "#4c1d95" },
    amber: { label: "Warm Amber", accent: "#78350f" },
  };

  const DENSITIES = {
    small: { label: "Compact (9.5px)", wordsPerPage: 480 },
    medium: { label: "Standard (10.5px)", wordsPerPage: 380 },
    large: { label: "Spacious (11.5px)", wordsPerPage: 300 },
  };

  const DEFAULT_CLEANUP_OPTIONS = Object.freeze({
    stripFrontmatterAndCss: true,
    healWhitespaceAndCode: true,
    normalizeDashes: true,
    deglueOcr: true,
    unicodeToLatex: true,
    normalizeOcrMath: true,
    autoCalloutHeaders: true,
    wrapLatex: true,
    formatDiagramCards: true,
    stripCitations: true,
  });

  const CLEANUP_OPTION_DEFS = Object.freeze([
    { key: "stripFrontmatterAndCss", label: "Strip frontmatter, <style> & @page" },
    { key: "healWhitespaceAndCode", label: "Heal split lines & blank lines in code" },
    { key: "normalizeDashes", label: "Normalize Unicode dashes" },
    { key: "deglueOcr", label: "Fix glued OCR words" },
    { key: "unicodeToLatex", label: "Convert Unicode symbols to LaTeX" },
    { key: "normalizeOcrMath", label: "Fix OCR math brackets, roots & fractions" },
    { key: "autoCalloutHeaders", label: "Auto-format Shortcut / Trap / Callouts" },
    { key: "wrapLatex", label: "Auto-wrap bare LaTeX expressions" },
    { key: "formatDiagramCards", label: "Format ASCII Diagram cards" },
    { key: "stripCitations", label: "Strip [cite: ...] tags" },
  ]);

  const DEFAULT_PRINT_SETTINGS = Object.freeze({
    paperSize: "A4",
    orientation: "portrait",
    marginMm: 12,
    headerText: "",
    showFooter: true,
    includeToc: false,
    includeTitleBlock: false,
    printCodeTheme: "dark",
    printBackgrounds: true,
    baseFont: "inter",
  });

  const CALLOUT_ICON_PATHS = {
    note: ["M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"],
    tip: [
      "M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 01-2 2h-4a2 2 0 01-2-2v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z",
    ],
    warning: [
      "M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z",
    ],
    formula: ["M4.75 4.75h14.5m-14.5 14.5h14.5M9.25 9.5l5.5 5m0-5l-5.5 5"],
    quote: [
      "M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z",
    ],
  };

  const SAFE_CODE_LANGS = new Set([
    "python", "py", "javascript", "js", "typescript", "ts", "java", "c", "cpp", "c++",
    "sql", "bash", "sh", "shell", "json", "yaml", "yml", "r", "matlab", "latex", "tex",
    "markdown", "md", "css", "html", "xml", "text", "plaintext",
  ]);

  const DATA_IMG_RE = /^data:image\/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$/i;
  const LOCAL_IMG_RE = /^img:[A-Za-z0-9_-]{3,80}$/;

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function resolveCleanupOptions(opts) {
    return Object.assign({}, DEFAULT_CLEANUP_OPTIONS, opts && typeof opts === "object" ? opts : {});
  }

  function stripBom(raw) {
    const str = String(raw == null ? "" : raw);
    return str.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  }

  function utf8ByteLength(str) {
    if (typeof TextEncoder !== "undefined") {
      return new TextEncoder().encode(String(str || "")).length;
    }
    return Buffer.byteLength(String(str || ""), "utf8");
  }

  function sanitizeFilename(rawTitle, fallback) {
    const fb = fallback || "Study-Notes";
    let clean = String(rawTitle || "")
      .replace(/[\/\\?%*:|"<>]/g, "")
      .replace(/\s+/g, " ")
      .trim();
    if (!clean) return fb;
    if (clean.length > 96) clean = clean.slice(0, 96).trim();
    return clean || fb;
  }

  function stripStyleAndAtPage(input) {
    let text = String(input || "");
    text = text.replace(/<style[\s\S]*?<\/style>/gi, "");
    text = text.replace(/<style[^>]*>[\s\S]*$/gi, "");
    text = text.replace(/style:\s*\|[\s\S]*?(?=\n\S|\n#|\n---|$)/g, "");
    // Fast O(N) brace-balanced removal of @page { ... { ... } ... }
    let out = "";
    let i = 0;
    const lower = text.toLowerCase();
    while (i < text.length) {
      const hit = lower.indexOf("@page", i);
      if (hit === -1) {
        out += text.slice(i);
        break;
      }
      out += text.slice(i, hit);
      const restMatch = /^@page\b[^{;\n]*\{/i.exec(text.slice(hit, hit + 120));
      if (!restMatch) {
        out += text.slice(hit, hit + 5);
        i = hit + 5;
        continue;
      }
      let depth = 1;
      let j = hit + restMatch[0].length;
      while (j < text.length && depth > 0) {
        if (text[j] === "{") depth += 1;
        else if (text[j] === "}") depth -= 1;
        j += 1;
      }
      i = j;
    }
    return out;
  }

  function autoFormatMathAndSymbols(raw, opts) {
    if (!raw) return "";
    const cfg = resolveCleanupOptions(opts);
    let s = stripBom(raw);

    if (cfg.normalizeDashes) {
      s = s.replace(/[−–—]/g, "-");
    }

    if (cfg.deglueOcr) {
      s = s.replace(/\bf\s+orevery\b/gi, "for every");
      s = s.replace(/\beachisasigma\b/gi, "each is a sigma");
      s = s.replace(/\b-\s*f\s*ield\b/gi, "-field");
      s = s.replace(/\bsigma\s*-\s*f\s*ield\b/gi, "sigma-field");
      s = s.replace(/\bisalsoasigma\b/gi, "is also a sigma");
    }

    const unicodeMap = [
      [/∩/g, "\\cap "],
      [/∪/g, "\\cup "],
      [/∈/g, "\\in "],
      [/∉/g, "\\notin "],
      [/∀/g, "\\forall "],
      [/∃/g, "\\exists "],
      [/σ/g, "\\sigma "],
      [/α/g, "\\alpha "],
      [/β/g, "\\beta "],
      [/γ/g, "\\gamma "],
      [/θ/g, "\\theta "],
      [/λ/g, "\\lambda "],
      [/μ/g, "\\mu "],
      [/Ω/g, "\\Omega "],
      [/∑/g, "\\sum "],
      [/∫/g, "\\int "],
      [/∞/g, "\\infty "],
      [/≤/g, "\\le "],
      [/≥/g, "\\ge "],
      [/≠/g, "\\neq "],
      [/→/g, "\\rightarrow "],
      [/⇒/g, "\\implies "],
      [/⇔/g, "\\iff "],
    ];

    const latexCmdRe =
      /(\\(?:bigcap|bigcup|mathcal|makebox|mathbb|mathrm|text|Omega|alpha|beta|gamma|delta|epsilon|theta|lambda|mu|pi|sigma|tau|phi|psi|omega|Sigma|Delta|in|notin|subset|subseteq|cup|cap|sum|prod|int|infty|partial|nabla|to|rightarrow|implies|iff|forall|exists|le|ge|neq|approx|times|cdot|frac|sqrt)[_^{}\[\]\\a-zA-Z0-9+\-*/=()<>,.:! ]*)/g;

    const lines = s.split("\n");
    let inFence = false;
    const processedLines = lines.map((line) => {
      const trimmedLine = line.trim();
      if (trimmedLine.startsWith("```")) {
        inFence = !inFence;
        return line;
      }
      if (inFence || line.startsWith("    ") || line.startsWith("\t")) {
        return line;
      }
      let l = line;
      if (cfg.unicodeToLatex) {
        for (let k = 0; k < unicodeMap.length; k += 1) {
          l = l.replace(unicodeMap[k][0], unicodeMap[k][1]);
        }
      }

      if (cfg.autoCalloutHeaders) {
        if (/^\s*(KEY NOTE|NOTE:?)\s*$/i.test(l)) {
          return "\n> [!NOTE]\n> **Key Note:**";
        }
        if (/^\s*(PRO TIP\s*\/\s*STRATEGY|PRO TIP:?|STRATEGY:?|SHORTCUT:?|SPEED HACK:?)\s*$/i.test(l)) {
          return "\n> [!TIP]\n> **Pro Tip / Strategy:**";
        }
        if (/^\s*(WARNING\s*\/\s*TRAP|WARNING:?|TRAP:?|PITFALL:?|EXAM PITFALL:?)\s*$/i.test(l)) {
          return "\n> [!WARNING]\n> **Warning / Trap:**";
        }
        if (/^\s*(FORMULA|KEY FORMULA:?)\s*$/i.test(l)) {
          return "\n> [FORMULA]\n> **Key Formula:**";
        }
        if (/^\s*(Method \d+:?.*)/i.test(l)) {
          l = l.replace(/^\s*(Method \d+:?.*)/i, "\n### $1\n");
        } else if (/^\s*(Step \d+ \([^)]+\):?.*)/i.test(l)) {
          l = l.replace(/^\s*(Step \d+ \([^)]+\):?.*)/i, "**$1**");
        }
      }

      if (cfg.wrapLatex && l.includes("\\")) {
        const prot = protectMathAndCode(l, { escapeLt: false, unescapeDollar: false });
        let seg = prot.protectedText;
        if (!/^\s*\\(?:pagebreak|newpage)\s*$/.test(seg)) {
          seg = seg.replace(latexCmdRe, (m) => {
            const trimmed = m.trim();
            if (!trimmed) return m;
            return ` $${trimmed}$ `;
          });
          seg = seg.replace(/\s{2,}/g, " ");
        }
        l = restoreMathAndCode(seg, prot.preservedBlocks);
      }
      return l;
    });

    return processedLines.join("\n");
  }

  function cleanMarkdownText(raw, opts) {
    if (!raw) return "";
    const cfg = resolveCleanupOptions(opts);
    let text = stripBom(raw);

    // Strip zero-width spaces and invisible OCR artifacts
    text = text.replace(/[\u200B-\u200D\uFEFF]/g, "");

    if (cfg.stripFrontmatterAndCss) {
      // Remove YAML / Marp frontmatter
      text = text.replace(/^---[\r\n]+[\s\S]*?[\r\n]+---[\r\n]*/, "");
      // Strip <style>, style: |, and @page blocks
      text = stripStyleAndAtPage(text);
      // Remove slide separators (---)
      text = text.replace(/^---$/gm, "");
    }

    if (cfg.healWhitespaceAndCode) {
      // Remove extra blank lines inside fenced code blocks
      text = text.replace(/```[\s\S]*?```/g, (codeBlock) => {
        const lines = codeBlock.split("\n");
        const cleaned = [];
        for (let i = 0; i < lines.length; i += 1) {
          const l = lines[i];
          if (
            l.trim() === "" &&
            i > 0 &&
            i < lines.length - 1 &&
            lines[i - 1].trim() !== "" &&
            lines[i + 1].trim() !== ""
          ) {
            continue;
          }
          cleaned.push(l);
        }
        return cleaned.join("\n");
      });
    }

    if (cfg.autoCalloutHeaders) {
      text = text.replace(/\*\*(Solution|Problem Statement|Diagram|Answer)\*\*([a-zA-Z])/g, "**$1:** $2");
      text = text.replace(/\*\*(Solution|Problem Statement|Diagram|Answer):\*\*([a-zA-Z])/g, "**$1:** $2");
    }

    if (cfg.healWhitespaceAndCode) {
      for (let i = 0; i < 4; i += 1) {
        text = text.replace(
          /^([^#\-\*>|`<\n$][^\n]{0,60}[a-zA-Z0-9,()])\n\n([a-zA-Z0-9(][^\n]*)$/gm,
          (match, p1, p2) => {
            if (/^\s*(?:#|-|\*|>|\||`|\d+\.|<!--|<div|<pre|!\[|\*\*)/.test(p2)) return match;
            if (/[.!?:]$/.test(p1.trim())) return match;
            return `${p1} ${p2}`;
          }
        );
      }
    }

    // Page break markers (HTML comment, JSX tag, TeX commands on standalone line)
    text = text.replace(
      /<!--\s*page-?break\s*-->|<pagebreak\s*\/?>|^[ \t]*\\(?:pagebreak|newpage)[ \t]*$/gim,
      '<div class="page-break"></div>'
    );

    // Highlight ==term== syntax outside code fences
    const fenceStash = [];
    text = text.replace(/```[\s\S]*?```|`[^`\n]+?`/g, (m) => {
      const idx = fenceStash.length;
      fenceStash.push(m);
      return `%%CLEAN_CODE_${idx}%%`;
    });

    text = text.replace(/==([^=\n]+)==/g, (_, inner) => `<mark>${escapeHtml(inner)}</mark>`);

    if (cfg.normalizeOcrMath) {
      text = text.replace(/\\frac\{([^{}]+)\}([0-9a-zA-Z])(?![0-9a-zA-Z{])/g, "\\frac{$1}{$2}");
      text = text.replace(/⟂/g, " \\perp ");
      text = text.replace(/∠/g, " \\angle ");
      text = text.replace(/°/g, "^\\circ ");
      text = text.replace(/²(?![a-zA-Z0-9])/g, "^2");
      text = text.replace(/³(?![a-zA-Z0-9])/g, "^3");

      // Multi-line standalone [ ... ] blocks -> $$ ... $$
      text = text.replace(/(?:^|\n)[ \t]*\[\s*\n([\s\S]*?)\n[ \t]*\]\s*(?=\n|$)/g, (_, eq) => `\n\n$$\n${eq.trim()}\n$$\n\n`);
      // Single-line standalone [ ... ] equation blocks -> $$ ... $$
      text = text.replace(/(?:^|\n)[ \t]*\[\s*([\\a-zA-Z0-9].*?)\s*\][ \t]*(?=\n|$)/g, (match, eq) => {
        if (/(=|\\frac|\\sqrt|\\times|\\pm|\\angle|\\triangle|\\perp|\^|_|\\boxed)/.test(eq)) {
          return `\n\n$$\n${eq.trim()}\n$$\n\n`;
        }
        return match;
      });
      text = text.replace(/\\sqrt(\d+)(?![0-9{])/g, "\\sqrt{$1}");
    }

    // Restore code before display-math/link protection so inline math scanner respects both
    text = text.replace(/%%CLEAN_CODE_(\d+)%%/g, (_, idx) => fenceStash[Number(idx)] || "");

    if (cfg.normalizeOcrMath) {
      const displayBlocks = [];
      text = text.replace(/(```[\s\S]*?```|`[^`\n]+?`|\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]|!?\[[^\]]*\]\([^)]*\))/g, (m) => {
        displayBlocks.push(m);
        return `%%DISPLAY_PREVENT_${displayBlocks.length - 1}%%`;
      });

      for (let i = 0; i < 3; i += 1) {
        text = text.replace(
          /\(([^()\n]{0,160}(?:\\[a-zA-Z]+|\b[a-zA-Z]{1,3}\s*=\s*[^()\n]{1,120})[^()\n]{0,160})\)/g,
          (_, inner) => `$${inner.trim()}$`
        );
      }
      text = text.replace(/(?<=\s)\(([a-zA-Z])\)(?=[.,\s])/g, (_, v) => `$${v}$`);
      text = text.replace(/\(([a-zA-Z]\^[0-9]+)\)/g, (_, v) => `$${v}$`);

      text = text.replace(/%%DISPLAY_PREVENT_(\d+)%%/g, (_, idx) => displayBlocks[Number(idx)] || "");
    }

    if (cfg.formatDiagramCards) {
      text = text.replace(
        /(?:^|\n)(?:###\s*)?Diagram\s*\n([\s\S]*?)(?=\n(?:Solution|Problem|Step|\*\*Step|###|Question|\n\n[A-Z]|$))/g,
        (match, diagContent) => {
          if (diagContent.includes("```") || diagContent.includes("<svg") || diagContent.includes("<pre")) {
            return match;
          }
          const cleanDiag = diagContent.trim();
          if (cleanDiag) {
            return `\n\n<div class="diagram-card"><div class="diagram-card-title">Diagram</div><pre class="ascii-diagram">\n${escapeHtml(cleanDiag)}\n</pre></div>\n\n`;
          }
          return match;
        }
      );
    }

    if (cfg.stripCitations) {
      text = text.replace(/\[\s*cite:\s*[^\]]+\]/gi, "");
      text = text.replace(/\bcite:\s*\d+\b/gi, "");
      text = text.replace(/\[\s*citation:\s*[^\]]+\]/gi, "");
    }

    if (cfg.autoCalloutHeaders) {
      text = text.replace(/^(?:CAT\s+)?Shortcut:\s*(.+)$/gm, "\n> [TRICK]\n> **Speed Hack / Shortcut:** $1\n");
      text = text.replace(/^(?:Exam\s+)?(?:Trap|Pitfall|Warning):\s*(.+)$/gm, "\n> [TRAP]\n> **Exam Trap / Pitfall:** $1\n");
      text = text.replace(/^Step\s+(\d+):\s*(.+)$/gm, "**Step $1: $2**");
      text = text.replace(/^Answer:\s*(.+)$/gm, (_, ans) => `**Answer:** <mark>${escapeHtml(ans.trim())}</mark>\n`);
    }

    if (cfg.healWhitespaceAndCode) {
      text = text.replace(/\n{3,}/g, "\n\n");
    }

    return text.trim();
  }

  /* Pandoc-safe math & code protector: opening $ not followed by whitespace;
     closing $ not preceded by whitespace and not followed by a digit. */
  function protectMathAndCode(text, opts) {
    const cfg = opts || {};
    const codeBlocks = [];
    const mathBlocks = [];

    let protectedText = String(text || "").replace(/(```[\s\S]*?```|`[^`\n]+?`)/g, (match) => {
      const placeholder = `%%PRESERVED_CODE_${codeBlocks.length}%%`;
      codeBlocks.push(match);
      return placeholder;
    });

    function pushMath(rawDelimiters, tex, display) {
      const idx = mathBlocks.length;
      mathBlocks.push({ raw: rawDelimiters, tex: String(tex || "").trim(), display: Boolean(display) });
      return `%%PRESERVED_MATH_${idx}%%`;
    }

    protectedText = protectedText.replace(/(\\begin\{([a-zA-Z*]+)\}[\s\S]*?\\end\{\2\})/g, (match) => {
      const stripped = match.replace(/^\$\$|\$\$$/g, "");
      return pushMath(`$$${stripped}$$`, stripped, true);
    });

    protectedText = protectedText.replace(/\$\$([\s\S]*?)\$\$/g, (match, inner) => pushMath(match, inner, true));
    protectedText = protectedText.replace(/\\\[([\s\S]*?)\\\]/g, (match, inner) => pushMath(match, inner, true));
    protectedText = protectedText.replace(/\\\(([^\n]+?)\\\)/g, (match, inner) => pushMath(match, inner, false));

    // Pandoc inline $...$ scanner (single-line)
    let out = "";
    let i = 0;
    while (i < protectedText.length) {
      if (protectedText[i] === "\\" && protectedText[i + 1] === "$") {
        out += cfg.unescapeDollar === false ? "\\$" : "$";
        i += 2;
        continue;
      }
      if (protectedText[i] === "$") {
        const nextCh = protectedText[i + 1] || "";
        if (!nextCh || /\s/.test(nextCh)) {
          out += "$";
          i += 1;
          continue;
        }
        let j = i + 1;
        let found = -1;
        while (j < protectedText.length) {
          if (protectedText[j] === "\n") break;
          if (protectedText[j] === "\\" && j + 1 < protectedText.length) {
            j += 2;
            continue;
          }
          if (protectedText[j] === "$") {
            const prevCh = protectedText[j - 1] || "";
            const afterCh = protectedText[j + 1] || "";
            if (prevCh && !/\s/.test(prevCh) && !(afterCh && /\d/.test(afterCh))) {
              found = j;
              break;
            }
            // If an inner '$' cannot close and opens a new token (" $x"), abandon outer candidate
            if (/\s/.test(prevCh) && afterCh && !/\s/.test(afterCh)) {
              break;
            }
          }
          j += 1;
        }
        if (found > i + 1) {
          const inner = protectedText.slice(i + 1, found);
          out += pushMath(`$${inner}$`, inner, false);
          i = found + 1;
          continue;
        }
      }
      out += protectedText[i];
      i += 1;
    }

    // Protect standalone '<' that are not tags/tokens
    if (cfg.escapeLt !== false) {
      out = out.replace(/<(?![a-zA-Z/!?]|%)/g, "&lt;");
    }

    // Restore code blocks so marked renders <pre><code> natively
    out = out.replace(/%%PRESERVED_CODE_(\d+)%%/g, (_, idx) => codeBlocks[Number(idx)] || "");

    return {
      protectedText: out,
      preservedBlocks: mathBlocks.map((item) => item.raw),
      mathEntries: mathBlocks,
    };
  }

  function restoreMathAndCode(html, preservedBlocks) {
    if (!preservedBlocks || !Array.isArray(preservedBlocks)) return String(html || "");
    return String(html || "").replace(/%%PRESERVED_MATH_(\d+)%%/g, (match, index) => {
      const entry = preservedBlocks[Number(index)];
      if (entry === undefined) return match;
      return typeof entry === "string" ? entry : String(entry.raw || match);
    });
  }

  function renderMathHtml(tex, display, katexLib) {
    const kx = katexLib || (typeof globalThis !== "undefined" ? globalThis.katex : null);
    const trimmed = String(tex || "").trim();
    if (!trimmed) return "";
    if (kx && typeof kx.renderToString === "function") {
      try {
        return kx.renderToString(trimmed, {
          displayMode: Boolean(display),
          throwOnError: true,
          strict: false,
          trust: false,
          maxSize: 50,
          maxExpand: 300,
        });
      } catch (_) {
        const delim = display ? "$$" : "$";
        return `<code class="ef-math-fallback">${escapeHtml(delim + trimmed + delim)}</code>`;
      }
    }
    const delim = display ? "$$" : "$";
    return `<code class="ef-math-fallback">${escapeHtml(delim + trimmed + delim)}</code>`;
  }

  function isSafeNoteImageUri(src) {
    const raw = String(src || "").trim();
    if (!raw) return false;
    if (LOCAL_IMG_RE.test(raw)) return true;
    if (DATA_IMG_RE.test(raw)) {
      const comma = raw.indexOf(",");
      const approxBytes = Math.floor((raw.length - comma - 1) * 0.75);
      return approxBytes <= MAX_IMAGE_BYTES;
    }
    return false;
  }

  function isRemoteImageUrl(src) {
    return /^https?:\/\//i.test(String(src || "").trim()) || /^\/\//.test(String(src || "").trim());
  }

  function slugifyHeading(text) {
    return String(text || "")
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, "")
      .trim()
      .replace(/\s+/g, "-") || "section";
  }

  function computeStats(raw, density) {
    const text = stripBom(raw || "");
    const words = text.trim() ? text.trim().split(/\s+/).filter(Boolean).length : 0;
    const chars = text.length;
    const lines = text ? text.split("\n").length : 0;
    const densityCfg = DENSITIES[density] || DENSITIES.medium;
    const estimatedPages = words === 0 ? 0 : Math.max(1, Math.ceil(words / densityCfg.wordsPerPage));
    return { words, chars, lines, estimatedPages };
  }

  function extractTitleFromMarkdown(raw, fallback) {
    const cleaned = cleanMarkdownText(raw || "", { autoCalloutHeaders: false, wrapLatex: false });
    const lines = cleaned.split("\n");
    let firstH2 = "";
    for (let i = 0; i < lines.length; i += 1) {
      const m1 = /^#\s+(.+?)\s*#*$/.exec(lines[i]);
      if (m1 && m1[1]) {
        return sanitizeFilename(m1[1], fallback);
      }
      if (!firstH2) {
        const m2 = /^##\s+(.+?)\s*#*$/.exec(lines[i]);
        if (m2 && m2[1]) firstH2 = m2[1];
      }
    }
    if (firstH2) return sanitizeFilename(firstH2, fallback);
    return fallback || "Study-Notes";
  }

  function extractDocMeta(targetOrMarkdown, fallback) {
    const fb = fallback || "Study-Notes";
    let title = fb;
    if (targetOrMarkdown && typeof targetOrMarkdown === "object" && typeof targetOrMarkdown.querySelector === "function") {
      const firstH1 = targetOrMarkdown.querySelector("h1");
      const firstHeading = firstH1 || targetOrMarkdown.querySelector("h2");
      if (firstHeading && (firstHeading.textContent || "").trim()) {
        title = sanitizeFilename(firstHeading.textContent, fb);
      }
    } else if (typeof targetOrMarkdown === "string") {
      title = extractTitleFromMarkdown(targetOrMarkdown, fb);
    }
    return { title, pdfFilename: `${title}.pdf` };
  }

  function buildTableOfContents(rawOrRoot) {
    const toc = [];
    const seenIds = new Map();
    function nextId(text) {
      const base = slugifyHeading(text);
      const count = seenIds.get(base) || 0;
      seenIds.set(base, count + 1);
      return count === 0 ? base : `${base}-${count}`;
    }

    if (rawOrRoot && typeof rawOrRoot === "object" && typeof rawOrRoot.querySelectorAll === "function") {
      rawOrRoot.querySelectorAll("h1, h2, h3").forEach((el) => {
        const level = Number(el.tagName.slice(1));
        const text = (el.textContent || "").trim();
        if (!text) return;
        const id = el.id || nextId(text);
        if (!el.id) el.id = id;
        toc.push({ level, text, id });
      });
      return toc;
    }

    const lines = stripBom(rawOrRoot || "").split("\n");
    let inFence = false;
    for (let i = 0; i < lines.length; i += 1) {
      const t = lines[i].trim();
      if (t.startsWith("```")) {
        inFence = !inFence;
        continue;
      }
      if (inFence) continue;
      const m = /^(#{1,3})\s+(.+?)\s*#*$/.exec(lines[i]);
      if (m) {
        const text = m[2].replace(/[*_`]/g, "").trim();
        if (text) toc.push({ level: m[1].length, text, id: nextId(text) });
      }
    }
    return toc;
  }

  function renderMarkdownToCleanHtml(raw, deps, options) {
    const resolvedDeps = deps || {};
    const markedLib = resolvedDeps.marked || (typeof globalThis !== "undefined" ? globalThis.marked : null);
    const purifyLib = resolvedDeps.DOMPurify || (typeof globalThis !== "undefined" ? globalThis.DOMPurify : null);
    const katexLib = resolvedDeps.katex || (typeof globalThis !== "undefined" ? globalThis.katex : null);
    const opts = options || {};

    const normalized = stripBom(raw || "");
    if (!normalized.trim()) {
      return {
        html: "",
        blocks: [],
        blockedRemoteImages: [],
        hasOversizedDataImages: false,
        stats: computeStats("", opts.density),
        meta: { title: "Study-Notes", pdfFilename: "Study-Notes.pdf" },
      };
    }

    const cleanupOpts = resolveCleanupOptions(opts.cleanup);
    const formatted = opts.autoFormat === false ? normalized : autoFormatMathAndSymbols(normalized, cleanupOpts);
    const cleaned = cleanMarkdownText(formatted, cleanupOpts);

    // Extract ONLY cleanMarkdownText's trusted constructs before disabling raw HTML in marked.
    const safeConstructs = [];
    function stashConstruct(htmlStr) {
      const idx = safeConstructs.length;
      safeConstructs.push(htmlStr);
      return `@@EF_TRUSTED_${idx}@@`;
    }

    let staged = cleaned;
    staged = staged.replace(/<div class="page-break"><\/div>/g, () =>
      stashConstruct('<div class="page-break" aria-hidden="true"></div>')
    );
    staged = staged.replace(/<mark>([\s\S]*?)<\/mark>/g, (_, inner) =>
      stashConstruct(`<mark>${escapeHtml(inner).replace(/&amp;(amp|lt|gt|quot|#39);/g, "&$1;")}</mark>`)
    );
    staged = staged.replace(
      /<div class="diagram-card"><div class="diagram-card-title">Diagram<\/div><pre class="ascii-diagram">\n([\s\S]*?)\n<\/pre><\/div>/g,
      (_, body) =>
        stashConstruct(
          `<div class="diagram-card"><div class="diagram-card-title">Diagram</div><pre class="ascii-diagram">${body}</pre></div>`
        )
    );

    const { protectedText, mathEntries } = protectMathAndCode(staged);
    const blockedRemoteImages = [];
    const safeImages = [];
    let hasOversizedDataImages = false;

    let rawHtml;
    if (markedLib && typeof markedLib.parse === "function") {
      const renderer = new markedLib.Renderer();
      renderer.html = (token) => {
        const text = typeof token === "string" ? token : (token && (token.raw || token.text)) || "";
        return escapeHtml(text);
      };
      renderer.code = (token) => {
        const rawCode = typeof token === "string" ? token : (token && token.text) || "";
        const langRaw = String((typeof token === "object" && token && token.lang) || "")
          .trim()
          .toLowerCase();
        if (langRaw === "mermaid") {
          return `<div class="ef-mermaid-pending" tabindex="0"><pre class="ef-mermaid-src"><code class="language-mermaid">${escapeHtml(rawCode)}</code></pre></div>`;
        }
        const normLang = SAFE_CODE_LANGS.has(langRaw) ? (langRaw === "c++" ? "cpp" : langRaw) : "";
        const clsAttr = normLang ? ` class="language-${escapeHtml(normLang)}"` : "";
        return `<pre tabindex="0"><code${clsAttr}>${escapeHtml(rawCode)}</code></pre>`;
      };
      renderer.table = (token) => {
        const headers = (token.header || [])
          .map((cell) => {
            const align = cell.align ? ` style="text-align:${escapeHtml(cell.align)}"` : "";
            const inner = markedLib.parseInline(cell.text || "", { renderer });
            return `<th scope="col"${align}>${inner}</th>`;
          })
          .join("");
        const rows = (token.rows || [])
          .map((row) => {
            const tds = row
              .map((cell) => {
                const align = cell.align ? ` style="text-align:${escapeHtml(cell.align)}"` : "";
                const inner = markedLib.parseInline(cell.text || "", { renderer });
                return `<td${align}>${inner}</td>`;
              })
              .join("");
            return `<tr>${tds}</tr>`;
          })
          .join("");
        return `<div class="ef-notes-table-wrap" tabindex="0"><table><thead><tr>${headers}</tr></thead><tbody>${rows}</tbody></table></div>`;
      };
      renderer.image = (token) => {
        const href = String((token && token.href) || "").trim();
        const alt = String((token && token.text) || "").trim();
        const title = String((token && token.title) || "").trim();
        if (isRemoteImageUrl(href)) {
          blockedRemoteImages.push(href);
          return `<span class="ef-remote-img-blocked" role="note">[Remote image blocked: ${escapeHtml(alt || "remote image")}]</span>`;
        }
        if (DATA_IMG_RE.test(href) && !isSafeNoteImageUri(href)) {
          hasOversizedDataImages = true;
          return `<span class="ef-remote-img-blocked" role="note">[Data URI image exceeds 300 KB limit]</span>`;
        }
        if (!isSafeNoteImageUri(href)) {
          return `<span class="ef-remote-img-blocked" role="note">[Unsupported image source]</span>`;
        }
        const titleAttr = title ? ` title="${escapeHtml(title)}"` : "";
        const caption = title || alt ? `<figcaption>${escapeHtml(title || alt)}</figcaption>` : "";
        const idx = safeImages.length;
        safeImages.push(
          `<figure class="ef-notes-figure"><img class="ef-notes-img" src="${escapeHtml(href)}" alt="${escapeHtml(alt)}"${titleAttr} />${caption}</figure>`
        );
        return `@@EF_SAFE_IMG_${idx}@@`;
      };
      renderer.link = (token) => {
        const href = String((token && token.href) || "").trim();
        const rawText = String((token && token.text) || href);
        if (!/^(?:https?:\/\/|mailto:|#)/i.test(href)) {
          return `<span>${escapeHtml(rawText)}</span>`;
        }
        const renderedInner = token && token.tokens && markedLib.Parser
          ? markedLib.parseInline(rawText, { renderer })
          : escapeHtml(rawText);
        return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${renderedInner}</a>`;
      };

      rawHtml = markedLib.parse(protectedText, { gfm: true, breaks: false, renderer });
    } else {
      rawHtml = `<p>${escapeHtml(protectedText).replace(/\n\n+/g, "</p><p>")}</p>`;
    }

    let cleanHtml = rawHtml;
    if (purifyLib && typeof purifyLib.sanitize === "function") {
      cleanHtml = purifyLib.sanitize(rawHtml, {
        ALLOWED_TAGS: [
          "p", "br", "strong", "b", "em", "i", "del", "s", "mark", "code", "pre",
          "blockquote", "ul", "ol", "li", "input", "h1", "h2", "h3", "h4", "h5", "h6",
          "hr", "table", "thead", "tbody", "tr", "th", "td",
          "figure", "figcaption", "img", "div", "span", "a",
        ],
        ALLOWED_ATTR: [
          "class", "style", "scope", "href", "target", "rel", "src", "alt", "title",
          "type", "checked", "disabled", "tabindex", "id", "role", "aria-label", "dir",
        ],
        ALLOW_DATA_ATTR: false,
        ALLOW_UNKNOWN_PROTOCOLS: false,
      });
    } else {
      // Defense-in-depth script/handler/style scrub when running in Node without DOMPurify
      cleanHtml = cleanHtml
        .replace(/<script[\s\S]*?<\/script>/gi, "")
        .replace(/<style[\s\S]*?<\/style>/gi, "")
        .replace(/\son[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, "");
    }

    // Restore validated local/data images AFTER DOMPurify (all attributes escaped and URI-validated)
    cleanHtml = cleanHtml.replace(/@@EF_SAFE_IMG_(\d+)@@/g, (_, idx) => safeImages[Number(idx)] || "");

    // Restore trusted cleanMarkdown constructs
    cleanHtml = cleanHtml.replace(/(?:<p>\s*)?@@EF_TRUSTED_(\d+)@@(?:\s*<\/p>)?/g, (full, idx) => {
      const piece = safeConstructs[Number(idx)] || "";
      if (piece.startsWith("<div ") && !full.startsWith("<div")) return piece;
      return piece;
    });

    // Inject KaTeX rendered HTML (or fallback code spans) AFTER DOMPurify
    cleanHtml = cleanHtml.replace(/%%PRESERVED_MATH_(\d+)%%/g, (_, idx) => {
      const item = mathEntries[Number(idx)];
      if (!item) return "";
      if (katexLib && typeof katexLib.renderToString === "function") {
        return renderMathHtml(item.tex, item.display, katexLib);
      }
      return escapeHtml(item.raw);
    });

    // Assign stable heading IDs in generated HTML
    const seenIds = new Map();
    cleanHtml = cleanHtml.replace(/<(h[1-3])([^>]*)>([\s\S]*?)<\/\1>/gi, (full, tag, attrs, inner) => {
      if (/\sid=/.test(attrs)) return full;
      const plain = inner.replace(/<[^>]+>/g, "").trim();
      if (!plain) return full;
      const base = slugifyHeading(plain);
      const c = seenIds.get(base) || 0;
      seenIds.set(base, c + 1);
      const id = c === 0 ? base : `${base}-${c}`;
      return `<${tag} id="${escapeHtml(id)}"${attrs}>${inner}</${tag}>`;
    });

    const stats = computeStats(normalized, opts.density);
    const meta = extractDocMeta(normalized);
    return {
      html: cleanHtml,
      blockedRemoteImages,
      hasOversizedDataImages,
      stats,
      meta,
    };
  }

  function createCalloutSvg(doc, type) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = doc.createElementNS(ns, "svg");
    svg.setAttribute("class", "callout-icon");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2.5");
    svg.setAttribute("aria-hidden", "true");
    const paths = CALLOUT_ICON_PATHS[type] || CALLOUT_ICON_PATHS.note;
    for (let i = 0; i < paths.length; i += 1) {
      const p = doc.createElementNS(ns, "path");
      p.setAttribute("d", paths[i]);
      svg.appendChild(p);
    }
    return svg;
  }

  function stripTextPatternsFromNode(rootNode, patterns) {
    const doc = rootNode.ownerDocument;
    if (!doc) return;
    const walker = doc.createTreeWalker(rootNode, 4); // NodeFilter.SHOW_TEXT = 4
    const textNodes = [];
    let current = walker.nextNode();
    while (current) {
      textNodes.push(current);
      current = walker.nextNode();
    }
    for (let i = 0; i < textNodes.length; i += 1) {
      let val = textNodes[i].nodeValue || "";
      for (let j = 0; j < patterns.length; j += 1) {
        val = val.replace(patterns[j], "");
      }
      textNodes[i].nodeValue = val;
    }
  }

  function makeCalloutElement(doc, type, title) {
    const calloutDiv = doc.createElement("div");
    calloutDiv.className = `callout callout-${type}`;
    const header = doc.createElement("div");
    header.className = "callout-header";
    header.appendChild(createCalloutSvg(doc, type));
    const span = doc.createElement("span");
    span.textContent = title;
    header.appendChild(span);
    const body = doc.createElement("div");
    body.className = "callout-body";
    calloutDiv.appendChild(header);
    calloutDiv.appendChild(body);
    return { calloutDiv, body };
  }

  function processCallouts(target) {
    if (!target || typeof target.querySelectorAll !== "function") return;
    const doc = target.ownerDocument || (typeof document !== "undefined" ? document : null);
    if (!doc) return;

    // 1. Standard Markdown blockquotes (> [!NOTE], > [FORMULA], etc.)
    const blockquotes = Array.from(target.querySelectorAll("blockquote"));
    blockquotes.forEach((bq) => {
      const contentText = bq.textContent || "";
      let type = "quote";
      let title = "Note";

      if (/\[!NOTE\]|\[NOTE\]|\bNote:/i.test(contentText)) {
        type = "note";
        title = "Key Note";
      } else if (/\[!TIP\]|\[TRICK\]|\[TIP\]|\bTip:|\bTrick:/i.test(contentText)) {
        type = "tip";
        title = "Pro Tip / Strategy";
      } else if (/\[!WARNING\]|\[!CAUTION\]|\[TRAP\]|\[WARNING\]|\bWarning:|\bTrap:/i.test(contentText)) {
        type = "warning";
        title = "Warning / Trap";
      } else if (/\[!IMPORTANT\]|\[FORMULA\]|\bFormula:|\bKey Formula:|CORE FORMULA/i.test(contentText)) {
        type = "formula";
        title = "Core Formula / Principle";
      }

      stripTextPatternsFromNode(bq, [
        /^\s*\[!(?:NOTE|TIP|WARNING|IMPORTANT|CAUTION)\]\s*/gi,
        /^\s*(?:>\s*)?\[(?:FORMULA|TRICK|TRAP|NOTE|TIP|WARNING)\]\s*/gi,
        /\s*(?:>\s*)?\[(?:FORMULA|TRICK|TRAP|NOTE|TIP|WARNING)\]\s*/gi,
        /^\s*(?:Note|Tip|Trick|Warning|Trap|Formula):\s*/i,
      ]);

      // Remove empty <br> or empty <p> left behind after marker removal
      Array.from(bq.querySelectorAll("p")).forEach((p) => {
        while (p.firstChild && p.firstChild.nodeName === "BR") {
          p.removeChild(p.firstChild);
        }
        if (!(p.textContent || "").trim() && !p.querySelector("img, svg, .katex, code, pre")) {
          p.remove();
        }
      });

      const { calloutDiv, body } = makeCalloutElement(doc, type, title);
      while (bq.firstChild) {
        body.appendChild(bq.firstChild);
      }
      if (bq.parentNode) bq.parentNode.replaceChild(calloutDiv, bq);
    });

    // 2. Trailing markers (> [FORMULA] or [FORMULA]) on <p> or <li>
    const markerRe = /(?:^|\s|>)>\s*\[(FORMULA|TRICK|TRAP|NOTE|TIP|WARNING)\]|\s*\[(FORMULA|TRICK|TRAP|NOTE|TIP|WARNING)\]\s*$/i;
    const anyMarkerRe = /(?:>\s*)?\[(FORMULA|TRICK|TRAP|NOTE|TIP|WARNING)\]/i;
    const formulaNodes = Array.from(target.querySelectorAll("p, li")).filter((el) =>
      markerRe.test(el.textContent || "")
    );

    formulaNodes.forEach((el) => {
      if (!el.parentNode || (typeof el.closest === "function" && el.closest(".callout"))) return;

      const txt = el.textContent || "";
      const match = txt.match(markerRe);
      if (!match) return;
      const tag = String(match[1] || match[2] || "FORMULA").toUpperCase();

      let type = "formula";
      let title = "Core Formula / Principle";
      if (tag === "NOTE") {
        type = "note";
        title = "Key Note";
      } else if (tag === "TIP" || tag === "TRICK") {
        type = "tip";
        title = "Pro Tip / Strategy";
      } else if (tag === "WARNING" || tag === "TRAP") {
        type = "warning";
        title = "Warning / Trap";
      }

      stripTextPatternsFromNode(el, [
        /\s*(?:>\s*)?\[(FORMULA|TRICK|TRAP|NOTE|TIP|WARNING)\]/gi,
      ]);

      const elementsToWrap = [el];
      let prev = el.previousElementSibling;
      while (prev && !(typeof prev.closest === "function" && prev.closest(".callout"))) {
        const prevTxt = (prev.textContent || "").trim();
        if (anyMarkerRe.test(prevTxt)) break;
        if (/^H[1-6]$/.test(prev.tagName)) break;
        if (prev.classList && prev.classList.contains("callout")) break;
        const firstTag = prev.firstElementChild ? prev.firstElementChild.tagName : "";
        if (
          prev.tagName === "P" &&
          !prev.classList.contains("katex-display") &&
          (firstTag === "STRONG" || firstTag === "B" || /^[A-Z][a-zA-Z0-9\s\-/()]+:/.test(prevTxt))
        ) {
          break;
        }
        elementsToWrap.unshift(prev);
        prev = prev.previousElementSibling;
      }

      const { calloutDiv, body } = makeCalloutElement(doc, type, title);
      const anchor = elementsToWrap[0];
      const parent = anchor.parentNode;
      parent.insertBefore(calloutDiv, anchor);
      elementsToWrap.forEach((node) => {
        body.appendChild(node);
      });
    });
  }

  function buildPrintCss(settings, options) {
    const cfg = Object.assign({}, DEFAULT_PRINT_SETTINGS, settings || {});
    const pageSize = cfg.paperSize === "Letter" ? "letter" : "A4";
    const orientation = cfg.orientation === "landscape" ? "landscape" : "portrait";
    const marginMm = [8, 12, 18].includes(Number(cfg.marginMm)) ? Number(cfg.marginMm) : 12;
    const baseFontCss =
      cfg.baseFont === "outfit"
        ? "'Outfit', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif"
        : cfg.baseFont === "serif"
          ? "Georgia, 'Times New Roman', serif"
          : "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";

    const paletteVars = `
      :root, [data-theme="navy"] {
        --primary: #1e3a8a; --primary-dark: #1e293b; --primary-light: #eff6ff; --primary-border: #3b82f6;
        --accent: #2563eb; --text-main: #0f172a; --text-muted: #475569; --bg-page: #ffffff;
        --border: #cbd5e1; --table-header-bg: #1e293b; --table-header-color: #ffffff;
        --table-row-alt: #f8fafc; --code-bg: #0f172a; --code-color: #f8fafc;
      }
      [data-theme="emerald"] {
        --primary: #065f46; --primary-dark: #064e3b; --primary-light: #ecfdf5; --primary-border: #10b981;
        --accent: #059669; --text-main: #064e3b; --text-muted: #374151; --bg-page: #ffffff;
        --border: #a7f3d0; --table-header-bg: #064e3b; --table-header-color: #ffffff;
        --table-row-alt: #f0fdf4; --code-bg: #022c22; --code-color: #ecfdf5;
      }
      [data-theme="purple"] {
        --primary: #4c1d95; --primary-dark: #3b0764; --primary-light: #f5f3ff; --primary-border: #8b5cf6;
        --accent: #7c3aed; --text-main: #1e1b4b; --text-muted: #4c1d95; --bg-page: #ffffff;
        --border: #ddd6fe; --table-header-bg: #3b0764; --table-header-color: #ffffff;
        --table-row-alt: #faf5ff; --code-bg: #1e1b4b; --code-color: #f5f3ff;
      }
      [data-theme="amber"] {
        --primary: #78350f; --primary-dark: #451a03; --primary-light: #fffbeb; --primary-border: #f59e0b;
        --accent: #d97706; --text-main: #292524; --text-muted: #57534e; --bg-page: #ffffff;
        --border: #fde68a; --table-header-bg: #451a03; --table-header-color: #ffffff;
        --table-row-alt: #fff8f0; --code-bg: #292524; --code-color: #fffbeb;
      }
      [data-size="small"] { --font-body: 9.5px; --line-height: 1.32; --h1-size: 13.5px; --h2-size: 11px; --h3-size: 10px; }
      [data-size="medium"] { --font-body: 10.5px; --line-height: 1.38; --h1-size: 15px; --h2-size: 12px; --h3-size: 10.8px; }
      [data-size="large"] { --font-body: 11.5px; --line-height: 1.42; --h1-size: 16.5px; --h2-size: 13px; --h3-size: 11.8px; }
    `;

    const safeHeaderCss = cfg.headerText
      ? `@top-center { content: "${String(cfg.headerText).replace(/["\\]/g, "").slice(0, 120)}"; font-family: ${baseFontCss}; font-size: 8pt; color: #64748b; }`
      : "";
    const safeFooterCss = cfg.showFooter
      ? `@bottom-center { content: "Page " counter(page) " of " counter(pages); font-family: ${baseFontCss}; font-size: 8pt; color: #64748b; }`
      : "";

    const lightCodeOverrides =
      cfg.printCodeTheme === "light" || !cfg.printBackgrounds
        ? `pre { background: #f8fafc !important; color: #0f172a !important; border: 1px solid #cbd5e1 !important; }`
        : "";
    const noBgOverrides = !cfg.printBackgrounds
      ? `
        * { -webkit-print-color-adjust: economy !important; print-color-adjust: economy !important; }
        h1, code:not(pre code), .callout, .diagram-card, tr:nth-child(even) { background: #ffffff !important; }
        th { background: #f1f5f9 !important; color: #0f172a !important; }
        mark { background: transparent !important; border-bottom: 1.5px solid #ca8a04; color: #0f172a !important; }
      `
      : `
        * { -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
      `;

    const screenOnlyPageBreak = options && options.includeInteractiveToolbar
      ? `.ef-print-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 10px 16px; background: #0f172a; color: #f8fafc; font-size: 12px; position: sticky; top: 0; z-index: 20; }
         .ef-print-bar button { background: #2563eb; color: #fff; border: 0; border-radius: 6px; padding: 6px 12px; font-weight: 600; cursor: pointer; }
         .ef-sheet-wrap { max-width: ${pageSize === "letter" ? "8.5in" : "210mm"}; margin: 16px auto; background: #fff; padding: ${marginMm}mm; box-shadow: 0 2px 12px rgba(0,0,0,0.08); }
         @media print { .ef-print-bar { display: none !important; } .ef-sheet-wrap { max-width: 100%; margin: 0; padding: 0; box-shadow: none; } }`
      : "";

    return `
      ${paletteVars}
      @page {
        size: ${pageSize} ${orientation};
        margin: ${marginMm}mm;
        ${safeHeaderCss}
        ${safeFooterCss}
      }
      html, body { margin: 0; padding: 0; background: #ffffff; color: var(--text-main); font-family: ${baseFontCss}; font-size: var(--font-body); line-height: var(--line-height); orphans: 2; widows: 2; }
      ${noBgOverrides}
      .ef-notes-paper-content.two-column { column-count: 2; column-gap: 18px; column-rule: 1px solid #e2e8f0; }
      .ef-notes-paper-content.two-column table { table-layout: fixed; word-break: break-word; }
      .ef-doc-title-block { column-span: all; border-bottom: 2px solid var(--primary); padding-bottom: 6px; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: baseline; }
      .ef-doc-title-text { font-family: 'Outfit', ${baseFontCss}; font-size: 16px; font-weight: 800; color: var(--primary); margin: 0; }
      .ef-doc-date { font-size: 9px; color: var(--text-muted); }
      .ef-print-toc { column-span: all; border: 1px solid var(--border); background: #f8fafc; border-radius: 6px; padding: 8px 12px; margin-bottom: 12px; break-inside: avoid; page-break-inside: avoid; }
      .ef-print-toc-title { font-family: 'Outfit', ${baseFontCss}; font-size: 10.5px; font-weight: 700; text-transform: uppercase; color: var(--primary); margin-bottom: 4px; }
      .ef-print-toc ul { list-style: none; padding-left: 0; margin: 0; }
      .ef-print-toc li { margin: 2px 0; }
      .ef-print-toc li.toc-lvl-2 { padding-left: 12px; }
      .ef-print-toc li.toc-lvl-3 { padding-left: 24px; font-size: 0.92em; color: var(--text-muted); }
      h1 { column-span: all; font-family: 'Outfit', ${baseFontCss}; font-size: var(--h1-size); font-weight: 800; color: var(--primary); background: var(--primary-light); border-left: 4px solid var(--primary-border); padding: 5px 10px; margin: 10px 0 8px 0; text-transform: uppercase; letter-spacing: 0.02em; border-radius: 0 6px 6px 0; break-after: avoid; page-break-after: avoid; }
      h2 { font-family: 'Outfit', ${baseFontCss}; font-size: var(--h2-size); font-weight: 700; color: var(--primary-dark); border-bottom: 1.5px solid var(--primary-border); padding-bottom: 2px; margin: 8px 0 4px 0; text-transform: uppercase; letter-spacing: 0.02em; break-after: avoid; page-break-after: avoid; }
      h3 { font-family: 'Outfit', ${baseFontCss}; font-size: var(--h3-size); font-weight: 700; color: var(--text-main); margin: 6px 0 3px 0; break-after: avoid; page-break-after: avoid; }
      p, ul, ol { margin: 3px 0 5px 0; }
      ul, ol { padding-left: 15px; }
      li { margin-bottom: 2px; }
      ul:has(input[type="checkbox"]) { list-style-type: none; padding-left: 4px; }
      input[type="checkbox"] { accent-color: var(--primary); width: 11px; height: 11px; margin-right: 4px; vertical-align: middle; }
      strong { color: var(--primary-dark); font-weight: 700; }
      a { color: inherit; text-decoration: none; }
      mark { background: #fef08a; color: #854d0e; padding: 1px 4px; border-radius: 3px; font-weight: 600; }
      code:not(pre code) { font-family: 'Fira Code', monospace; font-size: 0.9em; background: var(--primary-light); color: var(--primary); border: 1px solid var(--border); padding: 1px 4px; border-radius: 4px; }
      pre { background: var(--code-bg); color: var(--code-color); padding: 8px 10px; border-radius: 6px; font-family: 'Fira Code', monospace; font-size: 9.5px; line-height: 1.4; overflow-x: auto; margin: 6px 0; border: 1px solid #1e293b; break-inside: avoid; page-break-inside: avoid; white-space: pre-wrap; word-break: break-word; }
      pre code { background: none; color: inherit; padding: 0; border: none; }
      ${lightCodeOverrides}
      .ef-notes-table-wrap { width: 100%; overflow-x: visible; margin: 6px 0 8px 0; }
      table { width: 100%; border-collapse: collapse; font-size: 9.5px; break-inside: avoid; page-break-inside: avoid; border-radius: 6px; overflow: hidden; }
      th, td { padding: 4px 7px; border: 1px solid var(--border); text-align: left; }
      th { background-color: var(--table-header-bg); color: var(--table-header-color); font-family: 'Outfit', ${baseFontCss}; font-weight: 700; font-size: 9.5px; text-transform: uppercase; }
      tr:nth-child(even) { background-color: var(--table-row-alt); }
      .ef-notes-figure { margin: 8px 0; text-align: center; break-inside: avoid; page-break-inside: avoid; }
      .ef-notes-figure img { max-width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--border); break-inside: avoid; page-break-inside: avoid; }
      .ef-notes-figure figcaption { font-size: 9px; color: var(--text-muted); margin-top: 3px; }
      .diagram-card { background: #f8fafc; border: 1.5px solid var(--border); border-radius: 8px; padding: 10px 14px; margin: 8px 0 10px 0; text-align: center; break-inside: avoid; page-break-inside: avoid; }
      .diagram-card-title { font-family: 'Outfit', ${baseFontCss}; font-size: 10.5px; font-weight: 700; text-transform: uppercase; color: var(--primary); margin-bottom: 6px; }
      .ascii-diagram { font-family: 'Fira Code', monospace !important; font-size: 9.5px !important; line-height: 1.25 !important; background: #0f172a !important; color: #38bdf8 !important; padding: 8px 12px !important; border-radius: 6px !important; display: inline-block; text-align: left; white-space: pre !important; }
      .callout { border-radius: 6px; padding: 6px 10px; margin: 6px 0; break-inside: avoid; page-break-inside: avoid; font-size: 9.8px; border: 1px solid transparent; }
      .callout-header { display: flex; align-items: center; gap: 6px; font-family: 'Outfit', ${baseFontCss}; font-weight: 700; font-size: 10px; text-transform: uppercase; margin-bottom: 3px; }
      .callout-icon { width: 14px; height: 14px; flex-shrink: 0; }
      .callout-note { background: #eff6ff; border-color: #bfdbfe; border-left: 4px solid #2563eb; color: #1e3a8a; }
      .callout-note .callout-header { color: #1d4ed8; }
      .callout-tip, .callout-trick { background: #f0fdf4; border-color: #bbf7d0; border-left: 4px solid #16a34a; color: #065f46; }
      .callout-tip .callout-header, .callout-trick .callout-header { color: #15803d; }
      .callout-warning, .callout-trap { background: #fef2f2; border-color: #fecaca; border-left: 4px solid #dc2626; color: #991b1b; }
      .callout-warning .callout-header, .callout-trap .callout-header { color: #b91c1c; }
      .callout-formula, .callout-important { background: #f5f3ff; border-color: #ddd6fe; border-left: 4px solid #7c3aed; color: #4c1d95; }
      .callout-formula .callout-header, .callout-important .callout-header { color: #6d28d9; }
      .callout-quote { background: #f8fafc; border-color: #e2e8f0; border-left: 4px solid #64748b; color: #334155; font-style: italic; }
      .katex-display { margin: 4px 0 !important; padding: 3px 0; overflow-x: auto; overflow-y: hidden; }
      .ef-mermaid-rendered svg, .mermaid svg { max-width: 100% !important; height: auto !important; display: block; margin: 4px auto; }
      .ef-mermaid-rendered svg .node rect, .ef-mermaid-rendered svg .node polygon, .ef-mermaid-rendered svg .node circle { fill: #eff6ff !important; stroke: #3b82f6 !important; stroke-width: 1.5px !important; }
      .ef-mermaid-rendered svg .edgePath path, .ef-mermaid-rendered svg path.flowchart-link { stroke: #475569 !important; fill: none !important; stroke-width: 1.5px !important; }
      .ef-mermaid-rendered svg .arrowheadPath, .ef-mermaid-rendered svg marker path { fill: #475569 !important; stroke: #475569 !important; }
      .ef-mermaid-rendered svg .nodeLabel, .ef-mermaid-rendered svg .edgeLabel, .ef-mermaid-rendered svg text { fill: #0f172a !important; color: #0f172a !important; font-family: ${baseFontCss}; font-size: 11px; }
      .ef-mermaid-rendered svg .labelBkg { background: #ffffff !important; }
      .ef-page-segment { display: block; }
      .ef-page-segment.has-next-break { break-after: page !important; page-break-after: always !important; }
      .page-break { break-after: page !important; page-break-after: always !important; height: 1px !important; margin: 0 !important; padding: 0 !important; border: none !important; overflow: hidden !important; }
      .ef-remote-img-blocked { display: inline-block; font-size: 9px; padding: 1px 5px; border: 1px dashed #94a3b8; border-radius: 4px; color: #64748b; }
      ${screenOnlyPageBreak}
    `;
  }

  function buildPrintHtmlDocument(params) {
    const p = params || {};
    const title = sanitizeFilename(p.title || "Study-Notes", "Study-Notes");
    const palette = PALETTES[p.palette] ? p.palette : "navy";
    const density = DENSITIES[p.density] ? p.density : "medium";
    const twoColumn = Boolean(p.twoColumn);
    const settings = Object.assign({}, DEFAULT_PRINT_SETTINGS, p.printSettings || {});
    const origin = p.origin || "";
    const hljsCssHref =
      settings.printCodeTheme === "light" || !settings.printBackgrounds
        ? `${origin}/static/vendor/hljs-github.min.css`
        : `${origin}/static/vendor/hljs-github-dark.min.css`;
    const tocItems = Array.isArray(p.tocItems) ? p.tocItems : [];

    let titleHtml = "";
    if (settings.includeTitleBlock) {
      const dateStr = escapeHtml(p.dateLabel || new Date().toLocaleDateString());
      titleHtml = `<header class="ef-doc-title-block"><div class="ef-doc-title-text">${escapeHtml(title)}</div><div class="ef-doc-date">${dateStr}</div></header>`;
    }

    let tocHtml = "";
    if (settings.includeToc && tocItems.length > 0) {
      const lis = tocItems
        .map(
          (item) =>
            `<li class="toc-lvl-${Number(item.level) || 1}"><a href="#${escapeHtml(item.id)}">${escapeHtml(item.text)}</a></li>`
        )
        .join("");
      tocHtml = `<nav class="ef-print-toc" aria-label="Table of contents"><div class="ef-print-toc-title">Contents</div><ul>${lis}</ul></nav>`;
    }

    const toolbarHtml = p.includeInteractiveToolbar
      ? `<div class="ef-print-bar"><span>Print Preview: <strong>${escapeHtml(title)}.pdf</strong></span><span>Tip: Enable "Background graphics" in print settings for colored cards.</span></div>`
      : "";

    const css = buildPrintCss(settings, { includeInteractiveToolbar: Boolean(p.includeInteractiveToolbar) });
    const bodyClass = twoColumn ? "ef-notes-paper-content two-column" : "ef-notes-paper-content";
    const segments = String(p.contentHtml || "")
      .split(/<div\s+class="page-break"[^>]*>\s*<\/div>/gi)
      .filter((chunk, idx, arr) => chunk.trim().length > 0 || (idx === 0 && arr.length === 1));

    let bodyMarkup = "";
    if (segments.length <= 1) {
      bodyMarkup = `<div id="ef-print-root" class="${bodyClass}">${titleHtml}${tocHtml}${p.contentHtml || ""}</div>`;
    } else {
      const inner = segments
        .map((segHtml, idx) => {
          const isLast = idx === segments.length - 1;
          const lead = idx === 0 ? `${titleHtml}${tocHtml}` : "";
          return `<section class="ef-page-segment${isLast ? "" : " has-next-break"}"><div class="${bodyClass}">${lead}${segHtml}</div></section>`;
        })
        .join("");
      bodyMarkup = `<div id="ef-print-root">${inner}</div>`;
    }

    return `<!doctype html>
<html lang="en" data-theme="${escapeHtml(palette)}" data-size="${escapeHtml(density)}">
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(title)}</title>
  <link rel="stylesheet" href="${escapeHtml(origin)}/static/vendor/fonts.css" />
  <link rel="stylesheet" href="${escapeHtml(origin)}/static/vendor/katex.min.css" />
  <link rel="stylesheet" href="${escapeHtml(hljsCssHref)}" />
  <style>${css}</style>
</head>
<body data-theme="${escapeHtml(palette)}" data-size="${escapeHtml(density)}">
  ${toolbarHtml}
  <main class="ef-sheet-wrap">
    ${bodyMarkup}
  </main>
</body>
</html>`;
  }

  const SAMPLE_NOTES = [
    "# Stochastic Calculus & Neural Optimization Sheet",
    "",
    "> [!NOTE]",
    "> Compact reference sheet combining probability inequalities, convex optimization, and architecture flow.",
    "",
    "## Core Inequalities & Moment Bounds",
    "",
    "For non-negative random variables and sub-Gaussian tails, we frequently bound tail risk at significance levels without confusing prices like ₹5 and $10 with inline formulas.",
    "",
    "Markov's and Chebyshev's bounds give first- and second-moment control:",
    "> [FORMULA]",
    "> $$P(X \\ge a) \\le \\frac{\\mathbb{E}[X]}{a}, \\qquad P(|X - \\mu| \\ge k\\sigma) \\le \\frac{1}{k^2}$$",
    "",
    "> [!TIP]",
    "> Always check finite variance ($\\sigma^2 < \\infty$) before invoking Chebyshev or the classical Central Limit Theorem.",
    "",
    "> [!WARNING]",
    "> Mistaking unbiased estimators for minimum-variance estimators is a classic exam trap when sample sizes are small.",
    "",
    "## Optimization Comparison Table",
    "",
    "| Optimizer | Update Rule | Mem | Best For |",
    "| :--- | :--- | :--- | :--- |",
    "| SGD+Mom | $v_t = \\beta v_{t-1} + \\nabla L_t$ | $O(d)$ | CNNs |",
    "| AdamW | Decoupled weight decay | $O(2d)$ | Transformers |",
    "| L-BFGS | Quasi-Newton | $O(md)$ | Small convex |",
    "",
    "==Key heuristic==: linear warmup followed by cosine annealing stabilizes early attention gradients.",
    "",
    "<!-- pagebreak -->",
    "",
    "## Training Step Implementation (PyTorch-style Pseudocode)",
    "",
    "```python",
    "def clip_and_step(params, optimizer, max_norm=1.0):",
    "    total_sq = sum(p.grad.pow(2).sum() for p in params if p.grad is not None)",
    "    scale = min(1.0, max_norm / (total_sq.sqrt() + 1e-6))",
    "    for p in params:",
    "        if p.grad is not None:",
    "            p.grad.mul_(scale)",
    "    optimizer.step()",
    "```",
    "",
    "## Pipeline Architecture",
    "",
    "```mermaid",
    "flowchart LR",
    "    A[Raw Input] --> B[Tokenize & Embed]",
    "    B --> C{Attention Blocks}",
    "    C --> D[LayerNorm + MLP]",
    "    D --> E[Cross-Entropy Loss]",
    "```",
    "",
    "### Pre-Exam Checklist",
    "",
    "- [x] Verify boundary conditions and normalization constants",
    "- [x] Check gradient variance under small batch sizes",
    "- [ ] Export final formula sheet to A4 PDF",
    "",
  ].join("\n");

  return {
    MAX_NOTES_BYTES,
    MAX_IMAGE_BYTES,
    MAX_DRAFTS_PER_USER,
    PALETTES,
    DENSITIES,
    DEFAULT_CLEANUP_OPTIONS,
    CLEANUP_OPTION_DEFS,
    DEFAULT_PRINT_SETTINGS,
    CALLOUT_ICON_PATHS,
    SAMPLE_NOTES,
    escapeHtml,
    resolveCleanupOptions,
    stripBom,
    utf8ByteLength,
    sanitizeFilename,
    stripStyleAndAtPage,
    autoFormatMathAndSymbols,
    cleanMarkdownText,
    protectMathAndCode,
    restoreMathAndCode,
    renderMathHtml,
    isSafeNoteImageUri,
    isRemoteImageUrl,
    slugifyHeading,
    computeStats,
    extractTitleFromMarkdown,
    extractDocMeta,
    buildTableOfContents,
    renderMarkdownToCleanHtml,
    processCallouts,
    buildPrintCss,
    buildPrintHtmlDocument,
  };
});
