/* Safe Rich STEM Renderer Component (<ef-rich>) — Local Vendor Only, Zero Eval, Strict XSS Guard */

const EfRich = (() => {
  const SAFE_CODE_LANGS = new Set([
    "python", "py", "javascript", "js", "typescript", "ts", "java",
    "c", "cpp", "c++", "sql", "bash", "sh", "shell", "json", "yaml", "yml",
    "r", "matlab", "latex", "tex", "text", "plaintext"
  ]);
  const COLORBLIND_PALETTE = [
    "#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#332288"
  ];
  const DATA_IMG_RE = /^data:image\/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$/i;
  const MAX_DATA_IMG_BYTES = 300 * 1024;
  const MAX_CHART_POINTS = 2000;
  const MAX_MERMAID_CHARS = 5000;
  const RENDER_CACHE = new Map();
  const MAX_CACHE_SIZE = 200;

  const WIDGET_STORE = new Map();
  let hljsPromise = null;
  let mermaidPromise = null;
  let chartSeq = 0;

  function hashText(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return (h >>> 0).toString(36);
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function isDarkTheme() {
    try {
      return document.documentElement?.getAttribute("data-bs-theme") === "dark";
    } catch (_) {
      return false;
    }
  }

  function ensureHljsLoaded() {
    if (window.hljs) return Promise.resolve(window.hljs);
    if (hljsPromise) return hljsPromise;
    hljsPromise = new Promise((resolve) => {
      if (typeof document === "undefined" || !document.head) {
        resolve(null);
        return;
      }
      const existingCss = document.getElementById("ef-hljs-theme-css");
      if (!existingCss) {
        const lightLink = document.createElement("link");
        lightLink.id = "ef-hljs-theme-css";
        lightLink.rel = "stylesheet";
        lightLink.href = isDarkTheme()
          ? "/static/vendor/hljs-github-dark.min.css"
          : "/static/vendor/hljs-github.min.css";
        document.head.appendChild(lightLink);
      }
      const sc = document.createElement("script");
      sc.src = "/static/vendor/highlight.min.js";
      sc.async = true;
      sc.onload = () => resolve(window.hljs || null);
      sc.onerror = () => resolve(null);
      document.head.appendChild(sc);
    });
    return hljsPromise;
  }

  function ensureMermaidLoaded() {
    if (window.mermaid) return Promise.resolve(window.mermaid);
    if (mermaidPromise) return mermaidPromise;
    mermaidPromise = new Promise((resolve) => {
      if (typeof document === "undefined" || !document.head) {
        resolve(null);
        return;
      }
      const sc = document.createElement("script");
      sc.src = "/static/vendor/mermaid.min.js";
      sc.async = true;
      sc.onload = () => {
        try {
          if (window.mermaid && typeof window.mermaid.initialize === "function") {
            window.mermaid.initialize({
              startOnLoad: false,
              securityLevel: "strict",
              theme: isDarkTheme() ? "dark" : "default",
              flowchart: { htmlLabels: false },
            });
          }
        } catch (_) {}
        resolve(window.mermaid || null);
      };
      sc.onerror = () => resolve(null);
      document.head.appendChild(sc);
    });
    return mermaidPromise;
  }

  function encodePayload(obj) {
    try {
      const json = JSON.stringify(obj);
      const bytes = new TextEncoder().encode(json);
      let bin = "";
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      return btoa(bin);
    } catch (_) {
      return "";
    }
  }

  function decodePayload(b64) {
    try {
      const bin = atob(b64 || "");
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return JSON.parse(new TextDecoder().decode(bytes));
    } catch (_) {
      return null;
    }
  }

  // Pandoc-style math extraction that skips fenced code & inline code spans first
  function tokenizeProtectedBlocks(src, mathTokens) {
    const codeProtected = [];
    let text = String(src ?? "");

    // Protect fenced blocks ```...``` so $ inside bash/python code is untouched
    text = text.replace(/```[^\n]*\n[\s\S]*?```/g, (m) => {
      const id = `\x00EFCODE${codeProtected.length}\x00`;
      codeProtected.push(m);
      return id;
    });
    // Protect inline code `...`
    text = text.replace(/`[^`\n]+`/g, (m) => {
      const id = `\x00EFCODE${codeProtected.length}\x00`;
      codeProtected.push(m);
      return id;
    });

    function pushMath(tex, display) {
      const id = `@@EFMATH${mathTokens.length}@@`;
      mathTokens.push({ tex: tex.trim(), display: Boolean(display), raw: tex });
      return id;
    }

    // Extract display math \[...\] and $$...$$
    text = text.replace(/\\\[([\s\S]+?)\\\]/g, (_, inner) => pushMath(inner, true));
    text = text.replace(/\$\$([\s\S]+?)\$\$/g, (_, inner) => pushMath(inner, true));
    // Extract \(...\)
    text = text.replace(/\\\(([\s\S]+?)\\\)/g, (_, inner) => pushMath(inner, false));

    // Pandoc $...$ inline math scanner:
    // opening $ not followed by whitespace; closing $ not preceded by whitespace and not followed by a digit
    let out = "";
    let i = 0;
    while (i < text.length) {
      if (text[i] === "\\" && text[i + 1] === "$") {
        out += "$";
        i += 2;
        continue;
      }
      if (text[i] === "$") {
        const nextCh = text[i + 1] || "";
        if (!nextCh || /\s/.test(nextCh)) {
          out += "$";
          i += 1;
          continue;
        }
        let j = i + 1;
        let found = -1;
        while (j < text.length) {
          if (text[j] === "\\" && j + 1 < text.length) {
            j += 2;
            continue;
          }
          if (text[j] === "\n" && text[j + 1] === "\n") break;
          if (text[j] === "$") {
            const prevCh = text[j - 1] || "";
            const afterCh = text[j + 1] || "";
            if (prevCh && !/\s/.test(prevCh) && !(afterCh && /\d/.test(afterCh))) {
              found = j;
              break;
            }
          }
          j += 1;
        }
        if (found > i + 1) {
          const inner = text.slice(i + 1, found);
          out += pushMath(inner, false);
          i = found + 1;
          continue;
        }
      }
      out += text[i];
      i += 1;
    }

    // Restore code spans/blocks
    out = out.replace(/\x00EFCODE(\d+)\x00/g, (_, idx) => codeProtected[Number(idx)] || "");
    return out;
  }

  function renderMathHtml(tex, display) {
    if (window.katex && typeof window.katex.renderToString === "function") {
      try {
        return window.katex.renderToString(tex, {
          displayMode: Boolean(display),
          throwOnError: true,
          strict: false,
          trust: false,
          maxSize: 50,
          maxExpand: 300,
        });
      } catch (_) {
        const safeSrc = escapeHtml((display ? "$$" : "$") + tex + (display ? "$$" : "$"));
        return `<code class="ef-math-fallback text-danger-emphasis">${safeSrc}</code>`;
      }
    }
    return `<code class="ef-math-fallback">${escapeHtml(tex)}</code>`;
  }

  function isSafeFigureUri(src) {
    const raw = String(src || "").trim();
    if (!raw) return false;
    if (raw.startsWith("fig:")) return true;
    if (raw.startsWith("asset:")) return true;
    if (DATA_IMG_RE.test(raw)) {
      const approxBytes = Math.floor((raw.length - raw.indexOf(",") - 1) * 0.75);
      return approxBytes <= MAX_DATA_IMG_BYTES;
    }
    return false;
  }

  function sanitizeChartSpec(spec) {
    if (!spec || typeof spec !== "object" || Array.isArray(spec)) return null;
    const allowedTypes = new Set(["line", "bar", "scatter", "pie"]);
    const ctype = String(spec.type || "line").toLowerCase();
    if (!allowedTypes.has(ctype)) return null;

    const nestedData = spec.data && typeof spec.data === "object" && !Array.isArray(spec.data) ? spec.data : null;
    const rawDatasets = Array.isArray(spec.datasets)
      ? spec.datasets
      : (Array.isArray(nestedData?.datasets) ? nestedData.datasets : []);
    if (!rawDatasets.length || rawDatasets.length > 16) return null;

    let totalPts = 0;
    const cleanDatasets = [];
    for (let idx = 0; idx < rawDatasets.length; idx++) {
      const ds = rawDatasets[idx];
      if (!ds || typeof ds !== "object") return null;
      const rawData = Array.isArray(ds.data) ? ds.data : [];
      totalPts += rawData.length;
      if (totalPts > MAX_CHART_POINTS) return null;
      const cleanData = [];
      for (const pt of rawData) {
        if (typeof pt === "number" && Number.isFinite(pt)) {
          cleanData.push(pt);
        } else if (pt && typeof pt === "object" && !Array.isArray(pt)) {
          const x = Number(pt.x);
          const y = Number(pt.y);
          if (Number.isFinite(x) && Number.isFinite(y)) {
            cleanData.push({ x, y });
          } else {
            return null;
          }
        } else {
          return null;
        }
      }
      const color = COLORBLIND_PALETTE[idx % COLORBLIND_PALETTE.length];
      cleanDatasets.push({
        label: String(ds.label || `Series ${idx + 1}`).slice(0, 80),
        data: cleanData,
        borderColor: color,
        backgroundColor: ctype === "pie"
          ? cleanData.map((_, ci) => COLORBLIND_PALETTE[ci % COLORBLIND_PALETTE.length])
          : color + (ctype === "bar" ? "cc" : "33"),
        fill: ctype === "line" ? Boolean(ds.fill) : false,
        tension: ctype === "line" ? 0.15 : 0,
      });
    }

    const rawLabels = Array.isArray(spec.labels)
      ? spec.labels
      : (Array.isArray(nestedData?.labels) ? nestedData.labels : []);
    const labels = rawLabels.slice(0, MAX_CHART_POINTS).map((x) => String(x).slice(0, 60));

    const yScaleType = String(spec.yScale || spec.y_scale || spec.scales?.y?.type || "linear").toLowerCase() === "logarithmic"
      ? "logarithmic"
      : "linear";
    const xScaleType = ctype === "scatter"
      ? "linear"
      : (String(spec.xScale || spec.x_scale || spec.scales?.x?.type || "category").toLowerCase() === "logarithmic" ? "logarithmic" : "category");

    return {
      type: ctype,
      title: String(spec.title || spec.caption || "").slice(0, 200),
      xLabel: String(spec.xLabel || spec.x_label || spec.xlabel || "").slice(0, 80),
      yLabel: String(spec.yLabel || spec.y_label || spec.ylabel || "").slice(0, 80),
      xScaleType,
      yScaleType,
      labels,
      datasets: cleanDatasets,
    };
  }

  function buildConfusionHtml(rawText) {
    let parsed = null;
    try {
      parsed = JSON.parse(rawText);
    } catch (_) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawText)}</code></pre>`;
    }
    let labels = [];
    let matrix = [];
    if (Array.isArray(parsed.matrix) && parsed.matrix.length > 0 && parsed.matrix.length <= 20) {
      matrix = parsed.matrix.map((row) =>
        Array.isArray(row) ? row.slice(0, 20).map((v) => Number(v) || 0) : []
      );
      labels = Array.isArray(parsed.labels)
        ? parsed.labels.slice(0, matrix.length).map((l) => String(l).slice(0, 40))
        : matrix.map((_, i) => `C${i}`);
    } else if ("tp" in parsed || "tn" in parsed || "fp" in parsed || "fn" in parsed) {
      labels = ["Positive", "Negative"];
      matrix = [
        [Number(parsed.tp) || 0, Number(parsed.fn) || 0],
        [Number(parsed.fp) || 0, Number(parsed.tn) || 0],
      ];
    } else {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawText)}</code></pre>`;
    }

    const maxVal = Math.max(1, ...matrix.flat());
    const caption = String(parsed.title || parsed.caption || "Confusion Matrix").slice(0, 140);
    let rowsHtml = "";
    matrix.forEach((row, rIdx) => {
      const rLab = escapeHtml(labels[rIdx] ?? `C${rIdx}`);
      const cells = row
        .map((val, cIdx) => {
          const intensity = Math.min(0.65, 0.08 + (Math.max(0, val) / maxVal) * 0.55);
          const diag = rIdx === cIdx;
          const tint = diag ? `rgba(16, 185, 129, ${intensity.toFixed(2)})` : `rgba(239, 68, 68, ${(intensity * 0.8).toFixed(2)})`;
          return `<td class="text-center ef-mono fw-semibold" style="background-color: ${tint};">${escapeHtml(String(val))}</td>`;
        })
        .join("");
      rowsHtml += `<tr><th scope="row" class="text-nowrap">${rLab}</th>${cells}</tr>`;
    });
    const headCells = labels.map((l) => `<th scope="col" class="text-center text-nowrap">${escapeHtml(l)}</th>`).join("");
    return `<figure class="ef-rich-figure my-2">
      <div class="table-responsive ef-table-wrap">
        <table class="table table-bordered table-sm mb-1 ef-confusion-table" aria-label="${escapeHtml(caption)}">
          <thead><tr><th scope="col">Actual \\ Pred</th>${headCells}</tr></thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
      <figcaption class="small text-muted">${escapeHtml(caption)}</figcaption>
    </figure>`;
  }

  function buildGraphHtml(rawText) {
    let spec = null;
    try {
      spec = JSON.parse(rawText);
    } catch (_) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawText)}</code></pre>`;
    }
    const nodes = Array.isArray(spec?.nodes) ? spec.nodes.slice(0, 40) : [];
    const edges = Array.isArray(spec?.edges) ? spec.edges.slice(0, 160) : [];
    if (!nodes.length) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawText)}</code></pre>`;
    }
    const directed = Boolean(spec.directed);
    const layout = String(spec.layout || "circular").toLowerCase();
    const width = 460;
    const height = 280;
    const pos = new Map();

    if (layout === "layers") {
      // Layer heuristic from BFS/layer attr or x index
      const layers = new Map();
      nodes.forEach((n, idx) => {
        const lyr = Number.isFinite(Number(n.layer)) ? Number(n.layer) : Math.floor(idx / Math.max(1, Math.ceil(nodes.length / 3)));
        if (!layers.has(lyr)) layers.set(lyr, []);
        layers.get(lyr).push(n);
      });
      const layerKeys = Array.from(layers.keys()).sort((a, b) => a - b);
      layerKeys.forEach((lk, li) => {
        const grp = layers.get(lk);
        const x = 60 + ((width - 120) * (layerKeys.length > 1 ? li / (layerKeys.length - 1) : 0.5));
        grp.forEach((n, ni) => {
          const y = 45 + ((height - 90) * (grp.length > 1 ? ni / (grp.length - 1) : 0.5));
          pos.set(String(n.id), { x, y, label: String(n.label ?? n.id).slice(0, 24) });
        });
      });
    } else if (layout === "force") {
      // Deterministic lightweight spring-relaxation (zero RNG)
      const cx = width / 2;
      const cy = height / 2;
      const r = Math.min(width, height) * 0.34;
      nodes.forEach((n, idx) => {
        const ang = (2 * Math.PI * idx) / nodes.length;
        pos.set(String(n.id), {
          x: cx + r * Math.cos(ang),
          y: cy + r * Math.sin(ang),
          label: String(n.label ?? n.id).slice(0, 24),
        });
      });
      for (let step = 0; step < 30; step++) {
        const disp = new Map();
        nodes.forEach((n) => disp.set(String(n.id), { dx: 0, dy: 0 }));
        for (let i = 0; i < nodes.length; i++) {
          for (let j = i + 1; j < nodes.length; j++) {
            const p1 = pos.get(String(nodes[i].id));
            const p2 = pos.get(String(nodes[j].id));
            const vx = p1.x - p2.x;
            const vy = p1.y - p2.y;
            const d2 = Math.max(25, vx * vx + vy * vy);
            const f = 900 / d2;
            disp.get(String(nodes[i].id)).dx += vx * f;
            disp.get(String(nodes[i].id)).dy += vy * f;
            disp.get(String(nodes[j].id)).dx -= vx * f;
            disp.get(String(nodes[j].id)).dy -= vy * f;
          }
        }
        for (const e of edges) {
          const p1 = pos.get(String(e.from));
          const p2 = pos.get(String(e.to));
          if (!p1 || !p2) continue;
          const vx = p2.x - p1.x;
          const vy = p2.y - p1.y;
          disp.get(String(e.from)).dx += vx * 0.05;
          disp.get(String(e.from)).dy += vy * 0.05;
          disp.get(String(e.to)).dx -= vx * 0.05;
          disp.get(String(e.to)).dy -= vy * 0.05;
        }
        nodes.forEach((n) => {
          const p = pos.get(String(n.id));
          const d = disp.get(String(n.id));
          p.x = Math.max(42, Math.min(width - 42, p.x + Math.max(-14, Math.min(14, d.dx))));
          p.y = Math.max(36, Math.min(height - 36, p.y + Math.max(-14, Math.min(14, d.dy))));
        });
      }
    } else {
      const cx = width / 2;
      const cy = height / 2;
      const r = Math.min(width, height) * 0.36;
      nodes.forEach((n, idx) => {
        const ang = -Math.PI / 2 + (2 * Math.PI * idx) / nodes.length;
        pos.set(String(n.id), {
          x: cx + r * Math.cos(ang),
          y: cy + r * Math.sin(ang),
          label: String(n.label ?? n.id).slice(0, 24),
        });
      });
    }

    const markerId = `ef-arrow-${hashText(rawText)}`;
    const defs = directed
      ? `<defs><marker id="${markerId}" viewBox="0 0 10 10" refX="21" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="currentColor"></path></marker></defs>`
      : "";

    let edgesSvg = "";
    edges.forEach((e) => {
      const a = pos.get(String(e.from));
      const b = pos.get(String(e.to));
      if (!a || !b) return;
      const ma = directed ? ` marker-end="url(#${markerId})"` : "";
      edgesSvg += `<line x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke="currentColor" stroke-opacity="0.55" stroke-width="1.8"${ma} />`;
      if (e.weight !== undefined && e.weight !== null && String(e.weight).trim() !== "") {
        const mx = (a.x + b.x) / 2;
        const my = (a.y + b.y) / 2 - 5;
        edgesSvg += `<text x="${mx.toFixed(1)}" y="${my.toFixed(1)}" text-anchor="middle" font-size="11" fill="currentColor">${escapeHtml(String(e.weight))}</text>`;
      }
    });

    let nodesSvg = "";
    pos.forEach((p) => {
      nodesSvg += `<g transform="translate(${p.x.toFixed(1)},${p.y.toFixed(1)})">
        <circle r="17" fill="var(--bs-body-bg, #ffffff)" stroke="#0072B2" stroke-width="2" />
        <text text-anchor="middle" dy="0.35em" font-size="11" font-weight="600" fill="currentColor">${escapeHtml(p.label)}</text>
      </g>`;
    });

    // Adjacency matrix fallback table
    const ids = nodes.map((n) => String(n.id));
    const idxMap = new Map(ids.map((id, i) => [id, i]));
    const adj = Array.from({ length: ids.length }, () => Array(ids.length).fill(0));
    edges.forEach((e) => {
      const r = idxMap.get(String(e.from));
      const c = idxMap.get(String(e.to));
      if (r !== undefined && c !== undefined) {
        const w = e.weight !== undefined ? e.weight : 1;
        adj[r][c] = w;
        if (!directed) adj[c][r] = w;
      }
    });
    const caption = String(spec.caption || spec.title || `${directed ? "Directed" : "Undirected"} graph (${nodes.length} nodes)`).slice(0, 140);
    const adjHead = ids.map((id) => `<th scope="col" class="text-center">${escapeHtml(pos.get(id)?.label || id)}</th>`).join("");
    const adjRows = adj
      .map((row, ri) => {
        const lab = escapeHtml(pos.get(ids[ri])?.label || ids[ri]);
        const cs = row.map((v) => `<td class="text-center ef-mono">${escapeHtml(String(v))}</td>`).join("");
        return `<tr><th scope="row">${lab}</th>${cs}</tr>`;
      })
      .join("");

    return `<figure class="ef-rich-figure my-2 border rounded p-2 bg-body-tertiary">
      <svg viewBox="0 0 ${width} ${height}" class="ef-graph-svg w-100" style="max-height: 260px;" role="img" aria-label="${escapeHtml(caption)}">
        ${defs}${edgesSvg}${nodesSvg}
      </svg>
      <details class="mt-2 small">
        <summary class="text-muted" style="cursor: pointer;">Adjacency Matrix &amp; Description</summary>
        <div class="table-responsive mt-2">
          <table class="table table-sm table-bordered mb-1">
            <thead><tr><th scope="col">Node</th>${adjHead}</tr></thead>
            <tbody>${adjRows}</tbody>
          </table>
        </div>
      </details>
      <figcaption class="small text-muted mt-1">${escapeHtml(caption)}</figcaption>
    </figure>`;
  }

  function buildChartPlaceholder(rawText) {
    let parsed = null;
    try {
      parsed = JSON.parse(rawText);
    } catch (_) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawText)}</code></pre>`;
    }
    const clean = sanitizeChartSpec(parsed);
    if (!clean) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawText)}</code></pre>`;
    }
    const wid = `ef-wc-${++chartSeq}`;
    WIDGET_STORE.set(wid, clean);
    const caption = clean.title || `${clean.type.toUpperCase()} chart`;
    return `<figure id="${wid}" class="ef-rich-figure ef-chart-box my-2 border rounded p-2 bg-body-tertiary">
      <div class="ef-chart-canvas-wrap" style="position: relative; height: 240px;">
        <canvas class="ef-chart-canvas" role="img" aria-label="${escapeHtml(caption)}"></canvas>
      </div>
      <div class="d-flex justify-content-between align-items-center mt-2 gap-2">
        <figcaption class="small text-muted mb-0">${escapeHtml(caption)}</figcaption>
        <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2 ef-chart-table-btn">View data as table</button>
      </div>
      <div class="ef-chart-table-fallback d-none mt-2"></div>
    </figure>`;
  }

  function sanitizeInlineSvg(rawSvg) {
    if (!window.DOMPurify) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawSvg)}</code></pre>`;
    }
    const clean = window.DOMPurify.sanitize(String(rawSvg || ""), {
      USE_PROFILES: { svg: true, svgFilters: true },
      FORBID_TAGS: ["script", "foreignObject", "iframe", "object", "embed", "animate", "set", "use", "style"],
      FORBID_ATTR: ["onload", "onerror", "onclick", "onmouseover", "onfocus", "href", "xlink:href", "style"],
    });
    if (!clean || !clean.includes("<svg")) {
      return `<pre class="ef-code-block"><code>${escapeHtml(rawSvg)}</code></pre>`;
    }
    return `<div class="ef-inline-svg my-2">${clean}</div>`;
  }

  function renderPlainWithMath(rawText) {
    const mathTokens = [];
    const tokenized = tokenizeProtectedBlocks(rawText, mathTokens);
    let safe = escapeHtml(tokenized);
    safe = safe.replace(/@@EFMATH(\d+)@@/g, (_, idx) => {
      const item = mathTokens[Number(idx)];
      return item ? renderMathHtml(item.tex, item.display) : "";
    });
    return `<span class="ef-rich-plain" style="white-space: pre-line;">${safe}</span>`;
  }

  function renderMarkdownSafe(rawText) {
    const mathTokens = [];
    let tokenized = tokenizeProtectedBlocks(rawText, mathTokens);

    const blankTokens = [];
    const ulTokens = [];
    const linkAndCodeProtected = [];
    const PY_DUNDERS = new Set([
      "init", "main", "name", "call", "len", "str", "repr", "getitem", "setitem",
      "eq", "hash", "iter", "next", "enter", "exit", "dict", "class", "doc", "all", "file"
    ]);
    tokenized = tokenized.replace(/```[^\n]*\n[\s\S]*?```|`[^`\n]+`|!?\[[^\]]*\]\([^)]+\)/g, (m) => {
      const id = `\x00EFPROT${linkAndCodeProtected.length}\x00`;
      linkAndCodeProtected.push(m);
      return id;
    });
    tokenized = tokenized.replace(/<u>([^<\n]{1,300})<\/u>/gi, (_, inner) => {
      const id = `@@EFUL${ulTokens.length}@@`;
      ulTokens.push(inner);
      return id;
    });
    tokenized = tokenized.replace(/\+\+([^+\s][^+\n]{0,298}[^+\s]|[^+\s])\+\+/g, (_, inner) => {
      const id = `@@EFUL${ulTokens.length}@@`;
      ulTokens.push(inner);
      return id;
    });
    tokenized = tokenized.replace(/(?<![A-Za-z0-9\\])__([^\s_][^_\n]{0,240}?[^\s_]|[^\s_])__(?![A-Za-z0-9(])/g, (full, inner) => {
      if (PY_DUNDERS.has(inner.trim())) return full;
      const id = `@@EFUL${ulTokens.length}@@`;
      ulTokens.push(inner);
      return id;
    });
    tokenized = tokenized.replace(/(?<![A-Za-z0-9\\/:=\-])(?:_{3,}|(?:_\s+){2,}_)(?![A-Za-z0-9])/g, (full) => {
      const count = (full.match(/_/g) || []).length;
      const id = `@@EFBLANK${blankTokens.length}@@`;
      blankTokens.push(Math.max(4, Math.min(16, count)));
      return id;
    });
    tokenized = tokenized.replace(/\x00EFPROT(\d+)\x00/g, (_, idx) => linkAndCodeProtected[Number(idx)] || "");

    if (!window.marked) {
      return renderPlainWithMath(rawText);
    }

    const renderer = new window.marked.Renderer();
    renderer.html = (token) => escapeHtml(typeof token === "string" ? token : (token?.raw || token?.text || ""));
    renderer.code = (token) => {
      const rawCode = typeof token === "string" ? token : (token?.text || "");
      const langRaw = String((typeof token === "object" && token?.lang) || "").trim().toLowerCase();
      if (langRaw === "confusion") return buildConfusionHtml(rawCode);
      if (langRaw === "chart") return buildChartPlaceholder(rawCode);
      if (langRaw === "graph") return buildGraphHtml(rawCode);
      if (langRaw === "svg") return sanitizeInlineSvg(rawCode);
      if (langRaw === "mermaid") {
        const trimmed = rawCode.trim();
        if (!trimmed || trimmed.length > MAX_MERMAID_CHARS) {
          return `<pre class="ef-code-block"><code>${escapeHtml(rawCode)}</code></pre>`;
        }
        const wid = `ef-wm-${++chartSeq}`;
        WIDGET_STORE.set(wid, { code: trimmed });
        return `<div id="${wid}" class="ef-mermaid-host my-2 border rounded p-2 bg-body-tertiary"><pre class="ef-code-block mb-0"><code>${escapeHtml(trimmed)}</code></pre></div>`;
      }
      const normLang = SAFE_CODE_LANGS.has(langRaw) ? (langRaw === "c++" ? "cpp" : langRaw) : "";
      const langLabel = normLang ? `<span class="ef-code-lang badge bg-secondary-subtle text-body">${escapeHtml(normLang)}</span>` : "<span></span>";
      const clsAttr = normLang ? ` class="language-${escapeHtml(normLang)}"` : "";
      return `<div class="ef-code-wrap my-2 border rounded overflow-hidden">
        <div class="d-flex justify-content-between align-items-center px-2 py-1 border-bottom bg-body-secondary small">
          ${langLabel}
          <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2 ef-code-copy-btn">Copy</button>
        </div>
        <pre class="ef-code-block m-0 p-2" tabindex="0" style="overflow-x: auto;"><code${clsAttr}>${escapeHtml(rawCode)}</code></pre>
      </div>`;
    };
    renderer.table = (token) => {
      const headerCells = (token.header || [])
        .map((cell) => {
          const align = cell.align ? ` style="text-align:${escapeHtml(cell.align)}"` : "";
          const inner = window.marked.parseInline(cell.text || "", { renderer });
          return `<th scope="col"${align}>${inner}</th>`;
        })
        .join("");
      const bodyRows = (token.rows || [])
        .map((row) => {
          const tds = row
            .map((cell) => {
              const align = cell.align ? ` style="text-align:${escapeHtml(cell.align)}"` : "";
              const inner = window.marked.parseInline(cell.text || "", { renderer });
              return `<td${align}>${inner}</td>`;
            })
            .join("");
          return `<tr>${tds}</tr>`;
        })
        .join("");
      return `<div class="table-responsive ef-table-wrap my-2" tabindex="0">
        <table class="table table-sm table-bordered align-middle mb-0">
          <thead><tr>${headerCells}</tr></thead>
          <tbody>${bodyRows}</tbody>
        </table>
      </div>`;
    };
    renderer.image = (token) => {
      const href = String(token?.href || "").trim();
      const alt = String(token?.text || "").trim();
      const title = String(token?.title || "").trim();
      if (!isSafeFigureUri(href)) {
        return `<span class="badge bg-warning-subtle text-warning-emphasis border">[Blocked external image: ${escapeHtml(alt || href)}]</span>`;
      }
      const missingAltHtml = !alt
        ? `<span class="badge ef-badge-warn ms-1 ef-missing-alt">Missing alt text</span>`
        : "";
      const figCaption = title ? `<figcaption class="small text-muted mt-1">${escapeHtml(title)}</figcaption>` : "";
      const wid = `ef-wf-${++chartSeq}`;
      WIDGET_STORE.set(wid, { href, alt, caption: title });
      return `<figure id="${wid}" class="ef-rich-figure ef-fig-placeholder my-2 text-center">
        <button type="button" class="btn btn-link p-0 text-decoration-none ef-fig-zoom-btn" aria-label="Zoom figure: ${escapeHtml(alt || title || 'Figure')}">
          <img class="img-fluid rounded border ef-fig-img" alt="${escapeHtml(alt)}" src="${DATA_IMG_RE.test(href) ? escapeHtml(href) : ''}" style="max-height: 320px;" />
        </button>
        ${missingAltHtml}${figCaption}
      </figure>`;
    };
    renderer.link = (token) => {
      const href = String(token?.href || "").trim();
      const inner = token?.text || href;
      if (!/^https?:\/\//i.test(href) && !/^mailto:/i.test(href) && !href.startsWith("#")) {
        return `<span>${escapeHtml(inner)}</span>`;
      }
      return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(inner)}</a>`;
    };

    const rawHtml = window.marked.parse(tokenized, {
      gfm: true,
      breaks: true,
      renderer,
    });

    // Strict DOMPurify pass
    let cleanHtml = rawHtml;
    if (window.DOMPurify) {
      cleanHtml = window.DOMPurify.sanitize(rawHtml, {
        ALLOWED_TAGS: [
          "p", "br", "strong", "em", "u", "del", "code", "pre", "blockquote",
          "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
          "table", "thead", "tbody", "tr", "th", "td",
          "figure", "figcaption", "img", "canvas", "div", "span", "button", "details", "summary", "a",
          "svg", "g", "path", "circle", "rect", "line", "polyline", "polygon", "text", "defs", "marker"
        ],
        ALLOWED_ATTR: [
          "class", "style", "scope", "role", "aria-label", "tabindex", "dir",
          "src", "alt", "title", "href", "target", "rel", "type",
          "viewBox", "x1", "y1", "x2", "y2", "cx", "cy", "r", "x", "y", "dx", "dy",
          "width", "height", "d", "points", "fill", "stroke", "stroke-width", "stroke-opacity",
          "text-anchor", "font-size", "font-weight", "transform", "id",
          "refX", "refY", "markerWidth", "markerHeight", "orient", "marker-end"
        ],
        ALLOW_DATA_ATTR: false,
        ALLOW_UNKNOWN_PROTOCOLS: false,
        ALLOWED_URI_REGEXP: /^(?:https?:\/\/|mailto:|#|data:image\/(?:png|jpeg|jpg|webp|gif);base64,)/i,
      });
    }

    // Inject already-rendered KaTeX spans, safe underlines, and non-collapsing blanks AFTER DOMPurify
    cleanHtml = cleanHtml.replace(/@@EFUL(\d+)@@/g, (_, idx) => {
      const inner = ulTokens[Number(idx)];
      return inner !== undefined ? `<u class="ef-underline">${escapeHtml(inner)}</u>` : "";
    });
    cleanHtml = cleanHtml.replace(/@@EFBLANK(\d+)@@/g, (_, idx) => {
      const cnt = blankTokens[Number(idx)];
      return cnt ? `<span class="ef-blank" aria-label="blank">${"_".repeat(cnt)}</span>` : "";
    });
    cleanHtml = cleanHtml.replace(/@@EFMATH(\d+)@@/g, (_, idx) => {
      const item = mathTokens[Number(idx)];
      return item ? renderMathHtml(item.tex, item.display) : "";
    });
    return cleanHtml;
  }

  return {
    name: "EfRich",
    props: {
      content: { type: String, default: "" },
      contentFormat: { type: String, default: "plain" },
      questionId: { type: [Number, String], default: "0" },
      scope: { type: String, default: "stem" },
      figures: { type: Array, default: () => [] },
      examId: { type: [Number, String], default: null },
      examTitle: { type: String, default: "" },
      showMissingAltWarning: { type: Boolean, default: false },
    },
    template: `
      <div class="ef-rich-root" ref="rootRef">
        <div ref="contentEl" class="ef-rich-body" dir="auto"></div>
        <div v-if="zoomImgSrc" class="ef-modal-backdrop" role="dialog" aria-modal="true" :aria-label="zoomAlt || 'Figure preview'" @click.self="closeZoom" @keydown.esc="closeZoom">
          <div class="ef-modal-card shadow-lg" style="max-width: 92vw; max-height: 92vh;">
            <div class="d-flex justify-content-between align-items-center mb-2 gap-2">
              <strong class="small">{{ zoomCaption || zoomAlt || 'Figure Preview' }}</strong>
              <div class="d-flex gap-1 align-items-center">
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="zoomScale = Math.max(0.5, zoomScale - 0.25)" aria-label="Zoom out">-</button>
                <span class="small ef-mono px-1">{{ Math.round(zoomScale * 100) }}%</span>
                <button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" @click="zoomScale = Math.min(3, zoomScale + 0.25)" aria-label="Zoom in">+</button>
                <button type="button" class="btn btn-outline-secondary btn-sm ms-1" @click="closeZoom" aria-label="Close zoom preview">&times;</button>
              </div>
            </div>
            <div class="text-center overflow-auto" style="max-height: 75vh;">
              <img :src="zoomImgSrc" :alt="zoomAlt" class="img-fluid rounded border" :style="{ transform: 'scale(' + zoomScale + ')', transformOrigin: 'center top' }" />
            </div>
          </div>
        </div>
      </div>
    `,
    setup(props) {
      const { ref, onMounted, onUnmounted, watch, nextTick } = Vue;
      const rootRef = ref(null);
      const contentEl = ref(null);
      const zoomImgSrc = ref("");
      const zoomAlt = ref("");
      const zoomCaption = ref("");
      const zoomScale = ref(1);
      let observer = null;
      let chartInstances = [];
      let blobUrls = [];

      function cleanupWidgets() {
        chartInstances.forEach((ch) => { try { ch.destroy(); } catch (_) {} });
        chartInstances = [];
        blobUrls.forEach((u) => { try { URL.revokeObjectURL(u); } catch (_) {} });
        blobUrls = [];
      }

      function closeZoom() {
        zoomImgSrc.value = "";
        zoomAlt.value = "";
        zoomCaption.value = "";
        zoomScale.value = 1;
      }

      function needsLazyRichVendors() {
        const text = String(props.content || "");
        const fmt = props.contentFormat === "md" ? "md" : "plain";
        const needsMd = fmt === "md" && (!window.marked || !window.DOMPurify);
        const hasMath = /\$\$|\\\(|\\\[|\$[^\s$][^$]*\$/.test(text);
        const needsKatex = hasMath && (!window.katex || typeof window.katex.renderToString !== "function");
        return { needsMd, needsKatex };
      }

      function getRenderedHtml() {
        const text = String(props.content || "");
        const fmt = props.contentFormat === "md" ? "md" : "plain";
        const { needsMd, needsKatex } = needsLazyRichVendors();
        const readyToCache = !needsMd && !needsKatex;
        const key = `${props.questionId}|${props.scope}|${fmt}|${isDarkTheme() ? "d" : "l"}|${hashText(text)}`;
        if (readyToCache && RENDER_CACHE.has(key)) {
          return RENDER_CACHE.get(key);
        }
        const html = fmt === "md" ? renderMarkdownSafe(text) : renderPlainWithMath(text);
        if (readyToCache) {
          if (RENDER_CACHE.size >= MAX_CACHE_SIZE) {
            const firstKey = RENDER_CACHE.keys().next().value;
            RENDER_CACHE.delete(firstKey);
          }
          RENDER_CACHE.set(key, html);
        }
        return html;
      }

      function bindHostEvents(host) {
        if (!host) return;
        host.onclick = async (ev) => {
          const copyBtn = ev.target?.closest?.(".ef-code-copy-btn");
          if (copyBtn) {
            const codeEl = copyBtn.closest(".ef-code-wrap")?.querySelector("code");
            if (codeEl) {
              try {
                await navigator.clipboard?.writeText(codeEl.textContent || "");
                copyBtn.textContent = "Copied!";
                setTimeout(() => { copyBtn.textContent = "Copy"; }, 1400);
              } catch (_) {}
            }
            return;
          }

          const tblBtn = ev.target?.closest?.(".ef-chart-table-btn");
          if (tblBtn) {
            const box = tblBtn.closest(".ef-chart-box");
            const spec = box ? WIDGET_STORE.get(box.id) : null;
            const tableWrap = box?.querySelector(".ef-chart-table-fallback");
            if (spec && tableWrap) {
              const showing = !tableWrap.classList.contains("d-none");
              if (showing) {
                tableWrap.classList.add("d-none");
                tblBtn.textContent = "View data as table";
              } else {
                if (!tableWrap.innerHTML) {
                  const hdr = spec.datasets.map((d) => `<th scope="col">${escapeHtml(d.label)}</th>`).join("");
                  const maxLen = Math.max(spec.labels.length, ...spec.datasets.map((d) => d.data.length));
                  let rows = "";
                  for (let r = 0; r < maxLen; r++) {
                    const xl = spec.labels[r] !== undefined ? spec.labels[r] : String(r + 1);
                    const vals = spec.datasets.map((d) => {
                      const pt = d.data[r];
                      const txt = pt && typeof pt === "object" ? `(${pt.x}, ${pt.y})` : (pt ?? "");
                      return `<td class="ef-mono">${escapeHtml(String(txt))}</td>`;
                    }).join("");
                    rows += `<tr><th scope="row">${escapeHtml(xl)}</th>${vals}</tr>`;
                  }
                  tableWrap.innerHTML = `<div class="table-responsive"><table class="table table-sm table-bordered mb-0"><thead><tr><th scope="col">${escapeHtml(spec.xLabel || "X")}</th>${hdr}</tr></thead><tbody>${rows}</tbody></table></div>`;
                }
                tableWrap.classList.remove("d-none");
                tblBtn.textContent = "Hide data table";
              }
            }
            return;
          }

          const zoomBtn = ev.target?.closest?.(".ef-fig-zoom-btn");
          if (zoomBtn) {
            const fBox = zoomBtn.closest(".ef-fig-placeholder");
            const imgEl = fBox?.querySelector("img.ef-fig-img");
            const fMeta = fBox ? (WIDGET_STORE.get(fBox.id) || {}) : {};
            if (imgEl && imgEl.src) {
              zoomImgSrc.value = imgEl.src;
              zoomAlt.value = fMeta.alt || "";
              zoomCaption.value = fMeta.caption || "";
              zoomScale.value = 1;
            }
          }
        };
      }

      async function hydrateWidgets() {
        const host = contentEl.value;
        if (!host) return;
        cleanupWidgets();

        // Hide missing-alt badge outside review if not requested
        if (!props.showMissingAltWarning) {
          host.querySelectorAll(".ef-missing-alt").forEach((el) => { el.classList.add("d-none"); });
        }

        // Lazy highlight.js only if code blocks with language exist
        const codeNodes = host.querySelectorAll('pre code[class*="language-"]');
        if (codeNodes.length > 0) {
          const hljs = await ensureHljsLoaded();
          if (hljs) {
            codeNodes.forEach((el) => {
              try { hljs.highlightElement(el); } catch (_) {}
            });
          }
        }

        // Chart.js hydration
        const chartBoxes = host.querySelectorAll(".ef-chart-box");
        if (chartBoxes.length > 0) {
          if (!window.Chart && window.EfVendor?.ensureChartJs) {
            await window.EfVendor.ensureChartJs();
          }
        }
        if (chartBoxes.length > 0 && window.Chart) {
          const dark = isDarkTheme();
          const tickColor = dark ? "#cbd5e1" : "#334155";
          const gridColor = dark ? "rgba(148, 163, 184, 0.18)" : "rgba(15, 23, 42, 0.1)";
          chartBoxes.forEach((box) => {
            const spec = WIDGET_STORE.get(box.id);
            const canvas = box.querySelector("canvas.ef-chart-canvas");
            const tableBtn = box.querySelector(".ef-chart-table-btn");
            const tableWrap = box.querySelector(".ef-chart-table-fallback");
            if (!spec || !canvas) return;

            const chConfig = {
              type: spec.type,
              data: {
                labels: spec.labels.length ? spec.labels : (spec.datasets[0]?.data || []).map((_, i) => String(i + 1)),
                datasets: spec.datasets,
              },
              options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                  legend: { labels: { color: tickColor } },
                  title: { display: Boolean(spec.title), text: spec.title, color: tickColor },
                },
                scales: spec.type === "pie" ? {} : {
                  x: {
                    type: spec.xScaleType,
                    title: { display: Boolean(spec.xLabel), text: spec.xLabel, color: tickColor },
                    ticks: { color: tickColor },
                    grid: { color: gridColor },
                  },
                  y: {
                    type: spec.yScaleType,
                    title: { display: Boolean(spec.yLabel), text: spec.yLabel, color: tickColor },
                    ticks: { color: tickColor },
                    grid: { color: gridColor },
                  },
                },
              },
            };
            try {
              chartInstances.push(new window.Chart(canvas.getContext("2d"), chConfig));
            } catch (_) {}
          });
        }

        // Mermaid lazy load & render
        const mmdHosts = host.querySelectorAll(".ef-mermaid-host");
        if (mmdHosts.length > 0) {
          const mmd = await ensureMermaidLoaded();
          if (mmd && typeof mmd.render === "function") {
            for (const mBox of mmdHosts) {
              const payload = WIDGET_STORE.get(mBox.id);
              const code = payload?.code || "";
              if (!code) continue;
              const mid = `ef-mmd-${++chartSeq}-${Date.now()}`;
              try {
                const rendered = await Promise.race([
                  mmd.render(mid, code),
                  new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), 3000)),
                ]);
                if (rendered?.svg && window.DOMPurify) {
                  const safeSvg = window.DOMPurify.sanitize(rendered.svg, {
                    USE_PROFILES: { svg: true, svgFilters: true },
                    FORBID_TAGS: ["script", "foreignObject"],
                    FORBID_ATTR: ["onload", "onerror", "onclick"],
                  });
                  mBox.innerHTML = `<div class="ef-mermaid-svg overflow-auto" tabindex="0">${safeSvg}</div>`;
                }
              } catch (_) {
                // Keep code fallback cleanly on syntax/timeout error
              }
            }
          }
        }

        // Figure placeholders (fig:KEY / asset:KEY -> localDb or server /api/assets/<key>/file)
        const figHosts = host.querySelectorAll(".ef-fig-placeholder");
        for (const fBox of figHosts) {
          const fMeta = WIDGET_STORE.get(fBox.id) || {};
          const href = fMeta.href || "";
          const imgEl = fBox.querySelector("img.ef-fig-img");
          const zoomBtn = fBox.querySelector(".ef-fig-zoom-btn");
          if (!imgEl) continue;

          if (href.startsWith("fig:") || href.startsWith("asset:")) {
            const figKey = href.slice(href.indexOf(":") + 1).trim();
            const figMeta = (props.figures || []).find(
              (fg) => fg && (fg.asset_key === figKey || fg.name === figKey || fg.alt === figKey)
            );
            const resolvedKey = figMeta?.asset_key || figKey;
            let resolvedUrl = "";
            if (typeof localDb !== "undefined" && localDb.isAvailable && localDb.isAvailable() && typeof store !== "undefined" && store.user?.id) {
              try {
                const rec = localDb.getAssetRecord ? await localDb.getAssetRecord(store.user.id, resolvedKey) : null;
                if (rec?.blob) {
                  resolvedUrl = URL.createObjectURL(rec.blob);
                  blobUrls.push(resolvedUrl);
                }
              } catch (_) {}
            }
            if (!resolvedUrl && resolvedKey) {
              resolvedUrl = `/api/assets/${encodeURIComponent(resolvedKey)}/file`;
            }
            if (resolvedUrl) {
              imgEl.src = resolvedUrl;
            }
          }
        }
      }

      async function paint(immediate = false) {
        if (!contentEl.value) return;
        const { needsMd, needsKatex } = needsLazyRichVendors();
        if ((needsMd || needsKatex) && window.EfVendor) {
          contentEl.value.innerHTML = getRenderedHtml();
          const loaders = [];
          if (needsMd) loaders.push(window.EfVendor.ensureMarkdown());
          if (needsKatex) loaders.push(window.EfVendor.ensureKatex());
          await Promise.all(loaders).catch(() => {});
          if (!contentEl.value) return;
        }
        contentEl.value.innerHTML = getRenderedHtml();
        contentEl.value.querySelectorAll("pre.ef-code-block, .table-responsive, .ef-mermaid-svg").forEach((el) => {
          el.setAttribute("tabindex", "0");
        });
        bindHostEvents(contentEl.value);
        if (!props.showMissingAltWarning) {
          contentEl.value.querySelectorAll(".ef-missing-alt").forEach((el) => { el.classList.add("d-none"); });
        }
        await nextTick();
        if (immediate || typeof IntersectionObserver === "undefined") {
          await hydrateWidgets();
          return;
        }
        if (observer) observer.disconnect();
        observer = new IntersectionObserver(
          (entries) => {
            if (entries.some((e) => e.isIntersecting)) {
              observer?.disconnect();
              observer = null;
              hydrateWidgets();
            }
          },
          { rootMargin: "200px" }
        );
        observer.observe(contentEl.value);
      }

      onMounted(() => paint(false));
      watch(() => [props.content, props.contentFormat, props.questionId, props.figures], () => paint(true));
      onUnmounted(() => {
        if (observer) observer.disconnect();
        cleanupWidgets();
      });

      return {
        rootRef,
        contentEl,
        zoomImgSrc,
        zoomAlt,
        zoomCaption,
        zoomScale,
        closeZoom,
      };
    },
  };
})();

