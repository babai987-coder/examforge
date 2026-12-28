/* ExamForge Offline Service Worker (App Shell + Vendor Precaching) */
const APP_VERSION = "__APP_VERSION__";
const CACHE_NAME = "examforge-v" + APP_VERSION;
const SHELL_URLS = [
  "/",
  "/manifest.json",
  "/static/vendor/fonts.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap.min.css?v=" + APP_VERSION,
  "/static/vendor/bootstrap-icons.min.css?v=" + APP_VERSION,
  "/static/vendor/vue.global.prod.js?v=" + APP_VERSION,
  "/static/vendor/vue-router.global.prod.js?v=" + APP_VERSION,
  "/static/css/styles.css?v=" + APP_VERSION,
  "/static/components/EfRich.js?v=" + APP_VERSION,
  "/static/components/EfSolutionQuestionCard.js?v=" + APP_VERSION,
  "/static/components/SolutionAttemptView.js?v=" + APP_VERSION,
  "/static/components/EfErrorQuestionCard.js?v=" + APP_VERSION,
  "/static/components/ErrorAttemptView.js?v=" + APP_VERSION,
  "/static/components/DayReviewView.js?v=" + APP_VERSION,
  "/static/js/notes_pipeline.js?v=" + APP_VERSION,
  "/static/components/NotesPdfView.js?v=" + APP_VERSION,
  "/static/js/speech_pipeline.js?v=" + APP_VERSION,
  "/static/js/voice_catalog.js?v=" + APP_VERSION,
  "/static/js/tts_engine.js?v=" + APP_VERSION,
  "/static/components/ListenView.js?v=" + APP_VERSION,
  "/static/components/ArenaView.js?v=" + APP_VERSION,
  "/static/components/ArenaManifestTab.js?v=" + APP_VERSION,
  "/static/dist/app-shell.bundle.js?v=" + APP_VERSION
];

self.addEventListener("install", (event) => {
  self.skipWaiting();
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
  // Network-first for HTML navigations so version updates apply immediately without hard refresh
  if (event.request.mode === "navigate" || url.pathname === "/" || url.pathname === "/manifest.json") {
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          if (res && res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, clone)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match(event.request).then((c) => c || caches.match("/")))
    );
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
