/* Reactive Global Store for ExamForge (Vue 3) */

const store = Vue.reactive({
  user: null,
  authChecked: false,
  installPrompt: null,
  hostingStatus: null,
  hostingToastShown: false,
  quotaModalOpen: false,
  quotaModalMessage: "",
  theme: localStorage.getItem("ef_theme") || "system",
  accent: localStorage.getItem("ef_accent") || "indigo",
  settings: {
    marks_correct: "4",
    marks_negative: "0",
    marks_by_type: "{}",
    default_submit_unlock_minutes: "10",
    timer_sound: "true",
    shuffle_questions: "false",
    shuffle_options: "false",
    partial_blanks: "false",
    daily_goal_questions: "30",
  },
  streakDays: 0,
  toasts: [],
  pomodoro: {
    totalSeconds: 25 * 60,
    secondsLeft: 25 * 60,
    running: false,
    _interval: null,
  },

  get effectiveTheme() {
    if (this.theme === "system") {
      return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
    }
    return this.theme;
  },

  get adminReminderActive() {
    if (!this.user || !this.user.is_admin || !this.hostingStatus) return false;
    const h = this.hostingStatus;
    return ["soon", "urgent", "overdue"].includes(h.state) || h.backup_state === "due";
  },

  get pomodoroFormatted() {
    const m = String(Math.floor(this.pomodoro.secondsLeft / 60)).padStart(2, "0");
    const s = String(this.pomodoro.secondsLeft % 60).padStart(2, "0");
    return `${m}:${s}`;
  },

  applyTheme(animate = false) {
    const root = document.documentElement;
    if (animate && root && root.classList) {
      root.classList.add("theme-transition");
      clearTimeout(this._themeTimer);
      this._themeTimer = setTimeout(() => {
        if (root.classList) root.classList.remove("theme-transition");
      }, 300);
    }
    root.setAttribute("data-bs-theme", this.effectiveTheme);
    root.setAttribute("data-accent", this.accent);
    if (typeof window !== "undefined" && typeof window.dispatchEvent === "function" && typeof CustomEvent === "function") {
      window.dispatchEvent(new CustomEvent("ef-theme-change", { detail: { theme: this.effectiveTheme, accent: this.accent } }));
    }
  },

  setTheme(mode) {
    this.theme = mode;
    localStorage.setItem("ef_theme", mode);
    this.applyTheme(true);
  },

  toggleTheme() {
    const next = this.effectiveTheme === "dark" ? "light" : "dark";
    this.setTheme(next);
    api.put("/api/settings", { theme: next }).catch(() => {});
  },

  setAccent(pal) {
    this.accent = pal;
    localStorage.setItem("ef_accent", pal);
    this.applyTheme(true);
    api.put("/api/settings", { accent: pal }).catch(() => {});
  },

  toast(message, type = "info", undoFn = null) {
    const id = Date.now() + Math.random();
    const icons = {
      success: "bi-check-circle-fill text-success",
      error: "bi-exclamation-triangle-fill text-danger",
      warning: "bi-exclamation-triangle-fill text-warning",
      info: "bi-info-circle-fill text-primary",
    };
    this.toasts.push({ id, message, type, icon: icons[type] || icons.info, undoFn });
    setTimeout(() => this.dismissToast(id), undoFn ? 7000 : 4000);
  },

  dismissToast(id) {
    const idx = this.toasts.findIndex((t) => t.id === id);
    if (idx !== -1) this.toasts.splice(idx, 1);
  },

  togglePomodoro() {
    if (this.pomodoro.running) {
      clearInterval(this.pomodoro._interval);
      this.pomodoro.running = false;
      return;
    }
    this.pomodoro.running = true;
    this.pomodoro._interval = setInterval(() => {
      if (this.pomodoro.secondsLeft > 0) {
        this.pomodoro.secondsLeft -= 1;
      } else {
        clearInterval(this.pomodoro._interval);
        this.pomodoro.running = false;
        this.toast("Pomodoro complete! Take a 5-minute break.", "success");
      }
    }, 1000);
  },

  resetPomodoro() {
    clearInterval(this.pomodoro._interval);
    this.pomodoro.running = false;
    this.pomodoro.secondsLeft = this.pomodoro.totalSeconds;
  },

  async checkAuth() {
    try {
      const res = await api.get("/api/auth/me");
      if (res.csrf_token) api.csrfToken = res.csrf_token;
      this.user = res.authenticated ? res.user : null;
    } catch (_) {
      this.user = null;
    } finally {
      this.authChecked = true;
    }
  },

  async logout() {
    try {
      await api.post("/api/auth/logout", {});
    } catch (_) {}
    this.user = null;
    this.hostingStatus = null;
    this.hostingToastShown = false;
  },

  async loadHosting(showToast = false) {
    if (!this.user || !this.user.is_admin) {
      this.hostingStatus = null;
      return null;
    }
    try {
      const h = await api.get("/api/admin/hosting");
      this.hostingStatus = h;
      if (showToast && !this.hostingToastShown) {
        const needsHosting = ["soon", "urgent", "overdue"].includes(h.state);
        const needsBackup = h.backup_state === "due";
        if (needsHosting || needsBackup) {
          this.hostingToastShown = true;
          if (h.state === "overdue") {
            this.toast("Hosting reminder: Your app may already be offline, extend now.", "error");
          } else if (h.state === "urgent") {
            this.toast("Hosting reminder: Extend your PythonAnywhere app today.", "error");
          } else if (h.state === "soon") {
            this.toast(`Hosting reminder: Extend your PythonAnywhere app within ${h.days_left} days.`, "warning");
          } else if (needsBackup) {
            this.toast(`Backup reminder: Last full backup was ${h.backup_age_days} days ago.`, "warning");
          }
        }
      }
      return h;
    } catch (_) {
      return null;
    }
  },

  async loadSettings() {
    try {
      const res = await api.get("/api/settings");
      if (res.settings) {
        Object.assign(this.settings, res.settings);
        if (!localStorage.getItem("ef_theme") && res.settings.theme) {
          this.theme = res.settings.theme;
        }
        if (!localStorage.getItem("ef_accent") && res.settings.accent) {
          this.accent = res.settings.accent;
        }
        this.applyTheme();
      }
    } catch (_) {}
  },
});

store.applyTheme();

if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
  const _efMq = window.matchMedia("(prefers-color-scheme: dark)");
  if (_efMq && typeof _efMq.addEventListener === "function") {
    _efMq.addEventListener("change", () => {
      if (store.theme === "system") {
        store.applyTheme(true);
      }
    });
  }
}

if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
  window.addEventListener("ef-quota-exceeded", () => {
    store.quotaModalMessage = "Your browser's local device storage is full (QuotaExceededError). Affected images remain safely on the server, or you can export a backup ZIP and free space under Settings -> Device storage.";
    store.quotaModalOpen = true;
  });
}

