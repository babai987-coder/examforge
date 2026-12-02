/* Vue Router Configuration (Hash History) */

const routes = [
  { path: "/", name: "dashboard", component: DashboardView },
  { path: "/take-test", name: "take-test", component: TakeTestView },
  { path: "/exam/:attemptId", name: "exam-runner", component: ExamRunnerView, meta: { focusMode: true } },
  { path: "/solutions", name: "solutions", component: SolutionsView },
  { path: "/errors", name: "errors", component: ErrorNotebookView },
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

