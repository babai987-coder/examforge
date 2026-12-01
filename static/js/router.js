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

