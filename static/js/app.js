/* Root Vue 3 Application — Auth, Onboarding Tour, Search & PWA Install */

const app = Vue.createApp({
  setup() {
    const { ref, reactive, computed, watch, onMounted, nextTick } = Vue;
    const route = VueRouter.useRoute();
    const routerInst = VueRouter.useRouter();

    const searchQuery = ref("");
    const searchResults = ref([]);
    const searchOpen = ref(false);
    const searchLoading = ref(false);
    const searchInputRef = ref(null);
    const jumpDateOpen = ref(false);
    const jumpDateValue = ref(new Date().toISOString().slice(0, 10));
    const jumpDateInputRef = ref(null);
    const shortcutsModalOpen = ref(false);
    const mobileMoreOpen = ref(false);
    const pomodoroOpen = ref(false);
    const accountMenuOpen = ref(false);
    const sidebarCollapsed = ref(localStorage.getItem("ef_sidebar_collapsed") === "1");

    const userInitials = computed(() => {
      const u = String(store.user?.username || "S").trim();
      const parts = u.split(/[\s._-]+/).filter(Boolean);
      if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
      return u.slice(0, 2).toUpperCase();
    });

    function toggleSidebar() {
      sidebarCollapsed.value = !sidebarCollapsed.value;
      try { localStorage.setItem("ef_sidebar_collapsed", sidebarCollapsed.value ? "1" : "0"); } catch (_) {}
    }

    // Auth form state
    const authMode = ref("login");
    const authLoading = ref(false);
    const authError = ref("");
    const showPassword = ref(false);
    const authForm = reactive({ username: "", password: "", invite_code: "" });
    const pwForm = reactive({ current_password: "", new_password: "", confirm_password: "" });
    const pwError = ref("");

    // 4-Step Onboarding Tour state
    const onboardingStep = ref(0);
    const onboardingSteps = [
      { title: "1. Upload Any Question PDF", text: "Go to Take Test, pick 1 Hour, 2 Hour, or 3 Hour, and upload your PDF. Review and fix questions side-by-side before starting." },
      { title: "2. Take Your Timed Test", text: "Your progress autosaves every 5 seconds and the timer runs cleanly in the background until time ends." },
      { title: "3. Upload Answer Key & Solutions", text: "After the test finishes, open Answers & Solutions to upload the answer key PDF (or use the quick grid) and view explanations." },
      { title: "4. Master Mistakes in Error Analysis", text: "Every wrong or skipped question is saved automatically. Tag your mistake reason and practice only your errors with Retry Mode!" },
    ];

    let searchTimer = null;
    const isExamFocusMode = computed(() => Boolean(route.meta && route.meta.focusMode));
    const isMoreRouteActive = computed(() =>
      ["/arena", "/notes-pdf", "/listen", "/help", "/settings", "/admin"].some((prefix) => String(route.path || "").startsWith(prefix))
    );
    watch(
      () => route.fullPath,
      () => {
        mobileMoreOpen.value = false;
        pomodoroOpen.value = false;
        accountMenuOpen.value = false;
      }
    );

    async function submitAuth() {
      authError.value = "";
      authLoading.value = true;
      try {
        const endpoint = authMode.value === "register" ? "/api/auth/register" : "/api/auth/login";
        const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
        const res = await api.post(endpoint, Object.assign({}, authForm, { timezone: tz }));
        if (res.csrf_token) api.csrfToken = res.csrf_token;
        store.user = res.user;
        authForm.password = "";
        authForm.invite_code = "";
        authMode.value = "login";
        await store.bootstrapApp(true);
        store.toast(`Welcome, ${res.user.username}!`, "success");
      } catch (err) {
        authError.value = err.message;
      } finally {
        authLoading.value = false;
      }
    }

    async function submitForceChangePw() {
      pwError.value = "";
      if ((pwForm.new_password || "").length < 8) {
        pwError.value = "New password must be at least 8 characters.";
        return;
      }
      if (pwForm.new_password !== pwForm.confirm_password) {
        pwError.value = "New passwords do not match.";
        return;
      }
      try {
        const res = await api.post("/api/auth/change-password", {
          current_password: pwForm.current_password,
          new_password: pwForm.new_password,
        });
        store.user = res.user;
        pwForm.current_password = "";
        pwForm.new_password = "";
        pwForm.confirm_password = "";
        store.toast("Password updated!", "success");
      } catch (err) {
        pwError.value = err.message;
      }
    }

    async function finishOnboarding() {
      try {
        await api.post("/api/auth/onboarding-done", {});
      } catch (_) {}
      if (store.user) store.user.onboarding_done = true;
    }

    function installPwa() {
      if (!store.installPrompt) return;
      store.installPrompt.prompt();
      store.installPrompt.userChoice?.finally(() => { store.installPrompt = null; });
    }

    function onSearchInput() {
      clearTimeout(searchTimer);
      const q = searchQuery.value.trim();
      if (!q) {
        searchResults.value = [];
        return;
      }
      searchLoading.value = true;
      searchOpen.value = true;
      searchTimer = setTimeout(async () => {
        try {
          const res = await api.get(`/api/search?q=${encodeURIComponent(q)}`);
          searchResults.value = res.results || [];
        } catch (_) {
          searchResults.value = [];
        } finally {
          searchLoading.value = false;
        }
      }, 220);
    }

    function openSearchResult(item) {
      searchOpen.value = false;
      if (!item) return;
      if (item.url && String(item.url).startsWith("/")) {
        routerInst.push(item.url);
        return;
      }
      if ((item.result_type === "takeaway" || item.result_type === "day_note") && item.date) {
        routerInst.push(`/day/${item.date}`);
        return;
      }
      if (item.attempt_id) {
        routerInst.push(`/solutions/${item.attempt_id}${item.question_id ? "?q=" + item.question_id : ""}`);
        return;
      }
      routerInst.push("/solutions");
    }

    function toggleJumpDatePopover() {
      jumpDateOpen.value = !jumpDateOpen.value;
      if (jumpDateOpen.value) {
        pomodoroOpen.value = false;
        accountMenuOpen.value = false;
        nextTick(() => jumpDateInputRef.value?.focus());
      }
    }

    function pickQuickJumpDate(offsetDays) {
      const d = new Date();
      d.setDate(d.getDate() + Number(offsetDays || 0));
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, "0");
      const day = String(d.getDate()).padStart(2, "0");
      jumpDateValue.value = `${y}-${m}-${day}`;
      submitJumpDate();
    }

    function submitJumpDate() {
      const val = String(jumpDateValue.value || "").trim();
      if (!/^\d{4}-\d{2}-\d{2}$/.test(val)) return;
      jumpDateOpen.value = false;
      routerInst.push(`/day/${val}`);
    }

    let lastPrefixKey = "";
    let lastPrefixAt = 0;

    onMounted(async () => {
      await store.bootstrapApp(true);
      setTimeout(() => {
        if (window.EfVendor?.ensureScript) {
          window.EfVendor.ensureScript("/static/vendor/bootstrap.bundle.min.js").catch(() => {});
        }
      }, 120);
      window.addEventListener("beforeinstallprompt", (e) => {
        e.preventDefault();
        store.installPrompt = e;
      });
      window.addEventListener("online", () => {
        if (store.user?.id && typeof localDb !== "undefined" && typeof localDb.flushArenaOutbox === "function") {
          localDb.flushArenaOutbox(store.user.id).then((res) => {
            if (res && res.flushed > 0 && typeof CustomEvent === "function") {
              window.dispatchEvent(new CustomEvent("ef-arena-synced", { detail: res }));
            }
          }).catch(() => {});
        }
      });
      window.addEventListener("keydown", (e) => {
        if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
          if (e.key === "Escape") {
            searchOpen.value = false;
            jumpDateOpen.value = false;
            document.activeElement.blur();
          }
          return;
        }
        const keyLow = String(e.key || "").toLowerCase();
        const nowTs = Date.now();
        if (!e.ctrlKey && !e.metaKey && !e.altKey && lastPrefixKey === "g" && nowTs - lastPrefixAt < 1500 && keyLow === "d") {
          e.preventDefault();
          lastPrefixKey = "";
          lastPrefixAt = 0;
          jumpDateOpen.value = true;
          pomodoroOpen.value = false;
          accountMenuOpen.value = false;
          nextTick(() => jumpDateInputRef.value?.focus());
          return;
        }
        if (!e.ctrlKey && !e.metaKey && !e.altKey && keyLow === "g") {
          lastPrefixKey = "g";
          lastPrefixAt = nowTs;
          return;
        }
        lastPrefixKey = "";
        if (e.key === "?") {
          e.preventDefault();
          shortcutsModalOpen.value = !shortcutsModalOpen.value;
        } else if (e.key === "/") {
          e.preventDefault();
          searchInputRef.value?.focus();
        } else if (e.key === "Escape") {
          shortcutsModalOpen.value = false;
          searchOpen.value = false;
          jumpDateOpen.value = false;
          mobileMoreOpen.value = false;
          pomodoroOpen.value = false;
          accountMenuOpen.value = false;
        }
      });
    });

    return {
      store,
      isExamFocusMode,
      authMode,
      authLoading,
      authError,
      showPassword,
      authForm,
      submitAuth,
      pwForm,
      pwError,
      submitForceChangePw,
      onboardingStep,
      onboardingSteps,
      finishOnboarding,
      installPwa,
      searchQuery,
      searchResults,
      searchOpen,
      searchLoading,
      searchInputRef,
      jumpDateOpen,
      jumpDateValue,
      jumpDateInputRef,
      toggleJumpDatePopover,
      pickQuickJumpDate,
      submitJumpDate,
      shortcutsModalOpen,
      mobileMoreOpen,
      pomodoroOpen,
      accountMenuOpen,
      sidebarCollapsed,
      userInitials,
      toggleSidebar,
      isMoreRouteActive,
      onSearchInput,
      openSearchResult,
    };
  },
});

app.component("ef-modal", EfModal);
app.component("ef-pin-modal", EfPinModal);
app.component("ef-asset", EfAsset);
app.component("ef-rich", EfRich);
if (typeof EfUi !== "undefined") {
  app.component("ef-page-header", EfUi.EfPageHeader);
  app.component("ef-section-card", EfUi.EfSectionCard);
  app.component("ef-stat-chip", EfUi.EfStatChip);
  app.component("ef-segmented", EfUi.EfSegmented);
  app.component("ef-filter-chip", EfUi.EfFilterChip);
  app.component("ef-chip", EfUi.EfChip);
  app.component("ef-empty-state", EfUi.EfEmptyState);
  app.component("ef-disclosure", EfUi.EfDisclosure);
  app.component("ef-sheet", EfUi.EfSheet);
  app.component("ef-progress-ring", EfUi.EfProgressRing);
  app.component("ef-tabs", EfUi.EfTabs);
  app.component("ef-date-pick", EfUi.EfDatePick);
  app.component("ef-file-pick", EfUi.EfFilePick);
  app.component("ef-icon-btn", EfUi.EfIconButton);
  app.component("ef-skeleton", EfUi.EfSkeleton);
}
app.component("format-panel", Vue.defineAsyncComponent(() => EfVendor.ensureComponent("/static/components/FormatPanel.js", "FormatPanel")));
app.component("not-found-view", NotFoundView);
app.use(router);
app.mount("#app");
