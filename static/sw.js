/* ExamForge Offline Service Worker (App Shell + Vendor Precaching) */
const APP_VERSION = "__APP_VERSION__";
const CACHE_NAME = "examforge-v" + APP_VERSION;
const SHELL_URLS = [
  "/",
  "/manifest.json",
  "/static/vendor/fonts.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap.min.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap-icons.min.css?v=" + APP_VERSION,
  "/static/vendor/katex.min.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap.bundle.min.js?v=" + APP_VERSION,
  "/static/vendor/vue.global.prod.js?v=" + APP_VERSION,
  "/static/vendor/vue-router.global.prod.js?v=" + APP_VERSION,
  "/static/vendor/chart.umd.min.js?v=" + APP_VERSION,
  "/static/vendor/katex.min.js?v=" + APP_VERSION,
  "/static/vendor/auto-render.min.js?v=" + APP_VERSION,
  "/static/vendor/confetti.browser.min.js?v=" + APP_VERSION,
  "/static/vendor/purify.min.js?v=" + APP_VERSION,
  "/static/vendor/marked.min.js?v=" + APP_VERSION,
  "/static/vendor/highlight.min.js?v=" + APP_VERSION,
  "/static/vendor/hljs-github.min.css?v=" + APP_VERSION,
  "/static/vendor/hljs-github-dark.min.css?v=" + APP_VERSION,
  "/static/css/styles.css?v=" + APP_VERSION,
  "/static/js/api.js?v=" + APP_VERSION,
  "/static/js/localdb.js?v=" + APP_VERSION,
  "/static/js/store.js?v=" + APP_VERSION,
  "/static/components/EfModal.js?v=" + APP_VERSION,
  "/static/components/EfAsset.js?v=" + APP_VERSION,
  "/static/components/EfRich.js?v=" + APP_VERSION,
  "/static/components/FormatPanel.js?v=" + APP_VERSION,
  "/static/components/DashboardView.js?v=" + APP_VERSION,
  "/static/components/TakeTestView.js?v=" + APP_VERSION,
  "/static/components/ExamRunnerView.js?v=" + APP_VERSION,
  "/static/components/SolutionsView.js?v=" + APP_VERSION,
  "/static/components/ErrorNotebookView.js?v=" + APP_VERSION,
  "/static/components/HelpView.js?v=" + APP_VERSION,
  "/static/components/SettingsView.js?v=" + APP_VERSION,
  "/static/components/NotFoundView.js?v=" + APP_VERSION,
  "/static/components/AdminView.js?v=" + APP_VERSION,
  "/static/js/notes_pipeline.js?v=" + APP_VERSION,
  "/static/components/NotesPdfView.js?v=" + APP_VERSION,
  "/static/js/router.js?v=" + APP_VERSION,
  "/static/js/app.js?v=" + APP_VERSION
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)).catch(() => {})
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.url.startsWith("blob:")) {
    return;
  }
  const url = new URL(event.request.url);
  // NEVER cache /api/, /uploads/, or blob URLs
  if (
    event.request.method !== "GET" ||
    url.protocol === "blob:" ||
    url.origin !== self.location.origin ||
    url.pathname.startsWith("/api/") ||
    url.pathname.startsWith("/uploads/")
  ) {
    return;
  }
  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request)
        .then((res) => {
          if (res && res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match("/"));
    })
  );
});
