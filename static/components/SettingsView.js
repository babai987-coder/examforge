/* Settings, Storage Quota, Diagnostics, Backup & Admin Panel */

const SettingsView = {
  template: `
    <div>
      <div class="mb-4">
        <h2 class="mb-1">Settings &amp; Data</h2>
        <p class="text-muted mb-0">Customize your study environment, view storage usage, and manage local backups.</p>
      </div>

      <div class="row g-4">
        <div class="col-lg-7">
          <div class="ef-card">
            <h5 class="mb-3">Preferences</h5>
            <div class="row g-3">
              <div class="col-md-6">
                <label for="setTheme" class="form-label small fw-semibold">Theme</label>
                <select id="setTheme" class="form-select" v-model="form.theme" @change="store.setTheme(form.theme)">
                  <option value="system">System Preference</option>
                  <option value="light">Light Mode</option>
                  <option value="dark">Low-Glare Dark Mode</option>
                </select>
              </div>
              <div class="col-md-6">
                <label for="setAccent" class="form-label small fw-semibold">Accent Palette</label>
                <select id="setAccent" class="form-select" v-model="form.accent" @change="store.setAccent(form.accent)">
                  <option value="indigo">Indigo</option>
                  <option value="emerald">Emerald</option>
                  <option value="purple">Purple</option>
                  <option value="amber">Amber</option>
                </select>
              </div>
              <div class="col-md-4">
                <label for="setMarksPos" class="form-label small fw-semibold">Default Marks (+)</label>
                <input id="setMarksPos" type="number" step="0.5" class="form-control" v-model="form.marks_correct" />
              </div>
              <div class="col-md-4">
                <label for="setMarksNeg" class="form-label small fw-semibold">Default Negative (-)</label>
                <input id="setMarksNeg" type="number" step="0.25" class="form-control" v-model="form.marks_negative" />
              </div>
              <div class="col-md-4">
                <label for="setDailyGoal" class="form-label small fw-semibold">Daily Goal (Questions)</label>
                <input id="setDailyGoal" type="number" class="form-control" v-model="form.daily_goal_questions" />
              </div>
              <div class="col-md-6">
                <label for="setTimezone" class="form-label small fw-semibold">Timezone</label>
                <select id="setTimezone" class="form-select" v-model="form.timezone">
                  <option v-for="tz in timezones" :key="tz" :value="tz">{{ tz }}</option>
                </select>
              </div>
              <div class="col-12 d-flex flex-wrap gap-4 pt-2">
                <div class="form-check form-switch">
                  <input class="form-check-input" type="checkbox" id="sndSwitch" v-model="timerSoundBool" />
                  <label class="form-check-label" for="sndSwitch">Timer Sound</label>
                </div>
                <div class="form-check form-switch">
                  <input class="form-check-input" type="checkbox" id="shufQSet" v-model="shuffleQBool" />
                  <label class="form-check-label" for="shufQSet">Shuffle Questions by Default</label>
                </div>
                <div class="form-check form-switch">
                  <input class="form-check-input" type="checkbox" id="shufOSet" v-model="shuffleOBool" />
                  <label class="form-check-label" for="shufOSet">Shuffle Options by Default</label>
                </div>
              </div>
            </div>
            <div class="mt-4">
              <button class="btn btn-ef-primary" @click="saveSettings">Save Settings</button>
            </div>
          </div>

          <!-- Administration Shortcut (Admin Only) -->
          <div class="ef-card mt-4" v-if="store.user?.is_admin">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-3">
              <div>
                <h5 class="mb-1"><i class="bi bi-shield-lock me-2" aria-hidden="true"></i>Administration</h5>
                <p class="text-muted small mb-0">Manage user accounts, invite codes, PythonAnywhere hosting reminders, backups, and storage.</p>
              </div>
              <router-link to="/admin" class="btn btn-ef-primary btn-sm">
                Go to Admin <i class="bi bi-arrow-right ms-1" aria-hidden="true"></i>
              </router-link>
            </div>
          </div>
        </div>

        <div class="col-lg-5">
          <!-- Storage Quota Card -->
          <div class="ef-card mb-4" v-if="store.user">
            <h5 class="mb-2"><i class="bi bi-hdd me-2"></i>Your Storage</h5>
            <div class="small text-muted mb-2">
              {{ formatMb(store.user.storage_bytes) }} MB used of {{ formatMb(store.user.storage_limit_bytes) }} MB
            </div>
            <div class="progress" style="height: 8px;">
              <div class="progress-bar" :style="{ width: storagePct + '%', background: 'var(--ef-accent)' }"></div>
            </div>
          </div>

          <!-- Change Password Card -->
          <div class="ef-card mb-4">
            <h5 class="mb-2"><i class="bi bi-key me-2"></i>Change Password</h5>
            <form @submit.prevent="changePw" class="d-flex flex-column gap-2">
              <input type="password" class="form-control form-control-sm" v-model="pwForm.current_password" required placeholder="Current password" />
              <input type="password" class="form-control form-control-sm" v-model="pwForm.new_password" required minlength="8" placeholder="New password (min 8 chars)" />
              <button type="submit" class="btn btn-outline-primary btn-sm">Update Password</button>
            </form>
          </div>

          <div class="ef-card">
            <h5 class="mb-2">Backup &amp; Restore</h5>
            <p class="text-muted small mb-3">Export all your exams, questions, attempts, images, and error notebook to a ZIP archive, or restore from a backup.</p>
            <div class="d-flex flex-column gap-2">
              <button class="btn btn-outline-primary" @click="exportBackup">
                <i class="bi bi-download me-2"></i>Export My Data (ZIP)
              </button>
              <label class="btn btn-outline-secondary mb-0">
                <i class="bi bi-upload me-2"></i>Import Backup (ZIP / JSON)
                <input type="file" accept=".zip,.json,application/zip,application/json" class="d-none" @change="importBackup" />
              </label>
              <button class="btn btn-outline-warning btn-sm mt-2" @click="removeDemoData">
                <i class="bi bi-eraser me-2"></i>Remove Demo Data
              </button>
            </div>
          </div>

          <!-- Diagnostics Card -->
          <div class="ef-card mt-4" v-if="diagnostics">
            <div class="d-flex justify-content-between align-items-center mb-2">
              <h5 class="mb-0"><i class="bi bi-activity me-2"></i>Diagnostics</h5>
              <span class="badge ef-badge-accent">v{{ diagnostics.version }}</span>
            </div>
            <div class="small text-muted d-flex flex-column gap-1">
              <div><strong>Total PDF Parses:</strong> {{ diagnostics.total_parses }} ({{ diagnostics.cache_hits }} cache hits)</div>
              <div v-if="diagnostics.last_filename">
                <strong>Last Parse:</strong> {{ diagnostics.last_filename }} — {{ diagnostics.last_parse_report?.summary_banner || 'OK' }}
              </div>
              <div>
                <strong>Daily SQLite Backup:</strong>
                {{ diagnostics.backup?.latest_backup || 'Pending' }} ({{ diagnostics.backup?.backup_count || 0 }} stored, {{ diagnostics.backup?.retention_days || 7 }}d retention)
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted } = Vue;
    const diagnostics = ref(null);
    const pwForm = reactive({ current_password: "", new_password: "" });

    const form = reactive({
      theme: store.theme,
      accent: store.accent,
      timezone: store.settings.timezone || store.user?.timezone || "UTC",
      marks_correct: store.settings.marks_correct || "4",
      marks_negative: store.settings.marks_negative || "0",
      daily_goal_questions: store.settings.daily_goal_questions || "30",
      timer_sound: store.settings.timer_sound || "true",
      shuffle_questions: store.settings.shuffle_questions || "false",
      shuffle_options: store.settings.shuffle_options || "false",
    });

    const localTz = (typeof Intl !== "undefined" && Intl.DateTimeFormat().resolvedOptions().timeZone) || "UTC";
    const timezones = Array.from(new Set([
      "UTC",
      localTz,
      "Asia/Kolkata",
      "America/New_York",
      "America/Chicago",
      "America/Los_Angeles",
      "Europe/London",
      "Europe/Berlin",
      "Asia/Tokyo",
      "Australia/Sydney",
    ]));

    const timerSoundBool = computed({
      get: () => form.timer_sound === "true",
      set: (v) => { form.timer_sound = v ? "true" : "false"; },
    });
    const shuffleQBool = computed({
      get: () => form.shuffle_questions === "true",
      set: (v) => { form.shuffle_questions = v ? "true" : "false"; },
    });
    const shuffleOBool = computed({
      get: () => form.shuffle_options === "true",
      set: (v) => { form.shuffle_options = v ? "true" : "false"; },
    });

    const storagePct = computed(() => {
      if (!store.user || !store.user.storage_limit_bytes) return 0;
      return Math.min(100, Math.round((store.user.storage_bytes / store.user.storage_limit_bytes) * 100));
    });

    function formatMb(bytes) {
      return ((bytes || 0) / (1024 * 1024)).toFixed(1);
    }

    async function saveSettings() {
      try {
        await api.put("/api/settings", form);
        Object.assign(store.settings, form);
        store.toast("Settings saved!", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function changePw() {
      try {
        await api.post("/api/auth/change-password", pwForm);
        pwForm.current_password = "";
        pwForm.new_password = "";
        store.toast("Password updated!", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function exportBackup() {
      try {
        const res = await fetch("/api/backup/export");
        if (!res.ok) throw new Error("Backup download failed.");
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `examforge-backup-${new Date().toISOString().slice(0, 10)}.zip`;
        a.click();
        URL.revokeObjectURL(url);
        store.toast("ZIP backup downloaded.", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function importBackup(e) {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        let res;
        if (f.name.toLowerCase().endsWith(".zip")) {
          const fd = new FormData();
          fd.append("file", f);
          res = await api.upload("/api/backup/import", fd);
        } else {
          const parsed = JSON.parse(await f.text());
          res = await api.post("/api/backup/import", parsed);
        }
        store.toast(`Restored ${res.imported_exams} exam(s) from backup.`, "success");
      } catch (err) {
        store.toast("Backup restore failed: " + err.message, "error");
      }
      e.target.value = "";
    }

    async function removeDemoData() {
      try {
        const res = await api.post("/api/exams/remove-demo", {});
        store.toast(`Removed ${res.removed} demo exam(s).`, "info");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    onMounted(async () => {
      await store.loadSettings();
      Object.assign(form, store.settings, { theme: store.theme, accent: store.accent });
      try {
        diagnostics.value = await api.get("/api/diagnostics");
      } catch (_) {}
    });

    return {
      store,
      form,
      timezones,
      diagnostics,
      storagePct,
      formatMb,
      timerSoundBool,
      shuffleQBool,
      shuffleOBool,
      saveSettings,
      changePw,
      pwForm,
      exportBackup,
      importBackup,
      removeDemoData,
    };
  },
};
