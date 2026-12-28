/* Vue Router Configuration (Hash History) & Lazy Vendor/View Loader */

const EfVendor = (() => {
  const _scriptCache = new Map();
  const _cssCache = new Map();

  function _versionQs() {
    const metaVer = document.querySelector('meta[name="ef-version"]')?.getAttribute("content");
    if (metaVer) return `?v=${encodeURIComponent(metaVer)}`;
    const tag = document.querySelector('script[src*="app-shell.bundle.js"], script[src*="router.js"]');
    const m = (tag?.src || "").match(/\?v=([^&]+)/);
    return m ? `?v=${encodeURIComponent(m[1])}` : "";
  }

  function _withVersion(path) {
    if (!path || path.includes("?")) return path;
    return `${path}${_versionQs()}`;
  }

  function ensureCss(href, id) {
    const url = _withVersion(href);
    if (_cssCache.has(href)) return _cssCache.get(href);
    const p = new Promise((resolve) => {
      if (typeof document === "undefined" || !document.head) {
        resolve();
        return;
      }
      if (id && document.getElementById(id)) {
        resolve();
        return;
      }
      const existing = document.querySelector(`link[href^="${href}"]`);
      if (existing) {
        resolve();
        return;
      }
      const link = document.createElement("link");
      if (id) link.id = id;
      link.rel = "stylesheet";
      link.href = url;
      link.onload = () => resolve();
      link.onerror = () => resolve();
      document.head.appendChild(link);
    });
    _cssCache.set(href, p);
    return p;
  }

  function ensureScript(src) {
    const url = _withVersion(src);
    if (_scriptCache.has(src)) return _scriptCache.get(src);
    const p = new Promise((resolve, reject) => {
      if (typeof document === "undefined" || !document.head) {
        resolve();
        return;
      }
      const existing = document.querySelector(`script[src^="${src}"]`);
      if (existing && existing.dataset.loaded === "1") {
        resolve();
        return;
      }
      const sc = document.createElement("script");
      sc.src = url;
      sc.async = true;
      sc.onload = () => {
        sc.dataset.loaded = "1";
        resolve();
      };
      sc.onerror = () => {
        _scriptCache.delete(src);
        reject(new Error(`Failed to load module: ${src}`));
      };
      document.head.appendChild(sc);
    });
    _scriptCache.set(src, p);
    return p;
  }

  function ensureMarkdown() {
    const tasks = [];
    if (!window.DOMPurify) tasks.push(ensureScript("/static/vendor/purify.min.js"));
    if (!window.marked) tasks.push(ensureScript("/static/vendor/marked.min.js"));
    return Promise.all(tasks);
  }

  function ensureKatex() {
    ensureCss("/static/vendor/katex.min.css", "ef-katex-css");
    if (window.katex && typeof window.renderMathInElement === "function") {
      return Promise.resolve();
    }
    const base = window.katex ? Promise.resolve() : ensureScript("/static/vendor/katex.min.js");
    return base.then(() =>
      typeof window.renderMathInElement === "function"
        ? Promise.resolve()
        : ensureScript("/static/vendor/auto-render.min.js")
    );
  }

  function ensureChartJs() {
    if (window.Chart) return Promise.resolve(window.Chart);
    return ensureScript("/static/vendor/chart.umd.min.js").then(() => window.Chart || null);
  }

  function ensureConfetti() {
    if (typeof window.confetti === "function") return Promise.resolve(window.confetti);
    return ensureScript("/static/vendor/confetti.browser.min.js").then(() => window.confetti || null);
  }

  function ensureComponent(src, globalName) {
    if (globalName && window[globalName]) return Promise.resolve(window[globalName]);
    return ensureScript(src).then(() => window[globalName]);
  }

  return {
    ensureCss,
    ensureScript,
    ensureMarkdown,
    ensureKatex,
    ensureChartJs,
    ensureConfetti,
    ensureComponent,
  };
})();
window.EfVendor = EfVendor;

function loadLazyScript(src) {
  return EfVendor.ensureScript(src);
}

const LazyLoadErrorView = {
  template: `<div class="ef-card p-4 text-center my-4"><i class="bi bi-wifi-off fs-2 text-warning d-block mb-2"></i><h5>Unable to load view</h5><p class="text-muted small">Check your connection and reload the page.</p><button class="btn btn-ef-primary btn-sm" onclick="location.reload()">Reload</button></div>`,
};

function lazyView(loader) {
  return () => Promise.resolve().then(loader).catch(() => LazyLoadErrorView);
}

const DashboardLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/DashboardView.js", "DashboardView"));
const TakeTestLazyView = lazyView(() =>
  Promise.all([
    EfVendor.ensureComponent("/static/components/TakeTestView.js", "TakeTestView"),
    EfVendor.ensureComponent("/static/components/FormatPanel.js", "FormatPanel"),
  ]).then(([view]) => view)
);
const ExamRunnerLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/ExamRunnerView.js", "ExamRunnerView"));
const SolutionsLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/SolutionsView.js", "SolutionsView"));
const SolutionAttemptLazyView = lazyView(() =>
  EfVendor.ensureComponent("/static/components/EfSolutionQuestionCard.js", "EfSolutionQuestionCard").then(() =>
    EfVendor.ensureComponent("/static/components/SolutionAttemptView.js", "SolutionAttemptView")
  )
);
const ErrorNotebookLazyView = lazyView(() =>
  EfVendor.ensureComponent("/static/components/EfErrorQuestionCard.js", "EfErrorQuestionCard").then(() =>
    EfVendor.ensureComponent("/static/components/ErrorNotebookView.js", "ErrorNotebookView")
  )
);
const ErrorAttemptLazyView = lazyView(() =>
  EfVendor.ensureComponent("/static/components/EfErrorQuestionCard.js", "EfErrorQuestionCard").then(() =>
    EfVendor.ensureComponent("/static/components/ErrorAttemptView.js", "ErrorAttemptView")
  )
);
const DayReviewLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/DayReviewView.js", "DayReviewView"));
const ArenaLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/ArenaView.js", "ArenaView"));
const NotesPdfLazyView = lazyView(() =>
  Promise.all([
    EfVendor.ensureScript("/static/js/notes_pipeline.js"),
    EfVendor.ensureMarkdown(),
    EfVendor.ensureComponent("/static/components/NotesPdfView.js", "NotesPdfView"),
  ]).then((res) => res[2])
);
const ListenLazyView = lazyView(() =>
  Promise.all([
    EfVendor.ensureMarkdown(),
    EfVendor.ensureScript("/static/js/speech_pipeline.js"),
    EfVendor.ensureScript("/static/js/voice_catalog.js"),
    EfVendor.ensureScript("/static/js/tts_engine.js"),
    EfVendor.ensureComponent("/static/components/ListenView.js", "ListenView"),
  ]).then((res) => res[4])
);
const HelpLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/HelpView.js", "HelpView"));
const SettingsLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/SettingsView.js", "SettingsView"));
const AdminLazyView = lazyView(() => EfVendor.ensureComponent("/static/components/AdminView.js", "AdminView"));

const routes = [
  { path: "/", name: "dashboard", component: DashboardLazyView },
  { path: "/take-test", name: "take-test", component: TakeTestLazyView },
  { path: "/exam/:attemptId", name: "exam-runner", component: ExamRunnerLazyView, meta: { focusMode: true } },
  { path: "/solutions", name: "solutions", component: SolutionsLazyView },
  { path: "/solutions/:attemptId", name: "solution-attempt", component: SolutionAttemptLazyView },
  { path: "/errors", name: "errors", component: ErrorNotebookLazyView },
  { path: "/errors/:attemptId", name: "error-attempt", component: ErrorAttemptLazyView },
  { path: "/day/:date", name: "day-review", component: DayReviewLazyView },
  { path: "/arena", name: "arena", component: ArenaLazyView },
  { path: "/notes-pdf", name: "notes-pdf", component: NotesPdfLazyView },
  { path: "/listen", name: "listen", component: ListenLazyView },
  { path: "/help", name: "help", component: HelpLazyView },
  { path: "/settings", name: "settings", component: SettingsLazyView },
  { path: "/admin", name: "admin", component: AdminLazyView },
  { path: "/:pathMatch(.*)*", name: "not-found", component: NotFoundView },
];

const router = VueRouter.createRouter({
  history: VueRouter.createWebHashHistory(),
  routes,
});

router.beforeEach(async (to, from) => {
  if (typeof store !== "undefined" && !store.authChecked && typeof store.bootstrapApp === "function") {
    await store.bootstrapApp(false);
  }
  if (typeof store !== "undefined" && store.authChecked && !store.user && to.path === "/") {
    return true;
  }
  if (to.path === "/solutions" && to.query && to.query.attempt) {
    const q = { ...to.query };
    const aid = encodeURIComponent(String(q.attempt));
    delete q.attempt;
    return { path: `/solutions/${aid}`, query: q, replace: true };
  }
  if (to.path === "/admin" && typeof store !== "undefined" && store.user && store.user.is_admin) {
    await store.refreshAdminPinStatus();
    if (!store.adminPin.unlocked) {
      const cameFromMatched = Array.isArray(from.matched) && from.matched.length > 0 && from.path !== "/admin";
      if (cameFromMatched) {
        const ok = await store.promptAdminPinUnlock();
        if (!ok) return false;
      } else {
        // Direct URL load on #/admin renders the locked Admin gate card and prompts the PIN modal automatically
        store.promptAdminPinUnlock();
      }
    }
  }
  if (typeof store !== "undefined" && from.matched && from.matched.length > 0 && to.path !== from.path) {
    store.routeLoading = true;
  }
  return true;
});

router.afterEach(() => {
  if (typeof store !== "undefined") store.routeLoading = false;
});

router.onError(() => {
  if (typeof store !== "undefined") store.routeLoading = false;
});

