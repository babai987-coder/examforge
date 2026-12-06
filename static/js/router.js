/* Vue Router Configuration (Hash History) */

function loadLazyScript(src) {
  if (!loadLazyScript._cache) loadLazyScript._cache = new Map();
  if (loadLazyScript._cache.has(src)) return loadLazyScript._cache.get(src);
  const promise = new Promise((resolve, reject) => {
    const sc = document.createElement("script");
    sc.src = src;
    sc.async = true;
    sc.onload = () => resolve();
    sc.onerror = () => reject(new Error(`Failed to load module: ${src}`));
    document.head.appendChild(sc);
  });
  loadLazyScript._cache.set(src, promise);
  return promise;
}

const NotesPdfLazyView = () => {
  const routerTag = document.querySelector('script[src*="router.js"]');
  const verMatch = (routerTag?.src || "").match(/\?v=([^&]+)/);
  const qs = verMatch ? `?v=${encodeURIComponent(verMatch[1])}` : "";
  return loadLazyScript(`/static/js/notes_pipeline.js${qs}`)
    .then(() => loadLazyScript(`/static/components/NotesPdfView.js${qs}`))
    .then(() => window.NotesPdfView);
};

const routes = [
  { path: "/", name: "dashboard", component: DashboardView },
  { path: "/take-test", name: "take-test", component: TakeTestView },
  { path: "/exam/:attemptId", name: "exam-runner", component: ExamRunnerView, meta: { focusMode: true } },
  { path: "/solutions", name: "solutions", component: SolutionsView },
  { path: "/errors", name: "errors", component: ErrorNotebookView },
  { path: "/notes-pdf", name: "notes-pdf", component: NotesPdfLazyView },
  { path: "/help", name: "help", component: HelpView },
  { path: "/settings", name: "settings", component: SettingsView },
  { path: "/admin", name: "admin", component: AdminView },
  { path: "/:pathMatch(.*)*", name: "not-found", component: NotFoundView },
];

const router = VueRouter.createRouter({
  history: VueRouter.createWebHashHistory(),
  routes,
});

router.beforeEach(async (to, from) => {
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
  return true;
});

