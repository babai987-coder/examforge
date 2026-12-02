/* Lightweight Fetch API wrapper for ExamForge */

const api = {
  csrfToken: "",

  async request(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = Object.assign({}, options.headers || {});
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && this.csrfToken) {
      headers["X-CSRF-Token"] = this.csrfToken;
    }

    const isAutosave = Boolean(options.isAutosave || url.includes("/autosave"));
    const maxAttempts = isAutosave ? 3 : 1;
    const timeoutMs = isAutosave ? 8000 : 30000;

    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
      const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
      try {
        const res = await fetch(
          url,
          Object.assign({}, options, { headers, signal: controller ? controller.signal : undefined })
        );
        if (timer) clearTimeout(timer);

        let data = {};
        const ct = res.headers.get("content-type") || "";
        if (ct.includes("application/json")) {
          data = await res.json();
        } else {
          const txt = await res.text();
          data = { error: txt || res.statusText };
        }

        if (res.status === 401 && !url.includes("/api/auth/")) {
          if (typeof store !== "undefined") {
            store.user = null;
            store.toast("Your session expired. Please sign in again.", "error");
          }
          throw new Error(data.error || "Please sign in to continue.");
        }

        if (!res.ok) {
          if (isAutosave && res.status >= 500 && attempt < maxAttempts) {
            await new Promise((r) => setTimeout(r, 400 * Math.pow(2, attempt - 1)));
            continue;
          }
          const err = new Error(data.error || `Request failed (${res.status})`);
          err.status = res.status;
          err.data = data;
          err.code = data.code || null;
          throw err;
        }
        return data;
      } catch (err) {
        if (timer) clearTimeout(timer);
        const isAbort = err && err.name === "AbortError";
        const isNet = err instanceof TypeError || isAbort;
        if (isAutosave && isNet && attempt < maxAttempts) {
          await new Promise((r) => setTimeout(r, 400 * Math.pow(2, attempt - 1)));
          continue;
        }
        if (isAbort) {
          throw new Error("Request timed out. Please check your connection and try again.");
        }
        if (err instanceof TypeError) {
          throw new Error("Unable to reach the server. Please check your internet connection.");
        }
        throw err;
      }
    }
  },

  get(url) {
    return this.request(url);
  },

  post(url, body) {
    return this.request(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
  },

  patch(url, body) {
    return this.request(url, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
  },

  put(url, body) {
    return this.request(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
  },

  del(url) {
    return this.request(url, { method: "DELETE" });
  },

  upload(url, formData) {
    return this.request(url, {
      method: "POST",
      body: formData,
    });
  },
};

function sanitizeText(str) {
  if (!str) return "";
  if (window.DOMPurify) return window.DOMPurify.sanitize(String(str), { ALLOWED_TAGS: [] });
  return String(str);
}

function renderMathIn(el) {
  if (!el || typeof window.renderMathInElement !== "function") return;
  try {
    window.renderMathInElement(el, {
      delimiters: [
        { left: "$$", right: "$$", display: true },
        { left: "$", right: "$", display: false },
        { left: "\\(", right: "\\)", display: false },
        { left: "\\[", right: "\\]", display: true },
      ],
      throwOnError: false,
    });
  } catch (_) {}
}

