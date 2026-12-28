/* Pure Markdown/Text -> Speech Segmentation & Normalization Pipeline for ExamForge Listen (#/listen) */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root && typeof root === "object") {
    root.SpeechPipeline = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const MAX_CHUNK_CHARS = 180;

  const DEFAULT_PRONUNCIATION_DICT = [
    { term: "ReLU", spoken: "rel you", caseSensitive: false },
    { term: "PyTorch", spoken: "pie torch", caseSensitive: false },
    { term: "NumPy", spoken: "num pie", caseSensitive: false },
    { term: "SciPy", spoken: "sigh pie", caseSensitive: false },
    { term: "k-NN", spoken: "k nearest neighbors", caseSensitive: false },
    { term: "XGBoost", spoken: "X G boost", caseSensitive: false },
    { term: "LaTeX", spoken: "lay tek", caseSensitive: false },
    { term: "SQL", spoken: "sequel", caseSensitive: true },
    { term: "softmax", spoken: "soft max", caseSensitive: false },
  ];

  const DEFAULT_ACRONYMS = {
    NASA: "Nasa",
    NEET: "neet",
    JEE: "J E E",
    SNAP: "snap",
    CAT: "cat",
    GATE: "gate",
    ISRO: "Isro",
    AIDS: "aids",
    COVID: "covid",
    STEM: "stem",
    RAM: "ram",
    ROM: "rom",
    PIN: "pin",
    SIM: "sim",
    PDF: "P D F",
    HTML: "H T M L",
    CSS: "C S S",
    CNN: "C N N",
    RNN: "R N N",
    GNN: "G N N",
    MLP: "M L P",
    MSE: "M S E",
    ROC: "R O C",
    AUC: "A U C",
    API: "A P I",
    CPU: "C P U",
    GPU: "G P U",
    NLP: "N L P",
    LLM: "L L M",
    OCR: "O C R",
    MCQ: "M C Q",
    TITA: "T I T A",
  };

  const COMMON_CAPS_WORDS = new Set([
    "THIS", "THAT", "THESE", "THOSE", "STOP", "NOW", "NOT", "VERY", "MORE", "MOST",
    "ONLY", "MUST", "NEED", "NEEDED", "WITH", "FROM", "HERE", "THERE", "TIME", "GOOD",
    "WORK", "WAIT", "HELP", "READ", "NOTE", "DONE", "TRUE", "FALSE", "NONE", "ALL",
    "ARE", "WAS", "WERE", "THE", "AND", "FOR", "BUT", "YOU", "YOUR", "WARNING",
    "CRITICAL", "ATTENTION", "IMPORTANT", "SHOUTING", "START", "END", "STEP", "RULE",
  ]);

  const GREEK_MAP = {
    alpha: "alpha",
    beta: "beta",
    gamma: "gamma",
    delta: "delta",
    epsilon: "epsilon",
    varepsilon: "epsilon",
    zeta: "zeta",
    eta: "eta",
    theta: "theta",
    vartheta: "theta",
    iota: "iota",
    kappa: "kappa",
    lambda: "lambda",
    mu: "mu",
    nu: "nu",
    xi: "xi",
    pi: "pi",
    rho: "rho",
    sigma: "sigma",
    tau: "tau",
    upsilon: "upsilon",
    phi: "phi",
    varphi: "phi",
    chi: "chi",
    psi: "psi",
    omega: "omega",
    Gamma: "capital gamma",
    Delta: "capital delta",
    Theta: "capital theta",
    Lambda: "capital lambda",
    Sigma: "capital sigma",
    Phi: "capital phi",
    Psi: "capital psi",
    Omega: "capital omega",
  };

  const MONTHS_EN = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
  ];

  const ABBREV_LIST = [
    { re: /\be\.g\.(?=\s|$)/gi, rep: "for example" },
    { re: /\bi\.e\.(?=\s|$)/gi, rep: "that is" },
    { re: /\betc\.(?=\s|$|[),;:])/gi, rep: "etcetera" },
    { re: /\bvs\.(?=\s|$)/gi, rep: "versus" },
    { re: /\bFig\.(?=\s*\d|\s|$)/g, rep: "Figure" },
    { re: /\bEq\.(?=\s*\d|\s|$)/g, rep: "Equation" },
    { re: /\bDr\.(?=\s+[A-Z])/g, rep: "Doctor" },
    { re: /\bProf\.(?=\s+[A-Z])/g, rep: "Professor" },
    { re: /\bMr\.(?=\s+[A-Z])/g, rep: "Mister" },
    { re: /\bMrs\.(?=\s+[A-Z])/g, rep: "Missus" },
    { re: /\bMs\.(?=\s+[A-Z])/g, rep: "Miz" },
    { re: /\bw\.r\.t\.(?=\s|$)/gi, rep: "with respect to" },
  ];

  function extractBracedArg(str, startIdx) {
    if (startIdx >= str.length) return { arg: "", next: startIdx };
    let i = startIdx;
    while (i < str.length && str[i] === " ") i += 1;
    if (i >= str.length) return { arg: "", next: i };
    if (str[i] === "{") {
      let depth = 0;
      const begin = i + 1;
      for (let j = i; j < str.length; j += 1) {
        if (str[j] === "{") depth += 1;
        else if (str[j] === "}") {
          depth -= 1;
          if (depth === 0) {
            return { arg: str.slice(begin, j), next: j + 1 };
          }
        }
      }
      return { arg: str.slice(begin), next: str.length };
    }
    if (str[i] === "\\") {
      const m = str.slice(i).match(/^\\[a-zA-Z]+/);
      if (m) return { arg: m[0], next: i + m[0].length };
    }
    return { arg: str[i], next: i + 1 };
  }

  function _stripOuterParensAndSpaces(s) {
    return String(s || "").replace(/\s+/g, " ").trim();
  }

  function latexToSpeech(rawLatex, warnings = []) {
    let s = String(rawLatex || "").trim();
    if (!s) return "";

    // Matrix environments: \begin{bmatrix} ... \end{bmatrix}
    s = s.replace(
      /\\begin\{([bpvV]?matrix)\}([\s\S]*?)\\end\{\1\}/g,
      (_, _env, inner) => {
        const rows = inner
          .split(/\\\\/)
          .map((r) => r.trim())
          .filter(Boolean)
          .map((r) => r.split("&").map((c) => latexToSpeech(c.trim(), warnings)));
        if (!rows.length) return "empty matrix";
        const cols = Math.max(...rows.map((r) => r.length));
        const rowText = rows.map((r, idx) => `row ${idx + 1}: ${r.join(", ")}`).join("; ");
        return ` ${rows.length} by ${cols} matrix: ${rowText} `;
      }
    );

    // \binom{n}{k}
    for (let guard = 0; guard < 12 && s.includes("\\binom"); guard += 1) {
      const idx = s.indexOf("\\binom");
      const a1 = extractBracedArg(s, idx + 6);
      const a2 = extractBracedArg(s, a1.next);
      const rep = ` ${latexToSpeech(a1.arg, warnings)} choose ${latexToSpeech(a2.arg, warnings)} `;
      s = s.slice(0, idx) + rep + s.slice(a2.next);
    }

    // \frac / \dfrac / \tfrac (including partial derivatives like \frac{\partial L}{\partial w} or \frac{dy}{dx})
    for (let guard = 0; guard < 24; guard += 1) {
      const m = s.match(/\\(?:d|t)?frac(?=\s*\{|\s+[a-zA-Z0-9\\])/);
      if (!m) break;
      const idx = m.index;
      const cmdLen = m[0].length;
      const num = extractBracedArg(s, idx + cmdLen);
      const den = extractBracedArg(s, num.next);
      const nRaw = num.arg.trim();
      const dRaw = den.arg.trim();
      let rep = "";
      if (/^\\partial\s*[a-zA-Z]$/.test(nRaw) && /^\\partial\s*[a-zA-Z]$/.test(dRaw)) {
        const nv = nRaw.replace(/^\\partial\s*/, "");
        const dv = dRaw.replace(/^\\partial\s*/, "");
        rep = ` partial derivative of ${nv} with respect to ${dv} `;
      } else if (/^d[a-zA-Z]$/.test(nRaw) && /^d[a-zA-Z]$/.test(dRaw)) {
        rep = ` derivative of ${nRaw.slice(1)} with respect to ${dRaw.slice(1)} `;
      } else {
        rep = ` ${latexToSpeech(nRaw, warnings)} over ${latexToSpeech(dRaw, warnings)} `;
      }
      s = s.slice(0, idx) + rep + s.slice(den.next);
    }

    // \sqrt[n]{x} or \sqrt{x}
    for (let guard = 0; guard < 16 && s.includes("\\sqrt"); guard += 1) {
      const idx = s.indexOf("\\sqrt");
      let cursor = idx + 5;
      while (cursor < s.length && s[cursor] === " ") cursor += 1;
      let rootDegree = "";
      if (s[cursor] === "[") {
        const endBr = s.indexOf("]", cursor + 1);
        if (endBr !== -1) {
          rootDegree = s.slice(cursor + 1, endBr).trim();
          cursor = endBr + 1;
        }
      }
      const body = extractBracedArg(s, cursor);
      const spokenBody = latexToSpeech(body.arg, warnings);
      const rep = rootDegree
        ? ` ${latexToSpeech(rootDegree, warnings)}th root of ${spokenBody} `
        : ` square root of ${spokenBody} `;
      s = s.slice(0, idx) + rep + s.slice(body.next);
    }

    // Limits \lim_{x \to 0}
    for (let guard = 0; guard < 8 && s.includes("\\lim"); guard += 1) {
      const idx = s.indexOf("\\lim");
      let cursor = idx + 4;
      while (cursor < s.length && s[cursor] === " ") cursor += 1;
      if (s[cursor] === "_") {
        const sub = extractBracedArg(s, cursor + 1);
        cursor = sub.next;
        const subSpoken = latexToSpeech(sub.arg, warnings).replace(/\bto\b/g, "approaches");
        s = s.slice(0, idx) + ` limit as ${subSpoken} of ` + s.slice(cursor);
      } else {
        s = s.slice(0, idx) + " limit " + s.slice(cursor);
      }
    }

    // Big operators: \sum, \prod, \int with optional _a^b bounds
    for (const [cmd, word] of [["\\sum", "sum"], ["\\prod", "product"], ["\\int", "integral"]]) {
      for (let guard = 0; guard < 8 && s.includes(cmd); guard += 1) {
        const idx = s.indexOf(cmd);
        let cursor = idx + cmd.length;
        let lower = "";
        let upper = "";
        for (let pass = 0; pass < 2; pass += 1) {
          while (cursor < s.length && s[cursor] === " ") cursor += 1;
          if (s[cursor] === "_" && !lower) {
            const a = extractBracedArg(s, cursor + 1);
            lower = latexToSpeech(a.arg, warnings);
            cursor = a.next;
          } else if (s[cursor] === "^" && !upper) {
            const b = extractBracedArg(s, cursor + 1);
            upper = latexToSpeech(b.arg, warnings);
            cursor = b.next;
          }
        }
        let rep = ` ${word} `;
        if (lower && upper) rep = ` ${word} from ${lower} to ${upper} of `;
        else if (lower) rep = ` ${word} over ${lower} of `;
        else if (upper) rep = ` ${word} up to ${upper} of `;
        s = s.slice(0, idx) + rep + s.slice(cursor);
      }
    }

    // Vector & accent decorations: \vec{v}, \hat{y}, \bar{x}, \mathbf{W}, \mathbb{R}, \text{...}
    for (const [cmd, prefix, suffix] of [
      ["\\vec", "vector ", ""],
      ["\\hat", "", " hat"],
      ["\\bar", "", " bar"],
      ["\\overline", "", " bar"],
      ["\\mathbf", "", ""],
      ["\\boldsymbol", "", ""],
      ["\\mathrm", "", ""],
      ["\\text", "", ""],
      ["\\operatorname", "", ""],
      ["\\mathbb", "", ""],
    ]) {
      for (let guard = 0; guard < 12 && s.includes(cmd); guard += 1) {
        const idx = s.indexOf(cmd);
        const nextChar = s[idx + cmd.length] || "";
        if (/[a-zA-Z]/.test(nextChar)) break;
        const a = extractBracedArg(s, idx + cmd.length);
        const inner = cmd === "\\text" ? a.arg : latexToSpeech(a.arg, warnings);
        s = s.slice(0, idx) + ` ${prefix}${inner}${suffix} ` + s.slice(a.next);
      }
    }

    // Standard math functions & commands
    const funcPairs = [
      [/\\arcsin\b/g, " arc sine "],
      [/\\arccos\b/g, " arc cosine "],
      [/\\arctan\b/g, " arc tangent "],
      [/\\sin\b/g, " sine "],
      [/\\cos\b/g, " cosine "],
      [/\\tan\b/g, " tangent "],
      [/\\cot\b/g, " cotangent "],
      [/\\sec\b/g, " secant "],
      [/\\csc\b/g, " cosecant "],
      [/\\sinh\b/g, " hyperbolic sine "],
      [/\\cosh\b/g, " hyperbolic cosine "],
      [/\\tanh\b/g, " hyperbolic tangent "],
      [/\\argmax\b/g, " arg max "],
      [/\\argmin\b/g, " arg min "],
      [/\\log_2\b/g, " log base 2 of "],
      [/\\log_\{?10\}?/g, " log base 10 of "],
      [/\\log\b/g, " log "],
      [/\\ln\b/g, " natural log "],
      [/\\exp\b/g, " exponential of "],
      [/\\max\b/g, " max "],
      [/\\min\b/g, " min "],
      [/\\lfloor/g, " floor of "],
      [/\\rfloor/g, " "],
      [/\\lceil/g, " ceiling of "],
      [/\\rceil/g, " "],
      [/\\left\|([\s\S]*?)\\right\|/g, (_, inner) => ` norm of ${latexToSpeech(inner, warnings)} `],
      [/\\left\(/g, "("],
      [/\\right\)/g, ")"],
      [/\\left\[/g, "["],
      [/\\right\]/g, "]"],
      [/\\left\\\{/g, " set "],
      [/\\right\\\}/g, " "],
      [/\\left\|/g, " absolute value of "],
      [/\\right\|/g, " "],
      [/\|([^|]+)\|/g, (_, inner) => ` absolute value of ${latexToSpeech(inner, warnings)} `],
      [/\\partial\b/g, " partial "],
      [/\\nabla\b/g, " gradient "],
      [/\\infty\b/g, " infinity "],
      [/\\emptyset\b/g, " empty set "],
      [/\\forall\b/g, " for all "],
      [/\\exists\b/g, " there exists "],
      [/\\notin\b/g, " not in "],
      [/\\in\b/g, " in "],
      [/\\subseteq\b/g, " subset or equal to "],
      [/\\subset\b/g, " subset of "],
      [/\\cup\b/g, " union "],
      [/\\cap\b/g, " intersection "],
      [/\\approx\b/g, " is approximately equal to "],
      [/\\equiv\b/g, " is equivalent to "],
      [/\\neq\b/g, " is not equal to "],
      [/\\ne\b/g, " is not equal to "],
      [/\\leq?\b/g, " is less than or equal to "],
      [/\\geq?\b/g, " is greater than or equal to "],
      [/\\pm\b/g, " plus or minus "],
      [/\\times\b/g, " times "],
      [/\\cdot\b/g, " dot "],
      [/\\div\b/g, " divided by "],
      [/\\leftrightarrow\b|\\iff\b/g, " if and only if "],
      [/\\Rightarrow\b|\\implies\b/g, " implies "],
      [/\\rightarrow\b|\\to\b/g, " to "],
      [/\\prime\b/g, " prime "],
      [/\\,/g, " "],
      [/\\;/g, " "],
      [/\\:/g, " "],
      [/\\!/g, " "],
    ];
    for (const [pat, rep] of funcPairs) {
      s = s.replace(pat, rep);
    }

    // Greek letters
    s = s.replace(/\\([a-zA-Z]+)/g, (full, cmd) => {
      if (Object.prototype.hasOwnProperty.call(GREEK_MAP, cmd)) {
        return ` ${GREEK_MAP[cmd]} `;
      }
      warnings.push(`Unknown LaTeX command skipped: ${full}`);
      return " ";
    });

    // Superscripts & powers: ^{...} or ^x
    for (let guard = 0; guard < 16 && s.includes("^"); guard += 1) {
      const idx = s.indexOf("^");
      const a = extractBracedArg(s, idx + 1);
      const expRaw = _stripOuterParensAndSpaces(a.arg);
      let rep = "";
      if (expRaw === "2") rep = " squared ";
      else if (expRaw === "3") rep = " cubed ";
      else if (expRaw === "-1") rep = " inverse ";
      else if (expRaw === "T") rep = " transpose ";
      else rep = ` to the power ${latexToSpeech(expRaw, warnings)} `;
      s = s.slice(0, idx) + rep + s.slice(a.next);
    }

    // Subscripts: _{ij} or _i
    for (let guard = 0; guard < 16 && s.includes("_"); guard += 1) {
      const idx = s.indexOf("_");
      const a = extractBracedArg(s, idx + 1);
      const subSpoken = _stripOuterParensAndSpaces(a.arg).replace(/,/g, " ");
      const spaced = /^[a-zA-Z]{2,3}$/.test(subSpoken) ? subSpoken.split("").join(" ") : subSpoken;
      s = s.slice(0, idx) + ` sub ${spaced} ` + s.slice(a.next);
    }

    // Factorials & operators
    s = s
      .replace(/([a-zA-Z0-9)])\s*!/g, "$1 factorial ")
      .replace(/=/g, " equals ")
      .replace(/<=/g, " is less than or equal to ")
      .replace(/>=/g, " is greater than or equal to ")
      .replace(/</g, " is less than ")
      .replace(/>/g, " is greater than ")
      .replace(/\+/g, " plus ")
      .replace(/[{}]/g, " ")
      .replace(/\\/g, " ");

    return s.replace(/\s+/g, " ").trim();
  }

  function convertIndianNumber(numStr) {
    const clean = numStr.replace(/,/g, "");
    const n = Number(clean);
    if (!Number.isFinite(n)) return clean;
    if (n === 0) return "0";
    if (!Number.isInteger(n) || n < 1000) return clean;
    if (n >= 10000000) {
      const cr = Math.floor(n / 10000000);
      const rem = n % 10000000;
      const lakhPart = rem ? ` ${convertIndianNumber(String(rem))}` : "";
      return `${cr} crore${lakhPart}`;
    }
    if (n >= 100000) {
      const lk = Math.floor(n / 100000);
      const rem = n % 100000;
      const restPart = rem ? ` ${convertIndianNumber(String(rem))}` : "";
      return `${lk} lakh${restPart}`;
    }
    if (n >= 1000) {
      const th = Math.floor(n / 1000);
      const rem = n % 1000;
      return rem ? `${th} thousand ${rem}` : `${th} thousand`;
    }
    return clean;
  }

  function formatDateDigits(d1, d2, yr, dateFormat) {
    const a = Number(d1);
    const b = Number(d2);
    let day = a;
    let month = b;
    if (dateFormat === "MDY" || b > 12) {
      month = a;
      day = b;
    }
    if (month < 1 || month > 12 || day < 1 || day > 31) return null;
    return `${day} ${MONTHS_EN[month]} ${yr}`;
  }

  function applyPronunciationDict(text, customDict) {
    let out = text;
    const list = Array.isArray(customDict) ? customDict : DEFAULT_PRONUNCIATION_DICT;
    for (const item of list) {
      const term = String(item?.term || "").trim();
      const spoken = String(item?.spoken || "").trim();
      if (!term || !spoken) continue;
      const esc = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const flags = item.caseSensitive ? "g" : "gi";
      const re = new RegExp(`(?<![a-zA-Z0-9])${esc}(?![a-zA-Z0-9])`, flags);
      out = out.replace(re, spoken);
    }
    return out;
  }

  function stripEmojisAndDecor(str) {
    return String(str || "")
      .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, " ")
      .replace(/[★☆✓✔✕✖✗•●◦▪▫◆◇▶►▸◄◀]+/g, " ");
  }

  function normalizeTextForSpeech(rawText, options = {}, warnings = []) {
    const opts = {
      speakMath: true,
      skipEmojis: true,
      expandAbbreviations: true,
      expandAcronyms: true,
      dateFormat: "DMY",
      readLinks: "text",
      readAlt: true,
      customDictionary: DEFAULT_PRONUNCIATION_DICT,
      acronymDictionary: DEFAULT_ACRONYMS,
      ...options,
    };

    let s = String(rawText || "");
    if (!s.trim()) return "";

    // Strip raw HTML tags cleanly
    s = s.replace(/<[^>]+>/g, " ");

    // Replace Markdown links / images if inline inside plain text or tokens
    s = s.replace(/!\[([^\]]*)\]\([^)]+\)/g, (_, alt) => {
      const a = String(alt || "").trim();
      return opts.readAlt && a ? ` Image: ${a}. ` : " ";
    });
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+|[^)]+)\)/g, (_, label) => {
      return opts.readLinks === "skip" ? " " : ` ${label} `;
    });

    // Standalone URLs and email addresses
    if (opts.readLinks === "skip") {
      s = s.replace(/https?:\/\/[^\s]+/gi, " link omitted ");
    } else {
      s = s.replace(/https?:\/\/([^\s/]+)[^\s]*/gi, (_, host) => ` link to ${host.replace(/^www\./i, "")} `);
    }
    s = s.replace(/\b([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b/g, "$1 at $2");

    // Inline / display math: $$..$$, \[..\], \(..\), Pandoc $..$
    const replaceMath = (_, expr) => (opts.speakMath === false ? " " : ` ${latexToSpeech(expr, warnings)}, `);
    s = s.replace(/\$\$([\s\S]+?)\$\$/g, replaceMath);
    s = s.replace(/\\\[([\s\S]+?)\\\]/g, replaceMath);
    s = s.replace(/\\\(([\s\S]+?)\\\)/g, replaceMath);
    // Pandoc dollar rule: opening $ not followed by space, closing $ not preceded by space and not followed by digit
    s = s.replace(/(^|[^\\])\$(\S(?:[^$\n]*?\S)?)\$(?!\d)/g, (_, pre, expr) => `${pre}${opts.speakMath === false ? " " : ` ${latexToSpeech(expr, warnings)} `}`);

    // Inline code backticks
    s = s.replace(/`([^`]+)`/g, "$1");

    // Unquoted x^2 or x^n outside $...$
    if (opts.speakMath !== false) {
      s = s.replace(/\b([a-zA-Z0-9]+)\^2\b/g, "$1 squared");
      s = s.replace(/\b([a-zA-Z0-9]+)\^3\b/g, "$1 cubed");
      s = s.replace(/\b([a-zA-Z0-9]+)\^([a-zA-Z0-9+-]+)\b/g, "$1 to the power $2");
    } else {
      s = s.replace(/[\^]/g, " ");
    }

    if (opts.skipEmojis !== false) {
      s = stripEmojisAndDecor(s);
    }

    // Custom pronunciation dictionary
    s = applyPronunciationDict(s, opts.customDictionary);

    // Dates before fractions: YYYY-MM-DD and DD/MM/YYYY (or MM/DD/YYYY)
    s = s.replace(/\b(\d{4})-(\d{1,2})-(\d{1,2})\b/g, (full, y, m, d) => {
      const f = formatDateDigits(d, m, y, "DMY");
      return f || full;
    });
    s = s.replace(/\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b/g, (full, p1, p2, y) => {
      const f = formatDateDigits(p1, p2, y, opts.dateFormat);
      return f || full;
    });

    // Times: 10:30 pm, 9:05am
    s = s.replace(/\b(\d{1,2}):(\d{2})\s*([ap])\.?m\.?\b/gi, (_, h, m, ap) => {
      const minPart = m === "00" ? "" : ` ${m}`;
      return `${Number(h)}${minPart} ${ap.toUpperCase()} M`;
    });

    // Currency: Indian rupee / Rs., USD $, EUR €, GBP £
    s = s.replace(/₹\s*(\d[\d,]*\.?\d*)/g, (_, amt) => {
      const spokenAmt = amt.includes(",") ? convertIndianNumber(amt) : amt;
      return `${spokenAmt} rupees`;
    });
    s = s.replace(/\bRs\.?\s*(\d[\d,]*\.?\d*)/gi, (_, amt) => {
      const spokenAmt = amt.includes(",") ? convertIndianNumber(amt) : amt;
      return `${spokenAmt} rupees`;
    });
    s = s.replace(/\$\s*(\d[\d,]*\.?\d*)/g, (_, amt) => `${amt.replace(/,/g, "")} dollars`);
    s = s.replace(/€\s*(\d[\d,]*\.?\d*)/g, (_, amt) => `${amt.replace(/,/g, "")} euros`);
    s = s.replace(/£\s*(\d[\d,]*\.?\d*)/g, (_, amt) => `${amt.replace(/,/g, "")} pounds`);

    // Temperatures & common physical units
    s = s
      .replace(/(-?\d+(?:\.\d+)?)\s*(?:°|deg(?:rees?)?)\s*C\b/gi, "$1 degrees Celsius")
      .replace(/(-?\d+(?:\.\d+)?)\s*(?:°|deg(?:rees?)?)\s*F\b/gi, "$1 degrees Fahrenheit")
      .replace(/(-?\d+(?:\.\d+)?)\s*km\s*\/\s*h(?:r)?\b/gi, "$1 kilometers per hour")
      .replace(/(-?\d+(?:\.\d+)?)\s*m\s*\/\s*s\s*(?:\^?2|squared)\b/gi, "$1 meters per second squared")
      .replace(/\bm\/s squared\b/gi, "meters per second squared")
      .replace(/(-?\d+(?:\.\d+)?)\s*m\s*\/\s*s\b/gi, "$1 meters per second")
      .replace(/(\d+(?:\.\d+)?)\s*kg\b/gi, "$1 kilograms")
      .replace(/(\d+(?:\.\d+)?)\s*mg\b/gi, "$1 milligrams")
      .replace(/(\d+(?:\.\d+)?)\s*cm\b/gi, "$1 centimeters")
      .replace(/(\d+(?:\.\d+)?)\s*mm\b/gi, "$1 millimeters")
      .replace(/(\d+(?:\.\d+)?)\s*kHz\b/gi, "$1 kilohertz")
      .replace(/(\d+(?:\.\d+)?)\s*MHz\b/gi, "$1 megahertz")
      .replace(/(\d+(?:\.\d+)?)\s*Hz\b/gi, "$1 hertz")
      .replace(/(\d+(?:\.\d+)?)\s*%/g, "$1 percent");

    // Simple chemical formulas
    s = s
      .replace(/\bH2O\b/g, "H 2 O")
      .replace(/\bCO2\b/g, "C O 2")
      .replace(/\bO2\b/g, "O 2")
      .replace(/\bN2\b/g, "N 2")
      .replace(/\bCH4\b/g, "C H 4")
      .replace(/\bH2SO4\b/g, "H 2 S O 4")
      .replace(/\bNaCl\b/g, "sodium chloride");

    // Fractions vs ranges
    s = s.replace(/\b1\/2\b/g, "one half")
      .replace(/\b1\/3\b/g, "one third")
      .replace(/\b2\/3\b/g, "two thirds")
      .replace(/\b1\/4\b/g, "one quarter")
      .replace(/\b3\/4\b/g, "three quarters")
      .replace(/\b(\d+)\/(\d+)\b/g, "$1 over $2");

    // Indian number grouping e.g. 1,00,000 or 2,50,000 and standard thousands 12,500
    s = s.replace(/\b\d{1,2}(?:,\d{2})+,\d{3}\b/g, (m) => convertIndianNumber(m));
    s = s.replace(/\b\d{1,3}(?:,\d{3})+\b/g, (m) => m.replace(/,/g, ""));

    // Numeric ranges 5-10 or 5–10 (without touching negative numbers or decimals)
    s = s.replace(/\b(\d+(?:\.\d+)?)\s*[–—-]\s*(\d+(?:\.\d+)?)\b/g, "$1 to $2");

    // Abbreviations & Latin shorthand
    if (opts.expandAbbreviations !== false) {
      for (const { re, rep } of ABBREV_LIST) {
        s = s.replace(re, rep);
      }
    }

    // Repeated punctuation & stray Markdown punctuation (# * ` | $ \ _ ^)
    s = s
      .replace(/([!?.])\1+/g, "$1")
      .replace(/[!?.]{2,}/g, "!")
      .replace(/\s*[—–]\s*/g, ", ")
      .replace(/[#*`|$\\^]/g, " ")
      .replace(/_/g, " ");

    // Normalize shouting runs (3+ consecutive ALL-CAPS words unless explicitly in acronym dictionary)
    const acroDict = opts.acronymDictionary || DEFAULT_ACRONYMS;
    s = s.replace(/(?:\b[A-Z]{2,}\b(?:\s+|$)){3,}/g, (runStr) => {
      return runStr.replace(/\b[A-Z]{2,}\b/g, (w) =>
        Object.prototype.hasOwnProperty.call(acroDict, w) ? w : w.toLowerCase()
      );
    });

    // Normalize remaining ALL-CAPS shouting (>5 letters or common English words) vs short acronyms
    s = s.replace(/\b[A-Z]{2,}\b/g, (word) => {
      if (Object.prototype.hasOwnProperty.call(acroDict, word)) {
        return acroDict[word];
      }
      if (COMMON_CAPS_WORDS.has(word) || word.length > 5) {
        return word.toLowerCase();
      }
      if (word.length <= 5 && opts.expandAcronyms !== false) {
        return word.split("").join(" ");
      }
      return word;
    });

    return s.replace(/\s+/g, " ").trim();
  }

  function detectScriptLang(text, fallbackEnglishLang = "en-IN") {
    const counts = {
      hi: (text.match(/[\u0900-\u097F]/g) || []).length,
      te: (text.match(/[\u0C00-\u0C7F]/g) || []).length,
      ta: (text.match(/[\u0B80-\u0BFF]/g) || []).length,
      bn: (text.match(/[\u0980-\u09FF]/g) || []).length,
      ar: (text.match(/[\u0600-\u06FF]/g) || []).length,
      en: (text.match(/[A-Za-z]/g) || []).length,
    };
    const pairs = [
      ["hi-IN", counts.hi],
      ["te-IN", counts.te],
      ["ta-IN", counts.ta],
      ["bn-IN", counts.bn],
      ["ar-SA", counts.ar],
      [fallbackEnglishLang || "en-IN", counts.en],
    ];
    pairs.sort((a, b) => b[1] - a[1]);
    return pairs[0][1] > 0 ? pairs[0][0] : (fallbackEnglishLang || "en-IN");
  }

  function splitByScriptRuns(sentence, fallbackEnglishLang = "en-IN") {
    const str = String(sentence || "").trim();
    if (!str) return [];
    const tokens = str.match(/\S+\s*/g) || [str];
    const runs = [];
    let curLang = null;
    let buf = "";
    for (const tok of tokens) {
      const hasDev = /[\u0900-\u097F]/.test(tok);
      const hasTel = /[\u0C00-\u0C7F]/.test(tok);
      const hasTam = /[\u0B80-\u0BFF]/.test(tok);
      const hasBen = /[\u0980-\u09FF]/.test(tok);
      const hasAr = /[\u0600-\u06FF]/.test(tok);
      const hasLat = /[A-Za-z]/.test(tok);
      let tokLang = curLang || (fallbackEnglishLang || "en-IN");
      if (hasDev) tokLang = "hi-IN";
      else if (hasTel) tokLang = "te-IN";
      else if (hasTam) tokLang = "ta-IN";
      else if (hasBen) tokLang = "bn-IN";
      else if (hasAr) tokLang = "ar-SA";
      else if (hasLat) tokLang = fallbackEnglishLang || "en-IN";

      if (curLang && tokLang !== curLang && buf.trim()) {
        runs.push({ text: buf.trim(), lang: curLang });
        buf = tok;
        curLang = tokLang;
      } else {
        buf += tok;
        curLang = tokLang;
      }
    }
    if (buf.trim()) runs.push({ text: buf.trim(), lang: curLang || fallbackEnglishLang || "en-IN" });
    return runs;
  }

  function splitSentencesProtected(text) {
    const raw = String(text || "").trim();
    if (!raw) return [];
    const placeholders = [];
    const mask = (m) => {
      const key = `@@PROT${placeholders.length}@@`;
      placeholders.push(m);
      return key;
    };

    let tmp = raw;
    tmp = tmp.replace(/\$\$[\s\S]+?\$\$/g, mask);
    tmp = tmp.replace(/\$\S(?:[^$\n]*?\S)?\$(?!\d)/g, mask);
    tmp = tmp.replace(/https?:\/\/[^\s]+/gi, mask);
    tmp = tmp.replace(/\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b/g, mask);
    tmp = tmp.replace(/\b(?:e\.g|i\.e|etc|vs|Fig|Eq|Dr|Prof|Mr|Mrs|Ms|Rs|w\.r\.t)\./gi, mask);
    tmp = tmp.replace(/\b\d+\.\d+\b/g, mask);
    // Protect internal ellipses when NOT followed by whitespace + uppercase new sentence
    tmp = tmp.replace(/\.{3,}(?!\s+[A-Z"“])/g, mask);

    const pieces = [];
    const re = /((?:[^!?।\u0965.\n]|\.(?!\s|$|"|'|\)|]|@@))+(?:(?:\.{3,}|[!?।\u0965]+|\.)(?=\s|$|"|'|\)|]|@@)|(?=\n|$)))/g;
    let m;
    while ((m = re.exec(tmp)) !== null) {
      let sent = m[1].trim();
      if (!sent) continue;
      sent = sent.replace(/@@PROT(\d+)@@/g, (_, idx) => placeholders[Number(idx)] || "");
      pieces.push(sent);
    }
    if (!pieces.length) {
      return [raw];
    }
    return pieces;
  }

  function chunkSpokenText(text, maxChars = MAX_CHUNK_CHARS) {
    const s = String(text || "").replace(/\s+/g, " ").trim();
    if (!s) return [];
    if (s.length <= maxChars) return [s];

    const out = [];
    let rest = s;
    while (rest.length > maxChars) {
      const windowStr = rest.slice(0, maxChars + 1);
      let cut = -1;
      for (const sep of ["; ", ": ", ", ", " - ", " — "]) {
        const idx = windowStr.lastIndexOf(sep);
        if (idx >= Math.floor(maxChars * 0.35)) {
          cut = Math.max(cut, idx + sep.length);
        }
      }
      if (cut === -1) {
        const sp = windowStr.lastIndexOf(" ");
        cut = sp > 12 ? sp : maxChars;
        // Avoid cutting right inside numbers or decimal sequences
        if (sp <= 12 && /\d$/.test(rest.slice(0, cut)) && /^[\d.]/.test(rest.slice(cut))) {
          const nextSp = rest.indexOf(" ", cut);
          if (nextSp > 0 && nextSp <= maxChars + 24) cut = nextSp;
        }
      }
      const head = rest.slice(0, cut).trim();
      if (head) out.push(head);
      rest = rest.slice(cut).trim();
    }
    if (rest) out.push(rest);
    return out.filter(Boolean);
  }

  function parseTableTokenToBlocks(tok, options) {
    if (options.tableMode === "skip") return [];
    const headers = (tok.header || []).map((h) => String(h.text || "").trim());
    const rows = (tok.rows || []).map((r) => r.map((c) => String(c.text || "").trim()));
    const blocks = [];
    if (headers.some(Boolean)) {
      blocks.push({
        display: `Table columns: ${headers.join(", ")}.`,
        raw: `Table columns: ${headers.join(", ")}.`,
        kind: "table",
        pauseAfter_ms: 450,
      });
    }
    rows.forEach((row, rIdx) => {
      const pairs = row.map((cell, cIdx) => (headers[cIdx] ? `${headers[cIdx]} is ${cell}` : cell)).filter(Boolean);
      if (pairs.length) {
        blocks.push({
          display: `Row ${rIdx + 1}: ${pairs.join(", ")}.`,
          raw: `Row ${rIdx + 1}: ${pairs.join(", ")}.`,
          kind: "table",
          pauseAfter_ms: 350,
        });
      }
    });
    return blocks;
  }

  function extractInlinePlainDisplay(txt) {
    return String(txt || "")
      .replace(/!\[([^\]]*)\]\([^)]+\)/g, (_, alt) => (alt ? `[Image: ${alt}]` : ""))
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/<[^>]+>/g, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function parseMarkdownToBlocks(inputText, options = {}, markedLib = null) {
    const src = String(inputText || "").replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
    if (!src.trim()) return [];
    const opts = {
      headings: true,
      codeMode: "announce",
      tableMode: "rows",
      readAlt: true,
      listOrderPrefix: false,
      ...options,
    };

    const mk = markedLib || (typeof globalThis !== "undefined" ? globalThis.marked : null);
    const blocks = [];
    let paraCounter = 0;

    function walkTokens(tokens, prefixLabel = "") {
      for (const tok of tokens || []) {
        if (!tok || tok.type === "space" || tok.type === "html") continue;

        if (tok.type === "heading") {
          if (opts.headings === false) continue;
          const rawTxt = String(tok.text || "").trim();
          if (rawTxt) {
            blocks.push({
              display: extractInlinePlainDisplay(rawTxt),
              raw: rawTxt,
              kind: "heading",
              pauseBefore_ms: 350,
              pauseAfter_ms: 650,
              paraIndex: paraCounter++,
            });
          }
          continue;
        }

        if (tok.type === "code") {
          const lang = String(tok.lang || "").trim();
          const codeTxt = String(tok.text || "").trim();
          if (opts.codeMode === "skip") continue;
          if (opts.codeMode === "read" && codeTxt) {
            blocks.push({
              display: codeTxt,
              raw: `${lang ? `${lang} code: ` : "Code: "}${codeTxt}`,
              kind: "code",
              pauseAfter_ms: 550,
              paraIndex: paraCounter++,
            });
          } else {
            blocks.push({
              display: lang ? `[Code block: ${lang}]` : "[Code block]",
              raw: lang ? `Code block in ${lang}.` : "Code block.",
              kind: "code",
              pauseAfter_ms: 500,
              paraIndex: paraCounter++,
            });
          }
          continue;
        }

        if (tok.type === "table") {
          const tBlocks = parseTableTokenToBlocks(tok, opts);
          for (const tb of tBlocks) {
            blocks.push({ ...tb, paraIndex: paraCounter });
          }
          if (tBlocks.length) paraCounter += 1;
          continue;
        }

        if (tok.type === "blockquote") {
          const rawQ = String(tok.text || "").trim();
          let label = "Quote:";
          let body = rawQ;
          const m = rawQ.match(/^\[!(NOTE|TIP|WARNING|CAUTION|IMPORTANT)\]\s*/i) || rawQ.match(/^\[(NOTE|TIP|TRICK|WARNING|TRAP|FORMULA)\]\s*/i);
          if (m) {
            const tag = m[1].toUpperCase();
            if (tag === "TIP" || tag === "TRICK") label = "Tip:";
            else if (tag === "WARNING" || tag === "CAUTION" || tag === "TRAP") label = "Warning:";
            else if (tag === "FORMULA") label = "Formula:";
            else label = "Note:";
            body = rawQ.slice(m[0].length).trim();
          }
          if (body) {
            blocks.push({
              display: `${label} ${extractInlinePlainDisplay(body)}`,
              raw: `${label} ${body}`,
              kind: "blockquote",
              pauseAfter_ms: 480,
              paraIndex: paraCounter++,
            });
          }
          continue;
        }

        if (tok.type === "list") {
          const ord = ["First", "Second", "Third", "Fourth", "Fifth"];
          (tok.items || []).forEach((it, idx) => {
            const lead = opts.listOrderPrefix ? `${ord[idx] || `Item ${idx + 1}`}, ` : "";
            const nested = Array.isArray(it.tokens) ? it.tokens : [];
            const textParts = [];
            const subLists = [];
            for (const sub of nested) {
              if (sub.type === "list") subLists.push(sub);
              else if (sub.text) textParts.push(sub.text);
            }
            const joined = (textParts.join(" ") || String(it.text || "")).trim();
            if (joined) {
              blocks.push({
                display: `${lead}${extractInlinePlainDisplay(joined)}`,
                raw: `${lead}${joined}`,
                kind: "list_item",
                pauseAfter_ms: 360,
                paraIndex: paraCounter++,
              });
            }
            if (subLists.length) walkTokens(subLists, "");
          });
          continue;
        }

        if (tok.type === "paragraph" || tok.type === "text") {
          const rawTxt = String(tok.text || "").trim();
          if (rawTxt) {
            const fullRaw = prefixLabel ? `${prefixLabel} ${rawTxt}` : rawTxt;
            blocks.push({
              display: extractInlinePlainDisplay(fullRaw),
              raw: fullRaw,
              kind: "paragraph",
              pauseAfter_ms: 420,
              paraIndex: paraCounter++,
            });
          }
        }
      }
    }

    if (mk && typeof mk.lexer === "function") {
      const tokens = mk.lexer(src, { gfm: true, breaks: true });
      walkTokens(tokens);
    } else {
      for (const chunk of src.split(/\n{2,}/)) {
        const t = chunk.trim();
        if (!t) continue;
        blocks.push({
          display: extractInlinePlainDisplay(t),
          raw: t,
          kind: /^#{1,6}\s+/.test(t) ? "heading" : "paragraph",
          pauseBefore_ms: /^#{1,6}\s+/.test(t) ? 350 : 0,
          pauseAfter_ms: /^#{1,6}\s+/.test(t) ? 650 : 420,
          paraIndex: paraCounter++,
        });
      }
    }
    return blocks;
  }

  function buildSpeechSegments(inputText, options = {}, markedLib = null) {
    const warnings = [];
    const opts = {
      langMode: "auto",
      defaultEnglishLang: "en-IN",
      pauseScale: 1.0,
      ...options,
    };
    const blocks = parseMarkdownToBlocks(inputText, opts, markedLib);
    const segments = [];
    let segIdx = 0;

    for (const blk of blocks) {
      // Split block around explicit [pause Xs] or [pause Xms] markers
      const pauseRe = /\[pause\s+(\d+(?:\.\d+)?)\s*(s|sec|ms)?\]/gi;
      const parts = [];
      let last = 0;
      let pm;
      while ((pm = pauseRe.exec(blk.raw)) !== null) {
        const before = blk.raw.slice(last, pm.index);
        const unit = (pm[2] || "s").toLowerCase();
        let ms = Number(pm[1]) * (unit === "ms" ? 1 : 1000);
        ms = Math.max(200, Math.min(10000, Math.round(ms)));
        parts.push({ raw: before, explicitPauseMs: ms });
        last = pm.index + pm[0].length;
      }
      parts.push({ raw: blk.raw.slice(last), explicitPauseMs: null });

      for (let pIdx = 0; pIdx < parts.length; pIdx += 1) {
        const part = parts[pIdx];
        const rawPart = String(part.raw || "").trim();
        if (!rawPart) {
          if (part.explicitPauseMs && segments.length > 0) {
            segments[segments.length - 1].pauseAfter_ms = part.explicitPauseMs;
          }
          continue;
        }
        const sentences = splitSentencesProtected(rawPart);
        for (let sIdx = 0; sIdx < sentences.length; sIdx += 1) {
          const dispSentence = extractInlinePlainDisplay(sentences[sIdx]);
          const spokenNorm = normalizeTextForSpeech(sentences[sIdx], opts, warnings);
          if (!spokenNorm) continue;

          const langRuns =
            opts.langMode && opts.langMode !== "auto"
              ? [{ text: spokenNorm, lang: opts.langMode }]
              : splitByScriptRuns(spokenNorm, opts.defaultEnglishLang);

          langRuns.forEach((run, rIdx) => {
            const chunks = chunkSpokenText(run.text, MAX_CHUNK_CHARS);
            chunks.forEach((chk, cIdx) => {
              const isLastOfPart =
                sIdx === sentences.length - 1 && rIdx === langRuns.length - 1 && cIdx === chunks.length - 1;
              const isLastOfBlock = pIdx === parts.length - 1 && isLastOfPart;
              let pauseMs = 180;
              if (isLastOfPart && part.explicitPauseMs) {
                pauseMs = part.explicitPauseMs;
              } else if (isLastOfBlock) {
                pauseMs = Math.round((blk.pauseAfter_ms || 400) * Number(opts.pauseScale || 1.0));
              }
              segments.push({
                id: `seg-${segIdx++}`,
                display: langRuns.length === 1 && chunks.length === 1 ? dispSentence : chk,
                spoken: chk,
                lang: run.lang || detectScriptLang(chk, opts.defaultEnglishLang),
                kind: blk.kind,
                paraIndex: blk.paraIndex,
                pauseBefore_ms: segIdx === 1 && blk.pauseBefore_ms ? blk.pauseBefore_ms : 0,
                pauseAfter_ms: pauseMs,
              });
            });
          });
        }
      }
    }

    const spokenFull = segments.map((s) => s.spoken).join(" ").trim();
    const detectedLangs = Array.from(new Set(segments.map((s) => s.lang).filter(Boolean)));
    const maxChunkLen = segments.reduce((m, s) => Math.max(m, s.spoken.length), 0);
    const totalWords = spokenFull ? spokenFull.split(/\s+/).filter(Boolean).length : 0;

    return {
      segments,
      spokenText: spokenFull,
      detectedLangs,
      maxChunkLen,
      totalWords,
      estimatedMinutes: Math.max(0, Math.round((totalWords / 155) * 10) / 10),
      warnings,
    };
  }

  return {
    MAX_CHUNK_CHARS,
    DEFAULT_PRONUNCIATION_DICT,
    DEFAULT_ACRONYMS,
    latexToSpeech,
    convertIndianNumber,
    normalizeTextForSpeech,
    detectScriptLang,
    splitByScriptRuns,
    splitSentencesProtected,
    chunkSpokenText,
    parseMarkdownToBlocks,
    buildSpeechSegments,
  };
});
