/* Settings, Storage Quota, Diagnostics, Backup & Admin Panel */

const SettingsView = {
  template: `
    <div>
      <ef-page-header
        title="Settings & Data"
        description="Customize your study theme, scoring defaults, device storage, and local backups."
        help-tip="Theme, accent, and scoring preferences sync with your account, while offline images and backups stay privately on this device."
      />

      <div class="row g-4">
        <div class="col-lg-7 d-flex flex-column gap-3">
          <ef-section-card title="Appearance & Environment" description="Choose your glare-free theme, accent palette, and local timezone.">
            <div class="row g-3">
              <div class="col-md-4">
                <label for="setTheme" class="form-label small fw-semibold">Theme</label>
                <select id="setTheme" class="form-select ef-touch-target" v-model="form.theme" @change="store.setTheme(form.theme)">
                  <option value="system">System Preference</option>
                  <option value="light">Light Mode</option>
                  <option value="dark">Low-Glare Dark Mode</option>
                </select>
              </div>
              <div class="col-md-4">
                <label for="setAccent" class="form-label small fw-semibold">Accent Palette</label>
                <select id="setAccent" class="form-select ef-touch-target" v-model="form.accent" @change="store.setAccent(form.accent)">
                  <option value="indigo">Indigo</option>
                  <option value="emerald">Emerald</option>
                  <option value="purple">Purple</option>
                  <option value="amber">Amber</option>
                </select>
              </div>
              <div class="col-md-4">
                <label for="setTimezone" class="form-label small fw-semibold">Timezone</label>
                <select id="setTimezone" class="form-select ef-touch-target" v-model="form.timezone">
                  <option v-for="tz in timezones" :key="tz" :value="tz">{{ tz }}</option>
                </select>
              </div>
            </div>
          </ef-section-card>

          <ef-section-card title="Scoring & Goal Defaults" description="Default marking scheme and daily question goal for new papers.">
            <div class="row g-3">
              <div class="col-md-4">
                <label for="setMarksPos" class="form-label small fw-semibold">Default Marks (+)</label>
                <input id="setMarksPos" type="number" step="0.5" class="form-control ef-touch-target" v-model="form.marks_correct" />
              </div>
              <div class="col-md-4">
                <label for="setMarksNeg" class="form-label small fw-semibold">Default Negative (-)</label>
                <input id="setMarksNeg" type="number" step="0.25" class="form-control ef-touch-target" v-model="form.marks_negative" />
              </div>
              <div class="col-md-4">
                <label for="setDailyGoal" class="form-label small fw-semibold">Daily Goal (Questions)</label>
                <input id="setDailyGoal" type="number" class="form-control ef-touch-target" v-model="form.daily_goal_questions" />
              </div>
              <div class="col-md-6">
                <label for="setSubmitUnlock" class="form-label small fw-semibold">Default Submit Unlock Window (min)</label>
                <input id="setSubmitUnlock" type="number" min="0" max="600" class="form-control ef-touch-target" v-model="form.default_submit_unlock_minutes" />
                <div class="form-text">Minutes before timer end when Submit unlocks (0 = always unlocked).</div>
              </div>
            </div>
          </ef-section-card>

          <ef-section-card title="Per-Type Marks & Study Options" description="Optional overrides for typed questions plus audio & shuffling.">
            <div class="p-3 rounded-3 border bg-body-tertiary mb-3">
              <div class="small fw-semibold mb-2">Default Marks by Question Type (Optional)</div>
              <div class="row g-2 align-items-center small">
                <div class="col-6 col-md-3">
                  <label for="setTitaPos" class="form-label mb-1">TITA (+)</label>
                  <input id="setTitaPos" type="number" step="0.5" min="0" class="form-control form-control-sm ef-touch-target" v-model="typeMarks.tita.correct" placeholder="Default" />
                </div>
                <div class="col-6 col-md-3">
                  <label for="setTitaNeg" class="form-label mb-1">TITA (-)</label>
                  <input id="setTitaNeg" type="number" step="0.25" min="0" class="form-control form-control-sm ef-touch-target" v-model="typeMarks.tita.negative" placeholder="0" />
                </div>
                <div class="col-6 col-md-3">
                  <label for="setFillPos" class="form-label mb-1">Fill Blank (+)</label>
                  <input id="setFillPos" type="number" step="0.5" min="0" class="form-control form-control-sm ef-touch-target" v-model="typeMarks.fill_blank.correct" placeholder="Default" />
                </div>
                <div class="col-6 col-md-3">
                  <label for="setFillNeg" class="form-label mb-1">Fill Blank (-)</label>
                  <input id="setFillNeg" type="number" step="0.25" min="0" class="form-control form-control-sm ef-touch-target" v-model="typeMarks.fill_blank.negative" placeholder="0" />
                </div>
              </div>
            </div>
            <div class="d-flex flex-wrap gap-4 pt-1">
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
              <div class="form-check form-switch">
                <input class="form-check-input" type="checkbox" id="partialBlanksSet" v-model="partialBlanksBool" />
                <label class="form-check-label" for="partialBlanksSet">Award Partial Marks on Multi-Blank Questions</label>
              </div>
            </div>
            <div class="mt-4">
              <button type="button" class="btn btn-ef-primary ef-touch-target" @click="saveSettings">Save Settings</button>
            </div>
          </ef-section-card>

          <!-- Device Storage Card (IndexedDB) -->
          <div id="deviceStorageCard" class="ef-card mt-4" v-if="store.user">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
              <h2 class="h5 mb-0"><i class="bi bi-device-ssd me-2" aria-hidden="true"></i>Device storage</h2>
              <span class="badge" :class="deviceEstimate.persisted ? 'bg-success' : 'bg-secondary'">
                {{ deviceEstimate.persisted ? 'Persistent' : 'Best-effort' }}
              </span>
            </div>

            <div v-if="!safariNoticeDismissed" class="alert alert-info py-2 px-3 small d-flex justify-content-between align-items-start gap-2 mb-3">
              <div>
                <strong>Browser Storage Notice:</strong> Safari may evict script-writable storage after 7 days without interaction. Images stored only on this device are not kept in Private Browsing mode and are removed if you clear browser site data. Export a ZIP backup to keep a safe copy.
              </div>
              <button type="button" class="btn btn-ef-primary btn-sm text-nowrap" @click="dismissSafariNotice">Got it</button>
            </div>

            <div v-if="deviceEstimate.pct >= 80" class="alert alert-warning py-2 px-3 small mb-3">
              <i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>
              <strong>Device storage is {{ deviceEstimate.pct }}% full (over 80%).</strong> Delete old exam images or export a backup ZIP.
            </div>

            <div class="small text-muted mb-2 d-flex flex-wrap justify-content-between gap-2">
              <span>
                Browser usage: <strong>{{ formatMb(deviceEstimate.usage) }} MB</strong>
                <template v-if="deviceEstimate.quota > 0"> of {{ formatMb(deviceEstimate.quota) }} MB ({{ deviceEstimate.pct }}%)</template>
              </span>
              <span>ExamForge assets: <strong>{{ deviceSummary.totalCount }}</strong> ({{ formatMb(deviceSummary.totalBytes) }} MB)</span>
            </div>

            <div
              class="progress mb-3"
              style="height: 8px;"
              role="progressbar"
              aria-label="Device browser storage usage"
              :aria-valuenow="deviceEstimate.pct"
              aria-valuemin="0"
              aria-valuemax="100"
            >
              <div
                class="progress-bar"
                :class="deviceEstimate.pct >= 80 ? 'bg-warning' : ''"
                :style="{ width: Math.min(100, deviceEstimate.pct) + '%', background: deviceEstimate.pct < 80 ? 'var(--ef-accent)' : '' }"
              ></div>
            </div>

            <div class="d-flex flex-wrap gap-2 mb-3">
              <button
                type="button"
                class="btn btn-outline-secondary btn-sm"
                v-if="!deviceEstimate.persisted"
                @click="requestDevicePersistence"
              >Request Persistent Storage</button>
              <button
                type="button"
                class="btn btn-outline-primary btn-sm"
                :disabled="movingServerAssets"
                @click="moveServerAssetsToDevice"
              >
                {{ movingServerAssets ? 'Moving images...' : 'Move my existing server images to this device' }}
              </button>
              <button
                type="button"
                class="btn btn-outline-success btn-sm"
                :disabled="exportingDeviceZip"
                @click="exportDeviceBackupZip"
              >
                {{ exportingDeviceZip ? 'Building ZIP...' : 'Export Device Backup (ZIP)' }}
              </button>
              <label class="btn btn-outline-secondary btn-sm mb-0">
                Import Device Backup (ZIP)
                <input
                  type="file"
                  accept=".zip,application/zip"
                  class="d-none"
                  aria-label="Import Device Backup ZIP"
                  @change="importDeviceBackupZip"
                />
              </label>
              <button
                type="button"
                class="btn btn-outline-danger btn-sm"
                @click="clearDeviceAccountData"
              >Clear this device's data for this account</button>
            </div>

            <div v-if="deviceSummary.exams.length > 0" class="table-responsive">
              <table class="table table-sm align-middle mb-0 small">
                <thead>
                  <tr>
                    <th>Test</th>
                    <th>Images</th>
                    <th>Size</th>
                    <th class="text-end">Action</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in deviceSummary.exams" :key="String(row.examId)">
                    <td class="fw-medium">{{ row.examTitle }}</td>
                    <td class="ef-mono">{{ row.count }}</td>
                    <td class="ef-mono">{{ formatMb(row.bytes) }} MB</td>
                    <td class="text-end">
                      <button
                        type="button"
                        class="btn btn-outline-danger btn-sm py-0 px-2"
                        @click="deleteDeviceExamImages(row.examId)"
                      >Delete images</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-else class="small text-muted mb-0">No question images currently stored in this browser for your account.</p>
          </div>

          <!-- Administration Shortcut & Admin PIN (Admin Only) -->
          <div class="ef-card mt-4" v-if="store.user?.is_admin">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
              <div>
                <h2 class="h5 mb-1"><i class="bi bi-shield-lock me-2" aria-hidden="true"></i>Administration</h2>
                <p class="text-muted small mb-0">Manage user accounts, invite codes, PythonAnywhere hosting reminders, backups, and storage.</p>
              </div>
              <router-link to="/admin" class="btn btn-ef-primary btn-sm">
                Go to Admin <i class="bi bi-arrow-right ms-1" aria-hidden="true"></i>
              </router-link>
            </div>
            <div class="border-top pt-3">
              <h3 class="h6 mb-2">Change admin PIN</h3>
              <p class="small text-muted mb-2">4–12 characters (6 or more digits recommended). Changing the PIN clears active unlocks.</p>
              <form v-if="store.adminPin.pinSet" @submit.prevent="changeAdminPin" class="row g-2 align-items-end">
                <div class="col-sm-4">
                  <label for="settingsCurPin" class="form-label small fw-semibold mb-1">Current PIN</label>
                  <input id="settingsCurPin" type="password" inputmode="numeric" autocomplete="off" maxlength="12" minlength="4" class="form-control form-control-sm" v-model="adminPinForm.current_pin" required placeholder="Current PIN" />
                </div>
                <div class="col-sm-4">
                  <label for="settingsNewPin" class="form-label small fw-semibold mb-1">New PIN</label>
                  <input id="settingsNewPin" type="password" inputmode="numeric" autocomplete="off" maxlength="12" minlength="4" class="form-control form-control-sm" v-model="adminPinForm.new_pin" required placeholder="6+ digits recommended" />
                </div>
                <div class="col-sm-4">
                  <button type="submit" id="settingsChangePinBtn" class="btn btn-outline-primary btn-sm w-100">Change admin PIN</button>
                </div>
              </form>
              <div v-else class="d-flex align-items-center justify-content-between gap-2">
                <span class="small text-muted">No Admin PIN configured yet.</span>
                <button type="button" id="settingsCreatePinBtn" class="btn btn-outline-primary btn-sm" @click="store.promptAdminPinUnlock()">Create admin PIN</button>
              </div>
            </div>
          </div>
        </div>

        <div class="col-lg-5">
          <!-- Storage Quota Card -->
          <div class="ef-card mb-4" v-if="store.user">
            <h2 class="h5 mb-2"><i class="bi bi-hdd me-2"></i>Your Storage</h2>
            <div class="small text-muted mb-2">
              {{ formatMb(store.user.storage_bytes) }} MB used of {{ formatMb(store.user.storage_limit_bytes) }} MB
            </div>
            <div class="progress" style="height: 8px;">
              <div class="progress-bar" :style="{ width: storagePct + '%', background: 'var(--ef-accent)' }"></div>
            </div>
          </div>

          <!-- Change Password Card -->
          <div class="ef-card mb-4">
            <h2 class="h5 mb-2"><i class="bi bi-key me-2"></i>Change Password</h2>
            <form @submit.prevent="changePw" class="d-flex flex-column gap-2">
              <input type="password" aria-label="Current password" class="form-control form-control-sm" v-model="pwForm.current_password" required placeholder="Current password" />
              <input type="password" aria-label="New password" class="form-control form-control-sm" v-model="pwForm.new_password" required minlength="8" placeholder="New password (min 8 chars)" />
              <button type="submit" class="btn btn-outline-primary btn-sm">Update Password</button>
            </form>
          </div>

          <!-- Privacy Card -->
          <div id="settingsPrivacyCard" class="ef-card mb-4" v-if="store.user">
            <h2 class="h5 mb-2"><i class="bi bi-shield-check me-2" aria-hidden="true"></i>Privacy</h2>
            <p class="small text-muted mb-0">
              The administrator can see your username, when you last used the app, and the names and scores of your tests. Passwords are never visible to anyone.
            </p>
          </div>

          <div class="ef-card">
            <h2 class="h5 mb-2">Backup &amp; Restore</h2>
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
              <h2 class="h5 mb-0"><i class="bi bi-activity me-2"></i>Diagnostics</h2>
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
    const adminPinForm = reactive({ current_pin: "", new_pin: "" });

    const form = reactive({
      theme: store.theme,
      accent: store.accent,
      timezone: store.settings.timezone || store.user?.timezone || "UTC",
      marks_correct: store.settings.marks_correct || "4",
      marks_negative: store.settings.marks_negative || "0",
      daily_goal_questions: store.settings.daily_goal_questions || "30",
      default_submit_unlock_minutes: store.settings.default_submit_unlock_minutes ?? "10",
      timer_sound: store.settings.timer_sound || "true",
      shuffle_questions: store.settings.shuffle_questions || "false",
      shuffle_options: store.settings.shuffle_options || "false",
      partial_blanks: store.settings.partial_blanks || "false",
      marks_by_type: store.settings.marks_by_type || "{}",
    });
    const typeMarks = reactive({
      tita: { correct: "", negative: "" },
      fill_blank: { correct: "", negative: "" },
    });
    const deviceEstimate = reactive({ usage: 0, quota: 0, pct: 0, supported: false, persisted: false });
    const deviceSummary = reactive({ totalBytes: 0, totalCount: 0, exams: [] });
    const safariNoticeDismissed = ref(false);
    const movingServerAssets = ref(false);
    const exportingDeviceZip = ref(false);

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
    const partialBlanksBool = computed({
      get: () => form.partial_blanks === "true",
      set: (v) => { form.partial_blanks = v ? "true" : "false"; },
    });

    const storagePct = computed(() => {
      if (!store.user || !store.user.storage_limit_bytes) return 0;
      return Math.min(100, Math.round((store.user.storage_bytes / store.user.storage_limit_bytes) * 100));
    });

    function formatMb(bytes) {
      return ((bytes || 0) / (1024 * 1024)).toFixed(1);
    }

    function _syncTypeMarksFromForm() {
      let parsed = {};
      try {
        parsed = JSON.parse(form.marks_by_type || "{}");
      } catch (_) {}
      for (const qt of ["tita", "fill_blank"]) {
        typeMarks[qt].correct = parsed?.[qt]?.correct ?? "";
        typeMarks[qt].negative = parsed?.[qt]?.negative ?? "";
      }
    }

    function _serializeTypeMarksToForm() {
      const out = {};
      for (const qt of ["tita", "fill_blank"]) {
        const entry = {};
        if (typeMarks[qt].correct !== "" && typeMarks[qt].correct != null) entry.correct = Number(typeMarks[qt].correct);
        if (typeMarks[qt].negative !== "" && typeMarks[qt].negative != null) entry.negative = Number(typeMarks[qt].negative);
        if (Object.keys(entry).length > 0) out[qt] = entry;
      }
      form.marks_by_type = JSON.stringify(out);
    }

    async function refreshDeviceStorage() {
      if (typeof localDb === "undefined" || !store.user?.id) return;
      try {
        const est = await localDb.getStorageEstimate();
        Object.assign(deviceEstimate, est);
        const sum = await localDb.getExamStorageSummary(store.user.id);
        deviceSummary.totalBytes = sum.totalBytes;
        deviceSummary.totalCount = sum.totalCount;
        deviceSummary.exams = sum.exams;
        const dismissed = await localDb.getPref(store.user.id, "safari_storage_notice_dismissed");
        safariNoticeDismissed.value = Boolean(dismissed);
      } catch (_) {}
    }

    async function dismissSafariNotice() {
      safariNoticeDismissed.value = true;
      if (typeof localDb !== "undefined" && store.user?.id) {
        await localDb.setPref(store.user.id, "safari_storage_notice_dismissed", true);
      }
    }

    async function requestDevicePersistence() {
      if (typeof localDb === "undefined") return;
      const granted = await localDb.requestPersistence();
      await refreshDeviceStorage();
      store.toast(
        granted ? "Persistent device storage enabled!" : "Browser kept best-effort storage mode.",
        granted ? "success" : "info"
      );
    }

    async function deleteDeviceExamImages(examId) {
      if (typeof localDb === "undefined" || !store.user?.id) return;
      const removed = await localDb.deleteExamAssets(store.user.id, examId);
      await refreshDeviceStorage();
      store.toast(`Removed ${removed} image(s) from this device.`, "info");
    }

    async function clearDeviceAccountData() {
      if (typeof localDb === "undefined" || !store.user?.id) return;
      await localDb.clearUserData(store.user.id);
      await refreshDeviceStorage();
      store.toast("Cleared ExamForge browser storage for this account.", "info");
    }

    async function moveServerAssetsToDevice() {
      if (typeof localDb === "undefined" || !localDb.isAvailable() || !store.user?.id) {
        store.toast("IndexedDB device storage is unavailable in this browser.", "error");
        return;
      }
      movingServerAssets.value = true;
      try {
        const res = await api.get("/api/assets/server-list");
        const list = res.assets || [];
        if (!list.length) {
          store.toast("No server-stored images left to move.", "info");
          return;
        }
        const movedKeys = [];
        for (const item of list) {
          try {
            await localDb.downloadVerifyAndStore({
              userId: store.user.id,
              assetKey: item.asset_key,
              url: item.url,
              sha256: item.sha256,
              mimeType: item.mime_type,
              examId: item.exam_id,
              examTitle: item.exam_title,
              questionId: item.question_id,
              kind: item.kind,
              relPath: item.rel_path,
            });
            movedKeys.push(item.asset_key);
          } catch (assetErr) {
            if (assetErr && (assetErr.name === "QuotaExceededError" || String(assetErr.message || "").includes("QuotaExceeded"))) {
              break;
            }
          }
        }
        if (movedKeys.length > 0) {
          const ackRes = await api.post("/api/assets/ack-move", { asset_keys: movedKeys });
          if (typeof ackRes.storage_bytes === "number" && store.user) {
            store.user.storage_bytes = ackRes.storage_bytes;
          }
          store.toast(`Moved ${movedKeys.length} image(s) to this device.`, "success");
        } else {
          store.toast("Could not move images (quota limit reached).", "warning");
        }
        await refreshDeviceStorage();
      } catch (err) {
        store.toast(err.message || "Failed moving server images.", "error");
      } finally {
        movingServerAssets.value = false;
      }
    }

    async function exportDeviceBackupZip() {
      if (typeof localDb === "undefined" || !store.user?.id) return;
      exportingDeviceZip.value = true;
      try {
        const jsonData = await api.get("/api/backup/export?format=json");
        const assets = await localDb.listUserAssets(store.user.id);
        const zipBlob = await localDb.buildBackupZipBlob(jsonData, assets);
        const url = URL.createObjectURL(zipBlob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `examforge-device-backup-${new Date().toISOString().slice(0, 10)}.zip`;
        a.click();
        URL.revokeObjectURL(url);
        store.toast(`Exported backup ZIP (${assets.length} device image(s)).`, "success");
      } catch (err) {
        store.toast(err.message || "Device ZIP export failed.", "error");
      } finally {
        exportingDeviceZip.value = false;
      }
    }

    async function importDeviceBackupZip(e) {
      const f = e.target.files?.[0];
      if (!f || typeof localDb === "undefined" || !store.user?.id) return;
      try {
        const files = await localDb.parseBackupZipFile(f);
        const backupBytes = files.get("backup.json");
        if (!backupBytes) throw new Error("ZIP archive is missing backup.json.");
        const parsedJson = JSON.parse(new TextDecoder().decode(backupBytes));
        const res = await api.post("/api/backup/import", parsedJson);
        const manifestBytes = files.get("manifest.json");
        const manifest = manifestBytes ? JSON.parse(new TextDecoder().decode(manifestBytes)) : null;
        let restoredImgs = 0;
        if (manifest && Array.isArray(manifest.assets)) {
          for (const ent of manifest.assets) {
            const payload = files.get(ent.arcname);
            if (!payload) continue;
            const blob = new Blob([payload], { type: ent.mime_type || "image/webp" });
            await localDb.putLocalBlob({
              userId: store.user.id,
              assetKey: ent.asset_key,
              blob,
              sha256: ent.sha256 || null,
              mimeType: ent.mime_type || "image/webp",
              examId: ent.exam_id,
              examTitle: ent.exam_title,
              questionId: ent.question_id,
              kind: ent.kind || "diagram",
              relPath: ent.rel_path,
            });
            restoredImgs += 1;
          }
        }
        await refreshDeviceStorage();
        store.toast(`Restored ${res.imported_exams} exam(s) and ${restoredImgs} device image(s).`, "success");
      } catch (err) {
        store.toast("Device ZIP import failed: " + err.message, "error");
      }
      e.target.value = "";
    }

    async function saveSettings() {
      try {
        _serializeTypeMarksToForm();
        await api.put("/api/settings", form);
        Object.assign(store.settings, form);
        store.toast("Settings saved!", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    async function changeAdminPin() {
      try {
        await api.post("/api/admin/pin/change", {
          current_pin: adminPinForm.current_pin,
          new_pin: adminPinForm.new_pin,
        });
        adminPinForm.current_pin = "";
        adminPinForm.new_pin = "";
        store.handleAdminLockedResponse({ pin_set: true });
        store.toast("Admin PIN updated. Re-unlock when opening Admin.", "success");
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
      _syncTypeMarksFromForm();
      await refreshDeviceStorage();
      try {
        diagnostics.value = await api.get("/api/diagnostics");
      } catch (_) {}
    });

    return {
      store,
      form,
      typeMarks,
      deviceEstimate,
      deviceSummary,
      safariNoticeDismissed,
      movingServerAssets,
      exportingDeviceZip,
      dismissSafariNotice,
      requestDevicePersistence,
      deleteDeviceExamImages,
      clearDeviceAccountData,
      moveServerAssetsToDevice,
      exportDeviceBackupZip,
      importDeviceBackupZip,
      timezones,
      diagnostics,
      storagePct,
      formatMb,
      timerSoundBool,
      shuffleQBool,
      shuffleOBool,
      partialBlanksBool,
      saveSettings,
      changePw,
      pwForm,
      adminPinForm,
      changeAdminPin,
      exportBackup,
      importBackup,
      removeDemoData,
    };
  },
};
if (typeof window !== "undefined") window.SettingsView = SettingsView;
