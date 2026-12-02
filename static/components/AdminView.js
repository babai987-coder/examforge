/* Admin Console — Users, Hosting & Backups, and Server Storage */

const AdminView = {
  template: `
    <not-found-view v-if="!store.user || !store.user.is_admin" />
    <div v-else>
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
        <div>
          <h1 class="h2 mb-1"><i class="bi bi-shield-lock me-2" aria-hidden="true"></i>Admin Console</h1>
          <p class="text-muted mb-0">Manage users, invite codes, PythonAnywhere hosting reminders, full backups, and server storage.</p>
        </div>
        <router-link to="/settings" class="btn btn-outline-secondary btn-sm">
          <i class="bi bi-sliders me-1" aria-hidden="true"></i>Back to Settings
        </router-link>
      </div>

      <!-- Accessible Tabs -->
      <div class="btn-group mb-4" role="tablist" aria-label="Admin sections">
        <button
          id="adminTabUsers"
          type="button"
          role="tab"
          :aria-selected="activeTab === 'users'"
          class="btn btn-sm"
          :class="activeTab === 'users' ? 'btn-ef-primary' : 'btn-outline-secondary'"
          @click="activeTab = 'users'"
        >
          <i class="bi bi-people me-1" aria-hidden="true"></i>Users
        </button>
        <button
          id="adminTabHosting"
          type="button"
          role="tab"
          :aria-selected="activeTab === 'hosting'"
          class="btn btn-sm d-inline-flex align-items-center gap-1"
          :class="activeTab === 'hosting' ? 'btn-ef-primary' : 'btn-outline-secondary'"
          @click="activeTab = 'hosting'"
        >
          <i class="bi bi-cloud-check me-1" aria-hidden="true"></i>Hosting &amp; Backups
          <span v-if="store.adminReminderActive" class="ef-nav-dot ms-1" aria-hidden="true"></span>
        </button>
        <button
          id="adminTabStorage"
          type="button"
          role="tab"
          :aria-selected="activeTab === 'storage'"
          class="btn btn-sm"
          :class="activeTab === 'storage' ? 'btn-ef-primary' : 'btn-outline-secondary'"
          @click="activeTab = 'storage'"
        >
          <i class="bi bi-hdd-stack me-1" aria-hidden="true"></i>Storage
        </button>
      </div>

      <!-- TAB 1: USERS -->
      <div v-if="activeTab === 'users'" role="tabpanel" aria-labelledby="adminTabUsers">
        <div class="ef-card mb-4">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
            <h2 class="h5 mb-0">Invite Code &amp; Accounts</h2>
            <button type="button" class="btn btn-sm btn-outline-primary" @click="regenInvite">
              <i class="bi bi-arrow-repeat me-1" aria-hidden="true"></i>Regenerate Invite Code
            </button>
          </div>
          <div class="alert alert-info py-2 small d-flex flex-wrap justify-content-between align-items-center gap-2">
            <span><strong>Active Invite Code:</strong> <code class="fs-6 ms-1">{{ inviteCode }}</code></span>
            <span>Required for new user sign-ups.</span>
          </div>
          <div v-if="tempPasswordInfo" class="alert alert-warning py-2 small">
            Temporary password for <strong>{{ tempPasswordInfo.username }}</strong>:
            <code class="fs-6 ms-1">{{ tempPasswordInfo.temporary_password }}</code>
            (share once; user will be asked to change it on login)
          </div>
          <div class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Storage</th>
                  <th>Status</th>
                  <th class="text-end">Actions</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="u in users" :key="u.id">
                  <td class="fw-medium">
                    {{ u.username }}
                    <span v-if="u.is_admin" class="badge ef-badge-accent ms-1">Admin</span>
                  </td>
                  <td class="small ef-mono">{{ formatMb(u.storage_bytes) }} MB</td>
                  <td>
                    <span class="badge" :class="u.is_active ? 'bg-success' : 'bg-secondary'">
                      {{ u.is_active ? 'Active' : 'Disabled' }}
                    </span>
                  </td>
                  <td class="text-end">
                    <div class="btn-group btn-group-sm" v-if="!u.is_admin">
                      <button type="button" class="btn btn-outline-secondary" @click="resetUserPw(u.id)">Reset PW</button>
                      <button type="button" class="btn btn-outline-warning" @click="toggleUser(u.id)">
                        {{ u.is_active ? 'Disable' : 'Enable' }}
                      </button>
                      <button type="button" class="btn btn-outline-danger" @click="promptDeleteUser(u)">Delete</button>
                    </div>
                    <span v-else class="small text-muted">Protected</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- TAB 2: HOSTING & BACKUPS -->
      <div v-if="activeTab === 'hosting'" role="tabpanel" aria-labelledby="adminTabHosting">
        <div v-if="hosting" class="row g-4">
          <div class="col-lg-7">
            <div class="ef-card">
              <h2 class="h5 mb-3">Hosting Reminder Settings</h2>
              <form @submit.prevent="saveHosting" class="row g-3">
                <div class="col-md-6">
                  <label for="admHostProvider" class="form-label small fw-semibold">Hosting Provider</label>
                  <select id="admHostProvider" class="form-select" v-model="hostingForm.provider">
                    <option value="pythonanywhere">PythonAnywhere (Free Tier)</option>
                    <option value="none">None / Self-hosted</option>
                  </select>
                </div>
                <div class="col-md-6">
                  <label for="admHostExpiry" class="form-label small fw-semibold">Expiry Date (YYYY-MM-DD)</label>
                  <input id="admHostExpiry" type="date" class="form-control" v-model="hostingForm.expiry_date" />
                </div>
                <div class="col-12">
                  <label for="admHostUrl" class="form-label small fw-semibold">PythonAnywhere Web Tab URL (https://...pythonanywhere.com)</label>
                  <input
                    id="admHostUrl"
                    type="url"
                    class="form-control"
                    v-model="hostingForm.extend_url"
                    placeholder="https://www.pythonanywhere.com/user/yourusername/webapps/"
                  />
                </div>
                <div class="col-md-6">
                  <label for="admExtendDays" class="form-label small fw-semibold">Extension Cycle (Days)</label>
                  <input id="admExtendDays" type="number" min="1" max="365" class="form-control" v-model.number="hostingForm.extend_days" />
                </div>
                <div class="col-md-6">
                  <label for="admLeadDays" class="form-label small fw-semibold">Reminder Lead Window (Days)</label>
                  <input id="admLeadDays" type="number" min="1" max="365" class="form-control" v-model.number="hostingForm.lead_days" />
                </div>
                <div class="col-12 d-flex flex-wrap gap-2 pt-2">
                  <button type="submit" class="btn btn-ef-primary" :disabled="savingHosting">
                    {{ savingHosting ? 'Saving...' : 'Save Hosting Settings' }}
                  </button>
                </div>
              </form>
            </div>
          </div>

          <div class="col-lg-5">
            <div class="ef-card mb-4">
              <h2 class="h5 mb-2">Quick Actions &amp; Backups</h2>
              <p class="small text-muted mb-3">
                Full server backups include the SQLite database and any server-stored uploads. Users with browser device storage enabled store their question images locally in IndexedDB and can export them under Settings &rarr; Device storage.
              </p>
              <div class="mb-3 d-flex flex-wrap align-items-center gap-2">
                <span class="badge" :class="stateBadgeClass(hosting.state)">
                  <i class="bi me-1" :class="stateIcon(hosting.state)" aria-hidden="true"></i>
                  State: {{ hosting.state }}
                </span>
                <span v-if="hosting.days_left !== null" class="small">
                  {{ hosting.days_left }} day(s) remaining ({{ hosting.expiry_date }})
                </span>
              </div>

              <div class="mb-3 small">
                <strong>Last Full Backup:</strong>
                <span v-if="hosting.backup_state === 'never'" class="badge ef-badge-info ms-1">
                  <i class="bi bi-info-circle-fill me-1" aria-hidden="true"></i>Never
                </span>
                <span v-else-if="hosting.backup_state === 'due'" class="badge ef-badge-warn ms-1">
                  <i class="bi bi-exclamation-triangle-fill me-1" aria-hidden="true"></i>{{ hosting.backup_age_days }}d ago (Due)
                </span>
                <span v-else class="badge ef-badge-ok ms-1">
                  <i class="bi bi-check-circle-fill me-1" aria-hidden="true"></i>{{ hosting.backup_age_days === 0 ? 'Today' : hosting.backup_age_days + 'd ago' }}
                </span>
              </div>

              <div class="d-flex flex-column gap-2">
                <a
                  :href="hosting.extend_url || 'https://www.pythonanywhere.com/'"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="btn btn-ef-primary btn-sm"
                >
                  <i class="bi bi-box-arrow-up-right me-1" aria-hidden="true"></i>Extend now
                </a>
                <button type="button" class="btn btn-outline-primary btn-sm" @click="openExtendModal">
                  <i class="bi bi-calendar-check me-1" aria-hidden="true"></i>I've extended it
                </button>
                <a href="/api/admin/hosting/calendar.ics" download="examforge-hosting.ics" class="btn btn-outline-secondary btn-sm">
                  <i class="bi bi-calendar-plus me-1" aria-hidden="true"></i>Add to calendar (.ics)
                </a>
                <a href="/api/admin/backup/full" download="examforge-full-backup.zip" @click="onBackupClick" class="btn btn-outline-secondary btn-sm">
                  <i class="bi bi-cloud-download me-1" aria-hidden="true"></i>Download full backup (ZIP)
                </a>
                <a href="/api/admin/backup" download="examforge_backup.db" class="btn btn-outline-secondary btn-sm">
                  <i class="bi bi-database-down me-1" aria-hidden="true"></i>Download DB snapshot (.db)
                </a>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- TAB 3: STORAGE -->
      <div v-if="activeTab === 'storage'" role="tabpanel" aria-labelledby="adminTabStorage">
        <div class="ef-card mb-4" v-if="hosting">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
            <h2 class="h5 mb-0">Server Disk Usage</h2>
            <span class="badge" :class="diskBadgeClass(hosting.disk.state)">
              <i class="bi me-1" :class="diskIcon(hosting.disk.state)" aria-hidden="true"></i>
              {{ hosting.disk.state.toUpperCase() }} ({{ hosting.disk.pct }}%)
            </span>
          </div>
          <p class="small text-muted mb-2">
            {{ hosting.disk.used_mb }} MB used of {{ hosting.disk.limit_mb }} MB server upload cap
          </p>
          <div
            class="progress mb-3"
            style="height: 10px;"
            role="progressbar"
            aria-label="Server upload storage usage"
            :aria-valuenow="hosting.disk.pct"
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <div
              class="progress-bar"
              :class="hosting.disk.state === 'full' ? 'bg-danger' : hosting.disk.state === 'warn' ? 'bg-warning' : ''"
              :style="{ width: Math.min(100, hosting.disk.pct) + '%', background: hosting.disk.state === 'ok' ? 'var(--ef-accent)' : '' }"
            ></div>
          </div>

          <div v-if="hosting.config" class="row g-2 small">
            <div class="col-sm-6 col-md-3">
              <div class="ef-mini-goal-card">
                <div class="text-muted">Parse Executor</div>
                <div class="fw-semibold ef-mono">{{ hosting.config.parse_executor }}</div>
              </div>
            </div>
            <div class="col-sm-6 col-md-3">
              <div class="ef-mini-goal-card">
                <div class="text-muted">Inline Max Pages</div>
                <div class="fw-semibold ef-mono">{{ hosting.config.max_pdf_pages }}</div>
              </div>
            </div>
            <div class="col-sm-6 col-md-3">
              <div class="ef-mini-goal-card">
                <div class="text-muted">Backup Retention</div>
                <div class="fw-semibold ef-mono">{{ hosting.config.backup_retention_days }} days</div>
              </div>
            </div>
            <div class="col-sm-6 col-md-3">
              <div class="ef-mini-goal-card">
                <div class="text-muted">Total Storage Cap</div>
                <div class="fw-semibold ef-mono">{{ hosting.config.max_total_storage_mb }} MB</div>
              </div>
            </div>
          </div>
        </div>

        <div class="ef-card">
          <h2 class="h5 mb-3">Storage by User</h2>
          <div class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead>
                <tr>
                  <th>User</th>
                  <th>Used</th>
                  <th>User Quota</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="u in usersSortedByStorage" :key="u.id">
                  <td class="fw-medium">{{ u.username }}</td>
                  <td class="ef-mono small">{{ formatMb(u.storage_bytes) }} MB</td>
                  <td class="ef-mono small">{{ formatMb(u.storage_limit_bytes) }} MB</td>
                  <td>
                    <span class="badge" :class="u.is_active ? 'bg-success' : 'bg-secondary'">
                      {{ u.is_active ? 'Active' : 'Disabled' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Delete User Confirmation Modal -->
      <ef-modal :open="Boolean(deleteTargetUser)" title="Delete User Account" @close="deleteTargetUser = null">
        <p class="mb-3">
          Permanently delete <strong>{{ deleteTargetUser?.username }}</strong> and all their exams, attempts, and uploaded files? This cannot be undone.
        </p>
        <div class="d-flex justify-content-end gap-2">
          <button type="button" class="btn btn-outline-secondary btn-sm" @click="deleteTargetUser = null">Cancel</button>
          <button type="button" class="btn btn-danger btn-sm" @click="confirmDeleteUser">Delete Permanently</button>
        </div>
      </ef-modal>

      <!-- Mark Hosting Extended Modal -->
      <ef-modal :open="extendModalOpen" title="Confirm Hosting Extended" @close="extendModalOpen = false">
        <p class="small text-muted mb-3">Use the exact date shown on the PythonAnywhere Web tab</p>
        <form @submit.prevent="submitExtended" class="d-flex flex-column gap-3">
          <div>
            <label for="admExtendedDate" class="form-label small fw-semibold">New Expiry Date</label>
            <input id="admExtendedDate" type="date" class="form-control" v-model="extendedModalDate" required />
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-outline-secondary btn-sm" @click="extendModalOpen = false">Cancel</button>
            <button type="submit" class="btn btn-ef-primary btn-sm">Save Extension</button>
          </div>
        </form>
      </ef-modal>
    </div>
  `,

  setup() {
    const { ref, reactive, computed, onMounted } = Vue;
    const activeTab = ref("users");
    const users = ref([]);
    const inviteCode = ref("");
    const tempPasswordInfo = ref(null);
    const hosting = ref(null);
    const savingHosting = ref(false);
    const deleteTargetUser = ref(null);
    const extendModalOpen = ref(false);
    const extendedModalDate = ref("");

    const hostingForm = reactive({
      provider: "none",
      expiry_date: "",
      extend_url: "",
      extend_days: 30,
      lead_days: 5,
    });

    const usersSortedByStorage = computed(() =>
      [...users.value].sort((a, b) => (b.storage_bytes || 0) - (a.storage_bytes || 0))
    );

    function formatMb(bytes) {
      return ((bytes || 0) / (1024 * 1024)).toFixed(2);
    }

    function addDaysIso(days) {
      const d = new Date();
      d.setDate(d.getDate() + Number(days || 30));
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, "0");
      const day = String(d.getDate()).padStart(2, "0");
      return `${y}-${m}-${day}`;
    }

    function stateBadgeClass(st) {
      if (st === "overdue" || st === "urgent") return "bg-danger";
      if (st === "soon") return "bg-warning";
      if (st === "ok") return "bg-success";
      return "ef-badge-info";
    }

    function stateIcon(st) {
      if (st === "overdue" || st === "urgent") return "bi-exclamation-octagon-fill";
      if (st === "soon") return "bi-exclamation-triangle-fill";
      if (st === "ok") return "bi-check-circle-fill";
      return "bi-info-circle-fill";
    }

    function diskBadgeClass(st) {
      if (st === "full") return "bg-danger";
      if (st === "warn") return "bg-warning";
      return "bg-success";
    }

    function diskIcon(st) {
      if (st === "full") return "bi-exclamation-octagon-fill";
      if (st === "warn") return "bi-exclamation-triangle-fill";
      return "bi-check-circle-fill";
    }

    async function loadUsers() {
      const res = await api.get("/api/admin/users");
      users.value = res.users || [];
      inviteCode.value = res.invite_code || "";
    }

    async function loadHosting() {
      const res = await api.get("/api/admin/hosting");
      hosting.value = res;
      store.hostingStatus = res;
      hostingForm.provider = res.provider || "none";
      hostingForm.expiry_date = res.expiry_date || "";
      hostingForm.extend_url = res.extend_url || "";
      hostingForm.extend_days = res.extend_days || 30;
      hostingForm.lead_days = res.lead_days || 5;
    }

    async function saveHosting() {
      savingHosting.value = true;
      try {
        const res = await api.put("/api/admin/hosting", hostingForm);
        hosting.value = res;
        store.hostingStatus = res;
        store.toast("Hosting settings saved.", "success");
      } catch (err) {
        store.toast(err.message, "error");
      } finally {
        savingHosting.value = false;
      }
    }

    function openExtendModal() {
      extendedModalDate.value = addDaysIso(hosting.value?.extend_days || 30);
      extendModalOpen.value = true;
    }

    async function submitExtended() {
      try {
        const res = await api.post("/api/admin/hosting/extended", {
          expiry_date: extendedModalDate.value || null,
        });
        hosting.value = res;
        store.hostingStatus = res;
        hostingForm.expiry_date = res.expiry_date || "";
        extendModalOpen.value = false;
        store.toast("Hosting expiry updated!", "success");
      } catch (err) {
        store.toast(err.message, "error");
      }
    }

    function onBackupClick() {
      setTimeout(() => loadHosting().catch(() => {}), 1500);
      setTimeout(() => loadHosting().catch(() => {}), 4000);
    }

    async function regenInvite() {
      const res = await api.post("/api/admin/invite-code/regenerate", {});
      inviteCode.value = res.invite_code;
      store.toast("New invite code generated!", "success");
    }

    async function resetUserPw(uid) {
      tempPasswordInfo.value = await api.post(`/api/admin/users/${uid}/reset-password`, {});
    }

    async function toggleUser(uid) {
      await api.post(`/api/admin/users/${uid}/toggle`, {});
      await loadUsers();
    }

    function promptDeleteUser(u) {
      deleteTargetUser.value = u;
    }

    async function confirmDeleteUser() {
      if (!deleteTargetUser.value) return;
      const uid = deleteTargetUser.value.id;
      deleteTargetUser.value = null;
      await api.del(`/api/admin/users/${uid}`);
      await loadUsers();
      await loadHosting();
      store.toast("User deleted.", "info");
    }

    onMounted(async () => {
      if (!store.user || !store.user.is_admin) return;
      try {
        await Promise.all([loadUsers(), loadHosting()]);
      } catch (err) {
        store.toast(err.message, "error");
      }
    });

    return {
      store,
      activeTab,
      users,
      usersSortedByStorage,
      inviteCode,
      tempPasswordInfo,
      hosting,
      hostingForm,
      savingHosting,
      deleteTargetUser,
      extendModalOpen,
      extendedModalDate,
      formatMb,
      stateBadgeClass,
      stateIcon,
      diskBadgeClass,
      diskIcon,
      saveHosting,
      openExtendModal,
      submitExtended,
      onBackupClick,
      regenInvite,
      resetUserPw,
      toggleUser,
      promptDeleteUser,
      confirmDeleteUser,
    };
  },
};

