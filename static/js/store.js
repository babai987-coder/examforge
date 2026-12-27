/* Reactive Global Store for ExamForge (Vue 3) */

const store = Vue.reactive({
  user: null,
  authChecked: false,
  routeLoading: false,
  installPrompt: null,
  hostingStatus: null,
  hostingReminder: null,
  hostingToastShown: false,
  adminPin: {
    checked: false,
    pinSet: false,
    unlocked: false,
    unlockExpiresIn: 0,
    lockedOutFor: 0,
    modalOpen: false,
    error: "",
    _resolvers: [],
    _expiresTimer: null,
    _lockoutTimer: null,
  },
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

  resumeAttempt: null,
  counts: { exams: 0, attempts: 0, unresolved_errors: 0 },
  arenaSummary: { today_done: 0, today_total: 0, streak: 0, active_timer: null },
  targetCountdown: null,
  appConfig: null,
  _lastUserId: null,

  async bootstrapApp(showHostingToast = false) {
    try {
      let res = null;
      if (typeof window !== "undefined" && window.__efBootstrapPromise) {
        const p = window.__efBootstrapPromise;
        window.__efBootstrapPromise = null;
        res = await p;
      }
      if (!res || typeof res.authenticated !== "boolean") {
        res = await api.get("/api/bootstrap");
      }
      if (res.csrf_token) api.csrfToken = res.csrf_token;
      if (res.config) this.appConfig = res.config;
      const nextUid = res.authenticated && res.user ? res.user.id : null;
      if (this._lastUserId && this._lastUserId !== nextUid && typeof localDb !== "undefined" && localDb.clearSwrCache) {
        localDb.clearSwrCache(this._lastUserId).catch(() => {});
      }
      this._lastUserId = nextUid;
      this.user = res.authenticated ? res.user : null;
      if (!this.user) {
        this.resumeAttempt = null;
        this.counts = { exams: 0, attempts: 0, unresolved_errors: 0 };
        this.arenaSummary = { today_done: 0, today_total: 0, streak: 0, active_timer: null };
        this.targetCountdown = null;
        return res;
      }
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
      this.resumeAttempt = res.resume_attempt || null;
      if (res.counts) this.counts = res.counts;
      if (res.arena) this.arenaSummary = res.arena;
      this.targetCountdown = res.target_countdown || null;
      if (res.user.is_admin) {
        if (res.admin_pin) this.applyAdminUnlockState(res.admin_pin);
        if (res.hosting_reminder) {
          const rem = Object.assign({ _reminderOnly: !this.adminPin.unlocked }, res.hosting_reminder);
          this.hostingReminder = rem;
          this.hostingStatus = rem;
          if (showHostingToast && !this.hostingToastShown) {
            const h = res.hosting_reminder;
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
        }
      }
      return res;
    } catch (_) {
      await this.checkAuth();
      if (this.user) {
        await this.loadSettings();
        await this.loadHosting(showHostingToast);
      }
      return null;
    } finally {
      this.authChecked = true;
    }
  },

  async logout() {
    const prevUid = this.user?.id;
    try {
      await api.post("/api/auth/logout", {});
    } catch (_) {}
    if (prevUid && typeof localDb !== "undefined" && localDb.clearSwrCache) {
      localDb.clearSwrCache(prevUid).catch(() => {});
    }
    this.user = null;
    this._lastUserId = null;
    this.resumeAttempt = null;
    this.counts = { exams: 0, attempts: 0, unresolved_errors: 0 };
    this.arenaSummary = { today_done: 0, today_total: 0, streak: 0, active_timer: null };
    this.targetCountdown = null;
    this.hostingStatus = null;
    this.hostingReminder = null;
    this.hostingToastShown = false;
    this._resetAdminPinState();
  },

  _emitAdminLocked() {
    if (typeof window !== "undefined" && typeof window.dispatchEvent === "function" && typeof CustomEvent === "function") {
      window.dispatchEvent(new CustomEvent("ef-admin-locked"));
    }
  },

  _clearAdminPinTimers() {
    if (this.adminPin._expiresTimer) {
      clearInterval(this.adminPin._expiresTimer);
      this.adminPin._expiresTimer = null;
    }
    if (this.adminPin._lockoutTimer) {
      clearInterval(this.adminPin._lockoutTimer);
      this.adminPin._lockoutTimer = null;
    }
  },

  _resetAdminPinState() {
    this._clearAdminPinTimers();
    this.adminPin.checked = false;
    this.adminPin.pinSet = false;
    this.adminPin.unlocked = false;
    this.adminPin.unlockExpiresIn = 0;
    this.adminPin.lockedOutFor = 0;
    this.adminPin.modalOpen = false;
    this.adminPin.error = "";
    this.closeAdminPinModal(false);
  },

  _startUnlockCountdown() {
    if (this.adminPin._expiresTimer) {
      clearInterval(this.adminPin._expiresTimer);
      this.adminPin._expiresTimer = null;
    }
    if (this.adminPin.unlocked && this.adminPin.unlockExpiresIn > 0) {
      this.adminPin._expiresTimer = setInterval(() => {
        if (this.adminPin.unlockExpiresIn > 1) {
          this.adminPin.unlockExpiresIn -= 1;
        } else {
          this.adminPin.unlockExpiresIn = 0;
          this.adminPin.unlocked = false;
          clearInterval(this.adminPin._expiresTimer);
          this.adminPin._expiresTimer = null;
          this._emitAdminLocked();
        }
      }, 1000);
    }
  },

  setAdminLockoutCountdown(seconds) {
    if (this.adminPin._lockoutTimer) {
      clearInterval(this.adminPin._lockoutTimer);
      this.adminPin._lockoutTimer = null;
    }
    this.adminPin.lockedOutFor = Math.max(0, Number(seconds || 0));
    if (this.adminPin.lockedOutFor > 0) {
      this.adminPin._lockoutTimer = setInterval(() => {
        if (this.adminPin.lockedOutFor > 1) {
          this.adminPin.lockedOutFor -= 1;
        } else {
          this.adminPin.lockedOutFor = 0;
          clearInterval(this.adminPin._lockoutTimer);
          this.adminPin._lockoutTimer = null;
        }
      }, 1000);
    }
  },

  applyAdminUnlockState(res) {
    if (!res) return;
    this.adminPin.checked = true;
    this.adminPin.pinSet = Boolean(res.pin_set);
    const wasUnlocked = this.adminPin.unlocked;
    this.adminPin.unlocked = Boolean(res.unlocked);
    this.adminPin.unlockExpiresIn = Number(res.unlock_expires_in || 0);
    this.adminPin.error = "";
    this._startUnlockCountdown();
    this.setAdminLockoutCountdown(res.locked_out_for || 0);
    if (wasUnlocked && !this.adminPin.unlocked) {
      this._emitAdminLocked();
    }
  },

  handleAdminLockedResponse(data) {
    this.adminPin.unlocked = false;
    this.adminPin.unlockExpiresIn = 0;
    if (data && typeof data.pin_set === "boolean") {
      this.adminPin.pinSet = data.pin_set;
    }
    this._startUnlockCountdown();
    this._emitAdminLocked();
  },

  async refreshAdminPinStatus() {
    if (!this.user || !this.user.is_admin) {
      this._resetAdminPinState();
      return null;
    }
    try {
      const res = await api.get("/api/admin/pin/status");
      this.applyAdminUnlockState(res);
      return res;
    } catch (_) {
      return null;
    }
  },

  promptAdminPinUnlock() {
    return new Promise((resolve) => {
      this.adminPin._resolvers.push(resolve);
      this.adminPin.error = "";
      this.refreshAdminPinStatus().finally(() => {
        if (this.adminPin.unlocked) {
          this.closeAdminPinModal(true);
        } else {
          this.adminPin.modalOpen = true;
        }
      });
    });
  },

  closeAdminPinModal(success) {
    this.adminPin.modalOpen = false;
    const pending = this.adminPin._resolvers.splice(0, this.adminPin._resolvers.length);
    for (const r of pending) {
      try {
        r(Boolean(success));
      } catch (_) {}
    }
  },

  async lockAdmin() {
    try {
      await api.post("/api/admin/pin/lock", {});
    } catch (_) {}
    this.adminPin.unlocked = false;
    this.adminPin.unlockExpiresIn = 0;
    this._startUnlockCountdown();
    this.hostingStatus = null;
    this._emitAdminLocked();
    await this.loadHosting(false);
    this.toast("Admin console locked.", "info");
  },

  async loadHosting(showToast = false) {
    if (!this.user || !this.user.is_admin) {
      this.hostingStatus = null;
      this.hostingReminder = null;
      return null;
    }
    try {
      await this.refreshAdminPinStatus();
      const h = this.adminPin.unlocked
        ? await api.get("/api/admin/hosting")
        : Object.assign({ _reminderOnly: true }, await api.get("/api/admin/hosting/reminder"));
      if (!this.adminPin.unlocked) {
        this.hostingReminder = h;
      }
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

